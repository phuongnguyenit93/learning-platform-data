# Điều tra lỗi tái diễn và chuyển biện pháp tạm thời thành thay đổi có kiểm thử hồi quy

## 1. Mục tiêu của quản lý lỗi sau bàn giao

Trong phạm vi **ERP_IMPLEMENTATION**, sau khi dự án hoàn tất cutover, Hypercare và bàn giao cho đội hỗ trợ thường xuyên, hệ thống tiếp tục phát sinh sự cố trong điều kiện vận hành thực tế. Một lỗi có thể được xử lý tạm thời để khôi phục giao dịch, nhưng sau đó xuất hiện lại ở cùng quy trình, cùng module hoặc một địa điểm khác. Nếu đội hỗ trợ chỉ đóng từng ticket riêng lẻ, tổ chức sẽ phải lặp lại thao tác xử lý, phụ thuộc vào cá nhân biết workaround và chịu rủi ro lỗi quay lại trong kỳ đóng sổ, thanh toán, giao hàng hoặc sản xuất.

**Điều tra lỗi tái diễn và chuyển biện pháp tạm thời thành thay đổi có kiểm thử hồi quy** là quá trình nhận diện các incident có quan hệ, mở problem record, phân tích nguyên nhân gốc, ghi nhận known error và workaround an toàn, đánh giá phương án khắc phục lâu dài, thực hiện thay đổi qua governance, kiểm thử cả luồng bị ảnh hưởng và các luồng phụ thuộc, sau đó triển khai, theo dõi và xác nhận lỗi không tái diễn.

Mục tiêu không chỉ là giảm số ticket. Tổ chức cần loại bỏ hoặc giảm nguyên nhân khiến sự cố lặp lại, bảo đảm workaround được quản lý tới khi thay thế, và chứng minh thay đổi không làm hỏng chức năng đang hoạt động.

Sau bài học, người học có thể:

1. Nhận diện và nhóm các incident có cùng triệu chứng hoặc nguyên nhân nghi ngờ.
2. Phân biệt incident, problem, known error, workaround và change request.
3. Thu thập bằng chứng và phân tích nguyên nhân gốc có thể kiểm chứng.
4. Quản lý workaround với owner, giới hạn, phê duyệt, thời hạn và đối soát.
5. Đánh giá phương án khắc phục lâu dài và tác động liên quy trình.
6. Chuyển kết quả điều tra thành change request có tiêu chí chấp nhận.
7. Thiết kế kiểm thử xác nhận và regression test theo dependency.
8. Kiểm soát release, rollback, monitoring và xác nhận hiệu quả sau triển khai.
9. Bàn giao known error, tài liệu và trách nhiệm cho đội vận hành.

## 2. Các khái niệm và mối quan hệ

### 2.1. Incident

Incident là sự kiện làm gián đoạn hoặc suy giảm dịch vụ, giao dịch hoặc quy trình nghiệp vụ. Mục tiêu của incident management là khôi phục hoạt động và giảm tác động trong thời gian phù hợp. Incident có thể được giải quyết bằng workaround trước khi nguyên nhân gốc được xử lý.

Ví dụ: người dùng không thể ghi sổ hóa đơn, interface không chuyển confirmation, báo cáo tồn kho không cập nhật hoặc workflow phê duyệt bị treo.

### 2.2. Problem

Problem là nguyên nhân chưa biết hoặc nguyên nhân gốc đứng sau một hay nhiều incident. Problem management tập trung tìm hiểu vì sao sự cố xảy ra, vì sao biện pháp hiện tại chưa ngăn được tái diễn và cần thay đổi gì để giảm xác suất hoặc tác động.

Một problem có thể liên kết nhiều incident. Một incident nghiêm trọng cũng có thể mở problem ngay cả khi chưa tái diễn, nếu rủi ro tái diễn cao hoặc nguyên nhân cần được xử lý dài hạn.

### 2.3. Known error

Known error là problem đã được phân tích đủ để biết nguyên nhân hoặc cơ chế gây lỗi, dù chưa có permanent fix. Hồ sơ known error cần mô tả triệu chứng, điều kiện xảy ra, tác động, workaround đã được xác nhận, giới hạn áp dụng và cách chuyển cấp.

Không đánh dấu known error chỉ vì nhóm hỗ trợ đoán được nguyên nhân. Cần có bằng chứng đủ để người khác nhận diện và xử lý nhất quán.

### 2.4. Workaround

Workaround là biện pháp tạm thời giúp khôi phục hoặc duy trì dịch vụ khi nguyên nhân chưa được loại bỏ. Workaround có thể là quy trình thủ công, thao tác có kiểm soát, chuyển giao sang một luồng thay thế hoặc giới hạn tạm thời một chức năng.

Workaround phải có phạm vi, người phê duyệt, owner, hướng dẫn, kiểm soát bù, thời hạn và phương pháp đối soát. Workaround không đồng nghĩa với permanent fix và không được tự động coi là trạng thái kết thúc của problem.

### 2.5. Change request

Change request là yêu cầu thay đổi có kiểm soát đối với cấu hình, code, interface, dữ liệu chuẩn, quyền, báo cáo, quy trình hoặc hạ tầng. Change phải có lý do, phạm vi, impact assessment, test evidence, phê duyệt, kế hoạch triển khai và rollback.

Không phải mọi problem đều cần thay đổi phần mềm. Có thể nguyên nhân nằm ở master data, tài liệu, đào tạo, phân quyền, giám sát hoặc quy trình vận hành. Khi cần thay đổi production, phải dùng change control phù hợp.

### 2.6. Quan hệ giữa các đối tượng

~~~text
Incident A ----+
Incident B ----+----> Problem record
Incident C ----+           |
                           v
                     Root cause analysis
                           |
                +----------+----------+
                |                     |
                v                     v
           Known error          Corrective option
                |                     |
                v                     v
           Workaround           Change request
                                      |
                                      v
                               Test / regression
                                      |
                                      v
                                Release / verify
                                      |
                                      v
                             Monitor recurrence
~~~

Incident có thể đóng sau khi dịch vụ được khôi phục, trong khi problem và change tiếp tục mở. Các ID phải liên kết để người dùng, support và auditor truy vết được từ ticket ban đầu tới thay đổi cuối cùng.

## 3. Nhận diện và nhóm lỗi tái diễn

### 3.1. Dấu hiệu tái diễn

Một vấn đề có thể được xem xét là tái diễn khi:

- Nhiều incident có cùng triệu chứng hoặc thông báo lỗi.
- Cùng loại giao dịch thất bại sau một workaround.
- Lỗi xuất hiện theo chu kỳ, ví dụ cuối ngày, cuối tháng hoặc khi chạy batch.
- Cùng interface, job, workflow hoặc report gặp lỗi ở nhiều đơn vị.
- Một nhóm người dùng liên tục cần hỗ trợ cùng nhiệm vụ.
- Ticket đã resolved nhưng được mở lại hoặc tạo mới với cùng nguyên nhân.
- Một workaround được sử dụng thường xuyên hoặc kéo dài quá thời hạn.

Không chỉ dựa vào tiêu đề ticket. Hai ticket có thể dùng từ ngữ khác nhau nhưng cùng nguyên nhân; ngược lại, cùng thông báo lỗi có thể xuất phát từ các nguyên nhân khác nhau.

### 3.2. Các trường dùng để nhóm

| Trường | Cách sử dụng |
|---|---|
| Process/module | P2P, O2C, R2R, Inventory, Production, Asset, HR. |
| Symptom/error code | Chuẩn hóa thông báo và kết quả bất thường. |
| Transaction type | Invoice, PO, goods movement, journal, confirmation. |
| Object/reference | Document ID, material, partner, order, correlation ID. |
| Time pattern | Theo ca, ngày, kỳ, batch window hoặc sau release. |
| Site/legal entity | Phân biệt phạm vi tổ chức và địa điểm. |
| Release/config version | Xác định lỗi xuất hiện sau thay đổi nào. |
| Resolver group | Nhóm từng xử lý và hành động đã áp dụng. |
| Workaround | Biện pháp tạm thời đã dùng và kết quả. |
| Root cause hypothesis | Nhóm nguyên nhân nghi ngờ để điều tra. |

### 3.3. Quy tắc nhóm

- Gom các incident có bằng chứng cho thấy cùng một cơ chế lỗi.
- Giữ incident riêng nếu chỉ giống triệu chứng nhưng khác nguyên nhân.
- Liên kết incident tới problem thay vì gộp mất lịch sử từng giao dịch.
- Chọn một problem owner chịu trách nhiệm điều phối.
- Ghi rõ phạm vi và tiêu chí mở rộng nhóm khi phát hiện site/module khác.
- Tách problem con khi một nguyên nhân chung tạo ra nhiều nhánh khắc phục độc lập.

### 3.4. Phát hiện bằng dữ liệu

Có thể dùng dashboard hoặc truy vấn ITSM để tìm:

- Ticket cùng error code hoặc module trong khoảng thời gian.
- Ticket reopened hoặc có cùng transaction type.
- Tỷ lệ incident sau mỗi release.
- Workaround đang được dùng và số ngày tồn tại.
- Ticket phát sinh quanh batch, interface hoặc closing window.
- Nhóm người dùng có tỷ lệ lỗi thao tác cao bất thường.

Phân tích số lượng phải đi kèm số giao dịch. Mười lỗi trên một trăm giao dịch khác với mười lỗi trên một triệu giao dịch. Cần tính tỷ lệ và mức độ tác động, không chỉ số đếm.

## 4. Tiếp nhận và khởi tạo Problem Record

### 4.1. Khi nào mở problem?

Mở problem record khi có một hoặc nhiều điều kiện:

- Incident lặp lại sau khi đã khôi phục.
- Một incident có tác động nghiêm trọng hoặc rủi ro tái diễn cao.
- Workaround có chi phí, rủi ro hoặc thao tác thủ công đáng kể.
- Nhiều quy trình/đơn vị bị ảnh hưởng bởi cùng một nguyên nhân.
- Cần điều tra liên nhóm hoặc nhà cung cấp.
- Cần thay đổi dài hạn nhưng chưa xác định được giải pháp.
- Có lỗi tiềm ẩn về dữ liệu, kiểm soát hoặc audit trail.

### 4.2. Nội dung problem record

| Trường | Nội dung |
|---|---|
| Problem ID | Mã duy nhất |
| Title | Mô tả ngắn cơ chế hoặc triệu chứng lặp |
| Linked incidents | Danh sách incident liên quan |
| First/last occurrence | Lần đầu và gần nhất |
| Frequency | Tần suất và xu hướng |
| Scope | Module, site, legal entity, user group |
| Business impact | Quy trình, tài chính, khách hàng, kiểm soát |
| Known workaround | Biện pháp tạm thời đã xác nhận |
| Root cause status | Unknown, investigating, confirmed |
| Problem owner | Người chịu trách nhiệm điều phối |
| Resolver groups | Các nhóm chuyên môn tham gia |
| Risk/priority | Mức độ ưu tiên của problem |
| Target date | Mốc phân tích và xử lý |
| Change reference | Change request liên quan nếu có |
| Closure criteria | Điều kiện đóng problem |

### 4.3. Phân biệt priority của incident và problem

Incident priority thường phản ánh mức độ khẩn cấp để khôi phục dịch vụ hiện tại. Problem priority phản ánh rủi ro và mức độ cần loại bỏ nguyên nhân tái diễn, có thể xét tần suất, tác động tích lũy, chi phí workaround và khả năng gây sự cố nghiêm trọng.

Một incident đơn lẻ đã được khôi phục có thể có priority thấp, nhưng problem đứng sau nó vẫn cần ưu tiên cao nếu có thể gây sai lệch tài chính diện rộng trong kỳ tiếp theo.

## 5. Bảo vệ vận hành trong khi điều tra

### 5.1. Containment trước permanent fix

Khi lỗi còn gây tác động, ưu tiên ngăn tác động lan rộng:

- Dừng hoặc giới hạn luồng giao dịch bị lỗi theo quyết định của owner.
- Giữ chứng từ ở trạng thái an toàn, tránh ghi sổ hoặc thanh toán sai.
- Chặn retry tự động nếu có nguy cơ tạo duplicate và đã được technical owner xác nhận.
- Chuyển sang phương án thủ công được phê duyệt nếu đáp ứng kiểm soát.
- Thông báo người dùng về phạm vi, việc cần dừng và đầu mối hỗ trợ.
- Bảo toàn log, transaction reference và audit trail.

Containment nhằm bảo vệ hoạt động ngay lập tức. Nó không chứng minh nguyên nhân đã được xử lý.

Nếu giao dịch timeout hoặc không rõ đã được ghi nhận ở hệ thống đích hay chưa, không retry mù. Trước tiên tra cứu source ID, correlation ID, target document và trạng thái queue; chỉ replay khi đã xác định request cũ chưa được commit và cơ chế retry được technical owner phê duyệt. Quy tắc này đặc biệt quan trọng với hóa đơn, goods movement, payment instruction và confirmation sản xuất.

### 5.2. Đánh giá workaround

Trước khi sử dụng workaround, xác nhận:

1. Workaround có được process/control owner phê duyệt không?
2. Phạm vi giao dịch và người dùng áp dụng là gì?
3. Có giới hạn giá trị, số lượng, thời gian hoặc địa điểm không?
4. Ai thực hiện và ai kiểm tra độc lập?
5. Bằng chứng nào phải lưu?
6. Làm thế nào để đối soát sau khi hệ thống phục hồi?
7. Khi nào phải dừng workaround và escalation?
8. Ngày hết hạn và owner loại bỏ là ai?

### 5.3. Không biến workaround thành quy trình ngầm

Nếu workaround được dùng liên tục mà không có tài liệu hoặc phê duyệt, tổ chức có thể tạo ra một quy trình song song khó kiểm soát. Mỗi workaround phải có mã, trạng thái, ngày review và liên kết tới problem. Khi thay đổi lâu dài được phát hành, phải cập nhật hướng dẫn và thu hồi workaround cũ.

### 5.4. Rủi ro cần theo dõi

- Giao dịch bị nhập trùng khi hệ thống phục hồi.
- Sai lệch tồn kho hoặc công nợ do ghi nhận ngoài hệ thống.
- Phê duyệt không có audit trail.
- Người dùng chia sẻ tài khoản để vượt lỗi quyền.
- File thủ công bị sửa hoặc thất lạc.
- Workaround vượt giới hạn do khối lượng tăng.
- Dữ liệu nhập bù không được đối chiếu với hệ thống nguồn/đích.

## 6. Thu thập bằng chứng và dựng timeline

### 6.1. Bằng chứng nghiệp vụ

- Requirement, acceptance criteria và quyết định thiết kế.
- SOP, work instruction, policy và control matrix.
- Chứng từ, transaction ID, trạng thái và giá trị.
- Người thực hiện, người phê duyệt và thời điểm.
- Kết quả mong đợi so với thực tế.
- Tác động tới khách hàng, nhà cung cấp, sản xuất và tài chính.
- Workaround đã áp dụng và kết quả.

### 6.2. Bằng chứng kỹ thuật

- Release, transport và configuration version.
- Application log, interface log, job log và queue status.
- Source ID, correlation ID và target document ID.
- Database/query evidence được lấy bởi người có thẩm quyền.
- Monitoring, latency, error rate và resource utilization.
- Access/audit log và thay đổi role.
- Dependency với middleware, WMS, MES, bank hoặc reporting platform.

### 6.3. Timeline

Lập timeline theo timezone thống nhất:

| Thời điểm | Sự kiện | Bằng chứng | Người/nhóm | Tác động |
|---|---|---|---|---|
| T0 | Incident đầu tiên | Ticket, log | User/site | Giao dịch bị ảnh hưởng |
| T1 | Workaround áp dụng | Approval, offline register | Process owner | Khôi phục tạm |
| T2 | Incident tái diễn | Ticket mới, transaction ID | Support | Tác động lặp |
| T3 | Phát hiện pattern | Trend report | Problem owner | Mở problem |
| T4 | Thử nghiệm nguyên nhân | Test log/config | Resolver team | Xác nhận/loại giả thuyết |
| T5 | Change được duyệt | Change record | CAB/owner | Cho phép triển khai |
| T6 | Retest và release | Test evidence/deploy log | IT/business | Xác minh |
| T7 | Theo dõi sau release | KPI/incident trend | Support/process owner | Đánh giá hiệu quả |

### 6.4. Bảo vệ bằng chứng

- Không xóa log hoặc ticket trùng; liên kết và ghi rõ quan hệ.
- Không đưa mật khẩu, token hoặc dữ liệu nhạy cảm vào problem record.
- Mask thông tin cá nhân/đối tác trong tài liệu dùng chung.
- Ghi nguồn, thời điểm và người trích xuất bằng chứng.
- Giữ bản cấu hình trước và sau thay đổi.
- Lưu evidence ở kho được phân quyền và theo retention policy.

## 7. Phân tích nguyên nhân gốc (Root Cause Analysis)

### 7.1. Phân biệt triệu chứng, nguyên nhân trực tiếp và nguyên nhân gốc

- **Triệu chứng:** điều người dùng nhìn thấy, ví dụ invoice bị block.
- **Nguyên nhân trực tiếp:** điều kiện ngay trước khi lỗi xảy ra, ví dụ tolerance check trả về mismatch.
- **Nguyên nhân gốc:** cơ chế hoặc quyết định nền làm phát sinh nguyên nhân trực tiếp, ví dụ mapping đơn vị tiền tệ khiến giá trị PO và invoice bị so sánh sai.
- **Yếu tố góp phần:** điều làm tăng xác suất hoặc mức độ tác động, ví dụ thiếu monitoring, hướng dẫn lỗi thời hoặc thiếu người review mapping.

Root cause phải giải thích được vì sao lỗi xảy ra, vì sao workaround hiện tại chỉ xử lý triệu chứng và điều gì cần thay đổi để ngăn tái diễn. Không dừng ở câu “người dùng nhập sai” hoặc “hệ thống bị lỗi”.

### 7.2. Phương pháp 5 Whys

Đặt câu hỏi “vì sao” liên tiếp dựa trên bằng chứng, không biến phương pháp thành chuỗi suy đoán. Ví dụ:

1. Vì sao hóa đơn hợp lệ bị block? Vì kết quả đối chiếu cho thấy chênh lệch giá.
2. Vì sao hệ thống tính chênh lệch? Vì PO dùng đơn vị tính khác invoice line.
3. Vì sao hai đơn vị không được quy đổi? Vì conversion factor của vật tư chưa có hiệu lực.
4. Vì sao dữ liệu thiếu lọt qua kiểm soát? Vì checklist master data không kiểm tra UOM conversion cho nhóm vật tư này.
5. Vì sao checklist không bao phủ? Vì tiêu chí dữ liệu được xây dựng theo luồng hàng hóa chuẩn, chưa bao gồm nhóm vật tư mua theo đơn vị thay thế.

Giả thuyết ở mỗi bước phải được xác minh bằng dữ liệu, cấu hình, log hoặc phỏng vấn. Nếu câu trả lời không có bằng chứng, ghi là giả thuyết cần kiểm tra.

### 7.3. Fishbone/Cause-and-effect

Có thể nhóm nguyên nhân theo:

- **People:** năng lực, đào tạo, phân công, tải công việc.
- **Process:** quy trình, điểm bàn giao, phê duyệt, ngoại lệ.
- **Technology:** cấu hình, code, interface, job, performance.
- **Data:** master data, mapping, chất lượng và thời điểm.
- **Environment:** network, thiết bị, release, batch window.
- **Governance:** owner, policy, change control, monitoring và SLA.

Không mặc định nhóm People là nguyên nhân chính. Phân tích phải xem xét toàn bộ hệ thống công việc.

### 7.4. Fault tree và phân tích dependency

Với lỗi phức tạp, phân rã điều kiện cần để lỗi xảy ra. Ví dụ, duplicate invoice có thể cần đồng thời:

- Hai request cùng tham chiếu một invoice nguồn.
- Cơ chế kiểm tra duplicate không nhận diện được key.
- Retry tạo chứng từ mới thay vì truy vấn kết quả trước.
- Không có reconciliation phát hiện hai chứng từ cùng nguồn.

Fault tree giúp tìm nhiều điểm phòng ngừa. Permanent fix có thể cần hơn một thay đổi, ví dụ sửa duplicate key, bổ sung idempotency và cảnh báo reconciliation.

### 7.5. Xác nhận root cause

Một nguyên nhân chỉ nên được xác nhận khi:

1. Có bằng chứng liên kết tới incident.
2. Có thể tái hiện hoặc giải thích nhất quán các trường hợp đã xảy ra.
3. Khi loại bỏ điều kiện nguyên nhân, lỗi không còn xảy ra trong test có kiểm soát.
4. Các giả thuyết cạnh tranh đã được kiểm tra hoặc ghi rõ chưa loại trừ.
5. Functional/technical owner và process owner thống nhất kết luận theo phạm vi.

Nếu không thể tái hiện, vẫn có thể kết luận dựa trên log và bằng chứng đầy đủ, nhưng phải ghi mức độ chắc chắn và giới hạn điều tra.

## 8. Quản lý Known Error và workaround

### 8.1. Nội dung Known Error Record

| Trường | Nội dung |
|---|---|
| Known error ID | Mã duy nhất |
| Linked problem | Problem ID |
| Symptom | Triệu chứng người dùng có thể nhận diện |
| Trigger/condition | Điều kiện hoặc giao dịch làm lỗi xuất hiện |
| Scope | Module, release, site, role |
| Root cause | Nguyên nhân đã xác nhận hoặc mức độ chắc chắn |
| Business impact | Tác động và rủi ro |
| Workaround | Hướng dẫn tạm thời đã được duyệt |
| Restrictions | Giới hạn, trường hợp không áp dụng |
| Approver | Người phê duyệt workaround |
| Owner | Người duy trì nội dung |
| Expiry/review date | Ngày hết hạn hoặc review |
| Permanent fix/change | Change ID hoặc kế hoạch dài hạn |
| Evidence | Test, approval và reconciliation |

### 8.2. Tiêu chí workaround có thể chấp nhận

- Giảm được tác động đã xác định.
- Không tạo rủi ro lớn hơn lỗi ban đầu.
- Không bỏ qua kiểm soát bắt buộc.
- Có người thực hiện và người kiểm tra độc lập khi cần.
- Có giới hạn về số lượng, giá trị, vai trò và thời gian.
- Có thể đối soát đầy đủ.
- Có kế hoạch chấm dứt.

Nếu không có workaround an toàn, cần dừng giao dịch bị ảnh hưởng, kích hoạt continuity plan hoặc escalte tới business owner. Không bắt người dùng tự tìm đường vòng.

### 8.3. Vòng đời workaround

~~~text
Incident detected
       |
       v
Containment needed?
       |
       v
Assess workaround risk
       |
       v
Owner approval and scope
       |
       v
Publish controlled instructions
       |
       v
Monitor use and reconcile
       |
       v
Permanent change approved?
       |                  \
      Yes                  No
       |                    |
       v                    v
Deploy and verify       Review expiry/risk
       |
       v
Withdraw workaround and update knowledge
~~~

### 8.4. Review và hết hạn

Mỗi workaround cần ngày review. Khi tới hạn, owner phải quyết định gia hạn có căn cứ, thay bằng biện pháp khác hoặc dừng. Gia hạn phải đánh giá lại rủi ro và phê duyệt; không tự động kéo dài vô thời hạn.

Khi permanent fix đã được triển khai và xác minh:

- Cập nhật known error.
- Thu hồi hướng dẫn workaround khỏi vị trí hiện hành.
- Giữ lịch sử trong kho archive.
- Thông báo người dùng và key user.
- Kiểm tra giao dịch đang xử lý theo workaround.
- Đối soát các bản ghi thủ công chưa được chuyển đổi.

## 9. Đánh giá phương án khắc phục lâu dài

### 9.1. Các loại giải pháp

| Loại | Khi phù hợp | Ví dụ |
|---|---|---|
| Configuration fix | Rule, workflow, tolerance hoặc mapping cấu hình sai. | Sửa approval routing theo organization structure đã duyệt. |
| Code/extension fix | Logic phần mềm hoặc extension không đáp ứng tiêu chí. | Sửa xử lý duplicate event. |
| Integration fix | Mapping, retry, ordering hoặc acknowledgment sai. | Thêm idempotency key và status inquiry. |
| Master data correction | Dữ liệu nền thiếu/sai gây lỗi. | Chuẩn hóa UOM conversion theo data governance. |
| Process redesign | Quy trình mục tiêu không khả thi hoặc thiếu kiểm soát. | Bổ sung bước xác minh trước release hàng. |
| Authorization fix | Role hoặc SoD chưa đúng. | Điều chỉnh role theo nhiệm vụ được phê duyệt. |
| Monitoring/operations | Thiếu phát hiện sớm hoặc xử lý tự động an toàn. | Cảnh báo queue backlog trước SLA breach. |
| Training/documentation | Hướng dẫn hoặc năng lực là nguyên nhân. | Bổ sung bài thực hành theo tình huống lỗi. |

### 9.2. Tiêu chí chọn phương án

Đánh giá từng phương án theo:

- Loại bỏ được root cause hay chỉ giảm triệu chứng.
- Tác động tới quy trình, dữ liệu và kiểm soát.
- Phạm vi người dùng và đơn vị cần thay đổi.
- Rủi ro phát sinh và độ phức tạp triển khai.
- Tính tương thích với ERP release và tích hợp.
- Khả năng kiểm thử và rollback.
- Chi phí phát triển, vận hành và bảo trì.
- Thời gian triển khai so với rủi ro tiếp tục dùng workaround.
- Khả năng hỗ trợ sau bàn giao và phụ thuộc vendor.

### 9.3. So sánh workaround và permanent fix

| Tiêu chí | Workaround | Permanent fix |
|---|---|---|
| Mục đích | Giảm tác động tức thời. | Loại bỏ hoặc giảm nguyên nhân tái diễn. |
| Thời hạn | Có expiry/review date. | Có kế hoạch release và monitoring. |
| Kiểm soát | Thường cần bước bù và đối soát. | Kiểm soát được thiết kế vào giải pháp. |
| Rủi ro | Có thể tăng thao tác thủ công và sai sót. | Có rủi ro thay đổi, cần regression. |
| Bằng chứng | Approval, log, register và reconciliation. | Change approval, test, deployment và effectiveness evidence. |
| Kết thúc | Khi fix được xác minh hoặc workaround bị dừng. | Khi hiệu quả được theo dõi và problem đủ điều kiện đóng. |

Không gọi một thao tác thủ công lặp lại là permanent fix chỉ vì nó đã được viết thành SOP. Nếu nguyên nhân kỹ thuật vẫn tồn tại, problem vẫn phải được quản lý.

### 9.4. Phân tích lợi ích và rủi ro

Ước lượng:

- Số incident và giờ hỗ trợ hiện tại.
- Chi phí workaround mỗi kỳ.
- Tổn thất hoặc rủi ro tài chính/kiểm soát nếu tái diễn.
- Chi phí thay đổi, test, release và bảo trì.
- Rủi ro regression và thời gian downtime.
- Lợi ích giảm lỗi, giảm xử lý thủ công và tăng độ tin cậy.

Không chỉ so chi phí phát triển với số ticket. Một lỗi ít xảy ra nhưng có thể gây thanh toán sai, mất dữ liệu hoặc dừng sản xuất vẫn có thể cần xử lý ưu tiên.

## 10. Chuyển problem thành Change Request

### 10.1. Nội dung Change Request

| Trường | Nội dung |
|---|---|
| Change ID | Mã thay đổi duy nhất |
| Linked problem/incident | Các problem và incident liên quan |
| Business justification | Vì sao cần thay đổi |
| Root cause | Nguyên nhân đã xác nhận |
| Current behavior | Hành vi hiện tại và workaround |
| Proposed behavior | Hành vi sau thay đổi |
| Scope/components | Module, interface, report, role, data, site |
| Acceptance criteria | Điều kiện kiểm chứng được |
| Impact/dependencies | Quy trình và thành phần liên quan |
| Risk assessment | Rủi ro triển khai và regression |
| Test strategy | Unit, integration, regression, UAT |
| Deployment plan | Môi trường, thời điểm, owner |
| Rollback plan | Điều kiện và bước quay lui |
| Communication/training | Nhóm người dùng bị ảnh hưởng |
| Approvals | Business, technical, security/control, CAB |

### 10.2. Mô tả thay đổi theo hành vi

Không ghi change request chung chung như “fix lỗi invoice”. Mô tả:

- Điều kiện đầu vào nào đang tạo lỗi?
- Hệ thống hiện làm gì?
- Hệ thống phải làm gì sau thay đổi?
- Trường hợp nào phải tiếp tục bị block?
- Trường hợp nào được phép đi tiếp?
- Audit trail hoặc thông báo nào phải được tạo?
- Các hệ thống downstream nào cần nhận dữ liệu?

### 10.3. Tiêu chí chấp nhận

Acceptance criteria phải bao gồm:

- Trường hợp lỗi đã tái hiện trước đây.
- Trường hợp hợp lệ và trường hợp không hợp lệ.
- Trường hợp biên và ngoại lệ.
- Phân quyền và kiểm soát.
- Dữ liệu, báo cáo và interface liên quan.
- Kết quả mong đợi và bằng chứng.

### 10.4. Phê duyệt thay đổi

Phê duyệt tùy mức độ thay đổi:

- Process owner xác nhận hành vi nghiệp vụ.
- System/technical owner xác nhận giải pháp.
- Security/control owner xác nhận quyền và kiểm soát.
- Data owner xác nhận mapping/chất lượng dữ liệu.
- Business owner xác nhận tác động và ưu tiên.
- CAB/Change Manager phê duyệt lịch, rủi ro và triển khai theo governance.

Không triển khai production chỉ dựa trên đồng ý trong cuộc họp hoặc tin nhắn không có change record nếu quy trình tổ chức yêu cầu phê duyệt chính thức.

## 11. Phân tích tác động và dependency

### 11.1. Xác định phạm vi ảnh hưởng

Trước khi thay đổi, xác định:

- Module và chức năng trực tiếp.
- Quy trình upstream/downstream.
- Pháp nhân, plant, storage location và nhóm người dùng.
- Role, workflow và approval matrix.
- Master/reference data và mapping.
- Interface/API/message schema.
- Report, extract, reconciliation và analytics.
- Batch/job, monitoring và support runbook.
- Tài liệu, đào tạo và workaround hiện hành.

### 11.2. Ví dụ dependency

Một thay đổi duplicate check cho hóa đơn có thể ảnh hưởng:

~~~text
Supplier invoice intake
        |
        v
Duplicate detection rule
        |
        +------> AP posting
        |             |
        |             v
        |        Vendor open items
        |             |
        |             v
        |        Payment proposal
        |
        +------> Invoice interface / OCR
        |
        +------> Exception report / audit log
~~~

Thay đổi duplicate key có thể làm một số hóa đơn hợp lệ bị từ chối hoặc một số hóa đơn trùng vẫn lọt. Regression phải kiểm tra cả false positive và false negative, cùng luồng thanh toán và báo cáo.

### 11.3. Dependency register

| Dependency ID | Thành phần | Quan hệ | Owner | Kiểm tra cần có |
|---|---|---|---|---|
| DEP-01 | AP posting | Dùng kết quả duplicate check | AP functional | Hóa đơn hợp lệ ghi sổ, hóa đơn trùng bị chặn |
| DEP-02 | OCR/interface | Gửi invoice data | Integration owner | Mapping và retry không tạo duplicate |
| DEP-03 | Payment proposal | Chọn khoản phải trả | Finance owner | Block và payment status chính xác |
| DEP-04 | Audit/report | Truy vết và báo cáo | Reporting/control owner | Log và báo cáo phản ánh đúng |

Các ID chỉ minh họa cấu trúc. Dự án phải dùng reference và owner thực tế.

## 12. Thiết kế kiểm thử xác nhận và hồi quy

### 12.1. Vì sao cần regression test?

Một thay đổi có thể sửa đúng lỗi ban đầu nhưng làm thay đổi hành vi của chức năng khác dùng chung cấu hình, dữ liệu, API hoặc workflow. Regression testing xác minh các chức năng đang hoạt động vẫn đáp ứng yêu cầu sau khi có thay đổi.

Regression scope phải dựa trên dependency và rủi ro, không chỉ chạy lại test case đã fail. Ví dụ, sửa duplicate invoice rule cần kiểm tra invoice hợp lệ, invoice trùng, credit memo, invoice interface, AP posting, payment block, payment proposal và audit report.

### 12.2. Các lớp kiểm thử

| Lớp | Mục đích | Người thực hiện thường gặp |
|---|---|---|
| Unit/component test | Xác minh logic hoặc cấu hình trong phạm vi nhỏ. | Developer/configuration owner |
| Functional test | Xác minh chức năng theo acceptance criteria. | Functional team/key user |
| Integration test | Xác minh luồng nguồn-đích, message và trạng thái. | Integration team |
| Regression test | Xác minh chức năng hiện có không bị ảnh hưởng. | Test lead, functional, key user |
| Security/authorization test | Xác minh quyền đúng và quyền bị cấm. | IAM/security, business owner |
| Data/reconciliation test | Xác minh dữ liệu, số dư, mapping và báo cáo. | Data owner, Finance, operations |
| Performance test | Xác minh thời gian và khối lượng khi thay đổi ảnh hưởng tải. | Technical/performance team |
| UAT/operational validation | Xác nhận người dùng có thể hoàn thành công việc thực tế. | Process owner, business user |

Không phải change nào cũng cần tất cả lớp test. Test strategy phải giải thích lớp nào áp dụng, lớp nào không áp dụng và lý do.

### 12.3. Chọn regression scope theo rủi ro

Xem xét:

- Mức độ trọng yếu của quy trình.
- Phạm vi module và component được thay đổi.
- Số lượng dependency và interface.
- Khối lượng giao dịch và tần suất sử dụng.
- Khả năng phát sinh lỗi tài chính, dữ liệu hoặc kiểm soát.
- Lịch sử defect của component.
- Mức độ thay đổi schema, mapping, role hoặc cấu hình dùng chung.
- Khả năng rollback và thời gian phục hồi.

Thay đổi nhỏ nhưng nằm trong logic dùng chung có thể cần regression rộng. Thay đổi lớn ở một chức năng cô lập có thể có regression scope hẹp hơn nhưng vẫn cần test tích hợp.

### 12.4. Bộ loại test case

Mỗi change nên xem xét:

- Positive: trường hợp hợp lệ phải thành công.
- Negative: trường hợp không hợp lệ phải bị từ chối.
- Boundary: giá trị sát ngưỡng, ngày cutoff, số lượng/giá trị biên.
- Exception: ngoại lệ được phê duyệt.
- Role/SoD: người có quyền và người không có quyền.
- Duplicate/idempotency: chạy lại cùng request/event không tạo bản ghi trùng.
- Integration: dữ liệu và trạng thái hai đầu nhất quán.
- Reconciliation: tổng và chi tiết khớp.
- Performance/volume: tải thực tế không gây timeout hoặc backlog.
- Recovery/rollback: hệ thống trở lại trạng thái an toàn khi triển khai thất bại.

### 12.5. Traceability

Liên kết:

~~~text
Problem / Root cause
        |
        v
Change request / Acceptance criteria
        |
        v
Component and dependency map
        |
        v
Test cases / Test data / Test environment
        |
        v
Test runs / Defects / Evidence
        |
        v
Business sign-off / Release approval
        |
        v
Post-release monitoring
~~~

Mỗi acceptance criterion phải có ít nhất một test hoặc bằng chứng xác minh phù hợp. Mỗi dependency có rủi ro phải được bao phủ hoặc có lý do chấp nhận rủi ro được ghi nhận.

## 13. Thiết kế dữ liệu và môi trường kiểm thử

### 13.1. Dữ liệu kiểm thử

Chuẩn bị dữ liệu đại diện cho:

- Trường hợp lỗi đã tái hiện.
- Trường hợp hợp lệ gần giống nhưng không được block.
- Trường hợp biên.
- Các pháp nhân, currency, UOM và site liên quan.
- Role khác nhau và approval path.
- Dữ liệu thiếu/sai có chủ đích trong môi trường test.
- Giao dịch đã tồn tại để kiểm tra duplicate/retry.
- Dữ liệu downstream dùng cho reconciliation.

Không dùng dữ liệu thật nhạy cảm trong môi trường test nếu chưa được phê duyệt và bảo vệ phù hợp. Ghi rõ data set version và cách reset.

### 13.2. Môi trường

Xác định:

- ERP release và patch level.
- Configuration/transport version.
- Interface endpoint và schema.
- Job schedule, workflow và queue.
- Role/user setup.
- Master data và reference mapping.
- Monitoring/logging.
- Kết nối tới hệ thống mô phỏng hoặc sandbox downstream.

Môi trường test phải đủ tương đồng với production ở các thành phần ảnh hưởng tới lỗi. Nếu có khác biệt, ghi rõ và đánh giá giới hạn kết quả.

### 13.3. Kiểm soát test data

- Tách test data khỏi production.
- Ghi owner và nguồn dữ liệu.
- Không dùng tài khoản thật hoặc chia sẻ credential.
- Đặt lại dữ liệu theo thủ tục đã duyệt.
- Lưu evidence trước/sau khi reset.
- Kiểm tra test không gửi email, payment file hoặc message thật tới đối tác.
- Đảm bảo test interface không tạo giao dịch downstream production.

### 13.4. Tiêu chí sẵn sàng test

Không bắt đầu test nếu:

- Change chưa được triển khai lên đúng môi trường.
- Test data chưa được chuẩn bị hoặc không thể tái lập.
- Dependency quan trọng chưa sẵn sàng.
- Role/user chưa được xác nhận.
- Acceptance criteria chưa rõ.
- Chưa có expected result và evidence yêu cầu.
- Có rủi ro test gây side effect ngoài môi trường.

## 14. Viết regression test case

### 14.1. Trường bắt buộc

| Trường | Nội dung |
|---|---|
| Test ID | Mã duy nhất |
| Linked problem/change | Problem ID và Change ID |
| Requirement/AC | Yêu cầu và tiêu chí chấp nhận |
| Process/component | Quy trình/module/interface |
| Priority/risk | Mức trọng yếu |
| Preconditions | Dữ liệu, trạng thái, role và môi trường |
| Steps | Các bước thực hiện |
| Expected result | Kết quả mong đợi |
| Actual result | Kết quả thực tế |
| Evidence | Document ID, log, screenshot đã mask |
| Tester/reviewer | Người chạy và người review |
| Run/version | Ngày, môi trường, release/config version |
| Status | Not run, Passed, Failed, Blocked, Inconclusive |

### 14.2. Chất lượng test case

Test case phải:

- Có thể thực hiện lặp lại bởi người khác.
- Nêu rõ dữ liệu đầu vào và trạng thái ban đầu.
- Không phụ thuộc vào giả định không được ghi.
- Có expected result đo/quan sát được.
- Bao gồm điểm kiểm soát và trạng thái downstream.
- Gắn với acceptance criteria hoặc rủi ro cần kiểm tra.
- Có bằng chứng đủ để review.

### 14.3. Pass, fail và blocked

- Passed: mọi expected result của test đạt.
- Failed: có ít nhất một expected result không đạt.
- Blocked: không thể chạy do môi trường, dữ liệu hoặc dependency.
- Inconclusive: chạy được nhưng evidence chưa đủ để kết luận.
- Not run: chưa thực hiện.

Không đổi Blocked thành Passed vì change đã được deploy. Không đóng test fail bằng cách sửa expected result nếu chưa có quyết định thay đổi requirement.

## 15. Regression theo quy trình ERP

### 15.1. P2P – Sửa kiểm tra duplicate invoice

Nếu thay đổi duplicate detection, test tối thiểu:

1. Hai invoice có cùng supplier, invoice reference, company code và amount phải được nhận diện theo rule đã duyệt.
2. Invoice hợp lệ khác số tham chiếu phải được chấp nhận.
3. Credit memo và invoice adjustment được xử lý đúng loại.
4. Invoice tới qua UI và OCR/interface áp dụng cùng quy tắc.
5. Retry cùng source event không tạo invoice thứ hai.
6. Payment block và payment proposal phản ánh đúng trạng thái.
7. Người dùng không có quyền bỏ qua duplicate control.
8. Audit trail lưu lý do block và người xử lý.

### 15.2. O2C – Sửa credit hold

Regression cần kiểm tra:

- Customer trong hạn mức và ngoài hạn mức.
- Sales order mới và order đang mở.
- Release hold bởi đúng role.
- Delivery block và trạng thái giao hàng.
- Thay đổi credit data và thời điểm hiệu lực.
- Báo cáo exposure và audit trail.
- Đơn hàng ở các pháp nhân có rule khác nhau.

### 15.3. Inventory – Sửa movement hoặc batch mapping

Regression cần kiểm tra:

- Receipt, transfer, issue và reversal.
- Batch/serial và stock type.
- Reservation và picking.
- UOM conversion.
- Quality inspection/release.
- WMS/ERP interface và retry.
- Số lượng tồn theo plant/storage location/batch.
- Không tạo material document trùng.

### 15.4. R2R – Sửa account determination/report

Regression cần kiểm tra:

- Journal theo từng loại chứng từ.
- Company code, currency và fiscal period.
- Posting date/document date và cutoff.
- Tài khoản đối ứng và reconciliation account.
- Báo cáo chi tiết và tổng hợp.
- Reversal, accrual và period close.
- Trial balance và subledger reconciliation.

### 15.5. Production/MES – Sửa idempotency

Regression cần kiểm tra:

- Event mới được ghi nhận đúng một lần.
- Gửi lại cùng event ID không tạo duplicate.
- Event tới trễ hoặc sai thứ tự được xử lý theo quy tắc.
- Message reject có thể replay sau khi sửa.
- Confirmation, scrap, rework và component consumption khớp.
- Queue restart không làm mất hoặc nhân đôi message.
- Monitoring phát hiện backlog và duplicate.

## 16. Quản lý defect trong quá trình regression

### 16.1. Khi regression fail

Nếu regression test fail:

1. Tạo defect liên kết Change ID và Test ID.
2. Ghi expected/actual result, dữ liệu, môi trường và log.
3. Đánh giá tác động tới acceptance criteria và các luồng phụ thuộc.
4. Xác định lỗi do change mới, môi trường, dữ liệu hay test setup.
5. Dừng release nếu lỗi ảnh hưởng tiêu chí bắt buộc hoặc kiểm soát trọng yếu.
6. Giao owner, sửa và chạy lại test bị fail cùng regression liên quan.
7. Cập nhật decision log và release risk.

### 16.2. Defect severity và release gate

| Mức | Ý nghĩa | Quyết định tham khảo |
|---|---|---|
| Critical | Có thể gây sai dữ liệu/tài chính trọng yếu, vi phạm kiểm soát hoặc dừng quy trình thiết yếu. | Không phát hành cho tới khi xử lý hoặc governance có quyết định hợp lệ theo chính sách. |
| High | Ảnh hưởng lớn tới quy trình hoặc nhiều người dùng, workaround hạn chế. | Thường chặn release; cần phê duyệt ngoại lệ chính thức nếu được phép. |
| Medium | Tác động giới hạn, có workaround an toàn. | Có thể phát hành có điều kiện theo risk acceptance. |
| Low | Lỗi tiện ích/trình bày, không ảnh hưởng kết quả hoặc kiểm soát. | Có thể đưa backlog nếu owner đồng ý. |

Ma trận và điều kiện release phải theo governance của tổ chức. Không tự hạ severity để đạt điều kiện phát hành.

### 16.3. Regression closure

Regression chỉ được đóng khi:

- Các test bắt buộc đã chạy.
- Không còn defect chặn release chưa có quyết định.
- Evidence đầy đủ và có reviewer.
- Test blocked có kế hoạch/đánh giá rủi ro.
- Business/process owner ký xác nhận phạm vi.
- Test result được liên kết với đúng release/config version.

## 17. Quản lý release và triển khai thay đổi

### 17.1. Trước triển khai

- Change đã được phê duyệt.
- Test evidence và business sign-off đầy đủ.
- Dependency và thời gian downtime đã xác nhận.
- Deployment package/transport đã được kiểm tra.
- Backup/restore point hoặc rollback artifact sẵn sàng.
- Monitoring và người trực được phân công.
- Workaround vẫn còn hiệu lực cho tới khi xác minh sau triển khai.
- Người dùng bị ảnh hưởng được thông báo.

### 17.2. Trong triển khai

- Ghi người thực hiện, thời điểm và package/version.
- Theo đúng runbook và thứ tự dependency.
- Kiểm tra từng bước quan trọng.
- Không thay đổi phạm vi ngoài change đã duyệt.
- Dừng khi có lỗi vượt ngưỡng hoặc điều kiện rollback.
- Giữ log và kết quả smoke test.

### 17.3. Sau triển khai

- Smoke test chức năng trọng yếu.
- Chạy kiểm tra xác nhận lỗi gốc.
- Kiểm tra interface/job/queue.
- Kiểm tra dữ liệu và transaction reference.
- Chạy regression test đã xác định.
- Xác nhận quyền và audit trail.
- Thông báo kết quả và theo dõi sau release.

### 17.4. Khi nào rollback?

Rollback hoặc disable change theo phương án được duyệt nếu:

- Lỗi mới gây tác động nghiêm trọng.
- Dữ liệu sai hoặc duplicate không thể kiểm soát.
- Quy trình trọng yếu không hoạt động.
- Kiểm soát tài chính hoặc bảo mật bị suy yếu.
- Không thể xác minh an toàn trong cửa sổ triển khai.
- Điều kiện go/no-go đã thỏa mãn theo rollback criteria.

Rollback phải có owner, thời điểm, dữ liệu cần bảo toàn và bước xác minh sau khôi phục. Không tự ý rollback database hoặc transport nếu chưa có runbook.

## 18. Theo dõi hiệu quả sau khi phát hành

### 18.1. Xác minh lỗi có thực sự giảm

Sau release, theo dõi:

- Incident cùng triệu chứng/nguyên nhân có xuất hiện lại không.
- Tỷ lệ lỗi trên tổng giao dịch.
- Số lần workaround được dùng.
- Số giao dịch phải sửa hoặc đảo thủ công.
- Queue backlog, retry và duplicate.
- Thời gian xử lý và mức độ ảnh hưởng.
- Ticket reopened hoặc incident mới liên kết problem.
- Phản hồi từ key user và process owner.

Không đóng problem chỉ vì chưa có incident trong vài giờ đầu. Khoảng theo dõi phải đủ bao phủ chu kỳ giao dịch liên quan, ví dụ batch cuối ngày, payment run, closing, MRP hoặc kỳ báo cáo.

### 18.2. Chọn cửa sổ theo dõi

| Loại quy trình | Cửa sổ quan sát phù hợp |
|---|---|
| Giao dịch hàng ngày | Nhiều ngày làm việc và đủ volume đại diện. |
| Payment run | Ít nhất một chu kỳ payment run có dữ liệu phù hợp. |
| Closing/financial reporting | Một chu kỳ closing hoặc bước kiểm soát tương đương. |
| MRP/production planning | Một hoặc nhiều chu kỳ chạy kế hoạch đại diện. |
| Interface theo batch | Các lịch batch và trường hợp retry/recovery. |
| Quy trình theo mùa/ít giao dịch | Cần thời gian dài hơn hoặc test bổ sung để có bằng chứng. |

Nếu chưa có đủ giao dịch thực tế, ghi rõ giới hạn và duy trì monitoring/problem ở trạng thái theo dõi. Không suy luận lỗi đã hết chỉ từ mẫu quá nhỏ.

### 18.3. Tiêu chí hiệu quả

Một permanent fix có thể được xem là hiệu quả khi:

- Root cause đã được loại bỏ hoặc giảm theo mục tiêu đã duyệt.
- Không có incident tái diễn trong cửa sổ đủ đại diện.
- Workaround không còn cần thiết hoặc đã được thu hồi.
- Tỷ lệ lỗi và chi phí hỗ trợ giảm theo baseline.
- Các kiểm soát, dữ liệu và quy trình liên quan vẫn đúng.
- Người dùng hoàn thành công việc bình thường.
- Không phát sinh regression hoặc rủi ro mới.

### 18.4. Nếu lỗi vẫn tái diễn

Nếu incident quay lại:

1. Liên kết incident mới với problem và change trước.
2. Xác định có cùng root cause hay nguyên nhân khác.
3. Kiểm tra change đã triển khai đúng version và phạm vi chưa.
4. Kiểm tra dữ liệu, role, site và điều kiện phát sinh.
5. Xem lại giả thuyết root cause và regression scope.
6. Mở lại problem hoặc tạo problem mới nếu cơ chế khác.
7. Đánh giá workaround và rủi ro hiện tại.
8. Thực hiện corrective action tiếp theo.

Không tiếp tục đóng/mở cùng một ticket mà không cập nhật phân tích. Tái diễn sau permanent fix là bằng chứng cần xem lại giả thuyết hoặc độ bao phủ kiểm thử.

## 19. RACI và trách nhiệm quản trị

### 19.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Service desk | Ghi nhận incident, liên kết ticket, phân loại và cập nhật người dùng. |
| Problem manager | Điều phối nhóm incident, RCA, known error, action và closure. |
| Problem owner | Chịu trách nhiệm đầu-cuối cho một problem cụ thể. |
| Process owner | Xác nhận nghiệp vụ, kiểm soát, workaround và acceptance criteria. |
| Functional owner | Điều tra quy trình/cấu hình ERP và thiết kế phương án. |
| Technical/integration owner | Điều tra code, interface, job, performance và deployment. |
| Data owner | Xác nhận dữ liệu, mapping và reconciliation. |
| Test lead | Lập test strategy, regression scope, test evidence và defect status. |
| Security/control owner | Xác nhận quyền, SoD, audit và rủi ro kiểm soát. |
| Change manager/CAB | Quản lý lịch, phê duyệt, rủi ro và triển khai change theo governance. |
| Release/operations lead | Điều phối triển khai, monitoring, rollback và bàn giao. |
| Business owner | Chấp nhận tác động/rủi ro trong thẩm quyền và xác nhận hiệu quả nghiệp vụ. |

### 19.2. RACI tham khảo

R = thực hiện; A = chịu trách nhiệm cuối; C = tham vấn; I = được thông báo.

| Hoạt động | Service desk | Problem manager | Process owner | Functional/technical | Test lead | Change manager | Business owner |
|---|---|---|---|---|---|---|---|
| Ghi nhận và liên kết incident | R | A | C | I | I | I | I |
| Mở và điều phối problem | C | A/R | C | C | I | I | I |
| Xác nhận root cause | I | R | A/C | R | C | I | I |
| Phê duyệt workaround nghiệp vụ | I | C | A/R | C | I | I | C |
| Đề xuất permanent fix | I | C | A | R | C | C | I |
| Thiết kế regression | I | C | C | R | A/R | I | I |
| Phê duyệt change | I | C | C | R | C | A | C |
| Xác nhận kết quả nghiệp vụ | I | C | A/R | C | R | I | C |
| Theo dõi sau release | R | A/R | C | R | C | C | I |
| Đóng problem | I | R | A/C | C | C | I | A theo governance |

RACI phải được điều chỉnh theo tổ chức. Với mỗi quyết định cần có một vai trò A rõ ràng; CAB không thay process owner xác nhận kết quả nghiệp vụ.

## 20. KPI và báo cáo Problem Management

### 20.1. Chỉ số

| Chỉ số | Cách tính gợi ý | Mục đích |
|---|---|---|
| Recurrence rate | Incident tái diễn / tổng incident trong phạm vi. | Đo mức độ lỗi lặp. |
| Problems opened | Số problem mới theo kỳ/module. | Theo dõi nhu cầu điều tra. |
| Problems aging | Problem mở theo nhóm tuổi. | Nhận diện vấn đề tồn lâu. |
| RCA lead time | Thời gian từ mở problem tới xác nhận root cause. | Đo tốc độ điều tra. |
| Workaround age | Số ngày workaround còn hiệu lực. | Theo dõi rủi ro tạm thời. |
| Permanent fix lead time | Thời gian từ root cause confirmed tới release. | Đo tốc độ loại bỏ nguyên nhân. |
| Change success rate | Change không gây rollback/incident nghiêm trọng / tổng change. | Đo chất lượng thay đổi. |
| Regression pass rate | Test regression Passed / test đã chạy. | Theo dõi chất lượng fix. |
| Post-release recurrence | Incident cùng problem sau release. | Đo hiệu quả bền vững. |
| Workaround usage | Số giao dịch/lần dùng workaround. | Xác định biện pháp chưa được loại bỏ. |
| Manual correction volume | Số giao dịch phải sửa/đảo thủ công. | Đo gánh nặng vận hành. |

### 20.2. Không tối ưu KPI sai cách

- Ít problem record không có nghĩa ít lỗi; có thể đội hỗ trợ không nhóm incident.
- RCA nhanh không có nghĩa RCA đúng nếu thiếu bằng chứng.
- Regression pass rate cao không chứng minh test scope đủ rộng.
- Change success rate cao có thể do change rủi ro thấp; cần xem impact.
- Workaround age giảm không tốt nếu workaround bị xóa khỏi register mà chưa được thay thế.
- Recurrence rate cần chuẩn hóa theo volume và mức độ ảnh hưởng.

### 20.3. Báo cáo định kỳ

Problem review nên trình bày:

- Top problem theo impact và recurrence.
- Problem mới, đang điều tra, root cause confirmed và chờ change.
- Workaround gần hết hạn/quá hạn.
- Change sắp phát hành và regression risk.
- Problem tái diễn sau release.
- Owner, blocker và quyết định cần cấp quản lý.
- Xu hướng theo process, module, site và vendor.

## 21. Mẫu biểu vận hành

### 21.1. Recurrence cluster register

| Trường | Nội dung |
|---|---|
| Cluster ID | Mã nhóm incident |
| Incident IDs | Các ticket liên quan |
| Common symptom | Triệu chứng chung |
| Pattern | Theo thời gian, site, role, release hoặc batch |
| Frequency/volume | Số lần và tỷ lệ theo giao dịch |
| Business impact | Tác động tổng hợp |
| Hypothesis | Nguyên nhân nghi ngờ |
| Problem ID | Problem được mở |
| Owner | Người điều phối |

### 21.2. Problem/RCA record

| Trường | Nội dung |
|---|---|
| Problem ID | Mã problem |
| Linked incidents | Incident gốc và incident tái diễn |
| Timeline | Các mốc và bằng chứng |
| Root cause | Nguyên nhân đã xác nhận |
| Contributing factors | Yếu tố góp phần |
| Validation | Cách tái hiện và loại trừ giả thuyết |
| Workaround | Biện pháp tạm thời và giới hạn |
| Permanent option | Phương án khắc phục |
| Risk/dependency | Tác động và phụ thuộc |
| Closure criteria | Điều kiện đóng |

### 21.3. Workaround register

| Trường | Nội dung |
|---|---|
| Workaround ID | Mã duy nhất |
| Linked problem | Problem ID |
| Scope | Giao dịch, role, site |
| Steps | Các bước được phép |
| Prohibited actions | Điều không được làm |
| Compensating control | Kiểm soát bù và người kiểm tra |
| Approver/owner | Người phê duyệt và quản lý |
| Start/expiry | Ngày bắt đầu và hết hạn |
| Reconciliation | Cách đối chiếu |
| Status | Proposed, approved, active, expired, withdrawn |

### 21.4. Change and regression tracker

| Trường | Nội dung |
|---|---|
| Change ID | Mã change |
| Linked problem | Problem ID |
| Root cause | Nguyên nhân |
| Proposed change | Hành vi trước/sau |
| Dependency scope | Thành phần liên quan |
| Acceptance criteria | Điều kiện đạt |
| Regression cases | Danh sách test |
| Test status | Passed/Failed/Blocked |
| Approval | Business/technical/CAB |
| Release/rollback | Version, thời điểm và phương án |
| Monitoring window | Khoảng theo dõi |
| Outcome | Effective/Partial/Failed |

### 21.5. Problem closure record

- Root cause và bằng chứng xác nhận.
- Danh sách incident liên quan.
- Permanent fix/change đã triển khai.
- Test/regression evidence và sign-off.
- Workaround đã thu hồi hoặc còn hiệu lực có phê duyệt.
- Kết quả monitoring trong cửa sổ đại diện.
- Incident tái diễn sau release nếu có.
- Known error/knowledge article đã cập nhật.
- Owner xác nhận và ngày đóng.

## 22. Ví dụ điều tra đầu-cuối: Invoice duplicate trong P2P

### 22.1. Hiện tượng

Sau bàn giao, AP nhận nhiều incident về việc một số hóa đơn nhà cung cấp bị ghi nhận hai lần hoặc hóa đơn hợp lệ bị chặn nhầm. Nhóm hỗ trợ đã hướng dẫn người dùng tra cứu trước khi nhập lại, nhưng ticket tiếp tục xuất hiện khi invoice được gửi qua OCR/interface và khi người dùng retry sau timeout.

### 22.2. Nhóm incident

Các incident được nhóm theo:

- Supplier và invoice reference.
- Company code và currency.
- Source event/correlation ID.
- Kênh nhập: UI hoặc OCR/interface.
- Thời điểm retry và trạng thái chứng từ đích.
- Release/config version.

Mở problem khi có bằng chứng cùng cơ chế duplicate detection/retry ảnh hưởng nhiều ticket.

### 22.3. Workaround

Trong khi điều tra:

1. AP tra cứu supplier, invoice reference và document status trước khi nhập lại.
2. Ticket có invoice reference trùng được chuyển AP supervisor.
3. Không xóa hoặc đảo chứng từ khi chưa xác minh trạng thái thanh toán.
4. Payment proposal của nhóm bị ảnh hưởng được kiểm tra bổ sung theo phê duyệt Finance.
5. Mọi giao dịch thủ công có reference và người kiểm tra.

Workaround có owner, phạm vi và ngày review. Không để AP tự quyết định hóa đơn nào được bỏ qua duplicate check.

### 22.4. Root cause và phương án

Điều tra phát hiện hai yếu tố:

- Duplicate key chỉ dựa vào một phần reference, không bao phủ một số định dạng invoice reference được OCR chuẩn hóa.
- Khi timeout, client retry tạo request mới mà không tra cứu trạng thái request cũ theo idempotency key.

Phương án permanent fix:

- Chuẩn hóa duplicate key theo supplier, company code, invoice reference và quy tắc được Finance duyệt.
- Dùng source event ID/idempotency key cho retry.
- Bổ sung trạng thái inquiry và cảnh báo khi kết quả request trước chưa rõ.
- Cập nhật audit log và exception report.

### 22.5. Regression scope

- Invoice trùng phải bị nhận diện.
- Invoice hợp lệ khác reference phải được chấp nhận.
- Khác currency/company code phải được xử lý theo rule đã duyệt.
- OCR và UI cùng áp dụng quy tắc.
- Retry cùng event ID không tạo chứng từ thứ hai.
- Timeout sau khi đích đã commit phải trả về chứng từ hiện có.
- AP user không thể bypass control.
- Payment proposal loại đúng invoice bị block.
- Audit report và reconciliation phản ánh đúng.

### 22.6. Đóng problem

Chỉ đóng sau khi:

- Change được phê duyệt và triển khai đúng release.
- Regression test và UAT đạt.
- Finance xác nhận duplicate và valid invoice được phân biệt đúng.
- Workaround được thu hồi có thông báo.
- Theo dõi ít nhất các chu kỳ nhập hóa đơn đại diện và không tái diễn theo tiêu chí đã duyệt.
- Problem owner và process owner ký kết quả.

## 23. Ví dụ lỗi lặp khác

### 23.1. Interface MES pending và duplicate confirmation

**Pattern:** nhiều message pending sau timeout; người dùng hoặc job gửi lại cùng confirmation.

**Điều tra:** đối chiếu event ID ở MES, middleware và ERP; kiểm tra queue, acknowledgment, retry policy, idempotency và thứ tự message.

**Permanent fix có thể gồm:** idempotency key, status inquiry, retry có backoff, dead-letter queue, replay có kiểm soát và dashboard backlog.

**Regression:** event mới, event trùng, event tới trễ, retry sau commit, queue restart, reject/replay, đối chiếu sản lượng/phế phẩm/tiêu hao.

### 23.2. Inventory balance sai sau transfer

**Pattern:** tồn ở kho nguồn giảm nhưng kho đích không tăng, hoặc cùng transfer bị ghi nhận hai lần.

**Điều tra:** material document, movement type, plant/storage location, batch, UOM, interface WMS và trạng thái transfer.

**Permanent fix có thể gồm:** sửa mapping movement, transaction status handling, interface acknowledgment và reconciliation theo transfer ID.

**Regression:** transfer một bước/hai bước, batch-managed, UOM conversion, reversal, partial quantity, retry và stock reconciliation.

### 23.3. Báo cáo tài chính lệch sau refresh

**Pattern:** tổng báo cáo thay đổi sau job refresh hoặc một số giao dịch xuất hiện ở kỳ khác.

**Điều tra:** extract timestamp, posting date, date role, currency conversion, aggregation grain, late-arriving data và refresh dependency.

**Permanent fix có thể gồm:** sửa logic date role, watermark, incremental load hoặc reconciliation control.

**Regression:** dữ liệu trước/sau cutoff, giao dịch đến muộn, reversal, currency, company code, period close, detail-to-total reconciliation.

## 24. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Đóng từng incident riêng lẻ | Không nhận diện pattern và root cause chung. | Nhóm ticket và mở problem record. |
| Xem workaround là permanent fix | Rủi ro thủ công kéo dài. | Workaround có expiry và permanent change plan. |
| RCA dựa vào suy đoán | Sửa sai nguyên nhân. | Thu thập log, tái hiện và kiểm chứng giả thuyết. |
| Chỉ retest test case đã fail | Regression ở luồng liên quan không được phát hiện. | Scope test theo dependency và risk. |
| Không kiểm thử retry/duplicate | Giao dịch có thể được ghi nhận nhiều lần. | Test idempotency, timeout và replay. |
| Thay đổi production trực tiếp | Mất audit trail và khó rollback. | Change control và release runbook. |
| Thu hồi workaround quá sớm | Người dùng mất biện pháp an toàn trước khi fix ổn định. | Chỉ withdraw sau validation và thông báo. |
| Không đo sau release | Không biết lỗi có tái diễn. | Theo dõi đủ chu kỳ giao dịch đại diện. |
| Đóng problem ngay khi deploy | Không chứng minh hiệu quả. | Theo dõi recurrence và sign-off. |
| Không cập nhật knowledge | Support tiếp tục dùng hướng dẫn cũ. | Cập nhật known error, WI, FAQ và training. |

## 25. Bài tập thực hành

Sau bàn giao ERP, tổ chức nhận nhiều ticket liên quan tới hóa đơn nhà cung cấp:

- Một số hóa đơn bị ghi nhận trùng sau khi OCR gửi lại message.
- Một số hóa đơn hợp lệ bị duplicate check chặn.
- Người dùng thường dùng workaround tra cứu thủ công trước khi nhập.
- Lỗi xuất hiện ở cả UI và interface, nhưng tần suất cao hơn sau timeout.
- Finance yêu cầu không để thanh toán trùng và phải giữ audit trail.

**Yêu cầu:**

1. Xác định cách nhóm incident và mở problem record.
2. Liệt kê dữ liệu/bằng chứng cần thu thập để dựng timeline.
3. Đề xuất workaround có giới hạn, owner, approver và expiry.
4. Nêu giả thuyết root cause và cách kiểm chứng.
5. So sánh các phương án permanent fix.
6. Soạn acceptance criteria cho change request.
7. Thiết kế regression scope cho UI, OCR/interface, AP posting và payment proposal.
8. Nêu release gate, rollback criteria và cửa sổ monitoring.
9. Xác định khi nào được thu hồi workaround và đóng problem.

### 25.1. Hướng tự đối chiếu

- Nhóm incident theo supplier, invoice reference, company code, source event ID, kênh nhập và thời điểm timeout.
- Giữ từng incident riêng và liên kết về một problem nếu cùng cơ chế.
- Workaround yêu cầu tra cứu trạng thái trước retry, kiểm tra bổ sung payment proposal và lưu reference; Finance/AP owner phê duyệt, có hạn review.
- Root cause cần kiểm tra duplicate key normalization và idempotency/retry giữa OCR, middleware và ERP.
- Acceptance criteria phải chặn invoice trùng, chấp nhận invoice hợp lệ, trả về kết quả request cũ khi retry cùng event ID và giữ audit trail.
- Regression bao phủ UI, OCR, timeout trước/sau commit, duplicate, valid invoice, currency/company code, payment block, payment proposal và report.
- Chỉ release khi test bắt buộc đạt, defect chặn release được xử lý, business/technical/security owner ký và rollback sẵn sàng.
- Thu hồi workaround sau khi fix được xác minh và người dùng được thông báo; theo dõi các chu kỳ nhập hóa đơn đủ đại diện trước khi đóng problem.

## 26. Checklist điều tra lỗi tái diễn và chuyển workaround thành change

### Nhận diện và problem record

- [ ] Incident được nhóm theo triệu chứng, transaction type, module, thời điểm và release.
- [ ] Các incident riêng được giữ lại và liên kết đúng problem.
- [ ] Problem có owner, phạm vi, impact, priority và closure criteria.
- [ ] Tần suất được so với volume giao dịch.

### Điều tra và workaround

- [ ] Timeline có timestamp, timezone và bằng chứng.
- [ ] Root cause được kiểm chứng, không chỉ là giả thuyết.
- [ ] Đã xem xét dữ liệu, quyền, interface, môi trường và yếu tố con người.
- [ ] Workaround có approver, owner, phạm vi, giới hạn và expiry.
- [ ] Có kiểm soát bù và cách reconciliation.
- [ ] Không có hành động retry/sửa dữ liệu ngoài kiểm soát.

### Change và regression

- [ ] Change request liên kết problem và mô tả hành vi trước/sau.
- [ ] Acceptance criteria đo được.
- [ ] Dependency map và impact assessment đầy đủ.
- [ ] Test scope có positive, negative, boundary, exception và role.
- [ ] Regression bao phủ luồng upstream/downstream và interface.
- [ ] Test data/environment được kiểm soát và có thể tái lập.
- [ ] Defect có owner và release gate rõ.
- [ ] Deployment và rollback plan được phê duyệt.

### Sau triển khai và đóng problem

- [ ] Smoke, confirmation và regression test đạt.
- [ ] Business/process owner xác nhận kết quả.
- [ ] Monitoring bao phủ chu kỳ giao dịch đại diện.
- [ ] Không còn incident tái diễn theo tiêu chí đã duyệt.
- [ ] Workaround được thu hồi hoặc gia hạn có phê duyệt.
- [ ] Known error, WI, FAQ và training được cập nhật.
- [ ] Problem closure record có đầy đủ evidence và chữ ký.

**Đầu ra cần đạt:** problem record liên kết các incident tái diễn; RCA có bằng chứng và timeline; known error/workaround có phê duyệt, giới hạn và thời hạn; change request mô tả hành vi mục tiêu và dependency; regression test bao phủ cả lỗi gốc lẫn các quy trình liên quan; deployment/rollback plan; cùng báo cáo theo dõi sau release và quyết định đóng problem. Biện pháp tạm thời chỉ được thu hồi khi thay đổi lâu dài đã được kiểm chứng và vận hành có thể tiếp tục an toàn.
