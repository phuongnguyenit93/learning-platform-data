# Xử lý sai lệch do dữ liệu mở đầu hoặc quy tắc cấu hình

> **Chương:** Chu kỳ đầu vận hành  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện sai lệch xuất hiện trong chu kỳ vận hành đầu tiên và phân biệt lỗi dữ liệu mở đầu với lỗi quy tắc cấu hình.
2. Xác định phạm vi ảnh hưởng theo pháp nhân, kỳ, tài khoản, đối tác, vật tư, kho, giao dịch và hệ thống liên quan.
3. Truy vết từ số liệu báo cáo về chứng từ, bút toán, quy tắc cấu hình và dữ liệu nguồn.
4. Phân biệt lỗi mapping/migration, master data, configuration, transaction processing, integration và cut-off.
5. Chọn cách xử lý phù hợp: sửa dữ liệu nguồn, điều chỉnh mapping, đảo giao dịch, post correction hoặc thay đổi cấu hình có kiểm soát.
6. Đánh giá ảnh hưởng đến subledger, general ledger, tồn kho, công nợ, tài sản, thuế và báo cáo quản trị.
7. Phối hợp Finance, Operations, Data Owner, Process Owner và IT để phê duyệt, kiểm thử và đóng sai lệch.
8. Xây dựng bằng chứng, chỉ số và checklist để ổn định chu kỳ vận hành tiếp theo.

## 2. Vì sao chu kỳ đầu vận hành thường xuất hiện sai lệch?

Sau go-live, hệ thống bắt đầu xử lý giao dịch thật với dữ liệu, người dùng, interface và lịch vận hành thực tế. Một số khác biệt chỉ xuất hiện khi các quy trình liên phòng ban chạy đủ một vòng: mua hàng đến thanh toán, bán hàng đến thu tiền, nhập xuất kho đến định giá, hoặc ghi nhận tài sản đến tính khấu hao.

Sai lệch thường bắt nguồn từ hai nhóm lớn:

- **Dữ liệu mở đầu (opening data):** số dư, khoản mở, tồn kho, tài sản, đối tác, vật tư, trạng thái và các thuộc tính được chuyển từ hệ thống cũ.
- **Quy tắc cấu hình (configuration rules):** cách ERP xác định tài khoản, thuế, tiền tệ, đơn vị tính, định giá, kỳ kế toán, workflow, approval, trạng thái hoặc cách xử lý interface.

Hai nhóm có thể tương tác. Ví dụ, dữ liệu vật tư có valuation class sai có thể làm hệ thống chọn sai tài khoản khi phát sinh goods issue. Khi đó, triệu chứng xuất hiện ở bút toán nhưng nguyên nhân có thể nằm ở master data hoặc account determination.

Không nên sửa số liệu ngay khi thấy chênh lệch. Trước hết phải xác định số liệu nào là nguồn chuẩn, thời điểm so sánh, giao dịch nào đã phát sinh và quy tắc nào đã được áp dụng. Một journal entry cân vẫn có thể sai đối tượng; tổng tồn kho đúng vẫn có thể sai kho hoặc sai batch.

## 3. Phạm vi của chu kỳ vận hành đầu tiên

Chu kỳ đầu vận hành có thể là ngày, tuần, tháng hoặc một chu kỳ nghiệp vụ đặc thù. Tùy module, nó bao gồm:

- Giao dịch mua hàng, nhận hàng, invoice và payment.
- Đơn bán, giao hàng, billing và thu tiền.
- Nhập, xuất, chuyển kho, kiểm kê và định giá.
- Lệnh sản xuất, tiêu hao nguyên vật liệu, WIP và nhập thành phẩm.
- Ghi tăng, điều chuyển, khấu hao và thanh lý tài sản.
- Bảng công, tính lương, posting và thanh toán.
- Bank statement, cash management và đối chiếu ngân hàng.
- Tính thuế, phân bổ, closing và báo cáo quản trị.

Trong chu kỳ đầu, cần theo dõi cả giao dịch phát sinh mới lẫn dữ liệu mở đầu được sử dụng để xử lý giao dịch. Một khoản phải thu chuyển sai đối tác có thể chỉ lộ ra khi thu tiền hoặc lập báo cáo tuổi nợ. Một quy tắc định giá sai có thể chỉ lộ ra khi xuất kho hoặc đóng kỳ.

## 4. Phân biệt các loại sai lệch

| Loại | Đặc điểm | Ví dụ |
|---|---|---|
| Opening balance error | Số dư đầu kỳ sai số tiền hoặc tài khoản | Số dư GL không khớp trial balance nguồn |
| Open item/mapping error | Khoản mở gắn sai đối tác, chứng từ hoặc hạn | AR của khách A bị gắn sang khách B |
| Master data error | Thuộc tính đối tượng sai | UoM, valuation class, payment term hoặc tax code sai |
| Configuration error | Quy tắc xử lý ERP sai | Account determination chọn sai GL |
| Transaction error | Người dùng hoặc workflow ghi sai giao dịch | GR ghi nhầm số lượng |
| Integration error | Message bị thiếu, lặp, sai thứ tự hoặc sai mapping | Invoice được post hai lần sau retry |
| Cut-off/timing error | Hai báo cáo lấy dữ liệu ở thời điểm khác nhau | GI trước snapshot nhưng GR sau snapshot |
| Authorization/control error | Người dùng thực hiện ngoài quyền hoặc thiếu phê duyệt | Maker tự duyệt giao dịch |
| Reporting error | Logic báo cáo, filter hoặc mapping chỉ tiêu sai | Báo cáo cộng cả blocked stock vào available |

Một triệu chứng có thể có nhiều nguyên nhân. Không kết luận là lỗi cấu hình chỉ vì nhiều giao dịch cùng sai; cũng không kết luận là lỗi migration chỉ vì sai lệch xuất hiện ngay sau go-live.

## 5. Nguyên tắc xử lý sai lệch

### 5.1. Bảo toàn bằng chứng trước khi sửa

Ghi lại trạng thái ban đầu, báo cáo, chứng từ, log, mapping/config version và thời điểm. Không xóa hoặc ghi đè dữ liệu nguồn, log hay giao dịch để làm số liệu trông khớp.

### 5.2. Xác định source of truth

Với mỗi loại dữ liệu, xác định hệ thống và chủ sở hữu có thẩm quyền:

- Số dư kế toán: Finance/GL owner và trial balance đã duyệt.
- Khoản mở AR/AP: subledger, chứng từ gốc, đối tác và trạng thái thanh toán.
- Tồn kho: inventory subledger/WMS theo item, location, batch/serial và stock status.
- Tài sản: asset register với nguyên giá, hao mòn, ngày hiệu lực và giá trị còn lại.
- Master data: Data Owner và bản ghi được phê duyệt.
- Cấu hình: configuration baseline, change record và người phê duyệt.

### 5.3. Sửa nguyên nhân ở đúng lớp

Nếu mapping sai, sửa mapping và xử lý các bản ghi bị ảnh hưởng. Nếu cấu hình sai, sửa cấu hình qua change control rồi kiểm thử. Nếu giao dịch đã post sai, dùng reversal/correction được hỗ trợ. Không dùng journal hoặc adjustment để che một lỗi gốc chưa được xử lý.

### 5.4. Không đánh đổi chi tiết lấy tổng số

Đối soát cần đúng ở các chiều cần thiết: company code, account, partner, document, currency, due date, item, plant, storage location, batch/serial, quantity và value. Tổng Nợ/Có cân không chứng minh tất cả khoản mở đã đúng.

### 5.5. Một sai lệch, một owner điều phối

Mỗi discrepancy cần một owner theo dõi xuyên suốt, dù việc sửa do nhiều nhóm thực hiện. Ghi rõ người phân tích, người sửa, người kiểm tra độc lập và người phê duyệt.

## 6. Kiểm tra dữ liệu mở đầu

### 6.1. Số dư GL và trial balance

Đối chiếu theo:

- Company code/legal entity.
- Ledger và currency.
- Fiscal year/period.
- GL account và account type.
- Debit/credit balance.
- Profit center, cost center, segment hoặc dimension liên quan.
- Opening balance và số dư tài khoản đối chiếu subledger.

Tổng Nợ và Có cân chỉ là kiểm tra cấp tổng. Cần đối chiếu từng tài khoản, từng pháp nhân và các chiều bắt buộc. Kiểm tra xem open item import đã tự tạo số dư tài khoản đối chiếu hay chưa để tránh nhập thêm số dư tổng lần thứ hai.

### 6.2. Khoản phải thu (AR)

Đối chiếu theo customer/business partner, invoice/document number, posting date, due date, currency, amount, tax, payment status, dispute/hold và reconciliation account.

Kiểm tra:

- Khoản quá hạn thuộc đúng khách hàng.
- Credit memo, partial payment và residual item được xử lý đúng.
- Không có duplicate open item.
- Tổng AR subledger khớp GL control account.
- Khoản đã thanh toán hoặc đã xóa sổ không bị import lại thành khoản mở.

### 6.3. Khoản phải trả (AP)

Đối chiếu theo supplier, invoice/reference, due date, currency, amount, payment block, withholding tax và reconciliation account. Kiểm tra:

- Khoản chưa thanh toán và khoản đã thanh toán được phân biệt.
- Supplier bank details thuộc đúng đối tác và được xác minh.
- Không có invoice trùng.
- Payment term và baseline date đúng.
- AP subledger khớp GL.

### 6.4. Tồn kho

Đối chiếu theo material/item, plant, storage location/bin, batch/lot, serial, stock type, ownership, base UoM, quantity, valuation area và value.

Phải phân biệt:

- Unrestricted, quality inspection, blocked, returns và consignment.
- On-hand, reserved, available và stock-in-transit.
- Quantity và value.
- Hàng thuộc doanh nghiệp và hàng của bên thứ ba.

Tổng giá trị kho có thể đúng nhưng quantity nằm sai location hoặc sai stock status. Điều này ảnh hưởng khả năng cấp hàng và báo cáo vận hành.

### 6.5. Tài sản cố định

Đối chiếu asset ID, class, acquisition date, capitalization date, gross acquisition cost, accumulated depreciation, net book value, useful life, depreciation key, cost center và location.

Không nhập giá trị còn lại như một số dư bổ sung nếu nguyên giá và hao mòn lũy kế đã được chuyển riêng. Kiểm tra ngày bắt đầu khấu hao và kỳ khấu hao đầu tiên.

### 6.6. Tiền và ngân hàng

Đối chiếu bank account, currency, statement date, opening balance, outstanding checks/transfers, bank statement items và GL cash account. Phân biệt số dư sổ cái với số dư sao kê; các khoản đang chuyển hoặc chưa clear phải có reference và owner.

## 7. Kiểm tra quy tắc cấu hình

### 7.1. Account determination

Xác minh cách hệ thống xác định GL account theo transaction type, movement type, valuation class, account modifier, material group hoặc rule tương ứng. Kiểm tra cả:

- Tài khoản tồn kho và stock-in-transit.
- GR/IR và invoice clearing.
- Revenue, COGS và tax.
- Inventory difference, scrap và price variance.
- Fixed asset acquisition/depreciation/disposal.
- AP/AR reconciliation accounts.

Không thay tài khoản chỉ để một journal cụ thể cân. Phải xác định rule áp dụng, đối tượng chịu ảnh hưởng và các giao dịch lịch sử đã post.

### 7.2. Thuế và điều kiện tính thuế

Kiểm tra tax code, tax procedure, jurisdiction, effective date, tax category, withholding tax và mapping tài khoản. Một mã thuế hợp lệ về mặt kỹ thuật vẫn có thể sai với loại giao dịch hoặc pháp nhân.

### 7.3. Tiền tệ và tỷ giá

Kiểm tra company code currency, transaction currency, group currency, exchange rate type, ngày tỷ giá, precision, rounding và cách xử lý realized/unrealized exchange difference.

### 7.4. Đơn vị tính và định giá

Kiểm tra base UoM, alternative UoM conversion, rounding, valuation area, valuation class, price control, standard/moving average price và batch valuation nếu có.

### 7.5. Kỳ kế toán và ngày hiệu lực

Kiểm tra posting period, fiscal calendar, document date, posting date, service date, effective date và time zone. Giao dịch có thể bị ghi sai kỳ dù dữ liệu và tài khoản đúng.

### 7.6. Workflow và approval

Kiểm tra condition, threshold, approver mapping, delegation, substitution, escalation và SoD. Đảm bảo thay đổi hạn mức hoặc cấu hình workflow không tạo quyền tự duyệt.

## 8. Thiết lập baseline và control totals

Trước khi xử lý sai lệch, lập baseline được phê duyệt:

- Snapshot nguồn và thời điểm cut-off.
- File nguồn, checksum/version và mapping version.
- Control totals theo loại dữ liệu.
- Số bản ghi, tổng số tiền, số lượng và currency.
- Reject/exception records.
- Target load run ID và document references.
- Trial balance và subledger reconciliation.
- Config baseline/version.

Một control total nên được chia theo chiều nghiệp vụ. Ví dụ, tổng AR theo company code chưa đủ; cần tổng theo customer, currency, account và trạng thái khoản mở.

### 8.1. Công thức đối soát cơ bản

\[
\text{Variance}=\text{Target Amount}-\text{Source Amount}
\]

\[
\text{Closing Balance}=\text{Opening Balance}+\text{Receipts}-\text{Issues}\pm\text{Adjustments}
\]

Với khoản mở, không chỉ so tổng tiền mà cần kiểm tra khóa và thuộc tính từng dòng. Với tồn kho, so quantity và value riêng theo item/location/status.

### 8.2. Phân biệt variance thật và khác biệt thời điểm

Hai báo cáo phải cùng snapshot, timezone, posting status và cut-off. Nếu nguồn chụp lúc 20:00 nhưng đích có thêm giao dịch lúc 20:15, chênh lệch không tự động là lỗi migration. Phải nhận diện transaction delta và xác định hệ thống nào là source of truth.

## 9. Phát hiện và ghi nhận sai lệch

### 9.1. Nguồn phát hiện

- Daily control report và exception dashboard.
- Subledger-to-GL reconciliation.
- Bank reconciliation.
- Inventory movement/stock accuracy report.
- Open item aging và duplicate invoice report.
- Interface monitor, job log và dead-letter queue.
- User ticket, key user và process owner.
- First close/first payroll/first payment review.
- Audit/control monitoring.

### 9.2. Khi phát hiện

1. Gán mã discrepancy duy nhất.
2. Ghi thời điểm, người phát hiện và báo cáo nguồn.
3. Lưu source/target record, document ID và config/mapping version.
4. Ghi expected result, actual result và variance.
5. Xác định phạm vi ban đầu và mức độ ảnh hưởng.
6. Giữ lại log và trạng thái trước khi thay đổi.
7. Chỉ định triage owner và deadline phân loại.

Không sửa trực tiếp trong khi chưa ghi nhận trạng thái ban đầu. Nếu cần dừng giao dịch để hạn chế ảnh hưởng, phải ghi rõ ai ra quyết định, phạm vi dừng và thời điểm.

## 10. Triage và khoanh vùng ảnh hưởng

### 10.1. Câu hỏi triage

Khi một sai lệch xuất hiện, cần trả lời nhanh:

- Sai lệch đã xảy ra hay mới là nguy cơ?
- Có ảnh hưởng đến giao dịch đang chạy không?
- Có tiếp tục phát sinh giao dịch sai nếu không dừng không?
- Dữ liệu nào, pháp nhân nào, kỳ nào và nhóm người dùng nào bị ảnh hưởng?
- Có liên quan payment, tax, payroll, inventory movement hoặc báo cáo đã phát hành không?
- Có thể tái hiện ở môi trường test không?
- Có workaround an toàn không?
- Có cần pause interface, batch, workflow hoặc posting không?

### 10.2. Mức độ ưu tiên

| Mức | Mô tả | Hành động |
|---|---|---|
| Critical | Sai tiền/số dư trọng yếu, payment trùng, mất dữ liệu, truy cập trái phép, sai khóa khoản mở có tác động lớn | Contain ngay, escalated và đánh giá Hold/Stop |
| High | Nhiều giao dịch hoặc quy trình trọng yếu bị ảnh hưởng, không có workaround an toàn | Ưu tiên xử lý, hạn chế luồng liên quan |
| Medium | Phạm vi hạn chế, có workaround được kiểm soát | Giao owner, deadline và theo dõi |
| Low | Ảnh hưởng nhỏ, không làm sai giao dịch hoặc kiểm soát | Đưa vào backlog có kế hoạch |

Severity đánh giá hậu quả; priority quyết định thứ tự xử lý. Không hạ severity chỉ vì lỗi có thể sửa bằng thao tác thủ công.

### 10.3. Containment

Tùy loại lỗi, biện pháp tạm thời có thể là:

- Pause một interface hoặc consumer.
- Hold payment batch hoặc invoice posting.
- Chặn movement type hoặc workflow có vấn đề.
- Tạm khóa một master data record.
- Dừng import/replay.
- Đóng một posting period theo quyền được phê duyệt.
- Hạn chế quyền hoặc thu hồi role sai.
- Đánh dấu báo cáo không được dùng để ra quyết định.

Containment phải có phạm vi tối thiểu, người phê duyệt, thời điểm bắt đầu/kết thúc và cách mở lại. Không dừng toàn bộ hệ thống nếu chỉ một luồng bị ảnh hưởng mà vẫn có cách khoanh vùng an toàn.

## 11. Truy vết giao dịch từ kết quả về nguyên nhân

### 11.1. Chuỗi truy vết

Một giao dịch ERP thường cần truy vết qua:

~~~text
Business Event / Source Document
             |
             v
Source Data / Master Data
             |
             v
Mapping / Validation
             |
             v
Interface / API / Queue / Batch
             |
             v
ERP Document / Workflow
             |
             v
Configuration Rule / Account Determination
             |
             v
Subledger / Inventory / Operational Status
             |
             v
General Ledger / Report / Reconciliation
~~~

Không dừng ở màn hình báo lỗi cuối cùng. Cần xác định dữ liệu nào đã đi vào hệ thống, rule nào được gọi và chứng từ nào đã được tạo.

### 11.2. Các định danh cần thu thập

- Source system và source record ID.
- Target document ID.
- Business partner/material/asset ID.
- Interface ID, message ID và correlation ID.
- Migration/load run ID.
- Workflow instance/approval ID.
- Config version và mapping version.
- Posting date/document date/creation timestamp.
- User ID/service account.
- Reversal/correction reference nếu có.

### 11.3. Kiểm tra trạng thái trước khi retry

Nếu interface timeout hoặc response bị mất, không kết luận rằng giao dịch chưa được xử lý. Tra cứu target bằng message ID, business key và document reference trước khi gửi lại. Nếu đã post, cập nhật trạng thái nguồn; nếu chưa post và contract cho phép, retry với idempotency key phù hợp. Nếu chưa xác định, giữ trạng thái unknown và escalated.

### 11.4. Truy vết cấu hình

Ghi lại:

- Rule được gọi.
- Điều kiện đầu vào và giá trị từng tham số.
- Giá trị mặc định/fallback.
- Effective date.
- Config transport/change ID.
- Người tạo, reviewer và approver.
- Thời điểm cấu hình được kích hoạt.

Một quy tắc có thể đúng ở UAT nhưng sai ở production vì transport thiếu, effective date khác hoặc master data production không giống dữ liệu thử.

## 12. Phân tích nguyên nhân gốc (root cause analysis)

### 12.1. Không dừng ở nguyên nhân gần nhất

Ví dụ, “người dùng chọn sai tax code” có thể là nguyên nhân gần nhất. Nguyên nhân gốc có thể là:

- Danh sách tax code không được lọc theo loại giao dịch.
- Tên hiển thị khó phân biệt.
- Master data chưa được làm sạch.
- Đào tạo không bao phủ tình huống.
- Quyền cho phép sửa trường sau phê duyệt.
- Không có validation hoặc review.

### 12.2. Phương pháp 5 Whys

Đặt câu hỏi “Vì sao?” nhiều lần để đi từ triệu chứng đến điều kiện hệ thống/tổ chức gây ra lỗi. Dừng khi tìm được nguyên nhân có thể kiểm soát và có bằng chứng; không kéo dài chuỗi bằng suy đoán.

Ví dụ:

1. Vì sao tài khoản tồn kho bị ghi sai? Vì hệ thống chọn GL khác expected.
2. Vì sao hệ thống chọn GL đó? Vì valuation class của vật tư thuộc nhóm khác.
3. Vì sao valuation class sai? Vì master data mapping gán nhầm nhóm.
4. Vì sao mapping gán nhầm? Vì bảng quy đổi không có kiểm tra chéo theo item type.
5. Vì sao không có kiểm tra chéo? Vì tiêu chí đối soát migration chỉ kiểm tra tổng value, không kiểm tra thuộc tính phân loại.

Nguyên nhân gốc nằm ở thiết kế mapping và kiểm soát dữ liệu, không chỉ ở một bút toán.

### 12.3. Phân tích theo nhóm nguyên nhân

Có thể dùng các nhóm:

- People: năng lực, thao tác, phân công, tải công việc.
- Process: bước kiểm tra, bàn giao, cut-off, approval.
- Data: source, master data, mapping, quality.
- Configuration: rule, parameter, effective date, transport.
- Technology: code, interface, queue, scheduler, performance.
- Governance: ownership, change control, sign-off, monitoring.

### 12.4. Phân biệt nguyên nhân và yếu tố góp phần

Một sự cố có thể có nguyên nhân chính và nhiều yếu tố góp phần. Ví dụ mapping sai là nguyên nhân trực tiếp; thiếu report chi tiết và không có independent review là yếu tố khiến lỗi không được phát hiện sớm. Ghi cả hai để kế hoạch khắc phục không chỉ sửa một dòng mapping.

### 12.5. Xác nhận root cause

Root cause phải được hỗ trợ bằng:

- Log hoặc chứng từ tái hiện.
- So sánh source/target.
- Kiểm tra config/mapping version.
- Tái hiện trên môi trường test nếu an toàn.
- Xác định phạm vi giao dịch chịu ảnh hưởng.
- Bằng chứng rằng khi thay nguyên nhân, lỗi không còn xảy ra.

Không ghi “do hệ thống” hoặc “do người dùng” làm kết luận cuối cùng.

## 13. Định lượng tác động và xác định phạm vi

### 13.1. Tác động dữ liệu

Đếm:

- Số bản ghi sai, thiếu, trùng hoặc bị từ chối.
- Số chứng từ đã post và chưa post.
- Số pháp nhân, khách hàng, nhà cung cấp, vật tư hoặc tài khoản bị ảnh hưởng.
- Số kỳ kế toán và báo cáo bị ảnh hưởng.
- Khoảng thời gian từ giao dịch đầu tiên đến thời điểm containment.

### 13.2. Tác động tài chính

Phân tích theo:

- Giá trị gross và net.
- Currency và tỷ giá.
- Debit/credit và account.
- Tax, discount, freight và rounding.
- Open item, payment status và due date.
- Tác động đến P&L, balance sheet, cash flow và management report.

Không cộng gộp các khoản khác currency hoặc khác pháp nhân khi chưa quy đổi theo chính sách. Không bù trừ hai sai lệch trái dấu để kết luận không có impact.

### 13.3. Tác động vận hành

- Giao dịch đang bị hold.
- Queue/backlog và thời gian xử lý.
- Đơn hàng, giao hàng hoặc sản xuất bị ảnh hưởng.
- Nhân sự phải làm workaround.
- SLA, close calendar và nghĩa vụ với khách hàng/nhà cung cấp.
- Khả năng khôi phục và thời gian gián đoạn.

### 13.4. Affected population

Phải xác định từ giao dịch đầu tiên có khả năng sai đến giao dịch cuối cùng trước khi containment hoàn tất. Dùng điều kiện filter có thể tái lập, không chỉ ước lượng theo cảm tính. Lưu query/report version và control total.

## 14. Chọn phương án khắc phục theo lớp nguyên nhân

| Nguyên nhân | Hướng xử lý chính | Kiểm tra sau sửa |
|---|---|---|
| Source data sai | Xác minh và sửa tại hệ thống nguồn theo owner | Source-to-target reconciliation |
| Mapping sai | Sửa mapping/version, chạy lại phần bị ảnh hưởng có kiểm soát | Key-level duplicate/missing check |
| Master data sai | Sửa master record có phê duyệt và effective date | Transaction retest và audit |
| Configuration sai | Change request, test, approve, transport | Regression và posting validation |
| Transaction đã post sai | Reversal/correction theo quy trình nghiệp vụ | Document chain, subledger và GL |
| Interface lỗi | Sửa contract/mapping/retry, xử lý backlog | Idempotency và source-target status |
| Cut-off sai | Xác định delta và xử lý đúng kỳ | Snapshot/timestamp reconciliation |
| User/process error | Sửa phân công, validation, training hoặc workflow | Negative/positive scenario test |
| Report logic sai | Sửa logic/filter/semantic layer | Reconcile với source reports |

Không chọn phương án dựa trên việc thao tác nào nhanh nhất. Cần bảo đảm tính toàn vẹn, audit trail, kỳ kế toán và khả năng tái lập.

## 15. Sửa dữ liệu mở đầu và các khoản mở

### 15.1. Xác định loại sai dữ liệu

Trước khi sửa, phân loại:

- Sai giá trị: amount, quantity, currency hoặc valuation.
- Sai khóa: customer, supplier, material, asset hoặc GL account.
- Sai thuộc tính: due date, payment term, tax code, stock status, location.
- Thiếu bản ghi: khoản mở hoặc đối tượng chưa được chuyển.
- Trùng bản ghi: cùng source key xuất hiện nhiều lần.
- Sai trạng thái: khoản đã thanh toán nhưng vẫn open, hoặc ngược lại.
- Sai thời điểm: posting date, effective date hoặc cut-off.

Mỗi loại cần cách sửa và đối soát khác nhau. Sửa số tiền không thể xử lý lỗi sai partner; sửa partner không tự giải quyết lỗi due date.

### 15.2. Quy trình sửa

1. Xác định source record và target record liên quan.
2. Xác minh giá trị đúng với Data Owner/Finance/Process Owner.
3. Kiểm tra giao dịch đã được sử dụng hoặc đã post downstream chưa.
4. Xác định sửa source, mapping, target master hay chứng từ.
5. Tạo correction/change record và phê duyệt.
6. Thực hiện bằng công cụ được hỗ trợ, có người kiểm tra độc lập.
7. Đối chiếu before/after và kiểm tra duplicate/missing.
8. Kiểm tra báo cáo/subledger/GL và các hệ thống nhận dữ liệu.
9. Lưu bằng chứng và đóng discrepancy khi đạt tiêu chí.

### 15.3. Sửa khoản mở AR/AP

Với khoản phải thu/phải trả:

- Xác nhận invoice/reference gốc.
- Xác nhận partner và reconciliation account.
- Xác nhận due date, baseline date, payment term và currency.
- Kiểm tra partial payment, credit memo, clearing và dispute.
- Xác định khoản đã được dùng trong payment/collection proposal chưa.
- Xử lý reversal/reimport hoặc correction theo công cụ được hỗ trợ.
- Đối chiếu partner balance, aging, open item và GL control account.

Không đổi partner trên một khoản đã được thanh toán/cleared mà không xem xét chứng từ liên quan. Có thể cần reversal và tạo lại theo quy trình thay vì sửa trực tiếp bản ghi đã post.

### 15.4. Sửa tồn kho

Đối với tồn kho:

- Đối chiếu physical count, goods receipt/issue, transfer và stock-in-transit.
- Xác định ownership và stock status.
- Kiểm tra item, UoM conversion, batch/serial và location.
- Xác định quantity và value bị ảnh hưởng.
- Chọn location transfer, status change, reversal hoặc inventory adjustment đúng nguyên nhân.
- Kiểm tra valuation và account determination.
- Đối chiếu inventory subledger với GL.

Không dùng inventory adjustment để che lỗi GR, GI hoặc interface duplicate. Sửa chứng từ gốc nếu nguyên nhân nằm ở giao dịch đó.

### 15.5. Sửa tài sản cố định

Đối chiếu asset master, acquisition document, capitalization date, useful life, depreciation key, accumulated depreciation và GL. Nếu sai ngày bắt đầu khấu hao hoặc depreciation key, cần đánh giá các kỳ đã chạy và kỳ chưa chạy. Không chỉ sửa master data rồi giả định các kỳ trước tự tính lại.

### 15.6. Kiểm tra double count

Khi import open items và opening balances, kiểm tra:

- Khoản mở đã tạo số dư tài khoản đối chiếu chưa.
- Có import cả chi tiết subledger và tổng GL lần nữa không.
- Tồn kho có được tạo từ stock quantity/value và journal tổng song song không.
- Tài sản có chuyển gross cost và accumulated depreciation đồng thời với net book value bổ sung không.
- Bank opening balance có trùng với statement item hoặc outstanding transaction không.

## 16. Sửa quy tắc cấu hình có kiểm soát

### 16.1. Xác định rule và phạm vi

Trước khi đổi cấu hình, xác định:

- Rule ID hoặc cấu hình liên quan.
- Module, process, legal entity và transaction type.
- Điều kiện đầu vào và giá trị hiện tại.
- Expected rule/value.
- Giao dịch đã bị ảnh hưởng.
- Effective date và kỳ kế toán.
- Dependency với master data/interface/workflow.

### 16.2. Change control

Quy trình tối thiểu:

1. Mở change request và liên kết discrepancy/defect.
2. Phân tích impact và phạm vi giao dịch.
3. Đề xuất cấu hình mới, lý do và rollback value.
4. Review bởi functional owner và domain owner.
5. Test positive, negative, boundary và regression trên môi trường phù hợp.
6. Phê duyệt trước khi transport/deploy.
7. Triển khai theo cửa sổ và người thực hiện được chỉ định.
8. Kiểm tra config version trên production.
9. Reconcile các giao dịch phát sinh sau thay đổi.
10. Theo dõi và đóng change sau khi có evidence.

### 16.3. Phân biệt sửa cấu hình và sửa dữ liệu

Nếu một tax code bị gán sai cho một master record, cần xác định lỗi nằm ở mapping/master data hay tax procedure. Thay tax procedure toàn cục để sửa một record có thể làm sai các giao dịch khác.

Nếu account determination sai với một valuation class, không nên sửa journal thủ công cho từng giao dịch mà bỏ qua rule. Phải sửa rule, xác định các document đã post và lập kế hoạch correction cho phạm vi bị ảnh hưởng.

### 16.4. Thay đổi có hiệu lực hồi tố

Thay cấu hình có thể chỉ áp dụng cho giao dịch tương lai. Giao dịch đã post thường không tự động được tính lại. Cần phân loại:

- Chưa post: có thể sửa input/config rồi xử lý lại.
- Đã tạo chứng từ nhưng chưa post: kiểm tra sửa/huỷ theo workflow.
- Đã post subledger/GL: reversal/correction và repost theo quy định.
- Đã gửi dữ liệu ra hệ thống ngoài: cần đồng bộ correction và đối soát với bên nhận.

Không giả định transport mới sẽ sửa lịch sử.

### 16.5. Rollback cấu hình

Rollback phải xác định version trước, dependency, giao dịch đã xử lý trong thời gian cấu hình mới hoạt động và cách reconcile. Khôi phục cấu hình cũ không tự đảo các bút toán đã phát sinh.

## 17. Xử lý giao dịch đã post sai

### 17.1. Vì sao cần thận trọng?

Giao dịch đã post có thể ảnh hưởng subledger, GL, tax, payment, inventory, báo cáo và hệ thống bên ngoài. Sửa trực tiếp dữ liệu sau post có thể phá vỡ audit trail hoặc làm số dư không còn khớp.

### 17.2. Cây quyết định

~~~text
Sai lệch được phát hiện
          |
          v
Giao dịch đã post chưa?
   |                 |
  Chưa              Đã post
   |                 |
Sửa input/rule    Có reversal/correction
và kiểm tra lại?  được hỗ trợ không?
                     |          |
                    Có         Không
                     |          |
               Reverse/correct  Escalate Finance/
               theo quy trình   Process Owner và
               rồi repost       dùng phương án được duyệt
                     |
                     v
             Reconcile toàn bộ
             chứng từ và báo cáo
~~~

### 17.3. Reversal và correction

Khi reversal:

- Tham chiếu chứng từ gốc.
- Ghi lý do và người phê duyệt.
- Kiểm tra kỳ mở/đóng và posting date.
- Đảo đúng số tiền, quantity và account theo quy tắc.
- Tạo giao dịch đúng nếu quy trình yêu cầu.
- Đối chiếu chuỗi original–reversal–replacement.

Nếu kỳ đã đóng, cần xử lý theo chính sách điều chỉnh kỳ và thẩm quyền Finance. Không backdate hoặc mở kỳ ngoài quy trình được phê duyệt.

### 17.4. Journal adjustment không phải cách sửa mặc định

Journal có thể điều chỉnh giá trị kế toán trong trường hợp được phép, nhưng không tự sửa:

- Partner open item.
- Inventory quantity/location/batch.
- Asset subledger.
- Payment status.
- Source document hoặc interface status.

Nếu chỉ post journal để làm GL cân mà subledger vẫn sai, sai lệch vẫn tồn tại và có thể tái xuất hiện khi reconciliation hoặc kỳ sau.

## 18. Sai lệch do tích hợp trong chu kỳ đầu

### 18.1. Các tình huống

- Message bị gửi nhiều lần.
- Message được gửi nhưng hệ thống đích từ chối.
- Target đã post nhưng source không nhận response.
- Message sai thứ tự.
- Mapping code giữa hai hệ thống khác nhau.
- File thiếu dòng hoặc bị xử lý một phần.
- Queue backlog làm dữ liệu đến sai cut-off.
- Scheduler chạy trước khi master data sẵn sàng.

### 18.2. Quy trình xử lý

1. Giữ message ID, correlation ID, source record và target document.
2. Kiểm tra trạng thái target trước khi retry.
3. Phân loại rejected, pending, processed, duplicate hoặc unknown.
4. Kiểm tra schema, mapping, master data và permission.
5. Sửa nguyên nhân tại producer/consumer/mapping.
6. Replay theo batch/record được phê duyệt với idempotency key.
7. Kiểm tra một source transaction có đúng một target result.
8. Đối chiếu control total và business status.
9. Theo dõi queue, dead-letter và retry sau sửa.

### 18.3. Không replay mù

Không replay toàn bộ queue chỉ vì interface đã hoạt động trở lại. Message có thể đã được xử lý nhưng response bị mất. Cần tra cứu trạng thái đích trước; nếu không xác định được, giữ unknown và escalated.

## 19. Ví dụ phân tích sai lệch đầu chu kỳ

### 19.1. AR sai đối tác do mapping

Triệu chứng: tổng AR và GL control account khớp nhưng tuổi nợ theo khách hàng sai.

Kiểm tra:

- Source customer ID và target business partner.
- Mapping version và chuẩn hóa khóa.
- Invoice/document reference và due date.
- Open item có bị duplicate hoặc swapped không.

Xử lý: giữ evidence, xác minh partner đúng với Finance/Data Owner, sửa mapping, xử lý target record theo thủ tục reset/reversal/correction được hỗ trợ, kiểm tra từng open item và aging. Không chấp nhận chỉ vì tổng AR không đổi.

### 19.2. Tồn kho sai giá trị do valuation rule

Triệu chứng: quantity theo kho khớp nhưng giá trị inventory/GL khác expected.

Kiểm tra:

- Valuation area/class và price control.
- Standard/moving average price.
- UoM conversion và rounding.
- Movement type và account determination.
- Goods receipt/issue và price difference.

Xử lý: xác định lỗi nằm ở master data, giá hay cấu hình; kiểm thử rule với các giao dịch đại diện; đánh giá document đã post; điều chỉnh/reverse theo Finance/Costing approval; đối chiếu inventory subledger và GL.

### 19.3. AP invoice bị post trùng do retry

Triệu chứng: một invoice từ source xuất hiện hai chứng từ AP.

Kiểm tra:

- Supplier invoice reference và duplicate check rule.
- Message ID/idempotency key.
- Target document và response timeout.
- Queue retry history và batch run.

Xử lý: dừng replay, xác định chứng từ hợp lệ, reverse/void chứng từ trùng theo quy trình, sửa idempotency/duplicate validation và kiểm tra các invoice khác cùng phạm vi.

### 19.4. Bank reconciliation lệch do cut-off

Triệu chứng: bank statement và cash GL lệch sau chu kỳ đầu.

Kiểm tra:

- Statement date, posting date và value date.
- Outstanding transfer/check.
- Payment batch và bank response.
- Duplicate statement import.
- Reconciliation rule và clearing account.

Xử lý: xác định giao dịch thuộc snapshot nào, trạng thái đã gửi/đã thanh toán/đang chờ, sau đó clear hoặc correction theo quy trình. Không tạo journal để ép số dư ngân hàng bằng sao kê nếu chưa xác định khoản chênh lệch.

### 19.5. Khấu hao tài sản sai kỳ

Triệu chứng: depreciation expense hoặc accumulated depreciation không đúng kỳ đầu.

Kiểm tra:

- Capitalization/depreciation start date.
- Useful life, depreciation key và convention.
- Asset class và account determination.
- Asset value và accumulated depreciation opening.
- Depreciation run parameters và period.

Xử lý: Finance/Asset Owner xác nhận thông số đúng; đánh giá kỳ đã chạy; sửa master/config theo change control; chạy lại hoặc điều chỉnh theo quy trình được hỗ trợ; đối chiếu asset subledger với GL.

## 20. Kiểm soát sau khi sửa

### 20.1. Kiểm tra đúng đối tượng và đúng kết quả

Sau khi sửa, xác minh:

- Source record và target record liên kết đúng.
- Số lượng, giá trị, currency và status đúng.
- Không có duplicate hoặc missing.
- Ngày hiệu lực, posting date và period đúng.
- User/service account thực hiện đúng quyền.
- Workflow và approval đúng thẩm quyền.
- Interface và downstream system nhận trạng thái đúng.

### 20.2. Reconciliation nhiều lớp

Thực hiện theo thứ tự:

1. Record-level: từng bản ghi/chứng từ.
2. Object-level: partner, material, asset, bank account.
3. Subledger-level: AR, AP, inventory, fixed asset.
4. GL-level: account, company code, ledger, currency.
5. Process-level: P2P, O2C, inventory, payroll hoặc process liên quan.
6. Reporting-level: báo cáo tài chính, quản trị và vận hành.

Nếu chỉ đối chiếu tổng GL, lỗi ở partner/location/status có thể không được phát hiện.

### 20.3. Retest và regression

Retest xác minh đúng lỗi đã sửa. Regression xác minh thay đổi không làm hỏng quy trình hoặc giao dịch liên quan.

Ví dụ, sửa account determination cho một valuation class cần kiểm tra:

- Goods receipt.
- Goods issue.
- Transfer.
- Inventory adjustment.
- Scrap/return nếu thuộc scope.
- Inventory subledger và GL.

Không chỉ chạy lại đúng một chứng từ từng bị lỗi.

### 20.4. Kiểm tra kỳ tiếp theo

Một số sai lệch chỉ lộ ra khi chạy lại chu kỳ:

- Payment run hoặc collection run tiếp theo.
- Depreciation run.
- Inventory valuation/closing.
- Recurring journal và allocation.
- Tax reporting.
- Bank statement import.
- Aging và dunning.

Đóng discrepancy cần xác định có cần theo dõi thêm một chu kỳ hay không. Nếu chưa có bằng chứng ở kỳ tiếp theo, trạng thái có thể là Resolved—Monitoring thay vì Closed.

## 21. Điều kiện đóng discrepancy

Một sai lệch chỉ được đóng khi:

- Root cause đã được xác định hoặc có kết luận điều tra được phê duyệt.
- Phạm vi bị ảnh hưởng đã được xác định.
- Hành động sửa đã hoàn tất và có evidence.
- Giao dịch/source record đã được sửa đúng cách.
- Reconciliation record-level và tổng hợp đạt.
- Subledger/GL/report downstream khớp nếu có ảnh hưởng.
- Duplicate/missing/unknown transaction đã được xử lý.
- Control/config/mapping change đã qua review và approval.
- Retest/regression pass.
- Process Owner và domain owner ký xác nhận.
- Action còn lại có owner, due date và trạng thái monitoring.

### 21.1. Các trạng thái xử lý

| Trạng thái | Ý nghĩa |
|---|---|
| New | Vừa phát hiện, chưa phân loại |
| Triaging | Đang khoanh vùng |
| Contained | Đã hạn chế phát sinh thêm |
| Root Cause Confirmed | Đã xác minh nguyên nhân |
| Fix In Progress | Đang sửa |
| Retest Pending | Đang chờ kiểm thử lại |
| Resolved—Monitoring | Đã sửa, cần theo dõi thêm |
| Closed | Đủ tiêu chí và có xác nhận |
| Reopened | Lỗi tái diễn hoặc bằng chứng mới cho thấy chưa xử lý hết |

Không chuyển sang Closed chỉ vì ticket kỹ thuật đã hoàn tất. Kết quả nghiệp vụ và reconciliation phải đạt.

## 22. Vai trò và trách nhiệm xử lý sai lệch

| Vai trò | Trách nhiệm |
|---|---|
| Process Owner | Điều phối quy trình, xác nhận tác động và kết quả nghiệp vụ |
| Finance/GL Owner | Xác nhận số dư, posting, kỳ và reconciliation tài chính |
| Subledger Owner | Xác nhận AR/AP/inventory/asset detail |
| Data Owner | Xác nhận source, master data, mapping và quality |
| Configuration/Functional Owner | Phân tích và sửa rule/config |
| Integration Owner | Truy vết message, queue, retry và source-target status |
| Operations Owner | Containment, lịch vận hành, monitoring và recovery |
| Security/IAM Owner | Quyền, SoD và audit |
| Action Owner | Thực hiện corrective action |
| Independent Reviewer | Kiểm tra kết quả và bằng chứng |
| Test Manager/QA | Điều phối retest, regression và test evidence |

Một discrepancy có thể cần nhiều người sửa, nhưng cần một owner điều phối xuyên suốt. Người thực hiện sửa không tự thay thế reviewer hoặc approver nếu quy định yêu cầu độc lập.

## 23. Biểu mẫu discrepancy và root cause

### 23.1. Discrepancy record

| Trường | Nội dung |
|---|---|
| Discrepancy ID | Mã duy nhất |
| Date/time detected | Thời điểm phát hiện |
| Process/module | Quy trình và module |
| Legal entity/period | Pháp nhân và kỳ |
| Source/target IDs | Khóa và chứng từ |
| Expected result | Kết quả đúng |
| Actual result | Kết quả thực tế |
| Variance | Chênh lệch số lượng/giá trị/trạng thái |
| Data/config version | Phiên bản mapping/cấu hình |
| Severity/priority | Mức độ và thứ tự xử lý |
| Containment | Biện pháp tạm thời |
| Root cause | Nguyên nhân đã xác minh |
| Affected population | Phạm vi giao dịch |
| Risk/defect links | Mã liên quan |
| Owner/action owner | Người điều phối và người sửa |
| Due date/status | Hạn và trạng thái |
| Evidence | Log, report, document và approval |

### 23.2. Root cause analysis record

~~~text
ROOT CAUSE ANALYSIS
Discrepancy ID:
Observed symptom:
Expected result:
Actual result:
Affected scope:
Timeline:

Immediate cause:
Contributing factors:
Root cause:
Evidence supporting root cause:
Why existing control did not detect/prevent:

Corrective action:
Preventive action:
Control owner:
Action owner:
Independent reviewer:
Retest/regression:
Reconciliation result:
Closure approval:
~~~

## 24. Kế hoạch corrective và preventive action (CAPA)

### 24.1. Corrective action

Khắc phục sai lệch đã xảy ra:

- Sửa dữ liệu hoặc mapping.
- Đảo/repost giao dịch.
- Sửa cấu hình và xử lý giao dịch bị ảnh hưởng.
- Replay message được chọn lọc.
- Điều chỉnh báo cáo và phát hành lại nếu cần.

### 24.2. Preventive action

Ngăn lỗi tái diễn:

- Validation key và master data.
- Reconciliation theo partner/document/location.
- Duplicate detection/idempotency.
- Configuration regression test.
- Role/SoD review.
- Tự động cảnh báo variance.
- Thêm approval hoặc independent review.
- Cải thiện runbook, training và process handoff.

### 24.3. Kiểm tra hiệu lực CAPA

Không đóng CAPA chỉ vì đã triển khai thay đổi. Xác định thời gian và số giao dịch cần quan sát, ngưỡng pass/fail, người review và cách mở lại nếu lỗi tái diễn.

## 25. Chỉ số ổn định chu kỳ đầu

| Chỉ số | Ý nghĩa |
|---|---|
| Opening data reconciliation rate | Tỷ lệ dữ liệu mở đầu đối soát đạt |
| First-cycle discrepancy count | Số sai lệch trong chu kỳ đầu |
| Critical/high discrepancy aging | Tuổi sai lệch nghiêm trọng |
| Duplicate/missing transaction count | Giao dịch trùng hoặc thiếu |
| Subledger-to-GL variance | Chênh lệch subledger và GL |
| First-time-right rate | Tỷ lệ giao dịch đúng ngay lần đầu |
| Interface success/retry rate | Chất lượng xử lý tích hợp |
| Manual adjustment volume | Mức phụ thuộc vào điều chỉnh thủ công |
| Repeat discrepancy rate | Tỷ lệ lỗi tái diễn |
| CAPA overdue rate | Hành động khắc phục quá hạn |
| Reconciliation completion time | Thời gian hoàn thành đối soát |
| Reopened discrepancy rate | Tỷ lệ sai lệch phải mở lại |

Phân đoạn theo process, module, pháp nhân, site, nhóm dữ liệu, interface và kỳ. Chỉ số tổng toàn doanh nghiệp có thể che một nhóm giao dịch đang sai nghiêm trọng.

## 26. Ma trận kiểm thử xử lý sai lệch

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| FOC-01 | Tổng GL cân nhưng AR sai partner | Phát hiện ở record/partner reconciliation |
| FOC-02 | Opening balance và open item cùng tạo control balance | Phát hiện double count |
| FOC-03 | AR thiếu due date | Bị reject hoặc đưa exception có owner |
| FOC-04 | AP invoice bị import trùng | Duplicate check phát hiện và không post lần hai |
| FOC-05 | Inventory quantity đúng nhưng location sai | Location-level reconciliation fail |
| FOC-06 | Inventory quantity đúng nhưng valuation class sai | Posting/account determination test fail |
| FOC-07 | Asset NBV bị cộng ngoài gross/depreciation | Phát hiện double count |
| FOC-08 | Bank statement lệch do cut-off | Phân loại timing/open item, không journal ép cân |
| FOC-09 | Tax code không phù hợp transaction type | Validation/config test fail |
| FOC-10 | Exchange rate date sai | Phát hiện currency/period variance |
| FOC-11 | Posting period đóng | Giao dịch bị chặn theo policy |
| FOC-12 | Interface timeout sau khi target post | Tra cứu target trước retry |
| FOC-13 | Replay cùng message ID | Không tạo document duplicate |
| FOC-14 | Queue có message trước cut-off | Phân loại watermark và xử lý đúng snapshot |
| FOC-15 | Sửa config nhưng không regression | Change không được đóng |
| FOC-16 | Sửa master data sau khi đã có transaction | Đánh giá lịch sử và correction chain |
| FOC-17 | Giao dịch đã post sai account | Reversal/correction có reference và approval |
| FOC-18 | Journal điều chỉnh GL nhưng subledger còn sai | Discrepancy chưa được đóng |
| FOC-19 | Mapping được sửa nhưng target còn record R1 | Phát hiện duplicate/stale record |
| FOC-20 | Reconciliation dùng hai snapshot khác thời điểm | Test fail; chuẩn hóa cut-off |
| FOC-21 | Người sửa tự phê duyệt correction | SoD/approval check fail |
| FOC-22 | Không lưu config version và migration run ID | Evidence incomplete |
| FOC-23 | CAPA hoàn tất nhưng lỗi tái diễn | Reopen và đánh giá hiệu lực control |
| FOC-24 | Ticket kỹ thuật đóng nhưng Finance chưa xác nhận | Discrepancy chưa Closed |
| FOC-25 | Kỳ tiếp theo chạy depreciation/payment/closing | Kiểm tra không tái phát và report đúng |

## 27. Ví dụ thực hành: phân biệt lỗi dữ liệu và lỗi cấu hình

### 27.1. Ví dụ A — Sai đối tác trong opening AR

> **Dữ liệu minh họa độc lập:** Nguồn có hai khoản phải thu: INV-A của khách A là 80 triệu đồng, quá hạn; INV-B của khách B là 50 triệu đồng, chưa đến hạn. Đích vẫn có tổng AR 130 triệu đồng nhưng INV-A gắn sang B và INV-B gắn sang A.

| Đối tác | Nguồn | Đích | Variance (đích − nguồn) |
|---|---:|---:|---:|
| A | 80 | 50 | −30 |
| B | 50 | 80 | +30 |
| Tổng | 130 | 130 | 0 |

**Phân tích:**

1. Đây là sai lệch mapping/key trên opening item.
2. Tổng AR không đổi nhưng tuổi nợ, collection, dispute và customer statement sai.
3. Giữ source/target records, mapping version và import log.
4. Xác minh partner đúng từ invoice/source system.
5. Sửa mapping và xử lý các target records sai bằng công cụ được hỗ trợ.
6. Kiểm tra mỗi source invoice có đúng một target open item.
7. Finance xác nhận partner balance, aging và GL control account.

Không dùng journal để chuyển 30 triệu giữa hai khách hàng. Journal tổng không sửa được danh tính khoản mở và lịch sử thu nợ.

### 27.2. Ví dụ B — Sai tài khoản do cấu hình định giá

> **Dữ liệu minh họa độc lập:** Một vật tư có 10 chiếc, giá trị theo quy tắc được duyệt là 2 triệu đồng. Goods issue tạo bút toán vào tài khoản chi phí khác với account determination đã duyệt.

**Phân tích:**

1. Xác định movement/material document và FI document.
2. Kiểm tra valuation area, valuation class, movement type và account determination.
3. So sánh config production với baseline đã phê duyệt.
4. Xác định lỗi do valuation class của master data hay do rule cấu hình.
5. Đánh giá các giao dịch khác dùng cùng rule trong phạm vi thời gian.
6. Sửa master/config qua change control.
7. Kiểm thử GR, GI, transfer và inventory adjustment liên quan.
8. Finance/Costing xác nhận reversal/correction cho giao dịch đã post.
9. Đối chiếu inventory subledger và GL sau sửa.

Không thay tài khoản của một journal riêng lẻ mà bỏ qua rule đang tạo sai cho các giao dịch tiếp theo.

### 27.3. Ví dụ C — Sai lệch do cut-off, không phải dữ liệu sai

> **Dữ liệu minh họa độc lập:** Nguồn chốt lúc 20:00 có 100 đơn vị tồn kho. Một goods issue 10 đơn vị được post lúc 20:10 trên hệ thống mới. Báo cáo nguồn 20:00 so với báo cáo đích 20:15 cho thấy đích còn 90.

**Phân tích:**

- Chênh lệch 10 đơn vị có thể là giao dịch sau snapshot.
- Kiểm tra document ID, posting timestamp, source of truth và cut-off.
- Xác nhận goods issue hợp lệ và đã được phản ánh đúng.
- Đối chiếu snapshot 20:00 với snapshot 20:00; hoặc bridge bằng delta transaction từ 20:00 đến 20:15.
- Không sửa opening quantity từ 100 xuống 90 nếu 10 đơn vị là giao dịch phát sinh sau cut-off.

### 27.4. So sánh ba ví dụ

| Ví dụ | Nguyên nhân | Lớp cần sửa | Bằng chứng xác nhận |
|---|---|---|---|
| A — AR partner swap | Mapping/key | Mapping và target open items | Partner-level reconciliation |
| B — Wrong GL account | Master/config rule | Valuation class/account determination | Posting retest, subledger-to-GL |
| C — 10 units timing | Cut-off/time | Snapshot/delta reconciliation | Timestamp và movement document |

## 28. Tổ chức review và đóng chu kỳ đầu

### 28.1. Daily/weekly control review

Trong giai đoạn đầu, tổ chức review theo tần suất phù hợp với rủi ro:

- Discrepancy mới và discrepancy quá hạn.
- Payment, invoice, goods movement và payroll exception.
- Interface backlog, rejected message và retry.
- Opening data/subledger/GL variance.
- Access/SoD issue.
- Action owner, blocker và quyết định cần escalated.

Review cần có người quyết định, không chỉ đọc dashboard. Các sai lệch Critical/High phải có containment và action ngay.

### 28.2. First-cycle close review

Trước khi xác nhận chu kỳ đầu:

1. Chốt thời điểm và phạm vi kỳ.
2. Xác nhận giao dịch pending, offline và interface backlog.
3. Đối chiếu opening balance và movement trong kỳ.
4. Đối chiếu AR/AP/inventory/fixed asset/bank subledger với GL.
5. Xác nhận tax, currency, valuation và posting period.
6. Xem xét journal, reversal, adjustment và manual workaround.
7. Xác nhận báo cáo tài chính và báo cáo vận hành.
8. Review discrepancy còn mở, waiver và residual risk.
9. Lấy sign-off từ Finance, Process Owner và domain owner.
10. Chuyển các action chưa đóng sang kỳ sau với owner và due date.

### 28.3. Không đóng kỳ khi chưa rõ giao dịch treo

Giao dịch pending/unknown phải có trạng thái, owner và kế hoạch xử lý. Không tự loại khỏi reconciliation chỉ vì chưa có response. Đối với payment hoặc inventory movement, cần xác minh target status trước khi retry hoặc tạo correction.

### 28.4. Điều kiện ổn định để kết thúc hypercare

- Không còn discrepancy Critical/High chưa có phương án được phê duyệt.
- Reconciliation hoàn thành theo phạm vi và kỳ.
- Interface backlog và exception queue trong ngưỡng.
- Các role/SoD và quyền tạm đã được rà soát.
- First-cycle close hoàn tất với sign-off.
- Ticket backlog có owner, SLA và xu hướng ổn định.
- CAPA có kế hoạch và review date.
- Operations nhận dashboard, runbook và support ownership.

## 29. Bài tập thực hành

### Đề bài

Một doanh nghiệp vừa go-live ERP và đang hoàn thành chu kỳ vận hành đầu tiên. Có bốn phát hiện độc lập:

**Tình huống 1 — AR:** Tổng AR nguồn và đích đều là 500 triệu đồng. Khi đối chiếu theo khách hàng, khách A thiếu 40 triệu và khách B thừa 40 triệu. Một invoice quá hạn của A đang xuất hiện trong aging của B.

**Tình huống 2 — Inventory:** Quantity theo item/location khớp physical count, nhưng giá trị tồn kho và tài khoản GL khác với expected. Vật tư thuộc một valuation class mới được tạo trước go-live.

**Tình huống 3 — AP interface:** Một invoice bị timeout sau khi gửi sang ERP. Source vẫn ở trạng thái pending; target có một AP document đã post. Queue đang chuẩn bị retry.

**Tình huống 4 — Bank cut-off:** Bank statement được import sau thời điểm snapshot GL. Báo cáo so sánh cho thấy tiền gửi lệch, nhưng có một transfer đang outstanding.

Hãy thực hiện:

1. Phân loại từng phát hiện: opening data, mapping/master data, configuration, integration hay cut-off.
2. Đề xuất containment phù hợp cho từng tình huống.
3. Liệt kê dữ liệu và log cần thu thập trước khi sửa.
4. Xác định risk owner, action owner và người xác nhận chuyên môn.
5. Đề xuất phương án sửa và cách xử lý giao dịch đã post.
6. Nêu các bước retest/regression và reconciliation cần chạy.
7. Xác định tiêu chí để đóng từng discrepancy.
8. Nêu những điều kiện chưa được phép kết luận chu kỳ đầu đã ổn định.

### Gợi ý tự đối chiếu

1. **AR:** mapping/key error trên opening item. **Inventory:** cần xác định valuation class/master data hay account determination configuration. **AP:** integration timeout/unknown outcome, target đã post. **Bank:** cut-off/timing và outstanding transfer.
2. AR: giữ các khoản mở liên quan và báo cáo aging; Inventory: kiểm soát posting rule liên quan nếu tiếp tục gây sai; AP: pause retry cho invoice/message đó; Bank: giữ reconciliation exception và không journal ép cân.
3. AR: source invoice, partner, due date, mapping/load log. Inventory: material master, valuation class, price control, movement và FI document. AP: message ID, correlation ID, target AP document, queue/retry log. Bank: statement date, value date, posting timestamp và transfer reference.
4. Finance/AR Owner và Data Owner cho AR; Inventory/Costing và Finance cho tồn kho; AP Process Owner và Integration Owner cho invoice; Treasury/Bank Reconciliation và Finance cho bank.
5. AR: sửa mapping và correction open item. Inventory: sửa master/config theo change control và xử lý các posting đã ảnh hưởng. AP: tra target status, không retry nếu document đã post; đồng bộ source status. Bank: đối chiếu outstanding transfer theo cut-off.
6. Retest theo đúng kịch bản và regression các giao dịch dùng cùng mapping/rule/interface; reconcile partner, item/location/value, AP document và bank/GL.
7. Mỗi lỗi phải có root cause, scope, correction evidence, không duplicate/missing, reconciliation pass và owner ký.
8. Không kết luận ổn định nếu còn unknown payment, variance trọng yếu, interface backlog không owner, subledger/GL lệch, SoD issue hoặc CAPA quá hạn.

## 30. Checklist xử lý sai lệch và ổn định chu kỳ đầu

- [ ] Snapshot, cut-off, timezone và source of truth được xác định.
- [ ] Opening balances và open items được kiểm tra theo khóa chi tiết.
- [ ] Không double count subledger/open item và GL control balance.
- [ ] AR/AP đúng partner, document, due date, currency và status.
- [ ] Inventory đúng item, quantity, location, batch/serial, stock status và value.
- [ ] Fixed asset đúng gross cost, accumulated depreciation và net book value.
- [ ] Bank balance đối chiếu với statement và outstanding items.
- [ ] Configuration baseline/version được xác nhận.
- [ ] Account determination, tax, currency, UoM, valuation, period và workflow được kiểm tra.
- [ ] Mỗi discrepancy có ID, expected/actual, variance và evidence.
- [ ] Severity, priority, containment và affected population được xác định.
- [ ] Root cause có bằng chứng, không kết luận chung chung.
- [ ] Source/mapping/master/config/transaction/interface được sửa đúng lớp.
- [ ] Giao dịch đã post được xử lý bằng reversal/correction có reference và approval.
- [ ] Không replay message khi chưa xác minh target status.
- [ ] Không dùng journal/adjustment để che lỗi subledger hoặc interface.
- [ ] Config/data changes qua review, approval và regression.
- [ ] Retest và reconciliation hoàn tất theo record, object, subledger, GL và report.
- [ ] Người sửa và người review được phân tách phù hợp.
- [ ] CAPA có owner, due date và hiệu lực được kiểm tra.
- [ ] Discrepancy chỉ Closed khi business/domain owner xác nhận.
- [ ] First-cycle close review hoàn tất.
- [ ] Pending/unknown/offline transaction có owner và cách xử lý.
- [ ] Hypercare exit criteria đạt và Operations nhận bàn giao.

**Điểm cốt lõi:** Sai lệch trong chu kỳ đầu phải được truy vết về đúng lớp nguyên nhân: dữ liệu mở đầu, mapping/master data, quy tắc cấu hình, giao dịch, tích hợp hoặc cut-off. Giữ bằng chứng trước khi sửa; xác định phạm vi; sửa ở đúng lớp; xử lý giao dịch đã post bằng quy trình có audit; sau đó retest và đối soát từ bản ghi đến subledger, GL và báo cáo. Chỉ đóng sai lệch khi kết quả nghiệp vụ được xác nhận và có kế hoạch ngăn lỗi tái diễn.
