# Phân tích thay đổi lan theo kiểu dữ liệu, hành vi và giao thức

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Phân tích tác động**. Module hướng dẫn thiết kế các thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, đồng thời giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt và vận dụng encapsulation, Dependency Inversion, dependency injection cùng kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này tập trung vào cách lần theo tác động của một thay đổi qua ba khía cạnh của hợp đồng: kiểu dữ liệu, hành vi và giao thức.

## 1. Vì sao cần phân tích thay đổi lan?

Một thay đổi thường bắt đầu ở một thành phần nhưng có thể ảnh hưởng đến nhiều thành phần khác đang sử dụng nó. Đổi kiểu của một trường dữ liệu có thể làm consumer không giải mã được thông điệp. Đổi ý nghĩa của một phương thức có thể khiến bên gọi vẫn biên dịch thành công nhưng xử lý sai nghiệp vụ. Đổi giao thức xác thực hoặc thời gian timeout có thể làm các dịch vụ không thể giao tiếp dù schema và chữ ký phương thức không đổi.

**Phân tích thay đổi lan** (change impact analysis) là quá trình xác định những thành phần, hợp đồng, luồng nghiệp vụ, kiểm thử và hoạt động vận hành có thể bị ảnh hưởng bởi một thay đổi dự kiến. Mục tiêu là hiểu phạm vi ảnh hưởng trước khi sửa hoặc phát hành, để chọn cách triển khai và kiểm chứng phù hợp.

Trong thiết kế liên kết lỏng, ta muốn một thành phần có thể thay đổi phần triển khai nội bộ mà không buộc các thành phần cộng tác phải thay đổi theo. Điều đó chỉ đạt được khi ranh giới giữ được các hợp đồng cần thiết và che giấu được chi tiết không liên quan. Vì vậy, phân tích tác động cần nhìn vào hợp đồng thực tế mà các bên sử dụng, thay vì chỉ tìm các tham chiếu đến một lớp hoặc một hàm.

Một thay đổi có thể không gây lỗi biên dịch nhưng vẫn làm thay đổi kết quả nghiệp vụ. Ngược lại, một thay đổi ở mã nguồn nội bộ có thể rất lớn nhưng không ảnh hưởng đến bên gọi nếu hợp đồng công khai được giữ nguyên. Phải đánh giá cả tương thích kỹ thuật lẫn tương thích ngữ nghĩa.

## 2. Ba khía cạnh cần lần theo

Khi một thành phần giao tiếp với thành phần khác, hợp đồng cộng tác thường có ít nhất ba khía cạnh: dữ liệu mà hai bên trao đổi, hành vi mà hai bên kỳ vọng và giao thức mà hai bên dùng để tương tác.

### 2.1. Thay đổi kiểu dữ liệu

Kiểu dữ liệu quy định hình dạng, kiểu, miền giá trị và ý nghĩa của dữ liệu đi qua ranh giới. Nó có thể xuất hiện trong tham số hàm, giá trị trả về, DTO, schema sự kiện, bản ghi cơ sở dữ liệu được chia sẻ hoặc payload API.

Những thay đổi cần xem xét gồm:

- **Tên và cấu trúc trường:** thêm, xóa, đổi tên, di chuyển hoặc lồng một trường vào đối tượng con.
- **Kiểu dữ liệu:** đổi chuỗi thành số, số nguyên thành số thập phân, ngày giờ thành chuỗi, kiểu nullable thành non-nullable hoặc ngược lại.
- **Miền giá trị:** giới hạn số lượng, độ dài, khoảng giá trị, tập enum hoặc định dạng mã.
- **Ngữ nghĩa:** đổi đơn vị đo, tiền tệ, múi giờ, quy tắc làm tròn, ý nghĩa trạng thái hoặc cách diễn giải giá trị rỗng.
- **Quy tắc tuần tự hóa:** định dạng ngày giờ, tên trường trong JSON, cách biểu diễn số lớn, encoding hoặc cách xử lý trường không biết.
- **Quyền sở hữu và vòng đời dữ liệu:** thay đổi nguồn tạo dữ liệu, thời điểm dữ liệu được coi là hợp lệ hoặc thời gian lưu giữ.

Ví dụ, API trả về `deliveryDays: 3` với ý nghĩa ba ngày làm việc. Nếu nhà cung cấp đổi sang ba ngày lịch nhưng vẫn giữ tên trường và kiểu số, consumer vẫn giải mã thành công nhưng có thể hiển thị ngày giao sai. Đây là thay đổi ngữ nghĩa kiểu dữ liệu dù cấu trúc không đổi.

### 2.2. Thay đổi hành vi

Hành vi mô tả điều thành phần cam kết thực hiện khi nhận đầu vào hoặc khi trạng thái thay đổi. Chữ ký phương thức có thể giữ nguyên nhưng hợp đồng hành vi đã thay đổi.

Những điểm cần kiểm tra:

- **Tiền điều kiện:** điều kiện đầu vào, trạng thái hoặc quyền cần có trước khi gọi.
- **Hậu điều kiện:** kết quả và trạng thái mà bên gọi có thể kỳ vọng sau khi thao tác hoàn tất.
- **Bất biến nghiệp vụ:** quy tắc luôn phải đúng, chẳng hạn không thể giao một đơn hàng đã bị hủy.
- **Tác dụng phụ:** gửi email, trừ tồn kho, tạo giao dịch, phát sự kiện hoặc ghi audit log.
- **Tính lặp lại:** gọi lại cùng yêu cầu có tạo thêm tác dụng phụ hay không; thao tác có idempotent không.
- **Thứ tự và tính nhất quán:** các thao tác có cần theo thứ tự, có thể quan sát trạng thái trung gian hay cập nhật bất đồng bộ.
- **Thời điểm hoàn tất:** trả về khi đã lưu, khi đã gửi yêu cầu hay khi hệ thống bên ngoài xác nhận kết quả.
- **Lỗi:** điều kiện nào dẫn đến lỗi, loại lỗi, cách retry và việc lỗi có làm thay đổi trạng thái hay không.

Ví dụ, `reserveInventory()` trước đây giữ hàng trong một giao dịch đồng bộ và trả về sau khi tồn kho được cập nhật. Nếu thay đổi thành chỉ đưa yêu cầu vào queue rồi trả về ngay, chữ ký `Promise<void>` có thể không đổi nhưng ý nghĩa hoàn tất đã khác. Bên gọi có thể tưởng rằng hàng đã được giữ trong khi thực tế yêu cầu còn đang chờ xử lý.

### 2.3. Thay đổi giao thức

Giao thức mô tả cách các thành phần thiết lập, duy trì và kết thúc tương tác. Giao thức có thể là lời gọi trong tiến trình, HTTP, RPC, messaging, giao thức cơ sở dữ liệu hoặc một định dạng truyền thông riêng.

Những thay đổi thường gặp:

- Endpoint, HTTP method, route, tên topic, queue, routing key hoặc tên RPC.
- Header, metadata, định dạng request/response và quy tắc content negotiation.
- Cơ chế xác thực, phân quyền, token, chứng chỉ, TLS và cách làm mới thông tin xác thực.
- Timeout, retry, backoff, rate limit, circuit breaker và giới hạn kích thước payload.
- Quy tắc xác nhận, thứ tự, delivery guarantee, heartbeat và connection lifecycle.
- Phiên bản giao thức, encoding, serialization format hoặc cách thương lượng khả năng.
- Quy tắc triển khai như thời gian hỗ trợ phiên bản cũ, lịch ngừng endpoint và khả năng chạy song song.

Ví dụ, một API chuyển từ chấp nhận token trong header `Authorization` sang yêu cầu mTLS. JSON request không thay đổi, nhưng client cũ không có chứng chỉ phù hợp sẽ không thể gọi API. Đây là thay đổi giao thức và vận hành, không phải thay đổi cấu trúc dữ liệu.

## 3. Phân biệt thay đổi cấu trúc và thay đổi ngữ nghĩa

Ba khía cạnh trên có thể thay đổi độc lập hoặc cùng lúc. Khi phân tích, hãy hỏi hai câu riêng:

1. **Cấu trúc có còn tương thích không?** Consumer có thể phân tích dữ liệu, gọi phương thức hoặc thiết lập kết nối như trước không?
2. **Ý nghĩa và hành vi có còn tương thích không?** Consumer có còn nhận được kết quả, trạng thái, thời điểm và bảo đảm mà nó dựa vào không?

Một thay đổi có thể tương thích về cấu trúc nhưng không tương thích về ngữ nghĩa. Ví dụ, trường `price` vẫn là số nhưng đổi từ giá trước thuế sang giá sau thuế. Một thay đổi khác có thể không tương thích cấu trúc nhưng vẫn giữ nguyên ý nghĩa nếu adapter chuyển đổi định dạng cũ sang định dạng mới.

| Thay đổi | Cấu trúc | Ngữ nghĩa/hành vi | Nhận định ban đầu |
| --- | --- | --- | --- |
| Đổi tên trường bắt buộc mà không giữ alias | Có thể phá vỡ | Có thể giữ nguyên | Thường là breaking change với consumer hiện tại |
| Thêm trường tùy chọn, consumer bỏ qua trường lạ | Thường tương thích | Có thể giữ nguyên | Thường an toàn nếu schema và consumer hỗ trợ quy tắc này |
| Đổi đơn vị từ mét sang centimet nhưng giữ kiểu số | Không đổi | Thay đổi | Breaking change về ngữ nghĩa |
| Siết điều kiện đầu vào của API | Không đổi | Thay đổi | Có thể làm các request trước đây hợp lệ bị từ chối |
| Chuyển xử lý đồng bộ thành tiếp nhận bất đồng bộ | Có thể không đổi | Thay đổi thời điểm hoàn tất | Cần đánh giá lại luồng nghiệp vụ và lỗi |
| Đổi endpoint hoặc cơ chế xác thực | Không đổi payload | Có thể giữ nguyên nghiệp vụ | Breaking change ở giao thức |

Không nên gắn nhãn một thay đổi là tương thích chỉ dựa trên việc code vẫn biên dịch hoặc JSON vẫn parse được. Cần biết chính xác các consumer dựa vào điều gì.

## 4. Mô hình hóa đường lan truyền phụ thuộc

Một thay đổi lan theo các quan hệ phụ thuộc. Có thể biểu diễn hệ thống như một đồ thị: mỗi node là một thành phần, hợp đồng hoặc tài nguyên; mỗi edge là một quan hệ sử dụng hoặc trao đổi.

```mermaid
flowchart TD
    A[Delivery Service: thay đổi delivery estimate]
    A -->|DTO / schema| B[Checkout Service]
    A -->|HTTP contract| C[Mobile API]
    A -->|event payload| D[Notification Consumer]
    B -->|business behavior| E[Order Workflow]
    C -->|protocol / auth| F[Mobile App]
    D -->|message semantics| G[Email Template]
```

Trong ví dụ, thay đổi cách tính thời gian giao hàng có thể ảnh hưởng đến checkout, ứng dụng di động và nội dung thông báo. Nếu chỉ tìm nơi gọi `DeliveryService`, ta có thể bỏ sót consumer đọc event hoặc diễn giải cùng trường dữ liệu theo một quy tắc riêng.

Nên phân loại cạnh phụ thuộc để biết vì sao thay đổi có thể lan:

| Loại cạnh | Ví dụ | Cách phát hiện |
| --- | --- | --- |
| Phụ thuộc mã nguồn/biên dịch | Module import type hoặc package của module khác | Tìm import, reference, package dependency và build graph |
| Phụ thuộc dữ liệu | Consumer đọc trường trong DTO hoặc event schema | Tìm schema, mapping, serializer, query và consumer đăng ký |
| Phụ thuộc hành vi | Bên gọi dựa vào thứ tự, tác dụng phụ hoặc lỗi | Đọc hợp đồng, use case, kiểm thử và luồng nghiệp vụ |
| Phụ thuộc giao thức | Client dựa vào endpoint, header, timeout hoặc auth | Kiểm tra OpenAPI, proto, cấu hình client, gateway và deployment |
| Phụ thuộc thời gian/vận hành | Retry, lịch phát hành, retention, SLA hoặc thứ tự message | Kiểm tra cấu hình broker, runbook, metric và lịch tương thích phiên bản |

Đường phụ thuộc không phải lúc nào cũng thể hiện trong cùng một repository. Một consumer có thể ở một ứng dụng khác, một nhóm khác hoặc một đối tác tích hợp bên ngoài. Danh mục consumer, schema registry, API catalog, telemetry và tài liệu vận hành giúp bổ sung các cạnh không nhìn thấy trong mã nguồn.

## 5. Ví dụ phân tích thay đổi trong dịch vụ giao hàng

Giả sử dịch vụ giao hàng cung cấp hợp đồng sau cho các thành phần khác:

```ts
type DeliveryEstimate = {
  orderId: string;
  deliveryDate: string;
  deliveryDays: number;
};

interface DeliveryEstimator {
  estimate(orderId: string): Promise<DeliveryEstimate>;
}
```

Checkout hiển thị `deliveryDate`, ứng dụng di động hiển thị `deliveryDays`, còn dịch vụ thông báo đưa ngày giao vào email. Nhóm giao hàng dự kiến thay đổi cách tính để chỉ tính ngày làm việc và thêm vùng giao hàng.

Trước khi triển khai, cần phân tích từng phần của thay đổi:

| Hạng mục | Thay đổi dự kiến | Consumer hoặc hợp đồng cần kiểm tra |
| --- | --- | --- |
| Kiểu dữ liệu | Thêm `regionCode` | Client cũ có bỏ qua trường mới không? Có consumer nào dùng strict schema không? |
| Ngữ nghĩa | `deliveryDays` đổi từ ngày lịch sang ngày làm việc | Mobile App có đang tự tính ngày giao dựa trên số ngày không? |
| Hành vi | Estimate có thể trả về `unavailable` khi vùng chưa phục vụ | Checkout có xử lý trạng thái không có ngày giao không? |
| Giao thức | Có thể thêm query parameter `region` | API gateway, client cũ, cache key và tài liệu API có tương thích không? |
| Vận hành | Cần dữ liệu vùng mới trong cấu hình | Triển khai cấu hình trước hay service trước? Có rollback được không? |

Một phương án an toàn có thể là thêm trường `regionCode` tùy chọn, giữ `deliveryDays` với ngữ nghĩa cũ trong phiên bản hiện tại, đồng thời bổ sung trường `businessDays` hoặc một phiên bản hợp đồng mới. Consumer được cập nhật để hiểu cả dạng cũ và mới. Sau khi xác nhận không còn consumer dùng ngữ nghĩa cũ, nhóm mới ngừng phát trường cũ theo chính sách versioning.

Ví dụ cho thấy thay đổi ban đầu là một quy tắc tính toán, nhưng tác động lan ra dữ liệu, hành vi, API và lịch triển khai. Phân tích đúng ba khía cạnh giúp chọn cách chuyển đổi thay vì chỉ sửa thuật toán trong dịch vụ giao hàng.

## 6. Quy trình phân tích tác động trước khi thay đổi

Có thể áp dụng quy trình sau cho một thay đổi ở API, message, thư viện nội bộ hoặc thành phần hạ tầng.

### Bước 1: Mô tả thay đổi và lý do

Viết rõ trạng thái hiện tại, trạng thái dự kiến, động lực thay đổi và điều kiện thành công. Tránh mô tả mơ hồ như “cải tiến API” hoặc “đổi schema”. Hãy chỉ ra trường nào đổi, hành vi nào đổi, giao thức nào đổi và phiên bản nào bị ảnh hưởng.

Ví dụ: “Trường `deliveryDays` hiện đếm ngày lịch. Phiên bản mới sẽ đếm ngày làm việc, bắt đầu từ ngày làm việc kế tiếp. Consumer hiện tại phải tiếp tục nhận giá trị có ngữ nghĩa ngày lịch cho đến khi được chuyển đổi.”

### Bước 2: Xác định ranh giới và chủ sở hữu hợp đồng

Xác định provider, consumer, chủ sở hữu schema/API, hệ thống trung gian và bên thứ ba. Làm rõ ai có quyền thay đổi hợp đồng, ai phải được thông báo và ai xác nhận khả năng tương thích. Đừng giả định người sở hữu mã nguồn cũng là người sở hữu toàn bộ hợp đồng tích hợp.

### Bước 3: Lần theo ba khía cạnh

Với từng consumer, ghi nhận:

- **Dữ liệu:** trường nào được đọc, trường nào được ghi, kiểu, đơn vị, nullable, enum, schema version và serialization.
- **Hành vi:** điều kiện gọi, kết quả được kỳ vọng, tác dụng phụ, thứ tự, tính lặp lại, lỗi và thời điểm hoàn tất.
- **Giao thức:** endpoint/topic, method, header, auth, timeout, retry, delivery, encoding và giới hạn vận hành.

Phân biệt dữ liệu consumer thực sự dùng với dữ liệu chỉ được truyền qua. Một trường có thể không được đọc trực tiếp nhưng vẫn bị kiểm tra bởi validator hoặc schema strict.

### Bước 4: Phân loại mức tương thích

Đối với từng cạnh phụ thuộc, xác định thay đổi là tương thích ngược, tương thích xuôi, tương thích hai chiều hay không tương thích. Những thuật ngữ này cần được định nghĩa theo ngữ cảnh cụ thể:

- **Tương thích ngược (backward compatibility):** consumer mới có thể xử lý dữ liệu hoặc hành vi từ provider cũ.
- **Tương thích xuôi (forward compatibility):** consumer cũ có thể tiếp tục xử lý dữ liệu hoặc hành vi mới trong phạm vi quy tắc được hỗ trợ.
- **Tương thích hai chiều:** cả consumer cũ với provider mới và consumer mới với provider cũ đều hoạt động trong phạm vi đã xác định.
- **Không tương thích:** ít nhất một tổ hợp phiên bản không đáp ứng hợp đồng.

Một schema có thể tương thích ở cấp cú pháp nhưng không tương thích về ngữ nghĩa. Vì vậy, phân loại cần xét cả ba khía cạnh, không chỉ công cụ schema.

### Bước 5: Ước lượng phạm vi và mức rủi ro

Đếm số consumer bị ảnh hưởng, xác định luồng nghiệp vụ quan trọng, mức độ nghiêm trọng nếu sai và khả năng phát hiện lỗi. Có thể dùng ma trận định tính:

| Mức | Phạm vi và hậu quả | Cách xử lý gợi ý |
| --- | --- | --- |
| Thấp | Một consumer nội bộ, có thể thay đổi đồng thời và có kiểm thử đầy đủ | Thay đổi cùng phiên bản, chạy contract và regression test |
| Trung bình | Nhiều consumer hoặc các nhóm phát hành khác nhau, có thể chuyển đổi theo giai đoạn | Thêm phiên bản/field tương thích, thông báo và theo dõi consumer |
| Cao | Consumer bên ngoài, giao dịch quan trọng, dữ liệu khó phục hồi hoặc không thể triển khai đồng thời | Kế hoạch migration, rollout theo giai đoạn, canary, rollback và phê duyệt chủ sở hữu hợp đồng |

Đánh giá thêm xác suất xảy ra lỗi, khả năng phát hiện và mức độ khôi phục. Số lượng consumer không phải thước đo duy nhất: một consumer duy nhất xử lý thanh toán hoặc quyền truy cập có thể có mức rủi ro cao hơn nhiều consumer ít quan trọng.

### Bước 6: Chọn chiến lược chuyển đổi

Tùy loại thay đổi, có thể giữ hợp đồng cũ, thêm trường hoặc endpoint mới, dùng adapter chuyển đổi, hỗ trợ song song nhiều phiên bản, triển khai consumer trước provider hoặc áp dụng expand–migrate–contract. Xác định rõ điều kiện dừng hỗ trợ phiên bản cũ và cách rollback.

### Bước 7: Xác minh và quan sát sau triển khai

Chạy kiểm thử ở các ranh giới đã xác định, triển khai theo phạm vi nhỏ khi phù hợp và theo dõi lỗi schema, tỷ lệ request thất bại, retry, độ trễ, dead-letter và các kết quả nghiệp vụ bất thường. Kết thúc migration chỉ khi có bằng chứng consumer cũ đã ngừng sử dụng hợp đồng cũ.

## 7. Đánh giá tương thích theo từng khía cạnh

### 7.1. Bảng thay đổi kiểu dữ liệu

| Thay đổi dữ liệu | Tác động có thể xảy ra | Hướng giảm rủi ro |
| --- | --- | --- |
| Thêm trường tùy chọn | Consumer strict hoặc validator có thể từ chối trường lạ | Xác nhận quy tắc parser; triển khai consumer tương thích trước |
| Thêm trường bắt buộc | Producer cũ không cung cấp trường | Chuyển qua giai đoạn tùy chọn, bổ sung dữ liệu rồi mới siết validation |
| Xóa hoặc đổi tên trường | Consumer hiện tại không tìm thấy dữ liệu | Deprecate, phát song song trường mới và cũ, đo mức sử dụng rồi mới xóa |
| Đổi kiểu hoặc định dạng | Parse lỗi hoặc mất độ chính xác | Dùng trường/phiên bản mới và kiểm thử chuyển đổi biên |
| Thu hẹp miền giá trị | Giá trị hợp lệ trước đây bị từ chối | Kiểm tra dữ liệu thực tế và consumer trước khi áp dụng validation mới |
| Đổi đơn vị hoặc ngữ nghĩa | Consumer tính toán hoặc hiển thị sai dù parse thành công | Đổi tên thể hiện đơn vị, version hợp đồng và migration có kiểm soát |
| Thêm enum value | Consumer dùng switch exhaustive hoặc từ chối giá trị lạ | Thiết kế fallback cho giá trị chưa biết và kiểm thử consumer cũ |

Đặc biệt lưu ý kiểu số. Đổi số nguyên sang số thực có thể ảnh hưởng đến so sánh, độ chính xác và serialization. Đổi số tiền từ integer minor units sang decimal cũng cần quy định scale, rounding và currency; chỉ đổi kiểu dữ liệu là chưa đủ.

### 7.2. Bảng thay đổi hành vi

| Thay đổi hành vi | Tác động có thể xảy ra | Cách kiểm tra |
| --- | --- | --- |
| Siết tiền điều kiện | Request trước đây hợp lệ bị từ chối | Kiểm tra log đầu vào và consumer tạo request |
| Đổi hậu điều kiện | Bên gọi nhận trạng thái hoặc dữ liệu khác | Kiểm thử hành vi theo use case và contract |
| Thay đổi tác dụng phụ | Gửi thêm thông báo, tạo thêm bản ghi hoặc trừ tồn kho | Kiểm thử tích hợp và kiểm tra idempotency |
| Thay đổi thứ tự | Consumer quan sát trạng thái trung gian khác | Kiểm thử chuỗi sự kiện và race condition |
| Thay đổi lỗi | Consumer retry lỗi vĩnh viễn hoặc bỏ qua lỗi tạm thời | Kiểm thử phân loại lỗi và retry policy |
| Thay đổi tính lặp lại | Retry tạo tác dụng phụ nhiều lần | Kiểm thử duplicate và khóa idempotency |
| Thay đổi thời điểm hoàn tất | Bên gọi tiếp tục khi công việc chưa xong | Kiểm thử timeout, acknowledgment và trạng thái trung gian |

Hợp đồng hành vi nên được viết bằng kết quả quan sát được. Điều này giúp kiểm thử không bị khóa vào cách cài đặt nội bộ của provider.

### 7.3. Bảng thay đổi giao thức

| Thay đổi giao thức | Tác động có thể xảy ra | Cách giảm rủi ro |
| --- | --- | --- |
| Đổi route hoặc method | Client gọi địa chỉ cũ thất bại | Hỗ trợ route cũ song song và thông báo deprecation |
| Đổi header hoặc content type | Gateway hoặc client không thương lượng được định dạng | Kiểm thử request thực tế qua gateway và adapter |
| Đổi auth hoặc quyền | Client bị 401/403 hoặc mất quyền | Cấp phát credential mới trước, hỗ trợ giai đoạn chuyển tiếp |
| Giảm timeout | Request hợp lệ bị hủy sớm | Đo latency thực tế, kiểm tra retry và deadline xuyên dịch vụ |
| Thay delivery guarantee | Consumer mất hoặc xử lý lặp thông điệp | Kiểm thử ack, retry, deduplication và recovery |
| Thay serialization/encoding | Parser hoặc client cũ không đọc được payload | Chạy compatibility test với phiên bản đang được hỗ trợ |
| Giảm rate limit hoặc payload limit | Client hợp lệ bị throttling hoặc từ chối | Quan sát mức sử dụng, thông báo quota và cung cấp backoff |

Giao thức có cả phần kỹ thuật và phần vận hành. Một thay đổi xác thực có thể cần cập nhật secret, certificate, gateway, CI/CD và runbook dù mã ứng dụng chỉ thay đổi một dòng cấu hình.

## 8. Dùng encapsulation và adapter để giới hạn tác động

Phân tích tác động giúp phát hiện nơi phụ thuộc bị lộ. Bước tiếp theo là đặt lại ranh giới để chi tiết thay đổi được giữ trong thành phần sở hữu nó.

**Encapsulation** giới hạn những gì bên ngoài có thể quan sát hoặc sửa đổi. Thay vì công khai đối tượng ORM, kiểu SDK hoặc trạng thái nội bộ, module cung cấp thao tác và dữ liệu có ý nghĩa với hợp đồng. Khi cấu trúc lưu trữ thay đổi, module có thể chuyển đổi ở bên trong mà không buộc consumer biết.

**Adapter** chuyển đổi giữa hợp đồng của ứng dụng và giao thức/kiểu dữ liệu của công nghệ bên ngoài. Ví dụ, một adapter có thể ánh xạ HTTP status, JSON payload và lỗi của nhà cung cấp sang các kiểu kết quả mà nghiệp vụ sử dụng. Nếu provider thay endpoint hoặc serialization, adapter chịu phần lớn thay đổi đó.

```mermaid
flowchart LR
    A[Checkout Policy] -->|Port: DeliveryQuote| B[Application Contract]
    C[HTTP Delivery Adapter] -->|implements| B
    C --> D[External Delivery API]
    E[Message Adapter] -->|implements| B
    E --> F[Delivery Event Consumer]
```

Một abstraction nên phản ánh nhu cầu của bên sử dụng. Nếu abstraction chỉ sao chép nguyên xi API của SDK, nó không tạo ra ranh giới hữu ích. Hợp đồng của ứng dụng cần có kiểu dữ liệu, lỗi và hành vi do ứng dụng kiểm soát.

Dependency Inversion giúp chính sách cấp cao phụ thuộc vào abstraction; dependency injection cung cấp implementation tại composition root. Khi có nhiều adapter, có thể thay implementation theo môi trường hoặc chiến lược rollout mà không sửa logic nghiệp vụ. Tuy nhiên, adapter phải bảo toàn ý nghĩa hợp đồng: chuyển từ HTTP sang message queue mà làm thay đổi thời điểm hoàn tất thì cần công bố thay đổi hành vi rõ ràng.

## 9. Kiểm thử để phát hiện thay đổi lan

Một chiến lược kiểm thử tốt kết hợp nhiều lớp, vì không có một loại test nào bao phủ mọi kiểu phụ thuộc.

### 9.1. Kiểm thử schema và serialization

Kiểm tra payload mới với schema hiện hành và các phiên bản consumer còn được hỗ trợ. Bao gồm trường thiếu, trường lạ, `null`, giá trị biên, enum chưa biết, định dạng ngày giờ, số lớn và encoding. Nếu dùng schema registry, thiết lập quy tắc tương thích trong pipeline để phát hiện thay đổi phá vỡ sớm.

### 9.2. Kiểm thử hợp đồng provider-consumer

Consumer-driven contract test ghi nhận những request, response hoặc message mà consumer dựa vào. Provider chạy kiểm tra để xác nhận vẫn đáp ứng hợp đồng đó. Kiểm thử này hữu ích khi provider và consumer phát hành độc lập, nhưng cần quản lý kỳ vọng để tránh giữ lại các phụ thuộc không còn được sử dụng.

### 9.3. Kiểm thử hành vi

Kiểm thử theo ví dụ nghiệp vụ và trạng thái quan sát được: đầu vào nào được chấp nhận, kết quả nào được trả về, tác dụng phụ nào xảy ra, lỗi nào được phát ra và khi nào thao tác được coi là hoàn tất. Kiểm thử duplicate, retry, thứ tự và timeout nếu chúng là một phần hợp đồng.

### 9.4. Kiểm thử tích hợp giao thức

Kiểm tra request/response qua gateway, xác thực, TLS, timeout, content type, message routing, acknowledgment và giới hạn payload. Những kiểm thử này phát hiện lỗi ở adapter, cấu hình và hạ tầng mà unit test không thể phát hiện.

### 9.5. Kiểm thử kiến trúc và hồi quy

Có thể dùng kiểm tra kiến trúc để ngăn module nghiệp vụ import trực tiếp SDK hoặc kiểu dữ liệu nội bộ của module khác. Sau khi thay đổi, chạy regression test trên các luồng nghiệp vụ chịu ảnh hưởng, đặc biệt là những consumer được xác định trong đồ thị phụ thuộc.

Không nên mock toàn bộ hệ thống để tạo cảm giác cô lập. Hãy thay thế phụ thuộc tại ranh giới có hợp đồng rõ ràng, còn kiểm tra adapter và giao thức bằng test phù hợp. Mock chi tiết nội bộ thường làm test hỏng khi refactor dù hành vi công khai không đổi.

## 10. Kế hoạch triển khai thay đổi tương thích

Với consumer được triển khai độc lập, thay đổi phá vỡ cần có kế hoạch chuyển đổi. Một cách phổ biến là **expand – migrate – contract**:

1. **Expand:** mở rộng provider để hỗ trợ cả hợp đồng cũ và mới, ví dụ phát thêm trường mới hoặc cung cấp endpoint mới.
2. **Migrate:** triển khai consumer để đọc cả hai dạng, sau đó chuyển dần cấu hình hoặc lưu lượng sang hợp đồng mới.
3. **Observe:** theo dõi mức sử dụng phiên bản cũ, lỗi parse, lỗi giao thức và kết quả nghiệp vụ.
4. **Contract:** chỉ loại bỏ trường, endpoint hoặc hành vi cũ sau khi xác nhận không còn consumer phụ thuộc và thời gian deprecation đã kết thúc.

Đối với thay đổi dữ liệu, có thể dual-read hoặc dual-write trong thời gian chuyển tiếp, nhưng phải xác định nguồn dữ liệu có thẩm quyền và cách giải quyết sai lệch. Đối với giao thức, có thể hỗ trợ hai endpoint hoặc hai cơ chế xác thực song song. Đối với hành vi, có thể dùng feature flag để bật quy tắc mới theo nhóm hoặc theo tỷ lệ, miễn là trạng thái trung gian được định nghĩa rõ.

Rollback cũng cần được thiết kế. Nếu schema mới đã được lưu vào database hoặc phát ra cho consumer, việc quay lại phiên bản ứng dụng cũ có thể không đủ. Cần bảo đảm phiên bản cũ có thể đọc dữ liệu mới, hoặc có quy trình chuyển đổi ngược an toàn. Không nên xóa dữ liệu cũ trước khi hết cửa sổ rollback.

## 11. Các sai lầm khi đánh giá tác động

**Chỉ tìm tham chiếu trong mã nguồn:** cách này bỏ sót consumer ở repository khác, tích hợp bên ngoài, cấu hình gateway và phụ thuộc runtime. Hãy kết hợp code search với API catalog, schema registry, telemetry và thông tin chủ sở hữu.

**Chỉ kiểm tra kiểu dữ liệu:** schema hợp lệ không chứng minh hành vi và ngữ nghĩa còn đúng. Đổi từ ngày lịch sang ngày làm việc vẫn có thể giữ kiểu `number` nhưng làm sai nghiệp vụ.

**Giả định thay đổi nội bộ không ảnh hưởng bên ngoài:** thay đổi thuật toán có thể làm thay đổi thời gian, thứ tự, lỗi, số lần gọi hoặc tính lặp lại. Đây đều là hành vi quan sát được.

**Coi mọi thay đổi giao thức là thay đổi payload:** auth, timeout, rate limit, retry và connection lifecycle có thể phá tương tác dù JSON không đổi.

**Không tính đến phiên bản đang chạy đồng thời:** trong quá trình rollout, provider mới có thể phải phục vụ consumer cũ và mới. Tính tương thích cần được đánh giá cho mọi tổ hợp phiên bản có thể cùng tồn tại.

**Dùng một abstraction quá tổng quát:** interface chung chung có thể che giấu những khác biệt quan trọng về lỗi, delivery hoặc thời điểm hoàn tất. Hợp đồng phải đủ cụ thể để consumer hiểu cam kết thực tế.

**Bỏ qua dữ liệu và consumer không hoạt động thường xuyên:** một consumer chạy theo lịch hoặc một đối tác tích hợp ít dùng vẫn có thể phụ thuộc hợp đồng cũ. Hãy kiểm tra thời gian lưu trữ, lịch chạy và chính sách hỗ trợ trước khi loại bỏ.

## 12. Checklist phân tích thay đổi

Trước khi chấp thuận một thay đổi ở ranh giới, hãy xác nhận:

- [ ] Mục đích và nội dung thay đổi được mô tả cụ thể.
- [ ] Đã xác định provider, consumer, chủ sở hữu hợp đồng và hệ thống bên ngoài liên quan.
- [ ] Đã lần theo kiểu dữ liệu, ý nghĩa trường, miền giá trị, serialization và version.
- [ ] Đã kiểm tra tiền điều kiện, hậu điều kiện, bất biến, tác dụng phụ, lỗi và thời điểm hoàn tất.
- [ ] Đã kiểm tra endpoint, topic, method, header, auth, timeout, retry và delivery guarantee.
- [ ] Đã xác định tổ hợp phiên bản cũ/mới có thể cùng chạy.
- [ ] Đã đánh giá phạm vi, mức độ quan trọng của luồng nghiệp vụ và khả năng rollback.
- [ ] Đã chọn chiến lược tương thích hoặc migration phù hợp.
- [ ] Đã có schema test, contract test, behavior test và integration test tương ứng.
- [ ] Đã có metric, log và trace để phát hiện lỗi sau triển khai mà không làm lộ dữ liệu nhạy cảm.
- [ ] Đã xác định điều kiện ngừng hỗ trợ hợp đồng cũ và thông báo đến các chủ sở hữu consumer.

## 13. Kết luận

Phân tích thay đổi lan hiệu quả bắt đầu từ hợp đồng giữa các thành phần. Kiểu dữ liệu cho biết dữ liệu có hình dạng và ý nghĩa gì; hành vi cho biết thành phần cam kết làm gì và kết quả xuất hiện khi nào; giao thức cho biết các bên thiết lập và duy trì tương tác ra sao. Một thay đổi có thể ảnh hưởng một, hai hoặc cả ba khía cạnh.

Khi lần theo đồ thị phụ thuộc, xác định consumer và phân loại tác động theo từng khía cạnh, nhóm phát triển có thể dự đoán phạm vi thay đổi, chọn chiến lược chuyển đổi và thiết kế kiểm thử đúng ranh giới. Encapsulation, abstraction, adapter và dependency injection giúp cô lập chi tiết triển khai; hợp đồng ổn định cùng kiểm thử tương thích giúp sự độc lập đó được duy trì qua các lần phát hành.
