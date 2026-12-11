# Liên kết thời gian qua thứ tự gọi và thời điểm sẵn sàng

**Chương:** Các dạng liên kết  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Một thành phần có thể phụ thuộc vào thành phần khác ngay cả khi chúng chỉ giao tiếp qua interface hoặc API rất nhỏ. Nếu bên gọi phải thực hiện các thao tác theo một thứ tự ngầm định, hoặc chỉ được gọi khi bên nhận đã hoàn tất khởi tạo, hai bên đang có **liên kết thời gian** (*temporal coupling*). Hành vi đúng phụ thuộc vào lúc nào và theo trình tự nào các thao tác diễn ra.

Liên kết thời gian thường xuất hiện trong vòng đời đối tượng, khởi động ứng dụng, kết nối cơ sở dữ liệu, xử lý bất đồng bộ, đăng ký sự kiện và giao tiếp giữa các dịch vụ. Nó có thể gây lỗi dù kiểu dữ liệu và chữ ký phương thức đều hợp lệ: gọi `send()` trước `connect()`, phát sự kiện trước khi consumer đăng ký, hoặc nhận yêu cầu khi dịch vụ chưa sẵn sàng.

Thiết kế liên kết lỏng cần làm rõ các điều kiện về thứ tự và thời điểm. Khi một thao tác phụ thuộc vào trạng thái trước đó, hợp đồng nên thể hiện điều kiện đó, quản lý vòng đời ở một nơi có trách nhiệm rõ ràng hoặc cung cấp cơ chế chờ sẵn sàng đáng tin cậy. Không phải mọi thứ tự đều có thể loại bỏ; điều quan trọng là không để trình tự cần thiết trở thành kiến thức ngầm mà mỗi caller phải tự nhớ.

## 1. Hai dạng liên kết thời gian thường gặp

### 1.1. Phụ thuộc vào thứ tự gọi

Một thao tác chỉ có ý nghĩa sau khi thao tác khác đã xảy ra. Ví dụ:

```python
client = ReportClient()
client.load_schema()
client.connect()
client.run_report("monthly-sales")
```

Đoạn mã trên có thể sai nếu `load_schema()` cần kết nối đã mở, hoặc `run_report()` chỉ hoạt động sau khi cả schema và kết nối đã sẵn sàng. Caller phải biết trình tự chính xác. Nếu một caller khác bỏ sót bước hoặc đổi thứ tự, lỗi chỉ xuất hiện khi chạy.

Đây là liên kết thời gian ngay cả khi `ReportClient` được truyền qua dependency injection. DI làm rõ ai cung cấp object, nhưng không tự làm rõ object đã ở trạng thái nào và caller cần gọi những phương thức nào trước.

### 1.2. Phụ thuộc vào thời điểm sẵn sàng

Một thao tác chỉ thành công khi tài nguyên hoặc dịch vụ đã sẵn sàng. Chẳng hạn:

- Ứng dụng nhận HTTP request trước khi kết nối cơ sở dữ liệu hoàn tất.
- Consumer xử lý message trước khi tải xong cấu hình và thông tin xác thực.
- Một module phát sự kiện trước khi subscriber được đăng ký.
- Một tác vụ nền đọc cache trong khi tiến trình nạp dữ liệu ban đầu vẫn đang chạy.

Ở đây, trình tự có thể đúng về mặt ý định nhưng thời điểm thực thi chưa phù hợp. Nếu caller không có tín hiệu readiness, nó thường phải đoán bằng thời gian chờ hoặc thử lại một cách tùy tiện.

### 1.3. Cửa sổ tranh chấp giữa các thao tác

Trong môi trường đồng thời, hai thao tác có thể xen kẽ. Ví dụ, một luồng kiểm tra `is_ready == True`, nhưng luồng khác bắt đầu đóng kết nối ngay sau đó. Thao tác đầu tiên vượt qua bước kiểm tra rồi mới phát hiện tài nguyên đã bị đóng.

Đây là vấn đề về thời điểm và đồng bộ hóa, không chỉ là vấn đề thiếu một lần kiểm tra trạng thái. Hợp đồng vòng đời cần quy định cách phối hợp giữa hoạt động đang chạy và thao tác dừng, thay vì dựa vào một cờ trạng thái được đọc rời rạc.

## 2. Vì sao liên kết thời gian làm tăng rủi ro?

Liên kết thời gian tạo ra những giả định khó nhìn thấy trong chữ ký API:

- **Caller phải nhớ trình tự.** Tài liệu hoặc ví dụ có thể chỉ ra `initialize()` rồi `execute()`, nhưng compiler thường không ngăn được lời gọi sai thứ tự.
- **Trạng thái nội bộ rò rỉ ra bên ngoài.** Caller phải biết object đang mới tạo, đã kết nối, đã nạp dữ liệu hay đang đóng.
- **Thay đổi ở một nơi ảnh hưởng nhiều caller.** Nếu thứ tự khởi tạo thay đổi, mọi nơi tự điều phối vòng đời đều có thể cần sửa.
- **Lỗi phụ thuộc môi trường và tải.** Khởi động nhanh có thể che giấu race condition; máy chậm hoặc dịch vụ ngoài phản hồi trễ làm lỗi xuất hiện.
- **Kiểm thử dễ thiếu tính xác định.** Test dựa trên `sleep()` có thể lúc qua lúc trượt tùy lịch chạy của hệ điều hành và tải máy.
- **Khó phục hồi sau lỗi một phần.** Một bước khởi tạo thành công, bước tiếp theo thất bại, để lại tài nguyên hoặc trạng thái dở dang.

Một interface có thể tách caller khỏi implementation nhưng không xóa các giả định về thời gian. Nếu hợp đồng chỉ ghi `connect()`, `load()` và `execute()` mà không nêu điều kiện sử dụng, mức độ phụ thuộc thực tế vẫn cao.

## 3. Ví dụ: object yêu cầu caller tự quản lý thứ tự khởi tạo

Giả sử một dịch vụ tìm kiếm sử dụng index được tải từ đĩa:

```python
class SearchService:
    def __init__(self, index):
        self._index = index
        self._ready = False

    async def initialize(self):
        await self._index.open()
        await self._index.load_metadata()
        self._ready = True

    async def search(self, query):
        if not self._ready:
            raise RuntimeError("SearchService is not ready")
        return await self._index.search(query)
```

Mỗi caller phải nhớ gọi `await service.initialize()` trước khi gọi `search()`. Một caller quên khởi tạo sẽ nhận lỗi lúc chạy. Nếu hai caller cùng gọi `initialize()`, index có thể bị mở hoặc nạp metadata hai lần. Nếu khởi tạo thất bại giữa chừng, object vẫn tồn tại nhưng chưa có hợp đồng rõ ràng về việc thử lại hay giải phóng tài nguyên.

Một cách cải thiện là chuyển trình tự bắt buộc vào factory bất đồng bộ. Factory chỉ trả về service sau khi các bước khởi tạo cần thiết hoàn tất:

```python
class SearchService:
    def __init__(self, index):
        self._index = index

    @classmethod
    async def create(cls, index):
        await index.open()
        await index.load_metadata()
        return cls(index)

    async def search(self, query):
        return await self._index.search(query)
```

Caller sử dụng:

```python
service = await SearchService.create(index)
results = await service.search("loose coupling")
```

Factory gom thứ tự khởi tạo vào một điểm và chỉ công bố object sau khi đã sẵn sàng. Đây là một dạng đóng gói vòng đời: caller cần một `SearchService` dùng được, không cần biết từng bước mở index và nạp metadata.

Trong ứng dụng thật, factory cũng cần xử lý lỗi khởi tạo. Nếu `open()` thành công nhưng `load_metadata()` thất bại, nó phải đóng index hoặc chuyển quyền sở hữu tài nguyên cho một cơ chế cleanup rõ ràng. Nếu object có thể chuyển sang trạng thái dừng trong lúc đang được sử dụng, các phương thức cũng cần xác định hành vi khi đó.

## 4. Làm cho điều kiện sẵn sàng trở nên rõ ràng

### 4.1. Chỉ công bố thành phần sau khi khởi tạo xong

Với dependency bắt buộc, composition root (nơi tạo và nối các thành phần của ứng dụng) có thể khởi tạo chúng theo thứ tự rồi mới bắt đầu nhận công việc:

```python
async def build_application(config):
    database = Database(config.database_url)
    await database.connect()

    await database.run_migrations()

    repository = UserRepository(database)
    service = UserService(repository)
    return Application(service)


app = await build_application(config)
await app.serve()
```

Ở đây, ứng dụng chỉ bắt đầu phục vụ request sau khi cơ sở dữ liệu kết nối và migration hoàn tất. Trình tự được tập trung ở điểm khởi tạo, thay vì yêu cầu từng request tự kiểm tra và chờ các dependency.

Không phải dependency nào cũng cần chặn toàn bộ quá trình khởi động. Một chức năng tùy chọn có thể được đánh dấu chưa sẵn sàng riêng và trả trạng thái phù hợp khi được gọi. Quyết định phụ thuộc vào yêu cầu nghiệp vụ: chức năng nào bắt buộc để ứng dụng phục vụ an toàn, chức năng nào có thể tạm thời không khả dụng.

### 4.2. Dùng tín hiệu readiness thay cho phỏng đoán thời gian

Khi khởi tạo diễn ra đồng thời hoặc thành phần phải chạy nền, caller có thể cần một tín hiệu readiness rõ ràng. Tín hiệu có thể là future/promise, event, condition, trạng thái trong state machine hoặc phản hồi health endpoint.

Ví dụ với `asyncio.Event`:

```python
import asyncio


class MessageWorker:
    def __init__(self, broker):
        self._broker = broker
        self._ready = asyncio.Event()

    async def run(self):
        await self._broker.connect()
        await self._broker.subscribe("orders")
        self._ready.set()
        await self._consume_messages()

    async def wait_until_ready(self, timeout=5):
        await asyncio.wait_for(self._ready.wait(), timeout=timeout)
```

Một thành phần điều phối có thể chờ `wait_until_ready()` trước khi gửi công việc đến worker. Tín hiệu này biểu thị một điều kiện cụ thể: kết nối đã mở và subscription đã được xác nhận. Nó có ý nghĩa hơn việc chờ cố định hai giây rồi giả định worker đã sẵn sàng.

Trong triển khai hoàn chỉnh, cần gắn readiness với toàn bộ vòng đời. Nếu worker lỗi hoặc bắt đầu dừng, trạng thái sẵn sàng phải được thu hồi; nếu kết nối được tạo lại, readiness chỉ được công bố sau khi subscription hoạt động trở lại. Cũng cần quy định timeout, hủy tác vụ và lỗi khởi tạo để caller không chờ vô hạn.

### 4.3. Phân biệt trạng thái khởi động, sẵn sàng và đang phục vụ

Một cờ boolean đơn giản đôi khi không đủ. Thành phần có thể có các trạng thái:

| Trạng thái | Ý nghĩa | Hành vi phù hợp |
|---|---|---|
| `NEW` | Chưa bắt đầu khởi tạo | Chưa nhận yêu cầu nghiệp vụ |
| `STARTING` | Đang kết nối hoặc nạp tài nguyên | Báo chưa sẵn sàng; cho phép chờ có giới hạn |
| `READY` | Các điều kiện bắt buộc đã thỏa mãn | Nhận và xử lý yêu cầu |
| `STOPPING` | Đang ngừng nhận công việc và giải phóng tài nguyên | Từ chối yêu cầu mới; hoàn tất hoặc hủy công việc đang chạy theo chính sách |
| `STOPPED` | Đã dừng | Không nhận yêu cầu |
| `FAILED` | Khởi tạo hoặc vận hành thất bại không thể tự phục hồi | Báo lỗi và chờ cơ chế phục hồi hoặc khởi động lại |

State machine giúp hợp đồng thể hiện các chuyển tiếp hợp lệ. Ví dụ, `STARTING` có thể chuyển sang `READY` hoặc `FAILED`; `READY` có thể chuyển sang `STOPPING`; một object `STOPPED` không nên âm thầm quay lại `READY` nếu không có quy trình khởi động lại được định nghĩa.

Khi có nhiều luồng hoặc coroutine, kiểm tra trạng thái và bắt đầu thao tác cần được phối hợp với việc dừng. Nếu chỉ kiểm tra `READY` rồi thực hiện sau đó, trạng thái có thể đổi ngay giữa hai bước. Có thể cần lock, semaphore, cơ chế drain request đang chạy hoặc một abstraction quản lý vòng đời để tránh đóng tài nguyên khi vẫn có thao tác sử dụng.

## 5. Những cách xử lý liên kết thời gian trong các tình huống phổ biến

### 5.1. Khởi tạo và dependency injection

Constructor nên nhận những dependency đã được tạo ở trạng thái hợp lệ. Tránh khởi chạy tác vụ nền, thực hiện I/O kéo dài hoặc âm thầm tạo kết nối trong constructor đồng bộ, vì caller khó biết lúc nào object thật sự dùng được.

Nếu cần I/O khi khởi tạo, dùng factory bất đồng bộ hoặc một bước bootstrap tập trung. Điểm nối phụ thuộc phải đợi những dependency bắt buộc sẵn sàng trước khi truyền chúng cho thành phần nghiệp vụ hoặc bắt đầu nhận request.

DI làm rõ nguồn cung cấp dependency; factory hoặc lifecycle manager làm rõ thời điểm dependency có thể sử dụng. Hai cơ chế giải quyết hai phần khác nhau của bài toán.

### 5.2. Đăng ký và phát sự kiện

Với event nội bộ trong bộ nhớ, thứ tự đăng ký subscriber và phát sự kiện có thể quyết định subscriber có nhận được sự kiện hay không. Nếu producer phát một sự kiện chỉ tồn tại trong thời gian ngắn trước khi subscriber đăng ký, sự kiện có thể bị mất.

Nếu yêu cầu nghiệp vụ cần bảo đảm nhận sự kiện, hãy dùng cơ chế có xác nhận đăng ký hoặc lưu giữ sự kiện. Với message broker, consumer thường cần tạo subscription, xác nhận trạng thái sẵn sàng và quản lý offset/acknowledgement. Với sự kiện cần được phát cùng giao dịch ghi dữ liệu, transactional outbox có thể giúp tránh trường hợp dữ liệu đã commit nhưng sự kiện không được phát.

Không nên xem việc “đợi consumer khởi động xong” bằng một khoảng `sleep()` là bảo đảm giao nhận. Thời gian khởi động thay đổi theo tải và môi trường; hợp đồng phải dựa trên xác nhận hoặc cơ chế lưu trữ bền vững phù hợp.

### 5.3. Gọi dịch vụ qua mạng

Một dịch vụ có thể đã mở cổng TCP hoặc HTTP nhưng chưa sẵn sàng thực hiện nghiệp vụ. Ví dụ, tiến trình đã chạy nhưng chưa kết nối được database, chưa tải model hoặc chưa hoàn tất migration.

Phân biệt các tín hiệu vận hành:

- **Liveness:** tiến trình còn hoạt động hay đã bị treo; dùng để quyết định có cần khởi động lại hay không.
- **Readiness:** tiến trình có thể nhận loại công việc đang được hỏi hay chưa; dùng để điều phối traffic.
- **Startup:** ứng dụng đã hoàn tất giai đoạn khởi động ban đầu hay chưa; hữu ích khi khởi động có thể kéo dài.

Readiness cần phản ánh những dependency thực sự cần cho việc phục vụ. Nếu mọi dependency tùy chọn đều làm endpoint báo không sẵn sàng, ứng dụng có thể bị loại khỏi traffic dù phần lớn chức năng vẫn dùng được. Ngược lại, báo sẵn sàng quá sớm khiến request đến khi hệ thống chưa thể xử lý.

Ở phía caller, đặt timeout có giới hạn và xử lý lỗi tạm thời một cách có chủ đích. Retry nên có backoff và giới hạn số lần; với thao tác có thể bị gửi lại, cần idempotency key hoặc cơ chế chống thực hiện trùng. Retry không thay thế việc xác định điều kiện readiness và không làm cho một thao tác không an toàn trở nên an toàn.

### 5.4. Giao dịch và tài nguyên có vòng đời

Một số thao tác có thứ tự bắt buộc theo bản chất, chẳng hạn mở transaction trước khi đọc/ghi và commit hoặc rollback trước khi trả tài nguyên về pool. Thay vì để caller gọi `begin()`, `commit()` và `close()` thủ công trên nhiều nhánh, context manager có thể đóng gói vòng đời:

```python
async with database.transaction() as transaction:
    await transaction.execute(
        "UPDATE accounts SET balance = balance - ? WHERE id = ?",
        (amount, source_account_id),
    )
    await transaction.execute(
        "UPDATE accounts SET balance = balance + ? WHERE id = ?",
        (amount, destination_account_id),
    )
```

Context manager làm rõ phạm vi transaction và đảm bảo đường thoát bình thường hoặc có lỗi đều đi qua cơ chế kết thúc thích hợp. Caller vẫn quyết định nội dung giao dịch, nhưng không cần tự quản lý mọi bước giải phóng tài nguyên.

## 6. Không dùng thời gian chờ cố định để che giấu điều kiện sẵn sàng

Một cách xử lý thường gặp là thêm thời gian chờ:

```python
await start_worker()
await asyncio.sleep(2)
await worker.process_next()
```

Đoạn mã này giả định worker luôn sẵn sàng trong hai giây. Trên máy phát triển, giả định có thể đúng; khi tải cao hoặc dependency phản hồi chậm, nó thất bại. Nếu worker khởi động nhanh, chương trình lại lãng phí thời gian.

Thời gian chờ cố định phù hợp với việc điều tiết tốc độ trong một số trường hợp, nhưng không phải tín hiệu xác nhận readiness. Hãy chờ một điều kiện có thể quan sát được, với timeout để giới hạn thời gian chờ:

```python
await worker.wait_until_ready(timeout=5)
await worker.process_next()
```

Nếu hết thời gian, caller cần nhận lỗi cụ thể và quyết định có thử lại, từ chối yêu cầu hay dừng khởi động. Không nên tiếp tục như thể dependency đã sẵn sàng.

## 7. Kiểm thử liên kết thời gian

Kiểm thử cần bao phủ cả thứ tự hợp lệ, lời gọi quá sớm và chuyển trạng thái trong lúc hoạt động:

1. **Kiểm thử thứ tự khởi tạo:** xác nhận factory chỉ trả về sau khi tất cả bước bắt buộc hoàn tất.
2. **Kiểm thử readiness:** xác nhận request đến sớm được chờ có giới hạn hoặc bị từ chối theo hợp đồng.
3. **Kiểm thử lỗi giữa chừng:** giả lập một bước khởi tạo thất bại và xác nhận tài nguyên đã mở được giải phóng.
4. **Kiểm thử dừng:** xác nhận hệ thống ngừng nhận yêu cầu mới, xử lý hoặc hủy công việc đang chạy theo chính sách rồi mới đóng dependency.
5. **Kiểm thử cạnh tranh:** tạo hai thao tác đồng thời để kiểm tra không có hai lần khởi tạo không mong muốn hoặc sử dụng tài nguyên sau khi đóng.

Nên dùng fake, future, event hoặc barrier để điều khiển chính xác thời điểm trong test. Tránh dựa vào `sleep()` để hy vọng một tác vụ đã chạy đến bước mong muốn.

Ví dụ, một test có thể giữ bước kết nối bằng event, xác nhận worker chưa báo sẵn sàng, sau đó mở event và xác nhận worker chỉ báo ready sau khi subscription hoàn tất. Cách này kiểm tra được quan hệ thứ tự một cách xác định mà không phụ thuộc tốc độ máy.

Ngoài unit test, nên có integration test cho các điểm mà readiness phụ thuộc vào hệ thống thật, như xác nhận database chấp nhận truy vấn hoặc broker xác nhận subscription. Test double có thể kiểm tra trình tự của ứng dụng nhưng không chứng minh dịch vụ bên ngoài đã sẵn sàng trong môi trường triển khai.

## 8. Khi nào nên giữ thứ tự và khi nào nên loại bỏ nó?

Không phải mọi thứ tự đều là thiết kế kém. Một transaction phải bắt đầu trước khi thao tác dữ liệu; một file phải được mở trước khi đọc; một consumer phải có subscription trước khi kỳ vọng nhận message. Những quan hệ này xuất phát từ ngữ nghĩa của công việc.

Nên giữ trình tự khi nó phản ánh một quy tắc thực và không thể thay thế bằng thao tác nguyên tử hoặc hợp đồng khác. Khi đó, hãy làm cho nó dễ thấy qua API, state machine, context manager, factory hoặc tín hiệu readiness. Hãy gom việc điều phối vào thành phần sở hữu vòng đời thay vì buộc nhiều caller tự phối hợp.

Nên xem lại thiết kế khi:

- caller phải gọi nhiều phương thức theo thứ tự không được thể hiện trong hợp đồng;
- cùng một chuỗi khởi tạo bị sao chép ở nhiều nơi;
- một thao tác chỉ chạy được trong một khoảng thời gian ngắn không rõ ràng;
- caller phải dùng `sleep()` hoặc polling tùy tiện để đoán trạng thái;
- thay đổi thứ tự khởi tạo của một module làm hỏng nhiều thành phần không liên quan;
- object có trạng thái dở dang mà API không cho biết cách phục hồi hoặc giải phóng.

Có thể đặt câu hỏi: **Nếu một caller mới chỉ nhìn vào hợp đồng công khai, họ có thể biết khi nào thao tác hợp lệ và phải làm gì khi dependency chưa sẵn sàng không?** Nếu câu trả lời là không, ranh giới đang để lộ một phụ thuộc thời gian chưa được quản lý tốt.

## 9. Quy trình thiết kế ranh giới có điều kiện thời gian

Khi một thành phần phụ thuộc vào thứ tự hoặc readiness, hãy thực hiện các bước sau:

1. **Liệt kê trạng thái và điều kiện trước.** Xác định thao tác nào cần kết nối, cấu hình, subscription hoặc dữ liệu đã sẵn sàng.
2. **Xác định ai sở hữu vòng đời.** Chọn một factory, composition root hoặc lifecycle manager chịu trách nhiệm khởi tạo, công bố readiness và dừng tài nguyên.
3. **Đưa điều kiện vào hợp đồng.** Dùng factory trả về object đã sẵn sàng, API chờ readiness có timeout, context manager hoặc state machine phù hợp.
4. **Quy định hành vi khi lỗi.** Nêu rõ timeout, retry, hủy, cleanup và khả năng khởi tạo lại.
5. **Phối hợp với truy cập đồng thời.** Bảo đảm việc kiểm tra trạng thái, nhận công việc và đóng tài nguyên không tạo ra race condition.
6. **Kiểm thử bằng đồng bộ hóa xác định.** Điều khiển thứ tự bằng event hoặc barrier, kiểm tra cả trường hợp thành công và lỗi giữa chừng.

## 10. Kết luận

Liên kết thời gian xuất hiện khi hành vi của một thành phần phụ thuộc vào thứ tự gọi, trạng thái vòng đời hoặc thời điểm dependency sẵn sàng. Nó có thể tồn tại ngay cả khi các thành phần đã được tách qua interface và dependency injection, vì hợp đồng vẫn có thể để caller tự đoán trình tự.

Hãy làm rõ điều kiện thời gian bằng cách đóng gói khởi tạo, quản lý vòng đời tại một điểm, công bố readiness bằng tín hiệu có thể kiểm chứng và quy định hành vi khi timeout hoặc lỗi. Với các thứ tự vốn có của nghiệp vụ, hãy giữ chúng trong hợp đồng và kiểm thử một cách xác định. Nhờ vậy, caller chỉ cần dựa vào điều kiện cộng tác rõ ràng, còn hệ thống giảm lỗi do khởi động sớm, gọi sai thứ tự và tranh chấp thời điểm.
