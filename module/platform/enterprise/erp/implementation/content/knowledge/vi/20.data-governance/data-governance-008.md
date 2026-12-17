# Chỉ số chất lượng và cơ chế xử lý vấn đề dữ liệu

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vai trò của quản trị chất lượng dữ liệu trong triển khai và vận hành ERP.
2. Phân biệt các chiều chất lượng dữ liệu như tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời và toàn vẹn tham chiếu.
3. Xây dựng định nghĩa chỉ số có tử số, mẫu số, phạm vi, bộ lọc, thời điểm đo, nguồn và owner rõ ràng.
4. Thiết lập scorecard theo domain dữ liệu, quy trình, pháp nhân và mức độ rủi ro.
5. Phân biệt lỗi dữ liệu với lỗi quy trình, cấu hình, tích hợp, phân quyền hoặc yêu cầu nghiệp vụ.
6. Tổ chức vòng đời xử lý vấn đề dữ liệu từ phát hiện, ghi nhận, phân loại, ưu tiên, phân tích nguyên nhân gốc đến khắc phục và xác minh.
7. Phân công trách nhiệm giữa data owner, data steward, process owner, IT, đội tích hợp, migration và người dùng.
8. Quản lý vấn đề chất lượng dữ liệu trong làm sạch, migration, cutover và vận hành sau go-live.
9. Đo hiệu quả khắc phục, ngăn lỗi tái diễn và lưu bằng chứng có thể truy vết.

## 1. Vì sao chất lượng dữ liệu là điều kiện của ERP?

ERP kết nối các quy trình mua hàng, bán hàng, kho, sản xuất, tài chính, nhân sự và báo cáo trên cùng một nền tảng dữ liệu. Một dữ liệu sai có thể lan qua nhiều bước và nhiều phòng ban:

- Mã nhà cung cấp trùng làm phát sinh hai hồ sơ phải trả cho cùng một đối tác.
- Đơn vị tính sai khiến số lượng tồn kho, nhu cầu mua và giá trị hàng hóa bị lệch.
- Mã hàng thiếu nhóm thuế làm hệ thống xác định thuế sai hoặc không thể phát hành hóa đơn.
- Mã tài khoản hoặc cost center không hợp lệ khiến bút toán bị treo hoặc vào sai nơi chịu chi phí.
- Địa chỉ giao hàng lỗi làm đơn hàng, vận chuyển và hóa đơn không khớp.
- Tồn kho đầu kỳ sai làm kế hoạch sản xuất, phân bổ vật tư và giá vốn sai.
- Dữ liệu khách hàng thiếu điều khoản thanh toán làm tính hạn nợ và nhắc thu tiền sai.
- Quan hệ giữa hóa đơn, đơn hàng và phiếu nhận không đầy đủ làm đối soát ba chiều thất bại.

Trong triển khai ERP, chất lượng dữ liệu phải được quản lý từ khảo sát hiện trạng, thiết kế mô hình dữ liệu, chuẩn hóa master data, migration, SIT/UAT, cutover tới hỗ trợ vận hành. Không thể đợi tới cuối dự án mới kiểm tra dữ liệu, vì lỗi nguồn có thể đã được nhân bản qua nhiều hệ thống và nhiều lần nạp thử.

**Chất lượng dữ liệu là mức độ dữ liệu phù hợp với mục đích sử dụng đã xác định.** Một trường có thể đúng định dạng nhưng sai thực tế; một bản ghi có thể đầy đủ nhưng không còn hiệu lực; một mã có thể duy nhất trong một hệ thống nhưng trùng khi hợp nhất nhiều pháp nhân. Vì vậy, phải đo chất lượng theo quy tắc nghiệp vụ và rủi ro cụ thể, không chỉ theo số ô trống.

## 2. Phạm vi quản trị chất lượng dữ liệu trong ERP

Chất lượng dữ liệu cần được xem xét trên cả dữ liệu chủ, dữ liệu tham chiếu, dữ liệu giao dịch và dữ liệu phục vụ báo cáo.

| Nhóm dữ liệu | Ví dụ | Rủi ro khi sai |
|---|---|---|
| Master data | Nhà cung cấp, khách hàng, vật tư, tài khoản, nhân viên | Trùng đối tượng, sai quyền, sai giao dịch |
| Reference data | Đơn vị tính, tiền tệ, mã thuế, điều khoản thanh toán, trạng thái | Không xác định được quy tắc hoặc mapping |
| Transaction data | Đơn hàng, phiếu nhận, hóa đơn, bút toán, lệnh thanh toán | Sai số tiền, số lượng, trạng thái hoặc liên kết |
| Configuration data | Mapping, bảng quyết định, tham số theo pháp nhân | Quy trình chọn sai logic hoặc sai đơn vị |
| Analytical data | Data mart, báo cáo, KPI, dashboard | Báo cáo sai, quyết định quản trị sai |
| Historical data | Số dư đầu kỳ, chứng từ lịch sử, lịch sử giao dịch | Không đối soát được quá khứ hoặc số dư chuyển đổi |

### Phạm vi theo vòng đời

- **Nguồn:** dữ liệu được tạo ở ERP cũ, spreadsheet, ứng dụng vệ tinh hoặc đối tác.
- **Tiếp nhận:** trích xuất, chuyển đổi, API, file, batch hoặc nhập thủ công.
- **Lưu trữ:** bảng dữ liệu, master record, lịch sử và kho dữ liệu.
- **Sử dụng:** giao dịch nghiệp vụ, workflow, báo cáo, tích hợp.
- **Thay đổi:** sửa, hợp nhất, khóa, mở lại hoặc thay thế bản ghi.
- **Lưu trữ/xóa:** archive, retention, legal hold và xử lý dữ liệu hết hạn.

Mỗi domain cần chỉ rõ hệ thống nguồn có thẩm quyền, người chịu trách nhiệm, quy tắc chất lượng và nơi phát hiện lỗi.

## 3. Các chiều chất lượng dữ liệu

Không có một chỉ số duy nhất đại diện cho chất lượng. Nên định nghĩa nhiều chiều, chọn chiều phù hợp với từng domain và use case.

| Chiều | Câu hỏi | Ví dụ kiểm tra |
|---|---|---|
| **Completeness – Đầy đủ** | Có đủ trường và bản ghi bắt buộc không? | Nhà cung cấp có mã số thuế, tên pháp lý và địa chỉ cần thiết |
| **Validity – Hợp lệ** | Giá trị có đúng kiểu, miền giá trị và quy tắc không? | Ngày giao hàng hợp lệ; mã tiền tệ thuộc danh mục |
| **Accuracy – Chính xác** | Giá trị có phản ánh thực tế và nguồn có thẩm quyền không? | Tài khoản nhận tiền khớp hồ sơ đã xác minh |
| **Consistency – Nhất quán** | Các bản ghi/hệ thống có thống nhất theo quy tắc không? | Mã hàng và đơn vị tính khớp giữa ERP và WMS |
| **Uniqueness – Duy nhất** | Có bản ghi trùng theo khóa nghiệp vụ không? | Không có hai vendor cùng định danh pháp lý trong cùng phạm vi |
| **Timeliness – Kịp thời** | Dữ liệu được cập nhật đủ nhanh cho mục đích sử dụng không? | Trạng thái tồn kho cập nhật trong SLA |
| **Integrity – Toàn vẹn** | Quan hệ và ràng buộc giữa bản ghi có đúng không? | Dòng hóa đơn tham chiếu tới đơn hàng tồn tại |
| **Conformity – Tuân thủ chuẩn** | Dữ liệu có theo chuẩn mã hóa, định dạng và quy ước đã thống nhất không? | Mã đơn vị tính theo danh mục chung |
| **Freshness – Còn mới** | Dữ liệu có được xác minh trong khoảng thời gian cho phép không? | Hồ sơ nhà cung cấp được rà soát định kỳ |
| **Accessibility – Khả năng truy cập** | Người/quy trình hợp lệ có thể dùng dữ liệu khi cần không? | Dịch vụ master data sẵn sàng theo SLA |

Một dimension có thể đo ở cấp trường, bản ghi, tập dữ liệu, giao dịch hoặc quy trình. Ví dụ completeness ở cấp trường là tỷ lệ trường bắt buộc có giá trị; completeness ở cấp bản ghi là tỷ lệ bản ghi có đủ tất cả trường bắt buộc. Hai chỉ số này không giống nhau và không nên dùng lẫn.

## 4. Biến quy tắc nghiệp vụ thành quy tắc chất lượng

Một quy tắc chất lượng phải có ý nghĩa nghiệp vụ, phạm vi và cách kiểm tra có thể lặp lại.

### Thành phần của một data quality rule

- Rule ID và tên.
- Domain, entity, bảng/trường hoặc quy trình liên quan.
- Mục đích và rủi ro cần kiểm soát.
- Định nghĩa điều kiện đạt/không đạt.
- Phạm vi bản ghi và bộ lọc áp dụng.
- Thời điểm đo và timezone nếu có.
- Nguồn dữ liệu và hệ thống có thẩm quyền.
- Tử số, mẫu số hoặc cách tính.
- Ngưỡng cảnh báo và ngưỡng chấp nhận.
- Mức độ nghiêm trọng nếu vi phạm.
- Owner, steward và người phê duyệt.
- Cách xử lý bản ghi lỗi và ngoại lệ được phép.
- Phiên bản, ngày hiệu lực và lịch sử thay đổi.

### Ví dụ quy tắc

| Rule ID | Domain | Quy tắc | Mức kiểm soát |
|---|---|---|---|
| DQ-VND-001 | Vendor | Nhà cung cấp đang hoạt động phải có mã định danh pháp lý hợp lệ | Critical |
| DQ-VND-002 | Vendor | Một định danh pháp lý không được gắn với nhiều hồ sơ đang hoạt động trong cùng phạm vi | High |
| DQ-ITEM-003 | Item | Vật tư mua hàng phải có đơn vị mua và hệ số chuyển đổi hợp lệ | High |
| DQ-GL-004 | Finance | Tài khoản được dùng phải còn hiệu lực trong ngày hạch toán | Critical |
| DQ-INV-005 | Inventory | Khoản tồn đầu kỳ phải có mã vật tư, kho, đơn vị tính và số lượng hợp lệ | Critical |
| DQ-CUS-006 | Customer | Khách hàng hoạt động phải có nhóm công nợ và điều khoản thanh toán theo chính sách | High |

Các quy tắc trên là ví dụ. Owner nghiệp vụ phải xác định điều kiện thật theo quy trình, pháp nhân, chính sách và yêu cầu pháp lý.

### Quy tắc phải có ngoại lệ được quản lý

Một trường có thể được phép trống trong một số loại đối tượng. Ví dụ, mã số thuế có thể không áp dụng cho một loại khách hàng theo quy tắc đã được xác minh. Không nên biến mọi trường trống thành lỗi. Hãy xác định rõ:

- Bắt buộc trong trường hợp nào?
- Điều kiện miễn trừ là gì?
- Ai được phê duyệt ngoại lệ?
- Ngoại lệ có thời hạn hay không?
- Có phải lưu bằng chứng và lý do không?

Ngoại lệ không được dùng để che dữ liệu thiếu hàng loạt hoặc né tiêu chí cutover.

## 5. Định nghĩa chỉ số có tử số và mẫu số rõ ràng

Một KPI chất lượng chỉ có ý nghĩa khi người đọc hiểu chính xác dữ liệu nào được tính.

Ví dụ, “completeness 95%” chưa đủ. Cần biết:

- 95% của số bản ghi hay số trường?
- Bản ghi inactive có nằm trong mẫu số không?
- Dữ liệu của pháp nhân nào và tại thời điểm nào?
- Các trường không áp dụng được xử lý ra sao?
- Bản ghi lỗi bị loại khỏi mẫu số hay vẫn tính?
- Nguồn trích xuất và phiên bản rule nào được dùng?

### Mẫu định nghĩa metric

| Trường | Nội dung |
|---|---|
| Metric ID | DQ-VENDOR-COMPLETE |
| Tên | Tỷ lệ hồ sơ nhà cung cấp đầy đủ |
| Population | Nhà cung cấp active thuộc TM01 tại thời điểm chốt |
| Unit of measure | Bản ghi |
| Numerator | Số bản ghi có đủ tất cả trường bắt buộc |
| Denominator | Tổng số bản ghi active trong phạm vi, trừ trường hợp miễn được duyệt |
| Formula | Numerator / Denominator × 100% |
| Source | ERP vendor master snapshot |
| As-of | Thời điểm chốt dữ liệu |
| Frequency | Hằng ngày hoặc theo đợt migration |
| Target | Theo risk appetite được owner phê duyệt |
| Owner | Vendor data owner |
| Rule version | Phiên bản rule đang áp dụng |

### Quy tắc tính cần nhất quán

- Dùng cùng một định nghĩa population giữa các kỳ so sánh.
- Không thay đổi mẫu số để làm tỷ lệ đẹp hơn.
- Ghi rõ bản ghi bị loại trừ và lý do.
- Không coi giá trị placeholder như “N/A”, “0000” hoặc “UNKNOWN” là dữ liệu đầy đủ nếu không có quy tắc cho phép.
- Chốt thời điểm đo; nếu dữ liệu tiếp tục thay đổi, ghi snapshot ID.
- Lưu phiên bản query/rule và thời gian chạy.
- Nếu đo bằng mẫu, công bố phương pháp chọn mẫu và độ tin cậy phù hợp.

## 6. Công thức cho các chỉ số phổ biến

### Completeness

Tỷ lệ bản ghi đáp ứng đầy đủ các trường bắt buộc:

\[
Completeness = \frac{\text{Số bản ghi đủ trường bắt buộc}}{\text{Tổng bản ghi trong phạm vi}} \times 100\%
\]

Có thể đo riêng theo từng trường để tìm điểm nghẽn. Không nên chỉ dùng tỷ lệ tổng vì một trường trọng yếu có thể rất thấp nhưng bị che bởi nhiều trường khác.

### Validity

\[
Validity = \frac{\text{Số giá trị/bản ghi vượt qua quy tắc hợp lệ}}{\text{Tổng giá trị/bản ghi được kiểm tra}} \times 100\%
\]

Quy tắc có thể kiểm tra kiểu dữ liệu, định dạng, miền giá trị, ngày hiệu lực, quan hệ danh mục hoặc biểu thức nghiệp vụ.

### Accuracy

\[
Accuracy = \frac{\text{Số giá trị được xác minh đúng với nguồn có thẩm quyền}}{\text{Tổng giá trị được xác minh}} \times 100\%
\]

Accuracy thường cần đối chiếu với nguồn chuẩn, chứng từ hoặc mẫu xác minh. Không thể kết luận accuracy chỉ từ việc giá trị khớp regex.

### Uniqueness

Có thể đo theo tỷ lệ bản ghi không thuộc nhóm trùng:

\[
Uniqueness = \frac{\text{Số bản ghi không trùng theo khóa nghiệp vụ}}{\text{Tổng bản ghi trong phạm vi}} \times 100\%
\]

Cần định nghĩa khóa trùng và phạm vi. Hai khách hàng có cùng tên chưa chắc là một; hai nhà cung cấp có cùng mã số định danh trong cùng thẩm quyền có thể là trùng nghiêm trọng.

### Consistency

\[
Consistency = \frac{\text{Số đối chiếu khớp theo quy tắc}}{\text{Tổng đối chiếu hợp lệ}} \times 100\%
\]

Chỉ so sánh các hệ thống được xác định là phải đồng bộ và cùng thời điểm logic. Nếu một hệ thống cập nhật theo batch mỗi đêm, không thể coi chênh lệch trước thời điểm batch là lỗi ngay lập tức.

### Timeliness

\[
Timeliness = \frac{\text{Số bản ghi được cập nhật trong SLA}}{\text{Tổng bản ghi cần cập nhật}} \times 100\%
\]

Phải xác định SLA theo loại dữ liệu và quy trình. Trạng thái giao hàng có thể cần cập nhật trong vài phút, trong khi rà soát hồ sơ nhà cung cấp có thể theo chu kỳ dài hơn.

### Referential integrity

\[
Referential\ Integrity = \frac{\text{Số khóa tham chiếu tới bản ghi hợp lệ}}{\text{Tổng khóa tham chiếu cần kiểm tra}} \times 100\%
\]

Ví dụ: mọi dòng hóa đơn phải tham chiếu tới nhà cung cấp tồn tại và mọi dòng bút toán phải tham chiếu tài khoản hợp lệ tại ngày hạch toán.

## 7. Thiết kế scorecard theo domain và rủi ro

Một dashboard quản trị dữ liệu nên cho biết domain nào đang có vấn đề, ảnh hưởng đến quy trình nào và ai chịu trách nhiệm xử lý.

### Ví dụ scorecard

| Domain | Completeness | Validity | Uniqueness | Consistency | Timeliness | Mức rủi ro |
|---|---:|---:|---:|---:|---:|---|
| Vendor | 95% | 98% | 97,5% | 97,2% | 95% | Cao |
| Customer | 98% | 99% | 99% | 98% | 96% | Trung bình |
| Item | 97% | 96% | 99,5% | 94% | 98% | Cao |
| Finance master | 99,5% | 99,8% | 100% | 99% | 99% | Rất cao |

Số liệu trên chỉ là ví dụ học tập, không phải kết quả đo của một hệ thống thực. Domain finance master có thể có tỷ lệ tốt nhưng vẫn cần kiểm soát nghiêm vì một lỗi tài khoản có thể ảnh hưởng nhiều bút toán.

### Có nên tính một điểm tổng hợp?

Có thể dùng điểm tổng hợp để theo dõi xu hướng, nhưng không nên để nó thay thế các ngưỡng bắt buộc theo chiều. Ví dụ, một domain đạt 97% tổng thể nhưng có 2% tài khoản ngân hàng chưa xác minh vẫn có thể không đủ điều kiện chạy thanh toán.

Nếu dùng trọng số, cần:

- Công bố dimension, trọng số và lý do.
- Không cho điểm tốt ở trường ít quan trọng bù cho lỗi critical.
- Có ngưỡng chặn riêng cho trường trọng yếu.
- Giữ cả điểm từng chiều và số lượng lỗi tuyệt đối.
- Kiểm tra thay đổi trọng số không làm biến động KPI giả tạo.

### Phân đoạn scorecard

Nên lọc theo:

- Pháp nhân và chi nhánh.
- Domain và entity.
- Hệ thống nguồn.
- Loại giao dịch.
- Wave/release.
- Mức criticality.
- Owner và nhóm tạo dữ liệu.
- Thời gian phát sinh và tuổi issue.

Tổng toàn tập đoàn có thể che lỗi tập trung ở một pháp nhân hoặc một kho.

## 8. Chọn ngưỡng chất lượng theo mức độ rủi ro

Không có một ngưỡng chung áp dụng cho mọi trường dữ liệu. Ngưỡng phải dựa trên hậu quả khi dữ liệu sai.

| Mức độ | Ví dụ | Cách đặt ngưỡng |
|---|---|---|
| Critical | Tài khoản thanh toán, mã pháp nhân, tài khoản hạch toán trọng yếu, thuế | Có thể yêu cầu 100% trường hợp giao dịch cần dùng được xác minh |
| High | Đơn vị tính, mã kho, điều khoản thanh toán, phân loại hàng | Ngưỡng cao và có kiểm tra trước khi giao dịch |
| Medium | Mô tả bổ sung, thuộc tính báo cáo ít ảnh hưởng | Có thể chấp nhận tỷ lệ thấp hơn với backlog và owner |
| Low | Trường thông tin tham khảo không dùng trong giao dịch | Theo dõi xu hướng, xử lý theo kế hoạch |

Ví dụ một quy định nội bộ có thể đặt:
- 100% tài khoản thụ hưởng dùng trong lệnh thanh toán đã được xác minh.
- 100% tài khoản GL được dùng trong kỳ còn hiệu lực.
- Ít nhất 98% hồ sơ vendor active đủ trường bắt buộc.
- Không còn orphan reference ở các giao dịch trọng yếu trước cutover.
- Tất cả sai lệch tồn kho vượt ngưỡng trọng yếu phải được giải quyết hoặc phê duyệt ngoại lệ.

Các con số là ví dụ. Chủ nghiệp vụ, tài chính, kiểm soát và data owner phải phê duyệt ngưỡng theo risk appetite, nghĩa vụ pháp lý và mức chấp nhận của dự án.

## 9. Ví dụ tính scorecard nhà cung cấp

*Tất cả dữ liệu, mã, số lượng và ngưỡng trong ví dụ này là giả định học tập.*

Tập dữ liệu vendor active của pháp nhân TM01 có 1.200 hồ sơ tại thời điểm chốt.

| Dimension | Kết quả kiểm tra | Công thức | Điểm |
|---|---:|---|---:|
| Completeness | 1.140 hồ sơ đủ trường bắt buộc / 1.200 | 1.140 / 1.200 | 95,00% |
| Validity | 1.176 hồ sơ qua kiểm tra hợp lệ / 1.200 | 1.176 / 1.200 | 98,00% |
| Uniqueness | 30 hồ sơ nằm trong các nhóm trùng / 1.200 | 1 − 30 / 1.200 | 97,50% |
| Consistency | 1.128 bản ghi khớp / 1.160 bản ghi có đối chiếu hợp lệ | 1.128 / 1.160 | 97,24% |
| Timeliness | 1.140 hồ sơ được rà soát trong SLA / 1.200 | 1.140 / 1.200 | 95,00% |
| Accuracy | 94 giá trị đúng / 100 giá trị được xác minh theo mẫu | 94 / 100 | 94,00% |

Một điểm tổng hợp minh họa có thể dùng trọng số: completeness 25%, validity 20%, uniqueness 20%, consistency 15%, timeliness 10%, accuracy 10%.

\[
Score = 95(0.25)+98(0.20)+97.5(0.20)+97.24(0.15)+95(0.10)+94(0.10)
\]

\[
Score = 96.336\% \approx 96.34\%
\]

Điểm tổng hợp 96,34% không có nghĩa dữ liệu đủ điều kiện thanh toán. Nếu một trong các hồ sơ tài khoản ngân hàng chưa xác minh, giao dịch dùng hồ sơ đó vẫn phải bị chặn. Điểm tổng hợp dùng để theo dõi xu hướng và ưu tiên cải tiến, còn các cổng critical phải được kiểm tra riêng.

### Đọc số liệu đúng cách

- 30 hồ sơ bị ảnh hưởng bởi nhóm trùng là số bản ghi, không phải số nhóm trùng.
- Accuracy 94% là kết quả trên mẫu 100 giá trị, không thể tuyên bố toàn bộ 1.200 hồ sơ chính xác 94%.
- Consistency chỉ tính 1.160 hồ sơ đủ điều kiện đối chiếu; 40 hồ sơ còn lại cần giải thích vì sao chưa thể so sánh.
- Các chiều có thể giao nhau; một hồ sơ vừa thiếu trường vừa không hợp lệ. Không cộng số lỗi của các dimension để suy ra số hồ sơ duy nhất bị ảnh hưởng.

## 10. Thiết kế dashboard chất lượng dữ liệu

Dashboard nên giúp người quản lý trả lời ba câu hỏi:

1. Dữ liệu nào đang không đạt?
2. Vấn đề ảnh hưởng tới giao dịch/quy trình nào và mức độ ra sao?
3. Ai sẽ xử lý, khi nào hoàn thành và kết quả có được xác minh không?

### Thành phần dashboard

- Scorecard theo domain và pháp nhân.
- Xu hướng theo ngày/tuần/tháng và theo wave.
- Số issue theo severity, trạng thái và tuổi.
- Top rule vi phạm và trường dữ liệu gây lỗi.
- Tỷ lệ lỗi theo hệ thống nguồn hoặc nhóm nhập liệu.
- Issue quá SLA và issue tái diễn.
- Số bản ghi bị chặn giao dịch.
- Số ngoại lệ được phê duyệt và thời hạn ngoại lệ.
- Chỉ số trước/sau migration rehearsal.
- Tỷ lệ khắc phục thành công sau xác minh.

### Không chỉ hiển thị phần trăm

Một tỷ lệ 99,5% có thể vẫn tương ứng hàng nghìn bản ghi lỗi nếu dữ liệu có quy mô lớn. Dashboard cần hiển thị cả:

- Tỷ lệ.
- Số lượng bản ghi lỗi.
- Số nhóm trùng.
- Giá trị giao dịch bị ảnh hưởng.
- Số pháp nhân/quy trình bị ảnh hưởng.
- Tuổi issue và severity.
- Owner, hạn xử lý và trạng thái.

## 11. Phát hiện vấn đề dữ liệu

Nguồn phát hiện có thể là:

- Data profiling và rule scan định kỳ.
- Báo cáo ngoại lệ của ERP.
- Lỗi nhập liệu hoặc validation khi tạo giao dịch.
- Kết quả migration rehearsal và reconciliation.
- Lỗi tích hợp/API hoặc file import.
- SIT/UAT defect.
- Phản ánh của người dùng hoặc bộ phận hỗ trợ.
- Kiểm toán nội bộ/ngoại bộ.
- Đối soát giữa ERP, WMS, MES, ngân hàng, hóa đơn và data warehouse.
- Cảnh báo bất thường hoặc thay đổi đột ngột trong KPI.

### Phát hiện tự động và phát hiện thủ công

Phát hiện tự động phù hợp với quy tắc có thể kiểm tra lặp lại: null, định dạng, domain, khóa trùng, tham chiếu thiếu, chênh lệch số dư. Phát hiện thủ công cần thiết cho accuracy, tính hợp pháp của hồ sơ, cách phân loại nghiệp vụ hoặc trường hợp ngoại lệ.

Không nên tự động đánh dấu một bản ghi là sai chỉ vì một thuật toán fuzzy matching đưa ra điểm tương đồng cao. Đối sánh gần đúng nên tạo candidate để steward xác minh, đặc biệt với hợp nhất vendor/customer.

## 12. Phân biệt data issue với các loại vấn đề khác

Không phải mọi lỗi xuất hiện trong dữ liệu đều bắt nguồn từ dữ liệu nguồn.

| Loại vấn đề | Dấu hiệu | Owner xử lý chính |
|---|---|---|
| Data defect | Giá trị sai, thiếu, trùng hoặc không còn hiệu lực | Data owner/steward và source owner |
| Process defect | Quy trình tạo hoặc kiểm tra dữ liệu không đủ | Business process owner |
| Configuration defect | Mapping, rule hoặc validation ERP sai | Functional/configuration owner |
| Integration defect | API, transform, retry hoặc đồng bộ sai | Integration owner |
| Access/control defect | Người dùng/tài khoản sửa dữ liệu trái quyền | Security/control owner |
| Requirement gap | Quy tắc dữ liệu chưa được xác định hoặc mâu thuẫn | Business owner/solution owner |
| Migration defect | Extract/transform/load làm mất hoặc đổi dữ liệu | Migration lead và data owner |
| Reporting defect | Logic báo cáo hoặc tập dữ liệu phân tích sai | BI/reporting owner |

Ví dụ: ERP hiển thị sai đơn vị tính. Nguyên nhân có thể là master data sai, mapping UOM sai, API chuyển đổi sai hoặc báo cáo dùng sai trường. Sửa trực tiếp bản ghi trên ERP mà không xác định nguyên nhân có thể khiến lỗi tiếp tục xuất hiện từ hệ thống nguồn.

### Triage trước khi giao việc

- Xác định dữ liệu nguồn và hệ thống có thẩm quyền.
- Kiểm tra lỗi xảy ra ở nguồn, khi truyền, khi biến đổi hay khi sử dụng.
- Xác định phạm vi bản ghi và giao dịch.
- Xác định có phải lỗi quy tắc hoặc thiết kế hay không.
- Gán đúng loại issue và owner có quyền sửa.
- Nếu chưa rõ, giữ trạng thái NEEDS_TRIAGE, không đẩy qua lại giữa các nhóm.

## 13. Sổ đăng ký vấn đề dữ liệu

Mỗi issue cần một ID duy nhất, có thể liên kết với nhiều bản ghi lỗi và nhiều hành động khắc phục.

### Trường thông tin tối thiểu

| Nhóm | Trường |
|---|---|
| Định danh | Issue ID, tiêu đề, ngày phát hiện, nguồn phát hiện |
| Phạm vi | Domain, entity, pháp nhân, chi nhánh, hệ thống, wave |
| Quy tắc | Rule ID/version, dimension bị vi phạm |
| Bản ghi | Record ID, số lượng, file/batch/snapshot liên quan |
| Mô tả | Giá trị hiện tại, giá trị mong đợi, điều kiện lỗi |
| Tác động | Giao dịch, tài chính, kho, thuế, báo cáo, khách hàng |
| Phân loại | Data/process/config/integration/migration/access |
| Mức độ | Severity, priority, lý do |
| Owner | Data owner, steward, source owner, resolver |
| Kiểm soát tạm | Chặn, quarantine, cảnh báo, xử lý thủ công |
| Nguyên nhân | Root cause, bằng chứng, mức độ chắc chắn |
| Khắc phục | Hành động, batch, change/CR, người thực hiện |
| Xác minh | Rule chạy lại, mẫu đối chiếu, người xác nhận |
| Thời hạn | SLA, due date, ngày giải quyết |
| Lịch sử | Comment, trạng thái, quyết định, reopen, liên kết issue cha/con |

### Mẫu issue record

~~~yaml
issueId: DQ-2026-00421
domain: VENDOR
entity: TM01
ruleId: DQ-VND-002
dimension: UNIQUENESS
detectedAt: "2026-12-15T09:30:00+07:00"
sourceSystem: ERP_LEGACY
affectedRecords:
  count: 30
  snapshotId: VENDOR-SNAP-20261215
severity: HIGH
status: TRIAGED
owner:
  dataOwner: VENDOR_MASTER_OWNER
  steward: VENDOR_STEWARD_01
impact:
  process:
    - ACCOUNTS_PAYABLE
    - PROCUREMENT
containment:
  action: HOLD_AFFECTED_VENDOR_RECORDS
rootCause: PENDING_ANALYSIS
resolution: PENDING
verification: NOT_RUN
~~~

Đây là cấu trúc minh họa. Không ghi dữ liệu cá nhân, tài khoản ngân hàng hoặc thông tin bí mật vào issue record nếu không cần; dùng ID tham chiếu và kho bằng chứng có phân quyền.

## 14. Phân loại mức độ nghiêm trọng và ưu tiên

Severity mô tả mức hậu quả; priority mô tả thứ tự cần xử lý. Một issue có thể severity cao nhưng đã được containment an toàn, trong khi issue trung bình ảnh hưởng tới mốc cutover gần có thể cần ưu tiên cao.

### Ma trận severity tham khảo

| Mức | Tiêu chí | Ví dụ ERP |
|---|---|---|
| **Critical / P1** | Có thể gây sai tiền, thanh toán sai, sai thuế, sai tồn kho trọng yếu, vi phạm pháp lý hoặc mất kiểm soát | Tài khoản thụ hưởng sai trong lệnh thanh toán sắp gửi |
| **High / P2** | Chặn quy trình quan trọng, ảnh hưởng nhiều bản ghi/pháp nhân hoặc đe dọa cutover | Nhiều vendor trùng làm đối soát công nợ không tin cậy |
| **Medium / P3** | Ảnh hưởng một nhóm người dùng hoặc báo cáo nhưng có workaround kiểm soát | Thiếu thuộc tính mô tả trong một nhóm vật tư |
| **Low / P4** | Ảnh hưởng nhỏ, không chặn giao dịch và không tạo rủi ro kiểm soát đáng kể | Lỗi viết hoa trong mô tả tham khảo |

Đây là phân loại minh họa. Tổ chức phải định nghĩa theo mức thiệt hại, số lượng bản ghi, khả năng lan truyền, khả năng phát hiện, nghĩa vụ tuân thủ và thời điểm go-live.

### Các yếu tố ưu tiên

- Mức độ ảnh hưởng tới tiền, thuế, báo cáo và tài sản.
- Số lượng bản ghi và số pháp nhân bị ảnh hưởng.
- Quy trình có bị dừng hay không.
- Có giao dịch đã phát sinh hoặc đang chờ không.
- Có khả năng sửa sai và đối soát không.
- Có ảnh hưởng tới cutover, close hoặc thời hạn pháp lý không.
- Có workaround an toàn, được phê duyệt hay không.
- Nguy cơ lỗi lan sang hệ thống khác.

Không xếp hạng chỉ dựa vào số lượng bản ghi. Một tài khoản ngân hàng sai duy nhất vẫn có thể là P1.

## 15. Vòng đời xử lý vấn đề dữ liệu

~~~mermaid
flowchart TD
    A["Phát hiện bằng rule, đối soát hoặc người dùng"] --> B["Tạo issue và lưu bằng chứng"]
    B --> C["Triage: xác định loại, phạm vi và tác động"]
    C --> D["Đánh giá severity, priority và SLA"]
    D --> E["Containment: chặn hoặc cô lập rủi ro"]
    E --> F["Phân tích nguyên nhân gốc"]
    F --> G["Chọn phương án và owner khắc phục"]
    G --> H["Sửa nguồn / rule / mapping / quy trình"]
    H --> I["Kiểm thử và chạy lại rule"]
    I --> J{"Đạt tiêu chí xác minh?"}
    J -->|"Chưa"| F
    J -->|"Đạt"| K["Owner xác nhận và đóng issue"]
    K --> L["Theo dõi tái diễn và cập nhật kiểm soát"]
~~~

### Bước 1 — Detect

Ghi nhận rule, snapshot, bản ghi, thời điểm và nguồn phát hiện. Nếu issue được phát hiện qua đối soát, lưu hai phía dữ liệu và điều kiện so sánh.

### Bước 2 — Register

Tạo issue ID, liên kết các record ID và tránh tạo issue trùng cho cùng một nguyên nhân. Nếu cùng nguyên nhân ảnh hưởng nhiều bản ghi, có thể tạo một parent issue và các child item.

### Bước 3 — Triage

Xác định loại lỗi, nguồn có thẩm quyền, phạm vi, quy trình bị ảnh hưởng và khả năng có giao dịch đã phát sinh.

### Bước 4 — Prioritize

Gán severity, priority, SLA, owner và thời điểm cần containment. Issue critical phải được thông báo theo quy trình escalation.

### Bước 5 — Contain

Tạm chặn giao dịch, khóa bản ghi, quarantine file/batch, tắt rule lỗi hoặc yêu cầu xác nhận thủ công theo thẩm quyền. Containment phải có phạm vi và thời hạn; tránh khóa toàn bộ domain khi chỉ một nhóm nhỏ bị lỗi.

### Bước 6 — Root cause

Tìm nguyên nhân gốc ở nguồn, quy trình, mapping, validation, quyền, tích hợp hoặc migration. Không chỉ sửa triệu chứng.

### Bước 7 — Remediate

Chọn sửa nguồn, sửa mapping, hợp nhất master, chạy lại migration, cập nhật quy trình hoặc sửa cấu hình. Mỗi hành động có owner, phiên bản, kế hoạch và bằng chứng.

### Bước 8 — Verify

Chạy lại rule, đối chiếu mẫu và kiểm tra tác động tới giao dịch, báo cáo, pháp nhân khác. Người xác minh cần độc lập phù hợp với mức rủi ro.

### Bước 9 — Close and monitor

Đóng khi đạt tiêu chí, cập nhật tài liệu và theo dõi tái diễn. Nếu lỗi xuất hiện lại, reopen hoặc tạo issue liên quan với quan hệ tới nguyên nhân cũ.

## 16. Phân tích nguyên nhân gốc

Nguyên nhân gốc không phải lúc nào cũng nằm trong dữ liệu. Có thể dùng phân loại sau để điều tra có cấu trúc:

| Nhóm nguyên nhân | Ví dụ |
|---|---|
| People | Người nhập không được đào tạo, thao tác sai, không hiểu định nghĩa trường |
| Process | Không có bước xác minh, trách nhiệm tạo/sửa không rõ |
| Source data | Hệ thống nguồn lưu sai hoặc thiếu dữ liệu |
| System/configuration | Validation, mapping hoặc default rule sai |
| Integration | Trường bị mất, chuyển đổi sai, bản tin đến trễ hoặc lặp |
| Migration | Extract thiếu, transform sai, mapping không đầy đủ |
| Governance | Không có owner, định nghĩa dữ liệu mâu thuẫn, ngoại lệ không được quản lý |
| Master/reference management | Không có quy trình tạo, sửa, khóa hoặc hợp nhất mã |
| Timing | Dữ liệu được đo trước batch đồng bộ hoặc dùng sai ngày hiệu lực |

### Công cụ phân tích

- **5 Whys:** hỏi liên tiếp tại sao để tìm điều kiện hệ thống gây lỗi, không dừng ở “người dùng nhập sai”.
- **Fishbone:** nhóm nguyên nhân theo con người, quy trình, dữ liệu, công nghệ, chính sách và môi trường.
- **Pareto:** tìm nhóm rule/nguồn gây phần lớn issue.
- **Data lineage:** lần theo nguồn, transform, staging, target và báo cáo.
- **Process walkthrough:** quan sát cách dữ liệu được tạo và phê duyệt thực tế.
- **Reproduction:** tái hiện lỗi bằng dữ liệu và phiên bản có kiểm soát.

### Ví dụ 5 Whys

Vấn đề: hai hồ sơ nhà cung cấp cùng một định danh pháp lý được dùng trong quy trình phải trả.

1. Vì sao phát sinh hai hồ sơ? Hai đơn vị tạo vendor độc lập.
2. Vì sao không phát hiện trùng? Hệ thống nguồn chỉ kiểm tra mã nội bộ, không kiểm tra định danh pháp lý.
3. Vì sao không có kiểm tra chung? Quy trình tạo vendor chưa có quy tắc đối sánh giữa các đơn vị.
4. Vì sao quy trình không có quy tắc? Chưa có data owner chịu trách nhiệm danh mục vendor dùng chung.
5. Vì sao không có owner? Mô hình quản trị master data chưa được thiết lập trong chương trình.

Khắc phục bền vững có thể gồm xác lập owner, chuẩn hóa định danh, kiểm tra trùng trước khi tạo, quy trình merge có phê duyệt và rà soát các hồ sơ hiện có. Chỉ xóa một bản ghi trùng không giải quyết nguyên nhân.

## 17. Chọn phương án khắc phục đúng tầng

| Phương án | Khi phù hợp | Kiểm soát cần có |
|---|---|---|
| Sửa tại source system | Nguồn gốc có thẩm quyền chứa giá trị sai | Owner nguồn phê duyệt, lưu giá trị trước/sau |
| Chuẩn hóa master data | Mã, tên, địa chỉ hoặc phân loại không theo chuẩn | Quy tắc chuẩn, mapping, dedup và phê duyệt |
| Merge/hợp nhất bản ghi | Nhiều record đại diện cùng đối tượng | Kiểm tra giao dịch liên quan, survivor ID, lịch sử và rollback |
| Sửa transformation/mapping | Dữ liệu đúng ở nguồn nhưng sai khi chuyển đổi | Version mapping, regression và chạy lại có kiểm soát |
| Sửa validation/config | Quy tắc ERP thiếu hoặc sai | Change control, kiểm thử và release |
| Điều chỉnh quy trình | Lỗi phát sinh do thiếu bước kiểm tra hoặc trách nhiệm | SOP, training, workflow và kiểm soát bù |
| Backfill/reprocess | Dữ liệu cũ cần tính lại sau khi sửa nguyên nhân | Phạm vi, idempotency, đối soát trước/sau |
| Exception có thời hạn | Chưa thể sửa ngay nhưng có cách xử lý an toàn | Người duyệt, phạm vi, hạn hết hiệu lực và monitoring |

### Sửa tại nguồn trước khi sửa đích

Nếu dữ liệu sai ở hệ thống nguồn nhưng chỉ sửa trực tiếp trên ERP đích, lần đồng bộ tiếp theo có thể ghi đè giá trị đã sửa. Vì vậy, xác định system of record và sửa tại nơi có thẩm quyền. Nếu ERP được xác định là nguồn chuẩn, các hệ thống khác phải nhận dữ liệu từ ERP theo quy trình master data đã duyệt.

### Bảo vệ lịch sử giao dịch

Không sửa đè chứng từ đã ghi sổ hoặc dữ liệu lịch sử để làm cho báo cáo trông khớp. Dùng quy trình điều chỉnh, đảo, thay thế hoặc correction record theo chính sách kế toán và audit. Master data có thể cần effective dating; transaction data thường cần giữ dấu vết giá trị đã dùng tại thời điểm phát sinh.

## 18. Đo lường tác động và chọn thứ tự khắc phục

Một issue có thể ảnh hưởng nhiều bản ghi nhưng mức độ khác nhau. Nên đánh giá:

- Số lượng bản ghi lỗi và số nhóm lỗi.
- Giá trị giao dịch hoặc số dư bị ảnh hưởng.
- Số pháp nhân, chi nhánh, kho và quy trình.
- Số chứng từ đã tạo hoặc đang chờ.
- Số hệ thống nhận dữ liệu sai.
- Khả năng lan truyền trong các batch tiếp theo.
- Mốc cutover, close, thanh toán hoặc kê khai sắp tới.
- Chi phí sửa, thời gian và rủi ro của phương án.
- Khả năng xác minh sau khắc phục.

### Ví dụ phân bổ ưu tiên

Giả sử có ba issue trong đợt migration:

| Issue | Phạm vi | Tác động | Ưu tiên đề xuất |
|---|---|---|---|
| DQ-101 | 4 tài khoản thụ hưởng chưa xác minh | Có thể trả tiền sai | P1, chặn thanh toán liên quan |
| DQ-102 | 2.000 vật tư thiếu mô tả phụ | Không chặn giao dịch cốt lõi | P3, xử lý theo batch |
| DQ-103 | 18 kho có mapping đơn vị tính sai | Có thể sai tồn kho và xuất nhập | P1/P2 tùy giao dịch, chặn các mã/kho bị ảnh hưởng |

Ví dụ cho thấy số lượng nhỏ không đồng nghĩa rủi ro thấp. Một issue có thể cần containment ngay dù số bản ghi ít.

### Ước lượng khối lượng xử lý

Có thể phân nhóm theo loại hành động:

- Sửa thủ công từng record.
- Sửa theo batch có kiểm tra.
- Hợp nhất master data.
- Sửa code/mapping và reprocess.
- Xác minh pháp lý/nghiệp vụ.
- Đối soát tài chính và ký xác nhận.

Không chỉ ước lượng số giờ sửa dữ liệu. Phải tính thời gian xác minh, phê duyệt, chạy lại, kiểm thử hồi quy và xử lý ngoại lệ.

## 19. SLA, escalation và quản lý tồn đọng

SLA nên quy định thời gian phản hồi, triage, containment, kế hoạch khắc phục và cập nhật tiến độ. Thời gian xử lý cuối cùng phụ thuộc loại lỗi và nguồn dữ liệu.

### Ví dụ SLA tham khảo

| Severity | Xác nhận/triage | Containment | Kế hoạch khắc phục |
|---|---|---|---|
| P1 Critical | Trong 1 giờ làm việc | Ngay khi đánh giá được rủi ro | Cập nhật liên tục, owner và phương án được sponsor/owner thống nhất |
| P2 High | Trong 4 giờ làm việc | Trong ngày hoặc trước giao dịch tiếp theo | Có kế hoạch trong 1 ngày làm việc |
| P3 Medium | Trong 1 ngày làm việc | Theo lịch vận hành an toàn | Có kế hoạch trong 3 ngày làm việc |
| P4 Low | Trong 3 ngày làm việc | Thường không cần containment | Xếp backlog theo chu kỳ cải tiến |

Đây là ví dụ để thiết kế SLA, không phải cam kết dịch vụ chung. Cần tính giờ làm việc, ngày nghỉ, múi giờ, mức hỗ trợ và thời gian phụ thuộc nhà cung cấp.

### Escalation

Chuyển cấp khi:

- P1 ảnh hưởng thanh toán, thuế, tài sản hoặc dữ liệu nhạy cảm.
- Issue vượt SLA hoặc không có owner.
- Phạm vi lan sang nhiều pháp nhân/hệ thống.
- Có nguy cơ ảnh hưởng cutover hoặc kỳ đóng sổ.
- Phương án sửa cần thay đổi cấu hình, tích hợp hoặc baseline.
- Issue tái diễn sau khi đã đóng.
- Có tranh chấp về system of record hoặc quyền phê duyệt.

### Backlog aging

Theo dõi tuổi issue theo severity và domain. Một backlog có nhiều issue P4 tồn lâu có thể chấp nhận; nhiều issue P1/P2 quá hạn là dấu hiệu governance hoặc năng lực xử lý không đủ.

Không đóng issue để làm đẹp dashboard nếu chưa đạt tiêu chí xác minh.

## 20. Vai trò và mô hình trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Data owner | Chịu trách nhiệm cuối cùng về định nghĩa, chất lượng và quyền sử dụng domain |
| Data steward | Quản lý rule, giám sát, triage, phối hợp sửa và duy trì metadata |
| Source system owner | Sửa dữ liệu tại hệ thống nguồn và bảo đảm chất lượng đầu vào |
| Business process owner | Xác nhận tác động quy trình và chấp nhận rủi ro nghiệp vụ |
| Functional consultant | Xác định mapping, validation và cấu hình ERP |
| Integration owner | Xử lý lỗi truyền, transform, đồng bộ và replay |
| Migration lead | Quản lý extract, cleanse, transform, load và reconciliation |
| IT/data engineer | Xây dựng profiling, rule scan, pipeline và báo cáo |
| Security/control owner | Đánh giá quyền truy cập, audit và dữ liệu nhạy cảm |
| PM/PMO | Quản lý tiến độ, dependency, SLA và cổng cutover |
| End user | Báo lỗi, xác nhận kết quả và tuân thủ quy trình nhập liệu |

### Nguyên tắc trách nhiệm

- Data owner chịu trách nhiệm quyết định dữ liệu đúng theo nghĩa nghiệp vụ.
- IT có thể phát hiện và hỗ trợ sửa kỹ thuật nhưng không tự quyết định nội dung pháp lý/nghiệp vụ.
- Steward điều phối issue nhưng không nhất thiết là người có quyền sửa mọi nguồn.
- Người thực hiện sửa dữ liệu không tự xác minh độc lập với issue critical nếu chính sách yêu cầu tách biệt.
- Nhà cung cấp ERP chịu trách nhiệm theo phạm vi hợp đồng; không mặc định họ là owner dữ liệu doanh nghiệp.

## 21. Kiểm soát chất lượng trong migration và cutover

Migration là thời điểm rủi ro cao vì dữ liệu từ nhiều nguồn được hợp nhất và chuyển sang mô hình ERP mới.

### Trước mỗi lần rehearsal

- Chốt population và ngày trích xuất.
- Chạy profiling trên nguồn.
- Phân loại lỗi theo dimension và severity.
- Xác định source of truth và survivor rule.
- Làm sạch có phê duyệt và lưu mapping.
- Kiểm tra schema, transformation và validation.
- Ghi số lượng, tổng tiền/số dư và checksum khi phù hợp.

### Trong quá trình migration

- Lưu extract batch ID, transform version, mapping version và load batch ID.
- Ghi số bản ghi đọc, loại bỏ, chuyển đổi, nạp thành công và lỗi.
- Quarantine bản ghi không đạt; không bỏ qua im lặng.
- Giữ liên kết source ID và target ID.
- Chạy validation sau load.
- Đối chiếu quan hệ tham chiếu và tổng hợp nghiệp vụ.
- Ghi nhận ngoại lệ được phê duyệt và owner.

### Trước cutover

- Không còn lỗi critical ảnh hưởng giao dịch trong phạm vi go-live, trừ ngoại lệ có phê duyệt và kiểm soát bù.
- Master data trọng yếu đạt ngưỡng đã duyệt.
- Số dư và dữ liệu giao dịch mở được đối soát.
- Bản ghi lỗi có owner, phương án và hạn xử lý.
- Đã xác nhận hệ thống nguồn dừng/đóng băng theo kế hoạch.
- Có delta load và đối soát cuối.
- Có sign-off của data owner, process owner, finance và migration lead.

### Không dùng tỷ lệ tổng để che lỗi trọng yếu

Nếu 99,9% bản ghi nạp thành công nhưng 0,1% còn lại là tài khoản ngân hàng, tài khoản GL hoặc mã vật tư critical, cutover vẫn có thể không an toàn. Cần tiêu chí theo loại dữ liệu và giao dịch.

## 22. Đối soát sau khắc phục

Một issue không được đóng chỉ vì người thực hiện nói đã sửa. Phải chứng minh lỗi đã hết và không tạo lỗi mới.

### Các lớp xác minh

1. **Record-level:** giá trị mới đáp ứng rule.
2. **Relationship-level:** quan hệ với bản ghi liên quan còn hợp lệ.
3. **Process-level:** giao dịch nghiệp vụ có thể chạy đúng.
4. **Financial/operational reconciliation:** số dư, số lượng, giá trị hoặc trạng thái khớp.
5. **Cross-system:** hệ thống nhận đã được đồng bộ.
6. **Regression:** các bản ghi/quy trình không liên quan vẫn hoạt động đúng.
7. **Monitoring:** lỗi không tái diễn sau một khoảng theo dõi.

### Ví dụ sau khi hợp nhất vendor

- Xác định survivor vendor ID và danh sách alias.
- Kiểm tra đơn hàng mở, hóa đơn, khoản phải trả, thanh toán và hợp đồng liên quan.
- Chuyển tham chiếu theo quy tắc được duyệt.
- Giữ lịch sử ID cũ và quan hệ merged-to.
- Chạy lại kiểm tra trùng.
- Đối soát số dư công nợ theo nhà cung cấp.
- Kiểm tra giao diện WMS/Procurement/Finance nhận đúng mã.
- Chỉ đóng issue khi data owner và AP owner xác nhận.

Không xóa hồ sơ cũ nếu nó là nguồn tham chiếu của chứng từ lịch sử. Hợp nhất master data phải bảo toàn lineage và khả năng tra cứu.

## 23. Ngăn vấn đề tái diễn

Khắc phục từng bản ghi là cần thiết nhưng chưa đủ. Cần thay đổi kiểm soát để lỗi không tiếp tục phát sinh.

Các biện pháp:

- Bổ sung validation ngay tại điểm nhập hoặc API.
- Tạo workflow phê duyệt thay đổi master data.
- Thiết lập matching/dedup trước khi tạo mới.
- Chuẩn hóa danh mục và data contract giữa hệ thống.
- Kiểm tra mapping trong CI/CD hoặc trước mỗi batch.
- Cảnh báo khi metric giảm dưới ngưỡng.
- Tạo dashboard theo nguồn và nhóm tạo dữ liệu.
- Đào tạo người dùng dựa trên lỗi thực tế.
- Rà soát quyền tạo/sửa/xóa dữ liệu.
- Thiết lập periodic recertification cho dữ liệu cần xác minh.
- Cập nhật SOP, data dictionary và quy trình onboarding.
- Theo dõi issue tái diễn theo root cause.

### Kiểm soát phòng ngừa, phát hiện và khắc phục

| Loại | Ví dụ |
|---|---|
| Preventive | Validation, danh mục chuẩn, quyền hạn chế, approval |
| Detective | Profiling, duplicate scan, reconciliation, dashboard |
| Corrective | Sửa nguồn, merge, backfill, reprocess |
| Compensating | Chặn giao dịch, rà soát thủ công, phê duyệt ngoại lệ có hạn |

Một kiểm soát tốt thường kết hợp nhiều loại. Chỉ có báo cáo lỗi hàng tháng nhưng không chặn giao dịch có thể quá muộn đối với dữ liệu thanh toán hoặc thuế.

## 24. Quản lý ngoại lệ và chấp nhận rủi ro

Có thể có dữ liệu chưa đạt mục tiêu nhưng tổ chức vẫn cần vận hành. Ngoại lệ phải được quản lý, không được âm thầm loại khỏi KPI.

Một exception cần:

- Issue ID và rule ID liên quan.
- Bản ghi/phạm vi được miễn.
- Lý do và tác động.
- Biện pháp kiểm soát bù.
- Người chấp nhận rủi ro có thẩm quyền.
- Ngày bắt đầu và ngày hết hạn.
- Owner khắc phục lâu dài.
- Điều kiện thu hồi ngoại lệ.
- Bằng chứng rà soát định kỳ.

Không cho phép ngoại lệ vô thời hạn chỉ vì “hệ thống cũ chưa sửa được”. Nếu ngoại lệ ảnh hưởng thanh toán, thuế, báo cáo hoặc quyền truy cập, phải có chủ kiểm soát phù hợp phê duyệt.

### Ngoại lệ khác với lỗi đã sửa

- **Resolved:** dữ liệu/kiểm soát đã được sửa và xác minh.
- **Accepted exception:** rủi ro còn tồn tại nhưng được chấp nhận trong phạm vi, thời hạn và kiểm soát cụ thể.
- **Deferred:** được hoãn theo kế hoạch, chưa được coi là resolved.
- **False positive:** rule phát hiện sai, cần cập nhật rule và lưu bằng chứng.

Dashboard phải phân biệt các trạng thái này.

## 25. Chỉ số hiệu quả của cơ chế xử lý issue

Ngoài KPI chất lượng, cần đo hiệu quả quy trình xử lý.

| KPI | Công thức/ý nghĩa |
|---|---|
| Issue detection rate | Số issue phát hiện trước khi ảnh hưởng giao dịch / tổng issue được xác nhận |
| Mean time to triage | Thời gian trung bình từ phát hiện đến phân loại |
| Mean time to contain | Thời gian từ phát hiện đến kiểm soát rủi ro |
| Mean time to resolve | Thời gian từ mở đến khắc phục |
| SLA compliance | Issue xử lý đúng SLA / issue đến hạn |
| Reopen rate | Issue mở lại / issue đã đóng |
| Recurrence rate | Issue cùng root cause tái diễn / issue đã xử lý |
| Backlog aging | Số issue theo nhóm tuổi và severity |
| First-time fix rate | Issue đạt xác minh ngay lần đầu / issue đã xử lý |
| Prevention effectiveness | Mức giảm lỗi mới sau khi triển khai kiểm soát phòng ngừa |
| Data quality trend | Thay đổi từng dimension theo kỳ |
| Exception expiry compliance | Ngoại lệ được rà soát/đóng đúng hạn / ngoại lệ đến hạn |

Không chỉ tối ưu Mean time to resolve. Nếu đóng nhanh nhưng reopen cao, chất lượng xử lý thấp. Cần đo cả containment, xác minh và tái diễn.

## 26. Mẫu biểu vận hành

### Mẫu định nghĩa metric

~~~text
METRIC ID:
DOMAIN / ENTITY / LEGAL ENTITY:
DIMENSION:
BUSINESS PURPOSE / RISK:
POPULATION / FILTER:
NUMERATOR:
DENOMINATOR:
FORMULA / UNIT:
SOURCE SYSTEM / SNAPSHOT:
AS-OF TIME / TIMEZONE:
EXCLUSIONS / EXCEPTION RULE:
TARGET / WARNING / BREACH THRESHOLD:
OWNER / STEWARD:
RULE VERSION:
MEASUREMENT FREQUENCY:
ACTION WHEN BREACHED:
APPROVAL / EFFECTIVE DATE:
~~~

### Mẫu ghi nhận issue

~~~text
ISSUE ID / TITLE:
DETECTED AT / SOURCE:
DOMAIN / ENTITY / LEGAL ENTITY / WAVE:
RULE ID / VERSION / DIMENSION:
AFFECTED RECORD IDS / COUNT / VALUE:
CURRENT VALUE / EXPECTED CONDITION:
BUSINESS PROCESS / SYSTEMS AFFECTED:
SEVERITY / PRIORITY / SLA:
CONTAINMENT / OWNER / DUE DATE:
ROOT CAUSE CATEGORY / EVIDENCE:
REMEDIATION PLAN / CHANGE REFERENCE:
VALIDATION RULE / TEST / RECONCILIATION:
VERIFIER / APPROVAL:
STATUS: NEW / TRIAGED / CONTAINED / REMEDIATING / VERIFYING / RESOLVED / EXCEPTION / REOPENED
CLOSURE DATE / FOLLOW-UP DATE:
~~~

### Mẫu báo cáo scorecard theo kỳ

| Domain | Population | Critical issue | Completeness | Validity | Duplicate rate | Overdue issue | Owner |
|---|---:|---:|---:|---:|---:|---:|---|
| Vendor | 1.200 | 7 | 95% | 98% | 2,5% | 4 | Vendor owner |
| Customer | 2.400 | 1 | 98% | 99% | 1,0% | 2 | Customer owner |
| Item | 8.500 | 12 | 97% | 96% | 0,5% | 6 | Item owner |

Số liệu minh họa. Cần ghi rõ snapshot date, rule version và population filter khi phát hành báo cáo thật.

## 27. Bài tập vận dụng

### Đề bài

Trong đợt chuẩn bị migration cho pháp nhân TM01, nhóm dữ liệu vendor có 1.200 hồ sơ active. Kết quả profiling:

- 1.140 hồ sơ có đủ tất cả trường bắt buộc.
- 1.176 hồ sơ vượt kiểm tra định dạng và miền giá trị.
- 30 hồ sơ nằm trong các nhóm nghi trùng.
- Có 1.160 hồ sơ đủ điều kiện để đối chiếu với hệ thống nguồn; 1.128 hồ sơ khớp.
- 1.140 hồ sơ được rà soát trong SLA 12 tháng.
- Nhóm kiểm tra accuracy một mẫu 100 giá trị và xác minh 94 giá trị đúng.
- Trong 30 hồ sơ nghi trùng, có 7 hồ sơ đang được dùng trong các giao dịch phải trả chưa hoàn tất.

**Yêu cầu:**

1. Tính completeness, validity, uniqueness, consistency, timeliness và accuracy.
2. Nêu rõ mẫu số của từng dimension và vì sao accuracy không đại diện cho toàn bộ 1.200 hồ sơ.
3. Nếu dùng trọng số completeness 25%, validity 20%, uniqueness 20%, consistency 15%, timeliness 10%, accuracy 10%, tính điểm tổng hợp.
4. Giải thích vì sao điểm tổng hợp cao vẫn chưa đủ điều kiện cho phép thanh toán.
5. Phân loại và ưu tiên issue liên quan 7 hồ sơ đang dùng trong giao dịch phải trả.
6. Đề xuất containment, root cause analysis, remediation và verification.
7. Nêu bằng chứng cần lưu trước khi đóng issue và trước khi ký cutover.

### Gợi ý tự đối chiếu

- Completeness = 1.140 / 1.200 = 95%.
- Validity = 1.176 / 1.200 = 98%.
- Uniqueness = 1 − 30 / 1.200 = 97,5% nếu 30 là số hồ sơ bị ảnh hưởng bởi các nhóm trùng.
- Consistency = 1.128 / 1.160 ≈ 97,24%; 40 hồ sơ không đủ điều kiện đối chiếu phải được giải thích riêng.
- Timeliness = 1.140 / 1.200 = 95%.
- Accuracy = 94 / 100 = 94% trên mẫu đã xác minh; không suy rộng thành kết quả chắc chắn của toàn bộ population nếu chưa có thiết kế lấy mẫu phù hợp.
- Điểm trọng số = 95×0,25 + 98×0,20 + 97,5×0,20 + 97,24×0,15 + 95×0,10 + 94×0,10 ≈ 96,34%.
- Bảy hồ sơ liên quan giao dịch phải trả cần containment và xác minh trước khi thanh toán; severity cao hoặc critical tùy khả năng sai người nhận và tình trạng xác minh.
- Bằng chứng gồm snapshot, rule version, danh sách record ID, kết quả đối sánh, phê duyệt hợp nhất/sửa, audit giá trị trước-sau, test chạy lại, đối soát công nợ và sign-off.

## 28. Checklist nghiệm thu quản trị chất lượng dữ liệu

### Định nghĩa và đo lường

- [ ] Domain, entity, data owner và system of record đã được xác định.
- [ ] Mỗi metric có population, tử số, mẫu số, bộ lọc và thời điểm đo.
- [ ] Quy tắc chất lượng có ID, version, owner và ngày hiệu lực.
- [ ] Ngoại lệ và điều kiện miễn trừ được định nghĩa, có phê duyệt.
- [ ] Ngưỡng dựa trên rủi ro và có cổng critical riêng.
- [ ] Dashboard hiển thị cả tỷ lệ, số lượng và tác động.

### Xử lý issue

- [ ] Có issue ID và liên kết record/rule/snapshot.
- [ ] Triage phân biệt data, process, config, integration, access và migration.
- [ ] Severity, priority, SLA và owner rõ.
- [ ] Có containment khi cần.
- [ ] Root cause có bằng chứng.
- [ ] Remediation sửa đúng tầng và giữ lịch sử.
- [ ] Verification độc lập phù hợp rủi ro.
- [ ] Issue đóng có tiêu chí, evidence và follow-up.
- [ ] Exception có hạn và người chấp nhận rủi ro.

### Migration và vận hành

- [ ] Có profiling trước mỗi rehearsal.
- [ ] Có extract/transform/load batch ID và mapping version.
- [ ] Bản ghi lỗi được quarantine, không bị bỏ qua im lặng.
- [ ] Có đối soát record-level, relationship-level và tổng hợp nghiệp vụ.
- [ ] Master data trọng yếu đạt ngưỡng đã duyệt.
- [ ] Dữ liệu critical có bằng chứng xác minh.
- [ ] Có owner, runbook, SLA và dashboard sau go-live.
- [ ] Có quy trình theo dõi lỗi tái diễn và cải tiến phòng ngừa.

## 29. Ghi nhớ

Quản trị chất lượng dữ liệu ERP cần kết hợp **định nghĩa rõ dimension và metric, đo lường có tử số/mẫu số minh bạch, ngưỡng theo rủi ro và cơ chế xử lý issue có trách nhiệm**. Điểm tổng hợp chỉ hỗ trợ theo dõi; nó không thay thế các cổng kiểm soát đối với tài khoản thanh toán, thuế, tài khoản kế toán, tồn kho và dữ liệu trọng yếu.

Một vấn đề dữ liệu chỉ được coi là xử lý xong khi đã xác định phạm vi, tìm nguyên nhân gốc, khắc phục đúng tầng, chạy lại kiểm tra, đối soát tác động và có owner xác nhận. Trong migration và cutover, phải lưu snapshot, mapping, batch, ngoại lệ và sign-off để chứng minh dữ liệu đủ tin cậy cho quy trình ERP. Theo dõi tái diễn và củng cố kiểm soát tại nguồn giúp chất lượng được duy trì sau go-live, thay vì chỉ làm sạch một lần cho dự án.

