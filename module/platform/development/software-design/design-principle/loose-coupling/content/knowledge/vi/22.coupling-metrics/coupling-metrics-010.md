# Nhận diện việc giảm import nhưng tăng phụ thuộc cấu hình hoặc ngữ nghĩa

## Mục tiêu

Giảm số import hoặc xóa một dependency khỏi build graph thường được xem là dấu hiệu giảm coupling. Nhưng một thành phần có thể ít import hơn mà vẫn phụ thuộc chặt vào thành phần khác thông qua tên cấu hình, khóa registry, biến môi trường, schema dữ liệu, event topic, quy ước triển khai hoặc cách diễn giải một trường nghiệp vụ.

Ví dụ, Billing Service không còn import thư viện của Pricing Service sau khi chuyển sang đọc giá từ một endpoint chung. Tuy nhiên, hai bên vẫn phải thống nhất tên trường, đơn vị tiền tệ, thời điểm áp dụng giảm giá và ý nghĩa của trạng thái báo giá. Nếu Pricing đổi ý nghĩa của total mà Billing không biết, hệ thống vẫn hỏng dù build graph sạch hơn.

Vì vậy, **import ít hơn không đồng nghĩa với phụ thuộc ít hơn**. Đánh giá liên kết cần nhìn cả phụ thuộc tĩnh, phụ thuộc cấu hình, phụ thuộc giao thức, phụ thuộc dữ liệu và phụ thuộc ngữ nghĩa. Mục tiêu là làm các phụ thuộc cần thiết trở nên rõ ràng, có chủ sở hữu, có hợp đồng và có cách kiểm thử.

Sau bài học, bạn có thể:

- Phân biệt import coupling với các dạng phụ thuộc gián tiếp.
- Nhận diện phụ thuộc ẩn qua cấu hình, tên chuỗi, reflection, schema và quy ước vận hành.
- Phát hiện khi việc trừu tượng hóa làm mất thông tin kiểu nhưng không giảm nghĩa vụ phối hợp.
- Đánh giá coupling bằng nhiều góc nhìn thay vì chỉ đếm import.
- Làm rõ quyền sở hữu và phiên bản của cấu hình, API, event và dữ liệu.
- Kiểm thử các phụ thuộc cấu hình và ngữ nghĩa ở đúng ranh giới.
- Thiết kế lại để dependency tường minh, có validation và ít gây tác động dây chuyền hơn.

## 1. Import chỉ thể hiện một phần đồ thị phụ thuộc

Import trong mã nguồn cho thấy một thành phần tham chiếu trực tiếp kiểu hoặc hàm của thành phần khác. Đây là tín hiệu hữu ích vì compiler có thể phát hiện một số thay đổi không tương thích.

Ví dụ:

~~~java
import com.example.pricing.internal.LegacyPriceCalculator;

public final class CheckoutService {
    private final LegacyPriceCalculator calculator;
}
~~~

CheckoutService phụ thuộc trực tiếp vào một kiểu triển khai của Pricing. Nếu kiểu đó đổi package, constructor hoặc hành vi, consumer có thể phải sửa mã và build lại.

Một cách tách hợp đồng là định nghĩa port mà Checkout sở hữu:

~~~java
public interface PriceQuotePort {
    PriceQuote quote(Cart cart);
}

public final class CheckoutService {
    private final PriceQuotePort quotes;

    public CheckoutService(PriceQuotePort quotes) {
        this.quotes = quotes;
    }
}
~~~

Import từ implementation đã được loại khỏi application service. Đây có thể là cải thiện thực sự nếu port diễn đạt nhu cầu của Checkout và implementation có thể thay thế độc lập.

Tuy nhiên, nếu implementation được chọn bằng một chuỗi cấu hình, consumer vẫn phụ thuộc vào tên đó, cách cấu hình và ngữ nghĩa mà implementation cung cấp. Đồ thị import đã thay đổi; đồ thị cộng tác chưa chắc đã thay đổi tương ứng.

## 2. Nhìn coupling qua nhiều lớp phụ thuộc

Một đánh giá đầy đủ cần xem nhiều loại cạnh trong đồ thị:

| Loại phụ thuộc | Dấu hiệu thường gặp | Lỗi khi thay đổi |
|---|---|---|
| Source/import | Import class, gọi hàm hoặc kế thừa class | Compile error, sửa code consumer |
| Build/package | Dependency version, plugin, shared library | Build fail, phải nâng cấp cùng nhau |
| Configuration | Key, bean name, environment variable, feature flag | Startup fail hoặc chọn sai implementation |
| Runtime/protocol | URL, topic, route, header, serialization | Timeout, lỗi giao tiếp |
| Data/schema | Tên cột, field, kiểu, đơn vị, nullable | Đọc sai hoặc ghi sai dữ liệu |
| Semantic | Ý nghĩa status, total, event hoặc quy tắc thời gian | Hệ thống chạy nhưng cho kết quả sai |
| Operational | Thứ tự deploy, secret, quyền, lịch chạy | Phải phối hợp vận hành |
| Lifecycle | Ai tạo, đóng, retry hoặc sở hữu tài nguyên | Rò rỉ tài nguyên, lỗi khi shutdown |

Một thành phần có thể giảm source coupling nhưng tăng configuration coupling. Ví dụ, thay import implementation bằng plugin registry giúp compile độc lập, nhưng một khóa registry sai có thể chỉ bị phát hiện lúc ứng dụng khởi động hoặc khi request đi qua nhánh đó.

Cũng có trường hợp coupling thực sự giảm: hai bên thống nhất một hợp đồng ổn định, implementation có thể thay thế, cấu hình được kiểm tra và consumer không phải hiểu chi tiết nội bộ. Không nên xem mọi phụ thuộc gián tiếp là xấu; cần đánh giá chi phí thay đổi và khả năng phát hiện lỗi.

## 3. Phụ thuộc cấu hình là một hợp đồng

Cấu hình thường được xem là dữ liệu vận hành, nhưng nó có thể quyết định hành vi và kết nối giữa các thành phần. Những thứ sau đều có thể là một phần của hợp đồng:

- Tên bean hoặc tên implementation trong registry.
- Key chọn strategy hoặc plugin.
- URL, route, topic hoặc queue name.
- Environment variable và tên property.
- Feature flag và giá trị mặc định.
- Tên secret hoặc vị trí credential.
- Timeout, retry policy, giới hạn concurrency.
- Tên schema, database view hoặc bucket.
- Thứ tự ưu tiên giữa nhiều nguồn cấu hình.

Ví dụ, ứng dụng chọn adapter theo cấu hình:

~~~yaml
payment:
  provider: bank-transfer-v2
~~~

Nếu code chỉ tra cứu một map bằng chuỗi, lỗi đánh máy có thể không được phát hiện khi compile:

~~~java
PaymentPort paymentPort =
    registry.get(properties.provider());
~~~

Nếu key không tồn tại, lỗi có thể xuất hiện ở runtime. Nếu key tồn tại nhưng implementation có ngữ nghĩa khác, ứng dụng có thể chạy mà xử lý sai.

Cấu hình như vậy cần có chủ sở hữu, tập giá trị hợp lệ, quy tắc mặc định, validation và thông báo lỗi rõ. Thay đổi key cũng cần được quản lý giống thay đổi một API công khai nếu nhiều thành phần hoặc môi trường phụ thuộc vào nó.

## 4. Khi abstraction che import nhưng không che coupling

Một abstraction chỉ giảm coupling khi nó thay thế chi tiết dễ thay đổi bằng một hợp đồng có ý nghĩa và ổn định. Nếu abstraction chỉ chuyển phụ thuộc sang tên chuỗi, cấu hình hoặc giả định ngầm, coupling vẫn tồn tại nhưng khó nhìn thấy hơn.

Ví dụ ban đầu phụ thuộc trực tiếp:

~~~java
final class CheckoutService {
    private final RegionalPricingEngine pricing;

    CheckoutService(RegionalPricingEngine pricing) {
        this.pricing = pricing;
    }
}
~~~

Sau refactor, import được thay bằng interface và registry:

~~~java
final class CheckoutService {
    private final PricingPort pricing;

    CheckoutService(PricingPort pricing) {
        this.pricing = pricing;
    }
}
~~~

Interface là một cải thiện nếu nó biểu diễn đúng nhu cầu. Nhưng nếu ứng dụng bắt đầu phụ thuộc vào cấu hình như:

~~~yaml
checkout:
  pricing-mode: regional-v2
~~~

và chỉ có một implementation hiểu giá trị regional-v2, consumer vẫn phụ thuộc vào một quy ước lựa chọn. Nếu thay đổi tên hoặc ý nghĩa cấu hình buộc nhiều consumer cập nhật cùng lúc, việc tách interface chưa tạo ra độc lập thực sự.

Hãy hỏi:

1. Consumer có thể sử dụng port mà không biết implementation cụ thể không?
2. Ai sở hữu tập giá trị cấu hình hợp lệ?
3. Sai cấu hình được phát hiện khi startup hay chỉ khi chạy một nhánh nghiệp vụ?
4. Thay implementation có cần thay đổi consumer, deployment manifest hoặc secret không?
5. Hợp đồng có mô tả rõ semantics hay chỉ mô tả tên?
6. Có thể kiểm thử implementation thay thế bằng cùng một contract không?

## 5. Ví dụ: registry giảm import nhưng tăng phụ thuộc tên

Giả sử Notification Service dùng trực tiếp một adapter:

~~~java
final class NotificationService {
    private final SmtpNotificationSender sender;
}
~~~

Sau khi thêm plugin registry, service chỉ phụ thuộc interface:

~~~java
final class NotificationService {
    private final NotificationSender sender;
}
~~~

Điều này có thể giúp thay SMTP bằng provider khác. Nhưng nếu wiring dùng tên:

~~~yaml
notification:
  sender: smtp-primary
~~~

và registry được cấu hình:

~~~java
Map<String, NotificationSender> senders;
NotificationSender sender = senders.get(config.sender());
~~~

thì key smtp-primary trở thành hợp đồng cấu hình. Đổi tên bean, đổi key hoặc thiếu provider có thể làm ứng dụng khởi động thất bại.

Có thể làm phụ thuộc rõ hơn bằng cách:

- Dùng kiểu enum hoặc cấu trúc cấu hình có validation cho tập provider được hỗ trợ.
- Kiểm tra provider được chọn tồn tại ngay lúc startup.
- Báo lỗi chứa key, module và hướng khắc phục.
- Tránh fallback im lặng sang provider khác khi semantics khác nhau.
- Kiểm thử từng provider qua cùng NotificationSender contract.
- Ghi rõ ai được phép thêm, đổi hoặc retire provider key.

Nếu hệ thống chỉ có một provider ổn định và không có nhu cầu thay thế, registry động có thể tạo thêm phức tạp mà không đem lại lợi ích. Interface và plugin không tự động làm coupling thấp hơn.

## 6. Phụ thuộc ngữ nghĩa thường khó thấy hơn phụ thuộc cấu trúc

Hai thành phần có thể thống nhất cấu trúc dữ liệu nhưng hiểu khác nhau về ý nghĩa. Đây là một dạng coupling nguy hiểm vì build, schema validation và serialization đều có thể pass.

Ví dụ, một API trả:

~~~json
{
  "total": 250000,
  "currency": "VND",
  "status": "CONFIRMED"
}
~~~

Consumer cần biết:

- total đã bao gồm thuế hay chưa?
- total đã trừ khuyến mãi hay chưa?
- currency là mã ISO 4217 hay chuỗi nội bộ?
- CONFIRMED nghĩa là đơn đã đặt, đã thanh toán hay chỉ đã xác nhận thông tin?
- Giá trị được tính tại thời điểm request hay tại thời điểm đặt đơn?

Nếu provider đổi cách tính total nhưng giữ nguyên kiểu số, API vẫn hợp lệ về cấu trúc. Consumer có thể tính doanh thu sai mà không có exception.

Hợp đồng cần định nghĩa semantics: đơn vị, timezone, thời điểm hiệu lực, quy tắc làm tròn, trạng thái, tính nullable và điều kiện chuyển trạng thái. Khi ý nghĩa thay đổi, cần coi đó là thay đổi hợp đồng dù schema không đổi.

## 7. Ví dụ: event topic không import nhưng phụ thuộc ngữ nghĩa

Một consumer có thể subscribe topic bằng cấu hình:

~~~yaml
messaging:
  order-events-topic: order.lifecycle.v1
~~~

Nó không import class nào từ Order Service. Tuy vậy, nó phụ thuộc vào:

- Tên topic và quyền truy cập.
- Serialization format và schema.
- Event type được phát trên topic.
- Quy tắc partition và thứ tự.
- Event có được phát sau khi transaction commit không.
- Cách xử lý duplicate và replay.
- Ý nghĩa của mỗi event và thứ tự chuyển trạng thái.

Nếu producer đổi topic hoặc đổi nghĩa OrderPlaced mà không đổi schema, consumer có thể mất sự kiện hoặc cập nhật read model sai. Import graph không phản ánh dependency này.

Hãy công bố event contract, quản lý schema version, có consumer/provider verification và theo dõi việc sử dụng topic. Đổi topic cần chiến lược chuyển tiếp như dual publish có thời hạn, consumer subscribe song song và bằng chứng đã chuyển hết trước khi retire topic cũ.

## 8. Phụ thuộc qua biến môi trường và cấu hình triển khai

Một service có thể không import hạ tầng nhưng phụ thuộc vào biến môi trường được platform cung cấp:

~~~text
PAYMENT_API_URL
PAYMENT_API_TOKEN
PAYMENT_CONNECT_TIMEOUT_MS
PAYMENT_READ_TIMEOUT_MS
PAYMENT_MODE
~~~

Tên biến, kiểu dữ liệu, đơn vị và giá trị mặc định là một hợp đồng. Nếu code hiểu timeout theo mili giây nhưng manifest cung cấp giây, ứng dụng có thể chạy với timeout sai nhiều bậc độ lớn.

Một cấu hình có cấu trúc và validation giúp làm rõ hợp đồng:

~~~java
public record PaymentSettings(
    URI endpoint,
    Duration connectTimeout,
    Duration readTimeout,
    PaymentMode mode
) {
    public PaymentSettings {
        if (connectTimeout.isNegative() || connectTimeout.isZero()) {
            throw new IllegalArgumentException("connectTimeout must be positive");
        }
        if (readTimeout.isNegative() || readTimeout.isZero()) {
            throw new IllegalArgumentException("readTimeout must be positive");
        }
    }
}
~~~

Tại composition root, bind các biến môi trường thành kiểu rõ ràng rồi truyền vào adapter. Kiểm tra cấu hình bắt buộc ngay lúc startup. Không để logic nghiệp vụ tự đọc process environment ở nhiều nơi.

Cấu hình typed không loại bỏ coupling: service vẫn phụ thuộc vào ý nghĩa của endpoint, mode và timeout. Nó làm dependency tường minh, có validation và có thể kiểm thử.

## 9. Phụ thuộc qua database schema và data contract

Hai service có thể không chia sẻ code hoặc import nhưng vẫn đọc chung một bảng, view hoặc file. Khi schema đổi, cả hai cùng bị ảnh hưởng.

Ví dụ:

~~~mermaid
flowchart TD
    P[Order service] --> DB[(orders table)]
    R[Reporting service] --> DB
    F[Fulfillment service] --> DB
    P -. schema migration .-> DB
    DB -. column semantics affect .-> R
    DB -. column semantics affect .-> F
~~~

Reporting có thể phụ thuộc vào cột total, còn Fulfillment phụ thuộc vào delivery_status. Nếu Order Service đổi tên cột, kiểu hoặc ý nghĩa, consumer có thể hỏng dù không import package của Order.

Cách giảm coupling:

- Xác định service sở hữu schema và quyền thay đổi.
- Hạn chế consumer truy cập bảng nội bộ nếu dữ liệu có thể được cung cấp qua API hoặc event.
- Dùng read model riêng cho nhu cầu đọc khác nhau.
- Quản lý migration theo expand-contract để phiên bản cũ và mới cùng tồn tại.
- Định nghĩa đơn vị, nullable, retention và semantics của dữ liệu.
- Kiểm thử consumer với schema/version được hỗ trợ.

Không phải mọi hệ thống đều cần tách database vật lý. Điều quan trọng là quyền sở hữu dữ liệu và hợp đồng truy cập rõ ràng.

## 10. Cấu hình có thể tạo coupling theo môi trường

Một ứng dụng chạy được ở local nhưng lỗi ở staging vì mỗi môi trường có bộ config khác nhau. Đây là dấu hiệu hợp đồng cấu hình chưa được kiểm soát.

Ví dụ:

| Thuộc tính | Local | Staging | Rủi ro |
|---|---|---|---|
| payment.provider | sandbox | bank-v2 | Hai implementation có semantics khác |
| timeout | 5000 | 5 | Đơn vị không rõ |
| feature flag | enabled | missing | Default có thể thay đổi hành vi |
| topic | orders-local | orders-v1 | Consumer và producer lệch topic |
| tax.mode | inclusive | exclusive | Tổng tiền khác ngữ nghĩa |

Cần quản lý:

- Schema cấu hình và kiểu dữ liệu.
- Giá trị bắt buộc, mặc định và giá trị hợp lệ.
- Đơn vị đo và cách diễn giải.
- Sự khác nhau có chủ đích giữa môi trường.
- Secret reference và quyền truy cập.
- Owner của từng key.
- Kiểm thử cấu hình trước deploy và kiểm tra effective configuration sau deploy.

Không nên sao chép nguyên cấu hình local sang production nếu secret hoặc endpoint khác nhau. Nhưng cấu trúc và semantics của cấu hình cần nhất quán.

## 11. Đánh giá mức coupling thay vì chỉ đếm import

Import count có thể dùng để tìm xu hướng nhưng không đại diện đầy đủ cho coupling. Hãy kết hợp nhiều chỉ báo:

| Góc nhìn | Câu hỏi đo lường | Bằng chứng |
|---|---|---|
| Static | Có bao nhiêu dependency trực tiếp? | Import graph, module dependency |
| Configuration | Có bao nhiêu key ngoài module cần phối hợp? | Config inventory, owner, change history |
| Contract | Có bao nhiêu API/event/schema consumer dựa vào? | OpenAPI, AsyncAPI, schema registry, contract repo |
| Semantic | Có bao nhiêu giả định nghiệp vụ được chia sẻ? | Từ điển domain, decision record, contract assertion |
| Change | Một thay đổi thường sửa bao nhiêu module/service? | Git history, co-change analysis |
| Release | Có bao nhiêu lần phải deploy đồng thời? | Deployment history, release record |
| Runtime | Lỗi một dependency ảnh hưởng bao nhiêu luồng? | Trace, dependency map, incident review |
| Operations | Có bao nhiêu secret, permission, schedule hoặc config phải đổi cùng nhau? | Deployment manifest, runbook |

Có thể so sánh trước và sau refactor:

- Số import trực tiếp giảm bao nhiêu?
- Số key cấu hình mới tăng bao nhiêu?
- Số consumer phải biết tên implementation có giảm không?
- Contract có rõ hơn và được kiểm thử tự động không?
- Số repository phải sửa trong một thay đổi có giảm không?
- Số release phối hợp có giảm không?
- Một lỗi ở provider có còn lan sang consumer độc lập không?

Không cộng các con số này thành một điểm coupling duy nhất nếu chưa có trọng số phù hợp. Hãy dùng chúng để phát hiện sự dịch chuyển phụ thuộc và thảo luận tradeoff.

## 12. Phân biệt giảm coupling thật với chuyển chỗ coupling

Một refactor có thể làm import graph sạch hơn nhưng tăng phụ thuộc ở lớp khác. Hãy so sánh theo các tiêu chí:

| Trước refactor | Sau refactor | Đánh giá |
|---|---|---|
| Import implementation trực tiếp | Interface ổn định, adapter thay thế được, contract test rõ | Thường giảm coupling |
| Import implementation trực tiếp | Interface nhưng lựa chọn bằng string key không validate | Chuyển sang config coupling |
| Shared entity | JSON event có schema và semantics được version hóa | Có thể giảm compile coupling; vẫn cần quản lý contract |
| Gọi hàm trực tiếp | Đọc bảng dùng chung không có owner | Chuyển sang data coupling khó thấy hơn |
| Constructor có dependency rõ | Global service locator đọc context | Tăng hidden runtime coupling |
| Dependency được inject | Cấu hình có kiểu, validate startup và owner rõ | Làm dependency tường minh hơn |
| Dùng class cụ thể | Port nhỏ do consumer sở hữu và provider verify | Thường giảm coupling nếu semantics ổn định |

Cần đánh giá cả chi phí phối hợp. Nếu mỗi lần đổi tên một config key vẫn phải sửa 12 service, đó là coupling dù source import bằng không.

## 13. Làm cấu hình trở nên tường minh và có kiểm soát

Một số nguyên tắc giúp giảm rủi ro từ configuration coupling:

1. **Có schema:** xác định tên, kiểu, đơn vị và phạm vi giá trị.
2. **Có owner:** biết module hoặc nhóm nào quyết định semantics của key.
3. **Validate sớm:** lỗi cấu hình phải được phát hiện khi startup hoặc trong CI.
4. **Không fallback mơ hồ:** giá trị không hợp lệ không nên âm thầm chọn implementation khác.
5. **Có version khi cần:** thay đổi không tương thích cần migration hoặc version key rõ.
6. **Có tài liệu:** giải thích mục đích và tương tác giữa các key.
7. **Có test:** kiểm tra binding, default, profile và cấu hình bắt buộc.
8. **Không rải key:** tập trung binding ở composition root hoặc adapter.
9. **Phân biệt secret và config:** secret có quyền truy cập và vòng đời riêng.
10. **Quan sát giá trị hiệu lực:** log an toàn các setting không nhạy cảm để chẩn đoán môi trường.

Ví dụ kiểm tra tập provider hợp lệ:

~~~java
public enum PaymentProviderId {
    BANK_TRANSFER,
    CARD_PROCESSOR
}

public record PaymentProviderConfig(PaymentProviderId provider) {}
~~~

Khi cấu hình không thuộc enum, binding thất bại sớm thay vì đợi đến khi request thanh toán đầu tiên được xử lý. Với plugin động, có thể dùng registry nhưng cần kiểm tra đầy đủ key và báo lỗi rõ.

## 14. Làm rõ phụ thuộc ngữ nghĩa bằng contract và vocabulary

Các thành phần cần dùng chung một ngôn ngữ cho những khái niệm có ảnh hưởng đến kết quả nghiệp vụ.

Ví dụ, nếu các service cùng trao đổi trạng thái payment, cần định nghĩa rõ:

- AUTHORIZED: ngân hàng đã cấp phép nhưng tiền chưa chắc đã được thu.
- CAPTURED: khoản tiền đã được thu.
- SETTLED: giao dịch đã được đối soát theo quy trình thanh toán.
- REFUNDED: khoản tiền đã được hoàn theo phạm vi xác định.

Nếu consumer hiểu AUTHORIZED là đã thu tiền, coupling ngữ nghĩa tồn tại dù mọi schema đều hợp lệ.

Có thể bảo vệ semantics bằng:

- Tên event và field mô tả rõ sự thật nghiệp vụ.
- Tài liệu định nghĩa thuật ngữ và chuyển trạng thái.
- Contract test kiểm tra giá trị có ý nghĩa.
- Ví dụ payload đại diện cho tình huống biên.
- Versioning khi ý nghĩa thay đổi.
- Consumer test xác nhận cách diễn giải.
- Review thay đổi có sự tham gia của owner nghiệp vụ.

Không nên dùng một enum chung cho mọi bounded context nếu cùng tên nhưng ý nghĩa khác nhau. Khi hai miền có cách hiểu khác, hãy ánh xạ qua adapter thay vì giả định chúng tương đương.

## 15. Kiểm thử các phụ thuộc không thể thấy qua import

Một chiến lược kiểm thử nên bao phủ nhiều lớp:

**Build và architecture test**

- Phát hiện dependency trực tiếp không mong muốn.
- Bảo vệ hướng phụ thuộc giữa domain, application và adapter.
- Kiểm tra module không import implementation nội bộ.

**Configuration test**

- Bind config mẫu và kiểm tra kiểu.
- Xác nhận key bắt buộc, default và đơn vị.
- Xác nhận provider/strategy được chọn tồn tại.
- Kiểm tra ứng dụng fail-fast khi cấu hình sai.
- Kiểm tra profile của các môi trường được hỗ trợ.

**Contract test**

- Kiểm tra API request/response.
- Kiểm tra event schema và semantics.
- Xác nhận consumer cũ và mới có thể cùng tồn tại.
- Kiểm tra thay đổi config hoặc topic có kế hoạch chuyển tiếp.

**Integration test**

- Kiểm tra wiring thực tế, database mapping, serialization và broker.
- Kiểm tra timeout, retry, authentication và quyền truy cập.
- Xác nhận cấu hình được áp dụng như dự kiến.

**End-to-end và operational test**

- Kiểm tra luồng quan trọng qua nhiều service.
- Xác nhận rollout theo thứ tự không tạo khoảng thời gian không tương thích.
- Kiểm tra dashboard, alert và runbook có thể nhận diện sai cấu hình.

Không cần biến mọi config key thành một test độc lập. Ưu tiên những key chọn implementation, định tuyến traffic, thay đổi semantics hoặc ảnh hưởng dữ liệu.

## 16. Quy trình review một refactor giảm import

Khi một pull request tuyên bố giảm coupling bằng cách xóa import hoặc shared library, hãy review theo trình tự:

1. **Xác định dependency cũ:** consumer đang phụ thuộc vào kiểu, API hoặc semantics nào?
2. **Xác định dependency mới:** import được thay bằng port, config, protocol, schema hay convention nào?
3. **Tìm hidden key:** có string key, environment variable, bean name, topic hoặc class name mới không?
4. **Kiểm tra semantics:** provider và consumer có cùng hiểu dữ liệu, trạng thái, đơn vị và thời điểm không?
5. **Kiểm tra ownership:** ai có quyền đổi contract hoặc config?
6. **Kiểm tra failure mode:** lỗi config được phát hiện lúc nào và tác động đến phạm vi nào?
7. **Kiểm thử thay thế:** có thể thay implementation mà không sửa consumer không?
8. **Kiểm thử tương thích:** phiên bản cũ và mới có thể cùng chạy trong rollout không?
9. **Đo co-change:** các thay đổi tương lai có cần sửa nhiều module hơn không?
10. **Đánh giá lợi ích ròng:** tổng chi phí build, config, test, deploy và vận hành có giảm không?

Ví dụ bảng review:

| Tiêu chí | Trước | Sau | Câu hỏi cần xác nhận |
|---|---|---|---|
| Import | Consumer import class cụ thể | Consumer import port | Port có do consumer sở hữu không? |
| Config | Không có selector | Có provider key | Key có typed và validated không? |
| Semantics | Dùng method cụ thể | Dùng response/event chung | Ngữ nghĩa có được tài liệu hóa không? |
| Testing | Unit test implementation | Contract và config test | Có test đúng ranh giới không? |
| Release | Nâng cấp library cùng nhau | Deploy độc lập dự kiến | Phiên bản cũ có coexist không? |
| Operations | Dependency thể hiện trong build | Endpoint/secret/topic config | Owner và runbook đã rõ chưa? |

## 17. Những sai lầm thường gặp

**Đếm import rồi kết luận coupling đã giảm.** Import chỉ thể hiện dependency tĩnh. Hãy kiểm tra cả cấu hình, schema, runtime và semantics.

**Chuyển mọi dependency thành string key.** Compiler không còn giúp kiểm tra tên, và lỗi có thể chỉ xuất hiện lúc runtime. Dùng kiểu rõ, validation và startup checks.

**Tạo interface nhưng vẫn buộc consumer biết implementation.** Nếu consumer phải chọn tên provider hoặc hiểu chi tiết của nó, abstraction chưa che được thay đổi.

**Dùng cấu hình để truyền quy tắc nghiệp vụ phức tạp.** Nhiều key tương tác làm semantics khó kiểm tra. Đưa chính sách nghiệp vụ vào mô hình có kiểu và hợp đồng rõ.

**Cho rằng JSON hoặc event schema là hợp đồng đầy đủ.** Cấu trúc hợp lệ không bảo đảm ý nghĩa đúng. Định nghĩa đơn vị, trạng thái, thời điểm và quy tắc xử lý.

**Dùng default im lặng khi config sai.** Ứng dụng có thể chạy với provider hoặc mode không mong muốn. Fail-fast hoặc fallback chỉ khi semantics được cho phép.

**Tách code nhưng giữ shared database không có owner.** Coupling chuyển từ source sang schema và migration. Quản lý quyền sở hữu và contract dữ liệu.

**Không kiểm thử cấu hình môi trường.** Local pass nhưng production sai do key, đơn vị hoặc secret khác. Kiểm tra effective configuration và deployment manifest.

**Tạo abstraction và registry quá mức.** Số lớp tăng nhưng khả năng thay đổi không tăng. Chỉ trừu tượng hóa điểm biến động có thật.

**Không theo dõi co-change và release coordination.** Số import có thể giảm trong khi mỗi thay đổi vẫn cần nhiều nhóm phối hợp. Đo lịch sử thay đổi và release thực tế.

## Kết luận

Giảm import chỉ làm giảm một phần phụ thuộc tĩnh. Một thành phần vẫn có thể bị khóa vào thành phần khác qua key cấu hình, tên provider, endpoint, schema, event topic, đơn vị dữ liệu hoặc ý nghĩa nghiệp vụ. Hãy lập bản đồ dependency theo nhiều lớp, làm rõ owner và semantics của từng hợp đồng, validate cấu hình sớm và kiểm thử cả cấu trúc lẫn hành vi. Một refactor chỉ thực sự giảm coupling khi consumer có thể thay đổi hoặc thay thế provider với ít phối hợp hơn, và tổng chi phí build, cấu hình, kiểm thử, phát hành cùng vận hành giảm theo.
