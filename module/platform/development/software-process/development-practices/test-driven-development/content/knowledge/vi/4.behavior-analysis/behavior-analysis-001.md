# Chuyển yêu cầu thành các hành vi có thể quan sát và kiểm chứng

Trong Test-Driven Development (TDD), kiểm thử đầu tiên bắt đầu từ một yêu cầu được hiểu rõ. Yêu cầu thường xuất hiện dưới dạng câu chuyện người dùng, quy tắc nghiệp vụ, tiêu chí chấp nhận hoặc mô tả quy trình. Những mô tả này có ích cho trao đổi, nhưng thường chưa đủ chính xác để viết một kiểm thử có kết quả rõ ràng. Ta cần chuyển chúng thành các **hành vi có thể quan sát và kiểm chứng**: xác định ai thực hiện điều gì, trong điều kiện nào, hệ thống phải tạo ra kết quả gì và trường hợp nào phải được xử lý khác.

Việc phân tích hành vi là cầu nối giữa nhu cầu nghiệp vụ và ví dụ kiểm thử. Nếu bỏ qua bước này, nhóm dễ viết test theo suy đoán, kiểm tra chi tiết cài đặt hoặc bỏ sót trường hợp biên. Khi hành vi được mô tả bằng các ví dụ cụ thể, kiểm thử có thể đóng vai trò đặc tả sống: người đọc hiểu được quy tắc, lập trình viên có thể triển khai từng phần và cả nhóm có thể nhận biết khi một thay đổi làm sai hợp đồng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân tích yêu cầu để tìm tác nhân, điều kiện, quy tắc nghiệp vụ và kết quả mong đợi.
- Chuyển câu mô tả chung thành các hành vi nhỏ có thể quan sát qua ranh giới hệ thống.
- Làm rõ điều kiện trước, luồng chính, luồng thay thế và kết quả lỗi.
- Dùng ví dụ, bảng quyết định, phân vùng tương đương và phân tích giá trị biên để chọn tình huống kiểm thử.
- Viết tiêu chí chấp nhận theo cấu trúc Given–When–Then và chuyển chúng thành test JUnit.
- Giữ liên kết giữa yêu cầu, hành vi, kiểm thử và thay đổi mã trong vòng Red–Green–Refactor.

## 1. Vì sao cần phân tích yêu cầu trước khi viết test?

Một yêu cầu như “Khách hàng có thể hủy đơn hàng khi chưa giao” nghe có vẻ rõ, nhưng vẫn còn nhiều câu hỏi:

- “Khách hàng” là chủ sở hữu đơn hàng hay bất kỳ người dùng đã đăng nhập nào?
- Đơn hàng ở trạng thái `PENDING`, `CONFIRMED` hay `PACKING` có được hủy không?
- Khi hủy thành công, hệ thống chỉ đổi trạng thái hay còn phải hoàn tiền và gửi thông báo?
- Nếu đơn hàng vừa được chuyển sang `SHIPPED` trong lúc khách hàng gửi yêu cầu hủy thì kết quả nào được chấp nhận?
- Nếu yêu cầu hủy được gửi hai lần, lần thứ hai trả về trạng thái hiện tại hay báo lỗi?

Nếu mỗi người tự chọn một câu trả lời, mã và kiểm thử sẽ phản ánh những giả định khác nhau. Kết quả có thể chạy xanh nhưng vẫn không đáp ứng nhu cầu thật. Phân tích hành vi giúp phát hiện những khoảng trống này trước khi chúng trở thành tranh luận trong code review hoặc lỗi sau khi phát hành.

Một yêu cầu có thể được coi là đủ rõ để kiểm thử khi nhóm xác định được:

1. **Tác nhân:** ai hoặc thành phần nào khởi tạo hành động?
2. **Kích hoạt:** thao tác, sự kiện hoặc điều kiện nào bắt đầu hành vi?
3. **Ngữ cảnh:** dữ liệu và trạng thái liên quan tại thời điểm đó là gì?
4. **Quy tắc:** điều kiện nào quyết định hệ thống xử lý ra sao?
5. **Kết quả quan sát được:** bên gọi hoặc hệ thống bên ngoài nhận thấy điều gì?
6. **Ngoại lệ:** khi điều kiện không thỏa mãn, hệ thống phải phản hồi thế nào?

Không phải yêu cầu nào cũng cần mô tả dài. Mục tiêu là làm rõ những chi tiết có thể làm thay đổi kết quả hoặc cách kiểm thử.

## 2. Tìm hành vi trong một yêu cầu

Hãy đọc yêu cầu và đánh dấu các phần mang ý nghĩa hành vi. Một cách phân tích hữu ích là tách câu thành tác nhân, hành động, điều kiện và kết quả.

Ví dụ yêu cầu ban đầu:

> Chủ đơn hàng có thể hủy đơn khi đơn chưa được giao. Khi hủy thành công, đơn hàng chuyển sang trạng thái đã hủy.

Có thể phân rã như sau:

| Thành phần | Nội dung cần xác định |
|---|---|
| Tác nhân | Khách hàng sở hữu đơn hàng |
| Hành động | Gửi yêu cầu hủy đơn |
| Điều kiện về quyền | Người gửi phải là chủ đơn hàng |
| Điều kiện về trạng thái | Đơn hàng chưa ở trạng thái đã giao hoặc đã hủy |
| Kết quả thành công | Trạng thái đơn hàng trở thành `CANCELLED` |
| Kết quả không thành công | Hệ thống từ chối yêu cầu và giữ nguyên trạng thái |

Phân rã này cho thấy câu “chưa được giao” có thể chưa đủ chính xác: đơn đang đóng gói hoặc đang vận chuyển có được hủy không? Cũng cần xác định cách phản hồi khi người gửi không sở hữu đơn hàng. Những câu hỏi đó cần được chủ sản phẩm hoặc người hiểu quy tắc nghiệp vụ xác nhận; lập trình viên không nên tự biến giả định thành hợp đồng.

### Phân biệt hành động và kết quả

Động từ trong yêu cầu thường chỉ ra hành động: tạo, cập nhật, hủy, xác nhận, thanh toán, tìm kiếm. Danh từ và trạng thái thường chỉ ra dữ liệu cần quan sát: đơn hàng, số dư, quyền truy cập, trạng thái thanh toán. Tuy nhiên, hành động của người dùng không phải lúc nào cũng là kết quả của hệ thống.

Ví dụ, “người dùng bấm nút Hủy” chỉ mô tả thao tác giao diện. Hành vi nghiệp vụ cần kiểm chứng có thể là “đơn hàng ở trạng thái cho phép hủy chuyển thành `CANCELLED` khi yêu cầu hợp lệ”. Một kiểm thử đơn vị cho quy tắc này không cần kiểm tra màu sắc nút hoặc vị trí nút trên màn hình. Kiểm thử giao diện riêng có thể xác nhận nút được hiển thị và thao tác được trong điều kiện phù hợp.

### Xác định ranh giới quan sát

Hãy hỏi ai cần biết kết quả và họ có thể quan sát kết quả qua đâu. Một hành vi có thể được quan sát qua:

- Giá trị hoặc phản hồi trả về cho bên gọi.
- Trạng thái mới có thể đọc được qua API hoặc truy vấn hợp lệ.
- Sự kiện hay thông điệp gửi đến thành phần khác.
- Tác động có ý nghĩa như lưu dữ liệu, tạo giao dịch hoặc gửi thông báo.
- Lỗi được quy định khi điều kiện không hợp lệ.

Chọn bằng chứng gắn trực tiếp với hợp đồng. Ví dụ, để xác nhận hủy đơn thành công, có thể kiểm tra trạng thái đơn hàng sau thao tác. Không cần kiểm tra tên phương thức trợ giúp nội bộ được gọi hoặc số lần một hàm private chạy.

## 3. Làm rõ điều kiện và quy tắc nghiệp vụ

Các từ như “hợp lệ”, “nhanh”, “gần đây”, “đủ điều kiện”, “chưa giao” hoặc “đúng hạn” thường che giấu nhiều cách hiểu. Hãy chuyển chúng thành điều kiện có thể đánh giá được.

| Cách viết còn mơ hồ | Câu hỏi cần làm rõ | Dạng quy tắc có thể kiểm chứng |
|---|---|---|
| Đơn hàng lớn được miễn phí | Lớn hơn bao nhiêu? Có tính đúng tại ngưỡng không? | Tổng tiền từ 500.000 đồng trở lên được miễn phí |
| Người dùng nhập mật khẩu hợp lệ | Độ dài, ký tự và chính sách nào được áp dụng? | Mật khẩu có ít nhất 12 ký tự và đáp ứng các điều kiện đã thống nhất |
| Đơn được hủy trước khi giao | Trạng thái nào được xem là trước khi giao? | Chỉ `PENDING` và `CONFIRMED` được phép hủy |
| Phản hồi trong thời gian ngắn | Thời gian tối đa và điểm đo là gì? | API phản hồi trong 2 giây ở điều kiện tải được xác định |
| Người dùng hoạt động gần đây | Khoảng thời gian tính từ mốc nào? | Người dùng có hoạt động trong vòng 30 ngày gần nhất theo UTC |

Các giá trị trong cột cuối chỉ là ví dụ về cách làm rõ. Nhóm cần xác nhận chúng với yêu cầu thực tế trước khi coi là quy tắc chính thức.

Với mỗi quy tắc, hãy ghi rõ:

- Điều kiện đầu vào và đơn vị đo.
- Toán tử so sánh: lớn hơn, lớn hơn hoặc bằng, trước, sau, bằng.
- Mốc thời gian và múi giờ nếu có liên quan.
- Giá trị mặc định hoặc cách xử lý dữ liệu thiếu.
- Thứ tự ưu tiên nếu nhiều quy tắc cùng áp dụng.
- Phản hồi khi quy tắc không thỏa mãn.

### Dùng câu hỏi để phát hiện khoảng trống

Khi đọc một yêu cầu, hãy đặt câu hỏi theo các nhóm sau:

1. **Ai?** Ai có quyền thực hiện? Có vai trò hoặc quyền sở hữu nào liên quan?
2. **Khi nào?** Sự kiện bắt đầu là gì? Trạng thái nào cho phép hoặc ngăn hành động?
3. **Với dữ liệu nào?** Trường bắt buộc, giá trị hợp lệ, giới hạn và định dạng là gì?
4. **Điều gì xảy ra?** Giá trị trả về, trạng thái, sự kiện hoặc tác động nào phải xuất hiện?
5. **Nếu thất bại?** Hệ thống báo lỗi, từ chối, thử lại hay giữ nguyên trạng thái?
6. **Nếu lặp lại?** Gửi lại cùng yêu cầu có tạo thêm tác động hay không?
7. **Nếu đồng thời?** Hai thao tác cạnh tranh được xử lý theo quy tắc nào?

Không nhất thiết phải trả lời tất cả câu hỏi cho mọi yêu cầu. Hãy tập trung vào những câu trả lời làm thay đổi hành vi hoặc rủi ro của chức năng.

## 4. Chia yêu cầu thành các hành vi nhỏ

Một câu chuyện người dùng thường chứa nhiều hành vi. Nếu gộp tất cả vào một test lớn, khi thất bại ta khó biết quy tắc nào bị vi phạm. Hãy chia theo kết quả nghiệp vụ độc lập hoặc theo điều kiện dẫn đến kết quả khác nhau.

Với ví dụ hủy đơn hàng, sau khi chính sách được xác nhận như sau:

- Chỉ chủ đơn hàng được yêu cầu hủy.
- Đơn ở trạng thái `PENDING` hoặc `CONFIRMED` được phép hủy.
- Đơn ở trạng thái `SHIPPED`, `DELIVERED` hoặc `CANCELLED` không được hủy lại.
- Khi yêu cầu hợp lệ, trạng thái chuyển thành `CANCELLED`.
- Khi yêu cầu không hợp lệ, trạng thái không thay đổi.

Ta có thể tách thành các hành vi:

| Hành vi | Điều kiện | Kết quả quan sát được |
|---|---|---|
| Chủ đơn hủy đơn đang chờ | Người gửi là chủ đơn, trạng thái `PENDING` | Trạng thái thành `CANCELLED` |
| Chủ đơn hủy đơn đã xác nhận | Người gửi là chủ đơn, trạng thái `CONFIRMED` | Trạng thái thành `CANCELLED` |
| Người khác yêu cầu hủy | Người gửi không phải chủ đơn | Yêu cầu bị từ chối, trạng thái giữ nguyên |
| Hủy đơn đã gửi | Trạng thái `SHIPPED` | Yêu cầu bị từ chối, trạng thái giữ nguyên |
| Hủy đơn đã giao | Trạng thái `DELIVERED` | Yêu cầu bị từ chối, trạng thái giữ nguyên |
| Hủy đơn đã hủy | Trạng thái `CANCELLED` | Yêu cầu bị từ chối hoặc trả kết quả idempotent theo chính sách đã chọn |

Hành vi cuối cùng cho thấy một điểm cần quyết định: thao tác lặp lại là lỗi hay thành công idempotent? Nếu hệ thống chọn idempotent, lần gọi tiếp theo không tạo thêm tác động và có thể trả về trạng thái `CANCELLED`. Nếu chọn từ chối, phải xác định loại phản hồi. Dù chọn cách nào, cần viết rõ trước khi tạo test.

Một hành vi nhỏ không có nghĩa là một test chỉ được có một assertion. Một test có thể xác nhận nhiều kết quả liên quan của cùng một quy tắc, nhưng mục đích và điều kiện thất bại cần rõ ràng.

## 5. Chuyển hành vi thành ví dụ cụ thể

Ví dụ là cách kiểm tra xem mô tả có đủ rõ hay chưa. Với mỗi hành vi, hãy ghi ba phần:

- **Bối cảnh:** dữ liệu và trạng thái trước thao tác.
- **Sự kiện:** hành động đang được thực hiện.
- **Kết quả:** điều quan sát được sau thao tác.

Cấu trúc Given–When–Then giúp biểu đạt ba phần này:

- **Given** — Cho trước một trạng thái hoặc điều kiện.
- **When** — Khi một hành động hoặc sự kiện xảy ra.
- **Then** — Thì hệ thống tạo ra kết quả có thể quan sát.

Ví dụ cho hành vi hủy đơn:

```gherkin
Scenario: Chủ đơn hủy đơn đang chờ
  Given đơn hàng ORD-101 thuộc về khách hàng CUS-7
    And đơn hàng đang ở trạng thái PENDING
  When khách hàng CUS-7 gửi yêu cầu hủy ORD-101
  Then yêu cầu hủy được chấp nhận
    And trạng thái đơn hàng là CANCELLED
```

Ví dụ từ chối:

```gherkin
Scenario: Người không sở hữu đơn hàng yêu cầu hủy
  Given đơn hàng ORD-101 thuộc về khách hàng CUS-7
    And đơn hàng đang ở trạng thái CONFIRMED
  When khách hàng CUS-9 gửi yêu cầu hủy ORD-101
  Then yêu cầu bị từ chối
    And trạng thái đơn hàng vẫn là CONFIRMED
```

Một scenario nên mô tả một kết quả dễ hiểu. Tránh đưa nhiều hành động không liên quan vào cùng một scenario hoặc viết Then theo kiểu “hệ thống gọi phương thức `cancelInternal()`”. Tên phương thức đó là chi tiết cài đặt; trạng thái và phản hồi mới là hành vi cần kiểm chứng.

### Viết tiêu chí chấp nhận tốt

Tiêu chí chấp nhận nên cụ thể, có thể quan sát và có thể quyết định đạt hay không đạt. So sánh hai cách viết:

| Chưa đủ kiểm chứng | Có thể kiểm chứng |
|---|---|
| Hệ thống xử lý hủy đơn đúng | Khi chủ đơn hủy đơn `PENDING`, phản hồi thành công và trạng thái trở thành `CANCELLED` |
| Không cho hủy đơn đã giao | Khi đơn ở trạng thái `DELIVERED`, yêu cầu hủy bị từ chối và trạng thái không đổi |
| Hiển thị lỗi phù hợp | Khi người gửi không phải chủ đơn, API trả mã lỗi đã quy định và không tiết lộ dữ liệu đơn hàng |

Tiêu chí không nhất thiết phải nêu mã HTTP hoặc cấu trúc JSON nếu đó chưa phải quyết định ở cấp nghiệp vụ. Nhưng khi kiểm thử API, hợp đồng giao tiếp cần xác định rõ các giá trị đó ở lớp phù hợp.

## 6. Chọn tình huống bằng phân vùng tương đương và giá trị biên

Không thể kiểm thử mọi đầu vào. Hãy nhóm các đầu vào được xử lý theo cùng một quy tắc thành **phân vùng tương đương**, sau đó chọn một số đại diện. Bổ sung các giá trị sát ranh giới vì lỗi thường xuất hiện ở đó.

Với chức năng hủy đơn, các phân vùng có thể là:

- Người gửi là chủ đơn và trạng thái cho phép hủy.
- Người gửi là chủ đơn nhưng trạng thái không cho phép hủy.
- Người gửi không phải chủ đơn.
- Đơn hàng không tồn tại hoặc dữ liệu định danh không hợp lệ.

Với quy tắc số, ví dụ giới hạn đặt hàng tối đa 10 sản phẩm, các điểm quan trọng là 9, 10 và 11. Với thời hạn, cần xác định thời điểm ngay trước hạn, đúng hạn và ngay sau hạn. Đừng chỉ kiểm tra một giá trị ở giữa miền hợp lệ.

| Kỹ thuật | Câu hỏi | Ví dụ |
|---|---|---|
| Phân vùng tương đương | Những đầu vào nào có cùng quy tắc xử lý? | Người sở hữu và người không sở hữu đơn hàng |
| Giá trị biên | Điều gì xảy ra sát giới hạn? | 9, 10 và 11 sản phẩm khi giới hạn là 10 |
| Bảng quyết định | Nhiều điều kiện kết hợp tạo ra kết quả nào? | Vai trò, quyền sở hữu và trạng thái đơn hàng |
| Chuyển trạng thái | Thao tác nào được phép từ mỗi trạng thái? | `PENDING` sang `CANCELLED`; `SHIPPED` không được hủy |

### Bảng quyết định

Bảng quyết định hữu ích khi một hành vi phụ thuộc vào nhiều điều kiện. Với chính sách hủy đơn đã xác nhận, có thể biểu diễn đơn giản:

| Là chủ đơn? | Trạng thái cho phép hủy? | Kết quả |
|---|---|---|
| Có | Có | Chấp nhận hủy |
| Có | Không | Từ chối hủy |
| Không | Có | Từ chối hủy |
| Không | Không | Từ chối hủy |

Bảng giúp nhận ra rằng hai điều kiện đều phải đúng để chấp nhận. Nếu còn điều kiện khác như thời hạn hủy, trạng thái thanh toán hoặc loại đơn, hãy bổ sung cột và kiểm tra các tổ hợp có ý nghĩa. Có thể rút gọn các tổ hợp trùng kết quả khi quy tắc cho phép, nhưng cần giữ lại trường hợp có rủi ro riêng.

### Bảng chuyển trạng thái

Với đối tượng có vòng đời, hãy liệt kê trạng thái ban đầu, sự kiện và trạng thái sau:

| Trạng thái ban đầu | Sự kiện yêu cầu hủy | Trạng thái sau | Kết quả |
|---|---|---|---|
| `PENDING` | Chủ đơn yêu cầu | `CANCELLED` | Chấp nhận |
| `CONFIRMED` | Chủ đơn yêu cầu | `CANCELLED` | Chấp nhận |
| `SHIPPED` | Chủ đơn yêu cầu | `SHIPPED` | Từ chối |
| `DELIVERED` | Chủ đơn yêu cầu | `DELIVERED` | Từ chối |
| `CANCELLED` | Chủ đơn yêu cầu | `CANCELLED` | Theo chính sách gọi lặp |

Bảng này làm rõ cả chuyển trạng thái hợp lệ và trạng thái phải được giữ nguyên. Nó cũng gợi ý bộ test theo từng chuyển trạng thái, thay vì chỉ kiểm tra một đường đi thành công.

## 7. Từ ví dụ đến kiểm thử JUnit trong TDD

Khi ví dụ đã được thống nhất, chuyển chúng thành test chạy được. Ta bắt đầu với một phần nhỏ của chính sách: chủ đơn có thể hủy đơn đang chờ và trạng thái sau đó là `CANCELLED`.

### Red — viết kiểm thử trước

Giả sử domain có `Order` với mã đơn, chủ sở hữu và trạng thái. Kiểm thử đầu tiên mô tả hành vi quan sát được qua trạng thái công khai:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class OrderCancellationTest {
    @Test
    void ownerCanCancelPendingOrder() {
        Order order = new Order("ORD-101", "CUS-7", OrderStatus.PENDING);

        order.cancel("CUS-7");

        assertEquals(OrderStatus.CANCELLED, order.getStatus());
    }
}
```

Chạy test và quan sát nó thất bại vì hành vi chưa được triển khai. Nếu lớp hoặc phương thức chưa tồn tại, tạo khung tối thiểu để test biên dịch, sau đó chạy lại. Một lỗi đỏ có ý nghĩa là test đã thực thi và phát hiện kết quả chưa đáp ứng yêu cầu; lỗi cú pháp hoặc thiếu dependency không thay thế cho tín hiệu đó.

### Green — triển khai quy tắc tối thiểu

Một triển khai miền đơn giản có thể như sau:

```java
enum OrderStatus {
    PENDING,
    CONFIRMED,
    SHIPPED,
    DELIVERED,
    CANCELLED
}

public class Order {
    private final String id;
    private final String ownerId;
    private OrderStatus status;

    public Order(String id, String ownerId, OrderStatus status) {
        this.id = id;
        this.ownerId = ownerId;
        this.status = status;
    }

    public void cancel(String requesterId) {
        if (!ownerId.equals(requesterId)) {
            throw new IllegalArgumentException("Requester is not the order owner");
        }

        if (status != OrderStatus.PENDING && status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException("Order cannot be cancelled in this state");
        }

        status = OrderStatus.CANCELLED;
    }

    public OrderStatus getStatus() {
        return status;
    }
}
```

Mã này minh họa một chính sách cụ thể: chỉ chủ đơn được hủy và chỉ hai trạng thái `PENDING`, `CONFIRMED` được chấp nhận. Loại ngoại lệ trong ví dụ là lựa chọn của hợp đồng domain minh họa; một API thực tế có thể chuyển chúng thành phản hồi HTTP hoặc kết quả nghiệp vụ riêng.

### Thêm kiểm thử cho các nhánh quan trọng

Sau khi test đầu tiên xanh, bổ sung các ví dụ từ bảng quyết định:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class OrderCancellationRulesTest {
    @Test
    void rejectsCancellationBySomeoneWhoIsNotTheOwner() {
        Order order = new Order("ORD-101", "CUS-7", OrderStatus.PENDING);

        assertThrows(IllegalArgumentException.class, () -> order.cancel("CUS-9"));
        assertEquals(OrderStatus.PENDING, order.getStatus());
    }

    @Test
    void rejectsCancellationAfterOrderHasShipped() {
        Order order = new Order("ORD-101", "CUS-7", OrderStatus.SHIPPED);

        assertThrows(IllegalStateException.class, () -> order.cancel("CUS-7"));
        assertEquals(OrderStatus.SHIPPED, order.getStatus());
    }

    @Test
    void allowsOwnerToCancelConfirmedOrder() {
        Order order = new Order("ORD-101", "CUS-7", OrderStatus.CONFIRMED);

        order.cancel("CUS-7");

        assertEquals(OrderStatus.CANCELLED, order.getStatus());
    }
}
```

Các test này kiểm tra kết quả thành công và việc giữ nguyên trạng thái khi bị từ chối. Chúng không kiểm tra trường private hoặc thứ tự gọi hàm nội bộ. Nếu nhóm quyết định rằng yêu cầu hủy lặp lại phải idempotent, hãy thêm một ví dụ riêng cho lần gọi thứ hai và điều chỉnh hợp đồng trước khi thay đổi triển khai.

### Refactor — giữ nguyên hành vi đã thống nhất

Khi các test liên quan đều xanh, có thể cải thiện thiết kế: đặt quy tắc trạng thái vào một phương thức miền, tạo kiểu kết quả rõ hơn thay vì dùng ngoại lệ chung, hoặc tách quyền kiểm tra ra khỏi đối tượng nếu kiến trúc yêu cầu. Sau mỗi thay đổi, chạy lại các test để xác nhận các hành vi đã thống nhất vẫn giữ nguyên.

Không viết test dựa trên tên lớp hoặc cấu trúc mã chỉ vì ví dụ hiện tại dùng `Order`. Nếu sau này quy tắc được chuyển sang `OrderCancellationService`, các test hành vi vẫn nên mô tả cùng hợp đồng qua ranh giới phù hợp.

## 8. Kiểm thử hành vi có phụ thuộc bên ngoài

Một yêu cầu có thể tạo ra nhiều tác động: lưu đơn hàng, hoàn tiền, gửi email hoặc phát sự kiện. Hãy phân tích tác động nào là một phần của hợp đồng và kiểm thử ở phạm vi phù hợp.

Ví dụ, nếu chính sách quy định “hủy đơn đã thanh toán thành công phải tạo yêu cầu hoàn tiền”, hành vi quan sát được không chỉ là trạng thái đơn hàng. Có thể cần xác nhận cổng hoàn tiền nhận đúng mã giao dịch và số tiền. Trong kiểm thử đơn vị của dịch vụ điều phối, dùng stub để mô phỏng kết quả cổng thanh toán và mock để xác nhận yêu cầu hoàn tiền nếu việc gửi yêu cầu là một phần quan trọng của hợp đồng.

Với mỗi phụ thuộc, hãy hỏi:

- Kết quả trả về từ phụ thuộc có ảnh hưởng đến hành vi cần kiểm tra không?
- Tương tác nào có ý nghĩa nghiệp vụ và cần được xác nhận?
- Có thể dùng fake hoặc stub để tạo điều kiện lặp lại được không?
- Hợp đồng với hệ thống thật cần được xác nhận bằng kiểm thử tích hợp nào?

Không nên mock mọi lời gọi nội bộ. Chỉ kiểm tra tương tác khi bên sử dụng hoặc hệ thống khác có thể quan tâm đến tác động đó. Nếu không, hãy ưu tiên kiểm tra kết quả quan sát được để test ít phụ thuộc vào cách tổ chức mã.

## 9. Giữ liên kết giữa yêu cầu và kiểm thử

Khi số lượng hành vi tăng, nhóm cần biết test nào bảo vệ quy tắc nào. Một bảng truy vết nhỏ có thể hữu ích:

| Mã yêu cầu | Hành vi | Ví dụ kiểm thử |
|---|---|---|
| ORD-CAN-01 | Chủ đơn hủy đơn đang chờ | `ownerCanCancelPendingOrder` |
| ORD-CAN-02 | Chủ đơn hủy đơn đã xác nhận | `allowsOwnerToCancelConfirmedOrder` |
| ORD-CAN-03 | Người khác không thể hủy | `rejectsCancellationBySomeoneWhoIsNotTheOwner` |
| ORD-CAN-04 | Đơn đã gửi không thể hủy | `rejectsCancellationAfterOrderHasShipped` |

Tên test nên diễn tả điều kiện và kết quả, giúp người đọc hiểu mục đích ngay trong báo cáo JUnit. Nếu một yêu cầu thay đổi, bảng truy vết hỗ trợ tìm những ví dụ cần xem xét. Nó không thay thế việc đọc test, nhưng giảm nguy cơ bỏ sót một quy tắc khi cập nhật chức năng.

Khi một test thất bại, thông tin tên test, dữ liệu đầu vào và assertion cần giúp trả lời: hành vi nào không còn đúng? Nếu test chỉ có tên `testCancel2` hoặc chứa nhiều tình huống không liên quan, việc chẩn đoán sẽ khó hơn.

## 10. Những lỗi thường gặp khi chuyển yêu cầu thành test

- **Suy đoán thay cho xác nhận:** tự chọn chính sách cho một từ mơ hồ rồi coi đó là yêu cầu. Hãy ghi lại câu hỏi và xác nhận với người có thẩm quyền nghiệp vụ.
- **Kiểm thử giao diện thay cho quy tắc:** xác nhận nút được bấm nhưng không kiểm tra kết quả nghiệp vụ. Hãy chọn ranh giới phù hợp với hành vi.
- **Chỉ kiểm tra đường thành công:** bỏ qua quyền, trạng thái không hợp lệ, dữ liệu biên và thao tác lặp lại. Dùng bảng quyết định và chuyển trạng thái để tìm nhánh.
- **Gộp quá nhiều hành vi:** một test vừa kiểm tra quyền, trạng thái, hoàn tiền và email. Hãy tách theo kết quả có ý nghĩa để lỗi dễ định vị.
- **Kỳ vọng phụ thuộc vào cách triển khai:** test tính expected bằng cùng thuật toán với mã sản phẩm. Hãy suy ra expected từ quy tắc hoặc ví dụ độc lập.
- **Khẳng định chi tiết nội bộ:** kiểm tra phương thức private, số lần gọi helper hoặc cấu trúc collection không thuộc hợp đồng. Hãy xác nhận kết quả bên ngoài.
- **Bỏ qua thời gian và tính đồng thời:** dùng thời gian hệ thống hoặc giả định hai thao tác không thể xảy ra cùng lúc. Hãy xác định mốc thời gian, thứ tự và quy tắc cạnh tranh khi chúng có ý nghĩa.
- **Để tiêu chí chấp nhận không thể quyết định:** dùng từ “nhanh”, “đẹp”, “thân thiện” mà không có cách đo hoặc ví dụ. Hãy xác định tiêu chuẩn quan sát được ở lớp phù hợp.

## 11. Checklist trước khi viết test đầu tiên

Trước khi bắt đầu vòng Red–Green–Refactor, hãy xác nhận:

- [ ] Tác nhân và hành động kích hoạt đã được xác định.
- [ ] Dữ liệu đầu vào và trạng thái ban đầu đã rõ.
- [ ] Các thuật ngữ mơ hồ và quy tắc nghiệp vụ quan trọng đã được làm rõ.
- [ ] Kết quả thành công có thể quan sát qua một ranh giới cụ thể.
- [ ] Hành vi khi quyền, dữ liệu hoặc trạng thái không hợp lệ đã được mô tả.
- [ ] Các giá trị biên, phân vùng và chuyển trạng thái đáng kiểm tra đã được chọn.
- [ ] Tác động lên phụ thuộc bên ngoài và cách kiểm tra chúng đã được xác định.
- [ ] Mỗi ví dụ có bối cảnh, hành động và kết quả mong đợi rõ ràng.
- [ ] Tên test diễn tả hành vi thay vì chi tiết triển khai.
- [ ] Kỳ vọng của test bắt nguồn từ yêu cầu đã thống nhất.

Khi những điều này rõ ràng, viết test đầu tiên và chạy nó để nhận tín hiệu Red. Hãy để ví dụ dẫn dắt phần mã tối thiểu cần thiết, rồi tái cấu trúc trong khi vẫn giữ các hành vi đã xác nhận. Phân tích yêu cầu tốt làm cho kiểm thử có ý nghĩa với cả người làm nghiệp vụ lẫn lập trình viên, đồng thời giúp TDD tạo ra phản hồi nhanh và đáng tin cậy trong suốt quá trình thay đổi phần mềm.
