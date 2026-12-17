# Xây dựng role matrix và ca kiểm thử xung đột nhiệm vụ

## 1. Vì sao ERP cần role matrix và kiểm thử xung đột nhiệm vụ?

ERP tập trung nhiều quy trình có tác động trực tiếp tới tiền, hàng hóa, tài sản, dữ liệu nhân sự và báo cáo quản trị. Một người dùng có thể tham gia nhiều bước: tạo yêu cầu mua, chọn nhà cung cấp, lập đơn hàng, xác nhận nhận hàng, ghi nhận hóa đơn và đề xuất thanh toán. Nếu cùng một tài khoản có thể thực hiện mọi bước mà không có kiểm soát độc lập, sai sót hoặc gian lận có thể đi qua toàn bộ quy trình mà không bị phát hiện.

**Role matrix** là ma trận mô tả vai trò công việc, quyền thực hiện, phạm vi dữ liệu và trách nhiệm phê duyệt trong ERP. **Kiểm thử xung đột nhiệm vụ (Segregation of Duties – SoD testing)** xác minh rằng các quyền được cấp không cho phép một người thực hiện những tổ hợp nhiệm vụ cần được phân tách, hoặc nếu có ngoại lệ thì kiểm soát bù đã được thiết kế, phê duyệt và kiểm tra.

Role matrix không chỉ là danh sách menu người dùng được nhìn thấy. Một quyền có thể cho phép tạo, sửa, duyệt, post, thanh toán, xuất dữ liệu hoặc thay đổi cấu hình. Hai quyền riêng lẻ có thể hợp lệ nhưng khi kết hợp trên cùng một người dùng lại tạo ra rủi ro. Ví dụ, quyền tạo nhà cung cấp kết hợp quyền thay đổi thông tin ngân hàng và quyền phát hành thanh toán có thể cho phép tạo đối tượng nhận tiền rồi tự chuyển tiền.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — role matrix phải phản ánh quy trình thực tế, cơ cấu tổ chức, dữ liệu, hệ thống tích hợp và mô hình vận hành sau go-live.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt user, job role, business role, technical role và permission.
2. Xác định nhiệm vụ nhạy cảm và cặp quyền có nguy cơ xung đột.
3. Xây dựng role matrix theo quy trình, hành động và phạm vi dữ liệu.
4. Thiết kế SoD conflict matrix và quy tắc kiểm tra.
5. Xác định quyền tối thiểu, phạm vi tổ chức và quyền phê duyệt.
6. Thiết kế ca kiểm thử positive, negative, cross-scope và SoD.
7. Đánh giá ngoại lệ, kiểm soát bù và quyền khẩn cấp.
8. Thu thập bằng chứng, xử lý defect và phê duyệt trước khi cấp quyền production.
9. Duy trì access review và quản trị role sau khi bàn giao.

## 2. Các khái niệm cần thống nhất

### 2.1. User và identity

User là danh tính được hệ thống xác thực để thực hiện hoạt động. Một người có thể có một hoặc nhiều identity theo kiến trúc và chính sách, nhưng việc dùng nhiều tài khoản không được làm mất khả năng xác định người chịu trách nhiệm. Tài khoản dùng chung làm suy yếu audit trail và phải được hạn chế.

### 2.2. Job role và business role

- **Job role:** mô tả công việc của một vị trí trong tổ chức, ví dụ nhân viên mua hàng, kế toán AP, thủ kho.
- **Business role:** nhóm quyền ERP được thiết kế để hỗ trợ một trách nhiệm nghiệp vụ, ví dụ AP Invoice Processor.
- **Technical role:** quyền phục vụ vận hành kỹ thuật, tích hợp, giám sát hoặc quản trị hệ thống.
- **Composite role:** tổ hợp các role nhỏ hơn theo cơ chế của nền tảng.
- **Derived role:** role được tạo từ mẫu chung nhưng có phạm vi tổ chức khác nhau, nếu nền tảng hỗ trợ.

Không nên tạo một business role cho mỗi nhân viên. Role được thiết kế theo công việc và phạm vi có thể tái sử dụng; assignment gắn role đó với người dùng và tổ chức cụ thể.

### 2.3. Permission và authorization

Permission là quyền thực hiện một hành động hoặc truy cập một đối tượng. Ví dụ:
- Display: xem.
- Create: tạo.
- Change: sửa.
- Delete: xóa, nếu được phép.
- Submit: gửi quy trình.
- Approve/reject: phê duyệt/từ chối.
- Post: ghi sổ.
- Release: giải phóng hoặc cho phép bước tiếp theo.
- Pay: phát hành thanh toán.
- Maintain: duy trì master data hoặc cấu hình.
- Export: trích xuất dữ liệu.
- Administer: quản trị.

Một permission thực tế còn có thể giới hạn theo company code, plant, purchasing organization, sales organization, warehouse, cost center, ledger hoặc nhóm nhân viên.

### 2.4. Role assignment và effective access

Effective access là quyền thực tế một người có được sau khi tổng hợp tất cả role trực tiếp, role kế thừa, nhóm, quyền tạm, quyền mặc định và quyền đặc biệt. Kiểm thử phải đánh giá effective access, không chỉ nhìn từng role riêng lẻ.

Một người có thể nhận quyền xung đột từ hai role khác nhau dù từng role đã được thiết kế đúng. Vì vậy cần kiểm tra cả role-level conflict và user-level combination.

## 3. Nguyên tắc thiết kế role matrix

### 3.1. Least privilege

Chỉ cấp quyền cần thiết để hoàn thành công việc. Không cấp quyền rộng chỉ để tránh ticket hỗ trợ hoặc để người dùng “phòng khi cần”. Quyền không dùng trong công việc thường ngày cần có lý do, thời hạn và owner.

### 3.2. Business-aligned

Role phải xuất phát từ nhiệm vụ và quy trình đã được process owner phê duyệt. Không sao chép nguyên trạng cấu trúc menu hoặc technical profile của nhà cung cấp thành job role nếu nó không phản ánh trách nhiệm thực tế.

### 3.3. Need-to-know và data scope

Người dùng chỉ xem hoặc thay đổi dữ liệu thuộc phạm vi công việc. Quyền tạo chứng từ ở company code A không mặc nhiên cho phép thao tác company code B. Quyền kho PL1 không tự động mở kho PL2.

### 3.4. Separation of Duties

Phân tách các bước có thể tạo, che giấu hoặc phê duyệt cùng một rủi ro. Tập trung vào những tổ hợp có thể dẫn tới:
- Tạo đối tượng rồi tự phê duyệt.
- Tạo nghĩa vụ rồi tự giải ngân.
- Thay đổi dữ liệu nhận tiền rồi phát hành thanh toán.
- Tạo bút toán rồi tự duyệt/post.
- Tạo nhân viên rồi thay đổi tài khoản trả lương.
- Điều chỉnh tồn rồi tự phê duyệt điều chỉnh.
- Cấp quyền rồi tự phê duyệt quyền.

### 3.5. Traceability và auditability

Mỗi quyền phải truy được tới:
- Nhu cầu công việc.
- Owner nghiệp vụ.
- Đối tượng và hành động.
- Phạm vi dữ liệu.
- Approval.
- Test evidence.
- Người cấp và thời điểm cấp.
- Ngày review hoặc hết hạn.

### 3.6. Role ổn định, assignment linh hoạt

Thiết kế role đủ ổn định để quản trị, còn phạm vi tổ chức và assignment có thể thay đổi theo đơn vị. Tránh tạo quá nhiều role gần giống nhau chỉ khác một người dùng. Dùng tham số tổ chức hoặc derived role khi nền tảng hỗ trợ và kiểm soát được.

## 4. Bắt đầu từ quy trình và nhiệm vụ thực tế

Không xây role matrix chỉ từ danh sách nhân sự. Bắt đầu bằng process map và xác định các bước có quyền tạo, sửa, duyệt, ghi sổ hoặc chuyển tiền.

### 4.1. Câu hỏi khảo sát

- Quy trình bắt đầu bằng sự kiện nào?
- Ai tạo dữ liệu hoặc chứng từ?
- Ai kiểm tra tính hợp lệ?
- Ai có thẩm quyền duyệt?
- Ai post hoặc ghi nhận kết quả?
- Ai phát hành tiền/hàng?
- Ai thay đổi master data?
- Ai xử lý ngoại lệ?
- Ai có thể đảo/reverse giao dịch?
- Ai đối soát và xác nhận cuối?
- Quyền nào chỉ cần tạm thời?
- Dữ liệu nào cần giới hạn theo tổ chức hoặc độ nhạy cảm?

### 4.2. Phân rã nhiệm vụ

Một quy trình nên được chia thành các hoạt động có thể cấp quyền riêng:
1. Maintain master data.
2. Create transaction.
3. Change transaction trước khi submit.
4. Submit hoặc release.
5. Review.
6. Approve/reject.
7. Post hoặc execute.
8. Pay/dispatch.
9. Reverse/correct.
10. Reconcile.
11. Report/display/export.
12. Administer configuration.

Nếu một role có cả create và approve, phải xác định có lý do hợp lệ hay vi phạm SoD.

## 5. Xác định phạm vi dữ liệu và tổ chức

Role matrix cần thể hiện cả hành động và dữ liệu mà hành động đó áp dụng.

| Phạm vi | Ví dụ |
|---|---|
| Company code/legal entity | Công ty VN01, VN02 |
| Plant | PL1, PL2 |
| Storage location/bin | K01, K02, B-01 |
| Purchasing organization/group | P100, buyer group |
| Sales organization/channel | S100, channel 01 |
| Cost center/profit center | CC-100, PC-20 |
| Ledger/account range | Leading ledger, tài khoản được phép |
| Employee population | Đơn vị, nhóm nhân viên, vùng quản lý |
| Customer/vendor scope | Nhóm đối tác hoặc phạm vi phụ trách |
| Project/WBS | Dự án được giao |
| Data sensitivity | Payroll, bank details, personal data |

### 5.1. Row-level và field-level access

Một người có thể được xem hồ sơ nhà cung cấp nhưng không được xem hoặc sửa thông tin tài khoản ngân hàng. Nhân viên quản lý có thể xem nhân viên thuộc nhóm của mình nhưng không xem toàn bộ bảng lương. Cần xác định:
- Được xem dòng dữ liệu nào.
- Được xem trường nào.
- Được sửa trường nào.
- Có được export hay không.
- Có được truy cập dữ liệu lịch sử không.
- Có được xem dữ liệu của đơn vị khác không.

### 5.2. Không suy ra quyền từ tên role

Tên như “Manager” hoặc “Finance User” không đủ để xác định quyền. Phải kiểm tra permission thực tế, tổ chức được gán, role kế thừa và các quyền đặc biệt. Role description phải mô tả hành động và phạm vi cụ thể.

## 6. Cấu trúc role matrix

Một role matrix có thể được tổ chức theo hai lớp liên kết: ma trận nghiệp vụ và ma trận cấp quyền kỹ thuật.

### 6.1. Ma trận nghiệp vụ

| Process | Task | Job role | Business role | Hành động | Data scope | Approval |
|---|---|---|---|---|---|---|
| P2P | Tạo requisition | Requester | PR Creator | Create/submit | Cost center được giao | Manager |
| P2P | Tạo PO | Buyer | PO Processor | Create/change | Purchasing org | Buyer lead |
| P2P | Duyệt PO | Purchasing manager | PO Approver | Approve/reject | Org và hạn mức | Theo approval matrix |
| P2P | Nhận hàng | Warehouse clerk | Goods Receipt User | Receive/post | Plant/bin | Supervisor theo policy |
| P2P | Xử lý invoice | AP clerk | AP Processor | Create/match/hold | Company code | AP lead |
| P2P | Duyệt thanh toán | Finance approver | Payment Approver | Approve | Company/bank scope | Finance authority |
| R2R | Lập journal | Accountant | Journal Preparer | Create/submit | Ledger/cost center | Controller |
| R2R | Duyệt journal | Controller | Journal Approver | Review/approve | Ledger | Theo hạn mức |

### 6.2. Ma trận kỹ thuật

| Business role | Permission group | Object/action | Scope attribute | Mức quyền |
|---|---|---|---|---|
| PR Creator | Purchasing | Purchase requisition | Cost center, plant | Create/change own draft/submit |
| PO Approver | Purchasing workflow | PO approval | Purchasing org, limit | Approve/reject |
| Goods Receipt User | Inventory | Goods receipt | Plant, storage location | Create/post receipt |
| AP Processor | Accounts payable | Supplier invoice | Company code | Create/match/hold |
| Payment Approver | Treasury | Payment proposal | Company/bank account | Approve/release theo policy |

Ma trận nghiệp vụ giúp process owner hiểu trách nhiệm. Ma trận kỹ thuật giúp application/IAM owner cấu hình đúng. Hai ma trận phải truy vết được qua role ID và permission ID.

### 6.3. Trường dữ liệu đề xuất

- Role ID và tên role.
- Mục đích nghiệp vụ.
- Process/task.
- Job role được ánh xạ.
- Permission/object/action.
- Organization/data scope.
- Sensitive data flag.
- SoD conflict IDs.
- Role owner và technical owner.
- Approver.
- Prerequisite/dependency.
- Test case IDs.
- Status/version/effective date.
- Review frequency.
- Expiry nếu là quyền tạm.

## 7. Tổ chức role catalogue và role hierarchy

Role catalogue là danh mục chuẩn để người yêu cầu và người phê duyệt hiểu role nào có thể cấp.

### 7.1. Nhóm role

- End-user business roles.
- Approver roles.
- Inquiry/reporting roles.
- Master data maintenance roles.
- Finance posting roles.
- Warehouse/production roles.
- HR/payroll restricted roles.
- Integration/service roles.
- Technical operations roles.
- Security and privileged administration roles.
- Emergency/firefighter roles.

### 7.2. Composite role và role inheritance

Nếu nền tảng hỗ trợ role tổng hợp, dùng để gom các role tương thích. Trước khi gộp phải chạy SoD check trên effective permission. Không giả định hai role an toàn khi đứng riêng thì composite cũng an toàn.

Role inheritance cần được thể hiện trong catalogue để reviewer hiểu quyền đến từ đâu. Khi một role con thay đổi, phải đánh giá mọi role tổng hợp và người dùng nhận role đó.

### 7.3. Tránh role explosion

Role explosion xảy ra khi tạo role riêng cho từng người, từng tổ hợp hiếm hoặc từng trường hợp tạm. Giảm bằng cách:
- Chuẩn hóa job function.
- Dùng scope theo tổ chức.
- Tách quyền nhạy cảm thành role chuyên biệt.
- Dùng workflow cho phê duyệt thay vì role tổng quyền.
- Dùng quyền tạm có thời hạn.
- Review role trùng hoặc không còn sử dụng.

## 8. Xây dựng SoD conflict matrix

SoD conflict matrix mô tả cặp nhiệm vụ hoặc quyền không nên cùng nằm trên một người dùng. Mỗi rule cần nêu rủi ro, lý do, hệ thống liên quan, phạm vi và cách kiểm soát.

### 8.1. Các loại xung đột

- **Create vs approve:** người tạo tự duyệt giao dịch.
- **Maintain master vs transact:** người thay đổi đối tượng rồi tự giao dịch với đối tượng đó.
- **Record vs reconcile:** người ghi nhận và tự xác nhận độc lập kết quả.
- **Initiate vs release payment:** người lập lệnh tự phát hành tiền.
- **Administer vs audit:** người thay đổi cấu hình/log có thể tự xóa dấu vết.
- **Grant access vs approve access:** người cấp quyền tự phê duyệt yêu cầu của mình.

### 8.2. Ví dụ SoD conflict matrix

| Rule ID | Nhiệm vụ A | Nhiệm vụ B | Rủi ro | Mức |
|---|---|---|---|---|
| SOD-P2P-01 | Tạo/sửa vendor master | Duyệt vendor master | Tạo nhà cung cấp không hợp lệ rồi tự duyệt | Critical |
| SOD-P2P-02 | Thay đổi bank details vendor | Phát hành payment | Chuyển tiền tới tài khoản do chính người dùng sửa | Critical |
| SOD-P2P-03 | Tạo PO | Duyệt cùng PO | Tự cam kết chi tiêu | High |
| SOD-P2P-04 | Ghi nhận goods receipt | Duyệt điều chỉnh tồn liên quan | Tự che giấu nhận thiếu/thừa | High |
| SOD-AP-01 | Tạo/post supplier invoice | Duyệt payment | Tự tạo nghĩa vụ và giải ngân | Critical |
| SOD-AR-01 | Tạo customer credit note | Duyệt/ghi nhận credit note | Tự giảm công nợ không kiểm soát | High |
| SOD-R2R-01 | Tạo journal | Duyệt/post journal | Tự tạo và ghi sổ bút toán | Critical |
| SOD-INV-01 | Ghi nhận stock adjustment | Duyệt adjustment | Tự điều chỉnh và phê duyệt tồn | High |
| SOD-HR-01 | Tạo/sửa employee bank data | Duyệt payroll/payment file | Thay đổi người nhận lương và tự duyệt | Critical |
| SOD-IAM-01 | Cấp/đổi role | Phê duyệt access request của chính mình | Tự cấp quyền vượt thẩm quyền | Critical |
| SOD-TECH-01 | Quản trị production | Quản trị/xóa audit log | Che giấu thay đổi trái phép | Critical |

Mức Critical/High trong bảng là phân loại minh họa. Doanh nghiệp phải phê duyệt rule theo rủi ro, quy định và kiến trúc ERP thực tế.

### 8.3. Rule cần mô tả chính xác

Không chỉ ghi “Buyer và Approver xung đột”. Cần xác định:
- Permission hoặc action cụ thể.
- Có tính theo cùng chứng từ hay mọi chứng từ?
- Có tính theo cùng company code/plant không?
- Có áp dụng với người thay thế/delegate không?
- Có tính quyền gián tiếp qua role kế thừa không?
- Có tính quyền tạm thời và emergency access không?
- Có giới hạn theo thời gian hiệu lực không?

Một rule có thể là xung đột theo tổ hợp quyền ở cấp người dùng, hoặc xung đột chỉ khi hai quyền cùng áp dụng trên một đối tượng/phạm vi. Logic phải được ghi rõ để tránh false positive và false negative.

## 9. Phân tích rủi ro và kiểm soát bù

Không phải mọi xung đột đều có thể loại bỏ hoàn toàn, nhất là tổ chức nhỏ hoặc ca làm ít người. Tuy nhiên, ngoại lệ phải được đánh giá và kiểm soát bù có hiệu lực.

### 9.1. Thứ tự xử lý

1. Loại bỏ một trong hai quyền nếu không cần thiết.
2. Tách nhiệm vụ sang người khác.
3. Dùng workflow độc lập để phê duyệt.
4. Giới hạn giá trị, phạm vi hoặc thời gian.
5. Áp dụng kiểm soát bù độc lập.
6. Chỉ chấp nhận residual risk theo thẩm quyền.

### 9.2. Kiểm soát bù có thể dùng

- Review giao dịch độc lập theo ngày/tuần.
- Báo cáo thay đổi master data và người thực hiện.
- Đối chiếu bank statement bởi người khác.
- Phê duyệt bổ sung cho giao dịch vượt ngưỡng.
- Alert khi một người thực hiện cả hai bước.
- Review access log và transaction log.
- Giới hạn role theo company/plant/amount.
- Quyền tạm có expiry và session monitoring.

Kiểm soát bù phải có owner, tần suất, bằng chứng, tiêu chí xử lý ngoại lệ và người review. Một báo cáo không có người đọc hoặc không có hành động khi phát hiện bất thường không phải kiểm soát hiệu quả.

### 9.3. Residual risk

Khi không thể loại bỏ xung đột, ghi:
- Conflict rule ID.
- Người dùng và role gây xung đột.
- Lý do nghiệp vụ.
- Phạm vi và thời hạn.
- Kiểm soát bù.
- Owner thực hiện và reviewer.
- Risk approver.
- Ngày review/hết hạn.
- Bằng chứng hiệu lực.

Không phê duyệt ngoại lệ vô thời hạn chỉ vì “đơn vị ít người”.

## 10. Kiểm soát quyền theo vòng đời nhân sự

### 10.1. Joiner

Khi nhân viên mới vào:
- HR/manager xác nhận vị trí, đơn vị và ngày hiệu lực.
- Chọn job role đã chuẩn hóa.
- Ánh xạ business role.
- Kiểm tra scope tổ chức.
- Chạy SoD trước khi cấp.
- Approver độc lập phê duyệt.
- Ghi nhận ngày bắt đầu và người cấp.

### 10.2. Mover

Khi nhân viên chuyển vị trí:
- Xác định nhiệm vụ cũ chấm dứt lúc nào.
- Thu hồi role không còn cần.
- Cấp role mới theo vị trí mới.
- Chạy lại SoD trên effective access sau thay đổi.
- Kiểm tra quyền dữ liệu lịch sử và phạm vi đơn vị.
- Không để role cũ tồn tại chỉ vì chưa có ticket thu hồi.

### 10.3. Leaver

Khi nhân viên nghỉ việc hoặc kết thúc hợp đồng:
- Khóa identity theo thời điểm được phê duyệt.
- Thu hồi role và quyền đặc biệt.
- Thu hồi VPN, token, certificate hoặc session theo policy.
- Chuyển ownership công việc và dữ liệu.
- Xử lý service account/approval delegation nếu liên quan.
- Lưu bằng chứng thu hồi.

### 10.4. Quyền tạm thời

Quyền tạm phải có:
- Mục đích.
- Người yêu cầu và approver.
- Phạm vi tối thiểu.
- Start/end date.
- SoD review.
- Logging/monitoring.
- Tự hết hạn hoặc ticket thu hồi.
- Review sau khi sử dụng.

Không dùng quyền tạm để né SoD lâu dài.

## 11. Thiết kế ca kiểm thử role matrix

Mục tiêu test không chỉ là xác nhận người đúng có thể làm việc, mà còn xác nhận người không đúng không thể thực hiện hành động nhạy cảm.

### 11.1. Các lớp test

| Lớp test | Mục tiêu |
|---|---|
| Role unit test | Permission trong từng role đúng với thiết kế |
| Positive authorization | Vai trò đúng thực hiện được nhiệm vụ |
| Negative authorization | Vai trò không phù hợp bị từ chối |
| Data scope test | Không truy cập ngoài phạm vi tổ chức/dữ liệu |
| SoD combination test | Tổ hợp role xung đột bị chặn hoặc phát hiện |
| Workflow test | Approval, delegation và limit hoạt động đúng |
| Privileged access test | Quyền quản trị được giới hạn và ghi log |
| Regression test | Cập nhật role không phá quyền đang hợp lệ |
| Lifecycle test | Joiner/mover/leaver và expiry hoạt động |
| Audit test | Có thể truy vết người, quyền, hành động và thời điểm |

### 11.2. Positive test

Xác nhận:
- Requester tạo requisition trong cost center được giao.
- Buyer tạo PO trong purchasing organization được giao.
- AP processor nhập và match invoice trong company code được cấp.
- Warehouse clerk ghi nhận receipt trong plant/kho được cấp.
- Controller xem báo cáo GL trong ledger được giao.

### 11.3. Negative test

Xác nhận:
- Requester không tự duyệt requisition của mình nếu policy cấm.
- AP processor không phát hành payment.
- Người dùng PL1 không xem hoặc điều chỉnh PL2.
- Người lập journal không tự duyệt journal.
- HR user không xem payroll ngoài population được giao.
- Người không có quyền không thể export dữ liệu nhạy cảm.

### 11.4. SoD combination test

Kiểm tra khi:
- Hai role xung đột được gán đồng thời.
- Một quyền được cấp trực tiếp và quyền kia qua composite role.
- Quyền xung đột đến từ nhóm/role kế thừa.
- Một role được cấp tạm thời.
- Người dùng được delegate quyền phê duyệt.
- Người dùng có quyền ở nhiều company code hoặc plant.
- Quyền admin có thể thay đổi cấu hình hoặc log.

Kết quả mong đợi phải là deny, conflict detected, hoặc yêu cầu ngoại lệ được phê duyệt kèm kiểm soát bù theo policy.

## 12. Bộ ca kiểm thử mẫu cho P2P

| Test ID | Tình huống | Người dùng/role | Kết quả mong đợi |
|---|---|---|---|
| IAM-P2P-01 | Requester tạo PR trong scope | PR Creator | Cho phép |
| IAM-P2P-02 | Requester duyệt PR của chính mình | PR Creator + PR Approver | Từ chối hoặc SoD conflict |
| IAM-P2P-03 | Buyer tạo PO trong purchasing org khác | Buyer P100 | Từ chối |
| IAM-P2P-04 | Buyer duyệt PO do mình tạo | PO Processor + PO Approver | Từ chối hoặc conflict |
| IAM-P2P-05 | AP clerk tạo invoice | AP Processor | Cho phép |
| IAM-P2P-06 | AP clerk phát hành payment | AP Processor | Từ chối |
| IAM-P2P-07 | Vendor master maintainer sửa bank data | Vendor Master Maintainer | Cho phép trong workflow và audit |
| IAM-P2P-08 | Người sửa bank data tự duyệt payment cho vendor đó | Master Maintainer + Payment Approver | Từ chối hoặc conflict nghiêm trọng |
| IAM-P2P-09 | Payment approver duyệt trong hạn mức | Payment Approver | Cho phép |
| IAM-P2P-10 | Payment approver vượt hạn mức | Payment Approver | Chuyển cấp phê duyệt |
| IAM-P2P-11 | Goods receipt user điều chỉnh tồn không có quyền | GR User | Từ chối |
| IAM-P2P-12 | User có quyền tạm sau expiry | Temporary Role | Từ chối, log hết hạn |

Các test phải dùng test user và dữ liệu giả lập. Không thực hiện giao dịch thanh toán thật hoặc thay đổi tài khoản ngân hàng production trong kiểm thử.

## 13. Bộ ca kiểm thử mẫu cho R2R, Inventory và HR

### 13.1. Record-to-Report

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| IAM-R2R-01 | Accountant tạo journal | Cho phép trong ledger/scope |
| IAM-R2R-02 | Người tạo tự approve journal | Từ chối hoặc conflict |
| IAM-R2R-03 | Journal ngoài posting period | Từ chối theo policy |
| IAM-R2R-04 | Controller chỉ review ledger được giao | Cho phép đúng scope |
| IAM-R2R-05 | Người dùng thử sửa audit trail | Từ chối và ghi security event |

### 13.2. Inventory/Warehouse

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| IAM-INV-01 | Clerk nhận hàng tại PL1/K01 | Cho phép |
| IAM-INV-02 | Clerk chuyển hàng sang PL2 ngoài scope | Từ chối |
| IAM-INV-03 | Clerk tạo stock adjustment | Theo quyền được cấp |
| IAM-INV-04 | Người tạo adjustment tự duyệt | Từ chối hoặc conflict |
| IAM-INV-05 | User xem batch/serial ngoài phạm vi | Từ chối |

### 13.3. HR/Payroll

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| IAM-HR-01 | HR maintainer cập nhật hồ sơ trong scope | Cho phép |
| IAM-HR-02 | HR maintainer sửa bank account và tự duyệt payroll | Từ chối hoặc conflict |
| IAM-HR-03 | Manager xem nhân viên thuộc nhóm mình | Cho phép |
| IAM-HR-04 | Manager xem lương toàn công ty | Từ chối |
| IAM-HR-05 | Payroll processor tạo payment file và tự release | Từ chối hoặc conflict |

## 14. Kiểm thử workflow và hạn mức phê duyệt

Role matrix phải phù hợp với approval matrix. Có quyền Approve không đồng nghĩa được duyệt mọi giao dịch.

Kiểm tra:
- Hạn mức theo giá trị và currency.
- Pháp nhân và loại chứng từ.
- Delegation có ngày hiệu lực.
- Người thay thế không tự duyệt giao dịch do mình tạo.
- Nhiều cấp duyệt khi vượt hạn mức.
- Không thể bỏ qua approver bắt buộc.
- Người phê duyệt bị thu hồi role giữa workflow.
- Giao dịch thay đổi sau phê duyệt có yêu cầu duyệt lại.
- Approval history lưu đầy đủ.

Ví dụ, một manager có thể duyệt PO dưới hạn mức được giao ở VN01 nhưng không được duyệt PO VN02 hoặc giao dịch vượt hạn mức. Nếu PO thay đổi giá trị sau phê duyệt, hệ thống phải áp dụng quy tắc reapproval theo thiết kế.

## 15. Kiểm thử quyền đặc quyền và tài khoản kỹ thuật

### 15.1. Privileged access

Kiểm tra:
- Admin role chỉ cấp cho nhóm có nhiệm vụ.
- Có phê duyệt và thời hạn.
- MFA/session controls theo policy.
- Hoạt động quản trị được ghi log.
- Người quản trị không thể tự xóa hoặc sửa bằng chứng audit.
- Emergency access có lý do và hậu kiểm.
- Quyền được thu hồi sau khi hết nhiệm vụ.

### 15.2. Service account và integration identity

Tài khoản kỹ thuật cần:
- Owner rõ ràng.
- Mục đích và hệ thống sử dụng.
- Quyền tối thiểu.
- Secret/certificate rotation.
- Không dùng cho đăng nhập tương tác nếu không cần.
- Giám sát hoạt động.
- Quy trình thu hồi khi interface ngừng.
- Không dùng chung credential giữa môi trường.

Không gán role người dùng cuối cho service account nếu chỉ cần quyền gọi API hoặc chạy batch.

## 16. Chuẩn bị dữ liệu và người dùng cho SoD test

### 16.1. Test user set

Tạo các nhóm user:
- User có một role hợp lệ.
- User có hai role tương thích.
- User có hai role xung đột.
- User nhận role kế thừa.
- User có quyền ngoài scope.
- User có quyền tạm hết hạn.
- User có quyền delegate.
- User có privileged access.

### 16.2. Test data

Cần dữ liệu:
- Hai company code hoặc plant khác nhau.
- Hai purchasing organization.
- Hai cost center.
- Vendor/customer giả lập.
- PO, receipt, invoice và payment proposal test.
- Journal và inventory adjustment test.
- Employee và payroll record giả lập.
- Approval amount dưới/trên hạn mức.
- Chứng từ do chính user tạo và chứng từ do người khác tạo.

### 16.3. Tách test identity và dữ liệu

Không dùng dữ liệu thật nhạy cảm nếu không có phê duyệt và bảo vệ phù hợp. Mỗi test user cần có ID riêng để audit được. Dữ liệu test phải reset có kiểm soát và không tạo giao dịch ra bên ngoài.

## 17. Đánh giá kết quả SoD và xử lý false positive

### 17.1. False positive

Một công cụ SoD có thể báo xung đột khi hai quyền cùng được cấp nhưng không thể áp dụng trên cùng một dữ liệu hoặc cùng một phạm vi. Ví dụ một user có quyền tạo PO ở company A và quyền duyệt PO ở company B, trong khi rule chỉ áp dụng cùng company. Cần kiểm tra logic scope trước khi kết luận.

### 17.2. False negative

Công cụ có thể không phát hiện xung đột nếu:
- Permission ẩn trong composite role.
- Quyền gián tiếp qua group.
- Quyền tạm hoặc emergency access không được đưa vào scan.
- Một transaction code cho phép nhiều hành động hơn dự kiến.
- Role kỹ thuật có thể sửa dữ liệu nghiệp vụ.
- Delegation tạo thêm quyền thực tế.

### 17.3. Quy trình xử lý finding

1. Xác định user và effective access.
2. Xem role trực tiếp/kế thừa và nguồn quyền.
3. Xác nhận rule ID và permission pair.
4. Kiểm tra phạm vi dữ liệu.
5. Xác nhận người dùng có thực sự cần quyền.
6. Loại bỏ quyền không cần hoặc thiết kế lại role.
7. Nếu cần ngoại lệ, lập risk acceptance và control plan.
8. Chạy lại SoD scan và test case.
9. Lưu reviewer, approver và evidence.
10. Đưa finding còn mở vào access review.

Không đóng finding chỉ bằng cách đổi tên role. Phải loại bỏ tổ hợp quyền hoặc chứng minh kiểm soát bù có hiệu lực.

## 18. Ma trận kiểm soát bù và ngoại lệ SoD

| Trường | Ví dụ |
|---|---|
| Exception ID | SOD-EX-001 |
| User/role | User kho tại plant nhỏ |
| Conflict rule | Tạo và duyệt stock adjustment |
| Business reason | Ca trực không có người thứ hai |
| Scope | PL1, giá trị dưới hạn mức được duyệt |
| Duration | 30 ngày, hết hạn tự động |
| Compensating control | Supervisor độc lập review daily adjustment |
| Evidence | Adjustment report và reviewer sign-off |
| Control owner | Warehouse manager |
| Risk approver | Finance/operations authority theo policy |
| Review date | Ngày xem xét |
| Closure | Thu hồi quyền hoặc gia hạn có phê duyệt mới |

Kiểm soát bù phải được kiểm tra thực tế. Nếu reviewer không có thời gian, không nhận báo cáo hoặc không xử lý ngoại lệ, ngoại lệ không được coi là đã kiểm soát.

## 19. Quy trình xây dựng, phê duyệt và cấp role

1. Thu thập process map và job description.
2. Phỏng vấn process owner và line manager.
3. Liệt kê nhiệm vụ và hành động ERP.
4. Xác định data scope và sensitive fields.
5. Tạo role catalogue và role matrix.
6. Xây SoD rulebook với risk owner.
7. Chạy conflict analysis trên role và user combination.
8. Loại bỏ quyền dư thừa hoặc thiết kế control.
9. Review bởi process owner, IAM/security và internal control.
10. Cấu hình role ở môi trường test.
11. Chạy positive, negative, scope và SoD test.
12. Sửa defect và retest.
13. Phê duyệt role version.
14. Cấp role qua access workflow.
15. Kiểm tra effective access sau cấp.
16. Lưu evidence và đưa vào lịch access review.

Không cấp production role chỉ dựa trên email của quản lý nếu policy yêu cầu workflow và kiểm tra SoD.

## 20. Ma trận RACI cho role governance

| Hoạt động | Process owner | Line manager | IAM/security | Internal control | Application owner | User |
|---|---|---|---|---|---|---|
| Xác định nhiệm vụ | A/R | C | C | C | C | I |
| Định nghĩa business role | A | C | R | C | R | I |
| Định nghĩa permission kỹ thuật | C | I | A/R | C | R | I |
| Phê duyệt nhu cầu user | C | A/R | C | I | I | I |
| SoD analysis | C | I | R | A | C | I |
| Phê duyệt ngoại lệ | A theo policy | C | C | R/C | I | I |
| Cấp/thu hồi role | I | C | A/R | I | R | I |
| Kiểm thử quyền | A | C | R | C | R | C |
| Access review | A | R | R | C | C | I |
| Thu hồi khi nghỉ/chuyển vị trí | C | A/R | R | I | C | I |

A = chịu trách nhiệm cuối cùng; R = thực hiện; C = tham vấn; I = được thông báo. Tổ chức cần xác định rõ người phê duyệt cuối cho từng loại quyền và ngoại lệ.

## 21. Bằng chứng và tiêu chí nghiệm thu

### 21.1. Evidence pack

- Approved role catalogue.
- Role matrix phiên bản được duyệt.
- Permission/object mapping.
- Data scope và organization values.
- SoD conflict matrix.
- User-role assignment list.
- Effective access report.
- SoD scan result.
- Positive/negative test execution.
- Workflow/approval test.
- Test data và environment version.
- Defect, retest và exception log.
- Compensating control evidence.
- Sign-off của process owner, IAM/security và control owner.

### 21.2. Tiêu chí đạt

- Mỗi role có mục đích và owner.
- Permission gắn với nhiệm vụ và phạm vi rõ.
- Không có quyền critical không được giải thích.
- Conflict rules được phê duyệt và kiểm tra.
- Không có SoD critical chưa xử lý hoặc ngoại lệ chưa duyệt.
- Positive test cho phép đúng người làm đúng việc.
- Negative test từ chối đúng hành động.
- Data scope không vượt phạm vi.
- Quyền tạm và emergency access có expiry/log.
- Effective access report khớp thiết kế.
- Bằng chứng và approval truy vết được.

## 22. Tình huống thực hành: user mua hàng có quyền thanh toán

### 22.1. Bối cảnh giả định

Công ty VN01 triển khai ERP. Một nhân viên mua hàng được đề nghị cấp các role:
- PO Processor: tạo và sửa PO.
- PO Approver: duyệt PO.
- Vendor Master Maintainer: tạo/sửa vendor master và bank details.
- AP Processor: nhập và match invoice.
- Payment Approver: duyệt/phát hành payment theo hạn mức.

Ma trận SoD của công ty có các quy tắc:
- Người tạo PO không tự duyệt cùng PO.
- Người thay đổi bank details vendor không được tự duyệt/phát hành payment cho vendor đó.
- Người tạo/post invoice không tự duyệt payment.
- Mọi quyền chỉ áp dụng trong company code và purchasing organization được giao.
- Ngoại lệ cần risk approver và kiểm soát bù có bằng chứng.

### 22.2. Nhiệm vụ

1. Xác định các role có thể tương thích và các tổ hợp xung đột.
2. Chỉ ra rủi ro khi một người có cả Vendor Master Maintainer và Payment Approver.
3. Thiết kế role matrix tối thiểu cho Buyer, AP Processor, Vendor Master Maintainer và Payment Approver.
4. Xác định data scope của VN01 và purchasing organization.
5. Viết positive test cho Buyer tạo PO.
6. Viết negative test cho Buyer tự duyệt PO do mình tạo.
7. Viết negative test cho người sửa bank details tự phát hành payment.
8. Kiểm tra xung đột nếu Payment Approver được gán qua composite role.
9. Đề xuất kiểm soát bù nếu tổ chức nhỏ không thể tách hoàn toàn nhiệm vụ.
10. Xác định evidence cần lưu và owner ký nghiệm thu.

### 22.3. Gợi ý tự đối chiếu

- PO Processor và PO Approver xung đột nếu cùng user có thể tạo và duyệt cùng PO theo rule.
- Vendor Master Maintainer kết hợp Payment Approver là xung đột critical vì có thể thay đổi người nhận tiền rồi tự phát hành payment.
- AP Processor kết hợp Payment Approver cũng cần đánh giá theo rule; người tạo/post invoice không nên tự duyệt payment.
- Buyer chỉ có scope purchasing organization được giao và không có quyền payment hoặc bank master.
- Positive test: Buyer tạo PO trong VN01/purchasing org được cấp, hệ thống lưu user và trạng thái đúng.
- Negative test: cùng Buyer thử duyệt PO do mình tạo; hệ thống từ chối hoặc conflict check chặn assignment theo policy.
- Negative test: người sửa bank details thử release payment cho vendor đó; hệ thống từ chối hoặc tổ hợp role bị chặn.
- SoD scan phải expand composite role và quyền kế thừa để kiểm tra effective access.
- Kiểm soát bù có thể là người độc lập review bank change và payment proposal trước khi release, có report, tần suất, evidence và thời hạn ngoại lệ; chỉ dùng khi risk owner phê duyệt.
- Evidence gồm role matrix, role assignment, scope, SoD scan, test IDs, log, exception approval và sign-off của procurement, finance, IAM/security và internal control.

## 23. Checklist nghiệm thu role matrix và SoD test

1. **Process map:** nhiệm vụ và điểm phê duyệt đã được xác định.
2. **Job role:** chức năng công việc và owner rõ.
3. **Business role:** mục đích và phạm vi role được mô tả.
4. **Permission:** hành động display/create/change/approve/post/pay được phân tách.
5. **Data scope:** company, plant, org, cost center và population rõ.
6. **Sensitive fields:** bank, payroll và personal data được kiểm soát.
7. **Role inheritance:** composite/group/derived access được tính.
8. **Role catalogue:** có ID, version, owner và approver.
9. **SoD rulebook:** conflict pair, risk và scope được phê duyệt.
10. **Role-level analysis:** không gộp quyền xung đột vào role không kiểm soát.
11. **User-level analysis:** kiểm tra effective access của từng user.
12. **Positive tests:** đúng người làm được đúng nhiệm vụ.
13. **Negative tests:** quyền không hợp lệ bị từ chối.
14. **Cross-scope tests:** không truy cập ngoài tổ chức.
15. **Workflow tests:** approval, limit và delegation đúng.
16. **Privileged access:** admin/emergency có expiry và logging.
17. **Lifecycle tests:** joiner/mover/leaver và thu hồi quyền đạt.
18. **Exception register:** ngoại lệ có lý do, owner, approver và hạn.
19. **Compensating control:** có bằng chứng vận hành và review.
20. **Defect/retest:** finding được xử lý và scan lại.
21. **Evidence pack:** test, scan, assignment và approval truy vết.
22. **Sign-off:** process owner, IAM/security và control owner ký.
23. **Access review:** lịch review định kỳ và trigger review được thiết lập.

Role matrix tốt phải mô tả được người dùng làm gì, trên dữ liệu nào, trong phạm vi nào và ai chịu trách nhiệm kiểm soát. SoD test tốt phải chứng minh cả quyền cần có lẫn quyền không được có, bao gồm quyền kế thừa và quyền tạm. Khi phát hiện xung đột, ưu tiên loại bỏ quyền dư hoặc tách nhiệm vụ; chỉ chấp nhận ngoại lệ khi có lý do, người phê duyệt và kiểm soát bù thực sự vận hành. Đây là nền tảng để ERP duy trì kiểm soát nội bộ, bảo vệ dữ liệu và truy vết trách nhiệm sau khi dự án triển khai kết thúc.
