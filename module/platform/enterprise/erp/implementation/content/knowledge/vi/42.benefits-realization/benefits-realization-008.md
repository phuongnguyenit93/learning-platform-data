# Rà soát phần tùy chỉnh trước mỗi đợt nâng cấp

## 1. Vì sao phải rà soát tùy chỉnh trước khi nâng cấp ERP?

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp thường bổ sung cấu hình, báo cáo, workflow, interface, extension hoặc mã tùy chỉnh để đáp ứng yêu cầu trong quá trình triển khai. Những phần này có thể tạo ra giá trị quan trọng: hỗ trợ quy trình đặc thù, kết nối hệ thống nhà máy, đáp ứng yêu cầu báo cáo hoặc tự động hóa công việc. Tuy nhiên, sau nhiều năm vận hành, một số tùy chỉnh có thể không còn được sử dụng, trùng với chức năng chuẩn mới, phụ thuộc vào công nghệ cũ hoặc làm tăng rủi ro khi nâng cấp.

Mỗi đợt nâng cấp ERP có thể thay đổi nền tảng, mô hình dữ liệu, API, giao diện, workflow, cơ chế bảo mật, hiệu năng và hành vi chức năng. Nếu doanh nghiệp chỉ kiểm tra phần mềm chuẩn mà bỏ qua danh mục tùy chỉnh, một extension có thể ngừng hoạt động, một báo cáo có thể sai số liệu hoặc một interface có thể tạo giao dịch trùng sau nâng cấp. Ngược lại, giữ lại mọi tùy chỉnh mà không xem xét giá trị khiến chi phí kiểm thử, bảo trì và nâng cấp ngày càng cao.

**Rà soát phần tùy chỉnh trước mỗi đợt nâng cấp** là quy trình kiểm kê, xác minh mục đích và giá trị sử dụng, đánh giá mức độ tương thích với phiên bản đích, phân tích tác động tới quy trình và hệ thống liên quan, rồi quyết định giữ nguyên, sửa, thay bằng chức năng chuẩn hoặc loại bỏ. Kết quả rà soát phải được đưa vào phạm vi nâng cấp, kế hoạch kiểm thử, ngân sách, quyết định go/no-go và hồ sơ bàn giao.

Mục tiêu của bài học:

1. Xây dựng danh mục tùy chỉnh đầy đủ và có owner.
2. Phân biệt cấu hình, extension, custom code, integration, report và dữ liệu tùy chỉnh.
3. Đánh giá giá trị nghiệp vụ, mức sử dụng, rủi ro và chi phí vòng đời.
4. Xác định tác động của phiên bản nâng cấp tới từng tùy chỉnh.
5. Quyết định retain, remediate, replace hoặc retire dựa trên bằng chứng.
6. Lập chiến lược kiểm thử chức năng, tích hợp, bảo mật, hiệu năng và hồi quy.
7. Quản lý thay đổi, release, rollback và xác minh sau nâng cấp.
8. Đo lường mức giảm tùy chỉnh không cần thiết và bảo toàn lợi ích ERP.

## 2. Phạm vi và thuật ngữ

### 2.1. Tùy chỉnh là gì?

Trong bài học này, **tùy chỉnh (customization)** là mọi thay đổi hoặc thành phần được xây dựng/bổ sung ngoài hành vi chuẩn của nền tảng ERP để đáp ứng nhu cầu cụ thể của doanh nghiệp. Phạm vi có thể gồm:

- Custom code, user exit, enhancement, plug-in hoặc extension.
- Workflow, rule hoặc logic phê duyệt riêng.
- Form, layout, màn hình và trường dữ liệu bổ sung.
- Báo cáo, dashboard, extract hoặc logic tính toán riêng.
- Interface, API adapter, middleware mapping và message transformation.
- Script, job, batch, automation hoặc scheduled task.
- Data model, custom table, field hoặc object mở rộng.
- Quy tắc tích hợp với WMS, MES, CRM, ngân hàng, e-invoice hoặc nền tảng dữ liệu.
- Cấu hình đặc thù làm thay đổi đáng kể hành vi chuẩn.

Không phải mọi cấu hình đều là custom code. Tuy nhiên, cấu hình đặc thù vẫn cần được rà soát nếu có thể ảnh hưởng tương thích, kiểm thử hoặc quy trình sau nâng cấp.

### 2.2. Phân biệt các loại thành phần

| Loại | Mô tả | Ví dụ |
|---|---|---|
| Standard capability | Chức năng có sẵn của sản phẩm. | Luồng mua hàng chuẩn, sổ cái, quản lý tồn kho. |
| Configuration | Thiết lập chức năng chuẩn theo tổ chức/chính sách. | Approval threshold, posting rule, number range. |
| Extension | Thành phần mở rộng qua cơ chế được nền tảng hỗ trợ. | Extension point, event handler, side-by-side app. |
| Custom code | Mã do doanh nghiệp/đối tác phát triển ngoài phần chuẩn. | Logic tính phụ phí riêng, script xử lý file. |
| Integration | Thành phần trao đổi dữ liệu với hệ thống khác. | API, IDoc/message mapping, bank interface. |
| Report/analytics | Logic truy vấn, tổng hợp hoặc trình bày riêng. | Dashboard sản lượng, báo cáo công nợ theo mẫu riêng. |
| Workflow/automation | Luồng phê duyệt hoặc tự động hóa đặc thù. | Approval chain riêng, bot tạo chứng từ. |
| Data extension | Trường, bảng hoặc cấu trúc dữ liệu bổ sung. | Custom attribute, bảng tham chiếu riêng. |

Phân loại phải theo kiến trúc thực tế. Một báo cáo có thể chứa custom code, query, data model và interface; cần ghi nhận các thành phần phụ thuộc thay vì chỉ đặt một nhãn chung.

### 2.3. Phạm vi rà soát

Rà soát cần bao phủ:

- Production và các môi trường phát triển/kiểm thử có thành phần sẽ chuyển.
- Tất cả pháp nhân, nhà máy, kho và đơn vị sử dụng.
- Tùy chỉnh do nội bộ, vendor hoặc đối tác triển khai tạo ra.
- Thành phần đang chạy, đã tắt nhưng còn trong package và thành phần được gọi gián tiếp.
- API, job, script và report chạy theo lịch.
- Tài liệu, hợp đồng, license và phụ thuộc hỗ trợ.
- Tùy chỉnh chưa được ghi trong repository hoặc danh mục chính thức.

Không kết luận một thành phần đã hết sử dụng chỉ vì không có log gần đây. Cần xác nhận với business owner và kiểm tra chu kỳ nghiệp vụ có tính mùa vụ hoặc cuối kỳ.

## 3. Nguyên tắc rà soát theo giá trị

### 3.1. Bắt đầu từ nhu cầu nghiệp vụ

Mỗi tùy chỉnh cần trả lời:

1. Vấn đề nghiệp vụ ban đầu là gì?
2. Quy trình hoặc yêu cầu nào đang sử dụng nó?
3. Ai là owner chịu trách nhiệm?
4. Ai sử dụng và tần suất bao nhiêu?
5. Kết quả hoặc lợi ích nào được tạo ra?
6. Có chức năng chuẩn hoặc khả năng nền tảng mới thay thế không?
7. Nếu bỏ tùy chỉnh, quy trình nào bị ảnh hưởng?
8. Có yêu cầu pháp lý, kiểm soát hoặc hợp đồng bắt buộc không?

Không giữ tùy chỉnh chỉ vì đã đầu tư nhiều tiền trong quá khứ. Chi phí đã phát sinh không tự chứng minh giá trị tương lai.

### 3.2. Bảo toàn lợi ích ERP

Đánh giá tùy chỉnh theo các lợi ích đã cam kết hoặc đang đo lường:

- Giảm thời gian xử lý và thao tác thủ công.
- Tăng độ chính xác dữ liệu và giảm lỗi giao dịch.
- Cải thiện kiểm soát, auditability và tuân thủ.
- Tăng khả năng nhìn thấy dữ liệu và ra quyết định.
- Hỗ trợ tích hợp, truy xuất nguồn gốc và vận hành liên phòng ban.
- Tăng năng suất sản xuất, kho, mua hàng, bán hàng và tài chính.

Một tùy chỉnh có thể ít được gọi trực tiếp nhưng vẫn quan trọng vì nó cung cấp dữ liệu cho báo cáo hoặc interface downstream. Đánh giá phải theo toàn bộ chuỗi giá trị.

### 3.3. Fit-to-standard và clean core

Khi chức năng chuẩn đã đáp ứng yêu cầu, ưu tiên đánh giá khả năng dùng chức năng chuẩn thay cho custom code mới. Với nhu cầu đặc thù, ưu tiên cơ chế extension/API được nền tảng hỗ trợ và có thể kiểm soát vòng đời.

Fit-to-standard không có nghĩa loại bỏ mọi khác biệt hợp lệ. Yêu cầu pháp lý, kiểm soát, vận hành nhà máy hoặc lợi thế cạnh tranh có thể cần giải pháp riêng. Quyết định phải dựa trên giá trị, rủi ro, chi phí và khả năng hỗ trợ dài hạn.

Clean core hướng tới giảm phụ thuộc vào sửa đổi sâu bên trong lõi ERP, giữ khả năng nâng cấp và tận dụng chức năng chuẩn. Cần xác định nguyên tắc kỹ thuật cụ thể theo sản phẩm và kiến trúc doanh nghiệp, không dùng thuật ngữ này như lý do chung để từ chối mọi yêu cầu.

### 3.4. Không thay đổi khi chưa hiểu tác động

Không xóa, tắt hoặc thay thế tùy chỉnh chỉ dựa trên số lượt sử dụng thấp hoặc cảnh báo tương thích. Trước khi quyết định, phải xác định dependency, dữ liệu lịch sử, người dùng, kiểm soát, báo cáo và quy trình liên quan.

## 4. Xây dựng danh mục tùy chỉnh

### 4.1. Nguồn kiểm kê

Thu thập thông tin từ:

- Repository/source control và package triển khai.
- Danh mục extension, API, integration và middleware.
- Configuration transport/change log.
- Job scheduler, batch catalog và automation platform.
- Report catalog, semantic layer và dashboard inventory.
- Workflow/rule engine.
- Monitoring, application log và usage analytics.
- Ticket/problem/change record.
- Hợp đồng vendor, tài liệu thiết kế và biên bản nghiệm thu.
- Phỏng vấn process owner, key user và system owner.

Đối chiếu nhiều nguồn để phát hiện thành phần không có owner hoặc không được quản lý trong repository chính thức.

### 4.2. Trường dữ liệu danh mục

| Trường | Nội dung |
|---|---|
| Customization ID | Mã duy nhất |
| Name/description | Tên và mô tả chức năng |
| Type | Config, extension, code, integration, report, workflow, data |
| Business process | P2P, O2C, R2R, Inventory, Production... |
| Business owner | Người chịu trách nhiệm giá trị/nghiệp vụ |
| Technical owner | Người chịu trách nhiệm kỹ thuật |
| Vendor/developer | Đơn vị phát triển/bảo trì |
| First release | Phiên bản đưa vào sử dụng |
| Current version | Phiên bản hiện tại |
| Usage/frequency | Mức sử dụng và chu kỳ |
| Users/sites | Nhóm người dùng, pháp nhân, địa điểm |
| Business value | Lợi ích và KPI liên quan |
| Dependencies | API, table, job, report, workflow, hệ thống khác |
| Data classification | Mức nhạy cảm và kiểm soát dữ liệu |
| Criticality | Mức trọng yếu của quy trình |
| License/support | License, hợp đồng và điều kiện hỗ trợ |
| Documentation | Design, test, runbook, source location |
| Upgrade status | Compatible, review required, incompatible, unknown |
| Disposition | Retain, remediate, replace, retire, investigate |

### 4.3. Độ đầy đủ của danh mục

Danh mục chỉ được coi là đủ tin cậy khi:

- Có nguồn kiểm kê và thời điểm trích xuất.
- Các thành phần production đã được đối chiếu với package/repository.
- Các interface/job có owner và lịch chạy.
- Các report có người dùng và nguồn dữ liệu.
- Thành phần do vendor tạo đã có tài liệu và quyền truy cập phù hợp.
- Thành phần không rõ owner được đưa vào danh sách điều tra.
- Các tùy chỉnh đã tắt nhưng còn dependency được nhận diện.

### 4.4. Gắn nhãn trọng yếu

Có thể phân nhóm:

- **Critical:** ảnh hưởng tài chính, an toàn, tuân thủ hoặc quy trình thiết yếu.
- **High:** ảnh hưởng lớn tới một quy trình hoặc nhiều đơn vị.
- **Medium:** hỗ trợ một nhóm công việc có workaround được kiểm soát.
- **Low:** tiện ích hoặc báo cáo ít trọng yếu, có thể lên lịch thay thế.

Mức trọng yếu phải được process/control owner xác nhận, không chỉ do developer đánh giá.

## 5. Đánh giá giá trị và mức sử dụng

### 5.1. Đo mức sử dụng

Thu thập:

- Số lượt gọi/thực thi trong khoảng thời gian đại diện.
- Số người dùng và nhóm tổ chức.
- Tần suất theo ngày, tháng, quý hoặc kỳ đóng sổ.
- Số giao dịch được xử lý.
- Lỗi, timeout, retry và thời gian xử lý.
- Mức sử dụng gián tiếp qua report/interface.

Sử dụng log và telemetry theo chính sách dữ liệu. Không coi việc không thấy event trong một tuần là bằng chứng thành phần không còn cần thiết nếu nó chỉ chạy cuối tháng hoặc theo mùa.

### 5.2. Đo giá trị nghiệp vụ

| Chiều giá trị | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| Productivity | Có giảm thao tác/thời gian không? | Time study, transaction cycle time |
| Accuracy | Có giảm lỗi và chỉnh sửa không? | Error rate, reversal count |
| Control/compliance | Có hỗ trợ kiểm soát bắt buộc không? | Audit result, approval trace |
| Customer/service | Có cải thiện giao hàng hoặc phản hồi không? | On-time delivery, order cycle |
| Decision support | Có cải thiện báo cáo và khả năng ra quyết định không? | Report usage, reconciliation |
| Integration | Có duy trì luồng dữ liệu thiết yếu không? | Message success, interface SLA |
| Strategic differentiation | Có hỗ trợ năng lực riêng của doanh nghiệp không? | Business case, process owner evidence |

### 5.3. Chi phí vòng đời

Tính cả:

- Chi phí phát triển và bảo trì.
- Chi phí license hoặc vendor support.
- Công sức kiểm thử mỗi lần nâng cấp.
- Chi phí xử lý incident và regression.
- Rủi ro downtime hoặc sai dữ liệu.
- Chi phí đào tạo và tài liệu.
- Chi phí thay thế hoặc chuyển về chức năng chuẩn.

Một tùy chỉnh tạo giá trị nhưng tốn chi phí bảo trì cao có thể cần tái cấu trúc thay vì loại bỏ. Một tùy chỉnh ít dùng nhưng là kiểm soát pháp lý bắt buộc vẫn có thể phải giữ.

### 5.4. Ma trận giá trị và rủi ro

| Giá trị nghiệp vụ | Rủi ro nâng cấp thấp | Rủi ro nâng cấp cao |
|---|---|---|
| Cao | Retain, xác minh tương thích và kiểm thử. | Remediate/modernize, ưu tiên nguồn lực và test sâu. |
| Thấp | Xem xét replace bằng standard hoặc retire sau xác nhận. | Ưu tiên retire/replace nếu dependency cho phép; nếu chưa, lập kế hoạch giảm rủi ro. |

Ma trận chỉ hỗ trợ quyết định. Các yêu cầu pháp lý, bảo mật hoặc kiểm soát có thể làm thay đổi lựa chọn.

## 6. Đánh giá tương thích với phiên bản nâng cấp

### 6.1. Xác định thay đổi của phiên bản đích

Rà soát release notes, upgrade guide, deprecation notice, API compatibility, data model changes, security changes và thay đổi chức năng của nhà cung cấp. Xác định:

- API/function bị loại bỏ hoặc đổi hành vi.
- Table/field hoặc data type thay đổi.
- Event, message schema hoặc authentication thay đổi.
- Extension point hoặc framework không còn hỗ trợ.
- Workflow, role hoặc authorization concept thay đổi.
- Report engine, query semantics hoặc performance thay đổi.
- Runtime, language, library hoặc platform version thay đổi.
- Chức năng chuẩn mới có thể thay thế tùy chỉnh.

### 6.2. Phân loại tương thích

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Compatible | Có bằng chứng thành phần hoạt động trên phiên bản đích. | Đưa vào regression scope theo rủi ro. |
| Compatible with conditions | Hoạt động nếu đáp ứng điều kiện/cấu hình nhất định. | Ghi điều kiện và test xác minh. |
| Review required | Chưa đủ bằng chứng hoặc phụ thuộc chưa rõ. | Điều tra trước khi chốt upgrade scope. |
| Incompatible | Thành phần không hoạt động hoặc không được hỗ trợ. | Remediate, replace hoặc retire. |
| Deprecated | Vẫn hoạt động nhưng nền tảng cảnh báo sẽ bị loại bỏ. | Lập lộ trình thay thế. |
| Unknown | Không có tài liệu hoặc owner xác nhận. | Không coi là an toàn; đưa vào risk register. |

### 6.3. Static và dynamic assessment

**Static assessment** kiểm tra source, API usage, dependency, configuration, schema, package và cảnh báo của nhà cung cấp.

**Dynamic assessment** kiểm tra hành vi khi chạy trên sandbox/upgrade test environment: gọi chức năng, trao đổi message, chạy batch, kiểm tra dữ liệu và quan sát performance.

Hai phương pháp bổ trợ nhau. Không kết luận tương thích chỉ từ việc code compile thành công; cũng không kết luận không tương thích chỉ vì static tool báo warning chưa được phân tích.

### 6.4. Dependency graph

Vẽ quan hệ giữa customization và thành phần chuẩn/hệ thống khác:

~~~text
Custom workflow
      |
      v
ERP approval service ----> Role / organization data
      |
      +-------------------> Notification service
      |
      +-------------------> Audit report
      |
      v
Purchase order release
      |
      v
Procurement / AP downstream
~~~

Một thay đổi ở approval service có thể ảnh hưởng role, notification, audit report và PO release. Dependency graph giúp xác định regression scope và owner tham gia.

## 7. Quyết định retain, remediate, replace hoặc retire

### 7.1. Retain

Giữ nguyên khi:

- Có giá trị nghiệp vụ rõ và còn được sử dụng.
- Không có chức năng chuẩn phù hợp hơn hoặc thay thế sẽ tạo rủi ro lớn.
- Tương thích với phiên bản đích.
- Có owner, source/documentation và support model.
- Regression test chứng minh hành vi cần thiết.

Retain không có nghĩa bỏ qua review ở các đợt nâng cấp sau. Ghi lý do giữ và ngày đánh giá lại.

### 7.2. Remediate

Sửa hoặc hiện đại hóa khi:

- Tùy chỉnh còn cần thiết nhưng API/framework bị thay đổi.
- Có lỗi bảo mật, hiệu năng hoặc maintainability.
- Phụ thuộc vào thành phần deprecated.
- Thiếu logging, monitoring hoặc khả năng phục hồi.
- Cần chuyển sang extension point/API được hỗ trợ.

Remediation phải có design review, test, deployment và rollback.

### 7.3. Replace

Thay bằng chức năng chuẩn hoặc giải pháp được hỗ trợ khi:

- ERP phiên bản mới đã có capability đáp ứng nhu cầu.
- Chức năng chuẩn đáp ứng yêu cầu và kiểm soát tương đương.
- Chi phí bảo trì custom cao hơn lợi ích riêng.
- Thay thế giúp giảm dependency và nâng cấp dễ hơn.

Trước khi replace, phải mapping yêu cầu cũ sang chức năng chuẩn, xác nhận khác biệt và kiểm tra dữ liệu lịch sử.

### 7.4. Retire

Loại bỏ khi:

- Không còn quy trình hoặc người dùng hợp lệ.
- Giá trị đã hết hoặc chức năng bị thay thế.
- Owner xác nhận không còn dependency.
- Dữ liệu lịch sử đã có phương án lưu trữ/truy cập.
- License, job, API và quyền liên quan được xử lý.
- Regression chứng minh không có luồng cần thiết bị ảnh hưởng.

Retire phải có approval, archive, kế hoạch tắt và khả năng khôi phục nếu phát hiện dependency chưa biết.

### 7.5. Investigate

Nếu chưa rõ owner, usage, dependency hoặc giá trị, đặt trạng thái investigate. Không tự chọn retire chỉ để giảm số lượng tùy chỉnh. Giao owner và thời hạn điều tra.

### 7.6. Decision tree

~~~text
Tùy chỉnh có owner và mục đích rõ?
             /       \
           Không      Có
            |          |
            v          v
      Investigate   Còn giá trị/kiểm soát bắt buộc?
                        /        \
                      Không       Có
                       |           |
                       v           v
                Có thể retire?   Tương thích release đích?
                  /    \             /       \
                Có     Chưa rõ      Có       Không/deprecated
                |        |           |             |
                v        v           v             v
              Retire  Investigate  Retain      Replace/
                                                  Remediate
~~~

## 8. Phân tích tác động tới quy trình và lợi ích

### 8.1. Xác định quy trình bị ảnh hưởng

Với mỗi tùy chỉnh, xác định:

- Trigger và điểm gọi trong quy trình.
- Vai trò thực hiện/phê duyệt.
- Dữ liệu đầu vào và đầu ra.
- Chứng từ, trạng thái và audit trail.
- Interface/job/report liên quan.
- Kiểm soát và ngoại lệ.
- KPI hoặc lợi ích mà tùy chỉnh hỗ trợ.

### 8.2. Đánh giá mất lợi ích nếu thay đổi

Nếu thay bằng chức năng chuẩn hoặc loại bỏ, kiểm tra:

- Thời gian xử lý có tăng không?
- Có phát sinh thao tác thủ công không?
- Có mất thông tin hoặc khả năng truy vết không?
- Có ảnh hưởng phân quyền/SoD không?
- Có thay đổi báo cáo hoặc cách tính KPI không?
- Có tác động tới khách hàng, nhà cung cấp hoặc nhà máy không?
- Có cần đào tạo và cập nhật SOP/WI không?

Không xem việc giảm số dòng custom code là lợi ích duy nhất. Cần đo tổng chi phí và kết quả nghiệp vụ sau thay đổi.

### 8.3. Đánh giá quy trình end-to-end

Một extension trong P2P có thể ảnh hưởng:

~~~text
Purchase requisition
       |
       v
Custom approval workflow
       |
       v
Purchase order
       |
       v
Goods receipt
       |
       v
Invoice matching
       |
       v
Payment proposal
       |
       v
Finance reporting
~~~

Thay đổi workflow cần kiểm tra không chỉ màn hình phê duyệt mà cả PO release, receipt, invoice matching, payment block và báo cáo.

## 9. Thiết kế kiểm thử cho tùy chỉnh

### 9.1. Nguyên tắc

Test scope phải dựa trên:

- Mức trọng yếu nghiệp vụ.
- Trạng thái tương thích.
- Độ phức tạp và số dependency.
- Lịch sử defect và incident.
- Mức thay đổi API/data model/security.
- Tần suất và khối lượng sử dụng.
- Rủi ro tài chính, dữ liệu và kiểm soát.

Không chỉ test phần code đã thay đổi. Phải test hành vi nghiệp vụ mà tùy chỉnh hỗ trợ và các thành phần nhận dữ liệu hoặc kết quả từ nó.

### 9.2. Các lớp kiểm thử

| Lớp | Nội dung |
|---|---|
| Static/code analysis | API usage, deprecated calls, dependency, security scan. |
| Unit/component | Logic riêng, rule, validation và error handling. |
| Functional | Hành vi theo acceptance criteria và quy trình. |
| Integration | Source/target, schema, authentication, retry và acknowledgment. |
| Regression | Quy trình hiện có và thành phần downstream. |
| Authorization/SoD | Quyền được phép và bị cấm. |
| Data/reconciliation | Mapping, totals, detail, history và report. |
| Performance/volume | Tải, concurrency, batch duration và response time. |
| Resilience/recovery | Timeout, retry, duplicate, queue restart và rollback. |
| UAT/operational | Người dùng thực hiện công việc thật theo vai trò. |

### 9.3. Test case bắt buộc xem xét

- Luồng chuẩn thành công.
- Dữ liệu không hợp lệ và ngoại lệ.
- Giá trị biên, ngày cutoff và kỳ đóng.
- Vai trò khác nhau và segregation of duties.
- Giao dịch lặp, retry và idempotency.
- Interface chậm, mất kết nối hoặc reject.
- Dữ liệu cũ và dữ liệu mới sau nâng cấp.
- Báo cáo chi tiết và tổng hợp.
- Hiệu năng tại khối lượng đại diện.
- Khả năng khôi phục khi triển khai thất bại.

### 9.4. Bằng chứng kiểm thử

Mỗi test case ghi:

- Test ID và customization ID.
- Requirement/acceptance criterion.
- ERP release và package version.
- Environment và test data set.
- Preconditions và role.
- Steps, expected result và actual result.
- Log, document ID và screenshot đã mask.
- Tester, reviewer, timestamp và status.
- Defect ID nếu fail.

## 10. Quản lý thay thế bằng chức năng chuẩn

### 10.1. Fit-gap reassessment

Khi phiên bản mới có chức năng chuẩn thay thế:

1. Mô tả yêu cầu ban đầu của tùy chỉnh.
2. Kiểm tra chức năng chuẩn mới và điều kiện license/module.
3. So sánh capability, dữ liệu, role, workflow và báo cáo.
4. Xác định gap còn lại và cách xử lý.
5. Kiểm tra khác biệt có ảnh hưởng kiểm soát hay không.
6. Chạy prototype hoặc proof of concept.
7. Đánh giá migration dữ liệu và tác động đào tạo.
8. Trình process owner quyết định replace hoặc retain.

### 10.2. Ma trận so sánh

| Tiêu chí | Tùy chỉnh hiện tại | Chức năng chuẩn mới | Gap/rủi ro |
|---|---|---|---|
| Business rule | Rule đặc thù hiện tại | Capability chuẩn | Có thiếu điều kiện không? |
| Approval | Luồng riêng | Workflow chuẩn | Vai trò/SoD có tương đương? |
| Data fields | Field bổ sung | Data model chuẩn | Có mất dữ liệu lịch sử? |
| Integration | Adapter riêng | API chuẩn | Schema/authentication thay đổi? |
| Reporting | Report tùy chỉnh | Analytics chuẩn | KPI/grain/date role có khớp? |
| Audit | Log riêng | Audit capability chuẩn | Bằng chứng có đủ? |
| Support | Vendor/custom team | Product support | SLA/license/skill có phù hợp? |

### 10.3. Không thay thế chỉ vì tên chức năng giống nhau

Hai chức năng có tên gần giống chưa chắc đáp ứng cùng rule, quyền, dữ liệu và kiểm soát. Cần xác nhận bằng test case và process owner sign-off.

## 11. Kiểm soát dữ liệu và lịch sử

### 11.1. Trường dữ liệu tùy chỉnh

Nếu retire hoặc thay thế custom field/table, cần:

- Xác định dữ liệu lịch sử và hệ thống đang đọc.
- Mapping sang field chuẩn hoặc kho lưu trữ.
- Kiểm tra report, interface và API consumer.
- Xác định retention, legal hold và audit requirements.
- Kiểm tra null/default/conversion và dữ liệu không hợp lệ.
- Đối chiếu số lượng và giá trị trước/sau chuyển đổi.

### 11.2. Data migration khi replace

Kế hoạch chuyển dữ liệu cần:

1. Xác định source object và target object.
2. Định nghĩa mapping và transformation.
3. Xử lý dữ liệu trùng, thiếu và không hợp lệ.
4. Chạy thử và đối chiếu.
5. Phê duyệt dữ liệu trước khi chuyển production.
6. Lưu source-to-target reference.
7. Có rollback/recovery strategy.

Không xóa field hoặc table ngay sau khi thay giao diện. Các report, interface và lịch sử có thể còn phụ thuộc.

## 12. Bảo mật và kiểm soát khi rà soát

Kiểm tra:

- Custom code có lưu credential hoặc secret không.
- API có dùng authentication/authorization được hỗ trợ không.
- Role và service account có quyền tối thiểu không.
- Extension có truy cập dữ liệu vượt phạm vi không.
- Audit log có đủ và không thể bị sửa trái phép không.
- Vendor component còn được hỗ trợ và có bản vá bảo mật không.
- Data export/report có bảo vệ thông tin nhạy cảm không.
- Thay đổi có ảnh hưởng SoD hoặc approval control không.

Nếu phát hiện lỗ hổng nghiêm trọng, chuyển theo security incident/vulnerability process; không chờ tới ngày nâng cấp nếu rủi ro đang tồn tại.

## 13. Quản trị và phân công trách nhiệm

### 13.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Upgrade program lead | Điều phối danh mục, lịch, rủi ro và quyết định nâng cấp. |
| Customization owner | Xác nhận mục đích, giá trị, phạm vi và quyết định nghiệp vụ. |
| Process owner | Xác nhận quy trình, kiểm soát và acceptance criteria. |
| Solution architect | Đánh giá kiến trúc, dependency và fit-to-standard. |
| Technical owner/developer | Kiểm tra code, API, package, compatibility và remediation. |
| Integration owner | Đánh giá interface, schema, retry và downstream. |
| Data owner | Xác nhận data mapping, retention và reconciliation. |
| Security/control owner | Kiểm tra quyền, SoD, audit và dữ liệu nhạy cảm. |
| Test lead | Lập regression scope, test execution và defect reporting. |
| Change/release manager | Quản lý phê duyệt, release, rollback và truyền thông. |
| Vendor/product owner | Cung cấp upgrade impact, compatibility note và support. |
| Business sponsor | Quyết định ưu tiên, ngân sách và chấp nhận rủi ro theo thẩm quyền. |

### 13.2. RACI tham khảo

R = thực hiện; A = chịu trách nhiệm cuối; C = tham vấn; I = được thông báo.

| Hoạt động | Upgrade lead | Customization owner | Process owner | Architect/technical | Data/security | Test lead | Change manager |
|---|---|---|---|---|---|---|---|
| Lập danh mục | A | R | C | R | C | I | I |
| Xác nhận giá trị | C | R | A | C | I | I | I |
| Đánh giá tương thích | A | C | C | R | C | C | I |
| Quyết định disposition | C | R | A | C | C | C | I |
| Thiết kế remediation/replace | C | C | A | R | C | C | I |
| Xác định regression scope | C | C | C | R | C | A/R | I |
| Phê duyệt release | C | I | C | R | C | C | A |
| Xác nhận nghiệp vụ | I | C | A/R | C | C | R | I |
| Retire tùy chỉnh | C | R | A | R | C | C | C |

RACI phải được phê duyệt theo governance doanh nghiệp. Mỗi quyết định disposition cần một accountable business owner và một technical owner xác nhận tác động.

## 14. Lập kế hoạch nâng cấp dựa trên kết quả rà soát

### 14.1. Các giai đoạn

1. **Discover:** thu thập danh mục, source, usage và owner.
2. **Assess:** đánh giá giá trị, tương thích, dependency, bảo mật và rủi ro.
3. **Decide:** phê duyệt retain/remediate/replace/retire/investigate.
4. **Design:** thiết kế thay đổi, data migration, integration và test strategy.
5. **Build/remediate:** phát triển hoặc cấu hình trên môi trường phù hợp.
6. **Test:** chạy unit, functional, integration, regression, security và UAT theo phạm vi.
7. **Release:** triển khai theo runbook, kiểm soát go/no-go và rollback.
8. **Stabilize:** theo dõi, xử lý defect và xác nhận lợi ích.
9. **Learn:** cập nhật danh mục và tiêu chí cho đợt nâng cấp tiếp theo.

### 14.2. Lập lịch theo criticality

Ưu tiên đánh giá sớm:

- Thành phần critical/high.
- Thành phần có trạng thái incompatible/deprecated/unknown.
- Thành phần phụ thuộc nhiều hệ thống.
- Thành phần có lịch sử incident hoặc workaround.
- Thành phần do vendor sắp hết hỗ trợ.
- Thành phần ảnh hưởng closing, payroll, payment, production hoặc shipping.

Không để các tùy chỉnh trọng yếu chưa rõ owner tới sát ngày freeze nâng cấp.

### 14.3. Upgrade readiness gate

| Gate | Điều kiện |
|---|---|
| Inventory gate | Danh mục có owner, dependency và nguồn kiểm kê. |
| Value gate | Tùy chỉnh có giá trị/kiểm soát hoặc quyết định retire được xác nhận. |
| Compatibility gate | Trạng thái tương thích và rủi ro đã được đánh giá. |
| Design gate | Phương án retain/remediate/replace/retire được duyệt. |
| Test readiness gate | Regression scope, data, environment và expected result sẵn sàng. |
| Release gate | Test đạt, defect được quyết định, rollback và support roster sẵn sàng. |
| Post-upgrade gate | Chức năng, dữ liệu, interface và lợi ích được xác minh. |

## 15. Go/no-go và rollback

### 15.1. Điều kiện go

- Tất cả tùy chỉnh critical/high đã có disposition được duyệt.
- Không còn thành phần incompatible chưa có phương án.
- Regression test trọng yếu đạt.
- Defect chặn release đã được xử lý hoặc có quyết định chính thức theo governance.
- Dữ liệu, role, interface và report đã được đối chiếu.
- Backup/restore và rollback plan đã được kiểm tra.
- Business owner, technical owner và support team sẵn sàng.
- Workaround cần thiết có thời hạn và owner.

### 15.2. Điều kiện no-go

- Danh mục còn khoảng trống ở thành phần critical.
- Không xác định được dependency hoặc owner của thành phần trọng yếu.
- Lỗi regression ảnh hưởng tài chính, bảo mật hoặc quy trình thiết yếu.
- Mapping hoặc số liệu sau upgrade không đối chiếu được.
- Interface có nguy cơ duplicate/lost message.
- Không có phương án rollback/recovery đủ an toàn.
- Business owner chưa xác nhận khả năng vận hành.

### 15.3. Rollback

Rollback plan phải chỉ rõ:

- Trigger và người có quyền quyết định.
- Thành phần cần quay lui: application, transport, extension, schema, data hoặc interface.
- Trạng thái dữ liệu phát sinh sau upgrade.
- Cách bảo toàn giao dịch và tránh nạp trùng.
- Thứ tự restore và xác minh.
- Thời gian cần thiết và latest decision point.
- Kênh thông báo và nhân sự trực.

Không giả định rollback code sẽ tự khôi phục dữ liệu đã biến đổi. Data migration hoặc schema change có thể cần phương án riêng.

## 16. Xác minh sau nâng cấp

### 16.1. Smoke test

Kiểm tra nhanh các chức năng trọng yếu:

- Đăng nhập và quyền theo vai trò.
- Chạy extension/workflow chính.
- Giao dịch đầu-cuối đại diện.
- Interface gửi/nhận và trạng thái queue.
- Job/batch theo lịch.
- Báo cáo và dữ liệu đối chiếu.
- Audit trail và thông báo.

### 16.2. Theo dõi sau release

Theo dõi:

- Error rate và incident theo customization ID.
- API latency, timeout và retry.
- Queue backlog/reject/duplicate.
- Batch duration và failed job.
- Report refresh và reconciliation variance.
- Người dùng gặp lỗi hoặc cần workaround.
- KPI nghiệp vụ mà tùy chỉnh hỗ trợ.

### 16.3. Xác nhận lợi ích

So sánh KPI trước và sau nâng cấp:

- Thời gian xử lý.
- Tỷ lệ lỗi/đảo giao dịch.
- Tỷ lệ tự động hóa.
- Chi phí hỗ trợ/bảo trì.
- Tỷ lệ sử dụng chức năng chuẩn.
- Mức độ hoàn thành kiểm soát.

Nếu thay thế custom bằng chức năng chuẩn, xác nhận người dùng vẫn đạt kết quả nghiệp vụ và dữ liệu lịch sử còn truy cập được.

## 17. Quản lý tài liệu và tri thức

Mỗi customization cần liên kết:

- Business requirement và design decision.
- Architecture/dependency diagram.
- Source repository/package version.
- Configuration baseline.
- Test cases và test evidence.
- Runbook, monitoring và support owner.
- Known errors và workaround.
- Upgrade assessment và disposition decision.
- Change/release/rollback records.

Sau mỗi đợt nâng cấp:

- Cập nhật danh mục và trạng thái compatibility.
- Lưu phiên bản đã triển khai.
- Ghi tùy chỉnh đã retire và dependency được gỡ.
- Cập nhật SOP/WI/FAQ và đào tạo.
- Ghi lý do giữ lại thành phần có rủi ro cao.
- Lưu bài học để cải thiện đợt nâng cấp kế tiếp.

## 18. KPI quản lý danh mục tùy chỉnh

| Chỉ số | Cách đo gợi ý | Ý nghĩa |
|---|---|---|
| Inventory completeness | Tùy chỉnh có owner/type/dependency / tổng thành phần phát hiện. | Độ đầy đủ danh mục. |
| Value assessment coverage | Tùy chỉnh đã xác nhận giá trị / tổng danh mục. | Mức độ rà soát nghiệp vụ. |
| Compatibility coverage | Tùy chỉnh đã đánh giá với release đích / tổng danh mục. | Mức độ sẵn sàng nâng cấp. |
| Unknown status count | Số thành phần còn trạng thái unknown. | Khoảng trống rủi ro. |
| Retired customization count | Số tùy chỉnh đã loại bỏ có kiểm soát. | Giảm thành phần không còn cần thiết. |
| Standard replacement rate | Số chức năng được thay bằng standard / số chức năng đủ điều kiện. | Mức fit-to-standard. |
| Regression pass rate | Test đạt / test đã chạy. | Chất lượng xác minh. |
| Upgrade-related incidents | Incident liên quan tùy chỉnh sau nâng cấp. | Độ ổn định. |
| Maintenance effort | Giờ hỗ trợ/phát triển theo customization. | Chi phí vòng đời. |
| Benefit realization | KPI nghiệp vụ đạt so với baseline. | Giá trị sau nâng cấp. |

Không đặt mục tiêu giảm số tùy chỉnh bằng mọi giá. Cần cân bằng clean core, khả năng nâng cấp, kiểm soát và lợi ích kinh doanh.

## 19. Mẫu biểu rà soát

### 19.1. Customization inventory

| ID | Tên | Loại | Quy trình | Business owner | Technical owner | Usage | Criticality | Dependency |
|---|---|---|---|---|---|---|---|---|
| CUS-001 | Workflow phê duyệt PO | Workflow | P2P | Procurement owner | ERP functional | Hàng ngày | High | Role, PO release, notification |
| CUS-002 | Interface confirmation | Integration | Production | Production owner | Integration owner | Theo event | Critical | MES, middleware, ERP order |
| CUS-003 | Báo cáo tồn kho đặc thù | Report | Inventory | Warehouse owner | Reporting owner | Hàng ngày | Medium | Stock, batch, warehouse |

Các ID chỉ minh họa cấu trúc, không đại diện cho danh mục thực tế.

### 19.2. Assessment record

| Câu hỏi | Kết quả/bằng chứng |
|---|---|
| Business purpose và requirement? | |
| Owner và user group? | |
| Usage/frequency/seasonality? | |
| KPI/value evidence? | |
| Dependencies và downstream? | |
| Target release changes? | |
| Compatibility status? | |
| Security/control impact? | |
| Standard capability thay thế? | |
| Maintenance/test cost? | |
| Disposition đề xuất? | |
| Approval và rationale? | |

### 19.3. Disposition decision record

| Trường | Nội dung |
|---|---|
| Customization ID | Mã tùy chỉnh |
| Current behavior | Hành vi hiện tại |
| Business value | Giá trị và kiểm soát |
| Upgrade impact | Tác động phiên bản đích |
| Options | Retain/remediate/replace/retire |
| Selected option | Quyết định |
| Rationale | Lý do và bằng chứng |
| Dependencies | Thành phần liên quan |
| Test scope | Kiểm thử cần có |
| Owner/approver | Người chịu trách nhiệm/phê duyệt |
| Due date/release | Thời hạn và đợt nâng cấp |

### 19.4. Regression matrix

| Test ID | Customization ID | Scenario | Dependency | Expected result | Evidence | Status |
|---|---|---|---|---|---|---|
| REG-001 | CUS-001 | PO trong hạn mức | Workflow, role | Đúng cấp phê duyệt | Workflow log | Not run |
| REG-002 | CUS-001 | PO vượt hạn mức | Approval control | Được chuyển cấp đúng | Approval history | Not run |
| REG-003 | CUS-002 | MES gửi event mới | Middleware, ERP order | Ghi nhận đúng một lần | Correlation ID | Not run |
| REG-004 | CUS-002 | Retry cùng event | Idempotency | Không tạo duplicate | Source/target log | Not run |
| REG-005 | CUS-003 | Báo cáo theo batch/location | Stock data | Detail và total khớp | Reconciliation | Not run |

## 20. Ví dụ thực hành: rà soát trước một đợt nâng cấp

Một doanh nghiệp chuẩn bị nâng cấp ERP. Danh mục ban đầu có ba thành phần:

1. **CUS-001 – Workflow phê duyệt PO:** được dùng hằng ngày, hỗ trợ phân cấp phê duyệt theo hạn mức và pháp nhân. Phiên bản mới có workflow chuẩn nhưng chưa rõ có đáp ứng rule theo pháp nhân hay không.
2. **CUS-002 – Interface confirmation MES:** chuyển xác nhận sản lượng từ MES sang ERP, chạy theo event. Nhà cung cấp thông báo API cũ sẽ bị deprecated trong phiên bản đích.
3. **CUS-003 – Báo cáo tồn kho đặc thù:** được dùng hàng ngày ở kho, tổng hợp theo plant, storage location, batch và stock type. Một báo cáo chuẩn mới có vẻ tương tự nhưng chưa được đối chiếu cách tính.

**Yêu cầu:**

1. Bổ sung trường inventory và xác định owner/dependency.
2. Đánh giá giá trị, mức trọng yếu và mức sử dụng.
3. Phân loại compatibility và rủi ro.
4. Đề xuất retain/remediate/replace/retire cho từng thành phần.
5. Xác định requirement/acceptance criteria cần xác minh.
6. Lập regression scope và test data.
7. Đề xuất upgrade gate, rollback và post-upgrade monitoring.

### 20.1. Hướng tự đối chiếu

| Thành phần | Đánh giá sơ bộ | Disposition gợi ý |
|---|---|---|
| CUS-001 Workflow PO | Giá trị cao, usage hàng ngày; cần so rule theo pháp nhân/hạn mức với workflow chuẩn mới. | Replace nếu standard đáp ứng đủ control và regression đạt; nếu còn gap hợp lệ, retain/remediate có kiểm soát. |
| CUS-002 MES interface | Critical, API cũ deprecated; rủi ro không tương thích cao. | Remediate sang API được hỗ trợ, kiểm tra schema, authentication, idempotency, retry và event ordering. |
| CUS-003 Stock report | Giá trị vận hành cao; report chuẩn chưa chứng minh cùng grain/filter. | Prototype và đối chiếu detail/total; replace khi kết quả và quyền tương đương, nếu không retain/remediate. |

Không retire bất kỳ thành phần nào chỉ dựa vào tên chức năng hoặc cảnh báo deprecated. Quyết định cuối cần owner xác nhận và bằng chứng test.

## 21. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ rà soát custom code, bỏ qua workflow/report/interface | Bỏ sót dependency quan trọng. | Kiểm kê toàn bộ customization portfolio. |
| Giữ mọi tùy chỉnh vì đã đầu tư | Tăng chi phí và rủi ro nâng cấp. | Đánh giá giá trị tương lai và lifecycle cost. |
| Xóa tùy chỉnh vì ít log sử dụng | Mất chức năng cuối kỳ/mùa vụ hoặc dependency gián tiếp. | Xác minh business owner, seasonality và downstream. |
| Coi warning là bằng chứng chắc chắn không tương thích | Loại bỏ thành phần còn cần thiết. | Kết hợp static và dynamic assessment. |
| Coi compile thành công là tương thích | Lỗi runtime hoặc sai nghiệp vụ. | Functional/integration/regression test. |
| Thay bằng standard vì tên tương tự | Mất rule, dữ liệu hoặc kiểm soát. | Fit-gap và acceptance criteria. |
| Chỉ test component thay đổi | Lỗi lan sang quy trình phụ thuộc. | Dependency-based regression. |
| Không kiểm tra dữ liệu lịch sử | Report/audit mất khả năng truy vết. | Data mapping, retention và reconciliation. |
| Retire mà không có rollback | Khó phục hồi khi phát hiện dependency muộn. | Archive, disable plan và rollback. |
| Không đo lợi ích sau nâng cấp | Không biết thay đổi có tạo giá trị hay không. | Theo dõi KPI trước/sau và incident trend. |

## 22. Checklist rà soát trước nâng cấp

### Inventory và ownership

- [ ] Danh mục bao phủ code, extension, config, workflow, report, interface, job và data extension.
- [ ] Có business owner và technical owner.
- [ ] Có usage/frequency và kiểm tra yếu tố mùa vụ.
- [ ] Dependency và downstream được ghi nhận.
- [ ] Source, documentation, license và support được xác định.

### Value và compatibility

- [ ] Requirement và business value được xác nhận.
- [ ] Criticality, risk và lifecycle cost được đánh giá.
- [ ] Release note, deprecation và API/data model changes được rà soát.
- [ ] Static và dynamic assessment được thực hiện theo rủi ro.
- [ ] Unknown/incompatible có owner và kế hoạch.
- [ ] Fit-to-standard và clean-core options được xem xét.

### Disposition và test

- [ ] Retain/remediate/replace/retire có rationale và approval.
- [ ] Dữ liệu lịch sử và dependency được bảo vệ.
- [ ] Acceptance criteria và regression scope đầy đủ.
- [ ] Test data/environment có thể tái lập và an toàn.
- [ ] Functional, integration, authorization, data và performance test phù hợp.
- [ ] Defect có severity, owner và release gate.

### Release và benefits

- [ ] Go/no-go criteria được đáp ứng.
- [ ] Backup/rollback và restore verification sẵn sàng.
- [ ] Business, technical và support owners ký xác nhận.
- [ ] Monitoring và post-upgrade validation được phân công.
- [ ] Workaround cũ được thu hồi đúng thời điểm.
- [ ] KPI lợi ích và chi phí được đo trước/sau.
- [ ] Danh mục và tài liệu được cập nhật cho chu kỳ nâng cấp tiếp theo.

**Đầu ra cần đạt:** danh mục tùy chỉnh có owner, giá trị, mức sử dụng và dependency; đánh giá tương thích với phiên bản đích; quyết định retain/remediate/replace/retire có lý do và phê duyệt; regression test bao phủ các quy trình liên quan; kế hoạch release/rollback; và báo cáo xác minh sau nâng cấp. Mỗi đợt nâng cấp phải bảo toàn lợi ích nghiệp vụ, giảm rủi ro kỹ thuật và làm cho danh mục tùy chỉnh dễ quản trị hơn ở chu kỳ tiếp theo.
