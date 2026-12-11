# Quy định tiền điều kiện, hậu điều kiện và các bất biến chung

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao Implementor cần một hợp đồng hành vi bên cạnh chữ ký phương thức.
- Xác định tiền điều kiện, hậu điều kiện và bất biến mà mọi Concrete Implementor phải tuân thủ.
- Thiết kế hợp đồng để các triển khai có thể thay thế cho nhau mà không làm thay đổi cách Abstraction hoạt động.
- Nhận diện việc triển khai siết chặt tiền điều kiện, làm yếu hậu điều kiện hoặc phá vỡ bất biến chung.
- Viết bộ kiểm thử hợp đồng có thể chạy trên nhiều Concrete Implementor.

## Hợp đồng Implementor là gì?

Trong Bridge, Abstraction gọi các thao tác thông qua một kiểu Implementor. Interface hoặc abstract class cho biết phương thức nào tồn tại, nhưng chữ ký phương thức chưa mô tả đầy đủ hành vi mà bên gọi được quyền kỳ vọng.

Ví dụ, interface `Device` có thể khai báo `setVolume(int level)`. Chỉ nhìn chữ ký này, người đọc chưa biết mức âm lượng hợp lệ là bao nhiêu, gọi phương thức khi thiết bị đang tắt có được phép không, giá trị nào được lưu sau khi gọi thành công, hay thao tác này có làm bật thiết bị hay không. Nếu mỗi Concrete Implementor tự diễn giải khác nhau, Abstraction sẽ hoạt động không nhất quán tùy backend hoặc thiết bị được ghép vào.

Hợp đồng Implementor quy định ngữ nghĩa chung mà mọi triển khai phải cung cấp. Hợp đồng bao gồm:

- **Tiền điều kiện (precondition):** điều kiện đầu vào hoặc trạng thái phải đúng trước khi gọi thao tác.
- **Hậu điều kiện (postcondition):** điều mà thao tác cam kết sau khi hoàn tất bình thường.
- **Bất biến (invariant):** quy tắc trạng thái phải luôn được duy trì ở những thời điểm mà hợp đồng quy định.
- **Điều kiện về tác động (frame condition):** phần trạng thái nào được phép thay đổi và phần nào phải được giữ nguyên.
- **Ngữ nghĩa lỗi:** loại lỗi có thể xảy ra và trạng thái được bảo đảm khi thao tác thất bại.

Các quy tắc này giúp Abstraction phụ thuộc vào hành vi ổn định thay vì phải biết chi tiết của từng Concrete Implementor.

## Tiền điều kiện: mọi triển khai phải chấp nhận đầu vào hợp lệ

Tiền điều kiện xác định phạm vi đầu vào mà bên gọi được phép cung cấp. Giả sử `Device.setVolume(level)` quy định `level` phải nằm trong khoảng từ 0 đến 100. Một lời gọi với `level = 40` là hợp lệ theo hợp đồng.

Mọi Concrete Implementor phải chấp nhận toàn bộ miền đầu vào mà hợp đồng cho phép. Một triển khai không được tự ý thu hẹp miền đó. Nếu `Television` chấp nhận mức 0–100 nhưng `Radio` chỉ chấp nhận 0–80, thì lời gọi `setVolume(90)` hợp lệ theo hợp đồng lại thất bại khi thay Television bằng Radio. Abstraction khi đó không thể thay thế một triển khai bằng triển khai khác một cách an toàn.

Một triển khai có thể chấp nhận thêm đầu vào ngoài miền chung, nhưng bên gọi không được dựa vào phần mở rộng riêng đó nếu nó không được bảo đảm trong hợp đồng. Khi cần hành vi nhất quán, nên giữ miền đầu vào chung và rõ ràng.

| Quy tắc | Đánh giá |
|---|---|
| Hợp đồng cho phép mức 0–100; mọi triển khai chấp nhận 0–100 | Đúng |
| Hợp đồng cho phép mức 0–100; một triển khai chỉ nhận 0–80 | Vi phạm: siết chặt tiền điều kiện |
| Hợp đồng cho phép mức 0–100; một triển khai cũng nhận giá trị 120 | Không phá vỡ khả năng thay thế, nhưng bên gọi không được giả định mọi triển khai đều nhận 120 |

Tiền điều kiện cũng có thể liên quan đến trạng thái đối tượng. Chẳng hạn, nếu hợp đồng quy định chỉ được gọi `setVolume` khi thiết bị đang bật, mọi triển khai phải tuân theo cùng quy tắc. Tuy nhiên, đừng thêm tiền điều kiện trạng thái nếu không thật sự cần thiết. Cho phép đặt âm lượng khi thiết bị đang tắt thường làm API dễ sử dụng hơn và giúp Abstraction ít phải kiểm tra trạng thái hơn.

## Hậu điều kiện: mọi triển khai phải bảo đảm kết quả đã hứa

Hậu điều kiện mô tả điều mà bên gọi có thể tin tưởng sau khi phương thức kết thúc bình thường. Với `setVolume(40)`, hợp đồng có thể hứa rằng khi phương thức trả về thành công, `volume()` trả về 40.

Một triển khai không được làm yếu lời hứa đó. Nếu `Radio` âm thầm làm tròn 40 thành 35, hoặc chỉ ghi nhận yêu cầu nhưng không bảo đảm mức âm lượng được cập nhật theo ngữ nghĩa đã công bố, triển khai đã vi phạm hậu điều kiện.

| Hợp đồng cam kết | Hành vi triển khai | Đánh giá |
|---|---|---|
| Gọi `setVolume(40)` thành công thì `volume()` bằng 40 | Giá trị trả về là 40 | Đúng |
| Gọi `setVolume(40)` thành công thì `volume()` bằng 40 | Giá trị trả về là 35 | Vi phạm: làm yếu hậu điều kiện |
| Gọi `powerOff()` thành công thì `isPoweredOn()` là `false` | Thiết bị vẫn báo đang bật | Vi phạm: không đạt hậu điều kiện |

Nếu phần cứng thực tế không thể biểu diễn chính xác mọi mức âm lượng, hợp đồng cần mô tả đúng khả năng chung. Có thể định nghĩa một tập mức rời rạc, hoặc để thao tác trả về mức thực tế đã áp dụng. Không nên giữ lời hứa `volume() == requestedLevel` rồi để một triển khai âm thầm trả kết quả khác.

Hậu điều kiện cũng có thể quy định một thao tác không làm thay đổi trạng thái không liên quan. Ví dụ, `setVolume` chỉ thay đổi âm lượng và không tự bật hoặc tắt thiết bị. Đây là điều kiện về tác động, nhưng rất quan trọng với Abstraction vì nó giúp kết hợp các thao tác theo cách dự đoán được.

## Bất biến chung: trạng thái luôn tuân thủ quy tắc

Bất biến là điều kiện phải luôn đúng đối với trạng thái mà hợp đồng công khai. Với `Device`, ta có thể quy định:

- Âm lượng luôn nằm trong khoảng 0–100.
- Trạng thái nguồn chỉ có hai giá trị bật hoặc tắt.
- Đọc âm lượng không làm thay đổi trạng thái nguồn hoặc âm lượng.
- Sau khi khởi tạo thành công, thiết bị có một mức âm lượng hợp lệ, ví dụ 20.

Bất biến chung phải có ý nghĩa đối với mọi Concrete Implementor. Một triển khai có thể có thêm bất biến riêng, chẳng hạn TV có trạng thái đầu vào HDMI, nhưng Abstraction không được phụ thuộc vào trạng thái riêng đó nếu nó không thuộc hợp đồng chung.

Hãy phân biệt bất biến của hợp đồng với chi tiết nội bộ. Backend có thể lưu âm lượng dưới dạng số nguyên, số thực, mã thanh ghi hoặc một cấu trúc riêng. Hợp đồng chỉ yêu cầu giá trị quan sát được nằm trong miền đã quy định. Cách biểu diễn nội bộ không cần giống nhau.

## Ví dụ Bridge bằng Java: hợp đồng cho thiết bị

Ví dụ dưới đây sử dụng hai chiều biến thể: loại điều khiển từ xa và loại thiết bị. `RemoteControl` là Abstraction, còn `Device` là Implementor. Hai thiết bị TV và Radio phải tuân theo cùng một hợp đồng hành vi.

```java
/**
 * Hợp đồng chung cho thiết bị có nguồn và âm lượng.
 *
 * Bất biến:
 * - volume() luôn nằm trong khoảng 0..100.
 * - Đối tượng mới luôn có volume hợp lệ.
 *
 * Ngữ nghĩa:
 * - powerOn() và powerOff() có thể gọi lặp lại an toàn.
 * - setVolume() được phép khi thiết bị bật hoặc tắt.
 * - setVolume() không thay đổi trạng thái nguồn.
 */
interface Device {
    /** Sau khi trả về bình thường, isPoweredOn() là true. */
    void powerOn();

    /** Sau khi trả về bình thường, isPoweredOn() là false. */
    void powerOff();

    /** Trả về trạng thái nguồn hiện tại mà không làm thay đổi trạng thái. */
    boolean isPoweredOn();

    /**
     * Tiền điều kiện: level nằm trong khoảng 0..100.
     * Hậu điều kiện khi trả về bình thường: volume() bằng level.
     * Tác động: trạng thái nguồn không thay đổi.
     * Nếu level ngoài miền hợp lệ, ném IllegalArgumentException và giữ nguyên trạng thái.
     */
    void setVolume(int level);

    /** Trả về âm lượng hiện tại trong khoảng 0..100. */
    int volume();
}

/**
 * Lớp cơ sở tùy chọn để chia sẻ cách duy trì bất biến.
 * Các Concrete Implementor vẫn cung cấp hành động đặc thù của thiết bị.
 */
abstract class BaseDevice implements Device {
    private boolean poweredOn;
    private int volume = 20;

    @Override
    public final void powerOn() {
        if (!poweredOn) {
            activateHardware();
            poweredOn = true;
        }
    }

    @Override
    public final void powerOff() {
        if (poweredOn) {
            deactivateHardware();
            poweredOn = false;
        }
    }

    @Override
    public final boolean isPoweredOn() {
        return poweredOn;
    }

    @Override
    public final void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("level phải nằm trong 0..100");
        }
        applyHardwareVolume(level);
        volume = level;
    }

    @Override
    public final int volume() {
        return volume;
    }

    protected abstract void activateHardware();
    protected abstract void deactivateHardware();
    protected abstract void applyHardwareVolume(int level);
}

final class Television extends BaseDevice {
    @Override
    protected void activateHardware() {
        System.out.println("TV bật nguồn");
    }

    @Override
    protected void deactivateHardware() {
        System.out.println("TV tắt nguồn");
    }

    @Override
    protected void applyHardwareVolume(int level) {
        System.out.println("TV đặt âm lượng " + level);
    }
}

final class Radio extends BaseDevice {
    @Override
    protected void activateHardware() {
        System.out.println("Radio bật nguồn");
    }

    @Override
    protected void deactivateHardware() {
        System.out.println("Radio tắt nguồn");
    }

    @Override
    protected void applyHardwareVolume(int level) {
        System.out.println("Radio đặt âm lượng " + level);
    }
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

    protected void setVolume(int level) {
        device.setVolume(level);
    }

    public void volumeUp() {
        int next = Math.min(100, device.volume() + 10);
        setVolume(next);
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
```

Trong ví dụ, `BaseDevice` là một cách triển khai tùy chọn để chia sẻ trạng thái và bảo vệ bất biến chung. Bridge không bắt buộc mọi Concrete Implementor phải kế thừa cùng một lớp cơ sở; chúng có thể cài đặt trực tiếp `Device` nếu cần cấu trúc khác. Điều quan trọng là hành vi quan sát được phải đáp ứng hợp đồng.

Lưu ý rằng các phương thức `activateHardware`, `deactivateHardware` và `applyHardwareVolume` trong ví dụ mô phỏng phần cứng và giả định chúng hoàn tất thành công. Trong ứng dụng thực tế, nếu thao tác phần cứng có thể thất bại, hợp đồng cần quy định trạng thái sau lỗi và Concrete Implementor phải xử lý hoặc ánh xạ lỗi theo quy tắc đó.

## Không làm thay đổi hợp đồng khi thêm triển khai

Giả sử hệ thống ban đầu chỉ có `Television`. Sau đó ta thêm `Radio`, một thiết bị IoT hoặc một thiết bị mô phỏng để kiểm thử. Việc thêm lớp mới không được làm thay đổi ý nghĩa của `Device`.

Một triển khai mới phải:

1. Chấp nhận mọi đầu vào mà hợp đồng cho phép.
2. Đáp ứng các hậu điều kiện khi thao tác hoàn tất bình thường.
3. Duy trì mọi bất biến chung trước và sau các thao tác công khai.
4. Không tạo tác động phụ trái với điều hợp đồng cam kết giữ nguyên.
5. Tuân theo quy tắc lỗi chung để Abstraction xử lý nhất quán.

Nếu một thiết bị không hỗ trợ điều chỉnh âm lượng, không nên giả vờ `setVolume` vẫn thành công rồi bỏ qua yêu cầu. Có thể tách một capability riêng như `VolumeControllable` và chỉ cung cấp chức năng điều khiển âm lượng cho thiết bị hỗ trợ nó. Cách khác là thiết kế một hợp đồng Implementor phù hợp với tập thiết bị thực sự cần dùng. Không nên để Abstraction phải dò `instanceof` từng lớp cụ thể.

## Quan hệ với nguyên tắc thay thế Liskov

Nguyên tắc thay thế Liskov (Liskov Substitution Principle – LSP) yêu cầu đối tượng của kiểu con có thể được dùng ở nơi mong đợi kiểu cha mà không phá vỡ tính đúng đắn của chương trình. Trong Bridge, cùng một ý tưởng áp dụng cho các Concrete Implementor: Abstraction có thể sử dụng bất kỳ triển khai nào tuân thủ hợp đồng Implementor.

Một triển khai vi phạm LSP nếu nó siết chặt tiền điều kiện, làm yếu hậu điều kiện hoặc phá vỡ bất biến mà bên gọi dựa vào. Chữ ký phương thức giống nhau chưa đủ để bảo đảm khả năng thay thế.

Ví dụ, nếu `RemoteControl.volumeUp()` dựa vào việc mọi thiết bị chấp nhận mức 100, thì một Radio chỉ chấp nhận tối đa 80 sẽ khiến Abstraction hoạt động khác nhau tùy đối tượng được ghép. Sửa đúng là điều chỉnh Radio để đáp ứng hợp đồng, hoặc thiết kế lại hợp đồng/capability sao cho giới hạn được biểu đạt rõ ràng và Abstraction không đưa ra giả định sai.

## Kiểm thử hợp đồng trên mọi Concrete Implementor

Một bộ kiểm thử hợp đồng (contract test) mô tả hành vi mà mọi triển khai phải đáp ứng. Cùng một bộ kiểm thử được chạy với từng Concrete Implementor. Cách này phát hiện trường hợp một backend mới có chữ ký đúng nhưng ngữ nghĩa khác với các triển khai hiện có.

Ví dụ kiểm thử với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.function.Supplier;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

class DeviceContractTest {
    static Stream<Supplier<Device>> devices() {
        return Stream.of(Television::new, Radio::new);
    }

    @ParameterizedTest
    @MethodSource("devices")
    void volumeMustStayWithinContract(Supplier<Device> factory) {
        Device device = factory.get();
        assertEquals(20, device.volume());

        device.setVolume(40);
        assertEquals(40, device.volume());
        assertFalse(device.isPoweredOn());

        device.setVolume(100);
        assertEquals(100, device.volume());
        assertFalse(device.isPoweredOn());

        assertThrows(IllegalArgumentException.class,
                () -> device.setVolume(101));
        assertEquals(100, device.volume());
    }

    @ParameterizedTest
    @MethodSource("devices")
    void powerOperationsMustBeIdempotent(Supplier<Device> factory) {
        Device device = factory.get();

        device.powerOn();
        device.powerOn();
        assertTrue(device.isPoweredOn());

        device.powerOff();
        device.powerOff();
        assertFalse(device.isPoweredOn());
    }
}
```

Bộ kiểm thử trên được chạy với cả TV và Radio. Trong dự án thực tế, có thể mở rộng factory để cung cấp thêm mọi Concrete Implementor, bao gồm fake hoặc adapter đến phần cứng thật. Nên bổ sung kiểm thử cho các trường hợp biên như 0, 100, trạng thái ban đầu, lỗi phần cứng và các tác động mà hợp đồng yêu cầu giữ nguyên.

Contract test không thay thế kiểm thử riêng cho từng backend. Nó xác minh ngữ nghĩa chung; mỗi Concrete Implementor vẫn cần kiểm thử chi tiết về giao thức, cấu hình và cách ánh xạ lỗi của chính nó.

## Cách rà soát một hợp đồng trước khi thêm backend

Trước khi viết Concrete Implementor mới, hãy trả lời các câu hỏi sau:

1. Đầu vào hợp lệ là gì? Có giới hạn giá trị, trạng thái hoặc điều kiện gọi nào không?
2. Khi trả về bình thường, bên gọi được bảo đảm điều gì?
3. Trạng thái nào phải luôn hợp lệ? Có bất biến nào được quan sát qua API công khai không?
4. Thao tác được phép thay đổi những gì, và phải giữ nguyên những gì?
5. Khi thất bại, loại lỗi nào được đưa ra và trạng thái sau lỗi được bảo đảm ra sao?
6. Có hành vi nào chỉ một số triển khai hỗ trợ không? Nếu có, nó cần capability riêng hay một hợp đồng khác?
7. Bộ contract test hiện tại có thể chạy trên triển khai mới mà không cần sửa theo tên lớp cụ thể không?

Nếu câu trả lời phụ thuộc vào việc đối tượng là TV, Radio hay một lớp backend cụ thể, hãy xem lại ranh giới abstraction. Một hợp đồng tốt cho phép mã gọi làm việc dựa trên ngữ nghĩa chung, còn chi tiết riêng được xử lý bên trong Concrete Implementor.

## Ghi nhớ

Hợp đồng Implementor xác định tiền điều kiện mà bên gọi phải đáp ứng, hậu điều kiện mà mọi triển khai phải bảo đảm, bất biến chung cần duy trì và các tác động được phép. Concrete Implementor không được siết chặt tiền điều kiện, làm yếu hậu điều kiện hoặc phá vỡ bất biến. Khi mọi triển khai tuân thủ cùng hợp đồng và cùng vượt qua bộ contract test, Abstraction có thể thay thế chúng qua composition mà không cần biết lớp cụ thể nào đang được sử dụng.
