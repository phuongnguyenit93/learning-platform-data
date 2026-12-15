# Tách các tình huống độc lập để lỗi dễ chẩn đoán

Một test nên giúp người đọc nhanh chóng hiểu hành vi nào đang được kiểm tra và điều gì đã sai khi test thất bại. Nếu một phương thức test lần lượt tạo tài khoản, đăng nhập, thêm sản phẩm, đặt hàng và thanh toán, một lỗi ở bước cuối có thể khiến cả test đỏ. Người đọc phải lần theo nhiều hành động để tìm nguyên nhân, còn báo cáo chỉ cho biết một kịch bản lớn không đạt.

Hãy tách các tình huống có thể thất bại độc lập thành những test riêng. Mỗi test chuẩn bị điều kiện của chính nó, thực hiện hành động liên quan và xác nhận kết quả mong đợi. Khi một test thất bại, tên test và phần assertion sẽ khoanh vùng hành vi cần xem xét. Nếu nhiều bộ dữ liệu chỉ khác giá trị nhưng cùng kiểm tra một quy tắc, có thể dùng test tham số hóa để giữ cấu trúc gọn mà vẫn phân biệt được từng trường hợp trong báo cáo.

Bài học thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, chương **Cấu trúc kiểm thử**. Mô-đun thực hành TDD theo chu trình Red–Green–Refactor, dùng JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để nhận phản hồi nhanh và thay đổi mã an toàn.

## 1. Vì sao cần tách các tình huống độc lập?

Một test lớn có thể chạy qua nhiều bước nghiệp vụ, nhưng khi nó thất bại, thông tin chẩn đoán thường không đủ cụ thể. Chẳng hạn, test `customerCanCompletePurchase()` có thể thực hiện đăng ký, xác thực, thêm hàng vào giỏ, áp dụng mã giảm giá, tạo đơn và thanh toán. Nếu test thất bại, có thể nguyên nhân nằm ở bất kỳ bước nào hoặc ở sự tương tác giữa chúng.

Khi tách thành các test nhỏ hơn, báo cáo có thể chỉ rõ:

- `rejectsRegistration_whenEmailIsMalformed()` – quy tắc xác thực email không đạt.
- `rejectsOrder_whenInventoryIsInsufficient()` – hành vi từ chối đơn khi tồn kho không đủ không đúng.
- `appliesDiscount_whenCouponIsValid()` – cách áp dụng mã giảm giá có vấn đề.
- `marksOrderAsPaid_whenPaymentIsApproved()` – cập nhật trạng thái sau thanh toán thành công bị sai.

Tách test theo hành vi độc lập mang lại các lợi ích sau:

- **Khoanh vùng lỗi:** tên test chỉ ra quy tắc hoặc điều kiện thất bại.
- **Giảm công sức điều tra:** người phát triển không cần đọc toàn bộ một kịch bản dài để tìm hành động gây lỗi.
- **Giảm phụ thuộc giữa test:** một test không cần chạy trước test khác để tạo dữ liệu hoặc trạng thái.
- **Dễ chạy lại:** có thể chạy riêng test thất bại trong lúc điều tra và sửa lỗi.
- **Hỗ trợ TDD:** mỗi vòng Red–Green–Refactor tập trung vào một hành vi nhỏ có thể kiểm chứng.
- **Dễ bảo trì:** thay đổi một quy tắc ít làm ảnh hưởng đến những test đang kiểm tra quy tắc khác.

Tách test không có nghĩa mỗi assertion phải nằm trong một phương thức riêng. Một test có thể kiểm tra nhiều khía cạnh của cùng một kết quả nghiệp vụ. Điều cần tách là những tình huống có mục tiêu, điều kiện hoặc kết quả độc lập.

## 2. Nhận diện các tình huống nên tách

Hãy xem xét tách test khi một phương thức đang kiểm tra các hành vi khác nhau hoặc có nhiều lý do độc lập để thất bại. Những dấu hiệu thường gặp gồm:

### Các hành động kiểm tra quy tắc khác nhau

Nếu test vừa kiểm tra đăng ký tài khoản vừa kiểm tra gửi email xác nhận, hai hành vi có thể được kiểm tra riêng. Đăng ký có thể thành công nhưng gửi email thất bại; hoặc đăng ký bị từ chối trước khi có email. Tách chúng giúp xác định chính xác hợp đồng nào đang gặp vấn đề.

### Các nhánh kết quả khác nhau

Nếu cùng một thao tác có thể thành công, bị từ chối hoặc gặp lỗi phụ thuộc, mỗi kết quả có thể là một tình huống riêng. Ví dụ, thanh toán được duyệt và thanh toán bị từ chối tạo ra trạng thái đơn hàng khác nhau, do đó nên có test riêng.

### Điều kiện đầu vào độc lập

Giỏ hàng rỗng, số lượng không hợp lệ và tồn kho không đủ là ba điều kiện có thể làm yêu cầu đặt hàng bị từ chối. Mỗi điều kiện có thể cần thông báo hoặc mã lỗi riêng, vì vậy nên có test riêng.

### Trạng thái ban đầu khác nhau

Một lệnh hủy có thể hợp lệ khi đơn ở trạng thái chờ xử lý nhưng không hợp lệ khi đơn đã giao. Hai trạng thái ban đầu dẫn đến hai kết quả khác nhau; nên thể hiện rõ trong các test riêng.

### Phụ thuộc trả về các kết quả khác nhau

Nếu dịch vụ thanh toán có thể trả về thành công, từ chối hoặc timeout, mỗi phản hồi có thể yêu cầu hành vi khác nhau. Dùng stub hoặc fake để thiết lập từng phản hồi, rồi kiểm tra kết quả tương ứng trong test riêng.

### Một test cần quá nhiều bước chuẩn bị không liên quan

Nếu muốn kiểm tra một quy tắc đơn giản nhưng phải tạo người dùng, kho hàng, lịch giao hàng, cổng thanh toán và gửi thông báo, hãy xem liệu test đang kiểm tra quá nhiều trách nhiệm cùng lúc hay SUT có phụ thuộc cần được cô lập.

Không tách máy móc theo số dòng mã hoặc số phương thức được gọi. Hai assertion có thể cùng xác nhận một kết quả duy nhất; ngược lại, một assertion cũng có thể che giấu một test đang kiểm tra nhiều hành vi qua một trạng thái tổng hợp. Hãy căn cứ vào mục tiêu và lý do thất bại.

## 3. Ví dụ: một test lớn gây khó chẩn đoán

Giả sử một test đặt hàng thực hiện nhiều hành vi trong cùng một phương thức:

```java
@Test
void customerCanCompletePurchase() {
    Customer customer = customerService.register("lan@example.com");
    assertTrue(authenticationService.login(customer, "secret"));

    Cart cart = new Cart();
    cart.add("BOOK-01", 2);
    Order order = orderService.placeOrder(customer, cart);
    assertEquals(OrderStatus.PENDING_PAYMENT, order.status());

    PaymentResult payment = paymentService.pay(order);
    assertTrue(payment.approved());
    assertEquals(OrderStatus.PAID, order.status());
}
```

Test này có thể xác nhận một hành trình người dùng ở mức chấp nhận, nhưng nó trộn nhiều hợp đồng: đăng ký, đăng nhập, tạo giỏ hàng, đặt đơn và thanh toán. Nếu assertion cuối thất bại, người đọc phải xác định xem trạng thái đơn không cập nhật, thanh toán không được duyệt hay một bước trước đó đã tạo trạng thái sai.

Với unit test, hãy chia các hành vi thành những test tập trung:

```java
@Test
void registersCustomer_whenEmailIsValid() {
    Customer customer = customerService.register("lan@example.com");

    assertEquals("lan@example.com", customer.email());
    assertEquals(CustomerStatus.ACTIVE, customer.status());
}

@Test
void rejectsLogin_whenPasswordIsIncorrect() {
    Customer customer = customerWithPassword("secret");

    boolean loggedIn = authenticationService.login(customer, "wrong");

    assertFalse(loggedIn);
}

@Test
void createsPendingOrder_whenCartContainsAvailableItems() {
    Order order = orderService.placeOrder(customer(), cartWithItem("BOOK-01", 2));

    assertEquals(OrderStatus.PENDING_PAYMENT, order.status());
}

@Test
void marksOrderAsPaid_whenPaymentIsApproved() {
    Order order = pendingOrder();

    paymentService.applyResult(order, PaymentResult.approved());

    assertEquals(OrderStatus.PAID, order.status());
}
```

Các đoạn mã trên minh họa cách chia mục tiêu. Tên lớp, factory dữ liệu và API phụ thuộc vào thiết kế của ứng dụng. Nếu cần xác nhận toàn bộ hành trình người dùng, vẫn có thể giữ một acceptance test hoặc integration test ở cấp phù hợp; các test nhỏ không thay thế mọi kiểm thử đầu cuối. Chúng bổ sung khả năng chẩn đoán chi tiết ở tầng đơn vị.

## 4. Mỗi test nên có điều kiện riêng và không phụ thuộc thứ tự chạy

Một test độc lập tự chuẩn bị trạng thái cần thiết và không dựa vào kết quả do test khác tạo ra. Ví dụ, test thanh toán không nên yêu cầu test tạo đơn chạy trước để có một đơn hàng trong cơ sở dữ liệu dùng chung.

Các nguyên tắc quan trọng:

- **Tạo fixture riêng:** mỗi test tạo hoặc nhận một trạng thái ban đầu phù hợp với mục tiêu của nó.
- **Không chia sẻ trạng thái có thể thay đổi:** tránh dùng chung đối tượng mutable, biến static hoặc dữ liệu toàn cục giữa các test.
- **Không dựa vào thứ tự:** test phải đạt dù chạy riêng lẻ, chạy cùng lớp hoặc chạy trong toàn bộ suite.
- **Dọn dẹp tài nguyên:** đóng file, kết nối, server thử nghiệm hoặc khôi phục dữ liệu nếu test sử dụng tài nguyên có vòng đời dài.
- **Kiểm soát thời gian và ngẫu nhiên:** dùng đồng hồ cố định, seed xác định hoặc phụ thuộc thay thế khi các yếu tố này ảnh hưởng kết quả.
- **Cô lập phụ thuộc ngoài:** dùng test double cho những dịch vụ không thuộc phạm vi của test đơn vị.

Với JUnit 5, `@BeforeEach` chạy trước mỗi phương thức test và có thể tạo fixture mới. Ví dụ:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderServiceTest {
    private OrderService orderService;
    private InventoryGateway inventory;

    @BeforeEach
    void setUp() {
        inventory = new InMemoryInventoryGateway();
        orderService = new OrderService(inventory);
    }

    @Test
    void rejectsOrder_whenInventoryIsInsufficient() {
        inventory.setAvailable("BOOK-01", 1);

        OrderResult result = orderService.placeOrder(cartWithItem("BOOK-01", 2));

        assertEquals("INSUFFICIENT_STOCK", result.errorCode());
    }

    @Test
    void acceptsOrder_whenInventoryIsSufficient() {
        inventory.setAvailable("BOOK-01", 3);

        OrderResult result = orderService.placeOrder(cartWithItem("BOOK-01", 2));

        assertTrue(result.accepted());
    }
}
```

Trong ví dụ, `setUp()` tạo đối tượng mới trước từng test. Mỗi test thiết lập mức tồn kho của riêng mình, vì vậy test từ chối không làm thay đổi điều kiện của test chấp nhận. `InMemoryInventoryGateway` là fake có thể chạy trong bộ nhớ; nếu chỉ cần trả về một giá trị cố định, một stub đơn giản cũng có thể đủ.

`@BeforeEach` nên chứa phần chuẩn bị chung thật sự cần thiết. Đừng đưa quá nhiều hành động nghiệp vụ vào đó, vì người đọc cần thấy rõ điều kiện quan trọng của từng test. Các dữ liệu khác nhau giữa các tình huống nên được đặt ngay trong thân test hoặc truyền qua helper có tên rõ.

## 5. Chia test theo quy tắc, không theo từng assertion

Một test có thể có nhiều assertion nếu chúng cùng xác nhận một kết quả. Ví dụ, khi đơn bị từ chối do tồn kho không đủ, có thể cần xác nhận cả mã lỗi và việc không tạo yêu cầu thanh toán:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class OrderServiceTest {
    @Test
    void rejectsOrderWithoutRequestingPayment_whenInventoryIsInsufficient() {
        InventoryGateway inventory = sku -> 1;
        PaymentGateway payment = new RecordingPaymentGateway();
        OrderService service = new OrderService(inventory, payment);

        OrderResult result = service.placeOrder(cartWithItem("BOOK-01", 2));

        assertEquals("INSUFFICIENT_STOCK", result.errorCode());
        assertFalse(payment.wasRequested());
    }
}
```

Hai assertion cùng kiểm tra hợp đồng từ chối đơn khi tồn kho không đủ: kết quả bị từ chối và không phát sinh yêu cầu thanh toán. Chúng có liên quan trực tiếp đến cùng một hành vi.

Ngược lại, không nên thêm vào test này assertion về định dạng email của khách hàng, cách tính điểm thành viên hoặc nội dung email xác nhận. Những quy tắc đó có thể thất bại độc lập và nên có test riêng.

Không có quy tắc cứng về số assertion tối đa. Hãy tự hỏi: nếu một assertion thất bại còn assertion khác vẫn có thể đúng, chúng có đang mô tả các hợp đồng khác nhau không? Nếu có, cân nhắc tách. Nếu các assertion là những mặt cần thiết để xác nhận cùng một kết quả, có thể giữ chúng trong một test.

## 6. Khi nhiều tình huống chỉ khác dữ liệu: dùng test tham số hóa

Tách các tình huống độc lập không đồng nghĩa phải sao chép nhiều phương thức gần như giống nhau. Nếu cùng một quy tắc được kiểm tra với nhiều đầu vào, JUnit 5 cung cấp `@ParameterizedTest` cùng các nguồn dữ liệu như `@ValueSource`, `@CsvSource` hoặc `@MethodSource`.

Ví dụ, số lượng phải lớn hơn không. Các giá trị 0, -1 và -5 đều kiểm tra cùng một quy tắc từ chối:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

class CartItemTest {
    @ParameterizedTest(name = "từ chối số lượng {0}")
    @ValueSource(ints = {0, -1, -5})
    void rejectsNonPositiveQuantity(int quantity) {
        assertThrows(IllegalArgumentException.class,
                () -> new CartItem("BOOK-01", quantity));
    }
}
```

Báo cáo JUnit sẽ hiển thị từng lần chạy với giá trị tương ứng. Nếu chỉ một giá trị thất bại, người phát triển biết chính xác đầu vào gây vấn đề. Phương thức test vẫn tập trung vào một quy tắc.

Với các giá trị đầu vào và kết quả khác nhau, `@CsvSource` có thể mô tả từng cặp:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @ParameterizedTest(name = "khối lượng={0}g, phí mong đợi={1} đồng")
    @CsvSource({
        "1, 20000",
        "1000, 20000",
        "1001, 35000",
        "5000, 35000",
        "5001, 50000"
    })
    void calculatesStandardFeeForWeightBoundary(int weightGrams, int expectedFee) {
        assertEquals(expectedFee,
                calculator.calculate(weightGrams, DeliverySpeed.STANDARD));
    }
}
```

Các bộ dữ liệu cùng kiểm tra quy tắc tính phí theo khối lượng. Tên hiển thị cho biết dữ liệu nào thất bại, giúp báo cáo vẫn có khả năng chẩn đoán tốt.

Hãy tách thành test riêng khi điều kiện dẫn đến một hành vi khác, chẳng hạn đầu vào không hợp lệ phải ném ngoại lệ trong khi giá trị hợp lệ trả phí. Đừng gộp các nhánh có kết quả khác nhau chỉ vì chúng cùng nhận một kiểu dữ liệu.

## 7. Dùng test double để cô lập từng tình huống

Khi SUT phụ thuộc vào dịch vụ ngoài, test double giúp tạo điều kiện cụ thể mà không phải gọi hệ thống thật. Một số dạng thường dùng:

- **Stub:** trả về phản hồi được định trước. Ví dụ, tồn kho luôn trả về 1 để kiểm tra đơn yêu cầu 2 sản phẩm bị từ chối.
- **Fake:** có cài đặt đơn giản nhưng hoạt động được, ví dụ repository trong bộ nhớ để lưu và truy vấn đơn.
- **Mock:** ghi nhận hoặc xác minh tương tác có ý nghĩa ở ranh giới, ví dụ cổng thanh toán không được gọi khi giỏ hàng không hợp lệ.
- **Spy:** bao bọc hoặc ghi lại một phần lời gọi để quan sát hành vi; dùng khi cần kiểm tra tương tác mà không thay thế toàn bộ đối tượng.

Mỗi test nên thiết lập phản hồi cần thiết cho tình huống của nó. Ví dụ:

| Tình huống | Phản hồi của test double | Kết quả cần kiểm tra |
|---|---|---|
| Tồn kho đủ | Trả về số lượng lớn hơn hoặc bằng yêu cầu | Đơn được chấp nhận |
| Tồn kho không đủ | Trả về số lượng nhỏ hơn yêu cầu | Đơn bị từ chối |
| Cổng thanh toán duyệt | Trả kết quả approved | Đơn chuyển sang `PAID` |
| Cổng thanh toán từ chối | Trả kết quả declined | Đơn không chuyển sang `PAID` |
| Cổng thanh toán timeout | Ném lỗi timeout hoặc trả kết quả timeout theo hợp đồng | Hệ thống xử lý theo chính sách timeout đã xác nhận |

Không nên dùng cùng một mock có trạng thái thay đổi giữa nhiều test. Mỗi test nên có test double riêng hoặc được khởi tạo lại để kết quả không phụ thuộc thứ tự chạy. Cũng không nên xác minh mọi lời gọi nội bộ; chỉ kiểm tra tương tác thuộc hợp đồng của SUT.

## 8. Chọn ranh giới giữa unit test và integration test

Unit test tập trung vào một đơn vị hành vi và thường thay thế phụ thuộc ngoài bằng test double. Integration test xác nhận nhiều thành phần phối hợp thật với nhau, ví dụ repository kết nối cơ sở dữ liệu hoặc dịch vụ đặt hàng gọi một adapter được cấu hình trong môi trường thử nghiệm.

Một bộ test tốt thường có cả hai tầng:

- Các unit test nhỏ kiểm tra quy tắc nghiệp vụ, nhánh lỗi và trường hợp biên. Chúng chạy nhanh và chỉ rõ hành vi nào thất bại.
- Các integration test kiểm tra hợp đồng giữa thành phần thật, phát hiện lỗi ánh xạ dữ liệu, cấu hình hoặc giao tiếp mà unit test với stub không thể phát hiện.
- Một số acceptance test kiểm tra luồng quan trọng từ góc nhìn người dùng, thường ít hơn và có chi phí chạy cao hơn.

Không nên cố biến mọi luồng người dùng thành một unit test lớn. Cũng không nên thay toàn bộ kiểm thử tích hợp bằng mock, vì mock chỉ xác nhận cách SUT tương tác với đối tượng giả theo cấu hình của test, không chứng minh hai thành phần thật tương thích.

## 9. Tổ chức lớp test và helper

Tên lớp test nên phản ánh thành phần hoặc nhóm hành vi mà nó kiểm tra, ví dụ `OrderServiceTest`, `CartItemTest` hoặc `PaymentResultHandlerTest`. Khi một lớp có quá nhiều test thuộc các trách nhiệm khác nhau, có thể tách thành các lớp nhỏ hơn theo nhóm hành vi:

- `OrderCreationTest` kiểm tra điều kiện và kết quả tạo đơn.
- `OrderCancellationTest` kiểm tra quy tắc hủy đơn theo trạng thái.
- `OrderPaymentTest` kiểm tra việc cập nhật đơn theo kết quả thanh toán.

Helper test có ích khi nó giảm lặp mà vẫn làm rõ điều kiện. Ví dụ `cartWithItem("BOOK-01", 2)` nói rõ dữ liệu đang tạo. Một helper như `prepareEverything()` không nói rõ trạng thái và có thể che giấu các điều kiện quan trọng.

Hãy đặt helper trong phạm vi phù hợp và tránh tạo một framework test phức tạp cho vài test đơn giản. Nếu helper có nhiều tham số boolean hoặc nhiều nhánh tùy chọn, cân nhắc dùng builder hoặc các factory có tên mô tả tình huống:

```java
Order pendingOrder = anOrder()
        .withStatus(OrderStatus.PENDING_PAYMENT)
        .withTotal(100_000)
        .build();
```

Builder này là ví dụ minh họa. Chỉ nên dùng khi đối tượng có nhiều thuộc tính và việc tạo fixture lặp lại thực sự khó đọc. Với một đối tượng đơn giản, constructor hoặc factory ngắn thường dễ hiểu hơn.

## 10. Dùng báo cáo test để xác định nơi cần điều tra

Khi test được tách hợp lý, báo cáo thất bại sẽ cho biết hành vi nào chưa đạt. Khi điều tra, hãy đọc theo thứ tự:

1. **Tên test và dữ liệu:** xác định tình huống nào thất bại và đầu vào cụ thể là gì.
2. **Assertion thất bại:** xem giá trị mong đợi và giá trị thực tế khác nhau ở đâu.
3. **Stack trace:** tìm dòng trong test hoặc mã sản phẩm liên quan trực tiếp.
4. **Điều kiện chuẩn bị:** kiểm tra fixture và phản hồi test double có đúng tình huống không.
5. **Test liên quan:** chạy lại test riêng, sau đó chạy nhóm test hoặc suite cần thiết để kiểm tra hồi quy.

Nếu test thất bại vì môi trường, dữ liệu dùng chung hoặc timeout ngẫu nhiên, đó có thể là test không ổn định (flaky test). Không nên chỉ chạy lại nhiều lần cho đến khi xanh. Hãy tìm và loại bỏ nguồn không xác định như đồng hồ thật, thứ tự test, dịch vụ ngoài không ổn định hoặc trạng thái còn sót lại.

Với Maven, có thể chạy một lớp test cụ thể bằng `mvn -Dtest=OrderServiceTest test`. Với Gradle, có thể dùng `./gradlew test --tests "com.example.OrderServiceTest"`. Các lệnh này hữu ích khi điều tra một test riêng, nhưng trước khi kết luận thay đổi an toàn, vẫn cần chạy các test liên quan hoặc bộ kiểm tra phù hợp với phạm vi sửa đổi.

## 11. Những lỗi thường gặp khi tổ chức tình huống test

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Một test bao phủ toàn bộ hành trình | Khó xác định bước gây lỗi | Tách theo hành vi và giữ acceptance test ở tầng phù hợp |
| Test dùng dữ liệu do test khác tạo | Phụ thuộc thứ tự, chạy riêng có thể thất bại | Tạo fixture riêng trong từng test |
| Dùng chung mock hoặc đối tượng mutable | Trạng thái cũ ảnh hưởng test tiếp theo | Khởi tạo lại bằng `@BeforeEach` hoặc trong test |
| Tách mỗi assertion thành một test | Fixture lặp lại và ý nghĩa bị chia vụn | Giữ assertion cùng một kết quả trong một test |
| Gộp nhiều nhánh khác kết quả vào một test | Tên và báo cáo không rõ nhánh nào thất bại | Tách test theo kết quả hoặc dùng dữ liệu tham số hóa phù hợp |
| Dùng mock thay cho mọi integration test | Không kiểm tra được hợp đồng giữa thành phần thật | Bổ sung integration test cho ranh giới quan trọng |
| Helper che giấu điều kiện | Người đọc khó biết test đang kiểm tra gì | Dùng tên helper mô tả dữ liệu và trạng thái |
| Bỏ qua test flaky | Kết quả CI không đáng tin cậy | Cô lập thời gian, ngẫu nhiên, mạng và trạng thái dùng chung |

## 12. Checklist để test dễ chẩn đoán

- [ ] Mỗi test có một mục tiêu hành vi chính và tên mô tả rõ điều kiện, kết quả.
- [ ] Những nhánh hoặc tình huống có thể thất bại độc lập được tách riêng.
- [ ] Các assertion trong một test cùng xác nhận một kết quả hoặc hợp đồng liên quan.
- [ ] Nhiều bộ dữ liệu cùng quy tắc được nhóm bằng test tham số hóa khi phù hợp.
- [ ] Mỗi test tự chuẩn bị trạng thái và không phụ thuộc thứ tự chạy.
- [ ] Fixture và test double được tạo mới hoặc reset có kiểm soát.
- [ ] Phụ thuộc ngoài được cô lập trong unit test và kiểm tra thật ở tầng tích hợp phù hợp.
- [ ] Helper làm rõ dữ liệu và không che giấu điều kiện quan trọng.
- [ ] Báo cáo thất bại chỉ ra được test, dữ liệu và assertion cần điều tra.
- [ ] Test mới và test liên quan đều được chạy sau thay đổi.

Tách các tình huống độc lập giúp một lỗi dẫn đến một tín hiệu rõ ràng. Khi mỗi test có điều kiện, hành động và kết quả riêng, JUnit có thể báo chính xác trường hợp thất bại; test double kiểm soát được phản hồi phụ thuộc; và nhóm có thể sửa từng hành vi qua các vòng Red–Green–Refactor mà vẫn duy trì bộ test dễ đọc, độc lập và đáng tin cậy.
