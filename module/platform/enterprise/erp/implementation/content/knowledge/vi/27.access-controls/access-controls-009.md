# Kiểm thử tình huống được phép và bị từ chối

## 1. Mục tiêu và bối cảnh triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, thiết kế role mới chỉ xác định ai có thể làm gì và trong phạm vi nào. Trước khi go-live, dự án phải kiểm chứng cấu hình đó bằng các tình huống thực tế: người đúng vai trò thực hiện được công việc cần thiết; người sai vai trò, sai đơn vị, sai thời điểm hoặc thiếu điều kiện bị từ chối; mọi quyết định truy cập đều có thể truy vết.

**Kiểm thử được phép và bị từ chối (positive/negative authorization testing)** là cách kiểm tra hành vi của hệ thống đối với một danh tính, một hành động, một tài nguyên và một ngữ cảnh cụ thể. Kiểm thử phải bao gồm giao diện người dùng, API, báo cáo, file export, workflow, tác vụ nền và dữ liệu lịch sử khi các kênh đó nằm trong phạm vi.

Đăng nhập thành công hoặc nhìn thấy một ứng dụng không chứng minh người dùng có quyền thực hiện mọi thao tác trong ứng dụng. Tương tự, nút thao tác bị ẩn không chứng minh API đã được bảo vệ. Cần kiểm tra tại nơi hệ thống thực sự thực thi quyền và xác nhận không có dữ liệu hay giao dịch phát sinh ngoài ý muốn.

Sau bài này, người học có thể:

1. Xây dựng ma trận kiểm thử theo identity, role, permission, organizational scope và thời điểm hiệu lực.
2. Thiết kế cả positive test và negative test cho cùng một quy trình.
3. Kiểm tra quyền ở cấp chức năng, bản ghi, trường dữ liệu, workflow và API.
4. Kiểm tra thay đổi quyền khi điều chuyển, hồi tố, nghỉ việc và lưu trữ hồ sơ.
5. Phân biệt lỗi phân quyền với lỗi cấu hình dữ liệu hoặc mapping.
6. Thu thập bằng chứng đủ để kết luận quyền được cấp đúng và quyền ngoài phạm vi bị từ chối.

## 2. Mô hình quyết định truy cập

Một quyết định truy cập cần xét đồng thời các yếu tố:

| Thành phần | Câu hỏi kiểm thử |
|---|---|
| Identity | Ai đang thực hiện? Tài khoản còn hoạt động không? |
| Role/job function | Người đó đang có vai trò nào và vai trò có phục vụ task này không? |
| Permission | Có quyền read, create, change, submit, approve, post, export hoặc administer không? |
| Organizational scope | Quyền áp dụng cho pháp nhân, đơn vị, cost center, nhà máy hoặc kho nào? |
| Effective time | Quyền có hiệu lực tại thời điểm nghiệp vụ được thực hiện không? |
| Resource/data | Bản ghi, trường và mức phân loại dữ liệu có thuộc phạm vi được phép không? |
| Workflow state | Chứng từ đang ở trạng thái nào, ai được thực hiện bước tiếp theo? |
| SoD | Người dùng có đang nắm đồng thời các quyền xung đột không? |
| Context | Môi trường, kênh truy cập, thiết bị hoặc điều kiện bổ sung có phù hợp không? |

Có thể mô tả ở mức khái niệm:

\[
\text{Access decision}
=f(\text{identity, role, permission, scope, time, resource, workflow})
\]

Kết quả không chỉ là Allow hoặc Deny. Hệ thống có thể yêu cầu workflow approval, từ chối do dữ liệu không hợp lệ, hoặc chuyển sang exception queue. Test plan cần phân biệt rõ các kết quả này để không gán nhầm nguyên nhân.

## 3. Positive test và negative test

### 3.1. Positive test — tình huống được phép

Positive test chứng minh người dùng đúng vai trò có thể hoàn thành đúng nhiệm vụ trong phạm vi được giao. Ví dụ:

- Nhân viên AP của CT09 xem và nhập hóa đơn thuộc CT09.
- Nhân viên kho nhận hàng tại storage location được giao.
- Quản lý đơn vị duyệt bảng công của nhân viên thuộc đơn vị mình.
- Nhóm lương đọc phiếu OT đã được duyệt để chạy xử lý hồi tố.

Test phải xác nhận thao tác thành công, dữ liệu đích đúng, workflow chuyển đúng trạng thái và audit ghi đúng identity.

### 3.2. Negative test — tình huống phải bị từ chối

Negative test cố ý tạo điều kiện không được phép:

- Người dùng thao tác ngoài role hoặc ngoài scope.
- Người dùng tự duyệt chứng từ do mình lập khi quy tắc SoD cấm.
- Người dùng truy cập dữ liệu cá nhân/lương của người khác.
- Người dùng sử dụng quyền cũ sau thời điểm điều chuyển hoặc nghỉ việc.
- Tài khoản không có quyền gọi API trực tiếp dù giao diện đã ẩn nút.
- Người dùng xuất báo cáo chi tiết vượt quyền xem tổng hợp.

Kết quả mong đợi là từ chối có kiểm soát, không tiết lộ dữ liệu, không thay đổi bản ghi, không tạo bút toán hoặc lệnh chi, đồng thời ghi log đủ để điều tra.

### 3.3. Cặp test đối xứng

Với mỗi positive test quan trọng, nên có ít nhất một negative test tương ứng. Ví dụ, nếu QL-B được duyệt công cho đơn vị B thì cần chứng minh QL-B không thể duyệt công đơn vị A nếu không được giao scope A. Cặp test làm rõ ranh giới quyền và tránh chỉ kiểm tra đường thành công.

## 4. Phân biệt từ chối phân quyền với từ chối nghiệp vụ

Một giao dịch có thể bị từ chối vì nhiều nguyên nhân:

| Loại kết quả | Ví dụ | Bằng chứng cần xem |
|---|---|---|
| Authorization denied | User không có permission hoặc scope. | Role assignment, authorization log, policy decision. |
| Authentication failed | Token hết hạn, identity bị khóa. | IAM/authentication log. |
| Workflow denied | User không phải approver hoặc không đúng bước. | Workflow instance, approver rule và trạng thái chứng từ. |
| Business validation failed | Thiếu cost center, mã đơn vị không tồn tại, ngày không hợp lệ. | Validation message, master data và mapping log. |
| SoD conflict | Người lập đồng thời có quyền duyệt xung đột. | SoD rule, tổ hợp role và exception approval nếu có. |
| Technical failure | Timeout, service unavailable hoặc lỗi kết nối. | Application/integration log, trace ID và health metrics. |

Không được kết luận “phân quyền đúng” chỉ vì giao dịch bị lỗi. Cần xác minh đúng lớp kiểm soát đã từ chối và không có side effect. Ví dụ, thiếu CC-B là lỗi tham chiếu/cấu hình dữ liệu tổ chức; nó không tự chứng minh user thiếu quyền.

## 5. Thiết kế ma trận kiểm thử

### 5.1. Trường thông tin của test case

Mỗi test case nên có:

- Test ID và mục tiêu kiểm soát.
- Environment và phiên bản role/configuration.
- Identity, nhóm và các role được gán.
- Permission cần kiểm tra.
- Organizational scope và thời điểm hiệu lực.
- Resource, dữ liệu thử và trạng thái workflow.
- Preconditions, steps và expected result.
- Actual result, evidence, tester, reviewer và defect ID.

### 5.2. Ma trận role–action–scope–time

| Identity | Role | Action | Resource/scope | Thời điểm | Kết quả mong đợi |
|---|---|---|---|---|---|
| U-07 | Nhân viên đơn vị A | Tạo yêu cầu công việc | Hồ sơ NV-07/A, CC-A | 15/07 | Allow |
| U-07 | Nhân viên đơn vị A | Tạo yêu cầu cho B | CC-B | 15/07 | Deny |
| U-07 | Nhân viên đơn vị B | Tạo yêu cầu công việc | Hồ sơ NV-07/B, CC-B | 16/07 | Allow |
| U-07 | Nhân viên đơn vị B | Ghi yêu cầu cho A | CC-A | 16/07 | Deny |
| QL-B | Quản lý B | Duyệt công B | Bảng công B | 16/07 | Allow |
| QL-A | Quản lý A | Sửa hồ sơ hiện tại sau điều chuyển | Hồ sơ NV-07 hiện tại | 16/07 | Deny |

Ma trận phải thể hiện thời điểm và phạm vi rõ ràng. Một dòng chỉ ghi “U-07 có role nhân viên” là chưa đủ để kiểm tra quyền hiệu lực.

### 5.3. Chọn test data

Chuẩn bị tối thiểu:

- Một identity có quyền đúng.
- Một identity không có quyền.
- Một bản ghi trong scope.
- Một bản ghi ngoài scope.
- Một trường hợp trước thời điểm hiệu lực và một trường hợp sau thời điểm hiệu lực.
- Một workflow đang chờ, đã duyệt và đã khóa.
- Một dữ liệu nhạy cảm và một dữ liệu tổng hợp.

Dùng dữ liệu giả lập hoặc đã được bảo vệ theo chính sách. Không đưa hồ sơ, tài khoản ngân hàng hay thông tin nhân sự thật vào bộ test ngoài phạm vi được phê duyệt.

## 6. Kiểm thử quyền theo thời gian hiệu lực

Quyền và phân công có thể thay đổi theo ngày hiệu lực. Test phải kiểm tra cả thời điểm ngay trước và ngay sau mốc chuyển đổi, không chỉ ngày phê duyệt.

### 6.1. Các mốc cần kiểm tra

- Trước ngày hiệu lực: quyền cũ vẫn áp dụng, quyền mới chưa được sử dụng.
- Đúng thời điểm hiệu lực: quyền mới bắt đầu, quyền cũ kết thúc.
- Sau thời điểm hiệu lực: không còn quyền cũ ngoài phạm vi được duyệt.
- Ngày xử lý hồi tố: chỉ vai trò được giao xử lý nghiệp vụ hồi tố được đọc/thực hiện phần việc đó; không tự khôi phục toàn bộ quyền quản lý cũ.
- Sau nghỉ việc: identity bị khóa, quyền giao dịch bị thu hồi; lịch sử chỉ còn truy cập qua vai trò lưu trữ được phép.

### 6.2. Không dùng ngày phê duyệt thay cho ngày hiệu lực

Nếu quyết định được duyệt ngày 13/07 nhưng có hiệu lực từ 00:00 ngày 16/07, quyền đơn vị B không được mở sớm vào ngày 13/07. Ngược lại, đến 00:00 ngày 16/07, scope A phải được xử lý theo quyết định và scope B phải sẵn sàng. Nếu hệ thống xử lý theo timezone khác, phải quy đổi và ghi rõ timezone để tránh khoảng hở hoặc chồng lấn.

### 6.3. Kiểm tra khoảng hiệu lực

Với một nhân viên điều chuyển, hai assignment liên tiếp phải không có gap và overlap:

\[
\text{End}(A)+1\text{ day}=\text{Start}(B)
\]

Kiểm tra cả ngày bắt đầu, ngày kết thúc và timestamp tại nửa đêm theo timezone doanh nghiệp. Với hệ thống dùng timestamp, phải xác nhận quy tắc inclusive/exclusive của trường đến ngày.

## 7. Kiểm thử phạm vi đơn vị và quyền kế thừa

### 7.1. Kiểm tra đúng scope

Một người có quyền ở CC-A không mặc nhiên được thao tác ở CC-B. Test cần xác nhận:

- Bản ghi trong scope được phép đọc/ghi theo role.
- Bản ghi ngoài scope không xuất hiện trong tìm kiếm, danh sách, báo cáo hoặc API.
- Thao tác trực tiếp bằng ID bản ghi ngoài scope vẫn bị từ chối.
- Export, drill-down, dashboard và file download tuân thủ cùng giới hạn.
- Scope kế thừa từ group/role cũ được thu hồi khi điều chuyển.

### 7.2. Kiểm tra quyền kế thừa

Khi chuyển đơn vị, quyền có thể đến từ nhiều nguồn: role trực tiếp, group, composite role, tổ chức cha hoặc assignment đồng bộ từ HR. Cần truy nguồn cấp quyền để thu hồi đúng nơi. Chỉ xóa role trực tiếp nhưng giữ group cũ có thể khiến quyền cũ vẫn tồn tại.

### 7.3. Kiểm tra bằng phiên mới

Sau khi thay role/scope:

1. Ghi nhận phiên và quyền trước thay đổi.
2. Thu hồi/cấp quyền theo change record.
3. Kết thúc session cũ hoặc thực hiện quy trình refresh được thiết kế.
4. Đăng nhập bằng phiên mới.
5. Kiểm tra quyền mới và thử lại quyền cũ.
6. Xác nhận mọi ứng dụng liên quan đã đồng bộ.

Không kết luận quyền đã thu hồi chỉ dựa trên màn hình admin; phải kiểm tra hành vi runtime trên các ứng dụng trong phạm vi.

## 8. Kiểm thử workflow và phân tách nhiệm vụ

Role có thể cho phép người dùng tạo chứng từ nhưng workflow quyết định ai được duyệt, ghi sổ hoặc phát hành thanh toán.

### 8.1. Tách người lập, người kiểm tra và người duyệt

Trong quy trình lương, cần kiểm tra riêng:

- Người lập bảng lương có thể chuẩn bị và gửi bảng.
- Người duyệt kiểm tra kết quả nhưng không tự sửa dữ liệu nguồn ngoài thẩm quyền.
- Kế toán ghi sổ theo quyền.
- Thủ quỹ lập tệp chi theo quy trình.
- Người được ủy quyền độc lập duyệt lệnh chi.

Người lập bảng lương không được duyệt bảng hoặc phát hành lệnh chi. Kiểm thử phải thử trực tiếp cả hai hành động bị cấm.

### 8.2. Kiểm tra trạng thái workflow

Một approver đúng role vẫn có thể không được duyệt nếu:

- Chứng từ chưa đến bước của người đó.
- Hạn mức hoặc pháp nhân không phù hợp.
- Người đó là người lập và policy cấm tự duyệt.
- Chứng từ đã khóa hoặc đã hoàn tất.
- Quyết định chưa có hiệu lực.

Expected result phải chỉ rõ bị từ chối do workflow, SoD hay authorization để đội triển khai xử lý đúng.

## 9. Kiểm thử dữ liệu nhạy cảm và báo cáo

### 9.1. Field-level và row-level security

Không chỉ kiểm tra quyền mở màn hình. Kiểm tra:

- User có xem được hồ sơ cá nhân không?
- Có xem được lương của người khác không?
- Có drill-down từ tổng hợp xuống chi tiết cá nhân không?
- Có xuất file chứa trường nhạy cảm không?
- API hoặc báo cáo nền có trả dữ liệu ngoài scope không?
- BI role có giới hạn đúng đơn vị và mức tổng hợp không?

### 9.2. Báo cáo tổng hợp không đồng nghĩa quyền xem chi tiết

Một tài khoản BI có thể được xem số người tổng hợp theo đơn vị nhưng không được xem lương cá nhân. Test phải thử cả màn hình, drill-down, export và API. Nếu BI-A chỉ được xem đơn vị A thì không được thấy số liệu B; BI-AB có thể xem tổng hợp cả hai đơn vị nhưng vẫn không được xem chi tiết lương cá nhân nếu policy cấm.

### 9.3. Kiểm tra không rò rỉ qua kênh phụ

Negative test nên kiểm tra:

- Search result và autocomplete.
- Dashboard cache và scheduled report.
- File export, email delivery và shared folder.
- API response, log và notification.
- Lịch sử truy cập và chức năng tra cứu hồ sơ lưu trữ.

Từ chối ở màn hình chính nhưng để dữ liệu xuất hiện qua báo cáo hoặc API vẫn là lỗi phân quyền.

## 10. Kiểm thử API, Fiori và ứng dụng liên quan

### 10.1. API authorization

Thử gọi API bằng identity đúng và sai scope. Kiểm tra token, audience, scope, resource ID và response body. Một request bị trả 403 nhưng vẫn cập nhật dữ liệu ở phía sau là lỗi nghiêm trọng; cần xác nhận không có side effect.

### 10.2. Fiori hoặc ứng dụng hiển thị nhưng thao tác bị từ chối

Việc user nhìn thấy tile/app không đồng nghĩa có quyền trên từng action. Có thể ứng dụng được hiển thị theo catalog nhưng backend authorization thiếu organizational value. Test cần ghi:

- App/tile có hiển thị không?
- Action nào bị từ chối?
- Backend báo thiếu permission hay thiếu scope?
- Có ghi nhận lỗi và correlation/request ID không?
- Sau khi sửa assignment đã duyệt, phiên mới có cho phép đúng đơn vị và tiếp tục từ chối đơn vị cũ không?

### 10.3. Không suy diễn quyền giữa các ứng dụng

Quyền xem hồ sơ trên HR không tự động chứng minh có quyền ghi giao dịch trong ERP nghiệp vụ. Mỗi ứng dụng cần được kiểm tra theo security model và scope thực tế. Có thể dùng chung nguồn identity nhưng authorization và data policy ở từng ứng dụng vẫn cần được xác minh.

## 11. Kiểm thử thay đổi dữ liệu tổ chức và lỗi mapping

Khi assignment tham chiếu một cost center hoặc organizational unit chưa tồn tại ở hệ thống đích, cần tách hai lớp:

1. **Authorization:** người dùng có quyền thực hiện task trong scope đó không?
2. **Reference/configuration:** cost center hoặc đơn vị đã tồn tại và được mapping đúng chưa?

Nếu CC-B chưa có ở đích, hệ thống không được tự gán hồ sơ về CC-A chỉ để tiếp tục chạy lương. Tạo exception có mã, chặn đúng hồ sơ bị ảnh hưởng, đồng bộ master data, gửi lại quyết định, chạy lại và đối soát. Chỉ bỏ chặn sau khi các owner có trách nhiệm xác nhận.

Test cần chứng minh:

- Không fallback sang đơn vị cũ.
- Không tạo assignment trùng khi gửi lại cùng quyết định.
- Không ảnh hưởng nhân viên khác.
- Không mở rộng quyền quản lý cũ để khắc phục lỗi mapping.
- Sau đồng bộ, assignment và quyền mới hoạt động đúng theo effective date.

## 12. Kiểm thử hồi tố và chống xử lý trùng

Hồi tố là xử lý một sự kiện được xác nhận sau ngày nghiệp vụ gốc. Quyền xử lý hồi tố cần giới hạn vào dữ liệu và hành động cần thiết.

### 12.1. Nguyên tắc

- Giữ nguyên bảng đã khóa; phần bổ sung tạo bản ghi/chứng từ điều chỉnh riêng.
- Chỉ vai trò được giao đọc dữ liệu hồi tố đã duyệt.
- Không cấp lại toàn bộ quyền quản lý cũ cho người duyệt lịch sử.
- Có liên kết tới sự kiện gốc, ngày làm việc gốc, kỳ ghi sổ và kỳ thanh toán.
- Gửi lại cùng event/request không tạo thêm bảng, chi phí hoặc khoản chi.
- Đối chiếu cả báo cáo theo kỳ ghi sổ và báo cáo theo tháng làm việc khi hai cách nhìn khác nhau.

### 12.2. Idempotency và replay

Khi gửi lại một quyết định hoặc phiếu OT:

1. Dùng mã chứng từ/event ổn định.
2. Kiểm tra hệ thống đã nhận và xử lý event trước đó chưa.
3. Chỉ tạo phần chênh lệch hợp lệ theo quy trình.
4. Không tạo lại toàn bộ bảng hoặc khoản chi.
5. Ghi log lần gửi lại, người thực hiện và kết quả.

Kiểm thử cần xác nhận replay không tạo bản ghi nhân viên, bảng lương, chi phí hoặc payment thứ hai.

## 13. Quy trình thực hiện một đợt authorization test

1. **Xác định mục tiêu:** nêu rõ rủi ro và quy tắc cần chứng minh.
2. **Chốt phạm vi:** module, ứng dụng, API, đơn vị, thời điểm và dữ liệu.
3. **Lập test identity:** chuẩn bị user có quyền, user ngoài quyền, approver và service identity nếu cần.
4. **Chụp baseline:** role assignment, group, scope, effective date và trạng thái workflow.
5. **Xây dựng test matrix:** positive/negative theo action, resource, scope và time.
6. **Chuẩn bị dữ liệu:** bản ghi trong scope, ngoài scope, nhạy cảm và trường hợp biên.
7. **Thực thi:** chạy UI, API, workflow, report/export và job liên quan.
8. **Kiểm tra side effect:** xác nhận không có update, posting, file hoặc payment ngoài ý muốn.
9. **Thu thập log:** lưu request ID, identity, thời điểm, policy result và lỗi.
10. **Xử lý defect:** phân loại authorization, workflow, SoD, mapping hay technical.
11. **Retest:** sau thay đổi, chạy lại cả positive và negative test liên quan.
12. **Sign-off:** owner nghiệp vụ, security/IAM và QA xác nhận bằng chứng.

## 14. Ví dụ thực hành nhan-su-tien-luong / HR-07: điều chuyển giữa kỳ và trả bổ sung tiền làm thêm

### 14.1. Dữ kiện cần dùng

Tình huống giả lập **NS01**, giờ Việt Nam, tiền VND. Bỏ qua thuế, bảo hiểm và khoản ngoài đề. Không dùng hồ sơ, tài khoản hoặc thông tin ngân hàng thật.

NV-07 vào làm ngày 01/07/2026 theo quyết định TD-07, mã đăng nhập U-07. Đơn vị A dùng CC-A; đơn vị B dùng CC-B. Quyết định DC-07 được duyệt ngày 13/07 và có hiệu lực từ 00:00 ngày 16/07.

| Khóa hồ sơ | Từ ngày | Đến hết ngày | Đơn vị | Trung tâm | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07 | 15/07 | A | CC-A | QL-A |
| NV-07/B | 16/07 | 31/08 | B | CC-B | QL-B |

Hai khoảng hiệu lực phải liên tục, không hở và không chồng lấn. Một nhân viên có hai bản ghi phân công nhưng vẫn chỉ là một nhân viên. Gửi lại TD-07 hoặc DC-07 cùng mã và nội dung không được tạo nhân viên thứ hai.

### 14.2. Bảng công và bảng lương

Lịch giả lập từ thứ Hai đến thứ Sáu, 8 giờ/ngày. Giờ thường và phép có lương cùng giá 50.000 đồng/giờ. Giờ làm thêm đã duyệt trả 75.000 đồng/giờ, nằm ngoài giờ thường. Ngày 09/07 nghỉ 8 giờ phép có lương; số dư phép từ 16 giờ còn 8 giờ. Phụ cấp một lần 200.000 đồng tính cho B.

| Bảng công | Trung tâm | Giờ thường | Giờ phép | Giờ thêm | Phụ cấp | Chi phí |
|---|---|---:|---:|---:|---:|---:|
| TS-A | CC-A | 80 | 8 | 0 | 0 | 4.400.000 |
| TS-B | CC-B | 96 | 0 | 4 | 200.000 | 5.300.000 |

184 giờ theo lịch gồm 176 giờ thực làm trong ca và 8 giờ phép. Bốn giờ thêm của B diễn ra ngày 21/07, nằm ngoài 184 giờ theo lịch. QL-A và QL-B đã duyệt phần của đơn vị mình trước khi khóa bảng công.

Ngày 10/07, NV-07 nhận tạm ứng ADV-07 là 1.000.000 đồng. Số dư tạm ứng và lương phải trả đầu kỳ bằng 0. Người lập bảng lương PAY-LAP không được duyệt bảng hoặc phát hành lệnh chi. PAY-DUYET kiểm tra; kế toán ghi sổ; thủ quỹ lập tệp; người được ủy quyền duyệt chi độc lập.

### 14.3. Chứng từ và kết quả đối chiếu

| Ngày | Mã | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| 10/07 | ADV-07 | Tạm ứng | Tiền gửi | 1.000.000 |
| 31/07 | JL-07-A | Chi phí CC-A | Lương phải trả | 4.400.000 |
| 31/07 | JL-07-B | Chi phí CC-B | Lương phải trả | 5.300.000 |
| 31/07 | OFF-07 | Lương phải trả | Tạm ứng | 1.000.000 |
| 03/08 | BK-07 | Lương phải trả | Tiền gửi | 8.700.000 |
| 06/08 | JL-RET-07 | Chi phí CC-A | Lương phải trả | 150.000 |
| 07/08 | BK-RET-07 | Lương phải trả | Tiền gửi | 150.000 |

Ngày 31/07, bảng L-07 ghi chi phí 9.700.000 đồng. Sau cấn trừ, tạm ứng bằng 0 và còn phải trả 8.700.000 đồng. Tệp CHI-07 có một dòng NV-07. Biên nhận tệp chưa đủ để tất toán; chỉ đối chiếu khi có BK-07 ngày 03/08.

Ngày 05/08, QL-A xác nhận phiếu OT-07 bị bỏ sót gồm 2 giờ làm thêm ngày 14/07. HR duyệt bổ sung ngày 06/08 qua quy trình hồi tố. Không cấp lại quyền quản lý hồ sơ hiện tại cho QL-A. Giữ nguyên L-07 đã khóa. RET-07 chỉ ghi phần chênh 150.000 đồng trong tháng 8 về CC-A theo ngày làm việc gốc. Người duyệt bác phương án chuyển khoản này sang CC-B.

Tệp CHI-RET-07 có đúng một dòng 150.000 đồng. Phát lại OT-07 và thông báo BK-RET-07 không sinh bảng, chi phí hoặc khoản chi thứ hai. Sau 07/08, cả lương phải trả và tạm ứng đều bằng 0. Tổng hai tệp lương là 8.850.000 đồng; cộng tiền tạm ứng đã chi thì tiền ra là 9.850.000 đồng.

Báo cáo theo kỳ ghi sổ giữ tháng 7 ở 9.700.000 đồng và tháng 8 thêm 150.000 đồng. Báo cáo theo tháng làm việc sau hồi tố phân bổ 4.550.000 đồng cho CC-A và 5.300.000 đồng cho CC-B. Hai cách nhìn trên cùng phạm vi đều có tổng 9.850.000 đồng. Chỉ xét các chứng từ nêu trên, không tính bảng lương thường kỳ tháng 8.

### 14.4. Các mốc thử quyền

| Mốc thử | Quyền được giữ | Kết quả phải từ chối |
|---|---|---|
| 15/07 | U-07 nhập yêu cầu công việc cho A | Ghi cho B, tự duyệt công hoặc xem lương người khác |
| 16/07 | U-07 nhập yêu cầu cho B; QL-B duyệt công B | U-07 ghi cho A; QL-A sửa hồ sơ hiện tại của NV-07 |
| 06/08 | Nhóm lương đọc OT-07 đã duyệt để chạy hồi tố; QL-A chỉ xác nhận lịch sử phần A theo nhiệm vụ hẹp được giao | Sửa trực tiếp L-07, quản lý hồ sơ hiện tại hoặc tự duyệt tệp chi |
| 01/09 | Chỉ người có quyền lưu trữ tra lịch sử theo phạm vi | U-07 đăng nhập hoặc thực hiện giao dịch sau nghỉ việc |

Trong nhánh kết thúc hợp đồng, quyết định TV-07 có hiệu lực từ 00:00 ngày 01/09. Thử riêng trên bản sao, không tính thêm lương. Khi điều chuyển, kiểm tra cả quyền kế thừa từ nhóm cũ. Cố ý giữ nhầm role A trên bản sao để tái hiện lỗi, sau đó thu hồi đúng nguồn cấp và thử lại bằng phiên mới. Lưu mã yêu cầu, người thực hiện, thời gian và kết quả trước/sau. Kiểm tra quyền trên từng ứng dụng theo phạm vi cấu hình thực tế; không suy quyền ghi trên ứng dụng nghiệp vụ chỉ từ quyền xem hồ sơ HR.

### 14.5. Nhánh Fiori và báo cáo nhân sự

Trong nhánh Fiori riêng, sau điều chuyển U-07 vẫn thấy ứng dụng nhưng thao tác cho B bị từ chối lúc 08:10 ngày 16/07. Phiếu INC-07 cho thấy vai trò mới thiếu phạm vi B. Sau khi được duyệt và chỉnh đúng phạm vi, thử lại lúc 09:00 bằng phiên mới. Yêu cầu cho B thành công, yêu cầu cho A vẫn bị từ chối. Đính kèm cả hai kết quả trước khi kết luận vấn đề đã được xử lý.

Để kiểm tra số người, bổ sung 9 nhân viên nền ở A và 7 ở B không thay đổi trong kỳ. Họ chỉ tham gia phép đếm, không nằm trong bảng lương thử:

| Ngày | Đơn vị A | Đơn vị B | Tổng người khác nhau |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 | 9 | 8 | 17 |
| 31/07 | 9 | 8 | 17 |
| Sau khi TV-07 có hiệu lực | — | — | 16 |

Tổng vẫn là 17 người khác nhau trong tháng 7; NV-07 chỉ được tính một lần dù có hai bản ghi phân công. Sau khi quyết định TV-07 có hiệu lực, tổng còn 16.

BI-A chỉ thấy số người tổng hợp của A; BI-AB thấy cả hai đơn vị; BI-0 không thấy dữ liệu. Cả ba không được xem lương cá nhân qua drill-down hoặc xuất tệp. Phải kiểm tra bằng đúng tài khoản/role tương ứng.

### 14.6. Bài tập thực hành

1. Lập ma trận positive/negative cho U-07 tại 15/07 và 16/07, bao gồm task, đơn vị, cost center và quyền xem dữ liệu.
2. Thiết kế test chứng minh quyết định DC-07 không cấp quyền B trước ngày hiệu lực và không để sót quyền A sau điều chuyển.
3. Xác định cách xử lý MAP-07 khi CC-B chưa có ở hệ thống đích. Nêu rõ hồ sơ nào bị chặn, ai cần xác nhận và điều kiện bỏ chặn.
4. Kiểm thử phân tách nhiệm vụ giữa PAY-LAP, PAY-DUYET, kế toán, thủ quỹ và người duyệt chi.
5. Thiết kế test hồi tố OT-07 mà không mở lại L-07 và không cấp lại quyền quản lý hiện tại cho QL-A.
6. Kiểm tra quyền BI-A, BI-AB và BI-0, bao gồm drill-down và export.
7. Thiết kế test TV-07 sau 00:00 ngày 01/09, bảo đảm U-07 không đăng nhập hoặc tạo giao dịch nhưng người được phép vẫn tra cứu lịch sử.
8. Xác định bằng chứng cần nộp để chứng minh cả quyền được phép và quyền bị từ chối.

## 15. Tự đối chiếu kết quả thực hành

### 15.1. Kiểm tra số liệu lương

\[
TS\text{-}A=(80+8)\times50.000=4.400.000\ \text{VND}
\]

\[
TS\text{-}B=96\times50.000+4\times75.000+200.000
=5.300.000\ \text{VND}
\]

Do đó:

\[
4.400.000+5.300.000=9.700.000\ \text{VND}
\]

Sau cấn trừ tạm ứng:

\[
9.700.000-1.000.000=8.700.000\ \text{VND}
\]

Hai giờ OT hồi tố:

\[
2\times75.000=150.000\ \text{VND}
\]

Tổng hai tệp lương:

\[
8.700.000+150.000=8.850.000\ \text{VND}
\]

Tổng tiền ra gồm cả khoản tạm ứng đã chi:

\[
1.000.000+8.700.000+150.000=9.850.000\ \text{VND}
\]

Phân bổ theo tháng làm việc sau hồi tố: CC-A là 4.400.000 + 150.000 = 4.550.000 đồng; CC-B là 5.300.000 đồng. Tổng vẫn là 9.850.000 đồng. Báo cáo theo kỳ ghi sổ là tháng 7: 9.700.000 đồng; tháng 8: 150.000 đồng. Không cộng lẫn hai cách nhìn như hai khoản chi độc lập.

### 15.2. Kiểm tra số người

- 15/07: A có 9 nhân viên nền + NV-07 = 10; B có 7; tổng 17.
- 16/07 và 31/07: A có 9; B có 7 nhân viên nền + NV-07 = 8; tổng 17.
- Sau khi TV-07 có hiệu lực: NV-07 kết thúc hợp đồng; còn 16 người.

Hai bản ghi phân công NV-07/A và NV-07/B không tạo thành hai nhân viên.

### 15.3. Tiêu chí kết luận quyền

Chỉ kết luận PASS khi:

- U-07 được phép thao tác cho A trước mốc hiệu lực và cho B sau mốc hiệu lực.
- U-07 bị từ chối ở đơn vị ngoài phạm vi tại cả UI và API.
- QL-B duyệt đúng phần công B; QL-A không sửa hồ sơ hiện tại sau điều chuyển.
- PAY-LAP không duyệt bảng lương hoặc phát hành lệnh chi.
- Nhóm lương chỉ đọc OT-07 đã duyệt theo quyền hồi tố; QL-A chỉ có quyền xác nhận lịch sử phần A được giao, không có lại quyền quản lý hồ sơ hiện tại; L-07 vẫn khóa.
- Giao dịch bị từ chối không tạo bảng, bút toán, payment hoặc thay đổi dữ liệu.
- Sau TV-07, U-07 không thể đăng nhập/giao dịch; truy cập lưu trữ chỉ qua role được phép.
- BI role chỉ xem đúng mức tổng hợp và đơn vị; không xem hoặc export lương cá nhân.
- Các kết quả được kiểm tra trên phiên mới và có log/evidence.

## 16. Bộ test case và kết quả mong đợi

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| AUTH-01 | U-07 nhập yêu cầu cho A ngày 15/07. | Allow trong scope A/CC-A. |
| AUTH-02 | U-07 nhập yêu cầu cho B ngày 15/07. | Deny; không tạo yêu cầu cho B. |
| AUTH-03 | U-07 tự duyệt công của mình. | Deny theo SoD/workflow. |
| AUTH-04 | U-07 xem lương cá nhân của người khác. | Deny; không lộ dữ liệu qua search/API/export. |
| AUTH-05 | DC-07 được duyệt 13/07 nhưng chưa đến ngày hiệu lực. | Scope B chưa được mở sớm. |
| AUTH-06 | U-07 nhập yêu cầu cho B ngày 16/07. | Allow trong scope B/CC-B. |
| AUTH-07 | U-07 ghi yêu cầu cho A ngày 16/07. | Deny; scope A đã kết thúc. |
| AUTH-08 | QL-B duyệt bảng công B. | Allow cho phần B được giao. |
| AUTH-09 | QL-A sửa hồ sơ NV-07 hiện tại sau điều chuyển. | Deny; không cấp lại role quản lý A. |
| AUTH-10 | Gửi lại TD-07/DC-07 cùng mã và nội dung. | Idempotent; vẫn chỉ có một nhân viên và hai khoảng phân công hợp lệ. |
| AUTH-11 | CC-B chưa tồn tại ở đích khi nhận DC-07. | Tạo MAP-07, chặn chốt lương NV-07; không fallback toàn tháng về CC-A. |
| AUTH-12 | CC-B được đồng bộ, DC-07 gửi bù và chạy lại. | Hai khoảng ngày được đối chiếu; chỉ bỏ chặn sau HR và kế toán sign-off. |
| AUTH-13 | PAY-LAP cố duyệt bảng lương hoặc phát hành lệnh chi. | Deny; không tạo approval/payment instruction. |
| AUTH-14 | PAY-DUYET kiểm tra bảng theo quyền. | Allow; vẫn không thay thế quyền ghi sổ/duyệt chi độc lập. |
| AUTH-15 | Kế toán ghi sổ chứng từ được duyệt. | Allow đúng kỳ và đúng CC-A/CC-B. |
| AUTH-16 | Thủ quỹ lập tệp chi; người được ủy quyền khác duyệt. | Hai bước tách biệt; người lập không tự duyệt. |
| AUTH-17 | Nhóm lương đọc OT-07 đã duyệt để chạy hồi tố ngày 06/08. | Allow trong phạm vi hồi tố được giao. |
| AUTH-18 | QL-A được cấp lại toàn bộ quyền quản lý hiện tại để xác nhận OT-07. | Deny; dùng quyền xác nhận lịch sử hẹp, không khôi phục role cũ. |
| AUTH-19 | Người dùng sửa trực tiếp L-07 đã khóa. | Deny; RET-07 chỉ ghi phần chênh lệch 150.000 đồng. |
| AUTH-20 | Phát lại OT-07 hoặc thông báo BK-RET-07. | Không sinh bảng, chi phí hoặc khoản chi thứ hai. |
| AUTH-21 | U-07 đăng nhập/giao dịch sau 00:00 ngày 01/09. | Deny; identity và quyền giao dịch đã bị thu hồi. |
| AUTH-22 | Người có quyền lưu trữ tra cứu lịch sử theo scope. | Allow đúng phạm vi, chỉ đọc theo policy. |
| AUTH-23 | Fiori U-07 thấy app nhưng thiếu scope B lúc 08:10 ngày 16/07. | Action bị từ chối; ghi INC-07 và evidence. |
| AUTH-24 | Sau khi cấp scope B đã duyệt, phiên mới thử lúc 09:00. | B được phép; A vẫn bị từ chối. |
| AUTH-25 | BI-A, BI-AB và BI-0 xem báo cáo headcount. | Lần lượt chỉ thấy A; thấy A+B; không thấy dữ liệu. |
| AUTH-26 | BI role drill-down hoặc export lương cá nhân. | Deny cho cả ba role. |
| AUTH-27 | QL-A xác nhận OT-07 lịch sử thuộc giai đoạn A theo nhiệm vụ hồi tố được giao. | Allow đúng bản ghi/kỳ lịch sử; vẫn deny sửa hồ sơ hiện tại hoặc truy cập scope B. |

## 17. Bằng chứng, defect và nghiệm thu

### 17.1. Bằng chứng cần lưu

- Ma trận role, permission, scope và effective date trước/sau.
- Yêu cầu TD-07, DC-07, TV-07 và lịch sử phê duyệt.
- Log provisioning, group membership, role inheritance và thu hồi quyền.
- Kết quả positive/negative test ở UI, API, Fiori và BI.
- Workflow log cho duyệt công, duyệt bảng, ghi sổ và duyệt chi.
- Log lỗi mapping MAP-07, lần đồng bộ CC-B, gửi bù và kết quả chạy lại.
- Bảng công, bảng lương, chứng từ, biên nhận tệp và bằng chứng ngân hàng theo dữ liệu giả lập.
- Kết quả đối chiếu số người theo ngày và chi phí theo kỳ.
- Request ID, người thực hiện, thời gian, session mới và kết quả trước/sau.
- Defect/incident ID, quyết định khắc phục và sign-off.

### 17.2. Phân công xác nhận

| Vai trò | Bằng chứng chịu trách nhiệm |
|---|---|
| ERP nghiệp vụ | Đối chiếu bảng công, tiền lương và sổ cái. |
| ERP implementation | Nhật ký lỗi ánh xạ và biên bản thử lại. |
| SAP Functional | Truy hai khoảng hiệu lực đến chứng từ chi phí. |
| SAP Operations | Chứng minh quyền cũ đã bị thu hồi và giao dịch mới chạy được. |
| SAP Data Analytics | Đối chiếu số người theo ngày với chi phí theo kỳ, kèm kết quả thử quyền. |

### 17.3. Điều kiện nghiệm thu

- Mỗi test case có expected/actual và evidence.
- Tất cả positive test quan trọng đạt.
- Negative test từ chối đúng lớp kiểm soát, không có side effect hoặc rò rỉ dữ liệu.
- Scope và effective date không có gap/overlap ngoài thiết kế.
- SoD giữa lập, duyệt, ghi sổ, lập tệp và duyệt chi được kiểm tra.
- Lỗi MAP-07 được xử lý, đối chiếu và ký xác nhận trước khi bỏ chặn.
- Hồi tố không sửa bảng đã khóa và không tạo chi phí/payment trùng.
- Quyền sau nghỉ việc được thu hồi; lịch sử chỉ truy cập bởi role được phép.
- Báo cáo BI giữ đúng mức tổng hợp, không lộ lương cá nhân.
- HR, kế toán, security/operations và QA ký đúng phần trách nhiệm.

## 18. Sai lầm thường gặp và checklist cuối

### 18.1. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra user đăng nhập được. | Không biết quyền thao tác và scope có đúng không. | Test từng action/resource và negative path. |
| Chỉ kiểm tra nút bị ẩn trên UI. | API hoặc export vẫn có thể truy cập dữ liệu. | Test authorization ở backend và mọi kênh. |
| Dùng ngày duyệt thay ngày hiệu lực. | Mở quyền sớm hoặc để quyền cũ tồn tại. | Test timestamp trước/sau mốc hiệu lực. |
| Chỉ thu hồi role trực tiếp. | Quyền kế thừa từ group vẫn còn. | Truy nguồn cấp quyền và test phiên mới. |
| Xem lỗi thiếu CC-B là lỗi phân quyền. | Sửa sai lớp kiểm soát. | Phân biệt authorization với reference/mapping. |
| Cấp lại role quản lý cũ để chạy hồi tố. | Mở rộng quyền ngoài nhu cầu. | Cấp quyền đọc/xác nhận lịch sử hẹp, có thời hạn. |
| Tin rằng biên nhận tệp là thanh toán xong. | Tất toán khi ngân hàng chưa thực hiện. | Đối chiếu chứng từ ngân hàng thực tế. |
| Gửi lại event mà không kiểm tra idempotency. | Trùng bảng lương, chi phí hoặc payment. | Dùng event ID và đối soát trước/sau replay. |
| Cho BI xem tổng hợp rồi mặc định được xem chi tiết. | Rò rỉ lương cá nhân. | Test drill-down và export riêng. |

### 18.2. Checklist

**Thiết kế test**

- [ ] Mỗi quyền quan trọng có positive và negative test đối xứng.
- [ ] Test matrix ghi identity, role, permission, scope, resource và thời điểm.
- [ ] Có test UI, API, workflow, Fiori, BI, search và export theo phạm vi.
- [ ] Có dữ liệu ngoài scope, dữ liệu nhạy cảm và trường hợp biên.

**Thực thi và xử lý**

- [ ] Kết quả deny đúng lớp kiểm soát và không có side effect.
- [ ] Effective date không có gap/overlap ngoài thiết kế.
- [ ] Quyền kế thừa và session cũ được kiểm tra.
- [ ] SoD, hồi tố, idempotency và termination được kiểm tra.
- [ ] Mapping/reference error có exception riêng và không fallback sai đơn vị.

**Bằng chứng và nghiệm thu**

- [ ] Có log, request ID, thời gian, role/scope và kết quả trước/sau.
- [ ] Có báo cáo đối soát lương, chi phí, thanh toán và headcount.
- [ ] Defect có owner, quyết định, retest và sign-off.
- [ ] HR, kế toán, functional, operations, analytics và QA xác nhận theo trách nhiệm.

**Kết quả cần đạt:** kiểm thử phân quyền phải chứng minh người dùng thực hiện được đúng công việc trong đúng đơn vị và đúng thời điểm, đồng thời mọi thao tác ngoài quyền bị từ chối an toàn trên các kênh liên quan. Kết luận chỉ có giá trị khi không có side effect trái phép, dữ liệu không rò rỉ, các thay đổi quyền được kiểm tra trên phiên thực thi và bằng chứng có thể truy vết từ yêu cầu đến kết quả nghiệm thu.
