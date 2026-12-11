# Kiểm soát sự lan truyền của phụ thuộc bắc cầu

Một thành phần thường không chỉ phụ thuộc vào những gì nó gọi trực tiếp. Nó còn có thể bị ảnh hưởng bởi các thư viện, mô-đun hoặc dịch vụ nằm phía sau những phụ thuộc đó. Đây là phụ thuộc bắc cầu (transitive dependency). Khi một chi tiết ở sâu trong đồ thị phụ thuộc bị thay đổi, tác động có thể lan ngược qua nhiều lớp nếu các thành phần phía trên để lộ kiểu dữ liệu, hành vi hoặc hợp đồng của thành phần phía dưới.

Trong thiết kế liên kết lỏng, mục tiêu không phải loại bỏ mọi phụ thuộc bắc cầu. Một ứng dụng thực tế luôn cần thư viện nền tảng và các thành phần cộng tác. Điều cần kiểm soát là **đường lan truyền của thay đổi**: thành phần nào thực sự cần biết chi tiết nào, hợp đồng nào được phép đi qua ranh giới và nơi nào phải hấp thụ khác biệt.

Ví dụ, mô-đun Orders gọi mô-đun Payments; Payments dùng SDK của nhà cung cấp thanh toán. Nếu Orders chỉ nhận một kết quả thanh toán thuộc mô hình nội bộ, thay SDK có thể được xử lý trong Payments. Nhưng nếu API của Orders trả trực tiếp kiểu dữ liệu của SDK, hoặc các service Orders tự gọi SDK qua một dependency bắc cầu, thay đổi ở nhà cung cấp có thể lan đến nhiều phần của ứng dụng.

## 1. Phụ thuộc bắc cầu là gì?

Giả sử mô-đun A phụ thuộc trực tiếp vào mô-đun B, còn B phụ thuộc vào mô-đun C. Khi đó A có một đường phụ thuộc gián tiếp đến C thông qua B:

~~~mermaid
flowchart LR
    A[Module A] --> B[Module B]
    B --> C[Module C]
~~~

A không nhất thiết gọi C trực tiếp, nhưng việc thay đổi C vẫn có thể ảnh hưởng đến A nếu B chuyển tiếp kiểu dữ liệu của C, công khai API của C, dựa vào hành vi của C hoặc làm thay đổi hợp đồng mà A sử dụng.

Phụ thuộc bắc cầu có thể xuất hiện ở nhiều lớp:

- **Mã nguồn và kiểu dữ liệu:** A import kiểu từ C dù chỉ khai báo dependency vào B.
- **Build và thư viện:** thư viện B khai báo C là dependency, khiến C được đưa vào dependency graph của ứng dụng.
- **Runtime:** B gọi C khi xử lý một yêu cầu, nên sự cố hoặc thay đổi hành vi của C ảnh hưởng kết quả A nhận được.
- **Dữ liệu và hợp đồng:** B chuyển tiếp schema, mã trạng thái, exception hoặc định dạng do C định nghĩa.
- **Nghiệp vụ:** A dựa vào một giả định về cách C xử lý, dù không có lời gọi trực tiếp từ A đến C.

Vì vậy, cần phân biệt **dependency graph** với **mức độ lan truyền thay đổi**. Một thư viện có thể xuất hiện trong đồ thị runtime mà không làm lộ API cho consumer. Ngược lại, một kiểu dữ liệu nhỏ của thư viện có thể xuất hiện trong chữ ký public API và khiến rất nhiều consumer phụ thuộc trực tiếp vào nó.

## 2. Khi nào phụ thuộc bắc cầu trở thành vấn đề?

Một đường phụ thuộc dài không tự động là thiết kế xấu. Vấn đề xuất hiện khi một thành phần phải hiểu hoặc thay đổi theo chi tiết mà nó không sở hữu.

Các dấu hiệu thường gặp:

| Dấu hiệu | Tác động có thể xảy ra |
| --- | --- |
| Public API của B trả về kiểu dữ liệu do C định nghĩa | Consumer của B bị gắn với C và phiên bản kiểu dữ liệu của C |
| B công khai exception hoặc annotation của C | Consumer phải xử lý hoặc cấu hình theo chi tiết của C |
| A sử dụng trực tiếp C vì C tình cờ có trên classpath qua B | A có dependency ẩn, dễ hỏng khi B đổi cấu hình build |
| B chuyển tiếp toàn bộ API của C | B không tạo ranh giới có ý nghĩa và thay đổi của C lan ra ngoài |
| Nhiều mô-đun cùng diễn giải schema hoặc mã trạng thái của C | Quy tắc chuyển đổi bị lặp và dễ không nhất quán |
| Một thay đổi ở C buộc nhiều consumer sửa dù nhu cầu nghiệp vụ không đổi | Ranh giới đang để lộ chi tiết không cần thiết |

Ví dụ, Payments sử dụng Provider SDK và trả ProviderPaymentResponse cho Orders. Orders lại đọc providerStatus, providerReference và providerErrorCode. Khi đổi nhà cung cấp, mô hình phản hồi mới có thể khác; Orders phải thay đổi dù nghiệp vụ của nó vẫn chỉ cần biết thanh toán được chấp thuận, đang chờ hay bị từ chối.

Một ranh giới tốt chuyển đổi phản hồi đó thành PaymentOutcome thuộc hợp đồng của ứng dụng. Khi đó, chỉ adapter tích hợp cần biết cấu trúc của provider.

## 3. Phân biệt dependency graph với API exposure

Trong phân tích kiến trúc, cần xem ít nhất hai góc nhìn:

1. **Đồ thị phụ thuộc:** thành phần nào cần thành phần nào để build hoặc chạy?
2. **Phạm vi phơi bày:** kiểu dữ liệu, exception, cấu hình và hành vi nào từ một dependency đi qua API công khai?

~~~mermaid
flowchart TB
    subgraph BAD["Để lộ dependency"]
        O1[Orders] --> P1[Payments API]
        P1 --> SDK1[Provider SDK]
        O1 -. "dùng ProviderResponse" .-> SDK1
    end
    subgraph GOOD["Giới hạn exposure"]
        O2[Orders] --> PORT[PaymentPort]
        AD[Provider Adapter] -. "implements" .-> PORT
        AD --> SDK2[Provider SDK]
    end
~~~

Ở sơ đồ đầu, Orders có thể biên dịch vì SDK được đưa vào classpath thông qua Payments, nhưng việc dùng kiểu ProviderResponse tạo ra một phụ thuộc nguồn mã trực tiếp dù build file của Orders không khai báo rõ. Đây là dependency ẩn. Khi Payments ngừng đưa SDK vào classpath hoặc đổi phiên bản, Orders có thể không biên dịch.

Ở sơ đồ thứ hai, Orders chỉ biết PaymentPort và các kiểu dữ liệu của miền. Adapter chịu trách nhiệm sử dụng SDK. Dependency graph vẫn có quan hệ giữa adapter và SDK, nhưng API của Orders không phơi bày SDK cho consumer.

Không nên chỉ dựa vào việc build thành công để kết luận ranh giới tốt. Hãy xem consumer có phải import kiểu, bắt exception, đọc trường hoặc dựa vào hành vi của dependency gián tiếp hay không.

## 4. Không sử dụng thư viện bắc cầu như một dependency trực tiếp ngầm định

Trong hệ thống build, một thư viện có thể xuất hiện trên classpath vì một dependency khác khai báo nó. Điều đó không có nghĩa mã nguồn hiện tại nên sử dụng thư viện ấy mà không khai báo trực tiếp.

Ví dụ:

~~~text
orders-module
    -> payments-module
        -> provider-sdk
~~~

Nếu Orders import ProviderClient chỉ vì provider-sdk tình cờ được truyền vào classpath từ Payments, Orders đã dựa vào một chi tiết không được khai báo trong dependency của chính nó. Khi Payments đổi scope, thay SDK hoặc không còn cần SDK, mã Orders có thể lỗi biên dịch.

Có hai lựa chọn đúng tùy mục đích:

- Nếu Orders thực sự cần một thư viện như một phần trách nhiệm của chính nó, khai báo dependency trực tiếp và chấp nhận rằng Orders sở hữu quan hệ đó.
- Nếu Orders chỉ cần khả năng do Payments cung cấp, không dùng kiểu của SDK; gọi hợp đồng công khai của Payments hoặc một port do Orders sở hữu.

Không nên thêm dependency trực tiếp chỉ để che một ranh giới bị thiết kế sai. Trước hết hãy xác định liệu consumer có thực sự cần biết thư viện đó hay không.

### API dependency và implementation dependency

Một số công cụ build phân biệt thư viện được công khai qua API với thư viện chỉ cần trong phần triển khai. Ví dụ với Gradle Java Library:

~~~kotlin
dependencies {
    // Thư viện xuất hiện trong API công khai của module
    api("com.example:public-contract:2.0")

    // Chỉ dùng trong implementation của module
    implementation("com.example:provider-sdk:5.1")
}
~~~

Khai báo implementation giúp không đưa dependency đó vào compile classpath của consumer như một phần API được xuất bản. Tuy nhiên, dependency runtime vẫn có thể được đưa vào runtime graph để ứng dụng chạy. Vì vậy, implementation không có nghĩa là thư viện hoàn toàn biến mất khỏi runtime; nó giới hạn việc phơi bày dependency trong compile API của consumer.

Nếu chữ ký public của module dùng kiểu từ provider-sdk, kiểu đó vẫn phải được consumer nhìn thấy để biên dịch và dependency có thể cần được công khai qua api. Đây là dấu hiệu cần xem lại thiết kế API. Giữ SDK ở implementation chỉ hiệu quả khi kiểu của SDK không rò rỉ qua bề mặt công khai.

Không nên dùng api cho mọi thư viện chỉ để tránh lỗi classpath. Chỉ công khai dependency khi consumer thực sự cần dependency đó để sử dụng hợp đồng.

## 5. Che giấu kiểu dữ liệu và exception của dependency

Một dependency có thể rò rỉ qua nhiều phần của API, không chỉ kiểu trả về.

### Kiểu tham số và kiểu trả về

Ví dụ không tốt:

~~~java
public interface PaymentService {
    ProviderPaymentResponse charge(ProviderPaymentRequest request);
}
~~~

Consumer phải biết kiểu request/response của provider. Có thể thay bằng kiểu dữ liệu do ứng dụng sở hữu:

~~~java
public interface PaymentPort {
    PaymentOutcome collect(
            OrderId orderId,
            Money amount,
            PaymentRequestId requestId
    );
}
~~~

Adapter chuyển đổi giữa PaymentPort và SDK. Consumer không cần biết cấu trúc request hay response của nhà cung cấp.

### Exception

Nếu API ném ProviderTimeoutException hoặc SqlException, consumer sẽ phải phụ thuộc vào thư viện tương ứng để bắt lỗi. Adapter nên ánh xạ lỗi đã biết thành lỗi thuộc hợp đồng như PaymentUnavailable hoặc OrderStorageFailure, giữ nguyên nguyên nhân gốc cho log nội bộ.

Không nên bắt mọi exception rồi đổi thành một lỗi chung. Việc chuyển đổi phải giữ khác biệt mà consumer cần để quyết định: lỗi đầu vào, lỗi nghiệp vụ, lỗi tạm thời hay lỗi không thể phục hồi.

### Annotation và kiểu framework

Một interface công khai có annotation của framework hoặc kiểu đặc thù của thư viện có thể buộc consumer kéo theo dependency đó. Nếu framework chỉ phục vụ implementation, giữ annotation trong adapter hoặc module tích hợp. Nếu hợp đồng công khai thật sự là một extension point của framework, việc công khai dependency có thể là chủ đích; hãy ghi rõ điều kiện tương thích.

### Cấu hình và tên trường

Không để nhiều consumer tự đọc biến môi trường, tên property hoặc mã trạng thái riêng của provider. Đặt việc đọc cấu hình và ánh xạ ở composition root hoặc adapter. Các consumer nhận cấu hình đã được xác thực và dữ liệu đã được chuyển sang mô hình nội bộ.

## 6. Dùng hợp đồng ổn định để ngắt đường lan truyền

Dependency Inversion giúp phần nghiệp vụ phụ thuộc vào abstraction phản ánh nhu cầu của nó. Adapter ở phía hạ tầng thực hiện abstraction đó bằng thư viện hoặc dịch vụ cụ thể.

~~~mermaid
flowchart LR
    subgraph APP["Application"]
        S[CheckoutService] --> P[PaymentPort]
    end
    subgraph INFRA["Infrastructure"]
        A[ProviderPaymentAdapter] --> SDK[Provider SDK]
        A -. "implements" .-> P
    end
~~~

Một hợp đồng ổn định cần:

- Dùng kiểu dữ liệu do mô-đun sở hữu hoặc kiểu phổ quát có ngữ nghĩa rõ.
- Chỉ công khai thao tác mà consumer cần.
- Định nghĩa trạng thái, lỗi, điều kiện trước và sau.
- Không để lộ SDK, ORM, giao thức hoặc cấu trúc lưu trữ nội bộ.
- Có kiểm thử hợp đồng để các implementation khác nhau tuân thủ cùng hành vi.

Ví dụ, Payments có thể thay Provider A bằng Provider B bằng cách thay adapter. Orders vẫn nhận PaymentOutcome. Tuy nhiên, nếu hai nhà cung cấp có ngữ nghĩa thanh toán khác nhau, adapter phải xử lý khác biệt đó hoặc hợp đồng cần biểu đạt trạng thái rõ hơn. Không được ép hai hành vi khác nhau vào cùng một giá trị giả tạo chỉ để giữ nguyên chữ ký.

## 7. Giới hạn bề mặt công khai của mô-đun

Mỗi kiểu hoặc hàm được công khai có thể trở thành điểm phụ thuộc của consumer. Khi public surface quá rộng, các thành phần bên ngoài có thể bắt đầu sử dụng những chi tiết vốn chỉ định dùng nội bộ.

Một mô-đun nên phân biệt:

- **API công khai:** các hợp đồng cần thiết để consumer cộng tác.
- **Implementation nội bộ:** lớp, helper, mapper và kiểu dữ liệu chỉ phục vụ bên trong.
- **Adapter:** phần nối hợp đồng nội bộ với SDK, database, framework hoặc dịch vụ bên ngoài.
- **Composition root:** nơi tạo và lắp ghép implementation theo môi trường.

Ví dụ cấu trúc:

~~~text
payments/
  api/
    PaymentPort.java
    PaymentOutcome.java
  application/
    PaymentApplicationService.java
  infrastructure/
    ProviderPaymentAdapter.java
    ProviderRequestMapper.java
    ProviderResponseMapper.java
~~~

Tên thư mục chỉ minh họa cách tổ chức. Điều quan trọng là consumer chỉ được phụ thuộc vào phần API cần thiết. Module system, visibility của package hoặc quy tắc kiến trúc có thể giúp ngăn việc import implementation từ bên ngoài.

Nếu một consumer cần một khả năng mới, hãy cân nhắc mở rộng hợp đồng với ngữ nghĩa rõ ràng hoặc tạo một port riêng. Tránh công khai toàn bộ package nội bộ chỉ vì một consumer cần truy cập một lớp tiện ích.

## 8. Kiểm soát thay đổi ở dependency bắc cầu

Không phải thay đổi nào của một dependency cũng gây ảnh hưởng giống nhau. Cần phân biệt:

| Thay đổi ở dependency | Khi nào có thể lan đến consumer? | Biện pháp kiểm soát |
| --- | --- | --- |
| Đổi implementation nội bộ | Khi hành vi quan sát được hoặc hiệu năng/độ tin cậy thay đổi | Kiểm thử hợp đồng và kiểm thử tích hợp |
| Đổi kiểu dữ liệu public | Khi consumer biên dịch hoặc xử lý kiểu đó | Giữ API nhỏ, quản lý phiên bản và di trú |
| Đổi exception public | Khi consumer bắt hoặc phân nhánh theo loại lỗi | Dùng lỗi hợp đồng ổn định |
| Đổi schema dữ liệu | Khi consumer đọc hoặc ghi schema đó | DTO/mapper, schema versioning và contract tests |
| Đổi phiên bản thư viện | Khi API, runtime behavior hoặc dependency graph thay đổi | Pin phiên bản, lockfile, kiểm thử tương thích |
| Đổi cấu hình hoặc mặc định | Khi consumer dựa vào hành vi cũ | Cấu hình tường minh và tài liệu hóa ngữ nghĩa |

Một số biện pháp thực tế:

1. **Giữ dependency trực tiếp có chủ đích:** mỗi module khai báo rõ thư viện mà mã nguồn của nó sử dụng trực tiếp.
2. **Giới hạn API exposure:** chỉ export các kiểu cần cho cộng tác.
3. **Đóng gói adapter:** giữ kiểu dữ liệu và exception của dependency bên trong.
4. **Quản lý phiên bản:** dùng version constraint, dependency lock hoặc BOM phù hợp để tránh nâng phiên bản ngoài dự kiến.
5. **Kiểm thử tương thích:** chạy contract tests và integration tests khi thay thư viện hoặc adapter.
6. **Theo dõi đồ thị:** kiểm tra dependency graph và các thay đổi về dependency sau mỗi lần nâng cấp.

Exclusion trong build tool có thể loại một dependency bắc cầu, nhưng không nên dùng để che một dependency mà runtime thực sự cần. Trước khi loại, hãy xác định dependency nào kéo nó vào, module nào dùng nó và kiểm thử ứng dụng với runtime graph mới.

## 9. Kiểm tra đường lan truyền bằng ví dụ

Giả sử hệ thống có ba mô-đun:

- Orders dùng Payments để yêu cầu thu tiền.
- Payments dùng Provider SDK để giao tiếp với nhà cung cấp.
- Reporting đọc trạng thái thanh toán để lập báo cáo.

Thiết kế ban đầu:

~~~mermaid
flowchart TB
    O[Orders] --> P[Payments]
    R[Reporting] --> P
    P --> SDK[Provider SDK]
    O -. "imports ProviderResponse" .-> SDK
    R -. "reads providerStatus" .-> SDK
~~~

Mặc dù Orders và Reporting phụ thuộc trực tiếp vào Payments, cả hai vẫn sử dụng kiểu dữ liệu của Provider SDK. Khi thay provider, nhóm phải sửa ba mô-đun và kiểm thử của chúng.

Sau khi giới hạn hợp đồng:

~~~mermaid
flowchart TB
    O[Orders] --> API[Payment Contract]
    R[Reporting] --> API
    A[Provider Adapter] -. "implements" .-> API
    A --> SDK[Provider SDK]
~~~

Payments hoặc adapter tích hợp chịu trách nhiệm ánh xạ trạng thái của provider sang PaymentStatus nội bộ. Orders và Reporting chỉ phụ thuộc vào hợp đồng. Nếu nhà cung cấp thay đổi trường hoặc kiểu response nhưng ý nghĩa miền không đổi, phần chuyển đổi có thể thay đổi cục bộ.

Tuy nhiên, nếu provider thay đổi ngữ nghĩa từ “đã quyết toán” sang “đã cấp phép”, đây là thay đổi có ý nghĩa nghiệp vụ. Adapter không thể chỉ đổi tên trường để che giấu khác biệt. Hợp đồng nội bộ có thể cần thêm trạng thái PAYMENT_AUTHORIZED, và các consumer cần cập nhật theo thay đổi ngữ nghĩa đó.

## 10. Cách tìm phụ thuộc bắc cầu trong dự án

Khi rà soát một module, có thể làm theo các bước:

1. **Đọc dependency declaration:** xác định dependency trực tiếp và scope của từng thư viện.
2. **Xem dependency graph:** tìm các thư viện được kéo vào gián tiếp và phiên bản được chọn.
3. **Tìm API leakage:** rà soát chữ ký public, DTO, exception, annotation và kiểu trả về có xuất xứ từ dependency bắc cầu.
4. **Tìm undeclared usage:** kiểm tra mã nguồn có import thư viện chỉ xuất hiện do module khác truyền vào hay không.
5. **Lần theo hành vi runtime:** xác định service nào gọi dependency gián tiếp, lỗi nào có thể lan lên và dữ liệu nào được chuyển tiếp.
6. **Đối chiếu hợp đồng nghiệp vụ:** xác định consumer thực sự cần thông tin nào và có đang phụ thuộc vào chi tiết nhà cung cấp không.
7. **Đề xuất ranh giới:** đưa kiểu dữ liệu và chuyển đổi về adapter; chỉ công khai hợp đồng cần thiết.

Với Gradle, dependency insight hoặc dependency report có thể giúp xem lý do một phiên bản được chọn và đường dependency nào đưa thư viện vào graph. Với Maven, dependency tree có thể cho biết quan hệ trực tiếp và bắc cầu. Các lệnh cụ thể phụ thuộc cấu hình dự án; mục tiêu là tìm đường đi và chủ sở hữu của dependency, không phải chỉ tạo một danh sách dài các thư viện.

## 11. Những sai lầm khi cố giảm phụ thuộc bắc cầu

**Loại mọi dependency bắc cầu:** nhiều thư viện là dependency runtime hợp lệ của implementation. Exclude chúng mà không hiểu vai trò có thể làm ứng dụng lỗi lúc chạy.

**Tạo abstraction cho từng thư viện:** một interface không cần thiết có thể làm tăng độ phức tạp mà không tạo ranh giới thay đổi. Ưu tiên abstraction tại nơi có biến động, rủi ro hoặc nhu cầu thay thế thực tế.

**Giấu lỗi bằng cách chuyển mọi lỗi thành một lỗi chung:** consumer mất khả năng phân biệt lỗi cần sửa dữ liệu, lỗi nghiệp vụ và lỗi tạm thời. Hợp đồng nên giữ các khác biệt quan trọng.

**Dùng dependency bắc cầu nhưng không khai báo trực tiếp:** mã nguồn trở nên phụ thuộc vào chi tiết build của module khác. Nếu dùng trực tiếp, khai báo rõ; nếu không cần, bỏ việc sử dụng kiểu đó.

**Công khai toàn bộ API của thư viện để tiện cho consumer:** làm dependency trở thành một phần hợp đồng dài hạn. Chỉ công khai khi đó là chủ đích của module.

**Tạo một facade chỉ đổi tên phương thức:** nếu facade không che giấu kiểu, hành vi hoặc quyết định nào, nó không ngắt được đường lan truyền.

**Cho rằng không có import nghĩa là không có phụ thuộc:** runtime behavior, schema event và giả định nghiệp vụ vẫn có thể tạo liên kết bắc cầu.

## 12. Checklist kiểm soát sự lan truyền

Khi review một ranh giới mô-đun, hãy tự hỏi:

- Có kiểu dữ liệu, exception hoặc annotation của dependency bắc cầu xuất hiện trong API công khai không?
- Consumer có import một thư viện chỉ vì nó được kéo vào qua module khác không?
- Nếu thay dependency sâu nhất, những module nào phải sửa và vì sao?
- Adapter có chuyển đổi kiểu dữ liệu và lỗi sang ngôn ngữ nội bộ không?
- Hợp đồng có phản ánh nhu cầu của consumer thay vì API của nhà cung cấp không?
- Các dependency trực tiếp có được khai báo và quản lý phiên bản rõ ràng không?
- Runtime graph có được kiểm thử sau khi nâng cấp hoặc loại dependency không?
- Có đang tạo abstraction hoặc exclusion không cần thiết chỉ để làm đồ thị trông đơn giản hơn không?
- Thay đổi ngữ nghĩa có được phân biệt với thay đổi cấu trúc kỹ thuật không?

Một thiết kế tốt cho phép một dependency nội bộ thay đổi mà các consumer không cần biết, miễn là hợp đồng và hành vi quan sát được vẫn giữ nguyên. Khi hợp đồng phải thay đổi, phạm vi ảnh hưởng nên được nhận diện và quản lý có chủ đích.

## 13. Kết luận

Phụ thuộc bắc cầu là quan hệ gián tiếp qua một hoặc nhiều thành phần. Nó trở thành nguồn liên kết chặt khi consumer phải biết kiểu dữ liệu, exception, cấu hình hoặc ngữ nghĩa của dependency nằm phía sau hợp đồng trực tiếp. Đồ thị build chỉ cho thấy đường dependency; muốn đánh giá tác động cần kiểm tra cả API exposure và hành vi lúc chạy.

Để kiểm soát sự lan truyền, hãy khai báo dependency trực tiếp một cách tường minh, giới hạn bề mặt công khai, đặt adapter ở ranh giới tích hợp, chuyển kiểu dữ liệu bên ngoài sang mô hình nội bộ và kiểm thử hợp đồng. Giữ abstraction vừa đủ để bảo vệ những quyết định có khả năng thay đổi. Nhờ vậy, thay đổi ở một dependency sâu có thể được hấp thụ tại nơi sở hữu nó, thay vì buộc toàn bộ hệ thống thay đổi theo.
