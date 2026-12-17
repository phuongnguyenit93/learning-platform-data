# Quản lý ngoại lệ không thể sửa tự động và người chấp thuận

## 1. Mục tiêu và bối cảnh trong triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, làm sạch và mapping dữ liệu diễn ra từ khảo sát hệ thống cũ, fit-gap, thiết kế dữ liệu, chuẩn bị migration, chạy thử, kiểm thử liên phòng ban đến cutover và nghiệm thu. Các quy tắc tự động có thể chuẩn hóa định dạng, tra cứu mã, chuyển đổi đơn vị hoặc phát hiện bản ghi trùng. Tuy nhiên, có những dữ liệu thiếu căn cứ, mâu thuẫn hoặc có rủi ro nghiệp vụ mà công cụ không thể tự quyết định an toàn.

Ví dụ:

- Hồ sơ nhà cung cấp thiếu mã số thuế hoặc có hai bản ghi gần giống nhưng chưa rõ có phải cùng một pháp nhân.
- Điều khoản thanh toán cũ không có mã tương ứng trong ERP mới.
- Tài khoản ngân hàng trên file nguồn khác với hồ sơ đã được xác minh.
- Một cost center không rõ thuộc pháp nhân nào hoặc đã hết hiệu lực.
- Số dư tồn kho lệch giữa báo cáo kho và sổ kế toán, không xác định được nguyên nhân.
- Một giao dịch mở thiếu thông tin cần thiết để tiếp tục xử lý sau cutover.

Những trường hợp này phải được ghi nhận thành **ngoại lệ dữ liệu (data exception)**, cô lập khỏi luồng nạp tự động và giao cho người có trách nhiệm xem xét. Mục tiêu không phải làm cho mọi bản ghi đều được nạp bằng mọi giá, mà là bảo đảm mỗi ngoại lệ có nguyên nhân, tác động, người xử lý, quyết định có thẩm quyền và bằng chứng.

Sau bài này, người học có thể:

1. Nhận diện trường hợp nào được tự sửa và trường hợp nào phải chuyển sang xử lý ngoại lệ.
2. Thiết kế exception record và queue có thể truy vết.
3. Phân biệt người phát hiện, data steward, data owner, người đề xuất xử lý và người chấp thuận.
4. Chọn đúng cấp phê duyệt theo mức độ rủi ro và thẩm quyền.
5. Quản lý các phương án sửa, loại trừ, hoãn, giữ nguyên có điều kiện hoặc từ chối.
6. Theo dõi SLA, escalation, audit, retry và đối soát đến khi đóng ngoại lệ.

## 2. Ngoại lệ không thể sửa tự động là gì?

Một **ngoại lệ không thể sửa tự động** là bản ghi hoặc điều kiện dữ liệu mà quy tắc hiện có không đủ căn cứ để đưa ra một giá trị đúng, hoặc việc tự động sửa có thể gây sai lệch nghiệp vụ, tài chính, pháp lý, bảo mật hay kiểm soát.

Phân biệt ba tình huống:

| Tình huống | Ví dụ | Cách xử lý |
|---|---|---|
| Lỗi định dạng có quy tắc rõ | Chuỗi có khoảng trắng đầu/cuối; ngày có format nguồn đã xác nhận. | Có thể tự chuẩn hóa và ghi log. |
| Giá trị sai nhưng có nguồn chuẩn xác định | Mã quốc gia cũ có crosswalk duy nhất đã được owner duyệt. | Có thể tự chuyển theo mapping version đã phê duyệt. |
| Không đủ căn cứ hoặc nhiều cách hiểu | Hai nhà cung cấp gần giống; mã điều khoản không rõ; tài khoản ngân hàng mâu thuẫn. | Tạo exception, quarantine và yêu cầu owner quyết định. |

Không phải mọi bản ghi bị reject đều cần cùng một cấp phê duyệt. Lỗi kỹ thuật tạm thời có thể retry; lỗi dữ liệu cần owner xử lý; sai lệch trọng yếu có thể cần tài chính, pháp chế hoặc cấp quản trị cao hơn.

**Nguyên tắc:** tự động hóa chỉ được sửa khi quy tắc đã được xác định, dữ liệu đầu vào đủ tin cậy, kết quả có thể kiểm chứng và rủi ro nằm trong phạm vi được phê duyệt. Nếu thiếu một trong các điều kiện đó, không tự suy đoán giá trị thay thế.

## 3. Phân loại ngoại lệ dữ liệu

Phân loại thống nhất giúp chọn đúng người xử lý và đúng cách quyết định.

| Nhóm ngoại lệ | Dấu hiệu | Ví dụ ERP | Người cần tham gia |
|---|---|---|---|
| Thiếu dữ liệu bắt buộc | Trường null/rỗng hoặc thiếu chứng từ. | Supplier thiếu tên pháp lý; PO mở thiếu ngày giao. | Data owner, process owner. |
| Sai định dạng/domain | Giá trị không khớp kiểu hoặc danh mục. | Mã tiền tệ không hợp lệ; ngày không parse được. | Data steward, owner danh mục. |
| Không có crosswalk | Mã nguồn không có giá trị đích tương ứng. | Payment term X999 không có mapping. | Owner miền dữ liệu, tài chính/mua hàng. |
| Trùng hoặc nghi trùng | Hai bản ghi có khóa/tên/thuộc tính gần nhau. | Hai supplier có tên gần giống và cùng mã số thuế. | Data steward, owner, kiểm soát nếu nhạy cảm. |
| Mâu thuẫn giữa nguồn | Hai hệ thống đưa ra giá trị khác nhau. | Địa chỉ hoặc tài khoản ngân hàng không khớp. | System owner, data owner, bộ phận xác minh. |
| Tham chiếu không tồn tại | Khóa ngoại không tìm thấy đối tượng đích. | PO tham chiếu item hoặc cost center không có. | Owner của đối tượng được tham chiếu. |
| Sai lệch nghiệp vụ/tài chính | Số lượng, giá trị hoặc trạng thái không đối soát. | Tồn kho nguồn khác sổ cái; công nợ mở không khớp. | Kho, kế toán, tài chính, process owner. |
| Ngoại lệ bảo mật/tuân thủ | Dữ liệu nhạy cảm, quyền hoặc căn cứ sử dụng chưa rõ. | Tệp chứa tài khoản ngân hàng không có xác minh. | Security, pháp chế, owner liên quan. |
| Lỗi kỹ thuật/tích hợp | Timeout, schema mismatch, lỗi dịch vụ. | API master data không phản hồi. | IT/integration owner, operations. |

Một bản ghi có thể có nhiều loại lỗi. Exception register nên cho phép gắn nhiều reason code nhưng phải xác định một **lý do chính** để thống kê, phân công và chọn luồng phê duyệt.

## 4. Khi nào được tự động sửa và khi nào phải dừng?

Trước khi áp dụng auto-correction, phải trả lời:

1. Có quy tắc chuyển đổi được tài liệu hóa và phê duyệt không?
2. Có một kết quả duy nhất, không cần phán đoán nghiệp vụ không?
3. Nguồn dữ liệu và crosswalk có đúng phiên bản, phạm vi và ngày hiệu lực không?
4. Việc sửa có thể làm thay đổi ý nghĩa, nghĩa vụ tài chính hoặc quyền của ai không?
5. Có thể ghi lại giá trị trước/sau, rule version và kết quả để audit không?
6. Có test với dữ liệu hợp lệ, biên và không hợp lệ không?

Chỉ tự động sửa khi các điều kiện cần thiết đều đạt. Chuyển sang exception khi:

- Có nhiều giá trị ứng viên và không có quy tắc ưu tiên được duyệt.
- Thiếu bằng chứng gốc hoặc không xác định được nguồn có thẩm quyền.
- Dữ liệu liên quan tới tài khoản nhận tiền, thông tin thuế, định danh pháp lý, số dư hoặc quyền phê duyệt.
- Một phép sửa có thể làm thay đổi giao dịch đã duyệt/đã ghi sổ.
- Quy tắc mapping không có phiên bản approved hoặc đã hết hiệu lực.
- Kết quả validation không nhất quán giữa các hệ thống.
- Không thể xác định mức độ tác động hoặc chủ sở hữu chịu trách nhiệm.

Ví dụ, trim khoảng trắng trong tên hiển thị có thể là chuẩn hóa an toàn. Tự chọn một trong hai tài khoản ngân hàng khi chúng khác nhau không phải là làm sạch tự động; đó là quyết định có rủi ro và cần xác minh.

## 5. Cô lập ngoại lệ và thiết kế exception record

Ngoại lệ phải được đưa vào vùng xử lý riêng (quarantine/staging exception), tránh để bản ghi lỗi đi tiếp vào ERP như dữ liệu hợp lệ.

### 5.1. Trường thông tin tối thiểu

| Trường | Ý nghĩa |
|---|---|
| Exception ID | Mã duy nhất, không tái sử dụng. |
| Batch/Run ID | Migration run hoặc lần xử lý phát hiện ngoại lệ. |
| Source system/object/key | Nguồn, bảng/đối tượng và khóa bản ghi. |
| Target object/key | Đối tượng đích dự kiến và khóa nếu đã tạo. |
| Mapping/rule version | Phiên bản mapping, crosswalk và rule tại thời điểm phát hiện. |
| Reason code | Lý do chính và các lý do phụ. |
| Source value/context | Giá trị liên quan, snapshot và ngữ cảnh cần thiết; che dữ liệu nhạy cảm. |
| Proposed action | Phương án đang đề xuất, chưa đồng nghĩa đã được duyệt. |
| Severity/priority | Mức độ ảnh hưởng và mức ưu tiên xử lý. |
| Owner/assignee | Data owner và người đang xử lý. |
| Approver | Cấp/người có thẩm quyền quyết định theo loại rủi ro. |
| Status | Trạng thái hiện tại trong vòng đời ngoại lệ. |
| Due date/SLA | Hạn xử lý và thời điểm escalation. |
| Evidence links | Tài liệu, xác minh, log, kết quả đối soát và quyết định. |
| Decision/version | Quyết định, người duyệt, thời gian và phiên bản dữ liệu được chấp thuận. |

### 5.2. Giữ giá trị nguồn và giá trị đề xuất riêng biệt

Không ghi đè giá trị nguồn ngay khi người xử lý nhập một đề xuất. Nên lưu:

- Giá trị nguồn tại snapshot.
- Giá trị đề xuất và người đề xuất.
- Giá trị được duyệt và người chấp thuận.
- Giá trị cuối cùng đã nạp vào ERP.
- Transformation/decision reference và thời điểm áp dụng.

Cách tách này giúp biết dữ liệu đã thay đổi ở bước nào, ai chịu trách nhiệm và có thể tái dựng kết quả của từng migration run.

### 5.3. Quarantine

Quarantine cần bảo đảm:

- Bản ghi không được nạp vào luồng chính hoặc dùng để tạo giao dịch khi chưa đủ điều kiện.
- Người xử lý chỉ xem/sửa các trường thuộc phạm vi.
- Dữ liệu nhạy cảm được che hoặc hạn chế truy cập.
- Không mất liên kết tới source key, batch ID và mapping version.
- Có thể xuất báo cáo và tái xử lý sau khi quyết định được duyệt.

Không xóa bản ghi khỏi staging chỉ vì nó bị reject. Cần lưu reject reason và trạng thái để đối soát số lượng nguồn–đích.

## 6. Vòng đời xử lý ngoại lệ

Một vòng đời điển hình:

~~~text
Detected
   |
   v
Quarantined
   |
   v
Triaged / Classified
   |
   v
Assigned to Owner
   |
   v
Evidence & Proposed Resolution
   |
   v
Pending Approval
   |
   +---- Rejected / Need More Evidence ----> Rework
   |
   +---- Approved -------------------------> Remediation
   |
   v
Reprocess / Reload / Exclude / Hold
   |
   v
Validation & Reconciliation
   |
   v
Closed
~~~

### 6.1. Trạng thái gợi ý

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Detected | Công cụ hoặc người dùng phát hiện. | Có Exception ID và dữ liệu nguồn liên quan. |
| Quarantined | Đã chặn khỏi luồng nạp chính. | Xác nhận bản ghi không được xử lý tiếp tự động. |
| Triaged | Đã phân loại, đánh giá tác động và mức ưu tiên. | Có reason code, severity và owner. |
| Assigned | Đã giao cho người xử lý. | Có assignee và hạn xử lý. |
| Evidence Pending | Đang thu thập chứng từ/xác minh. | Bằng chứng đủ để đề xuất phương án. |
| Pending Approval | Đang chờ người có thẩm quyền. | Hồ sơ và khuyến nghị đã đầy đủ. |
| Rework | Bị yêu cầu bổ sung hoặc sửa đề xuất. | Có lý do và hành động cần làm rõ. |
| Approved | Được chấp thuận cho một phương án/phạm vi cụ thể. | Quyết định có thẩm quyền và điều kiện rõ. |
| Rejected | Phương án bị từ chối. | Có lý do; xác định phương án tiếp theo hoặc đóng. |
| Remediating | Đang sửa nguồn, mapping hoặc dữ liệu đích theo quyết định. | Có người thực hiện và log. |
| Reprocessing | Đang chạy lại bản ghi/batch có kiểm soát. | Đúng mapping version và run reference. |
| Reconciled | Kết quả đã được kiểm tra sau xử lý. | Có bằng chứng nguồn–đích và owner xác nhận. |
| Deferred/Hold | Tạm hoãn hoặc giữ ngoài phạm vi nạp. | Có lý do, người chấp thuận, ngày xem xét lại. |
| Closed | Hoàn tất và lưu bằng chứng. | Đạt tiêu chí đóng, không còn hành động mở. |

Không chuyển trực tiếp từ Detected sang Closed chỉ vì người dùng ghi chú “đã xử lý”. Cần có quyết định, hành động thực tế và xác minh sau xử lý.

## 7. Phân loại mức độ và ưu tiên xử lý

Mức độ (severity) phản ánh hậu quả nếu ngoại lệ không được xử lý đúng; ưu tiên (priority) quyết định thứ tự xử lý dựa trên mức độ, thời hạn cutover và phụ thuộc.

| Mức độ | Ví dụ | Hướng xử lý |
|---|---|---|
| Critical | Sai tài khoản nhận tiền, sai số dư trọng yếu, rủi ro pháp lý hoặc có thể ghi nhận giao dịch trái phép. | Chặn nạp/sử dụng, báo ngay owner và cấp có thẩm quyền; không chấp nhận ngoại lệ tạm nếu chưa có kiểm soát hợp lệ. |
| High | Sai master data ảnh hưởng nhiều giao dịch hoặc nhiều pháp nhân; tham chiếu quan trọng không hợp lệ. | Ưu tiên xử lý trước rehearsal/cutover; cần owner và approver rõ. |
| Medium | Một nhóm bản ghi ảnh hưởng quy trình nhưng có cách xử lý thay thế được kiểm soát. | Xử lý theo SLA và đánh giá khả năng chuyển wave. |
| Low | Lỗi mô tả/format không ảnh hưởng giao dịch hoặc kiểm soát trọng yếu. | Xử lý theo batch và quy tắc được duyệt. |

Ví dụ severity không thay thế đánh giá rủi ro thực tế. Một lỗi định dạng tên có thể Low, nhưng nếu trường tên pháp lý được dùng để xác minh đối tác hoặc phát hành chứng từ thì tác động có thể cao hơn.

### 7.1. Yếu tố ưu tiên

- Ảnh hưởng tới thanh toán, kế toán, thuế, tồn kho và nghĩa vụ hợp đồng.
- Số lượng giao dịch/bản ghi phụ thuộc.
- Pháp nhân, đơn vị và nhóm người dùng bị ảnh hưởng.
- Thời điểm cutover, kỳ đóng sổ hoặc hạn pháp lý.
- Có phương án tạm an toàn và có thể đảo ngược hay không.
- Phụ thuộc vào nhà cung cấp, ngân hàng hoặc hệ thống ngoài.

Không dùng số lượng exception thấp để kết luận rủi ro thấp. Một lỗi duy nhất ở tài khoản ngân hàng hoặc số dư trọng yếu có thể chặn go-live của một quy trình.

## 8. Vai trò và trách nhiệm trong xử lý ngoại lệ

| Vai trò | Trách nhiệm |
|---|---|
| Người phát hiện | Ghi nhận dấu hiệu, nguồn, thời điểm và dữ liệu liên quan. |
| Migration/Data cleansing lead | Quản lý queue, phân loại, điều phối và bảo đảm quy trình được tuân thủ. |
| Data steward | Kiểm tra chất lượng, chuẩn hóa, phân tích nguyên nhân và đề xuất sửa. |
| Data owner | Chịu trách nhiệm về ý nghĩa nghiệp vụ, độ đúng và quyết định dữ liệu thuộc miền. |
| Process owner | Đánh giá ảnh hưởng tới quy trình và chấp nhận cách xử lý nghiệp vụ. |
| Data custodian/IT | Bảo vệ staging, quyền, log, backup, chạy script và xử lý kỹ thuật. |
| Finance/Accounting | Xác nhận số dư, tài khoản, tiền tệ, thuế và ảnh hưởng sổ sách. |
| Security/Legal/Compliance | Tham gia khi ngoại lệ liên quan dữ liệu nhạy cảm, định danh, quyền hoặc nghĩa vụ tuân thủ. |
| Approver/authority | Chấp thuận, từ chối, yêu cầu bổ sung hoặc cho phép hoãn trong phạm vi thẩm quyền. |
| Đối tác triển khai | Phân tích kỹ thuật, chuẩn bị phương án, thực hiện xử lý được giao và cung cấp bằng chứng. |

Data steward không mặc nhiên là người có quyền quyết định ý nghĩa nghiệp vụ. Người chạy script cũng không mặc nhiên được duyệt dữ liệu mà mình vừa sửa. Vai trò phải được phân tách theo governance và mức độ rủi ro.

## 9. Ai được quyền chấp thuận ngoại lệ?

Không có một người duyệt duy nhất cho mọi ngoại lệ. Cấp chấp thuận phải phù hợp với **miền dữ liệu, tác động, giá trị, pháp nhân và loại rủi ro**.

### 9.1. Nguyên tắc chọn approver

1. Người duyệt phải có thẩm quyền nghiệp vụ với loại dữ liệu/quyết định đó.
2. Người duyệt phải hiểu tác động của việc sửa, giữ nguyên, loại trừ hoặc hoãn.
3. Quyết định phải nằm trong phạm vi pháp nhân, giá trị và hạn mức được giao.
4. Người đề xuất hoặc người trực tiếp sửa không tự phê duyệt nếu chính sách yêu cầu phân tách.
5. Trường hợp liên miền cần đủ ý kiến của các owner liên quan; một owner không thể thay mặt miền khác quyết định.
6. Ngoại lệ vượt ngưỡng phải được chuyển lên cấp cao hơn, không chia nhỏ để né hạn mức.

### 9.2. Ma trận thẩm quyền tham khảo

| Loại ngoại lệ | Người đánh giá/đề xuất | Người chấp thuận thường cần có |
|---|---|---|
| Thiếu mô tả phụ, format không trọng yếu | Data steward | Data owner hoặc delegate được ủy quyền theo policy. |
| Mã tham chiếu chưa có crosswalk | Data steward, owner danh mục | Owner miền nghiệp vụ; tài chính/thuế tham gia nếu mã ảnh hưởng kế toán/thuế. |
| Nghi trùng supplier/customer | Data steward, procurement/sales | Master data owner; kiểm soát/tuân thủ nếu ảnh hưởng định danh hoặc thanh toán. |
| Thay đổi thông tin pháp lý/tài khoản ngân hàng | AP/procurement và bộ phận xác minh | Owner có thẩm quyền cùng kiểm soát tài chính/bảo mật theo policy. |
| Sai lệch tồn kho hoặc số dư | Kho/kế toán lập phân tích | Warehouse owner và Finance/Controller theo ngưỡng. |
| Loại trừ giao dịch mở | Process owner, migration lead | Chủ quy trình và chủ tài chính/đơn vị chịu nghĩa vụ. |
| Chấp nhận rủi ro dữ liệu nhạy cảm | Security/Legal phân tích | Cấp có thẩm quyền về bảo mật/pháp chế và data owner. |
| Thay đổi mapping ảnh hưởng nhiều pháp nhân | Data migration lead, architect | Các data owner liên quan và change authority/steering theo governance. |

Đây là mô hình gợi ý, không phải quy định pháp lý hoặc ma trận phê duyệt mặc định. Dự án phải thay bằng delegation of authority, policy tài chính, quy chế dữ liệu và hợp đồng thực tế.

### 9.3. Phân biệt owner, recommender và approver

- **Owner:** chịu trách nhiệm nghiệp vụ về dữ liệu và xác nhận giá trị đúng.
- **Recommender:** đề xuất cách xử lý dựa trên phân tích và bằng chứng.
- **Approver:** có thẩm quyền cho phép áp dụng quyết định hoặc chấp nhận rủi ro trong giới hạn.
- **Executor:** thực hiện thay đổi/nạp lại theo quyết định.
- **Verifier:** kiểm tra kết quả sau xử lý.

Một người có thể kiêm nhiều vai trò nếu governance cho phép, nhưng với dữ liệu trọng yếu nên tách người đề xuất, người duyệt và người xác minh để giảm xung đột.

## 10. Các phương án xử lý và quyết định chấp thuận

Approver không chỉ chọn “đồng ý/không đồng ý”. Cần chọn phương án có phạm vi, điều kiện và hậu quả rõ.

| Phương án | Khi phù hợp | Điều kiện kiểm soát |
|---|---|---|
| Correct at source | Dữ liệu nguồn sai và hệ thống nguồn vẫn là nơi có thẩm quyền. | Owner xác nhận; lưu bằng chứng; trích xuất lại hoặc delta load. |
| Manual correction in staging | Không thể sửa nguồn kịp thời nhưng có giá trị đúng đã xác minh. | Người sửa được giao; lưu before/after, nguồn chứng cứ, reviewer và mapping version. |
| Approved crosswalk/rule | Nhiều bản ghi có cùng quy tắc nghiệp vụ được xác nhận. | Tạo version mới, test, owner approval trước khi áp dụng hàng loạt. |
| Merge/resolve duplicate | Đã chứng minh hai bản ghi cùng một đối tượng. | Xác định golden record, quan hệ giao dịch, lịch sử và xử lý tham chiếu. |
| Load with approved exception | Rủi ro được hiểu và có kiểm soát bù hợp lệ. | Ghi rõ phạm vi, thời hạn, owner, giới hạn sử dụng và điều kiện đóng. |
| Exclude | Bản ghi ngoài phạm vi hoặc không cần hoạt động trên ERP mới. | Có lý do, nơi lưu thay thế, ảnh hưởng báo cáo và phê duyệt. |
| Defer/hold | Chưa đủ bằng chứng hoặc chuyển sang wave sau. | Giữ quarantine, có hạn xem xét, owner và cách vận hành tạm. |
| Reject | Đề xuất xử lý không an toàn hoặc không có căn cứ. | Ghi lý do và phương án tiếp theo; không xóa exception. |

**Approve with conditions** phải chỉ rõ điều kiện tiên quyết. Ví dụ, có thể cho phép nạp một hồ sơ supplier để tra cứu nhưng chặn chức năng tạo thanh toán cho đến khi xác minh tài khoản ngân hàng; chỉ dùng khi thiết kế ERP hỗ trợ tách quyền/trạng thái đó và Finance/Security đã chấp thuận.

Không dùng “load with exception” để vượt kiểm soát bắt buộc về định danh, thanh toán, số dư, thuế, quyền hoặc nghĩa vụ pháp lý.

## 11. Hồ sơ bằng chứng trước khi xin phê duyệt

Một yêu cầu chấp thuận tốt phải giúp người duyệt hiểu vấn đề mà không cần tự điều tra lại từ đầu.

### 11.1. Nội dung hồ sơ

- Exception ID, Batch/Run ID và mapping/rule version.
- Bản ghi nguồn, source key, snapshot và trường bị ảnh hưởng.
- Reason code, cách phát hiện và kết quả profiling/validation.
- Giá trị nguồn, giá trị đích dự kiến và lịch sử thay đổi liên quan.
- Nguyên nhân đã xác định hoặc các giả thuyết còn chưa xác minh.
- Ảnh hưởng nếu sửa, giữ nguyên, loại trừ hoặc hoãn.
- Các phương án đã xem xét và lý do khuyến nghị.
- Bằng chứng gốc: xác nhận nhà cung cấp, chứng từ, báo cáo kho, đối soát kế toán hoặc phê duyệt trước đó.
- Rủi ro còn lại, kiểm soát bù, người chịu trách nhiệm và thời hạn.
- Phạm vi quyết định: bản ghi, nhóm bản ghi, pháp nhân, wave, ngày hiệu lực.
- Người đề xuất, reviewer, approver và cấp thẩm quyền.

### 11.2. Không gửi dữ liệu quá mức cần thiết

Chỉ đính kèm trường và chứng từ cần để quyết định. Che thông tin cá nhân, tài khoản, token hoặc dữ liệu nhạy cảm không liên quan. Nếu người duyệt cần xác minh thông tin ngân hàng, sử dụng kênh và quyền truy cập được doanh nghiệp phê duyệt; không gửi dữ liệu tài khoản qua email hoặc file chia sẻ không kiểm soát.

### 11.3. Mẫu đề nghị xử lý ngoại lệ

~~~text
Exception ID:
Batch / Run ID:
Source system / key:
Target object / scope:
Mapping version / rule version:
Reason code / severity:
Source value and evidence:
Proposed target value:
Root cause / uncertainty:
Business and control impact:
Options considered:
Recommended action:
Residual risk / compensating control:
Owner / executor / verifier:
Requested approver and authority:
Decision scope / validity:
Required completion date:
Acceptance and reconciliation evidence:
~~~

## 12. Quy trình xử lý và escalation theo SLA

### 12.1. Các bước vận hành

1. **Detect:** công cụ hoặc người dùng phát hiện; tạo Exception ID.
2. **Quarantine:** chặn bản ghi khỏi luồng nạp/sử dụng không hợp lệ.
3. **Triage:** xác định reason code, severity, số lượng bị ảnh hưởng và phụ thuộc.
4. **Assign:** giao data steward/owner và đặt due date.
5. **Investigate:** thu thập nguồn, kiểm tra hệ thống chuẩn và xác định root cause.
6. **Propose:** lập phương án, tác động, bằng chứng và rủi ro còn lại.
7. **Approve:** chuyển đúng cấp thẩm quyền; ghi quyết định và điều kiện.
8. **Execute:** sửa nguồn, staging, mapping hoặc chọn loại trừ/hoãn theo quyết định.
9. **Reprocess:** chạy lại đúng phạm vi và version đã được duyệt.
10. **Verify/reconcile:** kiểm tra kết quả và xác nhận bởi người có trách nhiệm.
11. **Close:** lưu toàn bộ bằng chứng, cập nhật trạng thái và bài học.

### 12.2. SLA tham khảo

SLA phải được dự án thống nhất theo thời gian cutover và mức độ quan trọng. Ví dụ khung vận hành:

| Severity | Xác nhận tiếp nhận | Có owner/kế hoạch | Escalation nếu quá hạn |
|---|---:|---:|---|
| Critical | Trong 1 giờ làm việc | Trong 2 giờ làm việc | Project director/sponsor và chủ kiểm soát liên quan ngay. |
| High | Trong 4 giờ làm việc | Trong 1 ngày làm việc | Process owner/PM sau hạn đã cam kết. |
| Medium | Trong 1 ngày làm việc | Trong 2 ngày làm việc | Data governance lead khi quá hạn. |
| Low | Trong 2 ngày làm việc | Theo batch/kế hoạch tuần | Data steward lead khi tồn đọng tăng. |

Đây chỉ là ví dụ để thiết kế SLA; không phải cam kết mặc định. Cần quy định giờ làm việc, ngày nghỉ, múi giờ, thời điểm bắt đầu tính, pause clock khi chờ bằng chứng và escalation path.

### 12.3. Escalation và cutover gate

Ngoại lệ chưa được giải quyết có thể ảnh hưởng đến cutover. Migration lead cần báo cáo:

- Tổng số exception theo severity, miền dữ liệu, pháp nhân và trạng thái.
- Số exception quá SLA và owner chưa phản hồi.
- Số bản ghi/giao dịch phụ thuộc và giá trị tài chính liên quan.
- Ngoại lệ đang chờ phê duyệt, bị từ chối hoặc có rủi ro còn lại.
- Ảnh hưởng tới readiness, phương án chuyển wave hoặc loại trừ.

Cutover authority phải quyết định dựa trên tiêu chí chấp nhận đã duyệt. Không tự đóng exception để đạt tỷ lệ sạch dữ liệu hoặc giữ ngày go-live.

## 13. Kiểm soát thay đổi, audit và tái xử lý

### 13.1. Audit trail

Với mỗi exception, phải truy vết được:

- Ai phát hiện, phân loại, giao việc và đề xuất.
- Giá trị nguồn, giá trị đề xuất, giá trị được duyệt và giá trị cuối cùng.
- Mapping/rule version và script/build đã dùng.
- Ai duyệt, theo thẩm quyền nào, lúc nào và với điều kiện gì.
- Ai thực hiện thay đổi, ai xác minh và kết quả.
- Run ID, batch ID, target key, log và reconciliation report.

Không chỉ lưu trạng thái cuối cùng. Nếu không biết bản ghi đã thay đổi qua những bước nào, doanh nghiệp không thể giải thích hoặc tái lập kết quả migration.

### 13.2. Tái xử lý an toàn

Trước khi retry/reload:

1. Kiểm tra quyết định exception còn hiệu lực và đúng phạm vi.
2. Xác định bản ghi đã được nạp một phần hay chưa.
3. Kiểm tra idempotency key/source key và target key.
4. Chọn đúng mapping version, crosswalk, transformation package và target schema.
5. Chỉ chạy lại các bản ghi cần thiết, không nạp lại toàn batch nếu chưa đánh giá side effect.
6. Lưu run mới và liên kết với exception/run cũ.
7. Đối soát kết quả, bảo đảm không tạo bản ghi/giao dịch trùng.

### 13.3. Thay đổi quy tắc hàng loạt

Nếu nhiều exception cùng nguyên nhân, có thể đề xuất một mapping/rule mới. Nhưng phải:

- Xác định tập bản ghi bị ảnh hưởng và trường hợp ngoại lệ.
- Phân tích tác động tới dữ liệu đã nạp.
- Tạo version mới và review độc lập.
- Test với mẫu hợp lệ, biên và không hợp lệ.
- Xin owner/approver phê duyệt trước khi chạy hàng loạt.
- Giữ nguyên exception ID và lịch sử quyết định của từng bản ghi.

Không biến một quyết định cá biệt thành quy tắc chung nếu chưa chứng minh các bản ghi có cùng ý nghĩa và phạm vi.

## 14. Ví dụ thực hành: xử lý exception trong migration nhà cung cấp

**Bối cảnh giả định:** Doanh nghiệp chuyển 1.000 hồ sơ nhà cung cấp của pháp nhân AP-VN sang ERP mới. Sau profiling và mapping đã duyệt, hệ thống nạp thử thành công 920 bản ghi. 80 bản ghi còn lại bị quarantine và cần người có thẩm quyền quyết định.

### 14.1. Phân nhóm exception

| Nhóm | Số bản ghi | Vấn đề | Rủi ro/đề xuất ban đầu |
|---|---:|---|---|
| E-A | 30 | Thiếu mã số thuế hoặc bằng chứng định danh. | Không kích hoạt để giao dịch; yêu cầu Procurement/Compliance xác minh. |
| E-B | 20 | Nghi trùng supplier theo tên và địa chỉ, nhưng khóa định danh chưa đủ. | Không tự merge; steward thu thập hồ sơ, owner quyết định bản ghi chuẩn. |
| E-C | 15 | Mã điều khoản thanh toán cũ không có crosswalk. | AP owner xác nhận điều khoản; tạo crosswalk version mới nếu có quy tắc chung. |
| E-D | 10 | Tài khoản ngân hàng không khớp hồ sơ xác minh. | Chặn thanh toán; yêu cầu xác minh qua quy trình/kênh được duyệt. |
| E-E | 5 | Thiếu trường mô tả phụ không bắt buộc với phạm vi sử dụng đã xác định. | Có thể đề xuất nạp có điều kiện nếu owner xác nhận không ảnh hưởng kiểm soát. |
| **Tổng** | **80** |  |  |

Kiểm tra tổng:

\[
30+20+15+10+5=80
\]

Tổng số bản ghi trong phạm vi:

\[
1.000=920+80
\]

Tỷ lệ nạp thử thành công:

\[
\frac{920}{1.000}\times100\%=92\%
\]

Tỷ lệ 92% chỉ mô tả kết quả kỹ thuật của lần chạy thử. Nó không cho phép kết luận 8% còn lại có thể được chấp nhận; từng nhóm cần quyết định theo mức độ và bằng chứng.

### 14.2. Vai trò chấp thuận theo nhóm

| Nhóm | Người xử lý/đề xuất | Người chấp thuận cần có | Điều kiện |
|---|---|---|---|
| E-A | Procurement, data steward | Supplier data owner và Compliance theo policy | Có xác minh định danh; nếu chưa đủ, giữ hold/exclude theo quyết định. |
| E-B | Data steward, Procurement | Master data owner; kiểm soát tham gia nếu ảnh hưởng thanh toán | Chứng minh cùng một đối tượng trước khi merge; giữ liên kết ID cũ. |
| E-C | AP/data steward | AP owner; Finance nếu thay đổi nghĩa vụ thanh toán | Có chứng từ/điều khoản gốc, crosswalk mới được duyệt và test. |
| E-D | AP/procurement | Finance/control owner và bộ phận xác minh theo policy | Không kích hoạt thanh toán trước khi xác minh tài khoản. |
| E-E | Data steward | Supplier data owner hoặc delegate hợp lệ | Chỉ nạp nếu trường thực sự không bắt buộc và không ảnh hưởng quy trình/kiểm soát. |

### 14.3. Quyết định minh họa

- E-A: 18 hồ sơ được xác minh bổ sung; 12 hồ sơ chưa có bằng chứng tiếp tục hold hoặc loại khỏi phạm vi active theo quyết định.
- E-B: 14 cặp được xác nhận trùng và hợp nhất theo quy trình; 6 trường hợp chưa đủ căn cứ giữ riêng.
- E-C: 12 mã được AP owner xác nhận và đưa vào crosswalk version mới; 3 mã tiếp tục quarantine.
- E-D: 7 tài khoản được xác minh qua quy trình chính thức; 3 hồ sơ vẫn bị chặn thanh toán.
- E-E: 5 hồ sơ được owner chấp thuận nạp với điều kiện theo dõi bổ sung, không dùng trường thiếu để ra quyết định nhạy cảm.

Các con số trên là tình huống minh họa. Chúng mô tả các quyết định xử lý, không phải số liệu đã thực hiện trong dự án thật. Mỗi quyết định phải có Exception ID, người duyệt, bằng chứng và ngày hiệu lực.

### 14.4. Điều kiện đóng

- Bản ghi được sửa có giá trị cuối cùng và source/target cross-reference.
- Bản ghi merge giữ quan hệ giao dịch, audit và lịch sử của các ID cũ.
- Crosswalk mới có version, owner, approval và test evidence.
- Hồ sơ chưa xác minh vẫn ở trạng thái hold/excluded có lý do; không được tính là loaded active.
- Tài khoản ngân hàng chưa xác minh không được dùng để thanh toán.
- Báo cáo tổng hợp phân biệt loaded, approved exclusion, deferred/hold và unresolved exception.
- Data owner/AP/Compliance ký xác nhận theo miền trách nhiệm.

## 15. Chỉ số theo dõi và báo cáo exception

Không chỉ báo cáo số lượng exception tổng. Cần đo cả tuổi tồn đọng, rủi ro, chất lượng xử lý và kết quả sau nạp.

| Chỉ số | Cách tính/ý nghĩa | Cách sử dụng |
|---|---|---|
| Exception count | Số exception đang mở theo ID. | Theo dõi khối lượng. |
| Affected record count | Số bản ghi nguồn bị ảnh hưởng; một exception có thể gồm nhiều bản ghi. | Đo phạm vi dữ liệu. |
| Exception rate | Bản ghi exception / tổng bản ghi trong phạm vi. | So sánh giữa batch/wave, cần cùng định nghĩa mẫu số. |
| Aging | Thời gian từ Detected đến hiện tại hoặc Closed. | Tìm ngoại lệ tồn lâu. |
| SLA breach | Số exception quá hạn theo severity. | Kích hoạt escalation. |
| Approval turnaround | Thời gian từ Pending Approval đến quyết định. | Nhận diện nút thắt phê duyệt. |
| Reopen rate | Tỷ lệ exception mở lại sau khi tưởng đã xử lý. | Đánh giá chất lượng khắc phục. |
| Recurrence | Số lỗi lặp lại theo reason code/source. | Xử lý nguyên nhân gốc hoặc cải tiến quy tắc. |
| Unresolved critical | Số ngoại lệ Critical chưa đóng. | Đầu vào cutover gate. |
| Reconciliation pass | Tỷ lệ nhóm/đối tượng đạt đối soát sau xử lý. | Xác nhận kết quả cuối. |

Dashboard nên lọc theo pháp nhân, miền dữ liệu, wave, source system, owner, approver, severity và trạng thái. Báo cáo cutover cần nêu rõ ngoại lệ nào được chấp thuận, ngoại lệ nào bị loại trừ, ngoại lệ nào còn hold và ai chịu trách nhiệm sau go-live.

## 16. Sai lầm thường gặp và checklist nghiệm thu

### 16.1. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Tự điền giá trị gần đúng để giảm reject. | Dữ liệu sai được đưa vào hệ thống chính thức. | Chỉ auto-correct theo rule approved; còn lại quarantine. |
| Người chạy migration tự duyệt ngoại lệ mình sửa. | Thiếu phân tách nhiệm vụ và kiểm soát. | Tách proposer, approver, executor và verifier theo rủi ro. |
| Một manager duyệt mọi loại exception. | Quyết định vượt thẩm quyền miền/giá trị. | Dùng ma trận thẩm quyền theo data domain và impact. |
| Chỉ ghi chú “đã xử lý”. | Không có căn cứ, không tái dựng được. | Có exception ID, before/after, decision, evidence và audit. |
| Gộp bản ghi chỉ dựa trên tên giống nhau. | Hợp nhất nhầm hai đối tượng pháp lý khác nhau. | Xác minh khóa định danh và owner approval. |
| Cho phép thanh toán khi tài khoản chưa xác minh. | Rủi ro thất thoát và sai đối tượng nhận tiền. | Giữ block chức năng thanh toán tới khi đủ bằng chứng. |
| Đóng exception trước khi đối soát. | Sai lệch vẫn tồn tại trong ERP. | Chỉ đóng sau reprocess, validation và reconciliation. |
| Dùng tỷ lệ sạch dữ liệu làm tiêu chí duy nhất. | Ngoại lệ trọng yếu bị che bởi tỷ lệ tổng thể. | Có ngưỡng riêng theo miền và severity. |
| Retry cả batch sau một lỗi đơn lẻ. | Trùng bản ghi hoặc lặp side effect. | Retry theo record/key và idempotency. |

### 16.2. Checklist quản lý ngoại lệ

**Phát hiện và cô lập**

- [ ] Exception có ID, source key, target scope, run ID và mapping/rule version.
- [ ] Reason code, severity và affected record count được xác định.
- [ ] Bản ghi bị quarantine và không đi vào luồng sử dụng khi chưa đủ điều kiện.
- [ ] Giá trị nguồn được giữ nguyên; giá trị đề xuất/được duyệt/cuối cùng tách biệt.

**Owner và phê duyệt**

- [ ] Có data owner, assignee, executor, verifier và approver phù hợp.
- [ ] Người duyệt có thẩm quyền đúng miền, pháp nhân, giá trị và loại quyết định.
- [ ] Xung đột lợi ích/SoD được xem xét.
- [ ] Hồ sơ có bằng chứng, phương án, tác động và rủi ro còn lại.
- [ ] Quyết định ghi rõ phạm vi, điều kiện, thời hạn và người chịu trách nhiệm.

**Thực hiện và xác minh**

- [ ] Sửa nguồn/staging/mapping đúng theo quyết định đã duyệt.
- [ ] Mapping/rule version mới được review và test nếu có thay đổi.
- [ ] Retry/reload có kiểm soát, chống trùng và liên kết run cũ.
- [ ] Reconciliation đạt theo tiêu chí của data owner/tài chính/kho.
- [ ] Exclusion/hold có lý do, nơi lưu thay thế và ngày xem xét lại.
- [ ] Audit, evidence, SLA và báo cáo trạng thái được cập nhật.

**Kết quả cần đạt:** ngoại lệ dữ liệu không thể sửa tự động phải được cô lập, phân loại, giao đúng owner và trình đúng người có thẩm quyền. Mỗi quyết định cần có bằng chứng, phạm vi, điều kiện và rủi ro còn lại; mỗi lần sửa/nạp lại phải dùng đúng phiên bản mapping và được đối soát. Chỉ khi kết quả đã được xác minh và trách nhiệm được ghi nhận, ngoại lệ mới được đóng.
