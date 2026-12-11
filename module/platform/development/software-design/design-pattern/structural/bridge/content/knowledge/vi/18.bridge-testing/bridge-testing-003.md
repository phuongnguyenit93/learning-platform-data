# Viết bộ kiểm thử hợp đồng dùng chung cho mọi ConcreteImplementor

## Vì sao Bridge cần kiểm thử hợp đồng?

Mẫu thiết kế **Bridge** tách phần **abstraction** khỏi phần **implementation** để hai chiều biến thể phát triển độc lập. Abstraction chỉ làm việc với interface `Implementor`; những lớp như `Television`, `Radio` hoặc một backend mới là các `ConcreteImplementor` thực hiện interface đó.

Tách bằng interface giúp mã biên dịch, nhưng **biên dịch thành công không chứng minh các implementation có thể thay thế nhau về hành vi**. Ví dụ, cả TV và Radio đều có phương thức `setVolume(int)`, nhưng một lớp có thể giới hạn giá trị âm về 0 trong khi lớp kia âm thầm nhận giá trị âm. Khi remote sử dụng cùng một hợp đồng, sự khác biệt đó có thể gây lỗi ở thời điểm chạy.

**Kiểm thử hợp đồng (contract testing)** định nghĩa một bộ tình huống chung xuất phát từ ngữ nghĩa của interface và chạy nguyên bộ đó với mọi ConcreteImplementor tương thích. Mỗi implementation vẫn có kiểm thử riêng cho SDK, kết nối hoặc giới hạn phần cứng, nhưng không cần sao chép những bài kiểm thử thuộc hợp đồng chung.

Sau bài học, bạn có thể:

- Viết các quy tắc quan sát được mà mọi ConcreteImplementor phải tuân thủ.
- Tách kiểm thử hợp đồng chung khỏi kiểm thử công nghệ và thiết bị cụ thể.
- Dùng JUnit 5 và lớp kiểm thử trừu tượng để tái sử dụng cùng các `@Test`.
- Cung cấp fixture riêng cho mỗi ConcreteImplementor và mỗi test.
- Phân tích một implementation sai hợp đồng và cách bộ kiểm thử chung phát hiện.
- Kiểm thử riêng phía abstraction để xác nhận delegation và khả năng hoán đổi implementation.

## Trước khi viết test: xác định hợp đồng của Implementor

Giả sử hệ thống điều khiển có hai chiều biến thể. Các remote như `BasicRemote` và `AdvancedRemote` thuộc phía abstraction. `Television` và `Radio` thuộc phía implementation. Remote chỉ phụ thuộc vào interface `Device`.

Trong ví dụ của bài, hợp đồng `Device` được thống nhất như sau:

| Thao tác | Cam kết chung |
| --- | --- |
| `powerOn()` | Sau khi gọi thành công, `isOn()` trả về `true`. Gọi nhiều lần vẫn bật. |
| `powerOff()` | Sau khi gọi thành công, `isOn()` trả về `false`. Gọi nhiều lần vẫn tắt. |
| `maxVolume()` | Trả về mức tối đa dương, không lớn hơn 100, ổn định trong vòng đời fixture. |
| `volume()` | Trả mức hiện tại trong khoảng từ 0 đến `maxVolume()`. |
| `setVolume(x)` | Lưu mức `x` sau khi giới hạn vào khoảng từ 0 đến `maxVolume()`. |
| Thay đổi nguồn | Bật hoặc tắt nguồn không làm thay đổi mức âm lượng đã lưu. |

Đây là **hợp đồng được chọn cho ví dụ học tập**, không phải quy tắc mặc định của mọi TV, Radio hoặc thư viện Java. Nếu hệ thống thực tế quy định đầu vào ngoài giới hạn phải ném lỗi thay vì tự giới hạn, bộ kiểm thử phải xác nhận hành vi ném lỗi đó. Nếu thiết bị không cho phép đọc âm lượng khi tắt, hợp đồng cần nêu điều kiện tiền đề và test phải thực hiện trong trạng thái phù hợp.

Điều quan trọng là mỗi lời khẳng định trong bộ kiểm thử đều phải bắt nguồn từ hợp đồng đã thống nhất, không từ giả định về một concrete class cụ thể.

### Những điều không nên đưa vào hợp đồng chung

Chẳng hạn, `Television` có âm lượng tối đa 100 còn `Radio` có âm lượng tối đa 30. Không nên đặt `assertEquals(100, device.maxVolume())` trong bộ kiểm thử chung: test đó sẽ sai với Radio dù Radio đáp ứng hợp đồng.

Tương tự, các chi tiết sau cần được kiểm thử riêng:

- TV phải gửi đúng mã lệnh cho bộ điều khiển hồng ngoại.
- Radio phải gọi đúng phương thức của thư viện âm thanh.
- Backend mạng phải ánh xạ đúng lỗi timeout hoặc lỗi xác thực.
- Một thiết bị cụ thể có giới hạn âm lượng 30 hoặc 100.

Bộ kiểm thử chung chỉ xác nhận rằng mỗi implementation **giữ lời hứa của interface**.

## Viết hai ConcreteImplementor dùng chung interface

Đoạn mã Java sau có thể được tách thành các file trong cùng package ở dự án thật. Trong ví dụ, các lớp nằm cùng file `Device.java` để dễ đối chiếu hợp đồng và hai implementation.

```java
public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();

    // Giá trị trả về trong đoạn [1, 100].
    int maxVolume();

    // Giá trị hiện tại trong đoạn [0, maxVolume()].
    int volume();

    // Giới hạn mức được yêu cầu vào đoạn [0, maxVolume()].
    void setVolume(int requested);
}

// ConcreteImplementor thứ nhất.
final class Television implements Device {
    private boolean on;
    private int currentVolume = 20;

    @Override
    public void powerOn() {
        on = true;
    }

    @Override
    public void powerOff() {
        on = false;
    }

    @Override
    public boolean isOn() {
        return on;
    }

    @Override
    public int maxVolume() {
        return 100;
    }

    @Override
    public int volume() {
        return currentVolume;
    }

    @Override
    public void setVolume(int requested) {
        currentVolume = Math.max(0, Math.min(maxVolume(), requested));
    }
}

// ConcreteImplementor thứ hai.
final class Radio implements Device {
    private boolean on;
    private int currentVolume = 10;

    @Override
    public void powerOn() {
        on = true;
    }

    @Override
    public void powerOff() {
        on = false;
    }

    @Override
    public boolean isOn() {
        return on;
    }

    @Override
    public int maxVolume() {
        return 30;
    }

    @Override
    public int volume() {
        return currentVolume;
    }

    @Override
    public void setVolume(int requested) {
        currentVolume = Math.max(0, Math.min(maxVolume(), requested));
    }
}
```

Hai lớp có trạng thái ban đầu và giới hạn âm lượng khác nhau. Tuy vậy, các thao tác đã công bố trong `Device` có cùng ngữ nghĩa. Đây chính là điều bộ kiểm thử dùng chung cần xác minh.

## Tổ chức bộ kiểm thử hợp đồng trong JUnit 5

Thay vì viết một bản test cho TV và một bản gần như giống hệt cho Radio, ta tạo lớp trừu tượng `DeviceContractTest`. Lớp này cung cấp tất cả tình huống chung, nhưng để lại một factory method kiểm thử `createDevice()` cho lớp con.

Mỗi lớp kiểm thử concrete chỉ quyết định cách tạo fixture. Nhờ cơ chế kế thừa phương thức `@Test` của JUnit Jupiter, tất cả test trong lớp trừu tượng sẽ chạy đối với mỗi lớp con.

```text
                    DeviceContractTest
           @Test powerOnAndOffAreIdempotent()
           @Test volumeIsClampedToValidRange()
           @Test powerChangesPreserveVolume()
           @Test volumeWriteReplacesOldValue()
                         ^
                         |
              +----------+----------+
              |                     |
    TelevisionContractTest   RadioContractTest
    createDevice() -> TV     createDevice() -> Radio
              |                     |
          Television              Radio
```

### Mã bộ kiểm thử dùng chung

Đặt đoạn mã sau trong `DeviceContractTest.java`. Ví dụ sử dụng **JUnit Jupiter (JUnit 5)** và giả định `Device`, `Television`, `Radio` cùng package với các lớp kiểm thử.

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

abstract class DeviceContractTest {
    private Device device;

    // Mỗi ConcreteImplementor cung cấp cách tạo fixture riêng.
    protected abstract Device createDevice();

    @BeforeEach
    void setUp() {
        device = createDevice();
        assertNotNull(device, "Fixture must provide a Device");
    }

    @AfterEach
    void tearDown() throws Exception {
        // Chỉ phù hợp khi fixture do test tạo và sở hữu.
        if (device instanceof AutoCloseable) {
            ((AutoCloseable) device).close();
        }
    }

    @Test
    void powerOnAndOffAreIdempotent() {
        device.powerOff();
        assertFalse(device.isOn());

        device.powerOff();
        assertFalse(device.isOn());

        device.powerOn();
        assertTrue(device.isOn());

        device.powerOn();
        assertTrue(device.isOn());
    }

    @Test
    void maxVolumeAndInitialVolumeRespectTheRange() {
        int max = device.maxVolume();

        assertTrue(max >= 1 && max <= 100,
                "maxVolume must be in [1, 100]");
        assertTrue(device.volume() >= 0);
        assertTrue(device.volume() <= max);
    }

    @Test
    void volumeIsClampedToValidRange() {
        device.powerOn();
        int max = device.maxVolume();

        device.setVolume(0);
        assertEquals(0, device.volume());

        device.setVolume(max / 2);
        assertEquals(max / 2, device.volume());

        device.setVolume(max);
        assertEquals(max, device.volume());

        device.setVolume(-10);
        assertEquals(0, device.volume());

        device.setVolume(Integer.MAX_VALUE);
        assertEquals(max, device.volume());
    }

    @Test
    void volumeWriteReplacesThePreviousValue() {
        device.powerOn();
        int first = Math.min(5, device.maxVolume());
        int second = Math.min(9, device.maxVolume());

        device.setVolume(first);
        assertEquals(first, device.volume());

        device.setVolume(second);
        assertEquals(second, device.volume());
    }

    @Test
    void changingPowerDoesNotLoseVolume() {
        device.powerOn();
        int savedVolume = Math.min(7, device.maxVolume());
        device.setVolume(savedVolume);

        device.powerOff();
        assertEquals(savedVolume, device.volume());

        device.powerOn();
        assertEquals(savedVolume, device.volume());
    }

    @Test
    void maxVolumeRemainsStableAcrossOperations() {
        int max = device.maxVolume();

        device.powerOn();
        device.setVolume(Integer.MAX_VALUE);
        device.powerOff();

        assertEquals(max, device.maxVolume());
    }
}
```

Các phương thức `@Test` không cần biết đối tượng hiện tại là TV hay Radio. Chúng chỉ gọi các thao tác của `Device` và kiểm tra những điều đã được ghi trong hợp đồng.

Phương thức `setUp()` tạo một instance mới cho từng test, tránh để trạng thái do test trước thay đổi kết quả test sau. `tearDown()` minh họa cách đóng tài nguyên nếu fixture sở hữu một `AutoCloseable`. Với tài nguyên dùng chung do hệ thống khác sở hữu, không được tùy tiện đóng chúng ở đây; cần thiết kế fixture và vòng đời riêng.

### Kết nối bộ test với từng ConcreteImplementor

Đặt hai lớp sau trong các file test tương ứng hoặc cùng file nguồn test, vì JUnit Jupiter cho phép lớp test không khai báo `public`:

```java
class TelevisionContractTest extends DeviceContractTest {
    @Override
    protected Device createDevice() {
        return new Television();
    }
}

class RadioContractTest extends DeviceContractTest {
    @Override
    protected Device createDevice() {
        return new Radio();
    }
}
```

Mỗi lớp con chỉ có trách nhiệm cung cấp đối tượng phù hợp. JUnit Jupiter kế thừa các phương thức test và lifecycle method từ `DeviceContractTest`, nên cùng sáu tình huống được thực thi trên cả hai concrete implementor.

Trong ví dụ này, ma trận kiểm thử có dạng:

| Hợp đồng | Television | Radio |
| --- | --- | --- |
| Bật/tắt idempotent | Chạy test chung | Chạy test chung |
| Âm lượng luôn trong giới hạn | Chạy test chung | Chạy test chung |
| Giới hạn giá trị âm và quá lớn | Chạy test chung | Chạy test chung |
| Ghi âm lượng mới thay thế giá trị cũ | Chạy test chung | Chạy test chung |
| Bật/tắt không làm mất âm lượng | Chạy test chung | Chạy test chung |
| Giới hạn tối đa ổn định | Chạy test chung | Chạy test chung |

Khi bổ sung `NetworkSpeaker`, chỉ cần tạo `NetworkSpeakerContractTest extends DeviceContractTest` và hiện thực `createDevice()`. Nếu lớp này tuân thủ đúng cùng hợp đồng, nó phải vượt qua bộ kiểm thử mà không cần thêm một bản sao các test.

## Một ví dụ lỗi mà bộ test chung phát hiện

Giả sử `Radio` có một lỗi sau khi refactor:

```java
@Override
public void setVolume(int requested) {
    // Sai: không áp dụng giới hạn của Device.
    currentVolume = requested;
}
```

`RadioContractTest.volumeIsClampedToValidRange()` sẽ thất bại khi truyền `-10` hoặc `Integer.MAX_VALUE`. Trong khi đó, `TelevisionContractTest` vẫn có thể PASS.

Điều này cho thấy lỗi nằm ở một implementation cụ thể nhưng bị phát hiện bằng **cùng một tiêu chuẩn kiểm thử**, không cần viết thêm test chuyên biệt cho lỗi mà TV hoặc Radio có thể gặp.

Ngược lại, nếu một test chung kiểm tra `assertEquals(100, device.maxVolume())` thì Radio thất bại dù đúng hợp đồng. Đây là test sai vì đã đưa đặc điểm riêng của TV vào bộ kiểm thử chung.

## Kiểm thử hợp đồng khác gì kiểm thử riêng của ConcreteImplementor?

Bộ test chung không thay thế toàn bộ kiểm thử cho mỗi backend.

| Nhóm kiểm thử | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Kiểm thử hợp đồng | Mọi `Device` có cùng ngữ nghĩa quan sát được không? | Gọi `setVolume(-10)` phải đọc lại 0. |
| Unit test implementation | Logic nội bộ của backend có đúng không? | TV tạo đúng lệnh điều khiển phần cứng. |
| Integration test | Backend có giao tiếp đúng với thư viện hoặc thiết bị không? | Radio SDK nhận đúng mức âm lượng và phản hồi đúng. |
| Kiểm thử abstraction | Remote có điều phối và delegate đúng không? | `togglePower()` kiểm tra nguồn rồi bật/tắt. |
| Kiểm thử tổ hợp Bridge | Abstraction và implementation có kết hợp đúng không? | `AdvancedRemote` chạy với TV và Radio. |

Kiểm thử hợp đồng nên chỉ dựa vào hành vi **được interface bảo đảm**. Các yếu tố như định dạng gói tin, số lần retry nội bộ, logger hoặc tên exception của SDK thuộc phạm vi test khác, trừ khi chúng đã được đưa rõ vào hợp đồng của interface.

Ví dụ, `Television` có thể giới hạn âm lượng tới 100 và `Radio` tới 30. Kiểm thử riêng `Television` có thể xác nhận giới hạn đúng 100; kiểm thử riêng `Radio` xác nhận đúng 30. Bộ test dùng chung chỉ xác nhận giá trị trả về không vượt quá `maxVolume()` mà chính implementation công bố.

## Test phía Abstraction bằng một Fake Implementor

Ngay cả khi mọi ConcreteImplementor vượt qua bộ kiểm thử hợp đồng, điều đó **chưa chứng minh phía abstraction điều phối chúng đúng cách**. Ta vẫn cần kiểm thử các lệnh remote độc lập với backend thực tế.

Ví dụ, abstraction có thể định nghĩa:

```java
final class BasicRemote {
    private final Device device;

    BasicRemote(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    void togglePower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }
}
```

Để kiểm thử `togglePower()`, dùng một Fake `Device` ghi nhận trạng thái và số lần gọi:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BasicRemoteTest {
    static final class RecordingDevice implements Device {
        boolean on;
        int powerOnCalls;
        int powerOffCalls;

        @Override
        public void powerOn() {
            powerOnCalls++;
            on = true;
        }

        @Override
        public void powerOff() {
            powerOffCalls++;
            on = false;
        }

        @Override
        public boolean isOn() {
            return on;
        }

        @Override
        public int maxVolume() {
            return 30;
        }

        @Override
        public int volume() {
            return 0;
        }

        @Override
        public void setVolume(int requested) {
            // Không được sử dụng trong test togglePower này.
            throw new AssertionError("Unexpected volume call");
        }
    }

    @Test
    void togglePowerDelegatesToDevice() {
        RecordingDevice device = new RecordingDevice();
        BasicRemote remote = new BasicRemote(device);

        remote.togglePower();
        assertEquals(1, device.powerOnCalls);
        assertEquals(0, device.powerOffCalls);
        assertTrue(device.isOn());

        remote.togglePower();
        assertEquals(1, device.powerOnCalls);
        assertEquals(1, device.powerOffCalls);
        assertFalse(device.isOn());
    }
}
```

`RecordingDevice` ở đây là **test double để xác minh cách remote cộng tác**, không phải một ConcreteImplementor dùng để chứng minh tính tương thích đầy đủ với `Device`: phương thức `setVolume()` cố ý không thực hiện hợp đồng. Vì vậy **không chạy** bộ `DeviceContractTest` trên fake này. Nếu muốn dùng cùng fake cho toàn bộ bài kiểm thử hợp đồng, phải hiện thực đầy đủ các thao tác và ngữ nghĩa mà `Device` yêu cầu.

Tách hai nhóm test giúp định vị lỗi:

- Nếu `RadioContractTest` thất bại, cần kiểm tra việc thực hiện hợp đồng của Radio.
- Nếu cả hai contract test đều PASS nhưng `BasicRemoteTest` thất bại, cần xem lại cách abstraction điều phối lời gọi.
- Nếu unit test đều PASS nhưng hệ thống lỗi khi kết nối thiết bị thật, cần kiểm thử tích hợp, cấu hình hoặc vòng đời tài nguyên.

## Giữ test độc lập và có thể lặp lại

Một bộ kiểm thử hợp đồng dùng chung chỉ đáng tin khi các fixture có thể tái tạo trạng thái một cách nhất quán.

### Mỗi test có fixture riêng

`@BeforeEach` gọi `createDevice()` trước từng test. Trong ví dụ, mỗi lần tạo một đối tượng TV hoặc Radio mới. Điều này giúp các test không phụ thuộc vào thứ tự thực thi.

Không nên dùng một singleton ConcreteImplementor mutable cho tất cả test rồi giả định nó trở về trạng thái ban đầu. Nếu một implementation bắt buộc dùng phần cứng thật hoặc một phiên chung, cần cơ chế reset, cô lập tài nguyên và chính sách chạy tuần tự rõ ràng.

### Không phụ thuộc vào trạng thái khởi tạo không được bảo đảm

Ví dụ TV có âm lượng mặc định 20, Radio mặc định 10. Vì hợp đồng không yêu cầu một mức mặc định duy nhất, test chung chỉ xác nhận mức ban đầu nằm trong khoảng hợp lệ. Trước những assertion cần một mức cụ thể, test tự gọi `setVolume()` để thiết lập tiền điều kiện.

Cùng nguyên tắc áp dụng cho nguồn điện: test không giả định `isOn()` ban đầu là `false` nếu hợp đồng không nói như vậy. Nó chủ động gọi `powerOff()` rồi kiểm tra kết quả.

### Dọn dẹp đúng quyền sở hữu

Nếu một concrete implementor mở socket hoặc phiên, fixture có thể sở hữu tài nguyên và đóng nó trong `@AfterEach`. Nếu fixture chỉ mượn backend do một test container hoặc môi trường kiểm thử quản lý, lớp test không được tự đóng tài nguyên dùng chung.

Với phần cứng thật, test cần có điều kiện chạy và cơ chế khôi phục trạng thái để tránh ảnh hưởng người dùng khác. Những ca xác nhận hợp đồng cơ bản thường nên dùng implementation mô phỏng hoặc môi trường tích hợp chuyên dụng; không nên phụ thuộc thiết bị đang được sử dụng trong môi trường sản xuất.

## Khi interface có kết quả bất đồng bộ hoặc ngoại lệ

Ví dụ trên là thao tác đồng bộ và hoàn thành ngay sau lời gọi. Trong ứng dụng thực tế, một `Implementor` có thể trả `CompletionStage<Result>`, callback hoặc một mã tiếp nhận yêu cầu.

Khi đó, bộ test chung phải dựa trên **ngữ nghĩa kết quả** thay vì cách triển khai:

- Nếu lời gọi thành công chỉ có nghĩa “đã tiếp nhận”, test không được khẳng định “đã giao xong”.
- Nếu mọi implementation phải chuyển lỗi xác thực sang cùng một mã lỗi chung, test xác nhận mã đó.
- Nếu hợp đồng yêu cầu thao tác có thể bị hủy, test xác nhận hành vi hủy theo điều kiện đã quy định.
- Nếu hợp đồng chỉ bảo đảm eventual consistency, test cần chờ một điều kiện có giới hạn hợp lý, không kiểm tra trạng thái tức thời tùy tiện.

Đừng buộc các backend khác nhau dùng cùng loại exception kỹ thuật của nhà cung cấp. ConcreteImplementor có trách nhiệm ánh xạ lỗi riêng sang các kiểu kết quả hoặc ngoại lệ ổn định mà hợp đồng công bố.

## Những dấu hiệu bộ kiểm thử hợp đồng đang thiết kế sai

| Dấu hiệu | Hậu quả | Cách sửa |
| --- | --- | --- |
| Test chung ép kiểu `(Television) device` | Test phụ thuộc vào concrete class | Chỉ gọi API `Device` trong bộ test chung. |
| Test chung kiểm tra giới hạn âm lượng bằng 100 cho mọi thiết bị | Radio bị báo lỗi sai | Kiểm tra theo `device.maxVolume()`. |
| Test đọc trạng thái mặc định không được quy định | Thất bại không ổn định giữa implementation | Thiết lập tiền điều kiện hoặc bổ sung cam kết vào hợp đồng. |
| Mọi test dùng chung một instance mutable | Thứ tự test làm thay đổi kết quả | Tạo fixture mới cho từng test hoặc reset có kiểm soát. |
| Test chỉ xác nhận phương thức không ném exception | Không chứng minh hậu điều kiện | Kiểm tra cả trạng thái hoặc kết quả quan sát được. |
| Test gọi thiết bị thật phụ thuộc môi trường sản xuất | Test chậm, dễ lỗi ngẫu nhiên và có tác dụng phụ | Dùng fixture kiểm soát và tách integration test. |
| Mock trả về giá trị đã lập trình sẵn rồi dùng để khẳng định hợp đồng | Chỉ kiểm tra cấu hình mock | Chạy test chung trên implementation thật hoặc bản thực thi có nghĩa. |
| Test che giấu exception backend rồi coi là PASS | Bỏ sót vi phạm hợp đồng | Để test thất bại và cung cấp thông tin lỗi rõ ràng. |

## Quy trình xây dựng bộ kiểm thử dùng chung

1. **Đọc hợp đồng `Implementor`.** Liệt kê tiền điều kiện, hậu điều kiện, bất biến, lỗi và kết quả đã hứa với abstraction.
2. **Chọn các tình huống quan sát được.** Xác định những điều mọi ConcreteImplementor đều phải đáp ứng; loại bỏ giả định riêng của backend.
3. **Tạo test suite dùng chung.** Dùng một lớp test trừu tượng hoặc một cơ chế thực thi chung phù hợp với framework kiểm thử.
4. **Cung cấp fixture cho từng implementation.** Mỗi concrete test class chỉ cung cấp cách tạo và dọn dẹp implementation tương ứng.
5. **Chạy cùng tiêu chuẩn cho mọi implementation.** Một implementation mới phải vượt qua chính bộ test đang áp dụng cho các implementation cũ.
6. **Bổ sung test riêng của backend.** Kiểm tra mapping SDK, giao thức, giới hạn phần cứng, retry và vòng đời tài nguyên.
7. **Kiểm thử phía abstraction riêng.** Dùng fake hoặc spy để xác nhận delegation, điều phối và chính sách của remote.
8. **Kiểm thử tổ hợp quan trọng.** Với những tổ hợp abstraction–implementation được hỗ trợ, xác nhận chúng hoạt động đúng trong điều kiện tích hợp thực tế.

## Checklist trước khi hoàn tất

- [ ] Hợp đồng `Implementor` mô tả rõ hành vi chung, không chỉ khai báo tên phương thức.
- [ ] Mỗi `@Test` dùng chung chỉ dựa trên những cam kết đã được thống nhất.
- [ ] Các lớp test concrete dùng lại cùng test suite thay vì sao chép mã.
- [ ] Fixture được tạo riêng cho từng test hoặc có cơ chế cô lập tương đương.
- [ ] Phần dọn dẹp tuân thủ quyền sở hữu tài nguyên của fixture.
- [ ] Các mức giới hạn hoặc đặc điểm riêng được kiểm thử ở đúng implementation.
- [ ] Lỗi từ một ConcreteImplementor được phát hiện và định vị rõ.
- [ ] Abstraction có kiểm thử delegation độc lập với bộ kiểm thử contract.
- [ ] Backend mới phải vượt qua bộ kiểm thử chung trước khi được xem là tương thích.

Bridge đạt mục tiêu khi client có thể thay ConcreteImplementor mà vẫn sử dụng abstraction theo cùng một ngữ nghĩa. **Bộ kiểm thử hợp đồng dùng chung là cách biến lời hứa của interface thành bằng chứng thực thi**: mỗi backend được kiểm tra theo cùng tiêu chuẩn, còn những chi tiết riêng tiếp tục được kiểm thử ở đúng tầng của chúng.
