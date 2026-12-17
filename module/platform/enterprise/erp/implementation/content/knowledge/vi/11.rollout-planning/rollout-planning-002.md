# Xác định template dùng chung và phạm vi địa phương hóa

## 1. Mục tiêu và vị trí trong kế hoạch rollout ERP

Khi một tập đoàn triển khai ERP cho nhiều pháp nhân, chi nhánh hoặc quốc gia, câu hỏi quan trọng không chỉ là “dùng cùng một phần mềm hay không”. Dự án phải quyết định **quy trình, dữ liệu, cấu hình, kiểm soát và báo cáo nào sẽ dùng chung**, phần nào cần thay đổi theo địa phương, ai có quyền chấp thuận ngoại lệ và làm thế nào để các đơn vị nhận được cùng một phiên bản nền tảng đã được kiểm chứng.

**Template dùng chung (global template)** là bộ thiết kế quy trình, cấu hình, dữ liệu chuẩn, vai trò, tích hợp, báo cáo, kiểm soát và tài liệu được tổ chức thống nhất để tái sử dụng cho các đơn vị triển khai. **Địa phương hóa (localization)** là phần điều chỉnh có căn cứ để template đáp ứng yêu cầu pháp lý, ngôn ngữ, tiền tệ, thuế, vận hành, thị trường hoặc mô hình kinh doanh tại một đơn vị cụ thể.

Bài học thuộc chương **Lộ trình và kế hoạch** của dịch vụ **ERP_IMPLEMENTATION**. Phạm vi dịch vụ là lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; đồng thời tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Do đó, quyết định về template và localization phải được phản ánh trong kiến trúc, kế hoạch rollout, backlog fit-gap, kế hoạch dữ liệu, phân quyền, SIT/UAT, cutover và hỗ trợ sau go-live.

Sau bài học, người học có thể:

- Xác định mục tiêu, nguyên tắc và phạm vi của template dùng chung cho nhiều đơn vị.
- Phân biệt yêu cầu toàn tập đoàn, yêu cầu pháp lý bắt buộc và nhu cầu riêng có thể chuẩn hóa.
- Phân loại các biến thể địa phương theo quy trình, tài chính, thuế, ngôn ngữ, dữ liệu, tích hợp, bảo mật và vận hành.
- Thiết kế cơ chế quản trị quyết định, phê duyệt ngoại lệ và quản lý phiên bản template.
- Xây dựng localization register, ma trận ảnh hưởng và kế hoạch kiểm thử riêng cho từng đơn vị.
- Chuyển template và các gói địa phương hóa thành kế hoạch triển khai theo wave có điều kiện sẵn sàng rõ ràng.

**Nguyên tắc:** chuẩn hóa những gì có thể chuẩn hóa; địa phương hóa những gì có căn cứ và người sở hữu; mọi khác biệt phải được ghi nhận, kiểm thử, phê duyệt và có khả năng duy trì qua các đợt nâng cấp. Không mặc định mọi quốc gia hoặc chi nhánh đều giống nhau, cũng không chấp nhận mỗi đơn vị tự phát triển một ERP riêng mà không có quản trị.

## 2. Template dùng chung là gì và gồm những thành phần nào?

Một template có giá trị không chỉ là một bộ cấu hình được xuất ra từ hệ thống. Nó là **baseline thiết kế có thể triển khai lại**, gồm cả quy trình, quy tắc, dữ liệu, quyền, tích hợp, kiểm soát, báo cáo, tài liệu và cách nghiệm thu.

| Thành phần | Nội dung dùng chung cần xác định | Ví dụ đầu ra |
|---|---|---|
| Mô hình tổ chức | Cấu trúc tập đoàn, pháp nhân, đơn vị kinh doanh, chi nhánh, kho, trung tâm chi phí | Org model, nguyên tắc mã hóa, sơ đồ quan hệ đơn vị |
| Quy trình nghiệp vụ | Quy trình chuẩn đầu-cuối, trạng thái, vai trò, điểm bàn giao và ngoại lệ được chấp nhận | Process blueprint, BPMN, SOP chuẩn |
| Chính sách và kiểm soát | Quy tắc phê duyệt, phân tách nhiệm vụ, hạn mức, audit, nguyên tắc quản lý kỳ | Control matrix, approval matrix, SoD rules |
| Dữ liệu chủ | Khách hàng, nhà cung cấp, hàng hóa, tài khoản, đơn vị tính, kho, nhân viên, điều khoản thanh toán | Data dictionary, naming convention, ownership |
| Tài chính và kế toán | CoA nhóm, chiều phân tích, kỳ tài chính, quy tắc posting, báo cáo hợp nhất | Global chart/account mapping, posting rules, close calendar |
| Cấu hình ERP | Tham số, workflow, loại chứng từ, nhóm thuế, trạng thái, numbering, rule | Configuration baseline và version |
| Tích hợp | Hợp đồng API/event, middleware, hệ thống gốc, xử lý lỗi và đối soát | Interface catalog, mapping, integration runbook |
| Báo cáo và phân tích | Định nghĩa KPI, nguồn dữ liệu, công thức, quyền xem, lịch phát hành | Report catalog, semantic definitions, dashboard baseline |
| Bảo mật và quyền | Vai trò chuẩn, quyền theo pháp nhân/đơn vị, tài khoản dịch vụ, quyền đặc biệt | Role catalog, access matrix, SoD test |
| Vận hành | Giám sát, hỗ trợ, backup/restore, release, xử lý sự cố, đóng kỳ | Runbook, SLA, monitoring, support model |
| Tài liệu và đào tạo | Tài liệu người dùng, quản trị, quy trình, nội dung đào tạo | Training pack, knowledge base, SOP |
| Kiểm thử và nghiệm thu | Test data, testcase chuẩn, tiêu chí pass/fail, evidence và sign-off | Regression suite, SIT/UAT pack, acceptance criteria |

Template nên có **mã phiên bản, ngày hiệu lực, chủ sở hữu và danh sách phụ thuộc**. Một cấu hình chỉ được coi là baseline sau khi có phê duyệt thiết kế, kết quả kiểm thử và quy tắc phát hành. File export không có tài liệu giải thích, không có lịch sử thay đổi và không biết áp dụng cho phiên bản nào sẽ khó tái sử dụng đáng tin cậy.

### 2.1. Những quyết định phải thống nhất ở cấp tập đoàn

Một số quyết định thường cần chuẩn hóa xuyên đơn vị:

- Quy trình đầu-cuối cốt lõi và điểm kiểm soát không được bỏ qua.
- Nguyên tắc mã hóa và quản trị master data, đặc biệt mã hàng, khách hàng, nhà cung cấp và tài khoản.
- Mô hình tài chính quản trị, cấu trúc báo cáo tập đoàn và nguyên tắc đối soát.
- Phương thức nhận diện người dùng, vai trò chuẩn, SoD và quyền đặc biệt.
- Cách quản lý thay đổi, phiên bản, môi trường, kiểm thử hồi quy và phát hành.
- Nguyên tắc tích hợp, bảo mật, logging, giám sát, retry và xử lý lỗi.
- Cấu trúc dữ liệu và yêu cầu truy vết cần giữ trong suốt vòng đời.
- Bộ tiêu chí go-live, cutover, hypercare và chuyển giao vận hành.

Những nguyên tắc này không có nghĩa mọi đơn vị phải dùng cùng một biểu mẫu, cùng một ngôn ngữ hay cùng một quy trình địa phương. Chúng tạo **ranh giới chung** để khác biệt có thể được quản trị.

## 3. Phân loại phạm vi: global core, localization và ngoại lệ

Không phải mọi khác biệt đều là địa phương hóa. Một chi nhánh thích thêm một bước ký vì thói quen có thể là nhu cầu thay đổi quy trình; một quy định pháp lý về chứng từ hoặc báo cáo có thể là yêu cầu bắt buộc; một hệ thống ngân hàng địa phương có thể cần tích hợp riêng. Phân loại đúng giúp tránh biến mọi đề xuất thành custom.

### 3.1. Ba lớp thiết kế

| Lớp | Nội dung | Quyền quyết định thường gặp |
|---|---|---|
| **Global core / template baseline** | Quy trình, dữ liệu, kiểm soát và cấu hình áp dụng chung cho toàn bộ phạm vi | Global process owner, template design authority hoặc steering committee theo charter |
| **Approved localization layer** | Biến thể được cho phép theo quốc gia/pháp nhân/địa điểm, có lý do, owner và tiêu chí kiểm thử | Local process owner đề xuất; chuyên gia phù hợp và global owner cùng đánh giá; cấp có thẩm quyền phê duyệt |
| **Temporary exception / deviation** | Sai khác tạm thời do chưa sẵn sàng, hệ thống cũ, hợp đồng hoặc điều kiện chuyển tiếp | Chủ dự án và cấp quản trị ngoại lệ; phải có thời hạn, kiểm soát bù và kế hoạch loại bỏ |

Một ngoại lệ tạm thời không được tồn tại vô thời hạn. Mỗi ngoại lệ cần có ngày hết hạn hoặc điều kiện kết thúc, người chịu trách nhiệm và phương án đưa về template nếu khả thi.

### 3.2. Phân biệt loại yêu cầu địa phương

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| **Pháp lý/quy định bắt buộc** | Nội dung hóa đơn, nghĩa vụ thuế, lưu trữ, báo cáo theo phạm vi pháp nhân | Xác minh với chuyên gia pháp lý/kế toán tại địa phương; lưu căn cứ và ngày hiệu lực; coi là gate nếu bắt buộc |
| **Ngôn ngữ và định dạng** | Ngôn ngữ giao diện/chứng từ, định dạng ngày, số, địa chỉ, tên riêng | Ưu tiên cấu hình locale và dịch thuật có quản trị; test import/export và báo cáo |
| **Tiền tệ và tài chính** | Đồng tiền giao dịch, tiền tệ chức năng, quy đổi và báo cáo theo tập đoàn | Thống nhất chính sách đa tiền tệ, tỷ giá, kỳ và mapping; không tự thay quy tắc kế toán |
| **Thuế và chứng từ** | Nhóm thuế, cách tính, chứng từ điện tử, tích hợp cổng/nhà cung cấp địa phương | Thiết kế theo quy định được xác nhận, tích hợp và kiểm thử thay đổi chính sách |
| **Ngân hàng và thanh toán** | Định dạng file thanh toán, ngân hàng, phương thức chuyển tiền, đối soát | Xây adapter/connector có kiểm soát; test bảo mật và giao dịch lỗi |
| **Quy trình vận hành** | Lịch làm việc, ca, ngày nghỉ, kho, phương thức giao nhận | Xác định biến thể có giá trị nghiệp vụ; ưu tiên cấu hình trong ranh giới template |
| **Thị trường/sản phẩm** | Đơn vị tính, nhãn, chứng nhận, yêu cầu truy xuất hoặc dịch vụ địa phương | Chỉ đưa vào khi thuộc phạm vi kinh doanh và có chủ yêu cầu |
| **Cơ cấu tổ chức** | Số pháp nhân, chi nhánh, cost center, quyền theo địa điểm | Phân biệt cấu trúc tổ chức với khác biệt quy trình; dùng mô hình dữ liệu và quyền chuẩn |
| **Báo cáo quản trị** | KPI tập đoàn và báo cáo điều hành riêng của địa phương | Giữ định nghĩa nhóm; bổ sung báo cáo địa phương có owner và mapping |
| **Hệ thống và tích hợp** | POS, WMS, cổng hóa đơn, ngân hàng hoặc hệ thống nhân sự khác nhau | Quản lý interface riêng nhưng dùng chuẩn tích hợp, bảo mật và giám sát chung |

**Yêu cầu pháp lý phải có căn cứ cụ thể.** Không suy ra quy tắc thuế, hóa đơn hay lưu trữ chỉ từ tên quốc gia hoặc kinh nghiệm cá nhân. Ghi rõ nguồn chính thức/chuyên gia được ủy quyền, phạm vi pháp nhân, ngày hiệu lực và người xác nhận. Khi chưa có căn cứ, trạng thái phải là **Pending validation**, không đưa vào production như một quy tắc đã được xác nhận.

### 3.3. Ma trận phân loại nhanh

| Câu hỏi | Nếu câu trả lời là Có | Hướng phân loại |
|---|---|---|
| Có nghĩa vụ pháp lý hoặc kiểm soát bắt buộc được xác minh không? | Có căn cứ và chủ chuyên môn xác nhận | Localization bắt buộc / gate |
| Có phục vụ báo cáo, vận hành hoặc khách hàng tại địa phương nhưng không bắt buộc pháp lý không? | Có lợi ích được định lượng và owner | Localization có điều kiện |
| Chỉ khác do thói quen, sở thích hoặc chưa được khảo sát đủ? | Chưa có căn cứ hoặc lợi ích rõ | Xem xét adopt template, thay đổi quản trị hoặc giữ Pending |
| Chỉ phát sinh trong giai đoạn chuyển đổi? | Có thời hạn và cách kết thúc | Temporary exception |
| Tạo ra quy trình hoặc dữ liệu riêng không thể chia sẻ với đơn vị khác? | Có ảnh hưởng kiến trúc và chi phí lớn | Trình design authority đánh giá; không tự động chấp thuận |

## 4. Nguyên tắc thiết kế template: chuẩn hóa có chủ đích

### 4.1. Chuẩn hóa quy trình trước khi chuẩn hóa màn hình

Một template tốt bắt đầu từ **quy trình và kiểm soát**, sau đó mới đến cấu hình ERP. Không nên sao chép nguyên màn hình của trụ sở sang tất cả đơn vị rồi gọi đó là template. Cần xác định:

- Mục tiêu và kết quả đầu-cuối của quy trình.
- Các bước bắt buộc và điểm kiểm soát không được bỏ.
- Vai trò có thể thay đổi theo pháp nhân nhưng trách nhiệm phải rõ.
- Dữ liệu đầu vào/đầu ra và định nghĩa thống nhất.
- Ngoại lệ nào được hỗ trợ trong baseline, ngoại lệ nào cần localization.
- KPI nào phải so sánh được giữa các đơn vị.

Ví dụ, toàn tập đoàn có thể dùng cùng nguyên tắc **đơn mua phải có phê duyệt theo thẩm quyền, người lập không tự duyệt và mọi lần thay đổi trọng yếu phải có dấu vết**. Mỗi địa phương có thể có ngưỡng hoặc cấp duyệt theo chính sách đã được phê duyệt, nhưng không được tự loại bỏ nguyên tắc SoD.

### 4.2. Thiết kế theo lớp thay vì nhân bản template

Một cách tổ chức có thể gồm:

1. **Global baseline:** quy trình, tài khoản nhóm, vai trò, định nghĩa dữ liệu và kiểm soát chung.
2. **Country/legal entity package:** quy tắc và cấu hình cần thiết cho một quốc gia hoặc nhóm pháp nhân.
3. **Site/operation package:** kho, lịch làm việc, địa điểm, nhóm người dùng hoặc biến thể vận hành của một cơ sở.
4. **Approved extension package:** phần mở rộng được kiểm soát, có dependency và phiên bản riêng.
5. **Temporary migration package:** cấu hình phục vụ chuyển tiếp, có ngày hết hạn và kế hoạch loại bỏ.

Không nhất thiết sản phẩm ERP có khái niệm package theo đúng tên trên. Đây là **cách tổ chức thiết kế và quản trị**; có thể triển khai bằng configuration set, tenant, company code, extension package, release pipeline hoặc bộ tài liệu nếu hệ thống không hỗ trợ kỹ thuật trực tiếp.

### 4.3. Quy tắc “cùng lõi, khác tham số”

Ưu tiên biến thể qua **tham số có quản trị** khi khác biệt có thể biểu diễn rõ:

- Kỳ tài chính, ngày nghỉ, locale, tiền tệ và múi giờ.
- Nhóm thuế, mẫu chứng từ và numbering theo pháp nhân.
- Ngưỡng duyệt, người được ủy quyền và danh sách vai trò.
- Kho, địa điểm, phương thức giao hàng và lịch ca.
- Mapping tài khoản/chiều quản trị trong phạm vi được duyệt.

Nếu mỗi địa phương cần một nhánh code khác nhau cho cùng nghiệp vụ, phải đánh giá lại thiết kế: có thể template chưa đủ tổng quát, điểm mở rộng không phù hợp hoặc yêu cầu thực tế khác nhau đáng kể. Không biến một trường cấu hình thành “công tắc” cho hàng chục ngoại lệ không được tài liệu hóa.

### 4.4. Không chuẩn hóa bằng cách xóa mất yêu cầu bắt buộc

Adopt standard chỉ phù hợp khi quy trình chuẩn vẫn đáp ứng quy định và kiểm soát tại địa phương. Nếu luật, hợp đồng, quyền lợi người lao động, nghĩa vụ thuế hoặc kiểm soát bắt buộc yêu cầu khác, phải giữ khác biệt được phê duyệt. Tính nhất quán tập đoàn không phải lý do để bỏ qua nghĩa vụ tại pháp nhân.

## 5. Xác định phạm vi địa phương hóa theo từng miền thiết kế

### 5.1. Quy trình nghiệp vụ và phê duyệt

Đánh giá các khác biệt về:

- Trình tự mua hàng, bán hàng, giao nhận, trả hàng, dịch vụ và đối soát.
- Ngưỡng duyệt, cấp phê duyệt, người thay thế, thời hạn ủy quyền và trường hợp khẩn cấp.
- Cut-off, kỳ kế toán, ngày làm việc, ngày nghỉ, lịch đóng sổ.
- Điều kiện ghi nhận, chứng từ bắt buộc, bước kiểm tra chất lượng hoặc nghiệm thu.
- Quy trình ngoại lệ, khiếu nại, hoàn tiền, xử lý hàng lỗi và phê duyệt sau.

Một địa phương có thể có bước duyệt bổ sung vì quy định đã được xác nhận; nhưng nếu chỉ là cách làm lịch sử, cần đánh giá khả năng chuyển về quy trình chuẩn cùng kế hoạch change management.

### 5.2. Tài chính, kế toán, thuế và báo cáo

Đây thường là miền có rủi ro cao vì sai khác có thể ảnh hưởng sổ cái, báo cáo, kiểm toán và nghĩa vụ pháp lý.

| Chủ đề | Nội dung cần thống nhất ở cấp tập đoàn | Khả năng địa phương hóa |
|---|---|---|
| Chart of accounts | Nguyên tắc tài khoản nhóm, mapping và báo cáo hợp nhất | Tài khoản pháp định/địa phương, mapping nhiều-một hoặc một-nhiều theo xác nhận chuyên môn |
| Fiscal calendar | Cách quản lý kỳ, quyền đóng/mở và báo cáo nhóm | Ngày bắt đầu kỳ, lịch nghỉ hoặc cut-off khác nếu được phê duyệt |
| Currency | Quy tắc tiền tệ giao dịch/chức năng/trình bày, nguồn tỷ giá và đánh giá lại | Đồng tiền sử dụng, ngân hàng, quy tắc quy đổi theo chính sách áp dụng |
| Tax | Quản trị mã thuế và dữ liệu căn cứ | Nhóm thuế, chứng từ, báo cáo và tích hợp theo nghĩa vụ địa phương đã xác minh |
| Invoice/document | Nguyên tắc số chứng từ, audit và truy xuất | Mẫu, ngôn ngữ, trường, numbering và hệ thống phát hành tại địa phương |
| Closing | Checklist, owner, đối soát và phê duyệt | Lịch và công việc bổ sung theo kỳ/đơn vị |
| Reporting | Định nghĩa KPI tập đoàn, nguồn và lineage | Báo cáo pháp định/quản trị địa phương, mapping về định nghĩa nhóm |

Một cấu trúc CoA nhóm có thể được dùng để hợp nhất, trong khi từng pháp nhân duy trì tài khoản pháp định riêng và mapping về tài khoản nhóm. Cách triển khai cụ thể phụ thuộc ERP, chính sách kế toán và yêu cầu báo cáo; không giả định rằng một chart of accounts duy nhất luôn đáp ứng tất cả.

### 5.3. Dữ liệu chủ và chất lượng dữ liệu

Các khác biệt thường gặp:
- Định dạng địa chỉ, mã vùng, số định danh tổ chức/cá nhân, ngôn ngữ tên.
- Mã hàng, đơn vị tính, mã thuế, mã ngân hàng, mã khách hàng/nhà cung cấp.
- Danh mục ngành hàng, kho, lô/serial, hạn sử dụng và quy tắc truy xuất.
- Cấu trúc pháp nhân, cost center, profit center và dự án.
- Trạng thái dữ liệu, thời hạn lưu, quyền xem và quyền xuất.

Phải xác định **data owner**, quy tắc tạo mã, duyệt thay đổi, kiểm tra trùng, mapping và lịch đồng bộ. Không để mỗi địa phương tự tạo mã khách hàng hoặc sản phẩm không theo quy ước, khiến báo cáo nhóm và đối soát bị phân mảnh.

### 5.4. Ngôn ngữ, locale, múi giờ và lịch

Cần phân biệt:
- Ngôn ngữ giao diện với ngôn ngữ chứng từ/đầu ra.
- Ngôn ngữ nhập liệu với ngôn ngữ lưu trữ master data.
- Định dạng ngày hiển thị với timestamp chuẩn của giao dịch.
- Múi giờ người dùng với thời điểm ghi nhận trên hệ thống tích hợp.
- Dấu phân cách số, tiền tệ, đơn vị đo và quy tắc làm tròn.

Ví dụ, chuỗi ngày 04/05/2027 có thể được hiểu khác nhau theo locale. API nên dùng định dạng ngày/giờ có quy ước rõ và timezone; giao diện địa phương hiển thị theo cài đặt người dùng. Test phải gồm dữ liệu qua nửa đêm, kỳ chốt, ngày nghỉ và giao dịch giữa các múi giờ nếu phạm vi hoạt động có liên quan.

### 5.5. Tích hợp và hệ thống địa phương

Không phải đơn vị nào cũng có cùng POS, WMS, ngân hàng, cổng chứng từ hay nhà cung cấp dịch vụ. Hãy quản lý theo **chuẩn interface chung** và adapter/connector riêng:

- Định nghĩa canonical data model, ID, versioning và system of record.
- Dùng cùng nguyên tắc xác thực, mã hóa, logging, correlation ID, retry và idempotency.
- Địa phương có adapter cho định dạng file/API riêng, nhưng mapping và xử lý lỗi phải được tài liệu hóa.
- Quy định chủ sở hữu kết nối, SLA, thời gian hỗ trợ và cơ chế đối soát.
- Khi nâng cấp ERP hoặc hệ thống địa phương, chạy contract test và E2E regression.

Tích hợp riêng không nên làm mỗi chi nhánh có cách ghi nhận trạng thái hoặc xử lý lỗi khác nhau nếu cùng yêu cầu nghiệp vụ.

### 5.6. Bảo mật, phân quyền và lưu trữ

Global template phải đặt nền tảng chung về identity, RBAC, SoD, logging, mã hóa và quyền đặc biệt. Localization có thể cần điều chỉnh theo pháp nhân, vai trò, phạm vi dữ liệu hoặc yêu cầu lưu trữ được xác minh. Các câu hỏi phải trả lời:

- Dữ liệu nào được phép xem xuyên quốc gia hoặc xuyên pháp nhân?
- Ai có quyền xuất dữ liệu cá nhân/tài chính và trong hoàn cảnh nào?
- Tài khoản dịch vụ tích hợp có phạm vi tối thiểu chưa?
- Log và chứng từ phải giữ ở đâu, bao lâu, ai được truy cập?
- Có giới hạn lưu trữ/chuyển dữ liệu xuyên biên giới được chuyên gia xác nhận không?
- Quy trình xử lý sự cố và thông báo có khác theo pháp nhân không?

Không suy diễn rằng mọi dữ liệu phải nằm tại một quốc gia hoặc được phép chuyển đi. Cần đánh giá theo dữ liệu, địa điểm, hợp đồng và quy định thực tế; ghi nguồn xác nhận và quyết định của người có thẩm quyền.

## 6. Ma trận quyết định: dùng chung, địa phương hóa hay ngoại lệ?

### 6.1. Tiêu chí đánh giá một khác biệt

| Tiêu chí | Câu hỏi |
|---|---|
| Bắt buộc | Có quy định, hợp đồng hoặc kiểm soát đã xác minh yêu cầu không? |
| Giá trị nghiệp vụ | Khác biệt có tạo doanh thu, giảm rủi ro, cải thiện phục vụ khách hàng hay hiệu quả đo được không? |
| Tần suất và phạm vi | Áp dụng cho một pháp nhân, nhiều chi nhánh hay toàn tập đoàn? |
| Khả năng cấu hình | Có thể dùng tham số/role/locale mà không fork code không? |
| Ảnh hưởng dữ liệu | Có đổi schema, mã, nguồn chuẩn, lịch sử, migration và báo cáo không? |
| Ảnh hưởng tích hợp | Có đổi API, payload, trạng thái, retry hoặc trách nhiệm vận hành không? |
| Bảo mật và kiểm soát | Có tạo bypass SoD, quyền xuyên pháp nhân hoặc rủi ro dữ liệu không? |
| Chi phí vòng đời | Chi phí build, test, upgrade, support và exit ra sao? |
| Khả năng tái sử dụng | Khác biệt có thể thành một package dùng cho nhóm đơn vị khác không? |
| Chủ sở hữu | Ai xác nhận nhu cầu, duy trì và trả lời khi chính sách thay đổi? |

### 6.2. Ma trận quyết định minh họa

| Loại khác biệt | Quyết định thường cân nhắc | Điều kiện |
|---|---|---|
| Quy trình P2P chuẩn và SoD | Giữ global core | Không bỏ kiểm soát cốt lõi; các ngưỡng cụ thể quản lý qua tham số đã duyệt |
| Mẫu chứng từ theo ngôn ngữ địa phương | Localization package | Có bản dịch kiểm duyệt, numbering, dữ liệu và test đầu ra |
| Nhóm thuế/chứng từ bắt buộc theo pháp nhân | Localization bắt buộc | Có căn cứ, chuyên gia xác nhận, test tính toán và báo cáo |
| Thêm bước duyệt vì sở thích cá nhân | Cân nhắc adopt template | Chỉ giữ nếu có lợi ích và chủ quy trình phê duyệt |
| Hệ thống ngân hàng địa phương | Adapter riêng trong chuẩn tích hợp chung | Bảo mật, đối soát, retry, SLA và owner rõ |
| Báo cáo quản trị riêng cho một đơn vị | Báo cáo local có mapping nhóm | Không làm thay đổi định nghĩa KPI nhóm; quản lý quyền và nguồn |
| Tích hợp tạm thời với hệ thống cũ | Temporary exception | Có ngày sunset, kiểm soát bù và kế hoạch thay thế |
| Sửa lõi vì muốn giữ màn hình cũ | Không mặc nhiên chấp thuận | Phải chứng minh nhu cầu bắt buộc, so sánh phương án, TCO và rủi ro nâng cấp |

### 6.3. Quy tắc xử lý khi thông tin chưa đủ

Dùng bốn trạng thái rõ:
- **Confirmed mandatory:** yêu cầu bắt buộc đã có căn cứ và người có thẩm quyền xác nhận.
- **Approved local need:** nhu cầu địa phương có lợi ích, owner và phê duyệt.
- **Pending validation:** thiếu căn cứ, chưa có test hoặc chưa xác định phạm vi.
- **Rejected / adopt template:** không đủ lý do hoặc đã thống nhất áp dụng chuẩn.

Không biến Pending thành Approved chỉ vì lịch rollout đang gấp. Nếu chưa kịp xác minh trước wave, cần ghi rõ tác động và quyết định dời phạm vi/đơn vị hoặc sử dụng phương án chuyển tiếp có kiểm soát.

## 7. Quản trị template và quyền ra quyết định

### 7.1. Các vai trò cốt lõi

| Vai trò | Trách nhiệm |
|---|---|
| Executive sponsor / steering committee | Bảo trợ nguyên tắc, nguồn lực, giải quyết xung đột lớn, phê duyệt ngoại lệ vượt thẩm quyền dự án |
| Global process owner | Sở hữu quy trình chuẩn, mục tiêu và KPI xuyên đơn vị |
| Template design authority / board | Duyệt baseline, nguyên tắc kiến trúc, thay đổi ảnh hưởng nhiều đơn vị và phiên bản template |
| Local process owner | Mô tả nhu cầu và khác biệt địa phương, xác nhận quy trình và kiểm thử |
| Local legal/tax/accounting specialist | Xác nhận yêu cầu pháp lý, thuế, chứng từ và báo cáo theo phạm vi chuyên môn |
| Enterprise architect / solution architect | Đánh giá khả năng cấu hình, extension, tích hợp, dữ liệu, bảo mật và khả năng nâng cấp |
| Global data owner / local data steward | Quản lý định nghĩa, chất lượng, mapping, quyền tạo/sửa và đối soát dữ liệu |
| Security / internal control | Duyệt SoD, quyền, lưu trữ, truy cập và kiểm soát rủi ro |
| Rollout PMO | Quản lý lịch, dependency, localization register, change log, release và readiness |
| SI/vendor | Cung cấp phân tích kỹ thuật, estimate, cấu hình, test, tài liệu và cam kết hỗ trợ |

Một người có thể giữ nhiều vai trò ở đơn vị nhỏ, nhưng quyền **đề xuất – đánh giá – phê duyệt – triển khai – xác nhận** phải phân tách theo chính sách kiểm soát.

### 7.2. Quy trình phê duyệt một localization request

1. **Đăng ký:** local owner tạo mã yêu cầu, mô tả quy định/nghiệp vụ, phạm vi pháp nhân, ngày cần hiệu lực và bằng chứng.
2. **Xác minh:** chuyên gia phù hợp xác nhận nguồn, ngày hiệu lực, phạm vi áp dụng; nếu pháp lý chưa rõ, giữ Pending.
3. **Phân tích tác động:** BA/kiến trúc/data/security xác định quy trình, cấu hình, schema, API, quyền, báo cáo, migration, NFR và test.
4. **So sánh phương án:** adopt global template, cấu hình, localization package, extension, tích hợp hoặc temporary exception; ước lượng TCO.
5. **Quyết định:** đúng cấp thẩm quyền phê duyệt/từ chối/hoãn, ghi điều kiện, owner và hạn.
6. **Thiết kế và kiểm thử:** đưa vào baseline/package, test local và regression global, kiểm tra ảnh hưởng các đơn vị khác.
7. **Phát hành:** version hóa, cập nhật tài liệu, đào tạo, dependency và rollout wave.
8. **Rà soát sau triển khai:** xác minh lợi ích, lỗi, chi phí support và khả năng retire nếu không còn cần.

### 7.3. RACI rút gọn

| Hoạt động | Global owner / design authority | Local owner | Chuyên gia local | PMO/kiến trúc/SI |
|---|---|---|---|---|
| Định nghĩa global baseline | A/R | C | C | R/C |
| Nêu nhu cầu địa phương | C | A/R | C | C |
| Xác nhận nghĩa vụ địa phương | I/C | C | A/R | C |
| Đánh giá tác động kiến trúc/dữ liệu | A/C | C | C | R |
| Duyệt ngoại lệ ảnh hưởng nhiều đơn vị | A | C | C | R/C |
| Thực thi và kiểm thử package | C | R/C | C | A/R theo hợp đồng |
| Xác nhận UAT địa phương | C | A/R | C | R/C |
| Phát hành template/version | A | I | I | R |
| Theo dõi hypercare | C | A/R | C | R |

RACI chỉ là ví dụ. Trong dự án thật phải gắn A (accountable) với một người/role rõ cho mỗi hoạt động và điều chỉnh theo charter, hợp đồng và cơ cấu tổ chức.

## 8. Localization register và cấu trúc quản lý biến thể

### 8.1. Danh mục localization

Không quản lý khác biệt bằng email hoặc ghi chú trong slide. Duy trì một **localization register** có mã duy nhất và liên kết tới quy trình, thiết kế, test, rủi ro và quyết định.

| Trường | Nội dung |
|---|---|
| Localization ID | Ví dụ LOC-VN-AP-003 hoặc mã theo chuẩn dự án |
| Quốc gia/pháp nhân/site | Đơn vị và phạm vi áp dụng chính xác |
| Miền thiết kế | Finance, tax, process, data, integration, security, language, reporting... |
| Mô tả khác biệt | Global baseline hiện tại và hành vi địa phương yêu cầu |
| Căn cứ/giá trị | Văn bản, hợp đồng, KPI hoặc bằng chứng vận hành |
| Loại yêu cầu | Mandatory, approved local need, temporary exception, pending |
| Chủ yêu cầu và chuyên gia xác nhận | Người chịu trách nhiệm nghiệp vụ và người xác nhận chuyên môn |
| Phương án | Configuration/package/extension/integration/workaround/adopt template |
| Ảnh hưởng | Quy trình, dữ liệu, API, báo cáo, quyền, test, cutover, support |
| Version áp dụng | Global template version và localization package version |
| Test và bằng chứng | Test case ID, expected/actual, report/log, người sign-off |
| Chi phí và lịch | Estimate, dependency, ngân sách, ngày cần, wave |
| Quyết định | Approver, ngày, điều kiện, trạng thái và lịch review |
| Vòng đời | Draft → Pending → Approved → Built → Tested → Released → Retired |

### 8.2. Ví dụ ba localization request

| ID | Khác biệt | Phân loại giả định | Phương án xem xét |
|---|---|---|---|
| LOC-01 | Một pháp nhân cần định dạng chứng từ theo ngôn ngữ địa phương và tích hợp nhà cung cấp chứng từ điện tử được duyệt | Mandatory sau khi chuyên gia xác nhận | Package chứng từ/adapter, kiểm tra nội dung, số chứng từ, retry và đối soát |
| LOC-02 | Một chi nhánh muốn thêm cấp duyệt cho mọi đơn mua vì quen quy trình cũ | Pending/business preference | Đo rủi ro/lợi ích; cân nhắc cấu hình theo ngưỡng thay vì thêm bước toàn bộ |
| LOC-03 | Một site đang dùng WMS cũ, chưa thể thay trong wave đầu | Temporary exception | Adapter tạm, control totals, reconciliation, owner và ngày sunset |

Các ví dụ là giả định. Đặc biệt LOC-01 chỉ được gắn nhãn mandatory sau khi yêu cầu cụ thể, phạm vi và ngày hiệu lực đã được chuyên gia xác nhận; không coi tên một quốc gia là bằng chứng pháp lý.

### 8.3. Quản lý phiên bản và phụ thuộc

Một đơn vị triển khai cần biết chính xác mình đang nhận:
- Global template version.
- Country/legal entity localization package version.
- Site configuration package version.
- Extension/API contract version.
- Data mapping version.
- Test suite version.
- SOP/training pack version.

Ví dụ, một đơn vị có thể chạy Global Template v2.3 + Localization Package C-v1.4 + Site Package S-v1.1. Khi Global v2.4 phát hành, đội rollout phải xác định package nào cần tương thích, test lại và nâng đồng bộ. Không dùng nhãn “latest” mà không lưu version đã triển khai và ngày áp dụng.

## 9. Kiến trúc cấu hình và đóng gói template

### 9.1. Quản lý biến thể không làm vỡ baseline

Tùy khả năng ERP, có thể tổ chức:
- Tham số theo tenant/instance, pháp nhân hoặc company code.
- Workflow template dùng chung với rule/threshold theo cấu hình đã duyệt.
- Role catalog chuẩn, gán phạm vi pháp nhân/site bằng data access scope.
- Report definitions nhóm và report địa phương có namespace riêng.
- API/extension package có version, contract và dependency rõ.
- Localization data/config package được triển khai qua quy trình release.
- Mã hóa dữ liệu và mapping được quản lý theo master data governance.

Nếu ERP không hỗ trợ cấu hình phân tầng, có thể dùng release package, script triển khai được kiểm soát hoặc hướng dẫn cấu hình chuẩn. **Không chỉnh trực tiếp từng production instance bằng thao tác không ghi nhận** vì sẽ tạo configuration drift.

### 9.2. Configuration drift và cách kiểm soát

Configuration drift là tình trạng cấu hình thực tế ở các đơn vị lệch khỏi baseline đã duyệt do chỉnh sửa không kiểm soát, khác phiên bản hoặc triển khai không đồng bộ.

Biện pháp:
1. Lưu cấu hình chuẩn trong kho quản lý phiên bản hoặc catalog có lịch sử.
2. Định nghĩa danh mục tham số được phép khác theo entity/site.
3. Chạy kiểm tra chênh lệch định kỳ giữa instance và baseline.
4. Yêu cầu change request cho mọi thay đổi ngoài tham số cho phép.
5. Kiểm thử regression khi cấu hình chung thay đổi.
6. Có báo cáo drift, owner, thời hạn xử lý và quyết định chấp nhận/đưa về chuẩn.

Không phải mọi khác biệt đều là drift xấu. Localization đã phê duyệt và được version hóa là **biến thể hợp lệ**; drift là sai khác không được ghi nhận hoặc không còn phù hợp với phiên bản chuẩn.

### 9.3. Phát hành theo gói

Một release package tối thiểu nên chứa:
- Danh sách thay đổi, lý do, ticket/decision ID và version.
- Configuration/export artifact, extension/build, mapping và dependency.
- Hướng dẫn triển khai, thứ tự apply và điều kiện trước/sau.
- Test suite, expected results, evidence và kết quả regression.
- Kế hoạch backup/rollback hoặc forward-fix đã được phê duyệt.
- Hướng dẫn vận hành, monitoring, đào tạo và support.
- Danh sách đơn vị/wave áp dụng và ngày hiệu lực.

## 10. Lập kế hoạch rollout theo wave từ global template

### 10.1. Chọn đơn vị pilot và thứ tự triển khai

Không nên chọn pilot chỉ vì đơn vị đó nhỏ hoặc lãnh đạo nhiệt tình. Cần đánh giá:

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Mức độ sẵn sàng quy trình | Có owner, SOP, master data và quy trình được xác nhận không? |
| Độ phức tạp địa phương | Có nhiều nghĩa vụ, hệ thống vệ tinh, biến thể và tích hợp đặc thù không? |
| Tính đại diện | Có phản ánh đủ quy trình mà các đơn vị khác sẽ tái sử dụng không? |
| Khả năng thay đổi | Người dùng, quản lý và bộ phận hỗ trợ có thời gian tham gia không? |
| Rủi ro vận hành | Có kỳ đóng sổ, mùa cao điểm, ràng buộc khách hàng hoặc nhà cung cấp quan trọng không? |
| Năng lực dữ liệu | Data owner, chất lượng, mapping và đối soát đã sẵn sàng không? |
| Mức hỗ trợ | Có đội IT/key user và SI có khả năng xử lý hypercare không? |

Pilot quá đơn giản có thể không phát hiện các khoảng trống mà wave sau sẽ gặp; pilot quá phức tạp có thể khiến dự án mất quá nhiều thời gian trước khi template ổn định. Cần chọn **đơn vị đại diện có phạm vi kiểm soát được**, đủ thách thức để kiểm chứng template.

### 10.2. Lộ trình triển khai tham khảo

| Giai đoạn | Mục tiêu | Đầu ra/điều kiện qua cổng |
|---|---|---|
| **0. Mobilize & scope** | Xác định pháp nhân, quy trình, yêu cầu, governance, dữ liệu và tiêu chí thành công | Charter, scope, stakeholder, localization register ban đầu |
| **1. Discover & harmonize** | Khảo sát as-is, chốt global process và các biến thể có căn cứ | Global blueprint, gap log, policy/legal validation |
| **2. Design global template** | Thiết kế quy trình, dữ liệu, CoA, quyền, tích hợp, báo cáo, NFR | Design baseline, template backlog và test strategy |
| **3. Build & prove** | Cấu hình/phát triển, PoC localization, SIT và kiểm thử hồi quy | Template v1, evidence, defect log, approved package |
| **4. Pilot deployment** | Di chuyển dữ liệu, UAT, cutover, go-live và hypercare tại đơn vị pilot | Pilot sign-off, lessons learned, template revision |
| **5. Wave rollout** | Triển khai theo nhóm đơn vị, áp dụng template/package đã version hóa | Readiness sign-off từng đơn vị, UAT/cutover/hypercare |
| **6. Stabilize & optimize** | Ổn định vận hành, quản lý ngoại lệ, sunset hệ thống cũ và cải tiến | SLA/KPI, support handover, backlog cải tiến và template release |

Các giai đoạn có thể chồng lấn nhưng **cổng chất lượng không nên bị bỏ qua**. Nếu pilot phát hiện lỗi ở template core, phải sửa và regression trước khi nhân rộng. Nếu chỉ lỗi thuộc một localization package, vẫn cần kiểm tra không ảnh hưởng global baseline và các đơn vị khác.

### 10.3. Điều kiện readiness cho từng đơn vị

Một đơn vị chỉ nên vào wave khi:
- Scope pháp nhân, site, module, quy trình và localization đã được xác nhận.
- Local owner và chuyên gia địa phương đã xác nhận các yêu cầu bắt buộc.
- Global template version và package áp dụng được chốt.
- Data owner, mapping, data cleansing, mock migration và reconciliation đạt tiêu chí.
- Hệ thống vệ tinh, interface, security và quyền đã sẵn sàng.
- SIT/UAT, negative test, performance và báo cáo trọng yếu đạt theo phạm vi.
- Key user, SOP, đào tạo, support và lịch làm việc đã chuẩn bị.
- Cutover plan, rollback/forward-fix, backup và phương án liên lạc đã diễn tập.
- Các lỗi trọng yếu đã đóng hoặc có quyết định chấp nhận rủi ro đúng thẩm quyền.
- Lịch không xung đột với kỳ đóng sổ, mùa cao điểm hoặc nghĩa vụ vận hành quan trọng.

## 11. Kiểm thử template và localization

### 11.1. Ba lớp kiểm thử

| Lớp | Phạm vi | Mục tiêu |
|---|---|---|
| **Global regression** | Quy trình chuẩn, role, data, tích hợp và báo cáo nhóm | Đảm bảo localization hoặc thay đổi template không phá baseline |
| **Localization testing** | Thuế/chứng từ/ngôn ngữ/locale/tích hợp/quy trình địa phương | Xác nhận đúng yêu cầu và bằng chứng địa phương |
| **Cross-entity / end-to-end** | Giao dịch liên pháp nhân, hợp nhất, quyền dữ liệu, chuyển tiền, báo cáo nhóm | Đảm bảo khác biệt địa phương không làm hỏng luồng xuyên đơn vị |

### 11.2. Test case mẫu cho một localization package

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| LOC-T01 | Tạo chứng từ bằng ngôn ngữ/locale địa phương | Nội dung, ký tự, định dạng ngày và số đúng; không mất dấu hoặc đổi nghĩa |
| LOC-T02 | Tính toán nhóm thuế đã được chuyên gia xác nhận | Cơ sở, mã, giá trị và report khớp bộ expected result đã duyệt |
| LOC-T03 | Phát hành chứng từ qua adapter địa phương | Trạng thái, số chứng từ, retry và log đồng bộ chính xác |
| LOC-T04 | Đối soát local ledger với group reporting | Mapping và tổng số theo kỳ/pháp nhân đúng, chênh lệch được giải thích |
| LOC-T05 | Người dùng địa phương truy cập dữ liệu của pháp nhân khác | Quyền bị chặn theo policy, có audit log |
| LOC-T06 | Nâng global template version | Localization package vẫn tương thích hoặc phát hiện lỗi rõ; không mất cấu hình/ dữ liệu |
| LOC-T07 | Chạy báo cáo nhóm và báo cáo địa phương cùng kỳ | Định nghĩa, filter, mapping và quyền xem đúng |
| LOC-T08 | Giao dịch phát sinh trong ngày nghỉ hoặc qua múi giờ | Ngày nghiệp vụ, ngày hạch toán và timestamp được xử lý đúng theo quy ước |

Expected results phải được xác nhận bởi người có thẩm quyền. Ví dụ LOC-T02 không tự quy định thuế suất; nó sử dụng bộ dữ liệu và kết quả đã được bộ phận chuyên môn xác nhận.

### 11.3. Kiểm thử hồi quy toàn template

Một localization mới có thể ảnh hưởng các đơn vị khác nếu thay đổi global object, API, CoA hoặc role. Trước phát hành:
- Xác định danh sách process, entity, interface và report phụ thuộc.
- Chạy smoke/regression trên global baseline.
- Chạy test riêng cho package địa phương.
- Chạy cross-entity test nếu dữ liệu/luồng liên đơn vị bị ảnh hưởng.
- Đối soát số dư, trạng thái, report và quyền.
- Lưu version, test evidence, defect, quyết định release và danh sách đơn vị áp dụng.

## 12. Dữ liệu và di chuyển khi áp dụng template cho nhiều đơn vị

### 12.1. Chuẩn hóa master data nhưng giữ được khác biệt hợp lệ

Dự án cần phân loại:
- **Global master:** mã hoặc định nghĩa cần dùng chung xuyên đơn vị.
- **Local attributes:** thuộc tính bổ sung hợp lệ theo pháp nhân/thị trường.
- **Reference data:** tiền tệ, đơn vị đo, mã quốc gia, loại chứng từ và trạng thái chuẩn.
- **Local mapping:** mã cũ sang mã chuẩn hoặc mã nhóm.
- **Transactional data:** giao dịch mở, số dư và lịch sử phải chuyển/tra cứu theo phạm vi.
- **Restricted data:** dữ liệu có giới hạn truy cập/lưu trữ phải được xử lý theo chính sách.

Không nên ép hai mã có bản chất khác nhau thành một chỉ vì tên giống; cũng không giữ hai mã trùng bản chất nếu có thể chuẩn hóa mà không mất lịch sử. Quy tắc hợp nhất phải có data owner, mapping và kiểm thử.

### 12.2. Data migration checklist theo wave

1. Chốt data scope và ngày cut-off từng đơn vị.
2. Xác định nguồn chuẩn, chủ dữ liệu, định nghĩa và quyền trích xuất.
3. Làm sạch trùng, thiếu, sai định dạng và mã không còn hiệu lực.
4. Ánh xạ global/local master, tài khoản, đối tác, kho và đơn vị.
5. Chuyển dữ liệu thử qua nhiều vòng mock migration.
6. Đối soát số lượng, tổng giá trị, trạng thái, open item và lịch sử bắt buộc.
7. Lập danh sách lỗi, người xử lý, hạn và quyết định chấp nhận sai lệch.
8. Chạy cutover rehearsal và ký xác nhận số dư/đối tượng trước go-live.

### 12.3. Tránh sai khác báo cáo giữa local và group

Nếu mỗi đơn vị dùng tài khoản pháp định riêng, cần có mapping sang group CoA và chiều báo cáo. Bảng mapping phải version hóa và xác định:
- Mã local, mã group, quan hệ một-một/nhiều-một/một-nhiều.
- Ngày hiệu lực và cách xử lý thay đổi tài khoản.
- Quy tắc tiền tệ, tỷ giá, kỳ và loại điều chỉnh.
- Người phê duyệt, bằng chứng, testcase và đối soát.
- Cách truy ngược báo cáo tập đoàn về sổ pháp nhân.

Không chỉ kiểm tra tổng Nợ bằng tổng Có; cần đối chiếu theo pháp nhân, tài khoản, chiều, kỳ và các số dư kiểm soát như AR/AP/kho/tài sản khi thuộc phạm vi.

## 13. Tình huống minh họa: một template cho ba pháp nhân giả định

### 13.1. Bối cảnh

Một tập đoàn giả định có ba đơn vị:

- **Entity H:** trụ sở và đơn vị dịch vụ nội bộ.
- **Entity V:** pháp nhân phân phối tại thị trường V.
- **Entity M:** pháp nhân sản xuất tại thị trường M.

Cả ba dùng ERP cho tài chính, mua hàng, bán hàng và quản lý kho. V có nhu cầu chứng từ và kết nối địa phương đã được chuyên gia xác nhận; M có thêm quản lý lô và kiểm định chất lượng; H quản lý báo cáo hợp nhất và giao dịch nội bộ. Dữ liệu và nghĩa vụ cụ thể của V/M là **giả định trong bài**, không phải mô tả luật của một quốc gia thật.

### 13.2. Ma trận template và biến thể

| Miền | Global template | Entity H | Entity V | Entity M |
|---|---|---|---|---|
| P2P | Đề nghị → duyệt → PO → nhận → AP | Dùng baseline | Cùng baseline, ngưỡng theo policy được duyệt | Cùng baseline, thêm chứng từ kiểm định khi mua nguyên liệu |
| CoA | Group CoA, dimensions, posting rules | Group + local mapping của H | Local CoA map về group | Local CoA map về group |
| Thuế/chứng từ | Framework dữ liệu và audit chung | Package theo phạm vi H | Package thuế/chứng từ địa phương sau xác minh | Package theo yêu cầu pháp nhân M sau xác minh |
| Kho | Mã hàng, kho, giao dịch và đối soát chuẩn | Không quản lý tồn hàng bán | Theo dõi kho phân phối | Theo dõi lot, hold/release QC |
| Tích hợp | API contract, auth, logging, retry, reconciliation | Hệ thống báo cáo nhóm | Adapter hệ thống địa phương | Adapter MES/LIMS hoặc nguồn QC nếu có |
| Báo cáo | KPI và group reporting | Báo cáo tập đoàn | Local statutory/operational + group mapping | Báo cáo chất lượng, tồn kho và group mapping |
| Quyền | Role catalog và SoD chuẩn | Phạm vi trụ sở | Scope theo pháp nhân/đơn vị | Scope theo kho/nhà máy và QC role |

### 13.3. Phân loại các yêu cầu

| ID | Nhu cầu | Phân loại và quyết định minh họa |
|---|---|---|
| LOC-H-01 | Cùng định nghĩa KPI mua hàng và báo cáo nhóm | Global core; không cho từng đơn vị tự đổi công thức |
| LOC-V-01 | Adapter chứng từ/thuế theo nghĩa vụ địa phương | Mandatory sau khi chuyên gia V xác nhận; package riêng |
| LOC-M-01 | Quản lý lot và trạng thái QC hold/release | Approved local/industry need; giữ global control pattern, package cấu hình và test riêng |
| LOC-M-02 | Một màu dashboard khác theo sở thích giám đốc nhà máy | Có thể là report preference, không phải gate; chỉ chấp nhận nếu nằm trong chuẩn BI và có owner |
| LOC-H-02 | Hợp nhất giao dịch nội bộ giữa ba pháp nhân | Global core, nhưng mapping đối tác và tiền tệ có dữ liệu theo từng entity |

### 13.4. Kế hoạch wave minh họa

| Wave | Phạm vi | Lý do chọn | Điều kiện trước khi chuyển tiếp |
|---|---|---|---|
| **Foundation** | Xây global template, group CoA, role, interface và report | Tạo baseline và test dùng chung | Design authority ký, core SIT đạt, test regression sẵn sàng |
| **Pilot: Entity H** | Quy trình tài chính và mua hàng, báo cáo nhóm, giao dịch nội bộ mẫu | Kiểm tra global core và cơ chế governance | UAT, mock migration, close rehearsal và support đạt |
| **Wave V** | Entity V + localization package V | Kiểm tra chứng từ/tích hợp địa phương | Legal/tax sign-off, adapter test, local report và data reconcile |
| **Wave M** | Entity M + package lot/QC | Phạm vi nhà máy phức tạp hơn | Lot traceability, QC hold/release, MES integration, inventory reconciliation |
| **Stabilize** | Toàn bộ đơn vị và group reporting | Xác nhận vận hành ổn định | KPI, defect, close, hypercare exit và bàn giao |

Đây chỉ là một thứ tự giả định. Trong thực tế, có thể chọn V hoặc M làm pilot nếu đơn vị đó đại diện và đủ sẵn sàng; không mặc định trụ sở luôn là pilot tốt nhất. Một wave không được vào production chỉ vì wave trước đã thành công; mỗi pháp nhân vẫn cần readiness và sign-off của riêng mình.

### 13.5. Bài học từ tình huống

- Global template phải bao phủ những kiểm soát và định nghĩa cần so sánh, nhưng không buộc mọi đơn vị dùng cùng biểu mẫu pháp định.
- Localization package có thể khác theo pháp nhân, nhưng phải dùng cùng cơ chế version, release và regression.
- Dữ liệu và mapping phải cho phép đi từ local ledger đến group reporting và truy ngược.
- Các ngoại lệ theo mùa vụ hoặc hệ thống cũ cần owner và ngày kết thúc.
- Thứ tự rollout dựa trên readiness, tính đại diện, rủi ro và năng lực hỗ trợ, không chỉ vị trí địa lý.

## 14. Quản lý thay đổi template và chống phân nhánh

### 14.1. Template change request

Mọi thay đổi baseline nên có:
- Change ID, yêu cầu gốc và lý do.
- Phạm vi quy trình, entity, package và phiên bản bị ảnh hưởng.
- Bằng chứng, giá trị, mức bắt buộc và người sở hữu.
- Phân tích impact về dữ liệu, tích hợp, quyền, báo cáo, NFR, migration và support.
- Các lựa chọn, estimate, rủi ro và kế hoạch test.
- Người phê duyệt, ngày hiệu lực, wave áp dụng và kế hoạch truyền thông.
- Kết quả regression và xác nhận release.

### 14.2. Khi một yêu cầu địa phương nên trở thành global improvement?

Một localization có thể được tái sử dụng nếu:
- Có nhiều đơn vị gặp cùng vấn đề hoặc có nhu cầu tương lai đã được xác nhận.
- Không làm suy yếu nguyên tắc kiểm soát hoặc làm phức tạp template quá mức.
- Có thể biểu diễn bằng cấu hình hoặc extension chuẩn thay vì nhánh code riêng.
- Có owner toàn cầu, testcase và tài liệu vận hành.
- Được kiểm thử trên ít nhất các biến thể có ảnh hưởng và không phá package khác.

Không nâng mọi localization lên global core. Một tính năng pháp định chỉ áp dụng cho một pháp nhân có thể tiếp tục là package địa phương; ngược lại một kiểm soát an toàn tài chính phát hiện ở một nước có thể là cải tiến cần áp dụng cho toàn tập đoàn.

### 14.3. Kiểm soát số lượng biến thể

Theo dõi:
- Số localization/package đang active theo miền.
- Số temporary exception quá hạn.
- Số cấu hình lệch baseline không có approval.
- Chi phí support và regression theo package.
- Số defect phát sinh do xung đột version.
- Tỷ lệ thay đổi được tái sử dụng ở nhiều đơn vị.
- Số lần local workaround được loại bỏ.

Nếu số biến thể tăng liên tục, tổ chức cần xem lại **nguyên nhân gốc**: template quá cứng, khảo sát chưa đủ, quy trình toàn cầu chưa được đồng thuận hay công cụ không hỗ trợ cấu hình. Chỉ xóa biến thể mà không giải quyết nhu cầu sẽ khiến người dùng quay lại Excel/email ngoài hệ thống.

## 15. Đo hiệu quả của template và rollout

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| Template reuse rate | Số quy trình/đối tượng áp dụng baseline chung trên tổng phạm vi phù hợp | Mức tái sử dụng; không nên tối đa hóa nếu có yêu cầu bắt buộc |
| Localization lead time | Thời gian từ request đủ hồ sơ đến quyết định/phát hành | Hiệu quả governance và xử lý phụ thuộc |
| Approved deviation count | Số ngoại lệ đang active theo đơn vị, miền và tuổi | Mức phân mảnh; cần xem cả mức trọng yếu |
| Exception expiry compliance | Tỷ lệ temporary exception được đóng/gia hạn hợp lệ trước ngày hết hạn | Kiểm soát nợ chuyển tiếp |
| Upgrade regression effort | Công và thời gian test do global/package version change | Chi phí duy trì của template và biến thể |
| Data reconciliation pass rate | Tỷ lệ đối soát nguồn–đích đạt theo từng wave và object | Chất lượng chuyển đổi, mapping và master data |
| Wave readiness achievement | Số điều kiện readiness đạt trước mốc so với tổng điều kiện bắt buộc | Khả năng vào wave an toàn |
| Hypercare defect rate | Lỗi theo quy trình/package trong giai đoạn sau go-live | Chất lượng thiết kế, đào tạo và kiểm thử |
| Configuration drift | Số sai khác không được duyệt so với baseline | Mức tuân thủ quản trị template |
| Group reporting consistency | Chỉ số nhóm có định nghĩa và đối soát được giữa các pháp nhân | Khả năng điều hành xuyên đơn vị |

Không dùng **template reuse rate** làm mục tiêu duy nhất. Tỷ lệ tái sử dụng cao nhưng phải bỏ yêu cầu pháp lý hoặc tạo workaround thủ công không phải thành công. KPI cần được đọc cùng chất lượng kiểm soát, dữ liệu, trải nghiệm người dùng và chi phí vòng đời.

## 16. Bài tập thực hành và hướng dẫn tự đối chiếu

### 16.1. Đề bài

Một tập đoàn giả định triển khai ERP cho ba đơn vị A, B và C. Global template đã quy định:

- Một quy trình mua hàng đầu-cuối có kiểm soát người lập và người duyệt.
- Một group CoA và định nghĩa báo cáo mua hàng nhóm.
- Role catalog, audit log và chuẩn API tích hợp.
- Lịch phát hành và regression test chung.

Các yêu cầu mới được gửi:

1. **A:** cần mẫu chứng từ bằng ngôn ngữ địa phương và một adapter ngân hàng theo định dạng file của ngân hàng đang dùng.
2. **B:** chuyên gia kế toán xác nhận có yêu cầu báo cáo pháp định riêng, nhưng chưa cung cấp tài liệu chính thức và chưa xác định ngày hiệu lực.
3. **C:** giám đốc muốn mọi đơn mua đều thêm một cấp duyệt vì “đơn vị vẫn làm vậy từ trước”.
4. **B:** hệ thống kho cũ chưa thể thay trong wave đầu; dự kiến giữ tích hợp tạm 6 tháng, có đối soát hàng ngày.
5. **A:** đề nghị đổi định nghĩa KPI mua hàng nhóm để loại các đơn hủy; các đơn vị khác hiện đang tính cả đơn hủy ở một trạng thái khác.

**Yêu cầu:**

- Phân loại từng yêu cầu thành global core, localization bắt buộc, local need, pending validation hoặc temporary exception.
- Nêu người/chuyên gia phải xác nhận và bằng chứng cần có.
- Chỉ ra các ảnh hưởng về quy trình, dữ liệu, tích hợp, báo cáo, quyền và kiểm thử.
- Đề xuất thứ tự xử lý và điều kiện để các đơn vị đủ readiness cho wave.
- Giải thích vì sao không thể tự thay đổi KPI nhóm chỉ vì một đơn vị đề xuất.

### 16.2. Gợi ý tự đối chiếu

| Yêu cầu | Phân loại ban đầu hợp lý | Bằng chứng/điều kiện cần |
|---|---|---|
| A – mẫu ngôn ngữ địa phương | Localization package | Bản dịch kiểm duyệt, format, font/encoding, chứng từ mẫu, test in/export |
| A – adapter ngân hàng | Localization/integration package | API/file spec, xác thực, mã hóa, test payment/reconciliation, retry và owner |
| B – báo cáo pháp định chưa có căn cứ | **Pending validation** | Văn bản hoặc xác nhận chính thức, phạm vi pháp nhân, ngày hiệu lực, chuyên gia chịu trách nhiệm |
| C – thêm cấp duyệt theo thói quen | Local preference / đề xuất chưa duyệt | Đánh giá rủi ro, lợi ích, số giao dịch, ảnh hưởng thời gian; cân nhắc cấu hình theo ngưỡng và adopt template |
| B – giữ WMS cũ 6 tháng | **Temporary exception** | Interface owner, control totals, reconciliation, quyền, monitoring, ngày sunset và phương án chuyển đổi |
| A – đổi KPI nhóm | Yêu cầu thay đổi **global definition**, chưa phải localization | Chủ KPI nhóm, mục đích, định nghĩa trạng thái đơn hủy, phân tích ảnh hưởng lịch sử và báo cáo; chỉ đổi khi global owner/design authority phê duyệt |

**Thứ tự xử lý:** xác minh yêu cầu B có tính bắt buộc trước khi chốt package và wave; thiết kế adapter ngân hàng của A theo chuẩn interface; phê duyệt và kiểm soát thời hạn WMS tạm của B; đánh giá nhu cầu thêm cấp duyệt ở C theo chính sách và dữ liệu; đưa thay đổi KPI của A qua governance cấp nhóm, đồng thời giữ một định nghĩa thống nhất cho các đơn vị cho đến khi có quyết định.

**Readiness:** mỗi đơn vị cần có package/version, master data, tích hợp, role/SoD, UAT, báo cáo, đào tạo, cutover, đối soát và support được xác nhận. Một yêu cầu Pending ảnh hưởng đến điều kiện bắt buộc thì đơn vị chưa thể coi là ready. Một temporary exception có thể được chấp thuận nếu có kiểm soát bù, owner, thời hạn và thẩm quyền.

## 17. Sai lầm thường gặp khi xây template và địa phương hóa

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Copy nguyên hệ thống trụ sở cho mọi đơn vị | Bỏ sót yêu cầu pháp lý, vận hành và dữ liệu địa phương | Khảo sát từng pháp nhân, phân loại và phê duyệt localization |
| Cho mỗi đơn vị tự cấu hình và phát triển | Template phân nhánh, upgrade khó, báo cáo không nhất quán | Quản trị baseline, package và change authority |
| Gọi mọi yêu cầu địa phương là bắt buộc | Phình phạm vi và tăng chi phí tùy chỉnh | Yêu cầu bằng chứng, owner, lợi ích và ngày hiệu lực |
| Coi một file export là template | Không tái tạo được quyền, quy trình, tài liệu và dependency | Đóng gói đầy đủ cấu hình, version, test, tài liệu và runbook |
| Dùng cùng CoA mà không có local mapping | Báo cáo pháp nhân hoặc hợp nhất sai | Thiết kế group/local mapping và đối soát theo kỳ |
| Dịch giao diện nhưng không test chứng từ/report | Lỗi ký tự, định dạng và ý nghĩa dữ liệu | Test ngôn ngữ trên UI, in, export, API và report |
| Để temporary exception không có ngày hết hạn | Hệ thống cũ và workaround tồn tại mãi | Có sunset, owner, control bù và kế hoạch retire |
| Chọn pilot quá đơn giản | Template không được thử các biến thể quan trọng | Chọn pilot đại diện và có phạm vi rủi ro kiểm soát được |
| Nhân rộng khi pilot chưa ổn định | Lỗi template lặp lại ở nhiều đơn vị | Đóng defect core, regression và ký release trước wave |
| Chỉ kiểm thử localization, không regression global | Package địa phương làm hỏng đơn vị khác | Test cả global baseline, local và cross-entity |
| Không quản lý configuration drift | Mỗi instance ngày càng khác nhau | Version hóa, kiểm tra drift và change request |
| Chỉ đo tỷ lệ dùng chung | Chuẩn hóa bằng cách bỏ kiểm soát hoặc tạo workaround | Đo cùng chất lượng, compliance, vận hành và TCO |

## 18. Checklist trước khi chốt template và phạm vi địa phương hóa

- [ ] Mục tiêu và phạm vi rollout theo pháp nhân, site, quy trình và module đã được xác nhận.
- [ ] Global template có process owner, design authority, version, ngày hiệu lực và baseline được phê duyệt.
- [ ] Quy trình, CoA, dữ liệu, role/SoD, tích hợp, report, vận hành và test chuẩn đã được tài liệu hóa.
- [ ] Mọi khác biệt địa phương có ID, owner, bằng chứng, phạm vi, ngày hiệu lực và phân loại.
- [ ] Yêu cầu pháp lý/thuế/chứng từ được chuyên gia địa phương xác nhận; nội dung Pending không bị coi là Pass.
- [ ] Các local package dùng cùng chuẩn bảo mật, logging, API, version và regression.
- [ ] Các temporary exception có thời hạn, kiểm soát bù và kế hoạch sunset.
- [ ] Mapping master data, local CoA/group CoA, tiền tệ, kỳ và báo cáo đã được kiểm tra.
- [ ] Quyền theo pháp nhân/site và khả năng truy cập xuyên đơn vị được kiểm thử.
- [ ] Localization register, configuration package và dependency matrix được quản lý phiên bản.
- [ ] Configuration drift được kiểm tra; mọi thay đổi ngoài baseline có phê duyệt.
- [ ] Global regression, local test và cross-entity E2E đã có kết quả và bằng chứng.
- [ ] Pilot được chọn theo tính đại diện, readiness, dữ liệu, hỗ trợ và rủi ro.
- [ ] Mỗi wave có readiness criteria, cutover plan, đối soát, rollback/forward-fix và hypercare.
- [ ] Kế hoạch hỗ trợ, đào tạo, chuyển giao và KPI sau go-live có owner/ngân sách.
- [ ] Hội đồng có thẩm quyền ký baseline, localization, ngoại lệ và điều kiện rollout.

**Ghi nhớ:** Template dùng chung tạo ra cách làm nhất quán và khả năng tái sử dụng; địa phương hóa bảo đảm hệ thống phù hợp với pháp nhân và điều kiện vận hành thực tế. Hai phần này chỉ có thể cùng tồn tại bền vững khi có **ranh giới rõ, bằng chứng, quyền quyết định, quản lý phiên bản, kiểm thử hồi quy và kế hoạch rollout theo wave**. Mỗi khác biệt cần được giải thích và duy trì có trách nhiệm, để ERP vừa hỗ trợ điều hành toàn tập đoàn vừa đáp ứng yêu cầu hợp lệ của từng đơn vị.
