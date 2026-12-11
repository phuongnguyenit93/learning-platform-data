# Kiểm thử đơn vị abstraction bằng fake hoặc stub Implementor

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao Abstraction của Bridge cần được kiểm thử độc lập với Concrete Implementor thực tế.
- Phân biệt stub cung cấp dữ liệu cố định với fake mô phỏng hành vi và trạng thái trong bộ nhớ.
- Inject một Implementor thay thế vào Abstraction bằng constructor để kiểm tra quy tắc điều phối.
- Viết kiểm thử JUnit 5 cho hành vi chuyển tiếp, tính toán, giới hạn giá trị và trường hợp lỗi.
- Phân định rõ kiểm thử đơn vị Abstraction, kiểm thử hợp đồng Implementor và kiểm thử tích hợp các cặp biến thể.

## Cần kiểm thử điều gì trong Bridge?

Bridge tách hai chiều thay đổi: **Abstraction** quy định thao tác ở mức người dùng, còn **Implementor** cung cấp các thao tác nền tảng. Hai phía được kết nối bằng composition. Chẳng hạn, `BasicRemote` và `AdvancedRemote` có thể điều khiển `Television` hoặc `Radio` thông qua interface `Device`.

Khi kiểm thử `RemoteControl`, ta cần biết lớp điều khiển có thực hiện đúng quy tắc của nó hay không: gọi `powerOn()`, tăng âm lượng thêm 10 đơn vị nhưng không vượt 100, hoặc tắt tiếng bằng cách đặt âm lượng về 0. Kết quả này không cần đến TV thật, kết nối mạng, thiết bị mô phỏng nặng hay thư viện của nhà sản xuất.

Thay vì truyền `Television` hoặc `Radio` vào constructor, bài kiểm thử truyền một đối tượng **test double** cài đặt cùng interface `Device`. Abstraction vẫn sử dụng dependency đúng như ở production nhưng bài kiểm thử kiểm soát hoàn toàn hành vi ở phía sau hợp đồng.

```mermaid
flowchart TD
    Test[JUnit test] --> Remote[RemoteControl / Abstraction]
    Remote --> Contract[Device / Implementor]
    Contract -. test double .-> Stub[VolumeStub]
    Contract -. test double .-> Fake[RecordingFakeDevice]
    Contract -. production .-> TV[Television]
    Contract -. production .-> Radio
```

Kiểm thử đơn vị xác minh **logic và cách ủy quyền của Abstraction**. Kiểm thử riêng của `Television` và `Radio` phải xác minh cách chúng thực sự điều khiển thiết bị theo hợp đồng; hai loại kiểm thử có nhiệm vụ khác nhau.

## Stub, fake, spy và mock khác nhau ở đâu?

Các tên này chỉ những cách thay thế dependency trong kiểm thử, nhưng chúng nhấn mạnh các hành vi khác nhau.

| Loại | Chức năng chính | Ví dụ với `Device` |
|---|---|---|
| **Stub** | Trả dữ liệu đã định trước để kiểm tra logic của lớp gọi | `volume()` luôn trả 0 để kiểm tra `isMuted()` |
| **Fake** | Cài đặt một phiên bản đơn giản nhưng có hành vi thực, thường trong bộ nhớ | Lưu trạng thái nguồn và âm lượng bằng các trường Java |
| **Spy** | Ghi lại lời gọi để kiểm tra sự cộng tác | Lưu các thao tác `powerOn`, `setVolume:100` vào danh sách |
| **Mock** | Kiểm tra các tương tác được khai báo trước, thường qua framework | Xác minh `setVolume(0)` được gọi đúng một lần |

Một đối tượng có thể kết hợp nhiều đặc tính. Trong bài này, `RecordingFakeDevice` vừa mô phỏng thiết bị bằng trạng thái trong bộ nhớ vừa ghi nhận các thao tác, nên có đặc tính của fake và spy. `VolumeStub` chỉ trả giá trị âm lượng cố định để kiểm tra một hàm truy vấn.

Không bắt buộc dùng Mockito hay framework mocking khác để viết kiểm thử có ích. Với hợp đồng nhỏ, các class test double tự viết có thể minh bạch và dễ đọc hơn.

## Bài toán ví dụ: điều khiển TV và Radio

Ứng dụng có hai kiểu điều khiển:

- `BasicRemote`: bật, tắt, tăng, giảm âm lượng và hỏi thiết bị có đang tắt tiếng hay không.
- `AdvancedRemote`: có toàn bộ thao tác chung và bổ sung `mute()`.

Mỗi loại điều khiển có thể được ghép với `Television` hoặc `Radio` nếu thiết bị tuân thủ hợp đồng `Device`. Trong bài này, mọi `Device` đều bảo đảm:

1. `volume()` trả về mức âm lượng hiện tại trong khoảng 0 đến 100.
2. `setVolume(level)` chấp nhận mọi số nguyên từ 0 đến 100 và cập nhật âm lượng khi thành công.
3. `powerOn()` và `powerOff()` thực hiện thao tác nguồn tương ứng.
4. Khi một thao tác thất bại, ngoại lệ được truyền lên lớp gọi, trừ khi một hợp đồng cụ thể quy định quy tắc ánh xạ lỗi khác.

Để dễ kiểm thử, logic tăng giảm âm lượng nằm ở Abstraction; cách giao tiếp với thiết bị nằm ở Implementor.

## Java: code sản phẩm cần kiểm thử

Đặt các khai báo sau trong ví dụ `RemoteControl.java`. Để tập trung vào Bridge, ví dụ chỉ sử dụng các kiểu Java tiêu chuẩn.

```java
import java.util.Objects;

// Implementor: hợp đồng chung cho các loại thiết bị.
interface Device {
    void powerOn();
    void powerOff();
    int volume();
    void setVolume(int level);
}

// Abstraction: giữ dependency theo kiểu Device.
abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public final void powerOn() {
        device.powerOn();
    }

    public final void powerOff() {
        device.powerOff();
    }

    public final void volumeUp() {
        int next = Math.min(100, device.volume() + 10);
        device.setVolume(next);
    }

    public final void volumeDown() {
        int next = Math.max(0, device.volume() - 10);
        device.setVolume(next);
    }

    public final boolean isMuted() {
        return device.volume() == 0;
    }

    protected final void setVolume(int level) {
        device.setVolume(level);
    }
}

// Refined Abstraction: dùng hành vi cơ bản.
final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

// Refined Abstraction: thêm thao tác tắt tiếng.
final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}
```

Điểm then chốt là `RemoteControl` chỉ biết interface `Device`. Nó không cần khởi tạo `Television` hay `Radio` và không có nhánh `instanceof` theo lớp thiết bị. Vì thế, một test double có thể được truyền vào constructor mà không phải sửa code sản phẩm.

Các phương thức `volumeUp()`, `volumeDown()` và `mute()` chứa quy tắc mà bài kiểm thử đơn vị nên xác minh. Còn việc SDK hoặc phần cứng nhận được lệnh có đúng hay không thuộc về kiểm thử Concrete Implementor và kiểm thử tích hợp.

## Tạo stub để kiểm tra một nhánh logic

Giả sử cần kiểm tra `isMuted()`. Phương thức này chỉ hỏi âm lượng và trả kết quả boolean. Một stub đơn giản đủ để đưa Abstraction vào hai trường hợp: âm lượng bằng 0 hoặc khác 0.

```java
// Dùng trong kiểm thử: chỉ trả âm lượng đã định trước.
final class VolumeStub implements Device {
    private final int reportedVolume;

    VolumeStub(int reportedVolume) {
        this.reportedVolume = reportedVolume;
    }

    @Override
    public int volume() {
        return reportedVolume;
    }

    @Override
    public void powerOn() {
        throw new AssertionError("Không được gọi powerOn trong kiểm thử này");
    }

    @Override
    public void powerOff() {
        throw new AssertionError("Không được gọi powerOff trong kiểm thử này");
    }

    @Override
    public void setVolume(int level) {
        throw new AssertionError("Không được gọi setVolume trong kiểm thử này");
    }
}
```

Stub không mô phỏng toàn bộ vòng đời thiết bị. Điều đó là chủ ý: nó chỉ cung cấp dữ liệu cần thiết cho hành vi đang kiểm thử. Các thao tác không mong đợi ném `AssertionError` để giúp phát hiện việc Abstraction gọi nhầm dependency.

Nếu cần kiểm tra `volumeUp()` có cập nhật trạng thái đúng không, một fake có trạng thái sẽ phù hợp hơn. Nếu chỉ cần kiểm tra rằng một phương thức đã gọi `setVolume(100)` với giá trị chính xác, có thể dùng spy hoặc mock.

## Tạo fake có trạng thái và ghi lại tương tác

Fake dưới đây mô phỏng trạng thái nguồn và âm lượng trong bộ nhớ. Nó giữ một danh sách thao tác đã được Abstraction yêu cầu. Không cần file, mạng hoặc thiết bị thật.

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingFakeDevice implements Device {
    private boolean poweredOn;
    private int currentVolume;
    private final List<String> calls = new ArrayList<>();

    RecordingFakeDevice(int initialVolume) {
        validateVolume(initialVolume);
        this.currentVolume = initialVolume;
    }

    @Override
    public void powerOn() {
        poweredOn = true;
        calls.add("powerOn");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        calls.add("powerOff");
    }

    @Override
    public int volume() {
        return currentVolume;
    }

    @Override
    public void setVolume(int level) {
        validateVolume(level);
        currentVolume = level;
        calls.add("setVolume:" + level);
    }

    boolean isPoweredOn() {
        return poweredOn;
    }

    List<String> calls() {
        return List.copyOf(calls);
    }

    private static void validateVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException(
                    "Âm lượng phải từ 0 đến 100");
        }
    }
}
```

Fake bảo đảm cùng miền âm lượng với hợp đồng `Device`. Khi `RemoteControl` gọi `setVolume(100)`, fake lưu giá trị 100 để kiểm tra trạng thái cuối. Danh sách `calls` giúp xác minh thao tác đã được gửi đến Implementor.

Đây là công cụ kiểm thử: `RecordingFakeDevice` không thay thế việc kiểm tra thật từng backend. Một fake có thể hoạt động đúng trong bộ nhớ dù Concrete Implementor gặp lỗi kết nối, ánh xạ sai lệnh hoặc vi phạm hợp đồng.

## JUnit 5: kiểm thử trực tiếp Abstraction

Đặt `VolumeStub`, `RecordingFakeDevice` và lớp test sau trong source set kiểm thử. Các lớp product ở ví dụ trên cần nằm trong package mà test có thể truy cập. Đoạn code dùng JUnit Jupiter (JUnit 5).

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class RemoteControlTest {

    @Test
    void isMutedUsesStubbedVolume() {
        RemoteControl muted =
                new BasicRemote(new VolumeStub(0));
        RemoteControl audible =
                new BasicRemote(new VolumeStub(35));

        assertTrue(muted.isMuted());
        assertFalse(audible.isMuted());
    }

    @Test
    void volumeUpClampsAtOneHundred() {
        RecordingFakeDevice fake = new RecordingFakeDevice(95);
        RemoteControl remote = new BasicRemote(fake);

        remote.volumeUp();

        assertEquals(100, fake.volume());
        assertEquals(List.of("setVolume:100"), fake.calls());
    }

    @Test
    void volumeDownClampsAtZero() {
        RecordingFakeDevice fake = new RecordingFakeDevice(4);
        RemoteControl remote = new BasicRemote(fake);

        remote.volumeDown();

        assertEquals(0, fake.volume());
        assertEquals(List.of("setVolume:0"), fake.calls());
    }

    @Test
    void remoteDelegatesPowerCommandsInOrder() {
        RecordingFakeDevice fake = new RecordingFakeDevice(20);
        RemoteControl remote = new BasicRemote(fake);

        remote.powerOn();
        assertTrue(fake.isPoweredOn());

        remote.powerOff();
        assertFalse(fake.isPoweredOn());
        assertEquals(List.of("powerOn", "powerOff"), fake.calls());
    }

    @Test
    void advancedRemoteMutesWithoutChangingPower() {
        RecordingFakeDevice fake = new RecordingFakeDevice(60);
        AdvancedRemote remote = new AdvancedRemote(fake);

        remote.powerOn();
        remote.mute();

        assertEquals(0, fake.volume());
        assertTrue(fake.isPoweredOn());
        assertTrue(remote.isMuted());
        assertEquals(
                List.of("powerOn", "setVolume:0"),
                fake.calls());
    }

    @Test
    void rejectsNullImplementor() {
        assertThrows(
                NullPointerException.class,
                () -> new BasicRemote(null));
    }

    @Test
    void propagatesImplementorFailure() {
        Device failing = new Device() {
            @Override
            public void powerOn() {
                throw new IllegalStateException("Device offline");
            }

            @Override
            public void powerOff() {}

            @Override
            public int volume() {
                return 20;
            }

            @Override
            public void setVolume(int level) {}
        };

        RemoteControl remote = new BasicRemote(failing);

        assertThrows(
                IllegalStateException.class,
                remote::powerOn);
    }
}
```

Các kiểm thử này có mục đích khác nhau:

| Kiểm thử | Bằng chứng cần thu được |
|---|---|
| `isMutedUsesStubbedVolume` | Abstraction diễn giải đúng giá trị đọc từ Implementor |
| `volumeUpClampsAtOneHundred` | Không vượt 100 và chuyển đúng giá trị 100 xuống Implementor |
| `volumeDownClampsAtZero` | Không xuống dưới 0 khi giảm âm lượng |
| `remoteDelegatesPowerCommandsInOrder` | Chuyển tiếp đúng thao tác nguồn và thứ tự lời gọi |
| `advancedRemoteMutesWithoutChangingPower` | Refined Abstraction tắt tiếng nhưng giữ trạng thái nguồn |
| `rejectsNullImplementor` | Dependency bắt buộc được kiểm tra khi khởi tạo |
| `propagatesImplementorFailure` | Lỗi từ Implementor được truyền lên như hợp đồng dự kiến |

Trong `propagatesImplementorFailure`, test double cố tình ném lỗi. Đây là cách chủ động kiểm tra hành vi của Abstraction trong tình huống thất bại. Nếu hợp đồng của sản phẩm quy định ánh xạ lỗi sang kiểu khác, bài kiểm thử phải xác minh kiểu lỗi mới thay vì yêu cầu truyền nguyên ngoại lệ.

## Không kiểm tra quá chặt chi tiết nội bộ

Một bài kiểm thử tốt tập trung vào kết quả quan sát được và các tương tác là một phần của hợp đồng, chẳng hạn `setVolume(100)` hoặc `powerOn()`.

Tránh ràng buộc bài kiểm thử vào những điều không cần thiết:

- Không kiểm tra tên lớp Concrete Implementor mà Abstraction đã được inject, vì mục đích của Bridge là không phụ thuộc tên lớp cụ thể.
- Không yêu cầu mọi phương thức đọc vô hại phải được gọi đúng một số lần nếu thứ tự hoặc số lần đó không ảnh hưởng hành vi.
- Không bắt một refactor hợp lệ thất bại chỉ vì mã mới dùng thêm một helper hay đổi thứ tự của các thao tác độc lập.
- Không giả định fake chính là bản sao đầy đủ của thiết bị thật.
- Không dùng fake để khẳng định lệnh đã tới thiết bị vật lý.

Trong ví dụ trên, `calls` được dùng cho các thao tác làm thay đổi trạng thái. Đọc `volume()` được cố ý không ghi vào danh sách nhằm tránh làm kiểm thử phụ thuộc vào số lần đọc không liên quan. Nếu số lần đọc thật sự là một phần của yêu cầu, chẳng hạn mỗi lời gọi phải tránh truy vấn mạng lặp lại, ta có thể ghi nhận và xác minh số lần đọc đó trong một spy riêng.

## Cách tổ chức test double khi hệ thống phát triển

Không cần một fake khổng lồ mô phỏng mọi tính năng của tất cả thiết bị. Hãy để mỗi test double phục vụ một loại kiểm thử rõ ràng:

1. **Stub nhỏ cho nhánh đọc dữ liệu.** Chỉ cấu hình những giá trị mà logic Abstraction cần.
2. **Fake có trạng thái cho luồng hành vi.** Cung cấp một cài đặt đơn giản đủ để kiểm tra chuỗi thao tác.
3. **Spy hoặc mock cho tương tác quan trọng.** Kiểm tra đúng tham số, đúng số lần hoặc đúng thứ tự khi đó là yêu cầu.
4. **Test double báo lỗi.** Chủ động gây lỗi để kiểm tra chính sách lỗi ở lớp gọi.

Mỗi bài kiểm thử nên tạo mới test double để tránh trạng thái rò rỉ giữa các test. Khi fake cần nhiều tùy chọn, ưu tiên constructor hoặc builder rõ nghĩa thay vì một tập lớn setter khó kiểm soát.

Nếu hợp đồng Implementor thay đổi, cần cập nhật test double và rà soát các bài kiểm thử phụ thuộc vào ngữ nghĩa mới. Fake cũng cần tuân thủ tiền điều kiện, hậu điều kiện và bất biến chung của interface; một fake quá dễ dãi có thể che giấu lỗi mà thiết bị thật sẽ phát hiện.

## Ba lớp kiểm thử bổ sung cho nhau

Bridge có hai hệ biến thể, nên không thể chỉ kiểm thử Abstraction bằng fake rồi kết luận mọi tổ hợp đều an toàn.

| Cấp kiểm thử | Đối tượng | Mục tiêu |
|---|---|---|
| **Unit test Abstraction** | `BasicRemote`, `AdvancedRemote` dùng stub/fake | Xác minh logic, giá trị chuyển tiếp và xử lý lỗi ở phía điều khiển |
| **Contract test Implementor** | `Television`, `Radio` và các triển khai khác | Xác minh mọi triển khai đáp ứng cùng hợp đồng `Device` |
| **Integration test** | Cặp Remote–Device thực | Xác minh wiring, cấu hình, giao thức và hành vi xuyên suốt |

Ví dụ, unit test xác minh `AdvancedRemote.mute()` gọi `setVolume(0)`. Contract test xác minh `Television.setVolume(0)` và `Radio.setVolume(0)` thực sự cập nhật âm lượng về 0 theo cùng ngữ nghĩa. Integration test xác minh một `AdvancedRemote` được ghép với `Television` có thể tắt tiếng qua toàn bộ đường đi thực tế.

Những cấp kiểm thử này bổ sung cho nhau. Một lỗi trong SDK hoặc kết nối phần cứng sẽ không xuất hiện trong fake; ngược lại, có thể phát hiện rất nhanh một lỗi tính toán của Abstraction mà không cần khởi động backend thật.

## Bài tập tự thực hành

Hãy mở rộng bộ kiểm thử cho thao tác `volumeDown()` đã có, với giới hạn thấp nhất là 0. Viết kiểm thử đơn vị cho các mức âm lượng ban đầu 0, 5 và 70, rồi đối chiếu kết quả mong đợi với lời gọi `setVolume()` mà fake ghi nhận.

Sau đó thêm `doubleVolume()` vào một Refined Abstraction trong bài tập riêng, với quy tắc nhân đôi âm lượng hiện tại nhưng không vượt 100. Dùng fake để kiểm tra các trường hợp 20, 60 và 100. Không sửa `Television` hoặc `Radio` khi thêm những chức năng ở phía Abstraction.

Cuối cùng, dùng stub để kiểm tra một phương thức truy vấn như `isMuted()` mà không cần mô phỏng toàn bộ thiết bị. So sánh sự đơn giản của stub với fake có trạng thái và xác định test double nào phù hợp cho từng tình huống.

## Ghi nhớ

Kiểm thử đơn vị Abstraction trong Bridge dựa trên hợp đồng Implementor. Bằng cách truyền stub hoặc fake qua composition, ta có thể kiểm tra quy tắc điều khiển, lời gọi ủy quyền, giá trị biên và xử lý lỗi mà không cần backend thật. Stub phù hợp để trả dữ liệu cố định; fake phù hợp để mô phỏng trạng thái; spy hoặc mock hữu ích khi tương tác là điều cần xác minh. Sau unit test, vẫn cần contract test cho từng Concrete Implementor và integration test cho các cặp biến thể thực sự được hỗ trợ.
