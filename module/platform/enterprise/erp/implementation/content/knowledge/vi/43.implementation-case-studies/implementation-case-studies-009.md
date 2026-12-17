# Tổ chức hypercare cho kỳ đóng sổ đầu tiên

## 1. Bối cảnh và mục tiêu của tình huống

Go-live ERP thường được xem là một mốc lớn, nhưng hệ thống chỉ chứng minh được giá trị khi doanh nghiệp vận hành trọn vẹn các chu kỳ thực tế. Kỳ đóng sổ tài chính đầu tiên sau go-live là một trong những phép thử quan trọng nhất: nhiều phân hệ phải hoàn tất đúng cut-off, dữ liệu phải được đối soát, các bút toán phải được kiểm soát và báo cáo tài chính phải có thể giải thích.

Trong giai đoạn này, nhóm vận hành có thể đồng thời gặp lỗi giao diện, batch chạy chậm, dữ liệu chưa đầy đủ, người dùng chưa quen quy trình mới và các câu hỏi về cách xử lý ngoại lệ. Nếu hỗ trợ theo cách nhận ticket rời rạc, Finance có thể không biết giao dịch nào đang chặn đóng kỳ, IT có thể ưu tiên lỗi kỹ thuật ít ảnh hưởng hơn, còn lãnh đạo không có một bức tranh thống nhất về khả năng hoàn tất.

Hypercare cho kỳ đóng sổ đầu tiên là cơ chế hỗ trợ tăng cường có thời hạn, điều phối theo lịch close, rủi ro và phụ thuộc giữa các phân hệ. Mục tiêu là giúp doanh nghiệp hoàn tất kỳ đầu tiên với số liệu có thể kiểm chứng, bảo vệ cut-off và kiểm soát, đồng thời chuyển các vấn đề còn lại sang BAU, Problem Management hoặc Change Management.

Trong dịch vụ **ERP_IMPLEMENTATION**, tình huống này kết nối triển khai, migration, đối soát, kiểm thử liên phòng ban, cutover, bàn giao vận hành và hiện thực hóa lợi ích. Người học cần xem kỳ đóng sổ như một quy trình end-to-end, không phải một danh sách công việc riêng của kế toán tổng hợp.

### Kết quả học tập

Sau bài này, người học có thể:

1. Lập kế hoạch hypercare gắn với close calendar và critical path.
2. Xác định readiness gate trước khi bắt đầu kỳ đóng sổ.
3. Tổ chức close command center, vai trò và escalation.
4. Điều phối workstream GL, AP, AR, Inventory, Fixed Assets, Bank và Costing.
5. Quản lý cut-off, giao dịch muộn, batch và interface backlog.
6. Đối soát subledger, control account và số liệu liên phân hệ.
7. Phân loại incident, defect, data issue và câu hỏi nghiệp vụ.
8. Ra quyết định hold, retry, adjust, reopen hoặc escalate có bằng chứng.
9. Định nghĩa điều kiện hoàn tất close và kết thúc hypercare.
10. Bàn giao issue, known error, runbook và bài học cho BAU.

## 2. Hypercare khác hỗ trợ vận hành thường ngày

Hypercare là giai đoạn hỗ trợ tăng cường ngay sau một thay đổi lớn, rollout hoặc go-live. Với kỳ đóng sổ đầu tiên, hypercare cần được tổ chức theo nhịp close và có sự tham gia trực tiếp của Finance/process owner, functional support, technical/integration support và đội vận hành.

| Tiêu chí | Hypercare kỳ đóng sổ đầu | BAU support thông thường |
| --- | --- | --- |
| Mục tiêu | Hoàn tất chu kỳ đầu và kiểm soát rủi ro chuyển đổi | Duy trì dịch vụ liên tục |
| Nhịp điều phối | Theo checkpoint close, có thể nhiều lần/ngày | Theo SLA và lịch vận hành |
| Nhân sự | Tăng cường chuyên gia dự án, vendor và key user | Đội BAU và tuyến hỗ trợ chuẩn |
| Phạm vi | Quy trình close và phụ thuộc trọng yếu | Toàn bộ dịch vụ theo mô hình hỗ trợ |
| Quyết định | Có close manager/Finance owner/steering escalation | Theo service governance |
| Kết thúc | Khi close được ký, rủi ro còn lại có owner và BAU tiếp nhận | Theo SLA/incident lifecycle |

Hypercare không thay thế kiểm soát tài chính hoặc quyền phê duyệt. Người hỗ trợ có thể hướng dẫn, phân tích và chuẩn bị bằng chứng; chủ quy trình và người có thẩm quyền vẫn phải quyết định bút toán, điều chỉnh và đóng kỳ.

## 3. Phạm vi và giả định của case

Đây là tình huống giả định dùng để thực hành, không đại diện cho một doanh nghiệp cụ thể.

- Doanh nghiệp đã go-live ERP cho một pháp nhân và các phân hệ Finance, Procurement, Sales, Warehouse và Fixed Assets.
- WMS và ngân hàng kết nối với ERP qua interface.
- Đây là kỳ đóng sổ đầu tiên sau go-live.
- Nhóm Finance dùng ERP làm sổ ghi nhận chính theo phạm vi đã phê duyệt.
- Nhóm dự án, BAU, key user và vendor cùng tham gia hypercare.
- Mọi số liệu minh họa trong case được ghi rõ là giả định; số thực tế phải lấy từ hệ thống và hồ sơ được phê duyệt.

### 3.1. Những quy trình phụ thuộc

| Quy trình | Dữ liệu/đầu ra ảnh hưởng tới close |
| --- | --- |
| Procure-to-Pay | GR/IR, AP open items, invoice, payment status |
| Order-to-Cash | AR, revenue, billing, receipts và unapplied cash |
| Inventory/Warehouse | Quantity, valuation, goods movement và cutoff |
| Fixed Assets | Acquisition, capitalization, depreciation và disposal |
| Bank/Treasury | Cash book, bank statement và reconciliation |
| General Ledger | Journal, accrual, allocation, trial balance |
| Costing/Manufacturing nếu thuộc scope | WIP, variance, production settlement |
| Tax/Reporting | Tax output, financial statements và management reports |

### 3.2. Nguyên tắc điều hành

- Dùng một close calendar và một danh sách issue thống nhất.
- Giao dịch phải có trạng thái rõ: committed, pending, rejected hoặc unknown.
- Không chạy lại batch hoặc replay message khi chưa xác minh trạng thái.
- Không dùng journal điều chỉnh để che chênh lệch chưa hiểu nguyên nhân.
- Không thay đổi cut-off hoặc tolerance khi chưa có phê duyệt.
- Mỗi quyết định có owner, lý do, thời điểm và bằng chứng.

## 4. Thiết kế close calendar và critical path

Close calendar xác định công việc, thứ tự, deadline, owner, dependency và đầu ra. Hypercare phải bám lịch này để biết vấn đề nào có thể chặn kỳ đóng sổ.

### 4.1. Lịch mẫu

| Mốc | Công việc | Phụ thuộc | Owner chính | Đầu ra |
| --- | --- | --- | --- | --- |
| T-5 đến T-3 | Kiểm tra master, interface, lịch batch, quyền và open issue | Readiness review | Operations/Process Owner | Readiness checklist |
| T-2 đến T-1 | Rà giao dịch chưa hoàn tất, GR/IR, billing, bank và tài sản | Subledger readiness | AP/AR/Warehouse/FA | Exception register |
| D0 | Chốt cut-off, kiểm soát giao dịch cuối kỳ | Business calendar | Finance Controller | Cut-off confirmation |
| D+1 | Hoàn tất interface, goods movement, AP/AR posting và bank import | D0 | Functional/Integration | Subledger status |
| D+2 | Đối soát Inventory, AP, AR, Fixed Assets và clearing | D+1 | Process Owners | Reconciliation pack |
| D+3 | Accrual, allocation, depreciation, costing/settlement nếu áp dụng | D+2 | Finance/Costing | Journal evidence |
| D+4 | Trial balance, variance review và báo cáo dự thảo | Tất cả workstream | Finance Controller | Draft close pack |
| D+5 | Finance sign-off và đóng kỳ theo quyền | Draft close pack | Finance Director/Controller | Approved close |
| D+6 trở đi | Theo dõi hậu close, chuyển backlog và retrospective | D+5 | BAU/Service Owner | Handover/action log |

Các mốc D+1 đến D+6 là lịch minh họa. Doanh nghiệp phải thay bằng lịch close, cut-off, ngày nghỉ, nghĩa vụ thuế và thẩm quyền thực tế.

### 4.2. Xác định critical path

Một chuỗi phụ thuộc thường gặp:

1. Dừng/hoàn tất giao dịch theo cut-off.
2. Xác nhận interface và batch cuối kỳ.
3. Hoàn tất goods movement và invoice posting.
4. Đối soát subledger với control account.
5. Hoàn tất accrual, depreciation, allocation và costing.
6. Kiểm tra trial balance và variance.
7. Finance review và sign-off.

Nếu một bước nằm trên critical path bị chậm, phải cập nhật forecast close ngay. Không giữ nguyên ngày dự kiến khi dữ liệu mới cho thấy công việc sẽ trễ.

### 4.3. Buffer và quyết định

Buffer cần gắn với rủi ro cụ thể như thời gian chờ bank statement, chạy lại batch, đối chiếu giao dịch muộn hoặc chờ owner xác nhận. Không dùng buffer để bỏ qua kiểm soát hoặc giảm bước review.

## 5. Readiness gate trước kỳ đóng sổ

Không chờ tới D0 mới kiểm tra điều kiện. Hypercare bắt đầu bằng việc xác nhận dữ liệu, hệ thống, con người và quyền đã sẵn sàng.

### 5.1. Data readiness

- Master data trọng yếu đã được xác nhận.
- Opening balances và open items đã đối soát.
- Mapping tài khoản, company code, currency và tax code đúng.
- Các giao dịch migration còn ngoại lệ có owner.
- Không còn duplicate hoặc khóa chưa giải thích trong đối tượng trọng yếu.

### 5.2. Technical readiness

- ERP, database và interface hoạt động.
- Batch/scheduler có lịch và owner.
- Monitoring, alert và log truy cập được.
- Backup gần nhất hợp lệ và recovery path đã biết.
- Queue/backlog trong ngưỡng vận hành.
- Bank statement/payment channel đã kiểm tra.

### 5.3. Process readiness

- SOP close và checklist theo phân hệ đã ban hành.
- Cut-off, posting period và approval matrix rõ.
- Người lập, người kiểm tra và người duyệt được phân công.
- Quy trình giao dịch muộn, reversal và adjustment được xác định.
- Known issue và workaround đã được truyền thông.

### 5.4. People readiness

- Close manager và Finance Controller có mặt trong các checkpoint.
- Key user theo từng phân hệ có lịch trực.
- Functional/technical/vendor on-call phù hợp thời gian close.
- Người thay thế được chỉ định.
- War room, contact tree và escalation channel sẵn sàng.

### 5.5. Gate G0 – Cho phép bắt đầu close

G0 chỉ đạt khi các điều kiện trọng yếu có bằng chứng và owner chấp nhận. Nếu thiếu đối soát opening balance, interface trọng yếu hoặc người có quyền quyết định, cần ghi rủi ro và escalates theo governance trước khi bắt đầu.

## 6. Close command center và nhịp hypercare

### 6.1. Thành phần

Close command center là đầu mối điều phối các workstream trong kỳ đóng sổ. Thành phần thường gồm:

- Close Manager/Incident Commander.
- Finance Controller và GL lead.
- AP, AR, Treasury/Bank Reconciliation.
- Inventory/Warehouse và Costing.
- Fixed Assets.
- Data/Migration và Integration.
- ERP Functional, DBA/Platform và Security.
- Service Desk/BAU.
- Vendor lead khi có phụ thuộc hợp đồng.
- Scribe phụ trách timeline, decision log và dashboard.

### 6.2. Vai trò điều phối

Close Manager điều phối lịch và ưu tiên. Finance Controller quyết định chấp nhận kết quả tài chính trong thẩm quyền. Process owner xác nhận dữ liệu/quy trình thuộc phạm vi. Technical lead xác nhận trạng thái hệ thống. Incident commander điều phối khôi phục khi có sự cố. Các vai trò này không tự động thay thế nhau.

### 6.3. Nhịp họp

| Nhịp | Nội dung | Người tham gia |
| --- | --- | --- |
| Đầu ngày | Trạng thái close calendar, blocker, capacity và mục tiêu ngày | Close Manager, workstream leads |
| Trước checkpoint | Evidence, variance, owner và thời gian còn lại | Owner liên quan |
| Khi có Critical/High incident | Impact, containment, recovery và decision | Incident/Technical/Business leads |
| Cuối ngày | Kết quả, backlog, risk, forecast và kế hoạch ngày sau | Toàn bộ lead |
| Sau sign-off | Close pack, residual issue và handover BAU | Finance/Service Owner/BAU |

Trong giai đoạn cao điểm có thể cập nhật dashboard thường xuyên hơn, nhưng tránh tổ chức họp không có quyết định hoặc đầu ra rõ ràng.

## 7. Vai trò và trách nhiệm theo workstream

| Vai trò | Trách nhiệm chính |
| --- | --- |
| Close Manager | Lịch close, dependency, command center, escalation và forecast |
| Finance Controller | Control totals, trial balance, journal review và close sign-off |
| GL Accountant | Journal, accrual, allocation, period control và variance |
| AP Lead | Supplier invoice, GR/IR, AP aging và payment status |
| AR Lead | Billing, receipt, cash application, AR aging và collection |
| Treasury/Bank Lead | Bank statement, cash position và bank reconciliation |
| Warehouse/Inventory Lead | Goods movement, stock quantity, valuation và cutoff |
| Fixed Asset Accountant | Acquisition, capitalization, depreciation và disposal |
| Costing Lead | WIP, cost allocation và settlement nếu thuộc scope |
| Integration Lead | Interface, queue, batch, replay và source-to-target control |
| Technical Lead | ERP/database/platform, performance, job và recovery |
| Service Desk/BAU | Ticket, user communication, known issue và handover |
| Scribe | Timeline, decision log, issue register và action tracking |

### 7.1. RACI tham khảo

| Hoạt động | Close Manager | Finance Controller | Process Owner | Technical/Integration | BAU |
| --- | :---: | :---: | :---: | :---: | :---: |
| Close calendar | A/R | C | C | C | I |
| Cut-off confirmation | R | A | R | C | I |
| Subledger reconciliation | C | A | R | C | I |
| Interface recovery | C | C | C | A/R | R |
| Journal approval | I | A | R theo phân hệ | I | I |
| Trial balance review | C | A/R | C | I | I |
| Go/no-go close checkpoint | R | A | R | C | I |
| BAU handover | C | C | C | R | A/R |

RACI phải được điều chỉnh theo quy chế tài chính và phân quyền thực tế. Người thực hiện không tự phê duyệt công việc của mình nếu có yêu cầu maker-checker.

## 8. Điều phối cut-off và giao dịch cuối kỳ

Cut-off xác định giao dịch thuộc kỳ nào. Sai cut-off có thể làm sai doanh thu, chi phí, tồn kho, công nợ và báo cáo.

### 8.1. Những điểm cần chốt

- Ngày/giờ cut-off theo timezone pháp nhân.
- Loại giao dịch được phép sau cut-off.
- Người có quyền mở lại posting period.
- Cách xử lý chứng từ nhận muộn.
- Quy tắc accrual và reversal.
- Cách xử lý giao dịch offline hoặc interface pending.
- Bằng chứng cho mọi ngoại lệ.

### 8.2. Giao dịch muộn

Không tự ý backdate chứng từ để làm số liệu khớp. Cần xác định ngày phát sinh kinh tế, ngày ghi nhận, kỳ kế toán, policy và approval. Nếu cần accrual, thực hiện theo quy trình được duyệt, ghi rõ cơ sở và reversal/settlement sau đó.

### 8.3. Posting period

Chỉ người có quyền mới được mở/đóng kỳ. Mọi lần mở lại cần incident/change hoặc approval record theo policy, ghi người yêu cầu, lý do, phạm vi tài khoản/phân hệ, thời gian hiệu lực và review sau thao tác.

### 8.4. Giao dịch offline/pending/unknown

Giao dịch sau cut-off hoặc phát sinh trong lúc interface lỗi phải có sổ theo dõi riêng. Phân loại committed, pending, rejected hoặc unknown trước retry/replay. Không ghi nhận hai lần và không bỏ giao dịch chỉ vì chưa xuất hiện ở màn hình đích.

## 9. Hypercare theo từng workstream

### 9.1. General Ledger

- Xác nhận posting period và journal workflow.
- Rà soát journal chưa post, parked hoặc rejected.
- Kiểm tra accrual, allocation và reversal.
- Đối chiếu trial balance theo company/currency/account.
- Rà soát suspense/clearing account.
- Kiểm tra journal manual có approval và supporting document.

### 9.2. Accounts Payable

- Rà soát invoice đến hạn, invoice bị block và duplicate.
- Đối chiếu GR/IR theo receipt và invoice.
- Kiểm tra payment proposal, payment status và bank confirmation.
- Đối chiếu AP subledger với AP control account.
- Theo dõi credit memo, debit memo và khoản disputed.

### 9.3. Accounts Receivable

- Xác nhận billing completeness và credit memo.
- Đối chiếu receipt với bank statement.
- Phân bổ cash application đúng customer/invoice.
- Rà soát unapplied cash và short-pay.
- Kiểm tra AR aging, dunning và promise-to-pay.
- Đối chiếu AR subledger với control account.

### 9.4. Inventory/Warehouse

- Hoàn tất goods receipt, goods issue và transfer.
- Kiểm tra queue WMS–ERP và source event ID.
- Đối chiếu quantity theo material, plant, warehouse, lot và UOM.
- Kiểm tra valuation và inventory GL.
- Xác định movement bị pending hoặc unknown.
- Không replay toàn batch khi chưa xác định event đã commit.

### 9.5. Fixed Assets

- Kiểm tra asset acquisition và capitalization.
- Xác nhận asset class, useful life và depreciation key.
- Chạy depreciation theo lịch đã duyệt.
- Đối chiếu gross cost, accumulated depreciation và net book value.
- Đối chiếu subledger tài sản với GL.

### 9.6. Treasury/Bank

- Import statement đầy đủ theo account/date/sequence.
- Match payment và receipt theo reference, amount, date, counterparty.
- Xử lý bank fee, interest, FX và returned payment.
- Quản lý unmatched/suspense với owner.
- Xác nhận cash position và bank reconciliation.

### 9.7. Costing/Manufacturing nếu thuộc phạm vi

- Kiểm tra production confirmation và material consumption.
- Rà WIP, variance và settlement rule.
- Xác nhận cost center/order và allocation.
- Đối chiếu thành phẩm, WIP và GL.
- Chỉ chạy settlement khi dữ liệu đầu vào và kỳ đã sẵn sàng.

## 10. Đối soát liên phân hệ và control totals

### 10.1. Các đối chiếu cốt lõi

| Đối chiếu | Kiểm tra |
| --- | --- |
| AP subledger ↔ AP control account | Tổng công nợ nhà cung cấp và khoản mở |
| AR subledger ↔ AR control account | Tổng công nợ khách hàng và khoản mở |
| GR/IR ↔ receipt/invoice | Hàng đã nhận, hóa đơn đã nhận và khoản chờ |
| Inventory subledger ↔ inventory GL | Quantity, valuation và account |
| Fixed Assets subledger ↔ FA GL | Gross cost, accumulated depreciation, NBV |
| Bank statement ↔ cash book/GL | Tiền vào/ra, fee, value date và balance |
| WMS ↔ ERP | Source event, receipt, issue, transfer và quantity |
| Costing ↔ GL | WIP, variance, settlement và allocation |

### 10.2. Đối chiếu tổng và chi tiết

Tổng có thể khớp trong khi đối tượng bị gán sai. Phải kiểm tra theo business key và thuộc tính nghiệp vụ:

- AP/AR: partner, document, due date, currency và amount.
- Inventory: material, warehouse, lot, UOM, quantity và valuation.
- Fixed Assets: asset ID, gross cost, depreciation và NBV.
- Bank: account, reference, amount, value date và counterparty.
- Interface: source ID, target ID, message state và duplicate.

### 10.3. Không dùng journal plug

Nếu control account lệch, tìm nguyên nhân ở posting, mapping, timing, clearing hoặc interface. Không ghi một journal cân đối tạm chỉ để trial balance khớp mà không có nguồn, owner và approval. Điều chỉnh hợp lệ phải có chứng từ, lý do, người lập, người duyệt và tác động kỳ.

## 11. Theo dõi batch, interface và backlog

### 11.1. Dashboard tích hợp

Theo dõi:

- Job status và thời gian chạy.
- Queue depth và oldest message age.
- Failed/dead-letter count.
- Retry count và duplicate detection.
- Source-to-target record count.
- Tổng quantity/value theo batch.
- Last successful run và next scheduled run.

### 11.2. Replay có kiểm soát

Trước khi replay:

1. Lưu batch/run ID và source event ID.
2. Tra cứu trạng thái đích.
3. Phân loại committed, not committed, pending hoặc unknown.
4. Chỉ replay các event được xác nhận chưa commit.
5. Dùng cơ chế idempotency/deduplication đã kiểm thử.
6. Đối chiếu lại count, quantity và value sau replay.
7. Có process owner ký nếu ảnh hưởng số liệu close.

### 11.3. Batch trễ

Nếu batch nằm trên critical path, cập nhật forecast close, đánh giá khả năng chạy bù và thời gian đối soát. Không bỏ bước validation để bù lịch.

## 12. Mô hình phân loại và xử lý issue trong hypercare

| Loại | Ví dụ | Tuyến xử lý |
| --- | --- | --- |
| Critical incident | Không post được GL diện rộng, dữ liệu tài chính không tin cậy | Incident commander và Finance lead |
| High incident | Một workstream/site bị chặn, ảnh hưởng critical path | Workstream lead và technical lead |
| Defect | Actual khác requirement/acceptance criteria | Functional/defect owner |
| Data issue | Mapping, master hoặc transaction sai | Data owner và process owner |
| Integration issue | Queue, API, bank/WMS interface lỗi | Integration on-call |
| Access issue | Role/approval không đúng | IAM/security và process owner |
| How-to/training | Người dùng chưa biết thao tác | Key user/service desk |
| Enhancement | Yêu cầu thêm báo cáo hoặc chức năng | Change governance |

Một issue có thể tạo nhiều record liên kết. Ví dụ incident được khôi phục bằng workaround; defect được ghi để sửa; Problem Record theo dõi nguyên nhân lặp; Change Record quản lý bản vá.

### 12.1. Severity và ưu tiên

Ưu tiên dựa trên:

- Tác động tới khả năng đóng kỳ.
- Rủi ro sai số liệu, mất/trùng giao dịch.
- Số pháp nhân/site/quy trình bị ảnh hưởng.
- Thời gian còn lại tới checkpoint.
- Có workaround được duyệt hay không.
- Tác động tuân thủ và báo cáo.

Không ưu tiên chỉ theo số lượng người báo lỗi. Một chênh lệch nhỏ nhưng ảnh hưởng tài khoản trọng yếu có thể cần ưu tiên cao hơn nhiều ticket hướng dẫn.

### 12.2. Incident log tối thiểu

Mỗi issue ghi ID, severity, workstream, process impact, owner, opened time, next update, blocker, workaround, evidence, decision và due date.

## 13. Decision gate trong kỳ đóng sổ

### 13.1. Các gate

| Gate | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| G0 – Readiness | Dữ liệu, hệ thống, người và quyền đã sẵn sàng? | Readiness checklist |
| G1 – Cut-off | Giao dịch cuối kỳ đã được chốt và ngoại lệ được ghi nhận? | Cut-off confirmation |
| G2 – Subledger | AP/AR/Inventory/FA/Bank đã hoàn tất? | Workstream sign-off |
| G3 – Reconciliation | Control account và chi tiết đã đối soát? | Reconciliation pack |
| G4 – Adjustments | Accrual, depreciation, allocation và journal đã duyệt? | Journal register |
| G5 – Trial balance | Trial balance và variance review đạt? | TB/variance report |
| G6 – Finance approval | Finance owner chấp nhận số liệu và rủi ro? | Close sign-off |
| G7 – BAU transition | Issue còn lại có owner và BAU nhận? | Handover pack |

### 13.2. Hold/No-Go

Giữ close hoặc escalate khi:

- Có giao dịch trọng yếu ở trạng thái unknown.
- Subledger/control account lệch chưa giải thích.
- Sai mapping, duplicate hoặc thiếu dữ liệu trọng yếu.
- Interface/batch critical chưa hoàn tất.
- Journal điều chỉnh thiếu supporting evidence/approval.
- Finance owner chưa ký.
- Có rủi ro không đáp ứng cut-off hoặc nghĩa vụ báo cáo.

### 13.3. Conditional acceptance

Chỉ chấp nhận ngoại lệ khi policy cho phép, tác động được lượng hóa, có kiểm soát bù, owner và hạn xử lý, người có thẩm quyền chấp nhận và không vi phạm yêu cầu pháp lý/kiểm soát trọng yếu. Không dùng conditional acceptance để bỏ qua chênh lệch chưa hiểu nguyên nhân.

## 14. Truyền thông trong hypercare

### 14.1. Người dùng cuối

Thông báo:

- Lịch close và cut-off.
- Giao dịch nào phải hoàn tất trước mốc.
- Kênh báo lỗi và thông tin cần cung cấp.
- Quy trình offline/ngoại lệ được phép.
- Trạng thái dịch vụ và thời điểm cập nhật.
- Người dùng không tự retry hoặc tạo chứng từ thay thế khi trạng thái chưa rõ.

### 14.2. Lãnh đạo

Báo cáo ngắn theo:

- Close progress so với calendar.
- Critical path và forecast.
- Reconciliation status.
- Critical/High issues và quyết định cần hỗ trợ.
- Rủi ro tài chính/tuân thủ.
- Khả năng hoàn tất và các điều kiện còn thiếu.

### 14.3. Nhịp cập nhật

Đặt thời điểm cập nhật cố định và bổ sung thông báo ngay khi có incident nghiêm trọng hoặc quyết định thay đổi forecast. Mỗi thông báo cần có trạng thái, tác động, owner, next update và hành động người dùng cần thực hiện.

## 15. Tình huống thực hành: interface goods receipt bị trễ trong close

### 15.1. Dữ kiện giả định

Trong kỳ đóng sổ đầu tiên, WMS đã phát sinh **240 goods receipt events** trước cut-off. Báo cáo đối chiếu cho thấy ERP đã ghi nhận **238 events**; còn **2 events** chưa rõ trạng thái. Tổng giá trị của hai event theo chứng từ nguồn là **18 triệu VND**. Một phần log cho thấy acknowledgment từ ERP bị timeout. Nếu gửi lại cả batch, có nguy cơ tạo goods receipt trùng đối với event đã commit.

Các con số trên chỉ dùng cho bài tập. Trong thực tế, người xử lý phải lấy manifest, source event ID, target transaction ID và giá trị đã được owner xác nhận.

### 15.2. Tác động

- Inventory close chưa thể ký vì còn hai event chưa được phân loại.
- GR/IR có thể sai nếu receipt bị thiếu hoặc ghi trùng.
- Inventory valuation và GL có thể bị ảnh hưởng.
- Close critical path có nguy cơ trễ nếu không xử lý trước checkpoint.

### 15.3. Nhiệm vụ

1. Xác định severity và owner điều phối.
2. Chọn containment để tránh replay mù.
3. Tra cứu ERP theo từng source event ID.
4. Phân loại từng event committed/not committed/pending/unknown.
5. Xác định có thể replay event nào và cần approval nào.
6. Đối chiếu WMS–ERP theo receipt, material, warehouse, lot, UOM, quantity và value.
7. Cập nhật GR/IR, Inventory và GL reconciliation.
8. Cập nhật forecast close và thông báo tới Finance Controller.
9. Ghi decision log, evidence register và hướng dẫn cho ca sau.

### 15.4. Gợi ý tự đối chiếu

- Không replay cả batch 240 events.
- Giữ lại run ID, manifest và hai source event ID chưa rõ.
- Nếu một event đã commit nhưng acknowledgment bị mất, không gửi lại event đó.
- Chỉ replay event được xác nhận chưa commit, theo cơ chế idempotency đã kiểm thử.
- Sau replay, xác nhận số event nguồn/đích, quantity và value khớp.
- Warehouse owner xác nhận receipt; AP/Finance kiểm tra ảnh hưởng GR/IR; Finance Controller chấp nhận reconciliation trước khi qua G2/G3.
- Nếu một event vẫn Unknown tại checkpoint, giữ close hoặc xin quyết định theo governance; không tự ghi journal plug.

## 16. Ví dụ dashboard hypercare

Dashboard nên phản ánh trạng thái theo workstream và ảnh hưởng tới close.

| Workstream | Trạng thái | Blocker | Owner | Next checkpoint |
| --- | --- | --- | --- | --- |
| GL | In progress | Chờ subledger sign-off | GL Lead | G3 |
| AP/GRIR | At risk | Hai receipt event chưa phân loại | AP/Integration | Reconciliation |
| AR | On track | Unapplied cash đang xử lý | AR Lead | G2 |
| Inventory | At risk | WMS–ERP event mismatch | Warehouse Lead | G2/G3 |
| Fixed Assets | On track | Depreciation review | FA Lead | G2 |
| Bank | On track | Một unmatched bank line | Treasury | G3 |
| Technical/Batch | In progress | Queue backlog | Technical Lead | 30-minute review |

Trạng thái At risk phải đi kèm tác động, owner, kế hoạch và thời điểm ra quyết định; không chỉ dùng màu sắc.

## 17. Điều kiện kết thúc hypercare

Hypercare không kết thúc chỉ vì tới ngày dự kiến. Cần xác nhận:

- Kỳ đóng sổ được Finance Controller/authority ký theo quy chế.
- Trial balance, subledger và control accounts được đối soát.
- Không còn giao dịch trọng yếu Unknown.
- Interface/batch backlog trong ngưỡng và có owner.
- Incident Critical/High đã được giải quyết hoặc có quyết định/risk acceptance hợp lệ.
- Defect/known issue còn lại có priority, owner, due date và workaround.
- Close runbook và SOP được cập nhật từ kinh nghiệm kỳ đầu.
- BAU có quyền, kỹ năng, lịch trực và vendor escalation.
- Dashboard/KPI và lịch hỗ trợ sau hypercare được bàn giao.
- Process owner xác nhận khả năng vận hành chu kỳ tiếp theo.

### 17.1. Không đặt tiêu chí “zero ticket”

Có thể còn ticket mức thấp hoặc enhancement. Điều kiện là các vấn đề còn lại không làm mất kiểm soát, có owner và được chuyển đúng quy trình. Ticket giảm nhưng người dùng dùng spreadsheet ngoài hệ thống hoặc giao dịch chưa đối soát không phải dấu hiệu hypercare thành công.

## 18. Bàn giao BAU và cải tiến sau close

### 18.1. Handover pack

- Close calendar và actual timeline.
- Workstream sign-off.
- Trial balance và reconciliation pack.
- Incident/defect/known issue register.
- Problem và Change Record liên quan.
- Backlog và action owner/due date.
- Runbook, contact tree và escalation.
- Access/role và lịch trực.
- Monitoring dashboard và alert threshold.
- Lessons learned và đề xuất cải tiến.

### 18.2. Retrospective

Sau close, tổ chức review:

- Công việc nào trễ critical path và vì sao?
- Dữ liệu/mapping nào gây nhiều ngoại lệ?
- Batch/interface nào thiếu monitoring?
- Checkpoint nào phát hiện lỗi quá muộn?
- Người dùng cần đào tạo bổ sung ở bước nào?
- Runbook hoặc phân quyền nào cần cập nhật?
- Thay đổi nào cần đưa vào roadmap thay vì xử lý trong hypercare?

### 18.3. Chuyển vấn đề sang đúng quy trình

Incident đóng sau khi phục hồi có kiểm chứng; Problem theo dõi nguyên nhân nền; Change quản lý sửa đổi; Data governance xử lý chất lượng dữ liệu; Training xử lý năng lực người dùng. Ghi liên kết giữa các record để BAU không mất lịch sử.

## 19. Chỉ số theo dõi hypercare kỳ đóng sổ

| Chỉ số | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Close milestone adherence | Mốc hoàn tất đúng kế hoạch / tổng mốc | Tiến độ close |
| Critical path variance | Actual so với planned | Rủi ro trễ |
| Reconciliation completion | Đối chiếu đạt / tổng đối chiếu bắt buộc | Mức sẵn sàng số liệu |
| Unexplained variance | Số/giá trị chênh lệch chưa giải thích | Rủi ro tài chính |
| Unknown transaction count | Giao dịch chưa rõ trạng thái | Rủi ro mất/trùng |
| Interface backlog age | Tuổi message tồn lâu nhất | Sức khỏe tích hợp |
| Batch success rate | Job thành công / job dự kiến | Ổn định tác vụ nền |
| Incident severity trend | Số incident theo severity và ngày | Xu hướng ổn định |
| Mean time to restore | Thời gian khôi phục | Hiệu quả hỗ trợ |
| Manual adjustment count | Journal/adjustment ngoài luồng chuẩn | Rủi ro kiểm soát |
| Sign-off coverage | Workstream đã ký / tổng workstream | Hoàn tất governance |
| Handover completion | Action có owner và due date / tổng action | Sẵn sàng BAU |

Không dùng một chỉ số riêng lẻ để tuyên bố thành công. Ví dụ close đúng hạn nhưng có nhiều journal plug hoặc giao dịch unknown vẫn là close có rủi ro.

## 20. Sai lầm thường gặp khi tổ chức hypercare

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ hỗ trợ theo ticket | Bỏ lỡ phụ thuộc critical path | Close command center và calendar |
| Chỉ theo dõi tổng trial balance | Bỏ sót sai đối tượng | Đối chiếu theo business key |
| Replay toàn bộ batch | Giao dịch trùng | Tra cứu từng event ID |
| Mở lại kỳ không có approval | Sai cut-off và audit | Period control và decision record |
| Dùng journal plug | Che giấu nguyên nhân chênh lệch | Trace subledger/interface |
| Không có owner cho workstream | Issue bị bỏ sót | RACI và sign-off |
| Họp không có quyết định | Tốn nguồn lực, chậm xử lý | Agenda, decision log và action |
| Đóng hypercare theo ngày cố định | BAU nhận hệ thống chưa sẵn sàng | Exit criteria theo bằng chứng |
| Coi zero ticket là mục tiêu | Ticket bị đóng sớm hoặc né ghi nhận | Đo reconciliation/process outcome |
| Không bàn giao known issue | Ca sau lặp lại điều tra | Handover pack và knowledge article |

## 21. Mẫu issue log, decision log và handover

### 21.1. Issue log

| Field | Nội dung |
| --- | --- |
| Issue ID | Mã duy nhất |
| Workstream/process | Phân hệ và quy trình |
| Severity/priority | Mức độ và thứ tự |
| Business impact | Giao dịch, giá trị, site và close milestone |
| Owner | Người chịu trách nhiệm |
| Status | New, investigating, workaround, resolved, closed |
| Evidence | Log, report, source ID, reconciliation |
| Next action | Hành động cụ thể |
| Due/next update | Hạn và thời điểm cập nhật |

### 21.2. Decision log

| Field | Nội dung |
| --- | --- |
| Decision ID/time | Mã và thời điểm |
| Context | Dữ kiện tại checkpoint |
| Options | Các phương án |
| Decision | Phương án được chọn |
| Rationale/risk | Lý do và rủi ro chấp nhận |
| Approver | Người có thẩm quyền |
| Evidence | Biên bản/workflow/log |
| Review condition | Điều kiện xem xét lại |

### 21.3. Handover cho ca sau

- Trạng thái close hiện tại và checkpoint kế tiếp.
- Workstream đang At risk/Blocked.
- Giao dịch Pending/Unknown và danh sách ID.
- Batch/interface cần theo dõi.
- Thao tác không được retry/replay khi chưa xác minh.
- Journal/adjustment đang chờ duyệt.
- Owner, backup và escalation contact.
- Thời điểm cập nhật tiếp theo.

## 22. Checklist nghiệm thu tổ chức hypercare

- [ ] Close calendar có dependency, owner và deadline.
- [ ] Critical path và buffer được xác định.
- [ ] Readiness gate về data, technology, process và people đạt.
- [ ] Close command center và contact tree hoạt động.
- [ ] RACI có người chịu trách nhiệm và người có quyền quyết định.
- [ ] Cut-off, posting period và giao dịch muộn có quy trình.
- [ ] AP, AR, Inventory, FA, Bank, GL và Costing có checklist.
- [ ] Interface/batch dashboard theo dõi source-to-target.
- [ ] Giao dịch committed/pending/unknown được phân loại.
- [ ] Reconciliation có control totals và đối chiếu theo khóa.
- [ ] Journal adjustment có supporting evidence và approval.
- [ ] Severity/triage và escalation gắn với close impact.
- [ ] Decision log và issue log được cập nhật.
- [ ] Finance sign-off và workstream sign-off đầy đủ.
- [ ] Residual issues có owner, due date và workaround.
- [ ] BAU nhận runbook, quyền, lịch trực và vendor escalation.
- [ ] Lessons learned và action cải tiến được ghi nhận.
- [ ] Exit criteria được xác nhận bằng bằng chứng.

**Nguyên tắc cần nhớ:** hypercare cho kỳ đóng sổ đầu tiên phải được điều hành theo close calendar, critical path và bằng chứng liên phân hệ. Mọi giao dịch phải có trạng thái rõ, mọi chênh lệch có owner, mọi điều chỉnh có phê duyệt và Finance phải ký số liệu trước khi đóng kỳ. Chỉ kết thúc hypercare khi BAU có thể tiếp nhận các vấn đề còn lại và vận hành chu kỳ tiếp theo với kiểm soát đầy đủ.
