# Thiết kế interface Implementor có độ kết dính cao và ít phụ thuộc

Trong mẫu **Bridge (Cầu nối)**, interface `Implementor` là ranh giới giữa phần trừu tượng và cách thực hiện các thao tác nền tảng. Abstraction giữ một tham chiếu đến interface này và ủy quyền công việc cần thiết. Vì vậy, chất lượng của hợp đồng Implementor quyết định hai hệ phân cấp có thực sự độc lập hay lại bị nối chặt với nhau.

Một hợp đồng tốt cần có **độ kết dính cao**: các phương thức cùng phục vụ một trách nhiệm rõ ràng. Nó cũng cần **ít phụ thuộc**: chỉ bộc lộ những kiểu dữ liệu và khái niệm ổn định mà Abstraction cần, không kéo lớp cụ thể, framework hoặc chi tiết nền tảng vào phía còn lại.

## 1. Vai trò của Implementor trong Bridge

Bridge tách hai chiều biến thể:

- **Abstraction** mô tả hành vi cấp cao mà Client sử dụng.
- **Refined Abstraction** bổ sung hoặc chuyên biệt hóa hành vi của Abstraction.
- **Implementor** định nghĩa hợp đồng cho các thao tác nền tảng mà Abstraction cần ủy quyền.
- **Concrete Implementor** hiện thực hợp đồng đó theo từng thiết bị, nền tảng hoặc cơ chế cụ thể.

Ví dụ, `RemoteControl` có thể điều khiển nhiều loại thiết bị. Phần điều khiển cần biết cách bật và tắt thiết bị; một kiểu điều khiển nâng cao có thể cần thêm khả năng điều chỉnh âm lượng. Các lớp TV và máy chiếu hiện thực những khả năng mà chúng hỗ trợ.

```mermaid
classDiagram
    class RemoteControl {
        <<Abstraction>>
        -SwitchableDevice device
        +power()
    }
    class AdvancedRemote {
        <<Refined Abstraction>>
        +volumeUp()
        +mute()
    }
    class SwitchableDevice {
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
    class Tv {
        <<Concrete Implementor>>
    }
    class Projector {
        <<Concrete Implementor>>
    }
    RemoteControl o--> SwitchableDevice
    RemoteControl <|-- AdvancedRemote
    SwitchableDevice <|-- AdjustableVolume
    AdjustableVolume <|.. Tv
    SwitchableDevice <|.. Projector
```

Abstraction chỉ nên phụ thuộc vào hợp đồng mà nó cần. `RemoteControl` không cần biết TV dùng thư viện nào để bật màn hình, hay máy chiếu giao tiếp với phần cứng bằng giao thức nào. Những chi tiết đó thuộc Concrete Implementor.

## 2. Bắt đầu từ nhu cầu của Abstraction

Không nên thiết kế Implementor bằng cách liệt kê mọi thao tác mà một lớp cụ thể đang có. Hãy bắt đầu từ câu hỏi: **Abstraction cần ủy quyền những công việc nền tảng nào để hoàn thành trách nhiệm của nó?**

Có thể thực hiện theo trình tự:

1. Liệt kê các hành vi cấp cao của Abstraction, chẳng hạn bật/tắt thiết bị, tăng âm lượng hoặc hiển thị nội dung.
2. Xác định phần nào là điều phối nghiệp vụ của Abstraction và phần nào phải do nền tảng hoặc thiết bị thực hiện.
3. Chuyển phần việc nền tảng thành các thao tác trong hợp đồng Implementor.
4. Dùng kiểu dữ liệu chung, ổn định để truyền tham số và kết quả.
5. Kiểm tra xem mọi Concrete Implementor dự kiến có thể thực hiện hợp đồng với cùng ý nghĩa hay không.

Ví dụ, `RemoteControl.power()` có thể quyết định bật hay tắt dựa trên trạng thái hiện tại. Việc thay đổi trạng thái thực tế được ủy quyền qua `enable()` hoặc `disable()`. Quy tắc chọn thao tác nằm trong Abstraction; cách thiết bị thực hiện thao tác nằm trong Concrete Implementor.

```java
interface SwitchableDevice {
    boolean isEnabled();
    void enable();
    void disable();
}

abstract class RemoteControl {
    private final SwitchableDevice device;

    protected RemoteControl(SwitchableDevice device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public void power() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }
}
```

`SwitchableDevice` có ba phương thức cùng mô tả một khả năng: biểu diễn và thay đổi trạng thái bật/tắt. Abstraction không cần nhận biết loại thiết bị để sử dụng khả năng này.

## 3. Độ kết dính cao: các phương thức cùng phục vụ một trách nhiệm

Một interface có độ kết dính cao tập hợp các thao tác thường được sử dụng cùng nhau và cùng thuộc một khái niệm. Khi đọc tên interface và các phương thức, người đọc có thể hiểu nó đại diện cho khả năng gì.

Ví dụ, hợp đồng `SwitchableDevice` tập trung vào trạng thái bật/tắt. Nếu thêm `setVolume`, `scanChannels`, `recordVideo`, `updateFirmware` và `printDocument` vào cùng interface chỉ vì một số thiết bị có các chức năng này, hợp đồng sẽ trở thành tập hợp những khả năng không liên quan. Mỗi Concrete Implementor có thể bị buộc phải cung cấp phương thức không phù hợp.

Có thể dùng các interface năng lực nhỏ hơn:

```java
interface SwitchableDevice {
    boolean isEnabled();
    void enable();
    void disable();
}

interface AdjustableVolume extends SwitchableDevice {
    int volume();
    void setVolume(int value);
}

interface ChannelSelectable extends SwitchableDevice {
    int channel();
    void selectChannel(int channel);
}
```

Một TV có thể triển khai `AdjustableVolume` và `ChannelSelectable`; một máy chiếu đơn giản có thể chỉ triển khai `SwitchableDevice`. Client hoặc Refined Abstraction chỉ yêu cầu capability mà nó thực sự cần. Đây là cách áp dụng Interface Segregation Principle: các bên sử dụng không bị buộc phụ thuộc vào những phương thức chúng không dùng.

Không phải lúc nào cũng cần tạo một interface cho từng phương thức. Hãy nhóm các thao tác theo một khả năng có ý nghĩa đối với miền bài toán. Nếu hai thao tác luôn cần nhau để thực hiện một trách nhiệm, chúng có thể nằm trong cùng hợp đồng. Nếu các nhóm có thể thay đổi hoặc được sử dụng độc lập, hãy cân nhắc tách chúng.

## 4. Ít phụ thuộc: chỉ trao đổi qua kiểu dữ liệu ổn định

Implementor nên mô tả điều Abstraction cần, không mô tả cách Concrete Implementor thực hiện. Chẳng hạn, hợp đồng điều khiển thiết bị có thể dùng `boolean`, `int` hoặc một kiểu giá trị thuộc miền nghiệp vụ. Nó không nên yêu cầu `Tv`, `Radio`, một lớp driver riêng của nhà sản xuất hoặc một đối tượng thuộc framework đồ họa.

Một hợp đồng có phụ thuộc cao có thể trông như sau:

```java
// Thiết kế gây phụ thuộc vào lớp và thư viện cụ thể.
interface DeviceController {
    void connect(SamsungTv tv);
    void render(android.graphics.Canvas canvas);
}
```

`DeviceController` không còn là ranh giới chung nếu nó yêu cầu một model TV cụ thể và một kiểu Canvas của Android. Concrete Implementor khác sẽ phải phụ thuộc vào các kiểu đó dù chúng không thuộc nền tảng của nó.

Hợp đồng trung lập hơn:

```java
interface DisplayDevice {
    void show(String content);
    void clear();
}
```

TV, màn hình trình chiếu hoặc một màn hình giả lập đều có thể hiện thực `DisplayDevice`. Mỗi lớp tự chuyển `content` thành thao tác riêng của nó. Nếu nội dung cần cấu trúc phong phú hơn chuỗi, hãy định nghĩa một kiểu dữ liệu chung như `DisplayContent` trong lớp miền độc lập với thư viện hiển thị.

Các nguyên tắc giảm coupling:

- Tham chiếu đến interface Implementor thay vì lớp Concrete Implementor.
- Dùng kiểu dữ liệu thuộc miền bài toán hoặc kiểu chuẩn, tránh kiểu của thư viện riêng khi không thật sự cần.
- Không để interface chứa phương thức nhận hoặc trả về lớp nội bộ của một nền tảng.
- Không để Abstraction tự dò loại cụ thể bằng `instanceof` hoặc tên lớp để quyết định cách gọi.
- Định nghĩa rõ ngữ nghĩa tham số, đơn vị đo, miền giá trị và kết quả lỗi.

## 5. Thiết kế hợp đồng theo capability thay vì ép mọi lớp triển khai cùng một API lớn

Xét ứng dụng có TV điều chỉnh được âm lượng và máy chiếu chỉ hỗ trợ bật/tắt. Nếu `Device` bắt buộc mọi thiết bị phải có `volume()` và `setVolume()`, máy chiếu có thể phải trả về giá trị giả hoặc ném `UnsupportedOperationException`. Đó là dấu hiệu hợp đồng đang mô tả nhiều khả năng hơn điều một số implementor có thể cam kết.

Tách capability giúp kiểu dữ liệu thể hiện giới hạn này ngay khi biên dịch:

```java
interface SwitchableDevice {
    boolean isEnabled();
    void enable();
    void disable();
}

interface AdjustableVolume extends SwitchableDevice {
    int volume();
    void setVolume(int value);
}

final class Tv implements AdjustableVolume {
    private boolean enabled;
    private int volume = 20;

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
}

final class Projector implements SwitchableDevice {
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
```

Abstraction có thể ràng buộc kiểu Implementor theo capability cần thiết:

```java
abstract class RemoteControl<D extends SwitchableDevice> {
    private final D device;

    protected RemoteControl(D device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public void power() {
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

final class BasicRemote extends RemoteControl<SwitchableDevice> {
    BasicRemote(SwitchableDevice device) {
        super(device);
    }
}

final class AdvancedRemote extends RemoteControl<AdjustableVolume> {
    AdvancedRemote(AdjustableVolume device) {
        super(device);
    }

    public void volumeUp() {
        device().setVolume(device().volume() + 10);
    }

    public void mute() {
        device().setVolume(0);
    }
}
```

`BasicRemote` có thể điều khiển cả TV lẫn máy chiếu vì chúng đều có `SwitchableDevice`. `AdvancedRemote` chỉ nhận `AdjustableVolume`, vì các thao tác của nó cần âm lượng. Nếu truyền `Projector` vào `AdvancedRemote`, trình biên dịch sẽ báo lỗi kiểu thay vì để lỗi xuất hiện khi chạy.

Ví dụ này cho thấy hợp đồng Implementor không cần là một interface khổng lồ. Abstraction có thể dựa vào hợp đồng nhỏ nhất phù hợp với trách nhiệm của nó, còn Refined Abstraction có thể yêu cầu capability cụ thể hơn.

## 6. Xác định ngữ nghĩa của hợp đồng, không chỉ tên phương thức

Hai lớp có thể cùng triển khai một interface nhưng vẫn không thay thế được nhau nếu diễn giải phương thức khác nhau. Hợp đồng cần mô tả hành vi quan sát được, bao gồm:

- **Tiền điều kiện:** phương thức yêu cầu trạng thái hoặc tham số nào? Ví dụ `setVolume` nhận giá trị trong khoảng nào?
- **Hậu điều kiện:** sau khi gọi thành công, trạng thái nào phải đúng? Ví dụ `enable()` làm `isEnabled()` trả về `true`.
- **Giới hạn:** thao tác có đồng bộ không, có thể thất bại do thiết bị không sẵn sàng không, có thời gian chờ hay không?
- **Đơn vị và quy ước:** âm lượng là phần trăm hay mức tùy thiết bị? Thời gian là mili giây hay giây? Chuỗi có thể rỗng không?
- **Lỗi:** dùng exception nào cho đầu vào không hợp lệ, lỗi kết nối hoặc lỗi thiết bị? Trạng thái sau lỗi được bảo đảm ra sao?

Ví dụ, nếu `setVolume(120)` được chấp nhận, hợp đồng phải nói rõ implementor sẽ giới hạn về 100, từ chối bằng exception hay hỗ trợ một thang đo khác. Nếu TV giới hạn còn Radio ném lỗi, Abstraction phải xử lý hai cách hiểu khác nhau và tính thay thế của implementor bị suy yếu.

Một hợp đồng có thể dùng Javadoc để công bố quy ước:

```java
/**
 * A device whose volume is represented as a percentage.
 */
interface AdjustableVolume extends SwitchableDevice {
    /** Returns the current volume in the range 0..100. */
    int volume();

    /** Sets the volume; values outside 0..100 are clamped. */
    void setVolume(int value);
}
```

Khi mọi Concrete Implementor tuân theo cùng ngữ nghĩa, Abstraction có thể ủy quyền mà không phải biết nó đang làm việc với lớp nào.

## 7. Tránh hai cực đoan khi thiết kế interface

Một hợp đồng quá rộng tạo coupling không cần thiết; một hợp đồng quá chi tiết cũng có thể làm thiết kế khó sử dụng.

**Interface quá rộng:** chứa nhiều phương thức không liên quan, buộc implementor cung cấp thao tác giả hoặc Client phụ thuộc vào API không cần thiết. Hãy chia theo capability có ý nghĩa.

**Interface quá vụn:** mỗi thao tác nhỏ lại có một interface riêng dù chúng luôn được dùng cùng nhau và cùng biểu diễn một trách nhiệm. Điều này làm số kiểu tăng và buộc Abstraction ghép nhiều phụ thuộc không cần thiết. Hãy nhóm những thao tác có tính gắn kết cao.

**Hợp đồng trùng lặp với API của Concrete Implementor:** nếu interface chỉ sao chép toàn bộ API của một thư viện cụ thể, Abstraction vẫn bị ràng buộc bởi cách triển khai đó. Hãy chọn một tập thao tác nhỏ theo nhu cầu của Abstraction.

**Hợp đồng chứa quy trình cấp cao:** nếu `Implementor` có phương thức `runCompleteWorkflow()` thực hiện cả chính sách nghiệp vụ, Abstraction có thể đã mất vai trò điều phối. Đưa quyết định cấp cao về Abstraction và giữ Implementor tập trung vào thao tác nền tảng.

## 8. Kiểm tra hợp đồng bằng implementor giả lập

Một lợi ích của interface nhỏ và ổn định là có thể tạo implementor giả lập để kiểm thử Abstraction mà không cần thiết bị hoặc nền tảng thật. Ví dụ:

```java
final class FakeDevice implements SwitchableDevice {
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
```

Kiểm thử có thể tạo `BasicRemote` với `FakeDevice`, gọi `power()` hai lần và xác nhận trạng thái chuyển từ tắt sang bật rồi trở lại tắt. Kiểm thử này tập trung vào logic điều phối của Abstraction; nó không cần khởi tạo TV hoặc kết nối phần cứng.

Khi review hợp đồng, hãy kiểm tra:

1. Tên interface có mô tả một trách nhiệm hoặc capability rõ ràng không?
2. Mỗi phương thức có cần thiết để Abstraction hoàn thành trách nhiệm không?
3. Các phương thức trong cùng interface có liên quan và thường được dùng cùng nhau không?
4. Hợp đồng có phụ thuộc vào lớp Concrete Implementor hoặc framework cụ thể không?
5. Các implementor khác nhau có thể tuân thủ cùng một ngữ nghĩa không?
6. Một implementor giả lập có thể hiện thực hợp đồng mà không cần biết chi tiết của môi trường thật không?

## Kết luận

Interface Implementor tốt bắt đầu từ những thao tác nền tảng mà Abstraction thực sự cần. Hãy nhóm các phương thức theo capability có độ kết dính cao, tách những khả năng độc lập khi cần, và dùng kiểu dữ liệu trung lập để tránh phụ thuộc vào lớp cụ thể hoặc framework. Đồng thời, ghi rõ ngữ nghĩa và giới hạn của từng phương thức để các Concrete Implementor có thể thay thế nhau một cách nhất quán. Khi hợp đồng gọn, ổn định và có ý nghĩa rõ ràng, Bridge giữ được sự độc lập giữa Abstraction và Implementation.
