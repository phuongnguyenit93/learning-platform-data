# Duy trì lớp tương thích tạm thời khi cần giữ API cũ cho client

Khi refactor một hệ thống sang Bridge, cấu trúc lớp bên trong có thể thay đổi đáng kể. Tuy nhiên, client hiện tại có thể đang phụ thuộc vào tên lớp, constructor và các phương thức công khai cũ. Nếu đổi API ngay lập tức, nhiều client phải sửa và phát hành cùng lúc.

Một cách chuyển đổi an toàn là giữ lại **lớp tương thích tạm thời** (compatibility facade hoặc shim). Lớp này giữ bề mặt API cũ và ủy quyền công việc cho abstraction mới của Bridge. Nó cho phép client cũ tiếp tục hoạt động trong thời gian các caller được di chuyển dần.

Lớp tương thích chỉ nên làm nhiệm vụ chuyển tiếp lời gọi. Quy tắc điều khiển phải nằm trong abstraction mới; thao tác thiết bị phải nằm trong implementor. Nếu lớp cũ tiếp tục chứa một bản sao logic nghiệp vụ, hệ thống sẽ có hai đường thực thi và rất dễ lệch hành vi.

## Tình huống trước khi refactor

Giả sử thư viện điều khiển thiết bị từng cung cấp lớp `Remote` với API công khai:

```java
Remote remote = new Remote(device);
remote.pressPowerButton();
remote.raiseVolume();
```

Nhiều ứng dụng đã biên dịch hoặc viết code dựa trên constructor `Remote(Device)`, tên lớp `Remote`, `pressPowerButton()` và `raiseVolume()`. Trong quá trình refactor, ta muốn có hai chiều biến thể:

- **Loại điều khiển:** `RemoteControl`, `AdvancedRemoteControl`.
- **Loại thiết bị:** `Tv`, `Radio` và các thiết bị tương lai.

Bridge mới dùng `Device` làm Implementor contract. `RemoteControl` giữ tham chiếu đến `Device` bằng composition và ủy quyền thao tác nền tảng. `AdvancedRemoteControl` mở rộng hành vi điều khiển. Client mới sử dụng API này trực tiếp.

Trong giai đoạn chuyển tiếp, client cũ vẫn cần `Remote`. Ta giữ lớp đó làm lớp tương thích, nhưng chuyển phần thực thi sang Bridge mới.

## Cấu trúc sau khi thêm lớp tương thích

```mermaid
classDiagram
    class LegacyClient
    class Remote {
        <<deprecated compatibility facade>>
        -RemoteControl delegate
        +pressPowerButton()
        +raiseVolume()
    }
    class RemoteControl {
        -Device device
        +togglePower()
        +volumeUp()
    }
    class AdvancedRemoteControl {
        +mute()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +isEnabled()
        +getVolume()
        +setVolume(value)
    }
    class Tv
    class Radio
    LegacyClient --> Remote : API cũ
    Remote --> RemoteControl : ủy quyền
    RemoteControl <|-- AdvancedRemoteControl
    RemoteControl --> Device : composition
    Device <|.. Tv
    Device <|.. Radio
```

`Remote` là một lớp tương thích ở biên API cũ. Nó không phải là một nhánh thứ ba của Bridge và không tham gia vào hệ phân cấp abstraction mới. Nó chỉ chuyển các lời gọi cũ sang phương thức tương ứng của `RemoteControl`.

## Xây dựng Bridge mới trước

Trước khi viết lớp tương thích, hãy tạo abstraction và implementor mới. Ví dụ rút gọn sau thể hiện hợp đồng và cách ủy quyền:

```java
// Implementor contract.
public interface Device {
    void powerOn();
    void powerOff();
    boolean isEnabled();
    int getVolume();
    void setVolume(int volume);
}
```

```java
import java.util.Objects;

// Abstraction mới.
public class RemoteControl {
    private final Device device;

    public RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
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

    protected final Device device() {
        return device;
    }
}
```

```java
// Refined Abstraction mới.
public class AdvancedRemoteControl extends RemoteControl {
    public AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        device().setVolume(0);
    }
}
```

Concrete Implementor như `Tv` và `Radio` hiện thực `Device`. Mỗi lớp sở hữu trạng thái và cách điều khiển thiết bị của mình. `RemoteControl` không cần biết lớp concrete nào đang được sử dụng.

## Giữ API cũ bằng một lớp ủy quyền mỏng

Giả sử API cũ có đúng constructor và hai phương thức đã nêu. Lớp tương thích giữ nguyên các chữ ký này và ủy quyền cho `RemoteControl`:

```java
/**
 * API cũ được giữ tạm thời để hỗ trợ các client chưa di chuyển.
 * @deprecated Dùng RemoteControl hoặc AdvancedRemoteControl.
 */
@Deprecated
public class Remote {
    private final RemoteControl delegate;

    /** Giữ nguyên constructor cũ Remote(Device). */
    public Remote(Device device) {
        this.delegate = new RemoteControl(device);
    }

    /** Giữ nguyên tên phương thức cũ. */
    public void pressPowerButton() {
        delegate.togglePower();
    }

    /** Giữ nguyên tên phương thức cũ. */
    public void raiseVolume() {
        delegate.volumeUp();
    }
}
```

Client cũ vẫn có thể chạy:

```java
Device device = new Tv();
Remote remote = new Remote(device);
remote.pressPowerButton();
remote.raiseVolume();
```

Client mới có thể dùng Bridge trực tiếp:

```java
Device device = new Tv();
AdvancedRemoteControl remote = new AdvancedRemoteControl(device);
remote.togglePower();
remote.volumeUp();
remote.mute();
```

Hai loại client đi qua hai bề mặt API khác nhau nhưng dùng chung một luồng thực thi ở `RemoteControl`. Khi sửa quy tắc bật/tắt hoặc tăng âm lượng, ta chỉ sửa abstraction mới. Lớp `Remote` tiếp tục chuyển tiếp và không chứa bản sao logic.

Ví dụ giả định constructor cũ đã nhận `Device`. Nếu API cũ nhận một kiểu thiết bị legacy khác, hãy giữ nguyên kiểu tham số công khai đó và chuyển đổi ở bên trong lớp tương thích bằng một Adapter riêng. Không đổi constructor cũ sang kiểu mới chỉ để làm cho code nội bộ tiện hơn.

## Những gì phải giữ để client cũ tiếp tục tương thích

Trước khi tạo shim, hãy kiểm kê chính xác hợp đồng công khai mà client đang sử dụng. Tùy mức tương thích cần duy trì, những yếu tố sau có thể ảnh hưởng:

| Thành phần API cũ | Điều cần giữ trong lớp tương thích |
|---|---|
| Tên lớp và package | Giữ fully qualified class name để client đã biên dịch tiếp tục tìm thấy lớp. |
| Constructor | Giữ khả năng gọi với cùng kiểu tham số và thứ tự tham số. |
| Phương thức công khai | Giữ tên, kiểu tham số, kiểu trả về và khả năng truy cập. |
| Phương thức static | Giữ là static nếu client cũ gọi qua tên lớp. |
| Exception công khai | Giữ hành vi lỗi và các checked exception mà API cũ cam kết. |
| Hành vi quan sát được | Giữ giá trị trả về, tác động phụ, thứ tự thao tác và quy tắc xử lý đầu vào. |
| Khả năng kế thừa | Nếu lớp cũ từng cho phép subclass, không tự ý thêm `final` hoặc thu hẹp các điểm mở rộng mà client có thể đang sử dụng. |

Với Java binary compatibility, giữ nguyên tên lớp đầy đủ và các method/constructor descriptor là điều đặc biệt quan trọng. Thay đổi kiểu tham số hoặc kiểu trả về có thể khiến bytecode cũ không liên kết được. `@Deprecated` tự nó không phá tương thích; nó chỉ đánh dấu API nên được thay thế.

Không phải mọi dự án đều cần giữ mọi chi tiết mãi mãi. Hãy xác định rõ đang bảo đảm source compatibility, binary compatibility hay chỉ một giai đoạn chuyển đổi có thời hạn. Nếu API cũ có hành vi bất thường nhưng đã được client dựa vào, hãy đánh giá riêng trước khi thay đổi; không âm thầm sửa hành vi trong lúc chỉ định làm refactor cấu trúc.

## Ánh xạ phương thức cũ sang API mới

Trước khi viết shim, lập bảng ánh xạ cho từng phương thức. Điều này giúp phát hiện trường hợp tên gọi cũ không tương ứng một-một với API mới.

| API cũ | API Bridge mới | Việc lớp tương thích cần làm |
|---|---|---|
| `pressPowerButton()` | `togglePower()` | Chuyển tiếp trực tiếp. |
| `raiseVolume()` | `volumeUp()` | Chuyển tiếp trực tiếp. |
| `lowerVolume()` | `volumeDown()` | Chuyển tiếp trực tiếp nếu API mới hỗ trợ cùng ngữ nghĩa. |
| `muteDevice()` | `mute()` trên `AdvancedRemoteControl` | Dùng abstraction mới có capability phù hợp; không tự viết lại logic đặt âm lượng. |

Nếu phương thức cũ nhận tham số khác định dạng, trả về kiểu khác hoặc có checked exception khác, shim có thể chuyển đổi dữ liệu và exception ở ranh giới. Việc chuyển đổi phải rõ ràng và có kiểm thử. Không để shim âm thầm bỏ tham số, nuốt lỗi hoặc trả về giá trị giả.

Nếu một phương thức cũ không còn ý nghĩa trong mô hình mới, cần quyết định rõ: giữ hành vi bằng một chính sách tương đương, đánh dấu không còn hỗ trợ với lỗi được tài liệu hóa, hoặc lên kế hoạch thay đổi breaking API trong phiên bản chính tiếp theo. Không giữ một phương thức có vẻ hoạt động nhưng thực tế không làm gì.

## Kiểm thử lớp tương thích

Lớp shim rất mỏng nhưng vẫn là một phần của hợp đồng công khai, nên cần kiểm thử nó. Một fake device giúp xác nhận lời gọi cũ được chuyển đúng sang Bridge:

```java
class RecordingDevice implements Device {
    boolean enabled;
    int volume = 20;
    int powerOnCalls;
    int powerOffCalls;

    @Override
    public void powerOn() {
        enabled = true;
        powerOnCalls++;
    }

    @Override
    public void powerOff() {
        enabled = false;
        powerOffCalls++;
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
        this.volume = volume;
    }
}
```

Ví dụ kiểm thử JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class RemoteCompatibilityTest {
    @Test
    void oldPowerMethodDelegatesToNewAbstraction() {
        RecordingDevice device = new RecordingDevice();
        Remote oldApi = new Remote(device);

        oldApi.pressPowerButton();

        assertEquals(1, device.powerOnCalls);
        assertEquals(0, device.powerOffCalls);
    }

    @Test
    void oldVolumeMethodUsesNewVolumeBehavior() {
        RecordingDevice device = new RecordingDevice();
        Remote oldApi = new Remote(device);

        oldApi.raiseVolume();

        assertEquals(30, device.volume);
    }
}
```

Ngoài kiểm thử ủy quyền, hãy giữ một fixture client cũ sử dụng đúng package, constructor và method trước refactor. Có thể biên dịch fixture đó với phiên bản API cũ rồi chạy bytecode đã biên dịch trên phiên bản mới để kiểm tra binary compatibility. Kiểm thử source compatibility riêng bằng cách biên dịch lại source client cũ với thư viện mới.

Các kiểm thử cũng nên xác nhận hành vi lỗi: đầu vào `null`, thiết bị gặp lỗi, exception có được truyền hoặc chuyển đổi đúng như hợp đồng cũ, và shim không thực hiện thao tác hai lần.

## Kế hoạch di chuyển caller theo từng giai đoạn

Một lớp tương thích chỉ hữu ích khi có kế hoạch sử dụng và loại bỏ nó:

1. **Kiểm kê caller.** Tìm các nơi tạo lớp cũ và gọi từng phương thức. Ghi nhận client nội bộ, client bên ngoài và các phiên bản thư viện đang được dùng.
2. **Đóng băng hợp đồng cũ.** Ghi lại constructor, method, exception, kết quả và các hành vi quan sát được cần giữ.
3. **Xây dựng Bridge mới.** Tạo `Implementor`, concrete implementor, `Abstraction` và `Refined Abstraction`; kiểm thử chúng độc lập.
4. **Thêm lớp tương thích.** Giữ chữ ký cũ và ủy quyền đến abstraction mới. Không sao chép quy tắc nghiệp vụ vào shim.
5. **Đánh dấu deprecated và cung cấp hướng dẫn.** Ghi rõ API thay thế, ví dụ chuyển đổi và phiên bản dự kiến loại bỏ. Nếu dùng Javadoc `@deprecated`, mô tả hành động thay thế cụ thể.
6. **Di chuyển caller dần dần.** Chuyển từng client sang `RemoteControl` hoặc `AdvancedRemoteControl`, chạy kiểm thử sau mỗi lần thay đổi.
7. **Theo dõi mức sử dụng còn lại.** Dùng tìm kiếm mã nguồn, cảnh báo biên dịch hoặc telemetry phù hợp để biết client nào còn gọi API cũ. Không thu thập dữ liệu nhạy cảm chỉ để đo việc sử dụng API.
8. **Loại bỏ ở thời điểm đã công bố.** Khi các caller được hỗ trợ đã chuyển và chính sách phiên bản cho phép, xóa lớp tương thích trong một breaking release có thông báo rõ ràng.

Nếu thư viện có nhiều phiên bản client độc lập, có thể cần giữ shim lâu hơn dự kiến. Thời hạn loại bỏ nên dựa trên chính sách hỗ trợ và mức sử dụng thực tế, không chỉ dựa trên việc code mới đã hoàn thành.

## Những sai lầm cần tránh

- **Giữ hai bộ logic:** shim tự bật/tắt thiết bị thay vì gọi `RemoteControl.togglePower()`. Điều này làm kết quả giữa API cũ và mới có thể khác nhau.
- **Đổi chữ ký cũ:** thay constructor `Remote(Device)` bằng `RemoteControl(Device)` khiến client cũ không còn liên kết được.
- **Đánh dấu deprecated rồi bỏ triển khai:** cảnh báo deprecation không thay thế yêu cầu giữ hành vi trong giai đoạn tương thích.
- **Tạo một shim cho từng tổ hợp:** không tạo `OldRemoteForTv` và `OldRemoteForRadio` nếu API cũ chỉ đại diện một loại điều khiển. Một lớp tương thích nên chuyển tiếp tới abstraction Bridge và để implementor được chọn qua composition.
- **Đưa concrete implementation vào shim:** lớp tương thích không nên tự tạo `Tv` hoặc `Radio` nếu trước đây client truyền thiết bị vào. Giữ nguyên quyền sở hữu và cách cung cấp dependency của API cũ.
- **Xóa lớp cũ khi chưa kiểm tra caller:** một client bên ngoài có thể vẫn dùng bytecode cũ dù code trong repository đã chuyển hết.
- **Coi shim là Bridge:** lớp tương thích chỉ bảo vệ API cũ. Bridge thực sự nằm ở quan hệ giữa abstraction mới và implementor contract.

## Phân biệt với Adapter và Strategy

Lớp tương thích trong bài này giữ API cũ và chuyển tiếp lời gọi sang abstraction mới; nó thường gần với Facade hoặc compatibility wrapper. Nếu API của một đối tượng legacy không khớp với `Device`, có thể đặt thêm Adapter tại biên để chuyển đổi interface đó. Adapter giải quyết sự không tương thích giữa hai hợp đồng.

Bridge vẫn là cấu trúc chính tách loại điều khiển khỏi loại thiết bị. Strategy có thể được dùng bên trong remote để thay một chính sách, chẳng hạn quy tắc điều chỉnh âm lượng hoặc khóa kênh. Các mẫu này có thể cùng xuất hiện nhưng mỗi mẫu giải quyết một trách nhiệm khác nhau.

Khi cần giữ API cũ, hãy giữ lớp tương thích nhỏ, bảo toàn chữ ký và hành vi đã công bố, rồi ủy quyền toàn bộ xử lý cho Bridge mới. Cách này giúp client có thời gian chuyển đổi mà hệ thống chỉ còn một nơi thực hiện quy tắc nghiệp vụ và một cấu trúc rõ ràng để mở rộng hai chiều biến thể.
