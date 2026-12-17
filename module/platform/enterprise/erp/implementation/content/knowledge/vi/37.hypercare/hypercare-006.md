# Kiểm soát sửa dữ liệu production bằng phê duyệt và lưu vết

## 1. Mục tiêu: sửa đúng dữ liệu mà vẫn bảo toàn kiểm soát

Sau khi ERP go-live, hypercare là giai đoạn đội dự án và đội vận hành theo dõi sát hệ thống, xử lý lỗi phát sinh và hỗ trợ người dùng ổn định công việc. Trong giai đoạn này, áp lực xử lý nhanh thường cao: đơn hàng đang chờ giao, invoice bị treo, tồn kho không khớp, master data sai hoặc một interface đã ghi nhận dữ liệu không đúng. Một yêu cầu “sửa giúp bản ghi này ngay” có thể ảnh hưởng đến nhiều module, báo cáo, đối soát và nghĩa vụ kiểm toán.

Sửa dữ liệu production là hành động thay đổi dữ liệu đang được sử dụng cho hoạt động thật của doanh nghiệp. Hành động này có thể tác động đến giao dịch, tồn kho, công nợ, doanh thu, thuế, quyền truy cập, báo cáo và các hệ thống tích hợp. Vì vậy, mọi sửa đổi phải có lý do nghiệp vụ, người chịu trách nhiệm, phê duyệt đúng thẩm quyền, phương pháp thực hiện được hỗ trợ, bằng chứng trước/sau và xác minh độc lập.

Trong module **ERP_IMPLEMENTATION**, bài học này tập trung vào kiểm soát sửa dữ liệu production trong hypercare, khi doanh nghiệp cần khắc phục lỗi nhưng vẫn phải bảo vệ tính toàn vẹn dữ liệu và dấu vết kiểm toán.

Sau bài học, người học có thể:

1. Phân biệt sửa master data, sửa dữ liệu giao dịch chưa post và điều chỉnh giao dịch đã post.
2. Tiếp nhận và phân loại yêu cầu sửa dữ liệu production.
3. Đánh giá tác động tới quy trình, số dư, tồn kho, quyền, báo cáo và interface.
4. Xác định người yêu cầu, data owner, approver, executor và verifier.
5. Áp dụng phân tách nhiệm vụ và nguyên tắc quyền tối thiểu.
6. Thực hiện sửa bằng workflow/công cụ được phê duyệt, có kiểm soát trước và sau.
7. Xử lý sai sót bằng reversal/compensating transaction khi không thể sửa trực tiếp.
8. Quản lý yêu cầu khẩn cấp, lưu audit trail và theo dõi sau sửa.

**Đầu ra cần có** là data correction request, impact assessment, approval record, execution log, before/after evidence, reconciliation result, verification sign-off và audit trail.

## 2. Phạm vi và nguyên tắc kiểm soát

### 2.1. Dữ liệu production là gì?

Dữ liệu production là dữ liệu đang được hệ thống thật sử dụng để vận hành, ghi nhận nghĩa vụ hoặc cung cấp thông tin chính thức. Bao gồm:

- Master data: customer, vendor, item, chart of accounts, bank details, employee, warehouse và các mã tham chiếu.
- Transaction data: sales order, purchase order, goods receipt, goods issue, invoice, payment, journal, return và production order.
- Reference/configuration data có ảnh hưởng trực tiếp đến cách giao dịch được xử lý.
- Trạng thái, quan hệ tham chiếu, ownership và thông tin audit của bản ghi.

Không phải mọi cấu hình đều là “sửa dữ liệu”. Thay đổi workflow, role, pricing rule hoặc interface mapping có thể thuộc change management/release management và cần quy trình phê duyệt tương ứng.

### 2.2. Nguyên tắc cốt lõi

- **Có yêu cầu:** không sửa theo lời nhắn không chính thức hoặc yêu cầu miệng không truy vết.
- **Có owner:** data/process owner chịu trách nhiệm xác nhận giá trị đúng.
- **Có phê duyệt:** approver độc lập xác nhận lý do, phạm vi và rủi ro.
- **Có phân tách nhiệm vụ:** người yêu cầu, người duyệt, người thực hiện và người xác minh được phân vai phù hợp.
- **Có phương pháp được hỗ trợ:** dùng chức năng ERP, workflow, API hoặc công cụ chính thức đã được kiểm soát.
- **Có bằng chứng:** lưu trạng thái trước/sau, actor, timestamp, lý do và kết quả.
- **Có xác minh:** kiểm tra tác động và đối soát sau khi sửa.
- **Có thể truy nguyên:** giữ liên kết từ yêu cầu tới bản ghi, chứng từ, approval và log.

### 2.3. Không xóa dấu vết để làm sạch dữ liệu

Sửa dữ liệu không được làm mất lịch sử giao dịch, audit log hoặc nguồn gốc của thay đổi. Không xóa log, ghi đè file nguồn hoặc thay đổi trực tiếp database để che lỗi. Nếu nghiệp vụ cần điều chỉnh giao dịch đã ghi sổ, dùng reversal, credit/debit note hoặc chứng từ điều chỉnh theo policy và cấu hình được phê duyệt.

### 2.4. Tốc độ xử lý không thay thế kiểm soát

SLA hypercare cần nhanh, nhưng tốc độ không phải lý do bỏ qua phê duyệt. Yêu cầu khẩn cấp phải có luồng khẩn cấp được định nghĩa trước, giới hạn phạm vi, ghi nhận đầy đủ và review sau thực hiện theo chính sách. Không tự tạo ngoại lệ chỉ vì người yêu cầu nói giao dịch đang gấp.

## 3. Phân loại yêu cầu sửa dữ liệu

### 3.1. Sửa master data

Ví dụ:

- Sửa địa chỉ giao hàng của customer.
- Bổ sung thông tin phân loại item.
- Điều chỉnh payment terms theo hợp đồng đã duyệt.
- Sửa bank details của vendor sau xác minh độc lập.
- Sửa mapping warehouse/location theo quy tắc dữ liệu.

Master data có thể ảnh hưởng nhiều giao dịch tương lai hoặc báo cáo lịch sử. Cần xác định ngày hiệu lực, phạm vi pháp nhân và các giao dịch đã tham chiếu đến bản ghi.

### 3.2. Sửa giao dịch chưa post

Ví dụ:

- Sales order chưa release sai ngày giao.
- Purchase requisition chưa approve sai cost center.
- Goods receipt chưa post sai số lượng.
- Invoice draft sai reference.

Có thể sửa hoặc hủy/recreate nếu workflow cho phép. Cần kiểm tra giao dịch đã được downstream system nhận chưa, đã reserve tồn hay kích hoạt approval chưa.

### 3.3. Giao dịch đã post hoặc đã tạo nghĩa vụ

Ví dụ:

- Invoice đã post vào AR/AP.
- Goods issue đã cập nhật tồn và COGS.
- Payment đã được gửi ngân hàng hoặc đã đối soát.
- Journal đã ghi vào GL.
- Credit note đã giảm công nợ.

Không sửa trực tiếp giá trị đã post như thể giao dịch chưa từng xảy ra. Thông thường cần reversal, adjustment document hoặc quy trình correction chính thức để bảo toàn audit trail và kỳ kế toán.

### 3.4. Sửa dữ liệu tích hợp

Nếu nguồn ngoài gửi sai dữ liệu, cần xác định hệ thống có thẩm quyền (system of record), message ID, trạng thái queue và liệu target đã commit hay chưa. Sửa payload ở middleware không tự động sửa giao dịch đã được ERP ghi nhận. Phải kiểm tra cả source, middleware và target để tránh xử lý hai lần.

### 3.5. Sửa quyền và dữ liệu nhạy cảm

Yêu cầu thay đổi quyền, bank details, thông tin nhân sự hoặc dữ liệu định danh cần kiểm soát tăng cường. Xác minh danh tính người yêu cầu qua kênh tin cậy, kiểm tra authority, giới hạn người xem và che dữ liệu nhạy cảm trong evidence.

## 4. Luồng xử lý data correction request

~~~mermaid
flowchart TD
    A["Người dùng gửi yêu cầu có mã"] --> B["Service desk phân loại và xác minh"]
    B --> C["Data/process owner xác nhận giá trị đúng"]
    C --> D["Đánh giá tác động và phương án"]
    D --> E{"Có cần phê duyệt?"}
    E -->|Không, theo policy| F["Ghi căn cứ miễn phê duyệt"]
    E -->|Có| G["Approver độc lập phê duyệt"]
    F --> H["Executor chuẩn bị và kiểm tra"]
    G --> H
    H --> I["Thực hiện qua công cụ được hỗ trợ"]
    I --> J["Verifier kiểm tra trước/sau và tác động"]
    J --> K{"Kết quả đạt?"}
    K -->|Có| L["Đóng yêu cầu, lưu audit trail"]
    K -->|Không| M["Dừng, rollback/reversal hoặc escalation"]
    M --> D
~~~

Không bỏ qua bước xác minh owner hoặc impact assessment chỉ vì yêu cầu được chuyển qua nhiều nhóm. Mỗi bước cần timestamp, người chịu trách nhiệm và trạng thái.

## 5. Nội dung bắt buộc của yêu cầu sửa dữ liệu

### 5.1. Thông tin nhận diện

Mỗi request cần:

- Request ID duy nhất.
- Ngày giờ gửi và người yêu cầu.
- Phòng ban, legal entity và contact.
- Môi trường production và module liên quan.
- Business process bị ảnh hưởng.
- Mã bản ghi/chứng từ đầy đủ.
- Mức độ ảnh hưởng và thời hạn cần xử lý.

### 5.2. Mô tả vấn đề

Ghi rõ:

- Giá trị hiện tại.
- Giá trị mong muốn.
- Vì sao giá trị hiện tại sai.
- Nguồn chứng minh giá trị đúng.
- Thời điểm lỗi bắt đầu và cách phát hiện.
- Các giao dịch đã bị ảnh hưởng.
- Hệ thống/đối tác downstream có thể đã nhận dữ liệu chưa.

Không dùng mô tả chung như “data wrong” hoặc “please fix ASAP”. Phải nêu bản ghi và trường cụ thể, tránh gửi cả file chứa dữ liệu không liên quan.

### 5.3. Bằng chứng nghiệp vụ

Tùy loại dữ liệu, bằng chứng có thể là:

- Hợp đồng hoặc phụ lục đã duyệt.
- Chứng từ gốc.
- Xác nhận của data owner.
- Biên bản kiểm kê hoặc reconciliation.
- Kết quả xác minh qua đầu mối đã đăng ký.
- Approval workflow hoặc quyết định có thẩm quyền.

Bằng chứng phải đúng phiên bản, đúng đối tượng và còn hiệu lực tại thời điểm sửa.

### 5.4. Trạng thái request

New → Triaged → Pending Owner Validation → Pending Approval → Approved → Scheduled → Executed → Verified → Closed.

Các trạng thái bổ sung:

- Rejected: yêu cầu không hợp lệ hoặc không đủ căn cứ.
- On Hold: chờ phụ thuộc hoặc cửa sổ xử lý.
- Failed: thực hiện không thành công.
- Reopened: xác minh phát hiện lỗi hoặc tác động chưa được xử lý.

Không đánh dấu Closed khi mới thực hiện xong mà chưa có verifier xác nhận.

## 6. Đánh giá tác động trước khi phê duyệt

### 6.1. Xác định phạm vi ảnh hưởng

Trước khi duyệt, phải xác định bản ghi được sửa có quan hệ với:

- Đơn hàng, invoice, receipt, payment hoặc journal.
- Tồn kho, lot/serial, warehouse và reservation.
- Customer/vendor, hợp đồng, payment terms và bank details.
- Legal entity, ledger, account, tax code và kỳ kế toán.
- Workflow, approval, role và data access.
- Interface, portal, ngân hàng, WMS, logistics hoặc báo cáo.

Một trường master data có thể ảnh hưởng hàng trăm giao dịch. Không đánh giá rủi ro chỉ theo số dòng cần sửa.

### 6.2. Phân tích theo chiều tác động

| Chiều | Câu hỏi |
|---|---|
| Nghiệp vụ | Quy trình nào đang dừng hoặc sẽ thay đổi? |
| Tài chính | Có ảnh hưởng AR/AP, doanh thu, COGS, GL, thuế hoặc kỳ đã khóa không? |
| Vận hành | Có ảnh hưởng giao hàng, sản xuất, tồn khả dụng hoặc SLA không? |
| Dữ liệu | Có bản ghi liên quan, duplicate hoặc mapping phụ thuộc không? |
| Tích hợp | Dữ liệu đã được gửi/nhận ở hệ thống khác chưa? |
| Bảo mật | Có thay đổi quyền hoặc dữ liệu nhạy cảm không? |
| Báo cáo/kiểm toán | Có cần restatement, reconciliation hoặc giải trình không? |
| Thời gian | Có cửa sổ bảo trì và thời gian kiểm chứng đủ không? |

### 6.3. Xác định mức độ rủi ro

Có thể phân loại:

- **Thấp:** thay đổi đơn lẻ, không ảnh hưởng giao dịch đã post, không có tác động downstream đáng kể.
- **Trung bình:** ảnh hưởng một quy trình hoặc nhiều bản ghi nhưng có thể kiểm soát bằng phê duyệt và đối soát.
- **Cao:** ảnh hưởng tiền, tồn kho, quyền, nhiều pháp nhân, kỳ kế toán hoặc nhiều hệ thống.
- **Nghiêm trọng:** có nguy cơ thanh toán sai, mất dữ liệu, sai số dư trọng yếu, truy cập trái phép hoặc gián đoạn quy trình cốt lõi.

Ngưỡng cụ thể phải theo chính sách doanh nghiệp. Không tự đặt mức tiền miễn phê duyệt nếu chưa có authority matrix.

### 6.4. Kiểm tra phạm vi batch

Nếu yêu cầu sửa nhiều bản ghi, phải xác định:

- Danh sách đầy đủ source/target IDs.
- Số lượng bản ghi dự kiến.
- Tổng giá trị/quantity trước và sau.
- Bộ lọc tạo danh sách.
- Các bản ghi bị loại và lý do.
- Khả năng rollback hoặc phục hồi batch.

Không dùng câu “sửa toàn bộ nhóm này” nếu không có tiêu chí chọn bản ghi và danh sách preview để người duyệt kiểm tra.

## 7. Phê duyệt và phân tách nhiệm vụ

### 7.1. Các vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Requester | Nêu vấn đề, bản ghi và bằng chứng |
| Data owner | Xác nhận giá trị đúng và quyền sở hữu dữ liệu |
| Process owner | Đánh giá tác động nghiệp vụ và cách xử lý |
| Approver | Duyệt phạm vi, rủi ro, phương pháp và thời điểm |
| Executor | Thực hiện đúng nội dung được duyệt |
| Verifier | Kiểm tra kết quả độc lập và đối soát |
| Service desk/hypercare lead | Quản lý ticket, SLA và escalation |
| Security/Finance/IT owner | Tham gia khi thay đổi thuộc quyền, tài chính hoặc kỹ thuật |

### 7.2. Phân tách nhiệm vụ

Người tạo yêu cầu không tự duyệt yêu cầu của mình. Người thực hiện không tự xác nhận độc lập kết quả đối với thay đổi rủi ro cao. Data owner xác nhận nội dung đúng nhưng không nhất thiết là người có quyền cho phép triển khai. Approver phải có thẩm quyền theo delegation of authority.

Trong đội nhỏ, một người có thể giữ nhiều vai trò ở yêu cầu rủi ro thấp nếu policy cho phép, nhưng cần ghi rõ và có review bù trừ. Với bank details, payment, GL, quyền admin hoặc dữ liệu nhạy cảm, phải có kiểm soát độc lập phù hợp.

### 7.3. Ma trận phê duyệt tham khảo

| Loại thay đổi | Xác nhận nghiệp vụ | Phê duyệt bổ sung |
|---|---|---|
| Địa chỉ liên hệ không ảnh hưởng giao dịch | Data owner | Theo policy master data |
| Customer/vendor payment terms | Data owner + process owner | Finance/credit approver |
| Vendor bank details | Vendor master owner | Xác minh độc lập và Finance/Treasury approver |
| Item/UoM/valuation | Inventory/data owner | Cost/Finance approver |
| Giao dịch chưa post | Process owner | Approver theo workflow |
| Giao dịch đã post | Finance/process owner | Finance Controller và authority phù hợp |
| Role/admin access | System owner | Security owner/authorized approver |
| Batch correction | Data owner + process owner | Approver theo tổng phạm vi và rủi ro |

Bảng là mẫu tham khảo. Doanh nghiệp phải dùng authority matrix, policy và hợp đồng thực tế.

### 7.4. Nội dung phê duyệt

Approver phải thấy:

- Request ID và mục đích.
- Bản ghi/trường bị ảnh hưởng.
- Giá trị hiện tại và giá trị đề xuất.
- Nguồn xác minh.
- Impact assessment và mức rủi ro.
- Phương pháp thực hiện.
- Kế hoạch kiểm tra/rollback.
- Thời gian thực hiện.
- Người executor và verifier.

Phê duyệt chung chung như “OK, proceed” không đủ nếu không thể xác định nội dung đã duyệt. Gắn approval với request version hoặc snapshot để không thay đổi nội dung sau khi duyệt.

### 7.5. Thay đổi sau khi đã duyệt

Nếu đổi bản ghi, giá trị, số lượng, phạm vi batch hoặc phương pháp thực hiện, request phải quay lại bước đánh giá và phê duyệt. Không dùng approval cũ cho một thay đổi có nội dung khác.

## 8. Chuẩn bị trước khi sửa production

### 8.1. Kiểm tra request và target

- Đối chiếu request ID, object type và record ID.
- Xác nhận legal entity/client/tenant.
- Xác nhận trạng thái hiện tại và người sở hữu.
- Kiểm tra không có request trùng đang mở.
- Xác nhận giá trị hiện tại vẫn giống trạng thái đã được duyệt.
- Kiểm tra bản ghi có đang bị khóa hoặc được xử lý đồng thời không.

Nếu trạng thái đã thay đổi kể từ khi phê duyệt, dừng và đánh giá lại. Không thực hiện theo screenshot cũ khi bản ghi production đã thay đổi.

### 8.2. Xác định phương pháp

Ưu tiên theo thứ tự:

1. Chức năng correction/maintenance chính thức trong ERP.
2. Workflow hoặc quy trình nghiệp vụ được cấu hình và kiểm soát.
3. API/import utility chính thức có validation, logging và quyền phù hợp.
4. Công cụ kỹ thuật do nhà cung cấp hỗ trợ, có tài liệu, phê duyệt và audit.

Thay đổi trực tiếp database bằng SQL hoặc script ngoài cơ chế được hỗ trợ không phải phương pháp mặc định. Chỉ xem xét khi nhà cung cấp và system owner có quy trình được phê duyệt, đánh giá rủi ro, backup/restore, giới hạn phạm vi, người review và bằng chứng đầy đủ. Không thực hiện update/delete trực tiếp để bỏ qua workflow hoặc audit.

### 8.3. Kiểm tra tác động phụ

Trước khi sửa, xác định liệu thay đổi có kích hoạt:

- Workflow hoặc approval mới.
- Recalculation hoặc repricing.
- Posting/reversal.
- Reservation hoặc inventory movement.
- Outbound interface/message.
- Thay đổi báo cáo hoặc aging.
- Thay đổi quyền truy cập.

Nếu không hiểu side effect, yêu cầu vendor/system owner giải thích trước khi duyệt.

### 8.4. Kế hoạch thực hiện

Ghi rõ:

- Người thực hiện và người chứng kiến/reviewer.
- Cửa sổ thời gian.
- Các bước thao tác và precondition.
- Bản ghi cần khóa hoặc ngăn cập nhật đồng thời.
- Backup/export/evidence trước sửa.
- Kết quả mong đợi và truy vấn/báo cáo xác minh.
- Điểm dừng và phương án phục hồi.

### 8.5. Thử nghiệm ngoài production

Nếu thay đổi có thể tái hiện trong môi trường test, kiểm tra phương pháp và kết quả ở môi trường tương ứng trước khi thực hiện production. Dữ liệu test phải đủ giống về cấu trúc nhưng không làm lộ dữ liệu thật. Test thành công không thay thế approval production.

## 9. Thực hiện sửa có kiểm soát

### 9.1. Nguyên tắc khi thực hiện

- Chỉ sửa đúng object, field và phạm vi được duyệt.
- Dùng tài khoản cá nhân được cấp quyền cần thiết.
- Không chia sẻ tài khoản admin hoặc dùng tài khoản chung không truy vết.
- Không thực hiện thêm thay đổi tiện tay trong cùng phiên.
- Ghi timestamp, transaction ID và kết quả hệ thống.
- Dừng ngay khi dữ liệu thực tế khác precondition hoặc có side effect ngoài dự kiến.

### 9.2. Thực hiện theo batch

Với batch correction:

1. Tạo danh sách preview và số lượng record.
2. Đối chiếu danh sách với tiêu chí chọn.
3. Approver xác nhận đúng phạm vi.
4. Chạy thử/validate nếu công cụ hỗ trợ.
5. Chia batch theo kích thước có thể kiểm soát.
6. Ghi từng batch ID và kết quả accepted/rejected.
7. Đối chiếu control totals sau mỗi batch.
8. Dừng nếu có sai lệch ngoài tolerance được duyệt.

Không chạy lại toàn bộ batch khi chỉ một phần thất bại nếu chưa biết công cụ xử lý record đã commit thế nào. Phải xác định idempotency và danh sách record thực sự thành công.

### 9.3. Ghi nhận trạng thái

Trước và sau mỗi thao tác cần lưu:

- Record ID và object type.
- Field/value trước và sau.
- Người thực hiện và thời điểm.
- Request/approval ID.
- Công cụ, transaction ID hoặc job ID.
- Thông báo thành công/lỗi.
- Số dòng affected hoặc trạng thái commit.

### 9.4. Tránh sửa ngoài giờ mà không có giám sát

Nếu thực hiện ngoài giờ, phải có người trực chịu trách nhiệm, kênh escalation và người xác minh sẵn sàng. Không để một thay đổi rủi ro cao chạy tự động mà không có monitoring hoặc khả năng dừng.

## 10. Xác minh sau sửa và đối soát

### 10.1. Verifier kiểm tra độc lập

Verifier cần khác executor đối với thay đổi có rủi ro đáng kể. Họ kiểm tra:

- Đúng record và field.
- Giá trị mới khớp request đã duyệt.
- Không thay đổi record ngoài phạm vi.
- Workflow/trạng thái đúng.
- Quan hệ tham chiếu còn hợp lệ.
- Không phát sinh duplicate hoặc side effect ngoài dự kiến.
- Audit log có đủ actor, timestamp và reason.

### 10.2. Kiểm tra theo domain

| Domain | Kiểm tra sau sửa |
|---|---|
| Customer/vendor | Mã, pháp nhân, địa chỉ, payment terms, bank details và giao dịch liên quan |
| AR/AP | Open amount, due date, partner, invoice reference, aging và control account |
| Inventory | Item, UoM, lot, location, stock status, quantity và valuation |
| Fixed assets | Asset ID, class, gross cost, depreciation, NBV và GL |
| Sales/purchasing | Order status, approval, delivery, invoice và remaining quantity |
| Security | Role, data scope, approval routing và access log |
| Integration | Message ID, source/target status, retry và downstream confirmation |

### 10.3. Đối chiếu trước/sau

Với thay đổi một bản ghi, ghi rõ giá trị trước, giá trị sau và lý do. Với batch, so:

- Record count trước/sau.
- Số record thành công, bị từ chối và chưa xử lý.
- Tổng quantity/amount theo currency và legal entity.
- Các bản ghi liên quan và trạng thái.
- Chênh lệch được duyệt và chênh lệch ngoài dự kiến.

Nếu sửa master data, cần kiểm tra một số giao dịch tiêu biểu đã tham chiếu tới bản ghi để xác định thay đổi có làm thay đổi báo cáo hoặc cách hiển thị lịch sử không.

### 10.4. Reconciliation và xác nhận đóng

Request chỉ được đóng khi:

- Kết quả đúng với approval.
- Verifier ký xác nhận.
- Đối soát liên quan đạt.
- Không còn side effect chưa giải quyết.
- Evidence được gắn với request.
- Người yêu cầu/process owner được thông báo kết quả.

Nếu không đạt, chuyển Failed/Reopened và kích hoạt phương án xử lý; không chỉnh sửa ticket để thể hiện thành công.

## 11. Reversal, correction document và rollback

### 11.1. Không phải mọi thay đổi đều có thể rollback

Một số trường master data có thể trả về giá trị trước nếu chưa có giao dịch phụ thuộc. Nhưng invoice đã post, payment đã gửi ngân hàng hoặc goods issue đã ảnh hưởng tồn kho không thể luôn được “undo” bằng cách ghi lại giá trị cũ.

Phải phân biệt:

- **Rollback kỹ thuật:** khôi phục trạng thái dữ liệu/hệ thống trước thay đổi trong phạm vi được hỗ trợ.
- **Reversal nghiệp vụ:** tạo chứng từ đảo hoặc giao dịch bù trừ theo quy tắc kế toán/nghiệp vụ.
- **Correction document:** tạo chứng từ điều chỉnh, credit/debit note hoặc thay thế hợp lệ.

### 11.2. Giao dịch đã post

Nếu invoice đã post sai customer hoặc amount:

- Không sửa trực tiếp header/line đã post nếu hệ thống/policy không cho phép.
- Xác định kỳ kế toán, thuế và chứng từ liên quan.
- Finance owner đánh giá reversal/credit note/rebill.
- Approver phê duyệt phương án và kỳ ghi nhận.
- Tạo chứng từ điều chỉnh có tham chiếu chứng từ gốc.
- Đối chiếu AR/AP, revenue/expense, tax và GL.
- Lưu liên kết giữa chứng từ gốc và chứng từ điều chỉnh.

Nếu kỳ đã khóa, phải theo quy trình mở kỳ/điều chỉnh kỳ được phê duyệt; không tự thay ngày chứng từ để né khóa.

### 11.3. Payment và ngân hàng

Nếu payment đã gửi ngân hàng, sửa record trong ERP không thu hồi được lệnh đã gửi. Cần xác minh trạng thái với ngân hàng qua kênh chính thức, phối hợp Treasury, xử lý recall/stop/return theo quy trình ngân hàng và ghi nhận chứng từ liên quan. Không tạo payment thứ hai chỉ để “sửa nhanh” khi chưa xác định payment đầu tiên đã được thực hiện hay chưa.

### 11.4. Tồn kho và vận hành vật lý

Nếu goods issue/receipt đã post, cần kiểm tra vật lý và chứng từ. Có thể cần goods movement đảo hoặc inventory adjustment có phê duyệt. Không tăng/giảm số lượng chỉ để làm cho báo cáo khớp nếu chưa xác minh hàng thực tế, lot, location và stock status.

### 11.5. Điều kiện rollback

Rollback hoặc dừng xử lý khi:

- Target record không đúng đối tượng.
- Số lượng/giá trị affected vượt phạm vi.
- Audit log không ghi nhận.
- Có duplicate hoặc message đã commit không rõ trạng thái.
- Số dư/subledger/GL không khớp.
- Không thể phục hồi trong cửa sổ được duyệt.
- Phát hiện yêu cầu/phê duyệt không hợp lệ.

Ghi quyết định dừng, trạng thái thực tế, dữ liệu đã thay đổi và phương án khắc phục. Không chạy lại thao tác trước khi biết chính xác trạng thái commit.

## 12. Audit trail và quản lý bằng chứng

### 12.1. Các trường cần có

Audit trail tối thiểu nên ghi:

- Request ID và approval ID.
- Object type, record ID và legal entity.
- Field/value trước và sau.
- Reason code và mô tả nghiệp vụ.
- Requester, data owner, approver, executor và verifier.
- Timestamp và timezone.
- Tool/transaction/job/API ID.
- Kết quả, status và affected record count.
- Liên kết evidence, defect/incident và reconciliation.

### 12.2. Bảo vệ log

Audit log phải được bảo vệ khỏi sửa/xóa trái phép, giới hạn quyền xem và có retention theo policy. Nếu hệ thống không lưu đủ field-level history, cần bổ sung evidence trong ticket hoặc cơ chế logging được phê duyệt.

Không dùng screenshot thay thế log nếu cần chứng minh actor và thời điểm. Screenshot hữu ích để minh họa, nhưng nên liên kết với transaction ID, audit event hoặc report.

### 12.3. Bảo vệ dữ liệu nhạy cảm

- Che số tài khoản, mã định danh và thông tin cá nhân không cần thiết.
- Không lưu password, token, secret hoặc private key trong ticket.
- Chỉ cấp quyền xem evidence cho người có nhu cầu.
- Dùng kênh lưu trữ đã được phê duyệt.
- Không gửi file production qua chat/email cá nhân.

### 12.4. Khả năng truy vết

Người kiểm toán hoặc process owner cần truy được từ request tới:

1. Lý do và nguồn xác minh.
2. Phê duyệt và thẩm quyền.
3. Thao tác đã thực hiện.
4. Kết quả trước/sau.
5. Đối soát và xác nhận độc lập.
6. Các giao dịch điều chỉnh/reversal phát sinh.

## 13. Xử lý khẩn cấp trong hypercare

### 13.1. Khi nào được xem là khẩn cấp?

Ví dụ:

- Giao dịch trọng yếu bị chặn và có nguy cơ dừng vận hành.
- Sai dữ liệu có thể gây thanh toán sai hoặc giao hàng sai.
- Lỗi quyền tạo nguy cơ truy cập trái phép.
- Interface tạo duplicate trên quy mô lớn.
- Số dư hoặc tồn kho sai có ảnh hưởng tức thời.

Mức khẩn cấp phải được phân loại theo business impact, không chỉ theo cấp bậc hoặc mức độ thúc giục của người yêu cầu.

### 13.2. Luồng khẩn cấp

1. Ghi incident/request ID ngay khi nhận.
2. Xác định phạm vi, mức ảnh hưởng và biện pháp containment.
3. Liên hệ data/process owner và approver trực.
4. Xác nhận phương án sửa và giới hạn phạm vi.
5. Ghi approval khẩn cấp theo kênh chính thức.
6. Thực hiện bởi executor được cấp quyền.
7. Verifier kiểm tra ngay sau thao tác.
8. Hoàn thiện evidence và post-action review theo SLA/policy.

Nếu policy cho phép phê duyệt bổ sung sau khi containment, phải ghi rõ căn cứ, người cho phép, thời hạn review và điều kiện dừng. Không tự áp dụng cơ chế hậu kiểm nếu doanh nghiệp chưa phê duyệt.

### 13.3. Containment trước correction

Trong một số trường hợp, cần khóa giao dịch, đặt record vào hold, dừng interface hoặc thu hồi quyền tạm thời trước khi sửa. Containment giúp ngăn tác động lan rộng; nó cũng phải được phê duyệt, giới hạn thời gian và ghi audit.

### 13.4. Không biến quyền khẩn cấp thành quyền thường trực

Emergency access phải:

- Cấp theo người dùng cụ thể.
- Giới hạn object, action và thời gian.
- Có approval và ticket liên kết.
- Ghi session/action log.
- Thu hồi ngay sau khi hoàn tất.
- Review độc lập các thao tác đã thực hiện.

## 14. SLA, ưu tiên và điều phối hypercare

### 14.1. Phân biệt thời gian phản hồi và thời gian sửa

SLA cần phân biệt:

- Acknowledge: xác nhận đã nhận.
- Triage: phân loại và xác định owner.
- Owner validation: xác nhận giá trị đúng.
- Approval: hoàn tất phê duyệt.
- Execution: thực hiện thay đổi.
- Verification: kiểm tra và đối soát.

Không cam kết thời gian sửa trước khi biết loại dữ liệu, phụ thuộc, cửa sổ nghiệp vụ và cấp phê duyệt.

### 14.2. Ưu tiên tham khảo

| Priority | Tác động | Cách điều phối |
|---|---|---|
| P1 | Dừng quy trình trọng yếu, rủi ro tiền/dữ liệu/quyền nghiêm trọng | Incident bridge, owner và approver trực, containment ngay |
| P2 | Nhiều người dùng hoặc một quy trình quan trọng bị ảnh hưởng | Ưu tiên trong ca, theo dõi tiến độ và escalation |
| P3 | Một nhóm/người dùng có workaround kiểm soát | Xử lý theo backlog và SLA |
| P4 | Cải thiện hoặc dữ liệu không ảnh hưởng giao dịch đang chạy | Lập kế hoạch thay đổi chuẩn |

Priority không thay thế severity và risk assessment. Một yêu cầu ít gấp nhưng liên quan bank details có thể vẫn cần kiểm soát cao.

### 14.3. Hypercare dashboard

Theo dõi:

- Số request mới, đang chờ owner, chờ approval, đang thực hiện và đã xác minh.
- Aging theo priority và domain.
- Tỷ lệ request bị trả lại do thiếu bằng chứng.
- Tỷ lệ sửa thành công lần đầu.
- Số lỗi tái phát và reversal.
- Số yêu cầu batch và affected record count.
- Số emergency access và kết quả review.
- Thời gian từ execute tới verify.

### 14.4. Họp triage

Triage định kỳ cần có service desk, process/data owner, IT, Finance/Security khi liên quan. Mỗi request phải có owner, next action, due date và dependency. Các yêu cầu trùng nguyên nhân nên được gom thành problem record để xử lý root cause, không chỉ sửa từng bản ghi.

## 15. Mẫu data correction request và execution record

### 15.1. Mẫu yêu cầu

| Trường | Ví dụ minh họa |
|---|---|
| Request ID | DCR-2026-0042 |
| Object | Customer master |
| Record ID | CUST-0091 |
| Field | Payment terms |
| Current value | NET30 |
| Requested value | NET45 |
| Reason | Phụ lục hợp đồng đã được ký và có hiệu lực |
| Effective date | 01/10/2026 |
| Evidence | Contract addendum ID và approval |
| Owner | Customer Data Owner |
| Process impact | AR due date cho invoice phát sinh sau ngày hiệu lực |
| Risk | Trung bình, cần kiểm tra các invoice đã tạo |
| Approver | Finance/AR process owner theo authority matrix |
| Executor | Master Data Operator |
| Verifier | AR Control Analyst |

Đây là dữ liệu minh họa. Không dùng mã hoặc giá trị ví dụ làm dữ liệu production thực tế.

### 15.2. Mẫu impact assessment

Trước khi phê duyệt, ghi:

- Bản ghi và trường bị ảnh hưởng.
- Số lượng giao dịch liên quan.
- Giao dịch đã post/chưa post.
- Ngày hiệu lực và phạm vi pháp nhân.
- Hệ thống downstream và interface.
- Báo cáo/aging/statement bị ảnh hưởng.
- Rủi ro, containment và phương án phục hồi.
- Phương pháp thực hiện và tiêu chí xác minh.

### 15.3. Mẫu execution record

| Trường | Giá trị cần lưu |
|---|---|
| Request/approval ID | Mã ticket và approval version |
| Target | Object, record ID, legal entity |
| Before | Giá trị trước sửa |
| After | Giá trị sau sửa |
| Executed by | User ID |
| Timestamp | Ngày giờ và timezone |
| Tool/transaction | ERP transaction/API/job ID |
| Result | Success/Partial/Failed |
| Affected records | Số lượng thực tế |
| Evidence | Audit log, screenshot, report |
| Verified by | User ID của verifier |
| Reconciliation | Kết quả kiểm tra |

### 15.4. Mẫu quyết định đóng

Request có thể đóng khi có:

- Approval hợp lệ.
- Execution result khớp nội dung đã duyệt.
- Verifier xác nhận.
- Tác động liên quan đã được đối chiếu.
- Defect/problem liên quan đã được liên kết.
- Người yêu cầu và process owner đã nhận kết quả.

## 16. RACI cho kiểm soát sửa dữ liệu production

| Hoạt động | Requester | Data owner | Process owner | Approver | Executor | Verifier |
|---|---|---|---|---|---|---|
| Tạo request và bằng chứng | R | C | C | I | I | I |
| Xác nhận giá trị đúng | C | A/R | C | I | I | I |
| Đánh giá tác động | C | R | A/R | C | C | C |
| Phê duyệt thay đổi | I | C | C | A/R | I | I |
| Thực hiện | I | C | I | I | A/R | I |
| Xác minh sau sửa | I | C | C | I | I | A/R |
| Đóng request | I | C | A | I | C | R |

R = Responsible, A = Accountable, C = Consulted, I = Informed. RACI phải điều chỉnh theo cơ cấu và authority matrix thực tế. Với thay đổi rủi ro cao, không để executor đồng thời là verifier độc lập.

## 17. Tình huống thực tế: sửa master data và điều chỉnh invoice đã post

### 17.1. Bối cảnh

Trong hypercare, đội AR phát hiện customer CUST-0091 có payment terms NET30 trong ERP. Hợp đồng mới được ký quy định NET45, có hiệu lực từ 01/10/2026. Một invoice đã post ngày 28/09 vẫn còn mở; hai invoice khác dự kiến phát sinh sau ngày hiệu lực.

Đồng thời, một invoice đã post cho customer khác bị phát hiện gán sai partner do mapping trong dữ liệu chuyển đổi. Hai vấn đề này có vẻ cùng là “sửa customer data” nhưng phải xử lý theo hai luồng khác nhau.

### 17.2. Luồng A: thay đổi payment terms có hiệu lực tương lai

1. AR tạo request, đính kèm phụ lục hợp đồng và nêu ngày hiệu lực.
2. Customer Data Owner xác nhận CUST-0091 và payment terms.
3. AR Process Owner đánh giá invoice đang mở và invoice tương lai bị ảnh hưởng.
4. Finance approver duyệt giá trị NET45, ngày hiệu lực 01/10 và phạm vi legal entity.
5. Executor kiểm tra lại record trước sửa, xác nhận chưa có thay đổi cạnh tranh.
6. Executor cập nhật qua chức năng master data được hỗ trợ.
7. Verifier kiểm tra payment terms, effective date, approval và audit log.
8. AR kiểm tra invoice ngày 28/09 không bị tự động thay due date nếu policy không cho phép hồi tố.
9. Kiểm tra invoice mới sau 01/10 áp dụng NET45 đúng theo policy.
10. Đóng request sau khi evidence và kiểm tra downstream đạt.

Điểm kiểm soát: không áp dụng NET45 hồi tố cho invoice đã phát sinh nếu hợp đồng/policy không quy định. Phải giữ lịch sử giá trị cũ và ngày hiệu lực mới.

### 17.3. Luồng B: invoice đã post sai customer

Invoice đã post là chứng từ tài chính. Không sửa trực tiếp partner trên invoice đã ghi sổ để làm cho màn hình hiển thị đúng.

1. Mở incident/request liên kết invoice ID, customer thực tế và bằng chứng giao dịch.
2. Finance owner xác định invoice, AR, revenue, tax và kỳ kế toán bị ảnh hưởng.
3. Kiểm tra payment/collection, statement hoặc interface đã tham chiếu invoice chưa.
4. Finance Controller phê duyệt phương án reversal/credit note và re-bill theo policy.
5. Executor tạo chứng từ điều chỉnh có tham chiếu invoice gốc.
6. Tạo invoice mới cho đúng customer nếu quy trình và chứng từ pháp lý cho phép.
7. Verifier đối chiếu AR theo từng customer, revenue, tax, GL và aging.
8. Lưu liên kết invoice gốc, chứng từ đảo/điều chỉnh và invoice thay thế.
9. Thông báo các nhóm downstream bị ảnh hưởng và xác nhận họ đã cập nhật.

Điểm kiểm soát: tổng AR có thể không đổi sau điều chỉnh nhưng số dư theo customer phải đúng. Nếu invoice đã được thanh toán hoặc gửi ra ngoài, cần thêm bước xử lý payment, statement và chứng từ theo quy định.

### 17.4. Kết luận tình huống

Thay đổi master data có thể được cập nhật theo ngày hiệu lực sau khi được phê duyệt. Giao dịch đã post phải được xử lý bằng chứng từ điều chỉnh phù hợp và giữ liên kết lịch sử. Không dùng cùng một cách sửa cho hai loại đối tượng chỉ vì chúng cùng liên quan đến customer.

## 18. Nguyên nhân gốc và phòng ngừa tái diễn

### 18.1. Từ correction tới problem management

Một correction xử lý bản ghi cụ thể. Nếu nhiều request cùng nguyên nhân, cần mở problem record để điều tra:

- Mapping sai trong migration.
- Validation rule thiếu.
- Master data ownership không rõ.
- Interface gửi payload không nhất quán.
- Người dùng thiếu đào tạo.
- Quyền cho phép sửa quá rộng.
- Workflow thiếu bước xác minh.
- Báo cáo không phát hiện sai lệch sớm.

### 18.2. Hành động phòng ngừa

- Bổ sung validation và duplicate detection.
- Chuẩn hóa crosswalk và data ownership.
- Tăng kiểm soát approval/SoD.
- Cập nhật job aid và đào tạo theo tình huống.
- Thêm reconciliation hoặc alert.
- Cải thiện interface retry/idempotency.
- Sửa quy trình hoặc cấu hình qua release/change control.

Không dùng nhiều lần sửa tay làm giải pháp dài hạn cho một lỗi hệ thống lặp lại.

### 18.3. Theo dõi hiệu quả

Đo:

- Số request theo nguyên nhân và domain.
- Tỷ lệ lỗi tái diễn.
- Tỷ lệ correction bị rollback/reopen.
- Tỷ lệ request có đủ bằng chứng ngay lần đầu.
- Thời gian từ request đến verified.
- Tỷ lệ batch có reject hoặc sai lệch.
- Số trường hợp emergency access và ngoại lệ phê duyệt.

Mục tiêu là giảm nguyên nhân gốc và tăng độ tin cậy dữ liệu, không khuyến khích xử lý thật nhiều correction.

## 19. Bài tập tự thực hành

**Tình huống:** Trong tuần thứ hai sau go-live, hypercare nhận ba yêu cầu:

- Request A: sửa địa chỉ giao hàng của customer; chưa có đơn giao đang chạy.
- Request B: sửa bank details của vendor; vendor báo thay tài khoản qua email và yêu cầu thanh toán trong ngày.
- Request C: invoice đã post vào AR của sai customer; invoice đã được gửi qua interface tới hệ thống báo cáo.

Nhóm hỗ trợ có một master data operator, một AR analyst, một Finance Controller và một IT integration analyst. Người yêu cầu Request B là buyer đang phụ trách vendor. Người thực hiện không có quyền phê duyệt Finance.

**Yêu cầu:**

1. Phân loại ba request theo master data, giao dịch chưa post/đã post và mức rủi ro.
2. Xác định bằng chứng cần thiết cho từng request.
3. Chỉ định data owner, process owner, approver, executor và verifier.
4. Xác định request nào cần xác minh ngoài email và qua kênh nào theo policy.
5. Thiết kế impact assessment cho Request C, gồm AR, revenue, tax, GL và interface.
6. Viết bước thực hiện và xác minh cho Request A.
7. Đề xuất cách xử lý Request B khi chưa xác minh độc lập được tài khoản mới.
8. Đề xuất reversal/correction document cho Request C và cách cập nhật hệ thống báo cáo.
9. Nêu bằng chứng audit trail tối thiểu và điều kiện đóng từng request.
10. Đưa ra hành động phòng ngừa nếu Request C xuất phát từ lỗi migration mapping.

### 19.1. Gợi ý tự đối chiếu

- Request A thường có rủi ro thấp hơn nếu không ảnh hưởng giao dịch đang chạy; vẫn cần xác nhận địa chỉ đúng, ngày hiệu lực, data owner, approval theo policy và kiểm tra sau sửa.
- Request B có rủi ro cao. Email đơn lẻ không đủ để xác minh thay đổi bank details. Giữ payment hold theo policy, xác minh qua đầu mối độc lập đã đăng ký và yêu cầu Finance/Treasury approver trước khi thay đổi hoặc thanh toán.
- Request C là giao dịch đã post và đã gửi downstream. Không sửa trực tiếp invoice đã post; Finance đánh giá reversal/credit note/rebill, kiểm tra kỳ và thuế, IT xác định interface/report đã commit chưa, sau đó đối chiếu AR theo customer và GL.
- Executor và verifier phải tách biệt. Người buyer yêu cầu thay bank details không được tự xác minh hoặc phê duyệt thay đổi.
- Audit trail gồm request/approval ID, record ID, before/after, reason, actor, timestamp, transaction ID, evidence, verifier và reconciliation.
- Nếu lỗi mapping gây nhiều invoice sai, mở problem record, sửa crosswalk qua change control và kiểm tra các bản ghi cùng phạm vi; không chỉ sửa từng invoice riêng lẻ.

## 20. Checklist nghiệm thu kiểm soát sửa dữ liệu production

### Tiếp nhận và phân loại

- [ ] Request có ID, requester, record ID và trường cần sửa.
- [ ] Giá trị hiện tại, giá trị mong muốn và nguồn chứng minh rõ ràng.
- [ ] Phân loại master data, transaction chưa post, transaction đã post, integration hoặc access.
- [ ] Xác định legal entity, downstream systems và các giao dịch liên quan.
- [ ] Mức rủi ro và mức ưu tiên được đánh giá riêng.

### Phê duyệt và chuẩn bị

- [ ] Data owner xác nhận giá trị đúng.
- [ ] Process owner đánh giá tác động nghiệp vụ.
- [ ] Approver đúng authority matrix và độc lập với requester/executor.
- [ ] Scope, phương pháp, thời điểm và verifier được nêu trong approval.
- [ ] Trạng thái production được kiểm tra lại ngay trước khi sửa.
- [ ] Có evidence trước sửa và phương án dừng/phục hồi.

### Thực hiện và xác minh

- [ ] Dùng chức năng/công cụ được hỗ trợ và tài khoản cá nhân.
- [ ] Chỉ sửa đúng object/field/phạm vi được duyệt.
- [ ] Batch có preview, count, control totals và log từng run.
- [ ] Giao dịch đã post được xử lý bằng reversal/correction theo policy.
- [ ] Verifier độc lập kiểm tra before/after và side effects.
- [ ] AR/AP, inventory, GL, interface, report hoặc quyền liên quan được đối soát.

### Audit và đóng request

- [ ] Audit trail có requester, owner, approver, executor, verifier và timestamp.
- [ ] Evidence được liên kết với request và bảo vệ khỏi sửa/xóa trái phép.
- [ ] Dữ liệu nhạy cảm được che và giới hạn quyền truy cập.
- [ ] Emergency access được thu hồi và review.
- [ ] Root cause/problem record được mở khi có lỗi lặp.
- [ ] Request chỉ đóng sau khi verified và process owner được thông báo.

**Kết quả cần đạt** là mọi thay đổi production đều có căn cứ nghiệp vụ, được duyệt đúng thẩm quyền, thực hiện trong phạm vi giới hạn và có thể truy vết từ yêu cầu đến kết quả. Dữ liệu sau sửa phải đúng ở cấp bản ghi và các hệ thống liên quan; giao dịch đã post phải giữ lịch sử bằng chứng từ điều chỉnh phù hợp. Hypercare chỉ có thể chuyển sang vận hành ổn định khi lỗi được xử lý cùng nguyên nhân gốc và kiểm soát sửa dữ liệu đã được bàn giao rõ ràng.
