# Xây dựng BasicRemote và AdvancedRemote trên cùng hợp đồng Device

Mẫu Bridge có thể được minh họa bằng một bộ điều khiển từ xa và nhiều thiết bị. Người dùng muốn thao tác với thiết bị qua những chức năng cấp cao như bật/tắt nguồn, tăng âm lượng hoặc tắt tiếng. TV và radio đều hỗ trợ các thao tác nền tảng đó, nhưng cách chúng thực hiện có thể khác nhau.

Nếu tạo một lớp riêng cho từng cặp điều khiển và thiết bị, số lớp sẽ tăng theo số tổ hợp. Ví dụ, với hai loại điều khiển `BasicRemote`, `AdvancedRemote` và hai thiết bị `Tv`, `Radio`, cách ghép bằng kế thừa có thể dẫn đến `BasicRemoteForTv`, `BasicRemoteForRadio`, `AdvancedRemoteForTv` và `AdvancedRemoteForRadio`.

Bridge tách hai chiều biến thể. Phía điều khiển cung cấp API mà người dùng sử dụng; phía thiết bị cung cấp hợp đồng chung `Device`. `BasicRemote` và `AdvancedRemote` cùng làm việc với `Device`, còn `Tv` và `Radio` cùng thực hiện hợp đồng đó. Nhờ composition, ta có thể ghép bất kỳ loại điều khiển nào với bất kỳ thiết bị tương thích nào.

## 1. Xác định hai chiều biến thể

Trước khi viết lớp, hãy xác định những gì có thể thay đổi độc lập:

| Chiều | Các biến thể trong ví dụ | Câu hỏi mà chiều này giải quyết |
|---|---|---|
| Abstraction | `BasicRemote`, `AdvancedRemote` | Người dùng có những chức năng điều khiển nào? |
| Implementation | `Tv`, `Radio` | Thiết bị thực hiện các thao tác nguồn và âm lượng ra sao? |

Phía abstraction có thể tiếp tục mở rộng. Chẳng hạn, một `VoiceRemote` có thể bổ sung lệnh bằng giọng nói. Phía implementation cũng có thể mở rộng với `Projector`, `Speaker` hoặc một thiết bị khác có cùng khả năng nền tảng.

Điểm kết nối là hợp đồng `Device`. Điều khiển chỉ dựa vào các thao tác mà hợp đồng công bố; nó không cần biết đang giao tiếp với TV hay radio.

## 2. Thiết kế hợp đồng Device

Trong ví dụ này, thiết bị hỗ trợ các thao tác nền tảng:

- Bật nguồn.
- Tắt nguồn.
- Kiểm tra trạng thái nguồn.
- Đọc âm lượng.
- Đặt âm lượng.

Ta khai báo những thao tác đó bằng một interface Java:

~~~java
interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int volume);
}
~~~

`Device` là vai trò **Implementor** trong Bridge. Nó mô tả những gì một thiết bị tương thích phải cung cấp. Hợp đồng cũng cần có ngữ nghĩa rõ ràng:

| Phương thức | Quy ước |
|---|---|
| `powerOn()` | Sau khi gọi thành công, `isOn()` trả về `true` |
| `powerOff()` | Sau khi gọi thành công, `isOn()` trả về `false` |
| `isOn()` | Trả về trạng thái nguồn hiện tại |
| `getVolume()` | Trả về âm lượng trong khoảng từ 0 đến 100 |
| `setVolume(int)` | Chấp nhận giá trị từ 0 đến 100; giá trị ngoài khoảng bị từ chối bằng `IllegalArgumentException` |

Các quy ước này quan trọng vì `RemoteControl` sẽ dựa vào chúng. Nếu một thiết bị dùng thang âm lượng 0–10 còn thiết bị khác dùng 0–100 mà không chuyển đổi, cùng một lệnh tăng âm lượng sẽ có ý nghĩa khác nhau. Có thể dùng thang đo nội bộ khác nhau, nhưng ConcreteImplementor phải chuyển đổi để đáp ứng hợp đồng chung.

## 3. Cài đặt ConcreteImplementor cho TV và radio

`Tv` và `Radio` là hai **ConcreteImplementor**. Cả hai thực hiện `Device`, nhưng có thể duy trì trạng thái và gọi phần cứng theo cách riêng.

~~~java
final class Tv implements Device {
    private boolean on;
    private int volume = 20;

    @Override
    public void powerOn() {
        on = true;
        System.out.println("TV: bật nguồn");
    }

    @Override
    public void powerOff() {
        on = false;
        System.out.println("TV: tắt nguồn");
    }

    @Override
    public boolean isOn() {
        return on;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int volume) {
        validateVolume(volume);
        this.volume = volume;
        System.out.println("TV: âm lượng = " + this.volume);
    }

    private void validateVolume(int volume) {
        if (volume < 0 || volume > 100) {
            throw new IllegalArgumentException(
                    "volume must be between 0 and 100"
            );
        }
    }
}

final class Radio implements Device {
    private boolean on;
    private int volume = 10;

    @Override
    public void powerOn() {
        on = true;
        System.out.println("Radio: bật nguồn");
    }

    @Override
    public void powerOff() {
        on = false;
        System.out.println("Radio: tắt nguồn");
    }

    @Override
    public boolean isOn() {
        return on;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int volume) {
        if (volume < 0 || volume > 100) {
            throw new IllegalArgumentException(
                    "volume must be between 0 and 100"
            );
        }
        this.volume = volume;
        System.out.println("Radio: âm lượng = " + this.volume);
    }
}
~~~

Hai lớp đều có trạng thái nguồn và âm lượng trong ví dụ minh họa. Trong hệ thống thực tế, `Tv.powerOn()` có thể gọi SDK điều khiển TV qua mạng, còn `Radio.powerOn()` có thể gửi lệnh đến thiết bị âm thanh. Các chi tiết đó thuộc ConcreteImplementor; hợp đồng `Device` vẫn giữ nguyên.

`setVolume()` tuân theo cùng một miền giá trị. Cách xác thực được lặp lại trong hai lớp để minh họa rằng mỗi implementation phải bảo vệ hợp đồng của mình. Trong mã thực tế, có thể đưa phép kiểm tra chung vào một hàm dùng chung nếu điều đó không làm các lớp phụ thuộc không cần thiết vào nhau.

## 4. Xây dựng Abstraction RemoteControl bằng composition

`RemoteControl` là **Abstraction**. Nó giữ một tham chiếu đến `Device` và điều phối thao tác cấp cao bằng cách gọi các phương thức của hợp đồng đó.

~~~java
abstract class RemoteControl {
    private Device device;

    protected RemoteControl(Device device) {
        connect(device);
    }

    public final void connect(Device device) {
        this.device = java.util.Objects.requireNonNull(device, "device");
    }

    public final void pressPower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    protected final void changeVolume(int delta) {
        int nextVolume = device.getVolume() + delta;
        setVolume(nextVolume);
    }

    protected final void setVolume(int volume) {
        int boundedVolume = Math.max(0, Math.min(100, volume));
        device.setVolume(boundedVolume);
    }
}
~~~

Có ba điểm đáng chú ý:

1. Trường `device` có kiểu `Device`, không phải `Tv` hoặc `Radio`.
2. `RemoteControl` dùng composition: nó giữ một đối tượng `Device` và ủy quyền thao tác cho đối tượng đó.
3. Phương thức `connect()` cho phép thay thiết bị trong lúc chạy. Nếu ứng dụng không cần thay đổi backend sau khi khởi tạo, có thể dùng trường `final` và bỏ phương thức này để ràng buộc một thiết bị trong suốt vòng đời điều khiển.

`changeVolume()` cộng mức thay đổi vào âm lượng hiện tại rồi giới hạn kết quả trong khoảng hợp lệ. Vì vậy, `BasicRemote` và `AdvancedRemote` không cần tự xử lý giới hạn 0–100. Lớp thiết bị vẫn kiểm tra miền giá trị để bảo vệ hợp đồng ngay cả khi được gọi từ một client khác.

## 5. Xây dựng BasicRemote và AdvancedRemote

Hai lớp điều khiển là các **RefinedAbstraction**. Chúng kế thừa API và cơ chế ủy quyền từ `RemoteControl`, sau đó bổ sung cách điều khiển riêng.

~~~java
final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }

    public void volumeUp() {
        changeVolume(10);
    }

    public void volumeDown() {
        changeVolume(-10);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void volumeUp() {
        changeVolume(5);
    }

    public void volumeDown() {
        changeVolume(-5);
    }

    public void mute() {
        setVolume(0);
    }
}
~~~

`BasicRemote` thay đổi âm lượng theo bước 10. `AdvancedRemote` thay đổi theo bước 5 và bổ sung thao tác tắt tiếng. Cả hai sử dụng cùng `Device` nên không cần tạo phiên bản riêng cho từng thiết bị.

Trong ví dụ này, `RemoteControl` là lớp cơ sở của phía abstraction. `BasicRemote` và `AdvancedRemote` kế thừa nó để mở rộng các chức năng điều khiển. Quan hệ kế thừa chỉ diễn ra bên trong phía abstraction; quan hệ giữa abstraction và implementation vẫn là composition qua trường `device`.

## 6. Kết hợp các loại điều khiển với thiết bị

Ta có thể kết hợp mỗi remote với mỗi device:

| | `Tv` | `Radio` |
|---|---|---|
| `BasicRemote` | Điều khiển TV cơ bản | Điều khiển radio cơ bản |
| `AdvancedRemote` | Điều khiển TV nâng cao | Điều khiển radio nâng cao |

Ví dụ sử dụng:

~~~java
public class RemoteBridgeDemo {
    public static void main(String[] args) {
        Device tv = new Tv();
        Device radio = new Radio();

        BasicRemote basic = new BasicRemote(tv);
        basic.pressPower();
        basic.volumeUp();

        // Cùng BasicRemote có thể kết nối sang radio.
        basic.connect(radio);
        basic.pressPower();
        basic.volumeDown();

        AdvancedRemote advanced = new AdvancedRemote(tv);
        advanced.pressPower();
        advanced.volumeUp();
        advanced.mute();

        // AdvancedRemote cũng dùng được với radio.
        advanced.connect(radio);
        advanced.pressPower();
        advanced.volumeUp();
    }
}
~~~

Khi gọi `basic.pressPower()`, `RemoteControl` đọc trạng thái qua `Device.isOn()`. Nếu thiết bị đang tắt, nó gọi `Device.powerOn()`; đối tượng thực tế là `Tv` nên `Tv.powerOn()` được thực thi. Khi `basic.connect(radio)` được gọi, tham chiếu chuyển sang `Radio`. Những lời gọi sau đó đi đến `Radio` mà không cần sửa `BasicRemote`.

Tương tự, `AdvancedRemote.mute()` gọi `setVolume(0)` trong abstraction. Phương thức này ủy quyền đến `Device.setVolume(0)`, rồi TV hoặc radio tự thực hiện thay đổi theo cách của nó.

## 7. Theo dõi các vai trò trong Bridge

Sơ đồ lớp tổng quát:

~~~mermaid
classDiagram
    class RemoteControl {
        -Device device
        +connect(Device)
        +pressPower()
        #changeVolume(delta)
        #setVolume(volume)
    }
    class BasicRemote {
        +volumeUp()
        +volumeDown()
    }
    class AdvancedRemote {
        +volumeUp()
        +volumeDown()
        +mute()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +isOn()
        +getVolume()
        +setVolume(volume)
    }
    class Tv
    class Radio
    RemoteControl *--> Device : composition
    BasicRemote --|> RemoteControl
    AdvancedRemote --|> RemoteControl
    Tv ..|> Device
    Radio ..|> Device
~~~

| Thành phần | Vai trò trong Bridge | Trách nhiệm |
|---|---|---|
| `RemoteControl` | Abstraction | Giữ tham chiếu `Device` và điều phối thao tác chung |
| `BasicRemote` | RefinedAbstraction | Cung cấp điều khiển cơ bản |
| `AdvancedRemote` | RefinedAbstraction | Bổ sung chức năng như tắt tiếng |
| `Device` | Implementor | Khai báo thao tác nền tảng cho điều khiển |
| `Tv` | ConcreteImplementor | Thực hiện thao tác trên TV |
| `Radio` | ConcreteImplementor | Thực hiện thao tác trên radio |

## 8. Vì sao không tạo lớp cho từng cặp?

Nếu dùng kế thừa để ghép từng điều khiển với từng thiết bị, với hai loại điều khiển và hai loại thiết bị ta cần bốn lớp kết hợp. Khi có năm loại điều khiển và sáu loại thiết bị, số lớp kết hợp có thể tăng lên 30.

Với Bridge, mỗi chiều được mở rộng riêng:

- Thêm `VoiceRemote` bằng cách kế thừa `RemoteControl`.
- Thêm `Projector` bằng cách triển khai `Device`.
- Sau đó kết hợp `VoiceRemote` với `Projector` qua constructor mà không tạo lớp `VoiceRemoteForProjector`.

Nếu có `m` biến thể abstraction và `n` concrete implementation, cách ghép bằng kế thừa có thể cần đến `m × n` lớp. Bridge duy trì các lớp ở hai phía theo quy mô gần `m + n` (chưa tính lớp cơ sở và các lớp hỗ trợ). Đây là lợi ích khi cả hai chiều thực sự cần mở rộng độc lập.

## 9. Những quy tắc thiết kế cần giữ

**Giữ hợp đồng Device ở mức thao tác nền tảng.** Không thêm phương thức `showChannelGuide()` vào `Device` nếu chỉ TV hỗ trợ mà radio không có khái niệm tương ứng. Nếu có các nhóm khả năng tùy chọn, có thể tách interface theo khả năng như `ChannelSelectable` và để abstraction phù hợp sử dụng khi cần.

**Đừng để RemoteControl kiểm tra lớp cụ thể.** Các nhánh `if (device instanceof Tv)` hoặc `if (device instanceof Radio)` làm abstraction phụ thuộc vào concrete implementation. Nếu thao tác cần thiết cho mọi thiết bị, hãy đặt nó vào hợp đồng chung. Nếu chỉ một số thiết bị hỗ trợ, biểu diễn khả năng đó rõ ràng.

**Giữ ngữ nghĩa nhất quán.** Cùng một lệnh `setVolume(50)` phải mang ý nghĩa cùng mức âm lượng theo hợp đồng ở mọi thiết bị. ConcreteImplementor chịu trách nhiệm chuyển đổi sang thang đo nội bộ nếu phần cứng sử dụng cách biểu diễn khác.

**Quyết định rõ việc thay thiết bị.** `connect()` phù hợp khi người dùng có thể ghép lại remote với thiết bị trong lúc chạy. Nếu kết nối phải cố định, dùng trường `final` và chỉ nhận `Device` qua constructor. Không nên thay backend giữa một chuỗi thao tác đang diễn ra nếu việc đó làm mất tính nhất quán của phiên điều khiển.

**Không đưa logic điều khiển vào TV hoặc radio.** `Tv` và `Radio` chịu trách nhiệm bật/tắt hoặc thay đổi âm lượng. Quyết định một remote có bước tăng 5 hay 10, hoặc có chức năng mute hay không, thuộc về phía abstraction.

## 10. Kiểm thử hai chiều độc lập

Có thể kiểm tra Bridge bằng cách xác nhận từng phía mở rộng mà không sửa phía còn lại.

### Kiểm thử phía implementation

- `Tv` thực hiện đúng `powerOn`, `powerOff` và trạng thái `isOn`.
- `Radio` thực hiện cùng quy ước trạng thái.
- Cả hai trả về âm lượng trong khoảng 0–100.
- Cả hai từ chối giá trị âm hoặc lớn hơn 100.

### Kiểm thử phía abstraction

- `BasicRemote` tăng và giảm âm lượng theo bước 10.
- `AdvancedRemote` tăng và giảm theo bước 5.
- `AdvancedRemote.mute()` đặt âm lượng về 0.
- Cả hai remote điều khiển được một `Tv` và một `Radio`.
- Sau khi `connect()` sang thiết bị khác, lệnh tiếp theo được gửi đến thiết bị mới.

Một cách hữu ích là tạo một `FakeDevice` triển khai `Device` để ghi nhận các lời gọi. Khi đó, ta có thể kiểm tra `BasicRemote` và `AdvancedRemote` mà không cần thiết bị vật lý. Sau đó, chạy kiểm thử riêng cho `Tv` và `Radio` để xác nhận từng ConcreteImplementor thực hiện đúng hợp đồng.

## 11. Khi nào nên dùng cấu trúc này?

Bridge phù hợp khi ứng dụng có nhiều loại điều khiển và nhiều loại thiết bị, đồng thời cả hai chiều có khả năng phát triển độc lập. Nó đặc biệt hữu ích khi các tổ hợp kế thừa bắt đầu tăng nhanh hoặc khi muốn thay thiết bị mà không thay đổi chức năng điều khiển.

Nếu chỉ có một remote cố định và một thiết bị cố định, việc tạo nhiều lớp và interface có thể chưa cần thiết. Hãy áp dụng Bridge khi sự độc lập giữa hai chiều đem lại lợi ích thực tế: thêm loại điều khiển không phải sửa các thiết bị, và thêm thiết bị không phải tạo lại mọi loại điều khiển.

Khi đọc mã Java, hãy xác định vai trò theo quan hệ: `RemoteControl` giữ một `Device`, `BasicRemote` và `AdvancedRemote` mở rộng abstraction, còn `Tv` và `Radio` thực hiện hợp đồng `Device`. Chính mối nối bằng composition này giúp hai phía kết hợp được mà không bị ràng buộc vào từng cặp lớp cụ thể.
