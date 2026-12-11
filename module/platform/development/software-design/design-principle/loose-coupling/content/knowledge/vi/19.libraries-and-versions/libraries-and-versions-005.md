# Đánh giá thư viện dùng chung gây phối hợp phát hành

Thư viện dùng chung thường bắt đầu từ một mục tiêu hợp lý: tránh sao chép mã, chuẩn hóa cách xử lý và giúp nhiều nhóm tái sử dụng cùng một năng lực. Tuy nhiên, khi nhiều dịch vụ cùng phụ thuộc vào một thư viện, thay đổi trong thư viện có thể buộc nhiều nhóm phải nâng phiên bản, kiểm thử và phát hành theo một nhịp phối hợp. Một thay đổi nhỏ ở thành phần dùng chung khi đó có thể trở thành công việc liên nhóm kéo dài.

Đây là một dạng phụ thuộc có thể làm giảm tính độc lập triển khai. Các dịch vụ có thể chạy ở tiến trình riêng nhưng vẫn bị ghép chặt qua vòng đời phát hành của thư viện. Nếu một nhóm không thể nâng phiên bản khi cần, nhóm khác có thể phải giữ lại tính năng hoặc duy trì nhánh tương thích. Nếu thư viện chứa mô hình nghiệp vụ dùng chung, thay đổi một trường hoặc quy tắc có thể lan tới nhiều consumer.

Đánh giá thư viện dùng chung cần xem xét nhiều hơn số lần mã được tái sử dụng. Cần hiểu ai sở hữu thư viện, ai phụ thuộc vào nó, loại hợp đồng nào đang được chia sẻ, thay đổi có tương thích ngược không, và các consumer có thể nâng cấp độc lập hay không. Mục tiêu là giữ lại phần tái sử dụng thực sự có giá trị trong khi giảm yêu cầu phối hợp phát hành không cần thiết.

## 1. Khi nào thư viện dùng chung trở thành nguồn liên kết?

Một thư viện trở thành nguồn liên kết đáng kể khi thay đổi của nó khiến consumer phải thay đổi hoặc phối hợp. Điều này có thể xảy ra dù thư viện chỉ chứa một số lớp nhỏ.

Ví dụ, ba dịch vụ cùng dùng thư viện Java nội bộ:

~~~text
orders-service  ----\
payments-service ----> company-common  ----> shared release
shipping-service ----/
~~~

Nếu company-common chứa helper định dạng ngày giờ ổn định, việc dùng chung có thể ít rủi ro. Nhưng nếu nó chứa các lớp Order, Payment, Customer, trạng thái quy trình và quy tắc nghiệp vụ, mọi thay đổi có thể ảnh hưởng tới cách các dịch vụ diễn giải dữ liệu và phối hợp hành vi.

Các dấu hiệu thư viện đang gây phối hợp phát hành:

- Nhiều consumer phải nâng cùng phiên bản trước khi một tính năng mới có thể bật.
- Một thay đổi API yêu cầu nhiều repository sửa cùng lúc.
- Consumer không thể nâng thư viện độc lập vì một dịch vụ khác chưa sẵn sàng.
- Nhóm thư viện phải duy trì nhiều nhánh hoặc nhiều phiên bản song song cho các consumer.
- Một thay đổi schema hoặc kiểu dữ liệu làm nhiều dịch vụ phải triển khai đồng bộ.
- Việc phát hành thư viện yêu cầu họp, lịch triển khai hoặc phê duyệt từ nhiều nhóm.
- Một dịch vụ phải chờ các dịch vụ khác nâng cấp dù nó không sử dụng phần thay đổi.
- Consumer bị buộc dùng cùng framework, cùng phiên bản runtime hoặc cùng cách cấu hình chỉ vì thư viện chung.

Không phải mọi phối hợp đều xấu. Nếu nhiều consumer cùng tuân thủ một hợp đồng nghiệp vụ thực sự cần nhất quán, phối hợp có thể là quyết định có chủ đích. Vấn đề xuất hiện khi mức phối hợp vượt quá lợi ích mà hợp đồng chung mang lại.

## 2. Phân biệt tái sử dụng mã và chia sẻ hợp đồng

Hai thư viện có thể chứa cùng lượng mã nhưng tạo ra mức liên kết rất khác nhau.

**Tái sử dụng mã** là dùng lại một implementation hoặc thuật toán. Nếu thuật toán có ngữ nghĩa ổn định và ít thay đổi, thư viện có thể giúp tránh lỗi sao chép.

**Chia sẻ hợp đồng** là nhiều thành phần cùng phụ thuộc vào kiểu dữ liệu, API, quy tắc hoặc ngữ nghĩa. Hợp đồng càng gắn với nghiệp vụ và càng được nhiều consumer sử dụng, thay đổi càng cần được quản lý cẩn thận.

Ví dụ:

| Nội dung trong thư viện | Loại chia sẻ | Rủi ro phối hợp |
| --- | --- | --- |
| Hàm chuẩn hóa chuỗi thuần, ổn định | Thuật toán dùng chung | Thường thấp |
| Bộ chuyển đổi định dạng CSV | Implementation kỹ thuật | Thấp đến trung bình |
| Client wrapper cho một API bên ngoài | Hợp đồng kỹ thuật và cách gọi | Trung bình |
| DTO dùng chung giữa nhiều dịch vụ | Hợp đồng dữ liệu | Trung bình đến cao |
| Domain model Order và Payment dùng chung | Hợp đồng nghiệp vụ | Cao |
| Quy tắc trạng thái đơn hàng được nhiều dịch vụ dùng | Hợp đồng hành vi | Cao |
| Cơ chế cấu hình hoặc logging chung | Hợp đồng vận hành | Tùy mức phụ thuộc |

Khi đánh giá một thư viện, hãy hỏi liệu consumer đang tái sử dụng một thuật toán hay đang bị buộc phải cùng hiểu một mô hình. Chia sẻ một hàm thuần thường dễ cô lập hơn chia sẻ một mô hình nghiệp vụ thay đổi theo nhiều bối cảnh.

## 3. Các loại phụ thuộc do thư viện tạo ra

Một thư viện dùng chung có thể tạo nhiều loại phụ thuộc. Việc phân loại giúp xác định cách giảm liên kết.

### Phụ thuộc mã nguồn (source coupling)

Consumer phải sửa mã hoặc biên dịch lại khi chữ ký phương thức, tên lớp, package hoặc kiểu dữ liệu thay đổi. Ví dụ, đổi tên method hoặc xóa constructor có thể khiến nhiều dự án không biên dịch được.

### Phụ thuộc nhị phân (binary coupling)

Consumer đã biên dịch có thể không chạy với phiên bản thư viện mới vì method hoặc field bị xóa, descriptor thay đổi hoặc lớp được chuyển package. Một thay đổi có thể tương thích ở mức mã nguồn trong một số trường hợp nhưng vẫn gây lỗi runtime hoặc linkage error.

### Phụ thuộc runtime

Thư viện có thể yêu cầu một phiên bản Java, framework, driver hoặc dependency bắc cầu cụ thể. Nâng thư viện có thể buộc consumer nâng runtime hoặc giải quyết xung đột dependency.

### Phụ thuộc ngữ nghĩa (semantic coupling)

Chữ ký vẫn giữ nguyên nhưng ý nghĩa thay đổi. Ví dụ, một method tính phí trước đây trả về phí chưa gồm thuế, sau đó đổi thành tổng phí đã gồm thuế. Mã vẫn biên dịch nhưng consumer có thể tính sai.

### Phụ thuộc dữ liệu và schema

Các dịch vụ dùng chung một DTO, event schema hoặc database schema. Thêm trường bắt buộc, đổi đơn vị tiền, thay enum hoặc đổi cách biểu diễn thời gian có thể buộc producer và consumer nâng cấp cùng nhau.

### Phụ thuộc vận hành và phát hành

Thư viện có thể yêu cầu cấu hình, secret, migration, thứ tự khởi động hoặc một lịch triển khai chung. Đây là loại liên kết dễ bị bỏ qua khi chỉ nhìn vào dependency graph trong mã nguồn.

| Loại phụ thuộc | Dấu hiệu | Câu hỏi đánh giá |
| --- | --- | --- |
| Source | Consumer phải sửa hoặc biên dịch lại | Thay đổi có làm hỏng API công khai không? |
| Binary | Lỗi linkage hoặc runtime | Phiên bản mới có tương thích với binary đã biên dịch không? |
| Runtime | Xung đột Java/framework/dependency | Consumer có cùng khả năng nâng runtime không? |
| Semantic | Kết quả khác dù chữ ký không đổi | Ý nghĩa của API có được giữ nguyên không? |
| Data/schema | Payload hoặc kiểu dùng chung thay đổi | Producer và consumer có thể triển khai lệch phiên bản không? |
| Operational | Cần phối hợp cấu hình, migration hoặc rollout | Các dịch vụ có thể nâng độc lập và rollback riêng không? |

## 4. Thư viện dùng chung không đồng nghĩa với một mô hình miền dùng chung

Một lỗi thiết kế phổ biến là tạo một thư viện common chứa mọi khái niệm mà nhiều dịch vụ từng nhắc tới. Sau đó các dịch vụ cùng import một lớp Customer hoặc Order dù mỗi dịch vụ có góc nhìn và quy tắc khác nhau.

Ví dụ:

- Orders cần địa chỉ giao hàng, dòng hàng và trạng thái đặt hàng.
- Payments cần thông tin thanh toán, hạn mức và tham chiếu giao dịch.
- Shipping cần người nhận, địa chỉ giao hàng và thông tin đóng gói.

Nếu cả ba dịch vụ cùng dùng một Customer class rất rộng, thay đổi trường phục vụ shipping có thể buộc payments nâng thư viện dù payments không sử dụng trường đó. Mô hình dùng chung đã gom các lý do thay đổi độc lập vào một hợp đồng.

Có thể thay bằng mô hình cục bộ phù hợp với từng bounded context:

~~~text
orders-service:
  OrderCustomerSnapshot
  OrderAddress

payments-service:
  PayerReference
  BillingProfile

shipping-service:
  Recipient
  DeliveryAddress
~~~

Các kiểu cục bộ có thể chứa một phần thông tin giống nhau nhưng biểu đạt ý nghĩa riêng của từng dịch vụ. Khi trao đổi, dịch vụ dùng API hoặc event contract có chủ đích và adapter ánh xạ sang mô hình nội bộ.

Điều này không có nghĩa phải sao chép mọi thứ. Những giá trị thực sự ổn định và có ngữ nghĩa chung, chẳng hạn CurrencyCode hoặc một định danh có hợp đồng rõ, có thể dùng chung nếu có owner và chính sách tương thích. Cần tránh chia sẻ toàn bộ domain model chỉ vì các nhóm có cùng từ vựng.

## 5. Đánh giá giá trị và chi phí của một thư viện

Trước khi tạo hoặc tiếp tục mở rộng thư viện dùng chung, hãy cân bằng lợi ích với chi phí phối hợp.

**Lợi ích có thể có:**

- Một implementation đã được kiểm thử thay cho nhiều bản sao.
- Chuẩn hóa hành vi kỹ thuật như retry, serialization hoặc logging.
- Vá lỗi bảo mật một lần rồi cung cấp cho nhiều consumer.
- Giảm công sức duy trì các thuật toán giống nhau.
- Cung cấp API hoặc adapter đã được hỗ trợ và tài liệu hóa.

**Chi phí có thể có:**

- Nhiều consumer phải theo dõi và nâng phiên bản.
- Thay đổi phải giữ tương thích với các consumer có tốc độ phát hành khác nhau.
- Owner phải kiểm tra tác động tới nhiều hệ thống.
- Dependency bắc cầu và runtime requirement lan tới mọi consumer.
- Thư viện trở thành điểm nghẽn khi nhiều nhóm cần thêm tính năng.
- Các nhóm khó thử nghiệm lựa chọn riêng vì bị ràng buộc bởi phiên bản chung.

Một bảng đánh giá đơn giản:

| Tiêu chí | Giá trị cao khi... | Rủi ro cao khi... |
| --- | --- | --- |
| Mức tái sử dụng | Nhiều consumer dùng cùng một hành vi ổn định | Consumer chỉ dùng một phần nhỏ và khác ngữ nghĩa |
| Độ ổn định hợp đồng | API ít thay đổi và có kiểm thử tương thích | API thay đổi theo nhu cầu từng nhóm |
| Tần suất phát hành | Nâng phiên bản ít cần phối hợp | Nhiều thay đổi phải phát hành cùng nhau |
| Quyền sở hữu | Có owner, SLA hỗ trợ và lộ trình version rõ | Không ai chịu trách nhiệm cuối cùng |
| Chi phí migration | Có thể nâng từng consumer | Cần rollout đồng thời |
| Khả năng thay thế | Consumer có thể dùng adapter hoặc implementation khác | Consumer phụ thuộc sâu vào chi tiết thư viện |

Một thư viện chỉ có giá trị khi phần dùng chung ổn định hơn chi phí phối hợp mà nó tạo ra. Nếu nhiều nhóm liên tục yêu cầu các biến thể riêng, có thể ranh giới chia sẻ đang đặt sai.

## 6. Phân tích đồ thị phụ thuộc và blast radius

Để đánh giá mức ảnh hưởng, hãy lập danh sách consumer trực tiếp và gián tiếp. Không chỉ đếm repository import thư viện; cần xác định các service thực sự sử dụng API nào và trong runtime nào.

~~~mermaid
flowchart TD
    L[shared-contracts v2]
    L --> O[orders-service]
    L --> P[payments-service]
    L --> S[shipping-service]
    O --> R[order-reporting]
    P --> F[fraud-detection]
    S --> T[tracking-service]
~~~

Nếu thư viện đổi kiểu tiền hoặc trạng thái đơn hàng, ảnh hưởng có thể đi xa hơn ba consumer trực tiếp. Các service phụ thuộc vào output của orders, payments hoặc shipping cũng có thể bị tác động.

Hãy ghi nhận:

- Consumer trực tiếp và phiên bản hiện dùng.
- API, class, schema hoặc module mà mỗi consumer sử dụng.
- Dependency bắc cầu và runtime requirement.
- Nhóm sở hữu consumer và tốc độ phát hành của họ.
- Khả năng deploy, rollback và chạy nhiều phiên bản song song.
- Consumer nào có thể bị ảnh hưởng ngữ nghĩa dù không biên dịch lại.

Không nên giả định mọi consumer dùng toàn bộ thư viện. API usage report, dependency analysis, code search hoặc telemetry có thể giúp xác định phần thực sự được dùng. Khi thiếu dữ liệu, ghi rõ mức độ chưa chắc chắn thay vì coi mọi dependency là giống nhau.

## 7. Dùng SemVer và chính sách tương thích một cách thực tế

Semantic Versioning (SemVer) thường dùng dạng MAJOR.MINOR.PATCH:

- PATCH: sửa lỗi tương thích ngược.
- MINOR: thêm chức năng tương thích ngược.
- MAJOR: thay đổi không tương thích ngược.

SemVer hữu ích khi thư viện có API được định nghĩa rõ và owner tuân thủ chính sách. Tuy nhiên, tăng số phiên bản không tự động làm thay đổi an toàn. Một thay đổi có thể giữ chữ ký nhưng đổi ngữ nghĩa; một thay đổi được gọi là patch vẫn có thể gây khác biệt về hiệu năng, cấu hình hoặc hành vi.

Chính sách version nên nêu:

- Những package hoặc module nào là public API.
- Những lớp hoặc package nào là internal và không được consumer phụ thuộc.
- Điều kiện tương thích source, binary và runtime.
- Cách thông báo deprecation và thời gian hỗ trợ.
- Quy trình phát hành security fix.
- Khoảng thời gian hỗ trợ các phiên bản đang được dùng.
- Cách xử lý consumer chưa thể nâng cấp.

Ví dụ khai báo dependency Maven:

~~~xml
<dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>shared-logging</artifactId>
    <version>2.4.1</version>
</dependency>
~~~

Việc pin version giúp consumer biết chính xác artifact đang dùng. Không nên mặc định mọi consumer phải cập nhật ngay lên phiên bản mới nhất nếu chưa kiểm tra tương thích và lộ trình hỗ trợ.

Với Gradle, có thể khai báo rõ phiên bản:

~~~kotlin
dependencies {
    implementation("com.acme.platform:shared-logging:2.4.1")
}
~~~

Quản lý dependency tập trung bằng version catalog hoặc dependency constraints giúp dễ kiểm soát, nhưng cũng có thể tạo một đợt nâng phiên bản đồng loạt nếu mọi dự án bị ép dùng cùng version. Hãy phân biệt quản lý tập trung để nhìn thấy phiên bản với bắt buộc mọi consumer nâng cùng lúc.

## 8. Thiết kế thay đổi tương thích ngược

Một thư viện dùng chung nên ưu tiên các thay đổi cho phép consumer nâng theo nhịp riêng khi điều đó phù hợp với nghiệp vụ.

Các kỹ thuật thường dùng:

### Thêm trước, loại bỏ sau

Khi thay một API, có thể thêm API mới trong khi giữ API cũ ở trạng thái deprecated:

~~~java
public final class FeeCalculator {
    public Money calculateTotal(Invoice invoice) {
        // API mới với ngữ nghĩa rõ
        return calculateIncludingTax(invoice);
    }

    @Deprecated
    public Money calculate(Invoice invoice) {
        // Giữ hành vi cũ trong giai đoạn chuyển đổi
        return calculateExcludingTax(invoice);
    }
}
~~~

Không nên thay đổi ý nghĩa của method cũ rồi chỉ đổi tên trong tài liệu. Nếu ngữ nghĩa khác, giữ hành vi cũ hoặc tạo major version mới với migration rõ.

### Expand-contract cho schema và API

Khi thêm trường hoặc đổi cấu trúc:

1. Expand: thêm trường hoặc endpoint mới mà consumer cũ vẫn hoạt động.
2. Migrate: nâng producer và consumer theo từng đợt.
3. Observe: xác nhận không còn traffic dùng trường hoặc endpoint cũ.
4. Contract: loại bỏ phần cũ sau thời gian hỗ trợ.

Ví dụ, thay trường customerName bằng displayName: trước tiên producer có thể cung cấp cả hai; consumer chuyển dần sang displayName; sau khi xác nhận toàn bộ consumer đã di trú mới loại bỏ customerName.

### Tách API public và implementation nội bộ

Không để consumer phụ thuộc vào lớp internal, package không export hoặc chi tiết cấu trúc dữ liệu. Một API nhỏ giúp owner thay đổi implementation mà ít ảnh hưởng tới consumer.

### Dùng adapter để bảo vệ consumer

Nếu một consumer cần chuyển đổi từ API cũ sang API mới, adapter tại consumer có thể giữ mô hình nội bộ ổn định. Việc chuyển đổi được thực hiện trong phạm vi consumer, thay vì yêu cầu mọi thành phần cùng sửa ngay.

## 9. Tránh thư viện common trở thành điểm hội tụ nghiệp vụ

Một thư viện common thường tăng dần phạm vi: ban đầu chứa string helper, sau đó thêm DateUtil, User, Order, ErrorCode, API client, configuration và mọi loại enum. Cuối cùng, nó trở thành một module khó phát hành vì mọi thay đổi đều có thể ảnh hưởng tới nhiều nhóm.

Các dấu hiệu cần tách:

- Thư viện chứa các khái niệm thuộc nhiều bounded context.
- Consumer chỉ dùng một phần nhỏ nhưng phải nhận tất cả dependency bắc cầu.
- Các nhóm yêu cầu các biến thể hoặc lịch phát hành khác nhau.
- Một thay đổi nhỏ trong một tính năng buộc mọi consumer nâng phiên bản.
- Owner không thể xác định một hợp đồng có ý nghĩa cho toàn bộ consumer.
- Thư viện có dependency vào framework hoặc runtime mà không phải consumer nào cũng cần.

Có thể tách theo năng lực và hợp đồng:

~~~text
platform/
  logging-api/
  logging-slf4j-adapter/
  time-api/
  json-support/

orders/
  orders-domain/
  orders-application-api/

payments/
  payments-contract/
  payments-provider-adapter/
~~~

Không cần tách thành nhiều artifact chỉ để giảm số dòng mã. Chỉ tách khi module có lý do thay đổi, consumer, dependency hoặc vòng đời phát hành riêng. Nếu hai phần luôn thay đổi cùng nhau và luôn được sử dụng cùng nhau, giữ chúng gần nhau có thể đơn giản hơn.

## 10. Khi nào nên sao chép một phần mã thay vì dùng thư viện chung?

Sao chép mã thường bị xem là xấu, nhưng một bản sao nhỏ và có chủ đích đôi khi giảm liên kết tốt hơn một dependency dùng chung không ổn định.

Có thể cân nhắc giữ implementation cục bộ khi:

- Đoạn mã nhỏ, thuần và ít thay đổi.
- Consumer có ngữ nghĩa hoặc quy tắc khác nhau.
- Thư viện chung đang gây phối hợp phát hành lớn hơn chi phí bảo trì bản sao.
- Consumer cần kiểm soát thời điểm nâng cấp độc lập.
- Không có owner hoặc cam kết hỗ trợ cho thư viện.

Không nên sao chép logic nghiệp vụ phức tạp hoặc quy tắc bảo mật chỉ để né dependency. Nếu hai bản sao cần luôn đồng nhất, hãy tạo một hợp đồng ổn định hoặc một quy trình đồng bộ có owner.

Một quyết định hợp lý có thể là:

| Tình huống | Hướng cân nhắc |
| --- | --- |
| Thuật toán thuần nhỏ, ít thay đổi | Giữ cục bộ nếu dependency không đáng giá |
| Parser phức tạp, có nhiều lỗi đã được sửa và dùng cùng semantics | Thư viện chung có version và owner |
| Mô hình nghiệp vụ khác nhau giữa bounded context | Mô hình cục bộ và adapter |
| Chuẩn hóa logging hoặc tracing | Thư viện nền tảng với API nhỏ |
| SDK provider thay đổi thường xuyên | Adapter riêng để cô lập SDK |
| Quy tắc phải thống nhất vì yêu cầu pháp lý hoặc nghiệp vụ | Hợp đồng chung có quản trị thay đổi rõ |

## 11. Contract test và kiểm thử tương thích

Thư viện dùng chung nên có kiểm thử cho API mà consumer dựa vào. Consumer cũng có thể cung cấp contract test để xác nhận phiên bản mới vẫn đáp ứng nhu cầu thực tế.

Các lớp kiểm thử:

- **Unit test thư viện:** kiểm tra implementation và quy tắc nội bộ.
- **API compatibility test:** kiểm tra public signatures và binary compatibility khi cần.
- **Contract test của consumer:** xác nhận các hành vi consumer mong đợi.
- **Integration test:** kiểm tra tương tác với framework, driver hoặc dịch vụ ngoài.
- **Compatibility matrix:** chạy một số tổ hợp phiên bản library, runtime và consumer quan trọng.

Ví dụ ma trận:

| Library version | Java runtime | Consumer A | Consumer B |
| --- | --- | --- | --- |
| 2.3.x | 17 | Đang hỗ trợ | Đang hỗ trợ |
| 2.4.x | 17 | Đã kiểm thử | Đang kiểm thử |
| 2.4.x | 21 | Đã kiểm thử | Chưa xác minh |
| 3.0.x | 21 | Migration cần thiết | Migration cần thiết |

Ma trận là công cụ quản lý hỗ trợ, không phải lời hứa rằng mọi tổ hợp đều được đảm bảo. Owner cần công bố tổ hợp được hỗ trợ và consumer cần xác minh tổ hợp mà họ triển khai.

Không nên chỉ kiểm tra rằng consumer biên dịch thành công. Semantic compatibility cần test kết quả, lỗi, thứ tự, đơn vị dữ liệu, timeout và các hành vi mà consumer dựa vào.

## 12. Quản trị owner và vòng đời thư viện

Một thư viện dùng chung cần có người chịu trách nhiệm. Nếu không, các nhóm có thể thêm API mà không thống nhất semantics, hoặc không ai xử lý lỗi và security update.

Owner nên công bố:

- Mục đích và phạm vi thư viện.
- Consumer được hỗ trợ.
- Public API và phần internal.
- Chính sách versioning và deprecation.
- Lịch phát hành hoặc mức độ hỗ trợ.
- Quy trình đề xuất thay đổi không tương thích.
- Kênh báo lỗi, SLA phản hồi và người phê duyệt.
- Chính sách security fix và phiên bản được hỗ trợ.

Consumer cũng có trách nhiệm:

- Chỉ phụ thuộc vào API được hỗ trợ.
- Pin hoặc quản lý version rõ ràng.
- Chạy contract và integration test trước khi nâng.
- Theo dõi deprecation và thời hạn loại bỏ API cũ.
- Không trì hoãn nâng cấp bảo mật vượt chính sách hỗ trợ.

Một thư viện không cần một hội đồng lớn cho mọi thay đổi. Có thể dùng CODEOWNERS, changelog, pull request template, release notes và compatibility CI để giảm trao đổi thủ công. Quy trình nên tương xứng với mức ảnh hưởng.

## 13. Giảm phối hợp phát hành bằng chiến lược triển khai

Ngay cả khi cần nâng thư viện, không nhất thiết mọi consumer phải phát hành đồng thời. Một lộ trình có thể gồm:

1. Phát hành phiên bản tương thích ngược của thư viện.
2. Consumer thử nâng độc lập trong môi trường kiểm thử.
3. Triển khai consumer theo các đợt riêng.
4. Quan sát metric, log và lỗi tương thích.
5. Chỉ loại bỏ API cũ sau khi consumer đã di trú.

Nếu thay đổi không tương thích, có thể dùng hai phiên bản API hoặc contract song song trong giai đoạn chuyển tiếp. Ví dụ, endpoint v1 tiếp tục hoạt động trong khi consumer chuyển sang v2. Khi đã xác nhận không còn caller v1, owner mới loại bỏ nó theo chính sách đã thông báo.

Một số hệ thống cần đồng bộ vì chia sẻ database schema hoặc giao thức thời gian thực. Trong trường hợp đó, cần thừa nhận và quản lý phối hợp như một ràng buộc kiến trúc. Có thể giảm phạm vi bằng expand-contract, backward-compatible event và rollout có thứ tự.

Không nên duy trì tương thích vô thời hạn. API cũ có chi phí vận hành và kiểm thử. Hãy công bố thời hạn hỗ trợ, đo mức sử dụng và có quy trình loại bỏ có kiểm soát.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Đưa mọi lớp dùng chung vào một common library | Mọi thay đổi dễ ảnh hưởng mọi consumer | Tách theo hợp đồng và lý do thay đổi |
| Chia sẻ domain model giữa các bounded context | Ngữ nghĩa của một nhóm chi phối nhóm khác | Dùng mô hình nội bộ và adapter |
| Nghĩ SemVer tự đảm bảo tương thích | Semantic hoặc runtime breakage vẫn có thể xảy ra | Kiểm thử source, binary, runtime và semantics |
| Bắt mọi consumer nâng cùng phiên bản | Tạo release train và phụ thuộc lịch nhóm khác | Versioning và migration độc lập |
| Không có owner | API phát triển không kiểm soát, lỗi không ai xử lý | Gán owner và chính sách hỗ trợ |
| Public cả package internal | Consumer phụ thuộc vào implementation detail | Giới hạn API và module exports |
| Không kiểm tra dependency bắc cầu | Nâng một thư viện gây xung đột runtime | Theo dõi dependency graph và compatibility matrix |
| Giữ API cũ vô thời hạn | Tăng chi phí bảo trì và test matrix | Deprecation có thời hạn và usage tracking |
| Sao chép mọi thứ để tránh dependency | Phân kỳ logic và lỗi sửa không đồng bộ | Chỉ sao chép phần nhỏ, ổn định, có lý do |
| Nâng version mà không có contract test | Consumer có thể biên dịch nhưng sai hành vi | Kiểm thử hợp đồng thực tế của consumer |

## 15. Quy trình đánh giá một thư viện dùng chung

Khi quyết định tạo, giữ, nâng cấp hoặc tách một thư viện, hãy làm theo các bước:

1. **Xác định mục đích.** Thư viện chia sẻ thuật toán, adapter kỹ thuật, schema hay quy tắc nghiệp vụ?
2. **Lập danh sách consumer.** Xác định consumer trực tiếp, gián tiếp, phiên bản đang dùng và owner.
3. **Đo phạm vi sử dụng.** API/package nào thực sự được dùng? Có consumer phụ thuộc vào phần internal không?
4. **Phân loại liên kết.** Source, binary, runtime, semantic, data/schema hay operational?
5. **Đánh giá nhịp thay đổi.** Các phần trong thư viện có cùng lý do thay đổi và cùng lịch phát hành không?
6. **Tính chi phí phối hợp.** Một thay đổi cần bao nhiêu nhóm, bao nhiêu repository và bao nhiêu lần rollout?
7. **Kiểm tra hợp đồng.** Public API, SemVer, deprecation, compatibility matrix và contract test đã rõ chưa?
8. **Chọn phương án.** Giữ chung, tách module, tạo adapter, duy trì version song song hoặc giữ implementation cục bộ.
9. **Lập lộ trình di trú.** Expand-contract, nâng consumer theo đợt, quan sát và loại bỏ API cũ đúng hạn.
10. **Xác định ownership.** Ai duy trì thư viện, ai chấp nhận thay đổi và ai hỗ trợ consumer?

Checklist review:

- Thư viện đang chia sẻ mã hay chia sẻ một hợp đồng nghiệp vụ?
- Consumer có thể nâng phiên bản độc lập không?
- Có một nhóm owner và chính sách hỗ trợ rõ không?
- Thay đổi API có tương thích source, binary và semantic không?
- Dependency bắc cầu có làm consumer nâng runtime hoặc framework không?
- Các consumer có thật sự cần cùng mô hình dữ liệu không?
- Có thể tách phần biến động thành module hoặc adapter riêng không?
- Contract test có đại diện cho nhu cầu thực tế của consumer không?
- Có cách rollout và rollback độc lập không?
- API cũ có deprecation window và cách đo usage không?

## 16. Kết luận

Thư viện dùng chung giúp tái sử dụng nhưng cũng có thể tạo phụ thuộc phát hành giữa các nhóm. Rủi ro lớn nhất thường không nằm ở số dòng mã được chia sẻ mà ở hợp đồng, ngữ nghĩa và vòng đời thay đổi mà nhiều consumer phải cùng tuân theo.

Hãy phân biệt tái sử dụng implementation với chia sẻ mô hình nghiệp vụ, lập bản đồ consumer và các loại phụ thuộc, quản lý public API bằng chính sách versioning và contract test, đồng thời cung cấp lộ trình nâng cấp độc lập. Khi một thư viện chứa nhiều lý do thay đổi hoặc buộc các nhóm phối hợp liên tục, hãy xem xét tách module, tạo adapter hoặc giữ mô hình cục bộ. Một ranh giới tốt giúp consumer sử dụng năng lực chung mà vẫn có thể thay đổi và phát hành theo nhịp phù hợp với trách nhiệm của mình.
