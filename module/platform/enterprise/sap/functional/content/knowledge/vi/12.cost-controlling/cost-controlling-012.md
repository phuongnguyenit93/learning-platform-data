# Truy chênh lệch lợi nhuận theo phân khúc từ doanh thu, giá vốn và các khoản phân bổ về sổ cái

## 1. Mục tiêu: giải thích lợi nhuận bằng những dòng đã ghi nhận

Một báo cáo cho biết phân khúc A lãi 332 triệu VND, phân khúc B lãi 238 triệu VND, nhưng sổ cái chỉ có lợi nhuận 500 triệu VND trong cùng kỳ. Không thể kết luận ngay rằng sổ cái thiếu 70 hoặc báo cáo phân khúc sai công thức. Có thể báo cáo đang bỏ ngoài phần chưa phân loại âm 70. Cũng có thể doanh thu, giá vốn hoặc khoản phân bổ đang được chọn khác ledger, khác kỳ hoặc bị đếm lặp.

Muốn truy được chênh lệch, người thực hiện phải đi từ **chỉ tiêu lợi nhuận → nhóm tài khoản/giá trị → dòng phân khúc → chứng từ nguồn hoặc run phân bổ → journal entry/sổ cái**. Mỗi bước cần giữ dấu, kỳ, currency, đối tượng và reference; không tìm một bút toán có số tiền bằng phần chênh rồi gán nó làm nguyên nhân.

Bài thuộc chương **Kiểm soát chi phí** của **SAP_FUNCTIONAL**. Phạm vi là kiểm tra cấu hình, dữ liệu chủ và kết quả nghiệp vụ giữa bán hàng, logistics, kế toán tài chính và quản trị. Trọng tâm là giải thích doanh thu, giá vốn và chi phí phân bổ hình thành lợi nhuận theo phân khúc như thế nào và đối chiếu trở lại sổ cái.

Sau bài học, người học cần làm được:

- Phân biệt profitability segment với trường Segment dùng trong báo cáo tài chính.
- Xác định đang đọc margin analysis/account-based CO-PA hay costing-based CO-PA.
- Chuẩn hóa công thức lợi nhuận, account/value-field scope, ledger, currency, kỳ và loại dữ liệu.
- Truy doanh thu về billing/journal entry, giá vốn về goods issue và các bút toán tách/đánh giá lại, khoản phân bổ về sender/receiver và rule.
- Giữ lại nhóm chưa phân loại và tách true account assignment khỏi attributed profitability characteristics.
- Lập bảng cầu nối có dấu từ tổng phân khúc về P&L của sổ cái.
- Phân biệt lỗi số tiền, lỗi phân loại, lỗi thời điểm và lỗi công thức báo cáo để chọn đúng cách xử lý.

Các mã và số tiền trong bài là **giả định học tập**, không phải dữ liệu thật hoặc cấu hình chuẩn bắt buộc. Không có PRACTICE_CONTEXT riêng được cung cấp. Các ca độc lập không được cộng với nhau. Mỗi ví dụ sẽ nêu rõ giả định; không tự thêm thuế, tỷ giá, WIP hoặc revenue recognition vào một ca không có dữ kiện đó.

## 2. “Phân khúc” nào đang được yêu cầu?

### 2.1. Profitability segment là một tổ hợp đặc tính thị trường

Trong CO-PA, profitability segment biểu diễn một tổ hợp giá trị đặc tính như sản phẩm, khách hàng, nhóm khách hàng, khu vực hoặc kênh phân phối. Một báo cáo có thể tổng hợp các tổ hợp đó thành “A”, “B” theo quy tắc quản trị của doanh nghiệp.

Ví dụ, một phân khúc báo cáo có thể được định nghĩa là “nhóm sản phẩm PG-A bán cho nhóm khách hàng CG-01 tại khu vực North”. Chỉ nói “phân khúc North” chưa đủ: cần biết North là đặc tính thị trường nào, được lấy ở thời điểm nào và có bao quát mọi dòng liên quan không.

SAP mô tả profitability segment là tổ hợp đặc tính trong operating concern, tương ứng một market segment. Tài liệu cũng phân biệt khả năng mang true hoặc attributed profitability assignments trên G/L line item. [SAP – Profitability Characteristics in Journal Entries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/f308b841637d48cd90a199065a5a993c.html).

### 2.2. Financial reporting Segment là một chiều khác

Trường Segment của kế toán tài chính thường gắn với cấu trúc báo cáo của tổ chức, chẳng hạn thông qua profit center và cách dẫn xuất được triển khai. Nó không tự đồng nhất với mọi tổ hợp customer/product/region của CO-PA.

Một company code có thể có financial Segment S-01 nhưng bên trong chứa nhiều market segments A, B, C. Một báo cáo theo nhóm khách hàng cũng có thể cắt ngang profit centers hoặc các chiều tổ chức khác. Quan hệ thực tế phải được xác nhận qua cấu trúc và dòng chứng từ, không suy một profitability segment bằng một financial Segment.

SAP Learning phân biệt CO-PA phục vụ góc nhìn thị trường với Profit Center Accounting và Segment phục vụ các góc nhìn trách nhiệm/báo cáo khác. [SAP Learning – Outlining Profitability and Sales Accounting Options](https://learning.sap.com/courses/profit-center-accounting-in-sap-s-4hana/outlining-profitability-and-sales-accounting-options).

### 2.3. Ghi định nghĩa phân khúc ngay trong phiếu đối chiếu

| Nội dung | Câu hỏi phải trả lời |
|---|---|
| Chiều phân tích | Đang dùng market characteristic, profit center hay financial Segment? |
| Quy tắc gom nhóm | A/B được xác định bằng product group, customer group, region hay tổ hợp nào? |
| Phạm vi | Có bao gồm dòng trống, giá trị chưa xác định và corporate/unallocated không? |
| Thời điểm đặc tính | Theo đặc tính lúc posted, sau realignment hay mapping hiện tại ngoài hệ thống? |
| Quan hệ tổ chức | Company code, operating concern, controlling area, profit center liên quan là gì? |
| Nguồn báo cáo | Margin analysis, costing-based CO-PA, G/L report hay kho dữ liệu bên ngoài? |

Nếu hai báo cáo không có cùng định nghĩa phân khúc, không nên bắt đầu bằng so từng subtotal A/B. Trước hết cần xác lập mapping hoặc chọn một chiều chung có thể kiểm chứng.

## 3. Mô hình dữ liệu quyết định cách truy

### 3.1. Margin analysis và account-based CO-PA

Margin analysis là cách gọi hiện tại của account-based profitability analysis trong S/4HANA. Profitability reporting dựa trên các account/journal entry, có thể drilldown theo các đặc tính liên quan. Dữ liệu actual của FI và CO trong phạm vi tích hợp được dựa trên Universal Journal.

Điều này giúp đối chiếu theo account và journal entry, nhưng không có nghĩa mọi report khác số là hệ thống đã tạo hai bản FI/CO không đồng bộ. Bộ lọc, hierarchy, formula, quyền, loại ledger, dòng chưa phân loại và mức contribution margin vẫn phải được kiểm tra. [SAP – Margin Analysis](https://help.sap.com/docs/PRODUCT_ID/5e23dc8fe9be4fd496f8ab556667ea05/87b9bd54c3378e21e10000000a44176d.html).

Khi nói “truy về sổ cái” trong mô hình này, thường là xác minh các nhóm dòng và chiều của cùng cấu trúc kế toán, đồng thời truy nguồn SD/MM/CO của chúng. Không tự tạo một bút toán FI bổ sung để làm báo cáo profitability bằng một tổng đang khác phạm vi.

### 3.2. Costing-based CO-PA

Costing-based CO-PA tổ chức giá trị theo **value fields** và có thể dùng các cơ chế valuation phục vụ quản trị. Giá vốn hoặc chi phí dự kiến trong value field không nhất thiết là đúng account amount và đúng thời điểm ghi nhận trên FI.

SAP mô tả costing-based CO-PA dùng value fields và có khả năng valuation các khoản dự kiến/accrual; account-based sử dụng cost/revenue elements và cấu trúc account. Vì vậy phải lập mapping/bridge giữa value fields và sổ cái thay vì giả định một value field là một G/L account. [SAP – Profitability Analysis General Overview](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361880159.html).

Những nguyên nhân cần kiểm tra gồm mapping từ pricing conditions hoặc cost elements, valuation strategy, costing key, record type, version, thời điểm chuyển, settlement và các khoản chưa được đưa vào. Khả năng tồn tại đồng thời hai mô hình không làm kết quả của chúng tự đồng nhất.

### 3.3. Không nhầm actual với predictive hoặc plan

Một report có thể trình bày incoming sales orders, dự báo margin, plan hoặc predictive journal entries bên cạnh actual. Các dữ liệu này phục vụ những câu hỏi khác nhau. Sales order value chưa tự là doanh thu actual trên P&L.

Trước khi đối chiếu với sổ cái actual, xác định ledger và loại dữ liệu được chọn; tách các giá trị predictive/plan/statistical khỏi actual hoặc lập bridge riêng theo mục đích. Không cộng doanh thu dự kiến của một đơn hàng với actual billing của chính đơn hàng đó như hai khoản doanh thu đã thực hiện.

### 3.4. Mức technical detail cần dùng

Người functional cần hiểu account, ledger, posting date, characteristics, source reference và account assignment của dòng. Có thể cần nhóm kỹ thuật hỗ trợ đọc dữ liệu qua app/view/API phù hợp, nhưng không bắt đầu bằng join tùy ý các bảng rồi tổng amount.

Trong S/4HANA, BSEG không phải một bản sao từng dòng của mọi dữ liệu margin analysis. Entry view, ledger view, splitting và các loại journal khác nhau có thể có mức chi tiết khác. Truy theo source relation và ngữ nghĩa của nguồn được hỗ trợ, không ép số dòng hoặc document number đơn lẻ thành khóa đối chiếu chung.

## 4. Khóa công thức lợi nhuận trước khi tìm chứng từ

### 4.1. “Lợi nhuận” có thể là nhiều tầng

Một báo cáo contribution margin có thể dừng trước overhead chung; một báo cáo operating profit có thể bao gồm phần đó. Tên cột “Margin” không tự cho biết nó đã trừ sales deductions, fixed COGS, production variances hoặc allocations hay chưa.

Trong các ca chính của bài, dùng công thức học tập:

```text
Doanh thu thuần = Doanh thu gộp − Các khoản giảm trừ doanh thu

Lợi nhuận trong phạm vi =
    Doanh thu thuần
  − Giá vốn thuần
  − Chi phí hoạt động trực tiếp thuộc phạm vi
  − Chi phí dùng chung thuần sau phân bổ
  − Khoản chi phí khác thuộc phạm vi đã xác định
```

Một ca không có chi phí hoạt động trực tiếp sẽ ghi rõ giá trị đó bằng 0. Đây là công thức của phạm vi bài tập, không phải định nghĩa bắt buộc của mọi KPI chuẩn SAP.

### 4.2. Quy ước dấu phải nhất quán

Bảng quản trị trong bài trình bày doanh thu và chi phí theo số dương để dễ tính công thức. Trên journal entry, doanh thu thường là credit và chi phí là debit. Khi trích xuất cần ánh xạ dấu một lần theo quy tắc đã công bố.

Không lấy absolute value cho mọi dòng. Credit giảm chi phí ở sender, reversal và credit memo cần được giữ đúng tác động. Một account có số âm trong kỳ có thể là điều chỉnh hợp lệ; cần đọc nghiệp vụ thay vì tự đảo dấu cho “đẹp”.

### 4.3. Tỷ suất không cộng được như amount

Nếu A lãi 20 trên doanh thu thuần 100 thì margin rate là 20%; B lãi 30 trên 300 thì rate là 10%. Tổng lợi nhuận là 50, tổng doanh thu 400, nên tỷ suất chung là 12,5%, không phải 30% hoặc trung bình đơn giản 15%.

Khi truy chênh lệch percentage, trước hết xác nhận numerator và denominator. Nếu denominator bằng 0 hoặc âm, cần quy tắc trình bày riêng; không lấy average các tỷ suất của từng segment để thay cho phép tính theo tổng.

### 4.4. Account scope và hierarchy phải được mở rộng

Một financial statement version, semantic tag, hierarchy hoặc công thức ngoài hệ thống có thể quyết định account nào thuộc Net Sales, COGS và contribution margin. Cần đọc phần tử thực tế và cách account được dùng, không chỉ tên node.

COGS source account và các target accounts của split có thể cần được tính cùng các offset thích hợp. Assessment account phải nằm trong KPI đúng tầng nếu muốn xem lợi nhuận sau allocation. Một account bị đưa vào hai node được cộng chung có thể bị tính hai lần tùy công cụ report; cần kiểm output và mapping.

## 5. Bốn nhánh truy từ lợi nhuận về sổ cái

| Thành phần | Từ report cần drilldown đến | Sau đó kiểm nguồn gì? |
|---|---|---|
| Doanh thu và giảm trừ | Account/value field, segment characteristics, journal line | Billing item, credit/debit memo, cancellation, FI direct posting hoặc quy trình ghi nhận liên quan |
| Giá vốn | Account/value field, GI/reference, ledger, split/revaluation lines | Material document, delivery/item, cost estimate/valuation và run đánh giá lại nếu có |
| Chi phí phân bổ | Allocation/settlement account, sender/receiver, reference | Cycle/segment, rule, driver, source scope và actual run |
| Phân loại segment | Đặc tính trên dòng và vai trò true/attributed | Dữ liệu nguồn, derivation, thời điểm, mapping hoặc realignment được hỗ trợ |

Không phải mọi revenue line đều có billing SD, và không phải mọi expense line đều có goods issue. Phải xác định source process trước khi yêu cầu một loại chứng từ bắt buộc. Direct FI posting, service/project revenue recognition hoặc các quy trình đặc thù cần đường truy tương ứng.

Một sơ đồ truy nguyên đơn giản:

```mermaid
flowchart TD
  P[Chỉ tiêu lợi nhuận theo phân khúc] --> D[Định nghĩa công thức và phạm vi]
  D --> R[Doanh thu và giảm trừ]
  D --> C[Giá vốn]
  D --> A[Chi phí phân bổ]
  D --> U[Phần chưa phân loại]
  R --> J[Nhóm dòng journal theo cùng ledger và kỳ]
  C --> J
  A --> J
  U --> J
  J --> S[Chứng từ nguồn hoặc actual run]
  J --> G[Đối chiếu tổng và account về sổ cái]
```

Sơ đồ không ngụ ý report và G/L là hai kho actual riêng trong S/4HANA. Nó mô tả hai hướng xem xét nghiệp vụ của cùng tập dòng và các nguồn tạo ra chúng.

## 6. Truy doanh thu và các khoản giảm trừ

### 6.1. Tách giá trị bán hàng khỏi doanh thu đã posted

Với một quy trình bán hàng thông thường có billing, đi theo document flow từ sales order/item đến delivery nếu có, billing item và journal entry liên quan. Kiểm trạng thái kế toán và account relevance; một billing document được tạo chưa tự chứng minh đã có doanh thu FI.

SAP mô tả việc post/release billing sang financial accounting tạo journal entry và có trạng thái posting tương ứng; nếu có lỗi, cần đọc nguyên nhân không chuyển. [SAP – Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html).

Phép kiểm cần giữ ít nhất: billing number/item, loại billing, posting status, journal reference, posting date, revenue/sales-deduction account, amount/currency và characteristics. Không dùng số PDF hóa đơn hoặc net value trên danh sách bán hàng làm thay thế cho actual P&L amount mà chưa đọc journal.

Một số billing types không liên quan accounting, như pro forma trong những quy trình phù hợp. Trạng thái “Completed” của một app cũng có thể bao gồm các tình huống cần hiểu riêng; đừng suy mọi dòng completed đều là doanh thu posted. [SAP – Functional Details: Manage Billing Documents, Version 2](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html?advAll=Returns+and+CBAR+Process+&locale=en-US).

### 6.2. Giá trị có thuế, net value và net sales không tự giống nhau

Customer receivable có thể gồm thuế; net sales KPI thường không đo toàn bộ khoản phải thu. Pricing cũng có conditions mang tính thống kê hoặc được xử lý khác theo cấu hình. Cần đối chiếu những account hoặc value fields thực sự tạo nên chỉ tiêu.

Khi thấy doanh thu phân khúc 95 khác invoice total 104,5, phải xác định tax và các thành phần giá trước khi tìm lỗi characteristic. Không tự gọi 9,5 là revenue missing. Trong bài tập không có thuế, giá trị được nêu rõ để tránh tự thêm thành phần không được cho.

### 6.3. Giảm trừ, returns và cancellation có đường đi riêng

Credit memo giảm giá có thể làm giảm net revenue mà không có hàng nhập lại. Return logistics có thể tạo hoàn nhập giá vốn nhưng doanh thu được điều chỉnh qua chứng từ billing/credit tương ứng. Hai việc không nhất thiết có cùng ngày hoặc cùng phạm vi.

Cần đọc từng chứng từ và dấu:

- Credit memo chỉ giảm giá: kiểm sales deduction/revenue adjustment; không tự giảm COGS nếu không có goods movement liên quan.
- Return có nhập lại hàng: đọc material/goods movement và accounting reference; kiểm quantity và valuation của reversal.
- Billing cancellation: đọc quan hệ original–cancellation và journal effect; không cộng cả hai như doanh thu dương.
- Subsequent debit/credit: xác định khoản điều chỉnh thuộc kỳ nào, account nào và characteristic nào.

Không khẳng định mọi credit note tự đảo hàng xuất hoặc mọi return tự ghi nhận đầy đủ credit revenue ngay lập tức. Truy document flow và trạng thái actual của từng nhánh.

### 6.4. Doanh thu ngoài billing SD

Một revenue line có thể đến từ FI direct posting, service/project process, settlement hoặc revenue recognition tùy thiết kế. Nếu có event-based revenue recognition hay adjustment cuối kỳ, P&L có thể gồm doanh thu điều chỉnh ngoài net billed value.

Khi đó phải đưa các journal lines này vào bridge với tên nguyên nhân đúng. Không gọi mọi chênh giữa billing và P&L là “hóa đơn chưa chuyển”. Không thêm một revenue recognition adjustment giả định vào ca sell-from-stock đơn giản không có chức năng đó.

### 6.5. Ca thời điểm doanh thu độc lập

Ca T920 dùng sell-from-stock đơn giản, cùng company code/currency, đơn vị **triệu VND**:

- Goods issue ngày 30/10/N đã ghi COGS actual 120.
- Billing ngày 02/11/N đã posted revenue actual 200 trong kỳ 11/N.
- Không có thuế, return, adjustment, WIP, accrual hoặc revenue recognition trong ca.
- COGS và revenue mang đúng đặc tính thị trường; không có nghiệp vụ khác.

| Phạm vi kỳ | Doanh thu | COGS | Margin của các dòng thuộc kỳ |
|---|---:|---:|---:|
| Kỳ 10/N | 0 | 120 | −120 |
| Kỳ 11/N | 200 | 0 | +200 |
| Lũy kế hai kỳ | 200 | 120 | **80** |

Một báo cáo theo giao dịch đơn hàng bao quát hai kỳ có thể cho margin 80, còn P&L tháng 10 cho −120. Đây là khác phạm vi thời gian theo dữ kiện, không tự là FI thiếu revenue 200.

Nếu quy định kế toán thực tế yêu cầu điều chỉnh kỳ, phải xử lý theo chính sách và quy trình đã duyệt. Không đổi date hoặc nhập revenue chỉ để làm margin tháng 10 “đẹp hơn”.

## 7. Truy giá vốn từ goods issue đến account kết quả

### 7.1. Bắt đầu từ dòng giá vốn thực tế

Với sell-from-stock, goods issue thường là mốc quan trọng để tạo dòng giá vốn. Kiểm delivery/item, material document, quantity, valuation, journal entry, account và characteristics. Không lấy cost estimate hiện tại nhân quantity rồi coi đó là amount đã posted nếu chưa đối chiếu với giao dịch thực.

Cần đọc đúng ledger/currency, ngày ghi sổ, reversal, return và các bước đánh giá sau. Nếu standard cost thay đổi giữa goods issue và billing, một report dùng giá hiện tại có thể khác amount đã ghi tại goods issue; phải biết report đang dùng nguồn nào.

SAP Learning mô tả margin analysis có thể phản ánh COGS và cost component split tại goods issue, không phải đợi đến billing mới có mọi giá trị. [SAP Learning – Getting into Accounting Methods and Margin Analysis](https://learning.sap.com/courses/detailing-margin-analysis/getting-into-accounting-methods-and-margin-analysis_bcd3774d-7a99-4ef1-a710-39626b89865b).

### 7.2. COGS split tạo chi tiết, không nhân đôi tổng chi phí

Trong chức năng được SAP mô tả, original COGS được ghi vào source account; COGS split dùng cấu hình source/target accounts để thể hiện các cost components và có journal entries riêng. [SAP – Manage COGS Splits](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e6175604fc874bfe84aa14d2f9ae1fbd/dbf3a5fef3d64760862e789a26f34109.html?q=Group+Financials+Statements+Review+Booklet).

Ca CS930 độc lập, đơn vị triệu VND:

- Original goods issue debit COGS source account 632930: 300.
- Split journal credit source 632930: 300.
- Split journal debit target material account: 180.
- Split journal debit target labor account: 75.
- Split journal debit target overhead account: 45.
- Không có valuation adjustment hoặc luồng khác.

```text
COGS thuần toàn bộ dòng = 300 − 300 + 180 + 75 + 45 = 300
```

Nếu report cộng original debit 300 với target debits 300 nhưng bỏ source credit, nó báo 600. Đây là lỗi cách chọn/cộng dòng. Nếu chỉ chọn source account sau split, có thể thấy net 0 và kết luận sai rằng không có COGS. Phải chọn đủ account/offset theo cấu hình và mục đích KPI.

Các account ở ví dụ không phải template bắt buộc cho mọi hệ thống. Cần xem journal thực tế và strategy của cost splitting profile trong release đang dùng.

### 7.3. Giá vốn có thể được đánh giá lại hoặc bổ sung sau

Actual costing, revaluation of consumption, settlement variances hoặc các bước đóng kỳ có thể tạo thêm các dòng liên quan chi phí bán. Việc chúng có xuất hiện và được phân bổ đến đâu phụ thuộc cấu hình và quy trình. Không mặc định mọi công ty đều chạy actual costing hoặc mọi variance tự gán đủ product/customer.

SAP mô tả lựa chọn tách COGS actual revaluation theo actual cost component delta trong chức năng được nêu. Vì vậy, report chỉ lấy original goods issue chưa chắc phản ánh cost amount sau đóng kỳ. [SAP – Splitting the Cost of Goods Sold](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e6175604fc874bfe84aa14d2f9ae1fbd/2dd0c7548342b109e10000000a423f68.html?version=2608.500).

Nếu kỳ có COGS tăng thêm 20 do revaluation actual hợp lệ, margin sẽ giảm 20 trừ khi report đang đo một tầng khác. Cần đưa dòng 20 vào cùng kỳ/ledger/account scope hoặc giải thích nó là phần ngoài scope; không dùng standard cost estimate để phủ nhận một actual journal đã ghi.

### 7.4. Costing-based valuation cần bridge riêng

Nếu costing-based CO-PA dùng COGS valuation 280 nhưng FI actual COGS của cùng nguồn là 300, cần xác nhận costing key, ngày valuation, các cost components, record type và mapping. 20 có thể là khác cơ sở valuation đã thiết kế, cũng có thể là cấu hình lỗi; chỉ khớp số không đủ kết luận.

Không chỉnh FI COGS xuống 280 để bằng một value field quản trị. Phải biết giá trị nào đúng theo mục đích và bổ sung/correction ở cơ chế phù hợp nếu được chứng minh cần thay đổi.

## 8. Truy chi phí phân bổ và phân loại thị trường

### 8.1. Giữ cả nguồn và đối ứng khi kiểm tổng

Chi phí dùng chung 180 được ghi primary tại cost center sender. Assessment sang market segments có thể debit receivers và credit sender qua account phù hợp. Đối chiếu cấp công ty cần bao quát phần nguồn và những dòng nội bộ có dấu.

Nếu chỉ lấy primary nguồn 180 và debit receiver 180, report sẽ trừ 360 khỏi lợi nhuận. Nếu chỉ xem market segments đã nhận, debit 180 là đúng chi phí trong phạm vi bên nhận; phần nguồn/credit thuộc sender phải có mặt trong bridge về tổng công ty.

Không suy rằng mọi allocation đều dùng secondary account: distribution có thể giữ original account theo chức năng/context. Cần đọc loại allocation thực tế, không chỉ tên “phân bổ”.

### 8.2. Các bằng chứng của một actual run

| Nhóm dữ kiện | Những gì cần kiểm |
|---|---|
| Context/type | Đúng Margin Analysis context và loại allocation được hỗ trợ chưa? |
| Nguồn | Sender objects, account/group, kỳ, phần đủ điều kiện và phần giữ lại |
| Rule | Fixed percentages/portions, variable driver hoặc reference data |
| Receiver | Characteristics và account assignment có đúng mức phân khúc cần phân tích không? |
| Tài khoản | Account/category phù hợp với phương pháp và release |
| Kết quả | Test hay live/actual, run ID, journal entries, sender/receiver amount và currency |
| Thứ tự | Có bước settlement/top-down/realignment sau đó hoặc run khác trong report không? |

SAP mô tả allocation contexts xác định sender/receiver types và các loại allocation tương ứng. Không coi Manage Allocations là một công cụ hỗ trợ mọi object/type trong mọi phiên bản. [SAP – Allocation Contexts](https://help.sap.com/docs/PRODUCT_ID/e6175604fc874bfe84aa14d2f9ae1fbd/1e3d7bed916b414a969aa690b89afe0c.html?locale=en-US&state=PRODUCTION&version=2602.500).

### 8.3. True assignment và attributed characteristics không tương đương trong xử lý tiếp

Một dòng có chi phí thực trên cost center/order nhưng được gắn attributed profitability characteristics để phân tích thị trường không tự trở thành chi phí thực trên profitability segment cho mọi bước tiếp theo. Việc report hiển thị được một market dimension không chứng minh nó là nguồn đủ điều kiện cho allocation/top-down.

Tài liệu SAP phân biệt true assignment có thể tham gia các follow-on processes phù hợp; attributed assignment chủ yếu phục vụ reporting và không được dùng như true assignment trong phần lớn xử lý tiếp. Khi tạo dòng mới, đặc tính có thể được xác định lại theo logic của quy trình. Vì vậy cần đọc account assignment category, không chỉ các cột customer/product đã có giá trị.

Không cộng một “bản chi phí attributed” vào “bản chi phí gốc” như hai bút toán riêng. Nếu report đưa cùng journal line vào nhiều góc nhìn, phải có quy tắc tránh đếm lặp.

### 8.4. Top-down distribution không tự tạo doanh thu hay chi phí mua ngoài mới

Một khoản được ghi ở mức tổng hợp có thể được phân chi tiết hơn theo reference data. Phải kiểm số tiền nguồn, tài khoản, mức characteristic được giữ/tổng hợp/phân phối và dữ liệu reference. Một tỷ lệ có thể dựa vào kỳ khác hoặc loại dữ liệu khác theo thiết kế, không nhất thiết là doanh thu actual của tháng hiện tại.

Tài liệu S/4HANA về top-down templates giải thích cách các characteristics được phân phối, giữ lại hay tổng hợp và tỷ lệ được tính từ reference data. [SAP – Defining Top-Down Distribution Templates](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/70123b1d2d5e43a0bdb3ed02bf94c5c9.html).

Nếu công ty có tổng cost 60 chưa chia product, rồi top-down phân thành P1 36/P2 24 với đối ứng phù hợp, không gọi đó là cost mới 60 ngoài cost nguồn. Tổng công ty cần giữ đúng; chỉ mức phân tích thị trường thay đổi theo kết quả.

### 8.5. Trống đặc tính có thể là dữ liệu cần giải thích, không phải dòng được phép bỏ

Một revenue line chưa có customer group hoặc một COGS line chưa có product group vẫn có thể là actual P&L hợp lệ. Khi report loại các giá trị trống, tổng named segments có thể khác G/L.

Cần tách ít nhất:

- **Không gán được do lỗi:** nguồn/derivation thiếu hoặc sai so với thiết kế.
- **Chưa phân bổ đến mức chi tiết:** chi phí đang ở mức tổng hợp có chủ đích.
- **Corporate/unallocated:** khoản được quyết định giữ ngoài các named market segments.
- **Ngoài phạm vi KPI:** khoản không thuộc công thức đã xác định, phải có bridge nếu so với P&L rộng hơn.

Không tự gán mọi dòng trống vào phân khúc có doanh thu lớn nhất. Để phân bổ hoặc sửa characteristic cần quy tắc nghiệp vụ và chức năng phù hợp, không phải một thao tác làm report hết dòng trống.

## 9. Ca chính: tổng phân khúc 570 nhưng lợi nhuận sổ cái 500

### 9.1. Phạm vi và giả định

Môi trường học tập M910 dùng SAP S/4HANA margin analysis, company code 9101, controlling area CM91, operating concern OM91, chart ZM91. Actual kỳ 10/N, ledger 0L, cùng currency VND; mọi số tiền trong ca tính bằng **triệu VND**.

Báo cáo dùng hai nhóm thị trường được duyệt là A và B, cùng một nhóm **U – chưa phân loại/corporate** để giữ toàn bộ các dòng còn lại. A/B là market groups của ca, không phải mặc định hai giá trị của trường financial Segment. Khi một dòng được trình bày trong U ở đây, đó là quy ước nhóm report; không phải một mã profitability segment chuẩn SAP tên U.

Giả định để phép tính tự chứa:

- Tất cả doanh thu và giảm trừ đã posted đúng; không có billing còn chờ kế toán.
- Giá vốn actual đã có đủ các dòng thuộc kỳ; trong ca không có COGS split cần cộng thêm, return, actual revaluation hoặc variance.
- Không có thuế, tỷ giá, liên công ty, WIP, revenue recognition, predictive, plan hay statistical value.
- Không có doanh thu/chi phí khác ngoài những dòng được cho.
- Chi phí dùng chung ban đầu có true account assignment đến cost center CC-SH91; các đặc tính cần cho A/B chưa được attributed trên dòng nguồn theo giả định ca.
- Actual assessment đã chuyển toàn bộ 180 sang market receivers A/B theo thiết kế; giữ đầy đủ credit sender khi tính tổng.
- Corporate expense 20 được quyết định giữ ở U trong công thức này; không được tự phân bổ sang A/B.
- COGS 50 chưa có market group là khoản cần truy nguyên, chưa tự được gán cho A hoặc B.

### 9.2. Dữ liệu nguồn theo account và nhóm thị trường

Các account chỉ mang tính minh họa:

| Account | Nhóm chỉ tiêu | A | B | U | Tổng sổ cái trong scope |
|---|---|---:|---:|---:|---:|
| 511910 | Doanh thu gộp | 1.200 | 800 | 0 | 2.000 |
| 521910 | Giảm trừ doanh thu | 60 | 40 | 0 | 100 |
| 632910 | Giá vốn | 700 | 450 | 50 | 1.200 |
| 642910 | Chi phí dùng chung tại CC-SH91 | 0 | 0 | 180 | 180 |
| 811910 | Corporate expense trong scope | 0 | 0 | 20 | 20 |

Bảng trình bày revenue/expense dương theo quy ước quản trị. Dòng corporate 20 thuộc phạm vi lợi nhuận đang so sánh dù được giữ ngoài named market groups; không được bỏ nó chỉ vì chưa có A/B.

Assessment dùng account 942910 phù hợp thiết kế của ca, credit CC-SH91 180 và debit A 108/B 72. Các dòng của run:

| Dòng nội bộ | Nhóm report | Giá trị expense có dấu |
|---|---|---:|
| Credit sender CC-SH91 trên 942910 | U | −180 |
| Debit market receiver A trên 942910 | A | +108 |
| Debit market receiver B trên 942910 | B | +72 |
| Tổng thuần assessment | Tất cả nhóm | **0** |

Tỷ lệ A/B của run là 60%/40% theo dữ kiện, không tự suy đó là tỷ lệ tính từ bất kỳ metric nào khác. Người kiểm tra phải xác nhận rule của actual run.

### 9.3. Câu hỏi trước khi xem lời giải

1. Net revenue và margin trước allocation của từng nhóm là bao nhiêu?
2. Sau allocation, A/B/U có lợi nhuận bao nhiêu?
3. Vì sao tổng A+B khác lợi nhuận sổ cái?
4. Cần đưa những dòng nào vào bridge để không trừ chi phí dùng chung hai lần?
5. Nếu COGS 50 sau điều tra thuộc B, tổng lợi nhuận công ty có thay đổi không?
6. Những bằng chứng nào phân biệt sửa số tiền với sửa đặc tính phân loại?

### 9.4. Lợi nhuận trước allocation

| Chỉ tiêu | A | B | U | Tổng |
|---|---:|---:|---:|---:|
| Doanh thu gộp | 1.200 | 800 | 0 | 2.000 |
| Giảm trừ | 60 | 40 | 0 | 100 |
| Doanh thu thuần | **1.140** | **760** | **0** | **1.900** |
| Giá vốn | 700 | 450 | 50 | 1.200 |
| Chi phí dùng chung ban đầu | 0 | 0 | 180 | 180 |
| Corporate expense | 0 | 0 | 20 | 20 |
| Lợi nhuận trước allocation | **440** | **310** | **−250** | **500** |

U âm 250 gồm COGS 50, chi phí dùng chung 180 và corporate 20. Trước allocation, named segments A+B có 750, nhưng đó chưa bao gồm chi phí U.

### 9.5. Tác động allocation và lợi nhuận sau allocation

Expense có dấu sau khi kết hợp nguồn và dòng nội bộ:

| Chỉ tiêu | A | B | U | Tổng |
|---|---:|---:|---:|---:|
| Doanh thu thuần | 1.140 | 760 | 0 | 1.900 |
| Giá vốn | 700 | 450 | 50 | 1.200 |
| Primary chi phí dùng chung | 0 | 0 | 180 | 180 |
| Assessment expense thuần | +108 | +72 | −180 | **0** |
| Corporate expense | 0 | 0 | 20 | 20 |
| Tổng expense trong scope | **808** | **522** | **70** | **1.400** |
| Lợi nhuận sau allocation | **332** | **238** | **−70** | **500** |

```text
A = 1.140 − 700 − 108 = 332
B = 760 − 450 − 72 = 238
U = 0 − 50 − 180 − (−180) − 20 = −70

Tổng = 332 + 238 − 70 = 500
```

U không còn chịu primary shared cost 180 về mặt thuần vì đã được credit −180 trong assessment. Không được loại primary nguồn khỏi tập dòng mà vẫn giữ credit sender: làm vậy sẽ tạo một phần lợi nhuận giả ở U. Ngược lại, giữ primary 180 nhưng bỏ credit −180 sẽ làm chi phí bị trừ hai lần sau khi receiver đã nhận 180.

### 9.6. Bridge từ named market segments về sổ cái

Báo cáo người dùng ban đầu chỉ chọn A và B:

```text
Named segment profit = 332 + 238 = 570
```

Bridge đầy đủ:

| Bước | Tác động lên lợi nhuận | Số còn lại |
|---|---:|---:|
| Tổng A+B sau allocation | | 570 |
| Bổ sung COGS chưa phân loại ở U | −50 | 520 |
| Bổ sung corporate expense giữ ở U | −20 | **500** |
| Điều chỉnh thêm shared cost | 0 | **500** |

Không trừ shared cost 180 thêm ở bridge này vì 108+72 đã nằm trong profit A/B; primary/credit tại sender đã triệt tiêu thuần trong U. Nếu trừ thêm 180, báo cáo sẽ cho 320 và tạo sai lệch mới.

Đối chiếu với sổ cái cùng scope:

```text
GL profit = 2.000 − 100 − 1.200 − 180 − 20 = 500
Residual = Profit đã bridge 500 − GL profit 500 = 0
```

570 khác 500 trong dữ kiện này là lỗi diễn giải phạm vi named segments nếu người dùng gọi 570 là tổng lợi nhuận toàn công ty. Nó chưa chứng minh một amount kế toán bị thiếu.

### 9.7. Truy COGS 50 chưa phân loại

Tách 50 thành danh sách các journal lines và đi về goods issue/delivery/item. Giả định sau điều tra có bằng chứng đầy đủ rằng khoản 50 thuộc market group B, số tiền và account đã đúng, chỉ characteristic phân loại cần được xử lý theo chức năng được hỗ trợ.

Trước khi sửa, xác định:

- Đây là true hay attributed profitability assignment?
- Dữ liệu nguồn dùng để dẫn xuất market group ở thời điểm posting là gì?
- Rule/master nào chưa đáp ứng thiết kế?
- Sửa cho giao dịch tương lai có khác xử lý lịch sử đã posted không?
- Characteristic đó có được chức năng realignment/correction cho phép thay đổi không?
- Có report ngoài SAP dùng mapping khác cần cập nhật hoặc giải thích riêng không?

Không tạo thêm COGS 50 trên B mà giữ nguyên 50 cũ ở U. Cách đó làm tổng COGS tăng 50 và lợi nhuận công ty giảm sai. Nếu cần correction bằng chứng từ, phải có đối ứng phù hợp; nếu dùng realignment được hỗ trợ, kiểm phạm vi characteristic và audit trail.

### 9.8. Kết quả phân loại lại theo giả định được phép

Chỉ trong nhánh đã xác nhận phương án xử lý phù hợp và hoàn tất, 50 được chuyển cách phân loại từ U sang B; amount/account tổng không đổi:

| Nhóm | Lợi nhuận trước xử lý characteristic | Tác động phân loại | Lợi nhuận sau |
|---|---:|---:|---:|
| A | 332 | 0 | 332 |
| B | 238 | −50 | 188 |
| U | −70 | +50 | −20 |
| Tổng | **500** | **0** | **500** |

Named total mới là 520, cộng U −20 vẫn là 500. Corporate expense 20 còn ở U theo quyết định dữ kiện; không tiếp tục phân bổ chỉ để U bằng 0.

Đây là ví dụ **lợi nhuận từng phân khúc đổi nhưng lợi nhuận công ty không đổi**. Phải báo đúng bản chất xử lý: thay phân loại hợp lệ của 50, không ghi thêm một expense kinh tế mới.

### 9.9. Sửa derivation không tự sửa mọi chứng từ cũ

Một rule hoặc master được chỉnh đúng có thể cải thiện giao dịch mới. Dòng đã posted không tự đổi mọi characteristic chỉ vì master hiện tại đã khác. Việc cập nhật lịch sử cần công cụ/phương án riêng.

SAP mô tả realignment cho phép cập nhật các profitability characteristics trong phạm vi hỗ trợ, có dấu vết thay đổi. Những trường G/L-relevant và amount không được coi là trường tùy ý sửa bằng realignment; phải đọc giới hạn release và đối tượng trước khi dùng. [SAP – Realignment](https://help.sap.com/docs/PRODUCT_ID/5e23dc8fe9be4fd496f8ab556667ea05/5850cd57bb4a9254e10000000a441470.html).

Không sửa trực tiếp ACDOCA, profitability segment tables hoặc dùng realignment để thay số tiền, account, profit center/financial Segment theo suy đoán. Khi yêu cầu là thay những nội dung không nằm trong phạm vi được phép, phải chọn quy trình kế toán/correction phù hợp.

## 10. Ca costing-based độc lập: cùng doanh thu nhưng khác cơ sở giá vốn

Môi trường C940 dùng costing-based CO-PA theo thiết kế đã xác nhận. Cùng company code, currency và tập giao dịch; đơn vị **triệu VND**. Không có thuế, cancellation, allocation, statistical hoặc chênh thời điểm trong ca. Hai report cùng cutoff.

Dữ kiện:

- FI net revenue 900, FI actual COGS 560, overhead expense thuộc scope 90.
- Costing-based report có net revenue value field 900, COGS valuation 520 và overhead value field 90.
- Chênh 40 được kiểm tra và xác nhận chỉ là khác cơ sở COGS valuation của ca; không có nguồn khác.

```text
Costing-based profit = 900 − 520 − 90 = 290
GL profit           = 900 − 560 − 90 = 250
Bridge              = 290 − (560 − 520) = 250
```

Không nói costing-based “sai” chỉ vì đang đo valuation quản trị khác, cũng không khẳng định nó luôn hợp lệ: cần xác nhận phương pháp valuation có đúng thiết kế và đúng mục đích report không. Dữ kiện ca đã xác nhận nguyên nhân, nhưng trong công việc thật phải đọc mapping/valuation/reference trước khi dùng bridge.

Nếu yêu cầu báo cáo actual profit theo sổ cái, cần chọn hoặc thiết kế nguồn/bridge thích hợp; không sửa FI actual COGS xuống 520 để hợp số 290. Nếu yêu cầu là preliminary standard margin, báo cáo có thể được giữ nhưng phải ghi rõ thước đo, tránh dùng như actual P&L.

## 11. Trình tự điều tra một chênh lệch lợi nhuận

### Bước 1 — Khóa công thức và chiều phân khúc

Ghi numerator, denominator nếu có margin rate, nhóm account/value fields, tầng contribution margin và định nghĩa A/B/U. Chọn reporting view theo posted characteristics hay sau realignment/mapping; đừng so hai cơ sở đặc tính mà không giải thích.

### Bước 2 — Khóa dữ liệu và thời điểm

Ghi company code, operating concern, controlling area, ledger, currency type, currency code, đơn vị, kỳ, actual/plan/predictive và cutoff. Nếu report lấy từ warehouse, ghi lần refresh và mapping.

Không lấy billing date ở một bên so với posting period bên kia rồi quy mọi chênh thành lỗi revenue transfer. Không lấy một report gồm actual revaluation sau đóng kỳ so với bản trích trước đóng kỳ mà bỏ phần dữ liệu mới.

### Bước 3 — Tách chênh thành doanh thu, COGS và expense khác

Định nghĩa delta theo cùng quy ước:

```text
Delta profit =
    Delta net revenue
  − Delta COGS
  − Delta other expenses
```

Ví dụ report profitability cao hơn GL 70 không có nghĩa chỉ có một expense 70 bị thiếu. Có thể revenue dư 100 và cost dư 30 cùng lúc. Điều tra theo nhóm chỉ tiêu giúp tránh kết luận từ residual ròng.

### Bước 4 — Giữ named, unassigned và corporate trong cùng bảng

Lập ít nhất một subtotal cho mọi dòng ngoài A/B. Dòng chưa phân loại phải giữ source reference và lý do tạm phân loại U; không gom một “plug” bằng residual mà thiếu danh sách dòng.

Nếu doanh thu chưa phân loại +80 và COGS chưa phân loại −50, U profit là +30. Không chỉ nhìn net +30 rồi bỏ qua việc hai nhánh nguồn vẫn cần xác định. Amount net khớp không chứng minh characteristics của từng dòng đúng.

### Bước 5 — Truy từng nhánh về nguồn

Doanh thu: billing/posting status, credit/cancellation, FI direct hoặc recognition source.

COGS: goods issue/material reference, account, split offsets, actual revaluation/variances trong scope.

Allocation: sender/receiver, account, rule/driver, actual run, các bước settlement/top-down liên quan.

Đặc tính: true/attributed assignment, derivation/master thời điểm posting và xử lý lịch sử được phép.

### Bước 6 — Phân loại nguyên nhân trước khi sửa

| Loại nguyên nhân | Ví dụ | Hướng xử lý |
|---|---|---|
| Khác KPI/scope | Bỏ U hoặc so gross margin với operating profit | Sửa phạm vi/formula hoặc bridge rõ |
| Khác thời điểm/trạng thái | GI kỳ này, billing kỳ sau; billing chưa posted | Xác nhận trạng thái và quy trình kỳ; xử lý lỗi nguồn nếu có |
| Sai account mapping | Account giảm trừ hoặc target COGS bị bỏ | Sửa đúng hierarchy/tag/mapping đã duyệt |
| Đếm lặp | COGS source + target không giữ offset; nguồn overhead + receiver bỏ credit | Sửa phép chọn/cộng report |
| Sai characteristic | COGS amount đúng nhưng market group thiếu | Derivation và correction/realignment phù hợp |
| Sai allocation | Rule/driver chọn sai receiver dù tổng cân | Xử lý run và nguồn theo quy trình |
| Khác valuation/model | Costing-based COGS khác actual FI | Bridge có căn cứ hoặc chọn báo cáo đúng mục đích |
| Sai dữ liệu tải/refresh | Report ngoài nguồn thiếu revaluation mới | Sửa pipeline/mapping và kiểm cutoff |
| Chưa giải thích được | Residual có danh sách dòng nhưng thiếu căn cứ | Giữ trạng thái cần điều tra, không tạo plug |

### Bước 7 — Xác minh sau xử lý theo đúng bản chất

Sửa report/filter: kiểm lại same journal population, không cần tạo posting mới.

Sửa characteristic: kiểm phân bổ lại giữa A/B/U và total không đổi nếu amount/account không đổi theo phương án.

Sửa amount/source: kiểm journal liên quan, reversal/correction và các bước downstream.

Sửa allocation: kiểm sender/receiver, từng account, amount và total; không chỉ nhìn U về 0.

Không chạy actual allocation/settlement lại chỉ vì một report chưa refresh. Phải đọc lịch sử run và cơ chế rerun của chức năng; không mặc định mọi lần chạy lại đều nhân đôi hoặc đều tự an toàn.

## 12. Dấu hiệu chẩn đoán nhanh

| Hiện tượng | Nơi nên kiểm trước | Kết luận cần tránh |
|---|---|---|
| Tổng named segments cao hơn GL | Unassigned/corporate, KPI scope và signs | GL chắc chắn thiếu expense |
| Doanh thu SD cao hơn actual P&L | Posting status, pro forma, cancellation, tax, cutoff | Tạo FI revenue bằng chênh ngay |
| Có COGS nhưng chưa có revenue cùng kỳ | Goods issue date, billing date và recognition process thực tế | Mọi margin âm tạm thời đều là lỗi |
| COGS gấp đôi sau triển khai split | Source debit, source offset và target accounts | Cost estimate tự tăng gấp đôi |
| Tổng profit đúng nhưng A/B sai | Characteristics, driver, receiver và thời điểm mapping | Tổng cân chứng minh từng segment đúng |
| Chi phí U chưa hết | Nguồn chưa phân loại, corporate policy, phần chưa phân bổ | U bắt buộc luôn bằng 0 |
| Dòng có customer/product nhưng không được xử lý làm reference | True/attributed assignment và function support | Có đặc tính nghĩa là true CO-PA object |
| Chỉnh customer group master nhưng kỳ cũ không đổi | Posted characteristics và phương án realignment | Master mới tự viết lại mọi lịch sử |
| Costing-based margin khác GL | Value-field mapping, valuation và timing | Đổi FI amount để bằng value field |
| Chỉ thay ledger mà margin đổi | Ledger-specific accounting/valuation và report scope | Phân khúc đã bị gán sai |
| Rerun chưa ra kết quả trên report | Test/live status, journals và refresh | Chạy actual thêm lần nữa ngay |
| Margin rate tổng khác cộng các rate chi tiết | Numerator/denominator và cách tổng hợp | Cộng phần trăm như amount |

Ma trận chỉ định hướng. Một hiện tượng có thể do nhiều nguyên nhân cùng lúc, nên mỗi khoản bridge vẫn cần bằng chứng ở dòng.

## 13. Hồ sơ kết quả đủ để bàn giao

Một kết quả kiểm tra nên có:

| Thành phần hồ sơ | Nội dung phải đọc được |
|---|---|
| Câu hỏi | Đối chiếu tầng lợi nhuận nào, theo market segment hay financial Segment? |
| Phạm vi | Hệ thống/release, company code, operating concern, kỳ/cutoff, ledger, currency và loại dữ liệu |
| Công thức | Revenue, deductions, COGS, allocations và các khoản ngoài scope; signs và hierarchy/tag/mapping |
| Danh sách nhóm | A/B và toàn bộ unassigned/corporate; định nghĩa characteristic và thời điểm |
| Số trước bridge | Lợi nhuận report và GL cùng các thành phần tạo nên, không chỉ residual ròng |
| Bridge | Từng khoản có dấu, amount, lý do, source references; bucket tránh đếm chồng |
| Nguồn doanh thu | Billing/FI/recognition journals và trạng thái, các correction/cancellation liên quan |
| Nguồn COGS | Goods issue, split/revaluation journals nếu có và account scope |
| Nguồn phân bổ | Actual run, sender/receiver, account, rule/driver và total |
| Xử lý characteristic | True/attributed, derivation, thay đổi master và lịch sử đã xử lý theo phương án |
| Kết quả sau xử lý | Phân khúc, account và total; chứng từ hoặc report đã xác minh lại |
| Giới hạn | Phần chưa có quyền đọc, chưa posted, chưa refresh hoặc ngoài phạm vi đã thử |

Ví dụ kết luận phù hợp cho ca chính:

> Trong M910 kỳ 10/N, actual ledger 0L và VND, net sales 1.900, COGS 1.200, shared expense 180 và corporate expense 20 cho profit 500. A/B sau assessment là 332/238; U là −70 gồm COGS chưa phân loại 50 và corporate 20. Tổng 500 khớp GL. Chưa kết luận characteristic của COGS 50 đã đúng trước khi hoàn tất truy nguồn và phương án xử lý được hỗ trợ.

Nếu đã xử lý nhánh characteristic, ghi rõ A/B/U mới 332/188/−20 và total500 không đổi. Không gọi đó là “đã tăng COGS B thêm 50” mà bỏ thông tin 50 được đưa ra khỏi U.

Nếu chỉ có test run allocation, ghi “kết quả mô phỏng” thay cho “actual expense đã được phân bổ”. Nếu chưa có journal FI của billing, không báo “revenue đã đối chiếu” từ net value bán hàng.

## 14. Bài tập thực hành

Các bài dưới đây là **những ca độc lập**. Đơn vị tiền được ghi riêng; không cộng dữ kiện giữa các bài. Tự giải trước khi xem mục 15.

### Bài 1 — Nhận định về mô hình và đường truy

Đánh dấu đúng hoặc sai và giải thích ngắn:

1. Profitability segment theo tổ hợp sản phẩm/khách hàng tự đồng nhất với trường financial Segment.
2. Margin analysis dùng account/journal information nên vẫn phải kiểm formula, ledger, currency và report scope.
3. Một billing document tồn tại luôn chứng minh revenue actual đã có ở FI.
4. Credit memo giảm giá luôn phải giảm COGS cùng số tiền.
5. COGS split có thể cần đọc source offset và target accounts để tính đúng cost thuần.
6. Dòng có attributed profitability characteristics luôn là true profitability account assignment cho mọi follow-on process.
7. Một phần corporate chưa phân bổ có thể được giữ ngoài named market segments theo quyết định thiết kế.
8. Realignment là cách tùy ý sửa amount, G/L account và mọi chiều tài chính của journal line.

### Bài 2 — Từ named segments về GL

Ca M951 dùng margin analysis, cùng actual kỳ, ledger và VND; đơn vị **triệu VND**. Có hai nhóm A/B và nhóm U. Không có thuế, tỷ giá, revaluation, return, predictive hoặc nghiệp vụ khác.

| Thành phần | A | B | U |
|---|---:|---:|---:|
| Doanh thu gộp | 600 | 400 | 0 |
| Giảm trừ | 20 | 10 | 0 |
| COGS | 350 | 230 | 30 |
| Shared expense nguồn | 0 | 0 | 100 |
| Corporate expense | 0 | 0 | 10 |

Actual assessment chuyển đủ shared100 từ U: credit sender −100 tại U, debit A60/B40. Corporate10 được giữ ở U; COGS30 chưa được phân loại.

Tính net revenue, lợi nhuận sau allocation A/B/U và toàn phạm vi. Báo cáo chỉ A+B cho bao nhiêu? Lập bridge về GL và giải thích vì sao không trừ thêm shared100 sau khi đã tính receiver expense.

### Bài 3 — COGS split và revaluation

Ca CS952 chỉ có net revenue actual 320 triệu VND và các dòng cost sau trong cùng scope:

- Original COGS source debit 200.
- Split source credit −200.
- Split target debits: material120, labor50, overhead30.
- Actual revaluation expense +10 đã được xác nhận hợp lệ.
- Không có account hoặc expense khác.

Tính COGS thuần và profit. Một report bỏ split source credit nhưng cộng original debit, target debits và revaluation sẽ cho cost/profit nào? Trước khi kết luận revaluation sai, cần đọc các reference và phạm vi nào?

### Bài 4 — Margin theo kỳ và credit memo không có return

Ca T953 là sell-from-stock đơn giản, đơn vị **triệu VND**:

- Goods issue kỳ 04/N có COGS140.
- Billing kỳ 05/N đã posted revenue220.
- Kỳ 05/N có credit memo giảm giá20 đã posted, không có hàng trả lại hoặc COGS reversal.
- Không thuế, tỷ giá, revenue recognition, accrual hoặc nghiệp vụ khác.

Tính profit từ các dòng thuộc kỳ 04, kỳ 05 và lũy kế hai kỳ. Vì sao không tự giảm COGS20 theo credit memo? Có thể chuyển GI date sang kỳ 05 chỉ để report từng kỳ trông cân đối không?

### Bài 5 — Đếm trùng overhead và đọc actual run

Ca A954 có primary overhead100 triệu VND tại cost center dùng chung, được actual assessment phân bổ A70/B30, credit sender −100. Không có chi phí khác trong bài.

Một report tính total overhead bằng primary100 + receiver debit70+30, bỏ credit sender. Tính số report đang báo và overhead thuần đúng trong phạm vi kín. Nêu những dữ kiện cần kiểm để biết A70/B30 đúng mục đích chứ không chỉ total đúng.

Sau đó người dùng nói report chưa hiển thị dữ liệu mới và muốn chạy actual lần nữa. Cần kiểm điều gì trước khi quyết định?

### Bài 6 — Costing-based bridge có hai nguyên nhân

Ca C955 cùng doanh thu và tập giao dịch, đơn vị **triệu VND**. Hai mô hình cùng net revenue760, không có chênh timing.

- Costing-based: COGS valuation450, overhead value field60.
- GL: actual COGS480, overhead expense75.
- Đã có bằng chứng rằng COGS khác cơ sở valuation30, overhead15 chưa nằm trong phạm vi value fields của report costing-based.
- Không có nguyên nhân khác.

Tính profit mỗi bên và lập bridge theo hai khoản riêng. Vì sao không chỉ ghi “profit khác45 do mô hình” mà không tách nguyên nhân? Có được sửa FI xuống theo các value fields để khớp không?

### Bài 7 — Phân loại lại nhưng không thay total

Ca R956 có lợi nhuận sau allocation: A210, B150, U−60 triệu VND. U gồm COGS40 chưa phân loại và corporate expense20 được duyệt giữ U. Điều tra chứng minh COGS40 thuộc B; amount/account đúng, phương án sửa characteristic được xác nhận phù hợp và đã hoàn tất.

Tính profit mới A/B/U, named total và total công ty. Người dùng muốn ghi thêm COGS40 trên B nhưng không đưa 40 khỏi U. Nếu làm vậy, profit toàn công ty bị sai bao nhiêu?

Nêu khác biệt giữa sửa rule/master cho posting mới với cập nhật historical profitability characteristics.

### Bài 8 — Tỷ suất và bridge có dấu

Ca P957 chỉ có hai named segments, mọi số bằng triệu VND:

- A: net revenue200, COGS120, allocation expense40.
- B: net revenue800, COGS600, allocation expense120.
- Không có U hoặc khoản khác; các chi phí đã là số thuần sau xử lý đầy đủ.

Tính profit và margin rate từng segment, profit và rate toàn phạm vi. Một người cộng hai margin rates để báo rate tổng; sai ở đâu?

Trong một ca bridge riêng, report profit cao hơn GL70 nhưng điều tra thấy revenue report cao hơn GL100 và expense report cao hơn GL30. Hãy kiểm công thức delta profit và giải thích vì sao không nên tìm duy nhất một expense70 bị thiếu.

## 15. Đáp án để tự đối chiếu

### Đáp án bài 1

1. **Sai.** Market segment là tổ hợp đặc tính CO-PA; financial Segment là chiều báo cáo khác. Cần mapping/phạm vi cụ thể nếu so chúng.
2. **Đúng.** Dữ liệu account-based hỗ trợ truy nguyên nhưng không làm mọi report cùng thước đo.
3. **Sai.** Cần kiểm posting status, accounting relevance và journal reference. Billing chưa post hoặc không liên quan accounting không phải revenue actual theo giả định chung.
4. **Sai.** Price-only credit có thể giảm revenue mà không có return logistics hay COGS reversal.
5. **Đúng.** Bỏ source credit có thể nhân đôi COGS; chỉ chọn source sau split cũng có thể bỏ chi tiết target cần tính.
6. **Sai.** Cần account assignment category và hỗ trợ chức năng; attributed characteristics chủ yếu phục vụ reporting.
7. **Đúng.** Phần này phải được giữ trong bridge nếu so tổng P&L rộng hơn named segments.
8. **Sai.** Chỉ các characteristics và phạm vi được hỗ trợ mới được xử lý; không dùng realignment để sửa tùy ý amount/account hoặc các chiều bị giới hạn.

### Đáp án bài 2

| Chỉ tiêu | A | B | U | Tổng |
|---|---:|---:|---:|---:|
| Net revenue | 580 | 390 | 0 | 970 |
| COGS | 350 | 230 | 30 | 610 |
| Shared expense thuần sau allocation | 60 | 40 | 100 − 100 = 0 | 100 |
| Corporate expense | 0 | 0 | 10 | 10 |
| Profit | **170** | **120** | **−40** | **250** |

Named total A+B là 290. Bridge: 290 − COGS unassigned30 − corporate10 =250.

GL profit cùng scope là 1.000−30−610−100−10=250. Residual bằng0. Không trừ shared100 thêm vì expense A60/B40 đã bao gồm toàn bộ phần phân bổ; primary và credit tại U có tác động thuần0. Trừ thêm100 sẽ cho profit150, thấp sai100.

### Đáp án bài 3

```text
COGS đúng = 200 − 200 + 120 + 50 + 30 + 10 = 210
Profit đúng = 320 − 210 = 110

COGS report sai = 200 + 120 + 50 + 30 + 10 = 410
Profit report sai = 320 − 410 = −90
```

Report sai làm cost cao hơn200 và profit thấp hơn200 do bỏ split offset. Revaluation10 không phải nguyên nhân của sai lệch200 này.

Cần đọc original GI/journal, split journal và source/target mapping, actual revaluation run/reference, ledger, posting period, currency, characteristic và trạng thái actual. Không xóa revaluation10 chỉ vì report cho margin âm; phải sửa cách chọn/cộng các dòng và kiểm riêng tính hợp lệ10 theo bằng chứng.

### Đáp án bài 4

| Kỳ | Net revenue | COGS | Profit |
|---|---:|---:|---:|
| 04/N | 0 | 140 | −140 |
| 05/N | 220 − 20 = 200 | 0 | +200 |
| Hai kỳ | 200 | 140 | **60** |

Credit memo20 là giảm giá theo dữ kiện, không có hàng nhập lại hoặc COGS reversal. Không tự tạo giảm cost20. Nếu thực tế có return, phải có chứng từ logistics/accounting và valuation liên quan để đưa vào.

Không chuyển GI date chỉ để làm báo cáo cân hơn. Việc ghi nhận/điều chỉnh kỳ phải theo nghiệp vụ và chính sách được duyệt; ca đã nêu không có revenue recognition/accrual nên không tự thêm.

### Đáp án bài 5

Report đang báo 100+70+30=200. Overhead thuần của phạm vi kín là100−100+70+30=100. Chi phí bị đếm dư100 do bỏ credit sender.

Để xác nhận A70/B30, đọc source scope, cycle/segment, rule/driver hoặc fixed portions, receiver characteristics, account/category, kỳ/ledger/currency và journal reference của actual run. Total100 đúng không chứng minh tỷ lệ70/30 đúng.

Trước rerun, đọc test/live status, run ID, chứng từ đã tạo, source/rule có thay đổi không, refresh/cutoff của report, downstream processing và cơ chế rerun/reversal của chính chức năng. Không giả định một lần actual nữa chắc chắn an toàn hoặc chắc chắn luôn nhân đôi.

### Đáp án bài 6

```text
Costing-based profit = 760 − 450 − 60 = 250
GL profit           = 760 − 480 − 75 = 205

Bridge:
250 − (480 − 450) − (75 − 60)
= 250 − 30 − 15
= 205
```

Chênh45 gồm30 khác COGS valuation và15 overhead ngoài phạm vi report costing-based. Hai nguyên nhân có nguồn và hướng xử lý khác nhau. Ghi chung “do mô hình” không đủ để tái hiện và đánh giá report có phù hợp mục đích actual P&L hay không.

Không sửa FI actual để đi theo value fields. Nếu report cần actual profit, dùng nguồn/bridge thích hợp hoặc xử lý mapping/valuation đúng quy trình sau khi xác nhận thiết kế.

### Đáp án bài 7

| Nhóm | Trước | Tác động phân loại COGS40 | Sau |
|---|---:|---:|---:|
| A | 210 | 0 | 210 |
| B | 150 | −40 | 110 |
| U | −60 | +40 | −20 |
| Tổng | **300** | **0** | **300** |

Named total mới là320, cộng U−20 bằng300. Không phân bổ corporate20 tiếp nếu quyết định giữ U vẫn có hiệu lực.

Ghi thêm COGS40 ở B mà giữ nguyên U sẽ làm profit total giảm sai40, từ300 xuống260. Đúng bản chất chỉ là thay cách phân loại của cost đã có.

Rule/master sửa cho posting mới không tự viết lại mọi historical characteristic. Cần phương án correction/realignment được hỗ trợ, phạm vi lựa chọn và dấu vết; phải kiểm giới hạn trước khi cập nhật lịch sử.

### Đáp án bài 8

```text
Profit A = 200 − 120 − 40 = 40
Rate A = 40 / 200 = 20%

Profit B = 800 − 600 − 120 = 80
Rate B = 80 / 800 = 10%

Total profit = 40 + 80 = 120
Total net revenue = 200 + 800 = 1.000
Total rate = 120 / 1.000 = 12%
```

20%+10%=30% không phải rate tổng. Cũng không dùng average đơn giản15% vì hai phân khúc có doanh thu khác nhau. Tỷ suất chung phải tính lại từ tổng numerator/denominator trong cùng phạm vi.

Ở bridge riêng:

```text
Delta profit = Delta revenue − Delta expense
             = 100 − 30 = 70
```

Residual70 là tác động ròng của hai sai khác, không chứng minh một expense70 bị thiếu. Cần xử lý/explain revenue100 và expense30 theo nguồn riêng; một bút toán plug70 có thể che cả hai và làm dữ liệu sai.

## 16. Những câu hỏi chốt trước khi nghiệm thu

Một kết quả truy nguyên có căn cứ cần trả lời được:

- “Phân khúc” là chiều nào, định nghĩa A/B và phần ngoài A/B ra sao?
- Đang đọc margin analysis, costing-based CO-PA hay report ngoài nguồn; actual có bị lẫn predictive/plan không?
- KPI đã bao gồm đúng revenue deductions, COGS components, revaluation, allocations và corporate scope chưa?
- Revenue đã có journal thực, COGS đã được tính net cùng split offsets và các điều chỉnh thuộc kỳ chưa?
- Allocation có đủ sender credit, receiver debit và rule/driver đúng không?
- Characteristic là true hay attributed; thiếu dữ liệu là lỗi derivation hay phần chưa phân chi tiết có chủ đích?
- Mọi khoản bridge có source reference và tránh đếm chồng chưa?
- Sau xử lý, từng phân khúc và tổng GL có thay đổi đúng bản chất, đúng phạm vi đã được kiểm tra không?

Từ một subtotal lợi nhuận chỉ có thể kết luận khi đã giải thích được các dòng doanh thu, giá vốn, expense và đặc tính tạo nên nó. Dấu vết về journal entry, chứng từ nguồn và actual run giúp phân biệt thay đổi kinh tế với thay đổi cách phân loại, từ đó xử lý chênh lệch đúng lớp.
