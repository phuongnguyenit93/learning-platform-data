# Thiết kế blueprint cho quy trình mua đến thanh toán xuyên phòng ban

## 1. Mục tiêu và phạm vi

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lựa chọn giải pháp ERP, khảo sát chênh lệch, thiết kế quy trình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Blueprint quy trình mua đến thanh toán (Procure-to-Pay — P2P) mô tả cách nhu cầu mua hàng được kiểm soát từ lúc phát sinh đến khi nhà cung cấp được thanh toán và giao dịch được ghi nhận đầy đủ trên sổ cái.

Một blueprint tốt phải nối được nghiệp vụ, dữ liệu, hệ thống, vai trò, kiểm soát và bằng chứng. Nó cần chỉ ra ai tạo nhu cầu, ai phê duyệt, ai quản lý nhà cung cấp, ai nhận hàng, ai kiểm tra hóa đơn, ai lập lệnh thanh toán và ai đối chiếu ngân hàng. Các bước phải phối hợp giữa Requester, Procurement, Warehouse, Accounts Payable (AP), Treasury, Finance, Master Data, Security và nhà cung cấp.

Bài học này hướng dẫn:
- Thiết kế quy trình P2P đầu-cuối và ranh giới với các quy trình liên quan.
- Xác định vai trò, RACI, dữ liệu chủ và chứng từ.
- Thiết kế kiểm soát nhà cung cấp, purchase order, goods receipt và invoice matching.
- Xử lý invoice exception, freight, payment, bank statement và accounting.
- Xây dựng integration, trạng thái, audit trail và nguyên tắc chống duplicate.
- Chuyển blueprint thành cấu hình, test scenario, migration object và deliverable nghiệm thu.
- Áp dụng dữ liệu TM-08 của công ty thương mại TM01 để kiểm tra tính nhất quán xuyên phòng ban.

## 2. P2P là quy trình đầu-cuối

P2P không chỉ là thao tác tạo PO. Quy trình bắt đầu khi một bộ phận có nhu cầu và kết thúc khi nghĩa vụ với nhà cung cấp được thanh toán, đối chiếu và ghi nhận đúng.

Luồng chuẩn tham chiếu:

~~~mermaid
flowchart TD
    A["Nhu cầu mua / PR"] --> B["Kiểm tra ngân sách và phê duyệt"]
    B --> C["Chọn / xác minh nhà cung cấp"]
    C --> D["PO và lịch giao"]
    D --> E["Nhận hàng / GR"]
    E --> F["Nhận hóa đơn"]
    F --> G["PO-GR-Invoice matching"]
    G --> H{"Khớp và được duyệt?"}
    H -->|Có| I["Ghi nhận AP"]
    H -->|Không| J["Hold / xử lý ngoại lệ"]
    J --> G
    I --> K["Payment proposal"]
    K --> L["Maker-checker approval"]
    L --> M["Gửi ngân hàng / xác nhận"]
    M --> N["Bank reconciliation"]
    N --> O["GL / close / reporting"]
~~~

Một giao dịch có thể đi qua ERP, cổng nhà cung cấp, OCR, WMS, middleware, ngân hàng và hệ thống kế toán. Blueprint phải xác định hệ thống nào là nguồn chuẩn cho từng đối tượng và trạng thái cuối.

## 3. Phạm vi và ranh giới với quy trình khác

P2P chính gồm:
1. Demand/request và purchase requisition.
2. Supplier onboarding và master data.
3. Sourcing, quotation và supplier selection.
4. Purchase order và schedule.
5. Goods receipt/service entry.
6. Supplier invoice và matching.
7. AP posting, due date và open item.
8. Payment proposal, approval và execution.
9. Bank reconciliation, GL và period close.

Các quy trình có giao diện với P2P:
- Inventory/Warehouse nhận hàng và quản lý vị trí, lot, status.
- Costing phân bổ landed cost và giá trị tồn kho.
- O2C sử dụng tồn khả dụng và có thể phát sinh customer return.
- Treasury quản lý dòng tiền, ngân hàng và payment.
- R2R quản lý GL, accrual, reconciliation và close.
- Intercompany có thể phát sinh giao dịch giữa các pháp nhân.

Phải ghi rõ ranh giới. Khách hàng trả hàng là luồng O2C/returns, không tự động là nhà cung cấp nhận hàng trả lại. Cước mua đầu vào được vốn hóa theo chính sách landed cost; cước giao cho khách là chi phí bán hàng. Không gộp hai loại cước.

## 4. Nguyên tắc thiết kế blueprint

- **End-to-end ownership:** một Process Owner chịu trách nhiệm luồng P2P tổng thể, có owner theo từng miền.
- **Control by design:** phê duyệt, matching, SoD và audit được thiết kế ngay trong quy trình.
- **One source of truth:** mỗi đối tượng có hệ thống nguồn chuẩn và khóa định danh ổn định.
- **No duplicate side effect:** retry không được tạo thêm PO, GR, invoice, payment hoặc bank posting.
- **Exception by workflow:** sai lệch được giữ lại với reason, owner và deadline.
- **Traceability:** PR, PO, GR, invoice, payment và statement có liên kết.
- **Role-based access:** người dùng chỉ thao tác trong phạm vi pháp nhân, site và nhiệm vụ.
- **Reconciliation:** tổng hợp phải khớp chi tiết theo vendor, document, currency và account.
- **Configurable policy:** tolerance, approval threshold và payment rule phải do doanh nghiệp phê duyệt.
- **Operational readiness:** quy trình có runbook, monitoring, owner và hỗ trợ sau go-live.

## 5. Các bên tham gia và trách nhiệm chính

| Nhóm | Trách nhiệm trong P2P |
|---|---|
| Requester/Business Unit | Nêu nhu cầu, thông số, thời điểm cần và cost object. |
| Budget Owner | Kiểm tra ngân sách và phê duyệt yêu cầu. |
| Procurement/Buyer | Sourcing, chọn NCC, tạo PO và quản lý cam kết mua. |
| Supplier Master Data | Xác minh và quản lý hồ sơ nhà cung cấp. |
| Warehouse/Receiving | Kiểm đếm, kiểm tra chất lượng và ghi GR. |
| AP Accountant | Nhận hóa đơn, match, xử lý exception và ghi AP. |
| Treasury/Payment Maker | Lập payment proposal và gửi lệnh theo quyền. |
| Payment Approver | Duyệt lệnh thanh toán độc lập. |
| Finance Controller | Kiểm soát hạch toán, đối chiếu và khóa kỳ. |
| IT/Application/Integration | Cấu hình, interface, vận hành và giám sát. |
| Security/IAM | Quản lý quyền, SoD, service account và audit. |
| Supplier | Gửi báo giá, giao hàng, hóa đơn và thông tin liên quan. |

Không để một người vừa tạo nhà cung cấp, thay tài khoản ngân hàng, duyệt thay đổi và phát hành payment mà không có kiểm soát độc lập.

## 6. RACI tham chiếu xuyên phòng ban

| Hoạt động | Requester | Budget Owner | Buyer | Purchasing Manager | Master Data Maker | Master Data Verifier | Warehouse | AP | Treasury Maker | Payment Approver / Finance Controller |
|---|---|---|---|---|---|---|---|---|---|---|
| Tạo PR | A/R | I | C | I | I | I | I | I | I | C |
| Duyệt nhu cầu/ngân sách | R | A | C | I | I | I | I | I | I | C |
| Tạo/cập nhật hồ sơ NCC | C | I | C | I | R | A | I | C | I | C |
| Tạo PO | C | C | R | A | I | C | I | I | I | C |
| Nhận hàng/GR | I | I | C | I | I | I | A/R | I | I | C |
| Invoice matching | I | I | C | I | I | C | C | A/R | I | C |
| Payment proposal | I | I | I | I | I | I | I | C | A/R | C |
| Payment approval | I | I | I | I | I | I | I | C | R | A |
| Bank reconciliation | I | I | I | I | I | I | I | C | R | A |
| Period close | I | I | C | I | I | I | C | R | C | A |

RACI chính thức phải chỉ định một Accountable cho mỗi hoạt động và được điều chỉnh theo cơ cấu doanh nghiệp. Finance Controller không thay thế Budget Owner trong phê duyệt nhu cầu; Treasury không tự phê duyệt payment do mình lập.

## 7. Supplier onboarding và kiểm soát trùng

Supplier master là điểm kiểm soát quan trọng vì sai đối tượng hoặc sai tài khoản ngân hàng có thể dẫn đến thanh toán nhầm.

Blueprint cần:
- Thu thập mã đăng ký, tên pháp lý, địa chỉ, mã số thuế và hồ sơ liên quan.
- Kiểm tra trùng theo registration ID, tax ID, tên, địa chỉ và các thuộc tính định danh.
- Xác minh tài khoản ngân hàng qua kênh liên hệ đã đăng ký, không dựa vào email đổi tài khoản đơn lẻ.
- Tách người đề nghị, người xác minh và người phê duyệt.
- Ghi ngày xác minh, người thực hiện và bằng chứng.
- Dùng trạng thái New, Pending Verification, Approved, Blocked và Inactive.
- Không cấp mã mới khi hồ sơ trùng chưa được làm rõ.
- Lưu lịch sử thay đổi và audit.

Trong TM-08, NCC-08 có mã đăng ký DK08 và tài khoản thử TK08. Hồ sơ NCC-88 có cùng DK08 nhưng khai tài khoản khác; phải đưa sang xác minh, không tự cấp mã mới hoặc dùng tài khoản mới. Người đề nghị không được tự xác minh hoặc tự duyệt thay đổi.

## 8. Thay đổi tài khoản nhà cung cấp và hold

Thay đổi bank detail cần một workflow riêng:
1. Nhà cung cấp gửi yêu cầu theo kênh được công nhận.
2. Master Data kiểm tra hồ sơ và xác minh qua đầu mối đã đăng ký.
3. Người độc lập kiểm tra bằng chứng và phê duyệt.
4. Hệ thống ghi version, thời điểm hiệu lực và audit.
5. Treasury xác nhận payment instruction dùng đúng tài khoản được duyệt.

Nếu nghi ngờ gian lận, có thể khóa mua mới ở cấp đối tác và khóa thanh toán độc lập. Phải phân biệt:
- **Supplier-wide procurement hold:** ngăn tạo đơn mua mới.
- **Existing PO exception:** PO cũ được tiếp tục nếu người có thẩm quyền duyệt.
- **Payment hold:** ngăn thanh toán cho đến khi thông tin được xác minh.
- **Invoice-specific hold:** chỉ giữ một hóa đơn có sai lệch, không nhất thiết khóa toàn bộ nhà cung cấp.

Trong TM-08, HOLD-08 ngày 05/06 chặn đơn mua mới 10 chiếc nhưng giữ 40 chiếc còn mở của PO-08. Trưởng mua duyệt nhận nốt PO cũ, không mở quyền đặt mới. Kế toán khóa thanh toán độc lập đến khi kiểm soát viên xác minh qua đầu mối đăng ký ngày 16/06. Đề nghị đổi tài khoản bị bác; tiếp tục dùng TK08 đã xác minh. Người đề nghị không được tự gỡ khóa.

Sau khi hoàn tất PO-08, đối chiếu công nợ NCC-08 trước khi ngừng sử dụng hồ sơ theo quyết định của doanh nghiệp; giữ nguyên lịch sử PO, GR, invoice, payment và thay đổi master data. Không xóa hồ sơ có giao dịch lịch sử.

## 9. Purchase Requisition và kiểm soát nhu cầu

PR cần có:
- Requester và department.
- Công ty/pháp nhân, site và cost center.
- Item/service, specification và UOM.
- Quantity, required date và delivery location.
- Budget/capex/opex classification.
- Suggested supplier nếu có, kèm lý do.
- Contract/framework reference.
- Approval path và trạng thái.

Kiểm tra duplicate demand, ngân sách, tồn khả dụng, hợp đồng khung và nhu cầu đã có PO. Người duyệt phải nhìn được tổng giá trị và cam kết đã tồn tại.

Trong TM-08, PR-08 được duyệt ngày 01/06 cho 100 chiếc HH-08. Lịch giao yêu cầu 60 chiếc ngày 04/06 và 40 chiếc ngày 06/06. Nhu cầu thử mua thêm 10 chiếc trong thời gian HOLD-08 phải bị chặn; không được tạo PO thay thế song song. Chỉ trong nhánh riêng, sau khi xác nhận chưa có đơn mua thay thế, nhu cầu mới mới được chuyển sang NCC-09.

## 10. Sourcing và lựa chọn nhà cung cấp

Với mua hàng có cạnh tranh hoặc rủi ro cao, lưu:
- RFQ và phiên bản specification.
- Báo giá, hiệu lực và điều kiện giao hàng.
- Giá, thuế, cước, lead time và chất lượng.
- Supplier qualification và conflict-of-interest declaration.
- Scoring, lý do chọn và phê duyệt ngoại lệ.
- Contract, SLA và điều khoản thanh toán.

Không chỉ chọn theo giá thấp nhất. Đánh giá tổng landed cost, khả năng giao đúng hạn, chất lượng, rủi ro nguồn cung và điều kiện thanh toán.

Nếu mua theo hợp đồng đã duyệt, PR/PO cần tham chiếu contract và kiểm tra giá/điều khoản so với hiệu lực hợp đồng.

## 11. Purchase Order và lịch giao

PO là cam kết mua có kiểm soát. PO line cần:
- PO number, vendor, company code và purchasing organization.
- Item/service, UOM, quantity, unit price và currency.
- Tax/condition theo policy.
- Plant, warehouse, location hoặc service recipient.
- Delivery schedule/split quantity.
- Payment terms, incoterms và freight terms.
- Account assignment, cost center/project/asset nếu phù hợp.
- Approval status, version và change history.

TM-08 tại công ty TM01, kho K01: PO-08 ngày 02/06 đặt 100 chiếc HH-08 từ NCC-08, đơn giá 100.000 đồng, tổng 10.000.000 đồng. PO có hai đợt: 60 chiếc ngày 04/06 và 40 chiếc ngày 06/06. Lịch giao từng đợt phải được lưu riêng để đo đúng hạn và quản lý phần còn mở.

## 12. Quản lý thay đổi PO và phần còn mở

Khi thay đổi quantity, price, date hoặc supplier:
- Xác định ai yêu cầu và lý do.
- So sánh version trước/sau.
- Kiểm tra tác động ngân sách và hợp đồng.
- Duyệt lại theo ngưỡng.
- Gửi change confirmation cho NCC.
- Cập nhật lịch nhận và cam kết.
- Giữ lịch sử giao dịch đã nhận và hóa đơn đã match.

Không sửa ngược PO để làm cho invoice đã nhận trở nên khớp mà không có change approval. Sau khi GR-81 nhận 60, PO-08 còn mở 40; HOLD-08 không xóa phần cam kết này.

## 13. Goods receipt và kiểm soát kho

Receiving cần đối chiếu:
- PO và schedule line.
- Item, UOM, quantity và condition.
- Supplier delivery note.
- Lot/serial/batch và expiry nếu áp dụng.
- Handling unit, warehouse và storage location.
- Quality inspection và stock status.
- Actual receipt timestamp và người nhận.

Chỉ ghi nhận số thực nhận. Nếu giao một phần, phần còn lại giữ trạng thái open. Không tạo GR chỉ dựa trên ASN hoặc hóa đơn nếu hàng chưa được nhận theo chính sách.

TM-08:
- GR-81 ngày 04/06 nhận 60 chiếc lô L8 vào HU-81, vị trí A01.
- GR-82 ngày 07/06 nhận 40 chiếc cùng lô vào HU-82, vị trí A02.
- Cả hai đợt đều đạt chất lượng.
- Đợt đầu đúng hạn; đợt hai trễ một ngày. Tỷ lệ giao đúng hạn theo số chiếc là 60/100 = 60%.

## 14. Inventory event và chống ghi nhận trùng

Máy quét hoặc WMS có thể gửi lại cùng một tác vụ khi timeout. Blueprint phải dùng event ID, business key, source document và idempotency để một sự kiện chỉ tạo một movement.

Trong luồng liên quan TM-08, DL-82 xuất 25 chiếc từ A02. Máy quét gửi lại cùng tác vụ; lần nhận thứ hai phải được nhận diện là duplicate, không trừ tồn lần nữa. Kiểm tra source event, movement document và quantity tại ERP/WMS trước khi retry.

Không xóa queue để xử lý nhanh. Message phải có trạng thái Received, Processing, Posted, Rejected, Duplicate hoặc Unknown và cơ chế inquiry/replay được kiểm soát.

## 15. Supplier invoice intake

Hóa đơn nhà cung cấp có thể đến qua e-invoice, EDI, portal, email được kiểm soát hoặc nhập thủ công. Bất kể kênh nào, cần:
- Gắn supplier ID và invoice number.
- Kiểm tra trùng theo supplier, invoice number, company code và giá trị theo rule.
- Lưu invoice date, received date, currency và due date.
- Nhận diện PO/GR hoặc service entry tham chiếu.
- Kiểm tra tax, unit price, quantity và charge.
- Lưu file gốc, trạng thái xác thực và audit.
- Không post trước khi hoàn thành kiểm soát bắt buộc.

Invoice ID từ nguồn và internal document ID phải được liên kết. File được nhận hoặc ACK không có nghĩa AP đã ghi nhận.

## 16. Three-way match: PO, GR và invoice

Three-way match đối chiếu:
1. **PO:** doanh nghiệp đã đặt gì, số lượng và giá nào được duyệt.
2. **GR:** thực tế đã nhận bao nhiêu và ở trạng thái nào.
3. **Invoice:** nhà cung cấp đang yêu cầu thanh toán bao nhiêu.

Các chiều kiểm tra:
- Supplier và company code.
- PO/line reference.
- Item/service và UOM.
- Quantity invoiced so với quantity received/accepted.
- Unit price so với PO.
- Amount, currency và tax.
- Freight/discount/other charge.
- Duplicate invoice và prior posting.
- Tolerance theo policy.
- Payment block và reason.

Chỉ các dòng đủ điều kiện mới được post hoặc chuyển phê duyệt. Sai lệch phải được giữ ở trạng thái blocked/exception với người xử lý.

## 17. Nhánh thử hóa đơn sai số lượng và duplicate

Nhánh riêng trong TM-08 kiểm tra dung sai số lượng bằng 0 và đơn giá 100.000 đồng/chiếc:
- PO/GR hợp lệ cho IV-81 là 60 chiếc, trị giá 6.000.000 đồng.
- Bản nháp 61 chiếc vượt một chiếc, tương ứng 100.000 đồng; phải giữ lại để xử lý sai lệch.
- Chỉ ghi nhận bản đúng 60 chiếc.
- Chặn bản trùng cùng nhà cung cấp, số hóa đơn và giá trị.

Đây là invoice-specific hold, độc lập với HOLD-08 cấp nhà cung cấp. Không thay đổi PO/GR hoặc tự sửa hóa đơn để ép khớp. Nhánh thử này được reset độc lập, không cộng thêm 61 chiếc hoặc 100.000 đồng vào ca chính.

## 18. AP posting và quản lý open item

Sau khi invoice được match và phê duyệt:
- Ghi AP open item theo supplier, invoice, due date, currency và amount.
- Ghi reconciliation account và GL theo cấu hình.
- Lưu payment terms, baseline date và discount date.
- Gắn payment block nếu có lý do.
- Liên kết PO, GR và invoice.
- Đảm bảo reversal/credit memo tham chiếu chứng từ gốc.

Trong ca chính, IV-81 là 6.000.000 đồng cho 60 chiếc; IV-82 là 4.000.000 đồng cho 40 chiếc. Tổng công nợ mua hàng NCC-08 là 10.000.000 đồng trước thanh toán. Không tạo AP cho bản invoice 61 chiếc trong nhánh sai lệch.

## 19. Landed cost và phân bổ cước mua

Cước mua đầu vào có thể được vốn hóa vào giá trị hàng tồn theo chính sách kế toán. Cần xác định:
- Loại charge được vốn hóa.
- Cơ sở phân bổ: quantity, weight, volume, value hoặc rule khác.
- Population chịu phân bổ.
- Cách xử lý hàng đã bán, hàng còn tồn và hàng trả.
- Chênh lệch hóa đơn cước và accrual.
- Audit của allocation run.

TM-08 có hóa đơn cước mua IN-08 ngày 15/06 trị giá 1.000.000 đồng từ VC-01. Phân bổ đều cho 100 chiếc, kể cả hàng đã bán: 10.000 đồng/chiếc. Giá mua 100.000 đồng cộng cước mua 10.000 đồng tạo landed cost 110.000 đồng/chiếc. Không phân bổ toàn bộ cước chỉ cho 30 chiếc còn tồn.

## 20. Dịch vụ vận tải đầu ra và invoice matching

Cước giao hàng cho khách là chi phí bán hàng, không cộng vào giá nhập kho. Với TM-08:
- FO-81 chở 50 kg; cước trước phụ phí 600.000 đồng.
- FO-82 chở 25 kg; cước trước phụ phí 400.000 đồng.
- Phụ phí 50.000 đồng chỉ được tính một lần.
- Cách tính theo biểu cước: mỗi chuyến 200.000 đồng + 8.000 đồng/kg thực giao; cộng một phụ phí 50.000 đồng cho toàn bộ hai chuyến.
- Tổng được chấp nhận là 1.100.000 đồng.
- VC-02 yêu cầu 1.150.000 đồng do lặp phụ phí; AP giữ phần chênh và chỉ chấp nhận 1.100.000 đồng sau điều chỉnh.
- Khoản 1.100.000 đồng được hạch toán riêng vào chi phí bán hàng và chưa thanh toán.

Đây là P2P mua dịch vụ vận tải; FO-81/FO-82 và POD là bằng chứng dịch vụ. Không gộp hóa đơn VC-02 với cước mua IN-08 của VC-01.

## 21. Payment proposal và maker-checker

Payment proposal chọn open item đủ điều kiện theo:
- Due date và payment terms.
- Payment block.
- Vendor bank detail đã xác minh.
- Currency, amount và discount.
- Company code, payment method và bank account.
- Payment run ID và danh sách chứng từ.

Phân tách:
- Payment Maker lập và kiểm tra proposal.
- Payment Approver duyệt độc lập.
- Treasury/Bank Integration gửi lệnh.
- AP/Finance đối chiếu open item và clearing.
- Bank Reconciliation xác nhận statement.

Người lập không được tự duyệt. Thay đổi vendor bank detail phải qua master data verification và không được sửa ngay trong payment run để né kiểm soát.

## 22. Payment integration, timeout và retry

Payment gateway cần:
- Batch ID, instruction ID và original reference.
- Beneficiary, invoice reference, amount, currency.
- ACK nhận file tách biệt với bank acceptance/debit.
- Status inquiry theo instruction ID.
- Retry chỉ khi trạng thái đã được xác minh.
- Replacement instruction có ID mới và parent reference.
- Duplicate statement notification không tạo posting lần hai.
- Audit log và đối chiếu cuối.

PAY-08 ngày 18/06:
- NV-LAP lập P1 cho NCC-08, thanh toán IV-81 và IV-82 tổng 10.000.000 đồng.
- P2 cho VC-01 thanh toán IN-08 là 1.000.000 đồng.
- NV-DUYET kiểm tra tổng 11.000.000 đồng và phê duyệt trước khi gửi.
- ACK-08 lúc 09:00 chỉ xác nhận đã nhận tệp; hai dòng vẫn chờ kết quả.
- P1 mất phản hồi, P2 bị từ chối do sai mã thụ hưởng.
- Sao kê BK-81 lúc 09:10 xác nhận P1 đã ghi nợ 10.000.000 đồng. Không gửi lại P1.
- Sau khi sửa mã VC-01, lập PAY-08R lúc 10:00 chỉ gồm P2R, tham chiếu P2.
- BK-82 lúc 10:15 ghi nợ 1.000.000 đồng; thông báo gửi lặp chỉ được ghi nhận một lần.

Tổng chi ngân hàng là 11.000.000 đồng. Giữ lịch sử P2 bị từ chối; không tạo hóa đơn mới hoặc lệnh thanh toán thứ hai cho P1.

## 23. Bank statement và clearing

Bank reconciliation đối chiếu:
- Bank account và company code.
- Statement ID, line ID và value date.
- Payment instruction/original reference.
- Beneficiary, amount, currency.
- Bank charge và FX nếu có.
- Trạng thái debit/credit.
- Duplicate statement line.
- Open item và clearing document.

Một ACK không phải bằng chứng tiền đã chuyển. Chỉ đánh dấu paid/cleared theo trạng thái được ngân hàng xác nhận và quy tắc kế toán. Nếu statement đến lặp, dùng statement key và bank transaction reference để không post lần hai.

## 24. Blueprint dữ liệu và khóa liên kết

| Đối tượng | Khóa chính/khóa nghiệp vụ | Liên kết |
|---|---|---|
| Supplier | Supplier ID, registration/tax ID | Bank profile, PO, invoice, payment |
| PR | PR ID và line ID | Requester, budget, PO |
| PO | PO number, line, schedule | Supplier, GR, invoice |
| GR | Material document/event ID | PO line, item, HU, location |
| Invoice | Supplier + invoice number + company code | PO/GR, AP open item |
| Payment | Batch ID, instruction ID, original reference | AP item, bank statement |
| Bank statement | Statement ID + line/reference | Payment, cash/GL |
| Inventory | Item, plant, location, lot, HU, status | GR, movement, costing |
| GL | Company, ledger, account, period, document | AP, inventory, cash, cost |

Khóa kỹ thuật và khóa nghiệp vụ cần được phân biệt. Mỗi message có message ID riêng nhưng có thể cùng business key; retry không được tạo thêm chứng từ.

## 25. Trạng thái và chuyển trạng thái

Trạng thái gợi ý:

| Đối tượng | Trạng thái tham chiếu |
|---|---|
| Supplier | New → Verification → Approved / Blocked / Inactive |
| PR | Draft → Submitted → Approved / Rejected |
| PO | Draft → Approved → Sent → Partially Received → Fully Received / Closed |
| GR | Expected → Received → Quality Hold / Accepted → Posted / Reversed |
| Invoice | Received → Validated → Matched / Blocked → Approved → Posted / Reversed |
| Payment | Proposed → Approved → Sent → Accepted / Rejected / Unknown → Cleared |
| Exception | Open → Assigned → In Progress → Resolved → Verified → Closed |

Mọi chuyển trạng thái phải có actor, timestamp, reason và liên kết chứng từ. Không chuyển Unknown thành Failed chỉ vì timeout; phải inquiry tại hệ thống đích/ngân hàng.

## 26. Tích hợp hệ thống và sự kiện

Blueprint cần catalog:
- Supplier portal/e-invoice.
- ERP procurement/AP/inventory/GL.
- WMS hoặc thiết bị quét.
- OCR/document management.
- Middleware/API/EDI.
- Bank gateway và statement feed.
- Reporting/data platform.

Mỗi interface cần owner, direction, payload/version, business key, message ID, validation, ACK semantics, retry, timeout, duplicate handling, queue, alert, reconciliation và support contact. ACK kỹ thuật chỉ xác nhận nhận thông điệp theo hợp đồng; phải có trạng thái nghiệp vụ riêng.

## 27. Kiểm soát nội bộ và SoD

Các kiểm soát trọng yếu:
- Requester không tự phê duyệt PR vượt thẩm quyền.
- Supplier master creator không tự xác minh bank change.
- Buyer không tự duyệt PO của mình nếu policy yêu cầu độc lập.
- Receiver không sửa PO để khớp lượng thực nhận.
- AP không tự bỏ qua mismatch hoặc payment block.
- Payment Maker không tự duyệt lệnh.
- Người quản trị không tự cấp quyền cho chính mình.
- Reconciliation có reviewer độc lập.
- Vendor access có sponsor, thời hạn và audit.

Nếu tổ chức nhỏ không thể tách hoàn toàn, phải có dual review, alert, session log và hậu kiểm được phê duyệt. Không giảm kiểm soát chỉ để tăng STP.

## 28. Thiết kế kế toán và kiểm soát số cuối kỳ

Các bút toán dưới đây là sơ đồ minh họa; tài khoản cụ thể phụ thuộc chart of accounts và chính sách kế toán được duyệt.

| Sự kiện | Nợ | Có |
|---|---|---|
| Nhận 60 chiếc GR-81 | Inventory 6.000.000 | GR/IR 6.000.000 |
| Invoice IV-81 match | GR/IR 6.000.000 | AP NCC-08 6.000.000 |
| Nhận 40 chiếc GR-82 | Inventory 4.000.000 | GR/IR 4.000.000 |
| Invoice IV-82 match | GR/IR 4.000.000 | AP NCC-08 4.000.000 |
| Cước mua IN-08 | Inventory landed cost 1.000.000 | AP VC-01 1.000.000 |
| Thanh toán P1/P2 | AP 11.000.000 | Bank 11.000.000 |
| Cước bán VC-02 được duyệt | Selling expense 1.100.000 | AP VC-02 1.100.000 |

Tồn đầu, AR và AP đầu kỳ của ca chính bằng 0; thuế, chiết khấu và chênh lệch tỷ giá bằng 0. Số liệu kiểm soát:
- Tổng mua hàng NCC-08: 10.000.000 đồng.
- Cước mua phân bổ: 1.000.000 đồng, 10.000 đồng/chiếc.
- Landed cost: 110.000 đồng/chiếc.
- Sau bán 75 và khách trả lại 5 chiếc, lượng bán thuần là 70; giá vốn thuần 7.700.000 đồng.
- Tồn cuối: 30 chiếc, giá trị 3.300.000 đồng.
- Doanh thu thuần: 12.000.000 − 800.000 = 11.200.000 đồng.
- Lãi gộp: 11.200.000 − 7.700.000 = 3.500.000 đồng.
- Cước bán: 1.100.000 đồng; kết quả sau cước bán là 2.400.000 đồng.
- AR còn 3.200.000 đồng; AP NCC-08 và VC-01 bằng 0; AP VC-02 còn 1.100.000 đồng.
- Tiền đầu kỳ 20.000.000; thu 8.000.000, chi 11.000.000; tiền cuối kỳ 17.000.000.

Kiểm tra bảng cân đối giản lược: tiền 17.000.000 + AR 3.200.000 + tồn kho 3.300.000 = 23.500.000 đồng; phải trả 1.100.000 + vốn 20.000.000 + kết quả kỳ 2.400.000 = 23.500.000 đồng. Không cộng cước giao hàng cho khách vào landed cost.

## 29. Quy trình customer return là phụ thuộc O2C, không phải supplier return

Trong TM-08, SO-08 bán chịu 75 chiếc HH-08 cho KH-08, giá 160.000 đồng/chiếc. Giao 50 chiếc từ A01 và 25 chiếc từ A02; AR-08 lập một hóa đơn 12.000.000 đồng cho hai lần giao.

Ngày 12/06 lúc 10:00, RT-08 nhận lại 5 chiếc lô L8 từ DL-82 vào kiện HU-RT08 tại A02; CM-08 giảm phải thu 800.000 đồng. Yêu cầu RT-08 gửi lại giữ nguyên mã không được tạo kiện hoặc credit memo lần hai. Sau trả hàng, kho có 10 chiếc ở HU-81/A01, 15 chiếc ở HU-82/A02 và 5 chiếc ở HU-RT08/A02, tổng 30 chiếc.

Đây là luồng O2C ảnh hưởng tồn kho, AR và giá vốn; không được ghi nhầm thành hàng trả cho NCC hoặc tự giảm AP. Blueprint P2P phải bảo đảm kho và kế toán phân biệt hai loại return.

## 30. Chỉ số hiệu quả của blueprint P2P

| KPI | Định nghĩa/cách đo | Dữ liệu cần |
|---|---|---|
| PR-to-PO cycle time | Từ PR được submit hợp lệ đến PO được phát hành | PR/approval/PO timestamps |
| PO approval time | Thời gian từ submit đến final approval | Workflow log |
| Supplier on-time delivery | Quantity nhận đúng hạn / quantity đến hạn | Schedule và actual GR |
| First-pass match rate | Invoice được match lần đầu / invoice hợp lệ | AP matching events |
| Invoice exception rate | Invoice có exception / invoice nhận hợp lệ | Exception log |
| Invoice processing time | Từ invoice nhận hợp lệ đến AP post | Intake/AP timestamps |
| Duplicate prevention | Số duplicate bị chặn và số duplicate lọt | Idempotency/audit |
| Payment on-time rate | Open item thanh toán đúng hạn / item đến hạn | AP due date, bank confirmation |
| Payment failure rate | Payment bị reject/failed / payment instructions | Gateway/bank status |
| Supplier master change control | Thay đổi bank được xác minh/được yêu cầu | Master data audit |
| AP aging | Open AP theo due date và supplier | AP subledger |
| Landed cost accuracy | Phân bổ khớp charge và population | Cost allocation run |

TM-08 có tỷ lệ giao đúng hạn theo số lượng 60/100 = 60%; đợt 40 chiếc trễ một ngày. Không thay chỉ số này bằng số PO hoàn tất đúng hạn vì đó là cách tính khác. Các KPI cần có population, timestamp, timezone và quy tắc loại trừ được thống nhất.

## 31. Kết nối P2P với vốn lưu động

Một blueprint không chỉ tối ưu thao tác mua mà còn ảnh hưởng cash conversion cycle. Theo biến thể độc lập 30 ngày của TM-08, số liệu toàn công ty tính bằng triệu đồng, không cộng PO-08 vào bảng:
- AR đầu/cuối kỳ: 80/100; tồn kho: 100/140; AP thương mại: 50/70.
- Bán chịu thuần 270; giá vốn 180; mua chịu 220.
- Thu khách 250; chi nhà cung cấp 200; chi lương 60.
- Tiền đầu/cuối kỳ 40/30.

Dùng số dư bình quân:
- DSO = 90 × 30 / 270 = 10 ngày.
- DIO = 120 × 30 / 180 = 20 ngày.
- DPO = 60 × 30 / 220 = 8,18 ngày.
- Chu kỳ chuyển đổi tiền mặt = 20 + 10 − 8,18 = 21,82 ngày.

Nếu một báo cáo dùng giá vốn làm mẫu số DPO, kết quả là 10 ngày và chu kỳ là 20 ngày. Phải công bố định nghĩa trước khi so sánh. Đây là bài toán tổng hợp riêng, không cộng các số dư này vào ca PO-08.

## 32. Blueprint cấu hình và lựa chọn giải pháp

Khi chuyển blueprint sang ERP, cần đánh giá:
- Supplier master, duplicate check và bank verification workflow.
- PR/PO approval matrix và budget control.
- Schedule line, partial receipt và over/under delivery.
- GR/IR, three-way match và invoice tolerance.
- Invoice duplicate detection và payment block.
- Landed cost allocation.
- Payment batch, maker-checker, bank integration và statement import.
- Audit trail, role, SoD và exception queue.
- Báo cáo AP aging, supplier performance, receipt và spend.
- Khả năng export log, trace ID và đối chiếu.

Trong bài so sánh Odoo với ERPNext, dừng lần đầu tại GR-81: chọn chính sách lập hóa đơn theo hàng đã nhận; so số nhận 60, số còn mở 40 và giá trị đủ điều kiện 6.000.000 đồng. Ghi phiên bản, cấu hình, chứng từ và thời điểm ghi sổ. Khi đối chiếu SAP hoặc Dynamics, dùng lại đúng PO-08, HH-08 và mốc GR-81. Phân biệt phần chỉ đọc tài liệu với phần đã chạy thử; không kết luận tính năng đã hoạt động nếu chưa thực thi.

## 33. Các nhánh kiểm thử độc lập

Mỗi nhánh phải reset dữ liệu và ghi run ID riêng; không cộng vào ca chính:

- **Supplier-wide hold:** chặn PO mới 10 chiếc, giữ 40 chiếc còn mở của PO-08; trưởng mua duyệt hoàn tất PO cũ; payment hold chỉ được gỡ sau xác minh độc lập.
- **Invoice-only hold:** chỉ chặn IV-81 thì IV-82 vẫn có thể được đề xuất nếu không còn khóa cấp đối tác.
- **Invoice quantity mismatch:** bản 61 chiếc giữ lại; bản đúng 60 chiếc được ghi; duplicate cùng supplier/invoice/value bị chặn.
- **Receiving split:** thử riêng HU-82 có 35 chiếc đạt và 5 chiếc chờ kiểm, tổng vật lý vẫn 40; nhận 23/25 thì giữ 2 mở; nếu đã pick 25 nhưng giảm yêu cầu xuống 20 trước xuất thì trả 5 về A02.
- **Inventory count lock:** nếu tác vụ kiểm kê còn mở, khóa hoặc kiểm soát movement theo quy trình, ghi thời điểm chốt và hoàn tất đối chiếu trước khi duyệt chênh lệch.
- **Freight capacity:** hai đơn độc lập tải 30 kg và 25 kg vượt xe 50 kg; nếu từ chối chuyến thứ hai, giữ 25 kg chờ phân công và cập nhật ETA.
- **Payment replay:** P1 đã debit nhưng mất response; không gửi lại. P2 bị từ chối thì tạo P2R có reference; statement lặp không tạo posting lần hai.

Các nhánh credit limit, POS/WEB bán chiếc cuối, thuế 10%, intercompany IC-08 và working capital là bài kiểm tra liên quy trình riêng. Không đưa chúng vào tổng số ca chính P2P. Nếu dùng thuế giả lập 10%, output tax của AR-08 là 1.200.000 và giảm 80.000 cho CM-08; không cộng vào ca chính vốn giả định thuế bằng 0. IC-08 phải theo dõi riêng giữa TM01 và TM02, không gộp với NCC-08 hoặc KH-08.

## 34. Migration, cutover và dữ liệu đầu kỳ P2P

Các đối tượng cần migration/validation:
- Supplier master và bank profile đã xác minh.
- Open PO và schedule line còn lại.
- GR chưa invoice, invoice chưa thanh toán và payment block.
- Contract, payment term, currency và tax condition.
- AP open item, reconciliation account và due date.
- Bank account reference và payment method.
- Cost object, inventory location và landed cost rule.
- Mapping source-target, duplicate key và rejected record.

Trước cutover, đối chiếu số lượng supplier, PO line, GR/IR, invoice, AP open item và payment pending. Không chuyển tài khoản ngân hàng chưa xác minh hoặc tự mở payment block. Giao dịch Unknown phải được inquiry và xử lý theo trạng thái nguồn; không tạo lại lệnh chỉ vì migration hoặc interface timeout.

## 35. Deliverables của blueprint và nghiệm thu

Bộ deliverable tối thiểu:
- P2P process map và swimlane.
- Business requirement và Fit-Gap Register.
- Policy, approval matrix và RACI.
- Supplier master data model và onboarding workflow.
- PR/PO, receipt, invoice và payment specification.
- Three-way match/tolerance matrix.
- Interface catalog, event contract và retry/idempotency design.
- Accounting mapping và landed cost policy.
- Role catalog, SoD matrix và access design.
- Report/KPI dictionary và Benefits KPI.
- Test strategy, scenario, evidence và defect log.
- Migration mapping, reconciliation và cutover runbook.
- Support model, known errors, owner và handover pack.

Mỗi deliverable có owner, version, approver, effective date và liên kết requirement. Tài liệu draft không được dùng như policy chính thức.

## 36. Điều kiện sign-off blueprint

Process Owner và các domain owner chỉ ký khi:
- Luồng từ PR tới bank reconciliation được mô tả đầu-cuối.
- Supplier onboarding và bank change có kiểm soát độc lập.
- PO, GR và invoice có khóa liên kết và matching rule.
- Partial receipt, invoice exception và duplicate được mô tả.
- Landed cost tách biệt với outbound freight.
- Payment có maker-checker, inquiry và retry an toàn.
- AP, inventory, cash và GL có reconciliation.
- Vai trò, quyền và SoD được phê duyệt.
- Interface, monitoring, audit và support ownership rõ.
- KPI có công thức, nguồn dữ liệu và owner.
- Nhánh test độc lập không làm sai số ca chính.
- Migration, cutover, rollback và handover có runbook.
- Các ngoại lệ có owner, deadline và quyết định chấp nhận rủi ro.

## 37. Checklist thiết kế blueprint P2P

- [ ] Scope và ranh giới P2P/O2C/Inventory/R2R/Treasury được xác định.
- [ ] Requester, Buyer, Master Data, Warehouse, AP, Treasury và Finance có trách nhiệm rõ.
- [ ] Supplier duplicate và bank verification được kiểm soát.
- [ ] PR có budget, owner và approval.
- [ ] PO có schedule line, version và change approval.
- [ ] GR ghi nhận actual quantity, lot, HU và location.
- [ ] Invoice matching kiểm tra PO/GR/price/quantity/value.
- [ ] Duplicate invoice và payment được ngăn.
- [ ] Invoice exception có reason, owner và resolution.
- [ ] Inbound freight allocation và outbound freight được tách.
- [ ] Payment Maker/Approver độc lập.
- [ ] ACK, bank acceptance, debit và clearing được phân biệt.
- [ ] Retry/timeout/Unknown có inquiry trước khi gửi lại.
- [ ] Bank statement được deduplicate và đối chiếu.
- [ ] AP, inventory, landed cost, cash và GL cân theo chi tiết.
- [ ] Role, SoD, audit và vendor access được xác định.
- [ ] KPI có baseline, target, formula, population và source.
- [ ] Test branches có reset, run ID và evidence riêng.
- [ ] Migration và cutover giữ nguyên open item, payment block và source reference.
- [ ] Process Owner, Data Owner, Finance, Security và Operations ký blueprint.

**Kết luận:** blueprint P2P xuyên phòng ban phải nối được nhu cầu mua, nhà cung cấp, PO, nhận hàng, hóa đơn, AP, thanh toán, sao kê và GL thành một chuỗi có kiểm soát. TM-08 cho thấy các điểm thiết kế quan trọng: giữ riêng quyền mua mới và quyền thanh toán khi hồ sơ NCC có rủi ro; tiếp tục phần PO cũ theo phê duyệt; match hóa đơn theo lượng thực nhận; phân bổ cước mua trên toàn bộ lô; ngăn scanner, invoice và bank notice lặp tạo tác động lần hai; và tách cước mua khỏi chi phí giao hàng. Chỉ khi dữ liệu, quyền, trạng thái, tích hợp, đối soát và owner được xác định rõ, blueprint mới có thể chuyển thành cấu hình ERP, test case, migration và mô hình vận hành có thể nghiệm thu.
