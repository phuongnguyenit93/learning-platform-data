# Mô tả dấu hiệu bằng bằng chứng thay vì phán xét phong cách cá nhân

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết nhận xét code review dựa trên hành vi quan sát được, đường đi dữ liệu, dependency, test và lịch sử thay đổi.
- Phân biệt **sự kiện**, **diễn giải**, **tác động có thể xảy ra** và **đề xuất** để người đọc kiểm tra từng phần.
- Mô tả code smell bằng ví dụ cụ thể thay vì dùng các nhãn như “code xấu”, “viết dở” hoặc “không clean”.
- Phân biệt lỗi đã tái hiện với rủi ro tiềm tàng và giả thuyết cần xác minh.
- Đặt câu hỏi làm rõ trước khi kết luận rằng một method, class hoặc module có trách nhiệm sai.
- Chỉ ra bằng chứng phản chứng và bối cảnh có thể làm cho một cấu trúc trở nên hợp lý.
- Đưa ra yêu cầu review có phạm vi nhỏ, tiêu chí kiểm chứng và lý do kỹ thuật rõ.
- Phản hồi bất đồng bằng cách cùng kiểm tra contract, caller, test và dữ liệu thay vì tranh luận về sở thích.
- Chọn mức độ nhận xét phù hợp: blocker, cần sửa trước khi merge, đề nghị cải thiện hoặc ghi nhận để theo dõi.
- Ghi lại quyết định và trade-off đủ rõ để người bảo trì sau này hiểu vì sao nhóm giữ hoặc thay đổi thiết kế.

## 1. Vì sao review cần bằng chứng?

Code smell là dấu hiệu cho thấy cấu trúc code có thể gây khó khăn khi hiểu, kiểm thử hoặc thay đổi. Một smell không tự động chứng minh có bug, cũng không có nghĩa người viết code đã làm sai.

Trong review, câu như “method này quá xấu” không giúp tác giả biết điều gì đang xảy ra, cũng không giúp reviewer khác xác minh nhận xét. Câu như “method này vừa tính phí, ghi invoice và gửi email; test tính phí hiện phải khởi tạo email adapter” mô tả một tình huống có thể kiểm tra.

**Một nhận xét hữu ích mô tả điều có thể quan sát, giải thích rủi ro liên quan và đề xuất cách xác minh.**

Review dựa trên bằng chứng giúp:

- Tập trung vào hành vi và rủi ro của phần mềm.
- Tránh biến khác biệt phong cách cá nhân thành quy tắc bắt buộc.
- Giúp tác giả hiểu vì sao một thay đổi cần thiết.
- Giúp người khác có thể tái hiện hoặc bác bỏ nhận xét.
- Giảm tranh luận vòng quanh từ ngữ như “clean”, “elegant” hay “best practice”.
- Giữ được các ngoại lệ hợp lý khi bối cảnh nghiệp vụ hoặc kiến trúc yêu cầu.
- Tạo lịch sử quyết định có thể dùng lại khi code được thay đổi lần sau.

Một reviewer có thể đúng về cảm giác rằng code khó hiểu, nhưng nếu không chỉ ra vị trí, đường đi dữ liệu hoặc tác động, nhận xét vẫn khó hành động. Ngược lại, một nhận xét ngắn có thể rất mạnh nếu nó trỏ tới một nhánh cụ thể, một test thất bại hoặc một dependency không mong muốn.

## 2. Bốn lớp của một nhận xét kỹ thuật

Một review comment có thể được tách thành bốn lớp:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Sự kiện (fact)** | Điều gì đang có trong diff/code/test? | Method gọi repository và email sender trong cùng luồng |
| **Diễn giải (interpretation)** | Điều đó có thể nói lên điều gì? | Hai trách nhiệm có thể đang bị ghép chặt |
| **Tác động (impact)** | Rủi ro hoặc chi phí cụ thể là gì? | Test tính phí phải dựng email adapter; lỗi gửi mail có thể làm test tính phí fail |
| **Đề xuất/xác minh (request)** | Cần làm gì hoặc kiểm tra gì tiếp? | Có thể tách phép tính thuần và kiểm tra payment/email ở boundary riêng không? |

Không phải comment nào cũng cần đủ bốn câu. Với lỗi rõ ràng, có thể nêu trực tiếp reproduction và yêu cầu sửa. Với nghi vấn thiết kế, nên giữ rõ ranh giới giữa điều quan sát được và giả thuyết.

### 2.1. Ví dụ: từ phán xét sang bằng chứng

**Nhận xét không hữu ích**

> Class này quá tệ và vi phạm SOLID. Hãy clean code.

Vấn đề:

- Không chỉ ra method hoặc hành vi cụ thể.
- Không nêu nguyên tắc SOLID nào và vì sao.
- Không mô tả tác động.
- Không cho biết tiêu chí hoàn tất.
- Dễ khiến tác giả cảm thấy bị đánh giá cá nhân.

**Nhận xét có thể hành động**

> Trong CheckoutService.submit(), cùng một method đang kiểm tra coupon, gọi payment gateway và ghi invoice. Test cho quy tắc coupon hiện phải dựng cả payment fake và repository. Đây có thể là dấu hiệu policy và điều phối side effect đang bị ghép. Có thể trích phần quyết định coupon thành policy thuần, rồi giữ payment và persistence ở application service không? Nếu ba bước cần cùng transaction boundary, hãy ghi rõ ràng buộc đó để review cách tách.

Nhận xét thứ hai chỉ ra vị trí, bằng chứng, giả thuyết, tác động và đề xuất. Nó cũng để ngỏ khả năng có ràng buộc transaction hợp lý.

### 2.2. Phân biệt quan sát và suy luận

Ví dụ:

- Quan sát: class có 18 dependency constructor.
- Suy luận: class có thể đang đảm nhiệm nhiều trách nhiệm.
- Tác động cần xác minh: thay đổi một quy tắc có thể buộc test dựng nhiều collaborator không liên quan.
- Phản chứng: class có thể là composition root hoặc application orchestrator có chủ đích.

Không viết “class có 18 dependency nên chắc chắn là Large Class”. Con số là dữ liệu; trách nhiệm cần được xác minh bằng method, lý do thay đổi, caller và test.

## 3. Một quy trình ngắn để tạo nhận xét dựa trên bằng chứng

Trước khi gửi comment, thực hiện các bước sau:

1. **Khoanh vị trí:** file, class, method, nhánh hoặc dòng code liên quan.
2. **Tái hiện hoặc truy vết:** input nào đi vào, method nào được gọi, dữ liệu/side effect nào xuất hiện?
3. **Xác định contract:** behavior này có phải yêu cầu nghiệp vụ, API, transaction hoặc quy tắc nội bộ đã thống nhất không?
4. **Nêu sự kiện:** mô tả code/test hiện tại mà không gắn nhãn con người.
5. **Nêu rủi ro:** giải thích tác động cụ thể nếu cấu trúc giữ nguyên hoặc thay đổi.
6. **Tìm phản chứng:** có lý do hợp lệ khiến cấu trúc hiện tại cần thiết không?
7. **Đề xuất bước nhỏ:** hỏi một câu hoặc đề nghị một thay đổi có thể kiểm chứng.
8. **Đặt mức độ:** blocker, cần sửa, đề nghị hoặc ghi nhận.
9. **Kiểm tra lại comment:** tác giả có thể biết cần xem file/test nào và điều kiện nào làm comment được giải quyết không?

### 3.1. Câu hỏi tự kiểm tra trước khi gửi

- Tôi có thể chỉ ra vị trí cụ thể không?
- Tôi đã chạy test hoặc đọc caller chưa, hay mới phỏng đoán?
- Tôi có mô tả hậu quả thay vì chỉ nói “khó maintain” không?
- Có cách giải thích hợp lý khác cho cấu trúc này không?
- Tôi đang yêu cầu behavior đúng hay đang áp đặt sở thích đặt tên/format?
- Đề xuất của tôi có thể tạo thêm abstraction, dependency hoặc migration không cần thiết không?
- Tôi có thể nói rõ bằng chứng nào sẽ khiến mình đổi ý không?

Nếu chưa có bằng chứng, hãy hỏi hoặc ghi nhận là giả thuyết cần điều tra.

## 4. Mô tả smell bằng dấu hiệu có thể quan sát

Một code smell thường được nhận diện từ nhiều dấu hiệu kết hợp. Không nên dùng một số đo hoặc một cấu trúc đơn lẻ làm kết luận.

### 4.1. Long Method

**Dấu hiệu có thể quan sát:**

- Method có nhiều giai đoạn với dữ liệu trung gian và mục tiêu khác nhau.
- Có nhiều nhánh điều kiện thuộc các quyết định khác nhau.
- Các phần method thay đổi vì các yêu cầu nghiệp vụ khác nhau.
- Test một quyết định nhỏ phải chuẩn bị dữ liệu cho toàn bộ luồng.
- Một đoạn code có thể được đặt tên riêng để diễn tả một bước nghiệp vụ.

**Nhận xét yếu:**

> Method này dài quá, chia nhỏ đi.

**Nhận xét có bằng chứng:**

> Trong processRefund(), phần kiểm tra điều kiện hoàn tiền, tính số tiền hoàn và gọi payment provider nằm cùng method. Test cho giới hạn hoàn tiền phải dựng HTTP client. Có thể tách policy kiểm tra eligibility khỏi bước gửi yêu cầu hoàn tiền để test rule độc lập không? Cần giữ nguyên thứ tự validate trước khi gọi provider.

**Phản chứng cần xem:**

- Method có đang thể hiện một thuật toán liên tục, dễ đọc từ đầu đến cuối không?
- Các bước có thực sự cùng một trách nhiệm không?
- Tách method có tạo tên chung chung hoặc làm luồng khó theo dõi hơn không?

### 4.2. Large Class

**Dấu hiệu có thể quan sát:**

- Có các nhóm method phục vụ những use case khác nhau.
- Các nhóm field/dependency chỉ được dùng bởi một phần class.
- Những phần class thay đổi theo yêu cầu và owner khác nhau.
- Test cho một nhóm hành vi phải dựng dependency của nhóm khác.
- Một thay đổi nhỏ thường làm nhiều test không liên quan phải sửa.

**Nhận xét yếu:**

> Class này vi phạm Single Responsibility Principle.

**Nhận xét có bằng chứng:**

> OrderManager có nhóm method cập nhật trạng thái đơn, nhóm tạo PDF và nhóm gửi thông báo. Ba nhóm dùng ba bộ dependency riêng; test cập nhật trạng thái phải khởi tạo renderer. Có vẻ các nhóm này có lý do thay đổi khác nhau. Có thể xem xét tách document generation và notification adapter, trong khi giữ use-case orchestration ở đây không?

**Phản chứng cần xem:**

- Đây có phải composition root hoặc façade được thiết kế để điều phối không?
- Class có thực sự sở hữu các quyết định hay chỉ chuyển tiếp?
- Tách ra có làm transaction hoặc lifecycle phức tạp hơn không?

### 4.3. Duplicate Code

**Dấu hiệu có thể quan sát:**

- Cùng một predicate hoặc công thức xuất hiện ở nhiều nơi.
- Những đoạn code thay đổi cùng nhau qua nhiều commit.
- Một lần sửa rule phải tìm và cập nhật nhiều implementation.
- Test cho thấy hai nơi đáng lẽ phải cho cùng kết quả nhưng có thể lệch.

**Nhận xét yếu:**

> Code bị copy paste. Tạo common util.

**Nhận xét có bằng chứng:**

> CheckoutPolicy và InvoicePolicy đang dùng cùng điều kiện xác định coupon hết hạn. Hai PR gần đây phải sửa cả hai nơi; test hiện tại không có fixture chung cho thời điểm hết hạn. Có thể xác nhận hai flow dùng cùng semantics rồi trích policy dùng chung không? Nếu invoice cần snapshot theo thời điểm chốt, phần đọc snapshot nên giữ ở invoice boundary.

**Phản chứng cần xem:**

- Hai đoạn giống cú pháp nhưng có semantics khác nhau không?
- Chúng thuộc bounded context hoặc owner khác nhau không?
- Hợp nhất có tạo dependency không mong muốn không?

### 4.4. Feature Envy

**Dấu hiệu có thể quan sát:**

- Một method đọc nhiều field/getter của object khác.
- Các quyết định được đưa ra dựa trên dữ liệu do object khác sở hữu.
- Method cần biết nhiều chi tiết nội bộ của collaborator.
- Thay đổi cấu trúc dữ liệu của object kia buộc sửa method ở class hiện tại.

**Nhận xét yếu:**

> Method này ở sai class.

**Nhận xét có bằng chứng:**

> calculateEligibility() đọc status, expiresAt, region và renewalMode của Subscription rồi tự quyết định có đủ điều kiện không. Các trường này đều thuộc trạng thái subscription. Có thể chuyển quy tắc này thành behavior của Subscription hoặc một policy nhận Subscription làm input không? Cần kiểm tra xem policy có còn cần dữ liệu từ account và thời điểm hiện tại không trước khi di chuyển.

**Phản chứng cần xem:**

- Đây có phải application service đang phối hợp nhiều aggregate không?
- Quy tắc có phụ thuộc dữ liệu từ nhiều owner không?
- Chuyển method có kéo persistence hoặc policy sai tầng vào entity không?

### 4.5. Shotgun Surgery

**Dấu hiệu có thể quan sát:**

- Một thay đổi cùng một rule phải sửa nhiều module.
- Nhiều implementation của cùng policy có thể lệch nhau.
- Một thay đổi nhỏ tạo nhiều PR hoặc release coordination.
- Lịch sử commit cho thấy cùng một nhóm file thường thay đổi khi một quy tắc đổi.

**Nhận xét yếu:**

> Kiến trúc này không tốt, sửa cho đúng.

**Nhận xét có bằng chứng:**

> Khi thay đổi giới hạn hoàn tiền, nhóm phải cập nhật refund, invoice và reporting. Hai module tự tính lại cùng một rule; báo cáo lịch sử cũng có đường dùng policy hiện tại. Có thể xác minh owner của refund policy và phân biệt snapshot giao dịch với quy tắc dùng cho giao dịch mới trước khi gom logic không?

**Phản chứng cần xem:**

- Các module có thật sự chia sẻ cùng semantics không?
- Fan-out là do policy bị sao chép hay do public contract cần nhiều consumer cập nhật?
- Có migration dữ liệu hoặc compatibility cần giữ không?

## 5. Ví dụ Java: viết review comment dựa trên luồng thực tế

Giả sử service gia hạn subscription có method sau:

~~~java
import java.time.LocalDate;

final class RenewalService {
    boolean renew(Subscription subscription) {
        if (subscription == null) {
            throw new IllegalArgumentException("subscription");
        }

        if (subscription.status() != Status.ACTIVE) {
            return false;
        }

        if (!subscription.expiresAt().isBefore(LocalDate.now())) {
            return false;
        }

        long amount = subscription.renewalAmount();
        PaymentResult payment = paymentGateway.charge(
            subscription.customerId(),
            amount
        );

        if (!payment.success()) {
            repository.recordFailure(
                subscription.id(),
                payment.reference()
            );
            return false;
        }

        repository.extend(
            subscription.id(),
            subscription.expiresAt().plusMonths(1)
        );
        emailSender.sendRenewalConfirmation(subscription.id());

        return true;
    }
}
~~~

Method trên giả định có các field paymentGateway, repository và emailSender. Nó thể hiện eligibility, payment, persistence và notification trong một luồng.

### 5.1. Comment chỉ phán xét

> This method is messy. SRP violation. Please refactor.

Comment không cho biết:

- Nhánh nào đang gây rủi ro?
- Test nào bị ảnh hưởng?
- Transaction/payment/email có liên quan gì?
- Refactor cần giữ behavior nào?
- Tác giả nên làm gì trước?

### 5.2. Comment dựa trên bằng chứng

> Trong renew(), eligibility, charge, persistence và email notification đang nằm cùng một method. Test cho eligibility hiện phải dựng paymentGateway và emailSender, dù test không cần kiểm tra side effect đó. Có thể trích RenewalPolicy nhận subscription và ngày hiện tại làm input, rồi giữ charge/persistence ở application flow không? Nếu notification phải nằm trong cùng transaction/outbox flow, hãy giữ contract đó và kiểm tra integration test tương ứng.

Nhận xét không khẳng định rằng method chắc chắn sai. Nó nêu bằng chứng setup test, một giả thuyết về trách nhiệm và một hướng kiểm chứng.

### 5.3. Một phương án refactor để thảo luận

~~~java
import java.time.LocalDate;

final class RenewalPolicy {
    boolean isEligible(Subscription subscription, LocalDate today) {
        return subscription != null
            && subscription.status() == Status.ACTIVE
            && subscription.expiresAt().isBefore(today);
    }
}

final class RenewalService {
    private final RenewalPolicy policy;
    private final SubscriptionRepository repository;
    private final PaymentGateway paymentGateway;
    private final NotificationPublisher notificationPublisher;
    private final java.time.Clock clock;

    RenewalService(
        RenewalPolicy policy,
        SubscriptionRepository repository,
        PaymentGateway paymentGateway,
        NotificationPublisher notificationPublisher,
        java.time.Clock clock
    ) {
        this.policy = policy;
        this.repository = repository;
        this.paymentGateway = paymentGateway;
        this.notificationPublisher = notificationPublisher;
        this.clock = clock;
    }

    boolean renew(Subscription subscription) {
        LocalDate today = LocalDate.now(clock);

        if (!policy.isEligible(subscription, today)) {
            return false;
        }

        PaymentResult payment = paymentGateway.charge(
            subscription.customerId(),
            subscription.renewalAmount()
        );

        if (!payment.success()) {
            repository.recordFailure(
                subscription.id(),
                payment.reference()
            );
            return false;
        }

        repository.extend(
            subscription.id(),
            subscription.expiresAt().plusMonths(1)
        );

        notificationPublisher.publishRenewalConfirmation(
            subscription.id()
        );
        return true;
    }
}
~~~

Đây chỉ là một hướng thiết kế để minh họa, không phải patch có thể áp dụng trực tiếp. Nó giả định các type và contract tồn tại. Trước khi chọn, cần xác minh:

- Notification được publish sau commit hay nằm trong outbox?
- Payment có idempotency key và retry behavior không?
- Subscription có được đọc lại trong transaction không?
- Clock dùng timezone nghiệp vụ nào?
- Khi payment thành công nhưng persistence thất bại, recovery ra sao?
- Có cần giữ API của RenewalService cho caller cũ không?

Nếu không có câu trả lời, reviewer nên yêu cầu làm rõ thay vì khẳng định phương án trên là đúng.

## 6. Viết comment theo mức độ nghiêm trọng

Không phải mọi góp ý đều là blocker. Dùng mức độ nhất quán giúp tác giả biết điều gì cần xử lý trước merge.

| Mức | Khi dùng | Cách viết |
| --- | --- | --- |
| **Blocker** | Có bug, data loss, security issue hoặc vi phạm contract đã xác nhận | Nêu reproduction, hậu quả và điều kiện cần sửa |
| **High** | Rủi ro lớn, có bằng chứng mạnh và có thể gây regression | Nêu đường đi dữ liệu/test/consumer và yêu cầu xác minh |
| **Medium** | Có chi phí bảo trì hoặc testability cụ thể nhưng chưa gây lỗi hiện tại | Đề xuất thay đổi nhỏ, giải thích lợi ích |
| **Low / Nit** | Chi tiết readability/convention đã thống nhất, tác động nhỏ | Nêu rule hoặc convention cụ thể |
| **Suggestion** | Một hướng cải thiện không bắt buộc | Dùng câu hỏi hoặc lời mời xem xét |
| **Question** | Thiếu bối cảnh hoặc contract chưa rõ | Hỏi về lý do, caller hoặc behavior mong muốn |

Mức độ phải dựa trên tác động và độ chắc chắn, không dựa trên độ mạnh của ngôn từ.

### 6.1. Khi nào một comment là blocker?

Ví dụ:

- Một nhánh cho phép user không có quyền đọc dữ liệu nhạy cảm.
- Retry có thể tạo payment trùng.
- Một migration xóa dữ liệu mà không có backup/forward plan.
- Public API bị đổi mà consumer đang sử dụng.
- Một test chứng minh boundary quan trọng đã fail và regression được tái hiện.

Không dùng blocker chỉ vì reviewer thích một cách đặt tên khác.

### 6.2. Khi nào nên dùng suggestion?

Ví dụ:

- Tên method có thể cụ thể hơn nhưng hiện không gây hiểu nhầm.
- Có thể dùng guard clause để giảm nesting, nhưng code hiện vẫn rõ.
- Một helper có thể được trích ra để tái sử dụng, nhưng chưa có nhu cầu thứ hai.
- Một metric cho thấy vùng code đáng theo dõi, nhưng chưa có bằng chứng về tác động.

Suggestion phải cho tác giả quyền cân nhắc. Không giả dạng yêu cầu bắt buộc bằng ngôn ngữ áp đặt.

## 7. Ngôn ngữ trung lập: nên viết gì và tránh gì?

| Tránh | Nên viết |
| --- | --- |
| “Code này xấu.” | “Nhánh này xử lý cả validation và ghi dữ liệu; hai hành vi có thể được kiểm thử riêng.” |
| “Bạn không hiểu SRP.” | “Class đang có hai nhóm method thay đổi theo hai yêu cầu khác nhau.” |
| “Đây là cách làm sai.” | “Với contract hiện tại, cách này có thể bỏ qua trường hợp request retry.” |
| “Đừng viết kiểu này.” | “Trong module này, convention yêu cầu repository được inject qua constructor để test thay thế được.” |
| “Code quá phức tạp.” | “Method có ba tầng nesting và hai nhánh gọi payment; test hiện không bao phủ nhánh timeout.” |
| “Tạo util đi.” | “Hai caller đang áp dụng cùng một predicate; nếu semantics giống nhau, có thể đặt policy tại owner chung.” |
| “Bạn copy paste.” | “Hai đoạn này có cùng điều kiện và cùng kết quả; thay đổi rule hiện phải cập nhật cả hai.” |
| “Cách này amateur.” | “Mình chưa thấy test hoặc contract bảo vệ trường hợp null/empty ở boundary này.” |
| “Clean code hơn đi.” | “Có thể đặt tên bước tính phí để người đọc phân biệt subtotal, discount và taxable amount không?” |
| “Obviously wrong.” | “Khi input là ngày hết hạn hôm nay, điều kiện này trả về false; đây có phải behavior mong muốn không?” |

### 7.1. Tránh gán động cơ hoặc năng lực

Không viết:

- “Bạn lười viết test.”
- “Bạn luôn làm thế này.”
- “Người viết trước không biết thiết kế.”
- “Ai cũng biết đây là bad practice.”

Review đánh giá diff và rủi ro của code. Nếu có vấn đề quy trình hoặc ownership, trao đổi riêng với người phụ trách thay vì gán tính cách cho tác giả.

### 7.2. Dùng câu hỏi khi bối cảnh chưa rõ

Câu hỏi tốt không phải cách nói vòng vo. Nó cho thấy chính xác điều chưa biết:

- “Method này được gọi từ job nào ngoài API path?”
- “Invoice có phải giữ snapshot policy version khi giao dịch đã chốt không?”
- “Có consumer nào phụ thuộc thứ tự event hiện tại không?”
- “Hai bounded context có cùng định nghĩa ngày hết hạn không?”
- “Test nào bảo vệ trường hợp payment thành công nhưng repository timeout?”

Sau khi có câu trả lời, cập nhật nhận xét. Không tiếp tục bảo vệ giả thuyết cũ nếu bằng chứng mới bác bỏ nó.

## 8. Bằng chứng nào đủ mạnh?

Không phải mọi comment cần reproduction hoàn chỉnh. Nhưng độ mạnh của ngôn ngữ phải tương ứng với bằng chứng.

### 8.1. Thang bằng chứng

| Mức bằng chứng | Ví dụ | Cách diễn đạt |
| --- | --- | --- |
| Quan sát trực tiếp | Code có hai lệnh ghi repository | “Method hiện gọi hai thao tác ghi...” |
| Test tái hiện | Test input cụ thể thất bại | “Test X fail với input Y; expected A, actual B.” |
| Trace/log có thể đối chiếu | Trace cho thấy gọi email trước commit | “Trace ở request mẫu cho thấy...” |
| Lịch sử thay đổi | Nhiều PR cùng sửa hai policy | “Trong N change set đã kiểm tra...” |
| Metric | Fan-out/complexity vượt baseline | “Metric gợi ý vùng này đáng review...” |
| Suy luận chưa kiểm tra | Có thể là Feature Envy | “Đây có thể là dấu hiệu...; cần xem caller...” |
| Ý kiến phong cách | Reviewer thích một kiểu format | “Mình thích cách...; đây chỉ là suggestion.” |

Không nâng metric hoặc suy luận thành sự thật. Cũng không hạ một reproduction rõ thành “có lẽ”.

### 8.2. Dùng ví dụ tối thiểu

Một comment có thể kèm input và kết quả:

~~~text
Input:
- status = ACTIVE
- expiresAt = 2026-03-10
- today = 2026-03-10

Observed:
- isEligible() returns false

Question:
- Contract có quy định subscription hết hạn trong ngày vẫn active đến hết ngày không?
- Nếu có, test boundary này cần bảo vệ rõ; nếu không, hãy ghi rule/timezone để caller hiểu.
~~~

Ví dụ tối thiểu giúp mọi người thảo luận cùng một behavior thay vì suy diễn từ tên method.

### 8.3. Không chia sẻ dữ liệu nhạy cảm trong comment

Khi dùng log, trace hoặc production sample:

- Xóa/ẩn token, secret, email, số điện thoại và định danh cá nhân.
- Không dán payload production nguyên vẹn nếu không được phép.
- Dùng fixture đã làm sạch hoặc ID giả.
- Chỉ trích phần dữ liệu cần chứng minh.
- Tuân theo quyền truy cập và chính sách lưu trữ của tổ chức.

Bằng chứng tốt phải có thể kiểm tra mà không làm lộ dữ liệu không cần thiết.

## 9. Tìm phản chứng trước khi kết luận

Một review công bằng tìm cả bằng chứng ủng hộ và bằng chứng phản bác giả thuyết.

Ví dụ giả thuyết: “OrderService là Large Class.”

Bằng chứng ủng hộ:

- Method tạo PDF và method cập nhật trạng thái có owner khác nhau.
- Dependency renderer chỉ được dùng bởi nhóm method PDF.
- Test trạng thái phải dựng renderer.
- Commit history cho thấy các nhóm thay đổi độc lập.

Phản chứng:

- OrderService là application orchestrator theo thiết kế.
- Các method cùng thuộc một transaction và một use case.
- Renderer được inject qua adapter và test trạng thái không thực sự cần dựng nó.
- Tách class sẽ làm lộ domain object hoặc tạo vòng dependency.

Kết luận hợp lý có thể là:

> Có dấu hiệu cần xem lại nhóm method PDF, nhưng chưa đủ bằng chứng để tách toàn bộ OrderService. Trước mắt nên kiểm tra cách test khởi tạo dependency và xác định owner của document generation.

Phản chứng không làm reviewer yếu đi. Nó giúp đề xuất chính xác hơn và giảm refactor không cần thiết.

## 10. Ví dụ review cho từng tình huống

### 10.1. Comment về Long Method

**Bối cảnh:** method importCustomer() đọc file CSV, chuẩn hóa dữ liệu, kiểm tra trùng, ghi database và gửi email.

Comment:

> Trong importCustomer(), parse CSV và ghi database đang nằm cùng luồng. Khi test validation một dòng dữ liệu, fixture phải tạo repository và email sender. Có thể tách parsing/validation thành phần thuần để test theo dòng không? Cần giữ nguyên thứ tự validation và chính sách xử lý duplicate hiện tại.

Bằng chứng cần kèm:

- Test setup hiện tại.
- Một input hợp lệ và một input invalid.
- Side effect nào cần giữ.
- Cách xác nhận duplicate behavior.

### 10.2. Comment về Duplicate Code

**Bối cảnh:** hai service đều tính ngày hết hạn nhưng dùng timezone khác nhau.

Comment:

> Hai đoạn tính expiry có cùng hình thức nhưng một bên dùng timezone của tenant, bên kia dùng UTC. Trước khi trích helper chung, cần xác nhận semantics mong muốn. Nếu hai contract khác nhau, giữ boundary riêng và đặt tên rõ; nếu cùng rule, có thể dùng một policy nhận ZoneId tường minh.

Nhận xét này tránh gộp code chỉ vì cú pháp giống nhau.

### 10.3. Comment về Feature Envy

**Bối cảnh:** ReportService đọc nhiều field của Invoice để tính trạng thái overdue.

Comment:

> isOverdue() đọc dueDate, paidAmount và status từ Invoice rồi tự quyết định. Nếu quy tắc overdue thuộc lifecycle của invoice, có thể chuyển behavior sang Invoice hoặc một InvoicePolicy. Trước khi di chuyển, kiểm tra report cần timezone và as-of date riêng hay không.

### 10.4. Comment về Shotgun Surgery

**Bối cảnh:** thay đổi retry limit cần sửa payment, billing, reconciliation và test.

Comment:

> Retry limit đang được khai báo ở bốn nơi và các commit gần đây thường cập nhật cùng nhau. Có thể xác định đây là một policy dùng chung hay bốn cấu hình có owner riêng không? Nếu cùng semantics, hãy chọn owner và contract; nếu khác theo bounded context, đặt tên riêng và ghi lý do giữ khác biệt.

### 10.5. Comment về Global Data

**Bối cảnh:** test chạy riêng pass nhưng chạy suite song song fail do static mutable configuration.

Comment:

> Test A thay PricingConfig.discountPercent và không khôi phục giá trị sau khi chạy. Khi suite chạy song song, test B có thể đọc cấu hình đã bị thay. Có thể đưa config vào constructor hoặc reset state trong fixture? Cần xác nhận production path cũng không thay đổi cấu hình global giữa request.

### 10.6. Comment về Dead Code

**Bối cảnh:** method cũ không có reference trong IDE.

Comment:

> Không thấy call site trực tiếp của legacyCalculateFee() trong source search hiện tại. Trước khi xóa, cần kiểm tra reflection, DI registration, scheduled job, script hoặc consumer ngoài repository. Nếu không còn caller, có thể xóa method và test chỉ bảo vệ implementation cũ.

Không kết luận dead code chỉ vì IDE không tìm thấy reference.

## 11. Hội thoại review khi có bất đồng

Review là hoạt động cộng tác để giảm rủi ro. Bất đồng nên được giải quyết bằng contract và bằng chứng.

### 11.1. Ví dụ: reviewer nghi ngờ Feature Envy

**Reviewer:**

> calculateRenewalDate() đọc nhiều field của Subscription. Có thể chuyển method sang Subscription không? Mình muốn kiểm tra owner của quy tắc này.

**Tác giả:**

> Quy tắc còn phụ thuộc billing calendar của tenant, không chỉ dữ liệu subscription. Subscription không biết tenant config.

**Reviewer:**

> Cảm ơn phần bối cảnh. Vậy có thể giữ ở RenewalPolicy nhận Subscription và BillingCalendar làm input không? Mình muốn bảo đảm policy có một nơi được test, nhưng không kéo tenant dependency vào entity.

**Kết quả:**

Hai bên điều chỉnh giả thuyết: method không nhất thiết thuộc entity. Một policy riêng có thể là owner phù hợp. Review đạt mục tiêu khi dependency và trách nhiệm rõ hơn, không phải khi reviewer thắng tranh luận.

### 11.2. Ví dụ: tác giả phản đối tách class

**Reviewer:**

> Nhóm method PDF có dependency và lý do thay đổi khác với order state. Có vẻ nên tách.

**Tác giả:**

> Đây là module nhỏ, PDF được tạo ngay trong cùng transaction để bảo đảm dữ liệu snapshot nhất quán.

**Reviewer:**

> Transaction boundary là ràng buộc quan trọng. Có thể giữ orchestration trong application service nhưng đưa rendering qua collaborator được gọi trong cùng transaction context không? Hãy kiểm tra adapter có cần truy cập entity đang managed hay có thể nhận immutable snapshot.

**Kết quả:**

Không tách máy móc. Nhóm xác định ranh giới dựa trên transaction và ownership.

### 11.3. Khi nào cần người quyết định nghiệp vụ?

Nếu tranh luận liên quan:

- Thứ tự áp dụng discount.
- Thời điểm khóa invoice.
- Chính sách retry hoặc grace period.
- Quyền truy cập.
- Retention dữ liệu.
- Contract với consumer.

Reviewer và tác giả không nên tự chọn semantics theo sở thích. Ghi câu hỏi, nêu các phương án và mời owner nghiệp vụ/kiến trúc quyết định.

## 12. Viết nhận xét có thể xác minh

Một comment tốt nên chứa tối thiểu một trong các dạng bằng chứng sau:

### 12.1. Reproduction

~~~text
Reproduction:
1. Tạo subscription ACTIVE với expiresAt = 2026-03-10.
2. Đặt clock của test là 2026-03-10 UTC.
3. Gọi isEligible().
4. Quan sát kết quả false.

Expected behavior:
Chưa xác định; cần xác nhận chính sách hết hạn trong ngày.

Review request:
Bổ sung test boundary và ghi rõ timezone/contract trước khi thay điều kiện.
~~~

### 12.2. Dependency path

~~~text
Observed dependency path:
CheckoutTest
  -> CheckoutService
      -> InvoiceRepository
      -> PdfRenderer
      -> EmailSender

Impact:
Test cho coupon policy phải khởi tạo các adapter không liên quan.

Question:
Có thể tách policy thuần khỏi orchestration để test coupon mà không dựng PDF/email không?
~~~

### 12.3. Change history

~~~text
Observed history:
- 4 change sets sửa cùng predicate coupon ở checkout và invoice.
- Một lần sửa bỏ sót invoice và tạo tổng tiền khác nhau.

Risk:
Rule có thể bị phân tán.

Request:
Xác minh hai flow có cùng semantics và owner trước khi trích policy chung.
~~~

### 12.4. Metric có bối cảnh

~~~text
Observed metric:
- Fan-out: 16 dependencies
- Baseline module cùng vai trò: 5-8
- 6 dependencies chỉ được dùng trong nhóm PDF methods

Interpretation:
Có thể có nhóm trách nhiệm tách biệt.

Request:
Kiểm tra caller và transaction boundary trước khi đề xuất Extract Class.
~~~

Không dùng mẫu metric này nếu chưa đo thật. Các giá trị chỉ là ví dụ định dạng comment.

## 13. Mức độ chắc chắn và cách diễn đạt

| Độ chắc chắn | Dấu hiệu | Cách nói |
| --- | --- | --- |
| Cao | Reproduction hoặc contract violation rõ | “Test X tái hiện...” / “Contract Y yêu cầu...” |
| Vừa | Nhiều tín hiệu phù hợp nhưng còn thiếu một phần bối cảnh | “Các dấu hiệu gợi ý...” / “Có thể...” |
| Thấp | Chỉ có metric hoặc cảm nhận readability | “Đáng xem xét...” / “Mình muốn hiểu thêm...” |

Không dùng từ “chắc chắn”, “luôn luôn” hoặc “không bao giờ” nếu bằng chứng chỉ là một ví dụ. Cũng không làm mờ lỗi đã tái hiện bằng “có lẽ”.

### 13.1. Ghi điều kiện bác bỏ giả thuyết

Ví dụ:

> Mình nghi đây là Duplicate Code vì hai policy dùng cùng predicate và cùng rounding. Nếu invoice cố ý chốt rule tại thời điểm phát hành, còn checkout luôn dùng policy mới nhất, hai semantics có thể khác nhau. Hãy xác nhận versioning trước khi hợp nhất.

Điều kiện bác bỏ giúp người khác biết cần cung cấp thông tin nào.

## 14. Từ review comment đến quyết định và theo dõi

Không phải comment nào cũng dẫn tới refactor trong PR hiện tại.

### 14.1. Các kết quả có thể

- **Fix now:** bug hoặc contract violation đã xác nhận.
- **Refactor in this change:** cấu trúc liên quan trực tiếp và có safety net.
- **Create follow-up:** vấn đề thực nhưng phạm vi hiện tại quá rộng.
- **Document exception:** cấu trúc được giữ vì ràng buộc cụ thể.
- **Monitor:** có tín hiệu nhưng chưa đủ bằng chứng.
- **No change:** phản chứng cho thấy cấu trúc hiện tại phù hợp.

### 14.2. Follow-up item cần gì?

Nếu tạo debt item:

- Vị trí/module và use case.
- Sự kiện đã quan sát.
- Rủi ro và tác động.
- Bằng chứng và độ tin cậy.
- Phần chưa biết.
- Owner và trigger xem lại.
- Điều kiện hoàn tất.

Không tạo item chung chung “clean up code” rồi để backlog không có owner.

### 14.3. Đóng comment bằng bằng chứng

Khi tác giả cập nhật, reviewer nên kiểm tra đúng điều đã yêu cầu:

- Test mới có tái hiện trường hợp không?
- Dependency đã thay đổi như mong muốn chưa?
- Behavior cũ có được giữ không?
- Có phát sinh contract hoặc migration mới không?
- Tác động đã giảm hay chỉ chuyển sang class khác?

Nếu comment được giải quyết bằng một giải thích hợp lý, ghi nhận bối cảnh và đóng comment. Không yêu cầu code đổi chỉ để giữ quan điểm ban đầu.

## 15. Checklist review không phán xét phong cách

### 15.1. Trước khi comment

- [ ] Đã xác định vị trí và behavior liên quan.
- [ ] Đã đọc caller hoặc test cần thiết.
- [ ] Đã phân biệt fact với giả thuyết.
- [ ] Đã xem contract và ràng buộc nghiệp vụ.
- [ ] Đã cân nhắc phản chứng.
- [ ] Đã đánh giá impact thay vì chỉ nhìn metric.
- [ ] Đề xuất nằm trong phạm vi review.

### 15.2. Khi viết comment

- [ ] Dùng ngôn ngữ trung lập, tập trung vào code.
- [ ] Chỉ ra input/branch/dependency/test cụ thể.
- [ ] Giải thích rủi ro hoặc chi phí.
- [ ] Nêu câu hỏi hoặc yêu cầu kiểm chứng rõ.
- [ ] Chọn severity tương ứng bằng chứng.
- [ ] Phân biệt yêu cầu bắt buộc với suggestion.
- [ ] Không gán động cơ hoặc năng lực cho tác giả.

### 15.3. Khi kết thúc review

- [ ] Các blocker đã được giải quyết hoặc có quyết định owner.
- [ ] Follow-up có owner và trigger.
- [ ] Ngoại lệ được ghi rõ lý do.
- [ ] Contract và test liên quan được cập nhật.
- [ ] Không còn comment mở chỉ vì bất đồng phong cách.
- [ ] Kết luận review phản ánh đúng bằng chứng còn lại.

## 16. Những sai lầm thường gặp

1. **“Code này xấu.”** Không chỉ ra dấu hiệu hoặc tác động.
2. **“Vi phạm SOLID.”** Không nêu nguyên tắc, trách nhiệm hoặc dependency cụ thể.
3. **“Method dài nên phải tách.”** Số dòng không tự chứng minh nhiều trách nhiệm.
4. **“Class nhiều dependency là Large Class.”** Có thể là orchestrator hoặc composition root.
5. **“Hai đoạn giống nhau phải thành common util.”** Cần xác minh semantics và owner.
6. **“Feature Envy nghĩa là method phải chuyển vào entity.”** Có thể policy phụ thuộc nhiều owner.
7. **“Fan-out cao luôn xấu.”** Vai trò module quyết định cách đọc metric.
8. **“Không có call site nghĩa là dead code.”** Reflection, job và consumer ngoài repository có thể gọi.
9. **“Reviewer phải đưa sẵn giải pháp hoàn chỉnh.”** Có lúc câu hỏi và bằng chứng là bước đúng trước khi chọn giải pháp.
10. **“Tác giả không đồng ý nghĩa là chống review.”** Có thể reviewer thiếu bối cảnh.
11. **“Comment càng dài càng thuyết phục.”** Comment cần đủ bằng chứng, không cần kể mọi suy nghĩ.
12. **“Mọi suggestion phải sửa ngay.”** Không biến sở thích thành blocker.
13. **“Metric vượt ngưỡng là bug.”** Metric là tín hiệu, không phải behavior failure.
14. **“Test pass chứng minh không có smell.”** Test có thể không kiểm tra trách nhiệm hoặc change fan-out.
15. **“Code review là nơi thiết kế lại toàn hệ thống.”** Giữ phạm vi và tạo follow-up khi cần.
16. **“Đổi tên biến là refactor bắt buộc.”** Chỉ yêu cầu nếu tên gây hiểu nhầm hoặc vi phạm convention đã thống nhất.
17. **“Người viết trước không biết gì.”** Tránh đánh giá lịch sử cá nhân; xem constraint tại thời điểm code được viết.
18. **“Best practice luôn áp dụng.”** Cần xét context, compatibility và trade-off.
19. **“Không có bằng chứng nghĩa là không có vấn đề.”** Có thể cần điều tra hoặc monitor.
20. **“Có một incident nghĩa là phải rewrite.”** Một fix nhỏ hoặc containment có thể đủ.
21. **“Review comment là phán quyết.”** Comment là một phần của quá trình xác minh.
22. **“Phải thắng tranh luận.”** Mục tiêu là giảm rủi ro và làm rõ quyết định.
23. **“Tất cả nhận xét nên dùng cùng severity.”** Mức độ phụ thuộc impact và certainty.
24. **“Nên dồn mọi cleanup vào PR hiện tại.”** Phạm vi rộng làm tăng risk và giảm khả năng review.
25. **“Nếu tác giả sửa theo yêu cầu thì không cần kiểm tra lại.”** Cần xác minh kết quả thực tế.

## 17. Bài tập vận dụng

### Tình huống A — Comment về method dài

Một method 80 dòng gồm validate request, tính phí, lưu đơn và gửi email. Reviewer muốn Extract Method.

Hãy viết comment có:

- Vị trí/hành vi cụ thể.
- Bằng chứng từ test hoặc dependency.
- Tác động nếu giữ nguyên.
- Một câu hỏi hoặc đề xuất.
- Phản chứng có thể làm bạn đổi ý.

### Tình huống B — Hai đoạn code giống nhau

Checkout và invoice có cùng predicate coupon nhưng khác thời điểm đánh giá.

Hãy trả lời:

1. Những sự kiện nào đã quan sát?
2. Semantics nào chưa rõ?
3. Điều gì sẽ chứng minh đây là Duplicate Code?
4. Điều gì sẽ chứng minh đây là hai contract riêng?
5. Viết comment không yêu cầu tạo common util ngay.

### Tình huống C — Metric fan-out cao

Một application service có 17 dependency nhưng chỉ điều phối một use case.

Hãy viết:

- Một câu mô tả fact.
- Một giả thuyết về trách nhiệm.
- Một phản chứng.
- Một phép kiểm tra caller/test.
- Mức severity phù hợp và lý do.

### Tình huống D — Test fail do thứ tự event

Sau refactor, event được publish trước commit. Reviewer có trace cho thấy consumer đọc dữ liệu chưa tồn tại.

Hãy viết blocker comment gồm reproduction, impact và điều kiện chấp nhận.

### Tình huống E — Tác giả phản đối

Tác giả nói method dài là do một thuật toán liên tục và chia nhỏ sẽ làm luồng khó hiểu.

Hãy viết phản hồi hỏi về contract, test và cấu trúc thuật toán. Nêu loại bằng chứng có thể khiến bạn đồng ý giữ nguyên.

### Tình huống F — Code cũ không có reference

IDE không tìm thấy call site của một method legacy.

Hãy liệt kê các đường gọi gián tiếp cần kiểm tra trước khi xóa và viết một comment có mức certainty phù hợp.

### Bài tập tổng hợp — Viết lại năm comment

Viết lại các câu sau theo mẫu fact → impact → request:

1. “Code này rất messy.”
2. “Class này vi phạm SRP.”
3. “Đừng copy paste.”
4. “Method này ngu ngốc.”
5. “Refactor cho clean hơn.”

Mỗi comment mới phải:

- Chỉ ra vị trí hoặc behavior.
- Có bằng chứng hoặc nói rõ điều cần xác minh.
- Nêu tác động cụ thể.
- Đưa ra một bước tiếp theo có thể kiểm tra.
- Không đánh giá năng lực hoặc động cơ của người viết.

## Ghi nhớ

**Review code smell là hoạt động đánh giá rủi ro của cấu trúc phần mềm, không phải đánh giá phong cách hay năng lực cá nhân.** Hãy chỉ ra vị trí, input, dependency, test, lịch sử hoặc metric cụ thể; tách sự kiện khỏi suy luận; giải thích tác động; tìm phản chứng; rồi đề xuất bước nhỏ có thể kiểm chứng. Dùng mức severity phù hợp với hậu quả và độ chắc chắn. Khi thiếu bối cảnh, đặt câu hỏi; khi vấn đề vượt phạm vi PR, tạo follow-up có owner và trigger. **Một nhận xét tốt giúp tác giả và reviewer khác cùng kiểm tra một vấn đề kỹ thuật, ngay cả khi họ có phong cách viết code khác nhau.**
