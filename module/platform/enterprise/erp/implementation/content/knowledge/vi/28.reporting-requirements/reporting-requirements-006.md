# Đối chiếu báo cáo với sổ chi tiết, sổ cái và hệ thống ngoài

## 1. Mục tiêu: chứng minh báo cáo đúng và truy được về nguồn

Trong ERP, một báo cáo có thể hiển thị số doanh thu, công nợ, tồn kho, tiền gửi hoặc chi phí hợp lý nhưng vẫn sai nếu dữ liệu bị thiếu, trùng, ghi nhận sai kỳ, sai pháp nhân hoặc sai tài khoản. Báo cáo vận hành thường lấy dữ liệu từ đơn hàng, giao nhận, kho, mua hàng và bán hàng; báo cáo tài chính lấy dữ liệu từ sổ chi tiết và sổ cái; còn số liệu xác nhận bên ngoài có thể đến từ ngân hàng, hệ thống kho, cổng hóa đơn, hệ thống thuế, đối tác logistics hoặc nền tảng bán hàng.

Đối chiếu báo cáo là quy trình chứng minh các số liệu liên quan nhất quán giữa những nguồn này, hiểu và giải thích được chênh lệch, xác định được chủ sở hữu xử lý và lưu bằng chứng. Mục tiêu không chỉ là làm cho hai con số bằng nhau. Người kiểm tra phải biết chúng có cùng phạm vi, thời điểm, định nghĩa, đơn vị đo và quy tắc ghi nhận hay không.

Trong module **ERP_IMPLEMENTATION**, bài học này tập trung vào thiết kế yêu cầu báo cáo và kiểm soát đối chiếu giữa:

1. Báo cáo vận hành hoặc báo cáo quản trị.
2. Sổ chi tiết nghiệp vụ (subledger).
3. Sổ cái (General Ledger – GL).
4. Hệ thống ngoài và bằng chứng độc lập.

Sau bài học, người học có thể:

- Phân biệt báo cáo, subledger, GL và nguồn dữ liệu ngoài.
- Xác định nguồn có thẩm quyền cho từng chỉ tiêu.
- Thiết kế khóa đối chiếu, chiều đối chiếu và quy tắc tính chênh lệch.
- Đồng bộ phạm vi, cutoff, currency, legal entity, ledger và dimensions.
- Phân tích chênh lệch do timing, mapping, thiếu/trùng dữ liệu hoặc sai quy tắc.
- Thiết kế báo cáo reconciliation, exception queue, owner, SLA và bằng chứng.
- Kiểm thử khả năng drill-down từ số tổng đến chứng từ nguồn.
- Đưa đối chiếu vào quy trình close và nghiệm thu ERP.

**Đầu ra cần có** là danh mục báo cáo và định nghĩa chỉ tiêu, ma trận nguồn dữ liệu, mapping báo cáo–subledger–GL–external, quy tắc đối chiếu, báo cáo chênh lệch, quy trình xử lý ngoại lệ, lịch close, test cases và biên bản owner xác nhận.

## 2. Các lớp dữ liệu cần đối chiếu

### 2.1. Báo cáo vận hành và quản trị

Báo cáo vận hành trả lời các câu hỏi như:

- Có bao nhiêu đơn hàng đã xác nhận, giao hàng hoặc còn mở?
- Tồn kho khả dụng theo kho, vị trí, lot và trạng thái là bao nhiêu?
- Bao nhiêu hóa đơn đang chờ duyệt hoặc chờ thanh toán?
- Có bao nhiêu phiếu nhận hàng chưa có hóa đơn?
- Các khoản ứng trước hoặc retention nào sắp đến hạn?

Báo cáo quản trị có thể tổng hợp doanh thu theo kênh, lợi nhuận theo BU, chi phí theo cost center hoặc năng suất theo nhà máy. Một số chỉ tiêu không có số dư GL tương ứng trực tiếp, nhưng phải xác định nguồn và cách giải thích nếu được dùng trong quyết định quản trị.

### 2.2. Sổ chi tiết (subledger)

Subledger lưu chi tiết theo đối tượng và chứng từ:

- AR: khách hàng, invoice, receipt, credit note, due date.
- AP: nhà cung cấp, invoice, payment, debit/credit memo.
- Inventory: item, warehouse, lot/serial, quantity, valuation.
- Fixed Assets: asset ID, acquisition, depreciation, disposal.
- Cash/Bank: bank account, receipt/payment, reconciliation.
- Project/Contract: contract, milestone, retention, cost transaction.

Subledger cho phép drill-down từ tổng số đến từng open item hoặc giao dịch. Nó thường là nguồn chi tiết để giải thích số dư của tài khoản kiểm soát trong GL.

### 2.3. Sổ cái (GL)

GL tập hợp các bút toán theo ledger, legal entity, tài khoản, kỳ và dimensions. GL là nền tảng cho trial balance và báo cáo tài chính. Số dư GL có thể bao gồm:

- Bút toán tự động từ subledger.
- Journal thủ công đã được duyệt và post.
- Bút toán phân bổ, điều chỉnh, đánh giá lại và kết chuyển.
- Bút toán consolidation hoặc adjustment theo thiết kế.

Vì vậy, tổng subledger không nhất thiết bằng toàn bộ tài khoản GL nếu có journal trực tiếp hoặc tài khoản clearing. Cần định nghĩa rõ tài khoản nào là control account và loại bút toán nào được phép post trực tiếp.

### 2.4. Hệ thống ngoài

Nguồn ngoài có thể bao gồm:

- Sao kê ngân hàng và xác nhận giao dịch.
- WMS/3PL/POS/e-commerce.
- Cổng hóa đơn điện tử hoặc nền tảng thuế.
- Hệ thống payroll/HR.
- CRM, hệ thống đặt hàng của khách hàng hoặc supplier portal.
- Hệ thống logistics, cân xe, giao nhận và xác nhận dịch vụ.
- Data warehouse hoặc nền tảng BI nhận dữ liệu từ nhiều nguồn.

Không mặc định hệ thống ngoài luôn là nguồn đúng. Cần xác định dữ liệu nào do hệ thống nào tạo, ai chịu trách nhiệm, thời điểm đồng bộ và bằng chứng độc lập nào có thể xác nhận.

### 2.5. Mô hình đối chiếu tổng quát

~~~mermaid
flowchart TD
    A["Hệ thống nghiệp vụ / nguồn ngoài"] --> B["ERP subledger"]
    A --> C["Báo cáo vận hành"]
    B --> D["GL control accounts"]
    D --> E["Trial balance / báo cáo tài chính"]
    B --> F["Báo cáo chi tiết"]
    C --> G["Reconciliation rules"]
    F --> G
    D --> G
    E --> G
    A --> G
    G --> H["Matched / explained"]
    G --> I["Exception queue"]
    I --> J["Owner điều tra và điều chỉnh"]
    J --> G
~~~

## 3. Nguyên tắc trước khi so sánh hai báo cáo

### 3.1. Phải thống nhất định nghĩa chỉ tiêu

Hai báo cáo cùng ghi “doanh thu” có thể khác nhau vì một báo cáo lấy đơn hàng đã xác nhận, báo cáo khác lấy invoice đã post hoặc doanh thu đã ghi nhận theo chính sách. Trước khi so sánh, ghi rõ:

- Tên và mục đích chỉ tiêu.
- Sự kiện nghiệp vụ làm phát sinh chỉ tiêu.
- Trạng thái chứng từ được bao gồm/loại trừ.
- Ngày sử dụng: order date, delivery date, invoice date, posting date hay value date.
- Có bao gồm thuế, chiết khấu, trả hàng, credit note hoặc intercompany không.
- Đơn vị đo, currency và quy tắc quy đổi.
- Mức tổng hợp và dimensions.

### 3.2. Cùng phạm vi tổ chức

Đảm bảo hai bên có cùng:

- Legal entity/company code.
- Ledger và chart of accounts.
- Branch, BU, plant, warehouse.
- Cost center, profit center, project/WBS.
- Sales/purchasing organization.
- Intercompany partner hoặc phạm vi hợp nhất.

Nếu báo cáo hợp nhất gồm nhiều pháp nhân nhưng subledger chỉ thuộc VN01, số tổng không thể so sánh trực tiếp.

### 3.3. Cùng thời điểm và cutoff

Ghi rõ:

- Kỳ báo cáo và timezone.
- Posting date, document date, transaction date hoặc value date.
- Thời điểm snapshot dữ liệu.
- Trạng thái close và các batch còn đang chạy.
- Giao dịch đến muộn hoặc ghi nhận hồi tố.

Ví dụ, báo cáo WMS chốt 23:59 nhưng ERP chỉ nhận interface đến 22:00 sẽ có chênh lệch do timing. Không kết luận dữ liệu sai trước khi xác định cửa sổ đồng bộ.

### 3.4. Cùng currency và quy tắc tỷ giá

Phân biệt:

- Transaction/original currency.
- Company code/functional currency.
- Group/reporting currency.
- Rate type, rate date và nguồn tỷ giá.
- Quy tắc làm tròn.

Hai báo cáo có thể khớp nguyên tệ nhưng khác đồng tiền chức năng do ngày tỷ giá hoặc loại tỷ giá khác nhau. Không dùng một tỷ giá hiện tại để tái tính số dư lịch sử nếu policy yêu cầu tỷ giá tại ngày giao dịch hoặc ngày đánh giá lại.

### 3.5. Cùng quy tắc dấu và đơn vị

Xác định dấu Nợ/Có, tăng/giảm, quantity, UoM và cách biểu diễn số âm. Ví dụ báo cáo AR có thể hiển thị số dư phải thu dương, trong khi GL hiển thị credit balance âm. Cần chuẩn hóa quy ước trước khi tính variance.

## 4. Thiết kế khóa đối chiếu và quan hệ dữ liệu

### 4.1. Không đối chiếu chỉ bằng tên hoặc số tiền

Số tiền 10 triệu có thể xuất hiện ở nhiều invoice, payment hoặc đối tác. Tên có thể viết tắt, đổi tên hoặc trùng. Khóa đối chiếu cần dựa trên định danh ổn định và namespace:

- Source system và object type.
- Legal entity/tenant.
- Source document ID và target document ID.
- Partner ID.
- Fiscal year/period nếu số chứng từ được tái sử dụng.
- Currency và ngày nghiệp vụ.

### 4.2. Khóa theo loại đối tượng

| Đối tượng | Khóa đối chiếu tham chiếu |
|---|---|
| AR invoice | Legal entity + customer ID + invoice ID + fiscal year |
| AP invoice | Legal entity + vendor ID + invoice ID + fiscal year |
| Payment | Bank account + bank transaction reference + payment instruction ID |
| Inventory | Item + plant + storage location + lot/serial + stock status |
| Fixed asset | Legal entity + asset ID + subnumber |
| Journal | Ledger + company code + fiscal year + document number + line |
| External order | Source system + external order ID + line ID |
| Payroll | Legal entity + payroll period + employee/payroll reference |

Khóa thực tế phụ thuộc thiết kế ERP và hệ thống nguồn. Nếu ID có thể trùng giữa tenant hoặc pháp nhân, phải đưa namespace vào khóa.

### 4.3. Crosswalk và mapping

Khi source ID khác target ID, dùng bảng crosswalk có kiểm soát:

- Source system/object/ID.
- Target system/object/ID.
- Mapping type và status.
- Effective date/version.
- Rule, owner, approver và evidence.

Mapping 1:N hoặc N:1 cần thể hiện cardinality và điều kiện phân biệt. Nếu một mã nguồn có nhiều mã đích, không tự chọn một mã khi thiếu condition key.

### 4.4. Data lineage

Mỗi chỉ tiêu nên truy được:

**Source record → transformation → ERP transaction/subledger → GL posting → report measure.**

Lưu source batch, transformation version, posting document, report run ID và timestamp. Khi phát hiện variance, người kiểm tra cần biết nó phát sinh ở bước trích xuất, mapping, transformation, posting hay aggregation.

### 4.5. Tránh double counting

Một sự kiện có thể xuất hiện ở nhiều bảng: order, delivery, invoice, payment và GL journal. Khi xây báo cáo, xác định grain của dữ liệu và quan hệ join. Join một invoice với nhiều delivery lines có thể nhân số tiền invoice nếu không aggregate đúng. Đối chiếu phải kiểm tra cả số dòng, khóa duy nhất và tổng giá trị sau join.

## 5. Các loại đối chiếu chính

### 5.1. Báo cáo vận hành với subledger

Ví dụ báo cáo “hóa đơn phải trả đến hạn” phải khớp AP open items theo vendor, invoice, due date, currency và remaining amount. Báo cáo “tồn kho khả dụng” cần xác định có loại trừ stock blocked, quality inspection, consignment hoặc goods in transit không.

### 5.2. Subledger với GL

Tổng AR/AP/Inventory/Fixed Assets theo từng control account cần khớp số dư GL tương ứng sau khi xem xét journal trực tiếp, clearing, revaluation và các khoản điều chỉnh được phép.

### 5.3. ERP với ngân hàng

Đối chiếu bank statement lines với receipt/payment instructions, bank account, reference, amount, currency, value date và trạng thái. Phân biệt ACK, trạng thái payment và dòng sao kê xác nhận ghi nợ/ghi có.

### 5.4. ERP với WMS/POS/3PL

Đối chiếu order, shipment, receipt, stock movement, quantity, UoM, lot/serial, warehouse, ownership và cutoff. Giá trị tồn kho cần so sánh theo valuation rule; WMS có thể chỉ quản lý số lượng, không phải giá trị kế toán.

### 5.5. ERP với cổng hóa đơn/thuế

Đối chiếu invoice number, seller/buyer tax ID, date, taxable amount, tax amount, status accepted/rejected/cancelled và posting reference. Không mặc định invoice đã gửi thành công là invoice đã được cơ quan/cổng tiếp nhận hợp lệ.

### 5.6. ERP với payroll/HR hoặc CRM

Đối chiếu tổng payroll theo kỳ, pháp nhân, cost center và GL account; hoặc đối chiếu sales pipeline/order với invoice và revenue recognition. Phải phân biệt dữ liệu quản trị dự báo với số liệu kế toán đã ghi nhận.

## 6. Thiết kế reconciliation rule

### 6.1. Thành phần của một rule

Mỗi rule cần mô tả:

| Thành phần | Nội dung |
|---|---|
| Rule ID/name | Mã và tên quy tắc |
| Purpose | Rủi ro hoặc chỉ tiêu cần kiểm soát |
| Source A/B | Hai hoặc nhiều nguồn đối chiếu |
| Grain/key | Mức chi tiết và khóa match |
| Scope | Legal entity, ledger, account, period, currency |
| Filter | Trạng thái, loại chứng từ, loại trừ |
| Calculation | Công thức số dư/tổng và quy ước dấu |
| Timing | Cutoff, lag window và thời điểm chạy |
| Tolerance | Ngưỡng chấp nhận nếu có và lý do |
| Exception logic | Điều kiện matched/unmatched/ambiguous |
| Owner/SLA | Người xử lý và thời hạn |
| Evidence | Snapshot, report run, source file, approval |

### 6.2. Match theo nhiều mức

- **Exact match:** khóa và giá trị khớp chính xác.
- **Composite match:** khớp theo tổ hợp khóa đã xác định.
- **Tolerance match:** chấp nhận sai lệch làm tròn hoặc phí nhỏ theo rule.
- **Timing match:** hai nguồn ghi nhận ở hai thời điểm khác nhau nhưng được giải thích bằng giao dịch đang chờ.
- **Manual match:** người có thẩm quyền xác nhận ngoại lệ có bằng chứng.
- **Unmatched/Ambiguous:** không tìm được hoặc có nhiều ứng viên; không tự gán.

### 6.3. Quy tắc tính variance

Định nghĩa một chiều nhất quán, ví dụ:

\[
\text{Variance} = \text{Số liệu ERP} - \text{Số liệu nguồn đối chiếu}
\]

Nếu ERP là số âm theo quy ước GL nhưng báo cáo ngoài biểu diễn dương, cần chuẩn hóa dấu trước khi trừ. Báo cáo phải ghi rõ chiều variance; không để người dùng tự đoán dấu âm là thiếu hay thừa.

### 6.4. Tolerance không phải công cụ che lỗi

Chỉ dùng tolerance khi có cơ sở:

- Sai số làm tròn theo currency/UoM.
- Phí ngân hàng theo hợp đồng.
- Chênh lệch quy đổi tỷ giá theo policy.
- Timing difference có bằng chứng.

Không áp dụng tolerance cho sai partner, sai legal entity, sai account, sai item/lot hoặc sai invoice reference chỉ vì tổng tiền nhỏ. Tolerance phải được owner phê duyệt, có giới hạn, thời hạn và báo cáo sử dụng.

## 7. Đối chiếu báo cáo AR với sổ chi tiết và GL

### 7.1. Nguồn dữ liệu

- AR subledger: invoice, credit note, receipt, application, write-off và residual.
- GL: tài khoản kiểm soát AR và các journal được phép.
- Báo cáo aging: customer, invoice, due date, amount và aging bucket.
- Nguồn ngoài: bank receipt/remittance hoặc customer statement nếu cần xác nhận.

### 7.2. Ví dụ số liệu nhất quán

Giả sử đầu kỳ AR là 20 triệu. Trong kỳ:

- Invoice đã post: 150 triệu.
- Credit note đã post: 10 triệu.
- Receipt đã áp dụng vào invoice: 120 triệu.
- Write-off đã được duyệt và post: 5 triệu.

Số dư cuối kỳ:

\[
20 + 150 - 10 - 120 - 5 = 35\ \text{triệu VND}
\]

AR subledger cuối kỳ phải là 35 triệu. GL control account AR cũng phải là 35 triệu nếu không có journal trực tiếp hoặc khoản điều chỉnh ngoài subledger.

Receipt chưa phân bổ không được tự động trừ khỏi open invoice. Nếu có unapplied receipt 8 triệu, khoản đó phải được theo dõi riêng ở tài khoản/luồng phù hợp cho đến khi xác định và áp dụng. Không giảm AR open items chỉ để làm báo cáo aging khớp bank receipt.

### 7.3. Đối chiếu theo khách hàng và invoice

| Khách hàng | Invoice/open item | Số dư |
|---|---|---:|
| CUS-01 | INV-101 | 20 |
| CUS-01 | INV-102 | 5 |
| CUS-02 | INV-203 | 10 |
| **Tổng AR** | | **35** |

Tổng khớp GL chưa đủ. Cần xác nhận từng invoice, due date, payment terms, currency, credit note và customer mapping. Nếu CUS-01 thiếu 10 và CUS-02 thừa 10, tổng vẫn cân nhưng collection và credit risk sai.

### 7.4. Các chênh lệch thường gặp

- Invoice đã post GL nhưng chưa xuất hiện trong aging do filter trạng thái.
- Receipt đã vào bank nhưng chưa import hoặc chưa apply.
- Credit note bị post sai kỳ hoặc sai customer.
- Write-off ghi trực tiếp GL nhưng thiếu subledger reference.
- Journal manual vào AR control account.
- Customer mapping sai hoặc trùng khóa.
- Currency translation khác ngày tỷ giá.

## 8. Đối chiếu báo cáo AP với sổ chi tiết và GL

### 8.1. Các chỉ tiêu

- Invoice posted và invoice pending.
- Credit/debit memo.
- Payment proposal, payment executed và payment matched.
- Unapplied payment/advance.
- AP open balance theo vendor, due date và currency.
- GR/IR và invoice receipt mismatch.

### 8.2. Ví dụ số dư AP

Giả sử đầu kỳ AP là 40 triệu. Trong kỳ:

- Invoice đã post: 100 triệu.
- Debit/credit memo làm giảm AP: 5 triệu.
- Payment đã được ghi nhận và áp dụng: 80 triệu.

Số dư cuối kỳ:

\[
40 + 100 - 5 - 80 = 55\ \text{triệu VND}
\]

AP subledger và GL control account phải khớp 55 triệu theo cùng phạm vi. Payment mới gửi hoặc chỉ nhận ACK chưa chắc được tính là đã thanh toán; cần áp dụng trạng thái kế toán và bằng chứng phù hợp.

### 8.3. Đối chiếu theo vendor

| Vendor | Invoice/open item | Số dư |
|---|---|---:|
| SUP-01 | INV-501 | 30 |
| SUP-02 | INV-702 | 25 |
| **Tổng AP** | | **55** |

Đối chiếu thêm beneficiary, bank account đã xác minh, due date, payment hold, PO/GR, currency và payment reference. Sai vendor hoặc beneficiary là lỗi trọng yếu dù AP tổng không thay đổi.

### 8.4. GR/IR và hàng nhận chưa có hóa đơn

Đối chiếu PO, goods receipt, invoice receipt, quantity, price và value. Phân biệt:

- Đã nhận hàng, chưa nhận invoice.
- Đã nhận invoice, chưa nhận hàng.
- Chênh lệch số lượng/đơn giá.
- Hàng trả lại hoặc invoice bị hủy.
- Chênh lệch do cutoff hoặc giao dịch đang chờ interface.

GR/IR phải có aging, owner Procurement/Warehouse/AP và kế hoạch xử lý. Không tự xóa số dư lâu ngày chỉ để đóng kỳ.

## 9. Đối chiếu tồn kho với WMS và GL

### 9.1. Xác định grain của tồn kho

Tồn kho cần được đối chiếu ở mức đủ chi tiết:

- Item/material/SKU.
- Plant/site và storage location.
- Lot/batch/serial.
- Stock status (unrestricted, blocked, quality inspection…).
- UoM và conversion factor.
- Ownership (own stock, consignment, third-party stock).
- Cutoff và movement type.

Một báo cáo chỉ tổng số lượng theo item có thể che mất hàng sai kho, sai lot hoặc sai trạng thái.

### 9.2. WMS và ERP có thể đo các khía cạnh khác nhau

WMS thường quản lý vị trí, thao tác kho, số lượng và trạng thái vật lý. ERP quản lý cả quyền sở hữu, valuation, giá vốn, accounting movement và số dư tài chính. Nếu WMS không lưu giá trị kế toán, không so sánh trực tiếp tổng tiền WMS với GL inventory.

Đối chiếu hợp lý có thể gồm:

- Quantity theo item/location/lot.
- Goods receipt và goods issue.
- Transfer giữa kho.
- Stock in transit.
- Blocked/quality stock.
- Ownership và consignment.
- Inventory valuation theo costing method của ERP.

### 9.3. Ví dụ chênh lệch tồn kho

ERP ghi 100 chiếc ở kho K01; WMS ghi 98 chiếc ở K01 và 2 chiếc đang chuyển sang K02. Nếu báo cáo ERP lấy snapshot trước khi transfer hoàn tất, còn WMS lấy snapshot sau khi pick/ship, tổng toàn mạng lưới vẫn là 100 nhưng theo kho có chênh lệch. Cần kiểm tra transfer order, goods issue/goods receipt, interface status và cutoff.

Nếu WMS báo 100 chiếc nhưng ERP chỉ ghi 98 chiếc sau cutoff, cần kiểm tra movement chưa gửi, lỗi interface, UoM hoặc quyền sở hữu trước khi điều chỉnh tồn kho.

### 9.4. Đối chiếu giá trị và GL

Tổng valuation của inventory subledger theo valuation area/account phải khớp tài khoản GL tương ứng sau khi tính:

- Goods movement và accounting document.
- Price difference/standard cost revaluation.
- Landed cost, freight hoặc duty theo policy.
- Inventory write-down/impairment.
- Manual journal hoặc reclassification được duyệt.
- Stock in transit và goods received not invoiced theo mapping tài khoản.

Không cộng quantity của consignment/third-party stock vào giá trị tồn thuộc sở hữu doanh nghiệp nếu chính sách không ghi nhận như inventory owned.

## 10. Đối chiếu tài sản cố định và các sổ phụ khác

### 10.1. Fixed Assets

Đối chiếu theo asset ID/subnumber, legal entity, asset class, acquisition cost, accumulated depreciation, depreciation expense, additions, transfers, disposals và net book value.

Ví dụ:

\[
\text{Net Book Value} = \text{Gross Cost} - \text{Accumulated Depreciation} - \text{Impairment}
\]

Tổng nguyên giá và hao mòn theo asset register phải khớp GL theo account/class/ledger. Giá trị còn lại là chỉ tiêu tính toán; không cộng thêm NBV vào GL nếu GL đã có gross cost và accumulated depreciation.

### 10.2. Payroll

Đối chiếu payroll register với journal payroll và GL theo legal entity, payroll period, cost center, earning/deduction type, tax/social contribution và payable account. Tổng net pay không nhất thiết bằng tổng expense; cần tách gross pay, employer cost, deductions, withholding, employee payable và bank payment.

### 10.3. Project và contract

Đối chiếu budget, commitment, actual cost, accrued cost, invoice, milestone, retention và revenue recognition. Phân biệt giá trị hợp đồng, giá trị nghiệm thu, giá trị đã lập hóa đơn và doanh thu đã ghi nhận.

### 10.4. Thuế và hóa đơn điện tử

Đối chiếu invoice ERP với cổng hóa đơn theo invoice ID, seller/buyer, tax ID, taxable base, VAT rate, tax amount, issue date và status. Xử lý invoice rejected/cancelled/replaced riêng; không coi gửi thành công là chấp nhận hợp lệ.

## 11. Đối chiếu ERP với ngân hàng và hệ thống ngoài

### 11.1. Ngân hàng

Match bank statement với payment/receipt instruction bằng:

- Bank account và statement ID/line ID.
- Bank transaction reference.
- Payment/receipt reference.
- Beneficiary/payer.
- Amount, currency, debit/credit indicator.
- Booking date/value date.
- Phí, lãi, hoàn trả và giao dịch đảo.

ACK nhận tệp không phải bằng chứng ghi nợ. Payment có thể executed nhưng chưa xuất hiện trong statement do timing; cần trạng thái unmatched và SLA, không tự retry hoặc tự đóng.

### 11.2. WMS, POS, e-commerce và logistics

Đối chiếu theo order ID, line ID, shipment/delivery ID, item, quantity, UoM, price, discount, tax, return và settlement batch. Cần xử lý:

- Đơn hủy/đổi/trả.
- Partial shipment và partial delivery.
- Event đến muộn hoặc gửi lại.
- Mapping item/customer/store.
- Phí nền tảng, commission và settlement net/gross.
- Giao dịch offline và thời gian đồng bộ.

Không so sánh tổng doanh số POS net settlement với doanh thu ERP gross invoice mà không tách phí, thuế, refund và settlement timing.

### 11.3. Cổng thuế/hóa đơn

Đối chiếu trạng thái và nội dung invoice, không chỉ count. Một invoice có thể được gửi nhiều lần nhưng chỉ có một hóa đơn hợp lệ; một invoice bị từ chối cần được sửa/thay thế và liên kết lịch sử.

### 11.4. Hệ thống ngoài là bằng chứng hay nguồn tạo dữ liệu?

Xác định vai trò từng feed:

- **System of record:** nơi sở hữu bản ghi gốc.
- **Evidence source:** nguồn xác nhận độc lập, ví dụ sao kê ngân hàng.
- **Operational source:** nguồn phát sinh sự kiện, ví dụ WMS shipment.
- **Consumer/reporting copy:** bản sao phục vụ BI.

Không dùng bản sao BI làm bằng chứng độc lập nếu BI lấy dữ liệu từ chính ERP đang được kiểm tra.

## 12. Đối chiếu subledger với GL

### 12.1. Control account

Tài khoản kiểm soát được thiết kế để tổng số dư subledger tự động phản ánh trong GL. Ví dụ AR control account, AP control account, inventory control account và fixed asset accounts. Cần ghi rõ:

- Subledger nào liên kết.
- GL account nào là control account.
- Posting type nào được phép đi thẳng vào GL.
- Journal thủ công nào bị cấm hoặc phải qua approval đặc biệt.
- Cách xử lý opening balance, migration, revaluation và adjustment.

### 12.2. Công thức đối chiếu

Với tài khoản control:

\[
\text{Variance} = \text{GL closing balance} - \text{Subledger closing balance}
\]

Hai số phải dùng cùng currency, ledger, legal entity, account, cutoff và sign convention. Nếu variance khác 0, cần phân tích các posting trực tiếp, batch chưa hoàn tất, interface lỗi hoặc mapping account.

### 12.3. Journal trực tiếp vào control account

Journal trực tiếp có thể làm GL lệch subledger dù tổng trial balance vẫn cân. Nên:

- Chặn quyền post trực tiếp vào control account khi không có nhu cầu.
- Nếu có ngoại lệ, bắt buộc reference, reason, approver và account owner.
- Báo cáo mọi journal direct-to-control theo user, source, amount và period.
- Reconcile riêng các journal đó và xác nhận có cần cập nhật subledger không.

### 12.4. Opening balance và migration

Trong chuyển đổi ERP, cần xác định cách nạp:

- Nạp chi tiết open items và để ERP tự tạo GL posting; hoặc
- Nạp GL opening balance và subledger detail theo cơ chế conversion không tạo posting lần hai.

Không dùng cả hai cách trên cho cùng một số dư. Reconciliation phải xác nhận opening balance theo GL và chi tiết subledger khớp tại cutoff, bao gồm source ID, partner, due date và currency.

### 12.5. Trial balance không thay thế reconciliation

Trial balance cân chỉ chứng minh tổng Nợ bằng tổng Có. Nó không chứng minh:

- Đúng customer/vendor.
- Đúng invoice và due date.
- Đúng item/warehouse/lot.
- Đúng asset ID và depreciation.
- Đúng bank account.
- Không có duplicate hoặc journal sai phân loại.

Phải kết hợp TB, subledger, operational report và external evidence.

## 13. Phân tích chênh lệch và phân loại ngoại lệ

### 13.1. Các loại variance

| Loại | Dấu hiệu | Ví dụ |
|---|---|---|
| Timing | Hai nguồn ghi nhận ở thời điểm khác nhau | Bank debit ngày hôm sau |
| Missing | Một nguồn thiếu record | WMS event chưa vào ERP |
| Duplicate | Một sự kiện xuất hiện nhiều lần | Interface replay |
| Mapping | ID/partner/account/location sai | Customer map nhầm |
| Scope/filter | Khác pháp nhân, trạng thái hoặc loại chứng từ | Report loại invoice pending |
| Cutoff/period | Sai kỳ hoặc snapshot | Giao dịch sau cutoff bị đưa vào |
| Currency/rounding | Khác rate hoặc làm tròn | FX conversion |
| Calculation/join | Công thức hoặc grain sai | Join invoice với nhiều shipment làm nhân tiền |
| Posting | Subledger/GL journal sai | Direct journal vào control account |
| Master data | UoM, tax, partner hoặc account mapping sai | UoM conversion lệch |
| External source | Feed sai/không đầy đủ | Statement file thiếu dòng |

### 13.2. Quy trình xử lý

1. Xác định hai nguồn, report run ID, cutoff và scope.
2. Tái lập variance từ snapshot gốc.
3. Drill-down tới khóa và record cụ thể.
4. Phân loại root cause.
5. Đánh giá materiality, tác động tài chính và vận hành.
6. Chỉ định owner và due date.
7. Đề xuất correction, reprocess hoặc timing explanation.
8. Xin approval nếu cần điều chỉnh/post/reclassify.
9. Chạy lại đối chiếu sau khi sửa.
10. Đóng exception khi có bằng chứng và reviewer xác nhận.

### 13.3. Timing difference phải có ngày hết hạn

Không để “timing” trở thành lý do chung cho mọi variance. Mỗi timing item cần:

- Reference của giao dịch.
- Nguồn đã ghi nhận và nguồn đang chờ.
- Ngày dự kiến xuất hiện ở nguồn còn lại.
- Owner theo dõi.
- SLA/escalation.
- Bằng chứng đóng khi giao dịch được ghi nhận.

### 13.4. Điều chỉnh không phải cách làm báo cáo khớp

Không post journal, thay mapping hoặc loại bỏ record chỉ để đưa variance về 0. Điều chỉnh phải sửa nguyên nhân gốc, đúng kỳ, đúng account/partner và có approval. Nếu variance hợp lệ nhưng không thể bằng 0 do timing, phải giữ reconciling item và giải thích.

## 14. Thiết kế báo cáo reconciliation và dashboard

### 14.1. Các lớp báo cáo

Một giải pháp có thể có:

- **Summary:** tổng số nguồn A/B, matched, unmatched, variance và materiality.
- **By account/domain:** AR, AP, inventory, fixed assets, cash, tax.
- **By legal entity/period/currency:** phạm vi đối chiếu.
- **Exception detail:** từng record chênh, loại lỗi, owner, SLA.
- **Drill-down:** source ID, target ID, document, posting, log và evidence.
- **Trend:** variance tồn đọng, thời gian xử lý, lỗi lặp lại theo kỳ.

### 14.2. Trường dữ liệu nên có

| Trường | Mục đích |
|---|---|
| Reconciliation run ID | Nhận diện lần chạy |
| Rule ID/version | Biết quy tắc nào được áp dụng |
| Source A/B and snapshot ID | Truy vết dữ liệu đầu vào |
| Legal entity/ledger/period | Phạm vi |
| Account/domain/dimension | Nhóm đối chiếu |
| Source key/target key | Định danh record |
| Amount A/Amount B | Giá trị hai bên |
| Variance | Chênh lệch theo quy ước |
| Match status | Matched, timing, unmatched, ambiguous… |
| Root cause/category | Phân loại lỗi |
| Owner/due date/SLA | Trách nhiệm |
| Evidence/approval | Bằng chứng và quyết định |
| Last updated/closed at | Theo dõi tiến độ |

### 14.3. KPI reconciliation

- Tỷ lệ record matched theo count và value.
- Giá trị variance chưa giải thích.
- Số exception theo tuổi khoản và materiality.
- Thời gian trung bình từ phát hiện đến đóng.
- Số variance lặp lại theo root cause.
- Số direct journal vào control account.
- Số interface batch lỗi/duplicate/late.
- Tỷ lệ report có lineage và owner đầy đủ.

Không chỉ dùng tỷ lệ matched theo giá trị: một record lớn có thể che hàng nghìn record nhỏ bị thiếu. Cần theo dõi cả count, value và loại ngoại lệ.

## 15. Viết yêu cầu báo cáo để có thể nghiệm thu

### 15.1. Report specification

Mỗi báo cáo cần một tài liệu đặc tả tối thiểu:

1. Report ID, tên, mục đích và người dùng.
2. Câu hỏi nghiệp vụ mà báo cáo trả lời.
3. Owner nghiệp vụ và data owner.
4. Định nghĩa từng chỉ tiêu/measure.
5. Grain, dimensions và khóa drill-down.
6. Nguồn dữ liệu, bảng/view/API và lineage.
7. Filter, trạng thái bao gồm/loại trừ và cutoff.
8. Currency, UoM, sign convention và rounding.
9. Tần suất, lịch chạy và SLA sẵn sàng dữ liệu.
10. Quy tắc đối chiếu, tolerance và exception.
11. Quyền xem, export và phạm vi dữ liệu.
12. Tiêu chí nghiệm thu, test data và bằng chứng.

### 15.2. Ví dụ đặc tả báo cáo AR aging

| Thuộc tính | Yêu cầu |
|---|---|
| Report ID | FIN-AR-AGING |
| Mục đích | Theo dõi khoản phải thu còn mở theo khách hàng và tuổi nợ |
| Owner | AR Manager |
| Grain | Một dòng cho mỗi open invoice/installment |
| Source | AR subledger, payment application, credit note, customer master |
| Cutoff | Posting date/as-of date do người dùng chọn |
| Dimensions | Legal entity, customer, invoice, currency, due date, collector |
| Measure | Original amount, applied, residual, overdue days, aging bucket |
| Exclusion | Invoice draft/void; quy tắc cho disputed/credit balance được ghi rõ |
| Reconciliation | Tổng residual theo account/company/currency so với GL AR control |
| Drill-down | Invoice, receipt/application, credit note và posting document |
| Security | Scope theo legal entity/role; export nhạy cảm có kiểm soát |
| Frequency | Hằng ngày và tại close |
| Acceptance | Count/value, due date, currency và GL tie-out đạt |

### 15.3. Ví dụ đặc tả báo cáo tồn kho

| Thuộc tính | Yêu cầu |
|---|---|
| Report ID | INV-STOCK-RECON |
| Mục đích | Đối chiếu quantity theo vị trí giữa ERP và WMS |
| Owner | Inventory Controller |
| Grain | Item + plant + location + lot/serial + stock status |
| Source | ERP inventory subledger và WMS snapshot |
| Cutoff | Cùng timestamp và timezone đã thống nhất |
| Measure | On-hand, reserved, blocked, in-transit quantity |
| UoM | Base UoM và conversion rule |
| Reconciliation | Exact quantity match; timing item có movement reference |
| Drill-down | Material document, transfer, delivery, interface log |
| Security | Theo plant/warehouse được giao |
| Acceptance | Không có sai item/location/lot; variance có owner và giải thích |

### 15.4. Không để định nghĩa chỉ tiêu nằm trong code

Business owner cần duyệt logic measure và filter. Nếu định nghĩa chỉ tồn tại trong SQL/BI expression mà không có tài liệu, thay đổi nhân sự hoặc nâng cấp có thể làm chỉ tiêu đổi nghĩa mà không ai nhận ra. Lưu version định nghĩa, người duyệt và ngày hiệu lực.

## 16. Quy trình đối chiếu trong kỳ và kỳ đóng

### 16.1. Đối chiếu trong ngày

Các giao dịch có rủi ro cao nên được kiểm soát hằng ngày:

- Bank statement với payment/receipt.
- Interface batch và số dòng gửi/nhận.
- Cash application và unapplied cash.
- Shipment/receipt và inventory movement.
- Payment run và trạng thái bank response.

Mục tiêu là phát hiện lỗi sớm, không đợi đến cuối tháng.

### 16.2. Đối chiếu định kỳ

Hằng tuần hoặc theo chu kỳ nghiệp vụ:

- AR/AP aging và exception.
- GR/IR và invoice mismatch.
- Inventory/WMS variance.
- Retention, advances và suspense.
- Revenue/order/delivery reconciliation.

Tần suất phải phù hợp khối lượng, rủi ro và thời gian xử lý thực tế.

### 16.3. Month-end close

Một trình tự tham chiếu:

1. Chốt cutoff và thông báo freeze window.
2. Hoàn tất interface/batch theo lịch.
3. Xác nhận các subledger đã post đến cutoff.
4. Đối chiếu subledger với GL.
5. Đối chiếu ngân hàng và nguồn ngoài.
6. Rà soát journal trực tiếp vào control account.
7. Phân tích variance và timing items.
8. Đóng exception hoặc phê duyệt reconciling items còn mở.
9. Finance Controller review và ký.
10. Khóa kỳ theo quy trình và lưu snapshot/evidence.

### 16.4. Reconciling item qua kỳ

Nếu một chênh lệch được chuyển sang kỳ sau, phải có:

- Số dư và currency.
- Nguồn phát sinh và reference.
- Nguyên nhân và lý do chưa đóng.
- Owner và due date.
- Bằng chứng đã kiểm tra.
- Ngày kỳ vọng tất toán.
- Người reviewer chấp thuận chuyển kỳ.

Không copy nguyên danh sách variance kỳ trước mà không xác nhận trạng thái hiện tại. Mỗi kỳ phải chứng minh item còn tồn tại, đã giảm, đã đóng hoặc được thay bằng item mới.

### 16.5. Báo cáo đã phát hành và restatement

Nếu báo cáo đã chốt bị thay đổi do journal hồi tố hoặc sửa mapping, phải xác định:

- Báo cáo nào bị ảnh hưởng.
- Lý do và kỳ áp dụng.
- Số liệu cũ và số liệu mới.
- Ai phê duyệt restatement.
- Có cần phát hành lại hay chỉ ghi chú.
- Version report và snapshot dữ liệu.

Không âm thầm thay số liệu của báo cáo đã ký mà không lưu phiên bản.

## 17. Data governance và trách nhiệm đối chiếu

### 17.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Report owner | Định nghĩa mục đích, chỉ tiêu và người dùng |
| Data owner | Chịu trách nhiệm chất lượng và quyền sử dụng dữ liệu domain |
| Source system owner | Đảm bảo nguồn và interface cung cấp dữ liệu đúng |
| Subledger owner | Đảm bảo chi tiết nghiệp vụ, trạng thái và posting |
| GL/Finance owner | Đảm bảo số dư, account mapping và close |
| Reconciliation preparer | Chạy rule, phân tích và đề xuất xử lý |
| Independent reviewer | Kiểm tra kết quả, variance và evidence |
| Exception owner | Xử lý root cause trong SLA |
| IT/BI owner | Duy trì pipeline, report logic, lineage và availability |

### 17.2. Người lập và người review

Người lập đối chiếu không nên tự phê duyệt mọi điều chỉnh trọng yếu mà họ đề xuất. Với variance ảnh hưởng tài chính, cần reviewer độc lập và approver đúng thẩm quyền. Nếu nhóm nhỏ, dùng kiểm soát bù trừ có bằng chứng.

### 17.3. Data quality dimensions

Kiểm tra:

- Completeness: đủ record và trường bắt buộc.
- Accuracy: giá trị đúng so với nguồn.
- Validity: dữ liệu hợp lệ theo rule.
- Consistency: nhất quán giữa hệ thống.
- Uniqueness: không trùng khóa/giao dịch.
- Timeliness: dữ liệu đến đúng hạn.
- Referential integrity: khóa tham chiếu tồn tại.

Một báo cáo có đủ dòng nhưng sai customer là lỗi accuracy/consistency; có hai dòng do duplicate là lỗi uniqueness; thiếu feed ngân hàng là completeness/timeliness.

### 17.4. Quyền truy cập báo cáo

Báo cáo reconciliation có thể chứa dữ liệu nhạy cảm:

- Customer/vendor bank details.
- Giá mua, biên lợi nhuận và điều khoản.
- Payroll, employee ID và thông tin cá nhân.
- Tax IDs, số hóa đơn và hồ sơ hợp đồng.

Cần phân quyền view, drill-down, export và sửa/đóng exception riêng. Người xem báo cáo tổng hợp không mặc nhiên được xem dữ liệu cá nhân hoặc tải toàn bộ file nguồn.

## 18. Kiến trúc dữ liệu, pipeline và vận hành báo cáo

### 18.1. Nguồn trực tiếp hay data warehouse

Có thể xây báo cáo từ:

- ERP operational reports.
- Subledger/GL query hoặc reporting view.
- Data warehouse/lakehouse.
- BI semantic model.
- Integration/reconciliation service.

Lựa chọn dựa trên freshness, khối lượng, độ phức tạp, bảo mật và nhu cầu audit. Với số liệu tài chính chốt kỳ, phải kiểm soát snapshot, version và lineage; không chỉ dựa vào dashboard cache không rõ thời điểm.

### 18.2. Pipeline và control totals

Mỗi lần extract/load nên lưu:

- Source batch ID và target load ID.
- Timestamp bắt đầu/kết thúc.
- Record count và amount/count control totals.
- Hash/checksum hoặc file reference.
- Schema version.
- Transformation version.
- Rejected/duplicate records.
- Status và retry count.

Control total giúp phát hiện thiếu/trùng ở cấp batch nhưng phải kết hợp record-level match để phát hiện sai partner/account/period.

### 18.3. Late-arriving data và replay

Khi dữ liệu đến muộn:

- Xác định event time và ingestion time.
- Quyết định đưa vào kỳ hiện tại hay điều chỉnh kỳ trước.
- Ghi late-arrival flag và source reference.
- Replay phải idempotent.
- Báo cáo đã phát hành cần version/restatement nếu số liệu thay đổi.

Không đưa sự kiện phát sinh sau cutoff vào snapshot cũ chỉ vì nó đến trước khi báo cáo được tạo.

### 18.4. Availability và hiệu năng

Đặc tả SLA:

- Thời điểm dữ liệu phải sẵn sàng.
- Thời gian chạy báo cáo.
- Thời gian xử lý exception.
- Cửa sổ bảo trì và dependency.
- Cơ chế retry/alert khi pipeline lỗi.
- Kế hoạch phục hồi và rerun.

Nếu nguồn chưa hoàn tất, báo cáo phải hiển thị trạng thái incomplete/stale; không trình bày số liệu như đã hoàn chỉnh.

### 18.5. Snapshot và auditability

Đối chiếu quan trọng nên giữ snapshot bất biến hoặc có version:

- Input dataset/version.
- Report parameters và filters.
- Rule version.
- Output file/report run ID.
- User và timestamp.
- Exception list và approval.

Điều này cho phép tái lập kết quả đã ký sau khi dữ liệu hiện tại thay đổi.

## 19. Triển khai yêu cầu đối chiếu trong dự án ERP

### 19.1. Discovery

- Inventory báo cáo hiện tại và người sử dụng.
- Xác định nguồn dữ liệu và nguồn có thẩm quyền.
- Liệt kê subledger, GL accounts và hệ thống ngoài.
- Thu thập định nghĩa chỉ tiêu và lịch close.
- Xác định rủi ro, báo cáo pháp định và báo cáo quản trị.

### 19.2. Design

- Chuẩn hóa report catalog và metric definitions.
- Thiết kế khóa, grain, dimensions và mapping.
- Xác định reconciliation rules và tolerance.
- Thiết kế exception workflow, owner và SLA.
- Xác định security, audit, lineage và snapshot.

### 19.3. Build/configure

- Tạo view, report, interface và data model.
- Cấu hình account mapping và dimensions.
- Tạo reconciliation jobs/dashboard.
- Thiết lập alerts, roles và approval.
- Lưu rule/version và tài liệu vận hành.

### 19.4. Rehearsal và cutover

- Chạy đối chiếu trên snapshot nguồn/đích.
- Kiểm tra control totals và record-level match.
- Phân loại timing, mapping, missing, duplicate và posting variance.
- Sửa nguyên nhân gốc và chạy lại.
- Chốt cutoff, batch ID và report version.
- Owner ký biên bản trước khi mở hệ thống.

### 19.5. Hypercare và bàn giao

- Theo dõi variance và late interface.
- Rà soát exception aging và SLA.
- Kiểm tra report performance/freshness.
- Bàn giao owner và runbook.
- Chuyển lỗi lặp lại thành cải tiến data quality hoặc mapping rule.

## 20. Ma trận kiểm thử SIT/UAT

| Test ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| REC-01 | AR subledger với GL control account | Tổng khớp theo legal entity, ledger, currency và cutoff |
| REC-02 | AR aging với invoice/open items | Đúng customer, invoice, due date và residual |
| REC-03 | Unapplied receipt | Không tự trừ open invoice khi chưa apply |
| REC-04 | AP subledger với GL | Đúng vendor, invoice và control balance |
| REC-05 | Payment ACK nhưng chưa có statement debit | Không đánh dấu invoice paid chỉ vì ACK |
| REC-06 | WMS snapshot lệch cutoff với ERP | Timing item có movement reference và owner |
| REC-07 | Inventory quantity theo item/location/lot | Phát hiện sai location/lot dù tổng quantity khớp |
| REC-08 | Inventory valuation với GL | Khớp valuation/account mapping |
| REC-09 | Fixed asset register với GL | Gross cost, accumulated depreciation và NBV đúng |
| REC-10 | Bank statement import lại | Không tạo duplicate statement line |
| REC-11 | Journal trực tiếp vào control account | Xuất hiện trong exception/direct posting report |
| REC-12 | Khác currency/rate date | Variance được giải thích theo rate rule |
| REC-13 | Khác legal entity hoặc ledger | Bị phát hiện scope mismatch |
| REC-14 | Duplicate invoice/source record | Phát hiện duplicate theo business key |
| REC-15 | Late-arriving event sau cutoff | Không sửa snapshot cũ âm thầm |
| REC-16 | Report join một invoice với nhiều delivery lines | Không nhân đôi amount |
| REC-17 | Tolerance vượt ngưỡng | Exception được mở và có owner |
| REC-18 | Timing item quá SLA | Escalation đúng owner |
| REC-19 | Người không có quyền export dữ liệu nhạy cảm | Export bị từ chối và log được ghi |
| REC-20 | Report run cùng tham số và snapshot version | Có thể tái lập kết quả |
| REC-21 | Reconciliation variance đã điều chỉnh | Chạy lại và có reviewer xác nhận |
| REC-22 | Report đã ký bị thay đổi do backdated journal | Tạo version/restatement có audit |

### 20.1. Test data

Chuẩn bị:

- AR/AP invoice, payment, credit note và unapplied cash.
- GL journal tự động và journal trực tiếp vào control account.
- Inventory movement, transfer, lot/serial, UoM và stock status.
- Asset acquisition, depreciation, disposal.
- Bank statement matched, unmatched, duplicate và returned.
- External feed thiếu dòng, gửi trùng, đến muộn và sai mapping.
- Currency/rate khác nhau và số tiền làm tròn.
- Record đúng/sai legal entity, account và partner.

### 20.2. Tiêu chí nghiệm thu

1. Report specification có owner, định nghĩa, scope và lineage.
2. Mỗi chỉ tiêu trọng yếu có nguồn có thẩm quyền.
3. Reconciliation rule có khóa, cutoff, currency, sign và tolerance.
4. Có đối chiếu record-level và aggregate-level.
5. Variance được phân loại, có owner, SLA và evidence.
6. Subledger với GL khớp hoặc có reconciling items được phê duyệt.
7. External system mismatch được giải thích bằng timing/mapping/source evidence.
8. Có thể drill-down và tái lập report run.
9. Quyền view/export và audit được kiểm thử.
10. Finance và business owner ký xác nhận kết quả.

## 21. Tình huống tổng hợp: báo cáo AR, AP và dữ liệu ngân hàng

### 21.1. Bối cảnh giả định

Công ty An Phú chốt tháng 06/2027 cho pháp nhân VN01, VND, ledger chính. Báo cáo AR cho thấy số dư cuối kỳ 35 triệu; AP là 55 triệu. Finance cần xác nhận báo cáo aging với subledger và GL, đồng thời kiểm tra receipt/payment với sao kê ngân hàng.

### 21.2. Đối chiếu AR

Dữ liệu kỳ:

| Thành phần | Số tiền (triệu VND) | Chiều tác động đến AR |
|---|---:|---|
| Opening AR | 20 | +20 |
| Invoice đã post | 150 | +150 |
| Credit note đã post | 10 | -10 |
| Receipt đã apply | 120 | -120 |
| Write-off đã duyệt/post | 5 | -5 |
| **Closing AR** | **35** | |

Phép tính:

\[
20 + 150 - 10 - 120 - 5 = 35
\]

AR subledger chi tiết:

| Customer | Invoice | Due date | Residual |
|---|---|---|---:|
| CUS-01 | INV-101 | 15/06/2027 | 20 |
| CUS-01 | INV-102 | 30/06/2027 | 5 |
| CUS-02 | INV-203 | 15/07/2027 | 10 |
| **Tổng** | | | **35** |

GL AR control account cũng là 35 triệu tại cùng cutoff. Báo cáo aging phải thể hiện đúng ba open items, customer, due date và residual. Một receipt 8 triệu chưa phân bổ được báo cáo riêng ở unapplied receipt; không trừ khỏi AR 35 triệu khi chưa có application.

### 21.3. Phát hiện journal trực tiếp vào AR control account

Giả sử GL report thực tế hiển thị 37 triệu, trong khi AR subledger và aging đều là 35 triệu. Điều tra phát hiện một journal thủ công Nợ AR control account 2 triệu, không có customer/open item reference.

Variance theo quy ước:

\[
\text{GL} - \text{Subledger} = 37 - 35 = +2
\]

Không điều chỉnh aging thêm 2 triệu để làm cho hai báo cáo khớp. Cần xác định journal có căn cứ không, ai tạo/post, đúng kỳ và đúng account không. Nếu đây là lỗi post trực tiếp vào control account, xử lý theo quy trình correction/reversal được duyệt và ghi nhận customer-level detail nếu thực sự có nghĩa vụ phải thu. Nếu journal hợp lệ theo policy, cần có giải thích và cách trình bày được Finance owner phê duyệt.

### 21.4. Đối chiếu AP

Dữ liệu AP:

| Thành phần | Số tiền (triệu VND) |
|---|---:|
| Opening AP | 40 |
| Invoice đã post | 100 |
| Memo giảm AP | -5 |
| Payment đã apply | -80 |
| **Closing AP** | **55** |

AP subledger:

| Vendor | Invoice | Residual |
|---|---|---:|
| SUP-01 | INV-501 | 30 |
| SUP-02 | INV-702 | 25 |
| **Tổng** | | **55** |

GL AP control account phải khớp 55 triệu theo cùng scope. Payment chỉ gửi đi hoặc nhận ACK nhưng chưa có bằng chứng phù hợp không được trừ khỏi AP. Nếu statement đã ghi nợ nhưng ERP chưa import, đó là unmatched/timing item có reference và owner.

### 21.5. Đối chiếu ngân hàng

Sao kê có:

| Bank reference | Chiều | Amount | ERP reference | Trạng thái |
|---|---|---:|---|---|
| BK-1001 | Debit | 80 | Payment batch PB-06 | Matched với AP applications |
| BK-1002 | Credit | 8 | Chưa có invoice application | Unapplied receipt |

BK-1001 đã được áp dụng vào AP open items và là một phần của payment 80 triệu trong phép tính AP. BK-1002 là receipt 8 triệu đã vào ngân hàng nhưng chưa xác định invoice/customer; phải theo dõi riêng và không tự giảm AR. Tổng debit/credit sao kê cần đối chiếu theo tài khoản và ngày; không dùng net amount để che một dòng debit hoặc credit bị thiếu.

### 21.6. Kết luận và bằng chứng

- AR subledger và aging: 35 triệu, ba open items.
- GL AR thực tế 37 triệu: variance +2 triệu do journal direct-to-control cần điều tra.
- AP subledger và GL: 55 triệu sau khi xác nhận payment application 80 triệu.
- BK-1001: debit 80 triệu đã match.
- BK-1002: credit 8 triệu là unapplied receipt, chưa được phân bổ.
- Báo cáo chỉ được ký sau khi journal variance được xử lý hoặc được giải thích/phê duyệt, các timing/unapplied items có owner và evidence.

## 22. Bài tập tự thực hành

**Tình huống giả định:** Công ty Minh Long chốt tháng 09/2027, VND, pháp nhân ML-VN. Có các số liệu:

**AR**

- Opening AR: 50 triệu.
- Invoice đã post: 240 triệu.
- Credit note: 20 triệu.
- Receipt đã apply: 180 triệu.
- Write-off đã duyệt: 5 triệu.
- AR subledger cuối kỳ: 85 triệu.
- GL AR control account: 85 triệu.
- Có thêm receipt 12 triệu trên sao kê nhưng chưa xác định customer/invoice.

**AP**

- Opening AP: 30 triệu.
- Invoice đã post: 160 triệu.
- Debit/credit memo giảm AP: 10 triệu.
- Payment đã apply: 120 triệu.
- AP subledger cuối kỳ: 60 triệu.
- GL AP control account: 62 triệu do có một journal thủ công 2 triệu vào AP control account.

**Tồn kho**

- ERP ghi 500 đơn vị ở plant P1/location L01.
- WMS ghi 490 đơn vị ở P1/L01 và 10 đơn vị đang chuyển sang L02.
- Báo cáo ERP và WMS lấy snapshot lệch nhau 30 phút.

**Ngân hàng**

- Sao kê có debit 120 triệu cho payment batch PB-09.
- ERP có ACK nhận tệp PB-09 nhưng một payment instruction chưa có status cuối.
- Statement line có bank reference và value date, nhưng chưa match invoice application.

**Yêu cầu:**

1. Tính lại closing AR và giải thích vì sao receipt 12 triệu chưa được trừ khỏi AR.
2. Xác nhận AP closing và tính variance GL trừ subledger.
3. Đề xuất quy trình điều tra journal 2 triệu vào AP control account.
4. Giải thích chênh lệch tồn kho 10 đơn vị theo cutoff và movement.
5. Nêu cách xử lý debit 120 triệu khi ERP mới có ACK và payment status chưa cuối.
6. Xác định các khóa, thuộc tính và bằng chứng cần dùng cho từng đối chiếu.
7. Thiết kế exception list có owner, due date và SLA.
8. Đề xuất điều kiện để Finance ký close.

### 22.1. Gợi ý tự đối chiếu

- AR: 50 + 240 - 20 - 180 - 5 = **85 triệu**. Receipt 12 triệu chưa phân bổ không giảm AR open items; theo dõi trong unapplied receipt/clearing cho đến khi xác định và apply.
- AP: 30 + 160 - 10 - 120 = **60 triệu**. Variance GL trừ subledger = 62 - 60 = **+2 triệu**. Điều tra journal trực tiếp, reference, approver, account, kỳ và căn cứ; không tự điều chỉnh subledger.
- Inventory: hai snapshot lệch 30 phút và 10 đơn vị đang chuyển sang L02. Kiểm tra transfer order, goods issue/receipt, interface timestamp và cutoff; xác nhận tổng network và vị trí theo cùng thời điểm.
- Bank: ACK chỉ xác nhận nhận tệp; debit statement là bằng chứng dòng tiền nhưng cần match bank reference, payment instruction, account, amount, currency và invoice application. Giữ trạng thái unmatched/under investigation đến khi xác minh; không gửi lại lệnh Unknown.
- Exception list cần ghi rule ID, source/target key, amount/quantity, variance, root cause, owner, due date, SLA, action, evidence và reviewer.
- Close chỉ khi các đối chiếu trọng yếu đạt hoặc reconciling items được giải thích, có owner/approval và được Finance Controller chấp thuận; snapshot và report version được lưu.

## 23. Checklist nghiệm thu yêu cầu báo cáo và đối chiếu

### Định nghĩa và nguồn dữ liệu

- [ ] Report catalog có report ID, mục đích, owner và người dùng.
- [ ] Mỗi measure có định nghĩa, grain, filter, trạng thái và công thức.
- [ ] Source of record/evidence/operational source được phân biệt.
- [ ] Có lineage từ source record đến subledger, GL và report.
- [ ] Có khóa đối chiếu và crosswalk cho source/target ID khác nhau.

### Phạm vi và tính toán

- [ ] Legal entity, ledger, account, dimensions và cutoff khớp.
- [ ] Currency, rate type/date, UoM, sign convention và rounding được xác định.
- [ ] Có kiểm tra count, amount, quantity và record-level uniqueness.
- [ ] Join/aggregation không làm nhân đôi amount hoặc quantity.
- [ ] Tolerance có cơ sở, owner và approval; không che lỗi mapping.

### Đối chiếu và xử lý ngoại lệ

- [ ] AR/AP/Inventory/Fixed Assets/Bank và các domain liên quan có reconciliation rules.
- [ ] Subledger khớp GL control account hoặc có journal/reconciling item được giải thích.
- [ ] External system variance được phân loại timing/missing/duplicate/mapping/scope/cutoff.
- [ ] Mỗi exception có owner, due date, SLA, root cause và evidence.
- [ ] Có escalation cho item quá hạn và variance trọng yếu.
- [ ] Điều chỉnh/reversal có approval và được chạy đối chiếu lại.

### Vận hành, bảo mật và nghiệm thu

- [ ] Có lịch đối chiếu trong ngày, định kỳ và month-end close.
- [ ] Snapshot, rule version, report run ID và input batch được lưu.
- [ ] Báo cáo stale/incomplete hiển thị rõ trạng thái.
- [ ] Quyền view, drill-down, export và exception maintenance được phân tách.
- [ ] SIT/UAT có positive/negative tests, late data, duplicate và timing cases.
- [ ] Có thể tái lập kết quả báo cáo đã ký.
- [ ] Business owner, subledger owner, Finance/GL và source system owner ký đúng trách nhiệm.

**Kết quả cần đạt** là mỗi báo cáo có định nghĩa và nguồn có thẩm quyền; số liệu có thể truy từ chỉ tiêu xuống chứng từ; subledger, GL và hệ thống ngoài được đối chiếu trên cùng phạm vi và thời điểm; chênh lệch có nguyên nhân, owner, thời hạn và bằng chứng; báo cáo đã ký có thể tái lập và giải thích khi kiểm toán hoặc vận hành cần kiểm tra.
