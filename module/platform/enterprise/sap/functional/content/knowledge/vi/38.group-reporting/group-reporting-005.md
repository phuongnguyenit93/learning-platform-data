# Kiểm tra số liệu lấy từ hệ thống SAP và tệp nộp của đơn vị ngoài hệ thống

## 1. Bối cảnh và mục tiêu học tập

Một tập đoàn sử dụng **SAP S/4HANA for Group Reporting** để hợp nhất báo cáo tài chính. Một số công ty con có sổ kế toán trong chính SAP S/4HANA; những đơn vị khác kế toán bằng phần mềm ngoài SAP và gửi **trial balance (bảng cân đối số phát sinh), báo cáo chi tiết và tệp dữ liệu** theo định dạng tập đoàn yêu cầu. Đến kỳ khóa sổ, từng đơn vị có thể báo tổng Nợ/Có bằng nhau nhưng sau khi nạp vào Group Reporting lại thiếu khoản mục, sai dấu, khác kỳ, thiếu đối tác nội bộ hoặc bị nạp hai lần.

Bài học thuộc chương **Báo cáo tập đoàn** của dịch vụ **SAP_FUNCTIONAL**. Vai trò SAP Functional là cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu **dữ liệu chủ, chứng từ và bút toán giữa các phân hệ** để xác định sai lệch. Trọng tâm bài là **kiểm tra đầu vào hợp nhất**, đối chiếu số liệu lấy từ SAP với tệp nộp của đơn vị ngoài hệ thống trước khi chạy các bước hợp nhất.

Sau bài, người học có thể:

1. Phân biệt **dữ liệu kế toán nguồn** với **reported data trong Group Reporting**, và phân biệt reported, standardized, translated, consolidated data.
2. Xác định tuyến **ACDOCA → Release Universal Journals → ACDOCU** cho đơn vị tích hợp và tuyến **tệp/Group Reporting Data Collection (GRDC)/API → ACDOCU** cho đơn vị ngoài hệ thống.
3. Thiết kế bộ quy tắc kiểm tra **đủ số liệu, đúng mã, đúng kỳ, đúng số tiền, đúng dấu, đúng đồng tiền và đủ chiều phân tích**.
4. Tính chênh lệch **source trial balance → staging/mapping → reported data**, tìm nguyên nhân và truy ngược về bút toán FI hoặc hàng tệp cụ thể.
5. Kiểm thử **nạp lại file**, dữ liệu intercompany và xác định tiêu chí phê duyệt số liệu trước hợp nhất.

**Phạm vi:** SAP S/4HANA for Group Reporting (FIN-CS). App, tên task, cách nạp tệp và nguồn local currency có thể khác giữa **on-premise, private cloud, public cloud** và release. SAP SEM-BCS/EC-CS có các đối tượng và cách xử lý riêng; không áp dụng tự động quy trình trong bài cho sản phẩm cũ. Tất cả số tiền, mã đơn vị và FS item bên dưới đều là **giả định đào tạo**.

## 2. Dữ liệu báo cáo tập đoàn đi từ đâu tới đâu?

### 2.1. Hai tuyến nộp số liệu

~~~mermaid
flowchart TD
    A["SAP S/4HANA Finance: journal entries trong ACDOCA"] --> B["Data Monitor: Release Universal Journals"]
    B --> X["ACDOCU: reported financial data"]
    C["Đơn vị ngoài hệ thống: trial balance và nguồn chứng từ"] --> D{"Kênh nộp đã phê duyệt"}
    D --> E["Flexible Upload / Import Reported Data"]
    D --> F["GRDC: Data Mapping hoặc Input Forms"]
    D --> G["API / ETL được cấu hình"]
    E --> X
    F --> X
    G --> X
    X --> H["Line Item Validation + Reported Data Validation"]
    H --> I["Calculate Net Income, điều chỉnh chuẩn hóa, dịch tiền tệ"]
    I --> J["Intercompany reconciliation, elimination, hợp nhất"]
    J --> K["Group Data Analysis / báo cáo tập đoàn"]
~~~

**Đơn vị tích hợp:** Bút toán kế toán có trong **Universal Journal (ACDOCA)**. Task **Release Universal Journals** của **Data Monitor** đưa dữ liệu liên quan vào **consolidation journal (ACDOCU)** theo version, kỳ, mapping và selection. Đây là một bước kiểm soát: bút toán FI post **sau** lần release gần nhất chưa chắc đã nằm trong số liệu reported của Group Reporting. Một số bản phát hành có **preparation ledger** và nguồn currency khác nhau; cần kiểm release logic thực tế.

**Đơn vị ngoài hệ thống:** Tệp hoặc dữ liệu từ **GRDC Data Mapping**, **GRDC Input Forms** hay API được biến đổi thành record ACDOCU theo **consolidation unit**, fiscal year/period, **financial statement item (FS item)** và các chiều bắt buộc. Hệ thống có thể kiểm format hợp lệ mà **không tự biết tệp có phản ánh đủ bút toán kế toán gốc hay không**.

> Một đơn vị dùng SAP ở **hệ thống khác** chưa chắc đã được cấu hình là consolidation unit tích hợp trong hệ thống Group Reporting đang xét. Chọn tuyến kiểm thử theo **phương thức thu thập dữ liệu được cấu hình**, không suy từ tên phần mềm công ty con đang dùng.

### 2.2. ACDOCA và ACDOCU mang ý nghĩa khác nhau

| Đối tượng | Vai trò | Cách đối chiếu |
|---|---|---|
| **ACDOCA** | Bút toán chi tiết Universal Journal, gắn với company code, ledger, G/L, fiscal year/period, amount và các chiều kế toán. | Kiểm **sổ cái, trial balance nguồn**, phạm vi ledger/company code/kỳ và chứng từ. |
| **Release Universal Journals** | Chọn, ánh xạ và ghi dữ liệu FI đủ điều kiện sang Group Reporting. | Kiểm **task log, selection, thời điểm chạy, số liệu release/không release**. |
| **ACDOCU** | Journal hợp nhất theo consolidation unit, FS item, version, year/period, posting level, document type, subitem và các chiều khác. | Kiểm **reported data** theo phạm vi đúng; drill down và truy nguồn nếu được hỗ trợ. |
| **File/GRDC staging** | Tệp gốc và các biến đổi trước khi ghi vào ACDOCU. | Kiểm **phiên bản file, mapping, log, số record đầu vào/được nhận**. |
| **Báo cáo hợp nhất** | Báo cáo sau chuẩn hóa, dịch tỷ giá, loại trừ nội bộ và các bút toán hợp nhất. | Đối chiếu nguồn **sau khi đã giải thích các bước biến đổi**. |

**Không đòi tổng ACDOCA = toàn bộ ACDOCU** bằng một phép SUM. ACDOCU có nhiều **posting level/document type** và có thể chứa file import, group journal, standardization, translation và elimination. Phép so nguồn với đích chỉ có nghĩa khi lọc **đúng reported layer**, đúng unit, kỳ, version, currency và quy ước dấu.

### 2.3. Những tầng kiểm tra

| Tầng | Câu hỏi | Ví dụ sai lệch |
|---|---|---|
| **Nguồn** | TB đã đầy đủ, được chốt và phê duyệt? | Đơn vị gửi file trước khi ghi accrual cuối kỳ. |
| **Phạm vi** | Company code → consolidation unit, ledger, version, year/period đã đúng? | Release sai ledger hoặc upload nhầm unit. |
| **Mapping** | G/L ngoại hệ thống → FS item, partner, subitem đúng? | AR nội bộ xếp vào AR bên ngoài. |
| **Nạp/release** | Record thành công, warning/error, partial, duplicate? | File nạp lần hai theo add mode. |
| **Reported ACDOCU** | Amount/currency/dimension khớp nguồn sau biến đổi? | Sai dấu hoặc sai periodic/YTD. |
| **Validation** | Balance equation, breakdown, net income, intercompany? | TB cân nhưng thiếu partner. |
| **Sau reported** | Currency translation/standardization/elimination đã chạy? | So group currency với local currency. |

## 3. Thống nhất phạm vi trước khi so số

### 3.1. Bộ khóa tối thiểu

| Chiều | Ý nghĩa | Cách sai hay gặp |
|---|---|---|
| **Consolidation Version** | Version actual, plan, restatement hoặc giả định khác. | Source actual nhưng report chọn version khác. |
| **Consolidation Unit** | Đơn vị hợp nhất, thường đại diện pháp nhân. | Nhập company code vào trường consolidation unit mà chưa mapping. |
| **Fiscal Year / Period** | Kỳ báo cáo; phân biệt **phát sinh kỳ (periodic)** và **lũy kế YTD**. | File 12 tháng lũy kế được hiểu là tháng 12 riêng. |
| **Consolidation Chart of Accounts / FS Item** | Tập khoản mục hợp nhất, khác mã G/L cục bộ. | Một G/L chưa được ánh xạ hoặc map nhầm FS item. |
| **Currency / Amount measure** | Local, transaction, group currency và amount đi kèm. | Cộng VND với USD, so local amount với group amount. |
| **Posting Level / Document Type** | Nhận biết nguồn và giai đoạn của từng record. | Adjustment bị cộng vào reported data gốc. |
| **Partner Unit** | Đơn vị đối tác nội bộ. | AR/AP nội bộ có amount đúng nhưng partner trống. |
| **Subitem Category / Subitem** | Biến động, transaction type, functional area tùy breakdown. | Thiếu transaction type cho khoản mục yêu cầu breakdown. |
| **Profit Center / Segment / Functional Area** | Các chiều quản trị tùy scope đã bật. | File ngoài SAP thiếu chiều cần derivation được duyệt. |
| **Cutoff / Source Batch / File ID** | Phiên bản dữ liệu cho một lần nộp. | Hai bản “final” khác nhau hoặc FI post sau release. |

**Consolidation group khác consolidation unit.** Nhóm tập đoàn có nhiều unit, ownership và consolidation method; so số của **một unit** ở tầng **reported** trước khi xét tỷ lệ sở hữu, goodwill hoặc loại trừ giao dịch nội bộ.

### 3.2. Công thức đối chiếu

Gọi \(S\) là số tiền **nguồn đã chuẩn hóa đúng G/L/FS item, dấu, kỳ và currency**; \(R\) là số **reported ACDOCU**, lọc đúng version, unit, fiscal year/period, FS item, các chiều và posting level/document type:

~~~text
S = Tổng dữ liệu nguồn thuộc cùng khóa đối chiếu
    sau mapping, sign conversion, period transformation được duyệt

R = Tổng reported records ACDOCU thuộc cùng khóa
    và cùng measure/currency

Delta = R − S
PASS amount nếu |Delta| <= tolerance được phê duyệt
và các kiểm tra completeness, validity, dimension, audit trail đều PASS.
~~~

**Một tổng cộng bằng 0 không chứng minh dữ liệu đúng.** Hai tài khoản map sai có thể bù nhau; hai lần upload cùng trial balance vẫn cân; AR nội bộ thiếu partner cũng không làm trial balance mất cân. Cần so **theo FS item và chiều quan trọng**, sau đó kiểm toàn bảng.

### 3.3. Quy ước dấu

**SAP sign convention** thường ghi **Nợ dương / Có âm**. File ngoài hệ thống có thể trình bày **doanh thu/vốn chủ** là số dương. Với flexible upload, **CUSTSIGN** có thể điều khiển quy ước dấu; chọn theo template và release thực tế.

| Tài khoản (triệu VND) | SAP sign – Nợ + / Có − | Trình bày kinh doanh có thể thấy |
|---|---:|---:|
| Tiền | +900 | +900 |
| Doanh thu | −800 | +800 |
| Chi phí | +600 | +600 hoặc −600 tùy biểu mẫu |

Không dùng dấu bảng P&L do bên ngoài hiển thị để đối chiếu thẳng với ACDOCU nếu chưa xác định **quy ước nhập và dấu chuẩn của target**.

### 3.4. Tiền tệ và thời điểm dịch tỷ giá

**Reported Data Validation** có thể kiểm giá trị **local currency** của unit; **Currency Translation** tạo số theo **group currency** dựa trên tỷ giá/translation method. Do đó:

- Không so **VND local** của file với **USD group** trên báo cáo.
- Nếu unit có local VND nhưng source có transaction USD, cần xác định measure và cặp currency của từng record.
- Đối chiếu từng unit **trước** khi so tổng theo group currency nếu các đơn vị có nội tệ khác nhau.
- Chênh lệch sau dịch tỷ giá có thể là kết quả được thiết kế; cần tách lỗi source/import với dịch tỷ giá và CTA theo cấu hình.

## 4. Kiểm tra dữ liệu lấy từ SAP tích hợp

### 4.1. Chuẩn bị kiểm tra

Trước **Data Monitor**, xác định:

1. **Company code(s)**, **ledger** nguồn thuộc phạm vi và quan hệ đến consolidation unit, version, fiscal year/period.
2. **Ngày khóa sổ** và **thời điểm release**; có FI document/reversal nào post sau cutoff không.
3. Quy tắc **G/L → FS item**, partner, subitem và các trường của nguồn currency.
4. Dữ liệu ở **special period, extension ledger hoặc tài khoản chưa mapping** có nằm trong selection hay không.
5. Task log lần release trước; kỳ báo cáo có bị chặn hoặc mở lại sau điều chỉnh không.

Task **Release Universal Journals** có thể chạy lại trong kỳ theo cơ chế theo dõi dữ liệu đã release. Một lần chạy thành công **không chứng minh** mọi bút toán mới post sau lần đó đã vào ACDOCU. Cần xác minh thời điểm cuối cùng và chạy quy trình bổ sung theo quyền nếu có thay đổi nguồn.

### 4.2. Ví dụ số liệu SAP: Unit SAP-A

Tất cả số liệu sau là **giả định độc lập**, đơn vị **triệu VND**, dùng quy ước **Nợ + / Có −**, một version/period thống nhất, company code **C100** map sang consolidation unit **SAP-A**. Đây là trial balance minh họa đã lọc phạm vi FI.

| G/L (giả định) | Khoản mục | FS item tập đoàn (giả định) | Nguồn SAP | Expected reported |
|---|---|---|---:|---:|
| 111000 | Tiền | F-CASH | +1.500 | +1.500 |
| 131000 | Phải thu | F-AR | +800 | +800 |
| 151000 | Tồn kho | F-INV | +1.200 | +1.200 |
| 331000 | Phải trả | F-AP | −700 | −700 |
| 341000 | Vay | F-DEBT | −600 | −600 |
| 411000 | Vốn chủ | F-EQ | −1.400 | −1.400 |
| 511000 | Doanh thu | F-REV | −2.000 | −2.000 |
| 632000 | Giá vốn | F-COGS | +900 | +900 |
| 642000 | Chi phí hoạt động | F-OPEX | +300 | +300 |
| **Kiểm tổng** |  |  | **0** | **0** |

~~~text
Nợ (+) = 1.500 + 800 + 1.200 + 900 + 300 = 4.700
Có (−) = −700 −600 −1.400 −2.000        = −4.700
Trial balance total                        = 0 triệu VND
P&L theo SAP sign = −2.000 + 900 + 300    = −800
Lợi nhuận theo cách trình bày kinh doanh = +800 triệu VND
~~~

Đây là **trial balance minh họa đã chuẩn hóa** để kiểm tra nguồn với reported; không yêu cầu người học tự thêm dòng net income +800 vào ACDOCU khi hệ thống đã có tác vụ **Calculate Net Income** riêng. Các validation về annual net income/retained earnings phải chạy **đúng bước**.

### 4.3. Thao tác và bằng chứng

| Bước | Thao tác | Expected |
|---|---|---|
| 1 | Trích **trial balance** nguồn FI theo company code, ledger, kỳ/cutoff đã duyệt. | 9 dòng mapping ở ví dụ, Nợ/Có cân. |
| 2 | Vào **Data Monitor**, chọn version/period và unit SAP-A, xem task **Release Universal Journals**. | Đúng selection, task được phép chạy. |
| 3 | Chạy **Test/Display Log** khi được hỗ trợ, phân tích mapping và dòng bị loại. | Không có G/L thiếu FS item hoặc chiều bắt buộc. |
| 4 | Chạy **Update/Release** trong QA theo quy trình. | Có task log thành công, thời gian, số lượng. |
| 5 | Mở **Group Data Analysis / Display Group Journal Entries** và lọc reported. | F-CASH +1.500; F-REV −2.000; các mục khác đúng expected. |
| 6 | So từng FS item, partner/subitem, currency, period và document type. | Delta bằng 0 theo toàn bộ khóa kiểm. |

**Nếu FI nguồn ghi thêm accrual +50 triệu chi phí và −50 triệu phải trả sau release**, số từ ACDOCA mới có thêm hai dòng nhưng reported ACDOCU chưa chắc có. Đối chiếu **thời điểm và task log**, thực hiện release bổ sung được phê duyệt thay vì tạo manual group journal để che việc chưa release.

### 4.4. Posting level và document type

**Posting level 00** thường là reported data. Trong SAP Best Practices, task Release Universal Journals có **document type 0F**; nguồn file hoặc GRDC có thể sử dụng document type khác theo kênh và cấu hình. Các posting level khác phản ánh điều chỉnh hoặc hợp nhất, vì vậy **không cộng chung** khi muốn so reported source.

Khi drill down, lọc tối thiểu **version, unit, fiscal year/period, posting level, document type, currency** và chọn cùng kiểu **periodic/YTD**. Truy về nguồn hoặc journal document nếu ứng dụng hỗ trợ. Nếu số từng FI document đã release đúng nhưng tổng báo cáo khác, tiếp tục kiểm **FS item mapping và report filter**.

## 5. Kiểm tra tệp nộp của đơn vị ngoài hệ thống

### 5.1. Nguồn nào được phép dùng làm chuẩn?

Đơn vị ngoài SAP có thể gửi bảng Excel tự nhập, tệp xuất từ ERP khác hoặc dữ liệu do GRDC kéo qua API. **Bản chuẩn để đối chiếu** nên là **trial balance/sổ chi tiết được người có thẩm quyền chốt** ở đơn vị, kèm thời điểm trích, đơn vị tiền, kỳ và phương pháp lập số. Tệp dùng để upload là **bản chuyển đổi từ nguồn**, cần được đối chiếu ngược lại.

Khi nhận file, phải ghi:

| Trường kiểm soát | Điều cần có |
|---|---|
| **Source system và người nộp** | Đơn vị ngoài hệ thống nào, kỳ nào, ai xác nhận số liệu. |
| **Phiên bản file** | File name, batch ID, timestamp, checksum/hash khi có, lần nộp đầu hay file thay thế. |
| **Trial balance chuẩn** | Tổng Nợ/Có, số dư đầu kỳ, phát sinh, số dư cuối kỳ; đủ bảng phụ về nội bộ nếu quy trình yêu cầu. |
| **Bảng mapping** | Local account → FS item, partner derivation, subitem, currency và hiệu lực mapping. |
| **Thông tin tải** | Method/template, decimal separator, column delimiter, encoding, periodic/YTD, update mode, sign convention. |
| **Kết quả xử lý** | Run ID/task log, accepted/rejected rows, số tiền từng FS item, posting level/document type. |
| **Phê duyệt** | Người lập, người kiểm tra, thời điểm chấp thuận, ghi chú cho ngoại lệ còn mở. |

**Đừng chỉ kiểm công thức cộng Excel.** Một file có đủ cột và tổng cân vẫn có thể chứa:

- Dòng thuộc **năm trước** hoặc kỳ 13 nhưng ghi nhầm vào tháng hiện tại.
- Mã đơn vị **B200** thay vì consolidation unit **EXT-B**.
- Số ở dạng chuỗi hoặc có dấu phân cách thập phân bị đọc sai.
- Thông tin **partner unit** thiếu ở giao dịch nội bộ.
- Hai dòng trùng business key nhưng không được tách thành hai chứng từ có thật.
- Số kế toán đã nộp một lần rồi, bản sửa được nạp theo chế độ **Add**, dẫn đến nhân đôi số.

### 5.2. Lựa chọn công cụ nộp

| Kênh | Khi nên dùng | Bằng chứng phải kiểm |
|---|---|---|
| **Flexible Upload / Import Reported Data** | Dữ liệu reported của đơn vị ngoài được chuẩn bị theo template file của Group Reporting. | Template gốc, row parameters, log Data Collection, journal imported và report ACDOCU. |
| **GRDC Data Mapping** | Nhiều đơn vị ngoài hệ thống có extract khác nhau, cần mapping/ETL có thể tái sử dụng. | Source field, mapping version, transformation logs, run ID, data sau load. |
| **GRDC Input Forms** | Người dùng đơn vị nhập số/notes trực tiếp theo biểu mẫu được kiểm soát. | Giá trị trên forms, submit/release/approval, validation và record trong ACDOCU. |
| **API hoặc tích hợp khác** | Hệ thống khác gửi có cấu trúc theo lịch hoặc sự kiện. | Payload/response, correlation ID, retry, kết quả posting vào Group Reporting. |

**Không nhầm hai loại file upload:** **Import Consolidation Master Data** cập nhật danh mục đơn vị/nhóm hoặc master khác; **Import Reported Data** dùng cho **số liệu tài chính của kỳ**. Một file master import thành công không xác nhận trial balance đã được nạp.

### 5.3. Cấu trúc Flexible Upload

Trong cách upload linh hoạt, các template SAP có thể sử dụng ký hiệu dòng:

- **P** – parameter rows: khai báo tham số tải.
- **D** – column definition row: các trường dữ liệu.
- **2** – data rows: dữ liệu từng mục.

Tên cột, separator và định dạng **phải lấy từ template do app của chính hệ thống tải về**. Ví dụ các trường amount/currency ở các phiên bản hỗ trợ có thể có cặp **AmountInLocalCurrency/LocalCurrency** hoặc **AmountInTransactionCurrency/TransactionCurrency**; yêu cầu nhập các chiều còn tùy **breakdown category** của FS item.

Các điều kiện thường cần kiểm trước khi upload: **mở những kỳ được upload**, **Data Collection task không bị block**, **phương thức upload đã được gán cho unit**, **file dùng đúng delimiter và field names**. Trong một số release mới, **Import Reported Data (F7742)** thay cơ chế flexible upload cũ khi truy cập task từ Data Monitor; đừng áp tên app cứng cho toàn bộ landscape.

**Ví dụ staging mang tính nghiệp vụ, không phải template upload thực thi:**

~~~text
Unit;Period;LocalAccount;TargetFSItem;PartnerUnit;LocalCurrency;Amount;SourceRow
EXT-B;2027-12;1100;F-CASH;;VND;900;TB-001
EXT-B;2027-12;1300;F-AR;;VND;500;TB-002
EXT-B;2027-12;3300;F-AP;;VND;-600;TB-004
EXT-B;2027-12;5100;F-REV;;VND;-800;TB-007
~~~

Đây là **bảng trung gian để đọc logic mapping**. Tệp đưa vào SAP phải dùng **cấu trúc P/D/2 và field names** theo template thực tế, có thông tin fiscal year/period/version và các chiều bắt buộc. Không sao chép nguyên bảng trên vào chức năng import rồi kỳ vọng thành công.

### 5.4. Ví dụ dữ liệu ngoài SAP: Unit EXT-B

Đơn vị ngoài hệ thống **EXT-B** có **local currency VND** và gửi trial balance đã chốt cho cùng kỳ/version như SAP-A. Giá trị giả định theo **triệu VND, Nợ + / Có −**:

| Account ngoài SAP (giả định) | Tên | FS item tập đoàn | Số trên TB gốc | Expected sau import |
|---|---|---|---:|---:|
| 1100 | Tiền | F-CASH | +900 | +900 |
| 1300 | Phải thu | F-AR | +500 | +500 |
| 1500 | Tồn kho | F-INV | +400 | +400 |
| 3300 | Phải trả | F-AP | −600 | −600 |
| 3400 | Nợ vay | F-DEBT | −300 | −300 |
| 4100 | Vốn chủ | F-EQ | −700 | −700 |
| 5100 | Doanh thu | F-REV | −800 | −800 |
| 6400 | Chi phí hoạt động | F-OPEX | +600 | +600 |
| **Tổng** |  |  | **0** | **0** |

Kiểm tổng:

~~~text
Tổng Nợ  = 900 + 500 + 400 + 600 = +2.400
Tổng Có  = −600 − 300 − 700 − 800 = −2.400
Tổng TB  = 0 triệu VND
Lãi theo quy ước kinh doanh = 800 − 600 = 200 triệu VND
~~~

Giả sử tệp nộp **bị thiếu dòng 6400 – F-OPEX +600 triệu**:

~~~text
Tổng nguồn đã chốt                = 0
Tổng tệp lỗi sau thiếu F-OPEX     = −600
Delta tệp so nguồn                = −600
Expected F-OPEX                  = +600
Tệp lỗi F-OPEX                    = 0
Delta ở F-OPEX                    = −600
~~~

Nếu chức năng upload kiểm cân bằng dữ liệu, tệp có thể bị từ chối hoặc báo lỗi validation. Nếu hệ thống **cho nhận** do cấu hình/bối cảnh, nhóm báo cáo vẫn phải phát hiện **F-OPEX missing** khi so với TB đã chốt và chạy Reported Data Validation; không để tình trạng “upload successful” thay thế việc kiểm đủ tài khoản.

Sau khi bổ sung F-OPEX +600, nếu mapping/currency/period đúng, **mọi delta F-CASH, F-AR…F-OPEX = 0** và tổng reported của riêng EXT-B bằng **0** trong quy ước dấu của ví dụ.

### 5.5. Các kiểm tra chất lượng dữ liệu ở staging

| Kiểm tra | Điều kiện PASS | Gợi ý lỗi khi FAIL |
|---|---|---|
| **Schema** | Đủ cột bắt buộc, encoding/separator/decimal hợp lệ, không trộn text và amount. | Giá trị “1,000” bị hiểu thành một hoặc một nghìn. |
| **Completeness** | Số dòng nguồn mapping được đủ; mọi account có xử lý; dòng zero theo quy tắc thống nhất. | Account mới chưa có trong mapping. |
| **Master validity** | Unit, FS item, partner, subitem, currency có hiệu lực đúng kỳ. | Mã partner không tồn tại hoặc hết hiệu lực. |
| **One-to-many mapping** | Những account tách nhiều FS item có **logic phân bổ và tổng bằng nguồn**. | Một account 300 bị ghi 300 vào hai FS items. |
| **Sign** | Sau normalize, Nợ + / Có − theo profile đã khai báo. | Revenue −800 bị đảo thành +800. |
| **Period mode** | File periodic/YTD đúng biến period và tham số upload. | Đưa lũy kế vào phát sinh tháng. |
| **Currency** | Amount phải có currency key hợp lệ và cùng measure. | Local currency thiếu hoặc USD gắn nhầm VND. |
| **Duplicate** | File revision và record ID không lặp ngoài chủ đích; update mode đúng. | Upload lần hai làm tăng gấp đôi reported amount. |
| **Control totals** | Tổng Nợ/Có, doanh thu, tài sản, nội bộ khớp chứng từ đã duyệt. | TB cân nhưng AR nội bộ bị gán bên ngoài. |
| **Audit trail** | Có source line/file ID → mapped line → run/journal ID. | Không truy được vì sao FS item thay đổi. |

## 6. Các tham số tải tệp dễ gây sai số

### 6.1. Periodic khác Year-to-Date (YTD)

Trong template được SAP hướng dẫn, tham số **PERIODICAL** giúp phân biệt:

- **X** – tệp có giá trị **riêng kỳ** (periodic).
- **Trống** – tệp có giá trị **lũy kế từ đầu năm** (YTD) theo mặc định trong template đó.

Ví dụ đơn giản về **doanh thu** theo cách trình bày dương để dễ đọc:

| Kỳ | Phát sinh riêng kỳ | Lũy kế YTD |
|---|---:|---:|
| 01/2027 | 100 | 100 |
| 02/2027 | 150 | 250 |
| 03/2027 | 120 | 370 |

Nếu đơn vị nộp **250** ở kỳ 02 vì đó là **YTD** nhưng khai báo như **periodic**, hệ thống có thể đưa số 250 vào phát sinh kỳ 02 thay vì 150 theo đúng ý nghĩa; tổng hai kỳ bị đẩy thành **100 + 250 = 350**, sai **+100** so với YTD thực **250**. Đây là ví dụ về **ý nghĩa số trước khi tải**; phần ghi nhận cụ thể trong ACDOCU còn tùy cách hệ thống xử lý kỳ và loại tài khoản.

Với **balance sheet**, một số nguồn nộp **closing balance** còn một số nộp **movement** và opening balance. Phải xác định quy định chi tiết của form, subitem và tài liệu phiên bản trước khi dùng công thức chuyển **closing = opening + movement**. Không lấy chênh giữa hai closing balance rồi nhập như một dòng opening độc lập nếu process đã có **Balance Carryforward**.

### 6.2. Chế độ tải lại file – Update Mode

Khi sửa tệp của **cùng unit/version/year/period**, lựa chọn **UPDATEMODE** là kiểm soát bắt buộc. Tài liệu SAP mô tả các chế độ phổ biến:

| Mode theo template được SAP mô tả | Ý nghĩa nghiệp vụ | Nguy cơ nếu chọn sai |
|---|---|---|
| **1 – Delete** | Reset dữ liệu trong phạm vi block được định nghĩa (gồm ledger/consolidation COA/version/year/period/unit) trước khi đưa bộ số mới vào theo logic của chức năng. | Có thể ảnh hưởng các số trong block mà người dùng không định thay; cần xem rõ phạm vi. |
| **2 – Overwrite** | Thay thế giá trị đã được nạp trước theo phạm vi/sự kết hợp liên quan, thường xét document type; SAP có thể tạo **bút toán delta** để cập nhật chứ không xóa vật lý lịch sử. | Nếu file mới chỉ có vài item sửa, các item không nằm trong file có thể chịu cách xử lý khác mong đợi; kiểm đúng scope. |
| **5 – Add** | Cộng thêm dữ liệu tệp mới vào các record đã có. | Nạp lại **cùng toàn bộ TB** có thể tạo số gấp đôi dù balance validation vẫn đạt. |

**Không dùng mode 5 để “ghi đè bản final”** nếu file mới là bản **thay thế đầy đủ** số kỳ. Trước khi chạy re-upload, chụp snapshot tổng ACDOCU của unit theo posting level/doc type, kiểm mode và scope, chạy test mode/log khi hỗ trợ và đối chiếu **net expected sau tải**.

Ví dụ với **F-CASH của EXT-B = +900**:

~~~text
Upload ban đầu: reported cash = +900
Upload lại đúng cùng toàn bộ file bằng ADD:
    reported cash có thể thành +900 + 900 = +1.800

Trong khi đó:
    TB nguồn chuẩn của EXT-B vẫn = +900
    Delta cash sau tải lại = +1.800 − +900 = +900
~~~

Nếu **toàn bộ các FS item** cùng bị nhân đôi, tổng Nợ/Có vẫn có thể **=0**. Do đó **tổng trial balance cân** không đủ để phát hiện upload trùng. Chế độ Delete/Overwrite có thể cho kết quả khác nhau tùy phạm vi và bản ghi trước đó; cần xem log/delta thực tế, không gọi mọi re-upload là “idempotent”.

### 6.3. Dấu, dấu thập phân, document type và dimension

| Tham số | Ý nghĩa kiểm thử | Ví dụ lỗi |
|---|---|---|
| **CUSTSIGN** | **Trống**: SAP sign (Nợ dương, Có âm); **X**: custom sign, trong tài liệu SAP mô tả income/credit có thể dương và expense/debit âm. | File nguồn dùng Nợ+/Có− nhưng tải với custom sign làm đảo số. |
| **NSEP** | Chọn dấu thập phân cho **CSV** theo phương thức hỗ trợ (dấu chấm hoặc phẩy). | “1.500,25” đọc sai thành “1,500.25” hoặc text. |
| **DOCTY** | Loại chứng từ group journal cho import, phải hợp lệ với reported posting level. | Document type không thuộc posting level 00 nên bị từ chối. |
| **TOTALS** | Trong một số cấu hình/template, cho phép nạp dữ liệu tổng hợp thiếu một số subassignments để phân bổ/bổ sung sau. | File được nhận nhưng thiếu partner/subitem để phục vụ loại trừ. |
| **Currency pair** | Amount/currency key phải đi đôi theo field template. | Amount in transaction currency nhưng không có transaction currency. |

Đây là **tham số của một nhóm template Flexible Upload cụ thể**, không phải tên field bắt buộc trong mọi API/GRDC form. Với **GRDC Data Mapping**, kiểm mapping job, transformation functions, nguồn CSV/ACDOCA/API và **write document type** của kênh thay vì mặc định file mode tương tự. Các loại document type chuẩn có thể dùng khác nhau, ví dụ **0C** cho nguồn file qua GRDC Data Mapping và **0F** cho release FI theo nội dung hướng dẫn SAP.

## 7. Kiểm tra partner unit, breakdown và giao dịch nội bộ

### 7.1. Breakdown category quyết định những chiều nào phải có

Tùy **FS item**, SAP Group Reporting dùng **breakdown category** để điều khiển việc bắt buộc, tùy chọn hoặc suy diễn các subassignments như:

- **Partner Unit** khi báo cáo số dư/giao dịch nội bộ.
- **Subitem Category và Subitem**, ví dụ các transaction types để giải thích biến động tài sản/vốn chủ.
- **Transaction Currency** và một số trường định lượng theo cấu hình.
- **Profit Center/Segment/Functional Area** hoặc trường mở rộng nếu mô hình báo cáo yêu cầu.

Một bảng cân đối của đơn vị có thể **cân 100%** nhưng vẫn **chưa sẵn sàng hợp nhất** vì FS item đầu tư vào công ty con hoặc khoản phải thu nội bộ không được gán đúng partner. Trường hợp breakdown cho phép default hoặc nhập tổng hợp, cần kiểm **ai chịu trách nhiệm phân bổ** trước khi chạy elimination. Không dùng một giá trị partner giả để vượt validation.

### 7.2. Ví dụ đối chiếu liên công ty giữa SAP-A và EXT-B

Giữ số của hai trial balance ở mục 4–5, cùng **triệu VND**, cùng thời điểm chốt và chưa có dịch tỷ giá. Trong đó các khoản nội bộ được chi tiết như sau:

| Unit báo cáo | FS item | Partner | Số dư nội bộ (Nợ + / Có −) |
|---|---|---|---:|
| **SAP-A** | F-AR | EXT-B | **+300** |
| **EXT-B** | F-AP | SAP-A | **−300** |
| **SAP-A** | F-AP | EXT-B | **−200** |
| **EXT-B** | F-AR | SAP-A | **+300** |

Đối chiếu hai cặp có thể kiểm:

~~~text
Cặp 1: SAP-A AR với EXT-B +300  và EXT-B AP với SAP-A −300
       Tổng sau cùng dấu             = 0   → khớp 300

Cặp 2: SAP-A AP với EXT-B −200  và EXT-B AR với SAP-A +300
       Tổng sau cùng dấu             = +100 → lệch 100
~~~

**Cặp 1 khớp; cặp 2 lệch +100 triệu VND.** Cả SAP-A và EXT-B vẫn có **trial balance tổng = 0**. Đây là bài học quan trọng: kiểm cân đối sổ **không thay thế kiểm đối ứng intercompany**.

Các giả thuyết cho cặp 2:

1. EXT-B ghi thêm hóa đơn phải thu 100 nhưng SAP-A chưa ghi phải trả hoặc ghi sai kỳ.
2. SAP-A ghi một phần công nợ 100 sang nhà cung cấp bên ngoài hoặc **partner unit trống**.
3. Hai đơn vị dùng cut-off/ngày giao dịch khác nhau.
4. Các khoản là **khác đồng tiền** hoặc có chênh tỷ giá nếu giả định đồng VND không còn đúng.
5. Mapping AR/AP hoặc tham chiếu chứng từ bị sai.

Phải truy **subledger/source invoice, partner, document date, posting date, currency và cutoff** của hai bên trước khi điều chỉnh. Không tự tạo bút toán consolidation +100/−100 chỉ để “khóa” intercompany; tài liệu giải thích chênh phải theo quy trình **Intercompany Matching & Reconciliation (ICMR)**, reconciliation statement hoặc phương pháp ngoại lệ đã duyệt.

### 7.3. Net income và retained earnings

Sau khi upload nguồn ngoài, tác vụ **Calculate Net Income** có thể cần chạy nếu file không cung cấp **annual net income/current-year retained earnings** theo cấu trúc tập đoàn. Nếu Reported Data Validation báo lệch kết quả kinh doanh với bảng cân đối, cần kiểm:

1. File nộp có bao gồm số cần thiết hay chưa, hay hệ thống phải tính.
2. Task tính lợi nhuận đã chạy đúng thứ tự và **có log thành công** chưa.
3. FS item P&L được map đúng, sign convention có đảo doanh thu/chi phí không.
4. Số đầu kỳ và các subitem biến động vốn có nhất quán với yêu cầu reporting không.

**Không “sửa cân” bằng cách nhập bù khoản net income 200 vào một FS item vốn chủ bất kỳ**. Phải tuân đúng thiết kế FS item cho kết quả năm hiện tại và quy tắc của task Calculate Net Income.

## 8. Xác nhận dữ liệu tại Data Monitor và các lớp validation

### 8.1. Data Monitor là nơi kiểm soát từng unit

**Data Monitor** theo dõi các task thu thập/chuẩn bị dữ liệu ở cấp consolidation unit. Trong một số SAP Best Practices content, có thể thấy:

| Task tham khảo | Vai trò | Dữ liệu kiểm tra sau khi chạy |
|---|---|---|
| **1015 – Release Universal Journals** | Đưa số FI tích hợp vào reported group data. | G/L→FS item, số bút toán release, log và thời điểm. |
| **1020 – Data Collection** | Nạp dữ liệu reported của nguồn ngoài qua upload/GRDC và các phương thức liên quan. | File/batch, số record và amount được xử lý, message, journal sau upload. |
| **1050 – Line Item Validation** | Kiểm tính nhất quán của dimension, breakdown tại dòng; ở một số release xử lý tự động khi ghi dữ liệu. | Missing partner/subitem, master validity, rules và thông báo. |
| **1030 – Calculate Net Income** | Tính kết quả kinh doanh theo quy trình. | FSI lợi nhuận/retained earnings và task log. |
| **1080 – Reported Data Validation** | Kiểm reported balance theo phương pháp/rules của unit. | Rule PASS/FAIL, local currency amount và nguyên nhân. |
| **1100 – Currency Translation** | Dịch dữ liệu theo translation method. | Group currency amount, rate/method và translation differences. |
| **1180 – Standardized Data Validation** | Kiểm dữ liệu sau chuẩn hóa/dịch. | Balance sau chuẩn hóa và các posting level thuộc scope. |

Các **ID và thứ tự trên là ví dụ nội dung được SAP cung cấp**, có thể khác khi doanh nghiệp cấu hình lại. Không coi mọi task là một bước bắt buộc với mọi loại unit; **Release Universal Journals** và **Data Collection** là hai tuyến nguồn phổ biến, còn việc dùng chúng cho cùng unit phải theo thiết kế tránh trùng số.

### 8.2. Phân biệt ba tầng validation

| Tầng | Phạm vi | Ví dụ quy tắc |
|---|---|---|
| **Line Item Validation** | Dòng ACDOCU khi data release/import hoặc group journal. | FS item có **partner/subitem** bắt buộc? Master data còn hiệu lực? |
| **Reported Data Validation** | Reported data ở cấp **consolidation unit**, thường bằng **local currency**. | Assets = liabilities + equity; P&L với net income/retained earnings khớp theo rule. |
| **Standardized/Consolidated Data Validation** | Sau standardization/currency translation hoặc sau consolidation tại cấp group. | Balance sau điều chỉnh, nội bộ sau loại trừ, các quy tắc group-level. |

Trong các SAP Learning materials, **line item validation** có thể kiểm standard breakdown, custom validations và được gọi theo cơ chế nhập dữ liệu; **reported validation** và các giai đoạn sau được chạy bằng task/app tương ứng. Không mặc nhiên bỏ qua cảnh báo **line item** chỉ vì **reported balance** đang cân.

**Validation rule chỉ phát hiện điều đã được định nghĩa.** Nếu một account gán sai FS item mà tổng Assets = Liabilities + Equity vẫn cân và rule không kiểm phân loại tài khoản, validation có thể PASS. Đối chiếu **source-to-target FS item** vẫn cần là kiểm soát riêng.

### 8.3. Quy trình đọc log và truy tới số liệu

1. Trong **Data Monitor**, chọn **consolidation version, fiscal year/period, unit** và task tương ứng; xác nhận status trước và sau.
2. Xem **task log**: thời gian, user/job, số dòng đã xử lý, errors/warnings, file hoặc run ID; phân biệt **test run** và **update run**.
3. Dùng **Group Data Analysis** hoặc **Display Group Journal Entries** để lọc đúng **posting level 00**, document type, unit, FS item, currency và kỳ. Chọn chế độ **PER/YTD** đúng nghĩa số nguồn.
4. Với số sai, drill xuống **journal entries**, kiểm line dimensions và source document reference; với file upload truy về **source row** tương ứng.
5. Chạy **Manage Data Validation Tasks – Reported Data** hoặc task/report tương ứng. Từ **rule FAIL**, truy tới FS item/line item gây lỗi.
6. Nếu Reported Data PASS, đánh dấu nguồn dữ liệu đã kiểm; chỉ sau đó đi tiếp các bước **net income/standardization/translation/consolidation** theo dependency thực tế.

**Task completed không phải là biên bản đối chiếu.** Bằng chứng cần có **số theo FS item trước/sau**, delta, log, phê duyệt và giải thích ngoại lệ. Với unit dùng file, nên lưu bản file gốc/bản chuẩn và batch ID để kiểm toán.

### 8.4. Bảng soát xét trước và sau khi nhập

| Chỉ tiêu | Source đã duyệt | Staging sau mapping | ACDOCU reported | Delta / kết quả |
|---|---:|---:|---:|---|
| SAP-A / F-CASH | +1.500 | +1.500 | +1.500 | 0 / PASS |
| SAP-A / F-REV | −2.000 | −2.000 | −2.000 | 0 / PASS |
| EXT-B / F-CASH | +900 | +900 | +900 | 0 / PASS |
| EXT-B / F-OPEX, **tệp thiếu dòng** | +600 | **0** | **0** nếu dữ liệu thiếu được chấp nhận | **−600 / FAIL** |
| EXT-B / F-OPEX, **sau sửa file và import đúng** | +600 | +600 | +600 | 0 / PASS |

**Hai dòng EXT-B/F-OPEX là hai trạng thái trước và sau sửa**, không phải hai khoản được cộng dồn. Khi còn tệp lỗi, báo FAIL; sau nạp đúng, so lại toàn bộ FS items để tránh hiệu ứng của update mode.

## 9. Tìm nguyên nhân sai lệch theo triệu chứng

| Triệu chứng | Giả thuyết cần ưu tiên | Cách xác minh / cách khắc phục theo quy trình |
|---|---|---|
| Số FI hiện tại lớn hơn reported ACDOCU | FI vừa post sau release, task chưa chạy lại; sai ledger/cutoff | So timestamp/source documents và release log; thực hiện release đúng phạm vi. |
| SAP source có G/L mới nhưng target FS item = 0 | Thiếu mapping, account bị loại khỏi selection, nguồn measure sai | Kiểm account mapping/derivation và task log của record. |
| FI và Group Reporting cùng tổng nhưng AR/Revenue khác | G/L map nhầm FS item; reclass/standardization đã được cộng vào report | So từng account/FS item, posting level/document type. |
| File đã upload success nhưng Reported Data Validation FAIL | Tệp thiếu dòng, breakdown không đầy đủ, net income task chưa chạy | So TB gốc với staging từng item và validation rule log. |
| File ngoài SAP có doanh thu **+800** nhưng reported **−800** | Khác **sign convention** có chủ đích; hoặc CUSTSIGN sai | Chuẩn hóa dấu trước khi đánh giá; xem tham số import. |
| Số đúng ở kỳ 01 nhưng kỳ 02 cao bất thường | **YTD được hiểu periodic** hoặc ngược lại | Kiểm PERIODICAL và báo cáo month/YTD nguồn. |
| Báo cáo bị nhân đôi sau nộp bản sửa | Re-upload bằng **Add mode**, duplicate hoặc file nạp nhiều lần | Kiểm UPDATEMODE, document type, lịch sử run và tổng trước/sau. |
| External unit không thấy số nào | Sai consolidation unit/version/period, task block, template không hợp lệ | Xem Data Collection log, file parameters, import run, filter báo cáo. |
| Source USD và báo cáo Group EUR/VND khác | So nhầm currency hoặc translation method/rate | Đối chiếu cùng local currency trước rồi drill vào currency translation. |
| TB cân nhưng validation báo thiếu partner | Breakdown category bắt buộc partner/subitem | Kiểm FSI category và source IC detail, không nhập giá trị giả. |
| Hai unit báo intercompany lệch | Cutoff, source invoice, sign, currency hoặc partner mapping khác nhau | So cặp AR/AP cùng partner và thời điểm, đối chiếu ICMR. |
| File “đã cân” nhưng nhóm số không khớp | Một dòng source bị ánh xạ 2 lần hoặc mapping cắt mất account | Kiểm record count, group-by source row, control totals theo FS item. |
| Có FS item hợp lệ nhưng phát sinh chênh net income | P&L sign/currency sai hoặc Calculate Net Income thiếu/chạy nhầm lúc | Kiểm P&L mapped, net income task và rules của unit. |
| Header validation PASS, báo cáo hợp nhất vẫn lệch | Loại trừ/translation/standardization hoặc phương pháp hợp nhất phát sinh | So reported riêng trước, rồi đối chiếu từng posting level tiếp theo. |
| Chênh đúng một phần nhỏ do thập phân | Decimal/currency unit khác, conversion/rounding | Kiểm NSEP, currency decimals, file source value và tần suất rounding. |
| Hai bản “final” có giá trị khác | File revision chưa duyệt, một bản sau local closing adjustment | Đối chiếu batch metadata và yêu cầu đơn vị xác nhận lại nguồn chuẩn. |

### 9.1. Cây quyết định khi số liệu không khớp

~~~mermaid
flowchart TD
    A["Nguồn SAP/file khác reported data?"] --> B{"Cùng version/unit/year/period/currency?"}
    B -->|Không| C["Sửa scope và chạy lại phép so"]
    B -->|Có| D{"Cùng sign và periodic/YTD?"}
    D -->|Không| E["Chuẩn hóa dấu, khoảng kỳ và amount field"]
    D -->|Có| F{"Source đã đủ và approved? Mapping đầy đủ?"}
    F -->|Không| G["Điều tra FI document hoặc file/source rows"]
    F -->|Có| H{"Import/release log thành công và chỉ nạp đúng một lần?"}
    H -->|Không| I["Xem task log, update mode, blocked period, errors"]
    H -->|Có| J{"Delta từng FS item/partner/subitem = 0?"}
    J -->|Không| K["Drill group journal, check mapping, duplicates, post level"]
    J -->|Có| L["Chạy reported validation và đối chiếu IC"]
    L --> M["Phê duyệt dữ liệu đầu vào cho bước hợp nhất"]
~~~

### 9.2. Không nên xử lý sai lệch như thế nào?

Không được:

- Tự đổi **FS item mapping** cho toàn bộ tập đoàn chỉ để làm một số liệu lỗi khớp, khi chưa có đánh giá ảnh hưởng kỳ khác/unit khác.
- Tự tạo **manual group posting** để bù số thiếu do release/import chưa chạy hoặc account chưa mapping.
- Nạp lại file theo **Add mode** nhiều lần vì thấy lần đầu chưa lên report trong khi run cũ vẫn đang xử lý.
- Xóa, sửa trực tiếp journal entries hoặc dữ liệu trong ACDOCU/ACDOCA qua câu lệnh database để “đóng kỳ”.
- Dùng báo cáo sau **elimination/translation** làm chuẩn để bắt file local TB khớp từng dòng nếu chưa loại ra mọi biến đổi.

Nếu business owner chấp thuận bút toán điều chỉnh chuẩn hóa thực sự, phải ghi vào **đúng posting level và document type**, có reference, lý do, phê duyệt và kiểm tra ảnh hưởng tới reported vs standardized. Không che một lỗi nguồn bằng bút toán khác loại.

## 10. Bộ kiểm thử UAT cho hai nguồn dữ liệu

Chạy trong **DEV/QA/training** với đơn vị và version/kỳ được quyền thao tác. Mỗi case có nguồn/phiên bản test riêng hoặc có bước khôi phục đã định; **không cộng dồn các ca độc lập** để báo kết quả kỳ.

| Test ID | Dữ liệu/kịch bản | Kỳ vọng và bằng chứng |
|---|---|---|
| **U01 – SAP release đủ** | SAP-A đủ chín dòng, mapped đúng | ACDOCU reported từng FS item đúng; tổng 0; có release task log. |
| **U02 – FI post sau release** | Thêm accrual +50 OPEX/−50 AP sau cutoff release | Nguồn FI thay đổi, reported chưa tự đồng bộ; release bổ sung đúng đưa delta về 0. |
| **U03 – SAP G/L thiếu mapping** | Một account mới chưa có FS item hợp lệ | Có error/warning/log hoặc thiếu record cần điều tra; không tự coi total cân là PASS. |
| **U04 – Chọn sai ledger** | Test chọn ledger khác với nguồn chuẩn | Phát hiện source population không khớp, không sửa nguồn FI để bù. |
| **U05 – File ngoài đầy đủ** | EXT-B đủ tám khoản mục, đúng dấu | Reported ACDOCU từng FSI khớp; tổng Nợ/Có cân. |
| **U06 – File thiếu chi phí** | Bỏ F-OPEX +600 của EXT-B | Staging/source delta −600; import có thể reject/validation FAIL; không phê duyệt. |
| **U07 – Tệp sai dấu** | Đảo dấu F-REV −800 thành +800 | Delta F-REV = +1.600 trong SAP sign; bắt lỗi qua so item. |
| **U08 – Periodic/YTD sai** | Feb YTD 250 bị ghi như periodic, Jan 100 | Lũy kế bị hiểu thành 350 thay vì 250 theo ví dụ; ghi chính xác parameter. |
| **U09 – Đúng PERIODICAL** | Nạp theo đúng meaning của file | Reported periodic/YTD khớp kết quả nguồn. |
| **U10 – Reupload Add trùng** | Nạp hai lần full TB EXT-B bằng mode Add | Các FS item có thể bị nhân đôi; tổng Nợ/Có vẫn 0 nhưng delta từng item khác 0. |
| **U11 – Reupload thay thế** | File B sửa một item, chạy mode phù hợp thay thế | Sau load target khớp **bản final duyệt**, không cộng thêm old record sai. |
| **U12 – CUSTSIGN sai** | File ghi Nợ+/Có− nhưng chọn custom sign | Báo lệch dấu hoặc validation; phân biệt với sign đúng theo format. |
| **U13 – Decimal separator** | CSV có số 1.500,25 và NSEP sai | Parse fail hoặc amount khác nguồn; kiểm log và rounding. |
| **U14 – Currency mismatch** | Tệp có USD nhưng LocalCurrency chọn VND sai | Phát hiện qua currency key/amount, không dùng tổng khác currency. |
| **U15 – FS item không tồn tại** | Target FSI giả định chưa được tạo/chưa hợp lệ | Import hoặc validation phát hiện master validity, truy source row. |
| **U16 – Partner thiếu** | F-AR nội bộ của EXT-B thiếu SAP-A | Line Item Validation hoặc rule riêng FAIL, hoặc business review phát hiện thiếu. |
| **U17 – IC cặp khớp** | SAP-A AR +300 ↔ EXT-B AP −300 | Tổng cặp = 0, kiểm đúng partner và unit. |
| **U18 – IC cặp lệch** | SAP-A AP −200 ↔ EXT-B AR +300 | Lệch +100, lập ticket đối chiếu chứng từ; không tự eliminate lệch. |
| **U19 – Cài đặt breakdown** | FS item yêu cầu transaction type nhưng file thiếu | Xác định default/required theo breakdown, không vượt check bằng dữ liệu giả. |
| **U20 – Chạy Calculate Net Income** | Tệp không có lợi nhuận/retained earnings theo chuẩn | Task tính phù hợp; rule net income sau đó PASS nếu số nguồn đúng. |
| **U21 – Group vs local currency** | Xem local VND trước, group currency sau translation | Tách chênh translation khỏi chênh nhập liệu. |
| **U22 – Posting levels** | Có reported và manual adjustments trên ACDOCU | Báo cáo lọc PL00 đúng với source; báo cáo standardized được đối chiếu riêng. |
| **U23 – File nhầm unit/kỳ** | EXT-B nộp vào SAP-A hoặc 2027-11 thay 2027-12 | Phát hiện sai khóa và yêu cầu sửa bằng update procedure được duyệt. |
| **U24 – Duplicate source rows** | Một dòng source +900 xuất hiện hai lần khi mapping | Row-level control fail; amount lệch +900 tại F-CASH. |
| **U25 – Task log warning** | Upload có một số warning nonfatal | Kỹ thuật có thể báo success nhưng chỉ PASS sau khi đánh giá warning và FSI values. |
| **U26 – Controlled close** | Toàn bộ source/mapping/reported/validation/IC đã được kiểm | Unit được xác nhận đủ điều kiện chuyển bước hợp nhất, có chữ ký và bằng chứng. |

**Bộ test có các nhánh negative**: hệ thống báo lỗi đúng thiết kế cũng là **PASS của test negative**. Không phải test nào cũng được kỳ vọng tạo ACDOCU record. U02/U03/U10/U16/U23 cần dữ liệu mô phỏng và quyền được cấp; không cố tình nạp lỗi vào kỳ actual đã chốt.

### 10.1. Mẫu test evidence

~~~text
Test ID / Business Scenario / Expected Result:
SAP release / environment / client:
Consolidation Version / Group / Unit / Fiscal Year / Period:
Local Currency / Source Currency / Amount Field:
Source Type: ACDOCA (SAP) or File / GRDC / API
Source Company Code / Ledger (nếu integrated):
TB Source File / Batch ID / SHA-256 or checksum / Approval:
Posting Level / Document Type / UPDATEMODE / PERIODICAL / CUSTSIGN:
FS Item Mapping Version / Partner / Subitem / Other Dimensions:
Source Trial Balance Total Debit / Total Credit:
Source Amount by FS Item:
Expected Mapped Amount by FS Item:
Actual Reported Amount by FS Item:
Delta (Actual − Expected) / Tolerance:
Release or Data Collection Task / Run ID / Log / Warning / Error:
Group Data Analysis filter / Journal Entry Drilldown:
Line Item Validation / Reported Data Validation results:
IC reconciliation and Net Income status:
Root Cause / Resolution / Retest Evidence / Approver:
~~~

## 11. Bài tập thực hành: xác minh dữ liệu một đơn vị bên ngoài

### 11.1. Đề bài

Đơn vị **EXT-C** không có sổ kế toán trong hệ thống SAP Group Reporting. Bộ phận kế toán nộp trial balance trong **triệu VND**, kỳ **12/2027**, cùng một consolidation version đã được mở để upload. Quy ước nguồn đã chuẩn hóa thành **Nợ dương / Có âm**. Các mã FS item dưới đây là mã giả định; không có yêu cầu partner/subitem đặc biệt ở bài tính đầu tiên.

| FS Item | Tên | TB đã phê duyệt (triệu VND) |
|---|---|---:|
| **F-CASH** | Tiền | +400 |
| **F-AR** | Phải thu | +300 |
| **F-INV** | Tồn kho | +100 |
| **F-AP** | Phải trả | −200 |
| **F-DEBT** | Nợ vay | −150 |
| **F-EQ** | Vốn chủ | −250 |
| **F-REV** | Doanh thu | −500 |
| **F-OPEX** | Chi phí | +300 |

**Nhánh A – File thiếu dòng:** nhân viên tạo file upload bỏ sót F-OPEX nhưng các dòng còn lại đúng. Sau lần upload trong QA, giả sử hệ thống cho phép nhận file hoặc nhận dữ liệu một phần theo tình huống kiểm thử; các dòng đích hiện giống file sai.

**Nhánh B – Upload trùng, độc lập với A:** nhân viên đã sửa file hoàn chỉnh và nạp một lần thành công; sau đó vô tình nạp lại **nguyên file** bằng **Add mode**. Giả sử tính năng xử lý mode Add đúng theo mô tả của SAP và không có cơ chế kiểm chặn duplicate tùy chỉnh.

**Nhánh C – Kỳ lũy kế, độc lập với A/B:** doanh thu YTD tháng 01 là **300 triệu**, YTD tháng 02 là **480 triệu** theo cách trình bày số dương. Người nộp khai file tháng 02 như số **periodic**, không phải YTD.

**Yêu cầu:**

1. Tính tổng Nợ, tổng Có, **số cân bằng** của trial balance gốc và lợi nhuận theo nguồn EXT-C.
2. Ở **nhánh A**, tính tổng tệp lỗi, **delta F-OPEX** và nêu hai bằng chứng phải kiểm để xác định lỗi ở nguồn hay mapping/import.
3. Ở **nhánh B**, tính **reported F-CASH** sau hai lần Add và delta so với nguồn. Giải thích vì sao một phép thử **Nợ = Có** có thể vẫn PASS.
4. Ở **nhánh C**, tính doanh thu **phát sinh riêng tháng 02**, số YTD đúng và số YTD có thể bị hiểu sai theo ví dụ; nêu tham số cần xác minh.
5. Đề xuất bộ lọc để mở **Group Data Analysis** chỉ so reported data của EXT-C, phân biệt với báo cáo sau hợp nhất.
6. Nêu hai lý do phải kiểm **partner unit và subitem** dù các phép tính số đều cân.

### 11.2. Gợi ý tự đối chiếu

**Đáp án 1 – Trial balance nguồn:**

~~~text
Tổng Nợ  = 400 + 300 + 100 + 300 = +1.100 triệu VND
Tổng Có  = −200 − 150 − 250 − 500 = −1.100 triệu VND
Tổng TB  = 0

P&L theo SAP sign = −500 + 300 = −200
Lợi nhuận trình bày kinh doanh = +200 triệu VND
~~~

**Đáp án 2 – Nhánh A, thiếu F-OPEX:**

~~~text
Tổng tệp lỗi = Tổng TB nguồn − 300 = −300
Expected F-OPEX = +300
Actual F-OPEX   = 0
Delta F-OPEX    = 0 − 300 = −300 triệu VND
~~~

Kiểm **(i) file gốc đã nộp so với TB được duyệt, source line và mapping**, **(ii) Data Collection task log và ACDOCU reported F-OPEX**. Nếu dòng **có ở nguồn nhưng không có trong tệp** thì nguyên nhân trước import; nếu **có trong tệp nhưng không có ACDOCU**, kiểm mapping, master validity hoặc import errors.

**Đáp án 3 – Nhánh B, Add trùng:**

~~~text
Source F-CASH = +400
Lần upload 1  = +400
Lần upload 2 theo Add = +400 bổ sung
Reported F-CASH sau 2 lần = +800
Delta so nguồn = +800 − 400 = +400 triệu VND
~~~

Nếu các dòng khác cũng bị nhân đôi **cùng tỷ lệ**, tổng Nợ và Có cũng tăng gấp đôi nhưng **tổng TB vẫn bằng 0**. Phải kiểm **file batch history, update mode và delta từng FS item**, không chỉ balance equality.

**Đáp án 4 – Nhánh C, periodic/YTD:**

~~~text
YTD tháng 01 = 300
YTD tháng 02 = 480
Phát sinh riêng tháng 02 = 480 − 300 = 180
Nếu tháng 02 nhập 480 như periodic, YTD mô phỏng = 300 + 480 = 780
Chênh do hiểu sai period = 780 − 480 = +300 triệu VND
~~~

Kiểm **PERIODICAL**, kỳ báo cáo, giá trị source đã là **periodic hay YTD**, và cách Group Reporting chuyển dữ liệu theo template/release.

**Đáp án 5 – Report filter:** chọn đúng **version, EXT-C, fiscal year 2027/period 12, local currency VND, posting level 00, document type của phương thức upload**, chế độ periodic/YTD phù hợp. Nếu báo cáo chọn group currency hoặc tự cộng posting level 10/20, chưa phải phép so tệp nguồn với reported data.

**Đáp án 6 – Dimension:** partner cần cho **đối ứng AR/AP, doanh thu/chi phí nội bộ và elimination**, subitem cần cho **biến động tài sản/vốn chủ, transaction type và breakdown** tùy FSI. Cả hai có thể sai hoặc trống **trong khi tổng Nợ/Có vẫn cân**.

### 11.3. Bài tập mở

Giả sử đối chiếu EXT-C đã khớp từng FS item, nhưng sau Currency Translation báo cáo group currency lệch so với phép nhân một tỷ giá cuối kỳ. Hãy kiểm:

1. **FS item translation method:** khoản mục sử dụng closing rate, average rate, historical rate hay cấu hình đặc thù?
2. **Effective exchange rates, fiscal year/period, currency type và date** có đúng không?
3. Có **currency translation difference/CTA** được sinh tự động không?
4. Report đang lọc **reported** hay **translated/standardized/consolidated** amount?

Không kết luận lỗi upload khi dữ liệu **reported local currency đã khớp** nhưng dữ liệu đã qua translation có bút toán và tỷ giá khác.

## 12. Checklist bàn giao cho nhóm Group Reporting

Một consolidation unit được đề nghị **ready for consolidation** khi có đủ:

| Nhóm kiểm soát | Bằng chứng tối thiểu | Kết quả |
|---|---|---|
| **Phạm vi** | Version, year/period, unit, group/COA, currency, reporting cutoff | Đúng và được duyệt |
| **Nguồn SAP** | TB FI nguồn, ledger/company code, release task log | Không còn posting chưa release trong scope |
| **Nguồn ngoài SAP** | TB/chi tiết đã ký duyệt, file hash/batch, mapping version, submitter | Có nguồn chuẩn và đúng phiên bản |
| **Import/release** | Data Monitor log, job/run ID, số accepted/rejected, update mode | Không còn lỗi trọng yếu |
| **Reported values** | Bảng từng FS item trước/sau, delta, sign và period mode | Trong tolerance được duyệt |
| **Master/Breakdown** | Mapping FS item, consolidation unit, partner, subitem, currency | Đủ và hợp lệ |
| **Validation** | Line Item Validation và Reported Data Validation | Không còn lỗi cần chặn bước sau |
| **Intercompany** | Các cặp partner, reconciliation statement và xử lý chênh lệch | Khớp hoặc có ngoại lệ được phê duyệt |
| **Net Income** | Status và kết quả Calculate Net Income khi cần | Tính đúng và không double count |
| **Audit trail** | Source document/row → target journal, người xử lý, ngày, diễn giải, phê duyệt | Truy được từ số báo cáo về nguồn |

Không đóng chênh chỉ vì hai tổng cuối đều bằng nhau. Với nhóm có nhiều nguồn, nên lập **biên bản riêng cho mỗi consolidation unit/kênh dữ liệu**, sau đó tổng hợp tình trạng readiness theo group. Những chênh lệch còn mở cần được phân loại, gán owner, ngày xử lý và mức ảnh hưởng tài chính.

## 13. Những điều cần nhớ

1. **Nguồn SAP tích hợp** thường đi qua **Release Universal Journals** từ ACDOCA; **đơn vị ngoài hệ thống** thường qua **Data Collection**, file, GRDC hoặc API. Hai tuyến hội tụ ở **reported data trong ACDOCU**.
2. So số chỉ có ý nghĩa khi khớp **version + consolidation unit + fiscal year/period + FS item + currency + posting level/document type + dimension bắt buộc**.
3. Phân biệt **periodic/YTD**, **Nợ+/Có− với business sign**, và **local/group currency** trước khi kết luận chênh.
4. **File upload thành công** không chứng minh file đầy đủ; **trial balance cân** không chứng minh mapping, partner hoặc subitem đúng.
5. **Re-upload Add** có thể làm dữ liệu bị cộng lần hai dù tổng báo cáo vẫn cân; chọn **update mode** dựa trên bản sửa và phạm vi thực tế.
6. **Line Item Validation, Reported Data Validation và kiểm intercompany** phục vụ các rủi ro khác nhau; phải đọc rule và bằng chứng chi tiết.
7. **Nhóm báo cáo sau hợp nhất** đã có standardization, currency translation, eliminations; muốn kiểm **đầu vào** phải lọc đúng **reported layer**.
8. Mỗi sai lệch cần có **source row/journal, expected, actual, delta, nguyên nhân, thao tác được duyệt và kết quả kiểm lại**.

## Tài liệu tham khảo

Các tài liệu SAP chính thức dưới đây giúp xác minh khái niệm và màn hình; chọn **đúng release/deployment model** của doanh nghiệp vì một số tính năng và app thay đổi theo phiên bản:

1. [SAP Learning – Acquiring Data](https://learning.sap.com/courses/explaining-basic-concepts-group-reporting/acquiring-data_f21381de-f52d-4154-9ff0-8a5a289bbf30): các kênh lấy dữ liệu, release FI, file upload, GRDC và ACDOCU.
2. [SAP Learning – Explaining Consolidation Units](https://learning.sap.com/courses/explaining-basic-concepts-group-reporting/explaining-consolidation-units_ae6aef94-51eb-4675-8b74-b9bac325b01b): integrated và non-integrated consolidation units.
3. [SAP Help – Data Monitor](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/7f023b8f3d00435b8973c5ba49b46e9f.html): các task data collection, reported validation, net income, currency translation và trạng thái.
4. [SAP Help – Flexible Upload of Reported Financial Data](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/03caba7eac06470ebfd8fd769f5e2e19.html): template file, dòng P/D/2, upload method, trường amount/currency và các điều kiện.
5. [SAP Learning – Uploading Reported Financial Data](https://learning.sap.com/courses/applying-business-processes-in-enterprise-performance-management/uploading-reported-financial-data_b2e8742f-1b8c-414c-b933-4517971ff82b): update modes, PERIODICAL, CUSTSIGN, NSEP, DOCTY và TOTALS.
6. [SAP Learning – Describing Posting Levels and Document Types](https://learning.sap.com/courses/explaining-basic-concepts-group-reporting/describing-posting-levels-and-document-types_ab40ffc2-fe6e-4116-a497-d4a0ba1ada4f): phân biệt dữ liệu và audit trail theo posting level/document type.
7. [SAP Learning – Describing Breakdown Categories and Subitems](https://learning.sap.com/courses/explaining-basic-concepts-group-reporting/describing-breakdown-categories-and-subitems_aa4fc61f-8127-4b73-a118-b53f072c3b58): các dimension bắt buộc/tuỳ chọn cho từng FS item.
8. [SAP Learning – Validating Data](https://learning.sap.com/courses/explaining-basic-concepts-group-reporting/validating-data_b85b7ede-ca1e-4734-b3b0-aff2cbd3dcde): line item, reported, standardized, consolidated data validation.
9. [SAP Help – Manage Data Validation Tasks: Reported Data](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/2cd256b941dd4b6ebeb7888be48a7159.html): kiểm reported data theo unit/period và phân tích rule fail.
10. [SAP Learning – Discussing the Prerequisites of Data Mapping](https://learning.sap.com/courses/configuring-sap-group-reporting-data-collection/discussing-the-prerequisites-of-data-mapping_af9938f4-353a-4a18-b907-604544d25490): document types của GRDC Data Mapping và điều kiện chạy.
11. [SAP Learning – Outlining GRDC on BTP](https://learning.sap.com/courses/applying-business-processes-in-enterprise-performance-management/outlining-group-reporting-data-collection-grdc-on-btp_ddb988c4-87d6-4a14-a175-80f5b010ecac): Data Mapping và Input Forms cho các đơn vị ngoài SAP.
12. [SAP Learning – Uploading Reported Financial Data and Group Data Analysis](https://learning.sap.com/courses/explaining-corporate-close-with-group-reporting/uploading-reported-financial-data_f598e1f2-648b-4470-b8df-e3fe4f97318a): truy kết quả import và lọc posting level/document type.

> **Giới hạn bài học:** Các mã F-CASH, F-AR, SAP-A, EXT-B, EXT-C và các giá trị triệu VND là **dữ liệu giả định**; không phải danh mục tiêu chuẩn SAP hoặc số liệu một doanh nghiệp cụ thể. Số ID task, document type và upload parameter phải được xác minh với **cấu hình, tài liệu và release thực tế** trước khi triển khai, điều chỉnh hoặc chốt báo cáo tài chính.
