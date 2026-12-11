# Kiểm tra tham số đầu vào và giữ tham chiếu implementation bằng final khi phù hợp

Trong Bridge, phía **Abstraction** giữ một tham chiếu đến **Implementor** để ủy quyền thao tác nền tảng. Khi viết Java, hai quyết định nhỏ ảnh hưởng trực tiếp đến độ tin cậy của mối nối này: kiểm tra dữ liệu ngay tại ranh giới nhận đầu vào và quyết định tham chiếu implementation có cần thay đổi sau khi khởi tạo hay không.

Nếu một remote được tạo với `Device` là `null`, lỗi sẽ xuất hiện muộn khi người dùng nhấn nút. Nếu remote luôn gắn với một thiết bị trong suốt vòng đời, một trường `final` diễn đạt chính xác ràng buộc đó và ngăn việc vô tình thay tham chiếu. Nếu sản phẩm cần ghép lại remote với thiết bị khác trong lúc chạy, tham chiếu có thể thay đổi, nhưng thao tác thay thế cần kiểm tra đầu vào và có quy tắc đồng bộ rõ ràng.

Bài học này trình bày cách kiểm tra constructor và tham số phương thức, phân biệt dữ liệu bị từ chối với thao tác có giới hạn, giữ tham chiếu `Device` bằng `final`, và chọn thiết kế có thể kết nối lại khi yêu cầu thực sự cần.

## 1. Kiểm tra đầu vào ở ranh giới nhận dữ liệu

Một đối tượng nên được tạo ở trạng thái hợp lệ. Với Bridge, constructor của abstraction là nơi nhận dependency `Implementor`, vì vậy cần kiểm tra tham chiếu ngay khi khởi tạo.

~~~java
import java.util.Objects;

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }
}
~~~

`Objects.requireNonNull` ném `NullPointerException` ngay tại constructor nếu caller truyền `null`. Thông báo `"device"` giúp xác định tham số nào bị thiếu. Nhờ kiểm tra sớm, mọi `RemoteControl` đã được tạo đều có một đối tượng `Device` hợp lệ theo hợp đồng kiểu dữ liệu.

Đây là cách kiểm tra dependency bắt buộc. Nếu một tham số thực sự được phép vắng mặt, hãy biểu diễn điều đó rõ bằng một kiểu trạng thái hoặc API riêng. Không dùng `null` như một giá trị mặc định ngầm nếu đối tượng không thể hoạt động khi thiếu dependency.

### Chọn ngoại lệ phù hợp

| Trường hợp | Cách xử lý thường dùng | Lý do |
|---|---|---|
| Dependency bắt buộc là `null` | `Objects.requireNonNull` | Đối tượng không thể được tạo đúng nếu thiếu dependency |
| Tham số nằm ngoài miền hợp lệ | `IllegalArgumentException` | Caller cung cấp dữ liệu không hợp lệ |
| Trạng thái nội bộ hoặc kết quả vi phạm hợp đồng | `IllegalStateException` | Đối tượng hoặc implementation không đáp ứng điều kiện đã cam kết |
| Backend gặp lỗi kỹ thuật | Exception theo hợp đồng, giữ nguyên nguyên nhân | Không để abstraction phụ thuộc exception riêng của backend |

Không dùng `assert` để kiểm tra đầu vào công khai. Assertion có thể bị tắt khi chạy Java; các điều kiện do caller cung cấp phải được kiểm tra bằng logic thực thi thông thường.

## 2. Kiểm tra tham số theo hợp đồng

Mỗi phương thức cần xác định rõ miền giá trị được chấp nhận. Ví dụ, hợp đồng `Device` có thể quy định âm lượng từ 0 đến 100:

~~~java
interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();

    // Giá trị ngoài khoảng 0..100 phải bị từ chối.
    void setVolume(int volume);
}
~~~

Một hàm dùng chung có thể xác thực miền giá trị:

~~~java
final class VolumeRange {
    private VolumeRange() {
    }

    static int requireValid(int volume) {
        if (volume < 0 || volume > 100) {
            throw new IllegalArgumentException(
                    "volume must be between 0 and 100"
            );
        }
        return volume;
    }
}
~~~

Các ConcreteImplementor gọi hàm này ở constructor hoặc phương thức nhận âm lượng:

~~~java
final class Tv implements Device {
    private boolean on;
    private int volume;

    Tv(int initialVolume) {
        this.volume = VolumeRange.requireValid(initialVolume);
    }

    @Override
    public void powerOn() {
        on = true;
    }

    @Override
    public void powerOff() {
        on = false;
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
        this.volume = VolumeRange.requireValid(volume);
    }
}
~~~

`Tv` từ chối âm lượng ban đầu không hợp lệ và cũng từ chối giá trị sai khi caller gọi `setVolume`. Constructor không cho phép một TV tồn tại với trạng thái ban đầu nằm ngoài hợp đồng.

Một thiết bị khác thực hiện cùng hợp đồng:

~~~java
final class Radio implements Device {
    private boolean on;
    private int volume;

    Radio(int initialVolume) {
        this.volume = VolumeRange.requireValid(initialVolume);
    }

    @Override
    public void powerOn() {
        on = true;
    }

    @Override
    public void powerOff() {
        on = false;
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
        this.volume = VolumeRange.requireValid(volume);
    }
}
~~~

Việc kiểm tra ở ConcreteImplementor rất quan trọng vì `Device` có thể được sử dụng bởi nhiều abstraction hoặc client khác. Không nên giả định mọi lời gọi đều đi qua một `RemoteControl` đã kiểm tra trước.

## 3. Phân biệt từ chối dữ liệu và giới hạn thao tác

Kiểm tra dữ liệu không đồng nghĩa với việc mọi giá trị vượt giới hạn đều phải bị từ chối ở mọi tầng. Hãy xem xét ý nghĩa của thao tác đối với người dùng.

- Với API đặt một giá trị cụ thể như `setVolume(120)`, hợp đồng có thể yêu cầu từ chối bằng `IllegalArgumentException`, vì caller đã yêu cầu một trạng thái không hợp lệ.
- Với nút tăng âm lượng, người dùng thường mong muốn âm lượng dừng ở mức tối đa. Abstraction có thể giới hạn kết quả trong khoảng 0–100 trước khi gọi `Device`.
- Với một tham số bắt buộc như `Device`, không có giá trị thay thế hợp lệ; constructor phải từ chối `null`.

Ví dụ, remote có thể triển khai bước tăng âm lượng như sau:

~~~java
protected final void changeVolume(int delta) {
    int current = device.getVolume();
    if (current < 0 || current > 100) {
        throw new IllegalStateException(
                "Device returned a volume outside the contract"
        );
    }
    long requested = (long) current + delta;
    int bounded = (int) Math.max(0L, Math.min(100L, requested));
    device.setVolume(bounded);
}
~~~

Việc dùng `long` khi cộng giúp tránh tràn số nếu `delta` có giá trị rất lớn. Sau đó, abstraction giới hạn kết quả về miền hợp lệ trước khi gửi đến thiết bị. Còn `Device.setVolume` vẫn từ chối dữ liệu sai nếu được gọi trực tiếp từ nơi khác.

Quy tắc này cần được ghi rõ trong API. Đừng âm thầm chuyển đổi một giá trị sai nếu caller cần biết rằng yêu cầu ban đầu không hợp lệ. Giới hạn giá trị phù hợp với thao tác tăng/giảm theo bước; từ chối giá trị phù hợp với thao tác đặt chính xác.

## 4. Giữ tham chiếu implementation bằng final

Nếu một remote được gắn với một thiết bị tại thời điểm tạo và không có yêu cầu kết nối lại, hãy khai báo tham chiếu `Device` là `final`:

~~~java
import java.util.Objects;

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public final void pressPower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    protected final void setVolume(int volume) {
        device.setVolume(VolumeRange.requireValid(volume));
    }

    protected final void changeVolume(int delta) {
        int current = device.getVolume();
        if (current < 0 || current > 100) {
            throw new IllegalStateException(
                    "Device returned a volume outside the contract"
            );
        }
        long requested = (long) current + delta;
        int bounded = (int) Math.max(0L, Math.min(100L, requested));
        device.setVolume(bounded);
    }
}

final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }

    public void volumeUp() {
        changeVolume(10);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}
~~~

Trường `device` chỉ được gán trong constructor. Sau khi đối tượng `RemoteControl` được tạo, mã trong lớp không thể vô tình gán một implementation khác vào trường này.

Điều đó giúp:

- **Giữ liên kết ổn định:** mọi thao tác của remote đều đi qua cùng một tham chiếu implementation.
- **Đơn giản hóa suy luận:** không cần kiểm tra remote đã được kết nối hay chưa sau khi constructor thành công.
- **Giảm trạng thái có thể thay đổi:** ít đường đi có thể làm đối tượng rơi vào trạng thái không mong muốn.
- **Làm rõ ý định:** người đọc biết remote được cấu hình một lần khi tạo.

`final` ở đây áp dụng cho tham chiếu. Nó không làm cho đối tượng `Device` trở nên bất biến. TV vẫn có thể bật/tắt, thay đổi âm lượng và cập nhật trạng thái nội bộ. Remote chỉ không thể đổi tham chiếu từ TV sang radio sau khi đã được tạo.

## 5. Ghép các remote với nhiều implementation

Khi tham chiếu được cố định, muốn dùng loại điều khiển với thiết bị khác thì tạo một remote mới và truyền implementation mong muốn vào constructor:

~~~java
Device tv = new Tv(20);
Device radio = new Radio(15);

BasicRemote basicForTv = new BasicRemote(tv);
AdvancedRemote advancedForRadio = new AdvancedRemote(radio);

basicForTv.pressPower();
basicForTv.volumeUp();

advancedForRadio.mute();
~~~

`BasicRemote` không phụ thuộc vào lớp `Tv`; `AdvancedRemote` cũng không phụ thuộc vào lớp `Radio`. Cả hai chỉ nhận `Device`. Đây là điểm nối của Bridge: phía abstraction được mở rộng độc lập, còn phía implementation có thể được thay bằng một đối tượng tương thích tại thời điểm lắp ráp.

Nếu ứng dụng cần chuyển thiết bị trong lúc chạy, hãy tạo một remote mới khi có thể. Cách này giữ mỗi đối tượng có một liên kết ổn định và giúp việc thay đổi cấu hình diễn ra ở nơi lắp ráp đối tượng.

## 6. Khi nào nên cho phép thay implementation lúc chạy?

Có những ứng dụng cần một remote kết nối đến nhiều thiết bị theo thao tác của người dùng. Khi đó, tham chiếu không thể là `final`. Có thể dùng một phương thức thay thế được kiểm tra đầu vào:

~~~java
abstract class ReconnectableRemoteControl {
    private Device device;

    protected ReconnectableRemoteControl(Device device) {
        connect(device);
    }

    public final void connect(Device nextDevice) {
        this.device = java.util.Objects.requireNonNull(
                nextDevice,
                "nextDevice"
        );
    }

    protected final Device currentDevice() {
        return device;
    }
}
~~~

Thiết kế này cho phép thay implementation trong lúc chạy. Tuy nhiên, nó có thêm một trạng thái thay đổi: remote có thể trỏ đến thiết bị cũ hoặc thiết bị mới tùy thời điểm gọi `connect()`.

Trước khi chọn cách này, hãy trả lời:

- Người dùng hoặc ứng dụng có thực sự cần đổi thiết bị sau khi remote được tạo không?
- Có cần bảo đảm một chuỗi thao tác luôn đi đến cùng một thiết bị không?
- Có thể có nhiều luồng gọi `connect()` và thao tác điều khiển cùng lúc không?
- Ai chịu trách nhiệm quản lý vòng đời của thiết bị cũ và thiết bị mới?

Nếu nhiều luồng có thể thay và sử dụng tham chiếu đồng thời, cần có chính sách đồng bộ. `volatile` có thể giúp các luồng nhìn thấy tham chiếu mới nhất, nhưng không tự làm cho một chuỗi thao tác gồm đọc trạng thái rồi bật/tắt trở thành nguyên tử. Một lựa chọn là `AtomicReference<Device>` và mỗi thao tác lấy một snapshot của tham chiếu trước khi thực hiện:

~~~java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class SwitchableRemote {
    private final AtomicReference<Device> device;

    SwitchableRemote(Device initialDevice) {
        device = new AtomicReference<>(
                Objects.requireNonNull(initialDevice, "initialDevice")
        );
    }

    void connect(Device nextDevice) {
        device.set(Objects.requireNonNull(nextDevice, "nextDevice"));
    }

    void pressPower() {
        Device selected = device.get();
        if (selected.isOn()) {
            selected.powerOff();
        } else {
            selected.powerOn();
        }
    }
}
~~~

Snapshot bảo đảm một lần gọi `pressPower()` dùng cùng một tham chiếu cho cả thao tác đọc và thao tác ghi. Nó không bảo đảm các thao tác phần cứng của chính thiết bị là thread-safe; điều đó vẫn thuộc hợp đồng và implementation của `Device`.

Ngay cả khi tham chiếu được đọc một lần, hai luồng cùng gọi `pressPower()` vẫn có thể đọc cùng một trạng thái rồi cùng gửi một lệnh. Nếu cần bảo đảm thao tác bật/tắt là nguyên tử giữa nhiều luồng, phải đồng bộ thao tác trên thiết bị hoặc thiết kế một phương thức nguyên tử trong hợp đồng `Device`.

Chỉ đưa cơ chế đồng bộ vào khi có yêu cầu đa luồng thực tế. Với một remote được cấu hình một lần, trường `final` thường đơn giản và dễ kiểm soát hơn.

## 7. Kiểm tra tham số ở những vị trí nào?

Không cần lặp lại mọi phép kiểm tra trong mọi phương thức. Hãy đặt kiểm tra tại ranh giới chịu trách nhiệm bảo vệ điều kiện:

| Vị trí | Điều cần kiểm tra | Ví dụ |
|---|---|---|
| Constructor Abstraction | Dependency bắt buộc | `Device` không được `null` |
| Constructor ConcreteImplementor | Cấu hình và trạng thái ban đầu | Âm lượng ban đầu từ 0 đến 100 |
| Phương thức công khai của Implementor | Tham số caller có thể truyền trực tiếp | `setVolume` từ chối giá trị ngoài khoảng |
| Value object | Bất biến của dữ liệu | Tên thiết bị hoặc mã định danh không rỗng |
| Ranh giới backend | Lỗi kỹ thuật và kết quả từ công nghệ | Chuyển `IOException` thành exception theo hợp đồng |

Sau khi một lớp đã kiểm tra và bảo đảm bất biến của chính nó, các lớp bên trong có thể dựa vào hợp đồng đó. Ví dụ, `RemoteControl` có thể giả định `Device.getVolume()` luôn trả về giá trị 0–100 nếu đó là cam kết của `Device`. Nếu implementation trả giá trị ngoài miền, đó là vi phạm hợp đồng và cần được xử lý như lỗi trạng thái.

Không nên chỉ kiểm tra ở abstraction rồi để ConcreteImplementor công khai nhận dữ liệu sai. Một `Device` có thể được sử dụng trực tiếp ở nơi khác mà không qua remote.

## 8. Kiểm thử validation và tính ổn định của tham chiếu

Có thể dùng JUnit 5 để kiểm tra các điều kiện quan trọng:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class RemoteControlValidationTest {
    @Test
    void rejectsNullDevice() {
        assertThrows(
                NullPointerException.class,
                () -> new BasicRemote(null)
        );
    }

    @Test
    void rejectsInvalidInitialVolume() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Tv(101)
        );
    }

    @Test
    void deviceRejectsInvalidVolume() {
        Device tv = new Tv(20);
        assertThrows(
                IllegalArgumentException.class,
                () -> tv.setVolume(-1)
        );
    }

    @Test
    void volumeUpStopsAtMaximum() {
        Device tv = new Tv(95);
        BasicRemote remote = new BasicRemote(tv);

        remote.volumeUp();

        assertEquals(100, tv.getVolume());
    }
}
~~~

Các test trên giả định `Tv`, `Device`, `BasicRemote` và `VolumeRange` được đặt trong cùng package hoặc được khai báo với phạm vi truy cập phù hợp. Chúng minh họa bốn điều: dependency null bị từ chối ngay khi tạo, trạng thái ban đầu sai bị từ chối, implementation bảo vệ hợp đồng khi được gọi trực tiếp, và thao tác tăng âm lượng được giới hạn theo ý nghĩa của nút điều khiển.

Để kiểm tra việc thay implementation, có thể dùng một `FakeDevice` ghi lại số lần gọi `powerOn`, `powerOff` và `setVolume`. Với remote có tham chiếu `final`, xác nhận mọi thao tác tiếp tục đi đến thiết bị được truyền vào constructor. Với remote có `connect()`, xác nhận sau khi thay thiết bị thì các thao tác tiếp theo đi đến đối tượng mới.

## 9. Những lỗi thiết kế thường gặp

**Không kiểm tra dependency trong constructor.** Remote được tạo thành công nhưng giữ `null`; lỗi chỉ xuất hiện khi người dùng thao tác. Hãy từ chối dependency bắt buộc ngay khi nhận.

**Dùng `final` rồi nhầm rằng thiết bị bất biến.** `final` ngăn gán lại tham chiếu, không ngăn đối tượng thay đổi trạng thái. Nếu cần bảo vệ trạng thái thiết bị, phải thiết kế đồng bộ và quyền truy cập riêng.

**Để trường mutable dù không có yêu cầu reconnect.** Một tham chiếu thay đổi tạo thêm trạng thái và khiến việc kiểm tra hành vi phức tạp hơn. Nếu thiết bị được chọn khi khởi tạo, dùng `final`.

**Giới hạn mọi đầu vào mà không thông báo.** Một lệnh đặt âm lượng 150 có thể là lỗi dữ liệu cần từ chối. Chỉ giới hạn khi ý nghĩa thao tác yêu cầu, như nút tăng âm lượng tại ngưỡng tối đa.

**Chỉ kiểm tra ở abstraction.** ConcreteImplementor vẫn phải bảo vệ hợp đồng khi được gọi trực tiếp từ một client khác.

**Dùng `volatile` như giải pháp đồng bộ hoàn chỉnh.** `volatile` bảo đảm khả năng nhìn thấy giá trị tham chiếu mới, nhưng không làm các chuỗi thao tác trên thiết bị trở thành nguyên tử. Chọn cơ chế đồng bộ dựa trên thao tác cần bảo vệ.

## 10. Checklist trước khi hoàn tất lớp Bridge

Trước khi chốt mã Java, hãy kiểm tra:

1. Constructor từ chối dependency bắt buộc bị `null`.
2. Mỗi tham số có miền giá trị và cách báo lỗi được mô tả rõ.
3. Value object và ConcreteImplementor không thể được tạo với trạng thái ban đầu sai.
4. Các thao tác đặt giá trị chính xác từ chối dữ liệu ngoài miền hợp lệ.
5. Các thao tác tăng/giảm chỉ giới hạn giá trị khi đó là hành vi mong muốn của API.
6. Tham chiếu Implementor là `final` nếu không cần thay implementation sau khi tạo.
7. Nếu cần reconnect, phương thức thay thế kiểm tra dependency và có quy tắc đồng bộ phù hợp.
8. `final` được hiểu là cố định tham chiếu, không phải làm đối tượng implementation bất biến.
9. Mỗi ConcreteImplementor vẫn tự bảo vệ hợp đồng khi được gọi trực tiếp.
10. Kiểm thử bao phủ dependency null, dữ liệu ngoài miền, giới hạn thao tác và việc chọn đúng implementation.

Khi validation và vòng đời tham chiếu được xác định rõ, Bridge có một mối nối đáng tin cậy giữa hai phía. Abstraction có thể tập trung vào hành vi điều khiển, còn Implementor được chọn và sử dụng theo một quy tắc nhất quán, dễ kiểm tra.
