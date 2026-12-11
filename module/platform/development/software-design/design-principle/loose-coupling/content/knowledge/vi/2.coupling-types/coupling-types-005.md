# Liên kết qua cấu trúc dữ liệu lớn hơn nhu cầu sử dụng

Một thành phần đôi khi chỉ cần vài thông tin để hoàn thành công việc, nhưng lại nhận cả một đối tượng hoặc cấu trúc dữ liệu rất lớn. Ví dụ, dịch vụ gửi thông báo chỉ cần tên và địa chỉ email của người nhận, nhưng được truyền toàn bộ `Customer` với thông tin đăng nhập, địa chỉ thanh toán, lịch sử mua hàng, vai trò và tùy chọn riêng tư. Dịch vụ gửi thông báo vì thế bị gắn với một mô hình dữ liệu rộng hơn trách nhiệm của nó.

Kiểu phụ thuộc này thường được gọi là **stamp coupling** (liên kết qua cấu trúc dữ liệu): một thành phần truyền một bản ghi, đối tượng hoặc cấu trúc tổng hợp cho thành phần khác, trong khi bên nhận chỉ sử dụng một phần của cấu trúc đó. Bên nhận phải biết hình dạng của cả cấu trúc, dù chỉ cần một số trường. Khi cấu trúc thay đổi vì nhu cầu của phần khác trong hệ thống, những nơi sử dụng một phần nhỏ của nó cũng có thể bị ảnh hưởng.

Trong thiết kế thành phần liên kết lỏng, mục tiêu là để mỗi thành phần nhận đúng dữ liệu cần cho nhiệm vụ của nó qua một hợp đồng rõ ràng. Hợp đồng có thể là một vài giá trị riêng lẻ hoặc một kiểu dữ liệu nhỏ, có ý nghĩa. Điều quan trọng là phạm vi dữ liệu phản ánh đúng nhu cầu cộng tác.

Sau bài học này, bạn có thể:

- Nhận diện trường hợp một thành phần nhận cấu trúc dữ liệu lớn hơn nhu cầu thực tế.
- Giải thích vì sao phụ thuộc vào nhiều trường không cần thiết làm tăng tác động dây chuyền khi thay đổi.
- Phân biệt stamp coupling với data coupling và một số dạng phụ thuộc dữ liệu khác.
- Thiết kế lại tham số hoặc DTO theo hợp đồng tối thiểu, đồng thời giữ được tính nhất quán của dữ liệu.
- Chọn kiểm thử phù hợp để bảo vệ ranh giới dữ liệu giữa các thành phần.

## 1. Khi thành phần nhận nhiều dữ liệu hơn mức cần thiết

Hãy xem một ứng dụng thương mại điện tử có dịch vụ tạo nhãn vận chuyển. Dịch vụ này chỉ cần mã đơn hàng, tên người nhận, địa chỉ giao hàng và thông tin kiện hàng. Tuy nhiên, API hiện tại nhận cả đối tượng `Order`:

```java
class ShippingLabelService {
    Label createLabel(Order order) {
        String recipient = order.getCustomer().getFullName();
        Address address = order.getShippingAddress();
        return carrier.createLabel(
            order.getId(),
            recipient,
            address.getStreet(),
            address.getCity(),
            address.getPostalCode()
        );
    }
}
```

`Order` có thể chứa hàng chục thông tin khác: dòng sản phẩm, giá, chiết khấu, phương thức thanh toán, lịch sử trạng thái, ghi chú nội bộ và dữ liệu khách hàng. `ShippingLabelService` chỉ đọc một số trường, nhưng chữ ký phương thức khiến nó phụ thuộc vào toàn bộ kiểu `Order` và cách truy cập các trường liên quan.

Điều này tạo ra một ranh giới rộng. Một thay đổi trong mô hình đơn hàng có thể khiến dịch vụ vận chuyển phải biên dịch lại, cập nhật import, điều chỉnh mock hoặc sửa dữ liệu kiểm thử, dù chức năng tạo nhãn không cần thông tin mới đó.

```mermaid
flowchart TD
    Order[Order lớn<br/>mã đơn, khách hàng, thanh toán,<br/>dòng hàng, giảm giá, địa chỉ...] 
    Shipping[ShippingLabelService]
    Billing[BillingService]
    Report[ReportingService]
    Order -->|toàn bộ Order| Shipping
    Order -->|toàn bộ Order| Billing
    Order -->|toàn bộ Order| Report
```

Mỗi thành phần nhận cấu trúc lớn có thể bị ràng buộc với những phần của mô hình mà nó không thực sự sở hữu hoặc cần dùng. Khi `Order` phát triển theo nhu cầu của thanh toán hoặc báo cáo, các bên nhận khác cũng phải đối mặt với thay đổi ở cùng một kiểu dữ liệu.

## 2. Stamp coupling là gì?

Stamp coupling xuất hiện khi một thành phần truyền một cấu trúc tổng hợp như object, record, struct, DTO hoặc hàng dữ liệu cho thành phần khác, nhưng thành phần nhận chỉ sử dụng một phần cấu trúc. Tên gọi “stamp” gợi đến việc cả một gói dữ liệu được chuyển qua ranh giới, dù người nhận chỉ cần một phần của gói đó.

Ví dụ:

```java
void sendWelcomeEmail(Customer customer) {
    emailClient.send(
        customer.getEmail(),
        "Chào mừng " + customer.getName()
    );
}
```

Phương thức chỉ cần email và tên. Nhưng nó nhận `Customer`, kiểu dữ liệu có thể còn chứa mật khẩu đã băm, trạng thái tài khoản, thông tin thanh toán, địa chỉ và dữ liệu cá nhân khác. Chữ ký này gắn dịch vụ email với mô hình khách hàng rộng của ứng dụng.

Stamp coupling không đồng nghĩa với việc mọi object parameter đều xấu. Truyền một đối tượng là hợp lý khi bên nhận cần phần lớn hoặc toàn bộ dữ liệu theo một khái niệm nghiệp vụ thống nhất, và cấu trúc đó là hợp đồng ổn định phù hợp với trách nhiệm của bên nhận. Vấn đề xuất hiện khi cấu trúc được truyền rộng hơn đáng kể so với nhu cầu, hoặc khi nó thuộc về một module khác và thay đổi vì những lý do bên nhận không kiểm soát.

## 3. Phân biệt stamp coupling và data coupling

Hai dạng liên kết thường được so sánh là stamp coupling và data coupling:

| Dạng liên kết | Dữ liệu đi qua ranh giới | Ví dụ | Đặc điểm |
|---|---|---|---|
| Stamp coupling | Một cấu trúc tổng hợp, trong đó bên nhận chỉ dùng một phần | Truyền cả `Customer` trong khi chỉ dùng `email` | Bên nhận phụ thuộc vào hình dạng của cấu trúc lớn |
| Data coupling | Chỉ các giá trị cần thiết được truyền cho thao tác | Truyền `email` và `name` cho hàm gửi thư | Phạm vi dữ liệu thể hiện trực tiếp nhu cầu của bên nhận |

Ví dụ dùng data coupling:

```java
void sendWelcomeEmail(String email, String name) {
    emailClient.send(email, "Chào mừng " + name);
}
```

Hàm này chỉ nhận hai giá trị nó cần. Việc thêm trường `loyaltyTier` vào `Customer` không làm thay đổi chữ ký của `sendWelcomeEmail`.

Tuy nhiên, không nên hiểu rằng cứ tách mọi trường thành tham số riêng là thiết kế tốt hơn. Nếu một nhóm giá trị luôn đi cùng nhau và có ý nghĩa riêng, có thể tạo một kiểu nhỏ như `EmailRecipient`. Kiểu đó vẫn là cấu trúc tổng hợp, nhưng nó biểu diễn đúng hợp đồng của dịch vụ email và không mang theo toàn bộ mô hình khách hàng.

```java
record EmailRecipient(String email, String displayName) {}

void sendWelcomeEmail(EmailRecipient recipient) {
    emailClient.send(
        recipient.email(),
        "Chào mừng " + recipient.displayName()
    );
}
```

Điểm khác biệt nằm ở phạm vi và ý nghĩa của cấu trúc. `EmailRecipient` có đúng những dữ liệu mà thao tác gửi thư cần; `Customer` mô tả một khái niệm rộng hơn nhiều.

## 4. Vì sao cấu trúc quá lớn làm tăng coupling?

### 4.1. Phạm vi thay đổi bị mở rộng

Khi nhiều thành phần cùng nhận một cấu trúc dữ liệu lớn, thay đổi ở một trường có thể ảnh hưởng đến các chữ ký phương thức, bộ chuyển đổi dữ liệu, mock, fixture và mã truy cập trường. Một trường được thêm vào vì nhu cầu của báo cáo có thể làm thay đổi kiểu `Customer` mà dịch vụ email đang nhận, dù dịch vụ email không dùng trường đó.

Nếu mô hình được chia sẻ qua nhiều module hoặc nhiều dịch vụ, tác động còn có thể lan đến hợp đồng API, schema sự kiện, client được sinh tự động và quy trình triển khai.

### 4.2. Bên nhận biết quá nhiều về mô hình của bên khác

Khi nhận `Order`, `Customer` hoặc một entity lưu trữ, thành phần sử dụng thường phải biết tên trường, quan hệ lồng nhau và quy ước của mô hình đó. Nó có thể bắt đầu truy cập sâu như `order.getCustomer().getProfile().getEmail()`. Cấu trúc nội bộ dần trở thành giao diện công khai ngoài dự định.

Nếu mô hình thay đổi cách biểu diễn hoặc tách một đối tượng thành nhiều đối tượng nhỏ hơn, mọi bên truy cập sâu đều có thể phải sửa.

### 4.3. Ranh giới trách nhiệm trở nên mờ

Một thành phần nhận toàn bộ dữ liệu có thể bị cám dỗ thực hiện thêm các thao tác nằm ngoài trách nhiệm ban đầu. Dịch vụ gửi thông báo có thể bắt đầu đọc tùy chọn tiếp thị, trạng thái thanh toán hoặc thông tin phân quyền vì các trường đó đã có sẵn. Điều này làm tăng số lý do khiến thành phần phải thay đổi.

### 4.4. Tăng nguy cơ lộ dữ liệu và sửa trạng thái ngoài ý muốn

Một đối tượng lớn có thể chứa dữ liệu nhạy cảm hoặc trường không liên quan đến nhiệm vụ. Việc truyền cả object làm tăng số nơi có thể quan sát dữ liệu đó, ghi log nhầm hoặc vô tình sửa trạng thái. Nếu object mutable, bên nhận có thể thay đổi một trường mà bên gửi không dự kiến.

Thu hẹp dữ liệu đi qua ranh giới giúp thực thi nguyên tắc chỉ cung cấp thông tin cần thiết. Tuy vậy, kiểu dữ liệu nhỏ không thay thế các biện pháp phân quyền, bảo vệ dữ liệu hoặc kiểm soát log cần có.

### 4.5. Kiểm thử trở nên mong manh

Để tạo một `Customer` hợp lệ trong kiểm thử gửi email, người viết có thể phải điền nhiều trường bắt buộc không liên quan đến email. Khi mô hình thêm trường mới hoặc thay đổi quy tắc xác thực, kiểm thử của dịch vụ email cũng phải cập nhật. Điều này khiến kiểm thử phản ánh cấu trúc lưu trữ nhiều hơn là hành vi mà dịch vụ cần bảo đảm.

## 5. Thu hẹp hợp đồng dữ liệu đúng cách

Hãy bắt đầu bằng cách xác định chính xác thao tác của thành phần và những thông tin nó thực sự cần. Sau đó thiết kế tham số hoặc kiểu dữ liệu ở ranh giới theo nhu cầu ấy.

### 5.1. Truyền các giá trị cần thiết

Nếu thao tác chỉ cần một hoặc hai giá trị độc lập, truyền trực tiếp các giá trị đó thường làm hợp đồng dễ đọc.

```java
// Trước: phụ thuộc vào mô hình khách hàng rộng.
void sendPasswordReset(Customer customer) { ... }

// Sau: thể hiện chính xác thông tin cần cho việc gửi.
void sendPasswordReset(EmailAddress destination, ResetLink link) { ... }
```

Ví dụ trên dùng kiểu `EmailAddress` và `ResetLink` để giữ ý nghĩa của dữ liệu. Nếu hệ thống đơn giản, các kiểu chuỗi có thể đủ; nếu dữ liệu có quy tắc định dạng hoặc xác thực riêng, value object giúp gom quy tắc vào đúng nơi.

### 5.2. Tạo DTO hoặc value object chuyên biệt cho ranh giới

Nếu thao tác cần một nhóm dữ liệu có liên quan, hãy định nghĩa một cấu trúc nhỏ, ổn định và đặt tên theo mục đích sử dụng.

```java
record ShippingRequest(
    String orderReference,
    String recipientName,
    String street,
    String city,
    String postalCode
) {}

class ShippingLabelService {
    Label createLabel(ShippingRequest request) {
        return carrier.createLabel(
            request.orderReference(),
            request.recipientName(),
            request.street(),
            request.city(),
            request.postalCode()
        );
    }
}
```

Ở phía gọi, ứng dụng ánh xạ mô hình nội bộ sang hợp đồng của dịch vụ:

```java
ShippingRequest request = new ShippingRequest(
    order.getNumber(),
    order.getShippingAddress().getRecipientName(),
    order.getShippingAddress().getStreet(),
    order.getShippingAddress().getCity(),
    order.getShippingAddress().getPostalCode()
);

shippingLabelService.createLabel(request);
```

`ShippingLabelService` không cần import hoặc hiểu entity `Order`. Những thay đổi trong giá, chiết khấu, phương thức thanh toán hoặc lịch sử đơn hàng không tác động đến hợp đồng tạo nhãn. Nếu yêu cầu vận chuyển thực sự cần thêm thông tin, hợp đồng `ShippingRequest` sẽ được cập nhật một cách có chủ đích.

```mermaid
flowchart LR
    Order[Order nội bộ] --> Mapper[Ánh xạ tại ranh giới]
    Mapper --> Request[ShippingRequest<br/>chỉ dữ liệu cần thiết]
    Request --> Service[ShippingLabelService]
    Service --> Carrier[Nhà cung cấp vận chuyển]
```

### 5.3. Tránh dùng entity lưu trữ làm hợp đồng liên module

Entity ORM hoặc đối tượng miền thường có quan hệ, trạng thái và hành vi phục vụ việc lưu trữ hay nghiệp vụ nội bộ. Dùng trực tiếp entity làm request hoặc response cho module khác có thể làm lộ cấu trúc persistence, lazy-loading, quan hệ hai chiều hoặc trường không dành cho bên nhận.

Tại ranh giới, hãy cân nhắc chuyển entity thành DTO hoặc value object phù hợp. DTO nên phản ánh nhu cầu của trường hợp sử dụng; không nhất thiết phải sao chép toàn bộ entity.

### 5.4. Giữ nhóm dữ liệu có tính gắn kết

Thu hẹp cấu trúc không có nghĩa là chia dữ liệu thành thật nhiều tham số rời rạc. Nếu một nhóm trường cùng biểu diễn một khái niệm và luôn cần được xác thực hoặc xử lý cùng nhau, một value object nhỏ là phù hợp.

Ví dụ, địa chỉ giao hàng có thể là `ShippingAddress` gồm đường, thành phố và mã bưu chính. Nếu dịch vụ vận chuyển cần toàn bộ địa chỉ, truyền `ShippingAddress` là hợp lý. Không cần tách thành nhiều tham số chỉ để tránh truyền object.

Điều cần tránh là dùng một kiểu quá rộng như `ApplicationContext`, `UserContext` hoặc `CommonData` chứa hàng chục trường rồi truyền cho mọi dịch vụ. Tên gọi chung chung không làm cấu trúc lớn trở thành hợp đồng gắn kết.

## 6. Chọn cấu trúc dữ liệu theo ranh giới cộng tác

Khi thiết kế tham số, hãy cân nhắc cả nhu cầu hiện tại lẫn độ ổn định của hợp đồng:

| Câu hỏi | Nếu câu trả lời là “có” | Hướng xử lý |
|---|---|---|
| Bên nhận chỉ dùng một vài trường trong object lớn? | Các trường còn lại là phụ thuộc dư thừa | Tạo tham số hoặc DTO nhỏ theo nhu cầu |
| Các trường được dùng luôn thuộc cùng một khái niệm? | Chúng có tính gắn kết và quy tắc chung | Gom vào value object có tên rõ ràng |
| Object là entity thuộc module khác? | Bên nhận đang phụ thuộc mô hình nội bộ | Ánh xạ sang hợp đồng riêng tại ranh giới |
| Nhiều bên nhận dùng các tập trường rất khác nhau? | Một DTO chung đang phục vụ quá nhiều mục đích | Tạo hợp đồng theo từng trường hợp sử dụng |
| Các trường có thể thay đổi độc lập? | Cấu trúc chung có thể kết hợp nhiều lý do thay đổi | Tách hợp đồng hoặc thành phần sở hữu phù hợp |

Một hợp đồng nhỏ không nhất thiết phải bất biến mãi mãi. Khi nhu cầu nghiệp vụ thay đổi, hợp đồng có thể phát triển. Điều cần bảo đảm là thay đổi được thực hiện có chủ đích, có người sở hữu và có kiểm soát tương thích với các bên sử dụng.

## 7. Một số sai lầm khi refactor

### 7.1. Chỉ đổi tên object nhưng vẫn giữ toàn bộ dữ liệu

Đổi `Customer` thành `CustomerInfo` hoặc `Order` thành `OrderContext` không làm giảm coupling nếu cấu trúc mới vẫn chứa mọi trường cũ. Cần xem xét những trường nào thật sự cần đi qua ranh giới và vì sao.

### 7.2. Tạo DTO khổng lồ dùng chung cho mọi nơi

Một DTO có hàng chục trường tùy chọn, được nhiều API và service dùng chung, thường trở thành mô hình lớn mới. Các bên sử dụng lại phụ thuộc vào cùng một schema và phải hiểu trường nào có ý nghĩa trong từng ngữ cảnh. Hãy ưu tiên hợp đồng có mục đích rõ ràng, phù hợp với trách nhiệm của bên nhận.

### 7.3. Chia nhỏ quá mức

Tách mỗi trường thành một kiểu hoặc truyền một danh sách dài các tham số nguyên thủy có thể khiến chữ ký khó đọc và dễ truyền nhầm thứ tự. Hãy nhóm các giá trị có ý nghĩa chung thành value object nhỏ, bất biến khi phù hợp.

### 7.4. Tạo bản sao dữ liệu nhưng không xác định quyền sở hữu

Việc tạo DTO mới cần quy tắc ánh xạ rõ ràng: module nào tạo dữ liệu, module nào xác thực, giá trị nào là nguồn sự thật và khi nào dữ liệu được cập nhật. Nếu mỗi thành phần tự sao chép và diễn giải dữ liệu theo cách riêng, hệ thống có thể phát sinh sai lệch giữa các bản sao.

### 7.5. Đưa logic nghiệp vụ vào mapper

Mapper nên chuyển đổi biểu diễn dữ liệu và thực hiện kiểm tra cấu trúc cần thiết. Các quyết định nghiệp vụ như quyền được giao hàng, cách tính phí hoặc điều kiện xác nhận đơn hàng nên thuộc về thành phần sở hữu quy tắc đó. Nếu mapper trở thành nơi chứa nghiệp vụ, ranh giới trách nhiệm lại mờ đi.

## 8. Kiểm thử hợp đồng dữ liệu

Sau khi thu hẹp cấu trúc, kiểm thử cần xác minh dữ liệu được truyền qua ranh giới đúng với nhu cầu đã công bố.

| Loại kiểm thử | Điều cần kiểm tra | Ví dụ |
|---|---|---|
| Unit test của mapper | Trường nguồn được ánh xạ chính xác sang DTO | `Order` tạo ra `ShippingRequest` với đúng địa chỉ giao hàng |
| Unit test của bên nhận | Thành phần xử lý đúng dữ liệu trong hợp đồng | `ShippingLabelService` tạo nhãn từ `ShippingRequest` |
| Contract test | Schema và ý nghĩa của request/response tương thích | API vận chuyển chấp nhận các trường bắt buộc và trả về mã nhãn đúng định dạng |
| Integration test | Việc ánh xạ, tuần tự hóa và tích hợp hoạt động cùng nhau | Request được gửi tới hệ thống thử nghiệm với đúng payload |

Một lợi ích của hợp đồng hẹp là kiểm thử bên nhận không cần dựng cả entity lớn. Có thể tạo trực tiếp `ShippingRequest` với dữ liệu tối thiểu để kiểm tra hành vi. Kiểm thử mapper riêng chịu trách nhiệm chứng minh việc chuyển từ mô hình nội bộ sang hợp đồng là đúng.

Khi một trường không thuộc hợp đồng bị thêm vào entity, kiểm thử của bên nhận không cần thay đổi. Nếu trường mới thật sự cần thiết cho nghiệp vụ của bên nhận, hãy cập nhật hợp đồng, mapper và kiểm thử liên quan như một thay đổi có chủ đích.

## 9. Quy trình nhận diện và giảm stamp coupling

Khi thấy một hàm nhận object lớn, hãy làm theo các bước sau:

1. **Liệt kê dữ liệu thực sự được đọc.** Tìm các trường và quan hệ mà bên nhận truy cập trong luồng xử lý.
2. **Xác định mục đích của từng trường.** Trường nào phục vụ nhiệm vụ hiện tại, trường nào chỉ có mặt vì object nguồn chứa chúng?
3. **Xem xét quyền sở hữu.** Object hiện tại thuộc module nào, ai có quyền thay đổi schema và bên nhận có cần phụ thuộc vào mô hình đó không?
4. **Chọn hình dạng hợp đồng.** Dùng tham số riêng cho một vài giá trị đơn giản, hoặc DTO/value object nhỏ cho nhóm dữ liệu có ý nghĩa chung.
5. **Ánh xạ tại ranh giới.** Đặt việc chuyển đổi gần nơi hai mô hình gặp nhau và xác định rõ cách xử lý dữ liệu thiếu hoặc không hợp lệ.
6. **Kiểm thử hai phía.** Kiểm thử mapper để bảo đảm dữ liệu đúng, và kiểm thử bên nhận bằng hợp đồng nhỏ để bảo đảm hành vi độc lập.
7. **Chuyển đổi có kiểm soát.** Cập nhật các bên sử dụng, theo dõi tương thích của API hoặc sự kiện nếu có, rồi loại bỏ tham số hoặc đường đi cũ khi không còn người dùng.

Không phải lúc nào cũng cần refactor ngay. Nếu cấu trúc ổn định, có tính gắn kết cao và bên nhận sử dụng phần lớn dữ liệu, chi phí tạo thêm DTO có thể lớn hơn lợi ích. Hãy ưu tiên các ranh giới có thay đổi lan rộng, quyền sở hữu không rõ hoặc nguy cơ lộ dữ liệu.

## 10. Tình huống áp dụng

Một dịch vụ tạo báo cáo chỉ cần mã khách hàng, tên hiển thị và tổng số đơn đã hoàn tất. Hiện tại, nó nhận toàn bộ `Customer` cùng danh sách `Order` chứa nhiều thông tin chi tiết. Điều này khiến báo cáo phụ thuộc vào mô hình khách hàng và đơn hàng, đồng thời phải tải dữ liệu không cần thiết.

Trước khi thay đổi, hãy trả lời:

- Những trường nào dịch vụ báo cáo thật sự dùng?
- Tổng số đơn đã hoàn tất là dữ liệu đầu vào hay là kết quả cần được tính từ nguồn khác?
- Kiểu dữ liệu nào biểu diễn rõ hợp đồng giữa thành phần tổng hợp dữ liệu và thành phần tạo báo cáo?
- Ai chịu trách nhiệm bảo đảm tổng số đơn phản ánh đúng trạng thái nghiệp vụ?

Một hợp đồng có thể là `CustomerOrderSummary(customerId, displayName, completedOrderCount)`. Thành phần báo cáo nhận đúng dữ liệu đã được tổng hợp, không cần truy cập toàn bộ entity khách hàng và danh sách đơn hàng. Thành phần sở hữu dữ liệu đơn hàng chịu trách nhiệm tính số lượng theo quy tắc nghiệp vụ; mapper hoặc query service chuyển kết quả sang hợp đồng báo cáo.

Thiết kế này giảm dữ liệu phải truyền và tránh để báo cáo tự hiểu cấu trúc nội bộ của đơn hàng. Nếu sau này cách lưu trữ đơn hàng thay đổi, chỉ phần truy vấn hoặc ánh xạ sở hữu thay đổi đó cần được xem xét, miễn là ý nghĩa của `CustomerOrderSummary` vẫn giữ nguyên.

## Ghi nhớ

Stamp coupling xuất hiện khi một thành phần nhận cấu trúc dữ liệu tổng hợp lớn nhưng chỉ sử dụng một phần. Phụ thuộc dư thừa khiến bên nhận gắn với schema, quan hệ và quyết định nội bộ mà nó không cần; thay đổi ở nơi khác có thể lan sang hợp đồng và kiểm thử của nó. Hãy thu hẹp dữ liệu qua ranh giới bằng tham số hoặc DTO/value object có mục đích rõ ràng, giữ các trường liên quan trong cùng một khái niệm và kiểm thử riêng việc ánh xạ lẫn hành vi của bên nhận. Mục tiêu là hợp đồng vừa đủ, ổn định và phản ánh đúng trách nhiệm cộng tác.
