# Giám sát tính đầy đủ của dữ liệu ngoài trạng thái kết nối

## 1. Vì sao kết nối thành công chưa chứng minh dữ liệu đã đến đầy đủ?

Trong tích hợp ERP, một dashboard có thể hiển thị API đang hoạt động, máy chủ đích phản hồi HTTP 200 và hàng đợi không có lỗi, nhưng dữ liệu nghiệp vụ vẫn thiếu. Một lô 10.000 dòng có thể chỉ nạp được 9.850 dòng; một sự kiện giao hàng có thể bị gửi hai lần; một hóa đơn có thể đến ERP nhưng thiếu dòng thuế; một thông điệp có thể nằm trong dead-letter queue; hoặc dữ liệu đến sau thời điểm báo cáo đã chốt.

Trạng thái kết nối chỉ cho biết hai thành phần có thể trao đổi ở một thời điểm. Nó không chứng minh rằng:

- Tất cả bản ghi thuộc phạm vi đã được trích xuất.
- Mọi thông điệp đã được gửi, nhận và xử lý.
- Không có bản ghi bị bỏ sót, lặp hoặc đến sai thứ tự.
- Các trường bắt buộc, quan hệ và giá trị nghiệp vụ được bảo toàn.
- Dữ liệu đã được ghi nhận vào đúng đối tượng ERP, không chỉ được nhận ở middleware.
- Dữ liệu hoàn tất trong SLA và trước cut-off nghiệp vụ.

Ví dụ, hệ thống WMS gửi xác nhận nhận hàng sang ERP. API trả thành công khi middleware nhận thông điệp, nhưng ERP chưa tạo phiếu nhận do lỗi validation. Nếu dashboard chỉ đo tỷ lệ API thành công, nhóm vận hành có thể kết luận tích hợp bình thường trong khi tồn kho và đối chiếu hóa đơn vẫn thiếu.

Trong dịch vụ **ERP_IMPLEMENTATION**, giám sát tính đầy đủ dữ liệu là một phần của thiết kế tích hợp, đối soát, kiểm thử liên phòng ban, cutover và hỗ trợ vận hành. Mục tiêu là theo dõi dữ liệu xuyên suốt từ nguồn đến đích, xác định chính xác dữ liệu nào đang thiếu hoặc sai, ai chịu trách nhiệm và cách khôi phục mà không tạo giao dịch trùng.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt trạng thái kết nối, trạng thái truyền tải, trạng thái xử lý và trạng thái nghiệp vụ.
2. Thiết kế kiểm soát completeness theo batch, event, API, file và CDC.
3. Dùng control total, sequence, watermark, manifest và đối soát chi tiết.
4. Phát hiện thiếu, trùng, đến muộn, sai thứ tự, xử lý một phần và lỗi quan hệ.
5. Theo dõi dữ liệu đến khi được ghi nhận vào đối tượng ERP đích.
6. Thiết kế metric, log, trace, dashboard, cảnh báo và runbook.
7. Kiểm thử tích hợp với lỗi một phần, retry, replay và gián đoạn có kiểm soát.

## 2. Các lớp trạng thái phải giám sát

Không nên dùng một nhãn chung như “Integration Success” cho toàn bộ luồng. Mỗi tầng có một ý nghĩa và bằng chứng riêng.

| Lớp | Câu hỏi | Bằng chứng ví dụ |
| --- | --- | --- |
| **Connectivity** | Hai hệ thống có thể kết nối không? | Health check, TLS handshake, API response |
| **Delivery** | Dữ liệu đã được gửi và nhận chưa? | Message ID, delivery receipt, file manifest |
| **Transport durability** | Thông điệp đã được lưu bền vững chưa? | Queue offset, broker acknowledgement, outbox record |
| **Processing** | Consumer đã xử lý xong chưa? | Processing status, retry count, error code |
| **Persistence** | Dữ liệu đã được ghi vào ERP đích chưa? | Target document ID, commit status |
| **Business validation** | Dữ liệu có hợp lệ theo quy tắc nghiệp vụ không? | Validation result, posting status, business state |
| **Reconciliation** | Nguồn và đích có khớp về phạm vi, số lượng và giá trị không? | Control totals, record-level reconciliation |
| **Timeliness** | Dữ liệu đến đúng SLA/cut-off không? | Event time, received time, processed time |

Một thông điệp được broker xác nhận đã nhận chỉ chứng minh thông điệp đã tới broker. Một consumer ghi nhận đã xử lý cũng chưa chắc ERP đã commit chứng từ. Cần xác định rõ điểm cuối của từng chỉ số và không cộng gộp các trạng thái khác ý nghĩa.

### 2.1. Vòng đời dữ liệu tích hợp

Một giao dịch có thể đi qua các trạng thái:

1. Created at source.
2. Selected/extracted.
3. Published/sent.
4. Received by gateway or broker.
5. Consumed by integration service.
6. Validated and transformed.
7. Submitted to ERP.
8. Committed/persisted in ERP.
9. Reconciled with source.
10. Closed or acknowledged to source.

Tùy kiến trúc, một số bước có thể gộp hoặc chạy bất đồng bộ. Thiết kế giám sát phải nêu rõ state transition, owner và bằng chứng tương ứng.

### 2.2. Trạng thái cuối phải gắn với mục tiêu nghiệp vụ

Ví dụ với sự kiện nhận hàng:

- Delivered: thông điệp đã đến middleware.
- Accepted: ERP đã nhận request.
- Posted: ERP đã tạo và commit phiếu nhận.
- Reconciled: số lượng, kho, lô và trạng thái nhận khớp WMS.

Nếu quy trình yêu cầu cập nhật tồn kho, chỉ trạng thái Posted/Reconciled mới chứng minh được kết quả cuối. Delivered không được tính là giao dịch hoàn tất.

## 3. Định nghĩa tính đầy đủ của dữ liệu

Completeness là mức độ mà tất cả dữ liệu thuộc phạm vi và điều kiện đã định nghĩa được chuyển đến, xử lý và ghi nhận đúng ở hệ thống đích. Không có một chỉ số duy nhất phù hợp cho mọi loại tích hợp.

### 3.1. Các chiều chất lượng cần giám sát

| Chiều | Ý nghĩa | Câu hỏi kiểm tra |
| --- | --- | --- |
| Completeness | Không thiếu bản ghi/trường bắt buộc | Có đủ tất cả đối tượng thuộc phạm vi không? |
| Accuracy | Giá trị đúng so với nguồn và quy tắc | Số tiền, số lượng, mã và ngày có đúng không? |
| Validity | Tuân thủ schema và quy tắc nghiệp vụ | Trường có hợp lệ và quan hệ có tồn tại không? |
| Uniqueness | Không tạo trùng ngoài ý muốn | Một event/document có bị ghi nhận nhiều lần không? |
| Consistency | Các hệ thống và đối tượng liên quan không mâu thuẫn | PO, GR, invoice và inventory có khớp không? |
| Timeliness | Đến và xử lý trong thời gian yêu cầu | Dữ liệu có trễ SLA hoặc qua cut-off không? |
| Referential integrity | Quan hệ tham chiếu hợp lệ | Chứng từ có đúng customer, vendor, item, company không? |
| Ordering | Thứ tự sự kiện được bảo toàn khi nghiệp vụ yêu cầu | Update có đến trước create không? |

### 3.2. Phạm vi phải được định nghĩa

Trước khi đo completeness, phải biết mẫu số là gì:

- Tất cả bản ghi được tạo trong một khoảng thời gian?
- Các bản ghi đã commit ở nguồn?
- Các bản ghi đủ điều kiện chuyển theo filter?
- Tất cả event đã phát hành?
- Các dòng trong file manifest?
- Tất cả chứng từ có trạng thái mở tại snapshot?

Nếu nguồn có 10.000 bản ghi nhưng chỉ 9.000 bản ghi thuộc phạm vi đồng bộ, mẫu số phải là 9.000 theo filter được duyệt. Không được tùy tiện giảm mẫu số sau khi phát hiện 500 bản ghi lỗi.

### 3.3. Phân biệt completeness theo record và field

Một chứng từ có thể tồn tại ở ERP đích nhưng thiếu dòng thuế hoặc thiếu địa chỉ giao hàng. Vì vậy cần đo:

- **Record completeness:** số đối tượng có mặt ở đích.
- **Field completeness:** tỷ lệ trường bắt buộc có giá trị hợp lệ.
- **Relationship completeness:** tỷ lệ quan hệ cần thiết được tạo đúng.
- **Process completeness:** tỷ lệ giao dịch hoàn tất bước nghiệp vụ cuối.

Không coi record tồn tại là bằng chứng mọi trường và quan hệ đã đầy đủ.

## 4. Thiết kế kiểm soát đầu-cuối (End-to-End Control)

Giám sát tốt bắt đầu từ nguồn và kết thúc ở đối tượng nghiệp vụ đích. Mỗi điểm kiểm soát cần có định danh liên kết để truy vết cùng một giao dịch qua nhiều hệ thống.

### 4.1. Điểm đo tại từng tầng

| Điểm | Dữ liệu kiểm soát | Chủ trách nhiệm |
| --- | --- | --- |
| Source | Source key, event/document ID, event time, trạng thái đủ điều kiện | Source application owner |
| Extract/publisher | Số bản ghi chọn, filter, watermark, batch ID | Source/integration team |
| Gateway/broker | Message ID, partition, offset, delivery status | Platform/integration operations |
| Consumer | Received, processed, rejected, retry, error | Integration service owner |
| ERP API/import | Request ID, response, target object ID | ERP integration/functional team |
| ERP persistence | Commit status, document status, target key | ERP application owner |
| Reconciliation | Source-to-target count, amount, quantity, exceptions | Data/process owner |

### 4.2. Định danh tương quan

Một luồng nên mang theo các trường như:

- Correlation ID: định danh xuyên suốt một luồng nghiệp vụ.
- Event ID/message ID: định danh duy nhất của thông điệp.
- Source document ID/key: khóa nghiệp vụ ở nguồn.
- Target document ID/key: khóa nghiệp vụ ở ERP đích.
- Batch ID/run ID: nhận diện một đợt truyền hoặc migration.
- Parent/causation ID: liên kết sự kiện phát sinh từ sự kiện trước.
- Schema/mapping version: phiên bản contract và quy tắc chuyển đổi.

Không dùng một mã correlation duy nhất cho hàng triệu giao dịch nếu cần truy vết từng bản ghi. Batch ID nhận diện lô; event/document ID nhận diện từng giao dịch.

### 4.3. Luồng kiểm soát tham khảo

~~~mermaid
flowchart LR
    A["Source records/events"] --> B["Source control totals"]
    B --> C["Publisher / Extract"]
    C --> D["Gateway / Queue"]
    D --> E["Consumer and validation"]
    E --> F["ERP API / Import"]
    F --> G["ERP persisted documents"]
    G --> H["Business reconciliation"]
    H --> I["Complete / close"]
    E --> J["Retry / quarantine"]
    F --> J
    H --> J
~~~

### 4.4. Không chỉ kiểm tra tại middleware

Middleware có thể ghi nhận “processed” sau khi gửi request thành công, trong khi ERP trả lỗi validation hoặc xử lý bất đồng bộ. Cần có callback, polling trạng thái, target query hoặc reconciliation job để xác nhận chứng từ thực sự được tạo và commit.

## 5. Control totals và manifest

Control total là tập hợp số liệu kiểm soát được tính ở nguồn và so sánh với kết quả tại đích. Đây là lớp kiểm tra quan trọng cho batch, file và các đợt đồng bộ định kỳ.

### 5.1. Các loại control total

| Loại | Cách tính | Mục đích |
| --- | --- | --- |
| Record count | Số bản ghi thuộc phạm vi | Phát hiện thiếu/thừa dòng |
| Distinct key count | Số khóa duy nhất | Phát hiện duplicate hoặc mất khóa |
| Amount total | Tổng giá trị theo tiền tệ/tài khoản | Phát hiện sai lệch tài chính |
| Quantity total | Tổng số lượng theo SKU/UOM/kho | Phát hiện thiếu hoặc sai lượng |
| Status count | Số bản ghi theo trạng thái | Phát hiện sai mapping trạng thái |
| File count/size | Số file và dung lượng | Phát hiện thiếu file hoặc file rỗng |
| Hash/checksum | Hash của file hoặc payload theo quy tắc | Phát hiện nội dung bị thay đổi |
| Min/max sequence | Dải sequence hoặc offset | Phát hiện khoảng trống |

### 5.2. Manifest cho batch/file

Manifest có thể chứa:

- Batch ID và nguồn.
- Thời điểm tạo, snapshot/watermark.
- Danh sách file hoặc object.
- Số dòng, dung lượng và checksum.
- Tổng số tiền theo từng currency.
- Tổng số lượng theo UOM hoặc SKU.
- Schema version và mapping version.
- Số dòng dự kiến, số dòng bị loại theo filter đã duyệt.

Ví dụ manifest dạng JSON:

~~~json
{
  "batchId": "WMS-GR-20260930-001",
  "source": "WMS",
  "createdAt": "2026-09-30T20:00:00+07:00",
  "schemaVersion": "2",
  "recordCount": 1250,
  "distinctDocumentCount": 310,
  "quantityByUom": {
    "EA": 8450
  },
  "amountByCurrency": {
    "VND": 1285000000
  },
  "checksum": "sha256:example-value"
}
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Checksum phải được tính trên nội dung xác định và cùng thuật toán/encoding ở hai đầu; chuỗi ví dụ không phải checksum có thể dùng thật.

### 5.3. Giới hạn của tổng kiểm soát

Hai tập dữ liệu có thể cùng số dòng và cùng tổng tiền nhưng chứa các giao dịch khác nhau. Ví dụ một hóa đơn 80 triệu bị thiếu và một hóa đơn khác 80 triệu bị nạp trùng; tổng tiền vẫn khớp. Vì vậy control total phải đi cùng:

- So khớp theo khóa nghiệp vụ.
- So khớp theo đối tác, pháp nhân, trạng thái và ngày.
- Kiểm tra duplicate và missing key.
- Đối chiếu quan hệ chứng từ.
- Kiểm tra mẫu hoặc toàn bộ bản ghi theo mức rủi ro.

Không dùng checksum của file thay cho kiểm tra ngữ nghĩa nghiệp vụ. Checksum chỉ cho biết nội dung byte có giống nhau theo thuật toán hay không.

## 6. Giám sát completeness cho batch và file

Batch integration thường xử lý một tập dữ liệu theo lịch hoặc theo sự kiện. Một batch có thể thành công một phần, nên trạng thái tổng phải phản ánh kết quả từng dòng.

### 6.1. Trạng thái batch đề xuất

| Trạng thái | Ý nghĩa |
| --- | --- |
| Created | Đã tạo manifest/run |
| Extracted | Đã lấy dữ liệu nguồn |
| Validated | Đã kiểm tra schema và control totals |
| Transferred | File/message đã được chuyển |
| Loaded | Đã nạp vào vùng staging/ERP |
| Partially Loaded | Có dòng thành công và dòng lỗi |
| Reconciled | Đã đối chiếu nguồn–đích |
| Completed | Đạt tiêu chí hoàn tất đã định nghĩa |
| Failed | Lỗi khiến batch không thể tiếp tục |
| Quarantined | Dữ liệu cần người xử lý hoặc quyết định |

Không đánh dấu Completed chỉ vì file đã được tải lên hoặc import job kết thúc với exit code 0. Cần xác nhận số dòng, trạng thái, giá trị và đối soát.

### 6.2. Đối chiếu theo từng batch

Ví dụ:

| Chỉ tiêu | Nguồn | Đích | Chênh lệch |
| --- | ---: | ---: | ---: |
| Dòng thuộc phạm vi | 10.000 | 9.850 | 150 |
| Dòng bị từ chối | 0 | 100 | 100 |
| Dòng chưa có kết quả cuối | 0 | 50 | 50 |
| Tổng tiền VND | 5.000.000.000 | 4.920.000.000 | −80.000.000 |

Đích có 9.850 dòng tồn tại, nhưng 100 dòng bị từ chối và 50 dòng chưa có kết quả cuối. Batch chưa đầy đủ. Chênh lệch tiền cần phân tích theo source key, không chỉ tạo một cảnh báo tổng.

### 6.3. Partial success

Khi batch có một phần thành công:

- Giữ trạng thái từng dòng và reason code.
- Không nạp lại toàn bộ batch một cách mù quáng.
- Xác định dòng đã commit, dòng lỗi và dòng chưa rõ kết quả.
- Retry chỉ phần có thể retry, dùng khóa chống trùng.
- Sau retry, chạy lại control totals và reconciliation.
- Đóng batch khi tất cả dòng thuộc phạm vi có trạng thái cuối hợp lệ hoặc có ngoại lệ được phê duyệt.

## 7. Giám sát event, queue và stream

Với kiến trúc event-driven, số lượng message đã publish không đồng nghĩa số lượng đã xử lý hoặc ghi nhận. Cần theo dõi cả sequence, offset, consumer lag, retry và dead-letter.

### 7.1. Các chỉ số queue/stream

- Published count và published rate.
- Consumed count và consumed rate.
- Acknowledged/committed offset.
- Consumer lag theo partition.
- Oldest unprocessed message age.
- Retry count và redelivery count.
- Dead-letter count và age.
- Duplicate event count.
- Processing latency p50/p95/p99.
- Gap trong sequence nếu nguồn cung cấp sequence liên tục.

### 7.2. Sequence gap

Nếu nguồn phát sequence 1001, 1002, 1003, 1004 nhưng consumer chỉ xử lý 1001, 1002, 1004, có thể đang thiếu sequence 1003. Tuy nhiên, sequence có thể được cấp toàn cục, theo partition hoặc có khoảng trống hợp lệ; cần hiểu cách cấp số trước khi cảnh báo.

### 7.3. Watermark và event time

Watermark là mốc tiến độ cho biết dữ liệu đến trước một thời điểm/sequence đã được xử lý theo quy tắc. Nên phân biệt:

- Event time: thời điểm nghiệp vụ xảy ra ở nguồn.
- Ingestion time: thời điểm nền tảng nhận thông điệp.
- Processing time: thời điểm consumer xử lý.
- Commit time: thời điểm ERP ghi nhận thành công.

Một event có thể được nhận hôm nay nhưng event time thuộc hôm qua. Nếu chỉ dùng ingestion time, báo cáo có thể bỏ sót giao dịch muộn thuộc kỳ trước.

### 7.4. Late-arriving event

Quy định rõ:

- Khoảng thời gian cho phép event đến muộn.
- Cách cập nhật báo cáo/kỳ đã tính.
- Có cần mở lại đối soát hoặc tạo adjustment không.
- Ai phê duyệt giao dịch đến sau cut-off.
- Cách phân biệt event mới với event replay.

Không âm thầm gán event đến muộn vào kỳ hiện tại nếu nghiệp vụ yêu cầu giữ ngày hiệu lực nguồn.

## 8. Giám sát API và pagination

API có thể trả thành công cho từng trang dữ liệu nhưng client dừng trước khi đọc hết. Đây là nguyên nhân phổ biến khiến đồng bộ thiếu mà không có lỗi kết nối.

### 8.1. Kiểm tra pagination

- Tổng số bản ghi hoặc cursor cuối có được đọc hết không?
- Có dừng khi gặp trang rỗng nhưng vẫn còn next cursor không?
- Token/cursor có hết hạn giữa chừng không?
- Sort key có ổn định khi dữ liệu nguồn thay đổi không?
- Có bản ghi bị bỏ qua do offset pagination khi dữ liệu được chèn/xóa không?
- Retry một trang có tạo bản ghi trùng không?

### 8.2. Kiểm tra rate limit và retry

HTTP 429, timeout hoặc 5xx cần được xử lý theo retry policy. Ghi nhận số lần retry, thời gian chờ, request ID và kết quả cuối. Không tăng retry vô hạn hoặc bỏ qua trang lỗi rồi đánh dấu đồng bộ hoàn tất.

### 8.3. API trả kết quả bất đồng bộ

Một request có thể chỉ tạo job ID. Cần polling/callback đến trạng thái cuối và kiểm tra target object. HTTP 202 Accepted chỉ xác nhận request được tiếp nhận để xử lý; không chứng minh dữ liệu đã được ghi vào ERP.

## 9. Đối soát theo khóa nghiệp vụ

Đối soát chi tiết là cách phát hiện sai lệch mà control totals không nhìn thấy.

### 9.1. Match theo source key và target key

Mỗi giao dịch nên có mapping ổn định:

| Source key | Target key | Source status | Target status | Reconciliation |
| --- | --- | --- | --- | --- |
| GR-1001 | ERP-GR-9001 | Posted | Posted | Match |
| GR-1002 | — | Posted | Missing | Missing target |
| GR-1003 | ERP-GR-9003 | Posted | Posted twice | Duplicate |
| GR-1004 | ERP-GR-9004 | Posted | Rejected | Status mismatch |

### 9.2. So khớp giá trị

Tùy đối tượng, cần so sánh:

- Số lượng, đơn vị tính, hệ số quy đổi.
- Đơn giá, tiền tệ, thuế, chiết khấu và tổng tiền.
- Pháp nhân, kho, vị trí, lô và trạng thái.
- Ngày chứng từ, ngày hiệu lực và kỳ ghi sổ.
- Đối tác, tài khoản, cost center và quan hệ nguồn.

### 9.3. Sai lệch có thể chấp nhận

Một số chênh lệch có thể hợp lệ, ví dụ làm tròn theo currency precision, thời điểm tỷ giá hoặc chênh lệch thời gian do eventual consistency. Mỗi loại phải có:

- Quy tắc và ngưỡng được phê duyệt.
- Phạm vi áp dụng.
- Cách tính và bằng chứng.
- Owner chấp nhận.
- Cơ chế báo cáo và theo dõi.

Không đặt một ngưỡng sai lệch chung cho mọi dữ liệu. Sai một mã khách hàng hoặc một trạng thái QC có thể không chấp nhận được dù giá trị tiền nhỏ.

## 10. Công thức đo completeness và freshness

### 10.1. Record completeness

Nếu N là số bản ghi đủ điều kiện ở nguồn và M là số bản ghi tương ứng đã được ghi nhận hợp lệ ở đích:

\[
\text{Record Completeness} = \frac{M}{N} \times 100\%
\]

Chỉ tính M khi bản ghi đã đạt điểm cuối đã định nghĩa, chẳng hạn ERP commit thành công. Không tính message chỉ mới được nhận ở queue.

### 10.2. Field completeness

Nếu F là số giá trị hợp lệ trong các trường bắt buộc và E là tổng số giá trị bắt buộc cần có:

\[
\text{Field Completeness} = \frac{F}{E} \times 100\%
\]

### 10.3. Duplicate rate

\[
\text{Duplicate Rate} =
\frac{\text{Số bản ghi trùng ngoài ý muốn}}{\text{Số bản ghi đã ghi nhận}}
\times 100\%
\]

### 10.4. Timeliness

Có thể đo tỷ lệ giao dịch hoàn tất trước SLA:

\[
\text{On-time Rate} =
\frac{\text{Số giao dịch commit trước SLA}}{\text{Số giao dịch đến hạn}}
\times 100\%
\]

### 10.5. Freshness lag

Một cách đo đơn giản:

\[
\text{Freshness Lag} =
\text{Current Time} - \text{Latest Valid Source Event Time}
\]

Với event có thể đến muộn, nên đo thêm thời gian từ event time đến commit time và độ trễ theo phân vị. Đồng hồ các hệ thống phải đồng bộ và dùng timezone rõ ràng.

### 10.6. Ví dụ tính

Trong một cửa sổ có 2.000 giao dịch đủ điều kiện. ERP đã commit hợp lệ 1.980 giao dịch; 10 giao dịch bị từ chối và 10 giao dịch chưa có kết quả cuối:

\[
\text{Record Completeness} = \frac{1.980}{2.000} \times 100\% = 99\%
\]

Không được báo 100% chỉ vì 2.000 message đã đến middleware. 20 giao dịch còn lại vẫn phải được theo dõi đến trạng thái cuối.

## 11. Xây dựng dashboard giám sát

Dashboard nên giúp người vận hành trả lời ba câu hỏi: **đang thiếu gì, thiếu ở đâu và ai phải xử lý**.

### 11.1. Các khu vực dashboard

| Khu vực | Chỉ số/hiển thị |
| --- | --- |
| Health | Connectivity, API availability, queue availability |
| Volume | Expected, extracted, published, received, committed |
| Completeness | Missing, duplicate, rejected, pending, reconciled |
| Timeliness | Oldest age, p95/p99 latency, SLA breach |
| Business impact | PO/GR/Invoice/Payment/Inventory bị ảnh hưởng |
| Exceptions | Error category, reason code, owner, age, severity |
| Reconciliation | Control totals, amount/quantity variance, unmatched keys |
| Recovery | Retry, replay, backlog drain rate, estimated clearance |

### 11.2. Bộ lọc cần có

- Hệ thống nguồn và đích.
- Interface/API/event type.
- Pháp nhân, đơn vị, kho hoặc business process.
- Batch ID, correlation ID và source document ID.
- Khoảng thời gian, event time và processing time.
- Trạng thái và reason code.
- Mức độ ảnh hưởng và owner.

### 11.3. Drill-down

Từ một cảnh báo tổng, người dùng cần đi tới danh sách source key bị thiếu, target key nếu có, log liên quan, request/event ID, lần retry, lỗi cuối và người xử lý. Không hiển thị dữ liệu nhạy cảm quá mức cần thiết; có thể che thông tin cá nhân/tài khoản.

## 12. Cảnh báo và ngưỡng SLA

Không nên cảnh báo chỉ khi endpoint down. Cảnh báo cần dựa trên completeness, tuổi backlog, freshness, lỗi nghiệp vụ và tác động.

### 12.1. Nhóm cảnh báo

| Nhóm | Điều kiện ví dụ | Hành động |
| --- | --- | --- |
| Missing data | Expected count lớn hơn committed count sau cửa sổ cho phép | Mở reconciliation exception |
| Stale data | Watermark không tiến triển trong SLA | Kiểm tra publisher, queue và consumer |
| Backlog growth | Queue depth/oldest age tăng liên tục | Điều tra throughput và dependency |
| Duplicate | Cùng business key được commit nhiều lần | Chặn/reverse theo quy trình và điều tra idempotency |
| Partial batch | Batch có rejected hoặc pending records | Tạo danh sách xử lý và owner |
| Amount/quantity variance | Tổng hoặc chi tiết lệch ngoài ngưỡng | Chuyển data/process owner |
| Sequence gap | Thiếu sequence không giải thích được | Tạm giữ close/reconciliation nếu cần |
| Late event | Event đến sau cut-off | Đánh giá kỳ và quy trình điều chỉnh |
| Business rejection | ERP từ chối vì master/period/permission | Chuyển đúng owner nghiệp vụ hoặc IT |

### 12.2. Thiết kế ngưỡng

Ngưỡng nên dựa trên:

- SLA của quy trình và thời điểm cut-off.
- Tần suất đồng bộ dự kiến.
- Volume và tốc độ phát sinh.
- Thời gian xử lý backlog trong điều kiện bình thường.
- Mức độ trọng yếu của giao dịch.
- Khả năng phục hồi và buffer còn lại.

Ví dụ, đồng bộ tồn kho gần thời gian thực có thể có freshness SLA vài phút; batch sao kê ngân hàng hằng ngày có SLA theo lịch nhận file. Không áp cùng một ngưỡng cho cả hai.

### 12.3. Phân cấp cảnh báo

- **Info:** chậm nhẹ nhưng còn trong SLA, chưa cần hành động.
- **Warning:** có nguy cơ trễ hoặc backlog tăng.
- **High:** completeness/SLA đã vi phạm, có giao dịch nghiệp vụ bị ảnh hưởng.
- **Critical:** ảnh hưởng thanh toán, xuất hàng, ghi sổ hoặc cutover; cần incident commander/owner xử lý ngay.

Mỗi cảnh báo cần có người nhận, thời hạn phản hồi, điều kiện escalation và tiêu chí đóng. Tránh tạo nhiều alert giống nhau cho cùng một root cause; dùng correlation/grouping để giảm alert fatigue.

## 13. Xử lý thiếu dữ liệu và ngoại lệ

### 13.1. Phân loại nguyên nhân

- Source omission: nguồn không phát event hoặc filter bỏ sót.
- Extraction gap: pagination, watermark hoặc query sai.
- Transport loss: message/file không được chuyển hoặc không lưu bền vững.
- Consumer failure: consumer dừng hoặc xử lý lỗi.
- Validation rejection: ERP từ chối dữ liệu.
- Persistence failure: request được nhận nhưng không commit.
- Mapping error: dữ liệu sang sai field/object.
- Referential failure: thiếu master hoặc quan hệ.
- Duplicate/replay: event bị gửi hoặc xử lý lặp.
- Late/out-of-order: dữ liệu đến muộn hoặc sai thứ tự.

### 13.2. Exception queue

Một exception record nên có:

| Trường | Mục đích |
| --- | --- |
| Exception ID | Định danh sự cố |
| Source key/event ID | Xác định dữ liệu liên quan |
| Interface/batch/correlation ID | Truy vết luồng |
| Error category/reason code | Phân loại nguyên nhân |
| First seen/last seen | Tuổi và lần xuất hiện |
| Retry count | Số lần thử |
| Target status/key | Trạng thái ở ERP |
| Business impact | Quy trình và giao dịch bị ảnh hưởng |
| Owner/severity/due time | Người xử lý và thời hạn |
| Resolution/evidence | Cách xử lý và bằng chứng |

### 13.3. Quarantine

Dữ liệu sai hoặc chưa đủ điều kiện có thể được đưa vào quarantine để chờ xử lý. Cần giữ nguyên source key, payload có kiểm soát, reason code, schema version và lịch sử thử lại. Không âm thầm bỏ dữ liệu lỗi khỏi batch hoặc sửa trực tiếp database đích để làm dashboard xanh.

### 13.4. Khi nào retry, replay hoặc sửa dữ liệu?

| Cách xử lý | Khi phù hợp | Điều kiện |
| --- | --- | --- |
| Retry | Lỗi tạm thời như timeout hoặc service unavailable | Có giới hạn, backoff và idempotency |
| Replay | Cần phát lại event đã lưu bền vững | Giữ event ID, thứ tự và kiểm tra duplicate |
| Correct source | Dữ liệu nguồn sai hoặc thiếu | Source owner sửa và phát lại theo audit |
| Correct mapping | Quy tắc transform sai | Version hóa, test và chạy lại phạm vi ảnh hưởng |
| Manual remediation | Trường hợp đặc biệt cần quyết định nghiệp vụ | Có owner, phê duyệt và audit |
| Compensating transaction | Đã ghi nhận sai và cần nghiệp vụ đảo/điều chỉnh | Dùng chức năng nghiệp vụ được hỗ trợ |

Không retry vô hạn một lỗi dữ liệu không thể tự hết. Không replay một event đã commit nếu chưa có cơ chế chống trùng.

## 14. Idempotency và chống xử lý trùng

Trong hệ thống phân tán, message có thể được gửi lại do timeout dù lần xử lý trước đã commit. Thiết kế nên giả định có thể nhận message nhiều lần và bảo đảm một business event chỉ tạo ra hiệu ứng nghiệp vụ mong muốn một lần.

### 14.1. Khóa chống trùng

Có thể dùng:

- Event ID do nguồn cấp.
- Source system + source document ID + event type + version.
- Idempotency key được tạo ổn định theo nghiệp vụ.
- Unique constraint hoặc processing ledger tại consumer/ERP integration layer.

Không tạo idempotency key mới mỗi lần retry; nếu key thay đổi, hệ thống sẽ coi cùng giao dịch là giao dịch mới.

### 14.2. Pseudocode minh họa

~~~text
process(event):
    key = stableIdempotencyKey(event)

    if processingLedger.hasCommitted(key):
        return ALREADY_PROCESSED

    validateSchemaAndBusinessRules(event)

    begin transaction
        reserve key if not already reserved
        result = createOrUpdateErpBusinessObject(event)
        persist target key and committed status
    commit transaction

    publish completion acknowledgement
~~~

Đây là logic khái niệm. Hệ thống thực tế cần xử lý khóa đồng thời, transaction boundary, outbox/inbox pattern, timeout và trường hợp ERP commit thành công nhưng acknowledgement bị mất.

### 14.3. Không nhầm exactly-once transport với exactly-once effect

Nhiều nền tảng truyền tải cung cấp at-least-once delivery; message có thể được gửi lại. Điều cần bảo đảm ở cấp nghiệp vụ là **effect không bị nhân đôi** nhờ idempotency, unique key, transaction và reconciliation. Không tuyên bố exactly-once nếu chỉ dựa vào broker acknowledgement.

## 15. Theo dõi watermark, CDC và đồng bộ gia tăng

### 15.1. Watermark

Watermark có thể là timestamp cập nhật cuối, sequence number, log offset hoặc checkpoint. Cần ghi:

- Giá trị watermark trước và sau mỗi run.
- Cách xác định record đủ điều kiện.
- Cách xử lý record commit muộn.
- Múi giờ và độ chính xác timestamp.
- Cách khôi phục nếu job lỗi giữa chừng.

Không cập nhật watermark lên thời điểm mới nhất trước khi mọi record đến mốc đó đã được xử lý hoặc được ghi nhận vào exception.

### 15.2. Change Data Capture

Với CDC, theo dõi:

- Log position/LSN/offset đã đọc và đã commit.
- Retention window của log nguồn.
- Lag giữa source commit và target commit.
- Snapshot baseline và điểm bắt đầu CDC.
- Transaction nhiều bảng và thứ tự commit.
- Delete/update event và schema evolution.

Nếu CDC bị mất log do retention hết hạn, cần quy trình resnapshot/reconciliation; không tự nhảy offset đến hiện tại và coi dữ liệu đầy đủ.

### 15.3. Late commit và clock skew

Timestamp cập nhật ở các hệ thống có thể lệch đồng hồ hoặc transaction commit muộn. Có thể dùng overlap window, sequence hoặc CDC offset để tránh bỏ sót. Overlap window sẽ tạo khả năng đọc lại, do đó cần idempotency.

## 16. Đối soát định kỳ và vòng khép kín

Giám sát liên tục giúp phát hiện sớm; reconciliation định kỳ giúp xác nhận nguồn và đích thực sự khớp. Hai cơ chế bổ sung nhau.

### 16.1. Các nhịp đối soát

- Real-time/near-real-time: giao dịch quan trọng, trạng thái và backlog.
- Theo batch: cuối mỗi lần truyền file hoặc đồng bộ.
- Hằng ngày: số lượng, giá trị và danh sách unmatched.
- Cuối kỳ: số dư tài chính, tồn kho và chứng từ mở.
- Sau cutover: đối soát tổng thể và kiểm tra quy trình đầu cuối.

### 16.2. Vòng reconciliation

1. Chọn cùng phạm vi, watermark và thời điểm nguồn/đích.
2. Lấy danh sách source records đủ điều kiện.
3. Lấy target records tương ứng theo source key/cross-reference.
4. So khớp count, key, status, field, amount và relationship.
5. Phân loại missing, duplicate, mismatch, late và valid variance.
6. Tạo exception với owner và SLA.
7. Sửa, retry/replay hoặc xử lý bù.
8. Chạy đối soát lại và đóng exception khi có bằng chứng.

### 16.3. Phạm vi tài chính

Với AR/AP, đối chiếu theo đối tác, chứng từ, tiền tệ, số dư còn lại, hạn thanh toán và tài khoản đối chiếu. Với GL, đối chiếu theo pháp nhân, tài khoản, kỳ và currency. Tổng toàn công ty có thể cân dù số dư bị gắn sai đối tác hoặc pháp nhân.

### 16.4. Phạm vi kho

Đối chiếu theo SKU, kho, vị trí, lô/serial, UOM và trạng thái. Một tổng số lượng khớp nhưng QC Hold bị chuyển thành Available vẫn là sai lệch nghiệp vụ.

## 17. Ví dụ end-to-end: WMS gửi xác nhận nhận hàng sang ERP

### 17.1. Bối cảnh

WMS phát sự kiện xác nhận nhận hàng cho ERP. Một PO có hai lần giao; lần đầu đã nhận và ghi nhận, lần thứ hai có một phần hàng bị giữ QC. Middleware nhận message và gọi ERP API bất đồng bộ.

Các trường kiểm soát:

- Source event ID.
- PO number và PO line.
- Delivery/GR reference.
- Item, warehouse, location, lot.
- Quantity received, accepted và rejected.
- UOM và conversion factor.
- Event time, received time, processed time.
- ERP material document/target key.

### 17.2. Cách phát hiện thiếu dữ liệu

Nếu WMS phát 100 event trong ca, middleware nhận 100, consumer xử lý 99 và ERP commit 98:

| Điểm kiểm soát | Số event | Chênh lệch so với nguồn |
| --- | ---: | ---: |
| WMS published | 100 | 0 |
| Middleware received | 100 | 0 |
| Consumer processed | 99 | 1 |
| ERP committed | 98 | 2 |
| Reconciled | 97 | 3 |

Ba event chưa được reconciliation cần được phân loại: một event consumer chưa xử lý, một event ERP chưa commit và một event commit nhưng sai số lượng/trạng thái. Không thể kết luận “100% delivery success” là tích hợp hoàn tất.

### 17.3. Đối chiếu số lượng

Giả sử một event có:

- Received: 100 chiếc.
- Accepted: 92 chiếc.
- Rejected/QC Hold: 8 chiếc.

ERP đích phải phản ánh đúng 92 chiếc Available/Accepted và 8 chiếc ở trạng thái phù hợp với quy trình QC. Nếu ERP chỉ có tổng 100 chiếc nhưng không giữ trạng thái, completeness theo record có thể đạt nhưng completeness theo field/state không đạt.

### 17.4. Xử lý event chưa hoàn tất

1. Tìm event bằng source event ID và correlation ID.
2. Kiểm tra middleware received, consumer status và ERP target document.
3. Nếu chưa commit, phân loại lỗi và retry theo policy.
4. Nếu đã commit nhưng acknowledgement mất, kiểm tra idempotency ledger trước replay.
5. Nếu commit sai quantity/status, dùng nghiệp vụ điều chỉnh được hỗ trợ.
6. Đối soát lại PO line, GR, inventory và trạng thái QC.
7. Chỉ đóng exception khi target document và số liệu đã được xác nhận.

## 18. Ví dụ end-to-end: hóa đơn điện tử và đối chiếu AP

Một dịch vụ hóa đơn điện tử gửi hóa đơn vào ERP. API gateway có thể nhận file thành công nhưng ERP từ chối do mã số thuế nhà cung cấp chưa tồn tại hoặc kỳ kế toán đã khóa.

Các lớp giám sát:

- File/XML/PDF đã nhận và checksum hợp lệ.
- Invoice ID, supplier tax ID và invoice number được đọc.
- Header và line items được parse đầy đủ.
- Thuế, tiền tệ, tổng tiền và mã hàng được validate.
- ERP tạo invoice document hoặc trả reason code.
- AP subledger và tài khoản đối chiếu được cập nhật.
- Hóa đơn xuất hiện trong danh sách cần thanh toán hoặc payment block.

Một hóa đơn có thể được nhận và parse thành công nhưng không được post. Dashboard cần phân biệt Received, Parsed, Validated, Posted và Reconciled. Hóa đơn bị từ chối phải có owner xử lý master data/kỳ kế toán; không tính vào số hóa đơn hoàn tất.

## 19. Kiểm thử giám sát completeness

Không chỉ kiểm thử luồng bình thường. Cần cố tình tạo lỗi một phần để chứng minh dashboard và cảnh báo phát hiện đúng.

### 19.1. Bộ test case mẫu

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| INT-C01 | Mất một message sau publisher | Expected/received mismatch được cảnh báo |
| INT-C02 | API nhận 202 nhưng ERP chưa commit | Trạng thái chưa được tính Completed |
| INT-C03 | Pagination dừng trước trang cuối | Completeness thiếu và cursor gap được phát hiện |
| INT-C04 | Batch có 100 dòng lỗi trong 10.000 dòng | Partial status, exception list và count đúng |
| INT-C05 | Cùng event ID được gửi hai lần | Không tạo hiệu ứng nghiệp vụ trùng |
| INT-C06 | Event đến sai thứ tự | Buffer/reorder hoặc exception theo policy |
| INT-C07 | Event đến muộn sau cut-off | Late event được phân loại và xử lý theo kỳ |
| INT-C08 | Consumer dừng, queue backlog tăng | Alert theo lag/oldest message age |
| INT-C09 | Dead-letter queue có message | Cảnh báo, owner và runbook được kích hoạt |
| INT-C10 | ERP từ chối do thiếu master | Business rejection được phân loại đúng |
| INT-C11 | Tổng tiền khớp nhưng hai key bị hoán đổi | Record-level reconciliation phát hiện |
| INT-C12 | Sai trạng thái QC nhưng tổng quantity khớp | Semantic validation phát hiện |
| INT-C13 | Watermark nhảy qua record chưa commit | Kiểm soát checkpoint phát hiện nguy cơ mất dữ liệu |
| INT-C14 | Retry sau khi ERP đã commit nhưng ack mất | Idempotency ngăn tạo chứng từ thứ hai |
| INT-C15 | CDC log retention hết hạn | Cảnh báo và yêu cầu resnapshot/reconciliation |
| INT-C16 | File checksum đúng nhưng thiếu file trong manifest | File count/manifest validation phát hiện |

### 19.2. Điều kiện kiểm thử

Mỗi test cần ghi source dataset/event, expected count/amount, event ID, correlation ID, target key, thời gian, SLA, lỗi mô phỏng, alert dự kiến và bằng chứng đóng exception. Dùng tài khoản/quyền gần production và dữ liệu đã được phép sử dụng.

### 19.3. Kiểm thử tải và phục hồi

- Tạo backlog có kiểm soát và đo thời gian drain.
- Giới hạn rate API hoặc mô phỏng timeout.
- Dừng consumer rồi khởi động lại.
- Gửi duplicate và late events.
- Tăng volume theo batch/concurrency.
- Kiểm tra dead-letter replay và idempotency.
- Xác minh không mất sequence/offset và reconciliation sau phục hồi.

## 20. Runbook xử lý cảnh báo completeness

Khi nhận cảnh báo thiếu dữ liệu, người trực cần thực hiện theo thứ tự:

1. Xác định interface, source/target, batch/event type và phạm vi thời gian.
2. Kiểm tra nguồn có thực sự phát sinh bản ghi thuộc phạm vi không.
3. So sánh source count/manifest với publisher count.
4. Kiểm tra gateway/broker, offset, queue lag và delivery status.
5. Kiểm tra consumer, retry, validation và dead-letter.
6. Kiểm tra ERP API response và target persistence.
7. Tìm source key chưa có target key hoặc có nhiều target key.
8. Xác định lỗi dữ liệu, mapping, quyền, master, kỳ kế toán hay hạ tầng.
9. Chọn retry, replay, correct source, corrective transaction hoặc manual review.
10. Chạy reconciliation lại, lưu bằng chứng và đóng incident khi owner xác nhận.

Không replay cả batch trước khi biết những dòng nào đã commit. Không sửa database trực tiếp để làm mất cảnh báo. Nếu giao dịch tài chính/kho bị ảnh hưởng, cần thông báo process owner và áp dụng quy trình incident/change phù hợp.

## 21. KPI vận hành tích hợp

| KPI | Cách đo | Mục đích |
| --- | --- | --- |
| End-to-end completeness | Target committed/reconciled / source eligible | Đo tỷ lệ dữ liệu hoàn tất |
| Delivery success | Message received / message published | Đo tầng truyền tải |
| Processing success | Message processed / message received | Đo tầng consumer |
| ERP posting success | Target committed / request submitted | Đo kết quả ghi nhận ERP |
| Reconciliation match rate | Source-target matched / source eligible | Đo mức khớp dữ liệu |
| Missing record count | Source eligible không có target tương ứng | Theo dõi dữ liệu bị thiếu |
| Duplicate effect count | Giao dịch có hiệu ứng nghiệp vụ trùng | Theo dõi idempotency |
| Oldest backlog age | Tuổi message/task chưa xử lý lâu nhất | Phát hiện tồn đọng |
| Freshness lag p95/p99 | Phân vị event-to-commit latency | Đo độ mới dữ liệu |
| Exception resolution time | Thời gian từ mở đến đóng exception | Đo năng lực khắc phục |
| Replay recovery rate | Số exception được xử lý hợp lệ sau replay / số replay | Đo khả năng phục hồi |

Nên phân tách KPI theo interface, business process, pháp nhân và mức trọng yếu. Tỷ lệ tổng tốt có thể che một luồng thanh toán hoặc tồn kho đang lỗi nghiêm trọng.

## 22. RACI và trách nhiệm giám sát

| Hoạt động | Source Owner | Integration Owner | ERP Owner | Process/Data Owner | Operations/Service Desk |
| --- | :---: | :---: | :---: | :---: | :---: |
| Xác định phạm vi source eligible | A/R | C | I | C | I |
| Phát hành event/manifest | R | A | I | C | I |
| Giám sát broker/consumer | I | A/R | C | I | R |
| Xác nhận ERP persistence | I | R | A/R | C | C |
| Đối soát nghiệp vụ | C | R | C | A/R | I |
| Xử lý lỗi dữ liệu nguồn | A/R | C | C | R | I |
| Sửa mapping/interface | C | A/R | R | C | I |
| Quyết định nghiệp vụ ngoại lệ | C | C | C | A/R | I |
| Theo dõi alert và incident | I | R | C | C | A/R |

RACI cần điều chỉnh theo tổ chức. Integration Owner chịu trách nhiệm luồng kỹ thuật; Process/Data Owner xác nhận tính đúng và đầy đủ nghiệp vụ; ERP Owner xác nhận dữ liệu đã được ghi nhận đúng trong hệ thống đích.

## 23. Bảo mật và kiểm soát truy cập khi giám sát

Giám sát cần đủ chi tiết để truy vết nhưng không được làm lộ dữ liệu nhạy cảm.

- Che số tài khoản ngân hàng, mã định danh cá nhân, token và thông tin xác thực.
- Không ghi secret hoặc payload đầy đủ vào log nếu không cần thiết.
- Phân quyền dashboard theo pháp nhân, quy trình và vai trò.
- Giới hạn quyền replay, sửa mapping và đóng exception.
- Ghi audit cho thao tác retry/replay/manual remediation.
- Bảo vệ log khỏi sửa/xóa trái phép và đặt retention phù hợp.
- Đồng bộ thời gian hệ thống để correlation và SLA đáng tin cậy.

Người có quyền xem dashboard không mặc nhiên có quyền sửa dữ liệu hoặc replay giao dịch. Tách quyền quan sát, vận hành kỹ thuật và quyết định nghiệp vụ.

## 24. Thiết kế giám sát trong dự án ERP

### 24.1. Trong giai đoạn thiết kế

- Vẽ data flow và xác định system of record cho từng đối tượng.
- Định nghĩa source eligible, điểm cuối completeness và SLA.
- Chọn correlation key, source key, event ID và batch ID.
- Chốt control totals, manifest, watermark và reconciliation dimension.
- Xác định error category, exception owner và retry/replay policy.
- Thiết kế dashboard, alert, security và audit.

### 24.2. Trong SIT/UAT

- Kiểm tra count, key, field, relationship và business state.
- Mô phỏng lỗi mạng, API, queue, consumer, validation và persistence.
- Test partial batch, duplicate, late event, out-of-order và pagination.
- Kiểm tra alert có đúng owner, đúng severity và đúng ngưỡng.
- Đối soát lại sau retry/replay và xác nhận không trùng.

### 24.3. Trong cutover

- Chốt baseline snapshot và watermark.
- Đối chiếu số lượng/giá trị trước và sau nạp.
- Theo dõi delta và giao dịch phát sinh trong freeze.
- Không mở giao dịch khi dữ liệu trọng yếu chưa được xác nhận.
- Lưu run ID, log, exception và sign-off.

### 24.4. Sau go-live

- Theo dõi completeness, freshness và backlog theo SLA.
- Rà soát exception lặp lại và root cause.
- Điều chỉnh threshold dựa trên dữ liệu vận hành có kiểm soát.
- Cập nhật mapping, contract và test khi hệ thống nguồn/đích thay đổi.
- Định kỳ diễn tập replay, recovery và reconciliation.

## 25. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ giám sát ping/HTTP status | Không phát hiện dữ liệu thiếu hoặc chưa commit | Theo dõi đến ERP persistence và reconciliation |
| Coi HTTP 202 là hoàn tất | Job bất đồng bộ có thể còn lỗi | Poll/callback đến trạng thái cuối |
| Chỉ so tổng count | Thiếu và trùng có thể triệt tiêu | So khớp từng source key |
| Chỉ so tổng tiền | Giao dịch có thể thuộc sai đối tác | Đối soát theo đối tác, chứng từ và pháp nhân |
| Bỏ qua pagination | Chỉ đồng bộ một phần dữ liệu | Kiểm tra cursor/page count và watermark |
| Cập nhật watermark quá sớm | Bỏ sót record chưa xử lý | Commit checkpoint sau khi xử lý/ghi exception |
| Retry vô hạn | Tăng tải và tạo duplicate | Backoff, retry limit và dead-letter |
| Replay không idempotent | Tạo giao dịch trùng | Stable idempotency key và processing ledger |
| Đóng exception khi middleware nhận message | ERP có thể chưa commit | Chỉ đóng theo điểm cuối nghiệp vụ |
| Không theo dõi event đến muộn | Sai kỳ hoặc thiếu dữ liệu | Event time, late-event policy và reconciliation |
| Dashboard không có owner | Cảnh báo không được xử lý | Gắn owner, SLA và escalation |
| Log chứa dữ liệu nhạy cảm | Rủi ro bảo mật và riêng tư | Masking, access control và retention |

## 26. Checklist nghiệm thu giám sát tính đầy đủ dữ liệu

- [ ] Đã phân biệt connectivity, delivery, processing, persistence và business completion.
- [ ] Đã định nghĩa source eligible và điểm cuối completeness cho từng interface.
- [ ] Mỗi giao dịch có source key/event ID/correlation ID và target key khi có.
- [ ] Có manifest/control totals cho batch/file phù hợp.
- [ ] Có đối soát record count, distinct key, amount, quantity và status.
- [ ] Có kiểm tra field completeness, referential integrity và semantic validation.
- [ ] API pagination, cursor, rate limit và async status được kiểm soát.
- [ ] Queue có theo dõi consumer lag, oldest age, retry và dead-letter.
- [ ] Watermark/CDC có checkpoint và cơ chế xử lý late commit.
- [ ] Retry/replay có idempotency và không tạo hiệu ứng nghiệp vụ trùng.
- [ ] Partial success có trạng thái, exception queue và owner.
- [ ] Dashboard drill-down được tới source key, target key và run/correlation ID.
- [ ] Alert có ngưỡng SLA, severity, owner, escalation và điều kiện đóng.
- [ ] Reconciliation chạy định kỳ và sau xử lý ngoại lệ.
- [ ] Có test missing, duplicate, late, out-of-order, partial và persistence failure.
- [ ] Log/dashboard được bảo vệ, che dữ liệu nhạy cảm và audit thao tác.
- [ ] Process Owner, Integration Owner và ERP Owner ký xác nhận theo phạm vi.

**Nguyên tắc cần nhớ:** một kết nối xanh chỉ cho biết đường truyền đang hoạt động. Muốn chứng minh tích hợp ERP đầy đủ, phải theo dõi từng giao dịch từ nguồn đến khi được ghi nhận và đối soát đúng ở đích. Hãy đo số lượng, khóa, giá trị, trạng thái, quan hệ và thời gian; lưu dấu vết xuyên suốt; xử lý thiếu/trùng/đến muộn bằng cơ chế có owner và audit. Chỉ đóng một luồng khi dữ liệu đã đạt điểm cuối nghiệp vụ được định nghĩa, không phải khi middleware vừa nhận được thông điệp.
