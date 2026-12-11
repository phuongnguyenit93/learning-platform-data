# Phân biệt tương thích mã nguồn, nhị phân và hành vi

Khi nâng cấp một thư viện, việc ứng dụng biên dịch thành công chưa chứng minh rằng phiên bản mới an toàn để sử dụng. Một thay đổi có thể giữ cho mã nguồn cũ biên dịch được nhưng làm hỏng các binary đã biên dịch trước đó; hoặc giữ nguyên cả API và liên kết nhị phân nhưng thay đổi hành vi mà chương trình dựa vào. Ba khía cạnh cần được đánh giá riêng là **tương thích mã nguồn (source compatibility), tương thích nhị phân (binary compatibility/ABI compatibility) và tương thích hành vi (behavioral compatibility)**.

Phân biệt các khía cạnh này giúp đội phát triển chọn đúng cách kiểm tra khi thay thư viện, framework hoặc phiên bản dependency. Nó cũng giúp tránh đánh giá quá lạc quan dựa trên một lần build: source compatibility bảo vệ quá trình biên dịch lại, binary compatibility bảo vệ các artifact đã biên dịch, còn behavioral compatibility bảo vệ những cam kết mà caller quan sát được khi chạy.

Trong thiết kế liên kết lỏng, hợp đồng thư viện là ranh giới giữa module cung cấp và module sử dụng. Hợp đồng tốt giới hạn những chi tiết mà consumer cần biết, giữ ổn định chữ ký và ngữ nghĩa quan trọng, đồng thời cho phép implementation bên trong tiến hóa. Sau bài học này, bạn có thể:

- Phân biệt source compatibility, binary compatibility và behavioral compatibility.
- Dự đoán tác động của thay đổi API Java đối với mã nguồn và bytecode đã biên dịch.
- Nhận diện các thay đổi giữ chữ ký nhưng làm thay đổi hành vi.
- Đánh giá ABI, dependency bắc cầu và ảnh hưởng của nâng cấp thư viện.
- Dùng versioning và SemVer như tín hiệu quản lý thay đổi, không xem đó là bằng chứng tương thích tuyệt đối.
- Thiết kế kiểm thử compile-time, binary compatibility và contract/behavior tests phù hợp.

## 1. Ba câu hỏi khác nhau khi nâng cấp thư viện

Giả sử ứng dụng dùng thư viện `PaymentClient`. Phiên bản 1 cung cấp:

```java
public interface PaymentClient {
    PaymentResult charge(PaymentRequest request);
}
```

Consumer biên dịch mã của mình với phiên bản 1, tạo ra file `.class` rồi triển khai ứng dụng. Khi phiên bản 2 của thư viện xuất hiện, cần trả lời ba câu hỏi:

1. **Source compatibility:** nếu lấy mã nguồn consumer cũ và biên dịch lại với thư viện phiên bản 2, mã có tiếp tục biên dịch mà không cần sửa không?
2. **Binary compatibility:** nếu giữ nguyên file `.class` đã biên dịch với phiên bản 1 và chỉ thay thư viện bằng phiên bản 2, JVM có thể liên kết và chạy chương trình không?
3. **Behavioral compatibility:** khi chương trình chạy với phiên bản 2, các kết quả, lỗi, tác dụng phụ và cam kết mà consumer dựa vào có còn đúng không?

```mermaid
flowchart TD
    Change[Thay đổi thư viện] --> Source[Source compatibility\nBiên dịch lại mã cũ?]
    Change --> Binary[Binary compatibility\nChạy binary cũ?]
    Change --> Behavior[Behavioral compatibility\nHành vi quan sát có giữ?]
    Source --> Decision[Đánh giá nâng cấp]
    Binary --> Decision
    Behavior --> Decision
```

Ba câu hỏi liên quan nhưng không thay thế nhau. Một thư viện có thể tương thích mã nguồn nhưng không tương thích nhị phân; hoặc tương thích cả hai nhưng thay đổi ngữ nghĩa khiến ứng dụng chạy sai.

## 2. Tương thích mã nguồn (Source Compatibility)

Một phiên bản thư viện tương thích mã nguồn khi mã nguồn consumer đã hợp lệ với phiên bản cũ vẫn có thể được biên dịch với phiên bản mới mà không cần sửa đổi để thích ứng với API mới.

Ví dụ, phiên bản cũ có:

```java
public class PriceFormatter {
    public String format(Money amount) {
        return amount.toString();
    }
}
```

Consumer sử dụng:

```java
String label = formatter.format(total);
```

Nếu thư viện phiên bản mới xóa `format(Money)` hoặc đổi tên thành `render(Money)`, consumer cũ sẽ không biên dịch được khi biên dịch lại. Đây là source-incompatible change.

Source compatibility thường bị ảnh hưởng bởi:

- Xóa hoặc đổi tên class, method, constructor, field hoặc package công khai.
- Thay đổi kiểu tham số hoặc kiểu trả về theo cách mã cũ không còn gọi được.
- Thêm checked exception vào chữ ký khiến caller phải bắt hoặc khai báo exception.
- Thay đổi generic bounds hoặc overload làm lời gọi cũ trở nên mơ hồ.
- Giảm mức truy cập khiến consumer không còn truy cập được API.
- Thay đổi annotation hoặc quy tắc code generation mà consumer phụ thuộc khi biên dịch.

Không phải mọi thay đổi API đều phá source compatibility. Thêm một method overload có thể giữ mã cũ biên dịch, nhưng cũng có thể làm lời gọi trước đây mơ hồ hoặc chọn overload khác khi biên dịch lại. Vì vậy cần kiểm tra bằng consumer source thật, không chỉ nhìn diff chữ ký.

## 3. Tương thích nhị phân (Binary Compatibility và ABI)

Binary compatibility mô tả khả năng các artifact đã biên dịch với phiên bản cũ tiếp tục liên kết và chạy với phiên bản thư viện mới mà không cần biên dịch lại consumer. Trong Java, bytecode tham chiếu đến class, method và field theo các thông tin liên kết như tên class, tên member và descriptor.

Ví dụ, bytecode cũ có thể tham chiếu tới method `format(Money): String`. Nếu thư viện mới xóa method đó hoặc thay đổi descriptor, JVM có thể không tìm thấy member mà binary đang yêu cầu và ném lỗi linkage như `NoSuchMethodError` khi đường code được thực thi.

Một số thay đổi có nguy cơ phá binary compatibility:

- Xóa method hoặc field mà binary cũ tham chiếu.
- Đổi tên class, method hoặc field.
- Thay đổi kiểu tham số hoặc kiểu trả về làm thay đổi method descriptor.
- Thay đổi class thành interface hoặc ngược lại.
- Giảm khả năng truy cập của member cần thiết.
- Thay đổi quan hệ kế thừa hoặc interface theo cách làm linkage cũ không còn hợp lệ.
- Xóa constructor mà binary cũ đang gọi.

Ví dụ, phiên bản 1:

```java
public class TaxCalculator {
    public Money calculate(Money netAmount) {
        return ...;
    }
}
```

Nếu phiên bản 2 đổi kiểu trả về thành `TaxBreakdown`, mã nguồn consumer có thể được sửa để biên dịch lại, nhưng binary cũ vẫn yêu cầu method descriptor có kiểu trả về `Money`. JVM không tìm được member đúng descriptor và có thể phát sinh `NoSuchMethodError`.

Java không cho phép overload hai method chỉ khác kiểu trả về trong cùng một class, nhưng kiểu trả về vẫn là một phần của method descriptor ở cấp JVM. Vì thế, đổi return type là thay đổi có ý nghĩa với binary linkage.

ABI (Application Binary Interface) là khái niệm rộng hơn, mô tả các quy tắc ở mức nhị phân giữa các thành phần như calling convention, layout, symbol và kiểu dữ liệu. Với Java/JVM, binary compatibility thường được phân tích qua bytecode và linkage; với native library, ABI còn có thể bao gồm layout struct, symbol export, calling convention và quy ước quản lý bộ nhớ.

## 4. Tương thích hành vi (Behavioral Compatibility)

Một thư viện tương thích hành vi khi các chương trình hợp lệ sử dụng API tiếp tục quan sát được những kết quả và cam kết phù hợp với hợp đồng trước đó. Hành vi bao gồm nhiều điều hơn giá trị trả về:

- Kết quả nghiệp vụ và quy tắc tính toán.
- Loại lỗi/exception và điều kiện phát sinh.
- Side effect, thứ tự thao tác và tính nguyên tử.
- Quy tắc null, giá trị mặc định và xử lý dữ liệu biên.
- Tính nhất quán, idempotency và thread-safety nếu đã được cam kết.
- Độ chính xác, đơn vị, quy tắc làm tròn và cách diễn giải thời gian.
- Hiệu năng hoặc giới hạn tài nguyên nếu chúng là một phần của hợp đồng/SLO.

Ví dụ, `TaxCalculator.calculate()` vẫn giữ nguyên tên, tham số và kiểu trả về. Phiên bản mới biên dịch và liên kết bình thường, nhưng thay đổi cách làm tròn từ làm tròn từng dòng hóa đơn sang làm tròn tổng cuối cùng. Kết quả có thể chênh lệch một đơn vị tiền nhỏ. Đây là thay đổi hành vi dù source và binary compatibility vẫn được giữ.

Một ví dụ khác: method `findCustomer(id)` trước đây trả `Optional.empty()` khi không có khách hàng; phiên bản mới ném `CustomerNotFoundException`. Chữ ký Java có thể không đổi, nhưng caller đang dựa vào cách biểu diễn absence cũ sẽ có hành vi khác.

Thay đổi hành vi có thể phá vỡ consumer mà không có lỗi biên dịch hoặc linkage. Vì vậy, đọc API diff hoặc chạy compiler không đủ để đánh giá nâng cấp.

## 5. Bảng so sánh ba loại tương thích

| Khía cạnh | Câu hỏi kiểm tra | Đối tượng được bảo vệ | Ví dụ lỗi |
|---|---|---|---|
| Source compatibility | Mã nguồn cũ có biên dịch lại được không? | Developer và consumer source | Method bị xóa làm compile error |
| Binary compatibility | Binary cũ có liên kết/chạy được với thư viện mới không? | Artifact đã biên dịch và runtime linkage | `NoSuchMethodError`, `NoSuchFieldError`, `AbstractMethodError` |
| Behavioral compatibility | Chương trình có giữ kết quả và cam kết quan sát được không? | Logic và kỳ vọng runtime của consumer | Quy tắc làm tròn, exception hoặc side effect thay đổi |

Một thay đổi có thể thuộc nhiều nhóm. Ví dụ xóa method thường phá cả source và binary compatibility. Đổi cách xử lý null có thể giữ cả source và binary compatibility nhưng phá behavioral compatibility.

## 6. Ví dụ: thêm overload có thể ảnh hưởng source nhưng không nhất thiết ảnh hưởng binary cũ

Giả sử phiên bản 1 có:

```java
public class MessageSender {
    public void send(String message) {
        // Gửi message.
    }
}
```

Consumer biên dịch:

```java
sender.send(null);
```

Phiên bản 2 thêm overload:

```java
public void send(String message) { ... }
public void send(URI destination) { ... }
```

Khi biên dịch lại, lời gọi `send(null)` trở nên mơ hồ vì `null` có thể phù hợp với cả `String` và `URI`. Source compatibility bị ảnh hưởng dù method cũ vẫn còn.

Binary cũ đã được biên dịch trước đó vẫn chứa lời gọi tới descriptor của `send(String)`, nên có thể tiếp tục liên kết nếu method đó vẫn được giữ nguyên. Đây là ví dụ cho thấy một thay đổi có thể phá source compatibility nhưng không phá binary compatibility.

Khi thiết kế API, tránh thêm overload khiến các lời gọi phổ biến trở nên mơ hồ. Có thể dùng tên method khác nhau như `sendText()` và `sendTo()` hoặc kiểu wrapper rõ nghĩa.

## 7. Thay đổi interface và default method

Thay đổi interface công khai cần đánh giá cả consumer source lẫn binary. Nếu thêm một abstract method vào interface, class triển khai cũ khi biên dịch lại thường phải cung cấp implementation mới; nếu binary cũ chạy với interface mới và gọi method đó trên implementation không có method phù hợp, runtime có thể phát sinh `AbstractMethodError`.

Java 8 bổ sung default method để interface có thể cung cấp hành vi mặc định:

```java
public interface Auditable {
    default String auditCategory() {
        return "GENERAL";
    }
}
```

Default method thường giúp bổ sung capability mà không buộc mọi implementation cũ phải khai báo method ngay. Tuy nhiên, nó không bảo đảm an toàn trong mọi trường hợp:

- Class triển khai có thể đã có method cùng chữ ký với ý nghĩa khác.
- Hai interface cha có thể cung cấp default method xung đột.
- Hành vi mặc định có thể không phù hợp với mọi implementation.
- Consumer source có thể gặp vấn đề khi biên dịch lại do quy tắc kế thừa hoặc overload.

Chỉ thêm default method khi có hành vi mặc định hợp lý với mọi implementation thuộc hợp đồng. Nếu không, cân nhắc interface capability riêng hoặc một adapter/extension point khác.

## 8. Thay đổi exception và lỗi

Trong Java, checked exception được khai báo trong source signature nhưng không nằm trong JVM method descriptor theo cách kiểu tham số/return type được mã hóa. Vì vậy, thêm checked exception có thể làm source consumer không biên dịch lại được, dù binary cũ vẫn có thể liên kết. Khi chạy, exception mới vẫn có thể xuất hiện và làm thay đổi hành vi.

Ví dụ, phiên bản cũ:

```java
public Receipt issue(Invoice invoice) {
    ...
}
```

Phiên bản mới khai báo:

```java
public Receipt issue(Invoice invoice) throws TaxServiceUnavailableException {
    ...
}
```

Consumer source cũ có thể phải thêm `try/catch` hoặc `throws`. Binary cũ có thể liên kết, nhưng nếu exception mới thực sự được ném, caller có thể không xử lý nó như mong đợi.

Đổi loại exception runtime, thay status code hoặc thay điều kiện lỗi cũng có thể là behavioral breaking change dù không làm đổi descriptor. Hãy mô tả lỗi trong hợp đồng, giữ nguyên phân loại lỗi đã công bố hoặc cung cấp migration rõ ràng.

## 9. Thay đổi hành vi của collection, ordering và null

Các thay đổi nhỏ trong implementation có thể làm consumer dựa vào hành vi cũ bị lỗi:

- Collection trước đây giữ insertion order nhưng phiên bản mới trả thứ tự không xác định.
- API trước đây chấp nhận `null` để biểu thị “không lọc” nhưng phiên bản mới từ chối null.
- Một method trước đây trả bản sao mutable, nay trả collection immutable khiến caller không thể sửa.
- Cache trước đây trả dữ liệu mới sau khi ghi, nay có eventual consistency.
- Method trước đây thread-safe, nay dùng shared mutable state không được đồng bộ.
- Một thao tác trước đây atomic, nay cập nhật một phần trước khi ném exception.

Nếu hợp đồng chưa từng cam kết thứ tự hoặc mutability, thay đổi có thể không phải breaking change về mặt chính thức; nhưng consumer có thể đã dựa vào hành vi quan sát được. Contract test và tài liệu cần làm rõ phần nào là cam kết được hỗ trợ, phần nào chỉ là chi tiết implementation không được bảo đảm.

Để giảm coupling, hãy công bố semantics cần thiết và tránh để consumer phụ thuộc vào cấu trúc nội bộ như loại collection cụ thể, thứ tự tình cờ hoặc trạng thái cache không được cam kết.

## 10. Tương thích mã nguồn không đồng nghĩa với tương thích hành vi

Một thay đổi có thể biên dịch lại thành công nhưng khiến kết quả khác:

```java
public Money calculateFee(Shipment shipment) {
    // Phiên bản 1: tính phí dựa trên trọng lượng thực.
    return rate.multiply(shipment.actualWeight());
}
```

Phiên bản 2 giữ nguyên method nhưng đổi sang trọng lượng quy đổi thể tích khi lớn hơn:

```java
public Money calculateFee(Shipment shipment) {
    Weight billable = max(shipment.actualWeight(), shipment.volumetricWeight());
    return rate.multiply(billable);
}
```

Consumer source vẫn biên dịch, binary vẫn liên kết, nhưng hóa đơn có thể tăng. Nếu hợp đồng trước đó cam kết tính theo trọng lượng thực, đây là behavioral breaking change.

Thay đổi này có thể là yêu cầu nghiệp vụ đúng, nhưng cần được phát hành như thay đổi hợp đồng có thông báo, cấu hình hoặc versioning phù hợp. Không nên xem nó là refactor nội bộ chỉ vì chữ ký không đổi.

## 11. Semantic versioning là tín hiệu, không phải bằng chứng

Semantic Versioning (SemVer) dùng cấu trúc `MAJOR.MINOR.PATCH` để truyền đạt mức độ thay đổi theo hợp đồng công khai:

- **PATCH:** sửa lỗi tương thích với API đã công bố, không thêm breaking change.
- **MINOR:** bổ sung chức năng theo cách tương thích ngược.
- **MAJOR:** có thay đổi phá vỡ tương thích và cần consumer điều chỉnh.

Ví dụ `2.4.1` lên `2.5.0` thường biểu thị thêm chức năng tương thích; `2.5.0` lên `3.0.0` báo hiệu thay đổi lớn có thể yêu cầu migration.

Tuy nhiên, SemVer chỉ hữu ích khi nhà phát hành xác định rõ public API và tuân thủ quy tắc. Một thư viện có thể tăng PATCH nhưng vô tình đổi hành vi; một thư viện nội bộ có thể không dùng SemVer; một dependency bắc cầu có thể thay đổi mà version trực tiếp của ứng dụng không đổi. Hãy dùng version number như thông tin đầu vào, sau đó kiểm tra release notes, API diff, binary compatibility và hành vi.

Với thư viện chưa đạt 1.0.0, quy ước SemVer có thể cho phép thay đổi thường xuyên hơn tùy chính sách dự án. Đọc chính sách versioning của chính thư viện thay vì mặc định rằng mọi minor release đều tương thích.

## 12. Dependency bắc cầu làm thay đổi bề mặt tương thích

Một thư viện trực tiếp có thể nâng cấp dependency bắc cầu. Ví dụ, ứng dụng phụ thuộc `reporting-sdk`, còn SDK phụ thuộc `json-parser`. Khi nâng `reporting-sdk`, phiên bản `json-parser` được giải quyết có thể thay đổi dù ứng dụng không khai báo nó trực tiếp.

```mermaid
flowchart TD
    App[Application] --> SDK[reporting-sdk]
    SDK --> Parser[json-parser]
    SDK --> Http[http-client]
    App --> Domain[domain-model]
```

Thay đổi dependency bắc cầu có thể gây:

- Xung đột version hoặc classpath.
- `NoSuchMethodError`/`ClassNotFoundException` do runtime dùng version khác với lúc compile.
- Thay đổi TLS, timeout, serialization hoặc retry mặc định.
- Thay đổi transitive API mà consumer vô tình sử dụng trực tiếp.
- Khác biệt giữa môi trường local, CI và production do dependency resolution không khóa.

Không nên sử dụng trực tiếp class của dependency bắc cầu nếu thư viện chính không công bố nó như một phần public API. Nếu consumer cần dependency đó, hãy khai báo trực tiếp và quản lý version rõ ràng hoặc bọc nó sau adapter nội bộ.

## 13. Compile classpath và runtime classpath

Một ứng dụng có thể biên dịch thành công nhưng chạy lỗi nếu classpath khi chạy khác với classpath khi biên dịch. Ví dụ, consumer biên dịch với phiên bản thư viện có method mới, nhưng production lại nạp phiên bản cũ từ một dependency khác.

Các lỗi thường gặp:

- `NoClassDefFoundError`: class cần thiết không có mặt khi runtime nạp hoặc khởi tạo.
- `ClassNotFoundException`: cơ chế tải class không tìm thấy tên class được yêu cầu.
- `NoSuchMethodError`: binary tham chiếu method descriptor không tồn tại trong class được nạp.
- `NoSuchFieldError`: binary tham chiếu field không tồn tại.
- `AbstractMethodError`: runtime gặp lời gọi method cần implementation nhưng không tìm thấy implementation phù hợp.
- `IncompatibleClassChangeError`: cấu trúc class/interface hoặc quan hệ binary thay đổi không tương thích.

Các lỗi này thường là linkage/runtime errors, không phải lỗi compiler source. Hãy kiểm tra dependency tree, resolved runtime artifacts, classloader và đóng gói ứng dụng. Với ứng dụng Java, Gradle/Maven dependency insight hoặc dependency tree giúp xác định version thực sự được chọn.

## 14. Kiểm soát dependency và version trong ứng dụng

Để giảm rủi ro nâng cấp:

- Khai báo dependency trực tiếp mà ứng dụng thực sự sử dụng.
- Dùng dependency constraints, BOM hoặc version catalog để quản lý nhóm thư viện liên quan.
- Khóa hoặc ghi nhận resolved dependency versions trong quy trình build/release khi phù hợp.
- Kiểm tra dependency tree và xung đột khi nâng cấp.
- Tránh ép version bằng resolution rule tùy tiện nếu chưa xác minh tương thích.
- Cập nhật các thư viện liên quan theo một ma trận được kiểm thử.
- Theo dõi security update nhưng chạy bộ kiểm thử tương thích trước khi phát hành.

Không nên giữ dependency cũ vô thời hạn chỉ vì sợ thay đổi. Phiên bản cũ có thể chứa lỗ hổng bảo mật hoặc lỗi đã được sửa. Mục tiêu là nâng cấp có kiểm soát bằng hợp đồng, kiểm thử và kế hoạch rollback.

## 15. Thiết kế facade/adapter để giảm ảnh hưởng của thư viện ngoài

Nếu nhiều module nghiệp vụ sử dụng trực tiếp API của một thư viện vendor, thay thư viện có thể làm thay đổi lan rộng. Một facade hoặc adapter nội bộ có thể tạo hợp đồng ổn định hơn:

```java
public interface DocumentRenderer {
    RenderedDocument render(Document document, RenderOptions options);
}
```

Adapter phụ thuộc vào thư viện cụ thể:

```java
final class VendorDocumentRenderer implements DocumentRenderer {
    private final VendorPdfEngine engine;

    VendorDocumentRenderer(VendorPdfEngine engine) {
        this.engine = engine;
    }

    @Override
    public RenderedDocument render(Document document, RenderOptions options) {
        VendorResult result = engine.createPdf(
            mapDocument(document),
            mapOptions(options)
        );
        return mapResult(result);
    }
}
```

Module nghiệp vụ chỉ phụ thuộc vào `DocumentRenderer`. Khi nâng cấp hoặc thay vendor, phần chuyển đổi tập trung trong adapter. Đây là ứng dụng của encapsulation và Dependency Inversion: chi tiết thư viện nằm sau hợp đồng do ứng dụng sở hữu.

Không nên tạo wrapper chỉ để đổi tên mọi method mà không che giấu semantics hoặc giảm phạm vi thay đổi. Adapter có giá trị khi nó cô lập kiểu vendor, exception, lifecycle, configuration hoặc hành vi dễ biến động.

## 16. Kiểm thử source compatibility

Để kiểm tra mã nguồn consumer có biên dịch với phiên bản thư viện mới hay không, hãy duy trì một bộ consumer fixture đại diện cho cách API được sử dụng:

1. Lấy mã nguồn mẫu được viết với public API đã hỗ trợ.
2. Biên dịch fixture với phiên bản thư viện mới.
3. Không sửa fixture chỉ để làm build xanh; nếu cần sửa, ghi nhận thay đổi có thể phá source compatibility.
4. Bao gồm các lời gọi overload, generic, lambda, method reference và null literal có nguy cơ mơ hồ.
5. Kiểm tra cả consumer dùng annotation processor hoặc code generation nếu thư viện cung cấp các công cụ đó.

Một source compatibility test không cần kiểm tra toàn bộ ứng dụng. Nó nên đại diện cho các cách dùng API công khai mà nhà phát hành cam kết hỗ trợ.

## 17. Kiểm thử binary compatibility

Binary compatibility test cần so sánh public/protected API hoặc chạy artifact đã biên dịch với thư viện mới.

Các cách thực hiện:

- Dùng công cụ API/ABI checker để so sánh public class, method, field, constructor và hierarchy giữa hai phiên bản.
- Biên dịch một consumer fixture với phiên bản cũ, lưu `.class`, sau đó chạy fixture với phiên bản thư viện mới mà không biên dịch lại.
- Kiểm tra các module plugin hoặc ứng dụng triển khai độc lập vốn không thể nâng cấp đồng thời.
- Chạy trên đúng runtime/JDK và classloader gần với môi trường phát hành.

Không nên chỉ chạy `mvn test` hoặc `gradle test` sau khi nâng dependency nếu build tự động biên dịch lại mọi module. Build đó kiểm tra source compatibility của mã hiện tại, nhưng có thể bỏ qua binary compatibility với artifact consumer cũ.

## 18. Kiểm thử behavioral compatibility

Behavioral compatibility cần kiểm tra các cam kết mà consumer quan sát được. Một bộ contract test có thể ghi lại:

- Kết quả với đầu vào đại diện và biên.
- Quy tắc null/absence và default.
- Exception hoặc lỗi nghiệp vụ.
- Ordering, mutability và side effect.
- Quy tắc làm tròn, timezone, locale và đơn vị.
- Idempotency, consistency và thread-safety nếu được cam kết.

Ví dụ contract test cho formatter:

```java
abstract class PriceFormatterContractTest {
    protected abstract PriceFormatter createFormatter();

    @Test
    void formatsZeroAmountWithCurrency() {
        assertEquals("0 VND", createFormatter().format(Money.zero("VND")));
    }

    @Test
    void doesNotChangeTheInputAmount() {
        Money amount = money("125.50", "USD");
        createFormatter().format(amount);
        assertEquals(money("125.50", "USD"), amount);
    }
}
```

Chạy cùng bộ contract test trên implementation mới giúp phát hiện hành vi bị thay đổi. Tuy nhiên, test cần xuất phát từ hợp đồng đã công bố, không đóng băng mọi chi tiết ngẫu nhiên của implementation cũ.

## 19. Ma trận kiểm tra trước khi nâng cấp

| Kiểm tra | Cách xác minh | Câu hỏi cần trả lời |
|---|---|---|
| Source compatibility | Biên dịch consumer fixture với version mới | Mã nguồn hợp lệ cũ có cần sửa không? |
| Binary compatibility | Chạy binary cũ với version mới; API/ABI diff | Artifact cũ có liên kết được không? |
| Behavioral compatibility | Contract, regression và integration tests | Kết quả/lỗi/side effect có giữ cam kết không? |
| Dependency resolution | Dependency tree và runtime classpath | Có version bắc cầu hoặc xung đột nào thay đổi không? |
| Runtime compatibility | Chạy trên JDK/container mục tiêu | Có linkage, reflection, serialization hoặc classloader issue không? |
| Operational compatibility | Load, latency và resource tests | Timeout, retry, memory hoặc connection behavior có đổi không? |

Một thư viện có thể pass ba loại tương thích chính nhưng vẫn gây vấn đề vận hành nếu memory footprint, thread usage hoặc latency thay đổi đáng kể. Hãy đưa các đặc tính vận hành quan trọng vào SLO và kiểm thử riêng.

## 20. Versioning và cách công bố thay đổi

Khi phát hành thư viện, release note nên nói rõ loại thay đổi:

- API mới được bổ sung.
- API cũ bị deprecate và kế hoạch loại bỏ.
- Source/binary compatibility có thay đổi hay không.
- Ngữ nghĩa, default, exception hoặc side effect có thay đổi không.
- Dependency bắc cầu và yêu cầu JDK/runtime có thay đổi không.
- Hướng dẫn migration và ví dụ thay thế.

Với SemVer, breaking change trong public API hoặc behavioral contract nên được cân nhắc ở MAJOR version theo chính sách thư viện. Tuy nhiên, một thay đổi hành vi có thể bị bỏ sót nếu chỉ dùng công cụ API diff; cần review release note và contract test.

Deprecation nên có thông báo và thời gian chuyển đổi hợp lý. Không nên xóa method công khai ngay khi có method mới nếu consumer cần thời gian migration. Nếu cần sửa ngữ nghĩa, có thể cung cấp method mới với tên rõ, giữ method cũ trong giai đoạn chuyển tiếp và đánh dấu deprecated.

## 21. Quy trình đánh giá một phiên bản thư viện mới

Trước khi nâng cấp dependency, hãy thực hiện:

1. **Xác định phạm vi sử dụng.** Tìm module, class và public API mà ứng dụng đang gọi; phân biệt API trực tiếp với dependency bắc cầu.
2. **Đọc release notes và migration guide.** Ghi nhận thay đổi API, JDK, dependency, cấu hình và hành vi.
3. **Kiểm tra source compatibility.** Biên dịch consumer fixture hoặc module đại diện với phiên bản mới.
4. **Kiểm tra binary compatibility.** So sánh API/ABI và chạy artifact cũ mà không biên dịch lại.
5. **Kiểm tra behavioral compatibility.** Chạy contract, regression và integration tests với các đầu vào/lỗi quan trọng.
6. **Kiểm tra dependency resolution.** Xem dependency tree, runtime classpath và xung đột version.
7. **Đánh giá vận hành.** Đo latency, memory, thread/connection usage và hành vi retry/timeout nếu liên quan.
8. **Lên kế hoạch rollout.** Dùng canary, staged rollout hoặc rollback plan khi rủi ro cao.
9. **Cập nhật adapter nếu cần.** Cô lập thay đổi vendor trong boundary thay vì sửa nhiều module nghiệp vụ.
10. **Ghi nhận quyết định.** Nêu rõ loại tương thích đã kiểm tra, giới hạn còn lại và consumer cần migration.

## 22. Các lỗi đánh giá thường gặp

| Nhận định sai | Vì sao sai | Cách đánh giá đúng |
|---|---|---|
| “Build xanh nên binary cũ chạy được” | Build thường biên dịch lại consumer | Chạy artifact cũ với thư viện mới |
| “Method signature không đổi nên hành vi không đổi” | Semantics, lỗi, ordering hoặc side effect có thể thay đổi | Chạy behavioral contract tests |
| “Không có compile error nghĩa là API tương thích” | Binary có thể gặp linkage error ở runtime | Kiểm tra ABI và classpath thực tế |
| “PATCH luôn an toàn” | Nhà phát hành có thể phân loại sai hoặc bỏ sót behavior break | Đọc release notes và kiểm thử consumer |
| “Dependency bắc cầu không phải trách nhiệm của ứng dụng” | Nó vẫn được resolve vào runtime classpath | Kiểm tra dependency tree và quản lý version |
| “Thêm overload luôn là additive” | Lời gọi source có thể trở nên mơ hồ hoặc đổi overload được chọn | Biên dịch consumer fixture có trường hợp biên |
| “Thêm default method luôn an toàn” | Có thể xung đột hoặc không phù hợp semantics | Kiểm tra implementation cũ và hợp đồng |

## Ghi nhớ

Source compatibility hỏi mã nguồn consumer cũ có biên dịch lại được không; binary compatibility hỏi artifact đã biên dịch có tiếp tục liên kết/chạy được không; behavioral compatibility hỏi kết quả, lỗi và cam kết quan sát được có còn đúng không. Trong Java, thay đổi method descriptor, class hierarchy hoặc member công khai có thể làm binary cũ gặp linkage error; thay đổi checked exception hoặc overload có thể ảnh hưởng source; thay đổi quy tắc tính toán, null, ordering, side effect hoặc consistency có thể phá hành vi dù chữ ký không đổi. Khi nâng thư viện, kiểm tra cả ba lớp, dependency bắc cầu và runtime classpath. SemVer và API diff là tín hiệu hữu ích nhưng cần kết hợp consumer compile tests, binary compatibility tests và behavioral contract tests. Đặt thư viện ngoài sau facade/adapter có hợp đồng do ứng dụng sở hữu để giới hạn tác động khi dependency tiến hóa.
