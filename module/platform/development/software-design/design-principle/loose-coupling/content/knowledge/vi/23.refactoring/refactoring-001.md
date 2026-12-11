# Chọn điểm liên kết gây chi phí thay đổi rõ ràng

Một hệ thống có nhiều dependency không nhất thiết là hệ thống được thiết kế kém. Các thành phần cần cộng tác để hoàn thành use case; vấn đề xuất hiện khi một thay đổi cục bộ buộc nhiều thành phần không liên quan phải sửa, kiểm thử, triển khai hoặc phối hợp cùng lúc. Khi đó, coupling đang tạo ra chi phí có thể quan sát được.

Refactor để giảm coupling nên bắt đầu từ nơi chi phí thay đổi đã bộc lộ. Ví dụ: một thay đổi quy tắc giá phải sửa nhiều module; một API nội bộ khiến nhiều consumer cùng thay đổi khi đổi cấu trúc dữ liệu; một service nhỏ không thể kiểm thử nếu không khởi động cả hệ thống; hoặc một thay đổi đơn giản phải chờ nhiều team triển khai theo thứ tự. Những dấu hiệu này giúp xác định seam cần cải thiện.

Không nên chọn điểm refactor chỉ vì sơ đồ dependency trông phức tạp hoặc một class có nhiều import. Hãy kết hợp lịch sử thay đổi, phạm vi ảnh hưởng, thời gian triển khai, lỗi phát sinh và trải nghiệm kiểm thử. Điểm đáng ưu tiên là nơi liên kết đang làm tăng chi phí hoặc rủi ro của những thay đổi thực sự xảy ra.

Sau bài học này, bạn có thể:

- Nhận diện coupling gây change amplification và chi phí phối hợp.
- Dùng lịch sử thay đổi, dependency graph, incident và thời gian kiểm thử làm bằng chứng.
- Phân biệt liên kết cần thiết với liên kết khiến chi tiết thay đổi lan rộng.
- Ưu tiên seam refactor theo tần suất thay đổi, phạm vi ảnh hưởng và mức độ rủi ro.
- Đặt mục tiêu đo được trước khi refactor và xác minh kết quả sau thay đổi.
- Chọn cách tách hợp đồng, adapter, ownership hoặc module boundary phù hợp với nguyên nhân.

## 1. Bắt đầu từ chi phí thay đổi quan sát được

Coupling là mối quan hệ phụ thuộc giữa các thành phần. Một dependency có thể hợp lý nếu hai thành phần cần cộng tác ổn định qua một hợp đồng rõ. Nó trở thành vấn đề khi thay đổi một bên thường xuyên buộc bên kia biết quá nhiều chi tiết hoặc phải thay đổi theo.

Ví dụ, yêu cầu thêm một phương thức thanh toán mới có thể dẫn đến:

- Sửa `CheckoutService` vì nó tạo trực tiếp class của nhà cung cấp.
- Sửa `OrderController` vì controller biết tên implementation.
- Sửa `OrderRepository` vì nó lưu một kiểu vendor-specific.
- Sửa test ở nhiều package vì các test khởi tạo implementation cụ thể.
- Triển khai nhiều module cùng lúc vì API nội bộ thay đổi không tương thích.

Chi phí không chỉ là số dòng code. Nó còn bao gồm thời gian tìm nơi cần sửa, số thành phần phải phối hợp, độ khó kiểm thử, thời gian chờ release, rủi ro regression và công sức rollback.

Một điểm coupling đáng xem xét thường có một hoặc nhiều tín hiệu:

- Một thay đổi nghiệp vụ nhỏ làm nhiều package/module cùng thay đổi.
- Nhiều component phụ thuộc vào một class hoặc schema nội bộ dễ biến động.
- Các module thường xuyên được sửa cùng nhau dù trách nhiệm khác nhau.
- Test cần khởi động nhiều thành phần để xác minh một quy tắc cục bộ.
- Thay đổi cần triển khai đồng thời hoặc phối hợp nhiều nhóm.
- Một dependency chậm/lỗi làm ảnh hưởng các chức năng không liên quan.
- Không thể thay một implementation nếu phải sửa nhiều consumer.

## 2. Phân biệt dependency bình thường và coupling gây chi phí

Không phải cứ có nhiều dependency là phải refactor. Một use case điều phối repository, payment port và event publisher có thể có nhiều collaborator nhưng vẫn dễ thay đổi nếu các hợp đồng ổn định và độc lập.

| Quan hệ | Đặc điểm | Đánh giá |
|---|---|---|
| Cộng tác qua abstraction ổn định | Consumer phụ thuộc vào capability cần dùng, implementation thay được | Thường là liên kết có chủ đích |
| Phụ thuộc vào chi tiết nội bộ | Consumer đọc cấu trúc lưu trữ hoặc thuật toán của provider | Dễ tạo change amplification |
| Nhiều module dùng chung mutable state | Một bên thay đổi trạng thái có thể ảnh hưởng bên khác | Cần xem lại ownership và consistency |
| Phụ thuộc qua API có versioning rõ | Consumer và provider có thể tiến hóa theo hợp đồng | Có thể chấp nhận nếu migration được quản lý |
| Phụ thuộc đồng bộ xuyên nhiều service | Độ trễ/lỗi lan qua call chain | Cần đánh giá failure boundary |
| Hai module cùng thay đổi vì cùng một quy tắc nghiệp vụ | Có thể là cùng một capability bị chia sai | Cần xem lại ranh giới trách nhiệm |

Một dependency có thể cần thiết nhưng vẫn đắt. Ví dụ, checkout phải hỏi inventory trước khi xác nhận đơn là yêu cầu nghiệp vụ thật. Mục tiêu không phải xóa lời gọi đó, mà làm hợp đồng rõ, timeout có giới hạn và không để checkout phụ thuộc vào cấu trúc database của inventory.

## 3. Dùng lịch sử thay đổi để tìm change amplification

Lịch sử Git, pull request và issue cho biết thành phần nào thường thay đổi cùng nhau. Nếu một thay đổi nghiệp vụ liên tục chạm vào nhiều module, có thể có coupling giữa các boundary.

Hãy tìm:

- Các commit hoặc PR cùng sửa một nhóm file qua nhiều lần phát hành.
- Những thay đổi nhỏ thường xuyên phải cập nhật nhiều consumer.
- Các file thường xuất hiện cùng nhau trong commit dù thuộc package khác nhau.
- Những thay đổi yêu cầu sửa đồng bộ schema, DTO, mapper và test ở nhiều module.
- Các PR bị mở rộng phạm vi vì dependency ngoài dự kiến.

Ví dụ, mỗi lần thay đổi chính sách phí giao hàng, nhóm phải sửa `CheckoutService`, `OrderMapper`, `InvoiceService`, `ReportingJob` và `CustomerApi`. Nếu cả năm component cùng tự tính hoặc diễn giải phí, thay đổi chính sách bị nhân rộng. Đây là bằng chứng để điều tra nơi sở hữu quy tắc phí và hợp đồng dữ liệu.

Lịch sử co-change chỉ là tín hiệu, không phải kết luận. Hai file có thể cùng thay đổi vì một yêu cầu xuyên suốt hợp lý. Hãy đọc mục đích của thay đổi và xác định chúng có cùng một lý do thay đổi hay đang chia sẻ chi tiết không cần thiết.

## 4. Đánh giá phạm vi ảnh hưởng bằng dependency graph

Dependency graph giúp thấy một thành phần được bao nhiêu thành phần khác sử dụng và thay đổi của nó có thể lan đến đâu.

Các chỉ dấu cần xem:

- **Fan-in:** số thành phần phụ thuộc vào một component. Fan-in cao làm thay đổi component đó có khả năng ảnh hưởng nhiều consumer.
- **Fan-out:** số dependency mà một component phải biết. Fan-out cao có thể làm component khó hiểu, khó test và dễ bị tác động khi dependency đổi.
- **Transitive reach:** các thành phần bị ảnh hưởng qua nhiều tầng dependency.
- **Cycle:** các package/module phụ thuộc vòng tròn, khiến thay đổi một bên kéo theo nhiều bên.
- **Public surface:** số kiểu, field, method hoặc schema nội bộ bị lộ ra consumer.

```mermaid
flowchart TD
    Policy[Pricing Policy] --> Checkout[Checkout]
    Policy --> Invoice[Invoice]
    Policy --> Report[Reporting]
    Policy --> Mobile[Mobile API]
    Checkout --> Vendor[Vendor Pricing SDK]
    Invoice --> Vendor
    Report --> Vendor
```

Trong sơ đồ này, nhiều consumer cùng phụ thuộc vào `Vendor Pricing SDK`. Nếu SDK đổi kiểu tiền hoặc cách tính thuế, nhiều thành phần có thể phải sửa. Một abstraction do ứng dụng sở hữu như `PricingPolicy` hoặc `PriceQuote` có thể giới hạn kiểu vendor trong một adapter.

Fan-in/fan-out cao không tự động có nghĩa thiết kế sai. Một value object ổn định như `Money` có thể được nhiều module sử dụng một cách hợp lý. Cần kết hợp graph với volatility và chi phí thay đổi thực tế.

## 5. Tìm các điểm thay đổi thường xuyên (volatility hotspots)

Một điểm phụ thuộc chỉ gây chi phí lớn nếu nó thay đổi hoặc bị tác động thường xuyên. Vì vậy, cần xem volatility của dependency:

- Thư viện hoặc API có release/breaking change thường xuyên không?
- Quy tắc nghiệp vụ có thay đổi theo chính sách, thị trường hoặc quy định không?
- Cấu trúc dữ liệu có thường xuyên thêm/bớt trường không?
- Hệ thống ngoài có SLA hoặc behavior không ổn định không?
- Một module có owner khác và lịch release khác không?

Một class có nhiều consumer nhưng rất ổn định có thể ít ưu tiên hơn một API ít consumer nhưng thay đổi mỗi sprint và buộc nhiều nhóm triển khai lại. Ưu tiên refactor nên xét cả độ lan rộng lẫn khả năng thay đổi.

Hãy phân biệt volatility của implementation và volatility của contract. Implementation có thể thay thường xuyên nhưng adapter giữ contract ổn định, nhờ đó consumer không cần biết. Ngược lại, nếu consumer phụ thuộc vào class cụ thể, mỗi lần thay implementation đều tạo thay đổi lan rộng.

## 6. Đo chi phí thay đổi theo nhiều khía cạnh

Không có một chỉ số duy nhất phản ánh đầy đủ coupling. Có thể lập baseline bằng các số liệu dễ quan sát:

| Khía cạnh | Câu hỏi | Bằng chứng có thể thu thập |
|---|---|---|
| Change amplification | Một yêu cầu chạm bao nhiêu module/file? | Số package/module thay đổi trên PR đại diện |
| Coordination cost | Cần bao nhiêu team hoặc release phối hợp? | Số owner, thời gian chờ approval/deployment |
| Test friction | Kiểm thử một quy tắc cần khởi động bao nhiêu dependency? | Thời gian test, số service/container cần chạy |
| Regression risk | Thay đổi gây lỗi ở khu vực ngoài dự kiến bao nhiêu lần? | Incident, rollback và defect liên quan |
| Discovery cost | Mất bao lâu để tìm đúng nơi sở hữu quy tắc? | Thời gian điều tra, số lần chuyển ticket |
| Runtime coupling | Một dependency lỗi ảnh hưởng bao nhiêu luồng? | Trace, error propagation và blast radius |
| Release coupling | Có phải deploy nhiều thành phần cùng lúc? | Release dependency và thời gian chờ rollout |

Không cần thu thập mọi số liệu cho mọi refactor. Chọn hai hoặc ba chỉ số liên quan trực tiếp đến vấn đề đang gặp và ghi lại trước khi thay đổi.

## 7. Chọn điểm refactor theo mức độ ưu tiên

Một cách thực tế là đánh giá từng candidate theo bốn yếu tố:

1. **Tần suất thay đổi:** vấn đề xuất hiện thường xuyên đến mức nào?
2. **Phạm vi ảnh hưởng:** có bao nhiêu component, team hoặc luồng bị tác động?
3. **Chi phí/rủi ro:** mỗi lần thay đổi tốn bao nhiêu thời gian hoặc có hậu quả gì?
4. **Khả năng cải thiện:** có thể giảm coupling bằng một thay đổi vừa sức và đo được không?

Ví dụ bảng ưu tiên:

| Candidate | Tần suất | Phạm vi ảnh hưởng | Chi phí hiện tại | Ưu tiên ban đầu |
|---|---|---|---|---|
| Vendor payment SDK bị import ở nhiều module | Trung bình | Cao | Nhiều module sửa khi nâng SDK | Cao |
| Một helper thuần Java được dùng ở vài package | Thấp | Thấp | Gần như không có | Thấp |
| Chính sách phí bị sao chép ở checkout/invoice/report | Cao | Cao | Sai lệch kết quả và sửa nhiều nơi | Rất cao |
| Adapter database có nhiều method private | Thấp | Thấp | Không ảnh hưởng consumer | Thấp |
| API nội bộ buộc deploy đồng thời hai service | Trung bình | Cao | Chờ release và migration phức tạp | Cao |

Bảng chỉ hỗ trợ thảo luận. Trước khi quyết định, hãy xác nhận candidate có một nguyên nhân kiến trúc cụ thể và phương án refactor không tạo thêm abstraction không cần thiết.

## 8. Ví dụ: một chính sách bị sao chép qua nhiều module

Giả sử phí giao hàng được tính riêng trong checkout, invoice và reporting:

```java
// Checkout
Money fee = distance.multiply(rate).add(surcharge);

// Invoice
Money fee = distance.multiply(rate).add(surcharge);

// Reporting
Money fee = distance.multiply(rate).add(surcharge);
```

Khi chính sách thay đổi để có mức phí tối thiểu, cả ba module phải sửa. Nếu một module bị bỏ sót, hóa đơn và báo cáo có thể không khớp checkout.

Điểm coupling gây chi phí không chỉ là ba đoạn code trùng lặp; đó là việc nhiều module cùng sở hữu một chính sách. Có thể đưa chính sách vào một capability do module pricing sở hữu:

```java
public interface DeliveryPricing {
    DeliveryQuote quote(DeliveryRequest request);
}
```

Các consumer phụ thuộc vào hợp đồng `DeliveryPricing`. Implementation có thể thay công thức, bảng giá hoặc nhà cung cấp mà consumer không cần biết. Nếu invoice cần snapshot của phí tại thời điểm đặt đơn, hợp đồng cần thể hiện rõ thời điểm và dữ kiện được giữ lại; không nên truy vấn một chính sách hiện tại rồi diễn giải lại lịch sử.

## 9. Ví dụ: nhiều consumer phụ thuộc vào cấu trúc nội bộ

Một service trả về persistence entity trực tiếp:

```java
public JpaOrderEntity findOrder(String id) {
    return repository.findById(id).orElseThrow();
}
```

Các consumer bắt đầu đọc field ORM, quan hệ lazy và annotation. Khi thay schema hoặc ORM, consumer bị ảnh hưởng dù nghiệp vụ không đổi.

Điểm cần refactor là public boundary: trả một contract application-owned như `OrderDetails` thay vì entity nội bộ. Adapter chịu trách nhiệm ánh xạ entity sang DTO/domain type. Consumer chỉ dùng trường được công bố.

```mermaid
flowchart LR
    ConsumerA[Checkout] --> Contract[OrderDetails API]
    ConsumerB[Customer Portal] --> Contract
    Adapter[Persistence Adapter] --> Contract
    Adapter --> Entity[ORM Entity]
```

Khi schema database thay đổi, adapter có thể sửa mapping. Nếu một thay đổi thật sự ảnh hưởng semantics của `OrderDetails`, nó vẫn cần versioning hoặc migration có kiểm soát; abstraction không xóa bỏ mọi thay đổi, nó giới hạn thay đổi vào phần contract thực sự cần thiết.

## 10. Chọn seam theo quyền sở hữu thay đổi

Một seam tốt thường nằm giữa hai trách nhiệm có lý do thay đổi khác nhau. Hãy xác định:

- Ai sở hữu quy tắc nghiệp vụ?
- Ai sở hữu dữ liệu và schema?
- Ai quyết định implementation hoặc vendor?
- Consumer cần capability nào để hoàn thành nhiệm vụ?
- Consumer có cần biết chi tiết cấu trúc, thuật toán hoặc lifecycle của provider không?

Nếu consumer chỉ cần một capability, đặt port ở phía consumer hoặc module sở hữu use case có thể giúp đảo hướng compile-time dependency. Nếu nhiều consumer cần một khái niệm domain thực sự ổn định, có thể dùng shared contract nhỏ. Nếu hai thành phần luôn thay đổi cùng nhau vì cùng một quyết định nghiệp vụ, có thể chúng nên nằm trong cùng boundary thay vì tách thêm interface.

Không nên đặt abstraction chỉ dựa trên số lượng import. Một interface không có ý nghĩa nghiệp vụ, chỉ chuyển tiếp từng method của implementation, có thể tạo thêm tầng nhưng không giảm coupling.

## 11. Dùng dữ liệu co-change để tìm ranh giới sai

Co-change là hiện tượng nhiều file hoặc module thường xuyên được sửa trong cùng một thay đổi. Nó có thể phản ánh:

- Một quy tắc nghiệp vụ đang bị phân tán.
- Một schema nội bộ bị nhiều consumer dùng trực tiếp.
- Một API không có compatibility strategy.
- Một module sở hữu dữ liệu nhưng không sở hữu logic liên quan.
- Một abstraction đặt sai phía hoặc quá rộng.

Hãy xem vài nhóm thay đổi lặp lại và đặt câu hỏi: các file này có cùng một lý do thay đổi không? Nếu có, có thể boundary hiện tại đang chia nhỏ một capability. Nếu không, có thể các consumer bị kéo theo vì phụ thuộc vào chi tiết không cần thiết.

Ví dụ, `OrderStatus`, `InvoiceStatus` và `ShippingStatus` cùng đổi khi có trạng thái “AwaitingDispatch”. Điều đó không tự động có nghĩa ba status nên hợp nhất. Cần xem trạng thái mới có cùng nghĩa trong ba bounded context hay mỗi nơi có vòng đời riêng. Co-change giúp tìm nơi cần điều tra, không quyết định cấu trúc thay ta.

## 12. Kiểm tra chi phí test và khả năng thay thế

Một seam gây coupling thường làm test khó cô lập:

- Unit test phải khởi động Spring context vì service tự tra cứu bean.
- Test use case phải dùng database thật vì logic phụ thuộc trực tiếp vào entity/ORM.
- Thay một HTTP client buộc sửa test của nhiều package.
- Không thể mô phỏng timeout vì client được tạo bên trong class.
- Một test thay đổi global state và làm test khác thất bại.

Đây là bằng chứng rằng dependency không được biểu diễn qua hợp đồng có thể thay thế. Refactor có thể đưa dependency qua constructor, port hoặc factory; sau đó dùng fake/stub có ngữ nghĩa đại diện để kiểm thử.

Đo trước/sau:

- Thời gian chạy unit test liên quan.
- Số dependency phải khởi động.
- Số test cần sửa khi implementation đổi.
- Khả năng kiểm tra lỗi và edge case mà không gọi hệ thống thật.

Không lấy số lượng mock giảm làm mục tiêu duy nhất. Test phải tiếp tục xác minh hành vi quan trọng và fake cần được kiểm tra với contract của implementation thật.

## 13. Đánh giá coupling runtime và failure blast radius

Chi phí thay đổi còn xuất hiện khi dependency lỗi hoặc chậm. Nếu một service gọi đồng bộ qua nhiều service khác, một dependency có thể làm caller giữ thread và làm cạn pool.

Hãy xem xét:

- Một request gọi bao nhiêu dependency đồng bộ?
- Dependency nào là bắt buộc, dependency nào chỉ bổ trợ?
- Timeout/deadline có được truyền qua các tầng không?
- Retry ở nhiều tầng có khuếch đại tải không?
- Có bulkhead, circuit breaker hoặc queue giới hạn không?
- Một tenant hoặc workload có thể chiếm tài nguyên của workload khác không?

Nếu vấn đề chính là failure propagation, refactor seam có thể là tách pool, giới hạn concurrency, thêm port cho adapter hoặc chuyển công việc sang event. Không phải mọi vấn đề runtime đều cần tách package; hãy sửa đúng loại coupling đang tạo chi phí.

## 14. Phân biệt triệu chứng với nguyên nhân gốc

Một class lớn hoặc nhiều import có thể là triệu chứng, nhưng không cho biết điểm refactor tốt nhất. Nguyên nhân có thể là:

- Một class làm nhiều việc có lý do thay đổi khác nhau.
- Một module công bố quá nhiều chi tiết nội bộ.
- Một abstraction đặt ở module provider khiến consumer phụ thuộc ngược.
- Một kiểu dữ liệu chia sẻ chứa nhiều trách nhiệm.
- Một quy trình cần điều phối nhưng bị phân tán giữa nhiều service.
- Một dependency được tạo trực tiếp, khiến không thể thay implementation.

Trước khi refactor, hãy mô tả vấn đề bằng một ví dụ thay đổi thật: “Khi đổi chính sách X, các module A, B và C phải sửa vì cùng đọc cấu trúc Y.” Câu mô tả này cụ thể hơn “class A có quá nhiều dependency” và giúp kiểm tra xem giải pháp có xử lý đúng nguyên nhân hay không.

## 15. Ước lượng lợi ích và chi phí refactor

Refactor có chi phí: thiết kế abstraction, mapping, migration, test, rollout và hỗ trợ các consumer cũ. Lợi ích dự kiến cần lớn hơn chi phí và rủi ro.

Có thể ước lượng bằng câu hỏi:

- Vấn đề hiện tại xảy ra bao nhiêu lần trong một quý hoặc một release?
- Mỗi lần gây thêm bao nhiêu module/team phải tham gia?
- Thời gian từ thay đổi tới triển khai hoàn tất là bao lâu?
- Có defect hoặc rollback nào liên quan tới coupling này không?
- Refactor sẽ giảm những bước nào và tạo chi phí mới nào?
- Có thể thực hiện từng bước và rollback an toàn không?

Ví dụ, nếu mỗi lần nâng SDK thanh toán mất hai ngày vì bảy module cùng sửa, một adapter tập trung có thể giảm phạm vi sửa còn một module và một bộ contract test. Nếu SDK rất hiếm khi đổi và adapter mới làm tăng nhiều lớp không cần thiết, lợi ích có thể chưa đủ lớn.

Không cần dự báo chính xác tuyệt đối. Hãy ghi baseline và giả thuyết để sau refactor có thể so sánh.

## 16. Đặt tiêu chí thành công trước khi sửa

Một refactor nên có tiêu chí quan sát được. Ví dụ:

| Vấn đề hiện tại | Mục tiêu sau refactor |
|---|---|
| Nhiều module import vendor SDK | Chỉ adapter tích hợp phụ thuộc SDK |
| Một chính sách được sao chép ở nhiều nơi | Một module sở hữu chính sách; consumer gọi contract |
| Test use case cần database và Spring context | Unit test chạy với fake/stub qua constructor |
| Thay schema nội bộ buộc sửa nhiều consumer | Consumer chỉ dùng DTO/port công bố |
| Một dependency chậm làm cạn thread pool chung | Workload có giới hạn concurrency/bulkhead riêng |
| Mỗi thay đổi cần deploy đồng thời nhiều service | Hợp đồng có versioning và rollout tương thích |

Chọn tiêu chí phù hợp với candidate. Không đặt mục tiêu “giảm số interface” hoặc “giảm số dòng code” nếu vấn đề là chi phí phối hợp hoặc failure blast radius.

## 17. Refactor từng seam, giữ hành vi có thể kiểm chứng

Khi đã chọn được điểm coupling, thay đổi nên diễn ra theo bước nhỏ:

1. Ghi lại hành vi hiện tại bằng characterization test hoặc contract test.
2. Xác định consumer và capability mà chúng thực sự cần.
3. Tạo abstraction hẹp do bên sở hữu nhu cầu hoặc domain phù hợp quản lý.
4. Viết adapter chuyển từ abstraction sang implementation hiện tại.
5. Chuyển từng consumer sang contract mới.
6. Kiểm tra các consumer cũ và mới có thể cùng hoạt động nếu cần rollout nhiều giai đoạn.
7. Loại bỏ đường truy cập trực tiếp cũ sau khi không còn caller.
8. Chạy architecture test để ngăn dependency quay lại.
9. Đo lại tiêu chí thành công và ghi nhận trade-off.

Không cần thay toàn bộ hệ thống cùng lúc. Một seam được cải thiện và đo được thường hữu ích hơn một cuộc tái cấu trúc lớn chưa chứng minh được lợi ích.

## 18. Khi nào nên gộp thay vì tách?

Không phải mọi coupling đều nên được loại bỏ bằng interface hoặc service mới. Nếu hai package luôn thay đổi cùng nhau vì cùng một quy tắc, việc tách chúng có thể làm tăng số bước điều phối.

Hãy cân nhắc gộp khi:

- Hai phần có cùng owner và cùng lý do thay đổi.
- Chúng cần transaction hoặc invariant chung khó duy trì qua boundary.
- Hợp đồng giữa chúng không có ý nghĩa độc lập với consumer khác.
- Việc gọi qua interface chỉ chuyển tiếp method mà không che giấu volatility.
- Chi phí phối hợp do tách module lớn hơn lợi ích độc lập.

Gộp có chủ đích không phải là quay lại một khối lớn. Cần giữ encapsulation bên trong module và chỉ công bố API cần thiết. Mục tiêu là đặt boundary theo trách nhiệm và lý do thay đổi, không tối đa hóa số lượng module.

## 19. Case study: chọn seam cho tích hợp vận chuyển

Một ứng dụng đặt hàng tích hợp hai nhà vận chuyển. Mỗi lần thêm nhà vận chuyển mới, nhóm phải sửa `CheckoutService`, `ShippingController`, `OrderMapper`, `InvoiceService` và nhiều test. Các module đang dùng trực tiếp kiểu request/response của SDK nhà vận chuyển.

### Bằng chứng

- Ba lần thêm hoặc nâng cấp provider gần nhất đều sửa cùng năm package.
- Test checkout phải tạo SDK client và cấu hình credential giả.
- Một provider đổi tên field địa chỉ khiến invoice và reporting cùng phải sửa.
- Provider có lỗi timeout nhưng caller không phân biệt được timeout với từ chối nghiệp vụ.

### Chọn điểm liên kết

Vấn đề nằm ở ranh giới tích hợp: kiểu vendor và semantics lỗi đã lan vào các consumer. Không cần bắt đầu bằng việc tách mọi package. Có thể định nghĩa `ShippingGateway` và các kiểu ứng dụng sở hữu như `ShipmentRequest`, `ShipmentQuote` và `ShippingFailure`.

```mermaid
flowchart TD
    Checkout[Checkout] --> Port[ShippingGateway]
    Invoice[Invoice] --> Port
    AdapterA[Carrier A adapter] --> Port
    AdapterB[Carrier B adapter] --> Port
    AdapterA --> SDK_A[Carrier A SDK]
    AdapterB --> SDK_B[Carrier B SDK]
```

### Kết quả cần đo

- Chỉ adapter thay đổi khi nâng SDK hoặc thêm provider.
- Consumer test dùng fake `ShippingGateway` thay vì SDK client.
- Lỗi timeout và lỗi nghiệp vụ được ánh xạ rõ.
- Số package phải sửa trong thay đổi provider giảm.
- Không còn class vendor xuất hiện trong public API của application.

Nếu invoice cần giữ báo giá vận chuyển tại thời điểm xác nhận, contract cần mang snapshot/quote reference phù hợp. Không nên để invoice truy vấn lại giá hiện tại rồi làm thay đổi dữ liệu lịch sử.

## 20. Anti-pattern khi chọn điểm refactor

| Cách chọn sai | Vì sao không hiệu quả | Cách tiếp cận tốt hơn |
|---|---|---|
| Refactor class có nhiều import nhất | Import count không thể hiện chi phí thay đổi | Xem lịch sử thay đổi và consumer bị ảnh hưởng |
| Tách mọi package lớn thành module nhỏ | Tăng giao tiếp và coordination cost | Chia theo ownership và lý do thay đổi |
| Tạo interface cho từng class | Có thể chỉ thêm indirection | Tạo port khi có boundary/capability cần bảo vệ |
| Chọn refactor vì sơ đồ trông rối | Không chứng minh được vấn đề thực tế | Dùng ví dụ PR, incident hoặc release friction |
| Gộp mọi code dùng chung vào common | Tạo dependency trung tâm và public surface rộng | Đặt shared contract nhỏ với owner rõ |
| Thay một lúc nhiều seam | Khó quy nguyên nhân và rollback | Chia thay đổi thành bước nhỏ, đo từng bước |
| Chỉ đo số file sau refactor | Không phản ánh coordination, runtime hoặc test cost | So sánh chỉ số gắn với vấn đề ban đầu |

## 21. Quy trình chọn một điểm coupling để refactor

Khi có nhiều candidate, hãy làm theo quy trình:

1. **Thu thập ví dụ thay đổi thật.** Chọn một vài PR, incident hoặc release có chi phí bất thường.
2. **Vẽ dependency path.** Xác định source, target, consumer và đường lan truyền trực tiếp/bắc cầu.
3. **Xác định lý do thay đổi.** Thành phần nào đang cùng thay đổi vì một quy tắc hoặc chi tiết chung?
4. **Tìm volatility.** Dependency nào thường xuyên đổi hoặc có hành vi không ổn định?
5. **Đo chi phí hiện tại.** Ghi số module/team, thời gian test/deploy và regression liên quan.
6. **Xác định owner và boundary.** Ai sở hữu capability, dữ liệu và hợp đồng?
7. **Đề xuất seam nhỏ nhất.** Port, adapter, DTO, event, registry hoặc module boundary nào xử lý đúng nguyên nhân?
8. **Đánh giá trade-off.** Xem chi phí mapping, latency, consistency, versioning và vận hành mới.
9. **Đặt tiêu chí thành công.** Chọn chỉ số trước/sau có thể quan sát.
10. **Refactor từng bước.** Giữ test, chuyển consumer, xóa đường cũ và bảo vệ boundary bằng architecture test.

## 22. Theo dõi sau refactor

Sau khi thay đổi, kiểm tra xem chi phí gây ra quyết định refactor có thực sự giảm:

- Một thay đổi tương tự còn phải chạm bao nhiêu module?
- Có cần nhiều team hoặc nhiều lần release đồng bộ không?
- Test có thể chạy độc lập với dependency thật không?
- Thay implementation có còn yêu cầu sửa consumer không?
- Public API có ít lộ chi tiết nội bộ hơn không?
- Runtime failure có được giới hạn tốt hơn không?
- Mapping hoặc abstraction mới có tạo chi phí đáng kể không?

Nếu một chỉ số không cải thiện, hãy xem lại giả thuyết. Có thể seam đã đặt sai chỗ, abstraction chưa đủ hẹp hoặc nguyên nhân thật nằm ở ownership/coordination thay vì code dependency.

Đừng chỉ giữ một metric sau refactor. Một adapter có thể giảm số module phải sửa nhưng tăng latency hoặc làm khó xử lý transaction. Đánh giá cả lợi ích và trade-off đã dự kiến.

## Ghi nhớ

Chọn điểm refactor từ chi phí thay đổi quan sát được: nhiều module cùng sửa, consumer phụ thuộc vào chi tiết dễ biến động, test khó cô lập, phải deploy đồng thời hoặc lỗi lan qua dependency. Kết hợp lịch sử co-change, fan-in/fan-out, volatility, ownership, incident và release friction để tìm nguyên nhân; không quyết định chỉ dựa vào số import hoặc độ lớn của class. Ưu tiên seam có tần suất và phạm vi ảnh hưởng đáng kể, đồng thời có cách cải thiện vừa sức. Đặt baseline và tiêu chí thành công trước khi sửa; sau đó refactor từng bước bằng port, adapter, contract hoặc boundary phù hợp. Đo lại số module phải thay đổi, thời gian kiểm thử/triển khai và rủi ro runtime. Một refactor có giá trị khi nó giảm chi phí của những thay đổi thực tế mà vẫn giữ hợp đồng cộng tác rõ ràng.
