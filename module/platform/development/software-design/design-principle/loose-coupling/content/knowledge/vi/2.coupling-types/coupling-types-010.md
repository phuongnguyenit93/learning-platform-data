# Liên kết triển khai khi các phần buộc phải phát hành cùng nhau

Một hệ thống có thể được chia thành nhiều module hoặc dịch vụ nhưng vẫn khó thay đổi độc lập. Nếu sửa một thành phần luôn buộc nhóm phát triển phải sửa, kiểm thử, xây dựng và phát hành đồng thời một thành phần khác, hai phần đang có **liên kết triển khai** (*deployment coupling*). Ranh giới mã nguồn có thể đã tách, nhưng ranh giới thay đổi và phát hành vẫn dính chặt vào nhau.

Liên kết triển khai thường xuất hiện khi các thành phần chia sẻ chi tiết triển khai, phụ thuộc vào hợp đồng dễ vỡ hoặc cùng dựa vào một cấu trúc dữ liệu không có quy tắc tương thích. Mục tiêu thiết kế liên kết lỏng là để mỗi phần có thể thay đổi và phát hành theo nhịp riêng, trong khi vẫn cộng tác qua hợp đồng rõ ràng và được kiểm chứng.

Sau bài học, người học có thể nhận diện nguyên nhân khiến các phần phải phát hành cùng nhau, phân tích tác động của thay đổi không tương thích và đề xuất cách giảm phụ thuộc bằng đóng gói, hợp đồng ổn định, Dependency Inversion, Dependency Injection và kiểm thử tại ranh giới.

## 1. Liên kết triển khai là gì?

Liên kết triển khai là mức độ một thành phần phụ thuộc vào phiên bản, cấu trúc gói, schema, giao thức hoặc cách triển khai của thành phần khác đến mức hai bên không thể triển khai thay đổi một cách an toàn và độc lập. Một thay đổi ở bên cung cấp có thể khiến bên sử dụng không biên dịch được, chạy sai hoặc không còn hiểu dữ liệu mà bên kia gửi.

Hãy phân biệt hai khía cạnh:

- **Cộng tác lúc chạy:** hai thành phần trao đổi dữ liệu hoặc gọi nhau khi ứng dụng đang hoạt động. Điều này thường là cần thiết và không tự nó chứng minh rằng hai bên phải phát hành cùng nhau.
- **Phụ thuộc khi phát hành:** thay đổi hoặc nâng phiên bản của một bên buộc bên còn lại phải thay đổi, kiểm thử và phát hành cùng đợt để hệ thống không bị lỗi.

Ví dụ, `CheckoutService` gọi `ShippingService` qua HTTP không nhất thiết tạo liên kết triển khai chặt. Nếu hợp đồng HTTP tương thích ngược, bên cung cấp có thể bổ sung một trường tùy chọn và phát hành trước; bên sử dụng vẫn hoạt động. Ngược lại, nếu bên cung cấp đổi tên trường bắt buộc và loại bỏ trường cũ ngay lập tức, cả hai bên phải được phát hành theo một trình tự phối hợp.

Trong bài học này, thuật ngữ tập trung vào sự phụ thuộc làm mất khả năng phát hành độc lập. Nguyên nhân sâu xa có thể là phụ thuộc vào chi tiết nội bộ, dùng chung thư viện, chia sẻ schema hoặc hợp đồng giao tiếp không ổn định.

## 2. Những nguyên nhân thường gặp

### 2.1. Dùng chung thư viện chứa chi tiết triển khai

Hai module cùng phụ thuộc vào một thư viện nội bộ. Khi thư viện đổi tên lớp, đổi chữ ký phương thức hoặc thay cấu trúc đối tượng, mọi module sử dụng thư viện có thể phải cập nhật và phát hành cùng đợt.

Ví dụ, `CheckoutService` gọi trực tiếp lớp cụ thể `ShippingSdkV1Client` và truyền kiểu dữ liệu riêng của SDK. Khi nhà cung cấp SDK đổi constructor hoặc thay `LegacyAddress` bằng `Destination`, mã thanh toán cũng phải sửa dù quy trình thanh toán không thay đổi.

### 2.2. Hợp đồng API thay đổi không tương thích

Một dịch vụ cung cấp endpoint cho dịch vụ khác. Nếu đổi tên trường, thay ý nghĩa mã trạng thái, đổi kiểu dữ liệu hoặc loại bỏ endpoint mà không có giai đoạn chuyển tiếp, bên sử dụng sẽ hỏng khi gọi phiên bản mới.

Ví dụ, phản hồi trước đây là:

```json
{
  "orderId": "ORD-42",
  "address": "12 Nguyen Trai"
}
```

Phiên bản mới chỉ trả về:

```json
{
  "orderId": "ORD-42",
  "destination": "12 Nguyen Trai"
}
```

Nếu `CheckoutService` vẫn đọc `address`, việc triển khai riêng phiên bản mới của dịch vụ giao hàng có thể làm quy trình thanh toán hoặc tạo vận đơn thất bại. Hai nhóm buộc phải phối hợp thời điểm phát hành.

### 2.3. Nhiều thành phần cùng phụ thuộc vào schema dữ liệu

Các module cùng đọc và ghi một cơ sở dữ liệu. Một nhóm đổi tên cột, đổi kiểu dữ liệu hoặc thay ý nghĩa trường có thể làm hỏng truy vấn của những nhóm khác.

Chẳng hạn, `CustomerService` đổi cột `customer_address` thành `delivery_address` và xóa cột cũ trong cùng một lần migration. `CheckoutService` vẫn truy vấn `customer_address`, vì vậy việc triển khai schema mới trước khi cập nhật bên sử dụng sẽ gây lỗi.

### 2.4. Phụ thuộc vào cùng một phiên bản nền tảng hoặc cấu hình

Các thành phần có thể bị khóa vào cùng một phiên bản runtime, giao thức xác thực, định dạng thông điệp, cấu hình triển khai hoặc công cụ sinh mã. Một thay đổi nền tảng làm nhiều thành phần không còn tương thích, khiến chúng phải được nâng cấp và phát hành cùng đợt.

### 2.5. Kiểm thử và phát hành không có ranh giới rõ ràng

Nếu muốn kiểm thử một module luôn phải khởi động toàn bộ hệ thống hoặc dựng đúng mọi thành phần liên quan, nhóm phát triển khó xác định liệu module có thể thay đổi độc lập hay không. Pipeline phát hành chung có thể là dấu hiệu của sự phụ thuộc, dù bản thân việc dùng chung pipeline không nhất thiết là nguyên nhân.

## 3. Ví dụ: thay đổi API khiến hai dịch vụ phải phát hành cùng nhau

Giả sử `ShippingService` cung cấp thông tin điểm giao hàng cho `CheckoutService`. Bên sử dụng đọc trường `address` từ phản hồi:

```java
class CheckoutService {
    private final ShippingHttpClient client;

    CheckoutService(ShippingHttpClient client) {
        this.client = client;
    }

    void createShipment(String orderId) {
        ShippingResponse response = client.getShipment(orderId);
        String address = response.address();
        // Dùng address để tiếp tục xử lý đơn hàng.
    }
}
```

Khi `ShippingService` thay `address` bằng `destination`, lớp phản hồi mà client sinh ra cũng thay đổi. Nếu hai dịch vụ dùng chung một gói DTO được cập nhật phá vỡ tương thích, `CheckoutService` có thể không biên dịch được. Nếu chỉ thay JSON ở phía server, chương trình vẫn có thể biên dịch nhưng lỗi khi chạy vì trường cũ không còn.

Nhóm phát triển lúc này phải phối hợp ít nhất hai thay đổi: cập nhật dịch vụ giao hàng và cập nhật dịch vụ thanh toán. Nếu một dịch vụ đã phát hành trong khi dịch vụ còn lại chưa sẵn sàng, hệ thống có thể ở trạng thái không tương thích. Đây là dấu hiệu rõ ràng của liên kết triển khai.

## 4. Hệ quả đối với khả năng bảo trì và phát hành

**Tăng chi phí phối hợp.** Một thay đổi nhỏ cần nhiều nhóm thống nhất lịch, người phụ trách, thứ tự triển khai và kế hoạch khôi phục.

**Giảm tốc độ phát hành.** Thành phần đã hoàn tất vẫn phải chờ thành phần phụ thuộc. Nhóm khó phát hành bản sửa lỗi nhỏ hoặc cải tiến riêng lẻ.

**Tăng phạm vi rủi ro.** Một thay đổi ở một module có thể gây lỗi trên nhiều dịch vụ hoặc luồng nghiệp vụ. Việc tìm nguyên nhân và xác định phạm vi rollback trở nên phức tạp.

**Khó mở rộng và thay thế implementation.** Một thành phần mới không thể thay thế implementation cũ nếu tất cả bên sử dụng đều dựa vào kiểu dữ liệu, thư viện hoặc quy ước riêng của phiên bản trước.

**Khuyến khích phát hành theo lô lớn.** Khi các nhóm thường xuyên phải gom thay đổi lại, mỗi lần phát hành mang theo nhiều thay đổi hơn và khó cô lập lỗi hơn.

## 5. Cách nhận diện liên kết triển khai

Khi xem xét một thay đổi, hãy hỏi:

| Câu hỏi | Dấu hiệu liên kết triển khai chặt |
|---|---|
| Có thể nâng cấp bên cung cấp trước không? | Bên sử dụng lập tức lỗi khi bên cung cấp đổi phiên bản. |
| Có thể giữ bên sử dụng ở phiên bản hiện tại không? | Cả hai bên bắt buộc phát hành cùng một cửa sổ triển khai. |
| Hợp đồng có phụ thuộc vào chi tiết riêng của implementation không? | Bên sử dụng import lớp nội bộ, DTO của SDK hoặc truy vấn trực tiếp schema của bên kia. |
| Thay đổi dữ liệu có giai đoạn tương thích không? | Cột hoặc trường cũ bị xóa trước khi mọi consumer ngừng sử dụng. |
| Có thể kiểm thử từng bên độc lập không? | Kiểm thử module luôn cần chạy đúng phiên bản của toàn bộ hệ thống. |

Một lịch phát hành chung không tự động có nghĩa là thiết kế bị liên kết chặt. Ví dụ, một ứng dụng đơn khối thường được đóng gói thành một artifact và phát hành như một đơn vị; đó có thể là lựa chọn kiến trúc hợp lý. Điều cần đánh giá là liệu các phần có bị phụ thuộc không cần thiết vào chi tiết của nhau hay không, và liệu ranh giới phát hành có phù hợp với cách hệ thống cần thay đổi hay không.

## 6. Giảm liên kết bằng hợp đồng ổn định

### 6.1. Công khai hợp đồng, che giấu implementation

Mỗi thành phần nên công bố những thao tác và dữ liệu mà consumer thực sự cần. Hợp đồng cần mô tả tên thao tác, kiểu dữ liệu, ý nghĩa trường, kết quả, lỗi và các bảo đảm quan trọng. Tránh để consumer phụ thuộc vào lớp nội bộ, cấu trúc collection, tên bảng hoặc kiểu dữ liệu riêng của một thư viện.

Ví dụ, thay vì để `CheckoutService` phụ thuộc trực tiếp vào SDK giao hàng, hãy định nghĩa một cổng nghiệp vụ nhỏ:

```java
record ShipmentRequest(String orderId, String destination) {}
record ShipmentResult(String shipmentId, boolean accepted) {}

interface ShippingPort {
    ShipmentResult createShipment(ShipmentRequest request);
}
```

Hợp đồng này mô tả nhu cầu của quy trình thanh toán. Nó không để lộ kiểu phản hồi, exception hay cấu trúc dữ liệu riêng của nhà cung cấp.

### 6.2. Áp dụng Dependency Inversion

Dependency Inversion yêu cầu module cấp cao và module cấp thấp cùng phụ thuộc vào abstraction phù hợp. Trong ví dụ, `CheckoutService` là logic nghiệp vụ cấp cao; SDK hoặc HTTP client là chi tiết hạ tầng cấp thấp. Cả hai hướng vào `ShippingPort`.

```java
class CheckoutService {
    private final ShippingPort shipping;

    CheckoutService(ShippingPort shipping) {
        this.shipping = shipping;
    }

    ShipmentResult ship(String orderId, String destination) {
        ShipmentRequest request =
            new ShipmentRequest(orderId, destination);
        return shipping.createShipment(request);
    }
}

class VendorShippingAdapter implements ShippingPort {
    private final VendorSdkClient sdk;

    VendorShippingAdapter(VendorSdkClient sdk) {
        this.sdk = sdk;
    }

    @Override
    public ShipmentResult createShipment(ShipmentRequest request) {
        VendorShipmentResponse response = sdk.create(
            request.orderId(), request.destination()
        );
        return new ShipmentResult(
            response.trackingCode(), response.isAccepted()
        );
    }
}
```

Nếu SDK đổi tên lớp hoặc thay cấu trúc phản hồi, adapter có thể được cập nhật để chuyển đổi kiểu mới về `ShipmentResult`. `CheckoutService` vẫn làm việc với hợp đồng nghiệp vụ ổn định.

### 6.3. Dùng Dependency Injection để chọn implementation

Dependency Injection là cách cung cấp implementation cho thành phần cần dùng, thường qua constructor. Ở ví dụ trên, cấu hình ứng dụng tạo `VendorShippingAdapter` và truyền nó vào `CheckoutService`. Trong kiểm thử, có thể truyền một fake `ShippingPort`.

Dependency Injection hỗ trợ thay thế implementation, nhưng chỉ có ích khi abstraction được thiết kế đúng. Nếu `ShippingPort` chỉ bọc nguyên xi mọi lớp và kiểu riêng của SDK, sự phụ thuộc vẫn còn, chỉ chuyển sang một tên khác.

## 7. Quản lý thay đổi API và schema theo hướng tương thích

Không phải mọi thay đổi đều cần phát hành một phiên bản API hoàn toàn mới. Khi có thể, hãy ưu tiên thay đổi tương thích ngược và dành thời gian để consumer chuyển đổi.

### 7.1. Thêm trước, loại bỏ sau

Khi cần thay trường `address` bằng `destination`, có thể thực hiện theo các bước:

1. **Mở rộng hợp đồng:** bên cung cấp bổ sung `destination` nhưng vẫn trả về `address`.
2. **Chuyển consumer:** cập nhật các bên sử dụng để đọc `destination`; trong giai đoạn chuyển tiếp, có thể hỗ trợ cả hai trường.
3. **Quan sát mức sử dụng:** kiểm tra log, metric hoặc báo cáo hợp đồng để xác nhận không còn consumer dựa vào `address`.
4. **Loại bỏ trường cũ:** chỉ xóa `address` sau khi các consumer liên quan đã chuyển đổi và thời gian tương thích đã kết thúc.

Quy trình này thường được gọi là chiến lược *expand-and-contract*. Nó cũng áp dụng được cho schema cơ sở dữ liệu.

### 7.2. Migration schema theo giai đoạn

Giả sử cần đổi cột `customer_address` thành `delivery_address`:

| Giai đoạn | Thay đổi | Trạng thái tương thích |
|---|---|---|
| Mở rộng | Thêm `delivery_address`, giữ `customer_address` | Phiên bản cũ vẫn đọc/ghi cột cũ |
| Chuyển tiếp | Backfill dữ liệu; ứng dụng ghi đồng bộ hoặc đọc cột mới có fallback | Cả hai phiên bản có thể cùng tồn tại nếu quy tắc đồng bộ rõ ràng |
| Thu hẹp | Chuyển toàn bộ consumer sang cột mới và ngừng ghi cột cũ | Consumer cũ đã được loại khỏi luồng hoạt động |
| Dọn dẹp | Xóa `customer_address` sau khi xác minh không còn sử dụng | Schema mới không còn phải duy trì trường cũ |

Với dữ liệu quan trọng, cần xem xét transaction, thứ tự backfill, khả năng chạy lại migration và cách xử lý khi một giai đoạn thất bại. Không nên xóa cấu trúc cũ chỉ vì mã nguồn mới đã được triển khai; cần xác nhận mọi phiên bản consumer đang hoạt động đều tương thích.

### 7.3. Phiên bản hóa khi thật sự cần thiết

Nếu thay đổi không thể tương thích ngược, có thể duy trì hai phiên bản hợp đồng trong một giai đoạn chuyển đổi, chẳng hạn `/v1/shipments` và `/v2/shipments`. Cần xác định thời hạn hỗ trợ, consumer đang dùng phiên bản nào, cách chuyển đổi và tiêu chí ngừng phiên bản cũ.

Phiên bản hóa giúp quản lý thay đổi phá vỡ tương thích; nó không thay thế việc thiết kế hợp đồng ổn định. Tạo phiên bản mới cho mọi thay đổi nhỏ sẽ làm tăng số hợp đồng phải duy trì.

## 8. Kiểm thử và xác minh khả năng phát hành độc lập

Kiểm thử tại ranh giới giúp phát hiện thay đổi có thể làm các thành phần mất tương thích trước khi phát hành.

1. **Kiểm thử hợp đồng consumer:** xác nhận consumer chỉ dựa vào những trường, thao tác và hành vi đã được công bố. Ví dụ, `CheckoutService` gửi đúng `ShipmentRequest` và xử lý các kết quả được cam kết.
2. **Kiểm thử hợp đồng provider:** xác nhận implementation cung cấp API đáp ứng các kỳ vọng đã thống nhất với consumer. Khi có nhiều consumer, tập hợp các hợp đồng cần được kiểm tra cùng provider.
3. **Kiểm thử tương thích phiên bản:** chạy consumer hiện tại với phiên bản provider mới, và nếu cần, chạy consumer mới với provider cũ trong cửa sổ chuyển tiếp.
4. **Kiểm thử adapter:** xác minh adapter chuyển đổi đúng giữa hợp đồng nội bộ và API/SDK bên ngoài, bao gồm lỗi, timeout và dữ liệu thiếu theo hợp đồng.
5. **Kiểm thử migration:** xác minh ứng dụng phiên bản cũ và mới hoạt động trong từng giai đoạn schema được hỗ trợ, đồng thời kiểm tra dữ liệu sau backfill.

Một kiểm tra phát hành hữu ích là triển khai provider mới trong môi trường thử nghiệm cùng consumer chưa nâng cấp. Nếu consumer vẫn hoạt động theo hợp đồng, nhóm có bằng chứng rằng hai bên có thể được phát hành độc lập trong trường hợp đó. Kiểm thử này cần bổ sung bằng kiểm thử tích hợp và quan sát thực tế cho các rủi ro mà môi trường thử nghiệm không mô phỏng được.

## 9. Quy trình xử lý khi phát hiện hai phần luôn phải phát hành cùng nhau

1. **Lần theo phụ thuộc:** tìm kiểu dữ liệu, thư viện, endpoint, bảng dữ liệu hoặc cấu hình mà hai bên đang chia sẻ.
2. **Xác định hợp đồng thực tế:** ghi lại consumer đang dùng thao tác và trường nào, kể cả những phụ thuộc ngầm chưa được tài liệu hóa.
3. **Chọn ranh giới sở hữu:** quyết định thành phần nào chịu trách nhiệm cho nghiệp vụ và dữ liệu; đặt abstraction ở nơi phản ánh nhu cầu của consumer.
4. **Thiết kế đường chuyển tiếp:** thêm hợp đồng hoặc schema mới theo hướng tương thích, chuyển từng consumer và chỉ loại bỏ phần cũ khi đã có bằng chứng.
5. **Tự động hóa kiểm thử ranh giới:** đưa contract test, kiểm thử adapter và kiểm tra migration vào pipeline.
6. **Đánh giá lại nhịp phát hành:** xác nhận từng thành phần có thể được xây dựng, kiểm thử và triển khai riêng trong những thay đổi thông thường.

Không phải lúc nào cũng cần tách một module thành dịch vụ riêng. Nếu hai phần luôn thay đổi cùng nhau, có cùng vòng đời nghiệp vụ và không có nhu cầu phát hành độc lập, giữ chúng trong một đơn vị triển khai có thể là quyết định hợp lý. Việc tách dịch vụ chỉ có ích khi ranh giới sở hữu và hợp đồng đủ rõ để giảm phụ thuộc tổng thể.

## 10. Tự đánh giá thiết kế

Trước khi kết luận một ranh giới đã liên kết lỏng, hãy trả lời:

- Bên cung cấp có thể bổ sung chức năng mà consumer hiện tại vẫn hoạt động không?
- Consumer có phụ thuộc vào hợp đồng nghiệp vụ hay chi tiết SDK, schema và lớp nội bộ?
- Có thể phát hành provider mới trước consumer trong một tình huống thay đổi thông thường không?
- Có giai đoạn tương thích và tiêu chí rõ ràng trước khi xóa API hoặc trường dữ liệu cũ không?
- Kiểm thử hợp đồng có chạy tự động cho cả consumer và provider không?
- Có thể thay implementation qua abstraction mà không sửa logic nghiệp vụ không?

Nếu nhiều câu trả lời là không, hãy tìm phần hợp đồng hoặc dữ liệu đang làm hai bên khóa chặt vào cùng một nhịp phát hành. Ưu tiên sửa đúng ranh giới đó thay vì thêm lớp trung gian không làm giảm phụ thuộc.

## Kết luận

Liên kết triển khai xuất hiện khi một thay đổi ở một thành phần buộc thành phần khác phải sửa và phát hành cùng đợt do phụ thuộc vào phiên bản, schema, thư viện hoặc hợp đồng không ổn định. Có thể giảm phụ thuộc này bằng cách đóng gói chi tiết triển khai, công khai hợp đồng nghiệp vụ nhỏ, áp dụng Dependency Inversion và Dependency Injection, thay đổi API/schema theo giai đoạn tương thích, rồi kiểm thử hợp đồng tại ranh giới. Khi các phần có thể thay đổi và phát hành độc lập trong những tình huống thông thường, hệ thống sẽ dễ bảo trì và thích ứng hơn.
