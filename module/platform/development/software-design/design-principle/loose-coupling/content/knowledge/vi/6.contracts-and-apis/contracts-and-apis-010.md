# Thiết kế thay đổi bổ sung mà vẫn giữ hành vi đã cam kết

Một API hoặc hợp đồng cộng tác tốt cần cho phép hệ thống phát triển mà không buộc mọi bên sử dụng phải thay đổi cùng lúc. Khi bổ sung khả năng mới, nhà cung cấp nên giữ nguyên ý nghĩa của những thao tác, dữ liệu và kết quả đã cam kết. Bên sử dụng cũ tiếp tục hoạt động theo cách họ đã dựa vào; bên sử dụng mới có thể chọn dùng khả năng bổ sung.

Đây là **tương thích ngược** (*backward compatibility*) ở góc nhìn của bên sử dụng hiện tại. Một thay đổi được xem là tương thích khi những yêu cầu hợp lệ trước đây vẫn được chấp nhận và hành vi mà hợp đồng đã hứa vẫn được giữ. Chỉ thêm một trường, một tham số hoặc một phương thức chưa chắc đã tương thích: điều đó còn phụ thuộc vào cách client phân tích dữ liệu, cách triển khai interface và những cam kết hành vi đang tồn tại.

Trong thiết kế liên kết lỏng, hợp đồng là ranh giới giúp các thành phần thay đổi độc lập. Vì vậy, mở rộng hợp đồng cần có chủ đích: thêm lựa chọn mới theo cách tùy chọn, xác định giá trị mặc định, giữ nguyên ý nghĩa cũ, kiểm thử các bên sử dụng và có lộ trình riêng cho thay đổi phá vỡ tương thích.

## 1. Hợp đồng cam kết điều gì?

Hợp đồng API không chỉ là danh sách tên phương thức hoặc cấu trúc JSON. Nó mô tả những gì bên cung cấp cam kết với bên sử dụng, bao gồm:

- **Thao tác:** tên, mục đích, đầu vào và kết quả của từng thao tác.
- **Quy tắc dữ liệu:** kiểu, đơn vị, miền giá trị, trường bắt buộc và trường tùy chọn.
- **Hành vi:** điều kiện thành công, điều kiện từ chối, tác động phụ và trạng thái sau thao tác.
- **Lỗi:** loại lỗi, mã lỗi hoặc cách biểu diễn lỗi mà bên gọi có thể xử lý.
- **Quy tắc cộng tác:** thứ tự xử lý, tính lặp an toàn (*idempotency*), quyền truy cập và giới hạn sử dụng nếu chúng là một phần cam kết.
- **Ý nghĩa nghiệp vụ:** điều mà kết quả biểu thị, chẳng hạn tổng tiền đã gồm thuế hay chưa, thời điểm giao hàng dự kiến hay thời điểm giao hàng được bảo đảm.

Một thay đổi có thể giữ nguyên cấu trúc nhưng vẫn phá vỡ hợp đồng về hành vi. Ví dụ, API vẫn nhận `quantity` là số nguyên nhưng bắt đầu từ chối giá trị hợp lệ trước đây, thay đổi cách làm tròn giá hoặc diễn giải lại đơn vị tiền tệ. Ngược lại, cấu trúc có thể được mở rộng mà hành vi cũ vẫn được giữ nếu phần mới là tùy chọn và có quy tắc mặc định rõ ràng.

Có thể phân biệt bốn khía cạnh tương thích:

| Khía cạnh | Câu hỏi cần kiểm tra |
|---|---|
| Tương thích nguồn (*source compatibility*) | Mã nguồn của client có còn biên dịch khi dùng phiên bản hợp đồng mới không? |
| Tương thích nhị phân (*binary compatibility*) | Chương trình đã biên dịch có còn liên kết và chạy với thư viện mới không? |
| Tương thích giao thức/dữ liệu (*wire compatibility*) | Hai bên có còn trao đổi và phân tích được thông điệp qua mạng hoặc tệp không? |
| Tương thích hành vi (*behavioral compatibility*) | Client có còn nhận được kết quả và tác động mà hợp đồng trước đó cam kết không? |

Một thay đổi có thể tương thích ở khía cạnh này nhưng không tương thích ở khía cạnh khác. Đánh giá phải dựa vào loại client, giao thức và cách sử dụng thực tế.

## 2. Nguyên tắc mở rộng mà không đổi hành vi cũ

Khi bổ sung khả năng, hãy giữ những điều kiện sau:

1. **Giữ nguyên thao tác hiện có:** không đổi ý nghĩa của tham số, đơn vị, kết quả hoặc mã lỗi đã công bố.
2. **Ưu tiên phần bổ sung tùy chọn:** client cũ không phải gửi trường hoặc gọi thao tác mới.
3. **Đặt mặc định tương đương hành vi cũ:** khi client không chỉ định lựa chọn mới, hệ thống tiếp tục xử lý như trước.
4. **Không siết điều kiện cũ một cách âm thầm:** dữ liệu hợp lệ trước đây vẫn cần được chấp nhận, trừ khi có kế hoạch thay đổi hợp đồng rõ ràng.
5. **Không làm lộ chi tiết triển khai:** phần mở rộng diễn đạt khả năng nghiệp vụ mới, không yêu cầu client biết cấu trúc nội bộ.
6. **Kiểm tra cách client xử lý dữ liệu mới:** đặc biệt với response, enum, schema nghiêm ngặt và các thư viện phân tích tự động.

Sơ đồ thay đổi an toàn ở mức khái quát:

```mermaid
flowchart TD
    A[Hợp đồng hiện tại] --> B[Giữ nguyên hành vi đã cam kết]
    B --> C[Thêm khả năng tùy chọn]
    C --> D[Định nghĩa mặc định tương thích]
    D --> E[Kiểm thử client cũ và client mới]
    E --> F[Triển khai mở rộng]
    F --> G[Theo dõi và duy trì hợp đồng]
```

Mặc định tương thích là điểm quan trọng. Nếu một trường mới không được gửi, bên cung cấp phải biết chính xác sẽ xử lý thế nào. Không nên để mỗi implementation tự suy đoán hoặc dùng một giá trị mặc định làm thay đổi kết quả cũ.

## 3. Ví dụ: bổ sung tùy chọn gói quà cho API đặt hàng

Giả sử API tạo đơn hàng hiện tại nhận yêu cầu:

```http
POST /v1/orders
Content-Type: application/json

{
  "sku": "BOOK-01",
  "quantity": 2
}
```

Hợp đồng hiện tại quy định hệ thống tạo đơn hàng thông thường, không có dịch vụ gói quà. Nhiều ứng dụng đang gọi API với đúng hai trường này.

Một yêu cầu mới muốn hỗ trợ gói quà. Có thể mở rộng request bằng trường tùy chọn `giftWrap`:

```json
{
  "sku": "BOOK-01",
  "quantity": 2,
  "giftWrap": true
}
```

Quy tắc tương thích cần được xác định rõ:

| Trường hợp | Hành vi |
|---|---|
| Client cũ không gửi `giftWrap` | Mặc định `false`; tạo đơn như trước |
| Client mới gửi `giftWrap: false` | Tạo đơn không gói quà |
| Client mới gửi `giftWrap: true` | Bổ sung dịch vụ gói quà theo quy tắc mới |
| Client gửi giá trị không hợp lệ | Trả lỗi theo quy tắc validation đã công bố |

Ví dụ xử lý ở tầng ứng dụng:

```java
record CreateOrderRequest(
        String sku,
        int quantity,
        Boolean giftWrap) {
}

class OrderApplicationService {
    Order create(CreateOrderRequest request) {
        boolean shouldGiftWrap =
                Boolean.TRUE.equals(request.giftWrap());

        Order order = Order.create(
                request.sku(),
                request.quantity());

        if (shouldGiftWrap) {
            order.addGiftWrap();
        }

        return order;
    }
}
```

Ở ví dụ này, `null` được xem như không yêu cầu gói quà để tương thích với client cũ. Trong hệ thống thực tế, nên chuẩn hóa giá trị mặc định tại ranh giới nhận request, sau đó truyền một kiểu nội bộ rõ ràng như `boolean` hoặc một lựa chọn có tên. Nếu trường bị thiếu và trường được gửi với `null` có ý nghĩa khác nhau, hợp đồng phải quy định riêng hai trường hợp đó.

Điều quan trọng là request cũ vẫn tạo đơn theo hành vi đã cam kết. Phần mới chỉ được kích hoạt khi client chủ động yêu cầu. Không nên thay mặc định thành `true`, vì điều đó sẽ làm thay đổi hành vi của tất cả client chưa cập nhật.

## 4. Bổ sung response cần xem xét khả năng phân tích của client

Nhà cung cấp có thể muốn trả thêm thông tin như phí gói quà hoặc trạng thái gói quà. Một response mới có thể là:

```json
{
  "orderId": "ORD-1001",
  "status": "CREATED",
  "total": 25.00,
  "giftWrap": {
    "enabled": true,
    "fee": 3.00
  }
}
```

Về mặt nghiệp vụ, các trường mới có thể chỉ bổ sung thông tin. Tuy nhiên, thêm trường vào response không phải lúc nào cũng tương thích. Một client linh hoạt thường bỏ qua trường không biết; client dùng schema nghiêm ngặt hoặc ánh xạ JSON yêu cầu chính xác các trường có thể từ chối response mới.

Trước khi thêm trường response, hãy xác định:

- Client có bỏ qua thuộc tính chưa biết hay không?
- Schema của client có cho phép thuộc tính bổ sung không?
- Có thư viện sinh mã nào kiểm tra cấu trúc response theo cách nghiêm ngặt không?
- Trường mới có làm thay đổi ý nghĩa hoặc cách tính của trường hiện có không?
- Trường mới có thể được cung cấp qua endpoint hoặc representation riêng nếu client cũ không chịu được thay đổi không?

Nếu hợp đồng yêu cầu client bỏ qua trường chưa biết, hãy ghi rõ yêu cầu đó và kiểm thử với client đại diện. Nếu không thể bảo đảm, có thể cung cấp một endpoint mới, một representation được chọn theo media type hoặc một phiên bản API riêng. Đừng mặc định rằng mọi thay đổi chỉ thêm thuộc tính đều an toàn.

## 5. Những thay đổi bổ sung thường an toàn và những thay đổi dễ phá vỡ tương thích

Không có danh sách nào đúng cho mọi công nghệ. Bảng sau là hướng dẫn đánh giá; cần đối chiếu với giao thức, công cụ sinh mã và cách client thực sự sử dụng hợp đồng.

| Thay đổi | Mức độ rủi ro thường gặp | Điều kiện cần kiểm tra |
|---|---|---|
| Thêm endpoint hoặc thao tác độc lập | Thường thấp | Không đổi luồng hiện tại; quyền và lỗi được định nghĩa rõ |
| Thêm trường request tùy chọn | Thường thấp đến trung bình | Client cũ được chấp nhận; mặc định giữ hành vi cũ |
| Thêm trường response | Trung bình | Client có chấp nhận thuộc tính chưa biết không |
| Thêm giá trị enum | Trung bình đến cao | Client có xử lý giá trị chưa biết hay dùng nhánh exhaustive |
| Thêm tham số bắt buộc | Cao | Client cũ không gửi được tham số mới |
| Đổi kiểu, đơn vị hoặc ý nghĩa trường | Cao | Client có thể phân tích sai hoặc tính sai |
| Đổi mã lỗi hoặc điều kiện lỗi | Cao | Luồng xử lý lỗi của client có thể không còn đúng |
| Đổi mặc định hoặc thứ tự kết quả | Cao | Hành vi quan sát được của client thay đổi |
| Xóa hoặc đổi tên trường/phương thức | Cao | Mã hoặc dữ liệu hiện tại có thể không còn dùng được |
| Siết validation với dữ liệu từng hợp lệ | Cao | Yêu cầu cũ có thể bị từ chối |

Một trường mới có thể phá vỡ tương thích nếu client dùng kiểu enum đóng và giả định chỉ có một tập giá trị cố định. Ví dụ, client xử lý `CREATED` và `CANCELLED` bằng một switch exhaustive có thể lỗi khi server thêm `ON_HOLD`. Hợp đồng cần hướng dẫn client xử lý giá trị chưa biết bằng nhánh dự phòng phù hợp.

Tương tự, thêm một tham số tùy chọn về mặt cú pháp vẫn có thể thay đổi hành vi nếu mặc định mới làm kết quả khác trước. Cần đánh giá ý nghĩa, không chỉ đếm số trường được thêm.

## 6. Mở rộng interface và thư viện dùng chung

Với API trong cùng tiến trình, việc thêm phương thức vào interface cũng cần cẩn trọng. Những lớp đang triển khai interface có thể không có phương thức mới, khiến mã nguồn không biên dịch hoặc phát sinh lỗi liên kết tùy ngôn ngữ và phiên bản nền tảng.

Ví dụ, interface hiện tại:

```java
interface NotificationSender {
    void send(String recipient, String message);
}
```

Nếu thêm trực tiếp một phương thức trừu tượng:

```java
interface NotificationSender {
    void send(String recipient, String message);
    void sendWithPriority(String recipient, String message, int priority);
}
```

Mọi implementation hiện có phải cung cấp phương thức mới. Đây có thể là thay đổi phá vỡ tương thích nguồn.

Một lựa chọn trong Java là dùng phương thức mặc định khi có hành vi mặc định hợp lý:

```java
interface NotificationSender {
    void send(String recipient, String message);

    default void sendWithPriority(
            String recipient,
            String message,
            int priority) {
        send(recipient, message);
    }
}
```

Implementation cũ vẫn có thể hoạt động với hành vi gửi thông thường. Implementation mới có thể ghi đè phương thức để hỗ trợ ưu tiên thực sự. Tuy nhiên, chỉ nên dùng default method khi hành vi mặc định có ý nghĩa và đáp ứng hợp đồng. Nếu ưu tiên cao là yêu cầu bắt buộc mà implementation cũ không thể đáp ứng, việc âm thầm gửi như bình thường có thể tạo ra kết quả sai. Khi đó cần một abstraction hoặc capability riêng, hay một thay đổi phiên bản có chủ đích.

Đối với thư viện công khai, hãy xem xét cả tương thích nguồn, nhị phân và hành vi. Kiểm tra tài liệu nền tảng và quy tắc của ngôn ngữ đang dùng trước khi quyết định cách mở rộng interface.

## 7. Mở rộng schema của message và event

Hợp đồng dữ liệu còn xuất hiện trong message queue, event và dữ liệu được lưu để xử lý sau này. Producer và consumer có thể được triển khai, phát hành ở các thời điểm khác nhau; vì vậy schema cần hỗ trợ quá trình nâng cấp không đồng bộ.

Ví dụ, event `OrderCreated` ban đầu có:

```json
{
  "eventType": "OrderCreated",
  "orderId": "ORD-1001",
  "total": 25.00
}
```

Có thể bổ sung trường tùy chọn `salesChannel`:

```json
{
  "eventType": "OrderCreated",
  "orderId": "ORD-1001",
  "total": 25.00,
  "salesChannel": "MOBILE"
}
```

Để consumer cũ tiếp tục hoạt động, producer cần bảo đảm message mới vẫn có các trường cũ với cùng ý nghĩa; consumer cũ cần bỏ qua trường chưa biết nếu giao thức và schema cho phép. Consumer mới cũng cần xử lý message cũ chưa có `salesChannel`, ví dụ coi là `UNKNOWN` hoặc một giá trị mặc định được quy định rõ.

Khi tiến hóa schema, cần đặc biệt lưu ý:

- Không đổi ý nghĩa hoặc đơn vị của trường đang được sử dụng.
- Không tái sử dụng tên hoặc mã định danh trường đã bị loại bỏ nếu định dạng yêu cầu giữ lịch sử.
- Không giả định mọi consumer được nâng cấp đồng thời.
- Thiết kế consumer có thể xử lý trường vắng mặt và giá trị chưa biết.
- Kiểm tra message cũ còn được đọc sau khi producer và schema mới được triển khai.

Một schema có thể hợp lệ với producer mới nhưng vẫn không tương thích với consumer cũ. Vì vậy, kiểm thử phải xem xét cả hai hướng: dữ liệu mới đến consumer cũ và dữ liệu cũ đến consumer mới.

## 8. Contract test bảo vệ cam kết

Kiểm thử đơn vị của provider thường chưa đủ để chứng minh hợp đồng vẫn tương thích. Cần kiểm tra những điều bên sử dụng quan sát được.

Có thể tổ chức kiểm thử theo ba nhóm:

### Kiểm thử hành vi cũ

Gửi lại các request hợp lệ theo hợp đồng trước đó và xác minh:

- Request vẫn được chấp nhận.
- Kết quả cũ vẫn có cùng ý nghĩa.
- Mã lỗi và điều kiện lỗi đã cam kết không bị thay đổi.
- Các tác động nghiệp vụ vẫn được thực hiện như trước.

Ví dụ: request tạo đơn không có `giftWrap` vẫn tạo đơn không gói quà.

### Kiểm thử khả năng mới

Kiểm tra trường hợp client chủ động dùng phần mở rộng:

- Trường mới được phân tích và validation đúng.
- Hành vi mới chỉ xuất hiện khi được yêu cầu.
- Kết quả mới có ý nghĩa và lỗi được mô tả rõ.

Ví dụ: request có `giftWrap: true` tạo đơn có dịch vụ gói quà và tính phí theo quy tắc.

### Kiểm thử tương tác giữa provider và consumer

Consumer-driven contract test ghi nhận cách client sử dụng API và các kết quả mà client dựa vào. Provider chạy xác minh các kỳ vọng đó trước khi phát hành. Với message/event, kiểm thử thêm consumer cũ với message mới và consumer mới với message cũ.

Ví dụ minh họa kiểm thử mặc định:

```java
@Test
void oldRequestKeepsTheOriginalOrderBehavior() {
    CreateOrderRequest request =
            new CreateOrderRequest("BOOK-01", 2, null);

    Order order = applicationService.create(request);

    assertFalse(order.isGiftWrapped());
    assertEquals(2, order.quantity());
}
```

Test này kiểm tra điều quan trọng nhất của thay đổi bổ sung: request không có trường mới vẫn giữ hành vi cũ. Cần thêm test cho `giftWrap: true`, dữ liệu không hợp lệ và cách serialize response theo chính sách tương thích của client.

## 9. Triển khai theo thứ tự và quản lý vòng đời hợp đồng

Trong hệ thống có nhiều service, các thành phần thường không được phát hành cùng lúc. Thứ tự triển khai có thể quyết định liệu một thay đổi có an toàn hay không.

Một quy trình thường dùng cho phần mở rộng tương thích:

1. **Công bố hợp đồng mở rộng:** định nghĩa trường hoặc thao tác mới, mặc định, lỗi và cách xử lý trường chưa biết.
2. **Triển khai provider có khả năng tương thích:** provider chấp nhận cả request cũ lẫn request mới; hành vi cũ được giữ nguyên.
3. **Kiểm thử và phát hành provider:** xác minh contract test với các consumer đang hỗ trợ.
4. **Nâng cấp consumer:** consumer mới có thể bắt đầu sử dụng khả năng bổ sung.
5. **Theo dõi sử dụng và lỗi:** quan sát request cũ, request mới và lỗi phân tích dữ liệu ở các bên liên quan.
6. **Đánh dấu phần cũ cần ngừng dùng nếu có:** thông báo thời gian hỗ trợ, phương án thay thế và cách di chuyển.
7. **Chỉ loại bỏ sau lộ trình đã công bố:** bảo đảm các consumer có thời gian nâng cấp và có phiên bản hoặc kế hoạch chuyển đổi phù hợp.

Không phải thay đổi nào cũng cần tạo phiên bản API mới. Nếu phần mở rộng giữ được hợp đồng hiện tại, có thể tiếp tục trong cùng phiên bản. Nếu phải đổi ý nghĩa trường, xóa thao tác hoặc thay đổi hành vi mà client hiện tại đang dựa vào, hãy xem đó là thay đổi phá vỡ tương thích (*breaking change*). Khi ấy, cân nhắc phiên bản mới hoặc một lộ trình di chuyển rõ ràng.

Phiên bản mới không tự giải quyết vấn đề. Cần công bố thời gian hỗ trợ, tài liệu khác biệt, hướng dẫn chuyển đổi, cơ chế quan sát mức sử dụng và thời điểm ngừng phiên bản cũ. Nếu hai phiên bản chạy song song, phải xác định bên nào chịu trách nhiệm duy trì từng hợp đồng.

## 10. Những sai lầm thường gặp

- **Cho rằng cứ thêm trường là tương thích:** client phân tích nghiêm ngặt có thể từ chối response hoặc message có trường mới.
- **Thêm trường bắt buộc vào request cũ:** client chưa cập nhật không thể gửi dữ liệu mới.
- **Đổi mặc định mà không thông báo:** request cũ vẫn hợp lệ về cú pháp nhưng tạo kết quả khác.
- **Đổi ý nghĩa trường mà giữ nguyên tên:** client tiếp tục phân tích được dữ liệu nhưng hiểu sai nghiệp vụ.
- **Thêm giá trị enum mà không có hướng xử lý:** consumer có thể lỗi khi gặp giá trị chưa biết.
- **Thay đổi validation hoặc lỗi:** client không còn xử lý đúng các tình huống trước đây.
- **Triển khai consumer trước khi provider hỗ trợ:** client mới gửi trường mà server cũ chưa hiểu hoặc từ chối.
- **Xóa endpoint ngay sau khi công bố thay thế:** các consumer chưa di chuyển bị gián đoạn.
- **Chỉ kiểm thử implementation mới:** không xác minh request cũ, client cũ hoặc message đã lưu từ trước.

## 11. Quy trình đánh giá một thay đổi hợp đồng

Trước khi mở rộng API hoặc interface, hãy đi qua các câu hỏi sau:

1. **Xác định cam kết hiện tại:** những request, response, lỗi và tác động nào đã được client sử dụng?
2. **Mô tả phần bổ sung:** khả năng mới giải quyết nhu cầu gì và được biểu diễn ở đâu?
3. **Định nghĩa tính tùy chọn:** client cũ có thể bỏ qua phần mới không? Giá trị mặc định có giữ hành vi cũ không?
4. **Đánh giá mọi chiều tương thích:** nguồn, nhị phân, dữ liệu truyền và hành vi có bị ảnh hưởng không?
5. **Kiểm tra client thực tế:** client có bỏ qua trường mới, xử lý enum chưa biết và chấp nhận schema mở rộng không?
6. **Xác minh hợp đồng:** viết contract test cho cả cách dùng cũ và mới.
7. **Lập thứ tự triển khai:** bảo đảm provider và consumer có thể nâng cấp theo từng bước.
8. **Định nghĩa lộ trình nếu phá vỡ tương thích:** phiên bản, thời gian hỗ trợ, hướng di chuyển và thời điểm ngừng hợp đồng cũ.

## 12. Checklist duy trì tương thích

- [ ] Request cũ vẫn hợp lệ và được xử lý theo cùng ý nghĩa.
- [ ] Trường mới là tùy chọn khi cần tương thích với client cũ.
- [ ] Mặc định của phần mở rộng giữ nguyên hành vi đã cam kết.
- [ ] Response hoặc message mới được kiểm tra với parser và schema của client cũ.
- [ ] Client có cách xử lý giá trị enum hoặc trường chưa biết.
- [ ] Không đổi âm thầm kiểu dữ liệu, đơn vị, validation, mã lỗi hoặc thứ tự kết quả.
- [ ] Contract test bao gồm cả request cũ và cách dùng mới.
- [ ] Thứ tự triển khai provider/consumer đã được xác định.
- [ ] Thay đổi phá vỡ tương thích có phiên bản hoặc lộ trình di chuyển được công bố.
- [ ] Phần hợp đồng cũ chỉ bị loại bỏ sau khi hoàn thành thời gian hỗ trợ đã cam kết.

Thiết kế thay đổi bổ sung mà vẫn giữ hành vi đã cam kết giúp các thành phần phát triển theo nhịp độ riêng. Khi giữ nguyên ý nghĩa của hợp đồng cũ, thêm khả năng mới theo cách tùy chọn, xác định mặc định và kiểm thử cả provider lẫn consumer, hệ thống giảm được phụ thuộc thời điểm triển khai. Đây là một cách thực tế để duy trì liên kết lỏng trong khi API và yêu cầu nghiệp vụ tiếp tục mở rộng.

