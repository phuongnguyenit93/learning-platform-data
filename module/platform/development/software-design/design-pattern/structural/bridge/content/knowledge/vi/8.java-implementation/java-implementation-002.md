# Khai báo Abstraction và RefinedAbstraction với constructor injection

Trong Bridge, abstraction cần một implementor để thực hiện phần công việc nền tảng. Cách rõ ràng trong Java là nhận implementor qua constructor và lưu tham chiếu đó trong abstraction. Các lớp refined abstraction tiếp tục nhận cùng dependency trong constructor của mình rồi truyền lên lớp cha bằng `super(...)`.

Kỹ thuật này được gọi là **constructor injection**. Nó làm cho dependency xuất hiện ngay tại điểm tạo đối tượng, bảo đảm một abstraction hợp lệ luôn có implementor và cho phép bên khởi tạo chọn cách triển khai phù hợp. Quan trọng hơn, lớp abstraction chỉ phụ thuộc vào kiểu hợp đồng (`interface` hoặc lớp trừu tượng), nên không cần biết concrete implementor nào sẽ được sử dụng.

## 1. Cấu trúc cần khai báo

Giả sử hệ thống có các loại điều khiển từ xa và các thiết bị. Điều khiển là phía abstraction; thiết bị là phía implementation.

```mermaid
classDiagram
    class RemoteControl {
        <<Abstraction>>
        -Device device
        #RemoteControl(device)
        +togglePower()
        +volumeUp()
        +volumeDown()
    }
    class BasicRemote {
        <<Refined Abstraction>>
        +BasicRemote(device)
    }
    class AdvancedRemote {
        <<Refined Abstraction>>
        +AdvancedRemote(device)
        +mute()
    }
    class Device {
        <<Implementor>>
        +powerOn()
        +powerOff()
        +isOn() boolean
        +getVolume() int
        +setVolume(level)
    }
    class Television {
        <<Concrete Implementor>>
    }
    class Radio {
        <<Concrete Implementor>>
    }
    RemoteControl <|-- BasicRemote
    RemoteControl <|-- AdvancedRemote
    Device <|.. Television
    Device <|.. Radio
    RemoteControl --> Device : constructor injection
```

Sơ đồ thể hiện ba mối quan hệ cần chuyển thành Java:

- `BasicRemote` và `AdvancedRemote` kế thừa `RemoteControl`, vì vậy dùng `extends`.
- `Television` và `Radio` hiện thực hợp đồng `Device`, vì vậy dùng `implements`.
- `RemoteControl` giữ tham chiếu kiểu `Device`, vì vậy khai báo một trường và nhận giá trị của trường qua constructor.

Mũi tên từ abstraction tới implementor biểu thị quan hệ sử dụng/ủy quyền. Constructor injection là cách cung cấp đối tượng cho quan hệ đó; nó không làm `RemoteControl` sở hữu vòng đời của thiết bị theo mặc định. Bên khởi tạo có thể tạo thiết bị, truyền nó vào điều khiển và quản lý vòng đời của cả hai.

## 2. Khai báo Implementor trước

Bắt đầu bằng hợp đồng mà abstraction cần. Interface nên chứa những thao tác nền tảng đủ để abstraction thực hiện nhiệm vụ của nó:

```java
public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int level);
}
```

`Device` không cần biết điều khiển có nút cơ bản hay nâng cao. Nó chỉ định nghĩa cách bật/tắt và điều chỉnh âm lượng. Các concrete implementor có thể sử dụng API, thư viện hoặc giao thức khác nhau để thực hiện hợp đồng này.

Ví dụ, hai thiết bị cụ thể có thể được khai báo như sau:

Các đoạn mã là những phần trích riêng; trong dự án, mỗi kiểu `public` cấp cao nhất cần nằm trong tệp `.java` trùng tên. Hai lớp thiết bị dưới đây dùng package-private để có thể đặt chung trong một tệp minh họa nếu muốn.

```java
final class Television implements Device {
    private boolean on;
    private int volume = 20;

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
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
    }
}

final class Radio implements Device {
    private boolean on;
    private int volume = 10;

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
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
    }
}
```

Các lớp này chỉ là ví dụ đơn giản. Một thiết bị thật có thể gọi SDK hoặc giao thức riêng, nhưng vẫn phải tuân thủ hợp đồng `Device`.

## 3. Inject Implementor vào Abstraction

Abstraction khai báo một trường có kiểu `Device`, sau đó nhận giá trị trường trong constructor:

```java
import java.util.Objects;

public abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device must not be null");
    }

    public final void togglePower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public final void volumeUp() {
        device.setVolume(device.getVolume() + 10);
    }

    public final void volumeDown() {
        device.setVolume(device.getVolume() - 10);
    }

    protected final void setDeviceVolume(int level) {
        device.setVolume(level);
    }

    public final void showStatus() {
        System.out.println("Bật: " + device.isOn()
                + ", âm lượng: " + device.getVolume());
    }
}
```

Có bốn điểm đáng chú ý:

1. **Kiểu của trường là `Device`.** Abstraction không phụ thuộc vào `Television` hoặc `Radio`.
2. **Constructor có tham số `Device`.** Bên ngoài phải cung cấp một implementor khi tạo đối tượng.
3. **Trường là `private final`.** Sau khi khởi tạo, tham chiếu không thể bị gán sang một thiết bị khác và lớp con không truy cập trực tiếp vào chi tiết nội bộ.
4. **Constructor kiểm tra `null`.** Đối tượng không thể được tạo trong trạng thái thiếu implementor.

Constructor của abstraction thường là `protected` vì lớp này được thiết kế để kế thừa. Các lớp con gọi nó qua `super(device)`. Nếu abstraction là lớp cụ thể được tạo trực tiếp từ client, constructor có thể có phạm vi `public` tùy API.

## 4. Refined Abstraction truyền dependency qua `super(...)`

Mỗi refined abstraction cũng khai báo constructor nhận `Device`. Constructor đó không tự tạo thiết bị; nó chuyển dependency lên constructor của `RemoteControl`:

```java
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
        setDeviceVolume(0);
    }
}
```

Dòng `super(device)` là mắt xích quan trọng. Nó chuyển implementor mà bên gọi đã chọn vào phần abstraction chung. Khi constructor lớp con chạy xong, trường `device` ở lớp cha đã được khởi tạo hợp lệ.

Nếu refined abstraction có thêm dữ liệu riêng, constructor có thể nhận các tham số đó cùng implementor:

```java
public final class TimedRemote extends RemoteControl {
    private final int autoOffMinutes;

    public TimedRemote(Device device, int autoOffMinutes) {
        super(device);
        if (autoOffMinutes <= 0) {
            throw new IllegalArgumentException("autoOffMinutes must be positive");
        }
        this.autoOffMinutes = autoOffMinutes;
    }

    public int getAutoOffMinutes() {
        return autoOffMinutes;
    }
}
```

`device` thuộc phần chung của abstraction; `autoOffMinutes` thuộc riêng `TimedRemote`. Constructor chuyển đúng dependency lên lớp cha và khởi tạo trạng thái riêng ở lớp con. Trong Java, lời gọi `super(...)` phải là câu lệnh đầu tiên trong constructor, nên cần đặt việc kiểm tra tham số riêng của lớp con sau lời gọi này hoặc thực hiện qua hàm kiểm tra trong biểu thức đối số khi có lý do phù hợp.

## 5. Chọn Concrete Implementor ở nơi khởi tạo

Abstraction và refined abstraction chỉ nhận `Device`. Một thành phần ở rìa ứng dụng (composition root), factory hoặc dependency injection container sẽ chọn concrete implementor và ghép hai phía:

```java
public class Application {
    public static void main(String[] args) {
        Device television = new Television();
        RemoteControl basicForTv = new BasicRemote(television);

        Device radio = new Radio();
        AdvancedRemote advancedForRadio = new AdvancedRemote(radio);

        basicForTv.togglePower();
        basicForTv.volumeUp();
        basicForTv.showStatus();

        advancedForRadio.togglePower();
        advancedForRadio.volumeUp();
        advancedForRadio.mute();
        advancedForRadio.showStatus();
    }
}
```

Điểm khởi tạo chọn `Television` hoặc `Radio`; các lớp điều khiển không phải thay đổi khi lựa chọn đó thay đổi. Một `AdvancedRemote` có thể nhận TV hoặc radio, miễn là thiết bị tuân thủ hợp đồng `Device`.

Nếu dùng Spring hoặc một DI container khác, container có thể tạo và inject `Device` vào factory hoặc constructor của refined abstraction. Container chỉ tự động hóa việc tạo và ghép dependency; cấu trúc Bridge vẫn được thể hiện bởi hai hệ phân cấp và tham chiếu implementor.

## 6. Vì sao constructor injection phù hợp với Bridge?

Constructor injection tạo ra một số thuộc tính có ích:

- **Đối tượng luôn có dependency hợp lệ sau khi được tạo.** Không có khoảng thời gian giữa `new BasicRemote()` và `setDevice(...)` mà điều khiển chưa biết thiết bị nào.
- **Dependency rõ ràng.** Chữ ký constructor cho biết refined abstraction cần implementor nào.
- **Dễ kiểm thử.** Có thể truyền một `FakeDevice` hoặc mock `Device` để quan sát các lời gọi mà không cần thiết bị thật.
- **Hỗ trợ bất biến.** Trường `final` giúp cố định lựa chọn implementor trong vòng đời đối tượng.
- **Giảm phụ thuộc cụ thể.** Abstraction không gọi `new Television()` hay `new Radio()` và không cần nhánh `if` theo loại thiết bị.

Đặc biệt, constructor injection giúp việc thay đổi implementation trở thành quyết định ở nơi tạo đối tượng. Nếu cần đổi implementor trong lúc chạy, đó là yêu cầu khác và cần một API thay thế có kiểm soát; không nên bỏ `final` hoặc công khai trường chỉ để tiện thay thế.

## 7. Những cách khai báo dễ làm sai cấu trúc

### Tạo Concrete Implementor trong Abstraction

```java
public abstract class RemoteControl {
    private final Device device = new Television();
}
```

Cách này khóa mọi điều khiển vào TV và làm mất khả năng chọn implementor từ bên ngoài. Hãy nhận `Device` qua constructor.

### Đợi setter mới inject dependency

```java
final class RemoteControlWithSetter {
    private Device device;

    public void setDevice(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public void togglePower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }
}

RemoteControlWithSetter remote = new RemoteControlWithSetter();
// Nếu gọi togglePower() trước setDevice(...), đối tượng chưa sẵn sàng.
remote.setDevice(new Television());
```

Thiết kế này cho phép đối tượng tồn tại ở trạng thái chưa hoàn chỉnh và có thể bị sử dụng trước khi setter được gọi. Setter injection phù hợp với dependency thực sự tùy chọn hoặc cần thay đổi sau khởi tạo, nhưng không phải lựa chọn mặc định cho implementor bắt buộc của Bridge.

### Constructor lớp con bỏ qua implementor

```java
public final class AdvancedRemote extends RemoteControl {
    public AdvancedRemote() {
        super(new Television());
    }
}
```

Lớp con tự quyết định concrete implementor và làm mất khả năng ghép linh hoạt. Hãy nhận `Device` từ bên gọi rồi truyền `super(device)`.

### Dùng kiểu concrete trong chữ ký constructor

```java
public BasicRemote(Television television) {
    super(television);
}
```

Chữ ký này chỉ cho phép điều khiển TV, dù lớp cha đã làm việc với `Device`. Hãy dùng `BasicRemote(Device device)` để giữ khả năng thay thế.

### Không kiểm tra dependency bắt buộc

Nếu constructor nhận `null`, lỗi có thể chỉ xuất hiện khi người dùng gọi `togglePower()`. Hãy kiểm tra ngay tại biên tạo đối tượng bằng `Objects.requireNonNull` hoặc validation phù hợp.

## 8. Kiểm thử constructor injection

Một implementor giả giúp xác minh abstraction ủy quyền đúng thao tác và không phụ thuộc vào thiết bị thật:

```java
final class FakeDevice implements Device {
    boolean on;
    int volume;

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
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
    }
}
```

Trong một bài kiểm thử, có thể tạo `FakeDevice`, truyền nó vào `AdvancedRemote`, gọi `mute()` rồi xác nhận âm lượng bằng không. Có thể tạo một fake khác để kiểm tra bật/tắt, tăng âm lượng và giảm âm lượng. Bài kiểm thử nên quan sát hành vi qua trạng thái hoặc lời gọi của fake, không cần truy cập trường `device` riêng tư của `RemoteControl`.

Một số trường hợp cần kiểm tra:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Truyền một `Television` vào `BasicRemote` | Điều khiển TV được qua hợp đồng `Device` |
| Truyền một `Radio` vào `AdvancedRemote` | Thao tác cơ bản và `mute()` dùng được với radio |
| Truyền `null` vào constructor | Từ chối ngay khi tạo đối tượng |
| Thêm refined abstraction mới | Constructor mới gọi `super(device)` và không tạo concrete implementor |
| Thay `Television` bằng implementor khác | Không cần sửa `RemoteControl` hoặc `BasicRemote` |

## 9. Quy trình khai báo trong một dự án mới

Khi triển khai Bridge bằng Java, có thể làm lần lượt:

1. Xác định hợp đồng implementor và khai báo interface với những thao tác nền tảng cần thiết.
2. Tạo các concrete implementor hiện thực interface đó.
3. Khai báo abstraction với trường implementor có kiểu interface, thường là `private final`.
4. Tạo constructor abstraction nhận interface, kiểm tra `null` và gán trường.
5. Khai báo các phương thức mức cao của abstraction và ủy quyền cho implementor.
6. Với mỗi refined abstraction, tạo constructor nhận cùng interface và gọi `super(implementor)`.
7. Đặt việc chọn concrete implementor tại composition root, factory hoặc DI container.
8. Kiểm thử bằng concrete implementor và fake implementor để xác nhận hai phía có thể ghép độc lập.

Khi abstraction và refined abstraction dùng constructor injection, mỗi đối tượng được tạo ra với implementor rõ ràng, hợp lệ. Bên khởi tạo quyết định cách triển khai; abstraction tập trung vào hành vi mức cao; refined abstraction mở rộng hành vi đó mà không khóa vào lớp backend cụ thể. Đây là cách khai báo trực tiếp và dễ kiểm soát để thể hiện mối liên kết Bridge trong Java.
