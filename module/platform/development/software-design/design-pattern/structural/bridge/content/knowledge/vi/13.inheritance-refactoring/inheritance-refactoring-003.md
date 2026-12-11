# Phân loại phương thức theo trách nhiệm cấp cao và trách nhiệm backend

## Vì sao cần phân loại phương thức trước khi refactor

Khi một hệ thống điều khiển thiết bị phát triển, một lớp remote có thể vừa chứa lệnh người dùng như bật nguồn, mute, tăng âm lượng, vừa chứa chi tiết giao tiếp với TV hoặc Radio. Nếu mỗi loại thiết bị có một lớp remote riêng, các phương thức điều khiển dễ bị sao chép và phụ thuộc trực tiếp vào phần cứng.

Trong mẫu **Bridge**, ta tách hai chiều biến thể:

- **Abstraction** biểu diễn các hành vi cấp cao mà người dùng hoặc client cần gọi, chẳng hạn bật/tắt, mute hoặc chuyển kênh.
- **Implementor** định nghĩa các thao tác nền tảng mà abstraction cần để thực hiện hành vi đó.
- **ConcreteImplementor** hiện thực các thao tác nền tảng theo thiết bị, SDK hoặc giao thức cụ thể.

Trước khi tách lớp, cần phân loại từng phương thức theo trách nhiệm. Một phương thức thuộc abstraction nếu nó diễn đạt chính sách hoặc hành vi có ý nghĩa ở mức điều khiển. Một phương thức thuộc implementor nếu nó là thao tác nền tảng phụ thuộc vào khả năng hoặc công nghệ của thiết bị. Việc phân loại dựa trên ý nghĩa và lý do thay đổi của phương thức, không chỉ dựa vào tên gọi hoặc số dòng mã.

Sau bài học, bạn có thể:

- Kiểm kê và phân loại phương thức trong một lớp điều khiển đang kết hợp hành vi người dùng với backend.
- Nhận diện phương thức cấp cao, thao tác nền tảng và chi tiết riêng của concrete backend.
- Trích xuất interface `Device` và chuyển các lời gọi phần cứng sang implementor.
- Giữ chính sách điều khiển trong abstraction và nối hai phía bằng composition.
- Kiểm tra kết quả refactor bằng cách kết hợp cùng remote với nhiều thiết bị.

## Phân biệt trách nhiệm cấp cao và trách nhiệm backend

Hãy dùng câu hỏi: **Phương thức này mô tả điều client muốn đạt được, hay mô tả cách một thiết bị cụ thể thực hiện thao tác?**

Ví dụ trong hệ thống remote:

| Phương thức hoặc trách nhiệm | Phân loại | Lý do |
| --- | --- | --- |
| `togglePower()` | Abstraction | Phối hợp trạng thái hiện tại với lệnh bật hoặc tắt. |
| `mute()` và `unmute()` | RefinedAbstraction | Lưu mức âm lượng cũ, đặt về 0 và khôi phục. |
| `volumeUp()` | Abstraction | Diễn đạt ý định tăng âm lượng theo bước mà remote quy định. |
| `nextChannel()` | Abstraction | Diễn đạt ý định chuyển sang kênh kế tiếp. |
| `activate()` và `deactivate()` | Implementor | Các thao tác nguồn nền tảng mà thiết bị cung cấp. |
| `isActive()` | Implementor | Đọc trạng thái nguồn từ thiết bị. |
| `readVolume()` và `writeVolume()` | Implementor | Đọc hoặc ghi mức âm lượng theo khả năng thiết bị. |
| `readChannel()` và `writeChannel()` | Implementor | Đọc hoặc đặt kênh theo cách thiết bị hỗ trợ. |
| Giới hạn âm lượng tối đa, gọi SDK của nhà sản xuất, gửi lệnh qua socket | ConcreteImplementor | Chi tiết riêng của phần cứng hoặc giao thức. |

Một số phương thức chỉ chuyển tiếp một lời gọi vẫn có thể nằm ở abstraction. Ví dụ `turnOn()` là lệnh công khai của remote, dù thân phương thức chỉ gọi `device.activate()`. Client sử dụng ngôn ngữ của abstraction; implementor cung cấp thao tác nền tảng. Hai phương thức có thể cùng có ý nghĩa “bật” nhưng phục vụ hai hợp đồng khác nhau.

Đừng chuyển toàn bộ phương thức có chứa lời gọi backend sang implementor. `togglePower()` gọi `isActive()` và sau đó chọn `activate()` hoặc `deactivate()`, nhưng quyết định bật hay tắt là chính sách điều khiển cấp cao. Phần đọc trạng thái và gửi lệnh mới là trách nhiệm backend.

## Nhận diện dấu hiệu trộn trách nhiệm trong kế thừa

Một thiết kế cũ có thể ghép loại remote với loại thiết bị bằng kế thừa:

```java
// Phác thảo cấu trúc cũ: mỗi lớp remote gắn chặt với một thiết bị.
class TelevisionRemote extends Television {
    void togglePower() {
        if (isActive()) deactivate();
        else activate();
    }

    void volumeUp() {
        writeVolume(readVolume() + 10);
    }
}

class RadioRemote extends Radio {
    void togglePower() {
        if (isActive()) deactivate();
        else activate();
    }

    void volumeUp() {
        writeVolume(readVolume() + 10);
    }
}
```

Hai lớp vừa là remote vừa là thiết bị. Logic `togglePower()` và `volumeUp()` bị lặp; khi thêm `ProjectorRemote`, phải lặp lại các hành vi tương tự. Nếu một loại remote có thể điều khiển nhiều thiết bị, kế thừa còn khiến ta phải tạo lớp cho từng tổ hợp.

Các dấu hiệu cần refactor:

- Lớp remote kế thừa trực tiếp một lớp thiết bị cụ thể.
- Phương thức cấp cao gọi field hoặc API đặc thù của nhà sản xuất.
- Cùng một chuỗi điều kiện hoặc phép tính xuất hiện trong nhiều lớp remote.
- Thêm một thiết bị mới buộc phải sửa các lớp remote hiện tại.
- Tên lớp thể hiện một cặp biến thể như `AdvancedRemoteForTV` hoặc `BasicRemoteForRadio`.

## Quy trình phân loại và tách phương thức

### Bước 1: Liệt kê API mà client đang gọi

Ghi lại những lệnh có ý nghĩa với người dùng hoặc nghiệp vụ: `turnOn`, `turnOff`, `togglePower`, `mute`, `volumeUp`, `nextChannel`. Đây là ứng viên cho abstraction. Chúng có thể chứa chính sách, điều phối hoặc chỉ là lệnh công khai chuyển tiếp xuống implementor.

### Bước 2: Tìm các thao tác nền tảng

Xác định các khả năng tối thiểu mà mọi thiết bị tương thích phải cung cấp. Ví dụ: đọc trạng thái nguồn, bật, tắt, đọc và đặt âm lượng, đọc và đặt kênh. Đưa các thao tác đó vào interface `Device`.

### Bước 3: Tách chi tiết riêng của từng backend

Di chuyển lời gọi SDK, giao thức, giới hạn phần cứng và chuyển đổi kiểu dữ liệu vào `Television`, `Radio` hoặc concrete implementor tương ứng. Nếu TV hỗ trợ âm lượng 0–100 còn Radio hỗ trợ 0–30, mỗi concrete implementor giữ quy tắc đó.

### Bước 4: Giữ chính sách cấp cao trong abstraction

Các phương thức như `togglePower()` hoặc `mute()` tiếp tục thuộc remote. Chúng chỉ sử dụng hợp đồng `Device`, không kiểm tra lớp cụ thể.

### Bước 5: Kết nối bằng composition

Abstraction nhận `Device` qua constructor và giữ tham chiếu có kiểu interface. Client chọn concrete implementor khi khởi tạo remote.

### Bước 6: Kiểm tra hai chiều có thể thay đổi độc lập

Thử thêm một refined abstraction và một concrete implementor. Nếu phải tạo lớp cho từng cặp, hoặc phải thêm điều kiện theo loại thiết bị trong abstraction, ranh giới trách nhiệm chưa được tách tốt.

## Ví dụ Java sau refactor

Ví dụ dưới đây minh họa cấu trúc sau khi phân loại. `RemoteControl` cung cấp các lệnh cấp cao; `Device` định nghĩa thao tác nền tảng; `Television` và `Radio` hiện thực các thao tác theo giới hạn riêng. `AdvancedRemote` mở rộng hành vi điều khiển bằng cách phối hợp các thao tác nền tảng.

```java
import java.util.Objects;

public class BridgeMethodClassificationExample {
    // Implementor: hợp đồng thao tác nền tảng mà remote cần.
    interface Device {
        void activate();
        void deactivate();
        boolean isActive();
        int readVolume();
        void writeVolume(int value);
        int readChannel();
        void writeChannel(int value);
    }

    // Abstraction: các lệnh cấp cao mà client sử dụng.
    static abstract class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        protected final Device device() {
            return device;
        }

        public final void turnOn() {
            device.activate();
        }

        public final void turnOff() {
            device.deactivate();
        }

        public final void togglePower() {
            if (device.isActive()) {
                device.deactivate();
            } else {
                device.activate();
            }
        }
    }

    // RefinedAbstraction: chính sách điều khiển nâng cao.
    static final class AdvancedRemote extends RemoteControl {
        private boolean muted;
        private int previousVolume;

        AdvancedRemote(Device device) {
            super(device);
        }

        public void volumeUp() {
            device().writeVolume(device().readVolume() + 10);
        }

        public void nextChannel() {
            device().writeChannel(device().readChannel() + 1);
        }

        public void mute() {
            if (muted) {
                return;
            }

            int currentVolume = device().readVolume();
            device().writeVolume(0);
            previousVolume = currentVolume;
            muted = true;
        }

        public void unmute() {
            if (!muted) {
                return;
            }

            device().writeVolume(previousVolume);
            muted = false;
        }

        public boolean isMuted() {
            return muted;
        }
    }

    // ConcreteImplementor: chi tiết và giới hạn riêng của TV.
    static final class Television implements Device {
        private boolean active;
        private int volume = 20;
        private int channel = 1;

        @Override
        public void activate() {
            active = true;
        }

        @Override
        public void deactivate() {
            active = false;
        }

        @Override
        public boolean isActive() {
            return active;
        }

        @Override
        public int readVolume() {
            return volume;
        }

        @Override
        public void writeVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }

        @Override
        public int readChannel() {
            return channel;
        }

        @Override
        public void writeChannel(int value) {
            if (value >= 1) {
                channel = value;
            }
        }
    }

    // ConcreteImplementor: cùng hợp đồng nhưng giới hạn âm lượng khác.
    static final class Radio implements Device {
        private boolean active;
        private int volume = 10;
        private int channel = 1;

        @Override
        public void activate() {
            active = true;
        }

        @Override
        public void deactivate() {
            active = false;
        }

        @Override
        public boolean isActive() {
            return active;
        }

        @Override
        public int readVolume() {
            return volume;
        }

        @Override
        public void writeVolume(int value) {
            volume = Math.max(0, Math.min(30, value));
        }

        @Override
        public int readChannel() {
            return channel;
        }

        @Override
        public void writeChannel(int value) {
            if (value >= 1) {
                channel = value;
            }
        }
    }

    public static void main(String[] args) {
        AdvancedRemote tvRemote = new AdvancedRemote(new Television());
        AdvancedRemote radioRemote = new AdvancedRemote(new Radio());

        tvRemote.turnOn();
        tvRemote.volumeUp();
        tvRemote.nextChannel();
        tvRemote.mute();
        tvRemote.unmute();

        radioRemote.togglePower();
        radioRemote.volumeUp();
        radioRemote.nextChannel();
    }
}
```

### Đọc kết quả phân loại

| Phần mã | Trách nhiệm | Vì sao đặt ở đó |
| --- | --- | --- |
| `RemoteControl.turnOn()` | API cấp cao | Client ra lệnh theo ngôn ngữ của remote. |
| `RemoteControl.togglePower()` | Chính sách abstraction | Đọc trạng thái rồi quyết định bật hay tắt. |
| `AdvancedRemote.mute()` | Chính sách refined abstraction | Lưu âm lượng trước đó và phối hợp đọc/ghi volume. |
| `Device.readVolume()` | Hợp đồng backend | Cung cấp thao tác đọc âm lượng chung. |
| `Television.writeVolume()` | Chi tiết concrete backend | Áp dụng giới hạn âm lượng của TV. |
| `Radio.writeVolume()` | Chi tiết concrete backend | Áp dụng giới hạn âm lượng của Radio. |

Hai concrete implementor có thể có mã bên trong khác nhau nhưng phải tuân thủ ngữ nghĩa của `Device`. Remote không cần biết mức tối đa của TV hoặc Radio; nó chỉ gửi yêu cầu tăng âm lượng. Thiết bị chịu trách nhiệm áp dụng giới hạn vật lý của mình.

## Xử lý phương thức có vẻ thuộc cả hai phía

Một số phương thức dễ gây nhầm lẫn. Hãy xem xét lý do thay đổi và mức trừu tượng của hành vi:

- **`volumeUp()`**: nếu quy tắc là tăng một bước 10 đơn vị theo trải nghiệm remote, đây là hành vi cấp cao. Concrete implementor quyết định cách áp dụng giá trị và giới hạn phần cứng. Nếu mỗi thiết bị có bước tăng riêng theo đặc tính vật lý, bước tăng có thể trở thành một capability hoặc tham số trong hợp đồng.
- **`setVolume(value)`**: đây là thao tác backend. Nó nhận một mức cụ thể và chuyển thành hành động phù hợp với thiết bị.
- **`togglePower()`**: đây là chính sách cấp cao vì nó kết hợp trạng thái hiện tại với lựa chọn bật/tắt. `isActive()`, `activate()` và `deactivate()` là các thao tác nền tảng.
- **`mute()`**: nếu mute được định nghĩa là lưu mức hiện tại rồi đặt về 0, đây là chính sách của abstraction. Nếu thiết bị có chế độ mute phần cứng riêng với semantics khác, hợp đồng implementor có thể cung cấp capability tương ứng.
- **`connect()` hoặc `close()`**: thường liên quan đến vòng đời backend. Chúng nên thuộc implementor hoặc thành phần quản lý tài nguyên, trừ khi client đang yêu cầu một hành vi nghiệp vụ có ý nghĩa cao hơn như `startDeviceSession()`.

Không có danh sách tên phương thức cố định áp dụng cho mọi hệ thống. Một phương thức có thể chuyển vị trí khi yêu cầu thay đổi. Hãy ghi lại lý do thay đổi: chính sách điều khiển thay đổi theo sản phẩm hay chi tiết kỹ thuật thay đổi theo thiết bị?

## Kết quả của refactor

Trước refactor, mỗi lớp remote cụ thể vừa mang hành vi điều khiển vừa phụ thuộc một lớp thiết bị. Sau refactor:

- Các lệnh cấp cao nằm trong `RemoteControl` hoặc refined abstraction.
- Interface `Device` là ranh giới ổn định cho thao tác backend.
- `Television` và `Radio` chỉ chịu trách nhiệm hiện thực thao tác nền tảng.
- Composition cho phép chọn thiết bị khi tạo remote.
- Cùng một refined abstraction có thể làm việc với nhiều concrete implementor tương thích.

Nếu có n loại remote và m loại thiết bị, cấu trúc ghép bằng kế thừa có thể dẫn đến n × m lớp kết hợp. Bridge giữ hai hệ phân cấp riêng, thường cần khoảng n + m lớp biến thể cùng các interface và lớp cơ sở. Ma trận các tổ hợp cần kiểm tra vẫn tồn tại; điều giảm đi là số lớp phải viết và bảo trì.

## Kiểm thử sau khi phân loại

Kiểm thử nên chứng minh cả hành vi cấp cao và khả năng thay backend:

1. Gọi `togglePower()` khi thiết bị tắt và xác nhận `activate()` được gọi; gọi lại khi thiết bị bật và xác nhận `deactivate()` được gọi.
2. Gọi `mute()` và xác nhận remote đọc volume trước khi ghi 0.
3. Gọi `mute()` lần thứ hai và xác nhận mức volume gốc không bị ghi đè.
4. Gọi `unmute()` và xác nhận mức âm lượng trước đó được khôi phục.
5. Chạy cùng bộ kiểm thử abstraction với fake `Device`, `Television` và `Radio`.
6. Xác nhận remote không dùng `instanceof` hoặc ép kiểu concrete implementor.
7. Thêm một `Projector` hoặc thiết bị giả lập mới và kiểm tra remote hiện có có thể sử dụng nó chỉ bằng cách triển khai `Device`.

Một fake hoặc spy `Device` có thể ghi lại chuỗi lời gọi. Ví dụ, `togglePower()` khi thiết bị tắt phải gọi `isActive()` trước rồi `activate()`. Kiểm thử như vậy xác nhận phương thức cấp cao phối hợp các thao tác nền tảng đúng thứ tự.

## Lỗi phân loại thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chuyển `togglePower()` xuống từng concrete implementor | Chính sách giống nhau bị lặp ở TV, Radio và thiết bị mới | Giữ quyết định bật/tắt ở abstraction; backend cung cấp primitive. |
| Đưa giới hạn âm lượng của từng thiết bị vào remote | Remote phải biết loại thiết bị và dễ phát sinh điều kiện theo lớp | Để concrete implementor áp dụng giới hạn phần cứng. |
| Chuyển mọi phương thức có gọi backend xuống implementor | Hành vi cấp cao bị phân tán, khó dùng chung | Phân loại theo ý nghĩa và lý do thay đổi, không theo việc có lời gọi hay không. |
| Đưa chi tiết SDK hoặc giao thức vào abstraction | Abstraction bị khóa vào backend | Ẩn chi tiết trong concrete implementor. |
| Tạo interface backend quá rộng với thao tác không phải thiết bị nào cũng hỗ trợ | Có phương thức rỗng hoặc lỗi “không hỗ trợ” | Tách hợp đồng theo capability hoặc xác định tổ hợp hợp lệ. |
| Giữ kế thừa remote từ TV hoặc Radio | Hai chiều biến thể vẫn bị ghép chặt | Thay quan hệ đó bằng composition qua `Device`. |

## Checklist refactor

- [ ] Liệt kê các phương thức công khai mà client sử dụng.
- [ ] Đánh dấu phương thức chính sách hoặc điều phối ở cấp abstraction.
- [ ] Đánh dấu thao tác nền tảng cần có trong `Implementor`.
- [ ] Chuyển chi tiết SDK, giao thức và giới hạn phần cứng vào concrete implementor.
- [ ] Giữ abstraction phụ thuộc vào interface thay vì lớp thiết bị cụ thể.
- [ ] Kết nối implementation qua constructor hoặc composition root.
- [ ] Kiểm thử cùng một abstraction với nhiều concrete implementor.
- [ ] Xác nhận không còn lớp riêng cho từng tổ hợp remote–device.

Phân loại phương thức theo trách nhiệm giúp refactor Bridge có cơ sở. Abstraction giữ các quyết định và hành vi cấp cao; backend giữ thao tác nền tảng cùng chi tiết kỹ thuật. Khi hai nhóm được nối bằng interface và composition, mỗi chiều có thể phát triển riêng mà không làm thay đổi các lớp thuộc chiều còn lại.
