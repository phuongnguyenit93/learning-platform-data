# Tránh lớp bao chỉ chuyển tiếp nhưng không che giấu quyết định nào

Một lớp bao (wrapper) thường được dùng để đặt một ranh giới giữa bên sử dụng và một thành phần khác. Lớp bao có thể đổi giao diện, chuyển đổi dữ liệu, kiểm tra điều kiện, áp dụng chính sách hoặc che giấu cách một dịch vụ được cung cấp. Nhưng nếu nó chỉ nhận lời gọi rồi chuyển nguyên vẹn lời gọi đó sang một đối tượng khác, không sở hữu quyết định hay quy tắc nào, nó có thể chỉ tạo thêm một tầng gián tiếp.

Ví dụ, CheckoutService gọi PaymentService; PaymentService lại gọi PaymentGateway với cùng tham số, cùng kết quả và cùng cách xử lý lỗi. Nếu PaymentService không xác thực, không điều phối, không chuyển đổi ngữ nghĩa và không bảo vệ một quyết định dễ thay đổi nào, người đọc phải đi qua thêm một lớp để tìm thấy hành vi thực sự. Khi đó, lớp bao làm tăng số nơi phải điều hướng và bảo trì nhưng không giảm mức độ phụ thuộc.

Nguyên tắc che giấu thông tin (information hiding) hướng đến việc đặt những quyết định có khả năng thay đổi phía sau một ranh giới ổn định. Giá trị của ranh giới nằm ở quyết định mà nó bảo vệ, không nằm ở số lượng interface hoặc lớp trung gian được tạo ra. Vì vậy, trước khi thêm wrapper, hãy xác định rõ nó sẽ che giấu quyết định nào và giúp bên sử dụng không cần biết điều gì.

## 1. Phân biệt lớp bao có ích và lớp chỉ chuyển tiếp

Lớp bao chỉ chuyển tiếp (pass-through wrapper) thường có các dấu hiệu:

- Mỗi phương thức công khai gọi đúng một phương thức của đối tượng bên trong.
- Tên, tham số, kiểu trả về và ngoại lệ gần như trùng khớp với đối tượng được bao.
- Không có quy tắc nghiệp vụ, chuyển đổi dữ liệu, kiểm tra, điều phối hoặc quản lý vòng đời riêng.
- Người gọi vẫn phải hiểu các khái niệm và giới hạn của thành phần bên trong.
- Khi thay đổi API của đối tượng bên trong, lớp bao và hầu hết consumer vẫn phải sửa theo.

Ví dụ:

~~~java
public final class PaymentService {
    private final PaymentGateway gateway;

    public PaymentService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    public PaymentResult charge(Money amount, PaymentRequestId requestId) {
        return gateway.charge(amount, requestId);
    }

    public RefundResult refund(PaymentTransactionId transactionId) {
        return gateway.refund(transactionId);
    }
}
~~~

Nếu PaymentService không làm gì ngoài chuyển tiếp, lớp này không tạo ra hợp đồng có ý nghĩa mới. Consumer vẫn phải hiểu PaymentGateway và các kiểu dữ liệu mà gateway sử dụng. Nếu không có lý do khác như giới hạn quyền truy cập, tương thích API cũ hoặc quản lý vòng đời, có thể để CheckoutService phụ thuộc trực tiếp vào PaymentGateway.

Ngược lại, một wrapper có giá trị khi nó bảo vệ một quyết định hoặc tạo ra một trách nhiệm riêng. Chẳng hạn, PaymentAdapter có thể:

- Chuyển kiểu dữ liệu miền sang định dạng của SDK và ánh xạ kết quả về kiểu dữ liệu miền.
- Chuẩn hóa lỗi của nhiều nhà cung cấp thành một tập lỗi mà nghiệp vụ hiểu được.
- Áp dụng idempotency để một yêu cầu lặp không gây thu tiền nhiều lần.
- Kiểm tra giới hạn, quyền truy cập hoặc điều kiện trước khi gửi yêu cầu.
- Phối hợp nhiều thao tác để thực hiện một ca sử dụng có ý nghĩa.
- Che giấu giao thức, cơ chế xác thực, cấu trúc lưu trữ hoặc cách lựa chọn nhà cung cấp.

Điểm khác biệt là bên sử dụng có thể dựa vào hợp đồng của wrapper mà không phải biết quyết định nội bộ đó được thực hiện ra sao.

## 2. Liên hệ với nguyên tắc che giấu thông tin

Trong thiết kế mô-đun, một quyết định nên được che giấu nếu nó có khả năng thay đổi và các thành phần khác không cần biết chi tiết của nó. Ví dụ:

| Quyết định có thể thay đổi | Thông tin nên được che giấu |
| --- | --- |
| Nhà cung cấp thanh toán | SDK, endpoint, thông tin xác thực và định dạng phản hồi |
| Cách lưu trữ đơn hàng | ORM, schema bảng, truy vấn và chiến lược lưu trữ |
| Chính sách tính phí | Công thức, quy tắc làm tròn, ngưỡng và thứ tự áp dụng |
| Cách gửi thông báo | Nhà cung cấp email, template, retry và kênh gửi |
| Cách xác định quyền | Nguồn role, quy tắc phân quyền và cách kiểm tra |

Một lớp bao chỉ có ý nghĩa nếu nó giữ được một hoặc nhiều quyết định như vậy ở bên trong. Nếu nó chuyển tiếp toàn bộ API của thành phần bên dưới, nó có thể làm lộ chính những chi tiết mà ranh giới được cho là phải che giấu.

Hãy xem xét hai câu hỏi:

1. Nếu quyết định nội bộ thay đổi, wrapper có thể hấp thụ thay đổi đó mà không bắt consumer sửa không?
2. Consumer có thể hoàn thành công việc chỉ bằng hợp đồng của wrapper, mà không phải gọi vòng qua hoặc hiểu thành phần bên dưới không?

Nếu câu trả lời cho cả hai đều là không, wrapper có thể chưa tạo ra ranh giới hữu ích. Nếu câu trả lời là có, hãy xác minh rằng wrapper thực sự sở hữu quyết định và có kiểm thử bảo vệ hành vi đó.

## 3. Ví dụ: wrapper chỉ chuyển tiếp API thanh toán

Giả sử mô-đun Orders cần thu tiền cho đơn hàng. Ban đầu, nhóm tạo một PaymentService như lớp trung gian:

~~~java
public final class CheckoutService {
    private final PaymentService paymentService;

    public CheckoutService(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    public Receipt checkout(Order order) {
        PaymentResult result = paymentService.charge(
                order.total(),
                PaymentRequestId.forOrder(order.id())
        );
        return Receipt.from(order, result);
    }
}
~~~

PaymentService chỉ gọi PaymentGateway. Nếu sau này đổi từ nhà cung cấp A sang nhà cung cấp B, nhóm vẫn phải sửa hoặc thay adapter bên dưới. Nếu API của gateway thay đổi, wrapper cũng phải đổi chữ ký hoặc chuyển tiếp phương thức mới. Consumer vẫn bị ảnh hưởng bởi các kiểu dữ liệu và ngữ nghĩa của gateway.

Có hai cách xử lý tùy theo nhu cầu thực tế.

**Cách thứ nhất: bỏ lớp không có trách nhiệm riêng.** Nếu PaymentService chỉ là một tên khác của PaymentGateway, CheckoutService có thể nhận PaymentGateway trực tiếp qua constructor. Số lớp giảm đi, đường gọi rõ hơn và không mất đi ranh giới nào đang thực sự bảo vệ quyết định.

~~~java
public final class CheckoutService {
    private final PaymentGateway paymentGateway;

    public CheckoutService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }

    public Receipt checkout(Order order) {
        PaymentResult result = paymentGateway.charge(
                order.total(),
                PaymentRequestId.forOrder(order.id())
        );
        return Receipt.from(order, result);
    }
}
~~~

**Cách thứ hai: biến wrapper thành adapter có trách nhiệm.** Nếu mục tiêu là bảo vệ Orders khỏi API của nhà cung cấp, hãy đặt một hợp đồng miền ở phía Orders và để adapter chuyển đổi chi tiết của provider:

~~~java
public interface PaymentPort {
    PaymentOutcome collect(OrderId orderId, Money amount);
}

public final class ProviderPaymentAdapter implements PaymentPort {
    private final ProviderClient client;

    public ProviderPaymentAdapter(ProviderClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome collect(OrderId orderId, Money amount) {
        ProviderRequest request = ProviderRequest.from(orderId, amount);
        ProviderResponse response = client.submit(request);
        return PaymentOutcomeMapper.from(response);
    }
}
~~~

Ở đây, adapter thực hiện một quyết định có ý nghĩa: ánh xạ hợp đồng và kiểu dữ liệu của nhà cung cấp sang ngôn ngữ miền của ứng dụng. Nếu nhà cung cấp đổi cấu trúc phản hồi, thay đổi có thể được giữ trong adapter và mapper. CheckoutService vẫn làm việc với PaymentPort và PaymentOutcome.

~~~mermaid
flowchart LR
    O[CheckoutService] --> P[PaymentPort]
    A[ProviderPaymentAdapter] -. implements .-> P
    A --> M[Provider response mapper]
    M --> SDK[Provider SDK]
~~~

Không nên chọn cách thứ hai chỉ vì muốn có thêm một lớp. Nó phù hợp khi thật sự cần cô lập API bên ngoài hoặc chuẩn hóa ngữ nghĩa giữa nhiều nhà cung cấp.

## 4. Các trách nhiệm có thể làm cho wrapper đáng tồn tại

Một wrapper không cần chứa nhiều thuật toán mới mới được xem là có giá trị. Chỉ một quyết định được đặt đúng chỗ cũng có thể đủ. Những trách nhiệm thường tạo nên ranh giới hữu ích gồm:

### Chuyển đổi mô hình và giao thức

Adapter chuyển dữ liệu giữa hai mô hình hoặc giao thức khác nhau. Ví dụ, nó chuyển Money của miền sang số tiền theo đơn vị nhỏ nhất mà SDK yêu cầu, chuyển mã lỗi của provider thành PaymentFailure và không để kiểu dữ liệu SDK đi vào lớp nghiệp vụ.

### Áp dụng chính sách

Wrapper có thể thực thi một chính sách ổn định đối với bên gọi, chẳng hạn kiểm tra hạn mức, xác thực đầu vào, giới hạn số lần thử hoặc áp dụng quyền truy cập. Chính sách phải thuộc trách nhiệm của wrapper hoặc mô-đun sở hữu nó; tránh đặt quy tắc nghiệp vụ tùy tiện vào một lớp chỉ mang tên Manager hoặc Helper.

### Điều phối một ca sử dụng

Một facade hoặc application service có thể phối hợp nhiều thành phần để hoàn thành một thao tác có ý nghĩa. Ví dụ, quy trình đăng ký người dùng có thể tạo tài khoản, phát sinh mã xác minh và lên lịch gửi thông báo. Nếu wrapper sở hữu thứ tự, xử lý kết quả và chính sách bù trừ, nó đang cung cấp một hành vi cấp cao.

### Quản lý vòng đời hoặc tài nguyên

Một wrapper có thể chịu trách nhiệm mở và đóng tài nguyên, quản lý transaction, pool kết nối hoặc phiên làm việc. Trách nhiệm này tạo ra một hợp đồng rõ ràng về thời gian sống và cách giải phóng tài nguyên.

### Bảo vệ consumer khỏi thay đổi

Một lớp tương thích có thể giữ API cũ trong khi bên dưới đã chuyển sang implementation mới. Lớp này có thể tồn tại trong giai đoạn di trú nếu nó ánh xạ được khác biệt và có kế hoạch loại bỏ rõ ràng. Nếu nó chỉ duy trì hai lớp chuyển tiếp mãi mãi, chi phí tích lũy có thể vượt lợi ích.

| Kiểu lớp | Trách nhiệm điển hình | Khi nào hữu ích |
| --- | --- | --- |
| Adapter | Chuyển đổi API, dữ liệu hoặc giao thức | Tích hợp SDK, hệ thống ngoài hoặc mô hình khác |
| Facade | Cung cấp điểm vào đơn giản cho một nhóm thao tác | Consumer cần một ca sử dụng cấp cao, không cần biết nhiều subsystem |
| Decorator | Bổ sung hành vi quanh một hợp đồng, như cache hoặc đo thời gian | Cần thêm hành vi mà không sửa implementation gốc |
| Proxy | Kiểm soát truy cập đến đối tượng hoặc tài nguyên | Cần lazy loading, kiểm soát quyền hoặc giao tiếp từ xa |
| Pass-through wrapper | Chuyển tiếp lời gọi gần như nguyên vẹn | Chỉ nên giữ khi có lý do tương thích, vòng đời hoặc cấu trúc rõ ràng |

Tên mẫu thiết kế không tự chứng minh lớp có giá trị. Một Adapter không chuyển đổi điều gì, một Facade không đơn giản hóa điều gì, hoặc một Decorator không thêm hành vi nào vẫn có thể chỉ là lớp bao thừa.

## 5. Khi nào nên giữ một wrapper dù nó ít mã?

Không phải lớp ít dòng nào cũng là lớp thừa. Một lớp mỏng có thể là điểm đặt ranh giới rất quan trọng nếu nó che giấu một quyết định dễ thay đổi hoặc cung cấp hợp đồng có ý nghĩa.

Nên cân nhắc giữ wrapper khi:

- Nó là ranh giới ổn định giữa nghiệp vụ và hạ tầng.
- Nó đổi kiểu dữ liệu, lỗi hoặc giao thức sang ngôn ngữ mà consumer hiểu.
- Nó sở hữu chính sách hoặc điều kiện trước/sau mà consumer không nên tự thực hiện.
- Nó điều phối nhiều phụ thuộc và cung cấp một thao tác cấp cao.
- Nó bảo vệ consumer khỏi API không ổn định hoặc nhiều implementation khác nhau.
- Nó có vòng đời, quyền truy cập hoặc tài nguyên cần được kiểm soát tập trung.
- Nó là lớp tương thích tạm thời có mục đích và điều kiện kết thúc rõ ràng.

Ví dụ, một Decorator ghi log có thể chỉ có vài dòng nhưng vẫn có trách nhiệm rõ: ghi nhận lời gọi và kết quả của một hợp đồng. Một proxy có thể chỉ chuyển tiếp lời gọi khi người dùng được phép truy cập. Những lớp này có hành vi bổ sung hoặc quyết định được che giấu, nên không thể đánh giá chỉ bằng số dòng mã.

## 6. Khi nào nên bỏ hoặc gộp wrapper?

Cân nhắc bỏ wrapper khi:

- Nó chỉ đổi tên phương thức hoặc chuyển nguyên tham số và kết quả.
- Nó không có hợp đồng độc lập mà consumer có thể hiểu.
- Consumer vẫn phải biết lớp, kiểu dữ liệu hoặc ngoại lệ của thành phần bên dưới.
- Mọi thay đổi API bên dưới đều phải sao chép lên wrapper và lan tiếp đến consumer.
- Lớp trung gian không kiểm soát quyền truy cập, vòng đời, chính sách hoặc điều phối nào.
- Nó khiến việc đọc stack trace và lần theo luồng gọi khó hơn mà không tạo lợi ích tương ứng.

Trước khi xóa, kiểm tra xem lớp đó có đang được dùng làm điểm mở rộng, API tương thích hoặc điểm cấu hình DI không. Nếu có, có thể cần kế hoạch di trú thay vì xóa ngay. Khi wrapper chỉ là bí danh cho một abstraction hữu ích, đổi tên hoặc đặt lại vị trí của abstraction có thể giải quyết sự mơ hồ mà không cần thêm tầng.

Một câu hỏi thực tế là: **nếu xóa lớp này, quyết định nào sẽ bị lộ ra ngoài hoặc phải được lặp lại ở nhiều consumer?** Nếu không có quyết định nào và consumer có thể dùng hợp đồng bên dưới một cách an toàn, wrapper có thể không cần thiết.

## 7. Đánh giá chi phí và lợi ích

Mỗi lớp trung gian đều có chi phí:

- Thêm một kiểu dữ liệu và một nơi cần đọc hiểu.
- Tăng số bước điều hướng khi debug hoặc truy vết lời gọi.
- Có thể lặp lại chữ ký, chuyển tiếp ngoại lệ và bảo trì thêm một API.
- Tạo cảm giác có abstraction trong khi consumer vẫn bị gắn chặt với implementation.
- Làm tăng số điểm cần cập nhật nếu wrapper không bảo vệ được thay đổi.

Lợi ích cần được đánh giá bằng khả năng cô lập quyết định:

- Consumer có ít kiến thức hơn về implementation không?
- Một thay đổi bên dưới có thể được hấp thụ trong wrapper không?
- Có một nơi rõ ràng để thực thi chính sách hoặc chuyển đổi không?
- Có thể thay implementation bằng một adapter khác mà không sửa consumer không?
- Có thể kiểm thử hành vi tại ranh giới mà không khởi động toàn bộ hạ tầng không?

| Tiêu chí | Wrapper chỉ chuyển tiếp | Wrapper có trách nhiệm |
| --- | --- | --- |
| Hợp đồng | Sao chép gần nguyên API bên dưới | Mô tả nhu cầu của consumer |
| Kiến thức consumer | Vẫn phải hiểu chi tiết implementation | Chỉ cần hiểu hợp đồng ổn định |
| Khi implementation đổi | Thường phải sửa wrapper và consumer | Có thể giới hạn thay đổi trong wrapper/adapter |
| Hành vi riêng | Không có hoặc rất ít | Chuyển đổi, chính sách, điều phối hoặc quản lý tài nguyên |
| Giá trị kiểm thử | Thường không tạo ranh giới kiểm thử mới | Có hành vi và hợp đồng riêng cần kiểm chứng |

Không có tỷ lệ số dòng hay số phương thức nào xác định wrapper là thừa. Hãy đánh giá quyết định mà nó che giấu, tác động của thay đổi và trách nhiệm mà nó sở hữu.

## 8. Kiểm thử một ranh giới có ý nghĩa

Khi wrapper tồn tại để che giấu quyết định, kiểm thử nên chứng minh quyết định đó được thực hiện đúng. Không cần viết một bộ kiểm thử chỉ xác nhận wrapper đã gọi đúng phương thức bên dưới nếu việc chuyển tiếp không có hành vi riêng.

Ví dụ, nếu ProviderPaymentAdapter ánh xạ trạng thái của nhà cung cấp, kiểm thử nên xác nhận:

- Phản hồi đã quyết toán được ánh xạ thành trạng thái miền phù hợp.
- Phản hồi đang chờ không bị coi là đã thanh toán.
- Mã lỗi của provider được chuyển thành loại lỗi miền mà consumer hiểu.
- request id được chuyển đúng để giữ tính idempotent.
- Thay đổi cấu trúc phản hồi không làm rò rỉ kiểu dữ liệu provider qua hợp đồng công khai.

Một kiểm thử minh họa:

~~~java
@Test
void providerPendingResponseRemainsPendingInDomain() {
    var client = new StubProviderClient(
            ProviderResponse.pending("provider-123")
    );
    var adapter = new ProviderPaymentAdapter(client);

    PaymentOutcome outcome = adapter.collect(
            OrderId.of("order-42"),
            Money.of(125_000)
    );

    assertEquals(PaymentStatus.PENDING, outcome.status());
    assertEquals("provider-123", outcome.providerReference());
}
~~~

Ví dụ này kiểm tra quyết định ánh xạ của adapter. Trong hệ thống thực, provider reference có thể được giữ nội bộ hoặc chuyển thành định danh miền tùy hợp đồng; điều quan trọng là không để consumer phải tự diễn giải response của nhà cung cấp.

Nếu wrapper chỉ chuyển tiếp và không có quyết định nào, kiểm thử riêng cho wrapper thường lặp lại kiểm thử của đối tượng bên dưới. Khi đó, kiểm thử consumer trực tiếp trên abstraction thực sự có giá trị hơn.

## 9. Quy trình quyết định trước khi thêm lớp bao

Trước khi tạo một wrapper, hãy trả lời lần lượt:

1. **Vấn đề cụ thể là gì?** Consumer đang biết quá nhiều, lặp chính sách, phụ thuộc SDK hay phải phối hợp nhiều thao tác?
2. **Quyết định nào cần che giấu?** Nêu rõ thuật toán, giao thức, cấu trúc dữ liệu, quy tắc hoặc vòng đời có thể thay đổi.
3. **Ai sở hữu quyết định đó?** Đặt lớp ở mô-đun có trách nhiệm với quyết định, không chỉ ở nơi thuận tiện để thêm file.
4. **Hợp đồng mới khác gì API bên dưới?** Xác định kiểu dữ liệu, ngữ nghĩa, lỗi và hành vi mà consumer cần.
5. **Thay đổi nào wrapper sẽ hấp thụ?** Nêu một ví dụ cụ thể như đổi SDK, đổi ORM hoặc thay chính sách retry.
6. **Kiểm thử nào chứng minh giá trị của nó?** Kiểm tra chuyển đổi, chính sách, điều phối hoặc bảo vệ hợp đồng.
7. **Nếu không có quyết định riêng thì sao?** Dùng abstraction hiện có trực tiếp hoặc giữ một lớp tương thích có thời hạn nếu có nhu cầu thực tế.

Sau khi triển khai, xem lại các caller. Nếu họ vẫn phải truy cập đối tượng bên trong để hoàn thành cùng công việc, wrapper chưa thực sự tạo ra ranh giới. Nếu các consumer dùng được hợp đồng công khai và thay đổi nội bộ được giữ bên trong, lớp bao đang thực hiện đúng vai trò.

## 10. Kết luận

Lớp bao chỉ chuyển tiếp làm tăng một tầng gián tiếp nhưng không giảm kiến thức mà consumer cần có. Nó không tạo ra giá trị che giấu thông tin nếu chỉ sao chép API, tham số, kết quả và lỗi của thành phần bên dưới.

Hãy giữ wrapper khi nó sở hữu một quyết định có thể thay đổi: chuyển đổi mô hình, áp dụng chính sách, điều phối, quản lý tài nguyên hoặc bảo vệ hợp đồng. Nếu không có trách nhiệm như vậy, dùng trực tiếp abstraction phù hợp thường làm thiết kế dễ hiểu hơn. Một ranh giới tốt được nhận diện bằng quyết định nó che giấu và thay đổi nó hấp thụ, không phải bằng số lượng lớp trong hệ thống.
