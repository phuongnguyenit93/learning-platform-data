# Chọn implementation tại điểm lắp ráp đối tượng theo cấu hình ứng dụng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xác định composition root là nơi tạo và kết nối Abstraction với Concrete Implementor.
- Chọn implementation dựa trên cấu hình ứng dụng mà không đưa nhánh lựa chọn backend vào lớp nghiệp vụ.
- Dùng factory hoặc dependency injection để lắp ráp hai chiều biến thể của Bridge.
- Kiểm tra cấu hình thiếu, sai hoặc không tương thích ngay khi khởi tạo.
- Phân biệt thay implementation lúc khởi động với thay implementation khi ứng dụng đang chạy.

## Vì sao cần một điểm lắp ráp?

Bridge tách Abstraction và Implementor thành hai hệ độc lập, nhưng ứng dụng vẫn phải quyết định đối tượng cụ thể nào sẽ được kết nối. Chẳng hạn, một điều khiển từ xa có thể làm việc với TV hoặc Radio. Hợp đồng `Device` cho phép cả hai thiết bị được sử dụng theo cùng cách, nhưng ở đâu đó ứng dụng vẫn phải tạo `Television` hoặc `Radio` rồi truyền đối tượng đó vào `RemoteControl`.

Điểm chịu trách nhiệm tạo các đối tượng và kết nối chúng được gọi là **composition root**. Đây thường là điểm khởi động ứng dụng, cấu hình dependency injection hoặc một factory cấp ứng dụng. Nó đọc cấu hình, chọn Concrete Implementor, tạo Abstraction và đưa đối tượng đã lắp ráp vào phần nghiệp vụ.

Việc tập trung lựa chọn ở một nơi có ba lợi ích:

- Mã nghiệp vụ chỉ nhận Abstraction đã sẵn sàng sử dụng.
- Quyết định về môi trường, nhà cung cấp hoặc thiết bị được quản lý tại ranh giới khởi tạo.
- Có thể thay Concrete Implementor bằng cấu hình mà không phải sửa các lớp Abstraction.

Nếu mỗi lớp nghiệp vụ tự đọc file cấu hình rồi tự tạo `Television`, `Radio` hoặc một SDK backend, quyết định lựa chọn sẽ lan ra nhiều nơi. Bridge khi đó vẫn có interface, nhưng ứng dụng không còn quản lý được ranh giới phụ thuộc một cách tập trung.

## Cấu trúc lắp ráp

Ví dụ sử dụng hai chiều biến thể:

- Chiều Abstraction: `BasicRemoteControl` và `AdvancedRemoteControl`.
- Chiều Implementor: `Television` và `Radio`, cùng cài đặt `Device`.

Composition root đọc `device.type`, tạo thiết bị tương ứng rồi truyền nó vào kiểu điều khiển. Sơ đồ dưới đây thể hiện điểm nối đó:

```mermaid
flowchart TD
    Config[application.properties] --> Root[Composition Root]
    Root --> Factory[DeviceFactory]
    Factory --> TV[Television]
    Factory --> Radio[Radio]
    TV -. implements .-> Contract[Device]
    Radio -. implements .-> Contract
    Root --> Remote[AdvancedRemoteControl]
    Remote --> Contract
    Root --> App[ControlApplication]
    App --> Remote
```

Factory chịu trách nhiệm ánh xạ giá trị cấu hình sang lớp cụ thể. Composition root chịu trách nhiệm kết nối đối tượng cụ thể với Abstraction và chuyển Abstraction cho ứng dụng. Với dự án nhỏ, hai trách nhiệm này có thể nằm trong một lớp khởi tạo; khi hệ thống lớn hơn, có thể tách factory và cấu hình dependency injection.

## Cấu hình quyết định Concrete Implementor

Ví dụ file cấu hình:

```properties
device.type=tv
```

Khi cần dùng Radio, chỉ thay giá trị:

```properties
device.type=radio
```

Tên cấu hình nên thể hiện lựa chọn nghiệp vụ hoặc hạ tầng mà ứng dụng thực sự cần. Tránh đưa tên lớp Java đầy đủ vào file cấu hình nếu không có lý do đặc biệt. Một khóa như `device.type=radio` ổn định hơn `device.class=com.example.devices.Radio`, vì nó cho phép đổi tên hoặc sắp xếp lại package mà không làm hỏng cấu hình triển khai.

## Ví dụ Java: factory và composition root

Hợp đồng `Device` và các Concrete Implementor không biết cấu hình được đọc từ đâu. Factory chỉ nhận giá trị đã đọc và ánh xạ nó sang đối tượng phù hợp.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Locale;
import java.util.Objects;
import java.util.Properties;

// Implementor
interface Device {
    void powerOn();
    void powerOff();
    void setVolume(int level);
    int volume();
}

// Concrete Implementor A
final class Television implements Device {
    private int volume = 20;

    @Override
    public void powerOn() {
        System.out.println("TV bật");
    }

    @Override
    public void powerOff() {
        System.out.println("TV tắt");
    }

    @Override
    public void setVolume(int level) {
        checkVolume(level);
        volume = level;
        System.out.println("TV âm lượng: " + volume);
    }

    @Override
    public int volume() {
        return volume;
    }

    private void checkVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Âm lượng phải từ 0 đến 100");
        }
    }
}

// Concrete Implementor B
final class Radio implements Device {
    private int volume = 15;

    @Override
    public void powerOn() {
        System.out.println("Radio bật");
    }

    @Override
    public void powerOff() {
        System.out.println("Radio tắt");
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Âm lượng phải từ 0 đến 100");
        }
        volume = level;
        System.out.println("Radio âm lượng: " + volume);
    }

    @Override
    public int volume() {
        return volume;
    }
}

// Abstraction
abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 10));
    }

    protected void setVolume(int level) {
        device.setVolume(level);
    }
}

// Refined Abstraction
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

// Factory: ánh xạ giá trị cấu hình thành Concrete Implementor.
final class DeviceFactory {
    private DeviceFactory() {}

    static Device create(String configuredType) {
        if (configuredType == null || configuredType.trim().isEmpty()) {
            throw new IllegalArgumentException("Thiếu cấu hình device.type");
        }

        String type = configuredType.trim().toLowerCase(Locale.ROOT);
        if ("tv".equals(type)) {
            return new Television();
        }
        if ("radio".equals(type)) {
            return new Radio();
        }

        throw new IllegalArgumentException(
                "device.type không được hỗ trợ: " + configuredType);
    }
}

// Ứng dụng chỉ nhận Abstraction, không tự chọn thiết bị.
final class ControlApplication {
    private final RemoteControl remote;

    ControlApplication(RemoteControl remote) {
        this.remote = Objects.requireNonNull(remote);
    }

    void start() {
        remote.powerOn();
        remote.volumeUp();
    }
}

// Composition root: đọc cấu hình và nối hai chiều của Bridge.
public class BridgeApplication {
    public static void main(String[] args) throws IOException {
        Properties config = new Properties();
        try (InputStream input = Files.newInputStream(
                Paths.get("application.properties"))) {
            config.load(input);
        }

        Device device = DeviceFactory.create(config.getProperty("device.type"));
        RemoteControl remote = new AdvancedRemoteControl(device);
        ControlApplication application = new ControlApplication(remote);
        application.start();
    }
}
```

Trong thiết kế này, `BridgeApplication.main` là composition root. Nó đọc file cấu hình, gọi `DeviceFactory`, ghép thiết bị vào `AdvancedRemoteControl`, rồi truyền điều khiển vào `ControlApplication`. Lớp ứng dụng không biết lựa chọn `tv` hay `radio` và không có nhánh `if` để kiểm tra kiểu thiết bị.

Khi đổi `device.type` từ `tv` sang `radio`, factory trả về `Radio`. `AdvancedRemoteControl` và `ControlApplication` vẫn sử dụng cùng hợp đồng `Device`, nên không cần sửa mã của chúng. Điều kiện để thay thế thành công là cả hai Concrete Implementor tuân thủ cùng ngữ nghĩa của hợp đồng.

## Chọn cả biến thể Abstraction và Implementor

Trong ví dụ trên, kiểu điều khiển được chọn trực tiếp trong composition root. Nếu ứng dụng cần cấu hình cả hai chiều, có thể tạo thêm một factory cho Refined Abstraction:

```java
final class RemoteControlFactory {
    private RemoteControlFactory() {}

    static RemoteControl create(String configuredType, Device device) {
        if (configuredType == null || configuredType.trim().isEmpty()) {
            throw new IllegalArgumentException("Thiếu cấu hình remote.type");
        }

        String type = configuredType.trim().toLowerCase(Locale.ROOT);
        if ("basic".equals(type)) {
            return new BasicRemoteControl(device);
        }
        if ("advanced".equals(type)) {
            return new AdvancedRemoteControl(device);
        }

        throw new IllegalArgumentException(
                "remote.type không được hỗ trợ: " + configuredType);
    }
}
```

Khi đó file cấu hình có thể khai báo:

```properties
device.type=radio
remote.type=advanced
```

Composition root tạo hai chiều riêng biệt:

```java
Device device = DeviceFactory.create(config.getProperty("device.type"));
RemoteControl remote = RemoteControlFactory.create(
        config.getProperty("remote.type"), device);
ControlApplication application = new ControlApplication(remote);
```

Factory của Abstraction nhận một `Device` đã được tạo. Nó không tự đọc cấu hình thiết bị hoặc tạo `Television`/`Radio`. Cách phân chia này giữ mỗi factory tập trung vào một chiều biến thể và để composition root chịu trách nhiệm nối chúng.

Nếu một tính năng chỉ có ở `AdvancedRemoteControl`, client cần tính năng đó nên nhận kiểu hoặc capability tương ứng. Không nên ép mọi điều khiển cơ bản cung cấp phương thức `mute()` giả không có tác dụng chỉ để đơn giản hóa factory.

## Dùng dependency injection container

Trong ứng dụng lớn, composition root có thể được quản lý bởi một dependency injection (DI) container. Container đọc cấu hình, khởi tạo Concrete Implementor, rồi inject nó vào Abstraction qua constructor.

Luồng khởi tạo vẫn giống ví dụ thủ công:

1. Đọc cấu hình môi trường hoặc file cấu hình.
2. Chọn binding cho `Device`, chẳng hạn `Television` hoặc `Radio`.
3. Khởi tạo `RemoteControl` với đối tượng `Device` đã chọn.
4. Inject `RemoteControl` vào các lớp ứng dụng cần sử dụng.

DI container giúp quản lý vòng đời và dependency phức tạp, nhưng không thay đổi vai trò của Bridge. `RemoteControl` vẫn phụ thuộc vào `Device`; container chỉ tự động hóa việc tạo và nối đối tượng. Với ứng dụng nhỏ, factory và constructor injection thủ công thường đủ rõ ràng.

Tránh để Abstraction tự gọi service locator hoặc truy vấn container toàn cục để tìm `Device`. Cách đó che giấu dependency, khiến việc kiểm thử và thay thế implementation khó hơn. Hãy truyền dependency qua constructor để thể hiện rõ đối tượng cần gì.

## Kiểm tra cấu hình trước khi đưa ứng dụng vào hoạt động

Lựa chọn implementation theo cấu hình cần có quy tắc lỗi rõ ràng:

- **Thiếu khóa cấu hình:** báo lỗi ngay khi khởi tạo với tên khóa còn thiếu.
- **Giá trị không hợp lệ:** từ chối giá trị không nhận diện được, thay vì âm thầm chọn một backend mặc định không mong muốn.
- **Cấu hình không tương thích:** xác minh Concrete Implementor hỗ trợ các thao tác mà Abstraction cần.
- **Thiếu dependency bên ngoài:** nếu backend cần SDK, thông tin xác thực hoặc kết nối, xác minh dependency đó khi tạo hoặc kiểm tra trạng thái sẵn sàng.
- **Không để lộ bí mật:** không ghi mật khẩu, token hoặc chuỗi kết nối chứa thông tin xác thực vào log lỗi.

Giá trị mặc định có thể hữu ích, nhưng phải là quyết định có chủ ý. Ví dụ, ứng dụng desktop có thể mặc định dùng thiết bị mô phỏng khi không có cấu hình phần cứng. Một dịch vụ production có thể cần từ chối khởi động nếu thiếu `device.type`. Hành vi mặc định phải phù hợp môi trường và được ghi rõ trong cấu hình hoặc tài liệu triển khai.

Nên xác thực cấu hình ở thời điểm khởi động để ứng dụng thất bại sớm. Nếu cấu hình chỉ được kiểm tra khi người dùng lần đầu gọi `powerOn()`, lỗi triển khai có thể xuất hiện muộn trong một luồng nghiệp vụ đang chạy.

## Vòng đời và phạm vi của implementation

Composition root cũng cần quyết định đối tượng Concrete Implementor sống trong bao lâu. Không phải mọi implementation đều nên được tạo mới cho từng lời gọi.

| Phạm vi | Khi phù hợp | Điểm cần xem xét |
|---|---|---|
| Application singleton | Backend không giữ trạng thái theo người dùng và có thể chia sẻ an toàn | An toàn luồng, quản lý kết nối và đóng tài nguyên khi ứng dụng dừng |
| Per session hoặc per user | Backend chứa trạng thái riêng của một phiên hoặc người dùng | Không chia sẻ trạng thái giữa các người dùng |
| Per operation | Implementation nhẹ, không trạng thái hoặc cần cấu hình riêng cho từng thao tác | Chi phí khởi tạo và khả năng tái sử dụng |

Nếu `Device` đại diện một thiết bị vật lý có kết nối đang mở, việc tạo nhiều instance có thể mở nhiều kết nối tới cùng thiết bị. Nếu đối tượng lưu âm lượng hoặc trạng thái nguồn, chia sẻ cùng instance giữa các phiên có thể làm các phiên ảnh hưởng lẫn nhau. Hãy chọn scope theo quyền sở hữu tài nguyên và ngữ nghĩa trạng thái.

Khi backend cần được đóng, composition root hoặc container phải sở hữu vòng đời và gọi thao tác giải phóng phù hợp, chẳng hạn `close()`. Không nên để Abstraction đóng một dependency mà nó không sở hữu nếu vòng đời được quản lý ở cấp ứng dụng.

## Thay implementation khi ứng dụng đang chạy

Đổi cấu hình rồi khởi động lại là cách thay thế đơn giản và dễ dự đoán. Nếu yêu cầu nghiệp vụ cần chuyển backend khi ứng dụng đang chạy, chỉ thay một tham chiếu là chưa đủ trong mọi trường hợp.

Trước khi hỗ trợ thay nóng, cần trả lời:

- Đối tượng mới được khởi tạo và kiểm tra sẵn sàng trước khi nhận lưu lượng chưa?
- Những lời gọi đang chạy trên implementation cũ có được phép hoàn tất không?
- Trạng thái như âm lượng, nguồn đang bật hoặc phiên kết nối được giữ, chuyển giao hay khởi tạo lại như thế nào?
- Ai đóng implementation cũ và thời điểm nào an toàn để đóng?
- Nếu khởi tạo implementation mới thất bại, ứng dụng tiếp tục dùng implementation cũ hay dừng hoạt động?

Một cách triển khai có kiểm soát là tạo và kiểm tra implementation mới trước, sau đó hoán đổi tham chiếu qua một cơ chế đồng bộ phù hợp, rồi giải phóng implementation cũ khi không còn lời gọi sử dụng nó. Nếu trạng thái cần được chuyển giao, hãy mô hình hóa thao tác chuyển trạng thái rõ ràng trong một hợp đồng hoặc dịch vụ điều phối riêng. Bridge cung cấp ranh giới để thay implementation; nó không tự giải quyết đồng bộ luồng, tính liên tục của trạng thái hoặc vòng đời tài nguyên.

## Kiểm thử wiring và thay thế

Nên kiểm tra ba phần riêng biệt:

1. **Kiểm thử factory:** với `tv`, factory trả về một `Television`; với `radio`, trả về một `Radio`; với giá trị thiếu hoặc không hỗ trợ, factory báo lỗi rõ ràng.
2. **Kiểm thử Abstraction:** truyền một fake `Device` vào `RemoteControl` và xác minh các thao tác được ủy quyền đúng. Kiểm thử này không cần đọc file cấu hình.
3. **Kiểm thử composition root:** cung cấp bộ cấu hình thử nghiệm, khởi tạo ứng dụng và xác minh đúng cặp đối tượng được lắp ráp.

Một phép kiểm tra tích hợp hữu ích là chạy cùng một hành vi điều khiển với TV và Radio. Nếu `AdvancedRemoteControl` có thể bật, tăng âm lượng và tắt tiếng cả hai thiết bị theo hợp đồng, hai chiều đã được kết nối đúng.

Không nên để bài kiểm thử của `RemoteControl` phụ thuộc vào file `application.properties` thật. Truyền `Device` giả qua constructor giúp kiểm thử logic điều khiển độc lập với cấu hình môi trường. Factory và composition root có bài kiểm thử riêng cho trách nhiệm lựa chọn và lắp ráp.

## Ghi nhớ

Composition root là nơi đọc cấu hình, chọn Concrete Implementor, tạo Abstraction và kết nối chúng bằng composition. Factory hoặc DI container có thể hỗ trợ việc ánh xạ cấu hình và quản lý vòng đời. Abstraction chỉ cần nhận hợp đồng Implementor qua constructor; nó không cần biết file cấu hình, container hay tên lớp cụ thể. Thay implementation lúc khởi động thường chỉ cần đổi binding. Thay nóng khi đang chạy cần thêm quy tắc về trạng thái, đồng bộ và giải phóng tài nguyên.
