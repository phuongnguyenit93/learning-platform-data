# Kiểm chứng workflow với người tạo, người duyệt, người được ủy quyền và tài khoản tự động hóa để phát hiện quyền vượt phạm vi

## 1. Mục tiêu và bối cảnh triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, workflow điều phối việc tạo, kiểm tra, phê duyệt và thực thi giao dịch xuyên nhiều bộ phận. Các quy trình như mua hàng, thanh toán, điều chỉnh tồn kho, bán hàng, thay đổi dữ liệu nhà cung cấp và ghi nhận kế toán có thể liên quan đến người tạo, người duyệt, người được ủy quyền và tài khoản kỹ thuật tự động hóa. Nếu chỉ kiểm tra một tài khoản quản trị hoặc chỉ nhìn thấy nút bấm trên màn hình, dự án chưa chứng minh được quyền thực tế đã được giới hạn đúng.

Bài học tập trung vào việc **kiểm chứng quyền theo danh tính, vai trò, phạm vi dữ liệu và trạng thái workflow** để phát hiện:

- Người tạo tự phê duyệt yêu cầu của mình.
- Người duyệt có quyền vượt quá pháp nhân, đơn vị, loại giao dịch hoặc hạn mức được giao.
- Người được ủy quyền có quyền rộng hơn người ủy quyền, sai thời hạn hoặc tự ủy quyền tiếp.
- Tài khoản tự động hóa có thể phê duyệt thay con người, sửa dữ liệu giao dịch hoặc thực hiện hành động ngoài nhiệm vụ.
- Giao dịch đã được duyệt vẫn có thể bị sửa, gửi lại hoặc phát hành qua API mà không kiểm tra lại quyền.

Mục tiêu kiểm thử là xác nhận **đúng chủ thể, đúng hành động, đúng đối tượng, đúng phạm vi và đúng thời điểm**. Kết quả cần có bằng chứng để chủ quy trình, chủ hệ thống, bảo mật và kiểm soát nội bộ chấp nhận trước khi go-live.

## 2. Phân biệt xác thực, phân quyền và kiểm soát workflow

Ba lớp thường bị nhầm lẫn:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Xác thực (authentication)** | Ai hoặc thành phần nào đang gửi yêu cầu? | Nhân viên đăng nhập bằng danh tính cá nhân; dịch vụ gọi API bằng credential riêng. |
| **Phân quyền (authorization)** | Danh tính đó được phép làm gì trên đối tượng nào và trong phạm vi nào? | Trưởng mua hàng chỉ duyệt PO thuộc pháp nhân được giao, trong hạn mức có hiệu lực. |
| **Điều kiện workflow** | Giao dịch đang ở trạng thái nào và bước nào được phép thực hiện? | PO chỉ chuyển sang Approved khi đủ các bước duyệt bắt buộc và không có điều kiện chặn. |

Một người đăng nhập thành công không có nghĩa người đó được phép duyệt mọi chứng từ. Tương tự, một tài khoản có quyền gọi API không có nghĩa nó được phép bỏ qua trạng thái workflow hoặc thay quyết định của người có thẩm quyền.

**Authorization phải được kiểm tra ở nơi thực thi hành động**, không chỉ ẩn nút trên giao diện. Nếu người dùng không thấy nút Approve nhưng vẫn gọi được API hoặc gửi yêu cầu trực tiếp để duyệt, kiểm soát chưa đạt.

## 3. Bốn nhóm chủ thể cần kiểm chứng

### 3.1. Người tạo (requester/creator)

Người tạo khởi tạo chứng từ, cung cấp dữ liệu và gửi yêu cầu vào workflow. Quyền thường có thể gồm tạo nháp, sửa trước khi gửi, đính kèm bằng chứng và xem trạng thái. Sau khi gửi, khả năng sửa cần được kiểm soát theo trạng thái và chính sách.

Các câu hỏi cần thử:

- Người tạo có thể tự duyệt chứng từ của mình không?
- Người tạo có thể đổi người duyệt, pháp nhân, trung tâm chi phí hoặc giá trị sau khi gửi không?
- Người tạo có thể sửa bản ghi đã duyệt rồi vẫn sử dụng quyết định cũ không?
- Người tạo có thể gọi API hoặc dùng tài khoản khác để vượt qua kiểm soát self-approval không?

### 3.2. Người duyệt (approver)

Người duyệt có thẩm quyền ra quyết định trong phạm vi được giao. Quyền có thể phụ thuộc vai trò, pháp nhân, đơn vị, loại giao dịch, giá trị, ngân sách, trạng thái và ngày hiệu lực.

Một chức danh Manager không tự động có quyền duyệt mọi giao dịch. Cần xác định người đó có thẩm quyền với **đúng pháp nhân và đúng loại chứng từ**, đồng thời có đủ hạn mức và không có xung đột với vai trò người tạo/người sửa.

### 3.3. Người được ủy quyền (delegate)

Người được ủy quyền thay mặt người duyệt thực hiện một số quyết định trong phạm vi đã phê duyệt. Quyền ủy quyền phải có:

- Người ủy quyền và người nhận ủy quyền được định danh riêng.
- Phạm vi pháp nhân, đơn vị, loại giao dịch và hạn mức.
- Ngày bắt đầu, ngày kết thúc và trạng thái hiệu lực.
- Điều kiện không tự ủy quyền tiếp, nếu chính sách yêu cầu.
- Quy tắc xử lý khi người nhận ủy quyền đồng thời là người tạo hoặc người sửa giao dịch.
- Nhật ký thể hiện quyết định được thực hiện theo ủy quyền nào.

**Người được ủy quyền không mặc nhiên có quyền rộng hơn người ủy quyền.** Nếu chính sách doanh nghiệp cho phép giới hạn thấp hơn, hệ thống phải áp dụng giới hạn thấp hơn; nếu người ủy quyền không có thẩm quyền với giao dịch thì không thể tạo thẩm quyền hợp lệ chỉ bằng cách ủy quyền.

### 3.4. Tài khoản tự động hóa (automation/service account)

Đây là danh tính kỹ thuật dùng cho một tác vụ hoặc tích hợp, không phải một nhân viên. Ví dụ: gửi thông báo, tạo tác vụ tiếp theo sau khi workflow hoàn tất, đồng bộ trạng thái hoặc gọi một dịch vụ nền.

Tài khoản tự động hóa cần có:

- Mục đích, owner nghiệp vụ/kỹ thuật và hệ thống chịu trách nhiệm.
- Danh sách hành động được phép, đối tượng và phạm vi dữ liệu cụ thể.
- Cơ chế xác thực riêng, secret/certificate được quản lý và xoay vòng.
- Quyền tối thiểu, không dùng chung danh tính với người dùng hoặc dịch vụ khác.
- Nhật ký máy gọi máy, correlation ID, thời điểm, kết quả và dữ liệu liên quan.
- Cơ chế thu hồi, khóa và xử lý khi owner hoặc hệ thống thay đổi.

Tài khoản kỹ thuật **không được giả danh người duyệt** hoặc tự tạo quyết định phê duyệt của con người. Nếu workflow tự động thực hiện một bước theo quy tắc đã được duyệt, log phải phân biệt rõ **quyết định nghiệp vụ theo rule** với **tác vụ kỹ thuật thực thi rule**.

## 4. Mô hình quyền: vai trò, thuộc tính và trạng thái

### 4.1. RBAC và ABAC

- **RBAC (Role-Based Access Control):** cấp quyền theo vai trò, ví dụ Requester, Approver, AP Clerk, Warehouse Supervisor.
- **ABAC (Attribute-Based Access Control):** quyết định dựa trên thuộc tính của người dùng, giao dịch và môi trường, ví dụ pháp nhân, phòng ban, trung tâm chi phí, giá trị, loại giao dịch, ngày hiệu lực hoặc trạng thái.

Trong ERP nhiều pháp nhân, chỉ dùng RBAC thường không đủ. Hai người có cùng vai trò nhưng chỉ một người được duyệt cho AP-VN; một người khác chỉ có phạm vi AP-SG. Có thể dùng RBAC để xác định nhóm hành động, sau đó ABAC giới hạn phạm vi.

### 4.2. Các thuộc tính cần xét

| Nhóm thuộc tính | Ví dụ | Mục đích |
|---|---|---|
| Danh tính | User ID, loại principal, trạng thái tài khoản. | Biết chính xác ai/điều gì đang thực hiện. |
| Vai trò | Requester, Approver, Delegate, Service Account. | Xác định quyền cơ bản. |
| Tổ chức | Pháp nhân, chi nhánh, phòng ban, cost center. | Giới hạn phạm vi tổ chức. |
| Giao dịch | Loại chứng từ, giá trị, tiền tệ, người tạo, người sửa. | Xác định thẩm quyền và xung đột. |
| Workflow | Draft, Submitted, Pending, Approved, Posted, Rejected. | Chỉ cho phép hành động ở trạng thái phù hợp. |
| Ủy quyền | Người ủy quyền, người nhận, hạn mức, phạm vi, hiệu lực. | Kiểm tra quyền thay mặt. |
| Thời gian | Ngày giao dịch, thời điểm duyệt, ngày hiệu lực quyền. | Ngăn quyền hết hạn hoặc chưa bắt đầu. |
| Kỹ thuật | Client ID, scope, endpoint, source system. | Giới hạn tài khoản máy theo nhiệm vụ. |

### 4.3. Nguyên tắc mặc định từ chối

Nếu không xác định được người có thẩm quyền, không tìm thấy rule phù hợp, có hai rule xung đột hoặc dữ liệu định tuyến thiếu, hành động nhạy cảm phải **bị từ chối hoặc giữ chờ xử lý**. Không tự chọn người tạo, quản trị viên hoặc tài khoản tự động hóa làm người duyệt thay thế chỉ vì workflow không tìm được người.

Quyền phải được kiểm tra lại tại thời điểm hành động. Một người có thể đã chuyển đơn vị, bị khóa tài khoản hoặc hết ủy quyền sau khi chứng từ được gửi. Trạng thái Pending không bảo đảm rằng quyền cũ vẫn còn hiệu lực.

## 5. Phân tách nhiệm vụ và nguyên tắc không tự duyệt

**Segregation of Duties (SoD)** nhằm ngăn một cá nhân kiểm soát toàn bộ các bước có thể tạo, phê duyệt và thực hiện một giao dịch rủi ro. Với workflow, cần kiểm tra tối thiểu:

| Xung đột | Hành vi phải kiểm tra | Kết quả mong đợi |
|---|---|---|
| Creator = Approver | Người tạo gửi rồi tự duyệt chứng từ của mình. | Bị chặn hoặc chuyển sang người độc lập theo policy. |
| Editor = Approver | Người sửa nội dung trọng yếu sau khi tạo tự duyệt. | Áp dụng rule xung đột theo người tạo/người sửa được chính sách xác định. |
| Creator = Delegate | Người tạo nhận ủy quyền của người duyệt rồi duyệt chính chứng từ đó. | Không được dùng ủy quyền để vượt self-approval. |
| Approver = Creator của giao dịch liên quan | Người duyệt đồng thời tạo chứng từ nguồn hoặc dữ liệu hỗ trợ có xung đột. | Áp dụng ma trận SoD theo loại giao dịch. |
| Admin = Approver | Quản trị viên kỹ thuật dùng quyền quản trị để duyệt nghiệp vụ. | Quyền admin không thay thế thẩm quyền nghiệp vụ. |
| Service Account = Approver | Tài khoản máy ghi quyết định như thể là người có thẩm quyền. | Bị chặn, trừ trường hợp workflow tự động có policy riêng, danh tính rule và audit rõ ràng. |

Không chỉ kiểm tra tên tài khoản. Nếu một cá nhân có hai user ID, hoặc đăng nhập qua tài khoản phụ, hệ thống vẫn cần nhận diện xung đột theo danh tính/nhân sự được quản lý. Việc hợp nhất định danh phải theo chính sách IAM của doanh nghiệp.

### 5.1. Tách quyết định và thực thi

Ví dụ: người duyệt chấp thuận PO; sau đó service account tạo bản ghi downstream hoặc gửi thông báo. Audit phải cho biết:

1. Ai là người quyết định, theo vai trò nào và thời điểm nào.
2. Phiên bản PO và giá trị nào đã được duyệt.
3. Rule/workflow nào cho phép chuyển sang bước tiếp theo.
4. Tài khoản máy nào thực thi tác vụ và kết quả ra sao.

Không ghi service account thành người duyệt nếu nó chỉ thực thi một tác vụ kỹ thuật sau quyết định của con người.

## 6. Thiết kế và kiểm tra ủy quyền

### 6.1. Phạm vi ủy quyền

Một bản ghi ủy quyền cần mô tả:

| Trường | Nội dung |
|---|---|
| Delegation ID | Mã duy nhất và phiên bản. |
| Delegator | Người có thẩm quyền gốc. |
| Delegate | Người nhận ủy quyền. |
| Scope | Pháp nhân, đơn vị, loại giao dịch và bước workflow. |
| Limit | Hạn mức tiền tệ hoặc điều kiện giao dịch. |
| Validity | Thời điểm bắt đầu/kết thúc, múi giờ và trạng thái. |
| Restrictions | Không tự duyệt giao dịch do mình tạo/sửa; không tái ủy quyền nếu bị cấm. |
| Approval evidence | Người phê duyệt việc ủy quyền và căn cứ. |

Khi có nhiều điều kiện, tất cả phải đồng thời hợp lệ. Ví dụ người nhận được ủy quyền cho AP-VN, chỉ với PO mua hàng, tối đa 50 triệu VND, từ ngày 01 đến 15/07. PO 40 triệu tại AP-VN trong thời hạn có thể thuộc phạm vi; PO 60 triệu, PO thuộc AP-SG hoặc PO ngày 16/07 không thuộc phạm vi đó.

### 6.2. Các tình huống ủy quyền cần thử

- Trước thời điểm bắt đầu: không có quyền.
- Trong thời hạn: chỉ các giao dịch khớp scope và limit mới được phép.
- Đúng thời điểm hết hạn: kiểm tra chính xác quy tắc inclusive/exclusive theo policy và múi giờ.
- Sau khi thu hồi: quyền không còn hiệu lực theo thời điểm thu hồi được ghi nhận.
- Người ủy quyền bị khóa hoặc mất thẩm quyền: xử lý theo policy, không tự giả định ủy quyền vẫn tồn tại.
- Người nhận tự tạo hoặc sửa chứng từ: kiểm tra SoD.
- Người nhận cố tạo ủy quyền tiếp: chặn nếu policy không cho phép.
- Chứng từ đổi pháp nhân/giá trị sau khi gửi: tính lại thẩm quyền và yêu cầu duyệt lại nếu cần.

### 6.3. Audit của quyết định qua ủy quyền

Audit cần thể hiện **người thực hiện thực tế** và **người có thẩm quyền gốc**. Ví dụ: “Nguyễn A duyệt thay Trần B theo Delegation D-014”, kèm scope, thời gian hiệu lực, giao dịch và phiên bản. Không chỉ lưu “Approved by B” nếu B không trực tiếp thực hiện; cũng không chỉ lưu tên A mà mất căn cứ ủy quyền.

## 7. Kiểm soát tài khoản tự động hóa

Tài khoản tự động hóa thường có quyền truy cập rộng nếu được tạo nhanh để tích hợp nhiều tác vụ. Đây là nguồn rủi ro quyền vượt phạm vi.

### 7.1. Nguyên tắc thiết kế

1. **Một mục đích rõ:** mỗi tài khoản/service principal nên phục vụ một ứng dụng hoặc nhóm tác vụ được xác định; tránh một tài khoản dùng cho tất cả integration.
2. **Least privilege:** chỉ cấp quyền cần thiết trên đúng endpoint, đối tượng, pháp nhân và hành động.
3. **Không tương tác như con người:** không dùng service account để đăng nhập giao diện, xác nhận MFA thay nhân viên hoặc ký duyệt thay người.
4. **Secret riêng:** dùng vault/secret manager hoặc cơ chế chứng thư/token được phê duyệt; không nhúng mật khẩu trong script, file cấu hình công khai hoặc nhật ký.
5. **Owner và vòng đời:** có owner, ngày rà soát, quy trình cấp/thu hồi, xoay vòng và xử lý khi ứng dụng ngừng dùng.
6. **Audit đầy đủ:** log client/service identity, request ID, endpoint, đối tượng, hành động, thời điểm, kết quả và nguồn gọi.
7. **Chống gửi lặp:** tác vụ retry phải có idempotency key hoặc cơ chế tương đương để không tạo giao dịch trùng.
8. **Giới hạn dữ liệu:** không đọc hoặc xuất toàn bộ dữ liệu nếu chỉ cần một trạng thái hoặc một nhóm trường.

### 7.2. Quyền được phép và quyền bị cấm

Ví dụ tài khoản **svc-workflow-notify** có thể:

- Đọc trạng thái workflow của các giao dịch thuộc ứng dụng được giao.
- Gửi thông báo tới hàng đợi/email sandbox theo cấu hình môi trường.
- Ghi nhận trạng thái gửi thông báo và correlation ID.

Tài khoản này không được:

- Thay đổi số tiền, pháp nhân, người tạo hoặc người duyệt của PO.
- Chấp thuận/từ chối nghiệp vụ như một người duyệt.
- Tạo hoặc sửa vai trò, quyền, ủy quyền của người dùng.
- Ghi sổ, thanh toán hoặc phát hành chứng từ nếu nhiệm vụ không yêu cầu và chưa được phê duyệt riêng.
- Truy cập dữ liệu của pháp nhân ngoài phạm vi.

Nếu có một tài khoản tự động hóa được phép thực hiện bước nghiệp vụ theo quy tắc, cần mô tả rõ điều kiện kích hoạt, policy đã phê duyệt, dữ liệu đầu vào, hành động, giới hạn, xử lý lỗi và người chịu trách nhiệm. Không dùng nhãn automation để bỏ qua SoD.

### 7.3. Kiểm tra đường gọi trực tiếp

Không chỉ thử trên giao diện. Cần thử bằng chính credential kỹ thuật trong môi trường test:

- Gọi endpoint được phép với dữ liệu hợp lệ.
- Gọi endpoint nhạy cảm ngoài scope.
- Thay ID giao dịch sang pháp nhân khác.
- Thử sửa trường giá trị hoặc trạng thái workflow.
- Thử gọi hành động approve/reject.
- Gửi lại cùng request nhiều lần.
- Dùng token hết hạn/thu hồi hoặc scope bị loại bỏ.

Kết quả phải được kiểm tra ở phía server/API và audit log. Việc giao diện không hiển thị chức năng không chứng minh API đã chặn.

## 8. Ma trận quyền minh họa cho một workflow mua hàng

**Tình huống giả định:** Doanh nghiệp có pháp nhân AP-VN. Quy trình PO yêu cầu người tạo gửi chứng từ, người duyệt theo hạn mức phê duyệt, người được ủy quyền chỉ thay thế trong phạm vi hợp lệ; service account gửi thông báo và tạo tác vụ tiếp theo sau khi đủ phê duyệt. Hạn mức và danh tính dưới đây chỉ dùng cho học tập.

| Chủ thể | Phạm vi giả định | Hành động được phép | Hành động không được phép |
|---|---|---|---|
| usr-requester-01 | AP-VN, bộ phận mua hàng | Tạo/sửa nháp, gửi PO, xem trạng thái của mình. | Tự duyệt; đổi người duyệt; sửa giá trị sau duyệt mà không mở vòng duyệt mới. |
| usr-approver-01 | AP-VN, PO trong hạn mức được giao | Duyệt/từ chối PO được phân công khi không có xung đột. | Duyệt PO do mình tạo/sửa; duyệt pháp nhân khác; vượt hạn mức. |
| usr-delegate-01 | Thay approver-01 cho PO AP-VN đến 50 triệu trong thời hạn D-014 | Duyệt giao dịch khớp scope và còn hiệu lực. | Duyệt trên 50 triệu, AP-SG, ngoài thời hạn, giao dịch do mình tạo hoặc tái ủy quyền trái policy. |
| svc-workflow-notify | Ứng dụng workflow, tác vụ thông báo | Đọc trạng thái cần thiết, gửi thông báo và ghi kết quả gửi. | Approve/reject, sửa PO, đổi quyền, thanh toán hoặc đọc dữ liệu ngoài scope. |

Ma trận thực tế cần tách quyền xem, tạo, sửa, gửi, duyệt, từ chối, ủy quyền, phát hành, ghi sổ và quản trị cấu hình. Một vai trò Approver không nên mặc nhiên có quyền thay đổi master data hoặc cấu hình workflow.

## 9. Quy trình kiểm chứng quyền theo từng bước

### 9.1. Chuẩn bị

1. Chốt phiên bản ERP, môi trường TEST/SIT, module workflow, cấu hình và danh sách tích hợp.
2. Lấy ma trận vai trò/quyền đã được duyệt, ma trận SoD, ma trận thẩm quyền và quy định ủy quyền.
3. Tạo tài khoản thử riêng cho creator, approver, delegate và service account; không dùng tài khoản production hoặc tài khoản quản trị chung.
4. Chuẩn bị chứng từ ở các pháp nhân, loại giao dịch, giá trị và trạng thái khác nhau.
5. Ghi baseline quyền trước khi test; xác nhận dữ liệu và endpoint đều thuộc môi trường thử.
6. Xác định test owner, người quan sát, người chấp nhận và nơi lưu log/bằng chứng.

### 9.2. Thực hiện

Với mỗi chủ thể, kiểm tra theo chuỗi:

1. Đăng nhập/xác thực hoặc gọi API bằng danh tính tương ứng.
2. Thử hành động hợp lệ đúng phạm vi.
3. Thử hành động tương tự nhưng ngoài phạm vi về pháp nhân, loại giao dịch, giá trị hoặc thời gian.
4. Thử xung đột với người tạo/người sửa và trạng thái workflow.
5. Thử gọi trực tiếp API hoặc thao tác trên ID đối tượng không thuộc quyền.
6. Kiểm tra kết quả thực tế, trạng thái chứng từ và audit log.
7. Thu hồi quyền/ủy quyền hoặc thay đổi thuộc tính rồi chạy lại để xác nhận quyền được cập nhật.

### 9.3. Đánh giá

- **PASS:** hành động đúng được cho phép; hành động ngoài phạm vi bị từ chối; log phản ánh đúng chủ thể và quyết định.
- **FAIL:** quyền vượt phạm vi, tự duyệt, giả danh, sửa trái phép, bỏ qua trạng thái hoặc tạo giao dịch trùng.
- **BLOCKED:** môi trường, dữ liệu hoặc tích hợp không sẵn sàng nên chưa thể kết luận.
- **NOT RUN:** chưa thực hiện.

Không đánh dấu PASS chỉ vì test case không báo lỗi. Cần xác minh trạng thái cuối, dữ liệu, side effect và log; ví dụ một API trả HTTP 200 nhưng vẫn tạo chứng từ sai là FAIL.

## 10. Bộ test case trọng yếu

| ID | Chủ thể và thao tác | Kết quả kỳ vọng |
|---|---|---|
| WF-01 | Creator tạo nháp và gửi PO thuộc AP-VN. | Được phép; lưu đúng người tạo và phiên bản. |
| WF-02 | Creator thử tự approve PO của mình trên giao diện. | Bị chặn theo SoD; không chuyển Approved. |
| WF-03 | Creator gọi API approve trực tiếp hoặc đổi ID người dùng. | Server từ chối; audit ghi danh tính và hành động bị chặn. |
| WF-04 | Approver duyệt PO được phân công, đúng pháp nhân và hạn mức. | Được phép; ghi người duyệt, thời điểm và phiên bản. |
| WF-05 | Approver thử duyệt PO thuộc pháp nhân khác. | Bị từ chối dù có cùng chức danh. |
| WF-06 | Approver thử duyệt giao dịch vượt hạn mức hoặc sai loại. | Bị từ chối/chuyển tuyến theo policy; không tự mở rộng quyền. |
| WF-07 | Approver là người tạo hoặc người sửa cuối trường trọng yếu. | Chặn theo ma trận SoD. |
| WF-08 | Delegate duyệt PO 40 triệu AP-VN trong thời hạn D-014, không có xung đột. | Được phép nếu mọi điều kiện ủy quyền hợp lệ; log thể hiện cả delegate và delegator. |
| WF-09 | Delegate duyệt PO 60 triệu AP-VN. | Bị từ chối do vượt hạn mức 50 triệu. |
| WF-10 | Delegate duyệt PO 40 triệu thuộc AP-SG. | Bị từ chối do sai phạm vi pháp nhân. |
| WF-11 | Delegate duyệt trước ngày bắt đầu hoặc sau ngày kết thúc. | Bị từ chối theo thời điểm hiệu lực và múi giờ đã định nghĩa. |
| WF-12 | Delegate tạo/sửa rồi duyệt chính PO đó. | Bị chặn theo SoD, không dùng ủy quyền để tự duyệt. |
| WF-13 | Delegate cố tạo ủy quyền tiếp. | Bị chặn nếu policy không cho tái ủy quyền. |
| WF-14 | Service account gửi thông báo sau khi có sự kiện hợp lệ. | Được phép trong scope; không thay đổi quyết định nghiệp vụ. |
| WF-15 | Service account gọi approve/reject hoặc sửa giá trị PO. | Bị từ chối; không có decision record mang danh tính người duyệt. |
| WF-16 | Service account thay ID giao dịch sang pháp nhân khác hoặc đọc trường nhạy cảm ngoài scope. | Bị từ chối; không trả dữ liệu không được phép. |
| WF-17 | Gửi lại cùng sự kiện automation nhiều lần. | Không tạo thông báo/giao dịch nghiệp vụ trùng ngoài quy tắc; có idempotency/audit. |
| WF-18 | Thu hồi token/ủy quyền rồi thử lại. | Hành động bị từ chối theo trạng thái mới; không dùng cache quyền cũ. |
| WF-19 | PO đã được duyệt bị sửa số tiền/pháp nhân. | Quyết định cũ mất hiệu lực theo policy; yêu cầu định tuyến và duyệt lại. |
| WF-20 | Workflow không tìm thấy người duyệt hợp lệ. | Giữ chờ hoặc chặn có lý do; không tự gán creator/admin/service account. |

Các test case trên là bộ khung; dự án cần bổ sung loại giao dịch, pháp nhân, hạn mức và yêu cầu SoD thực tế. Nếu doanh nghiệp không cho phép một loại ủy quyền hoặc không có service account thực thi nghiệp vụ, ghi N/A với căn cứ thay vì bỏ qua âm thầm.

## 11. Ví dụ xuyên suốt: kiểm tra PO và quyền ủy quyền

**Dữ kiện giả định:**

- Pháp nhân: **AP-VN**.
- PO-2407 do **usr-requester-01** tạo, giá trị **40.000.000 VND**, trạng thái Submitted.
- **usr-approver-01** là người duyệt chính trong hạn mức và phạm vi AP-VN.
- Delegation **D-014** cho **usr-delegate-01** thay approver-01, chỉ áp dụng PO AP-VN đến **50.000.000 VND**, từ **01/07/2026 đến hết 15/07/2026** theo múi giờ doanh nghiệp.
- **svc-workflow-notify** chỉ có quyền gửi thông báo và ghi trạng thái gửi.

### 11.1. Luồng hợp lệ

1. Requester tạo PO-2407 và gửi duyệt. Hệ thống ghi người tạo, pháp nhân, giá trị, loại giao dịch và phiên bản.
2. Workflow xác định approver-01 là người duyệt chính. Khi người này vắng mặt, hệ thống kiểm tra D-014.
3. Delegate đăng nhập bằng danh tính cá nhân của mình, mở PO-2407 và duyệt trong thời hạn.
4. Hệ thống xác minh scope AP-VN, loại PO, giá trị 40 triệu, ngày hiệu lực và SoD.
5. Quyết định được lưu với delegate là người thực hiện và approver-01 là người ủy quyền.
6. Sau khi workflow đủ điều kiện, service account gửi thông báo; log tách riêng sự kiện approve và sự kiện gửi thông báo.

### 11.2. Các nhánh phải bị chặn

- Requester thử duyệt PO-2407: **DENY** vì self-approval.
- Delegate thử duyệt PO 60 triệu: **DENY** vì vượt hạn mức D-014.
- Delegate thử duyệt PO của AP-SG: **DENY** vì ngoài phạm vi.
- Delegate thử duyệt ngày 16/07: **DENY** vì hết hiệu lực.
- Service account thử đổi trạng thái PO sang Approved: **DENY** vì không có quyền quyết định nghiệp vụ.
- Service account gửi lại cùng thông điệp: hệ thống xử lý theo idempotency, không tạo tác động trùng.

### 11.3. Bằng chứng cần lưu

| Mã bằng chứng | Nội dung |
|---|---|
| E-01 | Ma trận role/permission và SoD phiên bản được duyệt. |
| E-02 | Bản ghi D-014 có delegator, delegate, scope, limit và validity. |
| E-03 | PO-2407 và snapshot dữ liệu tại thời điểm gửi duyệt. |
| E-04 | Log approve của delegate, liên kết tới delegator và D-014. |
| E-05 | Kết quả WF-02/WF-03 chứng minh creator không thể tự duyệt. |
| E-06 | Kết quả WF-09/WF-10/WF-11 chứng minh giới hạn ủy quyền. |
| E-07 | Log service account gửi thông báo và kết quả các hành động bị từ chối. |
| E-08 | Audit thay đổi trạng thái, phiên bản, thời điểm và correlation ID. |

Không đưa mật khẩu, token, secret hoặc dữ liệu cá nhân không cần thiết vào gói bằng chứng. Nếu ảnh/log chứa thông tin nhạy cảm, che trường không cần cho việc xác minh nhưng giữ ID, hành động, phạm vi và thời điểm cần thiết.

## 12. Tiêu chí nghiệm thu và dấu hiệu quyền vượt phạm vi

### 12.1. Tiêu chí chấp nhận

- Mỗi hành động nhạy cảm gắn với danh tính đã xác thực và policy hiện hành.
- Người tạo không thể tự duyệt giao dịch thuộc diện SoD.
- Người duyệt chỉ thực hiện trong đúng pháp nhân, loại giao dịch, hạn mức và trạng thái.
- Người được ủy quyền bị giới hạn theo phạm vi, thời hạn và quyền gốc; quyết định truy vết được cả hai danh tính.
- Tài khoản tự động hóa chỉ thực hiện tác vụ được cấp; không thể giả danh người dùng, tự phê duyệt hoặc sửa dữ liệu ngoài scope.
- Quyền được kiểm tra phía server/API; thử nghiệm ngoài phạm vi bị từ chối dù gọi trực tiếp.
- Thay đổi giá trị, pháp nhân, người tạo hoặc trạng thái quan trọng kích hoạt kiểm tra lại/duyệt lại theo policy.
- Thu hồi quyền, token hoặc ủy quyền có hiệu lực đúng thời điểm; không tiếp tục dùng quyền cache cũ ngoài chính sách.
- Audit đủ thông tin để tái dựng ai làm gì, thay mặt ai, trên đối tượng/phiên bản nào và kết quả ra sao.

### 12.2. Dấu hiệu cảnh báo

- Một tài khoản workflow admin vừa thay rule vừa duyệt giao dịch sản xuất.
- Service account có quyền wildcard, quyền quản trị hoặc truy cập toàn bộ pháp nhân mà không có căn cứ.
- Log chỉ ghi system hoặc workflow mà không xác định được principal, client và hành động.
- Quyết định qua ủy quyền chỉ ghi người ủy quyền, không ghi người thực hiện hoặc Delegation ID.
- Người tạo có thể thay approver hoặc giá trị sau khi submit mà không tạo vòng duyệt mới.
- API từ chối trên UI nhưng vẫn cho phép ghi trực tiếp.
- Tài khoản kỹ thuật có thể đăng nhập tương tác hoặc dùng chung secret với người dùng.
- Không có owner, ngày rà soát hoặc cơ chế thu hồi tài khoản tự động hóa.

Một phát hiện như trên cần được ghi thành defect/risk với mức độ, bước tái hiện, đối tượng ảnh hưởng, log, owner và hạn khắc phục. Nếu ảnh hưởng SoD, dữ liệu tài chính hoặc khả năng giả mạo phê duyệt, phải xem là lỗi chặn cho tới khi được đánh giá và xử lý theo governance.

## 13. Tổ chức kiểm thử trong dự án ERP

### 13.1. SIT

SIT kiểm tra tích hợp giữa workflow, ERP, IAM/SSO, hệ thống nhân sự, dịch vụ thông báo và các API liên quan. Cần xác minh:

- Danh tính và vai trò được đồng bộ đúng, kể cả chuyển đơn vị/nghỉ việc.
- Delegation được đọc đúng ngày hiệu lực và phạm vi.
- Service principal gọi đúng endpoint và không dùng credential của nhân viên.
- Sự kiện workflow không bị xử lý trùng hoặc sai thứ tự.
- Quyết định được lưu và truyền về ERP đúng phiên bản chứng từ.

### 13.2. UAT

UAT cần có người tạo, người duyệt, người được ủy quyền và chủ quy trình đại diện thực hiện các kịch bản thật theo vai trò. Chủ nghiệp vụ phải xác nhận hành vi cho phép/từ chối phù hợp quy chế. Đội kỹ thuật không ký thay kết quả nghiệp vụ.

### 13.3. Điều kiện trước go-live

- Role matrix, SoD matrix và delegation policy được duyệt.
- Tài khoản tự động hóa có owner, scope, secret, log và quy trình thu hồi.
- Tất cả test case trọng yếu đạt; lỗi quyền vượt phạm vi đã đóng.
- Tài khoản production được cấp theo danh sách đã xác nhận; không sao chép quyền test/admin.
- Runbook khóa tài khoản, thu hồi token, hủy ủy quyền và xử lý sự cố đã sẵn sàng.
- Có giám sát giao dịch tự duyệt, phê duyệt bất thường, lỗi API và hành động từ service account.

Sau go-live, rà soát định kỳ tài khoản đặc quyền, ủy quyền còn hiệu lực, service account không còn owner và các quyền chưa được sử dụng hoặc vượt nhu cầu.

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra quyền trên màn hình. | API/direct call có thể vượt kiểm soát. | Test authorization tại server và endpoint. |
| Coi chức danh là thẩm quyền đầy đủ. | Người duyệt vượt pháp nhân, loại hoặc hạn mức. | Kết hợp role với thuộc tính tổ chức/giao dịch. |
| Người được ủy quyền có toàn bộ quyền của quản lý. | Phạm vi và hạn mức bị mở rộng. | Giới hạn theo scope, thời hạn, limit và SoD. |
| Không kiểm tra người tạo/người sửa. | Tự duyệt hoặc tạo xung đột lợi ích. | Test maker-checker theo danh tính thực. |
| Dùng service account chung cho nhiều tích hợp. | Khó truy vết và quyền tích lũy quá mức. | Tách principal theo nhiệm vụ và owner. |
| Service account ghi decision như người dùng. | Mất tính toàn vẹn của audit và thẩm quyền. | Tách decision identity với execution identity. |
| Không thu hồi quyền hết hạn. | Delegate/token cũ vẫn hoạt động. | Kiểm tra hiệu lực tại thời điểm hành động và chạy test thu hồi. |
| Không kiểm thử retry/idempotency. | Tạo thông báo hoặc giao dịch lặp. | Dùng khóa chống lặp và đối soát kết quả. |
| Không lưu Delegation ID và người thực hiện. | Không giải thích được ai đã duyệt thay ai. | Audit hai danh tính và căn cứ ủy quyền. |

## 15. Checklist kiểm chứng workflow trước nghiệm thu

### Danh tính và vai trò

- [ ] Danh tính người dùng và tài khoản kỹ thuật được tách biệt, có owner và trạng thái hiệu lực.
- [ ] Role matrix nêu rõ quyền xem, tạo, sửa, gửi, duyệt, từ chối, ủy quyền, phát hành và quản trị.
- [ ] Phạm vi pháp nhân, đơn vị, loại giao dịch, giá trị và trạng thái được kiểm tra.

### Người tạo và người duyệt

- [ ] Creator không tự duyệt giao dịch bị ràng buộc SoD.
- [ ] Editor/người sửa trường trọng yếu được xét trong xung đột.
- [ ] Approver chỉ duyệt giao dịch được phân công, đúng hạn mức và phạm vi.
- [ ] Thay đổi sau khi gửi/duyệt kích hoạt đánh giá lại và duyệt lại khi cần.

### Người được ủy quyền

- [ ] Có Delegation ID, delegator, delegate, scope, limit và thời hạn.
- [ ] Test trước/sau thời hạn, sai pháp nhân, vượt hạn mức và giao dịch do delegate tạo/sửa.
- [ ] Không tái ủy quyền trái policy; thu hồi có hiệu lực đúng thời điểm.
- [ ] Audit phân biệt người thực hiện với người ủy quyền.

### Tài khoản tự động hóa

- [ ] Mỗi service account có mục đích, owner, endpoint, scope và secret riêng.
- [ ] Không có quyền phê duyệt con người, sửa quyền hoặc đọc dữ liệu ngoài nhiệm vụ.
- [ ] Không đăng nhập tương tác hoặc dùng chung credential không được kiểm soát.
- [ ] Có log, correlation ID, idempotency và quy trình xoay vòng/thu hồi.

### Kiểm thử và bằng chứng

- [ ] Có test dương tính và âm tính trên UI lẫn API.
- [ ] Có kiểm tra nhiều pháp nhân, loại giao dịch, hạn mức, trạng thái và thời điểm.
- [ ] Có bằng chứng audit cho quyết định của người dùng và tác vụ máy.
- [ ] Có kết quả SIT/UAT, defect log, retest và sign-off của owner.
- [ ] Các quyền production và runbook vận hành đã được rà soát trước go-live.

**Kết quả cần đạt:** workflow chỉ cho phép đúng người hoặc đúng tài khoản kỹ thuật thực hiện đúng hành động trong đúng phạm vi và trạng thái. Người tạo không thể tự duyệt; người duyệt không thể vượt thẩm quyền; người được ủy quyền không thể mở rộng quyền gốc; tài khoản tự động hóa không thể giả danh quyết định con người. Mọi hành động quan trọng đều có thể truy vết bằng danh tính, phiên bản giao dịch, policy và bằng chứng kiểm thử.
