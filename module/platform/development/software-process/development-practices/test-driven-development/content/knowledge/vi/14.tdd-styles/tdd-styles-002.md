# Phong cách cổ điển và phong cách dựa nhiều vào mock

Test-Driven Development (TDD) có nhiều cách tổ chức kiểm thử. Hai phong cách thường được đem ra so sánh là **TDD cổ điển** (Classical TDD, thường gắn với Detroit hoặc Chicago school) và **TDD dựa nhiều vào mock** (Mockist TDD, thường gắn với London school). Cả hai đều viết kiểm thử trước, quan sát thất bại, triển khai thay đổi nhỏ rồi tái cấu trúc theo chu trình Red–Green–Refactor. Khác biệt chính nằm ở cách xác định đơn vị cần kiểm thử, cách xử lý cộng tác viên và loại bằng chứng mà test dùng để xác nhận hành vi.

TDD cổ điển thường kiểm tra hành vi của một đơn vị rộng hơn, có thể gồm một đối tượng cùng các cộng tác viên thật ở trong bộ nhớ. Test chủ yếu xác nhận trạng thái hoặc kết quả quan sát được. TDD dựa nhiều vào mock thường cô lập một lớp hoặc một thành phần, thay các cộng tác viên bằng mock và xác minh các thông điệp được gửi giữa chúng. Một phong cách ưu tiên kết quả cuối cùng, phong cách kia quan tâm nhiều hơn đến tương tác giữa các thành phần.

## 1. TDD cổ điển: kiểm tra trạng thái và kết quả

Trong TDD cổ điển, “đơn vị” được hiểu linh hoạt. Đơn vị kiểm thử có thể là một lớp, một nhóm lớp cộng tác hoặc một lát hành vi nhỏ của miền nghiệp vụ. Các đối tượng thật thường được dùng khi chúng chạy nhanh, xác định và không cần hạ tầng bên ngoài. Test double vẫn có thể xuất hiện ở ranh giới như cơ sở dữ liệu, mạng hoặc dịch vụ bên thứ ba.

Test thường thực hiện hành động thông qua giao diện công khai rồi xác nhận kết quả: trạng thái đơn hàng thay đổi, tổng tiền được tính đúng, bản ghi được lưu vào repository trong bộ nhớ hoặc danh sách tồn kho được cập nhật.

Ví dụ, khi đặt hàng thành công, điều cần biết là đơn hàng được đánh dấu đã thanh toán và được lưu. Một repository trong bộ nhớ cùng các cộng tác viên đơn giản có thể đủ để kiểm tra kết quả đó. Test không cần biết service gọi repository bao nhiêu lần nếu số lần gọi không phải yêu cầu nghiệp vụ.

Đặc điểm thường gặp:

- Ưu tiên đối tượng thật và logic thật trong phạm vi bộ nhớ khi có thể.
- Dùng fake hoặc stub cho phụ thuộc ngoài tiến trình, chậm hoặc khó kiểm soát.
- Kiểm tra trạng thái, giá trị trả về và tác động có thể quan sát sau hành động.
- Thường ít phụ thuộc vào chi tiết thứ tự gọi giữa các cộng tác viên.
- Một test có thể đi qua nhiều lớp nếu chúng cùng tạo nên một hành vi có ý nghĩa.

Ưu điểm của cách làm này là test thường gần với cách hệ thống thực sự hoạt động, dễ đọc theo góc nhìn nghiệp vụ và ít bị ảnh hưởng bởi thay đổi cấu trúc nội bộ. Hạn chế là khi một lát hành vi bao gồm nhiều thành phần, lỗi có thể khó định vị hơn; nếu phụ thuộc thật không được thay thế đúng chỗ, test có thể chậm hoặc cần nhiều thiết lập.

## 2. TDD dựa nhiều vào mock: kiểm tra tương tác giữa các cộng tác viên

Trong phong cách dựa nhiều vào mock, đơn vị kiểm thử thường là một lớp hoặc một thành phần riêng. Các cộng tác viên mà lớp đó gọi đến được thay bằng mock. Test xác minh thành phần gửi thông điệp nào, với tham số gì, và trong một số trường hợp, theo thứ tự nào.

Ví dụ, một service đặt hàng cần yêu cầu kho giữ hàng, yêu cầu cổng thanh toán thu tiền và lưu đơn hàng sau khi thanh toán được duyệt. Test mock các cộng tác viên rồi xác minh các tương tác này. Khi kho từ chối giữ hàng, test có thể xác nhận service không gọi cổng thanh toán.

Đặc điểm thường gặp:

- Cô lập lớp đang kiểm tra khỏi các cộng tác viên.
- Dùng mock để xác minh lời gọi và kỳ vọng tương tác.
- Thường kiểm tra giao thức cộng tác: ai gọi ai, với tham số nào và trong điều kiện nào.
- Có thể phát triển theo hướng từ ngoài vào trong (outside-in), bắt đầu từ hành vi ở ranh giới rồi xác định các cộng tác viên cần thiết.
- Tạo phản hồi nhanh vì test không cần khởi tạo phần lớn thành phần thật.

Ưu điểm là test chỉ ra rõ một lớp cần giao tiếp với cộng tác viên ra sao; việc xác định giao diện và trách nhiệm giữa các lớp có thể diễn ra sớm. Hạn chế là test dễ gắn chặt với cách triển khai. Một refactor đổi cách phân chia lời gọi nhưng giữ nguyên hành vi có thể làm nhiều test mock thất bại. Test cũng có thể trở nên dài và khó bảo trì nếu phải cấu hình quá nhiều mock.

## 3. So sánh trực tiếp

| Khía cạnh | TDD cổ điển | TDD dựa nhiều vào mock |
|---|---|---|
| Đơn vị kiểm thử | Có thể là một lớp hoặc nhóm lớp cộng tác tạo thành hành vi | Thường là một lớp hoặc thành phần riêng |
| Cộng tác viên | Ưu tiên đối tượng thật trong bộ nhớ; thay thế phụ thuộc ngoài khi cần | Thường thay bằng mock để cô lập lớp |
| Bằng chứng chính | Trạng thái và kết quả quan sát được | Tương tác, thông điệp và kỳ vọng lời gọi |
| Kiểu assertion | Trạng thái đối tượng, kết quả trả về, dữ liệu lưu | Phương thức được gọi, tham số, số lần gọi hoặc không được gọi |
| Phản ứng khi refactor | Ít nhạy với thay đổi nội bộ nếu kết quả không đổi | Có thể nhạy với thay đổi cách cộng tác dù hành vi ngoài không đổi |
| Lỗi thường gặp | Test quá rộng, phụ thuộc thật làm test chậm | Mock quá mức, test khóa chặt chi tiết triển khai |
| Hợp với | Logic miền, quy tắc tính toán, nhóm đối tượng cộng tác trong bộ nhớ | Giao tiếp giữa thành phần, điều phối tác vụ và ranh giới có hợp đồng tương tác rõ |

Không có phong cách nào luôn đúng cho mọi bài toán. TDD cổ điển không có nghĩa là tuyệt đối không dùng mock; TDD dựa nhiều vào mock cũng không có nghĩa mọi đối tượng đều phải mock. Đây là hai xu hướng về ranh giới kiểm thử và cách xác minh, không phải hai bộ quy tắc loại trừ nhau.

## 4. Cùng một nghiệp vụ dưới hai phong cách

Giả sử một service xử lý đơn hàng. Khi kho còn đủ hàng và thanh toán được duyệt, service giữ hàng, thu tiền rồi lưu đơn hàng ở trạng thái `PAID`. Nếu kho không đủ hàng, service trả kết quả `OUT_OF_STOCK` và không tiến hành thanh toán.

Các hợp đồng cộng tác viên có thể được mô tả như sau:

```java
interface Inventory {
    boolean reserve(String sku, int quantity);
}

interface PaymentGateway {
    PaymentStatus charge(long amountInCents);
}

interface OrderRepository {
    void save(Order order);
}
```

### Cách cổ điển: dùng cộng tác viên trong bộ nhớ và kiểm tra kết quả

Trong test cổ điển, có thể dùng một inventory đơn giản có số lượng tồn, một cổng thanh toán giả trả kết quả cố định và repository lưu đơn hàng trong bộ nhớ. Các lớp này có hành vi đủ dùng cho kịch bản kiểm thử mà không kết nối hạ tầng thật.

```java
class InMemoryInventory implements Inventory {
    private int available;

    InMemoryInventory(int available) {
        this.available = available;
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        if (quantity > available) {
            return false;
        }
        available -= quantity;
        return true;
    }
}

class ApprovedPaymentGateway implements PaymentGateway {
    @Override
    public PaymentStatus charge(long amountInCents) {
        return PaymentStatus.APPROVED;
    }
}

class InMemoryOrderRepository implements OrderRepository {
    private final List<Order> saved = new ArrayList<>();

    @Override
    public void save(Order order) {
        saved.add(order);
    }

    List<Order> savedOrders() {
        return List.copyOf(saved);
    }
}
```

Sau khi gọi service, test có thể kiểm tra đơn hàng được lưu và trạng thái của nó:

```java
@Test
void savesPaidOrderWhenStockAndPaymentAreAvailable() {
    InMemoryInventory inventory = new InMemoryInventory(5);
    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    PlaceOrderService service = new PlaceOrderService(
            inventory, new ApprovedPaymentGateway(), repository);
    Order order = new Order("order-1", "BOOK-1", 2, 4_000);

    service.place(order);

    assertEquals(OrderStatus.PAID, order.status());
    assertEquals(List.of(order), repository.savedOrders());
}
```

Các kiểu `Order`, `PlaceOrderService`, `OrderStatus` và constructor trong ví dụ đại diện cho mô hình miền của ứng dụng. Điểm quan trọng là test quan sát trạng thái cuối và dữ liệu lưu, thay vì xác minh chính xác số lần gọi từng cộng tác viên. `InMemoryInventory` cũng cho phép kiểm tra trạng thái tồn kho bằng dữ liệu trong bộ nhớ nếu đó là một phần của hành vi cần xác nhận.

### Cách dựa vào mock: xác minh giao thức cộng tác

Với phong cách mockist, các cộng tác viên được mock. Test cấu hình phản hồi của inventory và payment, rồi xác minh những tương tác cần xảy ra:

```java
@Test
void reservesStockChargesPaymentAndSavesOrder() {
    Inventory inventory = mock(Inventory.class);
    PaymentGateway gateway = mock(PaymentGateway.class);
    OrderRepository repository = mock(OrderRepository.class);
    when(inventory.reserve("BOOK-1", 2)).thenReturn(true);
    when(gateway.charge(4_000)).thenReturn(PaymentStatus.APPROVED);

    PlaceOrderService service =
            new PlaceOrderService(inventory, gateway, repository);
    Order order = new Order("order-1", "BOOK-1", 2, 4_000);

    service.place(order);

    verify(inventory).reserve("BOOK-1", 2);
    verify(gateway).charge(4_000);
    verify(repository).save(order);
}
```

Một test khác có thể kiểm tra kho từ chối giữ hàng:

```java
@Test
void doesNotChargeWhenStockCannotBeReserved() {
    Inventory inventory = mock(Inventory.class);
    PaymentGateway gateway = mock(PaymentGateway.class);
    OrderRepository repository = mock(OrderRepository.class);
    when(inventory.reserve("BOOK-1", 2)).thenReturn(false);

    PlaceOrderService service =
            new PlaceOrderService(inventory, gateway, repository);
    Order order = new Order("order-1", "BOOK-1", 2, 4_000);

    PlaceOrderResult result = service.place(order);

    assertEquals(PlaceOrderResult.OUT_OF_STOCK, result);
    verify(inventory).reserve("BOOK-1", 2);
    verifyNoInteractions(gateway, repository);
}
```

Các đoạn test này minh họa phong cách xác minh tương tác; để chạy chúng cần import các hàm Mockito như `mock`, `when`, `verify` và `verifyNoInteractions`, cùng JUnit 5 và Mockito trong test dependencies. Trong dự án thật, nên xác minh những tương tác có ý nghĩa với hợp đồng. Không cần xác minh thứ tự lời gọi nếu thứ tự đó không ảnh hưởng đến hành vi được cam kết.

## 5. Chọn phong cách theo loại hành vi

TDD cổ điển thường phù hợp khi:

- Quy tắc nghiệp vụ có thể kiểm tra bằng đầu vào và trạng thái/kết quả đầu ra.
- Các cộng tác viên chạy nhanh trong bộ nhớ và dễ khởi tạo.
- Muốn test bền vững trước thay đổi cấu trúc bên trong.
- Một hành vi tự nhiên đi qua một nhóm đối tượng miền có liên quan.

Phong cách dựa nhiều vào mock thường phù hợp khi:

- Thành phần cần phối hợp với hệ thống ngoài hoặc một ranh giới có tác dụng phụ.
- Hành vi quan trọng chính là thông điệp gửi đi, tham số hoặc điều kiện gọi.
- Cần xác nhận một cộng tác viên không được gọi trong một nhánh, ví dụ không thu tiền khi không giữ được hàng.
- Muốn phát triển thiết kế theo hợp đồng giữa các thành phần trước khi triển khai đầy đủ cộng tác viên.

Có thể kết hợp cả hai trong cùng một dự án hoặc một test suite. Dùng test cổ điển cho logic miền và trạng thái đơn hàng; dùng mock ở ranh giới nơi tương tác là điều cần xác minh. Dùng kiểm thử tích hợp để kiểm tra adapter thật và sự phối hợp với cơ sở dữ liệu, cổng thanh toán hoặc hệ thống thông báo.

## 6. Nhận diện test đang quá rộng hoặc quá mong manh

Một test cổ điển có thể trở nên quá rộng nếu nó khởi động nhiều dịch vụ thật, phụ thuộc mạng hoặc cần dữ liệu phức tạp chỉ để kiểm tra một quy tắc nhỏ. Khi đó, hãy tìm ranh giới bên ngoài để thay bằng fake hoặc stub, hoặc tách phần logic có trách nhiệm riêng.

Một test mockist có thể trở nên mong manh nếu nó xác minh nhiều lời gọi nội bộ, thứ tự gọi tùy ý hoặc mọi chi tiết của thuật toán. Khi refactor, một thay đổi như gộp hai lời gọi thành một có thể làm test hỏng dù kết quả nghiệp vụ không đổi. Hãy ưu tiên xác minh các tương tác có ý nghĩa bên ngoài và dùng assertion trạng thái khi kết quả là bằng chứng rõ ràng hơn.

Một vài câu hỏi giúp đánh giá test:

1. Test đang xác minh hành vi nào mà người gọi hoặc nghiệp vụ quan tâm?
2. Nếu thay đổi cách tổ chức lớp nhưng giữ nguyên kết quả, test có còn xanh không?
3. Nếu bỏ một lời gọi cộng tác viên, hành vi có thực sự sai theo hợp đồng không?
4. Có thể dùng đối tượng thật trong bộ nhớ để làm test dễ hiểu hơn không?
5. Test có đang phụ thuộc vào hạ tầng ngoài khiến phản hồi chậm hoặc không ổn định không?

## 7. Kết nối với Red–Green–Refactor

Cả hai phong cách đều dùng cùng chu trình TDD:

1. **Red:** viết test thể hiện một hành vi còn thiếu. Với phong cách cổ điển, test có thể nêu trạng thái cuối cần đạt; với phong cách mockist, test có thể nêu thông điệp cần gửi cho cộng tác viên.
2. **Green:** triển khai lượng mã tối thiểu để test thành công. Có thể dùng đối tượng thật trong bộ nhớ hoặc mock cộng tác viên tùy ranh giới đang kiểm tra.
3. **Refactor:** cải thiện cấu trúc mà vẫn giữ hành vi. Nếu refactor làm test mock thất bại, hãy xem lại liệu test đang khóa chặt chi tiết nội bộ hay tương tác đó thực sự thuộc hợp đồng.

TDD cổ điển và TDD dựa nhiều vào mock là hai cách nhìn khác nhau về đơn vị và bằng chứng kiểm thử. Chọn cách làm giúp test mô tả hành vi rõ ràng, phản hồi nhanh và duy trì được khi phần mềm thay đổi. Thực tế thường cần phối hợp cả hai, cùng với kiểm thử tích hợp ở những ranh giới quan trọng.
