# Thiết kế Device với hợp đồng nguồn điện, âm lượng và trạng thái

Trong ví dụ điều khiển từ xa của mẫu **Bridge**, phía abstraction là các loại điều khiển như **BasicRemote** và **AdvancedRemote**. Phía implementor là các thiết bị mà điều khiển có thể thao tác, chẳng hạn TV và radio. Giao diện **Device** định nghĩa những khả năng chung mà điều khiển cần: bật nguồn, tắt nguồn, đọc trạng thái nguồn, đọc âm lượng và đặt âm lượng.

Một hợp đồng Device tốt phải làm rõ cả chữ ký phương thức lẫn ý nghĩa của chúng. Nếu **powerOn()** trên TV bật thiết bị nhưng trên radio lại chuyển sang chế độ chờ, hoặc **setVolume(80)** có cách hiểu khác nhau giữa các thiết bị, abstraction sẽ không thể ủy quyền một cách đáng tin cậy. Bridge chỉ giúp thay thế implementor khi các lớp triển khai cùng tuân thủ một hợp đồng hành vi rõ ràng.

## 1. Xác định những khả năng thực sự dùng chung

Hãy bắt đầu từ các thao tác mà abstraction cần thực hiện. Với điều khiển từ xa cơ bản, các yêu cầu thường là:

- Bật hoặc tắt thiết bị.
- Biết thiết bị hiện đang bật hay tắt.
- Đọc mức âm lượng hiện tại.
- Thay đổi mức âm lượng.

Đó là phạm vi phù hợp cho hợp đồng **Device** trong bài học này. Những thao tác riêng của từng loại thiết bị, như đổi đầu vào HDMI của TV hoặc chọn băng tần của radio, không nên tự động được đưa vào giao diện chung nếu abstraction không cần chúng.

| Khả năng | Ý nghĩa chung | Ví dụ thao tác trong Device |
|---|---|---|
| Nguồn điện | Chuyển thiết bị sang trạng thái bật hoặc tắt | **powerOn()**, **powerOff()** |
| Trạng thái | Đọc trạng thái nguồn hiện tại | **powerState()** |
| Âm lượng | Đọc mức âm lượng hiện tại | **volume()** |
| Điều chỉnh âm lượng | Đặt mức âm lượng theo thang thống nhất | **setVolume(level)** |

Một hợp đồng chung nên phản ánh khả năng mà các implementor đều có thể cung cấp với cùng ý nghĩa. Nếu một thiết bị không có âm lượng, không nên buộc nó giả vờ hỗ trợ **setVolume()** rồi ném **UnsupportedOperationException**. Có thể tách khả năng âm lượng thành một interface riêng, hoặc chỉ ghép thiết bị có âm lượng vào abstraction điều khiển âm lượng.

## 2. Viết rõ ngữ nghĩa của hợp đồng Device

Một interface Java chỉ mô tả tên phương thức, tham số và kiểu trả về. Hợp đồng còn phải giải thích trạng thái trước và sau mỗi lời gọi. Để ví dụ nhất quán, ta quy ước:

- Thiết bị mới bắt đầu ở trạng thái **OFF**.
- Mức âm lượng ban đầu là **20**, nằm trong khoảng từ **0** đến **100**.
- **powerOn()** chuyển trạng thái sang **ON**; **powerOff()** chuyển trạng thái sang **OFF**.
- Gọi **powerOn()** khi thiết bị đã bật hoặc **powerOff()** khi thiết bị đã tắt không làm phát sinh thay đổi trạng thái. Hai thao tác này có tính idempotent.
- **powerState()** luôn trả về trạng thái nguồn hiện tại.
- **volume()** trả về mức âm lượng đã lưu, kể cả khi thiết bị đang tắt.
- **setVolume(level)** hợp lệ với **0 <= level <= 100**. Giá trị ngoài khoảng bị từ chối bằng **IllegalArgumentException**.
- Thay đổi âm lượng không tự bật hoặc tắt thiết bị. Bật/tắt nguồn cũng không tự đặt lại âm lượng.

Các quy tắc này giúp abstraction sử dụng TV và radio theo cùng một cách. Một concrete implementor có thể gửi lệnh khác nhau tới phần cứng, nhưng kết quả quan sát được qua hợp đồng phải nhất quán.

| Phương thức | Tiền điều kiện | Hậu điều kiện |
|---|---|---|
| **powerOn()** | Không yêu cầu thiết bị đang ở trạng thái cụ thể | Trạng thái nguồn là **ON** |
| **powerOff()** | Không yêu cầu thiết bị đang ở trạng thái cụ thể | Trạng thái nguồn là **OFF** |
| **powerState()** | Không có | Trả về **ON** hoặc **OFF** phản ánh trạng thái hiện tại |
| **volume()** | Không có | Trả về số nguyên trong khoảng **0..100** |
| **setVolume(level)** | **level** thuộc **0..100** | Âm lượng bằng **level**; trạng thái nguồn không đổi |

Nếu **setVolume()** nhận giá trị không hợp lệ, thao tác phải báo lỗi và giữ nguyên trạng thái quan sát được trước đó. Hợp đồng này tránh việc một implementor tự động giới hạn giá trị trong khi implementor khác lại từ chối, khiến cùng một lời gọi có hành vi khác nhau.

## 3. Phân biệt trạng thái nguồn với mức âm lượng

Trạng thái nguồn và âm lượng là hai phần trạng thái độc lập:

- **powerState()** cho biết thiết bị đang hoạt động hay đã tắt.
- **volume()** cho biết mức âm lượng được lưu để sử dụng khi phát âm thanh.

Ví dụ, một TV đang tắt vẫn có thể giữ mức âm lượng **35**. Khi bật lại, thiết bị tiếp tục dùng mức đó. Nếu **powerOff()** đặt âm lượng về **0**, hành vi điều khiển sẽ khác với quy ước của hợp đồng.

Ta dùng enum **PowerState** thay cho boolean để tên trạng thái thể hiện rõ ý nghĩa:

~~~java
enum PowerState {
    ON,
    OFF
}
~~~

Với hệ thống thực tế, có thể cần thêm trạng thái như **STANDBY**, **STARTING**, **SHUTTING_DOWN** hoặc **UNAVAILABLE**. Chỉ thêm các trạng thái đó khi abstraction và client cần phân biệt chúng. Nếu mọi implementor phải hỗ trợ cùng một enum, hãy chắc chắn rằng các trạng thái có ý nghĩa tương đương trên tất cả thiết bị.

## 4. Device là Implementor trong Bridge

**Remote** là abstraction vì nó công khai thao tác điều khiển ở mức mà client cần. **Device** là implementor contract vì nó định nghĩa các thao tác mà điều khiển ủy quyền. **TvDevice** và **RadioDevice** là concrete implementor.

~~~mermaid
classDiagram
    class Remote {
        <<Abstraction>>
        #Device device
        +togglePower()
        +volumeUp()
        +volumeDown()
    }
    class BasicRemote
    class AdvancedRemote {
        +mute()
    }
    class Device {
        <<Implementor>>
        +powerOn()
        +powerOff()
        +powerState() PowerState
        +volume() int
        +setVolume(level)
    }
    class TvDevice
    class RadioDevice

    Remote <|-- BasicRemote
    Remote <|-- AdvancedRemote
    Device <|.. TvDevice
    Device <|.. RadioDevice
    Remote --> Device : composition / delegation
~~~

Có hai chiều mở rộng riêng:

- Phía abstraction: thêm loại điều khiển mới bằng cách mở rộng **Remote**.
- Phía implementor: thêm thiết bị mới bằng cách thực hiện **Device**.

**Remote** chỉ giữ tham chiếu kiểu **Device**. Nó không cần biết đối tượng cụ thể là **TvDevice** hay **RadioDevice**, và không nên tự khởi tạo các lớp đó bên trong constructor.

## 5. Ví dụ Java hoàn chỉnh

Ví dụ dưới đây mô phỏng TV và radio bằng trạng thái trong bộ nhớ. **AbstractDevice** giữ quy tắc chung của hợp đồng. Hai lớp thiết bị cụ thể cung cấp các hook để gửi lệnh riêng của từng thiết bị. Các lớp điều khiển chỉ sử dụng interface **Device**.

~~~java
import java.util.Objects;

public class RemoteDeviceBridgeDemo {
    enum PowerState {
        ON,
        OFF
    }

    // Implementor contract: hành vi chung mà Remote cần.
    interface Device {
        void powerOn();
        void powerOff();
        PowerState powerState();
        int volume();
        void setVolume(int level);
    }

    // Giữ ngữ nghĩa trạng thái và kiểm tra chung cho mọi thiết bị.
    abstract static class AbstractDevice implements Device {
        private PowerState powerState = PowerState.OFF;
        private int volume = 20;

        @Override
        public final void powerOn() {
            if (powerState != PowerState.ON) {
                applyPower(true);
                powerState = PowerState.ON;
            }
        }

        @Override
        public final void powerOff() {
            if (powerState != PowerState.OFF) {
                applyPower(false);
                powerState = PowerState.OFF;
            }
        }

        @Override
        public final PowerState powerState() {
            return powerState;
        }

        @Override
        public final int volume() {
            return volume;
        }

        @Override
        public final void setVolume(int level) {
            if (level < 0 || level > 100) {
                throw new IllegalArgumentException(
                        "volume must be between 0 and 100");
            }

            if (level != volume) {
                applyVolume(level);
                volume = level;
            }
        }

        // Concrete device chuyển các yêu cầu chung thành lệnh riêng.
        protected abstract void applyPower(boolean enabled);

        protected abstract void applyVolume(int level);
    }

    // Concrete Implementor: lệnh dành cho TV.
    static final class TvDevice extends AbstractDevice {
        @Override
        protected void applyPower(boolean enabled) {
            System.out.println("TV power command: "
                    + (enabled ? "ON" : "OFF"));
        }

        @Override
        protected void applyVolume(int level) {
            System.out.println("TV volume command: " + level);
        }
    }

    // Concrete Implementor: lệnh dành cho radio.
    static final class RadioDevice extends AbstractDevice {
        @Override
        protected void applyPower(boolean enabled) {
            System.out.println("Radio power command: "
                    + (enabled ? "ON" : "OFF"));
        }

        @Override
        protected void applyVolume(int level) {
            System.out.println("Radio volume command: " + level);
        }
    }

    // Abstraction: các thao tác điều khiển cấp cao.
    abstract static class Remote {
        protected final Device device;

        protected Remote(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        public final void togglePower() {
            if (device.powerState() == PowerState.ON) {
                device.powerOff();
            } else {
                device.powerOn();
            }
        }

        public final void volumeUp() {
            device.setVolume(Math.min(100, device.volume() + 5));
        }

        public final void volumeDown() {
            device.setVolume(Math.max(0, device.volume() - 5));
        }
    }

    // Refined Abstraction: điều khiển cơ bản.
    static final class BasicRemote extends Remote {
        BasicRemote(Device device) {
            super(device);
        }
    }

    // Refined Abstraction: điều khiển nâng cao.
    static final class AdvancedRemote extends Remote {
        AdvancedRemote(Device device) {
            super(device);
        }

        public void mute() {
            device.setVolume(0);
        }
    }

    public static void main(String[] args) {
        Device tv = new TvDevice();
        Device radio = new RadioDevice();

        Remote tvRemote = new BasicRemote(tv);
        AdvancedRemote radioRemote = new AdvancedRemote(radio);

        tvRemote.togglePower();
        tvRemote.volumeUp();

        radioRemote.togglePower();
        radioRemote.volumeUp();
        radioRemote.mute();

        System.out.println("TV: " + tv.powerState()
                + ", volume=" + tv.volume());
        System.out.println("Radio: " + radio.powerState()
                + ", volume=" + radio.volume());
    }
}
~~~

### Đọc luồng ủy quyền

Khi client gọi **tvRemote.volumeUp()**:

1. **Remote.volumeUp()** đọc mức âm lượng qua **Device.volume()**.
2. **Remote** tính mức mới và giới hạn trong khoảng **0..100**.
3. **Remote** gọi **Device.setVolume(level)**.
4. Đối tượng thực tế là **TvDevice**; lớp này nhận yêu cầu qua **AbstractDevice** rồi gửi lệnh TV tương ứng.

Khi gọi cùng thao tác trên radio, luồng điều khiển ở phía abstraction không đổi. Lệnh cuối cùng được chuyển tới **RadioDevice**. Đây là ý nghĩa của implementor contract: abstraction dựa vào một tập hành vi ổn định, còn mỗi concrete implementor quyết định cách thực hiện.

**AbstractDevice** tập trung các quy tắc chung như giới hạn âm lượng, trạng thái ban đầu và tính idempotent của bật/tắt. Hai lớp cụ thể chỉ xử lý lệnh riêng. Trong hệ thống thật, phần hook có thể gọi SDK, driver hoặc API của thiết bị.

## 6. Kiểm tra hợp đồng trên nhiều concrete implementor

Đừng chỉ kiểm tra rằng TV và radio có đủ phương thức để biên dịch. Cần kiểm tra cùng một hành vi trên từng implementor. Ví dụ, một bộ kiểm tra hợp đồng đơn giản có thể xác minh:

1. Thiết bị mới ở trạng thái **OFF** và âm lượng **20**.
2. Gọi **powerOn()** hai lần vẫn cho trạng thái **ON**.
3. Đặt âm lượng thành **65** cho kết quả đọc lại là **65**.
4. Gọi **powerOff()** không làm thay đổi mức âm lượng đã lưu.
5. Đặt âm lượng ngoài khoảng hợp lệ ném **IllegalArgumentException** và không thay đổi trạng thái trước đó.

~~~java
import java.util.function.Supplier;

final class DeviceContractChecks {
    static void assertDeviceContract(
            Supplier<RemoteDeviceBridgeDemo.Device> factory) {
        RemoteDeviceBridgeDemo.Device device = factory.get();

        if (device.powerState() != RemoteDeviceBridgeDemo.PowerState.OFF
                || device.volume() != 20) {
            throw new AssertionError("Unexpected initial device state");
        }

        device.powerOn();
        device.powerOn();
        if (device.powerState() != RemoteDeviceBridgeDemo.PowerState.ON) {
            throw new AssertionError("powerOn must result in ON");
        }

        device.setVolume(65);
        device.powerOff();
        if (device.powerState() != RemoteDeviceBridgeDemo.PowerState.OFF
                || device.volume() != 65) {
            throw new AssertionError(
                    "Power and volume must remain independent");
        }

        try {
            device.setVolume(101);
            throw new AssertionError(
                    "Out-of-range volume must be rejected");
        } catch (IllegalArgumentException expected) {
            // Hành vi lỗi nằm trong hợp đồng.
        }

        if (device.volume() != 65
                || device.powerState() != RemoteDeviceBridgeDemo.PowerState.OFF) {
            throw new AssertionError("Invalid input changed device state");
        }
    }

    static void runAll() {
        assertDeviceContract(RemoteDeviceBridgeDemo.TvDevice::new);
        assertDeviceContract(RemoteDeviceBridgeDemo.RadioDevice::new);
    }
}
~~~

Đây là ví dụ minh họa cho contract test; trong dự án, đặt helper vào một lớp kiểm thử và gọi bằng framework kiểm thử đang dùng. Nếu thêm **ProjectorDevice**, hãy chạy lại cùng bộ kiểm tra. Nếu projector không có âm lượng, đừng làm cho nó vượt qua kiểm tra bằng cách trả về một giá trị giả; hãy xem lại abstraction hoặc tách capability phù hợp.

## 7. Không đưa thao tác riêng của thiết bị vào hợp đồng chung

TV có thể chọn HDMI, đổi kênh hoặc điều chỉnh độ sáng. Radio có thể chọn tần số, băng AM/FM hoặc điều chỉnh bộ dò sóng. Những thao tác này không nhất thiết thuộc cùng một hợp đồng.

Nếu abstraction điều khiển cần thao tác chọn kênh cho cả TV và radio, hãy định nghĩa ý nghĩa chung đủ rõ, chẳng hạn **selectChannel(int channel)** và bảo đảm cả implementor có cùng cách diễn giải. Nếu chỉ một nhóm thiết bị hỗ trợ, có thể dùng capability riêng:

~~~java
interface ChannelSelectable {
    void selectChannel(int channel);
}
~~~

Một lớp TV hoặc radio có thể thực hiện thêm interface này. Abstraction cần chọn kênh có thể phụ thuộc vào **ChannelSelectable**, trong khi abstraction chỉ điều khiển nguồn và âm lượng tiếp tục phụ thuộc vào **Device**.

Không nên mở rộng **Device** bằng mọi thao tác mà một thiết bị bất kỳ có thể cung cấp. Interface quá rộng sẽ khiến implementor phải cung cấp những thao tác không liên quan hoặc giả vờ hỗ trợ khả năng mà nó không có.

## 8. Xử lý thiết bị có API khác nhau

Trong thực tế, API của TV và radio có thể khác nhau. Một SDK có thể dùng **turnOn()** và **setGain()**, trong khi SDK khác dùng **start()** và **adjustLevel()**. Bridge không yêu cầu các API phần cứng giống nhau. Concrete implementor chuyển các thao tác đó sang hợp đồng chung của **Device**.

Nếu một thư viện cũ có giao diện không tương thích, có thể đặt một adapter bên trong concrete implementor:

- **TvDevice** thực hiện **Device** bằng cách gọi API của TV.
- **LegacyRadioDevice** thực hiện **Device** nhưng chuyển lời gọi sang API cũ của radio.
- Adapter xử lý khác biệt tên gọi, tham số hoặc quy trình của API cũ.

Nhờ vậy, phía **Remote** vẫn sử dụng cùng một hợp đồng. Bridge tổ chức hai chiều biến thể; Adapter chuyển đổi giao diện của một thành phần đã tồn tại. Hai mẫu có thể cùng xuất hiện trong một thiết kế.

## 9. Các lỗi thường gặp khi thiết kế Device

- **Chỉ định nghĩa chữ ký mà không định nghĩa hành vi.** Hai implementor có thể biên dịch nhưng hiểu khác nhau về **powerOff()** hoặc **setVolume()**. Hãy mô tả trạng thái trước/sau và giới hạn giá trị.
- **Để thao tác âm lượng làm thay đổi nguồn điện.** Nếu **setVolume()** trên một thiết bị tự bật nguồn còn thiết bị khác không làm vậy, abstraction sẽ không thể dự đoán kết quả. Giữ hai phần trạng thái độc lập theo hợp đồng.
- **Dùng quy tắc biên khác nhau.** Một implementor giới hạn âm lượng ở **100**, implementor khác cho phép **150**. Hãy thống nhất thang đo hoặc định nghĩa rõ khả năng riêng.
- **Trả về trạng thái giả.** Nếu **powerState()** chỉ phản ánh biến nội bộ nhưng thiết bị có thể bị tắt bằng nút vật lý, trạng thái có thể lỗi thời. Implementor cần đồng bộ hoặc mô tả rõ trạng thái đó là trạng thái lệnh cuối cùng.
- **Ném lỗi cho thao tác chung mà không công bố.** Nếu một thiết bị không thể điều chỉnh âm lượng khi tắt nhưng hợp đồng cho phép điều chỉnh ở mọi trạng thái, implementor đó không tuân thủ hợp đồng.
- **Đưa API phần cứng vào abstraction.** **Remote** không nên gọi **tvSdk.turnOn()** hoặc **radioSdk.start()**. Nó chỉ gọi **Device.powerOn()**.
- **Tạo interface quá lớn.** Chỉ đưa vào hợp đồng các khả năng mà abstraction cần và mọi implementor có thể đáp ứng với cùng ý nghĩa.

## 10. Tự kiểm tra

**Tình huống A:** **TvDevice.setVolume(80)** đặt âm lượng thành **80**, nhưng **RadioDevice.setVolume(80)** chỉ tăng âm lượng thêm **80** đơn vị. Hai lớp có cùng tuân thủ hợp đồng **Device** không?

**Gợi ý:** Không. Cùng một phương thức phải có cùng ý nghĩa. **setVolume(level)** phải đặt mức âm lượng thành giá trị được truyền vào, không phải tăng tương đối.

**Tình huống B:** Một thiết bị chỉ hỗ trợ bật/tắt nguồn, không có âm lượng. Có nên triển khai **volume()** bằng cách luôn trả về **0** không?

**Gợi ý:** Không nếu **Device** cam kết mọi thiết bị đều có âm lượng. Hãy tách hợp đồng nguồn điện khỏi capability âm lượng, hoặc không ghép thiết bị đó với abstraction cần điều khiển âm lượng.

**Tình huống C:** **Remote** nhận **Device** qua constructor. Để thêm projector, có cần sửa **Remote** không?

**Gợi ý:** Không nếu projector thực hiện đúng hợp đồng **Device**. Tạo **ProjectorDevice** và truyền đối tượng đó vào **Remote**. Nếu projector không có một khả năng chung nào đó, hãy xem lại ranh giới hợp đồng thay vì thêm kiểm tra kiểu cụ thể vào **Remote**.

Khi thiết kế **Device** cho Bridge, hãy viết rõ ý nghĩa của nguồn điện, trạng thái và âm lượng trước khi triển khai lớp TV hoặc radio. Sau đó, dùng cùng một bộ kiểm tra hợp đồng cho mọi concrete implementor. Khi abstraction có thể thay thiết bị mà vẫn nhận được hành vi nhất quán, composition giữa **Remote** và **Device** đã tạo được một ranh giới triển khai hữu ích.
