# Đánh giá ảnh hưởng của bản nâng cấp ERP đến phần mở rộng

## 1. Vì sao nâng cấp ERP có thể làm phần mở rộng ngừng hoạt động?

ERP thường được mở rộng để phù hợp quy trình riêng của doanh nghiệp: thêm trường trên chứng từ, điều chỉnh workflow phê duyệt, tích hợp WMS, xây báo cáo quản trị, bổ sung quy tắc tính giá hoặc tạo giao diện cho thiết bị tại kho. Những phần mở rộng này có thể hoạt động ổn định trên phiên bản hiện tại nhưng bị ảnh hưởng khi nhà cung cấp thay đổi API, mô hình dữ liệu, sự kiện, giao diện, cơ chế xác thực, quyền hoặc hành vi chuẩn.

Một bản nâng cấp không chỉ thay đổi mã ứng dụng. Nó có thể thay schema cơ sở dữ liệu, đổi định dạng thông điệp, bỏ một endpoint, thay cách tính trường mặc định, cập nhật framework, siết quyền truy cập hoặc thay đổi lịch chạy batch. Phần mở rộng phụ thuộc trực tiếp hay gián tiếp vào những thành phần đó có thể lỗi ngay, chạy sai mà không báo lỗi, hoặc tạo ra kết quả nghiệp vụ khác trước.

Trong dịch vụ **ERP_IMPLEMENTATION**, đánh giá ảnh hưởng nâng cấp phải gắn với lựa chọn giải pháp, khảo sát fit–gap, thiết kế To-Be, cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống và hỗ trợ vận hành. Mục tiêu là xác định **phần mở rộng nào còn tương thích, phần nào cần sửa, phần nào nên thay bằng khả năng chuẩn và phần nào phải loại bỏ**, sau đó chứng minh bằng kiểm thử trên phiên bản đích.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt cấu hình chuẩn, phần mở rộng được hỗ trợ và tùy biến có rủi ro nâng cấp cao.
2. Lập danh mục extension và truy vết từng phần tới yêu cầu, chủ sở hữu, thành phần phụ thuộc và quy trình bị ảnh hưởng.
3. Đọc release notes, compatibility matrix và thông báo deprecated/removed để xác định thay đổi liên quan.
4. Đánh giá tác động đến API, schema, event, workflow, UI, security, báo cáo và dữ liệu.
5. Chấm mức rủi ro, chọn phương án giữ, sửa, thay thế hoặc ngừng sử dụng.
6. Xây dựng kế hoạch kiểm thử hồi quy, rehearsal nâng cấp, cutover và khôi phục.
7. Quản trị technical debt và duy trì bằng chứng tương thích qua các phiên bản.

## 2. Phân biệt cấu hình, phần mở rộng và tùy biến

Các giải pháp ERP sử dụng thuật ngữ khác nhau; cần phân loại theo **cơ chế thực hiện và mức độ phụ thuộc vào lõi sản phẩm**, không chỉ theo tên gọi nhà cung cấp.

| Loại | Mô tả | Ví dụ | Rủi ro nâng cấp thường gặp |
| --- | --- | --- | --- |
| **Cấu hình chuẩn (configuration)** | Thay đổi hành vi qua tham số và chức năng được sản phẩm hỗ trợ | Approval matrix, dung sai đối chiếu, company scope | Tham số bị đổi tên, đổi mặc định hoặc thay ý nghĩa |
| **Workflow/low-code extension** | Quy trình, rule hoặc ứng dụng xây trên công cụ mở rộng chính thức | Bước duyệt bổ sung, form yêu cầu mua | Thay workflow engine, expression language hoặc quyền |
| **API/integration extension** | Ứng dụng ngoài hoặc giao diện dùng API/event được công bố | ERP ↔ WMS, ngân hàng, hóa đơn điện tử | API version, schema, authentication, rate limit, event thay đổi |
| **UI extension** | Thành phần giao diện, màn hình, field hoặc action bổ sung qua framework hỗ trợ | Nút gọi kiểm tra hạn mức, tab dữ liệu mở rộng | UI framework, component lifecycle, accessibility hoặc security thay đổi |
| **Report/analytics extension** | Báo cáo, truy vấn, semantic model hoặc dashboard riêng | Báo cáo tuổi nợ, phân tích tồn theo lô | Data model, view, measure, quyền dataset thay đổi |
| **Custom code/module** | Mã bổ sung chạy trong hoặc cạnh ứng dụng ERP | Quy tắc định giá, plugin xử lý chứng từ | Phụ thuộc class nội bộ, framework, runtime và thư viện |
| **Database customization** | Thay schema hoặc truy cập trực tiếp cấu trúc lưu trữ không qua API hỗ trợ | Trigger, stored procedure, cập nhật bảng lõi | Rất dễ hỏng khi schema thay đổi; có thể làm mất hỗ trợ nhà cung cấp |
| **Script/batch/job** | Tác vụ chạy định kỳ hoặc theo sự kiện | Nạp dữ liệu, đối soát, gửi thông báo | Thay scheduler, quyền, format file, thứ tự chạy |
| **Security extension** | Role, policy, identity mapping hoặc kiểm soát bổ sung | Role AP Approver, SSO mapping | Thay mô hình quyền, token, scope hoặc mặc định bảo mật |

**Cấu hình chuẩn cũng cần kiểm tra khi nâng cấp.** Việc được hỗ trợ không có nghĩa nhà cung cấp cam kết mọi tham số giữ nguyên ý nghĩa qua mọi phiên bản. Ngược lại, một extension chạy ngoài ERP qua API được công bố và có versioning rõ ràng thường dễ quản trị hơn một tùy biến truy cập trực tiếp bảng lõi, nhưng vẫn cần kiểm thử.

### 2.1. Mức độ phụ thuộc vào lõi ERP

Có thể phân loại sơ bộ:

- **Mức thấp:** sử dụng giao diện cấu hình, API/event công bố, extension point được hỗ trợ và contract có version.
- **Mức trung bình:** dùng low-code framework, report model, workflow hook hoặc SDK có phụ thuộc phiên bản.
- **Mức cao:** gọi class nội bộ, truy cập bảng lõi, override logic chuẩn, sửa file hệ thống hoặc phụ thuộc vào thứ tự thực thi không được cam kết.

Mức phân loại là đầu vào đánh giá, không thay thế việc kiểm tra tài liệu và chạy thử. Một API được công bố vẫn có thể thay đổi theo major version; một cấu hình chuẩn có thể ảnh hưởng rộng nếu thay mặc định cho toàn tenant.

## 3. Xác định phạm vi nâng cấp và phiên bản đích

Trước khi đánh giá extension, phải biết chính xác **đang nâng từ đâu lên đâu**.

### 3.1. Thông tin phiên bản cần thu thập

| Thông tin | Câu hỏi cần trả lời |
| --- | --- |
| Phiên bản hiện tại | ERP core, module, database, runtime, middleware đang ở bản nào? |
| Phiên bản đích | Bản đích, build number, patch level và ngày phát hành là gì? |
| Đường nâng cấp | Có thể nâng trực tiếp hay phải qua phiên bản trung gian? |
| Phạm vi module | Finance, Procurement, Inventory, Manufacturing, HR, CRM hoặc module nào thay đổi? |
| Nền tảng | OS, database engine, browser, Java/.NET/runtime, container hoặc cloud service có thay đổi không? |
| Kiến trúc triển khai | On-premises, private cloud, SaaS hay hybrid? |
| API/SDK | Phiên bản API, SDK và thư viện hỗ trợ nào được yêu cầu? |
| Tương thích | Nhà cung cấp công bố compatibility matrix, support window và giới hạn nào? |
| Tùy chọn nâng cấp | In-place, parallel environment, rolling deployment hay vendor-managed release? |
| Cửa sổ và ràng buộc | Có close kỳ, mùa cao điểm, freeze hoặc cam kết SLA nào? |

### 3.2. Không suy luận từ số phiên bản

Không thể chỉ dựa vào việc phiên bản tăng từ 10 lên 11 để kết luận mức thay đổi lớn hay nhỏ. Cần xem:

- Release notes của từng phiên bản liên quan trong đường nâng cấp.
- Upgrade guide và prerequisite.
- API/SDK compatibility và danh sách endpoint bị deprecated/removed.
- Schema/data migration notes.
- Security advisory và thay đổi quyền mặc định.
- Known issues, limitations và hotfix được yêu cầu.
- Thông báo về workflow engine, reporting, UI framework, batch và integration runtime.

Nếu nâng qua nhiều phiên bản trung gian, phải tổng hợp thay đổi trên **toàn bộ đường đi**, không chỉ so sánh release notes của phiên bản hiện tại và phiên bản cuối.

### 3.3. Các nguồn bằng chứng

Ưu tiên nguồn chính thức theo phiên bản:

1. Upgrade guide và release notes của nhà cung cấp.
2. API reference, SDK guide, deprecation/removal notice.
3. Compatibility matrix và thông báo hỗ trợ sản phẩm.
4. Kết quả kiểm thử trên sandbox/staging của đúng phiên bản đích.
5. Mã nguồn, cấu hình, manifest và log của extension doanh nghiệp.
6. Xác nhận của đối tác triển khai hoặc nhà cung cấp, có mã case và nội dung cụ thể.

Một phát biểu bán hàng như “tương thích hoàn toàn” chưa đủ bằng chứng nếu không xác định module, phiên bản, extension, môi trường và phạm vi đã kiểm tra.

## 4. Lập danh mục phần mở rộng (Extension Inventory)

Không thể đánh giá tác động nếu không biết doanh nghiệp đang có những extension nào. Danh mục phải bao gồm cả phần do đối tác triển khai tạo, phần do IT nội bộ tự viết và phần do bộ phận nghiệp vụ tự xây bằng low-code.

### 4.1. Trường thông tin tối thiểu

| Trường | Nội dung |
| --- | --- |
| Extension ID / Name | Mã và tên duy nhất |
| Type | Config, workflow, API, UI, report, code, DB, batch, security |
| Business purpose | Mục tiêu và vấn đề nghiệp vụ giải quyết |
| Process/module | Quy trình và phân hệ bị ảnh hưởng |
| Owner | Chủ nghiệp vụ chịu trách nhiệm |
| Technical owner | Nhóm chịu trách nhiệm mã/cấu hình/vận hành |
| Version/deployment | Phiên bản, môi trường và ngày triển khai |
| Source/repository | Vị trí mã nguồn, package hoặc cấu hình được kiểm soát |
| Extension point | API, event, hook, SDK, table, view hoặc workflow |
| Dependencies | Module, library, service, schema, endpoint, role |
| Data classification | Loại dữ liệu được đọc/ghi |
| Criticality | Mức trọng yếu với nghiệp vụ |
| Usage | Tần suất, số người dùng, số giao dịch |
| Support model | Vendor, partner, internal team |
| Recovery | Cách tắt, quay lui, khôi phục hoặc xử lý bù |
| Last verified | Lần kiểm thử tương thích gần nhất và bằng chứng |

### 4.2. Ví dụ inventory

| ID | Extension | Loại | Phụ thuộc chính | Owner | Mức trọng yếu |
| --- | --- | --- | --- | --- | --- |
| EXT-AP-004 | Chặn hóa đơn vượt lượng nhận | Workflow/config | AP workflow, GR status, approval role | AP Process Owner | Cao |
| EXT-WMS-007 | Đồng bộ xác nhận nhận hàng | API integration | WMS event, ERP receiving API, event ID | Integration Lead | Rất cao |
| EXT-FIN-003 | Báo cáo tuổi nợ tùy chỉnh | Report | AP data model, currency, company scope | Finance Controller | Cao |
| EXT-SEC-002 | Mapping role theo pháp nhân | Security | IdP group, company scope, role catalog | Security Owner | Rất cao |
| EXT-OPS-009 | Job đối soát dữ liệu hằng đêm | Batch | Scheduler, database view, file export | IT Operations | Trung bình |

Các mã và mô tả trên chỉ minh họa cấu trúc. Inventory thật phải có chủ sở hữu, phiên bản, vị trí hiện vật và xác nhận sử dụng.

### 4.3. Phát hiện extension ẩn

Ngoài danh sách chính thức, cần rà soát:

- API client, webhook, scheduled job và service account.
- Stored procedure, trigger, view hoặc query đọc bảng ERP.
- Spreadsheet macro, RPA và script chạy trên máy chủ.
- Báo cáo được người dùng tự xây trong công cụ BI.
- Workflow do quản trị viên tạo nhưng không có tài liệu.
- Field, form, plugin và dashboard được tạo qua low-code.
- Tích hợp do nhà cung cấp thứ ba vận hành.

Đối chiếu inventory với log truy cập, API gateway, scheduler, repository, deployment record và danh sách service identity. Không được mặc định “không có trong danh mục” nghĩa là “không còn sử dụng”.

## 5. Xây dựng bản đồ phụ thuộc (Dependency Map)

Một extension thường phụ thuộc vào nhiều lớp. Ví dụ extension đồng bộ WMS có thể phụ thuộc API receiving, trạng thái QC, mã kho, đơn vị tính, event queue, quyền service account và mapping pháp nhân. Khi một lớp thay đổi, ảnh hưởng có thể lan sang các phần khác.

### 5.1. Các loại phụ thuộc

| Lớp | Thành phần | Câu hỏi kiểm tra |
| --- | --- | --- |
| ERP core | Module, business object, transaction lifecycle | Đối tượng hoặc trạng thái có đổi không? |
| Data/schema | Bảng, field, datatype, view, key, index | Field bị đổi, bỏ hoặc chuyển đổi không? |
| API/contract | Endpoint, method, payload, status code | Contract có tương thích ngược không? |
| Event/message | Event type, schema, ordering, retry | Event mới/cũ có còn được nhận đúng không? |
| Workflow | Trigger, state, expression, approval matrix | Engine hoặc điều kiện chuyển trạng thái có đổi không? |
| UI/framework | Component, lifecycle, form extension | Hook hoặc component có còn được hỗ trợ không? |
| Security | Role, scope, OAuth scope, certificate | Quyền mặc định hoặc token policy có thay đổi không? |
| Runtime/library | SDK, language, package, OS | Có yêu cầu nâng runtime hoặc thư viện không? |
| Reporting | Semantic model, view, measure, row-level security | Công thức và phạm vi dữ liệu có thay đổi không? |
| Operations | Scheduler, monitoring, backup, deployment | Job, alert hoặc quy trình vận hành có cần sửa không? |

### 5.2. Đồ thị phụ thuộc minh họa

~~~mermaid
flowchart LR
    A["ERP Upgrade"] --> B["Receiving API vNext"]
    A --> C["Inventory schema change"]
    A --> D["Role / OAuth policy change"]
    B --> E["EXT-WMS-007"]
    C --> E
    D --> E
    C --> F["EXT-FIN-003 report"]
    A --> G["Workflow engine change"]
    G --> H["EXT-AP-004"]
    D --> H
    A --> I["Scheduler/runtime change"]
    I --> J["EXT-OPS-009"]
~~~

Đồ thị phải chỉ rõ **chiều phụ thuộc** và quan hệ version. Nếu một extension dùng trực tiếp field của bảng nội bộ, rủi ro thường cao hơn so với dùng API công bố; tuy nhiên mức độ thực tế vẫn phụ thuộc hợp đồng hỗ trợ và kiểm thử.

### 5.3. Kiểm tra phụ thuộc gián tiếp

Không chỉ tìm tên API được gọi trực tiếp. Cần xem:

- Một SDK kéo theo thư viện khác có thể không tương thích runtime mới.
- Một workflow dùng role mà bản nâng cấp thay tên hoặc đổi scope.
- Một report dùng view chuẩn mà nhà cung cấp thay cấu trúc.
- Một job chạy sau batch khác; khi lịch batch thay đổi, kết quả đối soát bị ảnh hưởng.
- Một API trả trạng thái mới khiến extension hiểu nhầm là thành công.
- Một service account mất quyền mặc định sau khi chính sách bảo mật thay đổi.

## 6. Đọc release notes để tìm tín hiệu ảnh hưởng

### 6.1. Từ khóa cần tìm

Khi rà soát release notes, tập trung vào các thông báo:

- **Deprecated:** chức năng/API vẫn còn nhưng đã được thông báo sẽ ngừng hỗ trợ trong tương lai.
- **Removed/Retired:** thành phần đã bị loại bỏ hoặc không còn được hỗ trợ.
- **Changed behavior:** hành vi mặc định hoặc quy tắc nghiệp vụ thay đổi.
- **Breaking change:** thay đổi có thể làm client/extension cũ không hoạt động.
- **Schema migration:** field, datatype, relation, index hoặc data model thay đổi.
- **Security change:** quyền, xác thực, token, TLS, encryption hoặc policy thay đổi.
- **Runtime/framework change:** phiên bản ngôn ngữ, thư viện, SDK hoặc UI framework thay đổi.
- **Performance/limit change:** rate limit, batch size, timeout, concurrency hoặc giới hạn dữ liệu thay đổi.
- **Known issue:** lỗi đã biết có thể ảnh hưởng module hoặc extension.

### 6.2. Bảng đối chiếu release note với inventory

| Release note item | Extension liên quan | Bằng chứng cần kiểm tra | Kết luận ban đầu |
| --- | --- | --- | --- |
| Receiving API đổi field acceptedQuantity | EXT-WMS-007 | API contract, mapping, payload test | Potential impact |
| Inventory view đổi tên field trạng thái | EXT-FIN-003, EXT-OPS-009 | SQL/query, report model, batch output | Potential impact |
| Workflow expression engine nâng phiên bản | EXT-AP-004 | Expression, state transition, UAT script | Potential impact |
| OAuth scope mặc định bị thu hẹp | EXT-WMS-007, EXT-SEC-002 | Service account, token, API authorization | Potential impact |
| Scheduler thay cơ chế retry | EXT-OPS-009 | Job config, duplicate handling, monitoring | Potential impact |

Không đánh dấu “bị ảnh hưởng” chỉ vì từ khóa xuất hiện; cần liên kết đúng thành phần, phiên bản và đường chạy. Ngược lại, không đánh dấu “không ảnh hưởng” chỉ vì release notes không nêu rõ extension cụ thể.

### 6.3. Kết quả phân loại bằng chứng

Có thể dùng các nhãn:

- **Confirmed impact:** đã xác định dependency trực tiếp và có bằng chứng thay đổi liên quan.
- **Potential impact:** có liên quan nhưng chưa đủ thông tin để kết luận.
- **No known impact:** đã rà soát dependency và tài liệu hiện có, chưa thấy thay đổi liên quan; vẫn cần test phù hợp.
- **Not assessed:** chưa đánh giá.
- **Vendor confirmation pending:** đang chờ xác nhận có phạm vi cụ thể.

Không dùng “No impact” tuyệt đối nếu chưa có inventory đầy đủ hoặc chưa chạy test. Ghi rõ giới hạn đánh giá.

## 7. Đánh giá tương thích theo từng lớp kỹ thuật

### 7.1. API và integration contract

Kiểm tra:

- Endpoint, HTTP method, version path và authentication scheme.
- Field bắt buộc/tùy chọn, datatype, precision, enum và nullability.
- Ý nghĩa trạng thái, error code, pagination và sorting.
- Timeout, retry, rate limit, concurrency và idempotency.
- Event ordering, duplicate delivery và dead-letter handling.
- Versioning, backward compatibility và sunset date.

Một thay đổi từ quantityReceived sang quantityAccepted có thể không gây lỗi HTTP nhưng làm nghiệp vụ tính sai lượng được phép ghi hóa đơn nếu mapping cũ vẫn đọc field trước hoặc default về 0.

### 7.2. Schema và data model

Rà soát:

- Bảng/view/field có bị đổi tên, datatype, precision hoặc nullability không?
- Quan hệ khóa chính/ngoại, unique constraint và index có thay đổi không?
- Trạng thái hoặc enum có giá trị mới/đổi nghĩa không?
- Field được chuyển sang object khác hay chỉ còn truy cập qua API?
- Query extension có phụ thuộc thứ tự cột hoặc tên nội bộ không?
- Migration có backfill dữ liệu cũ và xử lý bản ghi null/invalid không?

Truy cập trực tiếp bảng lõi có thể không nằm trong giao diện mở rộng được hỗ trợ. Nếu đang tồn tại, cần đánh giá khả năng thay bằng API, view/extension point chính thức hoặc data service được nhà cung cấp công bố.

### 7.3. Workflow và business rules

Kiểm tra:

- Trigger, event, state và thứ tự thực thi.
- Expression language, function, variable và context.
- Điều kiện phê duyệt, hạn mức, delegation và SoD.
- Quy tắc timeout, retry, escalation và cancellation.
- Mặc định khi field thiếu hoặc policy không tìm thấy.
- Các task đang chờ tại thời điểm nâng cấp.

Không chỉ test workflow mới tạo. Cần xác định các instance đang chạy có được tiếp tục trên engine mới, được migrate hay phải kết thúc trước cửa sổ nâng cấp.

### 7.4. UI và trải nghiệm người dùng

Kiểm tra component lifecycle, extension point, event handler, form validation, localization, accessibility, browser support và responsive behavior. Một nút custom có thể vẫn hiển thị nhưng callback không còn được gọi; cần test hành vi thực, không chỉ kiểm tra giao diện.

### 7.5. Security và identity

Kiểm tra role, permission, data scope, SSO, OAuth scope, token lifetime, service account, certificate, MFA và audit. Thay đổi mặc định bảo mật có thể làm extension bị từ chối truy cập hoặc ngược lại mở rộng quyền ngoài ý muốn. Phải test cả truy cập hợp lệ và bị từ chối.

### 7.6. Reporting và analytics

Kiểm tra semantic model, view, measure, join, currency conversion, time zone, row-level security, export và lịch refresh. Báo cáo có thể chạy thành công nhưng số liệu sai nếu field được thay đổi ý nghĩa hoặc một quan hệ join bị nhân bản.

## 8. Chấm điểm rủi ro nâng cấp cho extension

Một mô hình chấm điểm giúp ưu tiên nguồn lực; không thay thế đánh giá chuyên môn.

### 8.1. Các chiều chấm điểm

Chấm từng chiều từ **1 (thấp) đến 5 (rất cao)**:

| Chiều | 1 – Thấp | 3 – Trung bình | 5 – Rất cao |
| --- | --- | --- | --- |
| Business criticality | Tiện ích ít dùng | Ảnh hưởng một nhóm nghiệp vụ | Chặn giao dịch cốt lõi/tài chính |
| Core coupling | API/extension point ổn định | SDK/framework có phụ thuộc version | Truy cập bảng/class nội bộ hoặc override lõi |
| Upgrade change exposure | Không thấy thay đổi liên quan | Có thay đổi gián tiếp | Thành phần phụ thuộc bị deprecated/removed/breaking |
| Data/security impact | Không xử lý dữ liệu nhạy cảm | Dữ liệu nghiệp vụ hạn chế | Tài chính, quyền đặc quyền, dữ liệu nhạy cảm |
| Recovery difficulty | Tắt/khôi phục dễ | Cần triển khai lại và test | Không thể đảo dữ liệu/giao dịch dễ dàng |
| Testability | Có test tự động và dữ liệu đại diện | Test một phần, phụ thuộc người dùng | Không có test, không tái hiện được |

### 8.2. Cách tính gợi ý

Có thể tính điểm ưu tiên đơn giản:

\[
\text{Risk Priority Score} = \sum_{i=1}^{n} w_i \times s_i
\]

Trong đó s_i là điểm từng chiều từ 1 đến 5; w_i là trọng số đã thống nhất và tổng trọng số bằng 1. Ví dụ, doanh nghiệp có thể đặt trọng số cao hơn cho criticality, data/security và recovery. Không nên tự chọn trọng số sau khi nhìn kết quả để làm một extension trông ít rủi ro hơn.

Một cách đơn giản khác là dùng **Impact × Likelihood**. Nếu dùng cách này, cần định nghĩa rõ thang điểm, bằng chứng và tiêu chí phân loại; không so sánh trực tiếp điểm của hai mô hình khác nhau.

### 8.3. Mức xử lý gợi ý

| Mức ưu tiên | Hành động |
| --- | --- |
| Rất cao | Không nâng production trước khi có đánh giá chuyên môn, test trọng yếu và recovery plan |
| Cao | Bắt buộc regression/rehearsal, owner xác nhận và issue được xử lý hoặc chấp nhận hợp lệ |
| Trung bình | Test theo phạm vi ảnh hưởng, theo dõi post-upgrade và lưu bằng chứng |
| Thấp | Kiểm tra smoke/targeted test, xác nhận không có thay đổi liên quan |

Ngưỡng điểm cần được phê duyệt trong governance dự án. Một extension có điểm tổng thấp nhưng liên quan đến thuế hoặc bảo mật vẫn có thể là gate bắt buộc.

## 9. Chọn phương án: giữ, sửa, thay thế hay ngừng

Đánh giá nâng cấp không kết thúc ở việc liệt kê lỗi. Cần quyết định cách xử lý từng extension.

| Phương án | Khi phù hợp | Điều kiện |
| --- | --- | --- |
| **Keep as-is** | Không có thay đổi liên quan và test xác nhận tương thích | Inventory đầy đủ, test đủ phạm vi và owner chấp nhận |
| **Refactor/repair** | Extension còn cần nhưng phụ thuộc bị thay đổi | Sửa theo API/extension point được hỗ trợ, có regression |
| **Replace with standard** | Phiên bản mới đã có chức năng chuẩn đáp ứng nhu cầu | Fit-gap xác nhận quy trình, quyền và dữ liệu đáp ứng |
| **Replace with supported extension** | Cơ chế cũ rủi ro cao, có extension point/API được hỗ trợ | Thiết kế mới, test và migration có kiểm soát |
| **Retire/remove** | Không còn dùng, trùng chức năng hoặc không còn giá trị | Owner xác nhận, xử lý dữ liệu/lịch sử và phụ thuộc trước khi tắt |
| **Defer** | Chưa thể sửa trong đợt nâng cấp nhưng có phương án tạm hợp lệ | Risk acceptance, owner, hạn, kiểm soát bù và kế hoạch đóng |

### 9.1. Ưu tiên thay tùy biến bằng khả năng chuẩn

Nếu bản nâng cấp đã cung cấp chức năng chuẩn thay thế, cần so sánh:

- Mức đáp ứng yêu cầu và ngoại lệ nghiệp vụ.
- Phân quyền, SoD, audit và phạm vi dữ liệu.
- Hiệu năng, khả năng mở rộng và vận hành.
- Khả năng cấu hình và nâng cấp tương lai.
- Chi phí chuyển đổi, đào tạo, migration và test.

Không loại bỏ extension chỉ vì chức năng chuẩn có tên tương tự. Phải xác minh đầy đủ acceptance criteria và trường hợp biên.

### 9.2. Khi cần giữ extension legacy

Có thể phải giữ tạm thời khi extension hỗ trợ quy trình đặc thù chưa có giải pháp thay thế. Khi đó:

- Ghi rõ lý do và phiên bản tương thích đã được thử.
- Giới hạn phạm vi và quyền.
- Theo dõi lỗi, hiệu năng và security.
- Có owner và thời hạn đánh giá lại.
- Có kế hoạch thay thế hoặc refactor trong roadmap.

“Giữ vì đang chạy” không phải chiến lược nâng cấp dài hạn.

## 10. Đánh giá tương thích với API và SDK

### 10.1. Compatibility checklist

- API còn được hỗ trợ ở phiên bản đích?
- Có endpoint hoặc field nào deprecated/removed?
- Request/response schema có thay đổi bắt buộc không?
- Enum/status mới có làm client cũ xử lý sai không?
- OAuth scope, certificate, token và quyền service identity có đổi không?
- Rate limit, timeout, pagination, batch size hoặc retry policy có thay đổi?
- Có version pinning hoặc SDK mới bắt buộc không?
- Test contract có chạy với đúng phiên bản server và client không?

### 10.2. Ví dụ thay đổi payload

Giả sử WMS hiện gửi:

~~~json
{
  "eventId": "GR-00981",
  "poNumber": "PO-1008",
  "quantityReceived": 60
}
~~~

Phiên bản mới trả về:

~~~json
{
  "eventId": "GR-00981",
  "poNumber": "PO-1008",
  "quantityReceived": 60,
  "quantityAccepted": 56,
  "quantityRejected": 4
}
~~~

Nếu extension vẫn dùng quantityReceived để cho phép ghi hóa đơn, nó có thể chấp nhận **60** chiếc dù chỉ **56** chiếc đạt QC. API vẫn trả thành công, nhưng kết quả nghiệp vụ sai. Cần sửa mapping và acceptance criteria để đối chiếu lượng được chấp nhận, đồng thời xác định cách xử lý lượng bị từ chối.

Các tên field và số liệu trên chỉ là ví dụ độc lập. Contract thật phải lấy từ phiên bản và hệ thống được triển khai.

### 10.3. Contract test và backward compatibility

Nên có test tự động cho:

- Field bắt buộc, tùy chọn, null và default.
- Datatype, precision, enum và status.
- Mã lỗi và phản hồi khi dữ liệu không hợp lệ.
- Timeout, retry, duplicate event và idempotency.
- Pagination, batch, rate limit và concurrency.
- Xác thực, scope và quyền.

Nếu cần chạy song song client cũ và API mới, xác minh rõ khoảng thời gian tương thích, ngày sunset và cơ chế version routing.

## 11. Đánh giá schema và migration dữ liệu

### 11.1. Các thay đổi cần rà soát

- Thêm/xóa/đổi tên field hoặc bảng.
- Thay kiểu dữ liệu, precision, length, nullability và default.
- Thay khóa, quan hệ, index hoặc constraint.
- Đổi enum, trạng thái hoặc ý nghĩa trường.
- Di chuyển dữ liệu sang object/service khác.
- Thay cách mã hóa, phân vùng, audit hoặc retention.
- Backfill dữ liệu lịch sử và xử lý bản ghi lỗi.

### 11.2. Rủi ro của truy cập trực tiếp database

Extension dùng SQL trực tiếp vào bảng lõi có thể phụ thuộc vào chi tiết nội bộ không được cam kết. Một bản nâng cấp có thể:

- Đổi cấu trúc bảng mà không giữ tương thích.
- Chuyển field sang bảng hoặc service khác.
- Thay logic cập nhật qua trigger hoặc transaction.
- Thêm constraint khiến câu lệnh ghi cũ thất bại.
- Thay cơ chế phân quyền hoặc audit.

Ưu tiên chuyển sang API, view hoặc data access layer được nhà cung cấp hỗ trợ. Nếu chưa thể, phải ghi rõ mức rủi ro, giới hạn hỗ trợ, test và kế hoạch loại bỏ. Không dùng script update trực tiếp để bỏ qua validation nghiệp vụ.

### 11.3. Kiểm soát migration

Mỗi migration cần:

1. Script/version và checksum.
2. Điều kiện trước khi chạy và kiểm tra sau khi chạy.
3. Số bản ghi đọc, tạo, cập nhật, bỏ qua và lỗi.
4. Thời gian chạy, lock, dung lượng và ảnh hưởng batch.
5. Khả năng chạy lại an toàn hoặc cơ chế ngăn chạy trùng.
6. Reverse/compensation strategy hoặc lý do chỉ có thể roll-forward.
7. Backup, restore rehearsal và đối soát.
8. Người duyệt và log production.

Một script chạy thành công không có nghĩa dữ liệu đúng. Chủ dữ liệu và kế toán cần xác nhận số lượng, giá trị, quan hệ chứng từ và trạng thái sau chuyển đổi.

## 12. Workflow, UI và security extensions

### 12.1. Workflow

Kiểm tra engine version, trigger, expression, state transition, task đang mở, approval matrix, delegation, escalation, timer, notification và audit. Cần xác định các workflow instance đang chạy có được tiếp tục sau nâng cấp hay phải migrate/đóng trước.

### 12.2. UI extension

Kiểm tra component API, event lifecycle, form validation, field visibility, localization, accessibility, browser support và quyền ở backend. Không chỉ test màn hình hiển thị; phải test hành động và dữ liệu gửi đi.

### 12.3. Security extension

Kiểm tra role, permission, company scope, row/field-level security, SSO, MFA, OAuth scope, service account và audit event. Một thay đổi bảo mật có thể làm quyền bị thu hẹp hoặc mở rộng ngoài dự kiến. Phải test cả truy cập hợp lệ và bị từ chối.

### 12.4. Extension không được vượt quyền lõi

Không để extension tự cấp quyền cao hơn người dùng, bỏ qua workflow phê duyệt hoặc truy cập dữ liệu pháp nhân khác. Nếu extension chạy bằng service identity, phải giới hạn scope và ghi nhận actor nghiệp vụ thực tế khi thao tác được thực hiện thay người dùng.

## 13. Báo cáo, batch và job vận hành

### 13.1. Báo cáo

Đối chiếu:

- Nguồn dữ liệu và semantic model.
- Công thức, join, aggregation, currency conversion và time zone.
- Bộ lọc pháp nhân, kho, cost center và row-level security.
- Lịch refresh, snapshot và export.
- Hiệu năng với khối lượng dữ liệu đại diện.

Một báo cáo có thể không phát sinh lỗi kỹ thuật nhưng cho kết quả sai do join mới nhân đôi dòng hoặc filter mặc định bị thay đổi. Cần so sánh số liệu với nguồn được xác nhận.

### 13.2. Batch/job

Kiểm tra:

- Scheduler/runtime, tài khoản chạy và quyền.
- Lịch, múi giờ, dependency và thứ tự job.
- Input/output format, encoding, delimiter và file naming.
- Retry, checkpoint, idempotency và xử lý partial failure.
- Monitoring, alert, log retention và runbook.

Ví dụ job đối soát chạy sau job nhập kho. Nếu lịch scheduler mới chạy đối soát trước khi dữ liệu nhận hàng hoàn tất, báo cáo sẽ cảnh báo sai hoặc bỏ sót chênh lệch. Cần kiểm tra thứ tự thực thi, không chỉ kiểm tra từng job riêng.

## 14. Kế hoạch kiểm thử tương thích

Không thể chứng minh extension tương thích chỉ bằng việc ứng dụng khởi động thành công. Test cần theo rủi ro và bao phủ hành vi nghiệp vụ, kỹ thuật, dữ liệu, quyền và vận hành.

### 14.1. Các tầng kiểm thử

| Tầng | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Static/code analysis | Phát hiện API nội bộ, dependency lỗi thời, code không tương thích | Scan import, package và deprecated API |
| Unit test | Xác minh logic extension độc lập | Tính lượng được chấp nhận |
| Contract test | Xác minh API/event schema | Field, status, auth và error response |
| Component test | Xác minh extension trên runtime/framework đích | Workflow, UI plugin, report model |
| SIT | Xác minh tương tác ERP và hệ thống ngoài | ERP–WMS, ERP–IdP, ERP–BI |
| Regression test | Xác minh quy trình hiện hữu không bị ảnh hưởng | P2P, O2C, inventory, GL |
| UAT | Chủ nghiệp vụ xác nhận kết quả | Hóa đơn chỉ theo lượng QC chấp nhận |
| Performance/security test | Xác minh tải và kiểm soát truy cập | Batch volume, role, export, API rate |
| Operational rehearsal | Xác minh triển khai, giám sát và khôi phục | Deploy, smoke test, rollback/roll-forward |

### 14.2. Bộ test case mẫu

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| UP-T01 | Extension dùng API không bị thay đổi | Hoạt động đúng trên phiên bản đích |
| UP-T02 | API field bị đổi tên/deprecated | Build hoặc contract test phát hiện và xử lý |
| UP-T03 | Event có thêm trạng thái QC | Mapping phân biệt received/accepted/rejected |
| UP-T04 | Schema field đổi precision | Không mất hoặc làm tròn sai dữ liệu |
| UP-T05 | Workflow engine thay expression behavior | Các nhánh phê duyệt đúng và không bỏ SoD |
| UP-T06 | Role mặc định bị thu hẹp | Service identity có scope cần thiết và không quá quyền |
| UP-T07 | UI component đổi lifecycle | Action và validation vẫn hoạt động |
| UP-T08 | Report model đổi join | Tổng số lượng/giá trị khớp nguồn đối soát |
| UP-T09 | Batch retry sau timeout | Không tạo dữ liệu hoặc giao dịch trùng |
| UP-T10 | Extension không còn được sử dụng | Có thể tắt mà không ảnh hưởng dependency khác |
| UP-T11 | Chạy nhiều pháp nhân | Data scope và báo cáo không rò rỉ chéo |
| UP-T12 | Rollback/roll-forward extension | Khôi phục hoặc sửa tiếp không mất giao dịch |

### 14.3. Bằng chứng test

Mỗi lần chạy cần lưu:

- Extension ID và phiên bản.
- ERP version/build và môi trường.
- Test ID, dữ liệu, vai trò và tiền điều kiện.
- Kết quả mong đợi và kết quả quan sát.
- Log, request/response đã loại bỏ bí mật, event ID và chứng từ.
- Defect ID, người chạy, thời gian và người xác nhận.

Không điền Pass khi mới đọc tài liệu hoặc xem demo. Có thể phân loại bằng chứng như **DOC-ONLY**, **DEMO-ONLY**, **LAB-PASS**, **LAB-FAIL**, **PARTIAL** hoặc **NOT-TESTED** nếu quy trình dự án sử dụng các nhãn này; cần mô tả rõ môi trường và phạm vi.

## 15. Quy trình đánh giá ảnh hưởng theo từng bước

~~~mermaid
flowchart TD
    A["Xác định phiên bản nguồn và đích"] --> B["Thu thập release notes / upgrade guide"]
    B --> C["Lập inventory extension"]
    C --> D["Lập dependency map"]
    D --> E["Đối chiếu API / schema / workflow / UI / security / report"]
    E --> F["Chấm rủi ro và xác định bằng chứng còn thiếu"]
    F --> G{"Phương án cho từng extension"}
    G --> H["Giữ và kiểm thử"]
    G --> I["Refactor / replace"]
    G --> J["Retire / defer có kiểm soát"]
    H --> K["Regression / SIT / UAT / rehearsal"]
    I --> K
    J --> L["Xác nhận dependency đã xử lý"]
    K --> M["Release readiness và sign-off"]
    L --> M
~~~

### Bước 1 – Chốt phạm vi nâng cấp

Ghi phiên bản hiện tại, phiên bản đích, đường nâng cấp, module, nền tảng, môi trường và lịch. Xác định nhà cung cấp có quản lý release hay đội nội bộ thực hiện.

### Bước 2 – Thu thập thay đổi từ nhà cung cấp

Đọc upgrade guide, release notes, deprecation notice, API/SDK changes, schema migration và known issues. Ghi nguồn, phiên bản, ngày và mức tin cậy.

### Bước 3 – Hoàn thiện inventory

Thu thập extension từ repository, cấu hình, API gateway, scheduler, BI, service account, deployment record và xác nhận owner. Xử lý các phần không rõ nguồn gốc trước khi đánh giá.

### Bước 4 – Lập dependency map

Liên kết extension với module, API, schema, event, role, runtime, report và job. Ghi cả phụ thuộc gián tiếp.

### Bước 5 – Phân tích và chấm rủi ro

Đối chiếu từng thay đổi với từng extension; xác định confirmed/potential/no known impact/not assessed; chấm criticality, coupling, data/security và recovery.

### Bước 6 – Chọn phương án

Quyết định giữ, sửa, thay thế, retire hoặc defer. Mỗi quyết định có owner, lý do, chi phí, deadline, điều kiện và risk acceptance nếu cần.

### Bước 7 – Kiểm thử trên phiên bản đích

Build/deploy package lên môi trường tương ứng, chạy test theo rủi ro, xác nhận dữ liệu, quyền và quy trình liên phòng ban. Test đúng phiên bản và cấu hình gần production.

### Bước 8 – Diễn tập nâng cấp và recovery

Chạy rehearsal theo thứ tự production; đo thời gian, kiểm tra backup, migration, extension, queue, đối soát và rollback/roll-forward.

### Bước 9 – Phê duyệt và bàn giao

Owner xác nhận extension trọng yếu; kiến trúc, IT, bảo mật, dữ liệu và nghiệp vụ ký phần trách nhiệm; cập nhật inventory, release note, runbook và roadmap kỹ thuật.

## 16. Ví dụ tổng hợp: nâng cấp ảnh hưởng tích hợp nhận hàng

### 16.1. Bối cảnh giả định

Một doanh nghiệp phân phối nâng cấp ERP từ bản hiện tại lên phiên bản đích. Extension **EXT-WMS-007** nhận sự kiện giao hàng từ WMS. Ở phiên bản cũ, payload có quantityReceived; ở phiên bản đích, contract bổ sung quantityAccepted và quantityRejected. Quy trình AP chỉ cho phép đối chiếu hóa đơn theo lượng được QC chấp nhận.

Dữ kiện minh họa:

- PO đặt **100 chiếc**.
- WMS báo đã nhận **60 chiếc**.
- QC chấp nhận **56 chiếc**, từ chối **4 chiếc**.
- Đơn giá **100.000 VND/chiếc**.
- Extension cũ dùng quantityReceived để cập nhật lượng có thể đối chiếu hóa đơn.

### 16.2. Phân tích ảnh hưởng

| Thành phần | Hiện trạng | Thay đổi/ảnh hưởng | Hành động |
| --- | --- | --- | --- |
| API contract | Có quantityReceived | Có thêm quantityAccepted/rejected | Cập nhật schema và mapping |
| ERP receiving state | Nhận 60 | Phân biệt nhận và QC chấp nhận | Kiểm tra trạng thái nghiệp vụ |
| AP matching | Dựa lượng nhận | Phải dựa lượng chấp nhận theo policy | Cập nhật rule và test |
| Report | Hiển thị lượng nhận | Cần phân biệt 56 đạt và 4 bị từ chối | Sửa model/report |
| Retry | WMS có thể gửi lại khi timeout | Không được ghi nhận trùng | Test event ID/idempotency |

### 16.3. Kết quả tính minh họa

| Đại lượng | Công thức | Kết quả |
| --- | --- | ---: |
| Giá trị lượng nhận vật lý | 60 × 100.000 | 6.000.000 VND |
| Giá trị lượng được QC chấp nhận | 56 × 100.000 | 5.600.000 VND |
| Giá trị lượng bị từ chối | 4 × 100.000 | 400.000 VND |
| Lượng còn chưa giao so với PO | 100 − 60 | 40 chiếc |

Nếu extension tiếp tục dùng quantityReceived, nó có thể cho phép đối chiếu hóa đơn 6.000.000 VND thay vì 5.600.000 VND theo giả định dung sai bằng 0 và chỉ lượng đạt QC được đối chiếu. Lỗi này có thể không xuất hiện trong smoke test API; phải có test đầu cuối với dữ liệu nhận và QC.

### 16.4. Kế hoạch khắc phục và bằng chứng

1. Sửa mapping để tách received, accepted và rejected.
2. Kiểm tra quy tắc AP, trạng thái GR và report.
3. Test 60 nhận/56 đạt/4 từ chối; hóa đơn 56 được xử lý theo policy, hóa đơn 60 bị giữ.
4. Test gửi lại cùng event ID để xác nhận không tạo GR thứ hai.
5. Đối soát PO, GR, QC, AP và báo cáo.
6. Chạy regression cho các luồng nhận đủ, nhận thiếu, giao bù, trả nhà cung cấp và hủy phần còn mở.
7. Owner kho và kế toán xác nhận kết quả; Integration Lead lưu contract test và log.

Các con số và field trong ví dụ chỉ phục vụ học tập; quy tắc thực tế phải theo contract phiên bản đích và chính sách nghiệp vụ được duyệt.

## 17. Lập kế hoạch nâng cấp và cửa sổ triển khai

### 17.1. Các giai đoạn

| Giai đoạn | Hoạt động | Đầu ra |
| --- | --- | --- |
| Discover | Xác định phiên bản, inventory, owner và phạm vi | Upgrade scope và extension inventory |
| Assess | Đối chiếu release notes, dependency, rủi ro | Impact assessment và decision log |
| Remediate | Sửa, thay thế hoặc loại bỏ extension | Package/commit/config version |
| Validate | Test kỹ thuật, nghiệp vụ, dữ liệu và bảo mật | Test evidence và sign-off |
| Rehearse | Diễn tập nâng cấp và recovery | Runbook đã kiểm chứng, thời gian và issue |
| Approve | Go/No-Go theo tiêu chí | Release approval |
| Deploy | Nâng cấp production theo thứ tự | Deployment record |
| Stabilize | Smoke test, reconciliation, monitoring | Hypercare report và BAU handover |

### 17.2. Thứ tự xử lý phụ thuộc

Ví dụ một release có:

1. Nâng API gateway và xác thực.
2. Nâng ERP core và schema.
3. Triển khai extension package tương thích.
4. Cập nhật WMS contract/mapping.
5. Chạy migration và đối soát.
6. Kích hoạt workflow/report.
7. Smoke test và mở giao dịch.

Thứ tự thực tế phụ thuộc kiến trúc và upgrade guide. Không tự ý thay thứ tự nếu nhà cung cấp yêu cầu bước migration hoặc compatibility window cụ thể.

### 17.3. Cửa sổ và freeze

Xác định:

- Thời điểm dừng nhập liệu và batch.
- Các giao dịch đang mở, hàng đang vận chuyển, hóa đơn và thanh toán đang xử lý.
- Queue cần drain, pause hoặc bảo toàn.
- Mốc backup và xác nhận restore point.
- Thời lượng nâng cấp, validation và buffer.
- Người trực, đầu mối vendor, business owner và incident commander.
- Điều kiện abort, rollback/roll-forward và thời hạn quyết định.

## 18. Rollback, roll-forward và khôi phục extension

### 18.1. Phân loại khả năng khôi phục

| Thành phần | Cách xử lý | Điểm cần thận trọng |
| --- | --- | --- |
| Extension package | Redeploy phiên bản trước nếu tương thích | Bản cũ có thể không chạy trên core/schema mới |
| Workflow/config | Restore config version hoặc áp dụng sửa tiếp | Instance đang chạy có thể đã chuyển trạng thái |
| API integration | Route về adapter/version cũ hoặc roll-forward | Event đã gửi/nhận có thể lệch hai đầu |
| Database/schema | Reverse migration đã thử hoặc forward fix | Không giả định script ngược khôi phục dữ liệu đã mất |
| Report model | Khôi phục version hoặc sửa measure/query | Dữ liệu snapshot và quyền có thể đã thay đổi |
| Security policy | Khôi phục policy được phê duyệt và kiểm tra quyền | Không mở rộng quyền chỉ để làm extension chạy lại |

### 18.2. Khi nào chọn roll-forward?

Ưu tiên đánh giá roll-forward khi:

- Schema mới không tương thích với extension cũ.
- Đã phát sinh giao dịch hợp lệ trên phiên bản mới.
- Rollback sẽ làm mất dữ liệu hoặc tạo chênh lệch với WMS/ngân hàng.
- Có thể sửa mapping/logic trong một hotfix được kiểm thử và triển khai an toàn.

### 18.3. Nội dung recovery plan

Ghi rõ trigger, người quyết định, phạm vi extension, phiên bản trước/sau, dữ liệu và queue, bước thực hiện, thời gian, tiêu chí xác minh, đối soát và truyền thông. Nếu không thể rollback một thành phần, phải nêu rõ phương án tiếp tục an toàn và kiểm soát bù.

## 19. Quản trị technical debt và vòng đời extension

### 19.1. Technical debt liên quan nâng cấp

Technical debt xuất hiện khi extension được xây nhanh nhưng thiếu tài liệu, test, owner, versioning hoặc dùng điểm tích hợp không được hỗ trợ. Chi phí thường tích lũy qua:

- Mỗi lần nâng cấp phải phân tích lại thủ công.
- Không thể xác định ai hiểu và bảo trì mã.
- Phải sửa nhiều extension vì dùng chung một API nội bộ.
- Không có test tự động nên phải kiểm thử hồi quy thủ công.
- Không có đường khôi phục hoặc dữ liệu test đại diện.
- Tùy biến trùng với chức năng chuẩn mới được nhà cung cấp bổ sung.

### 19.2. Chiến lược giảm nợ kỹ thuật

1. Thay truy cập bảng nội bộ bằng API/extension point được hỗ trợ.
2. Tách logic nghiệp vụ khỏi adapter giao tiếp với ERP.
3. Dùng API versioning và contract test.
4. Tự động hóa unit, integration và regression test.
5. Chuẩn hóa logging, correlation ID và monitoring.
6. Quản lý dependency/library và runtime có version pinning.
7. Có owner, repository, tài liệu, release process và runbook.
8. Định kỳ rà soát extension trùng, không dùng hoặc có chức năng chuẩn thay thế.

### 19.3. Quyết định retire

Trước khi tắt extension:

- Owner xác nhận không còn nhu cầu hoặc đã có giải pháp thay thế.
- Kiểm tra consumer, job, API, report và người dùng còn phụ thuộc.
- Xử lý dữ liệu, lịch sử, audit và retention.
- Thu hồi service account, secret, endpoint và quyền.
- Thử tắt trên môi trường không production và quan sát.
- Có ngày retire, thông báo và bằng chứng đóng.

Không xóa mã hoặc credential trước khi xác định tất cả consumer đã dừng.

## 20. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Business/Process Owner | Xác nhận mục đích, mức trọng yếu, acceptance criteria và quyết định giữ/thay/loại |
| Extension Owner | Quản lý inventory, tài liệu, phiên bản, backlog và hỗ trợ nghiệp vụ |
| Solution Architect | Đánh giá dependency, kiến trúc đích và phương án thay thế |
| ERP Functional Lead | Phân tích thay đổi module, cấu hình, workflow và quy trình |
| Development/Integration Lead | Phân tích code/API/schema/runtime và sửa extension |
| Data Owner/Data Lead | Xác nhận migration, mapping, chất lượng và đối soát |
| Security Owner | Đánh giá role, scope, identity, secret và audit |
| Test Manager/QA | Lập chiến lược test, regression, evidence và defect tracking |
| Release Manager/PMO | Quản lý lịch, risk, change, gate, cutover và truyền thông |
| Vendor/Implementation Partner | Cung cấp tài liệu phiên bản, xác nhận phạm vi hỗ trợ và hỗ trợ xử lý |
| Operations/Service Desk | Tiếp nhận runbook, monitoring, incident và BAU |

Mỗi extension cần một owner nghiệp vụ và một owner kỹ thuật. Đối tác không mặc nhiên sở hữu quyết định chấp nhận rủi ro nghiệp vụ; doanh nghiệp vẫn phải xác nhận quy trình và dữ liệu.

## 21. Hồ sơ và mẫu biểu cần duy trì

### 21.1. Extension Impact Register

| Trường | Giá trị |
| --- | --- |
| Extension ID/name | Mã và tên |
| ERP source/target version | Phiên bản hiện tại và đích |
| Type/criticality | Loại và mức trọng yếu |
| Dependency changed | API/schema/workflow/role/runtime/report |
| Evidence source | Release note, API doc, code scan, vendor case |
| Impact status | Confirmed/Potential/No known impact/Not assessed |
| Risk score | Điểm và cơ sở chấm |
| Decision | Keep/Refactor/Replace/Retire/Defer |
| Remediation owner/due date | Người xử lý và hạn |
| Test IDs/results | Ca kiểm thử và kết quả |
| Recovery plan | Rollback/roll-forward/compensation |
| Sign-off | Owner, ngày và bằng chứng |

### 21.2. Mẫu quyết định cho từng extension

| Câu hỏi | Kết luận cần ghi |
| --- | --- |
| Extension còn được sử dụng không? | Active/Unused/Unknown |
| Có nằm trong phạm vi hỗ trợ không? | Supported/Unsupported/Unconfirmed |
| Dependency nào thay đổi? | ID/API/schema/role/runtime cụ thể |
| Mức ảnh hưởng? | Business/data/security/operations |
| Phương án? | Keep/Repair/Replace/Retire/Defer |
| Điều kiện trước release? | Test, owner approval, migration, recovery |
| Bằng chứng? | Link tài liệu, code scan, test run, log |

### 21.3. Mẫu báo cáo readiness

Tóm tắt theo:

- Tổng extension trong inventory và số chưa có owner.
- Số confirmed/potential/no known impact/not assessed.
- Số extension rủi ro rất cao/cao/trung bình/thấp.
- Số đã sửa, thay thế, retire và còn defer.
- Test pass/fail/blocked/not run theo mức trọng yếu.
- Issue còn mở, người chịu trách nhiệm và hạn.
- Rủi ro dữ liệu, quyền, tích hợp và recovery.
- Quyết định Go/No-Go và ngoại lệ được phê duyệt.

## 22. Điều kiện Go/No-Go liên quan extension

Không phải mọi extension đều phải được thay đổi trước nâng cấp. Tuy nhiên, các extension trọng yếu phải có bằng chứng tương thích hoặc phương án được chấp nhận.

| Nhóm điều kiện | Go khi | No-Go hoặc cần chuyển cấp khi |
| --- | --- | --- |
| Inventory | Extension trọng yếu có owner, version và dependency | Không biết thành phần nào đang chạy production |
| Compatibility | Có đánh giá theo phiên bản đích và bằng chứng | Có breaking change chưa được xử lý |
| Data/security | Không có lỗi quyền hoặc sai lệch dữ liệu trọng yếu | Rò rỉ dữ liệu, sai quyền hoặc sai số tài chính |
| Testing | Test trọng yếu đạt và defect được xử lý/duyệt | Chưa chạy test bắt buộc hoặc lỗi nghiêm trọng còn mở |
| Recovery | Có phương án khôi phục/tiếp tục đã diễn tập phù hợp | Không biết bảo toàn giao dịch hoặc không có owner quyết định |
| Operations | Runbook, monitoring và BAU sẵn sàng | Không có người hỗ trợ hoặc không thể giám sát |

Go có điều kiện chỉ được dùng nếu rủi ro còn lại không vi phạm gate bắt buộc, có owner, hạn, biện pháp bù và người có thẩm quyền chấp nhận. Không dùng tỷ lệ extension “đã kiểm tra” tổng để che một extension thanh toán, kế toán hoặc bảo mật chưa được xác minh.

## 23. Bài tập thực hành

### 23.1. Đề bài

Một doanh nghiệp chuẩn bị nâng ERP lên phiên bản mới. Inventory có ba extension:

- **EXT-01 – API WMS:** dùng API receiving để ghi phiếu nhận; release note thông báo API thêm trạng thái QC accepted/rejected.
- **EXT-02 – AP Report:** truy vấn view dữ liệu công nợ; release note thông báo view được thay bằng semantic model mới.
- **EXT-03 – Approval Workflow:** dùng workflow builder được nhà cung cấp hỗ trợ; release note thông báo engine thay đổi cách tính timer theo business calendar.

Thông tin thêm:

- EXT-01 là luồng trọng yếu; có thể ảnh hưởng tồn kho và công nợ.
- EXT-02 được Finance dùng mỗi ngày để theo dõi tuổi nợ.
- EXT-03 có các task phê duyệt đang mở trong production.
- Đội dự án chỉ có hai tuần để đánh giá và test trên sandbox phiên bản đích.

Yêu cầu:

1. Xác định dependency cần kiểm tra cho từng extension.
2. Chọn mức ảnh hưởng ban đầu và bằng chứng còn thiếu.
3. Đề xuất phương án giữ/sửa/thay thế/retire cho từng phần.
4. Lập test case tối thiểu cho API, report và workflow.
5. Xác định dữ liệu và trạng thái cần bảo toàn với task workflow đang mở.
6. Đề xuất thứ tự ưu tiên trong hai tuần và tiêu chí Go/No-Go.

### 23.2. Gợi ý tự đối chiếu

- **EXT-01:** cần kiểm tra payload, mapping, trạng thái QC, idempotency, API scope và đối soát PO–GR–QC–AP. Mức rủi ro cao/rất cao vì tác động kho và tài chính; ưu tiên test đầu tiên.
- **EXT-02:** cần kiểm tra semantic model, join, measure, currency, row-level security và số liệu so với báo cáo hiện tại. Có thể giữ hoặc refactor tùy mức hỗ trợ; phải có Finance Owner xác nhận.
- **EXT-03:** cần kiểm tra business calendar, time zone, timer, SLA pause, task đang chờ và policy version. Phải có phương án migrate/continue/complete task mở, không chỉ test workflow mới.
- Ưu tiên: inventory/dependency trong ngày đầu; kiểm tra API/schema/security; sửa và test luồng WMS; test report; diễn tập workflow đang mở; tổng hợp sign-off.
- No-Go nếu luồng WMS có nguy cơ ghi nhận sai, report tài chính trọng yếu sai, task phê duyệt mất trạng thái hoặc chưa có recovery plan được kiểm chứng.

## 24. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ đọc release notes mà không có inventory | Bỏ sót extension tự xây hoặc do vendor tạo | Đối chiếu repository, API gateway, scheduler, role và xác nhận owner |
| Chỉ kiểm tra compile/build | Extension có thể chạy nhưng cho kết quả nghiệp vụ sai | Test đầu cuối với dữ liệu đại diện |
| Coi API trả 200 là thành công nghiệp vụ | Dữ liệu có thể sai trạng thái hoặc sai số lượng | Đối soát chứng từ và giá trị |
| Bỏ qua phụ thuộc gián tiếp | Lỗi xuất hiện ở report, batch hoặc quyền | Lập dependency map nhiều lớp |
| Chỉnh trực tiếp bảng lõi để thích nghi schema | Mất hỗ trợ, phá transaction/audit | Chuyển sang API/extension point được hỗ trợ |
| Test bằng super-admin | Không phát hiện lỗi role/scope | Dùng tài khoản và quyền thực tế |
| Không xử lý task workflow đang mở | Task treo hoặc đổi thẩm quyền giữa chừng | Migrate/revalidate và đối soát instance |
| Không thử restore/recovery | Không biết giữ dữ liệu sau nâng cấp thất bại | Rehearsal trên môi trường đại diện |
| Giữ extension không còn owner | Không ai chịu trách nhiệm khi lỗi | Gán owner hoặc retire có kiểm soát |
| Chỉ dựa vào xác nhận miệng của vendor | Không có căn cứ audit | Lưu phiên bản, phạm vi và văn bản xác nhận |
| Dời kiểm thử sang sau Go-live | Rủi ro production và chi phí khắc phục cao | Đặt gate theo criticality và bằng chứng |

## 25. Checklist đánh giá ảnh hưởng nâng cấp

- [ ] Đã xác định phiên bản nguồn, phiên bản đích, đường nâng cấp và module bị ảnh hưởng.
- [ ] Đã thu thập release notes, upgrade guide, API/SDK changes, schema và known issues.
- [ ] Inventory bao gồm config, workflow, API, UI, report, code, DB, batch và security extension.
- [ ] Mỗi extension có owner nghiệp vụ, owner kỹ thuật, version, nguồn và mức trọng yếu.
- [ ] Dependency map bao gồm cả API, schema, event, role, runtime, report và scheduler.
- [ ] Đã xác định deprecated/removed/breaking change và mức bằng chứng.
- [ ] Đã đánh giá data, security, business process, performance và recovery.
- [ ] Có quyết định keep/refactor/replace/retire/defer cho từng extension.
- [ ] Extension truy cập bảng lõi hoặc API nội bộ có kế hoạch giảm rủi ro.
- [ ] Có contract test, regression, SIT/UAT và test bằng role thực tế.
- [ ] Có kế hoạch xử lý task workflow, queue, batch và giao dịch đang mở.
- [ ] Migration có version, pre/post-condition, log, idempotency và đối soát.
- [ ] Recovery/rollback/roll-forward đã được đánh giá và diễn tập theo rủi ro.
- [ ] Defect còn mở có owner, hạn và quyết định chấp nhận hợp lệ.
- [ ] Release readiness có sign-off của nghiệp vụ, dữ liệu, bảo mật, IT và vận hành.
- [ ] Inventory, dependency, test evidence, runbook và technical debt backlog được cập nhật sau nâng cấp.

**Nguyên tắc cần nhớ:** nâng cấp ERP an toàn đòi hỏi biết chính xác **phần mở rộng nào đang tồn tại, nó phụ thuộc vào thành phần nào, phiên bản mới thay đổi điều gì và bằng chứng nào chứng minh extension vẫn hoạt động đúng**. Đừng dừng ở việc package chạy được; phải xác nhận dữ liệu, quyền, quy trình, tích hợp và khả năng khôi phục. Những extension phụ thuộc sâu vào lõi cần được ưu tiên giảm rủi ro, còn phần không còn giá trị nên được retire có kiểm soát để giảm chi phí cho các lần nâng cấp tiếp theo.
