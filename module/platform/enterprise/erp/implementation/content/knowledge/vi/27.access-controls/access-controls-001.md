# Thiết kế role theo công việc và phạm vi đơn vị

## 1. Mục tiêu và bối cảnh triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, phân quyền là một phần của thiết kế quy trình, cấu trúc tổ chức, kiểm soát nội bộ, kiểm thử và chuyển đổi vận hành. ERP lưu dữ liệu tài chính và vận hành liên kết giữa nhiều phòng ban; một quyền truy cập quá rộng có thể khiến người dùng xem dữ liệu ngoài trách nhiệm, tạo giao dịch sai hoặc tự thực hiện và phê duyệt cùng một nghiệp vụ.

Thiết kế role cần trả lời hai câu hỏi riêng:

- **Người dùng được làm gì?** Ví dụ tạo yêu cầu mua hàng, lập PO, nhận hàng, nhập hóa đơn, ghi sổ, duyệt thanh toán hoặc xem báo cáo.
- **Người dùng được làm trên phạm vi nào?** Ví dụ pháp nhân nào, đơn vị kinh doanh nào, nhà máy nào, kho nào, tổ chức mua hàng nào hoặc cost center nào.

Role theo công việc xác định tập chức năng; phạm vi đơn vị giới hạn dữ liệu và đối tượng mà chức năng đó áp dụng. Kết hợp hai yếu tố này giúp một nhân viên AP làm công việc giống nhau ở hai pháp nhân nhưng chỉ truy cập dữ liệu của pháp nhân được giao.

Sau bài này, người học có thể:

1. Phân tích công việc và nhiệm vụ để hình thành business role.
2. Tách quyền chức năng khỏi phạm vi tổ chức.
3. Thiết kế role theo nguyên tắc quyền tối thiểu và phân tách nhiệm vụ.
4. Xây dựng ma trận role–permission–organization scope.
5. Quản lý yêu cầu, phê duyệt, cấp, thay đổi, thu hồi và rà soát quyền.
6. Kiểm thử cả trường hợp được phép và trường hợp phải bị từ chối.

## 2. Các khái niệm nền tảng

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| User/identity | Danh tính cá nhân hoặc tài khoản dịch vụ được xác thực. | Nhân viên kế toán hoặc service account tích hợp. |
| Job function | Công việc thực tế người dùng chịu trách nhiệm. | Nhân viên AP, thủ kho, chuyên viên mua hàng. |
| Task | Hành động cụ thể trong quy trình. | Tạo PO, ghi nhận receipt, nhập invoice. |
| Permission/privilege | Quyền thực hiện một hành động trên tài nguyên. | Read, create, change, post, approve, release. |
| Business role | Tập quyền phục vụ một công việc hoặc trách nhiệm nghiệp vụ. | AP Invoice Processor. |
| Technical role | Cấu hình quyền trong nền tảng ERP/IAM để thực thi business role. | Role chứa menu, authorization object, API scope hoặc data access rule. |
| Organizational scope | Giá trị tổ chức giới hạn nơi quyền được áp dụng. | Legal entity CT09, warehouse WH01. |
| Role assignment | Việc gán role và phạm vi cho một identity. | User A nhận AP Processor tại CT09. |
| SoD constraint | Quy tắc ngăn một identity nắm các quyền xung đột. | Không vừa tạo nhà cung cấp vừa duyệt thay đổi tài khoản ngân hàng. |

Không nên đồng nhất job title với role. Hai người cùng chức danh có thể làm công việc khác nhau; một người có thể kiêm nhiều nhiệm vụ; và một nhiệm vụ có thể được nhiều chức danh thực hiện. Role phải dựa trên công việc, quy trình và trách nhiệm thực tế đã được chủ nghiệp vụ xác nhận.

## 3. Mô hình phân quyền: chức năng và phạm vi tổ chức

### 3.1. Hai trục thiết kế

**Trục chức năng** xác định người dùng có thể thực hiện thao tác nào:

- Xem, tìm kiếm và xuất báo cáo.
- Tạo, sửa, gửi duyệt và hủy bản nháp.
- Phê duyệt, từ chối, release hoặc ghi sổ.
- Quản lý danh mục hoặc cấu hình.
- Chạy job, xử lý lỗi hoặc quản trị tích hợp.

**Trục phạm vi** xác định quyền đó áp dụng ở đâu:

- Pháp nhân/company code.
- Business unit/division.
- Nhà máy/site.
- Kho/storage location/bin.
- Tổ chức mua hàng/purchasing organization.
- Tổ chức bán hàng/sales organization.
- Controlling area, cost center, profit center.
- Ledger, chart of accounts hoặc phạm vi dữ liệu tài chính.

Một assignment có thể được biểu diễn:

\[
\text{Effective access}
=\text{Business role}
\cap\text{Permission set}
\cap\text{Organizational scope}
\]

Đây là mô hình khái niệm. Cách ERP hiện thực có thể dùng role, profile, data policy, organizational value, access group hoặc security attribute.

### 3.2. Ví dụ cùng công việc, khác phạm vi

Hai nhân viên cùng làm AP invoice processing:

| Identity | Business role | Phạm vi |
|---|---|---|
| User A | AP Invoice Processor | CT09 |
| User B | AP Invoice Processor | CT12 |

Hai người có thể dùng cùng một role template nhưng chỉ nhìn thấy và xử lý chứng từ của pháp nhân được cấp. Nếu User A được giao thêm CT12 để hỗ trợ tạm thời, assignment phải có lý do, thời hạn và phê duyệt riêng.

### 3.3. Không dùng role để thay thế mọi điều kiện nghiệp vụ

Một người có role tạo PO vẫn có thể bị workflow từ chối vì vượt hạn mức, thiếu ngân sách, vendor bị khóa hoặc yêu cầu chưa đủ chứng từ. Role trả lời người đó có quyền chức năng hay không; workflow/business rule kiểm tra giao dịch có đủ điều kiện để đi tiếp hay không. Hai lớp kiểm soát cần phối hợp.

## 4. Bắt đầu từ công việc và quy trình

Không thiết kế role bằng cách liệt kê menu ERP rồi gán cho phòng ban. Hãy bắt đầu từ nhiệm vụ và trách nhiệm trong quy trình.

### 4.1. Thu thập đầu vào

- Sơ đồ tổ chức và danh sách pháp nhân/đơn vị.
- Quy trình hiện tại và quy trình đích (to-be).
- Job description và nhiệm vụ thực tế.
- RACI hoặc ma trận trách nhiệm.
- Quy chế phê duyệt và delegation of authority.
- Chính sách bảo mật, phân loại dữ liệu và kiểm soát nội bộ.
- Danh mục giao dịch, báo cáo và master data.
- Các yêu cầu tích hợp, tài khoản dịch vụ và quyền kỹ thuật.

### 4.2. Phân rã công việc thành task

Với mỗi quy trình, ghi:

1. Trigger và đầu vào.
2. Người khởi tạo.
3. Người kiểm tra.
4. Người phê duyệt/release.
5. Người thực hiện ghi nhận.
6. Người đối soát và giám sát.
7. Dữ liệu và phạm vi tổ chức được sử dụng.
8. Điều kiện, hạn mức và ngoại lệ.

### 4.3. Ví dụ phân rã Procure-to-Pay

| Task | Vai trò công việc | Quyền cần xem xét |
|---|---|---|
| Tạo yêu cầu mua | Requester | Create/change requisition của đơn vị mình. |
| Duyệt yêu cầu | Requisition Approver | Approve/reject trong hạn mức và phạm vi. |
| Tạo PO | Buyer | Create/change PO thuộc purchasing organization được giao. |
| Duyệt PO | PO Approver | Release PO theo hạn mức. |
| Nhận hàng | Warehouse Receiver | Post goods receipt cho kho được giao. |
| Nhập hóa đơn | AP Processor | Create/validate supplier invoice. |
| Duyệt ngoại lệ hóa đơn | AP Supervisor | Resolve exception hoặc approve trong giới hạn. |
| Ghi sổ/thanh toán | AP/Finance theo thiết kế | Post invoice, prepare payment hoặc release payment tách biệt. |
| Đối soát | Finance Controller | View/reconcile và xử lý chênh lệch theo quyền. |

Đây là ví dụ tham khảo; một số doanh nghiệp tách nhiệm vụ sâu hơn hoặc dùng workflow tự động. Phải xác nhận với process owner và kiểm soát nội bộ trước khi cấu hình.

## 5. Thiết kế business role

### 5.1. Tiêu chí nhóm task thành role

Nhóm các task khi chúng:

- Thuộc cùng một công việc hoặc trách nhiệm nghiệp vụ.
- Có cùng phạm vi dữ liệu và mức nhạy cảm.
- Không tạo xung đột SoD khi được gán cho cùng một identity.
- Có vòng đời và người quản lý role tương tự.
- Có thể mô tả rõ mục đích và điều kiện cấp.

Tách role khi nhiệm vụ có mức rủi ro khác nhau, cần người phê duyệt khác nhau hoặc chỉ một số người được phép thực hiện. Ví dụ, quyền nhập hóa đơn nên tách khỏi quyền release payment nếu quy chế yêu cầu.

### 5.2. Quy ước đặt tên

Tên role nên thể hiện miền nghiệp vụ và công việc, ví dụ:

- P2P_Requester
- P2P_Buyer
- P2P_PO_Approver
- INV_Warehouse_Receiver
- FIN_AP_Invoice_Processor
- FIN_Payment_Approver
- MD_Supplier_Data_Steward
- ERP_Integration_Monitor

Tên trên chỉ minh họa. Chuẩn đặt tên thực tế nên thống nhất prefix, domain, job function, cấp quyền và loại role. Không nhúng tên nhân viên hoặc phạm vi cá nhân vào role template dùng chung.

### 5.3. Role cơ sở và role tổng hợp

Có thể tổ chức:

- **Business role:** mô tả công việc người dùng hiểu được.
- **Technical/atomic role:** chứa quyền chi tiết được ERP thực thi.
- **Composite role/package:** kết hợp các role nhỏ theo nhu cầu được duyệt.
- **Derived role:** dùng chung cấu trúc quyền nhưng gán giá trị tổ chức khác nhau nếu nền tảng hỗ trợ.

Không tạo role tổng hợp quá rộng chỉ để giảm số lượng assignment. Mỗi role con cần có owner, phạm vi, quyền và SoD rõ ràng.

## 6. Thiết kế organizational scope

### 6.1. Xác định chiều tổ chức theo quy trình

Không phải mọi role cần mọi chiều. Chọn chiều có ý nghĩa kiểm soát đối với dữ liệu và nghiệp vụ:

| Miền ERP | Chiều tổ chức có thể cần |
|---|---|
| General Ledger/AP/AR | Legal entity/company code, ledger, chart of accounts, business unit. |
| Procurement | Purchasing organization, purchasing group, company code, plant. |
| Sales | Sales organization, distribution channel, division, company code. |
| Inventory/Warehouse | Plant, storage location, warehouse, bin, stock owner/status. |
| Manufacturing | Plant, production area, work center, planner group. |
| Controlling | Controlling area, cost center, profit center, internal order. |
| HR | Legal entity, personnel area/subarea, department; hạn chế theo loại dữ liệu. |
| Reporting | Entity, business unit, cost center, data classification và row-level filter. |

Chiều cụ thể phụ thuộc mô hình tổ chức và cấu hình ERP được chọn. Cần dùng đúng data dictionary và security model của nền tảng.

### 6.2. Phạm vi đơn vị không luôn kế thừa tự động

Một role được cấp ở company code không mặc nhiên có nghĩa được truy cập mọi plant, warehouse, purchasing organization hoặc cost center trực thuộc. Chỉ cho phép kế thừa khi security design và nền tảng xác định rõ quan hệ đó. Kiểm thử phải chứng minh phạm vi hiệu lực, không dựa vào giả định từ sơ đồ tổ chức.

### 6.3. Phạm vi cụ thể, nhiều phạm vi và wildcard

- Ưu tiên giá trị tổ chức cụ thể.
- Nhiều đơn vị được cấp phải liệt kê hoặc nhóm qua cấu trúc được quản trị.
- Wildcard hoặc “all entities” chỉ dùng khi có nhu cầu quản trị rõ, phê duyệt cấp phù hợp và kiểm tra rủi ro.
- Không dùng giá trị rỗng như một cách ngầm mở rộng quyền; phải hiểu cách ERP diễn giải trường rỗng.
- Phạm vi tạm thời cần ngày bắt đầu/kết thúc và tự động thu hồi nếu nền tảng hỗ trợ.

### 6.4. Ví dụ role template với phạm vi

| Role | Permission set | Organizational scope |
|---|---|---|
| AP Invoice Processor | Xem, tạo, sửa nháp, validate invoice; không release payment. | Company code được giao. |
| Warehouse Receiver | Xem inbound delivery, post goods receipt, tra cứu tồn. | Plant và storage location được giao. |
| Buyer | Tạo/sửa PO, xem vendor và requisition. | Purchasing organization, purchasing group và plant được giao. |
| Cost Center Viewer | Xem báo cáo chi phí, không sửa master hoặc post journal. | Cost center/controlling area được giao. |
| Supplier Data Steward | Tạo/sửa đề xuất master, kiểm tra trùng; không tự duyệt thay đổi nhạy cảm. | Miền supplier và legal entity được giao. |

## 7. Thiết kế quyền chi tiết và nguyên tắc least privilege

### 7.1. Quyền theo hành động

Một role cần xác định quyền ở mức đủ chi tiết:

- Read/display.
- Create.
- Change/update.
- Delete/cancel (nếu được phép).
- Submit/release/approve.
- Post/execute.
- Export/download.
- Admin/configure.

Không gộp “full access” nếu công việc chỉ cần đọc và tạo nháp. Quyền delete, post, approve, export và administer thường có tác động cao, cần được xem xét riêng.

### 7.2. Least privilege

Chỉ cấp quyền cần cho nhiệm vụ, đúng dữ liệu, đúng thời gian và đúng môi trường. Khi một người cần thêm quyền:

1. Ghi nhiệm vụ cụ thể không thể hoàn thành với role hiện tại.
2. Xác định permission tối thiểu cần bổ sung.
3. Kiểm tra SoD và phạm vi tổ chức.
4. Xin owner/approver phê duyệt.
5. Cấp quyền có thời hạn nếu nhu cầu tạm thời.
6. Kiểm thử quyền được cấp và quyền vẫn phải bị từ chối.

### 7.3. Quyền xem cũng cần giới hạn

Không chỉ quyền ghi mới có rủi ro. Dữ liệu lương, tài khoản ngân hàng, giá mua, thông tin thuế, khách hàng và dữ liệu cá nhân có thể nhạy cảm. Cần kiểm tra row-level/field-level security, export, download, API và báo cáo, không chỉ màn hình giao dịch.

## 8. Phân tách nhiệm vụ (Segregation of Duties — SoD)

SoD ngăn một người nắm các quyền xung đột có thể tạo cơ hội gian lận hoặc che giấu sai sót.

### 8.1. Xung đột thường gặp

| Miền | Cặp quyền xung đột ví dụ | Rủi ro |
|---|---|---|
| Supplier | Tạo/sửa supplier và duyệt thay đổi supplier nhạy cảm. | Tạo đối tác giả hoặc thay tài khoản nhận tiền. |
| Procure-to-Pay | Tạo PO và release chính PO đó. | Tự cam kết chi tiêu. |
| Warehouse | Tạo movement/adjustment và phê duyệt điều chỉnh liên quan. | Tự thay đổi tồn để che thất thoát. |
| AP | Nhập hóa đơn và release payment. | Tạo và thanh toán hóa đơn không hợp lệ. |
| AR | Tạo customer credit note và duyệt credit note. | Tự giảm công nợ phải thu. |
| GL | Tạo journal và duyệt/post journal trọng yếu. | Tự ghi nhận bút toán không phù hợp. |
| IAM | Cấp quyền cho người khác và tự phê duyệt quyền đó. | Tự mở rộng quyền trái kiểm soát. |

Ma trận xung đột phải dựa trên rủi ro và quy trình thực tế; không phải mọi cặp thao tác đều tự động là xung đột trong mọi doanh nghiệp.

### 8.2. Kiểm tra SoD ở cấp identity

SoD phải tính tổng tất cả role được gán cho một người, bao gồm:

- Role trực tiếp và role qua group/composite.
- Phạm vi nhiều pháp nhân hoặc đơn vị.
- Quyền tạm thời và emergency access.
- Quyền qua API, service account hoặc công cụ ngoài ERP khi có thể kết hợp thành một luồng rủi ro.

Không chỉ kiểm tra từng role riêng lẻ. Hai role nhìn riêng có thể hợp lệ nhưng khi gán cùng một người lại tạo xung đột.

### 8.3. Xử lý xung đột

Ưu tiên loại bỏ xung đột bằng cách tách role hoặc đổi phân công. Nếu có lý do vận hành không thể tránh, chỉ cho phép theo quy trình exception:

1. Mô tả xung đột và lý do không thể tách.
2. Đánh giá xác suất/tác động và giao dịch có thể bị ảnh hưởng.
3. Đề xuất kiểm soát bù, ví dụ reviewer độc lập hoặc báo cáo giám sát.
4. Xin cấp có thẩm quyền chấp thuận theo policy.
5. Đặt thời hạn, người giám sát và tần suất rà soát.
6. Thu hồi exception khi hết nhu cầu và lưu bằng chứng.

Không coi việc ghi nhận một SoD conflict trên báo cáo là đã kiểm soát được rủi ro.

## 9. Ma trận role–permission–scope và hồ sơ role

### 9.1. Ma trận thiết kế

Một ma trận role cần ít nhất:

| Thuộc tính | Nội dung |
|---|---|
| Role ID/name | Mã và tên role duy nhất. |
| Business purpose | Mục đích công việc. |
| Job function | Nhóm công việc được phục vụ. |
| Task/process | Nhiệm vụ và quy trình liên quan. |
| Permission | Hành động và tài nguyên được phép. |
| Organizational scope | Chiều và giá trị tổ chức được phép. |
| Data classification | Mức nhạy cảm dữ liệu có thể truy cập. |
| SoD rules | Xung đột cần kiểm tra. |
| Role owner | Chủ nghiệp vụ chịu trách nhiệm. |
| Approver | Người/cấp có thẩm quyền phê duyệt role. |
| Eligibility | Điều kiện người dùng được nhận role. |
| Duration | Thời hạn hoặc điều kiện kết thúc. |
| Test evidence | Positive/negative test và kết quả. |
| Version/status | Phiên bản, trạng thái và ngày hiệu lực. |

### 9.2. Ví dụ ma trận role

| Role | Task chính | Quyền | Scope mẫu | SoD cần kiểm tra |
|---|---|---|---|---|
| P2P_Requester | Tạo requisition | Create/change/submit requisition | Cost center/đơn vị của người yêu cầu | Không tự duyệt vượt thẩm quyền. |
| P2P_Buyer | Xử lý PO | Create/change PO, xem vendor | Purchasing org/plant được giao | Không release PO do chính mình tạo nếu policy cấm. |
| P2P_PO_Approver | Duyệt PO | Release/reject PO | Purchasing org, hạn mức và pháp nhân được giao | Không có quyền tạo/chỉnh PO tương ứng. |
| INV_Warehouse_Receiver | Nhận hàng | Post goods receipt, xem delivery | Plant/storage location được giao | Tách quyền điều chỉnh kiểm kê trọng yếu. |
| FIN_AP_Invoice_Processor | Nhập hóa đơn | Create/change/validate invoice | Company code được giao | Không release payment nếu SoD yêu cầu tách. |
| FIN_Payment_Approver | Duyệt thanh toán | Review/release payment | Company code, bank account và hạn mức được giao | Không tạo/điều chỉnh supplier bank detail. |
| MD_Supplier_Data_Steward | Quản lý đề xuất supplier | Create/change proposal, duplicate check | Supplier domain/legal entity được giao | Không tự approve thay đổi nhạy cảm. |

Các role và quyền trong bảng là mô hình minh họa. Tên authorization object, transaction, API scope và cấu hình thực tế phụ thuộc nền tảng ERP.

### 9.3. Role catalogue

Role catalogue là nơi quản lý danh sách role chuẩn, mục đích, owner, quyền, scope, SoD, phiên bản và trạng thái. Catalogue giúp tránh tạo role trùng tên hoặc role riêng cho từng nhân viên mà không có lý do. Mọi role mới hoặc thay đổi quyền cần có change record và kiểm thử tác động.

## 10. Cấp quyền và vòng đời identity

Quyền cần đi theo vòng đời nhân sự và thay đổi công việc:

### 10.1. Joiner — nhân sự mới

1. HR/manager xác nhận nhân sự, vị trí, đơn vị và ngày bắt đầu.
2. Manager chọn job function từ role catalogue.
3. Hệ thống đề xuất role phù hợp theo công việc và scope.
4. Role owner/approver xác nhận quyền nhạy cảm và phạm vi.
5. IAM kiểm tra SoD, eligibility và điều kiện cấp.
6. Provisioning cấp quyền và ghi audit.
7. User/manager xác nhận truy cập đúng, không vượt scope.

### 10.2. Mover — thay đổi công việc/đơn vị

- Xác định role cũ không còn cần thiết.
- Xác định role mới theo nhiệm vụ và tổ chức mới.
- Kiểm tra xung đột giữa role cũ và role mới.
- Thay đổi scope theo pháp nhân, plant, kho hoặc cost center.
- Thu hồi quyền cũ đúng thời điểm, tránh tích lũy quyền.
- Kiểm thử lại truy cập dữ liệu cũ và mới.

Không chỉ thêm role mới khi nhân viên chuyển đơn vị. Nếu giữ lại quyền cũ, người dùng có thể tiếp tục xem hoặc sửa dữ liệu ngoài trách nhiệm.

### 10.3. Leaver — nghỉ việc/kết thúc hợp đồng

- Khóa/disable identity theo quy trình và thời điểm hiệu lực.
- Thu hồi role trực tiếp, group, token, API key và quyền truy cập liên quan.
- Xử lý session, refresh token, certificate và tài khoản dùng chung.
- Chuyển giao workflow, chứng từ đang chờ và quyền sở hữu báo cáo/job.
- Lưu audit theo retention policy.
- Kiểm tra tài khoản không còn đăng nhập hoặc gọi API.

### 10.4. Tài khoản dịch vụ

Service account phải có owner, mục đích, hệ thống sử dụng, scope, secret/certificate rotation, hạn rà soát và quy trình thu hồi. Không dùng tài khoản cá nhân cho tích hợp chạy nền; không dùng một service account toàn quyền cho nhiều interface nếu có thể tách theo nhiệm vụ.

## 11. Phê duyệt, cấp quyền và rà soát định kỳ

### 11.1. Luồng phê duyệt

Một yêu cầu cấp role nên có:

- Người yêu cầu và người dùng nhận quyền.
- Công việc, task và lý do nghiệp vụ.
- Role ID, permission và organizational scope.
- Ngày bắt đầu/kết thúc nếu tạm thời.
- Kết quả SoD và rủi ro phát hiện.
- Owner/approver và bằng chứng chấp thuận.
- Kết quả provisioning và kiểm tra sau cấp.

Người dùng không tự phê duyệt yêu cầu quyền của chính mình. Admin kỹ thuật chỉ cấp theo phê duyệt hợp lệ; không tự diễn giải yêu cầu để mở rộng quyền.

### 11.2. Rà soát quyền định kỳ

Data/process owner và manager cần xác nhận:

- Người dùng còn làm công việc tương ứng không?
- Role có còn cần thiết không?
- Scope có rộng hơn đơn vị hiện tại không?
- Có quyền nhạy cảm, SoD conflict hoặc exception hết hạn không?
- Có role không dùng, quyền tạm thời quá hạn hoặc tài khoản không hoạt động không?
- Quyền truy cập dữ liệu cá nhân/tài chính có đúng mục đích không?

Tần suất phụ thuộc rủi ro và policy; quyền quản trị, tài chính và dữ liệu nhạy cảm thường cần rà soát thường xuyên hơn quyền đọc thông tin phổ thông.

### 11.3. Bằng chứng review

Lưu campaign ID, danh sách identity/role/scope, người review, quyết định retain/revoke/modify, lý do, thời điểm và bằng chứng thực thi. Không coi email nhắc review là bằng chứng quyền đã được rà soát.

## 12. Emergency access và quyền đặc biệt

Emergency/firefighter access chỉ dùng cho sự cố hoặc công việc khẩn cấp khi role thường không đủ. Cần:

- Lý do, ticket/incident và thời hạn.
- Phạm vi quyền tối thiểu cho tình huống.
- Approver độc lập theo policy.
- Ghi log đầy đủ mọi thao tác.
- Reviewer hậu kiểm sau khi kết thúc.
- Thu hồi quyền/token và xác nhận không còn phiên hoạt động.

Quyền admin, security configuration, user provisioning, role maintenance và audit log access cần được tách riêng. Không gộp quyền quản trị kỹ thuật với quyền phê duyệt nghiệp vụ nếu không có kiểm soát được duyệt.

## 13. Kiểm thử role và organizational scope

Kiểm thử phải xác nhận cả quyền được cấp và quyền bị chặn. Một role không thể được nghiệm thu chỉ vì user đăng nhập thành công.

### 13.1. Nhóm kiểm thử

- **Positive test:** user thực hiện được task hợp lệ trong scope được cấp.
- **Negative test:** user bị từ chối khi task ngoài quyền.
- **Scope test:** user không đọc/sửa dữ liệu ngoài pháp nhân, kho hoặc đơn vị.
- **SoD test:** tổ hợp role xung đột bị phát hiện/chặn hoặc đi qua exception đã duyệt.
- **Workflow test:** approver đúng cấp, đúng hạn mức và không tự duyệt giao dịch của mình.
- **Field/row security test:** trường nhạy cảm và bản ghi ngoài phạm vi bị che/chặn.
- **API/service test:** token/service identity chỉ có scope cần thiết.
- **Lifecycle test:** mover/leaver làm quyền cũ bị thu hồi đúng thời điểm.
- **Audit test:** cấp, sửa, sử dụng và thu hồi quyền đều có log.

### 13.2. Test case minh họa

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| AC-01 | AP Processor của CT09 xem invoice CT09. | Được phép theo role và scope. |
| AC-02 | AP Processor CT09 xem invoice CT12. | Bị từ chối hoặc không hiển thị dữ liệu CT12. |
| AC-03 | AP Processor tạo invoice trong CT09. | Được phép nếu dữ liệu và workflow hợp lệ. |
| AC-04 | AP Processor release payment. | Bị từ chối nếu role không có quyền này. |
| AC-05 | Buyer tạo PO trong purchasing org được giao. | Được phép. |
| AC-06 | Buyer truy cập purchasing org ngoài scope. | Bị từ chối. |
| AC-07 | User nhận đồng thời quyền tạo và duyệt PO xung đột. | SoD engine phát hiện và chặn hoặc yêu cầu exception. |
| AC-08 | Warehouse Receiver post receipt ở storage location được giao. | Được phép. |
| AC-09 | Warehouse Receiver điều chỉnh tồn tại kho ngoài scope. | Bị từ chối. |
| AC-10 | User chuyển từ CT09 sang CT12. | Role/scope CT09 được thu hồi theo thời điểm; CT12 được cấp sau phê duyệt. |
| AC-11 | Nhân viên nghỉ việc. | Identity và credential bị disable/thu hồi theo SLA. |
| AC-12 | Emergency role hết hạn. | Quyền bị thu hồi và thao tác được hậu kiểm. |
| AC-13 | Service account gọi API ngoài scope. | API trả lỗi authorization và không có side effect. |
| AC-14 | User export báo cáo chứa dữ liệu nhạy cảm. | Chỉ được phép theo quyền export và data classification. |

### 13.3. Bằng chứng test

Mỗi test lưu user/test identity, role, scope, environment, dữ liệu thử, bước thực hiện, expected/actual, ảnh/log đã che thông tin nhạy cảm, thời gian, tester và reviewer. Negative test cần bằng chứng rõ ràng rằng dữ liệu không bị trả về và không có side effect.

## 14. Triển khai role vào ERP và quản lý thay đổi

### 14.1. Các bước triển khai

1. Hoàn thiện job/task inventory và role catalogue.
2. Xác nhận organizational model và giá trị scope.
3. Xây dựng role matrix, permission mapping và SoD rules.
4. Review với process owner, data owner, security và internal control.
5. Cấu hình role ở DEV; kiểm tra authorization detail.
6. Kiểm thử unit/security và negative scope.
7. Promote qua SIT/UAT theo change process.
8. Chạy user acceptance và rà soát SoD.
9. Tạo user-role assignment theo danh sách được duyệt.
10. Kiểm tra provisioning, runtime access và audit.
11. Đưa vào production theo cutover plan và theo dõi sau go-live.

### 14.2. Quản lý thay đổi role

Mọi thay đổi quyền cần ghi:

- Role ID và version trước/sau.
- Permission hoặc scope được thêm, sửa, bỏ.
- Lý do nghiệp vụ và người yêu cầu.
- Ảnh hưởng SoD và user đang được gán role.
- Owner/approver và ngày hiệu lực.
- Test case cần chạy lại.
- Kế hoạch rollback nếu thay đổi gây cấp quyền sai.

Không sửa trực tiếp role production ngoài change procedure. Khi role template thay đổi, cần đánh giá toàn bộ identity đang dùng role đó và các derived/composite role liên quan.

## 15. Ví dụ thực hành: thiết kế role cho AP ở hai pháp nhân

**Bối cảnh giả định:** Doanh nghiệp có hai pháp nhân CT09 và CT12. Cả hai có nhóm AP xử lý hóa đơn nhà cung cấp. Chính sách yêu cầu người nhập hóa đơn không được tự release payment; thay đổi thông tin tài khoản ngân hàng của supplier phải có xác minh và phê duyệt riêng.

### 15.1. Role catalogue

| Role | Công việc | Quyền chức năng | Scope |
|---|---|---|---|
| FIN_AP_Invoice_Processor | Nhận và xử lý invoice | Xem, tạo, sửa nháp, validate, submit | Company code được giao |
| FIN_AP_Supervisor | Giám sát exception invoice | Xem queue, xử lý exception, approve trong hạn mức được giao | Company code được giao |
| FIN_Payment_Approver | Duyệt/release payment | Review và release payment | Company code, payment method và hạn mức được duyệt |
| MD_Supplier_Data_Steward | Xử lý đề xuất supplier | Tạo/sửa đề xuất, kiểm tra trùng, gửi duyệt | Supplier domain/legal entity được giao |

### 15.2. Assignment theo người dùng

| User | Role | Scope | Lý do |
|---|---|---|---|
| AP User A | FIN_AP_Invoice_Processor | CT09 | Xử lý invoice của CT09. |
| AP User B | FIN_AP_Invoice_Processor | CT12 | Xử lý invoice của CT12. |
| AP Supervisor A | FIN_AP_Supervisor | CT09 | Xử lý exception và giám sát CT09. |
| Finance Approver | FIN_Payment_Approver | CT09, CT12 nếu được phê duyệt | Duyệt thanh toán theo phân công tập đoàn. |

Việc một người được cấp cả CT09 và CT12 phải có lý do và approval riêng; không suy ra quyền toàn tập đoàn từ chức danh.

### 15.3. Kiểm tra SoD và phạm vi

- AP User A tạo/validate invoice CT09 được phép.
- AP User A xem invoice CT12 bị từ chối.
- AP User A release payment bị từ chối.
- Finance Approver release payment trong hạn mức và scope được cấp.
- Finance Approver không được sửa supplier bank detail nếu role không có quyền đó.
- Supplier Data Steward có thể tạo đề xuất thay đổi tài khoản nhưng không tự phê duyệt thay đổi nhạy cảm.
- Nếu một user nhận đồng thời AP Processor và Payment Approver, hệ thống phải kiểm tra SoD theo policy và chỉ cho phép exception có kiểm soát nếu được thẩm quyền phê duyệt.

### 15.4. Tiêu chí nghiệm thu

- Mỗi role có business purpose, owner, permission và scope rõ.
- Assignment theo pháp nhân đúng danh sách được phê duyệt.
- Negative test chứng minh không truy cập chéo CT09/CT12.
- Quyền nhập invoice và release payment được tách theo policy.
- Thay đổi supplier bank detail có workflow và audit riêng.
- Mover/leaver thu hồi quyền cũ và cập nhật scope đúng hạn.
- Báo cáo SoD và access review có bằng chứng.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Tạo role theo chức danh mà không phân tích task. | Role không phản ánh công việc thực tế. | Bắt đầu từ quy trình, task và RACI. |
| Gộp quyền chức năng và phạm vi đơn vị. | Một role bị nhân bản quá nhiều hoặc cấp scope quá rộng. | Tách business role khỏi organizational scope. |
| Dùng wildcard cho tiện. | Người dùng thấy dữ liệu ngoài trách nhiệm. | Cấp giá trị cụ thể, wildcard cần phê duyệt đặc biệt. |
| Chỉ kiểm tra role riêng lẻ. | Bỏ sót SoD conflict do nhiều role cộng lại. | Phân tích quyền tổng hợp ở cấp identity. |
| Chỉ test positive access. | Không phát hiện truy cập vượt scope. | Có negative test cho task và đơn vị ngoài quyền. |
| Cấp thêm role nhưng không thu hồi role cũ. | Quyền tích lũy khi chuyển việc. | Quy trình mover phải remove và add có kiểm soát. |
| Dùng tài khoản cá nhân cho tích hợp. | Không rõ owner và khó thu hồi khi nhân viên nghỉ. | Service account riêng, owner và secret lifecycle. |
| Không review quyền định kỳ. | Quyền cũ vẫn tồn tại sau khi công việc thay đổi. | Access recertification theo rủi ro. |
| Admin tự duyệt quyền của mình. | Xung đột nhiệm vụ và thiếu kiểm soát. | Tách requester, approver và provisioner. |

## 17. Checklist thiết kế và nghiệm thu role

### Công việc và role

- [ ] Job function, task, process và RACI đã được xác nhận.
- [ ] Mỗi role có business purpose, owner và eligibility.
- [ ] Quyền read/create/change/post/approve/admin được tách phù hợp.
- [ ] Role catalogue và quy ước đặt tên được quản lý phiên bản.

### Phạm vi tổ chức và SoD

- [ ] Organizational dimensions được xác định theo từng quy trình.
- [ ] Mỗi assignment có scope cụ thể và căn cứ nghiệp vụ.
- [ ] Wildcard/all-entity được hạn chế và phê duyệt riêng.
- [ ] SoD được kiểm tra trên tổng quyền của identity, kể cả quyền tạm thời.
- [ ] Conflict có biện pháp xử lý hoặc exception có thời hạn và kiểm soát bù.

### Vòng đời và vận hành

- [ ] Joiner/mover/leaver có quy trình cấp, đổi và thu hồi quyền.
- [ ] Service account có owner, scope và secret lifecycle.
- [ ] Yêu cầu quyền có phê duyệt độc lập và audit.
- [ ] Access review có lịch, owner và bằng chứng.
- [ ] Emergency access có thời hạn và hậu kiểm.

### Kiểm thử và nghiệm thu

- [ ] Positive, negative, scope, SoD, workflow và API tests đạt.
- [ ] User không xem/sửa dữ liệu ngoài phạm vi.
- [ ] Role không cấp quyền vượt quá nhiệm vụ.
- [ ] Runtime assignment khớp role catalogue và phê duyệt.
- [ ] Có log, test evidence, sign-off và rollback/change record.

**Kết quả cần đạt:** role ERP được thiết kế từ công việc thực tế, chứa đúng quyền chức năng và được giới hạn bởi phạm vi tổ chức cụ thể. Mọi assignment có owner, lý do và phê duyệt; xung đột SoD được loại bỏ hoặc kiểm soát theo policy; quyền được kiểm thử cả chiều cho phép và từ chối, rồi được rà soát trong suốt vòng đời người dùng. Nhờ đó, người dùng hoàn thành đúng nhiệm vụ trong đúng phạm vi dữ liệu và doanh nghiệp duy trì được kiểm soát nội bộ khi vận hành ERP.
