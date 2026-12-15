# Tổ chức bộ kiểm thử theo thành phần, hành vi và ranh giới

Khi một dự án phát triển bằng Test-Driven Development (TDD) lớn dần, số lượng test cũng tăng theo. Nếu tất cả test nằm trong một vài lớp lớn, hoặc được đặt tên theo chi tiết triển khai, nhóm sẽ khó tìm đúng test, khó hiểu phạm vi kiểm tra và khó xác định cần chạy nhóm nào khi thay đổi mã. Một bộ kiểm thử tốt cần có cấu trúc giúp người đọc tìm được hành vi cần xác minh, hiểu thành phần đang chịu trách nhiệm và nhận ra ranh giới nào đang được kiểm tra.

Có ba góc nhìn hữu ích khi tổ chức test suite:

- **Theo thành phần (component):** test được đặt gần thành phần hoặc package mà chúng xác minh.
- **Theo hành vi (behavior):** test được nhóm theo use case, quy tắc nghiệp vụ hoặc tình huống mà người dùng và hệ thống quan tâm.
- **Theo ranh giới (boundary):** test được phân biệt theo nơi các thành phần giao tiếp, chẳng hạn HTTP, cơ sở dữ liệu, hàng đợi hoặc dịch vụ bên ngoài.

Ba góc nhìn này bổ sung cho nhau. Cấu trúc thư mục có thể phản ánh thành phần hoặc tính năng, tên test thể hiện hành vi, còn package hay tag riêng giúp nhận biết test đang xác minh ranh giới nào. Không cần chọn một cách duy nhất cho toàn bộ dự án; hãy chọn cấu trúc làm cho test dễ tìm, dễ đọc, chạy đúng phạm vi và ít phụ thuộc vào chi tiết nội bộ.

## 1. Tổ chức theo thành phần

Tổ chức theo thành phần đặt test cạnh hoặc theo cấu trúc package của mã sản phẩm. Cách này phù hợp khi dự án có các module hoặc package với trách nhiệm rõ ràng, ví dụ `orders`, `payments`, `inventory` và `customers`.

Một cấu trúc Java đơn giản có thể như sau:

```text
src/
  main/
    java/com/example/shop/
      orders/
        PlaceOrderService.java
        OrderRepository.java
      payments/
        PaymentGateway.java
      inventory/
        InventoryService.java
  test/
    java/com/example/shop/
      orders/
        PlaceOrderServiceTest.java
        OrderPricingTest.java
      payments/
        PaymentAdapterTest.java
      inventory/
        InventoryServiceTest.java
```

Người phát triển mở `PlaceOrderService.java` có thể nhanh chóng tìm thấy `PlaceOrderServiceTest.java`. Khi một thành phần thay đổi, nhóm cũng dễ xác định vùng test gần nhất cần xem xét.

**Ưu điểm:**

- Dễ điều hướng vì cấu trúc test tương ứng với package mã sản phẩm.
- Giúp phân chia quyền sở hữu theo module hoặc nhóm phụ trách.
- Thuận tiện khi chạy test của một package hoặc thành phần.
- Làm rõ vùng mã chưa có test khi review một thành phần mới.

**Hạn chế:**

- Dễ tổ chức test theo tên lớp và phương thức thay vì theo hành vi nghiệp vụ.
- Một use case có thể đi qua nhiều thành phần; test bị chia nhỏ ở nhiều nơi khiến khó nhìn toàn bộ luồng.
- Khi refactor hoặc đổi tên lớp, đường dẫn test có thể thay đổi dù hành vi không đổi.

Để giảm nhược điểm, tên test nên mô tả hành vi thay vì lặp lại tên phương thức. `rejectsOrderWhenInventoryIsInsufficient` cho biết điều gì cần đúng rõ hơn `testPlaceOrder2` hoặc `callsReserveMethod`.

## 2. Tổ chức theo hành vi

Tổ chức theo hành vi bắt đầu từ những gì hệ thống phải làm. Test được nhóm theo use case, quy tắc hoặc năng lực sản phẩm như đặt hàng, hủy đơn, hoàn tiền, tính phí vận chuyển và quản lý tồn kho.

Ví dụ, một nhóm test cho hành vi đặt hàng có thể gồm:

- Đặt hàng thành công khi còn hàng và thanh toán được duyệt.
- Từ chối đặt hàng khi không đủ tồn kho.
- Giải phóng hàng đã giữ khi thanh toán bị từ chối.
- Không tạo đơn hàng đã thanh toán khi cổng thanh toán gặp lỗi.
- Không thu tiền hai lần khi yêu cầu được gửi lại với cùng khóa idempotency.

Các test này mô tả hợp đồng nghiệp vụ từ góc nhìn người sử dụng. Người đọc không cần biết service nội bộ được chia thành bao nhiêu lớp để hiểu hệ thống cần làm gì.

Một cấu trúc theo tính năng có thể là:

```text
src/test/java/com/example/shop/
  order_placement/
    PlaceOrderSuccessTest.java
    PlaceOrderFailureTest.java
    PlaceOrderRetryTest.java
  order_cancellation/
    CancelOrderTest.java
    CancelPaidOrderTest.java
  shipping/
    ShippingEligibilityTest.java
    ShippingFeeCalculationTest.java
```

Tên thư mục có thể theo quy ước của nhóm; trong Java, package thường dùng chữ thường và không dùng dấu gạch ngang. Dù nhóm theo tính năng hay package, hãy giữ tên nhất quán và tránh tạo quá nhiều thư mục chỉ chứa một test đơn giản.

**Ưu điểm:**

- Test phản ánh yêu cầu và ngôn ngữ nghiệp vụ.
- Dễ truy vết tiêu chí chấp nhận sang test case.
- Hỗ trợ thảo luận với product owner, analyst và QA.
- Thường bền vững hơn khi cấu trúc lớp bên trong thay đổi.

**Hạn chế:**

- Một hành vi có thể liên quan nhiều thành phần và khó xác định vị trí đặt test.
- Nếu nhóm test theo use case quá rộng, test có thể trở thành integration test chậm.
- Các test kiểm tra cùng một thành phần có thể bị phân tán trong nhiều nhóm tính năng.

Giải pháp thường dùng là giữ test đơn vị gần package thành phần, nhưng đặt tên theo hành vi; với test cấp cao đi qua nhiều thành phần, nhóm theo tính năng hoặc use case.

## 3. Tổ chức theo ranh giới

Ranh giới là nơi dữ liệu hoặc lời gọi đi từ một phần của hệ thống sang phần khác. Những ranh giới thường gặp gồm:

- HTTP controller nhận request và trả response.
- Repository chuyển đối tượng miền thành truy vấn cơ sở dữ liệu.
- Adapter gọi API thanh toán hoặc dịch vụ bên thứ ba.
- Producer và consumer trao đổi message qua broker.
- Ứng dụng giao tiếp với file system, cache, email hoặc hệ thống định danh.

Test ở ranh giới thường cần xác minh việc chuyển đổi dữ liệu, xử lý lỗi, giao thức và hợp đồng. Chúng có thể được tổ chức riêng để phân biệt với unit test của logic thuần.

Ví dụ cấu trúc:

```text
src/test/java/com/example/shop/
  unit/
    orders/
    pricing/
  boundary/
    http/
      PlaceOrderControllerTest.java
    persistence/
      SqlOrderRepositoryIT.java
    messaging/
      OrderEventConsumerIT.java
    external/
      PaymentGatewayContractTest.java
  acceptance/
    PlaceOrderAcceptanceTest.java
```

Tên `IT` thường được dùng cho integration test theo quy ước dự án; đây không phải quy tắc bắt buộc của Java. Có thể dùng package riêng, source set riêng hoặc JUnit tag để chọn nhóm test.

**Ưu điểm:**

- Làm rõ test nào cần hạ tầng hoặc hệ thống bên ngoài.
- Hỗ trợ chạy unit test nhanh thường xuyên và chạy integration test ở bước phù hợp trong CI.
- Giúp tìm lỗi chuyển đổi dữ liệu, cấu hình hoặc giao thức ở đúng nơi.
- Dễ xác định test cần môi trường riêng như database container hoặc broker.

**Hạn chế:**

- Một test có thể kiểm tra nhiều ranh giới và khó phân loại nếu chỉ dựa vào thư mục.
- Nếu tách ranh giới quá cứng, test có thể lặp lại setup hoặc assertion.
- Việc đặt tên “integration” không tự cho biết test đang xác minh hợp đồng nào.

Hãy ghi rõ ranh giới và mục tiêu trong tên hoặc mô tả test. `SqlOrderRepositoryIT_persistsOrderAndReadsItBack` cho biết rõ hơn một tên chung `DatabaseTest`.

## 4. Kết hợp ba góc nhìn

Một cấu trúc thực tế thường kết hợp cả ba:

| Góc nhìn | Dùng để trả lời | Nơi thể hiện phù hợp |
|---|---|---|
| Thành phần | Test này thuộc vùng mã nào? | Package hoặc thư mục gần component |
| Hành vi | Hệ thống cần làm gì trong tình huống nào? | Tên lớp, tên phương thức, mô tả test và nhóm theo use case |
| Ranh giới | Test xác minh kết nối hoặc chuyển đổi nào? | Package/tag/source set cho unit, integration, contract và acceptance |

Ví dụ, `orders/PlaceOrderServiceTest` thuộc thành phần `orders`, tên test mô tả hành vi đặt hàng, còn test dùng fake cho các cổng ra nên được phân loại là unit test. Một test `persistence/SqlOrderRepositoryIT` thuộc ranh giới lưu trữ, kiểm tra hợp đồng repository bằng database thật và được gắn tag integration.

Đừng ép một test phải xuất hiện ở nhiều thư mục hoặc sao chép test để thỏa cả ba cách phân loại. Hãy chọn một vị trí chính, sau đó dùng tên, tag hoặc metadata để bổ sung thông tin cần tìm kiếm.

## 5. Phân loại theo cấp độ kiểm thử

Ngoài vị trí, test suite nên phân biệt cấp độ kiểm thử vì mỗi cấp có tốc độ, phạm vi và phụ thuộc khác nhau.

| Cấp độ | Phạm vi thường gặp | Phụ thuộc | Mục tiêu |
|---|---|---|---|
| Unit test | Một hàm, lớp hoặc nhóm đối tượng nhỏ | Đối tượng thật trong bộ nhớ, fake/stub/mock khi cần | Phản hồi nhanh về logic và quy tắc |
| Component test | Một thành phần cùng các cộng tác viên gần nó | Có thể dùng adapter hoặc hạ tầng cục bộ | Xác minh hành vi của thành phần như một khối |
| Integration test | Hai hay nhiều thành phần hoặc adapter được nối thật | Database, broker, filesystem hoặc service test | Xác minh các thành phần phối hợp đúng |
| Contract test | Một phía của giao tiếp theo hợp đồng đã thống nhất | Provider/consumer giả lập hoặc môi trường kiểm tra | Phát hiện lệch hợp đồng giữa hai hệ thống |
| Acceptance/E2E test | Luồng nghiệp vụ từ giao diện hoặc API đến kết quả | Môi trường ứng dụng gần hoàn chỉnh | Xác nhận hành vi người dùng hoặc tiêu chí chấp nhận |

Đây là cách phân loại theo phạm vi, không phải thang đo chất lượng. Unit test không mặc nhiên tốt hơn integration test; mỗi loại giải quyết một câu hỏi khác nhau. Bộ test cần đủ các cấp phù hợp với rủi ro, nhưng không nên đẩy mọi quy tắc đơn giản lên E2E vì test sẽ chậm và khó chẩn đoán.

## 6. Ví dụ tổ chức package và tên test trong Java/JUnit 5

Giả sử ứng dụng bán hàng có use case đặt hàng, tính giá và lưu trữ. Một cấu trúc đơn giản:

```text
src/test/java/com/example/shop/
  orders/
    PlaceOrderServiceTest.java
    OrderCancellationTest.java
    OrderIdempotencyTest.java
  pricing/
    ShippingPolicyTest.java
    DiscountPolicyTest.java
  adapters/
    http/
      PlaceOrderControllerTest.java
    persistence/
      SqlOrderRepositoryIT.java
    payment/
      PaymentGatewayContractTest.java
  acceptance/
    CustomerPlacesOrderTest.java
```

Tên phương thức nên mô tả điều kiện và kết quả mong đợi. Một quy ước dễ đọc là `doesExpectedBehavior_whenCondition` hoặc `expectedOutcome_whenCondition`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class PlaceOrderServiceTest {
    @Test
    void returnsOutOfStock_whenInventoryCannotReserveItems() {
        // Arrange: fake inventory báo không đủ hàng.
        // Act: gọi use case đặt hàng.
        // Assert: kết quả là OUT_OF_STOCK và không thu tiền.
    }

    @Test
    void marksOrderPaid_whenPaymentIsApproved() {
        // Arrange: inventory giữ hàng thành công, payment stub trả APPROVED.
        // Act: gọi use case đặt hàng.
        // Assert: đơn hàng có trạng thái PAID.
    }
}
```

Phần thân trên là khung minh họa tên và cấu trúc Arrange–Act–Assert; trong test thực tế, hãy thay comment bằng fixture, lời gọi và assertion cụ thể. Không cần đưa mọi chi tiết dữ liệu vào tên phương thức; tên nên đủ để người đọc hiểu tình huống khi xem danh sách test.

## 7. Dùng JUnit tags để phân loại test

JUnit 5 cho phép gắn `@Tag` để phân loại test theo cấp độ, thời gian hoặc yêu cầu môi trường. Ví dụ:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    @Test
    @Tag("unit")
    void grantsFreeShippingAtMemberThreshold() {
        // Test logic chính sách không cần hạ tầng ngoài.
    }
}

class SqlOrderRepositoryIT {
    @Test
    @Tag("integration")
    @Tag("database")
    void persistsOrderAndReadsItBack() {
        // Test adapter với DBMS kiểm thử.
    }
}
```

Tag có thể được dùng để chọn test trong IDE hoặc build tool. Hãy thống nhất một bộ tag nhỏ, có ý nghĩa rõ ràng, ví dụ:

- `unit`: test nhanh, không cần hạ tầng ngoài.
- `integration`: kiểm tra kết nối giữa thành phần hoặc adapter thật.
- `contract`: kiểm tra hợp đồng provider/consumer.
- `acceptance`: kiểm tra tiêu chí chấp nhận ở mức người dùng.
- `slow`: test có thời gian chạy dài hoặc cần tài nguyên đặc biệt.

Không gắn quá nhiều tag trùng nghĩa. Một test có thể mang nhiều tag nếu chúng thể hiện các chiều độc lập, chẳng hạn `integration` và `database`.

## 8. Tách fixture và dữ liệu kiểm thử hợp lý

Fixture là dữ liệu và đối tượng chuẩn bị để chạy test. Cách tổ chức fixture ảnh hưởng trực tiếp đến khả năng đọc và tính độc lập của suite.

- Đặt fixture chỉ dùng cho một lớp test ở gần lớp đó, thường là phương thức factory private hoặc builder nhỏ.
- Chia sẻ factory khi nhiều test thực sự dùng chung một quy tắc tạo dữ liệu và factory có tên rõ ràng.
- Đặt dữ liệu lớn, tĩnh hoặc nhiều biến thể trong test resource khi việc nhúng vào mã làm test khó đọc.
- Tạo trạng thái mới cho mỗi test nếu đối tượng có thể thay đổi; tránh dùng collection mutable static.
- Dùng giá trị mặc định hợp lệ, nhưng để điều kiện quyết định kết quả xuất hiện ngay trong test.
- Tránh một lớp `TestUtils` khổng lồ chứa mọi helper không liên quan.

Ví dụ, một builder đơn giản có thể giúp tạo đơn hàng hợp lệ:

```java
final class OrderBuilder {
    private String id = "order-1";
    private String sku = "BOOK-1";
    private int quantity = 1;
    private long totalInCents = 2_500;

    OrderBuilder withQuantity(int quantity) {
        this.quantity = quantity;
        return this;
    }

    OrderBuilder withTotal(long totalInCents) {
        this.totalInCents = totalInCents;
        return this;
    }

    Order build() {
        return new Order(id, sku, quantity, totalInCents);
    }
}
```

Test có thể viết `new OrderBuilder().withQuantity(2).build()`. Builder nên giữ ít mặc định và phương thức cần thiết; nếu nó trở thành một framework phức tạp, việc chuẩn bị dữ liệu sẽ khó hiểu hơn constructor hoặc factory đơn giản.

## 9. Tổ chức test cho các ranh giới kiến trúc

Với kiến trúc có ports and adapters, hãy phân loại test theo vai trò của adapter:

| Ranh giới | Điều cần kiểm tra | Cách test thường dùng |
|---|---|---|
| Cổng vào/use case | Quy tắc và kết quả ứng dụng | Unit/component test với fake cho cổng ra |
| HTTP adapter | Mapping request, validation, status code và response | Web slice test hoặc adapter test với use case fake |
| Repository adapter | Mapping entity, SQL, constraint, transaction | Integration test với DBMS phù hợp |
| Payment adapter | Mapping request/response, timeout và lỗi provider | Contract test hoặc test với HTTP stub; có kiểm thử provider sandbox khi cần |
| Message consumer | Deserialize, xử lý message, ack/retry/dead-letter | Component/integration test với broker hoặc harness phù hợp |

Không nên dùng một test E2E duy nhất để thay thế mọi test ranh giới. Khi E2E thất bại, nguyên nhân có thể nằm ở nhiều lớp và khó định vị. Test adapter hẹp giúp tìm đúng vấn đề; E2E xác nhận luồng tổng thể ở mức người dùng.

## 10. Giữ suite nhanh và dễ chạy

Test suite lớn cần chiến lược chạy phù hợp. Có thể chia thành các nhóm:

1. **Vòng phản hồi nhanh:** unit test và component test chạy thường xuyên trong lúc phát triển.
2. **Kiểm tra ranh giới:** integration và contract test chạy khi thay đổi adapter, schema, message hoặc API; thường chạy trong CI.
3. **Luồng người dùng:** acceptance/E2E test chạy trên môi trường được dựng riêng ở các giai đoạn phù hợp.
4. **Test chuyên biệt:** stress, performance hoặc kiểm thử cần hạ tầng đặc biệt chạy theo lịch hoặc pipeline riêng.

Việc chia nhóm không được làm test quan trọng biến mất khỏi pipeline. Hãy xác định rõ nhóm nào chạy ở local, khi tạo pull request và trước khi phát hành. Nếu một test bị loại khỏi pipeline vì chậm hoặc chập chờn, cần có chủ sở hữu và kế hoạch xử lý.

Một số nguyên tắc giữ suite ổn định:

- Mỗi test tự chuẩn bị dữ liệu và không phụ thuộc thứ tự chạy.
- Dọn tài nguyên như server, container, file tạm và executor sau test.
- Dùng thời gian, locale và cấu hình tường minh thay vì giá trị mặc định của máy.
- Không gọi dịch vụ production hoặc dùng dữ liệu production trong test tự động.
- Khi test thất bại, thông báo cần cho biết hành vi và dữ liệu liên quan.
- Chạy lại test chập chờn để điều tra nguyên nhân, không chỉ thêm retry để che lỗi.

## 11. Tránh tổ chức quá mức

Một test suite không cần nhiều tầng thư mục, base class và helper chỉ để tạo cảm giác có cấu trúc. Một số dấu hiệu thiết kế test đang quá phức tạp:

- Phải mở nhiều lớp cha hoặc helper mới biết test thực sự xác minh điều gì.
- Test class chỉ có một phương thức nhưng lại cần nhiều tầng package và cấu hình.
- Cùng một test bị sao chép ở cả thư mục component và behavior.
- Một base test chứa nhiều hook tùy biến mà các lớp con khó hiểu.
- Tag có quá nhiều giá trị gần nghĩa khiến không ai biết nên dùng tag nào.
- Test phải biết tên phương thức private hoặc thứ tự gọi nội bộ để chạy đúng.

Hãy bắt đầu với cấu trúc đơn giản nhất phù hợp với quy mô hiện tại. Khi nhóm gặp khó khăn thực tế trong tìm kiếm, chạy chọn lọc hoặc truy vết yêu cầu, mới thêm package, tag hoặc test harness giải quyết đúng khó khăn đó.

## 12. Quy trình thiết lập cấu trúc test suite cho dự án

1. **Nhận diện các thành phần chính.** Liệt kê module/package theo trách nhiệm nghiệp vụ hoặc kỹ thuật.
2. **Liệt kê use case và hành vi quan trọng.** Dùng yêu cầu và tiêu chí chấp nhận để xác định các nhóm test cần có.
3. **Đánh dấu ranh giới.** Xác định nơi có HTTP, persistence, message, filesystem hoặc dịch vụ ngoài.
4. **Chọn cấp độ test cho từng hành vi.** Đưa logic nhỏ vào unit test; kiểm tra adapter và tích hợp ở tầng phù hợp.
5. **Chọn cấu trúc thư mục/package.** Ưu tiên tương ứng với mã sản phẩm hoặc nhóm tính năng; không tạo nhiều bản sao.
6. **Đặt quy ước tên.** Tên test mô tả điều kiện và kết quả; tên lớp gắn với component hoặc use case.
7. **Thiết lập tag và nhóm chạy.** Chỉ tạo những nhóm cần cho vòng phản hồi và CI.
8. **Quy định cách dùng fixture.** Giữ fixture cục bộ trước, chia sẻ khi có nhu cầu thật.
9. **Kiểm tra khả năng tìm kiếm.** Một thành viên mới có thể tìm test cho một hành vi và test cho một adapter mà không phải biết toàn bộ kiến trúc.
10. **Điều chỉnh theo thay đổi.** Khi module hoặc use case phát triển, refactor cấu trúc test để vẫn phản ánh trách nhiệm hiện tại.

## 13. Checklist review cấu trúc test suite

- Test có vị trí chính rõ ràng theo component hoặc tính năng không?
- Tên test có diễn đạt hành vi, điều kiện và kết quả mong đợi không?
- Test cấp đơn vị có tránh phụ thuộc hạ tầng không cần thiết không?
- Test ranh giới có được nhận diện và chạy ở nhóm phù hợp không?
- Có contract test cho các giao tiếp quan trọng giữa consumer và provider không?
- Acceptance test có tập trung vào luồng người dùng và tiêu chí chấp nhận không?
- Fixture có ngắn, dễ hiểu và độc lập giữa các test không?
- Tag có ít, rõ nghĩa và được dùng nhất quán không?
- Test có thể chạy riêng và không phụ thuộc thứ tự không?
- Nhóm có biết test nào chạy local, trên pull request và trước phát hành không?
- Khi một test thất bại, người đọc có thể tìm nhanh component và hành vi liên quan không?

Tổ chức bộ kiểm thử tốt giúp nhóm tìm đúng bằng chứng cho mỗi thay đổi. Cấu trúc theo thành phần giúp điều hướng mã; nhóm theo hành vi giữ yêu cầu ở trung tâm; phân loại theo ranh giới làm rõ nơi cần kiểm tra tích hợp. Kết hợp các góc nhìn này với tên test có ý nghĩa, fixture gọn và nhóm chạy rõ ràng sẽ giúp test suite tiếp tục hỗ trợ vòng phản hồi Red–Green–Refactor khi dự án mở rộng.
