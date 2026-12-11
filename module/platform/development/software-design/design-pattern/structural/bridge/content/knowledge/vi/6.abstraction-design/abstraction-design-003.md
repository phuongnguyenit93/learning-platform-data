# Giữ tham chiếu Implementor ở phạm vi truy cập phù hợp

Trong Bridge, abstraction cần giữ một tham chiếu tới implementor để ủy quyền các thao tác nền tảng. Câu hỏi thiết kế quan trọng là ai được phép nhìn thấy và sử dụng tham chiếu đó. Nếu công khai thuộc tính hoặc getter một cách tùy tiện, mã bên ngoài có thể bỏ qua abstraction và phụ thuộc trực tiếp vào implementor. Nếu giới hạn truy cập quá chặt, các lớp refined abstraction lại không thể bổ sung hành vi cần thiết.

Với Java, lựa chọn mặc định tốt thường là giữ tham chiếu implementor bằng `private final`, nhận nó qua constructor và cung cấp các phương thức `protected` có mục đích rõ ràng cho lớp con. Chỉ dùng `protected` cho chính thuộc tính khi lớp con thực sự cần thao tác trực tiếp với hợp đồng implementor và quyền đó là một phần có chủ đích của thiết kế mở rộng.

## 1. Phạm vi truy cập quyết định ai có thể dùng tham chiếu

Java có bốn mức truy cập thường gặp:

| Mức truy cập | Ai có thể truy cập | Ý nghĩa khi áp dụng cho tham chiếu Implementor |
|---|---|---|
| `private` | Chỉ bên trong lớp khai báo (và các lớp lồng nhau được Java cho phép truy cập) | Giữ implementor hoàn toàn dưới quyền kiểm soát của abstraction |
| Không ghi modifier (package-private) | Các lớp trong cùng package | Hữu ích khi abstraction và một số lớp cộng tác được đóng gói cùng nhau |
| `protected` | Các lớp cùng package và lớp con theo quy tắc truy cập của Java | Cho phép lớp con mở rộng hành vi dựa trên implementor |
| `public` | Mọi mã có thể nhìn thấy kiểu khai báo | Công khai tham chiếu như một phần API của abstraction |

Các mức truy cập này điều chỉnh quyền truy cập của mã Java; chúng không thay đổi bản chất của Bridge. Một thuộc tính `private Device device` và một thuộc tính `protected Device device` đều có thể nối abstraction với implementor. Khác biệt nằm ở việc ai có quyền gọi trực tiếp các thao tác của `Device`.

`protected` có quy tắc truy cập hơi đặc biệt khi lớp con nằm ở package khác: lớp con được truy cập thành viên protected kế thừa theo quy tắc của Java, nhưng không thể dùng quyền đó để truy cập tùy ý thành viên protected trên một đối tượng bất kỳ của lớp cha. Khi thiết kế API cho kế thừa, nên ưu tiên các phương thức protected có mục đích rõ ràng thay vì dựa vào việc lớp con thao tác trực tiếp trên một trường protected.

## 2. Vì sao thường nên bắt đầu với `private final`

Abstraction chịu trách nhiệm điều phối hành vi mức cao. Phía gọi nên làm việc với các thao tác như `togglePower()` hoặc `mute()`, thay vì lấy thiết bị ra rồi tự gọi `enable()`, `disable()` hay `setVolume()`. Nếu tham chiếu implementor là `public`, hoặc có getter public trả về implementor, bất kỳ client nào cũng có thể phụ thuộc vào chi tiết điều phối bên trong abstraction.

Ví dụ, API như sau làm lộ tham chiếu:

```java
public class RemoteControl {
    public Device device;

    public Device getDevice() {
        return device;
    }
}
```

Client có thể gọi `remote.getDevice().setVolume(0)` hoặc thậm chí gán một thiết bị khác vào `remote.device`. Khi đó client biết abstraction đang dùng `Device`, có thể tự thực hiện các thao tác mà abstraction đáng lẽ phải điều phối, và có thể phá vỡ các bất biến mà lớp điều khiển cần giữ.

Thiết kế kín hơn là:

```java
public abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public final void togglePower() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }
}
```

Tham chiếu được gán đúng một lần khi khởi tạo. `final` ngăn mã trong lớp vô tình thay nó sang một implementor khác sau đó; `private` ngăn lớp con và client truy cập trực tiếp. Abstraction vẫn có thể gọi các phương thức của `Device` và cung cấp hành vi công khai cho client.

## 3. Cho lớp con quyền mở rộng qua phương thức `protected`

`private` không có nghĩa là refined abstraction không thể dùng implementor. Lớp cha có thể cung cấp các điểm mở rộng protected, chỉ để lộ đúng thao tác mà lớp con cần. Cách này giữ quyền kiểm soát tham chiếu ở abstraction trong khi vẫn cho phép kế thừa hành vi.

Ví dụ dưới đây có `AdvancedRemote` cần bổ sung thao tác tắt tiếng. Lớp con không cần lấy toàn bộ đối tượng `Device`; nó chỉ cần yêu cầu abstraction đặt âm lượng về không:

```java
import java.util.Objects;

interface Device {
    void enable();
    void disable();
    boolean isEnabled();
    int getVolume();
    void setVolume(int level);
}

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public final void togglePower() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }

    public final void volumeUp() {
        device.setVolume(device.getVolume() + 10);
    }

    // Điểm mở rộng dành cho refined abstraction.
    protected final void setDeviceVolume(int level) {
        device.setVolume(level);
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

`AdvancedRemote` chỉ nhìn thấy thao tác `setDeviceVolume`, không nhìn thấy trường `device`. Phương thức `protected` là một phần giao diện kế thừa của `RemoteControl`; `final` ngăn lớp con thay đổi cách lớp cha thực hiện thao tác này. Nếu lớp con cần một hành vi khác, abstraction có thể bổ sung một phương thức protected mới với tên và ý nghĩa cụ thể.

Đây là cách phù hợp khi abstraction muốn giữ quyền sở hữu tham chiếu nhưng vẫn cần cung cấp một số khả năng cho các lớp con. Các phương thức protected nên biểu diễn thao tác có ý nghĩa trong thiết kế, thay vì tạo một bản sao đầy đủ của interface implementor dưới dạng các phương thức chuyển tiếp không cần thiết.

## 4. Khi nào thuộc tính `protected` là hợp lý?

Có trường hợp refined abstraction cần phối hợp nhiều thao tác implementor hoặc cần tận dụng hợp đồng implementor theo cách linh hoạt. Nếu đó là một yêu cầu mở rộng có chủ đích, thuộc tính `protected final` có thể là lựa chọn hợp lý:

```java
abstract class RemoteControl {
    protected final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        device.setVolume(0);
    }
}
```

Ở đây `final` vẫn quan trọng: lớp con được gọi các thao tác trên implementor nhưng không thể gán lại tham chiếu `device`. Cách này ngắn gọn và dễ hiểu nếu các lớp con thực sự cần truy cập nhiều thao tác của implementor.

Tuy vậy, một trường protected tạo ra hợp đồng kế thừa rộng hơn. Mỗi lớp con có thể sử dụng bất kỳ phương thức nào trên `Device`, và các thay đổi đối với interface implementor có thể ảnh hưởng tới toàn bộ cây kế thừa. Khi đó:

- Lớp con có thể bắt đầu chứa logic điều phối mà đáng lẽ thuộc lớp abstraction.
- Lớp con có thể phụ thuộc vào những thao tác implementor vốn chỉ được dự định dùng nội bộ.
- Việc thay đổi cấu trúc hoặc thu hẹp hợp đồng implementor có thể trở thành thay đổi phá vỡ các lớp con.
- Một lớp con có thể gọi implementor theo thứ tự không phù hợp với bất biến mà abstraction muốn duy trì.

Vì thế, hãy dùng `protected final` field khi quyền truy cập trực tiếp là một phần rõ ràng của API kế thừa, không chỉ vì viết mã nhanh hơn. Nếu lớp con chỉ cần một hoặc hai hành động, phương thức protected thường diễn đạt ý định tốt hơn.

## 5. Vì sao không nên mặc định dùng getter public?

Getter public có thể trông an toàn hơn trường public vì client không thể gán trực tiếp vào trường. Nhưng nếu getter trả về chính implementor, client vẫn có thể gọi mọi phương thức công khai của implementor:

```java
public Device getDevice() {
    return device;
}
```

Điều này làm lộ một phần cấu trúc bên trong. Mã sử dụng có thể bắt đầu kiểm tra `instanceof Television`, ép kiểu sang lớp cụ thể hoặc gọi các thao tác thiết bị ngoài luồng điều phối của abstraction. Khi đó abstraction mất vai trò là điểm truy cập mức cao.

Nếu client cần biết trạng thái thiết bị, hãy cân nhắc cung cấp một phương thức công khai trả về thông tin nghiệp vụ cần thiết, ví dụ `isPoweredOn()` hoặc `currentVolume()`. Nếu client cần thay đổi thiết bị, cung cấp hành động như `turnOn()` hoặc `setVolume(int)` ở abstraction. Chỉ trả về `Device` khi việc sử dụng implementor trực tiếp là yêu cầu thực sự của API và được chấp nhận như một cam kết thiết kế.

## 6. Chọn mức truy cập theo ranh giới package và API

Mức truy cập của trường implementor và mức truy cập của chính kiểu `Implementor` là hai quyết định riêng. Nếu abstraction và implementor nằm ở package khác nhau, kiểu implementor cùng các phương thức cần gọi phải có mức truy cập cho phép mã đó nhìn thấy. Một trường `private Device device` vẫn có thể có kiểu `public interface Device`; `private` chỉ che trường, không làm interface trở thành private.

| Bố trí mã | Gợi ý phạm vi |
|---|---|
| Abstraction là API được dùng bởi nhiều package; implementor chỉ là chi tiết nội bộ | Kiểu implementor có thể nằm trong package nội bộ phù hợp; giữ tham chiếu `private` và chỉ công khai hành vi abstraction |
| Các refined abstraction nằm trong package khác và cần mở rộng từ bên ngoài | Cung cấp constructor và các điểm mở rộng `protected` có chủ đích; cân nhắc `protected final` accessor hoặc phương thức chuyển tiếp |
| Các lớp abstraction và refined abstraction nằm cùng package, do cùng nhóm kiểm soát | Package-private có thể đủ cho các thành phần nội bộ, nhưng không nên dùng thay cho một hợp đồng kế thừa rõ ràng |
| Lớp con cần nhiều thao tác implementor và hợp đồng đó ổn định | Có thể dùng `protected final` field, ghi nhận đây là một phần API kế thừa |
| Client chỉ cần hành vi nghiệp vụ mức cao | Giữ implementor `private`; không cung cấp getter public trả về implementor |

Nếu cần cho lớp con ở package khác kế thừa abstraction, constructor của abstraction thường là `protected` hoặc `public` tùy mục tiêu tạo đối tượng. `protected` constructor cho phép lớp con gọi `super(...)` nhưng không cho client bất kỳ tạo trực tiếp abstraction nếu lớp đó là abstract. Constructor không thay thế quy tắc truy cập của kiểu implementor: kiểu và constructor cụ thể được dùng để tạo implementor phải nhìn thấy được tại nơi khởi tạo.

## 7. Thay thế implementor và vòng đời tham chiếu

Một trường `private final` phù hợp khi implementation được chọn lúc tạo abstraction và không thay đổi trong suốt vòng đời đối tượng. Đây là lựa chọn đơn giản, dễ suy luận và dễ kiểm thử.

Nếu yêu cầu cần thay implementation khi đối tượng đã tồn tại, không nên bỏ `final` và công khai trường. Hãy quyết định rõ ai được phép thay thế, khi nào thay thế hợp lệ và trạng thái nào phải được giữ nhất quán. Có thể cung cấp một phương thức thay thế có kiểm soát:

```java
abstract class RemoteControl {
    private Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    protected final Device currentDevice() {
        return device;
    }

    public final void connectTo(Device newDevice) {
        this.device = java.util.Objects.requireNonNull(newDevice);
    }
}
```

Ví dụ này cho thấy tham chiếu có thể thay đổi nhưng quyền thay đổi vẫn được kiểm soát qua phương thức. Trong hệ thống thực tế, `connectTo` nên có mức truy cập phù hợp với yêu cầu: có thể là `protected` nếu chỉ lớp con được thay, package-private nếu chỉ thành phần cùng package được thay, hoặc `public` nếu client được phép chọn thiết bị. Cũng cần cân nhắc đồng bộ hóa nếu nhiều luồng có thể thay hoặc sử dụng thiết bị đồng thời.

Phương thức `currentDevice()` ở ví dụ trên trả về implementor cho lớp con, vì vậy nó mở quyền rộng hơn các phương thức chuyển tiếp như `setDeviceVolume`. Chỉ dùng accessor như vậy khi lớp con thật sự cần toàn bộ hợp đồng; nếu không, hãy thay nó bằng các phương thức protected cụ thể. Thay thế implementor là quyết định về vòng đời và cấu hình, không phải hệ quả bắt buộc của Bridge.

## 8. Checklist trước khi chốt phạm vi truy cập

Trước khi chọn modifier cho tham chiếu implementor, hãy tự hỏi:

1. Client có cần biết implementor đang được dùng không, hay chỉ cần gọi hành vi abstraction?
2. Refined abstraction cần những thao tác implementor nào? Có thể cung cấp qua các phương thức protected hẹp hơn không?
3. Lớp con có thực sự cần tham chiếu trực tiếp không? Nếu có, hợp đồng đó có ổn định và được xem là API kế thừa không?
4. Implementor được chọn một lần qua constructor hay cần thay thế trong lúc chạy?
5. Kiểu implementor và các phương thức của nó có hiển thị đúng phạm vi package cần thiết không?
6. Có getter hoặc trường public nào khiến client bỏ qua abstraction và phụ thuộc vào implementation không?

Trong phần lớn thiết kế Bridge, `private final` cho tham chiếu cùng các phương thức protected có mục đích rõ ràng tạo được ranh giới tốt: abstraction kiểm soát implementor, lớp con có đủ điểm mở rộng, và client chỉ thấy API mức cao. `protected final` field vẫn có chỗ dùng khi quyền truy cập trực tiếp là chủ ý của thiết kế kế thừa. Hãy chọn mức truy cập nhỏ nhất vẫn đáp ứng nhu cầu mở rộng thực tế, để hai chiều abstraction và implementation tiếp tục thay đổi độc lập mà không làm lộ chi tiết nội bộ không cần thiết.
