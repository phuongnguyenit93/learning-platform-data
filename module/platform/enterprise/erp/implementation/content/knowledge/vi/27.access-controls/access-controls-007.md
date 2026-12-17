# Quy trình cấp, thay đổi, thu hồi và rà soát quyền

> **Chương:** Phân quyền và kiểm soát  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế vòng đời quyền truy cập gồm yêu cầu, phê duyệt, cấp, thay đổi, thu hồi và rà soát định kỳ.
2. Phân biệt xác thực danh tính (authentication), phân quyền (authorization), vai trò (role), phạm vi dữ liệu (data scope) và quyền thực hiện giao dịch.
3. Áp dụng least privilege, need-to-know và segregation of duties (SoD) trong ERP.
4. Xử lý thay đổi tổ chức, điều chuyển giữa kỳ và ngày hiệu lực mà không để quyền cũ tồn tại hoặc quyền mới cấp quá sớm.
5. Kiểm soát quyền truy cập HR/payroll, phê duyệt bảng lương, ghi sổ và xuất tệp thanh toán.
6. Thu hồi quyền khi nghỉ việc, hết ủy quyền hoặc thay đổi nhiệm vụ; rà soát cả quyền trực tiếp, kế thừa và quyền ở hệ thống liên kết.
7. Thiết lập access review, bằng chứng audit, kiểm thử âm tính và xác nhận quyền trên từng ứng dụng.

## 2. Vì sao phải quản lý toàn bộ vòng đời quyền?

ERP chứa dữ liệu tài chính, mua hàng, bán hàng, kho, tài sản, nhân sự và lương. Một quyền cấp sai có thể cho phép người dùng xem dữ liệu cá nhân, sửa tài khoản ngân hàng nhà cung cấp, ghi sổ, duyệt thanh toán hoặc xuất tệp chuyển tiền.

Quyền truy cập thường thay đổi khi nhân viên:

- Vào làm hoặc chuyển từ nhân viên thời vụ sang chính thức.
- Được giao nhiệm vụ, dự án hoặc quyền phê duyệt mới.
- Chuyển phòng ban, cost center, pháp nhân hoặc địa điểm.
- Thay đổi cấp quản lý hoặc được ủy quyền trong thời hạn.
- Nghỉ việc, hết hợp đồng hoặc không còn phụ trách quy trình.
- Được cấp quyền khẩn cấp để xử lý sự cố.

Nếu chỉ tập trung cấp quyền lúc onboarding mà không quản lý thay đổi và thu hồi, người dùng có thể tích lũy quyền qua nhiều vị trí. Đây là hiện tượng *privilege creep*: quyền cũ vẫn còn dù nhiệm vụ đã thay đổi.

Quản trị vòng đời quyền phải bảo đảm **quyền luôn phản ánh nhiệm vụ, phạm vi và thời điểm có hiệu lực hiện tại**. Mọi thay đổi cần có yêu cầu, owner, phê duyệt, thời điểm thực hiện, kết quả kiểm tra và lịch sử.

## 3. Phân biệt xác thực, phân quyền và phạm vi dữ liệu

### 3.1. Authentication và authorization

- **Authentication:** xác minh người dùng là ai, ví dụ đăng nhập bằng SSO, MFA hoặc chứng thư.
- **Authorization:** quyết định người dùng được làm gì sau khi đã xác thực.
- **Role:** tập hợp quyền chức năng, ví dụ HR Time Entry, Payroll Processor, AP Clerk.
- **Data scope:** phạm vi đối tượng người dùng được phép thao tác, ví dụ pháp nhân NS01, đơn vị A, cost center CC-A.
- **Transaction authority:** quyền phê duyệt hoặc thực hiện một hành động trong hạn mức và điều kiện cụ thể.

Đăng nhập thành công không đồng nghĩa được phép truy cập mọi dữ liệu. Nhìn thấy một ứng dụng trên portal cũng không có nghĩa người dùng được phép thực hiện mọi thao tác hoặc xem mọi pháp nhân.

### 3.2. Các lớp kiểm soát

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Identity | Ai đang đăng nhập? | U-07 |
| Authentication | Đã xác minh đúng người chưa? | SSO + MFA |
| Application/role | Được dùng chức năng nào? | Nhập yêu cầu công, xem hồ sơ HR |
| Data scope | Được thao tác trên đơn vị/đối tượng nào? | A/CC-A hoặc B/CC-B |
| Field/record restriction | Được xem trường nào? | Không xem lương cá nhân của đồng nghiệp |
| Transaction authority | Được duyệt hoặc phát hành gì? | Quản lý duyệt công của đơn vị mình |
| Session/token | Quyền hiện hành đã được áp dụng vào phiên chưa? | Đăng xuất/đăng nhập lại sau thay đổi role |

Phải kiểm tra quyền ở mọi lớp cần thiết. Chỉ gán role chức năng mà không giới hạn data scope có thể khiến nhân viên HR của một đơn vị xem dữ liệu toàn công ty.

### 3.3. Role-based và attribute-based access

**RBAC (Role-Based Access Control)** gán quyền theo vai trò công việc. Ví dụ:

- HR Time Entry: nhập yêu cầu công trong phạm vi được cấp.
- HR Manager: duyệt công trong phạm vi quản lý.
- Payroll Processor: chạy bảng lương theo quyền được duyệt.
- Payroll Approver: phê duyệt bảng lương theo hạn mức/phạm vi.
- Treasury Releaser: xuất tệp chi sau khi đủ phê duyệt.

**ABAC (Attribute-Based Access Control)** đánh giá thuộc tính người dùng, tài nguyên, hành động và ngữ cảnh. Ví dụ, U-07 chỉ được tạo yêu cầu cho NV-07 nếu phân công hiện hành của NV-07 thuộc đơn vị mà U-07 được phép xử lý và thời điểm yêu cầu nằm trong khoảng hiệu lực.

Thực tế có thể kết hợp RBAC để cấp chức năng và ABAC/data scope để giới hạn bản ghi, pháp nhân, ngày hiệu lực hoặc loại dữ liệu.

## 4. Nguyên tắc thiết kế quyền

### 4.1. Least privilege

Chỉ cấp quyền tối thiểu cần cho nhiệm vụ:

- Chỉ đọc khi công việc chỉ cần tra cứu.
- Chỉ tạo/sửa trong phạm vi đơn vị được giao.
- Không cấp quyền approve cho người chỉ nhập dữ liệu.
- Không cấp quyền export/payment release chỉ vì người dùng có quyền lập payment batch.
- Không cấp quyền quản trị role cho người quản lý nghiệp vụ thông thường.

### 4.2. Need-to-know và data minimization

Người dùng chỉ được xem dữ liệu cần cho mục đích công việc. Với HR/payroll, quyền xem hồ sơ nhân viên, bảng công, lương cá nhân, tài khoản nhận lương và báo cáo tổng hợp cần được tách riêng. Quyền xem số người theo đơn vị không tự động bao gồm quyền xem chi tiết lương.

### 4.3. Segregation of duties (SoD)

Các nhiệm vụ có rủi ro xung đột phải được tách:

- Tạo nhà cung cấp và phê duyệt thay đổi tài khoản ngân hàng.
- Nhập bảng công và duyệt bảng công.
- Lập bảng lương và phê duyệt bảng lương.
- Ghi sổ và tự phê duyệt bút toán do mình lập.
- Lập tệp thanh toán và duyệt chi/xuất tệp.
- Cấp role và tự phê duyệt quyền của chính mình.

SoD cần được kiểm soát cả ở role catalog, workflow, quyền API và tài khoản dịch vụ. Hai tên người dùng khác nhau nhưng cùng một cá nhân hoặc tài khoản dùng chung không tạo ra độc lập thực chất.

### 4.4. Deny by default và kiểm soát theo thời gian

- Mặc định không có quyền cho tới khi yêu cầu được phê duyệt.
- Quyền có ngày bắt đầu/kết thúc khi nhiệm vụ có thời hạn.
- Quyền cũ phải được thu hồi khi nhiệm vụ/phạm vi kết thúc.
- Không dùng wildcard hoặc quyền toàn công ty để giải quyết nhanh lỗi thiếu scope.
- Không tự động gia hạn quyền tạm thời nếu không có owner xác nhận.

## 5. Mô hình dữ liệu và cấu trúc cấp quyền

### 5.1. Các thành phần cần quản lý

| Thành phần | Thuộc tính chính |
|---|---|
| Identity/User | User ID, trạng thái, nguồn danh tính, ngày vào/nghỉ |
| Position/Job | Chức danh, nhiệm vụ, đơn vị và quan hệ báo cáo |
| Role | Tên role, mô tả, quyền chức năng, owner, mức rủi ro |
| Role assignment | User, role, scope, start/end date, trạng thái |
| Data scope | Legal entity, business unit, cost center, site, warehouse |
| Approval authority | Loại giao dịch, hạn mức, currency, phạm vi và thời hạn |
| Delegation | Người ủy quyền/được ủy quyền, quyền, phạm vi, ngày hiệu lực |
| SoD rule | Cặp quyền xung đột và cách xử lý ngoại lệ |
| Access request | Lý do, người yêu cầu, approver, change ID và bằng chứng |
| Access review | Người rà soát, quyền được xác nhận/thu hồi và ngày hoàn tất |

### 5.2. Tách role khỏi assignment

Role definition mô tả người giữ vai trò có thể làm gì; role assignment xác định ai được giữ role đó ở đâu và trong thời gian nào.

Ví dụ:

| User | Role | Scope | Effective from | Effective to |
|---|---|---|---|---|
| U-07 | HR Time Entry | NS01/A/CC-A | 01/07/2026 | 15/07/2026 |
| U-07 | HR Time Entry | NS01/B/CC-B | 16/07/2026 | Theo phân công |
| QL-A | HR Time Approver | NS01/A/CC-A | Theo nhiệm vụ | Theo nhiệm vụ |
| QL-B | HR Time Approver | NS01/B/CC-B | Theo nhiệm vụ | Theo nhiệm vụ |

Bảng minh họa cho thấy cùng một role có thể được gán với scope khác nhau. Khi U-07 điều chuyển, assignment A phải kết thúc và assignment B bắt đầu đúng mốc; không để hai phạm vi cùng hiệu lực nếu nhiệm vụ không cho phép.

### 5.3. Quyền kế thừa và quyền trực tiếp

Một người có thể nhận quyền từ:

- Gán trực tiếp vào user.
- Nhóm directory/identity provider.
- Role theo vị trí hoặc đơn vị.
- Role kế thừa từ tổ chức cha.
- Delegation hoặc quyền dự án.
- Quyền được cấp riêng trên từng ứng dụng.

Access review phải tính cả quyền trực tiếp và quyền kế thừa. Xóa một assignment trực tiếp nhưng user vẫn nằm trong group cũ thì quyền thực tế có thể không bị thu hồi.

## 6. Quy trình yêu cầu và cấp quyền

### 6.1. Nội dung yêu cầu quyền

Một access request tối thiểu cần:

- Request ID và người được cấp quyền.
- Người yêu cầu và quan hệ với người dùng.
- Lý do nghiệp vụ, nhiệm vụ và thời hạn cần quyền.
- Role hoặc quyền cụ thể được đề nghị.
- Data scope: pháp nhân, đơn vị, cost center, site hoặc đối tượng.
- Ngày bắt đầu/kết thúc.
- Hệ thống/ứng dụng cần truy cập.
- Kết quả kiểm tra SoD và quyền hiện có.
- Manager, role owner, data owner và approver cần phê duyệt.
- Ticket/change ID và bằng chứng.

Không chấp nhận yêu cầu chung như “cấp quyền ERP đầy đủ”. Người yêu cầu phải nêu chức năng, phạm vi và mục đích cụ thể.

### 6.2. Các bước cấp quyền

1. **Khởi tạo:** HR/manager hoặc user gửi yêu cầu theo quy trình được phép.
2. **Xác minh danh tính:** xác nhận user ID, trạng thái làm việc và hệ thống danh tính.
3. **Xác định nhiệm vụ:** chọn role chuẩn theo job/position, không tự tạo quyền rộng.
4. **Xác định scope:** pháp nhân, đơn vị, cost center, dữ liệu và thời hạn.
5. **Kiểm tra SoD:** phát hiện quyền xung đột hoặc vượt hạn mức.
6. **Phê duyệt:** manager, role owner, data owner hoặc control owner phê duyệt theo loại quyền.
7. **Provisioning:** IAM/IT cấp role và scope trên đúng hệ thống.
8. **Kiểm tra sau cấp:** người kiểm tra độc lập xác minh quyền thực tế, bao gồm cả quyền kế thừa.
9. **Thông báo và lưu bằng chứng:** ghi kết quả, ngày hiệu lực và hướng dẫn sử dụng.

### 6.3. Ai phê duyệt quyền?

| Loại quyền | Người xác nhận/phê duyệt tham khảo |
|---|---|
| Chức năng cơ bản theo vị trí | Line Manager + Role Owner |
| Phạm vi dữ liệu theo đơn vị | Data Owner/Business Owner |
| Quyền HR/payroll nhạy cảm | HR Data Owner + Payroll/Finance Control |
| Quyền phê duyệt tài chính | Process Owner + Finance Authority Owner |
| Quyền quản trị hệ thống | IT/Security Owner; phê duyệt độc lập |
| Quyền khẩn cấp | Incident Owner + Emergency Access Approver |
| Ngoại lệ SoD | Control Owner/Risk theo quy trình ngoại lệ |

Người quản trị kỹ thuật thực hiện provisioning nhưng không tự quyết định nhu cầu nghiệp vụ hoặc phê duyệt quyền của chính mình.

### 6.4. Kiểm tra sau cấp

Sau provisioning, kiểm tra:

- Đúng user ID và đúng ứng dụng.
- Đúng role, data scope và thời gian hiệu lực.
- Không có quyền cũ hoặc quyền kế thừa ngoài yêu cầu.
- Chức năng cần dùng hoạt động được.
- Hành động ngoài scope bị từ chối.
- Quyền nhạy cảm không bị lộ qua báo cáo, API, export hoặc mobile.

Không coi ticket “provisioning completed” là bằng chứng duy nhất rằng quyền đúng. Cần thử cả positive test và negative test.

## 7. Thay đổi quyền khi điều chuyển hoặc đổi nhiệm vụ

### 7.1. Mover event

Điều chuyển giữa phòng ban, pháp nhân hoặc cost center là một sự kiện quyền truy cập. Cần xử lý đồng thời:

- Kết thúc assignment cũ.
- Cấp assignment mới theo ngày hiệu lực.
- Thu hồi quyền phê duyệt cũ.
- Rà soát group, role kế thừa và quyền trực tiếp.
- Cập nhật data scope trong ERP, Fiori, BI và ứng dụng liên quan.
- Kiểm tra quyền xem dữ liệu lịch sử.
- Rà soát SoD mới sau điều chuyển.

Không chỉ thêm role mới mà quên xóa role cũ. Điều này tạo quyền tích lũy và có thể khiến người dùng tiếp tục xem/sửa dữ liệu của đơn vị cũ.

### 7.2. Ngày hiệu lực và khoảng thời gian

Mỗi assignment cần ngày bắt đầu và ngày kết thúc hiệu lực hoặc quy tắc không có ngày kết thúc. Hai assignment liên tiếp cần:

- Không có khoảng trống nếu nhiệm vụ phải liên tục.
- Không chồng lấn nếu hai scope loại trừ nhau.
- Múi giờ và thời điểm chuyển đổi rõ ràng.
- Quyền cũ kết thúc đúng mốc, quyền mới bắt đầu đúng mốc.

Nếu quyết định được duyệt trước nhưng có hiệu lực trong tương lai, có thể chuẩn bị provisioning trước ở trạng thái scheduled, song hệ thống không được cho phép hành động mới trước ngày hiệu lực.

### 7.3. Quyền quản lý và phê duyệt công

Khi nhân viên chuyển đơn vị:

- Người quản lý cũ có thể cần xem lịch sử công trong thời gian họ quản lý, theo policy.
- Người quản lý mới duyệt công trong khoảng hiệu lực mới.
- Người quản lý cũ không được sửa hồ sơ hiện tại chỉ vì vẫn còn quyền lịch sử.
- Quy trình hồi tố cần quyền riêng và approval, không cấp lại quyền quản lý hiện tại cho người cũ.

Phải tách quyền xem lịch sử, quyền sửa dữ liệu hiện tại và quyền phê duyệt giao dịch. Một quyền không tự động suy ra hai quyền còn lại.

### 7.4. Đồng bộ quyền trên nhiều ứng dụng

Mover event có thể phải cập nhật:

- ERP core và HR module.
- Fiori/portal và catalog ứng dụng.
- BI/reporting platform.
- Workflow/approval engine.
- Directory groups và SSO.
- Mobile, API client, integration user.
- Document management và kho lưu trữ.

Mỗi ứng dụng có cơ chế phân quyền riêng. Phải kiểm tra kết quả ở từng ứng dụng; không suy quyền thao tác ERP chỉ từ việc user còn nhìn thấy tile Fiori.

## 8. Thu hồi quyền khi nghỉ việc hoặc kết thúc nhiệm vụ

### 8.1. Leaver event

Khi nhân viên nghỉ việc, hết hợp đồng hoặc kết thúc nhiệm vụ, quy trình phải có ngày/giờ hiệu lực và danh sách hệ thống cần thu hồi.

Các hành động thường gồm:

1. Vô hiệu hóa đăng nhập hoặc account theo thời điểm đã duyệt.
2. Thu hồi role trực tiếp và group membership.
3. Thu hồi approval authority và delegation.
4. Thu hồi quyền API, service token cá nhân, mobile session và refresh token.
5. Thu hồi quyền VPN/remote access và các ứng dụng tích hợp.
6. Thu hồi quyền quản trị, quyền export và quyền tải dữ liệu.
7. Chuyển giao workflow/task đang mở cho người thay thế.
8. Giữ lại lịch sử giao dịch và audit dưới identity gốc.
9. Kiểm tra không còn session/token đang hoạt động ngoài chính sách.
10. Lưu xác nhận hoàn tất và ngoại lệ còn mở.

### 8.2. Thu hồi không đồng nghĩa xóa lịch sử

Không xóa user ID khỏi audit hoặc thay actor cũ bằng tài khoản người thay thế. Giao dịch lịch sử phải tiếp tục truy được người đã thực hiện. Có thể disable identity và giữ record lịch sử theo retention policy.

### 8.3. Chuyển giao công việc

Trước hoặc tại thời điểm nghỉ:

- Chuyển workflow pending và approval queue.
- Xác định owner của báo cáo, job và file đang chạy.
- Chuyển quyền sở hữu dữ liệu/tài liệu theo quy trình.
- Thu hồi mailbox/app access theo policy.
- Kiểm tra tài khoản dùng chung hoặc service account có credential mà người nghỉ từng biết.

Không chuyển mật khẩu cá nhân hoặc tái sử dụng tài khoản cũ cho nhân viên mới.

### 8.4. Thời gian thu hồi và kiểm tra

SLA thu hồi cần được xác định theo mức rủi ro và chính sách. Với nghỉ việc khẩn cấp hoặc rủi ro an ninh, có thể cần disable ngay theo quy trình incident. Với kết thúc hợp đồng đã lên lịch, quyền có thể được scheduled để kết thúc chính xác ở thời điểm hiệu lực.

Phải kiểm tra cả quyền ở ứng dụng đích, không chỉ trạng thái account trong directory. Đồng bộ chậm, cache hoặc session còn hiệu lực có thể khiến quyền vẫn hoạt động sau khi đã disable ở nguồn.

## 9. Quy trình rà soát và chứng nhận quyền định kỳ

### 9.1. Mục đích access review

Access review xác nhận quyền hiện tại còn phù hợp với nhiệm vụ, scope, SoD và nhu cầu công việc. Rà soát cần phát hiện:

- User không còn làm nhiệm vụ nhưng vẫn giữ role.
- Role cũ sau điều chuyển.
- Quyền quá rộng hoặc data scope toàn công ty.
- Quyền phê duyệt không còn đúng chức danh/hạn mức.
- Delegation hết hạn nhưng chưa thu hồi.
- Tài khoản không hoạt động hoặc identity không còn hợp lệ.
- Quyền trực tiếp/kế thừa trùng hoặc không có owner.
- Quyền khẩn cấp chưa được đóng.

### 9.2. Chu kỳ rà soát theo rủi ro

Tổ chức cần phê duyệt chu kỳ phù hợp. Quyền admin, payroll, payment, bank detail, journal posting và sensitive HR data thường cần rà soát thường xuyên hơn quyền đọc dữ liệu nội bộ ít nhạy cảm.

Mỗi review phải xác định:

- Population: user, role, system và scope nào nằm trong review.
- Reviewer: manager, role owner, data owner hoặc control owner.
- Evidence: quyền thực tế, nguồn gán, lần sử dụng và SoD conflict.
- Decision: retain, modify, revoke hoặc investigate.
- Due date và escalation nếu reviewer không phản hồi.
- Người thực hiện thay đổi và người xác minh kết quả.

### 9.3. Chứng nhận quyền (access certification)

Reviewer không nên chỉ bấm “certify all”. Họ cần xem danh sách quyền có ngữ cảnh: vị trí, đơn vị, nhiệm vụ, ngày hiệu lực, quyền nhạy cảm và lịch sử thay đổi.

Kết quả chứng nhận:

- **Retain:** quyền vẫn cần và đúng scope.
- **Modify:** thay role, scope hoặc thời hạn.
- **Revoke:** không còn nhu cầu.
- **Investigate:** có conflict hoặc không xác định được owner.

Không phản hồi review không được hiểu là đồng ý giữ quyền. Cần escalation và biện pháp theo chính sách.

### 9.4. Xác minh sau review

Sau quyết định modify/revoke:

- Tạo ticket/change record.
- Thực hiện thu hồi/cập nhật ở mọi hệ thống liên quan.
- Kiểm tra group membership và quyền kế thừa.
- Thử truy cập âm tính.
- Lưu reviewer, quyết định, executor, timestamp và kết quả.

## 10. SoD và kiểm soát quyền xung đột

### 10.1. Ma trận SoD

| Vai trò A | Vai trò B xung đột | Rủi ro |
|---|---|---|
| Supplier master editor | Supplier bank approver | Tự thay đổi và tự duyệt tài khoản nhận tiền |
| Time entry maker | Time approver | Tự xác nhận giờ công |
| Payroll processor | Payroll approver | Tự lập và tự duyệt lương |
| Payroll approver | Payment file releaser/authorized payment approver | Tự quyết định và phát hành chi |
| Journal preparer | Journal approver | Tự lập và tự duyệt bút toán |
| Role administrator | Own access approver | Tự cấp quyền cho chính mình |
| Warehouse picker | Inventory adjustment approver | Che giấu thiếu hụt bằng điều chỉnh tồn |

Ma trận phải được thiết kế theo quy trình thật và mức độ rủi ro. Không phải mọi cặp quyền đều tuyệt đối xung đột; nếu có ngoại lệ, cần control owner phê duyệt và kiểm soát bù.

### 10.2. Kiểm tra trước và sau khi cấp

- **Preventive check:** kiểm tra conflict trước khi provisioning.
- **Detective check:** quét role assignments hiện tại để phát hiện conflict đã phát sinh.
- **Runtime control:** workflow kiểm tra actor, approver và transaction scope khi thực hiện.
- **Compensating control:** kiểm tra độc lập, báo cáo ngoại lệ hoặc dual control nếu không thể tách vai trò.

### 10.3. Ngoại lệ SoD

Một ngoại lệ cần:

- Conflict ID và user/role/scope.
- Lý do nghiệp vụ và thời gian cần ngoại lệ.
- Rủi ro và giao dịch có thể ảnh hưởng.
- Control owner phê duyệt độc lập.
- Biện pháp bù và người giám sát.
- Ngày hết hạn và lịch rà soát.
- Bằng chứng đóng ngoại lệ và thu hồi quyền.

Không dùng ngoại lệ vô thời hạn để thay thế thiết kế role đúng.

## 11. Phân quyền cho HR, chấm công và tiền lương

### 11.1. Tách quyền theo nhiệm vụ

HR/payroll chứa dữ liệu cá nhân và tài chính. Không nên dùng một role “HR Full Access” cho mọi người trong bộ phận. Có thể tách:

| Role | Quyền nghiệp vụ | Giới hạn cần có |
|---|---|---|
| HR Data Entry | Nhập/cập nhật hồ sơ được giao | Không tự duyệt thay đổi nhạy cảm |
| Time Entry | Nhập yêu cầu công trong phạm vi | Không tự duyệt công |
| Time Approver | Duyệt công của đơn vị được giao | Không sửa hồ sơ ngoài scope |
| Payroll Processor | Chạy bảng lương và kiểm tra kết quả | Không tự phê duyệt bảng lương/tệp chi |
| Payroll Approver | Duyệt bảng lương theo thẩm quyền | Không tự lập và thay đổi dữ liệu nguồn |
| Payroll Read-only | Xem kết quả theo phạm vi | Không sửa hoặc xuất dữ liệu ngoài quyền |
| HR Archive Reader | Tra cứu hồ sơ lịch sử theo scope | Không thực hiện giao dịch hiện hành |
| BI Aggregated Reader | Xem chỉ số tổng hợp | Không truy cập chi tiết lương cá nhân |

### 11.2. Tách quyền nhập công, duyệt công và chạy lương

Quy trình chấm công cần:

- Nhân viên/HR nhập yêu cầu công trong phạm vi được cấp.
- Quản lý trực tiếp duyệt công theo khoảng hiệu lực và đơn vị.
- HR kiểm tra ngoại lệ và xử lý hồi tố theo workflow riêng.
- Payroll Processor chỉ sử dụng dữ liệu công đã duyệt.
- Payroll Approver kiểm tra bảng lương và phê duyệt độc lập.
- Kế toán ghi sổ theo quyền riêng.
- Treasury/releaser lập hoặc xuất tệp chi theo quy trình độc lập.

Không để người nhập bảng công tự duyệt, người lập bảng lương tự duyệt hoặc người chạy lương tự phát hành lệnh chi.

### 11.3. Quyền xem lương cá nhân

Phải tách:

- Quyền xem hồ sơ nhân sự.
- Quyền xem bảng công.
- Quyền xem kết quả lương cá nhân.
- Quyền xem tổng chi phí theo cost center.
- Quyền xuất dữ liệu payroll.

Quyền BI xem tổng số người hoặc tổng chi phí theo đơn vị không được tự động mở drill-down tới tên nhân viên, lương, tài khoản hoặc chi tiết phụ cấp. Cần kiểm tra cả export, API, pivot, drill-through và cache.

### 11.4. Hồi tố sau khi bảng lương đã khóa

Khi có phiếu công/làm thêm được duyệt sau kỳ chốt:

- Giữ nguyên bảng lương đã khóa.
- Dùng quy trình retroactive adjustment riêng.
- Chỉ cấp quyền đọc dữ liệu nguồn đã được duyệt cho Payroll Processor.
- Phân bổ chi phí về đơn vị/ngày làm việc gốc theo policy.
- Không cấp lại quyền quản lý hồ sơ hiện tại cho người quản lý cũ.
- Phê duyệt và thanh toán phần chênh lệch qua quy trình độc lập.

### 11.5. Dữ liệu HR lịch sử

Quyền tra cứu archive phải tách khỏi quyền giao dịch hiện hành. Người quản lý cũ có thể cần xem dữ liệu trong giai đoạn họ chịu trách nhiệm nếu policy cho phép, nhưng không được tiếp tục sửa hồ sơ hoặc duyệt giao dịch sau khi quyền hiện hành đã kết thúc.

## 12. Quyền khẩn cấp và quyền đặc quyền

### 12.1. Emergency/break-glass access

Quyền khẩn cấp chỉ dùng khi có sự cố hoặc tình huống cấp thiết được định nghĩa. Quy trình cần:

- Incident/ticket ID và lý do.
- Phạm vi quyền tối thiểu.
- Người yêu cầu và người phê duyệt độc lập.
- Thời điểm bắt đầu và tự hết hạn.
- Ghi log đầy đủ thao tác.
- Thông báo cho Security/Control Owner.
- Rà soát sau khi kết thúc.

Không dùng break-glass để xử lý backlog thường ngày hoặc tránh workflow phê duyệt.

### 12.2. Privileged access management

Tài khoản admin, database, integration, service account và quyền cấu hình cần kiểm soát riêng:

- Tách tài khoản cá nhân và tài khoản quản trị.
- Dùng vault/PAM để quản lý credential.
- MFA và cấp quyền just-in-time khi phù hợp.
- Session recording hoặc command audit theo policy.
- Giới hạn thời gian và scope.
- Không dùng service account chung cho thao tác người dùng.
- Review owner, secret rotation và quyền định kỳ.

### 12.3. Quyền service account và integration user

Service account cần có:

- Owner nghiệp vụ và owner kỹ thuật.
- Mục đích, hệ thống gọi/nhận và API scope.
- Quyền tối thiểu theo integration contract.
- Credential/secret được quản lý an toàn.
- Ngày review, expiry hoặc quy trình rotation.
- Audit, monitoring và cảnh báo sử dụng bất thường.

Khi một integration ngừng hoạt động, phải thu hồi token, certificate, endpoint permission và subscription liên quan; không chỉ xóa user trên ERP.

## 13. Đồng bộ provisioning và deprovisioning

### 13.1. HRIS/IAM là nguồn sự kiện

Một mô hình phổ biến:

~~~text
HRIS / Approved Change Event
           |
           v
      Identity Governance
  - validate person/status
  - derive job/role/scope
  - SoD and approval
           |
           v
      Provisioning Orchestrator
       /       |        \
      v        v         v
    ERP      Fiori      BI
      \        |         /
       \       |        /
         Access Reconciliation
                  |
              Audit Store
~~~

Đây là mô hình logic. Có thể dùng IAM/IGA, workflow ERP hoặc quy trình kết hợp. Nguồn sự kiện nhân sự không tự động có quyền phê duyệt mọi role; quyền nhạy cảm vẫn cần owner xác nhận.

### 13.2. Event cần có

- Person/User ID và trạng thái làm việc.
- Event type: Joiner, Mover, Leaver, Temporary Access, Delegation End.
- Effective date/time và timezone.
- Job/position, organization, manager và cost center.
- Requested role/scope hoặc reference tới policy mapping.
- Approval/change ID.
- Source event version/correlation ID.

Consumer phải xử lý event idempotent và theo version để không áp dụng event cũ sau event mới. Nếu CC-B chưa tồn tại, ghi exception thay vì tự chọn CC-A.

### 13.3. Deprovisioning và xác nhận đầu cuối

Một sự kiện thu hồi cần được xác nhận tại từng hệ thống:

- Identity provider/SSO.
- ERP core và module nghiệp vụ.
- Fiori/portal.
- BI/reporting.
- Workflow/approval engine.
- VPN/mobile/API/service integration.
- Document/archive platform.

Dashboard nên hiển thị hệ thống đã hoàn tất, hệ thống lỗi, quyền còn tồn tại và owner xử lý. Không đóng leaver ticket khi chỉ một ứng dụng đã disable.

### 13.4. Xử lý lỗi đồng bộ

Nếu provisioning thành công ở ERP nhưng thất bại ở Fiori/BI:

- Ghi trạng thái partial và correlation ID.
- Không cấp thêm quyền rộng để “chữa nhanh”.
- Sửa mapping hoặc dependency ở nguồn chuẩn.
- Retry đúng event/version theo idempotency.
- Kiểm tra quyền thực tế trên ứng dụng.
- Chỉ đóng yêu cầu sau khi đối soát tất cả hệ thống trong scope.

## 14. Audit trail và bằng chứng quản trị quyền

### 14.1. Audit tối thiểu

Mỗi thay đổi quyền cần ghi:

| Trường | Nội dung |
|---|---|
| Request/Change ID | Mã yêu cầu hoặc thay đổi |
| Identity | User ID/Service Account |
| Action | Request, approve, grant, modify, revoke, certify |
| Role/permission | Quyền hoặc nhóm quyền thay đổi |
| Scope | Legal entity, unit, cost center, application |
| Before/after | Trạng thái/quyền trước và sau |
| Requested by | Người yêu cầu |
| Approved by | Người phê duyệt |
| Executed by | Người hoặc service cấp/thu hồi |
| Effective date/time | Thời điểm quyền có hiệu lực |
| Source event | HRIS/IAM/manual workflow |
| Result | Success, partial, failed, exception |
| Verification | Người kiểm tra và kết quả positive/negative |

### 14.2. Audit cho truy cập và sử dụng quyền

Với quyền nhạy cảm, cần ghi các hành động:

- Xem, sửa, duyệt, ghi sổ, export và tải dữ liệu.
- Thay đổi role, scope, delegation và approval authority.
- Truy cập break-glass/admin.
- Truy vấn dữ liệu HR/payroll và export report.
- Thay đổi quyền hoặc cấu hình SoD.

Log phải có actor thực, timestamp, application, object/record scope và correlation ID khi có. Không ghi nội dung nhạy cảm đầy đủ nếu chỉ cần ghi ID và metadata.

### 14.3. Bảo vệ audit

- Giới hạn quyền sửa/xóa log.
- Đồng bộ thời gian giữa các hệ thống.
- Bảo vệ log tập trung khỏi user được audit.
- Retention theo policy được xác nhận.
- Có khả năng tìm theo user, role, request ID và thời gian.
- Lưu evidence của access review và exception closure.

## 15. Báo cáo và chỉ số kiểm soát

Theo dõi các chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| Provisioning lead time | Thời gian từ request được duyệt đến quyền sẵn sàng |
| Deprovisioning SLA | Thời gian thu hồi sau event có hiệu lực |
| Stale access count | Số quyền không còn phù hợp nhiệm vụ |
| Orphan account count | Tài khoản không có owner hoặc identity hợp lệ |
| SoD conflict count | Số conflict chưa xử lý |
| Overdue access review | Review quá hạn |
| Temporary access expired | Quyền tạm đã hết hạn nhưng còn hiệu lực |
| Mover residual access | Quyền cũ còn sót sau điều chuyển |
| Leaver residual access | Quyền còn hoạt động sau nghỉ việc |
| Failed provisioning/deprovisioning | Event đồng bộ lỗi hoặc partial |
| Sensitive data access/export | Lượt truy cập/xuất dữ liệu nhạy cảm |

Không chỉ báo cáo số lượng role. Cần đo quyền thực tế còn hoạt động, phạm vi dữ liệu, thời hạn và trạng thái trên từng ứng dụng.

## 16. Tình huống HR-07: điều chuyển nhân viên giữa kỳ

> **Phạm vi:** Công ty giả lập NS01, giờ Việt Nam. NV-07 có mã đăng nhập U-07, vào làm ngày 01/07/2026 theo quyết định TD-07. Đơn vị A dùng CC-A; đơn vị B dùng CC-B. Các dữ liệu và quyền dưới đây chỉ dùng cho kiểm thử.

### 16.1. Phân công có hiệu lực

Quyết định DC-07 được duyệt ngày 13/07 và có hiệu lực từ **00:00 ngày 16/07/2026**:

| Khóa hồ sơ | Từ ngày | Đến hết ngày | Đơn vị | Trung tâm | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07 | 15/07 | A | CC-A | QL-A |
| NV-07/B | 16/07 | 31/08 | B | CC-B | QL-B |

Hai khoảng hiệu lực không được hở hoặc chồng lên nhau. U-07 là cùng một identity; NV-07 có hai bản ghi phân công theo thời gian, không phải hai nhân viên.

### 16.2. Quyền trước và sau điều chuyển

| Thời điểm | Quyền được giữ | Hành động phải bị từ chối |
|---|---|---|
| 15/07 | U-07 nhập yêu cầu công cho A/CC-A | Ghi cho B; tự duyệt công; xem lương người khác |
| 16/07 | U-07 nhập yêu cầu cho B/CC-B; QL-B duyệt công B | U-07 ghi cho A; QL-A sửa hồ sơ hiện tại của NV-07 |
| 06/08 | Nhóm lương đọc OT-07 đã duyệt để chạy hồi tố | Sửa trực tiếp bảng L-07 đã khóa; tự duyệt tệp chi |
| 01/09 | Người có quyền archive tra lịch sử theo phạm vi | U-07 đăng nhập hoặc thực hiện giao dịch sau khi nghỉ việc |

Quyền quản lý công phải theo khoảng hiệu lực. QL-A duyệt phần thuộc A đến hết 15/07; QL-B duyệt phần thuộc B từ 16/07. Việc giữ quyền xem lịch sử của QL-A, nếu được policy cho phép, không đồng nghĩa quyền sửa hồ sơ hiện tại.

### 16.3. Nhập lại sự kiện không tạo thêm nhân viên

Nhập lại TD-07 hoặc DC-07 với cùng mã và nội dung vẫn phải chỉ có một identity NV-07 và một kết quả phân công cho mỗi khoảng hiệu lực. Hệ thống cần:

- Dùng event/request ID và source version để nhận diện sự kiện đã xử lý.
- Không tạo user U-07 thứ hai.
- Không tạo hai assignment giống nhau trong cùng khoảng ngày.
- Nếu payload cùng ID nhưng khác nội dung, chuyển conflict để HR xác minh.
- Lưu lịch sử event và kết quả xử lý.

## 17. Xử lý ngoại lệ MAP-07 khi thiếu cost center

### 17.1. Lỗi dependency

Trong nhánh lỗi, hệ thống đích chưa có CC-B khi nhận DC-07. Không thể gán assignment mới vào một cost center chưa tồn tại hoặc không hợp lệ.

Hành động đúng:

1. Ghi ngoại lệ **MAP-07** với DC-07, NV-07, target scope và lỗi thiếu CC-B.
2. Giữ assignment A có hiệu lực đến hết 15/07 theo quyết định đã duyệt.
3. Chặn chốt lương cho hồ sơ NV-07 đang có dependency chưa hợp lệ.
4. Không tự gán toàn bộ tháng về CC-A để vượt lỗi.
5. Đồng bộ/tạo CC-B theo nguồn chuẩn và xác minh đúng NS01.
6. Gửi bù DC-07 theo cùng event identity/version hoặc correction reference được quy định.
7. Chạy lại và kiểm tra hai khoảng hiệu lực, approver và cost center.
8. Chỉ bỏ chặn sau khi HR và kế toán ký xác nhận.

### 17.2. Vì sao không được gán toàn tháng về CC-A?

Nếu gán cả tháng 7 cho CC-A, dữ liệu sẽ sai từ ngày 16/07, ảnh hưởng chi phí, báo cáo đơn vị và phân quyền quản lý công. Nếu cấp CC-B trước ngày hiệu lực mà không giới hạn thời gian, U-07 hoặc QL-B có thể thao tác quá sớm.

### 17.3. Bằng chứng đóng MAP-07

- DC-07 và ngày hiệu lực được duyệt.
- Bằng chứng CC-B đã tồn tại/được đồng bộ.
- Mapping/event version đã chạy lại.
- Kết quả assignment NV-07/A và NV-07/B không hở/chồng.
- Kết quả quyền U-07, QL-A và QL-B trước/sau.
- Đối chiếu chi phí và bảng công theo hai cost center.
- Chữ ký HR và kế toán xác nhận bỏ chặn.

## 18. Hồi tố OT-07 sau khi khóa bảng lương

### 18.1. Dữ kiện

Ngày 05/08, QL-A xác nhận phiếu OT-07 bị bỏ sót gồm 2 giờ làm thêm ngày 14/07. HR duyệt bổ sung ngày 06/08 qua quy trình hồi tố. Giờ làm thêm đã duyệt trả 75.000 đồng/giờ, do đó phần bổ sung là:

\[
2 \times 75.000 = 150.000\text{ đồng}
\]

Ngày làm việc gốc 14/07 thuộc khoảng NV-07/A và CC-A. Khoản 150.000 đồng được ghi trong bảng RET-07 tháng 8 nhưng phân bổ về CC-A. Người duyệt bác phương án chuyển khoản này sang CC-B.

### 18.2. Quyền cần có

- HR/manager có thẩm quyền xác nhận phiếu OT-07 theo quy trình hồi tố.
- HR Data/Payroll kiểm tra dữ liệu đã duyệt và ngày làm việc gốc.
- Payroll Processor được đọc OT-07 đã duyệt để lập phần chênh lệch.
- Người lập bảng lương không được duyệt bảng hoặc phát hành lệnh chi.
- PAY-DUYET kiểm tra và phê duyệt độc lập.
- Kế toán ghi sổ theo quyền riêng; thủ quỹ lập tệp; người được ủy quyền duyệt chi độc lập.

QL-A có thể xác nhận dữ liệu lịch sử thuộc thời gian quản lý nếu được cấp quyền hồi tố riêng, nhưng không được cấp lại quyền quản lý hồ sơ hiện tại của NV-07 sau điều chuyển.

### 18.3. Không sửa bảng lương đã khóa

L-07 đã khóa với chi phí 9.700.000 đồng. Giữ nguyên L-07 và tạo RET-07 chỉ cho phần chênh lệch 150.000 đồng:

- Không sửa trực tiếp L-07.
- Không chạy lại toàn bộ bảng lương tháng 7.
- Không chuyển chi phí 150.000 sang CC-B.
- Không cấp cho PAY-LAP quyền approve hoặc phát hành tệp chi.
- Không cho phép replay OT-07 tạo thêm bảng hoặc chi phí thứ hai.

Tệp CHI-RET-07 có đúng một dòng 150.000 đồng. BK-RET-07 ngày 07/08 xác nhận chi trả. Sau 07/08, lương phải trả và tạm ứng đều bằng 0.

### 18.4. Phân biệt báo cáo theo kỳ ghi sổ và tháng làm việc

| Cách nhìn | CC-A | CC-B | Tổng |
|---|---:|---:|---:|
| Theo kỳ ghi sổ: tháng 7 | 4.400.000 | 5.300.000 | 9.700.000 |
| Theo kỳ ghi sổ: tháng 8, phần RET-07 | 150.000 | 0 | 150.000 |
| Theo tháng làm việc sau hồi tố | 4.550.000 | 5.300.000 | 9.850.000 |

Hai cách nhìn có cùng tổng 9.850.000 đồng trên cùng phạm vi nhưng phân bổ kỳ khác nhau. Quyền báo cáo phải phản ánh đúng phạm vi dữ liệu; người chỉ được xem tổng hợp không được drill-through tới lương cá nhân.

### 18.5. Kiểm soát số liệu và tệp chi

Bảng công đã duyệt lúc 18:00 ngày 31/07 gồm:

| Bảng công | Cost center | Giờ thường | Giờ phép | Giờ thêm | Phụ cấp | Chi phí |
|---|---|---:|---:|---:|---:|---:|
| TS-A | CC-A | 80 | 8 | 0 | 0 | 4.400.000 |
| TS-B | CC-B | 96 | 0 | 4 | 200.000 | 5.300.000 |
| **Tổng** | | **176** | **8** | **4** | **200.000** | **9.700.000** |

Tổng giờ theo lịch là 184, gồm 176 giờ thực làm và 8 giờ phép có lương. Bốn giờ làm thêm ngày 21/07 đã được duyệt trong TS-B; hai giờ OT-07 ngày 14/07 được duyệt hồi tố và ghi riêng 150.000 đồng về CC-A.

ADV-07 ngày 10/07 là khoản tạm ứng 1.000.000 đồng. Ngày 31/07, sau khi cấn trừ, tạm ứng bằng 0 và lương phải trả còn 8.700.000 đồng. Tệp CHI-07 có một dòng cho NV-07; chỉ BK-07 ngày 03/08 mới đủ căn cứ đối chiếu thanh toán, biên nhận tệp không đủ để tất toán.

PAY-LAP không được duyệt bảng lương hoặc phát hành lệnh chi. PAY-DUYET kiểm tra độc lập; kế toán ghi sổ; thủ quỹ lập tệp; người được ủy quyền duyệt chi độc lập. Tệp CHI-RET-07 chỉ có một dòng 150.000 đồng. Tổng hai tệp lương là 8.850.000 đồng; cộng tiền tạm ứng đã chi, tổng tiền ra là 9.850.000 đồng. Quyền phải bảo đảm không phát lại OT-07 hoặc thông báo BK-RET-07 tạo thêm bảng, chi phí hay khoản chi thứ hai.

## 19. Kiểm thử quyền Fiori, BI và chấm dứt hợp đồng

### 19.1. Nhánh Fiori và INC-07

Trong nhánh Fiori riêng, sau điều chuyển U-07 vẫn nhìn thấy ứng dụng nhưng thao tác cho B bị từ chối lúc **08:10 ngày 16/07** vì role mới thiếu scope B. Đây là lỗi authorization/scope, không phải lỗi xác thực danh tính.

Quy trình xử lý:

1. Ghi INC-07 với user U-07, ứng dụng, hành động, thời điểm và scope B.
2. Giữ kết quả bị từ chối lúc 08:10 làm bằng chứng.
3. Kiểm tra role assignment, data scope và mapping của DC-07.
4. Xin phê duyệt bổ sung đúng quyền/scope B; không cấp wildcard hoặc toàn công ty.
5. Cập nhật role theo quy trình và lưu người phê duyệt/thực hiện.
6. Đăng xuất hoặc làm mới phiên theo cơ chế SSO/cache; thử lại bằng phiên mới lúc **09:00**.
7. Xác nhận yêu cầu cho B thành công, yêu cầu cho A vẫn bị từ chối.
8. Đính kèm cả hai kết quả trước/sau và negative test trước khi đóng INC-07.

Tile/ứng dụng hiển thị không chứng minh quyền dữ liệu đã được cấp. Phải kiểm tra cả thao tác trong ứng dụng và phạm vi bản ghi.

### 19.2. Nhánh kết thúc hợp đồng TV-07

Quyết định TV-07 có hiệu lực từ **00:00 ngày 01/09/2026**. Trên bản sao thử:

- U-07 không đăng nhập hoặc thực hiện giao dịch sau thời điểm hiệu lực.
- Thu hồi role trực tiếp và group membership.
- Thu hồi quyền kế thừa từ đơn vị cũ.
- Thu hồi workflow approval, delegation, Fiori, BI và API/session theo scope.
- Giữ lịch sử giao dịch và audit dưới identity U-07.
- Chỉ người có quyền archive được tra cứu lịch sử theo phạm vi được phê duyệt.

Trong nhánh thử, cố ý giữ nhầm role A từ nguồn cấp cũ để tái hiện lỗi. Sau đó thu hồi đúng nguồn cấp, làm mới phiên và thử lại. Lưu mã yêu cầu, người thực hiện, thời gian và kết quả trước/sau. Không kết luận thu hồi hoàn tất chỉ từ trạng thái disabled ở một ứng dụng.

### 19.3. Quyền BI và số người theo đơn vị

Bổ sung 9 nhân viên nền ở A và 7 ở B không thay đổi trong kỳ; họ chỉ tham gia phép đếm, không nằm trong bảng lương thử.

| Ngày | A | B | Tổng người khác nhau |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 | 9 | 8 | 17 |
| 31/07 | 9 | 8 | 17 |
| Sau khi TV-07 có hiệu lực | Theo roster còn hiệu lực | Theo roster còn hiệu lực | 16 |

Phân quyền BI:

| Tài khoản | Dữ liệu được xem | Dữ liệu bị từ chối |
|---|---|---|
| BI-A | Số người tổng hợp của A | B, chi tiết nhân viên, lương cá nhân, export payroll |
| BI-AB | Số người tổng hợp của A và B | Lương cá nhân, chi tiết phụ cấp và export payroll |
| BI-0 | Không có dữ liệu | A, B và mọi chi tiết |

Ba tài khoản BI đều không được xem lương cá nhân qua drill-down, chi tiết hoặc xuất tệp. Phải thử quyền ở dashboard, drill-through, API, export, cache và file tải xuống.

## 20. Bài tập thực hành

Sử dụng dữ liệu HR-07:

1. Thiết kế role assignment của U-07 cho A và B sao cho hai khoảng hiệu lực không hở hoặc chồng.
2. Nêu các hành động U-07 được phép và bị từ chối vào ngày 15/07 và 16/07.
3. Vì sao QL-A không được sửa hồ sơ hiện tại của NV-07 sau ngày 16/07 dù có thể cần tra cứu lịch sử?
4. Khi CC-B chưa có trong hệ thống đích, MAP-07 cần chặn điều gì và xử lý theo thứ tự nào?
5. Vì sao không được gán toàn bộ tháng 7 về CC-A để tránh lỗi mapping?
6. Ai được đọc OT-07 ngày 06/08, ai duyệt bảng lương và ai được xuất tệp chi?
7. Nêu cách kiểm tra quyền Fiori tại 08:10 và 09:00; vì sao phải thử bằng phiên mới?
8. TV-07 có hiệu lực lúc nào và những quyền nào phải thu hồi?
9. Nêu quyền của BI-A, BI-AB và BI-0; vì sao cả ba không được xem lương cá nhân?
10. Nêu bằng chứng cần lưu để xác nhận điều chuyển, hồi tố, thu hồi và rà soát quyền.

### Gợi ý tự đối chiếu

1. NV-07/A: 01–15/07, NS01/A/CC-A; NV-07/B: từ 00:00 16/07 đến 31/08, NS01/B/CC-B. Cùng identity U-07, hai assignment có khoảng hiệu lực liên tục, không chồng.
2. Ngày 15/07 U-07 chỉ nhập yêu cầu công cho A; không ghi cho B, tự duyệt hoặc xem lương người khác. Ngày 16/07 U-07 chỉ nhập yêu cầu cho B; QL-B duyệt công B; U-07 không ghi cho A và QL-A không sửa hồ sơ hiện tại.
3. Quyền xem lịch sử và quyền sửa hiện tại là hai quyền khác nhau. QL-A chỉ có thể được cấp quyền đọc lịch sử theo policy; quyền quản lý hiện tại kết thúc khi phân công A hết hiệu lực.
4. Ghi MAP-07, chặn chốt lương cho hồ sơ có dependency thiếu, giữ nguyên phân công A đến 15/07, đồng bộ CC-B, gửi bù DC-07, chạy lại, đối chiếu hai khoảng và chỉ bỏ chặn khi HR/kế toán ký.
5. Vì từ 16/07 NV-07 thuộc B/CC-B; gán toàn tháng cho A làm sai chi phí và quyền quản lý.
6. Payroll Processor được đọc OT-07 đã duyệt và chạy hồi tố; Payroll Approver duyệt độc lập; kế toán ghi sổ; thủ quỹ lập tệp; người được ủy quyền duyệt chi độc lập. Không người nào tự thực hiện các bước xung đột.
7. Lúc 08:10 thao tác B bị từ chối do thiếu scope B. Sau approval, cập nhật đúng scope và thử bằng phiên mới lúc 09:00: B thành công, A vẫn bị từ chối. Phiên mới loại trừ kết quả cache/session cũ.
8. TV-07 hiệu lực 00:00 ngày 01/09; thu hồi đăng nhập, role, group, approval/delegation, Fiori, BI, API/session và quyền giao dịch; giữ audit và chỉ cho archive reader được phê duyệt tra lịch sử.
9. BI-A xem tổng A; BI-AB xem tổng A và B; BI-0 không xem dữ liệu. Không tài khoản nào được drill-through hoặc export lương cá nhân.
10. Lưu TD-07/DC-07/TV-07, role/scope trước-sau, ngày hiệu lực, approval, MAP-07, kết quả Fiori trước-sau, OT-07/RET-07, SoD check, access review, kết quả BI, user/time và xác nhận thu hồi trên từng ứng dụng.

## 21. Ma trận kiểm thử vòng đời quyền

| Test ID | Thời điểm/kịch bản | Kết quả mong đợi |
|---|---|---|
| IAM-01 | Joiner: identity NV-07/U-07 được tạo theo TD-07 | Một identity duy nhất, đúng trạng thái và ngày vào làm |
| IAM-02 | Gửi lại TD-07 cùng ID/nội dung | Không tạo user hoặc assignment trùng |
| IAM-03 | U-07 nhập công cho A ngày 15/07 | Thành công trong A/CC-A |
| IAM-04 | U-07 nhập công cho B ngày 15/07 | Bị từ chối |
| IAM-05 | U-07 tự duyệt công hoặc xem lương người khác | Bị từ chối theo SoD/data scope |
| IAM-06 | Mover DC-07 tại 00:00 ngày 16/07 | Assignment A kết thúc, B bắt đầu; không hở/chồng |
| IAM-07 | U-07 nhập công cho B ngày 16/07 | Thành công trong B/CC-B |
| IAM-08 | U-07 nhập công cho A ngày 16/07 | Bị từ chối |
| IAM-09 | QL-B duyệt công B từ 16/07 | Thành công trong phạm vi B |
| IAM-10 | QL-A sửa hồ sơ hiện tại NV-07 sau 16/07 | Bị từ chối; quyền lịch sử nếu có chỉ đọc |
| IAM-11 | CC-B thiếu khi nhận DC-07 | Tạo MAP-07, chặn chốt lương hồ sơ NV-07 |
| IAM-12 | Gán toàn bộ tháng 7 về CC-A để né MAP-07 | Bị từ chối; không làm sai phân bổ |
| IAM-13 | CC-B đồng bộ và DC-07 gửi bù | Hai khoảng hiệu lực đúng; HR/kế toán xác nhận mới bỏ chặn |
| IAM-14 | PAY-LAP lập bảng lương | Có thể lập theo quyền, không thể tự duyệt hoặc phát hành lệnh chi |
| IAM-15 | PAY-DUYET kiểm tra và duyệt độc lập | Approval gắn đúng version và scope |
| IAM-16 | Kế toán ghi sổ, thủ quỹ lập tệp, người ủy quyền duyệt chi | Mỗi bước đúng vai trò; không có người tự duyệt việc mình lập |
| IAM-17 | Payroll Processor đọc OT-07 đã duyệt ngày 06/08 | Được đọc cho hồi tố; không sửa L-07 đã khóa |
| IAM-18 | RET-07 ghi phần 150.000 vào CC-A | Không chuyển sang CC-B; không chạy lại toàn bộ L-07 |
| IAM-19 | Fiori thao tác B lúc 08:10 ngày 16/07 khi thiếu scope | Bị từ chối; ghi INC-07 |
| IAM-20 | Sau approval, thử phiên mới lúc 09:00 | B thành công, A vẫn bị từ chối |
| IAM-21 | BI-A truy vấn số người | Chỉ thấy tổng A; không xem/export lương cá nhân |
| IAM-22 | BI-AB truy vấn số người | Thấy tổng A và B; không xem/export lương cá nhân |
| IAM-23 | BI-0 truy vấn dữ liệu | Không thấy A, B hoặc chi tiết |
| IAM-24 | TV-07 hiệu lực 00:00 ngày 01/09 | U-07 không đăng nhập/giao dịch; lịch sử vẫn truy được theo quyền archive |
| IAM-25 | Giữ nhầm role A sau điều chuyển trên bản sao | Negative test phát hiện; thu hồi từ nguồn cấp và thử lại |
| IAM-26 | Thu hồi user chỉ ở directory nhưng Fiori session còn hiệu lực | Test phải phát hiện session/token còn hoạt động và xử lý |
| IAM-27 | Delegation hết hạn | Người được ủy quyền không còn approve |
| IAM-28 | Quyền break-glass hết thời hạn | Tự thu hồi và có hậu kiểm |
| IAM-29 | Access review quyết định revoke | Thu hồi trên tất cả ứng dụng trong scope và xác minh âm tính |
| IAM-30 | Người dùng không phản hồi access review | Escalate; không tự coi là retain |

## 22. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Cấp quyền theo chức danh chung, không xét nhiệm vụ | Quyền rộng hơn nhu cầu | Role catalog và approval theo nhiệm vụ |
| Chỉ cấp role, không giới hạn data scope | Xem/sửa dữ liệu ngoài đơn vị | RBAC kết hợp ABAC/row-level scope |
| Điều chuyển chỉ thêm role mới | Quyền cũ còn tồn tại | Mover workflow thu hồi và cấp theo effective date |
| Cấp quyền mới trước ngày hiệu lực | Người dùng thao tác quá sớm | Scheduled assignment và runtime date check |
| Chỉ thu hồi user trong directory | Session, token hoặc quyền app còn sống | Deprovisioning đầu cuối và kiểm tra từng ứng dụng |
| Xóa identity khỏi audit khi nghỉ việc | Mất khả năng truy vết | Disable identity, giữ actor history |
| Người nhập công tự duyệt công | Gian lận hoặc sai công khó phát hiện | SoD và approver độc lập |
| PAY-LAP tự duyệt hoặc phát hành lệnh chi | Tự tạo và tự chuyển tiền | Tách payroll processor, approver, accounting và treasury |
| Coi tile Fiori hiển thị là đủ quyền | Thao tác có thể vẫn bị deny hoặc scope sai | Kiểm thử chức năng và data scope |
| BI aggregate được drill-down tới lương | Rò rỉ dữ liệu cá nhân | Row/field masking, export control và negative tests |
| Cấp lại quyền quản lý cũ để xử lý hồi tố | Người quản lý cũ sửa dữ liệu hiện tại | Quyền retroactive read/review riêng |
| Không rà soát quyền kế thừa | Quyền cũ vẫn còn qua group/parent role | Reconcile effective permissions |
| Ngoại lệ SoD không có ngày hết hạn | Quyền xung đột tồn tại vô thời hạn | Exception owner, expiry và compensating control |
| Rà soát bằng cách certify all | Không phát hiện quyền không còn phù hợp | Reviewer xem scope, nhiệm vụ và evidence |
| Chỉ dựa vào trạng thái provisioning | Quyền thực tế có thể sai hoặc chưa đồng bộ | Positive/negative test sau cấp/thu hồi |

## 23. Checklist nghiệm thu quản trị vòng đời quyền

- [ ] Có role catalog, role owner, data owner và định nghĩa scope.
- [ ] Authentication và authorization được phân biệt.
- [ ] Quyền chức năng và phạm vi dữ liệu được kiểm soát riêng.
- [ ] Có least privilege, need-to-know, deny-by-default và SoD.
- [ ] Access request có lý do, nhiệm vụ, role, scope, effective date và approver.
- [ ] Người yêu cầu không tự phê duyệt quyền của mình.
- [ ] Provisioning được xác minh trên ứng dụng đích bằng positive và negative test.
- [ ] Mover event kết thúc assignment cũ và cấp assignment mới đúng thời điểm.
- [ ] Quyền trực tiếp, group, kế thừa, delegation và API đều được kiểm tra.
- [ ] Leaver event thu hồi SSO, ERP, Fiori, BI, workflow, mobile, API/session và quyền export.
- [ ] Lịch sử giao dịch và audit vẫn giữ identity gốc sau khi disable.
- [ ] Access review có population, reviewer, due date, decision và escalation.
- [ ] Không phản hồi review không được tự động hiểu là đồng ý giữ quyền.
- [ ] SoD conflict có preventive/detective control và exception expiry.
- [ ] HR/time/payroll có tách quyền nhập, duyệt, chạy lương, ghi sổ và xuất tệp.
- [ ] Quyền xem tổng hợp không cho phép drill-through/export lương cá nhân.
- [ ] Quyền khẩn cấp và privileged access có thời hạn, audit và hậu kiểm.
- [ ] Service account có owner, purpose, scope, secret rotation và review.
- [ ] Provisioning/deprovisioning có correlation ID, idempotency và reconciliation.
- [ ] Audit lưu requester, approver, executor, before/after, scope, timestamp và kết quả.
- [ ] HR-07 DC-07, MAP-07, OT-07, INC-07, TV-07 và BI scopes đã được kiểm thử theo dữ kiện.
- [ ] Có bằng chứng quyền đúng/sai trước và sau điều chuyển, hồi tố và nghỉ việc.

**Điểm cốt lõi:** Quyền ERP phải đi theo vòng đời công việc và thời điểm hiệu lực. Cấp quyền cần đúng người, đúng vai trò, đúng phạm vi và có phê duyệt; điều chuyển phải kết thúc quyền cũ và cấp quyền mới đồng thời; nghỉ việc phải thu hồi quyền trên mọi ứng dụng nhưng vẫn giữ lịch sử; access review phải xác nhận quyền thực tế chứ không chỉ danh sách role. Tình huống HR-07 cho thấy một thay đổi tổ chức có thể tác động đồng thời tới HR, chấm công, payroll, Fiori và BI, vì vậy cần đối soát cả dữ liệu, quyền và kết quả giao dịch trước khi đóng thay đổi.
