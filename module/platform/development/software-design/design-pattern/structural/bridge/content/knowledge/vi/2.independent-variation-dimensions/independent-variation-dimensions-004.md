# Phân tích cách số lớp tổ hợp tăng theo tích của hai chiều khi dùng kế thừa

Trong mẫu thiết kế **Bridge (Cầu nối)**, ta tách phần trừu tượng và phần triển khai thành hai hệ phân cấp có thể thay đổi độc lập. Mục tiêu là kết nối chúng bằng composition để tránh phải tạo một lớp con cho từng tổ hợp biến thể. Bài học này phân tích vì sao kế thừa có thể làm số lớp tăng theo tích của hai chiều, rồi dùng ví dụ điều khiển thiết bị để thấy Bridge giải quyết vấn đề đó như thế nào.

## 1. Nhận diện hai chiều biến thể

Hãy xét một ứng dụng điều khiển thiết bị. Có hai nhóm yêu cầu thay đổi:

- **Cách điều khiển (abstraction):** điều khiển cơ bản, điều khiển nâng cao, điều khiển bằng giọng nói.
- **Loại thiết bị (implementation):** TV, radio, máy chiếu, loa thông minh.

Hai nhóm này đại diện cho hai chiều biến thể khác nhau. Cách điều khiển quyết định người dùng có thể thực hiện thao tác nào; thiết bị quyết định thao tác đó được thực hiện bằng cách nào. Điều khiển nâng cao vẫn có thể dùng với TV hoặc radio. Một thiết bị cũng có thể được điều khiển bằng nhiều kiểu điều khiển.

Gọi:

- `m` là số biến thể của abstraction;
- `n` là số biến thể của implementation.

Nếu thiết kế bằng kế thừa và cần một lớp riêng cho mỗi cặp, số lớp tổ hợp là:

\[
N = m \times n
\]

Ví dụ có 3 kiểu điều khiển và 4 loại thiết bị thì cần đến 12 lớp:

| Kiểu điều khiển | TV | Radio | Máy chiếu | Loa thông minh |
|---|---|---|---|---|
| Cơ bản | `BasicRemoteTv` | `BasicRemoteRadio` | `BasicRemoteProjector` | `BasicRemoteSpeaker` |
| Nâng cao | `AdvancedRemoteTv` | `AdvancedRemoteRadio` | `AdvancedRemoteProjector` | `AdvancedRemoteSpeaker` |
| Giọng nói | `VoiceRemoteTv` | `VoiceRemoteRadio` | `VoiceRemoteProjector` | `VoiceRemoteSpeaker` |

Mỗi ô trong bảng là một tổ hợp cần biểu diễn. Khi thêm một kiểu điều khiển, ta phải cân nhắc thêm một lớp cho từng thiết bị hiện có. Khi thêm một thiết bị, ta phải cân nhắc thêm một lớp cho từng kiểu điều khiển. Số lớp vì vậy tăng theo tích của số biến thể trên hai chiều.

| Số kiểu điều khiển (`m`) | Số thiết bị (`n`) | Số lớp tổ hợp (`m × n`) |
|---:|---:|---:|
| 2 | 3 | 6 |
| 3 | 4 | 12 |
| 4 | 5 | 20 |
| 5 | 6 | 30 |

Với `k` chiều biến thể độc lập, nếu mỗi tổ hợp đều cần một lớp riêng, số lớp có thể tăng thành tích của số lựa chọn trên từng chiều:

\[
N = \prod_{i=1}^{k} n_i
\]

Đây là sự tăng trưởng theo số tổ hợp mà thiết kế phải biểu diễn, không phải quy luật nói rằng mọi hệ thống kế thừa luôn có chính xác số lớp này. Phép nhân xuất hiện khi một lớp con phải mã hóa đồng thời lựa chọn trên cả hai chiều và mỗi cặp được hiện thực riêng.

## 2. Vì sao kế thừa làm hai chiều bị ràng buộc?

Giả sử ta tạo `AdvancedRemoteTv` bằng cách kế thừa một lớp điều khiển TV, rồi tạo `AdvancedRemoteRadio` cho radio. Mỗi lớp con vừa mang hành vi của kiểu điều khiển, vừa chứa chi tiết riêng của thiết bị. Hai trách nhiệm thay đổi vì những lý do khác nhau lại bị gộp vào cùng một lớp.

Điều này tạo ra một số vấn đề:

1. **Lặp mã:** các lớp `BasicRemoteTv` và `AdvancedRemoteTv` có thể phải lặp lại thao tác bật/tắt TV; các lớp dành cho radio lại lặp logic tương tự theo cách của radio.
2. **Khó mở rộng:** thêm một kiểu điều khiển mới buộc ta tạo các lớp tương ứng cho mọi thiết bị. Thêm thiết bị mới cũng làm phát sinh lớp cho mọi kiểu điều khiển.
3. **Khó thay thế khi chạy:** một đối tượng điều khiển TV thường bị gắn với lớp dành cho TV. Muốn chuyển sang radio có thể phải tạo một đối tượng thuộc lớp khác.
4. **Thay đổi lan rộng:** sửa giao thức của một thiết bị có thể buộc ta cập nhật nhiều lớp tổ hợp, dù phần điều khiển không thay đổi.

Vấn đề cốt lõi không nằm ở việc kế thừa luôn xấu. Kế thừa vẫn hữu ích để biểu diễn các biến thể cùng một chiều, chẳng hạn `BasicRemote` và `AdvancedRemote`. Khó khăn xuất hiện khi ta dùng một hệ phân cấp để mã hóa đồng thời nhiều chiều có thể kết hợp với nhau.

## 3. Bridge tách hai hệ phân cấp và kết nối bằng composition

Bridge chia thiết kế thành hai phía:

- **Abstraction:** định nghĩa giao diện nghiệp vụ mà phía sử dụng làm việc cùng, đồng thời giữ một tham chiếu đến implementation.
- **Implementor:** định nghĩa các thao tác nền tảng mà abstraction cần. Những lớp triển khai cụ thể hiện thực giao diện này cho từng thiết bị.

Các lớp điều khiển nâng cao có thể kế thừa `RemoteControl`; các thiết bị TV và radio có thể triển khai `Device`. `RemoteControl` giữ một `Device` bằng composition và ủy quyền thao tác thiết bị qua giao diện đó.

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +power()
        +volumeUp()
        +volumeDown()
        +connect(Device)
    }
    class BasicRemote
    class AdvancedRemote {
        +mute()
    }
    class Device {
        <<interface>>
        +isEnabled() boolean
        +enable()
        +disable()
        +volume() int
        +setVolume(int)
    }
    class Tv
    class Radio
    RemoteControl <|-- BasicRemote
    RemoteControl <|-- AdvancedRemote
    RemoteControl o--> Device
    Device <|.. Tv
    Device <|.. Radio
```

Sơ đồ cho thấy hai quan hệ độc lập. `BasicRemote` và `AdvancedRemote` mở rộng abstraction. `Tv` và `Radio` triển khai implementor. Một đối tượng điều khiển có thể kết hợp với bất kỳ thiết bị nào đáp ứng hợp đồng `Device`, miễn là hợp đồng đó cung cấp đủ thao tác mà abstraction cần.

### Ví dụ Java

Trước tiên, định nghĩa hợp đồng cho thiết bị:

```java
interface Device {
    boolean isEnabled();
    void enable();
    void disable();
    int volume();
    void setVolume(int value);
}
```

Mỗi thiết bị tự xử lý chi tiết của nó:

```java
final class Tv implements Device {
    private boolean enabled;
    private int volume = 20;

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public void enable() {
        enabled = true;
    }

    @Override
    public void disable() {
        enabled = false;
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int value) {
        volume = Math.max(0, Math.min(100, value));
    }
}

final class Radio implements Device {
    private boolean enabled;
    private int volume = 10;

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public void enable() {
        enabled = true;
    }

    @Override
    public void disable() {
        enabled = false;
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int value) {
        volume = Math.max(0, Math.min(100, value));
    }
}
```

Abstraction sử dụng `Device` thông qua composition:

```java
abstract class RemoteControl {
    private Device device;

    protected RemoteControl(Device device) {
        connect(device);
    }

    public void connect(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public void power() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }

    public void volumeUp() {
        device.setVolume(device.volume() + 10);
    }

    public void volumeDown() {
        device.setVolume(device.volume() - 10);
    }

    protected void setVolume(int value) {
        device.setVolume(value);
    }
}

class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}
```

Sau khi có hai hệ phân cấp, ta có thể tạo các tổ hợp mà không tạo lớp cho từng cặp:

```java
Device tv = new Tv();
AdvancedRemote remote = new AdvancedRemote(tv);
remote.power();
remote.volumeUp();

// Cùng đối tượng điều khiển được kết nối với một implementation khác.
remote.connect(new Radio());
remote.power();
remote.volumeDown();
```

Ở đây, `AdvancedRemote` không cần biết đối tượng hiện tại là `Tv` hay `Radio`. Nó gọi các thao tác trên `Device`; lớp thiết bị cụ thể quyết định cách thực hiện. Ta có thể thêm `Projector implements Device` hoặc `VoiceRemote extends RemoteControl` mà không cần tạo các lớp như `VoiceRemoteProjector` hay `AdvancedRemoteRadio`.

## 4. So sánh số lớp trước và sau Bridge

Với 3 kiểu điều khiển và 4 thiết bị:

- **Kế thừa theo từng cặp:** có thể cần 3 × 4 = 12 lớp tổ hợp.
- **Bridge:** có 3 lớp điều khiển và 4 lớp thiết bị, tức 3 + 4 = 7 lớp biến thể, ngoài các kiểu nền `RemoteControl` và `Device`.

Bridge không xóa 12 khả năng kết hợp. Nó thay đổi cách biểu diễn chúng: mỗi đối tượng điều khiển được ghép với một đối tượng thiết bị khi tạo hoặc khi kết nối lại. Vì thế, số lớp biến thể tăng gần theo tổng số lựa chọn trên hai chiều, trong khi số cấu hình chạy được vẫn có thể là tích `m × n`.

Đây là khác biệt quan trọng giữa **số lớp cần viết** và **số tổ hợp cần kiểm tra**. Nếu mọi kiểu điều khiển đều phải hoạt động với mọi thiết bị, nhóm phát triển vẫn nên kiểm tra ma trận các tổ hợp quan trọng. Bridge giảm sự phụ thuộc giữa các lớp; nó không tự bảo đảm mọi cặp đều hoạt động đúng.

## 5. Cách refactor một thiết kế đang bị nhân lớp

Khi gặp các lớp có tên ghép từ hai loại biến thể, chẳng hạn `AdvancedRemoteTv` hoặc `BasicRemoteRadio`, có thể refactor theo trình tự sau:

1. **Liệt kê các chiều thay đổi.** Xác định phần nào mô tả hành vi cấp cao và phần nào chứa chi tiết nền tảng. Kiểm tra xem mỗi chiều có lý do thay đổi riêng hay không.
2. **Định nghĩa implementor.** Tạo interface nhỏ chứa các thao tác nền tảng mà abstraction thực sự cần. Tránh đưa API đặc thù của một thiết bị vào hợp đồng chung nếu các thiết bị khác không thể thực hiện hợp lý.
3. **Tách phần triển khai cụ thể.** Di chuyển mã thao tác TV, radio hoặc thiết bị khác vào các lớp riêng triển khai interface.
4. **Đưa tham chiếu implementor vào abstraction.** Dùng constructor injection để bắt buộc cung cấp implementation hợp lệ; dùng một phương thức kết nối lại nếu nghiệp vụ cần thay thiết bị khi chạy.
5. **Ủy quyền thay vì kiểm tra kiểu cụ thể.** `RemoteControl` gọi `device.enable()` hoặc `device.setVolume(...)`; tránh các nhánh `if (device instanceof Tv)` trong abstraction vì chúng kéo chi tiết thiết bị trở lại lớp điều khiển.
6. **Tạo các biến thể độc lập.** Thêm kiểu điều khiển bằng cách kế thừa abstraction; thêm thiết bị bằng cách triển khai implementor. Sau đó ghép chúng ở nơi khởi tạo ứng dụng.
7. **Kiểm tra các tổ hợp cần hỗ trợ.** Xác minh mỗi kiểu điều khiển dùng được với từng implementation liên quan, bao gồm giới hạn và hành vi đặc thù của từng thiết bị.

Một dấu hiệu refactor tốt là khi thêm một thiết bị mới, ta chỉ cần thêm lớp triển khai interface và cấu hình ghép nối. Không cần sửa tất cả các lớp điều khiển hiện có.

## 6. Phân biệt Bridge với Adapter và Strategy

Ba mẫu đều có thể dùng composition và ủy quyền, nhưng giải quyết những vấn đề khác nhau:

| Mẫu | Vấn đề chính | Vai trò của composition/ủy quyền |
|---|---|---|
| **Bridge** | Hai chiều biến thể cần phát triển độc lập. | Abstraction giữ một implementor và ủy quyền các thao tác nền tảng qua hợp đồng chung. |
| **Adapter** | Một API hiện có không tương thích với API mà phía gọi mong đợi. | Adapter chuyển đổi lời gọi hoặc dữ liệu giữa hai giao diện để chúng làm việc được với nhau. |
| **Strategy** | Một đối tượng cần thay đổi thuật toán hoặc chính sách thực hiện một hành vi. | Context giữ một strategy và ủy quyền phần thuật toán cho strategy đó. |

Ví dụ, nếu ứng dụng đã có thư viện điều khiển TV với API `turnOn()` nhưng hệ thống mong đợi `enable()`, Adapter có thể chuyển lời gọi giữa hai API. Nếu ứng dụng muốn chọn thuật toán tính phí theo khách hàng thường hoặc khách hàng thân thiết, Strategy phù hợp để thay đổi thuật toán tính phí. Nếu ứng dụng cần nhiều kiểu giao diện điều khiển và nhiều loại thiết bị cùng phát triển độc lập, Bridge là lựa chọn phù hợp hơn.

Bridge có thể trông giống Strategy vì cả hai đều ủy quyền qua một interface. Hãy nhìn vào cấu trúc và mục đích: Strategy thường thay thế một thuật toán trong một context; Bridge chủ động tách hai hệ phân cấp để hai chiều biến thể có thể mở rộng riêng. Adapter thường xuất hiện để kết nối các interface đã tồn tại và không tương thích.

## 7. Khi nào nên dùng cách tách này?

Bridge hữu ích khi:

- Có ít nhất hai chiều thay đổi độc lập và dự kiến mỗi chiều sẽ có thêm biến thể.
- Nếu dùng kế thừa, tên lớp hoặc số lớp bắt đầu thể hiện mọi cặp kết hợp.
- Muốn thay implementation trong lúc chạy hoặc cấu hình implementation ở bên ngoài abstraction.
- Muốn kiểm thử abstraction bằng implementation giả lập mà không phụ thuộc thiết bị, nền tảng hay dịch vụ thật.

Không cần áp dụng Bridge chỉ vì một lớp có một interface hoặc vì muốn tránh mọi quan hệ kế thừa. Nếu chỉ có một chiều biến thể ổn định, vài lớp con đơn giản có thể dễ hiểu hơn. Bridge thêm các kiểu và một lớp gián tiếp; lợi ích chỉ rõ khi hai chiều thực sự cần tiến hóa độc lập.

Khi thiết kế, hãy giữ hợp đồng implementor tập trung vào các thao tác mà abstraction cần, tránh để abstraction dò loại implementation cụ thể, và xác định rõ nơi chịu trách nhiệm ghép hai phía. Nếu một cặp cần hành vi đặc biệt, hãy kiểm tra xem đó là quy tắc nghiệp vụ thực sự hay dấu hiệu hợp đồng implementor đang thiếu thao tác phù hợp.

## Kết luận

Khi kế thừa phải mã hóa đồng thời `m` biến thể của abstraction và `n` biến thể của implementation, thiết kế có thể cần `m × n` lớp tổ hợp. Bridge tách hai chiều thành hai hệ phân cấp, nối chúng bằng composition và ủy quyền. Nhờ đó, số lớp biến thể thường gần `m + n`, còn các tổ hợp vẫn được tạo từ những thành phần độc lập. Cách tiếp cận này đặc biệt hữu ích khi cả hai chiều đều có khả năng mở rộng theo thời gian.
