# RefinedAbstraction: mở rộng hành vi cấp cao trên cùng hợp đồng triển khai

Trong mẫu Bridge, **RefinedAbstraction** là lớp mở rộng từ **Abstraction** để bổ sung hoặc tinh chỉnh hành vi mà client sử dụng. Nó kế thừa tham chiếu đến **Implementor** đã được Abstraction giữ bằng composition, vì vậy có thể phối hợp các thao tác nền tảng thông qua cùng một hợp đồng triển khai. Nhờ đó, một hành vi cấp cao mới có thể dùng với nhiều ConcreteImplementor mà không cần tạo một lớp kết hợp riêng cho từng loại.

Ví dụ, một bộ điều khiển từ xa cơ bản có thể bật tắt thiết bị, tăng giảm âm lượng và chuyển kênh. Bộ điều khiển nâng cao có thể bổ sung chức năng tắt tiếng hoặc chọn kênh yêu thích. Cả hai loại điều khiển đều làm việc với hợp đồng `Device`; chúng có thể điều khiển TV hoặc radio mà không cần biết chi tiết lớp cụ thể.

## 1. RefinedAbstraction nằm ở đâu trong Bridge?

Bridge tách hai chiều thay đổi:

- **Chiều abstraction:** các hành vi và mức chức năng mà client nhìn thấy. Abstraction định nghĩa giao diện cấp cao; RefinedAbstraction kế thừa giao diện đó để bổ sung hoặc chuyên biệt hóa hành vi.
- **Chiều implementation:** các thao tác nền tảng dùng để thực thi hành vi. Implementor định nghĩa hợp đồng; ConcreteImplementor cung cấp cách thực hiện trên từng nền tảng hoặc loại thiết bị.

RefinedAbstraction thuộc chiều abstraction. Nó không phải là một implementation mới của Implementor. Lớp này dùng lại tham chiếu Implementor được Abstraction quản lý và gọi các thao tác qua interface đó.

| Thành phần | Trách nhiệm | Ví dụ trong bài |
|---|---|---|
| Client | Tạo và sử dụng abstraction phù hợp | `main()` |
| Abstraction | Giữ tham chiếu Implementor và cung cấp hành vi cấp cao cơ bản | `RemoteControl` |
| RefinedAbstraction | Mở rộng hoặc tinh chỉnh hành vi của Abstraction | `AdvancedRemoteControl` |
| Implementor | Khai báo các thao tác nền tảng mà abstraction cần | `Device` |
| ConcreteImplementor | Thực hiện hợp đồng trên một loại thiết bị cụ thể | `Television`, `Radio` |

Hai quan hệ cần phân biệt:

- `AdvancedRemoteControl` **kế thừa** `RemoteControl` để nhận hành vi và trạng thái chung của abstraction.
- `RemoteControl` **giữ một tham chiếu** đến `Device` để ủy quyền thao tác nền tảng.

Sơ đồ lớp:

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +togglePower()
        +volumeUp()
        +volumeDown()
        +channelUp()
        +channelDown()
    }
    class AdvancedRemoteControl {
        +mute()
        +unmute()
        +selectChannel(channel)
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +isPoweredOn() boolean
        +getVolume() int
        +setVolume(level)
        +getChannel() int
        +setChannel(channel)
    }
    class Television
    class Radio

    RemoteControl <|-- AdvancedRemoteControl
    Device <|.. Television
    Device <|.. Radio
    RemoteControl o--> Device : composition / ủy quyền
```

Sơ đồ thể hiện một điểm quan trọng: `AdvancedRemoteControl` không kế thừa `Television` hay `Radio`. Nó mở rộng abstraction và tiếp tục làm việc qua `Device`. Vì vậy, một lớp RefinedAbstraction có thể được ghép với bất kỳ ConcreteImplementor nào tuân thủ hợp đồng đó.

## 2. RefinedAbstraction mở rộng hành vi như thế nào?

Abstraction thường cung cấp các thao tác cơ bản bằng cách phối hợp những thao tác trong Implementor. RefinedAbstraction có thể xây dựng hành vi cấp cao hơn từ chính những thao tác đó.

Trong ví dụ điều khiển thiết bị:

- `RemoteControl.togglePower()` kiểm tra trạng thái rồi gọi `powerOn()` hoặc `powerOff()`.
- `RemoteControl.volumeUp()` đọc âm lượng hiện tại, tính mức mới và gọi `setVolume()`.
- `AdvancedRemoteControl.mute()` ghi nhớ âm lượng hiện tại rồi gọi `setVolume(0)`.
- `AdvancedRemoteControl.selectChannel()` kiểm tra lựa chọn và gọi `setChannel()`.

Hành vi `mute()` không cần một thao tác `mute()` riêng trong từng loại thiết bị. Nó được xây dựng từ hợp đồng chung đã có. TV và radio chỉ cần thực hiện đúng `getVolume()` và `setVolume()` là có thể dùng chức năng này.

Luồng gọi của một thao tác mở rộng:

```text
Client
  -> AdvancedRemoteControl.mute()
       -> Device.getVolume()
       -> Device.setVolume(0)
            -> Television hoặc Radio
```

RefinedAbstraction nên mô tả ý nghĩa cấp cao mà client cần, còn ConcreteImplementor chịu trách nhiệm về thao tác cụ thể trên thiết bị. Nếu `AdvancedRemoteControl` phải kiểm tra tên lớp `Television` hoặc ép kiểu `Device` sang `Radio`, ranh giới Bridge đang bị phá vỡ.

## 3. Ví dụ Java hoàn chỉnh

Ví dụ dưới đây có một hợp đồng `Device`, hai ConcreteImplementor và một RefinedAbstraction. Tất cả thao tác của bộ điều khiển đều đi qua interface `Device`.

```java
import java.util.Objects;

interface Device {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
    int getVolume();
    void setVolume(int level);
    int getChannel();
    void setChannel(int channel);
}

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    protected final Device device() {
        return device;
    }

    public void togglePower() {
        if (device.isPoweredOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.getVolume() + 5));
    }

    public void volumeDown() {
        device.setVolume(Math.max(0, device.getVolume() - 5));
    }

    public void channelUp() {
        device.setChannel(device.getChannel() + 1);
    }

    public void channelDown() {
        device.setChannel(Math.max(1, device.getChannel() - 1));
    }
}

final class AdvancedRemoteControl extends RemoteControl {
    private int previousVolume;
    private boolean muted;

    AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        if (!muted) {
            previousVolume = device().getVolume();
            muted = true;
        }
        device().setVolume(0);
    }

    public void unmute() {
        if (muted) {
            device().setVolume(previousVolume);
            muted = false;
        }
    }

    public void selectChannel(int channel) {
        if (channel < 1) {
            throw new IllegalArgumentException("Channel must be positive");
        }
        device().setChannel(channel);
    }
}

final class Television implements Device {
    private boolean poweredOn;
    private int volume = 20;
    private int channel = 1;

    @Override
    public void powerOn() {
        poweredOn = true;
        System.out.println("TV: bật nguồn");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        System.out.println("TV: tắt nguồn");
    }

    @Override
    public boolean isPoweredOn() {
        return poweredOn;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Volume must be 0..100");
        }
        volume = level;
        System.out.println("TV: âm lượng " + volume);
    }

    @Override
    public int getChannel() {
        return channel;
    }

    @Override
    public void setChannel(int channel) {
        if (channel < 1) {
            throw new IllegalArgumentException("Channel must be positive");
        }
        this.channel = channel;
        System.out.println("TV: kênh " + this.channel);
    }
}

final class Radio implements Device {
    private boolean poweredOn;
    private int volume = 20;
    private int channel = 1;

    @Override
    public void powerOn() {
        poweredOn = true;
        System.out.println("Radio: bật nguồn");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        System.out.println("Radio: tắt nguồn");
    }

    @Override
    public boolean isPoweredOn() {
        return poweredOn;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Volume must be 0..100");
        }
        volume = level;
        System.out.println("Radio: âm lượng " + volume);
    }

    @Override
    public int getChannel() {
        return channel;
    }

    @Override
    public void setChannel(int channel) {
        if (channel < 1) {
            throw new IllegalArgumentException("Channel must be positive");
        }
        this.channel = channel;
        System.out.println("Radio: kênh " + this.channel);
    }
}

public class RefinedAbstractionDemo {
    public static void main(String[] args) {
        AdvancedRemoteControl tvRemote =
                new AdvancedRemoteControl(new Television());
        AdvancedRemoteControl radioRemote =
                new AdvancedRemoteControl(new Radio());

        tvRemote.togglePower();
        tvRemote.selectChannel(7);
        tvRemote.volumeUp();
        tvRemote.mute();
        tvRemote.unmute();

        radioRemote.togglePower();
        radioRemote.selectChannel(3);
        radioRemote.mute();
    }
}
```

### Đọc ví dụ theo vai trò

`RemoteControl` giữ trường `device` có kiểu `Device`. Constructor nhận đối tượng qua tham số và kiểm tra null. Vì trường này có kiểu interface, lớp abstraction không phụ thuộc vào `Television` hoặc `Radio`.

`AdvancedRemoteControl` kế thừa `RemoteControl`, do đó dùng lại tham chiếu `device` qua phương thức bảo vệ `device()`. Lớp này thêm `mute()`, `unmute()` và `selectChannel()`. Các phương thức mới chỉ gọi những thao tác thuộc `Device`; chúng không cần biết thiết bị thực tế là TV hay radio.

`Television` và `Radio` triển khai cùng một hợp đồng. Mỗi lớp tự quản lý trạng thái và cách phản hồi thao tác. Hai lớp có thể có phần cài đặt khác nhau trong hệ thống thật, miễn là tuân thủ ý nghĩa của các phương thức trong `Device`.

Trong `main()`, cùng một loại RefinedAbstraction được khởi tạo hai lần với hai ConcreteImplementor khác nhau. `AdvancedRemoteControl` vẫn cung cấp các thao tác giống nhau cho cả hai thiết bị. Khi thêm một thiết bị mới như `Projector`, ta chỉ cần triển khai `Device` nếu thiết bị đó hỗ trợ đầy đủ hợp đồng; không cần tạo `AdvancedProjectorRemoteControl` chỉ để ghép cặp.

## 4. Khi nào nên tạo RefinedAbstraction?

Tạo một lớp RefinedAbstraction khi có một nhóm hành vi cấp cao thực sự thuộc về cách client sử dụng abstraction và có thể được xây dựng trên hợp đồng Implementor hiện có.

Các dấu hiệu phù hợp:

1. Có một nhóm client cần chức năng bổ sung, trong khi client khác chỉ cần abstraction cơ bản.
2. Chức năng mới là sự phối hợp hoặc tinh chỉnh các thao tác nền tảng đã có trong Implementor.
3. Chức năng mới có ý nghĩa với nhiều ConcreteImplementor, hoặc có thể giới hạn rõ các implementor hỗ trợ nó.
4. Có thể thêm hành vi mà không đưa điều kiện kiểm tra kiểu concrete vào abstraction.

Không cần tạo RefinedAbstraction chỉ để đổi tên một phương thức hoặc thêm một lớp trung gian không mang ý nghĩa. Nếu hành vi mới áp dụng cho mọi client, có thể cân nhắc đưa nó vào Abstraction cơ sở. Nếu hành vi chỉ áp dụng cho một số implementor, hãy xác định rõ năng lực đó trong thiết kế; tránh giả định rằng mọi `Device` đều hỗ trợ một thao tác mà hợp đồng không cam kết.

### Khi hành vi mới cần năng lực chưa có trong Implementor

Giả sử muốn bổ sung `recordVideo()` vào `AdvancedRemoteControl`, nhưng không phải thiết bị nào cũng ghi hình được. Không nên ép kiểu như sau:

```java
if (device instanceof Television) {
    ((Television) device).recordVideo();
}
```

Cách này khiến RefinedAbstraction phụ thuộc vào một ConcreteImplementor và làm mất khả năng thay thế. Có thể cân nhắc một trong các hướng sau:

- Nếu ghi hình là năng lực chung của mọi implementation hợp lệ trong miền thiết kế, bổ sung thao tác vào hợp đồng phù hợp và cập nhật các ConcreteImplementor.
- Nếu chỉ một nhóm thiết bị hỗ trợ, tách năng lực thành interface riêng, chẳng hạn `RecordableDevice`, rồi thiết kế abstraction chuyên biệt nhận đúng hợp đồng đó.
- Nếu thao tác không thuộc trách nhiệm của điều khiển từ xa, đặt nó ở abstraction hoặc dịch vụ khác có ranh giới phù hợp.

Chọn cách nào phụ thuộc vào ý nghĩa nghiệp vụ và tập implementor được hỗ trợ. Mục tiêu là giữ hợp đồng rõ ràng để RefinedAbstraction không phải đoán khả năng của từng lớp cụ thể.

## 5. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| RefinedAbstraction gọi trực tiếp ConcreteImplementor | Khó thay implementation và khó kiểm thử | Chỉ phụ thuộc vào Implementor hoặc capability interface đã xác định |
| Đưa mọi chức năng mới vào Abstraction cơ sở | Client đơn giản phải phụ thuộc vào API không cần thiết | Tạo RefinedAbstraction khi chức năng chỉ cần cho một nhóm client |
| Tạo một refined class cho từng cặp abstraction–implementation | Tổ hợp class lại bùng nổ | Tách biến thể cấp cao khỏi biến thể nền tảng và ghép qua composition |
| Implementor thiếu thao tác cần thiết cho hành vi cấp cao | RefinedAbstraction phải lách hợp đồng hoặc ép kiểu | Đánh giá lại hợp đồng hoặc tách interface năng lực |
| RefinedAbstraction lưu trạng thái trùng với ConcreteImplementor | Trạng thái dễ lệch nhau | Xác định rõ trạng thái nào thuộc abstraction, trạng thái nào thuộc thiết bị |

Đặc biệt, không phải mọi trạng thái đều nên đặt ở RefinedAbstraction. Trong ví dụ, `muted` và `previousVolume` mô tả trạng thái của chức năng điều khiển nâng cao, nên thuộc `AdvancedRemoteControl`. Trạng thái âm lượng thực tế vẫn thuộc thiết bị và được đọc hoặc cập nhật qua `Device`. Nếu một thiết bị có thể thay đổi âm lượng từ một bộ điều khiển khác, ứng dụng cần xác định cách đồng bộ trạng thái mute; ví dụ đơn giản này giả định mỗi remote quản lý trạng thái mute của chính nó.

## 6. Quy trình thêm một RefinedAbstraction

Khi mở rộng Bridge hiện có, có thể thực hiện theo các bước sau:

1. **Xác định nhu cầu cấp cao.** Viết rõ client cần hành vi mới nào và vì sao abstraction cơ bản chưa đáp ứng.
2. **Tìm các thao tác nền tảng.** Kiểm tra xem hành vi mới có thể được xây dựng từ hợp đồng Implementor hiện tại hay không.
3. **Chọn vị trí của trạng thái.** Đặt trạng thái điều khiển cấp cao trong RefinedAbstraction; để trạng thái phần cứng hoặc nền tảng ở ConcreteImplementor.
4. **Kế thừa Abstraction.** Tạo lớp mới và dùng tham chiếu Implementor được kế thừa. Tránh tạo tham chiếu riêng đến một ConcreteImplementor.
5. **Cài đặt hành vi mới qua interface.** Chỉ gọi các thao tác có trong hợp đồng; kiểm tra đầu vào và quy tắc trạng thái ở abstraction phù hợp.
6. **Kiểm thử với nhiều ConcreteImplementor.** Dùng cùng RefinedAbstraction với các implementation khác nhau để xác nhận không có phụ thuộc ngầm vào lớp cụ thể.

Nếu bước 2 cho thấy thiếu thao tác nền tảng, dừng lại để xem xét hợp đồng hoặc capability interface trước khi viết hành vi mới. Không nên giải quyết thiếu sót đó bằng cách truy cập trực tiếp trường hay phương thức riêng của một ConcreteImplementor.

## 7. Checklist rà soát

- [ ] RefinedAbstraction kế thừa Abstraction và thể hiện một nhu cầu cấp cao có ý nghĩa.
- [ ] Tham chiếu Implementor được giữ ở Abstraction và được dùng lại qua composition.
- [ ] Hành vi mới chỉ phụ thuộc vào hợp đồng hoặc capability interface đã công bố.
- [ ] Không có ép kiểu hoặc điều kiện `instanceof` để nhận diện ConcreteImplementor.
- [ ] Trạng thái cấp cao và trạng thái nền tảng được đặt đúng trách nhiệm.
- [ ] Có thể ghép RefinedAbstraction với nhiều ConcreteImplementor tương thích.
- [ ] Kiểm thử bao phủ hành vi mới và các giới hạn của hợp đồng.

RefinedAbstraction giúp Bridge mở rộng hành vi ở phía client mà vẫn giữ implementation có thể thay thế. Giá trị của nó nằm ở việc bổ sung một mức chức năng có ý nghĩa trên cùng hợp đồng triển khai, để các biến thể cấp cao và các cách thực thi tiếp tục phát triển độc lập.
