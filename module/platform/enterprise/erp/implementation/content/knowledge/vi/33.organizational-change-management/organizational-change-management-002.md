# Thay đổi trách nhiệm, thao tác và quyền quyết định

> **Chương:** Quản trị thay đổi  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện thay đổi về trách nhiệm, thao tác và quyền quyết định khi triển khai ERP.
2. Phân biệt process owner, data owner, người thực hiện, người kiểm tra, người phê duyệt và người chịu trách nhiệm cuối cùng.
3. Thiết kế mô hình vai trò tương lai, ma trận RACI và decision rights theo quy trình đầu-cuối.
4. Chuyển trách nhiệm mới thành quy trình, role hệ thống, data scope và kiểm soát SoD phù hợp.
5. Đánh giá tác động đến công việc, cơ cấu tổ chức, KPI, kỹ năng, phối hợp liên phòng ban và quyền truy cập.
6. Xây dựng kế hoạch truyền thông, đào tạo theo vai trò và hỗ trợ người dùng trong giai đoạn chuyển đổi.
7. Quản lý phản hồi, ngoại lệ, quyết định thay đổi và bàn giao trách nhiệm sau go-live.
8. Đo mức độ tiếp nhận bằng hành vi sử dụng, chất lượng giao dịch và kết quả nghiệp vụ.

## 2. Vì sao triển khai ERP làm thay đổi cách phân công công việc?

ERP chuẩn hóa dữ liệu, quy trình, phê duyệt và cách các bộ phận phối hợp. Một thao tác trước đây do một nhân viên thực hiện bằng email, bảng tính hoặc phần mềm riêng có thể được chuyển thành nhiều bước có kiểm soát trên hệ thống. Một số nhiệm vụ được tập trung về shared service; một số quyết định được chuyển về process owner; một số thao tác được tự động hóa hoặc giao cho hệ thống tích hợp.

Thay đổi có thể xảy ra ở nhiều cấp:

- **Công việc cá nhân:** nhập liệu, kiểm tra, phê duyệt, xử lý ngoại lệ, tra cứu và báo cáo.
- **Nhóm/phòng ban:** chuyển giao nhiệm vụ, chia sẻ dữ liệu, phối hợp theo workflow và chịu SLA chung.
- **Quản lý:** phê duyệt theo hạn mức, theo dõi chỉ số, xử lý ngoại lệ và chịu trách nhiệm kết quả.
- **Tổ chức:** thay đổi process owner, data owner, service owner, trung tâm hỗ trợ hoặc mô hình shared service.
- **Hệ thống:** quyền thao tác, data scope, role, approval limit, workflow và audit trail.

Nếu chỉ đào tạo người dùng cách bấm nút mà không xác định lại ai chịu trách nhiệm và ai được quyết định, tổ chức có thể có hệ thống mới nhưng vẫn vận hành theo cách cũ. Ngược lại, nếu thay trách nhiệm mà không cập nhật quyền hệ thống, người được giao nhiệm vụ không thể làm việc hoặc người cũ vẫn tiếp tục thao tác ngoài phạm vi.

**Nguyên tắc:** thay đổi trách nhiệm, thao tác và quyền quyết định phải được thiết kế đồng bộ với quy trình tương lai, cơ cấu tổ chức, phân quyền ERP và cơ chế quản trị.

## 3. Phân biệt trách nhiệm, thao tác và quyền quyết định

Ba khái niệm có liên quan nhưng không đồng nhất:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Trách nhiệm (responsibility)** | Ai chịu trách nhiệm để kết quả công việc đạt yêu cầu? | AP Process Owner chịu trách nhiệm quy trình thanh toán công nợ |
| **Thao tác (activity/action)** | Ai trực tiếp thực hiện bước nào trên quy trình/hệ thống? | AP Clerk đối chiếu hóa đơn với PO và GR |
| **Quyền quyết định (decision authority)** | Ai có quyền chấp thuận, từ chối, ngoại lệ hoặc thay đổi? | Finance Manager duyệt thanh toán theo hạn mức |

Một người có thể thực hiện một thao tác nhưng không có quyền phê duyệt kết quả của chính mình. Một process owner có trách nhiệm cuối cùng nhưng không trực tiếp thực hiện mọi giao dịch. Một người có quyền phê duyệt một loại giao dịch trong phạm vi nhất định nhưng không được tự thay đổi dữ liệu nguồn.

Không dùng một cột “Owner” cho cả ba loại vai trò. Khi thiết kế operating model, cần ghi riêng:

- Người chịu trách nhiệm kết quả.
- Người thực hiện.
- Người kiểm tra độc lập.
- Người phê duyệt/quyết định.
- Người được tham vấn.
- Người cần được thông báo.

## 4. Nguyên tắc thiết kế vai trò và quyền quyết định

### 4.1. Rõ một đầu mối chịu trách nhiệm

Với mỗi quy trình hoặc quyết định, phải có một accountable owner được xác định. Có thể có nhiều người thực hiện và tham vấn, nhưng không để trách nhiệm cuối cùng bị chia nhỏ đến mức không ai có quyền điều phối hoặc xử lý xung đột.

### 4.2. Quyền đi cùng trách nhiệm

Người chịu trách nhiệm phải có đủ thẩm quyền, thông tin và nguồn lực để hoàn thành nhiệm vụ. Nếu process owner chịu trách nhiệm SLA nhưng không thể điều phối các phòng ban hoặc quyết định xử lý exception, mô hình quản trị chưa hoàn chỉnh.

### 4.3. Tách thực hiện và kiểm soát

Các thao tác có rủi ro phải được phân tách phù hợp:

- Người tạo giao dịch không tự phê duyệt giao dịch thuộc diện dual control.
- Người sửa master data nhạy cảm không tự duyệt thay đổi đó.
- Người nhập bảng công không tự xác nhận công.
- Người lập payment batch không tự duyệt hoặc xuất lệnh chi nếu policy yêu cầu độc lập.
- Người cấu hình quyền không tự phê duyệt quyền của chính mình.

### 4.4. Thiết kế theo quy trình đầu-cuối

Không tối ưu riêng một phòng ban mà làm tăng lỗi ở bước kế tiếp. Ví dụ, rút ngắn thời gian nhập PO nhưng không làm rõ trách nhiệm receiving và invoice matching có thể làm tăng hóa đơn bị treo.

### 4.5. Phù hợp với cơ cấu và năng lực thực tế

Không sao chép nguyên mô hình của nhà cung cấp hoặc doanh nghiệp khác. Cần xét quy mô, số pháp nhân, địa điểm, mức tập trung, phân quyền pháp lý, năng lực nhân sự và thời gian hỗ trợ.

### 4.6. Có thể truy vết và rà soát

Mỗi thay đổi vai trò/quyền cần có owner, lý do, ngày hiệu lực, phê duyệt, người thực hiện và bằng chứng. Mô hình phải được rà soát khi quy trình, cơ cấu hoặc nhân sự thay đổi.

## 5. Xác định trạng thái hiện tại và mô hình tương lai

### 5.1. Khảo sát công việc hiện tại (As-Is)

Để biết trách nhiệm thực tế, không chỉ đọc sơ đồ tổ chức hoặc mô tả chức danh. Cần quan sát cách công việc được thực hiện:

- Ai khởi tạo yêu cầu và cung cấp dữ liệu?
- Ai kiểm tra nội dung, chứng từ và điều kiện?
- Ai phê duyệt và theo hạn mức nào?
- Ai xử lý trường hợp ngoại lệ?
- Ai sửa dữ liệu sau khi bị trả lại?
- Ai chịu trách nhiệm khi giao dịch chậm hoặc sai?
- Ai có quyền truy cập hệ thống/bảng tính/thư mục?
- Công việc nào phụ thuộc vào một cá nhân hoặc tài khoản dùng chung?
- Có bước nào được thực hiện ngoài hệ thống mà không có audit trail?

Kết hợp phỏng vấn, workshop, shadowing, phân tích giao dịch, quyền hiện tại và số liệu SLA. Cần phân biệt quy trình được quy định với cách nhân viên thực sự làm.

### 5.2. Xác định mô hình tương lai (To-Be)

Với mỗi quy trình, xác định:

- Process owner và các sub-process owner.
- Vai trò thực hiện ở từng bước.
- Điểm bàn giao và đầu vào/đầu ra.
- Người kiểm tra/phê duyệt và decision threshold.
- Trách nhiệm dữ liệu và chất lượng dữ liệu.
- Quyền ERP, data scope và role tương ứng.
- Cơ chế xử lý exception/escalation.
- KPI, SLA và bằng chứng kiểm soát.

### 5.3. Phân tích khoảng cách vai trò

So sánh As-Is và To-Be để xác định:

- Trách nhiệm mới được tạo.
- Trách nhiệm được chuyển sang bộ phận khác.
- Thao tác được tự động hóa hoặc loại bỏ.
- Quyết định được tập trung hoặc phân cấp.
- Quyền cũ phải thu hồi.
- Kỹ năng mới cần đào tạo.
- Công việc hoặc vị trí chịu tác động.

Không suy luận rằng một chức danh bị thay đổi chỉ vì một thao tác chuyển sang ERP. Cần xác định khối lượng công việc, trách nhiệm còn lại và quyết định tổ chức có thẩm quyền.

## 6. Thiết kế process ownership

### 6.1. Process Owner là ai?

Process Owner chịu trách nhiệm hiệu quả và kiểm soát của quy trình đầu-cuối, không chỉ một màn hình hoặc module. Họ điều phối các bộ phận, phê duyệt thiết kế quy trình, theo dõi KPI, xử lý xung đột và đề xuất cải tiến.

Process Owner thường cần:

- Quyền điều phối các bên tham gia.
- Quyền xác nhận quy trình và acceptance criteria.
- Quyền yêu cầu xử lý lỗi/exception.
- Quyền phê duyệt thay đổi trong phạm vi được giao.
- Trách nhiệm về SLA, control effectiveness và kết quả nghiệp vụ.

### 6.2. Phân biệt process owner với functional owner

- **Process Owner:** chịu trách nhiệm quy trình đầu-cuối và kết quả nghiệp vụ.
- **Functional Owner:** chịu trách nhiệm chức năng/module cụ thể trong ERP.
- **Data Owner:** chịu trách nhiệm định nghĩa, chất lượng, quyền sử dụng và lifecycle dữ liệu.
- **Application/Technical Owner:** chịu trách nhiệm cấu hình, tích hợp, vận hành kỹ thuật.
- **Control Owner:** chịu trách nhiệm kiểm soát rủi ro và bằng chứng.

Ví dụ, P2P Process Owner điều phối Procurement, Receiving, AP và Treasury. Functional Owner của MM/AP có thể phụ trách cấu hình module; Supplier Data Owner chịu trách nhiệm dữ liệu nhà cung cấp; Security/Control Owner chịu trách nhiệm SoD.

### 6.3. Trách nhiệm không kết thúc ở ranh giới phòng ban

Với quy trình liên phòng ban, cần định nghĩa ai chịu trách nhiệm khi:

- Chứng từ bị trả lại giữa hai bộ phận.
- Interface đã gửi nhưng hệ thống đích chưa xử lý.
- Dữ liệu thiếu hoặc không hợp lệ.
- Một bước vượt SLA.
- Hai phòng ban bất đồng về nguyên nhân.
- Giao dịch đã qua kỳ kế toán hoặc đã phát sinh nghĩa vụ với bên ngoài.

Process Owner phải có cơ chế quyết định/escalation thay vì để exception nằm giữa hai nhóm.

## 7. Phân công trách nhiệm bằng ma trận RACI

### 7.1. Ý nghĩa RACI

- **R — Responsible:** trực tiếp thực hiện công việc.
- **A — Accountable:** chịu trách nhiệm cuối cùng và bảo đảm kết quả; thông thường một hoạt động chỉ có một A.
- **C — Consulted:** được tham vấn trước khi quyết định hoặc hoàn tất.
- **I — Informed:** được thông báo kết quả.

RACI giúp làm rõ vai trò, nhưng không tự thay thế approval matrix, quyền ERP, quy định pháp lý hoặc kiểm soát SoD.

### 7.2. Ví dụ RACI cho P2P

| Hoạt động | Requester | Procurement | Receiving | AP | Treasury | P2P Owner |
|---|---|---|---|---|---|---|
| Tạo purchase requisition | R | C | I | I | I | A |
| Duyệt nhu cầu mua | C | R | I | I | I | A* |
| Phát hành PO | I | R | I | I | I | A* |
| Goods receipt | I | I | R/A | I | I | C |
| Invoice matching | I | C | C | R | I | A |
| Lập payment proposal | I | I | I | R | C | A |
| Duyệt payment | I | I | I | C | R/A theo hạn mức | I |
| Đối soát AP và bank | I | I | I | R | R | A |

*A thực tế phải theo approval authority của doanh nghiệp; ví dụ trên minh họa vai trò điều phối quy trình. Người phê duyệt giao dịch theo hạn mức có thể là manager được ủy quyền riêng.

### 7.3. Kiểm tra chất lượng RACI

RACI cần được rà soát để tránh:

- Không có R: không ai thực hiện.
- Không có A: không ai chịu trách nhiệm cuối.
- Quá nhiều A: không rõ ai quyết định.
- Quá nhiều C: quy trình chậm do tham vấn quá rộng.
- I bị bỏ sót: bên phụ thuộc không biết kết quả.
- RACI không khớp workflow hoặc role hệ thống.

### 7.4. RACI theo từng cấp độ

Có thể xây RACI ở ba lớp:

1. **Process-level:** ai sở hữu P2P/O2C/R2R.
2. **Activity-level:** ai thực hiện từng bước, kiểm tra và phê duyệt.
3. **Exception-level:** ai phân loại, quyết định disposition, phê duyệt ngoại lệ và đóng.

Không nên tạo một bảng RACI quá lớn cho mọi hành động nhỏ. Chọn mức chi tiết đủ để phân định bàn giao, kiểm soát và quyền quyết định.

## 8. Thiết kế quyền quyết định (decision rights)

### 8.1. Decision rights khác với quyền truy cập

Người dùng có thể được phép mở màn hình hoặc tạo chứng từ nhưng không có quyền quyết định chấp thuận giao dịch. Quyền quyết định cần được xác định theo:

- Loại quyết định.
- Giá trị/hạn mức và currency.
- Pháp nhân, đơn vị hoặc địa điểm.
- Mức rủi ro và loại hàng/dịch vụ.
- Vai trò và cấp quản lý.
- Thời gian hiệu lực hoặc ủy quyền.
- Điều kiện ngoại lệ và escalation.

### 8.2. Phân loại quyết định

| Cấp | Loại quyết định | Ví dụ |
|---|---|---|
| Operational | Quyết định tác nghiệp trong quy tắc chuẩn | Xác nhận receipt đúng PO và số lượng |
| Supervisory | Phê duyệt ngoại lệ trong hạn mức | Duyệt chênh lệch nhận hàng nhỏ |
| Functional/Process | Quyết định về cách vận hành quy trình | Chọn disposition cho exception theo policy |
| Financial/Control | Quyết định có tác động tài chính/kiểm soát | Duyệt payment, journal hoặc inventory adjustment |
| Strategic/Governance | Thay đổi chính sách, risk appetite hoặc mô hình tổ chức | Thay approval matrix hoặc process ownership |

### 8.3. Decision matrix

Một decision matrix tối thiểu có:

| Trường | Mục đích |
|---|---|
| Decision ID | Nhận diện loại quyết định |
| Trigger | Sự kiện khiến cần quyết định |
| Decision owner | Người/cấp có thẩm quyền |
| Input/evidence | Dữ liệu và căn cứ cần xem |
| Threshold | Hạn mức/điều kiện |
| Consulted roles | Các bên cần tham vấn |
| System action | Approve, reject, return, hold hoặc release |
| Escalation | Cấp xử lý khi vượt hạn mức |
| Audit evidence | Người quyết định, thời điểm và lý do |

### 8.4. Ủy quyền quyết định

Ủy quyền phải nêu rõ người ủy quyền, người nhận, phạm vi, hạn mức, loại giao dịch, pháp nhân và thời gian. Cần có ngày hết hạn và quy tắc thu hồi. Không cho phép người được ủy quyền tiếp tục quyết định sau khi hết nhiệm vụ hoặc tự ủy quyền lại nếu không được phép.

### 8.5. Ngoại lệ và quyền override

Quyền override chỉ được thiết kế cho tình huống đã xác định, có lý do, approval độc lập và audit. Không dùng override như cách xử lý thường xuyên khi master data, quy trình hoặc quyền được thiết kế chưa đúng.

## 9. Chuyển vai trò nghiệp vụ thành role và quyền ERP

### 9.1. Từ công việc đến quyền hệ thống

~~~text
Business Process / Activity
          |
          v
Responsibility and Decision Rights
          |
          v
Job Role / Persona
          |
          v
ERP Business Role
          |
          v
Data Scope / Approval Limit
          |
          v
Provisioning and Access Test
~~~

Không bắt đầu bằng cách cấp các transaction code hoặc menu theo yêu cầu cá nhân rồi mới tìm lý do nghiệp vụ. Hãy xác định nhiệm vụ và phạm vi trước, sau đó ánh xạ thành role.

### 9.2. Role catalog

Mỗi role nên có:

- Tên và mã role.
- Mục đích nghiệp vụ.
- Các hoạt động được phép.
- Các hoạt động bị cấm.
- Phạm vi dữ liệu.
- Phê duyệt/decision authority nếu có.
- Các role xung đột theo SoD.
- Owner phê duyệt role.
- Điều kiện cấp, thay đổi, hết hạn và review.

### 9.3. Data scope

Quyền chức năng cần được giới hạn theo pháp nhân, plant, warehouse, cost center, sales organization, purchasing organization hoặc các chiều dữ liệu phù hợp. Cấp quyền nhập PO không đồng nghĩa có quyền tạo PO cho mọi pháp nhân.

### 9.4. SoD giữa các vai trò

Một số cặp xung đột thường gặp:

- Supplier master editor và bank detail approver.
- PR/PO maker và approver của chính giao dịch.
- Goods receipt confirmer và người duyệt adjustment của chính mình.
- Payroll processor và payroll approver.
- Journal preparer và journal approver.
- Payment maker và payment releaser.
- Role administrator và người duyệt quyền của chính mình.

Nếu quy mô tổ chức không cho phép tách hoàn toàn, phải xác định compensating control, reviewer độc lập, báo cáo ngoại lệ và thời hạn.

### 9.5. Thay đổi role không tự động thay đổi trách nhiệm pháp lý

ERP có thể ghi nhận user ID và approval log, nhưng tổ chức vẫn cần quy định chính thức ai được ký, cam kết hoặc chịu trách nhiệm theo chính sách nội bộ và pháp luật. Cấu hình role phải phản ánh authority đã được phê duyệt, không tự tạo ra authority.

## 10. Thiết kế quy trình trước và sau thay đổi

### 10.1. So sánh As-Is và To-Be

| Khía cạnh | As-Is | To-Be cần xác định |
|---|---|---|
| Khởi tạo | Email, spreadsheet hoặc nhập ở hệ thống riêng | Workflow/ERP request |
| Kiểm tra | Người nhận tự kiểm tra theo kinh nghiệm | Validation, checklist và role rõ |
| Phê duyệt | Email hoặc chữ ký ngoài hệ thống | Approval workflow và hạn mức |
| Bàn giao | Gửi file giữa phòng ban | Trạng thái chứng từ và queue |
| Ngoại lệ | Trao đổi riêng, khó theo dõi | Exception owner, reason code, SLA |
| Báo cáo | Tập hợp thủ công | Dashboard và audit |
| Trách nhiệm | Theo cá nhân hoặc phòng ban | Process owner và activity owner |

### 10.2. Quy trình cần thiết kế điểm bàn giao

Mỗi điểm bàn giao phải xác định:

- Điều kiện để giao việc.
- Dữ liệu/chứng từ đầu vào.
- Người gửi và người nhận.
- SLA hoặc thời hạn.
- Tiêu chí chấp nhận/từ chối.
- Trạng thái khi lỗi.
- Người chịu trách nhiệm khi quá hạn.

Ví dụ, khi Warehouse xác nhận GR, AP chỉ được xử lý invoice sau khi có chứng từ nhận hàng hợp lệ hoặc quy tắc xử lý ngoại lệ đã được duyệt. Nếu GR thiếu hoặc sai, trách nhiệm điều tra phải được chỉ định giữa Receiving, Procurement và Supplier.

### 10.3. Thiết kế exception ownership

Ngoại lệ không được để ở trạng thái “đang chờ phòng ban khác” vô thời hạn. Cần:

- Một owner điều phối.
- Một owner sửa nguyên nhân.
- Người quyết định disposition.
- Người kiểm tra kết quả.
- SLA và escalation.
- Điều kiện đóng và bằng chứng.

## 11. Đánh giá tác động thay đổi (change impact assessment)

### 11.1. Các chiều tác động

| Chiều | Câu hỏi |
|---|---|
| People | Nhóm/người nào bị ảnh hưởng? |
| Process | Bước nào thay đổi, bị bỏ, thêm hoặc chuyển? |
| Organization | Báo cáo, team, shared service hoặc vị trí nào thay đổi? |
| Decision | Quyết định nào chuyển cấp, thay hạn mức hoặc cần phê duyệt mới? |
| Technology | Role, workflow, interface hoặc thiết bị nào thay đổi? |
| Data | Data owner, data entry, quality và access scope có thay đổi không? |
| Control | SoD, audit, approval và evidence thay đổi thế nào? |
| Performance | KPI, SLA, khối lượng và năng lực cần thay đổi ra sao? |
| Location | Site, plant, warehouse hoặc pháp nhân nào chịu ảnh hưởng? |

### 11.2. Impact assessment theo nhóm người dùng

Với từng nhóm, xác định:

- Công việc hiện tại và công việc tương lai.
- Thao tác mới/cũ và tần suất.
- Quyền được cấp/thu hồi.
- Quyết định phải thực hiện.
- Kỹ năng cần học.
- Rủi ro nếu chưa thích nghi.
- Thông điệp, đào tạo và hỗ trợ cần có.

### 11.3. Phân loại mức tác động

Có thể phân loại:

- **Low:** giao diện hoặc báo cáo thay đổi, quy trình và quyết định giữ nguyên.
- **Medium:** thay đổi một số bước, dữ liệu hoặc bàn giao; cần đào tạo theo vai trò.
- **High:** thay đổi trách nhiệm, quyền phê duyệt, KPI hoặc nhiều phòng ban.
- **Critical:** thay đổi authority tài chính/pháp lý, kiểm soát trọng yếu, cơ cấu hoặc vận hành liên tục.

Mức tác động dùng để ưu tiên truyền thông, đào tạo và hỗ trợ; không thay thế risk assessment chính thức.

### 11.4. Change impact register

Mỗi tác động cần có mã, quy trình, nhóm bị ảnh hưởng, As-Is, To-Be, mức tác động, owner, hành động, ngày hiệu lực, dependency và trạng thái. Từ register này có thể tạo communication plan, training plan, role change request và readiness checklist.

## 12. Truyền thông thay đổi trách nhiệm

### 12.1. Truyền thông phải trả lời câu hỏi của người dùng

Thông điệp cho mỗi nhóm nên trả lời:

- Điều gì thay đổi?
- Vì sao thay đổi?
- Công việc nào người dùng tiếp tục làm?
- Việc nào được chuyển sang người/bộ phận khác?
- Ai có quyền phê duyệt hoặc quyết định?
- Khi nào thay đổi có hiệu lực?
- Người dùng cần học hoặc chuẩn bị gì?
- Khi gặp ngoại lệ, liên hệ ai?

Không chỉ gửi thông báo rằng ERP sẽ go-live vào ngày X. Người dùng cần hiểu tác động đến nhiệm vụ và trách nhiệm hàng ngày.

### 12.2. Phân nhóm thông điệp

| Nhóm | Nội dung trọng tâm |
|---|---|
| Executive/Sponsor | Mục tiêu, quyết định, rủi ro và trách nhiệm lãnh đạo |
| Process Owner | Quy trình đầu-cuối, KPI, decision rights và exception |
| Line Manager | Vai trò đội ngũ, approval, lịch đào tạo và readiness |
| Key User/Super User | Quy trình mới, test, hỗ trợ và phản hồi |
| End User | Thao tác, quyền, deadline và kênh hỗ trợ |
| Shared Service | Bàn giao, SLA, queue và tiêu chí hoàn tất |
| IT/Support | Role, incident, monitoring, escalation và knowledge base |

### 12.3. Kênh và thời điểm

Kết hợp town hall, workshop quy trình, email/intranet, video ngắn, quick reference, manager briefing, demo và nhắc việc tại thời điểm thao tác. Thông điệp cần lặp lại trước go-live, trong cutover và sau khi người dùng thực hiện giao dịch đầu tiên.

### 12.4. Hai chiều phản hồi

Thiết lập kênh để người dùng hỏi, báo vướng mắc và đề xuất cải tiến. Phản hồi cần được phân loại:

- Lỗi hệ thống/defect.
- Thiếu quyền hoặc sai scope.
- Chưa hiểu quy trình/trách nhiệm.
- Quy trình thiết kế chưa phù hợp.
- Dữ liệu/master data chưa đúng.
- Nhu cầu đào tạo hoặc hỗ trợ.

Không coi mọi phản hồi là chống đối. Có thể người dùng đang phát hiện một khoảng trống thiết kế hoặc kiểm soát.

## 13. Đào tạo theo vai trò và thao tác thực tế

### 13.1. Phân tích nhu cầu đào tạo

Đào tạo phải xuất phát từ thay đổi trong công việc:

- Người dùng làm nhiệm vụ nào trước đây?
- Nhiệm vụ nào chuyển đi hoặc được tự động hóa?
- Thao tác mới cần thực hiện?
- Quyết định nào người dùng phải đưa ra?
- Khi nào phải dừng và escalated?
- Quyền nào có và không có?
- Sai sót nào có thể ảnh hưởng tiền, dữ liệu hoặc khách hàng?

Không dùng một khóa đào tạo giống nhau cho tất cả người dùng. Người nhập liệu, người phê duyệt, process owner và support cần nội dung khác nhau.

### 13.2. Ma trận đào tạo tham khảo

| Nhóm | Nội dung | Hình thức |
|---|---|---|
| Executive/Sponsor | Mục tiêu, governance, KPI và decision rights | Briefing, dashboard walkthrough |
| Process Owner | Quy trình đầu-cuối, exception, approval và control | Workshop, scenario review |
| Manager/Approver | Inbox, hạn mức, evidence và từ chối/ủy quyền | Thực hành approval |
| End User | Tạo/sửa chứng từ, tra cứu và xử lý lỗi | Role-based hands-on |
| Shared Service | Queue, SLA, triage và bàn giao | Case simulation |
| Super User | Hỗ trợ, phân loại lỗi, knowledge transfer | Train-the-trainer |
| IT/Support | Role, interface, monitoring, incident và recovery | Technical runbook |

### 13.3. Học qua tình huống

Nên dùng các tình huống:

- Giao dịch đúng và hoàn tất.
- Thiếu dữ liệu hoặc sai master data.
- Bị từ chối phê duyệt.
- Người dùng không có quyền.
- Giao dịch timeout nhưng kết quả đích chưa rõ.
- Thay đổi sau khi đã phê duyệt.
- Chuyển giao giữa phòng ban.
- Ngoại lệ vượt hạn mức.

Người học cần biết khi nào tự xử lý, khi nào trả lại, khi nào không được retry và ai có quyền quyết định.

### 13.4. Đánh giá năng lực

Có thể dùng:

- Kiểm tra kiến thức quy trình.
- Thực hành trên môi trường đào tạo.
- Quan sát thực hiện end-to-end.
- Bài tập xử lý exception.
- Kiểm tra approval/SoD.
- Đánh giá chất lượng dữ liệu nhập.

Hoàn thành video hoặc điểm danh không chứng minh người dùng có thể thực hiện công việc an toàn. Với role nhạy cảm, cần kiểm tra năng lực trước khi cấp quyền production.

### 13.5. Tài liệu hỗ trợ công việc

Quick reference, checklist, SOP, video thao tác và decision tree cần:

- Dùng đúng tên trường/trạng thái trong phiên bản hiện hành.
- Nêu rõ role và phạm vi.
- Chỉ ra điểm kiểm soát và lỗi thường gặp.
- Có ngày cập nhật, owner và version.
- Được truy cập tại nơi người dùng thực hiện công việc.
- Có quy trình cập nhật khi cấu hình/quy trình đổi.

## 14. Mạng lưới dẫn dắt thay đổi

### 14.1. Vai trò của Change Sponsor

Sponsor bảo đảm thay đổi có định hướng, nguồn lực và quyết định cần thiết. Sponsor cần:

- Truyền đạt lý do và kết quả mong đợi.
- Làm gương sử dụng quy trình và dữ liệu mới.
- Giải quyết xung đột giữa các đơn vị.
- Bảo vệ thời gian đào tạo và tham gia UAT.
- Quyết định hoặc escalated vấn đề vượt thẩm quyền nhóm dự án.

Sponsor không thể chỉ xuất hiện ở lễ kick-off và ngày go-live. Sự hiện diện của lãnh đạo trong các quyết định khó là tín hiệu quan trọng cho tổ chức.

### 14.2. Change Lead và Change Network

Change Lead điều phối impact assessment, communication, training, readiness và adoption. Change Network có thể gồm:

- Đại diện từng phòng ban/địa điểm.
- Process Owner và super user.
- Line Manager.
- HR/People Partner.
- Training/Communication Lead.
- IT Service Desk và Application Support.

Mỗi thành viên cần nhiệm vụ, thời gian tham gia, phạm vi và kênh escalation rõ ràng.

### 14.3. Super User/Change Champion

Super User giúp:

- Diễn giải quy trình mới theo công việc thực tế.
- Hỗ trợ người dùng thực hành.
- Thu thập phản hồi và phân loại vấn đề.
- Phát hiện điểm nghẽn tại địa điểm.
- Hướng dẫn người dùng tìm tài liệu.
- Chuyển giao tri thức cho support.

Super User không mặc nhiên có quyền admin, quyền duyệt hoặc quyền xem toàn bộ dữ liệu. Quyền hệ thống phải được cấp riêng theo nhiệm vụ và SoD.

### 14.4. Vai trò của Line Manager

Line Manager chuyển thông điệp thành thay đổi công việc hàng ngày:

- Xác nhận ai làm nhiệm vụ nào.
- Sắp xếp nhân lực và lịch đào tạo.
- Kiểm tra readiness của nhóm.
- Theo dõi người dùng gặp khó khăn.
- Thực thi phân công và thu hồi quyền theo ngày hiệu lực.
- Escalate khi quy trình mới làm thay đổi KPI hoặc năng lực.

## 15. Nhận diện và xử lý phản kháng thay đổi

### 15.1. Vì sao người dùng phản kháng?

Nguyên nhân có thể gồm:

- Không hiểu lý do thay đổi.
- Lo mất quyền kiểm soát, vai trò hoặc cơ hội nghề nghiệp.
- Lo tăng khối lượng nhập liệu hoặc trách nhiệm.
- Không tin dữ liệu hoặc hệ thống mới.
- Quy trình To-Be chưa giải quyết nhu cầu thực tế.
- Thiếu kỹ năng, thời gian hoặc thiết bị.
- KPI vẫn đo cách làm cũ trong khi quy trình đã đổi.
- Trách nhiệm và quyền phê duyệt không rõ.

Không quy mọi phản hồi tiêu cực thành thái độ chống đối. Cần tìm nguyên nhân cụ thể và xác minh bằng dữ liệu/phỏng vấn.

### 15.2. Phân loại phản hồi

| Dấu hiệu | Nguyên nhân có thể | Cách phản hồi |
|---|---|---|
| Không tham gia đào tạo | Lịch, tải công việc hoặc thiếu hỗ trợ quản lý | Điều chỉnh lịch, bố trí backfill |
| Tiếp tục dùng spreadsheet | Hệ thống thiếu chức năng hoặc thói quen cũ | Kiểm tra gap, policy và coaching |
| Bỏ qua workflow | Quyền/approval hoặc SLA chưa hợp lý | Rà soát decision rights và thiết kế |
| Nhập dữ liệu tối thiểu | Không hiểu mục đích hoặc form quá khó | Giải thích downstream impact, cải thiện usability |
| Chuyển trách nhiệm qua lại | RACI và exception ownership chưa rõ | Workshop process và chốt A/R |
| Phàn nàn về quyền | Scope sai hoặc role chưa đúng | Access review và kiểm thử |

### 15.3. Xử lý theo nguyên nhân

1. Lắng nghe và ghi nhận ví dụ cụ thể.
2. Phân biệt lỗi hệ thống, quy trình, dữ liệu, quyền, kỹ năng hay chính sách.
3. Xác định nhóm và công việc bị ảnh hưởng.
4. Giao owner điều tra và thời hạn phản hồi.
5. Thử giải pháp với người dùng đại diện.
6. Cập nhật quy trình, tài liệu hoặc đào tạo khi cần.
7. Truyền đạt quyết định và lý do.
8. Theo dõi hành vi sau khi xử lý.

Không ép người dùng tuân thủ một quy trình chưa an toàn hoặc chưa có quyền cần thiết. Vấn đề kiểm soát phải được xử lý qua change/defect governance.

## 16. Đánh giá mức độ sẵn sàng thay đổi

### 16.1. Các chiều readiness

| Chiều | Câu hỏi |
|---|---|
| Leadership | Sponsor và manager có thống nhất và hỗ trợ không? |
| Process | Quy trình, trách nhiệm và exception đã được chốt chưa? |
| People | Người dùng biết vai trò và nhiệm vụ mới chưa? |
| Skills | Đã được đào tạo và thực hành đạt chưa? |
| Access | Role, scope và approval authority đã sẵn sàng chưa? |
| Data | Master data và dữ liệu vận hành đủ tin cậy chưa? |
| Technology | Environment, thiết bị, interface và support sẵn sàng chưa? |
| Organization | Nhân lực, ca trực và phân công đã được điều chỉnh chưa? |
| Operations | Runbook, monitoring, escalation và knowledge base đã sẵn sàng chưa? |

### 16.2. Readiness assessment

Mỗi tiêu chí cần:

- Mô tả điều kiện.
- Nhóm/phạm vi chịu trách nhiệm.
- Bằng chứng.
- Trạng thái Ready/At Risk/Not Ready.
- Gap, impact và action.
- Owner và due date.
- Người xác nhận.

Không đánh giá readiness chỉ bằng khảo sát cảm nhận. Cần kết hợp bằng chứng như role test, attendance/assessment, process sign-off, data reconciliation và support rehearsal.

### 16.3. Điều kiện không được bỏ qua

Ví dụ các hard readiness gap:

- Không có người chịu trách nhiệm cho một quy trình trọng yếu.
- Không rõ ai được duyệt hoặc hạn mức.
- Người dùng chưa có quyền đúng để thực hiện nhiệm vụ.
- Người dùng có quyền xung đột không được kiểm soát.
- Master data chưa sẵn sàng gây sai giao dịch.
- Chưa có hỗ trợ cho ca làm việc hoặc địa điểm vận hành.
- Không có quy trình xử lý giao dịch lỗi hoặc trạng thái chưa rõ.

Các gap này phải được xử lý hoặc đưa tới đúng governance để quyết định Hold/No-Go.

## 17. Chuyển giao trách nhiệm trong cutover

### 17.1. Chuyển từ dự án sang vận hành

Trước go-live, cần chuyển giao:

- Process ownership và contact list.
- RACI và decision matrix đã phê duyệt.
- Role catalog, access owner và approval authority.
- SOP, work instruction và exception runbook.
- Danh sách known issues/waivers và risk owner.
- Support roster, SLA, escalation và on-call.
- Monitoring dashboard và report owner.
- Data stewardship và reconciliation ownership.
- Change/release authority sau go-live.

### 17.2. Quyền và trách nhiệm theo mốc thời gian

Cutover cần xác định rõ:

- Thời điểm dừng thao tác trên hệ thống cũ.
- Thời điểm bắt đầu thao tác trên ERP mới.
- Ai được nhập giao dịch trong khoảng chuyển tiếp.
- Ai xử lý giao dịch offline hoặc pending.
- Ai phê duyệt dữ liệu cuối và delta migration.
- Ai được quyền mở lại hệ thống cũ nếu rollback.
- Cách chuyển quyền/ủy quyền và thu hồi role tạm.

Không để cả hệ thống cũ và mới cùng nhận giao dịch không có cơ chế chống trùng và phân định source of truth.

### 17.3. Quyết định trong cutover

Decision log cần ghi:

- Quyết định và thời điểm.
- Người đề xuất, người quyết định.
- Dữ liệu/evidence đã xem.
- Tác động và rủi ro.
- Hành động, owner và deadline.
- Điều kiện rollback hoặc tiếp tục.

### 17.4. Vai trò khẩn cấp

Nếu cần quyền tạm để khắc phục sự cố, phải có incident, phê duyệt, scope tối thiểu, thời hạn, audit và hậu kiểm. Không biến quyền khẩn cấp thành quyền thường trực sau khi cutover.

## 18. Hỗ trợ sau go-live và ổn định vai trò mới

### 18.1. Hypercare

Trong giai đoạn hypercare:

- Tổ chức support theo process và application.
- Duy trì super user tại đơn vị/ca làm việc.
- Theo dõi exception queue và SLA.
- Kiểm tra quyền thực tế và lỗi provisioning.
- Hỗ trợ người dùng thực hiện giao dịch đầu tiên.
- Theo dõi workaround và known issue.
- Đối soát giao dịch và báo cáo đầu kỳ.

### 18.2. Phân loại ticket hỗ trợ

| Loại ticket | Owner xử lý |
|---|---|
| Không biết thao tác/quy trình | Super User/Training |
| Thiếu quyền hoặc sai scope | IAM/Security + Role Owner |
| Workflow/approval sai | Process Owner + Functional Team |
| Master data sai | Data Owner/Steward |
| Interface/job lỗi | Integration/Application Support |
| Sai kết quả tài chính | Finance/Process Owner |
| Nghi ngờ truy cập trái phép | Security/Incident Response |

### 18.3. Tiêu chí kết thúc hypercare

Không kết thúc chỉ vì đã hết số ngày kế hoạch. Cần:

- Quy trình trọng yếu hoàn tất một hoặc nhiều chu kỳ nghiệp vụ.
- Ticket critical không còn mở.
- Exception backlog có owner và SLA ổn định.
- Người dùng thực hiện đúng vai trò mới.
- Quyền cũ/quyền tạm đã được thu hồi.
- Process Owner và Operations nhận bàn giao.
- Tài liệu, training và knowledge base đã cập nhật.
- KPI/adoption trend đạt ngưỡng đã thống nhất.

## 19. Đo lường mức độ tiếp nhận thay đổi

### 19.1. Không chỉ đo số người đăng nhập

Login count hoặc số lượt mở tile không chứng minh người dùng đã thay đổi cách làm. Cần đo cả hành vi và kết quả:

- Tỷ lệ giao dịch thực hiện trên ERP thay vì spreadsheet ngoài quy trình.
- Tỷ lệ workflow được xử lý đúng vai trò.
- Tỷ lệ approval đúng hạn mức và đúng người.
- Tỷ lệ dữ liệu được nhập đầy đủ ngay lần đầu.
- Tỷ lệ giao dịch bị trả lại hoặc phải sửa.
- Thời gian xử lý từ request đến completion.
- Tỷ lệ exception có owner và được đóng đúng SLA.
- Tỷ lệ người dùng hoàn thành đánh giá năng lực.
- Số quyền thừa hoặc quyền cũ còn tồn tại sau điều chuyển.

### 19.2. Leading và lagging indicators

- **Leading indicators:** đào tạo hoàn tất, role được cấp đúng, process owner được chỉ định, người dùng thực hành đạt, readiness actions đóng.
- **Lagging indicators:** lỗi giao dịch, cycle time, backlog, rework, control exception, adoption thực tế và kết quả tài chính.

Theo dõi cả hai loại giúp nhận diện sớm rủi ro trước khi KPI nghiệp vụ xấu đi.

### 19.3. Phân đoạn số liệu

Đo theo:

- Process/module.
- Pháp nhân/site/warehouse.
- Nhóm vai trò.
- Ca làm việc.
- Nhóm người dùng mới/cũ.
- Loại giao dịch và mức rủi ro.

Không chỉ dùng tỷ lệ toàn doanh nghiệp nếu một site hoặc nhóm role có mức sử dụng thấp.

### 19.4. Phản hồi định tính

Kết hợp phỏng vấn, focus group, survey ngắn và quan sát công việc để hiểu:

- Người dùng có hiểu trách nhiệm mới không?
- Có biết ai ra quyết định không?
- Có đủ quyền và kỹ năng không?
- Điểm bàn giao nào còn chậm?
- Workaround ngoài hệ thống còn được dùng vì lý do gì?
- Họ tin tưởng dữ liệu và báo cáo ở mức nào?

## 20. Duy trì mô hình trách nhiệm sau dự án

### 20.1. Governance thường xuyên

Sau khi dự án kết thúc, cần chuyển mô hình trách nhiệm vào cơ chế vận hành:

- Process Owner review định kỳ quy trình và KPI.
- Role Owner rà soát role catalog và quyền.
- Data Owner quản trị chất lượng và định nghĩa dữ liệu.
- Control Owner theo dõi SoD và ngoại lệ.
- IT/Application Owner quản lý cấu hình và release.
- Operations Owner quản lý SLA, incident và support.

### 20.2. Trigger rà soát

Rà soát trách nhiệm/quyền khi:

- Tổ chức hoặc chức danh thay đổi.
- Mở pháp nhân/site/warehouse mới.
- Quy trình hoặc approval threshold thay đổi.
- Thêm module/interface.
- Có audit finding hoặc incident.
- KPI/SLA cho thấy điểm bàn giao bất hợp lý.
- Có người nghỉ việc, điều chuyển hoặc hết ủy quyền.

### 20.3. Không để tài liệu lệch với hệ thống

Khi RACI, SOP hoặc approval matrix thay đổi, cần đồng bộ:

- Role catalog và IAM request.
- Workflow/approval configuration.
- Training material.
- Process documentation.
- Control matrix và audit evidence.
- Support knowledge base.

Mọi thay đổi cần version, owner, ngày hiệu lực và kiểm tra sau triển khai.

## 21. Tình huống thực hành: thay đổi trách nhiệm trong P2P

> **Tình huống giả định:** Doanh nghiệp đang chuyển từ mua hàng bằng email/spreadsheet sang quy trình P2P trên ERP. Trước đây, nhân viên mua hàng tạo PO, nhận xác nhận qua email, bộ phận AP tự tìm bằng chứng nhận hàng và kế toán trưởng duyệt nhiều loại chứng từ qua email. Mô hình tương lai có workflow, goods receipt trên ERP, invoice matching và payment approval theo hạn mức.

### 21.1. Mô hình hiện tại

| Công việc | Cách làm hiện tại | Vấn đề |
|---|---|---|
| Đề nghị mua | Requester gửi email/bảng tính | Thiếu trạng thái và dữ liệu chuẩn |
| Tạo PO | Buyer nhập file và gửi nhà cung cấp | Khó truy vết version và approval |
| Nhận hàng | Kho ghi sổ riêng | AP không biết chính xác receipt status |
| Invoice matching | AP hỏi kho qua email | Chậm, dễ thiếu bằng chứng |
| Phê duyệt | Kế toán trưởng duyệt nhiều chứng từ qua email | Không rõ hạn mức và lịch sử đầy đủ |
| Thanh toán | AP gửi file cho Treasury | Phân tách maker/checker chưa rõ |

### 21.2. Mô hình tương lai

| Hoạt động | Trách nhiệm mới | Thao tác ERP/kiểm soát |
|---|---|---|
| Đề nghị mua | Requester chịu trách nhiệm nhu cầu và thông tin | Tạo PR, theo dõi trạng thái |
| Duyệt nhu cầu | Budget Owner/Manager quyết định theo hạn mức | Approve/reject PR trên workflow |
| Tạo PO | Buyer chịu trách nhiệm dữ liệu mua và điều khoản | Convert PR, tạo và phát hành PO |
| Nhận hàng | Receiving chịu trách nhiệm số lượng/tình trạng thực nhận | Post GR, ghi exception nếu lệch |
| Invoice matching | AP chịu trách nhiệm đối chiếu PO–GR–invoice | Xử lý match, block hoặc exception |
| Duyệt ngoại lệ | Process/Finance Owner theo authority | Approve disposition theo loại lỗi |
| Payment proposal | AP/Treasury chuẩn bị danh sách chi | Tạo payment batch, kiểm tra duplicate |
| Duyệt và xuất tệp | Checker/Approver và Releaser độc lập | Maker-checker, export gate và audit |

### 21.3. Thay đổi cần quản lý

- Requester phải cung cấp thông tin chuẩn ngay từ đầu.
- Buyer không còn tự phê duyệt nhu cầu mua.
- Receiving phải ghi nhận hàng đúng thời điểm và đúng PO.
- AP chỉ xử lý theo chứng từ ERP hoặc exception đã được duyệt.
- Budget Owner phải hiểu hạn mức và trách nhiệm phê duyệt.
- Treasury không nhận file chưa qua kiểm soát maker-checker.
- Process Owner chịu trách nhiệm backlog và điểm bàn giao P2P.
- Role cũ có quyền vừa tạo vừa duyệt cần được rà soát/thu hồi.

### 21.4. Kế hoạch chuyển đổi

1. Xác nhận Process Owner và role owner.
2. Phê duyệt RACI, approval matrix và SoD.
3. Mapping từng nhóm nhân viên sang role và data scope.
4. Đào tạo Requester, Buyer, Receiving, AP, Budget Owner và Treasury theo persona.
5. Thực hành end-to-end trên môi trường UAT.
6. Kiểm tra quyền đúng/sai và approval limit.
7. Chạy thử một chu kỳ PR–PO–GR–invoice–payment.
8. Cutover, thu hồi spreadsheet/approval cũ theo policy.
9. Hypercare theo backlog, matching exception và payment status.
10. Process Owner xác nhận adoption và chuyển giao vận hành.

### 21.5. Chỉ số sau go-live

- PR có đủ thông tin ngay lần đầu.
- PO được phát hành đúng hạn mức.
- GR được post đúng thời điểm.
- Invoice match rate và blocked invoice aging.
- Payment exception/duplicate prevention.
- Approval cycle time.
- Tỷ lệ giao dịch đi qua ERP thay vì email/spreadsheet.
- Số lỗi do nhầm trách nhiệm hoặc thiếu quyền.

## 22. Bộ biểu mẫu quản lý thay đổi trách nhiệm

### 22.1. Role and responsibility impact register

| Trường | Nội dung cần ghi |
|---|---|
| Impact ID | Mã tác động |
| Process/activity | Quy trình và bước công việc |
| Affected group/persona | Nhóm người dùng bị ảnh hưởng |
| As-Is responsibility | Trách nhiệm hiện tại |
| To-Be responsibility | Trách nhiệm tương lai |
| Action change | Thao tác thêm/bỏ/chuyển |
| Decision right change | Quyền quyết định/hạn mức mới |
| Access change | Role/scope cấp hoặc thu hồi |
| Impact level | Low/Medium/High/Critical |
| Skill/training need | Năng lực cần bổ sung |
| Owner/effective date | Người chịu trách nhiệm và ngày hiệu lực |
| Action/status | Hành động và trạng thái |

### 22.2. Responsibility transition matrix

| Process step | Current owner | Future R | Future A | Decision authority | ERP role/scope | Effective date | Evidence |
|---|---|---|---|---|---|---|---|
| [Step] | [Team/person] | [Role] | [Owner] | [Authority] | [Role/scope] | [Date] | [Approval/test] |

Ma trận này giúp kiểm tra rằng trách nhiệm mới có người nhận, quyền hệ thống và bằng chứng đi kèm. Nếu cột Future A hoặc Decision authority trống, cần làm rõ trước khi triển khai.

### 22.3. Decision log

| Trường | Nội dung |
|---|---|
| Decision ID | Mã quyết định |
| Process/issue | Quy trình hoặc vấn đề |
| Decision required | Điều cần quyết định |
| Options | Các lựa chọn |
| Evidence/impact | Bằng chứng và tác động |
| Decision owner | Người có thẩm quyền |
| Consulted | Các bên tham vấn |
| Decision/date | Quyết định và thời điểm |
| Action owner/due date | Người thực hiện và hạn |
| Communication | Nhóm cần thông báo |

### 22.4. Training and readiness tracker

| Nhóm | Role/persona | Khóa học/thực hành | Kết quả | Access ready | Manager confirmation | Gap/action |
|---|---|---|---|---|---|---|
| [Team] | [Role] | [Course/test] | [Pass/Fail] | [Yes/No] | [Name/date] | [Action] |

Không cấp quyền production chỉ dựa trên việc đã tham dự lớp. Với quyền nhạy cảm, cần kết quả thực hành và approval theo policy.

## 23. Ma trận kiểm thử thay đổi trách nhiệm và quyền quyết định

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| OCM-01 | Mỗi process không có owner | Readiness gap được phát hiện; chưa chốt To-Be |
| OCM-02 | Một activity không có Responsible | RACI bị trả lại để phân công |
| OCM-03 | Một activity có nhiều Accountable không rõ | Làm rõ một A hoặc cơ chế đồng quyết định |
| OCM-04 | Quyền quyết định không có hạn mức/phạm vi | Decision matrix chưa được phê duyệt |
| OCM-05 | Role ERP được cấp trước khi nhiệm vụ được duyệt | Chặn provisioning |
| OCM-06 | Người tạo giao dịch tự phê duyệt giao dịch bị SoD cấm | Bị từ chối và audit |
| OCM-07 | Mover event thêm role mới nhưng không kết thúc role cũ | Reconciliation phát hiện quyền cũ còn |
| OCM-08 | Delegation hết hạn nhưng vẫn duyệt được | Test fail; thu hồi delegation |
| OCM-09 | User được cấp chức năng nhưng scope sai pháp nhân | Negative access test phải chặn |
| OCM-10 | Exception không có owner | Queue/escalation phát hiện |
| OCM-11 | Quy trình To-Be thay đổi nhưng SOP chưa cập nhật | Readiness gap |
| OCM-12 | Nhóm người dùng không được truyền thông về authority mới | Communication coverage gap |
| OCM-13 | Người dùng tham dự lớp nhưng không thực hành được | Training competence chưa đạt |
| OCM-14 | Super User được cấp quyền admin ngoài nhiệm vụ | SoD/least privilege check fail |
| OCM-15 | Manager chưa xác nhận phân công và lịch đào tạo | Readiness chưa đạt |
| OCM-16 | Cutover không xác định hệ thống nào là source of truth | No-Go cho giao dịch bị ảnh hưởng |
| OCM-17 | Quyền tạm trong cutover không có expiry | Chặn sign-off |
| OCM-18 | Hết hypercare nhưng ticket critical còn mở | Chưa bàn giao vận hành |
| OCM-19 | Adoption report chỉ đo login | Báo cáo không đủ chứng minh thay đổi hành vi |
| OCM-20 | RACI thay đổi nhưng role/workflow/training không cập nhật | Change impact chưa đóng |

## 24. Đo lường và báo cáo adoption

### 24.1. Bộ chỉ số tham khảo

| Chỉ số | Công thức/nguồn | Cách diễn giải |
|---|---|---|
| Role readiness | User có role đúng / user cần role | Đo sẵn sàng quyền |
| Training completion | Người hoàn tất / người được yêu cầu | Đo độ bao phủ đào tạo |
| Competency pass rate | Người đạt thực hành / người được đánh giá | Đo năng lực thực tế |
| Workflow adoption | Giao dịch đi đúng workflow / giao dịch thuộc scope | Đo mức dùng quy trình chuẩn |
| Off-system transaction rate | Giao dịch ngoài ERP / giao dịch thuộc scope | Phát hiện workaround ngoài kiểm soát |
| First-time-right rate | Giao dịch không cần sửa / tổng giao dịch | Đo chất lượng thao tác/dữ liệu |
| Approval SLA | Approval đúng hạn / tổng approval | Đo khả năng ra quyết định |
| Exception ownership | Exception có owner / tổng exception | Đo tính rõ trách nhiệm |
| Access residual rate | User còn role cũ / user đã điều chuyển | Đo hiệu quả mover process |
| Support demand trend | Ticket theo role/process và thời gian | Nhận diện điểm cần coaching hoặc sửa thiết kế |

### 24.2. Cách đọc chỉ số

- Training completion cao nhưng first-time-right thấp có thể cho thấy đào tạo chưa đủ thực hành hoặc quy trình khó dùng.
- Login cao nhưng workflow adoption thấp có thể cho thấy người dùng vẫn làm ngoài ERP.
- Approval SLA thấp có thể do decision rights chưa rõ, hạn mức chưa hợp lý hoặc approver quá tải.
- Exception ownership thấp cho thấy RACI hoặc queue management chưa hoàn chỉnh.
- Access residual rate cao cho thấy quy trình mover/deprovisioning chưa đồng bộ.

Không quy kết nguyên nhân chỉ từ một chỉ số. Phải phân tích theo nhóm, loại giao dịch và phản hồi thực tế.

## 25. Bài tập thực hành

### Đề bài

Một doanh nghiệp triển khai ERP cho P2P và Inventory. Mô hình hiện tại cho phép Buyer tạo PO và gửi email cho quản lý duyệt; kho ghi nhận hàng trên hệ thống riêng; AP tự hỏi kho để xác minh receipt. Sau go-live dự kiến:

- Requester tạo PR.
- Budget Owner duyệt nhu cầu.
- Buyer tạo PO.
- Warehouse post GR.
- AP xử lý invoice matching.
- Finance Manager duyệt ngoại lệ theo hạn mức.
- Treasury thực hiện payment theo maker-checker.
- Inventory Control quản lý stock accuracy và count variance.

Trong workshop, các vấn đề sau được nêu:

1. Buyer muốn tiếp tục tự duyệt PO để không chậm.
2. Warehouse không muốn chịu trách nhiệm khi số lượng nhận khác packing list.
3. AP cho rằng lỗi GR là trách nhiệm của kho nên không cần theo dõi.
4. Finance Manager chưa rõ khi nào phải escalated.
5. Một số nhân viên giữ quyền ở cả hai kho sau khi điều chuyển.
6. Người dùng đã học lý thuyết nhưng chưa thực hành exception.

Hãy:

1. Xác định Process Owner và các owner chuyên môn.
2. Lập RACI cho PR, PO, GR, invoice matching, exception và payment.
3. Xác định decision rights và các điểm cần approval/SoD.
4. Lập change impact register cho Buyer, Warehouse, AP, Finance và Treasury.
5. Đề xuất communication/training theo từng persona.
6. Xác định readiness gap và điều kiện chưa được bỏ qua trước go-live.
7. Chọn ít nhất năm chỉ số adoption để theo dõi trong hypercare.

### Gợi ý tự đối chiếu

1. P2P Process Owner chịu trách nhiệm đầu-cuối; Inventory/Warehouse Owner chịu trách nhiệm physical inventory; Finance Owner chịu trách nhiệm financial control; Treasury Owner chịu trách nhiệm payment; Data Owner chịu trách nhiệm supplier/item master; IT/Integration Owner chịu trách nhiệm interface.
2. Requester R tạo PR; Budget Owner A duyệt nhu cầu; Buyer R tạo PO; người có authority độc lập A duyệt PO; Warehouse R post GR; AP R invoice matching; Process/Finance Owner A quyết định exception theo policy; Treasury maker/checker tách biệt cho payment.
3. Buyer không tự duyệt PO thuộc SoD; GR variance cần reason/evidence; invoice block cần exception owner; Finance Manager có threshold và escalation; payment cần maker-checker.
4. Buyer mất quyền tự duyệt; Warehouse nhận trách nhiệm ghi receipt và discrepancy; AP dùng chứng từ ERP; Finance có decision matrix; Treasury có quyền release theo role; nhân viên điều chuyển phải thu hồi scope kho cũ.
5. Buyer học PR/PO/approval boundary; Warehouse học scan/GR/variance; AP học matching/hold/exception; Finance học approval/escalation; Treasury học maker-checker/status; manager học RACI và KPI.
6. Chưa go-live nếu chưa có owner, approval matrix, role/scope đúng, SoD, test exception, training competency, support và source of truth rõ.
7. Workflow adoption, first-time-right, GR accuracy, invoice match rate, approval SLA, exception aging, access residual rate và off-system transaction rate.

## 26. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ đổi màn hình, không đổi trách nhiệm | Quy trình mới nhưng cách làm cũ | Chốt As-Is/To-Be và process owner |
| Dùng chức danh thay cho phân công thực tế | RACI không phản ánh công việc | Xác minh nhiệm vụ, scope và authority |
| Không có một accountable owner | Exception bị đẩy qua lại | Xác định A và escalation |
| Cấp quyền trước khi phê duyệt role | Quyền không gắn với trách nhiệm | Role catalog và access governance |
| Thêm role mới mà không thu hồi role cũ | Privilege creep | Mover/leaver và access reconciliation |
| Đào tạo giống nhau cho mọi người | Người dùng không học đúng nhiệm vụ | Persona-based training |
| Đo adoption bằng login | Không biết người dùng có làm đúng quy trình | Đo workflow, quality và outcome |
| Coi phản hồi là chống đối | Bỏ qua lỗi thiết kế thật | Phân loại nguyên nhân và xác minh |
| Không cập nhật KPI sau thay đổi | Hành vi bị kéo về cách làm cũ | Đồng bộ performance management |
| Để quyền quyết định mơ hồ | Chậm xử lý và phê duyệt sai | Decision matrix và threshold |
| Không phân tách SoD | Tăng rủi ro gian lận/sai sót | Role conflict analysis |
| Không bàn giao ownership sau dự án | Mô hình thay đổi mất hiệu lực | Handover và governance thường xuyên |

## 27. Checklist nghiệm thu thay đổi trách nhiệm và quyền quyết định

- [ ] As-Is được khảo sát từ thực tế công việc, giao dịch và quyền.
- [ ] To-Be xác định process owner, functional owner, data owner và control owner.
- [ ] Trách nhiệm, thao tác, quyền quyết định được phân biệt.
- [ ] Mỗi hoạt động có R/A/C/I rõ và không có khoảng trống trách nhiệm.
- [ ] Decision matrix có trigger, owner, threshold, evidence và escalation.
- [ ] Delegation có phạm vi, hạn mức và ngày hết hạn.
- [ ] Role catalog phản ánh đúng nhiệm vụ, scope và SoD.
- [ ] Quyền cũ được thu hồi khi thay đổi nhiệm vụ/đơn vị.
- [ ] Workflow và approval configuration khớp RACI/decision matrix.
- [ ] Exception ownership và SLA được xác định.
- [ ] Change impact assessment bao phủ people/process/organization/decision/technology/data/control.
- [ ] Communication plan theo stakeholder và mốc thời gian.
- [ ] Training plan theo persona và có đánh giá thực hành.
- [ ] Sponsor, Line Manager và Change Network có nhiệm vụ rõ.
- [ ] Resistance/feedback được ghi nhận, phân loại và xử lý.
- [ ] Readiness có evidence, owner, status và due date.
- [ ] Cutover xác định source of truth, quyền tạm và trách nhiệm chuyển tiếp.
- [ ] Super User không được cấp quyền vượt nhiệm vụ.
- [ ] Hypercare có support roster, ticket routing và exception monitoring.
- [ ] Adoption đo workflow, chất lượng, SLA và hành vi ngoài ERP.
- [ ] RACI, role, SOP, training và control matrix được cập nhật đồng bộ.
- [ ] Ownership được bàn giao cho vận hành và có lịch review sau dự án.

**Điểm cốt lõi:** Thay đổi ERP chỉ bền vững khi tổ chức thay đổi rõ ai chịu trách nhiệm, ai thực hiện và ai được quyết định. RACI làm rõ công việc; decision matrix làm rõ thẩm quyền; role và data scope biến trách nhiệm thành quyền hệ thống; truyền thông và đào tạo giúp người dùng thực hiện đúng; readiness, hypercare và adoption metrics chứng minh mô hình mới đã đi vào vận hành. Các thành phần này phải được cập nhật cùng nhau mỗi khi quy trình hoặc tổ chức thay đổi.
