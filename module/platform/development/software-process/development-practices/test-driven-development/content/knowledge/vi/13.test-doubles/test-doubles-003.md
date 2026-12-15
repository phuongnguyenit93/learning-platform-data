# Dùng stub để điều khiển phản hồi của phụ thuộc

Trong Test-Driven Development (TDD), một thành phần thường gọi đến phụ thuộc như cổng thanh toán, dịch vụ định giá, kho dữ liệu hoặc API bên ngoài. Kết quả từ những phụ thuộc này có thể thay đổi theo mạng, trạng thái hệ thống hoặc dữ liệu bên ngoài. Nếu kiểm thử gọi dịch vụ thật, test có thể chậm, tốn chi phí và thất bại vì nguyên nhân nằm ngoài thành phần đang được kiểm tra.

**Stub** là một đối tượng thay thế trả về phản hồi đã được chuẩn bị trước cho lời gọi từ thành phần đang kiểm thử. Stub giúp chủ động tạo ra những tình huống như thanh toán được chấp thuận, bị từ chối hoặc dịch vụ tạm thời không khả dụng. Nhờ vậy, người học có thể viết test cho từng nhánh xử lý theo chu trình Red–Green–Refactor, với dữ liệu xác định và phản hồi lặp lại được.

Với module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, kỹ năng dùng stub hỗ trợ kiểm thử trường hợp biên và cô lập phụ thuộc. Điểm cốt lõi là stub điều khiển đầu vào gián tiếp của thành phần: nó cung cấp phản hồi từ cộng tác viên để ta quan sát cách thành phần phản ứng. Stub thường không có mục tiêu xác minh số lần gọi hay thứ tự tương tác; khi cần xác minh tương tác, hãy cân nhắc spy hoặc mock.

## Stub là gì?

Stub là một loại test double có hành vi được cấu hình trước. Khi mã sản phẩm gọi một phương thức trên stub, stub trả về giá trị đã định sẵn hoặc phát sinh lỗi đã định sẵn. Phản hồi đó không phụ thuộc vào mạng, cơ sở dữ liệu hoặc trạng thái của một hệ thống bên ngoài.

Ví dụ, một dịch vụ đặt hàng gọi `PaymentGateway.authorize(...)`. Trong kiểm thử, ta có thể truyền một stub luôn trả về kết quả `APPROVED` để kiểm tra đường đi thanh toán thành công. Một test khác truyền stub trả về `DECLINED` để kiểm tra cách dịch vụ xử lý việc ngân hàng từ chối. Cả hai test dùng cùng mã sản phẩm và chỉ thay đổi phản hồi của phụ thuộc.

Stub đặc biệt hữu ích khi cần kiểm soát:

- Giá trị trả về: có dữ liệu, không có dữ liệu, kết quả thành công hoặc bị từ chối.
- Trạng thái biên: số dư bằng ngưỡng, hạn mức vừa chạm giới hạn hoặc danh sách rỗng.
- Lỗi phụ thuộc: timeout, dịch vụ không khả dụng hoặc lỗi xác thực từ hệ thống ngoài.
- Chuỗi phản hồi: lần gọi đầu thành công, lần gọi sau thất bại, nếu hành vi theo chuỗi là một phần tình huống cần kiểm tra.

Stub giúp tạo đúng điều kiện cần cho test mà không cần chờ một hệ thống bên ngoài tự phát sinh tình huống đó. Nhờ vậy, test có thể chạy nhanh và ổn định hơn.

## Phân biệt stub với các test double khác

Các loại test double có mục tiêu khác nhau. Tên gọi đôi khi được dùng không hoàn toàn thống nhất giữa các nhóm, nhưng cách phân biệt theo mục đích dưới đây rất hữu ích khi thiết kế test:

| Loại | Vai trò chính | Ví dụ |
| --- | --- | --- |
| Dummy | Lấp tham số bắt buộc nhưng không tham gia hành vi | Đối tượng không dùng được truyền vào constructor |
| Stub | Cung cấp phản hồi định trước | Cổng thanh toán stub luôn trả về `DECLINED` |
| Spy | Ghi nhận lời gọi để kiểm tra sau đó | Ghi lại yêu cầu đã gửi đến cổng thanh toán |
| Mock | Đặt kỳ vọng và xác minh tương tác | Xác minh `authorize` được gọi với đúng mã đơn và số tiền |
| Fake | Cung cấp triển khai đơn giản có hoạt động | Repository trong bộ nhớ hỗ trợ lưu và truy vấn |

Một stub có thể đồng thời ghi lại lời gọi, khi đó nó có thêm vai trò của spy. Tuy nhiên, nên giữ mục đích chính rõ ràng: nếu câu hỏi là “dịch vụ phản ứng thế nào khi phụ thuộc trả về X?”, stub là lựa chọn tự nhiên. Nếu câu hỏi là “dịch vụ có gửi đúng yêu cầu qua cổng hay không?”, spy hoặc mock phù hợp hơn.

## Thiết kế ranh giới để có thể thay thế phụ thuộc

Để dùng stub, thành phần đang kiểm thử cần nhận phụ thuộc qua một ranh giới có thể thay thế. Constructor injection là cách phổ biến: truyền đối tượng cộng tác vào constructor thay vì tạo trực tiếp một client cụ thể bên trong phương thức.

Ví dụ, định nghĩa hợp đồng cổng thanh toán:

```java
enum AuthorizationStatus {
    APPROVED,
    DECLINED
}

record AuthorizationResult(AuthorizationStatus status, String authorizationCode) {}

interface PaymentGateway {
    AuthorizationResult authorize(String orderId, int amountInCents);
}
```

Thành phần xử lý thanh toán chỉ phụ thuộc vào `PaymentGateway`:

```java
enum CheckoutStatus {
    PAID,
    PAYMENT_REJECTED,
    PAYMENT_UNAVAILABLE
}

record CheckoutResult(CheckoutStatus status, String authorizationCode) {}

final class PaymentGatewayUnavailableException extends RuntimeException {
    PaymentGatewayUnavailableException(String message) {
        super(message);
    }
}

final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    CheckoutResult checkout(String orderId, int amountInCents) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (amountInCents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        try {
            AuthorizationResult authorization =
                    gateway.authorize(orderId, amountInCents);

            if (authorization.status() == AuthorizationStatus.APPROVED) {
                return new CheckoutResult(
                        CheckoutStatus.PAID, authorization.authorizationCode());
            }
            return new CheckoutResult(CheckoutStatus.PAYMENT_REJECTED, null);
        } catch (PaymentGatewayUnavailableException exception) {
            return new CheckoutResult(CheckoutStatus.PAYMENT_UNAVAILABLE, null);
        }
    }
}
```

Ví dụ này quy định rõ ba kết quả mà `CheckoutService` có thể trả về. Lỗi tạm thời từ gateway được chuyển thành `PAYMENT_UNAVAILABLE`; kết quả từ chối hợp lệ được chuyển thành `PAYMENT_REJECTED`. Trong hệ thống thực tế, chính sách retry, ghi log hoặc thông báo cho người dùng cần được xác định riêng. Test nên phản ánh hợp đồng đã thống nhất.

## Viết stub trả về phản hồi định trước

Stub dưới đây nhận một phản hồi cố định trong constructor:

```java
final class StubPaymentGateway implements PaymentGateway {
    private final AuthorizationResult configuredResult;

    StubPaymentGateway(AuthorizationResult configuredResult) {
        this.configuredResult = configuredResult;
    }

    @Override
    public AuthorizationResult authorize(String orderId, int amountInCents) {
        return configuredResult;
    }
}
```

Stub không gọi mạng và không cần biết mã đơn hay số tiền. Nó chỉ cung cấp phản hồi đã được chuẩn bị. Điều này phù hợp khi mục tiêu là kiểm tra cách `CheckoutService` diễn giải kết quả từ gateway.

Để mô phỏng lỗi tạm thời, có thể tạo một stub riêng:

```java
final class UnavailablePaymentGatewayStub implements PaymentGateway {
    @Override
    public AuthorizationResult authorize(String orderId, int amountInCents) {
        throw new PaymentGatewayUnavailableException("gateway is unavailable");
    }
}
```

Hai stub có mục đích rõ ràng và không cần thêm cờ cấu hình phức tạp. Nếu có nhiều tình huống cần điều khiển, có thể dùng một stub cấu hình được bằng factory hoặc builder, miễn là tên cấu hình thể hiện phản hồi mà test muốn tạo.

## Kiểm thử đường đi thành công với JUnit 5

Đầu tiên, tạo stub trả về `APPROVED` và kiểm tra kết quả thanh toán:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.Test;

class CheckoutServiceApprovedTest {
    @Test
    void marksCheckoutAsPaidWhenGatewayApprovesPayment() {
        var approved = new AuthorizationResult(
                AuthorizationStatus.APPROVED, "AUTH-701");
        PaymentGateway gateway = new StubPaymentGateway(approved);
        var service = new CheckoutService(gateway);

        CheckoutResult result = service.checkout("ORD-42", 25_000);

        assertEquals(CheckoutStatus.PAID, result.status());
        assertEquals("AUTH-701", result.authorizationCode());
    }
}
```

Test này không cần kết nối cổng thanh toán thật. Phản hồi luôn giống nhau nên khi test thất bại, nguyên nhân nằm trong mã đang kiểm thử hoặc giả định của test, không phải do nhà cung cấp thanh toán ngừng hoạt động.

## Kiểm thử phản hồi từ chối và lỗi phụ thuộc

Một stub khác tạo phản hồi `DECLINED`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class CheckoutServiceDeclinedTest {
    @Test
    void rejectsCheckoutWhenGatewayDeclinesPayment() {
        var declined = new AuthorizationResult(
                AuthorizationStatus.DECLINED, null);
        var service = new CheckoutService(new StubPaymentGateway(declined));

        CheckoutResult result = service.checkout("ORD-43", 25_000);

        assertEquals(CheckoutStatus.PAYMENT_REJECTED, result.status());
        assertNull(result.authorizationCode());
    }
}
```

Với lỗi tạm thời, dùng stub ném ngoại lệ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.Test;

class CheckoutServiceUnavailableTest {
    @Test
    void reportsUnavailableWhenGatewayCannotBeReached() {
        var service = new CheckoutService(new UnavailablePaymentGatewayStub());

        CheckoutResult result = service.checkout("ORD-44", 25_000);

        assertEquals(CheckoutStatus.PAYMENT_UNAVAILABLE, result.status());
        assertNull(result.authorizationCode());
    }
}
```

Các test trên cho thấy cùng một thành phần có thể được kiểm tra với nhiều phản hồi của phụ thuộc. Thay đổi stub làm thay đổi điều kiện đầu vào gián tiếp; test sau đó xác nhận kết quả mà service cung cấp cho phần còn lại của ứng dụng.

`assertNull` diễn đạt trực tiếp rằng không có mã xác thực khi thanh toán bị từ chối hoặc gateway không khả dụng.

## Dùng stub để kiểm tra các trường hợp biên

Stub có thể tạo ra các kết quả hiếm hoặc khó tái tạo từ dịch vụ thật. Ví dụ:

- Gateway trả về kết quả từ chối dù yêu cầu hợp lệ.
- Dịch vụ định giá trả về mức giá bằng không theo một chương trình khuyến mại.
- Repository trả về `Optional.empty()` khi không tìm thấy bản ghi.
- Dịch vụ giới hạn trả về số lần còn lại bằng không.
- Dịch vụ bên ngoài ném lỗi tạm thời hoặc lỗi không thể phục hồi.
- API trả về dữ liệu rỗng hoặc một trường tùy chọn không có giá trị.

Hãy chọn dữ liệu biên theo hợp đồng. Nếu thành phần cần xử lý giới hạn số tiền tối đa, kiểm thử với phản hồi bằng ngưỡng, ngay dưới ngưỡng và ngay trên ngưỡng. Nếu cần xử lý danh sách kết quả, kiểm thử với danh sách rỗng, một phần tử và nhiều phần tử. Không nên tạo nhiều test chỉ khác dữ liệu nhưng không làm thay đổi nhánh logic hoặc ý nghĩa nghiệp vụ.

JUnit 5 `@ParameterizedTest` có thể kiểm tra nhiều phản hồi cùng một quy tắc. Ví dụ, giả sử service ánh xạ các trạng thái từ chối khác nhau của gateway thành cùng một trạng thái thanh toán bị từ chối. Có thể dùng `@MethodSource` để truyền từng kết quả:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

class CheckoutServiceDeclineCasesTest {
    static Stream<AuthorizationResult> declinedResults() {
        return Stream.of(
                new AuthorizationResult(AuthorizationStatus.DECLINED, null),
                new AuthorizationResult(AuthorizationStatus.DECLINED, "")
        );
    }

    @ParameterizedTest
    @MethodSource("declinedResults")
    void mapsDeclinedResponsesToRejectedCheckout(AuthorizationResult response) {
        var service = new CheckoutService(new StubPaymentGateway(response));

        CheckoutResult result = service.checkout("ORD-45", 25_000);

        assertEquals(CheckoutStatus.PAYMENT_REJECTED, result.status());
    }
}
```

Chỉ đưa nhiều giá trị vào một kiểm thử tham số hóa khi chúng thực sự là các ví dụ của cùng một quy tắc. Nếu mỗi kết quả có ý nghĩa riêng hoặc dẫn đến hành vi khác nhau, hãy viết test riêng để tên test nói rõ tình huống.

## Điều khiển nhiều lần gọi

Một số thành phần gọi cùng phụ thuộc nhiều lần và cần xử lý phản hồi theo thứ tự. Ví dụ, một tác vụ có thể thử lại sau lỗi tạm thời và thành công ở lần sau. Có thể tạo stub trả về một chuỗi kết quả:

```java
import java.util.ArrayDeque;
import java.util.Queue;

final class SequentialPaymentGatewayStub implements PaymentGateway {
    private final Queue<Object> responses = new ArrayDeque<>();

    SequentialPaymentGatewayStub thenReturn(AuthorizationResult result) {
        responses.add(result);
        return this;
    }

    SequentialPaymentGatewayStub thenThrow(RuntimeException exception) {
        responses.add(exception);
        return this;
    }

    @Override
    public AuthorizationResult authorize(String orderId, int amountInCents) {
        Object next = responses.remove();
        if (next instanceof RuntimeException exception) {
            throw exception;
        }
        return (AuthorizationResult) next;
    }
}
```

Ví dụ này cho thấy cách tạo phản hồi theo thứ tự, nhưng cần dùng có chủ đích. Một stub theo chuỗi có trạng thái phụ thuộc số lần gọi; nếu test gọi thừa hoặc thứ tự thay đổi, kết quả có thể khó đọc. Với một hoặc hai phản hồi đơn giản, các stub riêng thường rõ ràng hơn. Nếu thứ tự gọi là một phần hợp đồng cần xác minh, spy hoặc mock sẽ thể hiện ý định tốt hơn.

Không nên dùng `ArrayDeque` ở ví dụ này để xử lý `null` vì hàng đợi không cho phép phần tử null. Nếu phản hồi có thể null, hãy biểu diễn nó bằng một kiểu kết quả rõ ràng thay vì đưa null vào chuỗi.

## Stub không xác minh tương tác

Một stub đơn giản thường không quan tâm phương thức được gọi bao nhiêu lần hoặc với tham số nào. Nó chỉ cung cấp phản hồi khi được gọi. Điều đó có nghĩa test với stub trả về `APPROVED` chưa chứng minh service đã gửi đúng `orderId` hay đúng số tiền đến gateway.

Nếu dữ liệu gửi đi là một phần hợp đồng, có thể dùng spy ghi lại yêu cầu:

```java
import java.util.ArrayList;
import java.util.List;

record PaymentRequest(String orderId, int amountInCents) {}

final class RecordingPaymentGateway implements PaymentGateway {
    private final AuthorizationResult response;
    private final List<PaymentRequest> requests = new ArrayList<>();

    RecordingPaymentGateway(AuthorizationResult response) {
        this.response = response;
    }

    @Override
    public AuthorizationResult authorize(String orderId, int amountInCents) {
        requests.add(new PaymentRequest(orderId, amountInCents));
        return response;
    }

    List<PaymentRequest> requests() {
        return List.copyOf(requests);
    }
}
```

Đối tượng này vừa trả phản hồi cố định vừa ghi nhận yêu cầu; nó kết hợp vai trò stub và spy. Test có thể kiểm tra yêu cầu đã gửi:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutServiceRequestTest {
    @Test
    void sendsOrderIdAndAmountToGateway() {
        var response = new AuthorizationResult(AuthorizationStatus.APPROVED, "AUTH-9");
        var gateway = new RecordingPaymentGateway(response);
        var service = new CheckoutService(gateway);

        service.checkout("ORD-99", 12_500);

        assertEquals(List.of(new PaymentRequest("ORD-99", 12_500)), gateway.requests());
    }
}
```

Nếu nhóm dùng Mockito, có thể dùng `when(...).thenReturn(...)` để cấu hình phản hồi và `verify(...)` để xác minh lời gọi. Hai thao tác này phục vụ hai mục tiêu khác nhau: `when/thenReturn` tạo stub; `verify` kiểm tra tương tác theo phong cách mock. Chỉ xác minh tương tác khi nó có ý nghĩa với hợp đồng, tránh khóa test vào những lời gọi nội bộ không quan trọng.

Ví dụ cấu hình phản hồi bằng Mockito:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class CheckoutServiceMockitoStubTest {
    @Test
    void mapsApprovedGatewayResponseToPaidCheckout() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        var approved = new AuthorizationResult(
                AuthorizationStatus.APPROVED, "AUTH-12");
        when(gateway.authorize("ORD-12", 18_000)).thenReturn(approved);
        var service = new CheckoutService(gateway);

        CheckoutResult result = service.checkout("ORD-12", 18_000);

        assertEquals(CheckoutStatus.PAID, result.status());
    }
}
```

Trong ví dụ này, `when(...).thenReturn(...)` là phần cấu hình stub. Nếu cần kiểm tra `authorize` được gọi với đúng tham số, có thể bổ sung `verify(gateway).authorize("ORD-12", 18_000)`, nhưng chỉ nên làm khi yêu cầu gửi đúng mã đơn và số tiền là hợp đồng cần bảo vệ.

## Dùng stub trong chu trình Red–Green–Refactor

Stub giúp TDD tạo ra một tình huống mà phụ thuộc thật khó cung cấp ổn định. Một vòng làm việc điển hình:

1. **Red:** viết test mô tả phản ứng mong đợi khi phụ thuộc trả về một kết quả cụ thể. Ví dụ, gateway từ chối thanh toán thì checkout phải có trạng thái `PAYMENT_REJECTED`. Chạy test và xác nhận nó thất bại vì hành vi chưa được triển khai.
2. **Green:** tạo stub trả về `DECLINED` và viết logic tối thiểu để service chuyển phản hồi thành trạng thái phù hợp. Chạy lại test để xác nhận nó thành công.
3. **Refactor:** cải thiện tên, tách quy tắc ánh xạ hoặc làm rõ hợp đồng mà không thay đổi hành vi. Chạy lại toàn bộ test liên quan.
4. **Lặp lại:** thêm tình huống gateway chấp thuận, không khả dụng, trả về dữ liệu biên hoặc lỗi theo hợp đồng.

Trong TDD, nên viết test cho hành vi trước khi thiết kế stub. Stub là công cụ tạo điều kiện kiểm thử, không nên quyết định hành vi nghiệp vụ thay cho yêu cầu. Nếu chưa rõ hệ thống phải làm gì khi phụ thuộc trả về lỗi, cần làm rõ hợp đồng trước khi mã hóa phản ứng.

## Những lỗi thường gặp khi dùng stub

### Stub quá nhiều chi tiết

Một stub có nhiều cờ và nhánh điều kiện có thể trở thành một hệ thống giả lập phức tạp. Nếu chỉ cần ba phản hồi, hãy tạo ba cấu hình rõ ràng hoặc các factory có tên thay vì một đối tượng với nhiều cờ boolean khó hiểu.

### Stub không phản ánh hợp đồng thật

Nếu API thật trả về `Optional.empty()` khi không tìm thấy dữ liệu nhưng stub trả `null`, test có thể dẫn dắt mã sản phẩm xử lý sai kiểu phản hồi. Stub cần tuân theo chữ ký và ngữ nghĩa của hợp đồng.

### Kiểm thử chỉ có phản hồi thành công

Một stub luôn trả về thành công khiến test bỏ qua từ chối, lỗi tạm thời, dữ liệu rỗng và các giới hạn. Hãy chọn các phản hồi có thể làm thay đổi nhánh nghiệp vụ và kiểm thử chúng.

### Nhầm stub với xác minh lời gọi

Stub trả về phản hồi không chứng minh thành phần gọi đúng tham số hoặc đúng số lần. Nếu điều đó quan trọng, dùng spy hoặc mock và đặt assertion cụ thể.

### Chia sẻ stub có trạng thái giữa nhiều test

Stub trả chuỗi phản hồi hoặc lưu trạng thái có thể bị tiêu thụ bởi test trước. Tạo stub mới cho từng test và tránh dùng biến static mutable.

### Dùng stub thay cho kiểm thử tích hợp

Stub không kiểm tra giao thức HTTP, cấu hình TLS, serialization, SQL hoặc transaction. Cần có integration test cho các ranh giới quan trọng để xác nhận adapter hoạt động với hệ thống thật.

## Cách giữ stub dễ đọc và đáng tin cậy

- Đặt tên stub theo phụ thuộc và tình huống, ví dụ `UnavailablePaymentGatewayStub` hoặc `ApprovedPriceServiceStub`.
- Cấu hình phản hồi ngay tại nơi tạo test để người đọc thấy điều kiện của kịch bản.
- Giữ stub nhỏ và chỉ mô phỏng phần hợp đồng cần thiết.
- Tạo instance mới cho mỗi test để tránh trạng thái rò rỉ.
- Dùng kiểu trả về rõ ràng thay vì `null` tùy tiện hoặc ép kiểu không cần thiết.
- Kiểm tra kết quả nghiệp vụ của thành phần; chỉ kiểm tra tương tác nếu tương tác là một phần hợp đồng.
- Dùng integration test để xác nhận những chi tiết mà stub không mô phỏng.

## Lộ trình thực hành

| Giai đoạn | Hoạt động | Dấu hiệu đạt |
| --- | --- | --- |
| 1. Nhận biết stub | Phân biệt stub với dummy, spy, mock và fake | Giải thích được stub cung cấp phản hồi định trước |
| 2. Tạo stub đơn giản | Viết stub cho repository hoặc cổng thanh toán | Có thể điều khiển kết quả mà không gọi hệ thống thật |
| 3. Kiểm thử nhánh nghiệp vụ | Tạo phản hồi thành công, từ chối và không khả dụng | Mỗi phản hồi dẫn đến kết quả được xác nhận rõ |
| 4. Kiểm thử trường hợp biên | Điều khiển dữ liệu rỗng, giá trị ngưỡng và lỗi phụ thuộc | Test bao phủ các nhánh quan trọng theo hợp đồng |
| 5. Xác minh tương tác | Dùng spy hoặc mock khi cần kiểm tra tham số/lời gọi | Phân biệt rõ điều khiển phản hồi với xác minh tương tác |
| 6. Kết hợp mức kiểm thử | Bổ sung integration test cho adapter thật | Không dùng stub để kết luận về hành vi hạ tầng |

Stub là cách đơn giản để kiểm soát phản hồi của phụ thuộc và kiểm tra cách thành phần phản ứng trong từng tình huống. Khi phản hồi được chọn theo hợp đồng, stub giữ nhỏ và mỗi test có trạng thái riêng, vòng Red–Green–Refactor có thể cung cấp phản hồi nhanh, ổn định và giúp nhóm thay đổi mã với sự tự tin có căn cứ.
