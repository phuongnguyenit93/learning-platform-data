# Phân biệt phụ thuộc tĩnh, phụ thuộc lúc chạy và phụ thuộc nghiệp vụ

Khi đánh giá mức độ liên kết giữa các thành phần, chỉ nhìn vào câu lệnh import hoặc sơ đồ lớp là chưa đủ. Một module có thể phụ thuộc vào module khác trong mã nguồn, cần một đối tượng hoặc dịch vụ cụ thể khi chương trình chạy, đồng thời dựa trên những quy tắc nghiệp vụ mà hợp đồng kỹ thuật chưa thể hiện hết. Ba khía cạnh này thường được gọi là **phụ thuộc tĩnh**, **phụ thuộc lúc chạy** và **phụ thuộc nghiệp vụ**.

Chúng mô tả ba câu hỏi khác nhau:

- **Phụ thuộc tĩnh:** Khi biên dịch, đóng gói hoặc phân tích mã nguồn, thành phần này cần biết đến những thành phần nào?
- **Phụ thuộc lúc chạy:** Khi thực thi một luồng công việc, thành phần này cần gọi, nhận hoặc phối hợp với đối tượng, dịch vụ hay tài nguyên nào?
- **Phụ thuộc nghiệp vụ:** Để hành vi của thành phần có ý nghĩa và đúng quy tắc, nó dựa vào giả định, chính sách hoặc thứ tự nghiệp vụ nào?

Ba loại phụ thuộc có thể cùng tồn tại trong một luồng. Chúng không phải ba lựa chọn loại trừ lẫn nhau. Một interface có thể giảm phụ thuộc tĩnh vào lớp triển khai, Dependency Injection có thể kiểm soát đối tượng được dùng lúc chạy, nhưng hai dịch vụ vẫn có thể phụ thuộc nghiệp vụ vào cùng một định nghĩa về trạng thái đơn hàng. Muốn giảm liên kết hiệu quả, cần nhận diện đúng cả ba khía cạnh.

## 1. Phụ thuộc tĩnh: quan hệ thể hiện trong mã nguồn và cấu trúc build

Phụ thuộc tĩnh (static dependency) là quan hệ mà công cụ phát triển có thể nhận ra từ mã nguồn, khai báo kiểu, cấu hình biên dịch hoặc đồ thị module/package trước khi chương trình thực thi. Một lớp gọi phương thức của lớp khác, một module import package của module khác, hoặc một project khai báo thư viện cần thiết để biên dịch đều tạo ra loại phụ thuộc này.

Ví dụ, một dịch vụ đơn hàng tạo trực tiếp lớp triển khai cụ thể:

~~~java
import com.acme.payment.StripePaymentClient;

public final class CheckoutService {
    private final StripePaymentClient paymentClient =
            new StripePaymentClient();

    public void checkout(Order order) {
        paymentClient.charge(order.total());
    }
}
~~~

Mã nguồn của CheckoutService biết tên và API của StripePaymentClient. Vì vậy, nó có phụ thuộc tĩnh trực tiếp vào package thanh toán và lớp triển khai của nhà cung cấp. Nếu thay SDK hoặc đổi cách tổ chức package, phần mã này có thể phải sửa và biên dịch lại.

Phụ thuộc tĩnh không chỉ đến từ import. Các dạng thường gặp gồm:

- Khai báo field, tham số, kiểu trả về hoặc kế thừa một lớp cụ thể.
- Gọi trực tiếp hàm hoặc constructor của module khác.
- Khai báo một thư viện, module hoặc phiên bản package trong cấu hình build.
- Chia sẻ cấu trúc dữ liệu nội bộ khiến một module phải biết chi tiết tổ chức của module khác.

### Vì sao cần quan tâm?

Phụ thuộc tĩnh làm lộ cấu trúc phụ thuộc của hệ thống. Nếu module nghiệp vụ tham chiếu trực tiếp vào nhiều module hạ tầng, thay đổi trong các module đó có thể lan đến mã nguồn nghiệp vụ. Đồ thị phụ thuộc cũng có thể trở nên khó hiểu, tạo vòng phụ thuộc hoặc buộc build một phần lớn hệ thống chỉ để thay đổi một thành phần nhỏ.

Một cách giảm phụ thuộc tĩnh là để bên sử dụng phụ thuộc vào abstraction mô tả nhu cầu của nó:

~~~java
public interface PaymentGateway {
    PaymentResult charge(Money amount);
}

public final class CheckoutService {
    private final PaymentGateway paymentGateway;

    public CheckoutService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }

    public void checkout(Order order) {
        paymentGateway.charge(order.total());
    }
}
~~~

CheckoutService chỉ cần biết hợp đồng PaymentGateway. Adapter dùng Stripe có thể thực hiện hợp đồng này ở module tích hợp. Tùy cách tổ chức project, module nghiệp vụ vẫn có một phụ thuộc tĩnh vào module chứa interface, nhưng không cần tham chiếu lớp StripePaymentClient.

Điều cần đạt không phải là xóa mọi phụ thuộc tĩnh. Mã nguồn vẫn cần kiểu dữ liệu và hợp đồng để biên dịch. Mục tiêu là hướng phụ thuộc về những abstraction ổn định, có ý nghĩa với bên sử dụng, và tránh để chính sách nghiệp vụ phụ thuộc trực tiếp vào chi tiết hạ tầng.

> **Lưu ý về thuật ngữ:** “Tĩnh” ở đây nói đến quan hệ có thể xác định từ cấu trúc mã nguồn hoặc build. Nó không đồng nghĩa với từ khóa static trong Java, C# hay một ngôn ngữ lập trình, cũng không chỉ có nghĩa là static linking của linker.

## 2. Phụ thuộc lúc chạy: quan hệ xuất hiện khi chương trình thực thi

Phụ thuộc lúc chạy (runtime dependency) là đối tượng, dịch vụ, tài nguyên hoặc điều kiện thực thi mà một thành phần cần để hoàn thành công việc tại thời điểm chương trình chạy. Nó có thể là một object trong bộ nhớ, kết nối cơ sở dữ liệu, dịch vụ HTTP, hàng đợi thông điệp, hệ thống tệp, đồng hồ hoặc một dịch vụ được phát hiện động.

Ví dụ, CheckoutService nhận PaymentGateway qua constructor. Khi ứng dụng khởi động, composition root tạo một adapter cụ thể và truyền vào:

~~~java
PaymentGateway gateway = new StripePaymentAdapter(stripeClient);
CheckoutService checkoutService = new CheckoutService(gateway);
~~~

Trong mã nguồn, CheckoutService phụ thuộc tĩnh vào interface PaymentGateway. Trong lần chạy production này, đối tượng thực tế được gọi là StripePaymentAdapter. Trong bài kiểm thử, ứng dụng có thể truyền RecordingPaymentGateway. Như vậy, một hợp đồng tĩnh có thể được hiện thực bởi những đối tượng runtime khác nhau.

Phụ thuộc lúc chạy cũng xuất hiện giữa các tiến trình hoặc dịch vụ:

~~~mermaid
flowchart LR
    A[Checkout Service] -->|HTTP request| B[Payment Service]
    A -->|SQL query| C[(Order Database)]
    A -->|publish event| D[Message Broker]
~~~

Sơ đồ này thể hiện các cộng tác khi luồng checkout thực thi. Dịch vụ có thể biên dịch thành công nhưng vẫn không hoàn thành công việc nếu Payment Service không sẵn sàng, thông tin xác thực hết hạn, cơ sở dữ liệu không truy cập được hoặc broker không nhận thông điệp.

### Những dạng phụ thuộc lúc chạy thường gặp

| Dạng phụ thuộc | Ví dụ | Vấn đề cần quản lý |
| --- | --- | --- |
| Đối tượng trong bộ nhớ | Service gọi Repository được inject | Vòng đời, trạng thái dùng chung, cấu hình object graph |
| Dịch vụ qua mạng | Gọi Payment API hoặc Identity Service | Timeout, retry, xác thực, lỗi mạng và phiên bản API |
| Tài nguyên lưu trữ | Đọc database, file hoặc object storage | Kết nối, transaction, quyền truy cập và tính sẵn sàng |
| Giao tiếp bất đồng bộ | Gửi event qua message broker | Thứ tự, giao nhận lặp, xử lý lỗi và tính nhất quán |
| Phụ thuộc được nạp động | Plugin hoặc implementation được tìm qua cấu hình | Khả năng tương thích, cấu hình và lỗi khi không tìm thấy |

### Dependency Injection giúp kiểm soát điều gì?

Dependency Injection (DI) đưa đối tượng cần thiết từ bên ngoài vào thành phần sử dụng. Nhờ đó, nơi tạo và cấu hình object graph được tập trung hơn; thành phần không tự tìm hoặc tự khởi tạo mọi dịch vụ mà nó cần.

DI giúp kiểm soát **cách cung cấp phụ thuộc**, nhưng không tự làm cho mọi phụ thuộc lúc chạy an toàn. Ứng dụng vẫn cần quản lý timeout, retry, transaction, vòng đời kết nối, tính sẵn sàng và xử lý lỗi. Một service được inject có thể vẫn là một điểm lỗi runtime nếu hệ thống bên dưới không hoạt động.

Để kiểm thử, có thể truyền fake hoặc stub thay cho dịch vụ thật. Để triển khai, composition root hoặc container DI chọn adapter dựa trên cấu hình môi trường. Cách lắp ghép này cho phép thay implementation mà không sửa logic sử dụng, miễn là implementation mới đáp ứng hợp đồng.

## 3. Phụ thuộc nghiệp vụ: quan hệ về ý nghĩa và quy tắc

Phụ thuộc nghiệp vụ (business dependency) là sự dựa vào quy tắc, chính sách, khái niệm hoặc giả định nghiệp vụ của một miền. Quan hệ này có thể không thể hiện rõ qua import, kiểu dữ liệu hay lời gọi API. Một thành phần có thể giao tiếp kỹ thuật thành công nhưng vẫn cho kết quả sai nếu hai bên hiểu khác nhau về trạng thái, thứ tự hoặc ý nghĩa của dữ liệu.

Xét quy trình đặt hàng:

1. Hệ thống kiểm tra hàng tồn kho.
2. Hệ thống giữ chỗ số lượng hàng cần bán.
3. Hệ thống thực hiện thanh toán.
4. Khi thanh toán thành công, đơn hàng được xác nhận.
5. Nếu thanh toán thất bại, hệ thống giải phóng phần hàng đã giữ.

CheckoutService có thể gọi InventoryService và PaymentService bằng API hoàn toàn ổn định. Tuy nhiên, nó vẫn dựa vào một quy tắc nghiệp vụ quan trọng: số lượng hàng phải được giữ chỗ trước khi thanh toán, và giữ chỗ phải được giải phóng nếu giao dịch thất bại. Nếu InventoryService thay đổi ý nghĩa của trạng thái “reserved” mà CheckoutService không được cập nhật, tích hợp vẫn có thể trả HTTP 200 nhưng quy trình bán hàng trở nên sai.

Một số ví dụ khác về phụ thuộc nghiệp vụ:

- Dịch vụ hóa đơn giả định mọi đơn hàng đã được xác nhận trước khi phát hành hóa đơn.
- Báo cáo doanh thu coi “đã thanh toán” là giao dịch đã quyết toán, trong khi dịch vụ thanh toán chỉ dùng trạng thái “đã được cấp phép”.
- Dịch vụ vận chuyển giả định địa chỉ giao hàng đã được xác minh và chuẩn hóa.
- Hai hệ thống hiểu khác nhau về múi giờ, đơn vị tiền, cách làm tròn, thời điểm ghi nhận doanh thu hoặc cách tính ngày làm việc.
- Một quy trình yêu cầu thông báo chỉ được gửi sau khi giao dịch đã commit, nhưng bên gửi thông báo lại đọc dữ liệu chưa được commit.

Những ví dụ này cho thấy hợp đồng kỹ thuật cần mô tả đủ ngữ nghĩa. Một API chỉ khai báo tên trường, kiểu dữ liệu và mã HTTP có thể chưa nói rõ trạng thái đó đại diện cho điều gì, thời điểm nào có hiệu lực hoặc bên gọi được phép làm gì tiếp theo.

### Vì sao phụ thuộc nghiệp vụ dễ bị bỏ sót?

Phụ thuộc nghiệp vụ thường nằm trong tài liệu quy trình, quy ước giữa các nhóm, cách diễn giải dữ liệu hoặc những điều kiện được mã hóa rải rác. Chúng có thể tồn tại dù hai thành phần không import nhau và không gọi trực tiếp nhau.

Ví dụ, một dịch vụ báo cáo nhận event OrderPaid từ broker. Về mặt kỹ thuật, nó chỉ phụ thuộc vào schema của event và broker. Về mặt nghiệp vụ, nó còn phụ thuộc vào ý nghĩa của OrderPaid: event được phát khi thanh toán được cấp phép, khi tiền đã quyết toán hay khi đơn hàng được xác nhận? Nếu bên phát và bên nhận không thống nhất, dữ liệu báo cáo có thể sai dù message được gửi và nhận thành công.

Muốn giảm loại phụ thuộc này, nhóm phát triển cần làm rõ:

- Từ vựng miền: “đã đặt”, “đã giữ chỗ”, “đã thanh toán”, “đã hoàn tất” có ý nghĩa chính xác nào?
- Bất biến nghiệp vụ: điều kiện nào luôn phải đúng, ví dụ không xác nhận đơn hàng nếu thanh toán bị từ chối?
- Quyền sở hữu dữ liệu: thành phần nào là nguồn có thẩm quyền cho trạng thái hoặc chính sách?
- Vòng đời và thứ tự: sự kiện xảy ra khi nào, có thể đến trễ hoặc lặp không, và bên nhận phải xử lý ra sao?
- Hành vi khi lỗi: thao tác nào cần bù trừ, thử lại hoặc yêu cầu can thiệp?

Các hợp đồng có thể được thể hiện bằng kiểu dữ liệu miền, schema event có phiên bản, tài liệu API, quy tắc bất biến, kiểm thử hợp đồng và kiểm thử quy trình đầu cuối. Mục đích là làm cho ý nghĩa mà các bên cùng dựa vào trở nên rõ ràng và có thể kiểm chứng.

## 4. So sánh ba loại phụ thuộc

| Tiêu chí | Phụ thuộc tĩnh | Phụ thuộc lúc chạy | Phụ thuộc nghiệp vụ |
| --- | --- | --- | --- |
| Câu hỏi chính | Mã nguồn/build cần biết thành phần nào? | Khi thực thi cần đối tượng hoặc tài nguyên nào? | Hành vi dựa vào quy tắc hoặc giả định nào? |
| Thời điểm dễ nhận diện | Đọc mã, cấu hình build, đồ thị module | Khởi tạo và quan sát luồng chạy | Phân tích miền, quy trình và ngữ nghĩa dữ liệu |
| Dấu hiệu | Import, kiểu tham chiếu, package, thư viện | Gọi method, truy cập DB, HTTP, event, tài nguyên | Thứ tự nghiệp vụ, bất biến, trạng thái, quy ước miền |
| Rủi ro khi liên kết chặt | Thay đổi lan qua module, vòng phụ thuộc, build phức tạp | Khó thay môi trường, lỗi tích hợp, khó kiểm thử và vận hành | Sai quy trình, sai dữ liệu hoặc hiểu khác nhau về kết quả |
| Cách kiểm soát | Abstraction, module boundary, dependency rule | DI, adapter, timeout, retry, quan sát và kiểm thử tích hợp | Ngôn ngữ miền chung, hợp đồng ngữ nghĩa, ownership và kiểm thử quy trình |

Có thể hình dung một luồng đặt hàng qua ba lớp quan sát:

~~~mermaid
flowchart TB
    subgraph S["Phụ thuộc tĩnh"]
        S1[Checkout module] --> S2[PaymentGateway interface]
    end
    subgraph R["Phụ thuộc lúc chạy"]
        R1[CheckoutService instance] --> R2[Stripe adapter]
        R1 --> R3[Order repository]
    end
    subgraph B["Phụ thuộc nghiệp vụ"]
        B1[Giữ chỗ hàng] --> B2[Thanh toán]
        B2 --> B3[Xác nhận đơn]
        B2 -->|Thất bại| B4[Giải phóng hàng]
    end
~~~

Sơ đồ tách ba góc nhìn để phân tích; trong hệ thống thực, chúng liên kết với nhau. Hợp đồng PaymentGateway có thể xuất hiện trong đồ thị phụ thuộc tĩnh, adapter cụ thể được chọn lúc chạy, còn quy tắc khi nào được gọi charge và phải làm gì khi thất bại thuộc về nghiệp vụ.

## 5. Một ví dụ xuyên suốt: thay nhà cung cấp thanh toán

Giả sử một ứng dụng bán hàng đang sử dụng Stripe và muốn hỗ trợ thêm một nhà cung cấp thanh toán khác. Hãy phân tích thay đổi theo từng loại phụ thuộc.

**Ở góc nhìn tĩnh:** Nếu CheckoutService import Stripe SDK và sử dụng kiểu dữ liệu riêng của SDK, mã nghiệp vụ bị gắn với nhà cung cấp. Đưa PaymentGateway vào module nghiệp vụ giúp giữ quan hệ tĩnh ở mức hợp đồng. Mỗi adapter tích hợp tham chiếu SDK riêng của nó.

**Ở góc nhìn runtime:** Production cần chọn đúng adapter, cấu hình endpoint, thông tin xác thực và kết nối. Bài kiểm thử có thể dùng fake. Khi chuyển provider, cần kiểm tra timeout, retry, xử lý lỗi, idempotency và cách quản lý giao dịch ở adapter mới.

**Ở góc nhìn nghiệp vụ:** Hai nhà cung cấp có thể định nghĩa khác nhau về trạng thái pending, authorized, captured, refunded hoặc failed. Ứng dụng phải ánh xạ những trạng thái đó về mô hình miền nhất quán và quyết định rõ khi nào đơn hàng được coi là đã thanh toán. Nếu bỏ qua khác biệt ngữ nghĩa, thay adapter có thể làm thay đổi hành vi bán hàng dù interface không đổi.

Một hợp đồng minh họa có thể mô tả kết quả bằng kiểu dữ liệu của miền:

~~~java
public enum PaymentStatus {
    APPROVED,
    PENDING,
    REJECTED
}

public record PaymentResult(
        PaymentStatus status,
        String transactionId
) {}

public interface PaymentGateway {
    PaymentResult charge(Money amount, PaymentRequestId requestId);
}
~~~

Adapter của từng nhà cung cấp chịu trách nhiệm chuyển đổi phản hồi riêng về PaymentResult. Bên cạnh chữ ký phương thức, hợp đồng cần quy định rõ:

- APPROVED có nghĩa là tiền đã được quyết toán hay chỉ được cấp phép?
- PENDING được xử lý bằng polling, webhook hay một quy trình tiếp tục khác?
- REJECTED có thể thử lại không, và điều kiện nào cho phép thử lại?
- requestId có bảo đảm một yêu cầu lặp không tạo ra nhiều lần thu tiền không?
- transactionId đại diện cho giao dịch ở cấp nhà cung cấp hay mã giao dịch nội bộ?

Những câu hỏi này kết nối cả ba loại phụ thuộc. Interface và kiểu dữ liệu tạo cấu trúc tĩnh; adapter và client được sử dụng lúc chạy; ý nghĩa trạng thái, thử lại và xác nhận đơn hàng là quy tắc nghiệp vụ. Một thiết kế liên kết lỏng cần xử lý nhất quán cả ba.

## 6. Cách nhận diện phụ thuộc trong một hệ thống

Khi khảo sát một thành phần, có thể lần lượt thực hiện ba lượt kiểm tra.

### Lượt 1: đọc cấu trúc tĩnh

- Xem import, kiểu tham chiếu, kế thừa, constructor và package mà thành phần sử dụng.
- Xem file cấu hình build để nhận diện thư viện và module phụ thuộc.
- Tìm vòng phụ thuộc giữa package hoặc module.
- Xác định lớp nghiệp vụ có tham chiếu trực tiếp đến SDK, framework hoặc kiểu dữ liệu hạ tầng không.

Kết quả mong đợi là đồ thị cho biết module nào biết module nào, và những thay đổi mã nguồn có thể lan qua đâu.

### Lượt 2: quan sát lúc chạy

- Theo dõi object graph: ai tạo, ai sở hữu và ai truyền các dependency?
- Liệt kê các cuộc gọi đến database, API, broker, file system và dịch vụ bên ngoài.
- Xác định thứ tự gọi, timeout, retry, transaction và cách xử lý khi phụ thuộc không sẵn sàng.
- Chạy kiểm thử với fake để xác định thành phần nào có thể cô lập; chạy kiểm thử tích hợp để kiểm chứng adapter với hệ thống thật.

Kết quả mong đợi là sơ đồ cộng tác lúc chạy và danh sách các điểm có thể gây lỗi vận hành.

### Lượt 3: xác minh ngữ nghĩa nghiệp vụ

- Hỏi chủ sở hữu nghiệp vụ hoặc người hiểu miền về ý nghĩa trạng thái và dữ liệu.
- Viết ra các bất biến và điều kiện trước/sau của quy trình.
- Kiểm tra event, API và tài liệu tích hợp có định nghĩa rõ thời điểm, thứ tự và ý nghĩa hay không.
- Xác định thành phần sở hữu chính sách và dữ liệu; tìm các giả định đang được lặp lại ở nhiều nơi.
- Bổ sung kiểm thử hợp đồng hoặc kiểm thử quy trình cho các quy tắc quan trọng.

Kết quả mong đợi là các quy tắc và giả định được ghi nhận rõ, có chủ sở hữu và có cách kiểm chứng.

## 7. Chọn cách giảm liên kết phù hợp

Không nên áp dụng cùng một kỹ thuật cho mọi loại phụ thuộc:

| Vấn đề nhận diện | Hướng xử lý phù hợp |
| --- | --- |
| Module nghiệp vụ tham chiếu lớp SDK cụ thể | Đưa hợp đồng phù hợp về phía bên sử dụng; đặt adapter ở ranh giới tích hợp |
| Thành phần tự tạo hoặc tự tìm nhiều dịch vụ | Dùng constructor injection và tập trung lắp ghép tại composition root |
| Gọi dịch vụ ngoài nhưng không có timeout hoặc xử lý lỗi | Xác định chính sách timeout, retry, circuit breaker và quan sát phù hợp với nghiệp vụ |
| Hai bên hiểu khác nhau về trạng thái hoặc đơn vị dữ liệu | Chuẩn hóa ngôn ngữ miền, kiểu dữ liệu và hợp đồng ngữ nghĩa |
| Một quy trình phụ thuộc vào thứ tự nhiều thao tác | Mô hình hóa workflow, transaction hoặc cơ chế bù trừ rõ ràng |
| Nhiều thành phần cùng sở hữu một quy tắc | Xác định nguồn có thẩm quyền và phân định trách nhiệm chính sách |

Các kỹ thuật này bổ sung cho nhau. Interface không tự giải quyết khác biệt ngữ nghĩa; DI không tự xử lý lỗi mạng; tài liệu nghiệp vụ không tự loại bỏ import phụ thuộc sai chiều. Cần chọn biện pháp dựa trên loại phụ thuộc thực sự đang gây tác động dây chuyền.

Một số dấu hiệu cho thấy thiết kế đang được cải thiện:

- Thay đổi SDK chỉ ảnh hưởng adapter và kiểm thử tích hợp liên quan.
- Có thể thay implementation trong bài kiểm thử mà không cần dựng toàn bộ hệ thống.
- Các điểm gọi dịch vụ bên ngoài có hành vi lỗi và thời gian chờ được xác định.
- Trạng thái và sự kiện nghiệp vụ có ý nghĩa thống nhất giữa bên phát và bên nhận.
- Một thay đổi quy tắc có chủ sở hữu rõ ràng và các kiểm thử liên quan phát hiện được hành vi sai.

## 8. Những nhầm lẫn thường gặp

**Cho rằng chỉ cần interface là đã liên kết lỏng.** Interface có thể giảm tham chiếu đến lớp cụ thể, nhưng nếu interface phơi bày kiểu dữ liệu riêng của SDK hoặc chứa quá nhiều thao tác không liên quan, phụ thuộc vẫn lan qua ranh giới. Hợp đồng cần phản ánh nhu cầu thực của bên sử dụng.

**Cho rằng DI loại bỏ phụ thuộc.** DI làm rõ và chuyển việc cung cấp đối tượng ra bên ngoài. Thành phần vẫn cần các dịch vụ đó để thực hiện công việc; chúng chỉ được cung cấp theo cách có thể kiểm soát hơn.

**Cho rằng không có import thì không có phụ thuộc.** Hai dịch vụ có thể không chia sẻ mã nguồn nhưng vẫn phụ thuộc vào schema event, thứ tự sự kiện, ý nghĩa trạng thái hoặc quy trình phối hợp. Đây có thể là phụ thuộc runtime và nghiệp vụ rất mạnh.

**Cho rằng API trả về thành công đồng nghĩa nghiệp vụ đã thành công.** HTTP 200 hoặc message được nhận chỉ chứng minh một phần giao tiếp kỹ thuật. Cần kiểm tra kết quả có đáp ứng quy tắc miền và trạng thái cuối cùng mà quy trình mong đợi hay không.

**Cho rằng mọi phụ thuộc đều phải được trừu tượng hóa.** Một abstraction không có nhu cầu thay đổi hoặc không có nhiều cách triển khai có thể tạo thêm độ phức tạp. Ưu tiên các ranh giới có biến động, chi phí thay đổi cao hoặc cần kiểm thử độc lập.

## 9. Kết luận

Phụ thuộc tĩnh cho biết mã nguồn và cấu trúc build biết đến thành phần nào; phụ thuộc lúc chạy cho biết chương trình cần cộng tác với đối tượng, dịch vụ và tài nguyên nào; phụ thuộc nghiệp vụ cho biết hành vi dựa trên những quy tắc và giả định miền nào. Ba góc nhìn này bổ sung cho nhau và thường cùng xuất hiện trong một luồng xử lý.

Khi thiết kế liên kết lỏng, hãy hướng phụ thuộc tĩnh về abstraction ổn định, cung cấp và quản lý phụ thuộc runtime một cách tường minh, đồng thời diễn đạt rõ ngữ nghĩa và bất biến nghiệp vụ giữa các thành phần. Làm được điều đó giúp thay đổi triển khai ít lan rộng, tích hợp dễ kiểm thử hơn và hành vi toàn hệ thống vẫn nhất quán khi các thành phần tiến hóa.
