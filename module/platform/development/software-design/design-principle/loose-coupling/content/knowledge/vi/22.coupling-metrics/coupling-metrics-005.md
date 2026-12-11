# Phân biệt cùng thay đổi do nghiệp vụ với cùng thay đổi do ranh giới sai

## Mục tiêu bài học

Khi xem lịch sử Git, ta có thể nhận thấy một số module hoặc file thường xuyên được sửa cùng nhau. Hiện tượng đó được gọi là *co-change* hoặc *change coupling*. Nó có thể phản ánh một quy tắc nghiệp vụ thực sự đi qua nhiều thành phần. Nhưng nó cũng có thể là dấu hiệu các thành phần không liên quan đang bị buộc vào cùng một module, schema, helper hoặc cấu hình.

Không phải mọi lần cùng thay đổi đều là thiết kế xấu. Một quy tắc thuế thay đổi có thể hợp lý khi làm thay đổi cách tính giá, lập hóa đơn và hoàn tiền. Ngược lại, một thay đổi nhỏ trong DTO dùng chung có thể buộc nhiều feature độc lập phải sửa dù chúng chỉ cần những góc nhìn dữ liệu khác nhau.

Trong thiết kế liên kết lỏng (Loose Coupling), mục tiêu là nhận ra nguyên nhân của sự đồng thay đổi trước khi quyết định gộp, tách hoặc tạo abstraction. Sau bài học, bạn có thể:

- Phân biệt co-change do cùng một lý do nghiệp vụ với co-change do phụ thuộc cấu trúc không phù hợp.
- Đọc lịch sử thay đổi như một nguồn bằng chứng, không xem nó là kết luận tự động về chất lượng thiết kế.
- Kết hợp change coupling với cohesion, dependency direction, ownership và ranh giới dữ liệu.
- Nhận diện các tín hiệu giả do refactor diện rộng, formatting, generated code hoặc quy trình review.
- Quyết định khi nào nên giữ các module riêng, chia sẻ một policy hoặc tách hợp đồng.
- Lập kế hoạch cải tiến ranh giới dựa trên các thay đổi thực tế.

## 1. Co-change là gì?

Co-change xảy ra khi hai hoặc nhiều phần của hệ thống thường được sửa trong cùng một commit, pull request hoặc nhóm thay đổi nhằm hoàn thành một mục tiêu. Ví dụ, `OrderPricingService.java` và `InvoiceCalculator.java` được sửa cùng nhau mỗi khi chính sách thuế thay đổi.

Co-change mô tả mối liên hệ giữa các thay đổi theo thời gian. Nó không tự chứng minh rằng:

- hai class gọi trực tiếp nhau;
- hai module có dependency source code;
- một module phải được gộp vào module kia;
- ranh giới hiện tại chắc chắn sai;
- mọi thay đổi trong tương lai sẽ cần sửa cả hai.

Co-change là một tín hiệu cần giải thích bằng ngữ cảnh nghiệp vụ và cấu trúc hệ thống.

### 1.1. Phân biệt các khái niệm liên quan

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Structural coupling | Thành phần nào phụ thuộc trực tiếp vào thành phần nào? | `OrderService` import `JpaOrderRepository` |
| Change coupling | Những thành phần nào thường được sửa cùng nhau? | Mỗi lần đổi chính sách thuế đều sửa pricing và invoice |
| Cohesion | Các phần bên trong một module có cùng phục vụ một trách nhiệm không? | Pricing module sở hữu các quy tắc tính giá |
| Semantic coupling | Hai thành phần có cùng phụ thuộc vào ý nghĩa hoặc quy tắc dù không gọi nhau trực tiếp không? | Hai service tự triển khai cùng một quy tắc làm tròn tiền |
| Temporal coupling | Một thao tác có phải xảy ra trước thao tác khác không? | Phải lưu đơn hàng trước khi phát event xác nhận |

Một cặp module có thể không có import trực tiếp nhưng vẫn có change coupling mạnh vì cùng phụ thuộc một quy tắc nghiệp vụ. Ngược lại, hai class có dependency trực tiếp nhưng hiếm khi thay đổi cùng nhau vì abstraction giữa chúng ổn định.

### 1.2. Cùng thay đổi không đồng nghĩa cùng trách nhiệm

Hai module có thể thay đổi cùng lúc vì một yêu cầu sản phẩm tác động đến nhiều capability. Điều đó không nhất thiết có nghĩa chúng nên nằm trong cùng module. Một thay đổi nghiệp vụ có thể cần phối hợp qua nhiều bounded context, service hoặc adapter.

Ngược lại, hai class nằm trong cùng một package có thể phục vụ những lý do thay đổi hoàn toàn khác nhau. Việc đặt gần nhau trên filesystem không chứng minh chúng có cohesion tốt.

## 2. Hai nguyên nhân chính của co-change

### 2.1. Co-change do cùng một lý do nghiệp vụ

Co-change có thể là hợp lý khi các thành phần cùng hiện thực một khái niệm, invariant hoặc quyết định nghiệp vụ.

Ví dụ, quy định thuế thay đổi và hệ thống phải cập nhật:

- cách tính thuế trong báo giá;
- cách ghi thuế trên hóa đơn;
- cách tính phần thuế được hoàn khi trả hàng.

Ba thành phần có thể thuộc các module khác nhau, nhưng cùng phải tuân thủ một quy tắc pháp lý. Nếu chúng thay đổi cùng lúc vì cùng một thay đổi trong chính sách thuế, đó có thể là sự đồng bộ nghiệp vụ có chủ đích.

Đặc điểm thường thấy:

- Các thay đổi có cùng lý do nghiệp vụ được mô tả trong yêu cầu hoặc quyết định.
- Có một invariant hoặc định nghĩa domain giải thích vì sao các phần phải nhất quán.
- Người sở hữu nghiệp vụ có thể giải thích mối liên hệ mà không viện dẫn chi tiết kỹ thuật.
- Việc phối hợp giữa các module là một phần có chủ đích của quy trình thay đổi.
- Các module vẫn có thể giữ hợp đồng riêng, dữ liệu riêng và trách nhiệm riêng.

### 2.2. Co-change do ranh giới sai

Co-change cũng có thể xuất hiện vì các phần độc lập bị buộc vào cùng một chi tiết triển khai.

Ví dụ, `CustomerDto` dùng chung cho billing, shipping, marketing và support. Một feature chỉ cần đổi cách hiển thị tên người nhận, nhưng vì DTO chứa nhiều trường và logic của tất cả consumer, một thay đổi nhỏ buộc nhiều module cập nhật mapping, validation và test.

Đặc điểm thường thấy:

- Các thành phần thay đổi vì một chi tiết kỹ thuật dùng chung, không phải vì cùng một invariant nghiệp vụ.
- Một consumer bị buộc phải biết field hoặc trạng thái mà nó không sử dụng.
- Thay đổi ở một feature làm phát sinh compile/test failures ở các feature không liên quan.
- Một module trung tâm hoặc shared package có quá nhiều trách nhiệm và nhiều nhóm phải chỉnh sửa.
- Các module không thể triển khai hoặc phát hành độc lập dù nghiệp vụ không yêu cầu đồng bộ.

Ranh giới sai không chỉ nằm ở việc chia package. Nó có thể xuất hiện trong schema, DTO, database table, cấu hình, shared library, event contract hoặc ownership của dữ liệu.

## 3. Phân biệt bằng câu hỏi về lý do thay đổi

Khi hai phần thường xuyên cùng thay đổi, đừng bắt đầu bằng câu hỏi “có nên gộp chúng không?”. Hãy xác định điều gì buộc chúng phải thay đổi cùng nhau.

| Câu hỏi chẩn đoán | Nghiêng về co-change nghiệp vụ | Nghiêng về ranh giới sai |
|---|---|---|
| Cùng thay đổi để đáp ứng điều gì? | Một quy tắc hoặc invariant chung | Một helper, schema hoặc implementation dùng chung |
| Nếu tách ra, có vi phạm nghiệp vụ không? | Có thể tạo kết quả không nhất quán | Không, nếu hợp đồng được thiết kế đúng |
| Consumer có cần cùng dữ liệu/logic không? | Có cùng khái niệm cần được bảo vệ | Chỉ dùng một phần nhỏ hoặc cần projection khác nhau |
| Ai sở hữu quyết định? | Một capability hoặc domain owner rõ | Nhiều nhóm cùng sửa một module không có ownership rõ |
| Điều gì làm test của phần khác thất bại? | Thay đổi invariant thực sự cần phối hợp | Thay đổi field, helper hoặc cấu hình không liên quan |
| Có thể thay đổi một phía độc lập không? | Có giới hạn do nghiệp vụ | Đáng lẽ có thể, nhưng chi tiết kỹ thuật đang cản trở |

Một câu trả lời đơn lẻ chưa đủ. Hãy kết hợp lịch sử thay đổi, dependency graph, hợp đồng và trao đổi với người hiểu nghiệp vụ.

## 4. Ví dụ: cùng thay đổi do một invariant nghiệp vụ

Giả sử hệ thống áp dụng chính sách thuế theo vùng. Cùng một quyết định thuế phải được phản ánh trong báo giá, hóa đơn và hoàn tiền.

```mermaid
flowchart TD
    P[Tax Policy Change] --> Q[Pricing]
    P --> I[Invoicing]
    P --> R[Refunds]
    Q --> O[Customer Quote]
    I --> D[Invoice Record]
    R --> F[Refund Amount]
```

Ba module có thể cùng thay đổi khi chính sách thuế đổi. Điều quan trọng là xác định chính sách thuế thuộc domain nào và cách chia sẻ định nghĩa.

### 4.1. Khi nào nên chia sẻ policy?

Nếu ba module phải áp dụng cùng một công thức và cùng cách diễn giải thuế, có thể tạo một domain policy hoặc contract ổn định:

```java
public interface TaxPolicy {
    TaxBreakdown calculate(TaxableAmount amount, TaxJurisdiction jurisdiction);
}
```

Các module sử dụng policy qua hợp đồng phù hợp với kiến trúc. Implementation có thể được đặt trong module sở hữu chính sách thuế hoặc được cung cấp qua một service/port.

Tuy nhiên, không nên đưa mọi dữ liệu của pricing, invoice và refund vào một model khổng lồ. Mỗi module vẫn có thể sở hữu cách lưu trữ, workflow và trạng thái riêng.

### 4.2. Cùng thay đổi có thể là tín hiệu cohesion tốt

Nếu các thay đổi đều xoay quanh một khái niệm nghiệp vụ và có một owner chịu trách nhiệm, việc nhiều file cùng đổi có thể phản ánh tính nhất quán cần thiết. Tách chúng chỉ để giảm số file đồng thay đổi có thể làm quy tắc nghiệp vụ bị phân tán và khó giữ đúng.

Mục tiêu là đặt policy ở nơi có ownership đúng, giữ contract rõ và giảm dependency triển khai không cần thiết. Không phải làm cho mọi thay đổi chỉ chạm một file.

## 5. Ví dụ: cùng thay đổi do một ranh giới dữ liệu sai

Giả sử bốn capability dùng chung một DTO:

```java
public class CustomerDto {
    public String legalName;
    public String displayName;
    public String shippingLabel;
    public String marketingSegment;
    public String supportTier;
    public String billingAddress;
    public String deliveryInstructions;
}
```

Billing chỉ cần tên pháp lý và địa chỉ hóa đơn. Shipping cần tên người nhận và hướng dẫn giao hàng. Marketing cần phân khúc. Support cần tier hỗ trợ.

Khi một feature thêm hoặc đổi field, mọi consumer có thể phải cập nhật dù semantics của field không liên quan đến họ. DTO trở thành điểm ghép các capability.

### 5.1. Tách contract theo nhu cầu consumer

```java
public record BillingCustomerView(
    String legalName,
    PostalAddress billingAddress
) {}

public record ShippingRecipient(
    String recipientName,
    PostalAddress deliveryAddress,
    String deliveryInstructions
) {}

public record MarketingCustomerProfile(
    String customerId,
    String segment
) {}
```

Các contract riêng cho phép mỗi capability tiến hóa theo nhu cầu của nó. Nếu một khái niệm thật sự được chia sẻ, như `PostalAddress`, hãy chia sẻ đúng phần ngữ nghĩa ổn định đó thay vì toàn bộ DTO tổng hợp.

### 5.2. Cẩn thận với việc tách quá mức

Không phải cứ có nhiều consumer là phải tạo một DTO riêng cho từng consumer. Nếu nhiều module cùng cần một khái niệm ổn định với semantics giống nhau, contract chung có thể hợp lý.

Tách khi nhu cầu, vòng đời hoặc lý do thay đổi thực sự khác nhau. Giữ chung khi có cùng định nghĩa nghiệp vụ, ownership rõ và thay đổi đồng bộ là một yêu cầu có chủ đích.

## 6. Phân tích lịch sử co-change

Lịch sử Git giúp tìm các cặp file hoặc module thường xuất hiện trong cùng change set. Đây là nguồn bằng chứng thực tế về cách hệ thống được thay đổi.

### 6.1. Chọn đơn vị phân tích

Có thể phân tích theo:

- file;
- class hoặc package;
- module hoặc service;
- nhóm schema/API;
- capability hoặc bounded context.

Phân tích ở cấp file dễ thu thập nhưng nhiều nhiễu. Phân tích ở cấp module dễ liên hệ kiến trúc hơn nhưng có thể che mất một cặp class cụ thể. Nên bắt đầu ở mức phù hợp với câu hỏi, sau đó drill down.

### 6.2. Co-change frequency

Một phép đo đơn giản là số change set chứa đồng thời A và B:

\[
coChange(A,B) = |\{c : A \in c \land B \in c\}|
\]

Trong đó `c` là một commit hoặc change set đã chọn. Số đếm thô hữu ích để tìm cặp thường xuyên cùng xuất hiện, nhưng module lớn hoặc thay đổi nhiều sẽ tự nhiên có số đếm cao.

### 6.3. Tỷ lệ đồng thay đổi

Có thể chuẩn hóa bằng Jaccard similarity:

\[
J(A,B) = \frac{|C_A \cap C_B|}{|C_A \cup C_B|}
\]

`C_A` là tập change set có sửa A, `C_B` là tập change set có sửa B. Jaccard cao cho biết phần lớn các lần thay đổi của A hoặc B thường xuất hiện cùng nhau.

Một cách nhìn khác là xác suất có điều kiện:

\[
P(B\mid A) = \frac{|C_A \cap C_B|}{|C_A|}
\]

Nó trả lời: trong các lần A thay đổi, bao nhiêu lần B cũng thay đổi? Có thể tính cả `P(A|B)` vì hai hướng có thể khác nhau.

Các chỉ số này chỉ mô tả đồng xuất hiện. Chúng không cho biết nguyên nhân và không thay thế đánh giá domain.

### 6.4. Ví dụ bảng co-change

| Cặp module | Change set cùng sửa | Lần sửa A | Lần sửa B | Jaccard |
|---|---:|---:|---:|---:|
| Pricing – Invoicing | 12 | 15 | 14 | 12 / 17 ≈ 0,71 |
| Customer – Marketing | 10 | 28 | 12 | 10 / 30 ≈ 0,33 |
| Catalog – Support | 2 | 16 | 20 | 2 / 34 ≈ 0,06 |

Pricing và Invoicing có tỷ lệ đồng thay đổi cao trong ví dụ. Đây là ứng viên cần điều tra. Customer và Marketing có số lần cùng sửa khá lớn, nhưng tần suất riêng của Customer cũng cao; tỷ lệ giúp đặt con số vào bối cảnh. Catalog và Support ít đồng thay đổi hơn.

Không nên dùng các con số minh họa này làm ngưỡng chất lượng phổ quát. Ý nghĩa phụ thuộc kích thước repository, cách nhóm commit, loại công việc và chu kỳ release.

## 7. Tránh kết luận sai từ lịch sử Git

Một số hoạt động tạo co-change mà không phản ánh quan hệ nghiệp vụ hoặc ranh giới sai.

### 7.1. Refactor diện rộng

Đổi package name, chuẩn hóa import, thay logger hoặc nâng framework có thể chạm nhiều module trong cùng một commit. Đây là thay đổi kỹ thuật diện rộng, không nhất thiết là change coupling thường xuyên trong công việc nghiệp vụ.

### 7.2. Formatting và generated code

Formatter, code generator, cập nhật snapshot hoặc sinh lại client SDK có thể làm nhiều file thay đổi cùng nhau. Cần tách các commit máy móc khỏi change set nghiệp vụ trước khi phân tích.

### 7.3. Cách nhóm commit và pull request

Một pull request có thể gom nhiều ticket độc lập, hoặc một thay đổi nghiệp vụ có thể được chia thành nhiều commit. Phân tích theo commit có thể cho kết quả khác phân tích theo pull request hoặc issue.

Chọn đơn vị phù hợp và ghi lại cách lọc dữ liệu. Không trộn các loại change set mà không hiểu cách nhóm của nhóm phát triển.

### 7.4. Thay đổi do test hoặc cấu hình chung

Một file test fixture, parent POM, version catalog hoặc pipeline dùng chung có thể khiến nhiều module xuất hiện trong cùng change set. Điều đó có thể là coupling build/tooling, nhưng chưa đủ để kết luận các domain capability nên gộp.

### 7.5. Thay đổi đồng thời do cùng người hoặc cùng đợt phát hành

Một developer có thể thường xuyên làm nhiều module, hoặc nhóm release có thói quen sửa một loạt file trước khi phát hành. Co-change có thể phản ánh tổ chức công việc hơn là cấu trúc code. Hãy kiểm tra issue, tác giả, thời gian và mục tiêu thay đổi.

## 8. Kết hợp co-change với cohesion và dependency graph

Co-change là một tín hiệu. Để hiểu ranh giới, cần đặt nó cạnh các dữ liệu khác.

| Bằng chứng | Điều nó cho biết | Giới hạn |
|---|---|---|
| Co-change history | Những phần thường được sửa cùng nhau | Không giải thích lý do |
| Dependency graph | Các quan hệ source/build/runtime hiện có | Không cho biết mọi quan hệ nghiệp vụ |
| Change request/reason | Ý định và quy tắc khiến thay đổi xảy ra | Mô tả có thể thiếu hoặc không nhất quán |
| Ownership | Nhóm/capability chịu trách nhiệm quyết định | Team boundary không luôn trùng domain boundary |
| Cohesion review | Các phần có cùng lý do thay đổi và trách nhiệm không | Cần hiểu domain và ngữ cảnh |
| Test failure pattern | Thành phần nào thường phải cập nhật test khi thay đổi | Snapshot hoặc test dùng chung có thể gây nhiễu |

### 8.1. Co-change cao và dependency cao

Nếu hai module vừa có dependency trực tiếp vừa thường xuyên thay đổi cùng nhau, có thể có coupling mạnh. Nhưng vẫn cần hỏi dependency đó có đúng theo hợp đồng hay không. Một application service gọi port ổn định của adapter không nhất thiết là ranh giới sai.

### 8.2. Co-change cao nhưng không có dependency trực tiếp

Đây có thể là semantic coupling: cùng một quy tắc được sao chép ở nhiều nơi, hoặc nhiều module cùng phải phản ứng với một thay đổi nghiệp vụ. Cần tìm xem quy tắc có một owner chung không và có nên chia sẻ policy/contract hay không.

### 8.3. Dependency cao nhưng co-change thấp

Một module có thể phụ thuộc vào thư viện hoặc port ổn định. Nếu hợp đồng ít thay đổi và consumer không bị ảnh hưởng bởi implementation, dependency đó có thể là hợp lý.

### 8.4. Co-change thấp nhưng boundary vẫn sai

Một dependency nguy hiểm có thể chưa tạo co-change vì chưa có thay đổi liên quan trong khoảng dữ liệu quan sát. Ví dụ, domain import một framework nhưng chưa có đợt nâng framework nào. Không thấy co-change không chứng minh coupling không tồn tại.

## 9. Ma trận diễn giải và hướng xử lý

| Tín hiệu | Câu hỏi cần xác minh | Hướng xử lý có thể phù hợp |
|---|---|---|
| Co-change cao, cùng invariant nghiệp vụ | Có một policy/owner chung không? | Giữ boundary hoặc đặt policy ở nơi sở hữu đúng |
| Co-change cao, chi tiết kỹ thuật chung | Các module có thực sự cần cùng abstraction không? | Tách adapter, contract hoặc cấu hình theo consumer |
| Co-change cao, cùng DTO nhưng nhu cầu khác | Consumer có dùng cùng semantics không? | Tạo projection/contract nhỏ theo capability |
| Co-change cao, copy-paste quy tắc | Có một khái niệm nghiệp vụ duy nhất không? | Chia sẻ domain policy hoặc contract có tên |
| Co-change thấp, dependency ổn định | Hợp đồng có rõ và ổn định không? | Giữ dependency, theo dõi khi có thay đổi |
| Co-change thấp, dependency ngược nguy hiểm | Có vi phạm hướng phụ thuộc đã định không? | Sửa dependency direction dù số liệu thấp |
| Nhiều module cùng sửa shared helper | Helper có đang sở hữu nhiều lý do thay đổi không? | Chia helper theo capability hoặc đặt logic tại owner |

Không có một ngưỡng co-change nào tự quyết định refactor. Hãy dùng bảng này để đặt câu hỏi và thu thập bằng chứng.

## 10. Quy trình điều tra một cặp co-change

### Bước 1: Chọn cặp có ý nghĩa

Tìm cặp module/file có tần suất hoặc tỷ lệ co-change đáng chú ý. Ưu tiên cặp gây nhiều effort review, coordination hoặc regression.

### Bước 2: Lấy các change set đại diện

Đọc một số commit/pull request cùng sửa hai phần. Không chỉ nhìn thống kê tổng. Chọn cả thay đổi gần đây và thay đổi có mục tiêu khác nhau.

### Bước 3: Phân loại lý do nghiệp vụ

Gắn từng change set vào nhóm: cùng invariant, cùng capability, cùng API/schema, thay đổi kỹ thuật diện rộng, formatting/generated code hoặc nguyên nhân khác.

### Bước 4: Tìm quan hệ cấu trúc

Kiểm tra import, method call, shared model, database schema, event contract, build dependency, configuration và helper được dùng chung.

### Bước 5: Kiểm tra ownership

Xác định ai sở hữu khái niệm nghiệp vụ, ai quyết định schema và ai phải phối hợp khi thay đổi. Nếu nhiều nhóm cùng sửa một module trung tâm, tìm hiểu nguyên nhân.

### Bước 6: Đặt giả thuyết

Ví dụ: “Pricing và Invoicing cùng đổi vì áp dụng một tax policy” hoặc “Shipping và Marketing cùng đổi vì dùng DTO Customer quá rộng”. Giả thuyết phải giải thích được các change set đã xem.

### Bước 7: Kiểm tra bằng một thay đổi điển hình

Mô phỏng hoặc xem xét một thay đổi tương tự: nếu ranh giới được điều chỉnh, phần nào còn phải đổi? Nếu tách contract, có giữ được invariant không? Nếu chia policy, ai sở hữu version và rollout?

### Bước 8: Chọn hành động nhỏ nhất giải quyết nguyên nhân

Có thể giữ nguyên thiết kế, tạo policy chung, tách DTO, chuyển dependency qua port, phân tách shared helper hoặc thay đổi ownership. Không refactor chỉ để giảm một chỉ số.

### Bước 9: Theo dõi sau thay đổi

So sánh co-change, số module phải sửa, số lần phối hợp, thời gian hoàn thành và regression sau một khoảng thời gian đủ dài. Mục tiêu là cải thiện khả năng thay đổi, không phải tối ưu một metric đơn lẻ.

## 11. Ví dụ: điều tra một shared module quá rộng

Một module `customer-common` chứa:

- `CustomerDto`;
- `AddressFormatter`;
- `MarketingSegment`;
- `SupportTier`;
- `BillingAddressValidator`;
- `ShippingInstructionNormalizer`.

Billing, Shipping, Marketing và Support đều phụ thuộc module này. Trong lịch sử, mọi lần sửa module đều làm nhiều consumer cập nhật.

### 11.1. Phân tích nguyên nhân

| Thành phần | Capability thực sự sở hữu | Lý do thay đổi |
|---|---|---|
| `BillingAddressValidator` | Billing | Quy tắc hóa đơn/thuế |
| `ShippingInstructionNormalizer` | Shipping | Hướng dẫn giao hàng |
| `MarketingSegment` | Marketing | Phân khúc chiến dịch |
| `SupportTier` | Support | Chính sách hỗ trợ |
| `PostalAddress` | Có thể là contract dùng chung | Biểu diễn địa chỉ có semantics thống nhất |

Các class không cùng một lý do nghiệp vụ chỉ vì tên module có chữ `customer`. Module này gom nhiều capability khác nhau và tạo change coupling không cần thiết.

### 11.2. Hướng tách

```mermaid
flowchart TD
    C[Customer Common] --> B[Billing Contract]
    C --> S[Shipping Contract]
    C --> M[Marketing Contract]
    C --> H[Support Contract]
    C --> A[Shared Postal Address Value]
```

Sau refactor, các capability sở hữu quy tắc riêng. Chỉ phần địa chỉ có semantics thật sự chung được chia sẻ. Việc tách cần được thực hiện có kiểm soát để không tạo nhiều bản sao của cùng một invariant.

### 11.3. Tiêu chí thành công

- Thay đổi quy tắc billing không buộc Marketing sửa mapping không liên quan.
- Thay đổi shipping instruction không làm Support phải cập nhật.
- Các contract dùng chung có owner và semantics rõ.
- Không tạo vòng dependency hoặc shared module mới chứa lại mọi thứ.
- Các test contract vẫn bảo vệ dữ liệu được trao đổi giữa capability.

## 12. Khi nào nên giữ co-change xuyên ranh giới?

Một số thay đổi cần phối hợp qua nhiều module vì bản chất nghiệp vụ hoặc vì một quy trình phân tán. Không nên tách chỉ để mỗi module có thể thay đổi hoàn toàn độc lập trong mọi trường hợp.

Giữ sự phối hợp có chủ đích khi:

- nhiều thành phần cùng thực thi một invariant cần nhất quán;
- có một quy tắc pháp lý hoặc nghiệp vụ được định nghĩa chung;
- một workflow cần thay đổi trạng thái theo các bước phối hợp;
- contract thay đổi có kế hoạch và consumer phải được cập nhật theo version;
- các thành phần thuộc cùng một capability dù được triển khai ở nhiều module.

Trong trường hợp này, cần giảm coupling triển khai bằng contract rõ, versioning, adapter, event hoặc orchestration phù hợp. Sự phối hợp không nhất thiết biến mất; nó trở nên tường minh và có thể quản lý.

## 13. Khi nào cần sửa ranh giới?

Hãy xem xét refactor khi nhiều dấu hiệu cùng xuất hiện:

- Các thay đổi không có cùng lý do nghiệp vụ nhưng thường xuyên chạm cùng module.
- Consumer phải import hoặc hiểu nhiều field không thuộc capability của mình.
- Một shared package có nhiều owner và không có một khái niệm domain nhất quán.
- Một thay đổi implementation buộc consumer sửa dù public contract không đổi.
- Test của các feature độc lập liên tục fail do fixture hoặc helper dùng chung.
- Dependency graph có chu trình hoặc chiều phụ thuộc ngược.
- Một module không thể release độc lập do version của chi tiết nội bộ.
- Các nhóm phải phối hợp nhiều dù thay đổi không ảnh hưởng cùng invariant.

Một dấu hiệu đơn lẻ không đủ. Tìm một chuỗi bằng chứng liên kết giữa change history, cấu trúc và lý do nghiệp vụ.

## 14. Các hướng cải thiện ranh giới

### 14.1. Đặt quy tắc tại nơi sở hữu nghiệp vụ

Nếu nhiều nơi sao chép cùng một policy, xác định domain owner và cung cấp policy qua một abstraction phù hợp. Đừng đặt policy trong `CommonUtils` chỉ vì nhiều module gọi nó.

### 14.2. Tách contract theo capability

Nếu DTO hoặc interface chứa nhiều khái niệm không liên quan, tạo contract nhỏ theo nhu cầu consumer. Giữ các value object chung khi chúng thực sự có cùng semantics.

### 14.3. Ẩn implementation bằng port và adapter

Consumer phụ thuộc vào port ổn định. Adapter giữ SDK, database mapping hoặc chi tiết vendor. Thay implementation không buộc consumer thay đổi nếu contract vẫn giữ semantics.

### 14.4. Dùng event cho phản ứng độc lập

Khi một capability công bố sự kiện và các capability khác chỉ cần phản ứng, event có thể giảm lời gọi trực tiếp. Nhưng event schema, version, retry, duplicate và ordering vẫn là contract cần quản lý.

### 14.5. Chia shared library theo trách nhiệm

Một thư viện dùng chung nên có phạm vi nhỏ và ownership rõ. Nếu nó chứa nhiều nhóm quy tắc có nhịp thay đổi khác nhau, tách thành các module hoặc package có mục đích cụ thể.

### 14.6. Không tạo abstraction chỉ để làm metric đẹp

Một interface cho mỗi class hoặc một module mới cho mỗi file có thể làm cấu trúc phức tạp hơn mà không giảm coupling thực tế. Chỉ tạo boundary khi nó bảo vệ một hợp đồng, một ownership hoặc một lý do thay đổi có ý nghĩa.

## 15. Kiểm chứng sau refactor

Sau khi sửa ranh giới, cần xác nhận cả tính đúng nghiệp vụ và khả năng thay đổi.

| Loại kiểm tra | Điều cần xác nhận |
|---|---|
| Unit test | Policy và logic của từng capability vẫn đúng |
| Contract test | Consumer và provider hiểu cùng schema/semantics |
| Architecture test | Dependency direction và package boundary được giữ |
| Integration test | Luồng phối hợp giữa module vẫn hoạt động |
| Change-history review | Các thay đổi độc lập không còn kéo nhau sửa vô lý |
| Ownership review | Mỗi policy/schema có nơi chịu trách nhiệm rõ |

Không kỳ vọng co-change giảm về 0. Nếu hai module vẫn phải cùng đổi khi invariant chung thay đổi, đó có thể là hành vi đúng. Điều cần giảm là các thay đổi bị kéo theo bởi chi tiết nội bộ hoặc ranh giới dữ liệu quá rộng.

## 16. Những lỗi thường gặp

- **Coi mọi co-change là coupling xấu:** có thể tách một invariant nghiệp vụ ra nhiều nơi và làm sai kết quả.
- **Coi mọi co-change là hợp lý vì cùng một pull request:** không xem xét liệu các phần có cùng lý do thay đổi hay chỉ bị gom chung.
- **Chỉ nhìn số lần cùng sửa:** bỏ qua tần suất riêng, quy mô module và cách nhóm commit.
- **Không lọc refactor/formatting/code generation:** thống kê phản ánh công cụ thay vì domain.
- **Gộp module chỉ để giảm co-change:** làm module lớn hơn và tăng cohesion giả.
- **Tách mọi DTO dùng chung:** tạo nhiều bản sao của cùng một khái niệm và khiến invariant lệch nhau.
- **Tạo shared/common module mới:** chuyển coupling cũ sang một điểm tập trung khác.
- **Nhầm structural dependency với change coupling:** không có import trực tiếp vẫn có thể có semantic coupling.
- **Nhầm cùng owner với cùng capability:** cơ cấu nhóm có thể thay đổi và không phải lúc nào cũng phản ánh domain.
- **Không xem xét dependency direction:** giảm số lần sửa nhưng giữ chiều phụ thuộc nguy hiểm.
- **Không kiểm tra sau refactor:** thay đổi ranh giới có thể làm hỏng contract hoặc tạo duplicate behavior.
- **Tối ưu metric thay vì khả năng thay đổi:** số liệu đẹp nhưng thời gian phối hợp và rủi ro vẫn tăng.

## 17. Checklist tự đánh giá

- [ ] Đã xác định cặp module/file thường cùng thay đổi chưa?
- [ ] Đã đọc các change set đại diện và phân loại lý do thay đổi chưa?
- [ ] Các thay đổi có cùng một invariant hoặc khái niệm nghiệp vụ không?
- [ ] Nếu không thay đổi cùng nhau, có chi tiết kỹ thuật, schema, helper hoặc DTO nào buộc chúng phải sửa không?
- [ ] Đã lọc refactor diện rộng, formatting, generated code và thay đổi tooling chưa?
- [ ] Đã xem co-change cùng dependency graph, cohesion và ownership chưa?
- [ ] Có một domain owner hoặc capability chịu trách nhiệm cho policy/schema không?
- [ ] Consumer có đang nhận nhiều dữ liệu hoặc hành vi không cần thiết không?
- [ ] Tách contract có giữ được invariant và semantics chung không?
- [ ] Refactor có làm rõ dependency direction và encapsulation không?
- [ ] Đã kiểm thử unit, contract, architecture và integration sau thay đổi chưa?
- [ ] Có kế hoạch theo dõi co-change và effort phối hợp sau refactor không?

## 18. Kết luận

Co-change là dấu hiệu cho biết các phần của hệ thống thường được thay đổi cùng nhau, nhưng nguyên nhân có thể rất khác. Nếu các phần cùng đổi vì một invariant hoặc chính sách nghiệp vụ, sự phối hợp có thể là cần thiết và cần được hỗ trợ bằng contract rõ ràng. Nếu chúng cùng đổi vì shared DTO, helper, schema hoặc implementation không phù hợp, đó là tín hiệu cần xem lại ranh giới và ownership. Hãy đọc lịch sử thay đổi, xác minh lý do nghiệp vụ, đối chiếu dependency graph và cohesion rồi mới quyết định giữ, chia sẻ hay tách. Một thiết kế tốt không loại bỏ mọi lần cùng thay đổi; nó làm cho những lần phối hợp cần thiết trở nên có chủ đích và ngăn các thay đổi không liên quan kéo nhau đi cùng.
