# Đọc mã từ luồng sử dụng và yêu cầu thay đổi thực tế

Một đoạn mã dài, một lớp có nhiều phương thức hoặc hai khối mã giống nhau **chưa đủ** để kết luận hệ thống có vấn đề thiết kế. Trong thực tế, tác hại của code smell thường lộ rõ khi người dùng thực hiện một luồng nghiệp vụ, khi hệ thống gặp ngoại lệ hoặc khi nhóm phát triển phải đáp ứng một yêu cầu thay đổi. Vì vậy, cách chẩn đoán hữu ích là **đi từ hành vi cần bảo vệ và thay đổi cần thực hiện**, lần theo mã đang tạo ra hành vi đó, rồi kiểm chứng giả thuyết bằng test, lịch sử thay đổi và dữ liệu vận hành.

Bài học thuộc chương **Tư duy chẩn đoán** của học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Trọng tâm là cách đọc mã trong ngữ cảnh để nhận diện các dấu hiệu **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, xác định rủi ro về trách nhiệm và khả năng bảo trì, sau đó chọn refactoring có chủ đích thay vì sửa mã theo hình dạng bề ngoài.

## 1. Mục tiêu và nguyên tắc xuất phát

Sau bài này, bạn có thể:

- Bắt đầu từ một thao tác người dùng hoặc một yêu cầu thay đổi để xác định những đường chạy mã thực sự liên quan.
- Phân biệt luồng thành công với các nhánh lỗi, tác động phụ và ranh giới giao tiếp giữa các thành phần.
- Ghi lại bằng chứng cho một giả thuyết code smell: vị trí mã, hành vi quan sát được, lý do gây khó sửa, mức độ chắc chắn và cách xác minh.
- Phân biệt mã trùng cú pháp với **quy tắc nghiệp vụ thực sự phải thay đổi cùng nhau**.
- Thiết kế các test bảo vệ hành vi, dùng chỉ số như dữ liệu bổ sung và lựa chọn phạm vi refactoring nhỏ nhất giải quyết được vấn đề.

Nguyên tắc xuyên suốt:

> **Không hỏi trước “đoạn nào xấu?”; hãy hỏi “người dùng đang đi qua luồng nào, thay đổi này chạm vào đâu và điều gì có thể bị ảnh hưởng?”.**

Cách tiếp cận này không phủ nhận giá trị của việc đọc mã tĩnh. Nó giúp đặt kết quả đọc mã tĩnh vào một câu chuyện nghiệp vụ có thể kiểm chứng.

## 2. Hai điểm xuất phát để đọc cùng một hệ thống

### 2.1. Đi từ luồng sử dụng

Một **luồng sử dụng** bắt đầu bằng tác nhân và mục đích cụ thể, chẳng hạn “khách hàng xem phí giao hàng trước khi đặt mua” hoặc “nhân viên hỗ trợ xem lại phí của đơn đã thanh toán”.

Với mỗi luồng, trước khi mở lớp hay phương thức, hãy xác định:

| Câu hỏi | Thông tin cần tìm | Vì sao quan trọng |
| --- | --- | --- |
| Ai kích hoạt? | Người dùng, tác vụ định kỳ, webhook, hàng đợi | Cùng nghiệp vụ có thể có nhiều điểm vào |
| Điểm vào ở đâu? | API route, command handler, consumer, UI action | Để không bỏ sót đường chạy |
| Kết quả nhìn thấy là gì? | Giá hiển thị, đơn hàng tạo thành, thông báo | Là hành vi cần bảo vệ |
| Dữ liệu nào quyết định kết quả? | Hạng khách, loại giao hàng, tổng tiền, thời điểm | Là đầu vào của nhánh nghiệp vụ |
| Có tác động phụ nào? | Ghi dữ liệu, trừ tiền, phát sự kiện, gửi email | Sai lệch có thể không xuất hiện trong giá trị trả về |
| Khi lỗi hoặc thử lại thì sao? | Timeout, thanh toán thất bại, gửi trùng sự kiện | Là đường chạy dễ bị quên |
| Dữ liệu có thuộc quá khứ không? | Đơn cũ, báo giá đã chốt, phiên bản chính sách | Quy tắc hôm nay có thể không áp dụng cho dữ liệu lịch sử |

Đừng chỉ vẽ “màn hình A gọi dịch vụ B”. Nên lần theo tới nơi quyết định nghiệp vụ và tới nơi có hậu quả với người dùng.

### 2.2. Đi từ yêu cầu thay đổi

Một **yêu cầu thay đổi thực tế** cho ta trục phân tích khác: điều kiện nào đổi, luồng nào phải đổi cùng nhau và luồng nào phải giữ nguyên. Hãy diễn đạt yêu cầu dưới dạng **điều kiện – kết quả – ngoại lệ – phạm vi áp dụng**.

Ví dụ giả định trong hệ thống bán hàng:

> Từ bản phát hành mới, khách hàng hạng Gold được miễn phí giao hàng **tiêu chuẩn** khi tổng tiền hàng sau khuyến mãi đạt từ **500.000đ**. Đơn **giao hỏa tốc** vẫn trả đủ phí. Phí ở màn hình xem trước phải khớp với phí chốt khi đặt hàng. Đơn đã thanh toán trước bản phát hành không được tính lại theo chính sách mới.

Yêu cầu này chứa nhiều thông tin hơn câu “sửa hàm tính phí”:

- Điều kiện: hạng Gold, tổng tiền sau khuyến mãi, ngưỡng từ 500.000đ.
- Kết quả: phí tiêu chuẩn bằng 0 khi đủ điều kiện.
- Ngoại lệ: giao hỏa tốc không được miễn.
- Tính nhất quán: xem trước và đặt hàng dùng cùng ý nghĩa nghiệp vụ.
- Phạm vi thời gian: đơn lịch sử giữ giá đã chốt.

Nếu chưa rõ “tổng tiền hàng” là trước hay sau khuyến mãi, hoặc đơn hỏa tốc có được giảm một phần hay không, đó là **lỗ hổng yêu cầu**, không phải lý do để phỏng đoán rồi refactor.

## 3. Lần theo đường chạy từ bên ngoài vào trong

Giả sử hệ thống có ba điểm vào:

- `POST /checkout/preview`: báo giá trước khi xác nhận.
- `POST /orders`: tạo và thanh toán đơn mới.
- `POST /support/orders/{id}/reprice`: nhân viên hỗ trợ kiểm tra hoặc tính lại giá trong một nghiệp vụ riêng.

Bản đồ luồng dưới đây chỉ là **sơ đồ giả định để luyện đọc mã**, không khẳng định cấu trúc của bất kỳ repository cụ thể nào:

~~~mermaid
flowchart TD
    A["Khách xem trước đơn"] --> B["PreviewController"]
    B --> C["QuoteService"]
    C --> D["Tính phí giao hàng của báo giá"]
    E["Khách xác nhận mua"] --> F["OrderController"]
    F --> G["CheckoutService"]
    G --> H["Tính phí giao hàng của đơn mới"]
    H --> I["PaymentGateway"]
    I --> J["Lưu đơn / phát sự kiện"]
    K["Nhân viên hỗ trợ"] --> L["SupportController"]
    L --> M["OrderAdjustmentService"]
    M --> N["Đọc chính sách và giá đã chốt"]
~~~

Khi đọc mã, làm lần lượt:

1. **Tìm entry point theo hành vi**: route, sự kiện, command hoặc thao tác UI đang thực sự gọi mã nào. Tên file chỉ là gợi ý; hãy xác nhận bằng caller và cấu hình định tuyến.
2. **Theo dấu lời gọi tới quyết định nghiệp vụ**: nơi so sánh ngưỡng tiền, đọc hạng khách, chọn mức phí và tính tổng. Ghi lại nhánh điều kiện cùng dữ liệu đầu vào.
3. **Theo dấu kết quả đi ra ngoài**: từ phí tính được tới response, giá thanh toán, bản ghi đơn và sự kiện. Kiểm tra có bước nào tính lại hoặc ghi đè kết quả.
4. **Đọc cả nhánh lỗi và retry**: khi thanh toán từ chối, khi lưu đơn thất bại, khi yêu cầu được gửi lại. Hành vi cần giữ có thể nằm ngoài đường thành công.
5. **Kiểm tra các luồng “na ná”**: báo giá, xác nhận đơn, thay đổi đơn, hoàn tiền. Không mặc định mọi nơi dùng từ “phí giao hàng” đều có chung một chính sách.
6. **Đối chiếu bằng chạy thử**: test tích hợp, log có định danh request, trace hoặc breakpoint ở môi trường phù hợp. Một sơ đồ suy từ việc đọc tĩnh vẫn chỉ là giả thuyết nếu chưa đối chiếu đường chạy.

Kết quả nên là một **bản đồ trách nhiệm và dữ liệu**: ở đâu nhận yêu cầu, ở đâu đưa ra quyết định, ở đâu tạo tác động phụ, ai sở hữu quy tắc và ai dùng kết quả.

### Bản ghi đường chạy tối thiểu

| Luồng | Đường chạy liên quan | Dữ liệu chi phối | Hành vi phải giữ |
| --- | --- | --- | --- |
| Xem trước | Controller → QuoteService → tính phí | Hạng, tổng sau giảm giá, loại giao | Số tiền hiển thị đúng |
| Đặt đơn | Controller → CheckoutService → tính phí → thanh toán/lưu đơn | Cùng các đầu vào và snapshot đơn | Phí đã xác nhận khớp phí tính tiền |
| Kiểm tra đơn cũ | SupportController → lưu trữ đơn/chính sách lịch sử | Phí đã chốt, thời điểm đặt | Không tự áp chính sách mới cho đơn cũ |

Bảng này tránh một sai lầm phổ biến: thấy ba luồng cùng xử lý “shipping fee” rồi lập tức gom hết vào một hàm mới. Luồng kiểm tra đơn cũ có **ngữ nghĩa thời gian khác** hai luồng tạo đơn mới.

## 4. Đọc một đoạn mã qua yêu cầu thay đổi

Giả sử cả hai luồng xem trước và tạo đơn mới đang có logic tương tự dưới đây. Để tập trung vào quyết định nghiệp vụ, ví dụ lược bỏ chi tiết controller, kiểu trả về và truy cập cơ sở dữ liệu.

~~~typescript
// Trong QuoteService
const previewShippingFee =
  customer.tier === "GOLD" && subtotalAfterDiscountVnd >= 500_000
    ? 0
    : deliveryType === "EXPRESS" ? 45_000 : 25_000;

// Trong CheckoutService, cùng quy tắc được viết lại
const orderShippingFee =
  customer.tier === "GOLD" && subtotalAfterDiscountVnd >= 500_000
    ? 0
    : deliveryType === "EXPRESS" ? 45_000 : 25_000;
~~~

Ở chính sách cũ của ví dụ, Gold đủ ngưỡng được miễn phí bất kể loại giao. Chính sách mới đòi **giao hỏa tốc vẫn tính phí**. Quan sát được hai vấn đề cần kiểm chứng:

- Có **Duplicate Code** về quy tắc phí giữa báo giá và đặt đơn. Hai biểu thức gần như giống nhau và phải cùng đổi khi quy tắc cho đơn mới thay đổi.
- Có nguy cơ **Shotgun Surgery**: một thay đổi nghiệp vụ nhỏ phải sửa nhiều chỗ, dễ bỏ sót một luồng và khiến khách nhìn thấy một giá nhưng bị tính một giá khác.

Đây là **giả thuyết có cơ sở** vì đã có yêu cầu thay đổi chạm cả hai luồng. Tuy nhiên, chưa đủ bằng chứng để kết luận cần tạo một kiến trúc quy tắc giá phức tạp, cũng chưa đủ để đưa luồng xử lý đơn lịch sử vào cùng phương thức.

Hãy thử diễn giải **tác động** thay vì chỉ đếm bản sao:

| Giả thuyết | Bằng chứng nhìn thấy | Cần xác minh thêm |
| --- | --- | --- |
| Quy tắc bị nhân đôi | Hai nơi cùng xét hạng Gold và ngưỡng 500.000đ | Hai nơi có thật cùng ý nghĩa “tạo đơn mới” không? |
| Thay đổi bị phân tán | Ticket mới buộc cập nhật báo giá và đặt đơn | Có entry point nào khác tạo báo giá/đơn mới? |
| Rủi ro mất nhất quán | Nếu chỉ sửa một nơi, preview và thanh toán khác nhau | Có test so sánh hai kết quả không? |
| Mã đơn lịch sử có thể khác chủ đích | Có luồng hỗ trợ dùng giá đã chốt | Có phải chính sách cũ được lưu hoặc định phiên bản? |

Một phép tìm kiếm chuỗi `GOLD`, `500_000` hay `shippingFee` giúp khoanh vùng nhanh, nhưng không thay cho việc xác nhận người gọi, nhánh điều kiện và ý nghĩa dữ liệu.

## 5. Phân biệt năm code smell bằng bằng chứng gắn với luồng

Một code smell là **dấu hiệu cần điều tra**. Không phải mọi ví dụ đều cần sửa, và một đoạn mã có thể mang nhiều dấu hiệu cùng lúc.

| Dấu hiệu | Câu hỏi khi lần theo luồng và ticket | Bằng chứng mạnh hơn hình dạng mã | Hướng xử lý đáng cân nhắc |
| --- | --- | --- | --- |
| **Long Method** | Phương thức này làm bao nhiêu quyết định độc lập trong một đường chạy? | Sửa quy tắc phí buộc đọc qua xác thực, thanh toán, gửi mail và xử lý lỗi; khó test riêng nhánh phí | `Extract Function` cho quyết định có tên rõ ràng; giữ orchestration dễ lần theo |
| **Large Class** | Lớp có nhiều **lý do độc lập** để thay đổi không? | Một lớp thay khi đổi giá, vận chuyển, quy tắc thông báo và tích hợp thanh toán; nhiều nhóm chạm cùng lớp | Tách trách nhiệm theo ranh giới nghiệp vụ đã được chứng minh |
| **Duplicate Code** | Các đoạn giống nhau có phải luôn đổi cùng nhau theo cùng quy tắc? | Cùng một ticket phải cập nhật đồng bộ hai chỗ và test cho kết quả tương đương | Gom chính sách dùng chung nếu ngữ nghĩa thực sự trùng |
| **Feature Envy** | Thành phần nào đang sở hữu quyết định trong khi phải đào sâu dữ liệu của thành phần khác? | Service thường xuyên truy vấn chi tiết của đối tượng ngoài để quyết định thay cho nơi thực sự sở hữu quy tắc | `Move Function` hoặc tạo đối tượng chính sách phù hợp với domain |
| **Shotgun Surgery** | Một thay đổi nhỏ lan ra bao nhiêu vị trí không cần thiết? | Sửa một chính sách phải cập nhật nhiều service, mapper, handler hoặc test vì quy tắc phân tán | Tập trung điểm quyết định, làm rõ hợp đồng giữa các luồng |

### Long Method: dài vì quy trình hay vì lẫn quyết định?

Một `placeOrder()` có thể dài vì điều phối các bước phải thấy theo thứ tự: xác thực giỏ hàng, chốt giá, thanh toán, lưu và phát sự kiện. Độ dài không tự chứng minh thiết kế sai. Vấn đề đáng chú ý hơn là **quy tắc phí giao hàng nằm lẫn trong một loạt thao tác** và muốn test phí phải dựng cả gateway thanh toán.

Dấu hiệu cần ưu tiên là *khó hiểu và khó kiểm chứng một quyết định khi đọc đúng luồng*. Khi tách, nên đặt tên theo nghiệp vụ như `calculateShippingFeeVnd`; không tách thành các hàm `step1`, `step2` chỉ để giảm số dòng.

### Large Class: nhiều phương thức hay nhiều lý do thay đổi?

Giả sử `CheckoutService` vừa quyết định chính sách giảm giá, tính phí vận chuyển, gọi cổng thanh toán, gửi email và xử lý hoàn tiền. Hãy gom các ticket gần đây theo **lý do thay đổi**. Nếu chính sách vận chuyển thường xuyên buộc sửa lớp đang quản lý thanh toán, đó là bằng chứng trách nhiệm có thể đang bị trộn.

Ngược lại, một lớp điều phối nhiều bước của **một** use case, dù có nhiều dòng, vẫn có thể có trách nhiệm rõ ràng. Số phương thức, số dòng và số dependency là chỉ báo để tìm hiểu thêm, không phải ngưỡng quyết định thay con người.

### Duplicate Code: giống chữ chưa chắc giống nghĩa

Hai đoạn tính phí cho **báo giá đơn mới** và **đặt đơn mới** cần thống nhất chính sách hiện hành. Đây là ứng viên tốt để hợp nhất.

Nhưng đoạn tính phí trong quy trình **đối soát đơn đã thanh toán** có thể cần tái hiện chính sách tại thời điểm đặt đơn. Nếu gom cả ba và luôn dùng chính sách mới, việc “xóa duplicate” có thể làm hỏng dữ liệu lịch sử. Trước khi gộp, phải trả lời: các đoạn này có cùng điều kiện đầu vào, quy tắc, thời điểm hiệu lực và mục tiêu nghiệp vụ hay không?

### Feature Envy: ai nên sở hữu việc ra quyết định?

Ví dụ một service phải đọc liên tục `customer.tier`, `order.deliveryType`, `order.subtotalAfterDiscountVnd` và nhiều cờ khác rồi tự diễn giải chính sách. Điều này **gợi ý** có một quyết định cần đóng gói thành khái niệm riêng như `ShippingPolicy`.

Không nhất thiết chuyển hàm sang `Customer` hay `Order`: các dữ liệu liên quan nằm ở nhiều đối tượng, và chính sách giao hàng có thể là một khái niệm độc lập. Quyết định nơi đặt logic dựa trên **quyền sở hữu quy tắc và hướng thay đổi**, không dựa vào đối tượng có nhiều thuộc tính được đọc nhất.

### Shotgun Surgery: nhìn đường lan truyền của ticket

Lập danh sách các vị trí **bắt buộc sửa** để áp dụng cùng một chính sách và các vị trí **chỉ cần kiểm thử** để bảo vệ hành vi. Hai loại này khác nhau.

Nếu một ticket chỉ đổi điều kiện miễn phí nhưng phải sửa ba biểu thức trong ba service, đó là tín hiệu phân tán. Nếu chỉ sửa một chính sách rồi cập nhật nhiều test và tài liệu mô tả, số file đổi lớn **không tự** là Shotgun Surgery. Hãy nhìn lý do thay đổi và quan hệ giữa các vị trí, không chỉ nhìn số lượng file.

## 6. Từ giả thuyết tới bằng chứng có thể kiểm tra

Trước khi chỉnh mã, ghi một phiếu chẩn đoán ngắn:

| Trường | Ví dụ điền cho yêu cầu phí giao hàng |
| --- | --- |
| Use case | Xem trước và đặt đơn mới |
| Yêu cầu thay đổi | Gold đủ ngưỡng chỉ miễn giao tiêu chuẩn |
| Hành vi hiện tại | Hai đường tính phí đang miễn cả giao hỏa tốc |
| Giả thuyết | Chính sách phí đơn mới bị sao chép giữa QuoteService và CheckoutService |
| Tác hại dự đoán | Hai luồng có thể lệch giá sau khi thay đổi |
| Bằng chứng hiện có | Hai biểu thức có cùng điều kiện, cùng hằng số và cùng nguồn dữ liệu |
| Bằng chứng cần bổ sung | Test đối chiếu preview/checkout, caller thực tế, luồng tạo đơn khác |
| Ngoại lệ cần bảo vệ | Đơn lịch sử không tính lại bằng chính sách mới |
| Độ tin cậy | Khá cao với hai luồng đơn mới, chưa đủ cho luồng hỗ trợ |
| Thay đổi nhỏ nhất | Một điểm tính chính sách dùng chung cho hai luồng mới |

Dùng ba nhóm nguồn chứng cứ, khi có sẵn:

1. **Mã và cấu trúc gọi**: call graph, dependency, branch, data flow, các vị trí chứa cùng quy tắc.
2. **Hành vi chạy được**: test, log, trace, trường hợp tái hiện, kết quả preview so với dữ liệu thanh toán.
3. **Lịch sử và mức độ thay đổi**: diff của ticket trước, những file thường đổi cùng nhau, lỗi sản xuất có liên quan, thời gian cần để sửa và review.

Số liệu có thể giúp ưu tiên điều tra, nhưng phải đọc trong ngữ cảnh:

- **Cyclomatic complexity / cognitive complexity** tăng có thể cảnh báo nhiều nhánh khó theo dõi. Không tự cho biết nhánh nào rủi ro với use case đang xét.
- **Số dòng và số dependency** giúp tìm nơi đáng đọc. Một orchestration dài hợp lý có thể ít rủi ro hơn một biểu thức ngắn nhưng nhân bản khắp nơi.
- **Change coupling** (các file thường đổi cùng nhau) gợi ý quy tắc phân tán. Cần loại trừ thay đổi hàng loạt do format, rename hoặc phát hành.
- **Test coverage** cho biết mã có được chạy qua trong test hay không; coverage cao không bảo đảm test có assert đúng ngữ nghĩa phí.
- **Số lỗi, thời gian sửa và tần suất thay đổi** cho thấy chi phí bảo trì đã phát sinh. Không so sánh số tuyệt đối giữa các module khác nhau mà bỏ qua mức sử dụng và độ phức tạp nghiệp vụ.

Không có một ngưỡng “trên N dòng là Long Method” hoặc “trên M file là Shotgun Surgery” đúng cho mọi dự án. Chỉ số nên giúp trả lời câu hỏi cụ thể, chẳng hạn: *liệu thay đổi này có buộc sửa một quy tắc giống nhau ở nhiều điểm không?*

## 7. Chọn ranh giới refactoring theo chính sách đã xác nhận

Với ví dụ này, hai luồng tạo đơn mới có cùng quy tắc. Một cách cải thiện nhỏ là gom quyết định tính phí vào **hàm chính sách thuần**. Dùng đơn vị đồng Việt Nam dạng số nguyên để tránh biến đổi không cần thiết trong ví dụ.

~~~typescript
type CustomerTier = "REGULAR" | "GOLD";
type DeliveryType = "STANDARD" | "EXPRESS";

interface ShippingContext {
  tier: CustomerTier;
  subtotalAfterDiscountVnd: number;
  deliveryType: DeliveryType;
}

function calculateShippingFeeVnd(context: ShippingContext): number {
  const baseFeeVnd =
    context.deliveryType === "EXPRESS" ? 45_000 : 25_000;

  const qualifiesForFreeStandardShipping =
    context.tier === "GOLD" &&
    context.subtotalAfterDiscountVnd >= 500_000 &&
    context.deliveryType === "STANDARD";

  return qualifiesForFreeStandardShipping ? 0 : baseFeeVnd;
}
~~~

Khi đó:

- Luồng xem trước gọi `calculateShippingFeeVnd` để trả phí dự kiến.
- Luồng xác nhận đơn gọi **cùng quyết định** để chốt phí; giá thanh toán và dữ liệu đơn lấy từ kết quả đã chốt, tránh tự tính lại bằng một biểu thức khác.
- Luồng đọc đơn lịch sử dùng **snapshot giá đã chốt** hoặc chính sách được định phiên bản, tùy hợp đồng nghiệp vụ; không tự áp chính sách hiện tại.

Ví dụ tách hàm này xử lý nguyên nhân rõ nhất: một quy tắc chung bị sao chép. Chưa cần thêm plugin, rule engine, nhiều tầng class hoặc chiến lược động nếu yêu cầu hiện tại chưa chứng minh ích lợi của chúng.

Một điều kiện kỹ thuật cần xem xét: giá ở màn hình preview có thể hết hiệu lực vì khuyến mãi, tồn kho hoặc phí nền thay đổi giữa lúc xem và lúc mua. Khi đó hệ thống phải có **hợp đồng về hiệu lực báo giá** (chốt snapshot, hạn sử dụng hoặc tính lại và yêu cầu xác nhận). Việc dùng chung hàm chính sách chỉ bảo đảm cùng cách tính trên **cùng bộ đầu vào**, chưa tự bảo đảm hai yêu cầu ở hai thời điểm có cùng giá.

## 8. Dựng lớp bảo vệ bằng test trước và sau refactoring

Trước khi sửa, kiểm tra chính sách hiện tại và **ghi rõ trường hợp thay đổi có chủ đích**. Test của quy tắc mới phải phản ánh yêu cầu mới, không cố giữ hành vi miễn phí giao hỏa tốc của chính sách cũ.

### Test quyết định chính sách

Ví dụ với Jest:

~~~typescript
describe("calculateShippingFeeVnd", () => {
  it.each([
    ["GOLD", 499_999, "STANDARD", 25_000],
    ["GOLD", 500_000, "STANDARD", 0],
    ["GOLD", 500_001, "STANDARD", 0],
    ["GOLD", 500_000, "EXPRESS", 45_000],
    ["GOLD", 800_000, "EXPRESS", 45_000],
    ["REGULAR", 800_000, "STANDARD", 25_000],
    ["REGULAR", 800_000, "EXPRESS", 45_000],
  ] as const)(
    "tier=%s, subtotal=%i, delivery=%s => fee=%i",
    (tier, subtotalAfterDiscountVnd, deliveryType, expected) => {
      expect(
        calculateShippingFeeVnd({
          tier,
          subtotalAfterDiscountVnd,
          deliveryType,
        })
      ).toBe(expected);
    }
  );
});
~~~

Ma trận này cố ý kiểm tra **cận dưới 499.999đ**, **ngưỡng đúng 500.000đ**, loại giao hàng và hạng khách. Test chỉ logic là cần thiết nhưng chưa đủ.

### Test theo hành vi toàn luồng

Các kiểm thử tích hợp nên xác nhận thêm:

| Tình huống | Kỳ vọng quan sát từ bên ngoài |
| --- | --- |
| Cùng đầu vào cho báo giá và đặt đơn mới | Phí hiển thị bằng phí được chốt khi các dữ liệu và chính sách không đổi |
| Gold đủ ngưỡng chọn hỏa tốc | Phí 45.000đ được đưa vào tổng thanh toán và bản ghi đơn |
| Thanh toán bị từ chối | Không tồn tại đơn đã xác nhận thành công và không phát sai sự kiện thành công |
| Gửi lại yêu cầu tạo đơn sau timeout | Chính sách idempotency của hệ thống ngăn tạo/thu tiền trùng nếu hợp đồng yêu cầu |
| Xem đơn đã thanh toán dưới chính sách cũ | Phí đã chốt không bị ghi đè bằng chính sách mới |
| Hai nguồn đầu vào khác nhau trước/sau khuyến mãi | Ngưỡng 500.000đ tính trên **tổng sau khuyến mãi** |

Không phải mọi test trên đều đặt trong unit test của `calculateShippingFeeVnd`. Kiểm tra side effect, giao dịch và idempotency thuộc tầng ứng dụng/tích hợp. Điều này giúp tránh biến hàm chính sách thuần thành nơi phụ thuộc database hoặc cổng thanh toán.

Trình tự an toàn cho thay đổi ví dụ:

1. Chốt acceptance criteria và liệt kê luồng liên quan.
2. Ghi lại hành vi hiện tại bằng test phù hợp; đánh dấu rõ hành vi **sẽ thay** cho giao hỏa tốc.
3. Thêm test mong muốn cho quy tắc mới và test giữ nguyên cho các trường hợp ngoài phạm vi.
4. Tách chính sách dùng chung, thay caller của báo giá và tạo đơn mới theo đúng ranh giới đã xác minh.
5. Chạy test ở tầng chính sách và tầng tích hợp; đối chiếu giá hiển thị, thanh toán và dữ liệu đơn.
6. Kiểm tra diff và đường chạy một lần nữa: còn chỗ nào tự tính quy tắc mới bằng công thức riêng không?

Nếu bước 4 làm nảy sinh nhu cầu thay đổi nhiều hợp đồng public không liên quan, cần xem lại **phạm vi** refactoring thay vì mặc định đó là chi phí phải chấp nhận.

## 9. Những bẫy thường gặp khi chẩn đoán

### Bẫy 1: Đọc từ tên lớp rồi suy ra hệ thống

Tên `ShippingManager` hoặc `PriceUtil` không bảo đảm lớp được gọi trên luồng đặt hàng hiện tại. Có thể mã đã cũ hoặc chỉ chạy trong một job. Hãy lần từ điểm vào và đối chiếu thực thi trước khi đầu tư refactoring.

### Bẫy 2: Chỉ xem happy path

Mã trên đường thanh toán thành công trông gọn, nhưng retry hoặc rollback có thể dẫn tới tính phí lại, ghi đè snapshot hay phát sự kiện hai lần. Vì vậy, hãy ghi rõ những hậu quả phải được bảo toàn, không chỉ giá trị return.

### Bẫy 3: Gộp các đoạn giống nhau trước khi hiểu ngữ nghĩa

Một phép tính trong đơn cũ và đơn mới có thể giống nhau vì tình cờ dùng cùng con số hôm nay. Nếu thời điểm áp dụng và quy định hoàn tiền khác nhau, dùng chung hàm mà không biểu diễn sự khác biệt sẽ tạo **sai lệch nghiệp vụ**.

### Bẫy 4: Refactor theo chỉ số

Giảm số dòng hoặc dependency có thể làm mất khả năng lần theo nghiệp vụ; tăng abstraction có thể làm người bảo trì phải nhảy qua nhiều file hơn. Hãy đo tác động vào việc sửa ticket: số điểm quyết định, độ rõ của ranh giới và khả năng kiểm thử.

### Bẫy 5: Dùng test xanh để kết luận mọi thứ đúng

Test cũ có thể không chứa khách Gold, cận 500.000đ, hỏa tốc hoặc tình huống đơn lịch sử. Chỉ **assert đúng yêu cầu**, bao phủ đường chạy quan trọng và kiểm tra side effect mới cho bằng chứng đáng tin.

### Bẫy 6: Tách tất cả ngay trong một ticket

Nếu yêu cầu chỉ điều chỉnh phí giao hàng mà nhóm đồng thời viết lại thanh toán, lưu đơn và thông báo, khó xác định lỗi mới đến từ đâu. Nên ưu tiên refactoring nhỏ có test đi kèm, tách các cải tiến chưa cần thiết thành quyết định riêng.

## 10. Quy trình thực hành có thể áp dụng cho ticket kế tiếp

Hãy dùng bảng công việc sau như một quy trình chẩn đoán trước khi sửa:

| Bước | Việc làm | Đầu ra có thể kiểm tra |
| --- | --- | --- |
| **1. Đóng khung hành vi** | Viết tác nhân, điểm vào, kết quả mong đợi, ngoại lệ, phạm vi thời gian | Acceptance criteria rõ điều kiện và kết quả |
| **2. Vẽ luồng đang chạy** | Lần caller, nhánh, dependency, I/O, side effect, retry | Bản đồ đường chạy và dữ liệu |
| **3. Đánh dấu nơi ra quyết định** | Khoanh vùng điều kiện, phép tính, cách chọn chính sách | Danh sách điểm quyết định có thể thay đổi |
| **4. Đặt giả thuyết smell** | Xem Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery theo tác hại | Phiếu giả thuyết với bằng chứng và câu hỏi còn mở |
| **5. Xác minh** | Dùng test, log/trace, diff thay đổi trước và chỉ số liên quan | Kết luận đủ tin cậy hoặc ghi rõ chưa đủ dữ liệu |
| **6. Sửa tối thiểu** | Chọn điểm sở hữu quy tắc, tách hàm/chuyển trách nhiệm khi cần | Một thay đổi có ranh giới rõ |
| **7. Bảo vệ hành vi** | Test cận, luồng chính, nhánh lỗi, lịch sử; review diff | Bằng chứng yêu cầu mới đúng và phần ngoài phạm vi còn ổn |

**Cách ghi kết luận nên cụ thể:** “Chính sách phí của đơn mới nằm ở hai service và đã có yêu cầu phải đổi cùng lúc; việc gom nó vào một hàm thuần giúp báo giá và chốt đơn thống nhất.” Tránh kết luận mơ hồ như “service này code smell, cần clean code”.

## 11. Bài tập tự kiểm tra

**Tình huống A.** Một phương thức `placeOrder` dài 140 dòng nhưng chỉ điều phối các bước gọi các thành phần đã có test riêng. Ticket đổi ngưỡng phí chỉ chạm `ShippingPolicy`. Có nên tách phương thức ngay vì nó vượt 100 dòng?

**Gợi ý:** Chưa đủ căn cứ. Hãy tìm các quyết định nghiệp vụ lẫn vào luồng điều phối, độ khó để hiểu nhánh lỗi và chi phí sửa thực tế. Số dòng chỉ giúp ưu tiên đọc.

**Tình huống B.** Hàm tính phí của hai endpoint có cùng biểu thức, nhưng một endpoint tạo đơn mới và endpoint kia tái dựng đơn được mua từ một năm trước. Có nên xóa đoạn mã trùng bằng cách gọi chung chính sách hiện tại?

**Gợi ý:** Không tự động. Xác minh hợp đồng thời gian. Nếu đơn cũ phải giữ chính sách cũ, cần snapshot hoặc policy version; chỉ tái sử dụng phần có cùng ngữ nghĩa.

**Tình huống C.** Thêm một loại giao hàng buộc sửa `QuoteService`, `CheckoutService`, `OrderAdjustmentService` và bốn test. Có chắc là Shotgun Surgery không?

**Gợi ý:** Phân biệt **ba service có tự ra cùng một quyết định bị sao chép** với **bốn test đang xác minh bốn hành vi**. Kiểm tra thêm liệu `OrderAdjustmentService` có quyền dùng chính sách hiện tại hay chỉ đọc giá lịch sử. Đếm file thôi là chưa đủ.

**Tình huống D.** Một `CheckoutService` gọi tới sáu thuộc tính của `Customer` để tính ưu đãi giao hàng. Có nhất thiết chuyển hàm tính phí vào `Customer`?

**Gợi ý:** Không. Đây là tín hiệu cần xem lại vị trí sở hữu quy tắc. Nếu quyết định phụ thuộc hạng khách, loại giao và tổng đơn, một `ShippingPolicy` độc lập có thể rõ hơn. Hãy dựa vào ranh giới nghiệp vụ và cách quy tắc thay đổi.

## 12. Danh sách kiểm tra trước khi kết luận

- [ ] Tôi có **một hành vi người dùng hoặc một yêu cầu thay đổi cụ thể**, không chỉ một đoạn mã trông phức tạp.
- [ ] Tôi đã lần theo **điểm vào thực tế**, các nơi ra quyết định và kết quả quan sát được.
- [ ] Tôi đã xét luồng lỗi, retry, side effect và dữ liệu lịch sử nếu chúng liên quan.
- [ ] Tôi phân biệt những vị trí **phải đổi cùng chính sách** với những vị trí chỉ có cú pháp giống nhau.
- [ ] Mỗi code smell tôi nêu đều có **bằng chứng về khó hiểu, rủi ro thay đổi hoặc chi phí bảo trì**.
- [ ] Tôi hiểu giới hạn của các chỉ số và biết dữ liệu nào còn thiếu.
- [ ] Test mô tả rõ **hành vi thay đổi có chủ đích** và **hành vi phải được giữ nguyên**.
- [ ] Refactoring đề xuất có ranh giới nhỏ, tên nghiệp vụ rõ và được xác minh trên luồng sử dụng.

Một chẩn đoán tốt không nhất thiết kết thúc bằng việc đổi cấu trúc. Nếu đường chạy rõ ràng, test đủ tin cậy và mã hiện tại đáp ứng thay đổi mà không tạo rủi ro đáng kể, **giữ nguyên thiết kế** cũng là kết luận có cơ sở. Giá trị của tư duy chẩn đoán nằm ở khả năng giải thích *tại sao sửa, sửa ở đâu và dựa trên bằng chứng nào*.
