# Đảo hóa đơn và đối chiếu lại lịch sử đơn mua cùng chứng từ FI

## 1. Đảo invoice là một chuỗi đối chiếu MM–FI

Khi invoice đã posted với quantity, amount hoặc PO reference sai, sửa một ô trong báo cáo không làm chứng từ gốc thay đổi. SAP Functional cần xác định đúng invoice, chọn cách correction phù hợp, rồi kiểm kết quả ở Logistics Invoice Verification, PO history và Financial Accounting.

SAP mô tả cancellation của invoice trong Logistics Invoice Verification tạo credit memo; cancellation của credit memo tạo invoice. Amount và quantity được lấy từ chứng từ cần hủy. Chứng từ chỉ thuộc nhánh cancellation này khi đã posted trong LIV, chưa bị canceled và không phải cancellation document của chứng từ khác. Nguồn: [SAP Help – Reversals](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/4071b6531de6b64ce10000000a174cb4.html).

Mục tiêu không dừng ở thông báo “reversed”. Phải chứng minh invoice đúng đã được canceled, net history đúng, accounting impact được giải thích và các open items/payment dependencies đã được xử lý theo scope.

### 1.1. Mục tiêu học tập

Sau bài, người học cần có thể:

- Phân biệt cancellation, credit memo, subsequent credit/debit và reset clearing.
- Tra đúng LIV document/year và các FI documents liên quan.
- Đọc trạng thái posted, parked, blocked, canceled và cleared.
- Kiểm reversal reason, posting date, periods và follow-on documents.
- Thực hiện kế hoạch cancellation có thể review trong môi trường được phép.
- Tính net invoice quantity/value trước và sau cancellation/reposting.
- Đối chiếu supplier liability, GR/IR, price difference và các dòng FI khác.
- Không mặc định mọi cancellation là bản đảo đối xứng từng dòng accounting.
- Kiểm đủ evidence trước kết luận hoàn thành.

### 1.2. Phạm vi và dữ liệu học tập

Bài tập trung PO-based supplier invoices được posted qua SAP Logistics Invoice Verification. Các nhánh GR-based IV, services, account assignment, delivery costs, ERS, ngoại tệ và paid/cleared invoices được nhận diện để tránh áp dụng máy móc ca cơ bản.

Tên app, transaction và field phụ thuộc edition/release và quyền được cấp. MR8M là điểm truy cập cổ điển; Public Edition có các app supplier invoice và reversal tương ứng.

Mọi company code, PO, số chứng từ, ngày tháng và bút toán trong ca là giả định học tập. Không có thao tác cancellation, payment reversal, clearing hoặc reposting trên hệ thật. Mọi Observed trong bài là NOT RUN.

## 2. Chọn đúng loại xử lý trước khi đảo

### 2.1. Cancellation không phải xóa dấu vết

Invoice gốc vẫn cần truy vết cùng cancellation document và các chứng từ liên quan. Người đọc phải thấy được:

~~~text
Chứng từ gốc
   ↓ cancellation reference/status
Cancellation document
   ↓ accounting references
FI documents và trạng thái clearing
   ↓ nếu có correction cần đăng lại
Invoice mới với dữ liệu đúng
~~~

Không xóa dòng invoice gốc khỏi worksheet rồi chỉ giữ cancellation. Không đổi quantity của invoice gốc để giả lập nó đã nhập đúng.

### 2.2. Decision table

| Tình huống | Hướng xem xét | Điều cần xác minh |
|---|---|---|
| Draft/held/parked chưa posted | Sửa/xóa/tiếp tục đúng document lifecycle | Actual status và FI effect |
| Posted invoice sai cần hủy toàn bộ | Cancellation qua LIV | Identity, dependencies, reason/date |
| Supplier credit cho quantity đã invoiced quá | Credit memo theo nghiệp vụ | Quantity/value/reference |
| Điều chỉnh value, giữ total invoiced quantity | Subsequent debit/credit | Basis và chứng từ supplier |
| Chỉ clearing match sai | Reset clearing phù hợp | Không tự đảo invoice đúng |
| Invoice đúng nhưng payment block còn | Clarify/release theo reason | Không cancellation chỉ để bỏ block |
| GR sai nhưng invoice đúng | Phân tích receipt correction riêng | Receipt/invoice dependencies |

Không chọn transaction chỉ vì action có thể làm supplier balance giảm. Cần chọn theo việc gì sai và chứng từ nào phải được sửa.

### 2.3. Credit memo và subsequent credit có tác động quantity khác nhau

SAP mô tả credit memo thông thường giảm tổng quantity đã invoiced trong PO history. Nếu cần điều chỉnh value mà không giảm total invoiced quantity, dùng subsequent credit theo nghiệp vụ phù hợp. Nguồn: [SAP Help – Credit Memo](https://help.sap.com/docs/PRODUCT_ID/b704a8db767040a08100adc846218964/3471b6531de6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.06.34).

Ví dụ độc lập:

- Invoice100 EA, supplier credit cho10 EA giao thiếu: cần xem quantity adjustment.
- Invoice100 EA đúng quantity, supplier giảm giá tổng200.000: không tự tạo quantity credit10 EA bằng cách lấy200.000 chia một đơn giá.

Cancellation của invoice gốc là một quan hệ chứng từ cụ thể. Một credit memo nhập thủ công cho cùng amount không tự chứng minh invoice gốc đã có cancellation status/reference.

### 2.4. Reset clearing không đảo posting gốc

Reset-only gỡ clearing assignment và đưa các matched items về open; original postings vẫn tồn tại. SAP Learning phân biệt reset-only với lựa chọn có thêm reversal trong các tình huống hỗ trợ. Nguồn: [SAP Learning – Performing the Clearing Process](https://learning.sap.com/courses/applying-business-processes-in-accounting-and-financial-close/performing-the-clearing-process_e15cea18-4b57-468e-98ac-17cfffbf8c72).

Do đó:

- Reset clearing không tự sửa quantity trong PO history.
- Reset clearing không tự cancel LIV invoice.
- Cancellation LIV không tự chứng minh clearing cũ đã được reset.
- Reverse payment không đồng nghĩa ngân hàng đã hoàn tiền.

Cần theo dõi từng kết quả bằng đúng document/status evidence.

### 2.5. Không đảo FI đơn lẻ để thay cancellation của LIV

Với invoice phát sinh từ LIV, kế hoạch correction phải xử lý source application và liên kết MM–FI. Một FI entry bù tiền có thể không cập nhật invoice lifecycle hoặc PO history như cancellation LIV.

SAP nêu nguyên tắc reverse ở application nguồn trong tài liệu integrated postings; ví dụ acquisition qua PO phải xử lý ở goods/invoice receipt thay vì chỉ ở Asset Accounting. Nguồn: [SAP Help – Reversing Documents](https://help.sap.com/docs/SAP_ERP/b350210eef6443b6bb3a155840ff905c/66e07051280e1f66e10000000a441470.html).

Nếu có ngoại lệ về period hoặc integration cần giải pháp FI riêng, phải ghi rõ nó là correction theo scope được chốt và kiểm phần MM còn tồn tại. Không gọi một FI-only adjustment là completed LIV cancellation nếu source document chưa được canceled.

## 3. Xác định đúng chứng từ cần đảo

### 3.1. Các số chứng từ không thay thế nhau

| Định danh | Vai trò |
|---|---|
| Supplier invoice reference | Số chứng từ phía supplier |
| LIV invoice document + fiscal year | Chứng từ invoice trong MM/LIV |
| FI document + company code + fiscal year | Journal entry/accounting document |
| PO + item | Giao dịch mua hàng được tham chiếu |
| Material document + year/item | Receipt/return/reversal liên quan |
| Clearing document/date | Quan hệ cleared items trong FI |
| Payment document | Accounting/payment process liên quan |
| Cancellation document/year | Chứng từ hủy và reference đến original |

Không nhập FI document number vào ô yêu cầu LIV invoice document rồi kết luận invoice không tồn tại. Hai hệ number range có thể khác hoặc vô tình trùng số nhưng vẫn là object khác.

### 3.2. Mẫu bản đồ chứng từ

~~~text
Company code:
Supplier / invoicing party:
Supplier reference:
LIV original document / fiscal year:
Original posting date / document date:
PO / item / receipt reference:
FI original document / fiscal year:
Payment / clearing documents:
Follow-on credits / subsequent adjustments:
Cancellation document / fiscal year:
FI cancellation document:
Corrected invoice document, nếu có:
Evidence sources:
~~~

Mỗi reference cần nêu loại chứng từ. Không ghi một danh sách số không có context.

### 3.3. Tìm theo nhiều thuộc tính

Khi chưa biết LIV number:

1. Tìm theo supplier/reference và company code.
2. Kiểm amount/currency và dates.
3. Mở document details để xác nhận PO/items.
4. Kiểm status và original/cancellation references.
5. Drill down sang FI document.
6. Kiểm có invoice khác cùng supplier reference không.

Không chọn invoice chỉ vì amount giống nhau. Một supplier có thể gửi nhiều invoice cùng amount hoặc cùng reference đã nhập sai.

### 3.4. Snapshot trước xử lý

Lưu baseline:

- Original header/items và relevant quantities/amounts.
- Posting/document dates và currency.
- Invoice status, blocking reasons nếu có.
- PO history trước action.
- Net GR/IR quantities và amounts.
- Original FI journal lines.
- Supplier open/cleared status.
- Payment/clearing/follow-on documents.
- Reversal eligibility/messages thực tế.

Snapshot là bằng chứng so sánh. Không đổi original input sau khi đã cancellation rồi nói baseline khác chỉ do “màn hình cập nhật”.

### 3.5. Một invoice nhiều items cần review đủ scope

Nếu invoice có nhiều PO/items, phải xác định action được chọn tác động toàn document hay scope nào được chức năng hỗ trợ. Không giả định nút Reverse chỉ hủy item đang được chọn trong bảng.

Nếu chỉ một phần nghiệp vụ cần điều chỉnh, cân nhắc credit/correction phù hợp và kiểm actual function. Không tự gọi partial credit là full cancellation.

Một reviewer cần thấy danh sách mọi PO/item bị ảnh hưởng trước execution.

## 4. Kiểm điều kiện và dependencies

### 4.1. Status gốc là gì?

| Status thực tế | Cách đọc |
|---|---|
| Draft/held | Chưa mặc định có posted liability |
| Parked | Cần workflow/posting lifecycle; không dùng cancellation posted như mặc định |
| Posted | Có basis để kiểm cancellation |
| Posted, blocked for payment | Invoice đã post; block là lớp riêng |
| Already canceled | Không tạo cancellation lặp cho original |
| Cancellation document | Không xử lý như original invoice thông thường |
| Technical/error state | Kiểm actual update result trước retry |

SAP Help nêu điều kiện original chưa bị canceled và không phải cancellation document của chứng từ khác trong nhánh Reversals. Nguồn: [SAP Help – Reversals](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/4071b6531de6b64ce10000000a174cb4.html).

Một lỗi hiển thị sau action không chứng minh không có document được tạo. Phải tìm theo original và reversal reference trước khi bấm lại.

### 4.2. Cleared invoice: không áp một quy tắc UI cho mọi landscape

General FI reversal có thể yêu cầu reset clearing trước khi reverse. Nhưng không được suy mọi LIV cancellation đều bị hệ chặn nếu invoice đã cleared.

SAP KBA cho Public Edition mô tả MM invoice reversal và FI clearing là các luồng tách; hệ có thể cho reverse cleared supplier invoice mà không reset clearing cũ, tạo thêm open item. Nguồn: [SAP KBA 3810049 – Invoice reversal allowed for cleared documents](https://userapps.support.sap.com/sap/support/knowledge/en/3810049).

Vì vậy precheck phải ghi:

- Invoice có clearing document nào?
- Clearing đó gồm các items nào khác?
- Payment đã đến bước nào?
- Reset-only hay reset-with-reversal đang được cân nhắc?
- Sau cancellation sẽ còn open item nào?
- Ai xử lý payment/clearing theo quy trình FI?

Technical ability to reverse không chứng minh payment situation đã được giải quyết.

### 4.3. Paid invoice cần tách accounting và thực tế thanh toán

Với invoice đã thanh toán, kiểm:

- Payment posting và clearing.
- Payment medium/bank status.
- Check/transfer đã thực hiện hay chỉ proposal.
- Cash discount, withholding tax, FX và fees.
- Supplier refund/credit hoặc offset dự kiến.
- Các invoice khác nằm trong cùng clearing/payment.

Không ghi “supplier chưa nhận tiền” chỉ vì đã reverse payment document. Không reset cả clearing group mà chưa biết các invoice khác bị mở lại.

Bài không đưa lệnh payment reversal chung cho mọi phương thức. Cần kế hoạch có document scope và người xử lý FI rõ ràng.

### 4.4. Follow-on documents

Tìm:

- Credit memos.
- Subsequent debits/credits.
- Invoice reduction và các chứng từ đi kèm.
- Down payment/prepayment links.
- GR/IR account maintenance.
- Revaluation/settlement.
- Returns, receipt reversal và subsequent delivery.
- Integration documents.

Số dư hiện tại là kết quả của cả chain. Nếu chỉ reverse invoice giữa chain, quantity/value hoặc eligibility có thể khác ca đơn giản.

Không có quy tắc “đảo toàn bộ mọi chứng từ sau nó” áp dụng máy móc. Xác định dependencies và business purpose rồi chọn trình tự phù hợp.

### 4.5. Period, posting date và reversal reason

Cần xác nhận MM period và FI posting period theo actual process. Một original đã post được trước đây không bảo đảm ngày đó còn dùng được cho cancellation hôm nay.

SAP có KBA về lỗi allowed posting periods khi reverse supplier invoice với ngày thuộc MM period đã đóng. Nguồn: [SAP KBA 3754916 – Allowed posting period error when reversing supplier invoice](https://userapps.support.sap.com/sap/support/knowledge/en/3754916).

Không tự mở lại period hoặc chọn ngày để che ảnh hưởng kỳ. Ghi reason/date được chốt và expected impact theo kỳ.

### 4.6. Authorization và app availability

Nếu Reverse button không xuất hiện, kiểm status, business role/catalog và release scope trước khi kết luận system defect. SAP có KBA riêng về tình huống Reverse button missing trong Supplier Invoices List. Nguồn: [SAP KBA 3750266 – Reverse Button Missing for Supplier Invoice Documents](https://userapps.support.sap.com/sap/support/knowledge/en/3750266).

Không dùng tài khoản người khác hoặc thao tác FI khác chỉ để vượt restriction chưa rõ nguyên nhân.

## 5. Chuẩn bị reversal reason và ngày ghi sổ

### 5.1. Không hard-code mã reason theo trí nhớ

Các mã như01/02 có thể được cấu hình với semantics khác nhau. Bài không quy định một mã luôn có nghĩa “current period” hoặc “closed period”.

Cần đọc:

- Description của reason.
- Có cho alternative posting date không.
- Negative posting có được phép/áp dụng không.
- Các điều kiện company code/document type liên quan.
- Scope áp dụng của cancellation function.

SAP Learning mô tả reversal reason có thể quyết định cho phép reversal date khác original date; normal reversal và negative posting có tác động transaction figures khác nhau. Nguồn: [SAP Learning – Configuring Document Reversal](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/configuring-document-reversal).

Không dùng ví dụ normal debit/credit của bài để kết luận mọi report turnover đều tăng theo cùng cách nếu hệ dùng negative posting.

### 5.2. Các ngày cần giữ riêng

| Ngày | Ý nghĩa |
|---|---|
| Supplier document date | Ngày chứng từ supplier |
| Original posting date | Kỳ original accounting impact |
| Cancellation posting date | Kỳ reversal impact |
| Corrected invoice posting date | Kỳ invoice mới |
| Clearing date | Ngày FI clearing theo evidence |
| Key date báo cáo | Mốc tính net balance/history cần phân tích |

Giữ cả dates gốc và dates mới trong evidence. Không thay original date bằng reversal date để làm bảng đơn giản hơn.

### 5.3. Kết quả khi cancellation khác kỳ

Ví dụ logic độc lập:

- Original thuộc tháng11.
- Cancellation thuộc tháng12.
- Báo cáo tại30/11 vẫn có original effect.
- Báo cáo lũy kế sau cancellation có cả original và cancellation.
- Movement report riêng tháng12 chỉ có cancellation, và invoice mới nếu đã posted tháng12.

Không gọi tháng11 “đã không còn invoice” nếu cancellation mới được post tháng12. Nếu cần closing adjustment hoặc correction kỳ cũ, đó là scope kế toán riêng cần evidence.

## 6. Quy trình cancellation có thể kiểm chứng

### 6.1. Điểm truy cập theo môi trường

Public Edition Best Practices mô tả dùng Supplier Invoices List F1060A, tìm supplier invoice, mở detail, chọn Reverse, nhập reason và posting date. Nguồn: [SAP Help – Reverse Invoice, Procurement of Direct Materials](https://help.sap.com/docs/s4hana-cloud-best-practices/procurement-of-direct-materials-j45-fr/reverse-invoice-optional).

Trong môi trường cổ điển có MR8M, dùng chức năng Cancel Invoice Document theo quyền/release tương ứng. Không lấy default date hoặc supplier mẫu của tài liệu làm dữ liệu thật của tổ chức.

### 6.2. Các bước thực hành

1. Mở original qua LIV display/list.
2. Xác nhận document/year/company code/supplier/reference.
3. Kiểm toàn bộ items và FI follow-on documents.
4. Kiểm cancellation eligibility, clearing/payment và dependencies.
5. Ghi expected net history/accounting sau action.
6. Chọn cancellation/reversal đúng chức năng.
7. Nhập reason và posting date đã được xác nhận.
8. Kiểm messages trước khi tiếp tục.
9. Thực hiện action trong môi trường được phép.
10. Lưu cancellation document/year và actual result.
11. Đọc lại original/cancellation trong LIV.
12. Đối chiếu PO history và FI.
13. Xử lý remaining open items/reposting theo scope.

Không áp các bước này như macro click. Nếu có message mới, dừng dependent action để hiểu actual update status và nguyên nhân.

### 6.3. Nếu thông báo yêu cầu clear FI

Một SAP KBA Public Edition mô tả supplier invoice/credit memo đã reversed nhưng journal entries chưa cleared; có thể thấy message M8282 yêu cầu manually clear FI documents. Nguồn: [SAP KBA 2898751 – Journal entry clearing after invoice reversal](https://userapps.support.sap.com/sap/support/knowledge/en/2898751).

Do đó cần báo cáo riêng:

~~~text
LIV cancellation: thành công/chưa thành công theo evidence.
PO history: expected net/actual net.
FI posting: documents và amounts.
FI clearing: đã/chưa, clearing reference nếu có.
Remaining action:
~~~

Không bấm cancellation lần nữa chỉ vì FI open items còn hiện. Net0 và cleared status là hai tiêu chí khác nhau.

### 6.4. Nếu action trả lỗi hoặc timeout

Trước retry:

- Mở lại original status.
- Tìm cancellation reference/document đã tạo.
- Kiểm FI documents/update log.
- Kiểm timestamp và người thực hiện.
- Ghi actual message text/number.
- Xác định có partial/incomplete integration cần support không.

Nếu không xác minh được kết quả, ghi UNKNOWN/INCONCLUSIVE và giữ evidence. Không tạo invoice mới để thử “bù” khi original cancellation chưa rõ.


## 7. Ca chính: hủy invoice nhập sai, giữ invoice đúng và đăng lại

### 7.1. Bối cảnh và assumptions

Company code học tập L560, currency VND, fiscal year2026.

Supplier đã gửi chứng từ đúng cho đợt invoice mới, nhưng người nhập SAP ghi sai quantity ở cả hai item và sai price item10. Original invoice sai đã posted. Bộ phận có thẩm quyền đã chốt hủy toàn original sai rồi nhập lại theo chứng từ hợp lệ.

Giả định:

- PO4500963001 có item10 và20.
- Hàng hóa thông thường, material standard price S.
- Standard price bằng PO price và không đổi trong ca.
- Valuated GR, PO-based IV, không bật GR-based IV.
- Đơn vị invoice và PO đều EA, price theo1 EA.
- Không tax, delivery costs, discount, FX, withholding tax hoặc rounding.
- Không subsequent debit/credit, return, maintenance hoặc revaluation.
- Không có goods movement hoặc price change giữa original sai và cancellation.
- Original sai chưa paid, supplier line chưa cleared.
- Không có payment-medium hoặc clearing dependency.
- Reason và ngày cancellation hợp lệ trong periods được phép.
- Mô hình dùng normal debit/credit, không negative posting.
- Không yêu cầu đảo GR; receiving evidence xác nhận GR đúng.
- Các số chứng từ dưới đây là nhãn giả định để học đối chiếu, không phải kết quả chạy SAP.

### 7.2. PO, GR và invoice đúng đã có trước

| Dữ kiện | Item10 | Item20 |
|---|---:|---:|
| PO ordered quantity | 100 EA | 50 EA |
| PO/standard unit price | 120.000 | 200.000 |
| Net GR đã post | 60 EA | 30 EA |
| Invoice đúng trước đó P1 | 20 EA | 10 EA |
| P1 unit price | 120.000 | 200.000 |
| P1 amount | 2.400.000 | 2.000.000 |

GR value:

~~~text
Item10: 60 × 120.000 = 7.200.000
Item20: 30 × 200.000 = 6.000.000
Tổng GR credit GR/IR = 13.200.000
~~~

P1 total =4.400.000.

Trước original sai, receipt chưa invoiced:

~~~text
Item10: 60 − 20 = 40 EA → 4.800.000
Item20: 30 − 10 = 20 EA → 4.000.000
GR/IR credit residual   → 8.800.000
~~~

P1 là invoice hợp lệ cần giữ. Không đưa P1 vào cancellation chỉ vì cùng PO/supplier.

### 7.3. Original sai I0 và dữ liệu đúng cần repost I1

| Dữ kiện | Item10 I0 sai | Item20 I0 sai | Item10 I1 đúng | Item20 I1 đúng |
|---|---:|---:|---:|---:|
| Quantity | 30 EA | 15 EA | 25 EA | 12 EA |
| Unit price | 126.000 | 200.000 | 120.000 | 200.000 |
| Item amount | 3.780.000 | 3.000.000 | 3.000.000 | 2.400.000 |
| Amount theo PO price cho quantity đó | 3.600.000 | 3.000.000 | 3.000.000 | 2.400.000 |
| Price difference trong mô hình | 180.000 | 0 | 0 | 0 |

I0 total =6.780.000.

I1 total cần đăng lại =5.400.000.

Chênh lệch liability giữa input sai và đúng:

~~~text
6.780.000 − 5.400.000 = 1.380.000
~~~

Trong đó:

~~~text
Quantity/value basis giảm = 6.600.000 − 5.400.000 = 1.200.000
Price difference giảm     = 180.000
Tổng                       = 1.380.000
~~~

Không dùng subsequent credit1.380.000 như một lựa chọn mặc định nếu mục tiêu đã chốt là hủy toàn original sai và sửa cả quantity history.

### 7.4. Bản đồ chứng từ giả định

| Vai trò | Nhãn học tập |
|---|---|
| PO | 4500963001 |
| GR document | GR-G1/2026 |
| Invoice đúng trước đó | P1/2026 |
| FI của P1 | FI-P1/2026 |
| LIV invoice sai | I0/2026 |
| FI của invoice sai | FI-I0/2026 |
| LIV cancellation của I0 | C0/2026 |
| FI của cancellation | FI-C0/2026 |
| LIV invoice đúng đăng lại | I1/2026 |
| FI của invoice đúng | FI-I1/2026 |

Dùng nhãn khác nhau để tránh giả định MM/FI luôn có cùng number. Khi chạy hệ thật, thay bằng actual document keys và giữ company code/year cần thiết.

### 7.5. Accounting trước cancellation

GR-G1:

| Dòng | Nợ | Có |
|---|---:|---:|
| Stock, hai items | 13.200.000 | — |
| GR/IR | — | 13.200.000 |

P1:

| Dòng | Nợ | Có |
|---|---:|---:|
| GR/IR | 4.400.000 | — |
| Supplier | — | 4.400.000 |

I0:

| Dòng | Nợ | Có |
|---|---:|---:|
| GR/IR item10 | 3.600.000 | — |
| GR/IR item20 | 3.000.000 | — |
| Price difference item10 | 180.000 | — |
| Supplier | — | 6.780.000 |

Theo assumptions S của ca, invoice amount và GR/IR clearing amount khác nhau ở180.000.

SAP mô tả standard-price materials ghi price variances vào difference account; MAP có cách phân bổ khác theo stock coverage. Nguồn: [SAP Help – Posting Price Variances](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/5a70b6531de6b64ce10000000a174cb4.html).

### 7.6. Baseline sau I0 sai

| Chỉ tiêu | Item10 | Item20 |
|---|---:|---:|
| Net GR | 60 EA | 30 EA |
| Net IR = P1 + I0 | 50 EA | 25 EA |
| GR−IR gap | 10 EA | 5 EA |
| Credit GR/IR residual | 1.200.000 | 1.000.000 |

Total credit residual =2.200.000.

Supplier liability trong scope trước payment:

~~~text
P1 4.400.000 + I0 6.780.000 = 11.180.000
~~~

Price difference scope =debit180.000.

Đây là baseline cần so sau cancellation. Không lấy PO ordered quantity100/50 trừ current invoice30/15 để tính GR/IR gap.

### 7.7. Expected cancellation C0

Trong assumptions đơn giản đã nêu, mô hình C0:

| Dòng | Nợ | Có |
|---|---:|---:|
| Supplier | 6.780.000 | — |
| GR/IR item10 | — | 3.600.000 |
| GR/IR item20 | — | 3.000.000 |
| Price difference item10 | — | 180.000 |
| Tổng | 6.780.000 | 6.780.000 |

Expected quantity effect:

~~~text
I0 item10 +30 EA + C0 item10 −30 EA = 0
I0 item20 +15 EA + C0 item20 −15 EA = 0
~~~

Không suy C0 tạo goods return. GR60/30 vẫn giữ nguyên vì receipt đúng không bị đảo trong ca.

Bảng C0 là mô hình của baseline này. Ngoài assumptions, actual cancellation posting phải được đọc lại; không kỳ vọng luôn copy đảo từng FI line bất kể history.

### 7.8. Net history sau C0, trước I1

| Chỉ tiêu | Item10 | Item20 |
|---|---:|---:|
| P1 quantity | +20 EA | +10 EA |
| I0 quantity | +30 EA | +15 EA |
| C0 quantity effect | −30 EA | −15 EA |
| Net IR | 20 EA | 10 EA |
| Net GR | 60 EA | 30 EA |
| GR−IR gap | 40 EA | 20 EA |

GR/IR sau cancellation:

~~~text
Total debit IR = P1 4.400.000 + I0 6.600.000
Total credit   = GR13.200.000 + C0 6.600.000

Signed balance = 11.000.000 − 19.800.000
               = −8.800.000
~~~

Nếu chỉ tính current economic IR basis sau net I0/C0, cũng được credit8.800.000.

Supplier scope sau cancellation:

~~~text
Credit P1 + Credit I0 − Debit C0
= 4.400.000 + 6.780.000 − 6.780.000
= 4.400.000 liability
~~~

Price difference I0/C0 net0 trong mô hình.

GR/IR không về0 sau cancellation là expected: còn hàng đã nhận nhưng chưa được invoiced. Không dùng MR11 để xóa8.800.000 khi invoice đúng I1 còn cần post và các đợt invoice khác vẫn có thể được kỳ vọng.

### 7.9. Đọc original và cancellation links

Expected cần kiểm trên actual system:

- I0 có canceled/reversal relationship phù hợp.
- C0 chỉ về đúng I0/year, không về P1.
- Quantity và amount của cancellation phù hợp original scope.
- FI-C0 có source reference đến cancellation.
- FI-I0 và FI-C0 được tìm bằng link, không chỉ bằng cùng amount.
- PO history giữ P1, I0 và C0, với net effect đúng.
- Payment/clearing state được đọc riêng.

Một cancellation document có supplier debit6.780.000 chưa đủ nếu nó thuộc invoice khác.

### 7.10. Repost invoice đúng I1

Chỉ tiếp tục sau khi cancellation result đủ rõ và đã có source data đúng.

Kiểm trước repost:

- Supplier/company code/reference hợp lệ.
- Correct quantity25 EA và12 EA.
- Correct unit price120.000 và200.000.
- PO/items đúng.
- Tax/currency/cost assumptions trong test vẫn đúng.
- Duplicate check được đọc theo actual result; không đổi reference tùy ý để vượt check.
- Current PO history vẫn như baseline sau cancellation.
- Chọn posting date và workflow đúng scope.

Expected I1:

| Dòng | Nợ | Có |
|---|---:|---:|
| GR/IR item10 | 3.000.000 | — |
| GR/IR item20 | 2.400.000 | — |
| Supplier | — | 5.400.000 |

Không copy lại quantity30/15 từ original sai rồi chỉ sửa header amount. Mỗi item cần khớp source data.

### 7.11. Net sau P1 + I0 + C0 + I1

| Chỉ tiêu | Item10 | Item20 |
|---|---:|---:|
| Net IR | 20+30−30+25 =45 EA | 10+15−15+12 =22 EA |
| Net GR | 60 EA | 30 EA |
| GR−IR gap | 15 EA | 8 EA |
| Credit GR/IR residual | 1.800.000 | 1.600.000 |

Total credit residual3.400.000.

Supplier liability scope:

~~~text
4.400.000 + 6.780.000 − 6.780.000 + 5.400.000
= 9.800.000
~~~

GR/IR debit net từ invoices/cancellation:

~~~text
4.400.000 + 6.600.000 − 6.600.000 + 5.400.000
= 9.800.000
~~~

Đối chiếu GR credit13.200.000:

~~~text
9.800.000 − 13.200.000 = −3.400.000
~~~

Price difference180.000−180.000=0 theo assumptions.

Không ghi invoice history bằng0 sau toàn chuỗi. P1 và I1 vẫn là invoices hợp lệ.

### 7.12. Control matrix của ca

| Mốc | Net IR item10 | Net IR item20 | Supplier liability | Credit GR/IR |
|---|---:|---:|---:|---:|
| Sau P1, trước I0 | 20 | 10 | 4.400.000 | 8.800.000 |
| Sau I0 | 50 | 25 | 11.180.000 | 2.200.000 |
| Sau C0 | 20 | 10 | 4.400.000 | 8.800.000 |
| Sau I1 | 45 | 22 | 9.800.000 | 3.400.000 |

Các liability figures giả định chưa có payment/clearing khác; không dùng thay actual supplier open-item balance ngoài scope.

Observed toàn ca: NOT RUN. Không có actual document numbers, screenshots hoặc log từ SAP.

## 8. Vì sao cancellation không luôn đảo đúng từng dòng FI gốc

### 8.1. Amount/quantity hủy và account movement là hai lớp

SAP mô tả invoice cancellation như special credit memo; postings tuân theo credit-memo rules và phụ thuộc các GR/invoices đã post. Vì vậy reversal không nhất thiết đảo chính xác từng posting được tạo lúc original invoice. Nguồn: [SAP Help – Postings for Credit Memos](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/3d71b6531de6b64ce10000000a174cb4.html).

Phân biệt:

- Amount/quantity cần hủy lấy theo original document.
- GR/IR clearing value và offset allocation được xác định theo logic posting tại cancellation.
- Actual account lines cần được giải thích theo history/valuation context.

Không lấy bảng đảo đối xứng của phần7 làm một assertion chung cho mọi material/service/currency.

### 8.2. Những thay đổi giữa original và cancellation

Cần điều tra khi có:

- Các invoice khác với price khác.
- Subsequent debit/credit.
- GR hoặc return/reversal thêm.
- Stock consumption làm coverage khác.
- MAP/valuation thay đổi.
- Historical PO conditions hoặc account assignment.
- Foreign currency và exchange-rate context.
- Service/GR/IR clearing indicators.
- Account maintenance hoặc settlement.

Không kết luận difference là defect chỉ vì reversal line không bằng original line nhân−1.

### 8.3. Ví dụ kiểm allocation không đối xứng

Ca phân tích độc lập, chỉ cung cấp partial accounting evidence:

- Original supplier credit1.100.000.
- Original debit GR/IR1.000.000 và debit stock100.000.
- Cancellation supplier debit1.100.000.
- Actual cancellation credit GR/IR1.020.000 và credit stock80.000.

Cả hai documents đều cân bằng về total. Nhưng net theo account:

| Account | Original + cancellation |
|---|---:|
| Supplier | 0 |
| GR/IR | Credit20.000 |
| Stock | Debit20.000 |

Bảng này không chứng minh hai allocations đúng hay sai. Cần PO history, receipts/invoices, price control, valuation và actual comparison basis để giải thích.

Không post một journal20.000 để ép từng account net0 trước khi biết nguyên nhân. Không nói supplier đã refund tiền vì supplier posting net0.

### 8.4. Services cần đọc indicators riêng

SAP KBA có tình huống cancellation/credit memo của service PO với GR-based IV nhưng không service-based IV, nơi posting vào GR/IR thay vì expense như người dùng kỳ vọng. Nguồn: [SAP KBA 2726185 – Posting logic of invoice cancellation for services](https://userapps.support.sap.com/sap/support/knowledge/en/2726185).

Khi xử lý service invoice, kiểm:

- Service entry/acceptance document.
- GR-based và service-based IV indicators.
- GR/IR clearing/final-invoice semantics trong process.
- Partial invoices và credits đã có.
- Account assignment và actual expense/GR/IR lines.

Không dùng stock-material example để tính expense reversal cho service PO.

### 8.5. Ngoại tệ và account assignment

Nếu cancellation sinh exchange-rate/analytical assignment error, lưu actual message và original/cancellation proposal.

SAP KBA Public Edition mô tả một lỗi analytical account assignment liên quan exchange-rate difference reversal và WBS, đồng thời nhắc cancellation không nhất thiết reverse mọi original posting theo cùng cách. Nguồn: [SAP KBA 3765464 – Analytical account assignment during invoice cancellation](https://userapps.support.sap.com/sap/support/knowledge/en/3765464).

KBA có giải pháp trong scope cụ thể của nó. Không tự áp thay account determination cho mọi lỗi WBS hoặc FX. Functional consultant cần đối chiếu applicability với cấu hình và nhóm phụ trách.

### 8.6. Chứng minh residual thay vì che residual

Nếu sau cancellation còn value:

1. Chốt account/currency/key date.
2. Liệt kê original và cancellation FI lines.
3. Liệt kê follow-on documents trong scope.
4. Tính net quantity và net value theo đúng semantics.
5. Tách residual expected với phần chưa giải thích.
6. Kiểm actual allocation rules/context.
7. Ghi owner và next action.

Một residual có lời giải thích hợp lệ khác với một khoản chưa hiểu. Báo cáo cần thể hiện khác nhau.


## 9. Các tình huống mở rộng phải kiểm riêng

### 9.1. Duplicate invoice

Ca độc lập:

- GR30 EA ×60.000, credit GR/IR1.800.000.
- Invoice hợp lệ D1:30 EA, debit GR/IR1.800.000.
- Duplicate D2:30 EA, debit GR/IR1.800.000.
- Không tax/cost/FX/price difference.
- Chưa paid hoặc cleared; mọi cancellation preconditions khác đạt.

Trước correction:

~~~text
Net GR = 30 EA
Net IR = 30 + 30 = 60 EA
GR/IR debit residual = 3.600.000 − 1.800.000 = 1.800.000
Supplier liability = 3.600.000
~~~

Nếu đã xác định D2 là duplicate cần hủy, expected cancellation−30 EA và supplier debit1.800.000.

Sau đó:

~~~text
Net IR = 30 + 30 − 30 = 30 EA
GR/IR balance = 0
Supplier liability scope = 1.800.000
~~~

Phải giữ D1 hợp lệ và link D2 với cancellation đúng. Chỉ nhìn net balance không chứng minh đã hủy đúng document theo quyết định.

Nếu một invoice đã paid, dùng nhánh payment/clearing review trước; không chuyển assumptions của ca unpaid sang ca paid.

### 9.2. Sai GR reference nhưng PO aggregate có thể vẫn đúng

Trong GR-based IV, SAP mô tả invoice gắn với individual deliveries/GR documents, và có thể xem assignment trong PO history. Nguồn: [SAP Help – Goods-Receipt-Based Invoice Verification](https://help.sap.com/docs/SAP_ERP/7de135920d6b44298b1d498e57882cf6/a97eb65334e6b54ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest).

Ca độc lập:

- GR-A12 EA.
- GR-B8 EA.
- Invoice8 EA đáng lẽ tham chiếu GR-A, nhưng nhập vào GR-B.
- Price/amount giống nhau trong ca.
- Quyết định correction đã chốt là cancel và nhập lại đúng reference.

Trước cancellation, PO total IR8 EA. Sau cancellation về0. Sau repost đúng vẫn IR8 EA.

Nếu chỉ kiểm total IR8, trước và sau correction không khác. Cần kiểm:

| Reference | Trước correction | Sau corrected repost |
|---|---:|---:|
| GR-A | IR0 EA | IR8 EA |
| GR-B | IR8 EA | IR0 EA |
| Total PO item | IR8 EA | IR8 EA |

Không đảo cả hai GR nếu physical receipts đúng. Không tắt GR-based indicator chỉ để tránh kiểm reference.

### 9.3. Paid/cleared invoice mà cancellation vẫn được hệ cho phép

Ca accounting độc lập, không phải hướng dẫn thực hiện:

- Original invoice supplier credit1.000.000.
- Payment supplier debit1.000.000, bank credit1.000.000.
- Original và payment đã cleared.
- Sau đó LIV cancellation được thực hiện trong landscape cho phép, supplier debit1.000.000.
- Không có payment reset/reversal hoặc bank refund trong dữ kiện.

Tổng supplier postings sau cancellation:

~~~text
Original credit1.000.000
Payment debit1.000.000
Cancellation debit1.000.000
Net supplier debit1.000.000
~~~

Điều cần giải thích là additional supplier debit/open item và clearing links hiện tại. Không ghi “mọi thứ về0” vì original đã canceled.

Bank credit1.000.000 chưa bị thay đổi bởi dữ kiện cancellation. Không coi việc có cancellation document là evidence supplier đã trả lại tiền.

SAP KBA Public Edition xác nhận có tình huống reverse cleared invoice không reset clearing và có thể tạo additional open item. Nguồn: [SAP KBA 3810049 – Invoice reversal allowed for cleared documents](https://userapps.support.sap.com/sap/support/knowledge/en/3810049).

Kế hoạch thực tế phải phối hợp FI để xác định reset/reversal/reallocation/refund cần làm theo tình trạng thật. Nếu cùng clearing chứa nhiều invoices, review mọi item bị ảnh hưởng.

### 9.4. Reset-only trong ví dụ paid invoice

Nếu chỉ reset clearing của original/payment, posting original credit và payment debit vẫn tồn tại. Số dư account có thể vẫn bằng0 trước cancellation, nhưng items đã open lại.

Reset-only không tự tạo bank debit để đối ứng bank credit cũ. Muốn đánh giá payment reversal phải xem action/document riêng và trạng thái thực tế ngoài accounting.

Không mô tả reset-only là “hủy payment” trong tài liệu thao tác. Dùng đúng từ để người thực hiện không hiểu sai hậu quả.

### 9.5. Posted nhưng blocked for payment

Một invoice blocked vẫn có thể là posted document cần cancellation nếu dữ liệu sai. Nếu invoice đúng và chỉ còn variance cần chấp thuận, có thể mục tiêu là release thay vì cancel/repost.

SAP Help mô tả trong Supplier Invoices List có thể mở invoice Posted hoặc Blocked for Payment để review, reverse hoặc release theo chức năng hỗ trợ. Nguồn: [SAP Help – Create Supplier Invoice – Advanced](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/f9467657a11a0522e10000000a44147b.html?version=LATEST).

Không hủy rồi đăng lại cùng dữ liệu chỉ để mong block biến mất. Nếu nguyên nhân còn, invoice mới vẫn phải được checks theo current setup.

Nếu cancellation kết thúc original workflow, vẫn cần xác minh invoice mới có workflow/block gì; không copy approval status từ original sang invoice mới.

### 9.6. ERS và settlement-generated invoices

ERS invoice có lifecycle settlement riêng. Không áp quy trình manual cancellation của ca chính.

SAP có KBA Public Edition về tình huống invoice tạo từ ERS yêu cầu xử lý qua goods movement/ERS settlement; có thể có dependency ngăn direct GR reversal. Nguồn: [SAP KBA 3766091 – Cannot Delete Supplier Invoice Created via ERS](https://userapps.support.sap.com/sap/support/knowledge/en/3766091).

Bước phân tích:

- Xác nhận entry type và ERS indicator.
- Kiểm GR/return/cancellation nào là đúng với sự kiện.
- Đọc actual message và settlement job log.
- Xác nhận cách tạo credit/cancellation trong ERS process.
- Kiểm sau xử lý receipt/invoice history và FI.

Không đổi message từ error sang warning hoặc đảo GR đúng chỉ để làm nút manual cancel hoạt động. Không giả định mọi release và settlement scenario có cùng trình tự.

### 9.7. Tax, withholding và electronic documents

Ca chính không có tax. Với invoice thật cần kiểm:

- Tax lines và base/currency.
- Tax reporting date và reversal date controls.
- Withholding/cash discount implications.
- Electronic document status/source linkage nếu process có dùng.
- Localized cancellation/correction requirements được tổ chức áp dụng.

SAP có KBA Public Edition về tax reporting date error khi posting/reversing supplier invoice. Đây là một control riêng cần kiểm theo actual context. Nguồn: [SAP KBA 3421574 – Correct the tax reporting date](https://userapps.support.sap.com/sap/support/knowledge/en/3421574).

Không thay tax date hoặc tax amount tùy ý để bỏ lỗi. Bài không quy định thủ tục pháp lý hoặc mức thuế cho một jurisdiction.

Nếu invoice nằm trong electronic/self-billing process, cancellation source và status bên ngoài phải được kiểm riêng theo localization. Một LIV document canceled không tự chứng minh mọi external acknowledgment đã hoàn tất.

### 9.8. Reverse and Copy không phải chức năng phổ quát

Một số tài liệu SAP có chức năng Reverse and Copy trong scope kích hoạt riêng, ví dụ US Federal Government integration. Nguồn: [SAP Help – Changing Copied Posted Invoice Documents](https://help.sap.com/docs/SAP_ERP/662938e0dcc14a4d935928f800fb6372/3cf4cc53a8b77214e10000000a174cb4.html?version=6.06.latest).

Không yêu cầu mọi người học tìm nút này. Nếu môi trường không có, vẫn có thể thiết kế cancellation và corrected entry như hai bước được theo dõi riêng theo chức năng hiện hữu.

Nếu có copy, mọi dữ liệu copy vẫn phải được kiểm. Copy cả lỗi quantity/reference rồi post lại sẽ tái tạo vấn đề.

### 9.9. Sai supplier hoặc company code

Không dùng cancellation credit của supplier A để coi liability của supplier B đã được sửa. Phải giữ từng supplier/company code trong control.

Một cancellation đúng original sai supplier chỉ là một phần của correction; invoice đúng cần được nhập với invoicing party và organizational data hợp lệ.

Không sửa master data để biến original thành supplier khác. Không dùng cùng amount làm bằng chứng hai documents thuộc đúng chuỗi.

## 10. Đối chiếu PO history sau cancellation

### 10.1. Net quantity và displayed rows

PO history có thể chứa original, cancellation và repost. Số dòng tăng là expected; không phải lúc nào cũng xóa original row khỏi history.

Mẫu đối chiếu:

| Loại | Document/year | Quantity effect | Invoice value effect | Reference |
|---|---|---:|---:|---|
| Original invoice | Theo actual | +q | +value | PO/item/GR |
| Cancellation | Theo actual | −q theo cancellation semantics | −value theo scope | Original |
| Corrected invoice | Theo actual | +q đúng | +value đúng | PO/item/GR đúng |

Các report có thể hiển thị credit/cancellation quantity là số dương với debit/credit indicator riêng. Không cộng raw number mà bỏ indicator.

### 10.2. Net quantity không phải tổng tuyệt đối

Ví dụ30 và30 ở hai dòng invoice/cancellation có thể có net0, không phải60.

Cần normalize theo semantic:

~~~text
Normalized IR quantity =
Invoice quantities
− Cancellation quantities của invoices
− Credit quantities phù hợp
+ Cancellation effect của credits phù hợp
~~~

Subsequent value adjustments không được tùy ý đưa vào quantity total như ordinary invoice.

Khi source report đã cung cấp net quantity, không trừ cancellation thêm một lần.

### 10.3. Invoice value và clearing value

Trong một số context, PO history có invoice value và GR/IR clearing value khác nhau. Khi đối chiếu FI, chọn field phản ánh khoản actual posted vào GR/IR, không chỉ supplier invoice total.

Với ca chính I0:

- Invoice amount6.780.000.
- GR/IR debit6.600.000.
- Price difference180.000.

Dùng6.780.000 để kiểm supplier; dùng6.600.000 để kiểm GR/IR. Không buộc hai control cùng một amount.

### 10.4. GR quantity giữ nguyên nếu chỉ hủy invoice

Nếu chỉ cancellation invoice được thực hiện và không có goods movement khác:

- Net GR giữ như baseline.
- Net IR thay đổi theo cancellation.
- Receipt-vs-invoice gap thay đổi.
- Tồn kho physical quantity không được coi là đã return.

Nếu actual GR cũng thay đổi, tìm material document/job/integration action liên quan. Không gán mọi thay đổi cho MR8M chỉ vì xảy ra gần thời điểm.

### 10.5. Prior invoices và other items

Đối chiếu đủ:

- Prior valid invoice vẫn tồn tại và net effect đúng.
- Cancellation không làm mất unrelated item.
- Repost không duplicate prior quantity.
- Multiple account assignments không bị bỏ sót.
- Goods/delivery-cost components được đọc đúng scope.

Trong ca chính, sau C0 phải còn P1 quantity20/10. Nếu worksheet thành0/0, có khả năng đã bỏ P1 hoặc chọn sai scope.

### 10.6. History khác kỳ

Báo cáo lũy kế tại một ngày cần dùng postings đến ngày đó. Nếu cancellation tháng sau, original vẫn nằm trong snapshot trước cancellation.

Không cộng cancellation vào tháng trước chỉ vì nó tham chiếu invoice tháng trước. Có thể trình bày subsequent event riêng để giải thích current status.

## 11. Đối chiếu FI sau cancellation

### 11.1. Tìm FI bằng source relationship

Mở journal entries/follow-on documents từ LIV original và cancellation nếu chức năng hỗ trợ. Xác nhận:

- Company code/fiscal year.
- Source document type/key.
- Reversal/cancellation relationship.
- Supplier/currency.
- Posting date/reason.
- Amount và relevant account assignments.

Không chỉ chạy amount search rồi gán kết quả đầu tiên.

### 11.2. Bốn controls độc lập

| Control | Cần chứng minh |
|---|---|
| Document balancing | Debit=credit hoặc accounting balance hợp lệ theo view |
| Original/cancellation scope | Đúng supplier, PO/items, amount/quantity relation |
| Net account impact | Supplier, GR/IR và other accounts được giải thích |
| Clearing status | Actual open/cleared state và references |

Một document cân không chứng minh nó thuộc đúng PO. Một pair net0 không chứng minh đã cleared. Một item cleared không chứng minh cancellation history đúng.

### 11.3. Supplier line

Kiểm:

- Original liability amount.
- Cancellation supplier debit/credit direction.
- Clearing của original đã có trước hay mới phát sinh.
- Cancellation line có còn open không.
- Repost tạo liability mới bao nhiêu.
- Payment/reallocation/refund documents nếu có.

Trong ca chính unpaid, expected net liability cuối9.800.000 gồm P1+I1. Trong ca paid độc lập, cancellation có thể tạo supplier debit cần xử lý thêm. Không dùng một expected chung.

### 11.4. GR/IR line

Chọn cùng PO/item/account/currency/key date.

Bài dùng signed balance:

~~~text
GR/IR signed balance = Debit − Credit
~~~

Cần đọc cả total balance và FI line status. SAP mô tả GR/IR postings cùng PO/item được cập nhật nhưng không mặc định cleared ngay khi có dòng đối ứng. Nguồn: [SAP Help – GR/IR Clearing Account](https://help.sap.com/doc/8353d7531a4d424de10000000a174cb4/700_SFIN3E%20006/en-US/f47fd1538cdf4608e10000000a174cb4.html).

Nếu I0/C0 pair net0 nhưng remaining GR chưa invoiced, GR/IR của toàn PO vẫn còn credit. Không xóa phần residual hợp lệ để “đạt cancellation”.

### 11.5. Stock, price difference, expense và asset lines

Đọc actual offset accounts và assignments. Với allocation không đối xứng:

- Tính net từng account/currency.
- Liên kết với valuation/history.
- Kiểm cost center/WBS/asset nếu có.
- Kiểm line nào do cancellation, line nào do unrelated movement.
- Giữ phần chưa giải thích trong issue log.

Không lấy tổng stock value toàn material để suy cancellation line nếu có nhiều giao dịch khác.

### 11.6. Tax/cash discount/FX lines

Một amount supplier net0 chưa đủ nếu còn các dòng tax/FX/discount cần giải thích. Không loại chúng khỏi comparison chỉ vì ca cơ bản không có.

Worksheet có thể tách:

~~~text
Supplier:
GR/IR:
Stock/consumption/asset:
Price difference:
Tax:
FX:
Discount/withholding/fees:
Other:
Unexplained residual:
~~~

Chỉ đánh dấu N/A khi process thật không phát sinh hoặc evidence đã xác nhận.

### 11.7. Clearing sau cancellation

Nếu original/cancellation còn open, chọn clearing process theo scope và quyền; giữ references.

Không nhập journal bù supplier chỉ để giảm open-item count. Nếu cần clearing với payment/credit khác, review correct matching và amounts/currency/discount.

Báo cáo hoàn thành cần nêu rõ:

~~~text
LIV cancellation confirmed:
PO history reconciled:
FI posting reconciled:
Supplier clearing:
GR/IR clearing:
Payment/external status:
Corrected repost:
Remaining action:
~~~

Một số trường có thể “không thuộc scope”, nhưng không được trình bày như đã hoàn thành khi chưa kiểm.

## 12. Xử lý khi kết quả khác expected

### 12.1. Không tìm thấy original

Kiểm lần lượt:

1. Có đang dùng LIV number hay FI number?
2. Fiscal year/company code đúng chưa?
3. Invoice thuộc system/client hiện tại không?
4. Source là LIV, FI direct hay SD billing?
5. Status đã canceled/archived hoặc report filters có che không?
6. Quyền người xem có đủ scope không?

Không thử cancellation ở application khác chỉ vì tìm chưa thấy.

### 12.2. Original đã canceled

Đọc existing cancellation reference và actual FI/history. Nếu task là correction/repost còn dang dở, tiếp tục phần đó với evidence.

Không cancellation lại original hoặc đảo cancellation document theo suy đoán để “làm lại từ đầu”. SAP Help nêu cancellation document không thuộc original eligible trong nhánh này.

### 12.3. Period/reason error

Ghi actual message và date/reason đã dùng. Kiểm MM/FI periods, alternative date rules và account assignment status.

Không mở period hoặc thay reason bừa. Một date hợp lệ về kỹ thuật vẫn phải đúng quyết định kế toán.

Nếu giải pháp là credit/correction khác thay vì cancellation, ghi rõ thay đổi scope và những source references/status nào còn nguyên.

### 12.4. Quantity/value reversal error

Đọc toàn PO history, credits, subsequent adjustments và net values. Kiểm đã có cancellation/credit một phần hoặc duplicated invoice chưa.

Không giảm quantity nhập vào cancellation tùy ý để vượt error rồi gọi full reversal. Nếu dùng credit memo để điều chỉnh phần còn lại, phải mô tả đúng đó là một nghiệp vụ khác.

Actual error text và release cần được đưa cho nhóm support để xác định applicability của tài liệu SAP.

### 12.5. Reversal posted nhưng FI còn open

Kiểm cancellation đã có và không retry cancellation. Đọc message/run result, supplier/GRIR lines và clearing needs.

Nếu pair cân bằng nhưng status open, ghi “posting reconciled, clearing pending” theo evidence. Không ghi “cancellation failed” chỉ từ current open list.

### 12.6. Net quantity đúng, net value khác

Xem:

- Chọn đúng invoice value/clearing value chưa.
- Có price difference hoặc tax/cost lines không.
- Currency types có đồng nhất không.
- Có allocation theo history/stock coverage không.
- Có follow-on documents giữa original và cancellation không.
- Key-date scope có cắt một nửa pair không.

Chỉ khi đã giải thích đủ mới sửa expected. Không đổi observed numbers để vừa bảng.

### 12.7. Integration chưa cập nhật

Khi LIV canceled nhưng external/workflow status còn cũ:

- Kiểm source cancellation document.
- Kiểm outbound/inbound messages và processing log.
- Tìm retry/acknowledgment phù hợp process.
- Giữ document flow references.
- Ghi integration status tách với MM/FI status.

Không cancel source lần nữa để tạo lại message khi chưa biết flow hiện có đã xử lý tới đâu.

### 12.8. Root cause chưa rõ

Một issue note cần có:

~~~text
Known:
Unknown:
Original / cancellation / FI keys:
Expected under stated assumptions:
Actual:
Message and timestamp:
Recent follow-on documents:
Business impact:
Next evidence to collect:
Owner:
~~~

Không ghi “SAP bug” chỉ vì khác ví dụ. Không đề xuất data-table edit để làm flags/history match khi chưa có quy trình support phù hợp.


## 13. Ma trận kiểm chứng cancellation và corrected repost

### 13.1. Mỗi test cần baseline độc lập

Cancellation là action thay đổi trạng thái; không dùng lại original đã canceled để lặp một test như chưa có gì xảy ra.

Với mỗi test:

- Xác nhận original eligible.
- Lưu pre-action history/FI/clearing snapshot.
- Chỉ thay yếu tố được thiết kế kiểm.
- Ghi actual document keys sau action.
- Không copy expected thành observed.
- Nếu cần baseline khác, tạo/chuẩn bị theo quy trình dữ liệu test được phép.

Bài không sinh chứng từ test thực hoặc yêu cầu thực hiện trên production.

### 13.2. Ma trận tối thiểu

| ID | Tình huống | Expected cần chứng minh | Observed |
|---|---|---|---|
| R01 | Unpaid original đơn giản | Canceled relation đúng; net original/cancellation quantity0 | NOT RUN |
| R02 | Có prior valid invoice | Prior quantity/value giữ nguyên như phần7 | NOT RUN |
| R03 | Multi-item original | Tất cả affected items được đối chiếu đúng scope | NOT RUN |
| R04 | Price variance S, assumptions ổn định | GR/IR/price-difference allocation khớp mô hình đã chốt | NOT RUN |
| R05 | Corrected repost | Quantity/price/reference đúng, không copy lỗi cũ | NOT RUN |
| R06 | Pair net0 nhưng FI còn open | Ghi clearing pending, không retry cancellation | NOT RUN |
| R07 | Already canceled original | Không tạo cancellation lặp; tìm existing reference | NOT RUN |
| R08 | Cancellation document được chọn như original | Nhận diện document category và eligibility | NOT RUN |
| R09 | Paid/cleared original | Kiểm clearing/payment dependencies và remaining open items | NOT RUN |
| R10 | Reset-only | Clearing links đổi, original postings không tự bị đảo | NOT RUN |
| R11 | Cross-period cancellation | Key-date snapshots và period movements đúng | NOT RUN |
| R12 | GR-based wrong reference | Aggregate và từng GR assignment đều được kiểm | NOT RUN |
| R13 | Duplicate invoice | Hủy đúng duplicate, giữ invoice hợp lệ | NOT RUN |
| R14 | Credit/subsequent follow-ons | History/dependency đủ; không áp baseline đơn giản | NOT RUN |
| R15 | MAP/history allocation thay đổi | Giải thích actual offset thay vì ép đảo từng dòng | NOT RUN |
| R16 | ERS entry type | Chọn settlement lifecycle phù hợp, không manual-force | NOT RUN |
| R17 | Period/reason/authorization error | Không ghi thành công, giữ exact message/context | NOT RUN |
| R18 | Timeout sau action | Kiểm actual update result trước retry | NOT RUN |
| R19 | Service/account-assigned invoice | Indicators/assignments và FI allocations được kiểm | NOT RUN |
| R20 | Interface/eDocument liên quan | Source status và integration status đọc riêng | NOT RUN |

Không cần chạy mọi nhánh nếu implementation scope không có. Nhưng phải nêu scope excluded/N/A và lý do; không tuyên bố đã verified all scenarios chỉ từ R01.

### 13.3. Kết luận test

| Kết luận | Điều kiện |
|---|---|
| PASS | Đúng baseline, actual document links/history/FI/status khớp expected hợp lệ |
| FAIL | Sai khác được chứng minh bằng evidence đủ |
| INCONCLUSIVE | Thiếu basis hoặc chưa xác định update result |
| BLOCKED TEST | Chưa chạy được do dữ liệu, quyền hoặc môi trường |
| NOT RUN | Chưa thực hiện |

Ví dụ:

- R06 chưa có clearing evidence thì phần cancellation có thể đạt, phần clearing còn pending theo test scope.
- R11 chỉ thấy current net0 chưa đủ PASS cho historical snapshot.
- R13 balance đúng nhưng cancellation trỏ sai invoice không đạt document-identity control.
- R18 phải ghi UNKNOWN/INCONCLUSIVE nếu chưa xác minh có document mới hay chưa.

Không đổi một failed prerequisite thành “cancellation test PASS vì hệ có kiểm soát” nếu mục tiêu test là actual cancellation/reconciliation.

### 13.4. Mẫu test record

~~~text
Test ID:
System / edition / release:
Company code:
Original LIV document / fiscal year:
Supplier / reference:
Original FI document:
PO / items / GR references:
Original status:
Original clearing/payment:
Follow-on documents:
Reversal reason and description:
Original / reversal posting date:
Period assumptions:
Expected quantity/value after cancellation:
Expected account impact:
Expected clearing outcome:
Observed cancellation document: NOT RUN
Observed original status/link: NOT RUN
Observed PO history: NOT RUN
Observed FI documents/lines: NOT RUN
Observed clearing/payment: NOT RUN
Corrected repost, nếu có: NOT RUN
Evidence:
Decision: NOT ASSESSED
~~~

Không dùng mã reversal reason giả như một giá trị được hệ đã xác nhận. Điền actual code/description khi chạy thật.

## 14. Evidence và tiêu chí hoàn thành

### 14.1. Gói evidence trước action

Một reviewer cần xem:

1. Lý do invoice cần hủy và source data đúng.
2. Original identity và affected PO/items.
3. Status, clearing/payment và dependencies.
4. Proposed reason/date cùng period context.
5. Expected history/accounting changes.
6. Kế hoạch corrected repost hoặc không repost.
7. Các bước FI/integration còn liên quan.

Khi chỉ được giao review, không đánh dấu action đã executed. Khi được giao execution trong môi trường phù hợp, giữ actual result nối với proposal.

### 14.2. Gói evidence sau action

| Nhóm | Evidence cần có |
|---|---|
| LIV | Original status, cancellation reference/document/year |
| PO | Original/cancellation/repost rows và net quantities/values |
| FI | Source links, journal lines, supplier/GRIR/offset accounts |
| Clearing | Open/cleared status và clearing document/date nếu có |
| Payment | Payment/reset/reversal/reallocation status theo scope |
| Integration | Source/message/acknowledgment status nếu có |
| Correction | Invoice mới đúng source data, workflow/blocks được kiểm |
| Residual | Remaining amounts/quantities, owner và next action |

Không dùng screenshot nút Reverse biến mất làm toàn bộ evidence. Nó không chứng minh cancellation đúng amount/reference hoặc FI status.

### 14.3. Tiêu chí hoàn thành theo scope

Nếu scope chỉ cancellation:

- Original đúng được canceled.
- Cancellation document và relationship xác nhận.
- PO history và net effect được đối chiếu.
- FI impact được giải thích.
- Remaining clearing/payment actions được nêu rõ.

Nếu scope bao gồm corrected repost:

- Invoice mới đã được kiểm theo source data đúng.
- Net history/accounting toàn chain đúng.
- Không duplicate invoice mới.
- Các block/workflow hiện tại được ghi nhận.

Nếu scope bao gồm full financial closure:

- Cần thêm actual clearing/payment/refund/reallocation evidence phù hợp.
- Không kết luận từ một cancellation document đơn lẻ.

### 14.4. Mẫu bàn giao

~~~text
Original:
Cancellation:
Reason/date:
Affected PO/items:
Net quantities before/after:
FI supplier/GRIR/other-account impact:
Clearing status:
Payment/external status:
Corrected invoice:
Residual:
Evidence:
Completed scope:
Remaining action + owner:
~~~

Một kết luận “đã hủy invoice” nên được bổ sung đủ giới hạn của nó. Nếu clearing còn pending, ghi ngay trong kết quả thay vì để người nhận tự tìm.

## 15. Bài tập thực hành độc lập

Các dữ kiện sau giả định mới, không cộng với ca L560. Tất cả đều NOT RUN trên SAP. Hãy giải trước phần tự đối chiếu.

### 15.1. Bộ A – Prior invoice, cancellation và repost

Company code học tập L670, VND, material S, standard và PO price80.000/EA. Các đơn vị thống nhất, không tax/cost/FX/discount, không follow-on hoặc price/stock change giữa original/cancellation. Unpaid/uncleared, reason/date hợp lệ.

Dữ liệu:

- Net GR70 EA.
- Prior valid invoice P2:10 EA ×80.000 =800.000.
- Original nhập sai X0:40 EA ×82.000 =3.280.000.
- X0 FI: debit GR/IR3.200.000, debit price difference80.000, credit supplier3.280.000.
- Quyết định cancellation toàn X0.
- Corrected invoice X1 cần nhập35 EA ×80.000 =2.800.000.
- GR và P2 đúng, không đảo.

Yêu cầu:

1. Tính net IR, GR−IR gap và credit GR/IR sau X0.
2. Lập mô hình cancellation XC0 theo assumptions.
3. Tính net quantities/liability/GRIR sau XC0, trước X1.
4. Tính net cuối sau X1.
5. Chỉ ra prior invoice nào phải giữ.
6. Có đủ evidence để ghi FI cleared không?

### 15.2. Bộ B – Duplicate nhưng giữ invoice hợp lệ

Ca độc lập:

- GR50 EA ×90.000 =4.500.000.
- Invoice B1 đúng50 EA ×90.000.
- Duplicate B2 đúng cùng quantity/amount nhưng được xác định là bản nhập trùng.
- Chưa có payment/clearing, không other lines.
- Quyết định hủy B2 và giữ B1.

Yêu cầu:

- Net IR và GR/IR balance trước correction?
- Expected cancellation quantity/value?
- Net supplier liability sau correction?
- Vì sao chỉ nhìn total net sau correction chưa đủ xác nhận hủy đúng document?
- Có cần repost thêm invoice mới không trong dữ kiện này?

### 15.3. Bộ C – Cancellation khác kỳ

Các postings giả định:

| Ngày | Chứng từ | Quantity effect | GR/IR effect |
|---|---|---:|---:|
| 25/11 | GR | +10 EA received | Credit1.000.000 |
| 28/11 | Original invoice | +10 EA invoiced | Debit1.000.000 |
| 03/12 | Cancellation invoice | −10 EA invoiced | Credit1.000.000 |
| 07/12 | Corrected invoice | +8 EA invoiced | Debit800.000 |

Không có payment/clearing hoặc other lines. Price100.000/EA.

Yêu cầu:

1. Net IR và GR/IR tại30/11?
2. Net IR và GR/IR tại05/12?
3. Net IR và GR/IR tại08/12?
4. Movement net GR/IR riêng tháng12 là gì?
5. Có sửa báo cáo30/11 thành IR8 EA chỉ vì hiện tại đã repost8 không?

### 15.4. Bộ D – Paid invoice và reset-only

Dữ kiện:

- Original supplier credit2.000.000.
- Payment supplier debit2.000.000, bank credit2.000.000.
- Original/payment đã cleared.
- LIV cancellation sau đó supplier debit2.000.000; actual landscape cho phép action.
- Không có payment reversal, bank refund hoặc reallocation trong đề.

Yêu cầu:

1. Tổng supplier postings có net direction/amount nào sau cancellation?
2. Bank posting có tự thay đổi không?
3. Có thể ghi clearing cũ đã reset không?
4. Reset-only sẽ thay clearing relation hay original postings?
5. Evidence nào còn cần trước kết luận full closure?

Không giả định supplier đã refund.

### 15.5. Bộ E – Allocation không đối xứng

Partial accounting evidence của ca riêng:

| Dòng | Original | Cancellation |
|---|---:|---:|
| Supplier | Credit1.100.000 | Debit1.100.000 |
| GR/IR | Debit1.000.000 | Credit980.000 |
| Price difference | Debit100.000 | Credit120.000 |

Yêu cầu:

- Từng document có cân bằng không?
- Net supplier/GRIR/price-difference?
- Có thể kết luận cancellation sai chỉ từ bảng này không?
- Cần thêm history/valuation evidence nào?
- Có nên post20.000 thủ công để ép từng account net0 ngay không?

### 15.6. Bộ F – Chọn cancellation hay adjustment

Với mỗi tình huống, chọn hướng cần xem xét và lý do:

- F1: Invoice posted sai supplier; toàn original cần hủy theo quyết định.
- F2: Invoice100 EA đúng quantity, supplier gửi credit chỉ giảm value300.000.
- F3: Invoice chưa posted, parked đang chờ làm rõ quantity.
- F4: Invoice đúng, nhưng payment block do chờ phê duyệt variance.
- F5: Invoice60 EA, supplier credit cho5 EA giao thiếu.
- F6: Original đã canceled, FI pair vẫn open và net0.
- F7: Clearing match sai nhưng source invoice đúng.
- F8: ERS-generated invoice bị lỗi khi manual reverse.

Không đưa một transaction duy nhất cho mọi câu.

### 15.7. Bộ G – GR-based reference

Ca độc lập:

- GR-C15 EA.
- GR-D10 EA.
- Original invoice10 EA ghi vào GR-D, nhưng source documents xác nhận đáng lẽ tham chiếu GR-C.
- Price/amount giống nhau.
- Quyết định cancel original và repost10 EA vào GR-C.
- Receipts đúng, không có reason đảo GR.

Yêu cầu:

1. Total invoiced quantity trước cancellation, sau cancellation, sau repost?
2. Reference assignment cuối phải thế nào?
3. Vì sao aggregate total10 chưa đủ chứng minh correction?
4. Có nên đảo GR-D để làm original “không còn reference” không?

### 15.8. Bộ H – Evidence và lỗi xử lý

Nêu bước tiếp theo:

- H1: MR8M không tìm thấy số đã nhập; số đó lấy từ FI journal entry.
- H2: UI timeout sau Confirm, chưa rõ có cancellation document.
- H3: Reason/date bị period error.
- H4: Original đã canceled nhưng người dùng muốn bấm Reverse lần nữa vì supplier open item còn.
- H5: PO quantity net đúng, FI GRIR còn residual nhỏ.
- H6: Tracker ghi completed nhưng không có cancellation reference.
- H7: Corrected invoice được copy từ original, chỉ header amount được sửa.
- H8: Payment clearing có nhiều invoices, người dùng muốn reset toàn clearing để xử lý một invoice.
- H9: Cancellation source thành công nhưng external status chưa cập nhật.
- H10: Test invoice khác company code nhưng cùng amount được dùng làm evidence.

Mỗi câu cần nêu điều chưa biết và evidence cần thu; không suy action đã thành công khi chưa đọc actual state.

## 16. Tự đối chiếu

### 16.1. Đáp án bộ A

Sau X0:

~~~text
Net IR = 10 + 40 = 50 EA
GR−IR  = 70 − 50 = 20 EA

GR credit = 70 × 80.000 = 5.600.000
IR GR/IR debit = 800.000 + 3.200.000 = 4.000.000
Signed balance = −1.600.000
~~~

Credit GR/IR1.600.000.

Liability trước cancellation =800.000+3.280.000=4.080.000.

Mô hình XC0:

| Dòng | Nợ | Có |
|---|---:|---:|
| Supplier | 3.280.000 | — |
| GR/IR | — | 3.200.000 |
| Price difference | — | 80.000 |

Sau XC0, trước X1:

~~~text
Net IR = 10 + 40 − 40 = 10 EA
GR−IR = 60 EA
Credit GR/IR = 60 × 80.000 = 4.800.000
Supplier liability = 800.000
Price difference net = 0
~~~

Sau X1:

~~~text
Net IR = 10 + 40 − 40 + 35 = 45 EA
GR−IR = 70 − 45 = 25 EA
Credit GR/IR = 25 × 80.000 = 2.000.000
Supplier liability = 800.000 + 2.800.000 = 3.600.000
~~~

P2 giữ nguyên. GR70 EA giữ nguyên.

Chưa có clearing evidence nên không ghi FI cleared. Các calculations không thay actual document links và status readback.

### 16.2. Đáp án bộ B

Trước correction:

~~~text
Net IR = 50 + 50 = 100 EA
GR/IR debit = 9.000.000
GR/IR credit = 4.500.000
Residual debit = 4.500.000
Supplier liability = 9.000.000
~~~

Cancellation B2 có quantity effect−50 EA và supplier debit4.500.000 theo assumptions.

Sau correction:

~~~text
Net IR = 50 EA
GR/IR balance = 0
Supplier liability = 4.500.000
~~~

Phải thấy cancellation link của B2 và B1 vẫn là invoice hợp lệ. Total giống nhau chưa chứng minh identity controls.

Đề không yêu cầu invoice mới vì B1 đã ghi nhận đúng nghiệp vụ. Repost thêm50 EA sẽ lại tạo over-invoicing trong mô hình.

### 16.3. Đáp án bộ C

| Key date | Net GR | Net IR | Signed GR/IR | Cách đọc |
|---|---:|---:|---:|---|
| 30/11 | 10 | 10 | 0 | Value cân bằng trong scope |
| 05/12 | 10 | 0 | −1.000.000 | GR chưa invoiced sau cancellation |
| 08/12 | 10 | 8 | −200.000 | Còn2 EA theo mô hình |

Tháng12 riêng:

~~~text
Debit800.000 − Credit1.000.000 = −200.000
~~~

Không sửa snapshot30/11 thành IR8 EA. Cancellation/repost tháng12 được ghi vào đúng mốc, với subsequent explanation cho original tháng11 nếu cần.

Không có clearing evidence trong đề; balance0 ở30/11 chưa tự chứng minh FI items cleared.

### 16.4. Đáp án bộ D

Supplier net:

~~~text
Debit payment2.000.000 + Debit cancellation2.000.000
− Credit original2.000.000
= Debit2.000.000
~~~

Bank credit2.000.000 chưa thay đổi theo dữ kiện.

Không biết clearing cũ đã reset; đề không có action/evidence đó. Trong scenario được mô tả, cancellation có thể tồn tại trong khi clearing cũ vẫn còn.

Reset-only gỡ clearing relation và mở items; không tự đảo original posting hoặc bank entry.

Cần actual clearing references, cancellation open item, payment/bank status, quyết định refund/reallocation và các documents xử lý tương ứng trước full closure.

### 16.5. Đáp án bộ E

Original debit1.100.000 bằng supplier credit1.100.000. Cancellation supplier debit1.100.000 bằng total credits980.000+120.000=1.100.000.

Net:

| Account | Net |
|---|---:|
| Supplier | 0 |
| GR/IR | Debit20.000 |
| Price difference | Credit20.000 |

Chưa thể kết luận allocation sai từ partial evidence. Cần GR/IR/invoice history, price control, valuation/stock coverage, currency và follow-on documents.

Không post20.000 chỉ để ép net từng account0. Trước hết giải thích logic và xác định correction có thực sự cần.

Supplier net0 cũng không chứng minh actual payment/refund hoặc clearing đã hoàn tất.

### 16.6. Đáp án bộ F

| Câu | Hướng xem xét |
|---|---|
| F1 | Cancellation original qua source LIV, rồi invoice đúng nếu scope cần |
| F2 | Subsequent credit/value adjustment phù hợp, giữ quantity nếu đúng nghiệp vụ |
| F3 | Sửa/tiếp tục parked lifecycle; chưa mặc định dùng posted cancellation |
| F4 | Clarify/release reason theo quyền nếu invoice đúng |
| F5 | Credit memo quantity adjustment theo source evidence |
| F6 | Kiểm FI clearing; không cancellation lặp |
| F7 | Reset/correct clearing relation phù hợp, giữ invoice đúng |
| F8 | Kiểm ERS process, receipts và settlement log |

Lựa chọn cuối vẫn cần edition/release/status và business evidence thực tế. Bảng là phân loại mục tiêu, không phải authorization chạy action trên hệ thật.

### 16.7. Đáp án bộ G

Total IR:

~~~text
Trước cancellation: 10 EA
Sau cancellation:    0 EA
Sau repost:         10 EA
~~~

Assignment cuối:

- GR-C có invoice10 EA.
- GR-D có invoice0 EA trong scope correction.
- Total PO IR10 EA.

Aggregate trước và sau đều10 nên phải kiểm reference detail. Không đảo GR-D nếu receipt đó đúng và không có nghiệp vụ nhận hàng sai cần correction.

### 16.8. Đáp án bộ H

| Câu | Bước tiếp theo |
|---|---|
| H1 | Tra LIV document/year từ FI source link; không nhập FI number thay LIV key |
| H2 | Readback original/cancellation/FI update trước retry |
| H3 | Kiểm periods, reason semantics và date; không chọn bừa để qua lỗi |
| H4 | Mở existing cancellation link và FI clearing status, không reverse lại |
| H5 | So actual clearing value/allocation/currency/history; không bỏ residual |
| H6 | Tìm actual cancellation và FI evidence; tracker chưa đủ chứng minh completed |
| H7 | Kiểm mọi item quantity/price/reference và source data trước post |
| H8 | Xác định tất cả affected items và kế hoạch FI; không reset group mù |
| H9 | Kiểm message/acknowledgment flow, giữ MM/FI và integration statuses riêng |
| H10 | Thu evidence đúng company code/document; cùng amount không đủ |

Các bước đều bắt đầu từ actual state. Chưa biết update result thì giữ INCONCLUSIVE, chưa suy thất bại hay thành công.

## 17. Những lỗi cần tránh khi bàn giao

| Lỗi | Cách trình bày đúng |
|---|---|
| “Reversed” nhưng thiếu document key | Ghi original/cancellation/year và FI references |
| Chỉ bù supplier amount | Kiểm source LIV status, PO history và account allocations |
| Net0 nên ghi cleared | Đọc clearing document/date |
| Original canceled nên GR cũng về0 | Đọc material history; cancellation invoice không thay receipt đúng |
| Có prior IR nhưng chỉ so original/cancellation | Giữ toàn scope valid invoices và follow-ons |
| Cross-period pair được dồn về original month | Giữ posting dates và key-date snapshots |
| Repost bằng dữ liệu copy chưa kiểm | Đối chiếu từng item với source đúng |
| Payment reversal bằng bank refund | Tách accounting và actual bank/supplier status |
| Mọi offset phải đảo y nguyên | Kiểm credit-memo rules/history/valuation |
| Timeout thì bấm lại | Xác minh update result trước retry |
| ERS dùng cùng manual flow | Kiểm entry type và settlement lifecycle |
| Completed tracker thay evidence | Gắn chứng từ/status/readback cụ thể |

## 18. Mẫu kết luận cuối cùng

~~~text
Đã xác định original LIV…/year… của company code…
Lý do correction…
Cancellation…/year… tham chiếu đúng original…
PO history trước/sau cho net quantity/value…
FI documents… cho supplier/GRIR/other-account impact…
Clearing hiện tại…
Payment/integration status…
Corrected invoice… nếu thuộc scope…
Residual và next action…
Evidence…
Các phần chưa chạy hoặc chưa xác minh…
~~~

Một kết luận đầy đủ có thể vẫn ghi clearing pending hoặc chờ repost nếu scope chưa hoàn tất; không che phần đó dưới một chữ “done”.

Trong ca học tập chính, expected cuối là giữ P1, loại tác động I0 bằng C0 và thêm I1 đúng. Net IR45/22 EA, liability9.800.000 và credit GR/IR3.400.000 chỉ là mô hình dưới assumptions đã nêu. Khi làm SAP Functional, actual document relationships, history và FI readback mới là bằng chứng để xác nhận kết quả.
