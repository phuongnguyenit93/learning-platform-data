# Xác định bên sở hữu trạng thái và tránh lưu trùng dữ liệu

## Vì sao cần xác định rõ nơi sở hữu trạng thái?

Trong Bridge, Abstraction giữ tham chiếu đến Implementor và gửi yêu cầu đến đối tượng đó. Khi hai phía cùng lưu một bản sao của dữ liệu trạng thái, hệ thống có thể xuất hiện hai câu trả lời khác nhau cho cùng một sự thật.

Hãy xét điều khiển từ xa cho TV. Thiết bị có trạng thái bật/tắt và mức âm lượng hiện tại. Nếu `Tv` lưu `poweredOn` và `volume`, trong khi `RemoteControl` cũng lưu hai trường có cùng ý nghĩa, ta đã tạo hai nguồn dữ liệu cho cùng một trạng thái. TV có thể bị tắt bằng nút vật lý, nhưng `RemoteControl.poweredOn` vẫn là `true`. Người dùng có thể đổi âm lượng bằng ứng dụng khác, nhưng giá trị `RemoteControl.volume` không được cập nhật.

Vấn đề này thường được gọi là **trạng thái trùng lặp** hoặc **hai nguồn sự thật**. Nó làm cho kết quả đọc phụ thuộc vào đối tượng được hỏi, và khiến mỗi thao tác cập nhật phải nhớ đồng bộ nhiều nơi.

Trong Bridge, cần trả lời hai câu hỏi cho từng dữ liệu:

1. Thành phần nào chịu trách nhiệm tạo, thay đổi và bảo đảm tính hợp lệ của trạng thái đó?
2. Thành phần còn lại có thật sự cần sở hữu trạng thái, hay chỉ cần truy vấn hoặc gửi yêu cầu đến chủ sở hữu?

Quy tắc cốt lõi là: **mỗi sự thật có một chủ sở hữu có thẩm quyền**. Các thành phần khác có thể giữ cấu hình riêng hoặc một bản chiếu có mục đích rõ ràng, nhưng không nên âm thầm duy trì một bản sao có thể được xem là trạng thái chính thức thứ hai.

## Phân chia trạng thái giữa Abstraction và Implementor

Abstraction và Implementor đại diện cho hai chiều trách nhiệm khác nhau. Vì vậy, trạng thái nên được đặt ở phía có đủ ngữ cảnh và quyền kiểm soát để duy trì nó.

| Loại trạng thái | Chủ sở hữu thường phù hợp | Ví dụ |
|---|---|---|
| Trạng thái vận hành của thiết bị hoặc nền tảng | Concrete Implementor | Thiết bị đang bật, âm lượng thực tế, kết nối mạng, bộ đệm, cổng đang mở. |
| Trạng thái nghiệp vụ của API cấp cao | Abstraction hoặc thành phần nghiệp vụ tương ứng | Chế độ xem đang chọn, bước hiện tại của quy trình, chính sách khóa trẻ em. |
| Cấu hình điều phối | Abstraction | Bước tăng âm lượng, quy tắc nghiệp vụ, lựa chọn chiến lược hoặc định dạng đầu ra. |
| Giá trị có thể tính từ dữ liệu có thẩm quyền | Không cần lưu bản sao | Tổng số dòng, nhãn hiển thị, giá trị định dạng từ trạng thái hiện tại. |
| Trạng thái do hệ thống bên ngoài quản lý | Adapter/gateway hoặc dịch vụ nguồn | Trạng thái đơn hàng trong hệ thống đối tác, trạng thái phiên trên máy chủ thiết bị. |

Ví dụ với điều khiển từ xa:

- `TvDevice` sở hữu trạng thái bật/tắt và âm lượng thật của TV vì nó giao tiếp với thiết bị và biết trạng thái được áp dụng.
- `RemoteControl` sở hữu chính sách riêng như mức tăng âm lượng mỗi lần nhấn hoặc việc khóa thao tác theo quy tắc nghiệp vụ.
- Khi cần biết âm lượng hiện tại, `RemoteControl` hỏi Implementor qua interface. Nó không duy trì một biến `volume` thứ hai để cố bắt kịp TV.

Đây là quy tắc phân chia trách nhiệm, không phải yêu cầu rằng mọi trường của Abstraction đều bất biến hoặc Implementor không được có cấu hình. Một phía có thể sở hữu trạng thái riêng của nó; điều cần tránh là hai phía cùng nhận quyền sở hữu một sự thật.

## Dấu hiệu của trạng thái bị lưu trùng

Ví dụ sau minh họa một Abstraction lưu lại trạng thái đã có trong thiết bị:

```java
class RemoteControl {
    private final Device device;
    private boolean poweredOn;
    private int volume;

    RemoteControl(Device device) {
        this.device = device;
    }

    void turnOn() {
        device.powerOn();
        poweredOn = true;
    }

    void volumeUp() {
        volume += 10;
        device.setVolume(volume);
    }
}
```

Đoạn mã có một số giả định không an toàn:

- `volume` trong `RemoteControl` được giả định luôn bằng âm lượng của thiết bị, nhưng thiết bị có thể bị điều khiển từ một nơi khác.
- Nếu `device.powerOn()` thất bại, `poweredOn` không được cập nhật; nếu cập nhật biến trước lời gọi, trạng thái lại có thể báo bật dù lệnh thất bại.
- Một `RemoteControl` khác cùng tham chiếu đến thiết bị không biết bản sao `volume` của đối tượng thứ nhất đã thay đổi.
- Nếu thiết bị có giới hạn âm lượng riêng, biến cục bộ có thể vượt giới hạn trong khi thiết bị tự cắt giá trị.

Đây là những lỗi đồng bộ dữ liệu phát sinh từ việc Abstraction tự nhận sở hữu trạng thái vận hành của Implementor.

## Thiết kế không lưu bản sao trạng thái vận hành

Để sửa vấn đề, Abstraction chỉ giữ tham chiếu đến hợp đồng Implementor và cấu hình thuộc trách nhiệm của chính nó. Khi cần đọc hoặc thay đổi trạng thái thiết bị, nó ủy quyền qua interface.

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        -int volumeStep
        -boolean childLockEnabled
        +turnOn()
        +turnOff()
        +volumeUp()
        +enableChildLock()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +isPoweredOn() boolean
        +getVolume() int
        +setVolume(value)
    }
    class TvDevice {
        -boolean poweredOn
        -int volume
    }
    class RadioDevice {
        -boolean poweredOn
        -int volume
    }

    RemoteControl --> Device : truy vấn và ủy quyền
    Device <|.. TvDevice
    Device <|.. RadioDevice
```

Trong sơ đồ, `volumeStep` và `childLockEnabled` là trạng thái/chính sách riêng của Abstraction. `poweredOn` và `volume` là trạng thái vận hành do Concrete Implementor sở hữu. Abstraction không có bản sao của hai trường này.

### Ví dụ Java

Ví dụ dưới đây gom các kiểu vào một lớp bao ngoài để có thể lưu thành `BridgeStateOwnershipDemo.java`. `TvDevice` và `RadioDevice` tự bảo vệ trạng thái vận hành của chúng; `RemoteControl` truy vấn trạng thái qua `Device` khi cần.

```java
import java.util.Objects;

public class BridgeStateOwnershipDemo {
    // Implementor: hợp đồng đọc và thay đổi trạng thái thiết bị.
    interface Device {
        void powerOn();
        void powerOff();
        boolean isPoweredOn();
        int getVolume();
        void setVolume(int volume);
    }

    // Concrete Implementor sở hữu trạng thái thực tế của TV.
    static final class TvDevice implements Device {
        private boolean poweredOn;
        private int volume = 20;

        @Override
        public void powerOn() {
            poweredOn = true;
            System.out.println("TV da bat");
        }

        @Override
        public void powerOff() {
            poweredOn = false;
            System.out.println("TV da tat");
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
        public void setVolume(int volume) {
            this.volume = Math.max(0, Math.min(100, volume));
            System.out.println("TV volume=" + this.volume);
        }

        // Mô phỏng thay đổi trực tiếp từ nút vật lý trên TV.
        void physicalVolumeChange(int newVolume) {
            setVolume(newVolume);
        }
    }

    // Concrete Implementor thứ hai có giới hạn âm lượng khác.
    static final class RadioDevice implements Device {
        private boolean poweredOn;
        private int volume = 8;

        @Override
        public void powerOn() {
            poweredOn = true;
            System.out.println("Radio da bat");
        }

        @Override
        public void powerOff() {
            poweredOn = false;
            System.out.println("Radio da tat");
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
        public void setVolume(int volume) {
            this.volume = Math.max(0, Math.min(30, volume));
            System.out.println("Radio volume=" + this.volume);
        }
    }

    // Abstraction chỉ sở hữu chính sách riêng, không sao chép trạng thái thiết bị.
    static final class RemoteControl {
        private final Device device;
        private final int volumeStep;
        private boolean childLockEnabled;

        RemoteControl(Device device, int volumeStep) {
            this.device = Objects.requireNonNull(device, "device");
            if (volumeStep <= 0) {
                throw new IllegalArgumentException("volumeStep phai lon hon 0");
            }
            this.volumeStep = volumeStep;
        }

        public void turnOn() {
            device.powerOn();
        }

        public void turnOff() {
            device.powerOff();
        }

        public void enableChildLock() {
            childLockEnabled = true;
        }

        public void disableChildLock() {
            childLockEnabled = false;
        }

        public void volumeUp() {
            if (childLockEnabled) {
                System.out.println("Thao tac bi khoa");
                return;
            }

            if (!device.isPoweredOn()) {
                System.out.println("Thiet bi dang tat");
                return;
            }

            int currentVolume = device.getVolume();
            device.setVolume(currentVolume + volumeStep);
        }

        public int currentVolume() {
            // Luôn đọc từ chủ sở hữu trạng thái.
            return device.getVolume();
        }
    }

    public static void main(String[] args) {
        TvDevice tv = new TvDevice();
        RemoteControl remoteA = new RemoteControl(tv, 10);
        RemoteControl remoteB = new RemoteControl(tv, 5);

        remoteA.turnOn();
        remoteA.volumeUp();
        tv.physicalVolumeChange(55);

        // remoteB đọc trạng thái hiện tại từ cùng TV, không dùng bản sao cũ.
        System.out.println("Volume qua remoteB=" + remoteB.currentVolume());
        remoteB.volumeUp();

        remoteA.enableChildLock();
        remoteA.volumeUp();

        Device radio = new RadioDevice();
        RemoteControl radioRemote = new RemoteControl(radio, 3);
        radioRemote.turnOn();
        radioRemote.volumeUp();
    }
}
```

Trong ví dụ, hai đối tượng `RemoteControl` cùng tham chiếu một `TvDevice`. Khi âm lượng được đổi trực tiếp trên TV, cả hai điều khiển đều đọc được giá trị mới thông qua `getVolume()`. Không cần phát một sự kiện để cập nhật hai biến `volume` độc lập.

`childLockEnabled` là trạng thái riêng của chính sách điều khiển từ xa, nên nó thuộc Abstraction. Nó không phải bản sao của `poweredOn` hoặc `volume`. Nếu khóa trẻ em là chính sách dùng chung cho nhiều điều khiển hoặc nhiều thiết bị, trạng thái đó có thể cần một dịch vụ chính sách riêng làm chủ sở hữu; không nên tạo một bản sao độc lập trong từng `RemoteControl`.

## Truy vấn trạng thái và yêu cầu thay đổi trạng thái

Interface Implementor nên cung cấp những thao tác đủ để Abstraction thực hiện nhiệm vụ cấp cao mà không cần biết cấu trúc dữ liệu nội bộ.

| Nhu cầu của Abstraction | Hợp đồng Implementor phù hợp |
|---|---|
| Biết thiết bị đang bật hay tắt | `isPoweredOn()` |
| Đọc âm lượng hiện tại | `getVolume()` |
| Yêu cầu đổi âm lượng | `setVolume(value)` hoặc một lệnh điều chỉnh có giới hạn |
| Bật/tắt thiết bị | `powerOn()` và `powerOff()` |

Không nên trả về tham chiếu đến trường nội bộ có thể sửa trực tiếp, chẳng hạn một đối tượng trạng thái mutable dùng chung. Nếu cần đọc nhiều giá trị nhất quán, Implementor có thể trả về một snapshot bất biến chứa các trường liên quan. Snapshot là kết quả đọc tại một thời điểm; nó không biến Abstraction thành chủ sở hữu trạng thái.

Đối với thao tác đơn giản, cặp truy vấn và cập nhật có thể đủ. Nhưng trong hệ thống đa luồng, chuỗi `getVolume()` rồi `setVolume()` có thể gặp race condition: một luồng khác thay đổi âm lượng giữa hai lời gọi. Khi đó, hãy chuyển thao tác nguyên tử vào Implementor, ví dụ `increaseVolumeBy(delta)` hoặc `adjustVolume(delta, upperBound)`, để chủ sở hữu trạng thái thực hiện đọc, kiểm tra và ghi trong cùng một vùng đồng bộ.

```java
interface Device {
    int getVolume();
    void setVolume(int volume);

    // Hợp đồng nguyên tử nếu nhiều luồng có thể điều chỉnh cùng thiết bị.
    int increaseVolumeBy(int delta);
}
```

Concrete Implementor có thể bảo vệ phương thức `increaseVolumeBy` bằng `synchronized`, khóa hoặc cơ chế đồng bộ thích hợp với nền tảng. Abstraction vẫn quyết định khi nào cần tăng âm lượng; Implementor đảm bảo chuyển trạng thái nhất quán.

## Khi nào một bản sao trạng thái là hợp lý?

Không phải mọi dữ liệu xuất hiện ở nhiều nơi đều sai. Một số hệ thống cần cache, snapshot, bản chiếu giao diện hoặc trạng thái mong muốn để xử lý bất đồng bộ. Điều quan trọng là phải đặt tên và quy định rõ vai trò của từng bản.

| Trường hợp | Cách xử lý |
|---|---|
| Dữ liệu chỉ được đọc thỉnh thoảng | Truy vấn chủ sở hữu khi cần. |
| Cần hiển thị nhiều trường nhất quán tại một thời điểm | Yêu cầu Implementor trả snapshot bất biến. |
| Đọc từ dịch vụ từ xa quá tốn kém | Dùng cache có thời hạn, phiên bản hoặc cơ chế invalidation rõ ràng; cache không phải nguồn sự thật. |
| Thiết bị nhận lệnh bất đồng bộ | Phân biệt `desiredState` (trạng thái mong muốn) và `actualState` (trạng thái đã áp dụng). |
| Cần lưu lịch sử thay đổi | Ghi sự kiện hoặc audit log riêng; lịch sử không thay thế trạng thái hiện tại. |

Ví dụ, một hệ thống quản lý thiết bị có thể lưu `desiredPower = ON` trong Abstraction vì đây là ý định của người dùng, trong khi Concrete Implementor báo `actualPower = OFF` vì thiết bị chưa phản hồi. Hai giá trị này có tên và ý nghĩa khác nhau. Chúng không phải hai bản sao của cùng một sự thật; một giá trị biểu diễn mục tiêu, giá trị kia biểu diễn kết quả quan sát được.

Nếu dùng cache, cần trả lời được: cache được làm mới khi nào, dữ liệu cũ tối đa bao lâu, ai vô hiệu hóa nó và client có được phép xem dữ liệu đó là mới nhất không. Nếu không thể trả lời, hãy tránh lưu bản sao.

## Phân biệt trạng thái của quy trình với trạng thái của thiết bị

Một Abstraction có thể điều phối nhiều thao tác Implementor. Khi đó, nó có thể cần trạng thái quy trình như `NOT_STARTED`, `RUNNING`, `COMPLETED` hoặc `FAILED`. Đây là trạng thái về tiến trình nghiệp vụ do Abstraction điều phối, không phải bản sao trạng thái nội bộ của từng Implementor.

Ví dụ, một quy trình sao lưu có thể có trạng thái `RUNNING` trong Abstraction trong khi Implementor lưu trữ đang mở tệp và Implementor mạng đang truyền dữ liệu. Abstraction cần biết bước nào đã hoàn tất để quyết định bước tiếp theo hoặc thực hiện bù trừ khi lỗi. Mỗi Implementor vẫn sở hữu trạng thái kỹ thuật riêng như file handle, socket và số byte đã ghi.

Khi một quy trình có nhiều Implementor, hãy phân biệt:

- **Trạng thái điều phối:** bước hiện tại, kết quả nghiệp vụ, quyết định tiếp tục hay hủy; thuộc Abstraction hoặc bộ điều phối nghiệp vụ.
- **Trạng thái tài nguyên:** kết nối, bộ đệm, file handle, phiên giao thức; thuộc Implementor quản lý tài nguyên đó.
- **Kết quả quan sát:** phản hồi hoặc snapshot do Implementor trả về; Abstraction có thể sử dụng để ra quyết định nhưng không nên tự nhận đó là trạng thái nội bộ của Implementor.

Nếu nhiều Implementor phải cùng thay đổi trong một hành vi cấp cao, không nên mặc định chuỗi lời gọi là một giao dịch nguyên tử. Hãy xác định điểm có thể thất bại, thao tác bù trừ và khả năng chạy lại an toàn. Lệnh có thể được gửi lại sau timeout, vì vậy các thao tác không thể lặp tùy tiện cần có idempotency key hoặc cơ chế nhận diện yêu cầu trùng.

## Kiểm thử quyền sở hữu trạng thái

Có thể kiểm tra thiết kế bằng các tình huống cụ thể:

1. **Thay đổi từ bên ngoài:** thay âm lượng trực tiếp trên thiết bị, sau đó gọi `currentVolume()` từ Abstraction. Kết quả phải phản ánh trạng thái mới của Implementor.
2. **Nhiều Abstraction dùng chung một Implementor:** tạo hai điều khiển từ xa cho cùng một thiết bị. Thay đổi qua đối tượng thứ nhất rồi đọc qua đối tượng thứ hai; cả hai phải quan sát cùng trạng thái vận hành.
3. **Chính sách độc lập:** bật khóa trẻ em ở một Abstraction. Thao tác bị chặn theo chính sách đó, nhưng không được tự ý thay đổi trạng thái bật/tắt hoặc âm lượng của thiết bị.
4. **Giới hạn của Concrete Implementor:** gửi mức âm lượng ngoài phạm vi và xác nhận Implementor áp dụng giới hạn phần cứng của nó.
5. **Lỗi khi cập nhật:** giả lập lệnh bật thiết bị thất bại. Abstraction không được tự đánh dấu thiết bị đã bật chỉ vì client đã yêu cầu bật.
6. **Truy cập đồng thời:** nhiều luồng điều chỉnh cùng thiết bị. Nếu hợp đồng yêu cầu cập nhật nguyên tử, xác nhận Implementor bảo vệ chuyển trạng thái và không làm mất cập nhật.

Các kiểm thử này phát hiện trường hợp Abstraction giữ dữ liệu cũ hoặc tự cập nhật một bản sao trước khi chủ sở hữu xác nhận thay đổi.

## Những lỗi cần tránh

- **Sao chép trường trạng thái của Implementor vào Abstraction:** hai bản có thể lệch nhau sau thay đổi bên ngoài hoặc lỗi thực thi.
- **Cập nhật bản sao trước khi lệnh thành công:** Abstraction có thể báo trạng thái chưa từng được áp dụng.
- **Cho phép nhiều đối tượng sửa trực tiếp dữ liệu nội bộ:** quyền sở hữu bị phân tán và khó bảo đảm bất biến.
- **Dùng cache mà không có quy tắc hết hạn hoặc đồng bộ:** client có thể ra quyết định dựa trên dữ liệu cũ mà không biết.
- **Nhầm trạng thái mong muốn với trạng thái thực tế:** hai giá trị này cần tên, nguồn và vòng đời riêng.
- **Đặt trạng thái tài nguyên vào Abstraction:** Abstraction không nên giữ socket, file handle hoặc chi tiết giao thức chỉ để theo dõi Implementor.

## Ghi nhớ

Trong Bridge, hãy để mỗi phía sở hữu trạng thái phù hợp với trách nhiệm của nó. Abstraction giữ chính sách và tiến trình cấp cao; Concrete Implementor giữ trạng thái vận hành mà nó trực tiếp quản lý. Khi cần biết hoặc thay đổi trạng thái của Implementor, Abstraction truy vấn hoặc ủy quyền qua interface. Nếu phải dùng cache hay lưu trạng thái mong muốn, hãy phân biệt rõ nó với trạng thái thực tế và xác định cơ chế đồng bộ. Một nguồn sự thật rõ ràng giúp các biến thể có thể thay thế nhau mà không tạo ra những bản sao dữ liệu khó kiểm soát.
