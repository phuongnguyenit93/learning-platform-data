# Đọc sơ đồ lớp UML và ánh xạ từng vai trò sang mã Java

Để chuyển một sơ đồ Bridge sang Java, hãy tìm hai hệ phân cấp và mối liên kết giữa chúng. Một hệ phân cấp mô tả abstraction mà phía gọi sử dụng; hệ còn lại mô tả implementor cung cấp các thao tác nền tảng. Trong mã Java, mối liên kết thường trở thành một thuộc tính có kiểu là interface hoặc lớp trừu tượng, được truyền vào qua constructor. Abstraction gọi các thao tác của implementor thay vì tự phụ thuộc vào một lớp triển khai cụ thể.

Bài này dùng ví dụ điều khiển thiết bị. Phía abstraction có điều khiển cơ bản và điều khiển nâng cao; phía implementor có TV và radio. Ta sẽ đọc quan hệ UML, ánh xạ từng vai trò sang Java, rồi ghép các biến thể để kiểm tra rằng hai chiều thực sự độc lập.

## 1. Nhận diện các vai trò trên sơ đồ Bridge

Sơ đồ lớp dưới đây thể hiện bốn vai trò kinh điển:

```mermaid
classDiagram
    class RemoteControl {
        <<Abstraction>>
        #Device device
        +togglePower()
        +volumeUp()
        +volumeDown()
        +showStatus()
    }
    class BasicRemote {
        <<Refined Abstraction>>
    }
    class AdvancedRemote {
        <<Refined Abstraction>>
        +mute()
    }
    class Device {
        <<Implementor>>
        +enable()
        +disable()
        +isEnabled() boolean
        +getVolume() int
        +setVolume(level) void
        +getName() String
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
    RemoteControl --> Device : delegates to
```

Đọc sơ đồ từ hai phía:

- `RemoteControl` là **Abstraction**. Nó giữ tham chiếu đến `Device` và cung cấp các thao tác ở mức điều khiển mà client cần.
- `BasicRemote` và `AdvancedRemote` là **Refined Abstraction**. Chúng kế thừa giao diện điều khiển chung; lớp nâng cao có thể bổ sung thao tác như tắt tiếng.
- `Device` là **Implementor**. Đây là hợp đồng cho những thao tác thiết bị mà abstraction cần gọi.
- `Television` và `Radio` là **Concrete Implementor**. Mỗi lớp thực hiện hợp đồng theo cách phù hợp với thiết bị của mình.

Điểm quan trọng là `RemoteControl` không kế thừa `Television` hay `Radio`. Nó liên kết với `Device` qua một thuộc tính. Nhờ vậy, mỗi loại điều khiển có thể làm việc với từng loại thiết bị tương thích.

## 2. Đọc các đường nối UML và chuyển thành Java

Các ký hiệu quan hệ trên sơ đồ cho biết cách các lớp liên hệ với nhau. Khi đọc, hãy chú ý đầu tam giác và kiểu đường nối:

| Ký hiệu quan hệ UML | Ý nghĩa | Cách thể hiện trong Java |
|---|---|---|
| Đường liền, tam giác rỗng hướng về lớp cha | Generalization (kế thừa) | `extends` |
| Đường đứt, tam giác rỗng hướng về interface | Realization (hiện thực hợp đồng) | `implements` |
| Đường liên kết có hướng giữa hai lớp | Association (một lớp biết hoặc giữ tham chiếu tới lớp kia) | Thuộc tính có kiểu của lớp/interface được liên kết |
| Hình thoi rỗng ở đầu quan hệ | Aggregation (quan hệ toàn thể - bộ phận lỏng) | Thường vẫn là thuộc tính; ý nghĩa vòng đời do thiết kế quy định |
| Hình thoi đặc ở đầu quan hệ | Composition (sở hữu bộ phận với vòng đời gắn với toàn thể) | Thuộc tính được tạo và quản lý theo vòng đời của đối tượng sở hữu |

Trong sơ đồ ví dụ, `BasicRemote` và `AdvancedRemote` nối với `RemoteControl` bằng generalization, nên Java dùng `extends`. `Television` và `Radio` hiện thực `Device`, nên Java dùng `implements`. Mũi tên từ `RemoteControl` đến `Device` là association: lớp điều khiển giữ một tham chiếu `Device` và ủy quyền các thao tác thiết bị cho tham chiếu đó.

Đừng tự động đổi association thành hình thoi đặc chỉ vì mã có một thuộc tính. Hình thoi đặc nói về quyền sở hữu và vòng đời của bộ phận. Trong ví dụ này, thiết bị được tạo bên ngoài rồi truyền vào điều khiển; thiết bị có thể tồn tại độc lập, nên association là cách mô tả phù hợp. Bridge cần liên kết và ủy quyền giữa hai phía; nó không bắt buộc phải sở hữu vòng đời implementor theo nghĩa composition của UML.

## 3. Ánh xạ bốn vai trò sang cấu trúc mã

| Vai trò Bridge | Cấu trúc Java thường dùng | Trách nhiệm |
|---|---|---|
| Abstraction | `abstract class` hoặc class có thuộc tính kiểu implementor | Giữ hợp đồng mức cao và tham chiếu tới implementor |
| Refined Abstraction | Lớp `extends` abstraction | Bổ sung hoặc tinh chỉnh hành vi mức cao |
| Implementor | `interface` hoặc `abstract class` | Khai báo những thao tác nền tảng mà abstraction cần |
| Concrete Implementor | Lớp `implements` hoặc `extends` implementor | Thực hiện các thao tác nền tảng cho từng biến thể |

Tên và số lượng lớp có thể khác tùy bài toán. Không bắt buộc phải có hai interface hoặc hai lớp trừu tượng. Điều cốt yếu là abstraction giữ một tham chiếu đến hợp đồng implementor, và hai phía có thể được mở rộng riêng.

Khi đọc sơ đồ, có thể lần theo chuỗi câu hỏi sau:

1. Lớp nào là giao diện mức cao mà client gọi? Đó thường là abstraction.
2. Lớp nào kế thừa giao diện mức cao để thêm biến thể nghiệp vụ? Đó là refined abstraction.
3. Abstraction giữ tham chiếu tới kiểu tổng quát nào? Kiểu đó là implementor.
4. Những lớp nào hiện thực kiểu tổng quát đó? Chúng là concrete implementor.
5. Các phương thức nào của abstraction gọi sang implementor? Những lời gọi đó chính là điểm ủy quyền của Bridge.

## 4. Ví dụ Java hoàn chỉnh

Mã sau đặt các kiểu lồng trong một lớp để có thể lưu thành một tệp `BridgeUmlToJavaDemo.java` và biên dịch độc lập. Trong dự án thực tế, mỗi kiểu có thể được đặt ở tệp riêng theo quy ước của dự án.

```java
import java.util.Objects;

public class BridgeUmlToJavaDemo {

    // Implementor: hợp đồng thao tác thiết bị.
    interface Device {
        void enable();
        void disable();
        boolean isEnabled();
        int getVolume();
        void setVolume(int level);
        String getName();
    }

    // Concrete Implementor thứ nhất.
    static final class Television implements Device {
        private boolean enabled;
        private int volume = 20;

        @Override
        public void enable() {
            enabled = true;
        }

        @Override
        public void disable() {
            enabled = false;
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
        public void setVolume(int level) {
            volume = Math.max(0, Math.min(100, level));
        }

        @Override
        public String getName() {
            return "TV";
        }
    }

    // Concrete Implementor thứ hai.
    static final class Radio implements Device {
        private boolean enabled;
        private int volume = 10;

        @Override
        public void enable() {
            enabled = true;
        }

        @Override
        public void disable() {
            enabled = false;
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
        public void setVolume(int level) {
            volume = Math.max(0, Math.min(100, level));
        }

        @Override
        public String getName() {
            return "Radio";
        }
    }

    // Abstraction: giữ implementor và cung cấp thao tác điều khiển mức cao.
    static abstract class RemoteControl {
        protected final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device must not be null");
        }

        public void togglePower() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }

        public void volumeUp() {
            device.setVolume(device.getVolume() + 10);
        }

        public void volumeDown() {
            device.setVolume(device.getVolume() - 10);
        }

        public void showStatus() {
            System.out.println(device.getName()
                    + " | bật: " + device.isEnabled()
                    + " | âm lượng: " + device.getVolume());
        }
    }

    // Refined Abstraction: dùng nguyên hành vi cơ bản.
    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    // Refined Abstraction: bổ sung thao tác mức cao.
    static final class AdvancedRemote extends RemoteControl {
        AdvancedRemote(Device device) {
            super(device);
        }

        public void mute() {
            device.setVolume(0);
        }
    }

    public static void main(String[] args) {
        Device tv = new Television();
        RemoteControl basicForTv = new BasicRemote(tv);
        basicForTv.togglePower();
        basicForTv.volumeUp();
        basicForTv.showStatus();

        Device radio = new Radio();
        AdvancedRemote advancedForRadio = new AdvancedRemote(radio);
        advancedForRadio.togglePower();
        advancedForRadio.volumeUp();
        advancedForRadio.mute();
        advancedForRadio.showStatus();
    }
}
```

Đọc lại mã theo sơ đồ:

- `Device` là implementor vì nó định nghĩa các thao tác mà điều khiển cần dùng.
- `Television` và `Radio` là concrete implementor vì mỗi lớp cung cấp cách lưu trạng thái và thay đổi âm lượng riêng.
- `RemoteControl` là abstraction vì nó giữ `Device` và xây dựng thao tác điều khiển dựa trên hợp đồng đó.
- `BasicRemote` và `AdvancedRemote` là refined abstraction vì chúng mở rộng phía điều khiển. `AdvancedRemote` thêm `mute()` mà không cần biết thiết bị cụ thể.
- `RemoteControl(Device device)` là điểm nối hai hệ phân cấp. Việc truyền `Device` vào constructor cho phép chọn implementation khi khởi tạo.

`RemoteControl` không gọi `new Television()` hoặc `new Radio()`. Nó chỉ biết `Device`. Đây là chi tiết quan trọng: nếu abstraction tự tạo hoặc ép kiểu về lớp cụ thể, hai phía sẽ bị ghép chặt và lợi ích của Bridge giảm đi.

## 5. Kiểm tra tính độc lập bằng cách ghép các biến thể

Với hai refined abstraction và hai concrete implementor, ta có thể ghép bốn tổ hợp:

| Abstraction | Implementor | Kết quả thiết kế |
|---|---|---|
| `BasicRemote` | `Television` | Điều khiển TV với thao tác cơ bản |
| `BasicRemote` | `Radio` | Điều khiển radio với thao tác cơ bản |
| `AdvancedRemote` | `Television` | Điều khiển TV với thao tác nâng cao |
| `AdvancedRemote` | `Radio` | Điều khiển radio với thao tác nâng cao |

Ta không cần tạo `BasicTvRemote`, `BasicRadioRemote`, `AdvancedTvRemote` và `AdvancedRadioRemote`. Để thêm một loại thiết bị mới, tạo lớp mới hiện thực `Device`; các lớp điều khiển vẫn làm việc qua interface. Để thêm loại điều khiển mới, kế thừa `RemoteControl`; các thiết bị hiện có không cần thay đổi nếu hợp đồng `Device` đã đáp ứng yêu cầu.

Đây là phép kiểm tra hữu ích khi chuyển từ UML sang mã: thử ghép một abstraction với ít nhất hai implementor, rồi ghép một implementor với ít nhất hai abstraction. Nếu phải tạo lớp riêng cho từng cặp hoặc thêm nhánh `if` kiểm tra loại cụ thể ở abstraction, hãy xem lại ranh giới và hợp đồng implementor.

## 6. Những lỗi thường gặp khi ánh xạ

**Đặt sai chiều kế thừa.** Refined abstraction phải kế thừa abstraction; concrete implementor phải hiện thực implementor. Nếu `Television` kế thừa `RemoteControl`, hai trục đã bị trộn lẫn.

**Cho abstraction phụ thuộc vào lớp cụ thể.** Thuộc tính kiểu `Television` khiến điều khiển không thể dùng `Radio`. Hãy khai báo thuộc tính theo kiểu `Device` và nhận đối tượng qua constructor.

**Đưa logic nghiệp vụ của abstraction xuống implementor.** `AdvancedRemote.mute()` là hành vi điều khiển mức cao; nó nên nằm ở abstraction. Implementor chỉ cần cung cấp thao tác nền tảng như `setVolume(0)`.

**Biến implementor thành bản sao của abstraction.** Hai interface không cần có cùng danh sách phương thức. Implementor mô tả các thao tác thực thi nền tảng; abstraction kết hợp những thao tác đó thành hành vi phù hợp với phía sử dụng.

**Tạo interface quá lớn.** Nếu `Device` chứa các thao tác không liên quan đến điều khiển, mọi thiết bị phải hiện thực những phương thức không cần thiết. Hãy giữ implementor tập trung vào hợp đồng mà abstraction thực sự sử dụng.

**Nhầm quan hệ tham chiếu với quyền sở hữu vòng đời.** Một thuộc tính có kiểu interface thể hiện rằng abstraction biết và gọi implementor. Chỉ dùng composition UML (hình thoi đặc) khi đối tượng sở hữu thực sự quản lý vòng đời của bộ phận; việc truyền đối tượng vào constructor tự nó không chứng minh điều đó.

## 7. Quy trình chuyển một sơ đồ Bridge bất kỳ sang Java

Khi gặp một sơ đồ mới, hãy thực hiện theo trình tự sau:

1. Khoanh hai phía biến thể: phía abstraction và phía implementation.
2. Xác định lớp gốc của mỗi phía. Chuyển lớp abstraction thành `abstract class` hoặc class phù hợp; chuyển implementor thành `interface` hoặc lớp trừu tượng.
3. Ánh xạ các quan hệ kế thừa và hiện thực hợp đồng bằng `extends` và `implements`.
4. Chuyển association từ abstraction tới implementor thành thuộc tính có kiểu tổng quát, thường được gán trong constructor.
5. Chuyển các mũi tên ủy quyền thành lời gọi phương thức trên thuộc tính implementor.
6. Tạo ít nhất hai concrete implementor và hai refined abstraction để kiểm tra rằng mỗi phía có thể mở rộng độc lập.
7. Kiểm tra lại mã để bảo đảm abstraction không ép kiểu, so sánh tên lớp hoặc tạo trực tiếp concrete implementor.

Khi đọc được sơ đồ theo cách này, ta có thể lần từ quan hệ UML tới cấu trúc Java một cách nhất quán: kế thừa cho các biến thể của abstraction, hiện thực interface cho các biến thể implementation, và một tham chiếu cùng lời gọi ủy quyền để nối hai phía. Đó là cấu trúc cốt lõi giúp Bridge tránh tạo lớp con cho từng tổ hợp.
