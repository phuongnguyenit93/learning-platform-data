# Chọn số ít luồng đầu cuối để xác nhận sự phối hợp toàn hệ thống

Trong chương **Giao tiếp bên ngoài** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, kiểm thử đầu cuối (end-to-end, E2E) xác nhận một hành trình nghiệp vụ đi qua những thành phần cần thiết của hệ thống và tạo ra kết quả mà người dùng hoặc hệ thống khác có thể quan sát. Một luồng E2E có thể đi từ API hoặc giao diện, qua ứng dụng và miền nghiệp vụ, đến cơ sở dữ liệu, hàng đợi thông điệp và các cổng tích hợp.

E2E giúp phát hiện lỗi phối hợp mà kiểm thử đơn vị hoặc kiểm thử tích hợp hẹp có thể bỏ sót: cấu hình sai, ánh xạ dữ liệu không khớp, thứ tự xử lý sai, transaction không nhất quán hoặc thông điệp không được phát ra. Tuy nhiên, mỗi luồng E2E thường tốn thời gian thiết lập, chạy và điều tra khi thất bại. Vì vậy, chiến lược tốt là chọn một số ít luồng có giá trị cao, còn các tổ hợp quy tắc và trường hợp biên được kiểm tra ở những tầng nhanh hơn.

## E2E xác nhận điều gì?

Một kiểm thử đầu cuối bắt đầu tại ranh giới mà caller thực sự sử dụng và kết thúc khi kết quả nghiệp vụ có thể quan sát được. Ví dụ, với chức năng mua hàng:

1. Khách hàng gửi yêu cầu đặt hàng qua API.
2. Ứng dụng xác thực yêu cầu và tính giá.
3. Hệ thống kiểm tra, giữ tồn kho.
4. Dịch vụ thanh toán nhận yêu cầu thu tiền.
5. Đơn hàng được lưu với trạng thái phù hợp.
6. Hệ thống phát thông báo xác nhận hoặc sự kiện đơn hàng.
7. Người dùng hoặc hệ thống tiếp nhận có thể quan sát kết quả.

Một E2E không nhất thiết phải dùng mọi dịch vụ production thật. Trong môi trường kiểm thử, có thể dùng cổng thanh toán sandbox, máy chủ email giả lập hoặc broker thử nghiệm để tránh giao dịch và thông báo thật. Điều cần xác nhận là phạm vi đã chọn đi qua các thành phần thật của ứng dụng và các ranh giới được cấu hình như dự kiến.

Hãy mô tả rõ phạm vi của từng luồng. Ví dụ, “đặt hàng thành công qua API, lưu vào database thử nghiệm và gửi yêu cầu đến payment sandbox” là một mô tả có thể kiểm chứng. Nó cho biết những phần nào chạy thật và phần nào là hệ thống thử nghiệm.

## Vì sao chỉ chọn một số ít luồng?

Một hệ thống có thể có hàng trăm biến thể đầu vào, vai trò, trạng thái và phản hồi từ dịch vụ ngoài. Nếu kiểm tra mọi tổ hợp bằng E2E, bộ test sẽ lớn, chậm và khó bảo trì. Nhiều trường hợp chỉ kiểm tra lại cùng một quy tắc đã được xác nhận tốt hơn bằng unit test hoặc integration test.

Một bộ E2E nhỏ có thể xác nhận các đường đi xuyên suốt có rủi ro lớn nhất:

- Luồng thành công quan trọng nhất chứng minh các thành phần chính phối hợp được.
- Một hoặc vài luồng thất bại quan trọng chứng minh hệ thống giữ đúng trạng thái và xử lý bù.
- Một luồng quyền truy cập hoặc dữ liệu nhạy cảm có thể được thêm nếu đó là rủi ro trọng yếu của sản phẩm.

Mục tiêu không phải đạt một số lượng E2E cố định. Mục tiêu là có bằng chứng đáng tin cậy cho các hành trình có giá trị cao, trong khi phần lớn biến thể được xác nhận ở tầng có phản hồi nhanh.

## Tiêu chí chọn luồng có giá trị cao

Đánh giá mỗi ứng viên theo các câu hỏi sau:

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Giá trị nghiệp vụ | Nếu luồng này hỏng, người dùng hoặc hoạt động kinh doanh bị ảnh hưởng đến mức nào? |
| Mức độ xuyên hệ thống | Luồng có đi qua nhiều thành phần hoặc ranh giới quan trọng không? |
| Rủi ro tích hợp | Có khả năng lỗi do cấu hình, schema, giao thức, transaction hoặc thứ tự xử lý không? |
| Tần suất sử dụng | Đây có phải hành trình người dùng thường thực hiện không? |
| Tính đại diện | Luồng có kiểm tra được các thành phần chính mà không lặp lại quá nhiều test khác không? |
| Khả năng quan sát | Có thể xác nhận kết quả qua response, trạng thái lưu trữ hoặc sự kiện không? |
| Độ ổn định | Có thể tạo dữ liệu và kiểm soát phụ thuộc để test lặp lại không? |
| Chi phí điều tra | Khi thất bại, log và định danh tương quan có giúp tìm nguyên nhân không? |

Một luồng nên được ưu tiên khi nó vừa quan trọng với người dùng, vừa đi qua ranh giới dễ phát sinh lỗi và có cách xác nhận kết quả rõ ràng. Đừng chọn chỉ vì luồng có nhiều bước hoặc trông phức tạp; mỗi bước cần đóng góp bằng chứng cụ thể.

## Ví dụ: chọn hai luồng cho quy trình mua hàng

Giả sử ứng dụng bán hàng có các thành phần: API đặt hàng, dịch vụ đơn hàng, kho tồn, payment gateway, database và sự kiện xác nhận đơn hàng.

Một bộ E2E ban đầu có thể chọn hai luồng:

| Luồng | Kết quả cần xác nhận | Rủi ro được bao phủ |
|---|---|---|
| Thanh toán thành công | Đơn hàng được xác nhận đã thanh toán, tồn kho được cập nhật và sự kiện xác nhận được phát | Điều phối giữa API, nghiệp vụ, tồn kho, thanh toán, lưu trữ và thông điệp |
| Thanh toán bị từ chối | Đơn hàng không ở trạng thái đã thanh toán, phần tồn kho giữ trước đó được giải phóng và không có sự kiện xác nhận thành công | Xử lý lỗi, hoàn tác hoặc hành động bù và tính nhất quán trạng thái |

Hai luồng này kiểm tra hai kết quả có ý nghĩa khác nhau. Các biến thể như mã giảm giá, nhiều mức thuế, số lượng tối đa, định dạng địa chỉ hoặc từng kiểu lỗi tính toán nên được kiểm tra ở tầng unit hoặc integration tương ứng. Không cần nhân bản mọi tổ hợp đó thành E2E.

Nếu phân quyền là rủi ro đặc biệt quan trọng, có thể thêm một luồng thứ ba: người dùng không có quyền không thể đặt hàng thay cho tài khoản khác và dữ liệu của tài khoản khác không bị lộ. Hãy thêm luồng khi nó bảo vệ một rủi ro trọng yếu, không chỉ để tăng số lượng test.

## Viết hợp đồng cho luồng trước khi triển khai

Một luồng E2E tốt có tiền điều kiện, hành động và kết quả mong đợi rõ ràng. Có thể mô tả bằng ngôn ngữ nghiệp vụ trước khi viết mã:

~~~text
Feature: Đặt hàng

Scenario: Thanh toán thành công
  Given sản phẩm P-100 còn 5 đơn vị
  And khách hàng C-10 có giỏ hàng gồm 2 đơn vị P-100
  And payment sandbox chấp thuận giao dịch
  When khách hàng gửi yêu cầu đặt hàng
  Then API trả về mã đơn hàng
  And đơn hàng có trạng thái PAID
  And tồn kho còn 3 đơn vị
  And sự kiện OrderPaid được ghi nhận
~~~

Luồng thất bại:

~~~text
Scenario: Thanh toán bị từ chối
  Given sản phẩm P-100 còn 5 đơn vị
  And khách hàng C-10 có giỏ hàng gồm 2 đơn vị P-100
  And payment sandbox từ chối giao dịch
  When khách hàng gửi yêu cầu đặt hàng
  Then đơn hàng không có trạng thái PAID
  And phần tồn kho đã giữ được giải phóng
  And không có sự kiện OrderPaid
~~~

Ví dụ trên giả định hệ thống giữ tồn kho trước khi thu tiền và giải phóng phần giữ nếu thanh toán bị từ chối. Nếu sản phẩm có quy tắc khác, hãy mô tả đúng hợp đồng thực tế. Kiểm thử phải xác nhận quyết định nghiệp vụ đã thống nhất, không áp đặt trình tự triển khai tùy ý.

## Đi từ hành vi ngoài vào các tầng bên trong

Với một tính năng xuyên hệ thống, có thể dùng outside-in TDD:

1. Viết một kiểm thử ở ranh giới API mô tả hành trình người dùng quan trọng.
2. Chạy kiểm thử để xác nhận luồng chưa được hỗ trợ hoặc một phần hợp đồng còn thiếu.
3. Triển khai lát cắt nhỏ nhất để yêu cầu đi qua các thành phần cần thiết.
4. Khi phát hiện quy tắc nội bộ, viết unit test cho chính quy tắc đó.
5. Dùng test double ở các dịch vụ ngoài để điều khiển phản hồi và lỗi.
6. Khi các phần nhỏ đã xanh, chạy lại luồng E2E để xác nhận sự phối hợp.
7. Refactor các thành phần trong khi giữ hợp đồng đầu cuối ổn định.

Không nên dùng E2E thay cho mọi unit test. Một luồng API có thể chứng minh khách hàng đặt được hàng, nhưng không đủ để kiểm tra toàn bộ trường hợp biên của chính sách giá. Hãy đặt mỗi ví dụ ở tầng cho phản hồi tốt nhất.

## Ví dụ kiểm thử API đầu cuối bằng JUnit 5

Giả sử môi trường kiểm thử đã khởi động ứng dụng thật trên một base URL, kết nối database thử nghiệm và cấu hình payment sandbox. Một test client gửi yêu cầu qua HTTP, còn helper chỉ dùng để tạo dữ liệu và truy vấn kết quả qua giao diện kiểm thử được kiểm soát.

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class CheckoutE2ETest {
    private final CheckoutTestClient api = TestEnvironment.checkoutClient();
    private final TestData testData = TestEnvironment.testData();
    private final OrderReadModel orders = TestEnvironment.orderReadModel();

    @Test
    void customerCanCompletePurchase() {
        String suffix = TestIds.uniqueSuffix();
        String customerId = "customer-" + suffix;
        String productId = "product-" + suffix;

        testData.createCustomer(customerId);
        testData.createProduct(productId, 5, 15_000);
        testData.configurePaymentApproval();

        CheckoutResponse response = api.checkout(
            customerId,
            productId,
            2,
            "idem-" + suffix
        );

        assertEquals(201, response.statusCode());
        assertNotNull(response.orderId());

        OrderView order = orders.findById(response.orderId());
        assertEquals("PAID", order.status());
        assertEquals(30_000, order.total());
        assertEquals(3, testData.availableStock(productId));

        testData.awaitEvent(
            "OrderPaid",
            response.orderId()
        );
    }
}
~~~

Các lớp helper ở đây đại diện cho client HTTP, dữ liệu thử nghiệm và read model trong môi trường tích hợp. Trong dự án cụ thể, triển khai chúng bằng HTTP client hoặc thư viện kiểm thử API đang được sử dụng. Điều quan trọng là hành động chính phải đi qua entry point của ứng dụng, thay vì gọi trực tiếp phương thức nội bộ của CheckoutService.

Assertion bao phủ một số kết quả quan trọng:

- API chấp nhận yêu cầu và trả mã đơn hàng.
- Đơn hàng được lưu với trạng thái đã thanh toán.
- Tổng tiền phù hợp với giỏ hàng.
- Tồn kho thay đổi theo hợp đồng.
- Sự kiện nghiệp vụ cần thiết được phát ra.

Không nên xác nhận mọi cột database hoặc mọi lời gọi nội bộ. Chỉ kiểm tra các trạng thái và tác dụng phụ mà caller hoặc hệ thống liên quan dựa vào.

## Kiểm tra luồng thất bại và tính nhất quán

Một luồng E2E thất bại cần xác nhận hệ thống không để lại trạng thái nửa chừng. Ví dụ, payment sandbox từ chối giao dịch:

~~~java
@Test
void declinedPaymentDoesNotConfirmOrder() {
    String suffix = TestIds.uniqueSuffix();
    String customerId = "customer-" + suffix;
    String productId = "product-" + suffix;

    testData.createCustomer(customerId);
    testData.createProduct(productId, 5, 15_000);
    testData.configurePaymentDecline();

    CheckoutResponse response = api.checkout(
        customerId,
        productId,
        2,
        "idem-" + suffix
    );

    assertEquals(402, response.statusCode());

    OrderView order = orders.findByCheckoutKey("idem-" + suffix);
    assertEquals("PAYMENT_FAILED", order.status());
    assertEquals(5, testData.availableStock(productId));

    testData.assertNoEvent(
        "OrderPaid",
        order.id()
    );
}
~~~

Mã HTTP và trạng thái nghiệp vụ cần tuân theo API contract của sản phẩm. Ví dụ dùng 402 để minh họa; hệ thống có thể chọn mã khác. Điều cần xác nhận là thanh toán bị từ chối không làm đơn hàng được đánh dấu đã thanh toán, phần tồn kho giữ chỗ được xử lý đúng và sự kiện thành công không xuất hiện.

Nếu hệ thống dùng eventual consistency, không phải mọi trạng thái đều cập nhật ngay trong cùng request. Hãy chờ điều kiện nghiệp vụ với timeout hữu hạn thay vì kiểm tra quá sớm hoặc dùng sleep cố định.

## Xử lý thông điệp và tác vụ bất đồng bộ

Một luồng đầu cuối có thể phát sự kiện qua message broker, xử lý bởi worker rồi cập nhật read model. Trong trường hợp đó, response HTTP thành công chưa chứng minh toàn bộ hành trình đã hoàn tất.

Nên kiểm tra theo correlation ID hoặc business key duy nhất để xác định đúng sự kiện của ca test. Ví dụ:

1. Gửi yêu cầu đặt hàng với idempotency key duy nhất.
2. Lấy order ID từ response.
3. Chờ read model hoặc event store ghi nhận OrderPaid với order ID đó.
4. Xác nhận trạng thái và dữ liệu quan trọng.
5. Nếu quá thời hạn, thất bại với thông báo có order ID và trạng thái cuối cùng đã quan sát.

Không nên đợi bằng một khoảng thời gian cố định rồi giả định worker đã xử lý. Có thể dùng polling có deadline, callback, latch hoặc test consumer có timeout. Timeout phải đủ cho môi trường CI nhưng không kéo dài vô hạn.

Nếu cần xác nhận message broker thật, hãy chạy một số integration/E2E test với broker thử nghiệm. Phần lớn logic xử lý message, retry và chuyển trạng thái vẫn nên được kiểm tra nhanh bằng unit test và fake broker.

## Kiểm soát dịch vụ bên ngoài

Giao tiếp với dịch vụ ngoài là nguồn gây mất ổn định thường gặp. Payment gateway, email, SMS, bản đồ hoặc hệ thống định danh có thể chậm, giới hạn tần suất, thay đổi dữ liệu hoặc không sẵn sàng.

Một môi trường E2E nên quyết định rõ từng ranh giới:

| Phụ thuộc | Cách dùng trong E2E |
|---|---|
| Ứng dụng và các module nội bộ | Chạy triển khai thật của ứng dụng |
| Database | Database thử nghiệm với schema và migration thật |
| Message broker | Broker thử nghiệm khi luồng cần xác nhận giao nhận |
| Payment gateway | Sandbox hoặc server giả lập có kịch bản điều khiển |
| Email/SMS | Sink hoặc server giả lập để kiểm tra nội dung và người nhận |
| Dịch vụ bên thứ ba không trọng tâm | Fake hoặc stub tại adapter boundary |
| Dịch vụ ngoài là trọng tâm tích hợp | Sandbox thật trong một số kiểm thử hợp đồng/tích hợp được kiểm soát |

Không gửi giao dịch thanh toán thật hoặc email đến người dùng thật từ E2E thông thường. Nếu mục tiêu là xác nhận adapter giao tiếp đúng với nhà cung cấp, dùng sandbox và dữ liệu được nhà cung cấp cho phép.

Hãy phân biệt rõ kết quả của sandbox với hệ thống production. Một sandbox thành công không chứng minh mọi cấu hình production đều đúng, nhưng nó cung cấp bằng chứng về giao thức và tích hợp trong phạm vi môi trường thử nghiệm.

## Dữ liệu kiểm thử phải cô lập và có thể tái tạo

E2E thường tạo dữ liệu qua nhiều thành phần. Dùng mã định danh riêng cho mỗi test run để tránh xung đột giữa các ca chạy song song hoặc giữa nhiều worker CI.

Các nguyên tắc hữu ích:

- Tạo customer ID, product ID, order key và correlation ID riêng cho từng ca.
- Khởi tạo số lượng tồn kho và trạng thái thanh toán rõ ràng.
- Không dựa vào dữ liệu còn sót từ lần chạy trước.
- Dùng API quản trị hoặc fixture loader dành riêng cho môi trường test.
- Dọn dữ liệu theo namespace của ca hoặc tạo database/schema riêng cho test run.
- Giữ dữ liệu nền bất biến nếu nhiều ca cần đọc chung.
- Dùng idempotency key để tránh tạo đơn hàng trùng khi test retry request.
- Ghi lại ID và correlation ID trong thông báo lỗi để điều tra.

Không dùng cùng một khách hàng hoặc sản phẩm mutable cho mọi E2E nếu các ca có thể cập nhật giỏ hàng, tồn kho hoặc trạng thái tài khoản. Một ca có thể làm thay đổi đầu vào của ca khác và khiến lỗi phụ thuộc thứ tự.

## Không biến E2E thành bản sao của mọi kiểm thử

Một bộ E2E quá lớn thường gặp các vấn đề:

- Chạy chậm khiến nhóm ít chạy trong lúc phát triển.
- Lỗi khó định vị vì nhiều thành phần cùng tham gia.
- Dữ liệu và môi trường phức tạp làm test dễ chập chờn.
- Assertion gắn vào chi tiết giao diện hoặc database khiến refactor gây lỗi giả.
- Nhiều test lặp lại cùng một quy tắc ở các đầu vào khác nhau.
- Chi phí bảo trì tăng nhanh hơn giá trị bằng chứng thu được.

Hãy đặt nhiều tổ hợp quy tắc ở unit test, kiểm tra adapter và repository ở integration test, còn E2E giữ cho một số hành trình xuyên hệ thống có giá trị cao.

| Tầng kiểm thử | Câu hỏi chính | Ví dụ |
|---|---|---|
| Unit | Quy tắc này đúng với các đầu vào và biên không? | Tính giảm giá, kiểm tra quyền, chuyển trạng thái |
| Integration | Hai thành phần thật có giao tiếp đúng không? | Repository với database, adapter với broker |
| Contract | Hai hệ thống có tuân theo cùng giao thức không? | Request/response với payment provider |
| End-to-end | Hành trình nghiệp vụ quan trọng có hoàn tất xuyên hệ thống không? | Khách đặt hàng và nhận xác nhận |

Một E2E nên có lý do tồn tại riêng: nó chứng minh một kết quả phối hợp mà các tầng nhỏ hơn không thể chứng minh riêng lẻ.

## Giữ E2E ổn định trong CI

Một luồng E2E cần môi trường được khởi tạo và dọn theo quy trình có thể lặp lại:

- Khởi động đúng phiên bản ứng dụng và phụ thuộc thử nghiệm.
- Áp dụng migration vào database sạch hoặc schema riêng.
- Chờ health check của dịch vụ trước khi chạy test.
- Cấu hình sandbox và secret thử nghiệm qua cơ chế an toàn của CI.
- Chạy các luồng E2E đã chọn với dữ liệu cô lập.
- Thu thập log, trace, request ID và báo cáo khi thất bại.
- Dọn dữ liệu hoặc hủy môi trường sau khi hoàn tất.

Không nên khởi động lại toàn bộ hạ tầng cho mỗi assertion. Có thể dùng một môi trường cho một test suite và namespace riêng cho từng ca, miễn là trạng thái được cô lập.

Khi test thất bại, báo cáo cần cho biết bước nào không đạt: HTTP response, trạng thái đơn hàng, tồn kho, sự kiện hay phản hồi của dịch vụ ngoài. Nếu chỉ có thông báo “expected true”, việc điều tra sẽ mất thời gian.

Đừng tự động retry mọi E2E thất bại để làm build xanh. Retry có thể giúp xác định test chập chờn, nhưng cần ghi nhận lần chạy đầu và nguyên nhân. Một test chỉ xanh sau retry vẫn là tín hiệu môi trường hoặc đồng bộ cần điều tra.

## Chẩn đoán lỗi theo ranh giới

Khi một E2E thất bại, dùng các quan sát đã thu thập để thu hẹp phạm vi:

1. **Request không tới ứng dụng:** kiểm tra health check, URL, cổng, xác thực và cấu hình môi trường.
2. **API trả lỗi xác thực:** kiểm tra token, vai trò và dữ liệu người dùng.
3. **Nghiệp vụ trả kết quả sai:** chạy unit test liên quan để kiểm tra quy tắc.
4. **Database không có trạng thái mong đợi:** kiểm tra transaction, repository, migration và connection.
5. **Sự kiện không xuất hiện:** kiểm tra outbox, broker, consumer và correlation ID.
6. **Dịch vụ ngoài phản hồi sai:** kiểm tra kịch bản sandbox, timeout và mapping lỗi.
7. **Chỉ thất bại khi chạy song song:** kiểm tra ID dùng chung, namespace và cleanup.

E2E là chỉ báo rằng hành trình bị hỏng; nó không nhất thiết xác định chính xác thành phần gây lỗi. Dùng log, trace và kiểm thử tầng thấp để định vị, sau đó bổ sung test nhỏ ở tầng thích hợp để bảo vệ quy tắc vừa phát hiện.

## Quy trình chọn và phát triển một bộ E2E nhỏ

Một nhóm có thể thực hiện theo trình tự:

1. **Liệt kê hành trình người dùng quan trọng:** bắt đầu từ các mục tiêu sản phẩm, không bắt đầu từ danh sách endpoint.
2. **Đánh giá rủi ro xuyên hệ thống:** tìm các luồng đi qua database, message broker, payment hoặc phân quyền.
3. **Chọn luồng đại diện:** ưu tiên một luồng thành công quan trọng và một luồng thất bại có xử lý bù hoặc bảo vệ dữ liệu.
4. **Viết hợp đồng hành vi:** xác định tiền điều kiện, hành động, trạng thái cuối và tác dụng phụ quan sát được.
5. **Chọn phạm vi môi trường:** quyết định thành phần nào chạy thật, thành phần ngoài nào dùng sandbox hoặc fake.
6. **Chuẩn bị dữ liệu cô lập:** tạo định danh riêng và cách cleanup rõ ràng.
7. **Tự động hóa qua entry point thật:** gửi request hoặc thao tác như caller thực tế.
8. **Xác nhận một số kết quả quan trọng:** response, trạng thái lưu trữ và sự kiện cần thiết.
9. **Bổ sung kiểm thử nhanh cho biến thể:** chuyển các trường hợp biên và tổ hợp quy tắc về unit/integration test.
10. **Đưa vào CI và theo dõi độ ổn định:** thu thập log, thời gian chạy và tỷ lệ thất bại không do sản phẩm.

Nếu một luồng E2E trở nên khó hiểu, hãy chia assertion theo giai đoạn hoặc bổ sung test tầng thấp. Không nhất thiết chia một hành trình thành nhiều E2E nhỏ nếu điều đó làm mất ý nghĩa đầu cuối; thay vào đó, giữ một test hành trình và dùng các test khác để kiểm tra chi tiết nội bộ.

## Những lỗi thường gặp

- **Chọn quá nhiều luồng:** bộ E2E chậm và trùng lặp với unit test.
- **Chỉ kiểm tra luồng thành công:** bỏ sót xử lý từ chối, timeout hoặc hoàn tác.
- **Gọi trực tiếp service nội bộ:** test không đi qua ranh giới mà caller thực sự sử dụng.
- **Dùng dịch vụ production thật:** có thể tạo giao dịch, email hoặc dữ liệu thật ngoài ý muốn.
- **Dùng dữ liệu cố định dùng chung:** các ca xung đột hoặc phụ thuộc thứ tự.
- **Chỉ kiểm tra HTTP 200:** response thành công không chứng minh trạng thái lưu trữ và sự kiện đúng.
- **Chờ bất đồng bộ bằng sleep cố định:** test chậm và dễ chập chờn.
- **Assertion quá sâu vào schema nội bộ:** refactor không đổi hành vi vẫn làm test thất bại.
- **Không có log hoặc correlation ID:** khó tìm nguyên nhân qua nhiều dịch vụ.
- **Retry để che lỗi:** mất tín hiệu về môi trường không ổn định.
- **Không có cleanup:** dữ liệu và tài nguyên tồn tại qua nhiều lần chạy.

## Danh sách rà soát trước khi hoàn tất

- Bộ E2E chỉ gồm một số ít hành trình có giá trị và rủi ro cao.
- Có luồng thành công quan trọng và các nhánh thất bại trọng yếu.
- Mỗi luồng có tiền điều kiện, hành động và kết quả cuối rõ ràng.
- Hành động chính đi qua entry point thật của ứng dụng.
- Database và các module nội bộ chạy trong cấu hình thử nghiệm đại diện.
- Dịch vụ ngoài dùng sandbox hoặc test double có kiểm soát.
- Assertion tập trung vào kết quả nghiệp vụ và tác dụng phụ thuộc hợp đồng.
- Dữ liệu có ID/namespace riêng và cleanup đúng quyền sở hữu.
- Tác vụ bất đồng bộ được chờ theo điều kiện với timeout.
- Log, trace và correlation ID hỗ trợ điều tra.
- Các biến thể và trường hợp biên được đặt ở unit hoặc integration test.
- E2E được chạy trong CI ở thời điểm phù hợp và theo dõi độ ổn định.

Chọn số ít luồng đầu cuối giúp nhóm có bằng chứng rằng các thành phần quan trọng thực sự phối hợp để hoàn thành hành trình nghiệp vụ. Hãy ưu tiên luồng có giá trị người dùng cao, rủi ro tích hợp đáng kể và kết quả quan sát được; thường bắt đầu với luồng thành công cốt lõi cùng một nhánh thất bại quan trọng. Giữ các quy tắc và tổ hợp biên ở tầng kiểm thử nhanh, cô lập dữ liệu và dịch vụ ngoài, rồi dùng E2E như một xác nhận xuyên hệ thống đáng tin cậy trong chu trình TDD.
