# Thay lời gọi kế thừa bằng delegation qua tham chiếu implementation

## Mục tiêu của refactor

Trong một thiết kế điều khiển thiết bị cũ, lớp remote có thể kế thừa trực tiếp từ `Television` hoặc `Radio` để sử dụng các phương thức bật nguồn, đọc âm lượng và đổi kênh. Cách làm này giúp gọi phương thức kế thừa rất nhanh, nhưng nó biến remote thành một loại thiết bị. Khi thêm loại remote hoặc thiết bị, các lớp phải được ghép theo từng cặp và logic điều khiển dễ bị lặp.

Mẫu **Bridge** thay quan hệ kế thừa giữa remote và thiết bị bằng composition. Remote giữ một tham chiếu đến interface `Device`; các phương thức trước đây gọi trực tiếp phương thức kế thừa nay delegate qua tham chiếu đó.

Mục tiêu không phải chỉ đổi cú pháp từ `getVolume()` thành `device.getVolume()`. Cần phân chia trách nhiệm rõ ràng:

- Abstraction giữ lệnh điều khiển và chính sách ở mức remote.
- Implementor định nghĩa những thao tác nền tảng mà remote cần.
- ConcreteImplementor giữ trạng thái thiết bị, giới hạn phần cứng và cách gọi SDK hoặc giao thức cụ thể.

Sau bài học, bạn có thể:

- Nhận diện lời gọi và trạng thái mà một remote đang kế thừa từ lớp thiết bị.
- Trích xuất hợp đồng `Device` từ những thao tác thực sự được sử dụng.
- Thay các lời gọi kế thừa bằng delegation qua một field có kiểu interface.
- Di chuyển trạng thái phần cứng và chi tiết triển khai về concrete implementor.
- Refactor từng bước và kiểm tra rằng hành vi bên ngoài vẫn được giữ nguyên.

## Nhận diện thiết kế cũ

Giả sử ứng dụng có một lớp cơ sở thiết bị và hai loại thiết bị. Để tái sử dụng phương thức, nhóm phát triển tạo remote bằng cách kế thừa lớp thiết bị tương ứng:

```java
public class LegacyRemoteExample {
    static abstract class LegacyDevice {
        private boolean poweredOn;
        private int volume;
        private final int maxVolume;

        protected LegacyDevice(int initialVolume, int maxVolume) {
            this.maxVolume = maxVolume;
            setVolume(initialVolume);
        }

        public void powerOn() {
            poweredOn = true;
        }

        public void powerOff() {
            poweredOn = false;
        }

        public boolean isPoweredOn() {
            return poweredOn;
        }

        public int getVolume() {
            return volume;
        }

        public void setVolume(int value) {
            volume = Math.max(0, Math.min(maxVolume, value));
        }
    }

    static class Television extends LegacyDevice {
        Television() {
            super(20, 100);
        }
    }

    static class Radio extends LegacyDevice {
        Radio() {
            super(10, 30);
        }
    }

    static final class TelevisionRemote extends Television {
        void togglePower() {
            if (isPoweredOn()) {
                powerOff();
            } else {
                powerOn();
            }
        }

        void volumeUp() {
            setVolume(getVolume() + 10);
        }
    }

    static final class RadioRemote extends Radio {
        void togglePower() {
            if (isPoweredOn()) {
                powerOff();
            } else {
                powerOn();
            }
        }

        void volumeUp() {
            setVolume(getVolume() + 10);
        }
    }
}
```

Hai remote gọi được `isPoweredOn()`, `powerOn()`, `powerOff()`, `getVolume()` và `setVolume()` mà không cần giữ field thiết bị. Đổi lại, `TelevisionRemote` là một `Television`, còn `RadioRemote` là một `Radio`. Một remote không thể đổi sang điều khiển thiết bị khác bằng cách truyền một đối tượng khác vào constructor.

Logic `togglePower()` và `volumeUp()` cũng được sao chép. Nếu thêm `AdvancedTelevisionRemote`, `BasicRadioRemote` hoặc `ProjectorRemote`, số lớp kết hợp và đoạn mã lặp tiếp tục tăng.

## Lập bản đồ các lời gọi kế thừa

Trước khi sửa mã, tìm tất cả thành viên kế thừa mà remote đang sử dụng. Phân loại chúng theo ý nghĩa:

| Lời gọi hoặc dữ liệu cũ | Trách nhiệm sau refactor | Cách thay |
| --- | --- | --- |
| `isPoweredOn()` | Primitive của `Device` | `device.isPoweredOn()` |
| `powerOn()` | Primitive của `Device` | `device.powerOn()` |
| `powerOff()` | Primitive của `Device` | `device.powerOff()` |
| `getVolume()` | Primitive của `Device` | `device.getVolume()` |
| `setVolume(value)` | Primitive của `Device` | `device.setVolume(value)` |
| Field `poweredOn` | Trạng thái của concrete device | Chuyển vào `Television` hoặc `Radio`. |
| Field `volume`, `maxVolume` | Trạng thái và giới hạn phần cứng | Chuyển vào concrete device. |
| `togglePower()` | Chính sách của remote | Giữ ở `RemoteControl`, gọi các primitive qua `device`. |
| `volumeUp()` | Hành vi cấp cao của remote | Giữ ở refined abstraction, phối hợp đọc và ghi volume. |

Không phải mọi phương thức kế thừa đều được chuyển nguyên trạng sang interface. Chỉ đưa vào `Device` những thao tác mà abstraction cần và mọi implementation hợp lệ có thể thực hiện với cùng ngữ nghĩa. Các phương thức tiện ích không liên quan, chi tiết khởi tạo, field nội bộ hoặc API riêng của nhà sản xuất không nên xuất hiện trong hợp đồng chung.

## Trích xuất interface Implementor

Tạo interface `Device` từ những thao tác nền tảng mà remote đang sử dụng:

```java
interface Device {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
    int getVolume();
    void setVolume(int value);
}
```

Interface không cần biết thiết bị lưu trạng thái nguồn bằng boolean, gửi lệnh qua Bluetooth hay gọi SDK của nhà sản xuất. Nó chỉ quy định hành vi và ngữ nghĩa mà remote cần.

Hợp đồng cũng cần quy định những điều kiện quan trọng. Trong ví dụ, `getVolume()` trả về mức âm lượng hiện tại không âm; `setVolume(value)` áp dụng giới hạn mà thiết bị hỗ trợ; giá trị 0 có nghĩa là im tiếng. Nếu TV và Radio có miền âm lượng khác nhau, concrete implementor giữ giới hạn riêng thay vì buộc remote kiểm tra loại thiết bị.

## Thay lời gọi kế thừa bằng delegation

Sau khi có interface, abstraction giữ một field `Device`. Constructor nhận đối tượng thực tế từ bên ngoài. Mỗi lời gọi trước đây dựa vào kế thừa được thay bằng lời gọi qua field:

```java
abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device, "device");
    }

    protected final Device device() {
        return device;
    }

    public final void togglePower() {
        if (device.isPoweredOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void volumeUp() {
        device().setVolume(device().getVolume() + 10);
    }
}
```

`togglePower()` vẫn thuộc abstraction vì nó quyết định cần bật hay tắt. `isPoweredOn()`, `powerOn()` và `powerOff()` là các thao tác nền tảng nên được delegate. `volumeUp()` cũng thuộc remote: bước tăng 10 là chính sách điều khiển; thiết bị chịu trách nhiệm áp dụng giới hạn phần cứng khi nhận `setVolume()`.

Đừng chuyển một phương thức cấp cao xuống backend chỉ vì phương thức đó gọi backend. Cũng đừng để abstraction tự truy cập `Television` hoặc `Radio` bằng ép kiểu. Tất cả lời gọi cần thiết phải đi qua interface.

## Hoàn thiện concrete implementor

Các lớp thiết bị không còn là lớp cha của remote. Chúng triển khai interface `Device` và giữ trạng thái phần cứng của mình:

```java
final class Television implements Device {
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
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int value) {
        volume = Math.max(0, Math.min(100, value));
    }
}

final class Radio implements Device {
    private boolean poweredOn;
    private int volume = 10;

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
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int value) {
        volume = Math.max(0, Math.min(30, value));
    }
}
```

Hai lớp có thể dùng chung một hợp đồng nhưng giữ giới hạn khác nhau. Nếu thiết bị thật sử dụng giao thức hoặc SDK khác nhau, phần chuyển `powerOn()` thành lệnh cụ thể sẽ nằm trong từng concrete implementor.

## Ví dụ Java sau refactor

Đây là phiên bản hoàn chỉnh, đặt trong một file `BridgeRemoteRefactoringExample.java`. Remote được kết nối với thiết bị qua constructor; cùng một loại remote có thể điều khiển TV hoặc Radio.

```java
import java.util.Objects;

public class BridgeRemoteRefactoringExample {
    interface Device {
        void powerOn();
        void powerOff();
        boolean isPoweredOn();
        int getVolume();
        void setVolume(int value);
    }

    static abstract class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        protected final Device device() {
            return device;
        }

        public final void togglePower() {
            if (device.isPoweredOn()) {
                device.powerOff();
            } else {
                device.powerOn();
            }
        }
    }

    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    static final class AdvancedRemote extends RemoteControl {
        private boolean muted;
        private int previousVolume;

        AdvancedRemote(Device device) {
            super(device);
        }

        public void volumeUp() {
            device().setVolume(device().getVolume() + 10);
        }

        public void mute() {
            if (muted) {
                return;
            }

            int currentVolume = device().getVolume();
            device().setVolume(0);
            previousVolume = currentVolume;
            muted = true;
        }

        public void unmute() {
            if (!muted) {
                return;
            }

            device().setVolume(previousVolume);
            muted = false;
        }
    }

    static final class Television implements Device {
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
        public int getVolume() {
            return volume;
        }

        @Override
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }
    }

    static final class Radio implements Device {
        private boolean poweredOn;
        private int volume = 10;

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
        public int getVolume() {
            return volume;
        }

        @Override
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(30, value));
        }
    }

    public static void main(String[] args) {
        Device television = new Television();
        Device radio = new Radio();

        AdvancedRemote tvRemote = new AdvancedRemote(television);
        AdvancedRemote radioRemote = new AdvancedRemote(radio);

        tvRemote.togglePower();
        tvRemote.volumeUp();
        tvRemote.mute();
        tvRemote.unmute();

        radioRemote.togglePower();
        radioRemote.volumeUp();
    }
}
```

Hai remote cùng kiểu `AdvancedRemote` nhưng giữ hai implementor khác nhau. Không cần `AdvancedRemoteForTV` và `AdvancedRemoteForRadio`. Nếu thêm `Projector`, chỉ cần triển khai `Device` nếu projector thực sự hỗ trợ toàn bộ hợp đồng.

## Bảng đối chiếu trước và sau

| Trước refactor | Sau refactor | Ý nghĩa thay đổi |
| --- | --- | --- |
| `class TelevisionRemote extends Television` | `class AdvancedRemote extends RemoteControl` | Remote kế thừa abstraction, không kế thừa thiết bị. |
| Gọi `getVolume()` trực tiếp | Gọi `device().getVolume()` | Lời gọi backend đi qua implementor reference. |
| Gọi `setVolume(value)` trực tiếp | Gọi `device().setVolume(value)` | Concrete implementor quyết định cách áp dụng giá trị. |
| Dùng field thiết bị kế thừa | `RemoteControl` giữ `private final Device device` | Kết nối được thể hiện bằng composition. |
| Mỗi remote gắn với một loại thiết bị | Một remote nhận bất kỳ `Device` tương thích | Hai chiều biến thể có thể kết hợp độc lập. |

## Quy trình refactor từng bước

Để giảm rủi ro, thực hiện thay đổi theo từng bước nhỏ và giữ mã luôn ở trạng thái có thể kiểm tra:

1. **Ghi nhận hành vi hiện tại.** Viết kiểm thử cho bật/tắt, âm lượng, mute và các trường hợp biên đang được hỗ trợ. Ghi lại giới hạn phần cứng.
2. **Lập danh sách lời gọi kế thừa.** Tìm các lời gọi phương thức, field `protected`, override và lời gọi `super` mà remote đang sử dụng.
3. **Trích xuất interface.** Đưa các thao tác nền tảng cần thiết vào `Device`, giữ tên và ngữ nghĩa ổn định nếu phù hợp.
4. **Cho thiết bị triển khai interface.** Di chuyển trạng thái và chi tiết backend vào `Television`, `Radio` hoặc adapter cho API cũ.
5. **Thêm bridge reference.** Tạo field `private final Device device` và nhận nó qua constructor.
6. **Thay từng lời gọi.** Đổi lời gọi kế thừa như `getVolume()` thành `device.getVolume()`. Giữ chính sách cấp cao trong remote.
7. **Thay cây kế thừa.** Remote kế thừa `RemoteControl` hoặc triển khai abstraction interface phù hợp; bỏ quan hệ kế thừa trực tiếp từ thiết bị.
8. **Chạy kiểm thử hồi quy.** Xác nhận kết quả trước và sau tương đương đối với các hành vi đã cam kết.
9. **Xóa đường đi cũ.** Khi không còn client phụ thuộc, loại bỏ lớp ghép theo cặp và API kế thừa không còn cần thiết.

Nếu hệ thống đang có nhiều client phụ thuộc vào API cũ, có thể duy trì một facade hoặc adapter tạm thời để chuyển đổi dần. Không giữ hai nguồn trạng thái độc lập cho cùng một thiết bị trong thời gian chuyển tiếp; chúng có thể lệch nhau.

## Xử lý field, override và lời gọi super

Thay method call thường dễ hơn di chuyển state và hành vi đã override. Hãy kiểm tra kỹ các trường hợp sau:

- **Field kế thừa:** nếu remote đọc `protected int volume`, chuyển state đó về concrete implementor và cung cấp thao tác qua `Device`. Không sao chép field sang remote nếu nó mô tả trạng thái vật lý.
- **Override phương thức backend:** nếu `TelevisionRemote` override `setVolume()` để áp dụng giới hạn riêng của TV, chuyển giới hạn đó vào `Television`. Remote chỉ gọi `device.setVolume()`.
- **Override chính sách remote:** nếu lớp con override `volumeUp()` để tăng theo bước khác vì trải nghiệm người dùng, giữ biến thể đó ở refined abstraction hoặc cấu hình chính sách riêng.
- **Lời gọi `super`:** xác định lời gọi đang tái sử dụng thuật toán chung hay thao tác thiết bị. Phần thuật toán có thể ở abstraction base class; thao tác backend phải delegate qua implementor.
- **Constructor:** lời gọi `super(deviceConfiguration)` của lớp remote cũ thường được thay bằng constructor nhận `Device`. Khởi tạo thiết bị nên diễn ra ở composition root hoặc factory phù hợp.
- **Phương thức tiện ích:** không đưa mọi phương thức của lớp cha vào interface. Chỉ đưa thao tác mà abstraction thực sự cần và có thể được mọi implementation hỗ trợ.

Nếu một concrete device cũ không thể triển khai interface theo cách trực tiếp vì API của nó khác biệt, tạo một adapter nhỏ triển khai `Device` và gọi API cũ bên trong. Adapter khi đó là concrete implementor của Bridge; abstraction vẫn phụ thuộc vào hợp đồng chung.

## Bảo toàn hành vi khi chuyển sang delegation

Refactor cấu trúc không được vô tình thay đổi kết quả nghiệp vụ. So sánh các điểm sau:

| Hành vi | Cần giữ nguyên |
| --- | --- |
| `togglePower()` | Nếu thiết bị đang bật thì tắt; nếu đang tắt thì bật. |
| `volumeUp()` | Tăng đúng bước remote quy định và tôn trọng giới hạn thiết bị. |
| `mute()` | Lưu âm lượng trước đó và không ghi đè giá trị đã lưu khi gọi lặp. |
| `unmute()` | Khôi phục âm lượng trước đó theo quy tắc đã định. |
| Lỗi thiết bị | Được truyền hoặc ánh xạ theo hợp đồng; không bị bỏ qua. |
| Trạng thái ban đầu | Giá trị mặc định và trạng thái nguồn giữ đúng hành vi đã công bố. |

Đặc biệt, đừng chuyển logic clamp volume từ concrete device sang remote. Nếu remote tự giới hạn âm lượng tối đa là 100, nó sẽ sai khi điều khiển Radio chỉ hỗ trợ tối đa 30. Backend chịu trách nhiệm bảo vệ bất biến phần cứng.

## Kiểm thử sau refactor

Các kiểm thử cần chứng minh rằng delegation gọi đúng thao tác và remote không phụ thuộc lớp cụ thể:

1. Dùng fake `Device` để xác nhận `togglePower()` gọi `isPoweredOn()` trước, sau đó gọi đúng `powerOn()` hoặc `powerOff()`.
2. Xác nhận `volumeUp()` đọc mức hiện tại rồi gửi giá trị tăng 10 đến `setVolume()`.
3. Xác nhận `mute()` đọc volume trước khi đặt 0 và chỉ lưu trạng thái sau khi lệnh thành công.
4. Xác nhận `unmute()` khôi phục giá trị đã lưu và các lời gọi lặp có hành vi ổn định.
5. Chạy cùng bộ kiểm thử remote với `Television` và `Radio`.
6. Xác nhận giới hạn âm lượng được áp dụng trong concrete implementor tương ứng.
7. Thêm một fake device mới và xác nhận remote có thể sử dụng nó mà không cần sửa hoặc tạo lớp remote riêng.
8. Xác nhận không còn lời gọi backend trực tiếp hoặc ép kiểu `Television`/`Radio` trong abstraction.

Ví dụ, một spy `Device` có thể ghi lại chuỗi `isPoweredOn`, `powerOn`. Với thiết bị đang tắt, gọi `togglePower()` phải tạo đúng chuỗi đó. Với thiết bị đang bật, chuỗi mong đợi là `isPoweredOn`, `powerOff`. Cách kiểm tra này xác nhận thứ tự cộng tác chứ không chỉ xác nhận trạng thái cuối.

## Những lỗi refactor thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ thêm field `Device` nhưng vẫn kế thừa `Television` | Hai mô hình kết nối cùng tồn tại và gây nhầm lẫn nguồn trạng thái | Loại bỏ quan hệ kế thừa backend sau khi chuyển hết lời gọi. |
| Đưa chính sách `togglePower()` xuống từng thiết bị | Logic cấp cao bị lặp ở các concrete implementor | Giữ quyết định bật/tắt ở abstraction. |
| Đưa giới hạn phần cứng vào remote | Remote phụ thuộc loại thiết bị | Để concrete implementor áp dụng giới hạn. |
| Chuyển toàn bộ API lớp cha vào interface | Hợp đồng quá rộng, thiết bị không hỗ trợ phải tạo phương thức giả | Chỉ trích xuất primitive cần thiết; tách capability nếu cần. |
| Bỏ qua field hoặc override kế thừa | Mất trạng thái hoặc thay đổi hành vi sau refactor | Kiểm kê field, override và `super` trước khi di chuyển. |
| Tạo `RemoteForTV`, `RemoteForRadio` sau khi đã có interface | Vẫn ghép hai chiều theo tổ hợp | Truyền concrete implementor vào constructor của remote chung. |
| Để remote tự tạo `new Television()` | Abstraction vẫn tự chọn backend và khó thay thế | Tạo thiết bị ở composition root hoặc factory rồi inject. |

## Checklist hoàn tất

- [ ] Đã liệt kê mọi lời gọi, field, override và `super` phụ thuộc vào lớp thiết bị.
- [ ] Interface `Device` chỉ chứa các thao tác nền tảng cần thiết.
- [ ] Concrete device triển khai interface và giữ trạng thái phần cứng.
- [ ] Remote giữ bridge reference có kiểu interface qua composition.
- [ ] Các lời gọi kế thừa đã được thay bằng delegation qua `device`.
- [ ] Chính sách cấp cao vẫn nằm ở abstraction hoặc refined abstraction.
- [ ] Không còn ép kiểu hoặc nhánh điều kiện theo concrete device trong remote.
- [ ] Kiểm thử hồi quy xác nhận hành vi trước và sau refactor tương đương.
- [ ] Một remote có thể được kết hợp với nhiều concrete implementor tương thích.

Thay lời gọi kế thừa bằng delegation là bước chuyển trọng tâm của refactor sang Bridge. Remote tiếp tục cung cấp API điều khiển mà client cần, còn tham chiếu implementation đảm nhiệm việc chuyển thao tác xuống thiết bị. Khi trạng thái và chi tiết backend được đặt đúng chỗ, ta có thể mở rộng remote và thiết bị độc lập mà không tạo thêm lớp cho từng tổ hợp.
