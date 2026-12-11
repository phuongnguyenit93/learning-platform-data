# Đánh đổi giữa giảm phụ thuộc cấu trúc với chi phí ánh xạ và sao chép

Tách dữ liệu nội bộ khỏi dữ liệu đi qua ranh giới giúp một thành phần ít phụ thuộc vào cấu trúc của thành phần khác. Ví dụ, thay vì truyền entity `Order` có nhiều quan hệ cho dịch vụ gửi thông báo, ứng dụng có thể tạo một DTO chỉ chứa mã đơn, tên người nhận và tổng tiền. Khi mô hình lưu trữ thay đổi, dịch vụ thông báo vẫn có thể giữ nguyên hợp đồng.

Tuy nhiên, mỗi ranh giới dữ liệu riêng có thể phát sinh chi phí: phải viết và duy trì mapper, tạo thêm object, sao chép dữ liệu, kiểm soát phiên bản, đồng bộ snapshot và xử lý lỗi chuyển đổi. Nếu tạo DTO cho mọi lời gọi hoặc sao chép sâu toàn bộ object graph, hệ thống có thể trở nên phức tạp và tốn tài nguyên hơn mức lợi ích nhận được.

Thiết kế liên kết lỏng đòi hỏi cân bằng giữa **chi phí phụ thuộc cấu trúc** và **chi phí tạo, ánh xạ, sao chép dữ liệu**. Sau bài học này, bạn có thể:

- Giải thích lợi ích và chi phí của việc tạo DTO hoặc mô hình dữ liệu riêng ở ranh giới.
- Phân biệt ánh xạ, tham chiếu dùng chung, sao chép nông và sao chép sâu.
- Đánh giá tác động về hiệu năng, bộ nhớ, tính nhất quán và công sức bảo trì.
- Chọn nơi ánh xạ và mức độ tách dữ liệu phù hợp với nhu cầu cộng tác.
- Quyết định khi nào nên giữ một kiểu dữ liệu chung và khi nào nên tạo hợp đồng riêng.

## 1. Hai loại chi phí cần cân bằng

Giả sử `OrderService` lưu và quản lý đơn hàng. Dịch vụ gửi email chỉ cần một phần dữ liệu để tạo thông báo. Nếu nó nhận trực tiếp entity `Order`, nó phụ thuộc vào kiểu, quan hệ và cách truy cập của mô hình đơn hàng. Đây là chi phí phụ thuộc cấu trúc: thay đổi trong mô hình nguồn có thể kéo theo thay đổi ở bên nhận.

Nếu tạo `OrderEmailData` riêng, dịch vụ email chỉ phụ thuộc vào hợp đồng nhỏ. Nhưng ứng dụng phải chuyển dữ liệu từ `Order` sang `OrderEmailData`. Khi có nhiều ranh giới hoặc nhiều biến thể thông báo, số mapper và DTO cần quản lý có thể tăng.

```mermaid
flowchart LR
    subgraph A[Truyền entity trực tiếp]
        OrderA[Order entity] --> EmailA[EmailService]
    end
    subgraph B[Tách hợp đồng dữ liệu]
        OrderB[Order entity] --> Mapper[Mapper]
        Mapper --> DTO[OrderEmailData]
        DTO --> EmailB[EmailService]
    end
```

| Cách làm | Lợi ích | Chi phí/rủi ro |
|---|---|---|
| Truyền entity trực tiếp | Ít mã ánh xạ; không cần tạo bản sao dữ liệu | Bên nhận phụ thuộc vào kiểu và quan hệ của entity; có thể lộ chi tiết lưu trữ |
| Tạo DTO tại ranh giới | Hợp đồng hẹp; bên nhận độc lập hơn với mô hình nguồn | Cần định nghĩa DTO, mapper và kiểm thử chuyển đổi |
| Sao chép sâu object graph | Bên nhận có thể có bản dữ liệu độc lập | Tốn CPU/bộ nhớ; dễ sao chép thừa và tạo snapshot không nhất quán |
| Dùng chung một kiểu dữ liệu ổn định | Giảm số kiểu và mapper | Nếu kiểu phát triển vì nhiều mục đích, các bên có thể bị ràng buộc vào nhau |

Không có lựa chọn luôn đúng. Quyết định cần dựa trên mức độ biến động của cấu trúc, số bên sử dụng, yêu cầu hiệu năng, quyền sở hữu dữ liệu và giá trị thực tế của ranh giới.

## 2. Chi phí phụ thuộc cấu trúc xuất hiện ở đâu?

Khi một module nhận entity hoặc cấu trúc nội bộ của module khác, nó có thể phụ thuộc vào:

- Tên lớp, trường, kiểu dữ liệu và quan hệ giữa các object.
- Cách biểu diễn trạng thái, enum, khóa định danh hoặc giá trị null.
- Cấu trúc ORM, lazy loading, proxy và vòng đời session.
- Cách tổ chức collection, thứ tự phần tử hoặc khóa trong map.
- Các quy tắc nội bộ mà bên nhận suy ra từ cách dữ liệu được lưu.

Ví dụ, nếu `EmailService` gọi `order.customer().profile().email()` và `order.lines().stream()`, nó đã biết cấu trúc object graph của đơn hàng. Khi `CustomerProfile` được tách thành một thành phần khác hoặc `OrderLine` được tải theo cách mới, dịch vụ email có thể bị ảnh hưởng dù nhu cầu gửi thông báo không đổi.

Phụ thuộc cấu trúc có thể khiến thay đổi nội bộ lan ra ngoài, làm kiểm thử cần dựng nhiều object, và khiến một module phải biên dịch hoặc triển khai cùng các module khác. Với API giữa các dịch vụ, schema dùng chung còn có thể khiến thay đổi phiên bản lan qua nhiều consumer.

## 3. Chi phí ánh xạ và sao chép dữ liệu

Khi tạo hợp đồng riêng, ứng dụng phải quyết định cách chuyển dữ liệu. Chi phí có thể gồm:

### 3.1. Chi phí thiết kế và duy trì mapper

Mapper cần biết trường nào được lấy từ mô hình nguồn, trường nào được đổi tên hoặc chuyển kiểu, cách xử lý giá trị thiếu và quy tắc chuyển đổi. Khi nguồn hoặc đích thay đổi, mapper và kiểm thử có thể phải cập nhật.

Nếu cùng một ánh xạ được lặp lại ở nhiều nơi, các caller có thể tạo ra kết quả khác nhau. Ngược lại, một mapper dùng chung quá rộng có thể gom nhiều use case có ngữ nghĩa khác nhau vào cùng một cấu trúc khó thay đổi.

### 3.2. Chi phí CPU và bộ nhớ

Tạo DTO hoặc bản sao có thể cần cấp phát object, duyệt collection, chuyển đổi kiểu, định dạng ngày/tiền và sao chép chuỗi hoặc dữ liệu nhị phân. Với payload nhỏ, chi phí thường không đáng kể. Với object graph lớn, dữ liệu nhiều dòng hoặc luồng xử lý có tần suất cao, chi phí có thể đáng kể.

### 3.3. Chi phí truyền và tuần tự hóa

Ở ranh giới tiến trình hoặc mạng, DTO thường được tuần tự hóa thành JSON, Protobuf hoặc định dạng khác. Payload lớn làm tăng băng thông, độ trễ và chi phí parse. Một DTO tối thiểu có thể giảm các chi phí này, nhưng việc tạo nhiều cấu trúc trung gian cũng có thể tăng số lần chuyển đổi.

### 3.4. Chi phí đồng bộ và quản lý phiên bản

Nếu một dữ liệu được sao chép vào nhiều model, cache hoặc hệ thống, cần xác định nguồn sự thật, thời điểm cập nhật và cách xử lý bản sao cũ. Nếu DTO được công bố qua API, việc thay đổi schema có thể cần tương thích ngược hoặc versioning.

### 3.5. Chi phí nhận thức và bảo trì

Mỗi DTO, mapper và abstraction mới là một khái niệm mà người phát triển phải hiểu. Khi có nhiều kiểu gần giống nhau nhưng không rõ khác biệt về mục đích, việc tìm đúng kiểu và lần theo luồng dữ liệu có thể khó hơn.

## 4. Ánh xạ không đồng nghĩa với sao chép sâu

Các khái niệm này thường bị nhầm lẫn:

| Cách xử lý | Ý nghĩa | Hệ quả |
|---|---|---|
| Ánh xạ (mapping) | Chuyển đổi dữ liệu từ một mô hình sang mô hình khác theo hợp đồng | Có thể tạo object mới hoặc tái sử dụng giá trị bất biến; không nhất thiết sao chép toàn bộ dữ liệu |
| Tham chiếu dùng chung | Hai biến cùng trỏ tới một object | Không cấp phát bản sao; thay đổi object có thể được cả hai bên nhìn thấy |
| Sao chép nông (shallow copy) | Tạo object mới nhưng các trường tham chiếu vẫn trỏ tới object con cũ | Tách object ngoài, nhưng không tách hoàn toàn trạng thái lồng nhau |
| Sao chép sâu (deep copy) | Sao chép cả object graph theo một quy tắc xác định | Tạo trạng thái độc lập hơn, nhưng tốn tài nguyên và cần xử lý vòng tham chiếu/identity |

Ví dụ sao chép nông:

```java
class OrderSnapshot {
    private final String orderNumber;
    private final List<OrderLine> lines;

    OrderSnapshot(Order order) {
        this.orderNumber = order.number();
        this.lines = new ArrayList<>(order.lines());
    }
}
```

Danh sách `lines` mới được tạo, nhưng các phần tử `OrderLine` vẫn có thể là object dùng chung với entity nguồn. Nếu một bên sửa một `OrderLine` mutable, bên kia có thể nhìn thấy thay đổi đó. Đây chưa phải bản sao sâu.

Nếu `OrderLine` và các giá trị bên trong là bất biến, chia sẻ tham chiếu có thể an toàn và hiệu quả. Vì vậy, không nên sao chép sâu theo mặc định. Hãy xác định quyền sở hữu và khả năng thay đổi của dữ liệu trước khi chọn cách copy.

## 5. Ví dụ: tạo DTO cho thông báo đơn hàng

Giả sử `Order` có nhiều thông tin, còn email xác nhận chỉ cần mã đơn, tên khách hàng và tổng tiền. Một DTO nhỏ có thể là:

```java
record OrderConfirmationData(
    String orderNumber,
    String customerName,
    Money total
) {}
```

Mapper chuyển dữ liệu từ mô hình nguồn:

```java
final class OrderConfirmationMapper {
    OrderConfirmationData toData(Order order) {
        return new OrderConfirmationData(
            order.number(),
            order.customer().displayName(),
            order.total()
        );
    }
}
```

Dịch vụ thông báo chỉ phụ thuộc vào DTO:

```java
final class OrderEmailService {
    void sendConfirmation(OrderConfirmationData data) {
        // Tạo email từ orderNumber, customerName và total.
    }
}
```

Khi thêm trường `fraudReviewStatus` hoặc thay cách lưu địa chỉ khách hàng, `OrderEmailService` không cần biết. Mapper chỉ cần thay đổi nếu dữ liệu mà email thực sự cần bị ảnh hưởng.

Đổi lại, ứng dụng có thêm kiểu `OrderConfirmationData` và `OrderConfirmationMapper`. Với một use case quan trọng, ranh giới này có thể đáng giá vì nó làm rõ hợp đồng và giảm phụ thuộc. Với một hàm nội bộ rất nhỏ, cấu trúc ổn định và chỉ có một caller, việc tạo thêm DTO riêng có thể không đem lại lợi ích đủ lớn.

## 6. Đặt ánh xạ ở đúng ranh giới

Vị trí ánh xạ ảnh hưởng đến quyền sở hữu và mức độ coupling. Một số lựa chọn thường gặp:

| Vị trí | Khi phù hợp | Điều cần chú ý |
|---|---|---|
| Trong use case/caller | Caller hiểu cả mô hình nguồn và nhu cầu đích | Tránh lặp cùng logic ở nhiều caller |
| Mapper thuộc module tích hợp | Chuyển đổi giữa API/SDK bên ngoài và mô hình ứng dụng | Không để kiểu riêng của SDK lọt qua hợp đồng nội bộ |
| Query service/projection | Cần tổng hợp dữ liệu từ nhiều bảng hoặc nguồn cho một mục đích đọc | Đảm bảo ý nghĩa và thời điểm của snapshot |
| Factory của DTO/value object | Việc tạo dữ liệu có quy tắc xác thực hoặc chuyển đổi rõ ràng | Không biến factory thành nơi chứa toàn bộ nghiệp vụ |

Không nên đặt mapper trong module sở hữu entity nếu điều đó khiến module ấy phải biết mọi nhu cầu trình bày của các consumer. Ngược lại, nếu caller phải lặp lại nhiều lần việc đọc sâu và chuyển đổi cùng một cấu trúc, hãy gom mapping vào một nơi có quyền sở hữu phù hợp.

## 7. Khi nào chi phí tách dữ liệu đáng giá?

Tạo hợp đồng dữ liệu riêng thường có lợi khi:

- Bên nhận thuộc module hoặc nhóm khác và cần thay đổi độc lập.
- Mô hình nguồn biến động thường xuyên vì nhiều lý do khác nhau.
- Entity chứa quan hệ ORM, trạng thái nội bộ hoặc dữ liệu nhạy cảm không cần truyền.
- API hoặc event được dùng bởi nhiều consumer, cần schema ổn định và có quản lý phiên bản.
- Dữ liệu truyền qua mạng hoặc qua tiến trình, nên payload nhỏ có giá trị về độ trễ và băng thông.
- Bên nhận chỉ cần một projection hoặc snapshot có ý nghĩa riêng.
- Cần thay thế implementation hoặc kiểm thử độc lập qua hợp đồng.

Trong những trường hợp này, chi phí DTO và mapper là khoản đầu tư để giảm phạm vi thay đổi, giới hạn dữ liệu và làm rõ quyền sở hữu.

## 8. Khi nào nên giữ kiểu dữ liệu chung?

Giữ kiểu chung có thể hợp lý khi:

- Các thành phần nằm trong cùng một ranh giới module và cùng sở hữu khái niệm đó.
- Kiểu dữ liệu nhỏ, ổn định và có ngữ nghĩa chung thực sự.
- Dữ liệu chủ yếu là value object bất biến, không để lộ trạng thái mutable.
- Việc tạo DTO riêng chỉ lặp lại cấu trúc mà không cô lập được lý do thay đổi nào.
- Đo đạc cho thấy chi phí ánh xạ/cấp phát đáng kể và không có lợi ích rõ ràng về bảo trì hoặc an toàn.

Ví dụ, `Money`, `Currency`, `OrderId` hoặc `EmailAddress` có thể được dùng chung nếu chúng là khái niệm ổn định, có quy tắc thống nhất trong miền nghiệp vụ. Không cần tạo `MoneyForEmail`, `MoneyForReport` và `MoneyForBilling` chỉ vì các use case khác nhau, nếu ngữ nghĩa của giá trị thực sự giống nhau.

Tuy nhiên, hai kiểu có cùng trường không nhất thiết có cùng hợp đồng. `Money` dùng để tính toán nghiệp vụ có thể khác với `MoneyDisplay` đã định dạng cho giao diện. Hãy chia sẻ khi ngữ nghĩa và quyền sở hữu tương thích, không chỉ vì cấu trúc trông giống nhau.

## 9. Sao chép dữ liệu và tính nhất quán

Tạo bản sao dữ liệu có thể tạo snapshot ổn định cho một thao tác, nhưng cũng tạo nguy cơ bản sao lỗi thời. Giả sử một đơn hàng được xác nhận và một DTO chứa `orderNumber`, `total` cùng `customerName` được gửi vào hàng đợi. Nếu tổng tiền thay đổi sau đó, consumer vẫn nhận snapshot của thời điểm tạo thông điệp.

Đây có thể là hành vi đúng nếu sự kiện mang ý nghĩa “đơn hàng đã được xác nhận với tổng tiền tại thời điểm đó”. Nhưng nếu consumer cần trạng thái mới nhất, snapshot có thể không phù hợp và nó cần truy vấn nguồn dữ liệu hoặc nhận một sự kiện cập nhật tiếp theo.

Trước khi sao chép, hãy xác định:

- Snapshot đại diện cho trạng thái tại thời điểm nào?
- Nó có cần bất biến sau khi tạo không?
- Nguồn dữ liệu nào là nguồn sự thật?
- Bản sao được lưu bao lâu và khi nào hết hiệu lực?
- Có cần cập nhật đồng bộ, phát sự kiện hoặc cơ chế làm mới không?

Không nên duy trì nhiều bản sao mutable của cùng một trạng thái mà không có quy tắc đồng bộ. Điều đó tạo ra nhiều nguồn sự thật và làm tăng coupling theo cách khác: các module phải biết khi nào bản sao của nhau cần được cập nhật.

## 10. Đánh giá chi phí hiệu năng thay vì phỏng đoán

Không nên giả định DTO luôn chậm hoặc luôn nhanh hơn entity. Kết quả phụ thuộc vào kích thước dữ liệu, số lần ánh xạ, số lượng object cấp phát, framework serialization, truy cập cơ sở dữ liệu và tần suất gọi.

Khi hiệu năng là mối quan tâm, có thể đo:

- Thời gian thực hiện mapper với dữ liệu đại diện.
- Số lượng object được cấp phát và áp lực lên garbage collector.
- Kích thước payload trước và sau khi thu hẹp.
- Thời gian truy vấn nếu projection cho phép chỉ lấy các cột cần thiết.
- Độ trễ tổng thể của luồng, bao gồm serialization và truyền mạng.

Một DTO nhỏ có thể làm giảm chi phí đáng kể nếu tránh tải cả object graph ORM hoặc truyền nhiều trường qua mạng. Nhưng nếu mỗi bước nội bộ tạo nhiều object trung gian rồi lại sao chép sâu, tổng chi phí có thể tăng. Hãy đo trong bối cảnh thực tế và tối ưu điểm nghẽn có bằng chứng.

## 11. Tránh hai thái cực trong thiết kế dữ liệu

| Thái cực | Hệ quả | Hướng cân bằng |
|---|---|---|
| Dùng chung entity cho mọi module | Coupling vào schema, quan hệ và thay đổi nội bộ | Tạo DTO ở ranh giới thực sự độc lập |
| Tạo DTO cho mọi phương thức | Quá nhiều kiểu, mapper và chuyển đổi | Chia sẻ kiểu ổn định có cùng ngữ nghĩa |
| Sao chép sâu toàn bộ object graph | Tốn CPU/bộ nhớ, xử lý vòng tham chiếu và identity phức tạp | Chỉ sao chép trường cần thiết; dùng value object bất biến khi phù hợp |
| Dùng chung DTO tổng quát quá rộng | Mọi consumer phụ thuộc vào một schema lớn | DTO theo use case hoặc hợp đồng có mục đích |
| Dùng chung object mutable | Thay đổi ở một nơi ảnh hưởng nơi khác | Xác định rõ quyền sở hữu; ưu tiên dữ liệu bất biến qua ranh giới |
| Tối ưu hiệu năng quá sớm bằng cách bỏ ranh giới | Khó thay đổi và kiểm thử độc lập | Đo hiệu năng rồi chọn tối ưu giữ được hợp đồng cần thiết |

Mục tiêu là chọn mức tách vừa đủ: đủ để cô lập các lý do thay đổi khác nhau, nhưng không tạo lớp chuyển đổi chỉ để nhân đôi cấu trúc.

## 12. Kiểm thử mapper và hợp đồng dữ liệu

Kiểm thử nên xác minh dữ liệu được chuyển đổi đúng và bên nhận chỉ dựa vào hợp đồng đã công bố.

| Loại kiểm thử | Điều cần xác minh | Ví dụ |
|---|---|---|
| Unit test mapper | Trường cần thiết được ánh xạ đúng và dữ liệu không cần không bị đưa vào DTO | `Order` tạo đúng `OrderConfirmationData` |
| Test bất biến DTO | Snapshot không bị sửa ngoài ý muốn nếu hợp đồng yêu cầu bất biến | Danh sách dòng hàng được bảo vệ hoặc chuyển thành collection bất biến |
| Contract test | DTO đáp ứng schema và ngữ nghĩa của consumer | Event chứa mã đơn, tổng tiền và loại tiền đúng |
| Integration test | Ánh xạ, serialization và truyền nhận phối hợp đúng | Payload JSON được serialize/deserialize tương thích |
| Performance test | Chi phí mapping và cấp phát phù hợp với tải thực tế | Đo thời gian và allocation trên số lượng đơn đại diện |

Không nên kiểm thử mapper bằng cách khóa chặt thứ tự gọi getter hoặc cách cài đặt vòng lặp. Kiểm tra giá trị đầu ra, trường bắt buộc, trường bị loại bỏ và ngữ nghĩa dữ liệu. Với nhiều implementation, chạy chung contract test để xác minh chúng cùng đáp ứng hợp đồng.

## 13. Quy trình quyết định có nên tạo DTO hoặc bản sao

Khi một thành phần đang nhận dữ liệu lớn, hãy đi qua các câu hỏi sau:

1. **Bên nhận thực sự cần gì?** Liệt kê trường, hành vi và tác dụng phụ mà nó cần để hoàn thành nhiệm vụ.
2. **Nó đang phụ thuộc vào quyết định nào của nguồn?** Kiểu entity, quan hệ, ORM, cấu trúc collection hay quy tắc trạng thái?
3. **Ranh giới có lý do tồn tại không?** Các bên có quyền sở hữu, vòng đời hoặc lý do thay đổi độc lập không?
4. **Hợp đồng dữ liệu nhỏ nhất là gì?** Dùng value object chung nếu ngữ nghĩa giống nhau; dùng DTO riêng nếu mục đích hoặc vòng đời khác nhau.
5. **Cần bản sao ở mức nào?** Chia sẻ giá trị bất biến, tạo snapshot nông hoặc sao chép sâu chỉ khi có yêu cầu về quyền sở hữu và tính độc lập.
6. **Ai ánh xạ và chịu trách nhiệm về tính nhất quán?** Chọn use case, adapter hoặc query service phù hợp; xác định nguồn sự thật và thời điểm snapshot.
7. **Chi phí có chấp nhận được không?** Ước lượng số lượng DTO, mapper, cấp phát và payload; đo nếu hiệu năng quan trọng.
8. **Kiểm thử bảo vệ hợp đồng ra sao?** Kiểm tra mapping, schema, hành vi caller và các implementation có thể thay thế.

Nếu lợi ích cô lập thay đổi nhỏ hơn đáng kể chi phí duy trì abstraction, giữ kiểu chung có thể là quyết định hợp lý. Nếu một kiểu chung đang khiến nhiều bên thay đổi cùng nhau, chi phí mapper thường là khoản đầu tư có ích.

## 14. Ví dụ quyết định: báo cáo và dịch vụ thanh toán

Giả sử cả `ReportService` và `PaymentService` đều nhận `Order`. Báo cáo cần `orderNumber`, `customerName` và `total`; thanh toán cần `orderId`, `total`, `currency` và `paymentMethod`.

Không nên tạo một DTO duy nhất có mọi trường của cả hai use case nếu các consumer có vòng đời và yêu cầu khác nhau. Có thể định nghĩa hai hợp đồng:

```java
record OrderReportRow(
    String orderNumber,
    String customerName,
    Money total
) {}

record PaymentRequest(
    OrderId orderId,
    Money amount,
    Currency currency,
    PaymentMethod method
) {}
```

Việc tạo hai DTO và hai mapper có chi phí bảo trì. Nhưng báo cáo có thể thay đổi cách hiển thị tên khách hàng mà không ảnh hưởng hợp đồng thanh toán; thanh toán có thể thêm yêu cầu xác thực mà không làm thay đổi DTO báo cáo. Các hợp đồng thể hiện hai mục đích khác nhau nên chi phí tách có thể được biện minh.

Ngược lại, nếu `Money` là value object bất biến với cùng ngữ nghĩa trong cả hai use case, chia sẻ `Money` tránh việc tạo hai kiểu số tiền tương đương và mapper chuyển đổi qua lại không cần thiết.

## Ghi nhớ

Tạo DTO hoặc mô hình dữ liệu riêng giúp giảm phụ thuộc vào cấu trúc nội bộ, nhưng làm phát sinh chi phí ánh xạ, cấp phát, sao chép, đồng bộ và quản lý phiên bản. Ánh xạ không đồng nghĩa với sao chép sâu; cần hiểu rõ tham chiếu dùng chung, sao chép nông và sao chép sâu trước khi chọn cách truyền dữ liệu. Hãy tạo ranh giới riêng khi các bên có quyền sở hữu hoặc lý do thay đổi khác nhau, chia sẻ value object khi ngữ nghĩa thực sự giống nhau, và chỉ sao chép phần dữ liệu cần thiết. Đặt mapping tại nơi có quyền sở hữu rõ, xác định nguồn sự thật và thời điểm snapshot, rồi kiểm thử hợp đồng và đo hiệu năng khi cần. Thiết kế tốt cân bằng khả năng cô lập thay đổi với chi phí thực tế của việc chuyển đổi dữ liệu.
