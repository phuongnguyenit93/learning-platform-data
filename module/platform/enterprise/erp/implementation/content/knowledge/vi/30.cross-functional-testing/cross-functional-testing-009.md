# Đóng kỳ và lập báo cáo từ dữ liệu phát sinh xuyên phân hệ

## 1. Vì sao phải kiểm thử đóng kỳ xuyên phân hệ?

Trong ERP, một báo cáo tài chính hoặc báo cáo quản trị thường được hình thành từ nhiều quy trình. Doanh thu bắt đầu từ đơn bán, giao hàng và hóa đơn; giá vốn phụ thuộc xuất kho và định giá tồn; công nợ phải thu phụ thuộc hóa đơn và thu tiền; công nợ phải trả phụ thuộc nhận hàng, hóa đơn nhà cung cấp và thanh toán; tài sản cố định tạo chi phí khấu hao; bảng lương có thể tạo chi phí và khoản phải trả; cuối cùng các bút toán được tổng hợp vào sổ cái để lập báo cáo.

Vì vậy, kiểm thử riêng từng màn hình hoặc từng phân hệ chưa đủ để chứng minh ERP có thể đóng kỳ. Một đơn hàng có thể được tạo đúng nhưng chưa ghi nhận doanh thu; hàng đã giao nhưng chưa xuất hóa đơn; hàng đã nhận nhưng hóa đơn nhà cung cấp chưa đến; sổ phụ có thể lệch tài khoản kiểm soát; hoặc báo cáo có thể lấy sai ngày nghiệp vụ. Các lỗi này thường chỉ lộ ra khi đối chiếu toàn bộ chuỗi nghiệp vụ và lập báo cáo cuối kỳ.

Trong dịch vụ **ERP_IMPLEMENTATION**, kiểm thử đóng kỳ xuyên phân hệ xác nhận dữ liệu từ các phòng ban được ghi nhận đầy đủ, đúng kỳ, đúng tài khoản và đúng chiều quản trị. Bài này hướng dẫn thiết kế kịch bản từ giao dịch nguồn đến sổ cái, chạy các bước pre-close và period close, đối soát báo cáo, xử lý ngoại lệ và bàn giao bằng chứng nghiệm thu.

### Kết quả học tập

Sau bài này, người học có thể:

1. Mô tả quan hệ giữa Order-to-Cash, Procure-to-Pay, Inventory, Fixed Assets, Payroll và General Ledger.
2. Thiết kế lịch đóng kỳ và xác định thứ tự phụ thuộc giữa các phân hệ.
3. Kiểm tra cut-off, giao dịch chưa ghi sổ, giao dịch đến muộn và số dư treo.
4. Đối chiếu sổ phụ với sổ cái và kiểm tra bảng cân đối thử.
5. Lập và kiểm tra báo cáo kết quả kinh doanh, bảng cân đối kế toán, lưu chuyển tiền tệ và báo cáo quản trị.
6. Xác định nguồn, công thức, ngày chốt và chiều phân tích của chỉ tiêu báo cáo.
7. Xây dựng bộ test liên phòng ban, bằng chứng, tiêu chí Go/No-Go và quy trình mở lại kỳ có kiểm soát.

## 2. Phạm vi đóng kỳ và các phân hệ tham gia

Đóng kỳ là chuỗi hoạt động xác nhận giao dịch của một kỳ đã được ghi nhận, phân loại, định giá, đối soát và phê duyệt theo chính sách doanh nghiệp. Đóng kỳ không chỉ là bấm nút khóa kỳ kế toán.

### 2.1. Các luồng nghiệp vụ chính

| Luồng/phân hệ | Dữ liệu phát sinh | Tác động tới báo cáo |
| --- | --- | --- |
| Order-to-Cash (O2C) | Đơn bán, giao hàng, hóa đơn, khoản thu | Doanh thu, giá vốn, AR, tiền |
| Procure-to-Pay (P2P) | Yêu cầu mua, PO, nhận hàng, hóa đơn, thanh toán | Tồn kho/chi phí, AP, tiền, GR/IR |
| Inventory/Warehouse | Nhập, xuất, chuyển kho, kiểm kê, định giá | Tồn kho, giá vốn, chênh lệch kiểm kê |
| Production/Manufacturing | Lệnh sản xuất, tiêu hao, thành phẩm, WIP | WIP, thành phẩm, variance và giá vốn |
| Fixed Assets | Tăng tài sản, điều chuyển, khấu hao, thanh lý | Nguyên giá, hao mòn, chi phí khấu hao |
| Payroll/HR | Bảng lương, phân bổ chi phí, khoản phải trả | Chi phí nhân sự, phải trả người lao động |
| Treasury/Banking | Thu, chi, sao kê, phí ngân hàng | Tiền, clearing, chênh lệch ngân hàng |
| Tax | Thuế đầu vào, đầu ra, điều chỉnh | Thuế phải nộp/được khấu trừ, báo cáo thuế |
| General Ledger (GL) | Journal, accrual, allocation, revaluation | Trial balance và báo cáo tài chính |
| Reporting/BI | Dataset, semantic model, dashboard | Báo cáo tài chính và quản trị |

Không phải dự án nào cũng triển khai toàn bộ phân hệ. Phạm vi kiểm thử phải bám theo solution scope, quy trình To-Be và các giao diện thực tế của doanh nghiệp.

### 2.2. Luồng dữ liệu tổng quát

~~~mermaid
flowchart TD
    A["Sales: Order - Delivery - Invoice - Receipt"] --> G["Subledger and GL"]
    B["Procurement: PO - Receipt - Supplier Invoice - Payment"] --> G
    C["Inventory: Movements - Count - Valuation"] --> G
    D["Production: Consumption - WIP - Finished Goods"] --> G
    E["Fixed Assets: Acquisition - Depreciation - Disposal"] --> G
    F["Payroll: Payroll Run - Cost Allocation - Payable"] --> G
    H["Bank and Tax"] --> G
    G --> I["Pre-close reconciliation"]
    I --> J["Period close"]
    J --> K["Financial and management reports"]
~~~

Điểm cần kiểm thử là sự nhất quán từ chứng từ nguồn đến sổ phụ, sổ cái và báo cáo cuối. Một giao dịch không được tính hai lần chỉ vì xuất hiện ở nhiều phân hệ.

## 3. Khái niệm kỳ, cut-off và trạng thái kỳ

### 3.1. Các mốc thời gian cần phân biệt

- **Document date:** ngày trên chứng từ.
- **Posting date:** ngày hạch toán vào sổ.
- **Transaction/event date:** thời điểm nghiệp vụ thực sự xảy ra.
- **Due date:** ngày đến hạn thanh toán.
- **Effective date:** ngày hiệu lực của thuộc tính hoặc thay đổi.
- **Created/updated time:** thời điểm bản ghi được tạo hoặc sửa trên hệ thống.
- **Reporting cut-off:** mốc dữ liệu được chấp nhận cho báo cáo kỳ.

Các ngày này có thể khác nhau. Ví dụ hàng được nhận ngày cuối tháng, hóa đơn nhà cung cấp đến đầu tháng sau. Nếu hàng đã được nhận và quyền sở hữu/rủi ro đã chuyển theo chính sách kế toán, doanh nghiệp có thể cần ghi nhận hàng nhận chưa có hóa đơn hoặc GR/IR. Không được dùng ngày nhận hóa đơn làm mặc định cho mọi giao dịch.

### 3.2. Trạng thái kỳ

| Trạng thái | Ý nghĩa | Kiểm soát |
| --- | --- | --- |
| Open | Cho phép ghi nhận giao dịch trong kỳ | Theo dõi posting và quyền |
| Closing in progress | Đang thực hiện pre-close và đối soát | Theo dõi task, owner và exception |
| Soft closed | Hạn chế hoặc tạm dừng một số loại posting | Chỉ cho phép điều chỉnh theo quyền |
| Closed | Kỳ đã được xác nhận và khóa theo chính sách | Chặn posting thông thường |
| Reopened | Mở lại có phê duyệt để xử lý điều chỉnh | Ghi lý do, người duyệt và thời hạn |

Tên trạng thái và cơ chế cụ thể phụ thuộc ERP. Cần kiểm thử cả việc hệ thống cho phép và từ chối posting ở từng trạng thái.

### 3.3. Cut-off

Cut-off xác định giao dịch nào thuộc kỳ. Cần thống nhất:

- Mốc ngày/giờ và timezone.
- Quy tắc theo posting date hay event date cho từng báo cáo.
- Cách xử lý giao dịch tạo trước cut-off nhưng ghi sổ sau cut-off.
- Cách xử lý chứng từ backdate.
- Giao dịch đang xử lý dở hoặc chờ phê duyệt.
- Giao dịch phát sinh trong thời gian freeze.
- Cơ chế ghi nhận adjustment và restatement.

Không mặc định mọi phân hệ dùng cùng một ngày làm căn cứ. Ngày ghi nhận doanh thu, ngày tính tuổi nợ và ngày định giá tồn có thể khác nhau theo chính sách.

## 4. Chuỗi nghiệp vụ Order-to-Cash

### 4.1. Các bước và tác động

| Bước | Chứng từ/trạng thái | Kiểm tra liên phòng ban |
| --- | --- | --- |
| Nhận đơn | Sales order | Khách hàng, giá, thuế, điều khoản và tín dụng |
| Duyệt đơn | Approved order | Hạn mức và quyền duyệt |
| Giao hàng | Delivery/picking | Kho, vị trí, lô, số lượng |
| Xuất kho | Goods issue | Giảm tồn và ghi nhận giá vốn theo cấu hình |
| Lập hóa đơn | Customer invoice | Doanh thu, thuế đầu ra và AR |
| Thu tiền | Incoming payment | Bank/cash, clearing và phân bổ hóa đơn |
| Đối soát | AR subledger to GL | Số dư khách hàng và tài khoản kiểm soát |

### 4.2. Các tình huống đóng kỳ

- Đơn đã tạo nhưng chưa giao: không tự ghi doanh thu nếu chưa đủ điều kiện ghi nhận.
- Hàng đã xuất kho nhưng chưa lập hóa đơn: kiểm tra giao hàng chưa lập hóa đơn và cách ghi nhận theo chính sách.
- Hóa đơn đã lập nhưng chưa thu tiền: giữ AR open item và due date.
- Thu tiền chưa phân bổ: giữ khoản thu chưa phân bổ, không tự tất toán hóa đơn.
- Hàng trả lại hoặc credit note phát sinh sau hóa đơn: kiểm tra kỳ và quan hệ chứng từ gốc.
- Giao hàng một phần: giữ số lượng đã giao và số lượng còn mở.

### 4.3. Báo cáo liên quan

- Doanh thu theo invoice/posting date đã được định nghĩa.
- Doanh thu theo khách hàng, sản phẩm, vùng và kênh.
- AR aging và khoản quá hạn.
- Hàng đã giao chưa lập hóa đơn.
- Giá vốn và biên lợi nhuận gộp.
- Tỷ lệ giao đủ/đúng hạn nếu thuộc phạm vi báo cáo.

## 5. Chuỗi nghiệp vụ Procure-to-Pay

### 5.1. Các bước và tác động

| Bước | Chứng từ/trạng thái | Kiểm tra liên phòng ban |
| --- | --- | --- |
| Yêu cầu mua | Purchase requisition | Nhu cầu, ngân sách và phê duyệt |
| Đặt hàng | Purchase order | Vendor, giá, UOM, điều khoản |
| Nhận hàng | Goods receipt | Kho, số lượng, chất lượng và ngày nhận |
| Nhận hóa đơn | Supplier invoice | Đối chiếu PO–GR–Invoice, thuế và AP |
| Thanh toán | Payment instruction | Hạn thanh toán, beneficiary và duyệt |
| Đối soát ngân hàng | Bank statement | Bank reference, clearing và AP |

### 5.2. Các tình huống đóng kỳ

- PO đã phát hành nhưng chưa nhận: thường là cam kết mua, không đồng nghĩa đã ghi nhận AP.
- Hàng đã nhận nhưng chưa có hóa đơn: kiểm tra GR/IR hoặc accrual theo cấu hình.
- Hóa đơn đã nhận nhưng hàng chưa nhận: kiểm tra loại dịch vụ, hàng đang đi đường và chính sách ghi nhận.
- Hóa đơn bị hold hoặc chênh lệch: giữ trạng thái và không tự đưa vào lịch thanh toán.
- Thanh toán đang đi hoặc mất phản hồi: phân biệt payment in transit với khoản đã ghi nợ ngân hàng.
- Credit note hoặc trả hàng: đối chiếu với hóa đơn và phiếu nhận gốc.

### 5.3. Báo cáo liên quan

- AP aging và AP overdue.
- PO còn mở và cam kết mua.
- Hàng nhận chưa có hóa đơn (GR/IR).
- Hóa đơn chưa thanh toán/đang hold.
- Chi phí mua theo nhà cung cấp, nhóm hàng và pháp nhân.
- Đối soát AP subledger với GL control account.

## 6. Tồn kho, định giá và sản xuất

### 6.1. Tồn kho

Đóng kỳ kho cần xác nhận:

- Tất cả phiếu nhập/xuất/chuyển kho thuộc kỳ đã được ghi sổ.
- Hàng đang vận chuyển và hàng gửi gia công được phân loại đúng.
- Hàng QC Hold, Blocked, Damaged và Available không bị gộp sai.
- Lô/serial, UOM và conversion factor hợp lệ.
- Kết quả kiểm kê đã được duyệt và posting điều chỉnh đúng kỳ.
- Không có negative inventory hoặc số dư bất thường chưa giải thích.
- Giá trị tồn khớp với phương pháp định giá và GL inventory account.

### 6.2. Định giá tồn kho

Tùy phương pháp được cấu hình, giá trị tồn có thể phụ thuộc moving average, FIFO, standard cost hoặc phương pháp khác. Test phải dùng đúng phương pháp dự án chọn. Không lấy ví dụ giá vốn cố định trong bài này để thay cho policy của doanh nghiệp.

Kiểm tra:

- Quantity × unit cost và rounding.
- Giá trị nhập, xuất, điều chỉnh.
- Variance giữa giá chuẩn và giá thực tế.
- Chi phí landed cost nếu thuộc phạm vi.
- Currency và tỷ giá.
- Giá trị WIP/thành phẩm nếu có sản xuất.

### 6.3. Sản xuất

Nếu triển khai Manufacturing, cần kiểm tra:

- Lệnh sản xuất được mở/đóng đúng kỳ.
- Xuất nguyên vật liệu theo BOM và thực tế.
- Ghi nhận thành phẩm và sản phẩm dở dang.
- Phân bổ labor/overhead.
- Variance định mức, phế phẩm và tái chế.
- WIP cuối kỳ và bút toán kết chuyển.

Không kết chuyển toàn bộ WIP thành giá vốn nếu lệnh chưa hoàn tất hoặc chính sách yêu cầu giữ sản phẩm dở dang.

## 7. Tài sản cố định và khấu hao

Đóng kỳ tài sản cần xác nhận tăng/giảm tài sản, điều chuyển, khấu hao và đối soát sổ tài sản với GL.

### 7.1. Các bước kiểm tra

1. Tài sản tăng trong kỳ có hồ sơ và ngày đưa vào sử dụng đúng.
2. Tài sản thanh lý/điều chuyển có phê duyệt và ngày hiệu lực.
3. Chạy khấu hao theo lịch và kỳ được phép.
4. Kiểm tra nguyên giá, hao mòn lũy kế và giá trị còn lại.
5. Đối chiếu tài khoản nguyên giá/hao mòn/chi phí khấu hao với GL.
6. Kiểm tra tài sản tạm dừng sử dụng hoặc đã hết khấu hao theo policy.

### 7.2. Công thức kiểm tra

\[
\text{Net Book Value} = \text{Gross Cost} - \text{Accumulated Depreciation}
\]

Giá trị còn lại không phải một khoản cộng thêm vào nguyên giá. Nếu tài sản có nguyên giá 60 triệu và hao mòn lũy kế 15 triệu, giá trị còn lại là 45 triệu.

## 8. Payroll, chi phí và bút toán dồn tích

Payroll có thể được xử lý ở hệ thống nhân sự riêng rồi tích hợp sang ERP Finance. Kiểm thử cần xác định:

- Kỳ công, ngày chốt bảng lương và posting date.
- Tổng lương, phụ cấp, khấu trừ và khoản phải trả.
- Phân bổ theo cost center/profit center/pháp nhân.
- Các khoản bảo hiểm, thuế và nghĩa vụ liên quan theo cấu hình.
- Đối soát tổng bảng lương với journal gửi sang GL.
- Quyền xem dữ liệu cá nhân và lương.

### 8.1. Accrual và prepayment

Cuối kỳ có thể cần ghi nhận chi phí đã phát sinh nhưng chưa nhận hóa đơn, doanh thu đã thực hiện nhưng chưa lập hóa đơn, chi phí trả trước phân bổ nhiều kỳ hoặc chi phí lương phải trả.

Mỗi bút toán dồn tích cần:

- Căn cứ nghiệp vụ và phương pháp ước tính.
- Kỳ ghi nhận và ngày đảo (nếu auto-reversal).
- Tài khoản, cost center và pháp nhân.
- Người lập, người duyệt.
- Quy tắc so sánh với hóa đơn/chứng từ thực tế ở kỳ sau.

Không tạo accrual trùng khi hóa đơn đã được ghi sổ. Cần kiểm tra mối liên hệ giữa accrual và invoice ở kỳ kế tiếp.

## 9. Sổ cái, bảng cân đối thử và đối soát sổ phụ

### 9.1. Trial balance

Trial balance tổng hợp số dư và phát sinh Nợ/Có theo tài khoản, pháp nhân, kỳ và currency. Điều kiện tổng Nợ bằng tổng Có là cần thiết nhưng chưa đủ chứng minh dữ liệu đúng.

Một giao dịch có thể hạch toán nhầm tài khoản hoặc nhầm pháp nhân mà trial balance vẫn cân. Vì vậy phải kết hợp đối soát theo chiều nghiệp vụ.

### 9.2. Các đối soát bắt buộc

| Sổ phụ/nguồn | Đối chiếu với GL | Kiểm tra bổ sung |
| --- | --- | --- |
| AR | AR control account | Customer, invoice, due date, currency |
| AP | AP control account | Vendor, invoice, payment block |
| Inventory | Inventory valuation account | SKU, kho, lô, trạng thái |
| Fixed Assets | Asset cost/accumulated depreciation | Asset ID, useful life, depreciation |
| Bank | Bank/clearing accounts | Bank statement, transaction reference |
| Payroll | Payroll payable/expense accounts | Employee group, cost center, total payroll |
| Tax | Tax payable/receivable accounts | Tax code, period, taxable base |
| GR/IR | GR/IR clearing account | PO, GR, invoice và tuổi khoản treo |

### 9.3. Kiểm tra tài khoản treo

Các tài khoản clearing, GR/IR, payment in transit, unapplied cash và suspense phải có danh sách chi tiết, tuổi khoản, owner và kế hoạch xử lý. Không xóa số dư treo bằng journal tổng để làm trial balance sạch nếu chưa xác định nguyên nhân.

## 10. Các bước đóng kỳ và phụ thuộc

Thứ tự thực tế phụ thuộc ERP và chính sách doanh nghiệp, nhưng cần có lịch và dependency được thống nhất.

### 10.1. Chuỗi công việc tham khảo

1. Chốt lịch, cut-off, phạm vi và người phụ trách.
2. Hoàn tất giao dịch bán hàng, mua hàng, kho, sản xuất, payroll và tài sản thuộc kỳ.
3. Xử lý interface, batch và chứng từ lỗi/chờ phê duyệt.
4. Hoàn tất kiểm kê, định giá tồn và tính giá thành nếu có.
5. Ghi nhận hóa đơn, khoản thu/chi và các giao dịch ngân hàng.
6. Ghi accrual, prepayment, allocation và reclassification.
7. Chạy khấu hao, revaluation và các tác vụ cuối kỳ theo policy.
8. Đối soát các sổ phụ với GL.
9. Kiểm tra trial balance và phân tích biến động.
10. Lập báo cáo tài chính, thuế và quản trị.
11. Owner rà soát, phê duyệt và khóa kỳ.
12. Lưu snapshot, báo cáo, log và bằng chứng nghiệm thu.

### 10.2. Sơ đồ đóng kỳ

~~~mermaid
flowchart TD
    A["Cut-off and close calendar"] --> B["Complete subledger transactions"]
    B --> C["Resolve interfaces and pending documents"]
    C --> D["Inventory count and valuation"]
    D --> E["Accruals, prepayments, depreciation, allocations"]
    E --> F["Subledger-to-GL reconciliation"]
    F --> G["Trial balance and variance review"]
    G --> H{"All critical exceptions resolved?"}
    H -- "No" --> I["Assign owner, correct and rerun controls"]
    I --> F
    H -- "Yes" --> J["Prepare financial and management reports"]
    J --> K["Business and Finance sign-off"]
    K --> L["Close period and archive evidence"]
~~~

### 10.3. Dependency matrix

| Công việc | Phụ thuộc chính | Điều kiện hoàn tất |
| --- | --- | --- |
| Inventory valuation | Goods movements, count, cost data | Không còn movement lỗi trọng yếu |
| COGS close | Delivery/issue, valuation | Giá vốn và tồn khớp |
| AP close | GR, invoice, payment, accrual | GR/IR và AP được đối soát |
| AR close | Invoice, receipt, credit note | AR aging và control account khớp |
| Fixed asset close | Acquisition/disposal, master, depreciation run | Sổ tài sản khớp GL |
| Payroll posting | Payroll approval, allocation | Tổng journal khớp bảng lương |
| GL close | Subledger, accrual, allocation, FX | Trial balance được rà soát |
| Reporting | GL và dataset được chứng nhận | Report snapshot và sign-off hoàn tất |

Không chạy báo cáo cuối cùng trước khi các nguồn dữ liệu liên quan đạt trạng thái hoàn tất hoặc có ngoại lệ được phê duyệt.

## 11. Thiết kế báo cáo cuối kỳ

Một báo cáo phải có mục đích, phạm vi, ngày chốt, nguồn và định nghĩa rõ ràng. Cùng một nhãn báo cáo có thể cho kết quả khác nhau nếu dùng ngày hoặc grain khác nhau.

### 11.1. Báo cáo tài chính

- Trial balance.
- Profit and Loss (P&L).
- Balance Sheet.
- Cash Flow Statement.
- General Ledger detail.
- AR/AP subledger reconciliation.
- Inventory valuation.
- Fixed asset register and depreciation.
- Tax reports theo phạm vi dự án.

### 11.2. Báo cáo quản trị

- Doanh thu và biên lợi nhuận theo sản phẩm/khách hàng/vùng.
- Tồn kho và vòng quay tồn.
- PO, GR/IR và AP aging.
- AR aging, DSO và khoản quá hạn.
- Chi phí theo cost center/profit center.
- OTD và fulfillment nếu có dữ liệu logistics.
- Variance ngân sách/thực tế.

### 11.3. Report contract

Mỗi báo cáo/chỉ tiêu cần ghi:

- Report ID/Metric ID và owner.
- Mục đích và người dùng.
- Công thức, grain, dimensions và filters.
- Source of record và data lineage.
- Posting date/event date/reporting cut-off.
- Currency, exchange rate và rounding.
- Refresh schedule và trạng thái dữ liệu.
- Security, row-level/column-level access.
- Version, effective date và certification status.

### 11.4. Tính tái lập

Để có thể giải thích báo cáo đã phát hành, cần lưu:

- Kỳ và thời điểm snapshot.
- Phiên bản công thức/semantic model.
- Mapping và exchange rate version.
- Filter, tham số và phạm vi pháp nhân.
- Thời điểm refresh và trạng thái nguồn.
- Người chạy, người duyệt và file/report reference.

Không chỉ lưu ảnh chụp dashboard nếu cần tái tính và điều tra số liệu.

## 12. Kiểm soát cut-off và giao dịch chưa hoàn tất

Cut-off là nguồn sai lệch phổ biến khi đóng kỳ xuyên phân hệ.

### 12.1. Danh sách giao dịch cần rà soát

- Hàng đã giao nhưng chưa lập hóa đơn.
- Hàng đã nhận nhưng chưa có hóa đơn nhà cung cấp.
- Hóa đơn đã nhập nhưng chưa ghi sổ.
- Phiếu thu/chi đang chờ ngân hàng xác nhận.
- Giao dịch kho đang nằm trong queue/interface.
- Lệnh sản xuất còn WIP.
- Tài sản tăng/giảm chưa được ghi nhận.
- Payroll đã chốt nhưng journal chưa sang GL.
- Journal đang chờ duyệt hoặc bị park.
- Credit note/return chưa liên kết chứng từ gốc.

### 12.2. Ma trận cut-off

| Tình huống | Câu hỏi | Bằng chứng cần có |
| --- | --- | --- |
| Giao hàng cuối kỳ, hóa đơn đầu kỳ sau | Điều kiện ghi nhận doanh thu đã đạt chưa? | Delivery, proof of delivery, policy |
| Nhận hàng cuối kỳ, invoice đầu kỳ sau | Có nghĩa vụ ghi nhận hàng/GRIR không? | GR, PO, ownership terms |
| Thanh toán đang đi | Tiền đã ghi nợ ngân hàng chưa? | Payment status, bank statement |
| Thu tiền chưa phân bổ | Có thể tất toán khoản nào? | Bank reference, remittance advice |
| Journal tạo trước cut-off nhưng duyệt sau | Posting date và approval có hợp lệ không? | Workflow log, period control |
| Event đến muộn | Có thuộc kỳ cũ và cần adjustment không? | Event time, commit time, late-arrival policy |

### 12.3. Backdating

Nếu hệ thống cho phép ghi chứng từ với posting date lùi về kỳ đã đóng, phải có quyền, lý do, approval và audit log. Kiểm thử cần xác nhận người dùng thông thường bị chặn khi kỳ đã đóng và người có quyền đặc biệt phải đi qua workflow được kiểm soát.

## 13. Đối chiếu báo cáo và phân tích biến động

### 13.1. Đối chiếu tổng và chi tiết

Mỗi báo cáo cần kiểm tra:

- Tổng Nợ/Có và số dư theo tài khoản.
- Số dư sổ phụ theo đối tác.
- Giá trị tồn theo SKU/kho/trạng thái.
- Chi phí theo cost center.
- Doanh thu theo hóa đơn và pháp nhân.
- Tiền gửi với sao kê.
- Thuế đầu vào/đầu ra theo tax code.

Tổng toàn doanh nghiệp khớp chưa đủ; cần drill-down theo các chiều có ý nghĩa nghiệp vụ.

### 13.2. Phân tích biến động

So sánh kỳ hiện tại với:

- Kỳ trước.
- Cùng kỳ năm trước.
- Budget/forecast.
- Baseline hoặc snapshot đã phê duyệt.

Ngưỡng cảnh báo cần theo materiality và đặc thù chỉ tiêu. Một biến động lớn không tự động là lỗi; cần giải thích bằng giao dịch, mùa vụ, chính sách hoặc thay đổi phạm vi.

### 13.3. Reconciliation variance

Quy ước trong bài:

\[
\text{Variance} = \text{Target/Report} - \text{Source/Expected}
\]

Mọi báo cáo đối soát cần nêu rõ dấu, đơn vị, currency và tolerance. Không dùng tolerance để che sai khóa, sai pháp nhân hoặc sai trạng thái nghiệp vụ.

## 14. Bộ dữ liệu thực hành xuyên phân hệ

Phần thực hành sau dùng một doanh nghiệp giả định, một pháp nhân, một kỳ tháng, currency VND và mô hình tồn kho perpetual. Mục tiêu là kiểm tra mối liên hệ giữa O2C, P2P, Inventory, Fixed Assets, Payroll, Tax và GL. Các giả định đơn giản hóa được ghi rõ để người học có thể tự tính; khi áp dụng vào dự án thật phải thay bằng policy và cấu hình đã phê duyệt.

### 14.1. Giả định

- Số liệu tính bằng triệu VND, trừ khi ghi rõ.
- Thuế GTGT minh họa 10%; giả định đầu vào đủ điều kiện khấu trừ.
- Không có chiết khấu, trả hàng, phí ngân hàng, chênh lệch tỷ giá hoặc variance giá.
- Đơn giá tồn kho được cố định 5 triệu VND/đơn vị cho ví dụ này.
- Doanh nghiệp dùng phương pháp ghi nhận tồn kho perpetual.
- Hóa đơn bán hàng ghi nhận doanh thu và thuế đầu ra khi đủ điều kiện theo policy giả định.
- Các số dư mở đầu đã được phê duyệt và không có AR/AP mở đầu.
- Không phát sinh thuế thu nhập doanh nghiệp trong ví dụ đơn giản này.

### 14.2. Số dư đầu kỳ

| Tài khoản | Nợ (triệu VND) | Có (triệu VND) |
| --- | ---: | ---: |
| Tiền gửi ngân hàng | 100 |  |
| Tồn kho | 100 |  |
| Nguyên giá TSCĐ | 60 |  |
| Hao mòn lũy kế |  | 12 |
| Vốn đầu kỳ |  | 248 |
| **Tổng** | **260** | **260** |

Tồn kho đầu kỳ gồm 20 đơn vị, đơn giá 5 triệu VND, tổng giá trị 100 triệu. TSCĐ có nguyên giá 60 triệu và hao mòn lũy kế 12 triệu.

### 14.3. Giao dịch trong kỳ

| ID | Phân hệ | Giao dịch | Số lượng/giá trị |
| --- | --- | --- | --- |
| PUR-01 | Procurement | Đặt mua 10 đơn vị | 10 × 5 = 50 triệu trước thuế |
| GR-01 | Warehouse | Nhận đủ 10 đơn vị | 10 đơn vị, trị giá 50 triệu |
| AP-01 | AP/Tax | Nhận hóa đơn nhà cung cấp | 50 + VAT 5 = 55 triệu |
| PAY-01 | Treasury/AP | Thanh toán một phần nhà cung cấp | 30 triệu |
| SO-01 | Sales | Bán 8 đơn vị | 8 × 10 = 80 triệu trước thuế |
| GI-01 | Warehouse | Xuất kho giao khách | 8 đơn vị |
| AR-01 | AR/Tax | Lập hóa đơn khách hàng | 80 + VAT 8 = 88 triệu |
| REC-01 | Treasury/AR | Thu một phần tiền khách | 50 triệu |
| PAYROLL-01 | Payroll/GL | Ghi nhận chi phí lương phải trả | 12 triệu |
| DEP-01 | Fixed Assets/GL | Khấu hao trong kỳ | 3 triệu |

### 14.4. Quan hệ nghiệp vụ cần kiểm tra

- PUR-01 → GR-01 → AP-01 → PAY-01.
- SO-01 → GI-01 → AR-01 → REC-01.
- GR-01 và GI-01 tác động tới tồn kho; GI-01 tạo giá vốn.
- AP-01 và AR-01 tạo thuế đầu vào/đầu ra.
- PAYROLL-01 và DEP-01 tạo chi phí trong P&L.
- Tất cả bút toán cuối cùng phải phản ánh đúng trong GL và báo cáo.

## 15. Tự tính kết quả tồn kho, công nợ và tài sản

### 15.1. Tồn kho cuối kỳ

Số lượng:

\[
20 + 10 - 8 = 22\ \text{đơn vị}
\]

Giá trị:

\[
100 + 50 - 40 = 110\ \text{triệu VND}
\]

Trong giả định đơn giá cố định 5 triệu, giá trị xuất kho là:

\[
8 \times 5 = 40\ \text{triệu VND}
\]

### 15.2. Phải thu cuối kỳ

\[
88 - 50 = 38\ \text{triệu VND}
\]

AR-01 còn mở 38 triệu. Báo cáo aging cần dùng due date của hóa đơn và ngày chốt; ví dụ này không cung cấp ngày đến hạn nên không tự phân loại quá hạn.

### 15.3. Phải trả cuối kỳ

\[
55 - 30 = 25\ \text{triệu VND}
\]

AP-01 còn mở 25 triệu. Cần giữ vendor, invoice, currency, due date và trạng thái; ngày đến hạn không được tự suy ra trong ví dụ.

### 15.4. Tài sản cố định

Hao mòn lũy kế cuối kỳ:

\[
12 + 3 = 15\ \text{triệu VND}
\]

Giá trị còn lại:

\[
60 - 15 = 45\ \text{triệu VND}
\]

Không ghi thêm 45 triệu vào nguyên giá; đây là giá trị còn lại để trình bày và đối soát.

## 16. Tự lập bút toán và bảng cân đối thử cuối kỳ

### 16.1. Bút toán minh họa

| ID | Nợ | Có | Số tiền (triệu VND) |
| --- | --- | --- | ---: |
| GR-01 | Inventory | GR/IR | 50 |
| AP-01 | GR/IR 50; Input VAT 5 | AP | 55 |
| PAY-01 | AP | Bank | 30 |
| GI-01 | COGS | Inventory | 40 |
| AR-01 | AR | Revenue 80; Output VAT 8 | 88 |
| REC-01 | Bank | AR | 50 |
| PAYROLL-01 | Payroll Expense | Payroll Payable | 12 |
| DEP-01 | Depreciation Expense | Accumulated Depreciation | 3 |

GR/IR được tất toán khi AP-01 khớp đầy đủ với GR-01 trong ví dụ. Nếu số lượng hoặc giá trị hóa đơn khác phiếu nhận, phần chênh lệch phải đi theo quy trình variance/exception, không tự xóa.

### 16.2. Số dư cuối kỳ theo tài khoản

| Tài khoản | Nợ cuối kỳ | Có cuối kỳ |
| --- | ---: | ---: |
| Bank | 120 |  |
| AR | 38 |  |
| Inventory | 110 |  |
| Fixed Asset Cost | 60 |  |
| Input VAT | 5 |  |
| COGS | 40 |  |
| Payroll Expense | 12 |  |
| Depreciation Expense | 3 |  |
| Accumulated Depreciation |  | 15 |
| AP |  | 25 |
| Payroll Payable |  | 12 |
| Output VAT |  | 8 |
| Revenue |  | 80 |
| Opening Equity |  | 248 |
| **Tổng** | **388** | **388** |

### 16.3. Kiểm tra bảng cân đối thử

\[
\text{Total Debit} = 120 + 38 + 110 + 60 + 5 + 40 + 12 + 3 = 388
\]

\[
\text{Total Credit} = 15 + 25 + 12 + 8 + 80 + 248 = 388
\]

Tổng Nợ bằng tổng Có là 388 triệu VND. Đây là kiểm tra cân bằng sổ cái, nhưng vẫn cần kiểm tra từng sổ phụ và chiều nghiệp vụ.

## 17. Lập báo cáo kết quả kinh doanh, bảng cân đối và lưu chuyển tiền tệ

### 17.1. Profit and Loss

| Chỉ tiêu | Số tiền (triệu VND) |
| --- | ---: |
| Revenue | 80 |
| COGS | (40) |
| **Gross Profit** | **40** |
| Payroll Expense | (12) |
| Depreciation Expense | (3) |
| **Operating Profit trong ví dụ** | **25** |

Thuế GTGT đầu vào/đầu ra không được đưa vào doanh thu hoặc chi phí trong ví dụ giả định này. P&L chỉ có các khoản được nêu; không suy diễn rằng doanh nghiệp thực tế không có chi phí khác.

### 17.2. Balance Sheet

| Tài sản | Số tiền (triệu VND) |
| --- | ---: |
| Bank | 120 |
| AR | 38 |
| Inventory | 110 |
| Input VAT | 5 |
| Fixed assets net: 60 − 15 | 45 |
| **Tổng tài sản** | **318** |

| Nợ phải trả và vốn | Số tiền (triệu VND) |
| --- | ---: |
| AP | 25 |
| Payroll Payable | 12 |
| Output VAT | 8 |
| Opening Equity | 248 |
| Current period profit | 25 |
| **Tổng nợ phải trả và vốn** | **318** |

Phương trình cân đối:

\[
318 = 25 + 12 + 8 + 248 + 25
\]

Trong ví dụ, input VAT và output VAT được trình bày riêng. Việc bù trừ hoặc trình bày thuế trên báo cáo thực tế phải theo policy và cấu hình được phê duyệt.

### 17.3. Cash Flow – phương pháp gián tiếp

Lợi nhuận kỳ là 25 triệu; khấu hao 3 triệu là chi phí phi tiền mặt. Biến động vốn lưu động và thuế ròng:

| Khoản điều chỉnh | Tác động tiền (triệu VND) |
| --- | ---: |
| Profit | +25 |
| Add back depreciation | +3 |
| Increase AR: 38 | −38 |
| Increase inventory: 10 | −10 |
| Increase AP: 25 | +25 |
| Increase payroll payable: 12 | +12 |
| Net VAT payable: 8 − 5 | +3 |
| **Net operating cash movement** | **+20** |

Tiền cuối kỳ:

\[
100 + 20 = 120\ \text{triệu VND}
\]

Kết quả khớp số dư Bank cuối kỳ trong bảng cân đối. Đây là ví dụ rút gọn; báo cáo lưu chuyển tiền tệ thực tế phải tuân theo cách phân loại dòng tiền, chính sách và dữ liệu đầy đủ của doanh nghiệp.

## 18. Bộ kịch bản kiểm thử liên phòng ban

Các test case nên bao phủ cả luồng bình thường, ngoại lệ, cut-off và kết quả báo cáo.

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| CFT-01 | Tạo SO, giao hàng, lập invoice | Doanh thu, AR, inventory và COGS liên kết đúng |
| CFT-02 | Giao hàng một phần | Số lượng đã giao và còn mở đúng; không ghi nhận phần chưa giao |
| CFT-03 | Hàng đã giao nhưng chưa lập hóa đơn | Xuất hiện trong report giao chưa lập hóa đơn và xử lý theo policy |
| CFT-04 | PO, GR và supplier invoice khớp | GR/IR được đối chiếu và AP ghi đúng |
| CFT-05 | Nhận hàng cuối kỳ, invoice kỳ sau | Xử lý cut-off và GR/IR đúng |
| CFT-06 | Invoice khác số lượng GR | Có variance/hold, không tự tất toán |
| CFT-07 | Thanh toán một phần AP | AP remaining balance đúng |
| CFT-08 | Thu tiền một phần AR | AR remaining balance và unapplied cash đúng |
| CFT-09 | Kiểm kê có chênh lệch | Adjustment có lý do, phê duyệt và đúng kỳ |
| CFT-10 | QC Hold tồn kho | Không đưa vào Available nếu policy không cho phép |
| CFT-11 | Chạy khấu hao cuối kỳ | Fixed asset register khớp GL |
| CFT-12 | Payroll journal sang GL | Tổng journal khớp payroll control total |
| CFT-13 | Accrual cho hàng nhận chưa có invoice | Không bỏ sót và không ghi trùng khi invoice đến |
| CFT-14 | Interface lỗi một phần | Batch có partial status, retry không tạo duplicate |
| CFT-15 | Journal chờ duyệt tại cut-off | Không tính vào báo cáo chính thức trước khi được ghi sổ |
| CFT-16 | Người dùng post vào kỳ đã đóng | Bị chặn hoặc đi qua workflow reopen được kiểm soát |
| CFT-17 | Reopen kỳ để điều chỉnh | Có lý do, approver, audit log và báo cáo tái phát hành |
| CFT-18 | Thay đổi tỷ giá cuối kỳ | Revaluation đúng policy và có version tỷ giá |
| CFT-19 | Báo cáo theo posting date và document date | Hai cách lọc được phân biệt rõ, không trộn nhãn |
| CFT-20 | Subledger AR/AP lệch GL | Close gate không đạt cho tới khi giải thích và xử lý |
| CFT-21 | Trial balance cân nhưng sai pháp nhân | Đối soát theo company code phát hiện |
| CFT-22 | Refresh dashboard trước khi batch hoàn tất | Báo cáo hiển thị trạng thái chưa sẵn sàng hoặc watermark |
| CFT-23 | Một event được gửi lại | Không tạo journal/document trùng |
| CFT-24 | Báo cáo bị thay đổi filter sau phê duyệt | Version/change log và re-approval được yêu cầu |

## 19. Kiểm thử báo cáo và quyền truy cập

### 19.1. Kiểm thử kết quả

- Số liệu báo cáo khớp với GL/subledger được chỉ định.
- Bộ lọc kỳ, pháp nhân, currency và dimension hoạt động đúng.
- Drill-down từ tổng tới chứng từ có thể truy vết.
- Các giao dịch chưa post không xuất hiện như số liệu đã ghi sổ.
- Report refresh chỉ công bố dữ liệu đến watermark được xác nhận.
- Tổng hợp tỷ lệ được tính lại từ tử số/mẫu số, không cộng tỷ lệ sai cách.
- Snapshot báo cáo đã phê duyệt có thể tái lập.

### 19.2. Kiểm thử bảo mật

- Người dùng chỉ xem được pháp nhân/đơn vị được cấp quyền.
- Dữ liệu lương, tài khoản ngân hàng và thông tin cá nhân được giới hạn.
- Quyền export và tải báo cáo được kiểm soát.
- Người lập journal không tự duyệt nếu SoD cấm.
- Quyền reopen kỳ và thay đổi report definition được giới hạn.
- Truy cập, export và thay đổi quyền có audit log.

### 19.3. Kiểm thử hiệu năng

Chạy report với volume gần production, kiểm tra thời gian refresh, truy vấn drill-down, concurrency và ảnh hưởng tới giao dịch ERP. Báo cáo đóng kỳ không nên làm nghẽn các tác vụ vận hành trọng yếu.

## 20. Xử lý sai lệch và mở lại kỳ

### 20.1. Phân loại sai lệch

- Missing transaction: giao dịch nguồn chưa tới ERP hoặc chưa commit.
- Duplicate posting: một giao dịch ghi nhận nhiều lần.
- Wrong period: giao dịch vào sai kỳ.
- Wrong account/dimension: sai tài khoản, cost center hoặc pháp nhân.
- Subledger-to-GL mismatch: sổ phụ không khớp tài khoản kiểm soát.
- Valuation variance: sai giá trị tồn/WIP/tài sản.
- Late event: dữ liệu đến sau cut-off.
- Report logic mismatch: công thức, filter hoặc grain sai.

### 20.2. Quy trình xử lý

1. Ghi nhận exception ID, kỳ, phân hệ và report bị ảnh hưởng.
2. Truy nguồn tới source document, interface run và target journal.
3. Xác định nguyên nhân và tác động.
4. Chọn sửa nguồn, retry, đảo, journal điều chỉnh hoặc mở lại kỳ.
5. Lấy phê duyệt theo mức trọng yếu và phân tách nhiệm vụ.
6. Chạy lại đối soát sổ phụ, GL và báo cáo.
7. Phát hành lại báo cáo có version và thông báo người dùng.
8. Lưu bằng chứng và đóng exception.

### 20.3. Mở lại kỳ

Mở lại kỳ chỉ dành cho người có thẩm quyền và phải ghi:

- Lý do, phạm vi và kỳ liên quan.
- Tài khoản/phân hệ bị mở.
- Người đề nghị, người duyệt và thời hạn.
- Giao dịch dự kiến điều chỉnh.
- Tác động tới báo cáo đã phát hành.
- Cách tái khóa và tái chứng nhận.

Không mở kỳ chỉ để sửa nhanh dữ liệu mà không đánh giá ảnh hưởng báo cáo và audit trail.

## 21. Lịch đóng kỳ, RACI và trách nhiệm

### 21.1. RACI tham khảo

| Hoạt động | Finance Controller | Sales/AR | Procurement/AP | Warehouse | HR/Payroll | IT/ERP |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Chốt cut-off và lịch | A | C | C | C | C | R |
| Hoàn tất O2C/AR | C | A/R | I | C | I | C |
| Hoàn tất P2P/AP | C | I | A/R | R | I | C |
| Kiểm kê và định giá tồn | C | I | C | A/R | I | C |
| Payroll posting | C | I | I | I | A/R | C |
| Khấu hao tài sản | A/R | I | I | I | I | C |
| Đối soát sổ phụ–GL | A/R | R | R | R | R | C |
| Lập báo cáo tài chính | A/R | C | C | C | C | R |
| Vận hành pipeline/report | C | I | I | I | I | A/R |
| Phê duyệt đóng kỳ | A | C | C | C | C | R |

RACI cần điều chỉnh theo cơ cấu thật. Với mỗi hoạt động phải có một vai trò Accountable; IT hỗ trợ hệ thống nhưng không thay Finance quyết định số liệu kế toán.

### 21.2. Lịch đóng kỳ mẫu

| Mốc tương đối | Công việc | Bằng chứng |
| --- | --- | --- |
| D−2 | Nhắc cut-off, kiểm tra master và interface | Close calendar, readiness report |
| D−1 | Hoàn tất chứng từ đang chờ, rà soát hàng nhận/giao chưa hóa đơn | Pending document register |
| D0 | Freeze theo lịch, chốt snapshot và số dư nguồn | Freeze record, snapshot ID |
| D+1 | Hoàn tất subledger, inventory và payroll posting | Batch/run logs |
| D+2 | Accrual, depreciation, allocation, revaluation | Journal approval |
| D+3 | Reconcile subledger to GL và trial balance | Reconciliation pack |
| D+4 | Finance review và lập báo cáo | Report snapshot, variance analysis |
| D+5 | Sign-off, khóa kỳ và archive | Close certificate |

Đây là lịch minh họa, không phải SLA bắt buộc. Doanh nghiệp cần điều chỉnh theo volume, múi giờ, lịch ngân hàng và yêu cầu báo cáo.

## 22. Bằng chứng nghiệm thu và close pack

Một kỳ chỉ được nghiệm thu khi có đủ bằng chứng cho cả quy trình và kết quả báo cáo.

### 22.1. Close pack tối thiểu

- Close calendar và cut-off confirmation.
- Snapshot ID, watermark và danh sách giao dịch ngoại tuyến.
- Danh sách batch/interface đã hoàn tất và exception còn lại.
- Pending document register.
- Inventory count và valuation report.
- GR/IR, AR, AP, bank, fixed asset và payroll reconciliation.
- Accrual/prepayment journal và approval.
- Trial balance và variance analysis.
- P&L, Balance Sheet, Cash Flow và báo cáo quản trị.
- Report/metric version, filters và refresh timestamp.
- Danh sách user sign-off, exception waiver và quyết định Go/No-Go.
- Audit log, runbook và biên bản khóa kỳ.

### 22.2. Sign-off theo trách nhiệm

- Sales xác nhận giao hàng, hóa đơn và AR.
- Procurement/AP xác nhận nhận hàng, hóa đơn, công nợ và payment.
- Warehouse xác nhận tồn, kiểm kê và trạng thái.
- HR/Payroll xác nhận bảng lương và journal.
- Finance xác nhận GL, thuế, đối soát và báo cáo.
- IT/ERP xác nhận batch, pipeline, quyền, job và khả năng tái lập báo cáo.
- Chủ quy trình/ban chỉ đạo phê duyệt đóng kỳ theo thẩm quyền.

### 22.3. Tiêu chí Go/No-Go

**Go** khi:

- Không còn sai lệch trọng yếu chưa giải thích.
- Sổ phụ và GL khớp theo ngưỡng được duyệt.
- Trial balance cân và chiều tài khoản/pháp nhân đúng.
- Báo cáo đã đối chiếu và được owner phê duyệt.
- Dữ liệu đến cut-off và watermark được xác nhận.
- Quyền, audit và khả năng phục hồi đáp ứng yêu cầu.

**No-Go** khi:

- Thiếu giao dịch trọng yếu hoặc có duplicate posting.
- AR/AP/inventory/fixed asset lệch GL chưa giải thích.
- Sai kỳ, sai pháp nhân hoặc sai tài khoản có ảnh hưởng trọng yếu.
- Báo cáo dùng nguồn chưa hoàn tất hoặc công thức chưa được chứng nhận.
- Không có owner xử lý ngoại lệ hoặc không đủ bằng chứng.

Sai lệch nhỏ chỉ được chấp nhận khi có ngưỡng, lý do, owner, thời hạn và người có thẩm quyền phê duyệt.

## 23. Sai lầm thường gặp khi đóng kỳ xuyên phân hệ

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ kiểm tra GL cân | Có thể sai đối tác, tài khoản hoặc pháp nhân | Đối soát theo sổ phụ và chiều nghiệp vụ |
| Chốt kỳ trước khi interface hoàn tất | Thiếu giao dịch hoặc batch đến muộn | Kiểm tra watermark và trạng thái batch |
| Coi PO là AP | Ghi nhận nghĩa vụ sai thời điểm | Phân biệt cam kết mua, nhận hàng và invoice |
| Bỏ qua GR/IR | Thiếu hàng nhận chưa hóa đơn | Đối chiếu PO–GR–Invoice và tuổi khoản treo |
| Coi giao hàng là doanh thu trong mọi trường hợp | Ghi nhận sai kỳ | Áp dụng policy ghi nhận doanh thu |
| Cộng tồn cuối ngày qua nhiều ngày | Sai giá trị tồn | Dùng snapshot đúng kỳ và semi-additive logic |
| Nạp accrual trùng invoice | Chi phí/AP bị ghi hai lần | Liên kết accrual với chứng từ thực tế |
| Chạy khấu hao nhưng không đối chiếu GL | Sổ tài sản và sổ cái lệch | Reconcile cost/accumulated depreciation |
| Dùng một ngày cho mọi báo cáo | Sai cut-off và aging | Ghi rõ time basis từng metric |
| Đổi filter sau khi báo cáo được duyệt | Mất khả năng so sánh | Versioning và change approval |
| Khóa kỳ khi còn exception vô chủ | Không xử lý được sai lệch sau đó | Owner, SLA và exception register |
| Mở lại kỳ không có audit | Mất kiểm soát thay đổi | Workflow, approval và close pack mới |

## 24. Checklist nghiệm thu kiểm thử đóng kỳ và báo cáo

- [ ] Phạm vi phân hệ, pháp nhân, kỳ và cut-off được xác nhận.
- [ ] Các luồng O2C, P2P và các phân hệ triển khai đã được kiểm thử xuyên suốt.
- [ ] Giao dịch giao/nhận chưa hóa đơn và chứng từ pending được rà soát.
- [ ] Batch/interface có watermark và trạng thái hoàn tất.
- [ ] Tồn kho, WIP và định giá khớp theo policy.
- [ ] AR/AP và các khoản thanh toán/thu tiền khớp chi tiết.
- [ ] Fixed asset register và khấu hao khớp GL.
- [ ] Payroll journal và các khoản phải trả khớp nguồn.
- [ ] Accrual, prepayment, allocation và revaluation có căn cứ/approval.
- [ ] GR/IR, clearing, suspense và unapplied cash có owner và giải thích.
- [ ] Trial balance cân và được kiểm tra theo tài khoản/pháp nhân.
- [ ] P&L, Balance Sheet, Cash Flow và báo cáo quản trị khớp nguồn.
- [ ] Metric/report contract ghi rõ formula, grain, filter và time basis.
- [ ] Báo cáo có snapshot, version, refresh time và khả năng drill-down.
- [ ] Phân quyền và SoD được kiểm thử.
- [ ] Reopen period có workflow, approval, audit và tái đối soát.
- [ ] Close pack có đủ log, báo cáo, exception và sign-off.
- [ ] Finance Controller và các process owner ký nghiệm thu.

**Nguyên tắc cần nhớ:** đóng kỳ xuyên phân hệ là kiểm tra tính đầy đủ và nhất quán của cả chuỗi giao dịch, từ chứng từ vận hành đến sổ phụ, sổ cái và báo cáo. Trial balance cân là một điều kiện cần; báo cáo chỉ đáng tin khi cut-off đúng, nguồn đã hoàn tất, đối soát theo từng chiều nghiệp vụ đạt, công thức được xác nhận và mọi ngoại lệ có owner cùng bằng chứng xử lý.
