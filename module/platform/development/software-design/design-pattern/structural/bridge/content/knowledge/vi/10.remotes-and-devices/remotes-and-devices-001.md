# Phân tích yêu cầu nhiều loại điều khiển và nhiều loại thiết bị

Khi một hệ thống cần hỗ trợ nhiều loại điều khiển từ xa và nhiều loại thiết bị, hãy phân tích chúng thành hai nhóm biến thể trước khi chọn cấu trúc lớp. **Loại điều khiển** mô tả những thao tác và trải nghiệm mà người dùng có; **loại thiết bị** mô tả cách các thao tác đó được thực hiện trên phần cứng hoặc dịch vụ cụ thể. Nếu mỗi loại điều khiển được viết riêng cho từng thiết bị, số lớp kết hợp có thể tăng theo tích của hai nhóm.

Mẫu **Bridge** phù hợp khi cả hai nhóm cần thay đổi độc lập và có thể kết hợp qua một hợp đồng ổn định. Tuy nhiên, không phải mọi điều khiển đều tương thích với mọi thiết bị. Phân tích yêu cầu cần làm rõ thao tác chung, khả năng tùy chọn, các cặp hợp lệ và hành vi khi một thiết bị không hỗ trợ lệnh.

## 1. Bắt đầu từ tình huống sử dụng

Giả sử một hệ thống giải trí trong phòng khách hỗ trợ ba thiết bị:

- **Television:** bật/tắt, điều chỉnh âm lượng và chọn kênh.
- **Radio:** bật/tắt, điều chỉnh âm lượng và chọn kênh hoặc preset đài.
- **Smart speaker:** bật/tắt, điều chỉnh âm lượng và phát nội dung âm thanh; thiết bị không có khái niệm chọn kênh TV hoặc preset radio.

Người dùng có thể điều khiển thiết bị bằng nhiều loại remote:

- **Basic remote:** bật/tắt và tăng/giảm âm lượng.
- **Preset remote:** có các thao tác của basic remote và cho phép chọn preset hoặc kênh.
- **Ứng dụng điều khiển trên điện thoại:** cung cấp giao diện cảm ứng để gửi các lệnh tương ứng với thiết bị đã kết nối.

Các tên này chưa tự động tạo thành các lớp Bridge. Cần xác định phần khác biệt nào thuộc hành vi điều khiển, phần nào thuộc khả năng thiết bị và phần nào chỉ là phương thức nhập lệnh. Ví dụ, nút bấm vật lý, màn hình cảm ứng và nhận dạng giọng nói có thể là các cách nhập lệnh ở lớp giao diện. Chúng chỉ nên trở thành biến thể abstraction riêng nếu chúng có hành vi điều khiển cấp cao thực sự khác nhau.

## 2. Tách hai chiều biến thể

### Chiều abstraction: các loại điều khiển

Phân tích remote theo tập thao tác mà người dùng cần:

| Loại điều khiển | Thao tác | Ý nghĩa |
|---|---|---|
| Basic remote | Bật, tắt, tăng/giảm âm lượng | Các lệnh phổ biến cho thiết bị giải trí. |
| Preset remote | Các lệnh cơ bản và chọn preset | Điều khiển thêm nội dung hoặc kênh có thể chọn. |
| Remote có giao diện riêng | Có thể phát lệnh cơ bản hoặc preset tùy thiết bị | Cách nhận thao tác từ người dùng có thể khác nhau. |

Một loại remote mới nên được xem là refined abstraction khi nó có hành vi hoặc tập lệnh cấp cao riêng. Nếu chỉ thay đổi màu nút, bố cục màn hình hoặc phương thức nhận sự kiện, một lớp giao diện riêng có thể phù hợp hơn.

### Chiều implementation: các loại thiết bị

Phân tích thiết bị theo những khả năng mà nó cung cấp:

| Thiết bị | Nguồn | Âm lượng | Chọn preset/kênh |
|---|---|---|---|
| Television | Có | Có | Có |
| Radio | Có | Có | Có |
| Smart speaker | Có | Có | Không |

Các thiết bị có thể dùng chung một số thao tác nhưng không nhất thiết có mọi khả năng. TV và radio có thể đáp ứng lệnh chọn preset; smart speaker không có khái niệm tương ứng trong phạm vi yêu cầu này.

Điểm quan trọng là không nên buộc một thiết bị triển khai những thao tác vô nghĩa chỉ để thỏa mãn một interface quá rộng. Nếu mọi thiết bị đều phải có `selectPreset`, smart speaker có thể phải viết một phương thức rỗng hoặc ném lỗi cho một khả năng mà nó không có. Đó là dấu hiệu hợp đồng cần được phân tách theo khả năng.

## 3. Lập ma trận tương thích trước khi thiết kế lớp

Khi đã biết tập thao tác của remote và khả năng của thiết bị, hãy lập ma trận các cặp được hỗ trợ:

| Remote / Device | Television | Radio | Smart speaker |
|---|---:|---:|---:|
| Basic remote | Có | Có | Có |
| Preset remote | Có | Có | Không |

Ma trận giúp trả lời ba câu hỏi:

1. Cặp nào phải hoạt động theo yêu cầu sản phẩm?
2. Cặp nào không hợp lệ vì thiết bị thiếu khả năng cần thiết?
3. Nếu người dùng chọn một cặp không hợp lệ, hệ thống cần chặn lúc cấu hình, ẩn lệnh không hỗ trợ hay thông báo lỗi khi thực thi?

Bridge tách hai chiều biến thể, nhưng không tự động làm cho mọi tổ hợp đều hợp lệ. Ma trận tương thích là một phần của yêu cầu và phải được thể hiện trong hợp đồng, cách khởi tạo hoặc quy tắc giao diện.

## 4. Xác định hợp đồng chung và các khả năng mở rộng

Với tình huống này, mọi thiết bị đều có thao tác nguồn và âm lượng. Ta có thể đặt chúng trong `Device`. Chọn preset là một khả năng bổ sung, vì chỉ TV và radio hỗ trợ.

```java
interface Device {
    void powerOn();
    void powerOff();
    int volumeLevel();
    void setVolume(int level);
}

interface TunableDevice extends Device {
    void selectPreset(int preset);
}
```

`Device` mô tả khả năng chung mà basic remote cần. `TunableDevice` mở rộng hợp đồng cho các thiết bị có thể chọn preset. Một thiết bị có thể triển khai `TunableDevice` khi nó đáp ứng cả thao tác chung lẫn thao tác bổ sung.

Nếu một hệ thống có nhiều khả năng khác nhau, có thể tiếp tục phân tách theo vai trò như `PowerDevice`, `VolumeDevice`, `TunableDevice` hoặc `PlaybackDevice`. Chỉ tạo interface khi có một nhóm thao tác có ý nghĩa và có ít nhất một loại thiết bị thực sự hỗ trợ nhóm đó. Không nên tạo interface cho từng thuộc tính dữ liệu đơn giản.

### Vì sao không dùng một interface Device khổng lồ?

Giả sử interface có `powerOn`, `setVolume`, `selectPreset`, `play`, `pause`, `setBrightness`, `setInput`, `ejectDisc` và nhiều thao tác khác. Mỗi loại thiết bị chỉ hỗ trợ một phần trong danh sách. Khi đó, concrete device phải triển khai nhiều phương thức không áp dụng hoặc báo lỗi lúc chạy.

Phân tách theo khả năng làm rõ hợp đồng mà mỗi remote cần. Basic remote nhận `Device`; preset remote nhận `TunableDevice`. Trình biên dịch có thể phát hiện một số kết hợp sai ngay tại nơi khởi tạo đối tượng.

## 5. Ánh xạ yêu cầu vào các vai trò Bridge

| Vai trò Bridge | Thành phần trong ví dụ | Trách nhiệm |
|---|---|---|
| Abstraction | `RemoteControl` | Cung cấp API điều khiển chung và giữ tham chiếu đến thiết bị. |
| Refined Abstraction | `BasicRemoteControl`, `PresetRemoteControl` | Mở rộng tập thao tác của remote. |
| Implementor | `Device` và hợp đồng khả năng liên quan | Mô tả các thao tác thiết bị mà remote cần. |
| Concrete Implementor | `Television`, `Radio`, `SmartSpeaker` | Thực hiện thao tác trên từng loại thiết bị. |
| Client | Ứng dụng hoặc composition root | Chọn remote, thiết bị và kết hợp cặp tương thích. |

Quan hệ quan trọng là remote giữ một tham chiếu đến hợp đồng thiết bị, thay vì tự tạo một lớp TV hoặc radio cụ thể. Các loại remote phát triển theo nhu cầu điều khiển; các loại thiết bị phát triển theo phần cứng hoặc dịch vụ.

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +powerOn()
        +powerOff()
        +volumeUp()
    }
    class BasicRemoteControl
    class PresetRemoteControl {
        -TunableDevice tunableDevice
        +selectPreset(number)
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +volumeLevel()
        +setVolume(level)
    }
    class TunableDevice {
        <<interface>>
        +selectPreset(number)
    }
    class Television
    class Radio
    class SmartSpeaker
    RemoteControl <|-- BasicRemoteControl
    BasicRemoteControl <|-- PresetRemoteControl
    RemoteControl --> Device
    Device <|-- TunableDevice
    TunableDevice <|.. Television
    TunableDevice <|.. Radio
    Device <|.. SmartSpeaker
```

## 6. Ví dụ Java: ràng buộc khả năng ngay khi khởi tạo

Đoạn mã sau thể hiện hợp đồng chung, khả năng chọn preset, các loại remote và các concrete device. Mọi thiết bị hỗ trợ nguồn và âm lượng; chỉ TV và radio hỗ trợ chọn preset.

```java
interface Device {
    void powerOn();
    void powerOff();
    int volumeLevel();
    void setVolume(int level);
}

interface TunableDevice extends Device {
    void selectPreset(int preset);
}

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }

    public void volumeUp() {
        device.setVolume(device.volumeLevel() + 1);
    }

    public void volumeDown() {
        device.setVolume(device.volumeLevel() - 1);
    }
}

class BasicRemoteControl extends RemoteControl {
    BasicRemoteControl(Device device) {
        super(device);
    }
}

final class PresetRemoteControl extends BasicRemoteControl {
    private final TunableDevice tunableDevice;

    PresetRemoteControl(TunableDevice device) {
        super(device);
        this.tunableDevice = device;
    }

    public void selectPreset(int preset) {
        tunableDevice.selectPreset(preset);
    }
}

final class Television implements TunableDevice {
    private int volume = 10;

    @Override
    public void powerOn() {
        System.out.println("TV bật nguồn");
    }

    @Override
    public void powerOff() {
        System.out.println("TV tắt nguồn");
    }

    @Override
    public int volumeLevel() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
        System.out.println("TV volume: " + volume);
    }

    @Override
    public void selectPreset(int preset) {
        System.out.println("TV chuyển đến kênh " + preset);
    }
}

final class Radio implements TunableDevice {
    private int volume = 5;

    @Override
    public void powerOn() {
        System.out.println("Radio bật nguồn");
    }

    @Override
    public void powerOff() {
        System.out.println("Radio tắt nguồn");
    }

    @Override
    public int volumeLevel() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(30, level));
        System.out.println("Radio volume: " + volume);
    }

    @Override
    public void selectPreset(int preset) {
        System.out.println("Radio chuyển đến preset " + preset);
    }
}

final class SmartSpeaker implements Device {
    private int volume = 8;

    @Override
    public void powerOn() {
        System.out.println("Speaker bật nguồn");
    }

    @Override
    public void powerOff() {
        System.out.println("Speaker tắt nguồn");
    }

    @Override
    public int volumeLevel() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(20, level));
        System.out.println("Speaker volume: " + volume);
    }
}

public class RemotesAndDevicesDemo {
    public static void main(String[] args) {
        BasicRemoteControl tvBasic =
            new BasicRemoteControl(new Television());
        BasicRemoteControl speakerBasic =
            new BasicRemoteControl(new SmartSpeaker());

        PresetRemoteControl tvPreset =
            new PresetRemoteControl(new Television());
        PresetRemoteControl radioPreset =
            new PresetRemoteControl(new Radio());

        tvBasic.powerOn();
        speakerBasic.volumeUp();
        tvPreset.selectPreset(7);
        radioPreset.selectPreset(3);

        // Không biên dịch: SmartSpeaker không triển khai TunableDevice.
        // new PresetRemoteControl(new SmartSpeaker());
    }
}
```

`BasicRemoteControl` chỉ yêu cầu `Device`, vì vậy có thể điều khiển TV, radio hoặc smart speaker. `PresetRemoteControl` yêu cầu `TunableDevice`; constructor của nó không nhận `SmartSpeaker`. Sự không tương thích được phát hiện tại thời điểm biên dịch thay vì đợi đến lúc người dùng bấm nút chọn kênh.

## 7. Những câu hỏi bổ sung cần làm rõ

Ma trận tương thích là điểm khởi đầu. Một hệ thống thực tế còn cần xác định cách các lệnh hoạt động trong những điều kiện khác nhau.

### Thiết bị có thể kết nối hoặc mất kết nối không?

Nếu remote điều khiển thiết bị qua Bluetooth, Wi-Fi hoặc hồng ngoại, cần xác định:

- Thiết bị có được ghép đôi trước khi điều khiển không?
- Lệnh được gửi khi thiết bị ngoại tuyến sẽ bị từ chối, lưu hàng đợi hay thử lại?
- Có cần xác nhận thiết bị đã thực hiện lệnh không?
- Timeout và retry thuộc implementation của thiết bị hay chính sách nghiệp vụ?
- Trạng thái kết nối được báo về remote theo một hợp đồng chung nào?

Chi tiết giao thức và kết nối thuộc concrete implementor. Trạng thái mà người dùng cần hiểu, chẳng hạn “thiết bị chưa kết nối”, có thể được biểu diễn qua kết quả hoặc lỗi của hợp đồng.

### Thiết bị có giới hạn khác nhau không?

TV có thể điều chỉnh âm lượng từ 0 đến 100, radio từ 0 đến 30 và loa thông minh từ 0 đến 20. Remote gửi một lệnh tăng âm lượng; thiết bị chịu trách nhiệm áp dụng giới hạn thực tế. Nếu ứng dụng muốn hiển thị một thang âm lượng chuẩn hóa, cần định nghĩa rõ quy tắc chuyển đổi giữa giá trị logic và mức riêng của thiết bị.

Tương tự, danh sách preset có thể khác nhau theo thiết bị. Remote không nên giả định mọi thiết bị đều có cùng số kênh hoặc cùng chỉ số preset. Nếu giao diện cần hiển thị danh sách, hãy bổ sung hợp đồng truy vấn khả năng hoặc trạng thái thiết bị.

### Có cần đổi thiết bị sau khi tạo remote không?

Nếu remote gắn cố định với một thiết bị trong suốt vòng đời, constructor injection với trường `final` là đơn giản và dễ kiểm thử. Nếu người dùng có thể chuyển từ TV sang radio, yêu cầu cần nói rõ thời điểm và cách đổi thiết bị, cách xử lý lệnh đang chạy và trạng thái của remote. Có thể tạo remote mới cho thiết bị mới hoặc thiết kế thao tác kết nối lại có kiểm soát. Không nên thêm setter thay đổi tham chiếu chỉ vì có thể.

### Nhiều remote có thể điều khiển cùng một thiết bị không?

Nếu remote vật lý và ứng dụng điện thoại cùng điều khiển TV, chúng có thể cùng gửi lệnh đến một concrete device. Cần làm rõ thứ tự lệnh, xử lý đồng thời, trạng thái thiết bị được đồng bộ ra sao và điều gì xảy ra khi hai remote gửi lệnh xung đột. Đây là yêu cầu về điều phối và trạng thái thiết bị; không nên giải quyết bằng cách tạo một lớp kết hợp cho từng cặp remote và TV.

## 8. Chọn cách mô hình hóa các remote và thiết bị

Không phải mọi khác biệt đều nên trở thành một lớp con hoặc interface mới. Hãy phân biệt:

| Khác biệt | Cách xem xét |
|---|---|
| Remote cơ bản và remote có thêm thao tác chọn preset | Có thể là các refined abstraction vì tập lệnh cấp cao khác nhau. |
| TV, radio và smart speaker | Concrete implementor vì chúng thực hiện lệnh trên thiết bị khác nhau. |
| Nút bấm, màn hình cảm ứng, giọng nói | Có thể là lớp nhập lệnh hoặc giao diện người dùng riêng; không tự động là chiều Bridge. |
| Màu vỏ remote hoặc bố cục nút | Thường là dữ liệu hoặc cấu hình giao diện. |
| Thiết bị có hỗ trợ chọn preset hay không | Khả năng của implementor, nên thể hiện bằng hợp đồng phù hợp. |
| Địa chỉ IP hoặc mã ghép đôi | Cấu hình kết nối của concrete implementor. |

Nếu remote có nhiều thuật toán diễn giải cùng một lệnh, Strategy có thể phù hợp cho phần xử lý lệnh đó. Nếu API của một thiết bị cũ không khớp với `Device`, Adapter có thể chuyển đổi API. Bridge vẫn giải quyết bài toán hai hệ phân cấp biến thể: loại điều khiển và loại thiết bị.

## 9. Kiểm thử theo ma trận tương thích

Các bài kiểm thử nên xuất phát từ yêu cầu và ma trận, không chỉ từ danh sách lớp.

1. **Kiểm thử hợp đồng `Device`:** xác minh từng thiết bị bật/tắt và điều chỉnh âm lượng theo giới hạn của nó.
2. **Kiểm thử hợp đồng `TunableDevice`:** xác minh TV và radio xử lý preset; không yêu cầu smart speaker triển khai khả năng này.
3. **Kiểm thử remote:** dùng fake device để kiểm tra basic remote ủy quyền đúng lệnh và preset remote gửi đúng số preset.
4. **Kiểm thử cặp hợp lệ:** basic remote với cả ba thiết bị; preset remote với TV và radio.
5. **Kiểm thử cặp không hợp lệ:** xác nhận preset remote không thể được khởi tạo bằng smart speaker trong thiết kế kiểu tĩnh.
6. **Kiểm thử lỗi kết nối:** thiết bị ngoại tuyến, timeout, lệnh bị từ chối và phản hồi đến muộn.
7. **Kiểm thử trạng thái đồng thời:** nhiều remote gửi lệnh đến cùng thiết bị nếu yêu cầu sản phẩm cho phép.

Nếu một thiết bị mới được thêm, hãy chạy lại bộ kiểm thử hợp đồng cho khả năng mà nó triển khai. Nếu một remote mới được thêm, kiểm thử nó với mọi nhóm khả năng tương thích đã công bố.

## 10. Khi nào Bridge phù hợp?

Bridge là lựa chọn đáng cân nhắc khi:

- Có nhiều loại remote với hành vi cấp cao khác nhau.
- Có nhiều loại thiết bị với cách thực hiện lệnh riêng.
- Hai nhóm có thể được phát triển, thay thế và kiểm thử độc lập.
- Nhiều cặp remote/device có ý nghĩa trong sản phẩm.
- Một hoặc nhiều interface capability có thể diễn tả rõ thao tác chung và thao tác tùy chọn.

Nếu chỉ có một remote điều khiển một TV cố định, Bridge có thể là cấu trúc dư thừa. Nếu chỉ cần thay thuật toán nhận dạng giọng nói, Strategy có thể phù hợp cho phần đó. Nếu cần thích nghi API của một TV cũ, Adapter có thể được dùng phía sau interface thiết bị. Các mẫu có thể phối hợp khi hệ thống có nhiều lý do thay đổi.

## 11. Quy trình phân tích trước khi triển khai

Khi nhận yêu cầu hỗ trợ nhiều loại remote và thiết bị, hãy làm lần lượt:

1. Liệt kê các thao tác người dùng cần thực hiện và nhóm chúng thành các loại remote có ý nghĩa.
2. Liệt kê thiết bị và các khả năng thực sự mà mỗi thiết bị hỗ trợ.
3. Tạo ma trận tương thích, đánh dấu cặp hợp lệ và không hợp lệ.
4. Xác định các thao tác chung và tách các khả năng tùy chọn thành hợp đồng nhỏ hơn.
5. Phân định thao tác cấp cao của remote với chi tiết thực thi lệnh của thiết bị.
6. Làm rõ kết nối, trạng thái, giới hạn, timeout, lỗi và nhu cầu đổi thiết bị.
7. Chọn abstraction, implementor và cách lắp ghép; bảo đảm lớp cấp cao phụ thuộc interface.
8. Thử thêm một remote và một thiết bị mới để đánh giá phần mã phải sửa.
9. Xây dựng kiểm thử hợp đồng và kiểm thử các tổ hợp theo ma trận.

## 12. Tự kiểm tra

**Tình huống A:** Một basic remote có thể điều khiển TV, radio và smart speaker. Preset remote chỉ điều khiển TV và radio. Có cần tạo `BasicRemoteForTV`, `BasicRemoteForRadio` và `BasicRemoteForSpeaker` không?

**Gợi ý trả lời:** Không. Basic remote phụ thuộc vào hợp đồng `Device` chung. Mỗi concrete device hiện thực hợp đồng đó; composition kết hợp chúng khi khởi tạo.

**Tình huống B:** Smart speaker không hỗ trợ chọn kênh. Có nên triển khai `selectPreset()` bằng phương thức rỗng để thỏa mãn interface `Device` không?

**Gợi ý trả lời:** Không. Tách `TunableDevice` khỏi `Device` để chỉ TV và radio triển khai khả năng chọn preset. Preset remote yêu cầu `TunableDevice` ngay từ constructor.

**Tình huống C:** Một ứng dụng điện thoại và một remote vật lý gửi cùng lệnh đến TV. Đây có phải hai chiều biến thể của Bridge không?

**Gợi ý trả lời:** Chưa chắc. Chúng có thể chỉ là hai phương thức nhập lệnh ở lớp giao diện. Nếu cả hai tạo ra cùng lệnh điều khiển cấp cao, có thể chuyển chúng về cùng abstraction và dùng chung implementor TV.

**Tình huống D:** Khi thêm một loại TV mới, lớp `PresetRemoteControl` phải thay đổi để gọi API riêng của nhà sản xuất. Dấu hiệu nào đang bị vi phạm?

**Gợi ý trả lời:** Remote đang phụ thuộc chi tiết concrete device thay vì hợp đồng `TunableDevice`. Hãy đặt phần chuyển đổi API nhà sản xuất vào concrete implementor hoặc Adapter triển khai hợp đồng đó.

Trước khi chọn Bridge, hãy mô tả được các loại điều khiển, khả năng của từng thiết bị và ma trận tương thích giữa chúng. Khi hợp đồng phản ánh đúng những thao tác chung và tùy chọn, hai chiều có thể phát triển độc lập mà không tạo một lớp riêng cho mỗi cặp remote/device.
