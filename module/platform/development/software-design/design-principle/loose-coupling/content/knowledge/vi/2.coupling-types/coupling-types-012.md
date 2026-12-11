# Đánh giá từng dạng liên kết theo ngữ cảnh thay vì xếp hạng máy móc

## Mục tiêu

Các thành phần phần mềm cần cộng tác để tạo ra chức năng hoàn chỉnh. Khi một thành phần gọi thành phần khác, chia sẻ dữ liệu, tuân theo cùng giao thức hoặc phụ thuộc vào thời điểm phản hồi, giữa chúng hình thành một dạng liên kết (coupling). Liên kết có thể làm thay đổi ở một nơi lan sang nơi khác, nhưng không phải mọi liên kết đều gây ra cùng một loại rủi ro.

Trong thiết kế thành phần liên kết lỏng, mục tiêu là giảm tác động dây chuyền khi thay đổi triển khai trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Vì vậy, người thiết kế cần nhận diện **điều gì đang liên kết hai thành phần, điều gì có thể thay đổi và hậu quả của thay đổi trong bối cảnh cụ thể**. Một danh sách xếp hạng cố định có thể giúp ghi nhớ thuật ngữ, nhưng không đủ để quyết định kiến trúc.

Sau bài học này, bạn có thể mô tả các dạng liên kết phổ biến, nhận ra rủi ro của từng dạng, cân nhắc khi nào một quan hệ là chấp nhận được và chọn cách giảm liên kết dựa trên phạm vi thay đổi, quyền sở hữu, đặc tính thời gian chạy và chi phí vận hành.

## 1. Dạng liên kết cho biết điều gì đang ràng buộc các thành phần?

Liên kết không chỉ là việc module A gọi module B. Hai thành phần có thể ràng buộc với nhau qua mã nguồn, dữ liệu, giao thức, ý nghĩa nghiệp vụ, trạng thái dùng chung, thời gian phản hồi hoặc quy trình phát hành.

Ví dụ, `OrderService` gọi `PaymentService` tạo ra phụ thuộc ở mức lời gọi và hợp đồng. Nếu `OrderService` còn đọc trực tiếp bảng nội bộ của thanh toán, hai bên lại chia sẻ thêm cấu trúc dữ liệu. Nếu lời gọi phải hoàn tất trong một thời hạn ngắn, chúng còn có phụ thuộc về thời gian chạy. Chỉ nhìn vào sơ đồ gọi hàm sẽ bỏ sót hai ràng buộc sau.

Một số tài liệu về thiết kế có cấu trúc mô tả các dạng liên kết theo một trật tự từ liên kết nội dung, liên kết chung, liên kết ngoài, liên kết điều khiển, liên kết cấu trúc dữ liệu đến liên kết dữ liệu hoặc thông điệp. Trật tự này hữu ích để nhận diện những quan hệ thường có phạm vi ảnh hưởng rộng. Tuy nhiên, đó là xu hướng về mức độ ràng buộc trong những giả định nhất định, không phải thang điểm áp dụng cho mọi hệ thống.

Cùng một dạng liên kết có thể có mức rủi ro khác nhau tùy theo:

- **Phạm vi:** hai lớp trong cùng một module, hai module trong một ứng dụng hay hai dịch vụ do các nhóm khác nhau vận hành.
- **Độ biến động:** hợp đồng có ổn định không, và bên nào thường xuyên thay đổi nó.
- **Quyền kiểm soát:** một nhóm có thể thay đổi cả hai đầu hay phải phối hợp nhiều nhóm, nhà cung cấp hoặc tổ chức.
- **Thời gian chạy:** giao tiếp đồng bộ hay bất đồng bộ, có yêu cầu thứ tự, thời hạn hoặc tính sẵn sàng không.
- **Hậu quả:** thay đổi gây lỗi biên dịch, sai dữ liệu, gián đoạn dịch vụ, mất tính nhất quán hay chỉ cần cập nhật một adapter.
- **Chi phí tách biệt:** abstraction, adapter, hàng đợi hoặc cơ chế tương thích mới có làm hệ thống khó hiểu và vận hành hơn không.

Do đó, cần phân biệt hai câu hỏi: **dạng liên kết nào đang tồn tại** và **dạng liên kết đó có tạo ra rủi ro đáng kể trong bối cảnh này hay không**.

## 2. Các dạng liên kết thường gặp trong thiết kế có cấu trúc

### 2.1. Liên kết nội dung (content coupling)

Liên kết nội dung xuất hiện khi một thành phần truy cập hoặc dựa trực tiếp vào phần triển khai bên trong của thành phần khác. Ví dụ, module gọi sửa trường nội bộ, nhảy vào một nhánh xử lý riêng hoặc dựa vào thứ tự các bước không được công bố trong hợp đồng.

~~~java
// Ví dụ minh họa quan hệ phụ thuộc vào nội bộ
class OrderService {
    void complete(Order order) {
        order.paymentState = "PAID";
        order.internalAuditList.clear();
    }
}
~~~

`OrderService` đang tự thay đổi trạng thái và dữ liệu nội bộ của `Order` thay vì yêu cầu đối tượng thực hiện hành vi hợp lệ. Khi `Order` đổi cách lưu trạng thái hoặc bổ sung quy tắc chuyển trạng thái, bên gọi có thể bị ảnh hưởng mà không có thay đổi nào trong hợp đồng công khai.

Dạng liên kết này thường đáng lo vì nó phá vỡ ranh giới encapsulation và khiến bên sử dụng phải hiểu chi tiết mà bên sở hữu muốn kiểm soát. Nên thay bằng phương thức hoặc hợp đồng diễn đạt hành vi, chẳng hạn `order.markAsPaid(paymentReference)`, để đối tượng tự bảo vệ bất biến của nó.

Dù vậy, cần nhìn vào ngôn ngữ và ranh giới thực tế. Truy cập trường `public` trong một cấu trúc dữ liệu đơn giản, bất biến và được thiết kế để trao đổi có thể là một phần hợp đồng có chủ ý. Điều đó khác với việc một module can thiệp vào trạng thái nội bộ không được công bố của module khác.

### 2.2. Liên kết chung (common coupling)

Liên kết chung xảy ra khi nhiều thành phần cùng đọc hoặc ghi một vùng dữ liệu dùng chung, thường là biến toàn cục, singleton có trạng thái, bảng cơ sở dữ liệu hoặc kho cấu hình có thể thay đổi.

~~~java
final class GlobalSettings {
    static int discountPercent = 10;
}

class CheckoutService {
    Money total(Money subtotal) {
        return subtotal.minusPercent(GlobalSettings.discountPercent);
    }
}

class CampaignService {
    void changeDiscount(int percent) {
        GlobalSettings.discountPercent = percent;
    }
}
~~~

`CheckoutService` và `CampaignService` cùng phụ thuộc vào trạng thái toàn cục. Khi chiến dịch thay đổi mức giảm, kết quả tính tiền ở nơi khác cũng thay đổi. Nếu không biết ai được phép cập nhật và thời điểm cập nhật, lỗi có thể khó tái hiện.

Liên kết chung đặc biệt rủi ro khi dữ liệu có thể thay đổi, nhiều bên có quyền ghi, hoặc các thành phần giả định khác nhau về thời điểm và ý nghĩa của giá trị. Nó cũng có thể tạo ra cạnh tranh khi chạy song song và khiến kiểm thử phụ thuộc vào thứ tự thực thi.

Dữ liệu dùng chung không phải lúc nào cũng sai. Hằng số bất biến, bảng mã ổn định hoặc một kho dữ liệu được quản lý bằng hợp đồng rõ ràng có thể là lựa chọn hợp lý. Với cơ sở dữ liệu dùng chung, cần xem xét quyền sở hữu bảng, quyền ghi, quy tắc schema, giao dịch và cách phát hành thay đổi. Nếu nhiều dịch vụ cùng sửa trực tiếp các bảng của nhau, ranh giới sở hữu dữ liệu đã bị làm mờ.

Có thể giảm rủi ro bằng cách đóng gói quyền ghi sau một API, phân định chủ sở hữu dữ liệu, dùng cấu hình bất biến theo phiên bản hoặc cung cấp snapshot rõ ràng thay cho trạng thái toàn cục thay đổi tự do.

### 2.3. Liên kết ngoài (external coupling)

Liên kết ngoài hình thành khi các thành phần phải tuân theo cùng một định dạng tệp, giao thức, thiết bị, API của nhà cung cấp hoặc quy ước do hệ thống bên ngoài quy định.

Ví dụ, hệ thống xuất báo cáo và hệ thống nhập báo cáo cùng phụ thuộc vào thứ tự cột CSV, tên trường, cách mã hóa ngày và đơn vị tiền tệ. Nếu một bên đổi `amount` từ đơn vị đồng sang đơn vị xu mà không đổi hợp đồng, bên còn lại có thể xử lý dữ liệu sai dù tệp vẫn hợp lệ về cú pháp.

Dạng liên kết này thường không thể loại bỏ vì giao tiếp với bên ngoài đòi hỏi tuân thủ một chuẩn hoặc hợp đồng. Câu hỏi thực tế là chi tiết bên ngoài được phép lan đến đâu trong mã nghiệp vụ.

Một adapter hoặc lớp chuyển đổi có thể cô lập định dạng của nhà cung cấp. Ví dụ, mã nghiệp vụ dùng `Money` và `PaymentResult`, trong khi adapter chịu trách nhiệm chuyển đổi đơn vị, mã trạng thái và lỗi riêng của cổng thanh toán. Khi API bên ngoài đổi, phần cần điều chỉnh được khoanh vùng ở adapter và kiểm thử hợp đồng.

Nếu giao thức do một tiêu chuẩn công khai, ổn định quy định, việc nhiều thành phần cùng tuân theo giao thức đó có thể là một quyết định tốt. Tuy nhiên, vẫn cần quản lý phiên bản, tương thích ngược, xác thực và ý nghĩa của trường dữ liệu.

### 2.4. Liên kết điều khiển (control coupling)

Liên kết điều khiển xuất hiện khi một thành phần truyền cờ hoặc mã điều khiển để quyết định luồng xử lý nội bộ của thành phần khác.

~~~java
invoiceService.generate(order, true);  // true có nghĩa là gửi email?
invoiceService.generate(order, false);
~~~

Bên gọi phải biết ý nghĩa của giá trị boolean và cách nó làm thay đổi thuật toán bên trong. Khi thêm chế độ mới, chữ ký có thể biến thành nhiều cờ kết hợp, khiến các tổ hợp hành vi khó hiểu và khó kiểm thử.

Nếu hai hành vi có ý nghĩa nghiệp vụ riêng, có thể công bố các thao tác rõ ràng như `generateInvoice` và `generateAndSendInvoice`, hoặc truyền một chính sách có tên như `DeliveryPolicy`. Nhờ vậy, hợp đồng thể hiện ý định thay vì buộc bên gọi điều khiển chi tiết nội bộ.

Không phải mọi tham số lựa chọn đều là thiết kế xấu. Một tham số enum có miền giá trị nhỏ, ổn định và thực sự thuộc trách nhiệm của bên gọi có thể là hợp đồng hợp lý. Chẳng hạn, bên gọi có quyền chọn định dạng PDF hay CSV nếu định dạng là một phần chức năng công khai. Cần đánh giá xem bên gọi đang chọn một tùy chọn nghiệp vụ hay đang điều khiển thuật toán nội bộ.

### 2.5. Liên kết cấu trúc dữ liệu (stamp coupling)

Liên kết cấu trúc dữ liệu xảy ra khi một thành phần truyền cả một cấu trúc hoặc đối tượng lớn, trong khi bên nhận chỉ sử dụng một phần nhỏ của nó.

~~~java
ShippingQuote quote(Order order) {
    return shippingGateway.calculate(order);
}
~~~

Nếu `shippingGateway` chỉ cần địa chỉ giao hàng, khối lượng và kích thước kiện hàng, việc nhận toàn bộ `Order` khiến nó phụ thuộc vào một cấu trúc chứa nhiều thông tin không liên quan. Khi `Order` thêm trường nội bộ hoặc thay đổi cách tổ chức, thành phần vận chuyển có thể bị ảnh hưởng ngoài nhu cầu thực tế.

Một yêu cầu riêng có thể diễn đạt đúng dữ liệu cần thiết:

~~~java
record ShippingRequest(
    Address destination,
    Weight weight,
    Dimensions dimensions
) {}

ShippingQuote quote(ShippingRequest request) {
    return shippingGateway.calculate(request);
}
~~~

Cấu trúc riêng giúp hợp đồng rõ hơn, giảm việc lộ dữ liệu và làm rõ trách nhiệm của bên gửi. Nhưng cũng không nên tách mọi trường thành hàng loạt tham số rời rạc. Nếu một đối tượng là đơn vị nghiệp vụ gắn kết, có bất biến và được truyền như một hợp đồng ổn định, việc truyền cả đối tượng có thể dễ hiểu và an toàn hơn.

Điểm cần đánh giá là bên nhận có thực sự cần toàn bộ cấu trúc đó không, và cấu trúc có đại diện cho một khái niệm ổn định mà hai bên cùng hiểu không.

### 2.6. Liên kết dữ liệu (data coupling)

Liên kết dữ liệu thường được mô tả khi các thành phần trao đổi đúng những giá trị cần thiết qua tham số hoặc kết quả rõ ràng.

~~~java
TaxAmount calculateTax(
    Money taxableAmount,
    CountryCode country,
    TaxCategory category
);
~~~

Hợp đồng cho biết dữ liệu nào cần để tính thuế. Bên gọi không cần biết thuật toán, trạng thái nội bộ hoặc cấu trúc lưu trữ của bộ tính thuế.

Dạng liên kết này thường dễ kiểm thử và dễ theo dõi hơn vì các đầu vào và đầu ra được thể hiện trực tiếp. Tuy nhiên, truyền dữ liệu tường minh không tự động bảo đảm hợp đồng tốt. Hai bên vẫn có thể hiểu khác nhau về đơn vị, múi giờ, độ chính xác, giá trị null hoặc ý nghĩa nghiệp vụ. Một danh sách dài các tham số nguyên thủy cũng có thể khó sử dụng và dễ truyền nhầm thứ tự.

Nên dùng kiểu dữ liệu có ý nghĩa như `Money`, `CountryCode` hoặc `TaxCategory`, quy định rõ bất biến và đơn vị, đồng thời gom nhóm các giá trị chỉ khi chúng thực sự tạo thành một khái niệm chung.

### 2.7. Liên kết thông điệp (message coupling)

Liên kết thông điệp xảy ra khi các thành phần cộng tác qua thông điệp, lệnh, sự kiện hoặc API với hợp đồng được công bố. Bên gửi biết cấu trúc thông điệp và nơi gửi hoặc kênh giao tiếp; nó không nhất thiết phải biết lớp triển khai của bên nhận.

Ví dụ, dịch vụ đơn hàng phát sự kiện `OrderPlaced`, còn dịch vụ kho đăng ký nhận sự kiện để giữ hàng. Dịch vụ đơn hàng không cần gọi trực tiếp phương thức của dịch vụ kho.

Dạng liên kết này có thể giảm phụ thuộc trực tiếp vào lớp, địa chỉ triển khai và thời điểm phản hồi. Tuy nhiên, nó vẫn có những ràng buộc quan trọng:

- Hai bên phải thống nhất schema và ý nghĩa sự kiện.
- Bên nhận có thể nhận thông điệp lặp lại, trễ hoặc sai thứ tự.
- Hệ thống cần quy tắc retry, idempotency, dead-letter và quan sát lỗi.
- Thay đổi schema phải có chiến lược tương thích giữa bên phát và các bên nhận.
- Người vận hành cần theo dõi luồng xử lý qua nhiều thành phần.

Do đó, message coupling không phải là “không liên kết”. Nó thay đổi loại liên kết từ lời gọi trực tiếp sang hợp đồng thông điệp và các bảo đảm giao nhận. Nó phù hợp khi các bên cần phát hành độc lập, xử lý bất đồng bộ hoặc chịu tải khác nhau, với điều kiện đội ngũ có khả năng vận hành độ phức tạp đó.

## 3. Các dạng liên kết nổi bật trong hệ thống phân tán

Trong hệ thống phân tán, ngoài các dạng liên kết theo cấu trúc mã nguồn, cần đánh giá thêm ràng buộc về thời gian, ý nghĩa và phát hành.

### 3.1. Liên kết thời gian (temporal coupling)

Hai thành phần có liên kết thời gian khi một bên cần bên kia sẵn sàng hoặc phản hồi trong một khoảng thời gian nhất định để hoàn thành thao tác.

Ví dụ, luồng đặt hàng gọi đồng bộ dịch vụ kho, thanh toán và giao hàng. Nếu cả ba dịch vụ đều phải phản hồi trước khi yêu cầu kết thúc, thời gian phản hồi và tính sẵn sàng của từng dịch vụ ảnh hưởng trực tiếp đến luồng đặt hàng. Một dịch vụ chậm có thể làm tăng thời gian chờ hoặc khiến toàn bộ thao tác thất bại.

Gửi lệnh qua hàng đợi có thể giảm yêu cầu hai bên phải hoạt động cùng lúc. Đơn hàng có thể chuyển sang trạng thái `PENDING` và hoàn tất sau khi nhận kết quả. Nhưng thiết kế bất đồng bộ kéo theo độ trễ, trạng thái trung gian, xử lý trùng lặp và nhất quán cuối cùng. Nếu nghiệp vụ bắt buộc phải xác nhận thanh toán ngay trước khi giao hàng, không thể tùy tiện thay lời gọi đồng bộ bằng thông điệp bất đồng bộ mà không thay đổi quy trình.

Đánh giá liên kết thời gian cần xem xét thời hạn phản hồi, khả năng chịu lỗi, chính sách timeout, retry, circuit breaker và việc người dùng có chấp nhận trạng thái chờ hay không.

### 3.2. Liên kết ngữ nghĩa (semantic coupling)

Liên kết ngữ nghĩa tồn tại khi hai bên phải chia sẻ cùng cách hiểu về khái niệm và quy tắc nghiệp vụ. Ví dụ, dịch vụ đơn hàng hiểu `PAID` là đã nhận xác nhận từ cổng thanh toán, trong khi dịch vụ báo cáo hiểu `PAID` là đã đối soát thành công và ghi sổ.

Hai bên có thể dùng cùng tên trường, cùng schema và cùng giao thức nhưng vẫn xử lý sai vì hiểu khác nhau về ý nghĩa. Tương tự, trường `createdAt` có thể là thời điểm tạo yêu cầu, thời điểm lưu cơ sở dữ liệu hoặc thời điểm sự kiện được phát đi.

Giảm liên kết ngữ nghĩa cần thống nhất định nghĩa, trạng thái, đơn vị, thời điểm, quyền sở hữu quy tắc và ví dụ hợp lệ/không hợp lệ. Tài liệu hợp đồng, kiểu miền nghiệp vụ, schema có mô tả và kiểm thử hợp đồng giúp phát hiện khác biệt trước khi triển khai.

### 3.3. Liên kết phát hành và nền tảng (release/platform coupling)

Các thành phần có liên kết phát hành khi chúng phải được nâng cấp hoặc triển khai cùng nhau do dùng chung thư viện, runtime, schema hoặc giao diện chưa tương thích. Ví dụ, nhiều module phụ thuộc trực tiếp vào một phiên bản framework hoặc thư viện nội bộ; thay đổi API buộc tất cả module cập nhật cùng đợt.

Việc dùng chung nền tảng có thể tiết kiệm chi phí và tạo tính nhất quán. Rủi ro tăng khi các thành phần không có quy tắc tương thích phiên bản, không có thời gian chuyển tiếp hoặc thuộc các nhóm phát hành độc lập.

Có thể giảm ràng buộc bằng API có phiên bản, chính sách tương thích ngược, kiểm thử tương thích, thời gian hỗ trợ nhiều phiên bản và quản lý phụ thuộc có chủ đích. Không nên tạo nhiều lớp chuyển đổi chỉ để né một thay đổi nền tảng hiếm gặp; hãy cân nhắc chi phí duy trì lâu dài của mỗi lớp gián tiếp.

## 4. Bảng so sánh để nhận diện và đặt câu hỏi đúng

Bảng sau dùng để định hướng điều cần kiểm tra. Các rủi ro được nêu là gợi ý về vấn đề thường gặp, không phải điểm số chất lượng cố định.

| Dạng liên kết | Điều đang được chia sẻ hoặc ràng buộc | Rủi ro cần kiểm tra | Khi có thể chấp nhận |
|---|---|---|---|
| Nội dung | Chi tiết triển khai hoặc trạng thái nội bộ | Thay đổi nội bộ làm hỏng bên gọi; phá vỡ bất biến | Chỉ trong phạm vi nội bộ có chủ đích, khi quyền sở hữu và bất biến được kiểm soát |
| Chung | Trạng thái hoặc dữ liệu dùng chung | Ghi đè, cạnh tranh, giả định khác nhau, khó truy vết | Dữ liệu bất biến hoặc kho dùng chung có chủ sở hữu và quy tắc truy cập rõ |
| Ngoài | Giao thức, định dạng hoặc API bên ngoài | Nhà cung cấp đổi hợp đồng, sai đơn vị hoặc phiên bản | Chuẩn công khai ổn định, được cô lập và kiểm thử |
| Điều khiển | Cờ hoặc mã quyết định nhánh xử lý của đối tác | Bên gọi biết quá nhiều về thuật toán, tổ hợp cờ khó hiểu | Tùy chọn công khai, nhỏ và thuộc quyền quyết định của bên gọi |
| Cấu trúc dữ liệu | Đối tượng lớn hoặc cấu trúc có nhiều trường | Lộ dữ liệu, phụ thuộc vào trường không cần thiết | Đối tượng là khái niệm nghiệp vụ gắn kết và hợp đồng ổn định |
| Dữ liệu | Các giá trị đầu vào/đầu ra tường minh | Hiểu khác về đơn vị, null, độ chính xác hoặc ý nghĩa | Dữ liệu tối thiểu, có kiểu và quy tắc rõ |
| Thông điệp | Schema, sự kiện, lệnh và bảo đảm giao nhận | Tương thích schema, trùng lặp, thứ tự, độ trễ, vận hành | Cần xử lý bất đồng bộ hoặc phát hành độc lập và có năng lực vận hành phù hợp |
| Thời gian | Tính sẵn sàng, thứ tự và thời hạn phản hồi | Timeout, lỗi dây chuyền, chờ lâu | Nghiệp vụ cần kết quả tức thời và có kiểm soát thời gian/lỗi |
| Ngữ nghĩa | Định nghĩa và quy tắc nghiệp vụ | Hai bên diễn giải cùng dữ liệu theo cách khác nhau | Thuật ngữ và trạng thái có định nghĩa, ví dụ và kiểm thử chung |
| Phát hành/nền tảng | Phiên bản thư viện, runtime, schema hoặc API | Phải nâng cấp đồng loạt, khó triển khai độc lập | Nền tảng được quản trị tập trung và lịch phát hành được phối hợp |

Một dạng liên kết có thể xuất hiện cùng lúc với dạng khác. Chẳng hạn, hai dịch vụ chia sẻ một cơ sở dữ liệu vừa có liên kết chung qua trạng thái dữ liệu, vừa có liên kết ngoài qua schema và có thể có liên kết phát hành khi thay đổi schema yêu cầu triển khai đồng bộ. Khi phân tích, hãy ghi nhận từng ràng buộc thay vì cố gán toàn bộ quan hệ vào một nhãn duy nhất.

## 5. Đánh giá theo kịch bản thay đổi, không theo tên gọi

Cách hữu ích nhất để đánh giá liên kết là chọn một thay đổi có khả năng xảy ra và lần theo ảnh hưởng của nó. Hãy hỏi: nếu điều này thay đổi, thành phần nào phải biết, phải sửa, phải phát hành hoặc phải được kiểm tra lại?

Có thể thực hiện theo các bước sau:

1. **Xác định mục tiêu cộng tác.** Thành phần đang cần khả năng hoặc thông tin nào? Ai sở hữu quy tắc và dữ liệu?
2. **Gọi tên ràng buộc.** Hai bên đang chia sẻ lớp, trạng thái, cấu trúc dữ liệu, giao thức, thông điệp, ý nghĩa hay thời điểm?
3. **Chọn kịch bản thay đổi cụ thể.** Ví dụ: đổi nhà cung cấp thanh toán, thêm trường vào sự kiện, thay đơn vị tiền, thay thuật toán tính thuế hoặc làm dịch vụ kho tạm thời không sẵn sàng.
4. **Lần theo phạm vi ảnh hưởng.** Thành phần nào cần sửa mã, cập nhật schema, thay cấu hình, triển khai cùng lúc hoặc thay đổi quy trình vận hành?
5. **Đánh giá hậu quả khi lỗi.** Sai dữ liệu có gây mất tiền, giao hàng nhầm, vi phạm quyền truy cập hay chỉ làm báo cáo chậm?
6. **So sánh chi phí giảm liên kết.** Adapter, API, sự kiện, snapshot hoặc abstraction có giảm rủi ro đủ để bù chi phí phát triển, kiểm thử và vận hành không?
7. **Chọn kiểm thử phù hợp.** Kiểm thử đơn vị cho logic nội bộ, kiểm thử hợp đồng cho giao tiếp, kiểm thử tích hợp cho hạ tầng và kiểm thử đầu-cuối cho luồng nghiệp vụ quan trọng.

Một cách ghi nhận ngắn gọn cho mỗi ranh giới là:

| Câu hỏi | Ví dụ câu trả lời |
|---|---|
| Bên sử dụng cần gì? | Khả năng thu tiền cho đơn hàng |
| Hợp đồng được chia sẻ là gì? | `PaymentPort` với `Money`, `PaymentMethod`, `PaymentResult` |
| Chi tiết dễ thay đổi? | SDK, mã lỗi và API của nhà cung cấp |
| Ai sở hữu từng phần? | Nhóm đơn hàng sở hữu nghiệp vụ; adapter tích hợp quản lý SDK |
| Kịch bản thay đổi? | Nhà cung cấp đổi cấu trúc phản hồi |
| Ảnh hưởng mong muốn? | Chỉ adapter và kiểm thử tích hợp cần thay đổi |
| Bằng chứng kiểm thử? | Unit test của nghiệp vụ, contract test của adapter, integration test với sandbox |

Bảng này giúp cuộc thảo luận tập trung vào hậu quả có thể quan sát được. Nhãn “message coupling” hay “data coupling” chỉ là điểm bắt đầu của phân tích.

## 6. Ví dụ đánh giá hai phương án trong cùng một bối cảnh

Giả sử một ứng dụng bán hàng cần giữ hàng sau khi khách đặt đơn. Có hai phương án.

**Phương án A: gọi đồng bộ và chia sẻ dữ liệu trực tiếp.** `OrderService` gọi `InventoryService`, sau đó đọc bảng tồn kho để kiểm tra kết quả. Hai dịch vụ cùng phụ thuộc vào schema tồn kho. Nếu nhóm kho đổi cách lưu số lượng hoặc thêm trạng thái giữ hàng, nhóm đơn hàng có thể phải sửa theo. Luồng đặt hàng còn phụ thuộc vào việc dịch vụ kho sẵn sàng và phản hồi kịp thời.

Phương án này có thể phù hợp trong ứng dụng nhỏ, một nhóm sở hữu toàn bộ mã nguồn, một cơ sở dữ liệu và một quy trình triển khai. Nó có thể đơn giản hơn trong giai đoạn đầu. Nhưng nếu ranh giới dịch vụ và quyền sở hữu đã độc lập, truy cập trực tiếp bảng của nhau sẽ tạo ra chi phí phối hợp và rủi ro thay đổi cao.

**Phương án B: dùng hợp đồng lệnh hoặc sự kiện.** `OrderService` gửi `ReserveStock` với mã đơn hàng và các mặt hàng cần giữ. `InventoryService` sở hữu trạng thái tồn kho và trả kết quả hoặc phát `StockReserved`/`StockRejected`. Hai bên phụ thuộc vào schema và ý nghĩa thông điệp, cùng quy tắc xử lý trùng lặp và thời gian chờ.

Phương án này giảm phụ thuộc vào bảng và cách triển khai của kho, đồng thời cho phép xử lý bất đồng bộ. Đổi lại, đơn hàng có trạng thái chờ, cần theo dõi luồng sự kiện và xử lý trường hợp kết quả đến muộn. Nếu người mua phải thấy xác nhận giữ hàng tức thời, thiết kế phải quy định rõ thời hạn chờ và cách phục hồi khi kho không phản hồi.

Không thể kết luận phương án B luôn tốt hơn chỉ vì dùng thông điệp. Quyết định phụ thuộc vào quyền sở hữu, tải, thời gian phản hồi mà nghiệp vụ chấp nhận, khả năng vận hành và nhu cầu phát hành độc lập. Điều cần hướng đến là phạm vi thay đổi và lỗi có thể dự đoán, kiểm thử và xử lý được.

## 7. Chọn biện pháp giảm liên kết theo loại rủi ro

Sau khi xác định ràng buộc và kịch bản thay đổi, chọn biện pháp phù hợp:

- **Encapsulation và API công khai:** bảo vệ trạng thái, bất biến và quy tắc nội bộ; ngăn thành phần khác truy cập trực tiếp chi tiết triển khai.
- **Abstraction theo nhu cầu của bên sử dụng:** định nghĩa interface hoặc port thể hiện khả năng nghiệp vụ cần dùng. Tránh sao chép nguyên xi API của nhà cung cấp vào abstraction.
- **Dependency Inversion và dependency injection:** để chính sách nghiệp vụ phụ thuộc vào hợp đồng ổn định, sau đó cung cấp triển khai phù hợp tại điểm khởi tạo ứng dụng.
- **Adapter hoặc anti-corruption layer:** chuyển đổi giao thức, schema, đơn vị và thuật ngữ của hệ thống bên ngoài sang mô hình nội bộ.
- **DTO và kiểu miền nghiệp vụ:** truyền dữ liệu tối thiểu, có ý nghĩa; quy định rõ đơn vị, tính bắt buộc, null và bất biến.
- **Thông điệp và xử lý bất đồng bộ:** dùng khi cần tách thời gian phản hồi hoặc nhịp triển khai; đi kèm versioning, idempotency, retry và giám sát.
- **Quyền sở hữu dữ liệu:** xác định thành phần nào được ghi, thành phần nào cung cấp truy vấn hoặc sự kiện; tránh để nhiều bên tùy ý sửa cùng trạng thái.
- **Kiểm thử ranh giới:** kiểm tra hợp đồng và chuyển đổi tại nơi hai thành phần gặp nhau, bao gồm trường hợp lỗi và tương thích phiên bản.

Không nên thêm abstraction, adapter hoặc hàng đợi chỉ vì một nhãn liên kết được xem là “xấu”. Mỗi lớp gián tiếp tạo ra hợp đồng và chi phí duy trì. Hãy giảm đúng rủi ro đã xác định, rồi kiểm tra xem phạm vi thay đổi có thực sự nhỏ hơn hay không.

## 8. Những sai lầm khi đánh giá liên kết

**Xem bảng xếp hạng cổ điển là quy tắc tuyệt đối.** Các dạng liên kết mô tả cơ chế ràng buộc, không thể thay thế phân tích về quyền sở hữu, độ biến động và hậu quả. Một lời gọi đồng bộ qua hợp đồng nhỏ có thể phù hợp hơn một hệ thống sự kiện phức tạp mà nhóm chưa thể vận hành.

**Cho rằng interface đồng nghĩa với liên kết lỏng.** Nếu interface để lộ kiểu dữ liệu, mã lỗi hoặc trạng thái riêng của nhà cung cấp, phụ thuộc vẫn rò rỉ qua hợp đồng. Hãy thiết kế abstraction theo ngôn ngữ và nhu cầu của bên sử dụng.

**Cho rằng bất đồng bộ xóa bỏ mọi phụ thuộc.** Hàng đợi tách thời điểm gọi và nhận phản hồi nhưng tạo ra ràng buộc về schema, giao nhận, thứ tự, trùng lặp và trạng thái cuối cùng.

**Tách mọi cấu trúc dữ liệu thành các trường nguyên thủy.** Điều này có thể làm hợp đồng dài, khó đọc và dễ truyền nhầm. Một kiểu giá trị hoặc DTO gắn kết có thể thể hiện ý nghĩa tốt hơn.

**Đánh đồng chia sẻ dữ liệu bất biến với chia sẻ trạng thái có thể thay đổi.** Hằng số hoặc giá trị bất biến được công bố rõ ràng thường ít rủi ro hơn một singleton hoặc bảng mà nhiều thành phần cùng ghi.

**Chỉ đo số lượng phụ thuộc.** Một thành phần có nhiều phụ thuộc ổn định, tường minh và dễ thay thế có thể dễ bảo trì hơn một thành phần chỉ có một phụ thuộc nhưng phụ thuộc đó là trạng thái toàn cục, không có chủ sở hữu và thay đổi khó dự đoán.

## Kết luận

Đánh giá liên kết là đánh giá cách các thành phần bị ràng buộc và hậu quả khi một bên thay đổi hoặc gặp lỗi. Các dạng liên kết nội dung, chung, ngoài, điều khiển, cấu trúc dữ liệu, dữ liệu và thông điệp giúp gọi tên cơ chế; liên kết thời gian, ngữ nghĩa và phát hành làm rõ thêm các rủi ro trong hệ thống phân tán. Không có một thứ hạng máy móc thay thế được bối cảnh. Hãy bắt đầu từ một kịch bản thay đổi thực tế, lần theo phạm vi ảnh hưởng, cân nhắc chi phí tách biệt và kiểm chứng hợp đồng tại ranh giới. Cách làm đó giúp giảm tác động dây chuyền mà vẫn giữ sự cộng tác cần thiết giữa các thành phần.
