# Tài khoản khẩn cấp cùng phê duyệt, thời hạn và lưu vết

## 1. Mục tiêu kiểm soát tài khoản khẩn cấp trong ERP

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (fit–gap) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Sau go-live, ERP trở thành nền tảng xử lý các nghiệp vụ tài chính, mua hàng, bán hàng, kho, sản xuất, nhân sự và báo cáo. Một sự cố quyền truy cập hoặc cấu hình có thể làm gián đoạn giao dịch, đóng sổ, xuất hàng, thanh toán hoặc hoạt động của nhiều pháp nhân.

Tài khoản khẩn cấp (emergency access account) là cơ chế cấp quyền đặc biệt trong thời gian giới hạn để xử lý một sự cố hoặc nhu cầu vận hành nghiêm trọng mà quyền thông thường không đáp ứng kịp. Cơ chế này có thể là:

- **Nâng quyền tạm thời cho tài khoản cá nhân có định danh:** người dùng đăng nhập bằng tài khoản riêng, được gán quyền đặc biệt trong một phiên hoặc khoảng thời gian đã duyệt.
- **Tài khoản break-glass:** tài khoản dự phòng đặc quyền được bảo vệ chặt, chỉ dùng khi cơ chế đăng nhập, IAM hoặc quy trình cấp quyền thông thường không hoạt động.
- **Quyền khẩn cấp qua công cụ quản trị đặc quyền (PAM):** người dùng được cấp quyền Just-in-Time (JIT) qua vault hoặc broker, có thể giới hạn lệnh, thời gian và phiên.

Mục tiêu của kiểm soát là cho phép khôi phục dịch vụ đúng lúc, đồng thời trả lời được: ai đã dùng quyền, vì sao cần dùng, ai phê duyệt, quyền nào được cấp, cấp trên hệ thống/môi trường nào, trong bao lâu, đã thực hiện hành động gì, ai rà soát và bằng chứng nào chứng minh việc sử dụng hợp lệ.

**Nguyên tắc:** quyền khẩn cấp phải có lý do, người chịu trách nhiệm, phạm vi tối thiểu, thời hạn tự hết hiệu lực, giám sát và rà soát sau sử dụng. Tài khoản khẩn cấp không phải đường vòng thường xuyên để né quy trình cấp quyền, kiểm soát nội bộ hoặc phê duyệt giao dịch.

## 2. Phân biệt các loại tài khoản và quyền đặc biệt

### 2.1. Tài khoản người dùng thông thường

Tài khoản thông thường gắn với một cá nhân, có vai trò và quyền được cấp theo công việc. Quyền được phê duyệt theo quy trình IAM, quản lý vòng đời nhân sự và rà soát định kỳ. Người dùng chịu trách nhiệm với hoạt động được ghi dưới danh tính của mình.

### 2.2. Quyền đặc quyền thường trực

Một số nhân sự IT hoặc quản trị hệ thống cần quyền cao để vận hành hàng ngày. Quyền thường trực có rủi ro lớn, do đó phải có:

- Vai trò công việc và lý do nghiệp vụ được phê duyệt.
- Phạm vi hệ thống, môi trường và chức năng rõ ràng.
- Tài khoản quản trị tách khỏi tài khoản dùng email/văn phòng nếu kiến trúc hỗ trợ.
- MFA, PAM, ghi log và rà soát định kỳ.
- Kiểm soát xung đột SoD và quy trình xử lý khi nhân sự đổi vị trí/nghỉ việc.

Quyền đặc quyền thường trực không tự động trở thành quyền khẩn cấp. Nếu công việc có thể lập kế hoạch, nên dùng quy trình cấp quyền chuẩn hoặc JIT có lịch.

### 2.3. Quyền khẩn cấp JIT

JIT cấp quyền khi có yêu cầu được duyệt và chỉ trong khoảng thời gian cần thiết. Khi hết thời hạn, hệ thống tự thu hồi quyền hoặc kết thúc phiên. Đây thường là lựa chọn ưu tiên khi IAM/PAM và các cơ chế phê duyệt vẫn hoạt động.

### 2.4. Tài khoản break-glass

Break-glass được dùng khi đường truy cập bình thường bị hỏng, ví dụ dịch vụ SSO/IAM ngừng hoạt động hoặc tài khoản quản trị chính bị khóa trong lúc xảy ra sự cố nghiêm trọng. Tài khoản này thường có quyền rất cao, nên cần bảo vệ credential trong vault, giới hạn người được phép lấy, kiểm soát hai người và cảnh báo ngay khi sử dụng.

Nếu buộc phải dùng một tài khoản chung do nền tảng không hỗ trợ định danh cá nhân trong chế độ dự phòng, phải có biện pháp bù để quy trách nhiệm: hai người chứng kiến việc lấy credential, ghi nhận người thao tác, ghi phiên, thời điểm, ticket, thiết bị và thay đổi được thực hiện. Không dùng tài khoản chung như tài khoản vận hành hàng ngày.

### 2.5. Tài khoản dịch vụ và tài khoản tích hợp

Tài khoản dịch vụ (service account) hoặc credential API được ứng dụng dùng để kết nối. Đây không phải tài khoản người dùng khẩn cấp. Không dùng credential của service account để đăng nhập tương tác hoặc cấp cho nhân viên. Khi có sự cố, xử lý theo quy trình secret/credential khẩn cấp: giới hạn ứng dụng, rotate secret, xác minh luồng tích hợp và ghi log.

### 2.6. Bảng so sánh

| Loại | Người sử dụng | Thời hạn | Kiểm soát chính |
|---|---|---|---|
| Tài khoản thường | Cá nhân | Theo quan hệ lao động/vai trò | IAM, role approval, recertification. |
| Đặc quyền thường trực | Quản trị viên được chỉ định | Có kỳ rà soát | PAM, MFA, SoD, giám sát và kiểm tra định kỳ. |
| JIT khẩn cấp | Cá nhân được duyệt | Phiên/khoảng thời gian giới hạn | Ticket, phê duyệt, scope, auto-expiry, session log. |
| Break-glass | Người được chỉ định trong tình huống đặc biệt | Chỉ trong sự cố, thu hồi/rotate ngay sau dùng | Vault, dual control, alert, hậu kiểm bắt buộc. |
| Service account | Ứng dụng/dịch vụ | Theo vòng đời tích hợp | Secret vault, least privilege, rotate, không tương tác. |

## 3. Khi nào được coi là tình huống khẩn cấp?

Không phải yêu cầu “cần làm nhanh” nào cũng là khẩn cấp. Một tình huống đủ điều kiện thường có ít nhất một trong các đặc điểm:

- Dịch vụ ERP hoặc quy trình trọng yếu đang dừng, có nguy cơ gây thiệt hại đáng kể nếu không khôi phục kịp.
- Sự cố bảo mật hoặc cấu hình đang ảnh hưởng đến tính toàn vẹn, tính sẵn sàng hay bảo mật dữ liệu.
- Cần cô lập tài khoản, thu hồi quyền, dừng tích hợp hoặc chặn giao dịch nguy hiểm ngay.
- Sự cố production đòi hỏi thao tác quản trị mà đội trực không thể thực hiện bằng quyền hiện có.
- IAM/SSO/PAM hoặc kênh phê duyệt thông thường gặp sự cố, trong khi cần khôi phục một dịch vụ thiết yếu.

Các trường hợp thường không đủ điều kiện:

- Người dùng quên yêu cầu quyền trước hạn.
- Công việc định kỳ như đóng kỳ, chạy báo cáo hoặc tạo người dùng có thể lập kế hoạch.
- Muốn bỏ qua phê duyệt mua hàng, thanh toán, ghi sổ hoặc kiểm soát ngân sách.
- Cần truy cập dữ liệu ngoài phạm vi công việc mà không có sự cố thực sự.
- Đối tác cần quyền rộng để tiện hỗ trợ nhưng không có ticket, phạm vi và thời hạn.

Nếu yêu cầu chỉ phát sinh do lập kế hoạch kém, xử lý bằng quy trình quyền chuẩn và cải thiện kế hoạch. Lạm dụng nhãn khẩn cấp sẽ làm mất ý nghĩa của cơ chế và tăng rủi ro đặc quyền.

### 3.1. Phân loại mức độ sự cố

| Mức | Ví dụ | Cách xử lý quyền |
|---|---|---|
| Critical | ERP production ngừng xử lý giao dịch trọng yếu; có nguy cơ mất dữ liệu hoặc gián đoạn diện rộng. | Có thể dùng JIT khẩn cấp hoặc break-glass theo quy trình trực và phê duyệt đặc biệt. |
| High | Một phân hệ hoặc tích hợp quan trọng bị gián đoạn, có phương án tạm thời nhưng cần sửa sớm. | Ưu tiên JIT giới hạn; phê duyệt của owner và quản lý vận hành. |
| Medium | Một nhóm người dùng bị chặn chức năng nhưng có workaround được kiểm soát. | Dùng quy trình quyền chuẩn hoặc cấp tạm theo phê duyệt thông thường. |
| Low | Yêu cầu tiện ích, báo cáo hoặc thao tác định kỳ. | Không dùng quyền khẩn cấp. |

Mức độ phải dựa trên tác động thực tế, số đơn vị bị ảnh hưởng, thời gian gián đoạn, nghĩa vụ pháp lý và rủi ro dữ liệu. Không tự nâng mức chỉ để rút ngắn phê duyệt.

## 4. Nguyên tắc thiết kế quyền khẩn cấp

### 4.1. Least privilege

Chỉ cấp đúng chức năng cần cho hành động xử lý sự cố. Nếu cần khởi động lại một interface, không mặc định cấp toàn quyền cấu hình ERP. Nếu cần sửa mapping một đối tượng, không cấp quyền tạo người dùng, sửa vai trò hoặc ghi sổ.

### 4.2. Least duration

Thời hạn phải gắn với cửa sổ xử lý dự kiến. Có thể đặt thời lượng mặc định theo mức sự cố, ví dụ một phiên ngắn cho thao tác hỗ trợ hoặc một khoảng trực được giới hạn cho sự cố critical. Đây là tham số chính sách của doanh nghiệp, không phải thời lượng chung áp dụng cho mọi ERP.

### 4.3. Named accountability

Ưu tiên cấp quyền cho tài khoản cá nhân đã xác thực bằng MFA. Mỗi người có danh tính riêng, không chia sẻ mật khẩu, token hoặc phiên. Nếu buộc phải dùng break-glass chung, áp dụng kiểm soát hai người, ghi phiên và hậu kiểm để tái lập ai đã làm gì.

### 4.4. Separation of Duties (SoD)

Người yêu cầu không tự phê duyệt. Người thực hiện không tự xác nhận kết quả của chính mình nếu có thể bố trí người rà soát độc lập. Quyền khẩn cấp không được dùng để bỏ qua phê duyệt nghiệp vụ như maker-checker, duyệt thanh toán hoặc duyệt bút toán.

### 4.5. Traceability

Mọi phiên phải liên kết với ticket/incident, người yêu cầu, người duyệt, vai trò, hệ thống, thời gian bắt đầu/kết thúc và log hoạt động. Không chấp nhận phiên quản trị không có lý do hoặc không thể truy vết.

### 4.6. Automatic expiry and revocation

Quyền phải tự hết hiệu lực vào thời điểm đã duyệt. Kết thúc phiên, thu hồi role, xóa membership tạm, vô hiệu hóa credential hoặc đóng quyền trong PAM. Không phụ thuộc vào việc người dùng nhớ gửi yêu cầu thu hồi.

### 4.7. Independent review

Sau sử dụng, người có thẩm quyền khác kiểm tra log và thay đổi thực tế so với mục đích đã duyệt. Hậu kiểm không được chỉ xác nhận “đã dùng xong”; cần xem hành động, đối tượng dữ liệu, kết quả và ngoại lệ.

## 5. Quy trình yêu cầu và phê duyệt

### 5.1. Nội dung bắt buộc của yêu cầu

Yêu cầu quyền khẩn cấp cần ghi tối thiểu:

| Trường | Nội dung |
|---|---|
| Incident/ticket ID | Mã sự cố hoặc yêu cầu có thể truy vết. |
| Business impact | Quy trình, pháp nhân, đơn vị và người dùng bị ảnh hưởng. |
| Severity/urgency | Mức độ, thời hạn cần xử lý và lý do. |
| Requester | Danh tính người yêu cầu và quản lý trực tiếp. |
| User/administrator | Tài khoản cá nhân được cấp quyền; đối tác nếu có. |
| Target | ERP instance, tenant, client, company code, môi trường và phân hệ. |
| Requested role/privilege | Vai trò hoặc quyền cụ thể, giao dịch/chức năng cần dùng. |
| Scope/object | Phạm vi dữ liệu, tổ chức, đối tượng và hành động. |
| Duration | Thời điểm bắt đầu, hết hạn và lý do thời lượng. |
| Risk/SoD | Xung đột quyền có thể phát sinh và kiểm soát bù. |
| Execution plan | Các bước dự kiến, điểm dừng và phương án khôi phục. |
| Approver | Người có thẩm quyền phê duyệt và người rà soát sau dùng. |

Yêu cầu “cấp quyền admin để xử lý gấp” không đủ thông tin. Phải nêu chức năng cụ thể, đối tượng cần thao tác và thời hạn dự kiến.

### 5.2. Các cấp phê duyệt

Phê duyệt tùy mức rủi ro và phạm vi:

- **Business/process owner:** xác nhận nhu cầu nghiệp vụ và tác động.
- **System/application owner:** xác nhận vai trò kỹ thuật, môi trường và phạm vi.
- **Security/IAM/PAM owner:** kiểm tra least privilege, MFA, SoD và cơ chế ghi log.
- **Line manager/incident commander:** xác nhận mức độ và ưu tiên xử lý.
- **Data owner/Finance/Compliance:** tham gia nếu thao tác ảnh hưởng dữ liệu nhạy cảm, tài chính hoặc nghĩa vụ kiểm soát.

Không cần mọi vai trò ký mọi yêu cầu. Ma trận phê duyệt phải quy định theo loại quyền, môi trường, độ nhạy dữ liệu và mức tác động. Quyền superuser, sửa cấu hình bảo mật, thay đổi dữ liệu tài chính hoặc tắt kiểm soát cần cấp phê duyệt cao hơn quyền đọc log hoặc khởi động lại một dịch vụ không ảnh hưởng dữ liệu.

### 5.3. Phê duyệt trước khi cấp

Luồng chuẩn:

1. Người dùng/incident commander tạo ticket và mô tả sự cố.
2. Business owner xác nhận tính cần thiết.
3. System owner chọn role tối thiểu và phạm vi.
4. Security/IAM kiểm tra SoD, MFA, thời hạn, session recording và rủi ro.
5. Approver độc lập phê duyệt.
6. PAM/IAM cấp quyền JIT và ghi lại thời điểm kích hoạt.
7. Người dùng thao tác trong phạm vi, có giám sát.
8. Hệ thống tự thu hồi khi hết hạn hoặc khi incident commander kết thúc phiên.
9. Reviewer độc lập rà soát log và kết quả, liên kết bằng chứng vào ticket.

### 5.4. Phê duyệt khẩn cấp khi quy trình thường không khả dụng

Trong sự cố critical, có thể cần khôi phục trước khi quy trình phê duyệt đầy đủ hoạt động. Chính sách phải định nghĩa trước:

- Ai được quyền kích hoạt break-glass.
- Điều kiện tối thiểu để sử dụng.
- Cách ghi nhận hai người chứng kiến hoặc xác nhận qua kênh dự phòng.
- Hạn mức quyền và thời lượng tối đa.
- Ai phải được thông báo ngay.
- Thời hạn hoàn tất phê duyệt/hậu kiểm sau sự cố.

Phê duyệt sau chỉ là ngoại lệ có kiểm soát khi không thể xin trước mà trì hoãn sẽ gây tác động nghiêm trọng. Phải ghi rõ lý do không thể phê duyệt trước, người ra quyết định, thời điểm và người phê duyệt hồi tố độc lập. Không biến hậu kiểm thành cách hợp thức hóa mọi lần sử dụng.

### 5.5. Không tự phê duyệt và không tự rà soát

Người yêu cầu không được là người duyệt duy nhất. Người sử dụng break-glass không được tự xác nhận rằng mọi thao tác đều hợp lệ. Nếu tổ chức nhỏ không thể phân tách hoàn toàn, phải dùng kiểm soát bù như giám sát trực tiếp, hai người chứng kiến, log ngoài hệ thống và review của quản lý cấp cao ngay sau sự cố.

## 6. Cấp quyền theo phạm vi và thời hạn

### 6.1. Phạm vi quyền

Phạm vi cần xác định đồng thời:

- Hệ thống/tenant/client ERP.
- Môi trường DEV, TEST, UAT, PRE-PROD hay PROD.
- Pháp nhân/company code, plant, warehouse hoặc đơn vị tổ chức.
- Phân hệ và chức năng.
- Đối tượng hoặc tập dữ liệu.
- Hành động: đọc, sửa, tạo, xóa, phê duyệt, chạy job, cấu hình hoặc quản trị.
- Điều kiện truy cập như thiết bị, mạng, VPN, jump host và giờ trực.

Không cấp quyền ở tất cả môi trường chỉ vì ticket nói “lỗi ERP”. Sự cố ở một company code không mặc nhiên cho phép truy cập dữ liệu của pháp nhân khác.

### 6.2. Xác định thời hạn

Thời hạn phải đủ cho kế hoạch xử lý nhưng ngắn nhất có thể. Ví dụ chính sách có thể đặt:

| Loại tác vụ | Thời hạn tham chiếu | Điều kiện |
|---|---|---|
| Đọc log/chẩn đoán có quyền cao | Một phiên ngắn | Không thay đổi dữ liệu hoặc cấu hình. |
| Khôi phục dịch vụ/interface | Một cửa sổ xử lý đã duyệt | Có runbook, người giám sát và điểm dừng. |
| Sửa cấu hình production | Cửa sổ thay đổi được phê duyệt | Có backup, kế hoạch kiểm tra và rollback. |
| Break-glass do IAM/SSO gián đoạn | Chỉ trong thời gian khôi phục truy cập | Thu hồi/rotate ngay sau khi đường chuẩn hoạt động. |

Các khoảng thời gian cụ thể phải do chính sách doanh nghiệp quy định dựa trên mức độ rủi ro và năng lực giám sát. Không dùng một khoảng cố định cho mọi tình huống.

### 6.3. Gia hạn

Gia hạn không tự động. Người dùng phải nêu:

- Công việc chưa hoàn tất và phần còn lại.
- Vì sao thời hạn ban đầu không đủ.
- Log/kết quả đến thời điểm xin gia hạn.
- Quyền nào còn cần và có thể giảm phạm vi không.
- Thời điểm kết thúc mới.

Gia hạn phải được phê duyệt độc lập và ghi nhận thành sự kiện riêng. Nếu incident đã kết thúc hoặc mục đích không còn, phải thu hồi ngay dù chưa đến hạn.

### 6.4. Thu hồi ngay khi có điều kiện

Thu hồi quyền khi:

- Hết thời hạn đã duyệt.
- Sự cố đã được giải quyết.
- Người sử dụng kết thúc ca hoặc không còn tham gia.
- Phát hiện hành động ngoài phạm vi, thiết bị bất thường hoặc nghi ngờ lộ credential.
- Ticket bị hủy hoặc phê duyệt bị thu hồi.
- Tài khoản người dùng bị khóa, thay đổi vị trí hoặc chấm dứt quan hệ.

Thu hồi phải bao gồm role tạm, phiên đang mở, token, credential cache, membership và quyền truy cập qua jump host nếu có. Kiểm tra không còn phiên hoặc job đặc quyền tiếp tục chạy ngoài kiểm soát.

## 7. Kích hoạt và sử dụng an toàn

### 7.1. Xác thực mạnh

Ưu tiên MFA chống phishing theo khả năng nền tảng. Với break-glass, credential phải lưu trong vault có kiểm soát, giới hạn người lấy và có cơ chế cảnh báo. Không gửi mật khẩu qua email, chat hoặc ticket dạng văn bản thuần.

### 7.2. PAM và session control

PAM có thể cung cấp:

- Vault và checkout credential.
- JIT role activation.
- Session proxy hoặc jump host.
- Ghi hình/ghi lệnh phiên.
- Giới hạn thời gian, nguồn truy cập và thiết bị.
- Tự động rotate credential sau sử dụng.
- Cảnh báo khi có truy cập ngoài lịch hoặc ngoài phạm vi.

Nếu ERP không tích hợp trực tiếp PAM, cần kiểm soát bù như tài khoản định danh riêng, MFA, log hệ thống tập trung, phê duyệt ticket và người giám sát.

### 7.3. Kiểm soát phiên

Trước khi bắt đầu:

- Xác nhận ticket và role được cấp đúng.
- Kiểm tra môi trường/tenant và pháp nhân.
- Xác nhận backup hoặc điểm phục hồi nếu thao tác có thể thay đổi dữ liệu.
- Thông báo người giám sát và người dùng bị ảnh hưởng.
- Ghi thời điểm bắt đầu và mục tiêu thao tác.

Trong phiên:

- Chỉ thực hiện các bước trong execution plan.
- Không dùng quyền cao cho công việc cá nhân hoặc thao tác ngoài ticket.
- Không chia sẻ phiên hoặc credential.
- Ghi lại lệnh, giao dịch, đối tượng và kết quả quan trọng.
- Dừng và xin phê duyệt lại nếu phát sinh hành động ngoài phạm vi.

Khi kết thúc:

- Đăng xuất và đóng phiên.
- Thu hồi role/credential/tokens.
- Kiểm tra trạng thái dịch vụ và dữ liệu.
- Lưu log và kết quả kiểm tra.
- Cập nhật ticket để chuyển sang hậu kiểm.

### 7.4. Kiểm soát thao tác có tác động tài chính

Quyền khẩn cấp để khắc phục lỗi kỹ thuật không đồng nghĩa được phép tự duyệt thanh toán, tạo nhà cung cấp, thay tài khoản ngân hàng, ghi sổ hoặc bỏ qua maker-checker. Nếu cần thao tác tài chính để khôi phục quy trình, phải giữ nguyên các cấp phê duyệt nghiệp vụ hoặc có cơ chế phê duyệt ngoại lệ được ban hành trước.

Ví dụ, quản trị viên có thể khôi phục interface ngân hàng, nhưng không vì thế được quyền tự duyệt và phát hành lệnh thanh toán. Người lập và người duyệt thanh toán vẫn phải được phân tách.

## 8. Break-glass khi IAM hoặc đường truy cập chuẩn bị lỗi

### 8.1. Điều kiện sử dụng

Break-glass chỉ dùng khi:

- SSO/IAM/PAM hoặc kênh xác thực chuẩn không khả dụng.
- Tài khoản quản trị thông thường không thể truy cập do sự cố.
- Có nguy cơ nghiêm trọng đến dịch vụ hoặc dữ liệu nếu chờ khôi phục IAM.
- Có người chỉ huy sự cố xác nhận phạm vi và phương án.

Không dùng break-glass chỉ vì quy trình phê duyệt thông thường chậm.

### 8.2. Bảo vệ credential

- Lưu trong vault hoặc cơ chế niêm phong được kiểm soát.
- Giới hạn số người có quyền lấy.
- Yêu cầu hai người xác nhận nếu nền tảng hỗ trợ.
- Cảnh báo ngay khi credential được truy cập.
- Không dùng credential mặc định của nhà cung cấp.
- Không lưu bản sao không kiểm soát trên máy cá nhân.
- Thay đổi/rotate secret ngay sau khi sử dụng hoặc khi nghi ngờ lộ.

### 8.3. Quy trình sử dụng

1. Incident commander xác nhận sự cố và lý do đường chuẩn không khả dụng.
2. Hai người được chỉ định xác nhận việc lấy credential theo chính sách.
3. Ghi ticket, người thao tác, thiết bị, thời gian và mục tiêu.
4. Dùng credential qua kênh an toàn, giới hạn truy cập mạng và phiên.
5. Ghi lại hoạt động; nếu không có session recording, dùng người giám sát và log độc lập.
6. Thực hiện đúng hành động tối thiểu để khôi phục.
7. Khi IAM/PAM hoạt động lại, kết thúc phiên break-glass và chuyển về tài khoản cá nhân.
8. Rotate credential, xác minh không còn phiên và rà soát toàn bộ hoạt động.
9. Hoàn tất phê duyệt/hậu kiểm theo thời hạn chính sách.

### 8.4. Tài khoản break-glass bị lộ hoặc dùng ngoài kế hoạch

Nếu phát hiện credential bị lộ hoặc hoạt động bất thường:

- Thu hồi/rotate ngay theo khả năng mà không phá hủy bằng chứng.
- Cô lập phiên, host hoặc kết nối có rủi ro.
- Bảo toàn log và snapshot liên quan.
- Mở incident bảo mật riêng và thông báo Security/Compliance.
- Kiểm tra thay đổi tài khoản, role, cấu hình, dữ liệu và tích hợp.
- Khôi phục trạng thái an toàn theo phương án được duyệt.
- Đánh giá phạm vi ảnh hưởng và nghĩa vụ thông báo.

## 9. Lưu vết và bằng chứng kiểm toán

### 9.1. Những gì phải ghi nhận

Mỗi lần sử dụng quyền khẩn cấp cần lưu:

| Nhóm bằng chứng | Trường thông tin |
|---|---|
| Yêu cầu | Ticket/incident ID, lý do, mức độ, tác động, requester. |
| Phê duyệt | Approver, thời điểm, phạm vi duyệt, điều kiện và ngoại lệ. |
| Danh tính | User ID, role, tài khoản break-glass nếu dùng, MFA/session ID. |
| Phạm vi | ERP, tenant/client, môi trường, company code, phân hệ, đối tượng. |
| Thời gian | Requested, approved, activated, first use, last activity, revoked, expired. |
| Hoạt động | Transaction code/API/command, đối tượng, trường thay đổi, before/after nếu phù hợp. |
| Kết quả | Thành công/thất bại, lỗi, tác động, kiểm tra sau thao tác. |
| Thu hồi | Cách thu hồi, role/token/session đã đóng, credential đã rotate. |
| Hậu kiểm | Reviewer, phát hiện, ngoại lệ, biện pháp khắc phục và sign-off. |

Không phải hệ thống nào cũng ghi được toàn bộ before/after ở cấp trường. Khi thiếu, cần log ứng dụng, audit table, snapshot hoặc báo cáo đối chiếu bổ sung để chứng minh thay đổi.

### 9.2. Bảo vệ log

Log cần:

- Gửi về nơi tập trung tách biệt với tài khoản đang được giám sát.
- Hạn chế quyền sửa/xóa; dùng kho lưu trữ chống sửa đổi hoặc cơ chế kiểm tra toàn vẹn nếu có.
- Đồng bộ thời gian giữa ERP, IAM, PAM, máy chủ và hệ thống log.
- Có mã phiên, user ID, ticket ID và correlation ID để liên kết.
- Có chính sách retention, truy cập, xuất bằng chứng và xóa theo quy định.
- Mask mật khẩu, token, secret và dữ liệu nhạy cảm không cần thiết.

Nếu quản trị viên ERP có thể xóa log trong cùng hệ thống, log quan trọng cần được chuyển ra nền tảng độc lập để giảm khả năng che giấu hoạt động.

### 9.3. Lưu vết trước và sau

Với thao tác thay đổi cấu hình hoặc dữ liệu, lưu trạng thái trước và sau khi phù hợp:

- Giá trị/cấu hình trước.
- Giá trị/cấu hình sau.
- Đối tượng bị ảnh hưởng.
- Người thao tác và người phê duyệt.
- Lý do, ticket và thời điểm.
- Kết quả kiểm tra và phương án rollback.

Không chỉ lưu câu lệnh hoặc tên transaction nếu không thể biết đối tượng nào đã thay đổi và kết quả ra sao.

## 10. Rà soát sau sử dụng và đóng sự cố

### 10.1. Hậu kiểm bắt buộc

Reviewer độc lập so sánh:

1. Ticket và mục tiêu được duyệt.
2. Role/phạm vi/thời hạn thực tế đã cấp.
3. Session log và các thao tác đã thực hiện.
4. Thay đổi cấu hình, dữ liệu và giao dịch phát sinh.
5. Thời điểm thu hồi và trạng thái credential.
6. Kết quả vận hành và bằng chứng kiểm thử.

Hậu kiểm phải xác định hành động nào đúng phạm vi, hành động nào cần giải trình, có phát sinh SoD conflict hay thay đổi ngoài kế hoạch không, và có cần rollback hoặc điều tra thêm không.

### 10.2. Thời hạn rà soát

Thời hạn phụ thuộc mức độ quyền và rủi ro. Quyền superuser, break-glass, quyền thay đổi dữ liệu tài chính hoặc thao tác bảo mật nên được rà soát ngay sau khi phiên kết thúc hoặc trong cửa sổ ngắn được chính sách quy định. Không để đến kỳ kiểm toán năm mới xem lại.

### 10.3. Đóng ticket

Ticket chỉ được đóng khi:

- Sự cố đã được khôi phục hoặc có quyết định chuyển sang kế hoạch khác.
- Quyền tạm và phiên đã thu hồi.
- Credential break-glass đã rotate nếu cần.
- Log và bằng chứng được lưu.
- Reviewer độc lập đã hoàn tất hoặc có lịch/escalation được phê duyệt.
- Thay đổi và giao dịch đã được kiểm tra.
- Các ngoại lệ có owner và thời hạn khắc phục.

## 11. Kiểm soát SoD và xung đột quyền

### 11.1. Vì sao quyền khẩn cấp có thể phá vỡ SoD?

Một vai trò đặc quyền có thể kết hợp nhiều chức năng vốn được tách biệt:

- Tạo nhà cung cấp và thay tài khoản ngân hàng.
- Tạo hóa đơn và duyệt thanh toán.
- Tạo/sửa bút toán và duyệt ghi sổ.
- Tạo người dùng và tự gán role.
- Sửa mapping tích hợp và tự xác nhận đối soát.
- Sửa log hoặc cấu hình kiểm soát và tự kiểm tra kết quả.

Trong sự cố, việc cấp quyền rộng có thể làm một người thực hiện toàn bộ chuỗi giao dịch. Do đó cần kiểm tra xung đột role trước khi cấp và thiết kế kiểm soát bù.

### 11.2. Ma trận kiểm soát

| Xung đột | Rủi ro | Kiểm soát bù có thể áp dụng |
|---|---|---|
| Tạo nhà cung cấp + thay thông tin ngân hàng + duyệt thanh toán | Chuyển tiền đến đối tượng không được xác minh. | Người xác minh độc lập, người duyệt thanh toán khác, đối chiếu sao kê. |
| Sửa bút toán + duyệt bút toán | Ghi nhận sai mà không có kiểm tra độc lập. | Controller/Finance reviewer duyệt và đối chiếu sau ghi sổ. |
| Sửa role + tự cấp role | Tự mở rộng đặc quyền. | IAM approver độc lập, PAM approval và log ngoài hệ thống. |
| Sửa mapping + tự xác nhận migration | Sai dữ liệu bị che bởi người sửa. | Data owner/key user xác nhận và đối soát độc lập. |
| Tắt audit log + thực hiện thay đổi | Mất khả năng truy vết. | Cấm trong quy trình thông thường; break-glass cần giám sát ngoài hệ thống và cảnh báo. |

Kiểm soát bù phải được thiết kế trước, có người thực hiện, thời hạn và bằng chứng. Một lời hứa “sẽ kiểm tra sau” không phải kiểm soát bù đầy đủ.

### 11.3. Không miễn trừ phê duyệt giao dịch

Quyền khẩn cấp có thể cho phép quản trị hoặc sửa lỗi kỹ thuật, nhưng các workflow phê duyệt nghiệp vụ vẫn phải hoạt động. Nếu nền tảng không thể duy trì workflow trong tình huống đặc biệt, phải có quy trình thay thế đã được ban hành: người duyệt độc lập, bằng chứng riêng, hạn mức và ghi nhận sau khôi phục. Không để cùng một người lập và tự duyệt giao dịch chỉ vì đang dùng tài khoản emergency.

## 12. Truy cập khẩn cấp của đối tác triển khai và nhà cung cấp

Đối tác ERP có thể cần hỗ trợ production sau go-live. Quyền đối tác phải được kiểm soát như quyền nội bộ, đồng thời giới hạn theo hợp đồng và phạm vi công việc:

- Có named account riêng cho từng chuyên gia.
- Có ticket, mục đích, hệ thống, môi trường và thời hạn.
- Chỉ cấp quyền đúng module/object cần xử lý.
- Không dùng tài khoản chung của đối tác nếu có thể tránh.
- Yêu cầu người nội bộ giám sát thao tác rủi ro cao.
- Không cho truy cập dữ liệu pháp nhân hoặc dữ liệu cá nhân ngoài phạm vi.
- Thu hồi ngay khi hoàn tất ticket hoặc hết hợp đồng.
- Lưu log và bằng chứng để doanh nghiệp có thể kiểm tra độc lập.

Nếu nhà cung cấp yêu cầu quyền superuser thường trực để hỗ trợ, doanh nghiệp cần đánh giá lại SOW, SLA và kiến trúc hỗ trợ. Hỗ trợ từ xa không đồng nghĩa quyền truy cập không giới hạn.

## 13. Kiểm thử, diễn tập và khả năng khôi phục

### 13.1. Kiểm thử trước go-live

Kiểm thử cơ chế emergency access trong môi trường không production trước khi đưa vào vận hành:

- Yêu cầu hợp lệ được duyệt và cấp đúng role.
- Người yêu cầu không thể tự duyệt.
- Quyền tự hết hạn đúng thời điểm.
- Phiên được ghi nhận và liên kết với ticket.
- Người dùng không thể truy cập ngoài company code/phân hệ được duyệt.
- Role conflict được phát hiện hoặc có kiểm soát bù.
- Gia hạn yêu cầu phê duyệt mới.
- Thu hồi thủ công và tự động đều hoạt động.
- Break-glass tạo cảnh báo và có thể rotate credential.
- Reviewer có thể truy xuất log và xác minh thay đổi.

### 13.2. Diễn tập tình huống

Nên diễn tập ít nhất các tình huống:

1. IAM/SSO ngừng hoạt động trong khi ERP production cần khôi phục.
2. Quản trị viên phải sửa một cấu hình tích hợp trong cửa sổ cutover.
3. Người dùng được cấp quyền nhưng incident kết thúc trước hạn.
4. Credential break-glass bị nghi ngờ lộ.
5. Người dùng cố thực hiện giao dịch ngoài phạm vi đã duyệt.
6. Log ở ERP bị gián đoạn nhưng log PAM/SIEM vẫn hoạt động.
7. Đối tác cần truy cập từ xa để xử lý lỗi nghiêm trọng.

### 13.3. Điều kiện nghiệm thu

Cơ chế chỉ sẵn sàng khi:

- Vai trò, owner, approver và người review được xác định.
- Quy trình thường và break-glass có hướng dẫn riêng.
- Có MFA, vault/PAM hoặc kiểm soát bù.
- Scope và expiry được thực thi kỹ thuật.
- Log có thể truy vết và được bảo vệ.
- Thu hồi/rotate đã được thử nghiệm.
- SoD và kiểm soát bù đã được phê duyệt.
- Runbook, escalation và contact trực được bàn giao.

## 14. KPI và báo cáo quản trị

| KPI | Cách đo | Mục đích |
|---|---|---|
| Số phiên emergency access | Đếm theo hệ thống, người dùng, mức độ và loại quyền. | Nhận diện xu hướng sử dụng đặc quyền. |
| Tỷ lệ có phê duyệt hợp lệ | Phiên có approval đúng / tổng phiên. | Đánh giá tuân thủ quy trình. |
| Tỷ lệ hết hạn/thu hồi đúng hạn | Phiên đã thu hồi đúng thời điểm / tổng phiên cần thu hồi. | Kiểm tra tự động expiry. |
| Thời gian quyền tồn tại ngoài thời hạn | Tổng thời gian role còn hiệu lực sau expiry. | Phát hiện lỗi thu hồi. |
| Tỷ lệ hậu kiểm đúng hạn | Phiên được review đúng SLA / tổng phiên. | Đo chất lượng hậu kiểm. |
| Số xung đột SoD | Số phiên phát sinh role conflict hoặc kiểm soát bù. | Theo dõi rủi ro đặc quyền. |
| Số lần dùng break-glass | Đếm theo nguyên nhân và hệ thống. | Đánh giá khả năng phục hồi IAM/PAM. |
| Tỷ lệ phiên đủ log | Phiên có đủ ID, thời gian, hoạt động và kết quả / tổng phiên. | Đánh giá auditability. |
| Tỷ lệ credential rotate đúng hạn | Credential được rotate theo yêu cầu / tổng lần cần rotate. | Kiểm soát bí mật truy cập. |
| Tỷ lệ đối tác có quyền đúng phạm vi | Phiên đối tác đủ ticket, scope, expiry và reviewer / tổng phiên. | Kiểm soát truy cập bên thứ ba. |

Không đặt mục tiêu “càng ít emergency access càng tốt” mà bỏ qua khả năng xử lý sự cố. Nên theo dõi cả tính cần thiết, mức độ đúng quy trình, thời gian xử lý, nguyên nhân lặp lại và các quyền có thể thay bằng quy trình chuẩn/JIT.

## 15. Ví dụ thực tế: khôi phục interface ngân hàng trong production

### 15.1. Bối cảnh

Sau go-live, interface ngân hàng của ERP production ngừng xử lý trạng thái thanh toán. Các lệnh đã được phê duyệt đang chờ phản hồi; nhóm vận hành nghi ngờ service credential hết hạn. Quản trị viên tích hợp cần kiểm tra log, cập nhật secret và khởi động lại adapter. Không có yêu cầu thay đổi người thụ hưởng hoặc tạo/phê duyệt lệnh thanh toán.

### 15.2. Yêu cầu và phê duyệt

Incident commander tạo ticket ghi:

- Dịch vụ và môi trường: interface ngân hàng, ERP PROD.
- Tác động: trạng thái thanh toán không được cập nhật.
- Người thao tác: quản trị viên tích hợp có named account.
- Quyền cần: đọc log, kiểm tra cấu hình kết nối, rotate secret qua vault và restart adapter.
- Phạm vi: một interface và một service instance; không cấp quyền AP, vendor master hoặc payment approval.
- Thời hạn: cửa sổ xử lý theo chính sách sự cố, có expiry tự động.
- Kế hoạch: xác minh credential, rotate secret, kiểm tra kết nối, restart, đối chiếu message backlog.

System owner và Security/IAM xác nhận role tối thiểu, người quản lý sự cố phê duyệt. Người thực hiện không tự duyệt ticket.

### 15.3. Thực hiện và thu hồi

Quản trị viên đăng nhập bằng MFA, mở phiên PAM gắn ticket, kiểm tra log và xác nhận nguyên nhân. Secret mới được tạo/rotate trong vault, adapter nhận secret qua cơ chế được hỗ trợ; không dán secret vào ticket hoặc terminal log. Sau khi restart, nhóm kiểm tra kết nối, ACK, queue backlog và đối chiếu trạng thái từng payment instruction.

Khi interface hoạt động:

- Kết thúc phiên và thu hồi quyền JIT.
- Xác nhận token/credential cũ không còn hiệu lực.
- Lưu log trước/sau, mã phiên và kết quả kiểm thử.
- Reviewer độc lập kiểm tra thao tác có đúng phạm vi.
- AP/Treasury xác nhận không có lệnh bị gửi trùng hoặc ghi nhận thanh toán hai lần.

Quản trị viên được phép khôi phục interface nhưng không được tự duyệt hoặc phát hành lại lệnh thanh toán. Các dòng Unknown vẫn phải được tra cứu theo quy trình ngân hàng.

### 15.4. Khi SSO không hoạt động

Nếu SSO/IAM cũng không khả dụng và không thể cấp JIT, incident commander có thể kích hoạt break-glass theo runbook: hai người xác nhận lấy credential từ vault, phiên được giám sát và ghi lại, chỉ thực hiện thao tác khôi phục tối thiểu. Khi SSO trở lại, kết thúc phiên, rotate credential, rà soát toàn bộ hoạt động và hoàn tất phê duyệt/hậu kiểm theo thời hạn chính sách.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Gắn nhãn khẩn cấp cho mọi yêu cầu quyền gấp. | Quy trình emergency trở thành lối đi tắt. | Có tiêu chí severity và bằng chứng tác động. |
| Cấp admin toàn hệ thống. | Tăng phạm vi thiệt hại nếu tài khoản bị lạm dụng. | Least privilege theo module, pháp nhân, hành động và thời gian. |
| Dùng tài khoản chung cho mọi quản trị viên. | Không quy được trách nhiệm cá nhân. | Named account; break-glass chỉ là ngoại lệ có dual control và session recording. |
| Người yêu cầu tự phê duyệt. | Không có kiểm soát độc lập. | Approver tách biệt và audit approval. |
| Quyền không tự hết hạn. | Đặc quyền tồn tại sau khi sự cố kết thúc. | Auto-expiry, alert và kiểm tra thu hồi. |
| Dùng emergency để bỏ maker-checker. | Một người có thể tạo và duyệt giao dịch. | Giữ workflow nghiệp vụ hoặc quy trình ngoại lệ độc lập đã ban hành. |
| Chỉ xem log sau khi có sự cố bảo mật. | Không phát hiện hành động ngoài phạm vi kịp thời. | Monitoring, alert và review theo rủi ro. |
| Cho đối tác quyền superuser thường trực. | Rủi ro truy cập ngoài SOW và thời gian hỗ trợ. | Named account, ticket, scope, expiry và giám sát. |
| Không rotate credential break-glass. | Credential có thể bị tái sử dụng sau khi lộ. | Rotate sau mỗi lần dùng hoặc khi nghi ngờ lộ. |
| Không lưu before/after và kết quả. | Không chứng minh được thay đổi đã thực hiện. | Audit log, snapshot, test evidence và sign-off. |

## 17. Checklist và bài tập áp dụng

### 17.1. Checklist trước khi cấp quyền

- [ ] Tình huống đáp ứng tiêu chí khẩn cấp và có incident/ticket.
- [ ] Business impact, severity và lý do không thể dùng quyền chuẩn được ghi rõ.
- [ ] Người yêu cầu và người sử dụng được định danh.
- [ ] ERP, môi trường, pháp nhân, phân hệ và đối tượng được giới hạn.
- [ ] Role/action tối thiểu và thời hạn hết hiệu lực được xác định.
- [ ] Người phê duyệt độc lập đúng thẩm quyền.
- [ ] SoD conflict được kiểm tra và có kiểm soát bù.
- [ ] MFA/PAM/vault/session monitoring hoặc kiểm soát bù được kích hoạt.
- [ ] Execution plan, backup/rollback và người giám sát được xác định.
- [ ] Quy trình break-glass được dùng đúng điều kiện nếu IAM/PAM không khả dụng.

### 17.2. Checklist sau khi sử dụng

- [ ] Phiên đã kết thúc, role/token/session được thu hồi.
- [ ] Credential break-glass đã rotate khi cần.
- [ ] Log có user/session/ticket/time/scope/action/result.
- [ ] Thay đổi cấu hình và dữ liệu có before/after hoặc bằng chứng tương đương.
- [ ] Giao dịch tài chính và SoD được rà soát độc lập.
- [ ] Reviewer đã xác nhận hành động đúng phạm vi.
- [ ] Ngoại lệ và phát hiện có owner, hạn và biện pháp khắc phục.
- [ ] Ticket có kết quả khôi phục và sign-off.

### 17.3. Bài tập

Một doanh nghiệp vận hành ERP production cho ba pháp nhân. Trong kỳ đóng sổ, một lỗi phân quyền khiến nhóm kế toán không thể xem báo cáo đối chiếu. Đồng thời, một interface ngân hàng đang có các lệnh thanh toán ở trạng thái chờ phản hồi. Quản trị viên đề nghị cấp quyền superuser trong 24 giờ để “xử lý tất cả”.

Trong lúc điều tra:

1. SSO vẫn hoạt động, nhưng nhóm IAM có thể cấp role JIT.
2. Lỗi báo cáo chỉ ảnh hưởng company code 1000; hai pháp nhân còn lại hoạt động bình thường.
3. Interface ngân hàng do một service account vận hành; secret có dấu hiệu hết hạn.
4. Có một lệnh thanh toán đang ở trạng thái Unknown do timeout; chưa có sao kê xác nhận.
5. Người đề nghị quyền cũng là người có thể phê duyệt thanh toán trong vai trò nghiệp vụ thông thường.

Hãy trả lời:

1. Có đủ điều kiện dùng break-glass không? Nên chọn JIT hay quyền superuser 24 giờ?
2. Phạm vi quyền nào là tối thiểu để xử lý lỗi báo cáo và interface?
3. Ai cần phê duyệt, ai thực hiện và ai hậu kiểm? Xung đột SoD cần xử lý thế nào?
4. Secret service account cần được xử lý ra sao và vì sao không cấp credential đó cho quản trị viên?
5. Lệnh thanh toán Unknown có được gửi lại trong phiên khẩn cấp không?
6. Những log và bằng chứng nào phải thu thập trước khi đóng ticket?

### 17.4. Gợi ý tự đối chiếu

1. SSO và IAM/JIT còn hoạt động nên chưa đủ lý do dùng break-glass. Cấp JIT theo phạm vi và thời hạn; quyền superuser 24 giờ không tương xứng với lỗi báo cáo một company code và sự cố một interface.
2. Với báo cáo, chỉ cấp quyền đọc/chạy báo cáo đối chiếu trong company code 1000. Với interface, cấp quyền đọc log, quản lý secret qua vault và restart đúng adapter/service instance. Không cấp quyền AP, vendor master, payment approval hoặc quản trị toàn bộ ba pháp nhân.
3. Business/report owner xác nhận nhu cầu; system owner và Security/IAM kiểm tra role; approver độc lập phê duyệt; quản trị viên thực hiện; reviewer khác kiểm tra log và thay đổi. Người đề nghị không tự phê duyệt hoặc dùng quyền để duyệt thanh toán. Giữ maker-checker.
4. Rotate secret trong vault theo quy trình; service account chỉ được adapter sử dụng, không dùng làm tài khoản tương tác. Quản trị viên thao tác qua PAM hoặc chức năng quản lý secret được cấp quyền.
5. Không. Unknown có thể đã được ngân hàng thực hiện. Giữ trạng thái, tra cứu bằng mã lệnh gốc và đối chiếu sao kê/kênh ngân hàng trước khi quyết định tiếp.
6. Lưu incident/ticket, approval, role và expiry, user/session ID, log truy cập và thao tác, secret rotation record không chứa secret, adapter restart, kết quả kết nối/queue, tra cứu lệnh Unknown, trạng thái thu hồi, hậu kiểm độc lập và kết quả khôi phục.

**Điểm cần ghi nhớ:** Tài khoản khẩn cấp là cơ chế đặc quyền có thời hạn để khôi phục hoạt động khi có sự cố thực sự. Cấp quyền phải gắn với ticket, người phê duyệt độc lập, phạm vi tối thiểu và thời gian tự thu hồi. Break-glass chỉ dùng khi đường truy cập chuẩn không hoạt động và phải có kiểm soát hai người, cảnh báo, rotate credential và hậu kiểm. Lưu vết phải cho phép tái dựng ai đã truy cập, làm gì, trên dữ liệu nào, trong thời gian nào và ai đã xác nhận kết quả. Quyền quản trị khẩn cấp không miễn trừ phê duyệt giao dịch nghiệp vụ hoặc kiểm soát SoD.
