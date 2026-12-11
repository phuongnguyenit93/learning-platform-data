# Giảm bề mặt công khai và số chi tiết bên sử dụng phải biết

Mỗi phương thức, kiểu dữ liệu, trường cấu hình, sự kiện và quy tắc lỗi mà một thành phần công khai đều có thể trở thành điều mà bên sử dụng dựa vào. Khi bề mặt công khai quá rộng, consumer phải biết nhiều chi tiết để gọi đúng, dễ phụ thuộc vào cách triển khai và khó thích ứng khi thành phần thay đổi.

Thiết kế liên kết lỏng cần một hợp đồng đủ rõ để cộng tác nhưng chỉ công khai những gì consumer thực sự cần. Giảm bề mặt công khai giúp thu hẹp số quyết định mà thành phần khác phải biết, giảm số điểm có thể thay đổi và giữ quyền kiểm soát triển khai ở nơi sở hữu nó.

Sau bài học, người học có thể xác định bề mặt API, phân biệt hợp đồng cần thiết với chi tiết nội bộ, thiết kế thao tác và kiểu dữ liệu vừa đủ, tránh làm lộ hạ tầng hoặc mô hình lưu trữ, và kiểm thử ranh giới theo góc nhìn consumer.

## 1. Bề mặt công khai là gì?

Bề mặt công khai (*public surface* hoặc *public API surface*) là tập hợp những phần của một thành phần mà consumer có thể nhìn thấy và sử dụng. Tùy cấp độ, bề mặt này có thể bao gồm:

- Các lớp, interface, hàm, phương thức và constructor được công khai.
- Kiểu tham số, kiểu trả về, DTO, enum và exception.
- Trường dữ liệu, property, collection và hằng số.
- Endpoint HTTP, tên trường JSON, mã trạng thái và giao thức.
- Event, message schema, topic và quy tắc phiên bản.
- Cấu hình, biến môi trường, command-line option và hành vi mặc định.
- Quy tắc về thứ tự gọi, timeout, retry, tính nguyên tử và các lỗi có thể xảy ra.

Một API có thể có ít phương thức nhưng vẫn có bề mặt phụ thuộc lớn nếu mỗi phương thức yêu cầu nhiều kiểu dữ liệu nội bộ hoặc nhiều quy tắc ngầm. Ngược lại, một API có vài thao tác rõ ràng, kiểu dữ liệu ổn định và ngữ nghĩa được mô tả tốt có thể dễ sử dụng hơn.

Hãy xem bề mặt công khai như một hợp đồng. Khi consumer bắt đầu dựa vào một chi tiết, chi tiết đó trở thành một ràng buộc tương thích. Nếu sau này đổi tên, xóa hoặc thay đổi ý nghĩa, nhóm phát triển có thể phải sửa nhiều consumer.

## 2. Vì sao cần giảm số chi tiết consumer phải biết?

### 2.1. Giảm phụ thuộc vào quyết định triển khai

Consumer chỉ cần biết cách yêu cầu một hành vi và hiểu kết quả. Nếu API bắt consumer biết hệ thống dùng bảng nào, cache nào, SDK nào hoặc thuật toán nào, một thay đổi triển khai sẽ lan qua ranh giới.

Ví dụ, `InventoryService` nên cung cấp thao tác `reserve(sku, quantity)`. Consumer không cần biết số lượng được lưu trong `Map`, bảng `stock_balance` hay dịch vụ quản lý kho từ xa.

### 2.2. Giảm chi phí học và sử dụng API

Một API với nhiều phương thức gần giống nhau, nhiều tùy chọn hiếm dùng và nhiều trạng thái ngầm khiến consumer khó biết nên gọi gì. API nhỏ, có tên gọi theo mục đích và hợp đồng rõ ràng giúp người sử dụng tập trung vào nghiệp vụ.

### 2.3. Giảm rủi ro khi thay đổi

Mỗi kiểu, phương thức hoặc trường công khai có thể có nhiều consumer. Thu hẹp bề mặt công khai làm giảm số điểm cần duy trì tương thích và giảm phạm vi kiểm tra khi thay đổi.

### 2.4. Tăng khả năng thay thế implementation

Nếu consumer chỉ phụ thuộc vào một hợp đồng nhỏ, thành phần có thể thay đổi cơ sở dữ liệu, thư viện, cấu trúc dữ liệu hoặc nhà cung cấp mà không buộc consumer sửa theo.

## 3. Phân biệt hợp đồng cần thiết và chi tiết nội bộ

Trước khi công khai một phần tử API, hãy hỏi: “Consumer cần biết điều gì để hoàn thành công việc của nó?” và “Điều gì chỉ là lựa chọn triển khai của thành phần cung cấp?”

| Thông tin | Thường thuộc hợp đồng công khai | Thường nên giữ nội bộ |
|---|---|---|
| Nghiệp vụ | Thao tác giữ hàng, tính giá, xác nhận đơn | Các bước thuật toán cụ thể để thực hiện thao tác |
| Dữ liệu | Mã hàng, số lượng, kết quả giữ hàng | Tên bảng, khóa cache, cấu trúc collection |
| Lỗi | Không đủ hàng, dữ liệu đầu vào không hợp lệ, kết quả có thể thử lại | Exception riêng của ORM hoặc SDK nếu không phải cam kết nghiệp vụ |
| Hạ tầng | Bảo đảm về tính nhất quán, thời gian phản hồi nếu hợp đồng cần | Loại database, connection pool, HTTP client |
| Cấu hình | Những lựa chọn consumer thực sự cần điều khiển | Cờ nội bộ, ngưỡng kỹ thuật và cấu hình triển khai riêng |
| Vận hành | Ngữ nghĩa retry hoặc idempotency nếu consumer phải dựa vào | Cách bố trí thread, thuật toán backoff hoặc chi tiết logging |

Ranh giới không phải lúc nào cũng giống nhau. Một API thư viện có thể cần công khai tùy chọn thuật toán để người dùng lựa chọn; một service nghiệp vụ thường không nên buộc consumer điều khiển các bước kỹ thuật bên trong. Hãy quyết định dựa trên nhu cầu thực tế và khả năng thay đổi của từng thông tin.

## 4. Ví dụ: API rộng làm lộ nhiều chi tiết

Giả sử ứng dụng bán hàng có service kho với API như sau:

```java
class InventoryService {
    public Map<String, Integer> getStockMap() {
        // Trả về cấu trúc lưu trữ nội bộ.
        return stockRepository.loadAllAsMap();
    }

    public void updateStockRow(
        String tableName,
        String skuColumn,
        String quantityColumn,
        String sku,
        int quantity
    ) {
        // Consumer phải biết cấu trúc bảng và cách ghi dữ liệu.
        stockRepository.updateRow(
            tableName, skuColumn, quantityColumn, sku, quantity
        );
    }
}
```

Consumer phải biết tồn kho được biểu diễn bằng `Map`, hiểu tên bảng và cột, đồng thời tự quyết định cách cập nhật số lượng. API không mô tả rõ hành vi nghiệp vụ và cho phép nhiều consumer tự triển khai quy tắc giữ hàng. Nếu thay schema hoặc thêm quy tắc chống giữ vượt số lượng, mọi nơi sử dụng có thể phải thay đổi.

API còn công khai nhiều tham số kỹ thuật không thuộc nhu cầu của consumer. Những tham số đó biến chi tiết triển khai thành một phần của hợp đồng.

## 5. Thiết kế lại API theo nhu cầu consumer

Có thể thu hẹp hợp đồng thành một thao tác có ý nghĩa nghiệp vụ:

```java
record ReservationRequest(String sku, int quantity) {}

record ReservationResult(
    boolean accepted,
    int remainingQuantity
) {}

interface InventoryPort {
    ReservationResult reserve(ReservationRequest request);
}
```

Implementation giữ cấu trúc lưu trữ bên trong:

```java
class InventoryService implements InventoryPort {
    private final StockRepository stockRepository;

    InventoryService(StockRepository stockRepository) {
        this.stockRepository = stockRepository;
    }

    @Override
    public ReservationResult reserve(ReservationRequest request) {
        if (request == null || request.sku() == null
                || request.sku().isBlank() || request.quantity() <= 0) {
            throw new IllegalArgumentException("Yêu cầu giữ hàng không hợp lệ");
        }

        return stockRepository.reserveAtomically(
            request.sku(), request.quantity()
        );
    }
}
```

Consumer chỉ cần yêu cầu giữ hàng và xử lý kết quả. `InventoryService` sở hữu quy tắc đầu vào và gọi repository để cập nhật nhất quán. Repository có thể dùng câu lệnh SQL có điều kiện, transaction hoặc một cơ chế lưu trữ khác mà không làm thay đổi hợp đồng `InventoryPort`.

Hợp đồng cần mô tả thêm điều gì xảy ra khi không đủ hàng, mã hàng không tồn tại hoặc hệ thống tạm thời không sẵn sàng. Nếu `accepted=false` có nhiều ý nghĩa khác nhau, có thể dùng kết quả có trạng thái rõ ràng hoặc kiểu lỗi miền nghiệp vụ phù hợp. Mục tiêu là consumer biết đủ để phản ứng đúng mà không cần biết chi tiết nội bộ.

## 6. Giảm số lựa chọn và tham số không cần thiết

### 6.1. Ưu tiên thao tác theo mục đích nghiệp vụ

Một phương thức như `reserve` thể hiện ý định tốt hơn một phương thức chung chung như `updateStock`. Tên thao tác theo nghiệp vụ giúp consumer biết kết quả nào được bảo đảm và tránh phải tự kết hợp nhiều bước kỹ thuật.

Nếu có nhiều thao tác công khai như `loadStock`, `lockRow`, `decrement`, `saveHistory`, consumer có thể phải biết thứ tự gọi và chi tiết transaction. Hãy cân nhắc gom chuỗi thao tác thuộc cùng một quy tắc vào một hành vi cấp cao.

### 6.2. Chỉ nhận dữ liệu cần thiết

Không yêu cầu consumer truyền toàn bộ entity hoặc object lớn nếu thao tác chỉ cần một vài giá trị. Ví dụ, nếu tính phí chỉ cần `planId` và `billingPeriod`, một API nhận toàn bộ `CustomerEntity` có thể làm lộ nhiều trường và phụ thuộc vào mô hình persistence.

Ngược lại, không nên tách một yêu cầu thành quá nhiều tham số rời rạc nếu chúng luôn đi cùng nhau và có ý nghĩa như một khái niệm nghiệp vụ. Một request object nhỏ có thể làm hợp đồng dễ đọc hơn.

### 6.3. Tránh tham số điều khiển nội bộ

Các tham số như tên bảng, tên cột, loại cache, tên transaction manager hoặc lớp serializer thường là chi tiết của implementation. Chỉ công khai chúng khi consumer thực sự là người cấu hình năng lực đó, chẳng hạn một thư viện hạ tầng tổng quát.

### 6.4. Cẩn trọng với cấu hình và cờ boolean

Một phương thức có nhiều cờ boolean như `process(order, true, false, true)` khiến consumer phải nhớ ý nghĩa từng cờ và tổ hợp hợp lệ. Có thể thay bằng thao tác chuyên biệt hoặc kiểu cấu hình có tên rõ ràng khi các lựa chọn thực sự thuộc hợp đồng.

Không tạo một tùy chọn công khai chỉ để né một quyết định nội bộ. Mỗi tùy chọn làm tăng số trạng thái và tổ hợp cần kiểm thử, tài liệu hóa và duy trì tương thích.

## 7. Không làm lộ kiểu dữ liệu và lỗi của hạ tầng

Một hợp đồng có thể trông nhỏ nhưng vẫn gắn consumer với nhà cung cấp nếu kiểu dữ liệu công khai lấy trực tiếp từ SDK hoặc ORM.

Ví dụ, API trả về `HibernatePersistentCollection`, `VendorPaymentException` hoặc entity có lazy-loading có thể buộc consumer hiểu công nghệ triển khai. Khi đổi ORM hoặc nhà cung cấp thanh toán, các consumer phải sửa theo.

Hãy chuyển đổi kiểu hạ tầng ở adapter:

```java
record PaymentRequest(String orderId, long amountInCents) {}
record PaymentReceipt(String paymentId, PaymentStatus status) {}

interface PaymentPort {
    PaymentReceipt charge(PaymentRequest request);
}
```

Adapter chuyển đổi kiểu nội bộ sang kiểu của nhà cung cấp và ánh xạ lỗi kỹ thuật thành kết quả hoặc lỗi thuộc hợp đồng:

```java
class VendorPaymentAdapter implements PaymentPort {
    private final VendorPaymentClient client;

    VendorPaymentAdapter(VendorPaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentReceipt charge(PaymentRequest request) {
        try {
            VendorChargeResponse response = client.charge(
                request.orderId(), request.amountInCents()
            );
            return new PaymentReceipt(
                response.reference(), mapStatus(response.status())
            );
        } catch (VendorUnavailableException ex) {
            throw new PaymentTemporarilyUnavailableException(ex);
        }
    }
}
```

Consumer chỉ cần hiểu `PaymentPort`, `PaymentRequest`, `PaymentReceipt` và lỗi được cam kết. Adapter giữ kiến thức về SDK và chuyển đổi nó tại một nơi.

Không nên che giấu lỗi đến mức consumer không thể phản ứng đúng. Nếu consumer cần phân biệt từ chối thanh toán, dữ liệu không hợp lệ và dịch vụ tạm thời không khả dụng, hợp đồng cần biểu diễn các trường hợp đó rõ ràng.

## 8. Giảm bề mặt công khai ở cấp module và dịch vụ

### 8.1. Chỉ export API cần thiết của module

Trong một module, hãy giới hạn các package hoặc namespace được phép truy cập từ bên ngoài. Những lớp hỗ trợ nội bộ nên giữ phạm vi truy cập nội bộ. Nếu ngôn ngữ hoặc hệ thống build hỗ trợ khai báo module export, chỉ export package thuộc hợp đồng.

### 8.2. Dùng facade hoặc port khi có nhiều chi tiết bên dưới

Facade có thể cung cấp một điểm vào đơn giản cho một nhóm thao tác có liên quan. Port định nghĩa hợp đồng mà logic nghiệp vụ cần; adapter hiện thực hợp đồng bằng database, SDK hoặc dịch vụ ngoài. Cả hai giúp giảm số kiểu mà consumer cần biết.

### 8.3. Tránh để lộ mô hình persistence

Không nên trả trực tiếp ORM entity hoặc database row qua API nghiệp vụ nếu consumer không cần các trường và hành vi persistence. Dùng DTO hoặc kiểu kết quả được thiết kế theo hợp đồng để tách vòng đời API khỏi schema.

### 8.4. Giữ sự kiện ở mức ý nghĩa nghiệp vụ

Event công khai nên mô tả điều đã xảy ra, ví dụ `OrderPlaced`, cùng những dữ liệu consumer cần. Tránh công bố event như `OrderTableRowUpdated` nếu đó chỉ là chi tiết lưu trữ. Tên và schema event có thể được nhiều consumer sử dụng lâu dài, nên mọi trường đều cần có ý nghĩa và chính sách tương thích.

## 9. Dependency Inversion và Dependency Injection

**Dependency Inversion** giúp logic cấp cao phụ thuộc vào abstraction phản ánh nhu cầu của nó. Ví dụ, `CheckoutService` phụ thuộc vào `PaymentPort`, còn `VendorPaymentAdapter` phụ thuộc vào SDK. Hợp đồng `PaymentPort` không nên chứa kiểu dữ liệu hoặc exception riêng của SDK.

**Dependency Injection** cung cấp implementation cho consumer, thường qua constructor. Ở môi trường production, composition root có thể truyền `VendorPaymentAdapter`; trong kiểm thử, có thể truyền fake `PaymentPort`.

Hai kỹ thuật này giúp giảm số chi tiết consumer phải biết khi abstraction được thiết kế nhỏ và có ý nghĩa. Không cần tạo interface cho mọi lớp. Hãy tạo abstraction tại ranh giới có khả năng thay đổi, có nhiều implementation hoặc cần kiểm thử độc lập.

## 10. Giảm bề mặt công khai mà vẫn giữ API dễ sử dụng

Một API quá nhỏ hoặc quá chung chung cũng có thể gây khó khăn. Nếu consumer phải gọi nhiều thao tác cấp thấp, tự kết hợp quy tắc hoặc truyền một chuỗi cờ khó hiểu, bề mặt công khai tuy ít nhưng gánh nặng kiến thức vẫn cao.

Hãy đánh giá API theo cả số lượng phần tử và độ phức tạp mà consumer phải hiểu:

- **Số lượng:** bao nhiêu phương thức, kiểu dữ liệu, tùy chọn và trường được công khai?
- **Độ liên quan:** mỗi phần tử có phục vụ một nhu cầu thực tế của consumer không?
- **Số khái niệm:** consumer cần hiểu bao nhiêu trạng thái, thứ tự gọi và quy tắc ngầm?
- **Mức độ ổn định:** phần tử công khai có khả năng thay đổi thường xuyên không?
- **Khả năng khám phá:** tên và tài liệu có giúp consumer chọn đúng thao tác không?
- **Tính nhất quán:** các thao tác có dùng chung quy ước về lỗi, null, timeout và kết quả không?

Một facade có thể giảm số lời gọi nhưng không nên che đi những khác biệt nghiệp vụ quan trọng. Một API nên đơn giản ở phía consumer nhưng vẫn thể hiện trung thực các bảo đảm và kết quả mà consumer cần biết.

## 11. Kiểm thử bề mặt công khai

Kiểm thử ranh giới nên xác minh cả tính đúng đắn của hợp đồng và việc consumer không phụ thuộc vào chi tiết nội bộ.

1. **Kiểm thử consumer bằng fake:** thay adapter thật bằng fake của port để kiểm tra logic nghiệp vụ không cần khởi tạo SDK hoặc database.
2. **Kiểm thử hợp đồng provider:** xác minh implementation đáp ứng đầu vào, kết quả, lỗi và bảo đảm đã công bố.
3. **Kiểm thử tương thích:** chạy consumer hiện tại với phiên bản provider mới trong các tình huống thay đổi hợp đồng.
4. **Kiểm tra API công khai:** rà soát kiểu dữ liệu, exception, package và endpoint được export; phát hiện kiểu hạ tầng hoặc trường nội bộ bị lộ.
5. **Kiểm thử thay implementation:** thay cấu trúc lưu trữ hoặc adapter trong kiểm thử để xác nhận consumer vẫn hoạt động qua cùng hợp đồng.

Khi thay đổi API, hãy phân loại thay đổi:

| Loại thay đổi | Ví dụ | Cách xử lý |
|---|---|---|
| Bổ sung tương thích | Thêm trường tùy chọn có mặc định hợp lý | Có thể phát hành độc lập nếu consumer cũ bỏ qua trường mới |
| Thay đổi ngữ nghĩa | Giữ kiểu trả về nhưng đổi quy tắc làm tròn | Cần kiểm thử consumer vì hành vi có thể thay đổi |
| Phá vỡ tương thích | Xóa phương thức hoặc đổi kiểu bắt buộc | Cần giai đoạn chuyển tiếp hoặc phiên bản hợp đồng mới |
| Thay đổi nội bộ | Đổi `HashMap` sang database sau cùng hợp đồng | Consumer không cần sửa nếu hành vi cam kết không đổi |

## 12. Quy trình rà soát và thu hẹp API

Khi một thành phần có bề mặt công khai lớn, hãy thực hiện theo trình tự:

1. **Liệt kê phần tử đang công khai.** Bao gồm phương thức, kiểu dữ liệu, trường, endpoint, event, cấu hình và lỗi.
2. **Xác định consumer và mục đích sử dụng.** Ghi lại ai dùng phần tử nào và dùng để hoàn thành công việc gì.
3. **Phân loại hợp đồng và chi tiết nội bộ.** Xác định trường, kiểu hoặc thao tác nào chỉ phản ánh implementation.
4. **Thiết kế thao tác theo nhu cầu.** Gom các bước kỹ thuật thuộc cùng một quy tắc vào hành vi nghiệp vụ phù hợp.
5. **Tách kiểu hạ tầng ở adapter.** Chuyển DTO, exception và giao thức của nhà cung cấp thành kiểu hợp đồng nội bộ.
6. **Thu hẹp quyền truy cập.** Giữ lớp và package nội bộ không được export; loại bỏ setter hoặc API không cần thiết sau khi xác minh consumer.
7. **Bổ sung kiểm thử hợp đồng.** Bảo đảm consumer dựa trên những điều được cam kết, không dựa trên cấu trúc nội bộ.
8. **Di chuyển consumer theo giai đoạn.** Nếu phải xóa API đã được sử dụng, cung cấp thời gian chuyển đổi và theo dõi việc ngừng sử dụng.

Không xóa một phần tử chỉ vì không thấy tham chiếu trong cùng repository. Consumer có thể nằm ở ứng dụng khác, script vận hành hoặc tích hợp bên ngoài. Hãy xác minh phạm vi sử dụng trước khi loại bỏ hợp đồng.

## 13. Checklist tự đánh giá

- Consumer có thể hoàn thành công việc qua một số thao tác nghiệp vụ rõ ràng không?
- API có để lộ tên bảng, cấu trúc collection, SDK, ORM entity hoặc exception riêng không?
- Consumer có phải biết thứ tự gọi nội bộ hoặc tự kết hợp nhiều bước để giữ một bất biến không?
- Mỗi tham số và tùy chọn công khai có lý do sử dụng rõ ràng không?
- Hợp đồng có mô tả kết quả, lỗi, timeout, retry và tính nhất quán khi consumer cần dựa vào không?
- Có thể thay implementation mà không sửa consumer không?
- Các kiểu và package nội bộ có được giữ ngoài bề mặt export không?
- Đã xác minh consumer trước khi xóa hoặc thay đổi phần tử API chưa?

Nếu consumer phải biết nhiều về cách thành phần cung cấp hoạt động, hãy tìm phần quyết định triển khai đang bị lộ và chuyển nó vào bên trong ranh giới. Nếu API quá ít thông tin khiến consumer phải tự thực hiện quy tắc, hãy bổ sung một hợp đồng nghiệp vụ phù hợp thay vì buộc consumer truy cập nội bộ.

## Kết luận

Giảm bề mặt công khai giúp hạn chế số hợp đồng và số quyết định triển khai mà consumer phải biết. Hãy công khai thao tác theo nhu cầu nghiệp vụ, giữ kiểu dữ liệu và lỗi của hạ tầng ở adapter, kiểm soát package và trạng thái nội bộ, đồng thời mô tả rõ kết quả và bảo đảm mà consumer cần dựa vào. Kết hợp abstraction, Dependency Inversion, Dependency Injection và kiểm thử hợp đồng giúp thành phần thay đổi cách thực hiện với ít tác động dây chuyền hơn, trong khi API vẫn đủ rõ và dễ sử dụng.
