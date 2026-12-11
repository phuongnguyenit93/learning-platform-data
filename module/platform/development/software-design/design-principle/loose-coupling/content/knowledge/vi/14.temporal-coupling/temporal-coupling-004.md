# Giảm yêu cầu khởi tạo toàn hệ thống theo một trình tự cứng

**Chương:** Liên kết thời gian  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Một ứng dụng thường có nhiều thành phần cần khởi tạo trước khi phục vụ công việc: kết nối database, cache, message consumer, bộ gửi thông báo, bộ lập lịch, HTTP server và các client tới hệ thống ngoài. Nếu toàn bộ ứng dụng phải khởi tạo theo một chuỗi cố định, một thành phần chậm hoặc không sẵn sàng có thể ngăn cả hệ thống bắt đầu hoạt động, kể cả những chức năng không phụ thuộc vào nó.

Đây là một dạng liên kết thời gian ở cấp hệ thống. Các thành phần bị ràng buộc bởi thứ tự khởi tạo chung, thời điểm sẵn sàng và cách xử lý lỗi trong bootstrap. Chỉ cần đổi thứ tự gọi `initialize()` hoặc thêm một bước mới, nhiều module có thể phải điều chỉnh. Một dependency tùy chọn như email hoặc báo cáo có thể vô tình trở thành điều kiện để API đơn hàng hoạt động.

Giảm liên kết thời gian không có nghĩa là bỏ qua thứ tự thực sự cần thiết. Database phải sẵn sàng trước khi repository truy vấn; cấu hình và secret cần được xác thực trước khi client sử dụng chúng. Mục tiêu là thể hiện đúng quan hệ phụ thuộc, khởi tạo độc lập khi có thể, công bố readiness theo từng khả năng và giới hạn phạm vi ảnh hưởng khi một thành phần chưa sẵn sàng.

## 1. Trình tự khởi tạo cứng tạo ra vấn đề gì?

Giả sử ứng dụng thương mại điện tử có các thành phần:

- database lưu đơn hàng;
- cache danh mục sản phẩm;
- HTTP API phục vụ khách hàng;
- email sender gửi xác nhận đơn hàng;
- worker tạo báo cáo ban đêm;
- telemetry gửi metric và trace.

Một bootstrap đơn giản có thể viết như sau:

```python
async def start_application(app):
    await app.database.initialize()
    await app.catalog_cache.initialize()
    await app.email_sender.initialize()
    await app.report_worker.initialize()
    await app.telemetry.initialize()
    await app.http_server.start()
```

Chuỗi này có một số giả định ngầm:

1. Mọi thành phần đều cần sẵn sàng trước khi HTTP server nhận request.
2. Thứ tự hiện tại là thứ tự duy nhất hợp lệ.
3. Nếu email sender hoặc report worker lỗi, toàn ứng dụng phải ngừng khởi động.
4. Các bước khởi tạo không thể chạy song song.
5. Mỗi `initialize()` trả về đồng nghĩa thành phần đã sẵn sàng cho mọi thao tác.

Những giả định đó có thể không đúng. Cache có thể cần database, nhưng telemetry có thể khởi tạo độc lập. Email có thể chỉ ảnh hưởng chức năng gửi thông báo, còn API tra cứu đơn hàng vẫn hoạt động bình thường. Report worker có thể chạy sau khi HTTP API đã sẵn sàng.

Chuỗi gọi tuần tự cũng làm thời gian khởi động tăng theo tổng thời gian của mọi bước, kể cả các bước không phụ thuộc nhau. Một dịch vụ ngoài chậm có thể kéo dài thời gian khởi động toàn ứng dụng và gây lỗi health check của nền tảng triển khai.

## 2. Phân biệt thứ tự bắt buộc với thứ tự do cách tổ chức tạo ra

Không phải mọi phụ thuộc thời gian đều có thể loại bỏ. Cần phân loại trước khi thay đổi bootstrap.

### 2.1. Quan hệ phụ thuộc thực sự

Một thành phần phải đợi dependency của nó hoàn tất điều kiện cần thiết. Ví dụ:

- repository cần database connection pool đã kết nối;
- cache khởi tạo từ dữ liệu trong database cần repository hoạt động;
- HTTP route gọi use case cần các dependency bắt buộc đã được nối;
- consumer cần cấu hình, thông tin xác thực và subscription hợp lệ trước khi nhận message.

Đây là các cạnh có ý nghĩa trong dependency graph. Nếu A cần B để khởi tạo, B phải sẵn sàng trước khi A bắt đầu phần việc phụ thuộc vào B.

### 2.2. Những bước có thể độc lập

Hai thành phần không có quan hệ dữ liệu hoặc vòng đời bắt buộc có thể khởi tạo song song. Ví dụ, database pool và telemetry exporter có thể thiết lập độc lập; hai client tới hai nhà cung cấp khác nhau cũng có thể được chuẩn bị đồng thời.

Nếu một thành phần chỉ được dùng bởi một tính năng tùy chọn, nó có thể khởi tạo sau khi ứng dụng chính đã phục vụ được những tính năng bắt buộc. Khi đó, trạng thái chưa sẵn sàng cần được thể hiện ở phạm vi tính năng tương ứng.

### 2.3. Trình tự do bootstrap vô tình áp đặt

Một số thứ tự chỉ tồn tại vì tất cả lời gọi được đặt nối tiếp trong cùng một hàm. Ví dụ, telemetry được khởi tạo sau report worker chỉ vì thứ tự dòng lệnh, dù hai thành phần không phụ thuộc nhau.

Để nhận diện loại phụ thuộc này, hãy hỏi: nếu đảo thứ tự hai bước, có vi phạm dữ liệu, hợp đồng hoặc vòng đời nào không? Nếu không, chúng có thể là hai nhánh độc lập và không cần khóa vào một trình tự duy nhất.

## 3. Mô hình hóa khởi tạo như một dependency graph

Thay vì coi bootstrap là một danh sách tuyến tính, hãy mô tả các thành phần và điều kiện sẵn sàng mà chúng cần.

Ví dụ:

```mermaid
flowchart TD
    CFG["Đọc và xác thực cấu hình"]
    DB["Database pool"]
    TEL["Telemetry exporter"]
    REPO["Repository"]
    CACHE["Catalog cache"]
    API["HTTP API"]
    EMAIL["Email sender"]
    REPORT["Report worker"]
    CFG --> DB
    CFG --> TEL
    DB --> REPO
    REPO --> CACHE
    REPO --> API
    CACHE --> API
    DB --> REPORT
    CFG --> EMAIL
```

Sơ đồ cho thấy cấu hình là điều kiện chung, database cần sẵn sàng trước repository, còn telemetry và email có thể khởi tạo độc lập với nhánh repository. HTTP API cần những dependency cốt lõi mà route của nó sử dụng. Report worker có thể được khởi chạy sau hoặc theo một lifecycle riêng.

Dependency graph giúp trả lời ba câu hỏi:

- Thành phần nào thực sự cần thành phần nào?
- Những nhánh nào có thể khởi tạo song song?
- Thành phần nào là bắt buộc để ứng dụng phục vụ, thành phần nào chỉ cần cho một tính năng?

Nếu graph có chu trình, ví dụ A cần B sẵn sàng và B lại cần A sẵn sàng, có thể ranh giới trách nhiệm hoặc hợp đồng khởi tạo chưa hợp lý. Hãy tách phần cấu hình chung, dùng factory hoặc chia giai đoạn khởi tạo để loại bỏ phụ thuộc vòng, thay vì thêm một thứ tự gọi tùy tiện.

## 4. Công bố readiness theo từng thành phần

Một phương thức `initialize()` duy nhất thường không nói rõ thành phần đã hoàn thành bước nào. Nên phân biệt việc bắt đầu, hoàn tất khởi tạo và khả năng nhận công việc.

### 4.1. Các trạng thái vòng đời

| Trạng thái | Ý nghĩa | Hành vi phù hợp |
|---|---|---|
| `NEW` | Chưa bắt đầu | Chưa nhận yêu cầu |
| `STARTING` | Đang tạo tài nguyên hoặc kết nối dependency | Chưa công bố sẵn sàng |
| `READY` | Các điều kiện cần cho chức năng đã thỏa | Có thể nhận loại công việc tương ứng |
| `DEGRADED` | Một khả năng phụ trợ không hoạt động nhưng phần khác vẫn phục vụ | Chỉ hạn chế tính năng liên quan |
| `STOPPING` | Đang ngừng nhận công việc và giải phóng tài nguyên | Từ chối công việc mới, xử lý phần đang chạy theo chính sách |
| `STOPPED` | Đã dừng | Không nhận công việc |
| `FAILED` | Không thể tiếp tục theo chính sách phục hồi | Báo lỗi rõ và chờ can thiệp hoặc khởi động lại |

Không phải thành phần nào cũng cần toàn bộ trạng thái trên. Điều quan trọng là hợp đồng vòng đời xác định trạng thái nào có thể quan sát và thao tác nào hợp lệ ở mỗi trạng thái.

### 4.2. `start()` không nhất thiết đồng nghĩa với `ready`

Một worker có thể khởi chạy task nền rồi trả về ngay, trong khi nó vẫn đang kết nối broker. Nếu caller hiểu `start()` trả về là worker đã nhận message được, request có thể bị gửi quá sớm.

Hãy xác định rõ một trong các hợp đồng:

- `start()` chỉ bắt đầu tiến trình hoặc task nền;
- `wait_until_ready(timeout)` chờ điều kiện sẵn sàng cụ thể;
- `start_and_wait_ready(timeout)` chỉ trả về khi thành phần đã sẵn sàng;
- thành phần tùy chọn công bố readiness riêng và không chặn các chức năng khác.

Không nên dùng một khoảng `sleep()` cố định để phỏng đoán thời điểm sẵn sàng. Tín hiệu readiness phải dựa trên điều kiện có thể kiểm chứng như kết nối đã được xác nhận, subscription đã đăng ký hoặc dữ liệu bắt buộc đã nạp.

### 4.3. Readiness ở cấp ứng dụng và cấp tính năng

Một ứng dụng có thể sẵn sàng phục vụ API tra cứu đơn hàng nhưng chưa sẵn sàng gửi email. Nếu một health endpoint duy nhất báo toàn hệ thống chưa sẵn sàng vì email, nền tảng có thể ngừng chuyển mọi request tới ứng dụng.

Hãy phân biệt:

- **Liveness:** tiến trình còn hoạt động hay đã bị treo và cần khởi động lại.
- **Startup:** giai đoạn khởi động ban đầu đã hoàn tất hay chưa.
- **Readiness tổng thể:** ứng dụng có thể nhận traffic cốt lõi hay chưa.
- **Readiness theo capability:** một tính năng cụ thể như email, báo cáo hoặc tìm kiếm có thể hoạt động hay chưa.

Readiness tổng thể nên phản ánh dependency thực sự cần để phục vụ traffic được định tuyến tới tiến trình. Trạng thái của capability tùy chọn nên được theo dõi riêng để caller có thể xử lý đúng phạm vi.

## 5. Tổ chức bootstrap theo các giai đoạn độc lập

Một quy trình khởi tạo rõ ràng có thể gồm các giai đoạn sau:

1. Đọc và xác thực cấu hình, secret và các tham số triển khai.
2. Khởi tạo song song những dependency độc lập và bắt buộc.
3. Khởi tạo các thành phần phụ thuộc vào kết quả của giai đoạn trước.
4. Công bố readiness cho các chức năng cốt lõi.
5. Khởi chạy worker hoặc capability tùy chọn theo lifecycle riêng.
6. Theo dõi trạng thái, retry có giới hạn và cho phép graceful shutdown.

Ví dụ Python dùng `asyncio.TaskGroup` để khởi tạo database và telemetry song song, sau đó mới tạo repository và cache:

```python
import asyncio


async def start_core(database, telemetry, config):
    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(database.start())
            group.create_task(telemetry.start())

        await database.wait_until_ready(timeout=10)
        await telemetry.wait_until_ready(timeout=5)

        repository = OrderRepository(database)
        catalog_cache = CatalogCache(repository)
        await catalog_cache.load_initial_data()

        return repository, catalog_cache
    except BaseException:
        await asyncio.gather(
            database.close(),
            telemetry.close(),
            return_exceptions=True,
        )
        raise
```

Ở đây, `TaskGroup` chạy hai bước khởi tạo độc lập đồng thời và hủy task còn lại nếu một task thất bại. Sau khi cả hai hoàn tất, ứng dụng chờ readiness rồi mới tạo các thành phần phụ thuộc vào database. Khi khởi tạo core thất bại, tài nguyên đã mở được đóng trong nhánh cleanup.

Trong code production, cần phân biệt `CancelledError` và lỗi khởi tạo, bảo đảm thao tác `close()` an toàn khi thành phần chưa khởi động hoàn chỉnh, đồng thời đặt timeout cho các bước có thể treo. Nếu cần tương thích với phiên bản Python cũ hơn 3.11, có thể dùng cơ chế quản lý task tương ứng của runtime.

### 5.1. Chỉ chặn những chức năng thực sự cần thiết

Sau khi core sẵn sàng, HTTP server có thể bắt đầu phục vụ. Email sender là capability tùy chọn có thể khởi tạo riêng:

```python
async def initialize_optional_email(email_sender, capability_status):
    try:
        await email_sender.start()
        await email_sender.wait_until_ready(timeout=5)
        capability_status.mark_ready("email")
    except Exception as exc:
        capability_status.mark_degraded("email", reason=str(exc))
```

Ứng dụng có thể chạy tác vụ này ở background và giữ task để quản lý khi shutdown:

```python
email_startup_task = asyncio.create_task(
    initialize_optional_email(email_sender, capability_status)
)
await http_server.start()
```

Trong hệ thống thật, cần lưu và theo dõi task nền, xử lý cancellation, tránh nuốt lỗi ngoài phạm vi dự kiến và quyết định chính sách retry. Nếu email chưa sẵn sàng, use case gửi email nên trả lỗi capability chưa khả dụng hoặc đưa thông báo vào outbox để xử lý sau, tùy hợp đồng nghiệp vụ. Các API không cần email vẫn có thể hoạt động.

### 5.2. Không biến mọi dependency thành tùy chọn

Tách startup không có nghĩa cho phép hệ thống phục vụ khi dependency bắt buộc bị lỗi. Nếu database là nguồn dữ liệu chính cho API đơn hàng, API đó không thể báo sẵn sàng khi database chưa hoạt động.

Hãy phân loại theo từng capability. API đơn hàng có thể bắt buộc database; API xem báo cáo có thể cần report store; chức năng gửi thông báo có thể cần email provider hoặc outbox. Một dependency có thể bắt buộc với một capability nhưng không cần thiết với capability khác.

## 6. Khởi tạo lười và khởi tạo theo nhu cầu

Một cách giảm yêu cầu khởi tạo toàn hệ thống là chỉ tạo một số dependency khi tính năng thực sự cần chúng. Đây là *lazy initialization*.

Ví dụ, một client xuất báo cáo lớn chỉ được tạo khi có yêu cầu báo cáo:

```python
class ReportService:
    def __init__(self, report_client_factory):
        self._factory = report_client_factory
        self._client = None

    def _get_client(self):
        if self._client is None:
            self._client = self._factory.create()
        return self._client

    def generate(self, report_request):
        return self._get_client().generate(report_request)
```

Lazy initialization có thể giảm thời gian khởi động và tránh tạo tài nguyên không được dùng. Tuy nhiên, lần gọi đầu tiên sẽ chịu chi phí khởi tạo và có thể gặp lỗi kết nối. Nếu tính năng cần độ trễ ổn định, hãy warm up trước hoặc tạo dependency trong một lifecycle riêng trước khi đánh dấu capability sẵn sàng.

Trong môi trường đồng thời, `_get_client()` cần bảo vệ việc khởi tạo để không tạo nhiều client ngoài ý muốn. Nếu client có tài nguyên cần giải phóng, phải quản lý vòng đời của nó và đóng khi ứng dụng dừng. Không nên dùng lazy initialization để che giấu một dependency bắt buộc hoặc bỏ qua readiness.

## 7. Giảm phụ thuộc vòng trong quá trình khởi tạo

Một chuỗi khởi tạo cứng đôi khi là biểu hiện của dependency cycle:

- `OrderService` cần `NotificationService` để gửi xác nhận;
- `NotificationService` cần `OrderService` để đọc đơn hàng;
- hai service phải được tạo trước khi có thể hoàn tất constructor của nhau.

Việc khởi tạo theo thứ tự tùy ý hoặc truyền một object chưa hoàn chỉnh chỉ che giấu vấn đề. Hãy xác định nhu cầu thực sự ở mỗi phía và tách hợp đồng phù hợp.

Ví dụ, `OrderService` có thể phụ thuộc vào một `OrderRepository` và một `NotificationPort`; `NotificationService` nhận dữ liệu cần gửi qua command thay vì gọi ngược lại toàn bộ `OrderService`. Hoặc ứng dụng phát `OrderConfirmed` để một handler độc lập gửi thông báo. Cách chọn phụ thuộc vào yêu cầu đồng bộ, nhất quán và khả năng giao nhận sự kiện.

Một số hướng xử lý:

- chuyển việc tạo và nối dependency sang composition root;
- dùng factory để tạo nhóm đối tượng sau khi các dependency nền đã sẵn sàng;
- tách một hợp đồng nhỏ theo nhu cầu thực tế thay vì inject toàn bộ service;
- chuyển giao tiếp ngược thành event nếu ngữ nghĩa bất đồng bộ phù hợp;
- loại bỏ trách nhiệm trùng lặp khiến hai module cần biết lẫn nhau.

Không nên thêm event chỉ để phá một dependency cycle nếu caller cần kết quả đồng bộ ngay và không thể chấp nhận eventual consistency. Hãy chọn cơ chế theo hợp đồng nghiệp vụ.

## 8. Quản lý lỗi khởi tạo và phục hồi

Một bootstrap có nhiều thành phần có thể thất bại ở giữa. Ví dụ database đã mở, telemetry đã khởi tạo, nhưng cache không tải được dữ liệu bắt buộc. Cần có chính sách rõ cho tài nguyên đã mở và trạng thái của ứng dụng.

### 8.1. Cleanup theo thứ tự ngược

Nếu B được khởi tạo dựa trên A, khi dừng thường cần dừng B trước rồi mới giải phóng A. Đây là thứ tự ngược với dependency graph. Một lifecycle coordinator có thể lưu các thành phần đã khởi động thành công và đóng chúng theo thứ tự phù hợp.

Cleanup cần idempotent hoặc ít nhất an toàn khi gọi sau khởi tạo một phần. Không nên giả định mọi thành phần đều đã hoàn tất `start()` nếu một bước trong nhóm khởi tạo bị lỗi.

### 8.2. Timeout và retry có giới hạn

Chờ readiness không nên vô hạn. Mỗi dependency bắt buộc cần timeout phù hợp và thông báo lỗi có thể xác định. Retry nên có giới hạn, backoff và jitter nếu có nhiều tiến trình cùng thử lại.

Retry khởi tạo chỉ an toàn khi thao tác có thể lặp hoặc có cơ chế nhận diện lần khởi tạo trước. Nếu một bước đã tạo tài nguyên bên ngoài nhưng phản hồi bị mất, lần thử lại có thể tạo tài nguyên trùng. Adapter cần xử lý idempotency hoặc đối soát.

### 8.3. Phân biệt lỗi bắt buộc và lỗi capability tùy chọn

Nếu database không sẵn sàng, ứng dụng có thể không phục vụ các API cần database. Nếu email provider không sẵn sàng, có thể đánh dấu capability email degraded, lưu yêu cầu gửi vào outbox hoặc từ chối riêng thao tác gửi trực tiếp.

Không nên bắt mọi lỗi rồi tiếp tục khởi động mà không công bố trạng thái. Caller cần biết capability nào đang hoạt động để quyết định đúng.

## 9. Shutdown cũng cần tránh trình tự toàn hệ thống cứng

Liên kết thời gian không chỉ xuất hiện khi khởi động. Khi dừng, một thành phần có thể vẫn đang sử dụng dependency khác. Ví dụ, worker cần database để hoàn tất message đang xử lý; nếu đóng database trước, worker có thể mất khả năng commit hoặc ghi acknowledgement.

Một quy trình shutdown thường gồm:

1. Ngừng nhận công việc mới ở HTTP server và message consumer.
2. Chờ các request hoặc message đang xử lý hoàn tất trong thời hạn cho phép.
3. Dừng worker và scheduler phụ thuộc vào database hoặc broker.
4. Flush telemetry, outbox hoặc buffer theo hợp đồng.
5. Đóng client, connection pool và tài nguyên nền.

Thứ tự dừng thường ngược với hướng phụ thuộc: consumer dừng trước broker client; repository ngừng sử dụng trước database pool. Nếu một tác vụ không hoàn tất trong thời hạn, cần chính sách hủy hoặc phục hồi sau khi tiến trình khởi động lại.

Không nên dùng một danh sách shutdown riêng không liên hệ với dependency graph. Hãy xác định ai đang sử dụng tài nguyên nào và bảo đảm người dùng tài nguyên đã dừng trước khi giải phóng tài nguyên đó.

## 10. Kiểm thử tính độc lập của bootstrap

Kiểm thử có thể xác nhận hệ thống không còn phụ thuộc vào một trình tự tuyến tính không cần thiết.

### 10.1. Kiểm thử các thành phần độc lập khởi tạo song song

Dùng fake có event hoặc barrier để xác nhận hai bước độc lập được bắt đầu trước khi một bước hoàn tất. Không dùng `sleep()` để đoán lịch chạy.

### 10.2. Kiểm thử readiness theo capability

Giả lập email sender thất bại nhưng database và API vẫn sẵn sàng. Xác nhận readiness tổng thể của API vẫn đúng, capability email báo degraded và thao tác gửi email có hành vi theo hợp đồng.

### 10.3. Kiểm thử dependency bắt buộc

Giả lập database không kết nối được. Xác nhận ứng dụng không công bố API sẵn sàng và không nhận request cần database. Kiểm tra lỗi khởi động có đủ thông tin để vận hành xử lý.

### 10.4. Kiểm thử cleanup sau khởi tạo một phần

Cho một thành phần thất bại sau khi các thành phần khác đã mở tài nguyên. Xác nhận các tài nguyên đã mở được đóng đúng thứ tự, không để task nền hoặc connection bị rò rỉ.

### 10.5. Kiểm thử shutdown trong lúc có công việc

Giữ một request hoặc message đang xử lý, bắt đầu shutdown và xác nhận hệ thống ngừng nhận việc mới, cho phép công việc hiện tại hoàn tất trong thời hạn, sau đó mới đóng dependency.

## 11. Quy trình thiết kế bootstrap ít liên kết thời gian

Khi ứng dụng đang có một chuỗi khởi tạo dài, hãy thực hiện theo các bước:

1. **Liệt kê thành phần và tài nguyên.** Ghi nhận database, cache, worker, server, client ngoài và các tác vụ nền.
2. **Xác định dependency thực sự.** Với mỗi thành phần, nêu điều kiện cần trước khi nó có thể hoạt động.
3. **Phân loại mức độ bắt buộc.** Xác định dependency cần cho toàn ứng dụng, cho một capability hoặc chỉ cho tác vụ tùy chọn.
4. **Vẽ dependency graph.** Tìm các nhánh độc lập có thể khởi tạo song song và các chu trình cần giải quyết.
5. **Định nghĩa lifecycle và readiness.** Quy định ý nghĩa `start`, `ready`, `degraded`, `stop`, timeout và lỗi.
6. **Tổ chức composition root/coordinator.** Khởi tạo theo các tầng phụ thuộc; chạy song song những bước độc lập; quản lý task nền và cleanup.
7. **Công bố trạng thái phù hợp.** Readiness tổng thể phản ánh chức năng cốt lõi; capability tùy chọn có trạng thái riêng.
8. **Kiểm thử lỗi và shutdown.** Bao phủ khởi tạo một phần, timeout, retry, cleanup và công việc đang chạy.

Trong review, hãy hỏi: thành phần nào thực sự phải đợi thành phần nào, và một dependency không sẵn sàng ảnh hưởng tới đúng những chức năng nào? Nếu câu trả lời là “toàn bộ ứng dụng” cho mọi dependency, cần kiểm tra xem bootstrap có đang áp đặt phạm vi chờ quá rộng hay không.

## 12. Kết luận

Một trình tự khởi tạo toàn hệ thống cứng tạo liên kết thời gian giữa các thành phần, kể cả khi chúng không phụ thuộc nhau về dữ liệu hoặc chức năng. Nó làm tăng thời gian khởi động, mở rộng phạm vi lỗi và khiến thay đổi vòng đời của một module ảnh hưởng nhiều module khác.

Hãy mô hình hóa dependency graph, phân biệt điều kiện bắt buộc với bước độc lập, công bố readiness theo capability và quản lý khởi tạo, phục hồi cùng shutdown tại một lifecycle coordinator rõ ràng. Khởi tạo song song khi an toàn, trì hoãn dependency tùy chọn khi phù hợp và giữ các dependency cốt lõi ở trạng thái bắt buộc. Cách tổ chức này làm giảm yêu cầu về một trình tự toàn hệ thống duy nhất, trong khi vẫn bảo đảm mỗi thành phần chỉ nhận công việc khi các điều kiện thực sự cần thiết đã được đáp ứng.
