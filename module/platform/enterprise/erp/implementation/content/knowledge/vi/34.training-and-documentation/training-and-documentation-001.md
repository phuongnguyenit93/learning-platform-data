# Phân tích nhu cầu đào tạo theo role và quy trình

## 1. Mục tiêu của phân tích nhu cầu đào tạo ERP

Phân tích nhu cầu đào tạo (Training Needs Analysis, TNA) xác định người dùng cần biết gì, cần thực hiện được công việc nào và cần mức năng lực nào để vận hành hệ thống ERP đúng quy trình. Kết quả TNA là căn cứ thiết kế chương trình, phân nhóm học viên, chọn hình thức đào tạo, chuẩn bị tài liệu, bố trí lịch và đo mức sẵn sàng trước go-live.

Một dự án ERP có thể triển khai cùng một hệ thống cho nhiều phòng ban, pháp nhân và địa điểm, nhưng mỗi nhóm người dùng thực hiện những nhiệm vụ khác nhau. Nhân viên mua hàng tạo và xử lý PO; nhân viên kho ghi nhận nhận hàng; kế toán công nợ đối chiếu hóa đơn; người phê duyệt kiểm tra hạn mức; quản trị hệ thống quản lý role và cấu hình. Nếu tất cả cùng tham dự một lớp tổng quan, họ có thể hiểu khái niệm chung nhưng vẫn không biết cách thực hiện nhiệm vụ của mình.

Đào tạo chỉ hiệu quả khi gắn với công việc thực tế. Vì vậy, TNA cần kết hợp ba góc nhìn:

- **Theo quy trình:** người học tham gia bước nào trong chuỗi nghiệp vụ đầu-cuối, nhận đầu vào gì và bàn giao kết quả cho ai.
- **Theo role:** người học chịu trách nhiệm thực hiện, kiểm tra, phê duyệt, quản trị hoặc hỗ trợ hành động nào.
- **Theo năng lực:** người học hiện làm được đến đâu, cần đạt mức nào và khoảng trống nào phải được xử lý trước khi vận hành.

Trong dịch vụ ERP_IMPLEMENTATION, TNA liên kết khảo sát quy trình, thiết kế giải pháp, cấu hình, phân quyền, UAT, cutover và hỗ trợ vận hành. Phân tích đúng giúp tránh đào tạo thừa nội dung, bỏ sót nhóm người dùng quan trọng hoặc dạy một thao tác mà role thực tế không được phép thực hiện.

### Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt nhu cầu đào tạo với nhu cầu cấp quyền, sửa quy trình hoặc khắc phục lỗi hệ thống.
- Lập bản đồ quy trình, nhiệm vụ và nhóm role cần đào tạo.
- Xây dựng competency matrix với mức năng lực hiện tại và mức yêu cầu.
- Thu thập bằng chứng từ phỏng vấn, quan sát, khảo sát, workshop và dữ liệu vận hành.
- Xác định khoảng trống, ưu tiên theo rủi ro và thời điểm go-live.
- Chuyển nhu cầu thành learning objective, curriculum, tài liệu và kế hoạch lớp học.
- Thiết kế đánh giá năng lực và đo hiệu quả sau đào tạo.

## 2. Phân biệt nhu cầu đào tạo với các loại vấn đề khác

Không phải mọi khó khăn của người dùng đều được giải quyết bằng một khóa học. Nếu nguyên nhân là role sai, quy trình chưa rõ, dữ liệu lỗi hoặc hệ thống chưa ổn định, đào tạo thêm có thể khiến người dùng ghi nhớ một cách làm không đúng.

| Vấn đề quan sát | Nguyên nhân có thể | Cách xử lý phù hợp |
|---|---|---|
| Người dùng không biết tạo PO | Chưa được đào tạo hoặc chưa có hướng dẫn | Đào tạo thao tác và cung cấp job aid |
| Người dùng không thấy chức năng cần dùng | Role thiếu quyền hoặc scope sai | Kiểm tra IAM/authorization và phê duyệt cấp quyền |
| Người dùng nhập sai UOM dù đã được hướng dẫn | Master data hoặc mapping sai | Sửa dữ liệu/cấu hình; sau đó cập nhật hướng dẫn |
| Người dùng làm đúng bước nhưng workflow không chạy | Rule hoặc cấu hình lỗi | Khắc phục hệ thống và retest |
| Hai phòng ban hiểu khác nhau về ai duyệt | RACI hoặc quy trình chưa rõ | Chốt process owner, decision rights và workflow |
| Người dùng biết thao tác nhưng bỏ qua kiểm soát | Áp lực công việc, thiết kế kiểm soát yếu hoặc nhận thức rủi ro thấp | Xem xét quy trình, kiểm soát, giám sát và đào tạo nhận thức |
| Người dùng nhớ thao tác nhưng không xử lý được ngoại lệ | Nội dung chỉ dạy happy path | Bổ sung scenario, thực hành và hướng dẫn escalation |

TNA phải ghi rõ loại vấn đề và bằng chứng. Chỉ đưa vào kế hoạch đào tạo những khoảng trống kiến thức, kỹ năng, phán đoán hoặc hành vi có thể cải thiện bằng học tập và thực hành.

## 3. Bốn cấp phân tích nhu cầu

### 3.1. Cấp tổ chức

Xác định mục tiêu vận hành và thay đổi mà dự án ERP tạo ra:

- Chuẩn hóa quy trình giữa các pháp nhân.
- Chuyển từ bảng tính hoặc hệ thống cũ sang quy trình ERP thống nhất.
- Tăng kiểm soát phê duyệt, phân tách nhiệm vụ và audit trail.
- Thay đổi trách nhiệm giữa shared service và đơn vị địa phương.
- Áp dụng master data, reporting và cách quản lý dữ liệu mới.
- Thay đổi lịch làm việc, thời điểm cut-off hoặc cách phối hợp giữa ca.

Ở cấp này, cần xác định mức sẵn sàng thay đổi, lãnh đạo bảo trợ, nhóm bị ảnh hưởng và các rủi ro nếu người dùng không thích nghi.

### 3.2. Cấp quy trình

Phân tích từng quy trình đầu-cuối để biết:

- Các bước nghiệp vụ thay đổi so với hiện tại.
- Điểm bắt đầu, đầu vào, đầu ra và điều kiện hoàn tất.
- Quyết định và kiểm soát tại từng bước.
- Vai trò thực hiện, kiểm tra, phê duyệt và nhận bàn giao.
- Các nhánh ngoại lệ và cách xử lý.
- Hệ thống hoặc bộ phận phụ thuộc.

Ví dụ, trong procure-to-pay, thay đổi có thể nằm ở bước tạo yêu cầu mua, phê duyệt PO, nhận hàng, three-way match, payment block hoặc đối chiếu công nợ. Không thể xác định nhu cầu đào tạo chỉ từ danh sách màn hình.

### 3.3. Cấp role/persona

Xác định từng nhóm người dùng theo công việc và trách nhiệm thực tế. Một role có thể được nhiều người đảm nhiệm; một người có thể mang nhiều role ở các quy trình khác nhau. Nên phân nhóm theo nhiệm vụ, phạm vi pháp nhân, tần suất và mức độ ảnh hưởng.

### 3.4. Cấp cá nhân

Xem xét khác biệt giữa những người cùng role:

- Kinh nghiệm với ERP hoặc hệ thống cũ.
- Hiểu biết quy trình và chính sách.
- Kỹ năng sử dụng máy tính, thiết bị hoặc công cụ hỗ trợ.
- Ngôn ngữ làm việc và khả năng đọc tài liệu.
- Ca làm, địa điểm và khả năng tham dự lớp.
- Nhu cầu hỗ trợ đặc biệt hoặc hình thức học phù hợp.

Không mặc định tất cả người có cùng chức danh đều có cùng năng lực. Cũng không cần tạo chương trình riêng cho từng cá nhân nếu khoảng trống và nhiệm vụ giống nhau; có thể dùng nhóm học theo mức độ thành thạo.

## 4. Xác định phạm vi và đối tượng bị ảnh hưởng

### 4.1. Điểm bắt đầu của TNA

TNA nên được thực hiện khi:

- Quy trình tương lai (to-be) đã đủ ổn định để xác định nhiệm vụ.
- Role và quyền dự kiến đã có bản thiết kế.
- Cấu hình hoặc prototype cho phép quan sát cách làm mới.
- Kế hoạch triển khai đã xác định pháp nhân, địa điểm, ca và thời điểm go-live.
- Các thay đổi về dữ liệu, báo cáo, tích hợp và kiểm soát đã được ghi nhận.

Nếu quy trình còn thay đổi lớn, cần đánh dấu nội dung đào tạo là dự thảo và cập nhật sau khi quyết định được chốt.

### 4.2. Xác định population

Lập danh sách nhóm bị ảnh hưởng:

- Nhân viên nghiệp vụ trực tiếp tạo hoặc xử lý giao dịch.
- Người phê duyệt và quản lý.
- Data steward và data owner.
- Nhân viên hỗ trợ khách hàng, nhà cung cấp hoặc đối tác nếu có cổng giao dịch.
- Nhân viên kho, sản xuất, cửa hàng và nhân viên làm việc theo ca.
- IT/application support, IAM/security và integration support.
- Finance controller, internal control và người lập báo cáo.
- Người hướng dẫn tại đơn vị (super user/champion).
- Nhân sự thay thế, nhân viên mới và người dùng ít sử dụng hệ thống.

Phải tính cả người dùng gián tiếp. Ví dụ, trưởng bộ phận có thể không nhập PO nhưng cần biết cách xem hàng chờ phê duyệt, kiểm tra chứng từ và xử lý yêu cầu bị trả lại.

### 4.3. Xác định quy mô và mức tiếp xúc

Với từng nhóm, ghi số lượng người, địa điểm, ca, ngôn ngữ, thiết bị và thời gian có thể rời công việc để học. Dữ liệu này giúp chọn lớp trực tiếp, lớp trực tuyến, đào tạo theo ca hoặc tài liệu tự học.

## 5. Lập bản đồ quy trình và nhiệm vụ

### 5.1. Bắt đầu từ quy trình đầu-cuối

Liệt kê quy trình thuộc phạm vi ERP và các bước chính:

| Quy trình | Các bước thường gặp | Kết quả nghiệp vụ |
|---|---|---|
| Procure-to-pay (P2P) | PR → PO → GR/service entry → invoice → payment | Hàng/dịch vụ được mua, nhận và thanh toán đúng |
| Order-to-cash (O2C) | Sales order → delivery → billing → receipt → clearing | Đơn hàng được giao, lập hóa đơn và thu tiền |
| Inventory | Receipt → putaway → transfer → issue → count | Tồn kho chính xác theo địa điểm và trạng thái |
| Record-to-report (R2R) | Subledger → journal → reconcile → close → report | Sổ cái và báo cáo được đối chiếu, khóa kỳ |
| Plan-to-produce | Plan → material issue → production → finished goods → costing | Sản xuất và ghi nhận chi phí đúng |
| Hire-to-retire | Hire/change/transfer → role provisioning → termination | Nhân sự và quyền được quản lý theo vòng đời |
| Master data | Request → validate → approve → activate → maintain | Dữ liệu chủ thống nhất và được kiểm soát |

Danh sách trên là khung tham khảo; dự án cần dùng đúng quy trình đã phê duyệt.

### 5.2. Phân rã nhiệm vụ

Với từng bước, ghi:

- Người khởi tạo và người chịu trách nhiệm.
- Dữ liệu hoặc chứng từ cần có.
- Thao tác cần thực hiện trong ERP.
- Quyết định cần đưa ra.
- Kiểm soát cần tuân thủ.
- Trạng thái hoặc kết quả cần tạo.
- Người nhận bàn giao ở bước tiếp theo.
- Ngoại lệ và tuyến escalation.

### 5.3. Xác định nhiệm vụ mới, thay đổi và không đổi

Phân loại từng nhiệm vụ:

- **New:** người dùng chưa từng thực hiện, cần đào tạo đầy đủ.
- **Changed:** thao tác, dữ liệu, quyền hoặc điểm kiểm soát thay đổi, cần đào tạo chuyển đổi.
- **Retained:** nhiệm vụ vẫn giữ nguyên, có thể chỉ cần hướng dẫn phần giao diện hoặc báo cáo thay đổi.
- **Removed:** nhiệm vụ không còn thực hiện; cần truyền thông để tránh người dùng tiếp tục quy trình cũ.
- **Transferred:** nhiệm vụ chuyển sang role/phòng ban khác; cần đào tạo cả bên bàn giao và bên nhận.

Đây là bước quan trọng để tránh bỏ sót những thay đổi trách nhiệm không thể hiện rõ trên màn hình ERP.

## 6. Xây dựng role catalogue cho đào tạo

### 6.1. Role nghiệp vụ và persona đào tạo

Role dùng để xác định quyền và trách nhiệm trong hệ thống. Persona đào tạo mô tả nhóm người học có công việc, nhiệm vụ và nhu cầu học tương tự. Hai khái niệm liên quan nhưng không hoàn toàn đồng nhất.

Ví dụ, một nhân viên có role Buyer và một nhân viên khác có role Buyer có thể cần lớp giống nhau. Nhưng một Buyer mới vào nghề cần thực hành nhiều hơn Buyer giàu kinh nghiệm. Ngược lại, một manager có thể không có role tạo PO nhưng vẫn cần nội dung về phê duyệt và xử lý ngoại lệ.

### 6.2. Mẫu role catalogue

| Trường | Ý nghĩa |
|---|---|
| Role/persona ID | Mã nhóm đào tạo |
| Role name | Tên role nghiệp vụ hoặc nhóm người học |
| Business process | Quy trình tham gia |
| Tasks | Nhiệm vụ phải thực hiện |
| Legal entity/org scope | Pháp nhân, plant, warehouse, sales area… |
| Frequency | Tần suất sử dụng |
| Criticality | Mức ảnh hưởng khi thao tác sai |
| Decisions/controls | Phê duyệt và kiểm soát liên quan |
| Upstream/downstream | Vai trò bàn giao và nhận kết quả |
| Population | Số người, địa điểm, ca |
| Training owner | Người chịu trách nhiệm đào tạo |

### 6.3. Nhóm role ERP tham khảo

| Nhóm role | Nhu cầu đào tạo chính |
|---|---|
| Requester | Tạo yêu cầu, chọn cost object, theo dõi trạng thái |
| Buyer | Chuyển PR thành PO, xử lý supplier, quản lý thay đổi |
| Receiving clerk | Nhận hàng, ghi nhận thiếu/thừa, quality hold |
| AP processor | Nhập invoice, matching, payment block và exception |
| Payment approver | Review payee, amount, bank change và release |
| Sales user | Tạo order, giá/chiết khấu, credit block |
| Warehouse operator | Pick/pack/transfer, batch/serial, cycle count |
| Production planner | MRP, production order, material availability |
| Accountant | Journal, subledger, reconciliation và close |
| Master data steward | Tạo/sửa master, duplicate check và approval |
| Manager/approver | Hàng chờ phê duyệt, từ chối, trả lại và delegation |
| Super user | Hỗ trợ người dùng, triage và hướng dẫn tại đơn vị |
| IT/IAM support | Provisioning, role, interface monitoring và incident |

Không dùng danh sách này thay cho role catalogue của dự án. Tên role, quyền và phạm vi phải được đối chiếu với thiết kế thực tế.

## 7. Xác định năng lực cần có

### 7.1. Các nhóm năng lực

Một role có thể cần nhiều loại năng lực:

- **Process knowledge:** hiểu mục đích, trình tự, đầu vào/đầu ra và handoff.
- **System skills:** thực hiện thao tác, tìm kiếm, nhập liệu, xử lý trạng thái và báo cáo.
- **Data skills:** hiểu master data, mã, UOM, currency, dimension và chất lượng dữ liệu.
- **Control awareness:** tuân thủ approval, SoD, audit trail và chính sách.
- **Exception handling:** phát hiện lỗi, chọn hướng xử lý, không tự bypass kiểm soát.
- **Collaboration:** phối hợp với bộ phận trước/sau, shared service và support.
- **Reporting/analysis:** đọc báo cáo, đối chiếu và nhận biết sai lệch.
- **Support skills:** hướng dẫn người khác, ghi nhận incident và escalation.

### 7.2. Mô tả hành vi quan sát được

Năng lực nên được diễn đạt bằng hành động có thể quan sát. Ví dụ:

- Người dùng có thể tạo PO với đúng supplier, vật tư, quantity, UOM và account assignment.
- Người dùng có thể giải thích vì sao invoice bị payment block và biết chuyển tới owner phù hợp.
- Approver có thể kiểm tra chứng từ, hạn mức, pháp nhân và lịch sử trước khi duyệt.
- Warehouse operator có thể xử lý partial receipt và phân biệt stock quality với unrestricted stock.
- Accountant có thể đối chiếu subledger với GL và nhận biết chênh lệch cần xử lý.

Tránh mục tiêu mơ hồ như “hiểu ERP”, “nắm quy trình” hoặc “biết sử dụng hệ thống” nếu không chỉ rõ hành vi.

### 7.3. Thang mức độ thành thạo

Có thể dùng thang năm mức (0–4):

| Mức | Mô tả | Bằng chứng |
|---|---|---|
| 0 – Chưa biết | Chưa hiểu khái niệm hoặc chưa từng thực hiện | Không thể giải thích bước hoặc rủi ro |
| 1 – Nhận biết | Nhận ra màn hình, thuật ngữ và quy tắc cơ bản | Trả lời câu hỏi hoặc xác định đúng bước |
| 2 – Thực hiện có hướng dẫn | Làm được quy trình chuẩn khi có job aid/người hỗ trợ | Hoàn thành bài thực hành với nhắc nhở |
| 3 – Thực hiện độc lập | Hoàn thành quy trình chuẩn và xử lý ngoại lệ thường gặp | Pass bài thực hành không cần trợ giúp |
| 4 – Hướng dẫn/đánh giá | Xử lý tình huống phức tạp, hướng dẫn người khác và hỗ trợ cải tiến | Đạt train-the-trainer hoặc đánh giá chuyên sâu |

Không phải role nào cũng cần mức 4. Mức yêu cầu phải dựa trên độ phức tạp, rủi ro và trách nhiệm.

## 8. Thu thập thông tin về năng lực hiện tại

### 8.1. Phỏng vấn

Phỏng vấn process owner, manager, key user và đại diện người dùng để hiểu:

- Công việc hiện tại và tần suất thực hiện.
- Điểm khó, lỗi thường gặp và workaround.
- Thay đổi so với cách làm cũ.
- Năng lực bắt buộc và mức độ tự chủ.
- Những ngoại lệ cần được luyện tập.
- Điều kiện thời gian, thiết bị và ngôn ngữ.

Không chỉ hỏi “Bạn muốn học gì?”; người dùng có thể yêu cầu đào tạo về màn hình họ thấy nhưng bỏ sót một quy tắc kiểm soát quan trọng.

### 8.2. Quan sát công việc

Quan sát người dùng xử lý công việc thực tế giúp phát hiện thao tác ngầm, bảng tính phụ, bước kiểm tra thủ công và điểm bàn giao chưa được tài liệu hóa. Ghi nhận nhiệm vụ, thời gian, quyết định, dữ liệu, ngoại lệ và công cụ đang dùng.

### 8.3. Khảo sát

Khảo sát phù hợp để thu thập thông tin từ số lượng lớn người dùng:

- Mức kinh nghiệm ERP và module.
- Tần suất thực hiện từng nhiệm vụ.
- Mức tự tin theo nhóm năng lực.
- Ngôn ngữ/hình thức học mong muốn.
- Khả năng tham gia theo ca và địa điểm.
- Nhu cầu thiết bị hoặc hỗ trợ.

Tự đánh giá không đủ để kết luận năng lực. Cần đối chiếu với quan sát, bài kiểm tra hoặc kết quả thực hành.

### 8.4. Workshop theo quy trình

Mời các role tham gia cùng process owner để đi qua một giao dịch đầu-cuối. Yêu cầu từng người mô tả đầu vào, hành động, kiểm soát, đầu ra và cách xử lý khi bước trước/sau không hoàn tất.

Workshop thường giúp phát hiện khoảng trống giữa các phòng ban: ví dụ AP cho rằng Buyer chịu trách nhiệm sửa PO, trong khi Buyer nghĩ AP phải xử lý invoice mismatch.

### 8.5. Dữ liệu vận hành và kiểm thử

Có thể dùng:

- Lỗi và ticket từ hệ thống hiện tại.
- Kết quả UAT/SIT và các lỗi người dùng gặp.
- Kết quả đánh giá năng lực trước đào tạo.
- Tỷ lệ sai dữ liệu hoặc giao dịch bị trả lại.
- Thời gian xử lý và số lần cần hỗ trợ.
- Kết quả kiểm toán/kiểm soát nội bộ đã được phép sử dụng.

Chỉ dùng dữ liệu phù hợp mục đích, bảo vệ thông tin cá nhân và không gán lỗi cá nhân khi nguyên nhân thực tế là quy trình hoặc hệ thống.

## 9. Xây dựng competency matrix theo role và quy trình

### 9.1. Cấu trúc ma trận

Competency matrix nối role với nhiệm vụ và mức năng lực cần đạt:

| Process | Task | Role | Required level | Current level | Gap | Priority |
|---|---|---|---:|---:|---:|---|
| P2P | Tạo PR đúng account assignment | Requester | 3 | 2 | 1 | High |
| P2P | Xử lý invoice mismatch | AP processor | 3 | 1 | 2 | Critical |
| P2P | Review và release payment | Payment approver | 3 | 2 | 1 | Critical |
| Inventory | Xử lý partial receipt | Receiving clerk | 3 | 2 | 1 | High |
| R2R | Reconcile subledger và GL | Accountant | 3 | 3 | 0 | Medium |
| Master data | Xác minh thay đổi bank detail | Data steward | 3 | 1 | 2 | Critical |

Đây là ví dụ minh họa, không phải đánh giá nhân sự thật. Dự án cần xác định mức hiện tại bằng evidence và xác nhận với manager/role owner.

### 9.2. Tính khoảng trống

Có thể tính:

\[
Gap = Required\ Level - Current\ Level
\]

Nếu Gap lớn hơn 0, cần xác định biện pháp nâng năng lực. Nếu Gap bằng 0, người học đã đạt mức yêu cầu theo bằng chứng hiện có. Nếu Current Level cao hơn Required Level, không mặc định phải tổ chức lớp nâng cao; có thể ghi nhận người đó làm mentor hoặc super user nếu phù hợp.

### 9.3. Không cộng gộp điểm một cách máy móc

Một người có thể đạt trung bình cao nhưng vẫn chưa đủ năng lực ở một nhiệm vụ Critical. Ví dụ, AP processor thực hiện tốt nhập invoice nhưng chưa biết xử lý duplicate invoice hoặc payment block. Không dùng điểm trung bình để che khoảng trống ở kiểm soát trọng yếu.

## 10. Ưu tiên nhu cầu đào tạo

### 10.1. Các yếu tố ưu tiên

- **Risk:** thao tác sai có thể gây thiệt hại tài chính, tuân thủ hoặc vận hành ở mức nào?
- **Frequency:** nhiệm vụ được thực hiện thường xuyên hay hiếm?
- **Change magnitude:** quy trình mới khác hiện tại bao nhiêu?
- **Gap size:** khoảng cách giữa năng lực hiện tại và yêu cầu lớn đến đâu?
- **Time criticality:** người học phải thành thạo trước go-live hay có thể học sau?
- **Population:** bao nhiêu người và bao nhiêu địa điểm chịu ảnh hưởng?
- **Dependency:** nhiệm vụ này có chặn các bước downstream không?
- **Recoverability:** sai sót có dễ đảo ngược hoặc phát hiện không?

### 10.2. Ma trận ưu tiên tham khảo

| Ưu tiên | Đặc điểm | Cách xử lý |
|---|---|---|
| Critical | Gap lớn ở nhiệm vụ có rủi ro cao; cần thực hiện ngay khi go-live | Đào tạo bắt buộc, thực hành, đánh giá đạt trước khi cấp quyền vận hành |
| High | Quy trình thay đổi đáng kể hoặc có nhiều ngoại lệ | Đào tạo theo role, mô phỏng và hỗ trợ tăng cường |
| Medium | Nhiệm vụ ít thường xuyên hoặc có workaround được kiểm soát | Đào tạo có mục tiêu, job aid và coaching |
| Low | Thay đổi nhỏ, tác động thấp, người dùng đã thành thạo | Hướng dẫn ngắn, release note hoặc tài liệu tham khảo |

### 10.3. Quy tắc không thể bỏ qua

- Nhiệm vụ Critical không được miễn đào tạo chỉ vì người dùng đã dùng ERP khác.
- Người dùng mới hoặc nhân sự thay thế phải có lộ trình trước khi đảm nhiệm nhiệm vụ.
- Người phê duyệt cần học kiểm soát và trách nhiệm, không chỉ thao tác bấm nút.
- Người có quyền đặc biệt cần hiểu audit, emergency access và giới hạn sử dụng.
- Nếu quy trình chưa chốt, không dạy như một quy tắc chính thức.

## 11. Chuyển khoảng trống thành mục tiêu học tập

### 11.1. Learning objective

Mục tiêu học tập cần mô tả điều người học sẽ làm được sau khóa học, điều kiện thực hiện và tiêu chí đạt.

Ví dụ chưa đủ rõ: “Hiểu quy trình thanh toán.”

Ví dụ có thể đo: “Sau khóa học, AP processor có thể kiểm tra invoice mismatch, xác định nguyên nhân, áp dụng payment block đúng trường hợp và chuyển exception tới đúng owner mà không tự bỏ qua kiểm soát.”

### 11.2. Cấu trúc mục tiêu

Một mục tiêu có thể gồm:

- **Động từ hành động:** tạo, kiểm tra, đối chiếu, phê duyệt, từ chối, giải thích, xử lý.
- **Đối tượng:** PO, invoice, stock movement, journal, master record.
- **Điều kiện:** theo role, pháp nhân, dữ liệu hoặc tình huống.
- **Tiêu chí:** đúng trường, đúng hạn mức, đủ evidence, không vi phạm kiểm soát.

### 11.3. Mục tiêu theo cấp độ

- Nhận biết: xác định đúng trạng thái, trường dữ liệu và điểm kiểm soát.
- Giải thích: mô tả lý do và tác động của một quy tắc.
- Thực hiện: hoàn thành nhiệm vụ theo quy trình.
- Phân tích: nhận biết nguyên nhân sai lệch và chọn cách xử lý.
- Đánh giá: quyết định phê duyệt/từ chối dựa trên policy.
- Hướng dẫn: hỗ trợ người khác và chuyển escalation đúng tuyến.

## 12. Thiết kế chương trình theo role

### 12.1. Nguyên tắc

Chương trình đào tạo nên chia thành:

1. **Core ERP awareness:** mục tiêu dự án, nguyên tắc dữ liệu, bảo mật, hỗ trợ và thay đổi.
2. **Process overview:** quy trình đầu-cuối và vai trò của các bộ phận.
3. **Role-based task training:** thao tác cụ thể của từng role.
4. **Exception/control training:** tình huống sai, bị block, phê duyệt và escalation.
5. **Practice/assessment:** bài thực hành và đánh giá năng lực.
6. **Go-live support:** job aid, quick reference và kênh hỗ trợ.

### 12.2. Ví dụ curriculum theo role

| Role | Nội dung bắt buộc | Thực hành trọng tâm |
|---|---|---|
| Requester | PR, cost center, approval status | Tạo PR thiếu dữ liệu và sửa đúng |
| Buyer | Supplier, PO, change order, approval | PO vượt hạn mức, supplier bị block |
| Receiving clerk | GR, partial receipt, UOM, quality | Nhận thiếu, nhận sai UOM, hàng hold |
| AP processor | Invoice, matching, duplicate, payment block | Invoice trùng và lệch PO/GR |
| Payment approver | Payee, amount, approval, bank change | Xác minh thay đổi bank detail và từ chối bất thường |
| Sales user | Sales order, pricing, credit status | Đơn vượt credit limit, discount vượt ngưỡng |
| Warehouse operator | Pick/pack/transfer/count | Partial pick, stock in transit, serial duplicate |
| Accountant | Journal, reconciliation, close | Kỳ đóng, journal không cân bằng, lệch subledger/GL |
| Data steward | Create/change/approve master | Duplicate supplier, thay đổi nhạy cảm |
| Manager | Approval inbox, reject/return, delegation | Giao dịch vượt hạn mức và maker-checker |
| Super user | Hỗ trợ, triage, hướng dẫn | Chẩn đoán lỗi, thu thập evidence và escalation |

### 12.3. Nội dung dùng chung và nội dung riêng

Các chủ đề như đăng nhập, tìm kiếm, trợ giúp, bảo mật và nguyên tắc dữ liệu có thể dạy chung. Thao tác, approval, report, exception và quyền phải dạy theo role. Không trộn người dùng chỉ xem báo cáo với người có quyền post giao dịch trong cùng bài thực hành nếu mục tiêu và quyền khác nhau.

## 13. Thiết kế đào tạo theo quy trình liên chức năng

### 13.1. Vì sao cần đào tạo theo handoff?

ERP kết nối nhiều vai trò. Một người có thể hoàn thành phần việc của mình nhưng tạo đầu vào không đầy đủ cho bộ phận tiếp theo. Đào tạo chỉ theo màn hình riêng lẻ không giúp người học hiểu tác động của dữ liệu hoặc trạng thái họ bàn giao.

### 13.2. Ví dụ P2P

| Bước | Role | Điều cần học | Handoff |
|---|---|---|---|
| Tạo PR | Requester | Vật tư, quantity, cost object, need-by date | PR đủ dữ liệu cho approver/buyer |
| Duyệt PR | Manager | Nhu cầu, ngân sách, hạn mức | Quyết định có audit |
| Tạo PO | Buyer | Supplier, giá, điều khoản, delivery | PO đã duyệt cho supplier/receiving |
| Nhận hàng | Receiving clerk | Quantity, UOM, quality, warehouse | GR đúng cho AP matching |
| Xử lý invoice | AP processor | Three-way match, duplicate, tax | Invoice đúng và block được giữ |
| Thanh toán | Payment approver | Payee, amount, due date, bank change | Payment được release đúng quyền |

Người Requester cần biết PR sai account assignment có thể làm chậm PO; Receiving clerk cần hiểu GR sai quantity ảnh hưởng invoice; AP cần biết invoice mismatch không được giải quyết bằng cách tự sửa GR.

### 13.3. Ví dụ O2C

Sales, credit management, warehouse, billing và AR cần hiểu trạng thái bàn giao. Sales user phải biết credit block cần người có thẩm quyền xử lý; kho phải biết delivery release; billing phải dựa trên sự kiện giao hàng; AR phải đối chiếu receipt và clearing.

### 13.4. Kịch bản đào tạo liên chức năng

Tổ chức lớp mô phỏng một giao dịch đi qua nhiều role. Mỗi nhóm thực hiện đúng bước của mình và bàn giao dữ liệu cho nhóm tiếp theo. Người học quan sát tác động khi đầu vào thiếu, trạng thái sai hoặc phê duyệt bị từ chối.

## 14. Đào tạo theo pháp nhân, địa điểm và ca làm

### 14.1. Core và local variation

Với mô hình nhiều pháp nhân, cần phân biệt:

- Quy trình core dùng chung.
- Quy định địa phương về thuế, hóa đơn, tiền tệ, ngôn ngữ hoặc chứng từ.
- Cấu hình riêng theo company code, plant, warehouse hoặc sales area.
- Báo cáo và trách nhiệm phê duyệt tại từng đơn vị.

Nên dạy phần core chung trước, sau đó bổ sung local variation theo nhóm. Không mặc định mọi pháp nhân có cùng quy trình chỉ vì dùng chung một ERP.

### 14.2. Nhân viên theo ca

Đối với kho, sản xuất và vận hành 24/7:

- Lập lớp lặp lại cho từng ca.
- Có super user hoặc trainer tại ca.
- Bố trí thiết bị thực hành gần nơi làm việc.
- Tạo bài thực hành ngắn theo tình huống thực tế.
- Bảo đảm người nghỉ phép hoặc làm ca đêm có cơ hội học bù.

### 14.3. Người dùng phân tán và làm việc từ xa

Kết hợp lớp trực tuyến, video ngắn, môi trường sandbox, hướng dẫn từng bước và office hour. Kiểm tra đường truyền, thiết bị, quyền truy cập và khả năng xem tài liệu trước khi lớp bắt đầu.

### 14.4. Ngôn ngữ và khả năng tiếp cận

Sử dụng ngôn ngữ người dùng hiểu; thống nhất thuật ngữ song ngữ khi giao diện ERP dùng tiếng Anh. Tài liệu cần dễ đọc, có cấu trúc, hình minh họa rõ và phương án thay thế cho người không thể tham dự trực tiếp.

## 15. Chọn phương pháp và hình thức đào tạo

| Phương pháp | Phù hợp với | Hạn chế cần quản lý |
|---|---|---|
| Instructor-led training | Quy trình phức tạp, trao đổi trực tiếp | Khó mở nhiều lớp và phụ thuộc trainer |
| Hands-on sandbox | Thao tác, dữ liệu, ngoại lệ | Cần môi trường và dữ liệu reset được |
| Train-the-trainer | Triển khai nhiều địa điểm | Cần đánh giá trainer và kiểm soát nội dung |
| E-learning | Nhận thức chung, nội dung lặp lại | Khó chứng minh kỹ năng thao tác nếu không có thực hành |
| Video/microlearning | Thao tác ngắn, nhắc lại | Cần quản lý version khi giao diện thay đổi |
| Job aid/quick reference | Công việc thường xuyên, ít ngoại lệ | Không thay thế hiểu quy trình và kiểm soát |
| Coaching tại nơi làm việc | Nhóm nhỏ, công việc đặc thù | Chất lượng phụ thuộc coach |
| Simulation/game | Ngoại lệ, quyết định và phối hợp | Cần thiết kế sát nghiệp vụ, tránh biến thành trò chơi không mục tiêu |

Chọn phương pháp theo mục tiêu học tập. Muốn người dùng thực hiện độc lập thì cần thực hành; muốn họ nhận biết rủi ro có thể dùng tình huống và thảo luận; muốn duy trì kiến thức sau lớp cần job aid, hỗ trợ tại chỗ và nhắc lại.

## 16. Thiết kế đánh giá năng lực

### 16.1. Đánh giá trước đào tạo

Pre-assessment xác định kiến thức và kỹ năng ban đầu, giúp phân nhóm người học và điều chỉnh độ sâu. Có thể dùng câu hỏi, tự đánh giá, bài thao tác ngắn hoặc phỏng vấn.

### 16.2. Đánh giá trong khóa học

- Câu hỏi kiểm tra hiểu biết sau mỗi chủ đề.
- Bài thực hành có hướng dẫn.
- Thảo luận tình huống và lựa chọn cách xử lý.
- Quan sát thao tác và phản hồi ngay.
- Bài tập phối hợp giữa các role.

### 16.3. Đánh giá sau đào tạo

Đánh giá bằng một hoặc nhiều cách:

- Knowledge test về quy trình và kiểm soát.
- Practical test trên sandbox với dữ liệu được chuẩn bị.
- Scenario assessment cho ngoại lệ.
- Quan sát thực hiện nhiệm vụ dưới điều kiện có giám sát.
- Xác nhận của trainer/manager dựa trên rubric thống nhất.

### 16.4. Tiêu chí đạt

Tiêu chí cần gắn với rủi ro và role. Ví dụ:

- Hoàn thành đủ bước và nhập đúng dữ liệu bắt buộc.
- Chọn đúng pháp nhân, kho, account assignment và currency.
- Không tự bỏ qua approval hoặc payment block.
- Nhận biết khi nào phải dừng và escalation.
- Tạo được evidence và truy vết chứng từ.

Với nhiệm vụ Critical, có thể yêu cầu pass tất cả bước kiểm soát trọng yếu, ngay cả khi điểm tổng bài kiểm tra đạt ngưỡng. Không cho phép điểm cao ở câu hỏi lý thuyết bù cho việc thực hiện sai thao tác có thể gây thanh toán hoặc ghi sổ sai.

### 16.5. Remediation

Người chưa đạt cần được:

1. Xác định chính xác năng lực còn thiếu.
2. Học lại phần liên quan hoặc được coaching.
3. Thực hành lại với dữ liệu khác.
4. Đánh giá lại theo cùng rubric.
5. Chỉ đảm nhiệm nhiệm vụ sau khi đáp ứng điều kiện được phê duyệt.

Việc chưa đạt đào tạo không tự động cho phép quản lý cấp quyền rộng hơn để người dùng “thử làm”. Access authorization và training certification là hai điều kiện riêng.

## 17. Đo hiệu quả đào tạo

### 17.1. Bốn lớp đo lường tham khảo

| Cấp | Câu hỏi | Ví dụ chỉ số |
|---|---|---|
| Reaction | Người học thấy nội dung có liên quan và dễ áp dụng không? | Mức hữu ích, mức rõ ràng |
| Learning | Kiến thức/kỹ năng có tăng không? | Pre/post test, practical pass rate |
| Behavior | Người học có áp dụng đúng khi làm việc không? | Tỷ lệ thao tác đúng, số lần cần hỗ trợ |
| Results | Kết quả vận hành có cải thiện không? | Rework, error rate, cycle time, control exception |

Reaction tốt không chứng minh năng lực. Learning tốt cũng chưa chắc chuyển thành hành vi nếu hệ thống, quy trình hoặc môi trường làm việc cản trở.

### 17.2. KPI theo role/quy trình

- Training completion theo role, pháp nhân và ca.
- Certification/pass rate cho nhiệm vụ Critical.
- Tỷ lệ người dùng cần học lại.
- Số lỗi nhập liệu hoặc chứng từ bị trả lại.
- Tỷ lệ invoice mismatch do lỗi thao tác.
- Số lần self-approval attempt hoặc exception do hiểu sai quy trình.
- Thời gian xử lý giao dịch và số lần escalation.
- Số ticket hỗ trợ theo nhóm người dùng.
- Tỷ lệ dùng đúng job aid hoặc hoàn thành refresher.

Đặt baseline trước đào tạo và so sánh sau go-live trong cùng phạm vi. Phải xét yếu tố khác như độ ổn định hệ thống, chất lượng master data, tải công việc và thay đổi chính sách trước khi kết luận đào tạo tạo ra cải thiện.

### 17.3. Theo dõi sau go-live

Trong giai đoạn hypercare:

- Thu thập câu hỏi và lỗi theo role/process.
- Nhận diện chủ đề người dùng thường nhầm.
- Tổ chức microlearning hoặc coaching bổ sung.
- Cập nhật job aid khi có thay đổi đã được phê duyệt.
- Phân biệt lỗi do thiếu kỹ năng với defect hệ thống.
- Chuyển insight về process owner và training owner.

## 18. Kế hoạch và lịch đào tạo

### 18.1. Các bước lập kế hoạch

1. Chốt danh sách role/persona và population.
2. Xác định learning objective và mức yêu cầu.
3. Ưu tiên theo risk, gap và ngày go-live.
4. Chọn curriculum, trainer và phương pháp.
5. Chuẩn bị sandbox, user, role, dữ liệu và tài liệu.
6. Xếp lớp theo địa điểm, ca và khả năng tham gia.
7. Thực hiện đào tạo và đánh giá.
8. Lập danh sách người chưa đạt/chưa tham gia và kế hoạch bù.
9. Bàn giao job aid, support channel và kế hoạch refresher.

### 18.2. Xác định năng lực trainer

Trainer cần hiểu quy trình và cấu hình liên quan, thực hiện được scenario, giải thích ngoại lệ và biết khi nào chuyển vấn đề cho chuyên gia. Train-the-trainer cần đánh giá cả khả năng giảng giải, hướng dẫn thực hành và xử lý câu hỏi, không chỉ yêu cầu tham dự một buổi giới thiệu.

### 18.3. Kích thước lớp và môi trường

Lớp thực hành nên đủ nhỏ để trainer quan sát thao tác. Chuẩn bị tài khoản riêng, dữ liệu riêng hoặc cơ chế reset để người học không làm ảnh hưởng kết quả của nhau. Với giao dịch có nhiều bước, bố trí thời gian cho việc tạo chứng từ, chờ workflow và đối chiếu.

### 18.4. Training readiness gate

Trước khi mở lớp, xác nhận:

- Nội dung đã được process owner duyệt.
- Giao diện và build trong tài liệu khớp môi trường.
- Trainer đã được chuẩn bị.
- User/role và dữ liệu sandbox hoạt động.
- Kịch bản có cả ngoại lệ quan trọng.
- Lịch và địa điểm đã được xác nhận.
- Có phương án lớp bù và hỗ trợ.

## 19. Quản lý tài liệu đào tạo

### 19.1. Các loại tài liệu

| Tài liệu | Mục đích | Nội dung chính |
|---|---|---|
| Process overview | Hiểu luồng đầu-cuối | Sơ đồ, vai trò, handoff, kiểm soát |
| Role-based manual | Hướng dẫn theo role | Nhiệm vụ, bước thực hiện, expected result |
| Work instruction | Hướng dẫn công việc cụ thể | Precondition, steps, exception, evidence |
| Quick reference/job aid | Tra cứu nhanh | Trường quan trọng, trạng thái, mẹo và escalation |
| Scenario workbook | Thực hành | Dữ liệu, nhiệm vụ, kết quả mong đợi |
| FAQ/troubleshooting | Giải đáp lỗi thường gặp | Triệu chứng, kiểm tra, hướng xử lý, owner |
| Trainer guide | Hỗ trợ giảng dạy | Agenda, demo, câu hỏi, đáp án và rubric |
| Assessment pack | Đánh giá năng lực | Knowledge test, practical test và tiêu chí đạt |

### 19.2. Kiểm soát phiên bản

Mỗi tài liệu cần có:

- Document ID, title và owner.
- Role/process áp dụng.
- System/build hoặc configuration version liên quan.
- Ngày hiệu lực, version và lịch sử thay đổi.
- Người soạn, reviewer và approver.
- Liên kết tới requirement/process/work instruction.
- Nơi lưu và nhóm người được phép truy cập.

Khi giao diện, role, workflow hoặc chính sách thay đổi, đánh giá tài liệu bị ảnh hưởng và cập nhật trước khi phát hành hướng dẫn mới. Không để ảnh chụp màn hình cũ tiếp tục được dùng như chỉ dẫn hiện hành.

### 19.3. Quản lý nội dung nhạy cảm

Không đưa mật khẩu, token, tài khoản ngân hàng thật, dữ liệu khách hàng hoặc thông tin cá nhân không cần thiết vào tài liệu. Dùng dữ liệu mẫu và che thông tin nhạy cảm trong screenshot. Chỉ phân phối tài liệu theo quyền phù hợp.

## 20. Ví dụ phân tích nhu cầu theo role trong P2P

### 20.1. Bối cảnh

Một doanh nghiệp triển khai quy trình P2P trên ERP. Các bước được chuẩn hóa từ PR, PO, GR, invoice đến payment. Một số thao tác chuyển từ email/bảng tính sang workflow; invoice được đối chiếu với PO và GR; thay đổi bank detail cần phê duyệt độc lập.

Nhóm người dùng gồm Requester, Buyer, Receiving clerk, AP processor, Payment approver và Manager. TNA cần xác định mỗi nhóm phải thực hiện được nhiệm vụ gì và khoảng trống nào ảnh hưởng go-live.

### 20.2. Ma trận minh họa

| Role | Năng lực cần có | Hiện tại | Yêu cầu | Khoảng trống | Hành động |
|---|---|---:|---:|---:|---|
| Requester | Tạo PR đúng cost object | 2 | 3 | 1 | Lớp PR và thực hành dữ liệu thiếu |
| Buyer | Tạo PO, xử lý change order | 2 | 3 | 1 | Lớp PO và approval threshold |
| Receiving clerk | Ghi GR partial, UOM và quality hold | 1 | 3 | 2 | Thực hành tại sandbox theo ca |
| AP processor | Matching, duplicate, payment block | 1 | 3 | 2 | Lớp chuyên sâu và practical test |
| Payment approver | Review payee, bank change và release | 2 | 3 | 1 | Workshop kiểm soát và tình huống rủi ro |
| Manager | Duyệt PR/PO, reject/return | 2 | 3 | 1 | Lớp ngắn theo approval inbox |

### 20.3. Phân tích ưu tiên

- AP processor có Gap 2 và thao tác liên quan công nợ, duplicate invoice, payment block: ưu tiên Critical/High tùy risk policy.
- Receiving clerk có Gap 2; GR sai ảnh hưởng matching và tồn kho: ưu tiên High.
- Payment approver cần luyện xác minh payee và thay đổi bank detail dù Gap chỉ 1, vì rủi ro tài chính cao.
- Manager có thể dùng lớp ngắn và bài thực hành approval thay vì học toàn bộ quy trình nhập liệu.
- Requester cần job aid và thực hành PR; không cần nội dung sâu về payment release.

### 20.4. Kết quả cần có

- Role catalogue và population được manager xác nhận.
- Competency matrix có mức hiện tại/yêu cầu và evidence.
- Curriculum riêng theo role, có phần core dùng chung.
- Kế hoạch lớp theo địa điểm/ca.
- Practical assessment cho các nhiệm vụ Critical.
- Danh sách người chưa đạt và kế hoạch remediation.
- Job aid và support channel cho giai đoạn hypercare.

## 21. Mẫu biểu sử dụng trong dự án

### 21.1. Mẫu role training profile

~~~text
ROLE / PERSONA ID:
ROLE NAME:
BUSINESS PROCESS:
LEGAL ENTITY / ORG SCOPE:
POPULATION / LOCATION / SHIFT:
TASKS AND RESPONSIBILITIES:
DECISIONS / APPROVALS:
UPSTREAM / DOWNSTREAM HANDOFF:
REQUIRED COMPETENCIES:
REQUIRED PROFICIENCY LEVEL:
TRAINING OWNER:
ASSESSMENT METHOD:
~~~

### 21.2. Mẫu competency gap record

~~~text
PERSONA / ROLE:
PROCESS / TASK:
COMPETENCY:
REQUIRED LEVEL:
CURRENT LEVEL:
EVIDENCE:
GAP:
RISK / PRIORITY:
LEARNING OBJECTIVE:
TRAINING / COACHING ACTION:
ASSESSMENT / PASS CRITERIA:
OWNER / TARGET DATE:
~~~

### 21.3. Mẫu training session plan

~~~text
COURSE ID / TITLE:
TARGET ROLE / POPULATION:
LEARNING OBJECTIVES:
PREREQUISITES:
AGENDA / DURATION:
TRAINER / SUPER USER:
ENVIRONMENT / USER / DATA:
SCENARIOS / EXCEPTIONS:
MATERIALS / JOB AIDS:
ASSESSMENT:
ATTENDANCE / PASS STATUS:
REMEDIATION PLAN:
~~~

### 21.4. Mẫu training readiness report

~~~text
ROLE / PROCESS:
TOTAL POPULATION:
TRAINED:
ASSESSED:
PASSED:
NOT ATTENDED:
NOT PASSED:
CRITICAL GAPS:
OPEN ACTIONS / OWNER:
GO-LIVE READINESS:
APPROVER / DATE:
~~~

## 22. Bài tập vận dụng

### 22.1. Dữ kiện

Một doanh nghiệp triển khai ERP cho hai pháp nhân LE01 và LE02. Quy trình P2P dùng chung phần core, nhưng approval limit và một số supplier thuộc phạm vi riêng. Nhóm người dùng dự kiến:

- 40 Requester: tạo PR hằng tuần.
- 12 Buyer: tạo PO và xử lý thay đổi.
- 18 Receiving clerk: làm việc theo ba ca.
- 10 AP processor: xử lý invoice hằng ngày.
- 6 Payment approver: duyệt payment.
- 8 Manager: duyệt PR/PO.

Kết quả khảo sát và đánh giá ban đầu:

| Role | Năng lực | Mức hiện tại | Mức yêu cầu |
|---|---|---:|---:|
| Requester | Tạo PR đúng cost object | 2 | 3 |
| Buyer | PO và approval threshold | 2 | 3 |
| Receiving clerk | Partial receipt và UOM | 1 | 3 |
| AP processor | Three-way match và duplicate invoice | 1 | 3 |
| Payment approver | Xác minh bank change và release | 2 | 3 |
| Manager | Review và reject/return approval | 2 | 3 |

Các thay đổi đáng chú ý: workflow phê duyệt thay email; invoice matching tự động; supplier bank detail cần phê duyệt độc lập; Receiving clerk phải ghi nhận partial receipt trực tiếp trên thiết bị kho.

### 22.2. Yêu cầu

1. Xác định các nhóm đối tượng và số lượng người học.
2. Phân loại nhiệm vụ New, Changed, Retained, Removed hoặc Transferred.
3. Tính Gap cho từng năng lực.
4. Ưu tiên đào tạo theo rủi ro và thời điểm go-live.
5. Đề xuất curriculum và hình thức đào tạo cho từng role.
6. Xác định các scenario thực hành và tiêu chí đạt cho AP processor, Receiving clerk và Payment approver.
7. Đề xuất lịch học phù hợp với ba ca kho.
8. Xác định KPI theo dõi sau go-live và cách phân biệt lỗi đào tạo với lỗi hệ thống.

### 22.3. Gợi ý tự đối chiếu

- Tổng population là 94 người. Phải xác nhận người có nhiều role để tránh đếm trùng và xác định lớp phù hợp.
- Gap lần lượt là 1, 1, 2, 2, 1 và 1. Receiving clerk và AP processor có khoảng trống lớn nhất; Payment approver vẫn cần ưu tiên cao do thay đổi bank detail và payment release.
- AP processor cần thực hành invoice khớp, thiếu GR, duplicate invoice, sai UOM/price và payment block; tiêu chí đạt gồm nhận biết mismatch, giữ block và chuyển đúng owner.
- Receiving clerk cần thực hành nhận đủ/thiếu, UOM khác nhau, quality hold và ghi nhận trên thiết bị; kiểm tra số lượng và stock status sau post.
- Payment approver cần kiểm tra payee, amount, bank change approval, company code và audit history; không tự phê duyệt giao dịch do mình tạo.
- Lớp kho phải lặp lại theo ba ca, có super user mỗi ca và lớp bù cho người nghỉ.
- KPI gồm completion/pass rate theo role/ca, tỷ lệ GR sai, invoice mismatch do thao tác, duplicate handling, số payment exception và ticket hỗ trợ.
- Khi lỗi tập trung ở một build hoặc một mapping, điều tra system/data defect trước khi kết luận người dùng thiếu kỹ năng.

## 23. Checklist phân tích nhu cầu đào tạo

- [ ] Quy trình to-be và phạm vi triển khai đã được xác nhận.
- [ ] Đã xác định các pháp nhân, địa điểm, ca và nhóm người dùng bị ảnh hưởng.
- [ ] Role catalogue phản ánh nhiệm vụ và trách nhiệm thực tế.
- [ ] Đã lập bản đồ quy trình và handoff giữa các role.
- [ ] Đã phân loại nhiệm vụ mới, thay đổi, giữ nguyên, loại bỏ và chuyển giao.
- [ ] Năng lực được mô tả bằng hành vi có thể quan sát.
- [ ] Mức năng lực hiện tại có bằng chứng, không chỉ dựa trên tự đánh giá.
- [ ] Mức yêu cầu phù hợp với rủi ro và trách nhiệm.
- [ ] Khoảng trống được xác định theo role/process/persona.
- [ ] Nhu cầu cấp quyền, sửa quy trình hoặc sửa hệ thống được tách khỏi nhu cầu đào tạo.
- [ ] Nhiệm vụ Critical/High có curriculum và practical assessment.
- [ ] Learning objective có điều kiện và tiêu chí đạt rõ.
- [ ] Phương pháp đào tạo phù hợp với mục tiêu và điều kiện làm việc.
- [ ] Trainer, sandbox, user, role và test data sẵn sàng.
- [ ] Tài liệu có version, owner, reviewer và ngày hiệu lực.
- [ ] Lịch đào tạo bao phủ các ca và địa điểm.
- [ ] Có kế hoạch đánh giá, remediation và đào tạo bù.
- [ ] Có KPI và baseline để đo hiệu quả sau go-live.
- [ ] Super user, support channel và hypercare readiness được xác định.

## 24. Ghi nhớ

Phân tích nhu cầu đào tạo ERP bắt đầu từ quy trình và nhiệm vụ, nối tới role/persona, rồi xác định năng lực cần có và khoảng trống của người học. Role cho biết người dùng chịu trách nhiệm và được phép làm gì; quy trình cho biết nhiệm vụ nằm ở đâu trong chuỗi đầu-cuối; competency matrix cho biết họ cần đạt mức nào và cần hỗ trợ gì.

Một chương trình tốt không chỉ dạy thao tác trên màn hình. Nó giúp người dùng hiểu dữ liệu, điểm kiểm soát, handoff, ngoại lệ và cách escalation. Nhu cầu đào tạo phải được phân biệt với lỗi quyền, cấu hình, dữ liệu hoặc quy trình. Ưu tiên dựa trên rủi ro và thời điểm go-live; hiệu quả được xác nhận bằng thực hành, đánh giá và kết quả vận hành. Khi TNA được duy trì cùng thay đổi role, quy trình và phiên bản ERP, tổ chức có thể chuẩn bị đúng người cho đúng nhiệm vụ và duy trì năng lực sau go-live.
