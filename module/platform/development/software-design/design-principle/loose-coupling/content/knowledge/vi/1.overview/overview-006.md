# Quan hệ giữa liên kết lỏng và tính gắn kết cao

Trong thiết kế phần mềm, **liên kết lỏng** (*loose coupling*) và **tính gắn kết cao** (*high cohesion*) là hai nguyên tắc bổ trợ nhau. Liên kết lỏng mô tả mức độ phụ thuộc giữa các thành phần; tính gắn kết mô tả mức độ thống nhất của những trách nhiệm bên trong một thành phần. Một thiết kế tốt thường hướng đến cả hai: mỗi thành phần tập trung giải quyết một nhóm nhiệm vụ có liên quan, đồng thời chỉ phụ thuộc vào những hợp đồng cộng tác cần thiết.

Hai nguyên tắc này giúp giới hạn phạm vi ảnh hưởng khi yêu cầu thay đổi. Khi một thành phần có trách nhiệm rõ ràng và ít biết về chi tiết của thành phần khác, nhóm phát triển có thể thay đổi hoặc kiểm thử từng phần mà ít gây tác động dây chuyền.

## 1. Phân biệt hai khái niệm

### Tính gắn kết cao: những gì ở bên trong có cùng mục đích

Tính gắn kết (*cohesion*) cho biết các dữ liệu và hành vi trong một module, lớp hoặc hàm có cùng phục vụ một mục đích hay không.

- **Gắn kết cao:** các thành phần cùng góp phần thực hiện một trách nhiệm rõ ràng. Ví dụ, module thanh toán quản lý việc tạo yêu cầu thanh toán, xử lý kết quả và quy tắc liên quan đến thanh toán.
- **Gắn kết thấp:** một thành phần tập hợp nhiều việc ít liên quan. Ví dụ, lớp `OrderService` vừa tính giá, gửi email, tạo báo cáo, truy cập cơ sở dữ liệu và xử lý thanh toán.

Gắn kết cao không có nghĩa là một lớp chỉ được có một phương thức. Một lớp có thể có nhiều phương thức nếu chúng cùng duy trì một khái niệm, dữ liệu hoặc quy tắc nghiệp vụ. Tiêu chí quan trọng là lý do thay đổi của chúng có liên quan với nhau hay không.

### Liên kết lỏng: các thành phần biết về nhau ở mức cần thiết

Liên kết (*coupling*) mô tả mức độ một thành phần phụ thuộc vào cấu trúc, dữ liệu hoặc cách triển khai của thành phần khác.

- **Liên kết lỏng:** thành phần cộng tác thông qua hợp đồng ổn định, chỉ biết những gì cần thiết để hoàn thành công việc. Chi tiết triển khai có thể được thay thế mà không buộc bên gọi phải thay đổi.
- **Liên kết chặt:** thành phần phụ thuộc trực tiếp vào lớp cụ thể, cấu trúc nội bộ, thứ tự gọi hoặc dữ liệu riêng của thành phần khác. Một thay đổi nhỏ ở bên cung cấp có thể buộc nhiều bên sử dụng phải sửa theo.

Ví dụ, `OrderService` phụ thuộc vào giao diện `PaymentGateway` sẽ ít bị ràng buộc hơn khi phụ thuộc trực tiếp vào `StripePaymentGateway`. Hợp đồng giao dịch vẫn được giữ, trong khi bộ kết nối nhà cung cấp có thể được thay thế.

| Khía cạnh | Tính gắn kết cao | Liên kết lỏng |
|---|---|---|
| Phạm vi xem xét | Bên trong một thành phần | Giữa các thành phần |
| Câu hỏi chính | Các trách nhiệm trong đây có cùng mục đích không? | Thành phần này phụ thuộc vào thành phần kia đến mức nào? |
| Dấu hiệu tốt | Trách nhiệm tập trung, dễ mô tả | Hợp đồng rõ, ít phụ thuộc chi tiết |
| Lợi ích trực tiếp | Dễ hiểu, sửa và kiểm thử một trách nhiệm | Dễ thay thế, mở rộng và kiểm thử thành phần cộng tác |

## 2. Vì sao cần kết hợp cả hai?

Chỉ tối ưu một nguyên tắc thường chưa đủ.

Một lớp có thể có gắn kết cao nhưng vẫn liên kết chặt: nó làm tốt một nhiệm vụ, song gọi trực tiếp nhiều lớp triển khai cụ thể và hiểu sâu cấu trúc của chúng. Khi một nhà cung cấp thay đổi, lớp đó vẫn có thể phải sửa.

Ngược lại, một hệ thống có thể giảm liên kết bằng cách chia thành rất nhiều lớp nhỏ và giao tiếp qua nhiều giao diện. Nếu mỗi lớp đảm nhiệm những việc rời rạc, trách nhiệm bị phân tán và người đọc phải lần theo nhiều nơi mới hiểu được một nghiệp vụ. Đó không phải là thiết kế có gắn kết cao.

Có thể xem hai nguyên tắc như hai câu hỏi độc lập:

1. **Tổ chức bên trong:** gom dữ liệu và hành vi thường thay đổi cùng nhau vào một thành phần có trách nhiệm rõ ràng.
2. **Tổ chức cộng tác:** để các thành phần trao đổi qua hợp đồng tối thiểu, ổn định và không làm lộ chi tiết nội bộ.

| | Liên kết lỏng | Liên kết chặt |
|---|---|---|
| **Gắn kết cao** | Trạng thái mong muốn: trách nhiệm tập trung, ranh giới cộng tác rõ | Trách nhiệm rõ nhưng phụ thuộc triển khai của thành phần khác |
| **Gắn kết thấp** | Phụ thuộc có thể ít, nhưng trách nhiệm phân tán hoặc mơ hồ | Khó hiểu và khó thay đổi: nhiều trách nhiệm lẫn lộn, đồng thời phụ thuộc sâu |

Bảng này là công cụ định hướng, không phải thước đo tuyệt đối. Một số thành phần cần cộng tác nội bộ chặt chẽ để bảo vệ bất biến nghiệp vụ; điều cần hạn chế là phụ thuộc xuyên qua ranh giới mà không có hợp đồng phù hợp.

## 3. Ví dụ: dịch vụ đặt hàng

Giả sử ban đầu ứng dụng có một lớp xử lý toàn bộ quy trình đặt hàng:

```java
class OrderService {
    void placeOrder(Order order) {
        // Kiểm tra dữ liệu và tồn kho
        // Tính giá và giảm giá
        // Ghi trực tiếp vào MySqlOrderRepository
        // Gọi trực tiếp StripeSdk để thu tiền
        // Gửi email bằng SmtpClient
        // Tạo dữ liệu cho báo cáo
    }
}
```

Lớp này có **gắn kết thấp** vì gom nhiều trách nhiệm có lý do thay đổi khác nhau: quy tắc giá, lưu trữ, thanh toán, thông báo và báo cáo. Nó cũng có **liên kết chặt** vì biết trực tiếp các công nghệ và lớp triển khai cụ thể.

Ví dụ, khi đổi nhà cung cấp thanh toán, lớp nghiệp vụ phải biết API mới. Khi thay cơ sở dữ liệu, lớp đó cũng phải thay đổi. Khi cần kiểm thử quy trình đặt hàng, việc tạo đối tượng có thể kéo theo cấu hình cơ sở dữ liệu, cổng thanh toán và máy chủ email.

### Tách trách nhiệm và xác định hợp đồng

Có thể tổ chức lại để mỗi thành phần tập trung vào một phần nghiệp vụ hoặc một vai trò kỹ thuật:

- `OrderService` điều phối quy trình đặt hàng.
- `OrderRepository` định nghĩa cách lưu và tải đơn hàng ở mức hợp đồng.
- `PaymentGateway` định nghĩa thao tác thanh toán mà nghiệp vụ cần.
- `OrderNotifier` định nghĩa yêu cầu thông báo khi đơn hàng được xác nhận.
- Các lớp như `MySqlOrderRepository`, `StripePaymentGateway` và `SmtpOrderNotifier` đảm nhiệm chi tiết tích hợp.

Ví dụ rút gọn bằng Java:

```java
interface PaymentGateway {
    PaymentResult charge(Order order);
}

interface OrderRepository {
    void save(Order order);
}

interface OrderNotifier {
    void orderConfirmed(Order order);
}

class OrderService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;
    private final OrderNotifier notifier;

    OrderService(
            PaymentGateway paymentGateway,
            OrderRepository orderRepository,
            OrderNotifier notifier) {
        this.paymentGateway = paymentGateway;
        this.orderRepository = orderRepository;
        this.notifier = notifier;
    }

    void placeOrder(Order order) {
        order.validate();

        PaymentResult result = paymentGateway.charge(order);
        if (!result.isSuccessful()) {
            throw new PaymentFailedException();
        }

        order.markPaid();
        orderRepository.save(order);
        notifier.orderConfirmed(order);
    }
}
```

Trong thiết kế này, `OrderService` tập trung điều phối quy trình đặt hàng. Nó không cần biết thanh toán được thực hiện qua SDK nào, đơn hàng được lưu bằng cơ sở dữ liệu nào hoặc email được gửi qua máy chủ nào. Các chi tiết đó nằm sau những hợp đồng mà dịch vụ sử dụng.

Đây là cách áp dụng **Dependency Inversion** (*đảo ngược phụ thuộc*): logic nghiệp vụ cấp cao phụ thuộc vào abstraction phù hợp với nhu cầu của nó; chi tiết hạ tầng triển khai các abstraction đó. **Dependency Injection** (*tiêm phụ thuộc*) cung cấp các đối tượng thực thi vào `OrderService`, chẳng hạn qua constructor như ví dụ trên. Nhờ vậy, mã nghiệp vụ không tự khởi tạo hoặc tự tìm các dịch vụ hạ tầng.

Sơ đồ cộng tác khái quát:

```mermaid
flowchart LR
    OS[OrderService] --> PG[PaymentGateway]
    OS --> OR[OrderRepository]
    OS --> ON[OrderNotifier]
    SP[StripePaymentGateway] -. implements .-> PG
    DB[MySqlOrderRepository] -. implements .-> OR
    SMTP[SmtpOrderNotifier] -. implements .-> ON
```

Các giao diện giúp làm rõ ranh giới, còn tính gắn kết đến từ việc mỗi thành phần có một trách nhiệm nhất quán. Chỉ thêm interface mà vẫn để một lớp ôm nhiều nhiệm vụ thì chưa giải quyết được vấn đề gắn kết.

## 4. Encapsulation giúp giữ ranh giới ổn định

**Encapsulation** (*đóng gói*) bảo vệ trạng thái và quy tắc bên trong thành phần, chỉ công khai những thao tác mà bên ngoài cần sử dụng. Đây là nền tảng để giảm liên kết: bên gọi không cần truy cập trực tiếp vào cấu trúc dữ liệu hoặc chi tiết thuật toán của bên được gọi.

Ví dụ, bên ngoài nên yêu cầu `order.markPaid()` thay vì tự sửa nhiều trường như `paymentStatus`, `paidAt` và `balance`. Đơn hàng có thể tự bảo đảm các điều kiện hợp lệ khi chuyển trạng thái. Khi cách lưu trạng thái thay đổi, mã gọi vẫn sử dụng cùng hợp đồng.

Một hợp đồng tốt nên:

- Mô tả hành vi và dữ liệu cần thiết cho bên sử dụng.
- Tránh để lộ lớp triển khai, thư viện hoặc cấu trúc lưu trữ nội bộ.
- Có quy tắc lỗi và kết quả đủ rõ để bên gọi xử lý đúng.
- Giữ phạm vi nhỏ nhưng vẫn phản ánh một khái niệm có ý nghĩa.

Đừng tạo giao diện chỉ để sao chép từng phương thức của một lớp cụ thể. Abstraction có giá trị khi nó thể hiện nhu cầu cộng tác ổn định hoặc cho phép thay đổi triển khai có ý nghĩa.

## 5. Kiểm thử ranh giới để bảo vệ tính độc lập

Khi các thành phần cộng tác qua hợp đồng rõ ràng, có thể kiểm thử chúng ở những phạm vi khác nhau:

- **Unit test cho logic nghiệp vụ:** truyền một `FakePaymentGateway` và `InMemoryOrderRepository` vào `OrderService` để kiểm tra quy trình mà không cần kết nối dịch vụ thật.
- **Contract test cho adapter:** xác minh `StripePaymentGateway` và các triển khai khác tuân thủ hành vi mà `PaymentGateway` cam kết, gồm kết quả thành công, thất bại và lỗi có thể dự đoán.
- **Integration test:** kiểm tra việc ghép nối với cơ sở dữ liệu, nhà cung cấp thanh toán hoặc hệ thống thông báo thật ở phạm vi cần thiết.

Ví dụ, unit test có thể kiểm tra rằng đơn hàng chỉ được lưu và thông báo sau khi thanh toán thành công. Test cũng có thể xác minh khi thanh toán thất bại thì đơn hàng không được đánh dấu đã thanh toán. Các kiểm tra này bảo vệ hợp đồng nghiệp vụ và giúp thay adapter mà không phải viết lại toàn bộ kiểm thử của dịch vụ.

## 6. Cách áp dụng trong một hệ thống đang phát triển

Khi thấy một thay đổi nhỏ kéo theo nhiều tệp phải sửa, hãy lần theo nguyên nhân thay đổi và ranh giới phụ thuộc:

1. **Xác định trách nhiệm:** liệt kê dữ liệu, hành vi và quy tắc mà thành phần đang đảm nhiệm. Tìm những việc có lý do thay đổi khác nhau.
2. **Tăng gắn kết:** gom các hành vi và trạng thái cùng phục vụ một mục đích; tách phần có vòng đời hoặc lý do thay đổi riêng.
3. **Đóng gói nội bộ:** giữ trạng thái và quy tắc bên trong thành phần; chỉ công khai thao tác cần thiết.
4. **Làm rõ hợp đồng:** xác định điều mà bên sử dụng thực sự cần, gồm đầu vào, đầu ra và cách biểu diễn lỗi.
5. **Đảo ngược phụ thuộc và tiêm phụ thuộc:** để logic cấp cao dùng abstraction phù hợp, sau đó cung cấp triển khai qua constructor hoặc cơ chế cấu hình của ứng dụng.
6. **Kiểm thử ranh giới:** kiểm tra hành vi nghiệp vụ độc lập và xác minh các adapter tuân thủ hợp đồng.
7. **Đánh giá chi phí:** loại bỏ abstraction không tạo ra ranh giới có ý nghĩa; tránh chia nhỏ đến mức luồng nghiệp vụ trở nên khó theo dõi.

Không phải mọi phụ thuộc đều xấu. Một thành phần cần phụ thuộc vào những hợp đồng cộng tác để hoàn thành nhiệm vụ. Mục tiêu là làm cho các phụ thuộc đó có chủ đích, dễ nhìn thấy và ổn định trước những thay đổi triển khai có thể dự đoán.

## 7. Tự kiểm tra thiết kế

Với mỗi thành phần, hãy tự hỏi:

- Tôi có thể mô tả trách nhiệm chính của thành phần bằng một câu cụ thể không?
- Các dữ liệu và hành vi bên trong có cùng phục vụ trách nhiệm đó không?
- Bên gọi có đang truy cập trạng thái hoặc chi tiết triển khai mà nó không cần biết không?
- Tôi có thể thay một adapter bằng triển khai khác mà không sửa logic nghiệp vụ không?
- Tôi có thể kiểm thử hành vi qua hợp đồng mà không phải khởi động toàn bộ hạ tầng không?

Nếu câu trả lời cho các câu hỏi này rõ ràng, thiết kế thường đã có ranh giới tốt hơn. Liên kết lỏng giúp giới hạn ảnh hưởng giữa các thành phần; tính gắn kết cao giúp mỗi thành phần có nội dung tập trung và dễ hiểu. Kết hợp hai nguyên tắc cùng encapsulation, Dependency Inversion, Dependency Injection và kiểm thử ranh giới sẽ cải thiện khả năng bảo trì khi hệ thống và yêu cầu tiếp tục thay đổi.

