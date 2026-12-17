# Đóng kỳ đầu tiên và đối chiếu số dư liên phân hệ

## 1. Mục tiêu và bối cảnh triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, chu kỳ vận hành đầu tiên sau go-live là lần đầu doanh nghiệp thực hiện đầy đủ việc ghi nhận giao dịch thật, khóa dữ liệu theo kỳ, đối chiếu các phân hệ và lập báo cáo trên hệ thống mới. Đây là mốc kiểm chứng quan trọng: cấu hình, dữ liệu chuyển đổi, quy trình liên phòng ban, quyền truy cập và kiểm soát tài chính có hoạt động cùng nhau như thiết kế hay không.

Đóng kỳ đầu tiên thường có rủi ro cao hơn các kỳ sau vì người dùng còn làm quen, số dư đầu kỳ vừa được chuyển đổi, một số giao dịch có thể được xử lý song song giữa hệ thống cũ và mới, và đội dự án vẫn đang ở giai đoạn Hypercare. Chênh lệch có thể xuất phát từ cut-off, mapping, posting rule, giao dịch chưa hoàn tất, interface chậm, bút toán thủ công hoặc đối chiếu sai cấp độ.

Bài này hướng dẫn cách:

- Lập lịch và điều phối lần đóng kỳ đầu tiên.
- Xác nhận dữ liệu đầu vào, giao dịch cut-off và điều kiện khóa kỳ.
- Đối chiếu AP, AR, tồn kho, tài sản, ngân hàng, payroll và sổ cái.
- Phân biệt số dư subledger, tài khoản kiểm soát và số liệu báo cáo.
- Điều tra chênh lệch theo chứng từ, đối tượng, tài khoản và thời điểm.
- Xử lý giao dịch muộn, interface đang treo và bút toán điều chỉnh.
- Lưu bằng chứng, ký xác nhận liên phòng ban và cải thiện chu kỳ tiếp theo.

Kết quả cần đạt là một bộ hồ sơ đóng kỳ có số liệu nhất quán, chênh lệch được giải thích và xử lý đúng thẩm quyền, các tài khoản kiểm soát được đối chiếu, báo cáo được phê duyệt và kỳ được khóa theo quy trình.

## 2. Đóng kỳ đầu tiên khác gì đóng kỳ thông thường?

Trong kỳ đầu sau go-live, ngoài các công việc month-end thông thường, dự án còn phải xác nhận:

- Số dư đầu kỳ từ hệ thống cũ đã được chuyển đúng và không bị nhập trùng.
- Giao dịch ngoại tuyến hoặc giao dịch phát sinh trong cutover đã được nhập đúng kỳ.
- Giao dịch ở hệ thống cũ và ERP mới có ranh giới cut-off rõ.
- Interface, batch và job nền đã xử lý hết hoặc có danh sách ngoại lệ.
- Người dùng đã dùng đúng quy trình, role và organizational scope.
- Các tài khoản clearing, suspense và migration clearing có số dư được giải thích.
- Báo cáo đầu kỳ/đầu tháng và báo cáo cuối kỳ có thể đối chiếu.
- Known issue trong Hypercare không làm sai số liệu hoặc kiểm soát.

Không nên coi “đã chạy được báo cáo Trial Balance” là bằng chứng kỳ đầu đã đóng đúng. Trial Balance cân chỉ chứng minh tổng Nợ bằng tổng Có; nó không chứng minh khoản phải thu thuộc đúng khách hàng, hàng tồn ở đúng kho, tài sản gắn đúng mã hoặc giao dịch đã được ghi đúng kỳ.

## 3. Phạm vi và nguyên tắc đóng kỳ

### 3.1. Phạm vi cần chốt

Trước khi bắt đầu, xác định:

- Pháp nhân/company code và ledger.
- Kỳ kế toán, ngày bắt đầu/kết thúc và timezone.
- Module và subledger trong phạm vi.
- Kho, nhà máy, đơn vị kinh doanh và cost center.
- Tiền tệ giao dịch và tiền tệ báo cáo.
- Loại giao dịch thuộc kỳ và quy tắc cut-off.
- Báo cáo, tài khoản kiểm soát và người ký xác nhận.
- Hệ thống ngoài và interface có tác động đến số liệu.

Nếu nhiều pháp nhân đóng kỳ khác nhau, lập lịch riêng và xác định quan hệ intercompany/consolidation.

### 3.2. Nguyên tắc kiểm soát

1. **Đúng kỳ:** giao dịch được ghi nhận theo ngày nghiệp vụ và chính sách cut-off.
2. **Đúng đối tượng:** chứng từ, khách hàng, nhà cung cấp, kho, tài sản và tài khoản được gán đúng.
3. **Đủ và không trùng:** mọi giao dịch thuộc kỳ được ghi nhận một lần; giao dịch trùng được ngăn chặn.
4. **Đối chiếu từ chi tiết lên tổng hợp:** subledger, control account và GL phải khớp.
5. **Tách người lập và người kiểm tra:** bút toán và đối chiếu trọng yếu có review độc lập.
6. **Không điều chỉnh để làm đẹp số:** mọi journal có căn cứ, owner, approval và audit trail.
7. **Không khóa khi còn giao dịch trọng yếu chưa rõ trạng thái:** Unknown/Pending reconciliation phải có quyết định.

## 4. Vai trò và trách nhiệm đóng kỳ

| Vai trò | Trách nhiệm |
|---|---|
| Finance/Chief Accountant | Điều phối lịch đóng kỳ, xác nhận Trial Balance, bút toán và báo cáo. |
| AP Owner | Đối chiếu nhà cung cấp, hóa đơn, khoản phải trả và GR/IR. |
| AR Owner | Đối chiếu khách hàng, hóa đơn, thu tiền, tuổi nợ và khoản chưa phân bổ. |
| Inventory/Warehouse Owner | Xác nhận số lượng, giá trị, movement và tồn kho. |
| Fixed Asset Accountant | Đối chiếu nguyên giá, tăng/giảm, khấu hao và giá trị còn lại. |
| Treasury/Bank Owner | Đối chiếu sổ ngân hàng, sao kê và giao dịch đang chuyển. |
| Payroll/HR Owner | Xác nhận bảng lương, nghĩa vụ phải trả và bút toán payroll. |
| Cost/Production Owner | Xác nhận WIP, variance, giá thành và phân bổ nếu có. |
| Data Owner | Xác nhận master data, mapping và số dư chuyển đổi. |
| Integration/IT Operations | Xác nhận interface, batch, queue, job và log. |
| Internal Control/Controller | Review kiểm soát, journal, reconciliation và exception. |
| Project/Cutover Lead | Điều phối dependency, lịch, issue và hỗ trợ Hypercare. |

Mỗi reconciliation cần một người lập, một người review và một owner chịu trách nhiệm cuối cùng. Người tạo journal không nên là người duy nhất tự xác nhận journal đó.

## 5. Lập lịch đóng kỳ đầu tiên

### 5.1. Các giai đoạn

| Giai đoạn | Công việc | Đầu ra |
|---|---|---|
| Pre-close | Kiểm tra master, giao dịch mở, interface, lịch batch và cut-off. | Readiness checklist, danh sách ngoại lệ. |
| Transaction cut-off | Dừng/giới hạn giao dịch theo lịch; xử lý giao dịch phát sinh cuối kỳ. | Cut-off log, danh sách giao dịch muộn. |
| Subledger close | Hoàn tất AP, AR, Inventory, FA, Payroll và các phân hệ liên quan. | Subledger reports và reconciliation. |
| GL close | Journal, accrual, depreciation, FX, allocation và review tài khoản. | Trial Balance và journal register. |
| Reconciliation | Đối chiếu subledger-to-GL, bank, intercompany và tài khoản clearing. | Reconciliation pack, exception register. |
| Review/sign-off | Finance và các owner xác nhận số liệu, xử lý chênh lệch. | Close sign-off. |
| Period lock/reporting | Khóa kỳ, phát hành báo cáo và lưu hồ sơ. | Period lock evidence, financial reports. |

### 5.2. Lịch đóng kỳ

Lập lịch theo giờ, người thực hiện, dependency và thời gian dự phòng. Ví dụ:

- Ngày cuối kỳ, trước giờ cut-off: xác nhận đơn hàng, nhận/xuất hàng và hóa đơn còn mở.
- Sau cut-off: hoàn tất interface và batch thuộc kỳ.
- Ngày làm việc đầu tiên: đối chiếu AP/AR, tồn kho, tài sản và ngân hàng.
- Tiếp theo: journal, accrual, depreciation, FX và Trial Balance.
- Trước khi khóa: xử lý exception, review độc lập và ký xác nhận.

Đây là thứ tự tham khảo; một số job phụ thuộc vào dữ liệu từ phân hệ khác nên phải lập dependency thực tế.

### 5.3. Close calendar và escalation

Mỗi task có:

- Task ID, mô tả và kỳ áp dụng.
- Người lập, reviewer và người phê duyệt.
- Thời điểm bắt đầu/hạn hoàn tất.
- Task tiền đề và task tiếp theo.
- Báo cáo hoặc bằng chứng cần lưu.
- Trạng thái, blocker và phương án escalation.

Task quá hạn ảnh hưởng tới task downstream phải được báo ngay, không chờ đến cuộc họp cuối ngày.

## 6. Điều kiện sẵn sàng trước khi đóng kỳ

### 6.1. Dữ liệu và cấu hình

- Company code, ledger, fiscal calendar và posting period đúng.
- Chart of accounts và account determination đã được xác nhận.
- Customer/vendor/material/asset master hợp lệ.
- Mapping subledger-to-GL và organizational assignment đúng.
- Tax code, currency, exchange rate và payment term sẵn sàng.
- Cost center, profit center, plant, warehouse và valuation area đúng.

### 6.2. Giao dịch và tích hợp

- Giao dịch thuộc kỳ đã được nhập hoặc có danh sách pending.
- Queue/interface không còn giao dịch trọng yếu ở trạng thái Unknown.
- Batch/job hoàn tất hoặc có bằng chứng và owner xử lý.
- Giao dịch gửi lại không tạo duplicate.
- Giao dịch ngoại tuyến có sổ theo dõi và người chịu trách nhiệm nhập.
- Chứng từ bị từ chối có nguyên nhân và quyết định xử lý.

### 6.3. Quyền và kiểm soát

- Người lập journal và người duyệt có role phù hợp.
- Posting period được mở/đóng đúng policy.
- Approval workflow và SoD được kiểm tra.
- Quyền điều chỉnh master và mapping được kiểm soát.
- Audit log và change history có thể truy xuất.

Không bắt đầu close chính thức nếu chưa xác định được giao dịch nào đã commit ở đích nhưng nguồn chưa nhận phản hồi.

## 7. Cut-off và completeness giao dịch

### 7.1. Xác định ranh giới kỳ

Cut-off phải quy định theo loại nghiệp vụ:

- Hàng đã giao/đã nhận nhưng chưa hóa đơn.
- Hóa đơn đã nhận nhưng chưa ghi nhận.
- Đơn hàng đã tạo nhưng chưa giao.
- Hàng đang vận chuyển hoặc đang ở bên thứ ba.
- Dịch vụ đã nhận nhưng chưa có hóa đơn.
- Payroll/expense phát sinh cuối kỳ.
- Giao dịch ngân hàng đang chuyển hoặc chưa lên sao kê.

Ngày chứng từ, ngày hạch toán và ngày thực tế có thể khác nhau. Chính sách kế toán và quy trình phê duyệt quyết định ngày ghi nhận.

### 7.2. Completeness check

Đối chiếu:

- Số giao dịch ở hệ thống nguồn với số message đã nhận.
- Số message đã xử lý với số chứng từ được tạo.
- Số chứng từ nguồn với số chứng từ đích.
- Danh sách chứng từ bị reject, retry, duplicate và pending.
- Giao dịch offline với chứng từ đã nhập vào ERP.

### 7.3. Giao dịch muộn

Nếu phát hiện giao dịch thuộc kỳ sau khi cut-off:

1. Xác định ngày nghiệp vụ và kỳ đúng.
2. Kiểm tra kỳ còn mở hay đã khóa.
3. Xác định ảnh hưởng tới báo cáo và đối chiếu.
4. Xin phê duyệt theo chính sách late posting.
5. Ghi nhận journal/transaction và lý do.
6. Chạy lại reconciliation liên quan.

Không tự đổi ngày chứng từ để tránh quy trình phê duyệt hoặc để làm cho số liệu cân.

## 8. Đối chiếu Accounts Receivable (AR)

### 8.1. Nội dung cần kiểm tra

- Tổng open item theo customer/business partner.
- AR control account trên GL.
- Hóa đơn, credit note, debit note và khoản thu.
- Khoản thu chưa phân bổ (unapplied cash).
- Tuổi nợ và ngày đến hạn.
- Customer reconciliation account và currency.
- Giao dịch liên công ty nếu có.

### 8.2. Công thức đối chiếu

\[
AR_{\text{open items}}=\sum \text{invoice}-\sum \text{credit}-\sum \text{receipt allocated}
\]

Sau khi xử lý các khoản điều chỉnh hợp lệ:

\[
AR_{\text{subledger}}=AR_{\text{GL control}}
\]

So sánh theo từng customer, company code, currency và reconciliation account; tổng số dư bằng nhau chưa đủ nếu từng đối tượng bị gán sai.

### 8.3. Các ngoại lệ thường gặp

- Hóa đơn thiếu hoặc trùng.
- Thu tiền đã vào bank nhưng chưa phân bổ.
- Credit note ghi sai khách hàng.
- Giao dịch sai kỳ hoặc sai currency.
- Mapping customer sang sai BP.
- Interface trả ACK nhưng chứng từ chưa commit.

## 9. Đối chiếu Accounts Payable (AP)

### 9.1. Nội dung cần kiểm tra

- Open item theo supplier/business partner.
- AP control account trên GL.
- Invoice, credit note, payment và payment clearing.
- GR/IR hoặc goods received not invoiced.
- Hóa đơn đang block hoặc chờ duyệt.
- Khoản ứng trước nhà cung cấp.
- Due date, payment term và currency.

### 9.2. Công thức

\[
AP_{\text{open items}}=\sum \text{invoice}-\sum \text{payment allocated}-\sum \text{credit}
\]

Đối chiếu tổng và chi tiết supplier với AP control account. GR/IR cần được xem riêng theo PO/receipt/invoice; không tự bù trừ vào AP nếu thiết kế tài khoản và quy trình không cho phép.

### 9.3. Ngoại lệ

- Receipt đã ghi nhận nhưng invoice chưa đến.
- Invoice đến trước receipt.
- Payment đã gửi ngân hàng nhưng chưa clearing.
- Vendor master hoặc bank detail sai.
- Hóa đơn duplicate hoặc bị block.
- Sai account determination hoặc tax code.

## 10. Đối chiếu Inventory và giá vốn

### 10.1. Số lượng và giá trị

Đối chiếu theo plant, storage location, warehouse, material, batch/serial và valuation area:

- Số lượng đầu kỳ.
- Nhập, xuất, chuyển kho, điều chỉnh và kiểm kê.
- Số lượng cuối kỳ.
- Giá trị theo phương pháp định giá đã cấu hình.
- Inventory valuation report với GL inventory account.

### 10.2. Công thức số lượng

\[
Q_{\text{ending}}=Q_{\text{opening}}+Q_{\text{receipt}}-Q_{\text{issue}}\pm Q_{\text{adjustment}}
\]

Giá trị tồn kho phụ thuộc valuation method, giá chuẩn/giá bình quân, landed cost và các bút toán điều chỉnh hợp lệ. Không lấy số lượng nhân một đơn giá bất kỳ nếu hệ thống đang dùng phương pháp định giá khác.

### 10.3. Đối chiếu liên phân hệ

- GR/IR giữa MM và FI.
- Goods issue với COGS hoặc production consumption.
- WIP và variance với CO/PP nếu có sản xuất.
- Stock in transit giữa các kho/pháp nhân.
- Inventory count difference và journal phê duyệt.
- Negative stock hoặc stock status không hợp lệ.

### 10.4. Kiểm tra cut-off

Kiểm tra chứng từ nhận/xuất gần giờ đóng kỳ, hàng đang vận chuyển, hàng ký gửi và hàng đã nhận thực tế nhưng chưa post. Không để cùng một lô hàng được ghi nhận vừa ở hệ thống cũ vừa ở ERP mới.

## 11. Đối chiếu Fixed Assets (FA)

### 11.1. Roll-forward tài sản

Đối chiếu:

- Nguyên giá đầu kỳ.
- Tăng tài sản, chuyển CIP sang tài sản sử dụng.
- Điều chuyển, thanh lý và giảm tài sản.
- Khấu hao trong kỳ.
- Hao mòn lũy kế cuối kỳ.
- Giá trị còn lại.

\[
FA_{\text{net}}=FA_{\text{gross}}-Accumulated\ Depreciation
\]

### 11.2. Các kiểm tra

- Asset register với GL asset cost và accumulated depreciation.
- Asset class, useful life, depreciation key và start date.
- Khấu hao đã chạy đúng kỳ và đúng ngày bắt đầu.
- Tài sản tăng/giảm có chứng từ và approval.
- CIP không bị khấu hao khi chưa đủ điều kiện theo policy.
- Tài sản đã thanh lý không còn tiếp tục khấu hao.

Không cộng giá trị còn lại như một số dư tài sản bổ sung nếu GL đã có nguyên giá và hao mòn lũy kế. Đây là lỗi đếm trùng thường gặp khi chuyển đổi số dư.

## 12. Đối chiếu ngân hàng, tiền và giao dịch thanh toán

### 12.1. Bank reconciliation

Đối chiếu số dư sổ cái với sao kê:

- Số dư đầu kỳ.
- Tiền vào/ra đã ghi nhận.
- Bank charge, interest và FX.
- Outstanding payment/receipt.
- Giao dịch chưa rõ tham chiếu.
- Số dư cuối kỳ theo sao kê và theo sổ.

Chênh lệch do timing cần có danh sách, ngày phát sinh, người phụ trách và thời gian dự kiến clearing. Chênh lệch không giải thích được không được coi là timing difference.

### 12.2. Payment run

- Kiểm tra payment proposal, payment file và approval.
- Đối chiếu số tiền, beneficiary, currency và bank account.
- Xác nhận trạng thái ngân hàng và payment clearing.
- Ngăn gửi lại lệnh chi đã được ngân hàng chấp nhận.
- Đối chiếu payment với AP open item.

## 13. Payroll, thuế và các khoản phải trả liên quan

Tùy phạm vi ERP, đối chiếu:

- Tổng gross pay, net pay và các khoản khấu trừ.
- Lương phải trả, bảo hiểm, thuế và khoản phải nộp.
- Tạm ứng, hoàn ứng và khoản khấu trừ.
- Payroll journal với HR/payroll register và GL.
- Giao dịch trả lương với bank statement.
- Phân bổ chi phí theo cost center/pháp nhân.

Bảo đảm dữ liệu nhân sự nhạy cảm chỉ được truy cập bởi role phù hợp. Tổng số tiền có thể cân nhưng vẫn sai nếu nhân viên, cost center hoặc kỳ phân bổ bị gán nhầm.

## 14. Ngoại tệ, intercompany, accrual và các bút toán cuối kỳ

### 14.1. Ngoại tệ

- Xác nhận tỷ giá và loại tỷ giá áp dụng.
- Đối chiếu số dư theo transaction currency và local/reporting currency.
- Chạy revaluation theo policy.
- Kiểm tra realized/unrealized FX và tài khoản chênh lệch tỷ giá.
- Lưu tỷ giá, ngày hiệu lực và báo cáo revaluation.

### 14.2. Intercompany

- Đối chiếu hai bên theo partner company, currency và document reference.
- Xác nhận giao dịch ghi nhận cùng kỳ hoặc có giải thích timing.
- Kiểm tra markup, transfer price, tax và clearing.
- Xử lý chênh lệch trước consolidation.

### 14.3. Accrual và provision

- Chi phí đã phát sinh nhưng chưa có invoice.
- Doanh thu đã thực hiện nhưng chưa xuất hóa đơn.
- Chi phí trả trước và phân bổ.
- Accrual, reversal date và người phê duyệt.
- Provision theo policy và căn cứ nghiệp vụ.

Mỗi journal cần có nguồn tính, kỳ, tài khoản, cost object, người lập, reviewer và approval. Journal đảo kỳ sau phải liên kết với journal gốc để tránh ghi nhận hai lần.

## 15. Đối chiếu Subledger với General Ledger

### 15.1. Nguyên tắc control account

Subledger chứa chi tiết theo khách hàng, nhà cung cấp, tài sản, vật tư hoặc đối tượng nghiệp vụ. GL control account phản ánh tổng hợp. Cần đối chiếu:

- Tổng subledger theo đúng kỳ, ledger, company code và currency.
- Tài khoản control tương ứng trên GL.
- Các tài khoản clearing, suspense và migration clearing.
- Bút toán manual trực tiếp vào control account nếu policy có cho phép.
- Mapping và account determination của từng phân hệ.

### 15.2. Bảng đối chiếu

| Phân hệ | Chi tiết subledger/report | GL account cần đối chiếu |
|---|---|---|
| AR | Customer open item/aging | AR reconciliation account |
| AP | Supplier open item/aging | AP reconciliation account |
| Inventory | Stock valuation theo vật tư/kho | Inventory account |
| FA | Asset cost và accumulated depreciation | Asset cost/accumulated depreciation accounts |
| Bank | Bank book/subaccount | Bank GL account |
| Payroll | Payroll register/liability | Payroll payable, tax/benefit payable, expense |
| GR/IR | Receipt/invoice clearing theo PO | GR/IR clearing account |

### 15.3. Điều tra chênh lệch

Khi không khớp:

1. Xác nhận cùng kỳ, company code, ledger, currency và thời điểm trích xuất.
2. So tổng trước, sau đó drill-down theo tài khoản và đối tượng.
3. Tìm chứng từ thiếu, trùng, sai kỳ hoặc sai mapping.
4. Kiểm tra manual journal vào control account.
5. Kiểm tra interface, batch và job chưa hoàn tất.
6. Xác định nguyên nhân gốc và owner.
7. Điều chỉnh qua quy trình được duyệt, không sửa trực tiếp số tổng.
8. Chạy lại report và lưu bằng chứng trước/sau.

Không dùng journal cân đối tạm để che một lỗi subledger. Nếu cần journal điều chỉnh, phải xử lý đúng đối tượng hoặc tài khoản theo policy và bảo đảm subledger/GL vẫn có thể đối chiếu.

## 16. Ví dụ thực hành: bộ số dư cuối kỳ minh họa

**Các số liệu sau là ví dụ minh họa**, tính bằng triệu VND, không phải dữ liệu của một doanh nghiệp cụ thể. Giả định một company code, một ledger, không có thuế/ngoại tệ trong ví dụ và tất cả giao dịch thuộc cùng kỳ đã được cut-off.

### 16.1. Số dư chi tiết các phân hệ

| Phân hệ | Chi tiết | Giá trị |
|---|---|---:|
| AR | BP-A: khoản phải thu quá hạn | 80 |
| AR | BP-B: khoản phải thu chưa đến hạn | 50 |
| AP | BP-C: khoản phải trả | 70 |
| Inventory | 100 chiếc × 0,6 triệu/chiếc | 60 |
| FA | Nguyên giá tài sản | 120 |
| FA | Hao mòn lũy kế | (35) |
| Bank | Số dư tài khoản NH-01 | 70 |

### 16.2. Đối chiếu subledger-to-GL

| Nội dung | Subledger/báo cáo chi tiết | GL control | Chênh lệch |
|---|---:|---:|---:|
| AR | 80 + 50 = 130 | 130 | 0 |
| AP | 70 | 70 | 0 |
| Inventory | 100 × 0,6 = 60 | 60 | 0 |
| FA nguyên giá | 120 | 120 | 0 |
| FA hao mòn lũy kế | 35 | 35 | 0 |
| Bank | 70 | 70 | 0 |

Giá trị còn lại của FA là 120 − 35 = 85. Không cộng 85 thêm lần nữa vào GL; số dư GL đã thể hiện nguyên giá 120 và hao mòn lũy kế 35.

### 16.3. Trial Balance trước khi kết chuyển kết quả

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Bank NH-01 | 70 |  |
| AR control | 130 |  |
| Inventory | 60 |  |
| FA gross cost | 120 |  |
| Accumulated depreciation |  | 35 |
| AP control |  | 70 |
| Equity đầu kỳ |  | 250 |
| Revenue |  | 100 |
| COGS | 50 |  |
| Operating expense | 20 |  |
| Depreciation expense | 5 |  |
| **Tổng** | **455** | **455** |

Kết quả kỳ: doanh thu 100 − COGS 50 − chi phí hoạt động 20 − khấu hao 5 = lợi nhuận 25.

Sau khi kết chuyển kết quả kỳ theo quy trình kế toán, vốn chủ sở hữu minh họa tăng từ 250 lên 275; các tài khoản doanh thu/chi phí được đóng theo policy. Bảng cân đối sau kết chuyển:

| Khoản mục | Giá trị |
|---|---:|
| Bank | 70 |
| AR | 130 |
| Inventory | 60 |
| FA net (120 − 35) | 85 |
| **Tổng tài sản** | **345** |
| AP | 70 |
| Equity sau kết chuyển | 275 |
| **Tổng nợ phải trả và vốn chủ** | **345** |

Ví dụ cho thấy Trial Balance cân và từng subledger khớp control account là hai kiểm tra cần thực hiện song song. Không dùng tổng cân để bỏ qua đối chiếu theo BP-A/BP-B, kho hoặc tài sản.

## 17. Xử lý chênh lệch và giao dịch chưa hoàn tất

### 17.1. Phân loại chênh lệch

- Timing difference có bằng chứng.
- Missing transaction.
- Duplicate transaction.
- Wrong master/mapping.
- Wrong period/cut-off.
- Wrong account determination.
- Currency/valuation difference.
- Interface/queue pending.
- Manual journal không đúng đối tượng.
- Report/filter/extraction mismatch.

### 17.2. Exception register

| Trường | Nội dung |
|---|---|
| Exception ID | Mã duy nhất. |
| Period/entity | Kỳ và pháp nhân. |
| Module/account/object | Phân hệ, tài khoản và đối tượng. |
| Expected/actual | Số đúng và số thực tế. |
| Difference | Chênh lệch và đơn vị tiền/số lượng. |
| Root cause | Nguyên nhân đã xác minh hoặc giả thuyết. |
| Risk/impact | Ảnh hưởng báo cáo, thanh toán, kho hoặc kiểm soát. |
| Owner/due date | Người xử lý và hạn hoàn tất. |
| Action | Sửa dữ liệu, journal, retry, reversal hoặc chấp nhận timing. |
| Approval/evidence | Người duyệt và bằng chứng sau xử lý. |

### 17.3. Giao dịch đang treo

Không đóng kỳ khi còn giao dịch trọng yếu ở trạng thái Unknown mà có thể đã commit ở hệ thống đích. Tra cứu theo business key, xác minh chứng từ, xử lý retry/replay có idempotency và đối soát hai phía trước khi chốt.

Nếu giao dịch hợp lệ nhưng phụ thuộc lịch xử lý sau kỳ, phải ghi rõ chính sách cut-off, tài khoản tạm/clearing và người phê duyệt. Không tự chuyển giao dịch sang kỳ sau để làm giảm backlog.

## 18. Khóa kỳ, phát hành báo cáo và lưu hồ sơ

### 18.1. Điều kiện trước khi khóa

- Subledger và GL control account khớp hoặc exception được phê duyệt đúng policy.
- Trial Balance cân.
- Các journal đã được review/approve.
- Bank reconciliation và intercompany reconciliation hoàn tất.
- Tồn kho, FA, payroll và tax được xác nhận.
- Không còn giao dịch critical/unknown chưa có quyết định.
- Báo cáo quản trị và báo cáo tài chính đã được review.
- Người có thẩm quyền ký close sign-off.

### 18.2. Khóa kỳ

Thực hiện khóa posting period theo lịch và quyền được cấp. Kiểm tra:

- Người dùng không thể post ngoài kỳ theo policy.
- Quyền mở lại kỳ bị giới hạn.
- Mọi ngoại lệ mở lại kỳ cần approval và audit trail.
- Batch/job sau close chạy theo lịch.
- Báo cáo sau khóa có cùng baseline và tham số đã ký.

### 18.3. Hồ sơ đóng kỳ

Lưu tối thiểu:

- Close calendar và task completion.
- Cut-off log và danh sách giao dịch muộn.
- Subledger reports và GL Trial Balance.
- Reconciliation theo phân hệ/tài khoản/đối tượng.
- Journal register và approval.
- Bank statement/reconciliation.
- Inventory valuation/count và FA roll-forward.
- Interface/queue status và danh sách pending.
- Exception register, root cause và bằng chứng xử lý.
- Close sign-off và period lock evidence.

## 19. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra Trial Balance cân. | Sai đối tượng hoặc sai phân hệ không được phát hiện. | Đối chiếu chi tiết subledger-to-GL. |
| Đóng kỳ trước khi interface hoàn tất. | Thiếu/trùng giao dịch hoặc sai cut-off. | Kiểm tra queue, business key và trạng thái đích. |
| Cộng giá trị FA net thêm vào GL. | Đếm trùng tài sản. | Đối chiếu nguyên giá và hao mòn riêng. |
| Bù chênh lệch AR/AP bằng journal tổng. | Che sai mapping và sai đối tượng. | Điều tra theo BP, chứng từ và reconciliation account. |
| Coi timing difference là chênh lệch không cần theo dõi. | Giao dịch treo kéo dài và không có owner. | Có exception, deadline và bằng chứng clearing. |
| Không kiểm tra GR/IR. | Hóa đơn/nhận hàng lệch kỳ và sai công nợ. | Đối chiếu theo PO, receipt và invoice. |
| Dùng journal không có approval. | Mất kiểm soát và audit trail. | Maker-checker và approval theo thẩm quyền. |
| Không xác nhận quyền sau go-live. | Người sai quyền có thể post hoặc duyệt. | Kiểm tra role, scope và SoD trước khóa. |
| Không lưu baseline report. | Không thể tái lập số liệu đã ký. | Lưu report, tham số, timestamp và version. |

## 20. Checklist đóng kỳ đầu tiên

### Sẵn sàng và cut-off

- [ ] Kỳ, pháp nhân, ledger, currency và timezone đã xác nhận.
- [ ] Close calendar, owner, reviewer và deadline đã thống nhất.
- [ ] Giao dịch cut-off, offline và late posting có danh sách.
- [ ] Interface, batch, queue và job trọng yếu đã xác minh.

### Đối chiếu phân hệ

- [ ] AR open item/aging khớp AR control account theo khách hàng.
- [ ] AP open item khớp AP control account theo nhà cung cấp.
- [ ] Inventory quantity/valuation khớp GL theo kho/vật tư.
- [ ] FA gross, accumulated depreciation và net book value khớp.
- [ ] Bank book khớp sao kê sau khi giải thích timing item.
- [ ] Payroll, tax, GR/IR, intercompany và FX được xử lý theo phạm vi.
- [ ] Các tài khoản clearing/suspense có số dư được giải thích.

### GL và phê duyệt

- [ ] Journal/accrual/depreciation/FX được review và phê duyệt.
- [ ] Trial Balance cân và các báo cáo dùng cùng baseline.
- [ ] Chênh lệch có root cause, owner, deadline và evidence.
- [ ] Không còn giao dịch critical/unknown chưa có quyết định.
- [ ] Finance, process owner và các đơn vị liên quan ký xác nhận.

### Khóa kỳ và bàn giao

- [ ] Posting period được khóa đúng quyền và lịch.
- [ ] Reopen control và audit trail đã kiểm tra.
- [ ] Close pack, report, log và reconciliation được lưu.
- [ ] Known issue và action cho chu kỳ sau có owner.
- [ ] Bài học từ kỳ đầu được đưa vào close calendar tiếp theo.

**Kết quả cần đạt:** đóng kỳ đầu tiên phải chứng minh giao dịch được ghi đúng kỳ, đúng đối tượng và đầy đủ; từng subledger khớp tài khoản kiểm soát; Trial Balance cân; các chênh lệch được giải thích, phê duyệt và lưu bằng chứng. Chỉ sau khi Finance và các process owner xác nhận, giao dịch trọng yếu không còn trạng thái chưa rõ và kiểm soát khóa kỳ hoạt động đúng, doanh nghiệp mới nên phát hành báo cáo và chuyển sang chu kỳ đóng kỳ thường xuyên.
