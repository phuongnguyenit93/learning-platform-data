# Chốt bộ số nghiệm thu cho thiết kế kho

> **Trọng tâm bài học:** Chốt bộ số nghiệm thu BW/4HANA bằng tập chứng từ tham chiếu độc lập, grain và số kiểm soát của từng biên nguồn–kho–báo cáo. **Nguyên tắc cốt lõi:** Chỉ kết luận khi khóa, multiplicity, payload và tổng nhóm cùng khớp một baseline có phiên bản; tổng tiền đúng không thay thế bằng chứng đủ dòng hoặc xác nhận runtime.

## Mục tiêu học tập

- Định nghĩa tập tham chiếu độc lập với kết quả kho cần kiểm tra.
- Chốt grain, khóa đầy đủ, phạm vi thời gian, tiền tệ và trạng thái dữ liệu tại từng điểm đối chiếu.
- Phân biệt số bản ghi đầu vào, số khóa nghiệp vụ trong active data và số ô tổng hợp của Query.
- Chứng minh tính đầy đủ kể cả dòng bằng không, chứng từ đảo và sai lệch bù trừ nhau.
- Viết điều kiện PASS, FAIL, HOLD gắn với bằng chứng và phiên bản thiết kế.
- Kiểm tra chính hợp đồng bằng một bộ dữ liệu xác định trước khi giao cho nhóm triển khai.

Một thiết kế kho BW/4HANA chưa thể được chấp nhận chỉ vì sơ đồ nguồn → aDSO → CompositeProvider → Query đã hợp lý. Người dùng cần biết: **những chứng từ nào phải có, thuộc lần chốt nào, mang giá trị gì và phải xuất hiện như thế nào trong từng lát cắt báo cáo**. Bộ số nghiệm thu biến câu hỏi đó thành một hợp đồng kiểm chứng được.

Bài này đi từ chứng từ nguồn đến số liệu báo cáo có thể đối chiếu, trong phạm vi SAP Data Analytics. Trọng tâm là chốt bộ số cho **thiết kế kho BW/4HANA**, không phải tạo kết nối, nạp dữ liệu hay triển khai mô hình. Toàn bộ chứng từ và mã kiểm tra trong bài là tổng hợp, xử lý trong bộ nhớ, không gọi SAP, không truy cập mạng, không đổi cấu hình và không tạo đối tượng trong tenant.

## 1. Đầu ra cần chốt là một hợp đồng

Hồ sơ đầu ra gồm: phạm vi, dữ liệu tham chiếu đã đóng băng, khóa và payload mong đợi, số kiểm soát theo nhóm, ma trận ca kiểm thử và kết luận đúng giới hạn bằng chứng. Hồ sơ này không tự cấp quyền triển khai, cũng không tự chứng minh môi trường SAP đã chạy đúng.

### 1.1. Ba câu hỏi khác nhau

| Câu hỏi | Bằng chứng thích hợp | Bằng chứng không đủ |
|---|---|---|
| Thiết kế biểu diễn đúng nghiệp vụ không? | Grain, khóa, mapping, quy tắc dấu, kỳ và tổng hợp; ca phản ví dụ | Sơ đồ đủ lớp |
| Số liệu của một lần chốt có đúng không? | Khóa, payload, multiplicity và tổng nhóm của cùng snapshot | Một tổng toàn cục bằng nhau |
| Hệ thống thực tế đáp ứng không? | Bằng chứng thực thi đúng phiên bản, người dùng và mốc dữ liệu | Chương trình tổng hợp của bài chạy PASS |

Trong bài chỉ thực hành thiết kế và logic đối chiếu bằng dữ liệu giả lập. Trạng thái thực thi SAP luôn là **NOT EXECUTED**. Không gộp ba câu hỏi thành nhãn “đã nghiệm thu SAP”.

### 1.2. Thuật ngữ dùng nhất quán

**Baseline** là bộ tham chiếu có phiên bản, chốt trước khi dùng kết quả ứng viên để quyết định đúng/sai. **Ứng viên** là kết quả đang cần kiểm tra. **Oracle** là cách xác định kết quả mong đợi. **Evidence** là dữ kiện để người khác lặp lại phép đối chiếu và đi đến cùng kết luận. **Contract** là phạm vi, ý nghĩa, điều kiện chấp nhận và bằng chứng cần có, không chỉ là một bảng tổng tiền.

Trong thực hành, oracle gồm danh sách dòng được chọn bằng tay và các tổng viết thành hằng số. Không lấy tổng của ứng viên làm số chuẩn rồi so chính ứng viên với số đó.

## 2. Đặt checkpoint theo grain của BW/4HANA

### 2.1. Không đối chiếu nhầm inbound, active data và change log

Với **Standard DataStore Object** trong tài liệu SAP Learning được viện dẫn, dữ liệu vào inbound trước activation; active data giữ trạng thái hiện hành theo semantic key; change log lưu thay đổi cho xử lý tiếp. Reporting của kiểu này đọc active data. Semantic key và cách cập nhật key figure ảnh hưởng kết quả khi cùng khóa xuất hiện lại. Đây là mô tả cho kiểu đối tượng cụ thể, không phải quy tắc đồng nhất của mọi cấu hình aDSO. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1).

Hệ quả đối với hợp đồng của bài:

1. Ghi rõ loại aDSO và trạng thái được so sánh.
2. Không buộc số dòng inbound bằng active nếu có nhiều lần cập nhật cùng semantic key.
3. Không cộng trực tiếp mọi dòng change log để thay số dư active khi chưa giải thích record mode.
4. Bằng chứng nhận request không thay thế bằng chứng active data đúng.
5. Chưa có bằng chứng thực tế thì để giá trị quan sát là NOT EXECUTED, không tự điền “activated”.

Bộ thực hành chỉ có một trạng thái cuối cho mỗi khóa trong lần chốt, không có before-image, after-image hoặc delta record mode. Vì vậy 14 dòng tham chiếu tương ứng 14 khóa ở điểm active **giả lập**. Đây không phải mô phỏng activation engine.

### 2.2. CompositeProvider là một biên độc lập

SAP mô tả CompositeProvider là lớp data mart ảo phục vụ Query, có thể kết hợp dữ liệu bằng join hoặc union. Vì vậy cần kiểm tra kết quả theo logic kết hợp, không suy từ việc từng nguồn con đúng rằng kết quả cũng đúng. [SAP Learning: Working with CompositeProviders](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-compositeproviders_ce27d3fa-a3bb-4c25-9f1f-743088d7627c).

Thiết kế của bài dùng phép chiếu 1:1 từ tập active đã chốt, không join master data và không union nhiều nguồn. Vẫn dành checkpoint riêng cho biên này để phát hiện mất dòng, nhân dòng hoặc đổi mapping khi thiết kế thay đổi.

Nếu phiên bản sau thêm tên công ty bằng join, phải bổ sung khóa và thời hiệu chọn master, xử lý fact không có master, số master tối đa khớp mỗi fact, cùng bằng chứng giá trị fact không bị nhân. Đó là yêu cầu của thiết kế mới, không phải chỉ thị chạy join hoặc sửa SAP trong bài.

### 2.3. Query không phải ảnh chụp nguyên fact

Query định nghĩa cách phân tích dữ liệu từ InfoProvider thông qua đặc tính, key figure, điều hướng, filter và biến. Vì vậy tập active đúng vẫn có thể cho báo cáo khác kỳ vọng nếu hợp đồng Query chưa cố định. [SAP Learning: Creating Simple Queries](https://learning.sap.com/courses/creating-queries-in-sap-bw-4hana/creating-simple-queries_c7050a49-817d-4b2e-943c-c4ab8636be4e).

Query nghiệm thu giả lập được chốt như sau:

```text
query_contract = Q_ACCEPT_V1
rows = company, fiscalYear, period, currency
measure = SUM(signedMinor)
currency_translation = NONE
unit_conversion = NONE
scaling = 1
sign_semantics = giữ dấu đã chuẩn hóa ở nguồn
conditions_top_n = NONE
hierarchy = NONE
expected_group_count = 4
count_in_evidence = số dòng fact góp vào nhóm
```

`count_in_evidence` là số kiểm soát trong bài, không phải khẳng định Query thật đã có key figure đếm như vậy. COUNT ở các grain khác nhau không mặc nhiên cùng ý nghĩa.

## 3. Chốt phạm vi trước khi chốt số

### 3.1. Hợp đồng giả lập B-DEC-2026-v1

Tên trường sau đây là lược đồ học tập, không phải cấu trúc bảng SAP chuẩn hay tên CDS view có thể đem chạy. Mọi mã công ty, ledger, số chứng từ và thời điểm đều là giả lập.

| Thuộc tính | Giá trị chốt | Vì sao cần |
|---|---|---|
| Hệ nguồn | SA | Tránh trùng khóa giữa các hệ |
| Client | Chuỗi 100 | Giữ phạm vi định danh |
| Ledger | 0L | Không lẫn ledger khác |
| Công ty | VN10, VN20 | Chốt phạm vi nghiệp vụ |
| Năm / kỳ | Chuỗi 2026 / 012 | Không suy kỳ từ ngày chạy |
| Ngày hạch toán | `2026-12-01 <= postingDate < 2027-01-01` | Bao đầu kỳ, loại đầu kỳ sau |
| Snapshot nguồn | `observedAt <= 2027-01-02T00:00:00Z` | Đóng băng những gì đã biết |
| Lịch giả lập | Năm dương lịch, kỳ 012 là tháng 12 | Không ngầm áp cho mọi fiscal variant |
| Tiền tệ | VND, USD; không quy đổi | Chỉ cộng cùng tiền tệ |
| Đơn vị tiền | Số nguyên đơn vị nhỏ nhất; VND mũ 0, USD mũ 2 | So tiền chính xác |
| Đảo chứng từ | Giữ gốc và đảo với dấu riêng | Không xóa dấu vết khi tổng cặp bằng 0 |
| Dòng bằng 0 | Khóa hợp lệ vẫn phải có ở chi tiết | Tổng tiền không phát hiện mất dòng 0 |
| Trạng thái | Hợp đồng thiết kế; chưa chạy SAP | Kết luận không vượt evidence |

Ngày hạch toán và năm/kỳ là các điều kiện đồng thời của ví dụ. Trong dự án có fiscal variant khác, không thay chúng bằng quy tắc đoán tháng. Người sở hữu nghiệp vụ phải chốt khoảng ngày, kỳ tài chính và quan hệ giữa hai chiều, kèm ví dụ biên.

### 3.2. Hai trục thời gian

`postingDate` trả lời “thuộc khoảng nghiệp vụ nào?”. `observedAt` trả lời “lần chốt đã biết dòng này chưa?”. Dòng hạch toán 31/12 nhưng chỉ quan sát sau snapshot không thuộc v1, dù thuộc kỳ tháng 12.

Không dùng giờ hiện tại của máy làm cutoff. Câu “hết tháng” chưa đủ nếu không nói đó là ngày nghiệp vụ, timestamp UTC, giờ địa phương hay lúc hoàn tất trích xuất. Bài dùng ngày ISO cho hạch toán, timestamp UTC ISO đến giây cho quan sát. Do cùng định dạng và múi giờ, code có thể so chuỗi theo thứ tự; không áp cách đó cho chuỗi ngày giờ tùy ý.

| Ca biên | Quyết định |
|---|---|
| Posting date đúng 2026-12-01 | Được xét vào phạm vi |
| Posting date đúng 2027-01-01 | Ngoài phạm vi |
| ObservedAt đúng 2027-01-02T00:00:00Z | Được xét |
| ObservedAt muộn hơn snapshot một giây | Chưa thuộc snapshot |

“Được xét” vẫn yêu cầu thỏa những chiều hệ nguồn, client, ledger, công ty, năm và kỳ.

### 3.3. Giải trình cả phần loại trừ

```text
21 dòng trong vũ trụ fixture
  = 20 dòng đã quan sát tại snapshot + 1 dòng NOT_VISIBLE
20 dòng đã quan sát
  = 14 dòng IN + 6 dòng ngoài phạm vi
6 dòng ngoài phạm vi
  = 2 POSTING_WINDOW + 1 LEDGER + 1 CLIENT + 1 SYSTEM + 1 COMPANY
```

Bảng reason code dùng lý do đầu tiên theo thứ tự đã công bố để tạo phân hoạch không chồng lấn. Dòng có thể sai nhiều điều kiện nhưng chỉ được đếm một lần trong sổ này. Nếu muốn báo mọi điều kiện sai, lập bảng nhiều cờ riêng, không cộng số cờ rồi gọi đó là số dòng.

NOT_VISIBLE là thông tin của fixture toàn tri để minh họa dữ liệu đến muộn. Trong dự án thật không thể biết từ snapshot cũ một dòng tương lai sẽ đến. Khi có bằng chứng muộn hơn, mới mở baseline phiên bản mới hoặc lập đối chiếu bổ sung theo thỏa thuận, không âm thầm sửa v1.

## 4. Khóa đầy đủ và payload

### 4.1. Khóa của bộ thực hành

```text
K = (sourceSystem, client, ledger, company,
     fiscalYear, document, item)
```

Mọi thành phần là chuỗi định danh, kể cả item `001`. Không đổi thành số `1`, không cắt số 0 đầu, không ghép khóa bằng ký tự không được escape. Code tạo khóa bằng `JSON.stringify` của mảng trường theo thứ tự cố định.

Đây là khóa cho lược đồ giả lập, không khẳng định là khóa chuẩn của mọi nguồn SAP. Nguồn thực có thể cần thêm chiều định danh. Quyết định phải dựa trên grain đã cam kết và bằng chứng tính duy nhất của chính nguồn đó.

Trong fixture, r01 và r04 cùng document D100, item 001 nhưng khác công ty. Khóa chỉ gồm `(document,item)` gây va chạm. Bộ mẫu chỉ có một năm trong tập IN cũng không phải lý do bỏ fiscalYear khỏi thiết kế dài hạn.

### 4.2. Trường ngoài khóa vẫn phải so

| Payload chuẩn hóa | Ý nghĩa |
|---|---|
| period | Kỳ của dòng |
| postingDate | Ngày hạch toán nghiệp vụ |
| currency | Tiền tệ gắn với số tiền |
| signedMinor | Số nguyên có dấu trong đơn vị nhỏ nhất đã chốt |
| reversalOf | Tham chiếu đảo giả lập; rỗng nếu không có |

So khóa trả lời “có đúng dòng không”; so payload trả lời “nội dung dòng có đúng không”. Chỉ so tập khóa bỏ sót sai dấu hoặc tiền tệ. Chỉ so tiền bỏ sót một khóa bị thay bằng khóa khác cùng giá trị.

rowId chỉ là nhãn đọc fixture, không phải semantic key aDSO. observedAt phục vụ chốt nguồn, không bắt buộc nằm trong fact đích của bài. Evidence vẫn phải liên kết với snapshot nguồn bằng metadata của hồ sơ.

### 4.3. Đếm multiplicity trước khi dùng Map

```javascript
// Phản ví dụ: không dùng làm bộ kiểm tra nghiệm thu.
const byKey = new Map(rows.map(r => [key(r), r]));
// Hai dòng cùng khóa chỉ còn một entry, làm mất dấu duplicate.
```

Hãy giữ danh sách occurrence theo khóa, đếm số lần xuất hiện trước, rồi so nội dung khi mỗi phía có đúng một dòng. Dòng trùng payload vẫn FAIL tại biên “mỗi khóa một trạng thái cuối”. Với inbound hoặc event cho phép nhiều occurrence, phải định nghĩa grain khác, không áp máy móc quy tắc active.

## 5. Bộ dữ liệu và số chuẩn

### 5.1. Mười bốn dòng phải có

Mặc định tất cả các dòng sau có hệ SA, client 100, ledger 0L, năm 2026, kỳ 012; observedAt `2027-01-01T12:00:00Z`. Riêng r11 quan sát đúng snapshot. Số tiền trong bảng là số nguyên đơn vị nhỏ nhất.

| rowId | Công ty | Chứng từ | Item | Posting date | Tiền tệ | signedMinor | reversalOf |
|---|---|---|---|---|---|---:|---|
| r01 | VN10 | D100 | 001 | 2026-12-01 | VND | 120000 | rỗng |
| r02 | VN10 | D100 | 002 | 2026-12-10 | VND | -20000 | rỗng |
| r03 | VN10 | D101 | 001 | 2026-12-10 | VND | 0 | rỗng |
| r04 | VN20 | D100 | 001 | 2026-12-10 | VND | 50000 | rỗng |
| r05 | VN20 | D102 | 001 | 2026-12-10 | VND | -10000 | rỗng |
| r06 | VN10 | D103 | 001 | 2026-12-10 | USD | 10025 | rỗng |
| r07 | VN10 | D103 | 002 | 2026-12-10 | USD | -25 | rỗng |
| r08 | VN20 | D104 | 001 | 2026-12-10 | USD | 2500 | rỗng |
| r09 | VN20 | D105 | 001 | 2026-12-10 | USD | 7500 | rỗng |
| r10 | VN20 | D106 | 001 | 2026-12-10 | USD | -7500 | r09 |
| r11 | VN10 | D107 | 001 | 2026-12-31 | VND | 30000 | rỗng |
| r12 | VN20 | D108 | 001 | 2026-12-10 | VND | 0 | rỗng |
| r13 | VN10 | D109 | 001 | 2026-12-10 | USD | 1000 | rỗng |
| r14 | VN20 | D110 | 001 | 2026-12-10 | USD | 1000 | rỗng |

r09 và r10 là hai khóa khác nhau của cặp gốc/đảo giả lập. Tổng cặp bằng 0 nhưng từng dòng vẫn phải có. reversalOf=r09 là quy ước của bài, không phải mô hình tham chiếu đảo chuẩn SAP. Không suy rằng mọi nghiệp vụ đảo luôn bằng âm dòng gốc hoặc cùng kỳ.

### 5.2. Bảy dòng không thuộc IN của v1

Ngoài phần ghi khác, mặc định là công ty VN10, năm 2026, kỳ 012, posting date 10/12/2026, VND và observedAt mặc định.

| rowId | Điểm khác phạm vi | signedMinor | Lý do đầu tiên |
|---|---|---:|---|
| r15 | Posting 2026-11-30; kỳ 011 | 3000 | POSTING_WINDOW |
| r16 | Posting 2027-01-01; năm 2027, kỳ 001 | 4000 | POSTING_WINDOW |
| r17 | Ledger NL | 500 | LEDGER |
| r18 | Client 200 | 700 | CLIENT |
| r19 | Hệ SB | 900 | SYSTEM |
| r20 | Công ty VN30 | 1100 | COMPANY |
| r21 | Posting 2026-12-31; observedAt 2027-01-02T00:00:01Z | 6000 | NOT_VISIBLE |

r16 thuộc POSTING_WINDOW do thứ tự classifier, dù năm/kỳ cũng sai. Reason đầu tiên không xóa các vi phạm khác.

### 5.3. Số chuẩn ở grain báo cáo

Khóa nhóm là `(company,fiscalYear,period,currency)`. Số dòng evidence bao gồm dòng 0 và cả hai phía cặp đảo.

| Công ty | Năm | Kỳ | Tiền tệ | Dòng fact | Tổng signedMinor | Giá trị để đọc |
|---|---|---|---|---:|---:|---:|
| VN10 | 2026 | 012 | VND | 4 | 130000 | 130000 VND |
| VN20 | 2026 | 012 | VND | 3 | 40000 | 40000 VND |
| VN10 | 2026 | 012 | USD | 3 | 11000 | 110.00 USD |
| VN20 | 2026 | 012 | USD | 4 | 3500 | 35.00 USD |

Phép tính độc lập bằng tay:

```text
VN10/VND: 120000 - 20000 + 0 + 30000 = 130000; 4 dòng
VN20/VND: 50000 - 10000 + 0 = 40000; 3 dòng
VN10/USD: 10025 - 25 + 1000 = 11000; 3 dòng
VN20/USD: 2500 + 7500 - 7500 + 1000 = 3500; 4 dòng
VND: 170000; 7 dòng. USD: 14500; 7 dòng.
Tất cả tiền tệ: 14 dòng; không lập tổng tiền trộn VND và USD.
```

Không có giá trị “184500 tiền” hợp lệ. Cộng 170000 với 14500 không tạo số tiền có đơn vị chung. Báo cáo quy đổi cần contract khác: tiền đích, loại/ngày tỷ giá, làm tròn và oracle riêng.

## 6. Gói kiểm soát qua bốn biên

### 6.1. Ma trận biên dữ liệu

| Biên | Grain cam kết | Điều kiện chấp nhận | Evidence |
|---|---|---|---|
| Nguồn đóng băng | Trạng thái dòng tại snapshot | 14 dòng IN, khóa đầy đủ duy nhất | Nguồn, điều kiện chọn, sổ loại trừ, baseline version |
| aDSO active giả lập | Một dòng cho mỗi K | Không thiếu/thừa/trùng; payload bằng tham chiếu | Danh sách khác biệt và bảng nhóm active |
| CompositeProvider giả lập | Phép chiếu 1:1 cùng tập fact | Không đổi khóa, multiplicity hoặc payload | Đối chiếu riêng ở biên CompositeProvider |
| Query giả lập | Ô công ty/năm/kỳ/tiền tệ | Đúng 4 nhóm và tổng nguyên từng nhóm | Ô kết quả và Query contract |

Không bắt số dòng Query bằng 14: Query hợp lệ có 4 nhóm. Ngược lại đúng 4 nhóm không chứng minh 14 dòng đủ. Các biên bổ sung, không thay thế nhau.

Sơ đồ sau là luồng **phán quyết hồ sơ thiết kế**, không phải process chain hoặc luồng thực thi SAP. Baseline không được lấy ngược từ ứng viên rồi đi vào cả hai phía so sánh.

```mermaid
flowchart TD
    S["Phạm vi và snapshot nguồn đã chốt"] --> B["Baseline độc lập: 14 khóa và payload"]
    S --> C{"Cùng baseline và contract?"}
    A["Ứng viên ở từng biên giả lập"] --> C
    C -->|Không hoặc chưa rõ| H["HOLD_EVIDENCE: bổ sung ngữ cảnh"]
    C -->|Có| K{"Khóa và multiplicity khớp?"}
    B --> K
    K -->|Không| F["FAIL_DATA_CONTRACT: giữ diff"]
    K -->|Có| P{"Payload từng khóa khớp?"}
    B --> P
    P -->|Không| F
    P -->|Có| G{"Bốn nhóm và ô Query khớp?"}
    Q["Query contract và tổng chuẩn độc lập"] --> G
    G -->|Không| F
    G -->|Có| D["PASS_DESIGN_CHECK trong phạm vi fixture"]
    D --> R["Runtime, quyền và phê duyệt thật: chưa xác nhận"]
```

Đường HOLD dừng phán quyết cho cặp evidence chưa tương thích; đường FAIL giữ khóa và trường sai thay vì chỉ lưu tổng lệch. Một ứng viên bị chặn ở biên active không được “cứu” bằng một Query tình cờ có tổng đúng.

### 6.2. Ba tầng kiểm soát

**Tầng A: định danh và độ phủ.** Thiếu, thừa, trùng khóa; cùng khóa sai payload. Tầng này bắt mất dòng 0, tráo dòng cùng tiền và sai bù trừ trong cùng nhóm.

**Tầng B: số nhóm.** Đếm dòng góp và cộng theo công ty/năm/kỳ/tiền tệ; sau đó đối chiếu tổng tiền tệ. Tầng này khoanh vùng sai lệch mà tổng cấp cao có thể che.

**Tầng C: ngữ cảnh và thực thi.** Cùng snapshot, định nghĩa Query, key date và đối tượng người dùng. Bài chỉ cung cấp contract; evidence môi trường thật là NOT EXECUTED.

Số nguyên không quy đổi của bài có dung sai **0 đơn vị nhỏ nhất**, không phải “dưới 1%”. Số thiếu/thừa/trùng phải bằng 0. Trường định danh, tiền tệ, kỳ và ngày không có dung sai số học. Thiếu trường bắt buộc không được xem là khớp ngầm.

### 6.3. Giá trị ngữ nghĩa khác chuỗi hiển thị

Thuộc tính key figure có thể ảnh hưởng scaling, số thập phân, đảo dấu hiển thị và có tùy chọn chuyển đổi tiền tệ. Evidence phải phân biệt số ngữ nghĩa với chuỗi màn hình. [SAP Learning: Configuring Properties of Key Figures](https://learning.sap.com/courses/creating-queries-in-sap-bw-4hana/configuring-properties-of-key-figures_b775dc45-49ca-47ab-b3e1-859334d90936).

Trong bài:

- USD 10025 nghĩa là 100.25 USD; VND 10025 nghĩa là 10025 VND.
- `110.00` và `110,00` có thể cùng giá trị dưới quy ước định dạng khác nhau; parser phải có quy ước rõ.
- Không bỏ currency khỏi khóa nhóm sau khi format.
- Không sửa lỗi dấu bằng đổi định dạng để che sai số chi tiết.
- Dùng BigInt cộng chuỗi số nguyên, không dùng parseFloat trên chuỗi có phân cách địa phương.

VND mũ 0, USD mũ 2 là dữ kiện cố định của fixture. Không suy rằng mọi nguồn SAP xuất tiền cùng biểu diễn vật lý hoặc decimal shift của một hệ thống đã được kiểm chứng.

## 7. Phản ví dụ bắt buộc trước khi chấp nhận hợp đồng

### 7.1. Mất dòng bằng không

Bỏ r03 làm còn 13 dòng, mọi tổng tiền giữ nguyên. Tập khóa chỉ ra `(SA,100,0L,VN10,2026,D101,001)` bị mất.

Zero suppression có thể ẩn dòng/cột theo điều kiện bằng 0 của Query. Vì vậy không thấy dòng trên màn hình chưa chứng minh nó không có trong fact; phải kiểm tra grain chi tiết và ngữ cảnh hiển thị. [SAP Learning: Creating Simple Queries, Display Settings](https://learning.sap.com/courses/creating-queries-in-sap-bw-4hana/creating-simple-queries_c7050a49-817d-4b2e-943c-c4ab8636be4e).

Bài không đổi zero suppression. Hai hiện tượng cần tách riêng: xóa dòng 0 khỏi fact là sai contract chi tiết; không hiện dòng 0 trên giao diện cần được giải thích theo contract hiển thị.

### 7.2. Bù trừ giữa công ty

Tăng r01 thêm 500 VND và giảm r04 500 VND:

```text
VN10/VND = 130500 thay vì 130000
VN20/VND = 39500 thay vì 40000
VND toàn phạm vi vẫn = 170000
Số dòng và khóa giữ nguyên
```

Tổng tiền tệ PASS nhưng nhóm công ty và payload hai khóa FAIL. Tổng đúng không phải lý do bỏ lệch pháp nhân.

### 7.3. Bù trừ trong cùng nhóm

Tăng r01 500 VND và giảm r02 500 VND. Tổng mọi nhóm, tổng tiền tệ, số dòng và tập khóa đều không đổi. Chỉ so payload bắt được hai số sai. Thêm nhiều mức tổng không thay thế được so chi tiết.

### 7.4. Thiếu và trùng cùng giá trị

Bỏ r13 USD 1000, thêm một bản r14 USD 1000: vẫn 14 dòng, tổng USD 14500, nhưng thiếu khóa r13 và multiplicity r14 bằng 2. Phân bổ VN10/VN20 thành 10000/4500 thay vì 11000/3500. Không bù hai lỗi thành “chênh số dòng bằng 0”.

### 7.5. Cutoff sai một ký tự

- `postingDate > start` làm mất r01.
- Nhận r16 ở đúng đầu tháng sau vi phạm phạm vi.
- `observedAt < snapshot` thay vì `<= snapshot` làm mất r11.
- Nhận r21 vào v1 làm VND tăng 6000 dù r21 cùng kỳ hạch toán.

Ca thêm r16 trong chương trình là ứng viên cố ý sai phạm vi, không phải tuyên bố rằng chỉ sửa một toán tử trong classifier đầy đủ chắc chắn nhận r16: điều kiện năm/kỳ còn lại có thể chặn nó. Không phóng đại độ bao phủ của fixture.

## 8. Bộ kiểm tra xác định, chỉ trong bộ nhớ

### 8.1. Cách đọc chương trình

Mã JavaScript sau không chứa kết nối, URL, thông tin đăng nhập hoặc thao tác tệp. Nó tạo fixture trong bộ nhớ, so ứng viên với baseline và cài lỗi có chủ đích. Môi trường hỗ trợ BigInt và console có thể chạy nó để in kết quả ra đầu ra chuẩn. Đây là phép kiểm tra contract, không phải kiểm thử hệ thống SAP.

`expectedIds` là danh sách đã chọn bằng tay, không lấy từ `filter(classify)` của ứng viên. Các tổng expected là hằng số riêng. Nó kiểm tra độc lập danh sách chọn và số học trong bài; không loại bỏ mọi lỗi chung của người tạo fixture, nên vẫn cần phép tính tay và người rà soát khác.

```javascript
'use strict';

// Inert, synthetic, in-memory only. No SAP, network, file or process access.
const SNAPSHOT = '2027-01-02T00:00:00Z';
const START = '2026-12-01';
const END = '2027-01-01';
const DEFAULT_OBS = '2027-01-01T12:00:00Z';
const KEY_FIELDS = [
  'sourceSystem', 'client', 'ledger', 'company',
  'fiscalYear', 'document', 'item'
];
const PAYLOAD_FIELDS = [
  'period', 'postingDate', 'currency', 'signedMinor', 'reversalOf'
];
const GROUP_FIELDS = ['company', 'fiscalYear', 'period', 'currency'];
const EXPONENT = Object.freeze({ VND: 0, USD: 2 });

function assert(ok, message) {
  if (!ok) throw new Error(message);
}
function tuple(row, fields) {
  return JSON.stringify(fields.map(field => row[field]));
}
function key(row) { return tuple(row, KEY_FIELDS); }
function groupKey(row) { return tuple(row, GROUP_FIELDS); }
function project(row) {
  return Object.fromEntries(
    [...KEY_FIELDS, ...PAYLOAD_FIELDS].map(field => [field, row[field]])
  );
}
function copy(rows) { return rows.map(row => ({ ...row })); }
function make(id, company, document, item, currency, signedMinor, extra = {}) {
  return Object.freeze({
    rowId: id, sourceSystem: 'SA', client: '100', ledger: '0L',
    company, fiscalYear: '2026', document, item,
    period: '012', postingDate: '2026-12-10',
    currency, signedMinor, reversalOf: '', observedAt: DEFAULT_OBS,
    ...extra
  });
}
const universe = Object.freeze([
  make('r01', 'VN10', 'D100', '001', 'VND', '120000',
    { postingDate: '2026-12-01' }),
  make('r02', 'VN10', 'D100', '002', 'VND', '-20000'),
  make('r03', 'VN10', 'D101', '001', 'VND', '0'),
  make('r04', 'VN20', 'D100', '001', 'VND', '50000'),
  make('r05', 'VN20', 'D102', '001', 'VND', '-10000'),
  make('r06', 'VN10', 'D103', '001', 'USD', '10025'),
  make('r07', 'VN10', 'D103', '002', 'USD', '-25'),
  make('r08', 'VN20', 'D104', '001', 'USD', '2500'),
  make('r09', 'VN20', 'D105', '001', 'USD', '7500'),
  make('r10', 'VN20', 'D106', '001', 'USD', '-7500',
    { reversalOf: 'r09' }),
  make('r11', 'VN10', 'D107', '001', 'VND', '30000',
    { postingDate: '2026-12-31', observedAt: SNAPSHOT }),
  make('r12', 'VN20', 'D108', '001', 'VND', '0'),
  make('r13', 'VN10', 'D109', '001', 'USD', '1000'),
  make('r14', 'VN20', 'D110', '001', 'USD', '1000'),
  make('r15', 'VN10', 'E115', '001', 'VND', '3000',
    { postingDate: '2026-11-30', period: '011' }),
  make('r16', 'VN10', 'E116', '001', 'VND', '4000',
    { postingDate: '2027-01-01', fiscalYear: '2027', period: '001' }),
  make('r17', 'VN10', 'E117', '001', 'VND', '500', { ledger: 'NL' }),
  make('r18', 'VN10', 'E118', '001', 'VND', '700', { client: '200' }),
  make('r19', 'VN10', 'E119', '001', 'VND', '900', { sourceSystem: 'SB' }),
  make('r20', 'VN30', 'E120', '001', 'VND', '1100'),
  make('r21', 'VN10', 'E121', '001', 'VND', '6000', {
    postingDate: '2026-12-31', observedAt: '2027-01-02T00:00:01Z'
  })
]);

// Explicit, manually agreed selection; does not call classify().
const expectedIds = Object.freeze([
  'r01', 'r02', 'r03', 'r04', 'r05', 'r06', 'r07',
  'r08', 'r09', 'r10', 'r11', 'r12', 'r13', 'r14'
]);
const sourceById = new Map(universe.map(row => [row.rowId, row]));
assert(sourceById.size === universe.length, 'Fixture has duplicate rowId');
const baseline = Object.freeze(expectedIds.map(id => {
  assert(sourceById.has(id), `Missing fixture id ${id}`);
  return Object.freeze(project(sourceById.get(id)));
}));

function classify(row) {
  if (row.observedAt > SNAPSHOT) return 'NOT_VISIBLE';
  if (row.sourceSystem !== 'SA') return 'SYSTEM';
  if (row.client !== '100') return 'CLIENT';
  if (row.ledger !== '0L') return 'LEDGER';
  if (!['VN10', 'VN20'].includes(row.company)) return 'COMPANY';
  if (!(row.postingDate >= START && row.postingDate < END)) {
    return 'POSTING_WINDOW';
  }
  if (row.fiscalYear !== '2026' || row.period !== '012') {
    return 'YEAR_PERIOD';
  }
  return 'IN';
}
function validateRow(row) {
  for (const field of [...KEY_FIELDS, ...PAYLOAD_FIELDS]) {
    assert(typeof row[field] === 'string', `Field not string: ${field}`);
  }
  for (const field of KEY_FIELDS) {
    assert(row[field].length > 0, `Empty key field: ${field}`);
  }
  assert(/^-?(0|[1-9][0-9]*)$/.test(row.signedMinor), 'Invalid integer');
  assert(row.signedMinor !== '-0', 'Use canonical zero');
  assert(Object.hasOwn(EXPONENT, row.currency), 'Unknown currency');
  assert(/^\d{4}-\d{2}-\d{2}$/.test(row.postingDate), 'Invalid date shape');
  // All fixture dates are valid. Shape alone is not calendar-date validation.
}
function bucket(rows, keyFunction) {
  const result = new Map();
  for (const row of rows) {
    const k = keyFunction(row);
    if (!result.has(k)) result.set(k, []);
    result.get(k).push(row);
  }
  return result;
}
for (const row of universe) validateRow(row);
const expectedByKey = bucket(baseline, key);
assert([...expectedByKey.values()].every(v => v.length === 1),
  'Baseline must have unique complete keys');

function compareDetails(actual) {
  for (const row of actual) validateRow(row);
  const actualByKey = bucket(actual, key);
  const missing = [];
  const unexpected = [];
  const duplicates = [];
  const payloadMismatch = [];
  for (const [k, entries] of actualByKey) {
    if (!expectedByKey.has(k)) unexpected.push(k);
    if (entries.length !== 1) duplicates.push({ key: k, count: entries.length });
  }
  for (const [k, expectedRows] of expectedByKey) {
    if (!actualByKey.has(k)) {
      missing.push(k);
      continue;
    }
    const actualRows = actualByKey.get(k);
    if (actualRows.length !== 1) continue; // Duplicate: do not choose a winner.
    const changedFields = PAYLOAD_FIELDS.filter(
      field => actualRows[0][field] !== expectedRows[0][field]
    );
    if (changedFields.length) payloadMismatch.push({ key: k, changedFields });
  }
  return {
    pass: !missing.length && !unexpected.length && !duplicates.length
      && !payloadMismatch.length,
    missing, unexpected, duplicates, payloadMismatch
  };
}
function groups(rows) {
  const result = new Map();
  for (const row of rows) {
    validateRow(row);
    const k = groupKey(row);
    if (!result.has(k)) result.set(k, { count: 0, sum: 0n });
    const entry = result.get(k);
    entry.count += 1;
    entry.sum += BigInt(row.signedMinor);
  }
  return result;
}
function currencyTotals(rows) {
  const result = new Map();
  for (const row of rows) {
    result.set(row.currency,
      (result.get(row.currency) || 0n) + BigInt(row.signedMinor));
  }
  return result;
}
function canonicalMap(map, includeCount = true) {
  return JSON.stringify([...map.entries()].sort(([a], [b]) =>
    a < b ? -1 : a > b ? 1 : 0
  ).map(([k, v]) => [k, typeof v === 'bigint'
    ? v.toString()
    : includeCount ? [v.count, v.sum.toString()] : v.sum.toString()
  ]));
}
const expectedGroups = new Map([
  ['["VN10","2026","012","VND"]', { count: 4, sum: 130000n }],
  ['["VN20","2026","012","VND"]', { count: 3, sum: 40000n }],
  ['["VN10","2026","012","USD"]', { count: 3, sum: 11000n }],
  ['["VN20","2026","012","USD"]', { count: 4, sum: 3500n }]
]);
const expectedCurrency = new Map([['VND', 170000n], ['USD', 14500n]]);
function groupPass(rows, includeCount = true) {
  return canonicalMap(groups(rows), includeCount)
    === canonicalMap(expectedGroups, includeCount);
}
function currencyPass(rows) {
  return canonicalMap(currencyTotals(rows)) === canonicalMap(expectedCurrency);
}
function queryRows(rows) {
  return [...groups(rows)].map(([g, v]) => ({ group: g, value: v.sum.toString() }));
}
function queryPass(actualCells) {
  const byGroup = bucket(actualCells, cell => cell.group);
  if (byGroup.size !== expectedGroups.size) return false;
  for (const [g, expected] of expectedGroups) {
    const cells = byGroup.get(g);
    if (!cells || cells.length !== 1) return false;
    if (cells[0].value !== expected.sum.toString()) return false;
  }
  return true;
}

// Simulated candidates, not extracts from SAP objects.
const activeCandidate = universe.filter(row => classify(row) === 'IN').map(project);
const compositeCandidate = copy(activeCandidate); // 1:1 projection contract only.
const queryCandidate = queryRows(compositeCandidate);
let caseCount = 0;
function check(name, condition) {
  assert(condition, `FAIL: ${name}`);
  caseCount += 1;
  console.log(`PASS ${caseCount}: ${name}`);
}
function change(rows, id, delta) {
  const targetKey = key(sourceById.get(id));
  return rows.map(row => key(row) === targetKey
    ? { ...row, signedMinor: (BigInt(row.signedMinor) + BigInt(delta)).toString() }
    : { ...row });
}
function omit(rows, id) {
  const targetKey = key(sourceById.get(id));
  return rows.filter(row => key(row) !== targetKey).map(row => ({ ...row }));
}
const ledger = {};
for (const row of universe) {
  const reason = classify(row);
  ledger[reason] = (ledger[reason] || 0) + 1;
}
check('scope partition', universe.length === 21 && ledger.IN === 14
  && ledger.NOT_VISIBLE === 1 && ledger.POSTING_WINDOW === 2
  && ['SYSTEM', 'CLIENT', 'LEDGER', 'COMPANY'].every(r => ledger[r] === 1)
  && !ledger.YEAR_PERIOD);
check('manual baseline agrees with literal controls', baseline.length === 14
  && groupPass(baseline) && currencyPass(baseline));
check('active detail contract', compareDetails(activeCandidate).pass);
check('composite detail contract', compareDetails(compositeCandidate).pass);
check('query contract', queryCandidate.length === 4 && queryPass(queryCandidate));

const missingZero = omit(activeCandidate, 'r03');
const missingZeroDiff = compareDetails(missingZero);
check('missing zero: same sums but missing key', currencyPass(missingZero)
  && groupPass(missingZero, false) && !groupPass(missingZero)
  && !missingZeroDiff.pass && missingZeroDiff.missing.length === 1);

const acrossCompanies = change(change(activeCandidate, 'r01', 500), 'r04', -500);
check('compensation across companies', currencyPass(acrossCompanies)
  && !groupPass(acrossCompanies)
  && compareDetails(acrossCompanies).payloadMismatch.length === 2);

const withinGroup = change(change(activeCandidate, 'r01', 500), 'r02', -500);
check('compensation within group', currencyPass(withinGroup)
  && groupPass(withinGroup) && !compareDetails(withinGroup).pass
  && compareDetails(withinGroup).payloadMismatch.length === 2);

const swapped = omit(activeCandidate, 'r13');
swapped.push(project(sourceById.get('r14')));
const swappedDiff = compareDetails(swapped);
check('missing and duplicate equal amount', swapped.length === 14
  && currencyPass(swapped) && swappedDiff.missing.length === 1
  && swappedDiff.duplicates.length === 1 && !swappedDiff.pass);

const narrowBuckets = bucket(baseline,
  row => JSON.stringify([row.document, row.item]));
check('narrow key collides across companies',
  narrowBuckets.get('["D100","001"]').length === 2);

const lowerOffByOne = omit(activeCandidate, 'r01');
check('lower bound must be included', classify(sourceById.get('r01')) === 'IN'
  && compareDetails(lowerOffByOne).missing.length === 1);
const upperLeak = [...copy(activeCandidate), project(sourceById.get('r16'))];
check('upper bound must be excluded', classify(sourceById.get('r16')) === 'POSTING_WINDOW'
  && compareDetails(upperLeak).unexpected.length === 1);
const strictSnapshot = universe.filter(row => row.observedAt < SNAPSHOT
  && classify(row) === 'IN').map(project);
check('snapshot equality must be included', strictSnapshot.length === 13
  && compareDetails(strictSnapshot).missing.length === 1
  && !compareDetails(strictSnapshot).pass);
const lateLeak = [...copy(activeCandidate), project(sourceById.get('r21'))];
check('late observed row not in v1', classify(sourceById.get('r21')) === 'NOT_VISIBLE'
  && compareDetails(lateLeak).unexpected.length === 1 && !currencyPass(lateLeak));

const reversedSign = change(activeCandidate, 'r10', 15000);
check('reversal sign matters', reversedSign.length === 14
  && !currencyPass(reversedSign)
  && compareDetails(reversedSign).payloadMismatch.length === 1);
const wrongCurrency = copy(activeCandidate);
wrongCurrency.find(row => key(row) === key(sourceById.get('r14'))).currency = 'VND';
check('currency part of payload and group', !groupPass(wrongCurrency)
  && compareDetails(wrongCurrency).payloadMismatch.length === 1);

const fanOut = [...copy(activeCandidate), project(sourceById.get('r06'))];
check('one-to-many-like fan-out fails multiplicity', fanOut.length === 15
  && compareDetails(fanOut).duplicates.length === 1 && !currencyPass(fanOut));
const wrongQuery = queryCandidate.map(cell => ({ ...cell }));
wrongQuery[0].value = (BigInt(wrongQuery[0].value) + 1n).toString();
check('correct facts do not excuse wrong query cell',
  compareDetails(compositeCandidate).pass && !queryPass(wrongQuery));
const duplicateCell = [...queryCandidate, { ...queryCandidate[0] }];
check('query cell uniqueness', !queryPass(duplicateCell));

console.log('CONTROLS', canonicalMap(groups(activeCandidate)));
console.log('CURRENCIES', canonicalMap(currencyTotals(activeCandidate)));
console.log(`SYNTHETIC_CONTRACT_CHECKS=${caseCount}; SAP_RUNTIME=NOT_EXECUTED`);
```

### 8.2. Đọc kết quả đúng giới hạn

Chương trình có 19 ca kiểm tra, gồm 5 ca dương về phạm vi, baseline và ba biên, cùng 14 ca chứng minh phản ví dụ bị phát hiện hoặc ràng buộc khóa bị vi phạm. Khi tất cả assert đạt, dòng cuối là:

```text
SYNTHETIC_CONTRACT_CHECKS=19; SAP_RUNTIME=NOT_EXECUTED
```

Nhãn PASS của ca âm nghĩa là **bộ kiểm tra nhận ra lỗi được cài**, không phải ứng viên sai đã đạt nghiệm thu. Chẳng hạn `PASS ... missing zero` đi kèm `missingZeroDiff.pass === false`. Đừng trích riêng chữ PASS ra làm evidence rằng dữ liệu thiếu dòng đã đúng.

Các số kiểm soát in ra, viết lại ở dạng dễ đọc:

```text
VN10 / 2026 / 012 / USD: count=3, sumMinor=11000
VN10 / 2026 / 012 / VND: count=4, sumMinor=130000
VN20 / 2026 / 012 / USD: count=4, sumMinor=3500
VN20 / 2026 / 012 / VND: count=3, sumMinor=40000
USD=14500; VND=170000
```

### 8.3. Điều chương trình không chứng minh

- Không xác nhận semantic key hoặc cấu hình update của một aDSO thật.
- Không chạy DTP, activation, process chain hoặc trích xuất CDS.
- Không mô phỏng record mode, retry, before/after-image hay thứ tự request.
- Không đo độ trễ, thông lượng hoặc tính nhất quán khi đang có người ghi đồng thời.
- Không xác nhận authorization của SAP, quyền nguồn, quyền SAC hay kết nối nào.
- Không kiểm tra mọi biến thể ngày sai, null, nguồn tiền tệ lạ hoặc kiểu số của giao diện thật.
- Không chứng minh join engine: ca fan-out chỉ thêm một occurrence giả lập để kiểm tra multiplicity.
- Không thay thế kiểm chứng trên hệ thống được cấp phép ở bước triển khai sau.

Hàm validateRow có chủ đích nhỏ: kiểm tra kiểu chuỗi, khóa không rỗng, dạng số nguyên, currency được biết và hình dạng ngày. Regex ngày không kiểm tra lịch, ví dụ không tự phát hiện ngày 31/02. Không được tái dùng nó như một bộ xác thực dữ liệu sản xuất hoàn chỉnh.

### 8.4. Phải giữ cả kết quả tốt và kết quả lỗi

Với mỗi biên, evidence thiết kế nên có: baseline ID, contract ID, danh sách khóa tham chiếu, nhóm kiểm soát, số thiếu/thừa/trùng/sai payload và verdict. Với ứng viên lỗi, lưu ít nhất một ví dụ khóa và trường lệch. Chỉ lưu ảnh “19 PASS” làm mất phần chứng minh rằng phép kiểm tra đã thực sự phân biệt đúng/sai như mong muốn.

Ví dụ ghi ca r03 bị thiếu:

```text
case_id = NEG-ZERO-01
baseline = B-DEC-2026-v1
boundary = ACTIVE_SIMULATED
expected_detail_rows = 14
actual_detail_rows = 13
missing_key = ["SA","100","0L","VN10","2026","D101","001"]
missing_count = 1
unexpected_count = 0
duplicate_key_count = 0
payload_mismatch_key_count = 0
sum_only_by_group = MATCH
detail_verdict = FAIL
sap_runtime = NOT_EXECUTED
```

Không cộng số khóa duplicate với số occurrence thừa mà không nói đơn vị. Một khóa xuất hiện ba lần là một duplicate key, nhưng có hai occurrence thừa theo contract duy nhất. Mẫu code báo cả khóa và count để tránh lẫn hai chỉ số.

## 9. Sản phẩm mẫu: hồ sơ nghiệm thu thiết kế đầu-cuối

**Bối cảnh:** Nhóm báo cáo tài chính giả lập cần chốt thiết kế kho cho VN10/VN20 tháng 12, nhưng chưa có môi trường SAP được thực thi. Đầu vào là 21 dòng ở mục 5, danh sách 14 rowId tham chiếu chọn tay, quy tắc phạm vi B-DEC-2026-v1 và Query contract Q_ACCEPT_V1. Người rà soát phải bàn giao một hồ sơ có thể kiểm lại, không phải giấy xác nhận đã nạp kho.

**Đường đi của kịch bản:** đóng băng danh sách nguồn và sổ loại trừ → so active giả lập với baseline → so phép chiếu CompositeProvider riêng → so bốn ô Query → cài các phản ví dụ → lập gói kết quả và danh sách bằng chứng còn thiếu. Sản phẩm hoàn chỉnh gồm ma trận mục 9.3, hồ sơ điền số mục 9.4, tiêu chí mục 9.6 và quyết định ngoại lệ mục 9.7; code mục 8 là công cụ tái kiểm trong bộ nhớ cho đúng bộ dữ liệu này.

### 9.1. Viết điều kiện bằng ngôn ngữ có thể phán quyết

Không viết: “Báo cáo phải đúng với nguồn”. Câu đó thiếu tập nguồn, mốc thời gian, grain và định nghĩa đúng.

Có thể viết cho thiết kế này:

> Với baseline B-DEC-2026-v1 và Query contract Q_ACCEPT_V1, tập active dự kiến và tập fact tiêu thụ dự kiến phải chứa đúng 14 khóa K đã chốt, mỗi khóa một occurrence; mọi trường payload đã liệt kê phải bằng tham chiếu. Bốn nhóm công ty/năm/kỳ/tiền tệ phải có số dòng góp và tổng signedMinor như bảng chuẩn. Không cho phép chênh lệch tiền nguyên, thiếu/thừa/trùng khóa hoặc thay payload. Bằng chứng thực thi trên SAP không nằm trong kết quả của bài tập.

Điều kiện này quyết định được một ứng viên cụ thể có đạt hay không. Nó cũng cho biết vì sao chỉ có tổng USD và VND chưa đủ.

### 9.2. Tách các trạng thái kết luận

| Trạng thái | Khi dùng trong hồ sơ | Không được hiểu thành |
|---|---|---|
| PASS_DESIGN_CHECK | Định nghĩa có đủ đầu vào, expected và ca phản ví dụ; kiểm tra tổng hợp đạt | SAP đã chạy đúng |
| FAIL_DATA_CONTRACT | Có một sai lệch được chứng minh với cùng baseline/contract | Tự động biết nguyên nhân kỹ thuật |
| HOLD_EVIDENCE | Thiếu snapshot, metadata, trường bắt buộc hoặc không chứng minh được cùng ngữ cảnh | PASS có điều kiện ngầm |
| NOT_EXECUTED | Bước xác minh chưa được thực hiện | Không có lỗi |

Một hồ sơ có thể đồng thời có PASS_DESIGN_CHECK cho logic đối chiếu và NOT_EXECUTED cho SAP runtime. Không ép thành một màu xanh chung.

Nếu source và warehouse lấy từ hai mốc khác nhau, trước tiên là HOLD_EVIDENCE cho phép đối chiếu đó. Không kết luận pipeline sai chỉ từ hai số không cùng phạm vi; cũng không bỏ qua chênh lệch. Cần xác định lại cặp snapshot tương thích hoặc lập cầu nối các biến động giữa hai mốc.

### 9.3. Ma trận tiêu chí có chủ sở hữu

| ID | Tiêu chí | Expected | Evidence thiết kế | Vai trò chốt |
|---|---|---|---|---|
| AC-SCOPE | Phân hoạch fixture không chồng lấn | 21 = 14 + 6 + 1 | Reason từng rowId; điều kiện chọn | Chủ dữ liệu nguồn |
| AC-KEY | Khóa đủ grain và duy nhất | 14 khóa K khác nhau | Danh sách K; va chạm nếu dùng khóa hẹp | Kiến trúc sư dữ liệu |
| AC-ACTIVE | Active dự kiến bằng baseline | 0 thiếu, 0 thừa, 0 trùng, 0 sai payload | Diff chi tiết theo K | Người thiết kế kho |
| AC-CONSUME | Tập tiêu thụ không mất/nhân fact | Cùng K và payload | Diff riêng ở biên CompositeProvider | Người thiết kế lớp tiêu thụ |
| AC-GROUP | Phân bổ công ty/tiền tệ đúng | Bốn nhóm chuẩn | Count và sumMinor từng nhóm | Chủ nghiệp vụ báo cáo |
| AC-QUERY | Ô Query đúng ngữ nghĩa | 4 ô, tổng đúng, không duplicate cell | Query contract và expected cells | Chủ báo cáo |
| AC-NEG | Các lỗi cài vào bị từ chối | Missing zero, bù trừ, duplicate, cutoff đều bị phát hiện | Ca âm và loại diff | Người kiểm thử |
| AC-RUNTIME | Môi trường thực tế được chứng minh | Chưa có trong bài | NOT EXECUTED | Nhóm triển khai được cấp phép |

Tên vai trò chỉ là cách phân trách nhiệm của tình huống. Không giả rằng các cá nhân cụ thể đã ký, cũng không dùng “chủ dữ liệu” làm bằng chứng quyền truy cập khi chưa xác minh.

### 9.4. Mẫu hồ sơ chốt thiết kế

```text
acceptance_package_id: AP-BW-DESIGN-DEC26-v1
baseline_id: B-DEC-2026-v1
source_schema: SYNTHETIC_DOCUMENT_LINE_V1
scope_contract: mục 3 của bài
source_snapshot: 2027-01-02T00:00:00Z, inclusive
posting_window: [2026-12-01, 2027-01-01)
semantic_key: sourceSystem/client/ledger/company/fiscalYear/document/item
active_state_assumption: one final state per key; no delta image simulation
consume_contract: 1:1 projection, no join, no union
query_contract: Q_ACCEPT_V1
money_basis: signed integer minor units, no translation
expected_detail_rows: 14
expected_query_groups: 4
expected_vnd_minor: 170000
expected_usd_minor: 14500
allowed_amount_delta_minor: 0 per key and per group
synthetic_contract_cases: 19
synthetic_result: PASS_DESIGN_CHECK nếu toàn bộ assert đạt
sap_runtime_result: NOT_EXECUTED
authorization_runtime_result: NOT_EXECUTED
performance_runtime_result: NOT_EXECUTED
business_approval: PENDING
technical_approval: PENDING
```

PENDING không phải chữ ký. Khi chuyển mẫu sang hồ sơ thật, cần ghi ai chốt baseline, ai chốt công thức và ai có quyền phê duyệt. Đừng để cùng một người vừa sửa expected sau khi thấy ứng viên, vừa tự coi đó là nghiệm thu độc lập.

### 9.5. Vì sao chọn cách thiết kế này?

1. **Baseline độc lập, có phiên bản:** danh sách 14 rowId và bốn tổng chuẩn được chốt trước ứng viên, tránh lấy kết quả cần kiểm tra làm chuẩn. v1 giữ nguyên khi có r21 đến muộn để vẫn giải thích được báo cáo cũ.
2. **Khóa đủ và multiplicity trước Map:** r01/r04 khác company phải sống độc lập; r14 lặp vẫn là lỗi dù payload giống nhau. Một Map ghi đè hoặc một tổng USD không thể chứng minh hai điều đó.
3. **Chi tiết và nhóm là hai lớp bổ sung:** so payload bắt bù trừ r01/r02 trong cùng nhóm; count theo nhóm bắt mất dòng zero. Tổng công ty giúp khoanh vùng nhưng không thay so từng dòng.
4. **Biên Query và phạm vi người dùng riêng:** bốn ô đúng không suy từ 14 fact đúng, còn hai nhóm VN10 chỉ là expected cho kiểm tra quyền tương lai. Điều này ngăn trộn PASS logic với NOT_EXECUTED runtime hoặc chữ ký PENDING.

### 9.6. Tiêu chí Given–When–Then cho gói bàn giao

| ID | Given | When | Then |
|---|---|---|---|
| GWT-01 | Fixture và contract v1 đã đóng băng | Phân loại 21 rowId theo thứ tự reason đã chốt | 14 IN, 6 ngoài scope, 1 NOT_VISIBLE; không đếm trùng reason |
| GWT-02 | Hai ứng viên active/CompositeProvider mô phỏng cùng baseline | So mỗi biên bằng K, multiplicity và toàn payload | Mỗi biên có 14 khóa duy nhất; missing/extra/duplicate/mismatch đều 0 |
| GWT-03 | Tập fact chuẩn và Q_ACCEPT_V1 | Tạo các ô Query mô phỏng | Đúng 4 ô duy nhất: VN10/VND 130000, VN20/VND 40000, VN10/USD 11000, VN20/USD 3500 minor |
| GWT-04 | Ứng viên bỏ r03 nhưng mọi tổng tiền vẫn bằng chuẩn | So chi tiết và count góp nhóm | FAIL_DATA_CONTRACT, missing r03; VN10/VND có 3 dòng thay vì 4, không đổi baseline |
| GWT-05 | Ứng viên tăng r01 500 và giảm r02 500 | So tổng nhóm rồi so payload | Tổng nhóm vẫn khớp nhưng đúng hai khóa sai payload; phán quyết FAIL |
| GWT-06 | Hồ sơ chỉ có 19 ca tổng hợp PASS, chưa có evidence SAP/quyền/chữ ký | Viết kết luận bàn giao | Chỉ PASS_DESIGN_CHECK logic; SAP/quyền NOT_EXECUTED và phê duyệt PENDING được giữ riêng |

### 9.7. Nhánh ngoại lệ và hành động trên hồ sơ

- **Khác snapshot hoặc thiếu giá trị biến Query:** đặt HOLD_EVIDENCE cho phép so đó, ghi rõ hai ngữ cảnh và phần còn thiếu. Không tự suy nguyên nhân pipeline, không sửa nguồn hoặc thử chạy tenant để lấp evidence.
- **r21 đến sau cutoff:** không thêm vào v1; nếu được người có trách nhiệm chốt lại thì tạo v2 và cầu nối +1 dòng/+6000 VND ở VN10. Đây là điều kiện của hồ sơ giả lập, chưa có phê duyệt thật nào được thực hiện.
- **Chỉ có ảnh tổng tiền, không có khóa chi tiết:** chưa đủ cho AC-ACTIVE/AC-CONSUME; ghi thiếu evidence thay vì phán quyết toàn bộ thiết kế đã đạt. Việc thu thập dữ liệu thật sau này còn phải đúng quyền và phạm vi cần thiết.

## 10. Evidence nào cần cho Query và người xem?

### 10.1. Cùng số nhưng khác người dùng chưa chắc cùng kỳ vọng

Trong BW/4HANA, standard authorization liên quan đến thao tác và đối tượng; analysis authorization liên quan đến lát dữ liệu nghiệp vụ được phép phân tích. Vì vậy bằng chứng người phát triển chạy đúng không thay thế kết quả theo đối tượng người dùng cần nghiệm thu. [SAP Learning: Differentiating Between Standard and Analysis Authorizations](https://learning.sap.com/courses/implementing-authorizations-in-sap-bw-4hana/differentiating-between-standard-and-analysis-authorizations-in-sap-bw-4hana_ee967522-36d5-461e-a385-c4f15ddc3b25).

Thiết kế gói kiểm thử nên tách:

| Đối tượng giả định | Phạm vi cần kiểm chứng sau này | Expected thiết kế |
|---|---|---|
| Vai trò tổng hợp được phê duyệt | VN10 và VN20 | Bốn nhóm của baseline |
| Vai trò chỉ VN10 | Chỉ VN10 theo thiết kế quyền được phê duyệt | Hai nhóm VN10: VND 130000, USD 11000 |
| Vai trò không được xem dữ liệu | Theo contract quyền đã chốt | Không được lộ dữ liệu ngoài quyền; cách thể hiện phải được đặc tả |

Bảng này là yêu cầu kiểm chứng tương lai, không thực thi phân quyền. Không giả định rằng gõ filter VN10 tương đương bảo vệ quyền VN10, hoặc rằng query nhất định sẽ tự lọc phần không được phép thay vì báo lỗi. Cơ chế và hành vi phải được chốt theo mô hình quyền thực tế. Bài không hướng dẫn cấp quyền rộng hơn để làm cho kiểm tra qua.

### 10.2. Dữ liệu master và ngày hiệu lực

Nếu Query dùng thuộc tính, text hoặc hierarchy phụ thuộc thời gian, key date quyết định thời hiệu chọn dữ liệu master. Do đó cần ghi key date của evidence chứ không chỉ ngày hạch toán. [SAP Learning: Creating Simple Queries, General Settings](https://learning.sap.com/courses/creating-queries-in-sap-bw-4hana/creating-simple-queries_c7050a49-817d-4b2e-943c-c4ab8636be4e).

Trong fixture không có master data nên key date không tham gia số học. Nếu thêm phân vùng vùng kinh doanh theo công ty, cùng khóa công ty có thể được gán nhãn khác theo thời điểm. Khi đó phải chốt phiên bản mapping và ngày hiệu lực. So text đang hiển thị mà không so khóa có thể báo lệch giả; chỉ so khóa mà không chốt hierarchy lại có thể bỏ sai phân bổ báo cáo.

Ba loại mốc không được nhập làm một:

1. Ngày hạch toán chọn nghiệp vụ.
2. Snapshot nguồn giới hạn những dòng đã biết.
3. Key date/mốc master quyết định ngữ nghĩa thuộc tính phụ thuộc thời gian.

Một ngày “31/12” trong tên file không chứng minh cả ba mốc này.

### 10.3. Danh mục evidence tối thiểu ở lần thực thi được phép sau này

Đây là danh mục cần giao cho người triển khai, không phải hướng dẫn chạy trên hệ thống trong bài:

- Baseline ID, contract ID và phiên bản thiết kế/mapping.
- Nguồn của dữ liệu tham chiếu, phạm vi được cấp phép và mốc chốt.
- Định danh điểm đối chiếu, grain và trạng thái dữ liệu quan sát.
- Điều kiện Query đã phân giải, không chỉ tên biến chưa có giá trị.
- Phạm vi người dùng cần nghiệm thu và kết quả kỳ vọng theo phạm vi ấy.
- Currency, đơn vị, dấu, scaling và có/không quy đổi.
- Khóa, payload và danh sách khác biệt có thể truy vết.
- Count và tổng theo nhóm, bao gồm các nhóm có giá trị 0 nếu contract yêu cầu.
- Những bước chưa chạy, evidence còn thiếu và người chịu trách nhiệm hoàn tất.

Không lưu mật khẩu, token hay dữ liệu cá nhân không cần thiết vào hồ sơ. Khi dùng dữ liệu thật, evidence chỉ nên chứa phần cần cho nghiệm thu và phải phù hợp với đối tượng được phép xem. Bộ dữ liệu giả lập của bài tránh vấn đề đó nhưng không tự cấp quyền đọc dữ liệu thật.

## 11. Xử lý sai lệch mà không sửa số chuẩn tùy tiện

### 11.1. Quy trình phân loại sai lệch

```text
Có cùng baseline và contract không?
  Không/chưa rõ → HOLD_EVIDENCE; xác định lại phạm vi.
  Có → Schema và grain có đủ không?
    Không → HOLD_EVIDENCE hoặc FAIL theo tiêu chí schema đã chốt.
    Có → So khóa và multiplicity.
      Sai → FAIL_DATA_CONTRACT, giữ danh sách khóa.
      Đúng → So payload.
        Sai → FAIL_DATA_CONTRACT, giữ trường và giá trị hai phía.
        Đúng → So nhóm và ô Query theo contract.
          Sai → FAIL_DATA_CONTRACT ở biên nhóm/tiêu thụ.
          Đúng → Kết luận dữ liệu đúng trong phạm vi đã kiểm tra.
```

Không dùng cây này để suy đoán nguyên nhân kỹ thuật. Ví dụ payload sai ở biên CompositeProvider trong khi active đúng chỉ khoanh vùng khoảng phát sinh khác biệt, chưa chứng minh đó là join, cache, filter hay một lỗi cấu hình cụ thể.

Với ca r03, không cần kiểm tra tỷ giá vì số 0 bị thiếu là vấn đề khóa. Với ca bù trừ trong nhóm, không cần tìm tổng cấp cao hơn vì nó đã đúng theo thiết kế của phản ví dụ. Chọn phép kiểm tra theo loại sai lệch giúp tránh điều tra lan man.

### 11.2. Sửa ứng viên khác mở baseline mới

Giả sử ứng viên thiếu r03. Nếu r03 thuộc đúng hợp đồng nguồn, phải sửa ứng viên hoặc thiết kế khiến nó bị loại. Không xóa r03 khỏi baseline chỉ để làm diff bằng 0.

Giả sử r21 đến muộn và nghiệp vụ quyết định chốt bổ sung. Khi đó có thể tạo **B-DEC-2026-v2** với mốc quan sát mới, danh sách thay đổi và phê duyệt riêng. Bộ v1 vẫn giữ nguyên để giải thích báo cáo cũ. Chênh v2-v1 phải có cầu nối, không chỉ một tổng mới.

Trong ví dụ nếu chỉ thêm r21:

| Chỉ tiêu | v1 | v2 giả định | Biến động |
|---|---:|---:|---:|
| Số dòng chi tiết | 14 | 15 | +1 |
| VN10/VND số dòng | 4 | 5 | +1 |
| VN10/VND minor | 130000 | 136000 | +6000 |
| Tổng VND minor | 170000 | 176000 | +6000 |
| Tổng USD minor | 14500 | 14500 | 0 |
| Số nhóm Query | 4 | 4 | 0 |

Đúng bốn nhóm trong cả hai phiên bản không có nghĩa hai bộ giống nhau. Ngược lại, tổng VND khác không tự chứng minh ứng viên v2 sai nếu baseline đã hợp lệ chuyển phiên bản. Điều quyết định là cặp contract và evidence được dùng.

### 11.3. Khi cần thay grain

Nếu sau này báo cáo chuyển từ dòng chứng từ sang số dư cuối ngày, không giữ nguyên phép cộng và checklist rồi đổi tên. Cần đặc tả lại quan hệ giữa trạng thái và biến động, chiều thời gian cộng được, phép chọn bản cuối và cách đối chiếu các ngày không có giao dịch.

Tương tự, một tỷ lệ không thể nghiệm thu bằng cách cộng các tỷ lệ từng nhóm. Phải chốt tử số, mẫu số, cách xử lý mẫu bằng 0 và cấp tính toán. Bộ bài này cố ý chỉ dùng SUM của số tiền có dấu, không mở rộng kết quả sang mọi loại key figure.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ thấy VND 170000 và USD 14500 rồi kết luận khớp | Bù trừ r01/r02 vẫn qua mọi tổng nhóm; tiền đúng che payload sai | So K và từng trường payload; yêu cầu mismatch bằng 0 trước kết luận |
| Bỏ r03/r12 vì bằng 0, hoặc xóa cặp r09/r10 | Mất bốn khóa nhưng tổng không đổi; không còn chứng minh độ phủ và đường đảo | Giữ tất cả khóa thuộc contract, kiểm count góp nhóm và ca thiếu zero/cặp đảo |
| Tạo Map ứng viên rồi mới kiểm duplicate | Occurrence sau ghi đè occurrence trước, mất dấu r14 bị lặp | Bucket theo K, đếm occurrence trước; duplicate phải FAIL thay vì tự chọn một dòng |
| Dùng document/item làm khóa vì mẫu ít dòng | r01 và r04 va chạm dù thuộc hai company | Chốt grain và đủ bảy chiều của K; không thêm currency để chữa thiếu company |
| So 14 fact với 4 ô Query như cùng grain | Gán lỗi giả cho tổng hợp hợp lệ, hoặc cho bốn ô đúng che fact thiếu | Đối chiếu chi tiết ở biên active/CompositeProvider, ô theo Q_ACCEPT_V1 ở Query |
| Cộng minor VND và USD hoặc chia mọi số cho 100 | Số không có đơn vị chung; VND bị thu nhỏ sai theo giả định USD | Giữ currency trong payload/nhóm; VND mũ 0 và USD mũ 2 chỉ theo fixture đã chốt |
| Đưa r21 vào v1 vì cùng ngày hạch toán, hoặc đổi expected cho hết diff | Trộn ngày nghiệp vụ với observedAt, phá khả năng giải thích baseline cũ | Giữ cutoff inclusive của v1; nếu được chấp thuận thì lập v2 với cầu nối +6000 VND |
| Ghi “SAP và phân quyền đã nghiệm thu” từ 19 PASS offline | Logic tổng hợp không thực thi SAP hay xác nhận quyền người xem | Tách PASS_DESIGN_CHECK, NOT_EXECUTED runtime/quyền và PENDING phê duyệt; không cấp quyền để làm bài qua |

## Bài thực hành

Hãy làm các bài dưới đây trước khi đọc phần tự đối chiếu. Không sửa chương trình hoặc kết nối SAP để trả lời; có thể tính từ bảng dữ liệu.

### Bài 1. Chốt phạm vi và ca biên

**Đầu vào:** Một bản đặc tả ghi: “Lấy dữ liệu tháng 12 năm 2026 mới nhất”; các dữ kiện nguồn và biên thời gian ở mục 3–5. Hãy sửa thành contract đủ để chọn đúng tập IN của bài. Nêu ít nhất hai điều mà từ “mới nhất” đang che giấu. Phán quyết r01, r11, r16 và r21 với baseline v1.

Sản phẩm: một đoạn contract ngắn, bảng bốn dòng và lý do IN/OUT. Không chỉ viết ngày cuối tháng.

### Bài 2. Đánh giá báo cáo chỉ có tổng tiền tệ

**Đầu vào:** Một ứng viên có 14 dòng, VND 170000, USD 14500; baseline chi tiết ở mục 5. Người gửi kết luận đã khớp hoàn toàn với nguồn. Hãy nêu hai ứng viên sai khác nhau có thể vẫn cho đúng ba con số đó. Với mỗi ứng viên, chỉ ra phép kiểm tra bắt lỗi và phép kiểm tra vẫn bị qua mặt.

Sản phẩm: hai phản ví dụ dùng đúng rowId và số tiền của fixture, không dùng câu chung “có thể có lỗi”.

### Bài 3. Dòng bằng không và cặp đảo

**Đầu vào:** 14 dòng IN của baseline v1; một người đề xuất bỏ mọi dòng có signedMinor bằng 0 và xóa cả cặp r09/r10 vì tổng bằng 0. Tính số dòng còn lại và tổng theo hai tiền tệ. Cho biết contract nào bị vi phạm, ngay cả khi các tổng không đổi.

Sản phẩm: số dòng, VND, USD, danh sách khóa mất theo rowId, kết luận.

### Bài 4. Khóa hẹp và bảng mapping

**Đầu vào:** Một thiết kế đề xuất khóa active là `(document,item)`; company chỉ là data field; hai dòng r01/r04 trong bảng nguồn. Dùng chúng để chỉ ra mất khả năng biểu diễn gì. Có được dùng thêm currency để “sửa tạm” khóa hẹp này không? Giải thích trong phạm vi fixture và trong phạm vi thiết kế dài hạn.

Sản phẩm: khóa đầy đủ của hai dòng và lý do chọn khóa theo grain, không theo việc dữ liệu mẫu tình cờ khác nhau.

### Bài 5. Baseline v2

**Đầu vào:** Baseline v1 và r21=6000 VND ở VN10; giả sử chủ nghiệp vụ phê duyệt bổ sung duy nhất r21, snapshot mới bao gồm dòng đó. Tính bảng nhóm và tổng tiền tệ v2. Chỉ ra thành phần nào giữ nguyên, thành phần nào đổi và evidence cần bổ sung để giải thích khác biệt với báo cáo v1.

Sản phẩm: bốn nhóm mới, số dòng, cầu nối v1→v2. Không đưa r16 hoặc các ledger/client khác vào chỉ vì snapshot tăng.

### Bài 6. Kết luận nghiệm thu trung thực

**Đầu vào:** Bạn có kết quả 19 ca tổng hợp PASS, bảng số chuẩn đã chốt, nhưng chưa có bằng chứng runtime SAP, chưa có kiểm tra người dùng chỉ VN10 và chưa có chữ ký nghiệp vụ. Hãy viết kết luận không quá sáu câu. Phân biệt điều đã chứng minh, điều chưa chạy và điều cần chốt tiếp.

Sản phẩm: đoạn có thể đặt vào hồ sơ thiết kế, không chứa lời khẳng định “đã nghiệm thu SAP” hoặc “đã kiểm tra phân quyền”.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải cho sáu bài thực hành</summary>

### Lời giải 1

Contract phải có hệ SA, client 100, ledger 0L, công ty VN10/VN20, fiscalYear 2026, period 012, ngày hạch toán trong `[2026-12-01,2027-01-01)`, observedAt không lớn hơn `2027-01-02T00:00:00Z`, tiền tệ giữ nguyên và không quy đổi. Khóa và đơn vị tiền phải theo định nghĩa của bài.

“Mới nhất” chưa nói mới nhất tại thời điểm nào và đó là thời điểm nghiệp vụ hay quan sát nguồn. Nó cũng chưa nói có lấy các dòng đến muộn sau lần chốt hay không. Không dùng ngày chạy chương trình để điền thay những điều thiếu này.

- r01 IN: đúng đầu kỳ, các điều kiện khác hợp lệ.
- r11 IN: đúng cuối ngày cuối kỳ và quan sát bằng snapshot được phép.
- r16 OUT: ngày đúng cận trên bị loại; năm/kỳ cũng không thuộc scope.
- r21 NOT_VISIBLE: cùng ngày nghiệp vụ trong kỳ nhưng quan sát muộn một giây.

### Lời giải 2

Phản ví dụ A: r01 tăng 500, r04 giảm 500. Cả số dòng và tổng tiền tệ không đổi; hai nhóm công ty lệch 500 và payload hai khóa sai. So nhóm hoặc payload phát hiện.

Phản ví dụ B: r01 tăng 500, r02 giảm 500. Cả số dòng, tổng tiền tệ và tổng từng nhóm không đổi; tập khóa cũng không đổi. Chỉ so payload từng khóa mới phát hiện đúng hai số sai.

Có thể chọn phản ví dụ thứ hai khác: bỏ r13 và thêm một occurrence r14. Khi đó 14 dòng và USD 14500 giữ nguyên nhưng thiếu một khóa, trùng một khóa và phân bổ công ty lệch. Cần nói rõ phép so multiplicity chứ không chỉ so tập khóa sau khi Map đã ghi đè.

### Lời giải 3

Có hai dòng 0 là r03, r12; bỏ chúng làm từ 14 còn 12 dòng. Bỏ tiếp r09/r10 làm còn **10 dòng**. Tổng vẫn VND **170000**, USD **14500** vì các dòng bị bỏ cộng bằng 0 theo từng tiền tệ.

Nhưng thiếu bốn khóa hợp lệ: r03, r12, r09, r10. Điều kiện độ phủ chi tiết và khả năng truy vết cặp gốc/đảo đều vi phạm. Đếm dòng góp nhóm cũng khác: VN10/VND từ 4 xuống 3, VN20/VND từ 3 xuống 2, VN20/USD từ 4 xuống 2. VN10/USD vẫn 3. Tổng bằng nhau không cứu được ứng viên.

### Lời giải 4

Hai khóa đầy đủ:

```text
r01 = ["SA","100","0L","VN10","2026","D100","001"]
r04 = ["SA","100","0L","VN20","2026","D100","001"]
```

Khóa `(D100,001)` không phân biệt hai công ty, nên không biểu diễn hai trạng thái độc lập theo grain cam kết. Thêm currency không giúp trong chính ví dụ vì cả hai đều VND. Dù một fixture khác có hai currency khác nhau, currency vẫn không thay thế các chiều định danh bắt buộc của nghiệp vụ.

Không dùng số dòng ít hoặc dữ liệu một kỳ làm bằng chứng khóa hẹp an toàn dài hạn. Cần chứng minh semantic key theo nguồn và phạm vi doanh nghiệp, kể cả nguồn/client/ledger/năm có thể trùng số chứng từ.

### Lời giải 5

| Nhóm | Số dòng v2 | signedMinor v2 |
|---|---:|---:|
| VN10 / 2026 / 012 / VND | 5 | 136000 |
| VN20 / 2026 / 012 / VND | 3 | 40000 |
| VN10 / 2026 / 012 / USD | 3 | 11000 |
| VN20 / 2026 / 012 / USD | 4 | 3500 |

Tổng 15 dòng; VND 176000, USD 14500. Cầu nối duy nhất là thêm khóa r21 với +6000 VND vào VN10; không có dòng bị xóa hoặc payload cũ bị sửa. Số nhóm vẫn 4.

Cần baseline ID v2, snapshot mới chính xác, phê duyệt thay đổi, danh sách khóa thêm và lý do bổ sung. Giữ v1 bất biến và chỉ rõ báo cáo dùng phiên bản nào. Snapshot tăng không thay các điều kiện hệ, client, ledger, công ty, kỳ hoặc ngày, nên r16 đến r20 vẫn không tự vào scope.

### Lời giải 6

Một kết luận thích hợp:

> Hợp đồng B-DEC-2026-v1 và Q_ACCEPT_V1 đã có bộ số tham chiếu, khóa chi tiết và số kiểm soát theo nhóm. Cả 19 ca kiểm tra trên dữ liệu tổng hợp đạt, bao gồm các ca chứng minh phát hiện mất dòng 0, bù trừ, duplicate và sai cutoff. Kết quả chỉ xác nhận logic contract trong phạm vi fixture, không xác nhận thực thi BW/4HANA. Runtime SAP và kiểm tra phạm vi người dùng VN10 chưa được thực hiện. Phê duyệt nghiệp vụ vẫn đang chờ. Hồ sơ cần những bằng chứng và phê duyệt đó trước khi kết luận nghiệm thu môi trường triển khai.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao inbound count, active-key count và số ô Query không được đặt chung một tiêu chí “số dòng bằng nhau”?
2. Một nhóm tổng khớp cả count và sum đã chứng minh từng payload trong nhóm đúng chưa? Vì sao?
3. Vì sao phải chốt thứ tự reason code? Có được cộng số cờ vi phạm rồi gọi đó là số dòng loại trừ không?
4. Khi nào một phép so nên HOLD_EVIDENCE thay vì kết luận FAIL_DATA_CONTRACT ngay?
5. observedAt, postingDate và key date có vai trò khác nhau như thế nào trong evidence?
6. Vì sao filter VN10 và kết quả VN10 đúng chưa đủ chứng minh quyền phân tích của người dùng?
7. Một khóa có ba occurrence làm tăng chỉ số duplicate-key bao nhiêu, và occurrence thừa bao nhiêu theo contract một dòng mỗi K?

<details>
<summary>Mở đáp án cho bảy câu tự kiểm tra</summary>

1. Chúng đo các grain khác nhau: lần nhận đầu vào, trạng thái hợp nhất theo K và nhóm phân tích. Số bằng nhau tình cờ không chứng minh đúng; trong fixture 14 fact ánh xạ thành 4 ô Query hợp lệ.
2. Chưa. r01 tăng 500 và r02 giảm 500 giữ count/sum nhóm nhưng hai payload sai. Phải so giá trị tại từng K với tham chiếu độc lập.
3. Reason đầu tiên tạo phân hoạch không chồng lấn, giúp kiểm 21=14+6+1. Một dòng có thể vi phạm nhiều cờ; tổng cờ không còn là số dòng duy nhất nên phải báo như thước đo khác.
4. Khi chưa chứng minh được cùng snapshot/contract, thiếu trường bắt buộc hoặc thiếu giá trị Query cần để đối chiếu. HOLD ghi thiếu bằng chứng; chỉ FAIL dữ liệu khi có điều kiện và sai lệch được chứng minh trong phạm vi tương thích.
5. postingDate chọn kỳ nghiệp vụ; observedAt giới hạn những dòng đã biết tại snapshot; key date chọn ngữ nghĩa master phụ thuộc thời gian nếu mô hình có dùng. Fixture không có master, nên không giả nhận key date đã tham gia tính số.
6. Filter là điều kiện của Query đang xét, không phải evidence đầy đủ về quyền thực tế và các đường truy cập cần kiểm. Phải có contract quyền và bằng chứng theo người dùng được phê duyệt; bài chưa thực hiện kiểm tra đó.
7. Có một duplicate key với count=3 và hai occurrence thừa. Hai chỉ số có đơn vị khác nhau; giữ count theo K giúp không nhập chúng thành một số mơ hồ.

</details>

## 12. Bảng rà nhanh trước khi chốt hồ sơ thiết kế

Dùng bảng sau để kiểm tra tính sẵn sàng của **hồ sơ**, không để tự đổi trạng thái hệ thống hoặc tự phê duyệt triển khai.

| Câu hỏi | Dấu hiệu đã chốt | Nếu chưa có |
|---|---|---|
| Số chuẩn đến từ đâu? | Snapshot tham chiếu độc lập ứng viên | HOLD, không lấy ứng viên làm chuẩn |
| Grain từng biên là gì? | Dòng nguồn, trạng thái active, fact tiêu thụ, ô Query được tách | Chốt lại contract |
| Khóa có đủ không? | Đủ chiều định danh, giữ số 0 đầu | Bổ sung chứng minh grain |
| Có mất dòng 0 không? | So tập khóa và số dòng góp nhóm | Thêm ca thiếu r03/r12 |
| Cặp đảo có được giữ không? | Gốc và đảo là hai khóa với dấu đúng | Bổ sung evidence chi tiết |
| Có lỗi bù trừ không? | So payload và nhóm công ty/tiền tệ | Không chỉ dùng tổng toàn cục |
| Có nhầm đơn vị không? | Currency và minor-unit basis đi cùng số | Chốt lại ngữ nghĩa tiền |
| Cận thời gian rõ chưa? | Khoảng nửa mở và snapshot inclusive cụ thể | Thêm ví dụ đúng cận |
| Query contract cố định chưa? | Filter, biến, grain, conversion, scaling rõ | HOLD evidence tiêu thụ |
| Kết quả phân quyền đâu? | Có phạm vi và evidence được phê duyệt | NOT EXECUTED, không suy từ filter |
| Baseline có đổi âm thầm không? | Phiên bản và cầu nối thay đổi được giữ | Dừng phán quyết đến khi rõ |
| Kết luận có vượt evidence không? | Tách thiết kế, số liệu và runtime | Viết lại kết luận đúng phạm vi |

## Checklist nghiệm thu

- [ ] Baseline B-DEC-2026-v1, Q_ACCEPT_V1 và phạm vi nguồn/đích có ID, snapshot và người chịu trách nhiệm; expected không lấy từ ứng viên.
- [ ] Phân hoạch fixture đạt 21=14 IN+6 ngoài phạm vi+1 NOT_VISIBLE; reason đầu tiên không bị đếm chồng.
- [ ] K đủ bảy chiều, kiểu chuỗi giữ item 001; r01/r04 khác company không bị gộp.
- [ ] Mỗi biên active/CompositeProvider giả lập có 14 khóa một occurrence; missing/extra/duplicate-key/payload-mismatch đều 0.
- [ ] Payload so đủ period, postingDate, currency, signedMinor và reversalOf; không chỉ so tập khóa hoặc tổng tiền.
- [ ] Bốn nhóm có count/sumMinor lần lượt VN10/VND 4/130000, VN20/VND 3/40000, VN10/USD 3/11000, VN20/USD 4/3500.
- [ ] Query có đúng bốn ô duy nhất theo Q_ACCEPT_V1; 14 fact không bị đòi bằng bốn ô và kết quả Query được so riêng.
- [ ] VND170000/USD14500 minor được giữ riêng; không cộng chéo currency, không áp scale USD lên VND hay coi minor là kiểu SAP đã xác minh.
- [ ] Ca mất zero, bỏ gốc/đảo, bù trừ trong/ngoài nhóm, thiếu+trùng và cutoff sai đều có kết quả lỗi mong đợi; 19 PASS được ghi là kiểm tra tổng hợp.
- [ ] r01 ở cận đầu và r11 bằng snapshot được nhận; r16 ở cận trên và r21 quan sát muộn không vào v1; v2 chỉ đổi khi có hồ sơ/cầu nối riêng.
- [ ] Schema/date validator nhỏ, phép chiếu 1:1 và giới hạn không mô phỏng SAP được nêu rõ; thiếu ngữ cảnh thì HOLD chứ không lấp giả evidence.
- [ ] Kết luận tách PASS_DESIGN_CHECK, SAP/quyền/hiệu năng NOT_EXECUTED và chữ ký PENDING; evidence thật chỉ chứa dữ liệu cần thiết, đúng đối tượng được phép xem.

## Tài liệu tham khảo

Các nguồn sau được dùng cho khái niệm sản phẩm. Dữ liệu, code, hợp đồng và số nghiệm thu trong bài là thiết kế học tập riêng, không phải cấu hình hoặc số chuẩn do SAP ban hành.

1. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1): semantic key và vai trò các bảng của Standard DataStore Object.
2. [SAP Learning: Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497): đọc thêm để phân biệt trạng thái active với các ảnh thay đổi trong ví dụ cập nhật của SAP.
3. [SAP Learning: Working with CompositeProviders](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-compositeproviders_ce27d3fa-a3bb-4c25-9f1f-743088d7627c): lớp tiêu thụ ảo và logic join/union.
4. [SAP Learning: Creating Simple Queries](https://learning.sap.com/courses/creating-queries-in-sap-bw-4hana/creating-simple-queries_c7050a49-817d-4b2e-943c-c4ab8636be4e): định nghĩa Query, filter/biến, key date và thiết lập hiển thị.
5. [SAP Learning: Configuring Properties of Key Figures](https://learning.sap.com/courses/creating-queries-in-sap-bw-4hana/configuring-properties-of-key-figures_b775dc45-49ca-47ab-b3e1-859334d90936): ngữ cảnh giá trị và hiển thị key figure.
6. [SAP Learning: Differentiating Between Standard and Analysis Authorizations](https://learning.sap.com/courses/implementing-authorizations-in-sap-bw-4hana/differentiating-between-standard-and-analysis-authorizations-in-sap-bw-4hana_ee967522-36d5-461e-a385-c4f15ddc3b25): tách quyền thao tác/đối tượng và quyền lát dữ liệu phân tích.

Khi áp dụng vào dự án, phải đối chiếu tài liệu của đúng release và cấu hình thực tế. Bài không cung cấp lệnh vận hành, không yêu cầu thực hiện các thao tác hệ thống được mô tả trong tài liệu nguồn. Thông điệp chốt: **khóa và payload chứng minh đúng dòng; số theo nhóm chứng minh đúng phân bổ; ngữ cảnh và phiên bản chứng minh đang so cùng một điều.** Chỉ khi giữ đủ cả ba mới có bộ số nghiệm thu đáng tin cho thiết kế kho.
