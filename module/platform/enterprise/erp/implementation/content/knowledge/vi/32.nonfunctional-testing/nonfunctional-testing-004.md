# Kiểm thử quyền, lưu vết và các cấu hình bảo vệ được phê duyệt

## 1. Mục tiêu kiểm thử bảo mật phi chức năng trong ERP

ERP lưu trữ và xử lý dữ liệu tài chính, khách hàng, nhà cung cấp, nhân sự, tồn kho, hợp đồng và cấu hình vận hành. Một chức năng có thể chạy đúng về nghiệp vụ nhưng vẫn không an toàn nếu người dùng xem được dữ liệu ngoài phạm vi, tự duyệt giao dịch do mình tạo, tài khoản tích hợp có quyền quá rộng hoặc thao tác nhạy cảm không được ghi nhận đầy đủ.

Kiểm thử quyền, lưu vết và cấu hình bảo vệ xác nhận rằng các kiểm soát bảo mật đã được thiết kế và phê duyệt thực sự có hiệu lực trong môi trường ERP. Kiểm thử không chỉ chứng minh người dùng hợp lệ làm được công việc; nó còn phải chứng minh người dùng không đủ quyền bị chặn, thay đổi đặc quyền được kiểm soát, audit trail đủ để truy vết và cấu hình triển khai khớp baseline đã duyệt.

Trong dịch vụ **ERP_IMPLEMENTATION**, đây là phần kiểm thử phi chức năng cần gắn với thiết kế phân quyền, phân tách nhiệm vụ, tích hợp, audit log, môi trường và chuyển đổi vận hành. Mỗi kiểm soát phải có yêu cầu, chủ sở hữu, cấu hình chuẩn, kịch bản kiểm thử, bằng chứng và tiêu chí nghiệm thu. Không tự đặt giá trị bảo mật chỉ vì thấy một tham số có thể chỉnh được; mọi ngưỡng và cấu hình phải dựa trên baseline đã được chủ hệ thống, an ninh và nghiệp vụ phê duyệt.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt kiểm thử chức năng với kiểm thử bảo mật phi chức năng.
2. Xác định phạm vi kiểm thử IAM, RBAC/ABAC, SoD, MFA và quyền đặc quyền.
3. Kiểm tra quyền theo vai trò, pháp nhân, tổ chức và dữ liệu.
4. Xác nhận audit trail ghi nhận đúng actor, action, object, time và outcome.
5. Kiểm tra các cấu hình bảo vệ so với baseline được phê duyệt.
6. Thiết kế negative test và kiểm thử hiệu lực của kiểm soát.
7. Thu thập bằng chứng, phân loại phát hiện và xác nhận khắc phục.
8. Đưa ra kết luận Pass/Fail và Go/No-Go theo mức rủi ro.

## 2. Phạm vi và nguyên tắc kiểm thử

### 2.1. Phạm vi kiểm soát

| Miền kiểm soát | Nội dung kiểm thử |
| --- | --- |
| Identity and Access Management (IAM) | Tạo, khóa, thu hồi và quản lý định danh |
| Authentication | Password policy, MFA, SSO và session |
| Authorization | Role, privilege, company/plant/warehouse scope |
| Segregation of Duties (SoD) | Xung đột giữa tạo, sửa, duyệt và thanh toán |
| Privileged Access | Admin, emergency access và service account |
| Audit Trail | Ghi nhận sự kiện, actor, before/after và kết quả |
| Configuration Hardening | Baseline bảo vệ, tham số và thay đổi cấu hình |
| Data Protection | Mã hóa, masking, export và secret management |
| Integration Security | Xác thực hệ thống, quyền API và truy vết giao dịch |
| Operational Control | Monitoring, alert, backup, retention và incident |

Phạm vi cụ thể phải dựa trên kiến trúc, hợp đồng, yêu cầu pháp lý và giải pháp ERP thực tế. Không phải mọi hệ thống đều có cùng cơ chế kỹ thuật; cần kiểm thử kết quả kiểm soát tương đương theo thiết kế được duyệt.

### 2.2. Nguyên tắc

- Kiểm thử theo yêu cầu và baseline có phiên bản.
- Dùng tài khoản, dữ liệu và môi trường được phê duyệt.
- Kiểm tra cả quyền được phép và quyền bị cấm.
- Kiểm tra ở đúng phạm vi pháp nhân, nhà máy, kho và đối tượng dữ liệu.
- Không sử dụng tài khoản production hoặc dữ liệu nhạy cảm thật nếu không có phê duyệt.
- Không thay đổi cấu hình production để thử nghiệm.
- Mọi thay đổi phục vụ test phải có change record và khả năng hoàn nguyên.
- Lưu bằng chứng đủ để người độc lập xác minh.
- Không kết luận đạt chỉ dựa trên cấu hình hiển thị; phải kiểm tra hiệu lực thực tế.

### 2.3. Phân biệt cấu hình với kiểm soát có hiệu lực

Một role có thể được khai báo đúng trong danh mục nhưng người dùng vẫn nhận quyền quá rộng qua role khác, nhóm kế thừa hoặc quyền trực tiếp. Một chính sách MFA có thể bật ở cổng đăng nhập nhưng không áp dụng cho một đường truy cập khác. Một audit option có thể được bật nhưng pipeline chuyển log bị lỗi.

Vì vậy cần kiểm tra cả:

1. **Design/configuration:** cấu hình có khớp baseline đã duyệt không?
2. **Effective behavior:** hành vi thực tế có đúng với cấu hình và yêu cầu không?
3. **Evidence/monitoring:** có bằng chứng và cảnh báo khi kiểm soát không hoạt động không?

## 3. Chuẩn bị baseline bảo mật được phê duyệt

Baseline là tập hợp yêu cầu và cấu hình chuẩn dùng để triển khai, kiểm tra và duy trì hệ thống. Baseline phải có chủ sở hữu, phiên bản, phạm vi, ngày hiệu lực và quy trình phê duyệt.

### 3.1. Nội dung baseline

| Nhóm | Nội dung cần xác định |
| --- | --- |
| Identity | Nguồn định danh, vòng đời tài khoản, quy tắc định danh |
| Authentication | SSO, MFA, password policy và phương thức dự phòng |
| Session | Timeout, re-authentication, concurrent session theo policy |
| Authorization | Role catalog, permission, scope và inheritance |
| SoD | Ma trận xung đột và quy trình xử lý ngoại lệ |
| Privileged access | Admin role, emergency access, vault và approval |
| Audit | Event coverage, retention, access và integrity |
| Encryption | Yêu cầu bảo vệ dữ liệu khi truyền và khi lưu |
| Secrets | Nơi lưu, cấp phát, rotation và thu hồi |
| Network | Zone, endpoint, allowlist và luồng kết nối được duyệt |
| Integration | Service identity, scope, certificate và API policy |
| Backup/recovery | Phạm vi, lịch, bảo vệ bản sao và kiểm thử khôi phục |
| Monitoring | Alert, owner, severity, SLA và escalation |

### 3.2. Baseline record

Mỗi yêu cầu/cấu hình nên có:

- Control ID.
- Tên và mô tả kiểm soát.
- Hệ thống/module/environment áp dụng.
- Giá trị hoặc trạng thái được phê duyệt.
- Căn cứ nghiệp vụ, an ninh hoặc tuân thủ.
- Owner và người phê duyệt.
- Version, ngày hiệu lực và ngày rà soát.
- Phương pháp kiểm tra.
- Bằng chứng mong đợi.
- Quy trình exception/change.

### 3.3. Khi baseline chưa rõ

Nếu yêu cầu chỉ ghi “bật MFA”, cần làm rõ nhóm người dùng, đường truy cập, ngoại lệ và phương thức dự phòng. Nếu ghi “session timeout phù hợp”, cần có giá trị được owner chấp thuận. Tester không tự chọn ngưỡng rồi coi đó là yêu cầu chính thức.

Khi baseline thiếu hoặc mâu thuẫn:

1. Ghi nhận Control ID và điểm chưa rõ.
2. Xác định owner có thẩm quyền quyết định.
3. Yêu cầu xác nhận giá trị, phạm vi và ngoại lệ.
4. Cập nhật baseline theo change control.
5. Chỉ sau đó mới đánh giá Pass/Fail theo tiêu chí đã duyệt.

## 4. Quản lý định danh và vòng đời tài khoản

### 4.1. Tạo tài khoản

Kiểm tra tài khoản mới được tạo dựa trên yêu cầu hợp lệ, có owner, vai trò công việc, pháp nhân và ngày hiệu lực. Không cấp quyền chỉ dựa trên yêu cầu miệng hoặc dùng tài khoản của người khác.

Các điểm kiểm thử:

- Có yêu cầu/ticket hoặc hồ sơ nhân sự/đối tác hợp lệ.
- User ID là duy nhất và gắn đúng cá nhân hoặc service identity.
- Vai trò được cấp theo công việc.
- Phạm vi công ty, nhà máy, kho và dữ liệu đúng.
- Người phê duyệt độc lập với người thực hiện cấp quyền khi policy yêu cầu.
- Tài khoản chỉ có hiệu lực theo ngày được duyệt.

### 4.2. Thay đổi vai trò

Khi nhân viên chuyển phòng ban hoặc thay đổi nhiệm vụ, quyền cũ phải được rà soát và thu hồi nếu không còn cần thiết. Kiểm thử cả quyền mới được cấp lẫn quyền cũ bị loại bỏ.

### 4.3. Khóa và thu hồi

Kiểm tra tài khoản khi nghỉ việc, kết thúc hợp đồng, nhà cung cấp ngừng dịch vụ hoặc phát hiện rủi ro:

- Tài khoản bị khóa/thu hồi đúng SLA.
- Phiên đang hoạt động được xử lý theo policy.
- Token, certificate hoặc credential liên quan được thu hồi/rotation.
- Quyền sở hữu công việc và chứng từ được chuyển cho người thay thế.
- Tài khoản dùng chung hoặc tài khoản tạm thời được rà soát.
- Audit log ghi actor, thời điểm và kết quả thu hồi.

### 4.4. Tài khoản không hoạt động

Baseline cần quy định cách phát hiện và xử lý tài khoản không hoạt động. Test xác nhận báo cáo tài khoản stale, thông báo owner, khóa hoặc rà soát theo policy. Không tự chọn số ngày inactivity nếu chưa được duyệt.

## 5. Kiểm thử xác thực, MFA và phiên đăng nhập

### 5.1. Authentication

Kiểm thử:

- Người dùng hợp lệ đăng nhập được qua phương thức đã phê duyệt.
- Tài khoản bị khóa hoặc thu hồi không thể xác thực.
- SSO chỉ chấp nhận danh tính và audience/ứng dụng đúng.
- MFA được yêu cầu cho nhóm và đường truy cập thuộc phạm vi.
- Phương thức dự phòng tuân theo policy và có audit.
- Thất bại xác thực được ghi log và cảnh báo theo ngưỡng.

### 5.2. Password policy

Nếu ERP hoặc identity provider quản lý mật khẩu, kiểm tra các yêu cầu đã duyệt như độ dài, kiểm tra mật khẩu bị lộ, lịch sử mật khẩu, giới hạn thử sai và quy trình reset. Với SSO, một số chính sách nằm ở identity provider; cần xác định hệ thống có thẩm quyền và bằng chứng tương ứng.

Không đưa mật khẩu thật vào test evidence. Dùng tài khoản thử được quản lý và quy trình reset được phê duyệt.

### 5.3. Session management

Kiểm tra:

- Session timeout/idle timeout theo baseline.
- Re-authentication cho hành động nhạy cảm nếu được yêu cầu.
- Đăng xuất làm mất hiệu lực session theo thiết kế.
- Phiên hết hạn không thể tiếp tục thao tác.
- Thay đổi quyền hoặc khóa tài khoản có hiệu lực theo SLA.
- Session không bị chia sẻ qua thiết bị/người dùng trái policy.

### 5.4. Kết quả mong đợi

Một test Pass phải chứng minh đúng cả trường hợp được phép và bị từ chối. Ví dụ, người dùng đã bị khóa không thể tiếp tục gọi API bằng session cũ nếu baseline yêu cầu thu hồi ngay hoặc trong một khoảng thời gian xác định.

## 6. Kiểm thử phân quyền RBAC và ABAC

RBAC cấp quyền thông qua role; ABAC quyết định quyền dựa trên thuộc tính của người dùng, đối tượng, hành động và ngữ cảnh. ERP có thể kết hợp cả hai.

### 6.1. Role-based access control

Kiểm tra:

- Role có đúng permission theo thiết kế.
- Người dùng chỉ nhận role được phê duyệt.
- Role kế thừa không làm phát sinh quyền ngoài dự kiến.
- Không có quyền trực tiếp hoặc role ẩn vượt baseline.
- Role hết hiệu lực được thu hồi.
- Thay đổi role được ghi audit.

### 6.2. Attribute-based scope

Các thuộc tính có thể gồm:

- Company code/legal entity.
- Plant/warehouse.
- Business unit/cost center.
- Document owner hoặc assigned team.
- Data classification.
- Transaction amount hoặc approval threshold.

Kiểm thử cùng một thao tác trên các giá trị thuộc tính khác nhau để xác nhận policy. Ví dụ nhân viên kho VN01 có thể xem phiếu nhập thuộc kho được cấp nhưng không thể xem dữ liệu kho VN02 nếu không có quyền liên pháp nhân.

### 6.3. Ma trận quyền

| Vai trò | Xem | Tạo | Sửa | Duyệt | Ghi sổ |
| --- | :---: | :---: | :---: | :---: | :---: |
| Buyer | PO trong phạm vi | PO | PO nháp | Theo hạn mức riêng nếu được duyệt | Không |
| Warehouse Receiver | Phiếu nhận thuộc kho | GR | GR nháp theo policy | Không | Theo quyền được duyệt |
| AP Accountant | Hóa đơn AP | Invoice | Invoice chưa post | Không tự duyệt payment | Theo policy |
| Payment Approver | Lệnh trong phạm vi | Không | Không | Payment theo hạn mức | Không |
| GL Accountant | Journal/GL | Journal nháp | Journal nháp | Theo phân quyền | Theo policy |
| Auditor | Chỉ đọc bằng chứng | Không | Không | Không | Không |

Đây là ma trận minh họa. Quyền thực tế phải được lấy từ thiết kế được duyệt, không sao chép bảng này thành cấu hình production.

### 6.4. Negative test

Với mỗi role, chọn ít nhất một hành động ngoài phạm vi và xác nhận hệ thống từ chối ở cả giao diện và API nếu API nằm trong phạm vi. Không coi việc ẩn nút trên màn hình là kiểm soát đủ mạnh nếu request vẫn có thể được thực hiện qua một đường gọi khác.

## 7. Segregation of Duties (SoD)

SoD ngăn một người có khả năng thực hiện các bước xung đột trong cùng một quy trình mà không có kiểm soát độc lập.

### 7.1. Xung đột thường gặp

| Quy trình | Xung đột ví dụ | Kiểm soát |
| --- | --- | --- |
| Procure-to-Pay | Tạo vendor và duyệt thay đổi bank details | Phân quyền maker/checker |
| Procure-to-Pay | Tạo PO và tự duyệt PO vượt hạn mức | Approval độc lập |
| Accounts Payable | Nhập invoice và tự duyệt payment | Tách AP entry và payment approval |
| Treasury | Tạo payment file và tự phát hành ngân hàng | Tách maker/checker |
| Inventory | Tạo điều chỉnh và tự duyệt điều chỉnh | Người duyệt độc lập |
| General Ledger | Tạo journal và tự duyệt/post journal trọng yếu | Workflow và quyền riêng |
| Access Admin | Cấp quyền đặc quyền và tự phê duyệt | Approval ngoài nhóm quản trị |

### 7.2. Kiểm thử SoD

1. Chọn cặp quyền xung đột trong SoD matrix được duyệt.
2. Xác định user/role đang có.
3. Thử cấp quyền thứ hai hoặc thực hiện bước xung đột.
4. Xác nhận hệ thống chặn, cảnh báo hoặc yêu cầu mitigation theo policy.
5. Kiểm tra ngoại lệ có owner, lý do, thời hạn và approver.
6. Kiểm tra audit trail và báo cáo SoD.

### 7.3. Mitigating control

Nếu doanh nghiệp chấp nhận ngoại lệ SoD, cần kiểm soát bù như rà soát độc lập sau giao dịch, hạn mức thấp, phê duyệt bổ sung hoặc giám sát liên tục. Ngoại lệ phải có thời hạn và được rà soát; không cấp quyền xung đột vô thời hạn chỉ vì thuận tiện vận hành.

## 8. Kiểm thử quyền đặc quyền và tài khoản kỹ thuật

### 8.1. Privileged access

Kiểm tra:

- Admin role chỉ cấp cho người có nhiệm vụ.
- Quyền đặc quyền được phê duyệt và có thời hạn khi phù hợp.
- MFA và xác thực tăng cường áp dụng theo baseline.
- Phiên đặc quyền có thể truy vết.
- Thao tác quản trị được ghi audit.
- Quyền được rà soát và thu hồi sau nhiệm vụ.
- Tài khoản khẩn cấp có quy trình break-glass.

### 8.2. Break-glass

Kiểm thử quy trình khẩn cấp:

- Có điều kiện kích hoạt và người có thẩm quyền.
- Ghi lý do, incident/ticket và thời gian.
- Quyền chỉ mở trong phạm vi/thời hạn được duyệt.
- Có cảnh báo khi kích hoạt và khi sử dụng.
- Mọi thao tác trong phiên được ghi audit.
- Có rà soát độc lập sau sử dụng.
- Tài khoản/quyền được khóa hoặc thu hồi sau khi kết thúc.

Không sử dụng break-glass để thay thế quy trình cấp quyền thường ngày.

### 8.3. Service account

Service account cần định danh riêng theo ứng dụng hoặc interface, quyền tối thiểu, owner, mục đích, lịch rotation và quy trình thu hồi. Không dùng một tài khoản quản trị chung cho nhiều integration.

Kiểm thử:

- Chỉ gọi được API/đối tượng nằm trong scope.
- Không đăng nhập tương tác nếu policy cấm.
- Credential không nằm trong source code, file log hoặc test script.
- Có thể rotation/disable mà không làm mất khả năng truy vết.
- Event ghi rõ service identity và correlation ID.

## 9. Kiểm thử audit trail và lưu vết

Audit trail phải chứng minh được thao tác đã xảy ra, ai thực hiện và kết quả cuối. Đây là bằng chứng kiểm soát, không chỉ là log debug.

### 9.1. Trường dữ liệu cần có

| Trường | Ý nghĩa |
| --- | --- |
| Event ID | Định danh duy nhất |
| Event time/recorded time | Thời điểm hành động và thời điểm log được ghi |
| Actor/initiator | Người dùng, service account hoặc hệ thống khởi tạo |
| Action | Create, update, approve, post, delete, export, grant/revoke |
| Object | Đối tượng nghiệp vụ, ID và business key |
| Before/after | Trường thay đổi theo chính sách masking |
| Outcome | Success, denied, rejected, failed, partial |
| Context | Company, plant, warehouse, module và channel |
| Correlation | Request, session, workflow, batch và message ID |
| Approval | Approver, workflow ID và lý do |

### 9.2. Sự kiện cần kiểm thử

- Đăng nhập thành công/thất bại và MFA.
- Tạo, sửa, khóa và thu hồi user.
- Cấp, sửa, thu hồi role/permission.
- Thay đổi vendor/customer bank details.
- Tạo, duyệt, ghi sổ, đảo và hủy chứng từ.
- Export dữ liệu hoặc báo cáo nhạy cảm.
- Thay đổi cấu hình, workflow, approval matrix và audit policy.
- Sử dụng privileged/break-glass account.
- Tạo/sửa dữ liệu qua API, batch và migration.

### 9.3. Kiểm tra tính đầy đủ

Với mỗi test, thực hiện thao tác đã định nghĩa rồi tìm event tương ứng theo actor, object ID, event ID và correlation ID. Xác nhận event được ghi đúng một lần theo cơ chế đã thiết kế, có outcome chính xác và có thể truy vấn bởi vai trò được phép.

Không chấp nhận event chung chung như “record updated” nếu yêu cầu cần biết field nào thay đổi. Với dữ liệu nhạy cảm, xác nhận masking và quyền xem trước/sau đúng baseline.

### 9.4. Kiểm tra tính toàn vẹn

- Người dùng nghiệp vụ không thể sửa/xóa audit event.
- Quản trị ứng dụng không có quyền xóa bằng chứng ngoài quy trình.
- Quyền truy cập/export log được audit.
- Log được chuyển tới kho lưu trữ tập trung hoặc miền kiểm soát độc lập theo thiết kế.
- Cơ chế append-only/WORM/hash/checkpoint được kiểm tra nếu nằm trong baseline.
- Pipeline lỗi có cảnh báo và cơ chế lưu đệm/khôi phục.
- Timestamp và timezone đủ để tái dựng trình tự.

## 10. Kiểm thử cấu hình bảo vệ

Kiểm thử cấu hình xác nhận hệ thống thực tế khớp với security baseline. Giá trị cụ thể phải lấy từ baseline của dự án.

### 10.1. Nhóm cấu hình

| Nhóm | Nội dung cần đối chiếu | Hành vi cần kiểm tra |
| --- | --- | --- |
| Authentication | SSO, MFA, password policy | Đúng nhóm và đường truy cập |
| Session | Timeout, re-authentication | Session hết hạn đúng policy |
| Authorization | Role, scope, privilege | Không truy cập vượt phạm vi |
| Audit | Event coverage, retention, access | Event đầy đủ và được bảo vệ |
| Encryption in transit | TLS/protocol/certificate theo baseline | Kết nối dùng cấu hình được duyệt |
| Encryption at rest | Database/storage/backup encryption | Dữ liệu được bảo vệ theo policy |
| Secrets | Vault, rotation, access | Không lộ secret và thu hồi được |
| Network | Zone, allowlist, endpoint | Chỉ luồng kết nối được duyệt hoạt động |
| API | Authentication, scope, rate/control | Request ngoài quyền bị chặn |
| Backup | Encryption, access, restore control | Bản sao có thể khôi phục theo yêu cầu |
| Monitoring | Alert, threshold, destination | Sự kiện trọng yếu tới đúng owner |

### 10.2. Configuration drift

Sau khi baseline được duyệt, cấu hình có thể lệch do thay đổi khẩn cấp, triển khai phiên bản mới hoặc thao tác quản trị. Cần so sánh cấu hình hiện tại với baseline:

- Control ID và tham số liên quan.
- Giá trị mong đợi và giá trị thực tế.
- Environment/module áp dụng.
- Thời điểm phát hiện.
- Change ticket/approval nếu có.
- Owner đánh giá và quyết định khắc phục.

Không tự sửa cấu hình khi chưa xác định nguyên nhân và tác động. Nếu cần thay đổi baseline, phải đi qua change control và kiểm thử lại.

### 10.3. Bảo vệ bí mật

Kiểm tra token, password, private key, certificate private material và connection string không xuất hiện trong log, source control, file cấu hình không được bảo vệ hoặc ảnh chụp bằng chứng. Chỉ ghi secret reference hoặc metadata cần thiết. Rotation phải được kiểm thử theo quy trình được duyệt và có kế hoạch rollback.

## 11. Kiểm thử bảo vệ dữ liệu và truyền thông

### 11.1. Dữ liệu khi truyền

Kiểm tra các kết nối thuộc phạm vi dùng giao thức và certificate được phê duyệt, xác minh endpoint đúng và xử lý lỗi certificate theo baseline. Không chấp nhận bỏ qua kiểm tra certificate chỉ để test chạy thành công.

### 11.2. Dữ liệu khi lưu

Kiểm tra database, file export, backup và kho audit áp dụng cơ chế bảo vệ đã duyệt. Bằng chứng có thể là cấu hình nền tảng, báo cáo compliance hoặc kiểm tra được ủy quyền.

### 11.3. Masking và export

- Người dùng chỉ thấy trường cần thiết cho vai trò.
- Export tuân theo row-level/column-level policy.
- Dữ liệu nhạy cảm được mask khi hiển thị hoặc xuất nếu yêu cầu.
- Export hàng loạt có audit và giới hạn.
- Link chia sẻ có quyền và thời hạn phù hợp.
- Dữ liệu test không chứa thông tin thật ngoài phạm vi phê duyệt.

### 11.4. Backup và phục hồi

Kiểm thử quyền truy cập backup, mã hóa, retention và khả năng restore trong môi trường được phép. Một backup thành công nhưng không thể restore không chứng minh khả năng phục hồi. Kết quả restore cần đối chiếu tính toàn vẹn và quyền truy cập sau phục hồi.

## 12. Kiểm thử bảo mật tích hợp

ERP thường trao đổi dữ liệu với ngân hàng, WMS, CRM, HR, e-invoice, identity provider và data platform. Mỗi kết nối là một ranh giới tin cậy cần kiểm soát.

### 12.1. Các điểm kiểm tra

- Mỗi integration có service identity riêng.
- Authentication/certificate đúng baseline.
- API scope chỉ cho phép thao tác cần thiết.
- Endpoint và network route thuộc danh sách được duyệt.
- Không chấp nhận credential hoặc certificate không hợp lệ.
- Payload được validate và log theo chính sách.
- Correlation ID truy vết được từ nguồn đến ERP.
- Retry không tạo giao dịch nghiệp vụ trùng.
- Secret không xuất hiện trong error message.
- Thu hồi identity làm kết nối bị từ chối theo SLA.

### 12.2. Kiểm tra negative path

Trong môi trường test được phê duyệt, xác nhận request thiếu xác thực, sai scope hoặc dùng identity đã thu hồi bị từ chối. Ghi lại status/result, event và alert. Không kiểm thử bằng cách dò quét hoặc gây tải lên hệ thống ngoài phạm vi được cấp phép.

### 12.3. Audit liên hệ thống

Một giao dịch cần có source event ID, integration identity, correlation ID, target object ID và outcome. Nếu ERP ghi nhận một chứng từ do service account tạo, audit phải thể hiện nguồn hệ thống và người khởi tạo nếu có; không gán nhầm cho một cá nhân.

## 13. Phương pháp xây dựng test case

### 13.1. Liên kết yêu cầu – kiểm soát – test

Mỗi test case nên truy ngược được tới:

1. Security requirement hoặc policy.
2. Control ID và baseline version.
3. Role/identity và scope.
4. Hành động/đối tượng được kiểm thử.
5. Expected behavior.
6. Evidence và defect nếu có.
7. Owner chấp nhận kết quả.

### 13.2. Cấu trúc test case

| Trường | Nội dung |
| --- | --- |
| Test ID | Mã duy nhất |
| Control ID | Yêu cầu/baseline liên quan |
| Objective | Mục tiêu kiểm thử |
| Environment | Môi trường và version |
| Actor/role | Tài khoản và vai trò |
| Scope | Pháp nhân, kho, đối tượng |
| Preconditions | Điều kiện trước |
| Steps | Hành động |
| Expected | Hành vi mong đợi |
| Actual | Kết quả quan sát |
| Evidence | Log, screenshot, report, event ID |
| Result | Pass/Fail/Blocked |
| Tester/owner | Người chạy và người xác nhận |

### 13.3. Ví dụ acceptance criteria

Chưa đủ rõ: “Phân quyền hoạt động đúng.”

Có thể kiểm chứng: “Người dùng role AP Accountant thuộc pháp nhân VN01 xem và nhập hóa đơn AP trong phạm vi được cấp; không xem dữ liệu VN02, không thay đổi beneficiary bank details và không tự duyệt payment. Mỗi lần thử bị từ chối tạo security/audit event theo baseline; event có actor, action, object/scope, timestamp và outcome.”

## 14. Bộ test case quyền và định danh

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| SEC-IAM-01 | Tạo user theo request được duyệt | User ID duy nhất, đúng role/scope và audit |
| SEC-IAM-02 | Tạo user không có approval | Bị chặn hoặc đưa vào workflow chưa hiệu lực |
| SEC-IAM-03 | Nhân viên chuyển bộ phận | Role cũ được rà soát/thu hồi, role mới theo approval |
| SEC-IAM-04 | Tài khoản nghỉ việc bị thu hồi | Không thể đăng nhập hoặc tiếp tục session theo SLA |
| SEC-IAM-05 | Tài khoản stale | Xuất hiện trong báo cáo rà soát theo baseline |
| SEC-AUTH-01 | Đăng nhập hợp lệ | Thành công và có event |
| SEC-AUTH-02 | Tài khoản bị khóa đăng nhập | Bị từ chối và ghi event |
| SEC-AUTH-03 | Nhóm thuộc diện MFA | MFA được yêu cầu trên các đường truy cập trong scope |
| SEC-AUTH-04 | Session hết hạn | Thao tác tiếp theo bị yêu cầu xác thực lại |
| SEC-AUTH-05 | Đăng xuất | Session/token bị vô hiệu theo policy |
| SEC-RBAC-01 | User có role hợp lệ xem chứng từ | Chỉ thấy đối tượng trong scope |
| SEC-RBAC-02 | User thử sửa đối tượng ngoài quyền | Bị từ chối ở giao diện/API thuộc phạm vi |
| SEC-RBAC-03 | User có nhiều role kế thừa | Effective permission không vượt baseline |
| SEC-ABAC-01 | Truy cập khác company code | Bị chặn theo attribute policy |
| SEC-ABAC-02 | Truy cập khác warehouse | Bị chặn nếu không có scope |
| SEC-SOD-01 | Maker tự duyệt giao dịch | Bị chặn hoặc yêu cầu mitigation được duyệt |
| SEC-SOD-02 | Cấp hai role xung đột | Cảnh báo/chặn theo SoD matrix |
| SEC-IAM-06 | Thu hồi role | Quyền cũ không còn hiệu lực theo SLA |

## 15. Bộ test case audit, cấu hình và tích hợp

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| SEC-AUD-01 | Sửa master data nhạy cảm | Có actor, object, field before/after và outcome |
| SEC-AUD-02 | Thao tác bị từ chối | Có denied event và reason/context theo policy |
| SEC-AUD-03 | Cấp/thu hồi role | Có người cấp, người nhận, scope và approval |
| SEC-AUD-04 | Export báo cáo nhạy cảm | Có event, actor, phạm vi và thời điểm |
| SEC-AUD-05 | Service account tạo chứng từ | Ghi integration identity, source và correlation |
| SEC-AUD-06 | Người dùng thường sửa/xóa log | Bị từ chối và có event |
| SEC-AUD-07 | Pipeline audit gián đoạn | Có alert độc lập và cơ chế buffer/recovery |
| SEC-AUD-08 | Truy vấn audit theo object ID | Tìm được đầy đủ chuỗi sự kiện |
| SEC-PRIV-01 | Kích hoạt break-glass | Có approval/lý do, alert và review sau sử dụng |
| SEC-PRIV-02 | Hết thời hạn quyền tạm thời | Quyền bị thu hồi |
| SEC-CFG-01 | So sánh cấu hình với baseline | Sai lệch được phát hiện và phân loại |
| SEC-CFG-02 | Thay đổi security setting không có change | Bị chặn hoặc phát hiện theo policy |
| SEC-CFG-03 | Kiểm tra secret trong log/evidence | Không có secret rõ |
| SEC-DATA-01 | Export ngoài phạm vi row-level | Bị giới hạn theo policy |
| SEC-DATA-02 | Kiểm tra masking | Trường nhạy cảm được che đúng |
| SEC-INT-01 | API request dùng identity hợp lệ | Chỉ thực hiện operation được cấp |
| SEC-INT-02 | API dùng credential đã thu hồi | Bị từ chối và ghi event |
| SEC-INT-03 | Gửi lại cùng business event | Không tạo hiệu ứng nghiệp vụ trùng |
| SEC-BCP-01 | Restore backup trong môi trường test | Dữ liệu và quyền sau restore được xác minh |

## 16. Kiểm thử theo vai trò và quy trình ERP

### 16.1. Procure-to-Pay

- Buyer tạo PO nhưng không tự duyệt vượt quyền.
- Warehouse Receiver ghi GR trong kho được cấp.
- AP Accountant nhập và đối chiếu invoice nhưng không tự phát hành payment nếu SoD cấm.
- Payment Approver chỉ duyệt trong hạn mức và phạm vi.
- Thay đổi bank details có maker/checker độc lập.
- Audit liên kết PO, GR, invoice, payment và bank reference.

### 16.2. Order-to-Cash

- Sales chỉ xem khách hàng và đơn hàng trong phạm vi.
- Credit limit override cần đúng approval.
- Warehouse ghi xuất hàng theo quyền.
- AR Accountant quản lý hóa đơn/thu tiền theo role.
- Người dùng không tự thay đổi điều khoản tín dụng hoặc xóa dấu vết giao dịch.

### 16.3. Inventory/Manufacturing

- Quyền điều chỉnh tồn tách khỏi quyền duyệt điều chỉnh.
- QC Hold không thể tự chuyển sang Available nếu thiếu approval.
- Thay đổi BOM/routing có version và phê duyệt.
- Điều chỉnh lô/serial có audit trail.

### 16.4. Finance/Period Close

- Journal maker không tự duyệt nếu policy yêu cầu checker.
- Reopen period chỉ do role được phê duyệt thực hiện.
- Thay đổi posting period/account mapping có audit.
- Export báo cáo tài chính được giới hạn.
- Audit trail truy được journal, approver và posting reference.

## 17. Đánh giá kết quả và xử lý phát hiện

### 17.1. Phân loại phát hiện

| Mức | Mô tả | Ví dụ |
| --- | --- | --- |
| Critical | Có thể dẫn tới truy cập trái phép nghiêm trọng, mất bằng chứng hoặc sai lệch tài chính trọng yếu | User thường có quyền admin; audit log bị xóa không kiểm soát |
| High | Kiểm soát quan trọng không hoạt động hoặc có đường vượt quyền | Maker tự duyệt payment; service account có quyền quá rộng |
| Medium | Sai lệch có phạm vi hạn chế, có kiểm soát bù được duyệt | Một nhóm event thiếu metadata không trọng yếu |
| Low | Vấn đề nhỏ không làm mất hiệu lực kiểm soát chính | Mô tả Control ID hoặc nhãn báo cáo chưa rõ |

Severity cần dựa trên tác động, khả năng khai thác trong phạm vi được đánh giá, mức độ phơi nhiễm và kiểm soát bù. Không hạ mức chỉ vì chưa quan sát thấy thiệt hại.

### 17.2. Defect record

Ghi:

- Finding/defect ID.
- Control ID và baseline version.
- Environment/build/config version.
- Actor/role/scope liên quan.
- Steps to reproduce trong môi trường được phép.
- Expected và actual result.
- Evidence và thời điểm.
- Severity, business impact và affected process.
- Owner, due date và remediation plan.
- Retest result và approver đóng.

### 17.3. Khắc phục

Khắc phục có thể là sửa role, thay policy, thu hồi credential, cập nhật cấu hình, bổ sung audit event hoặc sửa quy trình. Mọi thay đổi phải qua change control, có người duyệt, kiểm thử lại và cập nhật baseline nếu cần.

Không chỉnh trực tiếp production ngoài quy trình ứng phó sự cố. Nếu có biện pháp khẩn cấp, phải ghi incident, phê duyệt theo thẩm quyền, thời hạn và review sau thay đổi.

## 18. Bằng chứng và tính tái lập

### 18.1. Bằng chứng cần lưu

- Baseline version và approval record.
- Role/permission export hoặc report effective access.
- Test account/role ID đã được masking phù hợp.
- Screenshot hoặc response đã che dữ liệu nhạy cảm.
- Audit event ID, correlation ID và timestamp.
- Configuration comparison report.
- SoD conflict report và exception approval.
- Test result, defect và retest.
- Change ticket và deployment record.
- Người thực hiện, người xác nhận và ngày test.

### 18.2. Bảo vệ bằng chứng

- Lưu tại kho được phân quyền.
- Không ghi password, token, private key hoặc dữ liệu thật không cần thiết.
- Ghi nguồn, thời điểm, tester và test ID.
- Hạn chế export và chia sẻ.
- Bảo toàn bản gốc khi phục vụ điều tra.
- Có retention và legal hold theo policy.

### 18.3. Tái lập kiểm thử

Để chạy lại cùng test, cần lưu environment, build, configuration baseline, role, dataset, test steps và trạng thái ban đầu. Nếu role hoặc cấu hình đã thay đổi, không so sánh kết quả như thể điều kiện giống nhau.

## 19. Exit criteria và Go/No-Go

### 19.1. Exit criteria

- Các Control ID trọng yếu có test evidence.
- Effective access khớp role matrix và scope.
- Negative test xác nhận thao tác ngoài quyền bị chặn.
- SoD conflict được chặn hoặc có mitigation được duyệt.
- MFA/session và privileged access đạt baseline.
- Audit event đầy đủ, đúng actor/outcome và có thể truy vấn.
- Audit store/pipeline có bảo vệ, monitoring và recovery theo thiết kế.
- Security configuration khớp baseline hoặc exception được phê duyệt.
- Không còn finding Critical/High chưa xử lý hoặc chưa có quyết định rủi ro hợp lệ.
- Retest sau remediation đạt.

### 19.2. Go

Có thể đề xuất Go khi kiểm soát trọng yếu có hiệu lực, không có đường truy cập trái phép đáng kể, audit trail đủ để truy vết, cấu hình bảo vệ khớp baseline và mọi ngoại lệ còn lại có owner cùng phê duyệt.

### 19.3. No-Go

Không đề xuất Go khi:

- Người dùng có thể xem/sửa/duyệt dữ liệu ngoài phạm vi trọng yếu.
- Có xung đột SoD nghiêm trọng chưa được xử lý.
- Tài khoản đặc quyền hoặc service account không được kiểm soát.
- Audit trail trọng yếu thiếu hoặc có thể bị xóa/sửa trái phép.
- Secret hoặc dữ liệu nhạy cảm bị lộ trong log/export.
- Cấu hình bảo vệ lệch baseline mà không có phê duyệt.
- Không thể chứng minh kết quả do thiếu bằng chứng.

### 19.4. Conditional Go

Chỉ dùng khi ngoại lệ không làm mất kiểm soát trọng yếu, có đánh giá tác động, biện pháp bù, owner, thời hạn, monitoring và người có thẩm quyền chấp nhận. Không dùng Conditional Go để bỏ qua phát hiện Critical hoặc vi phạm bắt buộc.

## 20. RACI và trách nhiệm

| Hoạt động | Business/Process Owner | Security/IAM Owner | ERP Admin | Internal Audit | IT Operations |
| --- | :---: | :---: | :---: | :---: | :---: |
| Xác định role nghiệp vụ | A/R | C | R | C | I |
| Phê duyệt SoD matrix | A | R | C | C | I |
| Duy trì IAM/policy | C | A | R | I | R |
| Cấu hình ERP theo baseline | C | A | R | I | C |
| Vận hành audit pipeline | I | C | R | I | A/R |
| Xác nhận audit coverage nghiệp vụ | A/R | C | R | C | I |
| Kiểm thử quyền theo quy trình | A/R | C | R | C | I |
| Điều tra phát hiện bảo mật | C | A | R | C | R |
| Chấp nhận ngoại lệ nghiệp vụ | A/R | C | C | C | I |
| Quyết định Go/No-Go | A | R | C | C | C |

RACI cần điều chỉnh theo tổ chức. Người cấu hình không nên là người duy nhất phê duyệt cấu hình hoặc xác nhận kiểm soát do chính mình triển khai.

## 21. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ kiểm tra role list | Bỏ sót quyền kế thừa và quyền thực tế | Kiểm tra effective access bằng hành vi |
| Chỉ test happy path | Không phát hiện truy cập vượt quyền | Có negative test theo từng role/scope |
| Ẩn nút thay cho kiểm soát API | Request khác vẫn có thể thực hiện | Kiểm tra authorization ở điểm thực thi |
| Không kiểm tra SoD | Một người có thể tạo và tự duyệt | SoD matrix và test xung đột |
| Dùng admin account cho UAT | Không phản ánh quyền người dùng | Tài khoản test theo role |
| Coi MFA bật là đã đạt | Có thể còn đường truy cập không áp dụng | Test theo nhóm, ứng dụng và đường truy cập |
| Chỉ kiểm tra audit option | Pipeline có thể mất event | Kiểm tra từ event tới kho và alert |
| Lưu secret vào log | Lộ credential | Masking, secret reference và scanning |
| Chỉnh baseline trong lúc test | Kết quả không còn đối chiếu được | Version và change control |
| Không kiểm tra quyền xem/export log | Bằng chứng bị lộ | Audit cả log access |
| Không retest sau remediation | Không chứng minh lỗi đã hết | Retest và regression |
| Dùng Conditional Go cho lỗi trọng yếu | Rủi ro không được kiểm soát | No-Go khi kiểm soát bắt buộc thất bại |

## 22. Checklist nghiệm thu kiểm thử quyền, lưu vết và cấu hình bảo vệ

- [ ] Security baseline có owner, version, scope và approval.
- [ ] IAM lifecycle tạo/sửa/khóa/thu hồi được kiểm thử.
- [ ] Authentication, MFA, password và session đạt baseline.
- [ ] Effective RBAC/ABAC được kiểm tra theo role và phạm vi tổ chức.
- [ ] Negative test xác nhận thao tác ngoài quyền bị chặn.
- [ ] SoD conflict và mitigating control được kiểm thử.
- [ ] Privileged, break-glass và service account được kiểm soát.
- [ ] Audit event có actor, action, object, time, outcome và correlation.
- [ ] Audit ghi nhận cả thành công, thất bại và bị từ chối theo yêu cầu.
- [ ] Audit trail có thể truy vấn và được bảo vệ khỏi sửa/xóa trái phép.
- [ ] Quyền xem/export audit log được giới hạn và ghi nhận.
- [ ] Cấu hình thực tế được so sánh với baseline được duyệt.
- [ ] Encryption, secrets, network và API controls được kiểm tra trong phạm vi.
- [ ] Masking và data export tuân theo phân loại dữ liệu.
- [ ] Backup/restore và monitoring có bằng chứng nếu thuộc phạm vi.
- [ ] Defect có severity, owner, due date và remediation evidence.
- [ ] Retest/regression sau sửa lỗi đạt.
- [ ] Không còn finding Critical/High chưa có quyết định xử lý hợp lệ.
- [ ] Business, Security, ERP và Operations ký xác nhận theo trách nhiệm.

**Nguyên tắc cần nhớ:** kiểm thử bảo mật ERP phải chứng minh ba điều: đúng người chỉ làm được đúng việc trong đúng phạm vi; thao tác quan trọng được ghi nhận đầy đủ và có thể truy vết; cấu hình thực tế khớp baseline bảo vệ đã phê duyệt. Cấu hình hiển thị đúng chưa đủ nếu hành vi thực tế vẫn vượt quyền hoặc audit pipeline làm mất bằng chứng. Chỉ nghiệm thu khi có kiểm thử dương/âm, bằng chứng độc lập và người chịu trách nhiệm chấp nhận kết quả.
