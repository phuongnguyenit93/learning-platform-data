# Theo dõi lời gọi từ client qua abstraction đến concrete implementation

Để hiểu Bridge khi chương trình đang chạy, hãy theo dõi một lời gọi từ nơi client bắt đầu đến nơi công việc thực sự được thực hiện. Client gọi một phương thức trên **abstraction**; abstraction áp dụng quy tắc ở mức cao và ủy quyền phần việc phù hợp qua interface của **implementation**; đối tượng concrete nhận lời gọi nhờ cơ chế dynamic dispatch của Java. Kết quả hoặc ngoại lệ sau đó quay trở lại theo ngăn xếp lời gọi.

Trong module `SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE`, hai chiều biến thể được nối bằng composition. Theo dõi được đường đi của lời gọi sẽ giúp xác định đúng trách nhiệm của từng lớp, biết nơi đặt breakpoint khi debug và phát hiện khi abstraction vô tình phụ thuộc vào một implementation cụ thể.

## Các đối tượng tham gia vào luồng cộng tác

Ví dụ dùng một hệ thống điều khiển thiết bị. Có hai loại điều khiển từ xa: cơ bản và nâng cao. Thiết bị có thể là TV hoặc radio.

| Vai trò Bridge | Đối tượng trong ví dụ | Trách nhiệm |
|---|---|---|
| Client | `main` hoặc lớp điều phối ứng dụng | Chọn loại điều khiển và thiết bị cần kết hợp; gọi thao tác nghiệp vụ. |
| Abstraction | `RemoteControl` | Cung cấp các thao tác chung như bật, tắt và tăng âm lượng. |
| Refined Abstraction | `BasicRemote`, `AdvancedRemote` | Bổ sung hoặc chuyên biệt hóa chức năng điều khiển. |
| Implementor | `Device` | Định nghĩa hợp đồng thao tác mà điều khiển cần. |
| Concrete Implementor | `Television`, `Radio` | Thực hiện thao tác theo trạng thái và quy tắc của thiết bị cụ thể. |

`RemoteControl` giữ một tham chiếu kiểu `Device`. Vì thế, nó chỉ biết những thao tác được hợp đồng công bố. Khi gọi `device.enable()`, Java tìm phương thức được override trên đối tượng thực tế, chẳng hạn `Television.enable()`.

## Lắp ráp đối tượng trước khi gọi

Client hoặc composition root tạo các đối tượng cụ thể và truyền implementation vào abstraction qua constructor:

```java
Device television = new Television();
AdvancedRemote remote = new AdvancedRemote(television);
```

Sau khi chạy hai câu lệnh này:

- Biến `television` có kiểu khai báo `Device`, còn đối tượng thực tế là `Television`.
- Biến `remote` tham chiếu đến một `AdvancedRemote`.
- Trường `device` được khai báo trong `RemoteControl` giữ cùng tham chiếu đến đối tượng TV.

Constructor chỉ thiết lập mối liên kết. Nó chưa tự bật TV. Lời gọi thao tác bắt đầu khi client gọi một phương thức như `remote.powerOn()`.

## Ví dụ Java hoàn chỉnh

Trước hết, định nghĩa hợp đồng implementation:

```java
interface Device {
    void enable();
    void disable();
    int getVolume();
    void setVolume(int level);
}
```

Hai concrete implementor thực hiện cùng hợp đồng nhưng có thể quản lý trạng thái và cách hiển thị khác nhau:

```java
final class Television implements Device {
    private boolean enabled;
    private int volume = 20;

    @Override
    public void enable() {
        enabled = true;
        System.out.println("TV: bật");
    }

    @Override
    public void disable() {
        enabled = false;
        System.out.println("TV: tắt");
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
        System.out.println("TV: âm lượng " + volume);
    }
}

final class Radio implements Device {
    private boolean enabled;
    private int volume = 10;

    @Override
    public void enable() {
        enabled = true;
        System.out.println("Radio: bật");
    }

    @Override
    public void disable() {
        enabled = false;
        System.out.println("Radio: tắt");
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
        System.out.println("Radio: âm lượng " + volume);
    }
}
```

Abstraction giữ tham chiếu đến interface và triển khai các thao tác chung bằng cách ủy quyền:

```java
import java.util.Objects;

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public final void powerOn() {
        device.enable();
    }

    public final void powerOff() {
        device.disable();
    }

    public final void volumeUp() {
        device.setVolume(device.getVolume() + 10);
    }

    protected final Device device() {
        return device;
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

    public void mute() {
        device().setVolume(0);
    }
}
```

`BasicRemote` sử dụng các thao tác chung được kế thừa. `AdvancedRemote` bổ sung `mute()` và tiếp tục cộng tác với thiết bị qua `Device`. Trường `device` là `private`; phương thức `device()` chỉ cung cấp điểm truy cập có kiểm soát cho refined abstraction.

Client lắp ráp và sử dụng các tổ hợp:

```java
public class BridgeDemo {
    public static void main(String[] args) {
        Device television = new Television();
        AdvancedRemote tvRemote = new AdvancedRemote(television);

        tvRemote.powerOn();
        tvRemote.volumeUp();
        tvRemote.mute();
        tvRemote.powerOff();

        Device radio = new Radio();
        BasicRemote radioRemote = new BasicRemote(radio);
        radioRemote.powerOn();
        radioRemote.volumeUp();
    }
}
```

Kết quả minh họa:

```text
TV: bật
TV: âm lượng 30
TV: âm lượng 0
TV: tắt
Radio: bật
Radio: âm lượng 20
```

Các lớp trên có thể đặt trong một file Java để minh họa hoặc tách thành các file riêng theo quy ước dự án. Ví dụ dùng `System.out` để cho thấy concrete implementor được gọi; ứng dụng thực tế có thể giao tiếp với SDK hoặc phần cứng.

## Theo dõi từng lời gọi

Xét câu lệnh `tvRemote.powerOn()`. Đường đi cụ thể như sau:

1. **Client gọi abstraction:** biểu thức `tvRemote.powerOn()` bắt đầu lời gọi trên đối tượng `AdvancedRemote`. Phương thức `powerOn()` được kế thừa từ `RemoteControl`.
2. **Abstraction nhận yêu cầu:** `RemoteControl.powerOn()` chạy và thực hiện `device.enable()`.
3. **Interface định tuyến theo đối tượng thực tế:** kiểu khai báo của trường là `Device`, nhưng tham chiếu đang trỏ đến `Television`.
4. **Concrete implementor thực thi:** dynamic dispatch chọn `Television.enable()`. Phương thức cập nhật trạng thái và in thông báo.
5. **Lời gọi kết thúc:** `Television.enable()` trả về `RemoteControl.powerOn()`, rồi `powerOn()` trả về client. Vì các phương thức này có kiểu trả về `void`, không có giá trị nghiệp vụ nào được truyền ngược.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as AdvancedRemote / RemoteControl
    participant T as Television
    C->>R: powerOn()
    Note over R: Chạy phương thức kế thừa RemoteControl.powerOn()
    R->>T: device.enable()
    Note over R,T: device có kiểu khai báo Device; đối tượng thực tế là Television
    T-->>R: Hoàn tất enable()
    R-->>C: powerOn() kết thúc
```

Điểm mấu chốt là abstraction quyết định **khi nào** cần thực hiện thao tác theo luồng điều khiển của nó, còn concrete implementor quyết định **thực hiện thao tác đó như thế nào** trên thiết bị cụ thể.

## Theo dõi lời gọi có nhiều bước

Phương thức `volumeUp()` thể hiện rõ hơn việc abstraction phối hợp nhiều lời gọi implementation:

```java
public final void volumeUp() {
    device.setVolume(device.getVolume() + 10);
}
```

Trình tự chạy:

1. Client gọi `tvRemote.volumeUp()`.
2. `RemoteControl.volumeUp()` gọi `device.getVolume()`.
3. Dynamic dispatch chọn `Television.getVolume()` và trả về `20`.
4. Abstraction tính mức mới là `30`.
5. `RemoteControl` gọi `device.setVolume(30)`.
6. Dynamic dispatch chọn `Television.setVolume(30)`; TV giới hạn giá trị trong khoảng `0..100`, cập nhật trạng thái và in kết quả.
7. Các lời gọi lần lượt kết thúc và quyền điều khiển trở lại client.

Abstraction biết chính sách tăng âm lượng thêm 10 đơn vị. Concrete implementor quản lý cách lưu và áp dụng mức âm lượng. Khi ghép `BasicRemote` với `Radio`, cùng một phương thức `volumeUp()` được dùng, nhưng `Radio.getVolume()` và `Radio.setVolume()` sẽ được gọi.

Với `tvRemote.mute()`, phương thức được khai báo trong `AdvancedRemote` gọi `device().setVolume(0)`. Lời gọi bắt đầu ở refined abstraction và vẫn được chuyển đến `Television.setVolume(0)` qua interface `Device`.

## Quan sát đường đi bằng debugger

Khi cần xác minh luồng cộng tác trong một chương trình thật, đặt breakpoint tại các vị trí sau:

| Vị trí | Điều cần quan sát |
|---|---|
| Dòng client gọi `powerOn()` | Biến remote đang tham chiếu đến refined abstraction nào? |
| `RemoteControl.powerOn()` | Phương thức abstraction nào nhận yêu cầu và trường `device` đang trỏ đến đối tượng nào? |
| `Device.enable()` | Kiểu khai báo là interface nào và kiểu runtime của receiver là gì? |
| `Television.enable()` hoặc `Radio.enable()` | Concrete implementor nào thực sự chạy và trạng thái nào được cập nhật? |
| Dòng sau lời gọi ở client | Luồng điều khiển đã quay về client chưa; có ngoại lệ nào được ném ra không? |

Trong cửa sổ Variables, kiểm tra `this`, `this.device` và kiểu runtime của đối tượng. Trong Call Stack, lần theo các frame từ concrete method trở lại abstraction rồi đến client. Tên hiển thị có thể khác nhau tùy IDE, nhưng các frame phản ánh đúng chuỗi gọi phương thức đang hoạt động.

Không phải lúc nào cũng có một frame riêng cho interface `Device`: interface chỉ khai báo hợp đồng, còn frame thực thi thuộc phương thức cụ thể như `Television.enable()`. Đây là biểu hiện bình thường của dynamic dispatch trong Java.

## Lời gọi và kết quả quay về như thế nào?

Ví dụ `powerOn()` không trả dữ liệu, nhưng một abstraction cũng có thể gọi implementation trả về kết quả:

```java
import java.util.Objects;

interface DeviceStatus {
    boolean isEnabled();
}

abstract class StatusRemote {
    private final DeviceStatus device;

    protected StatusRemote(DeviceStatus device) {
        this.device = Objects.requireNonNull(device);
    }

    public final boolean isDeviceEnabled() {
        return device.isEnabled();
    }
}
```

Trong trường hợp này, concrete implementor trả về `boolean`; abstraction có thể trả tiếp kết quả đó cho client hoặc dùng nó để quyết định bước tiếp theo. Đường đi của giá trị ngược với chiều gọi: concrete method trả về abstraction, sau đó abstraction trả về client.

Ngoại lệ unchecked cũng lan truyền ngược qua ngăn xếp lời gọi nếu không được bắt. Nếu một implementation có thể phát sinh lỗi thuộc hợp đồng, hãy định nghĩa rõ loại lỗi và cách abstraction hoặc client xử lý. Tránh nuốt ngoại lệ trong implementation vì client sẽ không biết thao tác đã thất bại.

## Kiểm tra sự độc lập của hai chiều qua luồng gọi

Khi đọc call stack, hãy kiểm tra các mối liên kết sau:

- Client gọi phương thức trên abstraction hoặc refined abstraction; nó không cần gọi trực tiếp `Television.enable()`.
- Abstraction gọi phương thức được khai báo trong `Device`; nó không cần kiểm tra `instanceof Television` hay `instanceof Radio`.
- Concrete implementor thực hiện hợp đồng mà không cần biết remote là `BasicRemote` hay `AdvancedRemote`.
- Composition root quyết định tổ hợp đối tượng; việc chọn thiết bị cụ thể không bị rải trong logic nghiệp vụ của remote.

Nếu `RemoteControl` tạo `new Television()` bên trong constructor, abstraction đã tự quyết định implementation và việc thay thiết bị trở nên khó hơn. Nếu `Television` cần kiểm tra loại remote để quyết định cách bật, hai chiều cũng đang biết chi tiết của nhau. Hãy đưa quyết định ghép đối tượng về client hoặc composition root và giữ hợp đồng `Device` tập trung vào thao tác của thiết bị.

## Dùng fake để xác minh đường ủy quyền

Có thể thay thiết bị thật bằng một fake ghi lại lời gọi. Điều này cho phép kiểm tra rằng abstraction chuyển đúng thao tác mà không cần thiết bị phần cứng:

```java
final class RecordingDevice implements Device {
    int volume = 20;
    int enableCalls;
    int disableCalls;

    @Override
    public void enable() {
        enableCalls++;
    }

    @Override
    public void disable() {
        disableCalls++;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        volume = level;
    }
}
```

Ví dụ kiểm tra ý tưởng:

```java
RecordingDevice fake = new RecordingDevice();
BasicRemote remote = new BasicRemote(fake);

remote.powerOn();
remote.volumeUp();

// Kỳ vọng: fake.enableCalls == 1
// Kỳ vọng: fake.volume == 30
```

Fake xác nhận abstraction đã ủy quyền đúng lời gọi và dữ liệu. Nó không chứng minh TV hoặc radio thật hoạt động đúng; mỗi concrete implementor vẫn cần được kiểm tra riêng ở mức phù hợp.

## Những dấu hiệu cho thấy luồng cộng tác đang sai

| Dấu hiệu khi đọc mã hoặc Call Stack | Vấn đề có thể có | Hướng xem xét |
|---|---|---|
| Client gọi trực tiếp lớp như `Television` ở nhiều nơi | Client biết implementation cụ thể và bị gắn với nó. | Để client làm việc qua abstraction khi đó là giao diện nghiệp vụ mong muốn. |
| `RemoteControl` tự khởi tạo `Television` hoặc `Radio` | Abstraction kiểm soát việc chọn concrete implementor. | Tiêm `Device` qua constructor hoặc factory. |
| `RemoteControl` có `if/else` theo loại thiết bị | Abstraction biết chi tiết từng implementation. | Chuyển hành vi riêng của thiết bị vào concrete implementor qua hợp đồng phù hợp. |
| Concrete implementor kiểm tra loại remote | Implementation phụ thuộc ngược vào abstraction. | Rà soát hợp đồng để chỉ chứa thao tác mà thiết bị cần cung cấp. |
| Một thao tác đi qua nhiều lớp trung gian không bổ sung trách nhiệm | Luồng ủy quyền khó theo dõi và tăng độ phức tạp. | Giữ mỗi lớp chịu một phần trách nhiệm rõ ràng. |

Không phải mọi lời gọi trực tiếp đều sai: client có thể cần khởi tạo hoặc cấu hình concrete implementor tại composition root. Điều cần xem xét là các lời gọi nghiệp vụ thường xuyên có đang bỏ qua ranh giới Bridge hay không.

## Tóm tắt cách đọc một luồng Bridge

Khi được yêu cầu giải thích một thao tác, hãy lần lượt xác định: client gọi phương thức nào; đối tượng receiver thuộc abstraction nào; abstraction giữ interface implementation nào; tham chiếu đó đang trỏ đến concrete object nào; dynamic dispatch chọn phương thức cụ thể nào; và kết quả hoặc ngoại lệ quay lại qua những frame nào. Nếu có thể trả lời các câu hỏi này bằng mã và call stack, bạn đã hiểu luồng cộng tác thực tế giữa hai chiều của Bridge.
