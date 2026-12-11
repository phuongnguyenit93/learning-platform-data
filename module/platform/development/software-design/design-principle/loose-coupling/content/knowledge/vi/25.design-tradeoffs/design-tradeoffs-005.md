# Cân nhắc trùng một ít mã để tránh phụ thuộc dùng chung không phù hợp

## Mục tiêu

Tái sử dụng mã thường được xem là cách giảm trùng lặp và chi phí bảo trì. Tuy nhiên, chia sẻ một thư viện, module hoặc abstraction không phù hợp có thể tạo ra coupling lớn hơn phần mã được tiết kiệm. Hai thành phần có thể chỉ giống nhau ở vài dòng hiện tại nhưng khác nhau về lý do thay đổi, quy tắc nghiệp vụ, nhịp phát hành hoặc quyền sở hữu. Khi buộc chúng dùng chung một implementation, thay đổi của bên này có thể gây regression hoặc buộc bên kia nâng cấp theo.

Trong trường hợp đó, giữ một ít mã trùng lặp có chủ đích có thể là lựa chọn tốt hơn. Mỗi thành phần giữ quyền phát triển độc lập, tránh phụ thuộc phiên bản và tránh tạo một abstraction chung chỉ vì hình thức giống nhau.

Điều cần phân biệt là **trùng lặp mã** và **trùng lặp kiến thức nghiệp vụ**. Hai đoạn code có cấu trúc tương tự chưa chắc biểu diễn cùng một quy tắc. Ngược lại, nếu cùng một quy tắc quan trọng bị sao chép ở nhiều nơi, các bản sao có thể dần lệch nhau khi quy tắc thay đổi. Mục tiêu không phải tối đa hóa hoặc tối thiểu hóa số dòng trùng lặp, mà là giảm tổng chi phí thay đổi và giữ ranh giới trách nhiệm rõ ràng.

Sau bài học, bạn có thể:

- Phân biệt trùng lặp cú pháp với trùng lặp quy tắc hoặc kiến thức nghiệp vụ.
- Nhận diện shared dependency tạo coupling theo phiên bản, release và quyền sở hữu.
- Đánh giá khi nào giữ một ít mã trùng lặp là lựa chọn hợp lý.
- Xác định dấu hiệu cho thấy hai phần mã thực sự có cùng lý do thay đổi.
- Tránh tạo abstraction chung quá sớm hoặc quá rộng.
- Kiểm thử các bản triển khai độc lập mà vẫn bảo vệ hành vi cần giống nhau.
- Lập kế hoạch trích xuất shared component khi sự ổn định và nhu cầu dùng chung đã được chứng minh.

## 1. Trùng lặp mã không phải lúc nào cũng là coupling xấu

Giả sử hai module đều cần chuẩn hóa mã bưu chính. Mỗi module có một hàm ngắn gồm vài dòng. Nếu hai module phục vụ hai thị trường khác nhau, do hai nhóm khác nhau sở hữu và có quy tắc xác thực riêng, việc gom chúng vào một thư viện dùng chung có thể khiến thay đổi ở thị trường A buộc thị trường B phải nâng cấp.

Ngược lại, nếu cả hai module phải tuân theo cùng một chuẩn pháp lý do một nhóm sở hữu, cùng lịch thay đổi và cùng định nghĩa dữ liệu, việc chia sẻ một implementation có thể giảm nguy cơ lệch quy tắc.

Hình thức giống nhau không đủ để quyết định. Hãy xem xét:

- Hai đoạn code có cùng mục đích không?
- Chúng có thay đổi vì cùng một lý do không?
- Ai sở hữu quy tắc và quyết định khi quy tắc đổi?
- Các consumer có thể nâng cấp cùng nhau không?
- Thay đổi của một consumer có được phép ảnh hưởng consumer khác không?
- Chi phí giữ hai bản sao có thấp hơn chi phí phối hợp qua shared component không?

Một ít mã trùng lặp có thể là lựa chọn hợp lý khi nó giữ hai phần độc lập. Nhưng sao chép một quy tắc nghiệp vụ quan trọng mà không có owner hoặc cách kiểm tra sẽ tạo ra một loại coupling ngầm khác: các bản sao phải luôn được sửa đồng bộ.

## 2. Phân biệt trùng lặp cú pháp và trùng lặp kiến thức

Hai đoạn mã có thể trông giống nhau nhưng thể hiện các khái niệm khác nhau.

Ví dụ:

~~~java
boolean isEligible(Customer customer) {
    return customer.age() >= 18;
}
~~~

Một module dùng điều kiện này để cho phép đăng ký tài khoản; module khác dùng nó để xác định một loại ưu đãi. Cùng điều kiện tuổi không có nghĩa hai quy tắc có cùng semantics. Độ tuổi tối thiểu có thể thay đổi theo sản phẩm, khu vực hoặc quy định.

Ngược lại, hai đoạn mã khác nhau về cú pháp vẫn có thể chứa cùng một quy tắc:

~~~java
if (invoice.total().compareTo(limit) > 0) {
    reject();
}
~~~

~~~java
return invoice.total().isGreaterThan(limit)
    ? Decision.denied()
    : Decision.allowed();
~~~

Nếu cả hai đều biểu diễn một giới hạn tín dụng do cùng chính sách sở hữu, đó có thể là trùng lặp kiến thức dù code khác nhau.

Hãy đặt câu hỏi: nếu quy tắc thay đổi vào ngày mai, ai cần quyết định thay đổi và những thành phần nào phải tuân theo? Câu trả lời về quyền sở hữu và lý do thay đổi có giá trị hơn việc so sánh các dòng code.

## 3. Shared dependency có thể tạo nhiều loại coupling

Một thư viện dùng chung có thể tạo ra các phụ thuộc sau:

| Loại coupling | Ví dụ | Tác động |
|---|---|---|
| Source/API | Consumer gọi class và method của thư viện | Thay chữ ký buộc sửa hoặc build lại consumer |
| Version | Consumer phải nâng version để nhận fix | Nâng cấp một bên có thể ảnh hưởng bên khác |
| Release | Nhiều ứng dụng phải phát hành theo một nhịp | Giảm khả năng triển khai độc lập |
| Semantic | Consumer phụ thuộc ý nghĩa của hàm dùng chung | Thay semantics gây lỗi dù API không đổi |
| Runtime | Shared component dùng chung cache, thread hoặc registry | Lỗi có thể lan qua tài nguyên chung |
| Ownership | Một nhóm quyết định roadmap cho nhiều consumer | Consumer phải chờ hoặc phối hợp thay đổi |
| Configuration | Các ứng dụng phải thống nhất key hoặc default | Cấu hình sai hoặc lệch môi trường |

Một shared library có thể giảm số dòng code nhưng tăng số nhóm cần phối hợp, số consumer cần kiểm thử và số phiên bản phải duy trì.

Ví dụ, một thư viện chung chứa quy tắc tính phí vận chuyển cho cả marketplace và dịch vụ giao hàng nội bộ. Hai bên ban đầu cùng dùng công thức khoảng cách và khối lượng. Sau đó marketplace thêm phí theo vùng khuyến mãi, còn dịch vụ nội bộ tính theo hợp đồng doanh nghiệp. Nếu thư viện cố phục vụ cả hai bằng nhiều flag, điều kiện và callback, nó trở thành điểm phối hợp phức tạp.

## 4. Ví dụ: hai module có cùng vài dòng nhưng khác lý do thay đổi

Giả sử Billing và Fulfillment đều cần làm tròn số tiền đến hai chữ số thập phân.

Billing phải tuân theo quy tắc kế toán và làm tròn theo từng dòng hóa đơn. Fulfillment chỉ cần ước tính chi phí vận chuyển để hiển thị cho nhân viên kho. Một thư viện chung tên MoneyUtils có thể khiến hai nhóm dùng cùng một method, nhưng yêu cầu chính xác của họ khác nhau.

Nếu kế toán thay đổi cách làm tròn để đáp ứng quy định, Fulfillment có thể không cần thay đổi. Nếu Fulfillment cần làm tròn theo đơn vị tiền tệ hoặc cấu hình vùng, Billing không nên bị ảnh hưởng.

Có thể giữ hai hàm riêng với tên và ngữ nghĩa rõ:

~~~java
// Billing module: accounting rule
Money calculateInvoiceLineAmount(
    UnitPrice price,
    Quantity quantity
) {
    return price.multiply(quantity).roundForAccounting();
}
~~~

~~~java
// Fulfillment module: display estimate
Money estimateShippingDisplayAmount(
    RawShippingCost cost
) {
    return cost.roundForDisplay();
}
~~~

Hai hàm có thể dùng chung kiểu Money hoặc một primitive nhỏ, nhưng không nhất thiết phải dùng chung toàn bộ quy tắc làm tròn. Sự trùng lặp có chủ đích giúp mỗi module phản ánh đúng ngữ cảnh của nó.

Nếu sau này cả hai thực sự phải tuân theo cùng một chuẩn tiền tệ, có thể trích xuất phần quy tắc ổn định đó. Việc trích xuất nên dựa trên một quyết định về semantics và ownership, không chỉ vì hai hàm có cùng tên.

## 5. Khi nào nên giữ mã trùng lặp có kiểm soát?

Giữ riêng một đoạn mã nhỏ có thể phù hợp khi:

- Các phần mã thuộc hai bounded context khác nhau.
- Chúng có lý do thay đổi hoặc owner khác nhau.
- Shared component sẽ kéo theo dependency nặng hoặc framework không cần thiết.
- Các consumer có lịch phát hành và khả năng nâng cấp khác nhau.
- API dùng chung sẽ phải có nhiều option để đáp ứng semantics khác nhau.
- Chi phí duy trì vài dòng riêng thấp và dễ kiểm thử.
- Chưa hiểu đủ domain để đặt tên abstraction ổn định.
- Shared component sẽ buộc một module phụ thuộc vào chi tiết nội bộ của module khác.

Ví dụ, hai adapter có thể cùng chuyển một chuỗi ngày thành kiểu ngày. Nếu một adapter xử lý dữ liệu từ đối tác cũ với format riêng, adapter kia xử lý định dạng chuẩn của API công khai, hãy giữ mapping tại từng boundary. Một utility chung có thể vô tình làm mất khác biệt cần thiết.

Điều kiện quan trọng là duplication phải nhỏ, có chủ đích và được kiểm soát. Ghi nhận vì sao hai đoạn mã đang giống nhau nhưng chưa nên dùng chung, đồng thời có test bảo vệ hành vi riêng của từng module.

## 6. Khi nào nên trích xuất shared component?

Chia sẻ mã có thể phù hợp khi có bằng chứng rằng các consumer thực sự phụ thuộc vào cùng một quy tắc ổn định.

Dấu hiệu tích cực:

- Các consumer dùng cùng semantics, không chỉ cùng cấu trúc.
- Quy tắc có một owner rõ ràng.
- Consumer muốn thay đổi cùng nhau khi quy tắc thay đổi.
- API nhỏ, ổn định và không cần nhiều cờ để phân biệt hành vi.
- Shared component không kéo theo dependency hoặc runtime lifecycle không cần thiết.
- Có thể version hóa và phát hành theo chính sách mà consumer chấp nhận.
- Có contract test hoặc bộ test chung xác nhận hành vi.
- Việc dùng chung giảm đáng kể nguy cơ các bản sao lệch nhau.

Ví dụ, một chuẩn hóa định danh quốc gia được định nghĩa bởi một tổ chức và được nhiều module sử dụng theo cùng một phiên bản có thể là ứng viên tốt cho shared library. Nhưng nếu mỗi quốc gia hoặc bounded context có quy tắc khác nhau, cần tách policy hoặc giữ adapter riêng.

Đừng trích xuất abstraction chỉ vì hai đoạn code giống nhau hôm nay. Hãy quan sát cách chúng thay đổi qua thời gian và xác định điểm chung thực sự ổn định.

## 7. Tránh abstraction chung quá sớm

Abstraction quá sớm thường xuất hiện khi người thiết kế nhìn thấy hai trường hợp đầu tiên giống nhau và dự đoán chúng sẽ tiếp tục giống nhau.

Ví dụ:

~~~java
interface GenericValidator<T> {
    ValidationResult validate(T value, ValidationMode mode);
}
~~~

Ban đầu hai module dùng chung interface này. Sau đó một module cần xác thực đồng bộ, module kia cần gọi dịch vụ bên ngoài; một module cần trả lỗi đầu tiên, module kia cần thu thập tất cả lỗi; mode ngày càng nhiều và khó hiểu.

Abstraction bắt đầu phản ánh danh sách ngoại lệ thay vì một khái niệm ổn định.

Một hướng tốt hơn có thể là giữ hai policy độc lập:

~~~java
interface AccountEligibilityPolicy {
    EligibilityDecision evaluate(AccountApplication application);
}

interface PromotionEligibilityPolicy {
    PromotionDecision evaluate(PromotionRequest request);
}
~~~

Nếu cả hai có một thuật toán con thực sự giống nhau và ổn định, có thể trích xuất riêng phần đó mà không ép toàn bộ policy dùng chung một abstraction.

Một nguyên tắc hữu ích: trích xuất điểm chung nhỏ nhất có semantics rõ, thay vì gom các luồng nghiệp vụ khác nhau vào một framework tổng quát.

## 8. Shared library có thể biến thành điểm phát hành đồng bộ

Một shared library thường được version hóa. Khi API hoặc semantics thay đổi, consumer phải nâng version và kiểm tra tương thích.

~~~mermaid
flowchart TD
    L[Shared library change] --> V[New library version]
    V --> A[Consumer A upgrade]
    V --> B[Consumer B upgrade]
    V --> C[Consumer C upgrade]
    A --> T[Coordinated verification]
    B --> T
    C --> T
    T --> R[Release coordination]
~~~

Nếu consumer không thể nâng cấp độc lập, một fix nhỏ trong shared library có thể trở thành công việc phối hợp lớn. Một số hệ thống còn phải giữ nhiều phiên bản library cùng lúc hoặc phát hành các ứng dụng theo cùng lịch.

Hãy cân nhắc:

- Shared library có public API hay chỉ dùng nội bộ một repo?
- Consumer có thể nâng cấp độc lập không?
- Có chính sách semantic versioning và deprecation không?
- Có kiểm tra compatibility với các phiên bản consumer đang hoạt động không?
- Một fix bảo mật có buộc toàn bộ consumer phát hành ngay không?
- Có thể triển khai logic độc lập qua service/API thay vì library không?

Dùng chung code không đồng nghĩa phải dùng chung nhịp release. Nhưng nếu version của thư viện là điều kiện để mọi consumer tiếp tục hoạt động, coupling phát hành cần được đưa vào quyết định thiết kế.

## 9. Phân biệt dùng chung data type với dùng chung policy

Không phải mọi thứ được chia sẻ đều có cùng rủi ro. Một kiểu dữ liệu đơn giản thường ít ràng buộc hơn một policy nghiệp vụ.

Ví dụ:

- Một value object Money với currency và amount có thể là hợp đồng dữ liệu ổn định.
- Một hàm tính phí hoặc áp dụng thuế chứa chính sách có thể thay đổi theo ngữ cảnh.
- Một interface nhỏ mô tả khả năng có thể ổn định.
- Một base class chứa nhiều hook và lifecycle có thể tạo coupling mạnh.

Có thể chia sẻ kiểu dữ liệu nhưng giữ policy riêng:

~~~java
record Money(BigDecimal amount, Currency currency) {}

interface TaxPolicy {
    Money calculateTax(Invoice invoice);
}

interface MarketplaceTaxPolicy extends TaxPolicy {}
interface EnterpriseTaxPolicy extends TaxPolicy {}
~~~

Trong ví dụ này, Money biểu diễn một khái niệm dữ liệu chung. Các policy vẫn do ngữ cảnh tương ứng sở hữu. Không nên mặc định rằng cùng kiểu dữ liệu đồng nghĩa cùng quy tắc tính toán.

## 10. Trùng lặp có kiểm soát vẫn cần kiểm thử

Nếu giữ hai bản sao, cần bảo vệ chúng khỏi việc vô tình lệch nhau khi điểm chung thực sự phải được giữ.

Có thể sử dụng:

- Unit test riêng cho từng module.
- Test vector chung nếu một phần semantics cần giống nhau.
- Architecture test để ngăn module import implementation nội bộ của nhau.
- Contract test nếu các module giao tiếp qua API hoặc event.
- Golden test cho các trường hợp dữ liệu biên.
- Review checklist nhắc reviewer kiểm tra cả hai nơi khi quy tắc chung thay đổi.

Ví dụ, hai parser độc lập có thể cùng chạy trên một bộ dữ liệu chuẩn nhưng có thêm test riêng cho khác biệt từng miền:

~~~java
@ParameterizedTest
@MethodSource("sharedValidIdentifierExamples")
void acceptsSharedValidExamples(String value) {
    assertTrue(parserUnderTest().accepts(value));
}
~~~

Bộ test chung chỉ nên bao phủ những hành vi thực sự phải giống. Nếu dùng một bộ test giống hệt cho hai module nhưng semantics khác nhau, test có thể ép chúng đồng nhất sai cách.

Khi test vector được chia sẻ, hãy đặt nó trong test fixture hoặc contract test nhỏ, tránh kéo cả production library vào chỉ để tái sử dụng dữ liệu kiểm thử.

## 11. Đừng nhầm duplication với copy-paste thiếu kiểm soát

Giữ mã riêng không có nghĩa sao chép toàn bộ một module hoặc nhân bản code phức tạp rồi quên nguồn gốc.

Duplication có chủ đích nên có các đặc điểm:

- Phạm vi nhỏ và có ranh giới rõ.
- Mỗi bản nằm trong module sở hữu trách nhiệm tương ứng.
- Tên và comment giải thích semantics của module.
- Test độc lập bảo vệ hành vi.
- Có ghi nhận lý do chưa chia sẻ.
- Có tiêu chí xem xét lại nếu hai phần bắt đầu thay đổi cùng nhau.

Copy-paste thiếu kiểm soát thường có dấu hiệu:

- Sao chép cả logic không liên quan.
- Cùng một bug được sửa ở nơi này nhưng bỏ sót nơi khác.
- Không biết có bao nhiêu bản sao.
- Không rõ bản nào là nguồn chuẩn.
- Các bản sao dần có hành vi khác nhau ngoài ý muốn.
- Không có test hoặc owner theo dõi.

Một đoạn code được giữ riêng có chủ đích vẫn cần được bảo trì như bất kỳ code nào khác.

## 12. Đánh giá chi phí thay vì chỉ đếm số dòng

Có thể so sánh hai lựa chọn bằng tổng chi phí thay đổi.

| Yếu tố | Giữ mã riêng | Dùng shared component |
|---|---|---|
| Code ban đầu | Có một ít duplication | Ít code trùng hơn |
| Thay đổi riêng từng ngữ cảnh | Thường độc lập | Có thể cần option hoặc version mới |
| Thay đổi quy tắc chung | Phải cập nhật và kiểm tra nhiều nơi | Có thể sửa một nơi |
| Release | Consumer có thể phát hành riêng | Có thể phải nâng version đồng bộ |
| Testing | Test từng bản và test điểm chung | Test shared component và compatibility consumer |
| Ownership | Mỗi module tự sở hữu | Cần owner cho component chung |
| Rủi ro semantics lệch | Có nếu quy tắc thực sự giống nhau | Có nếu abstraction ép semantics khác nhau |
| Dependency footprint | Mỗi module có thể nhẹ hơn | Consumer phải mang dependency chung |

Không cần tính một điểm số chính xác cho mọi trường hợp. Hãy dùng bảng để làm rõ tradeoff và hỏi chi phí nào xuất hiện thường xuyên trong vòng đời hệ thống.

Một shared component có thể đáng giá dù tăng coupling nếu nó tập trung một quy tắc quan trọng, giảm lỗi nghiêm trọng và có owner rõ. Một ít duplication có thể đáng giá nếu nó tránh một dependency nặng hoặc một lịch phát hành đồng bộ không cần thiết.

## 13. Ví dụ quyết định: hai adapter xác thực địa chỉ

Hai ứng dụng cần xác thực địa chỉ. Cả hai có đoạn kiểm tra chuỗi rỗng và độ dài tối đa.

Nhưng một ứng dụng nhận địa chỉ từ người dùng cuối, chấp nhận cách viết linh hoạt và chuẩn hóa dấu câu. Ứng dụng kia nhận địa chỉ từ hệ thống logistics, cần giữ nguyên mã vùng và từ chối format không chuẩn.

Không nên vội tạo AddressValidator chung có hàng loạt flag như strictMode, normalizePunctuation, preservePostalCode, allowLegacyFormat. Một abstraction như vậy có thể làm mọi consumer phụ thuộc vào một API phức tạp và cùng chịu ảnh hưởng khi thêm option.

Có thể giữ hai adapter validator riêng và chia sẻ một primitive nhỏ nếu thật sự cần:

~~~java
boolean isBlank(String value) {
    return value == null || value.isBlank();
}
~~~

Tuy nhiên, ngay cả primitive này cũng không nhất thiết cần một shared library nếu dependency footprint lớn hơn lợi ích. Mỗi module có thể giữ vài dòng tương tự. Điều quan trọng là hai policy vẫn được kiểm thử theo yêu cầu riêng.

## 14. Ví dụ quyết định: cùng quy tắc cần được tập trung

Giả sử nhiều dịch vụ phải tính thuế theo cùng một biểu thuế do một cơ quan quy định. Mỗi service tự triển khai công thức và cập nhật theo lịch riêng. Khi biểu thuế thay đổi, một service cập nhật trễ có thể tạo hóa đơn sai.

Đây là trùng lặp kiến thức có rủi ro cao. Có thể cân nhắc:

- Một shared library có phiên bản biểu thuế rõ ràng.
- Một service tính thuế tập trung nếu cần cập nhật độc lập và có yêu cầu audit.
- Một package policy dùng chung do một owner chịu trách nhiệm.

Lựa chọn phụ thuộc latency, availability, audit, deployment và quyền sở hữu. Nếu dùng service trung tâm, hệ thống có thêm runtime dependency; nếu dùng library, consumer phải quản lý version. Không có phương án miễn phí.

Điểm cốt lõi là quy tắc thuế có cùng semantics và cùng owner. Trường hợp này khác với hai hàm chỉ giống cú pháp nhưng phục vụ hai chính sách khác nhau.

## 15. Quy trình ra quyết định giữ riêng hay trích xuất

Khi phát hiện code trùng lặp, hãy đi theo các bước:

1. **Xác định mục đích:** hai đoạn code giải quyết cùng một vấn đề nghiệp vụ hay chỉ cùng hình thức?
2. **Xác định owner:** ai quyết định semantics và chịu trách nhiệm khi quy tắc thay đổi?
3. **Xem lịch sử thay đổi:** hai đoạn có thường thay đổi cùng lúc vì cùng một lý do không?
4. **Kiểm tra khác biệt:** các điều kiện, dữ liệu, lỗi và lifecycle có thực sự tương đương?
5. **Ước lượng dependency cost:** shared component kéo theo framework, version, runtime hoặc release nào?
6. **Đánh giá consumer:** các bên có muốn và có thể nâng cấp cùng nhau không?
7. **Chọn phạm vi:** giữ riêng, chia sẻ primitive nhỏ, chia sẻ policy hoặc cung cấp service/API.
8. **Thiết kế test:** bảo vệ semantics riêng và điểm chung thực sự.
9. **Ghi nhận quyết định:** giải thích lý do và điều kiện xem xét lại.
10. **Đánh giá lại theo thời gian:** khi code hoặc ownership thay đổi, quyết định có thể thay đổi.

Câu hỏi quyết định không phải “có hai đoạn giống nhau không?” mà là “nếu một đoạn thay đổi, đoạn kia có cần thay đổi cùng vì cùng một quy tắc không?”

## 16. Khi nào nên xem xét lại quyết định duplication?

Duplication có thể hợp lý hôm nay nhưng không còn hợp lý sau này. Hãy xem xét trích xuất khi:

- Hai bản sao liên tục được sửa cùng lúc vì cùng một yêu cầu.
- Các bug tương tự lặp lại do một quy tắc bị sửa không đồng bộ.
- Cùng một nhóm đã trở thành owner của cả hai.
- Consumer muốn cùng một semantics và có thể nâng cấp theo chính sách chung.
- Việc dùng chung không còn kéo theo dependency nặng hoặc release coordination lớn.
- Có thể thiết kế API nhỏ, ổn định mà không cần nhiều flag.
- Có test chứng minh các implementation hiện tại tương đương ở phần cần chia sẻ.

Ngược lại, hãy giữ riêng hoặc tách sâu hơn khi:

- Hai bản sao bắt đầu có lý do thay đổi khác nhau.
- Shared component liên tục thêm option riêng cho từng consumer.
- Một consumer phải chờ release của consumer khác.
- Shared component trở thành nơi tập trung logic không cùng ngữ cảnh.
- Một module phải import framework hoặc dependency không cần thiết chỉ để dùng vài dòng.
- Việc thay đổi chung tạo regression ngoài phạm vi.

Quyết định không phải vĩnh viễn. Điều quan trọng là có tiêu chí để xem xét lại thay vì để duplication hoặc abstraction tồn tại theo quán tính.

## 17. Những sai lầm thường gặp

**Tự động trích xuất mọi code trùng lặp.** Hình thức giống nhau không chứng minh cùng semantics. Xác định lý do thay đổi và ownership trước.

**Tự động sao chép mọi code để tránh coupling.** Quy tắc nghiệp vụ quan trọng có thể lệch giữa các bản sao. Phân biệt policy chung với chi tiết riêng.

**Tạo shared library quá sớm.** API chưa ổn định sẽ liên tục đổi và kéo consumer cùng thay đổi. Chờ có bằng chứng về điểm chung ổn định.

**Tạo abstraction với nhiều flag.** Interface có thể đang gom nhiều policy khác nhau. Tách theo trách nhiệm và ngữ cảnh.

**Đánh giá chỉ bằng số dòng.** Vài dòng tiết kiệm có thể tạo chi phí version, release, testing và ownership lớn hơn. Đánh giá tổng chi phí thay đổi.

**Dùng shared component nhưng không có owner.** Không ai quyết định semantics hoặc xử lý breaking change. Chỉ chia sẻ khi quyền sở hữu rõ.

**Giữ duplication nhưng không có test.** Các bản sao có thể lệch ngoài ý muốn. Bảo vệ hành vi riêng và những điểm thực sự phải giống.

**Dùng test chung để ép hai ngữ cảnh đồng nhất.** Test có thể áp đặt semantics sai. Chỉ chia sẻ test vector cho hành vi chung đã được xác nhận.

**Không xem xét lại quyết định.** Duplication hợp lý hôm nay có thể trở thành lỗi bảo trì sau này. Theo dõi co-change và bug để quyết định lại.

## Kết luận

Một ít mã trùng lặp có thể tốt hơn một shared dependency không phù hợp khi hai phần code có lý do thay đổi, owner hoặc nhịp phát hành khác nhau. Ngược lại, nếu cùng một quy tắc nghiệp vụ phải được giữ nhất quán, duplication không kiểm soát có thể tạo lỗi do các bản sao lệch nhau. Hãy phân biệt hình thức code với kiến thức mà nó biểu diễn, đánh giá tổng chi phí version, release, testing và ownership, rồi chọn phạm vi chia sẻ nhỏ nhất có semantics ổn định. Giữ mã riêng cần có chủ đích và test; trích xuất mã chung cần có owner và contract. Cả hai lựa chọn đều có thể đúng nếu chúng làm thay đổi tương lai dễ kiểm soát hơn.
