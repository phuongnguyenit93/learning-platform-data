# Dùng spy hoặc mock để kiểm tra tương tác có ý nghĩa

Trong Test-Driven Development (TDD), nhiều hành vi được thể hiện qua tác động mà thành phần tạo ra đối với hệ thống khác: gửi yêu cầu thanh toán, phát sự kiện, gửi email, ghi dữ liệu hoặc gọi một dịch vụ bên ngoài. Khi kết quả quan trọng nằm ở một tương tác như vậy, chỉ kiểm tra giá trị trả về có thể chưa đủ. Ta cần xác nhận thành phần đã cộng tác với đúng đối tượng, truyền đúng dữ liệu và thực hiện tác động theo điều kiện của hợp đồng.

**Mock** và **spy** là hai loại test double thường dùng để quan sát tương tác. Mock cho phép định nghĩa phản hồi và xác nhận những lời gọi được mong đợi. Spy bọc một đối tượng thật, cho phép đối tượng tiếp tục thực hiện hành vi thật trong khi ghi nhận lời gọi. Cả hai đều hữu ích khi kiểm tra tương tác có ý nghĩa, nhưng nếu dùng để xác nhận mọi lời gọi nội bộ, test sẽ phụ thuộc vào cách triển khai và trở nên khó bảo trì.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt kiểm thử dựa trên trạng thái với kiểm thử dựa trên tương tác.
- Nhận biết tương tác nào là một phần của hợp đồng quan sát được.
- Dùng mock để thiết lập phản hồi và xác nhận lời gọi với Mockito, JUnit 5.
- Dùng spy để quan sát một đối tượng thật và hiểu rủi ro của partial mocking.
- Xác nhận đối số, số lần gọi, điều kiện không gọi và thứ tự gọi khi thứ tự có ý nghĩa nghiệp vụ.
- Tránh kiểm tra helper, getter hoặc chi tiết nội bộ khiến test dễ vỡ khi refactor.
- Kết hợp mock/spy với fake, stub và kiểm thử tích hợp ở đúng ranh giới.

## 1. Khi nào cần kiểm tra tương tác?

Một kiểm thử dựa trên trạng thái xác nhận kết quả sau hành động: giá trị trả về, trạng thái đối tượng hoặc dữ liệu có thể đọc được. Một kiểm thử dựa trên tương tác xác nhận một thành phần đã giao tiếp với collaborator theo cách được hợp đồng yêu cầu.

Ví dụ, sau khi phát hành hóa đơn, hệ thống phải gửi email đến địa chỉ của người mua. Nếu chỉ kiểm tra rằng phương thức `issueReceipt()` trả về mà không ném ngoại lệ, ta chưa biết email có được gửi hay không. Nếu email là tác động mà bên sử dụng kỳ vọng, việc xác nhận lời gọi đến cổng gửi email là có ý nghĩa.

| Hành vi cần kiểm chứng | Bằng chứng phù hợp |
|---|---|
| Tính tổng giỏ hàng | Xác nhận giá trị tổng tiền trả về |
| Đơn hàng chuyển sang `PAID` | Đọc trạng thái sau thao tác hoặc kiểm tra dữ liệu qua repository phù hợp |
| Cổng thanh toán nhận đúng số tiền | Xác nhận lời gọi ở ranh giới `PaymentGateway` |
| Email biên nhận được gửi đến người mua | Xác nhận lời gọi `EmailGateway` với đúng người nhận và dữ liệu |
| Không gửi thông báo khi lưu biên nhận thất bại | Xác nhận collaborator gửi email không được gọi |
| Một phương thức trợ giúp nội bộ được gọi | Thường không cần kiểm tra; đó là chi tiết tổ chức mã |

Không phải mọi lời gọi đều là hành vi cần xác nhận. Hãy đặt câu hỏi: **bên gọi hoặc hệ thống bên ngoài có thể nhận biết và dựa vào tương tác này không?** Nếu có, nó có thể thuộc hợp đồng. Nếu lời gọi chỉ là cách lớp đang chia nhỏ công việc, test nên tập trung vào kết quả cuối cùng.

### Kiểm thử trạng thái và kiểm thử tương tác bổ sung cho nhau

Hai cách kiểm thử không loại trừ nhau. Một dịch vụ có thể cần cả hai: xác nhận trạng thái nghiệp vụ đã thay đổi và xác nhận thông điệp được gửi đến một hệ thống ngoài. Hãy chọn bằng chứng trực tiếp nhất cho từng phần của hợp đồng.

Ví dụ, nếu hệ thống lưu hóa đơn trong cơ sở dữ liệu, một test đơn vị có thể dùng fake repository để xác nhận hóa đơn được lưu; test adapter hoặc tích hợp sẽ xác nhận dữ liệu thực sự được ghi đúng vào cơ sở dữ liệu. Nếu hệ thống gửi email, test đơn vị có thể xác nhận cổng email nhận đúng nội dung; một kiểm thử adapter riêng có thể xác nhận cách kết nối với nhà cung cấp email.

## 2. Phân biệt mock, spy và các test double khác

Test double là đối tượng thay thế được dùng trong kiểm thử để kiểm soát hoặc quan sát một cộng tác viên. Một số loại thường gặp:

| Loại | Vai trò chính | Dùng khi |
|---|---|---|
| Dummy | Được truyền vào để đáp ứng chữ ký nhưng không được sử dụng | Một tham số bắt buộc không liên quan đến tình huống test |
| Stub | Trả về dữ liệu định trước | Cần kiểm soát kết quả của phụ thuộc để đi vào một nhánh |
| Fake | Có triển khai đơn giản nhưng hoạt động được | Cần lưu và đọc dữ liệu trong bộ nhớ thay cho cơ sở dữ liệu thật |
| Mock | Ghi nhận và xác nhận tương tác được mong đợi | Lời gọi bên ngoài là một phần của hợp đồng |
| Spy | Bọc một đối tượng thật, thực hiện hành vi thật và ghi nhận lời gọi | Cần quan sát một đối tượng thật hoặc thay thế có chọn lọc một phần hành vi |

Trong thực tế, một framework như Mockito có thể tạo mock, stub hành vi trên mock và tạo spy. Các thuật ngữ mô tả vai trò trong test; một đối tượng có thể vừa được cấu hình trả dữ liệu vừa được xác minh lời gọi.

### Mock

Mock thường không thực hiện logic thật của collaborator. Test thiết lập kết quả mong đợi rồi xác nhận cách đối tượng đang kiểm thử sử dụng mock. Nếu không cấu hình, mock có thể trả giá trị mặc định như `null`, `false`, `0` hoặc collection rỗng tùy kiểu và cấu hình framework. Vì vậy, hãy thiết lập phản hồi cần thiết một cách rõ ràng.

### Spy

Spy bọc một instance thật. Những lời gọi chưa được stub thường chuyển tiếp đến đối tượng thật, còn framework ghi nhận tương tác để test có thể xác minh. Điều đó có nghĩa lời gọi qua spy có thể thực hiện I/O hoặc thay đổi trạng thái thật. Chỉ dùng spy khi ta thực sự muốn giữ hành vi thật đó.

### Khác biệt trong cách chọn

- Dùng **stub** khi điều cần thiết là cung cấp một kết quả đã biết.
- Dùng **mock** khi cần xác nhận một tác động hoặc lời gọi thuộc hợp đồng.
- Dùng **spy** khi cần quan sát đối tượng thật hoặc thay thế có chọn lọc một phần hành vi của nó.
- Dùng **fake** khi một triển khai nhỏ trong bộ nhớ thể hiện hành vi đủ thực tế và dễ kiểm soát.

Không cần mock value object, DTO hoặc đối tượng miền thuần chỉ để kiểm tra getter. Những đối tượng này thường nên được tạo thật để test phản ánh cách ứng dụng sử dụng chúng.

## 3. Chuẩn bị Mockito với JUnit 5

Ví dụ trong bài dùng Java, JUnit Jupiter 5 và Mockito. Với Gradle, dự án thường cần các dependency tương ứng cho JUnit Jupiter, Mockito và Mockito JUnit Jupiter extension. Phiên bản cụ thể nên theo bộ dependency đã được dự án quản lý.

Ví dụ cấu hình Gradle:

```groovy
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:<junit-version>")
    testImplementation("org.mockito:mockito-junit-jupiter:<mockito-version>")
}

test {
    useJUnitPlatform()
}
```

Thay placeholder phiên bản bằng phiên bản được dự án phê duyệt hoặc được quản lý qua version catalog/BOM. Không thêm một phiên bản mới tùy tiện nếu dự án đã có quy ước dependency.

Trong test, dùng `@ExtendWith(MockitoExtension.class)` để Mockito khởi tạo các trường `@Mock` và quản lý session của test:

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReceiptServiceTest {
    @Mock
    private ReceiptRepository repository;

    @Mock
    private EmailGateway emailGateway;
}
```

Có thể tạo mock trực tiếp bằng `Mockito.mock(...)`, nhưng extension giúp phần chuẩn bị gọn và phát hiện một số cấu hình stub không được sử dụng theo strictness mặc định. Dù dùng cách nào, mỗi test cần có collaborator và trạng thái riêng để tránh ảnh hưởng chéo.

## 4. Ví dụ: xác nhận email biên nhận được gửi

Giả sử yêu cầu quy định: khi phát hành biên nhận, hệ thống phải lưu biên nhận trước; chỉ sau khi lưu thành công mới gửi email đến địa chỉ của người mua. Nếu việc lưu thất bại, email không được gửi.

Đây là một hành vi có tác động bên ngoài. Người mua có thể nhận email, và email phải tham chiếu đúng giao dịch. Ta sẽ xác nhận lời gọi ở ranh giới `EmailGateway`.

### Hợp đồng và các cộng tác viên

```java
record Purchase(String id, String customerEmail, long totalInCents) {}

record Receipt(String purchaseId, String recipient, long totalInCents) {}

interface ReceiptRepository {
    void save(Receipt receipt);
}

interface EmailGateway {
    void sendReceipt(String recipient, String purchaseId, long totalInCents);
}
```

Các record là dữ liệu bất biến của ví dụ. Repository và email gateway là các ranh giới cộng tác với hạ tầng.

### Dịch vụ được kiểm thử

```java
import java.util.Objects;

class ReceiptService {
    private final ReceiptRepository repository;
    private final EmailGateway emailGateway;

    ReceiptService(ReceiptRepository repository, EmailGateway emailGateway) {
        this.repository = Objects.requireNonNull(repository);
        this.emailGateway = Objects.requireNonNull(emailGateway);
    }

    void issueFor(Purchase purchase) {
        Receipt receipt = new Receipt(
                purchase.id(),
                purchase.customerEmail(),
                purchase.totalInCents());

        repository.save(receipt);
        emailGateway.sendReceipt(
                receipt.recipient(),
                receipt.purchaseId(),
                receipt.totalInCents());
    }
}
```

Dịch vụ thể hiện thứ tự trong hợp đồng: lưu biên nhận trước, gửi email sau. Nó nhận collaborator qua constructor nên test có thể truyền mock mà không cần cơ sở dữ liệu hoặc nhà cung cấp email thật.

### Xác nhận tương tác và đối số

```java
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReceiptServiceTest {
    @Mock
    ReceiptRepository repository;

    @Mock
    EmailGateway emailGateway;

    @Test
    void savesReceiptBeforeSendingItToThePurchaser() {
        ReceiptService service = new ReceiptService(repository, emailGateway);
        Purchase purchase = new Purchase("PUR-42", "buyer@example.test", 12500);
        Receipt expectedReceipt = new Receipt("PUR-42", "buyer@example.test", 12500);

        service.issueFor(purchase);

        InOrder order = inOrder(repository, emailGateway);
        order.verify(repository).save(expectedReceipt);
        order.verify(emailGateway).sendReceipt(
                "buyer@example.test", "PUR-42", 12500);
    }
}
```

Test xác nhận ba điểm quan trọng:

1. Repository nhận một biên nhận có đúng mã giao dịch, người nhận và số tiền.
2. Email gateway nhận đúng người nhận và dữ liệu giao dịch.
3. Việc lưu diễn ra trước khi gửi email, vì hợp đồng yêu cầu chỉ thông báo sau khi biên nhận đã được lưu.

Mockito `verify(mock).method(...)` mặc định xác nhận lời gọi phù hợp xuất hiện đúng một lần. `InOrder` được dùng ở đây vì thứ tự là một phần của yêu cầu. Nếu thứ tự gọi không có ý nghĩa đối với bên ngoài, chỉ xác minh từng tương tác riêng lẻ; không thêm `InOrder` để ràng buộc thứ tự nội bộ một cách tùy tiện.

### Xác nhận email không được gửi khi lưu thất bại

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

class ReceiptStorageException extends RuntimeException {}

@ExtendWith(MockitoExtension.class)
class ReceiptFailureTest {
    @Mock
    ReceiptRepository repository;

    @Mock
    EmailGateway emailGateway;

    @Test
    void doesNotSendEmailWhenReceiptCannotBeSaved() {
        doThrow(new ReceiptStorageException())
                .when(repository).save(any(Receipt.class));

        ReceiptService service = new ReceiptService(repository, emailGateway);
        Purchase purchase = new Purchase("PUR-43", "buyer@example.test", 9800);

        assertThrows(
                ReceiptStorageException.class,
                () -> service.issueFor(purchase));

        verifyNoInteractions(emailGateway);
    }
}
```

Vì `save` là phương thức `void`, Mockito dùng dạng `doThrow(...).when(mock).method(...)` để cấu hình lỗi. Test xác nhận ngoại lệ được truyền lên và email gateway không nhận lời gọi nào. Đây là tương tác có ý nghĩa vì gửi email khi chưa lưu được biên nhận sẽ thông báo sai trạng thái cho người mua.

## 5. Xác nhận đối số được truyền

Một lời gọi đúng phương thức nhưng sai dữ liệu vẫn có thể vi phạm hợp đồng. Ví dụ, gửi email đúng API nhưng nhầm người nhận hoặc số tiền là lỗi nghiệp vụ. Có thể xác nhận đối số trực tiếp khi giá trị đã biết:

```java
verify(emailGateway).sendReceipt("buyer@example.test", "PUR-42", 12500);
```

Khi cần kiểm tra một đối tượng được tạo bên trong phương thức, dùng `ArgumentCaptor` để lấy đối số mà mock đã nhận:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

ArgumentCaptor<Receipt> captor = ArgumentCaptor.forClass(Receipt.class);

service.issueFor(purchase);

verify(repository).save(captor.capture());
assertEquals(expectedReceipt, captor.getValue());
```

`ArgumentCaptor` hữu ích khi đối số là đối tượng được xây dựng trong dịch vụ hoặc khi cần kiểm tra một vài thuộc tính cụ thể. Nếu giá trị mong đợi đơn giản và đã biết, truyền trực tiếp vào `verify` thường ngắn gọn hơn.

Không nên dùng captor để kiểm tra mọi trường nội bộ của một DTO nếu bên nhận chỉ cam kết một phần dữ liệu. Xác nhận những thuộc tính mà collaborator cần để thực hiện hợp đồng. Nếu đối tượng là record hoặc value object có equality phù hợp, so sánh cả giá trị có thể rõ ràng hơn.

## 6. Xác nhận số lần gọi và điều kiện không gọi

Số lần tương tác chỉ nên được kiểm tra khi nó có ý nghĩa đối với hành vi. Ví dụ, một khoản thanh toán không được thu hai lần; một email biên nhận chỉ được gửi một lần; một yêu cầu không hợp lệ không được gọi gateway.

Mockito cung cấp các cách xác nhận phổ biến:

| Cách viết | Ý nghĩa |
|---|---|
| `verify(gateway).charge(...)` | Lời gọi phù hợp xuất hiện đúng một lần |
| `verify(gateway, times(2)).charge(...)` | Lời gọi xuất hiện đúng hai lần |
| `verify(gateway, never()).charge(...)` | Lời gọi không xảy ra |
| `verify(gateway, atLeastOnce()).charge(...)` | Có ít nhất một lần gọi |
| `verify(gateway, atMost(2)).charge(...)` | Không quá hai lần gọi |
| `verifyNoInteractions(gateway)` | Không có tương tác nào với mock |

Ví dụ, nếu hợp đồng quy định thao tác xác thực đầu vào phải kết thúc trước khi gửi yêu cầu thanh toán:

```java
verify(paymentGateway, never()).charge(anyString(), anyLong());
```

Nếu hợp đồng quy định gửi đúng một yêu cầu, `verify(paymentGateway).charge(orderId, amount)` đã diễn đạt điều đó. Không cần dùng `times(1)` trừ khi cách viết tường minh giúp người đọc hiểu hơn.

### Không lạm dụng `verifyNoMoreInteractions`

`verifyNoMoreInteractions(mock)` buộc test xác nhận rằng không còn bất kỳ lời gọi nào khác trên mock ngoài các lời gọi đã verify. Điều này có thể hữu ích khi hợp đồng thật sự cấm mọi tương tác bổ sung, nhưng dùng nó trong mọi test sẽ làm test nhạy cảm với thay đổi triển khai vô hại.

Ví dụ, thêm một lần gọi `metrics.recordSuccess()` có thể không thay đổi hành vi nghiệp vụ nhưng làm test thất bại nếu test đang cấm mọi tương tác khác trên một collaborator dùng chung. Hãy xác nhận những lời gọi quan trọng bằng `verify` cụ thể. Chỉ dùng `verifyNoMoreInteractions` khi sự vắng mặt của mọi tương tác bổ sung là yêu cầu rõ ràng.

## 7. Xác nhận thứ tự gọi khi thứ tự thuộc hợp đồng

Thứ tự tương tác quan trọng khi một bước chỉ được xảy ra sau khi bước trước thành công. Ví dụ:

- Lưu biên nhận trước khi gửi email.
- Xác thực quyền trước khi truy cập dữ liệu nhạy cảm.
- Kiểm tra số dư trước khi ghi nhận giao dịch ghi nợ.
- Gửi yêu cầu thanh toán trước khi đánh dấu đơn là đã thanh toán.

`InOrder` cho phép xác nhận thứ tự giữa các mock:

```java
InOrder order = inOrder(repository, emailGateway);
order.verify(repository).save(expectedReceipt);
order.verify(emailGateway).sendReceipt(recipient, purchaseId, amountInCents);
```

Không nên xác minh thứ tự chỉ vì mã hiện tại gọi A rồi B. Hãy hỏi liệu đổi thứ tự có làm vi phạm hợp đồng hay tạo tác động sai không. Nếu cả hai lời gọi độc lập và bên ngoài không quan sát được thứ tự, xác minh riêng từng lời gọi sẽ bền vững hơn.

## 8. Dùng spy để quan sát đối tượng thật

Spy bọc một instance thật và ghi nhận lời gọi trong khi vẫn chuyển tiếp các phương thức chưa được stub đến đối tượng thật. Ví dụ đơn giản với collection:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

import java.util.ArrayList;
import java.util.List;

List<String> names = spy(new ArrayList<>());

names.add("Lan");

assertEquals("Lan", names.get(0));
verify(names).add("Lan");
```

Lời gọi `add` và `get` thực hiện hành vi thật của `ArrayList`; spy cho phép xác nhận rằng `add("Lan")` đã được gọi. Trong test ứng dụng, spy đôi khi hữu ích để quan sát một collaborator thật mà ta vẫn muốn giữ hành vi của nó.

### Stub một phương thức trên spy

Khi cần thay thế một phương thức cụ thể nhưng giữ các phương thức khác hoạt động thật, Mockito có thể dùng `doReturn(...).when(spy).method(...)`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;

import java.util.ArrayList;
import java.util.List;

List<String> names = spy(new ArrayList<>());
doReturn(0).when(names).size();

names.add("Lan");

assertEquals("Lan", names.get(0));
assertEquals(0, names.size());
```

Ví dụ này chỉ minh họa kỹ thuật: `size()` bị thay bằng kết quả giả, trong khi `add()` và `get()` vẫn chạy thật. Trạng thái quan sát được có thể trở nên không nhất quán vì một phần hành vi đã bị thay thế. Trong test nghiệp vụ, hãy dùng spy có mục tiêu và tránh tạo ra đối tượng giả nửa thật nửa giả khó hiểu.

Với spy, cách viết `when(spy.method()).thenReturn(value)` có thể gọi phương thức thật ngay trong lúc thiết lập stub. Nếu lời gọi thật có side effect hoặc ném ngoại lệ, việc thiết lập test có thể gây vấn đề. Dạng `doReturn(value).when(spy).method()` tránh gọi phương thức thật trong bước stub.

### Khi nào nên dùng spy?

Spy có thể hữu ích khi:

- Cần quan sát một đối tượng thật đã có hành vi phù hợp.
- Đang kiểm thử mã cũ khó thay đổi và cần thay thế có chọn lọc một phương thức phụ thuộc.
- Một số phương thức cần chạy thật, còn một lời gọi cụ thể cần được kiểm soát trong test.

Hãy cân nhắc refactor để tách phụ thuộc nếu spy xuất hiện thường xuyên. Việc phải stub nhiều phương thức của chính lớp đang kiểm thử thường là dấu hiệu trách nhiệm bị trộn lẫn hoặc ranh giới cộng tác chưa rõ.

## 9. Vì sao không nên mock đối tượng đang được kiểm thử?

Đối tượng đang được kiểm thử (system under test, SUT) cần thực thi logic thật để test có thể đánh giá hành vi. Nếu mock chính SUT, test chỉ xác nhận cấu hình của mock hoặc lời gọi do test tự tạo, không kiểm tra logic cần bảo vệ.

Thông thường:

- Tạo SUT thật.
- Mock hoặc fake các collaborator ở ranh giới cần kiểm soát.
- Cung cấp đầu vào thật hoặc value object thật.
- Xác nhận kết quả và các tương tác có ý nghĩa.

Ví dụ `ReceiptService` ở trên được tạo thật; chỉ `ReceiptRepository` và `EmailGateway` là mock. Nhờ vậy, test chạy quy tắc tạo biên nhận và điều phối thứ tự thật của dịch vụ.

## 10. Tránh kiểm thử gắn chặt vào chi tiết triển khai

Một test dựa quá nhiều vào tương tác có thể thất bại khi cấu trúc mã thay đổi dù hành vi không đổi. Những dấu hiệu thường gặp:

- Xác nhận một helper private được gọi đúng số lần.
- Xác nhận mọi lời gọi getter để kiểm tra cách lớp đọc dữ liệu.
- Xác nhận thứ tự gọi các collaborator mà thứ tự không có ý nghĩa bên ngoài.
- Mock tất cả đối tượng, kể cả value object và lớp miền thuần.
- Dùng `verifyNoMoreInteractions` trên mọi mock.
- Kiểm tra một phương thức được gọi thay vì kết quả mà người dùng nhận được.

Ví dụ, nếu `ReceiptService` chuyển phần tạo biên nhận sang `ReceiptFactory`, test hành vi không nên thất bại chỉ vì factory mới được gọi. Điều quan trọng là repository nhận biên nhận đúng và email được gửi đúng theo hợp đồng.

### Ưu tiên kiểm tra ranh giới bên ngoài

Mock thường có giá trị nhất ở ranh giới giao tiếp: cổng thanh toán, email, message publisher, client HTTP hoặc hệ thống lưu trữ. Ở bên trong một mô hình miền, đối tượng thật thường đơn giản và giúp test ít phụ thuộc vào cấu trúc.

Nếu một dịch vụ cần nhiều mock, hãy xem lại trách nhiệm của nó. Có thể dịch vụ đang điều phối quá nhiều việc, hoặc test đang kiểm tra một quy trình lớn ở phạm vi đơn vị. Đôi khi một test tích hợp nhỏ với fake repository hoặc adapter thật sẽ diễn đạt hành vi rõ hơn một test có hàng chục mock.

## 11. Kiểm tra lỗi của collaborator

Tương tác không chỉ là lời gọi thành công. Hành vi của thành phần có thể phụ thuộc vào kết quả hoặc lỗi do collaborator trả về.

Ví dụ, khi gateway thanh toán từ chối giao dịch, dịch vụ phải giữ đơn ở trạng thái chưa thanh toán. Có thể dùng stub để cấu hình phản hồi và mock để xác nhận không có lời gọi đánh dấu đã thanh toán:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

// Giả sử các biến paymentGateway, orderRepository và service đã được chuẩn bị.
when(paymentGateway.charge(orderId, amountInCents))
        .thenReturn(PaymentResult.DECLINED);

CheckoutResult result = service.checkout(orderId, amountInCents);

assertEquals(CheckoutResult.PAYMENT_DECLINED, result);
verify(orderRepository, never()).markPaid(orderId);
```

Test xác nhận cả kết quả trả về và việc không tạo tác động trái với kết quả từ gateway. Nếu hợp đồng yêu cầu retry khi timeout, hãy mô tả chính sách retry rõ ràng và xác nhận số lần gọi cùng điều kiện dừng. Không giả định mọi lỗi đều được retry.

### Lỗi khi gọi collaborator

Nếu collaborator ném ngoại lệ, test có thể xác nhận cách SUT truyền lỗi lên, chuyển đổi nó hoặc giữ trạng thái. Dùng `doThrow` cho phương thức `void`, hoặc `when(...).thenThrow(...)` cho phương thức có giá trị trả về:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verifyNoInteractions;

// Giả sử repository, emailGateway, service và purchase đã được chuẩn bị.
doThrow(new ReceiptStorageException())
        .when(repository).save(any(Receipt.class));

assertThrows(
        ReceiptStorageException.class,
        () -> service.issueFor(purchase));

verifyNoInteractions(emailGateway);
```

Hãy kiểm tra ngoại lệ cụ thể theo hợp đồng và xác nhận side effect không xảy ra nếu đó là quy tắc. Tránh chấp nhận `Exception.class` chỉ để test xanh.

## 12. Tương tác bất đồng bộ

Một số collaborator xử lý yêu cầu bất đồng bộ: publish event, đẩy message vào queue hoặc khởi chạy tác vụ nền. Trong trường hợp đó, lời gọi phương thức có thể chỉ xác nhận yêu cầu đã được gửi, chưa chứng minh tác vụ đã hoàn tất.

Hãy phân biệt rõ hợp đồng:

- Nếu hợp đồng chỉ yêu cầu publish một sự kiện, xác nhận publisher nhận đúng sự kiện.
- Nếu hợp đồng yêu cầu tác vụ hoàn tất trước khi trả về, cần chờ hoặc lấy kết quả theo API bất đồng bộ rồi xác nhận kết quả.
- Nếu hợp đồng quy định retry hoặc xử lý trùng lặp, kiểm tra số lần gửi, idempotency key hoặc kết quả cuối cùng theo chính sách.

Không dùng `Thread.sleep` với khoảng thời gian tùy ý để chờ tác vụ. Dùng `Future`, `CompletionStage`, latch hoặc cơ chế chờ theo điều kiện có timeout phù hợp. Test cần kết thúc có giới hạn và tạo lại được tình huống.

Không nên kiểm tra mọi lần gọi callback nội bộ nếu bên sử dụng chỉ quan tâm một sự kiện cuối cùng. Hãy xác định ranh giới quan sát phù hợp với giao thức bất đồng bộ.

## 13. Mock không thay thế kiểm thử tích hợp

Mock xác nhận cách SUT sử dụng một hợp đồng giả. Nó không chứng minh adapter thật gửi đúng HTTP request, câu lệnh SQL hợp lệ hoặc nhà cung cấp bên ngoài đang hoạt động.

| Loại kiểm thử | Điều được xác nhận | Công cụ hoặc cộng tác viên thường dùng |
|---|---|---|
| Unit test với mock | Logic điều phối và tương tác mà SUT yêu cầu | Mockito mock/stub |
| Unit test với fake | Hành vi với một triển khai đơn giản trong bộ nhớ | Fake repository hoặc fake gateway |
| Test adapter | Ánh xạ dữ liệu, giao thức và lỗi tại ranh giới | HTTP stub server, test database hoặc fake transport |
| Test tích hợp | Các thành phần thật hoạt động cùng nhau | Database/container, message broker hoặc sandbox |
| Test đầu-cuối | Luồng người dùng qua hệ thống | Môi trường tích hợp gần production |

Một bộ test đáng tin cậy kết hợp các phạm vi này theo rủi ro. Mock giúp test logic nhanh và có kiểm soát; test tích hợp xác nhận những hợp đồng mà mock không thể chứng minh.

## 14. Quy trình TDD khi hành vi có tương tác

Khi yêu cầu chứa một tác động bên ngoài, hãy thực hiện theo trình tự:

1. **Xác định tác động có ý nghĩa:** hệ thống cần gửi, lưu, phát hoặc yêu cầu điều gì? Bên ngoài có thể quan sát điều gì?
2. **Làm rõ dữ liệu và điều kiện:** ai nhận, payload nào, số lần nào và điều kiện nào cho phép tương tác?
3. **Đặt ranh giới collaborator:** dùng interface hoặc hợp đồng nhỏ để biểu diễn điều SUT cần.
4. **Viết test trước:** tạo SUT thật và mock collaborator; xác nhận test đỏ vì tương tác hoặc kết quả mong đợi chưa được đáp ứng.
5. **Triển khai tối thiểu:** gọi collaborator ở đúng điều kiện và truyền đúng dữ liệu.
6. **Xác nhận nhánh không tương tác:** khi điều kiện không hợp lệ hoặc bước trước thất bại, xác nhận tác động không xảy ra.
7. **Refactor:** cải thiện cấu trúc mà không làm đổi các tương tác thuộc hợp đồng.
8. **Kiểm thử ranh giới thật:** bổ sung test adapter hoặc tích hợp cho giao tiếp với nhà cung cấp, database hoặc broker.

Trong quá trình này, chỉ xác nhận thứ tự và số lần gọi khi yêu cầu có quy định. Không biến mọi chi tiết hiện tại của code thành hợp đồng kiểm thử.

## 15. Các sai lầm thường gặp

- **Mock mọi đối tượng:** test trở nên dài và phụ thuộc vào cấu trúc nội bộ. Dùng đối tượng thật cho value object và mô hình miền thuần.
- **Xác nhận helper nội bộ:** refactor nhỏ làm test thất bại dù hành vi không đổi. Xác nhận collaborator ở ranh giới công khai.
- **Không kiểm tra đối số:** phương thức được gọi nhưng truyền sai người nhận hoặc số tiền. Xác nhận dữ liệu có ý nghĩa.
- **Kiểm tra số lần gọi tùy tiện:** một lần gọi phụ trợ thêm làm test thất bại. Chỉ giới hạn số lần khi đó là quy tắc.
- **Ép thứ tự gọi:** test ràng buộc trình tự không thuộc hợp đồng. Dùng `InOrder` khi thứ tự ảnh hưởng đến kết quả hoặc side effect.
- **Lạm dụng `verifyNoMoreInteractions`:** test trở nên giòn khi thêm logging, metrics hoặc lời gọi không ảnh hưởng hợp đồng. Verify cụ thể tương tác quan trọng.
- **Dùng spy để thay thế thiết kế:** spy nhiều phương thức của SUT thường báo hiệu trách nhiệm chưa rõ. Tách collaborator và truyền từ bên ngoài.
- **Quên side effect của spy:** lời gọi thật có thể ghi file, gửi mạng hoặc thay đổi dữ liệu. Hiểu rõ hành vi thật trước khi spy.
- **Cho rằng mock chứng minh adapter hoạt động:** mock chỉ xác nhận cách SUT gọi hợp đồng. Cần test tích hợp cho giao tiếp thật.
- **Không kiểm tra nhánh lỗi:** gateway từ chối hoặc repository thất bại nhưng test chỉ kiểm tra thành công. Thêm ví dụ cho các kết quả quan trọng.

## 16. Checklist kiểm tra tương tác có ý nghĩa

Trước khi hoàn tất một test dùng mock hoặc spy, hãy kiểm tra:

- [ ] Tương tác được xác nhận là một phần của hợp đồng hoặc tác động quan sát được.
- [ ] Đối tượng đang kiểm thử là instance thật, không phải mock.
- [ ] Mock/spy nằm ở ranh giới collaborator cần kiểm soát hoặc quan sát.
- [ ] Test xác nhận đúng đối số quan trọng.
- [ ] Số lần gọi chỉ bị ràng buộc khi số lần là yêu cầu.
- [ ] Thứ tự chỉ được xác nhận khi nó có ý nghĩa nghiệp vụ hoặc tác động.
- [ ] Nhánh không được phép tương tác đã được kiểm tra khi cần.
- [ ] Spy không vô tình thực hiện I/O hoặc side effect ngoài dự kiến.
- [ ] Test không xác nhận helper, getter hoặc chi tiết private.
- [ ] Adapter và tích hợp thật có kiểm thử ở phạm vi phù hợp.
- [ ] Test mới và các test liên quan vẫn đạt sau khi refactor.

Mock và spy giúp quan sát cách một thành phần cộng tác với phần còn lại của hệ thống. Hãy dùng chúng để kiểm tra tác động có ý nghĩa như gửi thanh toán, lưu dữ liệu hoặc phát thông báo; xác nhận đối số và thứ tự khi hợp đồng yêu cầu. Khi test tập trung vào ranh giới quan sát được thay vì mọi lời gọi nội bộ, nó vừa bảo vệ hành vi vừa cho phép thiết kế tiếp tục được tái cấu trúc trong các vòng Red–Green–Refactor.
