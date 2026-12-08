# Nhận diện lớp hoặc thành phần quá ít giá trị (Lazy Class / Lazy Element)

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **Lazy Class** và **Lazy Element** như những dấu hiệu cấu trúc chưa đóng góp đủ giá trị để bù cho chi phí duy trì.
- Phân biệt **thành phần mỏng nhưng có vai trò rõ ràng** với thành phần chỉ làm trung gian không cần thiết.
- Đọc caller, phụ thuộc và lịch sử thay đổi để xác định **có thật sự tồn tại trách nhiệm riêng, hợp đồng riêng hay lý do thay đổi độc lập** không.
- Đánh giá mặt trái của việc gộp: làm **Long Method**, **Large Class**, **Feature Envy**, **Duplicate Code** hoặc **Shotgun Surgery** trở nên nghiêm trọng hơn.
- Chọn **Inline Class, Inline Method, Move Method, Collapse Hierarchy** hoặc giữ nguyên cấu trúc dựa trên test, ngữ cảnh và lợi ích bảo trì thực tế.

## 1. Lazy Class và Lazy Element là gì?

Trong thiết kế phần mềm, mỗi lớp, hàm hoặc tầng trừu tượng đều tạo ra một số **chi phí nhận thức và bảo trì**: người đọc phải tìm định nghĩa, hiểu hợp đồng, theo dõi các lời gọi và cập nhật phụ thuộc khi thay đổi. Chi phí ấy hợp lý khi thành phần cung cấp một giá trị đủ rõ, ví dụ:

- Che giấu một quyết định nghiệp vụ hoặc một thuật toán có thể thay đổi độc lập.
- Bảo vệ bất biến của dữ liệu, đơn vị tính hoặc kiểu định danh.
- Giới hạn phụ thuộc giữa tầng nghiệp vụ với dịch vụ ngoài.
- Định nghĩa hợp đồng dùng chung hoặc điểm mở rộng đang thực sự có nhu cầu.
- Làm cho các bước của một quy trình dễ hiểu và dễ kiểm thử.

**Lazy Class** là nghi vấn rằng một lớp hiện có **quá ít trách nhiệm hoặc giá trị riêng so với chi phí tồn tại của nó**. **Lazy Element** là cách nhìn rộng hơn: phương thức, lớp, abstraction, tầng kế thừa hoặc phần tử khác cũng có thể không còn cần thiết.

Cụm từ “lazy” ở đây **không nói về thái độ của lập trình viên**; đó là tên một nhóm code smell liên quan đến **tính hữu ích của cấu trúc**.

> Câu hỏi đúng không phải “Lớp này chỉ có mấy dòng?” mà là **“Nếu bỏ hoặc hợp nhất thành phần này, điều gì quan trọng sẽ mất đi?”**

Nếu câu trả lời là “không mất hợp đồng, bất biến, khả năng mở rộng hoặc sự tách biệt nào đáng kể”, thành phần có thể là ứng viên để tinh giản. Ngược lại, một lớp chỉ có vài dòng vẫn có thể ngăn lỗi nghiêm trọng.

### Phân biệt với một lỗi chức năng

Một lớp chuyển tiếp lời gọi không nhất thiết gây bug hôm nay. Nhưng nó có thể khiến việc sửa một phương thức phải đi qua nhiều tầng, tạo test giả lập không cần thiết hoặc khiến kiến trúc khó đọc. Do đó, **Lazy Class là giả thuyết về khả năng bảo trì**, không phải kết luận rằng mã đang cho kết quả sai.

## 2. Cấu trúc có chi phí gì, và giá trị được đo thế nào?

Mỗi thành phần mới có thể đem lại các loại chi phí:

| Chi phí | Biểu hiện thường gặp | Lợi ích có thể biện minh |
| --- | --- | --- |
| **Điều hướng mã** | Phải mở ba file để biết một lời gọi có làm gì khác ngoài chuyển tiếp không | Mỗi bước thể hiện một quyết định hoặc hợp đồng đáng hiểu |
| **Phụ thuộc và cấu hình** | Thêm constructor, DI registration, mock và wiring cho lớp không có vai trò riêng | Tách ranh giới hệ thống, vòng đời tài nguyên hoặc biến thể cần thiết |
| **Thay đổi API** | Đổi một phương thức phải cập nhật các wrapper gần như giống hệt | Wrapper ổn định giúp bảo vệ caller khỏi API bên ngoài thay đổi |
| **Kiểm thử** | Test nhiều lớp chỉ để xác nhận gọi tiếp một phương thức khác | Test một bất biến, hợp đồng hoặc biến đổi đầu vào/đầu ra có giá trị |
| **Vận hành** | Nhiều tầng có thể che giấu nơi xảy ra lỗi | Adapter giải quyết retry, tracing, transaction hoặc phân quyền thật |
| **Bảo trì dài hạn** | Một nơi sửa kéo theo đổi nhiều lớp trung gian | Thành phần có thể tiến hóa độc lập hoặc bảo vệ kiến trúc |

**Không phải số lớp càng ít càng tốt.** Nếu xóa một lớp nhỏ làm chính sách giá dính chặt vào HTTP client, chi phí về sau có thể tăng mạnh.

Để đánh giá giá trị, hãy hỏi: thành phần có **một vai trò được đặt tên và có thể kiểm chứng** không? Hay nó chỉ tồn tại vì người trước từng dự định mở rộng nhưng nhu cầu ấy không còn?

## 3. Các dấu hiệu cần điều tra

Không có dấu hiệu đơn lẻ nào đủ để quyết định xóa một lớp. Hãy kết hợp nhiều quan sát.

### 3.1. Phương thức chỉ chuyển tiếp không biến đổi gì

```java
final class ShippingFeeBridge {
    private final ShippingFeePolicy policy;

    ShippingFeeBridge(ShippingFeePolicy policy) {
        this.policy = policy;
    }

    long feeVnd(long eligibleSubtotalVnd) {
        return policy.feeVnd(eligibleSubtotalVnd);
    }
}
```

Lớp này chỉ nhận một số rồi gọi đúng một phương thức với cùng tham số, cùng kết quả. **Nếu** không có hợp đồng độc lập, xử lý lỗi, bảo vệ phụ thuộc hoặc nhu cầu mở rộng thật, đây là ứng viên Lazy Class.

Tuy nhiên, một wrapper tương tự có thể cần thiết nếu nó là **API ổn định công khai**, nơi thêm logging có kiểm soát, biên giao dịch, adapter đối tác hoặc một điểm hoán đổi implementation. Không thể kết luận chỉ từ thân hàm.

### 3.2. Lớp hoặc phương thức tồn tại chỉ vì một lần dùng

Một lớp chỉ có một caller có thể bị nghi ngờ. Nhưng **một caller không chứng minh không cần tách**. Một value object, lớp bảo vệ bất biến hoặc một parser phức tạp vẫn có giá trị dù chỉ được dùng ở một nơi.

Cần xem: nếu inline logic vào caller, caller có dễ hiểu hơn không? Hay sẽ tạo **Long Method** hoặc bắt caller phải biết chi tiết không thuộc trách nhiệm của nó?

### 3.3. Tầng kế thừa không đóng góp hành vi

```java
class ReportFormatter {
    String format(Report report) {
        return report.title();
    }
}

class DefaultReportFormatter extends ReportFormatter {
    // Không thêm trạng thái, hành vi hoặc hợp đồng khác.
}
```

Nếu lớp con không còn biểu diễn loại thực thể, điểm mở rộng hay chính sách nào, tầng kế thừa này có thể làm tăng chi phí điều hướng. **Collapse Hierarchy** là một lựa chọn cần cân nhắc.

Nhưng nếu framework cần subtype vì annotation, proxy, phân quyền, cấu hình hay hợp đồng serialization, việc gộp có thể làm thay đổi hành vi. Phải kiểm chứng nơi sử dụng và cơ chế runtime.

### 3.4. Abstraction chỉ mang tên chung chung

Tên `CommonProcessor`, `BaseHelper`, `GenericManager` hoặc `DataHandler` đôi khi cho biết người thiết kế chưa xác định một trách nhiệm cụ thể. Nếu lớp chỉ gọi qua lớp khác mà không thêm quyết định nào, việc đọc hệ thống có thể trở nên khó hơn.

Tên chung chung **không phải bằng chứng đủ**; một cổng tích hợp hoặc facade hợp lệ có thể có tên ngắn và hành vi tối thiểu.

### 3.5. “Chưa cần nhưng có thể cần sau”

Một lớp được tạo chỉ vì “sau này chắc sẽ thêm nhiều implementation”, “lỡ cần nhiều kiểu” hoặc “mỗi bước bắt buộc phải có interface” có thể liên quan đến **Speculative Generality**: trừu tượng hóa cho biến thể chưa có bằng chứng.

Điều này không có nghĩa phải loại mọi seam dự phòng. Trong hệ thống có yêu cầu test hoặc thay nhà cung cấp rõ ràng, một interface nhỏ có thể là **ranh giới kiến trúc thực**, dù hiện chỉ có một implementation.

## 4. Ví dụ chính: một tầng chuyển tiếp không có trách nhiệm riêng

Giả sử ứng dụng báo giá giao hàng có một chính sách phí cố định:

- Tổng tiền đủ điều kiện từ **500.000đ** được miễn phí vận chuyển.
- Dưới ngưỡng đó, phí vận chuyển là **30.000đ**.
- Tổng tiền hợp lệ là số nguyên VND không âm.

Đây chỉ là **chính sách minh họa**. Trong dự án thực phải xác nhận tổng trước/sau giảm giá, vùng giao hàng, thời điểm chốt phí và cách làm tròn.

### 4.1. Trước refactoring: nhiều bước gọi nhưng ít quyết định

```java
import java.util.Objects;

final class ShippingFeePolicy {
    long feeVnd(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;
    }
}

final class ShippingFeeBridge {
    private final ShippingFeePolicy policy;

    ShippingFeeBridge(ShippingFeePolicy policy) {
        this.policy = Objects.requireNonNull(policy);
    }

    long feeVnd(long eligibleSubtotalVnd) {
        return policy.feeVnd(eligibleSubtotalVnd);
    }
}

record Quote(long subtotalVnd, long shippingFeeVnd, long payableVnd) {}

final class CheckoutQuoteService {
    private final ShippingFeeBridge bridge;

    CheckoutQuoteService(ShippingFeeBridge bridge) {
        this.bridge = Objects.requireNonNull(bridge);
    }

    Quote quote(long eligibleSubtotalVnd) {
        long fee = bridge.feeVnd(eligibleSubtotalVnd);
        long payable = Math.addExact(eligibleSubtotalVnd, fee);
        return new Quote(eligibleSubtotalVnd, fee, payable);
    }
}
```

Ta thấy luồng gọi:

```mermaid
flowchart LR
    A["CheckoutQuoteService"] --> B["ShippingFeeBridge"]
    B --> C["ShippingFeePolicy"]
    C --> D["Quy tắc phí vận chuyển"]
```

Trong ví dụ đã giới hạn, `ShippingFeeBridge` không làm thêm gì: không đổi dữ liệu, không đặt tên cho một quyết định nghiệp vụ mới, không thêm invariant hoặc phân cách công nghệ ngoài. Để tìm cách tính phí, người đọc phải đi qua một lớp chỉ chuyển tiếp.

**Giả thuyết:** `ShippingFeeBridge` có thể là Lazy Class và việc cho `CheckoutQuoteService` dùng `ShippingFeePolicy` trực tiếp sẽ giảm một tầng không cần thiết.

### 4.2. Trước khi gộp, kiểm tra lời gọi và hợp đồng

Ngay cả với một lớp rất mỏng, cần xác nhận:

1. Có bao nhiêu caller dùng `ShippingFeeBridge`? Các caller ấy có dựa trên cùng hợp đồng không?
2. Lớp có được dùng ở **ranh giới module**, tạo public API, cấu hình DI, công cụ proxy hay serialization không?
3. Có quy tắc logging, caching, transaction, retry hoặc xử lý lỗi được cấu hình **bên ngoài** thân lớp không?
4. Có test hoặc hợp đồng đảm bảo nó hoạt động khác `ShippingFeePolicy` không?
5. Nếu chuyển caller sang `ShippingFeePolicy`, các tầng giao diện hoặc nghiệp vụ có bị phụ thuộc vào chi tiết hạ tầng không?

Nếu tất cả bằng chứng cho thấy lớp **chỉ là đường vòng**, có thể thử **Inline Class** hoặc loại một tầng forwarding theo cách nhỏ nhất.

### 4.3. Sau refactoring: đi thẳng đến nơi sở hữu quy tắc

```java
import java.util.Objects;

final class CheckoutQuoteService {
    private final ShippingFeePolicy policy;

    CheckoutQuoteService(ShippingFeePolicy policy) {
        this.policy = Objects.requireNonNull(policy);
    }

    Quote quote(long eligibleSubtotalVnd) {
        long fee = policy.feeVnd(eligibleSubtotalVnd);
        long payable = Math.addExact(eligibleSubtotalVnd, fee);
        return new Quote(eligibleSubtotalVnd, fee, payable);
    }
}
```

Lớp `ShippingFeePolicy` **vẫn tồn tại** vì nó sở hữu một quyết định nghiệp vụ rõ ràng; `CheckoutQuoteService` **vẫn tồn tại** vì nó tạo một kết quả báo giá theo use case. Chỉ tầng `ShippingFeeBridge`, trong ngữ cảnh giả định không có vai trò riêng, được bỏ.

Luồng sau khi cải thiện:

```mermaid
flowchart LR
    A["CheckoutQuoteService: tạo Quote"] --> B["ShippingFeePolicy: quyết định phí"]
```

Mục tiêu không phải tối thiểu hóa số lớp bằng mọi giá. Mục tiêu là **mỗi thành phần còn lại có lý do tồn tại dễ giải thích**.

### 4.4. Những điều không được thay đổi khi inline

Với cùng đầu vào hợp lệ, kết quả của `quote()` phải không đổi; với đầu vào âm, xử lý lỗi vẫn phải tương đương theo hợp đồng. Ngoài ra, trong dự án thật phải kiểm tra:

- API công khai hay plugin bên ngoài còn tham chiếu lớp cũ không.
- DI scope, interceptor, annotation và cấu hình runtime có đổi không.
- Cách tạo và hủy tài nguyên có phụ thuộc tầng cũ không.
- Exception, logging, metric hoặc trace được quan sát có khác không.
- Tính toán có bị gọi thêm/lặp lại, tác dụng phụ có bị thay đổi thứ tự không.

**Refactoring** là thay đổi cấu trúc mà giữ hành vi quan sát được theo hợp đồng đã xác nhận. Không nên nhân dịp này đổi ngưỡng miễn phí hoặc đổi logic báo giá; đó là **thay đổi nghiệp vụ** cần được kiểm chứng riêng.

## 5. Vì sao lớp nhỏ vẫn có thể rất có giá trị?

Một lớp vài dòng không mặc nhiên là Lazy Class. Có những vai trò mà **sự tồn tại của kiểu** chính là một phần giá trị.

### 5.1. Value object chặn nhầm lẫn về danh tính

```java
import java.util.Objects;
import java.util.UUID;

record OrderId(UUID value) {
    OrderId {
        Objects.requireNonNull(value, "orderId");
    }
}

record CustomerId(UUID value) {
    CustomerId {
        Objects.requireNonNull(value, "customerId");
    }
}
```

Hai kiểu chỉ vài dòng nhưng giúp trình biên dịch phân biệt `OrderId` và `CustomerId`. Nếu thay bằng cùng một `UUID`, việc truyền nhầm vị trí có thể lại trở nên hợp lệ về mặt kiểu.

**Giá trị của lớp:** ngữ nghĩa và an toàn kiểu, không phải số dòng logic.

### 5.2. Value object bảo vệ bất biến nghiệp vụ

Một kiểu `Money` có thể ngăn cộng tiền khác tiền tệ, bảo đảm cách làm tròn hoặc kiểm tra tràn số. Dù chỉ có constructor và vài phương thức, nó có thể tập trung một quy tắc từng bị lặp ở nhiều caller.

Nếu loại lớp để giảm số kiểu, có thể sinh ra **Primitive Obsession** hoặc **Duplicate Code**.

### 5.3. Adapter tách miền nghiệp vụ khỏi API bên ngoài

```java
interface PaymentGateway {
    PaymentReceipt charge(PaymentCommand command);
}
```

Interface trên chỉ có một phương thức, nhưng có thể là một **port** giúp tầng nghiệp vụ không biết SDK thanh toán cụ thể. Adapter thực hiện ánh xạ dữ liệu, ngoại lệ hoặc chính sách retry theo hợp đồng.

Nếu bỏ port để gọi trực tiếp SDK trong domain, ta có thể tăng coupling và khiến việc đổi đối tác phải sửa nhiều lớp. Cần xem ranh giới kiến trúc thật, không xóa một interface chỉ vì có đúng một phương thức.

### 5.4. Hợp đồng công khai và tính tương thích

Một facade mỏng đôi khi là **API ổn định** cho nhiều module hoặc khách hàng. Nó cho phép thay đổi implementation phía sau mà không bắt caller biết cấu trúc nội bộ. Chi phí giữ lớp có thể nhỏ hơn chi phí đổi API.

Đừng gộp nếu chưa biết có consumer ngoài repository, phiên bản thư viện, plugin hoặc cơ chế phản xạ nào phụ thuộc vào tên và signature hiện tại.

### 5.5. Bảo mật, giao dịch, quyền và giới hạn tầng

Một phương thức nhỏ có thể đánh dấu ranh giới bảo mật hoặc giao dịch thông qua annotation/framework:

```java
@RequirePermission("INVOICE_ISSUE")
Invoice issueInvoice(InvoiceDraft draft) {
    return invoiceIssuer.issue(draft);
}
```

Đây là **mã giả có annotation minh họa**; `RequirePermission` không phải annotation chuẩn của Java. Nếu runtime thực sự dùng annotation này để kiểm tra quyền, việc inline có thể **bỏ mất lớp bảo vệ**, dù thân hàm chỉ là một lời gọi.

Cũng vậy, interceptor, proxy, transaction boundary hoặc framework hook có thể tạo hành vi không thấy trong mã phương thức. Phải xem runtime và test thích hợp trước khi kết luận “lớp không làm gì”.

### 5.6. Lớp nhỏ biểu thị một loại trách nhiệm cần phát triển riêng

Một validator chỉ có một điều kiện hôm nay có thể vẫn là nơi phù hợp cho quy tắc đã được xác nhận, đặc biệt khi nó được dùng ở nhiều luồng và có hợp đồng riêng. Nhưng “có thể phát triển trong tương lai” đơn thuần **chưa đủ**; tốt hơn là chỉ ra nhu cầu hiện tại hoặc bằng chứng thay đổi thực tế.

## 6. Lazy Element có thể là phương thức, tầng hoặc abstraction

Vấn đề “ít giá trị” không chỉ xảy ra ở cấp lớp.

### 6.1. Phương thức chỉ bọc một lời gọi

```java
private long getShippingFee(long subtotalVnd) {
    return shippingFeePolicy.feeVnd(subtotalVnd);
}
```

Nếu phương thức chỉ có một caller trong cùng lớp, tên không làm rõ ý định hơn API gốc và không đại diện một bước riêng, có thể cân nhắc **Inline Method**.

Nhưng một phương thức một dòng như `ensureAuthorized()` có thể giữ một hợp đồng quan trọng, hoặc che việc xác thực ở mức trừu tượng phù hợp. Hãy hỏi **người đọc hiểu hơn hay kém đi** khi inline.

### 6.2. Tầng kế thừa không thêm giá trị

Nếu một subclass không thêm invariant, hành vi, loại nghiệp vụ hay hợp đồng runtime nào, có thể cân nhắc **Collapse Hierarchy**. Cần kiểm tra polymorphism, reflection, framework, serialization, dependency injection và khả năng tương thích trước khi xóa một subtype.

### 6.3. Interface không có biến thể hay ranh giới rõ

Một interface được tạo chỉ để có cặp `IThing` và `ThingImpl`, trong khi mọi caller đều là mã nội bộ ổn định và không có contract cần tách, có thể là abstraction thừa.

Tuy nhiên, **số implementation hiện tại** không quyết định một interface có hữu ích hay không. Một interface đơn lẻ vẫn có thể giữ sự tách biệt domain–infrastructure, tăng khả năng kiểm thử hợp đồng và giảm phụ thuộc.

### 6.4. Cấu hình hoặc wrapper chỉ đổi tên dữ liệu

Một class chỉ có getter/setter cho một primitive đôi khi chỉ làm dài đường đi. Nhưng một typed ID nhỏ vẫn tạo **ranh giới kiểu**, nên không thể lấy số getter làm thước đo duy nhất.

**Nguyên tắc:** đánh giá **hợp đồng và trách nhiệm**, không đếm số dòng trong lớp.

## 7. Phân biệt Lazy Class với các code smell gần nhau

Cùng một cấu trúc có thể gợi nhiều nghi vấn, nhưng việc đặt đúng câu hỏi sẽ giúp chọn refactoring.

| Smell | Câu hỏi chẩn đoán | Khác biệt quan trọng |
| --- | --- | --- |
| **Lazy Class** | Lớp này có mang đủ giá trị độc lập không? | Trọng tâm là *chi phí tồn tại so với giá trị* của lớp |
| **Lazy Element** | Hàm, lớp hoặc tầng trừu tượng này có còn cần thiết không? | Bao trùm nhiều loại phần tử ngoài lớp |
| **Middle Man** | Đối tượng có chủ yếu làm trung gian chuyển tiếp yêu cầu không? | Trọng tâm là *ủy quyền quá mức*; nhiều trường hợp trùng Lazy Class |
| **Speculative Generality** | Abstraction được dựng cho nhu cầu tương lai chưa có bằng chứng? | Trọng tâm là *khả năng mở rộng được dự đoán* hơn là giá trị hiện tại |
| **Data Class** | Lớp chỉ chứa dữ liệu và hành vi liên quan bị phân tán ở nơi khác? | DTO/value object có thể hợp lý; cần xem nơi sở hữu hành vi |
| **Long Method** | Hàm có trộn nhiều trách nhiệm hoặc quá khó hiểu? | Inline quá tay có thể tạo Long Method |
| **Large Class** | Lớp có quá nhiều lý do thay đổi? | Gộp nhiều Lazy Class vào một chỗ sai có thể tạo Large Class |
| **Feature Envy** | Logic có phụ thuộc quá mức vào dữ liệu của đối tượng khác? | Move Method phải tôn trọng ownership và ranh giới kiến trúc |
| **Duplicate Code** | Có cùng quyết định bị cài đặt nhiều nơi? | Bỏ abstraction chung sai cách có thể khiến logic bị sao chép |
| **Shotgun Surgery** | Một yêu cầu nhỏ có buộc sửa nhiều nơi vì trách nhiệm phân tán? | Gỡ tầng chuyển tiếp có thể giảm lan truyền signature, nhưng không sửa được mọi co-change |

Ví dụ một wrapper “thừa” và một facade “đúng” có thể **đều chỉ chuyển tiếp một lời gọi**. Phân biệt chúng cần biết **vai trò tại ranh giới và hậu quả khi thay đổi**, không chỉ nhìn method body.

## 8. Cách thu thập bằng chứng trước khi gộp

Hãy đặt giả thuyết có thể kiểm chứng:

> “`ShippingFeeBridge` chỉ chuyển tiếp `feeVnd` đến `ShippingFeePolicy`. Nếu bỏ bridge, caller có thể dùng policy trực tiếp mà không làm đổi kết quả, hợp đồng hay ranh giới module. Tôi sẽ kiểm tra tất cả nơi dùng bridge, cấu hình runtime, test và lịch sử thay đổi để xác định điều đó.”

### 8.1. Bằng chứng từ mã nguồn

Đi từ **lớp nghi vấn ra caller và dependency**, không chỉ đọc thân lớp:

1. **Public API:** lớp và phương thức có được gọi từ module hoặc hệ thống khác không?
2. **Điều gì diễn ra thật:** chuyển tiếp thuần túy hay còn kiểm tra, chuyển đổi, cache, retry, log, transaction, phân quyền?
3. **Sự tồn tại của contract:** interface có vai trò port hay điểm hoán đổi implementation không?
4. **Nơi sở hữu quyết định:** class nào thực sự kiểm tra bất biến và quyết định kết quả?
5. **Nếu gộp:** caller có phải biết nhiều chi tiết hơn hoặc phụ thuộc sai tầng không?
6. **Thay đổi API:** có constructor, factory, serializer hoặc framework phụ thuộc tên lớp cũ không?
7. **Có bản sao không:** việc xóa lớp có khiến nhiều caller phải tự lặp logic từng được bảo vệ ở một nơi không?

### 8.2. Bằng chứng từ test

Test cần kiểm chứng **hành vi và hợp đồng**, không chỉ khẳng định “gọi đúng một lần”:

- Với cùng đầu vào, kết quả và lỗi trước/sau có tương đương?
- Có bất biến hoặc side effect nào trước đây được bảo vệ tại tầng bị loại bỏ không?
- Các test tích hợp quan trọng (API, DI, serialization, transaction, authorization) có tiếp tục đạt không?
- Caller mới có phải dựng nhiều phụ thuộc hạ tầng hơn không?
- Việc giảm một lớp có giúp test use case trực tiếp hơn, hay làm mất seam để kiểm soát phụ thuộc ngoài?

Test xanh tại tầng unit **không chứng minh** rằng runtime proxy, plugin hoặc consumer ngoài vẫn hoạt động. Cần chọn các bài kiểm tra phù hợp với phạm vi ảnh hưởng.

### 8.3. Bằng chứng từ lịch sử thay đổi

Quan sát commit/PR (nếu có đủ dữ liệu):

- Lớp ra đời để giải quyết vấn đề nào? Vấn đề ấy còn tồn tại không?
- Trong các thay đổi gần đây, lớp có thêm bất biến, behavior hoặc xử lý lỗi riêng không?
- Có nhiều lần thay đổi API chỉ để sửa cùng một chữ ký qua lớp trung gian?
- Có bug hoặc quyết định kiến trúc cho thấy tầng này quan trọng?
- Có hợp đồng tương thích đã được ghi nhận, dù hiện chỉ có một implementation?

**Một lớp ít sửa không tự chứng minh nó vô ích**: boundary ổn định thường chính là điều mong muốn. Ngược lại, một lớp hay sửa có thể là wrapper đang phải cập nhật theo dependency phía sau, nhưng cũng có thể đang làm công việc tích hợp hợp lệ.

### 8.4. Chỉ số giúp ưu tiên điều tra

| Tín hiệu/chỉ số | Có thể gợi ý | Không tự chứng minh |
| --- | --- | --- |
| **LOC, số phương thức/trường** | Lớp rất nhỏ đáng xem xét | Lớp nhỏ không nhất thiết ít giá trị |
| **Tỷ lệ lời gọi chỉ chuyển tiếp** | Có thể có nhiều tầng không đưa ra quyết định | Adapter/facade cũng có thể chuyển tiếp có chủ đích |
| **Số tầng cần mở để hiểu một use case** | Chi phí điều hướng và hiểu mã | Ít tầng hơn chưa chắc đúng ranh giới |
| **Số implementation của interface** | Có thể phát hiện trừu tượng giả | Một implementation vẫn có thể là cổng kiến trúc |
| **Số nơi cấu hình/wiring** | Chi phí thêm tầng và dependency injection | Chi phí có thể xứng với bảo mật, transaction hoặc khả năng thay thế |
| **Các lần đổi chữ ký cùng nhau** | Dấu hiệu lớp trung gian tạo sửa lan rộng | Co-change cũng có thể do cập nhật hợp đồng hợp lệ |
| **Test chỉ xác nhận forwarding** | Có thể cho thấy ít hành vi riêng | Một boundary test vẫn có giá trị bảo vệ hợp đồng |
| **Lỗi hồi quy do sai tầng** | Có thể cho thấy kiến trúc đang gây khó bảo trì | Không thể quy nguyên nhân chỉ từ một bug |

Không có ngưỡng chung kiểu “dưới 10 dòng là Lazy Class” hoặc “một implementation là interface thừa”. **Chỉ số dùng để định vị; kết luận cần ngữ cảnh.**

## 9. Chọn kỹ thuật refactoring theo nguyên nhân

### 9.1. Inline Class — hợp nhất lớp không mang trách nhiệm riêng

Khi lớp chỉ bọc một thành phần khác mà không bảo vệ hợp đồng riêng, có thể chuyển field/method cần thiết sang nơi phù hợp, cho caller dùng trực tiếp nơi sở hữu hành vi, rồi bỏ lớp cũ **sau khi kiểm tra tương thích**.

Trong ví dụ `ShippingFeeBridge`, việc cho `CheckoutQuoteService` dùng `ShippingFeePolicy` trực tiếp có thể làm luồng rõ hơn. Nhưng không nên inline `ShippingFeePolicy` vào `CheckoutQuoteService`, vì policy có **quy tắc có tên** và có thể được dùng ở nhiều nơi.

### 9.2. Inline Method — bỏ một lớp gọi không mang thêm ý định

```java
long shippingFee(long totalVnd) {
    return policy.feeVnd(totalVnd);
}
```

Nếu phương thức chỉ gọi đúng một nơi và tên không rõ hơn, có thể thay call site bằng `policy.feeVnd(totalVnd)`. Tuy nhiên, nếu tên phương thức tạo thành API ổn định hoặc che một quyết định giao dịch, hãy giữ.

### 9.3. Collapse Hierarchy — bỏ tầng kế thừa không có hợp đồng riêng

Áp dụng khi subclass hoặc superclass được duy trì nhưng không còn cung cấp phân loại, hành vi, trạng thái hay seam hữu ích. Cần kiểm tra reflection, serialization, framework và API công khai, không chỉ phân tích kế thừa bằng mắt.

### 9.4. Move Method/Field — đưa hành vi về đúng nơi sở hữu

Nếu lớp nhỏ thực sự chỉ điều phối một quy tắc thuộc lớp khác, có thể di chuyển phần logic nhỏ đó tới đúng đối tượng hoặc policy. Không được chuyển hành vi qua ranh giới chỉ vì muốn xóa lớp: một domain entity không nên bị buộc phụ thuộc SDK bên ngoài chỉ để ít class hơn.

### 9.5. Giữ nguyên — khi sự tách biệt có giá trị

Giữ lớp nếu nó:

- Bảo vệ bất biến, đơn vị hoặc định danh có ý nghĩa.
- Là port/adapter giúp đảo chiều phụ thuộc hoặc tích hợp hệ thống ngoài.
- Là điểm giao dịch, kiểm tra quyền, xử lý lỗi hoặc hợp đồng có test.
- Giữ API ổn định cho consumer ngoài.
- Có trách nhiệm độc lập, dù mã hiện tại rất ít.

**Quyết định giữ nguyên có căn cứ cũng là một kết quả chẩn đoán tốt.**

## 10. Test trước và sau refactoring: ví dụ Java/JUnit

Với chính sách minh họa ở mục 4, những hành vi chính phải được bảo vệ:

| Đầu vào `eligibleSubtotalVnd` | Phí mong đợi | Tổng tiền báo giá | Mục đích test |
| ---: | ---: | ---: | --- |
| 0đ | 30.000đ | 30.000đ | Đầu vào nhỏ hợp lệ |
| 499.999đ | 30.000đ | 529.999đ | Sát dưới ngưỡng |
| 500.000đ | 0đ | 500.000đ | **Đúng ngưỡng** |
| 500.001đ | 0đ | 500.001đ | Sát trên ngưỡng |
| -1đ | Ngoại lệ | Không tạo báo giá | Bảo vệ điều kiện hợp lệ |

Test cho cấu trúc **sau** khi gỡ bridge:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CheckoutQuoteServiceTest {
    private final CheckoutQuoteService service =
        new CheckoutQuoteService(new ShippingFeePolicy());

    @Test
    void chargesFeeBelowThreshold() {
        Quote quote = service.quote(499_999L);

        assertEquals(30_000L, quote.shippingFeeVnd());
        assertEquals(529_999L, quote.payableVnd());
    }

    @Test
    void waivesFeeAtThreshold() {
        Quote quote = service.quote(500_000L);

        assertEquals(0L, quote.shippingFeeVnd());
        assertEquals(500_000L, quote.payableVnd());
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote(-1L)
        );
    }
}
```

**Điều test chứng minh:** với các tình huống được chọn, tính phí và trả báo giá phù hợp giả định nghiệp vụ. Nếu test tương tự đã tồn tại trước refactor, chúng giúp so sánh hành vi hai cấu trúc.

**Điều test chưa chứng minh:** API cũ không còn consumer ngoài; DI setup của ứng dụng không lỗi; các proxy/annotation đang hoạt động; tất cả luồng có side effect đều tương đương. Những phần này phải được kiểm tra bằng bài test tương ứng.

### Vì sao không chỉ viết test cho bridge?

Một test kiểu `verify(policy).feeVnd(total)` có thể chứng minh forwarding đúng nhưng ít nói về **giá trị nghiệp vụ**. Hãy ưu tiên test cho quyết định tính phí và hợp đồng báo giá; thêm test chuyển tiếp nếu lớp đó thực sự là boundary với hợp đồng cần giữ.

### Kiểm tra thay đổi cấu trúc, không đổi chính sách

Nếu đồng thời đổi ngưỡng miễn phí từ 500.000đ sang 700.000đ, đó là thay đổi hành vi nghiệp vụ. Để biết lỗi đến từ đâu, nên xác minh riêng:

1. Refactor bỏ tầng forwarding, **giữ nguyên** ngưỡng và expected value.
2. Thay đổi chính sách được phê duyệt, cập nhật test và dữ liệu chốt theo yêu cầu mới.

Đừng lấy việc “test xanh” sau khi đổi cả hai làm bằng chứng rằng việc xóa lớp không có tác động.

## 11. Cẩn trọng với “gộp cho gọn” dẫn đến smell khác

Một quyết định xóa Lazy Class có thể đúng ở một nơi nhưng gây hại ở nơi khác.

### 11.1. Gộp thành Long Method

Nếu inline hàng chục phương thức nhỏ có tên tốt vào một hàm điều phối, người đọc có thể phải theo dõi nhiều nhánh và chi tiết hạ tầng trong cùng thân hàm. Chỉ nên inline phương thức **không đóng góp trừu tượng có ý nghĩa**.

### 11.2. Gộp thành Large Class

Nếu đưa toàn bộ xử lý email, thanh toán, vận chuyển và báo cáo vào `OrderManager` để xóa những lớp nhỏ, ta có thể tạo một lớp **nhiều lý do thay đổi độc lập**.

Số file ít đi nhưng chi phí bảo trì tăng. Một ranh giới lớp chỉ đáng giữ nếu nó tương ứng với một trách nhiệm thật.

### 11.3. Tạo Feature Envy

Chuyển một phương thức từ service nhỏ vào entity chỉ vì “nơi đó có dữ liệu” có thể khiến entity phải gọi nhiều API bên ngoài hoặc hiểu kiến trúc tầng cao. Cần xác định trách nhiệm thật và hướng phụ thuộc đúng.

### 11.4. Nhân bản Duplicate Code

Nếu bỏ một policy được dùng chung rồi mỗi caller tự cài lại công thức, hệ thống sẽ có nhiều nơi sở hữu cùng quyết định. Đây có thể là **Duplicate Code** ở mức nghiệp vụ ngay cả khi các đoạn mã không giống hệt.

### 11.5. Gây Shotgun Surgery

Một lớp trung gian có thể làm đổi chữ ký lan qua nhiều wrapper; bỏ nó đúng cách giúp giảm chỗ sửa. Nhưng nếu các wrapper là những cổng API độc lập cần tương thích, xóa chúng có thể khiến một thay đổi bên ngoài tác động hàng loạt caller.

**Nguyên tắc đánh đổi:** giảm tầng vô nghĩa nhưng **không làm mất ranh giới giúp các trách nhiệm thay đổi độc lập**.

## 12. Quy trình chẩn đoán và ra quyết định

Có thể áp dụng quy trình sáu bước:

1. **Khoanh cấu trúc nghi vấn.** Ghi tên lớp/phương thức/tầng, caller, dependency và vai trò người thiết kế mong muốn.
2. **Tìm giá trị riêng.** Nó có bất biến, hợp đồng công khai, policy, boundary hay cơ chế runtime không? Nếu chỉ forwarding, điều đó có thật sự không mang ý nghĩa?
3. **Phát biểu giả thuyết có thể kiểm chứng.** “Nếu bỏ lớp này, luồng đọc ngắn hơn và hành vi không đổi vì không có trách nhiệm độc lập.”
4. **Thu thập bằng chứng.** Đọc caller, cấu hình DI, test, lịch sử PR/commit và những loại thay đổi thường gặp.
5. **Thử phương án nhỏ nhất.** Inline Method, Inline Class, Collapse Hierarchy, Move Method hoặc **giữ nguyên**; ghi ảnh hưởng tới tầng phụ thuộc và public API.
6. **Đánh giá sau thay đổi.** Người đọc có tìm được nơi sở hữu quyết định dễ hơn? Test và hợp đồng đạt? Có tăng Long Method, Large Class, Duplicate Code hoặc coupling không?

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Một lớp/phương thức rất mỏng"] --> B{"Có bất biến, hợp đồng, ranh giới hay hành vi riêng?"}
    B -->|"Có"| C["Giữ và làm rõ vai trò nếu cần"]
    B -->|"Chưa biết"| D["Đọc caller, runtime, test, lịch sử"]
    D --> B
    B -->|"Không"| E{"Nếu inline có gây sai tầng hoặc tăng trách nhiệm ở caller?"}
    E -->|"Có"| F["Xem lại nơi sở hữu hoặc giữ abstraction"]
    E -->|"Không"| G["Thử Inline / Collapse / Move phạm vi nhỏ"]
    G --> H{"Hành vi & hợp đồng được kiểm chứng?"}
    H -->|"Không"| I["Điều tra khác biệt, điều chỉnh hoặc hoàn tác"]
    H -->|"Có"| J["Đọc lại luồng & chi phí thay đổi"]
    J --> K["Dừng khi cấu trúc rõ và rủi ro chấp nhận được"]
```

Sơ đồ không phải thuật toán thay cho kỹ sư. Trong trường hợp một framework tự thêm hành vi ngoài thân phương thức, việc “chỉ forwarding” trong mã không đủ để đi thẳng tới bước inline.

## 13. Khi nào nên dừng thay vì tiếp tục xóa lớp?

Có thể dừng khi:

- Mỗi thành phần còn lại có một **lý do tồn tại ngắn gọn, kiểm chứng được**.
- Luồng chính dễ theo dõi, không có nhiều tầng chuyển tiếp không giải thích được.
- Một thay đổi nghiệp vụ đi đến đúng **nơi sở hữu**.
- Test cần thiết bảo vệ kết quả và ranh giới ảnh hưởng.
- Không xuất hiện phụ thuộc hạ tầng hoặc dữ liệu không liên quan ở tầng nghiệp vụ.
- Việc gộp thêm chỉ tiết kiệm vài dòng nhưng làm mất tên miền, bất biến, tính tương thích hoặc khả năng mở rộng có căn cứ.

Không nên đặt mục tiêu “không còn lớp dưới 10 dòng”. **Điểm dừng là khả năng đọc và thay đổi an toàn**, không phải tổng số class trong dự án.

### Mẫu ghi nhận một quyết định

```text
Nghi vấn:
  ShippingFeeBridge là Lazy Class.

Quan sát:
  Chỉ chuyển tiếp feeVnd, không thay đổi dữ liệu/hành vi ở source.
  Có một số caller nội bộ (cần kiểm chứng bằng tìm usage thực tế).

Bằng chứng cần xác nhận:
  Không có public consumer ngoài module.
  Không có annotation/proxy/transaction/authorization tại bridge.
  Không có yêu cầu versioning hoặc hợp đồng độc lập.
  Test feeVnd/Quote và cấu hình DI phù hợp đều đạt.

Phản chứng có thể xuất hiện:
  Bridge là API ổn định hoặc boundary cần bảo toàn.

Đề xuất:
  Nếu tất cả kiểm chứng đạt, bỏ bridge và cho QuoteService dùng policy.
  Nếu không, giữ lớp và ghi rõ vai trò.

Điểm dừng:
  Luồng gọi rõ, hành vi giữ nguyên, không tạo coupling sai tầng.
```

Bản ghi này **chỉ minh họa**. Không nên điền “đã xác nhận” hoặc “test PASS” nếu chưa thực sự kiểm tra dự án.

## 14. Những ngộ nhận phổ biến

1. **“Lớp dưới 20 dòng chắc chắn là Lazy Class.”** Một typed ID chỉ vài dòng vẫn có thể ngăn lỗi nhầm định danh.
2. **“Một implementation là interface thừa.”** Một port đơn lẻ có thể giữ ranh giới domain–infrastructure quan trọng.
3. **“Lớp forwarding luôn vô ích.”** Adapter, facade, transaction hoặc bảo mật có thể có hành vi ở ngoài thân phương thức.
4. **“Xóa class càng nhiều càng tốt.”** Có thể tạo Long Method, Large Class và phụ thuộc sai tầng.
5. **“Nếu ít commit thì lớp không cần thiết.”** Một hợp đồng ổn định có thể ít thay đổi chính vì thiết kế tốt.
6. **“Trùng chữ ký qua nhiều tầng nghĩa là Shotgun Surgery.”** Cần biết đây là forwarding thừa hay cập nhật contract hợp lệ.
7. **“Test unit xanh nghĩa là xóa boundary an toàn.”** Còn DI, proxy, serialization và consumer ngoài cần kiểm tra.
8. **“Gộp mọi lớp nhỏ vào một Utils.”** Chỉ chuyển sự mơ hồ thành một lớp chung nhiều trách nhiệm.
9. **“Xóa wrapper đồng nghĩa loại Duplicate Code.”** Nếu caller phải tự lặp quy tắc, lỗi bảo trì có thể tăng.
10. **“Tạo lớp vì chắc chắn tương lai sẽ cần.”** Nhu cầu giả định cần cân nhắc như một chi phí; chỉ giữ khi có lý do thực tế hoặc một hợp đồng có chủ đích.

## 15. Bài tập vận dụng

### Tình huống A — Một value object hai dòng

```java
record CustomerId(long value) {}
```

Các phương thức trong hệ thống cũng dùng `OrderId` dạng `long`.

**Câu hỏi:** `CustomerId` có phải Lazy Class chỉ vì hai dòng? Bạn sẽ kiểm chứng rủi ro truyền nhầm ID, cách parse và quy tắc hợp lệ thế nào?

**Gợi ý:** kiểu định danh riêng có thể rất giá trị vì **an toàn kiểu**. Nó cũng có thể cần bổ sung bất biến, nhưng không phải mọi wrapper đều thừa.

### Tình huống B — Service chỉ forwarding nhưng có security annotation

```java
@RequirePermission("REFUND")
RefundReceipt refund(RefundRequest request) {
    return refundEngine.refund(request);
}
```

**Câu hỏi:** Bạn có thể inline và xóa phương thức này ngay không? Những bằng chứng runtime và test tích hợp nào cần có trước?

**Gợi ý:** đoạn mã giả định annotation được framework thực thi. Nếu bỏ method làm mất kiểm tra quyền, thay đổi không còn là refactoring giữ hành vi.

### Tình huống C — Hai lớp mỏng ở ranh giới tích hợp

Một hệ thống có `PaymentGateway` interface một phương thức và một adapter dịch API thanh toán bên ngoài. Cả hai đều khá ngắn; chỉ có một nhà cung cấp.

**Câu hỏi:** Hai thành phần này đang bảo vệ hợp đồng nào? Nếu bỏ interface và cho domain gọi SDK trực tiếp, những loại thay đổi nào sẽ lan qua hệ thống?

**Gợi ý:** cần xét coupling, test, thay nhà cung cấp, cách xử lý lỗi và hướng phụ thuộc. Số implementation không phải tiêu chí đủ.

### Tình huống D — Tầng kế thừa không đóng góp gì

```java
class BaseReportPrinter {
    void print(Report report) {
        // In theo hợp đồng hiện tại.
    }
}

class RegularReportPrinter extends BaseReportPrinter {}
```

**Câu hỏi:** Có nên Collapse Hierarchy? Những nơi nào có thể dựa vào kiểu `RegularReportPrinter`, ví dụ DI, serializer, public API hay factory?

**Gợi ý:** nếu không có hợp đồng riêng hoặc nhu cầu kỹ thuật, gộp có thể hợp lý. Nếu runtime sử dụng tên subtype, cần chuyển đổi an toàn.

### Bài tập tổng hợp — Đề xuất có bằng chứng

Một dự án có `OrderFeeFacade` gọi `FeeCoordinator`, rồi lớp này gọi `ShippingFeePolicy`. Hai lớp đầu chỉ có một số phương thức chuyển tiếp. Hãy lập bảng:

| Thành phần | Giá trị thực sự đóng góp | Bằng chứng cần thu thập | Quyết định tạm thời |
| --- | --- | --- | --- |
| `OrderFeeFacade` | ? | Public caller, hợp đồng, cấu hình | Giữ / inline / điều tra tiếp |
| `FeeCoordinator` | ? | Logic phối hợp, biến đổi, side effect | Giữ / inline / điều tra tiếp |
| `ShippingFeePolicy` | ? | Quy tắc nghiệp vụ, test, lịch sử | Giữ / tách / điều tra tiếp |

Sau đó mô tả một thay đổi nhỏ (ví dụ đổi ngưỡng miễn phí vận chuyển) trước và sau khi tinh giản. Chứng minh **ít tầng hơn không làm mất một quyết định hoặc boundary cần thiết**, và nêu rõ điều kiện nào khiến bạn **không** xóa lớp.

## Ghi nhớ

**Lazy Class / Lazy Element là nghi vấn về giá trị của một cấu trúc so với chi phí duy trì, không phải lỗi vì ít dòng.** Một lớp chuyển tiếp không có hợp đồng riêng có thể được inline, nhưng lớp rất nhỏ bảo vệ bất biến, kiểu dữ liệu, quyền truy cập hoặc ranh giới tích hợp vẫn đáng giữ. Hãy đọc caller, test, cấu hình runtime và lịch sử thay đổi trước khi chọn **Inline Class, Inline Method, Collapse Hierarchy, Move Method** hoặc giữ nguyên. Mục tiêu là trách nhiệm rõ, dễ bảo trì và ít phụ thuộc vô nghĩa — không phải xóa tối đa số lớp.
