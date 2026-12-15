# Vòng kiểm thử chấp nhận bên ngoài và vòng TDD nhỏ bên trong

Trong Test-Driven Development (TDD), một chức năng có thể được phát triển bằng hai vòng phản hồi lồng nhau. **Vòng bên ngoài** bắt đầu từ một kiểm thử chấp nhận mô tả kết quả mà người dùng hoặc bên nghiệp vụ cần nhìn thấy. **Vòng bên trong** gồm những chu trình Red–Green–Refactor ngắn để xây từng quy tắc và thành phần cần thiết cho kết quả đó.

Vòng bên ngoài giữ cho nhóm đi đúng mục tiêu sản phẩm: một luồng sử dụng chỉ được xem là hoàn thành khi đáp ứng tiêu chí chấp nhận. Vòng bên trong giúp phát triển logic với phản hồi nhanh: mỗi test nhỏ chỉ ra một hành vi cụ thể, mã được viết vừa đủ để test xanh rồi cấu trúc được cải thiện. Hai vòng bổ trợ cho nhau; test chấp nhận cho biết lát chức năng đã hoạt động từ góc nhìn caller hay chưa, còn unit test giúp xác định và sửa lỗi ở quy mô nhỏ.

Ví dụ, yêu cầu “khách hàng đặt đơn thành công thì nhận được đơn đã xác nhận với tổng tiền chính xác” có thể được kiểm tra bằng một acceptance test ở API hoặc giao diện. Để đáp ứng yêu cầu đó, nhóm có thể cần các vòng TDD nhỏ cho tính giá, chiết khấu, phí vận chuyển, kiểm tra tồn kho và điều phối thanh toán. Khi các thành phần đã được tích hợp, acceptance test chạy lại để xác nhận toàn bộ hành vi.

## 1. Hai vòng TDD giải quyết hai câu hỏi khác nhau

Vòng bên ngoài trả lời: **người dùng có thể hoàn thành công việc mong muốn và nhận được kết quả đúng không?** Test thường được viết bằng ngôn ngữ nghiệp vụ, dựa trên một kịch bản hoặc tiêu chí chấp nhận. Nó đi qua ranh giới mà caller thực sự sử dụng, chẳng hạn giao diện web, API hoặc một luồng tích hợp.

Vòng bên trong trả lời: **quy tắc nhỏ nào cần được triển khai để tạo ra kết quả đó?** Test thường tập trung vào một lớp hoặc một thành phần, chạy nhanh và cô lập phụ thuộc. Nó giúp kiểm tra các trường hợp biên, lỗi đầu vào, phép tính và chuyển trạng thái mà không phải chạy toàn bộ ứng dụng.

| Đặc điểm | Vòng bên ngoài: acceptance test | Vòng bên trong: TDD nhỏ |
|---|---|---|
| Góc nhìn | Người dùng, khách hàng hoặc caller của use case | Một quy tắc hoặc thành phần cụ thể |
| Mục tiêu | Xác nhận tiêu chí chấp nhận của lát chức năng | Xây và kiểm tra hành vi nhỏ |
| Ngôn ngữ | Ví dụ nghiệp vụ, Given–When–Then hoặc hành động API | Đầu vào, đầu ra, trạng thái và lỗi của thành phần |
| Phạm vi | Một luồng có thể đi qua nhiều thành phần | Một lớp, hàm hoặc cộng tác viên nhỏ |
| Tốc độ | Thường chậm hơn do nhiều thành phần được khởi động | Thường rất nhanh, có thể chạy liên tục |
| Phụ thuộc | Có thể dùng hạ tầng tích hợp và test service có kiểm soát | Thường thay phụ thuộc ngoài bằng stub hoặc fake |
| Khi thất bại | Cho biết tiêu chí nghiệp vụ chưa đạt ở đâu đó trong luồng | Khoanh vùng quy tắc hoặc thành phần chưa đúng |

Acceptance test không nhất thiết phải là test trình duyệt. Một test gọi API qua HTTP có thể kiểm tra tiêu chí chấp nhận của use case. Tùy kiến trúc, test có thể chạy ở UI, API hoặc tầng ứng dụng, miễn là nó đi qua giao diện mà caller thực sự dùng và xác nhận kết quả có ý nghĩa.

## 2. Mô hình vòng ngoài và vòng trong

Quy trình bắt đầu từ một tiêu chí chấp nhận. Khi test bên ngoài thất bại vì chức năng chưa có, nhóm chọn một phần nhỏ cần triển khai, rồi dùng TDD bên trong để tạo hành vi đó. Sau khi một phần nhỏ xanh, nhóm tích hợp nó và chạy lại acceptance test. Nếu acceptance test vẫn đỏ, tiếp tục với phần còn thiếu.

```mermaid
flowchart TD
    A[Chọn tiêu chí chấp nhận] --> B[Viết acceptance test]
    B --> C[Chạy vòng ngoài: RED]
    C --> D[Chọn hành vi nhỏ cần xây]
    D --> E[Viết unit test: RED]
    E --> F[GREEN: mã tối thiểu]
    F --> G[REFACTOR: cải thiện cấu trúc]
    G --> H[Chạy unit test và test liên quan]
    H --> I[Tích hợp phần vừa hoàn thành]
    I --> J[Chạy lại acceptance test]
    J --> K{Tiêu chí đã đạt?}
    K -->|Chưa| D
    K -->|Rồi| L[Chạy hồi quy và hoàn tất lát chức năng]
```

Vòng bên ngoài thường tồn tại lâu hơn nhiều vòng bên trong. Một acceptance test có thể vẫn đỏ trong khi một số unit test đã xanh. Điều đó bình thường: nhóm đang hoàn thành từng phần của luồng. Chỉ đánh dấu tiêu chí chấp nhận hoàn tất khi test ngoài xanh và kết quả quan sát được đúng với yêu cầu.

Không cần tạo một unit test cho mọi dòng mã. Hãy chọn các hành vi và quy tắc có ý nghĩa, đặc biệt là những phần có thể sai độc lập hoặc có trường hợp biên đáng kể.

## 3. Bắt đầu bằng tiêu chí chấp nhận có thể quan sát

Một tiêu chí chấp nhận tốt mô tả điều kiện, hành động và kết quả. Ví dụ cho chức năng đặt hàng:

**Tiêu chí:** Khi giỏ hàng hợp lệ có tổng tiền sau chiết khấu là 450.000 đồng, tồn kho đủ và thanh toán được chấp nhận, hệ thống tạo một đơn hàng đã xác nhận, ghi nhận thanh toán và trả biên nhận chứa mã đơn cùng tổng tiền.

Trước khi viết test, cần làm rõ những giả định có thể làm thay đổi kết quả:

- Tổng tiền được tính theo đơn vị nào và có bao gồm phí vận chuyển không?
- Khi nào đơn hàng được xem là đã xác nhận?
- Thanh toán bị từ chối thì đơn hàng có được lưu không?
- Nếu request bị gửi lại do timeout, hệ thống có tạo đơn hoặc giao dịch thứ hai không?
- Test có dùng dịch vụ thanh toán giả lập hay môi trường sandbox được kiểm soát?

Không tự suy đoán quy tắc nghiệp vụ còn thiếu. Hãy xác nhận với chủ sở hữu yêu cầu rồi đưa quyết định vào ví dụ kiểm thử. Nếu tiêu chí chỉ nói “đặt hàng thành công”, nó chưa đủ cụ thể để phân biệt nhiều kết quả có thể xảy ra.

## 4. Ví dụ acceptance test ở ranh giới API

Giả sử ứng dụng cung cấp endpoint `POST /api/checkouts`. Một acceptance test có thể gửi yêu cầu qua HTTP và kiểm tra status cùng dữ liệu trả về. Ví dụ dùng cú pháp Rest Assured:

```java
import org.junit.jupiter.api.Test;

import static io.restassured.RestAssured.given;
import static org.hamcrest.Matchers.equalTo;

class CheckoutAcceptanceTest {

    @Test
    void confirmsOrderWhenStockAndPaymentAreAvailable() {
        given()
            .contentType("application/json")
            .body("""
                {
                  "cartId": "cart-17",
                  "paymentToken": "token-approved",
                  "requestKey": "checkout-2026-001"
                }
                """)
        .when()
            .post("/api/checkouts")
        .then()
            .statusCode(201)
            .body("status", equalTo("CONFIRMED"))
            .body("totalVnd", equalTo(450000))
            .body("orderId", equalTo("order-91"));
    }
}
```

Đây là ví dụ minh họa, giả định môi trường test đã khởi tạo giỏ hàng `cart-17`, tồn kho đủ và cổng thanh toán test trả kết quả chấp nhận cho token đã cấu hình. Trong dự án thực tế, dùng fixture hoặc API chuẩn bị dữ liệu theo quy ước của hệ thống; không dựa vào dữ liệu còn sót từ một lần chạy trước.

Test không kiểm tra phương thức private nào được gọi, cũng không yêu cầu hệ thống phải dùng một lớp `DiscountCalculator` cụ thể. Nó xác nhận kết quả mà caller nhận qua API. Nếu API thay đổi nội bộ nhưng vẫn trả đúng status, trạng thái và tổng tiền, acceptance test vẫn nên xanh.

Acceptance test có thể kiểm tra thêm bằng cách truy vấn API đọc đơn hàng hoặc kiểm tra trạng thái qua một giao diện quản trị dành cho test. Chỉ nên kiểm tra dữ liệu lưu trữ trực tiếp khi đó là cách phù hợp để xác nhận tiêu chí; nếu test phụ thuộc schema hoặc bảng nội bộ, nó có thể trở nên nhạy với refactor persistence.

## 5. Dùng vòng TDD nhỏ để triển khai quy tắc tính giá

Giả sử acceptance test đang đỏ vì tổng tiền chưa được tính đúng. Một phần nhỏ của use case là tính giá giỏ hàng. Ta có thể bắt đầu với một unit test cho quy tắc chiết khấu:

```java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {

    @Test
    void appliesTenPercentDiscountAtOrAboveThreshold() {
        DiscountPolicy policy = new DiscountPolicy();

        BigDecimal discount = policy.discountFor(
            new BigDecimal("500000")
        );

        assertEquals(0,
            new BigDecimal("50000.00").compareTo(discount));
    }
}
```

Ở bước Red, test có thể chưa biên dịch nếu `DiscountPolicy` chưa tồn tại. Hãy tạo khai báo tối thiểu để test chạy được, sau đó xác nhận thất bại vì kết quả chiết khấu chưa đúng. Không coi lỗi import hoặc lỗi cấu hình build là bằng chứng hành vi Red.

Một triển khai Green tối thiểu theo quy tắc đã xác nhận:

```java
import java.math.BigDecimal;

final class DiscountPolicy {
    private static final BigDecimal THRESHOLD = new BigDecimal("500000");
    private static final BigDecimal RATE = new BigDecimal("0.10");

    BigDecimal discountFor(BigDecimal subtotal) {
        if (subtotal.compareTo(THRESHOLD) < 0) {
            return BigDecimal.ZERO;
        }

        return subtotal.multiply(RATE);
    }
}
```

Sau khi test xanh, bổ sung test cho giá trị ngay dưới ngưỡng và trên ngưỡng. Nếu cần, refactor tên hằng số hoặc tách quy tắc để dễ đọc. Unit test không cần khởi động HTTP server, database hoặc payment gateway vì `DiscountPolicy` chỉ tính toán.

Acceptance test bên ngoài vẫn có thể đỏ vì các phần khác như phí vận chuyển, tồn kho hoặc lưu đơn chưa được tích hợp. Đó là tín hiệu để chọn bước TDD nhỏ tiếp theo.

## 6. Dùng các vòng nhỏ cho từng hành vi của use case

Một luồng đặt hàng có thể được chia thành những hành vi có thể kiểm tra độc lập:

| Hành vi cần có | Test bên trong phù hợp | Vai trò của acceptance test |
|---|---|---|
| Tính tổng dòng hàng | Unit test cho `OrderPricing` | Xác nhận tổng cuối cùng caller nhận đúng. |
| Áp dụng chiết khấu | Unit test cho `DiscountPolicy` | Xác nhận giá hiển thị và số tiền phải trả đúng. |
| Tính phí vận chuyển | Unit test cho `ShippingPolicy` | Xác nhận tổng đơn hàng phản ánh phí đúng. |
| Không giữ vượt tồn kho | Unit test cho quy tắc miền và integration test cho adapter | Xác nhận caller nhận kết quả từ chối phù hợp khi hết hàng. |
| Xử lý thanh toán bị từ chối | Unit test cho điều phối với stub gateway | Xác nhận người dùng nhận trạng thái và thông báo phù hợp. |
| Lưu đơn đã xác nhận | Unit test cho use case với fake repository và integration test cho repository thật | Xác nhận luồng thành công tạo đơn có thể truy vấn lại. |
| Gửi lại cùng request key | Unit test cho logic idempotency và integration test cho lưu trữ | Xác nhận không tạo giao dịch hoặc đơn trùng. |

Không phải mọi dòng trong bảng đều cần được thực hiện cho một tiêu chí chấp nhận đơn giản. Chọn những hành vi mà yêu cầu thực sự cần và chia nhỏ theo thứ tự giúp tạo ra kết quả có thể tích hợp. Nếu một quy tắc có rủi ro liên quan đến transaction hoặc đồng thời, unit test không đủ; cần kiểm thử adapter ở môi trường phù hợp.

## 7. Phân biệt acceptance test, integration test và unit test

Ba loại test có thể cùng xuất hiện trong hai vòng nhưng không thay thế nhau:

- **Unit test** xác nhận logic nhỏ trong môi trường kiểm soát. Nó giúp vòng Red–Green–Refactor bên trong nhanh và dễ chẩn đoán.
- **Integration test** xác nhận hai hoặc nhiều thành phần hoạt động đúng khi kết nối thật, ví dụ repository với database hoặc client với stub server HTTP.
- **Acceptance test** xác nhận một tiêu chí nghiệp vụ từ góc nhìn người dùng hoặc caller. Nó có thể đi qua nhiều thành phần, nhưng không nhất thiết phải sử dụng mọi hệ thống bên ngoài ở dạng production.

Acceptance test không đồng nghĩa với một kịch bản end-to-end phải chạy toàn bộ hạ tầng thật. Một test chấp nhận ở API có thể dùng payment provider giả lập và database test để xác nhận hành vi ứng dụng. Một số tiêu chí về khả năng tích hợp với nhà cung cấp thật cần contract hoặc integration test riêng.

| Loại test | Ví dụ trong chức năng checkout | Lỗi thường giúp phát hiện |
|---|---|---|
| Unit | `DiscountPolicy` áp dụng đúng ngưỡng. | Điều kiện `>=` bị viết thành `>`. |
| Integration | `JdbcOrderRepository` lưu và đọc lại đơn. | Mapping, transaction hoặc schema không đúng. |
| Contract | Payment client gửi request và diễn giải response theo hợp đồng. | Provider đổi schema hoặc status code. |
| Acceptance | Caller gửi checkout và nhận đơn đã xác nhận với tổng đúng. | Luồng nghiệp vụ chưa nối đúng các thành phần. |
| End-to-end | Người dùng hoàn tất checkout trên môi trường gần production. | Lỗi cấu hình hoặc tương tác xuyên hệ thống. |

Hãy đặt mỗi test ở tầng thấp nhất có thể chứng minh đáng tin cậy điều cần kiểm tra. Dùng acceptance test cho các hành vi có giá trị với người dùng, không dùng nó để kiểm tra mọi biến thể dữ liệu nhỏ mà unit test đã có thể bao phủ.

## 8. Chọn một lát chức năng theo chiều dọc

Khi acceptance test đỏ, tránh triển khai toàn bộ tầng kỹ thuật theo chiều ngang trước khi có luồng sử dụng hoàn chỉnh. Ví dụ, đừng xây tất cả repository, controller, service và adapter cho mọi thao tác đơn hàng rồi mới kết nối. Hãy chọn một lát chức năng theo chiều dọc: một đường đi nhỏ từ request đến kết quả.

Một lát đầu tiên có thể là:

1. Nhận checkout request.
2. Tải giỏ hàng đã chuẩn bị.
3. Tính tổng và phí theo quy tắc hiện có.
4. Dùng payment gateway test để nhận chấp thuận.
5. Lưu đơn hàng và trả biên nhận.

Trong từng bước, dùng vòng TDD nhỏ để xây quy tắc hoặc adapter cần thiết. Sau khi kết nối, chạy acceptance test. Nếu test ngoài xanh, nhóm đã hoàn thành một hành vi có thể sử dụng; các biến thể tiếp theo có thể được bổ sung bằng tiêu chí và lát chức năng riêng.

Lát chức năng theo chiều dọc giúp giảm thời gian chờ phản hồi từ người dùng và làm lộ sớm những vấn đề tích hợp giữa các tầng. Tuy nhiên, nó không có nghĩa bỏ qua thiết kế kiến trúc hoặc các yêu cầu phi chức năng; chỉ là cách đưa một phần giá trị có thể kiểm chứng vào hệ thống sớm.

## 9. Xử lý khi acceptance test đỏ nhưng unit test đều xanh

Đây là tình huống thường gặp trong vòng ngoài. Các quy tắc nhỏ có thể đúng, nhưng việc tích hợp hoặc cấu hình luồng chưa đúng.

| Biểu hiện | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| API trả 404 | Route chưa được đăng ký hoặc test gọi sai path. | Kiểm tra route và hợp đồng endpoint. |
| API trả 400 | Request không hợp lệ hoặc schema không khớp. | Đọc response validation và payload test. |
| API trả 500 | Lỗi điều phối, mapping hoặc phụ thuộc. | Xem log và trace; tái hiện ở integration test. |
| Tổng tiền sai dù unit test tính giá xanh | Use case dùng sai dữ liệu hoặc bỏ qua một chính sách. | Kiểm tra dữ liệu đi qua từng ranh giới, không thay assertion. |
| Đơn không được lưu | Repository chưa được inject hoặc transaction thất bại. | Viết/ chạy integration test cho adapter và wiring. |
| Test timeout | Phụ thuộc ngoài không được kiểm soát hoặc chờ bất đồng bộ sai. | Dùng test service, timeout xác định và chờ theo điều kiện. |
| Test chỉ thất bại trên CI | Cấu hình, dữ liệu hoặc thời gian phụ thuộc môi trường. | Cố định fixture, locale, timezone và tài nguyên. |

Không nên sửa unit test đang xanh chỉ để khớp với kết quả acceptance sai. Hãy tìm điểm nối giữa các thành phần và bổ sung test tích hợp nhỏ nhất có thể tái hiện lỗi. Acceptance test cho biết vấn đề tồn tại ở luồng; integration test giúp khoanh vùng ranh giới.

## 10. Xử lý khi unit test xanh nhưng acceptance test vẫn đỏ do môi trường

Acceptance test thường phụ thuộc nhiều thành phần hơn, nên cần phân biệt lỗi sản phẩm với lỗi môi trường. Nếu database test chưa khởi tạo, payment stub chưa sẵn sàng hoặc fixture không được nạp, test có thể đỏ trước khi hành vi được kiểm tra.

Hãy kiểm tra:

- Test có khởi tạo và dọn dữ liệu độc lập không?
- Các cổng ngoài có được trỏ tới test endpoint hoặc sandbox đúng không?
- Có phụ thuộc thời gian, timezone, locale hoặc thứ tự chạy không?
- Có chờ một trạng thái bất đồng bộ bằng điều kiện rõ ràng hay chỉ dùng `Thread.sleep`?
- Lỗi xuất hiện ở bước setup, request, xử lý nghiệp vụ hay assertion cuối?
- Có thể tái hiện bằng integration test nhỏ hơn không?

Nếu lỗi do setup, sửa fixture hoặc môi trường rồi chạy lại. Đừng coi lỗi kết nối database là bằng chứng rằng quy tắc nghiệp vụ thất bại. Nếu acceptance test được thiết kế để xác nhận một hệ thống ngoài thật, hãy quản lý credential, quota, timeout và dữ liệu test riêng theo chính sách của dự án.

## 11. Giữ acceptance test ít nhưng có giá trị

Acceptance test thường chậm hơn unit test và có nhiều điểm có thể thất bại. Hãy tập trung vào những luồng mang giá trị nghiệp vụ rõ ràng:

- Luồng thành công cốt lõi.
- Một số kết quả từ chối quan trọng mà người dùng cần xử lý khác nhau.
- Các ranh giới quyền truy cập hoặc dữ liệu nhạy cảm có rủi ro cao.
- Hành vi tích hợp quan trọng giữa các hệ thống.
- Các lỗi hồi quy nghiêm trọng từng xảy ra ở cấp luồng.

Không cần lặp lại mọi giá trị quanh một ngưỡng trong acceptance test nếu unit test đã kiểm tra đầy đủ quy tắc. Ví dụ, các giá trị 499.999, 500.000 và 500.001 có thể được kiểm tra ở unit test cho chính sách phí; acceptance test chỉ cần một vài ví dụ đại diện để xác nhận use case sử dụng chính sách đó đúng.

Một acceptance test nên xác nhận kết quả từ góc nhìn caller, không kiểm tra từng lời gọi private, thứ tự helper hoặc chi tiết schema nội bộ. Nếu test thất bại sau một refactor không đổi hành vi, xem lại test có đang phụ thuộc vào triển khai hay không.

## 12. Tránh dùng acceptance test để thay thế test nhỏ

Một số vấn đề phát sinh khi nhóm chỉ viết acceptance test:

- Lỗi được phát hiện muộn, sau khi nhiều thành phần đã tham gia.
- Thông báo thất bại khó chỉ ra quy tắc nhỏ nào sai.
- Mỗi trường hợp biên cần chạy cả luồng chậm.
- Test cần nhiều dữ liệu và cấu hình để kiểm tra một phép tính đơn giản.
- Refactor một thành phần có thể làm nhiều acceptance test thất bại cùng lúc.

Ngược lại, nếu chỉ có unit test mà không có acceptance test, nhóm có thể có nhiều lớp đúng riêng lẻ nhưng chưa chứng minh người dùng hoàn thành được công việc. Cần cả hai mức phản hồi.

Ví dụ, `DiscountPolicyTest` xanh không chứng minh checkout thực sự dùng chính sách giảm giá đó. `CheckoutAcceptanceTest` xác nhận tổng cuối cùng giúp phát hiện việc use case quên áp dụng chiết khấu. Hai test kiểm tra hai điều khác nhau.

## 13. Làm việc với test double trong hai vòng

Vòng trong thường dùng stub, fake hoặc mock để cô lập một quy tắc. Vòng ngoài có thể dùng một môi trường tích hợp với các test service được kiểm soát. Không nên dùng cùng một chiến lược thay thế cho mọi test.

| Phụ thuộc | Vòng trong | Vòng ngoài |
|---|---|---|
| Repository | Fake hoặc mock tùy hành vi cần kiểm tra | Database test thật khi tiêu chí cần xác nhận lưu trữ |
| Payment gateway | Stub trả chấp thuận/từ chối, mock khi xác minh giao dịch thuộc hợp đồng | Payment simulator hoặc sandbox theo phạm vi acceptance |
| Clock | `Clock.fixed(...)` | Thời gian được cố định hoặc điều khiển trong môi trường test |
| Message broker | Fake publisher hoặc stub consumer | Broker test khi luồng message là một phần tiêu chí |
| HTTP service | Stub response để kiểm tra xử lý client | Contract test hoặc sandbox provider khi cần xác nhận tương thích |

Test double phải phản ánh hợp đồng. Nếu fake repository cho phép trạng thái mà database thật không chấp nhận, acceptance test có thể xanh giả khi dùng fake ở toàn bộ luồng. Hãy dùng integration hoặc contract test để kiểm tra những đặc tính mà fake không mô phỏng được.

## 14. Ví dụ: thêm trường hợp thanh toán bị từ chối

Sau khi acceptance test thành công cho luồng thanh toán được chấp nhận, nhóm có thể bổ sung tiêu chí thứ hai: khi cổng thanh toán từ chối, caller nhận trạng thái thanh toán thất bại và không có đơn hàng được xác nhận.

Acceptance test mới mô tả kết quả từ caller:

```java
@Test
void doesNotConfirmOrderWhenPaymentIsDeclined() {
    given()
        .contentType("application/json")
        .body("""
            {
              "cartId": "cart-18",
              "paymentToken": "token-declined",
              "requestKey": "checkout-2026-002"
            }
            """)
    .when()
        .post("/api/checkouts")
    .then()
        .statusCode(402)
        .body("status", equalTo("PAYMENT_DECLINED"));
}
```

Status code ở đây là ví dụ theo hợp đồng API giả định; dự án cần dùng status và schema đã thống nhất. Test fixture phải cấu hình payment test service trả kết quả từ chối cho token đã chọn.

Bên trong, viết test nhỏ cho cách use case xử lý kết quả thanh toán. Có thể dùng stub gateway trả `DECLINED` và fake repository để xác nhận không lưu đơn đã xác nhận. Sau đó tích hợp vào endpoint và chạy acceptance test lại. Nếu hệ thống lưu một bản ghi checkout thất bại để phục vụ đối soát, test cần kiểm tra đúng hợp đồng đó thay vì mặc định “không có bản ghi nào”.

## 15. Duy trì tốc độ phản hồi

Hai vòng chỉ hiệu quả nếu nhóm có thể chạy chúng thường xuyên. Một số thực hành giúp tránh vòng ngoài làm chậm vòng trong:

- Chạy unit test liên quan sau mỗi thay đổi nhỏ.
- Dùng acceptance test chọn lọc cho tiêu chí đang triển khai.
- Chạy integration test cho ranh giới vừa thay đổi.
- Chạy toàn bộ bộ test phù hợp trước khi hoàn tất lát chức năng hoặc tạo bản build.
- Dùng dữ liệu riêng và dọn trạng thái giữa các acceptance test.
- Cố định thời gian, ID và phản hồi dịch vụ ngoài khi chúng không phải điều đang kiểm tra.
- Thu thập log hoặc trace đủ để tìm nhanh ranh giới thất bại.
- Không chạy acceptance test toàn bộ ứng dụng cho mỗi thay đổi nhỏ nếu một unit test có thể cung cấp phản hồi tương đương.

CI có thể chia pipeline thành các nhóm: unit test chạy thường xuyên, integration test chạy khi adapter hoặc cấu hình liên quan thay đổi, acceptance test chạy cho các luồng quan trọng và trên nhánh tích hợp. Cách chia cụ thể phụ thuộc thời gian chạy, mức rủi ro và cách nhóm phát hành.

## 16. Các lỗi thường gặp khi dùng hai vòng

- **Viết acceptance test quá rộng:** một test kiểm tra nhiều use case không liên quan, khiến thất bại khó chẩn đoán.
- **Chỉ chờ acceptance test xanh mới viết unit test:** nhóm bỏ lỡ phản hồi nhanh và dễ tạo một thay đổi lớn.
- **Viết quá nhiều unit test không gắn với tiêu chí:** bộ test có thể kiểm tra các lớp riêng lẻ nhưng không tạo ra giá trị người dùng.
- **Dùng mock ở mọi tầng:** acceptance test không còn phản ánh luồng thật vì mọi kết quả đều được cấu hình sẵn.
- **Để acceptance test phụ thuộc dữ liệu dùng chung:** kết quả thay đổi theo thứ tự hoặc lần chạy trước.
- **Sửa assertion để test xanh:** làm yếu tiêu chí thay vì sửa hành vi sản phẩm.
- **Đồng nhất acceptance với end-to-end đầy đủ:** tăng chi phí và độ chập chờn không cần thiết.
- **Không chạy lại test ngoài sau tích hợp:** các unit test xanh không chứng minh luồng đã kết nối đúng.
- **Không phân biệt lỗi môi trường và lỗi hành vi:** setup hỏng bị hiểu nhầm là sản phẩm sai.

## 17. Quy trình thực hành cho một lát chức năng

Một quy trình thực tế có thể gồm:

1. **Làm rõ tiêu chí:** viết ví dụ nghiệp vụ với điều kiện và kết quả có thể quan sát.
2. **Viết acceptance test:** gọi API hoặc giao diện từ góc nhìn caller; chạy test và xác nhận nó đỏ vì chức năng chưa hoàn thành.
3. **Chọn hành vi nhỏ tiếp theo:** xác định quy tắc hoặc ranh giới đang ngăn acceptance test xanh.
4. **Viết unit test Red:** mô tả hành vi nhỏ qua API của thành phần.
5. **Triển khai Green:** viết mã tối thiểu đáp ứng test và giữ các test hiện có xanh.
6. **Refactor:** cải thiện tên, trách nhiệm và phụ thuộc khi test bảo vệ hành vi.
7. **Lặp lại vòng trong:** tiếp tục với các quy tắc hoặc thành phần cần thiết.
8. **Tích hợp lát chức năng:** kết nối adapter và use case, chạy integration test phù hợp.
9. **Chạy acceptance test:** xác nhận tiêu chí từ đầu đến cuối của ranh giới đã chọn.
10. **Chẩn đoán và hoàn thiện:** nếu còn đỏ, tìm ranh giới sai; nếu xanh, chạy hồi quy và đánh giá các tiêu chí liên quan.

## 18. Checklist review hai vòng TDD

Trước khi đánh dấu một tiêu chí chấp nhận hoàn thành, hãy kiểm tra:

- [ ] Tiêu chí được viết bằng hành vi và kết quả mà caller quan sát được chưa?
- [ ] Acceptance test có đi qua ranh giới sử dụng thật của chức năng không?
- [ ] Test đỏ vì hành vi chưa được cài đặt, không phải vì setup hoặc môi trường lỗi không?
- [ ] Các quy tắc nhỏ quan trọng có unit test riêng và phản hồi nhanh không?
- [ ] Test bên trong tập trung vào hành vi thay vì private method hoặc cấu trúc triển khai không?
- [ ] Các phụ thuộc bên ngoài được thay thế hoặc kiểm soát ở tầng phù hợp không?
- [ ] Các ranh giới cần database, broker hoặc provider thật có integration/contract test không?
- [ ] Acceptance test kiểm tra đủ kết quả nghiệp vụ mà không lặp mọi trường hợp biên của unit test không?
- [ ] Sau khi tích hợp, acceptance test đã chạy lại và xanh chưa?
- [ ] Test dữ liệu độc lập, ổn định và có thể chạy lại trên CI không?

Vòng acceptance bên ngoài giữ cho công việc gắn với kết quả người dùng cần; vòng TDD nhỏ bên trong giúp xây từng quy tắc với phản hồi nhanh và chính xác. Khi nhóm luân phiên giữa hai vòng, mỗi lát chức năng được dẫn dắt bởi tiêu chí chấp nhận rõ ràng, được triển khai bằng các bước nhỏ và được xác nhận lại qua luồng sử dụng. Cách làm này giúp tránh cả hai tình trạng: nhiều thành phần riêng lẻ xanh nhưng chức năng chưa hoạt động, hoặc một acceptance test lớn đỏ mà không biết bắt đầu sửa từ đâu.
