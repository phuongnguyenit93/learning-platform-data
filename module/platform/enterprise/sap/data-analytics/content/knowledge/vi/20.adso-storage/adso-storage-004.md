# Nạp bộ dữ liệu đầu tiên và kiểm tra request

> **Trọng tâm bài học:** Kiểm chứng lần tải đầu bằng phạm vi nguồn, danh tính request và đường giải trình từng dòng đến trạng thái aDSO được đối chiếu. **Nguyên tắc cốt lõi:** Tách xử lý kỹ thuật, khả dụng dữ liệu và nghiệm thu đầy đủ; request thành công không thay cho kiểm tra khóa, payload, lỗi còn lại và nguồn gốc bản sửa.

## Mục tiêu học tập

- Lập phiếu preflight xác định loại aDSO, trạng thái ban đầu, grain và scope/cut của lần tải.
- Phân biệt load request, run, package, receipt, dòng nguồn, khóa nghiệp vụ và activation request.
- Tính phương trình phân loại 14 receipt thành accepted, filtered, unresolved và replay mà không đếm lặp active.
- Đối chiếu từng khóa, dấu và bốn nhóm company/currency tại M2 rồi M4.
- Kiểm chứng bản sửa có nguồn gốc, nhận lại không tăng dữ liệu và trạng thái đầu vào không đổi khi batch thất bại.
- Bàn giao kết luận PASS hoặc HOLD có căn cứ, tách kết quả fixture khỏi quyền và runtime SAP chưa xác minh.

## 1. “Đã nạp” chưa phải là một kết luận đủ rõ

Nhóm báo cáo nhận một thông báo “request đã xanh”. Người làm nghiệp vụ mở báo cáo, thấy một tổng tiền có vẻ hợp lý và cho phép dùng số liệu. Ngày hôm sau, hai dòng được sửa lỗi bổ sung vào làm tổng thay đổi. Không ai giải thích được báo cáo trước đó phản ánh toàn bộ phạm vi hay chỉ phần dữ liệu hợp lệ đã đi qua.

Bài học này xử lý đúng khoảng trống đó: **nạp bộ đầu tiên vào aDSO cần một bộ bằng chứng từ nguồn, qua request, đến trạng thái dữ liệu được đối chiếu**. Màu trạng thái, số dòng của gói tải và số dòng nghiệp vụ không phải cùng một đại lượng.

Trong phạm vi SAP Data Analytics, kết quả cần bàn giao không chỉ là ảnh chụp một công việc hoàn tất. Đó là một biên bản trả lời được:

- Nguồn và điểm cắt nào đã được dùng?
- Những công ty, kỳ và loại dữ liệu nào nằm trong phạm vi?
- “Đầu tiên” là đích trống thật, hay chỉ lần đầu người vận hành nhìn thấy?
- Bao nhiêu lần nhận, bao nhiêu dòng nguồn khác nhau, bao nhiêu dòng bị lọc hoặc có lỗi?
- Dữ liệu đang ở trạng thái chờ hay đã được hợp nhất theo cấu hình đích?
- Từng khóa và giá trị có khớp kỳ vọng độc lập không?
- Phần nào đã chứng minh, phần nào còn chưa xác minh?

**Ranh giới bài thực hành:** mọi tên nguồn, package, request, chứng từ, số tiền và trạng thái bên dưới đều là dữ liệu tổng hợp. “Nạp”, “kích hoạt”, “sửa lỗi” trong mã là thao tác trên mảng và Map trong bộ nhớ. Không có hệ thống SAP, file nguồn thật, RFC, thông tin đăng nhập, DTP thật, SQL, kết nối hoặc thay đổi cấu hình. Mã không đọc/ghi file, không gọi mạng và không đo hiệu năng SAP. Không dùng kết quả bài làm quyền thực hiện tải hoặc công bố báo cáo thật.

### 1.1. Ba kết luận cần tách riêng

| Kết luận | Bằng chứng tối thiểu trong bài | Điều chưa được suy ra |
|---|---|---|
| Đã xử lý hết đầu vào được giao | Manifest đầy đủ trong phạm vi và từng receipt có kết quả | Nguồn bên ngoài manifest đã đầy đủ |
| Đã có trạng thái đích đúng trong lab | Tập khóa, toàn payload và các nhóm tiền khớp kỳ vọng độc lập | Runtime aDSO thật đã hoạt động giống mã |
| Có thể sử dụng báo cáo thật | Cần bằng chứng hệ thống, phạm vi, quyền và phê duyệt thực tế | PASS của fixture là chấp thuận phát hành |

Việc yêu cầu nhiều lớp bằng chứng không nhằm tạo thêm thủ tục cho một file nhỏ. Nó tránh một lỗi đắt giá: ghi nhận thành công của một bước như thành công của cả chuỗi.

### 1.2. Sơ đồ đọc bằng chứng từ đầu vào đến kết luận

```mermaid
flowchart TD
    A["Phiếu loại đích, grain và scope/cut"] --> B["Manifest và receipt của SYN-CUT-01"]
    B --> C{"Đủ manifest và đúng phạm vi?"}
    C -->|Không| H["HOLD: thiếu hoặc mâu thuẫn bằng chứng"]
    C -->|Có| D["Phân loại 13 dòng nguồn và 1 replay"]
    D --> E["9 accepted chờ; 2 filter; 2 lỗi giữ raw"]
    E --> F["M2: 9 active sau activation logic"]
    F --> G{"Đã giải quyết L10 và L11?"}
    G -->|Chưa| I["HOLD_UNRESOLVED; giữ nguyên raw"]
    I --> J["Kiểm nguồn gốc và trường được sửa"]
    J --> K["M4: 11 active trên bản sao hợp lệ"]
    G -->|Có bằng chứng| K
    K --> L["So toàn K, payload và bốn bucket"]
    L --> M{"Kết thúc kỹ thuật và đối chiếu đạt?"}
    M -->|Không| H
    M -->|Có| N["PASS_FIXTURE_ONLY, không chứng nhận SAP"]
```

Sơ đồ mô tả các cổng trong bài tập, không phải workflow DTP hay thứ tự giao dịch SAP. Nhánh từ M2 sang M4 cần hai bản sửa đã được xác nhận trong tình huống và áp thành công; chỉ xóa nhãn lỗi không đưa dữ liệu qua cổng đối chiếu.

## 2. Nhận diện đúng đối tượng và đúng lần thực thi

Trong ví dụ Standard DataStore Object của SAP, luồng gồm DataSource, Transformation và DTP. Việc thực thi DTP đưa dữ liệu vào inbound; ví dụ còn cần activation để dữ liệu sẵn sàng cho báo cáo. Đây là mô tả của loại đích và tình huống trong tài liệu, không phải quy tắc mặc định cho mọi biến thể aDSO. [SAP Learning: Loading Transactional Data from a Flat File](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/loading-transactional-data-from-a-flat-file_a115ce93-77de-4372-ac59-ae6af7b69aa1)

Cần giữ các danh tính sau ở những cột khác nhau:

| Danh tính | Ý nghĩa trong gói bằng chứng | Ví dụ tổng hợp |
|---|---|---|
| Nguồn | Namespace tạo dữ liệu | LAB_FILE_A, client 100 |
| Snapshot/điểm cắt | Tập đầu vào ổn định dùng đối chiếu | SYN-CUT-01 |
| Luồng được duyệt | Cặp nguồn–biến đổi–đích và revision | FLOW-LAB-04/rev1 |
| Load request | Một lần quản lý tải | SYN-LOAD-01 |
| Lần chạy | Một lần thực thi/khôi phục của request theo chứng cứ | SYN-RUN-A |
| Package | Đơn vị vận chuyển/xử lý trong log | P01–P04 |
| Receipt | Một lần nhận một dòng nguồn | P01/L03 và P04/L03 |
| Dòng nguồn | Một đơn vị trong manifest, có phiên bản | L03/rev1 |
| Khóa nghiệp vụ | Danh tính dòng trạng thái chứng từ | source/client/company/year/document/item |
| Activation request | Lần hợp nhất dữ liệu chờ theo cấu hình | SYN-ACT-01 |
| Gói sửa lỗi | Bản sửa gắn với lỗi và bản gốc cụ thể | SYN-REPAIR-01 |

Các mã bắt đầu bằng SYN là nhãn hồ sơ tự đặt, **không phải định dạng TSN, request ID hoặc run ID SAP**.

Hai receipt của L03/rev1 có thể là nhận lại cùng nội dung, trong khi L01 và L05 có cùng số chứng từ 8101 nhưng là hai dòng hợp lệ thuộc hai công ty. Không được dùng “trùng số chứng từ” để kết luận phải xóa một dòng, cũng không được đổi request ID để làm một lần nhận lại thành giao dịch mới.

SAP mô tả load request và activation request là hai danh tính được tạo ở hai giai đoạn khác nhau; một cấu hình activation còn có thể liên quan nhiều load request. Vì vậy hồ sơ phải ghi quan hệ giữa chúng, không tự giả định một-một. [SAP Learning: Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f)

### 2.1. Đọc một dòng trạng thái đúng cách

Một log “9 records” chưa đủ để đối chiếu. Phải đặt cạnh nó:

1. Chỉ số ở bước nào?
2. Đang đếm lần nhận hay dòng duy nhất?
3. Có bao gồm dòng bị lọc, dòng lỗi hoặc dòng nhận lại không?
4. Dữ liệu trước hay sau biến đổi?
5. Trước hay sau activation?
6. Cùng phạm vi và cùng điểm cắt với nguồn đối chiếu chưa?

Không đổi tên các bộ đếm SAP thành tên của fixture nếu chưa xác minh định nghĩa. Bảng học tập cố ý đặt nhãn rõ hơn để người học không bị một con số chung chung đánh lừa.

## 3. Chốt điều kiện trước lần tải đầu tiên

“Đầu tiên” trong bài nghĩa là **trạng thái active tổng hợp ban đầu rỗng và không có phần tải trước chưa giải quyết**. Chỉ kiểm tra số dòng bằng không không chứng minh được toàn bộ điều kiện đó trong SAP thật.

### 3.1. Phiếu preflight của lab

| Mục | Giá trị/điều kiện đã chốt | Nếu chưa biết |
|---|---|---|
| Loại đích | Standard aDSO, có Activate Data và Write Change Log trong tình huống | Không áp diễn giải activation của bài |
| Ý nghĩa dữ liệu | Ảnh trạng thái của từng dòng chứng từ, không phải số tăng thêm | HOLD hợp đồng cập nhật |
| Khóa đích logic | source, client, company, year, document, item | Không nạp để “xem có trùng không” |
| Nguồn | LAB_FILE_A/client 100 | HOLD namespace |
| Snapshot | SYN-CUT-01, đã đóng trong fixture | Không gọi tập chưa đóng là baseline hoàn chỉnh |
| Kỳ đích | 202612, fiscal year 2026 theo giả định lab | HOLD nếu mapping kỳ chưa rõ |
| Công ty đích | 1000 và 2000 | Công ty 3000 được giải trình là ngoài phạm vi |
| Định dạng tiền | Số nguyên minor unit dưới dạng chuỗi nguồn | Không ép chuỗi lỗi thành 0 |
| Scale | VND: 0; USD: 2 trong lab | Không suy scale từ cách hiển thị |
| Active ban đầu | Rỗng, đã xác nhận trong đối tượng bộ nhớ | Không xóa dữ liệu để làm điều kiện đúng |
| Chính sách nghiệm thu | Không coi phạm vi đầy đủ khi còn lỗi | Ghi HOLD, không sửa màu để qua cổng |
| Giới hạn | Không kiểm thử SAP runtime hoặc quyền thật | Luôn giữ trong biên bản |

Chọn Write Change Log ở đây nhằm cố định bối cảnh học tập của Standard, không phải hướng dẫn bật một thuộc tính. Tài liệu Standard aDSO phân biệt active data, inbound và change log; khả năng rollback request đã activation gắn với change log. Không nâng điều đó thành lời hứa có thể phục hồi độc lập mọi request hoặc áp sang Data Mart. [SAP Help: Standard DataStore Object, Modeling User Guide 2023 SPS00, mục 3.7.2.1](https://help.sap.com/doc/4327e89115414b2f94358aa52005408b/latest/en-US/SAP_BW_Modeling_User_Guide_en.pdf#page=71)

### 3.2. Không âm thầm sửa phạm vi

Nguồn “tháng 12” và báo cáo “năm 2026” không phải hai cách gọi tương đương. Trong bài, L08 thuộc tháng 11 nên phải xuất hiện ở danh sách lọc, không phải bị bỏ khỏi giải trình. Nếu yêu cầu thay thành toàn năm, phải tạo một câu hỏi đối chiếu mới; không lấy kết quả 232000 VND của tháng 12 để chứng minh cả năm đúng.

Một manifest do nguồn công bố cũng chỉ có giá trị theo phạm vi của nó. Cờ complete=true trong fixture là giả định được giao để học, không phải bằng chứng một hệ thống bên ngoài thực sự đã gửi đủ. Trong dự án, cần tài liệu hoặc chứng cứ nguồn thích hợp, được phép truy cập, thay vì tự tạo cờ này.

## 4. Bộ đầu vào SYN-CUT-01

### 4.1. Hợp đồng dữ liệu

Một dòng nguồn biểu diễn một dòng chứng từ theo khóa sáu thành phần:

```text
K = [source, client, company, year, document, item]
```

period dùng chọn phạm vi. department là thuộc tính báo cáo, không được thêm vào khóa chỉ để tránh phát hiện va chạm. currency và amount là giá trị cần đối chiếu tại K. Thay đổi currency trên cùng khóa là một thay đổi dữ liệu phải giải thích, không tự trở thành một chứng từ khác.

Quy ước của fixture:

- source luôn LAB_FILE_A; client luôn chuỗi "100".
- company, year, document, item giữ kiểu chuỗi, kể cả số không đầu.
- period là chuỗi YYYYMM; bài giả định period cùng năm với year.
- amount là chuỗi số nguyên có dấu, đã biểu diễn minor unit. Không có dấu phân nhóm hoặc dấu thập phân.
- VND giữ số đồng; USD giữ số cent. Không cộng hai đơn vị.
- department chỉ nhận D1/D2 trong fixture.
- Mỗi dòng nguồn có id L01–L13 và revision. id là nhãn truy vết của lab, không thay khóa nghiệp vụ.
- Nguồn có 13 dòng khác nhau. Có 14 receipt vì L03/rev1 được giao lại một lần.
- Chỉ nhận lại cùng id/revision/toàn payload mới là REPLAY trong hợp đồng này. Đây không phải cơ chế mặc định của SAP.

### 4.2. Bảng nguồn bất biến trước sửa lỗi

Tất cả dòng có year=2026. Ô amount giữ nguyên văn, kể cả giá trị lỗi 12x. P04 là lần giao lại, không phải dòng nguồn thứ 14.

| Package | id | company | period | document | item | currency | amount nguồn | department |
|---|---|---|---|---|---|---|---|---|
| P01 | L01 | 1000 | 202612 | 8101 | 001 | VND | 120000 | D1 |
| P01 | L02 | 1000 | 202612 | 8101 | 002 | VND | -20000 | D1 |
| P01 | L03 | 1000 | 202612 | 8102 | 001 | VND | 50000 | D2 |
| P01 | L04 | 1000 | 202612 | 8103 | 001 | VND | 0 | D2 |
| P02 | L05 | 2000 | 202612 | 8101 | 001 | VND | 30000 | D1 |
| P02 | L06 | 2000 | 202612 | 8104 | 001 | USD | 12500 | D1 |
| P02 | L07 | 1000 | 202612 | 8105 | 001 | USD | -2500 | D2 |
| P02 | L08 | 1000 | 202611 | 8106 | 001 | VND | 70000 | D1 |
| P03 | L09 | 3000 | 202612 | 8107 | 001 | VND | 90000 | D1 |
| P03 | L10 | 1000 | 202612 | 8108 | 001 | VND | 12x | D2 |
| P03 | L11 | 2000 | 202612 | 8109 | 001 | US | 1000 | D1 |
| P03 | L12 | 1000 | 202612 | 8110 | 001 | VND | 25000 | D1 |
| P03 | L13 | 1000 | 202612 | 8111 | 001 | VND | 15000 | D2 |
| P04 | L03 | 1000 | 202612 | 8102 | 001 | VND | 50000 | D2 |

Không cần gán tổng tiền cho toàn bộ raw. L10 chưa có amount hợp lệ và L11 chưa có currency hợp lệ. Cộng "12x" thành 12, 0 hoặc bỏ qua mà không ghi lỗi đều là thay đổi ý nghĩa dữ liệu.

### 4.3. Manifest phục vụ kiểm tra độ phủ

```text
snapshot: SYN-CUT-01
source/client: LAB_FILE_A / 100
complete: true, giả định tổng hợp của bài
target scope: companies [1000, 2000], period 202612
expected unique source ids: L01–L13
expected unique source lines: 13
expected receipt count trong bộ được giao: 14
```

Số receipt 14 là đặc điểm của bộ đầu vào này, không phải tiêu chí duy nhất để phát hiện thiếu. Bỏ L01 rồi nhân đôi L02 vẫn có thể giữ nguyên số lần nhận. Vì vậy oracle còn đối chiếu **tập id nguồn** với manifest và toàn payload đích với kỳ vọng độc lập.

Cũng không suy “không thấy dòng nguồn” là xóa nghiệp vụ. Đây là bài tải đầu với lỗi được giải trình, không dùng Snapshot Support và không diễn giải vắng mặt trong một tập chưa đầy đủ thành xóa.

## 5. Phân loại đầu vào trước khi đọc màu request

### 5.1. Thứ tự kiểm trong hợp đồng lab

1. Xác nhận envelope, namespace, loại dữ liệu của khóa và miền kỳ.
2. Kiểm revision đầu tiên và id dòng.
3. Nhận diện receipt lặp cùng payload; xung đột cùng id phải dừng.
4. Phân loại ngoài company/period.
5. Với dòng thuộc phạm vi, kiểm currency và amount.
6. Tạo payload logic hoặc giữ lỗi gắn nguyên raw.
7. Kiểm độ phủ manifest.
8. Chỉ sau đó tạo trạng thái chờ để activation.

Đây là thứ tự do bài định nghĩa, không phải mô tả thứ tự nội bộ DTP. Dòng ngoài phạm vi vẫn phải có envelope/khóa hợp lệ để giải trình được nó thuộc phạm vi nào. Với amount của dòng đã lọc, bài không yêu cầu biến đổi để dùng cho báo cáo tháng 12; nếu cần đối chiếu tài chính cả nguồn, đó là phạm vi khác.

### 5.2. Kết quả phân loại độc lập

| Nhóm | id | Số dòng nguồn khác nhau | Quyết định |
|---|---|---:|---|
| Hợp lệ lần đầu | L01, L02, L03, L04, L05, L06, L07, L12, L13 | 9 | Đưa vào tập chờ của lab |
| Ngoài kỳ | L08 | 1 | FILTER_PERIOD, có lý do |
| Ngoài công ty | L09 | 1 | FILTER_COMPANY, có lý do |
| Lỗi amount | L10 | 1 | E_AMOUNT, giữ raw |
| Lỗi currency | L11 | 1 | E_CURRENCY, giữ raw |
| Receipt nhận lại | P04/L03 | 0 dòng mới | REPLAY, không thêm payload |

Các phương trình phải nêu rõ đang đếm gì:

```text
14 receipts = 13 unique source lines + 1 replay receipt
13 unique source lines = 9 accepted + 2 filtered + 2 unresolved
14 receipts = 9 accepted + 2 filtered + 2 unresolved + 1 replay
11 in-scope unique lines = 9 accepted + 2 unresolved
```

Không cộng “active sau activation” vào phương trình đầu. Active là trạng thái ở một giai đoạn khác, không phải nhóm receipt thứ năm.

### 5.3. Đọc theo package để khoanh vùng

| Package | Receipts | Dòng nguồn mới | Accepted mới | Filtered mới | Lỗi mới | Replay |
|---|---:|---:|---:|---:|---:|---:|
| P01 | 4 | 4 | 4 | 0 | 0 | 0 |
| P02 | 4 | 4 | 3 | 1 | 0 | 0 |
| P03 | 5 | 5 | 2 | 1 | 2 | 0 |
| P04 | 1 | 0 | 0 | 0 | 0 | 1 |
| Tổng | 14 | 13 | 9 | 2 | 2 | 1 |

P03 không phải “hỏng toàn bộ” theo hợp đồng đang dùng: trong năm dòng mới có hai hợp lệ, một ngoài phạm vi và hai lỗi. Nhưng hai hợp lệ đó cũng không làm cả package hoặc toàn baseline trở nên đầy đủ. Phải giữ cả kết quả chi tiết lẫn quyết định tổng thể.

## 6. Request monitor trả lời điều gì?

Tài liệu DTP Monitor mô tả việc theo dõi một request qua các bước xử lý, có thông tin header và các liên kết tới đối tượng liên quan. Một lần repair tạo run ID mới để thử lại package lỗi. Do đó, khi đọc bằng chứng, phải giữ request, run và package riêng; “có run mới” không chứng minh xuất hiện nghiệp vụ mới. [SAP Help: Monitoring Data Transfer Process](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/11965da3103249338f519d139ac3a993.html)

Trong bài, không mở monitor thật. Người học nhận một phiếu monitor tổng hợp:

| Trường học tập | Giá trị SYN-LOAD-01 | Cần hỏi tiếp |
|---|---|---|
| Kết thúc xử lý kỹ thuật | SUCCESS | Là kết thúc tất cả package được giao hay còn công việc đang chạy? |
| Dòng nguồn mới đã phân loại | 13 | Có khớp manifest không? |
| Payload hợp lệ chờ activation | 9 | Các id cụ thể là gì? |
| Lỗi còn chờ | 2 | L10/E_AMOUNT, L11/E_CURRENCY có raw không? |
| Nhận lại | 1 | Có đúng P04/L03 cùng toàn payload không? |
| Chính sách trong lab | Xử lý phần hợp lệ, giữ lỗi; không nghiệm thu baseline đầy đủ | Không đồng nhất SUCCESS với hoàn chỉnh |
| Giai đoạn activation | Chưa có tại thời điểm M1 | Active có được kiểm riêng không? |
| Quyết định nghiệp vụ | HOLD_UNRESOLVED | Ai cung cấp bản sửa và bằng chứng nguồn? |

SUCCESS, HOLD_UNRESOLVED và các mã lỗi E_* là nhãn của oracle. Không coi chúng là thông báo SAP chính thức hoặc ánh xạ từng chữ sang trạng thái kỹ thuật/overall status trên hệ thống.

### 6.1. Vì sao có thể xanh mà vẫn thiếu?

Các tùy chọn xử lý lỗi của DTP được SAP mô tả có thể cho cập nhật phần hợp lệ đồng thời ghi error stack; tùy lựa chọn, technical status có thể là đỏ hoặc xanh. Tài liệu dẫn ở đây có phạm vi phiên bản 2021, nên phải đối chiếu release/runtime trước khi áp dụng. Điểm cần học là: **màu không thay việc đếm và giải trình dòng lỗi**. [SAP Help: Options for Error Handling — 2021](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/ff7b7fa599914d1db40804eaedb86084.html?locale=en-US&state=PRODUCTION&version=2021.00)

Bài cố ý giữ hai quyết định độc lập:

- Kỹ thuật: toàn bộ receipt được giao đã được phân loại theo hợp đồng.
- Nghiệp vụ: chưa đủ 11 dòng nguồn thuộc phạm vi, nên chưa nghiệm thu baseline.

Thay technical status bằng chữ xanh ở một slide không thể giải quyết L10 hoặc L11. Xóa hai dòng khỏi danh sách lỗi cũng không làm hai payload xuất hiện trong active. Oracle có phép thử riêng cho hành vi “xóa dấu vết lỗi để qua cổng”.

### 6.2. Error stack không phải kho lưu mọi bằng chứng

SAP mô tả DTIS được dùng làm lớp lưu cho xử lý lỗi, với vòng đời phụ thuộc request và trạng thái; các record sửa thành công không nhất thiết nằm lại ở đó. Vì vậy không dùng error stack làm bản lưu lâu dài mặc định cho mọi dòng nguồn đã tải. [SAP Help: Data Transfer Intermediate Storage](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/42fa1acfcf2c1aa2e10000000a422035.html)

Trong bài, bản raw tổng hợp được giữ nguyên trong biến receipts để kiểm lại. Đây là lựa chọn kiểm thử, không phải yêu cầu sao chép log hoặc dữ liệu cá nhân từ SAP thật. Với dữ liệu thực, quyền xem, mục đích và thời hạn lưu của raw/log phải được xác định riêng.

## 7. Từ trạng thái chờ đến trạng thái đã activation

### 7.1. Các ảnh chụp của cùng câu chuyện

| Mốc | Tập chờ hợp lệ trong lab | Active trong lab | Lỗi chưa giải quyết | Kết luận |
|---|---:|---:|---:|---|
| M0 trước tải | 0 | 0 | 0 | Chưa có dữ liệu |
| M1 sau phân loại | 9 | 0 | 2 | Có payload chờ, chưa có active |
| M2 sau activation lần đầu | 0 | 9 | 2 | Phần hợp lệ đã có, baseline vẫn thiếu |
| M3 bản sửa đã chuẩn bị | 2 payload sửa lỗi | 9 | 2 trước áp sửa | Chưa được coi là đã hoàn tất |
| M4 áp bản sửa hợp lệ | 0 | 11 | 0 | Được đối chiếu baseline hoàn chỉnh trong fixture |
| M5 giao lại đúng bản sửa | 0 payload mới | 11 | 0 | Hai replay sửa lỗi, không tăng dữ liệu |

Ở M3, hai payload là bản thay thế dữ liệu lỗi của cùng hai dòng nguồn, không phải hai nghiệp vụ mới. Bảng thể hiện các ảnh chụp logic, không mô phỏng các bảng vật lý hoặc giao dịch activation SAP.

### 7.2. Active sau lần đầu: kỳ vọng theo từng dòng

Ngoài các trường hiển thị, mọi dòng còn giữ source=LAB_FILE_A, client=100, year=2026 và period=202612.

| id | company | document | item | currency | minor | department |
|---|---|---|---|---|---:|---|
| L01 | 1000 | 8101 | 001 | VND | 120000 | D1 |
| L02 | 1000 | 8101 | 002 | VND | -20000 | D1 |
| L03 | 1000 | 8102 | 001 | VND | 50000 | D2 |
| L04 | 1000 | 8103 | 001 | VND | 0 | D2 |
| L05 | 2000 | 8101 | 001 | VND | 30000 | D1 |
| L06 | 2000 | 8104 | 001 | USD | 12500 | D1 |
| L07 | 1000 | 8105 | 001 | USD | -2500 | D2 |
| L12 | 1000 | 8110 | 001 | VND | 25000 | D1 |
| L13 | 1000 | 8111 | 001 | VND | 15000 | D2 |

L04 bằng không vẫn có ý nghĩa tồn tại của một dòng. Bỏ nó không đổi tổng tiền nhưng làm sai tập dữ liệu. L02 âm không phải lỗi format và không được đổi sang trị tuyệt đối. L01/L02 cùng chứng từ nhưng khác item. L01/L05 cùng số chứng từ và item nhưng khác company.

### 7.3. Tính tay theo company và currency

| Mốc | company | currency | Dòng | Tổng minor | Diễn giải |
|---|---|---|---:|---:|---|
| M2 | 1000 | VND | 6 | 190000 | 120000 − 20000 + 50000 + 0 + 25000 + 15000 |
| M2 | 2000 | VND | 1 | 30000 | L05 |
| M2 | 1000 | USD | 1 | -2500 | -25,00 USD |
| M2 | 2000 | USD | 1 | 12500 | 125,00 USD |
| M4 | 1000 | VND | 7 | 202000 | M2 + L10=12000 |
| M4 | 2000 | VND | 1 | 30000 | Không đổi |
| M4 | 1000 | USD | 1 | -2500 | Không đổi |
| M4 | 2000 | USD | 2 | 13500 | M2 + L11=1000 |

Tổng riêng từng currency:

- M2: 7 dòng VND, 220000 VND; 2 dòng USD, 10000 cent = 100,00 USD.
- M4: 8 dòng VND, 232000 VND; 3 dòng USD, 11000 cent = 110,00 USD.

Không có “tổng chung = 243000”. Con số đó cộng VND với USD-cent, không phải thước đo tài chính có nghĩa.

## 8. Sửa lỗi có nguồn gốc, không sửa số cho khớp tổng

### 8.1. Hai bản sửa được giao cho lab

Trong tình huống giả lập, chủ nguồn đã cung cấp hai bản sửa và xác nhận chúng thay thế đúng dòng lỗi ban đầu. Không ai suy amount hoặc currency từ tổng mong muốn.

| id | Bản gốc | Bản sửa revision 2 | Phần bất biến |
|---|---|---|---|
| L10 | amount="12x", currency=VND | amount="12000", currency=VND | Khóa sáu thành phần, period, department |
| L11 | amount="1000", currency=US | amount="1000", currency=USD | Khóa sáu thành phần, period, department |

Mỗi bản sửa mang repairOf là dấu vết đầy đủ của raw revision 1. Trong mã, đây là chuỗi kiểm tra nguồn gốc ở bộ nhớ, **không phải chữ ký bảo mật, token xác thực hoặc định dạng SAP**.

Sau sửa, thêm đúng hai payload:

| id | source | client | company | year | document | item | period | currency | minor | department |
|---|---|---|---|---|---|---|---|---|---:|---|
| L10 | LAB_FILE_A | 100 | 1000 | 2026 | 8108 | 001 | 202612 | VND | 12000 | D2 |
| L11 | LAB_FILE_A | 100 | 2000 | 2026 | 8109 | 001 | 202612 | USD | 1000 | D1 |

### 8.2. Những hàng rào của hàm sửa lỗi

- Chỉ sửa một id hiện có trong tập lỗi.
- revision phải tăng từ 1 lên 2 và repairOf phải khớp raw gốc.
- Khóa, kỳ và department không được thay đổi.
- Lỗi amount chỉ được sửa amount; không đổi thêm currency.
- Lỗi currency chỉ được sửa currency; không đổi thêm amount.
- Kết quả vẫn phải qua kiểm tra kiểu, miền và tính duy nhất khóa.
- Cả batch dùng bản sao. Nếu bản sửa thứ hai sai, trạng thái đầu vào không bị cập nhật nửa batch.
- Giao lại cùng hai bản sửa được nhận là hai replay sửa lỗi; số dòng và số tiền không đổi.
- Giao lại cùng id sửa lỗi nhưng đổi payload bị chặn là REPAIR_CONFLICT.

Đây là hợp đồng hẹp của lab. Nó không phải thuật toán sửa mọi lỗi DTP, không mô tả transaction SAP và không cho phép sửa record thật. Với lỗi dữ liệu nghiệp vụ, việc thay đổi nguồn hoặc target cần thẩm quyền và bằng chứng riêng.

### 8.3. Không đồng nhất retry và tạo tải mới

Nếu bước trước chưa rõ kết quả, tạo một request mới rồi tải lại toàn bộ có thể làm mất khả năng giải trình. Ngay cả khi overwrite làm tổng cuối vẫn đúng, nó không chứng minh mọi receipt đã được xử lý đúng hoặc không có tác động ở tầng tiếp theo.

Trong bài, không có hành động chạy lại SAP. Người học chỉ phải phân loại quyết định:

| Tình huống bằng chứng | Quyết định học tập |
|---|---|
| Đã biết L03/rev1 nhận lại y nguyên | REPLAY; không thêm dòng |
| Cùng L03/rev1 nhưng amount khác | HOLD xung đột, không chọn bản “đến sau” |
| L10 chưa sửa được amount | Giữ lỗi; không tự gán 0 |
| Bản sửa L10 đổi thêm document | Từ chối vì thay danh tính |
| Cả hai bản sửa hợp lệ, đối chiếu đầy đủ | PASS_FIXTURE_ONLY |
| Technical status chưa kết thúc | HOLD_TECHNICAL dù bảng tiền trông đúng |

## 9. Oracle JavaScript tự chứa, chỉ chạy trong bộ nhớ

Mã bên dưới dùng Node.js với thư viện chuẩn assert. Không cài package, không gọi SAP, không mở file nguồn và không ghi log ra hệ thống bên ngoài. Nó có dữ liệu nguồn, kỳ vọng từng payload được viết độc lập, tập lỗi, manifest và các ca phản chứng.

Các hàm scan, activateFirst và repair là mô hình logic phục vụ việc đọc bằng chứng. Chúng **không** mô phỏng DTP, RSPM, error DTP, activation transaction, khóa đồng thời hoặc cơ chế lưu bền của aDSO.

Để đọc mã hiệu quả, hãy dự đoán bảng M2/M4 trước, sau đó tìm bốn cổng: độ phủ manifest, tính duy nhất khóa, nguồn gốc bản sửa và đối chiếu toàn payload. Nếu chỉ tìm dòng console.log rồi chép PASS, người học bỏ qua phần quan trọng nhất của bài.

```javascript
const assert = require("node:assert/strict");
let checks = 0;
const ok = (x, name) => { assert.ok(x, name); checks++; };
const eq = (a, b, name) => { assert.deepEqual(a, b, name); checks++; };
const copy = x => structuredClone(x);
const keyFields = ["source","client","company","year","document","item"];
const identityFields = [...keyFields,"period"];
const key = r => JSON.stringify(keyFields.map(f => r[f]));
const stable = r => JSON.stringify([
  r.id,r.revision,r.source,r.client,r.company,r.year,r.period,
  r.document,r.item,r.currency,r.amount,r.department
]);
const fail = name => { throw new Error(name); };
function base(id, company, document, item, currency, amount,
              department, period="202612") {
  return {id,revision:1,source:"LAB_FILE_A",client:"100",
    company,year:"2026",period,document,item,currency,amount,department};
}
const receipts = [
  {pkg:"P01",row:base("L01","1000","8101","001","VND","120000","D1")},
  {pkg:"P01",row:base("L02","1000","8101","002","VND","-20000","D1")},
  {pkg:"P01",row:base("L03","1000","8102","001","VND","50000","D2")},
  {pkg:"P01",row:base("L04","1000","8103","001","VND","0","D2")},
  {pkg:"P02",row:base("L05","2000","8101","001","VND","30000","D1")},
  {pkg:"P02",row:base("L06","2000","8104","001","USD","12500","D1")},
  {pkg:"P02",row:base("L07","1000","8105","001","USD","-2500","D2")},
  {pkg:"P02",row:base("L08","1000","8106","001","VND","70000","D1","202611")},
  {pkg:"P03",row:base("L09","3000","8107","001","VND","90000","D1")},
  {pkg:"P03",row:base("L10","1000","8108","001","VND","12x","D2")},
  {pkg:"P03",row:base("L11","2000","8109","001","US","1000","D1")},
  {pkg:"P03",row:base("L12","1000","8110","001","VND","25000","D1")},
  {pkg:"P03",row:base("L13","1000","8111","001","VND","15000","D2")},
  {pkg:"P04",row:base("L03","1000","8102","001","VND","50000","D2")}
];
const manifest = {
  snapshot:"SYN-CUT-01",complete:true,source:"LAB_FILE_A",client:"100",
  period:"202612",companies:["1000","2000"],
  expectedIds:["L01","L02","L03","L04","L05","L06","L07",
               "L08","L09","L10","L11","L12","L13"]
};
function classify(r) {
  if (!r || typeof r !== "object" || Array.isArray(r)) fail("ROW");
  if (typeof r.id !== "string" || !/^L\d{2}$/.test(r.id)
      || !Number.isSafeInteger(r.revision) || r.revision < 1) fail("LINE_ID");
  if (r.source !== "LAB_FILE_A" || r.client !== "100") fail("NAMESPACE");
  for (const f of ["company","year","period","document","item","department"]) {
    if (typeof r[f] !== "string" || !r[f].length) fail("KEY_TYPE");
  }
  if (!/^\d{4}$/.test(r.company) || !/^\d{4}$/.test(r.year)
      || !/^\d{6}$/.test(r.period) || !/^\d{4}$/.test(r.document)
      || !/^\d{3}$/.test(r.item) || !/^D[12]$/.test(r.department)) fail("DOMAIN");
  const yy = r.period.slice(0,4), mm = Number(r.period.slice(4));
  if (yy !== r.year || mm < 1 || mm > 12) fail("PERIOD");
  if (!["1000","2000"].includes(r.company)) return {kind:"FILTER_COMPANY"};
  if (r.period !== "202612") return {kind:"FILTER_PERIOD"};
  if (typeof r.currency !== "string" || !["VND","USD"].includes(r.currency)) {
    return {kind:"ERROR",code:"E_CURRENCY"};
  }
  if (typeof r.amount !== "string" || !/^(0|-?[1-9]\d*)$/.test(r.amount)
      || !Number.isSafeInteger(Number(r.amount))) {
    return {kind:"ERROR",code:"E_AMOUNT"};
  }
  return {kind:"ACCEPT",target:{
    source:r.source,client:r.client,company:r.company,year:r.year,
    period:r.period,document:r.document,item:r.item,
    currency:r.currency,minor:Number(r.amount),department:r.department
  }};
}
function scan(input, m) {
  if (m.snapshot !== "SYN-CUT-01" || m.source !== "LAB_FILE_A"
      || m.client !== "100" || m.period !== "202612"
      || JSON.stringify(m.companies) !== '["1000","2000"]') fail("MANIFEST_SCOPE");
  if (m.complete !== true) fail("MANIFEST_INCOMPLETE");
  const expectedIds = ["L01","L02","L03","L04","L05","L06","L07",
    "L08","L09","L10","L11","L12","L13"];
  if (JSON.stringify(m.expectedIds) !== JSON.stringify(expectedIds)) fail("MANIFEST_IDS");
  const seen = new Map(), accepted=[], errors=[], filtered=[], journal=[];
  for (const receipt of input) {
    if (!receipt || typeof receipt.pkg !== "string" || !/^P0[1-4]$/.test(receipt.pkg)) {
      fail("PACKAGE");
    }
    const r=receipt.row;
    const c=classify(r);
    if (r.revision !== 1) fail("FIRST_REVISION");
    if (seen.has(r.id)) {
      if (seen.get(r.id) !== stable(r)) fail("LINE_ID_CONFLICT");
      journal.push({id:r.id,pkg:receipt.pkg,kind:"REPLAY"});
      continue;
    }
    seen.set(r.id,stable(r));
    journal.push({id:r.id,pkg:receipt.pkg,kind:c.kind});
    if (c.kind === "ACCEPT") accepted.push({id:r.id,target:c.target});
    else if (c.kind === "ERROR") errors.push({id:r.id,code:c.code,raw:copy(r)});
    else filtered.push({id:r.id,reason:c.kind});
  }
  if (JSON.stringify([...seen.keys()].sort()) !== JSON.stringify(expectedIds)) fail("MANIFEST_COVERAGE");
  return {snapshot:m.snapshot,accepted,errors,filtered,journal};
}
function activateFirst(scanned, existing=[]) {
  if (existing.length !== 0) fail("TARGET_NOT_EMPTY");
  const keys=new Set();
  for (const x of scanned.accepted) {
    const k=key(x.target);
    if (keys.has(k)) fail("DUPLICATE_TARGET_KEY");
    keys.add(k);
  }
  return {rows:copy(scanned.accepted),errors:copy(scanned.errors),repairs:new Map()};
}
const correction = [
  {...copy(receipts[9].row),revision:2,amount:"12000",
    repairOf:stable(receipts[9].row)},
  {...copy(receipts[10].row),revision:2,currency:"USD",
    repairOf:stable(receipts[10].row)}
];
function repair(state, patches) {
  const next={rows:copy(state.rows),errors:copy(state.errors),
              repairs:new Map(state.repairs)};
  const keys=new Set(next.rows.map(x=>key(x.target)));
  let applied=0,replayed=0;
  for (const p of patches) {
    const token=JSON.stringify([stable(p),p.repairOf]);
    if (next.repairs.has(p.id)) {
      if (next.repairs.get(p.id) !== token) fail("REPAIR_CONFLICT");
      replayed++; continue;
    }
    const at=next.errors.findIndex(e=>e.id===p.id);
    if (at<0) fail("NO_ERROR_LINE");
    const e=next.errors[at], old=e.raw;
    if (p.revision !== old.revision+1 || p.repairOf !== stable(old)) fail("REPAIR_PROVENANCE");
    for (const f of ["id",...identityFields,"department"]) {
      if (p[f] !== old[f]) fail("REPAIR_IDENTITY");
    }
    if (e.code === "E_AMOUNT" && p.currency !== old.currency) fail("REPAIR_ALLOWED_FIELD");
    if (e.code === "E_CURRENCY" && p.amount !== old.amount) fail("REPAIR_ALLOWED_FIELD");
    const c=classify(p);
    if (c.kind !== "ACCEPT") fail("REPAIR_STILL_INVALID");
    const k=key(c.target);
    if (keys.has(k)) fail("DUPLICATE_TARGET_KEY");
    keys.add(k); next.rows.push({id:p.id,target:c.target});
    next.errors.splice(at,1); next.repairs.set(p.id,token); applied++;
  }
  return {state:next,applied,replayed};
}
const sig = rows => rows.map(x=>[
  x.id,...keyFields.map(f=>x.target[f]),x.target.period,
  x.target.currency,x.target.minor,x.target.department
]).sort((a,b)=>a[0].localeCompare(b[0]));
// Independent expected literals, not derived by calling classify().
const expectedFirst = [
 ["L01","LAB_FILE_A","100","1000","2026","8101","001","202612","VND",120000,"D1"],
 ["L02","LAB_FILE_A","100","1000","2026","8101","002","202612","VND",-20000,"D1"],
 ["L03","LAB_FILE_A","100","1000","2026","8102","001","202612","VND",50000,"D2"],
 ["L04","LAB_FILE_A","100","1000","2026","8103","001","202612","VND",0,"D2"],
 ["L05","LAB_FILE_A","100","2000","2026","8101","001","202612","VND",30000,"D1"],
 ["L06","LAB_FILE_A","100","2000","2026","8104","001","202612","USD",12500,"D1"],
 ["L07","LAB_FILE_A","100","1000","2026","8105","001","202612","USD",-2500,"D2"],
 ["L12","LAB_FILE_A","100","1000","2026","8110","001","202612","VND",25000,"D1"],
 ["L13","LAB_FILE_A","100","1000","2026","8111","001","202612","VND",15000,"D2"]
];
const expectedComplete = [
 ...expectedFirst,
 ["L10","LAB_FILE_A","100","1000","2026","8108","001","202612","VND",12000,"D2"],
 ["L11","LAB_FILE_A","100","2000","2026","8109","001","202612","USD",1000,"D1"]
].sort((a,b)=>a[0].localeCompare(b[0]));
function buckets(rows, byCompany=false) {
  const b={};
  for (const {target:r} of rows) {
    const k=byCompany ? JSON.stringify([r.company,r.currency]) : r.currency;
    const g=b[k]??={count:0,sum:0}; g.count++; g.sum+=r.minor;
  }
  return b;
}
const fingerprint = s => JSON.stringify({
  rows:sig(s.rows),errors:s.errors,
  repairs:[...s.repairs.entries()].sort()
});
function decision(s, technical) {
  if (technical !== "SUCCESS") return "HOLD_TECHNICAL";
  if (s.errors.length) return "HOLD_UNRESOLVED";
  if (JSON.stringify(sig(s.rows)) !== JSON.stringify(expectedComplete)) return "HOLD_RECONCILIATION";
  return "PASS_FIXTURE_ONLY";
}
const original=JSON.stringify(receipts);
const scanned=scan(receipts,manifest);
eq(scanned.journal.length,14,"receipts");
eq(scanned.accepted.length,9,"accepted unique lines");
eq(scanned.errors.map(e=>[e.id,e.code]),[["L10","E_AMOUNT"],["L11","E_CURRENCY"]],"error identities");
eq(scanned.filtered,[{id:"L08",reason:"FILTER_PERIOD"},{id:"L09",reason:"FILTER_COMPANY"}],"filter identities");
eq(scanned.journal.filter(j=>j.kind==="REPLAY").map(j=>j.id),["L03"],"replay identity");
eq(scanned.journal.length,scanned.accepted.length+scanned.errors.length+
  scanned.filtered.length+scanned.journal.filter(j=>j.kind==="REPLAY").length,
  "receipt accounting");
const first=activateFirst(scanned);
eq(sig(first.rows),expectedFirst,"full first payload");
eq(buckets(first.rows),{VND:{count:7,sum:220000},USD:{count:2,sum:10000}},"first currency buckets");
eq(buckets(first.rows,true),{
 '["1000","VND"]':{count:6,sum:190000},'["2000","VND"]':{count:1,sum:30000},
 '["2000","USD"]':{count:1,sum:12500},'["1000","USD"]':{count:1,sum:-2500}
},"first company buckets");
eq(decision(first,"SUCCESS"),"HOLD_UNRESOLVED","green does not prove completeness");
const firstBefore=fingerprint(first);
const repaired=repair(first,correction);
eq([repaired.applied,repaired.replayed],[2,0],"two corrections");
eq(fingerprint(first),firstBefore,"repair does not mutate input");
const final=repaired.state;
eq(sig(final.rows),expectedComplete,"full final payload");
eq(final.errors,[],"all original errors resolved");
eq(buckets(final.rows),{VND:{count:8,sum:232000},USD:{count:3,sum:11000}},"final currency buckets");
eq(buckets(final.rows,true),{
 '["1000","VND"]':{count:7,sum:202000},'["2000","VND"]':{count:1,sum:30000},
 '["2000","USD"]':{count:2,sum:13500},'["1000","USD"]':{count:1,sum:-2500}
},"final company buckets");
eq(decision(final,"SUCCESS"),"PASS_FIXTURE_ONLY","final offline decision");
eq(decision(final,"RUNNING"),"HOLD_TECHNICAL","not final status");
const replay=repair(final,correction);
eq([replay.applied,replay.replayed],[0,2],"repair replay count");
eq(fingerprint(replay.state),fingerprint(final),"repair replay no state change");
eq(JSON.stringify(receipts),original,"raw input preserved");
const throws=(fn,msg,name)=>{assert.throws(fn,e=>e instanceof Error && e.message===msg,name);checks++;};
throws(()=>scan(receipts,{...manifest,complete:false}),"MANIFEST_INCOMPLETE","incomplete source");
throws(()=>scan(receipts.slice(1),manifest),"MANIFEST_COVERAGE","missing source line");
throws(()=>scan(receipts,{...manifest,companies:["1000"]}),"MANIFEST_SCOPE","scope drift");
let x=copy(receipts); x[13].row.amount="50001";
throws(()=>scan(x,manifest),"LINE_ID_CONFLICT","same source line changed");
x=copy(receipts);x[0].row.client="200";
throws(()=>scan(x,manifest),"NAMESPACE","wrong client");
x=copy(receipts);x[0].row.item=1;
throws(()=>scan(x,manifest),"KEY_TYPE","numeric key");
const nonempty=copy(first.rows);
throws(()=>activateFirst(scanned,nonempty),"TARGET_NOT_EMPTY","not initial load");
const dup=copy(scanned);dup.accepted.push(copy(dup.accepted[0]));
throws(()=>activateFirst(dup),"DUPLICATE_TARGET_KEY","duplicate target key");
const badPatch=copy(correction);badPatch[0].document="9999";
throws(()=>repair(first,badPatch),"REPAIR_IDENTITY","repair changes key");
const noRef=copy(correction);noRef[0].repairOf="not-the-original";
throws(()=>repair(first,noRef),"REPAIR_PROVENANCE","missing provenance");
const stillBad=copy(correction);stillBad[0].amount="12x";
throws(()=>repair(first,stillBad),"REPAIR_STILL_INVALID","still invalid");
const wrongField=copy(correction);wrongField[0].currency="USD";
throws(()=>repair(first,wrongField),"REPAIR_ALLOWED_FIELD","unapproved second field");
const atomic=copy(correction);atomic[1].currency="US";
throws(()=>repair(first,atomic),"REPAIR_STILL_INVALID","failed second correction");
eq(fingerprint(first),firstBefore,"failed batch leaves input unchanged");
const conflict=copy(correction);conflict[0].amount="12001";
throws(()=>repair(final,conflict),"REPAIR_CONFLICT","replayed repair changed");
const offset=copy(final);offset.rows[0].target.minor+=100;offset.rows[1].target.minor-=100;
eq(buckets(offset.rows),buckets(final.rows),"offset hides in totals");
eq(decision(offset,"SUCCESS"),"HOLD_RECONCILIATION","offset caught by full rows");
const noZero=copy(final);noZero.rows=noZero.rows.filter(x=>x.id!=="L04");
eq(buckets(noZero.rows).VND.sum,232000,"zero omission keeps sum");
eq(decision(noZero,"SUCCESS"),"HOLD_RECONCILIATION","zero omission caught");
const swapped=copy(final);swapped.rows.find(x=>x.id==="L05").target.company="1000";
eq(buckets(swapped.rows),buckets(final.rows),"namespace error hides in currency total");
eq(decision(swapped,"SUCCESS"),"HOLD_RECONCILIATION","namespace error caught");
const noError=copy(first);noError.errors=[];
eq(decision(noError,"SUCCESS"),"HOLD_RECONCILIATION","erasing errors is not completeness");
eq(classify({...receipts[0].row,currency:["VND"]}).code,"E_CURRENCY","array currency rejected");
eq(classify({...receipts[0].row,amount:120000}).code,"E_AMOUNT","number instead of raw string rejected");
eq(classify({...receipts[0].row,amount:"9007199254740992"}).code,"E_AMOUNT","unsafe integer rejected");
eq(fingerprint(first),firstBefore,"all negative tests preserve first state");
console.log(JSON.stringify({
 checks,receipts:14,uniqueSourceLines:13,filtered:2,initialErrors:2,
 initialActive:9,finalActive:11,repairApplied:2,repairReplay:2,
 finalCurrencyBuckets:buckets(final.rows),verdict:decision(final,"SUCCESS"),
 runtime:"SYNTHETIC_IN_MEMORY_ONLY"
},null,2));
```

### 9.1. Kết quả mong đợi

Trên fixture nguyên bản, mã in:

```json
{
  "checks": 47,
  "receipts": 14,
  "uniqueSourceLines": 13,
  "filtered": 2,
  "initialErrors": 2,
  "initialActive": 9,
  "finalActive": 11,
  "repairApplied": 2,
  "repairReplay": 2,
  "finalCurrencyBuckets": {
    "VND": {"count": 8, "sum": 232000},
    "USD": {"count": 3, "sum": 11000}
  },
  "verdict": "PASS_FIXTURE_ONLY",
  "runtime": "SYNTHETIC_IN_MEMORY_ONLY"
}
```

47 là số lệnh kiểm tra của đoạn mã này, không phải số record hoặc số bước monitor SAP. Một assertion có thể so cả mảng payload, nên không so số assertion với số dòng để suy độ bao phủ.

### 9.2. Tách kỳ vọng khỏi hàm đang được kiểm

expectedFirst chứa chín payload chuẩn và expectedComplete thêm hai payload đã được chủ nguồn giả lập xác nhận. Hai mảng không được tạo bằng cách gọi classify lên chính input. Nếu dùng cùng một hàm sai để tính actual và expected, lỗi có thể tự xác nhận chính nó.

Ví dụ: nếu một người đổi hàm chuẩn hóa để chuyển amount lỗi thành 0, kiểm “tổng của kết quả bằng tổng do cùng hàm tính” có thể vẫn qua. Kỳ vọng literal, bảng nguồn và phép tính tay độc lập giúp tránh vòng tròn đó.

Mặt khác, literal không tự chứng minh đúng. Người rà soát vẫn phải đối chiếu chúng với đề bài. Bởi vậy phần 7 và phần 8 đã trình bày từng dòng, cách cộng từng nhóm và nguồn gốc hai bản sửa, thay vì chỉ đưa một tổng kết.

### 9.3. Các phản chứng trong oracle

| Nhóm lỗi cố ý | Điều có thể đánh lừa người đọc | Hàng rào trong mã |
|---|---|---|
| complete=false | “File đã có rồi” | MANIFEST_INCOMPLETE |
| Thiếu L01 | Vẫn nhận được nhiều package | MANIFEST_COVERAGE theo tập id |
| Đổi scope companies | Tổng mới có vẻ hợp lý | MANIFEST_SCOPE |
| P04/L03 mang amount khác | Cùng id nên chọn bản cuối | LINE_ID_CONFLICT |
| Sai client | Số chứng từ và tiền còn giống | NAMESPACE |
| item là số thay vì chuỗi | 001 và 1 nhìn gần giống | KEY_TYPE |
| Đích ban đầu không rỗng | “Chỉ thêm vài dòng thử” | TARGET_NOT_EMPTY |
| Hai accepted cùng K | Tổng hợp có thể che va chạm | DUPLICATE_TARGET_KEY |
| Bản sửa đổi document | Chạy qua parse thành công | REPAIR_IDENTITY |
| Không có dấu vết raw gốc | Gắn nhãn “đã sửa” là đủ | REPAIR_PROVENANCE |
| Bản sửa vẫn là 12x | Hàng lỗi đã được chạm vào | REPAIR_STILL_INVALID |
| L10 sửa cả amount lẫn currency | Hai thay đổi nhưng chỉ một phê duyệt | REPAIR_ALLOWED_FIELD |
| Bản sửa thứ hai sai | Bản đầu có thể đã áp nửa batch | Đầu vào bất biến khi thất bại |
| Nhận lại bản sửa khác nội dung | “Lần mới hơn chắc đúng hơn” | REPAIR_CONFLICT |
| L01 +100, L02 −100 | Tổng VND và số dòng không đổi | So toàn payload |
| Bỏ dòng zero L04 | Tổng tiền không đổi | So tập id/khóa và toàn payload |
| Đổi company của L05 | Tổng riêng currency vẫn khớp | So đầy đủ namespace |
| Xóa danh sách lỗi ở M2 | Không còn lỗi hiển thị | Vẫn thiếu hai payload kỳ vọng |
| currency là mảng ["VND"] | JavaScript có thể ép kiểu ngầm | Kiểm typeof string |
| amount là number | Giá trị nhìn giống raw hợp lệ | Hợp đồng nguồn yêu cầu string |
| amount vượt safe integer | Dễ sai số âm thầm | Kiểm số nguyên an toàn |

“Bị chặn” ở đây là hành vi của hàm tổng hợp. Tên lỗi không cam kết SAP phát đúng mã đó. Các negative case không thử nghiệm lỗ hổng hay can thiệp hệ thống: chúng chỉ thay các phần tử trong bản sao dữ liệu tổng hợp.

## 10. Đọc kết quả đối chiếu theo nhiều tầng

### 10.1. Tầng 1: độ phủ và phân loại

Cần trả lời được từng id L01–L13 đang ở đâu. Ở M2, L08/L09 có lý do ngoài phạm vi; L10/L11 có lỗi chưa xử lý; chín id còn lại đã có payload. Không còn nhóm “mất đâu không rõ”.

Tuy nhiên, giải trình đầy đủ khác với tải thành công toàn phạm vi. L10/L11 đã được giải trình là lỗi nhưng chưa có dữ liệu hợp lệ. Do đó baseline M2 vẫn HOLD_UNRESOLVED.

Ở M4, 13 dòng nguồn khác nhau được giải trình thành 11 payload thuộc phạm vi và 2 dòng lọc. Receipt P04/L03 và hai lần giao lại bản sửa không làm số dòng nguồn khác nhau tăng lên.

### 10.2. Tầng 2: tập khóa

Phải so cả hai chiều:

- Kỳ vọng có nhưng actual thiếu.
- Actual có nhưng kỳ vọng không có.
- Khóa trùng trong actual.
- Khóa tồn tại cả hai phía nhưng thuộc tính hoặc số tiền khác.

So một chiều có thể bỏ sót dòng thừa. Chỉ so số dòng có thể bỏ sót việc mất L04 rồi thêm một K khác. Dùng document thay cho K có thể gộp L01/L02/L05 thành một nhóm sai.

Trong bài, expectedComplete giữ id để đọc và giữ đầy đủ K để kiểm. id không thay K: một id mới không làm hai target cùng K trở thành hợp lệ.

### 10.3. Tầng 3: payload và dấu

Không chỉ amount; phải so currency, period và department. Nếu company của L05 bị đổi, tổng VND toàn tập vẫn 232000. Nhưng số 30000 đã bị chuyển công ty, khiến báo cáo theo company sai dù biểu đồ toàn tập không đổi.

Dấu âm ở L02/L07 phải giữ nguyên. Dùng trị tuyệt đối làm VND tăng từ 232000 thành 272000 và USD tăng từ 11000 cent thành 16000 cent tại M4. Đó là sai ý nghĩa, không phải khác cách trình bày.

Giá trị zero của L04 là trạng thái hợp lệ. Xóa L04 khiến số dòng từ 11 còn 10 trong khi VND vẫn 232000. Với bài này, tồn tại và số tiền là hai bất biến khác nhau.

### 10.4. Tầng 4: nhóm và đơn vị

Đối chiếu company/currency vừa giúp khoanh vùng vừa kiểm nghiệm cách nhóm. Nhưng cả bảng nhóm cũng không thay toàn payload: tăng L01 và giảm L02 cùng company/currency có thể giữ mọi bucket.

Bởi vậy thứ tự kết luận nên là:

1. Khớp manifest và phân loại.
2. Khớp tập K, không trùng.
3. Khớp payload tại từng K.
4. Khớp số dòng và tổng của từng bucket.
5. Giải thích các chênh lệch có chủ đích giữa M2 và M4.
6. Nêu rõ giới hạn không có SAP runtime.

Không đảo thành “tổng đúng nên khỏi so chi tiết”.

### 10.5. Tầng 5: kỹ thuật, khả dụng và nghiệm thu

Một request kỹ thuật thành công không thay thế cổng về dữ liệu. Ngược lại, một bảng expected khớp cũng không chứng minh một công việc đang RUNNING đã kết thúc. Hàm decision cố ý ưu tiên HOLD_TECHNICAL nếu trạng thái chưa SUCCESS, rồi mới xét lỗi và payload.

Trong lab, PASS_FIXTURE_ONLY chỉ có nghĩa **trạng thái tổng hợp và chứng cứ được mô hình hóa đã đạt hợp đồng**. Không có kiểm tra query thật, quyền người đọc, delta downstream hoặc độ bền sau crash.

## 11. Sản phẩm mẫu: hồ sơ đầu-cuối FIRST-LOAD-04

### 11.1. Một biên bản có thể kiểm lại

```text
Case: FIRST-LOAD-04; phạm vi học tập, dữ liệu tổng hợp.
Nguồn: LAB_FILE_A / client100; snapshot SYN-CUT-01.
Đích logic: Standard aDSO có activation/change log trong tình huống.
Scope: company1000,2000; period202612; year2026.
Grain: một dòng chứng từ; K=source/client/company/year/document/item.
Raw:13 dòng nguồn duy nhất,14 receipts; P04/L03 là replay đúng payload.
Phân loại đầu:9 accepted,2 filtered(L08,L09),2 lỗi(L10,L11).
SYN-LOAD-01/SYN-RUN-A: xử lý đầu vào hoàn tất; không có SAP request thật.
M2:active9; VND220000/7 dòng; USD10000cent/2 dòng; HOLD_UNRESOLVED.
SYN-REPAIR-01: L10v2=12000VND; L11v2=1000USD-cent, có raw provenance.
M4:active11; VND232000/8 dòng; USD11000cent/3 dòng; lỗi còn0.
Đối chiếu: toàn K/payload khớp literal độc lập,4 company/currency buckets đúng.
Giao lại hai bản sửa:0 applied/2 replay, trạng thái không đổi.
Quyết định: PASS_FIXTURE_ONLY; chưa xác minh runtime SAP/quyền/query/hiệu năng.
```

Đây là biên bản tổng hợp, không phải mẫu chứa giá trị request ID SAP thật. Nếu dùng cấu trúc tương tự trong dự án, chỉ điền thông tin được phép lấy từ bằng chứng thực tế. Không đưa mật khẩu, token, chuỗi kết nối hoặc dữ liệu nhận dạng cá nhân vào tài liệu học.

### 11.2. Vì sao chọn cấu trúc hồ sơ này?

FIRST-LOAD-04 dùng đúng bảng nguồn ở mục 4, đích logic Standard aDSO có activation/change log trong tình huống, trạng thái active M0 rỗng và chính sách không nghiệm thu baseline khi còn lỗi. Sản phẩm bàn giao là biên bản mục 11.1 cùng các tập chi tiết L01–L13, raw lỗi, hai bản sửa và kết quả oracle. Không lấy một ảnh chụp tổng tiền thay thế những artifact đó.

1. **Giữ hai trục nhận và nghiệp vụ.** Manifest dùng dòng nguồn có id/revision, journal dùng receipt, còn active dùng K sáu thành phần. Nhờ vậy P04/L03 được giải thích là một lần nhận lại mà không gộp L01/L05 thuộc hai công ty.
2. **Đặt M2 và M4 cạnh nhau.** M2 có phần hợp lệ nhưng còn L10/L11 lỗi. Ghi riêng hai mốc ngăn một báo cáo dựa trên 9 dòng bị diễn giải thành baseline đủ 11 dòng; mức tăng sau sửa có nguồn gốc kiểm lại được.
3. **Đối chiếu payload trước tổng.** Literal từng K bắt được bù trừ L01/L02, thiếu L04 zero và đổi company của L05. Bốn bucket chỉ là lớp khoanh vùng và kiểm đơn vị, không phải chứng nhận thay cho toàn dòng.
4. **Ràng buộc bản sửa với raw bất biến.** repairOf và revision liên kết bản sửa L10/L11 với đúng lỗi. Chỉ cho sửa trường được giao giúp phân biệt sửa format amount với thay đổi danh tính hoặc đơn vị nghiệp vụ không được chấp thuận.
5. **Giới hạn phạm vi kết luận.** PASS_FIXTURE_ONLY có thể kiểm lại trong bộ nhớ; nó không xác nhận source complete thật, khả dụng Query, quyền người đọc, hiệu năng hay quan hệ downstream. Thiếu chứng cứ thực tế được ghi rõ thay vì điền một nhãn PASS chung.

### 11.3. Nhánh ngoại lệ và tiêu chí Given–When–Then

Nếu complete=false hoặc thiếu một id trong manifest, dừng ở cổng bằng chứng; không tạo baseline bằng cách tự đổi cờ hay coi dòng vắng là xóa. Nếu bản sửa L10 đổi document, giữ trạng thái M2 và ghi REPAIR_IDENTITY. Nếu bản sửa đầu hợp lệ nhưng bản thứ hai vẫn có currency=US, cả lời gọi repair thất bại trên bản sao; trạng thái M2 đầu vào không bị áp nửa batch. Đây là thuộc tính hàm lab, không phải bảo đảm transaction SAP.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | M0 rỗng, manifest đúng scope, đủ 14 receipt nguyên bản | Phân loại toàn bộ đầu vào | Có 13 dòng nguồn: 9 accepted, 2 filter, 2 lỗi; 1 receipt replay, raw không đổi |
| AC2 | Phân loại AC1 và activation logic của Standard trong bài | Đối chiếu M2 | Có 9 active, VND220000 và USD10000 cent; L10/L11 còn lỗi nên HOLD_UNRESOLVED |
| AC3 | Hai bản sửa đúng revision, repairOf và trường được sửa | Áp bản sửa rồi đối chiếu M4 | Có 11 active, lỗi0; mọi K/payload đúng, bốn bucket khớp mục 7.3; VND232000 và USD11000 cent tách riêng |
| AC4 | M4 đã đạt và giao lại đúng hai bản sửa | Gọi repair trên bản sao | applied0/replayed2; fingerprint không đổi, không tăng dòng hoặc tiền |
| AC5 | M4 nhưng L01+100 và L02−100 cùng bucket | Chạy đối chiếu toàn payload | Tổng và count còn khớp nhưng HOLD_RECONCILIATION; lưu hai sai khác thay vì sửa expected |
| AC6 | Payload M4 khớp nhưng technical=RUNNING | Lập kết luận | HOLD_TECHNICAL; không dùng bảng tiền đúng để tuyên bố công việc đã kết thúc |

### 11.4. Chênh lệch nào được chấp nhận?

| So sánh | Chênh lệch | Có chấp nhận trong bài không? | Vì sao |
|---|---|---|---|
| 14 receipts với 13 dòng nguồn | 1 receipt | Có | L03 nhận lại cùng payload, được giải trình |
| 13 dòng nguồn với 11 in-scope | 2 dòng | Có | L08 khác kỳ, L09 ngoài company |
| 11 in-scope với 9 active tại M2 | 2 dòng | Chưa nghiệm thu baseline | Còn L10/L11 lỗi |
| M2 với M4 | +12000 VND và +1000 USD-cent, +2 dòng | Có sau đối chiếu | Hai bản sửa có nguồn gốc và không đổi K |
| M4 với replay bản sửa | 0 dòng/0 tiền | Bắt buộc | Cùng bản sửa không được tạo tác động mới |
| Expected với actual cùng tổng nhưng khác company | Tổng chênh0 | Không | Payload/namespace sai |
| Expected với actual thiếu zero | Tiền chênh0, dòng chênh1 | Không | Tập dữ liệu không đúng |

Một chênh lệch “được giải thích” chưa chắc được nghiệm thu. M2 có giải thích cho hai dòng thiếu, nhưng chính sách baseline của bài vẫn yêu cầu chờ. Ghi rõ điều đó giúp người dùng báo cáo không hiểu “đã tìm nguyên nhân” thành “đã đủ dữ liệu”.

### 11.5. Những câu không nên có trong biên bản

- “Đã kiểm thử SAP” khi chỉ chạy mảng JavaScript.
- “Tất cả dữ liệu nguồn đầy đủ” khi chỉ có một manifest giả lập.
- “Đã thử phân quyền” vì không thấy cột nhạy cảm trong output.
- “Có thể rollback bất cứ lúc nào” khi chưa kiểm vòng đời change log và quan hệ đích sau.
- “Đã chống trùng” mà không nêu danh tính receipt, dòng nguồn và K.
- “Đã sửa lỗi” nhưng không có raw gốc, bản sửa và quyền thay đổi.
- “Đạt hiệu năng” vì bộ 14 receipt chạy tức thời trong máy cục bộ.
- “Có thể phát hành” khi kết quả mới là PASS_FIXTURE_ONLY.

Những giới hạn này không làm giảm giá trị bài kiểm tra. Chúng giữ cho kết luận chính xác và giúp người nhận biết phần việc còn cần chứng cứ khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng request xanh làm bằng chứng baseline đã đủ | Phần hợp lệ có thể đã xử lý trong khi L10/L11 chưa có payload; M2 bị dùng như M4 | Ghi cả trạng thái kỹ thuật, danh sách lỗi và đối chiếu; giữ HOLD_UNRESOLVED ở M2 |
| So 14 receipt với 9 active rồi gọi thiếu 5 dòng | Trộn lần nhận, dòng lọc, lỗi và trạng thái sau activation | Viết 14=9+2+2+1 cho receipt, 13=9+2+2 cho dòng nguồn; đối chiếu active riêng |
| Dedup theo document hoặc theo request/run | L01/L02/L05 là các K khác; run mới không tạo dòng nghiệp vụ mới | Giữ K sáu thành phần cho active và id/revision/payload cho replay; giữ request/run ở lineage |
| Bỏ zero hoặc chuyển amount âm thành trị tuyệt đối | Tập khóa và dấu nghiệp vụ sai dù zero không ảnh hưởng sum | Giữ L04=0, L02/L07 âm; kiểm từng payload và count cùng bucket |
| Ép 12x thành 0 hoặc đoán currency của US từ tổng | Che mất lỗi và thay ý nghĩa dữ liệu mà không có nguồn gốc | Giữ raw L10/L11 và E_AMOUNT/E_CURRENCY; chỉ dùng hai bản sửa cụ thể đã được giao trong tình huống |
| Bản sửa đổi thêm document hoặc currency không liên quan | Sửa format biến thành thay danh tính/đơn vị không được chấp thuận | Kiểm repairOf/revision và trường bất biến; từ chối REPAIR_IDENTITY hoặc REPAIR_ALLOWED_FIELD trước cập nhật |
| Chỉ so company/currency bucket hoặc xóa mảng errors cho hết lỗi | Bù trừ L01/L02 qua được tổng; xóa lỗi không thêm L10/L11 vào active | So K và toàn payload với literal độc lập; giữ HOLD_RECONCILIATION nếu còn khác expectedComplete |
| Coi error stack là bản lưu nguồn vĩnh viễn hoặc coi thiếu manifest là xóa | Vòng đời dữ liệu lỗi có giới hạn; tập chưa đầy đủ không chứng minh biến mất nghiệp vụ | Dùng bằng chứng được phép với vòng đời riêng; manifest thiếu thì HOLD, không purge hay tự mở rộng thu thập raw |

## Bài thực hành

Hãy làm trước khi xem phần gợi ý. Mọi biến thể bên dưới đều độc lập trừ khi đề nói rõ; không cộng dồn các thay đổi giữa các bài.

### Bài 1. Viết phương trình số dòng

Đầu vào là bảng 14 receipt ở phần 4. Không chạy mã.

Lập bảng theo package có số receipt, dòng nguồn mới, accepted, filtered, error và replay. Viết hai phương trình: một cho receipt, một cho unique source line. Nêu vì sao không cộng active M2 vào cả hai phương trình.

Đầu ra cần có đủ sáu cột và danh sách id ở từng nhóm, không chỉ số tổng.

### Bài 2. Đối chiếu lần đầu

Dùng chín payload hợp lệ ở M2. Tính tổng và số dòng theo company/currency, sau đó tổng riêng từng currency. Giải thích tại sao L04 vẫn phải được giữ và tại sao L01/L05 không phải duplicate.

Đầu ra là bốn bucket, hai tổng currency và một đoạn giải thích khóa không quá sáu câu.

### Bài 3. Trạng thái xanh nhưng chưa đủ

Một phiếu tổng hợp ghi technical=SUCCESS, active=9 và hai lỗi L10/L11. Một người đề xuất đổi kết luận sang PASS vì “không còn job lỗi”.

Viết quyết định và chỉ ra bằng chứng còn thiếu. Sau đó xét biến thể người đó xóa mảng errors nhưng không thêm hai payload. Dự đoán hàm decision trả gì trong hai trường hợp.

Đầu ra gồm hai verdict, lý do và bằng chứng tối thiểu để đi đến PASS_FIXTURE_ONLY.

### Bài 4. Kiểm tra bản sửa

Cho ba bản sửa L10 độc lập:

- A: amount="12000", document và currency giữ nguyên, revision2, repairOf đúng.
- B: amount="12000", đổi document thành "9999", các phần còn lại như A.
- C: amount="12000", đồng thời đổi currency thành "USD", các phần còn lại như A.

Dự đoán bản nào được chấp nhận và mã lỗi nào cho bản bị chặn. Nếu A cùng bản sửa L11 hợp lệ đã được áp, giao lại đúng cả hai sẽ tạo bao nhiêu dòng và tiền mới?

Đầu ra phải nêu quan hệ giữa sửa format dữ liệu và thay danh tính/đơn vị nghiệp vụ.

Trình bày riêng ba verdict/mã lỗi và số applied/replayed khi nhận lại, rồi nêu số dòng và hai tổng tiền còn giữ nguyên.

### Bài 5. Tổng đúng mà dữ liệu sai

Bắt đầu từ M4 chuẩn. Tăng L01 thêm 100 minor và giảm L02 đi 100. Sau đó làm một biến thể khác là bỏ L04.

Tính các chỉ số nào giữ nguyên và chỉ số nào đổi. Nêu vì sao so company/currency buckets chưa đủ cho biến thể đầu và vì sao so tiền chưa đủ cho biến thể sau.

Đầu ra là hai kết luận FAIL với loại bằng chứng phát hiện, không tự sửa số về expected.

Mỗi biến thể cần bảng count tổng thể, count/sum theo currency và danh sách payload hoặc K sai. “FAIL” ở đây là kết luận không nghiệm thu; verdict cụ thể của hàm lab là HOLD_RECONCILIATION.

### Bài 6. Manifest không đầy đủ

Nguồn gửi lại cùng danh sách nhưng complete=false. Một người nói “13 id vẫn đủ, chỉ là quên cập nhật cờ”.

Hãy quyết định dựa trên dữ kiện được giao. Đề xuất thông tin cần được chủ nguồn xác nhận mà không tự kết nối hoặc hỏi người khác trong bài. Nêu tại sao không được suy dòng vắng là xóa.

Đầu ra là một đoạn HOLD có phạm vi và loại bằng chứng cần bổ sung; không sửa complete thành true để chạy tiếp.

### Bài 7. Phân biệt request, run và nghiệp vụ

Một package bị thử lại, hệ thống quản lý có run ID mới nhưng dòng L03/rev1 giống hệt. Ở một biến thể khác, L03/rev1 cùng id nhưng amount tăng 1.

Dùng hợp đồng lab để phân loại hai trường hợp. Nêu vì sao không thể dùng run ID mới làm khóa nghiệp vụ hoặc luôn chọn payload đến sau.

Đầu ra là hai quyết định và danh sách các danh tính phải giữ riêng trong hồ sơ.

### Bài 8. Biên bản bàn giao

Viết tối đa 16 dòng cho toàn case từ M0 đến M5. Bắt buộc có scope/cut, K, số nhận/unique/filter/error, M2/M4, hai bản sửa, replay sửa lỗi, đối chiếu toàn payload và giới hạn chưa kiểm thử.

Sau đó ghi riêng một câu từ chối kết luận “đã chạy DTP thật”. Không bịa TSN, host, client bổ sung hoặc dữ liệu thực.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và giải thích cho tám bài thực hành</summary>

### Gợi ý bài 1

P01=(4;4;4;0;0;0), P02=(4;4;3;1;0;0), P03=(5;5;2;1;2;0), P04=(1;0;0;0;0;1), lần lượt là receipts/unique mới/accepted/filtered/error/replay.

Unique13=accepted9+filtered2+error2. Receipts14=accepted9+filtered2+error2+replay1. Accepted=L01–L07,L12,L13; filter=L08,L09; error=L10,L11; replay=P04/L03.

Active là một ảnh chụp trạng thái sau activation, không phải nhóm phân loại receipt. Cộng thêm9 vào phương trình sẽ đếm lại chín payload hợp lệ.

### Gợi ý bài 2

Bốn bucket M2: company1000/VND6 dòng/190000; company2000/VND1/30000; company1000/USD1/−2500cent; company2000/USD1/12500cent. Toàn currency: VND7/220000 và USD2/10000cent.

L04 bằng0 vẫn là một K tồn tại. L01/L05 khác company; L01/L02 khác item. Bỏ company hoặc item làm đổi grain. Không cộng220000 với10000 thành một tổng tài chính.

### Gợi ý bài 3

SUCCESS+hai lỗi trả HOLD_UNRESOLVED. Xóa mảng errors ở trạng thái9 dòng trả HOLD_RECONCILIATION vì expectedComplete vẫn có11 payload.

Muốn PASS_FIXTURE_ONLY cần bản sửa có nguồn gốc cho L10/L11, áp đúng hợp đồng, không còn lỗi, toàn K/payload khớp kỳ vọng độc lập và technical=SUCCESS. Chưa có bước nào biến kết quả đó thành PASS SAP runtime.

### Gợi ý bài 4

A hợp lệ trong lab. B trả REPAIR_IDENTITY do đổi document. C trả REPAIR_ALLOWED_FIELD do lỗi amount nhưng đổi cả currency. Nếu không có repairOf đúng thì chưa đến kết luận A hợp lệ.

Giao lại hai bản sửa đúng sau khi đã áp: applied0/replayed2; số dòng vẫn11, VND232000, USD11000cent. Đây là nhận lại cùng bản sửa chứ không phải ghi nhận thêm hai giao dịch.

### Gợi ý bài 5

| Biến thể độc lập | Tổng dòng | Dòng VND / sum minor | Dòng USD / sum cent | Bằng chứng sai |
|---|---:|---|---|---|
| L01+100, L02−100 | 11 | 8 / 232000 | 3 / 11000 | L01=120100 và L02=−20100, khác hai payload chuẩn |
| Bỏ L04 | 10 | 7 / 232000 | 3 / 11000 | Thiếu K của L04 dù tiền không đổi |

Biến thể bù trừ giữ mọi company/currency bucket vì cả hai dòng cùng bucket. Biến thể bỏ zero giữ sum nhưng giảm count. Cả hai trả HOLD_RECONCILIATION: phải dùng tập K và toàn payload, không nghiệm thu chỉ vì tổng khớp.

### Gợi ý bài 6

HOLD bằng chứng nguồn; lời gọi scan bị chặn với MANIFEST_INCOMPLETE, chưa tạo baseline đầy đủ theo hợp đồng. Cần bằng chứng từ chủ nguồn về snapshot đã đóng, phạm vi/bộ lọc, tập partition và số/tập dòng phù hợp; cờ nguồn không được tự sửa trong bài.

Dòng vắng trong đầu vào chưa đầy đủ có thể do chưa nhận, không phải xóa. Không dùng nó để purge target hoặc suy tình trạng nghiệp vụ.

### Gợi ý bài 7

Payload giống hệt L03/rev1 là REPLAY; amount khác cùng id/rev là LINE_ID_CONFLICT. Không chọn bản đến sau vì thứ tự vận chuyển không chứng minh thẩm quyền hoặc phiên bản nghiệp vụ.

Giữ source/client, snapshot, load request, run, package/receipt, source id/revision, K và activation relationship riêng. Một run mới là bằng chứng thực thi khác, không tự tạo thêm chứng từ.

### Gợi ý bài 8

Một biên bản hoàn chỉnh trong giới hạn đề bài:

```text
FIRST-LOAD-04; chỉ dữ liệu tổng hợp và hàm bộ nhớ.
Scope: LAB_FILE_A/client100, company1000/2000, period202612/year2026.
Cut: SYN-CUT-01; complete giả định lab, manifest L01–L13.
Grain: một dòng chứng từ; K=source/client/company/year/document/item.
M0 active rỗng; loại đích logic Standard có activation/change log.
Nhận 14 receipt, 13 dòng nguồn, 1 replay P04/L03 đúng payload.
Đầu tiên: 9 accepted; filter L08/L09; lỗi L10/L11, raw giữ nguyên.
SYN-LOAD-01/SYN-RUN-A chỉ là nhãn hồ sơ, không phải request SAP.
M2 active 9; VND 220000/7 dòng; USD 10000 cent/2 dòng; HOLD_UNRESOLVED.
L10v2 amount 12000 VND; L11v2 currency USD/1000 cent; repairOf/revision đúng.
M4 active 11, lỗi 0; VND 232000/8 dòng; USD 11000 cent/3 dòng.
Mọi K/payload và 4 company/currency buckets khớp kỳ vọng độc lập.
M5: giao lại 2 bản sửa cho applied 0/replay 2, fingerprint không đổi.
Kết luận PASS_FIXTURE_ONLY; tăng 2 dòng từ đúng bản sửa có nguồn gốc.
SAP/runtime/quyền/Query/hiệu năng/downstream chưa kiểm chứng.
```

M2 phải giữ HOLD dù đã giải thích nguyên nhân; M4 chỉ đạt hợp đồng fixture khi có đủ hai payload sửa đúng. Vì vậy biên bản không nhảy từ màu request sang xác nhận nguồn thật đầy đủ.

Câu giới hạn phù hợp: “Bài này chỉ chạy oracle JavaScript trong bộ nhớ trên dữ liệu tổng hợp; chưa thực hiện DTP, activation hoặc kiểm chứng quyền/runtime SAP thật.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phải xác định loại aDSO và cấu hình trước khi diễn giải “đã nạp xong”?
2. Một activation request có luôn tương ứng duy nhất một load request không? Hồ sơ nên lưu điều gì khi chưa rõ quan hệ?
3. Giải trình được nguyên nhân hai dòng thiếu có đồng nghĩa baseline đã đủ không?
4. Vì sao repairOf trong oracle không phải chữ ký bảo mật hoặc quyền sửa dữ liệu thật?
5. Có thể dùng error stack để bảo đảm sau này truy lại mọi dòng nguồn thành công không? Vì sao?
6. Nếu amount, currency và mọi tổng đúng nhưng department bị đổi, có thể nghiệm thu không?
7. Vì sao PASS của batch sửa lỗi bất biến trong bộ nhớ không chứng minh transaction, đồng thời hoặc lưu bền của SAP?

<details>
<summary>Mở đáp án và giải thích cho bảy câu tự kiểm tra</summary>

1. Khả dụng dữ liệu và ý nghĩa activation phụ thuộc biến thể. Ví dụ Standard trong bài cần activation để đối chiếu active; không áp cách đọc đó cho mọi aDSO chỉ vì cùng nhãn “nạp”.
2. Không mặc định một-một. Tài liệu phân biệt thời điểm load và activation; phải lưu đúng các ID và quan hệ từ bằng chứng được phép, phần chưa có ghi CHƯA XÁC MINH thay vì tạo liên kết giả.
3. Không. M2 đã giải thích L10/L11 là lỗi nhưng vẫn thiếu hai payload thuộc phạm vi. Chính sách của bài yêu cầu giữ HOLD_UNRESOLVED cho đến sửa đúng và đối chiếu đầy đủ.
4. repairOf chỉ là chuỗi mô tả raw để kiểm nguồn gốc theo hợp đồng lab. Nó không chống giả mạo, không cấp thẩm quyền, không thay bằng chứng phê duyệt và không xác thực người sửa.
5. Không. DTIS/error stack phục vụ xử lý với vòng đời liên quan request và kết quả xử lý. Không coi nó là kho lịch sử đầy đủ hoặc tự giữ raw thực tế ngoài quyền/mục đích/thời hạn được chấp thuận.
6. Không. department là payload dùng nhóm báo cáo; thay nó có thể đổi kết quả phân tích dù tổng currency khớp. Kiểm toàn payload phát hiện sai khác mà chỉ so amount sẽ bỏ sót.
7. Hàm chỉ clone object và trả kết quả trong một tiến trình. Không có transaction database, nhiều người ghi, lỗi mạng hoặc crash/restart; các tính chất hệ thống đó cần bằng chứng riêng, không suy từ PASS của fixture.

</details>

## Checklist nghiệm thu

- [ ] Phiếu nêu đúng loại đích logic, cấu hình liên quan và trạng thái active ban đầu; không tự xóa dữ liệu để tạo điều kiện “đầu tiên”.
- [ ] Scope ghi nguồn/client, company1000/2000, period202612/year2026 và SYN-CUT-01; complete được nhận diện là giả định lab.
- [ ] Manifest phủ đúng L01–L13; đủ 14 receipt không thay thế đối chiếu tập 13 id và payload.
- [ ] Load request, run, package, receipt, id/revision, K và activation relationship được giữ riêng; nhãn SYN không bị gọi là ID SAP thật.
- [ ] Phương trình đầu vào đạt 14=9 accepted+2 filtered+2 lỗi+1 replay và 13=9+2+2; L08/L09 có lý do cụ thể.
- [ ] M1 có 9 payload chờ/active 0; M2 active 9 còn 2 lỗi, giữ HOLD_UNRESOLVED dù technical=SUCCESS.
- [ ] K sáu thành phần và toàn payload khớp literal; L01/L02/L05 không bị gộp, L04 zero và các dòng âm được giữ.
- [ ] Bốn bucket M2/M4 đúng mục 7.3; M4 có 8 dòng VND/232000 và 3 dòng USD/11000 cent, không cộng chéo currency.
- [ ] L10/L11 có raw gốc, revision2 và repairOf đúng; chỉ sửa amount hoặc currency đã giao, không thay K/period/department.
- [ ] Batch sửa lỗi thất bại không đổi trạng thái đầu vào; nhận lại đúng hai bản sửa cho applied0/replayed2 và fingerprint không đổi.
- [ ] Ca thiếu manifest, xung đột payload, mất zero, bù trừ và xóa lỗi giả đều không bị nghiệm thu nhầm; expected không lấy từ chính classify.
- [ ] Kết luận ghi rõ chỉ PASS_FIXTURE_ONLY; source thật, quyền, Query, runtime, downstream và hiệu năng chưa xác minh, không có thông tin bí mật.

## 12. Giới hạn áp dụng và bước nối tiếp

Bộ kiểm tra đã chứng minh các bất biến được mô hình hóa: độ phủ manifest tổng hợp, phân loại dòng, giữ khóa/đơn vị, sửa lỗi có nguồn gốc, không nhân dữ liệu khi nhận lại và đối chiếu payload với literal độc lập.

Nó chưa chứng minh:

- Nguồn thật có thể cung cấp đầy đủ điểm cắt mong muốn.
- Metadata, chuyển đổi format và precision thực tế phù hợp aDSO.
- Luồng thật hỗ trợ đúng phương thức tải và error handling theo release.
- Không có các request khác, tải đồng thời hoặc trạng thái chưa giải quyết.
- Quyền xem nguồn, sửa lỗi, activation và đọc báo cáo đã được cấp đúng.
- Query thật chỉ đọc dữ liệu đã được phép sử dụng.
- Transaction, khóa, phục hồi sau lỗi hoặc lưu bền SAP có tính chất như hàm thuần.
- Hiệu năng, dung lượng, lịch vận hành và khả năng rollback thực tế đã đạt.
- Dòng đã đi tới các đích tiếp theo hoặc công bố báo cáo.

Ở một dự án, bước tiếp theo là đối chiếu thiết kế và chứng cứ được phép trong môi trường thích hợp theo quy trình đã được phê duyệt. Bài này dừng ở hồ sơ và fixture, không tự chạy tiếp một luồng hoặc đổi cấu hình.

Điểm mang sang các bài sau là cách đọc bằng chứng: **phạm vi rõ, danh tính tách biệt, mỗi dòng có kết quả, mỗi kết luận có giới hạn**. Một request hoàn tất là thông tin cần có. Một baseline đúng còn phải chứng minh dữ liệu của nó.

## Tài liệu tham khảo

Các nguồn SAP dưới đây hỗ trợ khái niệm sản phẩm. Toàn bộ nhãn SYN, dòng L01–L13, chính sách nghiệm thu, mã lỗi E_*, hàm JavaScript và số tiền là thiết kế riêng của bài. SAP Learning trình bày ví dụ đào tạo; SAP Help có lựa chọn release. Cần đối chiếu phiên bản và loại aDSO thực tế trước khi áp dụng ngoài fixture. Bản PDF được lập chỉ mục là 2023 SPS00; đường dẫn có `latest` có thể thay nội dung hoặc số trang về sau, nên tra đúng tên mục 3.7.2.1 thay vì chỉ dựa vào trang71. Hai nguồn về monitor và DTIS cũng cần chọn đúng release; không lấy điều mô tả trong tài liệu làm bằng chứng rằng hệ thống của người học đã được thử.

1. [SAP Learning — Loading Transactional Data from a Flat File](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/loading-transactional-data-from-a-flat-file_a115ce93-77de-4372-ac59-ae6af7b69aa1): ví dụ DataSource–Transformation–DTP và tải vào Standard aDSO.
2. [SAP Learning — Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f): phân biệt load/activation request và quản lý trạng thái theo loại đích.
3. [SAP Help — Modeling User Guide 2023 SPS00, mục 3.7.2.1 Standard DataStore Object](https://help.sap.com/doc/4327e89115414b2f94358aa52005408b/latest/en-US/SAP_BW_Modeling_User_Guide_en.pdf#page=71): đặc tính Standard, điều kiện Write Change Log cho rollback và yêu cầu đầy đủ của FULL snapshot; phải đối chiếu release, không tự bật Snapshot Support trong bài tải đầu này.
4. [SAP Help — Monitoring Data Transfer Process](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/11965da3103249338f519d139ac3a993.html): phạm vi quan sát request qua các bước và liên hệ đối tượng.
5. [SAP Help — Options for Error Handling, bản 2021](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/ff7b7fa599914d1db40804eaedb86084.html?locale=en-US&state=PRODUCTION&version=2021.00): các chính sách xử lý phần hợp lệ/lỗi; không mặc định cho release khác.
6. [SAP Help — Data Transfer Intermediate Storage](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/42fa1acfcf2c1aa2e10000000a422035.html): DTIS trong xử lý lỗi và vòng đời dữ liệu liên quan.
