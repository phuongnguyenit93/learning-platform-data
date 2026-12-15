# Phân biệt dummy, stub, fake, spy và mock

Khi viết kiểm thử đơn vị, một lớp thường cộng tác với nhiều thành phần khác: cơ sở dữ liệu, cổng thanh toán, dịch vụ gửi thư, đồng hồ hệ thống hoặc một API bên ngoài. Nếu test luôn gọi các phụ thuộc thật, kết quả có thể chậm, khó lặp lại và khó xác định nguyên nhân khi thất bại. Test double là một đối tượng thay thế được đưa vào test để kiểm soát hoặc quan sát một phụ thuộc.

Năm loại test double thường được nhắc đến là **dummy, stub, fake, spy và mock**. Chúng khác nhau ở mục đích sử dụng:

- Dummy chỉ lấp chỗ trống của một tham số mà test không cần dùng.
- Stub cung cấp phản hồi đã định trước.
- Fake có một cài đặt đơn giản nhưng hoạt động được.
- Spy ghi nhận những tương tác đã xảy ra trên một đối tượng.
- Mock cho phép thiết lập kỳ vọng và xác minh các tương tác cụ thể.

Các loại này mô tả vai trò của đối tượng trong một test. Một thư viện có thể tạo mock rồi dùng nó như stub bằng cách thiết lập giá trị trả về; một đối tượng spy cũng có thể được cấu hình để trả về giá trị định trước. Điều quan trọng là hiểu test đang cần kiểm soát dữ liệu, lưu trạng thái hay xác minh tương tác nào.

## 1. Vì sao cần test double?

Giả sử CheckoutService xử lý một đơn hàng và gọi PaymentGateway để thu tiền. Nếu test gọi cổng thanh toán thật, mỗi lần chạy có thể:

- Cần kết nối mạng và thông tin xác thực.
- Tạo giao dịch hoặc chi phí thật.
- Thất bại do dịch vụ ngoài bảo trì hoặc giới hạn tốc độ.
- Trả kết quả khác nhau theo thời gian.
- Khó tạo các tình huống hiếm như thanh toán bị từ chối hoặc hết thời gian chờ.

Thay cổng thanh toán bằng test double giúp test điều khiển được phản hồi và tập trung vào hành vi của CheckoutService. Tương tự, một fake repository trong bộ nhớ có thể giúp kiểm tra logic mà không cần khởi chạy cơ sở dữ liệu.

Test double đặc biệt hữu ích khi phụ thuộc:

- Chậm, không ổn định hoặc nằm ngoài quyền kiểm soát của nhóm.
- Có tác động phụ như gửi tiền, gửi thư, ghi dữ liệu hoặc phát sự kiện.
- Khó tạo một trạng thái cụ thể bằng hệ thống thật.
- Không phải đối tượng đang được kiểm tra trong test hiện tại.

Không phải mọi phụ thuộc đều cần thay thế. Nếu mục tiêu của test là xác minh repository hoạt động với PostgreSQL, hãy giữ cơ sở dữ liệu thật trong môi trường kiểm thử. Test double cần được chọn theo ranh giới mà test muốn bảo vệ.

## 2. Nhìn nhanh năm loại test double

| Loại | Mục đích chính | Câu hỏi test muốn trả lời |
|---|---|---|
| Dummy | Cung cấp một đối tượng để đáp ứng chữ ký | Phương thức có hoạt động khi tham số này không được sử dụng không? |
| Stub | Trả dữ liệu đã định trước | Thành phần xử lý thế nào khi phụ thuộc trả về kết quả X? |
| Fake | Cung cấp cài đặt đơn giản có thể chạy | Quy tắc có hoạt động khi lưu và đọc trạng thái qua cài đặt thay thế không? |
| Spy | Ghi nhận tương tác trên đối tượng | Đối tượng thật đã được gọi như thế nào? |
| Mock | Đặt kỳ vọng và xác minh tương tác | Hệ thống có gọi đúng phụ thuộc với đúng dữ liệu và số lần không? |

Ví dụ ngắn:

- Dummy: truyền một RequestContext không được dùng trong nhánh đang kiểm tra.
- Stub: cổng thanh toán luôn trả về kết quả APPROVED.
- Fake: repository lưu sản phẩm trong một Map.
- Spy: một danh sách thật được bọc để theo dõi sự kiện được thêm vào.
- Mock: xác minh cổng thanh toán nhận đúng một yêu cầu thu tiền.

## 3. Dummy: đối tượng chỉ để lấp chỗ trống

Dummy là đối tượng được truyền vào để đáp ứng tham số của phương thức hoặc constructor, nhưng test không cần đọc hay sử dụng nó. Dummy thường chỉ có mặt vì chữ ký API yêu cầu một giá trị.

Ví dụ, một bộ xác thực nhận cả đơn hàng và ngữ cảnh yêu cầu. Test đang kiểm tra trường hợp đơn hàng thiếu mã khách hàng; theo hợp đồng, bộ xác thực từ chối ngay và không cần đọc ngữ cảnh:

~~~java
record RequestContext(String correlationId) {}

@Test
void rejectsOrderWithoutCustomerId() {
    Order invalidOrder = new Order(null, 25_000L);
    RequestContext unusedContext = new RequestContext("test-context");

    assertThrows(
        InvalidOrderException.class,
        () -> validator.validate(invalidOrder, unusedContext)
    );
}
~~~

Ở đây RequestContext là dummy vì test không quan tâm đến nội dung của nó và nhánh xác thực này không sử dụng nó.

Không nên dùng dummy để che giấu một phụ thuộc thực sự ảnh hưởng đến hành vi. Nếu validator cần đọc quyền người dùng, múi giờ hoặc tenant từ context, test phải cung cấp giá trị phù hợp. Truyền null chỉ để làm test chạy có thể khiến test không đại diện cho cách hệ thống được sử dụng.

Một dấu hiệu cần xem xét là constructor có quá nhiều tham số mà phần lớn test phải truyền các dummy không liên quan. Có thể lớp đang có quá nhiều trách nhiệm hoặc API cần được thiết kế lại.

## 4. Stub: trả về phản hồi đã định trước

Stub cung cấp dữ liệu cố định để test điều khiển một tình huống. Test thường không quan tâm stub được gọi bao nhiêu lần; điều quan trọng là phản hồi mà phụ thuộc cung cấp.

Giả sử PaymentGateway là một interface có phương thức charge:

~~~java
interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
~~~

Một stub đơn giản có thể dùng lambda nếu interface chỉ có một phương thức trừu tượng:

~~~java
PaymentGateway approvedGateway = request ->
    PaymentResult.approved("payment-42");
~~~

Test có thể dùng stub này để kiểm tra CheckoutService xử lý thành công:

~~~java
@Test
void confirmsOrderWhenPaymentIsApproved() {
    PaymentGateway gateway = request ->
        PaymentResult.approved("payment-42");
    CheckoutService service = new CheckoutService(gateway);

    CheckoutResult result = service.checkout(validCart());

    assertEquals(OrderStatus.CONFIRMED, result.status());
    assertEquals("payment-42", result.paymentId());
}
~~~

Nếu muốn kiểm tra nhánh bị từ chối, thay phản hồi của stub:

~~~java
PaymentGateway declinedGateway = request ->
    PaymentResult.declined("INSUFFICIENT_FUNDS");
~~~

Như vậy, test có thể tạo kết quả xác định mà không cần gọi dịch vụ thanh toán thật.

### Stub bằng Mockito

Mockito cũng có thể tạo một mock rồi thiết lập phản hồi để dùng như stub:

~~~java
when(gateway.charge(any(PaymentRequest.class)))
    .thenReturn(PaymentResult.approved("payment-42"));
~~~

Ở đoạn này, phần quan trọng là phản hồi được định trước. Nếu test chỉ xác minh trạng thái đơn hàng sau khi nhận phản hồi, không cần thêm verify cho mọi lời gọi. Chỉ xác minh tương tác khi việc gọi đó là một phần của hành vi cần bảo vệ.

## 5. Fake: cài đặt đơn giản nhưng có thể hoạt động

Fake là một cài đặt thay thế có hành vi thật ở mức đơn giản, thường dùng trong phạm vi test. Fake có thể giữ trạng thái, xử lý truy vấn hoặc thực hiện một quy tắc cơ bản mà không cần hạ tầng thật.

Ví dụ, ứng dụng có interface repository:

~~~java
interface InventoryRepository {
    Optional<Product> findBySku(String sku);
    void save(Product product);
}
~~~

Một fake repository có thể lưu sản phẩm trong Map:

~~~java
final class InMemoryInventoryRepository implements InventoryRepository {
    private final Map<String, Product> products = new HashMap<>();

    InMemoryInventoryRepository(Product... initialProducts) {
        for (Product product : initialProducts) {
            products.put(product.sku(), product);
        }
    }

    @Override
    public Optional<Product> findBySku(String sku) {
        return Optional.ofNullable(products.get(sku));
    }

    @Override
    public void save(Product product) {
        products.put(product.sku(), product);
    }
}
~~~

Test dùng fake để xác minh quy tắc giữ chỗ:

~~~java
@Test
void reducesAvailableStockAfterReservation() {
    InMemoryInventoryRepository inventory =
        new InMemoryInventoryRepository(new Product("P-1", 5));
    StockReservationService service =
        new StockReservationService(inventory);

    service.reserve("P-1", 2);

    Product saved = inventory.findBySku("P-1").orElseThrow();
    assertEquals(3, saved.availableQuantity());
}
~~~

Fake hỗ trợ kiểm tra cả quá trình đọc và ghi trạng thái. Nó hữu ích hơn stub trong trường hợp này vì test cần quan sát dữ liệu sau khi thay đổi.

Tuy vậy, fake không tự động tương đương với hệ thống thật. InMemoryInventoryRepository có thể không mô phỏng giao dịch, khóa đồng thời, ràng buộc duy nhất, kiểu dữ liệu hoặc hành vi truy vấn của PostgreSQL. Vì thế:

- Dùng fake cho test nhanh về logic phụ thuộc vào hợp đồng repository.
- Dùng kiểm thử tích hợp với cơ sở dữ liệu thật khi cần xác minh SQL, mapping, transaction hoặc ràng buộc.
- Giữ fake đơn giản và chỉ triển khai phần hợp đồng mà test cần.
- Không xây dựng một cơ sở dữ liệu giả phức tạp đến mức phải bảo trì như sản phẩm thứ hai.

## 6. Spy: theo dõi tương tác trên đối tượng

Spy bọc hoặc theo dõi một đối tượng để ghi nhận cách nó được sử dụng. Spy thường cho phép hành vi thật tiếp tục chạy, đồng thời cung cấp thông tin về các lời gọi đã xảy ra.

Ví dụ, hệ thống ghi một sự kiện sau khi đơn được xác nhận. Trong test, có thể dùng một danh sách thật làm nơi nhận sự kiện và bọc nó bằng Mockito spy:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

@Test
void publishesOrderConfirmedEvent() {
    List<String> events = spy(new ArrayList<>());
    OrderEventPublisher publisher = new OrderEventPublisher(events::add);

    publisher.orderConfirmed("order-42");

    assertEquals(List.of("order-confirmed:order-42"), events);
    verify(events).add("order-confirmed:order-42");
}
~~~

Danh sách thật vẫn lưu phần tử; spy giúp xác minh lời gọi add đã xảy ra. Trong ví dụ này, assertion trạng thái và verify tương tác cùng kiểm tra một hành vi phát sự kiện.

Spy hữu ích khi:

- Cần giữ phần lớn hành vi thật của một đối tượng.
- Cần xác minh một số tương tác cụ thể.
- Cần quan sát một thành phần khó thay thế hoàn toàn bằng fake.

### Cẩn thận khi stub spy

Với Mockito, cách viết when(spy.method()).thenReturn(value) có thể gọi phương thức thật ngay trong lúc thiết lập stub. Nếu phương thức có tác động phụ hoặc ném ngoại lệ, việc chuẩn bị test có thể gây ra vấn đề. Khi cần stub spy, dạng doReturn(...).when(spy).method() thường tránh gọi phương thức thật trong bước thiết lập:

~~~java
doReturn(cachedValue).when(spy).load();
~~~

Chỉ dùng cách này khi thật sự cần spy. Nếu phải vô hiệu hóa nhiều phương thức của đối tượng thật để test chạy, hãy cân nhắc thay phụ thuộc bằng interface nhỏ và dùng stub hoặc fake.

## 7. Mock: đặt kỳ vọng và xác minh tương tác

Mock là đối tượng thay thế cho phép test thiết lập hành vi và xác minh cách hệ thống tương tác với nó. Mock thường được dùng để kiểm tra hành vi bên ngoài như gửi yêu cầu thanh toán, phát sự kiện hoặc gọi cổng thông báo.

Ví dụ, khi đơn hợp lệ được gửi đi, dịch vụ phải yêu cầu cổng thanh toán thu đúng số tiền:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.mockito.Mockito.times;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    private PaymentGateway gateway;

    @InjectMocks
    private CheckoutService service;

    @Test
    void sendsPaymentRequestForCartTotal() {
        when(gateway.charge(any(PaymentRequest.class)))
            .thenReturn(PaymentResult.approved("payment-42"));

        service.checkout(cartWithTotal(25_000L));

        ArgumentCaptor<PaymentRequest> captor =
            ArgumentCaptor.forClass(PaymentRequest.class);
        verify(gateway, times(1)).charge(captor.capture());

        assertEquals(25_000L, captor.getValue().amountInCents());
    }
}
~~~

MockitoExtension khởi tạo và quản lý các annotation của Mockito trong JUnit 5. @Mock tạo mock cho PaymentGateway, @InjectMocks tạo CheckoutService và đưa mock vào constructor hoặc các điểm tiêm phụ thuộc phù hợp.

Test thiết lập phản hồi để kiểm soát kết quả thanh toán, sau đó xác minh cổng nhận đúng một yêu cầu. ArgumentCaptor lấy request thực tế để kiểm tra số tiền. Đây là ví dụ kiểm tra tương tác có ý nghĩa: số tiền gửi sang cổng thanh toán là một phần của hợp đồng.

Không nên verify mọi lời gọi nội bộ. Nếu test xác minh thứ tự getter, setter hoặc phương thức riêng tư, nó có thể thất bại khi cấu trúc được refactor dù hành vi bên ngoài vẫn đúng.

## 8. Phân biệt stub, mock và spy

Stub, mock và spy đôi khi được tạo bằng cùng một thư viện, nhưng test sử dụng chúng với mục tiêu khác nhau:

| Tiêu chí | Stub | Mock | Spy |
|---|---|---|---|
| Trọng tâm | Dữ liệu trả về | Tương tác mong đợi | Tương tác trên đối tượng được theo dõi |
| Hành vi mặc định | Phản hồi định trước | Hành vi thay thế do test cấu hình | Thường gọi hành vi thật |
| Kiểm tra phổ biến | Kết quả của thành phần đang test | Số lần, đối số, có gọi hay không | Lời gọi thực tế và trạng thái |
| Ví dụ | Gateway trả APPROVED | Verify gateway nhận đúng PaymentRequest | Theo dõi một List thật |

Một Mockito mock được cấu hình thenReturn có thể đóng vai trò stub. Nếu test còn gọi verify để xác minh tương tác, nó đang được dùng theo vai trò mock. Vì vậy, tên thư viện không quyết định loại test double; mục tiêu của test mới là yếu tố quyết định.

## 9. Chọn test double nào cho một tình huống?

Hãy bắt đầu bằng câu hỏi test cần kiểm soát điều gì:

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Chỉ cần một tham số không được sử dụng | Dummy | Không cần hành vi hoặc trạng thái |
| Cần kiểm soát phản hồi của phụ thuộc | Stub | Dữ liệu trả về là điều kiện của test |
| Cần lưu và đọc trạng thái trong bộ nhớ | Fake | Cần cài đặt hoạt động được |
| Cần quan sát tương tác của đối tượng thật | Spy | Giữ hành vi thật và ghi nhận lời gọi |
| Cần xác minh lời gọi ra ranh giới bên ngoài | Mock | Tương tác là một phần của hợp đồng |

Ví dụ trong một dịch vụ đặt hàng:

- Kiểm tra từ chối đơn thiếu mã khách hàng: có thể dùng dummy cho ngữ cảnh không được đọc ở nhánh đó.
- Kiểm tra đơn khi thanh toán được chấp thuận: dùng stub cho PaymentGateway.
- Kiểm tra tồn kho sau khi giữ chỗ: dùng fake InventoryRepository.
- Kiểm tra danh sách sự kiện thật đã nhận sự kiện: dùng spy.
- Kiểm tra dịch vụ gửi đúng một yêu cầu thu tiền: dùng mock.

Không có quy tắc rằng một test chỉ được dùng một loại. Tuy nhiên, mỗi test double nên có lý do rõ ràng. Dùng quá nhiều loại trong một test có thể khiến phần chuẩn bị phức tạp và làm mờ hành vi đang kiểm tra.

## 10. Tránh test quá phụ thuộc vào chi tiết triển khai

Một test trở nên mong manh khi nó biết quá nhiều về cách lớp bên trong thực hiện công việc. Các dấu hiệu thường gặp:

- Mock mọi dependency, kể cả đối tượng đơn giản có thể tạo thật.
- Verify nhiều lời gọi không có ý nghĩa nghiệp vụ.
- Xác minh thứ tự gọi phương thức nội bộ dù thứ tự đó không thuộc hợp đồng.
- Stub phương thức riêng tư hoặc các chi tiết mà người gọi không quan sát được.
- Test thất bại sau khi đổi tên hoặc tách phương thức dù kết quả bên ngoài không thay đổi.

Hãy ưu tiên kiểm tra kết quả và trạng thái có ý nghĩa. Dùng mock để bảo vệ ranh giới giao tiếp quan trọng, ví dụ không được thu tiền khi giỏ hàng không hợp lệ hoặc phải gửi đúng số tiền đến cổng thanh toán.

Nếu một test cần nhiều mock để khởi tạo một lớp, hãy xem xét thiết kế của lớp đó. Có thể lớp đang có quá nhiều trách nhiệm hoặc phụ thuộc chưa được gom thành một ranh giới rõ ràng.

## 11. Kết hợp test double với chu trình Red–Green–Refactor

Test double hỗ trợ TDD bằng cách làm cho điều kiện kiểm thử có thể kiểm soát được:

1. **Red:** viết test cho hành vi mới. Xác định phụ thuộc nào cần thay thế để tạo tình huống xác định.
2. **Green:** dùng stub để điều khiển phản hồi, fake để kiểm tra trạng thái hoặc mock để xác minh một tương tác cần thiết. Viết mã tối thiểu để test thành công.
3. **Refactor:** cải thiện mã sản phẩm và test. Giảm số mock không cần thiết, làm rõ ranh giới phụ thuộc và giữ nguyên các assertion về hành vi.
4. **Kiểm tra tích hợp:** với các ranh giới mà fake hoặc mock không thể đại diện, bổ sung test dùng hệ thống thật trong môi trường kiểm thử.

Ví dụ, test đơn vị có thể dùng fake repository để xác minh quy tắc cập nhật tồn kho. Một test tích hợp riêng dùng PostgreSQL để kiểm tra câu truy vấn, transaction và ràng buộc dữ liệu. Hai test bảo vệ hai ranh giới khác nhau.

## 12. Những sai lầm thường gặp

**Gọi mọi test double là mock.** Dummy, stub, fake, spy và mock có vai trò khác nhau. Dùng đúng thuật ngữ giúp mô tả test và lựa chọn công cụ rõ hơn.

**Dùng stub nhưng lại mong nó chứng minh tương tác.** Stub chủ yếu cung cấp phản hồi. Nếu cần chứng minh cổng được gọi đúng một lần với đúng dữ liệu, hãy dùng mock hoặc spy phù hợp.

**Dùng fake thay cho kiểm thử tích hợp.** Fake trong bộ nhớ không chứng minh truy vấn SQL, transaction hoặc cấu hình cơ sở dữ liệu thật hoạt động đúng.

**Mock chính logic đang được kiểm tra.** Nếu test chỉ xác minh mock của InventoryRepository trả về giá trị mong đợi, nó chưa chứng minh quy tắc cập nhật tồn kho hoạt động.

**Spy quá nhiều phương thức.** Khi phần lớn hành vi thật phải bị thay thế, spy có thể khiến test khó hiểu. Hãy tách phụ thuộc và dùng stub hoặc fake.

**Verify mọi lời gọi.** Xác minh quá nhiều chi tiết khiến test bị khóa vào cấu trúc nội bộ. Chỉ kiểm tra tương tác có ý nghĩa với hợp đồng.

**Dùng mock để tránh kiểm tra trạng thái.** Nếu kết quả cần bảo vệ là trạng thái sau thao tác, hãy dùng đối tượng thật hoặc fake có thể lưu trạng thái để xác minh.

## 13. Danh sách tự kiểm tra

- [ ] Tôi biết test đang kiểm soát dữ liệu, trạng thái hay tương tác nào.
- [ ] Dummy chỉ được dùng cho tham số không ảnh hưởng đến hành vi đang kiểm tra.
- [ ] Stub cung cấp phản hồi rõ ràng và xác định.
- [ ] Fake triển khai đủ hợp đồng cần thiết và không giả vờ thay thế toàn bộ hệ thống thật.
- [ ] Spy được dùng để quan sát tương tác cần thiết trên đối tượng thật.
- [ ] Mock chỉ xác minh các tương tác có ý nghĩa với hợp đồng.
- [ ] Test không phụ thuộc quá mức vào phương thức nội bộ hoặc thứ tự triển khai.
- [ ] Các ranh giới cần xác minh với cơ sở dữ liệu hoặc dịch vụ thật có kiểm thử tích hợp phù hợp.
- [ ] Dữ liệu và phản hồi của test có thể lặp lại.
- [ ] Test double được giữ đơn giản để người đọc hiểu mục đích nhanh chóng.

Dummy, stub, fake, spy và mock đều giúp cô lập phụ thuộc, nhưng mỗi loại giải quyết một nhu cầu khác nhau. Chọn dummy khi chỉ cần một tham số, stub khi cần phản hồi định trước, fake khi cần trạng thái hoạt động, spy khi cần quan sát đối tượng thật và mock khi cần xác minh tương tác. Khi chọn đúng vai trò và đặt test ở ranh giới phù hợp, vòng phản hồi TDD sẽ nhanh, rõ và đáng tin cậy hơn.
