# Tránh giả định thuật ngữ của mọi thư viện thay thế đều giống nhau

Khi kiểm thử một thành phần có phụ thuộc, nhóm thường thay phụ thuộc thật bằng đối tượng thay thế (test double) để kiểm soát dữ liệu, thời gian hoặc tương tác. Các tài liệu kiểm thử thường dùng những tên như dummy, stub, fake, spy và mock để mô tả vai trò của đối tượng thay thế. Tuy nhiên, thư viện và framework không phải lúc nào cũng dùng các từ này theo cùng một cách. Có thư viện gọi mọi đối tượng được tạo bằng hàm `mock` là mock, có thư viện cung cấp API riêng cho stub và spy, còn có thư viện cho phép một đối tượng đảm nhiệm nhiều vai trò tùy cách cấu hình và sử dụng.

Vì vậy, không nên suy ra ý nghĩa chỉ từ tên một hàm hoặc lớp trong thư viện. Hãy phân biệt khái niệm kiểm thử với API cụ thể, đọc cách thư viện hoạt động và xem kiểm thử thực sự đang xác minh điều gì. Một đối tượng được gọi là `Mock` trong mã nguồn có thể đang được dùng như stub để trả về dữ liệu định trước; một `spy` ở framework này có thể gọi triển khai thật theo mặc định, trong khi cách cấu hình ở framework khác có thể thay thế phần triển khai đó.

Trong mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, hiểu đúng các vai trò này giúp sử dụng JUnit, Mockito và các công cụ khác có chủ đích. Nó cũng hỗ trợ chu trình Red–Green–Refactor: kiểm thử tập trung vào hợp đồng của thành phần và kiểm soát phụ thuộc theo cách phù hợp với mục tiêu.

## Test double là khái niệm bao quát

Test double là một đối tượng hoặc thành phần được đưa vào thay cho phụ thuộc thật trong kiểm thử. Tên gọi này nhấn mạnh rằng đối tượng đang đóng vai trò thay thế trong một tình huống kiểm thử. Nó có thể cung cấp dữ liệu, triển khai một phần hợp đồng, ghi nhận tương tác hoặc cho phép xác minh một lời gọi.

Trong cách phân loại phổ biến của Gerard Meszaros, các vai trò thường được mô tả như sau:

| Vai trò khái niệm | Mục đích | Ví dụ |
|---|---|---|
| Dummy | Được truyền vào để đáp ứng chữ ký nhưng không được sử dụng | Một tham số giữ chỗ trong kiểm thử |
| Stub | Cung cấp câu trả lời đã định trước cho lời gọi | Dịch vụ tra cứu luôn trả về một khách hàng mẫu |
| Fake | Có triển khai đơn giản nhưng hoạt động được | Repository lưu dữ liệu trong bộ nhớ |
| Spy | Ghi nhận cách đối tượng được gọi để kiểm tra sau đó | Bộ ghi nhận số lần gửi thông báo |
| Mock | Được cấu hình với kỳ vọng về tương tác và có thể xác minh các kỳ vọng đó | Xác minh cổng thanh toán nhận đúng số tiền |

Đây là cách phân loại vai trò, không phải danh sách tên lớp mà mọi thư viện bắt buộc phải cung cấp. Một thư viện có thể không có lớp tên `Stub` nhưng vẫn cho phép cấu hình một đối tượng để đóng vai trò stub. Tương tự, một đối tượng có thể vừa trả về dữ liệu định trước vừa ghi nhận lời gọi. Khi đọc tài liệu thư viện, hãy xác định hành vi mà API cung cấp thay vì cố ép tên API vào một nhãn lý thuyết.

## Phân biệt vai trò với tên API

Có hai câu hỏi khác nhau cần đặt ra:

1. **Về mặt kiểm thử, đối tượng đang làm nhiệm vụ gì?** Nó cung cấp câu trả lời cố định, có triển khai đơn giản, ghi nhận lời gọi hay xác minh kỳ vọng tương tác?
2. **Trong thư viện cụ thể, API nào tạo và cấu hình đối tượng đó?** API có gọi đối tượng là mock, spy, stub hay một tên chung khác? Phương thức nào cấu hình kết quả, và phương thức nào xác minh lời gọi?

Ví dụ, nếu kiểm thử cần dịch vụ tra cứu trả về khách hàng `customer-42`, mục đích có thể chỉ là cung cấp câu trả lời đã định trước. Theo vai trò khái niệm, đó là stub. Nhưng trong Mockito, nhóm có thể tạo một `mock(CustomerDirectory.class)` rồi cấu hình `when(...).thenReturn(...)`. Tên API là `mock`, trong khi cách sử dụng cụ thể đang thực hiện vai trò stub.

Ngược lại, nếu kiểm thử cần xác minh dịch vụ gửi thông báo được gọi đúng một lần sau khi đơn hàng xác nhận, nhóm đang kiểm tra một tương tác có ý nghĩa. Khi đó API xác minh lời gọi có thể được dùng để thực hiện vai trò mock hoặc spy tùy thư viện và cấu hình.

Không nên viết tài liệu nội bộ theo kiểu “hàm `mock()` luôn tạo mock theo định nghĩa học thuật” hoặc “mọi spy đều gọi phương thức thật”. Những kết luận này phụ thuộc API và cấu hình cụ thể.

## Cách Mockito sử dụng mock, stub và spy

Mockito là thư viện phổ biến trong hệ sinh thái Java. JUnit tổ chức và chạy kiểm thử; Mockito hỗ trợ tạo đối tượng thay thế, cấu hình kết quả và xác minh tương tác.

### Tạo mock và cấu hình hành vi trả về

Ví dụ, một dịch vụ tính điểm thành viên phụ thuộc vào `MemberDirectory`:

```java
interface MemberDirectory {
    Member findById(String memberId);
}

final class LoyaltyService {
    private final MemberDirectory directory;

    LoyaltyService(MemberDirectory directory) {
        this.directory = directory;
    }

    int pointsFor(String memberId) {
        Member member = directory.findById(memberId);
        return member.points();
    }
}
```

Trong kiểm thử:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class LoyaltyServiceTest {
    @Test
    void returnsPointsForTheRequestedMember() {
        MemberDirectory directory = mock(MemberDirectory.class);
        Member member = new Member("customer-42", 120);
        when(directory.findById("customer-42")).thenReturn(member);

        LoyaltyService service = new LoyaltyService(directory);

        assertEquals(120, service.pointsFor("customer-42"));
    }
}
```

Ở đây `mock(MemberDirectory.class)` tạo một mock theo tên API của Mockito. Câu lệnh `when(...).thenReturn(...)` cấu hình phản hồi định trước, nên đối tượng đang thực hiện vai trò stub đối với lời gọi `findById`. Assertion kiểm tra kết quả công khai mà `LoyaltyService` trả về.

### Xác minh tương tác

Nếu yêu cầu quy định một tương tác là bắt buộc, Mockito có thể xác minh lời gọi:

```java
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.times;

verify(directory, times(1)).findById("customer-42");
```

Lúc này kiểm thử đang xác minh rằng dịch vụ đã gọi phụ thuộc với đúng mã khách hàng. Chỉ nên làm vậy khi lời gọi là một phần của hành vi cần bảo vệ. Nếu điều quan trọng chỉ là kết quả điểm thành viên, xác minh thêm mọi lời gọi nội bộ có thể làm kiểm thử phụ thuộc vào cách triển khai.

### Dùng spy trong Mockito

Mockito cũng có `spy()` để tạo spy dựa trên một đối tượng thật. Spy thường gọi phương thức thật theo mặc định và cho phép ghi nhận hoặc thay thế một số hành vi. Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

List<String> names = spy(new ArrayList<>());
names.add("An");

verify(names).add("An");
```

Trong ví dụ này, lời gọi `add` vẫn thực hiện hành vi của `ArrayList`, đồng thời spy cho phép xác minh lời gọi. Khi cần thay thế một phương thức trên spy, cần chú ý cách stubbing. Với phương thức có thể thực thi tác dụng phụ khi được gọi, Mockito thường khuyến nghị dạng `doReturn(...).when(spy)...` thay vì `when(spy.method()).thenReturn(...)`, vì dạng thứ hai có thể gọi phương thức thật ngay trong lúc cấu hình.

```java
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.junit.jupiter.api.Assertions.assertEquals;

final class Counter {
    int count() {
        return 1;
    }
}

Counter spyCounter = spy(new Counter());
doReturn(10).when(spyCounter).count();
assertEquals(10, spyCounter.count());
```

Đoạn mã minh họa cách thay kết quả của một phương thức trên spy. `doReturn` giúp tránh gọi phương thức thật ngay trong lúc cấu hình. Hãy kiểm tra tài liệu Mockito và kiểu đối tượng đang dùng trước khi áp dụng.

## Cách Python `unittest.mock` đặt tên

Trong thư viện chuẩn `unittest.mock` của Python, các lớp thường gặp là `Mock` và `MagicMock`. Chúng không tạo thành một hệ thống lớp riêng tương ứng một-một với dummy, stub, fake, spy và mock trong cách phân loại vai trò.

Ví dụ dùng `Mock` để cung cấp phản hồi định trước:

```python
from unittest.mock import Mock

directory = Mock()
directory.find_by_id.return_value = {"id": "customer-42", "points": 120}

member = directory.find_by_id("customer-42")

assert member["points"] == 120
directory.find_by_id.assert_called_once_with("customer-42")
```

Đối tượng `Mock` vừa trả về dữ liệu được cấu hình qua `return_value`, vừa ghi nhận lời gọi để assertion kiểm tra. Trong ví dụ này, nó cung cấp vai trò stub và hỗ trợ xác minh tương tác. Tên lớp vẫn là `Mock`.

`unittest.mock` còn có `side_effect` để trả về kết quả khác nhau, ném ngoại lệ hoặc gọi hàm khi được sử dụng; `spec` và `autospec` giúp giới hạn API theo đối tượng thật; `wraps` cho phép bọc một đối tượng hoặc hàm. Những khả năng này thay đổi cách đối tượng hoạt động, vì vậy hãy đọc tài liệu của đúng API thay vì chỉ dựa vào tên `Mock`.

## Cách Jest đặt tên mock function và spy

Trong Jest, `jest.fn()` tạo một mock function có thể được cấu hình bằng `mockReturnValue()` hoặc `mockImplementation()`, đồng thời ghi nhận thông tin lời gọi:

```javascript
const lookupMember = jest.fn();
lookupMember.mockReturnValue({ id: "customer-42", points: 120 });

const member = lookupMember("customer-42");

expect(member.points).toBe(120);
expect(lookupMember).toHaveBeenCalledWith("customer-42");
expect(lookupMember).toHaveBeenCalledTimes(1);
```

Jest gọi đây là mock function. Trong tình huống này, hàm được cấu hình để trả dữ liệu định trước và cũng ghi nhận lời gọi. Theo vai trò kiểm thử, nó đang thực hiện cả việc stub phản hồi và theo dõi tương tác.

`jest.spyOn(object, methodName)` tạo spy trên phương thức của đối tượng. Theo mặc định, spy vẫn gọi triển khai gốc; có thể thay hành vi bằng `mockImplementation()` hoặc `mockReturnValue()`. Sau khi kiểm thử, dùng `mockRestore()` hoặc cơ chế dọn dẹp phù hợp để khôi phục phương thức nếu cần.

```javascript
const notifier = {
  send(message) {
    return `sent: ${message}`;
  }
};

const sendSpy = jest.spyOn(notifier, "send");
const result = notifier.send("Order confirmed");

expect(result).toBe("sent: Order confirmed");
expect(sendSpy).toHaveBeenCalledWith("Order confirmed");

sendSpy.mockRestore();
```

Ví dụ cho thấy spy của Jest vẫn gọi phương thức gốc khi chưa thay thế implementation. Đây là hành vi cụ thể của Jest; không được mặc định mọi thư viện có spy hoạt động giống hệt.

## So sánh cách dùng thuật ngữ giữa các công cụ

| Khái niệm hoặc mục đích | Mockito (Java) | Python `unittest.mock` | Jest (JavaScript) |
|---|---|---|---|
| Tạo đối tượng/hàm thay thế | `mock(Class)` | `Mock()` hoặc `MagicMock()` | `jest.fn()` hoặc `jest.mock()` |
| Cấu hình giá trị trả về | `when(...).thenReturn(...)` | `.return_value = ...` | `.mockReturnValue(...)` |
| Cấu hình hành vi tùy chỉnh | `thenAnswer(...)` hoặc `doAnswer(...)` | `.side_effect = ...` | `.mockImplementation(...)` |
| Xác minh lời gọi | `verify(...)` | `assert_called...` | `toHaveBeenCalled...` |
| Theo dõi phương thức thật | `spy(realObject)` | Có thể dùng `wraps` hoặc cấu hình phù hợp | `jest.spyOn(object, method)` |
| Fake có triển khai đơn giản | Thường tự viết lớp fake | Thường tự viết lớp fake | Thường tự viết lớp fake |

Bảng chỉ nêu các API tiêu biểu, không phải ánh xạ chính xác một-một giữa các thuật ngữ. Cách tạo đối tượng, phạm vi thay thế, hành vi mặc định, cơ chế khôi phục và cách xác minh còn phụ thuộc phiên bản và cấu hình. Đọc tài liệu chính thức của thư viện đang dùng trước khi dựa vào một chi tiết cụ thể.

## Cùng một đối tượng có thể đảm nhiệm nhiều vai trò

Các vai trò dummy, stub, fake, spy và mock mô tả cách đối tượng được dùng trong một kiểm thử. Chúng không phải lúc nào cũng là những lớp tách biệt về mặt kỹ thuật.

Ví dụ, một `Mock` trong Python có thể:

- Trả về một khách hàng mẫu khi được gọi — vai trò stub.
- Ghi nhận số lần được gọi và các tham số — vai trò spy theo nghĩa ghi nhận lời gọi.
- Cho phép assertion rằng nó được gọi với mã khách hàng cụ thể — vai trò xác minh tương tác.

Điều đó không có nghĩa cần đổi tên đối tượng thành ba loại khác nhau. Khi mô tả kiểm thử, hãy nói rõ mục đích: “đối tượng thay thế cung cấp dữ liệu khách hàng định trước và ghi nhận lời gọi tra cứu”. Cách diễn đạt này chính xác hơn việc tranh luận chỉ dựa trên tên API.

Một fake repository cũng có thể ghi lại các thao tác nếu điều đó là một phần triển khai của nó. Tuy nhiên, nếu kiểm thử bắt đầu xác minh quá nhiều chi tiết ghi nhận bên trong fake, hãy xem xét liệu những xác nhận đó có thực sự thuộc hành vi của thành phần đang kiểm thử hay không.

## Chọn test double theo mục đích, không theo tên gọi

Trước khi tạo đối tượng thay thế, hãy xác định vấn đề cần giải quyết:

| Câu hỏi | Lựa chọn thường phù hợp |
|---|---|
| Chỉ cần một tham số giữ chỗ và không sử dụng? | Dummy hoặc giá trị đơn giản |
| Cần phụ thuộc trả về một phản hồi xác định? | Stub hoặc API mock được cấu hình trả về dữ liệu |
| Cần một triển khai đơn giản có trạng thái và hoạt động được? | Fake tự viết, ví dụ repository trong bộ nhớ |
| Cần biết một lời gọi có xảy ra với tham số nào? | Spy hoặc mock có cơ chế ghi nhận và xác minh |
| Cần bảo vệ một tương tác bắt buộc ở ranh giới? | Mock hoặc spy theo khả năng của thư viện |
| Cần kiểm tra tích hợp với hệ thống thật? | Kiểm thử tích hợp, không chỉ dựa vào test double |

Hãy ưu tiên kiểm tra kết quả và trạng thái có ý nghĩa. Xác minh tương tác khi tương tác đó là một phần của hợp đồng, chẳng hạn không gửi thanh toán hai lần hoặc phát sự kiện sau khi đơn hàng được xác nhận. Tránh mock mọi phụ thuộc và xác minh mọi lời gọi nội bộ, vì điều đó làm kiểm thử dễ hỏng khi refactor.

## Đọc tài liệu thư viện trước khi dùng

Khi áp dụng một framework hoặc phiên bản mới, hãy kiểm tra các khía cạnh sau:

1. **Định nghĩa API:** hàm hoặc lớp tạo ra đối tượng nào? Đối tượng có thay thế toàn bộ phương thức hay chỉ ghi nhận lời gọi?
2. **Hành vi mặc định:** lời gọi chưa được cấu hình trả về gì? Phương thức gốc có được thực thi không?
3. **Cấu hình phản hồi:** dùng return value, callback, side effect hay exception như thế nào?
4. **Xác minh:** cách kiểm tra số lần gọi, thứ tự gọi và tham số là gì?
5. **Khôi phục và dọn dẹp:** spy hoặc mock có sửa đối tượng dùng chung không? Khi nào cần restore/reset?
6. **Giới hạn:** có thể thay thế phương thức tĩnh, final, module hoặc đối tượng bất đồng bộ không? Cần plugin hay cấu hình nào?
7. **Phiên bản:** hành vi và cú pháp có thay đổi giữa các phiên bản mà dự án đang sử dụng không?

Không dựa vào một bài hướng dẫn của phiên bản khác nếu dự án đang dùng phiên bản mới hơn. Cũng không nên kết luận một thư viện “không hỗ trợ spy” chỉ vì API không có lớp tên `Spy`; khả năng ghi nhận lời gọi có thể được cung cấp theo cách khác.

## Những nhầm lẫn thường gặp

- **Đồng nhất tên API với vai trò khái niệm:** `mock()` của Mockito có thể được cấu hình để đóng vai trò stub. Hãy mô tả cả API lẫn mục đích sử dụng.
- **Cho rằng spy luôn gọi phương thức thật:** hành vi mặc định phụ thuộc thư viện và cách cấu hình. Kiểm tra tài liệu và ví dụ của đúng framework.
- **Cho rằng stub và mock luôn là hai lớp khác nhau:** một đối tượng có thể vừa cung cấp phản hồi vừa ghi nhận tương tác.
- **Gọi fake là dữ liệu giả:** fake test double là triển khai đơn giản có thể hoạt động; dữ liệu mẫu là đầu vào kiểm thử. Hai khái niệm khác nhau.
- **Dùng mock để kiểm tra mọi chi tiết:** xác minh nội bộ không thuộc hợp đồng làm kiểm thử mong manh và cản trở refactor.
- **Quên khôi phục spy:** phương thức đã bị thay thế có thể ảnh hưởng kiểm thử khác nếu dùng chung đối tượng hoặc trạng thái.
- **Tin rằng fake thay thế được kiểm thử tích hợp:** fake không xác minh truy vấn, giao thức hoặc cấu hình của hệ thống thật.
- **Áp dụng cú pháp của thư viện này cho thư viện khác:** `when(...).thenReturn(...)`, `.return_value` và `.mockReturnValue(...)` có mục đích tương tự nhưng không cùng cú pháp hay mọi hành vi phụ trợ.

## Checklist trước khi sử dụng test double

- [ ] Đã xác định phụ thuộc nào cần thay thế và vì sao.
- [ ] Đã xác định đối tượng cần cung cấp dữ liệu, triển khai đơn giản hay ghi nhận/xác minh tương tác.
- [ ] Đã phân biệt vai trò kiểm thử với tên API cụ thể của thư viện.
- [ ] Đã kiểm tra hành vi mặc định của mock hoặc spy trong phiên bản đang dùng.
- [ ] Chỉ xác minh tương tác thuộc hợp đồng cần bảo vệ.
- [ ] Có cơ chế khôi phục hoặc dọn dẹp nếu đối tượng thay thế sửa trạng thái dùng chung.
- [ ] Không dùng fake để thay cho kiểm thử tích hợp với hệ thống thật.
- [ ] Kiểm thử vẫn tập trung vào hành vi quan sát được và có thể refactor an toàn.

## Kết luận

Dummy, stub, fake, spy và mock là những vai trò khái niệm giúp mô tả cách đối tượng thay thế được sử dụng trong kiểm thử. Tên API của Mockito, Python `unittest.mock` và Jest không ánh xạ một-một với các vai trò đó; cùng một đối tượng có thể vừa trả về dữ liệu định trước vừa ghi nhận tương tác. Hãy xác định mục đích kiểm thử trước, đọc hành vi của đúng thư viện và phiên bản, rồi chọn API phù hợp. Cách tiếp cận này giúp cô lập phụ thuộc đúng mức, giữ assertion có ý nghĩa và hỗ trợ refactor mà không khóa kiểm thử vào chi tiết triển khai.
