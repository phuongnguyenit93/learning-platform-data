# Chọn chế độ nạp và bộ lọc cho DTP

> **Trọng tâm bài học:** Chọn Full hoặc Delta bằng hợp đồng nguồn–đích và selection đã phân giải, rồi chứng minh từng khóa còn thuộc đúng phạm vi qua các điểm cắt. **Nguyên tắc cốt lõi:** Tách chế độ trích xuất, ảnh thay đổi và cách cập nhật; filter đúng phải giữ được đường chuyển trạng thái, còn tổng tiền khớp không thay thế bằng chứng đủ khóa và đầy đủ partition.

## Mục tiêu học tập

- Phân biệt extraction mode, ngữ nghĩa ảnh, cách ghi đích và phạm vi báo cáo bằng các bằng chứng riêng.
- Đặc tả scope SCOPE-2026-v1 cùng K bảy chiều, giá trị selection và quyết định FILTERED có thể đối chiếu.
- Tính current, receipt và tổng riêng VND/USD-cent tại C103, C106, C109 cùng các bucket company/currency.
- Phản bác filter OPEN mutable, cửa sổ chỉ kỳ hiện tại và Full-upsert bằng K hoặc payload cụ thể.
- Kiểm tra cả giao nhau lẫn bao phủ của partition, đồng thời giữ HOLD khi chưa có bằng chứng đầy đủ hoặc hỗ trợ Delta.
- Bàn giao hồ sơ mode/selection có tiêu chí PASS, FAIL, HOLD và tách kết quả offline khỏi quyền, release cùng runtime SAP chưa xác minh.

## 1. Chọn đúng tập dữ liệu trước khi chọn nút Full hay Delta

Một nhóm báo cáo chứng từ thấy tổng cuối ngày của công ty 1000 thấp hơn nguồn, trong khi DTP đều kết thúc thành công. Người vận hành đề nghị đổi sang Full để “lấy lại tất cả”. Đề nghị đó chưa trả lời ba câu hỏi: tất cả trong phạm vi nào, đích sẽ ghi đè hay cộng thêm, và chứng từ đã biến mất được phản ánh bằng cách nào? Nếu một bộ lọc đã loại mất bản sửa chứng từ cũ, đổi chế độ nhưng giữ cùng phạm vi sai vẫn không giải quyết được nguyên nhân.

Bài này thuộc chương **Biến đổi và DTP** của module **SAP Data Analytics**. Mục tiêu chuyên môn là lựa chọn có căn cứ giữa Full và Delta, rồi định nghĩa bộ lọc bảo toàn tập chứng từ cần cho báo cáo. Bài nối yêu cầu nghiệp vụ với hợp đồng nguồn–Transformation–đích, không phải hướng dẫn thao tác một tenant SAP.

**Ranh giới thực hành:** tất cả mã hệ thống, chứng từ, request, phiên bản và số tiền dưới đây đều giả lập. Mã JavaScript chỉ xử lý literal, Array và Map trong bộ nhớ, không gọi mạng, đọc bảng SAP, đăng ký subscription, sửa DTP, nạp, activation, reset delta hoặc xóa dữ liệu. Từ `FULL`, `DELTA`, `AFTER`, `DELETE`, `seq`, `rev` và các mã lỗi trong oracle là ngôn ngữ mô hình của bài; không phải bản sao giao thức hay thông báo runtime SAP.

SAP phân biệt Transformation, nơi xác định quy tắc tạo trường đích, với DTP, nơi quyết định dữ liệu nào được chuyển và cách chuyển. Filter có thể biểu diễn giá trị đơn, nhiều lựa chọn hoặc khoảng; khả năng cụ thể phải đối chiếu object và release. [SAP Learning: Creating Transformations and Data Transfer Processes](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/creating-transformations-and-data-transfer-processes_f772de2b-15ca-41ae-993d-da2e00e748b3)

Trong phần còn lại, “được chọn” chỉ nghĩa là thuộc tập được hợp đồng lab định nghĩa. Nó không có nghĩa người học được cấp quyền đọc nguồn thật, xuất dữ liệu hoặc thay đổi cấu hình. Bằng chứng kỹ thuật, tính đầy đủ và quyền sử dụng là những cổng độc lập.

## 2. Full, Delta và cách cập nhật đích trả lời ba câu hỏi khác nhau

### 2.1. Full không có nghĩa toàn doanh nghiệp

Ở mức khái niệm, Full đọc lại tập nguồn thuộc selection của lần tải. Nếu filter chỉ có hai công ty thì Full không phải toàn bộ công ty. Nếu người dùng chỉ được nhìn một phần thì một preview đủ số dòng trong quyền nhìn đó vẫn chưa chứng minh nguồn nghiệp vụ đầy đủ. Nếu cùng một nhãn nguồn có nhiều client hoặc ledger, tên DTP không tự gộp chúng thành một phạm vi hợp lệ.

SAP Learning minh họa Full/Delta và filter như những thiết lập riêng trong một luồng tải Corporate Memory. Bài này sử dụng sự phân biệt đó, không nhận cấu hình minh họa của khóa học là cấu hình sẵn có ở mọi hệ thống. [SAP Learning: Loading Data into the Corporate Memory Layer](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/loading-data-into-the-corporate-memory-layer_e31b1a1c-9aa1-4a93-9258-0b79d4178941)

Vì vậy, một hồ sơ Full cần ghi ít nhất:

- Object nguồn, phiên bản cấu trúc và phạm vi quyền đã được phê duyệt.
- Ý nghĩa một dòng và khóa nghiệp vụ đầy đủ.
- Bộ lọc đã phân giải thành giá trị cụ thể, không chỉ tên biến “kỳ hiện tại”.
- Điểm cắt và bằng chứng mỗi partition/page cần thiết đã được nhận.
- Trạng thái đích trước lần tải; chế độ ghi đè, cộng hay lưu lịch sử.
- Cách xử lý dòng không xuất hiện trong ảnh hiện tại.

Một file chỉ chứa A=120 có thể là Full đầy đủ của công ty chỉ có A, hoặc phần đầu của tập còn B=50. Cùng payload đó không tự chứng minh xóa B. Suy luận về sự vắng mặt phải có phạm vi và tính đầy đủ trước khi có hành động phục hồi.

### 2.2. Delta không phải phép trừ hai tổng

Delta liên quan đến phần thay đổi mà cơ chế nguồn và tiến trình chuyển dữ liệu cung cấp. Một Delta có thể chứa ảnh sau, chênh lệch cộng, ảnh trước/sau hoặc cách biểu diễn được provider hỗ trợ. Nhãn Delta không đủ để quyết định dùng SUM hay overwrite. Cần biết dạng ảnh, thứ tự và hành vi xóa.

SAP mô tả delta process cùng record mode và serialization; nguồn gửi ảnh sau cần cách cập nhật phù hợp, còn ảnh chênh lệch có ý nghĩa toán học khác. Không suy ngữ nghĩa của provider chỉ từ một trường timestamp. [SAP Learning: Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties)

Một báo cáo có tổng VND tăng 35.000 không có nghĩa Delta là một dòng +35.000. Trong fixture, nhiều thay đổi bù nhau, có chuyển trạng thái không đổi tiền, xóa một dòng và giữ một dòng zero. Tập sự kiện, tập khóa và tổng tiền đo những đối tượng khác nhau.

### 2.3. Extraction mode không thay hợp đồng ghi của đích

| Câu hỏi | Ví dụ câu trả lời | Điều chưa được chứng minh |
|---|---|---|
| Đọc phần nào của nguồn? | Full trong scope năm 2026, công ty 1000/2000 | Đích có tự xóa dòng vắng hay không |
| Phần thay đổi có hình gì? | AFTER đầy đủ và DELETE bằng K | SAP thật có phát đủ các thay đổi đó không |
| Ghi vào đích thế nào? | Thay trạng thái theo K sau kiểm thứ tự | Hai lần Full có được cộng như hai giao dịch không |
| Báo cáo đọc mốc nào? | Current tại cut109 | Tất cả đích đã cùng cut chưa |
| Ai được phép quyết định? | Hồ sơ thiết kế chờ người có thẩm quyền | Người học được phép chạy lại request thật |

SAP mô tả Standard aDSO với semantic key và các lựa chọn cập nhật key figure như Overwrite, Add hoặc Not Update. Chọn extraction mode không tự thay thế lựa chọn cập nhật đó. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1)

Trong bài, oracle dùng current Map theo khóa và AFTER thay trọn payload. Nó không mô phỏng inbound table, change log, activation, rollback hoặc transaction của aDSO. Kết quả đúng của Map là bằng chứng cho hợp đồng logic nhỏ, không phải chứng nhận runtime.

## 3. Một hợp đồng lựa chọn cần tồn tại trước lịch chạy

### 3.1. Định danh selection bằng giá trị, không bằng nhãn

Một scope có thể được mô tả bằng tuple:

```text
scopeId      = SCOPE-2026-v1
source       = S4A
client       = 100
fiscalYear   = 2026
ledger       = 0L
companies    = [1000, 2000]
postingMonth = ALL_WITHIN_FISCAL_YEAR
status       = ALL
```

Đây là literal giả lập, không phải cú pháp tạo DTP. Mã công ty, client, item và năm được giữ là chuỗi. `ALL` trong hai dòng cuối là tuyên bố phạm vi của hồ sơ, không phải giá trị đặc biệt mà người học nhập vào một trường SAP.

Hai filter có tên giống nhau nhưng một cái phân giải thành `202612`, cái kia thành `202611–202612` không phải cùng selection. Ngược lại, thứ tự `[2000,1000]` không làm thay đổi ý nghĩa tập công ty; một bản hồ sơ chuẩn hóa có thể sắp thứ tự để so sánh, nhưng không được âm thầm đổi nội dung.

Khi định danh một lần chuyển, cần giữ cả scope revision, source cut, rule revision và target grain. Tránh dùng duy nhất “DTP doanh thu tháng này”, vì nhãn đó giấu việc tháng đã đổi và chứng từ kỳ trước có thể vẫn được sửa.

### 3.2. Ba trạng thái hỗ trợ thay vì đoán có/không

| Hồ sơ nguồn giả lập | Yêu cầu | Kết luận offline |
|---|---|---|
| Có bằng chứng DELTA đúng object/release và hợp đồng ảnh | DELTA | Có thể tiếp tục kiểm logic fixture, chưa cấp quyền runtime |
| Tài liệu đúng phạm vi nói không hỗ trợ DELTA | DELTA | Từ chối phương án DELTA trong hồ sơ đó |
| Chưa tìm thấy bằng chứng hỗ trợ hoặc cấm | DELTA | HOLD_EVIDENCE, không biến unknown thành false |
| Có Full phù hợp, chưa có bằng chứng xử lý mất dòng | FULL current | Được kiểm tải lại giá trị có mặt; chưa kết luận đồng bộ xóa |
| Có chữ “delta” nhưng không biết mode/thứ tự | DELTA current | HOLD_CONTRACT |

Trang SAP Help về General Properties liệt kê lựa chọn Full/Delta và các giới hạn tùy loại nguồn. Trang trong tài liệu BW/4HANA 2.0 được tham chiếu ở đây chỉ xác minh qua phần nội dung được lập chỉ mục; cần kiểm lại tài liệu release đang dùng khi triển khai. [SAP Help: Editing General Properties, version 2021.00](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/4e1e85bf7d7443949ea24419960bf918.html?locale=en-US&state=PRODUCTION&version=2021.00)

Một người rà soát tốt không chọn Delta chỉ vì ít dòng hơn. Họ hỏi phần thay đổi đó có đủ để tái tạo trạng thái cần báo cáo không. Tương tự, không chọn Full chỉ vì dễ giải thích: một bản Full lớn nhưng thiếu partition vẫn không đủ bằng chứng.

### 3.3. Bộ lọc là một phần của lịch sử dữ liệu

Đổi filter không chỉ là tối ưu hiệu năng. Nó có thể thay tập chứng từ được giữ trong đích và làm đứt so sánh giữa baseline với các lần sau. Nếu người dùng muốn thu hẹp từ hai công ty xuống một, cần giải thích dữ liệu công ty còn lại trong đích sẽ có vai trò gì. Không nhận việc “không tải tiếp” là bằng chứng “đã xóa khỏi báo cáo”.

Nếu mở rộng từ công ty 1000 sang 1000/2000, một Delta mới không tự chứng minh đã có lịch sử 2000. Cần hồ sơ baseline và cầu nối phạm vi. Bài không đưa lệnh reset/init để xử lý tình huống này; chỉ yêu cầu giữ HOLD cho đến khi có thiết kế, bằng chứng và phê duyệt phù hợp.

## 4. Chọn filter bền vững và kiểm giao nhau, bao phủ

### 4.1. Filter trên trường có thể đổi cần được xem là rủi ro dữ liệu

SAP Learning khuyến nghị dùng trường ổn định trong filter Delta và phân biệt điều kiện disjoint của nhiều Delta DTP cùng đích với khả năng overlap của Full. Đây là hướng dẫn theo ngữ cảnh khóa học ODP_SAP; phải đối chiếu khả năng áp dụng của nguồn, đích và release thật. [SAP Learning: Implementing Delta Loads with ODP_SAP](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/implementing-delta-loads-with-odp-sap)

Lý do nghiệp vụ có thể thấy ngay trong mô hình ảnh sau: nếu chỉ lấy `status=OPEN`, dòng A đã có ở đích khi OPEN nhưng bản sửa CLOSED của A bị loại, A có thể ở lại với trạng thái cũ. Không có lỗi cộng tiền nào trong phép lọc; lỗi nằm ở hợp đồng trạng thái mà bộ lọc làm mất đường chuyển ra khỏi tập.

Một giải pháp thiết kế cần đánh giá là giữ luồng current đầy đủ trong scope ổn định, sau đó áp điều kiện OPEN trên trạng thái đã được đối chiếu. Đây là đề xuất logic cho fixture, không phải chỉ thị thay kiến trúc hay quyền truy cập thật. Các cơ chế nguồn phát ảnh trước/sau hoặc retraction có thể khác; không dùng ví dụ AFTER này để khẳng định mọi bộ lọc Delta trên mọi nguồn đều có cùng kết quả.

### 4.2. Hai điều kiện phải kiểm riêng

Gọi U là tập K thuộc phạm vi yêu cầu, P1 và P2 là tập K hai partition dự kiến nhận:

- **Không trùng:** `P1 ∩ P2 = ∅` khi thiết kế yêu cầu mỗi dòng chỉ do một luồng sở hữu.
- **Đủ bao phủ:** `P1 ∪ P2 = U`.

Không trùng không có nghĩa đủ. Hai luồng đều chỉ bao phủ một nửa số công ty có thể hoàn toàn disjoint nhưng vẫn bỏ phần còn lại. Ngược lại, đủ bao phủ không có nghĩa không trùng: một luồng lấy 1000, luồng kia lấy 1000/2000 phủ hết nhưng nhận lại toàn bộ 1000.

Ở fixture, partition bằng company chỉ được coi ổn định vì hợp đồng giả lập xác định company là thành phần K bất biến. Nếu nghiệp vụ thực sự cho phép chuyển công ty bằng thay đổi khóa, cần quy tắc xóa/tạo mới và bằng chứng khác; không đem giả định bất biến của lab áp sang dữ liệu thật.

### 4.3. Boundary và exclusion phải được viết ra

Khoảng thời gian “tháng 12” cần nói theo ngày chứng từ, ngày ghi sổ hay thời điểm thay đổi. Một phép chọn đúng theo postingMonth có thể không phù hợp để bắt bản sửa tháng 11. Trường nào được dùng cho tiến trình thay đổi và trường nào xác định phạm vi báo cáo phải được tách riêng.

Trong hồ sơ thực, cần nêu inclusive/exclusive, múi giờ nếu dùng timestamp, cách xử lý rỗng và giá trị ngoài miền. Bài chỉ dùng năm/kỳ dạng chuỗi đã kiểm miền; không mô phỏng múi giờ SAP hoặc lịch tài chính đặc biệt. Không lấp thiếu bằng chứng bằng một điều kiện “lớn hơn hôm qua” có vẻ tiện.

Nếu có include và exclude cùng tác động, hãy đưa ra ví dụ thuộc cả hai và nói rõ quyết định cuối. Đừng suy phép OR/AND từ bố cục một ảnh chụp. Trong oracle bên dưới, điều kiện scope được viết thành phép AND tường minh, còn danh sách công ty là phép membership OR. Đó là ngữ nghĩa lab đã định nghĩa, không phải parser tổng quát của selection SAP.

Sơ đồ quyết định sau là hồ sơ kiểm chứng logic. Nhánh Full không tự thực hiện replacement, còn nhánh Delta chỉ tiếp tục khi có bằng chứng đúng tổ hợp nguồn; cả hai đều phải quay về cùng scope/cut để đối chiếu.

```mermaid
flowchart TD
    A["Câu hỏi báo cáo và grain current"] --> B["Chốt scope, K, baseline và cut"]
    B --> C["Đánh giá bằng chứng nguồn và mode"]
    C -->|"FULL"| D["Kiểm manifest, partition và tính đầy đủ"]
    C -->|"DELTA"| E["Kiểm hỗ trợ, dạng ảnh và thứ tự"]
    C -->|"Chưa rõ"| F["HOLD evidence; không đoán hỗ trợ"]
    D -->|"Đủ cùng phạm vi"| G["Xác định cách cập nhật và absence"]
    D -->|"Thiếu hoặc khác cut"| F
    E -->|"Có hợp đồng"| H["Chọn filter ổn định; kiểm overlap và coverage"]
    E -->|"Thiếu hợp đồng"| F
    H --> G
    G --> I["Tạo ứng viên offline; giữ disposition và receipt"]
    I --> J["So K, payload, multiplicity và bucket"]
    J -->|"Khớp"| K["PASS logic fixture; SAP chưa xác minh"]
    J -->|"Lệch"| L["FAIL ứng viên; giữ expected và bằng chứng"]
```

## 5. Fixture F005: scope năm ổn định, ảnh hiện tại và chín sự kiện

### 5.1. Grain, khóa và đơn vị

Một dòng current là một item chứng từ tại một source/client/company/fiscalYear/ledger cụ thể. Khóa bảy chiều là:

```text
K = [source, client, company, fiscalYear, ledger, document, item]
```

Ref A–O chỉ giúp đọc bảng, không phải K. Trong mã, `year` và `doc` là bí danh ngắn của `fiscalYear` và `document`, không phải hai chiều khóa bổ sung. Amount dùng số nguyên: VND theo đồng giả lập, USD theo cent. Không dùng phép chia 100 cho VND, không đổi tiền và không cộng hai currency thành một tổng. `status`, `period`, `currency`, `minor` và `rev` không được thêm vào K để né cập nhật.

Tất cả baseline có `rev=1`. Các thành phần không ghi khác trong bảng mặc định là `source=S4A`, `client=100`, `fiscalYear=2026`, `ledger=0L`, `item=001`. Dòng B có item 002, các dòng J/K/L/M ghi rõ một thành phần namespace khác. Khi dựng literal oracle, mọi thành phần đều hiện đầy đủ; mặc định chỉ là cách trình bày bảng.

| Ref | Khác mặc định | Company | Document | Item | Period | Status | Currency | Minor |
|---|---|---|---|---|---|---|---|---:|
| A | — | 1000 | 9001 | 001 | 202612 | OPEN | VND | 100000 |
| B | — | 1000 | 9001 | 002 | 202612 | CLOSED | VND | -20000 |
| C | — | 1000 | 9002 | 001 | 202612 | OPEN | VND | 0 |
| D | — | 1000 | 9003 | 001 | 202612 | OPEN | USD | 5000 |
| E | — | 2000 | 9001 | 001 | 202612 | OPEN | VND | 50000 |
| F | — | 2000 | 9004 | 001 | 202612 | CLOSED | VND | 30000 |
| G | — | 2000 | 9005 | 001 | 202612 | OPEN | USD | 4000 |
| H | — | 2000 | 9006 | 001 | 202612 | OPEN | VND | 10000 |
| I | — | 3000 | 9007 | 001 | 202612 | OPEN | VND | 90000 |
| J | fiscalYear=2025 | 1000 | 9008 | 001 | 202512 | OPEN | VND | 60000 |
| K | source=S4B | 1000 | 9001 | 001 | 202612 | OPEN | VND | 100000 |
| L | client=200 | 1000 | 9001 | 001 | 202612 | OPEN | VND | 100000 |
| M | ledger=2L | 1000 | 9001 | 001 | 202612 | OPEN | VND | 80000 |
| N | — | 1000 | 9009 | 001 | 202611 | CLOSED | VND | 25000 |

Scope SCOPE-2026-v1 chọn đúng A/B/C/D/E/F/G/H/N: 9 K. I/J/K/L/M là 5 FILTERED có lý do lần lượt company/year/source/client/ledger; không gọi chúng là lỗi dữ liệu và không bỏ khỏi manifest nguồn. N thuộc scope dù kỳ 202611, vì phạm vi cần theo dõi mọi chứng từ của năm đã chốt, không chỉ kỳ hiện tại.

Các tổng baseline được đặt trước để người học tự đối chiếu: VND195000 và USD9000 cent. Count theo company 1000 là 5, company 2000 là 4. Hai company và hai currency tạo bốn bucket có mặt, không phải mọi tổ hợp đều có cùng số dòng.

### 5.2. Hợp đồng sự kiện

Sau baseline cut100, nguồn lab cung cấp các sự kiện seq101–109. Hợp đồng là AFTER đầy đủ hoặc DELETE chỉ có K/rev. `rev` tăng trên cùng K; `seq` tăng trên toàn batch, kể cả sự kiện ngoài scope. Nhận lại cùng eventId và payload là DUPLICATE; eventId cũ nhưng payload khác là xung đột. Đây là hàng rào của mô hình, không phải khẳng định DTP thật có các trường này.

| Event | Seq | Ref | Mode | Rev | Period | Status | Currency | Minor | Ý nghĩa |
|---|---:|---|---|---:|---|---|---|---:|---|
| e101 | 101 | A | AFTER | 2 | 202612 | CLOSED | VND | 120000 | Ra khỏi tập OPEN, tiền tăng 20000 |
| e102 | 102 | B | AFTER | 2 | 202612 | OPEN | VND | -15000 | Vào OPEN, tiền tăng 5000 |
| e103 | 103 | F | DELETE | 2 | — | — | — | — | Xóa tường minh dòng 30000 |
| e104 | 104 | D | AFTER | 2 | 202612 | OPEN | USD | 6500 | USD tăng 1500 cent |
| e105 | 105 | O | AFTER | 1 | 202612 | OPEN | VND | 40000 | Tạo mới company 1000/doc9010/item001 |
| e106 | 106 | N | AFTER | 2 | 202611 | CLOSED | VND | 35000 | Sửa chứng từ kỳ trước, tăng 10000 |
| e107 | 107 | E | AFTER | 2 | 202612 | CLOSED | VND | 50000 | Đổi status, tiền không đổi |
| e108 | 108 | H | AFTER | 2 | 202612 | OPEN | VND | 0 | H vẫn tồn tại với zero |
| e109 | 109 | I | AFTER | 2 | 202612 | OPEN | VND | 100000 | Ngoài company scope, FILTERED |

Thứ tự giao là e101,e102,e103,e104,e105,e106,e107,e108,e109,e102,e107. Có 11 receipt, 9 event duy nhất, 8 APPLIED, 1 FILTERED và 2 DUPLICATE. Replay e107 không tạo thêm một thay đổi status; lần đầu e107 không phải duplicate chỉ vì amount vẫn 50000.

Không suy xóa từ sự vắng mặt trong một packet Delta. e103 mới là bằng chứng xóa F theo hợp đồng lab. Nhiều K không có sự kiện, như C/G, vẫn phải được giữ nguyên trong current.

### 5.3. Snapshot cuối độc lập

| Ref | Company | Document | Item | Period | Status | Currency | Minor | Rev |
|---|---|---|---|---|---|---|---:|---:|
| A | 1000 | 9001 | 001 | 202612 | CLOSED | VND | 120000 | 2 |
| B | 1000 | 9001 | 002 | 202612 | OPEN | VND | -15000 | 2 |
| C | 1000 | 9002 | 001 | 202612 | OPEN | VND | 0 | 1 |
| D | 1000 | 9003 | 001 | 202612 | OPEN | USD | 6500 | 2 |
| E | 2000 | 9001 | 001 | 202612 | CLOSED | VND | 50000 | 2 |
| G | 2000 | 9005 | 001 | 202612 | OPEN | USD | 4000 | 1 |
| H | 2000 | 9006 | 001 | 202612 | OPEN | VND | 0 | 2 |
| N | 1000 | 9009 | 001 | 202611 | CLOSED | VND | 35000 | 2 |
| O | 1000 | 9010 | 001 | 202612 | OPEN | VND | 40000 | 1 |

Snapshot này được đặc tả bằng literal riêng, không lấy output của hàm apply làm expected. Mọi dòng dùng namespace mặc định S4A/100/2026/0L. F vắng; O có; C/H zero còn. Có 10 K từng thuộc scope nhưng current chỉ 9 K. Hai chỉ số đó không bằng số event hoặc số receipt.

| Mốc | Current K | VND | USD-cent |
|---|---:|---:|---:|
| C100 | 9 | 195000 | 9000 |
| C103 | 8 | 190000 | 9000 |
| C106 | 9 | 240000 | 10500 |
| C109 | 9 | 230000 | 10500 |

Tính tay VND: `195000+20000+5000-30000+40000+10000+0-10000=230000`. USD chỉ đổi D từ 5000 lên 6500, nên `9000+1500=10500` cent. e109 không làm tăng target. Bốn bucket cuối là 1000/VND: 5 dòng/180000; 1000/USD: 1/6500; 2000/VND: 2/50000; 2000/USD: 1/4000.

## 6. Những kiểu chọn sai mà trạng thái kỹ thuật không giải thích được

### 6.1. Lọc OPEN trên ảnh sau làm mất đường ra

Để minh họa riêng, dựng target OPEN ban đầu từ A/C/D/E/G/H. Sau đó chỉ nhận các AFTER có status OPEN. Đây là thuật toán sai có chủ đích, không phải mô tả cách mọi provider SAP xử lý filter.

- e101 của A thành CLOSED bị bỏ, A cũ 100000/OPEN còn trong target.
- e102 đưa B vào OPEN với -15000.
- e107 của E thành CLOSED bị bỏ, E cũ 50000/OPEN còn.
- e108 cập nhật H thành 0 nhưng vẫn giữ K.

Kết quả sai có 8 K, VND175000 và USD10500 cent. Kết quả OPEN đúng, tính từ current cuối đầy đủ, chỉ có B/C/D/G/H/O:6 K, VND25000 và USD10500 cent. Chênh lệch 150000 VND chính là hai payload cũ A/E bị giữ thừa. Mọi phép cộng đều đúng trên tập mà thuật toán sai tạo ra; lỗi là tập đó không còn trả lời câu hỏi OPEN hiện tại.

Không sửa bằng cách đổi CLOSED thành 0, vì 0 vẫn là một trạng thái có K. Cũng không tự xóa A/E ở hệ thống thật sau khi thấy bài tập. Hồ sơ cần ghi predicate mutable, loại ảnh nguồn, cách thoát tập đã được chứng minh và phương án kiến trúc được người có thẩm quyền xem xét.

### 6.2. Chỉ lấy kỳ hiện tại làm mất bản sửa N

Nếu baseline năm đầy đủ nhưng sau đó chỉ chuyển sự kiện period202612, e106 bị bỏ. N còn 25000 thay vì 35000. Current vẫn 9 K, USD vẫn10500 cent, nhưng VND chỉ 220000. Trường hợp này được giữ là một ứng viên sai độc lập với ví dụ OPEN; không cộng hai lỗi để báo một mức lệch chung.

Nếu hai dòng khác vô tình bù 10000, tổng VND cũng có thể khớp. Vì vậy việc phát hiện N cần diff theo K/payload, không chỉ một ngưỡng chênh tổng. Một tổng đúng không chứng minh cửa sổ thời gian đã bao phủ các thay đổi ngoài kỳ.

### 6.3. Full ghi đè không tự phản ánh F đã biến mất

Một Full cuối đầy đủ của scope có 9 K đúng như bảng 5.3. Nếu chỉ upsert các dòng có mặt vào baseline mà không có hợp đồng xử lý vắng mặt, F cũ 30000 vẫn còn. Ứng viên thành 10 K/VND260000/USD10500 cent. Gọi quá trình ấy là “Full overwrite” không tạo ra delete bằng lời nói.

SAP có tình huống Snapshot Support để xác định thay đổi từ các ảnh Full, khác với lưu nhiều snapshot có thêm thời điểm vào khóa. Muốn suy vắng mặt, dữ liệu phải đủ trong phạm vi nhất quán; một partition bị thiếu không phải chứng từ bị xóa. Bài chỉ đối chiếu logic, không bật tính năng hoặc xóa dữ liệu. [SAP Learning: Use Field-Based Modeling in Snapshot Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-field-based-modeling-in-snapshot-scenarios_a4887ed2-c7f6-466d-aaec-9f5d926ffd97)

Một ảnh đúng sau được tải lại bằng cộng có thể sai dù nguồn không thay: cộng hai bản cuối cho 18 receipt-row và VND460000/USD21000 cent, không phải current 9. Ngược lại, một snapshot replacement logic chỉ có ý nghĩa trong mô hình nếu manifest cùng scope/cut đầy đủ. Không lấy chữ `complete=true` do chính caller gán làm bằng chứng nguồn thật đã đầy đủ.

## 7. Oracle JavaScript: chọn, chuyển, kiểm và phản chứng trong bộ nhớ

Mã tự chứa sau kiểm literal nguồn, event, expected và các ứng viên sai. Có thể đọc hoàn toàn ngoại tuyến. Nếu người học chạy trong môi trường Node cục bộ được phép, đoạn mã chỉ dùng bộ nhớ và stdout; không đọc hoặc ghi file. Kết quả PASS không kiểm SAP, tốc độ tải, đồng thời, độ bền, queue retention hoặc quyền thực.

```javascript
const assert = require("node:assert/strict");
let checks = 0;
const ok = (v, label) => { assert.ok(v, label); checks++; };
const same = (a,b,label) => { assert.deepEqual(a,b,label); checks++; };
const clone = x => structuredClone(x);
const signature = x => JSON.stringify(x);
function fail(code) { throw Error(code); }
function bad(fn, code, label) {
  let actual = "NO_ERROR";
  try { fn(); } catch(e) { actual = e.message; }
  same(actual, code, label);
}
const scope = {
  id:"SCOPE-2026-v1", source:"S4A", client:"100",
  year:"2026", ledger:"0L", companies:["1000","2000"]
};
const keyFields = ["source","client","company","year","ledger","doc","item"];
function row(ref, company, doc, item, period, status, currency, minor, extra={}) {
  return {ref,source:"S4A",client:"100",company,year:"2026",ledger:"0L",
    doc,item,period,status,currency,minor,rev:1,...extra};
}
const raw = [
 row("A","1000","9001","001","202612","OPEN","VND",100000),
 row("B","1000","9001","002","202612","CLOSED","VND",-20000),
 row("C","1000","9002","001","202612","OPEN","VND",0),
 row("D","1000","9003","001","202612","OPEN","USD",5000),
 row("E","2000","9001","001","202612","OPEN","VND",50000),
 row("F","2000","9004","001","202612","CLOSED","VND",30000),
 row("G","2000","9005","001","202612","OPEN","USD",4000),
 row("H","2000","9006","001","202612","OPEN","VND",10000),
 row("I","3000","9007","001","202612","OPEN","VND",90000),
 row("J","1000","9008","001","202512","OPEN","VND",60000,{year:"2025"}),
 row("K","1000","9001","001","202612","OPEN","VND",100000,{source:"S4B"}),
 row("L","1000","9001","001","202612","OPEN","VND",100000,{client:"200"}),
 row("M","1000","9001","001","202612","OPEN","VND",80000,{ledger:"2L"}),
 row("N","1000","9009","001","202611","CLOSED","VND",25000)
];
const O = row("O","1000","9010","001","202612","OPEN","VND",40000);
const refs = new Map([...raw,O].map(r=>[r.ref,r]));
function key(r) { return keyFields.map(f=>r[f]); }
function keyValid(k) {
  return Array.isArray(k) && k.length===7 &&
    [0,1,2,3,4,5,6].every(i=>Object.hasOwn(k,i) &&
      typeof k[i]==="string" && k[i].length>0);
}
function keyText(k) { return signature(k); }
function validateScope(s) {
  if (!s || s.id!==scope.id || s.source!=="S4A" || s.client!=="100" ||
      s.year!=="2026" || s.ledger!=="0L" ||
      signature(s.companies)!==signature(["1000","2000"])) fail("SCOPE");
}
function inScope(k) {
  return k[0]===scope.source && k[1]===scope.client &&
    scope.companies.includes(k[2]) && k[3]===scope.year && k[4]===scope.ledger;
}
function payloadValid(p) {
  return p && typeof p.period==="string" && /^20\d{2}(0[1-9]|1[0-2])$/.test(p.period) &&
    typeof p.status==="string" && ["OPEN","CLOSED"].includes(p.status) &&
    typeof p.currency==="string" && ["VND","USD"].includes(p.currency) &&
    Number.isSafeInteger(p.minor);
}
function validateRow(r) {
  if (!r || !keyValid(key(r)) || typeof r.ref!=="string" ||
      !Number.isSafeInteger(r.rev) || r.rev<1 || !payloadValid(r)) fail("ROW");
}
function payload(r) {
  return {period:r.period,status:r.status,currency:r.currency,minor:r.minor};
}
function normalized(rows) {
  return rows.map(r=>[keyText(key(r)),r.rev,payload(r)])
    .sort((a,b)=>a[0].localeCompare(b[0]));
}
function uniqueRows(rows) {
  rows.forEach(validateRow);
  if (new Set(rows.map(r=>keyText(key(r)))).size!==rows.length) fail("DUP_K");
}
function money(rows) {
  const result = {VND:0n,USD:0n};
  for (const r of rows) result[r.currency]+=BigInt(r.minor);
  return Object.fromEntries(Object.entries(result).map(([k,v])=>[k,v.toString()]));
}
function groups(rows) {
  const b = new Map();
  for (const r of rows) {
    const k = r.company+"/"+r.currency;
    const v = b.get(k)??[0,0n]; v[0]++;v[1]+=BigInt(r.minor);b.set(k,v);
  }
  return [...b.entries()].sort(([a],[b])=>a.localeCompare(b))
    .map(([k,[n,v]])=>[k,n,v.toString()]);
}
function fullSelect(rows, manifest) {
  if (!manifest || manifest.scopeId!==scope.id || manifest.cut!==109 ||
      manifest.complete!==true || signature(manifest.partitions)!=='["1000","2000"]')
    fail("FULL_MANIFEST");
  uniqueRows(rows);
  const accepted = rows.filter(r=>inScope(key(r)));
  return {accepted:clone(accepted),filtered:rows.length-accepted.length};
}
const baseline = raw.filter(r=>inScope(key(r)));
uniqueRows(raw);
same([raw.length,baseline.length,raw.length-baseline.length],[14,9,5],"baseline selection");
same(money(baseline),{VND:"195000",USD:"9000"},"baseline totals");
const after = (id,seq,ref,rev,p) => ({
  id,seq,key:key(refs.get(ref)),ref,rev,mode:"AFTER",p:clone(p)
});
const events = [
 after("e101",101,"A",2,{period:"202612",status:"CLOSED",currency:"VND",minor:120000}),
 after("e102",102,"B",2,{period:"202612",status:"OPEN",currency:"VND",minor:-15000}),
 {id:"e103",seq:103,key:key(refs.get("F")),ref:"F",rev:2,mode:"DELETE"},
 after("e104",104,"D",2,{period:"202612",status:"OPEN",currency:"USD",minor:6500}),
 after("e105",105,"O",1,{period:"202612",status:"OPEN",currency:"VND",minor:40000}),
 after("e106",106,"N",2,{period:"202611",status:"CLOSED",currency:"VND",minor:35000}),
 after("e107",107,"E",2,{period:"202612",status:"CLOSED",currency:"VND",minor:50000}),
 after("e108",108,"H",2,{period:"202612",status:"OPEN",currency:"VND",minor:0}),
 after("e109",109,"I",2,{period:"202612",status:"OPEN",currency:"VND",minor:100000})
];
const deliveries = [...events,clone(events[1]),clone(events[6])];
// The expected current state is a separate literal, not apply() output.
const expected = [
 row("A","1000","9001","001","202612","CLOSED","VND",120000,{rev:2}),
 row("B","1000","9001","002","202612","OPEN","VND",-15000,{rev:2}),
 row("C","1000","9002","001","202612","OPEN","VND",0),
 row("D","1000","9003","001","202612","OPEN","USD",6500,{rev:2}),
 row("E","2000","9001","001","202612","CLOSED","VND",50000,{rev:2}),
 row("G","2000","9005","001","202612","OPEN","USD",4000),
 row("H","2000","9006","001","202612","OPEN","VND",0,{rev:2}),
 row("N","1000","9009","001","202611","CLOSED","VND",35000,{rev:2}),
 row("O","1000","9010","001","202612","OPEN","VND",40000)
];
function fresh() {
  return {scope:clone(scope),cut:100,rows:clone(baseline),
    versions:baseline.map(r=>[keyText(key(r)),r.rev]),seen:[],audit:[]};
}
function eventValid(e) {
  if (!e || typeof e.id!=="string" || !/^e\d{3}$/.test(e.id) ||
      !Number.isSafeInteger(e.seq) || !keyValid(e.key) ||
      typeof e.ref!=="string" || !Number.isSafeInteger(e.rev) || e.rev<1)
    fail("EVENT_SCHEMA");
  if (e.mode==="AFTER") {
    if (!payloadValid(e.p) ||
        signature(Object.keys(e.p).sort())!==signature(["currency","minor","period","status"]))
      fail("PAYLOAD");
  }
  else if(e.mode==="DELETE") { if (Object.hasOwn(e,"p")) fail("DELETE_SHAPE"); }
  else fail("MODE");
}
function apply(input, packet, end) {
  validateScope(input.scope);
  if (!Array.isArray(packet) || !Number.isSafeInteger(end) || end<input.cut)
    fail("BATCH");
  uniqueRows(input.rows);
  const s=clone(input), seen=new Map(s.seen), versions=new Map(s.versions);
  const rows=new Map(s.rows.map(r=>[keyText(key(r)),r]));
  for (const e of packet) {
    eventValid(e);
    const sig=signature(e);
    if (seen.has(e.id)) {
      if(seen.get(e.id)!==sig) fail("EVENT_CONFLICT");
      s.audit.push([e.id,"DUPLICATE"]); continue;
    }
    if(e.seq!==s.cut+1 || e.seq>end) fail("SEQ");
    const k=keyText(e.key);
    if (inScope(e.key)) {
      const old=versions.get(k)??0;
      if(e.rev!==old+1) fail("REV");
      if(e.mode==="DELETE") {
        if(!rows.has(k)) fail("DELETE_MISSING");
        rows.delete(k);
      } else {
        const [source,client,company,year,ledger,doc,item]=e.key;
        rows.set(k,{ref:e.ref,source,client,company,year,ledger,doc,item,
          ...clone(e.p),rev:e.rev});
      }
      versions.set(k,e.rev);s.audit.push([e.id,"APPLIED"]);
    } else s.audit.push([e.id,"FILTERED"]);
    seen.set(e.id,sig);s.cut=e.seq;
  }
  if(s.cut!==end) fail("END_CUT");
  s.rows=[...rows.values()];s.seen=[...seen];s.versions=[...versions];
  return s;
}
const initial=fresh(), immutable=signature({initial,raw,events,expected});
const c103=apply(initial,events.slice(0,3),103);
const c106=apply(initial,events.slice(0,6),106);
const final=apply(initial,deliveries,109);
same([c103.rows.length,money(c103.rows)],[8,{VND:"190000",USD:"9000"}],"C103");
same([c106.rows.length,money(c106.rows)],[9,{VND:"240000",USD:"10500"}],"C106");
same(normalized(final.rows),normalized(expected),"full row expectation");
same(money(final.rows),{VND:"230000",USD:"10500"},"final money");
same(groups(final.rows),[
 ["1000/USD",1,"6500"],["1000/VND",5,"180000"],
 ["2000/USD",1,"4000"],["2000/VND",2,"50000"]
],"final company/currency buckets");
same(final.audit.reduce((a,[,v])=>(a[v]++,a),{APPLIED:0,FILTERED:0,DUPLICATE:0}),
 {APPLIED:8,FILTERED:1,DUPLICATE:2},"receipt partition");
same([final.seen.length,final.versions.length,final.rows.length],[9,10,9],"distinct counts");
same(signature({initial,raw,events,expected}),immutable,"originals unchanged");
const core=s=>signature([s.rows,s.versions,s.seen,s.cut,s.scope]);
same(core(apply(final,events,109)),core(final),"repack preserves core");
same(apply(final,events,109).audit.length,20,"repack adds nine receipts");
function snapshotPass(actual, exp) {
  uniqueRows(actual);uniqueRows(exp);
  if(signature(normalized(actual))!==signature(normalized(exp))) fail("SNAPSHOT_DIFF");
}
snapshotPass(final.rows,expected);checks++;
const scopeFull=raw.filter(r=>r.ref!=="F").map(r=>
  events.find(e=>e.ref===r.ref && e.mode==="AFTER")
    ? {...r,...events.find(e=>e.ref===r.ref && e.mode==="AFTER").p,rev:2}
    : clone(r));
scopeFull.push(clone(O));
const manifest={scopeId:scope.id,cut:109,complete:true,partitions:["1000","2000"]};
const selected=fullSelect(scopeFull,manifest);
same([scopeFull.length,selected.accepted.length,selected.filtered],[14,9,5],"FULL disposition");
snapshotPass(selected.accepted,expected);checks++;
function coverage(rows, partitions) {
  const assigned=new Map(rows.map(r=>[keyText(key(r)),0]));
  for(const companies of partitions) {
    if(!Array.isArray(companies) || companies.some(c=>typeof c!=="string") ||
       new Set(companies).size!==companies.length) fail("PARTITION_SCHEMA");
    for(const r of rows) if(companies.includes(r.company))
      assigned.set(keyText(key(r)),assigned.get(keyText(key(r)))+1);
  }
  const counts=[...assigned.values()];
  return {missing:counts.filter(n=>n===0).length,
    overlap:counts.filter(n=>n>1).length,deliveries:counts.reduce((a,b)=>a+b,0)};
}
same(coverage(expected,[["1000"],["2000"]]),{missing:0,overlap:0,deliveries:9},"disjoint full coverage");
same(coverage(expected,[["1000"],["1000","2000"]]),
 {missing:0,overlap:6,deliveries:15},"overlap six keys");
same(coverage(expected,[["1000"]]),{missing:3,overlap:0,deliveries:6},"disjoint is not coverage");
// Deliberately wrong after-image predicate. Not a SAP runtime emulator.
function naive(predicate) {
  const m=new Map(baseline.filter(predicate).map(r=>[keyText(key(r)),clone(r)]));
  for(const e of events) {
    if(!inScope(e.key)) continue;
    const k=keyText(e.key);
    if(e.mode==="DELETE") { m.delete(k);continue; }
    const candidate={...refs.get(e.ref),...e.p,rev:e.rev};
    if(predicate(candidate))m.set(k,candidate); // no retraction when predicate false
  }
  return [...m.values()];
}
const openCorrect=expected.filter(r=>r.status==="OPEN");
const openWrong=naive(r=>r.status==="OPEN");
same([openCorrect.length,money(openCorrect)],[6,{VND:"25000",USD:"10500"}],"OPEN expected");
same([openWrong.length,money(openWrong)],[8,{VND:"175000",USD:"10500"}],"OPEN trap");
bad(()=>snapshotPass(openWrong,openCorrect),"SNAPSHOT_DIFF","stale OPEN rejected");
const lateWrong=clone(final.rows);
lateWrong.find(r=>r.ref==="N").minor=25000;
same([lateWrong.length,money(lateWrong)],[9,{VND:"220000",USD:"10500"}],"late correction omitted");
bad(()=>snapshotPass(lateWrong,expected),"SNAPSHOT_DIFF","late correction diff");
const overwriteOnly=new Map(baseline.map(r=>[keyText(key(r)),clone(r)]));
for(const r of selected.accepted)overwriteOnly.set(keyText(key(r)),clone(r));
same([overwriteOnly.size,money([...overwriteOnly.values()])],
 [10,{VND:"260000",USD:"10500"}],"FULL upsert retains F");
bad(()=>snapshotPass([...overwriteOnly.values()],expected),"SNAPSHOT_DIFF","FULL is not removal");
same(money([...expected,...expected]),{VND:"460000",USD:"21000"},"two FULL appended totals");
const offset=clone(expected);offset[0].minor+=100;offset[1].minor-=100;
same(groups(offset),groups(expected),"offset passes all money groups");
bad(()=>snapshotPass(offset,expected),"SNAPSHOT_DIFF","offset rejected by full row");
const noZero=expected.filter(r=>r.ref!=="C");
same(money(noZero),money(expected),"zero omission preserves totals");
bad(()=>snapshotPass(noZero,expected),"SNAPSHOT_DIFF","zero omission rejected");
const wrongKey=clone(expected);wrongKey.find(r=>r.ref==="C").doc="9999";
same(money(wrongKey),money(expected),"substituted zero key preserves totals");
bad(()=>snapshotPass(wrongKey,expected),"SNAPSHOT_DIFF","key substitution rejected");
bad(()=>snapshotPass([...expected,clone(expected[2])],expected),"DUP_K","duplicate zero");
function rejectPacket(mutator, expectedCode, label) {
  const packet=clone(events);mutator(packet);
  const before=signature(initial);
  bad(()=>apply(initial,packet,109),expectedCode,label);
  same(signature(initial),before,label+" input immutable");
}
rejectPacket(p=>p.splice(4,1),"SEQ","missing event");
rejectPacket(p=>{[p[0],p[1]]=[p[1],p[0]];},"SEQ","out of order");
rejectPacket(p=>{p[0].rev=1;},"REV","old version");
rejectPacket(p=>{p[0].p.minor="120000";},"PAYLOAD","number string");
rejectPacket(p=>{p[0].p.currency=["VND"];},"PAYLOAD","currency array");
rejectPacket(p=>{p[0].p.company="2000";},"PAYLOAD","payload cannot override K");
rejectPacket(p=>{delete p[0].key[3];},"EVENT_SCHEMA","sparse K");
rejectPacket(p=>{p[0].key[5]=9001;},"EVENT_SCHEMA","numeric document");
rejectPacket(p=>{p[2].p={minor:0};},"DELETE_SHAPE","delete with payload");
rejectPacket(p=>{p[0].mode="ADDITIVE";},"MODE","unknown mode");
const conflict=clone(events[0]);conflict.p.minor=1;
bad(()=>apply(final,[conflict],109),"EVENT_CONFLICT","conflicting replay");
bad(()=>apply(initial,events,110),"END_CUT","false terminal cut");
const scopeDrift=fresh();scopeDrift.scope.companies=["1000"];
bad(()=>apply(scopeDrift,events,109),"SCOPE","filter revision drift");
for (const changed of [
 {...manifest,complete:false},
 {...manifest,partitions:["1000"]},
 {...manifest,scopeId:"OTHER"},
 {...manifest,cut:108}
]) bad(()=>fullSelect(scopeFull,changed),"FULL_MANIFEST","incomplete or mismatched FULL");
function chooseMode(requested, deltaSupport) {
  if(!["FULL","DELTA"].includes(requested))return "REJECT_MODE";
  if(requested==="FULL")return "REVIEW_FULL_TARGET_CONTRACT";
  if(deltaSupport===true)return "REVIEW_DELTA_CONTRACT";
  if(deltaSupport===false)return "REJECT_UNSUPPORTED";
  return "HOLD_EVIDENCE";
}
same([chooseMode("DELTA",true),chooseMode("DELTA",false),chooseMode("DELTA",null)],
 ["REVIEW_DELTA_CONTRACT","REJECT_UNSUPPORTED","HOLD_EVIDENCE"],"tri-state support");
same(chooseMode("FULL",null),"REVIEW_FULL_TARGET_CONTRACT","FULL not universal PASS");
same(signature({initial,raw,events,expected}),immutable,"all sources unchanged");
console.log("PASS "+checks+" checks; 11 receipts / 8 applied / 1 filtered / 2 duplicate");
console.log("C109: 9 current / 10 ever K; VND230000 / USD10500 cent");
```


Kết quả mong đợi của bản mã này là `PASS 63 checks`, sau đó mô tả 11 receipt và current 9 K. Số kiểm tra đếm các assertion của oracle, không phải 63 tình huống nghiệp vụ độc lập. Một ca âm gồm cả mã lỗi và fingerprint đầu vào bất biến có thể đóng góp hai assertion. AFTER chỉ chứa bốn trường payload được giao; không cho payload lén ghi đè thành phần K.

### 7.1. Vì sao expected phải độc lập với thuật toán?

Nếu viết `expected = apply(initial, events)`, rồi so kết quả lần chạy thứ hai với expected, một lỗi chung trong hàm có thể tự xác nhận. Trong bài, snapshot ở mục 5.3 và bốn bucket cuối được đặt riêng. Việc so theo K/rev/payload bắt được thay nhầm document của một dòng zero dù số dòng, tổng tiền và mọi currency vẫn khớp.

`ref` không thuộc kết quả semantic diff vì chỉ là nhãn đọc bài; K mới là danh tính. Vì vậy một nhãn đẹp không thể thay cho khóa. Các ca âm đổi minor trên A/B giữ nguyên tổng ở company 1000/VND, rồi buộc snapshot diff phát hiện. Đây là một ví dụ các tổng nhóm đúng vẫn chưa chứng minh từng item đúng.

`seen`, `versions` và `cut` trong state có chức năng khác nhau. `seen` nhận biết eventId đã xử lý theo payload; `versions` giữ tiến độ từng K, gồm cả F đã xóa; `cut` theo tiến độ batch. Không dùng số receipt làm watermark vì replay làm receipt tăng mà không sinh event mới. Cũng không dùng số current K làm số event vì e107 đổi status nhưng không đổi tiền và e108 đưa H về zero mà K vẫn tồn tại.

### 7.2. Tính nguyên tử ở đây chỉ là thuộc tính của hàm

Hàm `apply` clone đầu vào trước khi xử lý. Nếu sự kiện sau bị lỗi SEQ hoặc PAYLOAD, đối tượng caller đã truyền không bị ghi nửa batch. Kiểm fingerprint xác nhận điều đó trong bộ nhớ. Hàm không có disk, commit, lock hoặc mạng; không suy rằng SAP thật sẽ rollback mọi gói hay có cùng phạm vi transaction.

Nhận lại một event đúng làm audit thêm DUPLICATE. Vì thế test repack so core rows/versions/seen/cut/scope, không đòi toàn audit bất biến. Nói “không đổi current” khác với “không được ghi bằng chứng lần nhận lại”. Lần chạy lại sau final có thêm 9 receipt, tổng audit 20, nhưng seen vẫn 9 và current vẫn9.

### 7.3. Giới hạn của manifest và profile

Hàm `fullSelect` chỉ kiểm hình thức manifest cùng literal scope/cut/partition của bài. Nó không thể biết file nguồn bị cắt trước khi người gửi tự gán complete. Bằng chứng thật cần đến từ quy trình nguồn được phép, như danh sách partition/cut được xác nhận và đối chiếu tập khóa kỳ vọng. Không dùng oracle để hợp thức hóa một file chưa biết nguồn gốc.

Hàm `coverage` đo giao nhau trên tập K được cấp trong fixture. Nó không chứng minh các khoảng trên miền dữ liệu vô hạn không giao nhau, không tái hiện validation kích hoạt DTP và không bảo đảm ngày mai không có một company mới. Phải kiểm cả điều kiện selection tổng quát và dữ liệu đã phân giải trong hồ sơ thực; sample chỉ đưa ra phản ví dụ, không phải chứng minh toàn miền.

## 8. Thiết kế lần đầu, chuyển chế độ và mở rộng phạm vi

### 8.1. Baseline và Delta cần một cầu nối không có khoảng mù

Xét mini-case độc lập X=100 tại cut T0. Một ảnh Full chốt X=100. Sau đó nguồn sửa X thành 120 trước mốc ghi nhận thay đổi được dùng cho tiến trình mới. Nếu luồng sau chỉ biết thay đổi từ mốc mới ấy trở đi, không được mặc định bản sửa 20 sẽ được gửi lại. Đây là mô hình khoảng mù, không phải khẳng định mọi cách initialization của SAP đều mất dữ liệu.

Hồ sơ chuyển giao cần chỉ ra mốc kết thúc baseline, mốc bắt đầu phần thay đổi, cơ chế bao phủ khoảng giao và cách chống nhận lại hợp lệ. Không điền chung một timestamp cho hai mốc chỉ để giấy tờ có vẻ kín. Nếu tài liệu/provider chỉ cho một khoảng bất định, giữ HOLD_CUTOVER cho tới khi có phương án được phép và bằng chứng đủ.

Trường hợp overlap cũng cần được thiết kế. Nếu một additive event +20 đã nằm trong baseline 120 nhưng lại được cộng tiếp, target thành 140. Nếu nguồn gửi AFTER 120 thì hành vi hợp lệ lại phụ thuộc thứ tự và trạng thái đích. Nhãn overlap không tự đồng nghĩa lỗi; lỗi là xử lý overlap không theo hợp đồng ảnh/danh tính.

### 8.2. Từ một công ty sang hai công ty không chỉ sửa danh sách

Giả sử bản cũ có target chỉ company 1000. Thêm 2000 vào selection mới không tạo lịch sử 2000 đã có trước cut. Người rà soát phải hỏi: nguồn nào cung cấp baseline 2000, current cut nào được chốt, có giao với phần đã xử lý không, người đọc báo cáo biết dữ liệu 2000 bắt đầu từ khi nào? Không gộp một tập từ đầu năm với một tập chỉ có thay đổi cuối tháng rồi gọi là đủ năm.

Theo cùng logic, thu hẹp selection không tự giải quyết dữ liệu cũ ở đích. Nếu quyết định chỉ báo cáo 1000 là quyết định nghiệp vụ, cần xác định lớp nào thực hiện, ai phê duyệt và điều đó có làm người dùng hiểu nhầm việc 2000 không còn giao dịch hay không. Dừng tải 2000 và giấu 2000 ở Query là hai thay đổi khác nhau.

Trong oracle, scopeDrift bị chặn để ngăn tiếp tục cùng baseline bằng một scope khác. Đây là chính sách lab cố ý nghiêm, không nói SAP thật sẽ luôn báo mã SCOPE hoặc cấm mọi thay đổi filter. Tác dụng sư phạm là bắt người thiết kế ghi một phiên bản mới thay vì âm thầm đổi nghĩa dữ liệu.

### 8.3. Full cho sửa dữ liệu không có nghĩa được tự chạy Full

Một hồ sơ có thể đề nghị dùng lại tập Full đã được cấp để đánh giá lại một mapping sai. Trước tiên phải xác định semantic scope, rule revision, đích ghi gì, bằng chứng cũ còn cần không và các downstream đang ở cut nào. Bản sửa có thể đúng trên mẫu nhưng chưa có quyền tác động tới các object thật.

Không thử bằng cách đổi trạng thái request, xóa dữ liệu đích hoặc reset tiến độ rồi xem tổng có về đúng không. Những hành động đó có thể ảnh hưởng lịch sử, khả năng lấy lại dữ liệu và các đích đã tiêu thụ. Bài chỉ yêu cầu một phương án thiết kế có điều kiện, một bản đối chiếu và danh sách bằng chứng còn thiếu.

## 9. Sản phẩm mẫu: hồ sơ lựa chọn đầu-cuối F005-v1

### 9.1. Quyết định cho luồng current của bài

| Thành phần | Quyết định logic F005-v1 | Lý do cần giữ |
|---|---|---|
| Source object/release | Tên SYN-SOURCE-005, release SYN-R1 | Không giả nhận đây là DataSource chuẩn SAP |
| Scope | S4A/100/2026/0L, company 1000/2000, all status/all period trong năm | Giữ N kỳ trước và đường chuyển status |
| Grain và K | Một current item, K bảy chiều ở mục 5 | A/B khác item; A/E khác company; namespace K/L/M không nhập |
| Baseline | C100, selected 9 K/VND195000/USD9000 cent | Cùng câu hỏi và phạm vi với phần thay đổi |
| Mode đánh giá | DELTA theo hợp đồng AFTER/DELETE của fixture | Nguồn giả lập đã cấp đủ seq101–109; không suy hỗ trợ thật |
| Update logic | AFTER thay payload, DELETE bỏ K theo thứ tự/rev | Không cộng ảnh trạng thái như chênh lệch |
| Partition | P1000 và P2000 disjoint, union bằng scope | Một K có đúng một chủ sở hữu trong bài |
| View OPEN | Tính sau khi current cùng cut đã được đối chiếu | Không bỏ ảnh CLOSED cần cho đường ra |
| Full đối chứng | Full cuối: 14 raw/9 selected/5 filtered | Chứng minh target cuối, không tự thực hiện replacement |
| Nghiệm thu lab | Current 9 K, 10 ever K, 11 receipt, 8 applied/1 filtered/2 duplicate | Không yêu cầu các số đếm khác nghĩa bằng nhau |
| Quyền và runtime | Chưa kiểm, không thao tác | PASS fixture không thành phê duyệt vận hành |

Quyết định có năm lý do cụ thể. Thứ nhất, scope theo năm thay vì chỉ tháng 12 giữ bản sửa N có thật trong dữ liệu học tập. Thứ hai, filter company dựa trên thành phần K được giả định bất biến, còn status được đưa ra lớp view. Thứ ba, chia hai company có thể kiểm ownership bằng coverage chứ không chỉ dựa trên tên luồng. Thứ tư, đối chiếu full-row kết hợp bucket giữ được zero và lỗi bù trừ. Thứ năm, mode DELTA chỉ là ứng viên có điều kiện sau bằng chứng nguồn, không phải ưu tiên mặc định cho mọi hệ thống.

### 9.2. Bằng chứng bàn giao

Hồ sơ đính kèm hoặc tham chiếu đến manifest C100, bảng event seq101–109, receipt membership, snapshot C109 literal, bốn bucket company/currency và ba phản chứng OPEN/month/Full-upsert. Nếu dữ liệu thật nhạy cảm, ưu tiên chỉ giữ trường cần thiết cho đối chiếu, có người được phép xem và vòng đời lưu rõ. Không sao chép toàn raw sang một vị trí mới chỉ để tiện kiểm.

Một người khác cần trả lời được e106 đi tới N 35000 ở đích thế nào, e109 bị loại vì đâu, vì sao F mất còn H zero vẫn có, và một receipt nhận lại có làm tăng amount không. Nếu chỉ có ảnh chụp “SUCCESS” hoặc chỉ tổng 230000, bằng chứng chưa đủ để kiểm những câu đó.

### 9.3. Các nhánh quyết định không được che

- Nếu thiếu e106 hoặc seq không nối được, ghi FAIL_CONTRACT đối với packet; không tự nhảy cut hay bịa event.
- Nếu Full chỉ có company 1000, ghi HOLD_COMPLETENESS so với scope hai company; không coi E/G/H đã xóa.
- Nếu metadata nguồn chưa có bằng chứng delta, ghi HOLD_EVIDENCE; oracle vẫn được đọc nhưng không xác nhận lựa chọn SAP thật.
- Nếu nguồn thực có after-image-only mà đề xuất cộng thẳng vào đích, cần đánh giá lại hợp đồng cập nhật thay vì sửa expected để tổng khớp.
- Nếu người dùng muốn chỉ OPEN, ghi rõ view cần từ current đã đối chiếu hoặc cơ chế retraction có bằng chứng khác; không âm thầm lọc bỏ ảnh thoát tập.

### 9.4. Tiêu chí nghiệm thu cho hồ sơ đã điền

Đầu vào của hồ sơ là 14 raw tại baseline, scope literal, manifest Full đối chứng và event/receipt ở mục 5; không có tên object hay bằng chứng từ một tenant thật. Sản phẩm bàn giao gồm bảng quyết định 9.1, tập tham chiếu 9.2 và các phán quyết dưới đây. Người nhận có thể tính lại cả trường hợp đúng lẫn trường hợp sai mà không cần chỉnh source hoặc chấp nhận một tổng đã được làm đẹp.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | 14 raw, SCOPE-2026-v1 và K bảy chiều | Phân giải selection cho baseline | Chọn A/B/C/D/E/F/G/H/N; I/J/K/L/M có lý do riêng; 9 K, VND195000 và USD9000 cent |
| AC2 | C100 và đủ seq101–109 cùng replay e102/e107 | Áp đúng AFTER/DELETE trong bộ nhớ rồi so expected | C109 có 9 current/10 ever K, F vắng, O có, C/H zero còn; 11 receipt=8 applied+1 filtered+2 duplicate |
| AC3 | Snapshot C109 đã khớp từng K/rev/payload | So bốn bucket và tính view OPEN | VND230000/USD10500 cent đúng bốn nhóm ở mục 5.3; OPEN đúng 6 K/VND25000/USD10500 cent, không giữ A/E cũ |
| AC4 | Ba kế hoạch partition ở bài 3 | Kiểm cả intersection lẫn union trên fixture | Lần lượt missing/overlap/deliveries=0/0/9, 0/6/15, 3/0/6; sample không thành chứng minh toàn miền SAP |
| AC5 | Full thiếu company 2000, hoặc metadata Delta chưa biết | Rà cổng đầy đủ và applicability | HOLD_COMPLETENESS hoặc HOLD_EVIDENCE; không suy xóa E/G/H, không đổi unknown thành unsupported hay chạy Full để thử |
| AC6 | Candidate bù A/B, mất C zero hoặc packet conflict/gap | So full-row, uniqueness và fingerprint đầu vào | Candidate bị FAIL đúng nguyên nhân; packet lỗi không đổi input trong oracle; không sửa expected và không ghi SAP runtime đã đạt |

Phán quyết tổng hợp của F005-v1 là **PASS_LOGIC_FIXTURE_ONLY** đối với logic chọn và cập nhật đã kiểm trên literal, không phải quyền vận hành Delta. Bằng chứng hỗ trợ object/release, source completeness thực, baseline-to-delta cutover, cập nhật đích thật và quyền vẫn chưa xác minh. Nếu một phần thiếu đó là điều kiện của dự án, hồ sơ dự án giữ HOLD dù bộ mã của bài PASS.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hậu quả trong dữ liệu | Cách sửa ở mức hồ sơ/kiểm chứng |
|---|---|---|
| Gọi Full là toàn nguồn mà không ghi scope | I/J/K/L/M bị gộp hoặc bị thiếu không giải thích | Ghi literal selection và lý do FILTERED theo từng chiều |
| Chọn Delta vì thấy ít dòng | Bỏ qua dạng ảnh và xóa; tiền có thể cộng sai | Kiểm support đúng object/release, mode/thứ tự và đích |
| Filter status OPEN trên ảnh sau | A/E cũ ở lại OPEN, thừa 150000 VND | Chứng minh đường ra hoặc tính view sau current đầy đủ |
| Filter postingMonth hiện tại để bắt mọi thay đổi | N kỳ 11 thiếu 10000 VND | Tách phạm vi báo cáo với cơ chế bắt thay đổi |
| Hai partition “khác tên” được coi không trùng | Company 1000 nhận hai lần | Kiểm giao tập K và điều kiện selection tổng quát |
| Hai partition disjoint được coi đủ | Company 2000 bị bỏ mà không có overlap | Kiểm union so với scope, không chỉ intersection |
| Full upsert được coi tự xóa dòng vắng | F cũ 30000 còn, target 10 K | Tách overwrite present khỏi xử lý absence; yêu cầu manifest đầy đủ |
| Count/SUM khớp là đủ | Bù trừ A/B hoặc thay khóa C zero bị bỏ qua | So full K/rev/payload và multiplicity trước tổng |
| Replay bị nhận là nghiệp vụ mới | Audit/amount hoặc trạng thái tăng sai | Tách receipt/event/K; kiểm same-id same-payload và conflict |
| Amount không đổi bị gọi duplicate | e107 đổi status không được áp | Kiểm danh tính event và version, không dedup theo amount |
| Mở rộng filter nhưng không bổ sung baseline | Có thay đổi 2000 mà thiếu lịch sử 2000 | Thiết kế cầu nối scope/cut và ghi HOLD phần chưa đủ |
| PASS 63 checks được viết thành SAP tested | Người đọc tin đã kiểm load/quyền thật | Ghi rõ mô hình bộ nhớ, giới hạn và bước chưa làm |

## Bài thực hành

Tất cả bài dùng đúng fixture trong mục 5, không cần truy cập SAP. Đầu ra là bảng tính tay, quyết định và kế hoạch bằng chứng, không phải cấu hình hay lệnh chạy. Các biến thể ở bài 4 là độc lập, không cộng dồn lỗi nếu đề không yêu cầu.

### Bài 1. Giải thích selection bằng danh tính

**Đầu vào:** 14 dòng raw và scope SCOPE-2026-v1.

Lập bảng ACCEPT/FILTERED cho A–N, mỗi dòng bị lọc có một lý do ưu tiên. Cho biết vì sao N được chọn nhưng J không. Nêu hai cặp K bị nhầm nếu chỉ dùng document.

**Đầu ra:** bảng 14 phán quyết, số selected, tổng VND/USD-cent và hai cặp va chạm có giải thích.

### Bài 2. Tính các cut và phân biệt số đếm

**Đầu vào:** C100 và seq101–109, thêm replay e102/e107.

Tính C103/C106/C109; liệt kê ref cuối, current K/ever K, receipt/unique event và APPLIED/FILTERED/DUPLICATE. Giải thích vì sao event không làm đổi một tổng tiền vẫn có thể hợp lệ.

**Đầu ra:** bảng ba mốc, một phương trình phân loại receipt và giải thích cho e107/e109.

### Bài 3. Partition đủ nhưng trùng, không trùng nhưng thiếu

**Đầu vào:** snapshot C109 chuẩn và ba kế hoạch: P1000/P2000; P1000/P1000+2000; chỉ P1000.

Tính missing K/overlap K/số dòng được giao. Liệt kê các K thuộc phần thiếu hoặc trùng.

**Đầu ra:** bảng ba kế hoạch; một câu phân biệt profile trên fixture với validation SAP thật hoặc chứng minh trên toàn miền điều kiện.

### Bài 4. Bốn ứng viên có tổng trông hợp lý

**Đầu vào:** bốn biến thể độc lập trên expected C109: A+100/B−100; bỏ C zero; thay document C thành 9999; thêm bản sao của C zero.

Với từng biến thể, chỉ ra COUNT, currency SUM và company/currency SUM có bắt lỗi không. Phép so full K/payload cần phát hiện gì? Có được chuyển Array thành Map trước khi kiểm multiplicity không?

**Đầu ra:** bảng bốn ứng viên và phép kiểm thích hợp. Không đổi số chuẩn để ứng viên PASS.

### Bài 5. Mutable filter và cửa sổ tháng

**Đầu vào:** thuật toán sai OPEN ở mục 6.1 và biến thể bỏ e106 ở mục 6.2. Hai trường hợp độc lập.

Tính hai bộ K/tổng riêng, chỉ ra các payload cũ hoặc mismatch. Đề xuất một hướng thiết kế có điều kiện mà không yêu cầu tự xóa, reset hoặc chạy lại SAP.

**Đầu ra:** hai kết quả định lượng, các K sai và một quyết định thiết kế có giới hạn bằng chứng.

### Bài 6. Full đủ không đồng nghĩa overwrite đủ

**Đầu vào:** baseline và Full cuối 14 raw có manifest hợp lệ trong lab; sau đó xét ảnh chỉ có company 1000.

Tính target nếu upsert các dòng có mặt và giải thích F. Tính count/tổng khi append hai bản cuối. Quyết định gì khi thiếu company 2000? Nêu một điều manifest bộ nhớ không thể tự chứng minh.

**Đầu ra:** ba bộ kiểm soát và một kết luận HOLD/FAIL thích hợp cho mỗi ứng viên không đủ.

### Bài 7. Đổi scope cần baseline mới thế nào?

**Đầu vào:** target cũ chỉ company 1000 tại cut100; đề xuất thêm company 2000 và chạy Delta từ mốc109; không có tập lịch sử 2000 được cấp.

Liệt kê ít nhất bốn loại bằng chứng còn thiếu. Quyết định HOLD hay PASS. Dùng mini-case X100→120 để giải thích khoảng mù giữa baseline và phần thay đổi, không đưa lệnh init/reset.

**Đầu ra:** danh sách bằng chứng, quyết định và một minh họa mất thay đổi bằng số.

### Bài 8. Viết hồ sơ lựa chọn một trang

**Đầu vào:** fixture đầy đủ và kết quả oracle, nhưng không có metadata/provider/quyền/runtime SAP thật.

Viết F005-v1 có scope, grain, mode, ảnh, thứ tự, partition, cut và các số kiểm soát. Có ít nhất hai nhánh FAIL/HOLD. Tách phần đã kiểm lab với phần chưa xác minh SAP. Giữ disposition của năm dòng Full bị lọc và event e109 để người đọc không nhầm thiếu dữ liệu với loại có chủ ý.

**Đầu ra:** hồ sơ một trang có thể giao cho người rà soát độc lập, không có tuyên bố đã tải SAP.

## Đáp án gợi ý bài thực hành

<details>
<summary>Đáp án gợi ý cho tám bài thực hành</summary>

### Đáp án 1

| Ref | Phán quyết | Căn cứ |
|---|---|---|
| A | ACCEPT | Đủ namespace và company1000 trong scope |
| B | ACCEPT | Item002 là K riêng; CLOSED vẫn được chọn |
| C | ACCEPT | Zero không bị loại khỏi current |
| D | ACCEPT | USD có tham chiếu riêng, không bị đổi currency |
| E | ACCEPT | Company2000 nằm trong scope |
| F | ACCEPT | CLOSED thuộc all-status của baseline |
| G | ACCEPT | Company2000/USD hợp lệ |
| H | ACCEPT | Company2000/VND hợp lệ |
| I | FILTERED | Company3000 ngoài selection |
| J | FILTERED | Fiscal year2025 ngoài scope2026 |
| K | FILTERED | SourceS4B khác S4A |
| L | FILTERED | Client200 khác100 |
| M | FILTERED | Ledger2L khác0L |
| N | ACCEPT | Year2026 đúng dù period202611 |

Có 9 selected, VND195000 và USD9000 cent. N có year2026 dù period202611 nên thuộc scope; J có year2025 nên ngoài scope. FILTERED là loại có chủ đích theo hợp đồng, không phải bằng chứng dòng hỏng.

A/B cùng document nhưng khác item; A/E cùng document nhưng khác company. A/K/L/M còn khác namespace nguồn, client hoặc ledger. Một K đầy đủ là cầu nối để biết dòng nào bị lọc, không chỉ để đếm số dòng.

### Đáp án 2

C103=8 K/190000 VND/9000 USD-cent; C106=9/240000/10500; C109=9/230000/10500. Cuối có A/B/C/D/E/G/H/N/O; F vắng. Ever K=10 vì F đã từng có và O được thêm.

Phương trình receipt là 11=8 APPLIED+1 FILTERED+2 DUPLICATE. Chín event duy nhất gồm 8 applied và 1 filtered. e107 đổi status và rev của E nhưng giữ amount 50000; nó phải được áp lần đầu. e109 bị lọc đúng company scope nhưng vẫn được ghi nhận trong tiến độ batch đến 109. Không gọi hai event này là duplicate vì tổng tiền target không đổi.

### Đáp án 3

| Kế hoạch | Missing K | Overlap K | Dòng giao |
|---|---:|---:|---:|
| [1000] / [2000] | 0 | 0 | 9 |
| [1000] / [1000,2000] | 0 | 6 | 15 |
| Chỉ [1000] | 3 | 0 | 6 |

Ba K thiếu là E/G/H của company 2000. Sáu K trùng ở kế hoạch hai là A/B/C/D/N/O. Đây là đếm từ tập fixture đã chốt, không phải bằng chứng cấu hình DTP đã được kích hoạt hoặc toàn miền dữ liệu tương lai không trùng. Điều kiện selection tổng quát vẫn cần được duyệt.

### Đáp án 4

| Ứng viên độc lập | COUNT so với9 | SUM currency | SUM company/currency | Phép kiểm bắt lỗi |
|---|---|---|---|---|
| A+100/B−100 | Vẫn9, không bắt | Vẫn khớp | Vẫn khớp vì cùng1000/VND | Hai payload mismatch trên A/B |
| Bỏ C zero | Còn8, bắt được | Vẫn khớp | Vẫn khớp | Missing K của C; bucket count1000/VND giảm1 |
| Đổi doc C thành9999 | Vẫn9, không bắt | Vẫn khớp | Vẫn khớp | Missing K cũ và extra K mới |
| Thêm bản sao C zero | Thành10, bắt được | Vẫn khớp | Vẫn khớp | DUP_K trước semantic diff; bucket count tăng1 |

COUNT chỉ phát hiện thay đổi cardinality, không chỉ ra mọi payload hoặc danh tính sai. Bucket **sum** giữ nguyên với zero, nhưng bucket **count** vẫn giúp phát hiện mất/trùng C; hai loại kiểm không được gọi chung là “tổng nhóm”.

Không chuyển Array thành Map rồi mới hỏi có duplicate không, vì thao tác ấy có thể đã ghi đè bằng chứng multiplicity. Kiểm khóa duy nhất phải nằm trước bước làm mất thông tin đó.

### Đáp án 5

OPEN sai là {A,B,C,D,E,G,H,O}: 8 K, VND175000, USD10500 cent. OPEN đúng là {B,C,D,G,H,O}: 6 K, VND25000, USD10500 cent. A/E giữ payload OPEN cũ, tạo thừa 150000 VND.

Bỏ e106 giữ N 25000 thay vì 35000, nên còn 9 K/VND220000/USD10500 cent. Đây là lỗi khác, không cộng dồn với lỗi OPEN nếu đề không yêu cầu.

Hướng thiết kế lab là giữ current trong scope bền vững rồi chọn view OPEN, đồng thời bao quát bản sửa chứng từ cũ. Với nguồn thật, cần chứng minh hợp đồng ảnh, phạm vi thay đổi và quyền trước triển khai. Không tự sửa hoặc xóa dữ liệu bằng kết luận từ bài tập.

### Đáp án 6

Upsert các dòng có mặt giữ F 30000 nên thành 10 K/VND260000/USD10500 cent. Append hai bản Full cuối tạo 18 dòng đóng góp, VND460000/USD21000 cent, không phải current 9.

Ảnh chỉ company 1000 có 6 K/VND180000/USD6500 cent; so với SCOPE-2026-v1 giữ HOLD_COMPLETENESS vì thiếu E/G/H của company2000. Không kết luận ba K đó bị xóa. Nếu ảnh đó đúng là scope khác đã được phê duyệt thì cần so với scope khác, không dùng nó làm bằng chứng xóa trong scope hai công ty.

Manifest tự có complete=true không chứng minh nguồn thật đủ page, đúng cut hoặc không bị giới hạn bởi quyền. Mã chỉ kiểm giá trị literal mà caller cung cấp.

### Đáp án 7

Cần baseline company 2000 đúng grain/cut, bằng chứng lịch sử đầy đủ, phạm vi event đã ghi nhận, thứ tự và quy tắc overlap/replay, cùng khả năng đích đáp ứng câu hỏi mới. Quyền đọc/đổi phạm vi và sự phê duyệt nghiệp vụ cũng phải có. Trong đầu vào đã cho, kết luận HOLD_SCOPE_BASELINE chứ không PASS.

Với X100→120, nếu thay đổi 20 nằm ngoài cả phần baseline lẫn phần thay đổi được ghi nhận, target vẫn 100. Một lần chạy sau không tự tái tạo phần thiếu. Không đề nghị người học tự reset hay khởi tạo lại để thử.

### Đáp án 8

Một bản bàn giao ngắn có thể nêu:

```text
F005-v1, SYN-SOURCE-005/SYN-R1; no live SAP object verified.
Scope:S4A/100/2026/0L, company1000+2000; all statuses/periods in year.
Grain:current item; K=[source,client,company,year,ledger,doc,item].
Baseline C100:9 K;VND195000/USD9000cent;Full14=9 selected+5 filtered.
Filtered Full:I/company,J/year,K/source,L/client,M/ledger;not malformed rows.
Candidate DELTA:AFTER/DELETE;seq101–109;rev+1;eventId+payload replay.
Partition P1000/P2000:missing0/overlap0;union9 current K.
C109:9 current/10 ever K;VND230000/USD10500cent;full-row diff0.
Receipts11=8applied+1filtered+2duplicate;e109 filtered by company.
OPEN view:6K/VND25000/USD10500cent;not OPEN-only after-image extraction.
FAIL:conflict/gap/payload;HOLD:incomplete Full or support unknown.
PASS only offline fixture;source metadata/release/completeness not verified.
SAP permissions/loads/runtime/durability/concurrency/performance:NOT_EXECUTED.
```

Hồ sơ cần để người khác giải thích được vì sao từ 14 dòng nguồn còn 9 K đích, vì sao N không bị lọc, vì sao F vắng và H zero được giữ. Chỉ một tổng tiền hoặc ảnh SUCCESS không cho phép kiểm các câu hỏi đó.

</details>

## Câu hỏi tự kiểm tra

1. Full của một selection có thể thiếu một phần doanh nghiệp nhưng vẫn đúng hợp đồng không? Khi nào nó vẫn chưa đủ chứng minh nguồn đầy đủ?
2. Vì sao hỗ trợ Delta chưa biết phải khác với bằng chứng nói không hỗ trợ? Thông tin nào còn thiếu khi chỉ có một nhãn “delta enabled”?
3. AFTER của một K không xuất hiện trong packet kế tiếp có đồng nghĩa K đó bị xóa không? Điều gì thay đổi khi đầu vào là một Full đầy đủ cùng scope?
4. Vì sao count receipt tăng sau repack không tự cho thấy amount đã bị cộng lặp? Bộ trạng thái nào cần so riêng với audit?
5. Hai partition không có K chung trên hôm nay có đủ để kết luận selection tổng quát không giao và đủ bao phủ không?
6. Việc e107 không làm thay đổi amount có làm nó kém quan trọng hơn e106 không? Một báo cáo OPEN có thể sai theo cách nào?
7. Oracle đã khớp mọi K/payload và bucket thì những lớp bằng chứng nào vẫn ngăn kết luận một DTP SAP thật đã sẵn sàng vận hành?

<details>
<summary>Đáp án gợi ý cho bảy câu tự kiểm tra</summary>

1. Có, nếu selection được phê duyệt chỉ yêu cầu một scope cụ thể. Tuy nhiên, đúng selection và đủ nguồn là hai khẳng định khác: còn cần bằng chứng các partition/page, cut và giới hạn quyền của chính scope ấy, không suy từ một preview hoặc chữ Full.
2. Unknown là thiếu bằng chứng nên giữ HOLD_EVIDENCE; unsupported là kết luận có tài liệu áp dụng nên từ chối phương án đó. “Delta enabled” chưa cho biết đúng object/release, dạng ảnh, serialization, delete và hợp đồng cập nhật đích, do đó không tự cho phép chọn cách cộng hay ghi đè.
3. Không. Packet Delta có thể chỉ chứa những thay đổi, nên K không được nhắc vẫn giữ trạng thái cũ; F bị xóa vì e103 tường minh. Full đầy đủ cùng scope/cut có thể cung cấp bằng chứng về absence theo hợp đồng snapshot đã xác minh, nhưng upsert các dòng có mặt vẫn không tự thực hiện removal.
4. Receipt ghi lần giao nhận; repack thêm chín receipt khiến audit từ 11 lên 20 mà không có event mới. Phải so rows, versions, seen, cut và scope; cho phép nhật ký DUPLICATE tăng theo chính sách, không đòi audit bất biến rồi gọi đó là idempotency.
5. Chưa. Profile trên fixture chỉ phản bác hoặc xác nhận tập hữu hạn đã được cấp; còn phải kiểm điều kiện selection trên miền tổng quát và tập cần bao phủ. Hai partition disjoint có thể thiếu company 2000, còn union đủ vẫn có thể nhận hai lần company 1000.
6. Không. e107 đổi E từ OPEN sang CLOSED và tăng rev dù amount vẫn 50000; bỏ nó giữ E cũ trong OPEN. Với A nữa, filter sai để thừa 150000 VND trong view dù phép cộng các dòng được giữ vẫn đúng; danh tính sự kiện và trạng thái không thể bị thay bằng amount.
7. Còn hỗ trợ provider/object/release, source completeness và quyền, baseline-to-delta cutover/retention, cấu hình và runtime đích, vận hành/đồng thời/độ bền cùng downstream cut. PASS bộ nhớ chỉ chứng minh hợp đồng và dữ liệu tổng hợp đã kê, không tạo phê duyệt kết nối, retry hoặc đổi selection thật.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ tách extraction mode, ngữ nghĩa ảnh, cách cập nhật đích và câu hỏi báo cáo; Full/Delta không tự được coi là overwrite/SUM.
- [ ] SCOPE-2026-v1 có source/client/year/ledger/company cùng all-status/all-period đã phân giải; K bảy chiều giữ primitive string và số không đầu.
- [ ] Baseline giải trình đủ 14=9 selected+5 filtered với từng lý do I/J/K/L/M; N kỳ trước không bị loại vì nhầm phạm vi tháng.
- [ ] C103/C106/C109 đạt lần lượt 8/9/9 K, VND190000/240000/230000 và USD9000/10500/10500 cent, không cộng chéo currency.
- [ ] C109 khớp mọi K/rev/payload với literal độc lập; F vắng, O có, C/H zero còn và e107 đổi status được áp lần đầu.
- [ ] Bốn bucket C109 đúng cả count/sum: 1000/VND5/180000, 1000/USD1/6500, 2000/VND2/50000, 2000/USD1/4000.
- [ ] Phân biệt 11 receipt/9 event/8 applied/1 filtered/2 duplicate, 10 ever K và 9 current; repack tăng audit không tăng core.
- [ ] View OPEN đúng 6 K/VND25000/USD10500 cent; ứng viên filter mutable và bỏ e106 bị bác bỏ bằng K hoặc payload cụ thể.
- [ ] Partition được kiểm cả coverage và overlap; profile hữu hạn không bị ghi thành bằng chứng đã activation DTP hoặc chứng minh mọi dữ liệu tương lai.
- [ ] Full-upsert giữ F, append hai Full, mất zero, thay K và lỗi bù A/B đều có kết quả kiểm mong đợi; multiplicity được kiểm trước Map hóa.
- [ ] Full thiếu partition, mode support chưa biết, scope mở rộng hoặc khoảng mù cutover có phán quyết HOLD thích hợp; complete=true không tự chứng minh nguồn thật.
- [ ] Bàn giao tách PASS logic khỏi SAP/quyền/runtime/source completeness chưa xác minh; không có reset, init, load, thay filter, activation hoặc publish thật.

## 10. Giới hạn kết luận

Bài đã chứng minh phép chọn trên tập hữu hạn, thứ tự và danh tính sự kiện của fixture, khả năng phát hiện một số ứng viên sai cùng cách giữ đúng đơn vị tiền. Chưa chứng minh provider SAP thật hỗ trợ Delta, kiểu phân tách request/package, khả năng lấy lại sau retention, activation hoặc hành vi vận hành của một release bất kỳ. Mã SYN không phải bằng chứng từ tenant.

Bước tiếp theo trong dự án thật là đưa hồ sơ còn thiếu cho người phụ trách theo quy trình đã được phép, không tự thao tác một luồng dữ liệu nhạy cảm. Các câu hỏi về hiệu năng, tải cao, thứ tự thực thi, khả năng phục hồi và quyền dữ liệu cần bài kiểm được thiết kế riêng, đúng môi trường và phê duyệt.

## Tài liệu tham khảo

Các nguồn sau hỗ trợ khái niệm và phạm vi sản phẩm; toàn bộ fixture, số tiền, scope, seq/rev và oracle là thiết kế riêng của bài. Nội dung Learning đã mở để đối chiếu; Help General Properties chỉ có phần lập chỉ mục đọc được. Không nguồn nào chứng minh landscape thật của người học đã được cấu hình hoặc kiểm thử.

1. [SAP Learning — Creating Transformations and Data Transfer Processes](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/creating-transformations-and-data-transfer-processes_f772de2b-15ca-41ae-993d-da2e00e748b3): phân biệt trách nhiệm Transformation/DTP và selection.
2. [SAP Learning — Loading Data into the Corporate Memory Layer](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/loading-data-into-the-corporate-memory-layer_e31b1a1c-9aa1-4a93-9258-0b79d4178941): Full/Delta và filter trong luồng minh họa.
3. [SAP Learning — Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties): record mode, thứ tự và sự phù hợp của cách cập nhật.
4. [SAP Learning — Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1): semantic key và hành vi cập nhật của Standard.
5. [SAP Help — Editing General Properties, BW/4HANA 2.0, version 2021.00](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/4e1e85bf7d7443949ea24419960bf918.html?locale=en-US&state=PRODUCTION&version=2021.00): lựa chọn extraction mode, cần đối chiếu release thực tế.
6. [SAP Learning — Implementing Delta Loads with ODP_SAP](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/implementing-delta-loads-with-odp-sap): filter ổn định, split loads và điều kiện overlap theo ngữ cảnh nguồn.
7. [SAP Learning — Use Field-Based Modeling in Snapshot Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-field-based-modeling-in-snapshot-scenarios_a4887ed2-c7f6-466d-aaec-9f5d926ffd97): snapshot, trạng thái vắng mặt và Snapshot Support; không đồng nhất với Full upsert.

