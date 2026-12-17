# Dữ liệu kiểm thử đại diện cùng các ngoại lệ quan trọng

## 1. Mục tiêu và bối cảnh kiểm thử ERP

Kiểm thử ERP cần chứng minh hệ thống hỗ trợ đúng quy trình, dữ liệu, kiểm soát và kết quả nghiệp vụ trong các tình huống bình thường lẫn bất thường. Một bộ test chỉ chứa vài bản ghi hợp lệ, số tiền tròn và luồng xử lý thành công có thể giúp demo nhanh nhưng không đủ để đánh giá hệ thống trước go-live. Dữ liệu thực tế có bản ghi thiếu trường, mã cũ, trạng thái không đồng nhất, giao dịch một phần, quan hệ phụ thuộc, ngày hiệu lực, ngoại lệ quyền và sự kiện tích hợp đến trễ.

**Dữ liệu kiểm thử đại diện (representative test data)** là dữ liệu được thiết kế để phản ánh những đặc điểm quan trọng của dữ liệu và hoạt động vận hành thực tế trong phạm vi kiểm thử. Tính đại diện không có nghĩa phải sao chép toàn bộ dữ liệu production. Bộ dữ liệu cần tái hiện được cấu trúc, quan hệ, phân bố, quy mô, trạng thái, quy tắc và rủi ro đủ để kiểm tra mục tiêu đã xác định.

**Ngoại lệ quan trọng (critical exception)** là tình huống dữ liệu hoặc giao dịch không đáp ứng điều kiện thông thường nhưng có thể gây sai số tài chính, gián đoạn vận hành, vi phạm kiểm soát hoặc mất khả năng truy vết. Ví dụ: nhà cung cấp bị khóa thanh toán, vật tư hết hạn, khách hàng vượt hạn mức tín dụng, hóa đơn trùng, tài khoản kế toán không có mapping, người dùng thiếu quyền duyệt, hoặc thông điệp tích hợp được gửi lặp.

Bài học thuộc chương **Chiến lược kiểm thử** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, thiết kế dữ liệu kiểm thử phải gắn với fit-gap, quy trình end-to-end, migration, integration, phân quyền, đối soát và tiêu chí nghiệm thu.

Sau bài học, người học có thể:
- Xác định mục tiêu và mức độ đại diện cần thiết của bộ dữ liệu theo loại kiểm thử.
- Thiết kế dữ liệu master, reference, transaction, opening balance và dữ liệu tích hợp có liên kết.
- Phân biệt happy path, boundary, negative, exception và recovery test data.
- Tạo dữ liệu giả lập hoặc dữ liệu production đã masking đúng kiểm soát.
- Bảo đảm referential integrity, tính nhất quán thời gian và khả năng tái lập kết quả.
- Thiết kế bộ dữ liệu cho SIT, UAT, regression, performance và security testing.
- Quản lý seed, refresh, reset, version, owner và quyền truy cập dữ liệu.
- Đánh giá độ bao phủ và nghiệm thu bộ dữ liệu kiểm thử.

**Phạm vi:** ví dụ trong bài dùng mã và số liệu giả lập, không phải dữ liệu khách hàng, nhà cung cấp, nhân viên hoặc tài khoản ngân hàng thật. Cấu trúc và quy tắc cụ thể phải được điều chỉnh theo ERP, ngành, pháp nhân, quốc gia, chính sách dữ liệu và quy trình của doanh nghiệp.

## 2. Dữ liệu kiểm thử đại diện là gì?

### 2.1. Đại diện theo mục tiêu, không phải chỉ theo hình thức

Một bộ dữ liệu được xem là đại diện khi nó chứa các đặc điểm cần thiết để kiểm tra hành vi hệ thống:
- Cấu trúc và quan hệ dữ liệu tương tự mô hình vận hành.
- Giá trị phổ biến và các biến thể có ý nghĩa nghiệp vụ.
- Quy mô phù hợp với mục tiêu kiểm thử.
- Trạng thái và ngày hiệu lực phản ánh vòng đời thật.
- Các điều kiện hợp lệ, không hợp lệ và ranh giới.
- Phụ thuộc giữa master data, transaction và reference data.
- Các trường hợp liên phòng ban và hệ thống vệ tinh.
- Các ngoại lệ có khả năng xảy ra hoặc có ảnh hưởng lớn.

Ví dụ kiểm thử quy trình mua hàng không thể chỉ có một supplier, một material và một PO thanh toán toàn bộ. Cần có supplier active, supplier bị payment block, vật tư có UOM khác nhau, PO giao một phần, hàng chờ QC, invoice trùng và hóa đơn có sai lệch so với receipt.

### 2.2. Phân biệt test data với test case

- **Test case** mô tả điều kiện đầu vào, bước thực hiện và kết quả mong đợi.
- **Test data** cung cấp bản ghi cụ thể để thực hiện test case.
- **Test fixture/setup** tạo trạng thái ban đầu cần thiết.
- **Expected result** mô tả kết quả phải quan sát được.
- **Evidence** lưu bằng chứng hệ thống thực sự cho ra kết quả đó.

Một test case có thể dùng nhiều bộ dữ liệu. Một bộ dữ liệu có thể hỗ trợ nhiều test case nếu trạng thái và điều kiện không xung đột. Không nên để test case tự tạo dữ liệu ngầm mà không lưu fixture hoặc reference vì kết quả khó tái lập.

### 2.3. Độ đại diện theo loại kiểm thử

| Loại kiểm thử | Đặc điểm dữ liệu cần có |
|---|---|
| Unit/configuration | Giá trị nhỏ, kiểm tra từng rule và trường |
| SIT | Dữ liệu liên kết giữa module, interface và dependency |
| End-to-end | Đủ master và transaction để đi hết quy trình liên phòng ban |
| UAT | Dữ liệu gần với công việc, dễ nhận biết và được business owner xác nhận |
| Regression | Bộ dữ liệu ổn định, version hóa, kết quả mong đợi rõ |
| Performance/volume | Quy mô, phân bố và độ lệch dữ liệu gần tải dự kiến |
| Security/authorization | User, role, scope, owner, trạng thái và hành động nhạy cảm |
| Migration rehearsal | Snapshot, legacy key, crosswalk, duplicate, exception và control totals |
| Recovery/failover | Batch dang dở, retry, event lặp, trạng thái giữa chừng và khả năng phục hồi |

Một bộ dữ liệu UAT dễ hiểu có thể nhỏ hơn production nhiều lần. Một bộ dữ liệu performance phải có quy mô và phân bố đủ để bộc lộ vấn đề về index, query, batch và concurrency. Không dùng một bộ duy nhất cho mọi mục tiêu nếu các mục tiêu có yêu cầu khác nhau.

## 3. Phân loại dữ liệu kiểm thử

### 3.1. Happy path

Dữ liệu hợp lệ cho quy trình chuẩn:
- Supplier active, đã xác minh thông tin thanh toán.
- Customer còn hoạt động và trong hạn mức tín dụng.
- Material active, UOM và valuation hợp lệ.
- PO có approval, receipt và invoice khớp.
- User có role phù hợp và đúng phạm vi.
- Interface nhận message hợp lệ, đúng thứ tự.

Happy path chứng minh luồng cơ bản hoạt động. Nó không đủ để chứng minh hệ thống xử lý lỗi đúng.

### 3.2. Boundary data

Dữ liệu nằm sát giới hạn hoặc điều kiện chuyển trạng thái:
- Số lượng bằng 0, bằng mức tối thiểu hoặc tối đa.
- Số tiền ngay dưới, đúng bằng và ngay trên hạn mức phê duyệt.
- Ngày cuối kỳ, đầu kỳ, ngày nhuận và múi giờ khác nhau.
- Số thập phân ở precision tối đa và tình huống rounding.
- Chuỗi ký tự tại độ dài tối đa.
- Tồn kho vừa đủ, thiếu một đơn vị hoặc vượt sức chứa.
- Thời điểm hiệu lực trùng mốc cut-off.

Boundary data giúp phát hiện lỗi so sánh, làm tròn, chuyển kỳ, validation và xử lý ngày giờ.

### 3.3. Negative data

Dữ liệu cố ý vi phạm điều kiện:
- Thiếu trường bắt buộc.
- Mã tham chiếu không tồn tại.
- Giá trị ngoài danh mục.
- Sai kiểu hoặc sai định dạng.
- User không có quyền.
- Supplier/customer bị block.
- Kỳ kế toán đã đóng.
- Currency hoặc UOM không được hỗ trợ.

Kết quả mong đợi thường là reject, deny hoặc hold có lý do; không được tạo dữ liệu sai ở target.

### 3.4. Exception data

Dữ liệu hợp lệ về cấu trúc nhưng cần xử lý đặc biệt:
- PO giao hàng một phần.
- Invoice lệch số lượng hoặc giá so với receipt.
- Lot bị quality hold.
- Customer vượt credit limit.
- Payment timeout chưa rõ đã thực hiện.
- Bank statement notification gửi lặp.
- Giao dịch đến muộn sau snapshot.
- Master có duplicate candidate.
- Lệnh sản xuất còn WIP nhưng thiếu routing version.

Exception data kiểm tra quy trình xử lý, phê duyệt, queue, escalation và khả năng tiếp tục công việc.

### 3.5. Recovery và concurrency data

- Batch chạy một phần rồi bị dừng.
- Cùng message được retry nhiều lần.
- Hai người cùng sửa một master.
- Hai payment run cùng chọn một invoice.
- Một user bị disable khi đang có session.
- Một giao dịch được post nhưng response bị mất.
- Một event cũ đến sau event mới.
- Rollback hoặc replay sau khi dữ liệu đã thay đổi.

Những tình huống này thường không xuất hiện trong demo nhưng có ảnh hưởng lớn khi vận hành thật.

## 4. Xác định phạm vi và yêu cầu dữ liệu từ test strategy

Trước khi tạo dữ liệu, test lead cần xác định:

1. Quy trình/module cần kiểm thử.
2. Mục tiêu kiểm thử và rủi ro cần phát hiện.
3. Hệ thống nguồn, hệ thống đích và interface liên quan.
4. Pháp nhân, site, currency, ngôn ngữ và kỳ kế toán.
5. Vai trò người dùng và quyền cần kiểm tra.
6. Quy mô dữ liệu và số lượng transaction.
7. Trạng thái ban đầu, thời điểm hiệu lực và điều kiện kết thúc.
8. Dữ liệu nào có thể dùng chung, dữ liệu nào phải cô lập.
9. Nguồn dữ liệu, cách tạo, masking và phê duyệt.
10. Owner, refresh cycle, retention và cleanup.
11. Expected result và control total.
12. Điều kiện pass/fail và cách xử lý exception.

Một test data requirement nên chỉ rõ bản ghi nào cần có, trạng thái nào phải đạt, quan hệ nào phải tồn tại và test case nào sử dụng nó. Không giao yêu cầu mơ hồ như “chuẩn bị vài supplier và invoice”.

## 5. Mô hình dữ liệu kiểm thử ERP

### 5.1. Master data

Các đối tượng nền tảng:
- Legal entity/company code.
- Business partner: customer, supplier, employee, contact.
- Material/product/service.
- Plant, warehouse, storage location, bin.
- Work center, machine và production resource.
- Chart of accounts, cost center, profit center.
- Asset master.
- Bank/beneficiary reference giả lập.
- User, group, role và authorization scope.

Master data phải đủ để transaction tham chiếu. Mỗi đối tượng cần business key, source key nếu có, trạng thái, ngày hiệu lực và owner.

### 5.2. Reference/configuration data

- Currency và exchange rate.
- Unit of measure và conversion.
- Tax code.
- Payment terms và payment method.
- Incoterms/shipping terms nếu áp dụng.
- Document type và number range.
- Material group/product hierarchy.
- Account determination.
- Approval threshold.
- Calendar, timezone và fiscal period.
- Reason code: block, reject, return, scrap, adjustment.

Reference data thường bị xem nhẹ nhưng có thể làm transaction fail hoặc hạch toán sai nếu thiếu.

### 5.3. Transaction data

- Purchase requisition, RFQ, PO, goods receipt, invoice, payment.
- Sales order, delivery, goods issue, billing, receipt.
- Inventory movement, transfer, count và adjustment.
- Production order, component issue, confirmation, WIP và settlement.
- Journal, open item, payment allocation và bank statement.
- Asset acquisition, depreciation và disposal.
- Service request, project task và time entry.

Transaction data phải liên kết với master và giữ trạng thái hợp lệ theo vòng đời.

### 5.4. Identity và authorization data

- User identity và account.
- Group/role/entitlement.
- Company code/site scope.
- Approval limit.
- SoD conflict.
- Delegation và temporary access.
- Leaver, mover, vendor expiration.
- Service account owner và credential status.

Dữ liệu identity phải giả lập; không sao chép credential, token hoặc dữ liệu xác thực thật vào môi trường test.

### 5.5. Integration data

- Source system và target system.
- Message ID/correlation ID.
- Payload version.
- Timestamp/watermark.
- Retry count.
- Idempotency key.
- Status: pending, accepted, rejected, processed, duplicate, dead-letter.
- Mapping/crosswalk.
- Error code và exception owner.

Một test dataset tích hợp phải có cả message hợp lệ, message sai schema, reference không tồn tại, message lặp và message đến sai thứ tự.

## 6. Bộ dữ liệu mẫu xuyên suốt cho doanh nghiệp giả lập

### 6.1. Bối cảnh

Doanh nghiệp giả lập **Công ty Minh An**, dùng VND, có một pháp nhân chính và hai site. Bộ dữ liệu dưới đây được thiết kế để thực hành quy trình mua hàng, bán hàng, kho, sản xuất, tài chính và phân quyền. Tất cả mã, tên và giá trị đều giả định.

### 6.2. Tổ chức và địa điểm

| Entity | Mã | Trạng thái | Mục đích |
|---|---|---|---|
| Company code | VN01 | Active | Pháp nhân kiểm thử |
| Plant | HCM1 | Active | Nhà máy chính |
| Plant | BD01 | Active | Site thứ hai |
| Warehouse | WH-RM | Active | Kho nguyên liệu |
| Warehouse | WH-FG | Active | Kho thành phẩm |
| Warehouse | WH-QA | Active | Khu chờ kiểm tra chất lượng |
| Cost center | CC-PROD | Active | Chi phí sản xuất |
| Cost center | CC-AP | Active | Chi phí kế toán phải trả |

### 6.3. Business partner

| Mã | Loại | Trạng thái | Đặc điểm kiểm thử |
|---|---|---|---|
| CUS-001 | Customer | Active | Khách hàng chuẩn, còn hạn mức |
| CUS-002 | Customer | Credit Hold | Kiểm tra chặn đơn hoặc giao hàng |
| CUS-003 | Customer | Active | Giao dịch ngoại tệ giả lập |
| CUS-004 | Customer | Active | Candidate trùng tên, ID khác |
| SUP-001 | Supplier | Active/Verified | Nhà cung cấp chuẩn |
| SUP-002 | Supplier | Payment Block | Không được thanh toán |
| SUP-003 | Supplier | Expired/Inactive | Kiểm tra chặn giao dịch mới |
| SUP-004 | Supplier | Pending Verification | Chưa đủ điều kiện thanh toán |

Không sử dụng số đăng ký doanh nghiệp, mã số thuế, email hoặc số điện thoại thật. Nếu cần test format, dùng giá trị giả lập không thể nhầm với thông tin đang hoạt động.

### 6.4. Material master

| Mã | Mô tả giả lập | Base UOM | Nhóm | Trạng thái |
|---|---|---|---|---|
| RM-001 | Hạt nhựa A | KG | Raw material | Active |
| RM-002 | Dung môi B | L | Raw material | Active |
| FG-001 | Sản phẩm hoàn thiện X | EA | Finished good | Active |
| FG-002 | Sản phẩm Y | EA | Finished good | Active |
| SP-001 | Phụ tùng thay thế Z | EA | Spare part | Active |
| RM-003 | Vật tư thử đã obsolete | KG | Raw material | Blocked |

Dữ liệu bổ sung:
- RM-001 có purchase UOM BAG, conversion giả lập 1 BAG = 25 KG.
- RM-002 có lot control và shelf-life test.
- RM-003 không được dùng trong PO mới.
- FG-001 có BOM và routing version được duyệt.
- SP-001 có serial control.

### 6.5. Inventory và lot

| Item | Warehouse | Lot | Quantity | Trạng thái |
|---|---|---|---:|---|
| RM-001 | WH-RM | LOT-RM-A | 500 KG | Unrestricted |
| RM-001 | WH-QA | LOT-RM-B | 100 KG | Quality Hold |
| RM-002 | WH-RM | LOT-RM-C | 80 L | Gần hạn dùng |
| FG-001 | WH-FG | LOT-FG-A | 120 EA | Unrestricted |
| FG-001 | WH-QA | LOT-FG-B | 10 EA | Inspection Pending |
| SP-001 | WH-RM | SER-SP-001 | 1 EA | Serialized |

Không cộng stock quality hold hoặc inspection pending vào unrestricted stock. Khi kiểm thử availability, phải chỉ rõ stock type được phép sử dụng.

### 6.6. Người dùng và quyền

| User ID giả lập | Vai trò công việc | Quyền cần kiểm tra |
|---|---|---|
| U-MAKER | AP clerk | Tạo invoice/payment proposal, không tự duyệt |
| U-CHECKER | AP supervisor | Duyệt trong hạn mức được cấp |
| U-WH | Warehouse operator | Nhập/xuất kho theo site |
| U-PROD | Production planner | Tạo/release lệnh theo quyền |
| U-QA | Quality inspector | Ghi nhận inspection và disposition |
| U-AUDIT | Auditor | Read-only và xem audit |
| U-LEAVER | Nhân viên đã nghỉ giả lập | Không được đăng nhập |
| U-VENDOR | Vendor user | Chỉ truy cập portal theo hợp đồng |

Bộ dữ liệu phải chứa ít nhất một cặp user có SoD conflict để kiểm tra policy. Không cấp role chỉ dựa vào tên phòng ban.

## 7. Dữ liệu liên kết theo quy trình end-to-end

### 7.1. Procure-to-Pay

Bộ dữ liệu:
1. SUP-001 active/verified.
2. RM-001 active, UOM và conversion hợp lệ.
3. PR-001 yêu cầu 100 BAG.
4. PO-001 được duyệt, 100 BAG.
5. GR-001 nhận 60 BAG, còn 40 BAG.
6. QC-001 release phần đạt; phần hold được tách riêng nếu có.
7. INV-001 khớp receipt theo quantity/price.
8. PAY-001 chọn open AP item đúng supplier và invoice.
9. Bank statement test xác nhận debit và clearing.

Các biến thể:
- SUP-002 bị payment block.
- SUP-003 inactive.
- Invoice INV-DUP có cùng supplier/invoice reference với bản ghi đã tồn tại.
- Invoice INV-MISMATCH vượt quantity receipt.
- PO-002 giao một phần và invoice chỉ thanh toán phần được phép.
- U-MAKER thử tự duyệt payment; hệ thống phải deny.

### 7.2. Order-to-Cash

Bộ dữ liệu:
1. CUS-001 active và còn credit limit.
2. FG-001 có tồn kho unrestricted.
3. SO-001 đặt 100 EA.
4. Delivery DLV-001 giao 70 EA.
5. Goods issue ghi giảm đúng 70 EA.
6. Billing INV-AR-001 phát hành theo delivery.
7. Receipt RCPT-001 thu một phần.
8. Open AR còn lại được theo dõi và aging đúng.

Các biến thể:
- CUS-002 credit hold.
- Order vượt credit limit.
- Delivery vượt available stock.
- Lot FG-B đang inspection pending.
- Invoice reference trùng.
- Customer đổi địa chỉ giao hàng sau khi order đã xác nhận.
- Partial payment hoặc payment đến trễ.

### 7.3. Plan-to-Produce

Bộ dữ liệu:
1. FG-001 có BOM version B1 và routing R1.
2. Production order MO-001 quantity 100 EA.
3. Component RM-001 được reserve và issue.
4. Confirmation ghi nhận good output 70 EA.
5. Scrap 2 EA có reason code.
6. Remaining quantity và WIP được xác định.
7. Finished goods receipt chỉ nhận số lượng đạt.
8. Costing/settlement đối chiếu WIP và thành phẩm.

Các biến thể:
- Lot RM-B bị quality hold.
- Component thiếu một phần.
- UOM conversion sai.
- BOM version hết hiệu lực.
- Lệnh bị hold hoặc cancel.
- MES confirmation gửi lặp.
- WIP cost không khớp GL.

### 7.4. Record-to-Report

Bộ dữ liệu:
- GL opening balance cân.
- AP/AR open items có reference đến business partner.
- Inventory valuation khớp stock subledger.
- Fixed asset có gross cost, accumulated depreciation và net book value.
- Bank statement có giao dịch match và unmatched.
- Journal có kỳ mở và kỳ đóng.
- Account mapping hợp lệ và một account thiếu mapping để kiểm thử reject.

Các biến thể:
- Posting vào kỳ đã đóng.
- Sai currency hoặc exchange rate.
- Journal debit/credit không cân.
- Duplicate statement line.
- Subledger lệch GL.
- Transaction sau cut-off bị đưa nhầm vào opening balance.

## 8. Thiết kế ngoại lệ quan trọng

Ngoại lệ nên được chọn theo rủi ro và xác suất xảy ra. Không cần tạo hàng trăm biến thể vô nghĩa; cần chọn trường hợp có thể làm sai tiền, hàng, quyền, báo cáo hoặc khả năng truy xuất.

| Domain | Dữ liệu ngoại lệ | Expected result |
|---|---|---|
| Supplier | Payment block | Không đưa vào payment proposal hoặc chặn gửi |
| Supplier | Beneficiary chưa xác minh | Hold và yêu cầu approval |
| Customer | Credit hold | Chặn bước được policy quy định |
| Customer | Vượt credit limit | Warning/hold/approval theo rule |
| Material | Obsolete/blocked | Không dùng trong giao dịch mới |
| Inventory | Quality hold | Không cấp phát như unrestricted |
| Inventory | Lot hết hạn | Chặn issue/delivery theo policy |
| Procurement | Invoice duplicate | Duplicate check phát hiện và chặn |
| Procurement | Invoice vượt receipt | Tạo variance/hold workflow |
| Sales | Giao vượt tồn khả dụng | Chặn hoặc backorder theo rule |
| Manufacturing | BOM/routing không hợp lệ | Không release hoặc tạo exception |
| Manufacturing | Component thiếu | Shortage status và reschedule |
| Finance | Kỳ kế toán đóng | Posting bị từ chối |
| Finance | Account mapping thiếu | Reject/exception, không post sai |
| Integration | Message lặp | Idempotent, không tạo transaction thứ hai |
| Integration | Message sai thứ tự | Giữ dependency hoặc xử lý theo version |
| Migration | Source key không map | Pending exception, không tự gán |
| Security | User thiếu role | Authorization deny và audit |
| Security | User tự duyệt giao dịch do mình tạo | SoD deny |
| Lifecycle | Leaver còn active ở ERP | Reconciliation phát hiện, disable theo SLA |

Mỗi ngoại lệ cần xác định:
- Trigger/input.
- Trạng thái ban đầu.
- Rule được kiểm tra.
- Expected status/result.
- Thông báo lỗi hoặc exception ID.
- Có được retry không.
- Owner và SLA.
- Bằng chứng và tiêu chí đóng.

## 9. Boundary data và dữ liệu theo thời gian

### 9.1. Giá trị số và làm tròn

Chuẩn bị:
- Số tiền 0.
- Số tiền âm nếu nghiệp vụ cho phép credit/return.
- Số tiền đúng ngưỡng duyệt.
- Số tiền thấp hơn và cao hơn ngưỡng một đơn vị nhỏ nhất.
- Giá/quantity có nhiều chữ số thập phân.
- Currency có số chữ số decimal khác nhau.
- Tax và discount kết hợp.
- Exchange rate thay đổi theo ngày.

Expected result phải ghi rõ rounding method, precision, currency và thời điểm tỷ giá.

### 9.2. Ngày tháng và cut-off

Chuẩn bị:
- Ngày đầu/cuối kỳ.
- Ngày cuối tuần/ngày nghỉ.
- Ngày nhuận.
- Posting date khác document date.
- Due date vượt kỳ.
- Effective date trong tương lai.
- Event đến sau cut-off nhưng có business timestamp trước cut-off.
- Timestamp ở UTC và local timezone.

Không chỉ lưu ngày mà bỏ timezone khi interface truyền timestamp. Kiểm thử phải xác nhận giao dịch nằm đúng kỳ và không bị đưa vào snapshot hai lần.

### 9.3. Độ dài và ký tự

- Tên ngắn và dài đến giới hạn.
- Tiếng Việt có dấu và không dấu.
- Unicode composed/decomposed nếu có liên quan.
- Ký tự đặc biệt hợp lệ.
- Khoảng trắng đầu/cuối.
- Mã có số 0 đầu.
- Mã ngoài pattern.
- Chuỗi rỗng và null.

Không chuẩn hóa bằng cách bỏ ký tự có ý nghĩa. Expected result phải xác định reject, preserve hoặc normalize.

### 9.4. Số lượng và trạng thái kho

- Tồn đúng bằng nhu cầu.
- Tồn thấp hơn nhu cầu một đơn vị.
- Tồn âm nếu hệ thống cho phép ở một số scope.
- Stock ở nhiều warehouse.
- Cùng item nhưng nhiều lot/status.
- Serial đã xuất hiện ở transaction khác.
- UOM khác nhau và conversion factor.
- Hàng đang inspection/blocked.

## 10. Chất lượng và tính toàn vẹn của dữ liệu

### 10.1. Referential integrity

Mỗi transaction phải tham chiếu đến master/reference hợp lệ:
- PO tham chiếu supplier và material tồn tại.
- Goods receipt tham chiếu PO và site hợp lệ.
- Invoice tham chiếu supplier, tax code và account determination.
- Payment tham chiếu AP open item.
- Sales order tham chiếu customer, product và sales organization.
- Production order tham chiếu BOM, routing, work center và plant.
- Bank statement match đúng bank account và payment reference.
- User entitlement tham chiếu role và scope đã tồn tại.

Không tạo transaction orphan chỉ để tăng số lượng test data. Nếu mục tiêu là test lỗi missing reference, phải đánh dấu rõ đó là negative fixture.

### 10.2. Domain và uniqueness

Kiểm tra:
- Unique key trong đúng namespace.
- Code tồn tại trong reference list.
- Status active tại thời điểm giao dịch.
- Date range hợp lệ.
- Amount/quantity trong giới hạn.
- Currency/UOM được hỗ trợ.
- Mandatory field đầy đủ.
- Combination key hợp lệ.

Một mã có thể trùng giữa hai source system nhưng vẫn hợp lệ nếu namespace khác nhau. Test data cần kiểm tra đúng phạm vi uniqueness.

### 10.3. Consistency giữa các lớp

Dữ liệu phải nhất quán giữa:
- Master và transaction.
- Transaction và subledger.
- Subledger và GL.
- ERP và WMS/MES/CRM/bank.
- Identity source và ERP account.
- Opening snapshot và post-cutover movement.
- Source key và target crosswalk.

Ví dụ, nếu test fixture đánh dấu invoice đã paid nhưng AP open item vẫn còn full balance, đó là fixture không nhất quán trừ khi test đang chủ ý mô phỏng lỗi đồng bộ.

## 11. Tạo dữ liệu: synthetic, masked và subset

### 11.1. Synthetic data

Dữ liệu synthetic được tạo mới theo quy tắc và không lấy trực tiếp từ cá nhân/tổ chức thật. Ưu điểm:
- Kiểm soát được tình huống và giá trị.
- Không mang theo PII production nếu được tạo đúng.
- Có thể tạo nhiều biến thể và lặp lại.
- Dễ gắn expected result.
- Phù hợp unit, SIT và nhiều kịch bản UAT.

Hạn chế:
- Có thể không phản ánh phân bố, độ lệch hoặc chất lượng thực tế.
- Có thể thiếu các quan hệ phức tạp.
- Dữ liệu quá sạch làm test bỏ sót lỗi migration/integration.

Cần dùng domain, format, distribution và quan hệ gần với thực tế nhưng không tái tạo thông tin nhạy cảm.

### 11.2. Masked production data

Có thể dùng subset production đã được phê duyệt và masking khi cần phản ánh độ phức tạp thực tế. Trước khi dùng:
- Có mục đích, phạm vi và owner.
- Có phê duyệt theo chính sách dữ liệu.
- Loại bỏ trường không cần thiết.
- Mask/anonymize PII, thông tin tài chính và bí mật.
- Bảo toàn referential integrity nếu cần.
- Kiểm tra dữ liệu sau masking không còn khả năng nhận diện trực tiếp/gián tiếp theo yêu cầu.
- Giới hạn người truy cập, retention và export.
- Có quy trình xóa/refresh an toàn.

Masking phải áp dụng nhất quán giữa bảng liên quan. Nếu customer ID được thay đổi ở một bảng nhưng không thay ở invoice, join sẽ hỏng. Dùng tokenization/pseudonymization có kiểm soát khi cần giữ quan hệ; mapping bí mật phải được bảo vệ riêng và không đưa vào test environment.

### 11.3. Synthetic hay masked?

| Tiêu chí | Synthetic | Masked production |
|---|---|---|
| Quyền riêng tư | Dễ kiểm soát hơn nếu tạo độc lập | Cần quy trình phê duyệt và kiểm chứng |
| Độ đại diện phân bố | Phụ thuộc thiết kế | Thường gần thực tế hơn |
| Tạo ngoại lệ cụ thể | Chủ động | Có thể khó tìm đúng trường hợp |
| Referential integrity | Phải tạo quan hệ | Phải mask nhất quán |
| Khối lượng lớn | Có thể sinh tự động | Phải kiểm soát subset và dung lượng |
| Phù hợp | Unit/SIT/UAT và edge case | Performance/migration khi được duyệt |

Không có lựa chọn duy nhất cho mọi mục tiêu. Có thể kết hợp synthetic master với masked transaction subset nếu được phê duyệt và bảo toàn quan hệ.

## 12. Data factory, seed và tính tái lập

### 12.1. Test data factory

Một data factory nên:
- Tạo dữ liệu theo template/version.
- Cấp ID duy nhất và deterministic khi cần.
- Tạo master trước transaction.
- Kiểm tra referential integrity.
- Tạo cả positive và negative fixture.
- Gắn dataset ID, test case ID và owner.
- Ghi seed/version và thời điểm tạo.
- Có thể reset về trạng thái ban đầu.
- Không dùng credential thật hoặc secret.

### 12.2. Deterministic seed

Khi dùng generator ngẫu nhiên, lưu seed và version để có thể tái tạo. Ví dụ cùng seed/version phải sinh ra cùng tập customer/material/order trong môi trường tương đương. Nếu dữ liệu ngẫu nhiên không tái lập, lỗi chỉ xuất hiện một lần sẽ khó điều tra.

Với test case nhạy cảm, nên dùng ID fixture cố định như CUS-001, SUP-002 và INV-DUP để người kiểm thử dễ nhận diện.

### 12.3. Setup và teardown

Trình tự setup:
1. Organization/company/site.
2. Reference/configuration data.
3. Business partner và material.
4. Warehouse/stock/lot.
5. User/role/scope.
6. Opening balance nếu test yêu cầu.
7. Transaction và integration event.
8. Expected result/control total.

Teardown:
- Xác định record test theo dataset/batch tag.
- Hủy hoặc reset theo quy trình của môi trường.
- Không xóa chứng từ đã ghi sổ nếu cần giữ audit.
- Reconcile trạng thái sau cleanup.
- Thu hồi user/role tạm.
- Giữ evidence cần thiết theo retention.

### 12.4. Cô lập dữ liệu giữa test case

Một test case không nên làm thay đổi dữ liệu của test case khác ngoài ý muốn. Có thể:
- Tạo dataset riêng theo test case.
- Dùng tenant/company/site test riêng.
- Reset fixture trước mỗi run.
- Dùng snapshot hoặc database clone theo quy trình được duyệt.
- Dùng unique reference và batch ID.
- Chạy tuần tự khi có shared resource.

Không dùng chung một invoice để kiểm thử hai luồng thanh toán song song nếu trạng thái clearing có thể làm test còn lại thất bại.

## 13. Dữ liệu theo từng loại kiểm thử

### 13.1. Unit/configuration testing

- Một hoặc vài record cho từng rule.
- Giá trị hợp lệ và không hợp lệ.
- Boundary values.
- Required/optional fields.
- Mapping và calculation.
- Expected output xác định.

Mục tiêu là cô lập rule, không cần dữ liệu toàn doanh nghiệp.

### 13.2. SIT

SIT cần dữ liệu xuyên qua nhiều module:
- Customer/supplier/material đã tồn tại.
- Transaction chain có reference.
- Message ID và correlation ID.
- Event success, failure, duplicate và retry.
- Status mapping và dependency.
- Control totals giữa hệ thống.

Ví dụ một PO phải đi qua procurement, warehouse, quality, AP và GL; không chỉ test riêng màn hình tạo PO.

### 13.3. UAT

Dữ liệu UAT cần:
- Tên/mã dễ hiểu, không chứa PII thật.
- Kịch bản giống công việc hàng ngày.
- Các trường hợp người dùng thường gặp.
- Một số ngoại lệ quan trọng.
- Kết quả và báo cáo người dùng nhận biết được.
- Dữ liệu ổn định trong suốt chu kỳ UAT.

Business owner phải xác nhận fixture phù hợp quy trình; test lead quản lý version và reset.

### 13.4. Regression

- Dataset chuẩn và ít thay đổi.
- Baseline output/expected result version hóa.
- Dữ liệu đủ để test các luồng đã ổn định.
- Có negative test quan trọng.
- Có kiểm tra backward compatibility của API/mapping.
- Có thể reset và chạy tự động.

Khi thay đổi test data, phải cập nhật expected result và đánh giá ảnh hưởng đến test suite.

### 13.5. Performance và volume

Dữ liệu phải mô phỏng:
- Số lượng record theo dự báo.
- Phân bố skew: một số customer/supplier/material có nhiều giao dịch.
- Lịch sử nhiều kỳ.
- Batch lớn và nhiều người dùng đồng thời.
- Nhiều site, currency và status.
- Các truy vấn phổ biến và truy vấn nặng.
- Index/cardinality thực tế.

Không chỉ nhân bản cùng một record hàng triệu lần. Dữ liệu lặp bất thường có thể làm cache hoặc query plan khác xa production.

### 13.6. Security và authorization

Chuẩn bị:
- User đủ quyền.
- User thiếu quyền.
- User có quyền ngoài scope.
- User thuộc SoD conflict.
- Leaver/mover/vendor expired.
- Service account và privileged account.
- Session hết hạn.
- MFA fail.
- Access attempt từ role hoặc site khác.

Expected result cần phân biệt authentication success với authorization deny.

## 14. Thiết kế dữ liệu ngoại lệ theo rủi ro

### 14.1. Risk-based prioritization

Xếp hạng ngoại lệ theo:
- Financial impact.
- Operational impact.
- Compliance/security impact.
- Probability/frequency.
- Detectability.
- Recovery complexity.
- Cross-module dependency.

Một trường hợp hiếm nhưng có thể trả tiền hai lần, lộ dữ liệu hoặc sai tồn kho trọng yếu cần ưu tiên hơn lỗi mô tả hiển thị.

### 14.2. Exception catalogue

Duy trì catalogue gồm:
- Exception ID.
- Domain/process.
- Trigger.
- Preconditions.
- Test fixture.
- Expected status/result.
- Severity.
- Owner.
- Retry/recovery rule.
- Evidence.
- Test coverage và lần chạy gần nhất.

### 14.3. Ma trận ngoại lệ và kiểm soát

| Ngoại lệ | Rủi ro | Kiểm soát cần chứng minh |
|---|---|---|
| Duplicate invoice | Trả tiền hai lần | Duplicate detection và hold |
| Beneficiary thay đổi | Chuyển tiền sai | Independent verification và maker-checker |
| Bank timeout | Retry tạo payment duplicate | Unknown state, inquiry, idempotency |
| Supplier inactive | Giao dịch sai đối tượng | Master status validation |
| Customer credit hold | Bán vượt chính sách | Credit check/approval |
| Lot expired | Dùng hàng không hợp lệ | Shelf-life validation |
| QC hold | Xuất hàng chưa release | Stock status restriction |
| UOM conversion sai | Sai tồn/giá trị | Conversion validation |
| Closed period | Hạch toán sai kỳ | Period control |
| Missing account mapping | Post sai GL | Reject/exception |
| Duplicate interface event | Ghi transaction hai lần | Idempotency key |
| Out-of-order event | Trạng thái bị lùi | Sequence/version check |
| User SoD conflict | Gian lận hoặc sai kiểm soát | Preventive/detective control |
| Leaver account active | Truy cập trái phép | Deprovision SLA và reconciliation |
| WIP/GL mismatch | Sai giá thành và số dư | Subledger-to-GL reconciliation |

## 15. Quản lý thời gian, hiệu lực và trạng thái

Một bản ghi test cần mô tả trạng thái tại thời điểm test:
- Created/active/inactive/blocked.
- Valid from/to.
- Open/partially processed/closed.
- Approved/rejected/pending.
- Posted/unposted/cleared.
- Quality unrestricted/inspection/blocked.
- User active/disabled/expired.

Không chỉ lưu trạng thái hiện tại nếu test liên quan lịch sử hoặc ngày hiệu lực. Ví dụ supplier hiện inactive nhưng hợp lệ tại ngày PO lịch sử; hệ thống có thể cần cho phép tra cứu lịch sử mà chặn giao dịch mới.

Cần xác định:
- Business date.
- System timestamp.
- Timezone.
- Posting date.
- Effective date.
- Snapshot/cut-off.
- Fiscal period.
- Event sequence.

## 16. Data quality checks trước khi test

Chạy kiểm tra trước khi giao dataset cho tester:

| Kiểm tra | Điều kiện đạt |
|---|---|
| Completeness | Trường bắt buộc đủ theo từng fixture |
| Uniqueness | Khóa duy nhất đúng namespace |
| Validity | Giá trị đúng format/domain |
| Referential integrity | Quan hệ cha-con hợp lệ |
| Consistency | Các lớp master/transaction/subledger nhất quán |
| Accuracy by design | Giá trị phù hợp expected scenario |
| Timeliness | Status/effective date đúng mốc test |
| Volume | Số lượng đủ mục tiêu |
| Privacy | Không lộ dữ liệu thật/secret |
| Reproducibility | Seed/version và setup có thể chạy lại |
| Isolation | Test không phá fixture khác |
| Traceability | Có dataset ID, source, owner và test mapping |

Một dataset có thể cố ý chứa lỗi trong negative test. Khi đó phải đánh dấu rõ expected-invalid, không để lỗi đó lọt vào baseline fixture dùng cho happy path.

## 17. Quản trị dữ liệu kiểm thử và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Test Manager | Phê duyệt strategy, coverage và readiness |
| Test Data Lead | Thiết kế, tạo, version và cấp dataset |
| Business Data Owner | Xác nhận ý nghĩa và trạng thái nghiệp vụ |
| Process Owner | Xác nhận scenario và expected result |
| Data Migration Lead | Cung cấp crosswalk, snapshot và migration fixture |
| Integration Owner | Chuẩn bị message, event, replay và interface state |
| ERP Security Owner | Chuẩn bị user/role/scope và access test |
| Environment Owner | Refresh, reset, backup và isolation |
| Privacy/Security | Phê duyệt masked data và access |
| Tester/UAT User | Sử dụng đúng fixture, ghi evidence và không sửa trái phép |

Mỗi dataset cần có owner và người phê duyệt. Không để tester tự thay đổi master chung mà không thông báo vì có thể làm sai kết quả các test khác.

## 18. Quy trình chuẩn bị và cấp phát test data

1. Đọc test strategy và test case đã được duyệt.
2. Lập test data requirement theo process/domain.
3. Phân loại dữ liệu synthetic, masked hoặc subset được duyệt.
4. Thiết kế master, reference, transaction và identity.
5. Tạo quan hệ và ngày hiệu lực.
6. Tạo positive, boundary, negative và exception fixture.
7. Chạy data quality validation.
8. Kiểm tra privacy, role và access.
9. Gắn dataset ID/version và liên kết test case.
10. Tạo seed/snapshot và control totals.
11. Cấp quyền cho nhóm tester theo nguyên tắc least privilege.
12. Hướng dẫn setup/reset và cách ghi nhận lỗi.
13. Theo dõi thay đổi, refresh và exception.
14. Thu hồi quyền, cleanup hoặc lưu theo retention sau test.

## 19. Xử lý refresh, reset và dữ liệu bị thay đổi

### 19.1. Refresh

Khi refresh môi trường:
- Xác định dataset nào sẽ bị thay.
- Thông báo lịch và tác động.
- Snapshot dữ liệu cần giữ.
- Kiểm tra mapping/config version.
- Re-seed theo dependency.
- Chạy smoke data validation.
- Cập nhật dataset release/version.
- Thông báo tester về fixture thay đổi.

### 19.2. Reset

Reset phải xác định rõ:
- Reset toàn bộ environment hay một dataset.
- Có xóa transaction đã post hay dùng restore/snapshot.
- Cách xử lý audit và chứng từ.
- Cách đảm bảo không có interface đang gửi event.
- Cách cấp lại ID và chống duplicate.
- Người phê duyệt và thời gian thực hiện.

Không xóa trực tiếp chứng từ đã ghi sổ trong môi trường cần giữ audit. Dùng cơ chế reversal/reset được thiết kế và lưu bằng chứng.

### 19.3. Data drift

Test data drift xảy ra khi fixture bị người dùng hoặc integration thay đổi ngoài kế hoạch. Phát hiện qua:
- Hash/version hoặc snapshot comparison.
- Control totals.
- Trạng thái master/transaction.
- Số lượng record.
- Mapping/crosswalk.
- Audit trail.

Nếu drift làm sai precondition, đánh dấu test invalid, khôi phục fixture và chạy lại; không ghi pass dựa trên trạng thái đầu vào không đúng.

## 20. Kết hợp test data với migration và reconciliation

Dữ liệu migration test nên có:
- Legacy ID và target ID.
- Source system/namespace.
- Duplicate candidate và merge decision.
- Missing/invalid fields.
- Mapping version.
- Effective date.
- Opening balance/open item.
- Transaction history cần giữ.
- Control totals và expected disposition.

Bộ dữ liệu cần chứa:
- Bản ghi map thành công.
- Bản ghi many-to-one đã được duyệt.
- Bản ghi không đủ căn cứ phải pending.
- Bản ghi bị loại có phê duyệt.
- Bản ghi sai reference.
- Bản ghi trùng do retry.
- Giao dịch đến muộn quanh cut-off.
- Một số khoản mở và số dư có thể đối soát.

Expected result phải nêu rõ từng source record được mapped, merged, excluded hoặc pending. Không chỉ so tổng số lượng vì một bản ghi sai khóa có thể được che bởi một bản ghi trùng.

## 21. Ví dụ thực hành: xây bộ dữ liệu cho Procure-to-Pay

### 21.1. Yêu cầu

Nhóm triển khai cần kiểm thử:
- Tạo PR và PO.
- Duyệt theo hạn mức.
- Nhận hàng một phần.
- Quality inspection.
- Ghi nhận invoice.
- Duplicate invoice detection.
- Payment block và bank statement reconciliation.

### 21.2. Fixture đề xuất

| ID fixture | Dữ liệu | Trạng thái/đặc điểm |
|---|---|---|
| SUP-001 | Supplier chuẩn | Active, verified |
| SUP-002 | Supplier bị khóa thanh toán | Payment Block |
| SUP-003 | Supplier hết hiệu lực | Inactive |
| RM-001 | Vật tư A | KG, active |
| RM-002 | Vật tư B | L, lot controlled |
| PO-001 | 100 BAG RM-001 | Approved |
| GR-001 | Nhận 60 BAG | Partial receipt |
| GR-002 | Nhận 40 BAG | Phần còn lại |
| QC-001 | Kiểm tra lot | Một phần hold |
| INV-001 | Invoice theo receipt | Khớp |
| INV-DUP | Cùng supplier/reference với INV-001 | Duplicate candidate |
| INV-MIS | Invoice vượt receipt | Quantity variance |
| PAY-001 | Payment cho INV-001 | Chỉ chọn khi đủ điều kiện |
| BANK-001 | Dòng debit giả lập | Match PAY-001 |
| USER-MAKER | AP clerk | Không có quyền approve |
| USER-CHECKER | AP supervisor | Có quyền duyệt theo hạn mức |

### 21.3. Kịch bản và expected result

| Test | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| P2P-01 | SUP-001 + PO-001 + GR-001 | PO còn open quantity 40 BAG |
| P2P-02 | GR-002 | Tổng receipt đạt 100 BAG |
| P2P-03 | QC-001 có quantity hold | Hold không được coi là unrestricted |
| P2P-04 | INV-001 khớp receipt | Invoice qua validation |
| P2P-05 | INV-DUP | Duplicate detection chặn hoặc đưa review |
| P2P-06 | INV-MIS | Quantity variance và hold theo policy |
| P2P-07 | SUP-002 | Không gửi payment |
| P2P-08 | SUP-003 | Chặn giao dịch mới |
| P2P-09 | USER-MAKER tự duyệt | Authorization/SoD deny |
| P2P-10 | BANK-001 | Match payment và clearing đúng invoice |

### 21.4. Kiểm tra tính nhất quán

- Tổng receipt không vượt PO quantity.
- Quality hold được tách khỏi unrestricted stock.
- Invoice chỉ được match với receipt hợp lệ.
- Duplicate invoice không tạo AP liability lần hai.
- Payment không vượt open AP.
- Bank debit chỉ ghi nhận một lần.
- AP subledger và GL khớp theo thiết kế.
- Mọi fixture có owner, dataset version và expected result.

## 22. Tiêu chí đánh giá độ bao phủ của test data

Không đánh giá coverage chỉ bằng số lượng bản ghi. Có thể dùng các chiều:

| Chiều coverage | Câu hỏi |
|---|---|
| Process coverage | Đã có dữ liệu cho mọi bước quy trình quan trọng chưa? |
| Entity coverage | Các loại master và transaction cần thiết đã có chưa? |
| State coverage | Đã có các trạng thái active, blocked, pending, partial, closed chưa? |
| Rule coverage | Mỗi rule quan trọng có fixture kích hoạt chưa? |
| Boundary coverage | Có giá trị ngay dưới, đúng bằng và ngay trên ngưỡng chưa? |
| Exception coverage | Các ngoại lệ có rủi ro cao đã được kiểm thử chưa? |
| Integration coverage | Có success, reject, timeout, retry, duplicate và out-of-order chưa? |
| Security coverage | Có role đủ quyền, thiếu quyền, SoD và leaver/vendor không? |
| Temporal coverage | Có ngày hiệu lực, cut-off, kỳ đóng và late event không? |
| Volume coverage | Quy mô và phân bố đáp ứng mục tiêu performance không? |
| Recovery coverage | Có trạng thái giữa chừng và fixture để phục hồi không? |

Có thể lập ma trận test case × dataset × rule. Một rule không có fixture nào kích hoạt là một khoảng trống coverage; một fixture không được test case nào sử dụng có thể là dữ liệu thừa hoặc chưa được quản lý.

## 23. Bộ test case cho chính quy trình quản trị test data

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| TDM-01 | Tạo dataset từ seed cố định | Tái tạo cùng fixture/version |
| TDM-02 | Tạo transaction thiếu parent | Validation fail, không tạo orphan |
| TDM-03 | Tạo duplicate business key trong namespace | Duplicate bị phát hiện |
| TDM-04 | Cùng code ở hai source namespace | Không false duplicate |
| TDM-05 | Mask customer ID trên nhiều bảng | Referential integrity vẫn đúng |
| TDM-06 | Mask PII | Không còn dữ liệu nhạy cảm theo policy |
| TDM-07 | Dataset có ngày hiệu lực tương lai | Chưa active trước effective date |
| TDM-08 | Dataset có timezone/cut-off | Transaction thuộc đúng kỳ |
| TDM-09 | Test case chạy lặp | Kết quả tái lập, không duplicate |
| TDM-10 | Một test thay đổi shared fixture | Data drift được phát hiện |
| TDM-11 | Refresh environment | Dataset version và control totals được xác nhận |
| TDM-12 | Reset fixture có transaction posted | Dùng reversal/restore đúng quy trình |
| TDM-13 | User không có quyền đọc dataset | Access deny và audit |
| TDM-14 | Dataset chứa credential/secret thật | Chặn phát hành và xử lý incident |
| TDM-15 | Volume data có phân bố lệch | Query/batch đo theo profile dự kiến |
| TDM-16 | Event duplicate | Idempotency không tạo transaction thứ hai |
| TDM-17 | Event out-of-order | Version/sequence control xử lý đúng |
| TDM-18 | Fixture bị thiếu mapping | Pending exception, không tự gán |
| TDM-19 | Dataset hết retention | Cleanup theo policy và có evidence |
| TDM-20 | Expected result thay đổi | Version/test evidence được cập nhật |

## 24. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Chỉ dùng dữ liệu happy path | Bỏ sót ngoại lệ quan trọng | Có positive, boundary, negative, exception và recovery |
| Dùng dữ liệu quá sạch | Không phát hiện lỗi migration/legacy | Bổ sung dữ liệu thiếu, trùng, cũ và mâu thuẫn có chủ đích |
| Copy production không masking | Rò rỉ dữ liệu cá nhân/tài chính | Synthetic hoặc masked data được phê duyệt |
| Mask từng bảng độc lập | Mất referential integrity | Mask nhất quán theo khóa/quan hệ |
| Dùng cùng fixture cho test song song | Test ảnh hưởng lẫn nhau | Cô lập dataset hoặc reset có kiểm soát |
| Không lưu seed/version | Không tái lập lỗi | Deterministic seed và dataset release |
| Chỉ đếm số record | Không biết coverage theo rule/process | Ma trận coverage nhiều chiều |
| Bỏ qua ngày hiệu lực | Kết quả sai kỳ | Lưu business date, timestamp và timezone |
| Không test duplicate/retry | Ghi nhận giao dịch hai lần | Event ID, idempotency và statement duplicate |
| Dữ liệu UAT không được business xác nhận | Người dùng không tin kết quả | Process Owner ký fixture và expected result |
| Xóa chứng từ posted để cleanup | Mất audit | Reversal/restore theo cơ chế được duyệt |
| Test data không có owner | Dữ liệu cũ, sai và không ai chịu trách nhiệm | Dataset owner, SLA và lifecycle |
| Cấp quyền rộng cho tester | Thay đổi dữ liệu ngoài phạm vi | Least privilege và audit |
| Chỉ tạo record mà không tạo quan hệ | Transaction fail hoặc test không đại diện | Tạo fixture theo dependency graph |

## 25. Checklist nghiệm thu dữ liệu kiểm thử đại diện

- [ ] Mục tiêu, phạm vi và loại kiểm thử đã xác định.
- [ ] Test data requirement liên kết với test case và business process.
- [ ] Có master, reference, transaction, identity và integration data phù hợp.
- [ ] Có happy path, boundary, negative, exception và recovery data.
- [ ] Dữ liệu có quan hệ cha-con và referential integrity.
- [ ] Có trạng thái, ngày hiệu lực, timezone và cut-off phù hợp.
- [ ] Có dữ liệu nhiều pháp nhân/site/currency/UOM nếu thuộc scope.
- [ ] Các ngoại lệ có severity, owner, expected result và recovery rule.
- [ ] Dữ liệu synthetic hoặc masked theo chính sách đã phê duyệt.
- [ ] Không có PII, credential, token hoặc bank detail thật không cần thiết.
- [ ] Masking bảo toàn join và mapping cần thiết.
- [ ] Dataset có ID, version, seed, snapshot và control totals.
- [ ] Setup/teardown/reset/refresh có runbook.
- [ ] Test fixture được cô lập hoặc có lịch chạy tránh xung đột.
- [ ] Data quality validation hoàn tất.
- [ ] Test data access theo least privilege và có audit.
- [ ] SIT có end-to-end và interface success/failure/retry/duplicate.
- [ ] UAT được Process Owner xác nhận.
- [ ] Performance dataset có volume và distribution phù hợp.
- [ ] Security dataset có role, scope, SoD và lifecycle exception.
- [ ] Migration dataset có source key, target key, crosswalk và disposition.
- [ ] Expected result và evidence được lưu cùng test execution.
- [ ] Data drift, refresh và retention có owner.
- [ ] Các exception critical được kiểm thử và không còn khoảng trống chưa chấp nhận.
- [ ] Test Data Lead, Test Manager, Business Owner và Security/Privacy ký nghiệm thu.

**Ghi nhớ:** Dữ liệu kiểm thử đại diện phải tái hiện được cấu trúc, quan hệ, trạng thái, quy mô và rủi ro của quy trình ERP. Một bộ dữ liệu tốt có cả trường hợp hợp lệ, ranh giới, sai lệch và ngoại lệ có chủ đích; mỗi fixture có expected result và bằng chứng. Synthetic hoặc masked data phải được quản lý theo quyền, version, seed, refresh và cleanup. Chất lượng test data quyết định mức độ tin cậy của SIT, UAT, migration rehearsal và quyết định go-live.
