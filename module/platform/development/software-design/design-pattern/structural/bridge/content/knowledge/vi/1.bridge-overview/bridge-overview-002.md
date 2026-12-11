# Vai trò của Bridge trong nhóm mẫu thiết kế cấu trúc

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích Bridge là mẫu thiết kế cấu trúc dùng để tách phần trừu tượng khỏi phần triển khai.
- Nhận diện hai chiều biến thể độc lập và lý do kế thừa có thể làm số lớp tăng theo cấp số nhân.
- Mô tả vai trò của Abstraction, Refined Abstraction, Implementor và Concrete Implementor.
- Dùng composition trong Java để kết nối hai hệ phân cấp và thay thế phần triển khai khi cần.
- Phân biệt mục đích của Bridge với Adapter và Strategy.

## Bridge đứng ở đâu trong nhóm mẫu thiết kế cấu trúc?

Các mẫu thiết kế cấu trúc (Structural Design Patterns) tập trung vào cách tổ chức lớp và đối tượng để tạo thành cấu trúc linh hoạt. Chúng giúp một hệ thống ghép các thành phần với nhau mà vẫn giữ được ranh giới trách nhiệm rõ ràng.

Bridge là mẫu thiết kế cấu trúc tập trung vào mối quan hệ giữa một phần trừu tượng và phần thực hiện công việc phía sau nó. Mẫu này tách hai phần thành hai hệ phân cấp riêng, sau đó nối chúng bằng composition. Nhờ vậy, mỗi hệ có thể thay đổi và mở rộng độc lập.

Ví dụ, một ứng dụng điều khiển thiết bị có thể có nhiều loại điều khiển từ xa và nhiều loại thiết bị. Loại điều khiển có thể là cơ bản hoặc nâng cao; thiết bị có thể là TV, radio hoặc máy chiếu. Đây là hai chiều biến thể khác nhau:

- Chiều điều khiển mô tả người dùng có thể làm gì, chẳng hạn bật, tắt, tăng âm lượng hoặc tắt tiếng.
- Chiều thiết bị mô tả thao tác đó được thực hiện trên loại thiết bị nào.

Bridge cho phép bổ sung một kiểu điều khiển mà không phải tạo lại lớp cho từng thiết bị, đồng thời cho phép thêm thiết bị mà không phải tạo lại từng kiểu điều khiển.

## Vấn đề khi chỉ dùng kế thừa

Giả sử ta tạo một lớp riêng cho mỗi tổ hợp giữa kiểu điều khiển và thiết bị:

| Kiểu điều khiển | Thiết bị | Lớp phải tạo |
|---|---|---|
| Cơ bản | TV | BasicRemoteTV |
| Cơ bản | Radio | BasicRemoteRadio |
| Nâng cao | TV | AdvancedRemoteTV |
| Nâng cao | Radio | AdvancedRemoteRadio |

Với 2 kiểu điều khiển và 2 thiết bị, ta đã có 4 lớp. Nếu có 4 kiểu điều khiển và 5 thiết bị, cách tổ chức này có thể dẫn đến 20 lớp. Mỗi chiều biến thể mới buộc ta xem xét và bổ sung các tổ hợp tương ứng. Các lớp cũng dễ lặp lại mã điều khiển chung, khiến việc sửa lỗi hoặc thay đổi hành vi trở nên tốn kém.

Đây là hiện tượng bùng nổ số lượng lớp do biểu diễn nhiều chiều biến thể bằng một hệ kế thừa kết hợp. Bridge xử lý vấn đề bằng cách tách các chiều đó thành những cấu trúc độc lập.

## Ý tưởng cốt lõi của Bridge

Bridge đưa phần triển khai ra sau một giao diện riêng. Phần trừu tượng giữ một tham chiếu đến giao diện đó và ủy quyền các thao tác cần thiết. Cả phần trừu tượng lẫn các phần triển khai cụ thể đều có thể được mở rộng mà không cần tạo một lớp cho từng cặp kết hợp.

Mẫu này có bốn vai trò chính:

| Vai trò | Trách nhiệm |
|---|---|
| Abstraction | Cung cấp giao diện nghiệp vụ ở mức cao và giữ tham chiếu đến Implementor. |
| Refined Abstraction | Mở rộng Abstraction bằng các chức năng cụ thể hơn mà vẫn dùng cùng hợp đồng triển khai. |
| Implementor | Khai báo các thao tác nền tảng mà Abstraction cần ủy quyền. |
| Concrete Implementor | Cài đặt Implementor cho từng nền tảng, thiết bị hoặc cơ chế cụ thể. |

Abstraction không cần biết lớp triển khai cụ thể là gì. Nó chỉ làm việc với hợp đồng Implementor. Concrete Implementor cũng không cần biết có bao nhiêu biến thể Abstraction đang sử dụng nó.

```mermaid
classDiagram
    class Abstraction {
        -Implementor implementor
        +operation()
    }
    class RefinedAbstraction {
        +extendedOperation()
    }
    class Implementor {
        <<interface>>
        +implementationOperation()
    }
    class ConcreteImplementorA {
        +implementationOperation()
    }
    class ConcreteImplementorB {
        +implementationOperation()
    }
    Abstraction <|-- RefinedAbstraction
    Abstraction o--> Implementor
    Implementor <|.. ConcreteImplementorA
    Implementor <|.. ConcreteImplementorB
```

Quan hệ quan trọng nhất là Abstraction chứa một Implementor. Đây là composition: đối tượng Abstraction được cấu thành từ một đối tượng triển khai và chuyển tiếp công việc qua đối tượng đó. Hai hệ phân cấp được nối với nhau bằng một hợp đồng ổn định thay vì phụ thuộc trực tiếp vào từng lớp cụ thể.

## Ví dụ Bridge bằng Java

Trong ví dụ dưới đây, hệ thống có hai loại điều khiển từ xa và hai loại thiết bị. Điều khiển từ xa định nghĩa thao tác ở mức người dùng; thiết bị cung cấp cách thực hiện các thao tác đó.

```java
interface Device {
    void powerOn();
    void powerOff();
    void setVolume(int level);
}

final class Television implements Device {
    @Override
    public void powerOn() {
        System.out.println("TV: bật");
    }

    @Override
    public void powerOff() {
        System.out.println("TV: tắt");
    }

    @Override
    public void setVolume(int level) {
        System.out.println("TV: âm lượng " + level);
    }
}

final class Radio implements Device {
    @Override
    public void powerOn() {
        System.out.println("Radio: bật");
    }

    @Override
    public void powerOff() {
        System.out.println("Radio: tắt");
    }

    @Override
    public void setVolume(int level) {
        System.out.println("Radio: âm lượng " + level);
    }
}

abstract class RemoteControl {
    private Device device;

    protected RemoteControl(Device device) {
        changeDevice(device);
    }

    public void changeDevice(Device device) {
        if (device == null) {
            throw new IllegalArgumentException("device không được null");
        }
        this.device = device;
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }

    public void setVolume(int level) {
        device.setVolume(level);
    }
}

final class BasicRemoteControl extends RemoteControl {
    BasicRemoteControl(Device device) {
        super(device);
    }
}

final class AdvancedRemoteControl extends RemoteControl {
    AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}

public class BridgeDemo {
    public static void main(String[] args) {
        RemoteControl remote = new BasicRemoteControl(new Television());
        remote.powerOn();
        remote.setVolume(30);

        // Có thể thay thiết bị mà không tạo một lớp điều khiển mới.
        remote.changeDevice(new Radio());
        remote.powerOn();
        remote.setVolume(45);

        AdvancedRemoteControl advanced =
                new AdvancedRemoteControl(new Television());
        advanced.powerOn();
        advanced.mute();
    }
}
```

Trong thiết kế này:

- `RemoteControl` là Abstraction. Nó giữ tham chiếu `Device` và ủy quyền các thao tác bật, tắt, đặt âm lượng.
- `BasicRemoteControl` và `AdvancedRemoteControl` là Refined Abstraction. Điều khiển nâng cao bổ sung thao tác tắt tiếng bằng cách dùng lại thao tác đặt âm lượng.
- `Device` là Implementor, xác định hợp đồng chung cho thiết bị.
- `Television` và `Radio` là Concrete Implementor, mỗi lớp thực hiện hợp đồng theo cách riêng.

Lệnh tạo `new BasicRemoteControl(new Television())` ghép một biến thể ở chiều điều khiển với một biến thể ở chiều thiết bị. Có thể ghép `BasicRemoteControl` với `Radio`, hoặc `AdvancedRemoteControl` với `Television`, mà không cần lớp kết hợp riêng. Phương thức `changeDevice` còn minh họa việc thay đối tượng triển khai trong lúc chạy. Ví dụ giả định thiết bị mới không cần nhận lại trạng thái nội bộ của thiết bị cũ; một hệ thống thực tế cần chuyển trạng thái nếu nghiệp vụ yêu cầu.

## Refactor từ kế thừa sang Bridge

Khi một hệ thống có nhiều lớp con đại diện cho các tổ hợp giữa hai chiều biến thể, có thể refactor theo trình tự sau:

1. **Xác định hai chiều thay đổi độc lập.** Ví dụ: loại giao diện điều khiển và loại thiết bị; loại báo cáo và nơi xuất báo cáo; loại thông báo và kênh gửi.
2. **Tìm các thao tác nền tảng.** Liệt kê những hành động mà phần trừu tượng cần thực hiện thông qua phần triển khai.
3. **Tạo hợp đồng Implementor.** Khai báo các thao tác nền tảng trong một interface hoặc abstraction phù hợp.
4. **Tách các Concrete Implementor.** Mỗi nền tảng hoặc cơ chế cụ thể cài đặt hợp đồng này.
5. **Chuyển Abstraction sang composition.** Thay phụ thuộc vào lớp triển khai cụ thể bằng một tham chiếu Implementor được truyền vào, thường qua constructor.
6. **Giữ các biến thể nghiệp vụ trong Refined Abstraction.** Những chức năng mở rộng ở chiều trừu tượng tiếp tục được tổ chức trong hệ phân cấp riêng.
7. **Kiểm tra các tổ hợp cần hỗ trợ.** Xác minh mỗi biến thể Abstraction hoạt động với từng Concrete Implementor phù hợp và kiểm tra việc thay thế triển khai nếu hệ thống cần hỗ trợ lúc chạy.

Sau refactor, số lớp thường gần với tổng số biến thể của từng chiều thay vì tích số của mọi tổ hợp. Điều này giúp giảm mã trùng lặp và cho phép hai chiều phát triển độc lập hơn.

## Phân biệt Bridge, Adapter và Strategy

Ba mẫu này có thể cùng sử dụng composition và ủy quyền, nhưng giải quyết những vấn đề khác nhau.

| Mẫu | Mục đích chính | Quan hệ giữa các thành phần | Ví dụ điển hình |
|---|---|---|---|
| Bridge | Tách abstraction khỏi implementation để hai chiều có thể phát triển độc lập. | Abstraction giữ một tham chiếu Implementor và ủy quyền thao tác. | Điều khiển từ xa dùng được với nhiều loại thiết bị. |
| Adapter | Làm cho hai giao diện hiện có, vốn không tương thích, có thể làm việc cùng nhau. | Adapter chuyển đổi lời gọi từ giao diện mà bên dùng mong đợi sang giao diện có sẵn. | Kết nối thư viện cũ có phương thức khác tên hoặc khác cấu trúc. |
| Strategy | Cho phép thay thế một thuật toán hoặc chính sách hành vi. | Đối tượng ngữ cảnh giữ Strategy và gọi thuật toán được chọn. | Chọn một trong nhiều cách tính phí vận chuyển. |

Hãy tự hỏi vấn đề đang cần giải quyết là gì:

- Nếu cần thiết kế hai hệ phân cấp có thể biến đổi độc lập, hãy cân nhắc Bridge.
- Nếu cần kết nối hai giao diện không tương thích, hãy cân nhắc Adapter.
- Nếu cần hoán đổi một thuật toán hoặc chính sách trong cùng một ngữ cảnh, hãy cân nhắc Strategy.

Bridge và Strategy có thể trông giống nhau ở mức mã vì cả hai thường ủy quyền qua một interface. Ý định thiết kế giúp phân biệt chúng: Bridge tổ chức hai chiều biến thể của một cấu trúc; Strategy tập trung vào việc chọn hành vi hoặc thuật toán.

## Khi nào nên và không nên dùng Bridge?

Bridge phù hợp khi:

- Có ít nhất hai chiều biến thể cần được mở rộng tương đối độc lập.
- Kế thừa đang tạo ra nhiều lớp chỉ để biểu diễn các tổ hợp.
- Phần trừu tượng cần làm việc với nhiều phần triển khai có cùng hợp đồng.
- Hệ thống cần thay đổi phần triển khai mà không thay đổi mã sử dụng abstraction.

Bridge có thể làm thiết kế phức tạp hơn nếu hệ thống chỉ có một chiều biến thể, chỉ có một triển khai ổn định hoặc các phần trừu tượng và triển khai luôn thay đổi cùng nhau. Khi đó, một interface và một lớp triển khai đơn giản có thể đã đủ. Không nên tạo hai hệ phân cấp chỉ để áp dụng mẫu theo hình thức.

Khi áp dụng, cần giữ hợp đồng Implementor ở mức thao tác nền tảng thực sự cần thiết. Nếu Abstraction phải kiểm tra loại cụ thể của Implementor hoặc gọi các phương thức đặc thù của từng lớp triển khai, hai phần đã bị ghép chặt trở lại. Cũng cần xác định rõ vòng đời đối tượng, cách thay thế triển khai và việc chuyển trạng thái nếu những thông tin đó ảnh hưởng đến nghiệp vụ.

## Ghi nhớ

Bridge thuộc nhóm mẫu thiết kế cấu trúc vì nó tổ chức quan hệ giữa các đối tượng bằng composition. Vai trò quan trọng nhất của nó là tách abstraction và implementation thành hai chiều biến thể độc lập, kết nối chúng qua một hợp đồng. Cách tổ chức này hạn chế bùng nổ lớp con do kế thừa, hỗ trợ mở rộng từng chiều và cho phép thay thế phần triển khai mà không buộc phần trừu tượng phụ thuộc vào lớp cụ thể.
