# Tạo fact từ nguồn đã đối soát và giữ khóa truy vết

> **Trọng tâm bài học:** Tạo fact từ nguồn đã đối soát là bảo toàn đúng từng dòng của ảnh nguồn được chấp nhận, không chỉ sao chép một tổng tiền hoặc gắn nhãn Fact. **Nguyên tắc cốt lõi:** Chốt manifest, grain và mapping rồi kiểm riêng dữ liệu nghiệp vụ, đơn vị và truy vết; certificate ID khớp hay oracle đạt không thay thế bằng chứng runtime và quyền tiêu thụ.

## Mục tiêu học tập

- Viết hợp đồng nguồn và grain đủ phạm vi, snapshot, audience và bảy thành phần khóa.
- Thiết kế mapping 22 cột, giữ dấu tiền, currency, liên kết đảo và provenance đúng vai trò.
- Tính và đối chiếu 12 khóa, năm nhóm kiểm soát và quy đổi minor/main unit từ dữ kiện độc lập.
- Kiểm chứng thiếu/thừa/lặp khóa, payload bù tổng, mất dòng 0 và lỗi audit bằng các ca tách biệt.
- Phân biệt dựng lại cùng ảnh với append replay, tách attempt khỏi danh tính nghiệp vụ current.
- Lập phiếu PASS/HOLD có owner, điều kiện kiểm lại và giới hạn chưa kiểm SQL/SAP runtime.

## 1. Nguồn đã đối soát chưa tự trở thành fact đúng

Trong chương **Mô hình Datasphere** của module **SAP_DATA_ANALYTICS**, bài này nối hai công việc: nhận một tập chứng từ có bằng chứng đối soát và thiết kế fact giữ nguyên ý nghĩa của tập đó. Đầu ra cần hỗ trợ báo cáo, đồng thời cho phép đi từ một dòng fact về đúng dòng nguồn, ảnh dữ liệu và quy tắc đã tạo ra nó.

Phạm vi của module là xây dựng và kiểm chứng báo cáo, kế hoạch và sản phẩm dữ liệu từ chứng từ SAP, qua CDS, Datasphere, BW/4HANA, SAP Business Data Cloud và SAP Analytics Cloud. Bài này chỉ xử lý lớp fact trong Datasphere. Không dựng lại pipeline trích xuất, không hướng dẫn kế toán tổng quát và chưa thiết kế toàn bộ analytic model.

Một nguồn có biên bản đạt vẫn có thể bị làm sai ở bước tạo fact:

- Chọn nhầm một view có cùng tên nhưng đang phục vụ ảnh dữ liệu khác.
- Bỏ client hoặc company khỏi khóa vì trong mẫu nhỏ các giá trị có vẻ không đổi.
- Đổi dấu lần nữa cho số tiền nguồn vốn đã có dấu.
- Dùng `DISTINCT` sau một join nhân dòng và làm mất hai chứng từ hợp lệ giống tiền.
- Loại dòng bằng 0 vì cho rằng nó không ảnh hưởng báo cáo.
- Gắn mã chứng nhận cũ như một hằng số vào dữ liệu mới chưa được đối soát.
- Giữ đúng tiền nhưng mất liên kết tới nguồn, khiến việc giải thích sai lệch sau này không thể tái lập.

Vì vậy, mục tiêu không phải chỉ đổi nhãn đối tượng thành Fact. Cần giữ được chuỗi:

**ảnh nguồn được chấp nhận → hợp đồng dòng fact → mapping → đối chiếu độc lập → hồ sơ bàn giao có giới hạn**.

**Ranh giới thực hành:** Mọi hệ thống, chứng từ, tên object, số tiền, mã chứng nhận và mã lượt xử lý trong bài đều tổng hợp. JavaScript chỉ dùng mảng và Map trong bộ nhớ, không có kết nối mạng, không đọc bảng SAP, không tạo hay triển khai object. SQL là bản thiết kế phép đọc, chưa chạy trên HANA. Không có thao tác ghi/xóa dữ liệu thật, không thu thập credential và không mở quyền để hoàn thành bài.

### Sơ đồ chuỗi bằng chứng

```mermaid
flowchart TD
    A["Chốt manifest ảnh nguồn và audience"] --> B{"Bằng chứng nguồn đủ và còn hiệu lực?"}
    B -- Chưa --> H["HOLD nguồn và ghi phần chưa xác minh"]
    B -- Có --> C["Giữ grain và đủ bảy thành phần khóa"]
    C --> D["Projection 22 cột theo mapping đã chốt"]
    D --> E["Đối chiếu khóa payload dấu và từng currency"]
    E --> F{"Business và unit cùng đạt?"}
    F -- Chưa --> I["HOLD fact và giữ phản ví dụ cụ thể"]
    F -- Đạt --> G["Kiểm snapshot rowRef rule batch và attempt"]
    G --> J{"Trace liên kết đúng từng dòng?"}
    J -- Chưa --> K["HOLD truy vết dù tiền khớp"]
    J -- Có --> L["Ghi PASS riêng cho fixture và phạm vi đã kiểm"]
    L --> M["Giữ cổng runtime và consumer tới khi đủ bằng chứng"]
    H --> M
    I --> M
    K --> M
```

Sơ đồ mô tả thứ tự quyết định của hồ sơ lab, không kích hoạt SAP. Không bù một cổng chưa đạt bằng cách đổi nhãn metadata hoặc bỏ dòng gây sai lệch.

### 1.1 Hiểu đúng nhãn Fact trong SAP Datasphere

SAP dùng **Semantic Usage = Fact** cho entity chứa số đo phân tích; có thể đặt ngữ nghĩa này tại table hoặc output của view. Fact có thể liên kết đến dimension. Đây là thông tin mô hình, không phải chứng nhận tính đúng của dữ liệu. [SAP: Create a Fact to Contain Measurable Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-fact-to-contain-measurable-data-30089bd.md)

Trong tình huống bên dưới, chọn một **SQL view fact ở standard space/HANA**, lấy đúng một nguồn đã đối soát. Lựa chọn này giúp trình bày rõ projection và không phát sinh chiến lược ghi bảng. Nó không có nghĩa mọi fact phải là SQL view, cũng không có nghĩa view tự cung cấp lịch sử bất biến.

Nếu cần bảng đích vật lý, phải bổ sung hợp đồng ghi, replay, khóa vắng nguồn, phục hồi và công bố. Các kết quả của một projection trong bài không đủ chứng minh các hành vi đó. Không lấy thiết kế view làm cớ để dùng tùy chọn nạp trên một bảng thật.

### 1.2 Ba kết luận cần giữ riêng

| Cổng | Câu hỏi | Bằng chứng trong tình huống |
|---|---|---|
| Nguồn | Đúng tập được đối soát, tại đúng cut và audience không? | Manifest C17 và tập 12 dòng nguồn |
| Fact | Mapping có bảo toàn grain, khóa, payload, tiền tệ và truy vết không? | Expected độc lập, oracle và các ca âm |
| Vận hành/tiêu thụ | Định nghĩa được duyệt, runtime và đường dùng thực tế đã được kiểm chưa? | Chưa có trong bài; ghi NOT_EXECUTED/HOLD |

PASS cổng nguồn không bỏ qua cổng fact. PASS oracle không tự mở cổng vận hành. Một người dùng chỉ được xem một phần company cũng không thể lấy count ít hơn để kết luận mất dữ liệu mà chưa so lại audience.

## 2. Nhận nguồn bằng manifest thay vì chỉ bằng tên object

### 2.1 Hợp đồng của tình huống F05

Nhóm tài chính nhận một tập dòng nhật ký tổng hợp để xây dựng lớp chi tiết cho báo cáo tháng 11. Tên object chỉ là nơi tìm; manifest mới mô tả tập nào cần dùng và giới hạn kết luận.

| Thuộc tính | Giá trị hợp đồng của lab |
|---|---|
| Mã sản phẩm | `LAB_FACT_F05` |
| Nguồn logic | `SYN_RECONCILED_JOURNAL_C17` |
| Đối tượng nghiệp vụ | `SYN_JOURNAL_ITEM`, không phải CDS chuẩn SAP |
| Ảnh nguồn | `SYN_JOURNAL_202611_C17` |
| Cutoff nguồn | `2026-12-01T02:00:00Z` |
| Mã hồ sơ đối soát | `SYN_CERT_F05_C17` |
| Quy tắc đối soát upstream | `SYN_RECON_3` |
| Audience đối chiếu | `TRAIN_AUDIT_ALLOWED`, có đủ các namespace của fixture |
| Phạm vi | Ledger `0L`, năm `2026`, ngày ghi sổ từ `2026-11-01` đến trước `2026-12-01`, hai company `0010` và `A100` |
| Grain nguồn/fact | Một dòng nhật ký theo đủ bảy thành phần khóa, tại ảnh C17 |
| Trạng thái dữ liệu nguồn | 12 dòng hợp lệ trong manifest, không còn quarantine chặn của tập này |
| Tiền tệ/đơn vị | VND minor có scale 0; USD minor có scale 2; không quy đổi currency |
| Dấu tiền | `signedMinor` đã có dấu theo hợp đồng nguồn, phải giữ nguyên |
| Quy tắc fact | `FACT_F05_V1` |
| Batch logic | `B_F05_C17` |
| Attempt tổng hợp đầu tiên | `A01_LAB`; không phải native SAP run ID |

Mã `SYN_CERT_F05_C17` là tham chiếu hồ sơ của bài, không phải một trường chứng nhận mặc định của SAP. Trong dự án thật phải có cơ chế quản lý, chủ xác nhận, quyền đọc và bằng chứng chống thay đổi phù hợp. Một chuỗi ký tự mang tên certificate không tự xác thực dữ liệu.

Nguồn đã đối soát ở đây là **một lát được định nghĩa**, không phải toàn bộ sổ cái. Tổng signedMinor khác 0 không chứng minh chứng từ hạch toán sai, vì fixture không chứa trọn bộ bút toán cân đối. Cũng không được đổi tên tổng này thành lợi nhuận hay doanh thu thuần nếu chưa có hợp đồng chỉ tiêu.

### 2.2 Những câu hỏi cần trả lời trước khi làm mapping

Người phụ trách fact cần nhận đủ các thông tin sau, trong phạm vi quyền được giao:

1. Ai đã xác nhận tập nguồn, và xác nhận đó bao phủ những nguồn, client, ledger, company và kỳ nào?
2. Tập nguồn có thể đọc lại tại cùng ảnh không? Nếu không, dùng bằng chứng nào để ràng buộc lần đọc với hồ sơ?
3. Số dòng là số dòng vật lý, số khóa nghiệp vụ hay số dòng sau loại lỗi?
4. Khóa, dấu, đơn vị và các giá trị NULL được định nghĩa thế nào?
5. Có loại chứng từ nào bị loại có chủ đích không? Danh sách loại có thuộc hồ sơ đối soát không?
6. Có cờ hay tham chiếu đảo nào phải giữ nhưng không dùng để loại gốc không?
7. Người kiểm tra và consumer sẽ đọc cùng phạm vi quyền hay phải có expected riêng theo audience?
8. Cần giữ những thông tin nào để truy lại một dòng sau khi nguồn thay đổi?

Nếu chỉ có một ảnh màn hình ghi “12 dòng, PASS” mà thiếu phạm vi và cut, ghi **chưa đủ bằng chứng**. Không tự tạo một cutoff bằng thời gian chạy view, không sửa số kỳ cho khớp báo cáo và không gắn nhãn C17 lên kết quả mới.

### 2.3 Bằng chứng nào không thay thế manifest?

- Tên bảng có hậu tố `_C17` không bảo đảm nội dung chưa đổi.
- Cột `sourceSnapshotId` khớp không bảo đảm payload thuộc ảnh đó nếu cột đã được điền sai.
- Một checksum hỗ trợ phát hiện đổi byte chỉ hữu ích khi biết nó ràng buộc dữ liệu nào, cách chuẩn hóa nào và do ai xác nhận.
- Status thành công của luồng không mô tả đầy đủ khóa, tính cộng được hoặc trạng thái quality.
- Thời gian refresh gần nhất không tự trở thành thời điểm nguồn đã được bao phủ.

Trong lab, bảng nguồn, bảng expected và manifest được cung cấp đầy đủ nên có thể kiểm từng dòng. Ngoài lab, phải thiết kế bằng chứng tương ứng, không tuyên bố rằng việc viết hằng số manifest vào fact đã giải quyết tính xác thực.

## 3. Chốt grain, khóa và hợp đồng truy vết

### 3.1 Câu phát biểu grain

> Mỗi dòng của fact biểu diễn đúng một dòng nhật ký của `SYN_JOURNAL_ITEM`, theo tổ hợp SourceSystem, SourceClient, Ledger, CompanyCode, FiscalYear, JournalEntry, JournalEntryItem, thuộc đúng ảnh nguồn C17.

Bảy thành phần này là **khóa của hợp đồng lab**, không phải khẳng định khóa của mọi CDS hay bảng tài chính SAP. Với nguồn thật phải đối chiếu metadata và ngữ nghĩa nguồn, kể cả phân biệt ledger view, currency role hoặc các trục bổ sung nếu nguồn có chúng.

Ảnh C17 được chọn ở cấp sản phẩm current trong bài. Nếu gom nhiều snapshot vào cùng một kho lịch sử thì grain đổi thành “dòng nhật ký tại snapshot”; cần khóa có snapshot ở lớp lịch sử. Không thêm attempt vào khóa fact current để hợp thức hóa hai bản của cùng dòng.

SAP cho phép fact không khai báo key attribute; nếu khai báo thì tổ hợp key phải duy nhất và không NULL. Hợp đồng đối soát của bài vẫn bắt buộc bảy trường để kiểm định danh, bất kể editor có buộc chọn key hay không. [SAP: Set Key Columns to Uniquely Identify Records](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/set-key-columns-to-uniquely-identify-records-d9ef2c9.md)

### 3.2 Ba loại định danh không được thay thế nhau

| Loại | Ví dụ | Dùng để làm gì? | Không được dùng thay cho |
|---|---|---|---|
| Khóa nghiệp vụ nguồn | `S4A/100/0L/0010/2026/000100/001` | Xác định dòng nhật ký trong namespace nguồn | Tên khách hàng, số tiền hoặc vị trí hiển thị |
| Tham chiếu dòng trong ảnh | `R01` gắn với snapshot C17 | Tìm đúng dòng bằng chứng của ảnh đã xác nhận | Khóa bất biến xuyên mọi ảnh nếu hợp đồng không bảo đảm |
| Định danh xử lý | Batch `B_F05_C17`, attempt `A01_LAB` | Nối kết quả với lần xây dựng/kiểm tra | Danh tính giao dịch nghiệp vụ current |

`R01` không phải số thứ tự sau `ORDER BY` được dựng tùy ý mỗi lần đọc. Trong fixture nó là một nhãn dòng ổn định trong manifest. Nếu triển khai thực dùng vị trí file, phải giữ định danh file/phiên bản và cách đánh số; nếu nguồn không có row reference ổn định thì dùng khóa nguồn cùng snapshot, không bịa một row number rồi coi là provenance gốc.

Với khóa ghép, không nối chuỗi không có quy tắc. `AB` + `C` và `A` + `BC` có thể tạo cùng chuỗi `ABC`. Oracle dùng JSON của tuple chuỗi đầy đủ để minh họa tránh nhập nhằng. Đó không phải thuật toán surrogate key mặc định của Datasphere.

### 3.3 Khóa kỹ thuật phụ trợ không xóa nghĩa khóa nguồn

Có thể có nhu cầu dùng surrogate ID trong mô hình vật lý. Khi đó vẫn phải giữ ánh xạ một-một có thể kiểm giữa surrogate và tuple nguồn, namespace và phiên bản quy tắc. Một hash không làm cho khóa thiếu company trở thành đủ. Một hash trùng phải có cách xử lý; không xem xác suất thấp là lý do bỏ kiểm soát.

Bài này giữ các cột khóa tách biệt, không tạo surrogate. Các mã có số 0 đầu vẫn là chuỗi: company `0010`, document `000100`, item `001`. Cast sang số rồi thêm lại số 0 khi trình bày không khôi phục định danh đã bị va chạm.

### 3.4 Truy vết phải có cả dữ liệu và quy tắc

Một dòng fact cần nối được với:

- Khóa nguồn đầy đủ và payload nguồn cần thiết để giải thích số đo.
- Snapshot/cut đã được chấp nhận, hồ sơ đối soát liên quan và source revision nếu hợp đồng có.
- Quy tắc mapping của fact, bao gồm đơn vị và ngữ nghĩa dấu.
- Batch logic và attempt quan sát; attempt lỗi không bị xóa khỏi lịch sử bằng chứng.
- Định nghĩa object thực sự được kiểm, cùng giới hạn audience và runtime.

Bảng current có thể chỉ giữ một bản đang phục vụ. Hồ sơ lần kiểm tra phải giữ được vì sao một bản được chấp nhận, không chỉ thời gian cập nhật gần nhất. Không lưu credential, chuỗi kết nối, token hoặc bản sao dữ liệu cá nhân trong các cột audit để đạt “đủ trace”.

## 4. Fixture nguồn: 12 dòng đã đối soát

### 4.1 Dữ liệu đầy đủ

Mọi dòng thuộc ledger `0L`, fiscal year `2026`, snapshot `SYN_JOURNAL_202611_C17`, certificate `SYN_CERT_F05_C17`, source revision `1`. Các cột đó vẫn được giữ trong mô hình và mã, không bị bỏ vì trong bảng ví dụ chúng lặp.

`signedMinor` là số nguyên đã có dấu. Scale của VND là 0, của USD là 2 theo hợp đồng lab. `reversalOf` là nhãn dòng nguồn trong cùng manifest, chỉ có R10 tham chiếu R04; khóa nguồn đầy đủ tương ứng phải được giữ ở output.

| RowRef | System | Client | Company | Document | Item | PostingDate | GLAccount | CostCenter | Currency | signedMinor | Reversed | reversalOf |
|---|---|---|---|---|---|---|---|---|---|---:|---|---|
| R01 | S4A | 100 | 0010 | 000100 | 001 | 2026-11-04 | 400000 | C10 | VND | 1200000 | N | NULL |
| R02 | S4A | 100 | 0010 | 000100 | 002 | 2026-11-04 | 400100 | C10 | VND | -200000 | N | NULL |
| R03 | S4A | 100 | 0010 | 000101 | 001 | 2026-11-05 | 400000 | C20 | VND | 0 | N | NULL |
| R04 | S4A | 100 | 0010 | 000102 | 001 | 2026-11-06 | 400000 | C20 | VND | 300000 | Y | NULL |
| R05 | S4A | 100 | 0010 | 000103 | 001 | 2026-11-07 | 400000 | C10 | USD | 12345 | N | NULL |
| R06 | S4A | 100 | 0010 | 000104 | 001 | 2026-11-08 | 400100 | C10 | USD | -345 | N | NULL |
| R07 | S4A | 100 | A100 | 000100 | 001 | 2026-11-04 | 400000 | C10 | VND | 500000 | N | NULL |
| R08 | S4B | 100 | 0010 | 000100 | 001 | 2026-11-04 | 400000 | C10 | VND | 700000 | N | NULL |
| R09 | S4A | 200 | 0010 | 000100 | 001 | 2026-11-04 | 400000 | C10 | VND | 900000 | N | NULL |
| R10 | S4A | 100 | 0010 | 000105 | 001 | 2026-11-15 | 400000 | C20 | VND | -300000 | N | R04 |
| R11 | S4A | 100 | 0010 | 000106 | 001 | 2026-11-16 | 400000 | C20 | USD | 1000 | N | NULL |
| R12 | S4A | 100 | 0010 | 000107 | 001 | 2026-11-17 | 400000 | C20 | USD | 1000 | N | NULL |

Các dòng được cố ý chọn để lộ những lỗi thường bị tổng tiền che:

- R01 và R02 cùng header nhưng khác item; không chọn document làm khóa dòng.
- R01, R07, R08, R09 có cùng document/item nhưng khác company, system hoặc client.
- R03 bằng 0 vẫn phải tồn tại và truy lại được.
- R04 được đánh dấu đã đảo nhưng vẫn là một dòng nguồn; R10 là dòng đảo riêng, có khóa riêng. Hợp đồng của tập này yêu cầu giữ cả hai.
- R11 và R12 có ngày khác nhau, cùng account/center/currency và cùng số tiền, nhưng là hai dòng nghiệp vụ hợp lệ.

Không ngoại suy rằng mọi nguồn SAP biểu diễn đảo bằng cùng các field này. Trong nguồn thật phải đọc hợp đồng nguồn; bài không thực hiện posting, reversal hay thay cấu hình kế toán.

### 4.2 Expected số học trước khi làm fact

| Namespace / currency | Nhãn dòng | Số dòng | signedMinor kỳ vọng |
|---|---|---:|---:|
| S4A/100/0L/0010/2026, VND | R01, R02, R03, R04, R10 | 5 | 1000000 |
| S4A/100/0L/0010/2026, USD | R05, R06, R11, R12 | 4 | 14000 |
| S4A/100/0L/A100/2026, VND | R07 | 1 | 500000 |
| S4B/100/0L/0010/2026, VND | R08 | 1 | 700000 |
| S4A/200/0L/0010/2026, VND | R09 | 1 | 900000 |

Tính độc lập:

- VND: `1200000 - 200000 + 0 + 300000 + 500000 + 700000 + 900000 - 300000 = 3100000`.
- USD minor: `12345 - 345 + 1000 + 1000 = 14000`, tương ứng `140.00 USD`.
- Có 12 dòng vật lý và 12 khóa đủ bảy thành phần.
- Có 9 dòng trong namespace S4A/100/0L/0010/2026, không phải toàn bộ tập 12 dòng.
- Nếu rút khóa thành document/item, chỉ còn 9 tổ hợp phân biệt vì R01/R07/R08/R09 bị gộp vào một tổ hợp.

Không cộng 3100000 và 14000 thành “tổng tiền” chung. Nếu chỉ kiểm VND hoặc chỉ một company, phải ghi rõ cổng chưa bao phủ phần còn lại.

## 5. Mapping từ nguồn đã chấp nhận đến fact

### 5.1 Tách identity, measure, ngữ cảnh và audit

Mô hình đích tên tổng hợp `F_SYN_JOURNAL_ITEM`. Mapping sau là hợp đồng của bài, không phải file CSN được nhập hay object đã deploy.

| Nhóm cột fact | Nguồn/biểu thức | Kiểu/ý nghĩa | Cổng kiểm |
|---|---|---|---|
| SourceSystem, SourceClient | system, client | Chuỗi namespace | Không NULL/rỗng, không đổi chữ/số |
| Ledger, CompanyCode | ledger, company | Chuỗi; giữ `0L`, `0010` | Đúng scope và đủ key |
| FiscalYear | fiscalYear | Chuỗi năm theo nguồn | Không lấy từ thời gian nạp |
| JournalEntry, JournalEntryItem | document, item | Chuỗi có số 0 đầu | Không cast sang số |
| PostingDate | postingDate | Ngày nghiệp vụ nguồn | Thuộc lát đã đối soát, giữ nguyên |
| GLAccount, CostCenter | account, center | Thuộc tính/khóa chiều dự kiến | Đối chiếu payload, chưa join thêm dimension |
| CurrencyDoc | currency | Attribute currency | Không thay bằng currency mặc định |
| AmountDocMinor | signedMinor | Giá trị kiểm soát kỹ thuật, số nguyên | Chính xác và giữ dấu; không nhầm đơn vị |
| AmountDoc | VND: minor; USD: minor/100 | Giá trị monetary theo đơn vị chính | R05 phải là `123.45`, không phải `12345.00` |
| ReversedFlag | reversed | Cờ nguồn lab | Không dùng để tự loại R04 |
| ReversalSourceKey | Khóa đầy đủ dòng được reversalOf tham chiếu | Attribute truy vết, có thể NULL | R10 trỏ về đủ khóa R04 |
| SourceSnapshotId, SourceCertificateId | Metadata nguồn/manifest đã ràng buộc | Danh tính ảnh và hồ sơ | Không điền lại bằng tên file hoặc giờ chạy |
| SourceRowRef, SourceRevision | rowRef, revision | Liên kết dòng trong ảnh | RowRef khớp khóa nguồn; revision đúng ảnh |
| FactRuleId | `FACT_F05_V1` | Phiên bản mapping lab | Không ghi phiên bản chưa dùng |
| LogicalBatchId | `B_F05_C17` | Đợt xử lý logic C17 | Không thay PK nghiệp vụ |
| BuildAttemptRef | `A01_LAB` | Nhãn attempt tổng hợp của phép dựng | Không giả làm native run ID SAP |

Có 22 cột fact trong mô hình kiểm chứng: 7 key, 8 payload và 7 cột audit. `ReversalSourceKey` thuộc payload vì nó giải thích quan hệ nghiệp vụ nguồn. Nhãn rowRef chỉ thuộc audit; thay rowRef không được coi là một giao dịch mới.

### 5.2 Đơn vị số đo phải khớp ngữ nghĩa

Trong mô hình tiêu thụ dự kiến, dùng **AmountDoc** làm measure, kiểu Amount with Currency và tham chiếu **CurrencyDoc** có semantic type Currency Code. AmountDocMinor phục vụ kiểm soát kỹ thuật; không coi 12345 minor là 12345 USD. [SAP: Specify Measures to Analyze](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-measures-to-analyze-33f7f29.md)

Quy tắc tổng ở đây là cộng các amount có cùng currency, cùng vai trò tiền tệ, cùng lát và cùng grain. Các cột mã, năm và revision không tự trở thành measure chỉ vì chứa chữ số. Bài không chuyển đổi tiền tệ và không đổi scale theo cách hiển thị locale.

Việc giữ đồng thời AmountDocMinor và AmountDoc là lựa chọn giáo học để kiểm sai đơn vị. Nếu thiết kế thật không cần giữ hai dạng, vẫn phải có phép kiểm độc lập cho scale; không được bỏ kiểm chỉ vì chỉ còn một cột hiển thị.

### 5.3 Không làm enrichment trước khi bảo toàn fact

Phiên bản F05_V1 chưa join dimension. GLAccount và CostCenter được giữ như mã nguồn. Tạo association hoặc bước làm giàu sau này phải chứng minh target key đầy đủ, uniqueness và chính sách thiếu tham chiếu. Attribute chứa khóa chiều là một phần mô hình fact, không phải bằng chứng dimension đã đúng. [SAP: Specify Attributes as Keys, Units, and Other Characteristics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-attributes-as-keys-units-and-other-characteristics-cedc59c.md)

Nếu một join làm R03 không tìm được master và biến mất, đó là lỗi của hợp đồng bảo toàn chi tiết dù tổng tiền không đổi. Nếu master có hai dòng và nhân R01, không sửa bằng `SUM(DISTINCT AmountDoc)`; hai giao dịch hợp lệ có cùng tiền sẽ bị mất ý nghĩa.

### 5.4 Đọc thiết kế trong Data Builder như một kế hoạch

Với môi trường học tập được cấp quyền, một kế hoạch tạo fact có thể gồm:

1. Xác định source object đúng scope và phiên bản; liên kết hồ sơ nguồn trước khi chọn cột.
2. Thiết kế projection đủ 22 cột theo mapping, không thêm join hoặc filter nghiệp vụ ngoài hồ sơ.
3. Ở output, dự kiến đặt Semantic Usage là Fact; phân loại measure và attribute.
4. Chọn bảy key attribute theo hợp đồng; kiểm dữ liệu chứ không chỉ đánh dấu UI.
5. Đọc lại biểu thức đơn vị, dấu, giá trị NULL và audit ở từng cột.
6. Lập bộ expected độc lập và các phép đọc kiểm theo toàn scope được phép.
7. Chỉ sau đủ bằng chứng và phê duyệt phạm vi mới xem xét bước vận hành thật.

Đây là runbook thiết kế, không phải chỉ thị deploy trong bài. Save và Deploy là hai ranh giới: lưu định nghĩa design-time không đồng nghĩa đã thay runtime; một preview cũng không thay bằng chứng của phiên bản tiêu thụ đang dùng. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

## 6. Phác thảo SQL chỉ đọc và các cổng đối chiếu

### 6.1 Projection mẫu

Tên nguồn/cột dưới đây chỉ thuộc lab. Đoạn này minh họa phần thân SELECT, không phải script tạo view, không có DDL/DML và chưa được chạy trên HANA. Khi chuyển thành SQL thực tế, phải xác nhận kiểu dữ liệu, precision, cú pháp editor và phạm vi nguồn.

```sql
SELECT
    "SYSTEM_ID"          AS "SourceSystem",
    "CLIENT_ID"          AS "SourceClient",
    "LEDGER_ID"          AS "Ledger",
    "COMPANY_CODE"       AS "CompanyCode",
    "FISCAL_YEAR"        AS "FiscalYear",
    "DOCUMENT_ID"        AS "JournalEntry",
    "ITEM_ID"            AS "JournalEntryItem",
    "POSTING_DATE"       AS "PostingDate",
    "ACCOUNT_ID"         AS "GLAccount",
    "CENTER_ID"          AS "CostCenter",
    "CURRENCY_CODE"      AS "CurrencyDoc",
    "SIGNED_MINOR"       AS "AmountDocMinor",
    CASE
      WHEN "CURRENCY_CODE" = 'VND'
        THEN CAST("SIGNED_MINOR" AS DECIMAL(23,2))
      WHEN "CURRENCY_CODE" = 'USD'
        THEN CAST("SIGNED_MINOR" AS DECIMAL(23,2)) / 100
      ELSE NULL
    END                  AS "AmountDoc",
    "REVERSED_FLAG"      AS "ReversedFlag",
    "REVERSAL_SOURCE_KEY" AS "ReversalSourceKey",
    "SOURCE_SNAPSHOT_ID" AS "SourceSnapshotId",
    "SOURCE_CERT_ID"     AS "SourceCertificateId",
    "SOURCE_ROW_REF"     AS "SourceRowRef",
    "SOURCE_REVISION"    AS "SourceRevision",
    'FACT_F05_V1'         AS "FactRuleId",
    'B_F05_C17'           AS "LogicalBatchId",
    'A01_LAB'             AS "BuildAttemptRef"
FROM "SYN_RECONCILED_JOURNAL_C17"
```

Nhánh ELSE NULL cố ý không đoán một scale cho currency lạ. Với hợp đồng C17, currency lạ phải bị cổng đầu vào giữ lại và không được chứng nhận fact. Không thêm `WHERE AmountDoc IS NOT NULL` để âm thầm xóa dòng vi phạm.

Ba hằng số cuối chỉ là nhãn kế hoạch lab. Chúng không xác thực certificate nguồn, không thay native run ID và không chứng minh execution nào đã xảy ra. `REVERSAL_SOURCE_KEY` được cung cấp theo hợp đồng source chuẩn hóa của lab; nếu nguồn thật chỉ có tham chiếu thành phần, phải mapping đầy đủ theo namespace chứ không nối tùy ý.

Không có WHERE mới trong SELECT vì source object ở đây đã là **đúng tập C17**. Nếu triển khai thật chọn một nguồn rộng hơn, bộ lọc phải được đưa vào hợp đồng đối soát rồi expected đổi theo. Không chọn tùy tiện company `0010` chỉ vì đó là công ty người xây dựng thường xem.

### 6.2 Kiểm uniqueness trên toàn khóa

```sql
SELECT
    "SourceSystem", "SourceClient", "Ledger", "CompanyCode",
    "FiscalYear", "JournalEntry", "JournalEntryItem",
    COUNT(*) AS "PhysicalRows"
FROM "F_SYN_JOURNAL_ITEM"
GROUP BY
    "SourceSystem", "SourceClient", "Ledger", "CompanyCode",
    "FiscalYear", "JournalEntry", "JournalEntryItem"
HAVING COUNT(*) <> 1
```

Kết quả kỳ vọng không có dòng. Phải kiểm NULL/rỗng ở từng trường khóa riêng, không chờ GROUP BY chữa khóa thiếu. Một nhóm có NULL vẫn có thể xuất hiện đúng một lần. Blank string và NULL cũng không được tự gộp nếu hợp đồng chưa cho phép.

Bộ Data Validation của Datasphere có các kiểm key, nhưng khả năng chạy từng rule phụ thuộc nguồn và cấu hình; có trường hợp rule không khả dụng. Trạng thái lần validate phải gắn với thời điểm và object được kiểm. Rule không chạy không phải PASS. [SAP: Validating View Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/validating-view-data-ed4063d.md)

### 6.3 Count, tiền và payload là các phép kiểm khác nhau

```sql
SELECT
    "SourceSystem", "SourceClient", "Ledger", "CompanyCode",
    "FiscalYear", "CurrencyDoc",
    COUNT(*) AS "RowsInGroup",
    SUM("AmountDocMinor") AS "ControlMinor",
    SUM("AmountDoc") AS "AmountInMainUnit"
FROM "F_SYN_JOURNAL_ITEM"
GROUP BY
    "SourceSystem", "SourceClient", "Ledger", "CompanyCode",
    "FiscalYear", "CurrencyDoc"
```

Bảng này phải trả năm nhóm như mục 4.2. Với USD, ControlMinor=14000 còn AmountInMainUnit=140.00. Hai tổng khác nhau về đơn vị là đúng; không đổi nhãn cột để làm chúng có cùng con số.

Tiếp theo cần anti-join hai chiều với expected theo đủ bảy key và kiểm từng payload, bao gồm cột NULL. Một cách kiểm không NULL-safe có thể bỏ lọt khác biệt khi một phía NULL. Khi bên actual có key trùng, báo multiplicity trước; không tùy ý chọn một bản để so payload và công bố không còn chênh lệch.

Trong bảng kiểm của bài, `changedKeys` chỉ đếm khóa tồn tại đúng một lần ở cả hai phía. Nếu actual trùng key, báo duplicateCopies và giữ HOLD; số changedKeys bằng 0 trong trường hợp đó không chứng minh mọi bản sao có payload đúng.

### 6.4 Bao phủ dữ liệu và audience

Data Viewer có giới hạn số dòng hiển thị và có thể xem output theo node. Một preview nhỏ hỗ trợ tìm lỗi nhưng không thay phép kiểm toàn bộ scope. Quyền người xem cũng là một phần điều kiện đối chiếu. [SAP: Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md)

Nếu dự án phải chia phép kiểm theo partition, manifest các partition phải phủ rời nhau và đầy đủ, kể cả giá trị ngoại lệ theo chính sách. Không chỉ lấy mười company thường có dữ liệu rồi quên giá trị ngoài danh mục. Nếu quyền chỉ cho xem company0010, expected phải được định nghĩa cho audience đó và phần A100 không được kết luận đã kiểm.

## 7. Oracle tổng hợp: kiểm dữ liệu và provenance độc lập

### 7.1 Cách dùng

Mã dưới tự chứa. `source` là dữ liệu đầu vào của lab. `expectedRows` được nhập độc lập từ bảng hợp đồng, không lấy từ hàm tạo fact. Bộ so sánh tách business payload, audit và đơn vị. Các ca âm là những mảng độc lập; không cộng dồn lỗi của ca trước vào ca sau.

`AmountDoc` dùng chuỗi thập phân chuẩn để không phụ thuộc sai số số thực khi so. `AmountDocMinor` là số nguyên an toàn trong miền fixture nhỏ; tổng dùng BigInt. SQL thực tế phải chọn kiểu đủ miền và quy tắc làm tròn phù hợp nguồn, không dùng JavaScript như chứng nhận precision của HANA.

Chuỗi của oracle là dạng chuẩn phục vụ so sánh trong lab. Một DECIMAL SQL có thể hiển thị VND `1200000.00` thay vì chuỗi `1200000`; nếu giá trị và đơn vị bằng nhau thì không phải lỗi. Phép đọc SQL thật cần chuẩn hóa theo kiểu số và scale hợp đồng, không so chuỗi định dạng locale như payload tiền.

```javascript
// LAB ONLY: deterministic, in memory, no SAP or external I/O.
const assert=(ok,msg)=>{if(!ok) throw new Error(msg);};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const K=['SourceSystem','SourceClient','Ledger','CompanyCode',
 'FiscalYear','JournalEntry','JournalEntryItem'];
const P=['PostingDate','GLAccount','CostCenter','CurrencyDoc',
 'AmountDocMinor','AmountDoc','ReversedFlag','ReversalSourceKey'];
const manifest={snapshot:'SYN_JOURNAL_202611_C17',
 certificate:'SYN_CERT_F05_C17',cutoff:'2026-12-01T02:00:00Z',
 rule:'FACT_F05_V1',batch:'B_F05_C17',audience:'TRAIN_AUDIT_ALLOWED'};
// rowRef, system, client, company, document, item, day,
// account, center, currency, signedMinor, reversed, reversalOf.
const input=[
 ['R01','S4A','100','0010','000100','001','04','400000','C10','VND',1200000,'N',null],
 ['R02','S4A','100','0010','000100','002','04','400100','C10','VND',-200000,'N',null],
 ['R03','S4A','100','0010','000101','001','05','400000','C20','VND',0,'N',null],
 ['R04','S4A','100','0010','000102','001','06','400000','C20','VND',300000,'Y',null],
 ['R05','S4A','100','0010','000103','001','07','400000','C10','USD',12345,'N',null],
 ['R06','S4A','100','0010','000104','001','08','400100','C10','USD',-345,'N',null],
 ['R07','S4A','100','A100','000100','001','04','400000','C10','VND',500000,'N',null],
 ['R08','S4B','100','0010','000100','001','04','400000','C10','VND',700000,'N',null],
 ['R09','S4A','200','0010','000100','001','04','400000','C10','VND',900000,'N',null],
 ['R10','S4A','100','0010','000105','001','15','400000','C20','VND',-300000,'N','R04'],
 ['R11','S4A','100','0010','000106','001','16','400000','C20','USD',1000,'N',null],
 ['R12','S4A','100','0010','000107','001','17','400000','C20','USD',1000,'N',null]
];
const source=input.map(([rowRef,system,client,company,document,item,day,
 account,center,currency,signedMinor,reversed,reversalOf])=>({
 rowRef,system,client,ledger:'0L',company,fiscalYear:'2026',document,item,
 postingDate:`2026-11-${day}`,account,center,currency,signedMinor,
 reversed,reversalOf,snapshot:manifest.snapshot,
 certificate:manifest.certificate,revision:'1'}));
const sourceKey=s=>JSON.stringify([s.system,s.client,s.ledger,s.company,
 s.fiscalYear,s.document,s.item]);
function factKey(x){
 assert(K.every(c=>typeof x[c]==='string' && x[c].trim()!==''),'INVALID_FACT_KEY');
 return JSON.stringify(K.map(c=>x[c]));
}
function major(minor,currency){
 assert(Number.isSafeInteger(minor),'INVALID_MINOR');
 assert(currency==='VND'||currency==='USD','UNSUPPORTED_CURRENCY');
 const n=BigInt(minor),a=n<0n?-n:n,sign=n<0n?'-':'';
 return currency==='VND'?`${n}`:`${sign}${a/100n}.${String(a%100n).padStart(2,'0')}`;
}
function build(rows,attempt){
 assert(typeof attempt==='string'&&attempt.length>0,'NO_ATTEMPT');
 const refs=new Map(),keys=new Set();
 for(const s of rows){
  assert(s.snapshot===manifest.snapshot&&s.certificate===manifest.certificate,'SOURCE_BINDING');
  assert(typeof s.rowRef==='string'&&s.rowRef.length>0&&!refs.has(s.rowRef),'SOURCE_REF');
  assert([s.system,s.client,s.ledger,s.company,s.fiscalYear,s.document,s.item]
   .every(v=>typeof v==='string'&&v.trim()!==''),'SOURCE_KEY');
  assert(!keys.has(sourceKey(s)),'SOURCE_DUPLICATE');
  assert(s.ledger==='0L'&&s.fiscalYear==='2026'&&['0010','A100'].includes(s.company),'SOURCE_SCOPE');
  assert(/^2026-11-(0[1-9]|[12][0-9]|30)$/.test(s.postingDate),'SOURCE_DATE');
  assert(['N','Y'].includes(s.reversed)&&s.revision==='1','SOURCE_REVISION_OR_FLAG');
  major(s.signedMinor,s.currency);
  refs.set(s.rowRef,s);keys.add(sourceKey(s));
 }
 return rows.map(s=>{
  assert(s.reversalOf===null||refs.has(s.reversalOf),'REVERSAL_REFERENCE');
  return {SourceSystem:s.system,SourceClient:s.client,Ledger:s.ledger,
   CompanyCode:s.company,FiscalYear:s.fiscalYear,JournalEntry:s.document,
   JournalEntryItem:s.item,PostingDate:s.postingDate,GLAccount:s.account,
   CostCenter:s.center,CurrencyDoc:s.currency,AmountDocMinor:s.signedMinor,
   AmountDoc:major(s.signedMinor,s.currency),ReversedFlag:s.reversed,
   ReversalSourceKey:s.reversalOf===null?null:sourceKey(refs.get(s.reversalOf)),
   SourceSnapshotId:s.snapshot,SourceCertificateId:s.certificate,
   SourceRowRef:s.rowRef,SourceRevision:s.revision,FactRuleId:manifest.rule,
   LogicalBatchId:manifest.batch,BuildAttemptRef:attempt};
 });
}
// Independent business oracle: seven key values + eight payload values.
const reversalR04='["S4A","100","0L","0010","2026","000102","001"]';
const expectedRows=[
 ['S4A','100','0L','0010','2026','000100','001','2026-11-04','400000','C10','VND',1200000,'1200000','N',null],
 ['S4A','100','0L','0010','2026','000100','002','2026-11-04','400100','C10','VND',-200000,'-200000','N',null],
 ['S4A','100','0L','0010','2026','000101','001','2026-11-05','400000','C20','VND',0,'0','N',null],
 ['S4A','100','0L','0010','2026','000102','001','2026-11-06','400000','C20','VND',300000,'300000','Y',null],
 ['S4A','100','0L','0010','2026','000103','001','2026-11-07','400000','C10','USD',12345,'123.45','N',null],
 ['S4A','100','0L','0010','2026','000104','001','2026-11-08','400100','C10','USD',-345,'-3.45','N',null],
 ['S4A','100','0L','A100','2026','000100','001','2026-11-04','400000','C10','VND',500000,'500000','N',null],
 ['S4B','100','0L','0010','2026','000100','001','2026-11-04','400000','C10','VND',700000,'700000','N',null],
 ['S4A','200','0L','0010','2026','000100','001','2026-11-04','400000','C10','VND',900000,'900000','N',null],
 ['S4A','100','0L','0010','2026','000105','001','2026-11-15','400000','C20','VND',-300000,'-300000','N',reversalR04],
 ['S4A','100','0L','0010','2026','000106','001','2026-11-16','400000','C20','USD',1000,'10.00','N',null],
 ['S4A','100','0L','0010','2026','000107','001','2026-11-17','400000','C20','USD',1000,'10.00','N',null]
];
const expected=expectedRows.map(v=>Object.fromEntries([...K,...P].map((c,i)=>[c,v[i]])));
const sig=x=>JSON.stringify(P.map(c=>x[c]));
function index(rows){
 const groups=new Map();let invalid=0;
 for(const x of rows){
  let k;try{k=factKey(x);}catch{invalid++;continue;}
  if(!groups.has(k))groups.set(k,[]);groups.get(k).push(x);
 }
 return {groups,invalid};
}
const expectedIndex=index(expected);
assert(expectedIndex.invalid===0&&expectedIndex.groups.size===12,'INVALID_EXPECTED_KEYS');
assert([...expectedIndex.groups.values()].every(v=>v.length===1),'DUPLICATE_EXPECTED');
const sourceByRef=new Map(source.map(s=>[s.rowRef,s]));
function unitValid(x){
 if(!Number.isSafeInteger(x.AmountDocMinor)||typeof x.AmountDoc!=='string')return false;
 let n;
 if(x.CurrencyDoc==='VND'&&/^-?\d+$/.test(x.AmountDoc))n=BigInt(x.AmountDoc);
 else if(x.CurrencyDoc==='USD'&&/^-?\d+\.\d{2}$/.test(x.AmountDoc)){
  const neg=x.AmountDoc.startsWith('-');
  const [w,f]=(neg?x.AmountDoc.slice(1):x.AmountDoc).split('.');
  n=(BigInt(w)*100n+BigInt(f))*(neg?-1n:1n);
 }else return false;
 return n===BigInt(x.AmountDocMinor);
}
function totals(rows){
 const out={};
 for(const x of rows){
  if(!Number.isSafeInteger(x.AmountDocMinor)||!['VND','USD'].includes(x.CurrencyDoc))return 'UNKNOWN';
  out[x.CurrencyDoc]=(out[x.CurrencyDoc]||0n)+BigInt(x.AmountDocMinor);
 }
 return Object.fromEntries(Object.keys(out).sort().map(c=>[c,String(out[c])]));
}
function traceValid(x,attempt){
 const s=sourceByRef.get(x.SourceRowRef);if(!s)return false;
 let k;try{k=factKey(x);}catch{return false;}
 return k===sourceKey(s)&&x.SourceSnapshotId===s.snapshot&&
  x.SourceCertificateId===s.certificate&&x.SourceRevision===s.revision&&
  x.FactRuleId===manifest.rule&&x.LogicalBatchId===manifest.batch&&x.BuildAttemptRef===attempt;
}
function compare(rows,attempt='A01_LAB'){
 const a=index(rows),e=expectedIndex.groups;
 let missingKeys=0,extraKeys=0,changedKeys=0,duplicateCopies=0;
 for(const [k,v]of a.groups){
  duplicateCopies+=v.length-1;
  if(!e.has(k))extraKeys++;
  else if(v.length===1&&sig(v[0])!==sig(e.get(k)[0]))changedKeys++;
 }
 for(const k of e.keys())if(!a.groups.has(k))missingKeys++;
 const refCounts=new Map();
 for(const x of rows)if(typeof x.SourceRowRef==='string')
  refCounts.set(x.SourceRowRef,(refCounts.get(x.SourceRowRef)||0)+1);
 const reusedSourceRefs=[...refCounts.values()].filter(n=>n>1).length;
 const traceBadRows=rows.filter(x=>!traceValid(x,attempt)).length;
 const unitBadRows=rows.filter(x=>!unitValid(x)).length;
 const businessPass=a.invalid===0&&missingKeys===0&&extraKeys===0&&
  changedKeys===0&&duplicateCopies===0&&unitBadRows===0;
 const tracePass=traceBadRows===0&&reusedSourceRefs===0;
 return {rows:rows.length,keys:a.groups.size,invalidKeys:a.invalid,missingKeys,
  extraKeys,changedKeys,duplicateCopies,traceBadRows,reusedSourceRefs,unitBadRows,
  totals:totals(rows),businessPass,tracePass,pass:businessPass&&tracePass};
}
const clone=xs=>xs.map(x=>({...x}));
const good=build(source,'A01_LAB');
assert(good.length===12&&Object.keys(good[0]).length===22,'OUTPUT_SHAPE');
assert(same(totals(good),{USD:'14000',VND:'3100000'}),'BASELINE_TOTALS');
assert(compare(good).pass,'FAITHFUL');
assert(new Set(good.map(x=>JSON.stringify([x.JournalEntry,x.JournalEntryItem]))).size===9,'SHORT_KEY_COLLISION');
const cases={A:good};
cases.B=good.filter(x=>x.SourceRowRef!=='R03');
cases.C=good.filter(x=>x.SourceRowRef!=='R11').concat({...good.find(x=>x.SourceRowRef==='R12')});
cases.D=clone(good);
for(const [ref,delta]of [['R01',10000],['R02',-10000]]){
 const x=cases.D.find(x=>x.SourceRowRef===ref);x.AmountDocMinor+=delta;x.AmountDoc=major(x.AmountDocMinor,x.CurrencyDoc);
}
cases.E=clone(good);cases.E.find(x=>x.SourceRowRef==='R03').JournalEntry='ZZ0000';
cases.F=clone(good);cases.F.find(x=>x.SourceRowRef==='R01').SourceSystem=null;
cases.G=clone(good);cases.G[0].SourceSnapshotId='SYN_JOURNAL_202611_C16';
cases.H=good.concat({...good[0]});
cases.I=good.filter(x=>!['R04','R10'].includes(x.SourceRowRef));
cases.J=clone(good);cases.J.find(x=>x.SourceRowRef==='R05').AmountDoc='12345.00';
cases.K=clone(good);cases.K.find(x=>x.SourceRowRef==='R03').SourceRowRef=null;
cases.L=clone(good);cases.L.find(x=>x.SourceRowRef==='R12').SourceRowRef='R11';
cases.M=good.concat(clone(good));
const result=Object.fromEntries(Object.entries(cases).map(([id,rows])=>[id,compare(rows)]));
for(const [id,r]of Object.entries(result))assert(r.pass===(id==='A'),`DECISION_${id}`);
assert(result.B.rows===11&&result.B.missingKeys===1&&same(result.B.totals,result.A.totals),'ZERO_LOSS');
assert(result.C.rows===12&&result.C.keys===11&&result.C.missingKeys===1&&
 result.C.duplicateCopies===1&&same(result.C.totals,result.A.totals),'COPY_COMPENSATES_MISSING');
assert(result.D.changedKeys===2&&same(result.D.totals,result.A.totals),'PAYLOAD_COMPENSATION');
assert(result.E.missingKeys===1&&result.E.extraKeys===1&&same(result.E.totals,result.A.totals),'ZERO_KEY_CHANGE');
assert(result.F.invalidKeys===1&&result.F.missingKeys===1,'INVALID_KEY');
assert(result.G.businessPass&&!result.G.tracePass&&result.G.traceBadRows===1,'BAD_SNAPSHOT');
assert(result.H.rows===13&&result.H.duplicateCopies===1&&result.H.totals.VND==='4300000','FANOUT');
assert(result.I.rows===10&&result.I.missingKeys===2&&same(result.I.totals,result.A.totals),'REVERSAL_PAIR_LOSS');
assert(result.J.unitBadRows===1&&result.J.changedKeys===1&&same(result.J.totals,result.A.totals),'UNIT_ERROR');
assert(result.K.businessPass&&!result.K.tracePass&&result.K.traceBadRows===1,'MISSING_LINEAGE');
assert(result.L.businessPass&&!result.L.tracePass&&result.L.traceBadRows===1&&result.L.reusedSourceRefs===1,'WRONG_LINEAGE');
assert(result.M.rows===24&&result.M.duplicateCopies===12&&same(result.M.totals,{USD:'28000',VND:'6200000'}),'APPEND_REPLAY');
const rebuilt=build(source,'A02_LAB');
assert(compare(rebuilt,'A02_LAB').pass&&same(totals(rebuilt),totals(good)),'REBUILD_SAME_SNAPSHOT');
assert(!compare(rebuilt).tracePass,'ATTEMPT_MUST_MATCH_EVIDENCE');
const badSource=source.map(x=>({...x}));badSource[0].snapshot='NEW_UNVERIFIED';
let rejected=false;try{build(badSource,'A01_LAB');}catch{rejected=true;}assert(rejected,'SOURCE_BINDING_REJECTED');
const changedInput=source.map(x=>({...x}));changedInput[0].signedMinor+=100000;
assert(!compare(build(changedInput,'A01_LAB')).pass,'CERT_LABEL_NOT_DATA_PROOF');
assert(compare([...good].reverse()).pass,'ORDER_INDEPENDENT');
console.log(JSON.stringify(result,null,2));
console.log('ALL_SYNTHETIC_FACT_ASSERTIONS_PASSED');
```

### 7.2 Kết quả kỳ vọng của các ca độc lập

| Ca | Thay đổi so với A | Rows / keys hợp lệ | Phát hiện chính | Tổng minor VND / USD | Kết luận fixture |
|---|---|---|---|---|---|
| A | Projection trung thực | 12 / 12 | Mọi cổng đạt | 3100000 / 14000 | PASS |
| B | Bỏ R03 bằng 0 | 11 / 11 | Thiếu một key | 3100000 / 14000 | HOLD |
| C | Bỏ R11, lặp R12 | 12 / 11 | Thiếu một key, dư một bản sao | 3100000 / 14000 | HOLD |
| D | R01 tăng 10000, R02 giảm 10000 | 12 / 12 | Hai key sai payload | 3100000 / 14000 | HOLD |
| E | Đổi document dòng 0 thành ZZ0000 | 12 / 12 | Thiếu một key, thừa một key | 3100000 / 14000 | HOLD |
| F | SourceSystem của R01 thành NULL | 12 / 11 | Một key không hợp lệ, một key kỳ vọng thiếu | 3100000 / 14000 | HOLD |
| G | Snapshot audit của R01 bị đổi thành C16 | 12 / 12 | Business đạt nhưng trace sai một dòng | 3100000 / 14000 | HOLD |
| H | Join giả định nhân R01 | 13 / 12 | Dư một bản sao | 4300000 / 14000 | HOLD |
| I | Bỏ cả R04 và R10 | 10 / 10 | Thiếu hai key dù hai số tiền bù nhau | 3100000 / 14000 | HOLD |
| J | AmountDoc của R05 thành 12345.00 | 12 / 12 | Sai một payload, sai một kiểm đơn vị | 3100000 / 14000 | HOLD |
| K | Mất SourceRowRef của R03 | 12 / 12 | Business đạt, trace sai một dòng | 3100000 / 14000 | HOLD |
| L | R12 trỏ nhầm SourceRowRef R11 | 12 / 12 | Trace sai một dòng, một ref được dùng lại | 3100000 / 14000 | HOLD |
| M | Append lại toàn bộ A | 24 / 12 | Dư 12 bản sao | 6200000 / 28000 | HOLD |

F có 12 dòng vật lý nhưng chỉ 11 key hợp lệ; không được ghi “12 key” chỉ vì `COUNT(*)=12`. C có duplicate R12 nên comparator không kết luận payload của key đó là duy nhất; duplicateCopies đã đủ giữ HOLD.

Đặc biệt, G/K/L chỉ ra vì sao số tiền và dữ liệu nghiệp vụ khớp vẫn chưa đủ yêu cầu “giữ khóa truy vết”. J lại cho thấy tổng cột kỹ thuật đúng vẫn không bảo đảm measure chính có đúng đơn vị. Nếu chỉ so AmountDocMinor, J sẽ lọt.

### 7.3 Những gì oracle không chứng minh

Oracle chứng minh các quy tắc tổng hợp trong phạm vi fixture và các ca đã thử. Nó không:

- Xác thực chữ ký hoặc tính tin cậy của một hồ sơ đối soát thật.
- Chứng minh source object giữ snapshot ổn định khi truy vấn qua nhiều thời điểm.
- Kiểm optimizer, kiểu DECIMAL thực tế, SQL editor hoặc quyền runtime của SAP.
- Chứng minh giao nhận exactly-once, durability hay tính nguyên tử của nạp bảng.
- Thực thi association, Data Access Control hoặc đường tiêu thụ của SAC.
- Tạo native run ID, deployment version hay bằng chứng người dùng đã kiểm tenant.

Hàm build chặn nhãn snapshot/certificate không đúng và lỗi cấu trúc được mô hình hóa. Nó không thể phát hiện mọi giả mạo giữ nguyên nhãn: ca `changedInput` vẫn vào được build nhưng expected độc lập giữ HOLD. Đây là lý do không dùng “certificate ID khớp” thay đối chiếu dữ liệu và nguồn bằng chứng đáng tin cậy.

Việc dựng lại C17 với A02_LAB tạo cùng business payload, nhưng audit attempt khác A01_LAB. Phải so với hồ sơ của đúng attempt. Không bỏ cột attempt khỏi bằng chứng để làm hai lần giống nhau, cũng không thêm attempt vào khóa nghiệp vụ để hợp thức hóa append 24 dòng.

## 8. Sản phẩm mẫu: hồ sơ bàn giao từ nguồn đến fact

### 8.1 Sản phẩm mẫu có thể xem xét lại

Người xây dựng chuẩn bị một bộ sản phẩm, không chỉ ảnh UI:

1. Hợp đồng C17 ở mục 2, xác định tập nguồn và điều kiện không được tự mở rộng.
2. Mapping 22 cột ở mục 5, trong đó bảy key giữ nguyên namespace.
3. Expected 12 dòng độc lập, năm nhóm kiểm soát, phép đổi minor/main unit.
4. Ma trận ca A–M và oracle có thể chạy lại trên dữ liệu tổng hợp.
5. Phiếu kết luận riêng cho dữ liệu, trace và runtime.

Thiết kế được chọn vì ba lý do chính. Thứ nhất, giữ source key tách cột giúp phát hiện va chạm namespace, không chỉ định danh một bản surrogate. Thứ hai, kiểm AmountDoc và AmountDocMinor song song tách lỗi tiền khỏi lỗi scale. Thứ ba, trace có cổng riêng nên không coi dòng đúng tiền là đủ khi mất snapshot hay row reference.

Một lý do nữa là chưa join thêm dimension. Điều này giữ ranh giới bài rõ: đối chiếu fact với nguồn đã chấp nhận trước, rồi mới xem enrichment. Bổ sung dimension sau này phải có hồ sơ và phép kiểm riêng, không được thay đổi baseline đã kiểm một cách âm thầm.

Chuỗi đầu-cuối của F05 là: nhận manifest và 12 dòng C17 → xác nhận grain/khóa → dựng projection 22 cột → đối chiếu expected độc lập bằng ba cổng business, unit và trace → thử các ca A–M → ghi phiếu mục 8.2 và giữ cổng runtime. Đầu vào là đúng bảng mục 4.1; đầu ra là mapping, SQL blueprint, expected, ma trận kiểm cùng phiếu kết luận đầy đủ, không phải một object SAP đã được tạo.

Các điều kiện chấp nhận sau đóng kín hồ sơ của đúng fixture và các nhánh ngoại lệ:

| Given — Dữ kiện | When — Phép kiểm trong lab | Then — Kết luận bắt buộc |
|---|---|---|
| Manifest C17 và source đúng 12 dòng đã cho | Dựng fact A rồi so đủ bảy key, tám payload và cổng đơn vị | 12 dòng/12 khóa; thiếu/thừa/lặp/sai đều 0; VND3100000/USD14000 minor, USD140.00 main; PASS dữ liệu fixture |
| R03 bằng 0 hoặc cặp gốc/đảo R04–R10 thuộc hợp đồng | Thử bỏ riêng R03 hoặc bỏ riêng cả R04/R10 | B/I HOLD vì thiếu khóa dù tổng tiền không đổi; không sửa expected để bỏ chứng từ |
| Snapshot/ref audit thay đổi nhưng business không đổi | Thử G, K và L, kiểm ref→key, snapshot và attempt | Trace HOLD với bằng chứng dòng sai; business PASS không cho phép công bố đầy đủ |
| R05 có AmountDoc=12345.00 nhưng minor vẫn 12345 | Kiểm giá trị major và scale USD độc lập với tổng minor | J HOLD do sai đơn vị; tổng kỹ thuật đúng không chứng minh measure chính đúng |
| Cùng source C17 được dựng lại bằng A02_LAB | So business theo cùng expected và trace theo đúng attempt, đối chứng append M | Rebuild vẫn 12 khóa/cùng tiền; append 24 dòng HOLD, không thêm attempt vào khóa current để che lặp |
| Các kiểm trong bộ nhớ đạt nhưng chưa có runtime/live readback | Lập phiếu và kiểm điều kiện audience/phiên bản thực tế | Chỉ PASS fixture; SAP runtime NOT_EXECUTED, consumer thực tế HOLD tới khi có bằng chứng được phép |

### 8.2 Phiếu kết luận minh họa

```text
Artifact: LAB_FACT_F05 / SYNTHETIC / IN_MEMORY
Source object: SYN_RECONCILED_JOURNAL_C17
Source snapshot: SYN_JOURNAL_202611_C17
Source cutoff: 2026-12-01T02:00:00Z
Source certificate reference: SYN_CERT_F05_C17
Audience: TRAIN_AUDIT_ALLOWED
Fact rule: FACT_F05_V1
Logical batch / build attempt: B_F05_C17 / A01_LAB
Grain: one journal item per full seven-part source key at C17
Expected / observed rows: 12 / 12
Expected / observed valid keys: 12 / 12
Missing / extra / duplicate copies / changed unique keys: 0 / 0 / 0 / 0
Invalid key rows / unit errors: 0 / 0
Trace bad rows / reused source references: 0 / 0
VND control minor: 3100000
USD control minor: 14000 ; main unit: 140.00 USD
Reversal: R04 and R10 both preserved, R10 links to full R04 key
Data decision: PASS for fixture A at C17
Trace decision: PASS for the supplied synthetic manifest and attempt
SAP runtime, deployed definition, live readback: NOT_EXECUTED
Consumer release in a real tenant: HOLD until authorized evidence exists
```

Phiếu không được đổi dòng cuối thành “đã sẵn sàng cho SAC” chỉ vì hai cổng đầu đạt. Với môi trường thật cần liên kết định nghĩa được duyệt, runtime phù hợp, phép đọc lại và quyền của đường tiêu thụ. Nếu chưa có một mục, ghi chưa quan sát; không điền một deployment ID trông hợp lý.

### 8.3 Khi có ngoại lệ

Nếu gặp G, giữ business PASS nhưng trace HOLD và chỉ rõ R01/snapshot audit. Không thay nhãn snapshot cho khớp mà chưa xác minh nguồn nào tạo ra dòng. Nếu gặp B/I, giữ lỗi missing key dù tổng đúng. Nếu gặp J, kiểm lại biểu thức đơn vị và metadata measure; không chỉnh tổng kỹ thuật để đồng ý với một measure sai.

Nếu source thay đổi sang C18, không tái dùng expected C17. Cần manifest và kết luận nguồn mới; sau đó xây expected mới, so theo C18 và giữ lịch sử C17. Một thay đổi “chỉ sửa cost center” có thể không đổi tiền nhưng đổi báo cáo theo chiều, vì vậy vẫn cần kiểm payload và phiên bản quy tắc.

Nếu certificate đã bị thu hồi, quyền nguồn thay đổi hoặc không còn tái lập được ảnh, dừng kết luận đang dựa vào bằng chứng đó và ghi phạm vi bị ảnh hưởng. Không suy rằng mọi bản fact lịch sử đều hỏng; phải xác định ảnh, consumer và chỉ tiêu nào dùng chúng.

### 8.4 Dùng lineage đúng việc

Impact and Lineage Analysis hỗ trợ xem quan hệ object/cột và các đối tượng phụ thuộc; Dependency Analysis còn thể hiện association và Data Access Control. Có giới hạn loại object và quyền hiển thị. Sơ đồ này không thay phép nối từng dòng fact với đúng ảnh chứng từ. [SAP: Impact and Lineage Analysis](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/impact-and-lineage-analysis-9da4892.md)

Trong hồ sơ thực tế, dùng lineage để trả lời “cột AmountDoc phụ thuộc nguồn/biểu thức nào?” và dùng khóa/snapshot/audit để trả lời “dòng 123.45 USD này đến từ chứng từ nào ở ảnh nào?”. Hai câu hỏi bổ sung cho nhau. Nếu gặp object Unauthorized, ghi điểm không quan sát được và nhờ chủ có quyền cung cấp bằng chứng phù hợp; không mở rộng quyền hay tìm đường đọc khác để lách giới hạn.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả có thể kiểm trong fixture | Cách sửa thiết kế |
|---|---|---|
| Xem nhãn Fact là dấu chấp nhận dữ liệu | Không bắt G/K/J | Tách semantic usage, business validation và trace gate |
| Dùng document/item làm key | R01/R07/R08/R09 va chạm; chỉ còn 9 tổ hợp | Giữ đủ namespace và kiểm uniqueness thực tế |
| Thêm attempt vào key current | Hai lần nhận có vẻ duy nhất nhưng nghiệp vụ bị nhân đôi | Tách current key khỏi evidence attempt, kiểm replay riêng |
| Bỏ dòng 0 | B mất R03 dù tiền khớp | So key hai chiều và mẫu dòng 0 |
| Loại gốc và đảo để “làm sạch” | I còn 10 dòng, tổng vẫn khớp | Giữ cả hai theo hợp đồng nguồn; báo chỉ tiêu net ở lớp phù hợp |
| `DISTINCT` theo cột hiển thị | Có thể gộp R11/R12 | Giữ source key; không dùng equality số tiền để xác định duplicate |
| Chỉ đối chiếu AmountDocMinor | J không bị phát hiện | Kiểm giá trị major, scale và liên kết CurrencyDoc |
| Gắn certificate C17 bằng hằng số vào mọi dữ liệu | Nguồn mới có thể bị gọi nhầm là đã đối soát | Ràng buộc ảnh/hồ sơ với dữ liệu và expected độc lập |
| Giữ count/tổng nhưng không so payload | D sai hai key vẫn xanh | So account/center/date/amount/currency và dấu đảo |
| Gắn cùng SourceRowRef cho nhiều key | L không còn drill-back đúng | Kiểm mapping ref→key và uniqueness theo grain lab |
| Lấy preview nhỏ hoặc audience khác làm toàn tập | Bằng chứng không phủ scope | Expected đúng audience, phép kiểm có bao phủ đầy đủ |
| Đổi SQL nhưng không biết runtime nào đang đọc | Phiếu không tái lập được | Gắn version design/runtime và readback; thiếu thì HOLD |

## Bài thực hành

Các bài chỉ tính trên giấy hoặc dùng oracle trong bộ nhớ. Không truy cập SAP thật, không deploy và không ghi bảng. Tự làm trước khi mở đáp án.

### Bài 1. Kiểm hợp đồng khóa và bảng nhóm

**Đầu vào:** Bảng 12 dòng ở mục 4.1. Một người đề xuất khóa document/item vì chỉ có ledger0L và năm2026.

**Yêu cầu:** Ghi tổ hợp gây va chạm, số tổ hợp còn lại khi dùng khóa rút gọn và lý do phải giữ cả ledger/năm dù trong ảnh này chúng không đổi. Lập lại năm nhóm count/tổng ở mục 4.2 bằng phép tính tay.

### Bài 2. Hai sai lệch mà tổng tiền không thấy

**Đầu vào:** Ca X chỉ bỏ R03; ca Y chỉ bỏ R04 và R10. Hai ca tách biệt.

**Yêu cầu:** Tính rows, keys và tổng VND/USD của từng ca; chỉ ra key thiếu và cổng bắt lỗi. Giải thích vì sao không thể chấp nhận Y bằng lập luận “đảo và gốc triệt tiêu nhau”.

### Bài 3. Phân biệt lặp với hai giao dịch hợp lệ

**Đầu vào:** Ca C bỏ R11 và thêm một bản R12. Ca Z giữ đủ 12 dòng nhưng một người chạy `DISTINCT` trên GLAccount, CostCenter, CurrencyDoc, AmountDoc sau khi bỏ key và ngày.

**Yêu cầu:** Với C, tính count, key, duplicate copies và tổng; nêu một kiểm đủ để giữ HOLD. Với Z, tìm ít nhất một cặp giao dịch hợp lệ có thể bị gộp và lý do không được chữa bằng thêm tên hiển thị vào khóa.

### Bài 4. Đúng số kỹ thuật, sai đơn vị hoặc sai nguồn

**Đầu vào:** J chỉ đổi AmountDoc của R05 thành `12345.00`; G chỉ đổi SourceSnapshotId của R01 thành C16. Các cột khác giữ nguyên.

**Yêu cầu:** Cho biết mỗi ca có business PASS không, trace PASS không, unitBadRows bao nhiêu, và phần nào cần owner xác minh. Tính sai lệch AmountDoc USD ở J theo đơn vị chính, không dùng minor như USD.

### Bài 5. Attempt mới không phải fact mới

**Đầu vào:** A01 có 12 dòng C17; A02 dựng lại đúng cùng source snapshot. Phương án P append cả hai vào current và thêm BuildAttemptRef vào key; phương án Q giữ một bản current của C17 và lưu riêng bằng chứng A01/A02.

**Yêu cầu:** Tính current rows và tổng của P nếu không có lớp chọn bản. Vì sao uniqueness theo key có attempt không đủ? Với Q, nêu ba điều phải đối chiếu trước khi kết luận dựng lại đúng; không tuyên bố exactly-once.

### Bài 6. Viết biên bản khi dữ liệu đạt nhưng truy vết thiếu

**Đầu vào:** Actual có đủ 12 key, payload bằng expected và đúng năm nhóm tiền. SourceRowRef của R03 bị NULL. Chưa có deployment version, native run hay live readback của tenant.

**Yêu cầu:** Viết biên bản ngắn có manifest, cut, kết luận data/trace/runtime riêng, dòng cần điều tra và bằng chứng còn thiếu. Không tự điền SourceRowRef bằng số thứ tự màn hình và không tuyên bố được phép công bố.

<details>
<summary>Đáp án và hướng tự đối chiếu cho sáu bài</summary>

**Bài 1.** R01/R07/R08/R09 cùng `000100/001`; khóa document/item còn 9 tổ hợp. Chúng khác company, system hoặc client. Ledger/năm là miền định danh của hợp đồng; việc một ảnh chỉ có một giá trị không bảo đảm mọi ảnh sau cũng vậy. Năm nhóm lần lượt: S4A/100/0010 VND 5 dòng/1000000; cùng namespace USD 4/14000; S4A/100/A100 VND1/500000; S4B/100/0010 VND1/700000; S4A/200/0010 VND1/900000. Ledger0L và year2026 có mặt ở mọi nhóm.

**Bài 2.** X có11 dòng/11 key, thiếu R03, VND3100000/USD14000 minor không đổi. Y có10 dòng/10 key, thiếu R04/R10, hai tổng cũng không đổi vì +300000 và -300000 bù nhau. Cả hai HOLD kiểm hiện diện key. Hợp đồng fact giữ chi tiết của tập nguồn đã chấp nhận; phép bù số không xóa nghĩa chứng từ, liên kết đảo, ngày ghi sổ và khả năng drill-back.

**Bài 3.** C có12 dòng/11 key, thiếu key R11 và dư một bản sao R12; VND3100000/USD14000 minor vẫn đúng. Uniqueness hoặc anti-join theo key đã đủ giữ HOLD. Z có thể gộp R11/R12 vì cùng account400000/centerC20/USD/10.00 dù document và ngày khác. Tên hiển thị không xác định danh tính nghiệp vụ và có thể thay đổi hoặc trùng nhau; phải giữ tuple nguồn của grain đã chốt.

**Bài 4.** J business FAIL, unitBadRows1; trace vẫn có thể PASS vì rowRef/snapshot/key/audit chưa đổi. Chênh measure USD là12345.00−123.45=12221.55 USD; tổng AmountDocMinor14000 không phản ánh lỗi đó. Cần kiểm biểu thức scale và ngữ nghĩa measure. G business PASS, unitBadRows0, trace FAIL với một dòng; cần xác minh bằng chứng ảnh R01 thuộc về, không tự sửa label để giống manifest. Cả hai HOLD yêu cầu đầy đủ của fact.

**Bài 5.** P có24 dòng, VND6200000/USD28000 minor nếu cộng cả hai; key thêm attempt có thể duy nhất nhưng đã đổi grain thành occurrence xử lý. Nó không còn một dòng nhật ký current. Q cần đối chiếu cùng snapshot/certificate/rule và audience; đủ key/payload/đơn vị với expected độc lập; audit attempt tương ứng và history bằng chứng không mất. Cùng business state ở hai attempt không chứng minh cơ chế commit/checkpoint hay exactly-once của SAP.

**Bài 6.** Ví dụ: “LAB_FACT_F05; C17/SYN_CERT_F05_C17; source cutoff2026-12-01T02:00:00Z; audience TRAIN_AUDIT_ALLOWED; ruleFACT_F05_V1. Data PASS fixture:12 key, thiếu/thừa/lặp/sai payload0, VND3100000/USD14000 minor; trace HOLD vì SourceRowRef của key R03 thiếu. Không tự dựng ref từ vị trí. Cần đối chiếu manifest và bằng chứng mapping của attempt để khôi phục liên kết đúng; chưa có thì không ký trace. SAP runtime NOT_EXECUTED, consumer release thực tế HOLD; còn thiếu version triển khai và live readback/quyền tương ứng.”

</details>

## Câu hỏi tự kiểm tra

Tự trả lời trước khi mở gợi ý. Các câu hỏi kiểm khái niệm và giới hạn kết luận, không thay bộ thực hành tính số ở trên.

1. Vì sao Semantic Usage = Fact và một certificate ID hợp lệ về hình thức vẫn chưa chứng nhận tập dữ liệu đang đọc?
2. Fact không bắt buộc key attribute trong editor thì có được bỏ kiểm khóa bảy thành phần F05 không? Phân biệt ràng buộc công cụ với grain nghiệp vụ.
3. Vì sao SourceRowRef phải đi cùng snapshot và namespace, thay vì dùng số thứ tự thấy sau khi sắp xếp màn hình?
4. Với actual trùng key, changedKeys=0 có chứng minh payload đúng không? Cổng nào còn bắt buộc trước khi chấp nhận?
5. Vì sao phải giữ CurrencyDoc và kiểm AmountDoc cùng AmountDocMinor? Đổi định dạng locale có thay đơn vị measure không?
6. Lineage ở cấp object/cột trả lời được gì, và chưa chứng minh được điều gì ở cấp từng dòng fact?
7. Nếu chỉ đọc được company0010 trong khi manifest gồm cả A100, phải thay đổi phạm vi kết luận thế nào trước khi báo thiếu dữ liệu?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Fact là ngữ nghĩa mô hình; certificate ID là tham chiếu hồ sơ. Cần xác minh ảnh, nội dung, phạm vi, audience và bằng chứng nguồn đáng tin cậy. Ca changedInput giữ nguyên nhãn vẫn sai dữ liệu, nên cần expected độc lập chứ không chỉ kiểm chuỗi ID.

**Câu 2.** Không. Editor cho phép không khai báo key không xóa yêu cầu kiểm định danh của sản phẩm. F05 giữ grain một dòng nhật ký theo tuple bảy trường ở C17; NULL/trùng/thiếu/thừa vẫn phải kiểm dù giao diện không buộc chọn key.

**Câu 3.** R01 chỉ có nghĩa trong manifest đã chốt; nhãn có thể được dùng ở ảnh khác. Sắp xếp/lọc màn hình có thể đổi thứ tự mà không đổi chứng từ. Cần source key cùng snapshot và quy ước ref ổn định; không có ref đáng tin thì ghi rõ, không tự dựng provenance giả.

**Câu 4.** Không. Comparator chỉ so payload của key có đúng một dòng ở mỗi phía; key trùng bị tách khỏi changedKeys. Phải kiểm duplicateCopies/tính duy nhất và giữ HOLD trước, không chọn tùy ý một payload để làm changedKeys bằng 0.

**Câu 5.** Minor là đơn vị kỹ thuật; AmountDoc là giá trị theo đơn vị tiền chính và phải gắn CurrencyDoc. J có tổng minor đúng nhưng AmountDoc sai scale. Locale chỉ đổi cách biểu diễn, không phải phép quy đổi hay lý do nhân/chia thêm.

**Câu 6.** Lineage giúp tìm nguồn/biểu thức và object phụ thuộc; dependency còn phản ánh association/DAC trong giới hạn quyền. Nó không tự chứng minh một dòng đến từ đúng chứng từ, snapshot hay attempt; cần đối chiếu source key, rowRef, ảnh và metadata tương ứng.

**Câu 7.** Chốt expected cùng audience trước; phạm vi quan sát bị giới hạn không đồng nghĩa pipeline làm mất A100. Chỉ kết luận cho phần được phép quan sát sau xác minh, ghi A100 chưa kiểm và nhờ chủ có quyền cung cấp bằng chứng phù hợp; không mở quyền hoặc tìm đường lách.

</details>

## Checklist nghiệm thu

- [ ] Manifest, nguồn logic, snapshot, cutoff, hồ sơ đối soát và audience liên kết cùng tập được phép kiểm; thiếu bằng chứng giữ UNKNOWN/HOLD.
- [ ] Grain là một dòng nhật ký current tại C17; history snapshot và occurrence xử lý không bị gộp vào khóa current.
- [ ] Bảy thành phần khóa giữ namespace/dạng chuỗi; NULL/rỗng/trùng, khóa rút gọn và số 0 đầu có phép kiểm riêng.
- [ ] Mapping đủ 22 cột; business payload, measure major/minor và bảy cột audit được phân loại đúng vai trò.
- [ ] 12 dòng/12 khóa và năm nhóm kiểm soát khớp expected độc lập; không chỉ tin certificate, status hoặc count.
- [ ] Dấu nguồn và cặp R04/R10 giữ nguyên; R03 bằng 0 và hai giao dịch R11/R12 không bị lọc hoặc DISTINCT mất.
- [ ] VND3100000/USD14000 minor tách riêng; USD140.00 main đúng scale và CurrencyDoc, không trộn đơn vị/currency.
- [ ] So hai phía khóa/payload, multiplicity và NULL; changedKeys chỉ được diễn giải trong phạm vi key duy nhất.
- [ ] SourceRowRef→key, snapshot/revision/certificate, rule/batch/attempt có cổng trace riêng; G/K/L không PASS chỉ vì tiền khớp.
- [ ] Rebuild A02 so đúng hồ sơ attempt; append M giữ HOLD, không dùng attempt hợp thức hóa current nhân đôi.
- [ ] Phiếu giữ kết luận data/trace/runtime/consumer riêng, lịch sử C17 và điều kiện manifest mới khi nguồn chuyển C18.
- [ ] Bằng chứng đúng quyền; không có secret/dữ liệu thật, không giả deployment/native run, không tuyên bố đã chạy SQL/SAP hoặc được phép công bố.

## 9. Kết luận sử dụng

Fact từ nguồn đã đối soát phải giữ được **hợp đồng đã được chấp nhận**, không chỉ các con số cuối. Trong F05, bằng chứng tối thiểu là đúng12 key, đúng payload, đúng đơn vị và tiền tệ, đúng liên kết snapshot/certificate/rowRef, cùng kết luận runtime được ghi trung thực.

Khi chuyển sang thêm dimension hoặc analytic model, mang theo đầy đủ key nguồn, currency, cut và phiên bản mapping. Nếu một lớp mới làm đổi grain, đổi audience hoặc mất khóa truy vết, phải đặt lại phép kiểm ở ranh giới đó. Không xem một biên bản PASS upstream như giấy phép làm thay đổi tập dữ liệu mà không giải trình.

## Tài liệu tham khảo

Nguồn SAP chính thức dưới đây được mở và đối chiếu ngày **17/12/2026**. Khả năng công cụ phụ thuộc release, source và loại space; kiểm lại tài liệu đúng môi trường trước khi áp dụng. Fixture, certificate, rule, batch, attempt, ngưỡng chấp nhận và oracle là thiết kế của bài, không phải API hoặc tính năng chứng nhận mặc định của SAP.

1. [Create a Fact to Contain Measurable Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-fact-to-contain-measurable-data-30089bd.md): Semantic Usage Fact, measure/attribute và các ranh giới tiêu thụ.
2. [Set Key Columns to Uniquely Identify Records](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/set-key-columns-to-uniquely-identify-records-d9ef2c9.md): key không NULL, uniqueness, fact key tùy chọn và mapping dimension.
3. [Specify Measures to Analyze](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-measures-to-analyze-33f7f29.md): khai báo measure, aggregation và Amount with Currency/Unit Column.
4. [Specify Attributes as Keys, Units, and Other Characteristics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-attributes-as-keys-units-and-other-characteristics-cedc59c.md): attribute, key, mã currency và khóa liên kết.
5. [Validating View Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/validating-view-data-ed4063d.md): kiểm dữ liệu key và giới hạn khả dụng của validation.
6. [Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md): Data Viewer, output node, quyền và phạm vi dữ liệu hiển thị.
7. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): phân biệt design-time và runtime.
8. [Impact and Lineage Analysis](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/impact-and-lineage-analysis-9da4892.md): provenance object/cột, dependency và giới hạn quyền/loại đối tượng.
