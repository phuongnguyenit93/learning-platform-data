# Lựa chọn API, sự kiện, batch hoặc trao đổi tệp theo yêu cầu

## 1. Mục tiêu và bối cảnh thiết kế tích hợp

Trong **ERP_IMPLEMENTATION**, ERP hiếm khi hoạt động độc lập. Hệ thống thường trao đổi dữ liệu với HRM, CRM, WMS, MES, ngân hàng, cổng nhà cung cấp, nền tảng thương mại điện tử, hệ thống thuế, quản lý dự án và kho dữ liệu. Mỗi kết nối có mục tiêu, khối lượng, tốc độ, mức độ quan trọng và cách xử lý lỗi khác nhau. Vì vậy, lựa chọn kiểu tích hợp là quyết định kiến trúc và vận hành, không đơn thuần là chọn một giao thức kỹ thuật.

Bốn kiểu trao đổi thường được cân nhắc:

- **API:** một hệ thống gọi dịch vụ của hệ thống khác để gửi yêu cầu hoặc truy vấn dữ liệu theo hợp đồng xác định.
- **Event-driven:** hệ thống phát sự kiện khi một việc nghiệp vụ xảy ra; một hoặc nhiều hệ thống đăng ký nhận và xử lý sự kiện.
- **Batch:** dữ liệu được gom thành tập hợp và xử lý theo lịch hoặc theo lô được kích hoạt.
- **File exchange:** hệ thống trao đổi tệp có cấu trúc qua kênh và quy ước được kiểm soát; việc xử lý có thể theo lịch, theo sự kiện có tệp mới hoặc theo xác nhận nhận tệp.

Các kiểu này có thể kết hợp. Ví dụ ERP dùng API để kiểm tra mã khách hàng khi tạo đơn, phát event khi hóa đơn được ghi sổ, gửi batch giao dịch cuối ngày cho ngân hàng hoặc BI, và trao đổi tệp EDI với một số nhà cung cấp. Không có một lựa chọn tốt nhất cho mọi kết nối; kiểu phù hợp phụ thuộc vào yêu cầu nghiệp vụ và khả năng thực tế của hai đầu hệ thống.

Sau bài học, người học có thể:

- Phân biệt API, event, batch và file exchange theo cơ chế, ưu/nhược điểm và phạm vi sử dụng.
- Chuyển yêu cầu nghiệp vụ thành tiêu chí lựa chọn kiểu tích hợp.
- Đánh giá độ trễ, khối lượng, tính sẵn sàng, coupling, thứ tự, tính nhất quán và khả năng phục hồi.
- Xác định source of truth, quyền sở hữu dữ liệu và hợp đồng trao đổi.
- Thiết kế retry, idempotency, replay, dead-letter, reconciliation và xử lý dữ liệu đến trễ.
- Chọn mô hình đồng bộ, bất đồng bộ hoặc kết hợp cho từng luồng ERP.
- Xây dựng ma trận quyết định, test SIT/UAT, SLA và runbook vận hành.

Bài học thuộc phạm vi lập kế hoạch và triển khai ERP: lựa chọn giải pháp tích hợp phải hỗ trợ quy trình liên phòng ban, phân quyền, di chuyển dữ liệu, kiểm thử, cutover và vận hành sau go-live.

## 2. Bắt đầu từ yêu cầu nghiệp vụ, không bắt đầu từ công nghệ

Câu hỏi đầu tiên không phải “có dùng API hay message broker không?” mà là **nghiệp vụ cần trao đổi thông tin nào, vào thời điểm nào và cần làm gì khi thông tin chưa đến hoặc đến sai**.

Một yêu cầu tích hợp cần xác định:

1. **Business outcome:** kết quả nghiệp vụ cần đạt.
2. **Data object:** đối tượng và trường dữ liệu cần trao đổi.
3. **Source/owner:** hệ thống nào tạo và chịu trách nhiệm về dữ liệu.
4. **Consumer:** hệ thống nào cần nhận hoặc truy vấn dữ liệu.
5. **Trigger:** sự kiện, hành động người dùng, lịch hoặc mốc xử lý nào kích hoạt trao đổi.
6. **Latency:** dữ liệu cần sẵn sàng trong bao lâu.
7. **Volume:** số bản ghi, kích thước payload và mức tăng trưởng.
8. **Criticality:** mức ảnh hưởng nếu trao đổi chậm, mất hoặc trùng.
9. **Consistency:** cần xác nhận ngay hay chấp nhận cập nhật trễ.
10. **Recovery:** retry, chạy lại, bù trừ hoặc xử lý thủ công như thế nào.
11. **Security:** danh tính, quyền, dữ liệu nhạy cảm và kênh truyền.
12. **Operations:** ai theo dõi, nhận cảnh báo, xử lý lỗi và ký đối soát.

Ví dụ, yêu cầu “đồng bộ tồn kho từ WMS sang ERP” chưa đủ để chọn kiểu tích hợp. Cần làm rõ ERP cần số lượng khả dụng ngay khi có giao dịch xuất kho, hay chỉ cần số liệu tổng hợp cuối ca; có cần từng movement theo lô/serial hay chỉ cần số dư; khi kết nối gián đoạn, WMS có tiếp tục hoạt động không; hệ thống nào là nguồn chuẩn về số lượng vật lý và hệ thống nào là nguồn chuẩn về giá trị kế toán.

## 3. Phân biệt bốn kiểu tích hợp

### 3.1. API

API cung cấp một giao diện có hợp đồng để hệ thống khác gọi thao tác hoặc truy vấn. Ví dụ ERP gọi API HRM để lấy thông tin nhân viên, cổng bán hàng gọi API ERP để kiểm tra trạng thái đơn hoặc dịch vụ thuế trả kết quả kiểm tra hóa đơn.

API có thể hoạt động:

- **Đồng bộ request–response:** bên gọi chờ phản hồi trong cùng luồng xử lý.
- **Bất đồng bộ qua API:** bên gọi gửi yêu cầu, nhận mã job/request rồi truy vấn trạng thái hoặc nhận callback sau.
- **Webhook/callback:** hệ thống cung cấp API gửi thông báo tới endpoint của bên đăng ký khi có kết quả/sự kiện.

API là hợp đồng truy cập dịch vụ; nó không nhất thiết đồng nghĩa với xử lý đồng bộ. Cần phân biệt thời điểm trả ACK với thời điểm nghiệp vụ hoàn tất.

### 3.2. Event-driven

Trong mô hình event-driven, hệ thống phát một thông điệp mô tả điều đã xảy ra, ví dụ `PurchaseOrderApproved`, `GoodsReceiptPosted` hoặc `CustomerUpdated`. Một broker hoặc cơ chế truyền thông điệp phân phối event tới consumer đăng ký.

Event thường được xử lý bất đồng bộ. Producer không cần biết chi tiết mọi consumer, nhưng phải có hợp đồng event và cơ chế đảm bảo consumer có thể xử lý an toàn. Một event “InvoicePosted” nói rằng hóa đơn đã được ghi sổ; nó khác với command “PostInvoice” yêu cầu một hệ thống thực hiện hành động.

### 3.3. Batch

Batch xử lý một tập hợp bản ghi trong một lần hoặc theo lịch, ví dụ xuất toàn bộ giao dịch bán hàng lúc cuối ngày, nạp bảng giá vào mỗi sáng, hoặc đồng bộ số dư ngân hàng theo chu kỳ.

Batch có thể chạy qua API, database staging, message queue hoặc tệp. Trong bài này, batch được xem là **mô hình xử lý theo lô**; file exchange là một cách vận chuyển dữ liệu có cấu trúc. Hai khái niệm có thể giao nhau nhưng không đồng nghĩa.

### 3.4. File exchange

File exchange trao đổi một hoặc nhiều tệp theo định dạng, tên, thư mục, mã hóa, chữ ký và quy trình xác nhận được thỏa thuận. Ví dụ CSV, XML, JSON Lines, EDI hoặc định dạng ngân hàng được chuyển qua SFTP hay vùng lưu trữ an toàn.

File exchange phù hợp khi đối tác đã có quy trình tệp ổn định, cần chuyển lượng dữ liệu lớn hoặc cần gói dữ liệu có thể lưu trữ và đối chiếu. Nhưng cần kiểm soát tệp thiếu, tệp trùng, tệp đến muộn, schema thay đổi, encoding, checksum và trạng thái xử lý.

## 4. Bảng so sánh nhanh

| Tiêu chí | API đồng bộ | Event-driven | Batch | File exchange |
| --- | --- | --- | --- | --- |
| Trigger | Người dùng/dịch vụ gọi | Sự kiện nghiệp vụ | Lịch hoặc yêu cầu chạy lô | Tệp được tạo/đến hoặc lịch |
| Độ trễ | Thấp nếu dịch vụ sẵn sàng | Thấp đến gần thời gian thực, tùy broker/consumer | Theo chu kỳ | Theo chu kỳ hoặc thời điểm tệp đến |
| Phản hồi | Có thể nhận ngay | ACK nhận thông điệp; xử lý sau | Kết quả sau khi lô chạy | ACK nhận tệp và báo cáo xử lý |
| Khối lượng | Tốt cho request có kích thước vừa và nhỏ; cần giới hạn | Tốt cho luồng sự kiện liên tục | Tốt cho khối lượng lớn, xử lý tổng hợp | Tốt cho gói dữ liệu lớn hoặc đối tác dùng tệp |
| Coupling | Có phụ thuộc endpoint và thời gian phản hồi | Giảm phụ thuộc thời gian giữa producer/consumer | Phụ thuộc lịch và schema lô | Phụ thuộc format, naming và lịch trao đổi |
| Thứ tự | Theo request/logic dịch vụ | Phải thiết kế partition/key và thứ tự cần thiết | Có thể sắp xếp trong lô | Theo sequence/file naming và control manifest |
| Retry/replay | Retry request có idempotency | Redelivery/replay theo offset/event ID | Chạy lại batch hoặc phần lỗi | Gửi lại tệp hoặc xử lý lại record |
| Quan sát | Request/response, latency, status code | Event lag, delivery, consumer status | Run ID, batch count, reject report | File arrival, checksum, record count |
| Rủi ro điển hình | Timeout, phụ thuộc dịch vụ, rate limit | Duplicate, out-of-order, consumer lag | Dữ liệu cũ, batch trễ, lỗi một phần | File thiếu/trùng, schema/encoding, sai phiên bản |
| Phù hợp | Tra cứu/command cần phản hồi nhanh | Thông báo thay đổi cho nhiều consumer | Tổng hợp, đồng bộ định kỳ | Trao đổi có lịch hoặc đối tác legacy |

Không nên đọc bảng như quy tắc tuyệt đối. API có thể gửi lượng lớn theo pagination; event có thể mang thông điệp nhỏ nhưng phát với tốc độ cao; batch có thể chạy mỗi phút; file có thể được xử lý ngay khi đến. Phải đánh giá cả năng lực hệ thống và điều kiện vận hành.

## 5. Tiêu chí lựa chọn quan trọng

### 5.1. Độ trễ và thời điểm cần dữ liệu

- Nếu người dùng cần biết ngay một mã khách hàng có hợp lệ để tiếp tục tạo chứng từ, API đồng bộ có thể phù hợp.
- Nếu nhiều hệ thống cần biết PO vừa được duyệt mà không làm chậm thao tác duyệt, event có thể phù hợp.
- Nếu dữ liệu chỉ cần tổng hợp sau khi đóng ca/ngày, batch có thể đủ.
- Nếu đối tác nhận dữ liệu theo cửa sổ trao đổi đã thống nhất, file exchange có thể phù hợp.

Đừng yêu cầu real-time chỉ vì nghe có vẻ hiện đại. Nếu nghiệp vụ chỉ cần dữ liệu đầu ngày hôm sau, batch có thể đơn giản và dễ đối soát hơn. Ngược lại, không dùng batch cuối ngày cho sự kiện cần chặn xuất kho ngay tại thời điểm giao dịch.

### 5.2. Khối lượng và kích thước

Đánh giá:

- Số record trung bình và đỉnh.
- Payload trung bình/tối đa.
- Tốc độ phát sinh.
- Số consumer.
- Khả năng phân trang/chia lô.
- Giới hạn API, broker, file server và hệ thống đích.
- Thời gian xử lý và cửa sổ vận hành.

Một API không nên nhận một payload khổng lồ nếu có thể chia trang hoặc dùng job bất đồng bộ. Batch lớn cần checkpoint và khả năng tiếp tục từ phần lỗi. File lớn cần checksum, chunking hoặc cơ chế truyền có thể tiếp tục nếu bị gián đoạn.

### 5.3. Tính sẵn sàng và mức phụ thuộc

API đồng bộ làm cho trải nghiệm gọi phụ thuộc vào khả năng phản hồi của dịch vụ đích. Nếu dịch vụ HRM ngừng hoạt động, ERP có thể không tạo được nhân viên mới nếu quy trình bắt buộc tra cứu ngay. Event và batch có thể tách thời điểm xử lý, nhưng tạo độ trễ và yêu cầu quản lý hàng đợi/lỗi.

Cần xác định:
- Hệ thống nào được phép tiếp tục khi bên kia mất kết nối?
- Có cache hoặc dữ liệu dự phòng không?
- Khi nào được phép dùng dữ liệu gần nhất?
- Có giao dịch nào phải dừng nếu không xác minh được?
- Ai quyết định chế độ degraded operation?

### 5.4. Coupling và khả năng thay đổi

API đồng bộ có thể tạo coupling về thời gian, schema và endpoint. Event giảm coupling thời gian nhưng consumer vẫn phụ thuộc vào ý nghĩa và version của event. Batch/file giảm phụ thuộc runtime nhưng tăng phụ thuộc vào format, lịch, naming và quy trình vận hành.

Để giảm coupling:
- Dùng contract rõ ràng và versioning.
- Không chia sẻ cấu trúc database nội bộ.
- Không để consumer phụ thuộc vào trường không được cam kết.
- Có chính sách deprecation và thời gian chuyển đổi.
- Tách adapter/transform khỏi logic nghiệp vụ cốt lõi.

### 5.5. Tính nhất quán và giao dịch

Nếu người dùng cần xác nhận kết quả ngay để tiếp tục một transaction, API đồng bộ có thể phù hợp, nhưng cần thiết kế transaction boundary. Nếu chấp nhận eventual consistency, event hoặc batch có thể phù hợp.

Không giả định hai hệ thống có chung transaction. Một PO có thể được lưu trong ERP nhưng event gửi sang WMS thất bại. Cần outbox/retry/reconciliation hoặc quy trình bù trừ; không dựa vào distributed transaction nếu nền tảng không hỗ trợ và dự án chưa thiết kế rõ.

## 6. Khi nào chọn API?

API phù hợp khi có nhu cầu truy vấn hoặc yêu cầu hành động theo hợp đồng, đặc biệt khi phản hồi cần gắn với một thao tác cụ thể.

### 6.1. Trường hợp sử dụng

- ERP kiểm tra mã khách hàng/nhà cung cấp từ master service.
- Cổng bán hàng tạo đơn hàng trong ERP.
- ERP truy vấn tỷ giá hoặc trạng thái hóa đơn.
- Dịch vụ thuế trả kết quả xác thực hóa đơn.
- Ứng dụng phê duyệt gửi quyết định vào workflow.
- Hệ thống ngoài yêu cầu ERP tạo hoặc cập nhật đối tượng theo quyền.

### 6.2. Ưu điểm

- Hợp đồng request/response rõ.
- Dễ gắn kết quả với một thao tác và hiển thị cho người dùng.
- Có thể kiểm tra dữ liệu đầu vào và trả lỗi có cấu trúc.
- Hỗ trợ tra cứu theo nhu cầu thay vì đồng bộ toàn bộ dữ liệu.
- Có thể áp dụng authentication, authorization và rate limit ở cấp dịch vụ.

### 6.3. Hạn chế và kiểm soát

- Timeout có thể khiến bên gọi không biết lệnh đã được xử lý hay chưa.
- Retry không có idempotency có thể tạo bản ghi trùng.
- Nhiều request nhỏ có thể gây tải lớn.
- Thay đổi schema hoặc endpoint có thể làm consumer hỏng.
- API đồng bộ có thể kéo giảm khả năng hoạt động nếu dependency mất kết nối.

Nên xác định timeout, retry policy, circuit breaker, rate limit, correlation ID, idempotency key, pagination, error taxonomy và SLA. Với command tạo giao dịch, phải có cơ chế tra cứu kết quả theo request/business ID trước khi gửi lại sau timeout không rõ kết quả.

### 6.4. Đồng bộ hay bất đồng bộ qua API?

| Mô hình | Dùng khi | Cách phản hồi |
| --- | --- | --- |
| Synchronous request–response | Kết quả nhanh và cần ngay | Trả kết quả nghiệp vụ trong thời hạn ngắn |
| Async job API | Xử lý lâu hoặc khối lượng lớn | Trả job ID; caller kiểm tra trạng thái |
| Callback/webhook | Consumer cần nhận kết quả khi hoàn tất | Provider gọi endpoint đã đăng ký |
| Query API | Cần lấy trạng thái/dữ liệu hiện tại | Trả dữ liệu theo quyền và filter |

Không giữ một kết nối HTTP mở quá lâu cho công việc kéo dài nếu kiến trúc có thể dùng job bất đồng bộ. Đồng thời, webhook cần xác thực, chống replay và retry có kiểm soát.

## 7. Khi nào chọn event-driven?

Event-driven phù hợp khi một thay đổi nghiệp vụ cần được thông báo cho một hoặc nhiều hệ thống, và producer không cần chờ tất cả consumer xử lý xong mới hoàn tất giao dịch gốc.

### 7.1. Trường hợp sử dụng

- ERP phát `PurchaseOrderApproved` để WMS/Procurement Portal nhận thông tin.
- ERP phát `GoodsReceiptPosted` để Finance, Inventory và BI cập nhật.
- CRM phát `CustomerChanged` để ERP cập nhật dữ liệu theo ownership đã quy định.
- HRM phát `EmployeeTerminated` để IAM thu hồi quyền và ERP cập nhật trạng thái nhân sự.
- ERP phát `InvoicePosted` để Data Warehouse nhận dữ liệu phân tích.

Event mô tả một sự kiện đã xảy ra, không nên dùng như một lệnh mơ hồ. Ví dụ `OrderApproved` khác `ApproveOrder`; một cái là fact, một cái là command.

### 7.2. Ưu điểm

- Producer không cần gọi từng consumer.
- Consumer xử lý theo năng lực riêng và có thể mở rộng độc lập.
- Nhiều hệ thống có thể đăng ký cùng một event.
- Có thể lưu và replay thông điệp nếu nền tảng hỗ trợ.
- Giảm coupling thời gian so với gọi đồng bộ trực tiếp.

### 7.3. Rủi ro và kiểm soát

- Event có thể được giao nhiều lần; consumer phải idempotent.
- Event có thể đến sai thứ tự; cần sequence/version hoặc partition key.
- Consumer có thể chậm và tạo backlog.
- Schema event thay đổi có thể ảnh hưởng nhiều consumer.
- Producer phát event trước khi transaction nghiệp vụ commit có thể tạo thông báo sai.

Các kiểm soát thường cần:
- Event ID duy nhất.
- Aggregate/business key.
- Event type và schema version.
- Occurred-at và published-at.
- Aggregate version/sequence nếu cần thứ tự.
- Correlation ID/causation ID.
- Outbox hoặc cơ chế publish nhất quán với transaction.
- Consumer inbox/deduplication.
- Retry, dead-letter queue và replay governance.
- Theo dõi consumer lag và event age.

### 7.4. Không phát tán mọi thay đổi database thành event nghiệp vụ

Event nên phản ánh ý nghĩa nghiệp vụ đã được xác nhận, chẳng hạn “PO đã được phê duyệt” thay vì “cột status đổi từ 2 sang 4”. Nếu phát event trực tiếp từ thay đổi bảng nội bộ, consumer bị phụ thuộc vào schema database và khó hiểu được ý nghĩa. Chỉ dùng CDC hoặc kỹ thuật tương tự khi có mục tiêu, contract và governance phù hợp; không nhầm mọi row change với domain event.

## 8. Khi nào chọn batch?

Batch phù hợp khi dữ liệu có thể được xử lý theo tập hợp, không yêu cầu phản hồi cho từng thao tác và có cửa sổ thời gian rõ.

### 8.1. Trường hợp sử dụng

- Nạp bảng giá hoặc danh mục theo lịch.
- Đồng bộ số dư ngân hàng cuối ngày.
- Gửi giao dịch kế toán tổng hợp tới Data Warehouse.
- Nạp kết quả chấm công/lương theo kỳ.
- Đồng bộ lịch sử giao dịch hoặc dữ liệu phân tích khối lượng lớn.
- Chạy đối soát giữa ERP, WMS và ngân hàng.

### 8.2. Ưu điểm

- Hiệu quả với khối lượng lớn và xử lý theo tập.
- Dễ lập control total theo batch.
- Có thể lên lịch ngoài giờ cao điểm.
- Dễ đóng gói dữ liệu, lưu kết quả và đối chiếu.
- Có thể giới hạn tác động lên hệ thống giao dịch.

### 8.3. Hạn chế và kiểm soát

- Dữ liệu không mới cho tới lần chạy tiếp theo.
- Batch trễ có thể làm người dùng dùng số liệu cũ.
- Một lỗi trong batch có thể ảnh hưởng nhiều bản ghi.
- Chạy lại không an toàn có thể tạo duplicate.
- Cửa sổ batch có thể xung đột với close, backup hoặc hoạt động vận hành.

Mỗi batch nên có run ID, source snapshot, thời gian bắt đầu/kết thúc, record count, accepted/rejected count, tổng giá trị, checksum nếu phù hợp, checkpoint và báo cáo lỗi. Cần hỗ trợ retry theo record hoặc partition, không nhất thiết chạy lại toàn bộ nếu chỉ một phần bị lỗi.

### 8.4. Full load, delta và incremental

- **Full load:** gửi toàn bộ tập dữ liệu trong phạm vi; dùng cho khởi tạo hoặc khi cần tái đồng bộ.
- **Delta load:** gửi những thay đổi kể từ watermark/mốc trước.
- **Incremental by event/time:** lấy phần mới theo event ID, timestamp hoặc change sequence.

Phải xác định watermark, cách xử lý bản ghi cập nhật/xóa, sự kiện đến trễ và vùng thời gian. Timestamp có thể trùng hoặc lệch; dùng timestamp đơn lẻ làm khóa delta có thể bỏ sót bản ghi. Cần sequence, overlap window hoặc cơ chế kiểm tra lại theo chính sách.

## 9. Khi nào chọn file exchange?

File exchange phù hợp khi đối tác hoặc hệ thống nguồn/đích vận hành theo giao thức tệp, cần trao đổi gói dữ liệu lớn, hoặc cần một hiện vật có thể lưu và đối chiếu.

### 9.1. Trường hợp sử dụng

- Trao đổi EDI đơn hàng, ASN hoặc hóa đơn với nhà cung cấp/khách hàng.
- Nhận sao kê ngân hàng và trả lệnh thanh toán theo định dạng ngân hàng.
- Nhận bảng giá hoặc danh mục từ đối tác.
- Chuyển file dữ liệu theo lịch cho hệ thống BI.
- Tích hợp với hệ thống legacy không có API ổn định.

### 9.2. Thành phần hợp đồng tệp

Một đặc tả file exchange cần quy định:

- Định dạng và schema: CSV, XML, JSON, EDI hoặc định dạng khác.
- Encoding, delimiter, quote, decimal separator và date format.
- Naming convention, thư mục inbound/outbound/archive/error.
- Manifest/control file, record count, total amount và checksum.
- Sequence/batch ID và quy tắc phát hiện file trùng.
- PGP/encryption hoặc cơ chế bảo vệ phù hợp.
- Kênh truyền và authentication.
- Quy tắc ACK/NACK, trạng thái xử lý và thời hạn phản hồi.
- Quy trình lưu trữ, xóa và phục hồi tệp.
- Versioning và backward compatibility.

### 9.3. Tránh xử lý file chưa hoàn tất

Nếu consumer đọc tệp trong lúc producer đang ghi, có thể nhận file thiếu dòng. Một cách thường dùng là producer ghi vào tên tạm, hoàn tất rồi đổi tên/đưa vào thư mục ready; hoặc gửi manifest/marker khi file hoàn tất. Consumer chỉ xử lý file có trạng thái ready và checksum hợp lệ.

Không chỉ dựa vào việc “file đã xuất hiện trong thư mục”. Cần có cơ chế xác nhận file hoàn tất, chống đọc hai lần và lưu trạng thái đã xử lý.

### 9.4. ACK/NACK và file lỗi

- ACK nhận tệp: xác nhận đã nhận đủ và checksum hợp lệ.
- ACK xử lý: xác nhận dữ liệu đã qua validation và xử lý.
- NACK: báo tệp hoặc record bị từ chối kèm mã lỗi.
- Partial success: xác định record nào thành công, record nào bị lỗi; không để trạng thái toàn file mơ hồ.

Nếu một tệp có 10.000 dòng và 10 dòng lỗi, phải xác định 9.990 dòng thành công có được commit hay không, và cách chạy lại 10 dòng lỗi mà không tạo duplicate. Đây là quyết định nghiệp vụ/kỹ thuật phải nằm trong contract.

## 10. Ma trận quyết định theo yêu cầu

Có thể dùng ma trận sau để chọn kiểu tích hợp sơ bộ:

| Yêu cầu chính | API | Event | Batch | File |
| --- | --- | --- | --- | --- |
| Cần xác nhận ngay cho một thao tác | Rất phù hợp | Không phù hợp nếu cần kết quả ngay; có thể dùng async | Thường không phù hợp | Thường không phù hợp |
| Thông báo một thay đổi cho nhiều consumer | Có thể nhưng cần gọi từng consumer | Rất phù hợp | Có thể gom theo lịch | Có thể qua gói tệp |
| Xử lý tập dữ liệu lớn định kỳ | Có thể qua job/pagination | Không phải lựa chọn mặc định cho snapshot lớn | Rất phù hợp | Rất phù hợp |
| Đối tác chỉ hỗ trợ EDI/SFTP | Cần adapter/gateway | Có thể cần middleware chuyển đổi | Có thể điều phối batch | Rất phù hợp |
| Cần truy vấn dữ liệu hiện tại | Rất phù hợp | Không thay thế query | Chỉ có snapshot theo lịch | Chỉ có snapshot theo lần trao đổi |
| Chấp nhận eventual consistency | Có thể dùng async API | Rất phù hợp | Phù hợp nếu độ trễ cho phép | Phù hợp nếu lịch trao đổi cho phép |
| Cần replay theo event | Không phải chức năng mặc định | Phù hợp nếu event store/broker hỗ trợ | Có thể chạy lại batch | Có thể xử lý lại tệp |
| Cần control total theo lô | Có thể nhưng phải tự thiết kế | Có thể tổng hợp | Rất phù hợp | Rất phù hợp |

Ma trận giúp thu hẹp lựa chọn, nhưng không thay thế đánh giá chi tiết về bảo mật, SLA, transaction semantics, năng lực vận hành và khả năng hệ thống đối tác.

### 10.1. Cây quyết định tham chiếu

~~~~mermaid
flowchart TD
    A["Xác định mục tiêu và dữ liệu cần trao đổi"] --> B{"Cần phản hồi nghiệp vụ ngay?"}
    B -->|Có| C{"Có thể xử lý nhanh qua dịch vụ?"}
    C -->|Có| D["API đồng bộ"]
    C -->|Không| E["API bất đồng bộ / job"]
    B -->|Không| F{"Là thay đổi nghiệp vụ cần báo cho consumer?"}
    F -->|Có| G["Event-driven"]
    F -->|Không| H{"Dữ liệu được xử lý theo tập hoặc lịch?"}
    H -->|Có| I{"Đối tác yêu cầu/ưu tiên tệp?"}
    I -->|Có| J["File exchange theo batch"]
    I -->|Không| K["Batch qua job/API/staging"]
    H -->|Không| L["Đánh giá lại trigger, SLA và kiểu tích hợp"]
~~~~

Nếu một luồng có nhiều nhu cầu, hãy tách thành các luồng nhỏ theo mục đích. Ví dụ, đồng bộ customer master có thể dùng event cho thay đổi, API để tra cứu chi tiết và batch đối soát toàn bộ hàng đêm.

## 11. Kiến trúc kết hợp và hybrid integration

Không cần ép một hệ thống chỉ dùng một kiểu. Một kiến trúc tích hợp ERP có thể gồm:

- API gateway hoặc integration layer cho request/response.
- Event broker cho domain event.
- Scheduler/orchestrator cho batch.
- Managed file transfer hoặc secure storage cho file exchange.
- Transformation/validation layer để mapping schema.
- Monitoring, logging, audit và reconciliation chung.

### 11.1. Ví dụ kết hợp cho đơn hàng bán

1. Cổng thương mại điện tử gọi API ERP để tạo đơn hàng và nhận order ID.
2. ERP xác thực dữ liệu, ghi đơn và phát event `SalesOrderCreated`.
3. WMS nhận event để lập kế hoạch xử lý đơn.
4. WMS phát event `GoodsDispatched` khi giao hàng được xác nhận.
5. ERP nhận event và cập nhật delivery status theo hợp đồng.
6. Cuối ngày, batch đối soát đơn, giao hàng và hóa đơn giữa ERP/WMS.
7. Báo cáo tổng hợp được gửi sang BI bằng batch hoặc file.

API đáp ứng thao tác tạo đơn; event truyền thay đổi tới hệ thống liên quan; batch kiểm tra tính đầy đủ cuối ngày. Mỗi bước cần owner, ID liên kết và quy tắc lỗi.

### 11.2. Tránh tạo hai nguồn sự thật

Nếu CRM và ERP đều có thể cập nhật địa chỉ khách hàng mà không có quy tắc ownership, hai hệ thống có thể ghi đè lẫn nhau. Cần chỉ định source of truth theo từng thuộc tính hoặc miền dữ liệu, ví dụ CRM quản lý thông tin cơ hội và quan hệ bán hàng, ERP quản lý điều khoản thanh toán và trạng thái công nợ. Khi cần chia sẻ, xác định hệ thống nào phát thay đổi, hệ thống nào chỉ nhận, và xử lý xung đột ra sao.

## 12. Data contract và quản lý schema

Dù dùng API, event, batch hay file, hai bên vẫn cần hợp đồng dữ liệu.

### 12.1. Nội dung data contract

- Business meaning của từng đối tượng và trường.
- Tên trường, kiểu dữ liệu, độ dài, precision và timezone.
- Required/optional, nullability và default.
- Mã định danh, khóa nghiệp vụ và external reference.
- Code list/enum và quy tắc mapping.
- Đơn vị đo, tiền tệ, tỷ giá và rounding.
- Ngày hiệu lực và thứ tự sự kiện.
- Version, backward compatibility và deprecation.
- Error code, retryability và partial success.
- Quyền truy cập, mục đích sử dụng và phân loại dữ liệu.
- SLA, owner và kênh hỗ trợ.

### 12.2. Không dùng schema làm ngôn ngữ nghiệp vụ duy nhất

Một trường `status = 4` không đủ ý nghĩa nếu không có code list và định nghĩa. Một trường `amount` không đủ nếu thiếu currency và value basis. Một timestamp không đủ nếu không rõ timezone và nó biểu diễn thời điểm xảy ra hay thời điểm ghi nhận.

Contract cần mô tả cả ý nghĩa nghiệp vụ và cấu trúc kỹ thuật.

### 12.3. Versioning

- Thay đổi bổ sung tương thích có thể dùng backward-compatible schema evolution nếu consumer cũ bỏ qua trường mới.
- Thay đổi breaking như đổi ý nghĩa trường, xóa trường bắt buộc hoặc đổi enum cần version mới/adapter.
- Consumer cần kiểm tra schema version và xử lý giá trị chưa biết an toàn.
- Có lịch deprecation và thời gian chuyển đổi được thông báo.
- Test contract phải chạy trước khi release hai đầu.

## 13. Độ tin cậy: retry, idempotency, ordering và replay

### 13.1. Retry có điều kiện

Không retry tất cả lỗi giống nhau.

| Nhóm lỗi | Ví dụ | Hành động |
| --- | --- | --- |
| Tạm thời | Timeout, HTTP 503, broker unavailable | Retry có backoff và giới hạn |
| Dữ liệu | Thiếu customer ID, sai currency | Không retry vô hạn; đưa exception |
| Quyền | Token hết hạn, forbidden | Làm mới quyền theo policy hoặc cảnh báo Security |
| Xung đột nghiệp vụ | Đơn đã đóng, version không hợp lệ | Cần xử lý nghiệp vụ hoặc re-read |
| Không rõ kết quả | Timeout sau khi lệnh có thể đã được xử lý | Tra cứu theo idempotency/business key trước khi gửi lại |

### 13.2. Idempotency

Một request/event/file record có thể được gửi lại do retry. Hệ thống đích phải nhận biết cùng một thao tác logic để không tạo giao dịch trùng.

Khóa idempotency có thể kết hợp:
- Source system.
- Business transaction ID.
- Event ID hoặc request ID.
- Document version.
- Operation type.

Không dùng timestamp đơn lẻ làm khóa. Cùng một PO có thể có nhiều lần cập nhật hợp lệ; cần phân biệt lần gửi lại của cùng version với thay đổi mới.

### 13.3. Thứ tự và dữ liệu đến trễ

Nếu hai event của cùng PO đến sai thứ tự, consumer có thể áp dụng trạng thái cũ sau trạng thái mới. Dùng aggregate version/sequence hoặc kiểm tra version hiện tại trước khi cập nhật.

Với batch/file, cần sequence number, watermark và quy tắc xử lý tệp đến trễ. Không giả định thời gian file đến là thời gian nghiệp vụ xảy ra.

### 13.4. Replay và bù trừ

Replay hữu ích khi consumer được khôi phục hoặc logic xử lý được sửa. Nhưng replay phải có:
- Phạm vi event/batch/file được replay.
- Version consumer/transform được dùng.
- Quy tắc idempotency.
- Người phê duyệt và thời điểm.
- Báo cáo trước/sau.
- Kiểm soát tác động phụ như gửi email, tạo thanh toán hoặc phát hành PO.

Một số hành động không thể lặp lại an toàn; khi đó cần command bù trừ hoặc quy trình xử lý thủ công có kiểm soát.

## 14. Bảo mật và kiểm soát truy cập

Tích hợp mở rộng bề mặt truy cập giữa các hệ thống. Cần thiết kế bảo mật theo từng luồng.

### 14.1. Các kiểm soát

- Authentication giữa hệ thống, dùng cơ chế được tổ chức phê duyệt.
- Authorization theo service identity, scope và thao tác.
- Least privilege: chỉ cấp quyền đọc/ghi cần thiết.
- Mã hóa dữ liệu khi truyền và lưu trữ nếu phù hợp.
- Quản lý secret/token, luân chuyển và thu hồi.
- Network segmentation, allowlist hoặc private connectivity theo kiến trúc.
- Kiểm tra chữ ký/checksum cho tệp hoặc thông điệp khi cần.
- Chống replay và giả mạo webhook/event.
- Data minimization: chỉ gửi trường cần thiết.
- Audit log có phân quyền và thời hạn lưu.

### 14.2. Không dùng tài khoản cá nhân cho tích hợp dài hạn

Service account nên có owner, mục đích, phạm vi, ngày rà soát và quy trình thu hồi. Nếu dùng tài khoản cá nhân của nhân viên, khi người đó nghỉ việc hoặc đổi quyền, tích hợp có thể ngừng hoạt động hoặc để lại quyền không kiểm soát.

### 14.3. Bảo vệ dữ liệu nhạy cảm

Dữ liệu nhân sự, lương, ngân hàng, thông tin khách hàng và nhà cung cấp cần phân loại. Không đưa dữ liệu nhạy cảm vào log hoặc payload nếu không cần. Môi trường DEV/TEST nên dùng dữ liệu giả lập hoặc đã được xử lý theo chính sách; không sao chép dữ liệu production một cách tùy tiện.

## 15. Quan sát, đối soát và vận hành tích hợp

Một tích hợp được coi là vận hành được khi đội hỗ trợ biết nó đang chạy, đang chậm hay đang lỗi và biết phải xử lý thế nào.

### 15.1. Metrics theo kiểu tích hợp

| Kiểu | Metrics nên theo dõi |
| --- | --- |
| API | Request rate, latency p95/p99, timeout, error rate, 4xx/5xx, rate limit |
| Event | Publish success, consumer lag, oldest event age, retry, dead-letter count |
| Batch | Run status, start/end, duration, input/output count, rejected count, watermark |
| File | Arrival time, file count, checksum, record count, ACK/NACK, duplicate/late file |

### 15.2. Correlation và traceability

Mỗi luồng cần ID để nối các bước giữa hệ thống:
- Correlation ID xuyên suốt.
- Business/document ID.
- Source event/request/batch/file ID.
- Target reference.
- Timestamp và timezone.
- Processing status và reason code.

Không dùng một mã correlation chung cho nhiều giao dịch không liên quan. Khi một PO được tạo từ portal, qua ERP, sang WMS rồi quay về delivery status, có thể truy vết toàn chuỗi bằng các ID liên kết.

### 15.3. Reconciliation là kiểm soát bắt buộc

Ngay cả event/API thời gian thực vẫn cần đối soát. Có thể mất event, consumer bị lỗi, dữ liệu bị sửa trực tiếp hoặc hai hệ thống có trạng thái không khớp. Batch đối soát định kỳ giúp phát hiện các trường hợp đó.

Đối soát cần so:
- Số lượng giao dịch theo khoảng thời gian.
- Tổng giá trị và tiền tệ.
- Trạng thái và số còn lại.
- Khóa nguồn/đích.
- Record thiếu, trùng và đến trễ.
- Thời gian xử lý và backlog.

### 15.4. Runbook

Mỗi interface cần có:
- Business owner và technical owner.
- SLA, giờ hỗ trợ và mức độ ưu tiên.
- Cách xem trạng thái và log.
- Quy tắc retry/replay.
- Cách xử lý dead-letter/reject.
- Cách đối soát và xác nhận phục hồi.
- Quy trình thay đổi contract.
- Escalation và liên hệ nhà cung cấp.

## 16. Chọn kiểu tích hợp theo ví dụ ERP

| Luồng | Nhu cầu | Kiểu phù hợp để đánh giá | Lý do và lưu ý |
| --- | --- | --- | --- |
| Portal tạo PO trong ERP | Cần nhận PO ID/trạng thái nhanh | API | Request/response; cần idempotency khi timeout |
| ERP báo PO đã duyệt cho WMS | Báo thay đổi tới consumer mà không chờ WMS | Event | Consumer xử lý bất đồng bộ; cần event ID/version |
| WMS gửi movement khối lượng lớn cuối ca | Tập hợp nhiều giao dịch, đối soát theo lô | Batch hoặc file | Control total và reject report; cân nhắc độ trễ |
| Ngân hàng gửi sao kê ngày | Đối tác cung cấp file theo lịch | File exchange + batch | Schema, checksum, duplicate detection và ACK |
| HRM thay đổi trạng thái nhân viên | IAM cần phản ứng khi có thay đổi | Event | Thu hồi/cập nhật quyền kịp thời; cần retry và audit |
| ERP gửi dữ liệu doanh thu cho BI | Phân tích theo ngày | Batch hoặc event tùy độ trễ | Batch đơn giản nếu không cần real-time |
| ERP kiểm tra tỷ giá khi lập chứng từ | Cần kết quả cho thao tác hiện tại | API | Xác định nguồn, ngày tỷ giá và fallback |
| Nhà cung cấp gửi ASN EDI | Đối tác dùng chuẩn trao đổi tệp | File exchange | Cần mapping EDI và quản lý ACK/NACK |
| Đồng bộ customer master ban đầu | Nạp toàn bộ dữ liệu nền | Batch/file | Có mapping, dedup và reconciliation |
| Thay đổi địa chỉ khách hàng sau đó | Thông báo cập nhật mới | Event hoặc API | Chốt source of truth và conflict rule |

Các gợi ý là điểm khởi đầu. Quyết định cuối cùng phải dựa trên khả năng thực tế của ERP, hệ thống đối tác, hợp đồng, năng lực middleware và yêu cầu bảo mật.

## 17. Quy trình lựa chọn và phê duyệt interface

### 17.1. Các bước

1. **Thu thập use case:** xác định quy trình, actor, dữ liệu và kết quả.
2. **Định nghĩa NFR:** latency, throughput, availability, security, recovery và retention.
3. **Xác định ownership:** source of truth, data owner, consumer và người phê duyệt.
4. **Đánh giá khả năng hệ thống:** API/event/batch/file có được hỗ trợ không; giới hạn và chi phí.
5. **So sánh phương án:** đánh giá theo ma trận tiêu chí và rủi ro.
6. **Thiết kế contract:** schema, trigger, identity, error, retry, idempotency và versioning.
7. **Thiết kế vận hành:** monitoring, reconciliation, runbook, SLA và support.
8. **Prototype/PoC:** kiểm chứng giới hạn kỹ thuật và luồng lỗi có rủi ro cao.
9. **SIT/UAT:** kiểm thử end-to-end và xác nhận nghiệp vụ.
10. **Phê duyệt kiến trúc và release:** lưu ADR/interface specification và đưa vào kế hoạch triển khai.

### 17.2. Sơ đồ quy trình

~~~~mermaid
flowchart TD
    A["Use case và data owner"] --> B["Định nghĩa latency, volume, SLA, security"]
    B --> C["Đánh giá API / event / batch / file"]
    C --> D["So sánh trade-off và phương án hybrid"]
    D --> E["Thiết kế contract, retry, idempotency, reconciliation"]
    E --> F["PoC và kiểm thử lỗi"]
    F --> G{"Đạt tiêu chí?"}
    G -->|Không| C
    G -->|Có| H["SIT/UAT và phê duyệt owner"]
    H --> I["Release, monitoring và runbook"]
~~~~

### 17.3. Hồ sơ thiết kế interface

Một hồ sơ tối thiểu cần:
- Interface ID/name và mục tiêu nghiệp vụ.
- Source, target, owner và data classification.
- Kiểu tích hợp được chọn và phương án đã loại.
- Trigger, frequency, latency và volume.
- Data contract/schema và mapping.
- Security/authentication/authorization.
- Retry, idempotency, ordering, replay và exception.
- SLA, monitoring, reconciliation và runbook.
- Test cases, acceptance criteria và sign-off.
- Version/deprecation và change management.

## 18. Kiểm thử SIT/UAT và tiêu chí nghiệm thu

### 18.1. Các nhóm kiểm thử

- **Functional:** dữ liệu và kết quả nghiệp vụ đúng.
- **Contract/schema:** producer và consumer hiểu cùng một schema/version.
- **Negative/error:** dữ liệu sai, thiếu trường, không có quyền, endpoint/broker/file server không sẵn sàng.
- **Reliability:** retry, duplicate, replay, out-of-order, partial success.
- **Performance:** peak throughput, payload lớn, backlog và thời gian batch.
- **Security:** authentication, authorization, secret handling và dữ liệu nhạy cảm.
- **Reconciliation:** source/target count, amount, quantity, status và khóa.
- **Recovery:** khôi phục consumer, batch, file hoặc endpoint sau sự cố.

### 18.2. Test case tham chiếu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| INT-01 | API tạo PO thành công | Trả order ID, lưu correlation ID và chỉ tạo một PO |
| INT-02 | API timeout sau khi request có thể đã được xử lý | Tra cứu idempotency/business key trước retry; không tạo PO trùng |
| INT-03 | Event POApproved được phát và consumer nhận | Consumer xử lý đúng một tác động nghiệp vụ dù message có thể được giao lại |
| INT-04 | Hai event của cùng PO đến sai thứ tự | Consumer kiểm tra version/sequence và không ghi đè trạng thái mới bằng trạng thái cũ |
| INT-05 | Consumer ngừng hoạt động rồi phục hồi | Event backlog được xử lý; lag giảm; không mất/nhân đôi tác động |
| INT-06 | Batch có một phần record lỗi | Thành công/lỗi được phân định; có thể chạy lại phần lỗi an toàn |
| INT-07 | File thiếu manifest hoặc checksum không khớp | Không xử lý như file hoàn chỉnh; tạo reject/alert |
| INT-08 | File được gửi lại cùng batch ID | Phát hiện duplicate và không nạp trùng |
| INT-09 | Schema version mới có trường bắt buộc mới | Consumer không tương thích bị chặn/được nâng cấp theo kế hoạch |
| INT-10 | Service account không có scope ghi PO | Từ chối truy cập và ghi audit |
| INT-11 | API rate limit hoặc dịch vụ đích unavailable | Backoff/circuit breaker theo policy; không retry vô hạn |
| INT-12 | Đối soát cuối ngày giữa ERP và WMS | Chênh lệch record/quantity/value được liệt kê theo khóa và owner |

### 18.3. Tiêu chí nghiệm thu

- Đúng mục tiêu nghiệp vụ và đúng kiểu trao đổi đã được phê duyệt.
- Contract/schema được version và hai đầu xác nhận.
- Dữ liệu đúng, đầy đủ, không trùng và có source/target reference.
- Retry, idempotency, ordering và replay được kiểm thử theo mức cần thiết.
- Lỗi dữ liệu và lỗi kỹ thuật có cách xử lý khác nhau.
- Bảo mật và quyền truy cập đạt yêu cầu.
- SLA, monitoring, reconciliation và runbook sẵn sàng.
- Có owner, support path và cơ chế thay đổi interface.
- Không còn lỗi Critical chưa xử lý hoặc ngoại lệ chưa được phê duyệt.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chọn API cho mọi luồng | Coupling và tải request không cần thiết | Chọn theo latency/volume/consistency |
| Dùng batch cho dữ liệu cần phản hồi tức thời | Người dùng thao tác trên dữ liệu cũ | Xác định SLA theo nghiệp vụ |
| Phát event trước khi transaction commit | Consumer nhận sự kiện cho giao dịch chưa thành công | Outbox hoặc cơ chế publish nhất quán |
| Không có idempotency | Retry tạo PO/payment/record trùng | Stable business key/request/event ID |
| Giả định event chỉ đến một lần | Consumer áp dụng tác động lặp | Deduplication và idempotent handler |
| Không kiểm soát thứ tự | Trạng thái cũ ghi đè trạng thái mới | Version/sequence và validation |
| File không có manifest/checksum | Xử lý file thiếu hoặc sai | Ready marker, manifest, checksum và ACK |
| Chỉ theo dõi HTTP 200 | Không biết nghiệp vụ đã hoàn tất hay chưa | Theo dõi business status và reconciliation |
| Hai hệ thống cùng sửa một thuộc tính | Ghi đè dữ liệu lẫn nhau | Source of truth và conflict policy |
| Không có runbook | Lỗi kéo dài, không rõ owner | SLA, owner, retry/replay và escalation |
| Thay schema không báo consumer | Interface hỏng sau release | Contract versioning và compatibility test |
| Không đối soát vì đã có event/API | Mất event hoặc lỗi consumer không được phát hiện | Reconciliation định kỳ |

## 20. Bài tập thực hành

### Đề bài

Một doanh nghiệp triển khai ERP và cần thiết kế các luồng tích hợp sau:

1. Cổng bán hàng tạo đơn trong ERP và cần nhận mã đơn ngay.
2. Khi PO được phê duyệt, WMS cần nhận thông tin để chuẩn bị nhận/xuất hàng; WMS không cần phản hồi ngay trong thao tác phê duyệt.
3. WMS có 50.000 movement mỗi ngày; Finance cần đối chiếu tổng số lượng và giá trị theo ca.
4. Ngân hàng chỉ cung cấp sao kê theo tệp mỗi ngày và yêu cầu nhận lệnh thanh toán theo định dạng riêng.
5. HRM thay đổi trạng thái nhân viên; IAM cần cập nhật quyền trong thời gian ngắn.
6. BI cần dữ liệu doanh thu tổng hợp theo ngày, không yêu cầu real-time.
7. Dịch vụ tỷ giá cần trả giá trị theo ngày áp dụng khi người dùng lập chứng từ.
8. Một đối tác nhà cung cấp chỉ hỗ trợ EDI qua kênh trao đổi tệp.

**Yêu cầu:**

1. Chọn API, event, batch hoặc file exchange cho từng luồng; giải thích vì sao.
2. Xác định luồng nào cần synchronous response, luồng nào chấp nhận eventual consistency.
3. Chỉ rõ source of truth và owner cho các dữ liệu chính.
4. Thiết kế ít nhất ba kiểm soát lỗi: timeout/retry, duplicate và dữ liệu đến sai thứ tự.
5. Đề xuất contract/metadata tối thiểu cho event, batch và file.
6. Nêu cách đối soát WMS với ERP và ngân hàng với AP/payment.
7. Viết ít nhất sáu test case SIT/UAT và tiêu chí go-live.
8. Xác định ai chịu trách nhiệm khi interface lỗi sau go-live và nội dung runbook cần có.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Luồng 1: API đồng bộ để nhận order ID; dùng idempotency key để tránh tạo đơn trùng khi timeout.
- Luồng 2: event `PurchaseOrderApproved`; consumer WMS xử lý bất đồng bộ, có event ID, version và retry.
- Luồng 3: batch hoặc file theo ca; có run ID, watermark, record count, tổng số lượng/giá trị và reject report.
- Luồng 4: file exchange + batch; có schema ngân hàng, checksum, ACK/NACK, duplicate detection và đối soát trạng thái thanh toán.
- Luồng 5: event-driven để IAM nhận thay đổi nhân viên; cần retry, dead-letter, SLA và audit thu hồi quyền.
- Luồng 6: batch hằng ngày sang BI; chốt thời điểm snapshot và delta.
- Luồng 7: API query theo ngày tỷ giá; lưu rate type/source/date và kết quả dùng trên chứng từ.
- Luồng 8: file exchange theo EDI; mapping version, sequence, ACK/NACK và quy tắc partial success.
- Source of truth phải xác định theo miền/thuộc tính, ví dụ HRM sở hữu trạng thái nhân viên; IAM sở hữu credential/access decision; ERP sở hữu chứng từ mua/bán và sổ kế toán.
- Timeout API: kiểm tra request ID trước retry; event: consumer dedup; batch/file: batch ID + record key.
- Event sai thứ tự: kiểm tra aggregate version/sequence.
- WMS reconciliation: so movement count, item, kho, quantity, UoM, thời điểm và trạng thái; không chỉ so tổng.
- Bank reconciliation: so file ID, statement line, payment reference, amount, currency và status; không tạo lại lệnh khi chưa xác minh trạng thái ngân hàng.
- Go-live: contract đạt, security đạt, retry/idempotency đạt, đối soát và runbook sẵn sàng, owner trực đã xác nhận.

</details>

## 21. Checklist phê duyệt thiết kế tích hợp

- [ ] Mục tiêu nghiệp vụ và data owner của luồng đã rõ.
- [ ] Source of truth và quyền cập nhật theo từng đối tượng/thuộc tính đã xác định.
- [ ] Trigger, latency, volume, peak load và SLA được định nghĩa.
- [ ] API/event/batch/file được chọn dựa trên yêu cầu và giới hạn hai đầu.
- [ ] Synchronous/asynchronous và eventual consistency được mô tả rõ.
- [ ] Data contract có schema, business meaning, key, version và effective time.
- [ ] Retry, timeout, idempotency, ordering, replay và partial success được đặc tả.
- [ ] Có kiểm soát duplicate, late arrival, missing record và dependency.
- [ ] Authentication, authorization, least privilege và bảo vệ dữ liệu đạt yêu cầu.
- [ ] Có correlation ID, monitoring, alert và reconciliation.
- [ ] Có runbook, owner, SLA hỗ trợ và escalation.
- [ ] SIT/UAT bao phủ luồng thành công, lỗi, tải, bảo mật và phục hồi.
- [ ] Thay đổi contract có deprecation window và regression test.
- [ ] Ngoại lệ và rủi ro còn lại được owner phê duyệt.
- [ ] Process Owner, Data Owner, Architect, Security, QA và Operations ký theo thẩm quyền.

**Điểm cần ghi nhớ:** lựa chọn API, event, batch hay file exchange phải xuất phát từ **thời điểm nghiệp vụ cần dữ liệu, khối lượng, mức độ phụ thuộc, tính nhất quán và cách phục hồi khi lỗi**. API phù hợp với yêu cầu/truy vấn có hợp đồng; event thông báo thay đổi cho consumer; batch xử lý tập dữ liệu theo lịch; file exchange đáp ứng hợp đồng trao đổi tệp với đối tác. Khi data contract, source of truth, idempotency, bảo mật, đối soát và runbook được thiết kế cùng nhau, tích hợp ERP mới có thể vận hành ổn định qua kiểm thử, cutover và các lần nâng cấp.

