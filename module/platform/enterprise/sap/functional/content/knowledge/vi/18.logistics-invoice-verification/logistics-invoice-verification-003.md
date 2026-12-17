# Phân tích account assignment cùng dữ liệu thuế trong invoice verification

## 1. Mục tiêu và phạm vi

Một hóa đơn có tổng tiền và thuế tính đúng vẫn có thể ghi chi phí vào sai bộ phận. Ngược lại, hóa đơn có đúng cost center nhưng tax code sai có thể làm thuế đầu vào hoặc chi phí sai. Trong Logistics Invoice Verification, hai nhóm dữ liệu phải được kiểm tra cùng chuỗi chứng từ, nhưng không dùng nhóm này thay quyết định của nhóm kia.

Bài giúp người học trả lời ba câu hỏi:

1. **Giá trị đi đâu?** G/L account, cost center, internal order, WBS hoặc asset nào nhận giá trị?
2. **Giá trị ghi lúc nào?** Tại goods receipt, service acceptance hay invoice receipt?
3. **Thuế xử lý thế nào?** Tax base, tax code, tax amount và phần không khấu trừ đi vào những dòng nào?

Sau bài, bạn có thể đọc account assignment từ PO và chứng từ nhận/nghiệm thu; phân tích single/multiple assignment; xác định tác động của valuated và non-valuated GR; kiểm tra phân bổ invoice từng phần; tính thuế giả lập; đọc simulation và đối chiếu accounting document.

Bài không có bộ tình huống bắt buộc. Các mã, giá trị và thuế suất dưới đây được đặt riêng cho đào tạo. Mức 10%, 5% và tỷ lệ khấu trừ của ví dụ chỉ dùng để kiểm chứng cơ chế, không phải kết luận thuế cho một giao dịch thực tế. Khi triển khai, dùng tax code và treatment được chủ kế toán/thuế xác nhận cho đúng company code, quốc gia, giao dịch và thời điểm.

Các hướng dẫn là kịch bản thực hành, không xác nhận đã chạy trên một hệ thống SAP cụ thể. Phải ánh xạ dữ liệu thật, chọn đúng ứng dụng/release và dùng môi trường thử được phép trước khi tạo chứng từ.

## 2. Hai chiều kiểm tra cần tách

| Dữ liệu | Câu hỏi chính | Ví dụ |
|---|---|---|
| Account assignment category | Loại đối tượng nhận giá trị là gì? | Cost center, asset, order, project |
| G/L account | Bản chất tài khoản là gì? | Chi phí vật tư tiêu dùng, dịch vụ, tài sản |
| Account assignment object | Đối tượng nào chịu chi phí/giá trị? | CC-A, CC-B, order, WBS |
| Distribution | Một item được chia ra sao? | 60% CC-A và 40% CC-B |
| Valuation class | Vật tư thuộc nhóm xác định tài khoản tự động nào? | Nhóm tài khoản tồn kho theo cấu hình |
| Tax code | Quy tắc xử lý thuế nào được áp dụng? | Mã input tax đã cấu hình |
| Tax base | Giá trị cơ sở tính thuế | Net 10.000.000 ở ca đơn giản |
| Tax amount | Tiền thuế của nhóm tương ứng | 1.000.000 với rate giả lập 10% |
| Deductibility | Thuế được tách khấu trừ hay ghi nhận cách khác? | Khấu trừ 800.000, không khấu trừ 200.000 |
| Gross amount | Tổng nghĩa vụ với nhà cung cấp trong ca | 11.000.000 = net + thuế |

G/L account không phải cost center. Category K không phải tax code. Tax code không quyết định bộ phận sử dụng dịch vụ. Account assignment cũng không chứng minh hóa đơn đáp ứng điều kiện thuế.

Chuỗi cần đọc là **PO → nhận hàng/nghiệm thu → invoice logistics → accounting document → báo cáo đối tượng và công nợ**. Ở mỗi cấp, ghi dữ liệu được đề xuất, được sao chép, được phép thay đổi và dữ liệu thực tế đã lưu.

SAP mô tả PO có account assignment cho các trường hợp như vật tư mua để tiêu dùng hoặc dịch vụ; thời điểm ghi giá trị phụ thuộc valuated/non-valuated GR. Xem [SAP Help — Invoices for Purchase Orders with Account Assignment](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/d339b953495bb44ce10000000a174cb4.html).

Simulation cân Nợ/Có chưa chứng minh đúng nghiệp vụ. Chi phí ghi hết vào CC-B thay vì CC-A vẫn có thể cân. Thuế chuyển từ deductible sang non-deductible có thể giữ nguyên gross payable nhưng làm sai chi phí và tax account. Vì vậy, phải đọc từng dòng và từng đối tượng.

## 3. Account assignment từ dữ liệu nguồn

### 3.1. Category, G/L và đối tượng

Các category thường gặp có K cho cost center, A cho asset, F cho order và P cho project trong các quy trình hỗ trợ. Field bắt buộc và khả năng dùng category phụ thuộc cấu hình, item category và app. Không coi một danh sách mã là bằng chứng mọi ứng dụng hỗ trợ cùng phạm vi.

Với PO item gán cost center, đọc:

1. PO và số dòng thật.
2. Account assignment category.
3. G/L account.
4. Cost center, controlling/company context và thời hạn hợp lệ.
5. Single hay multiple assignment.
6. Số thứ tự assignment và cơ sở chia.
7. Lượng, tỷ lệ hoặc giá trị từng dòng.
8. Đối tượng bổ sung/suy ra và trạng thái chặn liên quan.
9. Phê duyệt PO và lịch sử thay đổi.
10. Các GR, service entry sheet và invoice đã có.

Nếu là asset, cần đúng asset/subnumber và company code. Nếu là order/WBS, kiểm tra trạng thái và khả năng nhận giá trị. Không nhập một cost center bất kỳ chỉ để vượt lỗi “thiếu đối tượng”.

### 3.2. Account assignment không phải valuation class

Một PO hàng tồn kho có thể không có category tiêu dùng trên dòng, nhưng tài khoản vẫn được xác định qua dữ liệu định giá/cấu hình. PO tiêu dùng có cost center có thể ghi thẳng chi phí.

Không thêm K vào hàng tồn chỉ vì muốn thấy cost center trong simulation; thao tác đó có thể đổi nghiệp vụ mua tồn thành tiêu dùng. Không đổi valuation class để phân bổ dịch vụ sang bộ phận khác.

Cần xác định mục đích mua trước: tồn kho, tiêu dùng, dự án hay tài sản. Invoice verification kiểm tra tính nhất quán của quyết định đó; không tự thiết kế lại mục đích mua tại lúc nhập hóa đơn.

### 3.3. Valuated GR và non-valuated GR

| Thiết kế item | Tại GR/acceptance theo mô hình đơn giản | Tại invoice receipt |
|---|---|---|
| Account assignment, valuated GR | Đã ghi vào đối tượng/G/L và đối ứng GR/IR | Đối ứng GR/IR, AP, thuế, chênh nếu có |
| Account assignment, non-valuated GR | Receipt theo logistics, không ghi giá trị GR | Giá trị invoice vào đối tượng theo dữ liệu hợp lệ |
| Không có GR theo thiết kế | Không có bút toán GR | Invoice ghi theo assignment và kiểm soát áp dụng |
| Hàng tồn kho định giá | Tồn và GR/IR theo quy tắc material | GR/IR, AP, thuế/chênh theo cấu hình |
| Service | Phụ thuộc loại service và thiết kế acceptance | Không áp máy móc classic service cho lean service |

GR-based IV không đồng nghĩa valuated GR. Một chỉ báo xác định cơ sở kiểm tra invoice; chỉ báo kia liên quan giá trị kế toán tại GR. Phải đọc riêng cả hai, cùng invoice receipt và service-related indicators nếu áp dụng.

SAP có các thiết kế multiple account assignment với GR định giá hoặc không định giá trong phạm vi được hỗ trợ, đồng thời có giới hạn thay đổi sau khi đã có giao dịch. Xem [SAP Help — Entering Account Assignments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/b47db65334e6b54ce10000000a174cb4.html).

### 3.4. Multiple account assignment và invoice từng phần

Một item có thể chia cho nhiều đối tượng theo quantity, percentage hoặc amount theo chức năng hỗ trợ. Tổng 100% là điều kiện số học, chưa chứng minh đúng bộ phận: 60/40 và 40/60 cùng bằng 100 nhưng khác kết quả.

Đọc cả distribution type và partial invoice rule. Một hóa đơn nhỏ hơn giá trị PO có thể phân bổ theo tỷ trọng hoặc lần lượt làm đầy từng assignment tùy thiết kế. Không nhân mọi invoice với tỷ lệ PO trước khi xác nhận quy tắc.

Giới hạn sửa khác nhau theo lịch sử. Có thể thay distribution trong một số trường hợp nhưng không được tùy ý đổi category hoặc đối tượng đã chịu giá trị. Nếu PO sai sau GR/IV, dùng quy trình sửa được hỗ trợ, có phê duyệt; không dùng payload API để vượt field bị khóa trên UI.

API supplier invoice của SAP nêu account assignment data chỉ cần trong những trường hợp nhất định và có yêu cầu khớp dữ liệu nguồn khi truyền không cần thiết. Xem [SAP Help — Account Assignment Data](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91af7f8d3acd47da90d33aaacfcd0d59/ef7104e005de46de830764293c15d1eb.html).

## 4. Tax data ở header và item

### 4.1. Không đọc tax code như một rate đơn lẻ

Một code có thể điều khiển rate, tài khoản, deductible/non-deductible và quy trình liên quan. Hai code cùng rate chưa chắc tạo cùng bút toán hoặc báo cáo.

Kiểm tra company code/country context, tax procedure, code, hiệu lực, base, amount, phần khấu trừ, phần không khấu trừ, jurisdiction nếu áp dụng, tax date theo đúng chức năng và currency.

Bài không xác nhận điều kiện khấu trừ thực tế. Chủ thuế xác nhận treatment; Functional kiểm chứng code/cấu hình tạo kết quả đã phê duyệt.

### 4.2. Dữ liệu được đề xuất vẫn phải kiểm tra

Trong một số luồng nhập, SAP đề xuất tax code từ PO item hoặc G/L và có thể cho sửa. Đề xuất không chứng minh mã chắc chắn phù hợp hóa đơn.

SAP mô tả nhập tax ở header/item, Calculate Tax hoặc amount nhập, và kiểm tra khi simulate/post. Nếu base sai, cần sửa nguồn item/amount/code thay vì ép tax base tổng. Xem [SAP Help — Entering Tax Data](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/0370b6531de6b64ce10000000a174cb4.html).

Không đổi tax code chỉ để balance về 0. Nếu nhà cung cấp khai khác PO, ghi sai lệch và xin xác minh treatment/giá trị.

### 4.3. Header tax summary phải khớp item

Một invoice có nhiều code phải tổng hợp đúng từng nhóm. Net 8.000.000 ở rate giả lập 10% và net 2.000.000 ở rate 5% tạo tax 800.000 và 100.000, tổng 900.000; không phải 10% của toàn bộ 10.000.000.

Khóa nhóm có thể gồm code/country/jurisdiction/date theo quy trình. API khác nhau có yêu cầu và mức hỗ trợ khác nhau. Một field TaxDeterminationDate ở node/release này có thể không dùng trong khi service khác hỗ trợ. Tra đúng schema/release; không suy từ tên trường.

### 4.4. Thuế không khấu trừ liên quan trực tiếp giá trị gán

Phần không khấu trừ có thể được phân phối vào item hoặc ghi riêng theo cấu hình. Khi phân bổ vào chi phí, giá trị cost center lớn hơn net được gán.

SAP mô tả nhiều cách xử lý non-deductible taxes, gồm distribution vào invoice items hoặc dòng riêng. Không coi toàn bộ tax amount luôn đi vào deductible input tax account. Xem [SAP Help — Posting Taxes](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/0970b6531de6b64ce10000000a174cb4.html).

Trong ca đơn giản: **giá trị chịu bởi đối tượng = net được gán + phần non-deductible được phân bổ**. Nếu có chi phí khác, phải tách và nêu phạm vi; các ví dụ dưới không có thành phần khác.

## 5. Bộ dữ liệu thực hành và giả định

### 5.1. Ca A — mua tiêu dùng, GR không định giá

| Trường | Dữ liệu minh họa |
|---|---|
| Company code | CINV, cần ánh xạ mã thật |
| Controlling context | Có hai cost center hợp lệ CC-A và CC-B |
| Nhà cung cấp | NCC-IV03, dữ liệu đào tạo |
| Tham chiếu PO | PO-AA03, lưu số thật do hệ thống cấp |
| Item | 10, mua vật tư tiêu dùng, không tăng tồn được định giá |
| Account assignment category | K theo cấu hình đào tạo |
| G/L | TK_CP_TIEUDUNG, nhãn tài khoản chi phí minh họa |
| Quantity | 100 EA |
| Net unit price | 100.000 VND/EA, price unit 1 |
| Net order/invoice | 10.000.000 |
| Assignment 1 | CC-A 60% |
| Assignment 2 | CC-B 40% |
| GR | Đã có receipt hợp lệ, chọn GR Non-Valuated theo thiết kế |
| Invoice | IV-AA03 cho đủ 100 EA, net 10.000.000 |
| Tax treatment | Giả lập 10%, deductible hoàn toàn ở ca A |
| Gross payable | 11.000.000 VND |
| Thời điểm | Trong một kỳ mở, không thay tỷ lệ/giá xen giữa |
| Không có | Discount, freight, withholding, FX, rounding difference |

Receipt dùng chứng minh hàng/nhu cầu đã được tiếp nhận theo quy trình; non-valuated không có nghĩa khỏi kiểm tra quantity. Nếu hệ thống yêu cầu GR-based IV, phải có đúng receipt được phép để invoice; không bỏ chỉ báo chỉ vì đang học account assignment.

Tax code trong bài gọi **THUE-D10**, chỉ là nhãn mô tả. Không coi đó là mã có sẵn, mã có độ dài hợp lệ hoặc một thuế suất luật định. Trước chạy, ánh xạ sang tax code test thực đã cấu hình đúng tính chất và rate.

### 5.2. Các ca riêng không cộng dồn

| Ca | Khác biệt | Mục đích |
|---|---|---|
| A | Non-valuated GR, deductible 100% | Đọc phân bổ net và tax riêng tại IV |
| B | Cùng net/rate nhưng chỉ deductible 80% | Thấy non-deductible 20% làm tăng chi phí nếu cấu hình phân phối |
| C | Valuated GR, deductible hoàn toàn | So thời điểm chi phí ở GR với IV |
| D | Invoice từng phần 4.000.000 rồi 6.000.000 | So proportional với progressive fill-up |
| E | Hai item/rate giả lập 10% và 5% | Kiểm tra tax base từng code |
| F | Full non-deductible, phân phối vào item | Kiểm tra cost object nhận cả tax |
| G | Sai assignment/tax code/payload | Ca âm, không hạch toán cố ý sai vào bộ chính |
| H | Credit memo/correction có tham chiếu | Theo dõi việc sửa đúng chứng từ, không ghi thêm chi phí |

Mỗi ca phải có dữ liệu độc lập hoặc được reset theo thủ tục kiểm thử đã được phép. Không post A rồi post B trên cùng PO như thể đó là một hóa đơn thứ hai hợp lệ cho cùng 100 EA.

Nếu không có môi trường tax test tương ứng, chỉ làm phép tính và đọc tài liệu; ghi chưa thực thi. Không tạo mã thuế mới trong cấu hình dùng chung chỉ để có ví dụ.

### 5.3. Nhãn tài khoản

| Nhãn | Vai trò |
|---|---|
| TK_CP_TIEUDUNG | Chi phí mua tiêu dùng gán CC-A/CC-B |
| TK_GRIR | Tài khoản trung gian hàng nhận/hóa đơn |
| TK_THUE_KHAUTRU | Thuế đầu vào được xử lý khấu trừ theo cấu hình giả lập |
| TK_THUE_KHONGKHAUTRU | Chỉ dùng nếu thiết kế ghi riêng, không dùng đồng thời với toàn bộ phân phối vào item |
| TK_PHAITRA | Khoản phải trả supplier qua subledger/reconciliation account thực |
| TK_TON | Chỉ dành cho một ca mua tồn kho riêng nếu có |

Các nhãn không phải số tài khoản chuẩn quốc gia hay SAP. Cần ghi G/L thật, company code, currency và các đối tượng liên quan khi chạy. Không post trực tiếp vào reconciliation G/L để thay supplier item.

## 6. Ca A: đối chiếu account assignment và thuế deductible hoàn toàn

### 6.1. Đọc trước khi nhập invoice

Mở đúng PO-AA03/item 10 và lưu:

- Net 10.000.000, quantity 100 EA.
- K và TK_CP_TIEUDUNG.
- CC-A 60%, CC-B 40%.
- Đúng người phê duyệt/tỷ lệ cuối cùng.
- GR Non-Valuated theo ca, receipt 100 EA hợp lệ.
- Đã invoice bao nhiêu, còn đủ quantity/value cho lần này không.
- Tax code được đề xuất và treatment đã xác nhận.
- Supplier/company code, currency và kỳ.

Nếu PO đang chia 50/50 mà hồ sơ kỳ vọng 60/40, không tiếp tục dùng bảng số chuẩn để nghiệm thu. Xác minh bản được duyệt và chọn quy trình sửa đúng; không sửa invoice tùy ý để che PO sai.

### 6.2. Phép tính

Net phân bổ:

- CC-A: 10.000.000 × 60% = 6.000.000.
- CC-B: 10.000.000 × 40% = 4.000.000.

Thuế giả lập:

- Base = 10.000.000.
- Tax = 10.000.000 × 10% = 1.000.000.
- Deductible = 1.000.000.
- Non-deductible = 0.
- Gross = 10.000.000 + 1.000.000 = 11.000.000.

Tax base trong ca là net, không phải gross 11.000.000. Nếu tính 10% của gross rồi cộng tiếp, kết quả sẽ vượt ca. Với dữ liệu thật có inclusive pricing hoặc các điều kiện đặc biệt, phải dùng mô hình đã cấu hình, không áp công thức ca này.

### 6.3. Simulation kỳ vọng tại invoice

Vì GR không định giá, invoice mới ghi giá trị chi phí của ca:

| Dòng | Nợ | Có | Đối tượng |
|---|---:|---:|---|
| TK_CP_TIEUDUNG | 6.000.000 | | CC-A |
| TK_CP_TIEUDUNG | 4.000.000 | | CC-B |
| TK_THUE_KHAUTRU | 1.000.000 | | Theo cấu hình tax, không mặc định phải gán CC |
| Supplier payable | | 11.000.000 | NCC-IV03 |
| Tổng | 11.000.000 | 11.000.000 | |

Không tự chia 1.000.000 deductible tax vào chi phí CC-A/CC-B. Nếu system có bổ sung profit center/segment hoặc tax split khác, cần đọc ý nghĩa thực tế, không buộc số dòng phải đúng bốn như bảng.

Nếu screen account assignment trình net 6/4 nhưng FI expense ra 6,6/4,4, có thể tax đang non-deductible hoặc dữ liệu khác ca. Cần truy tax code/treatment trước khi kết luận phân bổ sai.

### 6.4. Đọc sau post

Sau khi được phép post:

1. Mở lại logistics invoice, ghi số/năm thật.
2. Truy accounting document/journal entry.
3. Xác nhận payable 11.000.000, chưa có payment trong bài.
4. Kiểm tra expense tổng 10.000.000.
5. Kiểm tra CC-A 6.000.000, CC-B 4.000.000.
6. Kiểm tra tax deductible 1.000.000, base/code/currency đúng.
7. Kiểm tra PO history chỉ có một lần invoice cho ca.
8. Đối chiếu cost center actual với scope và thời điểm phù hợp.
9. Không có stock tăng ngoài mục đích mua tiêu dùng.
10. Không có GR/IR chờ đối ứng không thuộc thiết kế ca.

Lưu receipt, PO và approval như bằng chứng nguồn. Một invoice posted nhưng payment blocked vẫn có AP cần đối chiếu; blocked không có nghĩa chưa hạch toán.

## 7. Ca B: thuế deductible một phần và phân phối phần còn lại

### 7.1. Treatment được giả định

Dùng bộ riêng, không tiếp tục post thêm trên ca A:

- Net 10.000.000, rate giả lập 10%, tax 1.000.000.
- Deductible 80% của tax = 800.000.
- Non-deductible 20% của tax = 200.000.
- Cấu hình giả định phân phối non-deductible vào invoice expense items.
- Non-valuated GR để tập trung giá trị tại IV.
- Tỷ lệ net và phần được phân phối là CC-A 60%, CC-B 40%.
- Supplier gross vẫn 11.000.000.

80% là phần của tax amount, không phải giảm net thành 80% hoặc chỉ trả supplier 80% gross.

### 7.2. Giá trị chịu của từng đối tượng

| Thành phần | CC-A 60% | CC-B 40% | Tổng |
|---|---:|---:|---:|
| Net | 6.000.000 | 4.000.000 | 10.000.000 |
| Non-deductible tax phân phối | 120.000 | 80.000 | 200.000 |
| Tổng expense | 6.120.000 | 4.080.000 | 10.200.000 |

Phần deductible 800.000 được đọc trên tax account theo cấu hình. Đối ứng:

| Dòng | Nợ | Có |
|---|---:|---:|
| Chi phí CC-A | 6.120.000 | |
| Chi phí CC-B | 4.080.000 | |
| Thuế deductible | 800.000 | |
| Supplier payable | | 11.000.000 |
| Tổng | 11.000.000 | 11.000.000 |

Đối chiếu: expense 10.200.000 + tax deductible 800.000 = payable 11.000.000. Tax total vẫn 1.000.000, gồm 800.000 tách riêng và 200.000 đã nằm trong expense. Không cộng thêm tax total 1.000.000 lên expense 10.200.000 để báo payable 11.200.000.

### 7.3. Nếu cấu hình ghi non-deductible riêng

Một phương án khác có thể ghi net expense 10.000.000, tax deductible 800.000 và non-deductible 200.000 vào tài khoản riêng theo cấu hình. Bảng expense 6.120.000/4.080.000 khi đó không còn là kỳ vọng máy móc.

Đọc treatment thực, tax procedure và dòng kế toán. Không vừa phân phối đủ 200.000 vào item vừa ghi thêm 200.000 ở tài khoản riêng. Nếu tài khoản riêng cần đối tượng CO theo cấu hình, xác nhận nguồn gán của nó; không tự cho rằng tax line luôn không có đối tượng.

### 7.4. Nhánh F: toàn bộ tax không khấu trừ

Ca riêng: cùng net/rate, toàn bộ 1.000.000 non-deductible và phân phối vào expense:

- CC-A: 6.000.000 + 600.000 = 6.600.000.
- CC-B: 4.000.000 + 400.000 = 4.400.000.
- Tổng expense = 11.000.000.
- Tax deductible riêng = 0.
- Supplier payable = 11.000.000.

Tổng payable không đổi giữa A, B, F trong giả định. Thành phần Nợ thay đổi. Đó là lý do chỉ so supplier gross không phát hiện tax treatment sai.

## 8. Ca C: cùng invoice nhưng GR đã định giá

### 8.1. Chi phí đã được ghi ở GR

Dùng PO/bộ riêng có K và 60/40, valuated GR hợp lệ, net GR 10.000.000. Ca giữ tax deductible hoàn toàn tại invoice và không có chênh giá/quantity.

Bút toán kinh tế minh họa tại GR:

| Dòng GR | Nợ | Có |
|---|---:|---:|
| Chi phí CC-A | 6.000.000 | |
| Chi phí CC-B | 4.000.000 | |
| GR/IR | | 10.000.000 |

Tại invoice:

| Dòng IV | Nợ | Có |
|---|---:|---:|
| GR/IR | 10.000.000 | |
| Thuế deductible | 1.000.000 | |
| Supplier payable | | 11.000.000 |

Sau GR/IV, expense toàn chuỗi vẫn 10.000.000, không phải 20.000.000. Tax 1.000.000, AP 11.000.000 và GR/IR của phần khớp về 0.

Nếu invoice có price variance, phần chênh phải được phân tích theo quy tắc của item/assignment. Không giả định mọi dòng Nợ tại invoice đều là chi phí mới của toàn amount.

### 8.2. Điều khác ca A

| Chỉ tiêu | A: non-valuated GR | C: valuated GR |
|---|---|---|
| Expense ở GR | 0 trong ca | 10.000.000 |
| Expense net ở IV | 10.000.000 | Không ghi lại nguyên net nếu khớp |
| GR/IR | Theo thiết kế ca không có giá trị GR | Tạo ở GR, đối ứng ở IV |
| Tax deductible của IV | 1.000.000 | 1.000.000 |
| AP sau IV | 11.000.000 | 11.000.000 |
| Expense cuối chuỗi | 10.000.000 | 10.000.000 |

Đừng đòi cùng hình dạng accounting document ở IV để kết luận hai invoice đúng. Phải xem lịch sử của từng ca.

Ca thuế không khấu trừ với valuated GR có thể ảnh hưởng định giá/receipt và phân bổ theo cấu hình riêng. Bài không lấy bảng B non-valuated áp trực tiếp lên GR C; cần xác lập kỳ vọng end-to-end riêng nếu dự án triển khai tổ hợp đó.

## 9. Ca D: partial invoice và phân bổ qua nhiều kỳ ghi nhận

### 9.1. Đừng suy invoice từng phần luôn chia theo tỷ lệ

Dùng PO net 10.000.000, assignment capacity CC-A 6.000.000 và CC-B 4.000.000. Hai invoice riêng có net 4.000.000 rồi 6.000.000; tax giả lập 10%, deductible hoàn toàn.

Có hai thiết kế phân bổ để so, chạy trên bộ dữ liệu riêng:

- Phân bổ từng invoice theo tỷ trọng 60/40.
- Lần lượt làm đầy assignment theo thứ tự được cấu hình.

SAP mô tả Partial Invoice rule có thể phân phối hoặc ghi lần lượt vào các account assignment items. Cần đọc rule của PO thực, không lấy rule của một PO khác. Xem [SAP Help — Specifying Multiple Account Assignments](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/ec7db65334e6b54ce10000000a174cb4.html).

### 9.2. Nhánh proportional theo 60/40

| Invoice | Net | CC-A | CC-B | Tax | Gross |
|---|---:|---:|---:|---:|---:|
| Lần 1 | 4.000.000 | 2.400.000 | 1.600.000 | 400.000 | 4.400.000 |
| Lần 2 | 6.000.000 | 3.600.000 | 2.400.000 | 600.000 | 6.600.000 |
| Lũy kế | 10.000.000 | 6.000.000 | 4.000.000 | 1.000.000 | 11.000.000 |

Mỗi invoice có reference supplier khác theo bộ thử để không tạo lỗi trùng ngoài mục tiêu. Không chia một invoice thực thành hai bản chỉ để lách phê duyệt; đây là hai đợt invoice của tình huống đào tạo.

### 9.3. Nhánh progressive fill-up

Giả định assignment 1 CC-A được ghi đầy 6.000.000 trước, sau đó CC-B:

| Invoice | Net | CC-A | CC-B | Tax | Gross |
|---|---:|---:|---:|---:|---:|
| Lần 1 | 4.000.000 | 4.000.000 | 0 | 400.000 | 4.400.000 |
| Lần 2 | 6.000.000 | 2.000.000 | 4.000.000 | 600.000 | 6.600.000 |
| Lũy kế | 10.000.000 | 6.000.000 | 4.000.000 | 1.000.000 | 11.000.000 |

Hai nhánh cùng kết quả lũy kế nhưng khác chi phí từng đối tượng ở mốc invoice 1. Vì thế, báo cáo tổng cuối PO đúng chưa chứng minh việc ghi theo kỳ/đợt đúng rule.

Đây là phép tính theo giả định progressive của bài. Khi hệ thống dùng amount/quantity-based distribution, valuation tại GR hoặc lịch sử partial khác, xác nhận cơ sở và expected result riêng.

### 9.4. Thuế deductible không tự là một assignment bổ sung

Tax của lần 1 là 400.000, lần 2 là 600.000. Trong treatment deductible hoàn toàn, các số đó được tách theo cấu hình tax; không dùng tax để làm đầy capacity cost center thêm một lần.

Nếu một người chia gross 4.400.000 theo 60/40 và ghi expense 2.640.000/1.760.000 rồi còn ghi tax 400.000, tổng Nợ sẽ là 4.800.000. Sai ở cơ sở phân bổ, không sửa bằng cách giảm payable hoặc đổi tax code.

## 10. Ca E: nhiều tax code và kiểm tra base

### 10.1. Bộ hai item độc lập

| Item | Net | Account assignment | Thuế giả lập | Tax |
|---|---:|---|---:|---:|
| 10 | 8.000.000 | CC-A 100% | Deductible 10% | 800.000 |
| 20 | 2.000.000 | CC-B 100% | Deductible 5% | 100.000 |
| Tổng | 10.000.000 | | | 900.000 |

Gross = 10.900.000. Cost CC-A 8.000.000, CC-B 2.000.000, deductible tax 900.000 và supplier payable 10.900.000 theo mô hình ca.

Tax summary phải có base 8.000.000 cho nhóm 10% và 2.000.000 cho nhóm 5%. Nếu header chỉ có một code 10% trên 10.000.000, tax thành 1.000.000 và lệch 100.000 so ca.

Không dồn cả 900.000 vào một code chỉ vì tổng tiền bằng hóa đơn. Phân loại thuế của từng item có ý nghĩa báo cáo và kiểm tra riêng.

### 10.2. Các trường hợp cùng gross nhưng sai tax

Invoice A net 10.000.000, tax 1.000.000, gross 11.000.000. Nếu nhập net 11.000.000 với code không tính thuế, AP có thể vẫn 11.000.000 nhưng expense bị tăng và tax account thiếu 1.000.000.

Vì vậy, tiêu chí đối chiếu phải bao gồm:

- Net theo item.
- Base theo tax group.
- Tax amount theo code và currency.
- Deductible/non-deductible.
- Cost object nhận giá trị.
- Gross supplier.
- Lịch sử source và accounting document.

Một tổng gross giống nhau không xác nhận đúng dữ liệu thuế.

### 10.3. Calculate Tax và tax nhập tay

Nếu dùng Calculate Tax, kiểm tra rate/effective context, base và rounding. Hệ thống tính đúng số từ cấu hình sai vẫn có thể cho kết quả không đúng yêu cầu treatment đã duyệt.

Nếu nhập tax amount từ hóa đơn, kiểm tra các thông báo tại simulate/post. Mức cảnh báo/lỗi và khả năng chấp nhận phải được xác nhận theo config. Không gọi một warning có thể bỏ qua là chặn cứng.

Ca âm có thể thử net 10.000.000/code giả lập 10% nhưng tax nhập 900.000. Expected behavior cần căn cứ thông điệp/config đang dùng. Nếu nghiệp vụ yêu cầu dừng chênh chưa duyệt mà user vẫn post được, ghi lỗ hổng kiểm soát; không hạ tiêu chí thành PASS vì journal cân.

### 10.4. Zero rate, miễn hoặc ngoài phạm vi

Một code cho tax amount 0 không chỉ có một ý nghĩa. Có thể có các treatment khác nhau trong thiết kế quốc gia và báo cáo. Bài không đưa ra phân loại luật định; yêu cầu là giữ mã đã được chủ thuế xác nhận, không thay tất cả bằng một code 0 bất kỳ.

Không nhập tax amount 0 vào invoice có tax hợp lệ chỉ để làm hết error. Nếu dữ liệu nguồn hoặc chứng từ supplier sai, xử lý sai lệch đúng quy trình.

### 10.5. Rounding và currency

Trong bộ VND dùng số tròn, không có rounding. Với dữ liệu khác, tính đến số lẻ được cấu hình cho currency, tổng item so với header và cấp tính/round thuế.

Không tự sửa cấu hình decimal currency để làm một invoice khớp. Đọc giá trị nguồn, cách làm tròn và tolerance, trình điều chỉnh được hỗ trợ nếu có chênh thật. Không để “rounding” thành reason chung cho một lệch 100.000 chưa được chứng minh.

## 11. Kết hợp account assignment và thuế trong simulation

### 11.1. Bảng kiểm ba chiều

| Chiều | Cần so | Dấu hiệu sai |
|---|---|---|
| Nguồn | PO/GR/SES và dữ liệu invoice | Sai item, category hoặc rule |
| Giá trị | Net + tax treatment = gross và các dòng Nợ | Tính thuế hai lần, expense double |
| Đối tượng | G/L, CC/order/WBS/asset | Tỷ lệ đảo, object hết hiệu lực |
| Thời điểm | GR valued/nonvalued, kỳ | Chi phí đã ghi ở GR nhưng lại ghi nguyên net ở IV |
| Thuế | Code/base/amount/deductibility | Cùng rate nhưng sai tài khoản hoặc base |
| Kênh | UI/API/import | UI đúng nhưng payload làm thay assignment |
| Lịch sử | Invoice đã post/reversed/blocked | Duplicate hoặc lấy draft làm posted |

Đọc item detail và toàn bộ accounting simulation. Một invoice có nhiều assignment có thể được tách/ghép dòng do cấu hình, tax summary hoặc document splitting. Không đếm số dòng để kết luận; so các amount/object/role tương ứng.

### 11.2. Ví dụ sai tỷ lệ nhưng cân

Ca A kỳ vọng CC-A 6.000.000/CC-B 4.000.000. Simulation thực cho CC-A 4.000.000/CC-B 6.000.000, tax 1.000.000, AP 11.000.000.

Tổng Nợ/Có vẫn 11.000.000. Kết luận là account assignment không khớp bộ được duyệt. Kiểm tra PO/source, thứ tự assignment, rule partial và thay đổi invoice. Không chữa bằng cách đổi G/L để tổng CC-A “tình cờ” về đúng trên một báo cáo khác.

### 11.3. Ví dụ tax sai nhưng assignment đúng tỷ lệ

Simulation cho CC-A 6.600.000/CC-B 4.400.000, tax deductible 0, AP 11.000.000 trong khi ca A yêu cầu deductible hoàn toàn.

Tỷ lệ expense 60/40 đúng và tổng payable đúng, nhưng tax treatment sai. Tìm code/cấu hình non-deductible và hồ sơ thuế; không ghi PASS phần account assignment rồi bỏ toàn bộ chi phí vượt 1.000.000 khỏi kết luận.

### 11.4. Ví dụ non-deductible phân phối đúng

Ca B simulation expense 6.120.000/4.080.000, deductible 800.000, AP 11.000.000. Các expense lớn hơn net 6/4 là đúng trong treatment đã giả định, không phải price variance.

Cần nối 120.000/80.000 với non-deductible tax 200.000. Nếu không có dòng tax non-deductible riêng, không kết luận mất tax khi phần đó đã nằm trong expense.

### 11.5. Tình huống asset hoặc project

Một invoice cho asset có thể cần capitalization/treatment khác chi phí vận hành. Non-deductible tax có thể ảnh hưởng giá trị nhận ở tài sản theo cấu hình và chính sách. Không chuyển nó sang cost center chỉ vì ví dụ bài dùng K.

Với WBS/order, kiểm tra trạng thái, budget/availability control nếu áp dụng và nguồn gán. Một error budget không có nghĩa tax code sai; một error tax không được giải bằng chuyển WBS sang object khác. Tách nguyên nhân trước sửa.

## 12. API, tích hợp và dữ liệu được đề xuất

### 12.1. Truyền đúng nguồn assignment

Với invoice có PO reference, ưu tiên hiểu phần system có thể xác định từ nguồn và phần payload thật sự phải truyền. Không lặp tất cả account assignment trong request chỉ vì có field; dữ liệu thừa có thể bị kiểm tra khớp hoặc gây lỗi.

Nếu yêu cầu unplanned account assignment hợp lệ trong ca non-valuated/no GR được hỗ trợ, lưu căn cứ và phê duyệt. Không dùng nó để thay đối tượng cho phần giá trị đã ghi tại GR ở một ca khác.

Cần phân biệt API supplier invoice, service khác và phiên bản. Quy tắc một endpoint không tự áp cho mọi interface Ariba/Business Network/custom import.

### 12.2. Header tax và item tax trong payload

Các dữ liệu cần ánh xạ theo exact schema có thể gồm:

- Invoice item và PO/item reference.
- Document currency và amount.
- Tax code hoặc rate/category phục vụ mapping theo service.
- Tax base và tax amount ở summary.
- Tax jurisdiction/country/date khi áp dụng.
- Account assignment sequence và object khi cần.
- Source/request identifier để retry không tạo invoice khác.

Tài liệu một service inbound của SAP mô tả sự tương ứng giữa header và item tax, kể cả tax date theo phạm vi hỗ trợ. Điều đó cần được kiểm tra riêng trong contract tích hợp. Xem [SAP Help — SupplierInvoiceS4Request_In: SupplierInvoice](https://help.sap.com/docs/SAP_S4HANA_CLOUD/bb9f1469daf04bd894ab2167f8132a1a/913c5bcd8a434d7a824884e4a43966db.html).

Đây không phải payload mẫu để gửi vào hệ thống. Bài không đoán endpoint, authentication hay mã thuế thật.

### 12.3. UI đúng không chứng minh interface đúng

Ca kiểm thử phải so cùng đầu vào nghiệp vụ qua các kênh được triển khai:

- UI đề xuất CC-A/CC-B 60/40.
- API/import tạo cùng phân bổ hoặc bị chặn đúng nếu payload sai.
- Tax header không dùng code khác item.
- Mapping external rate/category không đổi treatment.
- Background user có quyền và approval đúng.
- Response thành công có thể truy invoice/FI thật.
- Retry cùng request không ghi lại payable/expense/tax.

Một HTTP success hoặc ACK chỉ chứng minh tầng nhận theo semantics của API, không mặc định invoice đã posted. Tra trạng thái nghiệp vụ và error log.

### 12.4. Dữ liệu thuế đọc lại

Nếu dùng CDS/report để lấy invoice tax, chọn view được phát hành phù hợp và kiểm tra quyền. SAP có view mô tả các trường code, tax amount, base, jurisdiction và currency cho supplier invoice tax. Không cộng cả document currency và company code currency thành một tổng thuế. Tham khảo [SAP Help — Tax for Supplier Invoice](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/d0df2806749141e1be9faacb376abb44.html).

Không cập nhật bảng kỹ thuật trực tiếp để sửa account assignment hoặc tax. Dùng chứng từ/quy trình được hỗ trợ để giữ đối chiếu logistics, FI và reporting.

## 13. Quy trình thực hành từ PO đến accounting document

### 13.1. Chuẩn bị môi trường và dữ liệu

Ghi sản phẩm/release, client/tenant, ứng dụng nhập invoice và các kênh tích hợp có trong phạm vi. Ở một số hệ thống có thể dùng MIRO và các chức năng hiển thị liên quan; triển khai khác dùng Fiori. Không mặc định cùng transaction/App ID có ở mọi môi trường.

Xác nhận các quyền:

- Đọc PO và account assignment.
- Đọc GR/SES và history.
- Nhập/simulate/park/post invoice theo vai trò.
- Xem accounting document và báo cáo cost object.
- Xem tax configuration đã được phê duyệt hoặc nhận bản trích có kiểm soát.
- Xem approval/change log và interface log khi cần.

SAP mô tả Create Supplier Invoice có chức năng simulate để xem account movements, cùng các trạng thái giữ/park/post theo khả năng và quyền. Chọn chức năng đúng release của dự án. Xem [SAP Help — Create Supplier Invoice](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ce12687340f040afb02c3a9d01039a4c/01060a2e758f4e8a9d4a7cf07b0ce323.html).

Không dùng quyền quản trị để chạy ca người nhập thông thường rồi kết luận phân quyền đúng.

### 13.2. Mẫu phiếu dữ liệu nguồn

| Trường | Giá trị thực cần điền |
|---|---|
| System/release/client | |
| Supplier/company code | |
| PO và item | |
| Material/service/item category | |
| Quantity/UoM/price unit/net | |
| Account assignment category | |
| G/L và cost object từng assignment | |
| Distribution/partial invoice rule | |
| GR expected/GR Non-Valuated | |
| GR-based IV/service-based IV khi áp dụng | |
| GR/SES đã có và trạng thái | |
| Invoice history đã post/reversed/blocked | |
| Tax code và treatment được duyệt | |
| Base/tax/deductibility/currency | |
| Invoice date/posting date/tax date áp dụng | |
| Approval/reference/bằng chứng | |

Đọc dữ liệu đã lưu, không chỉ màn hình đang edit. Nếu PO đã đổi sau GR, ghi lịch sử và mốc hiệu lực để giải thích phần nào có thể ảnh hưởng invoice.

### 13.3. Nhập ca A

1. Chọn đúng supplier/company code và currency.
2. Nhập reference hóa đơn đào tạo duy nhất, ngày và gross 11.000.000 theo ý nghĩa field của app.
3. Chọn PO/item 10 và quantity 100 EA đúng.
4. Kiểm tra net item 10.000.000.
5. Đọc assignment đề xuất 60/40, G/L và CC-A/CC-B.
6. Chọn/kiểm tra tax code giả lập mapped cho deductible 10%.
7. Xác nhận tax base 10.000.000, tax 1.000.000.
8. Chạy check/simulate.
9. Đọc expense 6/4, tax 1, AP 11 triệu.
10. Hoàn tất approval/check theo thiết kế trước post.
11. Post nếu đủ điều kiện, hoặc park/giữ trạng thái xử lý nếu còn sai lệch.
12. Mở lại và đối chiếu chứng từ thật.

Không nhập gross vào item net nếu field yêu cầu net. Không ghi tax amount thêm ở cả item và header nếu app/API sẽ cộng đôi; làm theo semantics của chức năng.

### 13.4. Chạy ca B/C/D/E riêng

Với mỗi ca, chụp trạng thái trước và giữ đúng giả định:

- B: tax partial deductible, non-valuated GR, phân phối non-deductible vào item.
- C: valuated GR đã ghi expense; IV không ghi lại nguyên net.
- D: partial rule đã biết, hai invoice có net 4m và 6m.
- E: hai tax groups đúng base 8m/2m.

Không đổi tax procedure dùng chung để biến ca A thành B. Dùng dữ liệu test/config đã được phép, hoặc chỉ so simulation/read-only khi chưa có điều kiện. Không post cố ý sai để “xem hệ thống chịu được không” trong môi trường đang vận hành.

### 13.5. Điều kiện chặn trước post

Giữ invoice ở trạng thái phù hợp khi:

- Không xác nhận được source assignment.
- Cost object không hợp lệ hoặc không được duyệt.
- Tax treatment chưa được chủ thuế xác nhận.
- Header tax không khớp item/base.
- Quantity/price vượt điều kiện chưa xử lý.
- Simulation có chi phí hoặc tax trùng.
- Có dấu hiệu invoice trùng.
- Phần sửa sau approval chưa được xem xét lại.
- Thiếu quyền hoặc kỳ chưa sẵn sàng.
- Interface đã tạo chứng từ nhưng UI chưa xác định trạng thái.

“Park”, “hold”, “payment blocked” và “posted” có ý nghĩa khác nhau theo chức năng. Báo cáo phải nêu trạng thái thật và có/không có tác động FI. Không gọi một invoice posted/payment blocked là “chưa ghi công nợ”.

### 13.6. Đối chiếu sau post

Lập bảng:

| Chỉ tiêu | Ca A kỳ vọng |
|---|---:|
| Net invoice | 10.000.000 |
| Tax base | 10.000.000 |
| Tax total | 1.000.000 |
| Deductible | 1.000.000 |
| Non-deductible | 0 |
| Supplier payable chưa trả | 11.000.000 |
| Expense CC-A | 6.000.000 |
| Expense CC-B | 4.000.000 |
| Tổng expense | 10.000.000 |
| Quantity invoiced | 100 EA một lần |

Truy invoice logistics đến FI, supplier line item và cost center actual. Chọn cùng company code, ledger, currency và kỳ. Không đòi tổng tài khoản chi phí toàn công ty phải bằng riêng invoice này; lọc theo reference/scope và đối chiếu biến động.

Nếu FI có split bổ sung do cấu hình, cộng đúng các dòng của cùng role/object. Không cộng tax summary với tax posting như hai khoản thuế độc lập.

## 14. Kiểm soát thay đổi, phê duyệt và sửa sai

### 14.1. Phân công

| Vai trò | Trách nhiệm | Giới hạn |
|---|---|---|
| Purchasing/chủ nhu cầu | Duyệt mục đích mua và phân bổ nguồn | Không đổi cost object tùy ý sau nghiệm thu |
| Người nhận/nghiệm thu | Xác nhận hàng/dịch vụ | Không xác định tax treatment chỉ từ receipt |
| AP clerk | Nhập và kiểm tra invoice | Không tự duyệt đổi tài khoản/thuế vượt thẩm quyền |
| Chủ chi phí/CO | Xác nhận object và phân bổ | Không dùng đổi object để né budget/control |
| Chủ thuế/kế toán | Xác nhận tax treatment/mapping | Không chọn code chỉ để journal cân |
| Người duyệt/post | Kiểm tra đúng bản dữ liệu | Không dùng approval cũ cho bộ đã đổi |
| Functional | Truy dữ liệu/cấu hình và kiểm thử | Không tự áp chính sách thuế từ ví dụ học tập |

Phê duyệt không thay sự hợp lệ kỹ thuật của cost center, và qua kiểm tra kỹ thuật không thay phê duyệt nghiệp vụ. Cần cả hai khi thiết kế yêu cầu.

### 14.2. Thay đổi sau duyệt

Một invoice đổi từ CC-A/CC-B 60/40 sang 40/60 hoặc đổi deductible sang non-deductible có thể giữ gross 11m. Vì vậy, approval chỉ theo tổng gross không phát hiện đủ thay đổi.

Lưu phiên bản trước/sau gồm G/L, cost object, tỷ lệ, tax code, base, tax amount và deductibility. Nếu policy yêu cầu duyệt lại, kiểm thử điểm khóa hoặc kiểm tra vận hành; không tuyên bố workflow tự kiểm soát khi chưa có bằng chứng.

### 14.3. Sửa PO, invoice hay accounting document?

Chọn đúng nơi dựa trên nguyên nhân và trạng thái:

- PO chưa có giao dịch và gán sai: sửa nguồn theo approval thích hợp.
- Invoice chưa post, nhập sai: sửa dữ liệu invoice hợp lệ rồi simulate lại.
- Dữ liệu tax configuration sai: xử lý cấu hình theo change control, không đổi code ngẫu nhiên.
- Invoice đã post: dùng correction/reversal/credit memo được hỗ trợ theo tình huống.
- Giá trị đã ghi tại GR: không sửa chỉ ở FI để làm PO/MM history vẫn sai.
- CO allocation sau ghi nhận: nếu doanh nghiệp có quy trình riêng, nêu đúng mục đích; không gọi đó là invoice đã đổi source assignment.

Không chỉnh bảng trực tiếp hoặc thêm journal rời để che một invoice tax sai. Sổ tax, AP, MM và CO phải có thể đối chiếu sau sửa.

### 14.4. Credit memo/correction không phải invoice mới

Một credit memo có reference cần giữ đúng hướng amount/tax/object theo nghiệp vụ được duyệt. Không chỉ đổi dấu tổng gross rồi bỏ qua source quantity, partial rule và phần non-deductible.

Ví dụ số học riêng: đảo toàn bộ ca A, nếu quy trình hỗ trợ và không có biến động khác, phải giải thích đối ứng expense 6/4, tax 1 và AP 11 triệu theo hướng ngược phù hợp. Đây là mô hình đối chiếu, không phải hướng dẫn tự nhập số âm vào mọi API.

Giữ link original/correction, lý do, approval và trạng thái thanh toán/bù trừ. Nếu khoản đã cleared, xử lý các bước liên quan theo quy trình; không tạo invoice mới cùng nội dung để “sửa”.

## 15. Ma trận kiểm thử

| Mã | Mục tiêu | Đầu vào/ca | Kết quả cần chứng minh |
|---|---|---|---|
| AA-T01 | Source đúng | PO/item/category/G/L/CC | Đọc đúng dữ liệu đã lưu |
| AA-T02 | Master hợp lệ | CC/order/WBS/asset | Đúng context, thời hạn, trạng thái |
| AA-T03 | Distribution | 60/40 | Đúng từng object, không chỉ tổng 100% |
| AA-T04 | Non-valuated GR | Ca A | Expense mới ở IV, không expense double |
| AA-T05 | Valuated GR | Ca C | Expense tại GR, IV đối ứng GR/IR |
| AA-T06 | Deductible tax | Ca A 10% giả lập | Net10m, tax1m, gross11m, expense6/4 |
| AA-T07 | Partial deductible | Ca B | Expense6,12/4,08; tax0,8; AP11m |
| AA-T08 | Full non-deductible | Ca F | Expense6,6/4,4; AP11m |
| AA-T09 | Tax separate posting | Ca riêng cấu hình khác | Không vừa distribute vừa ghi thêm non-deductible |
| AA-T10 | Partial proportional | Ca D1 | Invoice4m chia2,4/1,6 |
| AA-T11 | Progressive | Ca D2 | Invoice4m vàoA4/B0 theo rule |
| AA-T12 | Multiple codes | Ca E | Base8m/2m; tax0,8m/0,1m; gross10,9m |
| AA-T13 | Tax nhập sai | Base10m/code10%, nhập0,9m | Phản hồi đúng config; policy chưa duyệt không bị bỏ qua |
| AA-T14 | Cost object sai | Đảo60/40 hoặc CC không hợp lệ | Phát hiện/chặn theo yêu cầu |
| AA-T15 | Sửa sau valued GR | Đổi category/object | Giới hạn đúng chức năng, không bypass |
| AA-T16 | API data thừa/sai | PO reference và assignment | Khớp source hoặc lỗi theo contract |
| AA-T17 | Header/item tax | Code/base/date grouping | Summary tương ứng item đúng |
| AA-T18 | Approval version | Đổi assignment/tax sau duyệt | Xem xét lại đúng policy |
| AA-T19 | Retry | Mất phản hồi sau post | Không invoice/AP/tax trùng |
| AA-T20 | End-to-end | Invoice→FI→AP→CO | Từng số và object khớp phạm vi |
| AA-T21 | Correction | Ca riêng có original link | Hướng và giá trị sửa đúng, lịch sử còn |
| AA-T22 | Currency/rounding | Ca phù hợp cấu hình | Không cộng nhiều amount type hoặc sửa decimal |
| AA-T23 | No-PO/G/L | Ca riêng | Không suy rules PO áp nguyên cho non-PO |
| AA-T24 | Park/hold/posted | Tra trạng thái thật | Báo đúng có/không tác động FI |

Các hàng là kỳ vọng kiểm thử, không phải kết quả đã thực thi. Ghi PASS khi có bằng chứng; BLOCKED khi thiếu điều kiện; FAIL khi hành vi thực trái thiết kế đã được xác nhận. Ca không được triển khai ghi không áp dụng với lý do.

### 15.1. Bằng chứng tối thiểu

- Môi trường/release và ứng dụng.
- Source PO/GR/SES và account assignment đã lưu.
- Hồ sơ treatment thuế và mapping code test.
- Input invoice, reference supplier và timestamp.
- Simulation trước post.
- Approval/change history.
- Logistics invoice và accounting document thật.
- Supplier line item, cost object actual và tax/base detail.
- Kỳ, ledger, currency và bộ lọc report.
- Interface request/log/business status nếu có.
- Original/correction link khi phát sinh.
- Những ca chưa chạy và owner xử lý.

Một ảnh gross 11m không đủ chứng minh toàn bộ bài. Một report cost center không có tax detail cũng chưa đủ xác nhận treatment.

## 16. Chẩn đoán sai lệch

| Hiện tượng | Kiểm tra đầu tiên | Cách phân tích |
|---|---|---|
| AP đúng, expense sai bộ phận | Assignment/rule/PO history | So object từng dòng, không chỉ gross |
| Expense lớn hơn net | Non-deductible hoặc chi phí khác | Tách thành phần trước gọi price variance |
| Tax account thiếu | Treatment deductible/non-deductible | Tìm phần đã phân phối vào expense |
| Expense bị ghi hai lần | Valuated GR và invoice | Xem toàn chuỗi GR/IR |
| Partial invoice không 60/40 | Partial rule và capacity đã dùng | Progressive có thể đúng thiết kế |
| Một G/L đúng nhưng CC sai | Object/state/context | Đọc source và thay đổi invoice |
| Tax summary khác item | Group key/base/code | Sửa nguồn, không ép tổng |
| Tax nhập sai vẫn post | Message level/tolerance/approval | Ghi lỗ hổng nếu yêu cầu chặn cứng |
| Tax rate giống nhưng dòng khác | Code/procedure/deductibility | Không đồng nhất code với rate |
| API lỗi assignment | Truyền thừa/sai so source | Exact contract và release |
| API nhận nhưng chưa có FI | Async/business status | Không coi ACK là posted |
| Item tax date không hiệu lực | Endpoint/node/release | Không áp field của API khác |
| CC không tìm thấy | Validity/context/search/authorization | Không chọn CC khác chỉ để qua |
| WBS/order báo budget/status | Object control | Không sửa tax để chữa lỗi object |
| Base sai hệ số100 | UoM/price unit/net vs gross | Quy đổi đúng trước tax |
| G/L tổng không bằng invoice | Scope/ledger/currency/kỳ | Đối chiếu biến động theo reference |
| Invoice correction sai dấu | Document type/reference | Dùng quy trình hỗ trợ, không dấu âm tùy ý |
| Tax/expense trùng sau retry | Backend commit và idempotency | Dừng post, truy invoice nguồn |
| Chỉ payment blocked | Đã posted hay chưa | AP có thể đã tồn tại đầy đủ |
| Không có stock tăng | Mua tiêu dùng/non-stock | Không đòi inventory như ca hàng tồn |

Thứ tự điều tra nên là: chốt source/scope → đọc trạng thái lịch sử → xác nhận assignment → xác nhận tax treatment → tính kỳ vọng → đọc simulation/FI → chọn nơi sửa. Không bắt đầu bằng đổi G/L hoặc tax code cho đến khi balance bằng 0.

## 17. Bài tập tự giải

Các bài dùng dữ liệu đào tạo đã nêu. Không cộng các nhánh deductible/non-deductible hoặc các PO so partial invoice vào một hóa đơn thực.

### Bài 1 — Phân biệt trường

Một người dùng nói: “Tax code K nghĩa là ghi cho cost center; valuation class là bộ phận chịu chi phí; G/L account và cost center giống nhau.”

Hãy sửa từng nhận định. Liệt kê tối thiểu tám trường cần đọc để phân tích một invoice có PO reference.

### Bài 2 — Ca A deductible hoàn toàn

Net 10.000.000, tax giả lập 10% deductible hoàn toàn, assignment CC-A 60%/CC-B 40%, non-valuated GR.

Tính expense theo đối tượng, tax, gross payable và lập các dòng đối ứng mô phỏng. Nhập count/receipt trước đó có nghĩa chi phí đã ghi chưa?

### Bài 3 — Deductible một phần

Net 10.000.000, tax 1.000.000; deductible 80% của tax, non-deductible 20% phân phối vào expense theo 60/40.

Tính deductible, non-deductible, expense từng CC và AP. Vì sao AP không giảm còn 10.800.000?

### Bài 4 — Full non-deductible

Cùng net/rate nhưng toàn bộ tax được phân phối vào expense. Tính expense CC-A/CC-B, tax deductible và AP. Nếu chỉ so AP giữa A và F, có phát hiện sai treatment không?

### Bài 5 — GR đã định giá

GR đã ghi expense CC-A 6m/CC-B 4m và Có GR/IR 10m. Invoice net10m, deductible tax1m, gross11m, không price/quantity variance.

Invoice phải đối ứng thế nào ở mức vai trò tài khoản? Nếu nhân viên còn ghi Nợ expense thêm10m tại IV, lỗi là gì?

### Bài 6 — Partial proportional

PO net10m, assignment 60/40, rule proportional. Invoice đầu net4m, invoice sau net6m, tax10% deductible.

Tính expense từng CC, tax và payable từng invoice, cùng lũy kế cuối.

### Bài 7 — Progressive fill-up

PO có capacity CC-A6m rồi CC-B4m, rule lần lượt làm đầy theo thứ tự. Invoice đầu4m, sau6m.

Tính phân bổ. Vì sao CC-B0 ở invoice đầu có thể đúng dù PO có tỷ lệ40%?

### Bài 8 — Mixed tax codes

Item10 net8m thuộc CC-A, tax giả lập10%; item20 net2m thuộc CC-B, tax5%; cả hai deductible.

Tính tax theo nhóm, gross và expense theo đối tượng. Header áp10% trên cả10m sai bao nhiêu?

### Bài 9 — Gross đúng, tax sai

Invoice kỳ vọng net10m/tax1m/gross11m. User nhập item net11m và code cho tax0, AP vẫn11m.

Nêu sai lệch expense/tax và bằng chứng cần kiểm tra. Có được chấp nhận vì supplier payable đúng không?

### Bài 10 — Phần non-deductible ở đâu?

Ca B simulation chỉ thấy tax account800k, expense tổng10,2m, AP11m. Người dùng kết luận mất200k tax vì không có dòng riêng.

Giải thích cách đối chiếu và trường hợp nào mới cần dòng non-deductible riêng.

### Bài 11 — Assignment đảo

Simulation ca A có expense CC-A4m/CC-B6m, tax1m, AP11m. Total Nợ/Có cân.

Kết luận ca thử và thứ tự tra PO, rule, history và thay đổi invoice.

### Bài 12 — Thay cost center sau valued GR

PO đã có valuated GR gán CC-A, invoice user muốn đổi toàn bộ sang CC-B. API có field CostCenter.

Có được truyền CC-B chỉ vì schema cho field đó không? Cần kiểm tra điều kiện và quy trình gì?

### Bài 13 — Tax amount nhập tay

Base10m/code giả lập10%, tax nhập900k. Hệ thống cảnh báo có thể bỏ qua và vẫn post được.

Nếu policy yêu cầu chưa duyệt chênh thuế thì không post, kết luận kiểm soát là gì? Có thể đổi code để làm tax900k rồi ghi PASS không?

### Bài 14 — Header/item API

Item10 dùng code A, base8m; item20 dùng code B, base2m. Payload header tax chỉ có code A/base10m.

Nêu dữ liệu cần sửa/kiểm tra theo exact API. Có dùng tax total đúng để bỏ qua grouping sai được không?

### Bài 15 — Approval theo gross

Approval chỉ có gross11m. Sau duyệt, user đổi60/40 sang40/60 và deductible100% sang0%, gross vẫn11m.

Nêu vì sao approval theo amount chưa đủ và các trường cần gắn với phiên bản.

### Bài 16 — Invoice posted nhưng payment blocked

Invoice đã tạo FI và payable11m, đồng thời bị giữ thanh toán. Người dùng nói “chưa có AP vì invoice bị block”.

Giải thích trạng thái cần đọc và cách báo cáo đúng.

### Bài 17 — Timeout sau post

UI mất phản hồi. User chuẩn bị tạo invoice mới với số supplier reference khác để tránh lỗi trùng.

Nêu thứ tự tra cứu và rủi ro. Khi nào có thể chạy lại bước còn thiếu?

### Bài 18 — Sửa sau post

Invoice đã ghi sai tax code nhưng net/gross vẫn đúng. Người dùng đề nghị thêm một journal tax rời và bỏ invoice gốc.

Nêu các lớp dữ liệu cần giữ nhất quán và cách chọn correction/reversal phù hợp.

## 18. Gợi ý đáp án

### Đáp án 1

K trong ngữ cảnh account assignment thường là cost center; đó không phải tax code. Valuation class là yếu tố phân nhóm xác định tài khoản vật tư, không phải bộ phận chịu chi phí. G/L mô tả tài khoản; cost center là đối tượng nhận chi phí.

Dữ liệu cần đọc gồm company code, supplier, PO/item, category, G/L, object, distribution/partial rule, GR-valuated/nonvaluated, receipt/SES, net/quantity/UoM/price unit, tax code/base/amount/deductibility, currency và dates. Cần trạng thái invoice history để loại duplicate.

### Đáp án 2

Expense CC-A6m, CC-B4m, tax1m, payable11m. Mô hình: Nợ expense6m/4m, Nợ deductible input tax1m, Có supplier11m.

Non-valuated receipt không ghi giá trị GR trong ca này; nó vẫn là chứng cứ logistics cần kiểm tra. Không coi receipt thành invoice hoặc payment.

### Đáp án 3

Deductible =1m ×80%=800k. Non-deductible=200k. CC-A nhận net6m +120k =6,12m; CC-B4m +80k =4,08m. Tổng expense10,2m, tax account800k, AP11m.

Deductibility phân loại phần Nợ của tax; không giảm nghĩa vụ supplier. Hóa đơn vẫn có tax1m và gross11m theo giả định.

### Đáp án 4

CC-A6,6m, CC-B4,4m, deductible tax0, AP11m. AP giống ca A, nên chỉ so supplier gross không phát hiện treatment sai. Cần tax code/base/deductibility và expense theo đối tượng.

### Đáp án 5

Invoice: Nợ GR/IR10m, Nợ deductible tax1m, Có supplier11m. Net expense đã có tại GR nên không ghi lại10m như chi phí mới.

Nếu thêm expense10m, toàn chuỗi có nguy cơ expense double và GR/IR không đúng. Đọc cả GR và IV, không chỉ journal invoice riêng lẻ.

### Đáp án 6

Invoice1: A2,4m/B1,6m, tax0,4m, gross4,4m. Invoice2: A3,6m/B2,4m, tax0,6m, gross6,6m. Lũy kế A6m/B4m, tax1m, gross11m.

Các số là cơ sở net expense trong ca non-valuated đã nêu. Không lấy gross để phân bổ expense rồi còn ghi tax riêng.

### Đáp án 7

Invoice1: A4m/B0. Invoice2: A2m/B4m. Tổng A6m/B4m. CC-B0 ở lần đầu phù hợp progressive rule vì chưa làm đầy capacity A6m.

Nếu PO thực dùng proportional thì kết quả này sẽ không đúng. Kết luận phải gắn với rule đã được xác nhận, không chỉ tổng cuối.

### Đáp án 8

Tax item10=800k, item20=100k, tổng900k; gross10,9m. Expense A8m/B2m trong ca deductible. Header áp10% trên10m tạo tax1m, vượt100k và sai group/base.

Không dồn900k vào một code chỉ vì tổng amount khớp; từng nhóm cần phản ánh đúng item và cấu hình.

### Đáp án 9

Expense bị tăng từ10m lên11m; deductible tax thiếu1m. AP đúng11m không làm dữ liệu đúng. Cần đọc item net, code, tax summary, simulation/FI và source.

Không chấp nhận chỉ vì tổng supplier. Sửa trước post hoặc dùng correction phù hợp nếu đã post.

### Đáp án 10

200k đã nằm trong expense10,2m. Đối chiếu expense10,2m +deductible800k =AP11m; tax total1m gồm800k tách riêng và200k phân phối.

Chỉ cần dòng non-deductible riêng nếu treatment/config đó yêu cầu ghi riêng. Không vừa phân phối200k vào expense vừa thêm dòng200k nữa.

### Đáp án 11

FAIL đối với phân bổ đã duyệt. Tổng cân chưa chứng minh đối tượng đúng. Đọc PO/item, assignment sequence/tỷ lệ, partial rule, history receipt/invoice và log thay đổi invoice. Nếu source đúng mà invoice sửa sai, xử lý invoice; nếu source sai, chọn quy trình sửa nguồn.

### Đáp án 12

Không. Schema có field không đồng nghĩa cho phép override mọi lịch sử. Cần exact API/release, account assignment category, valued GR đã ghi vào object nào, giới hạn thay đổi, unplanned assignment có áp dụng không và approval.

Không dùng API vượt field bị khóa ở UI. Dùng quy trình sửa/reclassification được hỗ trợ và có thể đối chiếu MM/FI/CO.

### Đáp án 13

FAIL kiểm soát yêu cầu chặn chênh thuế chưa duyệt nếu user vẫn post được. Lưu message level, thao tác tiếp tục và posted document. Một warning không phải hard stop.

Không đổi code chỉ để tạo900k. Treatment cần chủ thuế xác nhận; sửa config/control hoặc quy trình theo thiết kế, rồi kiểm thử lại ca.

### Đáp án 14

Cần header summary tương ứng nhóm A/base8m và B/base2m, tax amounts và các khóa country/jurisdiction/date nếu contract áp dụng. Kiểm tra exact schema/semantics, không tự ghép theo text.

Tax total đúng không chữa grouping sai. Phải giữ liên kết item-to-tax và dữ liệu báo cáo đúng.

### Đáp án 15

Gross không đổi nhưng chi phí theo bộ phận và deductible tax thay đổi. Phiên bản approval cần gắn PO/item, G/L, object, tỷ lệ, net, tax code/base/amount, deductibility, currency và dates liên quan.

Nếu policy đòi duyệt lại mà không có cơ chế chặn/phát hiện, ghi khoảng trống kiểm soát. Không tự coi approval11m bao phủ mọi biến thể cùng amount.

### Đáp án 16

Posted/payment blocked có thể đã tạo payable11m và toàn bộ FI. Block giữ quyền thanh toán, không xóa nghĩa vụ.

Đọc logistics/FI status, supplier open item và payment block riêng. Báo “đã hạch toán, đang giữ thanh toán” nếu đúng dữ liệu; không báo “chưa có AP”.

### Đáp án 17

Tra invoice bằng original supplier reference/source/request, logistics invoice status, accounting document, PO history, supplier item và interface/job log. Xác định commit trước retry.

Đổi supplier reference để tránh duplicate có thể tạo invoice/AP/tax/expense lần hai. Chỉ chạy bước chưa hoàn tất khi đã xác nhận không có posted result, theo contract retry được hỗ trợ.

### Đáp án 18

Cần giữ invoice source/tax details, FI/tax accounts, supplier AP, PO/GR history và cost object reports nhất quán. Một journal rời không tự sửa tax code/báo cáo của invoice gốc.

Chọn reversal/correction/credit memo theo trạng thái, quyền, kỳ và sản phẩm; lưu link original và approval, kiểm tra phần cleared/payment nếu có. Không chỉnh bảng hoặc bỏ dấu vết invoice sai.

## 19. Điều kiện hoàn thành thực hành

Một bộ kết quả hoàn chỉnh cần chứng minh:

1. Đúng source PO/item và trạng thái receipt/acceptance.
2. Account assignment category, G/L và object được phân biệt rõ.
3. Distribution/partial rule được đọc từ dữ liệu thật.
4. Thời điểm ghi chi phí phù hợp valued/nonvalued GR.
5. Tax treatment được xác nhận, code/base/amount đúng.
6. Non-deductible được giải thích trên item hoặc dòng riêng.
7. Net, deductible/non-deductible và gross khớp theo từng ca.
8. Simulation và posted FI đúng từng object, không chỉ total.
9. API/UI/retry trong phạm vi có cùng kiểm soát thích hợp.
10. Approval/change history và correction có thể truy vết.
11. Supplier AP, CO/asset/project và tax reports khớp phạm vi.
12. Ca chưa chạy hoặc khác giả định được nêu rõ.

Mẫu kết luận sau khi có bằng chứng:

> Invoice [số/năm] tham chiếu PO [số/item], company code [mã], currency [mã]. Source dùng [valuated/non-valuated GR] và assignment [danh sách/rule]. Net [số], tax base/code [dữ liệu], deductible [số], non-deductible [số] tạo payable [số]. Giá trị theo object [số] và các dòng FI [số] khớp kỳ vọng đã xác lập. Trạng thái invoice [thật], payment [thật]. Sai lệch hoặc ca chưa thực thi: [ghi rõ].

Nếu chỉ chạy simulation, báo chưa post. Nếu invoice đang parked, không trình số đó như actual AP đã hạch toán. Nếu chỉ đọc tài liệu, tách kết luận khả năng sản phẩm khỏi bằng chứng hệ thống.

## 20. Tài liệu tham khảo

Các nguồn hỗ trợ cơ chế SAP; bộ số và mã của bài là dữ liệu đào tạo. Chọn đúng sản phẩm/release trước áp dụng và kiểm tra code/treatment thực tế được phê duyệt.

- [SAP Help — Invoices for Purchase Orders with Account Assignment](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/d339b953495bb44ce10000000a174cb4.html): thời điểm tác động giá trị theo account assignment và thiết kế GR.
- [SAP Help — Entering Account Assignments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/b47db65334e6b54ce10000000a174cb4.html): gán đơn/nhiều đối tượng và giới hạn thay đổi.
- [SAP Help — Specifying Multiple Account Assignments](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/ec7db65334e6b54ce10000000a174cb4.html): distribution và partial invoice rule.
- [SAP Help — Account Assignment Data](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91af7f8d3acd47da90d33aaacfcd0d59/ef7104e005de46de830764293c15d1eb.html): yêu cầu account assignment của supplier invoice API.
- [SAP Help — Entering Tax Data](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/0370b6531de6b64ce10000000a174cb4.html): nhập tax code/amount/base và kiểm tra.
- [SAP Help — Posting Taxes](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/0970b6531de6b64ce10000000a174cb4.html): deductible và các cách xử lý non-deductible.
- [SAP Help — SupplierInvoiceS4Request_In: SupplierInvoice](https://help.sap.com/docs/SAP_S4HANA_CLOUD/bb9f1469daf04bd894ab2167f8132a1a/913c5bcd8a434d7a824884e4a43966db.html): dữ liệu header/item tax trong service inbound cụ thể.
- [SAP Help — Tax for Supplier Invoice](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/d0df2806749141e1be9faacb376abb44.html): dữ liệu code/base/amount/currency để đọc và đối chiếu.
- [SAP Help — Create Supplier Invoice](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ce12687340f040afb02c3a9d01039a4c/01060a2e758f4e8a9d4a7cf07b0ce323.html): khả năng simulate, park/hold/post và quyền theo ứng dụng.
- [SAP Help — Manage Supplier Invoices, thay đổi trong S/4HANA 2023](https://help.sap.com/docs/PRODUCTS/f296651f454c4284ade361292c633d69/0e154c7cdf2d49838f3415182758d045.html): ví dụ chức năng unplanned account assignment và tax code theo phạm vi release, không đại diện mọi triển khai.

Khi chuyển thành kịch bản dự án, giữ nguyên cách tách ca nhưng thay dữ liệu minh họa bằng mã đã được phê duyệt. Mỗi kết luận về chi phí hoặc thuế phải truy được đến source, assignment, tax treatment và từng dòng kế toán thực.
