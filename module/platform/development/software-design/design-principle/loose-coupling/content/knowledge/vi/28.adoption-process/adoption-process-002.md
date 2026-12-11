# Khảo sát phụ thuộc công khai, phụ thuộc ẩn và quyền sở hữu

**Chương:** Quy trình áp dụng  
**Phạm vi:** SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING

Trước khi giảm coupling trong một hệ thống đang vận hành, nhóm cần biết các thành phần thực sự phụ thuộc vào nhau như thế nào và ai chịu trách nhiệm cho từng hợp đồng. Một dependency có thể nhìn thấy qua import, constructor, method signature hoặc build file. Nhưng nhiều dependency quan trọng không xuất hiện dưới dạng tham chiếu kiểu: một service đọc chung bảng database, hai consumer cùng hiểu một event schema, một module lấy URL từ biến môi trường, một class tìm bean theo tên, hoặc một quy trình chỉ hoạt động khi tác vụ khác chạy trước.

Nếu chỉ khảo sát import và dependency graph của source code, nhóm có thể bỏ sót các ràng buộc runtime, dữ liệu và vận hành. Nếu chỉ hỏi ai sở hữu repository, nhóm có thể nhầm người quản lý code với người có quyền quyết định contract. Một cuộc khảo sát tốt cần kết hợp bằng chứng tĩnh, bằng chứng lúc chạy, thông tin về dữ liệu/cấu hình và xác nhận từ owner.

Bài học này trình bày cách lập inventory cho dependency công khai và dependency ẩn, cách phân loại mối liên hệ, cách xác định ownership của code/API/event/schema/configuration, và cách biến kết quả khảo sát thành một bản đồ có thể dùng để lập kế hoạch cải tiến. Mục tiêu của SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING là giảm tác động dây chuyền khi thay đổi triển khai nhưng vẫn giữ hợp đồng cộng tác rõ ràng. Vì vậy, khảo sát phải chỉ ra cả phụ thuộc cần giảm lẫn liên kết cần giữ vì tính đúng đắn nghiệp vụ.

## 1. Vì sao phải khảo sát trước khi thay đổi?

Một module có thể trông độc lập trong source code nhưng vẫn phụ thuộc vào nhiều quy ước bên ngoài. Ví dụ:

- Checkout không import package Inventory, nhưng truy vấn trực tiếp bảng inventory trong database dùng chung.
- Một service phát event ORDER_CONFIRMED; ba consumer khác đọc payload theo một quy ước chưa được tài liệu hóa.
- Một job chỉ chạy đúng khi một service khác đã nạp dữ liệu tham chiếu.
- Một class dùng dependency injection nhưng bean được chọn theo tên cấu hình môi trường.
- Một ứng dụng đọc cùng biến môi trường PAYMENT_MODE với một batch job và cùng giả định giá trị mặc định.
- Một consumer dựa vào thứ tự event hoặc thời điểm một file được tạo, dù contract không ghi điều đó.

Những liên hệ này có thể làm thay đổi ở một nơi lan sang nhiều nơi mà không có compile error. Chúng thường chỉ được phát hiện khi integration test hoặc production gặp lỗi.

Khảo sát giúp trả lời năm câu hỏi:

1. Thành phần nào phụ thuộc vào thành phần, dữ liệu hoặc quy ước nào?
2. Dependency xuất hiện ở source/build, runtime, dữ liệu hay vận hành?
3. Bằng chứng nào cho thấy dependency đang được sử dụng thực sự?
4. Ai sở hữu implementation và ai có quyền quyết định contract?
5. Nếu dependency thay đổi hoặc ngừng hoạt động, consumer nào bị ảnh hưởng và ai cần tham gia?

Không nên bắt đầu refactor trước khi có câu trả lời đủ tin cậy cho các câu hỏi này. Một dependency bị bỏ sót có thể làm migration không đầy đủ; một owner xác định sai có thể khiến quyết định contract bị trì hoãn hoặc bị thay đổi ngoài ý muốn.

## 2. Phạm vi và đơn vị khảo sát

Trước khi thu thập dữ liệu, xác định phạm vi rõ ràng. Một cuộc khảo sát có thể tập trung vào một use case, một module, một nhóm service hoặc một luồng xuyên hệ thống.

### 2.1. Chọn một luồng nghiệp vụ làm điểm bắt đầu

Ví dụ với luồng đặt hàng:

~~~mermaid
flowchart LR
    CLIENT["Customer"] --> CHECKOUT["Checkout"]
    CHECKOUT --> INVENTORY["Inventory"]
    CHECKOUT --> PAYMENT["Payment"]
    CHECKOUT --> ORDERDB["Order database"]
    ORDERDB --> OUTBOX["Outbox"]
    OUTBOX --> BROKER["Event broker"]
    BROKER --> NOTIFY["Notification"]
    BROKER --> ANALYTICS["Analytics"]
    INVENTORY --> STOCKDB["Inventory database"]
~~~

Không chỉ ghi các mũi tên method call. Với mỗi bước, hãy kiểm tra:

- dữ liệu nào được đọc hoặc ghi;
- message/event nào được phát hoặc nhận;
- cấu hình nào quyết định endpoint, credential, tenant hoặc chế độ hoạt động;
- điều kiện thời gian/thứ tự nào phải thỏa mãn;
- ai vận hành thành phần và xử lý sự cố;
- kết quả nào caller cần để tiếp tục.

### 2.2. Xác định đơn vị dependency

Một dependency có thể nối các đơn vị khác nhau:

| Đơn vị nguồn | Đơn vị đích | Ví dụ |
|---|---|---|
| Class | Class/interface | CheckoutService gọi PaymentGateway |
| Package/module | Package/module | Checkout application import Inventory persistence |
| Service/process | Service/process | Checkout gọi Inventory qua HTTP |
| Service | Database/schema/table | Reporting đọc bảng orders do Order service ghi |
| Producer | Event/topic/schema | Order publisher phát OrderConfirmed |
| Application | Configuration/secret | Payment adapter đọc PAYMENT_API_URL |
| Job | File/object storage | Import job chờ file do export job tạo |
| Component | Runtime resource | Worker cần queue, cache hoặc distributed lock |
| Team | Contract/decision | Consumer cần owner phê duyệt thay đổi schema |

Không gộp mọi loại dependency vào một danh sách service calls. Một service có thể không gọi service khác trực tiếp nhưng vẫn phụ thuộc dữ liệu hoặc quy ước do service đó sở hữu.

## 3. Phân loại dependency cần khảo sát

Hãy phân loại mỗi mối liên hệ theo cách nó được tạo ra. Một dependency có thể thuộc nhiều nhóm cùng lúc.

### 3.1. Dependency công khai trong source code

Đây là các quan hệ thường dễ tìm bằng IDE, compiler hoặc static analysis:

- import và fully qualified type reference;
- field, constructor parameter, method parameter và return type;
- inheritance, implementation và annotation;
- static method call;
- generic type và exception;
- package/module dependency;
- public API hoặc exported package.

Ví dụ:

~~~java
public final class CheckoutService {
    private final PaymentClient paymentClient;
    private final OrderRepository orderRepository;

    public CheckoutService(
        PaymentClient paymentClient,
        OrderRepository orderRepository
    ) {
        this.paymentClient = paymentClient;
        this.orderRepository = orderRepository;
    }
}
~~~

Dependency graph có thể cho biết CheckoutService tham chiếu PaymentClient và OrderRepository. Tuy nhiên, chỉ nhìn kiểu chưa đủ để hiểu semantics, ownership, error behavior hoặc runtime destination của chúng.

### 3.2. Dependency trong build và package

Kiểm tra:

- dependency trực tiếp và bắc cầu trong Maven/Gradle/package manager;
- plugin build, annotation processor và code generator;
- version constraints, BOM và dependency lock;
- module exports/imports và package visibility;
- thư viện được dùng trong public API;
- dependency test-only so với runtime dependency.

Một thư viện có thể không xuất hiện trong source của module nhưng được kéo vào qua transitive dependency. Nếu kiểu của thư viện đó xuất hiện trong public signature, consumer có thể bị buộc phải dùng cùng version hoặc xử lý compatibility.

Phân biệt dependency được khai báo với dependency thực sự được sử dụng. Một artifact có trong build file nhưng không có đường code/runtime nào dùng đến có thể là dependency dư thừa. Ngược lại, reflection hoặc plugin loading có thể khiến dependency runtime không hiển thị như một type reference trực tiếp.

### 3.3. Dependency runtime và network

Khảo sát những tương tác chỉ xuất hiện khi ứng dụng chạy:

- HTTP, gRPC, RPC và database connection;
- message broker, topic, queue và subscription;
- cache, distributed lock và service discovery;
- plugin registry, reflection và dynamic class loading;
- scheduled job, callback và webhook;
- DNS, endpoint, proxy và certificate;
- retry, timeout, circuit breaker và fallback.

Distributed trace, service map, access log và telemetry có thể cho thấy dependency thực tế được gọi trong một luồng. Cần phân biệt dependency có thể được gọi theo code với dependency đã xuất hiện trong production traffic; cả hai đều hữu ích nhưng trả lời câu hỏi khác nhau.

### 3.4. Dependency dữ liệu và schema

Một thành phần có thể phụ thuộc vào dữ liệu do thành phần khác sở hữu mà không gọi API của nó.

Ví dụ:

- đọc/ghi chung bảng hoặc view;
- query trực tiếp schema của service khác;
- phụ thuộc tên cột, kiểu dữ liệu, nullability hoặc default;
- phụ thuộc trigger, stored procedure, cascade hoặc transaction behavior;
- cùng diễn giải một enum/status code;
- phụ thuộc format timestamp, timezone, currency hoặc identifier;
- chia sẻ object storage path hoặc file naming convention.

Database access log, query inventory, schema grants, migration history và code search có thể giúp phát hiện các liên hệ này. Cần xác định rõ ai có quyền thay đổi schema và ai chỉ là consumer được cấp quyền đọc.

### 3.5. Dependency event và message contract

Khảo sát cả producer lẫn consumer:

- topic/queue và subscription;
- event name, schema/version và semantics;
- required/optional fields;
- ordering key, partition và sequence;
- duplicate delivery, idempotency và replay;
- retry policy, dead-letter queue và retention;
- correlation ID, causation ID và workflow ID;
- consumer group và owner vận hành.

Một producer có thể không biết consumer cụ thể, nhưng các bên vẫn phụ thuộc vào event contract. Đó là coupling có chủ đích cần quản lý. Nếu consumer dùng một field hoặc quy ước không được công bố, dependency đó đang bị ẩn.

### 3.6. Dependency cấu hình và môi trường

Các dependency ẩn thường đến từ:

- environment variables;
- config server, feature flags và tenant settings;
- secret store, certificate và credential rotation;
- default value hoặc fallback theo môi trường;
- tên bean, profile hoặc conditional configuration;
- URL, topic name, database schema và filesystem path;
- timezone, locale, system clock và process environment.

Hai thành phần có thể không import nhau nhưng vẫn phải thống nhất cùng một giá trị cấu hình. Nếu một bên đổi key, default hoặc semantics, bên kia có thể ngừng hoạt động.

Không ghi secret hoặc credential vào inventory. Chỉ ghi tên cấu hình, mục đích, consumer, owner và nơi quản lý secret; không sao chép giá trị bí mật.

### 3.7. Dependency ngữ nghĩa, thời gian và trạng thái

Một số dependency không thể hiện qua type hoặc endpoint:

- consumer giả định trạng thái CREATED luôn đến trước PAID;
- job B chỉ chạy sau khi job A hoàn tất;
- service đọc một global singleton đã được khởi tạo;
- hai module cùng giả định mã trạng thái 3 có nghĩa là “đang chờ”;
- consumer giả định dữ liệu đã được đồng bộ trước khi nhận event;
- một file tồn tại được hiểu là công việc đã hoàn thành;
- nhiều request dùng chung một mutable object hoặc cache key.

Những quan hệ này thường được phát hiện qua code path, test, runbook, incident, phỏng vấn owner và quan sát runtime. Ghi rõ điều kiện và bằng chứng, không chỉ ghi nhãn hidden dependency.

## 4. Nguồn bằng chứng để phát hiện dependency

Không có một công cụ duy nhất tìm thấy mọi dependency. Kết hợp nhiều nguồn và ghi lại độ tin cậy.

| Nguồn | Có thể phát hiện | Giới hạn |
|---|---|---|
| IDE/search/static analysis | Type references, imports, method calls, package graph | Có thể bỏ sót reflection, config và runtime path |
| Maven/Gradle dependency report | Direct/transitive libraries, plugin, version | Không cho biết mọi dependency có thực sự được dùng |
| Architecture tests | Vi phạm boundary/package rule | Chỉ phát hiện điều rule đã mô tả |
| Distributed tracing | Runtime calls, latency, fan-out và lỗi | Chỉ thấy traffic được instrument và quan sát |
| API gateway/access logs | Caller, endpoint và tần suất request | Có thể thiếu internal calls hoặc batch traffic |
| Broker registry/consumer lag | Producer, consumer, topic, retry/DLQ | Registry có thể cũ hoặc thiếu owner |
| Database grants/query logs | Ai truy cập schema/table và query nào chạy | Cần quyền truy cập phù hợp và phân tích cẩn trọng |
| Config inventory | Keys, endpoint, feature flags và profile | Có thể thiếu cấu hình được tạo động |
| CI/CD và release history | Release coordination, migration coupling | Co-release không tự chứng minh coupling là không cần thiết |
| Incident/postmortem | Tác động dây chuyền đã xảy ra | Có thể thiên về lỗi nổi bật, bỏ sót dependency chưa gặp sự cố |
| Phỏng vấn owner/consumer | Semantics, workaround và trách nhiệm thực tế | Cần đối chiếu với bằng chứng kỹ thuật |

### 4.1. Bắt đầu bằng câu hỏi cụ thể

Thay vì hỏi chung “module này phụ thuộc vào đâu?”, hãy đặt câu hỏi có thể kiểm chứng:

- Khi Payment provider thay đổi API, file/package nào đã phải sửa trong lần nâng cấp gần nhất?
- Service nào đọc bảng orders ngoài Order service?
- Consumer nào đăng ký topic ORDER_CONFIRMED?
- Giá trị nào quyết định chọn endpoint payment trong production?
- Nếu message được giao lại hai lần, consumer nào đảm bảo idempotency?
- Job nào cần file hoặc dữ liệu do job khác tạo trước?
- Ai có quyền phê duyệt thay đổi schema hoặc event?

Câu hỏi cụ thể giúp chọn nguồn bằng chứng và tránh biến khảo sát thành danh sách không có tiêu chí kết thúc.

### 4.2. Dùng tìm kiếm source như một bước khám phá

Có thể tìm:

- tên class/interface/provider;
- package của SDK hoặc framework;
- tên bảng, view, column và stored procedure;
- topic, queue, event type và schema name;
- environment variable và config key;
- tên file/path, cache key và feature flag.

Tìm kiếm văn bản chỉ là bước đầu. Hãy mở context để phân biệt import không dùng, code dead, test fixture, tài liệu và đường chạy thật. Khi dependency được tạo qua reflection hoặc config, cần theo dõi nơi đăng ký và nơi sử dụng thay vì chỉ dựa vào từ khóa.

### 4.3. Kết hợp static và runtime evidence

Static analysis cho biết dependency có thể tồn tại theo cấu trúc code. Runtime evidence cho biết dependency đã được sử dụng trong một khoảng quan sát. Hai nguồn có thể không khớp:

- static có dependency nhưng traffic không xuất hiện vì feature chưa bật;
- runtime có dependency nhưng static không thấy vì URL/topic/config được tạo động;
- production trace không thấy một nhánh hiếm nhưng nhánh đó vẫn là một contract được hỗ trợ;
- test environment có một adapter khác production.

Không kết luận dependency không tồn tại chỉ vì chưa thấy traffic trong một khoảng thời gian ngắn. Ghi rõ thời gian quan sát, môi trường và giới hạn telemetry.

## 5. Quy trình khảo sát theo từng bước

### Bước 1: Chọn boundary và luồng nghiệp vụ

Ghi rõ module/service được khảo sát, use case chính, môi trường và phạm vi thời gian. Xác định điểm bắt đầu/kết thúc của luồng và các thành phần nằm ngoài boundary.

Ví dụ:

~~~text
Scope: Order confirmation
Entry point: Checkout API
Exit condition: Order reaches CONFIRMED or a terminal failure state
Included: Checkout, Inventory, Payment, Order DB, Notification
Observation window: 30 days of production traces plus release history
Excluded: Analytics backfill jobs, unless they consume order contracts
~~~

### Bước 2: Lập danh sách dependency công khai

Thu thập type references, module/build dependencies, API client, repository, event publisher/consumer và public signatures. Với mỗi dependency, ghi consumer, provider, contract và nơi khai báo.

### Bước 3: Tìm dependency ẩn

Đi qua checklist runtime, database, event, configuration, environment, filesystem, clock, shared state, ordering và operational process. Hỏi consumer và owner về workaround hoặc giả định chưa có tài liệu.

### Bước 4: Xác minh dependency đang hoạt động

Đối chiếu code path với trace, logs, database access, broker subscription và lịch chạy job. Ghi rõ dependency nào:

- đã xác nhận đang hoạt động;
- có trong code nhưng chưa thấy sử dụng;
- chỉ hoạt động trong một profile/tenant/feature flag;
- chưa đủ bằng chứng;
- đã deprecate nhưng chưa xác nhận không còn consumer.

### Bước 5: Phân loại và mô tả contract

Gắn một hoặc nhiều nhãn: compile-time, runtime, data/schema, event, configuration, semantic, temporal, state hoặc operational. Ghi điều kiện sử dụng, input/output, error behavior, timing và compatibility expectations.

### Bước 6: Xác định ownership

Xác minh người sở hữu implementation, người sở hữu contract, người vận hành và consumer đại diện. Nếu các vai trò khác nhau, ghi riêng; không tự gán một team làm owner chỉ vì họ quản lý repository.

### Bước 7: Đánh giá rủi ro và tác động

Ước lượng khả năng thay đổi/lỗi, phạm vi consumer, mức độ quan trọng, khả năng phát hiện/phục hồi và chi phí phối hợp. Đánh dấu độ tin cậy của đánh giá.

### Bước 8: Xác nhận inventory với các bên liên quan

Gửi danh sách dependency cho owner/consumer để xác nhận semantics và quyền sở hữu. Ghi disagreement hoặc unknown thành việc cần làm; không âm thầm biến giả định thành sự thật.

### Bước 9: Tạo backlog cải tiến

Chọn dependency cần giảm, dependency cần giữ và dependency cần điều tra thêm. Mỗi action phải có owner, outcome, verification và điều kiện hoàn tất.

## 6. Mẫu dependency inventory

Một inventory nên đủ chi tiết để người khác xác minh và sử dụng trong quyết định kiến trúc.

| Trường | Ý nghĩa |
|---|---|
| Dependency ID | Mã định danh ổn định của mối liên hệ |
| Consumer | Thành phần đang sử dụng |
| Provider/source | Thành phần hoặc tài nguyên được sử dụng |
| Dependency type | Source, build, runtime, data, event, config, semantic, temporal... |
| Contract/artifact | Type, API, table, topic, key, file hoặc quy ước |
| Direction | Ai gọi/đọc/ghi/phát/nhận |
| Evidence | File/source location, trace, query log, subscription hoặc xác nhận |
| Usage status | Active, possible, dormant, deprecated, unknown |
| Frequency/criticality | Tần suất và mức quan trọng nếu có dữ liệu |
| Change behavior | Lịch sử thay đổi và phạm vi ảnh hưởng |
| Implementation owner | Người chịu trách nhiệm implementation |
| Contract owner | Người có quyền quyết định semantics/compatibility |
| Operational owner | Người vận hành, alert và incident |
| Consumers | Danh sách consumer đã xác nhận |
| Risk/confidence | Rủi ro và độ tin cậy của nhận định |
| Decision/action | Giữ, giảm, thay contract, loại bỏ hoặc điều tra thêm |

Ví dụ inventory:

| Consumer | Provider | Loại | Bằng chứng | Owner contract | Nhận định |
|---|---|---|---|---|---|
| Checkout application | Stripe SDK | Compile-time/runtime | Import và trace payment call | Payment integration owner | Cần cô lập trong adapter |
| Checkout | Inventory entity | Data/type | Field reference và repository return type | Inventory owner | Cần application-owned result |
| Reporting | orders table | Data/schema | Query log và SQL repository | Order data owner | Cần xác định read contract |
| Notification worker | OrderConfirmed topic | Event | Subscription registry | Order event owner | Giữ event contract, thêm compatibility test |
| Checkout | PAYMENT_API_URL | Configuration | Config binding/profile | Platform config owner | Cần owner và quy tắc endpoint |
| Order workflow | Payment result before confirm | Semantic/temporal | State transition test và workflow code | Checkout owner | Giữ liên kết qua PaymentPort |
| Import job | Daily inventory file | File/temporal | Scheduler config và runbook | Inventory operations | Xác minh naming/arrival contract |

Không điền tên owner theo phỏng đoán. Nếu chưa biết, ghi unknown và tạo action xác minh.

## 7. Phát hiện dependency ẩn qua cấu hình và môi trường

Dependency cấu hình thường bị bỏ sót vì code chỉ tham chiếu một key hoặc đọc qua framework. Nhưng key đó có thể điều khiển một ràng buộc giữa nhiều thành phần.

### 7.1. Lập config inventory

Với mỗi key, ghi:

- tên key;
- thành phần đọc key;
- mục đích và semantics;
- nơi khai báo/default;
- môi trường/profile/tenant áp dụng;
- nơi lưu secret nếu là dữ liệu nhạy cảm;
- owner của key và quy trình thay đổi;
- consumer khác có dùng cùng key hay không.

Ví dụ:

| Config key | Consumer | Ý nghĩa | Owner | Rủi ro cần kiểm tra |
|---|---|---|---|---|
| PAYMENT_API_URL | Payment adapter | Endpoint provider | Payment integration | Khác nhau giữa môi trường, DNS/certificate |
| PAYMENT_MODE | Payment adapter, reconciliation job | Chế độ authorize/capture | Payment product owner | Hai process có thể dùng semantics khác |
| ORDER_EVENT_TOPIC | Outbox publisher, consumers | Kênh event | Platform/event owner | Rename topic làm mất subscriber |
| DEFAULT_TIME_ZONE | Reporting job | Cách diễn giải ngày | Data/reporting owner | Kết quả khác giữa môi trường |
| INVENTORY_RESERVATION_TTL | Inventory service, cleanup job | Thời hạn reservation | Inventory domain owner | Consumer giả định TTL khác |

Không sao chép giá trị secret vào bảng, ticket hoặc ADR. Chỉ ghi key/reference và nơi quản lý.

### 7.2. Kiểm tra default và fallback

Một dependency có thể nằm trong default value:

~~~java
String topic = environment.getProperty(
    "order.events.topic",
    "orders-v1"
);
~~~

Producer có thể publish vào orders-v1 khi key thiếu, trong khi consumer ở môi trường khác nghe orders. Code không tạo compile-time dependency nhưng hệ thống phụ thuộc vào sự thống nhất cấu hình.

Hãy xác định:

- default có được dùng ở production không;
- ai thay đổi key;
- config rollout có nguyên tử giữa producer và consumer không;
- có validation khi startup không;
- có alert khi publish vào topic không có consumer không.

### 7.3. Kiểm tra global state và môi trường

Các ví dụ khác:

- System.getenv() hoặc system property được đọc ở nhiều nơi;
- static singleton giữ cache hoặc client;
- system clock và timezone mặc định;
- locale mặc định ảnh hưởng format số/ngày;
- working directory và file path phụ thuộc host;
- environment-specific bean/profile làm thay implementation.

Không phải mọi global value đều cần tạo abstraction. Hãy ghi nhận chúng, xác định có làm thay đổi hành vi hoặc khả năng kiểm thử không, rồi chọn biện pháp tương xứng như configuration binding có validation, injected Clock, explicit locale hoặc composition root.

## 8. Phát hiện dependency dữ liệu và schema

Shared database là một nguồn coupling khó nhận ra nếu chỉ nhìn service API.

### 8.1. Khảo sát read/write ownership

Với mỗi schema/table:

- service nào tạo và migrate schema;
- service nào được quyền insert/update/delete;
- consumer nào chỉ đọc;
- consumer nào dùng view/materialized view;
- có query nào dựa vào column không công bố;
- có trigger/procedure/constraint nào là một phần của contract;
- ai thông báo và phê duyệt breaking migration.

Một nguyên tắc hữu ích là mỗi data set cần có owner có thẩm quyền. Consumer có thể được cấp read access theo một hợp đồng dữ liệu rõ, nhưng quyền truy cập database không tự động trao quyền thay đổi schema.

### 8.2. Phân biệt data sharing với contract sharing

Hai module cùng dùng một bảng không nhất thiết luôn sai. Một reporting consumer có thể đọc read replica hoặc view được quản lý để phục vụ phân tích. Rủi ro tăng khi consumer:

- đọc trực tiếp bảng transactional và dựa vào cột nội bộ;
- ghi dữ liệu thuộc quyền sở hữu của service khác;
- dựa vào trigger hoặc default không được công bố;
- cập nhật enum/status theo cách tự định nghĩa;
- cần release đồng thời mỗi khi schema đổi.

Khi cần tách, có thể chuyển sang API, event, CDC hoặc read model. Chọn dựa trên freshness, consistency, volume, ownership và chi phí vận hành.

### 8.3. Lập bảng schema consumers

| Schema/table | Owner | Reader | Writer | Contract được công bố? | Rủi ro |
|---|---|---|---|---|---|
| orders.order_header | Order | Checkout, Reporting | Order | Một phần | Reporting dựa vào column nội bộ |
| inventory.stock_balance | Inventory | Inventory, Legacy batch | Inventory, Legacy batch | Không | Có writer ngoài owner |
| payments.payment_record | Payment | Payment, Reconciliation | Payment | Có API, DB chưa công bố | Reconciliation đọc trực tiếp |

Đây là ví dụ minh họa. Trong inventory thực tế, xác minh reader/writer bằng grants, query logs, code và owner; không suy ra chỉ từ tên service.

## 9. Phát hiện dependency event và message

Event thường được coi là cách giảm coupling vì producer không gọi consumer. Nhưng producer và consumer vẫn phải chia sẻ contract.

### 9.1. Lập event catalog

Với mỗi event, ghi:

- event name và schema/version;
- fact nghiệp vụ được mô tả;
- producer và producer owner;
- consumer/subscription và consumer owner;
- required/optional fields;
- event ID, aggregate ID, correlation/causation ID;
- ordering/version semantics;
- retention, replay và DLQ policy;
- compatibility và deprecation policy.

### 9.2. Phát hiện consumer không đăng ký chính thức

Một consumer có thể đọc topic qua cấu hình động hoặc một shared consumer library. Kiểm tra:

- broker subscription/consumer group;
- deployment configuration;
- code search event name/topic;
- schema registry usage;
- runtime consumer metrics;
- runbook và ownership registry.

Consumer không xuất hiện trong một registry chưa chắc không tồn tại. Trước khi xóa event hoặc đổi schema, cần có bằng chứng từ nhiều nguồn và thời gian quan sát đủ bao phủ batch/seasonal jobs.

### 9.3. Xác định semantics, không chỉ schema

Hai payload có cùng field nhưng khác ý nghĩa vẫn là breaking change. Ví dụ:

- createdAt đổi từ thời điểm tạo request sang thời điểm commit;
- amount đổi từ đơn vị đồng sang đơn vị xu;
- status=PAID đổi từ authorized sang captured;
- event phát trước commit thay vì sau commit;
- một field trước đây luôn có nay có thể null;
- consumer từng nhận một event cho mỗi order nay nhận event theo batch.

Ownership phải bao gồm quyền quyết định semantics và compatibility, không chỉ quyền merge file schema.

## 10. Xác định quyền sở hữu

Owner có thể chỉ nhiều trách nhiệm khác nhau. Không nên gộp tất cả vào một trường.

### 10.1. Các vai trò ownership

| Vai trò | Trách nhiệm |
|---|---|
| Implementation owner | Duy trì code và cách triển khai |
| Contract owner | Quyết định semantics, schema, compatibility và deprecation |
| Data owner | Quyết định quyền ghi, chất lượng và lifecycle dữ liệu |
| Operational owner | Monitoring, on-call, incident, capacity và recovery |
| Consumer representative | Đại diện nhu cầu và khả năng tương thích của caller |
| Security/privacy owner | Quyết định phân loại dữ liệu, quyền truy cập và xử lý secret khi liên quan |

Một team có thể giữ nhiều vai trò, nhưng cần ghi rõ vai trò nào đang được đảm nhận. Ví dụ, Platform có thể vận hành broker nhưng Order team vẫn sở hữu semantics của OrderConfirmed.

### 10.2. Ownership của API

Với API, xác định:

- ai quyết định resource và operation semantics;
- ai duy trì OpenAPI/protobuf contract;
- ai phê duyệt breaking change;
- ai quản lý version và deprecation;
- ai xử lý incident phía provider;
- consumer nào cần được thông báo và có thể kiểm thử tương thích.

Không mặc định đội vận hành API gateway là owner của business API.

### 10.3. Ownership của event

Producer team thường sở hữu fact và schema event, nhưng consumer có trách nhiệm xác nhận nhu cầu và xử lý tương thích. Broker/platform team sở hữu hạ tầng giao nhận, không nhất thiết sở hữu semantics nghiệp vụ.

Một event catalog nên chỉ rõ:

- business owner;
- producer owner;
- schema/contract owner;
- platform/broker operator;
- consumer list và consumer contact.

### 10.4. Ownership của dữ liệu

Data owner chịu trách nhiệm về định nghĩa, chất lượng, quyền truy cập và lifecycle. DBA hoặc platform team có thể vận hành database nhưng không nhất thiết có quyền quyết định semantics của dữ liệu nghiệp vụ.

Với shared database, ghi rõ:

- ai là writer có thẩm quyền;
- ai được đọc và theo hợp đồng nào;
- ai quản lý migration;
- ai duyệt thay đổi field hoặc enum;
- ai xử lý dữ liệu sai hoặc backfill.

### 10.5. Khi ownership chưa rõ

Không tự gán owner theo suy đoán. Ghi:

- owner hiện tại: unknown/unconfirmed;
- bằng chứng đã tìm;
- nhóm cần xác nhận;
- quyết định nào đang bị chặn;
- ngày hoặc điều kiện cần xác minh.

Trong lúc chưa xác định được owner, tránh thực hiện breaking change lên contract đó. Có thể tiếp tục khảo sát độc lập và tạo action để tìm đúng người chịu trách nhiệm.

## 11. Mẫu ownership map

Một ownership map nối dependency inventory với người có quyền quyết định và người chịu trách nhiệm vận hành.

| Artifact/contract | Implementation owner | Contract owner | Operational owner | Consumers | Change approval |
|---|---|---|---|---|---|
| Payment API | Payment integration | Payment domain | Payment on-call | Checkout, Refund | Payment contract owner |
| OrderConfirmed event | Order publisher | Order domain | Event platform | Notification, Analytics | Order event owner |
| orders schema | Order persistence | Order data owner | Database platform | Order, Reporting | Data owner + migration process |
| PAYMENT_API_URL | Payment adapter/config | Payment integration | Platform config | Payment adapter, reconciliation | Config owner |
| Inventory reservation policy | Inventory service | Inventory domain | Inventory on-call | Checkout | Inventory domain owner |

### 11.1. RACI có thể bổ sung, không thay thế owner rõ ràng

Với thay đổi lớn, RACI giúp ghi ai thực hiện, ai chịu trách nhiệm cuối, ai cần tham vấn và ai cần được thông báo:

| Hoạt động | Responsible | Accountable | Consulted | Informed |
|---|---|---|---|---|
| Thay đổi payment contract | Payment engineer | Payment contract owner | Checkout consumer | Platform/on-call |
| Migration orders schema | Order engineer | Order data owner | Reporting consumers, DBA | Support/on-call |
| Đổi broker retention | Platform engineer | Messaging platform owner | Producer/consumer owners | Service teams |

RACI chỉ hữu ích khi gắn với người/nhóm thực tế và quy trình ra quyết định của tổ chức. Không dùng bảng mẫu này để tự gán trách nhiệm cho team chưa xác nhận.

## 12. Đánh giá mức độ tin cậy của inventory

Một inventory có thể chứa dữ kiện đã xác minh, giả thuyết và khoảng trống. Hãy phân biệt chúng.

| Mức bằng chứng | Ví dụ | Cách ghi |
|---|---|---|
| Confirmed | Trace và code đều cho thấy Checkout gọi Payment API | Confirmed; kèm source/time window |
| Strong evidence | Query log cho thấy batch đọc bảng inventory, owner xác nhận | High confidence |
| Indicated | Search thấy topic name trong config nhưng chưa xác nhận consumer active | Medium confidence |
| Hypothesis | Một job có vẻ phụ thuộc file do job khác tạo | Needs verification |
| Unknown | Không tìm được owner hoặc consumer list đầy đủ | Unknown; action required |

Độ tin cậy nên dựa trên nguồn, thời gian và phạm vi quan sát. Không biến không tìm thấy thành không tồn tại.

### 12.1. Ghi khoảng trống quan sát

Ví dụ:

- trace chỉ bật cho 80% request;
- batch job chạy mỗi quý chưa xuất hiện trong cửa sổ 30 ngày;
- broker registry không liệt kê consumer chạy qua shared library;
- database audit chỉ giữ log 7 ngày;
- staging có cấu hình khác production;
- một consumer thuộc nhóm khác chưa phản hồi xác nhận.

Ghi các giới hạn này giúp người đọc không diễn giải inventory như bản đồ tuyệt đối.

## 13. Ưu tiên dependency sau khảo sát

Không phải mọi dependency đều cần loại bỏ. Phân loại kết quả theo hành động:

| Nhóm hành động | Khi phù hợp | Ví dụ |
|---|---|---|
| Keep and document | Dependency ổn định, cần thiết và có owner | Workflow cần Payment outcome |
| Isolate | Implementation biến động hoặc không nên lộ | SDK thanh toán qua adapter |
| Formalize contract | Quan hệ tồn tại nhưng semantics chưa rõ | Event schema/status |
| Assign ownership | Không có người quyết định hoặc vận hành rõ | Shared database view |
| Observe further | Chưa đủ bằng chứng về usage | Consumer topic chưa xác minh |
| Remove | Dependency không dùng và đã xác nhận không có consumer | Library hoặc config key dư |
| Migrate | Coupling hiện tại gây rủi ro lớn | Chuyển shared table read sang read API/view contract |

### 13.1. Đánh giá rủi ro

Với mỗi dependency, xem:

- khả năng thay đổi hoặc lỗi;
- số lượng và mức quan trọng của consumer;
- tác động nếu contract bị phá;
- khả năng phát hiện trước production;
- khả năng rollback/recovery;
- chi phí phối hợp release;
- độ tin cậy của bằng chứng.

Một dependency có fan-in cao nhưng contract ổn định và owner tốt có thể được giữ. Một dependency ít consumer nhưng nằm trên payment critical path và không có error contract có thể cần ưu tiên cao.

### 13.2. Tạo action có owner và outcome

Action không nên chỉ ghi giảm coupling. Ví dụ:

| Action | Owner cần xác nhận | Outcome | Verification |
|---|---|---|---|
| Cô lập Stripe SDK khỏi Checkout application | Payment integration + Checkout | SDK types chỉ còn trong adapter | Architecture test + SDK upgrade exercise |
| Xác định reader của inventory.stock_balance | Inventory data owner | Có danh sách reader/writer đã xác nhận | Query audit + owner sign-off |
| Công bố OrderConfirmed schema ownership | Order domain | Owner, consumer và compatibility policy rõ | Event catalog + contract tests |
| Xác minh PAYMENT_MODE dùng chung | Payment config owner | Biết mọi consumer và semantics của key | Config inventory + deployment review |

Nếu owner chưa xác nhận, ghi action để tìm owner thay vì giao việc cho một nhóm tùy ý.

## 14. Ví dụ khảo sát hoàn chỉnh cho một dependency ẩn

Giả sử Checkout và Reconciliation đều đọc biến môi trường PAYMENT_MODE.

**Bước 1 — Phát hiện:** tìm kiếm cấu hình cho thấy hai ứng dụng bind cùng key.  
**Bước 2 — Xác minh usage:** runtime config cho thấy Checkout dùng giá trị AUTHORIZE, còn batch Reconciliation dùng giá trị mặc định CAPTURE.  
**Bước 3 — Phỏng vấn:** hai nhóm cho biết key từng được dùng chung nhưng semantics đã khác nhau sau một lần triển khai.  
**Bước 4 — Phân loại:** configuration coupling và semantic coupling; không phải dependency type trực tiếp.  
**Bước 5 — Ownership:** Payment domain sở hữu semantics payment; Platform config team vận hành secret/config distribution; Checkout và Reconciliation là consumers.  
**Bước 6 — Đánh giá rủi ro:** một thay đổi default có thể làm hai luồng xử lý payment khác nhau ngoài dự kiến.  
**Bước 7 — Hành động:** tách key theo capability/use case, thêm validation khi startup, ghi compatibility/migration plan và test cấu hình theo môi trường.

Điểm quan trọng là không đổi tên key trước khi xác nhận mọi consumer và deployment profile. Một consumer ít hoạt động hoặc batch chạy định kỳ có thể bị bỏ sót nếu chỉ quan sát request online.

## 15. Ví dụ khảo sát shared database

Giả sử Inventory sở hữu bảng stock_balance nhưng một batch của Checkout đọc trực tiếp bảng này để hiển thị khả năng đáp ứng đơn.

Inventory cho rằng nó sở hữu schema; Checkout cho rằng quyền SELECT cho phép tiếp tục dùng mọi cột. Đây là khác biệt giữa quyền truy cập và ownership contract.

Khảo sát cần xác định:

1. Query nào đang chạy và từ process nào?
2. Checkout dùng cột nào và diễn giải giá trị ra sao?
3. Dữ liệu có cần realtime hay có thể trễ?
4. Inventory có thể đổi cách tính available quantity mà không đổi schema không?
5. Batch có phụ thuộc transaction isolation, view hoặc index không?
6. Ai duyệt thay đổi schema và ai chịu trách nhiệm nếu batch sai?

Một phương án có thể là công bố read view hoặc API dành cho availability, hoặc tạo read model riêng nếu freshness cho phép. Không nên tự động chuyển sang API nếu volume lớn, latency thấp hoặc semantics yêu cầu snapshot; cần so sánh trade-off và owner.

## 16. Phỏng vấn owner và consumer

Code và telemetry không thể giải thích hết semantics. Phỏng vấn ngắn theo checklist giúp phát hiện workaround và giả định không được tài liệu hóa.

### Câu hỏi cho consumer

- Bạn dùng dependency này để đưa ra quyết định nào?
- Field/status nào thực sự cần?
- Điều gì xảy ra nếu field thiếu, null hoặc thay đổi semantics?
- Bạn có phụ thuộc vào thứ tự, thời gian hoặc default nào không?
- Bạn có đọc/ghi dữ liệu ngoài API công bố không?
- Bạn cần bao lâu để thích nghi với breaking change?
- Test hoặc alert nào sẽ phát hiện contract bị phá?

### Câu hỏi cho implementation/contract owner

- Ai có quyền quyết định semantics và version?
- Những consumer nào đã biết và consumer nào có thể chưa được đăng ký?
- Có deprecation/migration policy không?
- Thay đổi gần đây đã ảnh hưởng module nào?
- Có dependency runtime hoặc config nào không được ghi trong API docs?
- Ai xử lý incident, replay, backfill hoặc rollback?

### Câu hỏi cho operator

- Thành phần nào gọi/đọc resource này trong production?
- Có dashboard, trace, access log hoặc alert nào?
- Retry, timeout, retention và DLQ được cấu hình ở đâu?
- Có batch/cron/seasonal process ngoài traffic online không?
- Quy trình phục hồi hoặc replay do ai sở hữu?

Ghi lại ngày xác nhận, vai trò người xác nhận và phạm vi câu trả lời. Không cần lưu thông tin cá nhân không liên quan; chỉ cần nhóm/role hoặc owner reference theo quy ước nội bộ.

## 17. Những sai lầm thường gặp khi khảo sát

| Sai lầm | Hệ quả | Cách tránh |
|---|---|---|
| Chỉ đếm import | Bỏ sót runtime, data, config và semantic coupling | Kết hợp source, telemetry, data và owner interviews |
| Coi dependency trong build là dependency đang dùng | Backlog chứa nhiều false positive | Xác minh call path và runtime usage |
| Coi không có trace là không có dependency | Bỏ sót batch, feature hiếm hoặc telemetry thiếu | Ghi observation window và coverage |
| Chỉ tìm producer mà không tìm consumer | Đổi event có thể làm consumer ẩn hỏng | Dùng registry, code/config search và owner confirmation |
| Coi database permission là ownership | Consumer có thể thay schema ngoài thẩm quyền | Xác định writer, data owner và migration approval |
| Gán owner theo tên repository | Quyết định contract sai người | Tách implementation, contract, data và operational owner |
| Ghi secret vào inventory | Tăng nguy cơ lộ credential | Chỉ ghi key/reference và nơi quản lý |
| Đánh dấu unknown là không dùng | Xóa dependency còn hoạt động | Tạo action xác minh và kiểm tra batch/seasonal usage |
| Muốn loại bỏ mọi coupling | Làm mất invariant và tăng phức tạp | Phân biệt dependency cần giảm với contract cần giữ |
| Không lưu nguồn bằng chứng | Kết quả không thể review hoặc cập nhật | Gắn source, thời điểm, confidence và owner |

## 18. Đầu ra của một cuộc khảo sát

Một đợt khảo sát đủ dùng nên tạo ra các đầu ra sau:

1. **Scope note:** boundary, use case, môi trường và thời gian quan sát.
2. **Dependency inventory:** danh sách quan hệ công khai và ẩn cùng bằng chứng.
3. **Data/schema map:** reader, writer, schema owner và migration responsibility.
4. **Event/API catalog:** producer, consumer, contract, version và semantics.
5. **Configuration inventory:** key, consumer, default, environment và owner; không chứa secret value.
6. **Ownership map:** implementation, contract, data và operational owner.
7. **Unknowns register:** các giả thuyết hoặc consumer/owner chưa xác minh.
8. **Risk assessment:** tác động, khả năng xảy ra, recovery và confidence.
9. **Improvement backlog:** keep, isolate, formalize, assign, observe, remove hoặc migrate.
10. **Decision records:** các quyết định quan trọng và phần coupling được giữ có chủ đích.

### 18.1. Mẫu ghi nhận một dependency

~~~text
Dependency ID: DEP-042
Consumer: Checkout application
Provider: Payment provider adapter
Type: Compile-time + runtime + semantic
Contract: PaymentPort / PaymentOutcome
Evidence:
  - Application source imports provider SDK (confirmed)
  - Trace shows synchronous charge call (observed in production)
Usage status: Active
Implementation owner: Payment integration team
Contract owner: Payment domain owner
Operational owner: Payment on-call
Consumers: Checkout, Refund
Change history: SDK upgrade required application changes twice
Risk: Provider semantics leak into two workflows
Confidence: High
Decision: Isolate SDK types in adapter
Verification:
  - Architecture test
  - Shared contract tests
  - Provider upgrade exercise
Open question: Confirm reconciliation batch consumer
~~~

Mẫu này là một record duy nhất; dependency inventory thực tế có thể là bảng hoặc catalog. Điều quan trọng là mọi record có đủ nguồn, owner, trạng thái xác minh và hành động tiếp theo.

## 19. Bài tập tự thực hiện

Chọn một module hoặc luồng nghiệp vụ bạn đang làm việc. Nếu chưa có hệ thống cụ thể, dùng luồng Checkout–Inventory–Payment–Notification ở trên.

### Nhiệm vụ 1: Xác định scope

Viết scope note gồm entry point, exit condition, thành phần trong phạm vi, môi trường và observation window.

### Nhiệm vụ 2: Thu thập dependency công khai

Liệt kê ít nhất năm dependency từ source/build/API signature. Ghi consumer, provider, artifact và bằng chứng.

### Nhiệm vụ 3: Tìm dependency ẩn

Tìm ít nhất năm dependency thuộc các nhóm runtime, data/schema, event, configuration, semantic, temporal hoặc operational. Với mỗi dependency, ghi cách phát hiện và điều gì chưa được xác minh.

### Nhiệm vụ 4: Lập ownership map

Với ít nhất năm artifact/contract, xác định implementation owner, contract owner, operational owner và consumer representative. Dùng unknown nếu chưa có bằng chứng.

### Nhiệm vụ 5: Phân loại hành động

Chọn:

- hai dependency cần giữ và tài liệu hóa;
- hai dependency cần cô lập hoặc formalize contract;
- một dependency cần điều tra thêm hoặc có thể loại bỏ sau khi xác minh.

Giải thích quyết định bằng evidence và rủi ro.

### Nhiệm vụ 6: Trình bày kết quả

Tạo dependency inventory, ownership map, unknowns register và backlog cải tiến. Trình bày một dependency ẩn có tác động lớn nhất và giải thích vì sao nó không xuất hiện trong call graph thông thường.

## 20. Đáp án tham khảo rút gọn

Với luồng Checkout–Inventory–Payment–Notification, một kết quả khảo sát có thể gồm:

**Dependency công khai:**

- Checkout application → Payment SDK.
- Checkout application → Inventory service/entity.
- Checkout application → Order repository.
- Notification worker → email provider client.
- Outbox publisher → broker client.

**Dependency ẩn:**

- Checkout và Reconciliation cùng đọc PAYMENT_MODE.
- Reporting query trực tiếp orders table.
- Notification consumer giả định OrderConfirmed được phát sau commit.
- Inventory cleanup job phụ thuộc reservation TTL.
- Consumer dùng default topic name khi config thiếu.

**Ownership cần xác nhận:**

- Payment domain sở hữu semantics payment outcome.
- Payment integration sở hữu adapter/provider implementation.
- Order domain sở hữu OrderConfirmed event semantics.
- Platform team vận hành broker nhưng không tự quyết định business meaning của event.
- Order data owner phê duyệt schema/migration; DBA/platform vận hành database.
- Inventory domain sở hữu reservation policy và TTL.

**Hành động có thể đề xuất:**

- Cô lập SDK payment trong adapter.
- Xác minh và thay shared database read bằng read contract nếu freshness/volume cho phép.
- Công bố event catalog và compatibility policy.
- Tách hoặc xác thực config key đang được dùng với semantics khác nhau.
- Giữ workflow dependency vào reservation/payment outcome vì đó là điều kiện nghiệp vụ.

Đây là ví dụ minh họa. Trong dự án thật, owner và consumer phải được xác nhận; không coi tên team trong ví dụ là sự thật về tổ chức.

## 21. Thang tự đánh giá

| Mức | Mô tả |
|---|---|
| Chưa đạt | Chỉ liệt kê import hoặc service call; bỏ qua dependency ẩn và ownership |
| Đạt một phần | Có inventory nhưng thiếu evidence, confidence hoặc consumer/owner |
| Đạt | Phân loại dependency công khai/ẩn, ghi nguồn và xác định owner chính |
| Tốt | Kết hợp static/runtime/data/config evidence, có unknowns register và backlog |
| Rất tốt | Ownership được xác nhận theo vai trò, risk được ưu tiên, contract cần giữ được phân biệt với dependency cần giảm và có verification rõ |

## 22. Checklist review khảo sát

- [ ] Scope và observation window được ghi rõ.
- [ ] Có source/build dependency và runtime dependency.
- [ ] Có khảo sát database/schema reader và writer.
- [ ] Có producer, consumer và event contract inventory.
- [ ] Có config/environment inventory mà không lưu secret value.
- [ ] Đã xem xét reflection, service locator, global state và dynamic configuration.
- [ ] Có dependency semantic, temporal hoặc operational nếu tồn tại.
- [ ] Mỗi dependency có bằng chứng, trạng thái usage và confidence.
- [ ] Implementation owner, contract owner, data owner và operational owner được phân biệt.
- [ ] Unknown owner/consumer được ghi thành action, không tự suy đoán.
- [ ] Dependency cần giữ được nêu lý do nghiệp vụ/kỹ thuật.
- [ ] Dependency cần giảm có outcome và verification.
- [ ] Các giới hạn của telemetry và thời gian quan sát được ghi lại.
- [ ] Không có secret hoặc credential value trong inventory.

## 23. Kết luận

Khảo sát coupling cần đi xa hơn danh sách import và lời gọi method. Dependency có thể nằm trong build graph, runtime calls, database/schema, event contract, configuration, shared state, timing và quy trình vận hành. Kết hợp static analysis, telemetry, data access evidence, release history và xác nhận từ consumer/owner giúp tạo bức tranh thực tế hơn.

Ownership cũng cần được phân biệt theo trách nhiệm: implementation, contract, data và operation có thể thuộc các nhóm khác nhau. Khi chưa xác minh được owner hoặc consumer, ghi rõ khoảng trống và tạo action điều tra; không tự suy đoán hoặc coi thiếu bằng chứng là không có dependency.

Kết quả tốt nhất không phải danh sách mọi mối liên hệ để loại bỏ. Đó là inventory có thể kiểm chứng, ownership map rõ, các rủi ro được ưu tiên, và quyết định tách biệt dependency implementation cần giảm với hợp đồng nghiệp vụ cần giữ. Đây là nền tảng để cải tiến liên kết lỏng mà không làm mất tính đúng đắn hoặc khả năng vận hành của hệ thống.
