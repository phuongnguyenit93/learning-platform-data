# Thay đổi schema khi nhiều bên đang dùng chung kiểu dữ liệu

Một kiểu dữ liệu dùng chung có thể giúp nhiều thành phần thống nhất cách trao đổi thông tin. Nhưng khi nhiều consumer cùng phụ thuộc vào một schema, một thay đổi tưởng như nhỏ có thể lan tới API, ứng dụng, job nền, báo cáo, event consumer và hệ thống đối tác. Đổi tên field, đổi kiểu dữ liệu hoặc chuyển một giá trị phẳng thành cấu trúc lồng nhau có thể làm một số consumer không biên dịch được, một số consumer đọc sai dữ liệu và một số consumer khác chỉ phát hiện lỗi khi chạy.

Tình huống này tập trung vào việc thay đổi schema của `CustomerProfile` đang được nhiều bên sử dụng. Nhóm cần chuyển trường địa chỉ dạng chuỗi sang cấu trúc `PostalAddress` có nhiều thành phần. Mục tiêu là tiến hóa schema mà vẫn giữ các consumer hiện tại hoạt động trong giai đoạn chuyển tiếp, sau đó loại bỏ hợp đồng cũ khi đã có bằng chứng không còn ai sử dụng.

Đây là bài toán liên kết lỏng ở ranh giới dữ liệu. Không thể chỉ sửa kiểu dữ liệu trong một thư viện rồi yêu cầu tất cả consumer cập nhật cùng lúc nếu chúng có lịch phát hành, owner hoặc khả năng triển khai khác nhau. Cần hiểu ai sở hữu dữ liệu, ai tiêu thụ contract, mức tương thích cần giữ, cách migration và cách quan sát việc chuyển đổi.

Sau bài học này, bạn có thể:

- Lập bản đồ consumer và dependency khi một schema được dùng chung.
- Phân biệt thay đổi source type, API schema, event schema và database schema.
- Đánh giá backward/forward compatibility của thay đổi.
- Chọn chiến lược additive change, expand-contract hoặc versioned contract.
- Lập kế hoạch chuyển đổi producer và consumer theo nhiều giai đoạn.
- Dùng contract test, telemetry và migration checks để xác minh an toàn.
- Xác định owner, rollback boundary và điều kiện loại bỏ schema cũ.

## 1. Tình huống: CustomerProfile được nhiều bên dùng chung

Một nền tảng thương mại điện tử có kiểu dữ liệu `CustomerProfile`. Kiểu này ban đầu được thiết kế đơn giản:

```java
public record CustomerProfile(
    String customerId,
    String displayName,
    String address,
    String email
) {}
```

`address` là một chuỗi tự do, ví dụ `"12 Nguyen Hue, Ben Nghe, District 1, HCMC"`. Trong thời gian đầu, định dạng này đáp ứng nhu cầu hiển thị. Sau đó, sản phẩm cần hỗ trợ:

- Chuẩn hóa địa chỉ theo quốc gia.
- Tách postal code, tỉnh/thành phố và dòng địa chỉ.
- Tính phí giao hàng theo vùng.
- Xuất hóa đơn với các thành phần địa chỉ riêng.
- Kết nối đối tác vận chuyển yêu cầu cấu trúc địa chỉ rõ ràng.

Nhóm đề xuất đổi `address: String` thành `postalAddress: PostalAddress`:

```java
public record PostalAddress(
    String line1,
    String line2,
    String locality,
    String administrativeArea,
    String postalCode,
    String countryCode
) {}

public record CustomerProfile(
    String customerId,
    String displayName,
    PostalAddress postalAddress,
    String email
) {}
```

Thay đổi này hợp lý về mặt mô hình dữ liệu, nhưng có thể phá các consumer đang đọc `address` như một chuỗi. Trước khi sửa, nhóm cần biết schema đang tồn tại ở những đâu và mỗi consumer dựa vào phần nào của nó.

## 2. Bản đồ các bên đang dùng schema

Trong tình huống này, `CustomerProfile` được sử dụng bởi nhiều thành phần:

| Consumer/producer | Cách sử dụng | Owner giả định | Khả năng cập nhật |
|---|---|---|---|
| Customer API | Trả profile cho web/mobile | Customer team | Phát hành độc lập theo ứng dụng |
| Checkout | Hiển thị và xác nhận địa chỉ giao hàng | Commerce team | Phát hành thường xuyên |
| Billing | In địa chỉ trên hóa đơn | Finance team | Theo lịch release riêng |
| Shipping adapter | Chuyển địa chỉ sang API vận chuyển | Logistics team | Phụ thuộc lịch đối tác |
| Analytics pipeline | Đọc event để phân tích vùng giao hàng | Data team | Job và consumer chạy liên tục |
| Support console | Tra cứu địa chỉ khách hàng | Support tools team | Có cửa sổ triển khai riêng |
| Partner integration | Nhận payload profile qua API | External partner | Không thể yêu cầu cập nhật tức thời |

Đây là ví dụ về nhiều consumer có quyền sở hữu và tốc độ triển khai khác nhau. Một thay đổi breaking được triển khai đồng thời có thể làm một hoặc nhiều bên ngừng hoạt động.

### Nhiệm vụ phân tích

Hãy lập danh sách consumer thực tế trước khi thay schema. Với mỗi consumer, ghi:

- Nó nhận dữ liệu qua thư viện, HTTP API, event, database view hay file export?
- Nó đọc field nào và dùng field đó cho quyết định gì?
- Nó có lưu bản sao hoặc biến đổi schema không?
- Ai sở hữu code và lịch triển khai?
- Có consumer bên ngoài tổ chức không?
- Có thể quan sát phiên bản/schema mà consumer đang dùng không?

Không giả định mọi consumer đều đọc mọi field. Một số chỉ hiển thị địa chỉ, số khác tách chuỗi bằng dấu phẩy, còn shipping adapter có thể cần mã quốc gia. Khác biệt này quyết định migration có thể diễn ra theo cách nào.

## 3. Phân biệt bốn lớp schema

Từ “schema dùng chung” có thể chỉ nhiều thứ khác nhau. Cần xác định chính xác lớp đang thay đổi vì mỗi lớp có cơ chế tương thích riêng.

| Lớp | Ví dụ | Consumer bị ảnh hưởng |
|---|---|---|
| Source type/shared library | Java record `CustomerProfile` trong artifact chung | Module biên dịch phụ thuộc artifact đó |
| API schema | JSON response của `GET /customers/{id}` | Web/mobile, partner và service gọi API |
| Event/message schema | `CustomerProfileUpdated` trên broker | Consumer event, data pipeline và job nền |
| Database schema | Bảng `customer_address` hoặc cột địa chỉ | Repository, query, report, ETL và migration |

Một thay đổi có thể đi qua nhiều lớp. Ví dụ, đổi field trong Java record có thể dẫn tới đổi JSON serializer, event payload và cách lưu database. Không nên kết luận “đã tương thích” chỉ vì code compile được; cần kiểm tra tất cả contract được công bố.

Trong phần còn lại, ta dùng `CustomerProfile` như khái niệm chung và chỉ rõ khi nào đang nói đến source type, API/event payload hoặc database.

## 4. Vì sao đổi trực tiếp field có thể gây tác động dây chuyền?

Giả sử producer đổi ngay:

```java
// Trước
String address;

// Sau
PostalAddress postalAddress;
```

Các tác động có thể xảy ra:

- Consumer Java không biên dịch vì gọi `profile.address()`.
- JSON client không tìm thấy key `address`.
- Consumer cũ nhận `null` hoặc giá trị mặc định vì serializer chỉ gửi `postalAddress`.
- Analytics SQL tiếp tục truy vấn `address` và tạo kết quả rỗng.
- Consumer có parser nghiêm ngặt từ chối field mới chưa biết.
- Event replay từ lịch sử có schema cũ trong khi consumer mới chỉ hiểu schema mới.
- Database migration xóa cột cũ trước khi job nền chuyển xong.
- Partner không thể nâng cấp đúng lịch nhưng vẫn nhận payload mới.

Điểm coupling không chỉ nằm ở một class Java. Nó nằm ở hợp đồng dữ liệu được chia sẻ qua nhiều ranh giới và thời điểm triển khai khác nhau.

## 5. Xác định mức tương thích cần giữ

Trước khi chọn migration, hãy trả lời các câu hỏi:

1. Consumer cũ có phải tiếp tục hoạt động với producer mới không?
2. Producer cũ có phải tiếp tục phục vụ consumer mới trong giai đoạn rollout không?
3. Có cần đọc được event hoặc record lịch sử không?
4. Consumer bên ngoài có thời hạn nâng cấp hay cam kết API không?
5. Có thể triển khai producer và consumer đồng thời hay phải rollout độc lập?
6. Có cần rollback producer sau khi một số consumer đã chuyển không?

Các khái niệm tương thích thường gặp:

- **Backward compatibility:** consumer mới vẫn đọc được dữ liệu do producer cũ tạo ra.
- **Forward compatibility:** consumer cũ có thể xử lý dữ liệu do producer mới tạo ra, thường cần bỏ qua field không biết hoặc có default rõ.
- **Full compatibility:** đáp ứng cả hai hướng trong phạm vi được định nghĩa.
- **Breaking change:** một hoặc nhiều consumer hợp lệ không thể tiếp tục hoạt động mà không thay đổi.

Những thuật ngữ này cần được gắn với định dạng và contract cụ thể. Một JSON parser có thể bỏ qua field lạ, nhưng một generated client hoặc schema validator có thể từ chối. Một thay đổi additive có thể an toàn với consumer này nhưng phá consumer khác nếu field mới là bắt buộc hoặc làm đổi semantics.

## 6. Đánh giá tính tương thích của từng kiểu thay đổi

| Thay đổi | Rủi ro thường gặp | Câu hỏi cần kiểm tra |
|---|---|---|
| Thêm field optional | Consumer strict schema có thể từ chối field lạ | Parser có bỏ qua unknown field không? |
| Thêm field required | Consumer cũ không cung cấp giá trị | Có default hoặc giai đoạn optional không? |
| Xóa field | Consumer cũ vẫn đọc field đó | Có telemetry chứng minh không còn usage không? |
| Đổi tên field | Consumer cũ không tìm thấy tên cũ | Có thể alias hoặc dual-publish không? |
| Đổi kiểu `String` sang object | Parser và code cũ không tương thích | Có thể thêm field mới song song không? |
| Đổi ý nghĩa field nhưng giữ tên | Consumer có thể chạy nhưng hiểu sai dữ liệu | Semantics có thay đổi và cần version mới không? |
| Thu hẹp giá trị enum | Consumer không biết giá trị mới | Có unknown/default handling không? |
| Đổi null thành empty/default | Logic nghiệp vụ có thể đổi | Absence và empty có ý nghĩa khác nhau không? |

Thay đổi semantics thường nguy hiểm hơn thay đổi cú pháp. Ví dụ, `address` vẫn là chuỗi nhưng trước đây chứa địa chỉ giao hàng, nay được đổi thành địa chỉ thanh toán. Mọi consumer vẫn parse thành công nhưng có thể dùng sai dữ liệu.

## 7. Chọn chiến lược: additive, expand-contract hay versioning

Không có một chiến lược phù hợp cho mọi thay đổi. Chọn theo mức độ breaking, khả năng rollout và số consumer.

| Chiến lược | Khi phù hợp | Điểm cần chú ý |
|---|---|---|
| Additive change | Thêm field tùy chọn hoặc capability mới | Field mới cần semantics/default rõ; consumer cũ phải xử lý unknown field |
| Expand-contract | Thay field/schema nhưng cần giai đoạn chuyển tiếp | Giữ cũ và mới song song, migrate consumer, chỉ xóa sau khi xác minh |
| Versioned contract | Thay đổi breaking hoặc semantics khác biệt lớn | Quản lý version, thời gian hỗ trợ và migration consumer |
| Consumer-specific model | Nhiều consumer có nhu cầu dữ liệu khác nhau | Mapping ở boundary; tránh một shared DTO phình to |

Với tình huống `address` đổi thành `postalAddress`, expand-contract thường là lựa chọn phù hợp nếu consumer không thể cập nhật cùng lúc. Nếu semantics mới khác sâu hoặc API công khai có cam kết dài hạn, versioned contract có thể cần thiết.

## 8. Kế hoạch expand-contract cho CustomerProfile

Một kế hoạch chuyển đổi an toàn có thể chia thành các giai đoạn.

### Giai đoạn 1 — Expand schema

Thêm `postalAddress` như field mới và tiếp tục cung cấp `address` cũ. Không xóa hoặc đổi nghĩa field cũ trong giai đoạn này.

```json
{
  "customerId": "cus-204",
  "displayName": "Nguyen An",
  "address": "12 Nguyen Hue, Ben Nghe, District 1, HCMC",
  "postalAddress": {
    "line1": "12 Nguyen Hue",
    "line2": null,
    "locality": "Ho Chi Minh City",
    "administrativeArea": "Ho Chi Minh City",
    "postalCode": "700000",
    "countryCode": "VN"
  },
  "email": "an@example.test"
}
```

Producer tạo cả hai biểu diễn từ một nguồn dữ liệu canonical. Tránh để hai field được chỉnh sửa độc lập vì chúng có thể lệch nhau.

### Giai đoạn 2 — Migrate consumer

Consumer mới đọc `postalAddress` khi có và có fallback sang `address` trong giai đoạn chuyển tiếp. Consumer được triển khai theo thứ tự đã thống nhất; mỗi owner xác nhận test và telemetry.

### Giai đoạn 3 — Chuyển producer và ghi nhận usage

Producer ưu tiên ghi/cung cấp cấu trúc mới. Theo dõi consumer nào còn đọc field cũ, kể cả batch job, export và partner. Không dựa vào việc code search không tìm thấy vì một số consumer có thể ở repository khác hoặc truy cập qua SQL.

### Giai đoạn 4 — Contract

Chỉ sau khi không còn consumer hợp lệ phụ thuộc `address`, xóa field cũ ở API/source type hoặc cột cũ ở database. Cập nhật schema registry, tài liệu và contract tests.

```mermaid
flowchart LR
    A[1. Expand: old + new] --> B[2. Consumers migrate]
    B --> C[3. Observe old-field usage]
    C --> D{All consumers migrated?}
    D -->|No| C
    D -->|Yes| E[4. Contract: remove old field]
```

Không nên gộp tất cả giai đoạn thành một release nếu consumer có lịch triển khai độc lập. Expand-contract tạo cửa sổ tương thích để producer và consumer tiến hóa không cần đồng bộ tuyệt đối.

## 9. Giữ một nguồn dữ liệu canonical

Khi cung cấp cả `address` và `postalAddress`, cần xác định dữ liệu nào là nguồn chuẩn. Nếu hai field có thể được cập nhật riêng, hệ thống có thể rơi vào trạng thái:

```json
{
  "address": "12 Nguyen Hue, HCMC",
  "postalAddress": {
    "line1": "99 Le Loi",
    "locality": "Ho Chi Minh City",
    "countryCode": "VN"
  }
}
```

Hai biểu diễn mâu thuẫn. Consumer cũ và mới sẽ đưa ra kết quả khác nhau.

Một nguyên tắc an toàn:

- Xác định một model canonical ở boundary sở hữu dữ liệu.
- Tạo legacy representation từ canonical model khi cần phục vụ consumer cũ.
- Không để consumer tự quyết định field nào đúng khi hai field xung đột.
- Ghi nhận nguồn gốc và thời điểm chuyển đổi nếu dữ liệu cũ thiếu thành phần.
- Định nghĩa hành vi khi không thể parse địa chỉ cũ thành cấu trúc mới.

Nếu producer phải hỗ trợ ghi từ cả consumer cũ và mới, cần có một quy tắc chuyển đổi thống nhất. Ví dụ, adapter nhận `address` cũ và chuyển thành canonical representation trước khi lưu; consumer mới gửi `postalAddress` và đi qua cùng validation. Không nên để hai đường ghi có semantics khác nhau.

## 10. Migration database: expand, backfill, verify, contract

Nếu địa chỉ được lưu trong database, migration có thể gồm:

1. Thêm cột hoặc bảng mới cho các thành phần địa chỉ, ban đầu cho phép null nếu dữ liệu cũ chưa chuyển.
2. Triển khai code có thể đọc cả cấu trúc cũ và mới.
3. Ghi dữ liệu mới vào canonical representation; nếu cần giữ cột cũ, tạo legacy projection từ cùng dữ liệu trong transaction hoặc cơ chế nhất quán.
4. Backfill dữ liệu lịch sử theo batch có giới hạn.
5. Đo số record chưa chuyển, record không parse được và số lần fallback.
6. Chuyển query/report/job sang cấu trúc mới.
7. Xác minh không còn reader/writer dùng cột cũ.
8. Contract: xóa cột/bảng cũ trong một migration riêng sau khi đã có bằng chứng.

Ví dụ schema minh họa:

```sql
-- Expand: thêm cấu trúc mới, chưa xóa cột cũ.
ALTER TABLE customer
    ADD COLUMN address_line1 VARCHAR(200),
    ADD COLUMN address_line2 VARCHAR(200),
    ADD COLUMN locality VARCHAR(120),
    ADD COLUMN administrative_area VARCHAR(120),
    ADD COLUMN postal_code VARCHAR(30),
    ADD COLUMN country_code CHAR(2);
```

Backfill cần idempotent và có thể tiếp tục sau khi dừng. Ví dụ, chỉ chuyển những record chưa có `country_code` và lưu trạng thái xử lý. Không chạy một câu update không giới hạn trên bảng lớn nếu có thể gây lock hoặc ảnh hưởng workload production.

Trước khi contract, xác minh:

- Số record cũ còn lại bằng 0 hoặc đã được xử lý theo chính sách rõ.
- Dữ liệu mới đáp ứng invariant bắt buộc.
- Không có query, view, trigger, stored procedure hoặc ETL còn đọc cột cũ.
- Backup/restore và rollback plan đã được kiểm tra.
- Phiên bản ứng dụng đang chạy không còn yêu cầu cột cũ.

## 11. Dual-write: dùng cẩn thận

Dual-write nghĩa là cập nhật hai biểu diễn hoặc hai nơi lưu cùng lúc. Đây có thể là giải pháp chuyển tiếp, nhưng tạo nguy cơ một lần ghi thành công và lần còn lại thất bại.

Ví dụ nguy hiểm:

```java
legacyRepository.saveAddress(customerId, legacyAddress);
structuredRepository.savePostalAddress(customerId, postalAddress);
```

Nếu lệnh đầu thành công nhưng lệnh sau lỗi, hai schema lệch nhau. Retry có thể tạo trạng thái khác nếu thao tác không idempotent.

Ưu tiên một nguồn dữ liệu canonical và tạo projection từ nguồn đó. Nếu hai nơi lưu thực sự cần được cập nhật, cần transaction chung nếu cùng database, hoặc outbox/event với retry, idempotency và reconciliation nếu qua hệ thống khác. Ghi nhận trạng thái đồng bộ và cách phát hiện sai lệch.

Dual-write không phải mặc định an toàn chỉ vì code gọi cả hai lệnh liên tiếp. Phải xác định failure mode và cách khôi phục.

## 12. Consumer migration: tolerant reader có giới hạn

Consumer có thể đọc schema cũ và mới trong giai đoạn chuyển đổi:

```java
PostalAddress resolveAddress(CustomerProfilePayload payload) {
    if (payload.postalAddress() != null) {
        return payload.postalAddress();
    }
    return legacyAddressParser.parse(payload.address());
}
```

Đây là tolerant reader có chủ đích: ưu tiên field mới, fallback field cũ. Cần định nghĩa:

- Khi cả hai field có giá trị nhưng khác nhau, field nào được ưu tiên?
- Nếu parse chuỗi cũ thất bại thì xử lý thế nào?
- Có log/metric cho fallback để biết consumer còn phụ thuộc schema cũ không?
- Fallback có thời hạn và điều kiện loại bỏ không?
- Consumer có thể phát lại dữ liệu lịch sử với schema cũ không?

Không nên giữ fallback vĩnh viễn mà không theo dõi. Fallback không có metric sẽ che giấu việc consumer chưa migration.

## 13. Consumer-specific model thay cho một DTO dùng chung quá rộng

Một shared type đôi khi trở thành hợp đồng quá lớn vì mỗi consumer cần một tập field khác nhau. `CustomerProfile` có thể chứa thông tin cho checkout, billing, support, analytics và partner dù không phải consumer nào cũng cần toàn bộ.

Hãy cân nhắc các model theo capability:

```java
public record ShippingAddress(
    String line1,
    String locality,
    String postalCode,
    String countryCode
) {}

public record BillingAddress(
    String legalName,
    String line1,
    String locality,
    String postalCode,
    String countryCode
) {}

public record CustomerSupportSummary(
    String customerId,
    String displayName,
    String maskedEmail,
    String formattedAddress
) {}
```

Các model này không nhất thiết phải trở thành ba bản sao lưu trữ. Chúng có thể là read model hoặc API contract riêng được tạo từ dữ liệu canonical. Mỗi consumer chỉ phụ thuộc vào thông tin cần thiết.

Đừng tách DTO chỉ để tránh mọi field dùng chung. Nếu nhiều consumer thực sự cần cùng một khái niệm ổn định và semantics giống nhau, một contract chung có thể phù hợp. Tách khi nhu cầu, quyền sở hữu hoặc nhịp thay đổi khác nhau.

## 14. Versioned API khi thay đổi là breaking

Nếu schema mới thay đổi semantics hoặc không thể hỗ trợ đồng thời với schema cũ, versioning có thể là lựa chọn rõ ràng hơn.

Ví dụ:

- `/v1/customers/{id}` trả `address` dạng chuỗi.
- `/v2/customers/{id}` trả `postalAddress` dạng object.

Versioning cần xác định:

- Thời gian hỗ trợ v1.
- Điều kiện sunset và thông báo cho consumer.
- Cách định tuyến và quan sát request theo version.
- Mapping giữa model canonical và từng version.
- Quy tắc bảo mật và authorization giống/khác nhau.
- Kế hoạch loại bỏ v1 sau khi consumer chuyển.

Không nên tạo version mới cho mọi field additive nhỏ nếu contract có thể tiến hóa tương thích. Ngược lại, đừng cố giữ một version duy nhất bằng cách thêm quá nhiều nhánh đặc biệt khiến semantics khó hiểu.

## 15. Event schema và dữ liệu lịch sử

Event khác API request/response vì event đã phát có thể được lưu lâu và replay lại. Nếu đổi schema `CustomerProfileUpdated`, consumer mới có thể phải xử lý cả event cũ.

Ví dụ event cũ:

```json
{
  "eventType": "CustomerProfileUpdated",
  "eventVersion": 1,
  "customerId": "cus-204",
  "address": "12 Nguyen Hue, HCMC"
}
```

Event mới:

```json
{
  "eventType": "CustomerProfileUpdated",
  "eventVersion": 2,
  "customerId": "cus-204",
  "postalAddress": {
    "line1": "12 Nguyen Hue",
    "locality": "Ho Chi Minh City",
    "countryCode": "VN"
  }
}
```

Các lựa chọn gồm:

- Thêm field optional vào event hiện tại nếu consumer có thể xử lý unknown/missing field và semantics không đổi.
- Dùng event version mới khi cấu trúc hoặc semantics breaking.
- Dùng upcaster/translator ở consumer để chuyển event lịch sử sang model nội bộ hiện tại.
- Giữ schema cũ trong thời gian replay/backfill và loại bỏ sau khi retention window kết thúc.

Không sửa nội dung event lịch sử một cách âm thầm nếu hệ thống dựa vào event immutability hoặc audit. Nếu cần diễn giải lại lịch sử, hãy dùng quy trình migration có thể truy vết.

## 16. Shared library: quản lý version và public API

Nếu `CustomerProfile` nằm trong một thư viện Java được nhiều module import, thay đổi record có thể làm consumer không biên dịch hoặc thay đổi JSON serialization. Một cách xử lý là phát hành version mới theo chính sách tương thích:

- Thêm field mới với default/constructor strategy rõ nếu có thể giữ source compatibility.
- Giữ constructor hoặc factory cũ trong giai đoạn chuyển tiếp nếu API công khai cần hỗ trợ.
- Đánh dấu accessor cũ deprecated trước khi loại bỏ.
- Công bố migration guide và thời điểm bỏ API cũ.
- Chạy compile test trên consumer fixture đại diện.
- Kiểm tra binary compatibility nếu consumer triển khai artifact đã biên dịch độc lập.

Với Java record, thêm component mới làm thay đổi canonical constructor và accessor set. Vì vậy, việc thêm field không phải lúc nào cũng là source-compatible đối với consumer đang gọi constructor theo vị trí. Có thể dùng factory/builder hoặc class có constructor overload để quản lý migration, nhưng cần cân nhắc tính đơn giản của model.

Không nên dùng một shared library chứa mọi DTO của toàn doanh nghiệp như cách duy nhất để chia sẻ dữ liệu. Nếu các module có nhịp thay đổi khác nhau, consumer-specific contract hoặc API module nhỏ có thể giảm coupling tốt hơn.

## 17. Contract test giữa producer và consumer

Contract test xác minh producer cung cấp schema/semantics mà consumer cần và consumer có thể xử lý payload theo hợp đồng. Trong giai đoạn chuyển đổi, cần kiểm tra các cặp phiên bản:

| Producer | Consumer | Câu hỏi |
|---|---|---|
| Cũ | Cũ | Hành vi hiện tại có được giữ? |
| Mới (old + new fields) | Cũ | Consumer cũ có bỏ qua field mới và tiếp tục đọc field cũ? |
| Mới | Mới | Consumer mới ưu tiên cấu trúc mới và xử lý fallback đúng? |
| Cũ | Mới | Consumer mới có đọc được dữ liệu lịch sử không? |
| Mới (new only) | Cũ | Chỉ được thử sau khi đã xác minh không còn consumer cũ |

Contract test cần bao gồm:

- Field required/optional và nullability.
- Format, enum và unknown field.
- Semantics của địa chỉ, mã quốc gia và postal code.
- Error behavior khi dữ liệu không hợp lệ.
- Backward/forward compatibility theo hướng đã cam kết.
- Payload thực tế được tạo bởi producer, không chỉ object fixture tự dựng.

Consumer-driven contract có ích khi nhiều consumer độc lập. Producer cần biết những field và semantics nào đang được consumer sử dụng, nhưng tránh để mỗi consumer buộc producer hỗ trợ mọi chi tiết nội bộ không được công bố.

## 18. Observability: biết ai còn dùng schema cũ

Không nên xóa field cũ chỉ vì đã merge code mới. Cần bằng chứng runtime rằng consumer đã chuyển.

Có thể thu thập:

- Số request/API client còn gọi version cũ.
- Số payload được serialize với field cũ.
- Số consumer/event handler còn đọc `address`.
- Tỷ lệ fallback từ `address` sang `PostalAddress`.
- Số record database chưa backfill hoặc không parse được.
- Số event lịch sử còn cần upcast.
- Lỗi validation/deserialization theo consumer version.
- Request từ partner theo client identity hoặc contract version.

Metric nên được gắn với consumer hoặc version theo cách không làm lộ dữ liệu cá nhân. Không ghi địa chỉ đầy đủ vào log để đo usage; chỉ cần đếm field access, fallback hoặc phiên bản contract.

Đặt điều kiện loại bỏ cụ thể, ví dụ: không có request v1 trong cửa sổ hỗ trợ đã công bố, không còn fallback legacy trong thời gian quan sát đủ dài, mọi consumer owner đã xác nhận, và không còn job/report truy cập cột cũ.

## 19. Rollout theo thứ tự producer và consumer

Thứ tự triển khai phụ thuộc vào việc producer và consumer có thể cùng hiểu cả hai schema hay không.

Với expand-contract, một trình tự thường an toàn là:

1. Mở rộng schema để producer và consumer có thể nhận biết field mới mà chưa xóa field cũ.
2. Triển khai consumer tolerant reader trước hoặc cùng giai đoạn với producer mở rộng, tùy contract.
3. Triển khai producer cung cấp cả hai biểu diễn.
4. Migrate consumer theo owner và xác nhận usage.
5. Chuyển nguồn ghi canonical sang cấu trúc mới.
6. Dừng ghi legacy khi không còn consumer cũ cần.
7. Theo dõi một cửa sổ ổn định.
8. Xóa legacy field/schema trong release riêng.

Với database, có thể cần thêm migration trước application rollout. Với event, cần giữ khả năng đọc lịch sử. Với partner API, cần thông báo và thời hạn version riêng. Không áp dụng một thứ tự duy nhất cho mọi lớp schema mà không kiểm tra dependency thực tế.

## 20. Rollback khi migration đang diễn ra

Một kế hoạch migration cần xác định rollback ở từng giai đoạn. Ví dụ:

- Nếu producer mới gặp lỗi, có thể quay lại producer cũ trong khi field mới vẫn tồn tại không?
- Nếu consumer mới đọc sai `postalAddress`, có thể chuyển lại fallback sang `address` không?
- Nếu backfill ghi dữ liệu sai, có thể chạy lại từ nguồn canonical hoặc khôi phục snapshot không?
- Nếu event v2 đã phát, consumer cũ có thể bỏ qua hay cần ngừng phát v2?
- Nếu cột cũ đã bị xóa, rollback application cũ còn khả thi không?

Vì vậy, contract step nên diễn ra sau cùng. Xóa cột hoặc field cũ làm rollback khó hơn; chỉ thực hiện khi đã xác nhận tất cả consumer và có kế hoạch khôi phục dữ liệu phù hợp.

Rollback không chỉ là redeploy binary cũ. Nếu dữ liệu đã được ghi theo schema mới mà code cũ không hiểu, cần reverse mapping hoặc giữ compatibility view. Xác định điều này trước khi rollout.

## 21. Ownership của shared schema

Một schema dùng chung cần owner chịu trách nhiệm cho semantics và tiến hóa. Nếu không ai sở hữu, mỗi consumer có thể hiểu field theo cách riêng.

Owner của contract nên:

- Công bố ý nghĩa field, format, nullability và invariant.
- Quản lý thay đổi additive/breaking và version policy.
- Duy trì schema registry hoặc tài liệu API/event nếu hệ thống dùng.
- Phối hợp với consumer owner trước khi loại bỏ field.
- Cung cấp contract tests và migration guide.
- Xác định thời gian hỗ trợ phiên bản cũ.

Consumer owner chịu trách nhiệm:

- Liệt kê cách sử dụng schema.
- Cập nhật parser/mapping và test.
- Xác nhận telemetry không còn sử dụng field cũ.
- Thông báo nếu cần thêm thời gian migration.

Owner của schema không nên buộc mọi consumer dùng chung một model nội bộ nếu nhu cầu khác nhau. Họ sở hữu contract được công bố, không nhất thiết sở hữu mọi representation mà consumer dùng bên trong.

## 22. Khi nào nên dùng shared type và khi nào nên tách model?

| Điều kiện | Shared type có thể phù hợp | Consumer-specific model có thể phù hợp |
|---|---|---|
| Semantics | Các bên hiểu field cùng một nghĩa | Cùng tên nhưng ý nghĩa khác nhau |
| Nhịp thay đổi | Các consumer cùng cần tiến hóa | Consumer có lịch release/owner khác nhau |
| Phạm vi field | Contract nhỏ, ổn định | DTO lớn, nhiều field chỉ một bên cần |
| Quyền sở hữu | Có owner rõ và quy trình versioning | Không có một owner chung cho mọi semantics |
| Thay đổi | Additive và tương thích được | Breaking change thường xuyên hoặc khác domain |
| Mapping | Gần như không cần chuyển đổi | Mỗi consumer cần projection riêng |

Không nên tách model chỉ để tránh một field được chia sẻ. Nếu `PostalAddress` là value object có semantics thống nhất, nhiều module có thể dùng chung contract nhỏ. Nhưng `ShippingAddress`, `BillingAddress` và `SupportAddressView` có thể khác nhau về dữ liệu bắt buộc, masking và quyền truy cập.

## 23. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Đổi tên/xóa field ngay một lần | Consumer cũ lỗi khi parse hoặc compile | Expand-contract hoặc versioning |
| Cho rằng thêm field luôn tương thích | Strict parser hoặc validator có thể từ chối | Kiểm tra behavior của từng consumer |
| Dual-write không có nguồn canonical | Hai schema có thể lệch nhau | Một nguồn chuẩn, transaction/outbox và reconciliation |
| Giữ fallback vĩnh viễn | Không biết consumer còn phụ thuộc legacy | Metric fallback và điều kiện loại bỏ |
| Chỉ search trong một repository | Bỏ sót partner, job và data pipeline | Consumer inventory theo owner và runtime telemetry |
| Backfill một lần không giới hạn | Lock, tải cao hoặc migration khó tiếp tục | Batch idempotent, checkpoint và rate limit |
| Xóa database column trước khi kiểm tra query | Report/job cũ bị lỗi | Kiểm kê reader/writer, contract trước |
| Dùng shared DTO cho mọi use case | Schema phình to và consumer coupling | Consumer-specific projection khi semantics khác |
| Chỉ test producer mới | Không chứng minh consumer cũ còn hoạt động | Compatibility matrix producer/consumer |

## 24. Kịch bản chi tiết: thay đổi schema địa chỉ theo từng giai đoạn

Một kế hoạch triển khai có thể được trình bày như sau.

### Trước thay đổi

- `CustomerProfile.address` là chuỗi.
- Customer API serialize field `address`.
- Checkout và support hiển thị chuỗi.
- Billing in chuỗi lên hóa đơn.
- Shipping adapter tự parse chuỗi để tạo request provider.
- Analytics job tách chuỗi bằng dấu phẩy.
- Partner tích hợp đọc `address` trong JSON.

### Thiết kế contract mới

`PostalAddress` có các field rõ ràng và quy tắc country-specific. `address` cũ được giữ trong thời gian chuyển tiếp và được tạo từ canonical structured address bằng một formatter có semantics xác định.

### Migration consumer

- Shipping adapter chuyển sang `PostalAddress` trước vì nó cần cấu trúc cho API vận chuyển.
- Billing xác nhận cách in từng thành phần địa chỉ.
- Checkout và support chuyển sang formatter hoặc field mới tùy nhu cầu hiển thị.
- Analytics cập nhật pipeline và backfill dữ liệu lịch sử.
- Partner được thông báo và có cửa sổ chuyển đổi; API v1 tiếp tục trả `address`.

### Contract

Chỉ sau khi telemetry cho thấy không còn consumer nội bộ đọc `address`, partner đã chuyển hoặc hết thời hạn hỗ trợ v1, và dữ liệu đã backfill/verify, nhóm mới loại bỏ field cũ khỏi contract tương ứng.

Không nhất thiết tất cả consumer phải dùng cùng `PostalAddress` object trong code. Mỗi boundary có thể map sang model riêng, miễn semantics nguồn được quản lý rõ.

## 25. Bài tập áp dụng cho tình huống

Hãy hoàn thành các nhiệm vụ sau dựa trên bối cảnh CustomerProfile.

### Nhiệm vụ A — Consumer inventory

Tạo bảng cho ít nhất sáu consumer/producer. Ghi source, schema channel, field được sử dụng, owner, release cadence và khả năng cập nhật.

### Nhiệm vụ B — Phân loại thay đổi

Đánh giá việc đổi `address: String` thành `postalAddress: object` đối với:

- Java shared library.
- JSON API.
- Event payload.
- Database schema.

Với mỗi lớp, nêu một trường hợp source/contract có thể tiếp tục hoạt động và một trường hợp có thể bị phá.

### Nhiệm vụ C — Vẽ dependency graph

Vẽ producer, consumer, shared type, database và event/API boundary. Đánh dấu consumer nội bộ và bên ngoài. Chỉ rõ node nào sở hữu schema và node nào chỉ tiêu thụ.

### Nhiệm vụ D — Lập migration plan

Viết các bước expand, migrate, observe và contract. Ghi thứ tự triển khai, dữ liệu canonical, cách backfill, fallback và điều kiện xóa field cũ.

### Nhiệm vụ E — Xác định test matrix

Chọn các cặp producer/consumer version cần kiểm tra. Viết test cho unknown field, missing field, null, dữ liệu địa chỉ không parse được và event lịch sử.

### Nhiệm vụ F — Định nghĩa rollback

Mô tả điều kiện dừng rollout, cách quay lại producer cũ và cách bảo vệ dữ liệu đã ghi theo schema mới.

### Nhiệm vụ G — Đặt tiêu chí hoàn tất

Đưa ra metric hoặc bằng chứng cho biết consumer đã chuyển hết: legacy field usage, fallback count, old API request, database reader/writer và partner confirmation.

## 26. Mẫu phiếu thiết kế migration

Bạn có thể dùng mẫu sau để trình bày quyết định:

```text
Schema/contract:
Owner:
Current version:
Proposed version:
Reason for change:

Producer(s):
Consumer(s):
External consumers:
Channels: source library / API / event / database / file

Compatibility required:
  - old producer -> new consumer:
  - new producer -> old consumer:
  - historical data/events:

Canonical data source:
Migration strategy: additive / expand-contract / versioned
Rollout order:
Backfill and validation:
Fallback behavior:
Observability signals:
Rollback conditions and procedure:
Contract/removal conditions:
Residual risks:
```

Mẫu này giúp các team thảo luận dựa trên contract và consumer thực tế thay vì chỉ xem một diff của DTO.

## 27. Tiêu chí đánh giá kết quả

| Tiêu chí | Đạt yêu cầu khi |
|---|---|
| Consumer inventory | Bao gồm consumer nội bộ, job, event và partner có liên quan |
| Schema classification | Phân biệt source, API, event và database schema |
| Compatibility analysis | Nêu rõ hướng backward/forward và trường hợp breaking |
| Ownership | Có owner của contract và trách nhiệm từng consumer |
| Migration plan | Có expand, consumer migration, observation và contract |
| Data correctness | Có canonical source, backfill verification và xử lý dữ liệu lỗi |
| Testing | Có contract/compatibility matrix và integration checks |
| Rollback | Nêu điều kiện dừng và bảo vệ dữ liệu sau khi đã ghi schema mới |
| Removal evidence | Có telemetry và xác nhận trước khi xóa field cũ |

Một phương án không cần dùng đúng expand-contract nếu có lý do chọn versioning hoặc consumer-specific model. Tuy nhiên, phải giải thích cách giữ consumer hợp lệ hoạt động trong quá trình chuyển đổi.

## 28. Ghi nhận residual risk

Ngay cả khi migration hoàn tất, có thể còn rủi ro:

- Event lịch sử vẫn dùng schema cũ và cần upcaster khi replay.
- Partner cũ còn được hỗ trợ qua API v1 trong một thời gian.
- Một số địa chỉ lịch sử thiếu postal code hoặc country code.
- Chuỗi địa chỉ cũ không thể parse chính xác thành các thành phần.
- Consumer cache giữ profile cũ sau khi producer đã chuyển.
- Data warehouse có bản sao chậm hơn nguồn chính.
- Rollback binary cũ không tương thích với database đã contract.

Ghi rõ owner, cách phát hiện và điều kiện xem lại cho từng rủi ro. Không tự động loại bỏ dữ liệu không parse được; cần chính sách sửa, giữ nguyên legacy value hoặc yêu cầu người dùng bổ sung.

## Ghi nhớ

Khi nhiều bên dùng chung một kiểu dữ liệu, thay đổi schema là thay đổi hợp đồng cộng tác. Trước khi sửa, hãy kiểm kê producer/consumer, kênh dữ liệu và owner; phân biệt source type, API, event và database schema; đánh giá backward/forward compatibility cùng semantics. Với thay đổi có thể chuyển tiếp, dùng expand-contract: mở rộng schema, migrate consumer, quan sát usage, rồi mới contract và xóa field cũ. Giữ một nguồn dữ liệu canonical, kiểm soát dual-write, backfill idempotent và fallback có metric. Dùng contract test cho các cặp version, giữ khả năng đọc dữ liệu lịch sử và lập rollback plan trước khi triển khai. Một shared type chỉ nên được dùng chung khi semantics và ownership thực sự chung; nếu nhu cầu khác nhau, consumer-specific model ở boundary có thể giảm coupling. Chỉ kết thúc migration khi có bằng chứng rằng consumer cũ đã chuyển và dữ liệu vẫn đúng.
