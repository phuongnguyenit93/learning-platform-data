# Checklist review Java về hợp đồng, composition, tương thích, vòng đời và khả năng kiểm thử

## Mục tiêu học tập

Sau bài học này, bạn có thể:
- Review một thiết kế Bridge bằng các tiêu chí có thể kiểm chứng.
- Đánh giá hợp đồng Implementor về tiền điều kiện, hậu điều kiện, bất biến, đơn vị dữ liệu và lỗi.
- Kiểm tra Abstraction giữ Implementor bằng composition và chỉ phụ thuộc kiểu hợp đồng cần thiết.
- Đánh giá khả năng thay thế của Concrete Implementor và các capability được hỗ trợ.
- Xác minh ownership, lifecycle, thread safety và cách thay implementation.
- Chọn unit test, contract test và integration test phù hợp.

## Cách dùng checklist trong code review

Bridge tách hai chiều biến thể: Abstraction mô tả hành vi mức cao mà client sử dụng; Implementor mô tả các thao tác nền tảng mà Abstraction cần. Hai phía được nối bằng composition. Trong Java, Abstraction giữ một tham chiếu kiểu interface; Refined Abstraction mở rộng hành vi; Concrete Implementor cung cấp cách thực hiện cụ thể.

Một review tốt cần trả lời hai câu hỏi:

1. **Ranh giới có đúng không?** Logic nghiệp vụ thuộc Abstraction; chi tiết công nghệ thuộc Concrete Implementor; hợp đồng đủ rõ để các triển khai thay thế được.
2. **Ranh giới có vận hành an toàn không?** Đối tượng được tạo và sở hữu đúng nơi; cấu hình chọn đúng cặp; lỗi và trạng thái được xử lý; hai phía có thể kiểm thử độc lập.

Hãy yêu cầu bằng chứng cụ thể trong constructor, interface, implementation, factory, test và cấu hình. Không đánh dấu một tiêu chí là đạt chỉ vì tên lớp trông giống vai trò trong mẫu.

## Checklist tổng quan

| Nhóm review | Câu hỏi trọng tâm | Dấu hiệu cần xem lại |
|---|---|---|
| Hợp đồng Implementor | Ngữ nghĩa, miền dữ liệu và quy tắc lỗi có rõ không? | Interface quá rộng, đơn vị không thống nhất hoặc phương thức giả |
| Composition | Abstraction nhận dependency qua constructor chưa? | Tự tạo Concrete Implementor hoặc truy xuất service locator |
| Tương thích | Mọi Concrete Implementor có thể thay thế theo cùng hợp đồng không? | Triển khai bỏ qua thao tác hoặc siết tiền điều kiện |
| Capability | Abstraction chỉ yêu cầu năng lực nó thực sự dùng chưa? | Ép mọi thiết bị cài đặt thao tác không hỗ trợ |
| Wiring | Composition root có kiểm tra và tạo đúng tổ hợp không? | Lựa chọn backend rải rác trong logic nghiệp vụ |
| Lifecycle | Ai sở hữu, chia sẻ, đóng và thay implementation? | Đóng dependency mượn hoặc chia sẻ trạng thái không an toàn |
| Testability | Có thể kiểm tra Abstraction bằng fake và Implementor bằng contract test không? | Test cần thiết bị thật cho mọi quy tắc đơn vị |
| Khả năng mở rộng | Thêm một chiều có buộc sửa chiều còn lại không? | Mỗi tổ hợp cần một lớp kết hợp mới |

## 1. Review hợp đồng Implementor

Implementor là ranh giới mà Abstraction dựa vào. Interface nên mô tả thao tác ở mức đủ ổn định để nhiều Concrete Implementor thực hiện với cùng ý nghĩa.

Với ví dụ điều khiển thiết bị, có thể tách hợp đồng cốt lõi và capability âm lượng:

```java
interface Device {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
}

interface VolumeDevice extends Device {
    int volume();
    void setVolume(int level);
}
```

Khi review, không chỉ xem chữ ký phương thức. Hãy tìm tài liệu hoặc kiểm thử xác định:

- **Tiền điều kiện:** miền đầu vào hợp lệ là gì? Ví dụ `setVolume(level)` chấp nhận số nguyên từ 0 đến 100.
- **Hậu điều kiện:** nếu phương thức trả về bình thường, trạng thái quan sát được phải thế nào? Sau `setVolume(40)`, `volume()` trả về 40.
- **Bất biến:** trạng thái nào luôn phải đúng? Ví dụ âm lượng luôn nằm trong khoảng 0–100.
- **Ngữ nghĩa trạng thái:** gọi `powerOn()` hai lần có được không? `powerOff()` có giữ nguyên âm lượng không?
- **Quy tắc lỗi:** đầu vào sai, thiết bị mất kết nối hoặc thao tác không khả dụng được biểu diễn thế nào?
- **Đơn vị và miền dữ liệu:** âm lượng là phần trăm hay giá trị thô của thiết bị; khoảng cách là mét hay pixel; thời gian là giây hay mili giây?

Không nên để một triển khai hiểu `volume()` là phần trăm 0–100 trong khi triển khai khác trả về mức thô 0–30. Nếu mỗi thiết bị có miền vật lý khác nhau, Concrete Implementor cần ánh xạ về miền logic chung và chuyển ngược khi gửi lệnh.

### Dấu hiệu hợp đồng quá rộng

Một interface `Device` chứa `setVolume`, `setChannel`, `setFocus`, `startRecording` và `setTemperature` có thể buộc nhiều thiết bị cung cấp phương thức không có ý nghĩa. Tránh hiện thực kiểu:

```java
@Override
public void setFocus(int level) {
    // Loa không có tiêu cự.
}
```

Phương thức không làm gì khiến caller tưởng thao tác đã thành công. Ném `UnsupportedOperationException` trong mọi lần gọi cũng là dấu hiệu hợp đồng đang yêu cầu sai capability. Tách capability nhỏ như `VolumeDevice`, `ChannelDevice` và `FocusDevice`; Abstraction chỉ nhận kiểu nó cần.

## 2. Review composition và dependency direction

Abstraction nên nhận Implementor qua constructor. Trường dependency thường là `private final`, và constructor từ chối giá trị `null`. Điều đó thể hiện rõ quan hệ khi tạo đối tượng và tránh thay đổi dependency bất ngờ.

```java
import java.util.Objects;

abstract class RemoteControl<D extends Device> {
    private final D device;

    protected RemoteControl(D device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public final void powerOn() {
        device.powerOn();
    }

    public final void powerOff() {
        device.powerOff();
    }

    protected final D device() {
        return device;
    }
}

final class BasicRemoteControl extends RemoteControl<Device> {
    BasicRemoteControl(Device device) {
        super(device);
    }
}

final class VolumeRemoteControl extends RemoteControl<VolumeDevice> {
    VolumeRemoteControl(VolumeDevice device) {
        super(device);
    }

    public void volumeUp() {
        VolumeDevice target = device();
        target.setVolume(Math.min(100, target.volume() + 10));
    }

    public void mute() {
        device().setVolume(0);
    }
}
```

Kiểu generic giúp `VolumeRemoteControl` chỉ nhận `VolumeDevice`. Một Projector không có capability âm lượng không thể được truyền vào constructor nếu nó chỉ triển khai `Device`. Ràng buộc được thể hiện ngay trong kiểu thay vì chờ đến lúc chạy mới kiểm tra lớp cụ thể.

Trong review, tìm các dấu hiệu sau:

- Abstraction có tạo `new Television()` hoặc `new Radio()` bên trong không?
- Có import SDK hoặc lớp cụ thể của nhà cung cấp trong Abstraction không?
- Có nhánh kiểm tra lớp thiết bị để chọn hành vi riêng không?
- Dependency có được truyền qua constructor hay truy xuất từ biến static/service locator?
- Trường dependency có thể bị thay đổi tùy tiện sau khi khởi tạo không?
- Refined Abstraction có phối hợp qua hợp đồng hay thao tác trực tiếp với API backend?

Một Abstraction dùng các phương thức của interface là dấu hiệu tốt. Nếu nó phải biết tên lớp hoặc cấu trúc nội bộ backend, ranh giới Bridge chưa kín.

## 3. Review khả năng thay thế của Concrete Implementor

Mọi Concrete Implementor cùng cài đặt một hợp đồng phải có hành vi tương thích. Đây là điểm liên quan đến Liskov Substitution Principle: caller sử dụng kiểu trừu tượng phải tiếp tục hoạt động khi thay một triển khai bằng triển khai khác.

Giả sử hợp đồng `VolumeDevice` quy định:

- Âm lượng hợp lệ nằm trong khoảng 0–100.
- `setVolume(x)` với giá trị hợp lệ cập nhật mức âm lượng logic thành `x`.
- Đọc `volume()` sau khi cập nhật trả về giá trị logic đã đặt.
- Đầu vào ngoài miền bị từ chối bằng lỗi đã quy định và không làm thay đổi trạng thái logic nếu thao tác bị từ chối trước khi gửi lệnh.

Nếu TV đáp ứng các quy tắc này nhưng Radio chỉ chấp nhận 0–30 và trả về mức thô của phần cứng, Radio chưa tương thích. Nó cần chuyển đổi giữa miền logic và miền vật lý bên trong Concrete Implementor.

Review cả các trường hợp lỗi. Với thiết bị mạng, lệnh có thể đã đến thiết bị nhưng phản hồi bị mất. Khi đó không thể luôn hứa rằng trạng thái vật lý không thay đổi. Hợp đồng cần phân biệt lỗi xác thực đầu vào (có thể từ chối trước khi tác động) với lỗi giao tiếp mà kết quả có thể không xác định.

### Checklist tương thích

- [ ] Mọi triển khai đáp ứng cùng tiền điều kiện.
- [ ] Không có triển khai yêu cầu đầu vào nghiêm ngặt hơn hợp đồng chung.
- [ ] Hậu điều kiện của mỗi triển khai đáp ứng điều mà Abstraction dựa vào.
- [ ] Các bất biến được giữ sau thao tác thành công.
- [ ] Đơn vị, miền dữ liệu và cách làm tròn nhất quán.
- [ ] Lỗi được biểu diễn theo hợp đồng; không bị nuốt hoặc giả vờ thành công.
- [ ] Thao tác không được hỗ trợ đã được tách thành capability riêng.
- [ ] Contract test được chạy trên mọi Concrete Implementor.

## 4. Review composition root và tương thích tổ hợp

Composition root là nơi tạo đối tượng cụ thể và nối hai chiều. Abstraction không nên tự đọc cấu hình hoặc chọn backend. Factory hay DI container có thể hỗ trợ, nhưng phải có một nơi chịu trách nhiệm kiểm tra tổ hợp hợp lệ.

Nếu `VolumeRemoteControl` yêu cầu `VolumeDevice`, factory chỉ nên tạo nó từ những thiết bị có capability này. Không tạo `Device` bất kỳ rồi ép kiểu ở nơi sử dụng.

```java
final class RemoteFactory {
    private RemoteFactory() {}

    static RemoteControl<?> create(
            String remoteType,
            String deviceType) {

        if (remoteType == null || deviceType == null) {
            throw new IllegalArgumentException(
                    "Thiếu remote.type hoặc device.type");
        }

        String remote = remoteType.trim().toLowerCase(
                java.util.Locale.ROOT);
        String device = deviceType.trim().toLowerCase(
                java.util.Locale.ROOT);

        switch (remote) {
            case "basic":
                return new BasicRemoteControl(createDevice(device));
            case "volume":
                return new VolumeRemoteControl(createVolumeDevice(device));
            default:
                throw new IllegalArgumentException(
                        "Remote không được hỗ trợ: " + remoteType);
        }
    }

    private static Device createDevice(String type) {
        switch (type) {
            case "tv": return new Television();
            case "projector": return new Projector();
            default:
                throw new IllegalArgumentException(
                        "Device không được hỗ trợ: " + type);
        }
    }

    private static VolumeDevice createVolumeDevice(String type) {
        switch (type) {
            case "tv": return new Television();
            default:
                throw new IllegalArgumentException(
                        "Thiết bị không hỗ trợ âm lượng: " + type);
        }
    }
}
```

Đây là ví dụ về kiểm tra tổ hợp ở ranh giới khởi tạo. Trong dự án thật, `Television` và `Projector` cần triển khai các interface tương ứng. Nếu danh sách thiết bị đến từ plugin, registry cần khai báo capability được hỗ trợ và xác thực trước khi lắp ráp.

Khi review, kiểm tra:

- Giá trị cấu hình thiếu hoặc không nhận diện được có bị từ chối rõ ràng không?
- Tổ hợp không tương thích có bị chặn trước khi đi vào nghiệp vụ không?
- Có mặc định backend không mong muốn khi cấu hình sai không?
- Lựa chọn backend có bị lặp ở nhiều service không?
- Có ghi bí mật hoặc thông tin xác thực vào log khi khởi tạo thất bại không?
- Kiểm thử factory bao phủ cả tổ hợp hợp lệ và không hợp lệ chưa?

## 5. Review lifecycle, ownership và thread safety

Composition xác định đối tượng nào giữ tham chiếu đến đối tượng nào, nhưng không tự quyết định ai sở hữu tài nguyên. Một `Device` có thể là object thuần trong bộ nhớ hoặc wrapper giữ socket, cổng serial, SDK session hay handle phần cứng.

Review cần làm rõ:

**Ai tạo?** Composition root, factory hay container tạo Concrete Implementor?

**Ai sở hữu?** Nếu Remote nhận một Device đã được tạo ở bên ngoài, thông thường Remote chỉ mượn dependency. Không tự ý đóng nó khi Remote kết thúc nếu quyền sở hữu thuộc composition root.

**Ai đóng?** Thành phần sở hữu tài nguyên phải gọi `close()` đúng lúc. Có thể biểu diễn dependency cần giải phóng bằng capability quản lý vòng đời riêng:

```java
interface ManagedDevice extends Device, AutoCloseable {
    @Override
    void close();
}
```

Một Remote không nhất thiết phải đóng Device. Nếu composition root tạo và sở hữu nó, root có thể dùng `try-with-resources` hoặc container lifecycle để giải phóng. Nếu Remote tự tạo và sở hữu dependency, quyền sở hữu cần được thể hiện rõ trong API và tài liệu.

**Scope là gì?** Singleton, per-session hay per-operation? Một thiết bị vật lý thường không nên bị mở nhiều lần tùy tiện; trạng thái người dùng không nên bị chia sẻ giữa các phiên nếu nó mang tính riêng tư.

**Có an toàn luồng không?** Nhiều Remote có thể cùng dùng một Device. Nếu hai luồng thay đổi âm lượng hoặc trạng thái nguồn đồng thời, cần xác định cách đồng bộ hoặc giới hạn chia sẻ.

**Thay implementation như thế nào?** Nếu cần thay nóng, hãy tạo và kiểm tra đối tượng mới trước khi hoán đổi, xác định các lời gọi đang chạy được xử lý ra sao, chuyển giao trạng thái nếu cần và đóng implementation cũ sau khi không còn được sử dụng. Không thêm setter thay backend mà không quy định trạng thái và ownership.

### Dấu hiệu cần xem lại

- Remote đóng một Device do caller tạo và vẫn đang dùng ở nơi khác.
- Một singleton có trạng thái phiên bị chia sẻ giữa nhiều người dùng.
- Factory tạo kết nối mới cho mọi thao tác dù backend được thiết kế để tái sử dụng.
- Thay backend làm mất âm lượng, trạng thái nguồn hoặc phiên đang hoạt động mà không có quy tắc.
- `close()` có thể chạy trong khi request khác đang sử dụng thiết bị.
- Tài nguyên không được giải phóng khi khởi tạo một phần thất bại.

## 6. Review khả năng kiểm thử

Một thiết kế Bridge dễ kiểm thử khi Abstraction nhận dependency qua constructor và hợp đồng Implementor nhỏ, rõ. Khi đó có thể tạo fake hoặc stub không cần phần cứng.

```java
final class FakeVolumeDevice implements VolumeDevice {
    private boolean poweredOn;
    private int volume = 20;

    @Override
    public void powerOn() {
        poweredOn = true;
    }

    @Override
    public void powerOff() {
        poweredOn = false;
    }

    @Override
    public boolean isPoweredOn() {
        return poweredOn;
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Invalid volume");
        }
        volume = level;
    }
}
```

Với fake này, test có thể xác minh logic `volumeUp()` và `mute()` của Abstraction. Không cần bật TV thật hoặc khởi chạy SDK của nhà cung cấp.

Một bộ test nên chia theo trách nhiệm:

| Cấp test | Đối tượng | Bằng chứng |
|---|---|---|
| Unit test Abstraction | Remote với fake/stub | Quy tắc tăng giảm, tắt tiếng, ủy quyền, xử lý lỗi |
| Contract test | Từng Concrete Implementor | Cùng miền đầu vào, hậu điều kiện, bất biến và lỗi |
| Factory/wiring test | Composition root hoặc factory | Tạo đúng cặp và từ chối cấu hình không hợp lệ |
| Integration test | Cặp Abstraction–Implementor thật | SDK, giao thức, kết nối, timeout và vòng đời hoạt động đúng |

### Ví dụ JUnit 5 cho Abstraction

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class VolumeRemoteControlTest {

    @Test
    void volumeUpIncreasesByTen() {
        FakeVolumeDevice fake = new FakeVolumeDevice();
        VolumeRemoteControl remote = new VolumeRemoteControl(fake);

        remote.volumeUp();

        assertEquals(30, fake.volume());
    }

    @Test
    void volumeUpDoesNotExceedOneHundred() {
        FakeVolumeDevice fake = new FakeVolumeDevice();
        fake.setVolume(95);
        VolumeRemoteControl remote = new VolumeRemoteControl(fake);

        remote.volumeUp();

        assertEquals(100, fake.volume());
    }

    @Test
    void muteDoesNotTurnDeviceOff() {
        FakeVolumeDevice fake = new FakeVolumeDevice();
        VolumeRemoteControl remote = new VolumeRemoteControl(fake);
        remote.powerOn();

        remote.mute();

        assertEquals(0, fake.volume());
        assertTrue(fake.isPoweredOn());
    }
}
```

Trong review, kiểm tra test có xác minh hành vi quan sát được thay vì cấu trúc private. Không nên yêu cầu Abstraction phải chứa một trường có tên cụ thể hoặc gọi đúng một Concrete Implementor cụ thể. Nếu test phải khởi động thiết bị thật cho một phép tính đơn giản, ranh giới dependency có thể chưa được thể hiện tốt.

## 7. Review khả năng mở rộng và thay đổi

Bridge có giá trị khi thêm một biến thể ở một chiều không buộc phải tạo lại mọi tổ hợp với chiều còn lại. Hãy thử đặt hai thay đổi giả định:

- **Thêm Abstraction:** thêm `VoiceRemoteControl`. Có phải sửa `Television`, `Radio` hoặc các renderer hiện tại không?
- **Thêm Implementor:** thêm `SmartSpeaker`. Có phải tạo `BasicRemoteSmartSpeaker`, `AdvancedRemoteSmartSpeaker` hay chỉ cần cài đặt hợp đồng phù hợp?

Nếu mọi tổ hợp vẫn cần một lớp riêng, hai chiều có thể vẫn đang bị ghép. Nếu thêm một phương thức vào Implementor buộc tất cả backend cập nhật, kiểm tra xem thao tác đó có thực sự thuộc hợp đồng cốt lõi hay nên là capability riêng.

Không phải mọi interface đều cần mở rộng ngay. Đừng thêm abstraction cho khả năng giả định chưa có nhu cầu. Bridge làm rõ các trục thay đổi thực tế; nó không phải lý do để tạo một hierarchy cho mọi tùy chọn có thể xuất hiện trong tương lai.

## 8. Ví dụ review một thay đổi

Giả sử một pull request thêm `Projector` và `FocusRemoteControl`. Khi review, có thể đi theo trình tự:

1. **Hợp đồng:** `FocusDevice` có quy định miền tiêu cự, đơn vị và kết quả đọc lại không?
2. **Composition:** `FocusRemoteControl` có nhận `FocusDevice` qua constructor không?
3. **Tương thích:** `Projector` có đáp ứng hợp đồng mà không giả vờ hỗ trợ capability khác không?
4. **Wiring:** factory có cho phép ghép Focus Remote với Projector và từ chối ghép với Speaker không?
5. **Lifecycle:** ai sở hữu kết nối máy chiếu, ai đóng nó và có thể chia sẻ giữa phiên không?
6. **Testability:** có fake `FocusDevice` để kiểm tra quy tắc tăng/giảm tiêu cự không?
7. **Regression:** các Remote hiện tại có giữ nguyên hành vi sau khi mở rộng không?

Một nhận xét review hữu ích phải chỉ ra bằng chứng và tác động, ví dụ: “`FocusRemoteControl` đang nhận `Device` rồi kiểm tra lớp thiết bị cụ thể. Hãy đổi constructor sang `FocusDevice` để hợp đồng thể hiện capability bắt buộc và factory có thể kiểm tra tổ hợp trước khi khởi tạo.” Nhận xét như vậy đưa ra nguyên nhân, rủi ro và hướng sửa cụ thể.

## Checklist chi tiết dùng trong pull request

Có thể sao chép danh sách sau vào phần review của một thay đổi Bridge:

### Hợp đồng

- [ ] Implementor chỉ chứa thao tác có ngữ nghĩa chung.
- [ ] Tiền điều kiện, hậu điều kiện, bất biến và quy tắc lỗi được mô tả.
- [ ] Đơn vị và miền dữ liệu nhất quán giữa các triển khai.
- [ ] Capability tùy chọn được tách riêng.
- [ ] Không có phương thức giả, no-op hoặc lỗi không được quy định.

### Composition và wiring

- [ ] Abstraction nhận Implementor qua constructor.
- [ ] Dependency được giữ bằng trường `private final` khi phù hợp.
- [ ] Abstraction không tạo Concrete Implementor.
- [ ] Không dò lớp cụ thể để bù cho hợp đồng yếu.
- [ ] Composition root hoặc factory chọn và xác thực tổ hợp.
- [ ] Cấu hình thiếu hoặc sai được báo lỗi rõ ràng.

### Tương thích

- [ ] Mọi Concrete Implementor đáp ứng cùng hợp đồng.
- [ ] Không có implementation siết chặt tiền điều kiện.
- [ ] Trạng thái và hậu điều kiện có thể quan sát nhất quán.
- [ ] Lỗi phần cứng và lỗi đầu vào được phân biệt phù hợp.
- [ ] Tổ hợp không hỗ trợ bị từ chối tại ranh giới khởi tạo.

### Lifecycle

- [ ] Ownership của mỗi dependency được xác định.
- [ ] Scope phù hợp với trạng thái và tài nguyên.
- [ ] Tài nguyên được đóng bởi thành phần sở hữu.
- [ ] Thread safety và chia sẻ trạng thái được xem xét.
- [ ] Thay implementation có quy tắc về trạng thái, request đang chạy và giải phóng.

### Kiểm thử

- [ ] Unit test Abstraction dùng fake hoặc stub.
- [ ] Contract test chạy trên từng Concrete Implementor.
- [ ] Factory/wiring test bao phủ cặp hợp lệ và không hợp lệ.
- [ ] Integration test kiểm tra các ranh giới bên ngoài quan trọng.
- [ ] Regression test bảo vệ hành vi công khai.
- [ ] Test không phụ thuộc không cần thiết vào lớp cụ thể hoặc chi tiết private.

### Khả năng mở rộng

- [ ] Thêm Refined Abstraction không buộc sửa Concrete Implementor hiện tại.
- [ ] Thêm Concrete Implementor không buộc tạo lớp kết hợp cho mọi Abstraction.
- [ ] Thay đổi hợp đồng được đánh giá tác động tới mọi triển khai.
- [ ] Không tạo thêm tầng abstraction khi chưa có trục biến thể thực tế.

## Ghi nhớ

Một review Bridge tốt kiểm tra cả thiết kế lẫn khả năng vận hành. Hợp đồng Implementor phải có ngữ nghĩa rõ và các Concrete Implementor phải thay thế được. Abstraction nhận dependency qua composition; composition root chịu trách nhiệm wiring và xác thực tương thích. Ownership, lifecycle, thread safety và thay thế implementation phải được quy định. Fake/stub giúp kiểm thử Abstraction, contract test xác minh từng Implementor và integration test kiểm tra các cặp thực tế. Checklist chỉ có giá trị khi từng mục được đánh giá bằng bằng chứng cụ thể trong mã và kiểm thử.
