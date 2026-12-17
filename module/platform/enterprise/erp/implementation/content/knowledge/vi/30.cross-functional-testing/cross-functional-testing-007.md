# Phê duyệt bị từ chối, hạn mức vượt và tài khoản không đủ quyền

## 1. Mục tiêu và bối cảnh kiểm thử liên phòng ban

Trong triển khai ERP, một chứng từ thường đi qua nhiều vai trò và phân hệ trước khi tạo ra tác động tài chính hoặc vận hành. Một yêu cầu mua hàng có thể bắt đầu ở Procurement, đi qua phê duyệt ngân sách, chuyển thành Purchase Order (PO), được Warehouse nhận hàng, được Accounts Payable (AP) đối chiếu hóa đơn và cuối cùng được Treasury thanh toán. Mỗi bước có điều kiện nghiệp vụ, hạn mức phê duyệt và quyền truy cập riêng.

Kiểm thử liên phòng ban phải chứng minh rằng quy trình xử lý đúng cả khi mọi điều kiện đều đạt và khi có một điều kiện bị vi phạm. Bài này tập trung vào ba tình huống âm thường dễ bị nhầm lẫn:

1. **Phê duyệt bị từ chối:** người có thẩm quyền đã xem xét yêu cầu và quyết định không chấp thuận vì lý do nghiệp vụ.
2. **Hạn mức vượt:** người thực hiện có vai trò phê duyệt nhưng giá trị hoặc phạm vi chứng từ vượt quyền hạn tài chính của cấp đó; quy trình phải chuyển cấp hoặc chặn theo chính sách.
3. **Tài khoản không đủ quyền:** người dùng hoặc service account không có quyền thực hiện chức năng, dữ liệu hoặc phạm vi tổ chức đang yêu cầu; hệ thống phải từ chối truy cập.

Ba kết quả này có ý nghĩa khác nhau. Một quyết định từ chối hợp lệ làm thay đổi trạng thái workflow và phải lưu lý do. Hạn mức vượt có thể tạo bước phê duyệt bổ sung nhưng không đồng nghĩa yêu cầu bị từ chối. Thiếu quyền là lỗi authorization; người dùng không được phép thực hiện thao tác, dù dữ liệu và giá trị giao dịch có hợp lệ.

Bài học thuộc module **ERP_IMPLEMENTATION**, trong phạm vi lập kế hoạch, thiết kế, kiểm thử và nghiệm thu ERP. Người học sẽ thiết kế test xuyên Procurement, Finance, AP, Treasury, Warehouse, IAM và Audit để xác nhận không có chứng từ, bút toán, cam kết ngân sách, giao dịch kho hoặc lệnh thanh toán phát sinh trái phép.

Sau bài học, người học có thể:

- Phân biệt business rejection, limit violation và authorization denial.
- Xây dựng ma trận vai trò, hạn mức, pháp nhân và loại chứng từ.
- Kiểm thử maker-checker và segregation of duties.
- Xác minh hành vi escalation khi vượt hạn mức cấp duyệt.
- Kiểm tra quyền theo chức năng, dữ liệu, tổ chức và service identity.
- Theo dõi tác động tới trạng thái chứng từ và các phân hệ liên quan.
- Kiểm tra audit trail, thông báo, retry và xử lý ngoại lệ.
- Xây dựng SIT/UAT, tiêu chí nghiệm thu và bằng chứng ký xác nhận.

## 2. Phân biệt ba loại kết quả

| Tình huống | Ai/điều gì quyết định? | Kết quả đúng | Tác động chính |
| --- | --- | --- | --- |
| Phê duyệt bị từ chối | Approver có quyền và đang thực hiện quyết định nghiệp vụ | REJECTED/RETURNED theo workflow | Ghi quyết định, lý do, thời điểm; dừng các bước phụ thuộc |
| Hạn mức vượt | Giá trị/phạm vi giao dịch so với approval authority matrix | ESCALATED hoặc BLOCKED | Chuyển cấp duyệt hoặc dừng; chưa được coi là approved |
| Tài khoản không đủ quyền | Authorization policy, role, scope và identity | ACCESS_DENIED/FORBIDDEN | Không cho thực hiện thao tác; ghi security audit |

### 2.1. Phê duyệt bị từ chối là quyết định nghiệp vụ

Ví dụ: Finance Manager được phép duyệt PO 2 tỷ đồng nhưng từ chối vì ngân sách không còn đủ hoặc điều khoản mua hàng không phù hợp. Đây là một quyết định có thẩm quyền. ERP phải lưu người duyệt, thời điểm, lý do và trạng thái mới; không được coi đây là lỗi đăng nhập hay lỗi kỹ thuật.

### 2.2. Vượt hạn mức không tự động là từ chối

Ví dụ: Manager có hạn mức duyệt 3 tỷ đồng, nhưng PO là 3,2 tỷ đồng. Nếu chính sách cho phép escalation, hệ thống phải chuyển yêu cầu tới cấp có hạn mức phù hợp. Manager không được tự nâng hạn mức hoặc duyệt vượt quyền. Nếu giá trị vượt trần phê duyệt cao nhất, yêu cầu phải bị chặn hoặc đưa tới quy trình ngoại lệ được phê duyệt riêng.

### 2.3. Thiếu quyền là lỗi kiểm soát truy cập

Ví dụ: AP Clerk có quyền xem hóa đơn và nhập đối chiếu nhưng không có quyền thay đổi thông tin tài khoản thụ hưởng hoặc duyệt lệnh thanh toán. Khi người dùng này gọi chức năng bị cấm, ERP phải từ chối trước khi thay đổi dữ liệu nghiệp vụ. Việc một chứng từ đang ở trạng thái hợp lệ không tự cấp thêm quyền cho người dùng.

Trong bài này, “tài khoản không đủ quyền” được hiểu là user account hoặc service account thiếu authorization trong ERP. Quyền truy cập tài khoản ngân hàng thực tế là một lớp kiểm soát riêng và phải được xác định trong thiết kế Treasury nếu có liên quan.

## 3. Thiết kế luồng nghiệp vụ xuyên phòng ban

Một kịch bản Procure-to-Pay (P2P) tham chiếu:

1. Requester tạo Purchase Requisition (PR) và khai báo cost center, ngân sách, hàng hóa/dịch vụ, số lượng và ngày cần.
2. Procurement kiểm tra nhà cung cấp, báo giá và điều khoản.
3. Budget Owner kiểm tra ngân sách và phê duyệt theo thẩm quyền.
4. Procurement tạo PO từ PR đã được duyệt.
5. PO được phát hành cho nhà cung cấp sau khi đủ phê duyệt.
6. Warehouse ghi nhận Goods Receipt (GR) hoặc xác nhận dịch vụ.
7. AP nhận hóa đơn và thực hiện đối chiếu PO–GR–Invoice.
8. Treasury lập payment proposal, kiểm tra beneficiary và duyệt theo hạn mức.
9. Ngân hàng xử lý lệnh; sao kê được đối soát.
10. Finance kiểm tra bút toán, clearing và báo cáo.

~~~~mermaid
flowchart TD
    A["PR/PO được gửi duyệt"] --> B{"Người thao tác có quyền?"}
    B -->|Không| C["ACCESS_DENIED; ghi security audit"]
    B -->|Có| D{"Có trong hạn mức?"}
    D -->|Không| E["ESCALATE hoặc BLOCK theo policy"]
    D -->|Có| F{"Approver chấp thuận?"}
    F -->|Không| G["REJECTED/RETURNED; lưu lý do"]
    F -->|Có| H["Approve và cho phép bước kế tiếp"]
    C --> I["Kiểm tra không có side effect"]
    E --> I
    G --> I
    H --> J["Kiểm tra downstream và audit"]
~~~~

### 3.1. Điểm kiểm soát liên phân hệ

| Phân hệ | Kiểm soát cần kiểm thử |
| --- | --- |
| Procurement | PR/PO đúng trạng thái, không phát hành khi thiếu duyệt |
| Budget Control | Ngân sách khả dụng, cam kết và quy tắc vượt ngân sách |
| Workflow | Approver đúng cấp, từ chối/escalation và maker-checker |
| Warehouse | Không nhận hàng dựa trên PO chưa phát hành hợp lệ |
| AP | Không ghi nhận thanh toán hoặc clearing khi invoice/PO không đủ điều kiện |
| Treasury | Payment proposal chỉ gồm nghĩa vụ được duyệt, beneficiary hợp lệ |
| General Ledger | Không có posting trái phép hoặc bút toán trùng |
| IAM/Security | Role, scope, service account và phân tách nhiệm vụ đúng |
| Audit/Reporting | Có lịch sử quyết định, quyền truy cập và trạng thái xuyên suốt |

Một test chỉ kiểm tra thông báo lỗi trên màn hình là chưa đủ. Phải xác minh trạng thái lưu trong ERP, dữ liệu liên quan, hàng đợi tích hợp và các tác động ở phân hệ sau.

## 4. Chuẩn bị ma trận vai trò và hạn mức

Trước khi chạy test, cần có approval authority matrix được Process Owner, Finance và Security phê duyệt. Không suy ra hạn mức từ chức danh hoặc tên role.

### 4.1. Ví dụ ma trận minh họa

Các mức dưới đây chỉ là dữ liệu giả định để minh họa test; dự án thực tế phải dùng ma trận đã được phê duyệt.

| Vai trò | Phạm vi | Quyền nghiệp vụ | Hạn mức minh họa |
| --- | --- | --- | ---: |
| Requester | VN01, cost center được gán | Tạo PR, xem PR của mình | Không có quyền duyệt |
| Procurement Buyer | VN01 | Sửa PR hợp lệ, tạo PO từ PR đã duyệt | Không tự duyệt PO của mình |
| Department Manager | VN01, department được gán | Duyệt PR/PO trong phạm vi | Đến 3 tỷ VND |
| Finance Director | VN01 | Duyệt PO theo phân quyền Finance | Đến 5 tỷ VND |
| CFO | Pháp nhân theo ủy quyền | Duyệt giao dịch vượt cấp | Theo chính sách cao nhất |
| AP Clerk | VN01 | Nhập hóa đơn, đối chiếu PO–GR–Invoice | Không duyệt payment |
| Treasury Maker | Tài khoản/pháp nhân được gán | Lập payment proposal | Không tự duyệt |
| Treasury Approver | Phạm vi được ủy quyền | Duyệt payment | Theo hạn mức Treasury |
| Warehouse Clerk | Kho được gán | Ghi nhận GR/issue | Không sửa giá trị PO hoặc duyệt thanh toán |

### 4.2. Ma trận quyền không chỉ có role

Authorization có thể phụ thuộc đồng thời vào:

- User/service identity.
- Role hoặc permission set.
- Action: create, read, update, approve, release, post, pay, export.
- Legal entity/company code.
- Business unit, department, cost center.
- Plant, warehouse hoặc bank account scope.
- Document type và trạng thái.
- Giá trị hoặc hạn mức được cấp.
- Thời hạn ủy quyền và trạng thái tài khoản.
- Field-level restrictions đối với dữ liệu nhạy cảm.

Một người có quyền duyệt PO ở VN01 không mặc nhiên có quyền duyệt PO ở VN02. Một service account có quyền đọc trạng thái không được dùng để tạo hoặc duyệt chứng từ.

## 5. Chuẩn bị dữ liệu và môi trường kiểm thử

### 5.1. Dữ liệu tối thiểu

Tạo dữ liệu giả lập có liên kết:

- Pháp nhân VN01 và VN02.
- Cost center CC-OPS và CC-FIN.
- Ngân sách đã phê duyệt và một trường hợp gần/vượt ngân sách.
- Nhà cung cấp SUP-01 có hồ sơ hợp lệ.
- Item/service SV-01 với UoM và giá rõ ràng.
- PR-2406 do Requester tạo.
- PO-2406 tạo từ PR sau khi đủ điều kiện.
- GR-2406 và invoice INV-2406 liên kết với PO.
- Payment proposal PAY-2406 cho invoice đủ điều kiện.
- Người dùng có quyền, người dùng thiếu quyền và service account chỉ đọc.
- Vai trò Manager, Finance Director, CFO, AP Clerk, Treasury Maker và Treasury Approver.

Dữ liệu phải được đánh dấu là test data; không dùng thông tin ngân hàng, cá nhân hoặc chứng từ production nếu chưa được phép.

### 5.2. Chuẩn bị trạng thái ban đầu

Trước mỗi test case:

- Xác nhận PR/PO/invoice/payment ở trạng thái đã quy định.
- Xác nhận ngân sách và hạn mức theo đúng phiên bản policy.
- Xác nhận role, scope, thời hạn ủy quyền và service identity.
- Xóa hoặc reset dữ liệu thử theo quy trình môi trường test đã phê duyệt.
- Lưu snapshot/reference ID để đối chiếu trước và sau.
- Đảm bảo không có job nền đang xử lý cùng một chứng từ.
- Ghi test run ID, người chạy, thời điểm và môi trường.

Không dùng một chứng từ đã bị từ chối ở test trước cho test sau nếu chưa khôi phục trạng thái bằng cơ chế test được hỗ trợ. Tránh để dữ liệu cũ làm sai kết quả.

## 6. Kiểm thử phê duyệt bị từ chối

### 6.1. Mục tiêu

Xác nhận người duyệt có đúng thẩm quyền có thể từ chối một yêu cầu hợp lệ về mặt cấu trúc nhưng không đáp ứng điều kiện nghiệp vụ. Hệ thống phải lưu quyết định, lý do và dừng đúng các bước phụ thuộc.

### 6.2. Kịch bản

1. Requester tạo PR-2406 trong phạm vi cost center được gán.
2. Procurement kiểm tra thông tin nhà cung cấp, item, số lượng và giá.
3. Workflow định tuyến tới Department Manager có thẩm quyền.
4. Manager xem nội dung, ngân sách và chứng từ liên quan.
5. Manager chọn Reject và nhập reason code/lý do.
6. Workflow cập nhật trạng thái PR/approval task.
7. Procurement và Requester nhận thông báo về quyết định.
8. Các bước tạo/phát hành PO phụ thuộc phải dừng cho tới khi PR được sửa và gửi lại theo quy trình.

### 6.3. Kết quả mong đợi

- PR chuyển sang REJECTED hoặc RETURNED theo thiết kế workflow.
- Lưu approver ID, role, timestamp, decision, reason code và comment.
- Không tạo PO được phát hành từ PR bị từ chối.
- Không tạo commitment ngân sách mới từ PO chưa được phát hành.
- Không gửi thông điệp PO Approved sang nhà cung cấp/WMS.
- Warehouse không thể ghi nhận GR dựa trên PO chưa hợp lệ.
- AP không thể đối chiếu invoice như một nghĩa vụ hợp lệ từ PO chưa phát hành.
- Requester có thể xem lý do và thực hiện chỉnh sửa/resubmit nếu policy cho phép.
- Lịch sử quyết định cũ vẫn còn sau khi resubmit; không ghi đè audit trail.

### 6.4. Phân biệt Reject và Return for Revision

Reject có thể kết thúc yêu cầu hoặc buộc tạo yêu cầu mới; Return for Revision cho phép sửa và gửi lại cùng hồ sơ theo version. Hai hành vi phải có trạng thái, quyền và audit khác nhau. Không tự động biến Reject thành Draft nếu chính sách yêu cầu lưu quyết định cuối.

## 7. Kiểm thử vượt hạn mức phê duyệt

### 7.1. Mục tiêu

Xác nhận hệ thống tính đúng giá trị dùng để so hạn mức và định tuyến tới cấp duyệt phù hợp. Người có hạn mức thấp không được phê duyệt vượt quyền bằng cách đổi role, sửa giá trị hoặc chia nhỏ chứng từ trái chính sách.

### 7.2. Kịch bản minh họa

- Department Manager có hạn mức duyệt đến 3 tỷ VND.
- Finance Director có hạn mức đến 5 tỷ VND.
- PR/PO có tổng giá trị 3,2 tỷ VND.
- Chính sách cho phép giao dịch trên 3 tỷ chuyển lên Finance Director.

Khi Manager mở task, ERP phải thể hiện yêu cầu vượt hạn mức của cấp hiện tại và không cung cấp thao tác approve có hiệu lực. Workflow chuyển task tới Finance Director hoặc đưa vào hàng đợi escalation theo cấu hình.

### 7.3. Kết quả mong đợi

- Hạn mức được đọc từ policy đã phê duyệt, không lấy từ giá trị người dùng nhập.
- Giá trị so sánh được tính theo basis đã định nghĩa: gross/net, thuế, phí, currency và quy tắc làm tròn.
- Manager không thể duyệt PO 3,2 tỷ.
- Workflow lưu lý do escalation và cấp phê duyệt tiếp theo.
- Finance Director có thể duyệt nếu giao dịch nằm trong phạm vi và hạn mức của mình.
- Sau khi đủ phê duyệt, PO chỉ được phát hành một lần.
- Không tạo hai approval task cùng cấp dẫn đến hai quyết định cạnh tranh.
- Nếu vượt cả hạn mức cao nhất, chứng từ bị chặn hoặc chuyển ngoại lệ đúng quy trình.

### 7.4. Các biến thể cần kiểm thử

- Giá trị đúng bằng hạn mức.
- Giá trị cao hơn hạn mức một đơn vị tiền nhỏ nhất.
- Giá trị gồm thuế/phí làm vượt ngưỡng.
- Giao dịch bằng ngoại tệ cần quy đổi theo tỷ giá và ngày áp dụng.
- Thay đổi giá trị sau khi đã được duyệt.
- Nhiều dòng hoặc nhiều PO có cùng mục đích nhằm chia nhỏ để né hạn mức.
- Một chứng từ thuộc nhiều cost center hoặc pháp nhân.
- Hạn mức theo tổng exposure chưa thanh toán thay vì chỉ theo từng chứng từ.
- Người duyệt được ủy quyền nhưng thời hạn ủy quyền đã hết.

### 7.5. Thay đổi sau phê duyệt

Nếu PO đã được duyệt với giá trị 2,8 tỷ rồi tăng lên 3,2 tỷ, approval cũ không được tự động giữ hiệu lực nếu thay đổi làm vượt hạn mức hoặc thay đổi nội dung trọng yếu. ERP cần xác định field nào làm mất hiệu lực phê duyệt và khởi tạo vòng duyệt mới theo policy. Lưu version trước/sau, người sửa và lý do.

## 8. Kiểm thử tài khoản người dùng không đủ quyền

### 8.1. Mục tiêu

Xác nhận authorization được áp dụng nhất quán ở UI, API, background job và các kênh tích hợp. Ẩn nút trên màn hình không đủ nếu người dùng vẫn gọi được endpoint trực tiếp.

### 8.2. Kịch bản

AP Clerk có quyền xem invoice và nhập kết quả đối chiếu nhưng không có quyền:

- Thay đổi tài khoản thụ hưởng của nhà cung cấp.
- Phê duyệt payment proposal.
- Release payment batch.
- Post journal ngoài phạm vi được cấp.
- Xem dữ liệu của pháp nhân VN02.

AP Clerk thử mở chức năng thay đổi beneficiary hoặc gọi API tương ứng. Hệ thống phải từ chối với mã lỗi authorization phù hợp, ghi audit security event và không thay đổi master data.

### 8.3. Kết quả mong đợi

- Yêu cầu bị từ chối ở server-side authorization layer.
- UI không hiển thị hoặc vô hiệu hóa hành động không được phép; API vẫn phải kiểm tra độc lập.
- Không thay đổi beneficiary, payment, invoice, journal hoặc workflow state.
- Không phát event hoặc outbound message cho thao tác bị chặn.
- Không tạo file export chứa dữ liệu ngoài phạm vi.
- Ghi nhận identity, action, resource, scope, timestamp, result và correlation ID.
- Thông báo lỗi không tiết lộ dữ liệu nhạy cảm hoặc cấu trúc nội bộ không cần thiết.
- Service account chỉ đọc không thể dùng endpoint ghi hoặc approve.
- User VN01 không thể đọc/sửa chứng từ VN02 nếu không có scope.
- Quyền bị thu hồi có hiệu lực theo thời gian và chính sách cache/session.

### 8.4. Phân biệt 401 và 403 theo thiết kế

Thông thường, 401 biểu thị chưa xác thực hoặc thông tin xác thực không hợp lệ; 403 biểu thị đã xác thực nhưng không được phép thực hiện hành động. Mã phản hồi thực tế phụ thuộc giao thức và gateway, nhưng audit và hành vi nghiệp vụ phải phân biệt được authentication failure với authorization denial.

## 9. Kiểm thử maker-checker và segregation of duties

### 9.1. Nguyên tắc

Một người không được thực hiện toàn bộ các bước có rủi ro cao nếu policy yêu cầu phân tách nhiệm vụ. Ví dụ:

- Người tạo PR không tự duyệt PR của mình nếu quy định cấm.
- Người tạo vendor bank detail không tự xác minh hoặc phê duyệt thay đổi đó.
- Treasury Maker không tự phê duyệt payment batch.
- Người lập journal không tự phê duyệt journal nếu cần independent review.
- Administrator kỹ thuật không mặc nhiên có quyền quyết định nghiệp vụ.

### 9.2. Các trường hợp cần test

- Maker cố approve chứng từ do chính mình tạo.
- Approver được phân công nhưng thuộc cùng người dùng/service identity với maker.
- Delegation đang hiệu lực và delegation đã hết hạn.
- Một người có nhiều role nhưng policy vẫn yêu cầu independent approver.
- Approver bị disable sau khi task được giao.
- Người thay thế không có scope pháp nhân phù hợp.
- Hai approver cùng thao tác gần như đồng thời.
- User đổi role giữa lúc mở màn hình và lúc submit quyết định.

### 9.3. Kết quả mong đợi

Hệ thống kiểm tra SoD tại thời điểm thực hiện quyết định, không chỉ lúc mở task. Nếu không đủ điều kiện, hành động bị chặn và không làm thay đổi trạng thái chứng từ. Việc override SoD chỉ được phép theo quy trình ngoại lệ có thẩm quyền, lý do, thời hạn và audit riêng.

## 10. Kiểm thử tác động xuyên phòng ban sau mỗi kết quả

Một kiểm thử âm cần theo dõi tất cả phân hệ có thể bị ảnh hưởng. Bảng dưới đây dùng cho P2P; dự án có thể mở rộng theo kiến trúc và cấu hình.

| Phân hệ | Sau Reject | Sau Limit Exceeded | Sau Authorization Denied |
| --- | --- | --- | --- |
| Procurement | PR bị từ chối/trả sửa; không phát hành PO | Chờ cấp duyệt cao hơn; chưa phát hành PO | Không cho user sửa/approve trái quyền |
| Budget Control | Không tạo commitment mới từ PO chưa duyệt | Giữ reservation theo policy, không coi là approved | Không thay đổi ngân sách |
| Workflow | Lưu decision và reason | Tạo escalation task đúng cấp | Không tạo approval decision giả |
| Warehouse | Không cho GR dựa trên PO chưa phát hành | Chờ PO được duyệt/phát hành | Không cho user ghi GR ngoài scope |
| AP | Không tạo nghĩa vụ hợp lệ từ chứng từ chưa đủ điều kiện | Không xử lý invoice như PO đã duyệt | Không cho sửa/clearing ngoài quyền |
| Treasury | Không tạo payment từ nghĩa vụ chưa đủ điều kiện | Chờ phê duyệt tiếp theo | Không cho tạo/approve/release payment |
| GL | Không có posting phát sinh trái phép | Không post trước khi đủ duyệt | Không có journal do thao tác bị cấm |
| IAM/Audit | Lưu decision trail | Lưu hạn mức, escalation và approver | Lưu security denial event |

Lưu ý về ngân sách: một số ERP có thể tạo reservation/encumbrance ngay từ PR hoặc PO draft theo policy. Test phải so với thiết kế đã phê duyệt; điều quan trọng là reservation được giải phóng/giữ đúng trạng thái và không bị hiểu nhầm là cam kết PO đã phát hành.

## 11. Kiểm soát trạng thái và side effect

### 11.1. Trạng thái trước và sau

Mỗi test case phải ghi trạng thái ban đầu và trạng thái kỳ vọng sau thao tác. Ví dụ:

- PR: DRAFT → REJECTED.
- PO: chưa tồn tại hoặc DRAFT → không được RELEASED.
- Approval task: PENDING → REJECTED hoặc ESCALATED.
- Invoice: OPEN/ON HOLD theo điều kiện → không được PAID chỉ vì PO bị từ chối.
- Payment batch: DRAFT/PENDING → không được RELEASED khi thiếu duyệt.
- User access: ACTIVE nhưng thiếu permission → thao tác bị DENIED; trạng thái account không tự đổi thành DISABLED trừ khi policy yêu cầu.

### 11.2. Kiểm tra side effect

Sau thao tác bị từ chối hoặc bị chặn, kiểm tra:

- Không có PO/GR/payment/journal mới trái phép.
- Không có thay đổi master data.
- Không có outbound event hoặc file gửi đối tác.
- Không có email/thông báo nói rằng giao dịch đã hoàn tất.
- Không có budget commitment sai.
- Không có trạng thái downstream được cập nhật như thể giao dịch đã approved.
- Không có duplicate task hoặc duplicate posting do retry.
- Có audit event phù hợp và không chứa secret.

### 11.3. Phân biệt audit business và security

Business audit ghi lại ai quyết định approve/reject, lý do và version chứng từ. Security audit ghi lại ai đã thử thực hiện hành động, resource/scope nào và kết quả authorization. Một lần người dùng thiếu quyền không được ghi như quyết định từ chối nghiệp vụ của approver.

## 12. Kiểm thử thay đổi dữ liệu, retry và cạnh tranh

Các lỗi thường xảy ra khi dữ liệu thay đổi giữa lúc mở task và lúc quyết định.

### 12.1. Giá trị thay đổi khi task đang mở

Nếu giá trị PO thay đổi sau khi approver tải màn hình, ERP phải kiểm tra version hoặc re-read dữ liệu trước khi commit quyết định. Không dùng số tiền cũ để approve chứng từ mới.

### 12.2. Quyền bị thay đổi trong phiên

Nếu role hoặc scope bị thu hồi sau khi người dùng mở màn hình, server phải kiểm tra quyền lại tại thời điểm submit. Không dựa vào nút approve đã được render trước đó.

### 12.3. Retry và request lặp

Nếu client timeout sau khi gửi quyết định, retry phải không tạo hai approval decision, hai PO release hoặc hai payment instruction. Dùng request ID/idempotency key và kiểm tra trạng thái đã commit.

### 12.4. Hai người cùng quyết định

Nếu hai approver hoặc hai phiên làm việc đồng thời cố approve/reject cùng task, hệ thống phải có optimistic locking/version hoặc cơ chế tương đương. Chỉ một quyết định hợp lệ được commit; phiên còn lại nhận trạng thái đã thay đổi và phải tải lại.

## 13. Bộ test SIT/UAT tham chiếu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| XFT-01 | Manager có quyền từ chối PR-2406 | PR chuyển REJECTED/RETURNED; lưu approver, lý do và thời điểm |
| XFT-02 | Sau Reject, Procurement cố phát hành PO | Bị chặn; không có PO Released hoặc outbound message |
| XFT-03 | Manager duyệt PO 3,2 tỷ với hạn mức 3 tỷ | Không approve; workflow escalation tới cấp phù hợp |
| XFT-04 | Finance Director duyệt giao dịch trong hạn mức 5 tỷ | Ghi nhận approval đúng cấp; PO chỉ phát hành một lần sau đủ bước |
| XFT-05 | Giao dịch vượt trần phê duyệt cao nhất | Bị block hoặc chuyển ngoại lệ theo policy; không phát hành |
| XFT-06 | AP Clerk sửa beneficiary khi thiếu permission | ACCESS_DENIED; master data không đổi; security audit được ghi |
| XFT-07 | AP Clerk gọi API approve payment trực tiếp | Server-side authorization từ chối; không tạo payment approval |
| XFT-08 | User VN01 đọc chứng từ VN02 | Bị chặn theo company scope; không lộ dữ liệu |
| XFT-09 | Treasury Maker tự duyệt payment batch | Bị chặn theo maker-checker/SoD |
| XFT-10 | Role bị thu hồi sau khi mở approval task | Submit bị từ chối khi kiểm tra lại quyền |
| XFT-11 | Giá trị PO thay đổi sau khi approver mở task | Version conflict hoặc reapproval; không dùng approval cũ |
| XFT-12 | Client retry quyết định sau timeout | Một decision/side effect duy nhất; trả trạng thái đã commit |
| XFT-13 | Hai approver submit đồng thời | Chỉ một quyết định được commit; phiên còn lại nhận conflict |
| XFT-14 | Tài khoản service chỉ đọc gọi endpoint ghi | Bị từ chối; không có thay đổi dữ liệu hoặc event |
| XFT-15 | Reject PR rồi chạy kiểm tra downstream | Không có PO release, GR, AP clearing, payment hoặc GL posting trái phép |
| XFT-16 | Vượt hạn mức rồi hoàn tất escalation | Chỉ sau khi đủ phê duyệt mới cho phép bước tiếp theo |

### 13.1. Bằng chứng cho từng test

Mỗi test cần lưu:

- Test ID, mục tiêu, môi trường và test run ID.
- User/service identity, role và scope tại thời điểm chạy.
- Chứng từ, version và dữ liệu đầu vào.
- Hạn mức/policy version và giá trị dùng để so sánh.
- Thời điểm submit và response/status.
- Screenshot hoặc response payload đã loại dữ liệu nhạy cảm.
- Workflow history và audit event.
- Trạng thái trước/sau ở các phân hệ liên quan.
- Kiểm tra side effect và đối soát.
- Tester, reviewer và kết luận pass/fail.

## 14. Tiêu chí nghiệm thu liên phòng ban

Một luồng chỉ đạt khi kiểm thử được cả hành vi chính và các nhánh từ chối/không đủ quyền.

### 14.1. Điều kiện pass

- Quyết định Reject được lưu đúng người, lý do, thời điểm và version.
- Vượt hạn mức được escalation hoặc block theo đúng policy.
- Người không đủ quyền bị chặn ở server-side và mọi kênh truy cập.
- Maker-checker và SoD được kiểm tra tại thời điểm commit.
- Không phát sinh PO, GR, payment, journal hoặc outbound event trái phép.
- Trạng thái budget, workflow và downstream đúng với từng nhánh.
- Retry, concurrency và stale screen không tạo duplicate hoặc bypass.
- Audit business và security có thể truy vết.
- Người dùng nhận thông báo phù hợp, không gây hiểu nhầm giao dịch đã hoàn tất.
- Process Owner, Finance, Procurement, Warehouse, Treasury, IAM/Security và QA ký xác nhận phần liên quan.

### 14.2. Điều kiện fail/no-go

- Người có hạn mức thấp vẫn approve được giao dịch vượt quyền.
- User thiếu quyền vẫn thực hiện được qua API, export hoặc background endpoint.
- PR/PO bị Reject nhưng vẫn tạo commitment hoặc phát hành sang đối tác ngoài policy.
- Payment được release khi chưa đủ phê duyệt.
- Một thao tác retry tạo hai quyết định hoặc hai tác động.
- Audit không xác định được ai đã làm gì.
- Quyền theo pháp nhân/kho bị vượt.
- Dữ liệu chứng từ thay đổi nhưng approval cũ vẫn được coi là hợp lệ trái policy.

## 15. Quy trình xử lý lỗi và retest

Khi một test fail:

1. Dừng các bước phụ thuộc có thể tạo thêm side effect.
2. Ghi lại test run ID, chứng từ, user, role, timestamp và response.
3. Xác định lỗi thuộc business rule, approval matrix, authorization, integration hay dữ liệu.
4. Giữ bằng chứng audit và trạng thái trước/sau.
5. Giao owner đúng nhóm: Process Owner, Finance, Procurement, IAM, Integration hoặc ERP technical.
6. Sửa cấu hình hoặc lỗi theo change control.
7. Reset dữ liệu test bằng quy trình được hỗ trợ; không xóa audit trail.
8. Chạy lại test lỗi và regression test các nhánh liên quan.
9. Đối chiếu side effect và chứng từ downstream.
10. Cập nhật defect status, người xác nhận và bằng chứng retest.

Không sửa role tạm thời trong production chỉ để làm cho test pass. Mọi thay đổi hạn mức/quyền phải có phê duyệt, thời hạn, người chịu trách nhiệm và audit.

## 16. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Process Owner | Xác nhận quy trình, trạng thái và quyết định nghiệp vụ |
| Procurement Lead | PR/PO, nhà cung cấp, điều khoản và luồng escalation |
| Budget Owner | Ngân sách, cost center và quy tắc commitment |
| Finance Controller | Hạn mức tài chính, accounting impact và sign-off |
| Treasury Lead | Payment authority, maker-checker và bank release |
| Warehouse Lead | GR/issue và trạng thái kho phụ thuộc PO |
| IAM/Security | Role, permission, scope, service account và audit |
| Integration Lead | Outbound message, retry, idempotency và interface state |
| QA/Test Lead | Test data, test run, defect, evidence và regression |
| Ban chỉ đạo | Chấp nhận ngoại lệ trọng yếu và quyết định go/no-go |

Người cấu hình hạn mức không nên tự phê duyệt thay đổi hạn mức của chính mình nếu chính sách yêu cầu kiểm soát độc lập. Tester có thể dùng tài khoản kiểm thử được cấp có kiểm soát, nhưng không được chia sẻ credential cá nhân hoặc dùng tài khoản production.

## 17. Bài tập thực hành

### Đề bài

Doanh nghiệp triển khai P2P cho pháp nhân VN01. Department Manager có hạn mức phê duyệt 3 tỷ VND; Finance Director có hạn mức 5 tỷ VND. PR-2406 do Requester tạo, giá trị 3,2 tỷ VND. Procurement đã kiểm tra báo giá và thông tin nhà cung cấp. AP Clerk có quyền nhập/đối chiếu hóa đơn nhưng không có quyền thay đổi beneficiary hoặc duyệt payment. Treasury Maker có quyền lập payment proposal nhưng không được tự duyệt.

Thực hiện ba nhánh:

- **Nhánh A – Reject:** Manager xem PR-2406 và từ chối vì lý do nghiệp vụ. Xác định trạng thái PR, PO, budget commitment và thông báo liên phòng ban.
- **Nhánh B – Limit exceeded:** Manager thử duyệt PR/PO 3,2 tỷ, vượt hạn mức 3 tỷ. Workflow phải escalation tới Finance Director. Finance Director xem xét và quyết định theo thẩm quyền.
- **Nhánh C – Insufficient permission:** AP Clerk thử thay đổi beneficiary và gọi API duyệt payment. Xác định kết quả authorization và bằng chứng chứng minh không có dữ liệu thay đổi.

**Yêu cầu:**

1. Vẽ trạng thái chứng từ và workflow trước/sau từng nhánh.
2. Phân biệt business rejection, limit escalation và authorization denial.
3. Xác định tác động tới Procurement, Budget, Warehouse, AP, Treasury, GL và Integration.
4. Nêu những chứng từ hoặc side effect không được phép phát sinh.
5. Thiết kế tối thiểu tám test case âm và dương.
6. Xác định audit evidence cần lưu.
7. Đề xuất tiêu chí pass/no-go và người ký nghiệm thu.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Nhánh A: Manager có quyền nên quyết định Reject được lưu như business event. PR bị từ chối/trả sửa; PO không được phát hành nếu policy yêu cầu PR đã duyệt. Không được tạo GR, AP clearing hoặc payment dựa trên PO chưa hợp lệ.
- Nhánh B: 3,2 tỷ vượt hạn mức Manager 3 tỷ. Không ghi Manager là approver thành công; tạo escalation tới Finance Director. Chỉ sau khi cấp có thẩm quyền duyệt mới tiếp tục bước phụ thuộc. Nếu vượt cả hạn mức cao nhất, block/exception theo policy.
- Nhánh C: AP Clerk đã xác thực nhưng thiếu permission cho beneficiary maintenance/payment approval. Server-side authorization phải từ chối; beneficiary, payment, journal và workflow state không đổi. Ghi security audit.
- Cả ba nhánh cần giữ audit trail và kiểm tra trạng thái downstream, không chỉ nhìn thông báo UI.
- Kiểm tra retry, stale screen, gọi API trực tiếp, company scope, self-approval và thay đổi giá trị sau approval.

</details>

## 18. Checklist bàn giao và nghiệm thu

### 18.1. Hồ sơ cần bàn giao

1. P2P process flow và state transition.
2. Approval authority matrix theo pháp nhân, loại chứng từ, currency và giá trị.
3. Role/permission matrix và scope người dùng/service account.
4. Maker-checker/SoD matrix.
5. Test data và trạng thái ban đầu.
6. Test case, test run ID, kết quả pass/fail và defect.
7. Workflow history, business audit và security audit.
8. Bằng chứng trạng thái PR/PO/GR/Invoice/Payment/GL.
9. Kiểm tra budget commitment và outbound integration.
10. Danh sách ngoại lệ, owner, hạn xử lý và phê duyệt.
11. Biên bản sign-off của các phòng ban.

### 18.2. Checklist cuối

- [ ] Ba loại kết quả Reject, Limit Exceeded và Access Denied được phân biệt rõ.
- [ ] Hạn mức dùng đúng policy version, currency và basis tính.
- [ ] Escalation tới đúng cấp có thẩm quyền.
- [ ] Không cho approver tự nâng hạn mức hoặc duyệt ngoài phạm vi.
- [ ] Maker-checker và SoD được kiểm tra tại thời điểm commit.
- [ ] Quyền được kiểm tra ở UI, API, export và service account.
- [ ] Scope pháp nhân, cost center, kho và dữ liệu nhạy cảm đúng.
- [ ] Thay đổi sau approval kích hoạt reapproval theo policy.
- [ ] Không có side effect trái phép ở Procurement, Budget, Warehouse, AP, Treasury, GL và Integration.
- [ ] Retry/concurrency không tạo duplicate.
- [ ] Business audit và security audit đầy đủ.
- [ ] Thông báo cho người dùng phản ánh đúng trạng thái thực tế.
- [ ] Defect Critical được xử lý; ngoại lệ còn lại có phê duyệt.
- [ ] Process Owner, Finance, Procurement, Warehouse, Treasury, IAM/Security và QA đã ký xác nhận.

**Điểm cần ghi nhớ:** một quyết định từ chối hợp lệ, một giao dịch vượt hạn mức và một yêu cầu bị chặn do thiếu quyền là ba tình huống khác nhau. Kiểm thử liên phòng ban phải xác nhận đúng trạng thái workflow, đúng cấp phê duyệt, đúng authorization và không phát sinh side effect ngoài ý muốn. Khi có ma trận quyền/hạn mức rõ ràng, dữ liệu kiểm thử liên kết xuyên phân hệ và audit evidence đầy đủ, dự án có thể nghiệm thu quy trình ERP an toàn cả ở nhánh thành công lẫn nhánh lỗi.

