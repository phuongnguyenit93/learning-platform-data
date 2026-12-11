# Kiểm thử hồi quy sau refactor để xác nhận hành vi quan sát được

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao refactor kế thừa sang Bridge cần bộ kiểm thử hồi quy dựa trên hành vi quan sát được.
- Ghi nhận hành vi của thiết kế cũ trước khi thay đổi cấu trúc.
- Giữ nguyên các kỳ vọng nghiệp vụ khi chuyển từ lớp kết hợp sang Abstraction và Implementor riêng.
- Viết kiểm thử JUnit 5 chạy cùng một bộ kỳ vọng trên nhiều Concrete Implementor.
- Phân biệt kiểm thử hồi quy, kiểm thử hợp đồng và kiểm thử tích hợp trong một đợt refactor Bridge.

## Refactor cấu trúc vẫn phải giữ hành vi

Bridge tách abstraction khỏi implementation để hai chiều biến thể có thể phát triển độc lập. Ví dụ, các loại điều khiển từ xa có thể thao tác trên TV hoặc Radio thông qua hợp đồng `Device`. Trước refactor, mã có thể nằm trong các lớp kết hợp như `BasicRemoteTV` và `AdvancedRemoteRadio`. Sau refactor, ta có `BasicRemote` và `AdvancedRemote` ở phía Abstraction, `Television` và `Radio` ở phía Implementor.

Mục tiêu của refactor là thay đổi cách tổ chức mã. Người sử dụng ứng dụng vẫn kỳ vọng các thao tác công khai giữ nguyên ý nghĩa: bật thiết bị thì thiết bị chuyển sang trạng thái bật; tăng âm lượng thì mức âm lượng tăng theo quy tắc đã công bố; tắt tiếng thì âm lượng về 0; tắt nguồn không tự xóa mức âm lượng đã đặt.

Kiểm thử hồi quy (regression testing) xác minh rằng các hành vi đã hoạt động trước đó vẫn đúng sau thay đổi. Với refactor Bridge, bài kiểm thử cần tập trung vào **kết quả quan sát được qua API công khai**, thay vì kiểm tra lớp nào kế thừa lớp nào hoặc phương thức nội bộ được gọi theo thứ tự nào nếu điều đó không phải cam kết nghiệp vụ.

## Xác định hành vi cần bảo toàn trước refactor

Trước khi tách lớp, hãy chạy các tình huống đại diện trên phiên bản cũ và ghi lại kết quả. Đây là kiểm thử đặc trưng (characterization test): nó mô tả hệ thống hiện đang làm gì để nhóm có cơ sở xác nhận hành vi sau refactor.

Với ví dụ điều khiển thiết bị, có thể ghi nhận hợp đồng quan sát được như sau:

| Tình huống | Kết quả kỳ vọng |
|---|---|
| Thiết bị vừa được tạo | Nguồn tắt, âm lượng ban đầu là 20 |
| Gọi `powerOn()` | `isPoweredOn()` trả về `true` |
| Gọi `powerOff()` | `isPoweredOn()` trả về `false` |
| Tăng âm lượng từ 40 | Âm lượng trở thành 50 |
| Tăng âm lượng từ 95 | Âm lượng không vượt quá 100 |
| Giảm âm lượng từ 5 | Âm lượng không thấp hơn 0 |
| Gọi `mute()` khi thiết bị đang bật | Âm lượng trở thành 0, nguồn vẫn bật |
| Tắt nguồn sau khi đặt âm lượng 35 | Nguồn tắt, âm lượng vẫn là 35 |
| Đặt âm lượng ngoài miền 0–100 | Ném lỗi đầu vào và giữ nguyên trạng thái trước lời gọi |

Các giá trị trên là hợp đồng của ví dụ. Trong dự án thực tế, hãy lấy kỳ vọng từ yêu cầu sản phẩm, tài liệu API và hành vi đã được xác nhận của phiên bản cũ. Không tự động coi một lỗi cũ hoặc hành vi ngẫu nhiên là yêu cầu cần bảo tồn; nếu sửa một lỗi nghiệp vụ trong cùng đợt, hãy ghi rõ thay đổi có chủ ý và bổ sung kiểm thử cho hành vi mới.

### Ghi nhận đúng thứ cần bảo toàn

Một bộ characterization test tốt thường kiểm tra:

- Trạng thái trả về hoặc trạng thái công khai sau thao tác.
- Giá trị đầu ra, thông báo hoặc dữ liệu được tạo.
- Tác động bên ngoài có ý nghĩa, chẳng hạn một yêu cầu được gửi đúng một lần.
- Các trường hợp biên và cách xử lý lỗi.
- Thứ tự thao tác khi thứ tự đó là một phần của giao thức hoặc nghiệp vụ.

Không nên chụp lại toàn bộ log có timestamp, mã request ngẫu nhiên hoặc chi tiết nội bộ rồi buộc phiên bản mới phải tạo chuỗi giống hệt. Hãy chuẩn hóa dữ liệu không ổn định và chỉ khẳng định phần có ý nghĩa với caller.

## Giữ API quan sát được trong khi tách hai chiều

Một cách giảm rủi ro là giữ một hợp đồng công khai mà caller đã biết, rồi thay đổi phần cài đặt bên dưới. Ví dụ, caller cần các thao tác `powerOn`, `powerOff`, `volumeUp`, `mute`, `isPoweredOn` và `volume`. Các thao tác này có thể được mô tả bằng một interface ứng dụng:

```
interface RemoteOperations {
    void powerOn();
    void powerOff();
    void volumeUp();
    void volumeDown();
    void mute();
    boolean isPoweredOn();
    int volume();
}
```

Trước refactor, các lớp điều khiển kết hợp có thể cung cấp API đó. Sau refactor, `AdvancedRemoteControl` triển khai cùng interface nhưng ủy quyền thao tác thiết bị qua `Device`. Nhờ vậy, kiểm thử hồi quy có thể chạy trên API công khai mà không cần biết cấu trúc nội bộ đã đổi như thế nào.

Không phải lúc nào cũng cần thêm interface `RemoteOperations` vào sản phẩm. Nếu API hiện tại đã rõ và có thể giữ nguyên bằng lớp Abstraction mới, hãy dùng trực tiếp API đó. Ý tưởng quan trọng là giữ một điểm quan sát ổn định để so sánh hành vi trước và sau.

## Ví dụ Java sau refactor: Bridge điều khiển thiết bị

Trong ví dụ này, `RemoteControl` chứa quy tắc chung của điều khiển; `Device` là Implementor; `Television` và `Radio` là Concrete Implementor. `AdvancedRemoteControl` bổ sung hành vi tắt tiếng.

```java
import java.util.Objects;

// Implementor: hợp đồng hành vi chung cho thiết bị.
interface Device {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
    int volume();
    void setVolume(int level);
}

// Abstraction: giữ Implementor bằng composition.
abstract class RemoteControl implements RemoteOperations {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    @Override
    public final void powerOn() {
        device.powerOn();
    }

    @Override
    public final void powerOff() {
        device.powerOff();
    }

    @Override
    public final boolean isPoweredOn() {
        return device.isPoweredOn();
    }

    @Override
    public final int volume() {
        return device.volume();
    }

    @Override
    public final void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 10));
    }

    @Override
    public final void volumeDown() {
        device.setVolume(Math.max(0, device.volume() - 10));
    }

    protected final void setVolume(int level) {
        device.setVolume(level);
    }
}

// Refined Abstraction: bổ sung thao tác tắt tiếng.
final class AdvancedRemoteControl extends RemoteControl {
    AdvancedRemoteControl(Device device) {
        super(device);
    }

    @Override
    public void mute() {
        setVolume(0);
    }
}

// Concrete Implementor: mô hình trạng thái thiết bị dùng trong ví dụ.
abstract class StatefulDevice implements Device {
    private boolean poweredOn;
    private int volume = 20;

    @Override
    public final void powerOn() {
        if (!poweredOn) {
            activate();
            poweredOn = true;
        }
    }

    @Override
    public final void powerOff() {
        if (poweredOn) {
            deactivate();
            poweredOn = false;
        }
    }

    @Override
    public final boolean isPoweredOn() {
        return poweredOn;
    }

    @Override
    public final int volume() {
        return volume;
    }

    @Override
    public final void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException(
                    "Âm lượng phải nằm trong khoảng 0 đến 100");
        }
        applyVolume(level);
        volume = level;
    }

    protected abstract void activate();
    protected abstract void deactivate();
    protected abstract void applyVolume(int level);
}

final class Television extends StatefulDevice {
    @Override
    protected void activate() {
        System.out.println("TV bật");
    }

    @Override
    protected void deactivate() {
        System.out.println("TV tắt");
    }

    @Override
    protected void applyVolume(int level) {
        System.out.println("TV đặt âm lượng " + level);
    }
}

final class Radio extends StatefulDevice {
    @Override
    protected void activate() {
        System.out.println("Radio bật");
    }

    @Override
    protected void deactivate() {
        System.out.println("Radio tắt");
    }

    @Override
    protected void applyVolume(int level) {
        System.out.println("Radio đặt âm lượng " + level);
    }
}
```

`RemoteOperations` trong đoạn mã là hợp đồng ứng dụng đã nêu ở phần trước. Trong cùng một source set, đặt interface này cùng với các lớp trên hoặc import nó từ package API hiện có.

`StatefulDevice` mô phỏng trạng thái chung để ví dụ ngắn gọn. Trong hệ thống thật, Concrete Implementor có thể gọi SDK, giao thức mạng hoặc phần cứng. Những chi tiết đó không làm thay đổi kỳ vọng công khai mà bộ kiểm thử hồi quy xác minh.

## Bộ kiểm thử hồi quy dùng chung cho nhiều thiết bị

Sau refactor, cùng một bộ kỳ vọng nên chạy trên từng Concrete Implementor được hỗ trợ. JUnit 5 `@ParameterizedTest` và `@MethodSource` cho phép cung cấp factory tạo TV và Radio cho mỗi trường hợp.

Ví dụ dưới đây kiểm tra các hành vi quan sát được qua `RemoteOperations`. Nó không khẳng định remote phải chứa trường nào, thiết bị phải kế thừa lớp nào hoặc backend phải ghi log theo định dạng cụ thể.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.stream.Stream;
import java.util.function.Supplier;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class RemoteControlRegressionTest {

    static Stream<Arguments> supportedDevices() {
        return Stream.of(
                Arguments.of("Television",
                        (Supplier<Device>) Television::new),
                Arguments.of("Radio",
                        (Supplier<Device>) Radio::new)
        );
    }

    private RemoteOperations createRemote(Supplier<Device> factory) {
        return new AdvancedRemoteControl(factory.get());
    }

    @ParameterizedTest(name = "{0}: trạng thái ban đầu và bật/tắt nguồn")
    @MethodSource("supportedDevices")
    void preservesPowerBehavior(
            String deviceName,
            Supplier<Device> factory) {

        RemoteOperations remote = createRemote(factory);

        assertFalse(remote.isPoweredOn());
        assertEquals(20, remote.volume());

        remote.powerOn();
        assertTrue(remote.isPoweredOn());

        remote.powerOff();
        assertFalse(remote.isPoweredOn());
    }

    @ParameterizedTest(name = "{0}: tăng âm lượng theo quy tắc cũ")
    @MethodSource("supportedDevices")
    void preservesVolumeIncreaseAndUpperBound(
            String deviceName,
            Supplier<Device> factory) {

        RemoteOperations remote = createRemote(factory);

        Device midrangeDevice = factory.get();
        midrangeDevice.setVolume(40);
        RemoteOperations midrangeRemote =
                new AdvancedRemoteControl(midrangeDevice);
        midrangeRemote.volumeUp();
        assertEquals(50, midrangeRemote.volume());

        remote.volumeUp();
        assertEquals(30, remote.volume());

        Device device = factory.get();
        device.setVolume(95);
        RemoteOperations boundaryRemote =
                new AdvancedRemoteControl(device);

        boundaryRemote.volumeUp();

        assertEquals(100, boundaryRemote.volume());
    }

    @ParameterizedTest(name = "{0}: giảm âm lượng không xuống dưới 0")
    @MethodSource("supportedDevices")
    void preservesVolumeDecreaseAndLowerBound(
            String deviceName,
            Supplier<Device> factory) {

        Device device = factory.get();
        device.setVolume(5);
        RemoteOperations remote = new AdvancedRemoteControl(device);

        remote.volumeDown();

        assertEquals(0, remote.volume());
    }

    @ParameterizedTest(name = "{0}: tắt tiếng không tắt nguồn")
    @MethodSource("supportedDevices")
    void mutePreservesPowerState(
            String deviceName,
            Supplier<Device> factory) {

        RemoteOperations remote = createRemote(factory);
        remote.powerOn();

        remote.mute();

        assertEquals(0, remote.volume());
        assertTrue(remote.isPoweredOn());
    }

    @ParameterizedTest(name = "{0}: tắt nguồn giữ mức âm lượng")
    @MethodSource("supportedDevices")
    void powerOffDoesNotResetVolume(
            String deviceName,
            Supplier<Device> factory) {

        Device device = factory.get();
        device.setVolume(35);
        RemoteOperations remote = new AdvancedRemoteControl(device);

        remote.powerOn();
        remote.powerOff();

        assertFalse(remote.isPoweredOn());
        assertEquals(35, remote.volume());
    }
}
```

Các bài kiểm thử trên dùng cùng kỳ vọng cho TV và Radio. Nếu một Concrete Implementor mới được thêm vào, chỉ cần đăng ký factory của nó trong `supportedDevices()` để chạy lại bộ kiểm thử chung, miễn là thiết bị đó thực sự hỗ trợ toàn bộ hợp đồng `Device`.

Mỗi lần gọi `factory.get()` tạo một thiết bị mới. Test `powerOffDoesNotResetVolume` cố ý đặt âm lượng trước khi tạo remote để xác minh thao tác tắt nguồn không làm mất trạng thái âm lượng. Trong một dự án thực tế, có thể dùng helper tạo fixture để đoạn thiết lập ngắn gọn hơn.

## Kiểm thử các trường hợp biên và lỗi

Kiểm thử hồi quy không chỉ kiểm tra luồng thành công. Những thay đổi cấu trúc có thể làm thay đổi thứ tự gọi hoặc cách lỗi được truyền lên. Hãy ghi nhận các trường hợp biên có ý nghĩa trước khi refactor và giữ chúng trong bộ kiểm thử sau refactor.

Ví dụ, hợp đồng `Device.setVolume()` từ chối giá trị ngoài miền 0–100 và không thay đổi âm lượng hiện tại nếu đầu vào sai. Có thể kiểm tra trực tiếp trên từng Concrete Implementor:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.stream.Stream;
import java.util.function.Supplier;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class DeviceContractRegressionTest {

    static Stream<Arguments> devices() {
        return Stream.of(
                Arguments.of("Television",
                        (Supplier<Device>) Television::new),
                Arguments.of("Radio",
                        (Supplier<Device>) Radio::new)
        );
    }

    @ParameterizedTest
    @MethodSource("devices")
    void invalidVolumeDoesNotChangePreviousValue(
            String deviceName,
            Supplier<Device> factory) {

        Device device = factory.get();
        device.setVolume(45);

        assertThrows(
                IllegalArgumentException.class,
                () -> device.setVolume(101));

        assertEquals(45, device.volume());
    }

    @ParameterizedTest
    @MethodSource("devices")
    void lowerAndUpperBoundsRemainValid(
            String deviceName,
            Supplier<Device> factory) {

        Device device = factory.get();

        assertDoesNotThrow(() -> device.setVolume(0));
        assertEquals(0, device.volume());

        assertDoesNotThrow(() -> device.setVolume(100));
        assertEquals(100, device.volume());
    }
}
```

Bộ kiểm thử hợp đồng này kiểm tra các Concrete Implementor trực tiếp. Nó bổ sung cho regression test của Abstraction: test Abstraction xác minh cách điều khiển sử dụng hợp đồng; contract test xác minh từng thiết bị thực hiện hợp đồng đúng.

Nếu một thao tác backend có thể thất bại do mất kết nối, cần thêm test double gây lỗi hoặc môi trường tích hợp phù hợp. Hãy ghi nhận rõ trạng thái sau lỗi mà hợp đồng bảo đảm. Không giả định rằng mọi lỗi đều để trạng thái thiết bị không thay đổi nếu phần cứng không thể bảo đảm điều đó.

## So sánh kết quả trước và sau refactor

Trong một đợt refactor, bộ kiểm thử hồi quy có thể được chạy ở hai thời điểm:

1. **Trước refactor:** chạy trên các lớp kết hợp cũ, ghi nhận kết quả và lưu các kiểm thử đặc trưng.
2. **Sau refactor:** chạy lại cùng kỳ vọng trên các lớp Bridge mới và các cặp biến thể được hỗ trợ.

Có thể tổng hợp kết quả theo bảng:

| Hành vi | Phiên bản cũ | Phiên bản Bridge | Đạt hồi quy khi |
|---|---|---|---|
| Bật thiết bị | `isPoweredOn() = true` | `isPoweredOn() = true` | Trạng thái công khai giống nhau |
| Tắt thiết bị | `isPoweredOn() = false` | `isPoweredOn() = false` | Trạng thái công khai giống nhau |
| Tăng âm lượng từ 40 | 50 | 50 | Giá trị cuối giống nhau |
| Tăng âm lượng từ 95 | 100 | 100 | Không vượt giới hạn |
| Tắt tiếng | 0, nguồn giữ nguyên | 0, nguồn giữ nguyên | Âm lượng và nguồn đúng như kỳ vọng |
| Tắt nguồn khi âm lượng 35 | Âm lượng vẫn 35 | Âm lượng vẫn 35 | Không làm mất trạng thái không liên quan |

Nếu một kết quả khác nhau, đừng vội sửa assertion để làm test xanh. Trước tiên xác định khác biệt đó là lỗi do refactor hay một thay đổi nghiệp vụ đã được phê duyệt. Nếu là lỗi, sửa implementation; nếu là thay đổi có chủ ý, cập nhật đặc tả và kỳ vọng kiểm thử trong cùng một thay đổi được review.

## Tránh kiểm thử hồi quy phụ thuộc cấu trúc cũ

Một số kiểm thử cũ có thể đang kiểm tra chi tiết nội bộ của lớp kết hợp. Ví dụ, test có thể yêu cầu đối tượng phải là `BasicRemoteTV`, hoặc kiểm tra một phương thức private được gọi. Những assertion đó không mô tả hành vi mà caller cần.

Sau refactor Bridge, hãy rà soát từng assertion:

- Giữ các assertion về trạng thái nguồn, âm lượng, kết quả trả về, lỗi và tác động bên ngoài.
- Thay assertion về tên lớp cụ thể bằng assertion về API hoặc kết quả công khai.
- Chỉ kiểm tra số lần và thứ tự gọi khi đó là cam kết cần thiết.
- Không bắt buộc Abstraction phải gọi một Concrete Implementor cụ thể.
- Không kiểm tra quan hệ kế thừa mới như một thay thế cho kiểm tra hành vi.

Kiểm thử cấu trúc có thể hữu ích ở một số trường hợp kiến trúc, nhưng nó không thay thế regression test. Mục tiêu chính của bài học là chứng minh người sử dụng vẫn quan sát được hành vi đúng sau khi cấu trúc bên trong thay đổi.

## Tách regression test, contract test và integration test

Ba loại kiểm thử thường xuất hiện cùng nhau trong refactor Bridge, nhưng chúng trả lời các câu hỏi khác nhau:

| Loại kiểm thử | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Regression test | Hành vi cũ có còn đúng sau refactor không? | `mute()` vẫn đặt âm lượng về 0 và giữ nguồn bật |
| Contract test | Mọi Concrete Implementor có tuân thủ cùng hợp đồng không? | TV và Radio đều chấp nhận âm lượng 0–100 |
| Integration test | Các thành phần đã được ghép và giao tiếp đúng trong môi trường thực chưa? | Remote gọi đúng thiết bị qua SDK hoặc kết nối thật |

Regression test có thể dùng fake để cô lập Abstraction. Contract test chạy cùng bộ kỳ vọng trên từng Implementor. Integration test cần xác minh các đường đi thực tế quan trọng, chẳng hạn cấu hình chọn đúng thiết bị, kết nối hoạt động và lỗi backend được ánh xạ đúng.

Không cần biến mọi test thành integration test. Giữ phần lớn quy tắc tính toán và điều phối ở mức unit test giúp phản hồi nhanh; dành integration test cho các ranh giới có rủi ro kỹ thuật thực sự.

## Quy trình thực hiện trong một đợt refactor

Có thể áp dụng trình tự sau:

1. **Liệt kê hành vi công khai.** Ghi nhận thao tác, trạng thái, giá trị biên và lỗi mà caller có thể quan sát.
2. **Viết characterization tests.** Chạy trên phiên bản cũ và xác nhận kỳ vọng với yêu cầu sản phẩm.
3. **Tách Implementor.** Tạo hợp đồng nhỏ và các Concrete Implementor, giữ đường tương thích nếu caller chưa di trú.
4. **Tách Abstraction.** Chuyển quy tắc điều khiển vào Abstraction và Refined Abstraction, kết nối Implementor qua composition.
5. **Chạy lại regression suite.** Dùng cùng kỳ vọng trên Bridge mới và từng cặp được hỗ trợ.
6. **Chạy contract tests.** Xác minh tất cả Concrete Implementor tuân thủ tiền điều kiện, hậu điều kiện và bất biến.
7. **Chạy integration tests cần thiết.** Kiểm tra wiring, cấu hình và giao tiếp backend.
8. **Rà soát sai khác.** Phân loại lỗi refactor và thay đổi nghiệp vụ có chủ ý; chỉ cập nhật kỳ vọng khi có quyết định rõ ràng.
9. **Loại bỏ lớp kết hợp cũ.** Chỉ xóa sau khi caller đã di trú và API tương thích không còn cần thiết.

Ở mỗi bước, giữ thay đổi nhỏ và chạy bộ kiểm thử liên quan. Nếu một bước làm hỏng regression suite, khoanh vùng thay đổi vừa thực hiện trước khi chuyển tiếp.

## Ghi nhớ

Kiểm thử hồi quy sau refactor Bridge phải xác nhận hành vi mà caller quan sát được vẫn được bảo toàn khi cấu trúc chuyển từ lớp kết hợp sang hai hệ Abstraction và Implementor. Hãy ghi nhận baseline trước refactor, giữ kỳ vọng công khai và chạy cùng bộ kiểm thử trên các Concrete Implementor được hỗ trợ. Regression test xác minh hành vi cũ, contract test xác minh từng triển khai tuân thủ hợp đồng, còn integration test xác minh các thành phần hoạt động cùng nhau.
