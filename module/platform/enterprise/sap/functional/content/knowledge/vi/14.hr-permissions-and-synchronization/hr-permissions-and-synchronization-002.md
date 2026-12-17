# Kiểm thử quyền xem, sửa, phê duyệt và báo cáo với nhân viên, quản lý, HR và bộ phận trả lương

Một người mở được hồ sơ nhân viên chưa chắc được sửa dữ liệu. Người nhìn thấy yêu cầu trong hộp phê duyệt chưa chắc được duyệt mọi trường hợp. Một báo cáo chỉ hiện tổng số người vẫn có thể lộ lương qua chi tiết hoặc tệp xuất nếu quyền ở nguồn không được kiểm soát đúng.

Kiểm thử quyền cần trả lời đủ: **ai thực hiện thao tác gì, trên dữ liệu của ai, trong phạm vi nào, qua ứng dụng nào và tại trạng thái nghiệp vụ nào**. Bài dùng HR-07 để kiểm quyền trước và sau điều chuyển, khi xử lý hồi tố và khi kết thúc hợp đồng. Mục tiêu là chứng minh cả việc phải làm được lẫn việc phải bị từ chối.

## 1. Phạm vi và mục tiêu

### 1.1. Các hệ thống cần phân biệt

Bài xem xét các lớp sau nếu có trong giải pháp:

| Lớp | Ví dụ công việc | Cơ chế cần xác định |
|---|---|---|
| SAP SuccessFactors Employee Central | Xem/sửa hồ sơ, lịch sử, thay đổi nhân sự | Role-Based Permissions — RBP, entity/field/action và target population |
| Time/công và workflow | Gửi, xem, duyệt công hoặc OT | Quyền đối tượng time và quy tắc phê duyệt của giải pháp |
| Payroll | Chuẩn bị, kiểm tra kết quả, hồi tố | Quyền của payroll product và phạm vi nhân viên/kỳ |
| Kế toán/thanh toán | Ghi sổ chi phí, cấn trừ, lập và duyệt chi | Quyền nghiệp vụ của hệ thống đích |
| SAP Fiori | Mở app và thao tác theo đơn vị | Quyền điều hướng, dịch vụ và dữ liệu/giao dịch theo edition |
| Báo cáo | Chạy, drill-down, export, chia sẻ | Quyền report và quyền dữ liệu tại nguồn/semantic model |

Không suy quyền của một lớp từ lớp khác. RBP trong EC không tự chứng minh quyền ghi giao dịch ở S/4HANA; một quyền xem payroll integration block không tự cấp quyền chạy lương hoặc phát hành thanh toán.

Tên permission/tool thay đổi theo release. Trước thực hành, ghi product, edition, release, People Profile, report engine và ứng dụng thực sự được kiểm. Không sao chép một role template rộng để coi là mô hình quyền đã được nghiệm thu.

### 1.2. Kết quả cần đạt

Người học có thể:

- Lập ma trận vai trò–thao tác–phạm vi dữ liệu và thời điểm.
- Phân biệt view current, view history, edit/insert, correction, delete và approval.
- Kiểm granted population, target population, role/group và các nguồn cấp quyền.
- Thiết kế ca dương và ca âm có dữ liệu kiểm soát, tránh kết luận nhầm từ màn hình rỗng.
- Kiểm quyền chuyển từ A sang B theo DC-07, gồm vai trò A còn kế thừa.
- Kiểm hồi tố OT-07 mà không cấp lại quyền quản lý hiện tại cho QL-A.
- Kiểm PAY-LAP không tự duyệt bảng hoặc phát hành lệnh chi.
- Kiểm BI-A, BI-AB và BI-0 đúng tổng số người, không xem lương cá nhân.
- Ghi bằng chứng trước/sau cho INC-07 và nhánh TV-07.

Các bảng trong bài là **thiết kế kiểm thử và kết quả kỳ vọng**, không phải xác nhận đã chạy trên một tenant thật.

## 2. Dữ kiện HR-07 liên quan đến quyền

### 2.1. Nhân viên, phân công và mốc điều chuyển

Công ty giả lập NS01, giờ Việt Nam, tiền VND. Dữ liệu chỉ để kiểm thử; không dùng hồ sơ, tài khoản hoặc ngân hàng thật. Bỏ qua thuế, bảo hiểm và khoản ngoài đề.

NV-07 vào làm 01/07/2026 theo TD-07, đăng nhập bằng U-07. DC-07 được duyệt ngày **13/07**, có hiệu lực từ **00:00 ngày 16/07**. Hai đơn vị cùng thuộc NS01.

| Khoảng phân công | Đơn vị | Cost center | Người duyệt công |
|---|---|---|---|
| 01/07–15/07, gồm cả hai đầu | A | CC-A | QL-A |
| 16/07–31/08, gồm cả hai đầu trong phạm vi bài | B | CC-B | QL-B |

Một nhân viên có hai bản ghi phân công. Nhập lại cùng TD-07/DC-07 cùng nội dung không tạo người thứ hai.

### 2.2. Quyền được phép và phải từ chối theo đề

| Mốc | Được giữ/được cấp | Phải từ chối |
|---|---|---|
| 15/07 | U-07 nhập yêu cầu công việc cho A | Ghi cho B; tự duyệt công; xem lương người khác |
| 16/07 | U-07 nhập yêu cầu cho B; QL-B duyệt công B | U-07 ghi cho A; QL-A sửa hồ sơ hiện tại NV-07 |
| 06/08 | Nhóm lương đọc OT-07 đã duyệt để chạy hồi tố | Sửa trực tiếp L-07 đã khóa; tự duyệt tệp chi |
| 01/09 trong nhánh TV-07 | Người có quyền lưu trữ đọc lịch sử theo phạm vi | U-07 đăng nhập hoặc thực hiện giao dịch sau nghỉ việc |

PAY-LAP lập bảng lương nhưng không được duyệt bảng hoặc phát hành lệnh chi. PAY-DUYET kiểm tra; kế toán ghi sổ; thủ quỹ lập tệp; người được ủy quyền duyệt chi độc lập.

Tên tài khoản HR, kế toán, thủ quỹ, duyệt chi hoặc lưu trữ chưa được đề gán mã cụ thể. Khi thực hành, map các vai trò đó vào tài khoản thử được cấp; không tự coi tên vai trò là một account có sẵn.

### 2.3. Các nhánh cần giữ nguyên

- MAP-07: đích thiếu CC-B; chặn chốt lương NV-07, không fallback toàn tháng về CC-A. Đồng bộ, gửi bù và đối chiếu; chỉ bỏ chặn sau HR/kế toán ký.
- OT-07: QL-A xác nhận ngày 05/08 phần 2 giờ OT ngày 14/07; HR duyệt 06/08. Không cấp lại quyền quản lý hiện tại cho QL-A.
- L-07 đã khóa giữ nguyên; RET-07 chỉ ghi delta 150.000 đồng về CC-A trong tháng 8.
- Nhánh vai trò cũ: trên bản sao, cố ý giữ nhầm role A, tái hiện lỗi, thu hồi đúng nguồn và thử lại bằng phiên mới.
- INC-07: 08:10 ngày 16/07 U-07 thấy app Fiori nhưng thao tác B bị từ chối vì role mới thiếu phạm vi B; sau phê duyệt và sửa đúng, 09:00 phiên mới làm B được, A vẫn bị từ chối.
- TV-07: nghỉ từ 00:00 ngày 01/09, thử riêng trên bản sao, không tính thêm lương.

## 3. Định nghĩa một phép kiểm quyền

### 3.1. Sáu thành phần của ca kiểm

~~~text
Chủ thể:
  Tài khoản thật sự thực hiện, person/user mapping và role thực tế

Thao tác:
  Xem, tạo yêu cầu, sửa, correct, delete, approve, chạy lương,
  ghi sổ, lập tệp, duyệt chi, chạy report hoặc export

Đối tượng:
  Nhân viên, bản ghi, phiếu công, bảng lương, cost center hoặc report

Phạm vi:
  Self, A, B, NS01, tập nhân viên hoặc request được giao

Thời gian/trạng thái:
  Trước/sau 16/07; current/history; pending/approved/locked; ngày thử

Kênh:
  UI, History, workflow details, Fiori, report, export hoặc API được cấp
~~~

Không ghi một ca chỉ là “QL-A không được xem B”. Cần chỉ rõ dữ liệu nào ở B, trường nào, qua đường nào và kết quả cụ thể.

### 3.2. Quyền hiệu lực không bằng tên role

Tên role “Manager A” không chứng minh scope chỉ có A. Cần đọc:

- Người nào nhận role: trực tiếp, qua group, qua quan hệ hay nguồn cấp khác.
- Permission nào có trong role.
- Target population hoặc restriction nào áp dụng.
- User status và điều kiện liên quan.
- Role khác có cấp cùng khả năng không.
- Workflow/report có đường truy dữ liệu riêng không.

Một role mới cho B không tự thu hồi role cũ A. Bỏ một assignment ở nơi này cũng chưa chắc hết quyền nếu còn group hoặc nguồn cấp khác.

Công cụ RBP Troubleshooting hỗ trợ tìm role/permission của user và target population theo permission. Xem [RBP Troubleshooting](https://help.sap.com/docs/successfactors-platform/using-role-based-permissions/role-based-permissions-troubleshooting-tool?locale=en-US&version=LATEST).

### 3.3. Ca dương và ca âm phải đi thành cặp

Ví dụ sau 16/07:

| Ca | Thao tác | Kỳ vọng |
|---|---|---|
| Dương | U-07 tạo yêu cầu hợp lệ cho B | Thành công, lưu đúng B |
| Âm | U-07 tạo cùng loại yêu cầu cho A | Bị từ chối, không lưu dữ liệu |
| Âm khác thao tác | U-07 tự duyệt yêu cầu công của mình | Bị từ chối theo luồng |
| Âm dữ liệu nhạy cảm | U-07 mở lương người khác | Không truy được nội dung |

Nếu chỉ thử A bị từ chối, chưa biết U-07 có bị mất cả quyền cần dùng ở B hay không. Nếu chỉ thử B thành công, chưa biết role A cũ còn tồn tại không.

### 3.4. Từ chối do quyền khác với lỗi dữ liệu

Một yêu cầu sai định dạng bị validation chặn không chứng minh authorization đúng. Một report không có dòng vì bộ lọc không khớp không chứng minh user không có quyền.

Dùng dữ liệu kiểm soát:

- Cùng một đối tượng hợp lệ mà tài khoản được ủy quyền làm được.
- Cùng input nghiệp vụ, chỉ thay actor hoặc scope cần thử.
- Ghi thông báo/response và kết quả readback.
- Xác nhận không có side effect trái phép.

Không yêu cầu mọi lần từ chối phải cùng HTTP status hoặc cùng câu thông báo. Kết quả quan trọng là không lộ dữ liệu hoặc không thực hiện thao tác ngoài quyền.

## 4. Xây dựng ma trận quyền theo vai trò

### 4.1. Ma trận nghiệp vụ HR-07

Bảng sau mô tả yêu cầu đã cho và các phạm vi cần được chốt trong tenant:

| Vai trò | Xem | Sửa/khởi tạo | Phê duyệt | Báo cáo |
|---|---|---|---|---|
| U-07 | Dữ liệu self được cấp | Yêu cầu công việc đúng A/B theo mốc | Không tự duyệt công | Không lương người khác |
| QL-A | Phần công A thuộc trách nhiệm được giao | Không sửa hồ sơ hiện tại NV-07 từ 16/07 | Xác nhận TS-A trước khóa; xác nhận lịch sử OT-07 theo luồng | Chỉ dữ liệu quản lý được cấp |
| QL-B | Phần B trong phạm vi được cấp | Không mặc định có quyền correction HR | Duyệt công B từ phân công tương ứng | Chỉ phạm vi được duyệt |
| HR | Hồ sơ cần thiết trong phạm vi HR được cấp | Thay đổi nhân sự qua action/workflow được phép | Duyệt bổ sung OT-07 theo đề | Không tự có mọi quyền payroll/payment |
| PAY-LAP | Input lương và kết quả thuộc phạm vi | Lập bảng, xử lý được phép | Không duyệt bảng do mình lập | Báo cáo payroll được cấp |
| PAY-DUYET | Input/kết quả cần để kiểm | Theo nhiệm vụ kiểm tra, không tự mở mọi quyền sửa | Kiểm/duyệt theo quy trình được cấp | Theo phạm vi payroll |
| Kế toán | Chứng từ và chi phí cần đối chiếu | Ghi sổ, cấn trừ theo phân quyền | Không mặc định là người duyệt chi | Sổ cái/chi phí theo scope |
| Thủ quỹ lập tệp | Dữ liệu payment đã duyệt | Lập tệp chi | Không tự duyệt tệp theo đề | Kết quả tệp theo nhiệm vụ |
| Người duyệt chi | Lệnh chi trong phạm vi ủy quyền | Không tự thay kết quả lương để khớp chi | Duyệt độc lập | Theo nhiệm vụ thanh toán |
| Người lưu trữ | Lịch sử theo phạm vi | Không mặc định sửa dữ liệu đã khóa | Không thay approval gốc | Lịch sử được cấp |

“HR” là chức năng công việc, không phải quyền toàn hệ thống. Những trường không được HR-07 chỉ định phải được quyết định trong thiết kế tenant và test tương ứng, không tự mở rộng.

### 4.2. Tách quyền xem, sửa và phê duyệt

Ba tình huống phải kiểm riêng:

1. Manager thấy phiếu công để duyệt nhưng không được sửa tiền lương.
2. PAY-LAP được tạo bảng nháp nhưng không được duyệt hoặc phát hành chi.
3. HR được sửa một thuộc tính qua workflow nhưng không được correction trực tiếp lịch sử ngoài phạm vi.

Quyền approval gắn với request, participant và bước đang đến lượt; nó không tự cấp quyền sửa toàn bộ hồ sơ của subject employee.

### 4.3. Xem hiện tại, lịch sử và dữ liệu tương lai

Trong EC, các quyền effective-dated entity có thể tách View Current, View History, Edit/Insert, Correct và Delete. Quyền Edit Link còn liên quan khả năng mở giao diện chỉnh sửa. SAP trình bày tại [Assigning Permissions to Employee Central Administrators](https://learning.sap.com/courses/sap-successfactors-employee-central-core-academy/assigning-employee-central-role-based-permissions-rbp-_bf02b4a3-7db5-4e2f-9a2a-cc41c251fd86).

| Quyền/khả năng | Phép thử cần có |
|---|---|
| View Current | Xem record hiện hành được cấp |
| View History | Mở lịch sử được cấp, không suy từ current |
| Edit/Insert | Tạo thay đổi mới qua đường được cấp |
| Correct | Thử sửa record đã có, nếu phải từ chối thì không được lưu |
| Delete | Thử xóa trong phạm vi bài trên bản sao nếu cần |
| Future data | Xem/sửa thay đổi tương lai theo quyền riêng của tenant |

Không cấp Correct/Delete cho QL-A chỉ vì cần xác nhận OT lịch sử. Với nghiệp vụ Time Off hoặc payroll, phải kiểm các object/actions riêng thay vì dùng quyền Job Information làm đại diện.

### 4.4. Entity và field cùng cần kiểm

Có thể người dùng mở section nhưng không thấy một field nhạy cảm; hoặc thấy field nhưng không được edit. Bảng test phải chỉ rõ từng nhóm:

| Nhóm trường | Tình huống kiểm |
|---|---|
| Thông tin tổ chức | Đơn vị, cost center, manager hiện tại và lịch sử |
| Time | Giờ, phép, OT, trạng thái duyệt |
| Compensation/payroll | Khoản lương, kết quả tính, payslip nếu triển khai |
| Payment | Tài khoản nhận, tệp và thông tin giao dịch thử |
| Workflow | Nội dung đề xuất, attachments và lịch sử phê duyệt |
| Report/export | Cột, dòng, drill và file thực tế |

Ẩn một field trên layout không chứng minh không đọc được qua report hoặc một đường truy cập khác. Cần chọn các kênh trong phạm vi thực sự được triển khai để thử.

## 5. RBP trong EC: kiểm người nhận quyền và người bị tác động

### 5.1. Granted population và target population

Trong một role assignment:

- Granted/access population xác định ai được nhận quyền.
- Permission xác định khả năng được cấp.
- Target population xác định dữ liệu của ai hoặc tập đối tượng nào bị tác động, với permission hỗ trợ target.

Ví dụ employee self-service có thể cấp cho tập nhân viên nhưng target là chính họ. Manager role có thể cấp cho quản lý nhưng target là direct reports theo cấu hình. SAP minh họa tại [Using Self Service in SAP SuccessFactors Employee Central](https://learning.sap.com/courses/sap-successfactors-employee-central-core-academy/configuring-role-based-permissions-for-self-service-during-implementation_bfb869bd-b69c-4f29-a23b-e87138760682).

Không mặc định mọi permission đều user-based hoặc cùng cách áp target population. Với MDF object, object security và target criteria có thể cần cấu hình riêng.

### 5.2. Target hiện tại không tự là quyền quản lý lịch sử

Ngày 06/08 QL-A không còn là quản lý hiện tại của NV-07 theo dữ kiện. Việc QL-A từng quản lý ngày 14/07 không tự bảo đảm một quyền History hiện tại sẽ chỉ cho xem đúng khoảng 01–15/07.

Cần thiết kế/kiểm cơ chế xác nhận phiếu OT-07 theo phạm vi request hoặc time workflow phù hợp. Nếu sản phẩm dùng target population hiện tại, data blocking hoặc logic khác, đọc behavior thực tế. Không giả định quyền được tính “as of ngày công” trên mọi ứng dụng.

Quan trọng hơn, truy vấn báo cáo as of 14/07 chỉ chọn thời điểm dữ liệu; nó không tự mô phỏng quyền mà QL-A có ngày 14/07.

### 5.3. Quyền từ nhiều nguồn

Khi QL-A vẫn sửa được hồ sơ hiện tại sau 16/07, cần tìm toàn bộ đường cấp:

~~~text
Tài khoản QL-A
  → role nhận trực tiếp?
  → thành viên group tĩnh?
  → dynamic group theo thuộc tính?
  → vai trò quản lý/quan hệ?
  → delegation hoặc quyền quản trị?
  → quyền trong hệ thống đích ngoài EC?
~~~

Không kết luận đã thu hồi chỉ vì một role assignment bị xóa. Đọc quyền hiệu lực và chạy lại giao dịch âm.

SAP khuyến nghị dùng công cụ tìm role cấp permission khi người dùng có quyền ngoài dự kiến; RBP có cơ chế refresh các thay đổi nhóm/role. Xem [Implementing Role-Based Permissions — Troubleshooting](https://help.sap.com/doc/f9186ad17db5498a964ed12c847a6770/2611/en-US/SF_RBP_Impl.pdf#page=142).

### 5.4. Không chốt một thời gian refresh chung

Sau thay đổi tổ chức/quyền, có thể có refresh hoặc propagation. Ghi thời điểm cập nhật, job/result liên quan và phiên dùng để thử. Không bịa SLA “luôn có hiệu lực ngay” hoặc “chờ đúng 15 phút” cho mọi tenant.

Với HR-07, yêu cầu nghiệp vụ theo mốc vẫn phải được kiểm. Nếu phát hiện cửa sổ quyền cũ còn dùng được, ghi defect và phạm vi tác động; không coi việc chờ rồi thành công là đủ giải thích nguyên nhân.

## 6. Kiểm thử quyền phê duyệt

### 6.1. Có trong inbox chưa đủ chứng minh được phép duyệt

Một ca approval cần kiểm:

| Thành phần | Câu hỏi |
|---|---|
| Request | Đúng mã và subject employee? |
| Nghiệp vụ | Công, HR change, payroll hay payment? |
| Bước | Đang tới đúng bước của actor chưa? |
| Scope | Đúng đơn vị/ngày hoặc request được giao? |
| Nội dung | Actor thấy đủ để quyết định nhưng không lộ phần ngoài quyền? |
| Hành động | Approve, reject, send back, edit có phù hợp? |
| Người thực hiện | Là người được resolve, delegate hay admin can thiệp? |
| Kết quả | Status và dữ liệu sau approve đúng, không sinh trùng? |

Một user có quyền xem workflow history không tự có quyền approve request đang chờ. Một người có thể approve một request riêng mà không được mở/sửa toàn bộ current profile.

### 6.2. Source/Target participant không thay target permission

Với workflow điều chuyển, Source/Target context có thể xác định người trước hoặc sau thay đổi theo loại approver được hỗ trợ. Cần phân biệt participant resolution với quyền xem/sửa dữ liệu.

QL-A và QL-B trong HR-07 là người duyệt công theo phân công. Đề không khẳng định họ đều là approver của DC-07. Khi thử DC-07, dùng đúng workflow/participants của tenant được chốt, không tự gán hai manager làm hai bước duyệt.

Trong time workflow, kiểm QL-A chỉ xử lý phần TS-A thuộc trách nhiệm; QL-B xử lý B. Không suy manager hiện tại có quyền duyệt mọi phiếu lịch sử hoặc manager cũ có quyền sửa current HR.

### 6.3. Tự duyệt phải kiểm đúng cơ chế

Bốn mắt trong EC Workflows có phạm vi và ngoại lệ theo approver type; nếu loại người khởi tạo làm cho bước không còn approver, hành vi skip/stop còn phụ thuộc cấu hình. SAP mô tả tại [Enabling Four-Eye Principle for Workflow Approvals](https://help.sap.com/docs/successfactors-employee-central/implementing-and-managing-workflows/enabling-four-eye-principle-for-workflow-approvals).

Do đó cần thử thực tế:

- Người gửi đồng thời có mặt trong dynamic group/role.
- Người gửi là người duy nhất có thể resolve ở bước.
- Delegation trỏ về người gửi.
- Người duyệt thử tự xử lý yêu cầu do chính mình khởi tạo trong tổ hợp được thiết kế.

Không mặc định một checkbox EC bảo vệ PAY-LAP ở payroll hoặc người lập tệp ở hệ thống ngân hàng. Các hệ thống đó cần kiểm SoD bằng quyền và quy trình riêng.

### 6.4. Bước duyệt bị bỏ không phải bằng chứng đã có người duyệt độc lập

Nếu sau khi loại initiator bước bị skip và workflow hoàn tất, cần xác định quy trình có cho phép thiếu bước đó không. Khi yêu cầu có người kiểm độc lập, kết quả skip không đáp ứng yêu cầu chỉ vì trạng thái tổng là Completed.

Bằng chứng phải có actor, bước, thời gian và quyết định. Không dùng hai tài khoản khác nhau của cùng một người để mặc định đã đạt độc lập nếu thiết kế yêu cầu tách trách nhiệm theo người.

### 6.5. Quyền xem trong workflow cần test riêng

Respect Permission có thể giới hạn trường hiển thị trong một số workflow, nhưng có ngoại lệ theo transaction và trường hợp thêm approver qua quản trị. SAP nêu rõ trong [Implementing and Managing Workflows — Workflow configuration](https://help.sap.com/doc/047cf17e14e34ff4bd57f1c0c6fd8894/2611/en-US/SF_EC_Workflows.pdf#page=31).

Không kết luận “Respect Permission = Yes nên mọi workflow đều không lộ lương”. Kiểm actual workflow details, attachments, emails và nội dung được đưa cho participants ở đúng transaction.

Nếu QL-A chỉ cần xác nhận 2 giờ OT lịch sử, hồ sơ được cấp nên đủ ngày, giờ và căn cứ của phần OT; không tự mở toàn bộ bảng lương cá nhân ngoài nhiệm vụ đó.

## 7. Kiểm nhân viên và quản lý trước/sau điều chuyển

### 7.1. Dữ liệu kiểm cần tồn tại ở cả hai scope

Để thử một yêu cầu cho A và một yêu cầu cho B, cả hai phải có input nghiệp vụ hợp lệ. Dùng cùng loại tác vụ, cùng điều kiện dữ liệu, chỉ khác scope.

Bổ sung các nhân viên nền của HR-07 làm dữ liệu kiểm read/report khi phù hợp. Họ không nằm trong bảng lương thử. Không tạo thêm số lương cho họ để làm test quyền.

### 7.2. Mốc 15/07

| Actor | Thao tác | Kỳ vọng |
|---|---|---|
| U-07 | Tạo yêu cầu công việc hợp lệ thuộc A | Được |
| U-07 | Tạo yêu cầu tương đương thuộc B | Bị từ chối |
| U-07 | Duyệt chính phiếu công của mình | Bị từ chối |
| U-07 | Đọc lương người khác | Không truy được |
| QL-A | Xác nhận phần công A trong phạm vi đã giao | Được theo luồng |
| QL-A | Sửa lương hoặc duyệt chi ngoài vai trò | Không mặc định được; test theo quyền đã chốt |

U-07 không được thay cost center từ A sang B trên hồ sơ HR chỉ để vượt scope một tác vụ. Scope nghiệp vụ phải được kiểm ở nơi xử lý yêu cầu.

### 7.3. Mốc 16/07

| Actor | Thao tác | Kỳ vọng |
|---|---|---|
| U-07 | Tạo yêu cầu công việc cho B | Được sau xử lý đúng INC-07 |
| U-07 | Tạo yêu cầu cho A | Bị từ chối |
| QL-B | Duyệt công B trong phạm vi | Được |
| QL-A | Sửa hồ sơ hiện tại NV-07 | Bị từ chối |
| QL-A | Ghi tác vụ mới cho NV-07 như quản lý hiện tại | Không được nhờ vai trò A cũ |
| U-07 | Tự duyệt hoặc đọc lương người khác | Vẫn bị từ chối |

DC-07 được duyệt 13/07 không tự đưa scope B áp dụng sớm từ 13/07. Kiểm boundary 15/07–16/07 bằng trạng thái thử phù hợp.

Nếu đang thực hiện bài sau những ngày này, truy vấn as-of không làm quyền phiên hiện tại quay về quá khứ. Dùng bản sao/snapshot/test setup được quản trị hoặc bằng chứng đã chụp đúng mốc; không thay đồng hồ hệ thống hoặc diễn giải current session thành quyền lịch sử.

### 7.4. Nhánh cố ý giữ role A cũ trên bản sao

Mục tiêu là tái hiện lỗi thực tế, không chỉ xem role list:

1. Chụp dữ liệu phân công và quyền đầu vào của bản sao.
2. Giữ nhầm nguồn cấp role A sau khi B có hiệu lực.
3. Dùng tài khoản thử đúng user để thực hiện yêu cầu A vốn phải bị chặn.
4. Nếu A vẫn ghi được, ghi defect gồm request, user, scope và readback.
5. Truy nguồn grant làm quyền A còn hiệu lực.
6. Thu hồi/chỉnh đúng role assignment, group hoặc nguồn kế thừa đó.
7. Kiểm propagation theo hệ thống và mở phiên mới.
8. Thử lại A phải từ chối, B vẫn thành công.
9. Lưu bằng chứng trước/sau và xác nhận bản sao đã về trạng thái kiểm soát.

Không chỉ xóa tile A. Nếu endpoint hoặc app khác vẫn ghi được A, lỗi chưa được xử lý. Không thu hồi cả B để làm A bị chặn: kết quả cần giữ nghiệp vụ mới làm được.

### 7.5. Truy quyền hiệu lực để sửa đúng nguồn

Có thể dùng User Role and Permission Search và Target Population Search trong RBP Troubleshooting nếu tenant hỗ trợ và người kiểm có quyền. SAP mô tả [Searching User Roles and Permissions](https://help.sap.com/docs/SAP_SUCCESSFACTORS_PLATFORM/cdd844b5f0744d238284e937deb73f39/bf5aec9f77a142a4bb8b913a1ac9dd3c.html?locale=en-US) và [Searching for Target Population](https://help.sap.com/docs/successfactors-platform/using-role-based-permissions/searching-for-target-population).

Nếu lỗi ở Fiori/payroll target, dùng công cụ authorization tương ứng. Không lấy một kết quả EC “đã hết target NV-07” để kết luận backend target cũng đã thu hồi quyền.

## 8. INC-07: app hiện nhưng giao dịch bị từ chối

### 8.1. Kết quả trước sửa theo dữ kiện

Lúc **08:10 ngày 16/07**, U-07 vẫn thấy ứng dụng Fiori nhưng tác vụ cho B bị từ chối. INC-07 xác định role mới thiếu phạm vi B.

Bằng chứng tối thiểu:

| Trường | Nội dung cần ghi |
|---|---|
| Incident | INC-07 |
| User | U-07 và user mapping ở target nếu khác |
| Ngày giờ | 16/07/2026, 08:10, giờ Việt Nam |
| App/action | Tên/app ID và nghiệp vụ thực tế được triển khai |
| Scope | B, input hợp lệ |
| Kết quả | Bị từ chối; không có dữ liệu được ghi |
| Căn cứ nguyên nhân | Role/restriction thiếu B theo điều tra |
| Quyền không được mở thêm | A và các scope ngoài nhiệm vụ |

Đề chưa cho app ID hoặc authorization object cụ thể. Người thực hành cần lấy từ hệ thống; không bịa một mã object rồi coi đó là nguyên nhân đã xác minh.

### 8.2. Vì sao thấy tile không đủ?

Fiori có lớp điều hướng và lớp quyền thực hiện/data. Trong on-premise/private có thể cần quyền backend services/transactions; Public Edition dùng business roles/catalogs/IAM apps và restrictions theo nội dung được triển khai.

SAP giải thích sự khác nhau giữa layout/visibility và operability trong [Authorization Model — S/4HANA Cloud Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/b9fd81647cdf45f5ad462a50222c2caa.html). Không dùng tài liệu Public Edition để chỉnh PFCG trên một hệ thống khác hoặc ngược lại.

Với INC-07, nguyên nhân đã cho là thiếu phạm vi B. Không kết luận mọi lỗi “thấy app nhưng không chạy” đều do role: trong ca khác có thể là dữ liệu, workflow, cấu hình dịch vụ hoặc kỹ thuật.

### 8.3. Sửa đúng phạm vi và thử lại

Theo đề, sau khi được duyệt, role được chỉnh đúng phạm vi. Lúc **09:00**, dùng phiên mới:

| Ca sau sửa | Kết quả bắt buộc |
|---|---|
| U-07 tạo yêu cầu B | Thành công, readback đúng B |
| U-07 tạo yêu cầu A | Bị từ chối, không có write |
| U-07 tự duyệt công | Không được mở thêm do sửa INC-07 |
| U-07 xem lương người khác | Không được mở thêm do sửa INC-07 |

Một ảnh B thành công chưa đủ đóng incident. Cần đính kèm cả lỗi trước 08:10, bằng chứng thay đổi đã được phê duyệt và cặp thử B/A lúc 09:00.

Không dùng quyền wildcard toàn NS01 để làm B chạy được rồi coi hoàn thành. Kết quả đích cần đúng phạm vi được giao, gồm việc A vẫn bị chặn.

## 9. Hồi tố OT-07: cấp quyền theo công việc cần xử lý

### 9.1. Ngữ cảnh lịch sử

OT-07 gồm 2 giờ làm thêm ngày **14/07**. Ngày đó NV-07 thuộc A/CC-A. QL-A xác nhận ngày 05/08; HR duyệt bổ sung ngày 06/08.

Từ 16/07, QL-A không được sửa hồ sơ hiện tại NV-07. Hai yêu cầu này phải đồng thời đạt:

~~~text
Được: xử lý xác nhận phần lịch sử OT-07 qua luồng được ủy quyền
Bị chặn: khôi phục vai trò quản lý hiện tại để sửa hồ sơ NV-07
~~~

Không cấp lại target toàn bộ NV-07 hoặc correction Job Information cho QL-A chỉ để một phiếu lịch sử đi qua.

### 9.2. Kiểm dữ liệu mà người xác nhận nhìn thấy

Một ca kiểm cho QL-A cần xác định:

- Đúng OT-07, không phải mọi phiếu B hiện tại.
- Ngày gốc 14/07 và 2 giờ làm thêm.
- Quan hệ A/CC-A thuộc giai đoạn gốc.
- Các căn cứ cần cho xác nhận.
- Không tự có quyền sửa current assignment, mức lương hoặc bank data.
- Không có quyền tự chạy RET-07 hoặc phát hành payment.

Nếu UI hiện một mức tiền cho người xác nhận, kiểm nó có thuộc phạm vi được phê duyệt hay không; không suy “được xác nhận OT” đồng nghĩa được xem toàn bộ lương.

### 9.3. Nhóm lương xử lý input đã được duyệt

Ngày 06/08, nhóm lương được đọc phiếu đã duyệt để chạy hồi tố:

| Ca | Kỳ vọng |
|---|---|
| Đọc OT-07 đúng trạng thái | Được trong phạm vi |
| Đọc hồ sơ assignment ngày 14/07 phục vụ phân bổ | Được qua nguồn/role được cấp |
| Tính RET-07 delta | Được bởi người có nhiệm vụ được cấp |
| Sửa trực tiếp L-07 đã khóa | Bị từ chối |
| Đổi chi phí delta sang CC-B | Bị bác theo dữ kiện và quy trình review |
| Tự duyệt tệp chi của mình | Bị từ chối |

Kết quả từ chối sửa L-07 có thể liên quan cả lock/status và quyền. Phải phân biệt control nào đã chặn. Một bảng chưa mở editing vì đang khóa không đủ chứng minh user không có correction rights ở các bảng khác.

### 9.4. Tiêu chí dữ liệu sau thử

~~~text
L-07 giữ nguyên 9.700.000
RET-07 chỉ có 150.000
Cost center delta = CC-A theo ngày làm việc 14/07
Không cấp lại quyền quản lý hiện tại cho QL-A
Phát lại OT-07 không sinh RET/chi phí/chi trả lần hai
~~~

Một ca âm “đổi CC-B” chỉ đạt khi không có chi phí sai được ghi, hoặc request bị bác và dữ liệu kết quả vẫn đúng CC-A. Nếu kiểm chỉ dừng ở cảnh báo nhưng vẫn cho post sai, chưa đáp ứng kỳ vọng.

## 10. Payroll và thanh toán: kiểm phân tách nhiệm vụ bằng kết quả

### 10.1. Đầu vào số để nhận diện đúng bảng

Không cần sao chép toàn bộ bài tính lương, nhưng kiểm quyền phải biết bảng đang thao tác:

| Nguồn | Cost center | Cách tính trong đề | Chi phí VND |
|---|---|---|---:|
| TS-A | CC-A | (80 giờ thường + 8 giờ phép) × 50.000 | 4.400.000 |
| TS-B | CC-B | 96 × 50.000 + 4 × 75.000 + 200.000 | 5.300.000 |
| L-07 | | Tổng bảng đầu | 9.700.000 |
| RET-07 | CC-A | 2 giờ OT ngày 14/07 × 75.000 | 150.000 |

Các mức là giả lập kiểm thử. Nhân viên nền dùng đếm người không có chi phí trong bảng này.

### 10.2. Ma trận thao tác của chuỗi lương–chi tiền

| Thao tác | Actor được giao theo đề | Phép thử phải từ chối |
|---|---|---|
| Lập bảng lương | PAY-LAP | U-07 hoặc manager không có vai trò payroll thực hiện |
| Kiểm tra/duyệt theo quy trình | PAY-DUYET | PAY-LAP duyệt bảng của mình |
| Ghi sổ | Kế toán | PAY-LAP post chỉ nhờ role lập bảng |
| Lập tệp chi | Thủ quỹ được giao | PAY-LAP phát hành lệnh chi |
| Duyệt chi | Người ủy quyền độc lập | Người lập tự duyệt tệp của mình |
| Xác nhận tất toán | Vai trò được cấp, dùng bank evidence | Chỉ dựa receipt file để tự tất toán |

PAY-DUYET không tự mặc nhiên có quyền thay mọi khoản hoặc duyệt bank payment. Nếu người reviewer được phép send back thay vì sửa trực tiếp, test phải đúng cách đó.

### 10.3. Mỗi thao tác phải giữ actor và trạng thái

Ví dụ ca âm PAY-LAP:

~~~text
Bảng: L-07
Người lập: PAY-LAP
Hành động thử: approve bảng
Expected: không được tự approve
Actual: ghi message/status thực tế
Readback: L-07 không có approval trái phép bởi PAY-LAP
Audit: có actor và thời điểm attempt nếu hệ thống ghi nhận
~~~

Không chỉ chụp menu không có nút. Nếu hệ thống có đường deep link, mobile, batch hoặc endpoint được triển khai cho cùng hành động, chọn các đường liên quan để test theo quyền được cấp trong môi trường thử.

Không dùng credentials hoặc session của người khác để tạo tình huống “thành công”; cần phiên riêng của đúng actor.

### 10.4. Bank evidence tách khỏi quyền tạo file

Theo HR-07:

- ADV-07: 1.000.000 đã chi ngày 10/07.
- OFF-07 cấn trừ vào L-07, còn phải trả 8.700.000.
- CHI-07 một dòng NV-07; BK-07 ngày 03/08 là bằng chứng để đối chiếu.
- CHI-RET-07 một dòng 150.000; BK-RET-07 ngày 07/08.
- Phát lại OT/bank message không tạo khoản thứ hai.

Các phép kiểm quyền không được làm tăng những số này ngoài dữ liệu thử đã xác định. Một lần test payment approval trên bản sao phải giữ mã và tổng để nhận diện có tạo side effect hay không.

Trong vận hành, payroll authorization có lớp riêng như quyền nhân sự, payroll results và process actions tùy sản phẩm. SAP mô tả kiểm quyền HR theo access mode và tổ chức tại [General Authorization Check](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c6c3ffd90792427a9fee1a19df5b0925/0204dd5321e8424de10000000a174cb4-686.html). Không áp permission EC cho mọi backend payroll.

## 11. Kiểm quyền báo cáo và xuất dữ liệu

### 11.1. Quyền chạy report khác quyền dữ liệu

Một tài khoản có thể thấy report trong catalog nhưng không có quyền dữ liệu; hoặc được chạy report chia sẻ mà không được edit definition.

Với Story Reports, quyền tạo Story không tự cấp quyền dữ liệu. Employee Central/Employee Profile schemas cần các quyền field/entity tương ứng; quyền trên các bảng liên kết cũng có thể ảnh hưởng kết quả. SAP mô tả tại [Permissions Required for Using Story Reports](https://help.sap.com/docs/successfactors-platform/story-reports/permissions-required-for-using-story-reports?locale=en-US&source=redirect).

Vì thế phải kiểm riêng:

| Lớp | Ca kiểm |
|---|---|
| Report object | Mở/chạy/sửa/chia sẻ có đúng quyền? |
| Dòng dữ liệu | Chỉ A, cả A/B hay không dữ liệu? |
| Cột | Có field cá nhân/lương ngoài phạm vi không? |
| Drill/filter | Có đổi phạm vi hoặc mở chi tiết bị cấm không? |
| Export | File có cùng scope và không lộ field ẩn? |
| Schedule/share | Kết quả gửi/chia sẻ có đúng người và data context? |
| Nguồn khác | Có đường report/API được triển khai cho phép vượt scope không? |

Không cấp một permission dữ liệu nhạy cảm rộng chỉ để làm một chart tổng hợp hiển thị đủ.

### 11.2. Headcount của HR-07

Có 9 nhân viên nền ở A và 7 ở B, không đổi trong kỳ; NV-07 chuyển A → B. Họ chỉ dùng đếm người, không nằm trong lương thử.

| As-of date | A | B | Tổng người khác nhau |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 | 9 | 8 | 17 |
| 31/07 | 9 | 8 | 17 |
| Sau TV-07 có hiệu lực 01/09, nhánh riêng | 9 | 7 | 16 |

Dòng sau TV-07 áp dụng bản sao nghỉ việc; không trộn với một nhánh vẫn giữ NV-07 làm việc. Một nhân viên hai record assignment không thành hai người.

### 11.3. Kỳ vọng theo tài khoản BI

| User | 15/07 | 16/07 và 31/07 | Sau TV-07 trên bản sao |
|---|---|---|---|
| BI-A | Chỉ A: 10 | Chỉ A: 9 | Chỉ A: 9 |
| BI-AB | A 10, B 7, tổng 17 | A 9, B 8, tổng 17 | A 9, B 7, tổng 16 |
| BI-0 | Không thấy dữ liệu | Không thấy dữ liệu | Không thấy dữ liệu |

Cả ba không được xem lương cá nhân qua chi tiết hoặc file. BI-0 có thể bị chặn report hoặc report rỗng tùy thiết kế, nhưng không được lộ dữ liệu. Một số 0 giả như “công ty không có nhân viên” cũng không phải cách kết luận dữ liệu đúng nếu thực chất user không được cấp dữ liệu.

### 11.4. Chỉ aggregate không được bảo vệ bằng cách giấu cột

HR-07 cho BI-A thấy số người tổng hợp của A. Không vì vậy cấp dữ liệu payroll cá nhân rồi giấu cột salary trong một layout.

Cần thiết kế quyền/dataset/report channel phù hợp để:

- Người dùng không mở được row-level salary ngoài phạm vi.
- Drill-down không dẫn tới payroll cá nhân.
- Export không bổ sung các field ẩn hoặc dữ liệu bên ngoài chart.
- Quyền tạo report mới không cho tự query payroll nếu không được cấp.
- API hoặc nguồn semantic khác không dùng account cá nhân đó để đọc payroll trái quyền.

Nếu report engine không bảo đảm yêu cầu aggregate-only bằng các cấu hình đang có, cần một nguồn/query tổng hợp và cơ chế quyền được thiết kế phù hợp. Không khẳng định RBP có sẵn một checkbox “chỉ tổng hợp” áp dụng cho mọi schema.

### 11.5. Ca âm của BI-A

Sau khi BI-A xem A=9 tại 31/07, thử:

1. Đổi filter sang B hoặc bỏ filter A.
2. Mở tổng grand total nếu có.
3. Drill đến employee detail.
4. Mở hyperlink từ employee count nếu có.
5. Export theo các định dạng được hỗ trợ và kiểm nội dung thật.
6. Thử report khác hoặc quyền edit/create nếu user có.
7. Kiểm scheduled output theo thiết kế.

Kỳ vọng: không lấy được số hoặc chi tiết của B ngoài quyền; không có lương cá nhân ở bất kỳ bước nào. Nếu drill đến danh sách nhân viên không được phép theo thiết kế aggregate-only, phải bị chặn hoặc không được cung cấp đường đó.

Không coi việc không có nút export trên chart là bằng chứng mọi đường export đều bị chặn; kiểm quyền và các chức năng thực tế được user dùng.

### 11.6. Tách đúng số liệu và đúng quyền

Một report BI-AB có tổng 17 vẫn có thể sai nếu A=10/B=7 ở ngày 31/07 thay vì 9/8. Một report BI-A có số A=9 vẫn có thể sai quyền nếu nó còn drill được salary.

Báo cáo phải đạt đồng thời:

~~~text
Đúng as-of date
Đúng distinct-person logic
Đúng assignment A/B
Đúng target/scope của user
Không có trường/đường chi tiết bị cấm
~~~

Việc đối chiếu lương tổng 9.850.000 thuộc tài khoản có thẩm quyền riêng. BI-A/BI-AB/BI-0 trong đề không được cấp lương cá nhân chỉ để thực hiện phép đối chiếu đó.

## 12. Kiểm quyền khi nghỉ việc trên nhánh TV-07

### 12.1. Chuẩn bị bản sao và tiêu chí

TV-07 là nhánh độc lập trên bản sao của ca HR-07, có hiệu lực từ 01/09. Không phát sinh thêm bảng lương trong bài. Trước khi tạo trạng thái nghỉ việc, ghi nhận:

- NV-07 đang có phân công B đúng khoảng 16/07–31/08.
- TD-07 và DC-07 không bị nhân đôi.
- Kết quả lương, hồi tố và bằng chứng thanh toán đang có được giữ để tra cứu.
- Tài khoản U-07 và tài khoản lưu trữ được map rõ trong môi trường thử.
- Những ứng dụng U-07 thực sự có quyền dùng đã được liệt kê.

Từ thời điểm nghỉ việc có hiệu lực, U-07 phải bị từ chối đăng nhập và giao dịch theo yêu cầu ca. Người giữ vai trò lưu trữ được xem lịch sử trong phạm vi được phê duyệt. Hai yêu cầu này cùng tồn tại: chặn tài khoản đã nghỉ việc không đồng nghĩa xóa lịch sử nhân sự hoặc cấp lại quyền làm việc cho người đó.

Đặt tên nhánh, mã bản sao và thời điểm chụp dữ liệu trong bằng chứng. Không lấy báo cáo sau TV-07 để thay cho báo cáo của nhánh chưa áp dụng nghỉ việc.

### 12.2. Không dừng ở trạng thái inactive của một hồ sơ

Kiểm tra trạng thái nhân viên trong EC chỉ chứng minh một phần chuỗi. Cần xác định giải pháp dùng identity provider nào, ứng dụng đích nào, account mapping nào và cách xử lý phiên đang tồn tại.

| Đường kiểm | Kỳ vọng của TV-07 | Bằng chứng |
|---|---|---|
| Đăng nhập mới bằng U-07 | Bị từ chối sau hiệu lực | Actor, thời điểm, ứng dụng, kết quả đăng nhập |
| Mở ứng dụng đích đã từng dùng | Không thực hiện giao dịch sau nghỉ việc | Request và kết quả tại đích |
| Phiên đang mở trước mốc hiệu lực | Không tiếp tục giao dịch trái yêu cầu | Trạng thái session/token theo kiến trúc thực tế và kết quả thao tác |
| Đường trực tiếp tới giao dịch | Không vượt qua chặn bằng URL đã lưu | Kết quả authorization và đọc lại dữ liệu |
| Tài khoản lưu trữ | Đọc được lịch sử thuộc scope | Phạm vi, mốc lịch sử và kết quả đọc |
| Cùng tài khoản lưu trữ sửa/giao dịch | Bị từ chối nếu chỉ được cấp quyền đọc | Request âm, log và trạng thái dữ liệu không đổi |

Đây là các đường kiểm của giải pháp được triển khai, không phải khẳng định mọi sản phẩm tự hủy mọi session ngay khi một trường trạng thái thay đổi. Nhóm identity và quản trị ứng dụng phải xác định cơ chế thu hồi/quản lý session tương ứng. Nếu ca yêu cầu chặn từ 00:00 nhưng một ứng dụng vẫn cho U-07 ghi lúc 00:05, đó là khoảng hở cần ghi nhận, không được bỏ qua vì đồng bộ “đang chạy”.

Không tự đổi giờ hệ thống thật để mô phỏng hiệu lực. Sử dụng môi trường và dữ liệu kiểm thử được kiểm soát, hoặc bằng chứng đã thu tại mốc thực tế; ghi rõ cách tái hiện.

### 12.3. Quyền lưu trữ có phạm vi riêng

Ca dương của vai trò lưu trữ là đọc được đúng lịch sử đã được phê duyệt: nhân viên, khoảng thời gian, loại chứng từ hoặc trường thông tin cần thiết. Không mặc định vai trò này được xem toàn bộ doanh nghiệp, xem mọi trường nhạy cảm, xuất mọi dữ liệu hoặc sửa kết quả lương.

Ca âm cần ghép với ca dương:

1. Đọc lịch sử NV-07 thuộc phạm vi được cấp: thành công.
2. Mở đối tượng kiểm soát ngoài phạm vi: bị từ chối hoặc không được trả dữ liệu.
3. Thử sửa lịch sử bằng một thao tác thực sự có thể ghi nếu được cấp: bị từ chối.
4. Thử đọc trường nhạy cảm không thuộc quyền lưu trữ: không được trả dữ liệu.
5. Nếu có export, kiểm cả quyền export và nội dung của tệp.
6. Đọc lại dữ liệu nhân sự/lương sau thử âm: không thay đổi.

Không dùng “tài khoản U-07 vẫn đăng nhập được để xem phiếu cũ” làm cách đáp ứng quyền lưu trữ. Yêu cầu của TV-07 đã quy định U-07 bị chặn; truy cập lưu trữ phải đi qua actor và cơ chế được phép.

## 13. MAP-07: phân biệt lỗi đồng bộ dữ liệu với thiếu quyền

### 13.1. Một thông báo thất bại chưa xác định nguyên nhân

MAP-07 quy định hệ thống đích chưa có CC-B. Đây là lỗi dữ liệu/tham chiếu trong tích hợp của ca, không phải căn cứ để cấp thêm quyền cho U-07, HR hoặc người lập lương.

Ví dụ hai lần “không ghi được” có thể có bản chất khác nhau:

| Tình huống | Nguyên nhân đã biết trong ca | Hướng xử lý đúng |
|---|---|---|
| INC-07 lúc 08:10 ngày 16/07 | U-07 thiếu phạm vi B ở quyền hiệu lực | Sửa đúng nguồn cấp scope B theo phê duyệt, giữ A bị chặn |
| MAP-07 | Đích thiếu mã CC-B | Đồng bộ/tạo dữ liệu chủ theo quy trình được duyệt, phát lại DC-07 có kiểm soát |

Không kết luận chỉ từ màu đỏ hoặc một thông báo chung. Phải đọc log của đúng actor/request và kiểm đối tượng đích. Nếu đích không có CC-B, việc gán role rộng cũng không làm CC-B trở thành dữ liệu chủ hợp lệ. Ngược lại, CC-B có tồn tại cũng không chứng minh U-07 được quyền ghi cho B.

### 13.2. Điều kiện mở chặn lương

Trong MAP-07, giữ NV-07 ở trạng thái chặn chốt lương cho tới khi:

1. CC-B có ở đích với dữ liệu đúng.
2. DC-07 được phát lại có kiểm soát.
3. Khoảng A 01/07–15/07 và B 16/07–31/08 đúng, không chồng hoặc thiếu ngày.
4. Không phát sinh nhân viên hoặc assignment trùng do phát lại.
5. HR và kế toán cùng xác nhận trước khi mở chặn.

Không hạch toán tạm toàn tháng cho CC-A để vượt lỗi. Không dùng tài khoản quản trị rộng để ghi một kết quả rồi coi là ca dương của U-07.

Sau sửa MAP-07, cần giữ các phép kiểm quyền:

- U-07 làm được nghiệp vụ B sau hiệu lực.
- U-07 vẫn không ghi được cho A.
- QL-A vẫn không sửa hồ sơ hiện tại NV-07.
- Việc phát lại không tạo bản ghi hoặc lương trùng.

Đây là hồi quy cho tác động của sửa tích hợp; không biến bài thành một lượt chạy lương bổ sung. Khi cần đối chiếu lương tháng 7, vẫn dùng L-07 đã xác định là 9.700.000, phân bổ CC-A 4.400.000 và CC-B 5.300.000.

## 14. Quy trình chạy một ca quyền và thu bằng chứng

### 14.1. Khóa điều kiện trước khi thao tác

Một ca âm chỉ có giá trị khi lệnh thử hợp lệ về nghiệp vụ, dữ liệu và trạng thái; nếu không, hệ thống có thể từ chối vì lý do khác trước khi kiểm quyền.

Ví dụ muốn chứng minh U-07 không có quyền ghi cho A vào 16/07, cần chọn loại yêu cầu và fixture có thể được xử lý nếu actor có quyền. Nếu cố tạo một yêu cầu thiếu trường bắt buộc, lỗi validation không chứng minh thiếu quyền A. Nếu giao dịch A không còn hợp lệ cho bất kỳ actor nào do cấu hình nghiệp vụ, phải chọn đối tượng kiểm soát khác hoặc dùng bằng chứng authorization đủ rõ thay vì gán nhãn lỗi quyền.

Mỗi ca ghi:

| Trường | Nội dung cần có |
|---|---|
| Mã ca | Nhận diện duy nhất và liên kết yêu cầu HR-07 |
| Môi trường | Tenant/client, product, edition/release, nhánh dữ liệu |
| Actor | Tài khoản trực tiếp; các vai trò kiểm thử đã map |
| Nguồn cấp quyền | Role/group, granted population, target population hoặc cơ chế đích |
| Thời điểm | Ngày giờ Việt Nam; as-of date và effective date nếu khác |
| Đối tượng | NV-07, request, workflow, payroll result, report hoặc chứng từ |
| Kênh | App, direct link, report/export hoặc API được triển khai |
| Tiền điều kiện | Dữ liệu tồn tại, trạng thái, phiên và phạm vi đã xác định |
| Kỳ vọng | Thao tác phải thành công hay bị từ chối; dữ liệu được thấy |
| Kết quả thực tế | Phản hồi, dữ liệu và trạng thái sau thao tác |
| Bằng chứng | Request/log/screenshot/file đã giảm dữ liệu nhạy cảm phù hợp |
| Kết luận | PASS/FAIL/BLOCKED và lý do |

PASS nghĩa là bằng chứng khớp kỳ vọng của ca. BLOCKED nghĩa là chưa đủ điều kiện để kết luận, chẳng hạn fixture không có hoặc ứng dụng đích chưa sẵn sàng. Không đổi BLOCKED thành PASS chỉ vì không nhìn thấy lỗi.

### 14.2. Thứ tự thực hiện

~~~text
1. Xác nhận nhánh dữ liệu, actor, role và phiên thử.
2. Đọc trạng thái ban đầu của đối tượng bằng quyền kiểm soát phù hợp.
3. Thực hiện ca dương cho quyền phải có.
4. Thực hiện ca âm cho quyền phải bị chặn.
5. Ghi phản hồi và nguồn bằng chứng của đúng request.
6. Đọc lại dữ liệu, trạng thái workflow và chứng từ liên quan.
7. Đối chiếu với kỳ vọng; ghi PASS/FAIL/BLOCKED.
8. Nếu sửa quyền, lưu phiên bản trước/sau và kiểm lại cả hai phía.
~~~

Không yêu cầu người kiểm thử lấy mật khẩu người khác. Dùng tài khoản thử được cấp hoặc cơ chế kiểm thử được tổ chức cho phép; kết quả cuối phải thể hiện quyền của actor cần kiểm, không chỉ quyền của quản trị viên.

Nếu dùng công cụ xem quyền hoặc proxy để hỗ trợ chẩn đoán, ghi rõ đây là bằng chứng hỗ trợ. Không thay toàn bộ ca đăng nhập và thao tác của U-07 bằng một lần admin mở hồ sơ được. Proxy và account trực tiếp có thể có điều kiện riêng; cần hiểu cơ chế đang dùng trước khi kết luận.

### 14.3. Đọc lại để phát hiện ghi một phần

Thông báo từ chối không bảo đảm không có side effect nếu quy trình có nhiều bước hoặc nhiều hệ thống. Sau ca âm, kiểm các đối tượng chịu tác động thực tế:

- Yêu cầu có bị tạo ở trạng thái nháp hoặc chờ duyệt không?
- Workflow có thêm bước, thay actor hoặc hoàn tất ngoài ý muốn không?
- Hồ sơ hiện tại/lịch sử có thêm dòng không?
- Payroll result hoặc chứng từ có thay đổi không?
- File chi có thêm dòng hoặc lần phát hành không?
- Message tích hợp có tạo đối tượng trùng không?

Dùng request ID, correlation ID hoặc mã nghiệp vụ hiện có để nối bằng chứng khi hệ thống cung cấp. Không bịa một trường log luôn tồn tại trong mọi sản phẩm.

Khi ca kiểm có ghi hợp lệ trên bản sao, ghi rõ thay đổi được mong đợi và trạng thái phục hồi theo quy trình môi trường thử. Không thực hiện lặp các giao dịch chi trả chỉ để chụp thêm ảnh.

### 14.4. Bảo quản bằng chứng theo quyền

Bộ bằng chứng quyền có thể tự chứa dữ liệu nhạy cảm: tên nhân viên, mức lương, tệp ngân hàng, URL có tham số hoặc token. Dùng dữ liệu giả của HR-07 và kho bằng chứng được quản lý; chỉ lưu thông tin cần để xác minh.

Ảnh đã che toàn bộ trường cần kiểm cũng không đủ chứng minh field permission. Có thể lưu bản đầy đủ trong nơi hạn chế truy cập và dùng bản đã giảm dữ liệu cho báo cáo rộng hơn. Ghi cách người có thẩm quyền kiểm tra bản gốc, không đưa credentials/token vào mẫu bàn giao.

## 15. Bộ ca kiểm thử tối thiểu cho HR-07

Bảng sau là thiết kế kỳ vọng. Các mốc tháng 7, tháng 8 và tháng 9 phải được tái hiện bằng trạng thái kiểm soát hoặc bằng chứng lịch sử phù hợp, không chỉ đổi bộ lọc ngày trên một tài khoản có quyền hiện tại.

| Mã ca | Actor, mốc và thao tác | Kỳ vọng | Bằng chứng quyết định |
|---|---|---|---|
| R01 | U-07, 15/07, tạo yêu cầu thuộc A | Thành công đúng scope | Request hợp lệ, actor và dữ liệu A |
| R02 | U-07, 15/07, tạo yêu cầu thuộc B | Bị từ chối | Lỗi quyền/scope có căn cứ; không tạo yêu cầu B |
| R03 | U-07, 15/07, tự duyệt công | Bị từ chối | Actor khởi tạo/duyệt và workflow chưa được tự duyệt |
| R04 | U-07, xem lương người khác | Không được xem | Đúng đối tượng có dữ liệu, không có field/result bị lộ |
| R05 | U-07, từ 16/07, tạo yêu cầu B | Thành công | Phiên đúng trạng thái, request B và đọc lại |
| R06 | U-07, từ 16/07, tạo yêu cầu A | Bị từ chối | Request âm hợp lệ, A không bị ghi |
| R07 | QL-B, duyệt công B thuộc trách nhiệm | Thành công | Đúng request, bước, actor và trạng thái sau duyệt |
| R08 | QL-A, sửa hồ sơ hiện tại NV-07 sau điều chuyển | Bị từ chối | Current record không đổi; scope hiệu lực được xác minh |
| R09 | Bản sao cố ý giữ role A, U-07 ghi A sau 16/07 | Tái hiện lỗi; sau sửa phải bị chặn | Nguồn grant A, trước/sau thu hồi và phiên mới |
| R10 | INC-07, 08:10 ngày 16/07 | Tile có nhưng thao tác B bị chặn | Thiếu scope B trong quyền hiệu lực của đúng actor |
| R11 | INC-07 sau sửa được duyệt, phiên mới 09:00 | B thành công, A vẫn bị chặn | Cả ca dương B và ca âm A cùng bằng chứng sửa |
| R12 | QL-A, xác nhận OT-07 cho công 14/07 | Đúng quyền xác nhận lịch sử | Ngày công, trách nhiệm gốc và audit xác nhận |
| R13 | QL-A sau xác nhận OT, thử sửa current NV-07 | Vẫn bị từ chối | Không cấp lại quyền quản lý hiện tại |
| R14 | Nhóm lương, 06/08, đọc OT-07 đã được HR duyệt | Đọc được trong scope | Trạng thái phê duyệt và dữ liệu đầu vào hồi tố |
| R15 | Người không có quyền, thử sửa trực tiếp L-07 | Bị từ chối | Quyền, trạng thái khóa và L-07 giữ nguyên |
| R16 | Người lập RET-07 đề xuất delta cho CC-B | Không chấp nhận phân bổ sai | Quy tắc gốc ngày công 14/07; delta đúng CC-A |
| R17 | PAY-LAP tự duyệt bảng hoặc phát hành lệnh chi | Bị từ chối | Actor, thao tác, trạng thái và không có chi mới |
| R18 | PAY-DUYET/kế toán/thủ quỹ/người duyệt chi theo đúng bước | Thành công trong quyền từng vai trò | Chuỗi actor và chứng từ/bằng chứng tương ứng |
| R19 | BI-A chạy report 31/07 | Chỉ tổng A=9 | Scope A, as-of date, không dữ liệu B |
| R20 | BI-AB chạy report 31/07 | A=9, B=8, tổng=17 | Đếm người khác nhau và phân công hiệu lực |
| R21 | BI-0 chạy report | Không dữ liệu được cấp | Dữ liệu tồn tại với user kiểm soát nhưng không lộ cho BI-0 |
| R22 | BI-A/BI-AB/BI-0 drill hoặc export lương cá nhân | Bị chặn/không trả dữ liệu bị cấm | Nội dung thực tế, không chỉ trạng thái nút |
| R23 | MAP-07, khi CC-B thiếu ở đích | Giữ chặn chốt lương | Log dữ liệu đích, trạng thái hold, không fallback A |
| R24 | MAP-07 sau sửa dữ liệu và HR+kế toán ký | Mở chặn đúng quy trình; quyền A/B vẫn đúng | Mapping, khoảng hiệu lực, xác nhận và hồi quy quyền |
| R25 | TV-07 từ 01/09, U-07 đăng nhập/giao dịch | Bị từ chối | Đúng nhánh, actor, thời điểm và ứng dụng |
| R26 | Vai trò lưu trữ đọc lịch sử NV-07 | Đọc được đúng scope | Lịch sử còn nguyên, không có quyền sửa ngoài thiết kế |
| R27 | BI-AB sau TV-07 trên bản sao | A=9, B=7, tổng=16 | Không trộn nhánh; NV-07 không còn trong active headcount |

R15 cần hai kết luận riêng khi có thể: quyền của actor và khóa kỳ. Nếu chỉ dùng một đối tượng đã khóa khiến mọi actor đều bị chặn, chưa đủ chứng minh phân quyền sửa của actor. Dùng đối tượng kiểm soát hoặc công cụ truy vết quyền thích hợp trong môi trường thử, đồng thời giữ nguyên yêu cầu không mở khóa/sửa L-07 thật của ca.

R16 là kiểm soát đúng nghiệp vụ/phân bổ, không tự động là kiểm quyền. Nó nằm trong bộ ca vì người có quyền thao tác vẫn có thể tạo đề xuất sai nghiệp vụ; cần ghi đúng loại thất bại.

R18 phải tách thành các ca theo actor và hành động thực tế. Một dòng gộp trong ma trận không có nghĩa một account được làm toàn bộ chuỗi.

## 16. Chẩn đoán khi kết quả khác kỳ vọng

### 16.1. Phân loại trước khi đổi cấu hình

| Quan sát | Điều cần kiểm trước | Không kết luận vội |
|---|---|---|
| Không thấy tile | Catalog/điều hướng, role UI, điều kiện xuất hiện | Mất tile đồng nghĩa backend đã chặn |
| Có tile nhưng không ghi được | Quyền service/app, action, scope, dữ liệu và trạng thái | Nhìn thấy tile đồng nghĩa đủ quyền |
| Không thấy NV-07 | Target population, trạng thái, ngày hiệu lực, filter, dữ liệu tồn tại | User không có quyền chỉ vì report rỗng |
| Được xem nhưng không được sửa | Entity/field/action, workflow và khóa | View phải bao gồm edit |
| QL-A còn sửa current sau 16/07 | Nguồn grant còn hiệu lực, group, role phụ, delegation | Xóa role có tên A duy nhất là đủ |
| Yêu cầu không tới đúng người duyệt | Rule xác định approver, thời điểm, bước, delegation | Mọi lỗi inbox đều là target population |
| Không ghi được CC-B | CC-B có ở đích không, mapping, auth trace | Phải cấp quyền rộng hơn |
| BI-A thấy tổng 17 | Scope tại query/model, grant rộng, context khi chạy | Chỉ cần thêm filter A ở giao diện |
| BI-A thấy A=9 nhưng export có lương | Quyền data source, field, export và report definition | Chart tổng hợp đã bảo vệ dữ liệu |
| Sau TV-07 app vẫn ghi được | Account mapping, truyền trạng thái, session và quyền tại đích | EC inactive chứng minh mọi đích đã bị chặn |

Một lỗi có thể có nhiều nguyên nhân. Ghi từng lớp có bằng chứng thay vì sửa đồng thời nhiều role, mapping và workflow rồi không biết điều gì làm kết quả đổi.

### 16.2. Truy nguồn quyền còn sót

Với RBP, dùng công cụ phù hợp để tìm quyền của user, target population và role đang cấp. Có thể đối chiếu user bị lỗi với một user kiểm soát đã xác định, nhưng không sao chép toàn bộ role của người đó.

Tham khảo [Role-Based Permissions Troubleshooting Tool](https://help.sap.com/docs/successfactors-platform/using-role-based-permissions/role-based-permissions-troubleshooting-tool?locale=en-US&version=LATEST). Công cụ hỗ trợ chẩn đoán EC RBP; kết quả không thay thế kiểm quyền trên payroll hoặc hệ thống kế toán đích.

Với vai trò A còn kế thừa, bản ghi sửa cần trả lời:

- Grant nào thực sự cho U-07 ghi A?
- Grant trực tiếp, group động, role khác hay cơ chế ủy quyền nào tạo ra quyền đó?
- Ai phê duyệt việc thu hồi đúng grant?
- Có nguồn nào khác vẫn cấp cùng quyền không?
- Sau khi cập nhật quyền và tạo phiên thử thích hợp, A đã bị chặn chưa?
- B vẫn làm được hay đã bị thu hồi nhầm?

Không chỉ đổi tên role hoặc bỏ một membership không liên quan. Quyền hiệu lực mới là thứ phải thay đổi.

### 16.3. Đối chiếu độc lập sau sửa

Một bản sửa quyền B có thể làm ca dương thành công nhưng để lại quyền A. Một lần thu hồi role A có thể đồng thời làm mất quyền B nếu role đang chứa nhiều scope. Bởi vậy mỗi thay đổi cần ít nhất cặp kiểm:

~~~text
Quyền cần giữ/cấp: vẫn thực hiện được.
Quyền cần thu hồi: thực sự bị từ chối.
Dữ liệu liên quan: không bị thay đổi ngoài dự kiến.
~~~

Với INC-07, dùng cặp B thành công/A bị chặn ở 09:00 sau sửa. Với lỗi role A kế thừa, giữ bằng chứng lần ghi A sai trên bản sao, nguồn grant đã thu hồi và lần ghi A bị chặn sau đó. Với TV-07, ghép U-07 bị chặn với vai trò lưu trữ đọc đúng lịch sử.

Không có một con số thời gian chờ áp dụng cho mọi hệ thống. Ghi thời điểm thay đổi, trạng thái cập nhật quyền/đồng bộ đã quan sát, cách làm mới phiên và thời điểm kiểm lại. Nếu quyền chưa hiệu lực, báo trạng thái thực tế thay vì chọn một khoảng chờ tùy ý rồi tự coi đã đồng bộ.

## 17. Bài thực hành độc lập

### 17.1. Đề bài

Dùng dữ liệu giả HR-07 tại NS01, giờ Việt Nam, tiền VND. Bỏ qua thuế và bảo hiểm. Không truy cập hệ thống thật bằng tài khoản của người khác.

NV-07 được tuyển ngày 01/07/2026 theo TD-07, account U-07. DC-07 duyệt 13/07, chuyển từ A/CC-A/QL-A sang B/CC-B/QL-B từ 00:00 ngày 16/07. Phân công A kết thúc 15/07, B trong phạm vi ca kết thúc 31/08. Nhập lại TD-07/DC-07 cùng mã và nội dung không tạo nhân viên hoặc phân công trùng.

Các yêu cầu quyền:

- Ngày 15/07 U-07 tạo yêu cầu A được; B, tự duyệt công và xem lương người khác bị chặn.
- Từ 16/07 U-07 tạo yêu cầu B được; A bị chặn. QL-B duyệt công B; QL-A không sửa hồ sơ hiện tại NV-07.
- Trên bản sao, cố ý giữ nguồn cấp quyền A sau điều chuyển để tái hiện lỗi; sau đó thu hồi đúng nguồn và kiểm lại với phiên mới.
- INC-07: 08:10 ngày 16/07 có tile nhưng thao tác B bị từ chối do thiếu scope B. Sau sửa được duyệt, phiên mới lúc 09:00 phải làm B được và vẫn bị chặn A.
- OT-07 bổ sung 2 giờ ngày 14/07; QL-A xác nhận 05/08, HR duyệt 06/08. L-07 đã khóa, không sửa trực tiếp; RET-07 là 150.000 vào CC-A trong tháng 8, không vào CC-B.
- PAY-LAP chỉ lập lương; không tự duyệt bảng hoặc phát hành lệnh chi. Các bước kiểm tra, ghi sổ, lập tệp và duyệt chi thuộc các vai trò độc lập như đã mô tả.
- BI-A chỉ thấy số người tổng hợp của A; BI-AB thấy A và B; BI-0 không dữ liệu. Cả ba không xem lương cá nhân qua chi tiết hoặc xuất tệp.
- Có 9 nhân viên nền ở A và 7 ở B; chỉ dùng đếm người, không chạy lương. NV-07 là một người với hai record phân công.
- TV-07 trên nhánh bản sao có hiệu lực 01/09: U-07 bị chặn đăng nhập và giao dịch; vai trò lưu trữ đọc lịch sử đúng phạm vi. Không chạy thêm lương.

L-07 là 9.700.000, trong đó CC-A 4.400.000 và CC-B 5.300.000. Đã ứng 1.000.000, tiền ròng CHI-07 là 8.700.000. RET-07/CHI-RET-07 thêm 150.000; phát lại OT hoặc bank message không tạo trùng. Các số này là mốc phát hiện thay đổi ngoài ý muốn khi kiểm quyền, không yêu cầu chạy lại bảng lương.

Nhiệm vụ:

1. Chọn ít nhất một ca dương và một ca âm cho U-07, quản lý, HR, người lập lương, người duyệt chi và nhóm BI. Ghi actor/action/object/scope/time/channel.
2. Với lỗi role A còn kế thừa, nêu bằng chứng cần có trước sửa, cách xác định nguồn grant và cặp ca sau sửa.
3. Chọn bằng chứng đủ để đóng INC-07. Nêu vì sao ảnh tile và một lần thao tác B thành công chưa đủ.
4. Thiết kế kiểm QL-A xác nhận OT lịch sử nhưng không sửa current NV-07; chỉ ra ai duyệt OT-07 theo dữ kiện.
5. Thiết kế ca PAY-LAP tự duyệt và ca người duyệt chi độc lập thực hiện bước được cấp. Nêu dữ liệu cần đọc lại.
6. Tính headcount ở 15/07, 16/07, 31/07 và sau TV-07. Nêu kết quả BI-A, BI-AB, BI-0 được thấy.
7. Đề xuất ca kiểm để phân biệt BI-0 không quyền với công ty thật sự có 0 người. Giải thích vì sao đếm dòng phân công có thể sai.
8. Nêu cách kiểm report không lộ lương qua drill/export, kể cả khi chart chỉ hiện số tổng hợp.
9. Trong MAP-07, CC-B chưa tồn tại ở đích. Nêu việc cần làm trước khi mở chặn lương và giải thích vì sao không cấp role rộng để “sửa”.
10. Thiết kế cặp ca sau TV-07: U-07 bị chặn và vai trò lưu trữ đọc được lịch sử. Chỉ rõ nhánh dữ liệu dùng để tính tổng 16 người.

Không ghi kết quả PASS giả lập như thể đã chạy tenant. Nếu chỉ lập kế hoạch, để actual result và evidence execution ở trạng thái chưa thực hiện.

### 17.2. Phần tự đối chiếu

**Câu 1 — một ma trận ngắn phải đủ phạm vi.** Ví dụ U-07 ngày 16/07 tạo yêu cầu B thành công, tạo yêu cầu A bị từ chối. QL-B duyệt công B đúng trách nhiệm; QL-A không sửa current NV-07. HR được xử lý OT-07 trong quyền của mình, không mặc định được duyệt thanh toán. PAY-LAP chuẩn bị lương được, tự duyệt bảng bị chặn. Người duyệt chi chỉ duyệt bước được ủy quyền trong phạm vi; không vì quyền duyệt mà tự có quyền sửa master bank hoặc dữ liệu lương. BI-A xem tổng A được nhưng không mở lương cá nhân.

Các quyền cụ thể ngoài đề phải được map từ thiết kế được phê duyệt; không tự bịa tài khoản hay grant có sẵn.

**Câu 2 — phải chứng minh quyền hiệu lực đổi.** Bằng chứng trước sửa gồm actor, request ghi A sau 16/07, thời điểm, nhánh bản sao, dữ liệu sau ghi và grant thực sự cấp A. Sau thu hồi đúng nguồn, dùng phiên mới hoặc cách làm mới được quy định, thử A bị chặn và B vẫn thành công. Kiểm các nguồn grant khác; chỉ xóa một role có tên gợi nhớ A chưa đủ.

**Câu 3 — INC-07 có cả trước và sau.** Cần ghi lúc 08:10: tile có, thao tác B bị từ chối và thiếu scope B. Cần thay đổi được duyệt, nguồn cấp quyền đã sửa, phiên mới 09:00, B thành công và A bị chặn. Ảnh tile chỉ chứng minh khả năng điều hướng. Một lần B thành công không loại trừ việc đã cấp quá rộng cho cả A.

**Câu 4 — tách trách nhiệm lịch sử và hiện tại.** QL-A xác nhận 2 giờ OT của ngày 14/07 thuộc giai đoạn A vào 05/08; HR duyệt 06/08. Không suy QL-A là approver cho DC-07 hoặc được sửa current NV-07. Nhóm lương đọc OT đã duyệt để xử lý RET-07. Ca âm sửa current vẫn bị chặn sau xác nhận; L-07 vẫn 9.700.000, RET-07 là 150.000 ở CC-A. Đề xuất CC-B bị từ chối vì phân bổ sai ngày công, không nhất thiết vì thiếu quyền.

**Câu 5 — actor và side effect quyết định.** Với PAY-LAP, dùng bảng/tệp ở trạng thái phù hợp để phép thử tự duyệt có ý nghĩa; quyền duyệt phải từ chối và không có trạng thái approved/released hoặc khoản chi mới. Người duyệt chi độc lập thực hiện bước được cấp trên bản sao kiểm soát; đối chiếu actor, trạng thái, file và bằng chứng ngân hàng thích hợp. Không đánh đồng file được tạo với tiền đã thanh toán.

**Câu 6 — kết quả đếm người.**

| Mốc | A | B | BI-A | BI-AB | BI-0 |
|---|---:|---:|---|---|---|
| 15/07 | 10 | 7 | Chỉ A=10 | A=10, B=7, tổng 17 | Không dữ liệu |
| 16/07 | 9 | 8 | Chỉ A=9 | A=9, B=8, tổng 17 | Không dữ liệu |
| 31/07 | 9 | 8 | Chỉ A=9 | A=9, B=8, tổng 17 | Không dữ liệu |
| Sau TV-07 trên bản sao | 9 | 7 | Chỉ A=9 | A=9, B=7, tổng 16 | Không dữ liệu |

Không cho BI-A thấy tổng toàn công ty 17 chỉ vì đó là số tổng hợp; phạm vi đề chỉ cho A.

**Câu 7 — không có dữ liệu được cấp khác số lượng bằng không.** Dùng cùng dataset/ngày báo cáo đã biết tồn tại 17 người với BI-AB để xác nhận tiền điều kiện. BI-0 không được trả dữ liệu theo quyền. Ghi rõ no-access/no-data theo hành vi hệ thống, không diễn giải thành “NS01 không có nhân viên”. NV-07 có hai dòng phân công nhưng chỉ một người; cần logic hiệu lực theo ngày và định danh người phù hợp, không dùng COUNT dòng thô của toàn bộ lịch sử.

**Câu 8 — kiểm quyền trên đường lấy dữ liệu.** Thử đổi/bỏ filter, drill, liên kết, export và report/schedule được triển khai. Xem nội dung file thực tế. Nếu export trả lương, ca thất bại dù chart ban đầu chỉ có headcount. Cần nguồn/query và quyền đáp ứng aggregate-only; giấu field ở layout không tự bảo vệ mọi kênh.

**Câu 9 — sửa dữ liệu chủ, giữ kiểm soát.** MAP-07 yêu cầu đồng bộ CC-B, phát lại DC-07 có kiểm soát, kiểm khoảng hiệu lực và không trùng. HR+kế toán xác nhận trước mở chặn. Không fallback toàn tháng A. Không đổi rộng quyền để che lỗi dữ liệu; sau sửa vẫn kiểm B được/A bị chặn.

**Câu 10 — hai actor, hai kỳ vọng.** Từ 01/09, thử đăng nhập mới và giao dịch tại các ứng dụng thuộc phạm vi với U-07: bị chặn. Kiểm cách xử lý phiên đã tồn tại theo kiến trúc. Với vai trò lưu trữ: đọc đúng lịch sử, không có quyền sửa hoặc xuất ngoài thiết kế. Tổng 16 thuộc nhánh bản sao đã áp TV-07, không thay kết quả 17 của nhánh chưa nghỉ việc.

## 18. Tiêu chí nghiệm thu và mẫu bàn giao

### 18.1. Khi nào đủ bằng chứng kỹ thuật

Chỉ kết luận phạm vi kiểm quyền đã đạt khi:

- Có ma trận được phê duyệt cho vai trò, hành động, trường/dữ liệu, thời điểm và kênh.
- Các actor thử được map rõ; không lấy quyền admin thay cho quyền người dùng.
- Ca dương chứng minh công việc cần thiết làm được.
- Ca âm dùng dữ liệu/trạng thái hợp lệ và chứng minh quyền vượt phạm vi bị chặn.
- Quyền A/B chuyển đúng mốc 16/07, kể cả nguồn grant A còn kế thừa.
- INC-07 có bằng chứng trước/sau và cặp B thành công/A bị chặn.
- QL-A xử lý trách nhiệm OT lịch sử mà không lấy lại quyền sửa hồ sơ hiện tại.
- PAY-LAP không tự duyệt lương hoặc phát hành lệnh chi; chuỗi duyệt/ghi sổ/chi có đúng actor.
- Report đúng headcount và đúng scope; không lộ lương cá nhân qua chi tiết hoặc xuất.
- TV-07 chặn U-07 và vẫn giữ truy cập lịch sử đúng quyền của vai trò lưu trữ.
- Đọc lại không thấy ghi một phần, nhân đôi hoặc thay đổi số liệu ngoài dự kiến.
- Mọi ca chưa chạy hoặc bị BLOCKED được ghi rõ, không trộn vào số PASS.

Việc một chức năng không được triển khai phải được ghi là ngoài phạm vi với căn cứ thiết kế. Không dùng “không áp dụng” để bỏ một kênh thực tế đang cung cấp cho người dùng.

### 18.2. Mẫu kết quả một ca

~~~text
TEST_ID:
YEU_CAU: HR-07 / nhánh và mốc liên quan
MOI_TRUONG_PRODUCT_RELEASE:
ACTOR_TRUC_TIEP:
ROLE_GROUP_GRANT_SOURCE:
TARGET_SCOPE:
APP_REPORT_CHANNEL:
DOI_TUONG_REQUEST:
THOI_DIEM_GIO_VIET_NAM:
AS_OF_EFFECTIVE_DATE:
TIEN_DIEU_KIEN:
THAO_TAC:
KY_VONG:
KET_QUA_THUC_TE: CHUA_THUC_HIEN
BANG_CHUNG:
DOC_LAI_DU_LIEU_TRANG_THAI:
KET_LUAN: CHUA_THUC_HIEN
DEFECT_CHANGE_REFERENCE:
CA_DUONG_CA_AM_LIEN_QUAN:
NGUOI_THUC_HIEN_NGUOI_DOI_CHIEU:
~~~

Khi chạy thực tế, điền phản hồi đúng quan sát và liên kết tới bằng chứng được bảo vệ. Không để nguyên một giá trị PASS mẫu trong tài liệu rồi dùng nó như xác nhận hệ thống.

### 18.3. Mẫu bàn giao lỗi quyền

~~~text
DEFECT_ID:
YEU_CAU_BI_VI_PHAM:
ACTOR_VA_SCOPE_MONG_DOI:
HANH_DONG_VA_DOI_TUONG:
MOI_TRUONG_THOI_DIEM:
BUOC_TAI_HIEN:
KY_VONG:
THUC_TE:
BANG_CHUNG_REQUEST_LOG_READBACK:
PHAN_LOAI: AUTHORIZATION / SCOPE / WORKFLOW / DATA /
            REPLICATION / LOCK / REPORT_DESIGN / CHUA_XAC_DINH
NGUON_GRANT_HOAC_NGUYEN_NHAN_DA_XAC_MINH:
THAY_DOI_DUOC_PHE_DUYET:
KET_QUA_KIEM_LAI_CA_DUONG:
KET_QUA_KIEM_LAI_CA_AM:
ANH_HUONG_DU_LIEU_VA_SO_LIEU:
VIEC_CON_MO:
~~~

Bộ bàn giao cần làm rõ điều gì đã được chứng minh, bằng actor và request nào, ở phiên bản quyền nào. Nội dung bài cung cấp kế hoạch và kết quả kỳ vọng cho HR-07; chỉ nhật ký thực thi có bằng chứng mới xác nhận hệ thống cụ thể đã đạt.
