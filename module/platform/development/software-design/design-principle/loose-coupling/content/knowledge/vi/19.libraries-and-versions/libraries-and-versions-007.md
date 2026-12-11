# Lập kế hoạch thay đổi hợp đồng và ngừng hỗ trợ

Một thư viện hoặc module dùng chung có thể được nhiều ứng dụng phụ thuộc. Khi nhà phát triển đổi tên phương thức, thay kiểu dữ liệu, sửa semantics hoặc loại bỏ một khả năng, tác động không chỉ nằm trong repository của thư viện. Các consumer có thể không biên dịch được, chạy sai hành vi hoặc phải triển khai đồng loạt trong một khoảng thời gian ngắn.

Vì vậy, thay đổi hợp đồng cần có kế hoạch. Một kế hoạch tốt xác định ai đang sử dụng hợp đồng, mức độ tương thích cần giữ, cách giới thiệu API mới, thời gian ngừng hỗ trợ API cũ, điều kiện loại bỏ và cách xác minh consumer đã di chuyển. Mục tiêu là để thư viện tiếp tục phát triển trong khi các thành phần phụ thuộc có đủ thời gian và thông tin để thích nghi.

Trong thiết kế liên kết lỏng, hợp đồng công khai là ranh giới cộng tác. Ranh giới càng được sử dụng rộng thì thay đổi càng cần được quản trị cẩn thận. Bài học này trình bày cách phân loại thay đổi, dùng versioning, deprecation, migration adapter, kiểm thử tương thích và chính sách end-of-life để giảm tác động dây chuyền.

## 1. Hợp đồng nào cần được quản lý?

Hợp đồng không chỉ là danh sách phương thức Java. Một consumer có thể phụ thuộc vào nhiều khía cạnh:

- **Source contract:** tên kiểu, phương thức, tham số, generic, modifier và package mà mã nguồn consumer biên dịch dựa vào.
- **Binary contract:** chữ ký bytecode, class/interface, method descriptor và các kiểu mà chương trình đã biên dịch liên kết khi chạy.
- **Behavioral contract:** ý nghĩa của thao tác, điều kiện đầu vào, kết quả, lỗi, side effect, thứ tự và cam kết idempotency.
- **Data contract:** schema, tên trường, kiểu, đơn vị, giá trị mặc định, enum và quy tắc serialize/deserialize.
- **Protocol contract:** endpoint, HTTP method, status code, header, message name, event schema và semantics giao nhận.
- **Operational contract:** timeout, retry, giới hạn lưu lượng, thời gian hỗ trợ, yêu cầu cấu hình và vòng đời tài nguyên.

Ví dụ, đổi tên phương thức `findById()` là thay đổi source contract và có thể phá binary contract. Giữ nguyên tên nhưng đổi ý nghĩa từ "trả về bản ghi đã xác nhận" thành "trả về bản ghi mới nhất kể cả bản nháp" là thay đổi behavioral contract. Đổi trường `amount` từ đơn vị cent sang đơn vị tiền chính là thay đổi data contract, dù kiểu Java vẫn là `long`.

Một thay đổi có thể giữ tương thích ở một khía cạnh nhưng phá ở khía cạnh khác. Vì vậy, trước khi công bố phiên bản mới, hãy xác định consumer đang dựa vào cam kết nào và kiểm tra đủ các khía cạnh liên quan.

## 2. Lập danh mục consumer trước khi thay đổi

Không thể lập kế hoạch ngừng hỗ trợ nếu không biết ai đang dùng API. Trước khi sửa hợp đồng, hãy lập danh mục consumer từ các nguồn có sẵn:

- Các module trong cùng repository.
- Ứng dụng và service dùng dependency đã phát hành.
- Các dự án khác trong tổ chức.
- Plugin, extension hoặc integration do đối tác duy trì.
- Job, script hoặc công cụ vận hành gọi API.
- Các consumer đang dùng phiên bản cũ nhưng vẫn còn được hỗ trợ.

Với mỗi consumer, ghi nhận phiên bản đang dùng, chủ sở hữu, mức độ quan trọng, cách triển khai và khả năng nâng cấp. Không nên chỉ dựa vào số lượt tải thư viện: số liệu tải không chứng minh một ứng dụng cụ thể đã nâng cấp hay đã ngừng sử dụng.

Ví dụ một bảng kiểm kê:

| Consumer | Phiên bản hiện tại | Chủ sở hữu | Mức độ quan trọng | Khả năng di chuyển |
|---|---:|---|---|---|
| Order API | 2.4.x | Nhóm Commerce | Cao | Có thể nâng trong sprint |
| Billing Worker | 2.1.x | Nhóm Finance | Cao | Cần kiểm thử tích hợp |
| Reporting Job | 1.8.x | Nhóm Data | Trung bình | Đang ít được triển khai |
| Partner Connector | 2.0.x | Nhóm Integration | Cao | Cần thông báo và thời gian phối hợp |

Danh mục nên có ngày xác minh và người chịu trách nhiệm cập nhật. Nếu chưa biết một consumer có còn hoạt động hay không, hãy đánh dấu trạng thái chưa xác định thay vì tự coi nó đã ngừng sử dụng.

## 3. Phân loại mức độ tương thích của thay đổi

Trước khi chọn version, phân loại tác động của thay đổi.

| Loại thay đổi | Ví dụ | Rủi ro thường gặp |
|---|---|---|
| Bổ sung tương thích | Thêm phương thức mới không bắt buộc; thêm endpoint mới | Consumer cũ thường tiếp tục chạy, nhưng cần xem default và semantics |
| Thay đổi nội bộ | Tối ưu thuật toán không đổi hành vi quan sát được | Rủi ro thấp nếu hợp đồng thực sự giữ nguyên |
| Thay đổi source | Đổi tên class hoặc chữ ký phương thức | Consumer cần sửa và biên dịch lại |
| Thay đổi binary | Xóa method hoặc thay descriptor | Ứng dụng đã biên dịch có thể lỗi lúc liên kết hoặc chạy |
| Thay đổi hành vi | Đổi quy tắc tính phí hoặc xử lý lỗi | Code vẫn chạy nhưng kết quả nghiệp vụ có thể khác |
| Thay đổi dữ liệu/giao thức | Đổi đơn vị, schema hoặc mã trạng thái | Consumer có thể đọc sai dữ liệu hoặc không xử lý được message |
| Loại bỏ khả năng | Xóa endpoint, method hoặc phiên bản cũ | Consumer chưa di chuyển bị gián đoạn |

Không phải mọi thay đổi cộng thêm đều tương thích. Ví dụ, thêm một giá trị enum có thể làm consumer dùng switch exhaustive hoặc deserialize theo danh sách cho phép bị lỗi. Thêm một phương thức abstract vào interface có thể khiến implementation của consumer không biên dịch hoặc không còn đáp ứng hợp đồng. Một default method có thể giữ khả năng biên dịch nhưng hành vi mặc định vẫn cần được đánh giá.

Hãy đánh giá tác động trên consumer thực tế, không chỉ nhìn vào diff của thư viện.

## 4. Dùng versioning để truyền đạt mức độ thay đổi

Semantic Versioning (SemVer) là một quy ước phổ biến cho thư viện có API công khai:

- **MAJOR:** thay đổi không tương thích với hợp đồng đã công bố.
- **MINOR:** bổ sung chức năng theo cách tương thích ngược.
- **PATCH:** sửa lỗi tương thích, không chủ đích thay đổi API công khai.

Ví dụ, phiên bản `3.4.2` có major là 3, minor là 4 và patch là 2. Khi thêm một API mới tương thích, thư viện có thể phát hành `3.5.0`. Khi sửa lỗi trong cùng hợp đồng, có thể phát hành `3.4.3`. Khi loại bỏ API cũ hoặc thay đổi không tương thích, cần phát hành major mới như `4.0.0`.

SemVer chỉ có ý nghĩa nếu nhóm định nghĩa và tuân thủ chính sách tương thích. Một thư viện có thể cần quy ước riêng cho schema event, plugin API hoặc API chưa ổn định. Hãy ghi rõ phạm vi mà version áp dụng: artifact, API, wire protocol hay toàn bộ sản phẩm.

Không nên tăng major cho mọi thay đổi nội bộ, cũng không nên phát hành minor cho một thay đổi hành vi làm consumer cũ xử lý sai. Version phải phản ánh mức độ thay đổi thực tế mà consumer cần chuẩn bị.

## 5. Ưu tiên thay đổi theo hướng mở rộng trước khi loại bỏ

Khi có thể, hãy tiến hóa hợp đồng qua các bước tương thích:

1. Bổ sung khả năng mới mà không phá cách dùng cũ.
2. Cập nhật implementation để hỗ trợ cả đường cũ và đường mới trong thời gian chuyển tiếp.
3. Chuyển consumer sang API mới.
4. Đánh dấu API cũ deprecated và cung cấp hướng dẫn di chuyển.
5. Theo dõi mức sử dụng API cũ và xác nhận consumer đã chuyển.
6. Chỉ loại bỏ API cũ trong phiên bản và thời điểm đã công bố.

Ví dụ, API cũ trả về một chuỗi địa chỉ giao hàng:

~~~java
public interface ShippingAddressProvider {
    String getAddress(OrderId orderId);
}
~~~

API mới cần biểu diễn nhiều trường rõ ràng hơn:

~~~java
public record DeliveryAddress(
        String recipient,
        String street,
        String city,
        String postalCode,
        String countryCode) {
}
~~~

Có thể thêm phương thức mới trong giai đoạn chuyển tiếp:

~~~java
public interface ShippingAddressProvider {
    @Deprecated(since = "3.2", forRemoval = true)
    String getAddress(OrderId orderId);

    DeliveryAddress getDeliveryAddress(OrderId orderId);
}
~~~

Trong ví dụ thực tế, cần bảo đảm implementation cũ và mới dùng cùng nguồn dữ liệu và semantics tương đương. Không nên để API cũ tự phân tích chuỗi từ API mới nếu việc phân tích có thể làm mất thông tin.

Khi consumer đã chuyển, major tiếp theo có thể loại bỏ `getAddress()`. Hãy giữ hướng dẫn migration và ví dụ thay thế để người dùng không phải tự suy luận.

## 6. Dùng deprecation như một giai đoạn chuyển tiếp có chủ đích

Deprecation thông báo rằng một API không còn được khuyến nghị và có thể bị loại bỏ trong tương lai. Nó không đồng nghĩa API đã bị xóa hoặc lập tức không an toàn.

Trong Java có thể dùng `@Deprecated`:

~~~java
/**
 * @deprecated Use {@link #getDeliveryAddress(OrderId)}.
 * Removal is planned for version 4.0.
 */
@Deprecated(since = "3.2", forRemoval = true)
public String getAddress(OrderId orderId) {
    return addressFormatter.toLegacyString(
            getDeliveryAddress(orderId));
}
~~~

Các thành phần quan trọng của một thông báo deprecation:

- API nào bị deprecated.
- Lý do và vấn đề cần giải quyết.
- API hoặc cách làm thay thế.
- Ví dụ chuyển đổi.
- Phiên bản bắt đầu deprecation.
- Phiên bản dự kiến loại bỏ hoặc điều kiện kết thúc hỗ trợ.
- Những khác biệt hành vi mà consumer cần xử lý.

Không nên chỉ thêm annotation mà không có tài liệu. IDE có thể hiển thị cảnh báo, nhưng người dùng vẫn cần biết phải chuyển sang đâu và liệu API cũ có thể tiếp tục hoạt động trong bao lâu.

`forRemoval = true` biểu thị ý định loại bỏ trong tương lai. Chỉ đặt cờ này khi đã có kế hoạch và lộ trình hợp lý. Nếu chưa xác định thời điểm, có thể đánh dấu deprecated và ghi rõ trạng thái trong tài liệu phát hành, sau đó cập nhật khi quyết định loại bỏ được chốt.

## 7. Cung cấp adapter hoặc facade để giảm chi phí di chuyển

Trong giai đoạn chuyển tiếp, có thể giữ API cũ dưới dạng facade hoặc adapter chuyển tiếp sang hợp đồng mới.

~~~java
public final class LegacyShippingAddressProvider {
    private final ShippingAddressProviderV2 current;

    public LegacyShippingAddressProvider(
            ShippingAddressProviderV2 current) {
        this.current = current;
    }

    @Deprecated(since = "3.2", forRemoval = true)
    public String getAddress(OrderId orderId) {
        DeliveryAddress address =
                current.getDeliveryAddress(orderId);

        return String.join(
                ", ",
                address.street(),
                address.city(),
                address.countryCode());
    }
}
~~~

Adapter có thể giúp consumer cũ tiếp tục hoạt động trong thời gian nâng cấp. Nhưng cần đánh giá việc chuyển đổi có mất thông tin hay thay đổi semantics không. Nếu API cũ không thể biểu diễn đầy đủ dữ liệu mới, tài liệu phải nói rõ giới hạn và consumer cần chuyển đổi để dùng hết khả năng mới.

Không nên duy trì hai implementation độc lập của cùng một quy tắc. Nếu API cũ và mới cùng xử lý nghiệp vụ, hãy dùng một nguồn logic chung và để facade chuyển đổi tại biên. Điều này giảm nguy cơ hai đường code lệch nhau.

Facade chuyển tiếp nên có thời hạn hoặc điều kiện kết thúc. Nếu giữ vô thời hạn, thư viện sẽ phải duy trì nhiều hợp đồng, tăng chi phí kiểm thử và làm chậm thay đổi sau này.

## 8. Áp dụng Expand–Migrate–Contract cho thay đổi lớn

Với API được nhiều service sử dụng, có thể áp dụng chiến lược **Expand–Migrate–Contract**:

- **Expand:** bổ sung schema hoặc API mới trong khi vẫn giữ đường cũ.
- **Migrate:** chuyển từng consumer sang đường mới và xác minh hành vi.
- **Contract:** loại bỏ đường cũ sau khi không còn consumer cần nó.

Ví dụ, một service thay trường `customer_name` bằng cấu trúc `customer`:

~~~json
{
  "customer_name": "An",
  "customer": {
    "display_name": "An",
    "customer_id": "CUS-102"
  }
}
~~~

Trong giai đoạn expand, producer có thể phát cả trường cũ và mới. Consumer được cập nhật để đọc trường mới, đồng thời vẫn xử lý payload cũ nếu chính sách yêu cầu. Sau khi các consumer đã di chuyển, producer có thể ngừng phát trường cũ trong một phiên bản hoặc giai đoạn đã công bố.

Quy trình này cần xác định rõ nguồn dữ liệu chuẩn trong thời gian chuyển tiếp. Nếu producer ghi hai trường độc lập, chúng có thể lệch nhau. Nên tạo cả hai từ cùng một nguồn hoặc có quy tắc đồng bộ rõ ràng.

Với thay đổi database, cần đặc biệt cẩn thận về thứ tự triển khai: schema mới phải được mở rộng trước, ứng dụng mới được triển khai, dữ liệu được backfill và chỉ sau khi mọi consumer không còn đọc trường cũ mới được contract. Không nên xóa cột ngay trong cùng đợt triển khai đầu tiên nếu ứng dụng cũ vẫn có thể chạy.

## 9. Lập mốc thời gian ngừng hỗ trợ (EOL)

End-of-Life (EOL) là thời điểm một phiên bản, API hoặc khả năng không còn được hỗ trợ theo chính sách đã công bố. Trước EOL, có thể có giai đoạn bảo trì, chỉ nhận sửa lỗi nghiêm trọng hoặc chỉ nhận bản vá bảo mật.

Một lịch trình có thể gồm:

| Giai đoạn | Trạng thái | Việc cần làm |
|---|---|---|
| Announcement | Thông báo kế hoạch | Nêu lý do, API thay thế, phiên bản và mốc thời gian |
| Deprecation | Cảnh báo sử dụng API cũ | Thêm annotation, migration guide và ví dụ |
| Migration window | Hỗ trợ song song | Theo dõi consumer, hỗ trợ nâng cấp, xử lý blocker |
| End of support | Ngừng bảo trì đường cũ | Công bố giới hạn hỗ trợ và phương án tiếp tục dùng |
| Removal | Xóa API cũ | Loại bỏ trong major hoặc phiên bản phá vỡ tương thích đã định |

Khoảng thời gian cần phù hợp với mức độ quan trọng và chu kỳ triển khai của consumer. Một thư viện nội bộ được dùng bởi vài module có thể cần thời gian ngắn hơn một SDK công khai được nhiều khách hàng tích hợp. Không nên chọn một mốc EOL chỉ dựa trên ngày phát hành của thư viện mà không xem xét khả năng nâng cấp thực tế.

Thông báo EOL nên nêu rõ:

- Phiên bản hoặc API bị ảnh hưởng.
- Ngày bắt đầu deprecation và ngày EOL.
- Phiên bản thay thế được khuyến nghị.
- Các bước di chuyển và thay đổi hành vi.
- Chính sách hỗ trợ bảo mật và lỗi nghiêm trọng.
- Kênh báo lỗi hoặc yêu cầu gia hạn nếu có consumer bị chặn.

## 10. Quản lý nhiều phiên bản cùng tồn tại

Trong hệ sinh thái nhiều service, không phải consumer nào cũng nâng cấp cùng lúc. Một thời gian có thể tồn tại nhiều major version.

Cần quyết định:

- Có hỗ trợ song song bao nhiêu major version?
- Phiên bản nào nhận bản vá bảo mật?
- Các version có thể cùng chạy trong một tiến trình hay bị xung đột classpath?
- API hoặc schema dùng chung có tương thích giữa các version không?
- Khi nào version cũ bị khóa phát hành hoặc chuyển EOL?

Với Java library, các phiên bản Maven artifact thường được khai báo rõ trong dependency. Cần kiểm tra dependency tree để phát hiện nhiều version transitive của cùng một thư viện, đặc biệt khi chúng có cùng package/class và có thể gây xung đột lúc runtime.

Ví dụ Maven:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>shipping-contract</artifactId>
    <version>3.4.2</version>
</dependency>
~~~

Ví dụ Gradle:

~~~kotlin
dependencies {
    implementation("com.example:shipping-contract:3.4.2")
}
~~~

Không nên dựa vào việc ép tất cả dependency về version mới nhất mà không kiểm tra binary và behavioral compatibility. Dependency constraints, BOM hoặc version catalog có thể giúp quản lý tập phiên bản, nhưng vẫn cần test tích hợp của ứng dụng.

Với API mạng, version có thể nằm trong path, header hoặc schema message. Hãy xác định một chiến lược nhất quán và tránh để version của endpoint, event schema và thư viện client bị hiểu nhầm là cùng một thứ.

## 11. Kiểm thử tương thích trước khi phát hành

Một kế hoạch thay đổi hợp đồng cần bằng chứng. Các loại kiểm thử hữu ích gồm:

### API compatibility test

So sánh API công khai giữa artifact mới và phiên bản trước để phát hiện class, method, field hoặc modifier bị thay đổi. Công cụ như Revapi hoặc japicmp có thể hỗ trợ kiểm tra binary/API compatibility cho Java library.

### Compile test cho consumer mẫu

Biên dịch một hoặc nhiều consumer đại diện với phiên bản thư viện mới. Việc này phát hiện source incompatibility mà unit test nội bộ có thể bỏ sót.

### Consumer-driven contract test

Consumer mô tả các tương tác và semantics mà nó dựa vào. Provider chạy contract test để xác minh vẫn đáp ứng cam kết. Điều này đặc biệt hữu ích với API HTTP, message và plugin boundary.

### Behavioral regression test

Kiểm tra kết quả, lỗi, side effect, idempotency, ordering và semantics của các thao tác. Một API có thể vẫn biên dịch nhưng hành vi đã thay đổi.

### Serialization/schema compatibility test

Kiểm tra payload cũ và mới, trường thiếu, trường bổ sung, enum chưa biết và cách deserialize. Với event, cần kiểm tra consumer cũ có thể đọc schema mới trong giai đoạn chuyển tiếp hay không.

### Integration test trong môi trường gần production

Xác minh dependency graph, cấu hình Spring, transaction, proxy, database migration và tương tác giữa các service. Một contract test đơn lẻ không thay thế kiểm thử toàn bộ đường triển khai.

Không nên chỉ chạy test trong repository thư viện rồi kết luận mọi consumer đều tương thích. Thay đổi hợp đồng cần được kiểm tra ở cả phía provider và các consumer quan trọng.

## 12. Tài liệu migration và release notes

Migration guide giúp consumer thực hiện thay đổi với ít suy đoán hơn. Mỗi thay đổi không tương thích nên có:

1. Mô tả API hoặc semantics cũ.
2. Lý do thay đổi.
3. API mới và phiên bản có sẵn.
4. Ví dụ trước/sau.
5. Thay đổi cấu hình hoặc dependency cần thiết.
6. Cách xử lý dữ liệu và lỗi nếu semantics thay đổi.
7. Mốc deprecation, EOL và removal.
8. Những giới hạn hoặc trường hợp không thể chuyển tự động.

Ví dụ trước/sau:

~~~java
// Cách cũ
String address = shipping.getAddress(orderId);

// Cách mới
DeliveryAddress address =
        shipping.getDeliveryAddress(orderId);

String city = address.city();
String country = address.countryCode();
~~~

Release notes nên phân biệt rõ:

- **Added:** API hoặc khả năng mới.
- **Changed:** hành vi hoặc semantics đã thay đổi.
- **Deprecated:** API cũ không còn được khuyến nghị.
- **Removed:** API đã bị loại bỏ.
- **Fixed:** lỗi đã được sửa.
- **Security:** thay đổi liên quan bảo mật.

Với thay đổi hành vi, hãy nêu tác động thực tế thay vì chỉ ghi "refactor internal implementation". Consumer cần biết liệu kết quả, lỗi hoặc thứ tự xử lý có khác trước hay không.

## 13. Xử lý consumer chưa thể nâng cấp

Một consumer có thể chưa di chuyển đúng hạn vì chu kỳ release dài, phụ thuộc bên thứ ba, yêu cầu chứng nhận hoặc không còn nhóm sở hữu. Trước khi loại bỏ API, cần đánh giá rủi ro và lựa chọn:

- Gia hạn thời gian hỗ trợ nếu consumer quan trọng và có kế hoạch di chuyển cụ thể.
- Giữ adapter tương thích trong một major version bổ sung.
- Cung cấp một bridge service hoặc facade tạm thời.
- Cô lập consumer cũ trong một deployment riêng.
- Chấp nhận EOL nếu đã thông báo đầy đủ và có phương án giảm tác động.

Không nên duy trì hỗ trợ vô thời hạn chỉ vì một consumer chưa phản hồi. Nhưng cũng không nên xóa hợp đồng được nhiều hệ thống phụ thuộc mà không kiểm tra trạng thái sử dụng và trách nhiệm vận hành.

Mọi ngoại lệ nên có chủ sở hữu, lý do, thời hạn xem xét và rủi ro được ghi nhận. Nếu không, ngoại lệ tạm thời có thể trở thành một nhánh tương thích vĩnh viễn.

## 14. Ví dụ kế hoạch thay đổi API thư viện

Giả sử thư viện `shipping-contract` hiện cung cấp:

~~~java
public interface ShippingRateProvider {
    BigDecimal quote(Order order);
}
~~~

API này có hai vấn đề: dùng `Order` nội bộ làm lộ mô hình của module và trả về `BigDecimal` mà không thể hiện currency, đơn vị hoặc thời hạn hiệu lực.

Hợp đồng mới có thể là:

~~~java
public record ShippingQuoteRequest(
        Destination destination,
        List<PackageItem> items) {
}

public record ShippingQuote(
        Money amount,
        Duration validFor,
        String serviceCode) {
}

public interface ShippingQuotePort {
    ShippingQuote quote(ShippingQuoteRequest request);
}
~~~

Một lộ trình có kiểm soát:

| Mốc | Thư viện | Consumer |
|---|---|---|
| Release 3.5 | Thêm `ShippingQuotePort` và kiểu dữ liệu mới | Consumer thử tích hợp API mới |
| Release 3.6 | Đánh dấu `ShippingRateProvider.quote(Order)` deprecated; cung cấp bridge nếu semantics cho phép | Consumer chuyển từng module |
| Giai đoạn migration | Giữ cả hai đường, chạy contract và regression test | Xác nhận dữ liệu, currency và kết quả tương đương |
| Release 4.0 | Loại bỏ API cũ | Consumer đã chuyển sang port mới |
| Sau EOL | Ngừng hỗ trợ major cũ theo chính sách | Ứng dụng còn dùng phải nâng cấp hoặc chấp nhận rủi ro |

Bridge không được tự suy ra destination hoặc package details từ `Order` nếu dữ liệu không đầy đủ. Nếu API mới cần thông tin mà API cũ không cung cấp, consumer phải chuyển sang hợp đồng mới trước khi có thể nhận đầy đủ semantics.

## 15. Những sai lầm thường gặp

- **Đổi hợp đồng mà không kiểm kê consumer:** bỏ sót ứng dụng hoặc job vẫn dùng API cũ.
- **Coi mọi thay đổi cộng thêm là tương thích:** enum, default method hoặc semantics mới có thể làm consumer cũ lỗi.
- **Chỉ kiểm tra source compatibility:** ứng dụng đã biên dịch có thể gặp lỗi binary hoặc hành vi.
- **Đánh dấu deprecated nhưng không có API thay thế:** consumer biết phải bỏ nhưng không biết chuyển sang đâu.
- **Không có mốc EOL:** đường cũ tồn tại vô thời hạn và tăng gánh nặng bảo trì.
- **Loại bỏ API ngay sau khi phát cảnh báo:** consumer không có đủ thời gian nâng cấp và kiểm thử.
- **Duy trì hai bản logic:** API cũ và mới có thể cho kết quả khác nhau.
- **Dùng default method để che thay đổi hợp đồng:** code biên dịch được nhưng hành vi mặc định có thể sai.
- **Chỉ test provider:** không phát hiện consumer thực tế không tương thích.
- **Bỏ qua dependency transitive:** runtime có thể nạp phiên bản thư viện khác với phiên bản đã dự kiến.
- **Ghi release notes quá chung:** consumer không nhận ra thay đổi ảnh hưởng đến họ.
- **Gia hạn hỗ trợ không có chủ sở hữu:** ngoại lệ không có điểm kết thúc.

## 16. Quy trình lập kế hoạch thay đổi hợp đồng

Khi cần thay đổi hoặc ngừng hỗ trợ một API, hãy thực hiện theo trình tự:

1. **Xác định hợp đồng bị ảnh hưởng:** liệt kê source, binary, behavioral, data, protocol và operational contract liên quan.
2. **Kiểm kê consumer:** xác định phiên bản đang dùng, chủ sở hữu, mức độ quan trọng và lịch triển khai.
3. **Phân loại thay đổi:** xác định thay đổi tương thích, không tương thích hoặc thay đổi semantics.
4. **Chọn chiến lược version:** quyết định patch, minor hoặc major theo chính sách đã công bố.
5. **Thiết kế API thay thế:** giữ hợp đồng nhỏ, diễn đạt đúng nhu cầu và không làm lộ implementation.
6. **Lập giai đoạn expand:** bổ sung API/schema mới và duy trì đường cũ nếu cần.
7. **Công bố deprecation:** ghi lý do, ví dụ thay thế, version và mốc EOL dự kiến.
8. **Cung cấp migration support:** adapter, facade, migration guide, release notes và hỗ trợ consumer quan trọng.
9. **Kiểm thử tương thích:** chạy API compatibility, compile test, contract test, regression và integration test.
10. **Theo dõi tiến độ di chuyển:** ghi nhận consumer đã nâng cấp, blocker và ngoại lệ có thời hạn.
11. **Xác nhận điều kiện loại bỏ:** kiểm tra usage, chủ sở hữu và khả năng rollback.
12. **Contract và phát hành:** loại bỏ API cũ theo major/version đã công bố, cập nhật tài liệu và ngừng hỗ trợ đúng lịch.

## 17. Checklist

- [ ] Đã xác định mọi loại hợp đồng bị ảnh hưởng, không chỉ chữ ký Java.
- [ ] Đã lập danh mục consumer và người chịu trách nhiệm.
- [ ] Đã phân loại source, binary, behavioral và schema compatibility.
- [ ] Version phát hành phản ánh đúng mức độ tương thích.
- [ ] API mới có semantics rõ và không làm lộ implementation.
- [ ] API cũ có thông báo deprecation và đường thay thế cụ thể.
- [ ] Migration guide có ví dụ trước/sau và hướng dẫn cấu hình.
- [ ] Có mốc deprecation, migration window, EOL và removal.
- [ ] Adapter/facade chuyển tiếp không tạo hai bản logic khác nhau.
- [ ] Có kiểm thử provider, consumer, binary, schema và hành vi phù hợp.
- [ ] Dependency tree và các phiên bản transitive đã được kiểm tra.
- [ ] Consumer quan trọng có kế hoạch nâng cấp và chủ sở hữu.
- [ ] Ngoại lệ hỗ trợ có lý do, chủ sở hữu và thời hạn xem xét.
- [ ] Chỉ loại bỏ API khi đã đáp ứng điều kiện tương thích và thông báo.

Lập kế hoạch thay đổi hợp đồng và ngừng hỗ trợ giúp một thư viện tiến hóa mà không buộc mọi consumer phải thay đổi cùng lúc. Kiểm kê consumer, phân loại compatibility, versioning, deprecation và migration window tạo ra lộ trình có thể dự đoán. Khi API mới được giới thiệu trước, consumer được kiểm thử và hỗ trợ chuyển đổi, rồi API cũ chỉ bị loại bỏ theo điều kiện đã công bố, hệ thống giữ được ranh giới cộng tác rõ ràng và giảm rủi ro thay đổi dây chuyền.

