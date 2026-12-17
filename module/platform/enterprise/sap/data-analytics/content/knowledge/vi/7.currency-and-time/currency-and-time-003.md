# Kiểm tra số tiền trước và sau quy đổi trên chứng từ mẫu

> **Trọng tâm bài học:** kiểm chứng phép quy đổi bằng cách truy từ từng dòng chứng từ, vai trò số tiền và ngữ cảnh tỷ giá đến số báo cáo có thể tính lại. **Nguyên tắc cốt lõi:** chỉ nghiệm thu khi đúng cả tập khóa, số tiền từng dòng, đơn vị và trạng thái đầy đủ; một tổng EUR khớp không bù được dòng bị mất hoặc dòng lỗi bị che.

## Mục tiêu học tập

1. Phân biệt số tiền giao dịch, số đã ghi sổ bằng tiền công ty và số quy đổi cho báo cáo.
2. Lập hợp đồng đối chiếu có khóa dòng, phạm vi quyền, snapshot, nguồn amount và tham số tỷ giá.
3. Tính số kỳ vọng từng dòng và tổng sau làm tròn theo đúng chiều, hệ số và ngày quy đổi.
4. Chẩn đoán sai lệch do scale, dấu, mất hoặc nhân dòng và thay đổi đường quy đổi.
5. Thiết kế bằng chứng nghiệm thu và cổng chặn công bố khi thiếu tỷ giá hoặc thiếu dữ liệu.

## 1. Kiểm tra một phép quy đổi là kiểm tra điều gì?

Một báo cáo hiển thị “187,64 EUR” chưa chứng minh rằng số liệu đã quy đổi đúng. Con số đó có thể đến từ đúng tỷ giá nhưng sai cột tiền, đúng cột tiền nhưng sai ngày, hoặc đúng tổng trong khi đã mất một cặp chứng từ có tổng bằng không. Mục đích của bài này là xây dựng một hồ sơ đối chiếu mà người khác có thể đi từ từng dòng chứng từ đến kết quả báo cáo, tính lại được kết quả và nhận biết rõ những dòng chưa quy đổi được.

Phạm vi thực hành thuộc phân tích dữ liệu SAP: chọn số tiền đầu vào, ghi nhận ngữ cảnh tiền tệ, kiểm tra kết quả ở mức dòng rồi mới nghiệm thu tổng. Bài không hướng dẫn sửa chứng từ kế toán, thay đổi cấu hình tỷ giá trên hệ thống thật hay hạch toán chênh lệch đánh giá lại. Các bộ số dưới đây hoàn toàn giả lập, phục vụ kiểm thử; không phải tỷ giá thị trường hoặc quy tắc kế toán áp dụng cho một doanh nghiệp cụ thể.

Cần phân biệt ba câu hỏi:

| Câu hỏi | Số cần đối chiếu | Kết luận có thể đưa ra |
|---|---|---|
| Bản trích xuất có giữ đúng số đã ghi sổ không? | Cùng dòng, cùng trường tiền và mã tiền trong nguồn SAP | Tính toàn vẹn của dữ liệu trích xuất |
| Báo cáo đã quy đổi đúng theo hợp đồng không? | Số tiền đầu vào, bộ tỷ giá, ngày quy đổi, quy tắc làm tròn | Tính đúng của phép biến đổi báo cáo |
| Số báo cáo có phải bằng số tiền song song đã ghi sổ không? | Phải đối chiếu thêm đường quy đổi và chính sách của từng bên | Chỉ kết luận bằng nhau khi hai phép tính thực sự cùng ngữ nghĩa |

Không lấy việc “đổi ra cùng mã EUR” làm lý do bắt hai số bằng nhau. Một số có thể là giá trị đã ghi sổ theo thiết lập ledger, số kia là giá trị tính lại theo ngày chốt của báo cáo. Chênh lệch giữa chúng cần một cầu nối giải thích, không nhất thiết là lỗi dữ liệu.

Tài liệu SAP về Journal Entry Item Browser mô tả việc phân tích theo ledger, công ty và nhiều loại tiền [1]. Tuy nhiên, tên view tồn tại trong tài liệu không tự chứng minh rằng view hoặc mọi trường của nó được phép dùng theo đường tích hợp đang chọn. Khi áp dụng, nhóm triển khai vẫn phải xác nhận release, khả năng được hỗ trợ và quyền đọc của nguồn trên hệ thống cụ thể.

## 2. Chốt hợp đồng đối chiếu trước khi tính

### 2.1. Danh tính dòng và phạm vi số liệu

Một chứng từ có thể có nhiều dòng; cùng số chứng từ có thể xuất hiện ở công ty hoặc năm khác. Trong ví dụ, hạt dữ liệu là một dòng phát sinh doanh thu đã chuẩn hóa dấu. Khóa đầy đủ được giữ gồm:

```text
SourceSystem + Ledger + CompanyCode + FiscalYear
+ AccountingDocument + LedgerGLLineItem
```

`LineID` trong bảng thực hành chỉ là mã ngắn để đọc. Khi điều hướng hoặc đối chiếu thật, dùng đủ khóa nguồn đã xác minh, không dùng riêng `LineID` hay số chứng từ.

Bộ thử này chỉ chọn các dòng của một measure doanh thu thuần, không chọn mọi dòng của cả bút toán. Vì vậy tổng các dòng mẫu không cần bằng không như tổng nợ/có của một chứng từ hoàn chỉnh. Dấu đã được chuẩn hóa: doanh thu tăng là dương, giảm doanh thu là âm. Không nhân dấu thêm lần nữa theo chỉ báo nợ/có sau bước này.

### 2.2. Một phiếu đối chiếu đủ rõ

| Thuộc tính | Hợp đồng của bộ thử chính |
|---|---|
| Mã bộ thử | `FX_LINE_01` |
| Nguồn và phiên | `S4_DEMO`, snapshot `SRC_20261216_0900` |
| Ledger, công ty, năm | `0L`, `1000`, `2026` |
| Phạm vi ngày ghi sổ | Từ 01/12/2026 đến hết 15/12/2026; biểu diễn `[2026-12-01, 2026-12-16)` |
| Trạng thái | Chỉ các dòng đã ghi sổ, thuộc measure mẫu |
| Số tiền đầu vào | `SignedTransactionAmount`, theo đơn vị tiền có nghĩa nghiệp vụ |
| Mã tiền đầu vào | `TransactionCurrency` đi cùng từng dòng |
| Trường đối chiếu nguồn thứ hai | `BookedCompanyAmount`, mã tiền công ty VND, giữ nguyên số đã ghi sổ |
| Số tiền báo cáo | Tính từ tiền giao dịch trực tiếp sang EUR, không lấy tiền công ty làm đầu vào |
| Ngày quy đổi báo cáo | Cố định 15/12/2026 cho mọi dòng |
| Loại và phiên tỷ giá | Nhãn thử nghiệm `M`, snapshot `FX_20261215_V1`; không khẳng định M luôn là chính sách đúng cho mọi báo cáo |
| Làm tròn | Quy đổi từng dòng, làm tròn half-up tới 2 chữ số EUR; sau đó cộng các dòng đã làm tròn |
| Xử lý dòng lỗi | Không thay bằng 0, không tự dùng tỷ giá 1; chặn công bố tổng hoàn chỉnh |
| Phạm vi người dùng | Danh tính thử `U1000`, được xem đầy đủ đúng tập dòng của công ty 1000 |
| Bằng chứng tối thiểu | Khóa, số gốc/mã tiền, số công ty/mã tiền, ngày/phiên tỷ giá, số đích/mã tiền, trạng thái, tổng và số dòng |

Ngày ghi sổ xác định dòng thuộc kỳ nào. Ngày quy đổi trong báo cáo này xác định bộ tỷ giá dùng để tính lại. Hai ngày có chủ đích khác nhau; dùng ngày nào phải được nêu trước khi xem kết quả.

Không lấy một ô hiển thị rút gọn như “187,6” để đối chiếu số chính xác. Bằng chứng giữ số gốc và độ chính xác đầy đủ cần thiết, cùng với kiểu dữ liệu và cách diễn giải số thập phân của giao diện xuất dữ liệu.

### 2.3. Không nhầm giá trị nghiệp vụ với biểu diễn kỹ thuật

Các số trong bài là số đã chuẩn hóa theo đơn vị tiền: `10000 JPY` nghĩa là mười nghìn yên. Chúng không phải bản sao các byte thô của một trường `CURR` bất kỳ.

Trong SAP CDS, trường amount có liên hệ với trường mã tiền; cách diễn giải phải xét metadata và kiểu dữ liệu [2]. Khi kiểm tra một nguồn cụ thể, giữ một mẫu gồm giá trị trên ứng dụng nguồn, giá trị API/CDS trả về, metadata và giá trị sau nạp. Nếu đã được giao diện biểu diễn theo đơn vị nghiệp vụ thì không tự dịch dấu thập phân thêm lần nữa.

Một cách bắt lỗi sớm: chọn dòng có mã tiền với số chữ số thập phân khác EUR, rồi đối chiếu cả mã tiền lẫn số trên nguồn. Chỉ nhìn các dòng EUR có hai chữ số thập phân có thể không phát hiện lỗi scale.

## 3. Bộ chứng từ và tỷ giá giả lập

### 3.1. Dòng nguồn của bộ thử chính

Tất cả các dòng dưới đây thuộc snapshot, ledger, công ty và năm đã nêu ở mục 2. Ký hiệu số trong bảng dùng dấu chấm cho phần thập phân và không dùng dấu phân tách hàng nghìn để tránh nhập nhầm. `000001` là số dòng trong chứng từ, không phải chỉ số tự tăng của bảng đích.

| LineID | AccountingDocument | LedgerGLLineItem | PostingDate | SignedTransactionAmount | TransactionCurrency | BookedCompanyAmount VND | Ghi chú |
|---|---|---|---|---:|---|---:|---|
| D01 | 0090000101 | 000001 | 2026-12-01 | 100.00 | USD | 2500000 | Phát sinh tăng |
| D02 | 0090000102 | 000001 | 2026-12-01 | -20.00 | USD | -500000 | Giảm doanh thu |
| D03 | 0090000103 | 000001 | 2026-12-01 | 50.00 | EUR | 1500000 | Cùng mã với tiền báo cáo |
| D04 | 0090000104 | 000001 | 2026-12-01 | 10000 | JPY | 1700000 | Bắt lỗi tỷ lệ theo 100 đơn vị |
| D05 | 0090000105 | 000001 | 2026-12-01 | 0.03 | USD | 750 | Bắt lỗi thứ tự làm tròn |
| D06 | 0090000106 | 000001 | 2026-12-01 | 0.03 | USD | 750 | Chứng từ hợp lệ khác D05 |
| D07 | 0090000107 | 000001 | 2026-12-15 | 260000 | VND | 260000 | Tiền giao dịch trùng tiền công ty |
| D08 | 0090000108 | 000001 | 2026-12-15 | 40.00 | USD | 1040000 | Dòng gốc trong cặp đảo |
| D09 | 0090000109 | 000001 | 2026-12-15 | -40.00 | USD | -1040000 | Dòng đảo D08, vẫn giữ để truy vết |
| D10 | 0090000110 | 000001 | 2026-12-15 | 0.00 | USD | 0 | Dòng 0 hợp lệ của nguồn thử |

Bài dùng D08/D09 như một cặp có dấu đối nhau trong cùng phạm vi. Không từ đây suy ra mọi nghiệp vụ đảo trong SAP luôn có cùng tỷ giá hoặc cùng ngày. Việc có giữ dòng đảo trong một measure khác hay không phải theo hợp đồng measure đó.

D05/D06 bằng nhau về số tiền nhưng là hai khóa khác nhau. Không dùng `DISTINCT amount` để loại một dòng vì nghĩ đó là dữ liệu trùng.

### 3.2. Kiểm tra nguyên vẹn trước khi quy đổi

| Kiểm soát đầu vào | Kết quả bắt buộc |
|---|---|
| Số dòng và số khóa duy nhất | 10 và 10 |
| Số dòng dương / âm / bằng 0 | 7 / 2 / 1 |
| Tổng tiền giao dịch USD | 80.06 USD |
| Tổng tiền giao dịch EUR | 50.00 EUR |
| Tổng tiền giao dịch JPY | 10000 JPY |
| Tổng tiền giao dịch VND | 260000 VND |
| Tổng tiền công ty đã ghi sổ | 5461500 VND |
| Tổng dương / tổng âm tiền công ty | 7001500 VND / -1540000 VND |
| Tập khóa | Chính xác D01–D10 với đầy đủ các thành phần khóa |

Không có “tổng tiền giao dịch chung” bằng cách cộng 80.06, 50, 10000 và 260000. Đây là bốn tổng ở bốn đơn vị khác nhau. Tổng tiền công ty ở trên có thể cộng vì mọi dòng trong đúng tập thử cùng có mã VND; điều đó không cho phép gắn nhãn EUR cho tổng ấy.

### 3.3. Bảng tỷ giá để tự tính

Các quan hệ sau là dữ kiện của bộ thử, không phải bản xuất nguyên dạng bảng tỷ giá SAP. Mỗi quan hệ được viết đủ đơn vị để tránh nhầm chiều.

| FXRecord | Ngày hiệu lực trong fixture | Quan hệ có nghĩa nghiệp vụ | Hệ số EUR trên một đơn vị nguồn |
|---|---|---|---:|
| F01 | `[2026-12-01, 2026-12-15)` | 1 USD = 0.80 EUR | 0.80 |
| F02 | `[2026-12-15, 2027-01-01)` | 1 USD = 0.82 EUR | 0.82 |
| F03 | `[2026-12-01, 2026-12-15)` | 100 JPY = 0.60 EUR | 0.0060 |
| F04 | `[2026-12-15, 2027-01-01)` | 100 JPY = 0.62 EUR | 0.0062 |
| F05 | `[2026-12-01, 2026-12-15)` | 25000 VND = 1 EUR | 1 / 25000 |
| F06 | `[2026-12-15, 2027-01-01)` | 26000 VND = 1 EUR | 1 / 26000 |
| ID | Toàn kỳ thử | 1 EUR = 1 EUR | 1 |

Các record thuộc cùng nhãn loại tỷ giá `M` và phiên `FX_20261215_V1`. Với ngày quy đổi báo cáo cố định 15/12/2026, D01/D02/D05/D06/D08/D09/D10 dùng F02; D04 dùng F04; D07 dùng F06; D03 dùng nhánh cùng mã tiền ID. Không dùng F01 cho D01 chỉ vì ngày ghi sổ của dòng là 01/12.

Ví dụ kiểm tra chiều bằng đơn vị:

```text
10000 JPY × (0.62 EUR / 100 JPY) = 62 EUR
260000 VND × (1 EUR / 26000 VND) = 10 EUR
```

Trong SAP, trực tiếp/gián tiếp là cách báo giá, không phải dấu tăng/giảm của số tiền chứng từ [3]. Các tỷ lệ chuyển đổi cũng là một phần cấu hình theo cặp tiền và loại tỷ giá [4]. Bởi vậy khi lấy dữ liệu kỹ thuật, cần chuyển nó thành quan hệ rõ đơn vị để kiểm chứng; không mặc định “lấy amount nhân một cột rate” sẽ đúng ở mọi trường hợp.

## 4. Tính kết quả kỳ vọng ở mức dòng

### 4.1. Công thức kiểm chứng của bài

Đối với **giá trị đã chuẩn hóa và quan hệ tỷ giá của fixture**, quy tắc tính là:

```text
UnroundedEUR = SignedTransactionAmount × EUR_per_source_unit
ExpectedEUR  = ROUND_HALF_UP(UnroundedEUR, 2)
DeltaEUR     = ActualReportEUR - ExpectedEUR
```

`ROUND_HALF_UP` là quy ước toán học được chọn riêng cho bộ thử, bao gồm số âm: điểm giữa được làm tròn ra xa 0. Không lấy công thức này thay thế toàn bộ cơ chế tiền tệ của SAP. Khi so một chức năng sản phẩm thật, phải ghi rõ lựa chọn tham số và quy tắc tại engine đó trước khi thiết lập số kỳ vọng.

### 4.2. Kết quả đầy đủ của bộ thử chính

| LineID | Phép tính trước làm tròn | UnroundedEUR | ExpectedEUR | Mã tiền đích |
|---|---|---:|---:|---|
| D01 | `100.00 × 0.82` | 82.0000 | 82.00 | EUR |
| D02 | `-20.00 × 0.82` | -16.4000 | -16.40 | EUR |
| D03 | `50.00 × 1` | 50.0000 | 50.00 | EUR |
| D04 | `10000 × 0.62 / 100` | 62.0000 | 62.00 | EUR |
| D05 | `0.03 × 0.82` | 0.0246 | 0.02 | EUR |
| D06 | `0.03 × 0.82` | 0.0246 | 0.02 | EUR |
| D07 | `260000 / 26000` | 10.0000 | 10.00 | EUR |
| D08 | `40.00 × 0.82` | 32.8000 | 32.80 | EUR |
| D09 | `-40.00 × 0.82` | -32.8000 | -32.80 | EUR |
| D10 | `0.00 × 0.82` | 0.0000 | 0.00 | EUR |

Tổng báo cáo đạt hợp đồng:

```text
SUM(ExpectedEUR)
= 82.00 - 16.40 + 50.00 + 62.00 + 0.02 + 0.02
  + 10.00 + 32.80 - 32.80 + 0.00
= 187.64 EUR
```

Giữ thêm các kiểm soát: 10 dòng, 10 khóa, 10 kết quả hợp lệ; tổng dương `236.84 EUR`, tổng âm `-49.20 EUR`, một dòng bằng 0. Như vậy phép đối chiếu không chỉ dựa vào tổng có dấu.

### 4.3. Vì sao cộng rồi làm tròn cho số khác?

Tổng số chưa làm tròn là `187.6492 EUR`. Nếu cộng số này rồi mới làm tròn, kết quả là `187.65 EUR`. Đây là phép tính khác thứ tự với `187.64 EUR` đã chốt ở hợp đồng.

Riêng D05/D06:

```text
Theo từng dòng: ROUND(0.0246, 2) + ROUND(0.0246, 2) = 0.04
Theo tổng:      ROUND(0.0246 + 0.0246, 2)            = 0.05
```

Không đặt một dung sai lớn để cả hai cách đều PASS. Trong fixture có số kỳ vọng chính xác tới cent nên yêu cầu `DeltaEUR = 0.00` sau khi cùng thực hiện quy tắc đã thỏa thuận. Nếu sản phẩm đích có hành vi tổng hợp khác và doanh nghiệp chấp nhận, cần thay đổi hợp đồng một cách có phiên bản và giải thích sự khác biệt. Không sửa số kỳ vọng lặng lẽ sau khi thấy số thực tế.

### 4.4. So sánh ngược chỉ là tín hiệu phụ

Không yêu cầu đổi `0.02 EUR` ngược theo `0.82` rồi phải thu lại đúng `0.03 USD`; làm tròn đã làm mất thông tin. Phép kiểm chứng chính đi từ dữ liệu nguồn và tham số đã chốt đến kết quả đích. Việc đổi ngược có thể hỗ trợ phát hiện sai bậc độ lớn nhưng không thay thế đối chiếu đầu vào, tỷ giá và số kỳ vọng.

## 5. Thực hiện đối chiếu trên luồng dữ liệu SAP

### 5.1. Thứ tự thao tác kiểm chứng

```mermaid
flowchart TD
    A["Chốt measure và phạm vi"] --> B["Đọc dòng nguồn cùng quyền"]
    B --> C["Giữ khóa số tiền mã tiền và snapshot"]
    C --> D["Kiểm tra scale dấu và đầy đủ"]
    D --> E["Tra ngữ cảnh tỷ giá đã chốt"]
    E --> F["Tính kỳ vọng từng dòng"]
    F --> G["So dòng và tập khóa với báo cáo"]
    G --> H{"Có dòng lỗi hoặc lệch không"}
    H -->|Có| I["Chặn nghiệm thu và lưu bằng chứng"]
    H -->|Không| J["Đối chiếu tổng và ký kết quả"]
```

1. Mở nguồn kiểm chứng bằng danh tính được phép đọc phạm vi thử. Ghi lại ledger, công ty, năm, bộ lọc, thời điểm dữ liệu và trường tiền đang hiển thị.
2. Chọn đúng dòng theo đầy đủ khóa, không tìm chỉ theo một giá trị tiền. Đối chiếu số gốc và mã tiền giữa ứng dụng/API nguồn với dữ liệu đã trích xuất.
3. Kiểm tra không mất dòng âm, dòng bằng 0 hoặc dòng đảo thuộc measure. Giữ số lượng và tập khóa trước mọi phép join bổ sung thuộc tính.
4. Cố định tiền đích, ngày quy đổi, loại tỷ giá và phiên dữ liệu tỷ giá. Kiểm tra một ngày tham chiếu không bị giao diện tự thay khi đổi trang hoặc xuất file.
5. Lấy kết quả báo cáo ở cùng hạt hoặc một hạt có thể giải thích được. Nếu công cụ chỉ cung cấp tổng, chưa thể nghiệm thu yêu cầu truy vết từng dòng; phải bổ sung bằng chứng chi tiết phù hợp hoặc ghi hạn chế.
6. So từng dòng theo khóa. Phân loại riêng: thiếu dòng, thừa dòng, nhân dòng, sai amount, sai currency, lỗi quy đổi.
7. Chỉ tính tổng sau khi hoàn tất cổng chất lượng. Lưu bảng chênh lệch và thông tin lần chạy, không chỉ một ảnh màn hình tổng tiền.

Nếu báo cáo ở Datasphere, BW/4HANA hoặc SAC sử dụng dữ liệu qua nhiều lớp, xác định lớp nào thực sự quy đổi. Một trường đã là EUR ở lớp trước không được đổi lại như USD ở lớp sau. Sơ đồ kỹ thuật cần đánh dấu rõ ranh giới `raw → normalized → converted → aggregated`; không chỉ đánh dấu tên hệ thống.

### 5.2. Các cột nên có trong bảng kiểm chứng

Đây là schema kiểm thử do bài thiết kế, không phải tên bắt buộc của CDS view SAP.

```text
RunID, SourceSnapshotID, RateSnapshotID,
SourceSystem, Ledger, CompanyCode, FiscalYear,
AccountingDocument, LedgerGLLineItem,
SignedTransactionAmount, TransactionCurrency,
BookedCompanyAmount, CompanyCurrency,
ConversionSourceRole, TargetCurrency, ConversionDate, RateType,
FXRecordID, NormalizedRate, ConversionStatus,
ExpectedEUR, ActualReportEUR, DeltaEUR
```

`ConversionSourceRole` trong lần chạy chính là `TRANSACTION`. Nó giúp phát hiện trường hợp cùng target EUR nhưng một bên dùng số VND đã ghi sổ làm đầu vào. Với nhánh EUR→EUR, ghi `IDENTITY` rõ ràng; không giả rằng đã tìm được một tỷ giá thị trường.

Trong một lần chạy có lỗi, giữ amount gốc và trạng thái lỗi để xử lý. Việc có lưu trường amount đã quy đổi là null hay dừng toàn bộ truy vấn phụ thuộc thiết kế được chọn; nhưng không được công bố các dòng lỗi như số EUR hợp lệ.

### 5.3. Khi sử dụng hàm tiền tệ của CDS

SAP cung cấp `CURRENCY_CONVERSION` với đầu vào số tiền, tiền nguồn/đích, ngày và các tùy chọn liên quan [5]. Tài liệu cũng nêu các khác biệt về xử lý thập phân, làm tròn và hành vi lỗi. Do đó không sao chép bộ tham số của một ví dụ rồi coi là phù hợp mọi kiểu nguồn.

Bảng rà soát sau là các câu hỏi phải trả lời cho triển khai của chính nhóm:

| Thành phần cần xác minh | Bằng chứng cần lấy |
|---|---|
| Amount đầu vào | Giá trị nghiệp vụ so với kiểu kỹ thuật, số chữ số thập phân, cột nguồn đúng vai trò |
| Currency nguồn | Trường gắn với amount, không dùng một hằng USD cho dòng JPY |
| Currency đích | Tham số và mã tiền thực tế trả về, không chỉ tiêu đề báo cáo |
| Ngày, loại tỷ giá | Giá trị hiệu lực trong lần chạy, không chỉ default trên màn hình |
| Shift và làm tròn | Đối chiếu metadata nguồn, kiểu kết quả, tham số được hỗ trợ ở release đang dùng |
| Hành vi lỗi | Thử thiếu tỷ giá và quan sát rõ lỗi/null/giữ số gốc theo lựa chọn |
| Quyền và tập dòng | So cùng danh tính/phạm vi; không nới quyền chỉ để tổng hai bên bằng nhau |

Một lỗi nguy hiểm là giữ nguyên số gốc khi quy đổi không thành công nhưng vẫn gắn currency EUR. Nếu lựa chọn cơ chế giữ số chưa đổi, phải có thiết kế phân biệt rõ đơn vị thật và trạng thái; trong hợp đồng của bài này, dòng như vậy không được tính vào tổng hoàn chỉnh. Tương tự, null ở lớp dữ liệu có thể được giao diện hiển thị như rỗng hoặc 0; cần kiểm tra trạng thái gốc chứ không suy từ hình thức hiển thị.

Không có thao tác thay đổi dữ liệu SAP thật trong bài. Người học chỉ kiểm tra cấu hình và kết quả đọc đã được cho phép; đề xuất sửa nguồn tỷ giá hoặc logic phải được đưa qua quy trình thay đổi của nhóm có thẩm quyền.

## 6. Hai kết quả EUR khác nhau có thể cùng đúng theo hai hợp đồng

Giữ nguyên bộ chứng từ, nhưng lập **một phép so sánh độc lập**: lấy `BookedCompanyAmount VND` quy đổi sang EUR theo F06, làm tròn từng dòng. Đây là measure khác, không thay thế âm thầm cho measure chính.

| LineID | EUR từ tiền giao dịch, hợp đồng chính | EUR từ VND đã ghi sổ | Cầu nối: từ VND trừ từ tiền giao dịch |
|---|---:|---:|---:|
| D01 | 82.00 | 96.15 | 14.15 |
| D02 | -16.40 | -19.23 | -2.83 |
| D03 | 50.00 | 57.69 | 7.69 |
| D04 | 62.00 | 65.38 | 3.38 |
| D05 | 0.02 | 0.03 | 0.01 |
| D06 | 0.02 | 0.03 | 0.01 |
| D07 | 10.00 | 10.00 | 0.00 |
| D08 | 32.80 | 40.00 | 7.20 |
| D09 | -32.80 | -40.00 | -7.20 |
| D10 | 0.00 | 0.00 | 0.00 |
| **Tổng** | **187.64** | **210.05** | **22.41** |

Ví dụ D01: `2500000 / 26000 = 96.153846…`, làm tròn thành `96.15 EUR`, không phải `82.00 EUR`. Tiền VND của D01 là số đã ghi sổ ở thời điểm trước; nó không được suy lại bằng tỷ giá báo cáo 15/12.

Một lý do SAP thực tế có thể xuất hiện đường quy đổi qua tiền công ty được minh họa trong phần xem trước KBA 3521168 [6]. KBA này không chứng minh cấu hình của hệ thống bạn giống ví dụ trong bài. Điều cần mang sang hồ sơ kiểm chứng là câu hỏi: **currency type nguồn và đường đi thực tế là gì?**

Bốn quyết định thiết kế của ví dụ:

- **Giữ cả hai số gốc.** Số giao dịch dùng để tính báo cáo chính; số VND đã ghi sổ dùng để chứng minh bản trích xuất không làm biến đổi nguồn. Bỏ một trong hai sẽ mất khả năng giải thích đường quy đổi.
- **Chốt một đường quy đổi cho một measure.** Không dùng USD trực tiếp cho vài dòng, VND cho dòng khác chỉ vì cách đó dễ lấy dữ liệu. Sự pha trộn có thể tạo tổng không có ý nghĩa nhất quán.
- **Tách measure và nhãn.** Nếu cần cả hai cách nhìn, đặt tên rõ “EUR từ tiền giao dịch, ngày chốt” và “EUR từ tiền công ty đã ghi sổ, ngày chốt”, cùng thông tin tham số.
- **Làm cầu nối ở mức dòng.** Chênh `22.41 EUR` được giải thích bởi bảng trên. Cặp D08/D09 triệt tiêu nhau trong tổng cầu nối, nhưng từng dòng vẫn cần bảo toàn để truy vết.

Không cộng `187.64` và `210.05`. Chúng là hai phép nhìn cùng tập nghiệp vụ, không phải hai khoản doanh thu độc lập.

## 7. Chạy các ca sai lệch có chủ đích

Mỗi ca dưới đây bắt đầu lại từ bộ thử chính, chỉ thay đổi đúng điều kiện nêu trong ca. Không cộng dồn các ca vào nhau.

| Ca | Thay đổi độc lập | Kết quả quan sát/kỳ vọng | Quyết định |
|---|---|---|---|
| T01 | Không đổi dữ liệu hay hợp đồng | 10 khóa, 10 dòng hợp lệ, 187.64 EUR | PASS khi từng dòng cũng khớp |
| T02 | D01 dùng F01 thay F02 | D01 thành 80.00; tổng 185.64 EUR | FAIL ngày quy đổi hiệu lực |
| T03 | D04 quên tỷ lệ 100 JPY | D04 thành 6200.00; tổng 6325.64 EUR | FAIL đơn vị/tỷ lệ |
| T04 | Cộng số chưa làm tròn rồi mới làm tròn | Tổng 187.65 EUR | FAIL so với hợp đồng làm tròn từng dòng |
| T05 | Loại D08 và D09 | Tổng vẫn 187.64 nhưng còn 8 khóa | FAIL đầy đủ, không phải PASS theo tổng |
| T06 | Nhân đôi D03 do join text hai ngôn ngữ | 11 bản ghi, D03 lặp; tổng 237.64 EUR | FAIL cardinality trước tổng hợp |
| T07 | Thêm Q01: 10.00 CHF, không có tỷ giá CHF→EUR trong phiên thử | 11 dòng nguồn, 10 hợp lệ và 1 lỗi; phần hợp lệ 187.64 | Không công bố như tổng đầy đủ |
| T08 | Thay toàn bộ measure bằng quy đổi từ VND đã ghi sổ | 210.05 EUR, cùng 10 khóa | FAIL nếu vẫn mang nhãn hợp đồng chính; có thể là measure riêng |
| T09 | D04 bị đọc thành 100 JPY thay vì 10000 JPY | D04 thành 0.62; tổng 126.26 EUR | FAIL scale ở đầu vào |
| T10 | Bỏ D05 vì amount bằng D06 | Còn 9 khóa; tổng 187.62 EUR | FAIL khử trùng sai hạt |
| T11 | Đảo dấu D02 lần nữa | D02 thành +16.40; tổng 220.44 EUR | FAIL chuẩn hóa dấu |
| T12 | Thử truy cập công ty 2000 bằng U1000 | Không trả dòng ngoài phạm vi; không suy số bị ẩn | PASS bảo mật nếu nguồn thực hiện đúng quyền |

### 7.1. Ngoại lệ thiếu tỷ giá không được che bởi phép SUM

Q01 trong T07 là một dòng mới, khóa khác hoàn toàn D01–D10, thuộc cùng measure/phạm vi ngày, có `10.00 CHF`, amount công ty giả lập `290000 VND`. Chưa có quan hệ CHF→EUR được phép dùng trong `FX_20261215_V1`. Không tự lấy `290000 / 26000` để lấp chỗ trống, vì đó là đổi đường quy đổi của measure.

Nếu engine trả null cho amount quy đổi của Q01, tổng các giá trị khác vẫn có thể hiện `187.64`. Một hồ sơ tốt phải cho biết:

```text
SourceRowCount       = 11
ConvertedOKRowCount  = 10
ConversionErrorCount = 1
ValidSubtotalEUR     = 187.64
PublishCompleteTotal = NO
ErrorKeys            = [Q01]
Reason               = MISSING_RATE_IN_APPROVED_SNAPSHOT
```

Nếu engine được cấu hình dừng khi lỗi thì không có kết quả tổng; đây cũng là một hành vi có thể dự kiến. Dù theo cách nào, không kết luận rằng tổng hoàn chỉnh bằng `187.64 EUR`.

Chỉ chạy lại khi nhóm có thẩm quyền cung cấp bộ tỷ giá hợp lệ hoặc phê duyệt hợp đồng khác. Phiên tỷ giá mới tạo một lần chạy mới; giữ kết quả cũ và mã lỗi để giải thích thay đổi, không ghi đè dấu vết. Không giả định có tỷ giá mới là tự động đúng: cần kiểm tra ngày, loại, chiều, hệ số và nguồn amount như mọi dòng khác.

### 7.2. Quyền và độ mới dữ liệu phải được đối chiếu riêng

U1000 có thể chỉ thấy công ty 1000 trong báo cáo nhưng người đối chiếu lại mở nguồn bằng tài khoản có thêm công ty khác. Hai tổng khi đó không cùng phạm vi. Cách xử lý là tái lập cùng điều kiện được phép, hoặc tách bảng đối chiếu theo phạm vi đã được ủy quyền, không cấp quyền thêm chỉ để “khớp số”.

Tương tự, nếu báo cáo dùng snapshot `SRC_20261216_0900` còn nguồn đang được xem ở 10:00 sau một chứng từ mới, cần đối chiếu mốc dữ liệu hoặc lập cầu nối dòng mới. Không dùng tỷ giá mới để chữa chênh lệch do thiếu dòng, và không dùng bộ lọc loại dòng mới để che việc báo cáo đã quá hạn cập nhật.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng tiếp theo | Hành động phù hợp |
|---|---|---|---|
| Dòng gốc đã lệch số hoặc mã tiền | Mapping, parse số, scale, trường amount sai | So nguồn → bản trích → bản chuẩn hóa cùng khóa | Sửa đoạn làm sai đầu vào rồi kiểm tra lại |
| Một dòng EUR→EUR bị đổi số | Quy đổi lặp, dùng nhầm source currency hoặc nguồn amount | Vai trò amount, metadata, tuyến xử lý | Bảo toàn nhánh cùng mã theo hợp đồng |
| JPY lệch 100 lần | Hệ số theo 100 đơn vị hoặc shift sai | Quan hệ tỷ giá rõ đơn vị, giá trị nghiệp vụ gốc | Nếu D04 đúng 10000 JPY nhưng bỏ hệ số, dùng F04 là 0.62/100 EUR mỗi JPY để được 62.00; nếu số gốc đã sai thì sửa bước đọc scale, không chia cứng mọi JPY |
| Chỉ dòng ở một thời điểm lệch | Ngày quy đổi/validity hoặc phiên tỷ giá khác | Ngày hiệu lực, record ID, run ID | Tái lập đúng tham số và phiên |
| Tổng khớp nhưng số dòng khác | Cặp âm/dương bị mất hoặc trùng triệt tiêu | Tập khóa, tổng dương/âm, kiểm tra duplicate | Khôi phục khóa bị mất hoặc sửa join nhân dòng theo bằng chứng; chạy lại phải đủ D01–D10 duy nhất và khớp từng dòng, không chỉ delta tổng bằng 0 |
| Lệch một cent | Thứ tự làm tròn, precision hoặc phép tổng hợp | Số chưa làm tròn, số từng dòng và quy tắc | Nếu đã xác minh làm tròn sau SUM, đưa rounding về từng dòng theo hợp đồng rồi cộng để ra 187.64; nếu lệch ở kiểu số thì sửa precision, không tăng dung sai tùy tiện |
| Tổng không đổi sau khi thêm dòng CHF | SUM bỏ null hoặc loại dòng lỗi | Count nguồn/đích/lỗi và khóa Q01 | Chặn công bố; không thay lỗi bằng 0 |
| Cùng mã EUR nhưng lệch nhiều | Một bên lấy tiền công ty, bên kia tiền giao dịch | Vai trò đầu vào và bảng cầu nối | Tách measure hoặc sửa nhãn/đường tính sai |

Thứ tự này ưu tiên kiểm tra tính toàn vẹn và ngữ nghĩa trước khi kết luận “SAP tính tỷ giá sai”. Tỷ giá chỉ là một mắt xích. Không thao tác sửa bảng cấu hình trong khi chưa xác định đoạn nào tạo chênh lệch.

## 8. Ví dụ hoàn chỉnh: hồ sơ nghiệm thu từ chứng từ tới báo cáo

Người phụ trách báo cáo nhận yêu cầu chứng minh con số EUR của công ty 1000 tới ngày ghi sổ 15/12/2026. Đầu vào là hợp đồng `FX_LINE_01`, mười dòng D01–D10 và phiên tỷ giá ở mục 2–3; đầu ra bàn giao gồm bảng kỳ vọng ở mục 4, bảng cầu nối độc lập ở mục 6, ma trận ca ở mục 7 và biên bản lần chạy dưới đây. Không gộp Q01 vào bộ cơ sở hoặc cộng kết quả các ca sai lệch với nhau.

Ba lựa chọn thiết kế nối các phần thành một hồ sơ có thể nghiệm thu:

- **Khóa phiên nguồn và phiên tỷ giá trước khi so sánh.** Nhờ đó số mới do dòng đến muộn không bị chẩn đoán nhầm là sai tỷ giá, và người nhận có thể tái lập đúng bộ đầu vào.
- **Duyệt từng khóa trước tổng có dấu.** D08/D09 có thể cùng biến mất mà tổng vẫn đúng; đối chiếu count, tập khóa và tổng dương/âm mới phát hiện được mất bằng chứng.
- **Tách điều kiện đầy đủ khỏi giá trị phần hợp lệ.** Một tổng do bỏ qua null không chứng minh đã quy đổi hết nguồn; cổng đếm lỗi phải chặn công bố trước khi ký kết quả.

| Bước nghiệm thu | Given — điều kiện | When — thao tác | Then — kết quả bắt buộc |
|---|---|---|---|
| 1. Giữ đúng nguồn | U1000 và snapshot đã chốt | Đọc và đối chiếu D01–D10 bằng đầy đủ khóa | 10 dòng, 10 khóa; tổng tiền công ty 5461500 VND; các tổng tiền giao dịch tách theo mã |
| 2. Tái lập phép tính | Đường TRANSACTION→EUR, ngày 15/12, phiên V1 | Áp F02/F04/F06/ID và làm tròn từng dòng | Mười kết quả đúng mục 4; tổng 187.64, dương 236.84, âm -49.20 EUR |
| 3. Đối chiếu báo cáo | Cùng hạt, quyền và snapshot | So từng khóa, số tiền và mã tiền rồi mới so tổng | Không thiếu/thừa/nhân khóa, không lệch dòng, không lỗi quy đổi; mới đủ điều kiện PASS |
| 4. Giải thích số EUR khác | Một measure riêng dùng VND đã ghi sổ | Đối chiếu bảng cầu nối, không thay đầu vào measure chính | 210.05 - 187.64 = 22.41 EUR, truy vết được từng dòng; không cộng hai measure |
| 5. Thử nhánh ngoại lệ | Chỉ ca T07 thêm Q01 thiếu tỷ giá | Đọc count nguồn, count quy đổi và trạng thái lỗi | 11 nguồn, 10 hợp lệ, 1 lỗi; 187.64 chỉ là phần hợp lệ, không có tổng hoàn chỉnh để ký |

Ca ngoại lệ đạt khi hệ thống chặn công bố và trả đủ bằng chứng đúng quyền, không phải khi ép mọi dòng thành số. Nếu runtime SAP trả lỗi dừng truy vấn theo cấu hình thì ghi nhận hành vi ấy, không điền giả một tổng. Khi tỷ giá được sửa theo quy trình, tạo run mới và kiểm chứng lại; không tự đổi Q01 sang đường VND.

Một biên bản chỉ ghi “PASS, tổng EUR khớp” không đủ. Hồ sơ của lần chạy chính có thể được tổ chức như sau:

```text
RunID: FX_LINE_01_RUN01
BusinessMeasure: doanh thu thuần có dấu của bộ thử
SourceSnapshot: SRC_20261216_0900
RateSnapshot: FX_20261215_V1
Scope: S4_DEMO / 0L / 1000 / 2026 / POSTED
PostingDateRange: [2026-12-01, 2026-12-16)
ConversionSourceRole: TRANSACTION
TargetCurrency: EUR
ConversionDate: 2026-12-15
RateType: M (nhãn của fixture)
Rounding: half-up, 2 decimals, per line then sum
SourceRows / UniqueKeys: 10 / 10
OutputRows / UniqueKeys: 10 / 10
ConversionErrors: 0
InputCompanyAmountControl: 5461500 VND
OutputPositive / OutputNegative: 236.84 / -49.20 EUR
ExpectedTotal / ActualTotal: 187.64 / 187.64 EUR
MissingKeys / UnexpectedKeys / RowAmountMismatches: 0 / 0 / 0
Decision: PASS cho fixture và hợp đồng nêu trên
RuntimeSAPExecution: chưa được chứng minh bằng bài tính giả lập
```

Điểm cuối quan trọng: tính toán trong bài chứng minh sự nhất quán của fixture và cách thiết kế kiểm thử, không chứng minh một tenant SAP cụ thể đã thực thi thành công. Khi thực hành trên môi trường thật, người chạy bổ sung bằng chứng truy vấn, phiên bản ứng dụng/nguồn, quan sát thực tế và thời điểm chạy. Không ghi PASS runtime nếu chỉ có bảng kỳ vọng.

Bằng chứng chi tiết chứa số chứng từ hoặc dữ liệu nhạy cảm phải được giữ trong nơi đúng quyền. Người nhận báo cáo chỉ cần xem phần dữ liệu họ được phép xem; không gửi toàn bộ bản trích xuất rộng hơn phạm vi cần thiết để giải thích một chênh lệch.

## Bài thực hành

### Bài 1. Tái lập tổng từ từng dòng

Dùng D01–D10 và F02/F04/F06/ID. Lập bảng kết quả có khóa, amount nguồn, currency nguồn, quan hệ tỷ giá, amount chưa làm tròn và amount EUR sau làm tròn. Trả lời:

1. Tổng báo cáo theo hợp đồng là bao nhiêu?
2. Có bao nhiêu dòng dương, âm và bằng 0 ở đầu ra?
3. Những kiểm soát nào phát hiện việc bỏ D08/D09 dù tổng không đổi?

### Bài 2. Một cent có phải được bỏ qua?

Một báo cáo trả đủ 10 khóa, các giá trị chưa làm tròn đúng, nhưng tổng hiển thị `187.65 EUR`. Người phát triển đề nghị đặt dung sai `0.05 EUR` để nghiệm thu. Hãy xác định phép tính có thể đã dùng, đưa ra quyết định theo hợp đồng hiện tại và nêu bằng chứng cần lấy để tránh kết luận dựa trên phỏng đoán.

### Bài 3. Chẩn đoán độc lập hai lỗi

Không cộng dồn hai ca:

- Ca A: chỉ D04 thành `6200.00 EUR`, các dòng khác đúng.
- Ca B: chỉ D02 thành `+16.40 EUR`, các dòng khác đúng.

Tính tổng của từng ca. Với mỗi ca, nêu ít nhất hai trường hoặc bước xử lý cần kiểm tra và một tiêu chí chạy lại.

### Bài 4. Cùng EUR, khác nguồn amount

Một nhóm gửi tổng `210.05 EUR` với đủ 10 khóa D01–D10. Họ lấy tiền VND đã ghi sổ chia `26000`, làm tròn từng dòng. Nhóm khác gửi `187.64 EUR` theo hợp đồng chính.

1. Tính chênh lệch có dấu theo quy ước “từ VND trừ từ tiền giao dịch”.
2. Vì sao không được khẳng định ngay một nhóm tính sai số học?
3. Nếu chỉ tiêu yêu cầu tính từ tiền giao dịch, nhóm thứ nhất phải thay đổi điều gì trước khi được nghiệm thu?
4. Vì sao không lấy `5461500 / 26000`, làm tròn một lần, làm số chuẩn cho phương pháp từ VND theo từng dòng?

### Bài 5. Dòng lỗi ẩn sau một tổng đẹp

Bổ sung duy nhất Q01 như T07. Công cụ hiển thị tổng `187.64 EUR`, count dòng nguồn là 11 nhưng count amount đích không null là 10. Hãy viết kết quả kiểm tra, quyết định công bố và ba thông tin cần gửi cho người xử lý tỷ giá. Không đề xuất cấp thêm quyền, sửa chứng từ hay tự thay tỷ giá bằng 1.

## Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Mở sau khi đã tự làm bài thực hành</summary>

**Bài 1.** Kết quả từng dòng nằm ở mục 4, tổng `187.64 EUR`, 7 dòng dương, 2 dòng âm và 1 dòng 0. Tập khóa D01–D10, count 10, tổng dương/âm và đối chiếu từng khóa phát hiện việc bỏ cặp D08/D09. Nếu bỏ cả hai, còn 8 khóa, tổng dương còn `204.04 EUR` và tổng âm `-16.40 EUR`; tổng có dấu vẫn `187.64`.

**Bài 2.** `ROUND(SUM(UnroundedEUR), 2)` cho `187.65`; hợp đồng hiện tại yêu cầu `SUM(ROUND(UnroundedEUR, 2)) = 187.64`. Chưa chấp nhận tăng dung sai để bỏ qua. Lấy biểu thức measure thực tế, vị trí rounding trong luồng, số đích từng dòng và định dạng hiển thị. Nếu đúng là khác phương pháp, sửa theo hợp đồng hoặc xin phê duyệt hợp đồng mới có phiên bản, không sửa kỳ vọng âm thầm.

**Bài 3.** Ca A tổng `6325.64 EUR`, do `187.64 - 62 + 6200`. Kiểm tra quan hệ 100 JPY, hệ số đã chuẩn hóa và phép join tỷ giá; cũng đối chiếu số gốc để không bỏ sót lỗi đầu vào. Chạy lại phải cho D04 `62.00`, đủ khóa và tổng `187.64`. Ca B tổng `220.44 EUR`, do `187.64 + 32.80`. Kiểm tra dấu amount nguồn và bước chuyển nợ/có sang dấu measure; không được đảo dấu hai lần. Chạy lại D02 `-16.40` và tổng âm `-49.20`.

**Bài 4.** Cầu nối tổng `22.41 EUR`. Hai nhóm dùng hai nguồn amount khác ngữ nghĩa nên cần kiểm tra hợp đồng trước; số đã ghi sổ và số tính lại không bắt buộc trùng. Với yêu cầu tiền giao dịch, nhóm thứ nhất phải đổi đầu vào/đường quy đổi, giữ đúng tiền nguồn từng dòng và chạy lại bộ kiểm thử; chỉ đổi tiêu đề mà vẫn công bố measure yêu cầu là không đạt. `5461500 / 26000 = 210.057692…`, làm tròn thành `210.06`, khác tổng các dòng làm tròn `210.05`. Cả hai phương pháp đều phải được ghi rõ; hợp đồng từ VND ở đề yêu cầu theo dòng.

**Bài 5.** Một dòng lỗi, phần hợp lệ `187.64`, chưa có tổng hoàn chỉnh; chặn công bố kết quả hoàn chỉnh và giữ khóa Q01. Gửi cặp tiền CHF→EUR, loại/ngày/phiên tỷ giá yêu cầu và khóa/amount nguồn cùng trạng thái lỗi qua kênh đúng quyền. Có thể kèm run ID để người xử lý tái hiện. Không đổi sang đường VND chỉ cho Q01. Sau khi có dữ liệu tỷ giá hợp lệ, chạy một phiên mới và tính lại mọi kiểm soát, không chỉ kiểm tra tổng có tăng hay không.

</details>

## Câu hỏi tự kiểm tra

1. Ngày ghi sổ và ngày quy đổi quyết định hai việc gì? Vì sao D01 không tự động dùng F01?
2. Hai measure cùng trả EUR và cùng tập khóa có bắt buộc bằng nhau không? Thông tin nào phải so trước?
3. Với D03 vốn là EUR, nhánh ID có ý nghĩa gì? Nó có chứng minh đã tra được tỷ giá thị trường không?
4. Vì sao đổi ngược một số EUR đã làm tròn không phải phép kiểm chứng chính của amount USD ban đầu?
5. Vì sao một dòng quy đổi null khác dòng có amount đích 0 hợp lệ, ngay cả khi tổng hiển thị không đổi?
6. Khi tài khoản đối chiếu nguồn có quyền rộng hơn U1000, phải làm gì trước khi so tổng mà không mở rộng quyền của U1000?

<details>
<summary>Mở gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Ngày ghi sổ chọn dòng thuộc kỳ; ngày quy đổi chọn ngữ cảnh tỷ giá cho phép tính báo cáo. Hợp đồng dùng 15/12 cho mọi dòng nên D01 dùng F02 dù ghi sổ 01/12; dùng F01 sẽ thay chính sách.
2. Không bắt buộc. Phải so vai trò amount đầu vào, đường quy đổi, ngày/loại/phiên tỷ giá và rounding; ví dụ hai đường hợp lệ ở đây có cầu nối 22.41 EUR chứ không phải một tổng chung.
3. ID bảo toàn số 50.00 khi nguồn và đích cùng EUR theo hợp đồng. Đây là nhánh đồng nhất, không phải bằng chứng tìm được một record tỷ giá bên ngoài; vẫn phải kiểm chứng amount nguồn và mã tiền.
4. Làm tròn mất thông tin nên nhiều số đầu vào có thể cho cùng số đích. Kiểm chứng chính phải tính xuôi từ amount nguồn, tham số đã chốt và quy tắc làm tròn, không đòi phép nghịch đảo phục hồi chính xác dữ liệu đã mất.
5. Dòng 0 như D10 có amount nguồn hợp lệ và phép quy đổi thành công; null có thể là chưa tính được như Q01. Cần giữ trạng thái và count lỗi riêng để phép SUM không biến thiếu dữ liệu thành tổng hoàn chỉnh.
6. Tái lập cùng phạm vi công ty, ledger, measure và snapshot được phép, hoặc tách đối chiếu theo phạm vi đã được ủy quyền. Không công bố dữ liệu ngoài quyền và không cấp quyền thêm chỉ để hai tổng bằng nhau, vì phạm vi khác nhau không chứng minh lỗi số học.

</details>

## Checklist nghiệm thu và bàn giao kết quả

- [ ] Đã ghi rõ measure, trạng thái, phạm vi công ty/ledger/năm và khoảng ngày.
- [ ] Khóa dùng đủ các thành phần; không coi amount bằng nhau là bản ghi trùng.
- [ ] Amount nguồn được đối chiếu cùng mã tiền, dấu và cách biểu diễn thập phân.
- [ ] Có count, tổng dương/âm và tập khóa trước/sau biến đổi.
- [ ] Vai trò tiền giao dịch, tiền công ty và tiền báo cáo không bị trộn.
- [ ] Tiền đích, ngày/loại tỷ giá và phiên dữ liệu được giữ trong bằng chứng.
- [ ] Đã kiểm tra chiều và hệ số bằng quan hệ có đủ đơn vị.
- [ ] Quy tắc rounding và vị trí rounding đã được chốt trước khi chạy.
- [ ] Dòng 0, dòng âm và cặp đảo được kiểm tra theo measure đã chọn.
- [ ] Không có dòng lỗi bị chuyển thành 0 hoặc số gốc bị gắn nhãn tiền đích.
- [ ] Chênh lệch giữa hai đường quy đổi được giải thích bằng cầu nối từng dòng.
- [ ] Nguồn và báo cáo dùng cùng snapshot/phạm vi quyền hoặc có cầu nối rõ ràng.
- [ ] Kết luận phân biệt rõ tính toán fixture với thực thi runtime SAP đã quan sát.

## Tài liệu tham khảo

Nguồn dưới đây kiểm chứng khái niệm và khả năng sản phẩm. Bộ chứng từ, tỷ giá, hợp đồng, cách bố trí bằng chứng và bộ kiểm thử trong bài là tình huống độc lập do bài thiết kế. Đối chiếu đúng edition/release và metadata hệ thống trước khi triển khai.

1. [SAP Help — Journal Entry Item Browser, C_JournalEntryItemBrowser](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/98a0b7ae68b14856acad8228201f77d7.html): phạm vi phân tích dòng journal, ledger/công ty và các vai trò tiền.
2. [SAP Help — ABAP CDS, Amount Fields](https://help.sap.com/docs/abap-cloud/abap-keyword/ABENCDS_AMOUNT_FIELD.html): ngữ nghĩa amount/currency và lưu ý kiểu dữ liệu; không suy trực tiếp giá trị nghiệp vụ từ tên cột thô.
3. [SAP Help — Direct and Indirect Exchange Rates](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/b4ee140eadb044cca34529f7c25f1e9b.html): cách hiểu chiều báo giá trong bối cảnh ứng dụng được mô tả.
4. [SAP Help — Configuration Activities in General Ledger Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/e7338b1040b34aebaee71897b96887f3.html): hoạt động Define Translation Ratios for Currency Translation và cấu hình theo cặp tiền/loại tỷ giá; không phải yêu cầu thay đổi cấu hình trong bài.
5. [SAP Help — CDS View Entity, Unit and Currency Conversion Functions](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-ddl-cds-view-entity-unit-and-currency-conversion-functions): tham số hàm, làm tròn, xử lý thập phân và lựa chọn xử lý lỗi; phải kiểm tra kiểu dữ liệu và release tương ứng.
6. [SAP KBA 3521168 — Group currency is not directly converted from transaction currency](https://userapps.support.sap.com/sap/support/knowledge/en/3521168): phần xem trước công khai minh họa đường quy đổi qua tiền công ty trong SAP S/4HANA Cloud Public Edition; toàn văn có thể yêu cầu đăng nhập. Không dùng ví dụ để suy cấu hình của mọi hệ thống.
