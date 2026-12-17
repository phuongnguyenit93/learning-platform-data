# Theo dõi chất lượng dữ liệu cùng tuân thủ quy trình

## 1. Mục tiêu và bối cảnh theo dõi giá trị sau triển khai

Sau khi ERP đi vào vận hành, dự án cần chứng minh hệ thống tạo ra giá trị đã cam kết và các lợi ích đó được duy trì trong hoạt động thường ngày. Việc cài đặt thành công, số lượng người dùng đăng nhập hoặc số giao dịch được xử lý không tự chứng minh doanh nghiệp đã cải thiện chất lượng vận hành. Dữ liệu sai có thể làm báo cáo và quyết định sai; quy trình bị bỏ qua có thể làm mất kiểm soát, phát sinh thanh toán sai hoặc khiến số liệu không thể kiểm toán.

Theo dõi **chất lượng dữ liệu** và **tuân thủ quy trình** là hai phần quan trọng của quản trị lợi ích sau triển khai ERP. Chất lượng dữ liệu cho biết thông tin được tạo, lưu, chuyển đổi và sử dụng có đầy đủ, chính xác, hợp lệ, nhất quán, duy nhất và kịp thời hay không. Tuân thủ quy trình cho biết giao dịch có đi qua đúng bước, vai trò, phê duyệt, giới hạn và kiểm soát đã được doanh nghiệp chấp thuận hay không.

Hai lớp đo lường có quan hệ chặt chẽ:
- Dữ liệu tốt giúp quy trình đưa ra quyết định đúng, kiểm soát được và báo cáo đáng tin cậy.
- Quy trình được tuân thủ giúp dữ liệu được tạo ra đúng nguồn, đúng thời điểm, đúng thẩm quyền và có thể truy vết.
- Khi một trong hai lớp suy giảm, lợi ích ERP có thể giảm dù hệ thống vẫn hoạt động.
- Theo dõi đồng thời giúp phân biệt lỗi dữ liệu, lỗi cấu hình, thao tác sai, ngoại lệ hợp lệ và thiếu năng lực vận hành.

Bài học thuộc chương **Giá trị sau triển khai** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, việc theo dõi sau triển khai phải kết nối dữ liệu master/transaction, quy trình đầu-cuối, phân quyền, tích hợp, đối soát và kết quả kinh doanh.

Sau bài học, người học có thể:
- Xác định lợi ích cần theo dõi và liên kết chúng với chất lượng dữ liệu và tuân thủ quy trình.
- Thiết lập baseline, target, KPI owner và chu kỳ đo.
- Định nghĩa chỉ số chất lượng dữ liệu có phạm vi, mẫu số và quy tắc loại trừ rõ.
- Đo mức tuân thủ theo từng bước kiểm soát và giao dịch đủ điều kiện.
- Phân tích sai lệch theo pháp nhân, site, module, đối tác và nhóm người dùng.
- Kết hợp chỉ số dữ liệu, quy trình và kết quả kinh doanh để xác định nguyên nhân.
- Thiết kế dashboard, cảnh báo, action plan và cơ chế escalation.
- Duy trì ownership, kiểm soát và lợi ích sau khi đội dự án rút đi.

**Phạm vi:** các công thức, ngưỡng và ví dụ trong bài là mô hình quản trị tham khảo. Doanh nghiệp phải phê duyệt định nghĩa, tolerance, policy, owner và cách xử lý ngoại lệ theo hoạt động thực tế. Không mặc định mọi giao dịch bị loại khỏi quy trình chuẩn đều là vi phạm; ngoại lệ hợp lệ phải có căn cứ, thẩm quyền và audit trail.

## 2. Phân biệt đầu ra triển khai, mức độ sử dụng và lợi ích thực tế

Một dự án ERP có thể đạt các mốc kỹ thuật nhưng chưa đạt lợi ích kinh doanh. Cần phân biệt:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Output | Đã bàn giao gì? | Module AP, interface WMS, dashboard |
| Adoption | Người dùng có sử dụng không? | Tỷ lệ PO được tạo trên ERP |
| Process performance | Quy trình vận hành tốt đến đâu? | Thời gian xử lý invoice, tỷ lệ duyệt đúng luồng |
| Data quality | Dữ liệu có đáng tin không? | Supplier bank data hợp lệ, tồn kho khớp |
| Business outcome | Kết quả hoạt động thay đổi ra sao? | Giảm chi phí xử lý, giảm tồn kho sai |
| Benefit realization | Lợi ích có được duy trì và quy đổi được không? | Giảm giờ đối soát, giảm payment exception, cải thiện cash forecast |

Không dùng số lượng license, số lần đăng nhập hoặc số ticket đóng làm đại diện duy nhất cho lợi ích. Một user có thể đăng nhập nhiều lần nhưng vẫn xử lý ngoài ERP; một giao dịch có thể được post nhanh nhưng sai dữ liệu hoặc bỏ qua phê duyệt.

## 3. Mô hình liên kết lợi ích – dữ liệu – quy trình

Mỗi lợi ích cần có chuỗi liên kết:

~~~text
Lợi ích kinh doanh
       |
       v
Kết quả quy trình cần cải thiện
       |
       +-----------------------+
       |                       |
       v                       v
Chất lượng dữ liệu        Tuân thủ quy trình
       |                       |
       +-----------+-----------+
                   |
                   v
            KPI và bằng chứng
                   |
                   v
       Owner, hành động và theo dõi
                   |
                   v
       Xác nhận lợi ích được duy trì
~~~

Ví dụ: mục tiêu giảm thời gian xử lý invoice phụ thuộc vào supplier master hợp lệ, PO/GR đầy đủ, invoice được match đúng và workflow approval không bị tắc. Nếu thời gian xử lý giảm vì nhân viên bỏ bước kiểm tra hoặc tự post ngoài quy trình, đây không phải lợi ích bền vững.

Một benefit statement nên mô tả:
- Kết quả kinh doanh mong muốn.
- Quy trình chịu tác động.
- Dữ liệu cần đáng tin.
- Kiểm soát phải tuân thủ.
- Chỉ số đầu ra và chỉ số cảnh báo.
- Baseline, target và thời hạn.
- Benefit owner và data/process owner.
- Phương pháp xác nhận và nguồn bằng chứng.

## 4. Thiết lập baseline và target

### 4.1. Baseline

Baseline là giá trị tham chiếu trước khi đánh giá cải thiện. Có thể lấy từ:
- Hệ thống cũ.
- Báo cáo vận hành trước triển khai.
- Mẫu đo thủ công đã được xác nhận.
- Kết quả khảo sát hoặc time study.
- Giai đoạn đầu sau go-live nếu dữ liệu cũ không đủ, nhưng phải ghi rõ đây là baseline tạm thời.

Khi so sánh hệ thống cũ và mới, cần chuẩn hóa:
- Phạm vi pháp nhân, site, module và nhóm giao dịch.
- Độ dài kỳ đo và ngày làm việc.
- Định nghĩa trạng thái, ngoại lệ và giao dịch đủ điều kiện.
- Currency, UOM, timezone và cut-off.
- Khối lượng và độ phức tạp giao dịch.
- Mức độ tự động hóa và các bước thủ công.
- Thay đổi về chính sách, tổ chức hoặc nhân sự.

Không so sánh tỷ lệ trên hai mẫu khác nhau mà không nêu khác biệt. Ví dụ, tỷ lệ invoice match của tháng đầu có thể thấp vì tháng đầu có nhiều invoice tồn từ migration; cần tách backlog migrated khỏi invoice mới phát sinh.

### 4.2. Target

Target phải có:
- Giá trị hoặc dải mong muốn.
- Thời hạn đạt.
- Phạm vi áp dụng.
- Cách tính.
- Điều kiện chất lượng/kiểm soát đi kèm.
- Owner chịu trách nhiệm.

Ví dụ, mục tiêu tăng tỷ lệ invoice match tự động không được đặt riêng nếu đồng thời tỷ lệ sai invoice hoặc thanh toán trùng tăng. Chỉ số lợi ích phải có guardrail bảo đảm chất lượng và kiểm soát không suy giảm.

### 4.3. Đường cơ sở khi thiếu dữ liệu lịch sử

Nếu hệ thống cũ không ghi được số liệu cần thiết:
1. Chọn giai đoạn quan sát đủ đại diện.
2. Thu thập mẫu có kiểm soát.
3. Ghi rõ phương pháp lấy mẫu và giới hạn.
4. Được Process Owner/Data Owner xác nhận.
5. Dùng baseline tạm thời trong thời hạn xác định.
6. Cập nhật khi có dữ liệu đáng tin hơn.
7. Giữ lịch sử baseline và lý do thay đổi.

Không tạo baseline giả định rồi trình bày như số đo thực tế.

## 5. Nguyên tắc thiết kế KPI chất lượng dữ liệu và tuân thủ

Một KPI tốt phải:
- Có mục đích và quyết định mà nó hỗ trợ.
- Có định nghĩa rõ tử số, mẫu số và đơn vị.
- Có population và phạm vi rõ ràng.
- Có thời điểm snapshot và tần suất.
- Có nguồn dữ liệu và phương pháp trích xuất.
- Có owner, reviewer và người nhận cảnh báo.
- Có target, tolerance và escalation threshold.
- Có cách xử lý null, duplicate, pending và exception.
- Có thể tái lập từ dữ liệu và phiên bản định nghĩa.
- Có guardrail để tránh cải thiện chỉ số bằng cách làm sai quy trình.

Mỗi KPI nên được quản lý trong KPI dictionary, không để mỗi bộ phận tự tính cùng một chỉ tiêu theo cách khác nhau.

### 5.1. Trường trong KPI dictionary

| Trường | Nội dung |
|---|---|
| KPI ID/name | Mã và tên chỉ số |
| Objective | Mục tiêu quản trị |
| Definition | Định nghĩa nghiệp vụ |
| Formula | Công thức tử số/mẫu số |
| Population | Tập record đủ điều kiện |
| Exclusions | Trường hợp loại trừ và lý do |
| Grain | Một dòng theo transaction, item, partner hay ngày |
| Dimensions | Entity, site, module, partner, user, material |
| Source | ERP table/view/API hoặc hệ thống nguồn |
| Snapshot/cut-off | Thời điểm chốt |
| Frequency | Theo giờ, ngày, tuần, tháng |
| Baseline/target | Mốc tham chiếu và mục tiêu |
| Threshold | Ngưỡng cảnh báo/escalation |
| Owner | Người chịu trách nhiệm |
| Evidence | Report, query, log, reconciliation |
| Version | Phiên bản định nghĩa và ngày hiệu lực |

## 6. Các chiều chất lượng dữ liệu

### 6.1. Completeness – tính đầy đủ

Đo tỷ lệ trường hoặc record bắt buộc có giá trị hợp lệ.

Ví dụ:
- Supplier có đủ tax ID, payment terms và bank reference theo policy.
- Material có UOM, plant và valuation data.
- Sales order có customer, ship-to, item và requested date.
- Open item có partner, document number, due date và amount.

Công thức minh họa:

\[
Completeness = \frac{\text{Số trường bắt buộc có giá trị hợp lệ}}{\text{Tổng trường bắt buộc cần kiểm tra}} \times 100\%
\]

Cần xác định mẫu số theo schema và quy tắc áp dụng. Không tính trường không áp dụng vào mẫu số; nhưng mọi ngoại lệ phải có rule được duyệt.

### 6.2. Accuracy – tính chính xác

Đo mức độ dữ liệu phản ánh đúng sự kiện hoặc nguồn có thẩm quyền. Ví dụ quantity tồn kho khớp kiểm đếm, bank reference đúng, due date đúng với chứng từ và chính sách.

Accuracy thường cần so sánh với nguồn xác thực, kiểm kê, chứng từ hoặc mẫu kiểm tra. Không thể kết luận chính xác chỉ vì field không rỗng hoặc đúng định dạng.

### 6.3. Validity – tính hợp lệ

Đo dữ liệu có tuân thủ miền giá trị, định dạng, rule và tham chiếu:
- Currency nằm trong danh mục cho phép.
- UOM hợp lệ và có conversion.
- Posting date thuộc kỳ được phép.
- Status transition đúng quy tắc.
- Account, plant, tax code tồn tại và có hiệu lực.

Validity không đồng nghĩa accuracy: mã khách hàng có thể tồn tại nhưng gán sai khách hàng cho chứng từ.

### 6.4. Uniqueness – tính duy nhất

Đo số bản ghi trùng khóa nghiệp vụ ngoài quy tắc:
- Duplicate supplier/customer.
- Duplicate invoice.
- Duplicate payment instruction.
- Duplicate goods receipt do retry.
- Duplicate interface event.

Khóa duy nhất phải được định nghĩa theo namespace nghiệp vụ, không dùng một mã đơn lẻ nếu mã đó có thể lặp giữa đối tác hoặc hệ thống nguồn.

### 6.5. Consistency – tính nhất quán

Đo sự nhất quán giữa:
- Master data và transaction.
- Subledger và GL.
- ERP và WMS/MES/CRM.
- Source và target sau migration.
- Currency, UOM, status và date giữa các module.
- Báo cáo và giao dịch nguồn.

Consistency cần kiểm tra ở cả cấp tổng và cấp khóa. Tổng hai nguồn bằng nhau không chứng minh mỗi record được map đúng.

### 6.6. Timeliness – tính kịp thời

Đo dữ liệu được tạo, truyền và xử lý trong thời gian yêu cầu:
- Master data được phê duyệt trước khi dùng.
- GR đến ERP trước khi bước downstream chạy.
- Bank statement được import theo lịch.
- Batch close hoàn tất trước cutoff.
- Dashboard được refresh đúng SLA.

Một record chính xác nhưng đến sau thời điểm ra quyết định có thể không còn hữu ích.

### 6.7. Integrity và traceability

Ngoài các chiều trên, cần kiểm tra:
- Referential integrity: không có transaction tham chiếu master không tồn tại.
- Lineage: biết nguồn, transformation, target và người thay đổi.
- Auditability: có lịch sử tạo/sửa/duyệt.
- Ownership: có Data Owner và quy trình sửa dữ liệu.

## 7. Thiết kế rule kiểm tra chất lượng dữ liệu

Mỗi data quality rule cần:
- Rule ID và tên.
- Data object/field.
- Business definition.
- Điều kiện pass/fail.
- Population và phạm vi.
- Severity của vi phạm.
- Nguồn dữ liệu và thời điểm chạy.
- Owner xử lý.
- Cách sửa và kiểm tra lại.
- Ngưỡng cảnh báo và thời hạn.

Ví dụ:

| Rule ID | Đối tượng | Rule | Vi phạm |
|---|---|---|---|
| DQ-BP-01 | Business Partner | Partner ID duy nhất trong namespace | Duplicate partner key |
| DQ-BP-02 | Supplier | Bank reference đã xác minh khi dùng payment | Thiếu/chưa xác minh |
| DQ-MAT-01 | Material | UOM và plant data hợp lệ | Missing/invalid UOM |
| DQ-AR-01 | AR open item | Partner, invoice, due date và amount hợp lệ | Orphan hoặc sai partner |
| DQ-AP-01 | AP invoice | Supplier/invoice key duy nhất theo rule | Duplicate invoice |
| DQ-INV-01 | Inventory | Quantity không âm trừ stock type được phép | Negative stock bất thường |
| DQ-GL-01 | Finance | Subledger khớp tài khoản kiểm soát | Reconciliation variance |
| DQ-INT-01 | Interface | Mỗi business key có trạng thái cuối xác định | Unknown/pending quá SLA |

Không áp dụng một rule chung cho mọi domain nếu policy và nghiệp vụ khác nhau. Ví dụ tồn âm có thể được phép trong một số quy trình hoặc loại stock; rule phải phản ánh chính sách được duyệt và phân biệt ngoại lệ hợp lệ.

## 8. Theo dõi tuân thủ quy trình

Tuân thủ quy trình là mức giao dịch thực hiện đúng luồng đã được phê duyệt. Không chỉ kiểm tra user có dùng ERP hay không; cần xác minh giao dịch đã:
- Bắt đầu ở đúng điểm kiểm soát.
- Có đủ dữ liệu và tham chiếu.
- Đi qua đúng bước và trạng thái.
- Được đúng vai trò tạo, kiểm tra và duyệt.
- Tôn trọng hạn mức và SoD.
- Không bỏ qua validation hoặc block.
- Có bằng chứng và audit trail.
- Hoàn tất trong thời gian quy định.
- Được xử lý ngoại lệ theo quy trình hợp lệ.

### 8.1. Các loại kiểm soát quy trình

| Loại | Ví dụ |
|---|---|
| Preventive | Chặn payment khi bank account chưa xác minh |
| Detective | Báo cáo invoice trùng hoặc SoD conflict |
| Approval | Manager duyệt PO vượt hạn mức |
| Segregation | Người tạo không tự duyệt giao dịch |
| Sequence | GR được ghi trước invoice match khi policy yêu cầu |
| Threshold | Giao dịch vượt tolerance chuyển exception |
| Timeliness | Approval hoàn tất trong SLA |
| Evidence | Lưu approval history và chứng từ |

### 8.2. Tuân thủ không đồng nghĩa không có ngoại lệ

Một giao dịch đi theo emergency process đã được phê duyệt, có người duyệt, lý do, thời hạn và audit trail có thể là ngoại lệ hợp lệ. Không nên tính nó như một vi phạm không kiểm soát. Tuy nhiên, cần theo dõi tỷ lệ ngoại lệ và lý do để xác định quy trình chuẩn có đang bất tiện hoặc thiết kế chưa phù hợp hay không.

## 9. Công thức KPI tuân thủ quy trình

### 9.1. Tỷ lệ tuân thủ bước kiểm soát

\[
Process\ Compliance = \frac{\text{Số giao dịch đủ điều kiện hoàn tất đúng các kiểm soát bắt buộc}}{\text{Tổng giao dịch đủ điều kiện}} \times 100\%
\]

Định nghĩa “đủ điều kiện” trước khi đo. Các giao dịch được miễn theo policy phải có mã exemption và phê duyệt; không loại bỏ thủ công để cải thiện tỷ lệ.

### 9.2. Tỷ lệ approval đúng thẩm quyền

\[
Approval\ Compliance = \frac{\text{Giao dịch được duyệt đúng vai trò, hạn mức và thứ tự}}{\text{Tổng giao dịch yêu cầu approval}} \times 100\%
\]

Ngoài tỷ lệ tổng, theo dõi các trường hợp:
- Approval bị bỏ qua.
- Người duyệt không đúng scope.
- Delegation hết hạn.
- Self-approval.
- Giao dịch post trước khi duyệt.
- Emergency approval thiếu hậu kiểm.

### 9.3. Tỷ lệ giao dịch đúng ngay lần đầu

\[
First\ Time\ Right = \frac{\text{Giao dịch hoàn tất không cần sửa, trả lại hoặc xử lý lại}}{\text{Tổng giao dịch đủ điều kiện}} \times 100\%
\]

Cần định nghĩa “sửa” và “xử lý lại”. Không loại giao dịch có lỗi khỏi mẫu chỉ vì đã được sửa sau đó.

### 9.4. Tỷ lệ xử lý ngoại lệ đúng quy trình

\[
Exception\ Compliance = \frac{\text{Ngoại lệ có lý do, approval, owner và closure evidence hợp lệ}}{\text{Tổng ngoại lệ cần kiểm soát}} \times 100\%
\]

Mục tiêu không phải ép tỷ lệ ngoại lệ về 0 bằng cách không ghi nhận chúng. Mục tiêu là mọi ngoại lệ đều minh bạch, có kiểm soát và được xem xét.

### 9.5. Tỷ lệ SoD và quyền truy cập phù hợp

Có thể đo:
- Tỷ lệ user có role đúng job function.
- Số SoD conflict chưa được xử lý.
- Tỷ lệ quyền tạm được thu hồi đúng hạn.
- Tỷ lệ privileged access có approval và audit.
- Tỷ lệ leaver bị disable trong SLA.

Một tỷ lệ cao không bù được một conflict critical. Các vi phạm trọng yếu cần được báo riêng theo mức severity.

## 10. KPI kết hợp dữ liệu và tuân thủ theo quy trình ERP

| Quy trình | Data quality KPI | Process compliance KPI | Lợi ích cần bảo vệ |
|---|---|---|---|
| Procure-to-Pay | Supplier completeness, invoice duplicate, PO/GR reference validity | PO approval compliance, 3-way match, payment authorization | Giảm invoice exception, tránh trả trùng |
| Order-to-Cash | Customer master accuracy, address/tax validity, AR key integrity | Credit approval, order release, delivery/billing sequence | Giao hàng đúng, giảm dispute |
| Inventory | Material/UOM/location accuracy, stock reconciliation | Goods movement authorization, quality hold, cycle count | Tồn kho đáng tin, giảm stock adjustment |
| Plan-to-Produce | BOM/routing validity, material master completeness | Production release, material issue, confirmation | Giảm scrap, variance và WIP sai |
| Record-to-Report | Account mapping, journal completeness, subledger/GL consistency | Journal approval, period control, close checklist | Báo cáo đúng và đóng sổ đúng hạn |
| Fixed Assets | Asset master completeness, useful life/class validity | Capitalization/retirement approval, depreciation run review | Asset register và depreciation đáng tin |
| Bank/Treasury | Bank reference validity, statement completeness | Payment maker-checker, bank reconciliation | Giảm payment exception và tăng độ tin cậy dòng tiền |

## 11. Định nghĩa population, denominator và ngoại lệ

Đây là điểm thường gây sai lệch khi so KPI giữa các đơn vị.

Ví dụ, tỷ lệ PO được duyệt đúng quy trình cần xác định:
- PO nào thuộc scope đo?
- PO bị hủy trước khi gửi duyệt có tính không?
- PO tạo từ blanket agreement có cùng luồng không?
- PO emergency có quy trình riêng không?
- PO được tạo từ interface có bước approval ở hệ thống nguồn hay ERP?
- Giao dịch test/training có loại trừ không?
- Một PO có nhiều version thì tính theo PO hay version?

Tương tự, tỷ lệ dữ liệu đầy đủ phải xác định:
- Trường nào bắt buộc theo loại partner/material.
- Record inactive có nằm trong population không.
- Record chưa sử dụng có được tính không.
- Null, blank, default value và giá trị “unknown” được xử lý thế nào.
- Snapshot lấy ở thời điểm nào.

Mọi exclusions cần có rule, owner và version. Không cho phép mỗi bộ phận tự sửa mẫu số trước kỳ báo cáo.

## 12. Dashboard theo dõi chất lượng dữ liệu và tuân thủ

### 12.1. Các lớp dashboard

Có thể tổ chức bốn lớp:

1. **Executive:** xu hướng lợi ích, chỉ số critical, rủi ro và quyết định cần lãnh đạo.
2. **Process:** tuân thủ theo P2P/O2C/Inventory/Production/R2R và điểm nghẽn.
3. **Data quality:** rule fail, record affected, aging, owner và reconciliation.
4. **Operational action:** exception queue, ticket, SLA, due date và trạng thái xử lý.

### 12.2. Bộ lọc và phân rã

Dashboard nên cho phép xem theo:
- Pháp nhân/company code.
- Site/plant/warehouse.
- Module/process.
- Partner/customer/supplier.
- Material/product.
- User/role/team.
- Transaction type/status.
- Ngày/tuần/tháng và posting period.
- Source system/interface.
- Severity và exception category.

Phân rã phải tuân theo quyền truy cập. Không để người dùng xem dữ liệu tài chính hoặc dữ liệu cá nhân ngoài phạm vi được phép.

### 12.3. Mỗi KPI phải có drill-down

Từ một tỷ lệ tổng, người dùng cần xem:
- Số lượng numerator và denominator.
- Record/key bị vi phạm.
- Rule và version.
- Thời điểm phát hiện.
- Owner.
- Ticket/exception ID.
- Action và due date.
- Bằng chứng đóng.

Dashboard chỉ hiển thị màu đỏ/vàng/xanh mà không chỉ ra record và owner sẽ khó tạo hành động.

## 13. Ngưỡng cảnh báo và escalation

Ngưỡng phải dựa trên mức độ trọng yếu và baseline. Có thể phân loại:
- **Green:** nằm trong target/tolerance.
- **Amber:** có xu hướng xấu hoặc gần ngưỡng.
- **Red:** vượt threshold hoặc vi phạm control critical.
- **Not measured:** chưa có dữ liệu đáng tin; không được hiển thị như Green.

Ví dụ ngưỡng tham khảo:
- Missing mandatory field trong giao dịch critical: bất kỳ trường hợp nào đều tạo exception.
- Duplicate payment hoặc duplicate invoice đã xác nhận: cảnh báo critical và containment ngay.
- Subledger/GL variance vượt tolerance được duyệt: escalation Finance Controller.
- Approval bypass hoặc SoD conflict critical: escalation Security/Process Owner.
- Queue oldest age vượt SLA: escalation Integration Owner.
- Data quality score giảm liên tục nhiều kỳ: mở problem record.

Không nên dùng cùng một ngưỡng phần trăm cho mọi chỉ tiêu. Một lỗi quyền đặc quyền có thể cần xử lý ngay dù chỉ xảy ra một lần; một lỗi mô tả không trọng yếu có thể được gom xử lý theo release.

## 14. Quy trình quản lý vi phạm và cải thiện

Khi KPI vượt ngưỡng:
1. Xác nhận số liệu và population.
2. Xác định record, transaction và phạm vi ảnh hưởng.
3. Phân loại data issue, process breach, configuration, training, integration hay policy.
4. Đánh giá business impact và severity.
5. Contain nếu có nguy cơ sai tiền, sai hàng, sai quyền hoặc mất dữ liệu.
6. Giao owner và due date.
7. Xác định root cause.
8. Chọn corrective action và preventive action.
9. Kiểm thử sửa đổi và kiểm tra không tạo side effect.
10. Chạy lại rule/KPI sau xử lý.
11. Xác nhận với Process Owner/Data Owner.
12. Cập nhật knowledge, control design và benefit forecast nếu cần.

Không sửa trực tiếp dữ liệu để làm sạch dashboard mà không có chứng từ, audit và approval. Nếu cần correction, phải giữ source value, target value, lý do, người thực hiện, người duyệt và ảnh hưởng báo cáo.

## 15. Xác định nguyên nhân gốc: dữ liệu hay quy trình?

Một chỉ số xấu có thể do nhiều nguyên nhân. Ví dụ invoice first-time match giảm có thể do:
- PO thiếu quantity/price.
- GR ghi sai quantity hoặc chưa post.
- Supplier invoice reference trùng.
- Tolerance cấu hình không phù hợp.
- Người dùng nhập sai UOM.
- Interface truyền thiếu trường.
- Approval chậm.
- Policy thay đổi nhưng workflow chưa cập nhật.

Cách phân tích:
- So sánh nhóm pass và fail.
- Phân rã theo site, user, vendor, material, interface và thời điểm.
- Kiểm tra thay đổi gần nhất về configuration, master và policy.
- Theo dõi event sequence từ source đến target.
- Kiểm tra audit trail và approval.
- Xác định lỗi phát sinh ở bước nào.
- Phân biệt tương quan với nguyên nhân.
- Xác nhận root cause bằng evidence hoặc thử nghiệm.

Không kết luận “người dùng không tuân thủ” chỉ từ một KPI thấp nếu workflow hoặc master data đang khiến họ không thể làm đúng.

## 16. Ví dụ tính KPI kết hợp cho Procure-to-Pay

### 16.1. Dữ liệu giả lập một kỳ

Trong một kỳ có 1.000 invoice đủ điều kiện:
- 920 invoice có đủ trường bắt buộc.
- 950 invoice có supplier và invoice key hợp lệ.
- 30 invoice có dấu hiệu duplicate; 20 được xác nhận là duplicate thực.
- 800 invoice được match PO/GR đúng ngay lần đầu.
- 900 invoice yêu cầu approval; 882 được duyệt đúng vai trò, hạn mức và thứ tự.
- 40 invoice đi qua luồng exception; 36 có lý do, approval, owner và closure evidence hợp lệ.
- Có 2 payment duplicate đã xác nhận; đây là sự cố critical, không được che bằng tỷ lệ tổng.

### 16.2. Tính chỉ số

Completeness:

\[
920 / 1.000 \times 100\% = 92\%
\]

Approval compliance:

\[
882 / 900 \times 100\% = 98\%
\]

First-time match:

\[
800 / 1.000 \times 100\% = 80\%
\]

Exception compliance:

\[
36 / 40 \times 100\% = 90\%
\]

Duplicate thực tế:
- 20 invoice duplicate đã xác nhận trong 1.000 invoice.
- Tỷ lệ duplicate = 20 / 1.000 = 2%.
- 2 payment duplicate được báo riêng như sự cố critical và cần containment, điều tra, đối soát.

### 16.3. Diễn giải

Không nên kết luận P2P đã đạt chỉ vì approval compliance là 98%. Completeness 92%, first-time match 80% và exception compliance 90% cho thấy còn vấn đề dữ liệu và xử lý. Hai payment duplicate đã xác nhận là rủi ro trọng yếu dù tỷ lệ nhỏ.

Cần phân tích:
- 80 invoice thiếu trường nằm ở supplier nào và trường nào.
- 50 invoice chưa match lần đầu do PO, GR, price, quantity hay tolerance.
- 18 approval không đúng luồng thuộc loại giao dịch và role nào.
- 4 exception chưa có đầy đủ evidence.
- 2 payment duplicate phát sinh ở retry, bank response hay payment proposal.

Ví dụ này minh họa phép tính, không phải kết quả đo của một hệ thống thực tế.

## 17. Ví dụ theo dõi chất lượng dữ liệu và tuân thủ Inventory

Một site có 10.000 dòng tồn kho trong snapshot cuối ngày:
- 9.850 dòng khớp material, location và UOM.
- 9.920 dòng có đầy đủ trường bắt buộc.
- 35 dòng có variance quantity so với kiểm đếm.
- 12 movement bị ghi nhận không đúng role.
- 8 movement quality-hold bị thử xuất nhưng hệ thống chặn đúng.

Các cách đọc:
- Accuracy theo kiểm đếm phải định nghĩa đơn vị đo: số dòng khớp tuyệt đối hay tỷ lệ quantity/value khớp trong tolerance.
- Completeness có thể là 9.920 / 10.000 = 99,2%.
- 12 movement sai role là control breach cần điều tra; không gộp vào tỷ lệ chất lượng dữ liệu.
- 8 lần thử xuất quality-hold bị chặn là preventive control hoạt động, không phải 8 vi phạm đã xảy ra.

Không nên chỉ báo “99,2% dữ liệu đạt” mà bỏ qua variance tồn kho và vi phạm quyền. Các chỉ số critical cần được hiển thị riêng.

## 18. Liên kết KPI với lợi ích tài chính và vận hành

Khi có thể, quy đổi cải thiện thành lợi ích:
- Giờ làm lại giảm × chi phí lao động phù hợp.
- Invoice exception giảm × chi phí xử lý trung bình đã đo.
- Duplicate payment giảm × khoản tổn thất tránh được, không cộng trùng với khoản thu hồi.
- Tồn kho sai giảm × chi phí kiểm kê/điều chỉnh và tác động vốn lưu động.
- Thời gian close giảm × giờ làm thêm hoặc chi phí hỗ trợ thực tế.
- Dữ liệu master tốt hơn × giảm số giao dịch bị hold hoặc sửa.

Phân biệt:
- **Hard savings:** chi phí thực tế giảm và được Finance xác nhận.
- **Cost avoidance:** tránh chi phí tương lai nhưng chưa giảm ngân sách thực tế.
- **Productivity capacity:** thời gian được giải phóng, có thể dùng cho việc khác nhưng chưa chắc giảm nhân sự.
- **Risk reduction:** giảm xác suất/tác động sai lệch, khó quy thành tiền nếu không có phương pháp được duyệt.
- **Service improvement:** cải thiện tốc độ, trải nghiệm hoặc chất lượng dịch vụ.

Không cộng cùng một lợi ích vào nhiều nhóm. Ví dụ giảm thời gian xử lý invoice và giảm giờ làm lại có thể là hai góc nhìn của cùng một nguồn tiết kiệm; phải tránh double count.

## 19. Governance và ownership

| Vai trò | Trách nhiệm |
|---|---|
| Benefit Owner | Chịu trách nhiệm lợi ích kinh doanh |
| Process Owner | Định nghĩa và duy trì quy trình, kiểm soát |
| Data Owner | Chất lượng và định nghĩa dữ liệu |
| Data Steward | Theo dõi rule, exception và sửa dữ liệu theo quyền |
| KPI Owner | Định nghĩa, tính và giải thích chỉ số |
| Finance Controller | Xác nhận lợi ích tài chính và control totals |
| System/Application Owner | Duy trì cấu hình, log, job và nguồn dữ liệu |
| Security Owner | Quyền, SoD và audit |
| Operations/BAU Owner | Duy trì monitoring, SLA và action sau dự án |
| PMO/Benefits Office | Tổng hợp benefit register và báo cáo governance |

Mỗi KPI phải có một owner chính, dù nhiều nhóm cùng cung cấp dữ liệu. Khi chỉ số fail, người nhận cảnh báo phải biết ai có trách nhiệm hành động và ai có quyền phê duyệt thay đổi.

## 20. Nhịp theo dõi và báo cáo

Một cadence tham khảo:
- **Theo giờ/near real-time:** queue, payment unknown, batch failure, access/security critical.
- **Hằng ngày:** exception, pending transaction, reconciliation, data quality critical.
- **Hằng tuần:** process compliance, first-time-right, approval aging, recurring root cause.
- **Hằng tháng:** KPI trend, benefit realization, data ownership, policy/control review.
- **Hằng quý:** đánh giá target, baseline, lợi ích tài chính, thay đổi quy trình và rủi ro.

Tần suất phải phù hợp với thời gian phát hiện cần thiết. Không đợi báo cáo tháng mới phát hiện payment duplicate hoặc user trái quyền.

## 21. Kiểm soát thay đổi định nghĩa và chất lượng phép đo

KPI có thể thay đổi khi policy, tổ chức hoặc cấu hình thay đổi. Mọi thay đổi phải:
- Có lý do và owner.
- Đánh giá tác động đến lịch sử và khả năng so sánh.
- Có version và effective date.
- Được Process/Data Owner phê duyệt.
- Có test đối với công thức và population.
- Giữ được kết quả tính theo phiên bản cũ khi cần audit.
- Công bố thay đổi cho người sử dụng dashboard.

Không sửa công thức hồi tố mà không ghi lại. Nếu định nghĩa cũ sai, cần đánh dấu restatement và giải thích tác động lên trend/benefit.

## 22. Bộ test case theo dõi data quality và process compliance

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| BNF-01 | Supplier thiếu bank reference bắt buộc | Rule completeness/validity tạo exception |
| BNF-02 | Supplier bank reference có định dạng hợp lệ nhưng sai chủ tài khoản | Accuracy check yêu cầu xác minh nguồn |
| BNF-03 | Hai supplier trùng khóa nghiệp vụ | Uniqueness rule phát hiện |
| BNF-04 | AR open item gán sai partner nhưng tổng AR cân | Consistency/key-level reconciliation fail |
| BNF-05 | Inventory UOM không có conversion hợp lệ | Validity rule fail |
| BNF-06 | Interface message pending vượt SLA | Timeliness alert và owner được giao |
| BNF-07 | Subledger khác GL control account | Reconciliation variance được escalation |
| BNF-08 | User tạo và tự duyệt payment | Process/SoD control breach |
| BNF-09 | PO vượt hạn mức nhưng không có approval | Approval compliance fail |
| BNF-10 | Emergency approval đúng policy và có audit | Được phân loại exception hợp lệ, vẫn theo dõi |
| BNF-11 | Payment retry cùng business key | Không tạo payment duplicate |
| BNF-12 | KPI denominator loại giao dịch lỗi không có rule | KPI validation fail |
| BNF-13 | Site tự loại các giao dịch ngoại lệ khỏi mẫu | Population governance phát hiện |
| BNF-14 | Dashboard hiển thị Green dù chưa có dữ liệu | Trạng thái phải là Not measured |
| BNF-15 | Data quality rule thay đổi không có version | Change governance fail |
| BNF-16 | Một KPI cải thiện nhưng duplicate payment tăng | Guardrail cảnh báo lợi ích không đạt an toàn |
| BNF-17 | Ticket lỗi được đóng nhưng dữ liệu chưa đối soát | Chưa xác nhận action closure |
| BNF-18 | User leaver còn quyền truy cập | Security control breach và escalation |
| BNF-19 | Exception có owner nhưng hết hạn chưa xử lý | Escalation và reassessment |
| BNF-20 | Benefit report cộng trùng productivity saving và cost avoidance | Finance review phát hiện double count |

## 23. Checklist nghiệm thu theo dõi sau triển khai

### Benefit và KPI
- [ ] Mỗi lợi ích có statement, owner và phạm vi.
- [ ] Baseline và target có nguồn và thời hạn.
- [ ] KPI dictionary có công thức, population, exclusions và version.
- [ ] Có phân biệt output, adoption, process performance và business outcome.
- [ ] Có guardrail để tránh cải thiện KPI bằng cách bỏ kiểm soát.

### Chất lượng dữ liệu
- [ ] Có rule cho completeness, accuracy, validity, uniqueness, consistency và timeliness.
- [ ] Rule có owner, threshold, source và evidence.
- [ ] Có đối soát theo khóa và tổng.
- [ ] Subledger/GL và source/target có control totals.
- [ ] Duplicate, orphan, pending và unknown được theo dõi.
- [ ] Exception có owner, SLA và closure evidence.

### Tuân thủ quy trình
- [ ] Approval, SoD, sequence và threshold được theo dõi.
- [ ] Ngoại lệ hợp lệ có policy, reason, approval và audit.
- [ ] Population và denominator được thống nhất.
- [ ] Vi phạm critical được báo riêng, không bị bù bởi tỷ lệ tổng.
- [ ] Có action plan và root cause cho chỉ số fail.

### Governance và duy trì
- [ ] Benefit Owner, Process Owner, Data Owner và KPI Owner được chỉ định.
- [ ] Dashboard có drill-down đến record/exception.
- [ ] Cadence và escalation phù hợp mức độ rủi ro.
- [ ] Định nghĩa KPI và rule có version control.
- [ ] Finance xác nhận lợi ích tài chính và tránh double count.
- [ ] BAU nhận ownership, monitoring, ticket và action backlog.
- [ ] Có lịch review lợi ích sau Hypercare và sau các kỳ vận hành tiếp theo.

**Ghi nhớ:** Lợi ích ERP chỉ được duy trì khi dữ liệu đáng tin và quy trình được thực hiện đúng kiểm soát. Hãy đo chất lượng dữ liệu theo từng chiều, đo tuân thủ theo giao dịch đủ điều kiện, định nghĩa rõ population và ngoại lệ, rồi liên kết các chỉ số với kết quả kinh doanh. Một tỷ lệ tổng đẹp không thể che giấu duplicate payment, mapping sai đối tác, SoD breach hoặc giao dịch chưa đối soát. Mỗi chỉ số cần owner, bằng chứng, ngưỡng cảnh báo và hành động để biến dashboard thành cơ chế quản trị lợi ích thực tế.
