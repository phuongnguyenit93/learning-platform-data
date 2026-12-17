# Thiết kế xử lý bản ghi thiếu dữ liệu chủ

> **Trọng tâm bài học:** Thiết kế phân luồng chứng từ thiếu dữ liệu chủ bằng khóa lookup, ngày hiệu lực và bằng chứng giải thích từng disposition. **Nguyên tắc cốt lõi:** Giữ nguyên raw, tách ACCEPT khỏi HOLD và chỉ thay kết quả của đúng dòng được bằng chứng mới bao phủ; master đã có hoặc tổng tiền khớp không tự chứng minh đích đã cập nhật hay báo cáo đầy đủ.

## Mục tiêu học tập

- Phân biệt thiếu mã, mã sai, master vắng, gap, overlap, thiếu thuộc tính và thiếu text bằng các fact cụ thể.
- Đặc tả grain, compound key, ngày tra, cardinality và nhánh lỗi của hợp đồng Transformation/DTP.
- Tính ACCEPT/HOLD cùng tiền riêng VND và USD-cent tại SRC0+MD0, SRC0+MD1 và SRC1+MD2.
- Kiểm chứng master đến muộn, sửa master và source correction có provenance mà không nhân đôi fact hoặc sửa tiền.
- Phát hiện mất dòng zero, sai namespace/ngày tra và lỗi bù trừ ngay cả khi tổng nhóm vẫn đúng.
- Bàn giao ứng viên projection có tiêu chí nghiệm thu, phần HOLD còn lại và ranh giới quyền/runtime chưa xác minh.

## 1. Bắt đầu từ quyết định xử lý dòng, không bắt đầu từ giá trị mặc định

Một batch chứng từ đi tới Transformation có đủ số tiền nhưng một số dòng không tra được đơn vị phụ trách từ trung tâm chi phí. Nhóm triển khai có thể để trống thuộc tính, điền một hằng số, dừng dòng hoặc giữ dòng để xử lý sau. Mỗi lựa chọn tạo ra một tập số liệu báo cáo khác nhau. Nếu chưa thống nhất câu hỏi nghiệp vụ và tiêu chí đủ bằng chứng, một lần tải không báo lỗi vẫn có thể đưa chi phí vào sai đơn vị hoặc làm biến mất khoản cần đối soát.

Trong module **SAP Data Analytics**, bài này tập trung vào **biến đổi và DTP**: thiết kế hợp đồng phân luồng, bằng chứng dòng lỗi và điều kiện xử lý lại khi thiếu dữ liệu chủ. Đầu ra là hồ sơ đủ để nối chứng từ nguồn, kết quả lookup, dòng được báo cáo nhìn thấy và dòng còn chờ. Bài không dạy lại cách lập toàn bộ danh mục master data hay thiết kế kiến trúc dữ liệu chủ.

SAP phân biệt Transformation, nơi ánh xạ và dẫn xuất trường đích, với DTP, nơi xác định dữ liệu được chuyển và cách chuyển. Sự phân biệt này giúp đặt hai câu hỏi riêng: lookup đã tạo kết quả gì cho một dòng, và cấu hình xử lý lỗi cho phép dòng nào đi tiếp trong lần chuyển đó. [SAP Learning: Creating Transformations and Data Transfer Processes](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/creating-transformations-and-data-transfer-processes_f772de2b-15ca-41ae-993d-da2e00e748b3)

**Ranh giới thực hành:** mọi mã hệ thống, chứng từ, snapshot, bằng chứng phê duyệt và kết quả trong bài đều được tạo riêng cho lab. Đoạn JavaScript chỉ xử lý object và mảng trong bộ nhớ; không có kết nối SAP, truy vấn bảng, tải, repair, activation, thay quyền hay publish. Các nhãn `ACCEPT`, `HOLD`, `LAB-*` là hợp đồng của bài, không phải mã trạng thái hoặc thông báo lỗi chuẩn SAP. PASS oracle không chứng nhận một Transformation, DTP hay tenant thật.

## 2. Phân loại thiếu dữ liệu chủ trước khi chọn nhánh

### 2.1. “Không tra được” có nhiều nguyên nhân

Một trường nguồn có giá trị không có nghĩa là khóa lookup đã đúng. Một giá trị mã hợp lệ cũng chưa chứng minh có đúng một phiên bản master tại ngày cần tra. Sau khi xác định được đúng bản ghi master, thuộc tính yêu cầu vẫn có thể rỗng. Cuối cùng, thiếu text để hiển thị không nhất thiết làm thiếu thuộc tính dùng tính toán.

| Hiện tượng | Câu hỏi kiểm chứng | Nhánh hợp lý trong hợp đồng lab |
|---|---|---|
| Mã bắt buộc là NULL hoặc chuỗi rỗng | Nguồn thực sự không có mã hay mapping đã làm mất? | `HOLD/MISSING_CODE`; không bịa mã |
| Mã sai định dạng | Có quy tắc chuẩn hóa được chấp thuận hay cần sửa nguồn? | `HOLD/INVALID_CODE`; giữ raw |
| Không có khóa compound tương ứng | Snapshot lookup có đúng nguồn, client, vùng kiểm soát và đủ phạm vi? | `HOLD/MISSING_MASTER` trong snapshot đã kê |
| Có khóa nhưng không có interval hợp lệ | Ngày tra có đúng không; có khoảng trống hiệu lực? | `HOLD/NO_VALID_INTERVAL` |
| Nhiều interval cùng khớp | Dữ liệu tham chiếu chồng lấn hay khóa lookup thiếu? | `HOLD/AMBIGUOUS_MASTER`; không chọn dòng đầu |
| Đúng một master nhưng thiếu department | Thuộc tính nghiệp vụ bắt buộc đã được cung cấp? | `HOLD/MISSING_ATTRIBUTE` |
| Có department, thiếu text tiếng Việt | Có cho phép dùng khóa làm nhãn hiển thị? | `ACCEPT/OK`, kèm `textState=KEY_ONLY` |
| Lookup không đọc được do quyền hoặc sự cố | Có bằng chứng thực về nội dung master hay chỉ lỗi truy cập? | Giữ `HOLD_EVIDENCE`; không kết luận master vắng |

Sáu lỗi đầu có dữ liệu mô tả trong fixture. Lỗi quyền/kết nối chỉ là cổng thiết kế; oracle không mô phỏng quyền SAP hoặc thử truy cập. Nếu không được phép nhìn dữ liệu tham chiếu, không tự đổi nhánh thành “không có master” vì điều đó là khẳng định vượt bằng chứng.

### 2.2. “Đến muộn” cần một cặp bằng chứng

Tại snapshot `MD0`, F03 và F04 cùng không tìm thấy khóa. Chưa thể gọi F03 là late-arriving chỉ vì người phân tích tin rằng mã đó đáng lẽ tồn tại. Khi `MD1` bổ sung đúng khóa của F03, có hiệu lực ở ngày chứng từ, và hồ sơ ghi đó là thông tin được cấp sau cut ban đầu, mới có căn cứ gọi trường hợp ấy là master đến muộn đối với lượt biến đổi trước. F04 vẫn chưa có căn cứ tương tự.

Không dùng thời gian nhận master làm ngày nghiệp vụ. Bản master nhận vào tháng bảy có thể có hiệu lực từ đầu năm nếu hồ sơ nguồn xác nhận. Ngược lại, nhận hôm nay không cho phép kéo dài interval để một chứng từ cũ tự nhiên trở nên hợp lệ. Ngày quan sát, hiệu lực nghiệp vụ và ngày tra là ba giá trị cần ghi riêng.

### 2.3. SID, text và thuộc tính không phải cùng một bằng chứng

Lỗi liên quan SID hoặc kiểm tra giá trị characteristic có thể xuất hiện ở bước khác với lookup thuộc tính. Một SID tồn tại không chứng minh department đã có giá trị hợp lệ; text hiển thị được cũng không chứng minh lookup đã dùng đúng namespace. Tài liệu SAP liệt kê các nhóm lỗi tại Transformation, khi cập nhật master/text, khi cập nhật DataStore Object và khi kiểm tra tham chiếu. Vì vậy hồ sơ phải ghi **bước kiểm tra** thay vì gán mọi lỗi cho một nguyên nhân chung. [SAP Help: Handling Data Records with Errors](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/42fbd598481e1a61e10000000a422035.html?locale=en-US)

Không suy từ bài này rằng mọi aDSO tự chặn mọi giá trị thiếu master, hoặc mọi cấu hình đều sinh cùng một lỗi. Điều đó còn phụ thuộc đối tượng, ràng buộc, release và runtime đã được kiểm chứng.

## 3. Chốt hợp đồng Transformation và DTP

### 3.1. Từ trường nguồn đến kết quả có thể giải thích

Hợp đồng tối thiểu của lookup gồm: trường khóa nguồn, biểu diễn mã, đối tượng tham chiếu, ngữ nghĩa thuộc tính, ngày tra, điều kiện duy nhất, chính sách thiếu và dữ liệu cần lưu để đối chiếu. Thiếu một thành phần có thể làm một lookup đúng về kỹ thuật trả lời sai câu hỏi.

Trong SAP, rule lookup InfoObject có thể dẫn xuất thuộc tính từ master data; thuộc tính phụ thuộc thời gian cần ngữ cảnh ngày đọc. Với lookup aDSO, khóa phải được ánh xạ và dữ liệu tham chiếu cần đủ tính duy nhất; tài liệu cũng mô tả lựa chọn lỗi hoặc hằng số khi đọc thất bại cho loại lookup đó. Không áp hành vi của lookup aDSO sang mọi rule InfoObject hoặc mọi runtime. [SAP Learning: Using Transformation Rules](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-transformation-rules_d36d3738-909a-467d-b726-ab3d85a1edaf)

Hằng số là một lựa chọn có ngữ nghĩa cần duyệt, không phải cách mặc định “chữa” dữ liệu. Nếu báo cáo được phép có nhóm chờ, phải định nghĩa mã kỹ thuật riêng, trạng thái chất lượng, cách loại khỏi chỉ tiêu cần đủ department và điều kiện sửa lại. Một chuỗi trống hoặc nhãn `Unknown` đơn lẻ không giữ đủ phân biệt giữa chưa có mã, chưa có master và chưa có text.

### 3.2. Quyết định của lab MD-ROUTE-v1

| Thành phần | Hợp đồng đã chọn | Lý do kiểm chứng |
|---|---|---|
| Grain nguồn | Một dòng chứng từ tại một revision được cấp | Không nhân dòng khi có nhiều master |
| K giao dịch | `[source,client,company,year,document,item]` | Giữ nguồn và công ty riêng dù số chứng từ trùng |
| K master | `[source,client,area,cc]` | `cc=000010` không có ý nghĩa toàn cục |
| Ngày tra | `postingDay` của từng dòng | Không phụ thuộc ngày chạy lại |
| Interval | Hai cận đều bao gồm; đúng một dòng khớp | Kiểm được ngày 30-06 và 01-07 |
| Thuộc tính cần có | `dept` đúng một giá trị không rỗng | Là chiều bắt buộc của báo cáo chi phí |
| Text | Thiếu vi được dùng khóa làm nhãn, có cờ riêng | Text không quyết định tiền hoặc department |
| Dòng không đủ điều kiện | Giữ trong ledger `HOLD`, không vào `accepted` | Vẫn giải trình được tiền nguồn |
| Số tiền | `minor` nguyên an toàn, có dấu; VND và USD riêng | Không cộng khác tiền tệ hoặc bỏ zero |
| Lượt đánh giá | Đóng băng facts, master snapshot, rule version | Chạy lại có thể tái lập |
| Chuyển từ HOLD sang ACCEPT | Thay disposition của cùng id/revision sau bằng chứng mới | Không append một giao dịch thứ hai |

K chứa year là chuỗi, không tự suy fiscal year từ năm dương lịch. Fixture đã cấp `year=2026` và ngày tháng; ngoài lab phải có hợp đồng lịch tài chính thực. `minor` chỉ là đơn vị số nguyên của bài, không được gọi là kiểu cột hay thang tiền SAP đã xác minh.

### 3.3. Dừng toàn bộ hay cho phần hợp lệ đi tiếp?

Có hai loại quyết định khác nhau. Một là chính sách nghiệp vụ cho phép công bố dữ liệu chưa đủ theo department hay chưa. Hai là lựa chọn xử lý lỗi kỹ thuật mà DTP thật hỗ trợ. Có thể cho phép xử lý phần hợp lệ để giảm chậm trễ nhưng vẫn giữ báo cáo ở HOLD completeness. Có thể cần dừng cả batch nếu chỉ tiêu yêu cầu toàn bộ cùng cut. Không dùng số lỗi ít hơn một ngưỡng làm chứng minh tác động tiền là nhỏ.

Các tùy chọn DTP xử lý lỗi khác nhau ở việc tiếp tục phần hợp lệ, giữ record và đánh trạng thái. Cần đối chiếu đúng tài liệu release. Bài dùng ledger logic để phân hoạch rõ, không khẳng định ledger này là cấu trúc vật lý của DTIS hoặc tùy chọn mặc định trên hệ thống. [SAP Help: Options for Error Handling, phạm vi tài liệu 2021.00](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/ff7b7fa599914d1db40804eaedb86084.html?version=2021.00)

Nếu đích thật chỉ có một trường department mà không có nơi giữ trạng thái chờ và lineage, không thể chép nguyên mô hình lab vào đích ấy. Cần hồ sơ thiết kế phù hợp và kiểm chứng riêng. Bài chỉ chọn cách biểu diễn logic để làm lộ các quyết định.

Sơ đồ là hợp đồng quyết định của fixture, không phải các bước chạy DTP. Nhánh thiếu quyền hoặc thiếu phạm vi evidence dừng trước khi suy diễn nội dung master; nhánh HOLD theo dữ liệu vẫn giữ một dòng ledger để đối soát.

```mermaid
flowchart TD
    A["Raw fact, K và revision"] --> B["Kiểm context và evidence được phép"]
    B -->|"Thiếu hoặc không đủ phạm vi"| C["HOLD_EVIDENCE: chưa kết luận master vắng"]
    B -->|"Đủ theo giả định lab"| D["Kiểm cc và tuple source/client/area"]
    D -->|"NULL hoặc sai định dạng"| E["HOLD: MISSING_CODE hoặc INVALID_CODE"]
    D -->|"Mã hợp lệ"| F["Tìm K master và interval tại postingDay"]
    F -->|"Không có K hoặc không phủ ngày"| G["HOLD: MISSING_MASTER hoặc NO_VALID_INTERVAL"]
    F -->|"Nhiều interval khớp"| H["HOLD: AMBIGUOUS_MASTER"]
    F -->|"Đúng một interval"| I["Kiểm department bắt buộc"]
    I -->|"Thiếu department"| J["HOLD: MISSING_ATTRIBUTE"]
    I -->|"Có department"| K["ACCEPT, masterRef và textState"]
    E --> L["Ledger một disposition cho mỗi fact"]
    G --> L
    H --> L
    J --> L
    K --> L
    L --> M["So từng K/payload, nhóm và ACCEPT cộng HOLD"]
    M --> N["Hồ sơ: PASS logic, HOLD toàn nguồn còn thiếu"]
```

Ở node ACCEPT, thiếu text vi chỉ đổi `textState=KEY_ONLY` theo chính sách đã chọn; không tự chuyển sang HOLD. Một bằng chứng mới tạo ứng viên evaluation ở cut khác, không đi theo mũi tên ngầm sửa raw hoặc cập nhật hệ thống thật.

## 4. Bằng chứng để xử lý lại mà không thay lịch sử tùy ý

### 4.1. Một dòng lỗi cần giữ gì?

| Artifact logic | Tối thiểu cần có | Không thay thế được |
|---|---|---|
| Raw fact | K, revision, payload gốc, nguồn/cut | Bản hiển thị đã trim hoặc sửa mã |
| Lookup context | K master, ngày tra, snapshot/rule | Câu “master hiện đã có” |
| Disposition | ACCEPT/HOLD, reason, master ref nếu có | Màu request |
| Target projection | K/payload/dept, nguồn gốc derivation | Chỉ tổng tiền |
| Hồ sơ thay đổi | Cái gì đổi, evidence, phạm vi được phép | Token hay tên người không xác minh |
| Reprocessing decision | Tập dòng được đánh giá lại, cut mới, so trước/sau | Giao lại toàn bộ mà không biết đã ghi gì |

DTIS là persistence cho xử lý lỗi trong BW/4HANA theo tài liệu SAP. Sự tồn tại của cơ chế này không tự chứng minh retention đáp ứng mọi yêu cầu audit hoặc mọi record gốc đều được giữ ở đó. Cần ghi rõ artifact nào thực sự còn đọc được theo quyền và vòng đời đã duyệt; không truy vấn bảng vật lý được sinh tự động như một giao diện tích hợp. [SAP Help: Data Transfer Intermediate Storage](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/42fa1acfcf2c1aa2e10000000a422035.html)

### 4.2. Ba loại thay đổi phải có nhánh riêng

**Master đến sau:** facts không đổi; chọn snapshot master mới có evidence, đánh giá lại những dòng liên quan và giữ cut ban đầu để giải thích vì sao trước đó HOLD. F03 minh họa nhánh này.

**Chỉnh master sai:** phải nêu chính xác thuộc tính hoặc interval thay đổi, phiên bản nào thay thế và tập fact bị ảnh hưởng. F05, F09 và F10 minh họa ba vấn đề khác nhau: thiếu department, khoảng trống hiệu lực và khoảng chồng. Một nhãn “refresh master” che mất ý nghĩa sửa.

**Sửa payload nguồn:** giữ cả revision gốc và revision mới, K không đổi nếu đó là sửa data field được phép. F06 có khoảng trắng đầu mã. Không tự trim tất cả mã vì trường hợp này sửa được. Trong fixture chỉ F06 được cấp artifact cho phép sửa đúng trường `cc`, giữ mọi trường tiền và định danh khác.

Hồ sơ đã có master mới không tự cho phép chạy Error DTP hoặc thay source. Quyền thực thi là cổng riêng. Trong bài, `approved=true` chỉ kiểm quy tắc object giả lập; không phải giấy phép thao tác SAP thật.

### 4.3. Fact đã dẫn xuất thuộc tính không tự cập nhật vì master thay đổi

Nếu department được dẫn xuất rồi lưu trong dữ liệu giao dịch, thêm master không mặc nhiên viết lại department đã lưu. Một lookup động ở lớp báo cáo và một Transformation dẫn xuất lúc tải có vòng đời khác nhau. Phải nói rõ đang kiểm trường đã vật chất hóa hay thuộc tính đọc theo ngữ cảnh truy vấn. Trong lab, mỗi lượt `evaluate` tạo một **ứng viên projection mới**; việc chọn projection nào thành hiện hành được mô tả trong biên bản, không có tự động ghi lại SAP.

Thay định nghĩa hoặc nội dung master cũng có ảnh hưởng khác nhau. Tài liệu SAP phân biệt thay giá trị characteristic với thay cấu trúc characteristic và lưu ý dữ liệu mới phải được cấp phù hợp khi thêm trường. Bài không sao chép các bước thay cấu trúc hoặc xóa dữ liệu; chỉ dùng nguyên tắc rằng “đã thêm field” khác với “field đã được điền đúng”. [SAP Learning: Implement Changes to Master Data](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/implement-changes-to-master-data_a2d99ba5-2ae8-462b-8529-c791aa587463)

## 5. Fixture: từ chứng từ sang phân luồng tại ba cut

### 5.1. Phạm vi và biểu diễn

Case `MD-ROUTE-v1` có snapshot nguồn `SRC0`, 14 fact và hai nguồn tổng hợp `S4A`, `S4B`. Client đều là `100`. Công ty `1000`, `2000`; area `A100`, `A200`. Các literal viết dưới đây là toàn bộ dữ liệu bài, không rút từ một hệ thống thật. Ngày dùng tám chữ số `YYYYMMDD`; các mã còn lại giữ nguyên chuỗi.

`MD0` là master snapshot tại lượt đầu. `MD1` có thêm một phiên bản master nhận muộn. `MD2` chứa ba điều chỉnh master có evidence giả lập được cấp riêng. Tất cả lượt giữ cùng scope nguồn. Không đổi ngày chứng từ để làm lookup dễ đạt.

Trong bảng fact, dấu `NULL` nghĩa giá trị null, không phải chuỗi "NULL". Ô cc của F06 là literal có đúng **một khoảng trắng đầu**: `" 000010"`. F05 và F13 có amount zero hợp lệ; thiếu thuộc tính của F05 vẫn cần xử lý dù số tiền là zero.

| id | source | company | area | document | item | postingDay | cc raw | currency | minor |
|---|---|---|---|---|---|---|---|---|---:|
| F01 | S4A | 1000 | A100 | 8101 | 001 | 20260630 | 000010 | VND | 100000 |
| F02 | S4A | 1000 | A100 | 8101 | 002 | 20260701 | 000010 | VND | -20000 |
| F03 | S4A | 1000 | A100 | 8102 | 001 | 20260701 | 000020 | VND | 30000 |
| F04 | S4A | 1000 | A100 | 8103 | 001 | 20260701 | 000030 | VND | 40000 |
| F05 | S4A | 1000 | A100 | 8104 | 001 | 20260701 | 000040 | VND | 0 |
| F06 | S4A | 1000 | A100 | 8105 | 001 | 20260701 | `" 000010"` | VND | 5000 |
| F07 | S4A | 2000 | A200 | 8101 | 001 | 20260701 | 000010 | VND | 25000 |
| F08 | S4B | 1000 | A100 | 8101 | 001 | 20260701 | 000010 | USD | 10000 |
| F09 | S4A | 1000 | A100 | 8106 | 001 | 20260701 | 000050 | USD | -1500 |
| F10 | S4A | 1000 | A100 | 8107 | 001 | 20260701 | 000060 | VND | 6000 |
| F11 | S4A | 1000 | A100 | 8108 | 001 | 20260701 | 000070 | VND | 7000 |
| F12 | S4A | 1000 | A100 | 8109 | 001 | 20260701 | NULL | VND | 8000 |
| F13 | S4A | 1000 | A100 | 8110 | 001 | 20260701 | 000080 | USD | 0 |
| F14 | S4A | 1000 | A100 | 8111 | 001 | 20260630 | 000010 | VND | 5000 |

Mọi fact có `client="100"`, `year="2026"`, `rev=1`. `id` chỉ là nhãn bài; K giao dịch không dùng id. Đặc biệt F01/F07/F08 cùng document và item nhưng khác company hoặc source nên vẫn là ba K khác nhau. F01/F02 cần item để không bị gộp.

### 5.2. Snapshot master MD0

Text vi trong bảng là thông tin hiển thị; chuỗi `NULL` được hiểu là null. Không có text table riêng trong oracle vì bài chỉ cần chứng minh thiếu text không đồng nghĩa thiếu thuộc tính. Mỗi text gắn cùng master ref; không mô phỏng toàn bộ quy tắc ngôn ngữ SAP.

| ref | source | client | area | cc | from | to | dept | textVi |
|---|---|---|---|---|---|---|---|---|
| M01 | S4A | 100 | A100 | 000010 | 20260101 | 20260630 | D_OLD | Đơn vị cũ |
| M02 | S4A | 100 | A100 | 000010 | 20260701 | 20261231 | D_NEW | Đơn vị mới |
| M03 | S4A | 100 | A200 | 000010 | 20260101 | 20261231 | D_BRANCH | Chi nhánh |
| M04 | S4B | 100 | A100 | 000010 | 20260101 | 20261231 | D_EXT | Nguồn ngoài |
| M05 | S4A | 100 | A100 | 000040 | 20260101 | 20261231 | NULL | Chờ thuộc tính |
| M06 | S4A | 100 | A100 | 000050 | 20260101 | 20260630 | D_SERVICE | Dịch vụ |
| M07 | S4A | 100 | A100 | 000050 | 20260801 | 20261231 | D_SERVICE | Dịch vụ |
| M08 | S4A | 100 | A100 | 000060 | 20260101 | 20261231 | D_OPS | Vận hành |
| M09 | S4A | 100 | A100 | 000060 | 20260701 | 20260930 | D_PROJECT | Dự án |
| M10 | S4A | 100 | A100 | 000070 | 20260101 | 20261231 | D_RESEARCH | NULL |
| M11 | S4A | 100 | A100 | 000080 | 20260101 | 20261231 | D_ZERO | Nhóm zero |

`MD0` có 11 version row của 8 K master. M01/M02 là hai interval nối tiếp hợp lệ, M06/M07 tạo gap, M08/M09 chồng ở ngày 01-07. Oracle giữ lỗi dữ liệu chồng để phân luồng các fact bị ảnh hưởng; không tự chọn ref lớn nhất hoặc mới nhận nhất.

### 5.3. Hai snapshot sau và hồ sơ sửa nguồn

`MD1` giữ nguyên toàn bộ MD0 và thêm đúng một dòng:

| ref | source | client | area | cc | from | to | dept | textVi |
|---|---|---|---|---|---|---|---|---|
| M12 | S4A | 100 | A100 | 000020 | 20260101 | 20261231 | D_LAB | Phòng thí nghiệm |

MD1 có 12 version row/9 K. Artifact `LAB-LATE-020` nói M12 được cấp sau lượt MD0 và đúng hiệu lực đã kê. Đây là bằng chứng giả lập của nhánh late F03, không áp cho F04.

`MD2` giữ các dòng MD1 trừ đúng ba thay đổi đã kê dưới đây; những ref khác không thay. Không diễn giải bảng như thao tác UPDATE/DELETE SAP.

| Artifact giả lập | Ref | Trước | Sau | Dòng fact cần đánh giá lại |
|---|---|---|---|---|
| LAB-ATTR-040 | M05 | dept=NULL | dept=D_SUPPORT | F05 |
| LAB-INT-050 | M06 | to=20260630 | to=20260731 | F09 |
| LAB-OVERLAP-060 | M09 | Có interval chồng M08 | Không còn trong MD2; evidence thu hồi version sai | F10 |

MD2 có 11 version row/9 K. Không thêm `000030`; không cấp cc cho F12. F04 và F12 tiếp tục HOLD. `MD2` không có nội dung mới làm F01, F02, F07, F08, F11, F13 hoặc F14 đổi department.

Artifact nguồn `LAB-SRC-006` cho phép revision mới **chỉ F06**, sửa `cc` từ `" 000010"` thành `"000010"`; `rev:1→2`. K, ngày, area, currency và minor giữ nguyên. Không cho phép sửa amount, currency, F12 hoặc trim hàng loạt. Snapshot nguồn sau sửa gọi là `SRC1`; 14 fact vẫn đủ, với revision hiện hành duy nhất cho mỗi id/K. Raw SRC0 phải còn trong phạm vi lưu được phép để chứng minh sửa gì.

## 6. Tính kết quả độc lập trước khi xem oracle

### 6.1. Bảng disposition theo từng dòng

`OK/TEXT` nghĩa ACCEPT và `textState=TEXT`; `OK/KEY_ONLY` cũng ACCEPT nhưng chỉ có khóa làm nhãn. Với HOLD, cột ghi reason. Ký hiệu `M01` là ref dùng lookup, không phải ID SAP.

| id | SRC0 + MD0 | SRC0 + MD1 | SRC1 + MD2 |
|---|---|---|---|
| F01 | OK/TEXT, D_OLD, M01 | OK/TEXT, D_OLD, M01 | OK/TEXT, D_OLD, M01 |
| F02 | OK/TEXT, D_NEW, M02 | OK/TEXT, D_NEW, M02 | OK/TEXT, D_NEW, M02 |
| F03 | MISSING_MASTER | OK/TEXT, D_LAB, M12 | OK/TEXT, D_LAB, M12 |
| F04 | MISSING_MASTER | MISSING_MASTER | MISSING_MASTER |
| F05 | MISSING_ATTRIBUTE, M05 | MISSING_ATTRIBUTE, M05 | OK/TEXT, D_SUPPORT, M05 |
| F06 | INVALID_CODE | INVALID_CODE | OK/TEXT, D_NEW, M02; rev2 |
| F07 | OK/TEXT, D_BRANCH, M03 | OK/TEXT, D_BRANCH, M03 | OK/TEXT, D_BRANCH, M03 |
| F08 | OK/TEXT, D_EXT, M04 | OK/TEXT, D_EXT, M04 | OK/TEXT, D_EXT, M04 |
| F09 | NO_VALID_INTERVAL | NO_VALID_INTERVAL | OK/TEXT, D_SERVICE, M06 |
| F10 | AMBIGUOUS_MASTER | AMBIGUOUS_MASTER | OK/TEXT, D_OPS, M08 |
| F11 | OK/KEY_ONLY, D_RESEARCH, M10 | OK/KEY_ONLY, D_RESEARCH, M10 | OK/KEY_ONLY, D_RESEARCH, M10 |
| F12 | MISSING_CODE | MISSING_CODE | MISSING_CODE |
| F13 | OK/TEXT, D_ZERO, M11 | OK/TEXT, D_ZERO, M11 | OK/TEXT, D_ZERO, M11 |
| F14 | OK/TEXT, D_OLD, M01 | OK/TEXT, D_OLD, M01 | OK/TEXT, D_OLD, M01 |

F01 và F14 tra M01 vì postingDay là 30-06. F02 tra M02 vì là 01-07. Nếu dùng cùng ngày chạy hiện tại cho cả ba, tiền toàn tập không đổi nhưng F01/F14 bị chuyển đơn vị. Đây là sai dữ liệu dẫn xuất, không phải khác nhãn hiển thị.

### 6.2. Số dòng và tiền theo nhánh

| Lượt | ACCEPT rows | VND ACCEPT | USD-cent ACCEPT | HOLD rows | VND HOLD | USD-cent HOLD |
|---|---:|---:|---:|---:|---:|---:|
| SRC0+MD0 | 7 | 117000 | 10000 | 7 | 89000 | -1500 |
| SRC0+MD1 | 8 | 147000 | 10000 | 6 | 59000 | -1500 |
| SRC1+MD2 | 12 | 158000 | 8500 | 2 | 48000 | 0 |

Nguồn luôn có 14 dòng, VND **206000**, USD **8500 cent**. Có 11 dòng VND và 3 dòng USD. `10000-1500+0=8500` cent tương ứng 85,00 USD theo quy ước lab. Không tạo tổng `206000+8500` vì khác đơn vị.

VND nguồn: `100000-20000+30000+40000+0+5000+25000+6000+7000+8000+5000=206000`.

Tại MD0, VND ACCEPT là `100000-20000+25000+7000+5000=117000`. Các khoản HOLD VND là `30000+40000+0+5000+6000+8000=89000`. Thiếu F05 zero làm dòng HOLD giảm nhưng hai tổng tiền không đổi; vì vậy phải kiểm cả tập id/K và count.

MD1 chỉ thêm F03=30000 vào ACCEPT. MD2/SRC1 chuyển thêm F05=0, F06=5000, F09=-1500 USD-cent và F10=6000. Chuyển một khoản âm từ HOLD sang ACCEPT làm USD ACCEPT **giảm** từ10000 xuống8500 trong khi dữ liệu đầy đủ hơn. Không dùng “tiền tăng” làm thước đo chung của khôi phục thành công.

### 6.3. Nhóm báo cáo sau cùng

Nhóm cuối là `[source,company,currency,dept]`. Giữ source để F08 không hòa vào dữ liệu S4A. Tập ACCEPT cuối có 12 dòng và 10 nhóm dưới đây; đếm ô nhóm không thay số fact.

| source | company | currency | dept | count | sumMinor |
|---|---|---|---|---:|---:|
| S4A | 1000 | VND | D_OLD | 2 | 105000 |
| S4A | 1000 | VND | D_NEW | 2 | -15000 |
| S4A | 1000 | VND | D_LAB | 1 | 30000 |
| S4A | 1000 | VND | D_SUPPORT | 1 | 0 |
| S4A | 1000 | VND | D_OPS | 1 | 6000 |
| S4A | 1000 | VND | D_RESEARCH | 1 | 7000 |
| S4A | 2000 | VND | D_BRANCH | 1 | 25000 |
| S4B | 1000 | USD | D_EXT | 1 | 10000 |
| S4A | 1000 | USD | D_SERVICE | 1 | -1500 |
| S4A | 1000 | USD | D_ZERO | 1 | 0 |

Có **10 nhóm**: nhóm D_ZERO có một fact zero và vẫn tồn tại. Đây là kiểm soát hữu ích để phản bác việc bỏ nhóm có tổng bằng0. D_SUPPORT và D_ZERO khác currency và khác ngữ nghĩa; không gộp chúng thành một nhóm zero.

Kết luận chất lượng cuối vẫn chưa phải “đã đủ báo cáo toàn nguồn”: F04=40000VND và F12=8000VND còn HOLD. Dù mọi dòng trong ACCEPT hợp lệ theo lab, báo cáo chỉ có158000/206000VND và phải công khai phần48000 còn chờ nếu người nhận được phép xem. Không có tỷ lệ chung gộp VND và USD; nếu tính phần thiếu theo VND thì `48000/206000≈23,30%`, với mẫu số có dấu được định nghĩa riêng cho fixture.

## 7. Oracle độc lập theo dòng, chỉ chạy trong bộ nhớ

### 7.1. Đọc mã như một hợp đồng có giới hạn

Đầu vào `source.rows` là literal fact; `master.rows` là literal tham chiếu. Bảng kỳ vọng `RAW_EXPECTED` và `E0/E1/E2` được ghi riêng, không lấy từ kết quả hàm `evaluate`. Các kiểm soát tiền và nhóm cũng là literal độc lập. Vì vậy cùng một lỗi ở hàm lookup không đồng thời tự tạo ra đáp án chuẩn tương ứng.

Guard schema phân biệt mã chuỗi sai định dạng cần HOLD với object sai kiểu phải từ chối batch lab. Mảng snapshot có hole hoặc key bị mất không được nhận như một tập “đủ”. Khoảng chồng hiệu lực được giữ làm lỗi dữ liệu cục bộ để routing F10, còn interval có cận đảo hay duplicate ref làm hồ sơ master không hợp lệ. Đây là lựa chọn đã kê của oracle, không phải mô tả cách mọi DTP phân loại lỗi.

Hàm sửa nguồn chỉ nhận đúng artifact giả lập, bản trước trùng raw, và đúng một thay đổi `cc` cùng tăng revision. Mã cố ý không cho sửa amount để ép tổng. Việc đó minh họa provenance và phạm vi sửa, không cung cấp hay kiểm chứng một cơ chế cấp quyền SAP.

```javascript
"use strict";
// MD-ROUTE-v1: inert objects only; no files, network, SAP or persistence.
let checks = 0;
const copy = x => structuredClone(x);
function canon(x) {
  if (Array.isArray(x)) return "[" + x.map(canon).join(",") + "]";
  if (x && typeof x === "object") return "{" + Object.keys(x).sort()
    .map(k => JSON.stringify(k) + ":" + canon(x[k])).join(",") + "}";
  return JSON.stringify(x);
}
function need(ok, code) { if (!ok) throw new Error(code); }
function test(ok, label) { checks++; need(ok, "ASSERT:" + label); }
const eq = (a,b) => canon(a) === canon(b);
const dense = a => Array.isArray(a) &&
  Array.from({length:a.length},(_,i)=>i)
    .every(i=>Object.prototype.hasOwnProperty.call(a,i));
function shape(o, keys) {
  return !!o && !Array.isArray(o) && typeof o === "object" &&
    eq(Object.keys(o).sort(), [...keys].sort());
}
const nonempty = x => typeof x === "string" && x.length > 0;
function day(x) {
  if (typeof x !== "string" || !/^2026[0-9]{4}$/.test(x)) return false;
  const s = x.slice(0,4)+"-"+x.slice(4,6)+"-"+x.slice(6,8);
  const d = new Date(s+"T00:00:00Z");
  return Number.isFinite(d.getTime()) && d.toISOString().slice(0,10)===s;
}
const FK = ["id","rev","source","client","company","area","year",
  "document","item","postingDay","cc","currency","minor"];
const MK = ["ref","source","client","area","cc","from","to","dept","textVi"];
const fact = t => Object.fromEntries(FK.map((k,i)=>[k,t[i]]));
const masterRow = t => Object.fromEntries(MK.map((k,i)=>[k,t[i]]));
const txKey = f => JSON.stringify([f.source,f.client,f.company,
  f.year,f.document,f.item]);
const mdKey = x => JSON.stringify([x.source,x.client,x.area,x.cc]);
function validFact(f) {
  need(shape(f,FK) && typeof f.id==="string" && /^F[0-9]{2}$/.test(f.id) &&
    Number.isSafeInteger(f.rev) && f.rev>0 &&
    typeof f.source==="string" && ["S4A","S4B"].includes(f.source) &&
    typeof f.client==="string" && f.client==="100" &&
    typeof f.company==="string" && /^(1000|2000)$/.test(f.company) &&
    typeof f.area==="string" && /^(A100|A200)$/.test(f.area) &&
    typeof f.year==="string" && f.year==="2026" &&
    typeof f.document==="string" && /^[0-9]{4}$/.test(f.document) &&
    typeof f.item==="string" && /^[0-9]{3}$/.test(f.item) &&
    day(f.postingDay) && (f.cc===null || typeof f.cc==="string") &&
    typeof f.currency==="string" && ["VND","USD"].includes(f.currency) &&
    Number.isSafeInteger(f.minor),"FACT_SCHEMA");
}
function validMaster(m) {
  need(shape(m,MK) && typeof m.ref==="string" && /^M[0-9]{2}$/.test(m.ref) &&
    ["S4A","S4B"].includes(m.source) && typeof m.source==="string" &&
    m.client==="100" && typeof m.client==="string" &&
    ["A100","A200"].includes(m.area) && typeof m.area==="string" &&
    typeof m.cc==="string" && /^[0-9]{6}$/.test(m.cc) &&
    day(m.from) && day(m.to) && m.from<=m.to &&
    (m.dept===null || (typeof m.dept==="string" && /^D_[A-Z]+$/.test(m.dept))) &&
    (m.textVi===null || nonempty(m.textVi)),"MASTER_SCHEMA");
}
const S0 = {id:"SRC0",complete:true,rows:[
 ["F01",1,"S4A","100","1000","A100","2026","8101","001","20260630","000010","VND",100000],
 ["F02",1,"S4A","100","1000","A100","2026","8101","002","20260701","000010","VND",-20000],
 ["F03",1,"S4A","100","1000","A100","2026","8102","001","20260701","000020","VND",30000],
 ["F04",1,"S4A","100","1000","A100","2026","8103","001","20260701","000030","VND",40000],
 ["F05",1,"S4A","100","1000","A100","2026","8104","001","20260701","000040","VND",0],
 ["F06",1,"S4A","100","1000","A100","2026","8105","001","20260701"," 000010","VND",5000],
 ["F07",1,"S4A","100","2000","A200","2026","8101","001","20260701","000010","VND",25000],
 ["F08",1,"S4B","100","1000","A100","2026","8101","001","20260701","000010","USD",10000],
 ["F09",1,"S4A","100","1000","A100","2026","8106","001","20260701","000050","USD",-1500],
 ["F10",1,"S4A","100","1000","A100","2026","8107","001","20260701","000060","VND",6000],
 ["F11",1,"S4A","100","1000","A100","2026","8108","001","20260701","000070","VND",7000],
 ["F12",1,"S4A","100","1000","A100","2026","8109","001","20260701",null,"VND",8000],
 ["F13",1,"S4A","100","1000","A100","2026","8110","001","20260701","000080","USD",0],
 ["F14",1,"S4A","100","1000","A100","2026","8111","001","20260630","000010","VND",5000]
].map(fact)};
const M0 = {id:"MD0",complete:true,rows:[
 ["M01","S4A","100","A100","000010","20260101","20260630","D_OLD","Đơn vị cũ"],
 ["M02","S4A","100","A100","000010","20260701","20261231","D_NEW","Đơn vị mới"],
 ["M03","S4A","100","A200","000010","20260101","20261231","D_BRANCH","Chi nhánh"],
 ["M04","S4B","100","A100","000010","20260101","20261231","D_EXT","Nguồn ngoài"],
 ["M05","S4A","100","A100","000040","20260101","20261231",null,"Chờ thuộc tính"],
 ["M06","S4A","100","A100","000050","20260101","20260630","D_SERVICE","Dịch vụ"],
 ["M07","S4A","100","A100","000050","20260801","20261231","D_SERVICE","Dịch vụ"],
 ["M08","S4A","100","A100","000060","20260101","20261231","D_OPS","Vận hành"],
 ["M09","S4A","100","A100","000060","20260701","20260930","D_PROJECT","Dự án"],
 ["M10","S4A","100","A100","000070","20260101","20261231","D_RESEARCH",null],
 ["M11","S4A","100","A100","000080","20260101","20261231","D_ZERO","Nhóm zero"]
].map(masterRow)};
const M1 = {id:"MD1",complete:true,rows:[...copy(M0.rows),masterRow(
 ["M12","S4A","100","A100","000020","20260101","20261231","D_LAB","Phòng thí nghiệm"])]};
// Fixture inputs from the three explicitly supplied master artifacts.
const M2 = {id:"MD2",complete:true,rows:copy(M1.rows)
 .filter(m=>m.ref!=="M09").map(m=>m.ref==="M05"?{...m,dept:"D_SUPPORT"}:
   m.ref==="M06"?{...m,to:"20260731"}:m)};
function context(s,m) {
  return {rule:"MD-ROUTE-v1",source:s.id,master:m.id,authorized:true};
}
function evaluate(s,m,c) {
  need(shape(s,["id","complete","rows"]) &&
    shape(m,["id","complete","rows"]) && dense(s.rows) && dense(m.rows),
    "SNAPSHOT_SCHEMA");
  need(shape(c,["rule","source","master","authorized"]) &&
    c.rule==="MD-ROUTE-v1" && c.source===s.id && c.master===m.id,"CONTEXT");
  need(c.authorized===true,"LAB_AUTHORIZATION");
  need(s.complete===true && m.complete===true,"EVIDENCE_INCOMPLETE");
  s.rows.forEach(validFact); m.rows.forEach(validMaster);
  need(new Set(s.rows.map(f=>f.id)).size===s.rows.length,"DUPLICATE_ID");
  need(new Set(s.rows.map(txKey)).size===s.rows.length,"DUPLICATE_K");
  need(new Set(m.rows.map(x=>x.ref)).size===m.rows.length,"DUPLICATE_REF");
  const ledger=s.rows.map(f=>{
    const hold=(reason,ref=null)=>({fact:copy(f),route:"HOLD",reason,
      dept:null,masterRef:ref,textState:null});
    if (f.cc===null || f.cc==="") return hold("MISSING_CODE");
    if (!/^[0-9]{6}$/.test(f.cc)) return hold("INVALID_CODE");
    const sameKey=m.rows.filter(x=>mdKey(x)===mdKey(f));
    if (!sameKey.length) return hold("MISSING_MASTER");
    const candidates=sameKey.filter(x=>x.from<=f.postingDay && f.postingDay<=x.to);
    if (!candidates.length) return hold("NO_VALID_INTERVAL");
    if (candidates.length!==1) return hold("AMBIGUOUS_MASTER");
    const x=candidates[0];
    if (!nonempty(x.dept)) return hold("MISSING_ATTRIBUTE",x.ref);
    return {fact:copy(f),route:"ACCEPT",reason:"OK",dept:x.dept,
      masterRef:x.ref,textState:nonempty(x.textVi)?"TEXT":"KEY_ONLY"};
  });
  return {context:copy(c),ledger};
}
function correctSource(s,req,grant) {
  need(grant && grant.approved===true,"CORRECTION_AUTH");
  need(shape(grant,["artifact","fact","field","approved"]) &&
    grant.artifact==="LAB-SRC-006" && grant.fact==="F06" && grant.field==="cc" &&
    shape(req,["artifact","source","id","before","after"]) &&
    req.artifact===grant.artifact && req.id===grant.fact &&
    req.source===s.id && s.id==="SRC0","CORRECTION_SCOPE");
  const old=s.rows.find(f=>f.id===req.id);
  need(old && eq(req.before,old),"CORRECTION_PROVENANCE");
  validFact(req.after);
  const allowed={...old,rev:old.rev+1,cc:"000010"};
  need(old.cc===" 000010" && old.rev===1 && eq(req.after,allowed),"CORRECTION_SCOPE");
  return {id:"SRC1",complete:s.complete,rows:s.rows.map(f=>
    f.id===req.id?copy(req.after):copy(f))};
}
const old06=copy(S0.rows.find(f=>f.id==="F06"));
const grant={artifact:"LAB-SRC-006",fact:"F06",field:"cc",approved:true};
const request={artifact:"LAB-SRC-006",source:"SRC0",id:"F06",
  before:copy(old06),after:{...old06,cc:"000010",rev:2}};
const inputFingerprint=canon([S0,M0,M1,M2,grant,request]);
const S1=correctSource(S0,request,grant);
const R0=evaluate(S0,M0,context(S0,M0));
const R1=evaluate(S0,M1,context(S0,M1));
const R2=evaluate(S1,M2,context(S1,M2));

// Independent literal source manifest, not derived by evaluate/correctSource.
const RAW_EXPECTED=[
 ["F01",1,"S4A","100","1000","A100","2026","8101","001","20260630","000010","VND",100000],
 ["F02",1,"S4A","100","1000","A100","2026","8101","002","20260701","000010","VND",-20000],
 ["F03",1,"S4A","100","1000","A100","2026","8102","001","20260701","000020","VND",30000],
 ["F04",1,"S4A","100","1000","A100","2026","8103","001","20260701","000030","VND",40000],
 ["F05",1,"S4A","100","1000","A100","2026","8104","001","20260701","000040","VND",0],
 ["F06",1,"S4A","100","1000","A100","2026","8105","001","20260701"," 000010","VND",5000],
 ["F07",1,"S4A","100","2000","A200","2026","8101","001","20260701","000010","VND",25000],
 ["F08",1,"S4B","100","1000","A100","2026","8101","001","20260701","000010","USD",10000],
 ["F09",1,"S4A","100","1000","A100","2026","8106","001","20260701","000050","USD",-1500],
 ["F10",1,"S4A","100","1000","A100","2026","8107","001","20260701","000060","VND",6000],
 ["F11",1,"S4A","100","1000","A100","2026","8108","001","20260701","000070","VND",7000],
 ["F12",1,"S4A","100","1000","A100","2026","8109","001","20260701",null,"VND",8000],
 ["F13",1,"S4A","100","1000","A100","2026","8110","001","20260701","000080","USD",0],
 ["F14",1,"S4A","100","1000","A100","2026","8111","001","20260630","000010","VND",5000]
].map(fact);
const RAW_EXPECTED_1=RAW_EXPECTED.map(f=>f.id!=="F06"?copy(f):fact(
 ["F06",2,"S4A","100","1000","A100","2026","8105","001","20260701","000010","VND",5000]));
// id, route, reason, dept, masterRef, textState.
const E0=[
 ["F01","ACCEPT","OK","D_OLD","M01","TEXT"],
 ["F02","ACCEPT","OK","D_NEW","M02","TEXT"],
 ["F03","HOLD","MISSING_MASTER",null,null,null],
 ["F04","HOLD","MISSING_MASTER",null,null,null],
 ["F05","HOLD","MISSING_ATTRIBUTE",null,"M05",null],
 ["F06","HOLD","INVALID_CODE",null,null,null],
 ["F07","ACCEPT","OK","D_BRANCH","M03","TEXT"],
 ["F08","ACCEPT","OK","D_EXT","M04","TEXT"],
 ["F09","HOLD","NO_VALID_INTERVAL",null,null,null],
 ["F10","HOLD","AMBIGUOUS_MASTER",null,null,null],
 ["F11","ACCEPT","OK","D_RESEARCH","M10","KEY_ONLY"],
 ["F12","HOLD","MISSING_CODE",null,null,null],
 ["F13","ACCEPT","OK","D_ZERO","M11","TEXT"],
 ["F14","ACCEPT","OK","D_OLD","M01","TEXT"]];
const E1=[
 ["F01","ACCEPT","OK","D_OLD","M01","TEXT"],
 ["F02","ACCEPT","OK","D_NEW","M02","TEXT"],
 ["F03","ACCEPT","OK","D_LAB","M12","TEXT"],
 ["F04","HOLD","MISSING_MASTER",null,null,null],
 ["F05","HOLD","MISSING_ATTRIBUTE",null,"M05",null],
 ["F06","HOLD","INVALID_CODE",null,null,null],
 ["F07","ACCEPT","OK","D_BRANCH","M03","TEXT"],
 ["F08","ACCEPT","OK","D_EXT","M04","TEXT"],
 ["F09","HOLD","NO_VALID_INTERVAL",null,null,null],
 ["F10","HOLD","AMBIGUOUS_MASTER",null,null,null],
 ["F11","ACCEPT","OK","D_RESEARCH","M10","KEY_ONLY"],
 ["F12","HOLD","MISSING_CODE",null,null,null],
 ["F13","ACCEPT","OK","D_ZERO","M11","TEXT"],
 ["F14","ACCEPT","OK","D_OLD","M01","TEXT"]];
const E2=[
 ["F01","ACCEPT","OK","D_OLD","M01","TEXT"],
 ["F02","ACCEPT","OK","D_NEW","M02","TEXT"],
 ["F03","ACCEPT","OK","D_LAB","M12","TEXT"],
 ["F04","HOLD","MISSING_MASTER",null,null,null],
 ["F05","ACCEPT","OK","D_SUPPORT","M05","TEXT"],
 ["F06","ACCEPT","OK","D_NEW","M02","TEXT"],
 ["F07","ACCEPT","OK","D_BRANCH","M03","TEXT"],
 ["F08","ACCEPT","OK","D_EXT","M04","TEXT"],
 ["F09","ACCEPT","OK","D_SERVICE","M06","TEXT"],
 ["F10","ACCEPT","OK","D_OPS","M08","TEXT"],
 ["F11","ACCEPT","OK","D_RESEARCH","M10","KEY_ONLY"],
 ["F12","HOLD","MISSING_CODE",null,null,null],
 ["F13","ACCEPT","OK","D_ZERO","M11","TEXT"],
 ["F14","ACCEPT","OK","D_OLD","M01","TEXT"]];
function verify(r,expectedFacts,decisions,c) {
  need(shape(r,["context","ledger"]) && eq(r.context,c) && dense(r.ledger),"DETAIL");
  const actualFacts=r.ledger.map(x=>x.fact).sort((a,b)=>a.id.localeCompare(b.id));
  need(eq(actualFacts,expectedFacts),"DETAIL");
  const decision=r.ledger.map(x=>[x.fact.id,x.route,x.reason,x.dept,
    x.masterRef,x.textState]).sort((a,b)=>a[0].localeCompare(b[0]));
  need(eq(decision,decisions),"DETAIL");
  need(r.ledger.every(x=>shape(x,["fact","route","reason","dept","masterRef","textState"])),"DETAIL");
  return true;
}
const picked=(r,route)=>r.ledger.filter(x=>x.route===route);
function money(rows) {
  const m={VND:0n,USD:0n};
  for (const x of rows) m[x.fact.currency]+=BigInt(x.fact.minor);
  return {count:rows.length,VND:m.VND.toString(),USD:m.USD.toString()};
}
function groups(r) {
  const out=new Map();
  for (const x of picked(r,"ACCEPT")) {
    const k=JSON.stringify([x.fact.source,x.fact.company,x.fact.currency,x.dept]);
    const b=out.get(k)||{count:0,sum:0n}; b.count++; b.sum+=BigInt(x.fact.minor); out.set(k,b);
  }
  return [...out].map(([k,v])=>[...JSON.parse(k),v.count,v.sum.toString()])
    .sort((a,b)=>JSON.stringify(a).localeCompare(JSON.stringify(b)));
}
test(eq(S0.rows,RAW_EXPECTED),"independent raw SRC0");
test(eq(S1.rows,RAW_EXPECTED_1),"independent raw SRC1");
test(verify(R0,RAW_EXPECTED,E0,context(S0,M0)),"R0 all rows");
test(verify(R1,RAW_EXPECTED,E1,context(S0,M1)),"R1 all rows");
test(verify(R2,RAW_EXPECTED_1,E2,context(S1,M2)),"R2 all rows");
const controls=[
 [{count:7,VND:"117000",USD:"10000"},{count:7,VND:"89000",USD:"-1500"}],
 [{count:8,VND:"147000",USD:"10000"},{count:6,VND:"59000",USD:"-1500"}],
 [{count:12,VND:"158000",USD:"8500"},{count:2,VND:"48000",USD:"0"}]];
[R0,R1,R2].forEach((r,i)=>{
  test(eq(money(picked(r,"ACCEPT")),controls[i][0]),"ACCEPT control "+i);
  test(eq(money(picked(r,"HOLD")),controls[i][1]),"HOLD control "+i);
  test(eq(money(r.ledger),{count:14,VND:"206000",USD:"8500"}),"source conservation "+i);
});
const G2=[
 ["S4A","1000","VND","D_OLD",2,"105000"],
 ["S4A","1000","VND","D_NEW",2,"-15000"],
 ["S4A","1000","VND","D_LAB",1,"30000"],
 ["S4A","1000","VND","D_SUPPORT",1,"0"],
 ["S4A","1000","VND","D_OPS",1,"6000"],
 ["S4A","1000","VND","D_RESEARCH",1,"7000"],
 ["S4A","2000","VND","D_BRANCH",1,"25000"],
 ["S4B","1000","USD","D_EXT",1,"10000"],
 ["S4A","1000","USD","D_SERVICE",1,"-1500"],
 ["S4A","1000","USD","D_ZERO",1,"0"]
].sort((a,b)=>JSON.stringify(a).localeCompare(JSON.stringify(b)));
test(eq(groups(R2),G2),"independent 10 groups including zeros");
test(eq(evaluate(S1,M2,context(S1,M2)),R2),"same snapshot deterministic replay");
test(eq(canon([S0,M0,M1,M2,grant,request]),inputFingerprint),"inputs unchanged");
test(eq(R0.ledger.filter((x,i)=>!eq(x,R1.ledger[i])).map(x=>x.fact.id),["F03"]),"late affects F03 only");
test(eq(R1.ledger.filter((x,i)=>!eq(x,R2.ledger[i])).map(x=>x.fact.id),
  ["F05","F06","F09","F10"]),"corrections affect four rows only");
function rejects(code,fn,inputs) {
  const before=canon(inputs); let got="NO_ERROR";
  try { fn(); } catch(e) { got=e.message; }
  test(got===code,"reject "+code+" got "+got);
  test(canon(inputs)===before,"failed call immutable "+code);
}
function badInput(code,change) {
  const a=copy(S0),b=copy(M0),c=context(a,b); change(a,b,c);
  rejects(code,()=>evaluate(a,b,c),[a,b,c]);
}
badInput("CONTEXT",(s,m,c)=>{c.master="MD1";});
badInput("CONTEXT",(s,m,c)=>{c.rule="MD-ROUTE-v2";});
badInput("LAB_AUTHORIZATION",(s,m,c)=>{c.authorized=false;});
badInput("EVIDENCE_INCOMPLETE",s=>{s.complete=false;});
badInput("EVIDENCE_INCOMPLETE",(s,m)=>{m.complete=false;});
badInput("DUPLICATE_ID",s=>{s.rows.push(copy(s.rows[0]));});
badInput("DUPLICATE_K",s=>{s.rows.push({...copy(s.rows[0]),id:"F15"});});
badInput("FACT_SCHEMA",s=>{s.rows[0].minor="100000";});
badInput("FACT_SCHEMA",s=>{s.rows[0].id=["F01"];});
badInput("FACT_SCHEMA",s=>{s.rows[0].id=new String("F01");});
badInput("FACT_SCHEMA",s=>{s.rows[0].currency=["VND"];});
badInput("FACT_SCHEMA",s=>{s.rows[0].postingDay="20260230";});
badInput("FACT_SCHEMA",s=>{delete s.rows[0].client;});
badInput("SNAPSHOT_SCHEMA",(s,m)=>{delete m.rows[2];});
badInput("MASTER_SCHEMA",(s,m)=>{m.rows[0].from="20261231";});
badInput("DUPLICATE_REF",(s,m)=>{m.rows.push(copy(m.rows[0]));});
function badCorrection(code,change) {
  const s=copy(S0),r=copy(request),g=copy(grant); change(s,r,g);
  rejects(code,()=>correctSource(s,r,g),[s,r,g]);
}
badCorrection("CORRECTION_AUTH",(s,r,g)=>{g.approved=false;});
badCorrection("CORRECTION_PROVENANCE",(s,r)=>{r.before.minor=4999;});
badCorrection("CORRECTION_SCOPE",(s,r)=>{r.after.minor=5001;});
badCorrection("CORRECTION_SCOPE",(s,r)=>{r.id="F12";});
badCorrection("CORRECTION_SCOPE",(s,r,g)=>{g.field="minor";});
badCorrection("FACT_SCHEMA",(s,r)=>{r.after.extra="anything";});
const offset=copy(R2);
offset.ledger.find(x=>x.fact.id==="F01").fact.minor+=100;
offset.ledger.find(x=>x.fact.id==="F14").fact.minor-=100;
test(eq(money(picked(offset,"ACCEPT")),money(picked(R2,"ACCEPT"))),"offset keeps currency totals");
test(eq(groups(offset),G2),"offset keeps every group");
rejects("DETAIL",()=>verify(offset,RAW_EXPECTED_1,E2,context(S1,M2)),[offset]);
const nozero=copy(R2); nozero.ledger=nozero.ledger.filter(x=>x.fact.id!=="F13");
test(money(picked(nozero,"ACCEPT")).USD==="8500","zero omission keeps sum");
rejects("DETAIL",()=>verify(nozero,RAW_EXPECTED_1,E2,context(S1,M2)),[nozero]);
for (const id of ["F01","F07","F08"]) {
  const r=copy(R2),x=r.ledger.find(x=>x.fact.id===id);
  x.dept="D_NEW"; x.masterRef="M02";
  rejects("DETAIL",()=>verify(r,RAW_EXPECTED_1,E2,context(S1,M2)),[r]);
}
const fanout=copy(R2); fanout.ledger.push(copy(fanout.ledger.find(x=>x.fact.id==="F10")));
rejects("DETAIL",()=>verify(fanout,RAW_EXPECTED_1,E2,context(S1,M2)),[fanout]);
const dropText=copy(R2); Object.assign(dropText.ledger.find(x=>x.fact.id==="F11"),
 {route:"HOLD",reason:"MISSING_TEXT",dept:null,masterRef:null,textState:null});
rejects("DETAIL",()=>verify(dropText,RAW_EXPECTED_1,E2,context(S1,M2)),[dropText]);
test(eq(canon([S0,M0,M1,M2,grant,request]),inputFingerprint),"all originals still unchanged");
console.log("PASS "+checks+" checks; ACCEPT 7/8/12; final VND158000/USD8500cent; HOLD2/VND48000");
```

### 7.2. Oracle chứng minh và chưa chứng minh điều gì?

Oracle buộc mỗi dòng có đúng một disposition, đủ K/payload và đúng derivation. Kiểm tiền theo nhánh làm lộ số còn chờ; kiểm tất cả nhóm làm lộ sai phân bổ; kiểm nguyên dòng làm lộ cả lỗi bù trừ trong cùng một nhóm. Sáu lớp bằng chứng đó bổ sung nhau, không có một lớp thay thế được phần còn lại.

Regex JavaScript có thể ép array hoặc String object thành chuỗi trước khi kiểm. Vì vậy `id` cũng được kiểm primitive string trước regex; hai ca âm xác nhận `["F01"]` và `new String("F01")` không được nhận như nhãn F01 hợp lệ. Đây là guard schema của object lab, không phải khẳng định lỗi trong dữ liệu hay runtime SAP. Oracle có 81 assertions, bao gồm kiểm mã lỗi và tính bất biến đầu vào cho hai ca này.

Một lần đánh giá lại cùng snapshot trả cùng ledger; một snapshot master khác có thể trả ledger khác dù tiền raw không đổi. Kết quả này chỉ chứng minh tính xác định của hàm thuần trong bài. Nó không kiểm transaction, đồng thời, thứ tự package, khả năng giữ DTIS, checkpoint delta, crash recovery hay hành vi DTP thực. `complete=true` là giả định được cấp trong fixture, không phải phép kiểm tự phát hiện nguồn đủ dữ liệu.

Mã chỉ hỗ trợ fact revision hiện hành đã được chọn ở một source snapshot. Nó không xử lý luồng delta thật, DELETE event, ảnh trước/ảnh sau của update hay chuỗi thay đổi đến sai thứ tự. Không dùng hàm lọc ACCEPT làm hệ thống ledger tài chính. Nếu nguồn thực là delta, cần hợp đồng record modes, khóa và bằng chứng xử lý lại độc lập trước khi áp dụng ý tưởng routing.

Master snapshot M2 được cấp như một đầu vào của bài. Mã không xác minh tính xác thực của ba artifact master ngoài đời. Tương tự, `LAB-SRC-006` được nhận biết theo literal hợp đồng, không phải chữ ký số, danh sách quyền hay xác thực danh tính. Những khoảng chưa kiểm này phải nằm trong biên bản bàn giao.

## 8. Đưa thiết kế phân luồng tới hồ sơ triển khai

### 8.1. Xác định biên đầu tiên sai

Một dòng có thể đã thiếu cc từ nguồn, bị mất số không đầu khi mapping, tra sai area, hoặc được tra đúng nhưng bị bỏ khi ghi đích. Sửa cuối luồng bằng một hằng số không cho biết biên nào sai và không bảo đảm nguồn delta tiếp theo dùng cùng cách sửa.

| Biên kiểm tra | Artifact giả lập cần so | Ví dụ lỗi bị lộ |
|---|---|---|
| Nguồn → đầu vào Transformation | K/revision/raw cc/currency/minor | F06 có khoảng trắng từ raw hay do biến đổi? |
| Đầu vào → lookup tuple | `[source,client,area,cc,postingDay]` | F08 bị dùng nhầm master của S4A |
| Lookup tuple → candidate set | Danh sách ref và interval cùng snapshot | F10 có hai ref, không phải không có master |
| Candidate set → derivation | dept/textState và reason | F11 bị HOLD chỉ vì thiếu text |
| Derivation → target-visible | K đủ, payload giữ nguyên, disposition | F05 zero bị loại vì số tiền bằng0 |
| Target-visible → báo cáo | Nhóm và scope/cut | Chỉ158000VND bị trình bày như toàn bộ206000VND |

Ở biên lookup, phải tách không có hàng phù hợp khỏi chưa đọc được artifact. Ở biên báo cáo, phải tách dữ liệu chính xác của một tập con khỏi tính đầy đủ của toàn nguồn. Hai cách tách này ngăn việc biến thiếu bằng chứng thành một con số hợp lý nhưng sai nghĩa.

### 8.2. Runtime và package có thể làm thay đổi điều cần kiểm

SAP mô tả Transformation có ABAP runtime và SAP HANA runtime; sự hỗ trợ rule/routine được kiểm khi chuyển runtime. Vì thế quyết định dùng rule tiêu chuẩn phải đi kèm evidence đúng release/runtime và cách xử lý lỗi tương ứng, không chỉ ảnh chụp tên rule. Bài không chọn runtime, viết routine hay chuyển cấu hình. [SAP Learning: Identifying Runtime in Transformations](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/identifying-runtime-in-transformations_e644c38c-fad9-460d-bac8-a9cf201205c4)

Oracle chạy một snapshot nhỏ trong một lần gọi. Nó chưa chứng minh việc master thay đổi giữa hai package không làm cùng một request dùng hai bộ tham chiếu khác nhau. Trong hồ sơ thực, cần mô tả cơ chế bảo đảm cut lookup hoặc cách phát hiện thay đổi, không giả định tất cả dòng tự dùng một snapshot chỉ vì request có một ID.

Tương tự, thay thứ tự fact trong fixture không nên đổi kết quả đã sắp theo id; nhưng điều đó không đo xử lý song song thực. Mọi kiểm hiệu năng phải có tập dữ liệu, cardinality, điều kiện cache và ngưỡng được xác định riêng. Không tự thêm một start routine cache vì nghĩ lookup sẽ chậm; trước hết kiểm khả năng chuẩn và bằng chứng đo đã được phép.

### 8.3. Một kế hoạch xử lý lại có giới hạn

Khi có bằng chứng mới, hồ sơ ứng viên nên xác định:

1. Phiên bản artifact trước/sau và phạm vi fact bị ảnh hưởng; F03 cho MD1, F05/F09/F10 cho MD2, F06 cho SRC1.
2. Disposition trước/sau của đúng các dòng đó, cùng kiểm không dòng ngoài phạm vi bị thay đổi.
3. Đích có dữ liệu đã ghi nào, grain/mode là gì, và cần thay projection hay cập nhật theo hợp đồng nào; không mặc định append.
4. Phần đã công bố hoặc đích phía sau đang ở cut nào. Một báo cáo ở `SRC0+MD1` không bị gọi là lỗi chỉ vì khác ứng viên `SRC1+MD2`, nhưng phải ghi rõ khác cut và những gì chưa chuyển.
5. Điều kiện quyền/thực thi thực tế còn chờ và người chịu trách nhiệm cung cấp, không tự đổi một kế hoạch được duyệt nghiệp vụ thành quyền chạy Error DTP.

Kế hoạch của lab không bao gồm lệnh thao tác. Nếu artifact gốc hết vòng đời hoặc không còn được phép đọc, không tự tái dựng raw bằng dữ liệu hiện tại rồi gọi là raw cũ. Có thể phải giữ HOLD chứng cứ và xin phạm vi được cấp, thay vì tiếp tục trên giả định.

### 8.4. Thời hạn xử lý gắn với nhu cầu báo cáo

Một backlog HOLD cần đo số dòng, tiền từng currency, tuổi theo mốc nhận/lần phát hiện và nguyên nhân; một tổng tiền duy nhất không cho biết công việc còn lại. Nguồn thiếu mã F12 cần người chịu trách nhiệm nguồn; gap F09 cần bằng chứng interval; overlap F10 cần quyết định version đúng. Không gửi tất cả cho người vận hành DTP với một yêu cầu chung “nạp lại”.

Nếu báo cáo phải đủ trước một thời hạn, cần ghi phương án đang chờ, phạm vi được phép công bố và điều kiện thu hồi nhãn tạm. Việc người học thiết kế những trường này không tạo một hạn xử lý hay cam kết dịch vụ cho hệ thống thật. Fixture không có SLA được đo.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hậu quả có thể kiểm trong bài | Cách thiết kế lại |
|---|---|---|
| Điền D_NEW cho mọi dòng không tra được | F03/F04/F05/F06/F09/F10/F12 bị trộn nguyên nhân, một số dữ liệu sai vẫn đi tiếp | Phân reason theo tuple/candidate/attribute; default phải có ngữ nghĩa và phê duyệt riêng |
| Dùng inner join rồi chỉ giữ dòng khớp | Tiền HOLD biến mất khỏi đối soát; không còn14 disposition | Giữ ledger admission đầy đủ, so ACCEPT+HOLD theo K và đơn vị |
| Gọi mọi MISSING_MASTER là late | F04 được kỳ vọng tự khỏi mà không có evidence | Chỉ gắn late khi có cặp snapshot và master hiệu lực được cấp |
| Tra cc mà bỏ source hoặc area | F07/F08 có thể dùng nhầm M02 dù tổng tiền vẫn đúng | Chốt compound key và kiểm cặp va chạm |
| Chọn master đầu tiên khi nhiều dòng khớp | F10 ra D_OPS hoặc D_PROJECT tùy thứ tự, không có quyết định nghiệp vụ | Giữ AMBIGUOUS_MASTER; yêu cầu artifact xử lý khoảng chồng |
| Dùng ngày chạy thay ngày tra đã chốt | F01/F14 chuyển sai từ D_OLD sang D_NEW | Ghi read-time policy, kiểm cận interval, không đổi chính sách khi retry |
| Bỏ dòng zero khỏi backlog hoặc đích | F05/F13 bị mất mà SUM không báo lệch | So tập K/count và trạng thái trước tổng; giữ nhóm zero có nghĩa |
| Tự trim mọi mã hoặc sửa tiền để qua lỗi | Không còn raw/revision/provenance, sửa ngoài phạm vi được cấp | Sửa riêng đúng artifact, giữ before/after và kiểm field-level diff |
| Thấy master mới thì cho rằng fact đã lưu tự cập nhật | Target vẫn ở derivation cũ nhưng được ghi đã xử lý | Phân biệt lookup tại tải với đọc động; kế hoạch đánh giá lại có cut và hậu kiểm |
| Chỉ so tổng ACCEPT | Một khoản âm từ HOLD sang ACCEPT bị hiểu là tiền giảm sai | So hai nhánh, từng K và toàn nguồn; giữ dấu và currency |
| Gộp error stack với kho audit vĩnh viễn | Evidence có thể không còn khi cần sửa lại hoặc kiểm chứng | Xác định artifact, quyền và retention thực tế; không tự giữ thêm dữ liệu |
| Coi token `approved` của lab là quyền vận hành | Vượt phạm vi học tập và che cổng phê duyệt thật | Ghi rõ token tổng hợp; quyền thực thi cần xác minh riêng |

Hai lỗi có cùng triệu chứng tổng tiền khớp vẫn có cách sửa khác nhau. Bù trừ F01/F14 sai payload nhưng giữ mọi nhóm; dùng master nhầm namespace sai derivation; bỏ F13 sai tập khóa. Không dùng một bài test SUM duy nhất hoặc một biện pháp “tải lại” chung để xử lý cả ba.

## 9. Sản phẩm mẫu: hồ sơ bàn giao MD-ROUTE-v1

### 9.1. Một phiếu quyết định mẫu

| Mục | Nội dung đã có trong bài | Trạng thái evidence |
|---|---|---|
| Mục tiêu | Phân bổ chi phí theo dept, không làm mất chứng từ thiếu master | Hợp đồng lab |
| Grain và keys | Fact K6, master K4; mã chuỗi; postingDay per fact | Được kê và kiểm bằng fixture |
| Quy tắc routing | Một disposition cho mỗi fact; dept bắt buộc, text vi có fallback khóa | Được kiểm bằng E0/E1/E2 |
| Lượt ban đầu | SRC0+MD0:7 ACCEPT,7 HOLD, VND117000/89000; USD10000/−1500cent | PASS logic, chưa đủ báo cáo toàn nguồn |
| Master đến sau | SRC0+MD1:8 ACCEPT,6 HOLD; chỉ F03 đổi | PASS đối chiếu trước/sau |
| Sau điều chỉnh | SRC1+MD2:12 ACCEPT,2 HOLD; F05/F06/F09/F10 đổi | PASS logic, F04/F12 chưa giải quyết |
| Dữ liệu được nhìn thấy | Projection ACCEPT, 12 fact/10 nhóm; VND158000 và USD8500cent | Chỉ ứng viên giả lập |
| Phần chưa đủ | F04=40000VND MISSING_MASTER; F12=8000VND MISSING_CODE | HOLD rõ nguyên nhân |
| Khôi phục | Source correction chỉ F06/cc/rev; master evidence tách riêng | Artifact tổng hợp, không phải quyền SAP |
| Giới hạn | Không kiểm runtime, quyền thật, DTIS lifecycle, concurrency, downstream thật | NOT_EXECUTED/CHƯA XÁC MINH |

### 9.2. Tại sao chọn thiết kế này?

**Giữ ledger đầy đủ** giúp người rà soát phân biệt158000VND được phép vào projection với206000VND nguồn. Nếu chỉ giao một bảng ACCEPT, người đọc không biết thiếu48000 là ngoài scope hay chưa xử lý.

**Giữ reason riêng** làm kế hoạch sửa có chủ sở hữu và bằng chứng cụ thể. F05 có master nhưng thiếu attribute không thể được giải thích như F04 thiếu cả master. F11 thiếu text lại không thuộc backlog bắt buộc của hợp đồng này.

**Đóng băng ngày tra và snapshot** làm một lượt tái lập được. M01/M02 chứng minh rằng ngày 30-06 và01-07 cùng một cc phải có kết quả khác nhau. Tự thay ngày khi chạy lại che nguyên nhân đổi department.

**Kiểm before/after sửa nguồn** bảo vệ số tiền và danh tính trước một yêu cầu “sửa cho qua”. F06 được sửa cc có evidence, F12 chưa có thì vẫn HOLD. Không coi khả năng sửa một dòng là quyền làm sạch mọi nguồn.

**So nguyên dòng trước tổng** bắt sai lệch trong cùng D_OLD. Đây là tình huống mà count, tổng currency và tất cả ô nhóm đều có thể khớp, nên hồ sơ cần evidence chi tiết tối thiểu chứ không chỉ ảnh dashboard.

### 9.3. Điều kiện dừng kết luận

Nếu master snapshot thiếu partition, giữ HOLD evidence thay vì trả MISSING_MASTER như kết luận toàn hệ thống. Nếu artifact source correction đổi amount hoặc không khớp raw trước, từ chối ứng viên sửa và giữ snapshot đầu vào. Nếu nhóm báo cáo chưa cho phép công bố thiếu department, không gắn nhãn “đã hoàn tất” cho projection dù mọi dòng đã nhận đều hợp lệ.

Nếu bằng chứng kỹ thuật cho biết DTP đã kết thúc mà downstream vẫn ở cut trước, ghi cả hai mốc và kiểm khoảng chênh, không sửa expected theo số dashboard. Nếu retention không còn cho phép chứng minh bản trước, biên bản phải ghi khoảng thiếu evidence. Không suy rằng tổng nguồn có thể được dựng lại chính xác từ dữ liệu hiện hành.

### 9.4. Mẫu biên bản ngắn có thể đối chiếu

```text
Case MD-ROUTE-v1; source SRC1; master MD2; read policy postingDay.
Scope: S4A/S4B, client100, company1000/2000, year2026.
K fact6/master4; mỗi id/revision có một disposition, không fan-out.
Raw14 dòng: VND206000, USD8500cent; tiền raw không bị sửa.
ACCEPT12: VND158000, USD8500cent; 10 nhóm, gồm hai nhóm zero.
HOLD2: F04 MISSING_MASTER40000VND; F12 MISSING_CODE8000VND.
Late MD1 chỉ chuyển F03; correction cut sau chuyển F05/F06/F09/F10.
F06 rev2/cc theo LAB-SRC-006, K/ngày/currency/minor giữ nguyên.
E0/E1/E2 khớp từng payload; negative probes không làm đổi đầu vào.
Kết quả chỉ là logic fixture; khả năng SAP và quyền thực tế chưa xác minh.
Không có kết nối, sửa master thật, chạy DTP, activation hay publish.
Quyết định toàn nguồn còn HOLD; không tự thay default hoặc bỏ dòng chờ.
```

### 9.5. Tiêu chí nghiệm thu Given–When–Then

Hồ sơ này bắt đầu từ SRC0/MD0, giải thích từng bằng chứng MD1, MD2 và SRC1, rồi kết thúc ở ứng viên SRC1+MD2 chứ không bỏ qua cut cũ. Các tiêu chí dưới đây là đầu ra thiết kế có thể kiểm lại trên fixture; không phải phê duyệt thực thi hoặc tuyên bố DTP đã chạy.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | SRC0, MD0 và MD-ROUTE-v1 cùng phạm vi đầy đủ của lab | Phân loại đủ 14 fact theo tuple và postingDay | Có 7 ACCEPT/7 HOLD; ACCEPT VND117000/USD10000-cent, HOLD VND89000/USD−1500-cent; từng reason/ref khớp E0 |
| AC2 | SRC0 giữ nguyên, MD1 chỉ thêm M12 theo LAB-LATE-020 | So ledger MD0 với MD1 | Chỉ F03 chuyển sang ACCEPT/D_LAB/M12; F04 vẫn HOLD/MISSING_MASTER, không tự được gọi là late đã giải quyết |
| AC3 | MD2 có ba điều chỉnh đã kê và SRC1 chỉ sửa F06/cc/rev theo LAB-SRC-006 | So raw, disposition và toàn payload trước/sau | Chỉ F05/F06/F09/F10 đổi so SRC0+MD1; không đổi K/ngày/currency/minor, không append bản F06 thứ hai |
| AC4 | Ứng viên SRC1+MD2 chuẩn | Đối chiếu toàn ledger, projection và nhóm | Đủ 14 disposition, ACCEPT12/HOLD2, 10 nhóm kể cả hai nhóm zero; VND158000+48000=206000 và USD8500+0=8500-cent |
| AC5 | Bản sửa F06 đổi minor, master thiếu partition hoặc candidate bỏ F13 zero | Kiểm provenance, evidence và full-row expected | Từ chối sửa ngoài field scope; thiếu evidence giữ HOLD_EVIDENCE; mất zero FAIL detail dù tổng USD không đổi, không sửa expected cho qua |
| AC6 | Oracle PASS nhưng F04/F12 còn HOLD và chưa có evidence SAP thật | Viết quyết định bàn giao | Chỉ PASS logic fixture; toàn nguồn còn HOLD48000 VND, runtime/quyền/đích thật chưa xác minh; không ghi đã sửa master, chạy DTP hoặc công bố báo cáo đầy đủ |

Một người nhận có thể kiểm lại phiếu bằng bảng fact, master, E0/E1/E2 và các phép cộng ở mục 6 mà không cần tin màu request. Đầu ra triển khai thật vẫn phải bổ sung metadata/release, chính sách cập nhật đích, quyền và bằng chứng hậu kiểm riêng.

## Bài thực hành

### Bài 1. Chẩn đoán đúng loại thiếu

**Đầu vào:** SRC0, MD0 và hợp đồng postingDay. Xét F03, F05, F06, F09, F10, F11, F12. Với từng dòng, viết route, reason, master ref nếu có và bằng chứng tối thiểu cần thêm để thay route. Không tự sửa dữ liệu.

**Đầu ra:** Bảng bảy dòng; một câu giải thích vì sao thiếu text F11 khác với thiếu department F05 và vì sao F03 chưa tự được gọi là late tại MD0.

### Bài 2. Tính đối soát qua ba lượt

**Đầu vào:** Bảng fact và ba snapshot đã kê. Tính số dòng, VND và USD-cent cho ACCEPT/HOLD tại từng lượt, rồi đối chiếu với toàn nguồn. Nêu ảnh hưởng khi F09 chuyển sang ACCEPT với amount âm.

**Đầu ra:** Bảng ba lượt có sáu chỉ số nhánh như mục6.2, phương trình count và tiền riêng từng currency, lời giải thích không dùng tổng chéo tiền tệ.

### Bài 3. Master đến muộn có giải quyết mọi MISSING_MASTER không?

**Đầu vào:** SRC0+MD0, sau đó chỉ thêm MD1, không có SRC1 hay MD2. Một đồng nghiệp nói F03/F04 đều late nên cùng chuyển vào báo cáo. Hãy chỉ ra kết luận nào có bằng chứng và kết luận nào chưa có.

**Đầu ra:** Tập id đổi disposition đúng, ACCEPT mới, HOLD mới và số tiền còn chờ; một yêu cầu evidence cho F04 không kèm hành động kết nối hoặc sửa SAP.

### Bài 4. Tách sửa nguồn khỏi sửa master

**Đầu vào:** Hai biến thể độc lập: A=`SRC1+MD1`, chỉ sửa F06; B=`SRC0+MD2`, chỉ áp master mới. Không cộng hai biến thể. Tính ACCEPT/HOLD và tiền. Xét thêm request sửa F06/minor thành5001 hoặc sửa F12 mà dùng lại LAB-SRC-006.

**Đầu ra:** Bảng A/B gồm count và hai currency theo nhánh; hai quyết định từ chối sửa sai phạm vi và lý do. Nêu chính xác trường được phép sửa ở F06.

### Bài 5. Tìm lỗi mà tổng không đổi

**Đầu vào:** Projection ACCEPT cuối chuẩn. Ca A bỏ cả F05 và F13 zero. Ca B tăng minor của F01 thêm100, giảm F14 đi100; mọi trường khác giữ nguyên. Đây là hai ca độc lập.

**Đầu ra:** Count, VND, USD-cent và số nhóm của mỗi ca; phép kiểm tối thiểu bắt được sai. Giải thích vì sao cả kiểm tổng nhóm vẫn không bắt ca B.

### Bài 6. Chứng minh namespace và ngày tra

**Đầu vào:** Một ứng viên dùng M02 cho F01/F07/F08 vì đều có cc000010. Giữ nguyên fact và currency/minor. Ứng viên khác dùng ngày01-07 cho toàn bộ fact thay postingDay.

**Đầu ra:** Với ứng viên đầu, nêu từng thành phần lookup sai và dept đúng. Với ứng viên ngày chung, nêu tập fact đổi department sai và tiền phân bổ bị chuyển khỏi D_OLD. Không coi mọi thay đổi là mất tiền.

### Bài 7. Master đã có nhưng target vẫn cũ

**Đầu vào:** Báo cáo đang dùng projection đã dẫn xuất và lưu theo SRC0+MD1. MD2/SRC1 đã có trên giấy nhưng chưa có evidence cập nhật đích. Người xem hỏi vì sao còn F05/F06/F09/F10 trong backlog.

**Đầu ra:** Một giải thích tối đa sáu câu, phân biệt master snapshot, source revision, projection đã lưu và lookup động; một kế hoạch đánh giá lại có tập id, cut, kiểm trước/sau và cổng quyền. Không ghi đã chạy DTP hoặc tự đổi target.

### Bài 8. Bàn giao quyết định có điều kiện

**Đầu vào:** Toàn bộ fixture và kết quả oracle; không có metadata/release/permission/runtime thật. Viết biên bản tối đa12 dòng cho ứng viên SRC1+MD2.

**Đầu ra:** Có grain/keys, read policy/cut, số nguồn, ACCEPT/HOLD và tiền, phần chưa đủ, evidence sửa F06 và giới hạn. Một dòng phải nói rõ vì sao không thể ghi “báo cáo toàn nguồn đã đầy đủ”.

## Đáp án tham khảo cho bài thực hành

<details>
<summary>Đáp án gợi ý cho tám bài thực hành</summary>

### Đáp án 1

F03 HOLD/MISSING_MASTER, không ref; cần master đúng tuple và ngày cùng evidence được cấp. F05 HOLD/MISSING_ATTRIBUTE, refM05; cần dept hợp lệ cho bản tham chiếu ấy. F06 HOLD/INVALID_CODE, không ref; cần artifact sửa raw/code có phạm vi. F09 HOLD/NO_VALID_INTERVAL, không ref quyết định; M06/M07 tồn tại nhưng không phủ01-07, cần bằng chứng interval hoặc chính sách ngày được duyệt riêng. F10 HOLD/AMBIGUOUS_MASTER; cần giải quyết overlap M08/M09, không chọn tùy thứ tự. F11 ACCEPT/OK, deptD_RESEARCH, refM10, textStateKEY_ONLY. F12 HOLD/MISSING_CODE; cần nguồn cung cấp mã có provenance, không mượn grant F06.

F11 có thuộc tính bắt buộc nên được đi tiếp theo chính sách fallback text của bài; F05 thiếu chính thuộc tính đó. F03 chỉ được chứng minh là late đối với MD0 khi MD1 và artifact liên quan xuất hiện; ở MD0 mới biết không có khóa trong snapshot đã cấp.

### Đáp án 2

| Lượt | ACCEPT count/VND/USD-cent | HOLD count/VND/USD-cent |
|---|---|---|
| SRC0+MD0 | 7 /117000/10000 | 7 /89000/−1500 |
| SRC0+MD1 | 8 /147000/10000 | 6 /59000/−1500 |
| SRC1+MD2 | 12 /158000/8500 | 2 /48000/0 |

Mỗi lượt có14 disposition:7+7,8+6,12+2. VND lần lượt117000+89000=206000,147000+59000=206000,158000+48000=206000. USD-cent10000−1500=8500,10000−1500=8500,8500+0=8500. F09 làm ACCEPT USD giảm1500cent nhưng làm tập phân bổ đầy đủ hơn; không đổi amount thành dương. Không cộng206000VND với8500USD-cent.

### Đáp án 3

Chỉ F03 đổi từ HOLD sang ACCEPT, thêm30000VND. ACCEPT8 gồm VND147000/USD10000cent; HOLD6 gồm VND59000/USD−1500cent. F04 vẫn MISSING_MASTER40000VND. MD1 không chứa tuple S4A/100/A100/000030, nên không có cơ sở điền department cho F04 hoặc gọi đó là master late đã được xử lý.

Yêu cầu evidence có thể viết: “Cần snapshot tham chiếu được phép dùng cho S4A/100/A100/000030 ở ngày01-07-2026, kèm nguồn gốc/hiệu lực và xác nhận phạm vi. Khi chưa có, giữ F04 HOLD.” Đây là mô tả dữ kiện cần bổ sung trong quy trình có thẩm quyền, không phải lệnh liên hệ hay truy cập hệ thống.

### Đáp án 4

| Biến thể | ACCEPT count/VND/USD-cent | HOLD count/VND/USD-cent |
|---|---|---|
| A: SRC1+MD1 | 9 /152000/10000 | 5 /54000/−1500 |
| B: SRC0+MD2 | 11 /153000/8500 | 3 /53000/0 |

A chỉ giải quyết thêm F06=5000VND so MD1; F05/F09/F10 vẫn chờ. B giải quyết F05/F09/F10 so MD1 nhưng F06 vẫn raw có khoảng trắng. HOLD B là F04/F06/F12, tổng40000+5000+8000=53000VND. Không cộng A và B thành hai batch hoặc cùng count.

LAB-SRC-006 chỉ cho F06 sửa cc và tăng rev1→2. Đổi minor5000→5001 vi phạm field scope; dùng cùng artifact cho F12 vi phạm fact scope. Cả hai bị từ chối, raw và snapshot đầu vào không đổi. Không dùng kết quả tổng gần đúng hoặc lỗi còn ít để bỏ cổng provenance.

### Đáp án 5

Ca A còn10 ACCEPT fact, VND158000/USD8500cent, còn8 nhóm do mất D_SUPPORT và D_ZERO. Kiểm count/tập K hoặc full-row diff bắt lỗi; SUM theo currency không bắt được. Nếu ledger vẫn giữ hai dòng nhưng chuyển route sai, đối chiếu E2 cũng bắt được.

Ca B vẫn12 fact,10 nhóm, VND158000/USD8500cent. F01 và F14 cùng nhóm S4A/1000/VND/D_OLD nên tổng105000 của nhóm vẫn đúng. Chỉ kiểm detail phát hiện hai payload sai: F01=100100 thay100000, F14=4900 thay5000. Tổng đúng không cho phép thay expected cho khớp ứng viên.

### Đáp án 6

F01 phải dùng M01/D_OLD vì postingDay30-06, không phải interval M02 bắt đầu01-07. F07 phải dùng M03/D_BRANCH vì areaA200, không phải A100. F08 phải dùng M04/D_EXT vì sourceS4B, không phải S4A. Các fact còn nguyên tiền nên tổng currency có thể không thay; nhóm và derivation sai.

Nếu đổi mọi ngày tra thành01-07 thì F01 và F14 chuyển sai sang D_NEW. Có105000VND bị chuyển từ D_OLD sang D_NEW; tổng VND không đổi. Không sửa postingDay raw để hợp thức hóa lỗi chính sách đọc.

### Đáp án 7

“Projection hiện hành được dẫn xuất theo SRC0+MD1 nên vẫn phản ánh cut đó. Có master mới không tự ghi lại trường department đã lưu. F06 còn cần source revision2, không chỉ MD2. Lookup động ở báo cáo có thể có vòng đời khác nhưng chưa có evidence hệ thống đang dùng cách đó. Cần đánh giá ứng viên SRC1+MD2 rồi đối chiếu trước/sau, không gọi target hiện tại đã cập nhật.”

Kế hoạch nêu F05/F06/F09/F10, đối chiếu riêng F03 đã xử lý ở MD1 và kiểm mọi dòng khác không đổi; expected cuối12ACCEPT/2HOLD, VND158000/USD8500cent và10nhóm. Giữ context target cũ/ứng viên mới, kiểm key/payload/disposition/provenance, có cổng quyền thực thi và hậu kiểm đích. Đây là kế hoạch chưa chạy, không là chứng nhận runtime.

### Đáp án 8

Một biên bản đủ có thể viết như sau; mọi mã evidence đều là tổng hợp trong bài:

```text
MD-ROUTE-v1; ứng viên SRC1+MD2; ngày tra là postingDay mỗi fact.
Scope S4A/S4B, client100, company1000/2000, year2026.
Grain một fact/revision hiện hành; K fact6 và master4 có namespace.
Raw14: VND206000 và USD8500-cent, không sửa tiền nguồn.
ACCEPT12: VND158000 và USD8500-cent; đủ10 nhóm gồm2 nhóm zero.
HOLD2: F04/MISSING_MASTER40000VND; F12/MISSING_CODE8000VND.
MD1 chỉ giải quyết F03; cut sau đổi thêm F05/F06/F09/F10.
F06 chỉ cc và rev1→2 theo LAB-SRC-006, giữ before/after.
E0/E1/E2 so đủ K/payload/disposition; ca bù trừ/mất zero bị bắt.
Quyết định toàn nguồn vẫn HOLD48000VND; không lấp default.
Quyền, metadata/release, runtime, đích và downstream thật chưa kiểm.
Chỉ PASS logic fixture; không có sửa master, chạy DTP hay publish.
```

Có thể dùng câu khác miễn giữ đúng scope, read policy, SRC1+MD2, artifact F06 và giới hạn. Bản đã điền ở mục 9.4 và bản trả lời đều tách kết quả học tập khỏi quyền thao tác thật.

Không ghi “toàn nguồn đầy đủ”: ledger bảo toàn toàn nguồn, nhưng projection báo cáo theo dept còn thiếu hai fact. Tính đầy đủ của sổ phân loại và tính đầy đủ của tập được công bố là hai tiêu chí riêng trong hợp đồng này.

</details>

## Câu hỏi tự kiểm tra

1. Khi chưa đọc được snapshot master do thiếu quyền, có thể gán MISSING_MASTER cho fact không? Vì sao?
2. Vì sao đã có SID hoặc text chưa đủ chứng minh thuộc tính department đúng cho ngày chứng từ?
3. Cùng cc và cùng amount có đủ để dùng chung một kết quả lookup cho hai fact không?
4. Vì sao thêm master có thể làm tiền ACCEPT giảm mà chất lượng dữ liệu lại tăng?
5. Nếu master thay giữa hai package của cùng request, bằng chứng nào cần thêm trước khi nói cả request dùng cùng cut?
6. Tại sao một artifact cho phép sửa mã nguồn của F06 không cho phép sửa F12 hoặc tự chạy Error DTP?
7. Oracle PASS và ACCEPT+HOLD bằng raw có chứng minh projection báo cáo toàn nguồn đã đủ không?

<details>
<summary>Đáp án gợi ý cho bảy câu tự kiểm tra</summary>

1. Không. Chưa đọc được là thiếu evidence, khác với đã kiểm đúng tuple/phạm vi mà không có dòng; giữ HOLD_EVIDENCE và không thử vượt quyền để lấp khoảng trống.
2. SID, text và thuộc tính là các lớp kiểm khác nhau. Cần đúng compound key, interval và department bắt buộc tại ngày đã chốt; F11 có thể thiếu text mà vẫn đủ dept, còn F05 có text nhưng thiếu dept.
3. Không. Source/client/area và ngày tra có thể khác; fact K còn giữ company/year/document/item. Dùng chung chỉ khi hợp đồng lookup đủ tuple/effectivity và không gộp danh tính giao dịch ngoài ý muốn.
4. Khi khoản âm F09 được giải quyết, −1500 USD-cent chuyển từ HOLD sang ACCEPT, nên ACCEPT10000 thành8500. Điều tốt hơn là đúng disposition và đầy đủ K, không phải tăng tổng tiền bằng mọi cách.
5. Cần reference snapshot/version hoặc cơ chế bảo đảm/phát hiện cut đã được phép kiểm, cùng lineage của từng package. Một request ID không tự chứng minh master không đổi; fixture một lần evaluate không đo đồng thời thực.
6. Artifact chỉ bao phủ đúng fact/field/revision và before/after đã kê. Quyền sửa nguồn, quyền đọc tham chiếu và quyền thực thi là các cổng riêng; approved=true trong oracle chỉ là literal lab, không là phê duyệt SAP thật.
7. Không. Phép bảo toàn chỉ chứng minh ledger giải trình đủ raw của fixture; projection còn F04/F12 HOLD48000 VND. Cũng chưa chứng minh nguồn thật đầy đủ, runtime, quyền, cập nhật đích hoặc downstream.

</details>

## Checklist nghiệm thu

- [ ] Hợp đồng ghi grain, K fact6/master4, scope, source/master snapshot và postingDay; không dùng tên hoặc amount thay danh tính.
- [ ] Schema phân biệt null/blank/mã sai với sai kiểu object; primitive string và số không đầu được giữ, không trim hàng loạt.
- [ ] Missing master, gap, overlap, thiếu attribute và thiếu text có reason/chính sách riêng; lỗi quyền không bị gọi là master vắng.
- [ ] M01/M02 đúng biên30-06/01-07; F07/F08 giữ đúng area/source, không dùng M02 cho mọi cc000010.
- [ ] MD0/MD1 có7/8 ACCEPT; chỉ F03 đổi khi thêm master late có evidence; F04 chưa được suy giải quyết.
- [ ] MD2/SRC1 chỉ đổi F05/F06/F09/F10 so cut trước; F06 giữ before/after và chỉ cc/rev được phép sửa.
- [ ] Đủ14 ledger rows và mỗi K/id có một disposition; raw VND206000/USD8500-cent được bảo toàn theo currency, không cộng chéo.
- [ ] Projection cuối có12 ACCEPT/VND158000/USD8500-cent và10 nhóm; F05/F13 zero cùng hai nhóm zero còn tồn tại.
- [ ] HOLD cuối đúng F04/F12 và48000VND, được công khai như phần chưa đủ chứ không bị đổi thành FILTERED/default.
- [ ] Đối chiếu mọi payload/reason/ref/textState với expected độc lập; bù trừ F01/F14, mất zero, fan-out và sai namespace đều bị bắt.
- [ ] Hồ sơ tách projection đã vật chất hóa khỏi lookup động, ghi cut đích/downstream và phần evidence/quyền/retention còn thiếu.
- [ ] Kết luận chỉ PASS logic fixture; metadata/release/runtime/quyền thật chưa xác minh, không có kết nối, sửa nguồn/master, DTP, activation hoặc publish.

## 10. Kết luận và giới hạn sử dụng

Thiết kế xử lý thiếu master phải trả lời ba câu hỏi bằng artifact: dòng nào chưa đủ vì nguyên nhân gì, bằng chứng mới cho phép thay đổi chính xác điều gì, và tập số liệu nào người dùng thực sự đang nhìn thấy. Khi ba câu hỏi này rõ, việc chọn rule lookup hay cơ chế xử lý lỗi mới có tiêu chí để kiểm.

Trong case MD-ROUTE-v1, nguồn206000VND/8500USD-cent không đổi nhưng ACCEPT đi từ7 lên8 rồi12 dòng. Master late giải quyết F03; ba điều chỉnh master và một source correction giải quyết F05/F06/F09/F10. F04/F12 còn HOLD48000VND. Đó là kết luận có điều kiện của một fixture, không phải lỗi cần che bằng mặc định.

Trước khi dùng thiết kế tương tự ở hệ thống thật, những phần còn chưa được chứng minh gồm: metadata và release/runtime, nguồn master có đủ phạm vi/đúng hiệu lực, ngữ nghĩa field/SID và ràng buộc thật, quyền đọc/sửa/thực thi, retention, xử lý package/đồng thời, checkpoint delta, downstream và hiệu năng. Bài không thay một trong các bằng chứng này bằng token, mô phỏng hay ảnh màu request.

## Tài liệu tham khảo

Các tài liệu SAP dưới đây hỗ trợ ranh giới sản phẩm và khái niệm. Dữ liệu MD-ROUTE-v1, reason codes, artifact, số tiền và thuật toán ledger là thiết kế riêng của bài. Trang SAP Learning được mở kiểm nội dung; các mục Help tương ứng được kiểm qua nội dung lập chỉ mục khi trang chỉ hiển thị vỏ giao diện. Tài liệu2021.00 hoặc đường dẫn Help lịch sử không chứng minh hành vi mọi bản BW/4HANA hiện hành; phải đối chiếu release/runtime của landscape thực tế. Không coi nội dung SAP Notes cần đăng nhập là đã đọc đủ chỉ từ một trang nhắc số Note.

1. [Creating Transformations and Data Transfer Processes](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/creating-transformations-and-data-transfer-processes_f772de2b-15ca-41ae-993d-da2e00e748b3): phân vai Transformation/DTP và ngữ cảnh xử lý record lỗi.
2. [Using Transformation Rules](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-transformation-rules_d36d3738-909a-467d-b726-ab3d85a1edaf): lookup InfoObject/aDSO, ngày đọc và lựa chọn rule; không đồng nhất hành vi mọi loại lookup.
3. [Handling Data Records with Errors](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/42fbd598481e1a61e10000000a422035.html?locale=en-US): các vị trí kiểm lỗi khác nhau và DTIS trong BW/4HANA.
4. [Options for Error Handling, tài liệu2021.00](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/ff7b7fa599914d1db40804eaedb86084.html?version=2021.00): các lựa chọn tiếp tục/dừng/giữ lỗi theo cấu hình, cần kiểm release.
5. [Data Transfer Intermediate Storage](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/42fa1acfcf2c1aa2e10000000a422035.html): vai trò persistence xử lý lỗi, không là cam kết audit vô hạn.
6. [Implement Changes to Master Data](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/implement-changes-to-master-data_a2d99ba5-2ae8-462b-8529-c791aa587463): phân biệt thay giá trị và thay định nghĩa; cần cấp dữ liệu phù hợp cho nội dung mới.
7. [Identifying Runtime in Transformations](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/identifying-runtime-in-transformations_e644c38c-fad9-460d-bac8-a9cf201205c4): ABAP/SAP HANA runtime và kiểm sự hỗ trợ rule/routine.
