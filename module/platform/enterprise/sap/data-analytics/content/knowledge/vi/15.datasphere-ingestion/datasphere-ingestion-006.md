# Kiểm tra cách xử lý xóa, đảo và điều chỉnh từ nguồn

> **Trọng tâm bài học:** Xóa kỹ thuật, đảo chứng từ và điều chỉnh có thể cùng làm một số tổng giảm nhưng cần ba cách diễn giải thay đổi khác nhau.
> **Nguyên tắc cốt lõi:** Chỉ nghiệm thu khi đầy đủ khóa, trạng thái, dấu tiền, kỳ, chiều phân tích và mốc đối chiếu đều đúng; một tổng thuần khớp không bù được chứng từ bị mất hay ảnh cũ ghi đè ảnh mới.

## Mục tiêu học tập

- Phân loại xóa vật lý, cờ xóa nghiệp vụ, tombstone, lưu trữ, đảo chứng từ và ảnh sau cập nhật.
- Viết hợp đồng diễn giải thay đổi cho một đối tượng nguồn cụ thể.
- Lập bảng diễn biến và bảng cầu nối số liệu trước, sau khi nhận thay đổi.
- Chứng minh chứng từ đảo không bị xử lý như lệnh xóa chứng từ gốc.
- Thiết kế kiểm thử checkpoint và replay mà không nhân đôi tác động hoặc làm sống lại khóa đã xóa.
- Xác định bằng chứng nào đủ cho kết luận đạt và bằng chứng nào còn thiếu.

## 1. Một số liệu giảm xuống có thể mang ba ý nghĩa khác nhau

Một dòng kế hoạch bị xóa, một hóa đơn được đảo và một giá trị kế hoạch được điều chỉnh đều có thể làm số tổng giảm. Tuy nhiên, ba trường hợp không được triển khai bằng cùng một quy tắc nạp.

- **Xóa kỹ thuật:** một khóa không còn thuộc trạng thái hiện hành của đối tượng nguồn. Đích cần phản ánh việc khóa đó không còn hoạt động theo hợp đồng nạp.
- **Đảo nghiệp vụ:** một nghiệp vụ mới triệt tiêu tác động của nghiệp vụ trước. Chứng từ gốc và chứng từ đảo có thể cùng tồn tại, mang hai khóa và hai ngày ghi sổ khác nhau.
- **Điều chỉnh:** có thể là ảnh sau cập nhật của cùng khóa hoặc một chứng từ điều chỉnh riêng. Phải xác định loại nào trước khi quyết định thay thế hay cộng thêm.

Nếu chỉ xem tổng cuối cùng, một luồng sai có thể tình cờ cho đúng số. Xóa chứng từ gốc và bỏ qua chứng từ đảo có thể đưa tổng về không, nhưng làm mất dấu vết, sai doanh số phát sinh và sai báo cáo theo kỳ. Bài này kiểm tra đồng thời **trạng thái khóa, giá trị, kỳ, quan hệ chứng từ và khả năng chạy lại**.

Trong module `SAP_DATA_ANALYTICS`, mục tiêu là xây dựng và kiểm chứng báo cáo, kế hoạch và sản phẩm dữ liệu từ chứng từ SAP. Ở chương Luồng nạp Datasphere, bài này tập trung vào phép thử thay đổi từ nguồn đến dữ liệu phục vụ báo cáo. Không hướng dẫn thực hiện xóa hay đảo chứng từ trên SAP.

> **Phạm vi thực hành:** tất cả tên hệ thống, đối tượng, khóa, vị trí sự kiện, bản ghi và thời điểm trong tình huống đều là dữ liệu tổng hợp của bài học. Không có SAP tenant thật, không kết nối hệ thống nguồn, không ghi sổ, không xóa dữ liệu, không deploy và không công bố sản phẩm dữ liệu. Các truy vấn và thuật toán phía dưới là thiết kế minh họa, chưa được chạy trên SAP.

## 2. Tách nghĩa nghiệp vụ khỏi cách truyền thay đổi

Một sự kiện có hai lớp thông tin độc lập:

```mermaid
flowchart TD
    A["Chốt khóa, phạm vi và loại ảnh theo hợp đồng"] --> B{"Thông điệp thuộc loại nào?"}
    B -- Xóa kỹ thuật --> C["Loại khỏi active, giữ dấu phiên bản lab"]
    B -- After-image --> D["Thay trạng thái bằng ảnh đầy đủ mới hơn"]
    B -- Chứng từ đảo hoặc thay thế --> E["Giữ khóa nghiệp vụ mới và liên kết gốc"]
    C --> F["Áp tiêu chí chỉ tiêu, dấu tiền, kỳ và currency"]
    D --> F
    E --> F
    F --> G["So khóa, payload, nhóm chiều và bridge với oracle"]
    G --> H{"Đủ bằng chứng đến mốc liên tục?"}
    H -- Không --> I["HOLD: giữ ngoại lệ, không nâng verified_pos"]
    H -- Có --> J["Thử replay và ảnh cũ trên bản sao trong bộ nhớ"]
    J --> K{"Không nhân đôi hoặc hồi sinh khóa?"}
    K -- Không --> I
    K -- Có --> L["PASS riêng cho fixture và phạm vi đã kiểm"]
```

Mã cập nhật kỹ thuật không tự chứng minh rằng chứng từ đã được đảo. Một cờ nghiệp vụ có chữ “deleted” cũng không tự chứng minh rằng nguồn đã phát sự kiện xóa vật lý.

### 2.1. Bảng phân biệt

| Hiện tượng | Khóa và giá trị thường quan sát | Điều phải kiểm tra | Không được suy ra |
|---|---|---|---|
| Xóa vật lý tại nguồn | Khóa biến mất khỏi trạng thái nguồn; kênh delta có thể phát thông điệp xóa | Đối tượng và kênh có truyền xóa không, thông điệp chứa khóa hay ảnh trước | Không thấy trong một lần trích nghĩa là đã bị xóa |
| Tombstone tại lớp lưu thay đổi | Dấu đánh dấu khóa không còn hoạt động | Cách lớp tiêu thụ loại khỏi tập hiện hành và cách duy trì dấu chống hồi sinh | Còn bản ghi đánh dấu nghĩa là xóa thất bại |
| Cờ xóa nghiệp vụ | Dòng vẫn tồn tại, cờ đổi trạng thái | Quy tắc lọc của từng chỉ tiêu | Cờ này phải được biến thành xóa kỹ thuật ở mọi tầng |
| Lưu trữ nguồn | Dòng không còn ở vùng trực tuyến như trước | Chính sách lịch sử, hành vi extractor và cách phân biệt lưu trữ với hủy | Dữ liệu tài chính lịch sử không còn giá trị |
| Chứng từ đảo | Chứng từ mới, thường có tham chiếu đến chứng từ trước | Khóa, số tiền có dấu, ngày ghi sổ và quan hệ gốc/đảo | Phải xóa chứng từ gốc hoặc tự đổi dấu thêm một lần |
| After-image | Cùng khóa, ảnh đầy đủ sau thay đổi | Thay phiên bản trước bằng phiên bản mới trong tập hiện hành | Số tiền mới là khoản tăng thêm |
| Bút toán điều chỉnh riêng | Khóa mới, có giá trị và kỳ riêng | Cộng như một nghiệp vụ độc lập theo hợp đồng | Ghi đè dòng gốc chỉ vì hai dòng có liên hệ |

“Tombstone” trong bài là thuật ngữ thiết kế chung cho dấu xóa. Nó không có nghĩa mọi đích SAP dùng cùng một mã, cùng một bảng hoặc cùng một định dạng thông điệp.

### 2.2. Hai mô hình đích không được trộn lẫn

**Đích trạng thái hiện hành** trả lời: tại một mốc đã xác nhận, mỗi khóa hiện mang giá trị nào và có hoạt động hay không? After-image thay thế trạng thái cũ; dấu xóa loại khóa khỏi tập hoạt động.

**Nhật ký thay đổi** trả lời: đã nhận những thay đổi nào, từ đâu và theo thứ tự nào? Nhật ký có thể giữ ảnh cũ, ảnh mới, thông điệp xóa và thông tin nhận trùng. Không cộng tất cả số tiền trong nhật ký để lập số dư hiện hành.

Một nhật ký có nhiều phiên bản cho cùng khóa không nhất thiết bị trùng lỗi. Ngược lại, một đích hiện hành có hai dòng hoạt động cùng đầy đủ khóa là dấu hiệu cần điều tra.

Ngoài ra, **sổ chứng từ nghiệp vụ** không đồng nghĩa nhật ký CDC. Chứng từ gốc và chứng từ đảo là hai nghiệp vụ hợp lệ; hai lần giao cùng một sự kiện CDC lại chỉ là một thay đổi được truyền lại.

## 3. Những điểm SAP cần xác minh trước khi áp dụng phép thử

### 3.1. Load type và khả năng nguồn/đích

SAP phân biệt Initial Only, Initial and Delta và Delta Only; nguồn và đích phải cùng hỗ trợ kiểu tải được chọn. Với đích Datasphere, tổ hợp còn phụ thuộc loại space và Delta Capture. Vì vậy, không lấy việc tạo được connection làm bằng chứng rằng mọi đối tượng đều truyền được xóa. Xem [Select Source and Target Connections for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md).

Nguồn SAP S/4HANA/ABAP có điều kiện theo phiên bản, loại đối tượng và các yêu cầu hệ thống. Với một CDS cụ thể, phải có bằng chứng về khả năng trích xuất và delta của chính đối tượng đó; không mặc định mọi CDS đọc được đều đủ điều kiện CDC. Đối chiếu [SAP S/4HANA and Other ABAP Sources for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-s-4hana-and-other-abap-sources-for-replication-flows-3f70579.md).

### 3.2. Xóa khỏi tập hoạt động không đồng nghĩa xóa vật lý tại đích

Tài liệu SAP về local table có Delta Capture mô tả dấu thay đổi và Active Records Table: dòng xóa có thể được giữ để truyền tiếp nhưng không còn thuộc tập hoạt động. Không dựa vào số dòng lưu nội bộ để kết luận báo cáo còn tính dòng xóa. Cấu trúc delta nội bộ không phải giao diện ổn định để tự xây tích hợp. Xem [Capturing Delta Changes in Your Local Table](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/capturing-delta-changes-in-your-local-table-154bdff.md).

Phần kiểm thử dưới đây dùng các quan hệ minh họa riêng, không truy vấn hay ghi trực tiếp bảng delta nội bộ của SAP. Khi áp dụng thực tế, chỉ dùng giao diện quan sát/tiêu thụ được hỗ trợ và được cấp quyền.

### 3.3. Mã thao tác phải gắn với đường truyền cụ thể

Ví dụ, tài liệu đích Apache Kafka phân biệt thông điệp xóa chỉ có khóa và thông điệp xóa có ảnh trước; một số nguồn ABAP truyền insert/update dưới dạng upsert. Các mã đó thuộc hợp đồng đầu ra được tài liệu mô tả, không phải bảng quy đổi dùng chung cho mọi đích. Xem [Apache Kafka Targets for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/apache-kafka-targets-for-replication-flows-6df55db.md).

Đặc biệt, không giả định mọi thông điệp xóa đều có số tiền. Để tính tác động của một xóa chỉ chứa khóa, mô hình đối chiếu phải biết trạng thái trước đó của khóa hoặc có ảnh nguồn đối chiếu phù hợp.

### 3.4. Đảo chứng từ có thể thuộc kỳ khác

SAP mô tả chứng từ đảo và hai cách cập nhật số phát sinh, gồm negative postings. Nếu kỳ của chứng từ gốc đã đóng, ngày đảo có thể thuộc kỳ còn mở. Vì vậy, kiểm tra số thuần không thay thế kiểm tra theo kỳ; không suy diễn dấu từ nhãn đảo. Xem [Document Reversal, SAP S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/a580d1538cdf4608e10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2023.latest).

Bài học không khẳng định mọi phân hệ đảo theo cùng quy trình FI. Khi làm với đối tượng thật, chủ nghiệp vụ phải xác nhận loại chứng từ, liên kết và đại lượng dùng trong báo cáo. Tình huống dưới đây chỉ dùng một chỉ tiêu giá trị có dấu đã chuẩn hóa, không mô phỏng toàn bộ sổ cái cân bằng Nợ/Có.

## 4. Viết hợp đồng kiểm thử trước khi nhìn số tổng

Hợp đồng là bảng quyết định mà người phụ trách nguồn, người xây luồng và người đối chiếu cùng hiểu. Nếu thiếu hợp đồng, cùng một kết quả có thể được người này gọi là đúng và người khác gọi là mất dữ liệu.

### 4.1. Nội dung bắt buộc của hợp đồng

| Nhóm | Câu hỏi phải trả lời |
|---|---|
| Đối tượng | Đang nạp bảng, CDS, DataSource hay sản phẩm dữ liệu nào? Là trạng thái hay dòng phát sinh? |
| Khóa | Đầy đủ những thành phần nào, ở mức header hay item, có hệ thống/client/ledger không? |
| Phạm vi | Công ty, ledger, niên độ, kỳ, loại chứng từ, trạng thái và phân quyền nào? |
| Thay đổi | Insert, after-image, before-image, delta lượng hay xóa được biểu diễn ra sao? |
| Cờ nghiệp vụ | Cờ xóa, cờ đảo, trạng thái hủy có làm thay đổi tiêu chí tính chỉ tiêu không? |
| Giá trị | Đã có dấu hay phải chuẩn hóa? Tiền giao dịch, tiền công ty hay tiền tập đoàn? |
| Thời gian | Ngày ghi sổ, ngày chứng từ, lúc thay đổi, lúc nhận và mốc bao phủ có nghĩa gì? |
| Chạy lại | Khóa sự kiện/vị trí nào đủ chứng minh nhận trùng và thứ tự? |
| Đối chiếu | Nguồn chuẩn độc lập nào cùng phạm vi và cùng mốc? Ai xác nhận? |
| Ngoại lệ | Cách xử lý khóa thiếu, phiên bản không rõ, xóa không biết trạng thái trước, tham chiếu chưa đến? |

Không điền tên trường SAP thật theo trí nhớ. Chỉ sử dụng trường đã được kiểm tra trong metadata, tài liệu và mẫu dữ liệu của đối tượng được cấp quyền.

### 4.2. Quy tắc về dấu và tiền tệ

Trong bài, `signed_amount` đã là giá trị có dấu của **một chỉ tiêu phân tích được chọn**. Số dương làm tăng chỉ tiêu, số âm làm giảm. Không áp thêm quy tắc đổi dấu vì `business_role = REVERSAL`.

Nếu nguồn thật cung cấp số tuyệt đối cộng mã Nợ/Có hoặc có cơ chế negative posting riêng, phải chuẩn hóa một lần theo ngữ nghĩa đã xác nhận. Kiểm thử phải có số dương, số âm và trường hợp đảo để bắt lỗi đổi dấu hai lần.

Tiền tệ luôn đi cùng giá trị. `1000 USD` không được cộng trực tiếp với `470000000 VND`. Không đổi tiền nếu thiếu loại tỷ giá, ngày tỷ giá, tiền đích và quy tắc làm tròn. Trong bài không có quy đổi tiền tệ, thuế hay số lượng, và không có dung sai do tỷ giá.

### 4.3. Quy tắc về thời gian

- `posting_period`: kỳ của số liệu nghiệp vụ, dùng để phân bổ chỉ tiêu trong bài.
- `source_commit_at`: lúc thay đổi được ghi nhận trong dòng thay đổi tổng hợp.
- `received_at`: lúc một lần giao đến lớp nhận.
- `source_pos`: vị trí thay đổi trong phân vùng nguồn giả lập.
- `verified_pos`: mốc đã được áp dụng và đối chiếu đầy đủ.

Không dùng `received_at` làm kỳ kế toán. Một cập nhật được nhận trong tháng 12 vẫn có thể sửa dòng kế hoạch của tháng 11. Không coi timestamp bằng nhau là bằng chứng hai thay đổi có cùng thứ tự.

## 5. Sản phẩm mẫu: kiểm chứng kế hoạch và chứng từ có liên hệ

### 5.1. Bối cảnh và giới hạn

Nhóm phân tích muốn kiểm tra hai sản phẩm số liệu riêng:

1. **Kế hoạch chi phí đang hiệu lực:** lấy đối tượng `PLAN`, loại dòng có cờ xóa nghiệp vụ, tổng hợp theo kỳ, cost center và tiền tệ.
2. **Giá trị chứng từ thực tế:** lấy đối tượng `JOURNAL`, giữ chứng từ gốc, đảo và chứng từ thay thế, tổng hợp giá trị có dấu theo kỳ ghi sổ.

Không cộng kế hoạch với thực tế thành một số tiền chung. Đây là hai loại chỉ tiêu; đặt cạnh nhau để so sánh không làm chúng trở thành cùng một tập cộng.

Giả định lab có hai luồng logic cùng nguồn tổng hợp, nạp vào các quan hệ hiện hành riêng trong **standard space**. Khả năng truyền thay đổi được giả định là đã được xác nhận cho lab; đó không phải kết quả chứng nhận một CDS hay tenant SAP thật. Không mở rộng kết quả sang file space, BW/4HANA, SAC hay một data product chưa được kiểm thử.

### 5.2. Khóa và các trường của lab

Khóa đầy đủ:

```text
(source_system, client, object_kind, company_code,
 ledger, fiscal_year, document_id, item_id)
```

Trong toàn bộ ca chính:

```text
source_system = LAB_SAP
client        = 100
company_code  = VN10
fiscal_year   = 2026
item_id       = 001
ledger        = '-' cho PLAN; '0L' cho JOURNAL
```

Các phần trên vẫn thuộc khóa dù được rút gọn trong bảng cho dễ đọc. `P10` trong bảng không có nghĩa chỉ cần `document_id` là đủ khóa cho hệ thống thật.

| Trường lab | Nghĩa |
|---|---|
| `object_kind` | PLAN hoặc JOURNAL; không phải tên loại đối tượng SAP chuẩn |
| `document_id` | Mã bản ghi/chứng từ tổng hợp |
| `posting_period` | `2026-11` hoặc `2026-12` |
| `cost_center` | A hoặc B, nhãn tổng hợp |
| `currency` | VND hoặc USD |
| `signed_amount` | Số tiền thập phân chính xác, không dùng số thực nhị phân |
| `business_deleted` | Cờ loại khỏi chỉ tiêu kế hoạch, N hoặc Y |
| `business_role` | PLAN, ORIGINAL, REVERSAL hoặc REPLACEMENT |
| `reversed_flag` | Thông tin chứng từ gốc đã bị đảo, không phải lệnh xóa |
| `reference_id` | Tham chiếu chứng từ gốc, chỉ rút gọn khóa trong ví dụ |
| `last_source_pos` | Vị trí phiên bản đã áp dụng của khóa trong lab |
| `technical_deleted` | Dấu xóa của mô hình kiểm thử, không phải tên cột SAP |

Mọi số VND trong bảng là **đồng**, không phải nghìn hay triệu đồng. Ví dụ `500000000 VND` là năm trăm triệu đồng. Số `1000 USD` là một nghìn đô la Mỹ. Ký hiệu số không có dấu phân cách hàng nghìn để dễ sao chép và tự cộng.

### 5.3. Trạng thái ban đầu S100

Snapshot S100 được giả định nhất quán tại mốc H100, `2026-12-01T00:00:00Z`. Tất cả dòng có `business_deleted=N`, `reversed_flag=N`, `technical_deleted=N`; chưa có `reference_id`.

| Đối tượng | ID | Vai trò | Kỳ | Cost center | Currency | signed_amount |
|---|---|---|---|---|---|---:|
| PLAN | P10 | PLAN | 2026-11 | A | VND | 500000000 |
| PLAN | P20 | PLAN | 2026-11 | A | VND | 120000000 |
| PLAN | P30 | PLAN | 2026-11 | B | VND | 80000000 |
| JOURNAL | J10 | ORIGINAL | 2026-11 | A | VND | 300000000 |
| JOURNAL | J20 | ORIGINAL | 2026-11 | B | VND | 200000000 |
| JOURNAL | J30 | ORIGINAL | 2026-11 | A | USD | 1000 |

Các tổng mở đầu:

```text
PLAN / VND / 3 dòng đủ điều kiện = 700000000
JOURNAL / VND / 2 dòng          = 500000000
JOURNAL / USD / 1 dòng          = 1000
Tổng dòng hiện hành            = 6
```

Giá trị khởi tạo cho phép so sánh phiên bản là H100. Đây là quy ước của fixture. Không tạo hoặc ghi đè checkpoint SAP bằng con số này.

### 5.4. Dòng thay đổi nguồn E101 đến E109

Ca giả lập có một phân vùng thứ tự toàn phần với vị trí 101 đến 109. Mỗi hàng là **một thay đổi nguồn duy nhất**. Các trường không nêu vẫn giữ nguyên; đối với upsert, ảnh chuẩn hóa đầy đủ phải được dựng đúng hợp đồng, không tùy tiện biến `NULL` thành “giữ giá trị cũ”.

| Pos/ID | Commit UTC ngày 01-12-2026 | Khóa | Thay đổi nguồn | Diễn giải mong đợi |
|---|---|---|---|---|
| 101 / E101 | 00:01:00Z | PLAN/P20 | Xóa vật lý, payload chỉ có khóa | Loại P20 khỏi tập hiện hành; lưu dấu xóa lab |
| 102 / E102 | 00:02:00Z | PLAN/P10 | After-image: amount=460000000, center=A | Thay 500000000 bằng 460000000 |
| 103 / E103 | 00:03:00Z | PLAN/P30 | After-image: business_deleted=Y, amount=80000000 | Giữ dòng hiện hành, loại khỏi chỉ tiêu kế hoạch |
| 104 / E104 | 00:04:00Z | JOURNAL/J40 | Dòng mới: REVERSAL, amount=-300000000, VND, center=A, kỳ=2026-12, ref=J10 | Thêm chứng từ đảo riêng |
| 105 / E105 | 00:05:00Z | JOURNAL/J10 | After-image: reversed_flag=Y, amount=300000000 | Giữ giá trị gốc; cập nhật cờ, không xóa |
| 106 / E106 | 00:06:00Z | JOURNAL/J50 | Dòng mới: REPLACEMENT, amount=270000000, VND, center=A, kỳ=2026-12, ref=J10 | Thêm chứng từ ghi thay thế riêng |
| 107 / E107 | 00:07:00Z | PLAN/P10 | After-image: amount=460000000, center=B | Chuyển phân bổ từ A sang B; tổng không đổi |
| 108 / E108 | 00:08:00Z | PLAN/P40 | Dòng mới: amount=40000000, VND, center=A, kỳ=2026-12, business_deleted=N | Thêm kế hoạch mới |
| 109 / E109 | 00:09:00Z | PLAN/P40 | After-image: amount=55000000, center=A, kỳ=2026-12 | Thay 40000000 bằng 55000000 |

J40 và J50 có `business_deleted=N`, `reversed_flag=N`, `technical_deleted=N`; các item, công ty, ledger và niên độ theo quy ước khóa. J10 sau E105 vẫn có vai trò ORIGINAL. P10 sau E107 vẫn ở kỳ 2026-11.

Một **lần giao thứ hai của E106** đến lúc `00:11:00Z`, mang cùng event ID, cùng pos, cùng payload. Nó không phải E110 và không tạo một chứng từ J50 thứ hai. Có 9 thay đổi nguồn, nhưng 10 lần giao delta trong ca này.

Mốc quan sát cuối là `2026-12-01T00:15:00Z`, khi lab đã nhận đủ mọi vị trí đến H109. Thời điểm đó không tự chứng minh đích đạt H109; bằng chứng áp dụng và đối chiếu mới quyết định mốc xác nhận.

### 5.5. Vì sao thiết kế ca theo cách này?

| Quyết định | Lý do | Đầu ra kiểm chứng |
|---|---|---|
| Tách PLAN khỏi JOURNAL, giữ đầy đủ khóa và currency | Kế hoạch và thực tế là hai chỉ tiêu, USD và VND là hai đơn vị; cùng document_id chưa chắc là cùng dòng | Bảng active ở mục 7.1 và các nhóm riêng ở 7.2 |
| Giữ J10, thêm J40 và J50 bằng khóa riêng | Đảo và thay thế là nghiệp vụ có dấu và kỳ riêng, không phải thao tác xóa lịch sử | Quan hệ J10–J40–J50, số liệu tháng 11/tháng 12 và bridge thực tế |
| Tách active kỹ thuật khỏi eligibility nghiệp vụ | P30 bị loại khỏi chỉ tiêu nhưng vẫn phải đối chiếu được trong tập hiện hành | Tám dòng active nhưng chỉ hai PLAN đủ điều kiện |
| Giữ oracle và mốc xác nhận độc lập với lớp nhận | Một vị trí lớn nhất hoặc một tổng đúng có thể che lỗ hổng, sai chiều và replay | So khóa/payload, bridge, tập mốc liên tục và các phép thử âm |

**Nhánh ngoại lệ:** Nếu chưa biết nguồn có truyền xóa, chưa phân biệt được after-image với delta lượng hoặc không xác định được baseline cùng mốc, hồ sơ phải ghi HOLD/chưa đủ bằng chứng. Không suy ra xóa từ một dòng vắng mặt, không sửa dữ liệu SAP để ép tổng khớp. Nếu J40 tới trước J10, giữ bằng chứng tham chiếu chưa đủ và kiểm lại sau mốc bao phủ; không xóa J40 hoặc tạo J10 giả.

## 6. Tự dựng kết quả trước khi xem lời giải

Không lấy chính bảng đích đang kiểm thử làm nguồn sinh “kết quả đúng”. Trước khi chạy mô phỏng, người kiểm thử cần lập một oracle, tức tập kết quả kỳ vọng độc lập, từ S100 và ý nghĩa của chín thay đổi.

### Nhiệm vụ A: trạng thái khóa

1. Liệt kê khóa nào biến mất khỏi tập hiện hành.
2. Liệt kê khóa nào còn hiện hành nhưng bị loại khỏi chỉ tiêu.
3. Cho biết có bao nhiêu dòng hiện hành và bao nhiêu dòng được hai chỉ tiêu riêng sử dụng.
4. Nêu trạng thái của J10 sau khi cả J40 và E105 đã tới.

### Nhiệm vụ B: số liệu

1. Tính tổng PLAN/VND và JOURNAL/VND sau H109.
2. Tách hai tổng theo kỳ 2026-11 và 2026-12.
3. Tách kế hoạch VND theo cost center.
4. Giải thích tại sao J30 không tham gia tổng VND.

### Nhiệm vụ C: chạy lại

1. Tính ảnh hưởng của lần giao thứ hai E106.
2. Nếu snapshot S100/P20 đến lại sau E101, P20 có được hoạt động trở lại không?
3. Nếu E107 đến trước E102, cần thông tin gì để không khôi phục nhầm cost center A?
4. Nếu chỉ biết timestamp nhưng không có thứ tự tin cậy, có được tuyên bố đã giải quyết thứ tự không?

Dừng tại đây và hoàn thành bảng riêng trước khi đọc phần tiếp theo. Không cần tài khoản SAP hay thao tác trên hệ thống nghiệp vụ.

## 7. Kết quả kỳ vọng: kiểm tra cả trạng thái và giá trị

### 7.1. Tập hiện hành tại H109

Trong mô hình lab, tập hiện hành không chứa dấu xóa kỹ thuật. P30 còn trong tập này vì chỉ có cờ xóa nghiệp vụ.

| Đối tượng | ID | Kỳ | Center | Currency | Amount | Cờ xóa nghiệp vụ | Cờ đã đảo | Vai trò / tham chiếu |
|---|---|---|---|---|---:|---|---|---|
| PLAN | P10 | 2026-11 | B | VND | 460000000 | N | N | PLAN |
| PLAN | P30 | 2026-11 | B | VND | 80000000 | Y | N | PLAN |
| PLAN | P40 | 2026-12 | A | VND | 55000000 | N | N | PLAN |
| JOURNAL | J10 | 2026-11 | A | VND | 300000000 | N | Y | ORIGINAL |
| JOURNAL | J20 | 2026-11 | B | VND | 200000000 | N | N | ORIGINAL |
| JOURNAL | J30 | 2026-11 | A | USD | 1000 | N | N | ORIGINAL |
| JOURNAL | J40 | 2026-12 | A | VND | -300000000 | N | N | REVERSAL / J10 |
| JOURNAL | J50 | 2026-12 | A | VND | 270000000 | N | N | REPLACEMENT / J10 |

Tám dòng hiện hành gồm ba PLAN và năm JOURNAL. Hai dòng PLAN đủ điều kiện cộng số là P10 và P40; cộng với năm JOURNAL cho bảy dòng sử dụng trong hai chỉ tiêu riêng. Số bảy này chỉ là phép đếm kiểm soát, không cho phép cộng các số tiền khác loại chỉ tiêu và khác currency.

P20 phải vắng mặt trong tập hiện hành. Nếu mô hình lab giữ một dòng trạng thái xóa, dấu đó mang khóa P20 và vị trí 101. Khi đó lớp trạng thái có thể chứa thêm dấu xóa ngoài tám dòng hiện hành. Đây là lựa chọn mô hình lab, không phải cam kết số dòng vật lý trong hệ thống SAP.

### 7.2. Tổng theo kỳ và currency

| Chỉ tiêu | Kỳ | Currency | Số dòng đủ điều kiện | Tổng |
|---|---|---|---:|---:|
| PLAN | 2026-11 | VND | 1 | 460000000 |
| PLAN | 2026-12 | VND | 1 | 55000000 |
| JOURNAL | 2026-11 | VND | 2 | 500000000 |
| JOURNAL | 2026-12 | VND | 2 | -30000000 |
| JOURNAL | 2026-11 | USD | 1 | 1000 |

Tổng các kỳ trong cùng chỉ tiêu, cùng currency:

```text
PLAN/VND    = 460000000 + 55000000   = 515000000
JOURNAL/VND = 500000000 - 30000000   = 470000000
JOURNAL/USD = 1000
```

Tổng PLAN trước khi áp cờ xóa nghiệp vụ là `595000000 VND`; số đó có thêm P30 `80000000 VND` và **không** phải chỉ tiêu kế hoạch đang hiệu lực. Cần đặt tên riêng nếu muốn dùng tổng trước lọc như một kiểm soát kỹ thuật.

### 7.3. Tổng theo cost center

| Chỉ tiêu | Center | Currency | Tổng đầu S100 | Tổng cuối H109 |
|---|---|---|---:|---:|
| PLAN đủ điều kiện | A | VND | 620000000 | 55000000 |
| PLAN đủ điều kiện | B | VND | 80000000 | 460000000 |
| JOURNAL | A | VND | 300000000 | 270000000 |
| JOURNAL | B | VND | 200000000 | 200000000 |
| JOURNAL | A | USD | 1000 | 1000 |

Chỉ kiểm tra tổng kế hoạch toàn công ty sẽ không phát hiện E107 bị bỏ sót. Tổng vẫn có thể là `515000000`, nhưng A và B sai mỗi bên `460000000`.

### 7.4. Quan hệ chứng từ

Chuỗi đúng là:

```text
J10: +300000000 VND, kỳ 2026-11, ORIGINAL, reversed_flag=Y
  |
  +-- J40: -300000000 VND, kỳ 2026-12, REVERSAL, ref=J10
  |
  +-- J50: +270000000 VND, kỳ 2026-12, REPLACEMENT, ref=J10
```

J10 và J40 có số thuần bằng không trong phạm vi hai kỳ cộng lại; từng kỳ không bằng không. J50 là nghiệp vụ riêng nên làm giá trị của nhóm liên hệ thành `270000000 VND`. J20 `200000000 VND` đưa tổng JOURNAL/VND toàn ca lên `470000000 VND`.

Không mặc định mọi chứng từ đảo thật đều một-một, cùng currency, cùng phạm vi phân tích hoặc triệt tiêu đúng một chỉ tiêu như fixture. Các kiểm tra quan hệ thực tế phải bám hợp đồng của đối tượng.

## 8. Bảng cầu nối: giải thích từng phần thay đổi

Bảng cầu nối, hay bridge, giải thích chênh lệch mở đầu và kết thúc theo các tác động đã được phân loại. Nó không thay thế so sánh đầy đủ khóa, nhưng giúp phát hiện thao tác sai nghĩa.

### 8.1. Bridge kế hoạch VND

| Thay đổi | Tác động vào chỉ tiêu | Tổng lũy kế |
|---|---:|---:|
| S100: mở đầu | 700000000 | 700000000 |
| E101: P20 xóa vật lý | -120000000 | 580000000 |
| E102: P10, 500000000 → 460000000 | -40000000 | 540000000 |
| E103: P30 đổi cờ xóa nghiệp vụ | -80000000 | 460000000 |
| E107: P10 chuyển A → B | 0 | 460000000 |
| E108: thêm P40 | 40000000 | 500000000 |
| E109: P40, 40000000 → 55000000 | 15000000 | 515000000 |

E101 chỉ chứa khóa nhưng tác động là trừ giá trị **trước đó** của P20. Không lấy số tiền rỗng trong payload xóa làm số không rồi kết luận xóa không ảnh hưởng tổng.

E102 và E109 là ảnh sau; tác động lên tổng bằng `giá trị mới - giá trị cũ`. Đích trạng thái thay giá trị cũ bằng giá trị mới, chứ không nhất thiết lưu một dòng âm chênh lệch. Dòng chênh lệch ở bridge là cách giải thích, không tự biến thành chứng từ nguồn.

### 8.2. Bridge thực tế VND

| Thay đổi | Tác động vào chỉ tiêu | Tổng lũy kế |
|---|---:|---:|
| S100: mở đầu | 500000000 | 500000000 |
| E104: thêm J40 đảo | -300000000 | 200000000 |
| E105: cập nhật cờ J10 | 0 | 200000000 |
| E106: thêm J50 thay thế | 270000000 | 470000000 |
| Giao lại E106 | 0 | 470000000 |

JOURNAL/USD giữ nguyên `1000`; không có bridge tỷ giá. PLAN và JOURNAL được trình bày riêng để không lẫn việc sửa kế hoạch với sửa sổ chứng từ.

### 8.3. Công thức tổng quát cho chỉ tiêu trạng thái

Gọi `eligible(s)` là hàm cho biết trạng thái `s` có thuộc chỉ tiêu không, và `value(s)` là số tiền đã chuẩn hóa của trạng thái đó. Quy ước trạng thái không tồn tại có đóng góp bằng không:

```text
contribution(s) = value(s), nếu trạng thái tồn tại và eligible(s)
                = 0,       trong các trường hợp còn lại

event_effect = contribution(after) - contribution(before)
closing      = opening + tổng event_effect của các thay đổi duy nhất
```

Khi tổng hợp theo chiều, `contribution` là một tập đóng góp theo nhóm chứ không chỉ một số. E107 có đóng góp `-460000000` ở A và `+460000000` ở B. Nếu chiều hoặc currency đổi, phải rút đóng góp khỏi nhóm cũ và đưa vào nhóm mới, không ghi đè nhãn chiều trên một tổng đã tính sẵn.

Công thức chỉ áp dụng khi ảnh trước và sau cùng chỉ tiêu, cùng hợp đồng. Với một extractor phát delta lượng thay vì after-image, phải dùng cách diễn giải riêng đã xác minh, không áp máy móc công thức thay thế trạng thái.

## 9. Thiết kế checkpoint và replay không gây sai lệch

### 9.1. Ba loại mốc cần tách

| Mốc lab | Ý nghĩa | Không chứng minh được |
|---|---|---|
| `received_pos` | Đã lưu bền vững phong bì dữ liệu đến vị trí nào | Dữ liệu đã áp đúng nghĩa |
| `applied_pos` | Các thay đổi trong phạm vi đã được áp dụng theo hợp đồng | Chỉ tiêu đã đối chiếu với nguồn |
| `verified_pos` | Đã đối chiếu đạt đến mốc nào | Mọi thay đổi tương lai cũng sẽ đúng |

Không nâng mốc xác nhận vượt một lỗ hổng chưa giải quyết chỉ vì đã nhận được sự kiện vị trí lớn hơn. Ca chính có thứ tự một phân vùng; hệ thống thật có nhiều đối tượng/phân vùng cần tập mốc tương ứng và quy tắc cắt nhất quán. Một số lớn nhất không tự đại diện cho toàn nguồn.

### 9.2. Khóa sự kiện và khóa nghiệp vụ giải quyết hai vấn đề khác nhau

- Khóa sự kiện giúp nhận ra hai lần giao cùng thay đổi, như hai lần E106.
- Khóa nghiệp vụ đầy đủ giúp xác định trạng thái cần thay, như các phiên bản của P10.
- Vị trí hoặc cơ chế thứ tự tin cậy giúp ngăn một ảnh cũ ghi đè ảnh mới.
- Băm payload giúp phát hiện cùng định danh sự kiện nhưng nội dung khác nhau; nó không tự chứng minh nguồn đúng.

Nếu cùng event ID nhưng payload khác, không coi là bản sao an toàn. Cần tách ngoại lệ và điều tra; không tùy chọn bản “mới hơn” theo lúc nhận. Nếu không có định danh/phiên bản đáng tin trong giao diện, không bịa một số thứ tự từ đồng hồ cục bộ rồi tuyên bố bảo đảm exactly-once.

### 9.3. Bộ quy tắc lab

Thuật toán sau chỉ mô tả một consumer tổng hợp. Nó không phải thao tác sửa checkpoint của Replication Flow hay truy vấn cấu trúc vận hành nội bộ SAP.

```text
Nhận phong bì của một sự kiện:
  1. Kiểm tra phạm vi, đầy đủ khóa, schema và kiểu thao tác đã khai báo.
  2. Lưu bằng chứng nhận bền vững; phân biệt một lần giao với một thay đổi.
  3. Nếu đã có cùng event_id và cùng payload_hash:
       ghi nhận delivery trùng; không tạo tác động nghiệp vụ mới.
     Nếu cùng event_id nhưng khác payload_hash:
       tạo ngoại lệ; không tăng mốc xác nhận qua sự kiện đó.
  4. Đọc trạng thái phiên bản của đầy đủ khóa, kể cả dấu xóa.
  5. Nếu source_pos cũ hơn phiên bản đã áp dụng:
       không thay trạng thái; ghi nhận ảnh cũ.
     Nếu source_pos bằng nhưng nội dung trạng thái mâu thuẫn:
       tạo ngoại lệ.
  6. Nếu là DELETE:
       ghi trạng thái không hoạt động và giữ dấu thứ tự của khóa.
     Nếu là UPSERT_AFTER_IMAGE:
       thay trạng thái bằng ảnh đầy đủ đã kiểm tra.
     Các loại khác không thuộc hợp đồng:
       không tự đoán cách xử lý.
  7. Ghi trạng thái và bằng chứng áp dụng theo cơ chế nhất quán.
  8. Chỉ tiến mốc áp dụng liên tục sau khi thay đổi đã bền vững.
  9. Đối chiếu riêng; chỉ tiến verified_pos khi các kiểm soát đạt.
```

Trong lab, `source_pos` có thể so sánh vì đã được giả định có thứ tự toàn phần. Với giao diện thật, dùng cơ chế thứ tự/recovery được hỗ trợ của công nghệ và nguồn đã chọn. Không giả định một cột sequence luôn có trong dữ liệu người dùng.

### 9.4. Tình huống gián đoạn sau E106

Giả sử trạng thái J50 đã lưu, nhưng mốc áp dụng bền vững mới đến 105. Sau gián đoạn, đầu vào phát lại E106 rồi E107 đến E109.

| Thử nghiệm | Kết quả đúng |
|---|---|
| Nhận lại E106 cùng ID/payload | J50 vẫn một khóa, amount=270000000 |
| Tính lại JOURNAL/VND | 470000000, không thành 740000000 |
| Nhận lại E107 | P10 vẫn B/460000000, không thêm một bản kế hoạch |
| Nhận lại E109 | P40 vẫn 55000000, không cộng thêm 55000000 |
| Tiến verified_pos | Chỉ sau kiểm tra đủ đến H109 |

Không đánh dấu sự kiện “đã xử lý” trước khi trạng thái của nó bền vững. Nếu đánh dấu trước rồi mất điện, replay có thể bị bỏ qua dù dữ liệu chưa được áp dụng. Ngược lại, nếu trạng thái đã ghi nhưng checkpoint chưa ghi, thiết kế phải chịu được việc nhận lại mà không nhân đôi tác động.

### 9.5. Không làm sống lại P20

Sau E101, trạng thái lab của P20 là không hoạt động ở vị trí 101. Một bản S100/P20 được giao trễ có vị trí 100 không được tạo lại P20.

```text
Trạng thái đang giữ: P20 / deleted / pos=101
Ảnh tới muộn:       P20 / active / amount=120000000 / pos=100
Quyết định:         bỏ qua ảnh cũ đối với trạng thái; giữ bằng chứng nhận
Kết quả:            P20 vẫn không hoạt động
```

Giữ dấu xóa đủ lâu là một phần của chính sách recovery của mô hình tự xây. Không tự đặt thời hạn dọn dấu bằng cảm tính; cần xét cửa sổ replay, snapshot cũ, lưu giữ nguồn và khả năng khôi phục. Với dịch vụ SAP quản lý, không xóa hay thay nội bộ dấu xóa để “dọn bảng”.

Một lần nguồn **thực sự tái tạo** cùng khóa sau xóa, nếu hợp đồng cho phép và có phiên bản mới đáng tin, là tình huống khác với phát lại ảnh cũ. Cần một test riêng với nghiệp vụ và danh tính rõ ràng; không mặc định mọi tái xuất hiện đều là lỗi hoặc đều hợp lệ.

### 9.6. Replay không phải reinitialization tùy tiện

SAP phân biệt pause/resume, stop và restart; khả năng giữ hoặc làm lại trạng thái phụ thuộc thao tác và kiểu run. Không dùng “dừng rồi chạy lại” như một từ đồng nghĩa an toàn cho replay. Cần đọc [Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md) cho môi trường được chọn.

Trong bài chỉ kiểm tra bằng fixture. Trên môi trường thật, thay đổi chế độ tải, reinitialization hay làm sạch đích cần phương án vận hành và phê duyệt phù hợp; không thực hiện để thử xem số có trở lại đúng hay không.

## 10. Bộ kiểm tra chỉ đọc cho mô hình quan sát

### 10.1. Các quan hệ được giả định

Các tên sau do bài đặt, không phải object SAP có sẵn:

- `LAB_SOURCE_EXPECTED_H109`: oracle độc lập của trạng thái nguồn tại H109.
- `LAB_TARGET_ACTIVE_H109`: ảnh quan sát của tập đích hiện hành tại cùng mốc.
- `LAB_DELIVERY_LOG`: bằng chứng từng lần giao trong fixture.
- `LAB_CONTROL_EXPECTED`: bảng tổng và số dòng kỳ vọng được lập trước.

Chỉ dùng dữ liệu tổng hợp, tối thiểu theo quyền. Không lấy bí mật connection, thông tin cá nhân, toàn bộ payload sản xuất hoặc cấu trúc kỹ thuật nội bộ vào bộ bằng chứng.

Các đoạn SQL dùng tên minh họa và cú pháp phổ biến để diễn tả kiểm soát. Khi hiện thực trong một môi trường được phép, phải chỉnh kiểu dữ liệu, tên cột và cú pháp theo công cụ hỗ trợ. Không có `DELETE`, `UPDATE`, `MERGE`, ghi sổ hay lệnh triển khai trong bộ kiểm tra.

### 10.2. Đếm khóa trùng ở tập hiện hành

```sql
SELECT
    source_system, client, object_kind, company_code,
    ledger, fiscal_year, document_id, item_id,
    COUNT(*) AS rows_per_key
FROM LAB_TARGET_ACTIVE_H109
GROUP BY
    source_system, client, object_kind, company_code,
    ledger, fiscal_year, document_id, item_id
HAVING COUNT(*) <> 1;
```

Kỳ vọng không có dòng trả về. Thực hiện riêng trên tập active; không áp kiểm soát “một dòng mỗi khóa” lên nhật ký nhiều phiên bản rồi coi mọi lịch sử là trùng.

Một kiểm tra bổ sung phải phát hiện khóa NULL hoặc rỗng theo hợp đồng. `GROUP BY` gom được NULL không có nghĩa NULL là khóa hợp lệ.

### 10.3. Tổng hợp đúng đối tượng và tiêu chí

```sql
SELECT
    object_kind,
    posting_period,
    currency,
    COUNT(*) AS eligible_rows,
    SUM(signed_amount) AS total_amount
FROM LAB_TARGET_ACTIVE_H109
WHERE
    (object_kind = 'PLAN' AND business_deleted = 'N')
    OR object_kind = 'JOURNAL'
GROUP BY object_kind, posting_period, currency
ORDER BY object_kind, posting_period, currency;
```

Kỳ vọng năm nhóm đúng bảng mục 7.2. Đối với ca này, không thêm điều kiện `reversed_flag='N'` vào JOURNAL: làm vậy sẽ loại J10 nhưng vẫn giữ số âm J40. Nếu báo cáo khác có chủ đích chỉ hiển thị chứng từ chưa đảo, phải đặt tên và định nghĩa riêng, không dùng nó thay chỉ tiêu thực tế có dấu ở đây.

Lặp lại phép tổng hợp với `cost_center` để kiểm E107. Sau đó so sánh theo khóa, vì tổng đúng không bảo đảm dòng đúng.

### 10.4. So sánh đầy đủ hai phía bằng FULL OUTER JOIN

```sql
SELECT
    s.document_id AS source_document,
    t.document_id AS target_document,
    s.object_kind AS source_object,
    t.object_kind AS target_object,
    s.signed_amount AS source_amount,
    t.signed_amount AS target_amount
FROM LAB_SOURCE_EXPECTED_H109 s
FULL OUTER JOIN LAB_TARGET_ACTIVE_H109 t
  ON  s.source_system = t.source_system
  AND s.client = t.client
  AND s.object_kind = t.object_kind
  AND s.company_code = t.company_code
  AND s.ledger = t.ledger
  AND s.fiscal_year = t.fiscal_year
  AND s.document_id = t.document_id
  AND s.item_id = t.item_id
WHERE
    s.document_id IS NULL
    OR t.document_id IS NULL
    OR s.signed_amount <> t.signed_amount
    OR s.currency <> t.currency
    OR s.posting_period <> t.posting_period
    OR s.cost_center <> t.cost_center
    OR s.business_deleted <> t.business_deleted
    OR s.reversed_flag <> t.reversed_flag
    OR s.business_role <> t.business_role
    OR COALESCE(s.reference_id, '#NONE#')
       <> COALESCE(t.reference_id, '#NONE#');
```

Trong fixture, tất cả cột so sánh trừ `reference_id` đều bắt buộc khác NULL; `#NONE#` bị cấm là giá trị tham chiếu thật. Phải kiểm tra ràng buộc này trước truy vấn, hoặc dùng phép so sánh NULL-safe mà hệ quản trị hỗ trợ. Không để `NULL <> value` trở thành UNKNOWN rồi che một sai lệch.

Kỳ vọng không có dòng trả về sau khi cả hai tập đã được chứng minh cùng H109. Đối với nguồn thật, snapshot nguồn và dữ liệu đích cần một cách cắt nhất quán được hỗ trợ; chạy hai truy vấn vào hai thời điểm khác nhau không tạo ra bảo đảm đó.

### 10.5. Tách delivery trùng khỏi chứng từ trùng

```sql
SELECT event_id, COUNT(*) AS delivery_count
FROM LAB_DELIVERY_LOG
GROUP BY event_id
HAVING COUNT(*) > 1;
```

Kỳ vọng E106 có hai lần giao. Điều đó không làm bài thất bại nếu cùng payload và chỉ có một tác động bền vững. Kiểm thêm hash payload theo event ID; cùng ID khác hash là ngoại lệ, không phải replay lành tính.

Sau đó kiểm tra JOURNAL/J50 trong tập hiện hành: đúng một khóa đầy đủ, giá trị `270000000 VND`, kỳ 2026-12. Không dùng `DISTINCT amount` để chữa đếm trùng, vì hai chứng từ hợp lệ có cùng số tiền vẫn phải được giữ.

### 10.6. Kiểm tra quan hệ đảo

Tạo danh sách nhóm J10, J40, J50 bằng khóa tham chiếu đã chuẩn hóa. Kiểm độc lập:

1. J40 mang vai trò REVERSAL, tham chiếu đến đúng khóa J10.
2. J10 vẫn hiện hành với cờ đã đảo và giá trị gốc.
3. Tổng J10+J40 trong VND là không; hai kỳ của chúng khác nhau đúng fixture.
4. J50 có khóa riêng, không phải bản sao CDC của J10 hoặc J40.
5. Không có hai bản J40 do nhận lại cùng sự kiện.

Trong ca thật, tham chiếu phải gồm thành phần khóa đầy đủ, không nối chỉ bằng số chứng từ. Một chứng từ đảo tới trước chứng từ gốc có thể gây tham chiếu tạm chưa tìm thấy; cần phân biệt độ trễ được kiểm soát với thiếu gốc thật sự sau mốc bao phủ.

## Lỗi thường gặp và cách sửa

Các ca dưới là **biến thể độc lập** trên cùng fixture, không cộng dồn tất cả lỗi vào một lần chạy. Trước mỗi biến thể, khôi phục bản sao lab đúng trạng thái xuất phát; không khôi phục hay can thiệp dữ liệu SAP thật.

| Cách làm sai / lỗi giả lập | Biểu hiện và hệ quả | Kiểm tra phân biệt | Kết luận | Cách sửa cụ thể |
|---|---|---|---|---|
| Bỏ qua E101 | P20 còn active; kế hoạch cao hơn 120000000 | So khóa P20 và dấu nhận E101 | Xóa chưa được áp, không phải chênh lệch tỷ giá | Đối chiếu P20 với baseline và sự kiện xóa; sửa quy tắc bỏ sót trong mô hình lab rồi chạy lại phép so khóa. |
| Coi payload xóa thiếu amount là xóa không tác động | P20 có thể bị đánh dấu nhưng aggregate cũ còn số | So active detail với aggregate sau E101 | Cần tái lập đóng góp cũ đúng hợp đồng | Lấy đóng góp trước của P20 từ baseline, rút 120000000 khỏi nhóm cũ và so lại active detail với aggregate. |
| Append ảnh mới E102 | P10 có hai phiên bản trong tập active hoặc số P10 thành 960000000 | Đếm khóa và so P10 riêng | After-image bị hiểu thành khoản phát sinh | Thay trạng thái P10 bằng after-image 460000000; giữ phiên bản cũ ở lịch sử nếu cần, không ở tập active. |
| Bỏ cờ xóa nghiệp vụ E103 trong chỉ tiêu | Tổng PLAN=595000000 thay vì 515000000 | So tổng trước/sau eligibility | Sai tiêu chí chỉ tiêu, không nhất thiết sai CDC | Áp eligibility business_deleted=N cho PLAN; giữ P30 trong bằng chứng active và tính lại tổng 515000000. |
| Không áp E107 | Tổng PLAN vẫn đúng nhưng sai center | So A=55000000, B=460000000 | Tổng chung che sai phân bổ | Áp ảnh mới hơn pos107; kiểm A=55000000/B=460000000 và so payload P10, không chỉ tổng. |
| Loại J10 vì cờ đã đảo | JOURNAL/VND=170000000 | Kiểm J10 còn trong tập chỉ tiêu không | Lọc mất chứng từ gốc, không được gọi là đối chiếu đạt | Bỏ bộ lọc reversed_flag khỏi đúng chỉ tiêu JOURNAL của ca này; giữ J10/J40 và kiểm lại kỳ. |
| Không nạp J40 | JOURNAL/VND=770000000 | Kiểm riêng khóa J40 và kỳ 2026-12 | Thiếu chứng từ đảo | Xác minh khóa J40 cùng mốc bao phủ; khi chưa đủ bằng chứng giữ HOLD, không tạo chứng từ đảo giả. |
| Đổi dấu J40 lần nữa | J40 thành +300000000; JOURNAL/VND=1070000000 | So signed_amount với oracle | Sai chuẩn hóa dấu | Giữ signed_amount đã chuẩn hóa -300000000 của J40; chỉ chuẩn hóa dấu một lần theo hợp đồng. |
| Giao lại E106 tạo tác động lần hai | JOURNAL/VND có thể thành 740000000 | So ID sự kiện, khóa J50 và tổng | Replay không idempotent | Dedupe cùng event ID/payload và upsert theo đủ khóa; thử lại E106 trên bản sao lab để J50 chỉ đóng góp một lần. |
| Ảnh P20/H100 đến muộn làm sống lại khóa | PLAN tăng thêm 120000000 | Kiểm phiên bản dấu xóa và thứ tự áp | Mất hàng rào phiên bản sau xóa | Giữ dấu phiên bản pos101 của P20 và từ chối ảnh cũ pos100; không xóa hàng rào phục hồi để dọn bảng. |
| Dùng received_at để chia kỳ | Chứng từ tháng 11 bị đưa sang tháng 12 | So posting_period với ngày nhận | Sai nghĩa thời gian | Nhóm chỉ tiêu theo posting_period đã xác minh; giữ received_at riêng làm bằng chứng đường truyền. |
| Cộng J30/USD vào tổng VND | Tổng pha đơn vị, không có ý nghĩa | Nhóm lại theo currency | Kiểm soát đơn vị thất bại | Nhóm theo currency hoặc dùng hợp đồng quy đổi riêng đã duyệt; trong fixture này tuyệt đối không quy đổi. |

Các số sai có giá trị chẩn đoán trong đúng fixture này. Trong dữ liệu thật, nhiều lỗi có thể bù trừ nhau; không dùng một chênh lệch tổng để kết luận chắc chắn nguyên nhân.

### Khi nguồn không có khả năng truyền xóa

Nếu đối tượng hoặc phương thức trích chỉ cho ảnh hiện hành mà không có tín hiệu xóa đáng tin, kết luận là **chưa có bảo đảm lan truyền xóa qua delta**. Không đánh dấu đạt bằng cách chỉ kiểm insert/update.

Một phương án đối chiếu snapshot chỉ có thể so chênh tập khóa khi snapshot được chứng minh đầy đủ, cùng phạm vi, cùng quyền và có mốc cắt thích hợp. Thiếu dòng do filter, phân trang lỗi, quyền thay đổi hoặc nguồn đang tải dở không được biến thành hàng loạt lệnh xóa ở đích.

Nếu chọn cách xây lại snapshot ở một môi trường được phép, phải có quy trình riêng cho tính nhất quán, tác động đích, lịch sử và phục hồi. Bài này không thực hiện hoặc phê duyệt phương án đó.

### Khi biến mất vì filter hoặc join

Một dòng không còn thấy trong kết quả phân tích chưa đủ để phân loại là xóa vật lý. Có thể cờ trạng thái đổi, chiều phân tích mất kết nối, filter thay đổi hoặc quyền quan sát khác đi.

Thử riêng một ca: đối tượng nguồn còn P10 nhưng điều kiện view không còn nhận P10. Cần xác định hợp đồng của chính đường truyền có phát tín hiệu rút dòng khỏi kết quả không. Không giả định mọi nguồn đều xử lý việc ra/vào filter như cùng một thao tác xóa.

Đối với kiểm soát downstream, so ba điểm quan sát độc lập: dữ liệu nhận hợp lệ, trạng thái hiện hành và kết quả sau quy tắc phân tích. Nếu trạng thái đúng nhưng đầu ra sai, không vội sửa luồng nạp để bù cho lỗi mô hình.

### Khi dữ liệu được lưu trữ

Trong thiết kế báo cáo lịch sử, lưu trữ nguồn và hủy nghiệp vụ là hai quyết định khác nhau. Phải hỏi báo cáo cần phản ánh lịch sử đã ghi nhận hay chỉ phần dữ liệu nguồn đang trực tuyến.

Trước khi áp dụng hành vi lưu trữ của một đối tượng SAP, kiểm tra tài liệu và cấu hình tương ứng. Không tự chuyển mã lưu trữ thành số âm, không tự giữ lại mọi dòng bị xóa và không tự can thiệp cấu hình nguồn. Một chính sách lịch sử được duyệt phải được kiểm thử riêng với nguồn đối chiếu có cùng phạm vi.

## 11. Trình tự thực hành có kiểm soát

### Bước 1: chốt hợp đồng

Điền đủ khóa, scope, loại ảnh, dấu, currency, kỳ và eligibility. Tách trường thật đã xác minh khỏi tên tổng hợp của fixture. Nếu thiếu thông tin về xóa hoặc ảnh cập nhật, ghi rõ “chưa xác minh”, không tự suy đoán.

### Bước 2: chuẩn bị oracle độc lập

Từ S100 và bảng sự kiện, tính các bảng ở mục 7 và bridge ở mục 8 bằng phương pháp độc lập với logic nạp. Người kiểm tra có thể tính tay hoặc dùng bảng tính của riêng ca lab. Không sao chép kết quả quan sát của đích rồi gắn nhãn nguồn chuẩn.

### Bước 3: kiểm tra trạng thái đầu

Chứng minh sáu khóa hiện hành, ba tổng mở đầu, phạm vi và mốc H100 đúng. Nếu baseline sai, dừng phép so sánh cuối; nếu không, không thể phân biệt lỗi initial với lỗi delta.

### Bước 4: áp các thay đổi trên mô hình lab

Quan sát sau từng mốc E101, E103, E106 và E109. Với mỗi mốc, lưu khóa thay đổi, tác động kỳ vọng, trạng thái quan sát và kết quả đối chiếu. Trong bài, việc “áp” chỉ có nghĩa làm bài mô phỏng trên dữ liệu tổng hợp.

### Bước 5: thử giao lại và ảnh cũ

Thử lại E106 cùng payload; thử nhận E102 sau E107; thử đưa S100/P20 đến sau E101. Không thay đổi thứ tự nguồn chuẩn của oracle để chiều theo thứ tự nhận. Kết quả cuối vẫn phải theo phiên bản hợp lệ đã xác định.

### Bước 6: thử lỗi có chủ đích

Chọn một biến thể trong mục Lỗi thường gặp và cách sửa. Kiểm chứng rằng ít nhất một kiểm soát phát hiện lỗi. Một bộ kiểm thử chỉ luôn hiện xanh mà không bắt được lỗi đã biết chưa có giá trị bảo vệ.

### Bước 7: lập hồ sơ kết luận

Kết luận chỉ bao phủ fixture, hợp đồng, mốc và tầng đã kiểm. Không viết “SAP hỗ trợ xóa đúng” khi chỉ mới tính bảng tay; ghi “mô hình kiểm thử có oracle và điều kiện đạt, chưa có bằng chứng runtime SAP”.

## 12. Hồ sơ bằng chứng và tiêu chí nghiệm thu

### 12.1. Mẫu biên bản tối thiểu

```text
Test ID:              LAB-DELETE-REVERSAL-CORRECTION-01
Môi trường:           fixture tổng hợp, không SAP runtime
Đối tượng:            PLAN và JOURNAL theo hợp đồng bài học
Scope:                LAB_SAP / client 100 / VN10 / fiscal year 2026
Ledger:               '-' cho PLAN; '0L' cho JOURNAL
Baseline:             S100, 2026-12-01T00:00:00Z
Cut dự kiến:          H109, quan sát cuối 2026-12-01T00:15:00Z
Thay đổi duy nhất:    9
Lần giao delta:       10, gồm E106 được giao 2 lần cùng payload
Oracle:               trạng thái độc lập và bridge mục 7-8
Kết quả quan sát:     [điền khi thực hiện mô phỏng]
Mốc đã áp:            [điền bằng bằng chứng]
Mốc đã đối chiếu:     [điền bằng bằng chứng]
Ngoại lệ:             [không / danh sách và phạm vi ảnh hưởng]
Kết luận:             [PASS / FAIL / CHƯA ĐỦ BẰNG CHỨNG]
SAP runtime:          CHƯA THỰC HIỆN
```

Đây là mẫu cần điền, không phải log đã thực thi. Bài học không tạo chứng cứ giả rằng đã quan sát run log hoặc dữ liệu SAP thật.

Nếu có môi trường thực hành được cấp phép sau này, bổ sung định danh run/object, phiên bản hợp đồng, nguồn snapshot đối chiếu, các mốc bao phủ được hỗ trợ, bộ lọc và vai trò quan sát. Che dữ liệu nhạy cảm; không lưu mật khẩu, token hay thông tin đăng nhập trong biên bản.

### 12.2. Điều kiện PASS của ca tổng hợp

| Nhóm kiểm soát | Điều kiện đạt |
|---|---|
| Baseline | 6 khóa, PLAN/VND=700000000; JOURNAL/VND=500000000; JOURNAL/USD=1000 |
| Phạm vi | Đúng đầy đủ khóa, công ty, client, ledger, niên độ và mốc |
| Xóa kỹ thuật | P20 không còn active sau E101 và không hồi sinh do S100 tới muộn |
| Cờ nghiệp vụ | P30 vẫn hiện hành nhưng không thuộc kế hoạch hiệu lực |
| After-image | P10=460000000/B; P40=55000000/A; không cộng dồn ảnh |
| Đảo chứng từ | J10, J40 cùng tồn tại, đúng khóa, kỳ, dấu và tham chiếu |
| Điều chỉnh riêng | J50 là một chứng từ riêng, hiện hành đúng một lần |
| Số dòng | 8 dòng active; 2 PLAN đủ điều kiện; 5 JOURNAL |
| Giá trị | Đúng các nhóm mục 7.2 và 7.3; bridge chênh lệch không còn dư |
| Replay | E106 giao lại không làm đổi trạng thái hoặc số tổng |
| Thứ tự | Ảnh cũ không ghi đè ảnh mới; không có khoảng trống bị bỏ qua |
| Bằng chứng | Có oracle độc lập, kết quả quan sát và mốc xác nhận rõ ràng |

Nếu trạng thái và tiền đúng nhưng tham chiếu đảo sai, không đạt. Nếu tổng đúng nhưng cost center sai, không đạt. Nếu mọi giá trị nhìn đúng nhưng không xác định được mốc bao phủ, kết luận “chưa đủ bằng chứng”, không phải PASS.

### 12.3. Những điều nằm ngoài kết luận

Ca này chưa chứng minh hiệu năng, quyền truy cập theo người dùng, tính đầy đủ của một CDS thật, cấu hình Delta Capture thật, hành vi bộ nhớ đệm SAC, bộ nạp BW/4HANA hay việc phân phối data product trong SAP Business Data Cloud. Các đường tiêu thụ đó cần kiểm thử riêng cùng ngữ nghĩa đã chốt.

Một tầng downstream có thể đọc dữ liệu theo lịch khác. Không dùng một báo cáo còn cache để phủ nhận ngay trạng thái đích; trước hết ghi rõ lần làm mới và mốc dữ liệu mà báo cáo thực sự nhìn thấy. Cũng không viện lý do cache để bỏ qua một sai lệch chưa xác minh.

### 12.4. Sản phẩm mẫu hoàn chỉnh và cổng kết luận

Đầu vào là S100, chín thay đổi E101–E109, lần giao lại E106 và hợp đồng ở mục 4–5. Chuỗi đầu-cuối của sản phẩm là: chốt S100 → diễn giải từng thay đổi → lập tập active H109 → tính bridge và nhóm kỳ/center → so đầy đủ khóa/payload → thử replay và ảnh cũ → lập kết luận có phạm vi. Bộ đầu ra hoàn chỉnh gồm bảng active ở mục 7.1, năm nhóm ở 7.2, bridge ở mục 8 và phiếu sau.

Phiếu này **được điền từ oracle để làm mẫu sản phẩm kỳ vọng**, không phải log quan sát đích hay bằng chứng SAP đã chạy. Cột quan sát của một lần nghiệm thu thật chỉ được bổ sung khi có dữ liệu tương ứng; không sao chép giá trị kỳ vọng vào đó rồi tuyên bố PASS.

```text
Artifact: LAB-DELETE-REVERSAL-CORRECTION-01 / EXPECTED-ONLY
Source scope: LAB_SAP / client100 / VN10 / year2026
Keys: đủ tám trường mục 5.2; PLAN ledger='-'; JOURNAL ledger='0L'
Baseline: S100/H100; cut kỳ vọng H109
Changes/deliveries: 9/10; delivery trùng là E106 cùng ID/pos/payload
Active: 8 khóa; PLAN=3, JOURNAL=5
Eligible PLAN: 2 khóa; P30 còn active nhưng business_deleted=Y
Technical delete: P20 vắng active; dấu lab pos101 chặn ảnh cũ pos100
After-image: P10=460000000/B/2026-11; P40=55000000/A/2026-12
Reversal: J10=+300000000/2026-11 và J40=-300000000/2026-12/refJ10
Replacement: J50=+270000000/2026-12/refJ10, đúng một khóa
PLAN/VND: 2026-11=460000000; 2026-12=55000000; all=515000000
PLAN/VND by center: A=55000000; B=460000000
JOURNAL/VND: 2026-11=500000000; 2026-12=-30000000; all=470000000
JOURNAL/USD: 2026-11=1000
Bridge residual kỳ vọng: PLAN=0; JOURNAL/VND=0; JOURNAL/USD=0
Key/payload mismatches kỳ vọng: 0, sau kiểm đủ khóa và NULL
Replay kỳ vọng: giao lại E106 không đổi trạng thái; ảnh cũ không ghi đè
Oracle artifact: READY; có đủ bảng, bridge và điều kiện đối chiếu
Observed target / applied_pos / verified_pos: CHƯA CÓ BẰNG CHỨNG SAP
SAP runtime verdict: CHƯA THỰC HIỆN; không nghiệm thu tenant thật
```

Các tiêu chí nhận sản phẩm theo dạng Given–When–Then:

| Given — dữ kiện | When — phép kiểm trong fixture | Then — điều kiện chấp nhận |
|---|---|---|
| S100 và xóa chỉ có khóa P20 ở pos101 | Tính trạng thái và bridge sau xóa | P20 vắng active, PLAN giảm 120000000; không đoán amount xóa bằng 0 |
| P30 còn active, cờ nghiệp vụ chuyển Y | Tính chỉ tiêu kế hoạch | Loại 80000000 khỏi chỉ tiêu, không xóa bằng chứng dòng |
| J10 tháng 11 và J40/J50 tháng 12 | So khóa, dấu, kỳ và tham chiếu | Giữ cả ba khóa; VND hai kỳ cộng với J20 là 470000000 |
| P10 chuyển center bằng E107 | So toàn công ty và từng center | Tổng 515000000, A=55000000 và B=460000000 |
| E106 nhận lại hoặc ảnh H100/P20 tới trễ | Thử độc lập replay và hàng rào phiên bản lab | J50 không nhân đôi; P20 không sống lại |
| Chưa có mốc liên tục hoặc có cùng event ID khác payload | Đánh giá hồ sơ thay vì chỉ xem tổng | HOLD phần chưa chứng minh, giữ ngoại lệ và không nâng verified_pos |

Nếu mô phỏng cho kết quả khớp, chỉ ghi PASS cho phép tính và quy tắc của mô phỏng đó. Phiếu EXPECTED-ONLY tự nó không đủ để ghi PASS vận hành; muốn nghiệm thu thật phải có cột quan sát, nguồn đối chiếu cùng mốc và người xác nhận được phép.

## Bài thực hành

Bốn bài độc lập, chỉ dùng bảng tổng hợp hoặc tính toán trong bộ nhớ; không kết nối, chạy flow, xóa, đảo hay thay cấu hình SAP. Không cộng kết quả các biến thể vào ca chính.

### Bài 1. Lập bridge ở mốc trung gian

**Đầu vào:** S100 và chỉ E101, E102, E103 đã được áp, không có lỗ hổng đến H103. Chưa nhận E104 trở đi; giữ đúng nghĩa after-image và cờ nghiệp vụ của ca chính.

**Yêu cầu đầu ra:** Bảng ba tác động kế hoạch và tổng lũy kế; số khóa active toàn ca, PLAN active/đủ điều kiện; PLAN/VND, JOURNAL/VND và JOURNAL/USD. Chỉ rõ sự khác nhau giữa trạng thái P20 và P30.

### Bài 2. Chẩn đoán hai biến thể bù che bằng tổng

**Đầu vào:** Mỗi biến thể bắt đầu độc lập từ oracle H109. Ca A chỉ bỏ cập nhật center E107 nên P10 còn A; ca B chỉ loại đồng thời J10 và J40 khỏi tập chỉ tiêu JOURNAL, không đổi dữ liệu còn lại.

**Yêu cầu đầu ra:** Với A, báo tổng PLAN và chênh lệch của A/B so với oracle. Với B, tính JOURNAL/VND toàn kỳ và từng tháng, số khóa JOURNAL còn tham gia; giải thích tại sao tổng chung đúng nhưng cả hai biến thể vẫn không đạt.

### Bài 3. Thiết kế phục hồi không nhân đôi và không hồi sinh

**Đầu vào:** Trạng thái lab đã có J50 ở pos106, nhưng mốc áp dụng bền vững mới 105. Sau gián đoạn, bốn lần giao theo thứ tự là E106 cùng payload, E107, E108, E109. Thử riêng ảnh snapshot P20/pos100 đến sau dấu xóa pos101; ảnh snapshot này không được đếm là một delta nguồn mới.

**Yêu cầu đầu ra:** Lập bảng quyết định cho bốn lần giao và ảnh cũ; kết quả J50, P10, P40, P20 và các tổng cuối. Nêu bằng chứng cần có để nâng mốc xác nhận, không tự coi max(source_pos)=109 là đủ.

### Bài 4. Viết biên bản có ranh giới chứng minh

**Đầu vào:** Các bảng tính độc lập cho H109 khớp mọi nhóm ở mục 7; log tổng hợp có E101–E109 nhưng một bản E106 khác payload cũng mang cùng event ID. Chưa có run/object ID, snapshot nguồn thật hay mốc bao phủ được công nghệ SAP xác nhận. Đây là biến thể xung đột, không phải lần giao lại E106 lành tính của ca chính.

**Yêu cầu đầu ra:** Viết biên bản ngắn với phạm vi, baseline/cut dự kiến, số liệu oracle, ngoại lệ, kết luận cho mô phỏng và cho SAP runtime. Nêu điều kiện xử lý xung đột và ít nhất ba bằng chứng còn thiếu để nghiệm thu thật; không đề nghị thay hoặc xóa dữ liệu để ép PASS.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bridge PLAN: 700000000 − 120000000 = 580000000 sau E101; trừ 40000000 còn 540000000 sau E102; trừ 80000000 còn 460000000 sau E103. Có 5 khóa active: 2 PLAN và 3 JOURNAL; chỉ P10 là PLAN đủ điều kiện. PLAN/VND=460000000, JOURNAL/VND=500000000, JOURNAL/USD=1000. P20 đã bị xóa kỹ thuật khỏi active; P30 vẫn active, giữ 80000000 nhưng cờ Y loại nó khỏi chỉ tiêu. Nhầm hai tầng sẽ làm mất bằng chứng hoặc cộng sai tiền.

**Bài 2.** A: PLAN vẫn 515000000; center A quan sát 515000000 thay vì 55000000 nên cao 460000000; B quan sát 0 thay vì 460000000 nên thấp 460000000. B: JOURNAL còn J20/J30/J50, tức 3 khóa; VND tháng 11=200000000, tháng 12=270000000, gộp=470000000; USD vẫn 1000. Hai kỳ lệch lần lượt −300000000/+300000000 vì thiếu J10/J40. A sai chiều dù tổng khớp; B thiếu khóa và sai kỳ dù tổng khớp. Cả hai phải FAIL kiểm soát dữ liệu của fixture.

**Bài 3.** E106 cùng ID/payload được nhận diện là giao lại, J50 chỉ còn một khóa 270000000; E107 đặt P10 ở B/460000000; E108 rồi E109 đưa P40 từ 40000000 đến 55000000, không cộng hai ảnh. Ảnh P20/pos100 bị bỏ qua đối với trạng thái vì dấu xóa pos101 mới hơn; vẫn giữ bằng chứng nhận. Cuối cùng 8 khóa active, PLAN/VND=515000000, JOURNAL/VND=470000000, JOURNAL/USD=1000. Cần bằng chứng lưu trạng thái nhất quán, bao phủ liên tục theo phân vùng và đối chiếu khóa/payload/nhóm đến H109 trước verified_pos; kết quả fixture không xác nhận checkpoint thật của SAP.

**Bài 4.** Biên bản có thể ghi scope LAB_SAP/client100/VN10/year2026, baseline S100/H100, cut dự kiến H109; oracle 8 active, PLAN/VND=515000000, JOURNAL/VND=470000000, JOURNAL/USD=1000; ngoại lệ SAME_EVENT_ID_DIFFERENT_PAYLOAD tại E106. Kết luận: phép tính oracle khớp nhưng tính nhất quán sự kiện HOLD, không xác nhận áp dụng qua xung đột; SAP runtime CHƯA THỰC HIỆN. Giữ cả bằng chứng payload để người có thẩm quyền xác minh, không tự chọn theo received_at. Muốn nghiệm thu thật còn cần: hợp đồng/metadata nguồn và khả năng delta/xóa đã duyệt; run/object cùng bản triển khai được liên kết; snapshot nguồn và đích cùng mốc; bằng chứng bao phủ và đối chiếu quan sát; vai trò/người xác nhận phù hợp. Không có dữ liệu nào ở đây cho phép tự tạo các bằng chứng đó.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời trước khi mở đáp án; các biến thể ngoài ca chính phải được xét độc lập.

1. **số thuần đúng có đủ không?** Một người đề xuất loại cả J10 và J40 khỏi bảng để nhóm liên hệ chỉ còn J50. Tổng hai kỳ vẫn bằng `270000000 VND`. Cách này có đạt ca kiểm thử không?

2. **payload xóa không có số tiền** E101 chỉ chứa khóa P20. Một người nói không thể tính tác động nên bỏ qua xóa. Cần làm gì trong lab?

3. **hai dòng cùng số tiền có phải trùng không?** Ngoài ca chính, giả sử nguồn có J60 và J61 là hai chứng từ hợp lệ, mỗi chứng từ `270000000 VND`. Có được `DISTINCT signed_amount` để khử trùng không?

4. **ảnh sau hay delta lượng?** P40 đang `40000000`, rồi thông điệp có giá trị `55000000`. Khi nào kết quả là `55000000`, khi nào có thể là `95000000`?

5. **sửa chiều nhưng tổng không đổi** Đích giữ P10 ở A sau H109. PLAN/VND vẫn bằng `515000000`. Hãy tính sai lệch từng center so với oracle.

6. **thứ tự giao không phải thứ tự nguồn** E107 đến trước E102. Nếu có vị trí nguồn đáng tin như fixture, trạng thái cuối P10 là gì? Nếu không có, có được dùng received_at không?

7. **đảo khác kỳ và cờ đã đảo** Nếu bỏ J10 do `reversed_flag=Y` nhưng vẫn giữ J40, tổng JOURNAL/VND là bao nhiêu? Tại sao sai?

8. **checkpoint đã tới 109 nhưng thiếu E103** Lớp nhận báo vị trí lớn nhất là 109, nhưng chưa chứng minh E103 đã được nhận/áp. Có được đặt verified_pos=109 không?

<details>
<summary>Đáp án gợi ý cho 8 câu hỏi tự kiểm tra</summary>

**Câu 1.** không. Nó làm mất hai khóa hợp lệ và mất phân bổ `+300000000` ở tháng 11, `-300000000` ở tháng 12. Chỉ tiêu hai kỳ gộp tình cờ đúng không bù được thiếu dấu vết và sai kỳ. Có thể có một báo cáo chuyên biệt chỉ hiển thị trạng thái sau đảo, nhưng phải là sản phẩm khác với hợp đồng và nguồn đối chiếu riêng.

**Câu 2.** trạng thái trước của P20 đã có trong S100, giá trị `120000000 VND`. Xóa làm đóng góp của khóa về không nên bridge là `-120000000`. Nếu trạng thái trước thật sự không biết, có thể áp dấu xóa cho tập hiện hành theo hợp đồng nhưng chưa đủ bằng chứng để giải thích bridge; ghi ngoại lệ và tìm ảnh đối chiếu thích hợp, không tự đặt giá trị cũ bằng không.

**Câu 3.** không. Hai khóa nghiệp vụ khác nhau có thể cùng số tiền. Dedupe phải dựa trên danh tính sự kiện và hợp đồng khóa; số tiền không phải khóa. Đây là biến thể độc lập, không thêm J60/J61 vào tổng `470000000` của ca chính.

**Câu 4.** trong ca chính, hợp đồng nói after-image nên kết quả là `55000000`. Chỉ khi hợp đồng được xác minh là delta lượng `+55000000` thì phép cộng vào trạng thái cũ mới phù hợp. Không quyết định bằng tên trường amount hoặc nhìn một vài dòng dữ liệu.

**Câu 5.** A bị cao hơn `460000000`, B bị thấp hơn `460000000`. Tổng chênh hai center bằng không. Đây là lý do cần kiểm soát theo nhóm và so đầy đủ khóa, không chỉ một tổng toàn công ty.

**Câu 6.** với thứ tự lab, phiên bản 107 thắng 102 nên P10 ở B, amount `460000000`. Nếu không có thứ tự đáng tin hoặc recovery được hỗ trợ, thời điểm nhận chỉ mô tả đường truyền; cần bổ sung cơ chế thứ tự/đối chiếu và ghi chưa đủ bằng chứng, không tự tuyên bố đúng.

**Câu 7.** `200000000 - 300000000 + 270000000 = 170000000 VND`. Sai vì mất giá trị gốc ở tháng 11 mà vẫn giữ tác động đảo tháng 12. Đối với chỉ tiêu của bài, cờ đã đảo không làm J10 hết hiệu lực ghi nhận lịch sử.

**Câu 8.** không. Số lớn nhất không chứng minh khoảng liên tục không có lỗ hổng. Kế hoạch có thể cao thêm `80000000` nếu P30 chưa đổi cờ. Cần xác minh bao phủ và trạng thái theo đúng phân vùng/hợp đồng, rồi mới tiến mốc xác nhận.

</details>

## Checklist nghiệm thu

- [ ] Hợp đồng ghi rõ đối tượng, đầy đủ tám trường khóa lab, scope và loại space; không áp kết quả sang một CDS thật chưa kiểm.
- [ ] Phân biệt được xóa kỹ thuật, cờ nghiệp vụ, lưu trữ, đảo và after-image; không dùng chung một mã diễn giải cho mọi đường truyền.
- [ ] Baseline S100 khớp sáu khóa và ba tổng mở đầu; oracle không lấy từ chính đích đang kiểm.
- [ ] P20 vắng active sau E101, còn dấu phiên bản lab đủ chặn ảnh H100 đến trễ; không tự can thiệp dấu nội bộ SAP.
- [ ] P30 còn active nhưng không thuộc chỉ tiêu PLAN; báo riêng active count và eligible count.
- [ ] P10/P40 được thay ảnh đúng phiên bản; E107 được kiểm bằng center, không chỉ tổng toàn công ty.
- [ ] J10/J40/J50 giữ đúng khóa, dấu, kỳ và tham chiếu; không đổi dấu J40 lần hai hoặc loại gốc do reversed_flag.
- [ ] Tám khóa active, năm nhóm kỳ/currency và bridge khớp oracle; không trộn PLAN/JOURNAL hoặc USD/VND.
- [ ] So sánh hai phía phủ thiếu/thừa khóa và payload; có cổng phát hiện khóa/thuộc tính NULL thay vì để SQL UNKNOWN che lỗi.
- [ ] Replay E106 không tạo tác động mới; cùng ID khác payload là ngoại lệ; ảnh cũ không ghi đè phiên bản mới.
- [ ] verified_pos chỉ dựa trên bao phủ liên tục và đối chiếu, không dựa riêng vị trí lớn nhất, timestamp hay trạng thái xanh.
- [ ] Phiếu phân biệt EXPECTED-ONLY, mô phỏng và SAP runtime; chỉ chia sẻ bằng chứng cần thiết, không có bí mật, dữ liệu cá nhân hoặc tuyên bố đã chạy SAP.

## 13. Ghi nhớ khi mang kết quả sang một đối tượng SAP thật

Đừng bắt đầu bằng câu hỏi “mã xóa là D hay X?”. Hãy bắt đầu bằng câu hỏi “đối tượng này thay đổi thế nào, đường truyền thể hiện thay đổi ấy ra sao, chỉ tiêu nào phải giữ hoặc bỏ đóng góp?”.

Một bộ kiểm thử tốt nối được năm bằng chứng:

```text
Thay đổi nguồn có danh tính và phạm vi
              -> diễn giải đúng thao tác và ảnh
              -> trạng thái hiện hành đúng theo khóa
              -> chỉ tiêu đúng theo dấu, currency, kỳ và chiều
              -> chạy lại vẫn đúng, có mốc và dấu vết đối chiếu
```

Xóa không nhất thiết làm mọi bản sao vật lý biến mất. Đảo không có nghĩa xóa chứng từ gốc. After-image không phải khoản tăng thêm. Khi ba điều đó được đưa vào hợp đồng, fixture, bridge và kiểm thử replay, việc nghiệm thu luồng nạp mới có cơ sở kiểm chứng thay vì chỉ dựa vào một trạng thái chạy xanh.

## Tài liệu tham khảo

Các nguồn sau được đối chiếu ngày 17/12/2026 để xác minh hành vi nền tảng và giới hạn sản phẩm, không cung cấp số liệu của fixture tổng hợp. Nguồn về đảo là SAP S/4HANA 2023, không phải cam kết cho mọi phân hệ hay release:

1. [Select Source and Target Connections for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md): phân biệt kiểu tải và tổ hợp hỗ trợ nguồn/đích.
2. [SAP S/4HANA and Other ABAP Sources for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-s-4hana-and-other-abap-sources-for-replication-flows-3f70579.md): điều kiện và loại đối tượng nguồn ABAP.
3. [Capturing Delta Changes in Your Local Table](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/capturing-delta-changes-in-your-local-table-154bdff.md): tập hiện hành, dấu thay đổi và giới hạn lớp nội bộ.
4. [Apache Kafka Targets for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/apache-kafka-targets-for-replication-flows-6df55db.md): ví dụ cụ thể về các hình thức thông điệp theo nguồn và đích.
5. [Document Reversal, SAP S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/a580d1538cdf4608e10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2023.latest): chứng từ đảo, negative postings và ràng buộc kỳ ghi sổ.
6. [Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md): phân biệt các thao tác vòng đời run và trạng thái phục hồi.

Khi áp dụng, mở lại tài liệu cho phiên bản, connection, loại đối tượng và loại space thực tế. Bài này cung cấp thiết kế và kết quả kỳ vọng của lab; chưa phải xác nhận tích hợp hay nghiệp vụ trên SAP thật.
