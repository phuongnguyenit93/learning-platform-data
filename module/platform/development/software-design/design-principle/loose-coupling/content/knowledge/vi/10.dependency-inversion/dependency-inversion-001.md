# Vấn đề khi chính sách cấp cao phụ thuộc triển khai cấp thấp

Trong một hệ thống phần mềm, chính sách nghiệp vụ mô tả điều hệ thống cần làm và những quy tắc phải được giữ đúng. Các chi tiết triển khai như cơ sở dữ liệu, thư viện thanh toán, framework web hoặc bộ gửi email cung cấp cách thực hiện những công việc cụ thể. Khi chính sách cấp cao phụ thuộc trực tiếp vào các lớp triển khai cấp thấp, thay đổi kỹ thuật có thể lan vào logic nghiệp vụ và buộc nhiều phần của hệ thống thay đổi cùng nhau.

Đây là một nguồn gây liên kết chặt. Module nghiệp vụ phải biết công nghệ được sử dụng, cách khởi tạo đối tượng, kiểu dữ liệu riêng của thư viện và cả những lỗi do hạ tầng phát sinh. Vì vậy, một thay đổi ở database hoặc nhà cung cấp có thể ảnh hưởng đến quy trình nghiệp vụ dù yêu cầu nghiệp vụ không đổi.

Nguyên tắc Dependency Inversion giải quyết vấn đề bằng cách tổ chức phụ thuộc quanh abstraction phù hợp. Để hiểu vì sao cần nguyên tắc này, trước hết cần nhận diện những khó khăn xuất hiện khi chính sách cấp cao phụ thuộc vào triển khai cấp thấp.

Sau bài học, người học có thể phân biệt chính sách cấp cao với chi tiết triển khai cấp thấp, nhận diện phụ thuộc trực tiếp vào lớp cụ thể, phân tích tác động dây chuyền của thay đổi kỹ thuật và giải thích vì sao kiểu phụ thuộc đó làm giảm khả năng kiểm thử, bảo trì và thay thế implementation.

## 1. Chính sách cấp cao và triển khai cấp thấp

**Chính sách cấp cao** (*high-level policy*) chứa quy tắc và quyết định nghiệp vụ quan trọng của ứng dụng. Nó mô tả mục tiêu và trình tự xử lý theo ngôn ngữ nghiệp vụ, chẳng hạn:

- Xác định đơn hàng có đủ điều kiện được xác nhận hay không.
- Tính số tiền khách hàng cần thanh toán.
- Quyết định một yêu cầu hoàn tiền có hợp lệ không.
- Áp dụng giới hạn tín dụng hoặc quy tắc phê duyệt.
- Xác định trạng thái tiếp theo của một quy trình.

**Triển khai cấp thấp** (*low-level implementation/detail*) cung cấp cơ chế kỹ thuật để chính sách thực hiện công việc:

- Lưu và truy vấn dữ liệu bằng PostgreSQL, MySQL hoặc một hệ quản trị khác.
- Gọi API của nhà cung cấp thanh toán.
- Gửi email qua SMTP hoặc dịch vụ thông báo.
- Đọc tệp, ghi object storage hoặc gửi message vào broker.
- Dùng framework, thư viện và giao thức cụ thể.

Hai loại thành phần cần cộng tác, nhưng chúng có lý do thay đổi khác nhau. Chính sách thay đổi khi quy tắc nghiệp vụ thay đổi; implementation thay đổi khi công nghệ, nhà cung cấp, cấu hình hoặc yêu cầu vận hành thay đổi. Nếu chính sách phụ thuộc trực tiếp vào chi tiết triển khai, hai loại thay đổi bị khóa vào nhau.

## 2. Phụ thuộc trực tiếp vào lớp cụ thể

Xét một quy trình xác nhận đơn hàng. Chính sách cần kiểm tra đơn hàng, thu tiền và lưu kết quả. Một cách triển khai ban đầu có thể viết tất cả trong cùng service:

```java
class ConfirmOrderService {
    private final MySqlOrderRepository orders;
    private final StripePaymentClient payments;

    ConfirmOrderService(
        MySqlOrderRepository orders,
        StripePaymentClient payments
    ) {
        this.orders = orders;
        this.payments = payments;
    }

    void confirm(String orderId) {
        OrderRow order = orders.findById(orderId);
        if (order == null || !order.isReadyToConfirm()) {
            throw new IllegalStateException("Đơn hàng chưa hợp lệ");
        }

        StripeChargeResponse charge = payments.charge(
            order.customerToken(), order.totalInCents()
        );

        if (!charge.isSuccessful()) {
            throw new IllegalStateException("Thanh toán thất bại");
        }

        order.markConfirmed(charge.transactionId());
        orders.update(order);
    }
}
```

`ConfirmOrderService` vừa chứa quy tắc xác nhận đơn hàng, vừa biết `MySqlOrderRepository`, `OrderRow`, `StripePaymentClient` và `StripeChargeResponse`. Chính sách nghiệp vụ phải biết cách đọc dữ liệu từ MySQL và cách gọi một nhà cung cấp thanh toán cụ thể. Dù implementation được truyền qua constructor, lớp vẫn phụ thuộc vào các kiểu cụ thể; Dependency Injection đơn thuần chưa đảo ngược chiều phụ thuộc.

Nếu lớp tự tạo repository và client bên trong, việc lựa chọn công nghệ, cấu hình kết nối và khởi tạo hạ tầng còn bị trộn vào logic xác nhận đơn hàng. Dù được khởi tạo ở bên ngoài, các kiểu cụ thể vẫn làm cho chính sách gắn với implementation. Muốn thay implementation hoặc kiểm thử service, người phát triển phải xử lý những phụ thuộc cụ thể này.

## 3. Hướng phụ thuộc khiến thay đổi lan truyền

Trong ví dụ trên, quan hệ phụ thuộc lúc biên dịch có thể hình dung như sau:

```mermaid
flowchart LR
    Policy[ConfirmOrderService\nChính sách nghiệp vụ]
    MySQL[MySqlOrderRepository\nChi tiết lưu trữ]
    Stripe[StripePaymentClient\nChi tiết thanh toán]
    Policy --> MySQL
    Policy --> Stripe
```

Mũi tên biểu thị `ConfirmOrderService` biết và sử dụng trực tiếp các lớp cụ thể. Khi một chi tiết thay đổi, mã nguồn chính sách có thể phải thay đổi theo.

Ví dụ:

- Chuyển từ MySQL sang PostgreSQL có thể yêu cầu đổi repository, kiểu bản ghi và cách xử lý lỗi truy vấn.
- Đổi nhà cung cấp thanh toán có thể yêu cầu đổi request, response, mã trạng thái và exception.
- Thay đổi framework persistence có thể làm thay đổi cách tải entity hoặc quản lý transaction.
- Thêm cơ chế thanh toán bất đồng bộ có thể buộc quy trình nghiệp vụ biết chi tiết callback hoặc message của nhà cung cấp.

Trong mỗi trường hợp, yêu cầu nghiệp vụ “xác nhận đơn hàng hợp lệ và thu tiền” có thể vẫn giữ nguyên. Tuy nhiên, do chính sách phụ thuộc vào implementation, thay đổi kỹ thuật lại buộc chính sách phải sửa.

## 4. Những vấn đề phát sinh

### 4.1. Thay đổi kỹ thuật gây tác động dây chuyền

Khi lớp nghiệp vụ import trực tiếp kiểu của database hoặc SDK, thay đổi ở thư viện có thể lan đến các lớp nghiệp vụ và consumer của chúng. Nếu nhiều use case cùng dùng kiểu triển khai đó, phạm vi thay đổi còn rộng hơn.

Một thay đổi schema có thể khiến repository trả về kiểu khác; service nghiệp vụ phải sửa cách đọc dữ liệu; controller hoặc module khác lại phải sửa theo kiểu mới. Thay đổi vốn thuộc một adapter hoặc một công nghệ có thể biến thành thay đổi trên nhiều tầng.

### 4.2. Khó thay thế công nghệ và nhà cung cấp

Nếu logic nghiệp vụ biết trực tiếp API của Stripe, chuyển sang nhà cung cấp khác không chỉ là thay client. Các lớp nghiệp vụ có thể phải hiểu mô hình thanh toán mới, chuyển đổi trạng thái và xử lý lỗi mới.

Tương tự, nếu quy trình nghiệp vụ phụ thuộc vào entity hoặc API của một ORM, việc thay ORM hoặc cấu trúc lưu trữ có thể đòi hỏi sửa nhiều use case. Chi phí thay thế tăng vì chi tiết kỹ thuật đã trở thành một phần của mô hình nghiệp vụ.

### 4.3. Kiểm thử nghiệp vụ cần hạ tầng thật

Một service tự tạo `MySqlOrderRepository` và `StripePaymentClient` khó thay bằng fake hoặc stub. Unit test có thể phải khởi động database, cấu hình credential, kết nối mạng hoặc gọi sandbox của nhà cung cấp.

Điều này làm kiểm thử chậm, khó chạy lặp lại và dễ thất bại do môi trường. Một lỗi kết nối hoặc giới hạn dịch vụ bên ngoài có thể khiến bài kiểm thử quy tắc nghiệp vụ thất bại dù logic cần kiểm tra không thay đổi.

### 4.4. Khó kiểm soát lỗi và ngữ nghĩa

SDK cấp thấp thường có exception, mã trạng thái và kiểu phản hồi riêng. Nếu chính sách nghiệp vụ xử lý trực tiếp các chi tiết này, nó có thể bị trộn với cách một nhà cung cấp biểu diễn timeout, từ chối hoặc lỗi kết nối.

Chính sách nên làm việc với ý nghĩa cần thiết cho nghiệp vụ, chẳng hạn “thanh toán được chấp nhận”, “bị từ chối” hoặc “kết quả chưa xác định”. Việc ánh xạ từ lỗi kỹ thuật sang kết quả có ý nghĩa nên được xử lý tại ranh giới triển khai.

### 4.5. Khó hiểu và khó bảo trì mã nguồn

Một lớp chính sách vừa điều phối nghiệp vụ, vừa tạo kết nối database, dựng request HTTP và chuyển đổi response có quá nhiều lý do thay đổi. Người đọc phải hiểu cả nghiệp vụ lẫn công nghệ để nắm được một quy trình.

Khi trách nhiệm bị trộn, thay đổi nhỏ dễ tạo tác dụng phụ và review khó xác định phần nào thực sự chịu trách nhiệm cho hành vi.

## 5. Ví dụ tác động khi thay nhà cung cấp

Giả sử chính sách hoàn tiền trực tiếp phụ thuộc vào SDK thanh toán:

```java
class RefundService {
    private final AcmePayClient client;

    RefundService(AcmePayClient client) {
        this.client = client;
    }

    void refund(String paymentReference, long amount) {
        AcmeRefundResult result = client.refund(
            paymentReference,
            amount,
            AcmeRefundMode.IMMEDIATE
        );

        if (result.status() == AcmeRefundStatus.ACCEPTED) {
            // Cập nhật trạng thái nghiệp vụ...
        } else if (result.status() == AcmeRefundStatus.PENDING_REVIEW) {
            // Chờ xử lý...
        } else {
            throw new AcmePayException(result.errorCode());
        }
    }
}
```

Khi chuyển sang nhà cung cấp khác, `RefundService` có thể phải đổi:

- Tên và cấu trúc request.
- Kiểu response và mã trạng thái.
- Cách biểu diễn hoàn tiền ngay hoặc chờ duyệt.
- Exception và quy tắc retry.
- Cách lấy mã giao dịch và thông tin đối soát.

Nếu chính sách hoàn tiền chỉ cần biết kết quả theo ngôn ngữ nghiệp vụ, việc phụ thuộc vào toàn bộ mô hình `AcmePay` là không cần thiết. Sự phụ thuộc đó khiến thay đổi nhà cung cấp tác động trực tiếp đến quy tắc cấp cao.

## 6. Phân biệt phụ thuộc mã nguồn và chiều gọi lúc chạy

Một điểm dễ nhầm là chiều phụ thuộc trong mã nguồn không nhất thiết phải giống chiều gọi lúc chạy.

Ví dụ, một quy trình nghiệp vụ có thể gọi một cổng `PaymentPort`; implementation của cổng gọi SDK nhà cung cấp. Lúc chạy, chính sách gọi adapter và adapter gọi SDK. Nhưng về cấu trúc mã nguồn, chính sách chỉ cần biết hợp đồng `PaymentPort`, còn adapter biết cả hợp đồng lẫn SDK.

Điều cần quan tâm trong bài học này là **chính sách cấp cao phụ thuộc vào kiểu và quyết định cụ thể nào**. Nếu nó import lớp của SDK hoặc ORM, phụ thuộc mã nguồn đã đi vào chi tiết triển khai. Nếu nó chỉ biết một abstraction phản ánh nhu cầu nghiệp vụ, implementation có thể thay đổi phía sau abstraction.

Không nên kết luận rằng mọi lời gọi đến hạ tầng đều sai. Một hệ thống cần lưu dữ liệu hoặc gọi dịch vụ bên ngoài. Vấn đề là logic chính sách bị buộc phải biết cách hạ tầng thực hiện công việc đó.

## 7. Dấu hiệu nhận biết phụ thuộc cấp cao vào cấp thấp

Khi rà soát mã nguồn, hãy tìm những dấu hiệu sau:

| Dấu hiệu | Ví dụ | Rủi ro |
|---|---|---|
| Service nghiệp vụ khởi tạo lớp hạ tầng | `new MySqlOrderRepository(...)` | Chính sách tự chọn và gắn với implementation |
| Kiểu SDK xuất hiện trong chữ ký nghiệp vụ | `StripeChargeResponse` là kiểu trả về của use case | Nhà cung cấp trở thành một phần hợp đồng nội bộ |
| Entity ORM lan ra ngoài module dữ liệu | Controller hoặc service khác nhận `OrderEntity` | Schema và vòng đời ORM lan qua ranh giới |
| Chính sách xử lý exception kỹ thuật | Bắt `VendorTimeoutException` trong logic nghiệp vụ | Quy tắc nghiệp vụ phụ thuộc cách nhà cung cấp báo lỗi |
| Unit test cần database hoặc mạng | Test use case phải chạy MySQL và sandbox | Khó kiểm thử độc lập và lặp lại |
| Thay implementation buộc sửa chính sách | Đổi SDK làm thay đổi nhiều service | Ranh giới abstraction chưa phù hợp |

Không phải cứ có import thư viện là phụ thuộc xấu. Một thư viện chuẩn hoặc kiểu dữ liệu phổ thông có thể là dependency hợp lý. Hãy tập trung vào các chi tiết có khả năng thay đổi độc lập với chính sách và đang khiến consumer phải biết quá nhiều.

## 8. Phạm vi thay đổi và chi phí phối hợp

Phụ thuộc trực tiếp thường tạo ra một chuỗi công việc:

1. Thay đổi công nghệ hoặc nhà cung cấp.
2. Cập nhật kiểu dữ liệu, API hoặc cấu hình của implementation.
3. Sửa các service nghiệp vụ đang dùng kiểu cụ thể.
4. Sửa controller, module hoặc consumer phụ thuộc vào chữ ký đã thay đổi.
5. Cập nhật nhiều unit test và integration test.
6. Phối hợp build, phát hành và xử lý lỗi trên nhiều thành phần.

Phạm vi thay đổi càng rộng, càng khó cô lập lỗi và xác định trách nhiệm. Một module kỹ thuật có nhiều consumer có thể trở thành điểm tập trung phụ thuộc; nếu chính sách nghiệp vụ còn phụ thuộc trực tiếp vào nó, thay đổi kỹ thuật dễ gây tác động trên nhiều luồng nghiệp vụ.

## 9. Hướng giải quyết: để chính sách phụ thuộc vào điều nó cần

Khi phát hiện vấn đề, bước đầu tiên là xác định nhu cầu mà chính sách thực sự cần từ implementation. Ví dụ, `RefundService` cần yêu cầu hoàn tiền và biết kết quả nghiệp vụ. Nó không cần biết SDK nào đang được dùng.

Một abstraction có thể mô tả nhu cầu đó:

```java
record RefundRequest(String paymentReference, long amountInCents) {}

enum RefundOutcome {
    ACCEPTED,
    PENDING,
    REJECTED
}

interface RefundPort {
    RefundOutcome refund(RefundRequest request);
}
```

Chính sách nghiệp vụ làm việc với hợp đồng:

```java
class RefundService {
    private final RefundPort refunds;

    RefundService(RefundPort refunds) {
        this.refunds = refunds;
    }

    void refund(String paymentReference, long amountInCents) {
        RefundOutcome outcome = refunds.refund(
            new RefundRequest(paymentReference, amountInCents)
        );

        switch (outcome) {
            case ACCEPTED -> markRefunded(paymentReference);
            case PENDING -> markRefundPending(paymentReference);
            case REJECTED -> throw new IllegalStateException(
                "Yêu cầu hoàn tiền bị từ chối"
            );
        }
    }

    private void markRefunded(String reference) {
        // Cập nhật trạng thái nghiệp vụ...
    }

    private void markRefundPending(String reference) {
        // Chờ kết quả xử lý...
    }
}
```

Adapter phía ngoài chuyển đổi hợp đồng này sang SDK của nhà cung cấp. Nếu thay SDK, adapter có thể thay đổi mà `RefundService` vẫn làm việc với `RefundPort`.

Đây là hướng tổ chức mà Dependency Inversion diễn đạt: module cấp cao và module cấp thấp cùng phụ thuộc vào abstraction phù hợp; chi tiết triển khai phụ thuộc vào abstraction thay vì buộc abstraction phụ thuộc vào chi tiết.

## 10. Vai trò của Dependency Injection

Khi chính sách không tự tạo implementation cụ thể, một thành phần ở rìa ứng dụng có thể lắp ráp các đối tượng và cung cấp dependency phù hợp. Cách cung cấp dependency từ bên ngoài này gọi là **Dependency Injection**.

Ví dụ, composition root có thể tạo `VendorRefundAdapter` rồi truyền vào `RefundService` qua constructor. Trong kiểm thử, có thể truyền một fake `RefundPort` để mô phỏng kết quả hoàn tiền.

Dependency Injection giúp tách việc lựa chọn implementation khỏi logic nghiệp vụ. Tuy nhiên, chỉ truyền một lớp cụ thể qua constructor chưa giải quyết triệt để vấn đề nếu chính sách vẫn phụ thuộc vào kiểu riêng của lớp đó. Cần có abstraction phù hợp và giữ hợp đồng không làm lộ chi tiết triển khai.

## 11. Kiểm thử chính sách mà không cần triển khai thật

Khi chính sách phụ thuộc vào abstraction, có thể kiểm thử nó bằng fake hoặc stub:

```java
class FakeRefundPort implements RefundPort {
    private final RefundOutcome nextOutcome;

    FakeRefundPort(RefundOutcome nextOutcome) {
        this.nextOutcome = nextOutcome;
    }

    @Override
    public RefundOutcome refund(RefundRequest request) {
        return nextOutcome;
    }
}
```

Kiểm thử `RefundService` có thể lần lượt cung cấp kết quả `ACCEPTED`, `PENDING` và `REJECTED`, rồi xác minh trạng thái nghiệp vụ tương ứng. Bài kiểm thử không cần gọi nhà cung cấp thanh toán hoặc kết nối mạng.

Implementation thật vẫn cần kiểm thử riêng:

- Unit test cho adapter để xác minh ánh xạ request, response và lỗi.
- Contract test để xác minh adapter đáp ứng `RefundPort`.
- Integration test với sandbox hoặc môi trường thử nghiệm của nhà cung cấp để xác minh giao tiếp thực tế.

Phân chia như vậy giúp kiểm thử chính sách nhanh và ổn định, đồng thời vẫn kiểm tra được rủi ro ở hạ tầng.

## 12. Không phải mọi dependency cấp thấp đều cần abstraction

Tạo abstraction cho mọi lớp có thể làm hệ thống phức tạp hơn mà không giảm được phụ thuộc đáng kể. Một lớp tiện ích thuần túy, ổn định hoặc một kiểu giá trị nhỏ có thể được sử dụng trực tiếp nếu nó không làm chính sách bị khóa vào quyết định triển khai dễ thay đổi.

Hãy cân nhắc abstraction khi:

- Implementation có khả năng được thay thế do công nghệ, nhà cung cấp hoặc môi trường.
- Chính sách nghiệp vụ cần được kiểm thử độc lập với hạ tầng.
- Nhiều implementation có thể đáp ứng cùng một nhu cầu.
- Kiểu hoặc lỗi của implementation đang rò qua ranh giới nghiệp vụ.
- Một thay đổi kỹ thuật thường xuyên buộc các module cấp cao sửa theo.

Abstraction cần diễn đạt nhu cầu của chính sách, không chỉ đổi tên lớp cụ thể. Nếu `RefundPort` công khai toàn bộ kiểu request và exception của SDK, sự phụ thuộc vẫn còn dù đã có interface.

## 13. Quy trình phân tích một phụ thuộc

Khi một module nghiệp vụ phụ thuộc vào triển khai cấp thấp, hãy thực hiện theo trình tự:

1. **Xác định chính sách cấp cao.** Ghi rõ quy tắc và mục tiêu nghiệp vụ mà lớp đang thực hiện.
2. **Liệt kê dependency cụ thể.** Tìm repository, SDK, ORM entity, client, framework và exception được sử dụng.
3. **Xác định nhu cầu thực.** Chính sách cần thao tác, dữ liệu, kết quả và bảo đảm nào từ mỗi dependency?
4. **Tách quyết định triển khai.** Xác định phần nào thuộc database, nhà cung cấp hoặc framework và có thể thay đổi độc lập.
5. **Đề xuất abstraction phù hợp.** Đặt hợp đồng theo ngôn ngữ nghiệp vụ và chỉ công khai điều consumer cần.
6. **Đưa việc khởi tạo ra rìa ứng dụng.** Cung cấp implementation qua Dependency Injection.
7. **Kiểm thử hai phía.** Kiểm thử chính sách bằng fake và kiểm thử adapter với hợp đồng cùng hạ tầng phù hợp.
8. **Đánh giá tác động thay đổi.** Thử thay implementation hoặc kiểu dữ liệu bên ngoài và xác nhận chính sách không cần sửa nếu hợp đồng không đổi.

## 14. Checklist tự đánh giá

- Chính sách cấp cao có import trực tiếp lớp database, SDK hoặc framework không?
- Chính sách có tự khởi tạo client hoặc repository cụ thể không?
- Kiểu dữ liệu và exception của hạ tầng có xuất hiện trong hợp đồng nghiệp vụ không?
- Một thay đổi kỹ thuật có buộc sửa logic nghiệp vụ dù quy tắc không đổi không?
- Có thể kiểm thử chính sách mà không kết nối database hoặc mạng không?
- Abstraction có mô tả đúng nhu cầu của chính sách không?
- Implementation có thể được thay qua Dependency Injection mà không sửa consumer không?
- Adapter có chịu trách nhiệm chuyển đổi kiểu và lỗi kỹ thuật sang hợp đồng phù hợp không?

Nếu nhiều câu trả lời cho thấy chính sách phải biết chi tiết triển khai, hãy xem lại chiều phụ thuộc và ranh giới hợp đồng trước khi tiếp tục mở rộng hệ thống.

## Kết luận

Khi chính sách cấp cao phụ thuộc trực tiếp vào triển khai cấp thấp, thay đổi công nghệ có thể lan vào logic nghiệp vụ, làm khó thay thế implementation, tăng chi phí kiểm thử và mở rộng phạm vi bảo trì. Việc khởi tạo hạ tầng bên trong chính sách và để kiểu dữ liệu hoặc lỗi của nhà cung cấp xuất hiện trong hợp đồng làm phụ thuộc càng chặt. Nhận diện và tách những quyết định dễ thay đổi khỏi chính sách là bước đầu để áp dụng Dependency Inversion, đưa abstraction vào đúng ranh giới và cung cấp implementation qua Dependency Injection. Nhờ đó, quy tắc nghiệp vụ có thể ổn định hơn khi công nghệ bên dưới thay đổi.
