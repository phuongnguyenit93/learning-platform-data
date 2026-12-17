# Kiểm tra phạm vi trường dữ liệu và giới hạn bộ lọc nguồn

> **Trọng tâm bài học:** chứng minh nguồn SAP cung cấp đủ trường và áp đúng điều kiện lựa chọn trước khi đưa dữ liệu vào báo cáo. **Nguyên tắc cốt lõi:** một truy vấn chạy thành công, ít dòng hơn hoặc cùng tổng tiền chưa chứng minh rằng đã lấy đúng tập chứng từ; phải giữ cả ngữ nghĩa trường, khóa dòng, điều kiện hiệu lực và đường cập nhật.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Lập hợp đồng trường dữ liệu từ câu hỏi báo cáo tới object nguồn, kiểu dữ liệu và cột đích.
2. Phân biệt projection, tham số, bộ lọc tải, bộ lọc báo cáo và giới hạn phân quyền.
3. Thiết kế phép thử cho toán tử, tổ hợp AND/OR, null, biên ngày và trường có thể thay đổi.
4. Đối chiếu tập khóa, số dòng, số tiền theo mã tiền và sự dịch chuyển vào/ra phạm vi qua initial và cập nhật.
5. Chọn phương án xử lý có kiểm soát khi nguồn hoặc connector không hỗ trợ trường hay bộ lọc cần thiết.

Bài tập trung vào kiểm chứng **phạm vi trường và điều kiện lựa chọn**. Việc chọn edition, xác nhận nguồn có khả năng extraction và thiết kế toàn bộ cơ chế initial/delta cần hồ sơ riêng; bài này sử dụng các kết quả đó làm đầu vào, không coi chúng tự động bảo đảm lọc đúng.

## 1. Ba câu hỏi phải trả lời trước khi bỏ cột hoặc thêm filter

Một nhóm cần báo cáo phát sinh EUR đã ghi sổ trong tháng 1, cho hai profit center P10 và P20 của công ty 1000. Người thiết kế chọn được một nguồn có trường số tiền, thấy bộ lọc công ty và ngày trong giao diện, rồi bỏ các trường không hiện trên dashboard. Đây mới là lúc rủi ro bắt đầu:

- Không giữ ledger có thể gộp hai biểu diễn sổ của cùng nghiệp vụ.
- Không giữ mã tiền có thể biến một tổng không có nghĩa thành con số nhìn hợp lý.
- Không giữ trạng thái có thể không phân biệt được một dòng mới ghi sổ với dòng đã nằm trong raw từ trước.
- Chỉ lấy profit center hiện tại từ một nguồn khác có thể làm sai ngữ nghĩa của trường trên chứng từ.
- Đặt filter ở biểu đồ không làm giảm lượng đã trích xuất từ SAP.
- Đặt filter trong request không có nghĩa connector thực hiện đúng ở nguồn, hay có nghĩa request được phép đọc mọi dòng thỏa điều kiện đó.

Ba câu hỏi cần chốt là:

1. **Cần trường nào để tính, giải thích và cập nhật chỉ tiêu?** Không chỉ các trường người dùng nhìn thấy.
2. **Điều kiện nào định nghĩa tập dữ liệu, điều kiện nào chỉ đổi cách xem?** Không gộp mọi thứ dưới nhãn “filter”.
3. **Có thể chứng minh điều kiện ấy trên đúng tuyến đọc đang triển khai không?** Việc trường tồn tại trong CDS không chứng minh trường được expose qua API hoặc consumer có thể chọn nó làm điều kiện.

Một trường có thể đồng thời thuộc nhiều nhóm: CompanyCode là thành phần khóa trong fixture, điều kiện phạm vi, thuộc tính phân quyền và chiều đối chiếu. Bỏ nó vì dashboard chỉ hiển thị tổng là làm mất khả năng chứng minh, không phải tối ưu vô hại.

### 1.1. Hợp đồng có hai danh mục, không chỉ một danh sách cột

**Danh mục trường** ghi trường nào cần lấy, ý nghĩa và cách giữ ở đích. **Danh mục điều kiện** ghi lọc bằng trường nào, ở tầng nào, theo toán tử nào và thay đổi điều kiện có ảnh hưởng lịch sử ra sao. Hai danh mục liên kết qua cùng tên kỹ thuật và phiên bản nguồn.

Kết quả nghiệm thu tối thiểu là:

```text
Nguồn + tuyến đọc + danh tính tích hợp đã xác định
    + danh mục trường đã đối chiếu metadata
    + điều kiện có giá trị, kiểu và dấu ngoặc rõ ràng
    + tập khóa/số kỳ vọng độc lập
    + kết quả initial và cập nhật qua cùng tuyến
    + giới hạn đã công bố
```

Không thay hồ sơ này bằng ảnh chụp “Preview có dữ liệu”. Preview có thể giới hạn số dòng, dùng danh tính khác, hoặc không đại diện đường chạy có lịch.

## 2. Phân loại trường theo việc chúng phải bảo toàn

### 2.1. Ma trận trường phải đi xa hơn tên và nhãn

Với từng trường cần thiết, ghi ít nhất:

| Thành phần hồ sơ | Câu hỏi cần trả lời | Bằng chứng có ích |
|---|---|---|
| Định danh | Tên kỹ thuật ở CDS/entity/API có đúng tên ở consumer không? | Metadata và mapping có phiên bản |
| Ngữ nghĩa | Là tiền giao dịch, tiền công ty hay tiền báo cáo; là PostingDate hay DocumentDate? | Mô tả nguồn và xác nhận yêu cầu |
| Hạt và khóa | Trường thuộc dòng chứng từ hay thuộc tính đầu chứng từ? | Khóa đầy đủ, quan hệ nguồn và mẫu trùng có chủ đích |
| Kiểu | Chuỗi, số thập phân, ngày hay timestamp; length/scale thế nào? | Kiểu nhìn từ nguồn, connector và đích |
| Giá trị thiếu | Có null, chuỗi rỗng, giá trị initial hay mã chưa ánh xạ không? | Phân bố mẫu, quy tắc chất lượng |
| Khả năng chọn | Trường có được expose để đọc và được chọn trong projection không? | Schema của chính tuyến dùng thật |
| Khả năng lọc | Cho phép điều kiện nào, kết hợp nào, có bắt buộc chọn không? | Tài liệu và request/cấu hình thử |
| Thay đổi | Có thể đổi sau khi tạo không, consumer nhận thay đổi thế nào? | Ca kiểm thử trước/sau theo khóa |
| Bảo vệ | Cần giữ cho phân quyền không; có dữ liệu không nên trích xuất không? | Phê duyệt phạm vi và ca đúng/sai quyền |
| Kết luận | Có, thiếu, không hỗ trợ hay chưa kiểm chứng? | Người xử lý, điều kiện đóng vấn đề |

Phân biệt **thiếu trong nguồn** với **có trong nguồn nhưng thiếu trong projection**. Thêm cột vào một mapping không sửa được trường mà API không cung cấp. Ngược lại, tạo một nguồn custom mới chỉ vì vô tình bỏ cột khi import là giải pháp quá mức.

### 2.2. Sáu nhóm trường thường phải giữ ở tầng dữ liệu

1. **Khóa truy vết:** hệ thống nguồn, client nếu thuộc danh tính, ledger, công ty, năm, số chứng từ và dòng theo đúng hạt thực tế. Không dùng tên khách hàng hay ngày làm khóa thay thế.
2. **Measure và đơn vị:** số tiền có dấu và mã tiền đi kèm; quantity và đơn vị tính; độ chính xác đủ cho phép tính. Giữ nhiều căn cứ tiền dưới nhiều measure rõ nghĩa, không cộng các biểu diễn với nhau.
3. **Trục thời gian:** ngày nghiệp vụ để xác định kỳ, timestamp thay đổi để phục vụ cơ chế được hỗ trợ, mốc snapshot/công bố để giải thích dữ liệu đã thấy. Không suy rằng ba thứ này thay thế nhau.
4. **Phạm vi và trạng thái:** CompanyCode, Ledger, Status, ProfitCenter hoặc trường khác thực sự dùng cho lựa chọn, phân nhóm và quyền.
5. **Ngữ nghĩa cập nhật:** operation/record mode, vị trí hay version thay đổi nếu giao diện cung cấp, cùng khóa cần áp dụng. Không tự bịa cột delete từ số tiền âm.
6. **Bằng chứng chất lượng:** mã lỗi, số dòng dự kiến, thông tin phân trang hoặc manifest thuộc lần lấy dữ liệu. Những thông tin này có thể nằm ở log thay vì lặp vào từng dòng; vẫn phải truy được từ bản công bố.

Danh sách trên là khung kiểm tra, **không phải khóa SAP chuẩn cho mọi entity**. Ví dụ, ledger line item và accounting document item không đương nhiên cùng hạt. Chỉ chốt khóa khi đã đối chiếu object được dùng.

### 2.3. Không tối ưu projection bằng cách làm mất nghĩa

Đề xuất “chỉ lấy Amount và ProfitCenter cho nhẹ” chưa đủ. Phải hỏi:

- Amount nào? Ai chứng minh nó có cùng mã tiền trên toàn tập?
- Khi một dòng đổi ProfitCenter, đích biết thay dòng nào bằng gì?
- Khi tổng không khớp, quay về đúng chứng từ bằng khóa nào?
- Khi người dùng chỉ có quyền một công ty, điều kiện ấy được áp ở đâu?
- Khi source thêm một trường quan trọng hoặc đổi length, bước nào phát hiện?

Có thể bỏ text dài không phục vụ yêu cầu khỏi tải giao dịch và đọc qua dimension riêng được hỗ trợ. Nhưng dimension phải có khóa, ngôn ngữ và chính sách thời gian phù hợp; không ghép text một-nhiều rồi làm nhân tiền. Tối ưu hợp lý là loại dữ liệu không cần thiết trong khi giữ khả năng tính đúng, cập nhật đúng và truy vết đúng.

## 3. Tách các tầng điều kiện và giới hạn sản phẩm

### 3.1. Năm khái niệm dễ bị gọi chung là bộ lọc

| Khái niệm | Tác động chính | Điều không được suy ra |
|---|---|---|
| Projection | Chọn hoặc ánh xạ cột được đưa qua một bước | Bỏ cột không mặc định làm giảm dòng hay bảo vệ dữ liệu nhạy cảm ở tầng trước |
| Input parameter | Cung cấp đầu vào cho object/công thức theo contract | Không tương đương một điều kiện WHERE có thể đặt ở bước sau |
| Filter tải/replication | Giới hạn tập lấy hoặc xử lý cho tuyến tích hợp | Không thay quyền, không mặc định hỗ trợ mọi biểu thức SQL |
| Filter model/report | Xác định lát cắt người dùng đang xem | Không chứng minh dữ liệu khác chưa từng được đưa vào raw |
| Authorization | Giới hạn dữ liệu danh tính được phép truy cập | Không được nới để làm số khớp với một tài khoản rộng quyền hơn |

Cần thêm một phân biệt: **lọc logic đúng** và **đẩy lọc xuống nguồn** là hai kết luận khác nhau. Một phép lọc có thể cho đúng kết quả nhưng chạy sau khi dữ liệu đã truyền qua mạng. Khi yêu cầu gồm giới hạn lượng đọc, thời gian hoặc vùng lưu dữ liệu, phải thu bằng chứng vận hành phù hợp; chỉ nhìn tổng đích không chứng minh pushdown.

### 3.2. Replication flow không phải remote table replication

Tài liệu SAP Datasphere mô tả replication flow có projection để đặt filter/mapping và lựa chọn load type. Tuy nhiên, không vì có projection mà mọi loại nguồn hỗ trợ cùng toán tử. Tài liệu tạo replication flow cũng nêu giới hạn đối với input parameter. Một CDS cần tham số không được coi là phù hợp chỉ vì người thiết kế biết giá trị muốn truyền; cần tuyến khác được hỗ trợ hoặc nguồn phù hợp hơn. Đối chiếu bản tài liệu tương ứng tenant trước khi thiết kế. [1][2]

**Ví dụ riêng cho remote table:** tài liệu *Restrict Remote Table Data Loads* quy định giới hạn theo adapter/kiểu dữ liệu, không cho bỏ các cột khóa hoặc cột đang phục vụ một số quan hệ/cấu hình. Cơ chế filter được mô tả ở đó dùng điều kiện bao gồm; cùng cột kết hợp OR, khác cột kết hợp AND. Tài liệu khuyến nghị trường lọc ổn định và nêu việc đổi filter khi đã replicated cần xử lý dữ liệu đã tải. Đây là quy tắc của cơ chế remote table được dẫn, **không sao chép thành luật chung cho replication flow, SQL service hay mọi API**. Đọc toàn bộ ma trận hiện hành thay vì suy hỗ trợ từ tên kiểu dữ liệu. [3]

Khi lập hồ sơ, tên “SAP Datasphere” chưa đủ. Ghi connection type, object source, loại space/target, cơ chế tải và phiên bản. Một thử nghiệm filter trên remote table không nghiệm thu filter của replication flow đang định triển khai.

### 3.3. API và OData: metadata không thay phép thử

Đối với API SAP, phân biệt lựa chọn thuộc tính bằng `$select`, lựa chọn dòng bằng `$filter` và giới hạn số trả về bằng `$top`. Tài liệu từng API và schema công bố mới quyết định trường, toán tử, giới hạn và cách lấy đủ trang; không mặc định mọi endpoint OData hỗ trợ giống nhau. [4]

Trên các dịch vụ OData V2 sử dụng SAP annotations, metadata có thể mô tả trường không cho lọc hoặc giới hạn dạng single-value, multi-value, interval. Cách đọc annotation phải theo framework/phiên bản; không mang nguyên tên V2 áp cho mọi V4. Một input trên filter bar không phải bằng chứng dịch vụ extraction tương ứng hỗ trợ trường đó. [5]

Phép thử cần bao gồm:

- Trường hiện trong metadata có thực sự có giá trị trong response được chọn không?
- Request có bị từ chối, bị thay mặc định hay bị connector xử lý khác không?
- Server có trả continuation link/token không; có lấy đủ đến điều kiện kết thúc không?
- Giá trị có dấu, chuỗi có số 0 đầu, ngày và decimal có được giữ qua các trang không?
- Cùng request qua đúng tài khoản tích hợp có trả đúng phạm vi đã cấp không?

Không tự bỏ một điều kiện bắt buộc hoặc tăng quyền chỉ để API trả HTTP thành công. Một lỗi “unsupported filter” là thông tin cần thiết để chọn phương án khác, không phải lời mời âm thầm tải toàn bộ.

### 3.4. Giới hạn trường còn là giới hạn quyền

CDS DCL có phạm vi áp dụng theo entity và đường đọc. SAP nêu rằng không có sự kế thừa tự động access control của entity nguồn khi đọc entity bọc. Bởi vậy, biết một view bên dưới có DCL không đủ để kết luận mọi wrapper và tuyến extraction được bảo vệ giống nhau. Phải kiểm chứng chính entry entity và danh tính dự kiến. [6]

Tại Datasphere, kiểm soát dữ liệu đã ingest cần thiết kế quyền của space, object và consumer; data access control là cơ chế row-level có phạm vi thực thi cần hiểu rõ. Người có đặc quyền trong space không phải tài khoản kiểm thử end-user tương đương SAC. Không dùng một filter trên story làm hàng rào duy nhất cho dữ liệu raw rộng hơn. [7]

Bài không hướng dẫn sửa role hay gọi một giao diện để vượt hạn chế. Nếu thiếu quyền cho phạm vi được yêu cầu, ghi BLOCKED, giữ bằng chứng phù hợp và nhờ đúng chủ quản xử lý theo quy trình đã duyệt.

### 3.5. Luồng cổng kiểm chứng trường và điều kiện

```mermaid
flowchart TD
    A["Chốt nguồn, tuyến đọc, danh tính và câu hỏi báo cáo"] --> B["Lập danh mục trường và điều kiện có kiểu"]
    B --> C{"Đủ trường và toán tử được hỗ trợ?"}
    C -->|Không| D["HOLD: đánh giá tuyến hoặc phạm vi khác được phép"]
    D --> B
    C -->|Có| E["Đọc initial qua đúng tuyến và chốt tập khóa"]
    E --> F{"Đúng khóa, đơn vị, biên ngày và null?"}
    F -->|Không| G["FAIL: giữ bằng chứng, sửa đúng nguyên nhân"]
    G --> B
    F -->|Có| H["Thử dòng đi vào, đi ra, đến muộn và chạy lại"]
    H --> I{"Trạng thái đích đúng hợp đồng?"}
    I -->|Không| G
    I -->|Có| J["Thử đọc và export theo quyền người tiêu thụ"]
    J --> K{"Đúng phạm vi trên mọi đường đã thử?"}
    K -->|Không| G
    K -->|Có| L["Ký đúng phạm vi bằng chứng và công bố giới hạn"]
```

Luồng này không cho phép chuyển thẳng từ schema hợp lệ sang kết luận đầy đủ. Cổng initial bắt lỗi R10/R11 bị mất dù tổng khớp; cổng cập nhật bắt membership cũ của R02; cổng quyền tách danh tính ingest khỏi người xem. Các vòng quay lại chỉ là yêu cầu sửa thiết kế và thử lại trên môi trường được phép, không phải chỉ dẫn reset hay sửa hệ thống nguồn đang vận hành.

## 4. Ví dụ hoàn chỉnh: chốt trường và filter bằng chứng từ

### 4.1. Đầu vào và giới hạn của tình huống

Dưới đây là **fixture học tập tự thiết kế**, không phải tên CDS chuẩn hay bản ghi SAP thật. Các tên Status, RowID và PROFIT_SCOPE_V1 là mã logic của bài. Giả định hồ sơ kỹ thuật của tuyến đã xác minh edition/release, nguồn được phát hành, quyền tích hợp và các khả năng đọc cần dùng. Khi triển khai thật phải điền định danh đó bằng bằng chứng thật; bài không nhận đã chạy một tenant SAP.

Hệ thống nguồn logic `EDU_S4`, Client `100`. Khóa dòng của **riêng fixture này** là:

```text
(SourceSystem, Client, Ledger, CompanyCode,
 FiscalYear, AccountingDocument, LedgerLineItem)
```

FiscalYear là `2027`, LedgerLineItem là `001` cho mọi dòng bên dưới. RowID chỉ giúp trình bày, không thay khóa. R07 và R08 cố ý dùng cùng số chứng từ với R01 để phát hiện việc bỏ công ty hoặc ledger. Số chứng từ là chuỗi, không bỏ số 0 đầu.

**Contract hai tầng:**

- **INTAKE_V1:** chỉ lấy CompanyCode thuộc 1000/2000, Ledger 0L, PostingDate từ 01/01/2027 đến trước 01/02/2027; giữ mọi Status, ProfitCenter và mã tiền trong tập đó. Danh tính tích hợp được phép đọc tập này vào vùng quản trị bị giới hạn.
- **REPORT_V1:** trên dữ liệu đầy đủ của INTAKE_V1, chọn CompanyCode 1000, Status POSTED, ProfitCenter thuộc P10/P20, DocumentCurrency EUR. Measure là `SignedAmount` tiền chứng từ; không quy đổi hoặc gộp USD.
- ProfitCenter P30 là giá trị hợp lệ nhưng ngoài REPORT_V1. Nếu ProfitCenter thiếu, không được đoán rằng ngoài phạm vi; phải đưa vào cổng chất lượng để quyết định tính đầy đủ.
- Dấu tiền đã chuẩn hóa trong `SignedAmount`; không áp thêm debit/credit lần hai.
- Trong ca chuẩn, ledger/công ty/ngày thuộc intake không đổi sau khi tạo. Đây là **giả định có kiểm thử của fixture**, không phải lời bảo đảm cho mọi chứng từ SAP.
- T0 và T1 là hai trạng thái nhất quán phục vụ đối chiếu. Cơ chế lấy được ranh giới dữ liệu và áp after-image phải được nghiệm thu riêng trên tuyến; không tạo tính nhất quán chỉ bằng cách ghi một timestamp lên file.

### 4.2. Bảng chứng từ T0

| RowID | AccountingDocument | Công ty | Ledger | PostingDate | Status | ProfitCenter | SignedAmount | Tiền |
|---|---|---|---|---|---|---|---:|---|
| R01 | 0000000101 | 1000 | 0L | 2027-01-01 | POSTED | P10 | 100.00 | EUR |
| R02 | 0000000102 | 1000 | 0L | 2027-01-10 | POSTED | P20 | 60.00 | EUR |
| R03 | 0000000103 | 1000 | 0L | 2027-01-15 | POSTED | P10 | -20.00 | EUR |
| R04 | 0000000104 | 1000 | 0L | 2027-01-20 | PARKED | P10 | 40.00 | EUR |
| R05 | 0000000105 | 1000 | 0L | 2027-01-31 | POSTED | P20 | 30.00 | EUR |
| R06 | 0000000106 | 1000 | 0L | 2027-02-01 | POSTED | P10 | 80.00 | EUR |
| R07 | 0000000101 | 2000 | 0L | 2027-01-10 | POSTED | P20 | 200.00 | EUR |
| R08 | 0000000101 | 1000 | 2L | 2027-01-10 | POSTED | P10 | 100.00 | EUR |
| R09 | 0000000109 | 1000 | 0L | 2027-01-22 | POSTED | P30 | 25.00 | EUR |
| R10 | 0000000110 | 1000 | 0L | 2027-01-23 | POSTED | P10 | 15.00 | EUR |
| R11 | 0000000111 | 1000 | 0L | 2027-01-23 | POSTED | P10 | -15.00 | EUR |
| R12 | 0000000112 | 1000 | 0L | 2027-01-24 | POSTED | P10 | 10.00 | USD |

INTAKE_V1 loại R06 do biên ngày và R08 do ledger. Kết quả đúng ở T0:

```text
10 dòng vật lý, 10 khóa duy nhất
Tập: R01,R02,R03,R04,R05,R07,R09,R10,R11,R12
EUR: 470.00 dương + (-35.00 âm) = 435.00 EUR
USD: 10.00 USD
Công ty 1000: 235.00 EUR và 10.00 USD
Công ty 2000: 200.00 EUR
```

REPORT_V1 còn sáu dòng R01/R02/R03/R05/R10/R11:

```text
P10: 100 - 20 + 15 - 15 = 80.00 EUR
P20: 60 + 30 = 90.00 EUR
Tổng: 170.00 EUR
Tổng dương: 205.00 EUR; tổng âm: -35.00 EUR
```

Nếu mất cả R10 và R11, tổng vẫn 170 nhưng chỉ còn bốn dòng. Nếu gộp Amount mà bỏ currency, phép cộng số có thể cho 445 ở intake hoặc 180 ở report chưa lọc tiền. Cả hai không phải tổng EUR hợp lệ.

### 4.3. Danh mục trường đã chọn cho tình huống

| Nhóm | Trường giữ ở raw/đích kiểm chứng | Căn cứ giữ |
|---|---|---|
| Khóa | SourceSystem, Client, Ledger, CompanyCode, FiscalYear, AccountingDocument, LedgerLineItem | Phân biệt R01/R07/R08 và cập nhật đúng dòng |
| Đo lường | SignedAmount, DocumentCurrency | Tính tiền có dấu, tách EUR/USD |
| Phạm vi | PostingDate, Status, ProfitCenter | Tái hiện điều kiện V1 và dịch chuyển T1 |
| Thay đổi | Metadata thay đổi mà tuyến thực sự cấp, cùng run/snapshot reference | Áp bản mới, chạy lại và truy vết; không tự suy từ PostingDate |
| Bảo vệ | CompanyCode và định danh liên quan trong policy đã duyệt | Kiểm thử quyền cho từng consumer |

Không cần mang mô tả tự do của mọi chứng từ vào fixture. Không bỏ Status chỉ vì report cuối luôn POSTED: INTAKE_V1 cố ý giữ cả PARKED để có thể quan sát chuyển trạng thái tại T1.

Danh mục này là đầu ra thiết kế của bài, không khẳng định mọi connector trả metadata thay đổi cùng tên hay cùng định dạng. Trường nào tuyến không cung cấp phải có cách xử lý được hỗ trợ hoặc giới hạn đã chấp nhận trước triển khai.

### 4.4. Biểu thức chuẩn để tính oracle, không phải cấu hình dùng chung

Đoạn sau biểu diễn **logic đối chiếu** theo SQL; `EDU_SOURCE_T0` là quan hệ fixture, không phải tên object SAP thật. Chỉ chuyển thành cú pháp connector sau khi kiểm tra khả năng hỗ trợ. Không chạy truy vấn vào nguồn thật từ ví dụ này.

```sql
SELECT SourceSystem, Client, Ledger, CompanyCode,
       FiscalYear, AccountingDocument, LedgerLineItem,
       PostingDate, Status, ProfitCenter,
       SignedAmount, DocumentCurrency
FROM EDU_SOURCE_T0
WHERE CompanyCode IN ('1000', '2000')
  AND Ledger = '0L'
  AND PostingDate >= DATE'2027-01-01'
  AND PostingDate <  DATE'2027-02-01';
```

Phần report áp trên trạng thái intake đã nghiệm thu:

```sql
SELECT ProfitCenter, DocumentCurrency, SUM(SignedAmount) AS Amount
FROM EDU_INTAKE_CURRENT
WHERE CompanyCode = '1000'
  AND Status = 'POSTED'
  AND ProfitCenter IN ('P10', 'P20')
  AND DocumentCurrency = 'EUR'
GROUP BY ProfitCenter, DocumentCurrency;
```

Mệnh đề lọc trên **không tự giải quyết null**. Trước khi phát hành, kiểm tra các trường bắt buộc trong tập có khả năng thuộc phạm vi. Nếu R09 bị mất ProfitCenter, không được để WHERE tự loại nó rồi kết luận dữ liệu đầy đủ. Nếu nguồn chỉ expose tập đã lọc và không cho kiểm số dòng lỗi, phải ghi giới hạn và chọn phương án kiểm chứng khác; không bịa rằng đã đếm được null ở ngoài response.

### 4.5. T1: trường lọc thay đổi và dòng đến muộn

T1 bắt đầu từ T0, giữ nguyên các dòng khác và áp đúng ba thay đổi:

| Thay đổi | Trước | Sau | Ý nghĩa đối với REPORT_V1 |
|---|---|---|---|
| R02 đổi ProfitCenter | POSTED/P20/60 EUR | POSTED/P30/60 EUR | Rời tập report, không phải xóa nghiệp vụ |
| R04 đổi Status | PARKED/P10/40 EUR | POSTED/P10/40 EUR | Đi vào tập report, cùng khóa cũ |
| Thêm R13 | Chưa có | Công ty 1000, 0L, năm 2027, chứng từ 0000000113/dòng 001; PostingDate 2027-01-12; POSTED/P20/50 EUR | Dòng mới đến muộn cho kỳ đang xét |

R13 có cùng SourceSystem/Client với bảng T0. Nó có PostingDate cũ nhưng được đưa vào nguồn sau T0; do đó dùng ngày ghi sổ làm watermark thay đổi có thể bỏ sót nó.

Ở T1, intake đúng có 11 dòng/11 khóa, **485 EUR và 10 USD**. REPORT_V1 có bảy khóa R01/R03/R04/R05/R10/R11/R13:

```text
P10: 100 - 20 + 40 + 15 - 15 = 120.00 EUR
P20: 30 + 50 = 80.00 EUR
Tổng: 200.00 EUR; dương 235.00; âm -35.00
Bridge T0 → T1: 170 - 60 + 40 + 50 = 200.00 EUR
```

Đích report đã lọc ở nguồn có thể sai nếu không xử lý được bản ghi rời phạm vi. Ví dụ, giữ R02 cũ trong khi đã nhận R04 và R13 sẽ cho **260 EUR**. Nếu bỏ R02 đúng nhưng không nhận chuyển trạng thái R04, kết quả chỉ **160 EUR**. Đây là các biến thể độc lập, không cộng hai sai lệch để tạo một ca không được định nghĩa.

Thiết kế mẫu chọn intake rộng hơn **trong phạm vi đã được phép**, giữ các trường thay đổi và lọc report trên trạng thái hiện tại. Quyết định này giúp quan sát cả R02 lẫn R04, nhưng vẫn cần chứng minh tuyến nhận after-image và áp đúng theo khóa. Nó không tự khắc phục một nguồn không phát thay đổi, không cung cấp độ đầy đủ, hoặc ngày/công ty có thể chuyển ra ngoài intake mà đích không biết.

### 4.6. Bốn quyết định thiết kế và sản phẩm bàn giao

1. **Giữ khóa đầy đủ và tiền đi cùng currency.** R01/R07/R08 chứng minh khóa rút gọn có thể xung đột; R12 chứng minh Amount đơn lẻ không tự có nghĩa.
2. **Tách intake với lát cắt report dễ thay đổi.** R02/R04 chứng minh Status/ProfitCenter có thể đi qua biên. Chỉ lọc sớm khi đã có contract và phép thử xử lý membership chính xác.
3. **So tập khóa, giá trị theo khóa và nhóm trước khi ký tổng.** R10/R11 triệt tiêu nên tổng 170 không phát hiện mất hai dòng.
4. **Đóng băng phiên điều kiện trong bằng chứng.** Tổng 200 của T1 chỉ tái hiện được nếu biết INTAKE_V1, REPORT_V1, T1 và danh tính/đường đọc. Đổi điều kiện không được tiếp tục mang nhãn V1.

Phiếu bàn giao logic `FIELD-FILTER-V1` gồm ma trận trường ở mục 4.3, hai biểu thức có kiểu ở mục 4.4, bảng khóa T0/T1, bridge và các ca độc lập. Kết luận mẫu là **PASS phần kiểm chứng fixture** khi đủ dữ kiện bên trên khớp, không phải tuyên bố đã nghiệm thu runtime SAP.

| Cổng nghiệm thu | Điều kiện và thao tác | Kết quả bắt buộc |
|---|---|---|
| G1 — phạm vi cột | So schema qua đúng connection với danh mục trường | Đủ khóa, tiền–currency và trường lọc; không tự tạo giá trị thay cột thiếu |
| G2 — initial | Áp intake lên T0 rồi so tập và tiền | 10 khóa, 435 EUR/10 USD, loại đúng R06/R08 |
| G3 — report | Áp REPORT_V1 tại T0 | 6 khóa, P10 80/P20 90, tổng 170 EUR |
| G4 — cập nhật | Áp ba thay đổi T1 qua cơ chế đã chọn | Raw 11 khóa; report 7 khóa/200 EUR; R02 raw còn nhưng ngoài report |
| G5 — chạy lại | Nhận lại cùng thay đổi T1 theo contract của tuyến | Không có R04/R13 thứ hai, vẫn 11 khóa intake/200 EUR report |
| G6 — ngoại lệ | Bản thử độc lập làm R09 mất ProfitCenter | Phát hiện không thể phân loại; không công bố “170 EUR đầy đủ” bằng việc lặng lẽ bỏ null |
| G7 — quyền | Đọc bằng U1000 chỉ được công ty 1000 tại tuyến tiêu thụ được bảo vệ | Không có R07; không lộ 435 EUR tổng raw qua export; dữ liệu USD vẫn tách riêng nếu được xem |

Nếu G1 thiếu DocumentCurrency, chặn ký measure EUR; không tự gán EUR cho R12. Nếu G4 trả 260, lưu R02 cũ và dấu vết cập nhật để phân tích membership/áp bản ảnh, sửa thiết kế được hỗ trợ rồi chạy lại T0→T1. Nếu G7 thất bại, giữ lỗi phân quyền riêng, không giấu cột hoặc chỉ bỏ filter control ở giao diện để chữa.

**Bản kết luận đã điền của `FIELD-FILTER-V1`.** Bảng sau là quan sát **giả lập từ fixture**, dùng để minh họa cách nghiệm thu, không phải kết quả đã chạy trên SAP. Người phụ trách tích hợp xác nhận schema và hợp đồng nhận thay đổi; người kiểm thử tính oracle rồi đối chiếu; chủ dữ liệu/phân quyền xác nhận giới hạn truy cập. Đây là phân công học tập, không phải tên role SAP chuẩn.

| Lần thử/cổng | Quan sát giả lập | Quyết định và bằng chứng cần giữ |
|---|---|---|
| G2/G3 tại T0 | Intake đủ 10 khóa, 435 EUR và 10 USD; report đủ sáu khóa, P10 80/P20 90 | PASS phần initial của fixture; giữ cả tập khóa và tổng dương/âm, không chỉ số 170 |
| G4 lần đầu | Intake đã có R02=P30 nhưng report còn R02, tám khóa/260 EUR | FAIL membership report; chưa ký cập nhật, giữ trạng thái R02 ở cả hai tầng để xác định lỗi predicate/current |
| G4-R sau sửa | Giữ R02=P30/60 ở intake; report loại R02 và có R04/R13, bảy khóa/200 EUR | PASS retest G4 của fixture; giữ quan sát trước/sau, mapping/predicate đã sửa và revision, không ghi amount R02=0 |
| G5 sau retest | Nhận lại cùng thay đổi, intake vẫn 11 khóa; report vẫn bảy khóa/200 EUR | PASS chạy lại của fixture khi giá trị theo từng khóa cũng không đổi; chưa chứng minh mọi tình huống phục hồi ngoài bộ thử |
| G6 độc lập tại T0 | R09 có ProfitCenter thiếu; phần đã biết của report vẫn 170 EUR | PASS hành vi cổng chỉ khi chặn chứng nhận tổng đầy đủ và giữ ngoại lệ R09; dữ liệu lỗi vẫn NOT_CERTIFIED, không biến thành tổng hợp lệ |
| G7 tại T0, U1000 | Không có R07; phạm vi intake được phép gồm chín khóa/235 EUR và 10 USD; report sáu khóa/170 EUR | PASS phần quyền của fixture khi cả đường đọc và export giữ đúng phạm vi; không dùng tổng rộng quyền 435 EUR làm oracle của U1000 |

Phiếu chỉ cho phép chuyển thiết kế này sang kiểm thử tích hợp có bằng chứng thật. Muốn ký runtime, phải thay các quan sát giả lập bằng run/query/connection, danh tính, schema, tập khóa và kết quả thực tế của đúng tuyến; bổ sung bằng chứng pushdown hoặc hiệu năng nếu yêu cầu có hai điều đó. Nếu G4-R chưa đạt hoặc một đường export của G7 chưa thử, giữ phần ấy FAIL/HOLD, không lấy PASS của G2/G3 để ký thay.

## 5. Bộ phép thử cho điều kiện và thay đổi phạm vi

### 5.1. Đừng bắt đầu bằng thử thật nhiều dòng

Một bộ nhỏ có dữ kiện đối chứng tốt hơn một triệu dòng không biết đáp án. Chọn ít nhất:

- Giá trị thỏa và không thỏa từng điều kiện.
- Hai cột mà AND/OR cho kết quả khác nhau.
- Một dòng sát biên đầu và một dòng đúng biên cuối.
- Hai khóa chỉ khác một thành phần thường bị bỏ.
- Một trường null và một giá trị ngoài danh mục nhưng hợp lệ.
- Hai dòng triệt tiêu tổng.
- Một dòng chuyển vào và một dòng chuyển ra phạm vi.

Nếu có nhiều điều kiện, giữ các ca một biến độc lập trước. Sau đó mới thêm ca kết hợp để phát hiện tương tác. Mỗi ca lưu request/cấu hình đã thực thi, không chỉ điều kiện người thử dự định gõ.

### 5.2. Ma trận ca có số kỳ vọng

Các ca dưới đây độc lập trừ khi cột đầu vào nêu T1. Không cộng các delta của chúng.

| Ca | Đầu vào/thay đổi kiểm thử | Kết quả đúng hoặc dấu hiệu phải bắt |
|---|---|---|
| T01 | INTAKE_V1, T0 | 10 dòng/10 khóa, 435 EUR và 10 USD |
| T02 | REPORT_V1, T0 | 6 dòng/6 khóa, 170 EUR, P10 80/P20 90 |
| T03 | Đổi biên cuối intake thành bao gồm 01/02 | R06 lọt vào; report sai 250 EUR. Phải loại lại đúng biên |
| T04 | Bỏ Ledger khỏi điều kiện intake | R08 lọt vào; report sai 270 EUR. Tên chứng từ giống R01 không cho phép loại tùy ý |
| T05 | Dùng `(CompanyCode=1000 AND Status=POSTED AND ProfitCenter=P10) OR ProfitCenter=P20` trên intake T0, vẫn chọn EUR | R07 lọt vào nhánh OR; sai 370 EUR, có khóa công ty 2000 |
| T06 | Bỏ R10/R11 khỏi tập REPORT_V1 T0 | Vẫn 170 EUR nhưng chỉ 4 khóa; FAIL độ đầy đủ |
| T07 | Chỉ lấy SignedAmount > 0 trong report T0 | Sai 205 EUR; đã đổi định nghĩa measure có dấu |
| T08 | Không giữ currency và cộng mọi số của intake T0 | Số 445 không có đơn vị chung; không được ghi là EUR |
| T09 | Ca riêng: R09 ProfitCenter null tại T0 | Cổng phân loại FAIL/NOT_CERTIFIED; null không được coi là P30 |
| T10 | T0→T1 theo ba thay đổi chuẩn | Intake 11 khóa/485 EUR và 10 USD; report 7 khóa/200 EUR |
| T11 | T1 nhưng vẫn giữ R02 thuộc report | Sai 260 EUR; bắt lỗi rời phạm vi |
| T12 | T1 bỏ R02 đúng nhưng không đưa R04 vào report | Sai 160 EUR; bắt lỗi đi vào phạm vi |
| T13 | Chỉ nhận dòng có PostingDate sau ngày lớn nhất từng tải | Có thể mất R13 ngày 12/01; report thiếu 50, còn 150 EUR nếu hai cập nhật khác đúng |
| T14 | Chạy lại T1 | Kết quả trạng thái không đổi; không nhân khóa hoặc cộng after-image lần nữa |
| T15 | Đổi REPORT_V1 thành nhận thêm P30 ở T1, vẫn công ty 1000/POSTED/EUR | Tổng mới 285 EUR, 9 khóa; thêm R02 60 và R09 25. Đây là contract report V2 |
| T16 | Đọc bằng U1000 tại tầng tiêu thụ được bảo vệ | Không có R07, export và aggregate cùng phạm vi quyền; không dùng tài khoản tích hợp rộng quyền để thay ca này |

T03 dùng trường Date. Nếu object thật là timestamp, phải xác định BusinessZone, precision và hai instant biên trước khi chuyển điều kiện. Không ép DATE bằng chuỗi để làm một bộ lọc lỗi qua được parser.

### 5.3. Thay filter có thể cần dữ liệu lịch sử chứ không chỉ lần delta kế tiếp

Có ba tình huống khác nhau:

**Đổi lát cắt trên dữ liệu raw đã giữ đủ.** T15 có thể tính lại từ intake T1 vì P30 không bị loại ở tầng trước. Vẫn cần phiên bản REPORT_V2, kiểm quyền và bằng chứng số mới; không cần giả vờ có một sự kiện giao dịch +85.

**Mở rộng tập chưa từng trích xuất.** Ca riêng R14 là chứng từ công ty 1000, ledger 0L, năm 2026, số 0000000114/dòng 001; PostingDate 20/12/2026; POSTED/P10/70 EUR. Nó tồn tại trước T0, không có thay đổi mới. Nếu contract mới nhận thêm tháng 12, chỉ đổi cận ngày rồi chờ delta không chứng minh sẽ nhận R14. Với các dòng tháng 1 của T1 giữ nguyên, report mở rộng đúng là 270 EUR/8 khóa. Cần phương án backfill hoặc khởi tạo lại được hỗ trợ, giới hạn xuất bản và đối chiếu lịch sử; không tự chạy reset hệ thống thật theo ví dụ.

**Thu hẹp tập đã tồn tại ở đích.** Thay filter không đương nhiên xóa các dòng đã tải trước đó. Phải xác minh cơ chế retraction/rebuild của tuyến và ảnh hưởng tới bảng, model, bản đã công bố. Không suy “không còn được gửi” đồng nghĩa “không còn nằm ở đích”.

Trong cơ chế remote table được dẫn ở [3], thay điều kiện khi đã replicated có quy tắc vận hành riêng. Trong Data Services, tài liệu ODP source cũng mô tả yêu cầu khởi tạo lại khi đổi filter. Đó là hai ví dụ sản phẩm có phạm vi cụ thể; không lấy quy trình của Data Services áp nguyên cho replication flow khác. [8]

### 5.4. Trường lọc mutable phải được nghiệm thu như một phần của delta

Một dòng có thể rời tập vì sửa Status, tổ chức, ngày hoặc giá trị dimension, mà không có thao tác xóa vật lý. Vì vậy hồ sơ phải trả lời:

1. Sự kiện có mang đủ khóa để tìm bản cũ không?
2. Đích nhận được giá trị mới hay chỉ nhận các dòng còn thỏa filter?
3. Có tín hiệu hay cơ chế được hỗ trợ để bỏ bản cũ khỏi tập không?
4. Khi lọc sau một projection, các cột quyết định membership còn không?
5. Khi chạy lại hoặc nhận thay đổi lệch thứ tự, bản cũ có được làm sống lại không?
6. Nếu trường intake vốn cho là ổn định thực tế đổi, cổng nào chặn kết luận đầy đủ?

Đừng trả lời các câu này chỉ bằng từ “CDC”. CDC là khả năng kỹ thuật trong một tuyến có contract; nó không tự chứng nhận mọi điều kiện sau đó đều có semantics membership đúng.

## 6. Cách xử lý khi nguồn không đáp ứng điều kiện cần thiết

### 6.1. Chọn phương án, không âm thầm làm nhẹ yêu cầu

| Vấn đề đã chứng minh | Phương án cần đánh giá | Điều kiện trước khi chấp nhận |
|---|---|---|
| Có trường nhưng connector không cho filter cần thiết | Lấy tập rộng hơn đã được phép, lọc ở tầng dữ liệu đích | Phê duyệt phạm vi ingest, quyền raw, chi phí/độ trễ và tính đầy đủ |
| Không hỗ trợ OR phức tạp nhưng có các lát cắt tương đương | Tách các phần tải được hỗ trợ rồi hợp nhất có kiểm soát | Chứng minh hợp bằng tập mong muốn, giao phần không bị nhân và mọi phần cùng mốc phù hợp |
| Thiếu trường bắt buộc trong object | Nguồn khác được phát hành, API hay extension đúng công cụ/edition | Mapping/hạt/quyền và chế độ cập nhật mới đều được nghiệm thu |
| Filter trên trường thay đổi làm sai tập đích | Giữ membership ở tầng có đủ trạng thái, hoặc chọn cơ chế có xử lý vào/ra đã chứng minh | Chạy lại T0→T1 và ca sửa ngày/tổ chức; không chỉ initial |
| Điều kiện động không được cơ chế tải hỗ trợ | Tham số vận hành cố định theo lần chạy hoặc lọc động ở model thích hợp | Công bố rõ mốc đánh giá, kế hoạch dữ liệu hết cửa sổ và dữ liệu đến muộn |
| Endpoint không bảo đảm đầy đủ nhiều trang | Cơ chế snapshot/continuation được hỗ trợ hoặc chiến lược đối soát khác | Chứng minh tập khóa đầy đủ; chưa có thì HOLD, không nhận sample là full |

Tách hai công ty thành hai luồng chỉ tương đương một filter OR khi mỗi phần đủ dữ liệu, không chồng lấn ngoài thiết kế và không làm mất consistency của bản công bố. Nếu một phần thất bại, không công bố phần còn lại như tổng toàn bộ. Nếu nguồn không cho lấy rộng hơn theo quyền hoặc chính sách, phương án lấy rộng hơn bị loại dù thuận tiện kỹ thuật.

### 6.2. Hồ sơ kiểm chứng phải để người khác chạy lại được

Giữ một gói bằng chứng có quyền truy cập phù hợp, gồm:

- Edition/release, object/entity, connection và consumer thực sự đã thử.
- Phiên metadata và mapping nguồn–đích, các trường bắt buộc và kiểu.
- Giá trị từng tham số/filter, dấu ngoặc, date role/zone và revision contract.
- Danh tính hoặc vai trò thử đã được che thông tin nhạy cảm không cần thiết.
- Run/snapshot boundary, các trang/phần tải và dấu hiệu hoàn tất thực sự.
- Tập khóa kỳ vọng so với quan sát, count vật lý/unique, tiền theo currency, dương/âm và nhóm.
- Quan sát trước/sau sửa, điều kiện thử lại và giới hạn chưa chứng nhận.

Không gửi cả dump raw rộng quyền cho mọi người để chứng minh phép tính. Chia sẻ bằng chứng tối thiểu theo quyền, hoặc dẫn tới nơi lưu được kiểm soát. Hash/manifest giúp kiểm tính toàn vẹn nhưng không tự chứng minh nguồn đã đầy đủ hoặc user được phép xem.

### 6.3. Mẫu kết luận bàn giao có phạm vi

Một kết luận hữu ích nêu: contract nào, đối tượng nào, initial hay cập nhật, tập khóa nào và điều kiện nào còn chặn. Ví dụ học tập:

> FIELD-FILTER-V1 tái hiện đúng T0 và T1 trên fixture, bao gồm dòng rời/đi vào report, tiền khác mã và cặp triệt tiêu. Cho phép chuyển sang kiểm thử tích hợp của tuyến đã xác định. Chưa chứng nhận pushdown, hiệu năng sản xuất, mọi loại thay đổi nguồn hoặc quyền của người dùng chỉ từ phép tính này.

Khi thử thật, thay câu “fixture” bằng quan sát thực tế có dẫn chứng; không sao chép nhãn PASS sẵn. Nếu field bắt buộc thiếu, filter bị từ chối hoặc membership sai, ghi rõ FAIL/BLOCKED/HOLD theo quy trình của nhóm, không sửa định nghĩa measure để giữ nhãn đạt.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao sai hoặc hệ quả | Cách sửa có thể kiểm chứng |
|---|---|---|
| Chỉ giữ cột hiện trên dashboard | Mất khóa, currency và trạng thái cập nhật | Đối chiếu danh mục trường với mục đích tính/cập nhật/truy vết; chạy ca R01/R07/R08 |
| Coi input parameter là một filter bỏ qua được | Có thể đổi công thức, ngày chốt hoặc không chạy được tuyến | Chốt semantics và khả năng của object/consumer; chọn tuyến phù hợp, không âm thầm bỏ đầu vào |
| Mang giới hạn remote table áp cho replication flow | Hai cơ chế có contract khác nhau | Ghi chính xác loại tích hợp và dẫn đúng tài liệu, thử qua đúng đường chạy |
| Bỏ dấu ngoặc khi ghép OR | R07 có thể lọt vào dù công ty bị giới hạn | Viết biểu thức chuẩn và dùng T05 kiểm tập khóa, không chỉ UI |
| Chỉ so tổng tiền | R10/R11 mất nhưng tổng không đổi | So count, unique key, chênh tập khóa và amount từng khóa |
| Cộng mọi amount rồi gắn EUR | R12 USD bị trộn với EUR | Giữ amount–currency, tách nhóm hoặc quy đổi theo contract riêng |
| Để WHERE loại null rồi ký đầy đủ | Không biết dòng thiếu trường có thuộc tập không | Cổng chất lượng trước công bố; giữ ngoại lệ theo khóa và quyền |
| Dùng PostingDate làm thời điểm thay đổi | R13 đến muộn có thể không được đọc | Dùng cơ chế thay đổi được hỗ trợ và ca dữ liệu đến muộn |
| Không thử trường chuyển ra khỏi filter | Bản cũ R02 có thể tồn tại vĩnh viễn ở đích | Ca T11 và quan sát raw/current/report để xác minh xử lý membership |
| Đổi phạm vi rồi chỉ chờ delta | Dòng cũ chưa thay đổi có thể không bao giờ được gửi | Kế hoạch backfill/reinitialization đúng tuyến, đối chiếu trước công bố |
| Xem filter là phân quyền | Raw hoặc export có thể lộ công ty khác | Nghiệm thu quyền ở các đường tiêu thụ và hạn chế quyền vùng raw |
| Preview hoặc HTTP thành công được coi là full | Có thể mới là một trang, sample hoặc dữ liệu khác mốc | Xác minh điều kiện kết thúc, manifest/tập khóa và danh tính thực thi |

## Bài thực hành

Các bài độc lập. Dùng fixture và contract đã nêu; không cộng các ca lỗi với nhau trừ khi đề yêu cầu.

### Bài 1. Chốt danh mục cột tối thiểu

Một đề xuất projection chỉ gồm AccountingDocument, SignedAmount, PostingDate và ProfitCenter. Hãy chỉ ra ít nhất sáu thông tin cần bổ sung hoặc xác minh. Nêu hai va chạm có thể xảy ra với R01/R07/R08 và một phép cộng không hợp lệ nếu bỏ đơn vị tiền. Trường nào cần giữ để quan sát thay đổi R04?

### Bài 2. Bắt lỗi tổ hợp điều kiện

Trên intake T0, người thiết kế chọn EUR rồi dùng:

```text
(CompanyCode = 1000 AND Status = POSTED AND ProfitCenter = P10)
OR ProfitCenter = P20
```

Tính tổng trả về, khóa ngoài REPORT_V1 và chênh lệch so với 170 EUR. Viết lại điều kiện bằng nhóm logic rõ ràng. Tổng đúng có đủ để kết luận user chỉ thấy dữ liệu được phép không?

### Bài 3. Đối chiếu cập nhật và chạy lại

Tại T1, một đích cho 260 EUR. Kết quả có R01/R02/R03/R04/R05/R10/R11/R13; R02 vẫn được coi thuộc report dù raw đã có P30. Hãy lập bridge từ kết quả sai về 200, nêu tầng cần kiểm tra và viết một ca kiểm thử chạy lại không cộng thêm tiền. Đừng sửa amount R02 thành 0 vì bản thân nghiệp vụ vẫn còn 60 EUR ở P30.

### Bài 4. Tổng khớp nhưng trường và dòng sai

Một lần export REPORT_V1 T0 chỉ có R01/R02/R03/R05, tổng 170 EUR. Một bản intake khác có đủ mười khóa nhưng bỏ DocumentCurrency, công bố 445 EUR. Hãy đánh giá hai bản và nêu bằng chứng phải bổ sung. Với tài khoản U1000, có được dùng tổng raw toàn bộ 435 EUR để làm số kỳ vọng quyền không?

### Bài 5. Mở rộng phạm vi có và không có raw lịch sử

Tại T1, yêu cầu A thêm P30 vào report; yêu cầu B giữ profit center cũ nhưng mở thêm tháng 12 với R14 70 EUR đã mô tả. Tính kết quả và số khóa của từng yêu cầu độc lập. Yêu cầu nào có đủ dữ liệu trong intake T1, yêu cầu nào cần phương án lấy lịch sử? Viết điều kiện chặn công bố nếu một phần tải lịch sử thất bại.

### Bài 6. Ngoại lệ null và source filter không được hỗ trợ

Ca riêng tại T0: R09 mất ProfitCenter. Truy vấn REPORT_V1 vẫn trả 170 EUR. Connector lại không hỗ trợ một biểu thức loại trừ mà nhóm muốn thêm. Hãy tách hai vấn đề, nêu điều kiện để chọn lấy rộng hơn rồi lọc tại đích, và viết một tiêu chí nghiệm thu cho null mà không tự gán P30 hay tăng quyền.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Cần giữ/xác minh hệ thống nguồn, client, Ledger, CompanyCode, FiscalYear, LedgerLineItem theo hạt nguồn, Status và DocumentCurrency, đồng thời cơ chế định danh thay đổi/run phù hợp. AccountingDocument đơn lẻ làm R01/R07 trùng khác công ty; ngay cả thêm CompanyCode vẫn không phân biệt R01/R08 khác ledger. Bỏ mã tiền có thể cộng 435 EUR với 10 USD thành số 445 không có đơn vị chung. Status cần để R04 từ PARKED sang POSTED; phải giữ khóa để thay đúng dòng thay vì thêm giao dịch mới.

**Bài 2.** Nhánh P20 nhận cả R07 công ty 2000. Tổng sai 370 EUR, chênh +200. Điều kiện chuẩn: `CompanyCode='1000' AND Status='POSTED' AND (ProfitCenter='P10' OR ProfitCenter='P20') AND DocumentCurrency='EUR'`, sau intake chuẩn. So khóa cho thấy lỗi ngay cả nếu một bộ số khác tình cờ triệt tiêu. Quyền cần ca danh tính/đường tiêu thụ riêng; một request lọc đúng không chứng minh bảo mật tổng thể.

**Bài 3.** Bridge là 260−60=200; R02 không còn trong tập report nhưng vẫn là raw P30/60. Kiểm trạng thái current của R02, mapping trường và predicate ở report; nếu raw chưa cập nhật thì kiểm tuyến áp after-image trước. Tiêu chí: Given T1 đã có 11 khóa intake và report bảy khóa/200 EUR, When nhận lại cùng gói thay đổi theo contract chạy lại, Then giữ đúng các khóa/trạng thái đó, không có bản R04/R13 thứ hai, R02 raw còn P30 và ngoài report. Không ghi 0 hoặc xóa tiền gốc để chữa membership.

**Bài 4.** Bản export đầu mất R10/R11; tổng 170 không đổi nhưng chỉ bốn khóa, thiếu lịch sử dòng dương/âm. Phải khôi phục đủ sáu khóa và kiểm giá trị mỗi khóa; tổng dương đúng là 205, âm -35. Bản intake thứ hai trộn 435 EUR và 10 USD; phải phục hồi currency từ nguồn có thẩm quyền và tách tổng. U1000 chỉ được company 1000; raw được phép của người này ở T0 là chín khóa, 235 EUR và 10 USD, còn report là sáu khóa/170 EUR. Không lấy 435 EUR của hai công ty làm kỳ vọng quyền cho U1000.

**Bài 5.** A: REPORT_V2 tại T1 là 200+60+25=285 EUR, chín khóa; có thể tính từ raw đã giữ đủ, sau khi chốt định nghĩa/quyền. B: 200+70=270 EUR, tám khóa; R14 tháng 12 chưa có trong intake T1, cần lấy lịch sử bằng phương án được hỗ trợ và không ghi đè bản cũ tùy ý. Tiêu chí: Given bản mở rộng cần cả tháng 12 và tháng 1, When phần lịch sử chưa hoàn tất/không đối chiếu được R14, Then không công bố 200 hay một subtotal như tổng đầy đủ R2, giữ bản đã phát hành đúng phạm vi trước cùng cảnh báo tình trạng.

**Bài 6.** R09 null là vấn đề đủ dữ liệu để phân loại; 170 chỉ là phần đã biết thỏa predicate, chưa chứng nhận đầy đủ theo contract. Giới hạn biểu thức là vấn đề khả năng của tuyến, không sửa bằng cách gán P30. Lấy rộng hơn chỉ được xem xét nếu phạm vi đã được cho phép, vùng raw bảo vệ phù hợp, field/filter đích đủ nghĩa, chi phí/độ trễ chấp nhận và có phép thử đầy đủ. Tiêu chí: Given R09 trong intake có ProfitCenter thiếu, When kiểm dữ liệu trước phát hành, Then ghi lỗi gắn đúng khóa, không tự gán giá trị và không công bố tổng mới đầy đủ; sau khi nguồn được sửa theo quy trình thì tạo run mới, đối chiếu lại tập/nhóm/tổng. Không tự mở quyền hoặc bỏ filter bắt buộc để qua lỗi connector.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một cột có trong CDS chưa đủ chứng minh consumer có thể lọc theo cột ấy?
2. Khác biệt giữa projection, input parameter và filter tải là gì?
3. Vì sao filter đúng logic chưa chứng minh được pushdown?
4. Có thể dùng quy tắc filter của remote table cho mọi replication flow không?
5. Vì sao thay trạng thái có thể cần xử lý giống rời/đi vào tập, dù không xóa chứng từ?
6. Vì sao mở rộng cận ngày rồi chờ delta có thể vẫn thiếu dữ liệu?
7. Vì sao danh tính tích hợp và U1000 không có cùng số kỳ vọng quyền?

<details>
<summary>Mở gợi ý tự kiểm tra</summary>

1. Phải qua entry object/giao diện cụ thể, projection, metadata, giới hạn kiểu/toán tử và danh tính; mỗi tầng có thể giới hạn khác nhau. Cần request thử cùng tuyến.
2. Projection chọn/ánh xạ cột; parameter cung cấp đầu vào có thể tác động phép tính; filter tải hạn chế tập dòng của tuyến. Chúng không tự thay nhau hoặc thay authorization.
3. Cùng kết quả có thể được lọc sau khi truyền dữ liệu. Cần log/trace/quan sát được hỗ trợ nếu yêu cầu chứng minh vị trí xử lý hoặc lượng đọc.
4. Không. Cơ chế, adapter, object, target và phiên bản khác nhau; phải dùng tài liệu và phép thử phù hợp.
5. Predicate phụ thuộc trường thay đổi: R04 đi vào, R02 đi ra. Đích phải phản ánh trạng thái mới, không giữ membership cũ vì không thấy delete vật lý.
6. Dòng cũ ngoài phạm vi chưa thay đổi có thể không có sự kiện mới. R14 cần lịch sử; một delta chạy xanh không chứng minh đã backfill.
7. Tài khoản tích hợp được cấp quyền cho ingest rộng hơn vào vùng quản trị, còn U1000 chỉ đọc công ty 1000 theo policy. Report, export và aggregate phải giữ đúng phạm vi người tiêu thụ; không lấy kết quả rộng quyền để ép khớp.

</details>

## Checklist nghiệm thu trường và bộ lọc nguồn

- [ ] Có định danh edition/release, object, interface, connection, consumer và load mode thực tế.
- [ ] Danh mục trường phân biệt tên kỹ thuật, nhãn, ngữ nghĩa, kiểu và khả năng expose.
- [ ] Khóa đúng hạt, đủ phân biệt hệ thống/client/ledger/công ty/năm/dòng khi cần.
- [ ] Measure luôn giữ đơn vị/currency, dấu và precision phù hợp.
- [ ] Date role, zone nếu là timestamp, hai biên và điều kiện bao gồm/loại trừ được chốt.
- [ ] Projection, parameter, filter tải, filter report và quyền được ghi riêng.
- [ ] Toán tử, dấu ngoặc AND/OR và kiểu literal được kiểm qua đúng connector.
- [ ] Null/initial và giá trị chưa ánh xạ không bị bỏ ngầm để ký dữ liệu đầy đủ.
- [ ] Có bằng chứng lấy đủ trang/phần và ranh giới dữ liệu, không chỉ preview.
- [ ] Initial so cả count vật lý, unique key, tập khóa, giá trị theo khóa và tổng theo tiền.
- [ ] Cập nhật thử được trường đi vào/ra phạm vi, dòng muộn và chạy lại.
- [ ] Đổi filter có phương án lịch sử/retraction được hỗ trợ và phiên contract mới.
- [ ] Có ca đúng/sai quyền ở các đường tiêu thụ, không coi filter UI là bảo mật.
- [ ] Giới hạn thiếu field/filter/pushdown được công bố cùng chủ xử lý và điều kiện chấp nhận.
- [ ] Kết luận phân biệt kiểm chứng fixture với quan sát runtime SAP thật.

## Tài liệu tham khảo

Các nguồn SAP dưới đây dùng để xác minh khả năng và giới hạn sản phẩm. Các hợp đồng, RowID, số tiền, ca độc lập và hồ sơ nghiệm thu trong bài là thiết kế học tập; không phải đặc tả được sao chép của một CDS/API chuẩn. Luôn chọn đúng phiên bản tài liệu cho hệ thống triển khai.

1. [SAP Help — Creating a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/25e2bd7a70d44ac5b05e844f9e913471.html): projection, mapping/filter, load type và giới hạn input parameter trong phạm vi replication flow.
2. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): đối chiếu khả năng theo tổ hợp connection, nguồn, đích và kiểu tải; không suy từ tên sản phẩm chung.
3. [SAP Help — Restrict Remote Table Data Loads](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/bd1ece5c9f78444c87708ef11eed0a31.html?locale=en-US&state=PRODUCTION&version=cloud): cột không được loại, phạm vi filter, toán tử và điều kiện thay filter của remote table; đọc đủ giới hạn theo adapter/kiểu dữ liệu.
4. [SAP Help — APIs on SAP Business Accelerator Hub, SAP S/4HANA Cloud Public Edition](https://help.sap.com/docs/sap_s4hana_cloud/0f69f8fb28ac4bf48d2b57b9637e81fa/1e60f14bdc224c2c975c8fa8bcfd7f3f.html): metadata/schema và system query options để kiểm tra API được dùng.
5. [SAP Help — OData V2 Model, SAPUI5 1.120](https://help.sap.com/docs/SAPUI5/3f47ec0c79a547aeaa23090b74c9520c/6c47b2b39db9404582994070ec3d57a2.html?version=1.120): ví dụ ánh xạ SAP OData V2 annotations, gồm filter restrictions; không thay tài liệu endpoint cụ thể hoặc mặc định áp cho V4.
6. [SAP Help — ABAP CDS Access Control](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/abap-cds-access-control?locale=en-US&state=PRODUCTION&version=classic_2025): phạm vi DCL và việc không tự kế thừa access control khi đọc entity bọc.
7. [SAP Help — Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/a032e51c730147c7a1fcac125b4cfe14.html): row-level security và những giới hạn thực thi cần xét trong mô hình quyền Datasphere.
8. [SAP Help — ODP Source, SAP Data Services 4.2.9](https://help.sap.com/docs/PRODUCT_ID/e54136ab6a4a43e6a370265bf0a2d744/5776d3f76d6d1014b3fc9283b0e91070.html?locale=en-US&state=PRODUCTION&version=4.2.9): ví dụ yêu cầu initial load khi thay filter của ODP source trong Data Services; không dùng thay quy trình của một consumer khác.
