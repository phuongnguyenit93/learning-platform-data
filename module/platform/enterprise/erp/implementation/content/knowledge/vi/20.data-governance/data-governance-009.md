# Duy trì quản trị dữ liệu sau khi nhóm dự án kết thúc

## 1. Mục tiêu và bối cảnh chuyển sang vận hành

Khi dự án ERP kết thúc, doanh nghiệp vẫn tiếp tục tạo mã khách hàng, nhà cung cấp, vật tư, tài khoản, địa điểm, nhân viên, hợp đồng và giao dịch mỗi ngày. Cơ cấu tổ chức thay đổi, chính sách thuế được cập nhật, sản phẩm mới xuất hiện, hệ thống vệ tinh được tích hợp thêm và dữ liệu cũ cần được lưu trữ hoặc điều chỉnh. Nếu hoạt động quản trị dữ liệu chỉ tồn tại trong nhóm triển khai, các quy tắc kiểm soát dễ suy yếu sau khi tư vấn và đội dự án rời đi.

**Duy trì quản trị dữ liệu sau dự án** là việc chuyển trách nhiệm, quy trình, công cụ, quyền quyết định và năng lực kiểm soát dữ liệu sang mô hình vận hành thường xuyên (Business as Usual – BAU). Mục tiêu là bảo đảm dữ liệu có chủ sở hữu, được tạo và thay đổi đúng thẩm quyền, đáp ứng yêu cầu chất lượng, có nguồn gốc và được bảo vệ trong toàn bộ vòng đời.

Bài học thuộc chương **Quản trị dữ liệu** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, kết thúc dự án ERP không chỉ là bàn giao phần mềm. Doanh nghiệp cần duy trì được những quyết định về dữ liệu chủ, dữ liệu tham chiếu, giao dịch, mapping, quyền, chất lượng, tích hợp, báo cáo và lịch sử chuyển đổi.

Sau bài học, người học có thể:

- Phân biệt quản trị dữ liệu trong dự án với hoạt động quản trị dữ liệu thường xuyên.
- Thiết kế mô hình vận hành có Data Owner, Data Steward, Data Custodian và Data Governance Council.
- Chuyển giao catalog, data dictionary, business glossary, lineage, rule chất lượng và danh mục dữ liệu chủ.
- Thiết lập quy trình tạo, sửa, hợp nhất, khóa, lưu trữ và xóa dữ liệu theo thẩm quyền.
- Duy trì chất lượng dữ liệu, xử lý issue, quản lý ngoại lệ và theo dõi SLA.
- Kiểm soát quyền truy cập, dữ liệu nhạy cảm, retention, tích hợp và thay đổi cấu trúc dữ liệu.
- Lập kế hoạch 30/60/90 ngày sau go-live, KPI và checklist nghiệm thu năng lực BAU.

**Phạm vi:** bài học tập trung vào quản trị dữ liệu trong vận hành ERP và các hệ thống liên quan. Chính sách lưu trữ, bảo vệ dữ liệu cá nhân, thuế, kế toán, hồ sơ điện tử và nghĩa vụ pháp lý phải được xác nhận theo quy định áp dụng, ngành nghề, hợp đồng và chính sách nội bộ. Không có một thời hạn lưu trữ hoặc mô hình tổ chức duy nhất phù hợp với mọi doanh nghiệp.

## 2. Vì sao quản trị dữ liệu phải tiếp tục sau dự án?

### 2.1. Dự án tạo nền tảng, vận hành duy trì kỷ luật

Trong dự án, nhóm triển khai thường tập trung vào:
- Xác định domain và phạm vi dữ liệu.
- Làm sạch, chuẩn hóa và mapping nguồn cũ sang ERP mới.
- Xây dựng master data, reference data và quy tắc validation.
- Thiết kế role, approval, workflow và trách nhiệm dữ liệu.
- Nạp dữ liệu, kiểm thử, đối soát và cutover.
- Ghi nhận quyết định kiến trúc, lỗi dữ liệu và ngoại lệ chuyển đổi.

Sau go-live, công việc chuyển sang:
- Xử lý yêu cầu dữ liệu hằng ngày.
- Kiểm soát thay đổi và chất lượng liên tục.
- Theo dõi lỗi từ người dùng và hệ thống tích hợp.
- Rà soát quyền, dữ liệu nhạy cảm và lịch sử truy cập.
- Duy trì danh mục, mapping, lineage và tài liệu.
- Quản lý thay đổi tổ chức, sản phẩm, chính sách và hệ thống.
- Đào tạo nhân sự mới và duy trì năng lực thay thế.

Nếu không có chủ sở hữu BAU, dữ liệu dễ trở lại trạng thái phân tán: mỗi phòng ban tạo mã riêng, file Excel trở thành nguồn chuẩn không chính thức, các bản ghi trùng tăng lên và báo cáo giữa các đơn vị không còn nhất quán.

### 2.2. Hệ quả khi dừng governance sau dự án

| Dấu hiệu | Hệ quả vận hành |
|---|---|
| Không có owner phê duyệt dữ liệu chủ | Yêu cầu tạo/sửa bị tồn đọng hoặc được xử lý tùy tiện |
| Không duy trì rule chất lượng | Mã trùng, địa chỉ sai, UOM không nhất quán, dữ liệu hết hiệu lực |
| Không cập nhật mapping tích hợp | ERP, CRM, WMS, MES và BI hiểu cùng một đối tượng theo các mã khác nhau |
| Không có change control | Field, enum hoặc hierarchy bị thay đổi làm hỏng interface/report |
| Không rà quyền định kỳ | Quyền cũ tồn tại sau khi nhân sự chuyển vai trò hoặc nghỉ việc |
| Không quản lý ngoại lệ migration | Dữ liệu chuyển đổi chưa rõ nguồn tiếp tục được sử dụng như dữ liệu chuẩn |
| Không lưu lineage và quyết định | Không giải thích được báo cáo lấy dữ liệu từ đâu hoặc vì sao số liệu thay đổi |
| Không có ngân sách và năng lực | Công cụ catalog, DQ và MDM bị bỏ bảo trì hoặc không còn người vận hành |

### 2.3. Định nghĩa trạng thái BAU sẵn sàng

Quản trị dữ liệu có thể được coi là chuyển giao thành công khi:
1. Có người chịu trách nhiệm và người thay thế cho từng domain trọng yếu.
2. Quy trình yêu cầu, phê duyệt, xử lý lỗi và escalation đã được ban hành.
3. Công cụ, quyền, dashboard và lịch vận hành đã có owner.
4. Catalog, glossary, data dictionary, mapping và rule có thể tìm và sử dụng.
5. Dữ liệu migration còn ngoại lệ có owner, mức độ ảnh hưởng và thời hạn xử lý.
6. Các KPI chất lượng và SLA có baseline, mục tiêu và người theo dõi.
7. Đội BAU đã thực hành xử lý tình huống thật hoặc mô phỏng.
8. Có ngân sách, năng lực hỗ trợ và cơ chế nâng cấp/điều chỉnh.

## 3. Phân biệt Data Governance, Data Management và Data Operations

Ba khái niệm liên quan nhưng có trách nhiệm khác nhau.

| Khái niệm | Trọng tâm | Ví dụ |
|---|---|---|
| **Data Governance** | Quyền quyết định, policy, tiêu chuẩn, trách nhiệm và giám sát | Ai được duyệt mã nhà cung cấp? Quy tắc dữ liệu nào là bắt buộc? |
| **Data Management** | Thiết kế và quản lý dữ liệu trong kiến trúc, vòng đời và hệ thống | Mô hình master data, metadata, integration, storage và quality |
| **Data Operations** | Công việc xử lý và duy trì hằng ngày | Tạo customer, sửa địa chỉ, xử lý duplicate, chạy DQ check |
| **Data Stewardship** | Thực thi quy tắc và quản lý chất lượng trong domain | Rà soát trường bắt buộc, xử lý ngoại lệ, xác nhận dữ liệu |
| **Data Architecture** | Cấu trúc, quan hệ, luồng và chuẩn kỹ thuật | Data model, canonical ID, lineage và interface contract |

Governance xác định ai quyết định và tiêu chuẩn nào phải tuân thủ. Management thiết kế phương pháp và nền tảng. Operations thực hiện quy trình hằng ngày. Stewardship kết nối chính sách với dữ liệu cụ thể. Kiến trúc bảo đảm dữ liệu có thể được sử dụng nhất quán giữa hệ thống.

Không nên biến Data Governance Council thành nhóm trực tiếp nhập hoặc sửa mọi bản ghi. Hội đồng quyết định chính sách, ưu tiên và tranh chấp; các Data Steward và đội vận hành xử lý theo quy trình đã được ủy quyền.

## 4. Mô hình tổ chức quản trị dữ liệu sau dự án

### 4.1. Các vai trò chính

| Vai trò | Trách nhiệm chính | Quyết định điển hình |
|---|---|---|
| **Executive Sponsor** | Bảo trợ, giải quyết xung đột liên phòng ban và cấp nguồn lực | Ưu tiên domain, chấp nhận rủi ro trọng yếu |
| **Data Governance Council** | Ban hành/duyệt policy, chuẩn và nguyên tắc; theo dõi KPI | Chuẩn mã, định nghĩa dữ liệu, ngưỡng DQ |
| **Data Owner** | Chịu trách nhiệm nghiệp vụ cho một domain | Ai được tạo/sửa, trường nào bắt buộc, mức chất lượng cần đạt |
| **Data Steward** | Quản lý quy tắc, chất lượng và issue trong domain | Duyệt theo ủy quyền, xử lý duplicate/exception |
| **Data Custodian** | Quản lý lưu trữ, nền tảng, backup, bảo mật và kỹ thuật | Quyền kỹ thuật, job, cấu hình, phục hồi |
| **Data Architect** | Duy trì mô hình, chuẩn, lineage và thiết kế tích hợp | Data model, canonical ID, schema change |
| **System/Application Owner** | Duy trì ứng dụng, cấu hình và kiểm soát thay đổi | Release, interface, role và môi trường |
| **Process Owner** | Bảo đảm dữ liệu phục vụ quy trình đầu-cuối | Điểm nhập dữ liệu, kiểm soát và SOP |
| **Security/Privacy/Legal** | Tư vấn và giám sát yêu cầu bảo vệ dữ liệu, truy cập và lưu trữ | Phân loại nhạy cảm, retention, xử lý sự cố |
| **Data Consumer** | Sử dụng dữ liệu theo quyền và phản hồi vấn đề | Xác nhận usability, báo lỗi và nhu cầu |

Một người có thể kiêm nhiều vai trò ở doanh nghiệp nhỏ, nhưng phải xác định xung đột quyền và kiểm soát bù. Ví dụ người tạo nhà cung cấp không nên tự duyệt thay đổi tài khoản ngân hàng nếu chính sách yêu cầu xác minh độc lập.

### 4.2. Data Owner và Data Steward khác nhau thế nào?

**Data Owner** chịu trách nhiệm cuối cùng về dữ liệu trong domain ở góc độ nghiệp vụ. Owner xác định mục đích, định nghĩa, quyền quyết định, mức chất lượng và rủi ro chấp nhận được.

**Data Steward** biến quyết định đó thành hoạt động hằng ngày: duy trì business rule, kiểm tra yêu cầu, theo dõi lỗi, xác nhận mapping, điều phối xử lý và cập nhật tài liệu.

Ví dụ với domain Supplier:
- Procurement Head có thể là Data Owner.
- Supplier Master Steward thuộc Procurement Operations thực hiện rà soát hồ sơ, kiểm tra trùng và điều phối cập nhật.
- ERP Data Custodian quản lý quyền kỹ thuật, job đồng bộ và audit.
- Finance/Treasury xác nhận các trường liên quan đến thanh toán theo phân tách nhiệm vụ.

### 4.3. Data Governance Council

Hội đồng cần có đại diện của các domain và chức năng liên quan:
- Finance/Accounting.
- Procurement/Supplier Management.
- Sales/Customer Operations.
- Supply Chain/Inventory/Manufacturing.
- HR.
- IT/Data Architecture/Integration.
- Security/Privacy/Legal.
- Internal Control/Risk khi cần.

Nhiệm vụ:
1. Phê duyệt policy và tiêu chuẩn dữ liệu.
2. Xác định Data Owner và phạm vi domain.
3. Giải quyết tranh chấp định nghĩa hoặc quyền sở hữu.
4. Ưu tiên issue chất lượng có ảnh hưởng liên phòng ban.
5. Phê duyệt ngoại lệ trọng yếu và thời hạn khắc phục.
6. Theo dõi KPI, rủi ro, audit finding và tiến độ remediation.
7. Phê duyệt thay đổi lớn về mô hình dữ liệu hoặc system of record.

Hội đồng nên họp theo nhịp phù hợp với quy mô, ví dụ hằng tháng; vấn đề khẩn cấp có cơ chế escalation riêng. Không cần họp toàn hội đồng cho mọi yêu cầu tạo một mã dữ liệu thông thường.

## 5. Xác định domain, system of record và quyền sở hữu

### 5.1. Chia dữ liệu theo domain

Một số domain phổ biến trong ERP:

| Domain | Ví dụ đối tượng | Owner có thể là |
|---|---|---|
| Customer | Khách hàng, địa chỉ giao hàng, nhóm khách hàng | Sales/Customer Operations |
| Supplier | Nhà cung cấp, điều khoản, thông tin thanh toán | Procurement; Finance/Treasury đồng kiểm soát trường nhạy cảm |
| Product/Material | Mã hàng, UOM, nhóm hàng, thuộc tính kỹ thuật | Product/Engineering/Supply Chain |
| Finance | CoA, cost center, profit center, tax code | Finance/Controller |
| Employee | Nhân viên, phòng ban, vị trí | HR |
| Organization | Pháp nhân, site, kho, đơn vị kinh doanh | Corporate/Finance/Operations |
| Asset | Tài sản cố định, vị trí, người quản lý | Finance/Asset Management |
| Project | Mã dự án, hợp đồng, cấu trúc WBS | PMO/Finance |
| Reference | Tiền tệ, quốc gia, đơn vị, mã trạng thái | Domain Owner hoặc Data Governance |

Domain phải được xác định theo đối tượng và trách nhiệm nghiệp vụ, không chỉ theo module ERP. Một supplier có thể được dùng bởi Procurement, AP, Treasury, Quality và WMS nhưng vẫn cần một nguồn chuẩn cho từng thuộc tính.

### 5.2. System of record theo đối tượng và thuộc tính

Không phải lúc nào một hệ thống duy nhất cũng là nguồn chuẩn cho mọi trường. Ví dụ:
- ERP là nguồn chuẩn cho mã supplier và điều khoản mua.
- Treasury hoặc hệ thống xác minh ngân hàng được phê duyệt là nguồn chuẩn cho trạng thái xác minh tài khoản.
- HR là nguồn chuẩn cho hồ sơ nhân viên.
- Identity provider là nguồn chuẩn cho danh tính đăng nhập và trạng thái tài khoản.
- WMS là nguồn chuẩn cho vị trí và trạng thái thao tác kho nếu kiến trúc quy định.
- MES là nguồn chuẩn cho xác nhận công đoạn sản xuất.
- CRM có thể là nơi quản lý lead/prospect, trong khi ERP quản lý customer đã đủ điều kiện giao dịch.

Cần lập ma trận thuộc tính:

| Đối tượng/trường | System of record | Hệ thống consumer | Quyền ghi |
|---|---|---|---|
| Supplier ID | ERP MDM/Supplier master | AP, PO, WMS, BI | Supplier Steward theo approval |
| Supplier bank verification | Hệ thống/quy trình xác minh được duyệt | ERP AP/Treasury | Treasury/Finance độc lập |
| Employee status | HR | ERP, Identity, Payroll | HR Steward |
| Warehouse bin | WMS | ERP inventory, MES | WMS Warehouse Admin theo policy |
| Production confirmation | MES hoặc ERP theo thiết kế | ERP costing, inventory, BI | Production Supervisor |
| GL account | ERP Finance configuration | Reporting/Integration | Finance Owner/authorized admin |

Nếu hai hệ thống đều có thể ghi cùng một trường, phải định nghĩa mastership, hướng đồng bộ, xung đột và cách xử lý. Không để integration ghi đè dữ liệu do người dùng vừa xác nhận mà không có quy tắc.

### 5.3. Ownership phải có phạm vi và người thay thế

Mỗi domain cần ghi:
- Data Owner chính và người thay thế.
- Steward chính, nhóm hỗ trợ và người thay thế.
- Phạm vi pháp nhân/site/module.
- Các thuộc tính nhạy cảm hoặc cần phê duyệt độc lập.
- Quyền tạo, sửa, merge, block và retire.
- SLA, escalation và báo cáo.
- Đơn vị chịu ngân sách và công cụ.

Chức danh chung như “IT phụ trách dữ liệu” chưa đủ. IT có thể quản lý nền tảng nhưng không tự quyết định supplier nào hợp lệ hoặc khách hàng nào được phép giao dịch.

## 6. Bộ chính sách và tiêu chuẩn dữ liệu cần duy trì

Sau dự án, doanh nghiệp cần một bộ policy có chủ sở hữu, phiên bản, ngày hiệu lực và lịch rà soát.

| Policy/standard | Nội dung tối thiểu |
|---|---|
| Data Governance Charter | Mục tiêu, phạm vi, nguyên tắc, vai trò và quyền quyết định |
| Data Ownership Standard | Domain, owner, steward, system of record và người thay thế |
| Data Classification Policy | Public/internal/confidential/restricted hoặc phân loại tương đương |
| Master Data Standard | Quy tắc mã, trường bắt buộc, trùng lặp, trạng thái và hiệu lực |
| Reference Data Standard | Danh mục chuẩn, nguồn, mapping và version |
| Data Quality Standard | Dimension, rule, ngưỡng, đo lường và xử lý lỗi |
| Metadata/Glossary Standard | Định nghĩa thuật ngữ, trường, lineage và catalog |
| Access Control Policy | Role, scope, SoD, cấp quyền, review và thu hồi |
| Data Retention/Disposal | Thời hạn, legal hold, lưu trữ và hủy an toàn |
| Data Sharing/Integration Standard | API, schema, mastership, encryption và consumer |
| Data Change Management | Phê duyệt, impact assessment, migration và rollback |
| Data Incident/Issue Management | Phân loại, SLA, escalation, RCA và remediation |

Mỗi policy cần chỉ rõ:
- Ai sở hữu và ai phê duyệt.
- Đối tượng/phạm vi áp dụng.
- Rule bắt buộc và ngoại lệ được phép.
- Bằng chứng tuân thủ.
- Cách xử lý vi phạm.
- Phiên bản, ngày hiệu lực và lịch review.

Không cần viết policy dài cho mọi trường. Một chuẩn ngắn, rõ, được người dùng áp dụng và có bằng chứng thường hữu ích hơn một tài liệu chi tiết nhưng không ai duy trì.

## 7. Quản lý metadata, catalog, glossary và lineage

### 7.1. Business glossary

Business glossary định nghĩa thuật ngữ theo ngôn ngữ nghiệp vụ. Ví dụ:
- Customer active: khách hàng có trạng thái và điều kiện giao dịch nào?
- Net sales: doanh thu thuần trừ những khoản nào?
- On-time delivery: đo theo ngày hẹn ban đầu hay ngày hẹn đã cập nhật?
- Inventory available: có bao gồm quality hold, reserved hoặc blocked stock không?
- Supplier approved: đã hoàn tất kiểm tra pháp lý, ngân hàng và chất lượng hay chỉ được tạo master?

Một thuật ngữ có thể được hiểu khác nhau giữa Sales, Finance và Operations. Owner phải thống nhất định nghĩa, phạm vi, ngoại lệ và công thức báo cáo.

### 7.2. Data catalog và data dictionary

Catalog giúp người dùng tìm dữ liệu, biết owner, mức nhạy cảm, nguồn và cách sử dụng. Data dictionary mô tả chi tiết cấu trúc:
- Tên bảng/entity/field.
- Định nghĩa nghiệp vụ và kiểu dữ liệu.
- Format, precision, UOM và miền giá trị.
- Required/optional và validation.
- Source of record, owner và steward.
- Sensitivity/classification.
- Relationship và key.
- Consumer, interface và report sử dụng.
- Ngày hiệu lực, version và trạng thái.

Catalog có thể dùng công cụ chuyên dụng, repository nội bộ hoặc tài liệu có kiểm soát. Điều quan trọng là người dùng tìm được thông tin mới nhất và biết ai cập nhật.

### 7.3. Data lineage

Lineage mô tả nguồn gốc và đường đi của dữ liệu:
- Hệ thống nguồn.
- Bước trích xuất/chuẩn hóa.
- Mapping và transformation.
- Kho dữ liệu hoặc bảng đích.
- Báo cáo, dashboard và quy trình sử dụng.

Ví dụ doanh thu trên dashboard BI có thể đi từ invoice/credit note trong ERP, qua mapping tài khoản và loại chứng từ, đến data warehouse rồi công thức net sales. Nếu không có lineage, khi số liệu thay đổi, nhóm hỗ trợ khó xác định lỗi nằm ở chứng từ, mapping, ETL hay công thức báo cáo.

### 7.4. Quản lý metadata khi có thay đổi

Khi thêm field, đổi enum, thay khóa hoặc đổi nguồn chuẩn:
1. Xác định owner và mục đích.
2. Đánh giá consumer, API, report, data warehouse và lịch sử.
3. Cập nhật dictionary/glossary/catalog.
4. Version schema/contract nếu cần.
5. Kiểm thử mapping và backward compatibility.
6. Thông báo và lập kế hoạch chuyển đổi.
7. Cập nhật lineage và ngày hiệu lực.
8. Lưu change ID và phê duyệt.

## 8. Duy trì chất lượng dữ liệu (Data Quality)

### 8.1. Các chiều chất lượng

| Dimension | Câu hỏi | Ví dụ |
|---|---|---|
| Accuracy | Giá trị có đúng với thực tế/nguồn được xác minh không? | Mã số thuế supplier |
| Completeness | Có đủ trường bắt buộc không? | Customer thiếu địa chỉ hóa đơn |
| Validity | Giá trị có đúng format/range/domain không? | Currency code không hợp lệ |
| Consistency | Các hệ thống/trường có nhất quán không? | ERP và WMS khác trạng thái kho |
| Uniqueness | Có bản ghi trùng không? | Hai supplier cùng mã số thuế |
| Timeliness | Dữ liệu được cập nhật đúng thời điểm không? | Nhân viên nghỉ việc nhưng account còn active |
| Integrity | Quan hệ tham chiếu có hợp lệ không? | Invoice tham chiếu PO không tồn tại |
| Conformity | Có tuân thủ chuẩn mã và format không? | UOM viết theo nhiều biến thể |

Không phải mọi dimension có trọng số như nhau trong mọi domain. Supplier bank account cần accuracy và authorization rất cao; mô tả sản phẩm có thể ưu tiên completeness và conformity.

### 8.2. Quy tắc chất lượng phải đo được

Một rule cần:
- Rule ID và mô tả.
- Domain/entity/field.
- Điều kiện đánh giá và logic.
- Severity.
- Ngưỡng đạt.
- Nguồn dữ liệu và thời điểm chạy.
- Owner xử lý.
- SLA và cách đóng issue.
- Ngoại lệ được phê duyệt và ngày hết hạn.

Ví dụ:
- Supplier active phải có tax identifier hoặc căn cứ miễn theo policy.
- Customer có thể xuất hóa đơn phải có thông tin hóa đơn hợp lệ.
- Material active phải có base UOM và conversion hợp lệ.
- Cost center gắn với pháp nhân và còn hiệu lực tại ngày hạch toán.
- Bank account thay đổi phải có xác minh độc lập.
- Reference code phải thuộc danh mục được phê duyệt.

### 8.3. Chất lượng tại điểm nhập và kiểm tra định kỳ

Nên kết hợp:
- **Preventive controls:** validation, mandatory field, duplicate check, format, role và approval ngay lúc nhập.
- **Detective controls:** DQ scan định kỳ, báo cáo ngoại lệ, reconciliation và audit.
- **Corrective controls:** sửa, merge, block, reprocess hoặc bổ sung dữ liệu có owner và evidence.

Chỉ kiểm tra cuối tháng sẽ khiến lỗi tích lũy và lan sang nhiều giao dịch. Chỉ kiểm tra lúc nhập cũng chưa đủ vì dữ liệu có thể trở nên stale hoặc bị thay đổi ở hệ thống khác.

### 8.4. Quản lý issue chất lượng dữ liệu

Một Data Quality Issue nên có:
- Issue ID, ngày phát hiện và nguồn phát hiện.
- Domain, bản ghi, field và hệ thống.
- Mô tả hiện trạng, giá trị thực tế và kỳ vọng.
- Severity, business impact và phạm vi ảnh hưởng.
- Owner, steward và nhóm hỗ trợ.
- Root cause và corrective action.
- Workaround/containment được phê duyệt.
- SLA, due date và escalation.
- Bằng chứng sửa, kết quả kiểm tra lại và ngày đóng.

Không chỉ sửa từng bản ghi. Nếu cùng lỗi xuất hiện lặp lại, cần tìm nguyên nhân ở form, interface, mastership, training hoặc policy.

## 9. Quy trình vòng đời dữ liệu chủ

### 9.1. Các trạng thái cơ bản

Một master record có thể đi qua:
1. Requested.
2. Draft/Incomplete.
3. Pending Validation.
4. Pending Approval.
5. Active/Approved.
6. Blocked/On Hold.
7. Inactive/Expired.
8. Merged/Retired/Archived.

Tên trạng thái tùy ERP. Cần phân biệt trạng thái nghiệp vụ với trạng thái kỹ thuật và khả năng sử dụng. Ví dụ supplier bị block thanh toán nhưng vẫn cần tồn tại để tra cứu hóa đơn lịch sử.

### 9.2. Quy trình tạo mới

1. Người yêu cầu gửi form và mục đích sử dụng.
2. Hệ thống xác thực actor và phạm vi pháp nhân.
3. Steward kiểm tra trường bắt buộc, format và chứng từ.
4. Chạy duplicate check theo khóa và thuộc tính phù hợp.
5. Xác minh thông tin đặc biệt theo domain, ví dụ ngân hàng hoặc pháp lý.
6. Owner/approver phê duyệt theo thẩm quyền.
7. Custodian hoặc hệ thống tạo bản ghi theo quyền.
8. Gửi sự kiện đến consumer theo contract.
9. Đối soát trạng thái đồng bộ.
10. Cập nhật catalog, audit và thông báo người yêu cầu.

### 9.3. Quy trình sửa đổi

Thay đổi phải ghi:
- Field nào thay đổi và giá trị trước/sau.
- Lý do và tài liệu chứng minh.
- Người yêu cầu, người duyệt và người thực hiện.
- Ngày hiệu lực và phạm vi.
- Giao dịch đang mở bị ảnh hưởng.
- Hệ thống consumer cần đồng bộ.
- Cách xử lý nếu đồng bộ thất bại.

Không cho sửa trực tiếp những trường nhạy cảm như tài khoản ngân hàng, mã số thuế hoặc legal entity mà không có xác minh độc lập và audit theo policy.

### 9.4. Hợp nhất và xử lý bản ghi trùng

Trước khi merge:
- Xác định bản ghi chuẩn (survivor).
- Kiểm tra giao dịch, hợp đồng, số dư và tham chiếu.
- Xác định field nào được giữ từ bản ghi nào.
- Đánh giá ảnh hưởng tới hệ thống tích hợp, báo cáo và lịch sử.
- Lập mapping old ID → surviving ID.
- Phê duyệt theo owner.
- Thực hiện merge hoặc block/retire theo khả năng ERP.
- Kiểm tra consumer và báo cáo sau merge.

Không xóa bản ghi trùng nếu nó đã được tham chiếu trong chứng từ lịch sử. Có thể cần giữ alias, cross-reference hoặc trạng thái merged để truy vết.

### 9.5. Khóa, ngừng sử dụng và lưu trữ

Phân biệt:
- **Block:** tạm thời không cho một hoặc nhiều nghiệp vụ sử dụng.
- **Deactivate:** không cho tạo giao dịch mới theo quy tắc.
- **Expire:** hết hiệu lực theo ngày.
- **Retire:** ngừng dùng về mặt quản trị.
- **Archive:** chuyển sang lưu trữ theo chính sách.
- **Delete:** xóa dữ liệu khi có cơ sở, quyền và điều kiện cho phép.

Không dùng delete để giải quyết dữ liệu trùng nếu việc đó làm mất lịch sử kế toán, audit hoặc nghĩa vụ lưu trữ. Việc xóa phải được Legal/Privacy/Records Management xác nhận khi liên quan đến dữ liệu thuộc diện lưu giữ.

## 10. Quản trị reference data và mã dùng chung

Reference data gồm tiền tệ, quốc gia, tỉnh/thành, đơn vị tính, loại chứng từ, phương thức thanh toán, trạng thái, mã thuế và danh mục dùng chung khác.

Cần quy định:
- Nguồn chuẩn và người phê duyệt.
- Mã chuẩn, mô tả và ngôn ngữ.
- Ngày hiệu lực, trạng thái và version.
- Mapping giữa ERP và hệ thống ngoài.
- Quy tắc thêm giá trị mới và ngừng giá trị cũ.
- Tác động đến báo cáo, interface và dữ liệu lịch sử.

Không tự thêm một enum mới trong một hệ thống mà không thông báo consumer. Ví dụ ERP gửi trạng thái mới APPROVED_WITH_EXCEPTION nhưng WMS chỉ hiểu APPROVED/REJECTED có thể làm interface lỗi hoặc xử lý sai.

## 11. Duy trì mapping và tích hợp dữ liệu

### 11.1. Interface inventory

Mỗi interface cần catalog:
- Interface ID, business purpose và owner hai phía.
- Producer, consumer và system of record.
- API/file/event/batch và schema version.
- Field mapping, transformation và code conversion.
- Tần suất, volume, SLA và cutoff.
- Authentication, authorization, encryption và secret owner.
- Retry, timeout, idempotency, ordering và dead-letter handling.
- Monitoring, alert, log và reconciliation.
- Dependency, release window và support contact.

### 11.2. Quản lý mapping

Một mapping nên lưu:
- Source field/code.
- Target field/code.
- Transformation/default rule được phê duyệt.
- Effective from/to.
- Owner và approver.
- Version và change ID.
- Trường hợp không mapping hoặc mapping nhiều-một.
- Test evidence và consumer bị ảnh hưởng.

Không duy trì mapping quan trọng chỉ trong file cá nhân hoặc script không có version. Nếu cần workaround tạm thời, phải có owner, hạn hết hiệu lực và kế hoạch loại bỏ.

### 11.3. Đối soát vận hành

Định kỳ đối chiếu:
- Số lượng bản ghi gửi và nhận.
- Số bản ghi lỗi, retry, dead-letter và thời gian tồn đọng.
- Tổng số tiền/số lượng nếu interface mang giá trị nghiệp vụ.
- Trạng thái cuối cùng ở hai hệ thống.
- Bản ghi bị bỏ qua do validation.
- Thay đổi schema hoặc mapping chưa được consumer áp dụng.

Transport success không đồng nghĩa business success. Một API trả HTTP 200 có thể chỉ xác nhận đã nhận message; cần kiểm tra trạng thái giao dịch và reconciliation.

## 12. Quyền truy cập, bảo mật và dữ liệu nhạy cảm

### 12.1. Phân loại dữ liệu

Tổ chức có thể dùng các mức như:
- Public.
- Internal.
- Confidential.
- Restricted/Sensitive.

Tên mức phải được đồng bộ với chính sách an toàn thông tin. Phân loại theo dữ liệu thực tế, ví dụ thông tin nhân viên, tài khoản ngân hàng, dữ liệu khách hàng, giá mua, hợp đồng và thông tin tài chính.

### 12.2. Nguyên tắc cấp quyền

- Least privilege: chỉ cấp quyền cần cho nhiệm vụ.
- Need-to-know: chỉ xem dữ liệu cần thiết.
- Role-based và scope-based: giới hạn theo vai trò, pháp nhân, site và record.
- Segregation of Duties: tách tạo, sửa, duyệt và thực hiện khi cần.
- Time-bound access: quyền tạm thời có ngày hết hạn.
- Periodic review: rà quyền theo lịch và khi thay đổi công việc.
- Emergency access: có phê duyệt, log và hậu kiểm.

### 12.3. Joiner–Mover–Leaver

Khi nhân sự:
- **Joiner:** tạo tài khoản theo vai trò, đào tạo và phê duyệt quyền.
- **Mover:** rà soát quyền cũ, cấp quyền mới và thu hồi quyền không còn cần.
- **Leaver:** khóa tài khoản, thu hồi token/service access, chuyển ownership và bảo toàn dữ liệu công việc.

Không chỉ rà user account. Cần rà service account, API credential, shared mailbox, scheduled job, tài khoản vendor và quyền truy cập data catalog/warehouse.

### 12.4. Audit và sự cố dữ liệu

Theo dõi:
- Ai truy cập hoặc thay đổi dữ liệu nào.
- Trường trước/sau và thời điểm.
- Lý do, ticket và approval.
- Export/download và chia sẻ ra ngoài.
- Thay đổi quyền hoặc truy cập đặc quyền.
- Tích hợp ghi/đọc dữ liệu theo service account.
- Các lần sửa trực tiếp production hoặc thao tác khẩn cấp.

Khi có sự cố, cần containment, bảo toàn bằng chứng, xác định phạm vi, đánh giá tác động, thông báo theo chính sách và khắc phục nguyên nhân. Không tự ý xóa log hoặc chỉnh dữ liệu để làm báo cáo sạch.

## 13. Retention, archival và data lifecycle

Dữ liệu cần được quản lý từ lúc tạo đến khi hết mục đích sử dụng:
1. Create/collect.
2. Validate/enrich.
3. Use/share.
4. Update/correct.
5. Retain/archive.
6. Dispose/delete khi đủ điều kiện.

Retention schedule phải xác định:
- Loại dữ liệu/hồ sơ.
- Mục đích và căn cứ lưu.
- Thời hạn và thời điểm bắt đầu tính.
- Nơi lưu và định dạng.
- Owner và quyền truy cập.
- Legal hold hoặc điều kiện tạm dừng xóa.
- Cách hủy và bằng chứng hủy.
- Bản sao, backup, log và dữ liệu trong hệ thống consumer.

Không tự đặt một thời hạn chung cho mọi dữ liệu ERP. Hồ sơ kế toán, hợp đồng, dữ liệu nhân viên, dữ liệu khách hàng và log kỹ thuật có yêu cầu khác nhau. Legal, Privacy và Records Management cần xác nhận retention schedule trước khi thực hiện archival/deletion.

### 13.1. Phân biệt archive và delete

Archive giữ dữ liệu trong trạng thái truy cập hạn chế để tra cứu/đáp ứng nghĩa vụ; delete loại bỏ dữ liệu theo quy trình được phép. Một số dữ liệu cần pseudonymization hoặc anonymization thay vì xóa hoàn toàn; cách làm phải được Legal/Privacy xác nhận và không phá vỡ tính toàn vẹn của hồ sơ cần lưu.

### 13.2. Backup không thay thế retention

Backup phục vụ phục hồi hệ thống; archive phục vụ lưu giữ và tra cứu theo chính sách. Backup có thể ghi đè theo chu kỳ và không nhất thiết đáp ứng yêu cầu truy xuất hồ sơ. Không dùng việc “đã có backup” làm bằng chứng rằng dữ liệu được lưu trữ đúng hạn.

## 14. Quản lý thay đổi dữ liệu và mô hình

### 14.1. Các loại thay đổi

- Thêm/sửa trường master data.
- Đổi format, precision, UOM hoặc validation.
- Thay hierarchy, code list hoặc trạng thái.
- Đổi system of record.
- Thay schema/API/event.
- Đổi mapping hoặc transformation.
- Thay công thức báo cáo hoặc data model.
- Thay retention, classification hoặc access policy.

### 14.2. Change lifecycle

1. Ghi Change ID, requester, mục tiêu và phạm vi.
2. Xác định owner và loại thay đổi.
3. Impact assessment trên domain, quy trình, consumer, report, quyền và lịch sử.
4. Đánh giá migration/backward compatibility và giao dịch đang mở.
5. Thiết kế phương án, test và kế hoạch chuyển đổi.
6. Phê duyệt bởi owner/architecture/security theo phạm vi.
7. Thực hiện trong môi trường kiểm soát.
8. Kiểm thử schema, DQ, integration, access và report.
9. Deploy theo release plan.
10. Reconcile và cập nhật catalog/lineage/SOP.
11. Theo dõi hậu kiểm và đóng change.

### 14.3. Thay đổi breaking

Nếu đổi kiểu field, khóa, enum hoặc semantics:
- Version contract.
- Thông báo consumer và thời gian chuyển đổi.
- Hỗ trợ song song trong giai đoạn tương thích nếu cần.
- Đo consumer còn dùng version cũ.
- Chặn cutover khi consumer trọng yếu chưa sẵn sàng.
- Lưu mapping và kế hoạch deprecation.

Không đổi một field từ integer sang string hoặc thay nghĩa một trạng thái mà không đánh giá ETL, BI, API và báo cáo lịch sử.

## 15. Xử lý dữ liệu migration còn ngoại lệ sau go-live

### 15.1. Lập exception register

Mỗi ngoại lệ cần:
- Exception ID và source system.
- Domain, record ID, field và loại lỗi.
- Số lượng/giá trị giao dịch bị ảnh hưởng.
- Mức độ trọng yếu và rủi ro.
- Owner và steward.
- Workaround đã được phê duyệt.
- Due date và SLA.
- Root cause, remediation và evidence.
- Điều kiện đóng và người xác nhận.

### 15.2. Phân loại ngoại lệ

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Critical | Sai legal entity, bank account, CoA hoặc số dư trọng yếu | Containment, xác minh độc lập và ưu tiên xử lý ngay |
| High | Supplier/customer duplicate ảnh hưởng giao dịch đang mở | Owner xử lý, kiểm tra consumer và reconciliation |
| Medium | Thiếu thuộc tính báo cáo nhưng giao dịch vẫn hợp lệ | Lập kế hoạch bổ sung và theo dõi SLA |
| Low | Mô tả chưa chuẩn, alias hoặc format ít ảnh hưởng | Batch cleanup theo lịch và kiểm tra mẫu |

Mức severity phải dựa trên ảnh hưởng và chính sách tổ chức, không chỉ dựa vào số lượng bản ghi lỗi.

### 15.3. Không đóng issue chỉ vì đã sửa dữ liệu nguồn

Sau remediation phải kiểm tra:
- ERP master/transaction record.
- Hệ thống consumer và cache.
- Báo cáo/warehouse.
- Giao dịch mở đã dùng giá trị cũ.
- Mapping, rule và quy trình gây ra lỗi.
- Audit và evidence.

Nếu không sửa nguyên nhân, lỗi có thể xuất hiện lại ở lần đồng bộ tiếp theo.

## 16. Quy trình vận hành thường xuyên

### 16.1. Nhịp hoạt động

| Nhịp | Công việc | Owner điển hình |
|---|---|---|
| Hằng ngày | Review request, duplicate, DQ exception, integration queue | Data Steward/Data Operations |
| Hằng tuần | Phân tích lỗi lặp, SLA breach, backlog và mapping issue | Domain Owner + Steward |
| Hằng tháng | Dashboard DQ, KPI, quyền ngoại lệ, issue trọng yếu | Data Governance Office/Council |
| Hằng quý | Rà owner, role, policy, reference data và consumer | Council, Security, Process Owner |
| Hằng năm | Review retention, classification, architecture và operating model | Executive Sponsor, Legal, IT, Domain Owner |

Lịch có thể điều chỉnh theo volume và rủi ro. Dữ liệu tài chính hoặc thanh toán có thể cần kiểm soát theo từng giao dịch; catalog ít thay đổi có thể rà theo quý.

### 16.2. Quy trình tiếp nhận yêu cầu

Một cổng yêu cầu tập trung nên thu thập:
- Loại yêu cầu: create, update, merge, block, retire, access hoặc correction.
- Domain và record liên quan.
- Người yêu cầu, pháp nhân và mục đích.
- Trường thay đổi, giá trị hiện tại/mới.
- Bằng chứng đính kèm.
- Ngày hiệu lực và mức khẩn.
- Consumer hoặc quy trình bị ảnh hưởng.

Sau đó hệ thống định tuyến theo domain, kiểm tra đầy đủ, chạy duplicate/DQ và xin phê duyệt đúng vai trò. Yêu cầu không đủ thông tin chuyển Pending Information; không xử lý qua email cá nhân mà không tạo audit record.

### 16.3. SLA và escalation

Ví dụ SLA tham khảo, cần điều chỉnh theo volume, rủi ro và nguồn lực:

| Mức | Ví dụ | Mục tiêu phản hồi/ xử lý |
|---|---|---|
| P1 Critical | Sai bank account, legal entity, dữ liệu có nguy cơ gây thanh toán sai | Tiếp nhận ngay theo quy trình incident; containment trước, thời gian khắc phục do policy quy định |
| P2 High | Lỗi master làm dừng quy trình mua/bán hoặc nhiều đơn vị | Ưu tiên trong ngày làm việc hoặc SLA đã cam kết |
| P3 Normal | Tạo/sửa master thông thường đủ hồ sơ | Theo hàng đợi và SLA domain đã công bố |
| P4 Low | Cập nhật mô tả, alias hoặc yêu cầu cải thiện catalog | Theo lịch xử lý định kỳ |

Không đưa ra một cam kết thời gian chung nếu chưa biết giờ hỗ trợ, khối lượng và năng lực. SLA phải có start/stop condition, trạng thái chờ người yêu cầu, giờ làm việc và cách xử lý escalation.

## 17. Đào tạo, tài liệu và duy trì năng lực

### 17.1. Đào tạo theo vai trò

- **Data Owner:** policy, quyền quyết định, KPI, risk acceptance và escalation.
- **Data Steward:** domain rule, duplicate, DQ, workflow, exception và audit.
- **Data Custodian/IT:** quyền kỹ thuật, backup, integration, monitoring và incident.
- **Process Owner/Key User:** điểm nhập dữ liệu, quy tắc nghiệp vụ và tác động downstream.
- **End User:** cách yêu cầu, sửa lỗi, bảo vệ dữ liệu và nhận biết ngoại lệ.
- **Security/Privacy:** classification, access review, incident và retention.

Đào tạo cần gắn với thao tác thực tế trong ERP, có bài tập và cách đánh giá. Không chỉ gửi slide bàn giao rồi coi là hoàn tất.

### 17.2. Knowledge base và runbook

Bộ tài liệu BAU tối thiểu:
- Data Governance Charter và policy.
- Domain inventory, owner/steward register.
- Business glossary, catalog và data dictionary.
- Master/reference data standard.
- DQ rule catalog, dashboard và issue workflow.
- Interface inventory, mapping và lineage.
- Access matrix, SoD và quy trình cấp/thu hồi quyền.
- Retention schedule và quy trình archival/disposal.
- Exception register từ migration.
- Change log và architecture decision records.
- SOP, runbook, support contact và escalation.
- Training material, FAQ và known issues.

Mỗi tài liệu phải có owner, version, ngày cập nhật và nơi lưu chính thức. Tài liệu lỗi thời cần được retire hoặc thay thế, tránh tồn tại nhiều bản hướng dẫn khác nhau.

### 17.3. Kế hoạch kế nhiệm

Mỗi vai trò trọng yếu cần:
- Người chính và người dự phòng.
- Quyền truy cập được cấp đúng mức.
- Hướng dẫn công việc và tình huống xử lý.
- Bằng chứng đã đào tạo.
- Lịch bàn giao khi nghỉ phép/chuyển vị trí.
- Cách thu hồi quyền người cũ và chuyển ownership.

Không để một cá nhân duy nhất nắm logic mapping, script hoặc quy trình sửa dữ liệu mà không có tài liệu và người thay thế.

## 18. KPI và dashboard quản trị dữ liệu

### 18.1. KPI cốt lõi

| KPI | Công thức/định nghĩa | Ý nghĩa |
|---|---|---|
| Mandatory completeness | Bản ghi đủ trường bắt buộc / tổng bản ghi trong scope | Mức đầy đủ |
| Validity rate | Giá trị đạt rule / tổng giá trị được kiểm tra | Mức hợp lệ |
| Duplicate rate | Bản ghi trùng xác nhận / tổng bản ghi | Mức duy nhất |
| Accuracy defect rate | Giá trị sai đã xác minh / tổng giá trị kiểm tra | Độ chính xác |
| DQ issue aging | Thời gian issue chưa đóng | Khả năng xử lý |
| SLA attainment | Issue đóng trong SLA / issue đến hạn | Hiệu quả vận hành |
| Master request lead time | Thời gian từ hồ sơ đủ đến hoàn tất | Trải nghiệm người dùng |
| Integration failure rate | Message lỗi / tổng message | Độ tin cậy tích hợp |
| Reconciliation exception | Số lượng/giá trị chênh chưa giải thích | Tính nhất quán |
| Ownership coverage | Domain/entity có owner và steward / tổng domain/entity trọng yếu | Mức bao phủ trách nhiệm |
| Catalog coverage | Dataset trọng yếu có metadata/owner/lineage / tổng dataset trọng yếu | Khả năng tìm và hiểu dữ liệu |
| Access review completion | Quyền được rà đúng hạn / quyền đến hạn | Kiểm soát truy cập |
| Exception closure rate | Migration exception đóng đúng điều kiện / tổng exception đến hạn | Mức hoàn tất chuyển đổi |

### 18.2. Định nghĩa KPI phải nhất quán

Mỗi KPI cần ghi:
- Công thức tử số/mẫu số.
- Population và filter.
- Thời điểm chụp dữ liệu.
- Nguồn và owner.
- Mục tiêu, ngưỡng cảnh báo và xu hướng.
- Quy tắc xử lý null/duplicate/out-of-scope.
- Tần suất và người review.

Ví dụ completeness có thể cao giả tạo nếu loại các bản ghi thiếu ra khỏi mẫu số. Cần cố định population để so sánh qua thời gian.

### 18.3. Dashboard theo domain và mức rủi ro

Dashboard nên cho biết:
- DQ trend theo domain và dimension.
- Top issue theo business impact.
- Backlog, aging và SLA breach.
- Owner/steward chưa được chỉ định.
- Duplicate và merge pending.
- Interface failure và reconciliation gap.
- Exception migration còn mở.
- Access review quá hạn.
- Policy/standard sắp hết hạn review.
- Consumer/report bị ảnh hưởng.

Không chỉ trình bày một điểm chất lượng tổng. Một domain đạt 98% completeness nhưng có lỗi bank account trọng yếu vẫn cần được cảnh báo riêng.

## 19. Kế hoạch chuyển giao 30/60/90 ngày sau go-live

### 19.1. Ngày 0–30: ổn định và nhận ownership

Mục tiêu là bảo đảm hoạt động không bị gián đoạn khi nhóm dự án rút dần.

- Xác nhận Data Owner, Steward, Custodian và người thay thế.
- Chuyển giao quyền truy cập, dashboard, job, catalog và runbook.
- Chốt exception register, migration issue và workaround.
- Thiết lập kênh yêu cầu và incident/escalation.
- Chạy DQ baseline trên domain trọng yếu.
- Rà service account, quyền vendor và quyền tạm thời của nhóm dự án.
- Đối soát các interface và báo cáo trọng yếu.
- Tổ chức shadowing: đội BAU quan sát nhóm dự án xử lý yêu cầu thực.
- Xác nhận lịch họp và KPI đầu tiên.

**Exit criteria:** owner/steward đã nhận việc; yêu cầu mới có nơi tiếp nhận; issue trọng yếu có containment và owner; quyền hỗ trợ rõ; dashboard và runbook truy cập được.

### 19.2. Ngày 31–60: đội BAU tự vận hành có giám sát

- BAU tự xử lý yêu cầu tạo/sửa master theo SOP.
- Steward tự chạy và review DQ rules.
- Thực hành duplicate, merge, block và xử lý dữ liệu sai.
- Theo dõi mapping/interface và reconciliation.
- Rà quyền theo role và phạm vi pháp nhân.
- Cập nhật glossary, catalog và lineage từ thay đổi thực tế.
- Tổ chức review KPI và backlog với domain owner.
- Chuyển dần tri thức từ SI/consultant sang đội nội bộ.
- Kiểm tra năng lực người thay thế.

**Exit criteria:** phần lớn yêu cầu thường xuyên được BAU xử lý; SLA có số liệu; issue lặp có RCA; không còn phụ thuộc vào một cá nhân dự án để chạy quy trình chuẩn.

### 19.3. Ngày 61–90: tối ưu và xác nhận BAU

- Rà policy, SLA và ngưỡng DQ dựa trên số liệu thực.
- Ưu tiên xử lý root cause thay vì chỉ sửa record.
- Đóng hoặc có kế hoạch được duyệt cho migration exception còn lại.
- Hoàn thiện access review, retention và change calendar.
- Kiểm thử quy trình incident và phục hồi.
- Đánh giá chi phí công cụ, license và nguồn lực.
- Xác nhận hợp đồng hỗ trợ SI/vendor và ranh giới L1/L2/L3.
- Hội đồng governance phê duyệt báo cáo chuyển giao.
- Lập roadmap cải thiện tiếp theo.

**Exit criteria:** mô hình trách nhiệm hoạt động; KPI được review; tài liệu có owner; exception còn lại có risk acceptance/due date; BAU chứng minh được khả năng vận hành độc lập theo phạm vi đã cam kết.

## 20. Ví dụ thực hành: duy trì quản trị Supplier Master sau dự án

### 20.1. Bối cảnh

Một doanh nghiệp đã go-live ERP cho mua hàng, AP và thanh toán. Trong dự án, nhóm triển khai đã:
- Chuẩn hóa supplier code và thông tin pháp lý.
- Nạp supplier master từ hai hệ thống cũ.
- Thiết lập workflow tạo/sửa nhà cung cấp.
- Mapping supplier ID sang WMS và hệ thống hóa đơn điện tử.
- Rà soát bản ghi trùng và một số ngoại lệ chưa đủ hồ sơ.

Sau khi dự án kết thúc, Procurement tiếp tục nhận yêu cầu tạo supplier mới; Finance/Treasury cần kiểm soát tài khoản ngân hàng; AP cần chặn hóa đơn từ supplier bị block; IT quản lý interface và quyền kỹ thuật.

### 20.2. Thiết kế ownership

| Thành phần | Trách nhiệm |
|---|---|
| Procurement Head | Data Owner của Supplier Master |
| Supplier Data Steward | Kiểm tra hồ sơ, duplicate, trạng thái và yêu cầu thay đổi |
| Treasury/Finance | Xác minh tài khoản ngân hàng theo quy trình độc lập |
| AP Process Owner | Xác nhận trạng thái supplier có được dùng cho giao dịch AP không |
| ERP Data Custodian | Quản lý role, audit, integration job và kỹ thuật |
| Security/Internal Control | Rà SoD, quyền đặc biệt và dấu hiệu bất thường |
| Integration Owner | Đối soát supplier ID giữa ERP, WMS và hệ thống liên quan |

### 20.3. Quy trình tạo supplier mới

1. Requester gửi yêu cầu qua cổng dữ liệu, chọn pháp nhân và mục đích giao dịch.
2. Steward kiểm tra trường bắt buộc, chứng từ pháp lý và duplicate theo mã số thuế/tên/địa chỉ.
3. Procurement Owner hoặc người được ủy quyền duyệt thông tin nghiệp vụ.
4. Treasury xác minh tài khoản ngân hàng qua kênh độc lập theo policy.
5. ERP tạo supplier ở trạng thái phù hợp; quyền thanh toán có thể được quản lý riêng.
6. Integration gửi supplier ID đến WMS và hệ thống liên quan.
7. Owner kiểm tra kết quả đồng bộ và báo cáo lỗi.
8. Steward đóng yêu cầu, cập nhật catalog và audit.

### 20.4. Quy trình thay đổi tài khoản ngân hàng

- Không dùng email hoặc ghi chú trong hóa đơn làm căn cứ duy nhất.
- Yêu cầu phải tham chiếu supplier ID và có bằng chứng.
- Xác minh thay đổi qua kênh độc lập được phê duyệt.
- Người tạo yêu cầu và người xác minh/duyệt phải độc lập theo SoD.
- Cập nhật ngày hiệu lực và lịch sử trước/sau.
- Kiểm tra payment proposal đang mở và giao dịch chưa thanh toán.
- Thông báo consumer liên quan và xác nhận đồng bộ.
- Tăng cường giám sát giao dịch đầu tiên sau thay đổi theo policy.

### 20.5. Duy trì chất lượng và KPI

Các rule có thể gồm:
- Supplier active phải có mã duy nhất.
- Mã số thuế không được trùng trong phạm vi policy, trừ ngoại lệ có căn cứ.
- Supplier dùng cho thanh toán phải có bank verification hợp lệ.
- Supplier bị block không được nhận giao dịch mới thuộc phạm vi bị chặn.
- Thông tin pháp lý và địa chỉ hóa đơn phải có owner.
- Supplier ID gửi sang WMS phải tồn tại và đúng mapping.

Dashboard theo dõi duplicate rate, hồ sơ chờ duyệt, thời gian tạo mới, bank change exception, supplier block mismatch và interface failure. Lỗi tài khoản ngân hàng hoặc supplier bị block nhưng vẫn được thanh toán phải được xử lý như issue trọng yếu theo incident process.

## 21. Bài tập thực hành và hướng dẫn tự đối chiếu

### 21.1. Đề bài

Sau go-live ERP ba tháng, doanh nghiệp phát hiện:
1. Một supplier có hai mã do hai đơn vị tạo riêng.
2. Một nhân viên đã chuyển phòng nhưng vẫn giữ quyền sửa customer master.
3. WMS nhận supplier code mới nhưng ERP chưa nhận được ACK.
4. Báo cáo doanh thu của Sales và Finance khác nhau do hai định nghĩa net sales.
5. Một số migration exception thiếu owner và đã quá hạn.
6. Data Steward nghỉ việc, chưa có người thay thế.

**Yêu cầu:**
- Phân loại domain, severity và tác động.
- Chỉ định Data Owner, Steward, Custodian và chức năng cần phối hợp.
- Đề xuất containment và remediation cho từng vấn đề.
- Xác định dữ liệu/tài liệu cần cập nhật.
- Nêu KPI và exit criteria để xác nhận issue đã đóng.
- Lập ưu tiên xử lý trong 30 ngày đầu.

### 21.2. Gợi ý đáp án

| Vấn đề | Xử lý chính | Owner/đơn vị phối hợp |
|---|---|---|
| Supplier trùng mã | Hold giao dịch mới nếu cần, xác định survivor, kiểm tra PO/AP/history, merge hoặc retire có mapping | Procurement Owner/Steward, AP, WMS, Finance |
| Nhân viên chuyển phòng còn quyền | Revoke quyền không còn cần, rà audit từ ngày chuyển, xác nhận quyền mới | HR Owner, Security, ERP Custodian, Manager |
| WMS chưa ACK | Tra transaction/event ID, kiểm tra ERP và WMS state, retry có kiểm soát và reconcile | Integration Owner, WMS/ERP Operations |
| Net sales khác định nghĩa | Thống nhất business glossary, công thức, nguồn, thời điểm và owner; version báo cáo | Finance Data Owner, Sales, BI |
| Migration exception quá hạn | Severity, owner, containment, due date mới được duyệt và escalation | Domain Owner, Data Governance Office |
| Steward nghỉ việc | Chỉ định người thay, chuyển quyền, backlog, tài liệu và đào tạo | Data Owner, HR, IT Security |

**Ưu tiên:** lỗi quyền và supplier có thể gây thanh toán/giao dịch sai cần containment ngay; lỗi tích hợp cần xác minh trạng thái trước retry; định nghĩa net sales cần giải quyết qua owner hai domain; migration exception cần phân loại theo ảnh hưởng; khoảng trống Steward phải được lấp bằng người thay thế và bàn giao backlog.

Không đóng supplier duplicate chỉ bằng cách xóa một mã. Phải kiểm tra giao dịch, hợp đồng, số dư, invoice, payment, WMS và mapping. Không coi HTTP ACK thiếu là bằng chứng WMS chưa nhận message; tra cứu transaction trước khi gửi lại.

## 22. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Xem governance là phần việc của dự án | Quy tắc mất owner sau go-live | Thiết lập BAU operating model và ngân sách trước project closure |
| Giao toàn bộ trách nhiệm cho IT | Thiếu quyết định nghiệp vụ và chất lượng | Data Owner thuộc business; IT là custodian/enablement |
| Không có người thay thế | Quy trình dừng khi steward nghỉ việc | Deputy, runbook và kế hoạch kế nhiệm |
| Không phân biệt system of record theo field | Dữ liệu bị ghi đè giữa hệ thống | Ma trận source, quyền ghi và conflict resolution |
| Chỉ sửa bản ghi, không sửa nguyên nhân | Lỗi lặp lại qua form/interface | RCA, corrective action và preventive control |
| Giữ ngoại lệ migration không thời hạn | Dữ liệu chưa rõ nguồn trở thành bình thường | Exception register, owner, due date và risk acceptance |
| Dùng email cá nhân làm workflow | Thiếu audit, SLA và khả năng truy vết | Cổng yêu cầu và ticket có trạng thái |
| Không duy trì catalog/glossary | Báo cáo khác định nghĩa, khó tìm dữ liệu | Owner và lịch review metadata |
| Rà quyền chỉ một lần khi go-live | Quyền cũ tồn tại sau thay đổi nhân sự | Joiner-Mover-Leaver và periodic access review |
| Không version mapping/schema | Interface và báo cáo hỏng khi thay đổi | Change control, compatibility và regression |
| Đánh giá bằng điểm DQ tổng | Lỗi trọng yếu bị che bởi trường ít quan trọng | KPI theo domain, dimension và severity |
| Coi backup là archive | Không đáp ứng nhu cầu lưu hồ sơ và truy xuất | Retention schedule và archive process riêng |
| Đóng issue khi dữ liệu nguồn đã sửa | Consumer/report vẫn giữ giá trị cũ | Reconcile toàn bộ downstream và giao dịch mở |
| Chỉ bàn giao tài liệu | Đội BAU không biết thực hiện | Shadowing, thực hành, sign-off năng lực và người thay |

## 23. Checklist nghiệm thu năng lực quản trị dữ liệu BAU

- [ ] Data Governance Charter có sponsor, phạm vi, nguyên tắc và cơ chế quyết định.
- [ ] Mỗi domain trọng yếu có Data Owner, Steward, Custodian và người thay thế.
- [ ] Có domain inventory và ma trận system of record theo đối tượng/thuộc tính.
- [ ] Quyền tạo, sửa, merge, block, retire và approve được xác định.
- [ ] Data classification và access policy được áp dụng.
- [ ] Business glossary, catalog, dictionary và lineage có owner/version.
- [ ] Master/reference data lifecycle có workflow và audit.
- [ ] Data quality rules có ID, severity, owner, ngưỡng và lịch chạy.
- [ ] DQ issue có ticket, root cause, SLA, remediation và evidence.
- [ ] Interface inventory, mapping, schema version và reconciliation được bàn giao.
- [ ] Migration exception có owner, severity, workaround, due date và risk acceptance.
- [ ] Quyền user/service account được rà soát; JML và SoD hoạt động.
- [ ] Retention, archive, legal hold và disposal được Legal/Privacy xác nhận.
- [ ] Data change management có impact assessment, approval, test và release.
- [ ] Có lịch vận hành hằng ngày/tuần/tháng/quý và cơ chế escalation.
- [ ] SLA có start/stop condition, giờ hỗ trợ và trạng thái chờ.
- [ ] SOP, runbook, knowledge base và training theo vai trò được bàn giao.
- [ ] Có người dự phòng và kế hoạch kế nhiệm cho vai trò trọng yếu.
- [ ] KPI có công thức, nguồn, baseline, mục tiêu và owner.
- [ ] Kế hoạch 30/60/90 ngày có exit criteria và người ký xác nhận.
- [ ] Đội BAU đã thực hành xử lý yêu cầu, issue, access review và integration failure.
- [ ] Ngân sách, công cụ, license và hỗ trợ SI/vendor sau dự án đã rõ.

**Ghi nhớ:** Dự án ERP có thể làm sạch và chuyển dữ liệu một lần, nhưng chất lượng dữ liệu phải được duy trì mỗi ngày. Data Owner chịu trách nhiệm nghiệp vụ; Data Steward giữ kỷ luật domain; Data Custodian bảo đảm nền tảng và kiểm soát kỹ thuật; Data Governance Council giải quyết chính sách và ưu tiên. Khi quyền sở hữu, quy trình, metadata, chất lượng, bảo mật và KPI được đưa vào hoạt động BAU, dữ liệu tiếp tục đáng tin cậy sau khi nhóm dự án kết thúc.
