# Ánh xạ năm và kỳ tài chính với lịch được sử dụng

> **Trọng tâm bài học:** ánh xạ ngày và năm–kỳ nguồn sang đúng lịch tài chính, đồng thời giữ khóa chứng từ và ngữ nghĩa của từng trục báo cáo. **Nguyên tắc cốt lõi:** chỉ nghiệm thu khi lịch, vai trò ngày, phiên bản và tập khóa từng kỳ đều đúng; tổng tiền toàn bộ không thay thế được bằng chứng phân loại qua ngày biên.

## Mục tiêu học tập

1. Phân biệt kỳ kế toán nguồn, tháng dương lịch và lịch báo cáo chung bằng khoảng ngày và tập chứng từ cụ thể.
2. Thiết kế khóa lịch, vai trò ngày và điều kiện nối để mỗi dòng kỳ thường có đúng một ánh xạ.
3. Tính và giải thích chênh lệch giữa hai bộ lọc năm khi các công ty sử dụng lịch khác nhau.
4. Kiểm chứng nhãn năm, khóa lọc, drill-down và export mà không ghi đè năm–kỳ nguồn.
5. Lập tiêu chí nghiệm thu cho lịch thiếu, lịch trùng, ngày biên, lịch tuần và kỳ ngoài phạm vi hỗ trợ.

Một dòng có ngày ghi sổ `2027-03-31` không nhất thiết thuộc năm tài chính 2027, kỳ 003. Với lịch bắt đầu tháng 4 và đặt tên năm theo năm bắt đầu, ngày đó có thể thuộc năm tài chính 2026, kỳ 012. Nếu báo cáo dùng tháng của ngày ghi sổ để thay cho kỳ tài chính, tổng toàn bộ dữ liệu vẫn có thể đúng nhưng từng kỳ, số so sánh và lũy kế đều sai.

Bài này tập trung vào việc đưa thời gian tài chính từ chứng từ SAP tới sản phẩm dữ liệu: chọn đúng lịch, đúng vai trò ngày, giữ khóa năm–kỳ, ánh xạ không nhân dòng và chứng minh kết quả bằng tập chứng từ. Các mã công ty, mã lịch tùy chỉnh, bảng logic và số liệu thực hành là dữ liệu giả lập; không phải cấu hình có sẵn trên mọi hệ thống SAP.

## 1. Ba trục thời gian phải tách riêng

### 1.1. Ngày lịch không phải kỳ tài chính

| Khái niệm | Ví dụ | Câu hỏi được trả lời |
|---|---|---|
| Ngày ghi sổ | `2027-03-31` | Giao dịch được ghi nhận vào ngày nào theo nghiệp vụ kế toán? |
| Năm/tháng dương lịch của ngày ghi sổ | `2027-03` | Ngày này nằm trong tháng lịch nào? |
| Biến thể năm tài chính | `K4`, hoặc `ZA` giả lập | Bộ quy tắc nào chia ngày thành năm và kỳ tài chính? |
| Năm tài chính | `2026` trong lịch ZA | Ngày thuộc năm tài chính mang khóa nào? |
| Kỳ tài chính | `012` trong lịch ZA | Ngày thuộc kỳ thứ mấy của năm đó? |
| Khóa năm–kỳ | `2026012` theo định dạng logic của bài | Kỳ nào trong toàn bộ trục thời gian? |
| Nhãn hiển thị | `FY2026 P12`, `Tháng 3/2027` | Người dùng đang nhìn cách diễn đạt nào của khóa? |

SAP phân biệt năm tài chính với năm dương lịch; biến thể xác định cấu trúc kỳ. K4 là một biến thể chuẩn từ tháng 1 đến tháng 12. Không suy từ sự tồn tại của K4 rằng mọi công ty hay ledger trong hệ thống đều dùng nó. Khi chọn nguồn phải kiểm chứng ngữ cảnh lịch thực tế. [SAP Help — Fiscal Year and Fiscal Year Variant](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/7353d7531a4d424de10000000a174cb4.html)

Phải đọc giới hạn của đúng edition: tài liệu Public Edition được dẫn ở trên mô tả một biến thể áp dụng cho toàn hệ thống trong phạm vi của trang đó. Không dùng fixture đa lịch của bài làm bằng chứng rằng một tenant Public Edition có thể tự gán lịch khác nhau cho từng công ty trên ledger 0L; xác minh khả năng và cấu hình nguồn thực tế trước khi triển khai.

Đặc biệt, `Period = 001` không có nghĩa là tháng 1 trong mọi lịch. Với ZA trong bài, kỳ 001 là tháng 4; với lịch theo tuần, một kỳ có thể cắt qua hai tháng dương lịch.

### 1.2. Kỳ đã ghi ở nguồn khác với kỳ suy diễn để báo cáo

Một sản phẩm dữ liệu có thể đồng thời cần:

1. **Kỳ kế toán nguồn:** năm và kỳ đã ghi trên khoản mục, dùng đối chiếu báo cáo nguồn theo đúng ledger và công ty.
2. **Kỳ lịch báo cáo chung:** ngày ghi sổ được ánh xạ sang một lịch quản trị đã được duyệt để so sánh nhiều công ty.
3. **Tháng dương lịch:** dùng phân tích theo tháng lịch, không được đổi nhãn thành kỳ kế toán nguồn.

Giữ thành các cột khác nhau. Chẳng hạn:

```text
SourceFiscalVariant   = ZA
SourceFiscalYear      = 2026
SourceFiscalPeriod    = 012
PostingDate           = 2027-03-31
CalendarYearMonth     = 2027-03
ReportingCalendar     = G4
ReportingFiscalYear   = 2027
ReportingFiscalPeriod = 003
```

G4 ở đây là lịch báo cáo chung tháng 1–12 do tình huống quy định; nó không sửa năm trên chứng từ ZA. Một dòng có hai cách phân nhóm phục vụ hai câu hỏi là hợp lệ, miễn không ghi đè khóa nguồn hoặc để người dùng nhầm hai trục.

### 1.3. Vai trò ngày là một phần của hợp đồng

Ngày chứng từ, ngày ghi sổ, ngày tạo bản ghi và ngày cập nhật không được dùng thay nhau chỉ vì đều có kiểu Date. Trong báo cáo đối chiếu kỳ ghi sổ, đầu vào ánh xạ là **PostingDate**. Nếu cần phân tích theo DocumentDate, tạo trục riêng với tên như `DocumentDateCalendarMonth`; không tái sử dụng cột `SourceFiscalPeriod` cho kết quả đó.

Hai dòng có ngày chứng từ `2026-12-31` và ngày ghi sổ `2027-01-01` minh họa rõ lỗi này: chọn nhầm ngày sẽ đẩy doanh số sang kỳ khác, dù không mất dòng và không đổi số tiền.

## 2. Đọc hợp đồng lịch trước khi viết phép biến đổi

### 2.1. Những thông tin phải xác nhận

Không bắt đầu bằng công thức `MONTH(PostingDate)`. Trước hết cần hồ sơ sau:

| Thành phần | Nội dung cần chốt | Bằng chứng có thể dùng |
|---|---|---|
| Phạm vi nguồn | Hệ thống, môi trường, công ty, ledger, measure | Đặc tả nguồn và bộ lọc tái lập được |
| Trục đang thiết kế | Kỳ kế toán nguồn hay lịch quản trị | Tên cột, định nghĩa và người phê duyệt |
| Lịch áp dụng | Biến thể và nơi gán phù hợp với nguồn | Cấu hình hoặc dữ liệu lịch có thẩm quyền |
| Vai trò ngày | Ngày nào dùng cho ánh xạ này | Mapping từ trường nguồn, không chỉ nhãn giao diện |
| Cấu trúc năm | Tháng lịch, tháng lệch, tuần, năm ngắn | Danh sách kỳ và biên ngày đúng năm |
| Quy ước năm | Năm bắt đầu, năm kết thúc hoặc quy tắc nguồn | Một ví dụ xuyên năm đã xác nhận |
| Hạt dữ liệu lịch | Một ngày–một lịch hay một kỳ–một lịch | Khóa, tính duy nhất và khoảng hiệu lực |
| Phạm vi bao phủ | Có các ngày quá khứ/tương lai cần dùng chưa | Ngày nhỏ nhất/lớn nhất và kiểm tra thiếu ngày |
| Kỳ đặc biệt | Có lấy vào measure này không; nhận biết ở đâu | Trường kỳ nguồn và quy tắc báo cáo |
| Phiên bản | Bộ lịch nào đã dùng cho lần công bố | Định danh snapshot cấu hình và lịch sử thay đổi |

Không mặc định thông tin lịch cấp công ty là đủ cho mọi nguồn. Nếu nguồn có ngữ cảnh ledger hoặc lịch thay thế, phải xác minh theo đúng đường đọc; không tự áp cấu hình của ledger này cho ledger khác. Cũng không sao chép một hướng dẫn cấu hình giữa Public Edition, Private Edition và on-premise mà bỏ qua giới hạn phiên bản.

### 2.2. Năm bị dịch chuyển như thế nào?

Với lịch theo tháng nhưng bắt đầu tháng 4, đặt tên năm theo năm bắt đầu:

| Tháng của ngày ghi sổ | Kỳ trong năm tài chính | Năm tài chính so với năm của ngày |
|---|---|---|
| 4–12 | 001–009 | Cùng năm |
| 1–3 | 010–012 | Năm trước |

Ví dụ `2027-02-10` thuộc FY2026 P011. Nói “năm dịch -1” chỉ có nghĩa trong bảng cấu hình cụ thể; không phải phép trừ một cho mọi dòng của một công ty. Nếu năm được đặt tên theo năm kết thúc, cùng khoảng tháng 4/2026–3/2027 lại mang nhãn năm 2027.

SAP mô tả year shift và trường hợp biên kỳ không trùng tháng trong tài liệu về quan hệ năm tài chính–năm lịch. Khi triển khai hãy lấy cấu hình thực tế làm đầu vào, không dựa vào trí nhớ về mã biến thể. [SAP Help — Fiscal Year and Calendar Year](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/1952d7531a4d424de10000000a174cb4.html?version=2023.latest)

### 2.3. Giữ khóa khác với làm đẹp nhãn

Khóa định danh cần ổn định; nhãn có thể bản địa hóa. Trong mô hình logic của bài, dùng:

```text
CalendarScope + FiscalVariant + FiscalYearPeriod
S4T          + ZA            + 2026012
```

`CalendarScope` phân biệt nguồn hoặc miền cấu hình, tránh coi hai mã ZA ở hai hệ thống khác nhau là cùng một lịch. `MappingVersion` quản lý phiên bản ánh xạ; phải chọn rõ một phiên bản khi đọc dữ liệu, không join đồng thời tất cả phiên bản.

Số kỳ được chuẩn hóa ba chữ số: `001`, `002`, …, `012`. Không dùng chuỗi `2027-1`, `2027-10`, `2027-2` rồi sắp xếp văn bản. Tuy vậy, ghép chuỗi đúng hình thức chưa chứng minh ánh xạ đúng: `2027012` vẫn sai nếu ngày phải nằm trong `ZA/2026012`.

## 3. Chọn nguồn lịch và kiểm soát phép nối

### 3.1. Dữ liệu lịch trong SAP

Một số đối tượng tài liệu SAP giúp xác định đúng chức năng cần tìm:

- `I_FiscalCalendarDate`: thông tin lịch tài chính của một ngày trong một biến thể.
- `I_FiscalYearPeriod`: thông tin của một năm và kỳ thuộc biến thể.
- `I_FiscCalendarDateForCompCode`: thông tin lịch theo ngày với ngữ cảnh công ty được tài liệu mô tả.

Đây là **điểm tra cứu**, không phải lời đảm bảo mọi đối tượng đều được phép dùng cho mọi kiểu mở rộng, trích xuất hoặc kết nối. Kiểm tra edition, release, supported capabilities, trạng thái phát hành, quyền và trường thực có trong hệ thống trước khi chọn. Không suy rằng một view lịch được dùng nội bộ cũng tự động là nguồn extraction phù hợp. [SAP Help — Fiscal Calendar Date](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/4e8fc557d57a0d2be10000000a441470.html?locale=en-US&state=PRODUCTION&version=2608.500), [Fiscal Year Period](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/ec35c657d6a18a09e10000000a4450e5.html), [Fiscal Calendar Date for Company Code](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/9521a457b5b6e14ee10000000a44147b.html)

Nếu nguồn đã mang năm/kỳ kế toán, trước hết giữ nguyên chúng. Tính thêm `DerivedFiscalYear` và `DerivedFiscalPeriod` từ ngày/lịch để kiểm chứng các kỳ thông thường. Khi không khớp, phân loại nguyên nhân; không ghi đè tự động để làm kiểm thử chuyển xanh.

### 3.2. Hai loại dimension, hai kiểu quan hệ

**Bảng theo ngày:** hạt một ngày trong một lịch và một phiên bản. Dùng để suy ra năm/kỳ thông thường từ ngày. Điều kiện chọn đủ ngữ cảnh phải trả đúng một dòng.

**Bảng theo kỳ:** hạt một năm–kỳ trong một lịch. Dùng cho tên kỳ, thứ tự, quan hệ năm/quý và điều hướng kỳ trước/sau. Nó có thể chứa thành viên không ánh xạ một–một từ ngày, chẳng hạn kỳ đặc biệt.

Không join fact vào bảng kỳ bằng mỗi `FiscalPeriod`. Kỳ 001 lặp ở nhiều năm; cùng năm–kỳ còn có thể tồn tại trong nhiều biến thể. Cũng không join vào bảng ngày bằng mỗi ngày khi bảng chứa nhiều lịch.

### 3.3. Cổng kiểm tra cardinality

Mã sau minh họa **bảng logic học tập**, không phải SQL có thể dán nguyên xi vào một CDS chuẩn SAP. `SourceRows` đã được giới hạn phạm vi, quyền và snapshot; `CalendarDateMap` chứa lịch đã duyệt.

```sql
SELECT
    s.RowId,
    COUNT(c.CalendarDate) AS MatchCount
FROM SourceRows AS s
LEFT JOIN CalendarDateMap AS c
  ON c.CalendarScope = s.CalendarScope
 AND c.FiscalVariant = s.SourceFiscalVariant
 AND c.CalendarDate  = s.PostingDate
 AND c.MappingVersion = 'CAL_V1'
GROUP BY s.RowId;
```

Với tập kỳ thông thường trong bài:

- `MatchCount = 1`: có đúng một ánh xạ; còn phải kiểm tra năm/kỳ có đúng nội dung.
- `MatchCount = 0`: lịch thiếu ngày, sai biến thể, thiếu assignment hoặc sai phiên bản; không tự rơi về tháng dương lịch.
- `MatchCount > 1`: lịch/assignment bị trùng hoặc điều kiện join thiếu; chặn công bố trước khi tổng hợp.

Sau phép nối, đối chiếu số dòng, số khóa fact phân biệt, tập khóa, tổng tiền theo cùng mã tiền và số dòng không ánh xạ. `SUM` không phát hiện mọi lỗi: hai dòng bị mất có thể triệt tiêu tiền; `DISTINCT` tùy tiện có thể xóa hai khoản mục thật có cùng ngày và số tiền.

```mermaid
flowchart TD
    A["Chứng từ trong phạm vi được phép"] --> B["Giữ ngày và năm kỳ nguồn"]
    B --> C["Chọn trục phân tích và vai trò ngày"]
    C --> D["Xác định lịch cùng phiên bản"]
    D --> E["Nối với dữ liệu lịch"]
    E --> F{"Mỗi dòng có đúng một ánh xạ?"}
    F -->|"Không"| G["Chặn công bố và ghi lỗi khóa"]
    F -->|"Có"| H["So kỳ suy diễn với kỳ nguồn"]
    H --> I["Đối chiếu khóa và tổng từng kỳ"]
    I --> J["Kiểm tra nhãn bộ lọc và drill-down"]
    J --> K["Lưu hồ sơ nghiệm thu đúng phạm vi"]
```

## 4. Ví dụ hoàn chỉnh: cùng ngày nhưng khác năm và kỳ

### 4.1. Hợp đồng của tình huống

Tập dữ liệu giả lập `DOC_V1` tại snapshot `T0` là toàn bộ tập được phép của measure `SignedNetRevenueVND` trong phạm vi thử từ `2026-01-01` đến hết `2028-03-31`. Ngoài mười dòng dưới đây không có phát sinh nào khác trong phạm vi này; vì thế kỳ không có dòng được biết là không phát sinh **trong fixture**, không suy thành quy tắc cho dữ liệu production thiếu tải.

Đây là fixture phân tích logic đa lịch, không xác nhận một cấu hình triển khai của edition/release cụ thể. Nếu thực tế lấy từ nhiều hệ thống hoặc miền lịch, phải giữ chúng trong CalendarScope và khóa đầy đủ thay vì gộp tên S4T giả lập thành một nguồn thật.

Quy ước:

- Hệ thống và miền lịch `S4T`; ledger `0L`; tiền báo cáo đã xác lập là VND, không thực hiện quy đổi tiền ở bài này.
- Công ty `1000` dùng K4: tháng 1–12, năm tài chính trùng năm lịch.
- Công ty `2000` dùng `ZA`: lịch giả lập tháng 4–3, khóa năm theo **năm bắt đầu**; kỳ 001 là tháng 4.
- Gán lịch giữ nguyên trên toàn phạm vi; phiên bản ánh xạ `CAL_V1`.
- Dữ liệu chỉ có kỳ thông thường; không có số dư đầu kỳ, kỳ 000 hay kỳ đặc biệt.
- Ngày trong bảng là kiểu Date nghiệp vụ, không phải timestamp cần đổi múi giờ.
- Các số tiền trong bảng ghi bằng **triệu VND** cho dễ tính; cột thực nghiệm lưu số VND đầy đủ. Ví dụ 100 nghĩa là `100000000 VND`.
- `RowId` là bí danh học tập; mỗi dòng có số chứng từ riêng `77000000XX`, với XX là số của dòng, item `001`. Khóa nguồn gồm hệ thống, ledger, công ty, năm tài chính nguồn, số chứng từ và item. Không lấy RowId giả lập làm khóa chung cho một triển khai thật.

### 4.2. Chứng từ và kỳ nguồn

| RowId | Công ty | Ngày chứng từ | Ngày ghi sổ | Lịch nguồn | FY nguồn | Kỳ nguồn | Triệu VND |
|---|---|---|---|---|---|---|---|
| R01 | 1000 | 2026-12-30 | 2026-12-31 | K4 | 2026 | 012 | 100 |
| R02 | 1000 | 2026-12-31 | 2027-01-01 | K4 | 2027 | 001 | 40 |
| R03 | 1000 | 2027-03-30 | 2027-03-31 | K4 | 2027 | 003 | -10 |
| R04 | 1000 | 2027-03-31 | 2027-04-01 | K4 | 2027 | 004 | 70 |
| R05 | 2000 | 2026-12-30 | 2026-12-31 | ZA | 2026 | 009 | 200 |
| R06 | 2000 | 2026-12-31 | 2027-01-01 | ZA | 2026 | 010 | 60 |
| R07 | 2000 | 2027-03-30 | 2027-03-31 | ZA | 2026 | 012 | 80 |
| R08 | 2000 | 2027-03-31 | 2027-04-01 | ZA | 2027 | 001 | 90 |
| R09 | 2000 | 2027-04-01 | 2027-04-01 | ZA | 2027 | 001 | -20 |
| R10 | 2000 | 2027-03-31 | 2027-03-31 | ZA | 2026 | 012 | -15 |

R02, R04, R06 và R08 có ngày chứng từ trước ngày ghi sổ và nằm ở phía khác của một biên. Chúng cố ý làm phép thử phát hiện chọn nhầm trường ngày. Dấu âm là số đã chuẩn hóa của measure, không phải lỗi cần chuyển về trị tuyệt đối.

### 4.3. Ánh xạ tối thiểu để kiểm tra bốn ngày

Bảng này là phần trích của lịch, không phải toàn bộ lịch CAL_V1. Tất cả ngày cần dùng trong phạm vi phải có ánh xạ tương ứng, không chỉ bốn ngày có phát sinh.

| Lịch | Ngày | FY suy diễn | Kỳ suy diễn | Khóa năm–kỳ | Khoảng ngày của kỳ |
|---|---|---|---|---|---|
| K4 | 2026-12-31 | 2026 | 012 | 2026012 | 2026-12-01 đến 2026-12-31 |
| K4 | 2027-01-01 | 2027 | 001 | 2027001 | 2027-01-01 đến 2027-01-31 |
| K4 | 2027-03-31 | 2027 | 003 | 2027003 | 2027-03-01 đến 2027-03-31 |
| K4 | 2027-04-01 | 2027 | 004 | 2027004 | 2027-04-01 đến 2027-04-30 |
| ZA | 2026-12-31 | 2026 | 009 | 2026009 | 2026-12-01 đến 2026-12-31 |
| ZA | 2027-01-01 | 2026 | 010 | 2026010 | 2027-01-01 đến 2027-01-31 |
| ZA | 2027-03-31 | 2026 | 012 | 2026012 | 2027-03-01 đến 2027-03-31 |
| ZA | 2027-04-01 | 2027 | 001 | 2027001 | 2027-04-01 đến 2027-04-30 |

`K4/2026012` và `ZA/2026012` **không** cùng kỳ ngày: một bên tháng 12/2026, bên kia tháng 3/2027. Không thể bỏ biến thể chỉ vì chuỗi năm–kỳ bằng nhau.

### 4.4. Tính độc lập các tổng chuẩn

Trước tiên đối chiếu toàn tập:

```text
1000 = 100 + 40 - 10 + 70              = 200 triệu VND, 4 dòng
2000 = 200 + 60 + 80 + 90 - 20 - 15   = 395 triệu VND, 6 dòng
Tổng = 595 triệu VND, 10 dòng, 10 khóa nguồn phân biệt
```

Sau đó đối chiếu **cả khóa lẫn số tiền** theo trục cần nghiệm thu:

| Lựa chọn | Tập RowId kỳ vọng | Tổng triệu VND | Ý nghĩa |
|---|---|---|---|
| 1000, K4/FY2026/P012 | R01 | 100 | Kỳ tháng 12 của lịch nguồn 1000 |
| 1000, K4/FY2027/P001 | R02 | 40 | Kỳ tháng 1 của lịch nguồn 1000 |
| 1000, K4/FY2027/P003 | R03 | -10 | Kỳ tháng 3 của lịch nguồn 1000 |
| 2000, ZA/FY2026/P009 | R05 | 200 | Kỳ thứ chín, nhưng là tháng 12/2026 |
| 2000, ZA/FY2026/P010 | R06 | 60 | Tháng 1/2027 vẫn thuộc FY2026 |
| 2000, ZA/FY2026/P012 | R07, R10 | 65 | Tháng 3/2027 của 2000 |
| 2000, ZA/FY2027/P001 | R08, R09 | 70 | Tháng 4/2027, không phải tháng 1 |
| Tháng lịch 2027-03, hai công ty | R03, R07, R10 | 55 | Cùng tháng lịch, khác khóa kỳ nguồn |
| Tháng lịch 2027-04, hai công ty | R04, R08, R09 | 140 | Tháng 4 theo ngày ghi sổ |

Không cộng các hàng của bảng này thành một tổng mới vì các lựa chọn có phần giao nhau. Mỗi hàng là một phép kiểm thử độc lập xuất phát từ DOC_V1.

### 4.5. Vì sao một bộ lọc “FY2027” có thể gây hiểu nhầm?

Trên trục **năm nguồn**, FY2027 của 1000 là tháng 1–12/2027; FY2027 của 2000 là tháng 4/2027–3/2028. Tổng dữ liệu mẫu dưới điều kiện `SourceFiscalYear = 2027` là:

- 1000: R02 + R03 + R04 = `40 - 10 + 70 = 100`.
- 2000: R08 + R09 = `90 - 20 = 70`.
- Cộng bằng 170 triệu VND, nhưng các cửa sổ thời gian khác nhau.

Con số 170 đúng với bộ lọc đã viết, chưa chắc đúng câu hỏi “doanh thu chung của năm dương lịch 2027”. Nếu yêu cầu là cùng khoảng ngày tháng 1–12/2027, trục báo cáo G4 phải trả R02, R03, R04, R06, R07, R08, R09, R10, tổng **295 triệu VND**. Chênh `295 - 170 = 125` chính là R06 + R07 + R10, không phải sai tỷ giá hay mất tải.

Tương tự, FY2026 trên trục nguồn có tổng 425 triệu: R01 100 của 1000 và R05/R06/R07/R10 325 của 2000. Không dùng tổng này để đối chiếu doanh thu tháng 1–12/2026 chung, vốn chỉ có R01/R05 = 300 trong fixture.

### 4.6. Bốn lỗi có thể tái hiện mà không đổi chứng từ

**Lỗi A — dùng năm/tháng của PostingDate cho cả hai công ty.** R05 bị đẩy từ ZA/FY2026/P009 sang 2026/P012; R06 từ 2026/P010 sang 2027/P001; R07/R10 từ 2026/P012 sang 2027/P003; R08/R09 từ 2027/P001 sang 2027/P004. Tổng vẫn 595 nên kiểm tra một tổng không bắt được lỗi.

**Lỗi B — dùng DocumentDate để suy kỳ ghi sổ.** Riêng R08 bị chuyển từ ZA/FY2027/P001 sang ZA/FY2026/P012. Nếu chỉ đổi dòng này, kỳ ZA/FY2026/P012 tăng từ 65 lên 155 và kỳ ZA/FY2027/P001 giảm từ 70 xuống -20. Tổng vẫn 595. Khi kiểm thử lỗi chọn trường ngày cho toàn pipeline, phải tính lại cả R02/R04/R06; không cộng kết quả ca một dòng như thể là ca toàn pipeline.

**Lỗi C — join bảng ngày bằng ngày mà không có biến thể.** Với đúng hai lịch K4/ZA cùng bao phủ các ngày, mỗi fact khớp hai dòng lịch. Kết quả là 20 dòng và 1.190 triệu VND thay vì 10 dòng và 595. Đổi sang `COUNT(DISTINCT RowId)` chỉ che số dòng bị nhân; tiền vẫn sai.

**Lỗi D — đổi nhãn nhưng không kiểm chứng ánh xạ bộ lọc.** Hiển thị ZA/FY2026 bằng nhãn FY2027 theo năm kết thúc và gửi khóa nguồn 2026 là đúng nếu quy ước này đã được duyệt, hiển thị rõ và chọn đúng khoảng tháng 4/2026–3/2027. Lỗi xảy ra khi chỉ đổi chữ hiển thị, không ghi quy ước, hoặc gửi nhầm khóa nguồn 2027 theo nhãn mới. Kiểm chứng payload và tập dòng thực tế; không sửa trực tiếp FiscalYear nguồn từ 2026 thành 2027.

### 4.7. Vì sao thiết kế như vậy?

1. **Giữ khóa và kỳ nguồn:** cần mở lại đúng chứng từ và đối chiếu với báo cáo SAP. Khóa nguồn không được đổi theo lựa chọn nhãn của người xem.
2. **Có riêng trục G4:** đáp ứng câu hỏi quản trị cùng khoảng ngày mà không ép hai công ty đổi lịch kế toán.
3. **Chọn phiên bản CAL_V1:** nếu lịch được sửa hoặc bổ sung, có thể giải thích lần công bố cũ và lần tính lại khác nhau ở đâu.
4. **Kiểm tra tập khóa từng kỳ:** tổng toàn bộ không đổi khi phân loại sai, nên cần biết chính xác R06/R07/R10 đang nằm trong bộ lọc nào.

Sản phẩm bàn giao gồm hợp đồng lịch, mapping cột, phần lịch sử dụng, DOC_V1, bảng kết quả kỳ vọng, danh sách ngoại lệ, cấu hình bộ lọc và bằng chứng drill-down. Đây là thiết kế và phép tính trên fixture, không phải tuyên bố đã thực thi trên một tenant SAP thật.

### 4.8. Phiếu nghiệm thu đầu-cuối đã điền cho fixture

Bộ bàn giao mẫu có mã logic **FC-MAP-V1**. Người phát triển triển khai mapping ở lớp dữ liệu, người phụ trách báo cáo kiểm tra filter/nhãn và người xác nhận lịch đối chiếu quy tắc nguồn. Đây là phân công trong tình huống học tập, không phải tên vai trò hay workflow mặc định SAP.

```text
AcceptancePackage: FC-MAP-V1
Input: DOC_V1 / CAL_V1 / snapshot T0
Scope: S4T / ledger 0L / hai công ty 1000 và 2000 / quyền toàn fixture
Measure: SignedNetRevenueVND; giữ số có dấu; không quy đổi tiền
DateRole: PostingDate; giữ DocumentDate để phát hiện chọn nhầm
SourceAxisKey: CalendarScope + SourceFiscalVariant + SourceFiscalYearPeriod
ReportingAxis: G4, tháng 1–12 theo PostingDate; không ghi đè kỳ nguồn
JoinGate: mỗi dòng kỳ thường MatchCount = 1 trước tổng hợp
Baseline: 10 dòng / 10 khóa nguồn / 595000000 VND
SourceFY2027: R02,R03,R04,R08,R09 / 5 dòng / 170000000 VND
G4FY2027: R02,R03,R04,R06,R07,R08,R09,R10 / 8 dòng / 295000000 VND
Bridge_G4_minus_Source: R06,R07,R10 / +125000000 VND
ExceptionPolicy: chặn kết quả mới khi thiếu/trùng lịch; không fallback K4
ReleaseScope: kiểm chứng fixture; runtime SAP chỉ ký sau bằng chứng thực
```

Đường nghiệm thu sau nối hợp đồng ở mục 4.1, điều kiện join mục 3.3 và kết quả mục 4.4–4.5 thành một sản phẩm có thể thực hiện lại. Cột quan sát là **kết quả mô phỏng từ fixture**, không phải lời xác nhận đã chạy một hệ thống SAP.

| Cổng | Given — điều kiện | When — thao tác | Then — quan sát mô phỏng và kết luận |
|---|---|---|---|
| G1 — nhận nguồn | DOC_V1/T0, quyền toàn fixture | Đếm dòng, khóa và tổng theo công ty | 1000 có 4 dòng/200 triệu; 2000 có 6 dòng/395 triệu; tổng 10/10/595 triệu, đạt cổng nguồn |
| G2 — ánh xạ | G1 đạt, chọn đúng CAL_V1 và biến thể mỗi dòng | Nối lịch rồi so năm–kỳ thường với nguồn | Mỗi dòng MatchCount 1; R06 là ZA/2026010, R08 là ZA/2027001; giữ 10 dòng và 595 triệu, đạt mapping |
| G3 — so hai trục | Kết quả G2, không đổi tập quyền hay measure | Lọc riêng SourceFY2027 rồi G4FY2027 | Lần lượt 170 và 295 triệu với đúng 5 và 8 khóa nêu trên; cầu nối +125 truy được R06/R07/R10, không tạo bút toán ép khớp |
| G4 — đi tới chi tiết | Chọn 2000, ZA/FY2026/P012 trên trục nguồn | Drill-down và export dưới cùng ngữ cảnh | Chỉ R07/R10, hai dòng, 65000000 VND; nhãn mô tả tháng 3/2027, đạt tuyến chi tiết của fixture |
| G5 — thiếu lịch | Ca T10 độc lập xóa ZA/2027-03-31 | Chạy lại cổng ánh xạ | R07/R10 MatchCount 0; không công bố 530 triệu như tổng mới đầy đủ và không dùng K4; hành vi chặn đúng, nhưng lần dữ liệu này chưa được chứng nhận |
| G6 — khôi phục | Sửa lịch từ nguồn có thẩm quyền, chọn lại CAL_V1 hợp lệ | Chạy lại G1–G4, không tái dùng nhãn PASS cũ | Trở lại 10 khóa/595 triệu, chi tiết 65 triệu và cầu nối 125 triệu; chỉ ký fixture khi toàn bộ bằng chứng khớp |

Với người chỉ có quyền công ty 1000, dùng ca T13 riêng và phạm vi kỳ vọng 4 dòng/200 triệu; không mượn quyền toàn fixture để giải thích kết quả ngoài quyền. Bằng chứng bàn giao giữ request, khóa và mapping tương ứng đối tượng nhận; nếu không thu được nguồn lịch hoặc kết quả runtime thì đánh dấu phần đó BLOCKED, không suy PASS từ phép tính tay.

## 5. Lịch theo tuần, năm ngắn và kỳ không suy được từ ngày

### 5.1. Không tổng quát hóa công thức tháng lệch

Công thức quay vòng tháng chỉ phù hợp với quy tắc ZA đã nêu. Nó không thay thế được lịch theo tuần, năm ngắn hoặc lịch có biên thay đổi theo năm. SAP có các lịch phụ thuộc năm; năm tài chính rút ngắn cần được xử lý theo năm cụ thể. [SAP Help — Shortened Fiscal Year, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/f83a54e8d17e4ab792648c55db916dc6.html)

Ví dụ độc lập `W5` giả lập có ba kỳ đầu FY2027 như sau, không cộng với DOC_V1:

| Kỳ W5 | Ngày đầu | Ngày cuối | Số ngày |
|---|---|---|---|
| 001 | 2027-02-01 | 2027-02-28 | 28 |
| 002 | 2027-03-01 | 2027-03-28 | 28 |
| 003 | 2027-03-29 | 2027-05-02 | 35 |

Ngày `2027-03-28` là P002; `2027-03-29` và `2027-04-01` đều là P003. Chia theo tháng sẽ tách hai ngày cuối sang tháng 3 và tháng 4, sai với lịch W5. Đây chỉ là trích đoạn quý đầu của fixture W5, không đủ dùng như lịch toàn năm.

Với lịch có tuần thứ 53, lấy kỳ chứa tuần đó từ lịch đúng năm. Không kết luận một năm có 53 tuần chỉ vì nó là năm nhuận dương lịch; không sao chép toàn bộ biên của năm trước rồi cộng 365 ngày. Đối chiếu phạm vi so sánh cùng kỳ: cùng số kỳ chưa chắc có cùng số ngày.

### 5.2. Phân biệt lịch hợp lệ và kỳ đang mở

Ánh xạ `2027-04-01 → ZA/FY2027/P001` trả lời ngày nằm trong kỳ nào. Nó không trả lời kỳ đó đang được phép ghi sổ hay đã khóa. Trạng thái mở/đóng kỳ là quy tắc vận hành khác; không loại dữ liệu lịch sử khỏi báo cáo chỉ vì kỳ nay đã đóng.

Tương tự, việc mô hình phân tích có một thành viên kỳ tương lai không có nghĩa người dùng được quyền ghi bút toán hoặc ghi kế hoạch vào đó. Không thay đổi cấu hình tài chính để làm bài kiểm tra mapping.

### 5.3. Kỳ đặc biệt là giới hạn của ánh xạ từ ngày

Trong mô hình FI có kỳ đặc biệt cho thao tác khóa sổ; ngày ghi sổ vẫn nằm trong kỳ thông thường cuối cùng. Vì vậy một phép tra chỉ bằng ngày/lịch không đủ để phân biệt một dòng kỳ 012 với một dòng kỳ 013 trên cùng ngày. [SAP Help — Special Periods (Adjustment Periods)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/e45f5a3a62cc4e3ebcc7d18fa7eeb3a3.html)

Bài này không mở rộng fixture sang xử lý khóa sổ. Yêu cầu tối thiểu là giữ `SourceFiscalPeriod`, nhận diện ngoại lệ và có chính sách riêng trước khi công bố tổng có/không có kỳ đặc biệt. Không biến 013 thành tháng 1 năm sau; không ép mọi kỳ nguồn khớp kỳ suy từ ngày rồi sửa chứng từ khi không khớp.

## 6. Đưa ngữ nghĩa vào BW/4HANA, Datasphere và SAC

### 6.1. BW/4HANA: không bỏ biến thể khi dùng năm/kỳ

Trong mô hình thời gian BW, `0FISCPER` có quan hệ compounding với `0FISCVARNT`. Do đó cùng giá trị năm/kỳ nhưng khác biến thể không nên bị xem là một thành viên độc lập có cùng nghĩa. Xác minh kiểu dữ liệu, khóa nội bộ/ngoài và cách variable nhận giá trị trong đối tượng BW thực tế. [SAP Support Content — Time Characteristics: 0FISCPER](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361384748.html)

Đối với fixture, bộ lọc nguồn 2000 phải chỉ đúng ZA/FY2026/P012, không chỉ chuỗi `2026012`. Kiểm tra cả biến thể mặc định, giá trị truyền từ ứng dụng gọi và nội dung export. Không tự bỏ compounding ở lớp trích xuất chỉ để làm tên cột ngắn.

### 6.2. Datasphere: khai báo fiscal semantics không tạo ra lịch đúng thay bạn

Tài liệu Datasphere quy định các semantic type fiscal, trong đó năm có dạng `YYYY`, kỳ `PPP`, năm–kỳ `YYYYPPP`; dimension fiscal time cần mang đúng ngữ nghĩa. Đây là hình thức biểu diễn, không phải thuật toán suy ra FY từ ngày. [SAP Help — Specify Semantic Types for Measures and Attributes](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/f7272c0e8be34ce782d04304580c0243.html)

Giữ dimension lịch đúng hạt, kiểm tra tính duy nhất trước khi association với fact. Đối với mô hình có fiscal time dimension, kiểm tra giá trị biến Fiscal Variant, kể cả giá trị mặc định ảnh hưởng preview; đừng tưởng tất cả lịch đều đang được xem nếu một giá trị đã được áp dụng. [SAP Help — Add a Fiscal Time Dimension](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/6d1ff7426b6342d7892697407bded26f.html)

Với báo cáo đa lịch, cần quyết định có yêu cầu chọn một lịch tại một thời điểm, tách mô hình/ngữ cảnh hay dùng trục quản trị chung. Không suy rằng một analytic model tự biểu diễn đồng thời mọi biến thể với mọi phép tính thời gian. Chọn phương án theo khả năng release và kiểm thử tuyến SAC tiêu thụ thực tế.

### 6.3. SAC: kiểm tra cả khóa lọc và nhãn năm

Tài liệu Date Settings của SAC mô tả việc chọn tháng bắt đầu, quy ước đặt tên theo năm bắt đầu/kết thúc và cách hiển thị kỳ/tháng. Khả năng và vị trí thiết lập còn tùy loại model, kết nối và phiên bản; không mặc định một story live đọc kỳ nguồn có thể sửa bằng cách bật một tùy chọn của import model. [SAP Help — Date Settings, tài liệu 2026.8](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/badfaaf60f6140a3bbd91ac40b6b414f.html)

Bộ kiểm tra cho fixture:

1. Hiển thị rõ đang dùng **kỳ nguồn** hay **tháng/lịch báo cáo chung**.
2. Chọn 2000, ZA/FY2026/P012; xác nhận 65 triệu và đúng R07/R10.
3. Đổi nhãn năm theo thiết kế đã duyệt; kiểm tra khóa lọc, khoảng ngày và tập dòng không bị đổi ngoài ý muốn.
4. Kiểm tra drill-down, bookmark/variant nếu dùng, export và bộ lọc được truyền giữa các trang.
5. Thử người dùng chỉ được phép xem 1000: không trả dòng 2000 để giải thích lịch ZA. Khác tổng vì khác quyền phải được nhận diện đúng.

Không dùng một nhãn “Tháng này” chung cho hai trục khi cửa sổ ngày khác nhau. Nếu cần “kỳ tài chính hiện tại”, phải ghi ngày tham chiếu và lịch dùng để xác định hiện tại, rồi kiểm tra đúng ngày sát biên.

## 7. Quy trình kiểm chứng và hồ sơ nghiệm thu

### 7.1. Thực hiện theo thứ tự giảm khả năng che lỗi

1. Chốt contract: measure, snapshot, quyền, công ty/ledger, trục thời gian và vai trò ngày.
2. Đọc kỳ nguồn và cấu hình lịch hợp lệ; xác nhận ít nhất một ngày đầu/cuối năm bằng người có thẩm quyền.
3. Kiểm tra dữ liệu lịch: khóa duy nhất, ngày phủ đủ, biên kỳ không hở hoặc chồng trong ngữ cảnh đã chọn.
4. Ánh xạ vào cột suy diễn, chưa thay cột nguồn; lưu số lần khớp và lỗi.
5. So sánh kỳ nguồn với kỳ suy diễn cho các kỳ thông thường; phân loại ngoại lệ.
6. So sánh số dòng, khóa phân biệt và tổng có dấu trước/sau join.
7. So tập khóa và số tiền theo từng năm–kỳ, đặc biệt các biên 31/12–01/01, 31/03–01/04 của fixture.
8. Kiểm tra trên tuyến truy vấn, mô hình và giao diện thực tế; xác nhận bộ lọc không đổi trục hoặc giá trị mặc định.
9. Lưu bằng chứng ở phạm vi người nhận được phép xem; ghi rõ kiểm chứng fixture khác với kết quả runtime.

### 7.2. Ma trận ca kiểm thử tối thiểu

Các ca dưới đây độc lập; nếu thay fixture để tạo lỗi, khôi phục DOC_V1/CAL_V1 trước ca kế tiếp.

| Ca | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| T01 | Mapping cả mười dòng kỳ thường | Mỗi dòng khớp đúng 1; 10 khóa; tổng 595 triệu VND |
| T02 | Chọn R06, ngày ghi sổ 2027-01-01, ZA | FY2026/P010, không phải FY2027/P001 |
| T03 | Chọn R08, ngày ghi sổ 2027-04-01, ZA | FY2027/P001, không dùng ngày chứng từ 31/03 |
| T04 | Lọc ZA/FY2026/P012 ở 2000 | R07/R10; 2 dòng; 65 triệu |
| T05 | Lọc tháng lịch 2027-03 toàn phạm vi | R03/R07/R10; 3 dòng; 55 triệu |
| T06 | Lọc tháng lịch 2027-04 toàn phạm vi | R04/R08/R09; 3 dòng; 140 triệu |
| T07 | Lọc FY nguồn 2027 hai công ty | 170 triệu; nhãn/metadata nói rõ lịch nguồn khác nhau |
| T08 | Lọc năm 2027 trên G4 chung | 8 dòng; 295 triệu; giữ nguyên kỳ nguồn |
| T09 | Bỏ điều kiện biến thể, cho hai lịch khớp mỗi ngày | Phát hiện MatchCount 2 và 20 dòng; chặn tổng 1.190 |
| T10 | Xóa mapping ZA của 2027-03-31 | R07/R10 có MatchCount 0; không tự rơi về K4 hoặc bỏ im lặng |
| T11 | Nhân đôi mapping ZA của 2027-04-01 cùng phiên bản | R08/R09 có MatchCount 2; chặn công bố |
| T12 | Có CAL_V1 và CAL_V2, quên chọn phiên bản | Bắt trùng hoặc mơ hồ; không tùy tiện chọn dòng đầu |
| T13 | Người dùng chỉ có quyền 1000 đọc toàn bộ fixture được phép | R01–R04, 200 triệu; không lộ 2000 qua chi tiết/export |
| T14 | Đổi thứ tự hiển thị P001/P002/P010/P011 | Theo thứ tự kỳ đã chuẩn hóa, không sort nhãn tự do |
| T15 | W5 ngày 2027-03-28 và 2027-03-29 | Lần lượt P002 và P003, dù cùng tháng lịch |
| T16 | Dòng nguồn kỳ đặc biệt vào luồng chỉ hỗ trợ kỳ thường | Nhận diện ngoài phạm vi/chính sách; giữ kỳ nguồn, không ép về kỳ thường |

T10 làm thiếu hai dòng có tổng 65, nhưng hệ thống không được chỉ báo một tổng mới 530 rồi coi đó là báo cáo đầy đủ. Dù mất dòng có tổng bằng 0 ở một bộ dữ liệu khác, cổng kiểm tra khóa vẫn phải bắt lỗi.

### 7.3. Một phiếu bằng chứng có thể tái lập

```text
CaseId: T04
SourceScope: S4T / 0L / CompanyCode 2000
Measure: SignedNetRevenueVND
DataSnapshot: DOC_V1 at T0
CalendarSnapshot: CAL_V1
TimeAxis: Source fiscal period
DateRole: PostingDate
Selection: FiscalVariant ZA, FiscalYear 2026, FiscalPeriod 012
ExpectedKeys: R07, R10 (đối chiếu thêm khóa nguồn đầy đủ)
ExpectedRows: 2
ExpectedAmount: 65000000 VND
ObservedKeys/Rows/Amount: ghi theo kết quả thực tế, không điền sẵn PASS
Decision: PASS chỉ khi tất cả điều kiện phù hợp
Evidence: request/filter thực tế, tập khóa, mapping và số tiền có quyền xem
```

Nếu không có quyền truy vấn lịch hoặc chưa được cấp snapshot nguồn, ghi `BLOCKED` với phần thiếu và người xử lý; không chuyển sang K4 giả định để tiếp tục chứng nhận. Nếu chỉ chạy phép tính trên fixture, kết luận “fixture đáp ứng đặc tả”, không kết luận “hệ thống SAP production đã được nghiệm thu”.

## Lỗi thường gặp và cách sửa

| Làm sai | Hệ quả | Cách xử lý có căn cứ |
|---|---|---|
| Dùng MONTH và YEAR cho mọi lịch | Tổng từng kỳ sai nhưng tổng chung vẫn đúng | Tra lịch đúng phạm vi; kiểm thử ngày biên của từng biến thể |
| Bỏ biến thể khỏi khóa năm–kỳ | Gộp tháng 12 của K4 với tháng 3 của ZA | Giữ lịch trong khóa và bộ lọc, cùng miền cấu hình khi cần |
| Join ngày với mọi lịch | Nhân dòng/tiền | Chốt lịch, phiên bản, assignment và kiểm tra MatchCount trước tổng hợp |
| Inner join làm mất ngày chưa có lịch | Tổng thiếu mà không báo | Đếm unmatched rõ ràng; chặn chứng nhận và bổ sung lịch hợp lệ |
| Lấy ngày chứng từ thay ngày ghi sổ | Dịch giao dịch sang kỳ trước | Cố định date role trong mapping, thử R08 và các dòng qua biên |
| Ghi đè FY nguồn bằng năm hiển thị | Hỏng đối chiếu và có thể hỏng khóa chứng từ | Giữ khóa nguồn; tạo riêng nhãn hoặc trục quản trị |
| Gán K4 mặc định khi không tìm được ZA | Báo cáo có vẻ đầy đủ nhưng sai phân loại | Báo thiếu assignment/lịch; không có fallback ngầm |
| Sắp xếp chuỗi P1/P10/P2 | So sánh kỳ trước/sau sai | Dùng số thứ tự/khóa đã chuẩn hóa và kiểm tra chuyển năm |
| Sao chép lịch năm trước cộng 365 ngày | Sai lịch theo tuần, năm ngắn hoặc thay đổi cấu hình | Nạp lịch đúng năm từ nguồn được duyệt, thử biên thực |
| Suy kỳ đặc biệt chỉ từ ngày | Gộp điều chỉnh vào kỳ thường hoặc loại sai | Giữ trường kỳ nguồn, tách chính sách kỳ đặc biệt |
| Cộng “FY2027” nhiều lịch như cùng khoảng ngày | Chỉ tiêu hợp lệ cú pháp nhưng sai câu hỏi quản trị | Tách theo lịch hoặc dùng lịch chung đã duyệt, ghi rõ cửa sổ |
| Dùng một tổng tiền để nghiệm thu mapping | Bỏ sót chuyển kỳ, mất dòng triệt tiêu | So cả tập khóa, số dòng, tổng có dấu và phân bố từng kỳ |

## Bài thực hành

Các bài độc lập; không cộng dòng bài tập vào DOC_V1 trừ khi đề yêu cầu rõ. Dùng triệu VND trong tính tay và VND đầy đủ khi lập expected result.

### Bài 1 — Ngày biên và ngày chứng từ

Có hai dòng mới của công ty 2000 dùng ZA/CAL_V1:

- X1: DocumentDate `2027-03-31`, PostingDate `2027-04-01`, số tiền 12 triệu VND.
- X2: DocumentDate `2027-01-01`, PostingDate `2027-03-31`, số tiền -5 triệu VND.

Xác định FY/kỳ ghi sổ và khóa năm–kỳ cho từng dòng. Nếu dùng DocumentDate, mỗi dòng bị phân loại sang đâu? Nêu một kết quả kiểm thử đủ rõ để lập trình viên không tự chọn trường ngày.

### Bài 2 — Một bộ lọc, hai câu hỏi

Dùng DOC_V1, tính lại:

1. Công ty 2000, nguồn ZA/FY2026/P012.
2. Hai công ty, tháng ghi sổ 2027-03.
3. Hai công ty, năm nguồn 2027.
4. Hai công ty, năm 2027 theo G4 tháng 1–12.

Ghi tập RowId, số dòng và tổng cho từng câu. Giải thích vì sao chênh 125 triệu giữa câu 3 và câu 4 không được tự sửa bằng một bút toán hoặc bằng dung sai.

### Bài 3 — Join thiếu biến thể

CalendarDateMap có đúng hai lịch K4/ZA và một phiên bản CAL_V1; mỗi ngày của DOC_V1 có một dòng cho mỗi lịch. Nhóm phát triển join chỉ bằng PostingDate, sau đó dùng `COUNT(DISTINCT RowId)` và SUM số tiền để kiểm tra.

Tính số dòng vật lý, số RowId phân biệt và SUM sau join. Vì sao số khóa phân biệt đúng vẫn chưa đủ? Viết điều kiện sửa và ít nhất hai cổng nghiệm thu.

### Bài 4 — Cùng khoảng ngày, khác tên năm

Một story hiển thị năm của ZA theo năm kết thúc. Người dùng chọn nhãn FY2027 để xem khoảng tháng 4/2026–3/2027, trong khi nguồn vẫn dùng khóa FY2026 cho khoảng đó.

Nêu cần giữ gì ở khóa nguồn, ánh xạ nhãn và bộ lọc. Với công ty 2000 trong DOC_V1, tập dòng và tổng của khoảng đã nêu là gì? Điều gì xảy ra nếu story gửi nhầm `SourceFiscalYear = 2027`?

### Bài 5 — Lịch không đủ và lịch theo tuần

Hai ca độc lập:

- A: CAL_V1 thiếu ZA của ngày `2027-03-31`; người phát triển đề xuất tự dùng K4 để tránh dòng lỗi.
- B: dùng W5 mục 5.1, cần ánh xạ ngày `2027-03-28`, `2027-03-29`, `2027-04-01`.

Với A, chỉ ra dòng bị ảnh hưởng, tổng tiền của các dòng đó và quyết định công bố. Với B, cho kết quả từng ngày và một ca kiểm thử chứng minh không dùng tháng lịch thay kỳ W5.

## Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Mở đáp án bài thực hành</summary>

**Bài 1.** X1 theo PostingDate là ZA/FY2027/P001, khóa `2027001`; theo nhầm DocumentDate là FY2026/P012. X2 theo PostingDate là ZA/FY2026/P012, khóa `2026012`; theo nhầm DocumentDate là FY2026/P010. Ví dụ: Given X1 ở công ty 2000, ZA/CAL_V1 và date role PostingDate; When ánh xạ; Then trả FY2027/P001, giữ DocumentDate riêng và không thay khóa nguồn bằng FY2026/P012.

**Bài 2.** (1) R07/R10, 2 dòng, `80 - 15 = 65`. (2) R03/R07/R10, 3 dòng, `-10 + 80 - 15 = 55`. (3) R02/R03/R04/R08/R09, 5 dòng, `40 - 10 + 70 + 90 - 20 = 170`. (4) R02/R03/R04/R06/R07/R08/R09/R10, 8 dòng, `295`. Phần chênh là R06/R07/R10, `60 + 80 - 15 = 125`, thuộc năm lịch 2027 nhưng FY nguồn 2026 của ZA. Đây là thay đổi tập chọn do định nghĩa trục, không phải sai số cần ép khớp.

**Bài 3.** Có 20 dòng vật lý, 10 RowId phân biệt, SUM 1.190 triệu. COUNT DISTINCT đúng không bảo vệ SUM khỏi nhân đôi; sau tổng hợp không được tùy tiện chia hai vì số lịch hoặc số match có thể khác giữa các ngày. Join thêm CalendarScope, SourceFiscalVariant và MappingVersion đã chốt; assignment nếu là bảng riêng phải duy nhất cho đúng nguồn/ngữ cảnh. Cổng tối thiểu: từng fact MatchCount 1; số dòng vật lý và khóa trước/sau đều 10; tổng 595; sau đó kiểm tra tập khóa từng kỳ như T04, không dừng ở tổng.

**Bài 4.** Không đổi FY nguồn. Lưu quy tắc nhãn theo năm kết thúc và mapping nhãn FY2027 sang đúng khoảng ngày/khóa nguồn FY2026 của ZA; kiểm tra filter payload theo khả năng tuyến model thực tế. Trong DOC_V1, R05/R06/R07/R10 có tổng `200 + 60 + 80 - 15 = 325`, 4 dòng. Gửi khóa nguồn 2027 sẽ lấy R08/R09, tổng 70 và khoảng tháng 4/2027–3/2028, lệch cả năm so với ý định. Nếu tổ chức cần trục năm quản trị khác, tạo cột riêng thay vì dùng nhãn làm khóa thay thế.

**Bài 5.** A ảnh hưởng R07/R10, tổng 65 triệu. Không công bố một báo cáo đầy đủ bằng fallback K4 hoặc bỏ hai dòng; ghi lỗi thiếu lịch, bổ sung từ nguồn có thẩm quyền rồi chạy lại. B: ngày 28/03 là W5/FY2027/P002; 29/03 và 01/04 là W5/FY2027/P003. Ca kiểm thử: cùng tháng 3 nhưng hai ngày 28 và 29 phải khác kỳ; khác tháng 3/4 nhưng ngày 29/03 và 01/04 phải cùng P003. Không cộng số liệu W5 vào DOC_V1.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chỉ có `FiscalYear = 2026` và `FiscalPeriod = 012` chưa đủ xác định một khoảng ngày?
2. Khi nguồn đã có kỳ kế toán, tại sao vẫn có thể cần ánh xạ từ PostingDate, và vì sao không tự ghi đè nguồn khi không khớp?
3. Phân biệt lịch tài chính có một kỳ với kỳ tài chính đang mở để ghi sổ.
4. Vì sao cùng nhãn FY2027 ở hai công ty chưa chứng minh cùng cửa sổ thời gian?
5. Khi join lịch trả đúng tổng 595 nhưng R06 nằm ở FY2027/P001 của ZA, đã đạt nghiệm thu chưa?
6. Ngày ghi sổ có đủ để phân biệt kỳ thường cuối năm với kỳ đặc biệt không?

<details>
<summary>Mở gợi ý trả lời tự kiểm tra</summary>

1. Cần biến thể và miền cấu hình; trong fixture K4/2026012 là tháng 12/2026 còn ZA/2026012 là tháng 3/2027. Khi dùng lịch phiên bản cần chốt phiên bản để tái lập.
2. Cần kiểm chứng kỳ thường hoặc tạo trục báo cáo khác. Không khớp có thể do sai lịch/date role, kỳ đặc biệt, phạm vi nguồn hoặc dữ liệu lịch; phải phân loại và giữ bằng chứng, không sửa khóa nguồn bằng suy diễn.
3. Lịch xác định ngày thuộc kỳ nào; trạng thái mở/đóng kiểm soát quyền ghi nhận giao dịch theo quy tắc vận hành. Kỳ đóng vẫn có dữ liệu lịch sử để báo cáo.
4. Cách đặt tên năm và tháng bắt đầu khác nhau. FY nguồn 2027 của 1000 và 2000 trong bài có cửa sổ lệch ba tháng; cần đối chiếu biên ngày hoặc dùng trục chung đã duyệt.
5. Chưa. R06 phải ở ZA/FY2026/P010. Tổng toàn bộ không đổi khi phân loại sai; cần tập khóa và tổng từng kỳ đúng.
6. Không. Kỳ đặc biệt có thể dùng ngày trong kỳ thường cuối; giữ trường kỳ nguồn và chính sách nhận diện riêng, không gán 013 thành một tháng lịch.

</details>

## Checklist nghiệm thu

- [ ] Có định nghĩa riêng cho kỳ nguồn, lịch báo cáo chung và tháng dương lịch.
- [ ] Vai trò ngày được ghi rõ và có dòng qua biên phát hiện chọn nhầm ngày.
- [ ] Lịch/assignment đúng hệ thống, công ty, ledger hoặc ngữ cảnh nguồn có liên quan.
- [ ] Quy ước đặt tên năm được chứng minh bằng ví dụ xuyên năm.
- [ ] Khóa lịch giữ biến thể; miền cấu hình và phiên bản được xử lý rõ ràng.
- [ ] Năm–kỳ chuẩn hóa đúng kiểu/semantic, không dùng nhãn tự do làm khóa.
- [ ] Lịch phủ đủ thời gian cần dùng và không có chồng/hở ngoài chính sách.
- [ ] Từng dòng kỳ thường khớp đúng một ánh xạ; unmatched/duplicate được chặn và báo.
- [ ] Khóa chứng từ, số dòng và tổng có dấu được bảo toàn sau join.
- [ ] Tập dòng và tổng từng kỳ khớp, không chỉ tổng toàn bộ.
- [ ] Kỳ nguồn không bị ghi đè bằng kỳ quản trị hoặc năm hiển thị.
- [ ] Kỳ đặc biệt, năm ngắn và lịch theo tuần được nhận diện đúng phạm vi hỗ trợ.
- [ ] Bộ lọc, drill-down, export và giá trị mặc định giữ đúng trục cùng quyền truy cập.
- [ ] Hồ sơ lưu phiên bản lịch, snapshot, tiêu chí kỳ vọng và quan sát thực, không giả định đã chạy SAP.

## Tài liệu tham khảo

Các nguồn chính thức dùng để xác minh khái niệm và khả năng theo sản phẩm. Fixture DOC_V1/CAL_V1, lịch ZA/W5/G4, mã logic và bộ ca trong bài là thiết kế học tập độc lập. Chọn tài liệu phù hợp edition/release của hệ thống thực hành; không coi tên view là bảo đảm có sẵn và được phép dùng trên mọi tuyến kết nối.

1. [SAP Help — Fiscal Year and Fiscal Year Variant, SAP S/4HANA Cloud](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/7353d7531a4d424de10000000a174cb4.html): năm tài chính, kỳ và biến thể lịch.
2. [SAP Help — Fiscal Year and Calendar Year, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/1952d7531a4d424de10000000a174cb4.html?version=2023.latest): year shift, biên kỳ và lịch phụ thuộc năm/tuần.
3. [SAP Help — Fiscal Calendar Date](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/4e8fc557d57a0d2be10000000a441470.html?locale=en-US&state=PRODUCTION&version=2608.500): mục đích của I_FiscalCalendarDate.
4. [SAP Help — Fiscal Year Period](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/ec35c657d6a18a09e10000000a4450e5.html): thông tin năm/kỳ của một biến thể.
5. [SAP Help — Fiscal Calendar Date for Company Code](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/9521a457b5b6e14ee10000000a44147b.html): lịch theo ngày trong ngữ cảnh công ty.
6. [SAP Help — Shortened Fiscal Year, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/f83a54e8d17e4ab792648c55db916dc6.html): năm tài chính rút ngắn và tính phụ thuộc năm.
7. [SAP Help — Special Periods (Adjustment Periods)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/e45f5a3a62cc4e3ebcc7d18fa7eeb3a3.html): phân biệt kỳ đặc biệt với suy kỳ từ ngày.
8. [SAP Support Content — Time Characteristics: 0FISCPER](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361384748.html): quan hệ fiscal year/period với fiscal year variant trong BW.
9. [SAP Help — Specify Semantic Types for Measures and Attributes, SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/f7272c0e8be34ce782d04304580c0243.html): các dạng biểu diễn fiscal time.
10. [SAP Help — Add a Fiscal Time Dimension, SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/6d1ff7426b6342d7892697407bded26f.html): dimension lịch tài chính và biến Fiscal Variant của analytic model.
11. [SAP Help — Date Settings, SAP Analytics Cloud 2026.8](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/badfaaf60f6140a3bbd91ac40b6b414f.html): tháng bắt đầu, cách gọi năm và hiển thị thời gian; đối chiếu lại theo model/release thực tế.
