# Danh mục báo cáo phục vụ vận hành, quản trị và nghĩa vụ liên quan

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt báo cáo vận hành, báo cáo quản trị, báo cáo phân tích và báo cáo phục vụ nghĩa vụ pháp định/tuân thủ.
2. Xây dựng danh mục báo cáo (report catalogue) có mã, mục đích, người dùng, owner, mức chi tiết, nguồn dữ liệu, tần suất, thời hạn và yêu cầu bảo mật.
3. Thu thập yêu cầu báo cáo theo quyết định cần hỗ trợ, quy trình nghiệp vụ, chỉ tiêu, bộ lọc, drill-down, định dạng và cách phân phối.
4. Định nghĩa KPI/measure, công thức, đơn vị, phạm vi, quy tắc thời gian và nguồn dữ liệu để các phòng ban dùng cùng một cách hiểu.
5. Xác định grain, chiều phân tích, kỳ kế toán, timezone, snapshot và nguyên tắc xử lý dữ liệu trễ hoặc điều chỉnh.
6. Thiết kế báo cáo cho mua hàng, bán hàng, kho, công nợ, tài chính, tài sản, dòng tiền, dự án và kiểm soát nội bộ.
7. Phân biệt số liệu báo cáo với số liệu sổ cái, dữ liệu phân tích và dữ liệu nộp cho cơ quan có thẩm quyền; tổ chức đối soát và quản lý phiên bản.
8. Đặt yêu cầu phân quyền theo vai trò, pháp nhân, chi nhánh, kho, trường dữ liệu và mục đích sử dụng.
9. Xác định yêu cầu phi chức năng về độ mới dữ liệu, hiệu năng, tính sẵn sàng, lưu trữ, audit và khả năng tái lập.
10. Xây dựng quy trình ưu tiên, thiết kế, kiểm thử, nghiệm thu, phát hành và thay đổi danh mục báo cáo trong dự án ERP.

Bài thuộc chương **Báo cáo và thông tin** của **ERP_IMPLEMENTATION**. Dự án ERP cần xác định người dùng cần biết điều gì, vào thời điểm nào và để đưa ra quyết định nào. Danh mục báo cáo giúp kết nối nhu cầu của các phòng ban với dữ liệu, quy trình, quyền truy cập và trách nhiệm vận hành. Một báo cáo có số liệu đúng nhưng đến sau thời hạn quyết định, không thể truy ngược chứng từ hoặc hiển thị dữ liệu vượt quyền vẫn chưa đáp ứng yêu cầu. Vì vậy, mỗi báo cáo cần có mục đích, định nghĩa chỉ tiêu, nguồn, mức chi tiết, tần suất, owner và tiêu chí nghiệm thu rõ ràng.

## 1. Vai trò của danh mục báo cáo trong triển khai ERP

Trong khảo sát và thiết kế ERP, doanh nghiệp thường nhận được nhiều yêu cầu rời rạc như “cần báo cáo doanh thu”, “cần xem công nợ”, “cần dashboard tồn kho” hoặc “cần báo cáo thuế”. Các mô tả này chưa đủ để thiết kế hoặc nghiệm thu. Cùng tên “doanh thu” có thể được hiểu là đơn hàng đã xác nhận, hàng đã giao, hóa đơn đã phát hành, doanh thu ghi nhận theo kế toán hoặc doanh thu thuần sau giảm trừ.

Danh mục báo cáo tập hợp các yêu cầu đã được chuẩn hóa để:
- Xác định báo cáo nào cần có trong phạm vi dự án.
- Phân biệt báo cáo trùng lặp và nhu cầu thực sự khác nhau.
- Xác định dữ liệu nguồn, logic tính và chủ sở hữu định nghĩa.
- Ưu tiên theo mức độ quan trọng, thời hạn và rủi ro.
- Làm căn cứ thiết kế, ước lượng, kiểm thử và nghiệm thu.
- Quản lý quyền xem, xuất và phân phối.
- Bàn giao cho đội vận hành biết ai duy trì và xử lý khi số liệu sai.

Danh mục phải được quản lý như một cấu phần của yêu cầu nghiệp vụ. Không nên để mỗi phòng ban tự tạo một file Excel riêng với công thức không được kiểm soát rồi xem các con số đó là một nguồn sự thật chung.

### 1.1. Báo cáo không chỉ là màn hình hiển thị

Một yêu cầu báo cáo có thể được cung cấp dưới nhiều hình thức:
- Báo cáo dạng bảng để tra cứu chi tiết.
- Dashboard để theo dõi xu hướng và trạng thái.
- KPI card để hiển thị chỉ tiêu chính.
- Báo cáo ngoại lệ để xử lý việc cần hành động.
- Báo cáo định kỳ dạng PDF/Excel/CSV.
- Data extract hoặc API feed cho hệ thống khác.
- Alert/notification khi vượt ngưỡng.
- Báo cáo pháp định hoặc hồ sơ nộp theo yêu cầu của cơ quan có thẩm quyền.

Hình thức chỉ là một phần. Phải xác định cùng một định nghĩa dữ liệu, quyền, thời điểm chốt và cách đối soát ở mọi kênh.

### 1.2. Báo cáo là đầu ra của quy trình và dữ liệu

Báo cáo mua hàng phụ thuộc vào đơn mua, nhận hàng, hóa đơn và nhà cung cấp. Báo cáo công nợ phụ thuộc vào hóa đơn, thanh toán, bù trừ và ngày đến hạn. Báo cáo tồn kho phụ thuộc vào giao dịch kho, UOM, vị trí, lot/serial và phương pháp định giá. Báo cáo tài chính phụ thuộc vào bút toán, kỳ, tài khoản và quy tắc ghi nhận.

Nếu dữ liệu chủ, trạng thái hoặc mapping sai, báo cáo có thể trình bày sai một cách nhất quán. Do đó, yêu cầu báo cáo phải liên kết với yêu cầu quy trình, dữ liệu, tích hợp, phân quyền và migration.

## 2. Phân loại báo cáo theo mục đích sử dụng

Ba nhóm chính thường gặp là báo cáo vận hành, báo cáo quản trị và báo cáo phục vụ nghĩa vụ/tuân thủ. Một báo cáo có thể phục vụ nhiều nhóm, nhưng cần chỉ định mục đích chính và các yêu cầu riêng.

### 2.1. Báo cáo vận hành (Operational Reports)

Báo cáo vận hành giúp người thực hiện xử lý công việc hàng ngày, phát hiện việc đang chờ và theo dõi ngoại lệ.

Đặc điểm:
- Mức chi tiết thường ở cấp giao dịch, dòng chứng từ hoặc đối tượng.
- Cần dữ liệu mới trong thời gian phù hợp với quy trình.
- Có bộ lọc để người dùng xử lý danh sách công việc.
- Có drill-down đến chứng từ hoặc hồ sơ nguồn.
- Có trạng thái và owner xử lý.
- Có thể xuất danh sách nhưng phải kiểm soát quyền và mục đích.

Ví dụ:
- Đơn bán chưa giao hoặc giao một phần.
- Đơn mua chờ phê duyệt.
- Hóa đơn nhà cung cấp chưa đối chiếu đủ.
- Lô hàng sắp hết hạn hoặc tồn dưới mức an toàn.
- Phiếu nhận hàng chưa hoàn tất.
- Công nợ đến hạn/quá hạn cần thu hồi.
- Giao dịch tích hợp lỗi hoặc đang chờ xử lý.
- Bút toán chờ duyệt hoặc chứng từ bị giữ.

### 2.2. Báo cáo quản trị (Management Reports)

Báo cáo quản trị hỗ trợ nhà quản lý theo dõi kết quả, xu hướng, năng suất, chi phí và hiệu quả sử dụng nguồn lực.

Đặc điểm:
- Tổng hợp theo kỳ, đơn vị, nhóm sản phẩm, khách hàng, nhà cung cấp hoặc kênh.
- Có xu hướng theo thời gian và so sánh kế hoạch/thực tế.
- Có KPI với công thức và ngưỡng rõ.
- Cho phép drill-down để giải thích biến động.
- Có thể kết hợp dữ liệu ERP với ngân sách, kế hoạch hoặc dữ liệu ngoài nếu được quản trị.

Ví dụ:
- Doanh thu thuần theo tháng và kênh.
- Biên lợi nhuận theo sản phẩm/khách hàng.
- Chi phí mua hàng theo nhóm hàng và nhà cung cấp.
- Vòng quay tồn kho và hàng chậm luân chuyển.
- DSO/DPO và dự báo dòng tiền.
- Ngân sách so với thực tế.
- Hiệu suất giao hàng đúng hạn, đầy đủ.
- Chi phí vận hành theo trung tâm chi phí.

### 2.3. Báo cáo pháp định và tuân thủ (Statutory/Compliance Reports)

Nhóm này phục vụ nghĩa vụ theo quy định áp dụng, kiểm toán, kiểm soát nội bộ hoặc yêu cầu của cơ quan có thẩm quyền.

Ví dụ về nhóm nội dung:
- Báo cáo tài chính theo chuẩn mực/chế độ kế toán áp dụng.
- Sổ chi tiết, sổ cái và bảng cân đối phát sinh.
- Báo cáo thuế hoặc dữ liệu hỗ trợ lập tờ khai.
- Dữ liệu hóa đơn điện tử và đối chiếu trạng thái phát hành.
- Báo cáo tài sản, khấu hao và hồ sơ kiểm kê.
- Báo cáo phục vụ kiểm toán và truy vết giao dịch.
- Báo cáo tuân thủ theo ngành hoặc theo hợp đồng.

Tên biểu mẫu, chỉ tiêu, kỳ nộp, chữ ký, định dạng và thời hạn phụ thuộc pháp nhân, ngành, loại hình doanh nghiệp, chế độ áp dụng và quy định có hiệu lực tại thời điểm báo cáo. Dự án phải nhờ bộ phận tài chính/pháp chế hoặc chuyên gia có thẩm quyền xác nhận yêu cầu hiện hành. Không lấy một mẫu cũ trên hệ thống làm căn cứ pháp lý cho kỳ mới. ERP có thể cung cấp dữ liệu và quy trình hỗ trợ, nhưng việc có báo cáo trong menu không tự động chứng minh doanh nghiệp đã tuân thủ.

### 2.4. So sánh ba nhóm

| Tiêu chí | Vận hành | Quản trị | Pháp định/tuân thủ |
|---|---|---|---|
| Câu hỏi chính | Việc gì cần xử lý ngay? | Kết quả và xu hướng ra sao? | Có đáp ứng nghĩa vụ/kiểm soát không? |
| Người dùng | Nhân viên, trưởng nhóm, điều phối | Quản lý, giám đốc, chủ ngân sách | Tài chính, pháp chế, kiểm toán, người được ủy quyền |
| Grain | Giao dịch/dòng chứng từ | Tổng hợp theo kỳ/chiều | Theo biểu mẫu, sổ hoặc chỉ tiêu được quy định |
| Tần suất | Gần thời gian thực, theo giờ/ngày | Ngày/tuần/tháng/quý | Theo kỳ và hạn quy định |
| Ưu tiên | Xử lý và SLA | Quyết định và hiệu quả | Chính xác, đầy đủ, đúng hạn, truy vết |
| Kiểm soát | Trạng thái, owner, quyền thao tác | Định nghĩa KPI, nguồn và so sánh | Phiên bản, khóa kỳ, audit và phê duyệt |

## 3. Phân biệt báo cáo, dashboard, extract và cảnh báo

Các đầu ra thông tin có cách sử dụng khác nhau.

| Loại đầu ra | Mục đích | Yêu cầu đặc trưng |
|---|---|---|
| Report | Trình bày dữ liệu có cấu trúc để tra cứu hoặc lưu hồ sơ | Bộ lọc, cột, tổng, sắp xếp, phân trang, drill-down |
| Dashboard | Theo dõi nhiều chỉ tiêu và trạng thái tổng quan | KPI, xu hướng, thời điểm cập nhật, liên kết chi tiết |
| Data extract | Chuyển dữ liệu cho phân tích hoặc hệ thống khác | Schema, encoding, lịch, kiểm soát file/API, watermark |
| Alert | Báo một điều kiện cần chú ý hoặc hành động | Ngưỡng, người nhận, chống gửi lặp, escalation |
| Regulatory output | Tạo dữ liệu/biểu mẫu phục vụ nghĩa vụ | Định dạng, phiên bản, khóa kỳ, phê duyệt, bằng chứng nộp |

Không tạo dashboard chỉ để thay thế mọi báo cáo chi tiết. Người dùng vận hành có thể cần danh sách từng chứng từ; giám đốc cần xu hướng và ngoại lệ; bộ phận pháp định cần bộ dữ liệu có thể tái lập theo kỳ. Một đầu ra có thể liên kết với đầu ra khác nhưng cần tiêu chí riêng.

## 4. Xây dựng danh mục báo cáo chuẩn

Danh mục báo cáo là danh sách được quản trị tập trung. Mỗi báo cáo có một mã duy nhất và một hồ sơ yêu cầu.

### 4.1. Trường thông tin của report catalogue

| Trường | Ý nghĩa |
|---|---|
| Report ID | Mã duy nhất, ổn định |
| Report name | Tên nghiệp vụ dễ hiểu |
| Category | Operational, Management, Statutory/Compliance |
| Business purpose | Quyết định hoặc công việc được hỗ trợ |
| Business question | Câu hỏi mà báo cáo phải trả lời |
| Primary audience | Người dùng chính |
| Owner | Người chịu trách nhiệm định nghĩa nội dung |
| Data steward | Người quản lý định nghĩa/nguồn dữ liệu |
| Process | Quy trình liên quan |
| Priority | Mức ưu tiên và lý do |
| Criticality | Mức ảnh hưởng nếu chậm/sai |
| Grain | Một dòng dữ liệu đại diện cho điều gì |
| Measures/KPIs | Chỉ tiêu và công thức |
| Dimensions | Chiều phân tích |
| Filters | Điều kiện lọc |
| Drill-down | Mức chi tiết có thể mở |
| Source systems | Hệ thống/bảng/đối tượng nguồn |
| Refresh frequency | Tần suất cập nhật |
| Data latency | Độ trễ tối đa được chấp nhận |
| Delivery channel | ERP, dashboard, email được duyệt, file, API |
| Format | Màn hình, PDF, XLSX, CSV, JSON… |
| Security classification | Phân loại dữ liệu và quyền |
| Retention | Thời gian lưu theo policy |
| Reconciliation | Cách kiểm tra số liệu |
| Acceptance criteria | Điều kiện nghiệm thu |
| Version/status | Phiên bản và trạng thái vòng đời |

### 4.2. Mã hóa và đặt tên

Mã báo cáo nên ngắn, ổn định và không gắn với tên người dùng hoặc tên file tạm. Ví dụ:
- RPT-OPS-SALES-001: đơn bán chờ giao.
- RPT-OPS-AP-002: hóa đơn nhà cung cấp chờ đối chiếu.
- RPT-MGT-FIN-001: kết quả kinh doanh theo kỳ.
- RPT-COMP-GL-001: sổ cái theo tài khoản.
- RPT-COMP-TAX-001: dữ liệu hỗ trợ lập báo cáo thuế.

Không tái sử dụng một Report ID cho nội dung hoàn toàn khác. Nếu thay đổi lớn về định nghĩa, grain hoặc nguồn, cần quản lý version và đánh giá có phải báo cáo mới hay không.

### 4.3. Mẫu hồ sơ một báo cáo

~~~yaml
report_id: RPT-OPS-AP-002
report_name: Hoa don nha cung cap cho doi chieu
category: operational
business_purpose: Theo doi hoa don can xu ly truoc khi ghi nhan/thanh toan
owner: AP_Process_Owner
audience:
  - AP_Clerk
  - AP_Supervisor
grain: one_supplier_invoice_line_or_matching_case
measures:
  - invoice_amount
  - matched_amount
  - unmatched_amount
dimensions:
  - legal_entity
  - supplier
  - purchase_order
  - receipt
  - due_date
filters:
  - invoice_status
  - match_status
  - posting_period
sources:
  - supplier_invoice
  - purchase_order
  - goods_receipt
refresh: every_30_minutes
delivery: ERP_worklist
security: finance_restricted
reconciliation: invoice_to_PO_and_receipt
acceptance:
  - source_reference_visible
  - unmatched_amount_calculated
  - access_scope_enforced
status: draft
~~~

Đây là mẫu mô tả yêu cầu, không phải cấu hình import trực tiếp. Tên kỹ thuật và giá trị thực tế phải theo chuẩn của dự án.

## 5. Thu thập yêu cầu từ người dùng nghiệp vụ

Không bắt đầu workshop bằng câu hỏi “Anh/chị muốn cột nào?”. Hãy bắt đầu từ quyết định hoặc công việc mà báo cáo phải hỗ trợ.

### 5.1. Câu hỏi khai thác

1. Ai sử dụng báo cáo và họ chịu trách nhiệm cho quyết định nào?
2. Báo cáo cần trả lời câu hỏi gì?
3. Họ cần biết kết quả tại thời điểm nào?
4. Một dòng dữ liệu đại diện cho một chứng từ, dòng chứng từ, đối tác hay một tổng hợp?
5. Những chiều nào cần lọc và so sánh?
6. Chỉ tiêu được tính theo định nghĩa nào?
7. Người dùng cần drill-down tới chứng từ hoặc đối tượng nào?
8. Báo cáo cần chạy theo lịch, theo yêu cầu hay khi có sự kiện?
9. Nếu dữ liệu trễ hoặc thiếu, người dùng cần nhìn thấy cảnh báo nào?
10. Ai xác nhận số liệu đúng và ai xử lý sai lệch?
11. Ai được xem, tải xuống hoặc nhận báo cáo?
12. Có thời hạn pháp định, SLA hoặc thời điểm chốt nào không?
13. Báo cáo hiện tại đang lấy dữ liệu từ đâu và có vấn đề gì?
14. Nếu báo cáo không có hoặc sai, tác động thực tế là gì?

### 5.2. Ghi nhận yêu cầu bằng ví dụ cụ thể

Thay vì “cần báo cáo công nợ”, ghi:
- Nhân viên AR cần danh sách hóa đơn còn mở theo khách hàng và ngày đến hạn để liên hệ thu hồi mỗi ngày.
- Trưởng tài chính cần tổng AR theo pháp nhân, tiền tệ và nhóm tuổi nợ vào đầu ngày làm việc.
- Kế toán cần drill-down từ số tổng đến hóa đơn và các khoản thu/bù trừ.
- Người dùng chỉ xem dữ liệu thuộc pháp nhân được cấp.
- Khoản thiếu due date phải xuất hiện trong nhóm “chưa xác định”, không bị gán vào “chưa đến hạn”.

Mô tả cụ thể này giúp thiết kế grain, measure, filter, security và test case.

### 5.3. Phân biệt yêu cầu thật và giải pháp người dùng đề xuất

Người dùng có thể yêu cầu một file Excel vì họ quen thao tác như vậy. Hãy làm rõ mục đích: họ cần lọc, so sánh, gửi đối tác, ký duyệt hay lưu hồ sơ? Có thể đáp ứng bằng worklist, dashboard, export có kiểm soát hoặc báo cáo định kỳ. Quyết định hình thức sau khi hiểu nhu cầu, không mặc định mọi yêu cầu đều cần một báo cáo mới.

## 6. Định nghĩa KPI, measure và business glossary

Một báo cáo quản trị chỉ đáng tin khi các chỉ tiêu được định nghĩa thống nhất.

### 6.1. Thành phần định nghĩa chỉ tiêu

Mỗi KPI/measure cần:
- Tên nghiệp vụ và tên kỹ thuật.
- Mục đích và quyết định liên quan.
- Công thức đầy đủ.
- Đơn vị đo.
- Grain và phạm vi.
- Bao gồm/loại trừ những trạng thái nào.
- Nguồn dữ liệu và trường đầu vào.
- Quy tắc thời gian, currency và timezone.
- Owner phê duyệt.
- Tần suất cập nhật.
- Ví dụ tính đúng và trường hợp biên.

### 6.2. Ví dụ KPI

| KPI | Công thức tham khảo | Lưu ý |
|---|---|---|
| Net Sales | Doanh thu ghi nhận − giảm trừ/chiết khấu theo policy | Phải chốt basis là invoice, delivery hay revenue recognition |
| Open Sales Order | Tổng lượng đặt − lượng giao − lượng hủy hợp lệ | Chỉ tính trạng thái còn mở và không cộng trùng dòng |
| Purchase Order Outstanding | Số lượng đặt − số lượng nhận − số lượng hủy/đóng hợp lệ | Xử lý nhận một phần và đơn bị đóng |
| Inventory On Hand | Tổng lượng tồn theo trạng thái/location được tính | Tách available, blocked, quality, in-transit |
| Inventory Turnover | Giá vốn hàng bán trong kỳ / tồn kho bình quân | Phải thống nhất cách tính tồn bình quân và kỳ |
| DSO | AR bình quân / doanh thu bán chịu trong kỳ × số ngày kỳ | Cần thống nhất average balance và doanh thu bán chịu |
| DPO | AP bình quân / giá trị mua chịu trong kỳ × số ngày kỳ | Không thay purchases bằng COGS nếu chưa định nghĩa |
| On-time Delivery | Số dòng giao đúng hạn / tổng dòng đủ điều kiện × 100% | Xác định ngày hẹn gốc hay ngày đã sửa được dùng |
| OTIF | Số đơn/dòng giao đúng hạn và đủ lượng / tổng đơn/dòng đủ điều kiện × 100% | Chốt grain là order hay line |
| Budget Variance | Actual − Budget | Xác định dấu dương là thuận lợi hay bất lợi theo loại chi phí/doanh thu |
| AP Due Amount | Tổng open amount có due date trong khoảng thời gian | Tách khoản thiếu due date thành nhóm riêng |

Công thức là khung tham khảo. Chủ quy trình và tài chính phải xác nhận cách tính, phạm vi và nguồn trước khi triển khai.

### 6.3. Không để cùng KPI có nhiều định nghĩa

Ví dụ “doanh thu tháng” có thể là:
- Giá trị đơn bán được xác nhận.
- Giá trị hàng đã giao.
- Giá trị hóa đơn đã phát hành.
- Doanh thu đã ghi nhận kế toán.
- Doanh thu thuần sau giảm trừ.

Các chỉ tiêu này đều hữu ích nhưng không thể dùng thay thế nhau. Nên đặt tên rõ như Order Intake, Delivered Sales, Invoiced Sales, Recognized Revenue và Net Revenue theo business glossary.

### 6.4. Quản lý business glossary

Business glossary định nghĩa thuật ngữ dùng xuyên phòng ban:
- Đơn hàng mở.
- Hóa đơn còn mở.
- Ngày đến hạn.
- Tồn khả dụng.
- Doanh thu ghi nhận.
- Giá vốn.
- Nhà cung cấp đang hoạt động.
- Hàng chậm luân chuyển.
- Giao hàng đúng hạn.
- Kỳ đã khóa.

Mỗi thuật ngữ có định nghĩa, owner, nguồn và ví dụ. Khi thuật ngữ thay đổi, phải đánh giá các báo cáo bị ảnh hưởng.

## 7. Grain, dimensions và thời gian

### 7.1. Grain là gì?

Grain xác định một dòng trong báo cáo đại diện cho đối tượng nào. Đây là quyết định thiết kế quan trọng vì grain sai có thể làm nhân đôi số tiền khi nối các bảng quan hệ một-nhiều.

Ví dụ:
- Một dòng mỗi hóa đơn.
- Một dòng mỗi dòng hóa đơn.
- Một dòng mỗi khoản thanh toán phân bổ.
- Một dòng mỗi item × warehouse × location × lot.
- Một dòng mỗi tài khoản × pháp nhân × kỳ kế toán.
- Một dòng mỗi nhân viên × kỳ lương.

Nếu báo cáo hóa đơn nối header với nhiều payment allocation rồi cộng tổng invoice amount trên từng dòng allocation, giá trị hóa đơn có thể bị nhân lên. Cần xác định grain và cách tổng hợp trước khi viết truy vấn.

### 7.2. Dimensions

Các chiều thường gặp:
- Thời gian: ngày, tuần, tháng, quý, năm, kỳ kế toán.
- Tổ chức: pháp nhân, công ty, chi nhánh, phòng ban, trung tâm chi phí.
- Đối tác: khách hàng, nhà cung cấp, nhóm đối tác, khu vực.
- Sản phẩm: item, nhóm hàng, thương hiệu, UOM.
- Kho: warehouse, location, bin, lot, serial.
- Tài chính: tài khoản, ledger, currency, dimension.
- Bán hàng: kênh, nhân viên bán, vùng, hợp đồng.
- Mua hàng: buyer, purchasing organization, supplier group.
- Trạng thái: draft, approved, posted, open, closed, cancelled.

Không đưa mọi chiều vào mọi báo cáo. Chỉ chọn chiều phục vụ câu hỏi và được phép xem.

### 7.3. Thời gian nghiệp vụ và thời gian hệ thống

Cần phân biệt:
- Document date.
- Posting date.
- Due date.
- Delivery date.
- Created/updated timestamp.
- Effective date.
- Snapshot/cut-off timestamp.

Báo cáo tồn kho tại thời điểm chốt cần biết snapshot hoặc cách tái dựng giao dịch đến thời điểm đó. Báo cáo doanh thu kế toán thường dựa trên posting date hoặc rule ghi nhận đã được duyệt, không mặc định dựa trên ngày tạo đơn.

### 7.4. Kỳ kế toán và timezone

- Kỳ kế toán có thể khác tháng dương lịch.
- Ngày chốt cần có timezone.
- Timestamp UTC phải được chuyển theo quy tắc nghiệp vụ trước khi nhóm ngày.
- Kỳ đã khóa phải được xử lý theo quyền và quy trình điều chỉnh.
- Báo cáo lịch sử cần có khả năng tái lập theo phiên bản dữ liệu và kỳ.

Nếu báo cáo cuối tháng chạy sau khi có điều chỉnh, phải phân biệt số liệu ban đầu, số liệu đã điều chỉnh và thời điểm phát hành lại.

## 8. Danh mục báo cáo vận hành theo quy trình

Dưới đây là danh mục khởi điểm cho workshop. Dự án cần chọn báo cáo theo phạm vi module, mức trưởng thành quy trình và yêu cầu thực tế.

### 8.1. Bán hàng và Order-to-Cash

| Report ID | Tên báo cáo | Mục đích | Grain/chiều chính | Tần suất gợi ý |
|---|---|---|---|---|
| RPT-OPS-SAL-001 | Đơn bán chờ xử lý | Theo dõi đơn mới, chờ duyệt, chờ xác nhận | Order/line, customer, sales org | Gần thời gian thực/giờ |
| RPT-OPS-SAL-002 | Đơn bán còn lượng chưa giao | Điều phối giao hàng và tồn khả dụng | Order line, item, warehouse, due date | Hàng ngày |
| RPT-OPS-SAL-003 | Giao hàng trễ | Xử lý cam kết giao hàng quá hạn | Delivery/order line, customer, route | Hàng ngày |
| RPT-OPS-SAL-004 | Hóa đơn chờ phát hành/ghi nhận | Theo dõi giao hàng chưa lập hóa đơn | Delivery/invoice reference | Hàng ngày |
| RPT-OPS-SAL-005 | Đơn bị giữ tín dụng/giá | Xử lý ngoại lệ trước giao hàng | Order, hold reason, approver | Gần thời gian thực |
| RPT-OPS-AR-001 | Công nợ đến hạn và quá hạn | Ưu tiên thu hồi nợ | Open item, BP, due date | Hàng ngày |
| RPT-OPS-AR-002 | Tiền thu chưa phân bổ | Phân bổ receipt đúng hóa đơn | Receipt/allocation | Hàng ngày |
| RPT-OPS-AR-003 | Tranh chấp và write-off chờ duyệt | Theo dõi hồ sơ ngoại lệ | Case/document, owner | Hàng ngày |

### 8.2. Mua hàng và Procure-to-Pay

| Report ID | Tên báo cáo | Mục đích | Grain/chiều chính | Tần suất gợi ý |
|---|---|---|---|---|
| RPT-OPS-PUR-001 | Yêu cầu mua chờ duyệt | Theo dõi backlog phê duyệt | Purchase requisition | Theo giờ/ngày |
| RPT-OPS-PUR-002 | Đơn mua còn chưa nhận | Điều phối nhà cung cấp và kho | PO line, supplier, item, warehouse | Hàng ngày |
| RPT-OPS-PUR-003 | Nhận hàng thiếu/thừa | Xử lý chênh lệch nhận hàng | Receipt line, PO line | Hàng ngày |
| RPT-OPS-PUR-004 | Hóa đơn chờ matching | Đối chiếu PO–receipt–invoice | Invoice line/matching case | Theo giờ/ngày |
| RPT-OPS-PUR-005 | Nhà cung cấp và thay đổi nhạy cảm | Review thay đổi master/bank | Supplier change event | Theo sự kiện/hàng ngày |
| RPT-OPS-AP-001 | Khoản phải trả đến hạn | Lập kế hoạch thanh toán | AP open item, BP, due date | Hàng ngày |
| RPT-OPS-AP-002 | Payment proposal chờ duyệt | Theo dõi lệnh chi | Payment batch/line | Theo giờ/ngày |
| RPT-OPS-AP-003 | Hóa đơn bị giữ/tranh chấp | Giao owner xử lý | Invoice, block reason | Hàng ngày |

### 8.3. Kho và Inventory

| Report ID | Tên báo cáo | Mục đích | Grain/chiều chính | Tần suất gợi ý |
|---|---|---|---|---|
| RPT-OPS-INV-001 | Tồn kho hiện tại | Theo dõi lượng theo vị trí và trạng thái | Item × warehouse × location × lot | Gần thời gian thực/giờ |
| RPT-OPS-INV-002 | Tồn dưới mức an toàn | Cảnh báo cần bổ sung hàng | Item × warehouse | Hàng ngày |
| RPT-OPS-INV-003 | Hàng chậm luân chuyển | Xác định tồn lâu không phát sinh | Item/location, last movement date | Hàng tuần |
| RPT-OPS-INV-004 | Lot/serial và hạn sử dụng | Quản lý truy xuất và hàng sắp hết hạn | Lot/serial, expiry date | Hàng ngày |
| RPT-OPS-INV-005 | Chênh lệch kiểm kê | Xử lý sai lệch vật lý và hệ thống | Count line, item, location | Theo đợt kiểm kê |
| RPT-OPS-INV-006 | Giao dịch kho lỗi/chưa hoàn tất | Xử lý transfer, issue, receipt pending | Material document/transaction | Theo giờ/ngày |

### 8.4. Tài chính và Record-to-Report

| Report ID | Tên báo cáo | Mục đích | Grain/chiều chính | Tần suất gợi ý |
|---|---|---|---|---|
| RPT-OPS-FIN-001 | Bút toán chờ duyệt/ghi sổ | Kiểm soát backlog kế toán | Journal header/line | Hàng ngày |
| RPT-OPS-FIN-002 | Bút toán lỗi hoặc bị từ chối | Giao người sửa và chạy lại | Journal/validation error | Hàng ngày |
| RPT-OPS-FIN-003 | Kỳ kế toán và giao dịch ngoại lệ | Theo dõi close checklist | Ledger/accounting period | Hàng ngày cuối kỳ |
| RPT-OPS-FIN-004 | Đối chiếu tài khoản chưa hoàn tất | Quản lý reconciliation | Account/reconciliation item | Hàng ngày/tháng |
| RPT-OPS-FIN-005 | Giao dịch tích hợp tài chính chưa đối soát | Xác định chênh lệch nguồn–đích | Interface event/document | Theo giờ/ngày |

## 9. Danh mục báo cáo quản trị

Báo cáo quản trị thường tổng hợp nhiều quy trình. Cần xác định chỉ tiêu và nguồn gốc rõ để tránh các phòng ban đưa ra số liệu khác nhau.

| Report ID | Tên báo cáo | Câu hỏi quản trị | Chỉ tiêu/chiều chính | Tần suất |
|---|---|---|---|---|
| RPT-MGT-CEO-001 | Tổng quan hoạt động doanh nghiệp | Kết quả và điểm nghẽn chính là gì? | Doanh thu, lợi nhuận, đơn hàng, tồn, dòng tiền | Ngày/tuần/tháng |
| RPT-MGT-SAL-001 | Doanh thu và biên lợi nhuận | Sản phẩm/kênh/khách hàng nào đóng góp? | Net sales, gross margin, quantity | Tháng |
| RPT-MGT-SAL-002 | Pipeline và backlog | Cơ hội/đơn hàng còn lại bao nhiêu? | Order intake, open order, expected delivery | Tuần/tháng |
| RPT-MGT-PUR-001 | Chi tiêu mua hàng | Chi phí tập trung ở đâu? | Spend, supplier, category, contract | Tháng |
| RPT-MGT-PUR-002 | Hiệu quả nhà cung cấp | Nhà cung cấp đáp ứng cam kết thế nào? | On-time, in-full, quality, price variance | Tháng/quý |
| RPT-MGT-INV-001 | Vòng quay và tuổi tồn kho | Vốn tồn kho đang nằm ở đâu? | Inventory value, turnover, aging | Tuần/tháng |
| RPT-MGT-INV-002 | Hàng thiếu và mức phục vụ | Có nguy cơ thiếu hàng nào? | Stockout, fill rate, safety stock | Ngày/tuần |
| RPT-MGT-FIN-001 | Kết quả kinh doanh | Doanh thu, chi phí, lợi nhuận thay đổi thế nào? | P&L theo kỳ/đơn vị | Tháng |
| RPT-MGT-FIN-002 | Bảng cân đối và vốn lưu động | Tài sản/nợ và vốn lưu động ra sao? | Balance sheet, AR, AP, inventory | Tháng |
| RPT-MGT-FIN-003 | Dự báo dòng tiền | Nhu cầu tiền trong các tuần tới? | Opening cash, inflow, outflow, closing forecast | Tuần |
| RPT-MGT-FIN-004 | Ngân sách so với thực tế | Đơn vị nào vượt ngân sách? | Budget, actual, variance, forecast | Tháng |
| RPT-MGT-FIN-005 | DSO/DPO và vốn lưu động | Chu kỳ thu tiền/trả tiền thế nào? | DSO, DPO, AR/AP aging | Tháng |
| RPT-MGT-FA-001 | Tài sản và khấu hao | Giá trị và biến động tài sản? | Cost, accumulated depreciation, NBV | Tháng |
| RPT-MGT-OPS-001 | Hiệu suất quy trình | Công việc có đúng SLA? | Cycle time, backlog, exception rate | Tuần/tháng |

Các báo cáo CEO hoặc dashboard tổng quan không nên trộn số liệu chưa cùng định nghĩa. Ví dụ doanh thu hóa đơn và doanh thu ghi nhận phải được hiển thị riêng hoặc ghi rõ basis.

## 10. Danh mục báo cáo pháp định, kiểm toán và tuân thủ

Danh mục này phải được bộ phận có thẩm quyền xác nhận theo pháp nhân và quy định áp dụng. Bảng dưới đây mô tả nhóm yêu cầu, không khẳng định tên hoặc mẫu biểu pháp lý cụ thể.

| Report ID | Nhóm đầu ra | Mục đích | Owner nghiệp vụ | Kiểm soát chính |
|---|---|---|---|---|
| RPT-COMP-FIN-001 | Báo cáo tài chính | Tổng hợp số liệu theo chế độ áp dụng | Chief Accountant/Finance Controller | Khóa kỳ, đối soát GL, phê duyệt |
| RPT-COMP-GL-001 | Sổ cái và sổ chi tiết | Truy vết phát sinh theo tài khoản | General Ledger Owner | Đầy đủ bút toán, phân quyền |
| RPT-COMP-TAX-001 | Dữ liệu hỗ trợ kê khai thuế | Tổng hợp dữ liệu theo nghĩa vụ thuế | Tax Manager | Mapping chỉ tiêu, đối soát hóa đơn |
| RPT-COMP-EINV-001 | Hóa đơn điện tử và trạng thái | Kiểm soát phát hành/điều chỉnh/thay thế | E-invoice Process Owner | Trạng thái nhà cung cấp dịch vụ, audit |
| RPT-COMP-ASSET-001 | Sổ tài sản và khấu hao | Theo dõi tài sản, biến động và khấu hao | Fixed Asset Accountant | Nguyên giá, hao mòn, kiểm kê |
| RPT-COMP-AUD-001 | Hồ sơ truy vết giao dịch | Cung cấp bằng chứng kiểm toán | Internal Control/Audit | Lineage, log, quyền truy cập |
| RPT-COMP-REG-001 | Báo cáo theo ngành/giấy phép | Đáp ứng yêu cầu chuyên ngành nếu có | Compliance Owner | Phiên bản quy định và xác nhận pháp chế |
| RPT-COMP-RET-001 | Hồ sơ lưu trữ và chứng từ | Chứng minh khả năng lưu và truy xuất | Records Owner | Retention, integrity, access log |

### 10.1. Quản lý quy định và phiên bản

Đối với mỗi đầu ra pháp định:
- Ghi cơ quan/đối tượng nhận theo yêu cầu được xác minh.
- Ghi căn cứ, phiên bản và ngày hiệu lực do owner/pháp chế xác nhận.
- Ghi pháp nhân, kỳ, phạm vi dữ liệu.
- Ghi mẫu/định dạng và cách nộp theo quy trình được phê duyệt.
- Xác định người lập, người kiểm tra, người ký và người nộp.
- Lưu file đã phát hành, bằng chứng nộp/nhận và lịch sử điều chỉnh.
- Đánh giá tác động khi quy định hoặc mẫu thay đổi.

Không hard-code biểu mẫu pháp định vào báo cáo quản trị. Khi quy định thay đổi, phải có quy trình đánh giá, phê duyệt và kiểm thử phiên bản mới.

### 10.2. Báo cáo hỗ trợ tuân thủ không đồng nghĩa đã nộp

Cần phân biệt:
- Báo cáo nội bộ dùng để chuẩn bị số liệu.
- File xuất theo định dạng được chấp nhận.
- Hồ sơ đã được người có thẩm quyền kiểm tra/ký.
- Hồ sơ đã gửi.
- Hồ sơ đã được cơ quan/đơn vị nhận xác nhận.
- Hồ sơ bị từ chối hoặc cần điều chỉnh.

Trạng thái “đã xuất file” không được hiển thị thành “đã nộp”. Hệ thống cần lưu trạng thái và bằng chứng riêng cho từng bước.

## 11. Thiết kế nguồn dữ liệu và lineage

Một báo cáo cần chỉ ra dữ liệu đến từ đâu, được biến đổi thế nào và ai chịu trách nhiệm.

### 11.1. Nguồn dữ liệu có thẩm quyền

Ví dụ:
- GL/subledger là nguồn cho số dư kế toán đã ghi sổ.
- Sales order là nguồn cho backlog đơn bán, nhưng không phải mặc định là doanh thu kế toán.
- Goods movement là nguồn cho biến động kho; snapshot/stock ledger là nguồn cho tồn tại thời điểm.
- AP/AR open item là nguồn cho khoản còn mở và aging.
- Fixed asset register là nguồn cho nguyên giá, khấu hao và giá trị còn lại.
- Workflow log là nguồn cho trạng thái phê duyệt.
- Bank statement/reconciliation là nguồn đối chiếu số dư ngân hàng theo quy trình.

Có thể có nhiều hệ thống tham gia. Khi đó, cần chỉ rõ hệ thống nào có thẩm quyền cho từng trường hoặc chỉ tiêu, cách xử lý chênh lệch và thời điểm đồng bộ.

### 11.2. Lineage

Lineage cần trả lời:
- Chỉ tiêu được tính từ bảng/đối tượng nào?
- Những trạng thái nào được bao gồm hoặc loại trừ?
- Mapping/crosswalk phiên bản nào được dùng?
- Quy tắc chuyển đổi và tổng hợp nào áp dụng?
- Dữ liệu được cập nhật lúc nào?
- Ai thay đổi logic và ai phê duyệt?
- Có thể truy từ KPI đến chứng từ gốc không?

Ví dụ KPI “Open PO Value” cần liên kết từ PO header/line, số lượng đặt, số lượng nhận, số lượng hủy, đơn giá, currency và trạng thái. Nếu chỉ lấy tổng PO amount trừ invoice amount, kết quả có thể sai khi nhận hàng chưa lập hóa đơn hoặc hóa đơn không phản ánh lượng còn phải nhận.

### 11.3. Sơ đồ từ nguồn tới báo cáo

~~~mermaid
flowchart LR
    A["ERP transactions<br/>Sales, Purchase, Inventory, Finance"] --> D["Data integration / staging"]
    B["Master data<br/>BP, Item, Organization, Account"] --> D
    C["External sources<br/>Budget, Bank, Compliance"] --> D
    D --> E["Validation, mapping, reconciliation"]
    E --> F["Curated reporting model / semantic layer"]
    F --> G["Operational reports"]
    F --> H["Management dashboards"]
    F --> I["Compliance/statutory outputs"]
    G --> J["Business users and worklists"]
    H --> K["Managers and executives"]
    I --> L["Authorized reviewers / recipients"]
~~~

Báo cáo cần thể hiện thời điểm cập nhật và trạng thái dữ liệu. Nếu nguồn bên ngoài chưa đồng bộ, không nên hiển thị số tổng như thể đã đầy đủ.

## 12. Định nghĩa và kiểm soát chất lượng dữ liệu báo cáo

### 12.1. Kiểm tra chất lượng

- Completeness: có đủ bản ghi và trường bắt buộc?
- Accuracy: giá trị có đúng theo nguồn có thẩm quyền?
- Validity: kiểu, miền giá trị và định dạng hợp lệ?
- Consistency: cùng chỉ tiêu có cùng định nghĩa giữa các báo cáo?
- Uniqueness: không nhân đôi khi join hoặc nạp?
- Timeliness: dữ liệu có mới đúng SLA?
- Referential integrity: đối tượng và chứng từ tham chiếu tồn tại?
- Reconciliation: tổng và chi tiết có khớp theo rule?

### 12.2. Dữ liệu trễ và trạng thái cập nhật

Mỗi báo cáo quan trọng cần hiển thị:
- Last successful refresh.
- Data as-of timestamp.
- Nguồn đã đồng bộ và nguồn đang chậm.
- Trạng thái hoàn tất/chưa hoàn tất.
- Cảnh báo nếu vượt độ trễ cho phép.
- Người/nhóm xử lý lỗi refresh.

Một dashboard được tải thành công nhưng dữ liệu đã cũ từ hôm trước không nên hiển thị trạng thái xanh như thể dữ liệu mới. Tình trạng refresh và tình trạng nghiệp vụ phải được phân biệt.

### 12.3. Đối soát báo cáo

Ví dụ:
- Tổng AR trong báo cáo phải khớp subledger và tài khoản đối chiếu GL theo cùng pháp nhân, currency và cut-off.
- Tồn kho theo item/location phải khớp stock ledger/snapshot.
- Doanh thu ghi nhận phải khớp nguồn kế toán đã xác định, không dùng tổng đơn hàng thay thế.
- Số hóa đơn phát hành phải khớp trạng thái hệ thống hóa đơn theo thời điểm đối soát.
- Budget variance phải dùng cùng phiên bản ngân sách và cùng kỳ.

Không chỉ so tổng toàn doanh nghiệp. Cần so theo các chiều trọng yếu để tránh hai sai lệch bù trừ nhau.

## 13. Bảo mật, phân quyền và phân phối báo cáo

Báo cáo có thể tập trung nhiều dữ liệu nhạy cảm. Quyền xem báo cáo phải tuân theo quyền dữ liệu, không chỉ quyền truy cập menu.

### 13.1. Các lớp kiểm soát

- Role-based access: quyền theo vai trò.
- Row-level security: giới hạn dòng theo pháp nhân, chi nhánh, kho, bộ phận hoặc danh mục đối tác.
- Column/field-level security: ẩn hoặc che thông tin ngân hàng, lương, thông tin cá nhân.
- Purpose limitation: chỉ dùng dữ liệu theo mục đích được phê duyệt.
- Export control: kiểm soát tải file, số dòng, định dạng và watermark nếu cần.
- Distribution control: xác minh người nhận và nhóm nhận.
- Audit: ghi người xem/xuất/chia sẻ khi dữ liệu hoặc policy yêu cầu.

### 13.2. Quyền xem và quyền xuất khác nhau

Một nhân viên có thể được xem báo cáo tổng hợp nhưng không được export dữ liệu chi tiết. Người quản lý có thể xem số liệu toàn bộ bộ phận nhưng không được xem tài khoản ngân hàng đầy đủ. Người dùng có quyền ở WH-01 không mặc nhiên được xem WH-02.

Cần test quyền trên:
- UI/report viewer.
- Export Excel/CSV/PDF.
- API/data extract.
- Email subscription.
- Drill-down và link chứng từ.
- Dashboard tổng hợp và bộ lọc.
- Scheduled report chạy bằng service account.

Không gửi báo cáo có dữ liệu nhạy cảm tới danh sách email không được xác minh. Không đặt file export trong thư mục dùng chung không có phân quyền.

### 13.3. SoD trong quy trình báo cáo

Người định nghĩa KPI hoặc thay đổi logic báo cáo trọng yếu không nên tự phê duyệt thay đổi đó nếu có rủi ro ảnh hưởng báo cáo tài chính/tuân thủ. Người tạo dữ liệu nguồn không nên tự xác nhận độc lập rằng báo cáo đối soát dữ liệu đó là đúng. Cần tách người xây dựng, người kiểm thử, owner nghiệp vụ và người phát hành với báo cáo có mức độ trọng yếu phù hợp.

## 14. Yêu cầu phi chức năng

Ngoài logic và nội dung, cần ghi rõ chất lượng dịch vụ của báo cáo.

| Nhóm | Câu hỏi cần xác định |
|---|---|
| Freshness | Dữ liệu được cập nhật tối đa trễ bao lâu? |
| Performance | Thời gian phản hồi P95 cho bộ lọc phổ biến là bao nhiêu? |
| Availability | Báo cáo cần sẵn sàng trong khung giờ nào? |
| Volume | Số dòng, số người dùng đồng thời, lịch sử cần truy vấn? |
| Scalability | Khối lượng tăng thì có giữ SLA không? |
| Accuracy | Ngưỡng sai lệch và đối soát nào bắt buộc? |
| Security | Quyền theo role, row, field và export ra sao? |
| Auditability | Có log truy cập, thay đổi và phát hành không? |
| Retention | Lưu dữ liệu, file và log trong bao lâu theo policy? |
| Recoverability | Có thể tái tạo báo cáo sau sự cố hoặc phát hành lại không? |
| Accessibility | Có hỗ trợ người dùng cần định dạng/trợ năng phù hợp? |
| Usability | Có bộ lọc, phân trang, drill-down và ngôn ngữ phù hợp? |

### 14.1. Ví dụ SLA báo cáo

Một báo cáo vận hành đơn hàng có thể yêu cầu dữ liệu cập nhật mỗi 15 phút và phản hồi P95 dưới 5 giây với bộ lọc phổ biến. Báo cáo tài chính cuối tháng có thể ưu tiên tính tái lập, kiểm soát kỳ và đối soát hơn cập nhật từng phút. Đây là ví dụ để định nghĩa SLA, không phải ngưỡng mặc định cho mọi hệ thống.

Cần đo trên khối lượng và số người dùng thực tế dự kiến. Không cam kết thời gian phản hồi chỉ dựa trên dữ liệu mẫu rất nhỏ.

### 14.2. Lịch chạy và phụ thuộc

Báo cáo có thể phụ thuộc vào:
- Hoàn tất batch tích hợp.
- Chốt kho hoặc chốt sổ.
- Hoàn tất đối soát.
- Đồng bộ dữ liệu ngân hàng.
- Chạy phân bổ chi phí.
- Hoàn thành snapshot cuối ngày.
- Cập nhật dữ liệu ngân sách.

Lịch báo cáo phải mô tả dependency và cách xử lý khi job trước thất bại. Nếu báo cáo được chạy trước khi batch nguồn hoàn tất, cần hiển thị rõ dữ liệu chưa đầy đủ.

## 15. Phân phối, đăng ký nhận và cảnh báo

### 15.1. Phân phối báo cáo

Các kênh có thể gồm:
- Màn hình ERP.
- Dashboard trên nền tảng phân tích được duyệt.
- Email nội bộ có kiểm soát.
- Kho file có phân quyền.
- API/data service.
- Hồ sơ điện tử hoặc hệ thống lưu trữ chính thức.

Cần ghi người nhận, lịch, định dạng, quyền và owner. Không dùng email đại trà cho báo cáo chứa dữ liệu cá nhân hoặc tài chính nhạy cảm nếu chưa có cơ chế bảo vệ.

### 15.2. Subscription

Một subscription nên có:
- Report ID và version.
- Người đăng ký/nhóm nhận.
- Bộ lọc và phạm vi tổ chức.
- Lịch chạy và timezone.
- Định dạng.
- Kênh phân phối.
- Ngày bắt đầu/kết thúc.
- Điều kiện tự hết hạn hoặc review.
- Owner và audit.

Khi người dùng chuyển vị trí hoặc nghỉ việc, subscription và quyền nhận báo cáo phải được rà soát như quyền truy cập khác.

### 15.3. Alert và escalation

Một cảnh báo cần:
- Điều kiện kích hoạt.
- Ngưỡng và thời gian duy trì điều kiện.
- Người nhận và người xử lý.
- Chống gửi lặp.
- Mức ưu tiên.
- Thời hạn xử lý.
- Quy tắc escalation.
- Liên kết tới report/worklist để hành động.

Ví dụ, cảnh báo tồn dưới mức an toàn không nên chỉ gửi email; cần liên kết tới item/warehouse, lượng hiện tại, nhu cầu dự kiến và người phụ trách. Nếu điều kiện vẫn tồn tại, cần cơ chế nhắc lại có kiểm soát, tránh tạo hàng trăm cảnh báo trùng.

## 16. Quản lý vòng đời báo cáo và thay đổi

Danh mục báo cáo phải được quản lý từ lúc đề xuất tới khi ngừng sử dụng.

### 16.1. Trạng thái vòng đời

- Proposed: mới được đề xuất.
- Assessed: đã làm rõ mục đích, trùng lặp và ưu tiên.
- Approved: owner phê duyệt yêu cầu.
- Designed: đã có đặc tả dữ liệu và giao diện.
- Built: đã phát triển.
- Tested: đã kiểm thử.
- Accepted: owner nghiệm thu.
- Published: phát hành cho người dùng.
- Deprecated: ngừng khuyến nghị sử dụng, có kế hoạch thay thế.
- Retired: đã ngừng và lưu hồ sơ theo policy.

Không xóa báo cáo lịch sử chỉ vì đã thay thế; cần giữ tham chiếu, thời gian hiệu lực và dữ liệu phát hành theo chính sách lưu trữ.

### 16.2. Quản lý thay đổi

Thay đổi có thể ảnh hưởng:
- Công thức KPI.
- Grain.
- Nguồn dữ liệu.
- Mapping hoặc crosswalk.
- Bộ lọc.
- Phạm vi bảo mật.
- Lịch refresh.
- Mẫu/định dạng pháp định.
- Người nhận hoặc kênh phân phối.

Mỗi thay đổi cần change request, phân tích tác động, version, test hồi quy, phê duyệt và ngày hiệu lực. Nếu công thức KPI thay đổi giữa kỳ, phải ghi rõ báo cáo cũ và mới có so sánh trực tiếp được hay không.

### 16.3. Ngừng báo cáo trùng lặp

Nếu hai báo cáo có cùng mục đích và định nghĩa, có thể hợp nhất. Nhưng phải xác minh:
- Cùng grain và filter?
- Cùng nguồn và thời điểm cập nhật?
- Cùng quyền truy cập?
- Cùng công thức và trạng thái?
- Người dùng có nhu cầu khác nhau thật không?

Không gộp hai báo cáo chỉ vì tên giống nhau. Ngược lại, không tạo báo cáo mới nếu một báo cáo hiện có có thể đáp ứng bằng bộ lọc hoặc view được quản trị.

## 17. Quy trình triển khai yêu cầu báo cáo trong dự án ERP

~~~mermaid
flowchart TD
    A["Thu thập nhu cầu và quyết định nghiệp vụ"] --> B["Chuẩn hóa report catalogue"]
    B --> C["Xác định owner, priority và criticality"]
    C --> D["Định nghĩa KPI, grain, dimensions, filters"]
    D --> E["Xác định nguồn, lineage, security và SLA"]
    E --> F["Thiết kế report/data model"]
    F --> G["Build và unit test"]
    G --> H["UAT với dữ liệu đại diện"]
    H --> I{"Số liệu, quyền và SLA đạt?"}
    I -- "Không" --> J["Defect, sửa và regression"]
    J --> H
    I -- "Có" --> K["Owner sign-off và publish"]
    K --> L["Theo dõi, support và change control"]
~~~

### 17.1. Các bước thực hiện

1. Thu thập danh sách báo cáo hiện tại, file Excel, dashboard và yêu cầu mới.
2. Phỏng vấn người dùng theo quyết định và công việc.
3. Xác định report ID, mục đích, audience, owner và priority.
4. Phân loại vận hành, quản trị hoặc pháp định/tuân thủ.
5. Định nghĩa grain, measures, dimensions, filter và drill-down.
6. Chọn nguồn có thẩm quyền và mô tả lineage.
7. Xác định quyền, bảo mật, lịch, SLA, retention và phân phối.
8. Ước lượng effort, dependency và phạm vi release.
9. Thiết kế, phát triển và kiểm thử kỹ thuật.
10. UAT với owner và đối soát số liệu.
11. Phê duyệt, phát hành và hướng dẫn người dùng.
12. Theo dõi chất lượng, thay đổi và vòng đời báo cáo.

### 17.2. Ưu tiên danh mục

Có thể chấm theo:
- Mức bắt buộc pháp định/kiểm soát.
- Tác động tới vận hành hoặc tiền.
- Số lượng người dùng.
- Tần suất sử dụng.
- Mức độ cấp thiết.
- Rủi ro nếu sai/chậm.
- Mức sẵn sàng dữ liệu.
- Chi phí và độ phức tạp.

Không ưu tiên chỉ dựa vào việc lãnh đạo yêu cầu dashboard đẹp. Báo cáo có thể ít người dùng nhưng kiểm soát nghĩa vụ hoặc số dư trọng yếu vẫn có độ ưu tiên cao.

## 18. Kiểm thử và nghiệm thu báo cáo

### 18.1. Các lớp kiểm thử

- Unit test: công thức, phép tính, lọc và xử lý null.
- Data test: completeness, duplicate, reference và reconciliation.
- Integration test: dữ liệu từ các hệ thống nguồn tới reporting model.
- Security test: role, row-level, field-level, export và subscription.
- Performance test: thời gian phản hồi, concurrency, volume.
- UAT: người dùng xác nhận câu hỏi nghiệp vụ và cách dùng.
- Regression test: thay đổi logic không làm hỏng báo cáo khác.
- Compliance review: mẫu, phiên bản, chữ ký và quy trình nộp khi áp dụng.

### 18.2. Tiêu chí nghiệm thu mẫu

| Mã | Tiêu chí | Bằng chứng |
|---|---|---|
| AC-RPT-01 | Báo cáo có mục đích, audience, owner và report ID | Report catalogue |
| AC-RPT-02 | KPI có công thức, đơn vị và phạm vi | KPI dictionary |
| AC-RPT-03 | Grain và dimensions không gây nhân đôi dữ liệu | Data model/test |
| AC-RPT-04 | Bộ lọc và drill-down hoạt động đúng | UAT evidence |
| AC-RPT-05 | Số liệu khớp nguồn có thẩm quyền theo cut-off | Reconciliation report |
| AC-RPT-06 | Dữ liệu trễ được hiển thị và cảnh báo đúng | Refresh timestamp test |
| AC-RPT-07 | Quyền row/field/export được thực thi | Security test |
| AC-RPT-08 | SLA hiệu năng và freshness đạt trên volume đại diện | Performance report |
| AC-RPT-09 | Lịch và phân phối đúng người nhận | Schedule/subscription test |
| AC-RPT-10 | Báo cáo pháp định có version và sign-off khi áp dụng | Compliance approval |
| AC-RPT-11 | Có lineage, audit và lịch sử thay đổi | Change/audit evidence |
| AC-RPT-12 | Owner xác nhận nội dung và sẵn sàng vận hành | UAT sign-off |

### 18.3. Đối soát độc lập

Người xây báo cáo không nên là người duy nhất xác nhận số liệu. Dùng nguồn độc lập hoặc phép tính kiểm tra riêng cho các chỉ tiêu trọng yếu. Ví dụ:
- Tổng AR theo báo cáo so với subledger/GL.
- Tồn theo item/location so với stock ledger.
- Doanh thu ghi nhận so với tài khoản doanh thu theo cùng kỳ.
- Ngân sách so với phiên bản ngân sách được phê duyệt.
- Hóa đơn phát hành so với trạng thái từ hệ thống hóa đơn.

Khi có chênh lệch, cần xác định do thời điểm refresh, trạng thái, currency, mapping, grain hay lỗi công thức. Không sửa số báo cáo thủ công để ép khớp mà không sửa nguồn/quy tắc và lưu audit.

## 19. Bài tập thực hành: xây dựng danh mục báo cáo cho doanh nghiệp phân phối

### Đề bài

Công ty Minh Phát triển khai ERP cho hoạt động mua hàng, bán hàng, kho và tài chính. Các nhu cầu được ghi nhận:

1. Nhân viên bán hàng cần danh sách đơn bán còn lượng chưa giao để phối hợp kho mỗi buổi sáng.
2. Trưởng bán hàng cần doanh thu thuần và biên lợi nhuận theo tháng, kênh và nhóm sản phẩm.
3. Nhân viên AR cần hóa đơn đến hạn/quá hạn theo khách hàng mỗi ngày.
4. Trưởng tài chính cần bảng cân đối và kết quả kinh doanh sau khi khóa kỳ.
5. Nhân viên mua hàng cần đơn mua chờ duyệt và đơn còn chưa nhận.
6. Trưởng mua hàng cần chi tiêu theo nhà cung cấp/nhóm hàng và tỷ lệ giao hàng đúng hạn.
7. Trưởng kho cần tồn theo item, kho, vị trí và trạng thái; cảnh báo dưới mức an toàn.
8. Kế toán AP cần hóa đơn chờ đối chiếu PO–receipt–invoice.
9. Kế toán tài sản cần nguyên giá, khấu hao và giá trị còn lại theo kỳ.
10. Bộ phận thuế cần dữ liệu hỗ trợ lập hồ sơ theo quy định áp dụng; Finance/Tax Owner sẽ xác nhận mẫu và phiên bản hiện hành.
11. Kiểm toán nội bộ cần truy vết người tạo, sửa, duyệt và ghi sổ giao dịch.
12. Giám đốc cần dashboard tổng quan nhưng chỉ xem dữ liệu trong phạm vi được phân quyền.

Thông tin bổ sung:
- Đơn bán có header và nhiều line.
- Một PO có thể nhận hàng nhiều lần.
- Hóa đơn có thể thanh toán một phần.
- Tồn kho có nhiều kho, vị trí, lot và trạng thái chất lượng.
- Một số báo cáo cần dữ liệu gần thời gian thực; báo cáo tài chính cần chạy sau khi hoàn tất close.
- Báo cáo AR/AP có thông tin thương mại và đối tác nhạy cảm.
- Không có mẫu biểu pháp định cụ thể được cung cấp trong bài tập.

**Yêu cầu:**

1. Phân loại 12 nhu cầu thành vận hành, quản trị hoặc pháp định/tuân thủ.
2. Đề xuất report ID và owner cho từng báo cáo.
3. Chọn grain và ít nhất ba dimensions cho sáu báo cáo tiêu biểu.
4. Định nghĩa công thức cho Open Sales Order, AR Aging, Inventory On Hand, OTIF và Gross Margin.
5. Xác định nguồn có thẩm quyền và cách đối soát cho từng chỉ tiêu.
6. Đề xuất tần suất, độ mới dữ liệu và người nhận.
7. Xác định quyền xem/xuất đối với AR/AP và dashboard giám đốc.
8. Nêu điều kiện nghiệm thu báo cáo thuế khi chưa có mẫu pháp định cụ thể.

### Tự đối chiếu

Một cách phân loại hợp lý:

| Nhu cầu | Nhóm | Report ID gợi ý | Owner |
|---|---|---|---|
| Đơn bán còn chưa giao | Vận hành | RPT-OPS-SAL-002 | Sales Operations |
| Doanh thu và biên lợi nhuận tháng | Quản trị | RPT-MGT-SAL-001 | Sales Controller/Finance |
| AR đến hạn/quá hạn | Vận hành | RPT-OPS-AR-001 | AR Lead |
| Bảng cân đối và P&L | Quản trị và pháp định tùy mục đích | RPT-MGT-FIN-001 / RPT-COMP-FIN-001 | Finance Controller |
| PO chờ duyệt/chưa nhận | Vận hành | RPT-OPS-PUR-001/002 | Procurement Operations |
| Chi tiêu và hiệu quả supplier | Quản trị | RPT-MGT-PUR-001/002 | Procurement Manager |
| Tồn kho và cảnh báo | Vận hành | RPT-OPS-INV-001/002 | Warehouse Lead |
| Hóa đơn chờ matching | Vận hành | RPT-OPS-PUR-004 | AP Process Owner |
| Tài sản và khấu hao | Vận hành/quản trị/tuân thủ theo mục đích | RPT-MGT-FA-001 | Fixed Asset Accountant |
| Dữ liệu hỗ trợ hồ sơ thuế | Pháp định/tuân thủ | RPT-COMP-TAX-001 | Tax Manager |
| Audit trail giao dịch | Tuân thủ/kiểm soát | RPT-COMP-AUD-001 | Internal Control/Audit |
| Dashboard tổng quan | Quản trị | RPT-MGT-CEO-001 | Executive Reporting Owner |

Công thức gợi ý:
- Open Sales Order Quantity = Ordered − Delivered − Cancelled eligible, tính ở grain order line và loại trừ dòng đã đóng hợp lệ.
- AR Aging = Open Amount theo từng invoice và due date tại ngày chốt; khoản thiếu due date nằm ở nhóm chưa xác định.
- Inventory On Hand = tổng quantity theo item × warehouse × location × lot × stock status; tách available, blocked, quality và in-transit.
- OTIF = số đơn/dòng đủ điều kiện giao đúng hạn và đủ lượng chia tổng đơn/dòng đủ điều kiện × 100%; phải chốt grain order hay line.
- Gross Margin = Net Revenue − COGS; tỷ lệ gross margin = Gross Margin / Net Revenue × 100%, với cùng kỳ và cùng currency basis.

Grain/dimensions ví dụ:
- Open Sales Order: một dòng mỗi sales order line; dimensions customer, item, warehouse, promised date, sales org.
- AR Aging: một dòng mỗi open item/installment; dimensions BP, legal entity, due date, currency, dispute status.
- Inventory On Hand: một dòng mỗi item × warehouse × location × lot × stock status; dimensions item group, UOM, owner, expiry.
- Gross Margin: một dòng mỗi kỳ × pháp nhân × kênh × nhóm sản phẩm; dimensions customer group, sales region, currency.
- PO Outstanding: một dòng mỗi PO line; dimensions supplier, buyer, item, warehouse, due date.
- Asset Register: một dòng mỗi asset × book × period; dimensions asset class, location, cost center, status.

Nguồn và đối soát:
- Sales order backlog từ sales order/line và delivery status.
- Net revenue/COGS từ nguồn kế toán có thẩm quyền theo policy, không lấy đơn bán thay thế.
- AR aging từ open items, payment/clearing và due date, đối chiếu AR subledger với GL.
- Inventory từ stock ledger/snapshot, đối chiếu theo item/kho/vị trí/UOM.
- PO outstanding từ PO line, receipt và cancellation status.
- Asset từ fixed asset register và GL reconciliation.
- Tax output từ dữ liệu đã xác minh, mapping chỉ tiêu và mẫu được Tax Owner/pháp chế xác nhận.

Tần suất:
- Worklist đơn hàng, PO, hóa đơn matching: theo giờ hoặc gần thời gian thực theo SLA.
- AR aging, tồn kho: ít nhất hàng ngày nếu quy trình yêu cầu.
- KPI quản trị: ngày/tuần/tháng theo quyết định.
- Báo cáo tài chính: sau close và đối soát.
- Hồ sơ thuế: theo kỳ/hạn và quy trình được xác nhận.
- Audit trail: truy vấn theo yêu cầu, với lưu trữ và audit liên tục theo policy.

Bảo mật:
- AR/AP giới hạn theo pháp nhân và vai trò; che thông tin ngân hàng khi không cần.
- Export cần quyền riêng, ghi audit và giới hạn người nhận.
- Dashboard giám đốc chỉ hiển thị phạm vi đã được phê duyệt; tổng hợp không tự động cho phép drill-down vào dữ liệu chi tiết vượt quyền.

Báo cáo thuế chưa có mẫu cụ thể phải ở trạng thái yêu cầu cần làm rõ. Tax Owner/pháp chế xác nhận căn cứ, biểu mẫu/phiên bản, chỉ tiêu, kỳ, hạn, cách nộp và người ký trước khi thiết kế hoàn chỉnh và nghiệm thu. Không tự tạo mẫu pháp định từ suy đoán.

## 20. Hồ sơ bàn giao danh mục báo cáo

Bộ hồ sơ tối thiểu:
- Report catalogue có ID, owner, category, priority và lifecycle status.
- Business requirement/specification cho từng báo cáo.
- KPI dictionary và business glossary.
- Grain, dimensions, measures và filter definition.
- Source-to-report mapping và lineage.
- Data quality và reconciliation rules.
- Security matrix cho view, drill-down, export và subscription.
- Refresh schedule, SLA, dependency và alert.
- Retention, audit và recovery requirements.
- Test cases, kết quả UAT và sign-off.
- Compliance requirement register, phiên bản và xác nhận owner khi áp dụng.
- Runbook, support owner và quy trình thay đổi.

Mỗi báo cáo phát hành cần có phiên bản, thời điểm hiệu lực và owner vận hành. Khi bàn giao, người dùng phải biết báo cáo lấy dữ liệu lúc nào, số liệu có ý nghĩa gì, ai chịu trách nhiệm và liên hệ ai khi sai.

## 21. Checklist nghiệm thu danh mục báo cáo

1. **Purpose:** mỗi báo cáo trả lời câu hỏi hoặc hỗ trợ quyết định cụ thể?
2. **Audience:** người dùng chính, owner và người nhận đã được xác định?
3. **Category:** đã phân loại vận hành, quản trị hoặc pháp định/tuân thủ?
4. **Catalogue:** có Report ID, version, priority và lifecycle status?
5. **Grain:** một dòng đại diện cho đối tượng nào được định nghĩa?
6. **KPI:** công thức, đơn vị, phạm vi và trạng thái bao gồm/loại trừ rõ?
7. **Dimensions:** chiều phân tích cần thiết có sẵn và được kiểm soát?
8. **Time:** ngày nghiệp vụ, kỳ, timezone và cut-off thống nhất?
9. **Source:** nguồn có thẩm quyền cho từng measure được chỉ rõ?
10. **Lineage:** truy được từ báo cáo về nguồn/chứng từ và mapping version?
11. **Quality:** completeness, validity, uniqueness và reconciliation đạt?
12. **Freshness:** timestamp, độ trễ và trạng thái refresh được hiển thị?
13. **Security:** row, field, export, subscription và drill-down được kiểm thử?
14. **Performance:** SLA được đo trên khối lượng và số người dùng đại diện?
15. **Distribution:** lịch, timezone, định dạng và người nhận đúng?
16. **Compliance:** căn cứ, mẫu, phiên bản, kỳ, người ký và bằng chứng nộp được owner xác nhận?
17. **Change control:** logic KPI, nguồn và quyền có version và approval?
18. **UAT:** người dùng nghiệp vụ và reviewer độc lập đã xác nhận?
19. **Operations:** có owner, runbook, cảnh báo và support path?
20. **Retention:** dữ liệu, file và log được lưu/xóa theo policy?

## Ghi nhớ

Danh mục báo cáo phải bắt đầu từ câu hỏi và quyết định nghiệp vụ, sau đó mới xác định hình thức hiển thị. Phân biệt báo cáo vận hành, quản trị và pháp định; mỗi báo cáo có mã, owner, audience, grain, KPI, dimensions, nguồn, tần suất, SLA, bảo mật và cách đối soát. Định nghĩa chỉ tiêu thống nhất để tránh cùng tên nhưng khác ý nghĩa; kiểm soát grain để không nhân đôi số liệu; hiển thị thời điểm dữ liệu và trạng thái refresh; giới hạn quyền xem, drill-down và export. Báo cáo pháp định cần căn cứ, mẫu và phiên bản được người có thẩm quyền xác nhận. Chỉ nghiệm thu khi số liệu đối soát được, người dùng xác nhận đúng quyết định, quyền và SLA đạt, và đội vận hành nhận đủ hồ sơ cùng trách nhiệm duy trì.
