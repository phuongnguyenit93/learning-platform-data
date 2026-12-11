# Tách mô hình nội bộ khỏi định dạng của hệ thống bên ngoài

Khi một ứng dụng trao đổi dữ liệu với API, SDK, cơ sở dữ liệu, message broker hoặc tệp do hệ thống khác tạo ra, nó phải hiểu định dạng mà hệ thống kia công bố. Định dạng đó có thể thay đổi theo phiên bản, nhà cung cấp hoặc cách tổ chức lưu trữ. Nếu mô hình nghiệp vụ nội bộ dùng trực tiếp các kiểu dữ liệu và quy ước bên ngoài, thay đổi ở ranh giới tích hợp có thể lan sâu vào nhiều thành phần của ứng dụng.

Thiết kế liên kết lỏng cần tách **mô hình nội bộ** khỏi **định dạng trao đổi bên ngoài**. Mô hình nội bộ biểu đạt khái niệm, quy tắc và bất biến mà ứng dụng sở hữu. Định dạng bên ngoài biểu đạt cách một hệ thống khác gửi hoặc nhận dữ liệu. Một adapter hoặc lớp chuyển đổi ở ranh giới chịu trách nhiệm ánh xạ giữa hai phía.

Ví dụ, hệ thống đối tác có thể gửi trạng thái đơn hàng là PAYMENT_OK, số tiền dưới dạng số nguyên theo đơn vị nhỏ nhất và thời gian dưới dạng chuỗi ISO 8601. Mô hình nội bộ có thể dùng OrderStatus.PAID, kiểu Money và Instant. Mô-đun nghiệp vụ chỉ cần hiểu trạng thái đã thanh toán, giá trị tiền và thời điểm có ý nghĩa; nó không cần phụ thuộc vào tên trường JSON hay quy ước của đối tác.

## 1. Vì sao không nên dùng trực tiếp định dạng bên ngoài?

Định dạng bên ngoài thường được thiết kế theo nhu cầu của nhà cung cấp hoặc giao thức. Nó có thể tối ưu cho truyền tải, lưu trữ hoặc tương thích ngược, chứ không nhất thiết phù hợp với ngôn ngữ và quy tắc miền của ứng dụng.

Những khác biệt thường gặp:

- **Tên và cấu trúc trường:** API dùng order_ref, total_amount_minor hoặc cấu trúc lồng nhau khác với mô hình nghiệp vụ.
- **Kiểu dữ liệu:** tiền được biểu diễn bằng số nguyên, ngày giờ là chuỗi, định danh là chuỗi tự do hoặc trạng thái là mã ngắn.
- **Ngữ nghĩa:** trạng thái APPROVED của một nhà cung cấp có thể chỉ có nghĩa là giao dịch được cấp phép, chưa chắc đã quyết toán.
- **Quy tắc null và mặc định:** trường bị thiếu, null, chuỗi rỗng hoặc số 0 có thể mang ý nghĩa khác nhau.
- **Phiên bản:** trường được đổi tên, thêm mới, loại bỏ hoặc chuyển sang cấu trúc khác.
- **Chi tiết công nghệ:** SDK có thể yêu cầu object, annotation, exception và kiểu dữ liệu riêng của thư viện.

Nếu dùng DTO của nhà cung cấp trong logic nghiệp vụ, các thành phần có thể phải import SDK, đọc trực tiếp tên trường và xử lý trạng thái đặc thù. Khi nhà cung cấp đổi schema, nhóm phải sửa không chỉ adapter mà cả service, domain object, kiểm thử và đôi khi cả giao diện người dùng.

Ví dụ về phụ thuộc lan rộng:

~~~mermaid
flowchart TB
    A[External JSON / Provider SDK]
    B[Order Service]
    C[Pricing Policy]
    D[Reporting]
    E[User Interface]
    A --> B
    A --> C
    A --> D
    A --> E
~~~

Trong sơ đồ này, nhiều phần của ứng dụng cùng biết định dạng bên ngoài. Thay đổi trường hoặc ý nghĩa trạng thái có thể buộc nhiều thành phần cập nhật.

Khi có ranh giới chuyển đổi:

~~~mermaid
flowchart LR
    A[External API / SDK] --> B[Integration Adapter]
    B --> C[Internal Domain Model]
    C --> D[Application Services]
    D --> E[Domain Policies]
~~~

Adapter hấp thụ khác biệt về định dạng và giao thức. Phần nghiệp vụ làm việc với mô hình nội bộ ổn định theo ngôn ngữ của ứng dụng.

## 2. Phân biệt mô hình miền, DTO và mô hình của nhà cung cấp

Ba loại mô hình thường xuất hiện trong một tích hợp:

| Loại mô hình | Mục đích | Ví dụ |
| --- | --- | --- |
| Mô hình miền nội bộ (domain model) | Biểu đạt khái niệm, quy tắc và bất biến do ứng dụng sở hữu | Order, Money, OrderStatus |
| DTO trao đổi (data transfer object) | Biểu diễn dữ liệu tại một ranh giới cụ thể | PartnerOrderResponse, CreateShipmentRequest |
| Mô hình SDK hoặc nhà cung cấp | Phản ánh API và kiểu dữ liệu của công nghệ bên ngoài | VendorOrder, ProviderPaymentStatus |

DTO không nhất thiết là mô hình miền. DTO thường ưu tiên cấu trúc truyền tải và có thể chứa trường tùy chọn, mã trạng thái hoặc dữ liệu lồng nhau. Mô hình miền ưu tiên tính đúng đắn và ngữ nghĩa nghiệp vụ; nó có thể dùng kiểu giá trị riêng, constructor có kiểm tra và phương thức bảo vệ bất biến.

Tương tự, không nên để entity ORM trở thành hợp đồng chung cho mọi lớp. Entity có thể phản ánh schema lưu trữ, quan hệ bảng, lazy loading hoặc annotation của framework. Nếu logic nghiệp vụ và API cùng dùng entity đó, thay đổi cơ sở dữ liệu có thể làm thay đổi cả hợp đồng bên ngoài.

Một nguyên tắc thực hành:

- DTO thuộc ranh giới giao tiếp.
- Domain model thuộc mô-đun sở hữu quy tắc nghiệp vụ.
- Kiểu dữ liệu của SDK hoặc nhà cung cấp được giữ trong adapter tích hợp.
- Việc chuyển đổi giữa chúng diễn ra ở ranh giới có chủ sở hữu rõ ràng.

Không cần tạo thêm một lớp mô hình cho mọi đối tượng nếu hai phía thật sự có cùng ngữ nghĩa và cùng vòng đời thay đổi. Việc tách lớp có ích khi nó ngăn một định dạng biến động chi phối mô hình nội bộ hoặc khi hai phía có trách nhiệm khác nhau.

## 3. Ví dụ: ánh xạ phản hồi API đối tác vào mô hình nội bộ

Giả sử một hệ thống đối tác gửi thông tin đơn hàng dưới dạng JSON:

~~~json
{
  "order_number": "ORD-2048",
  "status_code": "PAYMENT_OK",
  "total_amount_minor": 12500000,
  "currency_code": "VND",
  "created_at": "2026-11-18T09:30:00+07:00"
}
~~~

Đây là hợp đồng trao đổi của đối tác. Ứng dụng có thể định nghĩa DTO chỉ phục vụ việc đọc payload:

~~~java
public record PartnerOrderResponse(
        @JsonProperty("order_number") String orderNumber,
        @JsonProperty("status_code") String statusCode,
        @JsonProperty("total_amount_minor") long totalAmountMinor,
        @JsonProperty("currency_code") String currencyCode,
        @JsonProperty("created_at") String createdAt
) {}
~~~

Mô hình nội bộ dùng kiểu dữ liệu có ngữ nghĩa:

~~~java
public enum OrderStatus {
    CREATED,
    PAYMENT_AUTHORIZED,
    PAID,
    CANCELLED
}

public record OrderSnapshot(
        OrderNumber number,
        OrderStatus status,
        Money total,
        Instant createdAt
) {}
~~~

Adapter hoặc mapper chuyển DTO sang mô hình nội bộ:

~~~java
public final class PartnerOrderMapper {
    public OrderSnapshot toDomain(PartnerOrderResponse source) {
        OrderStatus status = switch (source.statusCode()) {
            case "NEW" -> OrderStatus.CREATED;
            case "PAYMENT_AUTHORIZED" -> OrderStatus.PAYMENT_AUTHORIZED;
            case "PAYMENT_OK" -> OrderStatus.PAID;
            case "VOIDED" -> OrderStatus.CANCELLED;
            default -> throw new UnsupportedPartnerStatusException(
                    source.statusCode()
            );
        };

        Currency currency = Currency.getInstance(source.currencyCode());
        Money total = Money.fromMinorUnits(
                source.totalAmountMinor(),
                currency
        );
        Instant createdAt = OffsetDateTime.parse(
                source.createdAt()
        ).toInstant();

        return new OrderSnapshot(
                OrderNumber.parse(source.orderNumber()),
                status,
                total,
                createdAt
        );
    }
}
~~~

Trong ví dụ, mapper thực hiện các quyết định chuyển đổi rõ ràng:

- Mã PAYMENT_OK được ánh xạ thành trạng thái miền PAID.
- Số tiền được chuyển thành kiểu Money có đơn vị tiền tệ.
- Thời gian có offset được chuyển thành Instant, tức một thời điểm xác định trên dòng thời gian.
- Mã trạng thái chưa biết không bị tự động coi là thành công hoặc bị thay bằng một trạng thái mặc định.

Ánh xạ PAYMENT_OK thành PAID chỉ đúng nếu hợp đồng của đối tác xác nhận giao dịch đã được thu hoặc quyết toán theo định nghĩa của miền. Nếu mã đó chỉ có nghĩa là khoản tiền đã được cấp phép, cần ánh xạ sang PAYMENT_AUTHORIZED. Không suy ra ngữ nghĩa chỉ từ tên mã trạng thái.

Money.fromMinorUnits là hàm miền minh họa. Việc chuyển đơn vị phải dựa trên quy ước của hợp đồng và số chữ số thập phân của loại tiền; không được giả định mọi loại tiền đều có hai chữ số thập phân. Tương tự, OrderNumber.parse cần xác thực định dạng theo quy tắc của ứng dụng.

Sau khi chuyển đổi, Order Service chỉ nhận OrderSnapshot. Nó không cần import PartnerOrderResponse, biết tên trường JSON hoặc so sánh chuỗi PAYMENT_OK.

## 4. Đặt mapper tại đúng ranh giới

Mapper nên thuộc adapter hoặc lớp tích hợp chịu trách nhiệm với định dạng bên ngoài. Không nên để mỗi consumer tự chuyển đổi payload theo cách riêng, vì cùng một trường có thể bị diễn giải khác nhau ở nhiều nơi.

~~~mermaid
flowchart LR
    subgraph EXT["Ranh giới bên ngoài"]
        J[Partner JSON]
        DTO[PartnerOrderResponse]
    end
    subgraph INT["Ứng dụng nội bộ"]
        M[PartnerOrderMapper]
        D[OrderSnapshot / Domain Model]
        S[Order Application Service]
    end
    J --> DTO
    DTO --> M
    M --> D
    D --> S
~~~

Một adapter tích hợp có thể thực hiện các bước:

1. Nhận dữ liệu từ HTTP client, message broker hoặc file reader.
2. Giải mã dữ liệu vào DTO thuộc hợp đồng bên ngoài.
3. Kiểm tra cấu trúc và trường bắt buộc của payload.
4. Ánh xạ giá trị sang kiểu dữ liệu và ngữ nghĩa nội bộ.
5. Gọi application service hoặc phát ra một đối tượng miền hợp lệ.
6. Chuyển lỗi giao thức hoặc lỗi ánh xạ thành lỗi tích hợp có ý nghĩa.

Phần nghiệp vụ không nên gọi mapper của nhà cung cấp ở mọi nơi. Consumer chỉ nên nhận dữ liệu sau khi đã vượt qua ranh giới và được diễn giải theo mô hình mà consumer sở hữu.

## 5. Chuyển đổi cả chiều đi và chiều về

Tách mô hình nội bộ không chỉ áp dụng khi nhận dữ liệu. Khi gửi yêu cầu ra ngoài, ứng dụng cũng cần chuyển mô hình nội bộ sang định dạng mà hệ thống đích yêu cầu.

Ví dụ, mô hình nội bộ biểu diễn một yêu cầu giao hàng:

~~~java
public record DeliveryRequest(
        OrderNumber orderNumber,
        Address destination,
        List<OrderLine> lines
) {}
~~~

API của đối tác lại yêu cầu cấu trúc riêng:

~~~java
public record CarrierShipmentRequest(
        @JsonProperty("merchant_order_code") String merchantOrderCode,
        @JsonProperty("ship_to") CarrierAddress shipTo,
        @JsonProperty("parcels") List<CarrierParcel> parcels
) {}
~~~

Mapper chuyển mô hình nội bộ thành DTO của đối tác:

~~~java
public final class CarrierRequestMapper {
    public CarrierShipmentRequest toExternal(DeliveryRequest source) {
        List<CarrierParcel> parcels = source.lines().stream()
                .map(line -> new CarrierParcel(
                        line.sku().value(),
                        line.quantity()
                ))
                .toList();

        return new CarrierShipmentRequest(
                source.orderNumber().value(),
                CarrierAddress.from(source.destination()),
                parcels
        );
    }
}
~~~

Hệ thống nghiệp vụ vẫn làm việc với DeliveryRequest và Address. Chỉ adapter biết đối tác dùng merchant_order_code, ship_to và parcels.

Trong một tích hợp hai chiều, nên có hai hàm chuyển đổi riêng:

- toExternal: mô hình nội bộ sang request hoặc event theo hợp đồng bên ngoài.
- toDomain hoặc toInternal: response hoặc event bên ngoài sang mô hình nội bộ.

Không nên dùng một DTO duy nhất cho cả request và response nếu hai hướng có trường, quyền sở hữu hoặc ngữ nghĩa khác nhau. Cũng không nên tái sử dụng DTO của một đối tác cho API công khai của chính ứng dụng, vì như vậy hợp đồng nội bộ lại bị ràng buộc với thiết kế bên ngoài.

## 6. Bảo vệ ngữ nghĩa khi ánh xạ dữ liệu

Chuyển đổi định dạng không chỉ là đổi tên trường. Mapper phải bảo toàn ý nghĩa của dữ liệu và từ chối những trường hợp không thể diễn giải an toàn.

### Trạng thái và enum

Không nên ánh xạ mọi mã chưa biết thành CREATED, FAILED hoặc một trạng thái mặc định. Điều đó có thể làm hệ thống thực hiện sai quy trình. Có thể chọn một trong các cách sau tùy loại dữ liệu:

- Từ chối thông điệp và đưa vào dead-letter queue nếu trạng thái mới khiến nghiệp vụ không thể xử lý an toàn.
- Lưu payload ở vùng cách ly và cảnh báo để cập nhật adapter.
- Dùng một kiểu Unknown ở lớp tích hợp nếu consumer có thể giữ trạng thái chưa diễn giải mà không vi phạm bất biến.
- Bổ sung hỗ trợ trạng thái mới sau khi xác minh ngữ nghĩa với chủ sở hữu hợp đồng.

Đối với trạng thái ảnh hưởng đến tiền, quyền hoặc vòng đời đơn hàng, không được âm thầm coi giá trị lạ là thành công.

### Tiền tệ và số đo

Một số API gửi tiền bằng số nguyên theo đơn vị nhỏ nhất; API khác gửi decimal và mã tiền tệ. Mapper phải biết chính xác đơn vị, độ chính xác, quy tắc làm tròn và cách biểu diễn số âm. Không dùng floating point để lưu hoặc tính tiền nếu có thể gây sai số.

### Ngày giờ và múi giờ

Chuỗi ngày giờ có thể chứa offset, timezone hoặc không có thông tin múi giờ. Chỉ chuyển sang Instant khi payload xác định được một thời điểm. Nếu dữ liệu là ngày nghiệp vụ như ngày sinh hoặc ngày hóa đơn, dùng kiểu ngày không gắn thời điểm; không tự gán múi giờ. Nếu payload thiếu timezone trong khi hợp đồng yêu cầu, cần xác định quy tắc rõ ràng thay vì dựa vào múi giờ máy chủ.

### Thiếu trường, null và giá trị mặc định

Phải phân biệt:

- Trường không xuất hiện: đối tác có thể không hỗ trợ hoặc không gửi thông tin.
- Trường có giá trị null: hợp đồng có thể diễn tả rõ không có giá trị.
- Trường là chuỗi rỗng: có thể là dữ liệu sai hoặc một giá trị hợp lệ theo hợp đồng.
- Trường là 0 hoặc false: thường là giá trị thực, không đồng nghĩa với thiếu.

Không nên tự thay mọi trường thiếu bằng giá trị mặc định. Nếu trường bắt buộc bị thiếu, báo lỗi hợp đồng. Nếu trường tùy chọn, giữ trạng thái không có dữ liệu theo kiểu phù hợp.

### Định danh

Định danh bên ngoài và định danh nội bộ không nhất thiết giống nhau. Có thể cần bảng ánh xạ hoặc một value object riêng để giữ external reference. Tránh dùng chuỗi ID của nhà cung cấp như khóa chính nội bộ nếu điều đó khiến mô hình miền phụ thuộc vào nhà cung cấp.

## 7. Xử lý phiên bản và thay đổi schema

Định dạng bên ngoài có thể tiến hóa độc lập với ứng dụng. Một phiên bản API mới có thể đổi tên trường, thêm trạng thái hoặc thay đổi cấu trúc lồng nhau. Việc cô lập DTO và mapper giúp giới hạn thay đổi, nhưng vẫn cần chính sách tương thích.

| Thay đổi bên ngoài | Cách adapter có thể xử lý |
| --- | --- |
| Thêm trường tùy chọn | Bỏ qua nếu không cần, hoặc ánh xạ khi ứng dụng có hỗ trợ |
| Thêm trạng thái mới | Xác minh ngữ nghĩa rồi bổ sung ánh xạ; cách ly nếu chưa hiểu |
| Đổi tên trường | Cập nhật DTO hoặc cấu hình giải mã trong adapter |
| Thay kiểu dữ liệu | Chuyển đổi có xác thực và kiểm thử giá trị biên |
| Xóa trường bắt buộc | Xác định phương án thay thế; không tự tạo giá trị giả |
| Thay đổi ý nghĩa trường | Xem là thay đổi hợp đồng, đánh giá ảnh hưởng nghiệp vụ |

Nếu phải hỗ trợ nhiều phiên bản cùng lúc, có thể dùng DTO riêng cho từng phiên bản rồi ánh xạ về cùng một mô hình nội bộ:

~~~mermaid
flowchart TB
    A[Partner API v1 DTO] --> M[Version-specific mapper]
    B[Partner API v2 DTO] --> N[Version-specific mapper]
    M --> D[Internal Domain Model]
    N --> D
~~~

Nhờ vậy, mô hình nội bộ không cần chứa các trường chỉ tồn tại vì lịch sử phiên bản của đối tác. Tuy nhiên, không nên tạo bộ mapper phiên bản nếu hệ thống chỉ hỗ trợ một hợp đồng ổn định và không có nhu cầu tương thích. Chỉ thêm độ phức tạp khi có yêu cầu thực tế.

## 8. Không để mô hình nội bộ trở thành một định dạng chung quá lớn

Tách mô hình nội bộ khỏi định dạng bên ngoài không có nghĩa là tạo một canonical model khổng lồ dùng cho mọi hệ thống. Hai đối tác có thể dùng cùng một từ nhưng có ngữ nghĩa khác nhau; cố ép chúng vào một cấu trúc chung có thể tạo nhiều trường tùy chọn, cờ đặc biệt và nhánh xử lý khó hiểu.

Hãy chọn mô hình theo trách nhiệm và bounded context:

- Mô hình miền nên thể hiện ngôn ngữ và quy tắc mà một context sở hữu.
- Adapter của từng đối tác chịu trách nhiệm chuyển đổi dữ liệu của đối tác đó.
- Nếu hai context có khái niệm khác nhau, dùng hợp đồng tích hợp và ánh xạ giữa các mô hình thay vì chia sẻ một entity chung.
- Chỉ dùng mô hình trao đổi chung khi các bên thật sự thống nhất ngữ nghĩa và có lý do cùng quản lý hợp đồng.

Ví dụ, Customer trong Sales có thể đại diện cho người mua và địa chỉ giao hàng; CustomerAccount trong Billing có thể đại diện cho tài khoản chịu trách nhiệm thanh toán. Cả hai có thể liên hệ với cùng một người hoặc tổ chức, nhưng không nhất thiết phải là một object miền duy nhất.

## 9. Những cách làm dễ tạo liên kết chặt

| Cách làm | Hệ quả |
| --- | --- |
| Dùng DTO của SDK trực tiếp trong domain service | Mô hình nghiệp vụ phụ thuộc thư viện và phiên bản nhà cung cấp |
| Tuần tự hóa trực tiếp entity ORM thành JSON công khai | Thay đổi schema lưu trữ có thể làm thay đổi API |
| Để từng consumer tự đọc và diễn giải mã trạng thái | Quy tắc ánh xạ bị lặp và có thể không nhất quán |
| Chuyển mọi trường lạ thành giá trị mặc định | Che giấu dữ liệu không tương thích và có thể làm sai nghiệp vụ |
| Dùng một DTO khổng lồ cho nhiều đối tác | Mô hình đầy cờ tùy chọn và khó xác định quyền sở hữu |
| Tạo mapper chung nhưng không có quy tắc ngữ nghĩa | Chỉ đổi tên trường, không bảo vệ được mô hình nội bộ |
| Đưa kiểu dữ liệu nội bộ vào API công khai | Consumer bị phụ thuộc vào chi tiết mà họ không sở hữu |

Một mapper tốt không chỉ giúp mã sạch hơn. Nó tạo một điểm duy nhất để kiểm tra, ghi log, đo lường và xử lý dữ liệu không tương thích. Nhưng mapper cũng không nên trở thành nơi chứa toàn bộ quy tắc nghiệp vụ. Nếu việc chuyển đổi cần quyết định một chính sách miền, hãy gọi mô hình hoặc dịch vụ miền sở hữu chính sách đó.

## 10. Kiểm thử chuyển đổi và hợp đồng

Vì mapper là ranh giới giữa hai mô hình, cần kiểm thử để chứng minh dữ liệu được chuyển đổi đúng và không làm mất ý nghĩa.

### Kiểm thử mapper

Kiểm thử mapper nên bao gồm:

- Giá trị bình thường: trường đầy đủ, trạng thái và đơn vị hợp lệ.
- Giá trị biên: số tiền lớn, số lượng bằng 0 nếu được phép, thời điểm sát ranh giới ngày.
- Giá trị thiếu hoặc null: trường bắt buộc và tùy chọn.
- Mã trạng thái chưa biết: xác nhận hệ thống từ chối hoặc cách ly đúng chính sách.
- Dữ liệu sai định dạng: tiền tệ không hỗ trợ, timestamp không hợp lệ hoặc định danh sai.
- Chuyển đổi hai chiều: dữ liệu gửi ra đáp ứng schema và ngữ nghĩa của bên nhận.

Ví dụ:

~~~java
@Test
void mapsPartnerPaymentStatusToInternalStatus() {
    var source = new PartnerOrderResponse(
            "ORD-2048",
            "PAYMENT_OK",
            12_500_000L,
            "VND",
            "2026-11-18T09:30:00+07:00"
    );

    OrderSnapshot result = new PartnerOrderMapper().toDomain(source);

    assertEquals(OrderStatus.PAID, result.status());
    assertEquals(OrderNumber.parse("ORD-2048"), result.number());
    assertEquals(Instant.parse("2026-11-18T02:30:00Z"), result.createdAt());
}
~~~

Kiểm thử này xác nhận cả ánh xạ trạng thái và chuyển đổi thời gian có offset sang UTC instant. Phần so sánh Money nên kiểm tra cả số tiền lẫn currency, không chỉ so sánh giá trị số.

### Kiểm thử hợp đồng bên ngoài

Mapper test không chứng minh đối tác thật vẫn gửi đúng schema. Cần kiểm thử hợp đồng hoặc kiểm thử tích hợp để xác nhận:

- Payload thực tế giải mã được vào DTO.
- Trường bắt buộc, enum và định dạng được xác định đúng.
- Request gửi đi đáp ứng schema và quy tắc của API bên ngoài.
- Thay đổi phiên bản được phát hiện trước khi triển khai.
- Consumer nội bộ chỉ nhận mô hình đã được chuyển đổi.

Nếu có mẫu payload hoặc sandbox, dùng chúng để kiểm chứng adapter. Các fixture nên được quản lý theo phiên bản hợp đồng và có nguồn gốc rõ ràng.

## 11. Quy trình tách mô hình khi tích hợp một hệ thống mới

Có thể áp dụng các bước sau:

1. **Đọc hợp đồng bên ngoài:** xác định schema, kiểu dữ liệu, mã trạng thái, quy tắc null, phiên bản và lỗi.
2. **Xác định ngữ nghĩa nội bộ:** làm rõ ứng dụng cần khái niệm nào, bất biến nào và thành phần nào sở hữu dữ liệu.
3. **Thiết kế DTO riêng cho ranh giới:** đặt tên theo hệ thống hoặc giao thức bên ngoài, không đưa DTO vào domain.
4. **Thiết kế mô hình nội bộ:** dùng value object, enum và kiểu dữ liệu biểu đạt đúng ngôn ngữ miền.
5. **Viết mapper có chủ đích:** chuyển đổi tên, kiểu, đơn vị, trạng thái, thời gian và định danh; xử lý rõ trường hợp không tương thích.
6. **Đặt mapper trong adapter:** giữ việc gọi SDK, HTTP hoặc giải mã message ở ranh giới tích hợp.
7. **Kiểm thử:** kiểm thử mapper, contract và tích hợp; bao gồm dữ liệu sai, thiếu và phiên bản khác nhau.
8. **Quan sát vận hành:** ghi nhận lỗi ánh xạ, phiên bản payload và correlation ID mà không lưu dữ liệu nhạy cảm.

Trước khi hoàn tất, hãy tự hỏi:

- Domain service có import DTO hoặc SDK của bên ngoài không?
- Mô hình nội bộ có mang tên trường, mã trạng thái hoặc quy tắc định dạng riêng của đối tác không?
- Có một nơi duy nhất chịu trách nhiệm ánh xạ dữ liệu không?
- Mã trạng thái chưa biết và trường thiếu được xử lý an toàn không?
- Thay đổi schema có thể được hấp thụ trong adapter không?
- Kiểm thử có phát hiện sai lệch về tiền tệ, ngày giờ, trạng thái và định danh không?

## 12. Kết luận

Tách mô hình nội bộ khỏi định dạng bên ngoài giúp ứng dụng giữ quyền sở hữu đối với ngôn ngữ, quy tắc và bất biến nghiệp vụ. DTO phản ánh hợp đồng trao đổi; mô hình miền phản ánh ý nghĩa mà ứng dụng cần; adapter và mapper chịu trách nhiệm chuyển đổi giữa hai phía.

Khi đặt chuyển đổi tại đúng ranh giới, xác thực rõ dữ liệu, bảo toàn ngữ nghĩa và kiểm thử hợp đồng, thay đổi ở API, SDK hoặc schema bên ngoài sẽ ít lan vào phần nghiệp vụ. Hãy tạo abstraction vừa đủ để cô lập khác biệt thực tế, giữ mô hình nội bộ dễ hiểu và tránh biến nó thành bản sao của một nhà cung cấp hoặc một định dạng truyền tải.
