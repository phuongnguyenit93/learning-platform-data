# Nhận diện tình huống cần Adapter nhưng chưa cần hai hệ phân cấp của Bridge

## Vấn đề: interface không tương thích không đồng nghĩa cần Bridge

Khi tích hợp một thư viện cũ hoặc dịch vụ của nhà cung cấp, client có thể cần một interface khác với interface mà thành phần hiện có cung cấp. Ví dụ, ứng dụng cần đọc nhiệt độ theo độ C nhưng thư viện cảm biến cũ chỉ trả về độ F. Đây là vấn đề **không tương thích interface**. Một lớp Adapter có thể bọc thư viện cũ, chuyển đổi lời gọi và dữ liệu về hợp đồng mà client mong đợi.

Trong tình huống này, thường chưa cần mẫu **Bridge**. Bridge giải quyết một bài toán cấu trúc khác: có hai chiều biến thể cần phát triển độc lập, một phía abstraction và một phía implementation. Nếu chỉ có một abstraction ổn định và cần kết nối nó với một API không tương thích, việc tạo thêm hai hệ phân cấp có thể làm thiết kế phức tạp hơn yêu cầu.

Hãy phân biệt câu hỏi thiết kế:

- **Adapter:** “Làm thế nào để dùng thành phần hiện có qua interface mà client mong đợi?”
- **Bridge:** “Làm thế nào để hai chiều biến thể của abstraction và implementation có thể mở rộng độc lập?”

Adapter có thể dùng composition và delegation giống Bridge, nhưng việc cùng sử dụng composition không khiến hai mẫu có cùng ý định. Quyết định dựa trên vấn đề cần giải quyết và số chiều biến thể thực sự tồn tại.

Sau bài học, bạn có thể:

- Nhận diện dấu hiệu một API cũ không tương thích với interface client cần.
- Dùng Adapter để chuyển đổi interface, đơn vị dữ liệu hoặc quy ước gọi.
- Giải thích vì sao một client ổn định với một điểm tích hợp không cần hai hệ phân cấp của Bridge.
- Nhận biết khi số loại abstraction và backend tăng đến mức Bridge trở nên hữu ích.
- Kết hợp Adapter và Bridge khi hệ thống vừa cần chuyển đổi API cũ vừa cần tách hai chiều biến thể.

## Tình huống phù hợp với Adapter

Giả sử ứng dụng dự báo thời tiết có interface `TemperatureReader` trả nhiệt độ theo độ C. Một thư viện cảm biến cũ cung cấp lớp `LegacyThermometer` với phương thức `readFahrenheit()`. Client không thể gọi thư viện cũ trực tiếp vì:

- Tên và ý nghĩa phương thức khác với hợp đồng mà ứng dụng sử dụng.
- Đơn vị đo khác nhau.
- Lớp thư viện thuộc bên thứ ba nên ứng dụng không thể sửa mã nguồn.

Ta cần một lớp chuyển đổi:

| Thành phần | Vai trò | Trách nhiệm |
| --- | --- | --- |
| `TemperatureReader` | Target interface | Hợp đồng mà ứng dụng mong đợi: đọc độ C. |
| `LegacyThermometer` | Adaptee | API có sẵn: đọc độ F. |
| `FahrenheitThermometerAdapter` | Adapter | Gọi API cũ, chuyển Fahrenheit sang Celsius và trả theo hợp đồng đích. |
| `WeatherDashboard` | Client | Chỉ sử dụng `TemperatureReader`. |

Chỉ có một nhu cầu chính: làm cho một API hiện có phù hợp với hợp đồng client. Không có nhiều loại abstraction độc lập cần mở rộng, cũng chưa có một họ backend đa dạng được quản lý như một chiều biến thể riêng. Adapter là đủ.

## Java: dùng object Adapter để bọc API cũ

Trong Java, object Adapter thường dùng composition: adapter giữ tham chiếu đến adaptee và delegate lời gọi sau khi chuyển đổi dữ liệu.

```java
import java.util.Objects;

public class AdapterWithoutBridgeExample {
    // Target: interface mà ứng dụng muốn sử dụng.
    interface TemperatureReader {
        double readCelsius();
    }

    // Adaptee: thư viện cũ, không thể hoặc không nên sửa.
    static final class LegacyThermometer {
        private final double currentFahrenheit;

        LegacyThermometer(double currentFahrenheit) {
            this.currentFahrenheit = currentFahrenheit;
        }

        public double readFahrenheit() {
            return currentFahrenheit;
        }
    }

    // Adapter: chuyển API và đơn vị đo của adaptee sang Target.
    static final class FahrenheitThermometerAdapter
            implements TemperatureReader {
        private final LegacyThermometer adaptee;

        FahrenheitThermometerAdapter(LegacyThermometer adaptee) {
            this.adaptee = Objects.requireNonNull(adaptee, "adaptee");
        }

        @Override
        public double readCelsius() {
            double fahrenheit = adaptee.readFahrenheit();
            return (fahrenheit - 32.0) * 5.0 / 9.0;
        }
    }

    // Client chỉ phụ thuộc Target, không biết thư viện cũ.
    static final class WeatherDashboard {
        private final TemperatureReader temperatureReader;

        WeatherDashboard(TemperatureReader temperatureReader) {
            this.temperatureReader = Objects.requireNonNull(temperatureReader);
        }

        public void showCurrentTemperature() {
            System.out.printf(
                    "Current temperature: %.1f C%n",
                    temperatureReader.readCelsius());
        }
    }

    public static void main(String[] args) {
        LegacyThermometer legacySensor = new LegacyThermometer(77.0);
        TemperatureReader adapter =
                new FahrenheitThermometerAdapter(legacySensor);

        WeatherDashboard dashboard = new WeatherDashboard(adapter);
        dashboard.showCurrentTemperature();
    }
}
```

Kết quả là `25.0 C`. `WeatherDashboard` không biết Fahrenheit tồn tại. Nó chỉ gọi `readCelsius()` theo hợp đồng `TemperatureReader`. Adapter giữ trách nhiệm hiểu API cũ và chuyển đổi đơn vị.

Đây là một Adapter vì `FahrenheitThermometerAdapter` chuyển đổi một interface có sẵn sang interface mà client cần. Không cần `AbstractDashboard`, `RefinedDashboard`, `AbstractSensor` hoặc các hệ phân cấp song song chỉ để thực hiện việc chuyển đổi.

## Đọc luồng gọi và trách nhiệm

```mermaid
sequenceDiagram
    participant C as WeatherDashboard
    participant A as FahrenheitThermometerAdapter
    participant L as LegacyThermometer
    C->>A: readCelsius()
    A->>L: readFahrenheit()
    L-->>A: 77.0 F
    A->>A: Convert to Celsius
    A-->>C: 25.0 C
```

Luồng gọi chỉ có một đường chuyển đổi:

1. Client gọi phương thức theo target interface.
2. Adapter gọi adaptee bằng API gốc.
3. Adapter chuyển đổi đơn vị hoặc cấu trúc dữ liệu.
4. Adapter trả kết quả theo hợp đồng target.

Client không cần biết adaptee được tạo từ thư viện nào. Adapter có thể được thay thế bằng một lớp khác triển khai `TemperatureReader` nếu sau này cảm biến mới đã trả độ C trực tiếp.

## Dấu hiệu chưa cần Bridge

Các dấu hiệu sau thường cho thấy Adapter đơn lẻ là lựa chọn phù hợp:

- Có một interface đích tương đối ổn định mà client đã sử dụng.
- Vấn đề tập trung ở một API cũ hoặc một nhóm API không tương thích cần được chuyển đổi.
- Adapter chủ yếu đổi tên phương thức, thứ tự tham số, đơn vị đo, kiểu dữ liệu hoặc quy ước lỗi.
- Không có nhiều loại abstraction với chính sách riêng cần được mở rộng độc lập.
- Không có một họ implementation cần được kết hợp với nhiều loại abstraction.
- Khi thêm một API cũ khác, chỉ cần thêm một Adapter tương ứng; client vẫn dùng cùng target interface.

Ví dụ thực tế:

| Nhu cầu | Adapter thường đủ vì |
| --- | --- |
| Bọc thư viện logging cũ để triển khai `ApplicationLogger` | Chỉ cần chuyển phương thức và cấp độ log. |
| Chuyển API ngày giờ trả timestamp sang interface dùng `Instant` | Vấn đề là chuyển đổi kiểu và đơn vị thời gian. |
| Tích hợp SDK thanh toán cũ vào `PaymentGateway` của ứng dụng | Adapter chuyển request/response và mã lỗi sang hợp đồng nội bộ. |
| Bọc thư viện lưu trữ chỉ hỗ trợ callback để cung cấp interface đồng bộ hoặc bất đồng bộ theo yêu cầu | Adapter điều phối cách gọi và chuyển kết quả theo hợp đồng client. |
| Tích hợp cảm biến Fahrenheit vào ứng dụng dùng Celsius | Adapter chuyển đổi đơn vị và interface. |

Một hệ thống có thể có nhiều Adapter mà vẫn chưa cần Bridge. Số lượng Adapter không tự động chứng minh có hai chiều biến thể độc lập. Cần xem các loại abstraction có thực sự thay đổi độc lập với các backend hay không.

## Khi nào Bridge bắt đầu có giá trị?

Bridge trở nên hữu ích khi yêu cầu đã vượt khỏi một điểm chuyển đổi interface. Ví dụ, ứng dụng thiết bị phát triển thành nền tảng điều khiển:

- Có nhiều loại abstraction: `BasicRemote`, `AdvancedRemote`, `VoiceRemote`.
- Có nhiều loại implementation: TV, Radio, Projector, thiết bị nhà thông minh.
- Mỗi phía có thể được mở rộng vì lý do riêng.
- Mỗi loại remote cần hoạt động với nhiều thiết bị tương thích.

Lúc này, chỉ tạo một Adapter cho mỗi thiết bị có thể vẫn để lại vấn đề ghép các loại remote với từng loại thiết bị. Bridge tách hai chiều thành hai hệ phân cấp và kết nối chúng bằng một implementor reference.

| Câu hỏi | Adapter | Bridge |
| --- | --- | --- |
| Vấn đề chính | Interface hiện có không phù hợp với interface client cần | Hai chiều biến thể cần phát triển độc lập |
| Cấu trúc trọng tâm | Target, Adapter, Adaptee | Abstraction, RefinedAbstraction, Implementor, ConcreteImplementor |
| Có cần hai hệ phân cấp độc lập? | Không | Thường có, khi cả hai chiều cần mở rộng |
| Ai quyết định cách chuyển đổi? | Adapter | ConcreteImplementor hiện thực hợp đồng; abstraction sử dụng nó |
| Ví dụ | Chuyển API Fahrenheit thành Celsius | Nhiều loại màn hình điều khiển nhiều loại thiết bị |

Đừng chọn Bridge chỉ vì có một interface và một lớp triển khai. Hầu hết ứng dụng hướng interface đều có quan hệ đó. Cần có lý do rõ ràng để tách hai chiều biến thể và nhu cầu kết hợp các biến thể độc lập.

## Ví dụ mở rộng: Adapter có thể là ConcreteImplementor của Bridge

Adapter và Bridge không loại trừ nhau. Khi một hệ thống thực sự cần Bridge nhưng một backend cũ có interface không tương thích, ta có thể dùng Adapter làm concrete implementor.

Ví dụ nền tảng điều khiển có `Device` là implementor. Các remote dùng hợp đồng này. Một TV mới có API phù hợp có thể triển khai `Device` trực tiếp; một Radio cũ có API khác có thể được bọc bằng `LegacyRadioAdapter`:

```java
interface Device {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
}

// Adaptee: API cũ có tên và quy ước khác.
final class LegacyRadio {
    void enableReceiver() { /* gọi thiết bị cũ */ }
    void disableReceiver() { /* gọi thiết bị cũ */ }
    boolean receiverIsRunning() { return false; }
}

// Adapter đồng thời đóng vai ConcreteImplementor của Bridge.
final class LegacyRadioAdapter implements Device {
    private final LegacyRadio legacyRadio;

    LegacyRadioAdapter(LegacyRadio legacyRadio) {
        this.legacyRadio = java.util.Objects.requireNonNull(legacyRadio);
    }

    @Override
    public void powerOn() {
        legacyRadio.enableReceiver();
    }

    @Override
    public void powerOff() {
        legacyRadio.disableReceiver();
    }

    @Override
    public boolean isPoweredOn() {
        return legacyRadio.receiverIsRunning();
    }
}
```

Trong cấu trúc kết hợp này:

- `RemoteControl` và các refined abstraction tạo thành chiều abstraction của Bridge.
- `Device` là implementor contract.
- `LegacyRadioAdapter` chuyển API Radio cũ sang `Device`, đồng thời đóng vai concrete implementor.
- Các remote không biết Radio dùng API cũ với tên `enableReceiver()`.

Chỉ thêm Bridge khi các loại remote và thiết bị thực sự cần phát triển độc lập. Nếu ứng dụng chỉ có một client gọi `Device` và một Radio cũ cần chuyển interface, Adapter đơn lẻ vẫn đủ.

## Cách ra quyết định

Hãy lần lượt trả lời các câu hỏi:

1. **Client đã có một interface mong muốn chưa?** Nếu có, xác định phần nào của API hiện tại không tương thích với interface đó.
2. **Có cần chuyển đổi một thành phần hiện có không?** Nếu chủ yếu đổi tên, tham số, dữ liệu, đơn vị hoặc quy ước lỗi, bắt đầu bằng Adapter.
3. **Có nhiều loại abstraction với hành vi cấp cao riêng không?** Nếu không, chưa có lý do rõ ràng để tạo một hệ phân cấp abstraction.
4. **Có nhiều loại implementation cần kết hợp với nhiều abstraction không?** Nếu không, Bridge có thể là cấu trúc dư thừa.
5. **Hai chiều có lý do thay đổi độc lập không?** Nếu có, đánh giá Bridge. Nếu chỉ có một interface mismatch, Adapter thường phù hợp hơn.
6. **Adapter có thể được dùng bên trong Bridge không?** Nếu có cả nhu cầu tách hai chiều và nhu cầu tích hợp API cũ, dùng Adapter làm concrete implementor.

```mermaid
flowchart TD
    A[Client cần sử dụng một API hoặc backend] --> B{API hiện có có tương thích?}
    B -->|Có| C[Dùng trực tiếp qua interface phù hợp]
    B -->|Không| D{Chỉ cần chuyển đổi interface?}
    D -->|Có| E[Dùng Adapter]
    D -->|Không| F{Có hai chiều biến thể độc lập?}
    F -->|Không| G[Thiết kế abstraction hoặc facade phù hợp]
    F -->|Có| H[Dùng Bridge]
    H --> I{Backend cũ vẫn không tương thích?}
    I -->|Có| J[Đặt Adapter ở phía ConcreteImplementor]
    I -->|Không| K[ConcreteImplementor triển khai trực tiếp]
```

Sơ đồ là hướng dẫn phân tích, không phải quy tắc máy móc. Một hệ thống có thể có nhiều lý do thay đổi hơn hai chiều, hoặc có ràng buộc không cho phép tạo cây lớp mới. Hãy xác định nhu cầu thực tế và giữ cấu trúc đơn giản nhất đáp ứng được chúng.

## Các câu hỏi cần kiểm tra trước khi tạo Bridge

| Câu hỏi | Nếu câu trả lời là “không” |
| --- | --- |
| Có nhiều biến thể abstraction cần được mở rộng độc lập không? | Có thể chỉ cần một interface client và Adapter. |
| Có nhiều biến thể implementation có thể thay thế qua cùng hợp đồng không? | Một implementation cụ thể có thể đủ. |
| Có nhu cầu kết hợp nhiều abstraction với nhiều implementation không? | Chưa có lý do rõ ràng để tạo hai hệ phân cấp. |
| Hai chiều có lý do thay đổi khác nhau không? | Tách thành Bridge có thể tạo thêm gián tiếp không cần thiết. |
| Adapter có giải quyết trọn vẹn sự không tương thích hiện tại không? | Nếu có, dừng ở Adapter cho tới khi nhu cầu mở rộng độc lập xuất hiện. |

Không nên tạo Bridge để dự đoán một tương lai chưa có bằng chứng. Khi một chiều mới xuất hiện, có thể refactor từ Adapter hoặc cấu trúc đơn giản sang Bridge bằng cách trích xuất implementor contract và đưa tham chiếu đó vào abstraction.

## Kiểm thử Adapter và ranh giới với Bridge

Với ví dụ nhiệt kế, các kiểm thử quan trọng gồm:

1. Adapter chuyển 32°F thành 0°C.
2. Adapter chuyển 77°F thành 25°C.
3. Adapter từ chối adaptee `null` khi khởi tạo.
4. Client chỉ gọi `TemperatureReader.readCelsius()` và không phụ thuộc `LegacyThermometer`.
5. Thay Adapter bằng một implementation đọc Celsius trực tiếp mà không phải sửa `WeatherDashboard`.

Với Bridge, kiểm thử bổ sung cần chứng minh hai chiều kết hợp độc lập: cùng một refined abstraction chạy được với nhiều concrete implementor, và một concrete implementor có thể phục vụ nhiều refined abstraction tương thích. Nếu hệ thống chưa có những biến thể đó, không cần tạo bộ kiểm thử tổ hợp chỉ để chứng minh một Bridge chưa cần thiết.

## Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng Bridge cho một API cũ chỉ cần chuyển đổi | Tạo thêm lớp cơ sở và tầng gián tiếp không mang lại lợi ích | Dùng Adapter triển khai target interface. |
| Gọi trực tiếp API cũ từ nhiều client | Logic chuyển đổi bị lặp và client phụ thuộc thư viện | Đặt một Adapter tại ranh giới tích hợp. |
| Adapter chứa chính sách nghiệp vụ của client | Adapter trở thành nơi tập trung nhiều trách nhiệm | Chỉ chuyển đổi interface và biểu diễn dữ liệu; giữ chính sách ở client hoặc domain service. |
| Cho rằng có nhiều Adapter đồng nghĩa phải dùng Bridge | Số Adapter bị nhầm với số chiều biến thể | Kiểm tra có nhiều abstraction độc lập cần kết hợp với nhiều implementation không. |
| Dùng Adapter để che giấu sự khác biệt ngữ nghĩa không thể chuyển đổi an toàn | Client nhận hành vi sai dù interface trông giống nhau | Xác định giới hạn, báo lỗi không hỗ trợ hoặc điều chỉnh target contract. |
| Không xác định ai sở hữu adaptee | Có thể đóng nhầm hoặc rò rỉ tài nguyên | Quy định Adapter mượn hay sở hữu adaptee và ai đóng nó. |

## Checklist lựa chọn mẫu

- [ ] Client có một target interface rõ ràng.
- [ ] Thành phần hiện có không tương thích về tên phương thức, tham số, dữ liệu hoặc quy ước.
- [ ] Adapter có thể chuyển đổi mà không làm sai ngữ nghĩa.
- [ ] Không tạo các hệ phân cấp abstraction và implementation khi chỉ có một điểm tích hợp.
- [ ] Đã kiểm tra liệu hai chiều biến thể có thực sự cần phát triển độc lập hay không.
- [ ] Nếu cần cả hai mẫu, Adapter được đặt ở phía implementor và Bridge giữ nhiệm vụ tách hai chiều.
- [ ] Vòng đời và quyền sở hữu adaptee được quy định rõ.

Khi vấn đề chỉ là một API hiện có không phù hợp với interface client mong đợi, Adapter giải quyết trực tiếp bằng một lớp chuyển đổi. Bridge chỉ cần thiết khi abstraction và implementation đều có những biến thể cần phát triển độc lập. Phân biệt đúng hai nhu cầu giúp thiết kế giữ được khả năng mở rộng cần thiết mà không thêm các hệ phân cấp không có vai trò thực tế.
