# Theo dõi trạng thái, thông lượng và lỗi của replication flow

> **Trọng tâm bài học:** Một replication flow đang chạy chỉ là bằng chứng về hoạt động của runtime, chưa chứng minh báo cáo đã có đủ và đúng chứng từ tới mốc cần dùng. **Nguyên tắc cốt lõi:** Chỉ quyết định mở cổng tiêu thụ khi định danh run/object, hợp đồng đo, độ mới và đối chiếu dữ liệu cùng đạt; thiếu bằng chứng phải ghi UNKNOWN hoặc HOLD thay vì thay bằng số 0 hay nhãn xanh.

## Mục tiêu học tập

- Phân biệt trạng thái flow, một lần chạy, một replication object và một partition.
- Tính thông lượng theo cửa sổ, lượng tồn và độ mới từ các mẫu cùng phạm vi, đơn vị và vòng đời counter.
- Phát hiện trường hợp counter reset, metric thiếu, nguồn im lặng và quan sát quá cũ để từ chối phép tính sai.
- Phân loại tín hiệu lỗi, giao đúng người chịu trách nhiệm và kiểm tra điều kiện trước khi đề xuất retry.
- Kết hợp đối chiếu khóa, payload và mốc dữ liệu thành một hồ sơ PASS/HOLD/UNKNOWN có thể kiểm tra lại.

## Bối cảnh và giới hạn

Một replication flow còn chạy không đồng nghĩa báo cáo đã có đủ chứng từ mới. Bài này thuộc chương **Luồng nạp Datasphere** của SAP Data Analytics: đọc bằng chứng vận hành để biết đối tượng nào đang chuyển dữ liệu, tốc độ có đáp ứng nhu cầu không, lỗi thuộc ai xử lý và khi nào chưa được phép giao dữ liệu cho báo cáo.

**Toàn bộ tên, log, counter, thời gian, dữ liệu và ngưỡng dưới đây là tổng hợp cho học tập.** Không có kết nối, truy vấn hay thao tác trên SAP thật. Các nhãn `SYN_*`, `offered`, `applied`, `epoch` và `coverage` trong fixture là hợp đồng mô phỏng, không phải tên field hay mã lỗi mặc định của SAP. Bài không hướng dẫn mở trace, lấy secret, dò hệ thống hoặc vượt phân quyền.

## 1. Đọc đúng lớp trạng thái

Trong SAP Datasphere, có thể vào **Monitoring → Data Integration → Flows**, chọn space rồi mở chi tiết lần chạy. Danh sách flow là điểm xuất phát; ghi lại cả thời điểm quan sát vì trạng thái danh sách có thể cập nhật chậm hơn chi tiết. `Active` phù hợp với replication flow có đối tượng Initial and Delta chạy liên tục, không phải lời hứa mọi bảng đã mới. Khi lỗi, xem đúng run và thông báo liên quan. [SAP: Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md).

Đừng ghi vào biên bản một dòng “flow xanh”. Một bằng chứng có thể kiểm tra lại cần đủ định danh:

| Lớp | Câu hỏi cần trả lời | Sai lầm thường gặp |
|---|---|---|
| Định nghĩa đã triển khai | Tenant/space, technical name, phiên bản thiết kế nào? | Đọc bản đang sửa thay cho cấu hình đã triển khai |
| Run | Run ID, bắt đầu lúc nào, load mode và cách chạy delta nào? | Lấy counter của run trước gán cho run hiện tại |
| Object trong run | Nguồn, đích, object ID, pha initial/delta, trạng thái gì? | Một object chạy tốt che khuất một object đang lỗi |
| Partition/đợt chuyển | Partition ID, correlation ID nếu có, thời điểm và lỗi nào? | Cộng lại object total và partition total thành gấp đôi |
| Dữ liệu đích | Bằng chứng đã hiện hữu tại đích tới mốc nào? | Đã đọc nguồn được hiểu nhầm là đã áp dụng vào đích |
| Sản phẩm tiêu thụ | View/bảng lưu kết quả/báo cáo nào, tài khoản nào đọc? | Đích đúng nhưng báo cáo vẫn dùng dữ liệu lưu cũ |

Các lớp trên là cách lập hồ sơ điều tra của bài. Không đòi tenant nào cũng hiển thị đúng một bộ cột như nhau. Với một field không có trong quyền xem hoặc phiên bản hiện hành, ghi `UNKNOWN`, nguồn bằng chứng còn thiếu và người có thể bổ sung. Không biến field trống thành số 0.

### Trạng thái hoàn tất khác với trạng thái chờ

- Một đợt initial hoàn tất chỉ cho biết phạm vi đợt đó kết thúc; cần kiểm tra tiếp trạng thái và mốc delta nếu thiết kế có delta.
- Một luồng liên tục không có thời điểm kết thúc như một job batch. Đánh giá nó bằng tiến độ object và độ mới, không chờ một nhãn Completed vĩnh viễn.
- Một object đang chờ dữ liệu có thể bình thường nếu không có thay đổi nguồn. Nếu nguồn có thay đổi mà mốc đích đứng yên, cùng một biểu hiện “không tăng counter” lại cần điều tra.
- Một lỗi của object phải giữ nguyên phạm vi đó khi báo cáo. Không suy rằng mọi object đều đã rollback hoặc mọi object khác đều an toàn để dùng.

SAP liệt kê các substatus như `FORBIDDEN`, `RESOURCE_LIMIT_ERROR`, `LOCKED` hoặc `PARTIALLY_COMPLETED`; ý nghĩa phải đọc kèm activity và thông điệp cụ thể. Ví dụ thiếu quyền khác với thiếu tài nguyên, còn hoàn tất một phần không phải thành công toàn bộ. Không áp dụng quy tắc rollback của một activity cho mọi replication object. [SAP: Understanding Statuses and Substatuses](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/understanding-statuses-and-substatuses-19cb5bd.md).

### Sơ đồ quyết định dựa trên bằng chứng

```mermaid
flowchart TD
    A["Chốt cutoff và object bắt buộc"] --> B["Gắn run, object, pha và thời điểm quan sát"]
    B --> C{"Mẫu đo đủ và tương thích?"}
    C -- Không --> U["Ghi UNKNOWN và người bổ sung bằng chứng"]
    U --> H["Giữ HOLD cổng tiêu thụ"]
    C -- Có --> D["Tính rate, tồn và tuổi mốc được báo cáo"]
    D --> E{"Độ mới đạt hợp đồng?"}
    E -- Không --> H
    E -- Có --> F["Đối chiếu khóa và payload cùng cutoff"]
    F --> G{"Tất cả cổng bắt buộc đã đạt?"}
    G -- Không hoặc chưa rõ --> H
    G -- Có --> I["Trình người có thẩm quyền quyết định sử dụng"]
    H --> J["Chủ luồng điều phối điều tra, không retry thử"]
```

Sơ đồ là quy tắc lập hồ sơ của bài, không tự phát lệnh hay tự cấp quyền sử dụng dữ liệu. Nhánh độ mới đạt vẫn phải đi qua đối chiếu: mốc tiến độ được báo cáo có thể chưa đúng như sai khác C30 ở phần sau.

## 2. Đặt hợp đồng đo trước khi tính

SAP có metrics ở mức replication object, gồm thông tin thời gian, operation, partition và delta. `Cumulative Operation` liên quan các bản ghi insert/update/delete trong delta, không phải mặc nhiên số dòng hiện còn ở bảng đích. Chi tiết partition có thể cung cấp correlation ID phục vụ hỗ trợ. [SAP: Understanding Replication Flow Metrics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/understanding-replication-flow-metrics-39c116d.md).

Trước khi dùng một counter thực tế, điền “phiếu đo”:

| Thuộc tính | Nội dung phải xác nhận |
|---|---|
| Phạm vi | Tenant, space, flow, run, object; initial hay delta; có bao gồm partition con không |
| Đơn vị | Operation, record, byte, giây; MB thập phân hay MiB nhị phân |
| Ngữ nghĩa | Đã đọc, staged, đã gửi, được đích xác nhận, hay số dòng tồn tại |
| Kiểu tích lũy | Tổng từ đầu run, từ đầu pha, hay số của riêng một đợt delta |
| Vòng đời | Counter có reset sau restart, chuyển pha, thay object hay deployment không |
| Thời gian | UTC hoặc offset rõ; lúc lấy mẫu và lúc metric được hệ thống cập nhật |
| Thiếu dữ liệu | Không có số, không có quyền xem và số 0 phải phân biệt |

`epoch` trong bài là nhãn cục bộ cho một vòng đời counter đã được xác minh liên tục. Nó không phải tính năng được giả định có sẵn trên UI SAP. Nếu không biết reset hay không, chưa đủ điều kiện tính chênh lệch.

### Công thức cho hai mẫu tương thích

Với `t1 > t0`, cùng run/object/pha/epoch và counter tích lũy có cùng ngữ nghĩa:

```text
elapsed_s         = t1 - t0, tính bằng giây
applied_delta     = applied(t1) - applied(t0)
throughput_ops_s  = applied_delta / elapsed_s
source_delta      = offered(t1) - offered(t0)
input_ops_s       = source_delta / elapsed_s
backlog(t)        = offered(t) - applied(t)
backlog_growth_s  = (backlog(t1) - backlog(t0)) / elapsed_s
```

`offered` và `applied` chỉ dùng được trong công thức backlog khi cùng đếm một tập operation, một điểm bắt đầu và một quy tắc khử trùng lặp. Hai counter lấy tùy ý từ hai màn hình không tự có tính chất này. Trong thực tế, nếu không có hợp đồng chung, chỉ báo riêng tốc độ và mốc tiến độ; không công bố một số backlog có vẻ chính xác.

Các kiểm tra bắt buộc: thời gian dương, không null, không giảm, cùng epoch, `applied <= offered` theo hợp đồng fixture. Một kiểm tra thất bại trả về **không tính được**, không ép về 0 và không lấy trị tuyệt đối. Chuyển sang run mới phải mở chuỗi đo mới.

### Throughput, backlog và freshness trả lời ba câu khác nhau

- Throughput: trong cửa sổ vừa qua, có bao nhiêu operation được xác nhận áp dụng mỗi giây?
- Backlog: theo sổ kiểm soát tương thích, còn bao nhiêu operation chưa được áp dụng?
- Freshness: ở thời điểm quan sát, dữ liệu đích đã phủ an toàn tới mốc nguồn nào?

Trong bài, `safe_coverage` là mốc commit nguồn mà bằng chứng vận hành của fixture **báo đã xử lý liên tục** tới đó. Đây là tuyên bố về tiến độ trong sổ operation, chưa phải chứng nhận khóa/payload đích đúng. Bài cố ý đối chiếu C30 để kiểm tra độc lập; nếu sai khác, giữ HOLD và đánh dấu mốc cần điều tra, không công bố đã kiểm chứng an toàn. Tuổi và gap tính dưới đây là theo mốc được báo cáo này. Đây **không** phải `MAX(changed_at)` lấy từ một dòng đích: dòng mới nhất có thể đã tới trong khi một khoảng thay đổi trước đó còn thiếu. Nó cũng không phải thời điểm một người vừa refresh màn hình.

```text
target_age_s     = observed_at - target_safe_coverage
source_age_s     = observed_at - latest_source_control_marker
coverage_gap_s   = latest_source_control_marker - target_safe_coverage
```

Chỉ tính các hiệu thời gian sau khi xác nhận chung đồng hồ, múi giờ và ngữ nghĩa marker. Nếu nguồn im lặng, tuổi của bản ghi nghiệp vụ cuối cùng lớn chưa chứng minh replication hỏng. Cần tín hiệu kiểm soát độc lập chứng minh nguồn còn tiến lên và cơ chế capture còn hoạt động. Nếu marker thiếu, kết luận độ mới là `UNKNOWN`, không kết luận “không có chứng từ mới”.

## 3. Ví dụ xuyên suốt: luồng chứng từ tài chính

### 3.1 Bối cảnh và ngưỡng học tập

Bộ dữ liệu tổng hợp gồm flow `SYN_RF_FI` trong space `SYN_FIN`, run `SYN_R17`, hai object `SYN_HEAD` và `SYN_ITEM`. Cả hai được giả định hỗ trợ Initial and Delta, đang ở pha delta, vòng đời counter `E17`, chạy liên tục. Không suy rộng cấu hình này cho mọi loại nguồn hay đích SAP.

Quy ước của fixture:

1. `offered`: số operation nguồn đã commit trong sổ kiểm soát được cung cấp, tính từ cùng mốc gốc E17.
2. `applied`: số operation duy nhất trong chính sổ đó đã được đích xác nhận, không tính retry lặp lại lần nữa.
3. Counter không reset giữa hai mẫu; không có thay đổi thiết kế; cả hai mẫu cùng phạm vi của từng object.
4. Snapshot kiểm soát, log và bảng đối chiếu đều có sẵn trong bài. Không cần thu thập từ hệ thống thật.
5. Tại thời điểm quyết định, metric phải được lấy không quá 60 giây trước đó; `target_age_s <= 120`. Đây là ngưỡng do tình huống đặt, không phải SLA SAP.
6. Chỉ mở cổng tiêu thụ chung khi cả hai object bắt buộc đều đạt vận hành, độ mới và đối chiếu. Unknown ở một cổng bắt buộc được coi là chưa đủ bằng chứng để mở.

Hai mẫu là `2026-06-10T02:05:00Z` và `2026-06-10T02:10:00Z`. Thời điểm ra quyết định là `2026-06-10T02:10:00Z`; mọi thời gian trong ví dụ đều UTC.

### 3.2 Counter đã chuẩn hóa theo hợp đồng fixture

| Object | offered lúc 02:05 | applied lúc 02:05 | offered lúc 02:10 | applied lúc 02:10 |
|---|---:|---:|---:|---:|
| SYN_HEAD | 40.000 | 39.000 | 41.300 | 40.200 |
| SYN_ITEM | 150.000 | 148.000 | 154.800 | 151.600 |

Dấu chấm trong bảng là dấu phân tách hàng nghìn. Cửa sổ dài 300 giây. Đây không phải bản chụp cột SAP nguyên dạng và không khẳng định monitor tự cung cấp `offered`.

| Object | Operation vào | Operation áp dụng | Vào/giây | Áp dụng/giây | Tồn đầu → cuối | Tồn tăng/giây |
|---|---:|---:|---:|---:|---:|---:|
| SYN_HEAD | 1.300 | 1.200 | 4,333 | 4,000 | 1.000 → 1.100 | 0,333 |
| SYN_ITEM | 4.800 | 3.600 | 16,000 | 12,000 | 2.000 → 3.200 | 4,000 |

Tổng trong cùng cửa sổ là 4.800 operation áp dụng, tương đương **16 operation/giây**; không lấy trung bình hai tốc độ object thành 8. Đây là tổng operation của hai object riêng, không phải 4.800 chứng từ tài chính độc lập vì một chứng từ có header và nhiều item. Tổng input là 6.100 operation; tổng tồn tăng 1.300. Tốc độ xử lý dương nhưng tồn vẫn tăng.

Không lấy `backlog / throughput` rồi hứa chắc thời gian bắt kịp khi nguồn vẫn phát sinh. Chẳng hạn SYN_ITEM xử lý 12 nhưng nhận 16 operation/giây trong cửa sổ này: nếu giữ nguyên cả hai tốc độ, nó không bắt kịp. Một cửa sổ 5 phút cũng không đủ để suy ra năng lực bền vững hoặc percentile độ trễ.

### 3.3 Trạng thái, thời gian quan sát và mốc dữ liệu

| Bằng chứng tổng hợp | Giá trị | Thời điểm lấy mẫu |
|---|---|---|
| Danh sách flow SYN_RF_FI | Active; run SYN_R17 | 02:08:00Z |
| Chi tiết object SYN_HEAD | Delta_Running; E17 | 02:10:00Z |
| Chi tiết object SYN_ITEM | Retrying; E17 | 02:10:00Z |
| Marker nguồn SYN_HEAD | 02:09:40Z | 02:10:00Z |
| Safe coverage đích SYN_HEAD | 02:09:10Z | 02:10:00Z |
| Marker nguồn SYN_ITEM | 02:09:50Z | 02:10:00Z |
| Safe coverage đích SYN_ITEM | 02:06:30Z | 02:10:00Z |

Ở 02:10, dòng Active từ 02:08 đã cũ 120 giây, quá ngưỡng lấy mẫu 60 giây của bài. Nó không phủ định quan sát Retrying mới hơn. Không sửa trạng thái bằng suy đoán; đánh dấu dòng danh sách cũ và ưu tiên định danh run/object kèm timestamp của bằng chứng chi tiết.

| Object | Tuổi marker nguồn | Tuổi coverage đích | Khoảng nguồn–đích | Cổng độ mới |
|---|---:|---:|---:|---|
| SYN_HEAD | 20 giây | 50 giây | 30 giây | PASS |
| SYN_ITEM | 10 giây | 210 giây | 200 giây | HOLD |

Nguồn của SYN_ITEM đang có marker gần hiện tại nhưng đích mới phủ tới 02:06:30. “Hôm nay đã chuyển được nhiều dòng” không giải quyết khoảng trễ này. Cũng không dùng khoảng 200 giây để quy đổi ngược chính xác thành 3.200 operation tồn: mật độ sự kiện có thể thay đổi theo thời gian.

### 3.4 Log tổng hợp để phân loại, không để bấm thử

```text
2026-06-10T02:06:40Z flow=SYN_RF_FI run=SYN_R17 object=SYN_ITEM
  partition=SYN_P03 correlation=SYN_CORR_03
  level=WARN class=SYN_CONN_TIMEOUT phase=delta action=read_source
  message="Source request timed out; outcome requires runtime evidence"
2026-06-10T02:07:10Z flow=SYN_RF_FI run=SYN_R17 object=SYN_ITEM
  class=SYN_AUTORETRY event=retry_started attempt=1 owner=runtime
2026-06-10T02:08:10Z flow=SYN_RF_FI run=SYN_R17 object=SYN_ITEM
  class=SYN_AUTORETRY event=retry_started attempt=2 owner=runtime
2026-06-10T02:10:00Z flow=SYN_RF_FI run=SYN_R17 object=SYN_ITEM
  state=Retrying counter_epoch=E17 manual_retry_count=0
```

Log chỉ cho biết đã có timeout và hai sự kiện bắt đầu retry tự động; không nói hai retry đã thành công, cũng chưa chứng minh lỗi nằm ở mạng. Không tăng concurrency hay mở thêm initial load để “thử xem có nhanh hơn không”. Ở ví dụ này, giữ cổng tiêu thụ và chuyển điều tra cho chủ luồng cùng người phụ trách kết nối nguồn, dùng correlation tổng hợp làm bằng chứng liên kết.

## 4. Đối chiếu đúng mốc: throughput tốt vẫn có thể sai dữ liệu

Mốc đo vận hành 02:10 và mốc đối chiếu nội dung không được đánh tráo. Hai bảng sau là **ảnh chụp tổng hợp đã chốt cùng cutoff `C30 = 2026-06-10T02:06:30Z`** cho SYN_ITEM. Không so nguồn tại 02:10 với đích chỉ phủ 02:06:30 rồi gọi mọi khác biệt là lỗi payload. Cặp ảnh C30 cố ý được cung cấp riêng để kiểm tra đúng/sai tại phần dữ liệu được tuyên bố đã phủ.

Khóa đầy đủ của fixture: `(source, client, company, fiscal_year, document, item)`. Tất cả đều có source `SYN_A`, client `100`, năm `2026`, tiền tệ VND; số tiền là số nguyên VND, không có chuyển đổi tiền tệ. `cc` là cost center tổng hợp. Đây là payload học tập, không phải cấu trúc của một CDS cụ thể.

**SOURCE_AT_C30**

| company | document | item | amount_vnd | cc |
|---|---|---|---:|---|
| 1000 | 900001 | 001 | 100000 | CC_10 |
| 1000 | 900001 | 002 | -20000 | CC_10 |
| 1000 | 900002 | 001 | 0 | CC_20 |
| 2000 | 900001 | 001 | 50000 | CC_30 |

**TARGET_AT_C30**

| company | document | item | amount_vnd | cc |
|---|---|---|---:|---|
| 1000 | 900001 | 001 | 100000 | CC_99 |
| 1000 | 900001 | 002 | -20000 | CC_10 |
| 1000 | 900099 | 001 | 0 | CC_20 |
| 2000 | 900001 | 001 | 50000 | CC_30 |

Cả hai có 4 dòng và tổng 130.000 VND. Theo company cũng đều là 80.000 VND và 50.000 VND. Nhưng:

- Thiếu khóa company 1000 / document 900002 / item 001 dù số tiền bằng 0.
- Thừa khóa company 1000 / document 900099 / item 001, cũng bằng 0.
- Sai cost center của company 1000 / document 900001 / item 001: CC_10 thành CC_99.

Do đó cổng tính đúng là **HOLD**. Tổng tiền, row count và trạng thái vận hành không thay thế so sánh tập khóa cùng payload. Không loại bỏ dòng 0 trước đối chiếu và không bỏ company khỏi khóa vì cùng document 900001 còn tồn tại ở company 2000. Nếu dữ liệu có nhiều tiền tệ, phải nhóm theo tiền tệ; tuyệt đối không cộng thành một tổng chưa quy đổi.

### Bộ kiểm chứng ngoại tuyến, chỉ tính trên fixture

Mã JavaScript dưới đây không có network, SAP SDK, đọc/ghi tệp, truy vấn hay lệnh vận hành. Nó tính các kết quả đã giải thích và thất bại nếu hợp đồng fixture bị vi phạm. Nó không mô phỏng bảo đảm giao dịch hay cơ chế CDC thực của SAP.

```javascript
// FIXTURE_ORACLE_BEGIN
const assert = (ok, message) => { if (!ok) throw new Error(message); };
const seconds = (a, b) => (Date.parse(b) - Date.parse(a)) / 1000;
const t0 = '2026-06-10T02:05:00Z';
const t1 = '2026-06-10T02:10:00Z';
const observed = t1;
const counters = [
  {object:'SYN_HEAD', run:'SYN_R17', epoch:'E17',
   o0:40000, a0:39000, o1:41300, a1:40200,
   source:'2026-06-10T02:09:40Z', safe:'2026-06-10T02:09:10Z'},
  {object:'SYN_ITEM', run:'SYN_R17', epoch:'E17',
   o0:150000, a0:148000, o1:154800, a1:151600,
   source:'2026-06-10T02:09:50Z', safe:'2026-06-10T02:06:30Z'}
];
const dt = seconds(t0, t1);
assert(Number.isFinite(dt) && dt > 0, 'invalid interval');
const metrics = counters.map(r => {
  assert([r.o0,r.a0,r.o1,r.a1].every(Number.isFinite), 'missing counter');
  assert(r.o1 >= r.o0 && r.a1 >= r.a0, 'counter reset');
  assert(r.a0 <= r.o0 && r.a1 <= r.o1, 'incompatible counters');
  const age = seconds(r.safe, observed);
  const sourceAge = seconds(r.source, observed);
  const gap = seconds(r.safe, r.source);
  assert([age,sourceAge,gap].every(v => Number.isFinite(v) && v >= 0),
         'invalid clock or coverage');
  return {object:r.object, input:r.o1-r.o0, applied:r.a1-r.a0,
    rate:(r.a1-r.a0)/dt, backlog0:r.o0-r.a0, backlog1:r.o1-r.a1,
    age, sourceAge, gap, freshness:age <= 120 ? 'PASS' : 'HOLD'};
});
const row = (company, document, item, amount, cc) =>
  ({source:'SYN_A', client:'100', company, year:'2026', document,
    item, currency:'VND', amount, cc});
const source = [row('1000','900001','001',100000,'CC_10'),
  row('1000','900001','002',-20000,'CC_10'),
  row('1000','900002','001',0,'CC_20'),
  row('2000','900001','001',50000,'CC_30')];
const target = [row('1000','900001','001',100000,'CC_99'),
  row('1000','900001','002',-20000,'CC_10'),
  row('1000','900099','001',0,'CC_20'),
  row('2000','900001','001',50000,'CC_30')];
const key = r => JSON.stringify([r.source,r.client,r.company,r.year,
  r.document,r.item]);
const payload = r => JSON.stringify([r.currency,r.amount,r.cc]);
const index = rows => {
  const m = new Map();
  for (const r of rows) {
    assert(!m.has(key(r)), 'duplicate business key');
    m.set(key(r),r);
  }
  return m;
};
const s = index(source), t = index(target);
const missing = [...s.keys()].filter(k => !t.has(k));
const extra = [...t.keys()].filter(k => !s.has(k));
const changed = [...s.keys()].filter(k => t.has(k) &&
  payload(s.get(k)) !== payload(t.get(k)));
const sum = rows => rows.reduce((a,r) => a+r.amount,0); // VND only
assert(sum(source) === 130000 && sum(target) === 130000, 'sum differs');
assert(missing.length === 1 && extra.length === 1 && changed.length === 1,
       'unexpected reconciliation');
assert(metrics[0].rate === 4 && metrics[1].rate === 12, 'rate differs');
assert(metrics[0].age === 50 && metrics[1].age === 210, 'age differs');
const comparable = (a,b) => a.run === b.run && a.epoch === b.epoch &&
  a.object === b.object && a.phase === b.phase && a.unit === b.unit &&
  Number.isFinite(a.value) && Number.isFinite(b.value) && b.value >= a.value;
const oldSample = {run:'SYN_R17',epoch:'E17',object:'SYN_ITEM',
  phase:'delta',unit:'unique_operation',value:151600};
const newSample = {...oldSample,run:'SYN_R18',epoch:'E18',value:120};
assert(!comparable(oldSample,newSample), 'must reject cross-run delta');
assert(!comparable(oldSample,{...oldSample,value:null}), 'must reject null');
console.log(JSON.stringify({metrics,totalRate:metrics.reduce((a,r)=>a+r.rate,0),
  sourceRows:source.length,targetRows:target.length,sourceVND:sum(source),
  targetVND:sum(target),missing:missing.length,extra:extra.length,
  changed:changed.length,crossRun:'REJECTED',missingMetric:'REJECTED',
  consumerGate:'HOLD'},null,2));
// FIXTURE_ORACLE_END
```

Kết quả đọc lại cần có: HEAD `rate=4, backlog0=1000, backlog1=1100, age=50, gap=30`; ITEM `rate=12, backlog0=2000, backlog1=3200, age=210, gap=200`; `totalRate=16`; hai tổng tiền `130000`; `missing=1, extra=1, changed=1`; `crossRun=REJECTED`; `missingMetric=REJECTED`; `consumerGate=HOLD`. Gate cuối được ghi rõ theo kết luận tình huống, không phải thuật toán quyết định cho một hệ thống production.

## 5. Từ lỗi đến chủ xử lý và cổng retry

Bảng dưới là phân loại vận hành đề xuất của bài, không phải danh mục mã lỗi SAP. Luôn giữ nguyên mã và thông điệp thực tế nếu làm trong môi trường được cấp quyền; không dịch một thông báo mơ hồ thành kết luận nguyên nhân gốc.

| Nhóm tín hiệu | Kiểm tra bằng chứng có sẵn | Người chịu trách nhiệm chính | Điều chưa được làm |
|---|---|---|---|
| Timeout/transport tạm thời | Run/object/partition, retry tự động đã diễn ra, coverage còn tiến không | Chủ luồng phối hợp chủ kết nối nguồn | Mở thêm run hoặc lặp retry tay cạnh retry runtime |
| Authentication/authorization | Danh tính kết nối, chủ schedule, consent và quyền tác vụ là các lớp riêng | Chủ kết nối hoặc IAM; chủ schedule nếu đúng lớp lỗi | Dùng tài khoản mạnh hơn, chia sẻ secret, tắt kiểm soát |
| Schema/payload | Cột, kiểu, khóa, phiên bản cấu trúc được phép xem | Chủ mô hình và chủ dữ liệu nguồn | Retry vô hạn một lỗi cấu trúc chưa sửa |
| Resource/throttling | Cửa sổ tải trùng lịch, quota và thông báo giới hạn được cung cấp | Vận hành nền tảng phối hợp chủ workload | Tăng thread, giảm interval hoặc reinitialization để thử tải |
| Runtime state/checkpoint không rõ | Lịch sử stop/restart/deploy và tính liên tục counter | Chủ luồng, hỗ trợ chuyên trách nếu cần | Reset marker, xóa đích hoặc coi restart là resume |
| Chờ, không có operation mới | Marker nguồn, input và kỳ vọng nghiệp vụ có thay đổi không | Chủ dữ liệu xác nhận, chủ luồng theo dõi | Gọi zero throughput là sự cố khi không có input |

SAP phân biệt pause/resume, stop và restart object. Pause có thể để thay đổi tiếp tục được ghi nhận phía nguồn; thời gian chờ dài có thể tăng dữ liệu phải bắt kịp. Restart object bắt đầu lại từ đầu, và các lựa chọn stop phụ thuộc loại tải/cấu hình delta. Vì vậy không coi các nút này tương đương. [SAP: Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md).

### Cổng trước một can thiệp có tạo tải

Trong bài chỉ lập quyết định trên giấy, **không thực thi**. Với một yêu cầu vận hành thật, chủ hệ thống cần duyệt phương án phù hợp với tài liệu phiên bản và cấu hình hiện hành. Hồ sơ retry tối thiểu gồm:

1. Định danh đúng phạm vi lỗi; xác nhận không có một run tương tự hoặc retry tự động đang hoạt động.
2. Xác định hành động sẽ giữ hay hủy runtime state; có cần initial load lại, có tác động dữ liệu đã tiêu thụ không.
3. Chỉ ra điều gì đã thay đổi làm lần thử mới có khả năng thành công; lỗi quyền/schema chưa sửa không đạt điều kiện này.
4. Được chủ nguồn và đích xác nhận cửa sổ tải, giới hạn và điều kiện dừng. Không tự tăng song song hay tạo workload kiểm thử trên production.
5. Có đúng một người điều phối, số lần thử hữu hạn và khoảng chờ do chủ hệ thống duyệt. Không mặc định chính sách retry của bài là chính sách SAP.
6. Giữ bằng chứng trước can thiệp; dự kiến bằng chứng sau can thiệp gồm run/epoch mới nếu có, coverage và đối chiếu cùng mốc. Không chỉ chụp trạng thái thành công.

Nếu không qua một điều kiện, escalation thay cho retry. Với SYN_ITEM, timeout còn được runtime xử lý, nguồn chưa được xác nhận ổn định và cổng độ mới đã vi phạm: **không retry tay**, giữ HOLD và giao chủ luồng điều phối điều tra.

### Gói escalation không lộ dữ liệu

Một phiếu nội bộ cho fixture có thể ghi:

```text
Incident: SYN_INC_007; observed_at=2026-06-10T02:10:00Z
Scope: SYN_FIN / SYN_RF_FI / SYN_R17 / SYN_ITEM / E17 / delta
Evidence: SYN_P03; SYN_CORR_03; SYN_CONN_TIMEOUT at 02:06:40Z
Runtime: Retrying; retry_started at 02:07:10Z and 02:08:10Z
Window: 02:05–02:10Z; input=4800; applied=3600; rate=12 ops/s
Backlog: 2000 -> 3200, synthetic compatible counters
Freshness: source_marker=02:09:50Z; target_safe=02:06:30Z; age=210s
Correctness: C30 missing=1, extra=1, changed=1; sums equal is insufficient
Impact: hold shared consumption of required HEAD+ITEM dataset
Owner: flow owner coordinates source-connection owner and data owner
Next gate: current runtime evidence + freshness <=120s + C30 mismatch resolved
Action: no manual retry, no reset, no new load; retain approved evidence only
```

Task Logs có thể hỗ trợ nối lịch sử tác vụ theo thời gian bắt đầu, object, activity và status. Không phải metric nào cũng tồn tại cho mọi loại tác vụ; field không hiển thị không chứng minh bằng 0. [SAP: Reviewing Task Logs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/reviewing-task-logs-399e52f.md).

Trong hệ thống thật, chỉ chia sẻ log cho đúng người được phép. Không đưa token, connection string chứa mật khẩu, nội dung chứng từ hoặc định danh cá nhân vào ticket. Bài dùng correlation tổng hợp; việc có correlation ID không tự cấp quyền tải trace hay gửi dữ liệu ra ngoài tổ chức.

## 6. Quy trình đọc monitor chỉ với quyền quan sát

Quy trình sau là hướng dẫn lập bằng chứng khi đã được cấp quyền trong một môi trường hợp lệ; bài thực hành dùng các bảng tổng hợp bên trên thay cho truy cập SAP.

1. Chốt câu hỏi nghiệp vụ: bộ chứng từ nào, cutoff nào, deadline nào; HEAD và ITEM có bắt buộc đi cùng nhau không.
2. Xác nhận tenant/space/flow và định nghĩa triển khai. Ghi identity đang xem cùng phạm vi quyền, không mở rộng quyền để lấy thêm cột.
3. Mở run chính xác rồi object liên quan. Ghi status, substatus, pha tải, timestamp quan sát và thời điểm metric được cập nhật nếu có.
4. Dùng hai mẫu tương thích để tính rate; nếu đổi run/epoch hoặc thiếu metric, ghi lý do chưa tính. Không cộng flow total với object total.
5. Đánh giá nguồn có tiến, đích đã phủ tới đâu và mẫu quan sát có quá cũ không. Phân biệt lỗi đồng hồ với dữ liệu thực sự chậm.
6. Ghép thông điệp với partition/correlation và lịch sử can thiệp đã được cung cấp. Kết luận nhóm lỗi, chưa vội kết luận nguyên nhân gốc.
7. Đối chiếu cùng mốc: tập khóa, trùng khóa, payload, tổng theo đơn vị và trường hợp số 0. Không dùng mẫu nhỏ chứng minh toàn bộ dữ liệu đúng.
8. Ghi PASS/HOLD/UNKNOWN cho từng cổng và owner. Chỉ người có thẩm quyền mới quyết định can thiệp; lệnh vận hành không nằm trong bài.

Bảng quyết định cho SYN_R17:

| Cổng | SYN_HEAD | SYN_ITEM | Kết luận cho bộ dữ liệu bắt buộc |
|---|---|---|---|
| Bằng chứng vận hành mới | Có object snapshot 02:10 | Có object snapshot 02:10, đang Retrying | Chưa đạt vì ITEM chưa ổn định |
| Độ mới <=120 giây | PASS: 50 giây | HOLD: 210 giây | HOLD |
| Đối chiếu payload cùng mốc | Chưa cung cấp ảnh HEAD | HOLD ở ảnh ITEM C30 | HOLD; thiếu ảnh HEAD cũng chưa đủ để PASS |
| Sản phẩm tiêu thụ và quyền người dùng cuối | Chưa kiểm chứng trong fixture | Chưa kiểm chứng trong fixture | UNKNOWN, chưa được công bố đã sẵn sàng |

Ngay cả khi ITEM bắt kịp và chuyển trạng thái khỏe, còn phải xử lý sai khác C30 và bổ sung những bằng chứng còn thiếu trước khi mở cổng chung. Đọc được monitor bằng tài khoản vận hành không chứng minh người dùng báo cáo được xem đúng dữ liệu theo phân quyền.

## Sản phẩm mẫu: hồ sơ quyết định cho SYN_R17

**Bối cảnh và đầu vào.** Nhóm báo cáo cần bộ HEAD+ITEM tại thời điểm quyết định 02:10 UTC. Dùng đúng hai mẫu 02:05–02:10, bảng trạng thái/mốc ở mục 3, ảnh ITEM tại C30 ở mục 4 và log tổng hợp ở mục 3.4. Không ghép ca độc lập trong bài tập vào run này và không tự tạo ảnh HEAD còn thiếu.

**Sản phẩm đầu ra.** Bộ hồ sơ gồm phiếu đo tại mục 2, bảng kết quả hai object ở mục 3, kết quả oracle và ba sai khác C30 ở mục 4, phiếu `SYN_INC_007` ở mục 5, bảng cổng tiêu thụ ở mục 6. Đây là chuỗi đầu-cuối: nhận yêu cầu → chuẩn hóa bằng chứng → tính toán → đối chiếu → giữ cổng và giao đúng owner → đặt điều kiện đánh giá lại. Tóm tắt để người tiếp nhận không cần suy diễn:

| Thành phần hồ sơ | Kết quả đã có | Quyết định / giới hạn |
|---|---|---|
| Định danh và phép đo | SYN_FIN / SYN_RF_FI / SYN_R17 / E17 / delta; cửa sổ 300 giây | Chỉ các counter tương thích của fixture được trừ |
| Công việc áp dụng | HEAD 4 và ITEM 12 operation/giây; tổng 16 | Không đổi đơn vị thành chứng từ/giây |
| Tồn cuối và xu hướng | HEAD 1.100, ITEM 3.200; tổng tồn tăng 1.300 | Không hứa thời gian bắt kịp khi input còn lớn hơn output |
| Độ mới theo mốc báo cáo | HEAD 50 giây; ITEM 210 giây, ngưỡng 120 | ITEM HOLD; HEAD mới chỉ đạt cổng độ mới, chưa đạt mọi cổng |
| Tính đúng tại C30 | ITEM thiếu 1 khóa, thừa 1 khóa, sai 1 payload dù 4 dòng và 130.000 VND | HOLD; phải điều tra cả mốc coverage đang được báo đã phủ |
| Phạm vi chưa kiểm | Ảnh HEAD cùng mốc; đường tiêu thụ và quyền cuối | UNKNOWN, không công bố bộ dữ liệu sẵn sàng |
| Chủ xử lý và hành động | Chủ luồng phối hợp chủ kết nối nguồn, chủ dữ liệu | Không retry tay; giữ bằng chứng được phép và đánh giá lại sau khắc phục |

### Vì sao chọn thiết kế này?

| Quyết định thiết kế | Lý do | Điều được ngăn ngừa |
|---|---|---|
| Gắn từng mẫu với run/object/pha/epoch và đơn vị | Counter chỉ có ý nghĩa trong một vòng đời đã xác nhận | Rate âm giả sau reset; trộn operation với số dòng |
| Tách cổng độ mới khỏi cổng tính đúng | Coverage trong fixture là tiến độ được báo cáo; C30 có thể còn sai | Tin mốc mới hoặc throughput cao thay cho đối chiếu |
| Giữ khóa đủ company và không loại dòng 0 | Hai company dùng cùng document; dòng 0 vẫn là một dòng nghiệp vụ | Gộp sai khóa, bỏ lọt thiếu/thừa mà tổng không đổi |
| Giữ một owner điều phối và tiêu chí retry trước can thiệp | Runtime đang tự retry, nguyên nhân gốc chưa xác định | Tạo tải chồng, làm mất lịch sử hoặc đổi trạng thái mà chưa sửa lỗi |

### Tiêu chí chấp nhận và nhánh ngoại lệ

Các quy tắc dưới đây là **quyết định của tình huống**, không phải cam kết tính năng SAP:

- **Given** hai mẫu cùng run/object/pha/epoch, đơn vị và ý nghĩa tích lũy đã xác nhận; **When** thời gian tăng, counter đầy đủ và không giảm; **Then** mới tính rate theo chênh lệch trong đúng cửa sổ. Không đủ tiền đề thì rate UNKNOWN, không nội suy.
- **Given** ITEM báo coverage C30; **When** so ảnh nguồn–đích cùng C30 vẫn thấy 1/1/1 sai khác; **Then** giữ HOLD dù count và tổng tiền khớp, ghi mốc báo cáo cần điều tra.
- **Given** runtime vẫn Retrying và điều kiện trước can thiệp chưa đạt; **When** lập phiếu xử lý; **Then** không yêu cầu retry tay, reset hoặc nạp mới, mà chuyển owner điều phối và bảo toàn bằng chứng.
- **Given** muốn mở bộ HEAD+ITEM; **When** một cổng bắt buộc còn lỗi hoặc thiếu bằng chứng; **Then** chưa mở chung. Chỉ xem xét lại khi cả hai object và đường tiêu thụ đạt phạm vi đã chốt.

**Ngoại lệ 1:** Nếu sau khắc phục ITEM có tuổi 40 giây nhưng ảnh C30 chưa được giải thích và HEAD chưa có đối chiếu, chỉ cập nhật cổng độ mới; không nâng toàn hồ sơ thành PASS. Bằng chứng mới không xóa lịch sử sai khác cũ.

**Ngoại lệ 2:** Nếu run đổi sang SYN_R18/E18, đóng chuỗi đo E17 và tạo baseline mới trước khi tính tiếp. Nếu không có quyền xem một metric, ghi UNKNOWN và nhờ đúng owner cung cấp bằng chứng phù hợp; không xin tài khoản mạnh hơn hoặc đưa log nhạy cảm ra ngoài.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi “flow xanh, dữ liệu đã đủ” từ dòng Active cũ | Trộn trạng thái danh sách với chi tiết object; bỏ sót ITEM Retrying | Ghi thời điểm quan sát, mở đúng run/object trong phạm vi quyền; ở fixture dòng 02:08 không đạt ngưỡng 60 giây lúc 02:10 |
| Trừ counter của SYN_R18 khỏi SYN_R17 hoặc lấy trị tuyệt đối | Reset vòng đời tạo số âm giả, trị tuyệt đối biến lỗi đo thành tốc độ lớn | Từ chối phép trừ; mở baseline cùng run/epoch và lấy mẫu tiếp theo tương thích |
| Cộng object total với partition total, hoặc gọi operation là chứng từ | Cộng hai cấp tổng hợp hay đổi sai grain khiến báo cáo tải sai | Ghi cấp đo/đơn vị; chỉ tổng hợp các object không chồng phạm vi, không cộng lại partition đã nằm trong object |
| Coi metric trống là 0, suy ra không còn tồn | Thiếu bằng chứng bị đổi thành kết luận chắc chắn | Ghi UNKNOWN, nguồn thiếu và owner; chỉ tính backlog khi offered/applied có hợp đồng chung |
| Dùng MAX thời gian của một dòng hoặc throughput dương để chứng minh freshness | Dòng mới có thể tới trước khoảng thiếu; input vẫn có thể lớn hơn output | Kiểm mốc bao phủ liên tục được báo cáo cùng nguồn, rồi kiểm độc lập khóa/payload tại cutoff |
| Bỏ dòng 0, chỉ đối chiếu count và tổng tiền | C30 vẫn có 4 dòng/130.000 VND nhưng thiếu/thừa khóa và sai cost center | Giữ dòng 0, đủ company trong khóa, kiểm tập khóa và payload cùng mốc |
| Retry tay khi runtime đang tự retry hoặc chưa sửa lỗi quyền/schema | Tạo tải chồng, che nguyên nhân và có thể thay runtime state | Giữ HOLD, một owner điều phối; chỉ đề xuất hành động đã hiểu tác động sau đủ cổng, không bấm thử |

## Bài thực hành

Bốn bài là các ca **độc lập**, không cộng vào SYN_R17. Chỉ tính trên giấy hoặc mảng trong bộ nhớ; không truy cập SAP, tải log thật hay phát lệnh vận hành.

### Bài 1. Lập phiếu đo và kiểm tra xu hướng

**Đầu vào:** Object tổng hợp SYN_X, run SYN_R20, pha delta, epoch E20; mọi counter là unique operation tích lũy cùng gốc. Lúc 03:00:00Z: offered=5500, applied=5000; lúc 03:02:00Z: offered=6500, applied=6200. Hai mẫu đầy đủ, cùng scope, không reset.

**Đầu ra:** Ghi cửa sổ, số operation vào/áp dụng, hai tốc độ, tồn đầu/cuối và mức tăng tồn mỗi giây. Kết luận tồn tăng hay giảm; nêu một điều vẫn chưa thể kết luận về tính đúng dữ liệu.

### Bài 2. Thiếu marker không phải là hết tồn

**Đầu vào:** Quy tắc ca riêng giữ ngưỡng tuổi quan sát <=60 giây và target age <=120 giây. Tại 04:00:00Z, object snapshot lấy lúc 03:59:00Z có trạng thái khỏe; source control marker=03:59:50Z. Target safe coverage chưa được cung cấp; một dòng đích có changed_at=03:59:58Z. Không có counter offered/applied tương thích.

**Đầu ra:** Lập bảng cho tuổi snapshot, tuổi marker nguồn, target age, gap và backlog, mỗi mục có giá trị hoặc UNKNOWN kèm lý do. Ra quyết định cổng tiêu thụ và liệt kê đúng hai loại bằng chứng cần bổ sung; không thay safe coverage bằng changed_at.

### Bài 3. Trùng khóa trước khi so payload

**Đầu vào:** Giữ nguyên SOURCE_AT_C30 và TARGET_AT_C30 ở mục 4; trong ca riêng này chỉ thêm vào target một bản sao giống hệt dòng company 1000 / document 900001 / item 002, amount=-20000, cc=CC_10. Không sửa các sai khác cũ. Mã `index` của oracle từ chối khóa lặp trước khi dựng xong Map.

**Đầu ra:** Tính raw count và tổng VND của target mới; nêu lỗi mà `index` phải báo và vì sao chưa được công bố các số so sánh tập khóa do lần chạy bị chặn. Đề xuất cách giữ bằng chứng để xử lý, không dùng DISTINCT hoặc tự bỏ một dòng để ép PASS.

### Bài 4. Thiết kế biên bản đánh giá lại

**Đầu vào:** Ca độc lập SYN_R21/E21 tại 05:00:00Z: snapshot hai object đều mới, trạng thái khỏe; HEAD/ITEM có tuổi coverage báo cáo 30/40 giây, marker nguồn hợp lệ; ảnh ITEM cùng cutoff mới đã đối chiếu đủ khóa/payload và không có sai khác. Chưa có ảnh HEAD cùng cutoff, chưa kiểm đường tiêu thụ và quyền người đọc. Chủ luồng đề nghị ghi “đã đủ dữ liệu cho toàn báo cáo”. Chưa có kiểm chứng SAP thật trong bài.

**Đầu ra:** Viết biên bản 6–10 dòng có scope/mốc, kết quả từng cổng, kết luận cho bộ HEAD+ITEM, owner và điều kiện đánh giá lại. Giải thích vì sao không thể dùng bằng chứng ITEM thay HEAD; thêm một nhánh khi lần quan sát tiếp theo đổi epoch.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Cửa sổ 120 giây; input=1000, applied=1200. Input rate=1000/120≈8,333 operation/giây; applied rate=10 operation/giây. Tồn đầu 500, cuối 300; tăng tồn=(300−500)/120≈−1,667 operation/giây, nghĩa là giảm 200 trong cửa sổ. Tốc độ tốt hơn input trong cửa sổ này, nhưng chưa chứng minh khóa/payload đúng hoặc sẽ giữ được tốc độ đó sau này.

**Bài 2.** Tuổi snapshot=60 giây, đạt điều kiện <=60 ở đúng biên; tuổi marker nguồn=10 giây. Target age và gap UNKNOWN vì thiếu safe coverage; backlog UNKNOWN vì không có hai sổ counter tương thích. Dòng changed_at mới không chứng minh mọi thay đổi cũ đã đến. Giữ HOLD cổng chung; cần (1) bằng chứng mốc đích bao phủ liên tục, cùng ngữ nghĩa/đồng hồ và counter phù hợp nếu muốn tính tồn; (2) ảnh hoặc kết quả đối chiếu nguồn–đích cùng cutoff cho các object bắt buộc cùng đường tiêu thụ. Không tự kết luận lỗi hệ thống chỉ từ phần còn thiếu.

**Bài 3.** Target có 5 dòng, tổng 130000−20000=110000 VND. `index` ném lỗi `duplicate business key`; lần kiểm đó dừng, không tạo báo cáo missing/extra/changed hoàn chỉnh từ Map chưa hợp lệ. Giữ raw, đánh dấu khóa lặp và hai bản sao cùng payload, liên kết với cutoff và owner điều tra cơ chế giao/áp dụng. Count/tổng đã lệch nhưng không thay thế việc xử lý lặp; không xóa dấu vết hay coi gộp bản sao trên giấy là đã sửa SAP. Ba sai khác gốc còn là dữ kiện phải xử lý, không trở thành đầu ra mới của lần oracle đã lỗi.

**Bài 4.** Một biên bản phù hợp có thể ghi:

```text
Scope: SYN_R21/E21; HEAD+ITEM; observed_at=05:00:00Z; SYNTHETIC
Operational evidence: current and healthy for both required objects
Reported coverage age: HEAD=30s; ITEM=40s; freshness gate PASS
Correctness: ITEM PASS at its stated cutoff; HEAD UNKNOWN, snapshot missing
Consumer path and end-reader permissions: UNKNOWN, not yet checked
Shared dataset decision: HOLD, not ready to certify the whole report
Owner: flow owner coordinates data owner and authorized report owner
Reopen: same-cutoff HEAD evidence plus consumer/permission verification
Epoch change: start a new measurement baseline; do not subtract across epochs
Runtime boundary: paper assessment only; no SAP execution or production PASS
```

HEAD và ITEM là hai tập bắt buộc khác grain, nên chứng cứ của một tập không chứng minh tập còn lại. Tuổi coverage đạt chỉ là một cổng; các phần UNKNOWN vẫn chặn công bố.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời trước khi mở đáp án; các câu phân biệt khái niệm dưới đây tách riêng khỏi bốn sản phẩm thực hành.

1. Tính tốc độ áp dụng, lượng tồn cuối và mức tăng tồn của từng object. Tại sao tổng 16 operation/giây không chứng minh bắt kịp?
2. Tính tuổi mốc nguồn, tuổi coverage đích và gap của hai object tại 02:10. Dòng Active lấy lúc 02:08 có đủ mới theo quy tắc bài không?
3. Nêu ba sai khác của cặp ảnh C30. Vì sao đối chiếu theo số dòng và tổng tiền bỏ sót cả ba?
4. Một mẫu mới ghi `run=SYN_R18, epoch=E18, object=SYN_ITEM, applied=120` lúc 02:11. Có được tính `(120 - 151600) / 60` không? Cần gì để mở chuỗi đo mới?
5. Một field metric bị trống do chưa lấy được bằng chứng. Có được coi backlog bằng 0 không?
6. Đề xuất owner và quyết định retry cho SYN_ITEM. Kể tên ba bằng chứng cần có trước khi xem xét mở cổng tiêu thụ.
7. Ca độc lập, không cộng vào SYN_R17: cùng một object/epoch, input không tăng trong 300 giây, applied không tăng, marker kiểm soát nguồn và safe coverage đích đều tới 02:09:50 lúc quan sát 02:10. Có phải zero throughput luôn là lỗi?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. HEAD: 4 operation/giây, tồn cuối 1.100, tăng 100 trong 300 giây. ITEM: 12 operation/giây, tồn cuối 3.200, tăng 1.200. Tổng input khoảng 20,333 operation/giây lớn hơn xử lý 16; tồn đang tăng, không phải bắt kịp.
2. HEAD: nguồn 20 giây, đích 50 giây, gap 30 giây. ITEM: nguồn 10 giây, đích 210 giây, gap 200 giây. Dòng Active cũ 120 giây, không đạt ngưỡng 60 giây của tình huống. Object snapshot mới hơn vẫn chưa đủ để khẳng định đúng dữ liệu.
3. Một khóa thiếu, một khóa thừa và một payload sai cost center. Dòng thiếu/thừa cùng bằng 0, còn cost center đổi không làm đổi amount. Hai tổng 130.000 VND và hai row count 4 che được cả ba sai khác.
4. Không. Khác run/epoch nên phép trừ không có ý nghĩa đo rate. Mở baseline mới với scope, đơn vị, ngữ nghĩa counter và thời gian rõ; cần mẫu tiếp theo cùng vòng đời để tính tốc độ.
5. Không. Ghi UNKNOWN, nêu metric thiếu và owner bổ sung. Không giả định không tồn dữ liệu, cũng không giả định có lỗi quyền nếu chưa có thông báo.
6. Chủ luồng điều phối người phụ trách kết nối nguồn và chủ dữ liệu. Không retry tay khi runtime còn retry và chưa đủ điều kiện tải. Cần bằng chứng runtime hiện hành, độ mới đạt ngưỡng, đối chiếu C30 sạch; sau đó còn đối chiếu HEAD và đường tiêu thụ/quyền cuối trước khi mở toàn bộ.
7. Không. Theo dữ kiện ca độc lập, không có input mới, nguồn và đích cùng tiến tới marker gần hiện tại; 0 operation/giây có thể là bình thường. Vẫn ghi độ mới 10 giây và giới hạn phạm vi bằng chứng, không gán ca này vào object ITEM đang lỗi của ví dụ chính.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ có đúng tenant/space/flow/run/object, pha tải và mốc quan sát; không gộp lỗi một object thành kết luận toàn flow.
- [ ] Đã phân biệt cấu hình triển khai với draft và xác nhận kiểu chạy delta liên tục hay theo lịch trước khi diễn giải trạng thái.
- [ ] Mỗi counter có cấp đo, đơn vị, ngữ nghĩa tích lũy và vòng đời rõ; không cộng object với partition đã nằm trong tổng.
- [ ] Hai mẫu dùng tính rate có thời gian dương, cùng scope/epoch, không null và không giảm; reset được mở baseline mới.
- [ ] Backlog chỉ được tính khi offered/applied cùng tập operation, gốc và quy tắc đếm; nếu không đủ thì ghi UNKNOWN.
- [ ] Tuổi quan sát, tuổi mốc nguồn, tuổi coverage đích và gap được tách riêng, cùng đồng hồ/múi giờ.
- [ ] Mốc coverage được ghi là tiến độ báo cáo cho tới khi kiểm chứng; không thay bằng MAX thời gian một dòng hoặc lần refresh UI.
- [ ] Đối chiếu dùng cùng cutoff, đủ khóa và payload, giữ dòng 0 và tách currency/đơn vị; count và tổng không được dùng làm bằng chứng duy nhất.
- [ ] Cổng tiêu thụ xét tất cả object bắt buộc và đường đọc/quyền cuối; phần thiếu bằng chứng giữ UNKNOWN/HOLD.
- [ ] Phiếu lỗi có owner, phạm vi và correlation được phép; chưa gán timeout thành nguyên nhân mạng hay field trống thành số 0.
- [ ] Trước đề xuất retry đã kiểm runtime đang làm gì, tác động trạng thái/tải và điều kiện thử hữu hạn; không retry tay song song để thử.
- [ ] Chỉ dùng bằng chứng được phép, không lộ secret/dữ liệu cá nhân; kết quả fixture được ghi rõ không phải đã chạy hoặc nghiệm thu SAP thật.

## Kết luận

Một kết luận vận hành có ích phải trả lời được **đúng run/object nào, trong cửa sổ nào, đo cái gì, mới tới đâu, sai khác gì, ai xử lý và điều kiện mở lại là gì**. Trạng thái cho biết hoạt động của runtime; throughput cho biết lượng công việc đã đi qua; coverage và đối chiếu mới giúp quyết định dữ liệu có thể phục vụ báo cáo hay chưa. Khi thiếu bằng chứng, giữ kết luận UNKNOWN hoặc HOLD là chính xác hơn một số 0 hoặc một nhãn xanh không được kiểm chứng.

## Tài liệu tham khảo

Các nguồn dưới đây thuộc tài liệu SAP chính thức trong kho `SAP-docs/sap-datasphere`, đã đối chiếu ngày **17/12/2026**. Kiểm tra lại khả năng hiển thị và hành vi theo release, connection, loại đích/space và quyền được cấp trước khi lập runbook thật; fixture không phải bản sao giao diện SAP.

- [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): tra đường dẫn monitor, phân biệt danh sách flow với run details và cách diễn giải trạng thái.
- [Understanding Replication Flow Metrics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/understanding-replication-flow-metrics-39c116d.md): tra metric ở cấp object/partition, operation delta và correlation ID; không đồng nhất operation với số dòng hiện tồn.
- [Understanding Statuses and Substatuses](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/understanding-statuses-and-substatuses-19cb5bd.md): tra ý nghĩa substatus kèm activity, phạm vi lỗi và thông điệp liên quan.
- [Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md): phân biệt pause/resume, stop và restart object cùng điều kiện kiểu chạy; dùng để đánh giá tác động, không phải yêu cầu thao tác.
- [Reviewing Task Logs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/reviewing-task-logs-399e52f.md): tra lịch sử tác vụ, cột bằng chứng và phạm vi metric có thể hiện; quyền quan sát không đồng nghĩa quyền can thiệp.
