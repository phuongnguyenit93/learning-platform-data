# Ghép các đối tượng tại điểm khởi tạo ứng dụng

Trong Java, Bridge được kết nối bằng cách tạo một `Concrete Implementor`, truyền đối tượng đó vào constructor của `Abstraction` hoặc `Refined Abstraction`, rồi cung cấp abstraction đã ghép cho client. Nơi chịu trách nhiệm tạo và kết nối các đối tượng này thường được gọi là **composition root** (điểm lắp ghép đối tượng). Với một ứng dụng chạy độc lập, composition root thường nằm trong `main()` hoặc một lớp bootstrap được `main()` gọi.

Composition root là nơi biết các lớp cụ thể như `Tv`, `Radio` và `AdvancedRemoteControl`. Các lớp nghiệp vụ vẫn phụ thuộc vào abstraction và interface `Device`. Nhờ vậy, thay đổi cấu hình thiết bị không buộc phải sửa hành vi của remote hoặc client.

## Phân biệt nơi tạo đối tượng và nơi sử dụng đối tượng

Xét ví dụ remote và thiết bị:

- `Device` là Implementor contract.
- `Tv` và `Radio` là Concrete Implementor.
- `RemoteControl` là Abstraction.
- `AdvancedRemoteControl` là Refined Abstraction.
- `RemoteControlClient` là client sử dụng API điều khiển.
- `BridgeApplication` là composition root, nơi tạo các đối tượng và kết nối chúng.

Luồng lắp ghép diễn ra theo thứ tự:

1. Đọc cấu hình để biết ứng dụng cần loại thiết bị nào.
2. Tạo concrete device tương ứng, ví dụ `Tv` hoặc `Radio`.
3. Truyền device vào constructor của `RemoteControl` hoặc `AdvancedRemoteControl`.
4. Truyền abstraction đã hoàn tất vào client.
5. Khởi chạy client. Client chỉ gọi API của abstraction; abstraction ủy quyền thao tác cho device qua `Device`.

```mermaid
flowchart TD
    Config["Cấu hình ứng dụng"] --> Bootstrap["BridgeApplication<br/>Composition root"]
    Bootstrap --> Factory["DeviceFactory"]
    Factory --> Tv["Tv"]
    Factory --> Radio["Radio"]
    Tv -. "implements" .-> Contract["Device interface"]
    Radio -. "implements" .-> Contract
    Bootstrap -->|"constructor injection"| Remote["AdvancedRemoteControl"]
    Remote -->|"field typed as"| Contract
    Bootstrap -->|"injects abstraction"| Client["RemoteControlClient"]
    Client -->|"calls"| Remote
    Client --> Run["Gọi togglePower / volumeUp"]
```

Sơ đồ mô tả hai trách nhiệm khác nhau: composition root chọn và kết nối lớp cụ thể; trong lúc chạy, abstraction gọi interface và Java phân giải lời gọi đến đối tượng implementor đang được giữ.

## Đặt việc lựa chọn concrete class tại composition root

Một cách đơn giản là dùng factory để ánh xạ cấu hình thành đối tượng thiết bị. Factory nằm ở phía bootstrap nên được phép biết `Tv` và `Radio`.

```java
interface Device {
    void powerOn();
    void powerOff();
    boolean isEnabled();
    int getVolume();
    void setVolume(int volume);
    int getChannel();
    void setChannel(int channel);
}

class Tv implements Device {
    private boolean enabled;
    private int volume = 20;
    private int channel = 1;

    @Override
    public void powerOn() {
        enabled = true;
        System.out.println("TV: bật nguồn");
    }

    @Override
    public void powerOff() {
        enabled = false;
        System.out.println("TV: tắt nguồn");
    }

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("TV: âm lượng = " + this.volume);
    }

    @Override
    public int getChannel() {
        return channel;
    }

    @Override
    public void setChannel(int channel) {
        this.channel = Math.max(1, channel);
        System.out.println("TV: kênh = " + this.channel);
    }
}

class Radio implements Device {
    private boolean enabled;
    private int volume = 10;
    private int channel = 1;

    @Override
    public void powerOn() {
        enabled = true;
        System.out.println("Radio: bật nguồn");
    }

    @Override
    public void powerOff() {
        enabled = false;
        System.out.println("Radio: tắt nguồn");
    }

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("Radio: âm lượng = " + this.volume);
    }

    @Override
    public int getChannel() {
        return channel;
    }

    @Override
    public void setChannel(int channel) {
        this.channel = Math.max(1, channel);
        System.out.println("Radio: kênh = " + this.channel);
    }
}

// Factory thuộc bootstrap: đây là nơi biết các concrete class.
final class DeviceFactory {
    private DeviceFactory() {
    }

    static Device create(String deviceType) {
        if ("tv".equalsIgnoreCase(deviceType)) {
            return new Tv();
        }
        if ("radio".equalsIgnoreCase(deviceType)) {
            return new Radio();
        }
        throw new IllegalArgumentException(
                "Loại thiết bị không được hỗ trợ: " + deviceType);
    }
}
```

`DeviceFactory` trả về kiểu `Device`, dù bên trong nó tạo `Tv` hoặc `Radio`. Phần còn lại của composition root không cần xử lý chi tiết của từng thiết bị. Khi thêm `Projector`, ta cập nhật factory và lớp implementor mới; các abstraction hiện có vẫn nhận cùng interface nếu projector đáp ứng hợp đồng.

## Constructor injection để tạo Bridge

Abstraction nhận implementor qua constructor. Trường tham chiếu nên có kiểu interface và thường được khai báo `final` nếu không cần thay thiết bị trong vòng đời remote.

```java
class RemoteControl {
    private final Device device;

    public RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device, "device");
    }

    public void togglePower() {
        if (device.isEnabled()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public void volumeUp() {
        device.setVolume(device.getVolume() + 10);
    }

    public void channelUp() {
        device.setChannel(device.getChannel() + 1);
    }

    protected final Device device() {
        return device;
    }
}

class AdvancedRemoteControl extends RemoteControl {
    public AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        device().setVolume(0);
    }
}

// Client chỉ nhận abstraction, không nhận Tv hoặc Radio.
class RemoteControlClient {
    private final RemoteControl remote;

    public RemoteControlClient(RemoteControl remote) {
        this.remote = java.util.Objects.requireNonNull(remote, "remote");
    }

    public void runCommonActions() {
        remote.togglePower();
        remote.volumeUp();
        remote.channelUp();
    }
}
```

`RemoteControl` không gọi `new Tv()` hay `new Radio()`. Nó không cần biết factory nào tạo thiết bị hoặc cấu hình nào đã chọn thiết bị đó. `RemoteControlClient` cũng chỉ biết kiểu `RemoteControl`, vì thế có thể sử dụng cả đối tượng cơ bản lẫn đối tượng `AdvancedRemoteControl`.

## Ghép các đối tượng trong main()

Composition root tạo thiết bị trước, sau đó tạo refined abstraction với thiết bị đó và cuối cùng truyền abstraction cho client:

```java
public class BridgeApplication {
    public static void main(String[] args) {
        // Bước 1: đọc cấu hình khởi động; mặc định dùng TV.
        String deviceType = args.length > 0 ? args[0] : "tv";

        // Bước 2: tạo Concrete Implementor.
        Device device = DeviceFactory.create(deviceType);

        // Bước 3: ghép Refined Abstraction với Implementor.
        AdvancedRemoteControl remote =
                new AdvancedRemoteControl(device);

        // Bước 4: cung cấp abstraction cho client.
        RemoteControlClient client = new RemoteControlClient(remote);

        // Bước 5: chạy ca sử dụng.
        client.runCommonActions();
        remote.mute();
    }
}
```

Chạy với cấu hình mặc định sẽ tạo TV. Truyền `radio` làm đối số đầu tiên sẽ tạo radio:

```text
java BridgeApplication
java BridgeApplication radio
```

Kết quả minh họa khi chạy mặc định:

```text
TV: bật nguồn
TV: âm lượng = 30
TV: kênh = 2
TV: âm lượng = 0
```

Kết quả khi chọn radio:

```text
Radio: bật nguồn
Radio: âm lượng = 20
Radio: kênh = 2
Radio: âm lượng = 0
```

Điểm cần chú ý là thay đổi `deviceType` chỉ ảnh hưởng đến lựa chọn tại factory. `RemoteControl`, `AdvancedRemoteControl` và `RemoteControlClient` không cần thay đổi theo thiết bị.

## Có thể thay abstraction mà không đổi implementor

Composition root cũng là nơi chọn refined abstraction. Ví dụ, nếu ứng dụng chỉ cần các thao tác cơ bản, có thể lắp ghép:

```java
Device device = DeviceFactory.create("tv");
RemoteControl remote = new RemoteControl(device);
RemoteControlClient client = new RemoteControlClient(remote);
```

Nếu cần thao tác nâng cao, thay dòng tạo abstraction bằng:

```java
Device device = DeviceFactory.create("tv");
AdvancedRemoteControl remote = new AdvancedRemoteControl(device);
RemoteControlClient client = new RemoteControlClient(remote);
```

Client tiếp tục nhận kiểu `RemoteControl`, nên các thao tác chung không bị ảnh hưởng. Phần bootstrap quyết định ứng dụng dùng biến thể abstraction nào. Nếu client cần gọi `mute()`, hãy khai báo dependency của client theo abstraction nâng cao mà nó thực sự cần thay vì kiểm tra `instanceof` tại runtime.

## Quản lý vòng đời và phạm vi chia sẻ

Composition root cũng là nơi quyết định phạm vi sống của các đối tượng. Trong ví dụ đơn giản, TV và radio chỉ giữ trạng thái trong bộ nhớ. Với thiết bị thật hoặc backend mở kết nối mạng, việc tạo đối tượng có thể đồng thời mở tài nguyên như socket, session hoặc handle phần cứng.

Hãy xác định rõ:

- **Ai tạo tài nguyên?** Thông thường factory hoặc composition root tạo concrete implementor và mở kết nối.
- **Ai đóng tài nguyên?** Thành phần quản lý vòng đời ở tầng ứng dụng nên đóng kết nối khi ứng dụng kết thúc hoặc khi thiết bị bị thay thế.
- **Remote có sở hữu thiết bị không?** Không nhất thiết. Nhiều remote có thể dùng chung một device; khi đó việc remote đóng device có thể làm hỏng các client khác.
- **Đối tượng có an toàn khi chia sẻ không?** Nếu nhiều luồng gọi cùng một device có trạng thái, concrete implementor cần xác định quy tắc đồng bộ phù hợp.

Không nên đặt việc khởi tạo kết nối toàn cục trong constructor của abstraction. Constructor của remote nên nhận một implementor đã sẵn sàng hoặc một dependency có hợp đồng rõ ràng. Việc mở, đóng và phục hồi tài nguyên thuộc về factory hoặc lớp quản lý vòng đời phù hợp.

## Tránh các cách lắp ghép làm mất lợi ích Bridge

- **Khởi tạo concrete class bên trong abstraction:** `new Tv()` trong `RemoteControl` khiến abstraction phụ thuộc vào một thiết bị cụ thể.
- **Để client tự chọn và gọi thiết bị:** client gọi trực tiếp `tv.powerOn()` sẽ bỏ qua API abstraction và gắn với implementor.
- **Dùng Service Locator toàn cục:** một biến static hoặc registry toàn cục khiến dependency khó thấy trong constructor và khó thay thế khi kiểm thử.
- **Đặt factory trong lớp nghiệp vụ:** nếu `RemoteControl` tự đọc cấu hình và tạo `Tv` hoặc `Radio`, trách nhiệm lắp ghép bị trộn với hành vi điều khiển.
- **Chọn implementation ở nhiều nơi:** nhiều lớp tự đọc cấu hình và tạo thiết bị có thể tạo ra các instance không nhất quán. Hãy tập trung việc chọn và kết nối ở composition root.
- **Truyền concrete type vào client:** nếu client nhận `Tv` thay vì `RemoteControl`, client đã biết chi tiết implementor và không còn dùng abstraction làm cổng vào.

## Kiểm thử composition root và các lớp riêng lẻ

Việc tách lắp ghép khỏi hành vi tạo ra các điểm kiểm thử rõ ràng:

1. **Kiểm thử `RemoteControl` với fake device.** Fake ghi nhận `powerOn`, `setVolume` và `setChannel`, giúp xác nhận abstraction ủy quyền đúng mà không cần phần cứng.
2. **Kiểm thử từng concrete implementor.** Xác nhận TV và radio tuân thủ cùng ngữ nghĩa của `Device`, chẳng hạn giới hạn âm lượng và quy tắc kênh.
3. **Kiểm thử `DeviceFactory`.** Xác nhận cấu hình `tv` tạo `Tv`, `radio` tạo `Radio`, và giá trị không được hỗ trợ trả lỗi rõ ràng.
4. **Kiểm thử composition root.** Xác nhận factory, abstraction và client được kết nối đúng. Có thể thay factory bằng phiên bản test nếu cần kiểm tra cấu hình mà không mở kết nối thật.

Không cần kiểm thử từng tổ hợp bằng thiết bị thật nếu các hợp đồng đã được kiểm thử riêng và ma trận tương thích đã rõ. Các bài tích hợp nên tập trung vào những tổ hợp được ứng dụng thực sự hỗ trợ.

## Phân biệt với Adapter và Strategy

Bridge tách hai hệ phân cấp và composition root ghép một abstraction với một implementor phù hợp. Adapter có thể được tạo ngay trong factory nếu một thiết bị hoặc thư viện cũ có API không khớp với `Device`; adapter chuyển đổi API đó để remote sử dụng hợp đồng chung. Strategy có thể được lắp ghép bên trong một abstraction nếu remote cần thay thuật toán hoặc chính sách, chẳng hạn quy tắc khóa kênh.

Khi kiểm tra cách triển khai Java, hãy lần theo nơi gọi `new`: các concrete class nên được tạo ở composition root hoặc factory; abstraction nhận dependency qua constructor; client nhận abstraction. Nếu thay cấu hình thiết bị mà không phải sửa client hoặc hành vi remote, việc lắp ghép đã giữ đúng ranh giới của Bridge.
