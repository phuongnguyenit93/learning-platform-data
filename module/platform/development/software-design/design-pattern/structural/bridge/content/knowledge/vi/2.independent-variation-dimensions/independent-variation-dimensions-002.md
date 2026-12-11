# Lập ma trận các tổ hợp abstraction và implementation từ yêu cầu

## Bối cảnh: Hai chiều biến thể trong Bridge

Trong mẫu thiết kế cấu trúc **Bridge**, abstraction (phần trừu tượng) và implementation (phần triển khai) được tổ chức thành hai hệ phân cấp có thể thay đổi độc lập. Abstraction mô tả hành vi mà phía sử dụng cần gọi; implementation cung cấp các thao tác nền tảng để thực hiện hành vi đó. Hai phía kết nối với nhau bằng composition: abstraction giữ một tham chiếu đến một implementation thông qua interface.

Mục tiêu của cách tổ chức này là tránh tạo một lớp con cho từng tổ hợp biến thể. Khi hai chiều phát triển riêng, kế thừa trực tiếp giữa chúng dễ dẫn đến số lớp tăng theo tích của số biến thể. Bridge giữ mỗi chiều trong một hệ phân cấp riêng và để đối tượng kết hợp chúng tại thời điểm khởi tạo hoặc khi cần thay đổi triển khai.

Sau bài học, bạn có thể:

- Đọc yêu cầu và nhận diện hai chiều biến thể có lý do thay đổi độc lập.
- Lập ma trận để liệt kê các tổ hợp abstraction và implementation cần hỗ trợ.
- Ánh xạ ma trận sang `Abstraction`, `RefinedAbstraction`, `Implementor` và `ConcreteImplementor`.
- Dùng composition trong Java để kết nối hoặc thay thế implementation.
- Phân biệt ý định của Bridge với Adapter và Strategy.

## Bắt đầu từ yêu cầu, không bắt đầu từ tên lớp

Giả sử một ứng dụng điều khiển nhiều thiết bị. Người dùng cần hai loại điều khiển:

- Điều khiển cơ bản: bật hoặc tắt thiết bị.
- Điều khiển nâng cao: bật hoặc tắt, tăng âm lượng và chuyển kênh.

Ứng dụng hiện hỗ trợ hai loại thiết bị:

- TV: có trạng thái nguồn, âm lượng và kênh truyền hình.
- Radio: có trạng thái nguồn, âm lượng và kênh phát thanh.

Yêu cầu cho thấy có hai chiều thay đổi:

1. **Loại điều khiển** thay đổi theo tính năng mà người dùng được phép sử dụng. Một phiên bản mới có thể bổ sung điều khiển bằng giọng nói hoặc quyền truy cập dành cho quản trị viên.
2. **Loại thiết bị** thay đổi theo phần cứng hoặc hệ thống được tích hợp. Ứng dụng có thể bổ sung máy chiếu, loa mạng hoặc một thiết bị của nhà sản xuất khác.

Hai chiều này có lý do thay đổi khác nhau. Thêm tính năng điều khiển không nhất thiết đòi hỏi viết lại cách giao tiếp với từng thiết bị. Thêm một thiết bị cũng không nhất thiết đòi hỏi tạo lại mọi loại điều khiển.

Nếu ghép hai chiều bằng kế thừa, ta có thể phải tạo các lớp như `BasicRemoteForTV`, `BasicRemoteForRadio`, `AdvancedRemoteForTV` và `AdvancedRemoteForRadio`. Khi có thêm loại điều khiển hoặc thiết bị, số lớp kết hợp tiếp tục tăng. Với n loại abstraction và m loại implementation, cách tổ chức theo từng tổ hợp có thể cần đến n × m lớp.

## Lập ma trận tổ hợp

Ma trận biến yêu cầu thành một danh sách có thể kiểm tra. Một chiều đặt ở hàng, chiều còn lại đặt ở cột. Mỗi ô mô tả hành vi cần có khi kết hợp hai biến thể.

| Abstraction / Implementation | TV | Radio |
| --- | --- | --- |
| Điều khiển cơ bản | Bật, tắt | Bật, tắt |
| Điều khiển nâng cao | Bật, tắt, tăng âm lượng, chuyển kênh | Bật, tắt, tăng âm lượng, chuyển kênh |

Ma trận này cho biết bốn tổ hợp hiện tại đều hợp lệ. Nó cũng giúp phát hiện câu hỏi thiết kế trước khi viết mã: TV và Radio có thực sự cung cấp cùng nhóm thao tác nền tảng hay không? Nếu một thiết bị không hỗ trợ chuyển kênh, ô tương ứng cần được đánh dấu không hỗ trợ hoặc có điều kiện; không nên giả định rằng mọi tổ hợp đều hợp lệ chỉ vì có thể truyền một object vào constructor.

Khi lập ma trận cho một hệ thống thực tế, hãy ghi rõ trạng thái từng ô, chẳng hạn:

- **Hỗ trợ:** tổ hợp có đầy đủ hành vi được yêu cầu.
- **Không hỗ trợ:** tổ hợp không có ý nghĩa trong nghiệp vụ.
- **Có điều kiện:** tổ hợp chỉ hợp lệ khi cấu hình, quyền hoặc năng lực thiết bị đáp ứng điều kiện cụ thể.

Ma trận không chỉ đếm số lớp. Nó là công cụ xác nhận phạm vi: đội phát triển biết cần hỗ trợ những tổ hợp nào và biết nơi phải kiểm tra ràng buộc.

## Ánh xạ ma trận sang các vai trò Bridge

Với ví dụ điều khiển thiết bị, các thành phần được phân vai như sau:

| Vai trò Bridge | Thành phần trong ví dụ | Trách nhiệm |
| --- | --- | --- |
| `Abstraction` | `RemoteControl` | Cung cấp thao tác điều khiển ở mức khái quát và giữ tham chiếu đến `Device`. |
| `RefinedAbstraction` | `BasicRemote`, `AdvancedRemote` | Mở rộng các thao tác điều khiển theo nhu cầu người dùng. |
| `Implementor` | `Device` | Định nghĩa nhóm thao tác nền tảng mà abstraction cần gọi. |
| `ConcreteImplementor` | `Television`, `Radio` | Thực hiện các thao tác nền tảng theo đặc điểm của từng thiết bị. |

Điểm nối của Bridge là tham chiếu `Device` bên trong `RemoteControl`. `RemoteControl` không cần biết nó đang điều khiển TV hay Radio; nó chỉ gọi các thao tác đã được interface quy định. Ngược lại, `Television` và `Radio` không cần biết có bao nhiêu loại điều khiển đang sử dụng chúng.

Bridge vẫn có thể dùng kế thừa bên trong từng chiều. `BasicRemote` và `AdvancedRemote` có thể kế thừa từ `RemoteControl`; `Television` và `Radio` có thể cùng triển khai `Device`. Điều cần tránh là tạo một lớp riêng cho mỗi cặp, chẳng hạn `AdvancedRemoteForTV`.

## Cài đặt bằng Java

Ví dụ dưới đây thể hiện hai hệ phân cấp được nối bằng composition. Interface `Device` mô tả các thao tác chung mà hai thiết bị trong ma trận đều hỗ trợ.

```java
import java.util.Objects;

public class BridgeExample {
    interface Device {
        void powerOn();
        void powerOff();
        boolean isEnabled();
        int volume();
        void setVolume(int value);
        int channel();
        void setChannel(int value);
    }

    static abstract class RemoteControl {
        private Device device;

        protected RemoteControl(Device device) {
            connect(device);
        }

        public final void connect(Device device) {
            this.device = Objects.requireNonNull(device, "device must not be null");
        }

        protected final Device device() {
            return device;
        }

        public final void togglePower() {
            if (device().isEnabled()) {
                device().powerOff();
            } else {
                device().powerOn();
            }
        }
    }

    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    static final class AdvancedRemote extends RemoteControl {
        AdvancedRemote(Device device) {
            super(device);
        }

        void volumeUp() {
            device().setVolume(device().volume() + 10);
        }

        void channelUp() {
            device().setChannel(device().channel() + 1);
        }
    }

    static final class Television implements Device {
        private boolean enabled;
        private int volume = 20;
        private int channel = 1;

        @Override
        public void powerOn() {
            enabled = true;
        }

        @Override
        public void powerOff() {
            enabled = false;
        }

        @Override
        public boolean isEnabled() {
            return enabled;
        }

        @Override
        public int volume() {
            return volume;
        }

        @Override
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }

        @Override
        public int channel() {
            return channel;
        }

        @Override
        public void setChannel(int value) {
            if (value >= 1) {
                channel = value;
            }
        }
    }

    static final class Radio implements Device {
        private boolean enabled;
        private int volume = 10;
        private int channel = 1;

        @Override
        public void powerOn() {
            enabled = true;
        }

        @Override
        public void powerOff() {
            enabled = false;
        }

        @Override
        public boolean isEnabled() {
            return enabled;
        }

        @Override
        public int volume() {
            return volume;
        }

        @Override
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(30, value));
        }

        @Override
        public int channel() {
            return channel;
        }

        @Override
        public void setChannel(int value) {
            if (value >= 1) {
                channel = value;
            }
        }
    }

    public static void main(String[] args) {
        BasicRemote basicTv = new BasicRemote(new Television());
        BasicRemote basicRadio = new BasicRemote(new Radio());
        basicTv.togglePower();
        basicRadio.togglePower();

        AdvancedRemote advancedTv = new AdvancedRemote(new Television());
        advancedTv.togglePower();
        advancedTv.volumeUp();
        advancedTv.channelUp();

        AdvancedRemote advancedRadio = new AdvancedRemote(new Radio());
        advancedRadio.togglePower();
        advancedRadio.volumeUp();
        advancedRadio.channelUp();

        // Có thể kết nối cùng loại điều khiển với một implementation khác.
        advancedTv.connect(new Radio());
        advancedTv.togglePower();
        advancedTv.volumeUp();
    }
}
```

Hãy chú ý các điểm sau:

1. `RemoteControl` giữ `Device` trong một field. Đây là quan hệ composition tạo nên cầu nối giữa hai chiều.
2. Constructor nhận `Device`, vì vậy client chọn tổ hợp cụ thể khi tạo đối tượng. `connect` minh họa việc thay implementation sau khi đối tượng đã được tạo.
3. `AdvancedRemote` chỉ gọi các thao tác qua interface. Nó không kiểm tra `instanceof Television` hoặc `instanceof Radio` để chọn cách xử lý.
4. Mỗi concrete implementation tự quản lý chi tiết của mình. TV giới hạn âm lượng trong khoảng 0–100, còn Radio giới hạn trong khoảng 0–30.
5. Khi `advancedTv` được kết nối với một `Radio`, hành vi điều khiển nâng cao vẫn giữ nguyên. Đối tượng được kết nối mới cung cấp cách thực hiện cụ thể.

Đoạn mã tập trung vào cấu trúc Bridge. Trong ứng dụng thật, tên thao tác có thể cần trừu tượng hóa theo miền nghiệp vụ; việc kết nối lại thiết bị cũng có thể cần xử lý trạng thái, quyền truy cập hoặc lỗi kết nối.

## Kiểm tra ma trận khi thêm biến thể

Giả sử ứng dụng cần thêm `VoiceRemote` và `Projector`.

- Khi thêm `VoiceRemote`, tạo một lớp mới kế thừa `RemoteControl` và dùng lại `Device` nếu các thao tác cần thiết đã có trong hợp đồng. Không cần tạo `VoiceRemoteForTV` và `VoiceRemoteForRadio`.
- Khi thêm `Projector`, tạo một concrete implementation của interface phù hợp. Các loại điều khiển hiện có có thể kết nối với nó nếu projector hỗ trợ các thao tác mà chúng gọi.
- Quay lại ma trận để đánh dấu các ô mới. Nếu projector không có khái niệm kênh, tổ hợp với `AdvancedRemote` có thể không hợp lệ hoặc cần một abstraction có tập tính năng khác.

Interface `Device` trong ví dụ có cả âm lượng và kênh vì hai thiết bị hiện tại đều hỗ trợ chúng. Nếu các implementation tương lai có năng lực khác nhau, đừng ép mọi lớp cung cấp phương thức rỗng hoặc ném `UnsupportedOperationException` cho thao tác không tồn tại. Hãy xem xét tách hợp đồng theo năng lực, ví dụ `PowerDevice`, `VolumeDevice` và `ChannelDevice`, rồi để abstraction phụ thuộc vào những năng lực mà nó thực sự cần. Ma trận sẽ giúp xác định loại abstraction nào có thể kết hợp với loại implementation nào.

Một quy trình thực tế để lập và dùng ma trận:

1. **Ghi các yêu cầu có thể thay đổi.** Tìm các phần có biến thể độc lập, ví dụ loại giao diện điều khiển và loại thiết bị.
2. **Đặt tên cho hai chiều.** Mỗi chiều nên có một lý do thay đổi rõ ràng. Nếu hai nhóm luôn thay đổi cùng nhau, có thể chúng chưa phải hai chiều độc lập.
3. **Liệt kê biến thể hiện tại.** Đặt biến thể abstraction ở hàng và implementation ở cột, hoặc ngược lại.
4. **Đánh dấu từng ô.** Ghi hành vi, điều kiện hoặc trạng thái không hỗ trợ cho mỗi tổ hợp.
5. **Tìm hợp đồng implementation nhỏ nhất.** Chỉ đưa vào interface những thao tác ổn định mà abstraction cần sử dụng.
6. **Tách hai hệ phân cấp.** Xây dựng abstraction và concrete implementation riêng, nối chúng bằng composition.
7. **Kiểm tra các ô hợp lệ.** Thử từng tổ hợp được hỗ trợ và xác nhận các ô không hợp lệ được chặn ở nơi thích hợp.

Nếu có n biến thể abstraction và m biến thể implementation, Bridge thường cần khoảng n + m lớp biến thể trong hai hệ phân cấp, cùng các interface và lớp cơ sở cần thiết. Ma trận vẫn có thể có n × m ô để mô tả các tổ hợp, nhưng không cần một lớp Java riêng cho mỗi ô. Số lượng tổ hợp hợp lệ và quy tắc kết nối vẫn phải được quản lý rõ ràng.

## Phân biệt Bridge với Adapter và Strategy

Ba mẫu này đều có thể xuất hiện cùng composition hoặc interface, nhưng giải quyết các vấn đề khác nhau.

| Mẫu | Câu hỏi thiết kế chính | Ý định | Ví dụ |
| --- | --- | --- | --- |
| **Bridge** | Hai chiều biến thể nào cần phát triển độc lập? | Tách abstraction khỏi implementation để mỗi phía có thể mở rộng riêng. | Nhiều loại điều khiển dùng được với nhiều loại thiết bị. |
| **Adapter** | Làm sao dùng một lớp có interface không tương thích với interface mà client cần? | Chuyển đổi interface của đối tượng có sẵn sang interface đích. | Bọc thư viện thiết bị cũ để nó đáp ứng interface `Device` của ứng dụng. |
| **Strategy** | Có những thuật toán nào có thể thay thế cho nhau? | Đóng gói từng thuật toán và cho context chọn một chiến lược. | Chọn thuật toán nén hoặc cách tính phí tại thời điểm chạy. |

Adapter thường được thêm vào khi đã có một thành phần với interface không phù hợp. Bridge thường được thiết kế khi nhận ra hai chiều biến thể cần được tách ngay trong cấu trúc hệ thống. Strategy tập trung vào một họ thuật toán có thể hoán đổi; nó không nhất thiết tạo ra hai hệ phân cấp độc lập như Bridge.

Các mẫu có thể kết hợp. Chẳng hạn, một `Radio` cũ có interface không tương thích có thể được bọc bằng Adapter để trở thành `Device`; sau đó `RemoteControl` dùng abstraction đó theo cấu trúc Bridge. Một implementation của Bridge cũng có thể dùng Strategy bên trong để chọn thuật toán cụ thể.

## Tiêu chí quyết định và tự kiểm tra

Bridge phù hợp khi các dấu hiệu sau cùng xuất hiện:

- Yêu cầu có ít nhất hai chiều biến thể và mỗi chiều có thể được mở rộng vì lý do riêng.
- Client cần làm việc với abstraction ổn định trong khi chi tiết triển khai có thể thay đổi.
- Ghép biến thể bằng kế thừa đang tạo nhiều lớp chỉ khác nhau ở một tổ hợp.
- Có thể xác định một interface implementation đủ ổn định để abstraction gọi qua đó.

Nếu chỉ có một chiều thay đổi, một Strategy hoặc một cấu trúc đơn giản hơn có thể đã đủ. Nếu số tổ hợp ít, cố định và không có nhu cầu mở rộng độc lập, tạo Bridge có thể làm thiết kế phức tạp hơn cần thiết. Nếu vấn đề chính là interface cũ không tương thích, hãy xem xét Adapter.

Trước khi chốt thiết kế, hãy tự trả lời:

1. Trong ma trận, biến thể nào thuộc abstraction và biến thể nào thuộc implementation? Vì sao chúng thay đổi độc lập?
2. Nếu thêm một loại abstraction, cần sửa những thành phần nào? Có phải tạo lớp kết hợp với từng implementation không?
3. Nếu thêm một implementation, hợp đồng hiện tại có đủ không? Có thao tác nào không được mọi implementation hỗ trợ?
4. Những ô nào trong ma trận không hợp lệ, và hệ thống kiểm soát các tổ hợp đó ở đâu?
5. Vấn đề đang giải quyết là tách hai chiều biến thể, chuyển đổi interface không tương thích, hay thay thế một thuật toán?

Một ma trận tốt giúp quyết định có căn cứ trước khi viết lớp. Khi các ô đã rõ, Bridge biến ma trận đó thành hai hệ phân cấp nối bằng composition, để abstraction và implementation có thể phát triển độc lập mà vẫn giữ được các tổ hợp hợp lệ của hệ thống.
