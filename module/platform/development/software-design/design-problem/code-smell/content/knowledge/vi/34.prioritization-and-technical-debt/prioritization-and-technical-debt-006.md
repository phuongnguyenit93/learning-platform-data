# Lập kế hoạch cải thiện theo từng bước có thể kiểm chứng

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chuyển một code smell hoặc khoản nợ kỹ thuật thành **vấn đề có tác động cụ thể**, thay vì chỉ ghi tên smell vào backlog.
- Phân biệt tín hiệu, rủi ro đã xác minh, chi phí duy trì và giả thuyết cần điều tra thêm.
- Ước lượng mức ưu tiên dựa trên tác động nghiệp vụ, khả năng xảy ra, phạm vi ảnh hưởng, tần suất thay đổi và độ tin cậy của bằng chứng.
- Cân nhắc chi phí trì hoãn, chi phí sửa, phụ thuộc kỹ thuật và thời điểm phù hợp để cải thiện.
- Chọn giữa refactor ngay, giảm thiểu rủi ro, theo dõi, chấp nhận có thời hạn hoặc loại bỏ code không còn cần thiết.
- Chia một cải thiện lớn thành các bước nhỏ có mục tiêu, phạm vi, kiểm chứng và điều kiện dừng rõ ràng.
- Lập kế hoạch an toàn với characterization test, contract test, feature flag, migration và rollback khi phù hợp.
- Đo kết quả trước/sau bằng hành vi, lỗi, change fan-out, thời gian feedback và chi phí thay đổi.
- Viết một debt item đủ thông tin để người khác hiểu vì sao cần làm, ai chịu trách nhiệm và khi nào phải xem lại.
- Điều chỉnh kế hoạch khi bằng chứng mới xuất hiện, thay vì cố hoàn thành một kế hoạch không còn phù hợp.

## 1. Từ code smell đến một quyết định cải thiện

Một code smell là tín hiệu cho thấy cấu trúc có thể gây khó khăn khi hiểu, kiểm thử hoặc thay đổi. Một khoản nợ kỹ thuật mô tả chi phí và rủi ro phát sinh do một lựa chọn thiết kế, triển khai hoặc quy trình hiện tại.

Hai khái niệm liên quan nhưng không đồng nhất:

- Có smell chưa chắc đã tạo khoản nợ đáng ưu tiên xử lý ngay.
- Có nợ kỹ thuật không nhất thiết biểu hiện thành một smell rõ ràng trong một class.
- Một đoạn code xấu nhưng ít thay đổi, ít ảnh hưởng và có test tốt có thể chưa cần refactor.
- Một boundary có cấu trúc khá gọn nhưng thiếu contract test hoặc migration an toàn vẫn có thể tạo rủi ro lớn.

**Lập kế hoạch cải thiện không bắt đầu bằng việc xếp hạng tên smell.** Hãy bắt đầu bằng câu hỏi: nếu giữ nguyên hiện trạng, điều gì có thể xảy ra, với ai, trong tình huống nào và bằng chứng nào cho thấy điều đó đáng quan tâm?

Ví dụ, thay vì ghi:

> Refactor Large Class ở OrderService.

Hãy ghi:

> Mỗi lần thay đổi quy tắc giảm giá, nhóm phải sửa cả checkout và invoice. Hai nơi đã từng cho ra tổng tiền khác nhau vì một nhánh miễn giảm không được cập nhật. Trong các thay đổi gần đây, test checkout phải dựng invoice persistence. Cần xác minh owner của discount policy và giảm nguy cơ hai luồng áp dụng quy tắc khác nhau.

Mô tả thứ hai có thể được kiểm tra, ước lượng và chia thành công việc. Nó cũng cho phép nhóm bác bỏ giả thuyết nếu checkout và invoice thực sự có chính sách khác nhau.

## 2. Phân biệt tín hiệu, vấn đề, rủi ro và khoản nợ

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Tín hiệu** | Ta quan sát thấy gì? | Một class có nhiều method và fan-out cao |
| **Smell giả định** | Cấu trúc nào có thể đang gây rủi ro? | Large Class hoặc trách nhiệm bị trộn |
| **Vấn đề đã xác minh** | Có bằng chứng nào về khó khăn thực tế? | Test định giá phải khởi động email adapter và database |
| **Rủi ro** | Điều gì có thể xảy ra nếu không xử lý? | Thay đổi giá có thể vô tình ảnh hưởng gửi hóa đơn |
| **Nợ kỹ thuật** | Chi phí nào đang được trả hoặc sẽ phải trả? | Mỗi thay đổi chính sách phải cập nhật nhiều nơi và đối soát thủ công |
| **Hành động** | Bước nhỏ nào giảm rủi ro? | Trích policy thuần và bảo vệ contract trước khi chuyển caller |

Một metric vượt ngưỡng có thể chỉ là tín hiệu. Một bug đã xảy ra là bằng chứng về hậu quả, nhưng cần xác định nguyên nhân trước khi chọn giải pháp. Không ghi một giả thuyết chưa kiểm chứng thành “nợ đã xác nhận”.

### 2.1. Ghi mức độ chắc chắn

Có thể dùng ba mức đơn giản:

- **Cao:** có reproduction, test hoặc incident và code path xác nhận nguyên nhân.
- **Vừa:** nhiều tín hiệu cùng hướng nhưng chưa tái hiện được hậu quả.
- **Thấp:** mới có cảnh báo metric hoặc nhận xét trong review.

Mức chắc chắn giúp quyết định bước tiếp theo. Một rủi ro hậu quả rất lớn nhưng bằng chứng thấp có thể cần một nhiệm vụ điều tra ngắn trước khi refactor. Một vấn đề hậu quả vừa phải nhưng đã tái hiện nhiều lần có thể đủ rõ để lên kế hoạch sửa.

## 3. Nợ kỹ thuật: chi phí hiện tại và chi phí tích lũy

Có thể hình dung nợ kỹ thuật như một khoản vay:

- **Principal (phần gốc):** công sức cần bỏ ra để sửa cấu trúc hoặc nâng cấp nền tảng.
- **Interest (lãi):** chi phí lặp lại do phải làm việc quanh giới hạn hiện tại: thêm test setup, sửa nhiều nơi, xử lý bug, review lâu hoặc trì hoãn feature.

Ẩn dụ này hữu ích khi thảo luận nhưng không nên biến thành một con số tiền giả chính xác. Một số khoản nợ có principal lớn nhưng lãi thấp vì khu vực hiếm khi thay đổi. Một khoản nợ nhỏ có thể có lãi cao nếu nó nằm trên luồng thanh toán được sửa mỗi tuần.

### 3.1. Các dạng nợ thường gặp

| Dạng nợ | Ví dụ | Chi phí có thể phát sinh |
| --- | --- | --- |
| Thiết kế và trách nhiệm | Long Method, Large Class, Feature Envy | Khó hiểu, khó test, sửa nhầm behavior |
| Trùng lặp quy tắc | Duplicate Code, Repeated Conditionals | Các nơi lệch nhau sau thay đổi |
| Kiến trúc và dependency | Cycle, Inappropriate Intimacy, Shotgun Surgery | Thay đổi lan rộng, khó phát hành độc lập |
| Kiểm thử | Thiếu characterization/contract test, test flaky | Feedback chậm, regression khó phát hiện |
| Dữ liệu và migration | Schema không có lộ trình tương thích | Khó rollback, dữ liệu lịch sử sai |
| Dependency và nền tảng | Thư viện lỗi thời, runtime không còn hỗ trợ | Lỗ hổng, chi phí nâng cấp tăng |
| Vận hành | Thiếu observability, retry không an toàn | Sự cố khó chẩn đoán và phục hồi |
| Quy trình và tri thức | Không rõ owner, tài liệu lỗi thời | Quyết định chậm, phụ thuộc cá nhân |

Không phải mọi việc chưa làm đều là nợ kỹ thuật. Một tính năng chưa được xây dựng là backlog sản phẩm. Nó trở thành nợ khi lựa chọn hiện tại tạo chi phí/rủi ro bảo trì trong tương lai hoặc khi thiếu một điều kiện kỹ thuật cần thiết khiến thay đổi sau này khó và nguy hiểm hơn.

### 3.2. Nợ có chủ đích và nợ vô tình

**Nợ có chủ đích** có thể được chấp nhận để đáp ứng thời hạn hoặc học hỏi, nếu nhóm hiểu trade-off, giới hạn phạm vi và có ngày/điều kiện xem lại.

**Nợ vô tình** xuất hiện khi nhóm không nhận ra hậu quả, thiếu hiểu biết về domain hoặc để các workaround tích lũy mà không ghi nhận.

Cả hai loại đều cần được quản lý. Nợ có chủ đích không có nghĩa là được bỏ quên; nợ vô tình không có nghĩa phải viết lại toàn bộ hệ thống ngay lập tức.

## 4. Xác định phạm vi ưu tiên

Trước khi chấm điểm, mô tả khoản nợ ở phạm vi đủ nhỏ để có thể ra quyết định.

Một item tốt thường xác định:

- Luồng nghiệp vụ hoặc module chịu ảnh hưởng.
- Smell/rủi ro đang được nghi ngờ.
- Hành vi hoặc thay đổi cụ thể làm lộ vấn đề.
- Người dùng, hệ thống hoặc nhóm chịu hậu quả.
- Bằng chứng đã thu thập.
- Điều chưa biết cần xác minh.
- Hành động có thể làm giảm rủi ro.
- Cách xác nhận kết quả.

Tránh item quá rộng như “clean up legacy”, “fix architecture” hoặc “refactor all services”. Chúng không chỉ rõ điểm bắt đầu và thường không có điều kiện hoàn tất.

### 4.1. Một item nên có một kết quả chính

Ví dụ, nếu checkout và invoice cùng tính giảm giá:

- Item A: xác minh hai luồng có cùng discount policy hay không.
- Item B: bảo vệ behavior hiện tại bằng test.
- Item C: trích policy có owner và chuyển checkout.
- Item D: chuyển invoice và xóa implementation cũ khi không còn caller.

Đây có thể là một epic có nhiều item. Tách ra giúp nhóm đo tiến độ và dừng sau từng bước nếu phát hiện hai luồng thực sự có semantics khác nhau.

## 5. Đánh giá mức độ ưu tiên bằng nhiều chiều

Không có một công thức ưu tiên phù hợp cho mọi tổ chức. Một cách thực dụng là xem xét các chiều sau.

### 5.1. Tác động nghiệp vụ

Nếu lỗi xảy ra, điều gì bị ảnh hưởng?

- Tiền, dữ liệu, quyền truy cập hoặc tính toàn vẹn.
- Trải nghiệm người dùng.
- SLA, vận hành hoặc khả năng phục hồi.
- Tuân thủ, audit hoặc báo cáo.
- Khả năng giao hàng feature quan trọng.

### 5.2. Khả năng xảy ra

- Vấn đề đã từng xảy ra chưa?
- Code path có thường xuyên được gọi không?
- Module có thường xuyên thay đổi không?
- Có nhiều điều kiện cạnh tranh hoặc trạng thái biên không?
- Test hiện tại có khả năng phát hiện lỗi không?

### 5.3. Phạm vi ảnh hưởng

- Một method, một class hay nhiều module?
- Có bao nhiêu consumer/caller?
- Có dữ liệu lịch sử hoặc API public liên quan không?
- Lỗi có lan qua event, job hoặc hệ thống ngoài không?

### 5.4. Tần suất thay đổi và chi phí lãi

- Module thay đổi bao nhiêu lần trong khoảng thời gian phù hợp?
- Mỗi thay đổi có phải sửa nhiều nơi không?
- Test setup/review/debug có tốn công lặp lại không?
- Bug tương tự có quay lại không?
- Nợ đang cản một roadmap cụ thể hay chỉ là khả năng giả định?

### 5.5. Chi phí và độ khó sửa

- Có cần migration dữ liệu không?
- Có cần thay API hoặc event schema không?
- Có thể triển khai tương thích từng bước không?
- Có test đủ mạnh để bảo vệ behavior không?
- Có phụ thuộc team hoặc release khác không?
- Việc sửa có tạo downtime hoặc rủi ro rollback không?

### 5.6. Thời điểm và chi phí trì hoãn

Một khoản nợ có thể chưa cần xử lý nếu không có thay đổi liên quan sắp tới. Nhưng nếu roadmap sắp chạm đúng vùng code đó, sửa trước hoặc trong feature có thể rẻ hơn.

Cần hỏi:

- Có feature nào sắp thay đổi vùng này không?
- Có deadline pháp lý hoặc bảo mật không?
- Có release/migration nào tạo cửa sổ an toàn không?
- Nếu trì hoãn một quý, chi phí lặp lại là gì?
- Nếu sửa ngay, công việc sản phẩm nào bị đẩy lùi?

## 6. Ma trận ưu tiên và cách dùng điểm số

Có thể chấm từng chiều theo thang 1–5 để hỗ trợ thảo luận. Đây là thang quy ước của nhóm, không phải phép đo khoa học.

| Điểm | Tác động nếu lỗi | Khả năng xảy ra | Phạm vi |
| ---: | --- | --- | --- |
| 1 | Nhỏ, có workaround dễ | Hiếm, chưa có tín hiệu | Một điểm nội bộ |
| 2 | Gây bất tiện hoặc rework nhỏ | Thỉnh thoảng | Một class/feature |
| 3 | Ảnh hưởng một luồng quan trọng | Có tín hiệu lặp lại | Nhiều class trong một module |
| 4 | Ảnh hưởng nhiều luồng hoặc dữ liệu quan trọng | Đã tái hiện hoặc xảy ra nhiều lần | Nhiều module/consumer |
| 5 | Có thể gây mất tiền, sai dữ liệu, vi phạm quyền hoặc dừng dịch vụ | Đang xảy ra hoặc rất dễ tái diễn | Toàn hệ thống/khách hàng diện rộng |

Thêm hai trường riêng:

- **Confidence:** thấp, vừa, cao.
- **Cost to fix:** thấp, vừa, cao; ghi rõ giả định.

Không nên nhân các điểm rồi sắp xếp backlog như thể kết quả 64 chắc chắn nguy hiểm gấp đôi 32. Điểm số giúp so sánh tương đối, còn quyết định cần đọc bằng chứng và ràng buộc.

### 6.1. Ma trận rủi ro đơn giản

| Tác động / Khả năng | Thấp | Vừa | Cao |
| --- | --- | --- | --- |
| Thấp | Theo dõi | Lên kế hoạch khi có cơ hội | Sửa nhỏ nếu chi phí thấp |
| Vừa | Theo dõi có thời hạn | Đưa vào kế hoạch gần | Ưu tiên xử lý |
| Cao | Điều tra sớm, giảm thiểu | Ưu tiên cao | Xử lý ngay hoặc có biện pháp containment |

Phạm vi ảnh hưởng và confidence có thể làm thay đổi quyết định. Một rủi ro tác động cao nhưng chưa rõ khả năng xảy ra cần bước điều tra hoặc containment. Một rủi ro vừa nhưng đã có feature sắp sửa vùng code có thể được gộp vào feature đó.

### 6.2. Phân biệt ưu tiên với độ khẩn cấp

- **Ưu tiên** phản ánh giá trị tương đối so với công việc khác.
- **Khẩn cấp** phản ánh cửa sổ thời gian hoặc hậu quả nếu chờ.
- **Effort** phản ánh nguồn lực cần thiết.
- **Confidence** phản ánh mức tin cậy của đánh giá.

Một việc có effort nhỏ không tự động quan trọng. Một việc có tác động cao không tự động phải viết lại toàn bộ; containment có thể giảm rủi ro nhanh hơn.

## 7. So sánh các khoản nợ trong một backlog mẫu

Giả sử nhóm có ba ứng viên:

| Item | Bằng chứng | Tác động | Khả năng | Chi phí sửa | Confidence |
| --- | --- | ---: | ---: | --- | --- |
| A — Quy tắc giảm giá bị sao chép | Hai lần checkout và invoice cho ra tổng khác nhau; code có hai bản policy | 4 | 4 | Vừa | Cao |
| B — Parser có complexity cao | Nhiều nhánh nhưng có test theo grammar, ít bug và ít thay đổi | 2 | 1 | Cao | Vừa |
| C — Test thanh toán flaky | Fail khi chạy song song; dùng chung dữ liệu và sandbox bên ngoài | 4 | 3 | Vừa | Vừa |

Cách đọc:

- A có lỗi thực tế và khả năng tái diễn; cần bảo vệ behavior và xác định owner policy.
- B có số đo nổi bật nhưng chưa có bằng chứng về chi phí bảo trì đáng kể; có thể giữ và theo dõi.
- C có ảnh hưởng lớn nhưng nguyên nhân gồm cả test isolation và external sandbox; cần reproduction để chia thành các hành động nhỏ.

Không nhất thiết xử lý A rồi C theo một thứ tự cứng. Nếu test payment đang chặn release, containment cho C có thể cần trước, trong khi A được lên kế hoạch refactor. Lịch phát hành và dependency cũng tham gia vào quyết định.

## 8. Chọn phản hồi: refactor, containment, monitor, accept hoặc retire

Không phải mọi khoản nợ đều cần một dự án refactor.

| Lựa chọn | Khi phù hợp | Ví dụ |
| --- | --- | --- |
| **Refactor** | Có vấn đề cấu trúc đã xác minh và lợi ích giảm rủi ro rõ | Trích discount policy bị sao chép |
| **Containment** | Rủi ro cần giảm nhanh nhưng refactor đầy đủ chưa an toàn | Thêm validation/guard và alert ở boundary |
| **Monitor** | Có tín hiệu nhưng thiếu bằng chứng hoặc chi phí hiện tại thấp | Theo dõi churn và defect ở parser |
| **Accept temporarily** | Trade-off có chủ đích, thời hạn và owner rõ | Giữ adapter tạm thời cho một migration |
| **Retire** | Code/feature không còn được dùng và có thể loại bỏ an toàn | Xóa endpoint legacy sau khi xác minh không còn consumer |
| **Replace** | Nền tảng hiện tại không còn đáp ứng và chi phí duy trì vượt chi phí thay thế | Thay thư viện không còn được hỗ trợ |
| **Investigate** | Rủi ro tiềm tàng cao nhưng nguyên nhân chưa rõ | Reproduce race condition trước khi chọn giải pháp |

### 8.1. Khi nào nên refactor ngay?

- Có lỗi lặp lại hoặc dữ liệu sai đã được xác nhận.
- Một thay đổi sắp tới buộc phải sửa vùng code.
- Chi phí lãi đang tăng rõ.
- Có test hoặc cách tạo safety net trước khi thay đổi.
- Phạm vi sửa có thể giới hạn và rollback được.

### 8.2. Khi nào nên điều tra trước?

- Chỉ có metric hoặc nhận xét chung.
- Các bản sao có thể thuộc bounded context khác nhau.
- Chưa biết caller hoặc consumer của API.
- Chưa hiểu transaction, dữ liệu lịch sử hoặc side effect.
- Chi phí sửa có thể rất lớn nếu giả thuyết sai.

### 8.3. Khi nào nên giữ nguyên?

- Chưa có bằng chứng về hậu quả hoặc chi phí lặp lại.
- Code ổn định, có test phù hợp và không nằm trong roadmap thay đổi.
- Refactor tạo rủi ro lớn hơn lợi ích hiện tại.
- Có thể ghi nhận trigger để xem lại sau.

Giữ nguyên cần có lý do và điều kiện xem lại, không phải bỏ qua vô thời hạn.

## 9. Ví dụ xuyên suốt: ưu tiên sửa quy tắc giảm giá bị phân tán

Một hệ thống bán hàng có ba module:

- **checkout:** tính giá hiển thị trước khi đặt hàng.
- **invoice:** chốt tổng tiền và lưu hóa đơn.
- **reporting:** tổng hợp doanh thu và chiết khấu.

Giả sử discount rule đang được viết riêng ở checkout và invoice. Reporting đọc dữ liệu đã chốt nhưng có một báo cáo cũ tự tính lại chiết khấu từ order base.

Trong ba tháng gần đây, nhóm ghi nhận:

- Hai lỗi do checkout và invoice xử lý coupon hết hạn khác nhau.
- Mỗi lần thay điều kiện coupon phải sửa hai module và test ở cả hai nơi.
- Một report lịch sử có thể thay đổi khi logic hiện tại được cập nhật.
- Chưa có test xác nhận snapshot discount đã chốt.
- Một feature loyalty mới dự kiến cần dùng cùng chính sách giảm giá trong tháng tới.

Đây là một ứng viên ưu tiên vì có lỗi đã xảy ra, change fan-out lặp lại và một feature sắp chạm vào cùng vùng. Tuy nhiên, cần xác minh checkout và invoice có thật sự cùng semantics, nhất là thời điểm áp dụng coupon và snapshot giá.

### 9.1. Viết problem statement

**Hiện trạng:** checkout và invoice có hai implementation gần giống cho coupon eligibility và discount calculation. Reporting có đường tính lại cho một loại báo cáo cũ.

**Tác động:** hai luồng có thể đưa ra tổng khác nhau; thay đổi rule buộc cập nhật nhiều nơi; số liệu lịch sử có thể bị tính lại.

**Bằng chứng:** hai incident đã ghi nhận, hai nhóm code có cùng predicate, commit gần đây thường cùng sửa checkout và invoice.

**Điều chưa biết:** thời điểm khóa coupon, thứ tự áp dụng promotion, quy tắc rounding và cách report lịch sử lấy dữ liệu.

**Mục tiêu:** một owner rõ cho policy áp dụng vào giao dịch mới; invoice lưu snapshot kết quả; report lịch sử đọc dữ liệu đã chốt.

### 9.2. Đặt tiêu chí thành công trước khi sửa

- Cùng input và cùng policy version phải cho cùng kết quả ở checkout và invoice creation.
- Quy tắc coupon hết hạn có test boundary.
- Invoice lưu số tiền discount và policy/version cần thiết để giải thích kết quả.
- Report lịch sử không tính lại bằng policy hiện tại.
- Consumer chỉ phụ thuộc public contract phù hợp.
- Không có dependency cycle mới.
- Các luồng thanh toán/commit invoice vẫn giữ transaction và idempotency behavior.
- Một thay đổi policy mới có một owner và một bộ test rule chính.

Tiêu chí này định nghĩa kết quả cần đạt. Chúng không yêu cầu mọi thay đổi chỉ chạm một file.

## 10. Lập kế hoạch theo lát cắt nhỏ có thể kiểm chứng

### Bước 1 — Khoanh phạm vi và owner

- Liệt kê các implementation của coupon rule.
- Đọc caller, test, cấu hình và dữ liệu đầu vào.
- Xác định module có quyền sở hữu discount policy.
- Phân biệt checkout quote, invoice snapshot và report lịch sử.
- Ghi các semantics chưa thống nhất.

**Kiểm chứng:** sơ đồ caller và bảng so sánh rule được review; không còn điểm chưa rõ bị giấu trong giả định.

### Bước 2 — Tạo safety net cho hành vi hiện tại

- Viết characterization test cho các trường hợp coupon hợp lệ, hết hạn, không đủ điều kiện và giới hạn discount.
- Ghi test cho thứ tự promotion và rounding.
- Lưu fixture đại diện cho invoice đã chốt.
- Ghi nhận khác biệt hiện tại giữa checkout và invoice thay vì ép expected thành một giá trị chung.

**Kiểm chứng:** test tái hiện được hành vi cũ; các khác biệt đã biết được ghi rõ và có owner quyết định semantics.

### Bước 3 — Chốt hợp đồng policy

Thiết kế input/output có ý nghĩa:

- Customer eligibility hoặc segment cần thiết.
- Coupon và thời điểm đánh giá.
- Currency/amount với đơn vị rõ.
- Policy version hoặc snapshot cấu hình.
- Discount breakdown và tổng đã tính.

Không đưa HTTP request, repository hoặc PDF renderer vào policy nếu rule không cần các chi tiết đó.

**Kiểm chứng:** consumer có thể gọi contract bằng dữ liệu rõ; policy không phụ thuộc ngược vào checkout, invoice hoặc reporting.

### Bước 4 — Trích policy nhưng giữ nguyên behavior

- Tạo implementation policy tại owner đã chọn.
- Giữ nguyên semantics cũ trong bước cấu trúc đầu tiên.
- Chạy parity test giữa implementation cũ và mới trên fixture đại diện.
- Không đồng thời đổi thứ tự promotion hoặc rounding.
- Nếu phát hiện hai module thực sự khác nhau, dừng việc hợp nhất và làm rõ bounded context.

**Kiểm chứng:** cùng input cho kết quả tương đương theo rule đã thống nhất; mọi khác biệt còn lại được giải thích.

### Bước 5 — Chuyển một consumer

- Chuyển checkout hoặc invoice creation trước, tùy phạm vi có safety net tốt hơn.
- Dùng contract mới.
- Ghi log/metric có kiểm soát để so sánh kết quả nếu hệ thống cho phép.
- Giữ đường rollback trong thời gian quan sát.
- Tránh ghi dữ liệu hai lần hoặc gọi payment hai lần khi chạy song song hai implementation.

**Kiểm chứng:** consumer mới pass test, kết quả so sánh nằm trong expected behavior và không tạo side effect trùng.

### Bước 6 — Chuyển consumer còn lại và snapshot

- Chuyển consumer thứ hai sau khi bước đầu ổn định.
- Khi invoice được chốt, lưu discount amount/breakdown và policy version cần thiết.
- Xác định quy tắc report lịch sử đọc snapshot.
- Không dùng policy hiện tại để viết lại giao dịch đã chốt.

**Kiểm chứng:** đọc lại invoice vẫn có kết quả cũ; report lịch sử không thay đổi khi policy hiện tại được cập nhật.

### Bước 7 — Loại bỏ implementation cũ

- Tìm caller, dependency injection registration, reflection và scheduled job.
- Xác nhận không còn consumer của calculator cũ.
- Xóa code cũ và test trùng đã được thay thế.
- Giữ contract test và test lịch sử cần thiết.

**Kiểm chứng:** build/test pass; dependency graph không còn đường gọi implementation cũ; không có duplicate rule còn hoạt động.

### Bước 8 — Đo lại và đóng item

So sánh:

- Số nơi sở hữu discount rule.
- Số module phải sửa cho một thay đổi cùng policy.
- Bug do kết quả lệch giữa checkout và invoice.
- Thời gian test/feedback và độ ổn định.
- Dependency direction và contract coverage.
- Chi phí vận hành/điều phối mới nếu có.

**Kiểm chứng:** tiêu chí thành công ở bước đầu đạt hoặc có ngoại lệ được giải thích; ghi kết quả và phần rủi ro còn lại.

## 11. Bảo vệ từng bước bằng test và cơ chế triển khai

Một kế hoạch tốt cần nói rõ làm sao biết mỗi bước an toàn.

### 11.1. Characterization test

Dùng khi chưa hiểu đầy đủ behavior hiện tại. Test ghi nhận kết quả đang tồn tại để refactor không vô tình đổi semantics.

Không biến bug đã biết thành behavior cần giữ mãi. Nếu kết quả hiện tại sai, tách hai việc:

1. Refactor cấu trúc nhưng giữ behavior trong một bước có kiểm soát.
2. Sửa behavior theo yêu cầu nghiệp vụ và cập nhật test có chủ đích.

Nếu bug cần sửa ngay, có thể thực hiện behavior change trước, nhưng phải ghi rõ đây không còn là refactoring thuần.

### 11.2. Contract và integration test

Dùng contract test khi nhiều consumer dựa vào một public API/event. Dùng integration test để bảo vệ database, transaction, serialization hoặc message broker.

Không thay integration test bằng fake nếu mục tiêu là xác minh SQL hoặc transaction thực.

### 11.3. Feature flag và rollout

Feature flag có thể hữu ích khi thay đổi đường tính toán hoặc adapter có thể triển khai theo nhóm người dùng. Nhưng flag cũng tạo trạng thái và đường code cần quản lý.

Trước khi dùng, xác định:

- Flag điều khiển hành vi nào?
- Ai có quyền bật/tắt?
- Điều kiện bật theo tenant, phần trăm hay môi trường?
- Metric nào quan sát khi bật?
- Điều kiện rollback là gì?
- Khi nào xóa flag và code cũ?

Không dùng flag nếu thay đổi nội bộ nhỏ, có thể triển khai tương thích trong một release và không cần rollout theo nhóm.

### 11.4. Shadow comparison

Trong một số hệ thống, có thể chạy policy mới ở chế độ chỉ quan sát để so sánh với policy hiện tại, nhưng chỉ khi việc chạy thêm không tạo side effect.

- Không charge payment hai lần.
- Không ghi invoice hoặc phát event từ đường shadow.
- So sánh kết quả đã chuẩn hóa.
- Ghi lại loại chênh lệch và mức ảnh hưởng.
- Bảo vệ dữ liệu nhạy cảm trong log.

Shadow mode không thay thế test; nó bổ sung bằng chứng từ dữ liệu thực tế.

### 11.5. Rollback và forward fix

Không phải mọi migration đều rollback đơn giản. Nếu đã ghi dữ liệu mới hoặc phát event, rollback code có thể không đảo ngược side effect.

Kế hoạch cần phân biệt:

- Rollback binary/config.
- Roll forward bằng migration sửa dữ liệu.
- Reconciliation đối soát.
- Compensating action cho side effect không thể đảo ngược.

Chọn phương án trước khi triển khai, không đợi sự cố mới quyết định.

## 12. Quản lý dependency giữa các bước

Một số công việc chỉ có thể làm sau khi điều kiện khác hoàn thành.

Ví dụ:

| Công việc | Phụ thuộc | Có thể làm song song? |
| --- | --- | --- |
| Reproduce bug và lập bản đồ rule | Không | Có thể song song với kiểm tra caller độc lập |
| Chốt semantics và owner | Bản đồ rule | Không nên bỏ qua |
| Viết characterization test | Hiểu behavior hiện tại | Có thể làm song song theo từng consumer |
| Thiết kế policy contract | Semantics và owner | Có thể review cùng test design |
| Chuyển checkout | Contract và safety net | Chuyển từng consumer tuần tự nếu cùng dữ liệu |
| Chuyển invoice | Contract và snapshot design | Có thể chuẩn bị trước, rollout sau checkout |
| Chuyển report lịch sử | Snapshot/read model | Phụ thuộc invoice snapshot có sẵn |
| Xóa implementation cũ | Tất cả caller đã chuyển | Không làm sớm |
| Đo kết quả | Các bước triển khai hoàn tất | Cần cùng scope đo ban đầu |

Đừng chia công việc thành quá nhiều nhánh song song nếu chúng cùng sửa một contract hoặc cùng một file. Conflict và integration overhead có thể lớn hơn lợi ích.

## 13. Definition of Done cho một cải thiện kỹ thuật

Một item không nên đóng chỉ vì PR đã merge. Dùng tiêu chí phù hợp với phạm vi.

### 13.1. Behavior

- Hành vi quan trọng có test hoặc bằng chứng tương ứng.
- Các trường hợp biên và error path được kiểm tra.
- Không có thay đổi nghiệp vụ ngoài phạm vi được chấp thuận.

### 13.2. Design

- Owner và boundary được mô tả rõ.
- Dependency direction không tạo cycle mới.
- Không còn bản sao của cùng rule ở nơi đã chuyển.
- Abstraction mới có contract và caller thực tế.
- Không tạo thêm Middle Man hoặc module common vô chủ.

### 13.3. Delivery và vận hành

- Migration/backward compatibility được kiểm tra.
- Log/metric cần thiết có mặt.
- Rollback hoặc forward-fix đã được xác định.
- Feature flag cũ được xóa đúng thời điểm.
- Owner biết cách vận hành và xử lý failure.

### 13.4. Evidence

- Baseline trước/sau được lưu.
- Test report cho thấy test thực sự được discovery và chạy.
- Metric liên quan thay đổi theo mục tiêu hoặc có giải thích.
- Rủi ro còn lại được ghi rõ.
- Quyết định và trade-off được ghi vào debt item/ADR khi cần.

## 14. Đo kết quả: không chỉ đo số dòng giảm

Một refactor có thể làm LOC tăng vì thêm type, test và contract. Điều đó không có nghĩa chất lượng giảm.

Chọn metric gắn với vấn đề ban đầu.

| Vấn đề | Chỉ số/kết quả cần quan sát |
| --- | --- |
| Long Method gây khó hiểu | Số trách nhiệm/nhánh có tên rõ, testability và thời gian review |
| Large Class | Nhóm lý do thay đổi, dependency theo trách nhiệm, setup test |
| Duplicate Code | Số bản sao cùng rule, lỗi lệch behavior, số điểm sửa |
| Feature Envy | Dependency vào dữ liệu object khác, nơi đặt behavior |
| Shotgun Surgery | Change fan-out cho thay đổi cùng rule, co-change và bug bỏ sót |
| Flaky test | Flaky rate, thời gian diagnosis, tỷ lệ rerun |
| Thiếu safety net | Contract/branch test quan trọng, mutation survivors |
| Coupling | Dependency cycle, public contract và số consumer bị ảnh hưởng |
| Performance issue | p95/p99, CPU, query count, allocation theo workload |
| Nợ migration | Thời gian rollout, lỗi tương thích, reconciliation và rollback |

### 14.1. Đo cùng một điều kiện

Để so sánh trước/sau:

- Dùng cùng revision scope hoặc ghi rõ thay đổi scope.
- Dùng cùng tool/version/config khi có thể.
- Dùng cùng loại workload và dữ liệu đại diện cho performance.
- Dùng cùng cửa sổ thời gian khi so churn/co-change.
- Ghi những thay đổi khác đã xảy ra trong khoảng đo.

Nếu có nhiều thay đổi đồng thời, không quy toàn bộ kết quả cho một refactor.

### 14.2. Kết quả định tính cũng cần bằng chứng

Một nhận xét như “code dễ đọc hơn” có thể được hỗ trợ bằng:

- Reviewer mới có thể giải thích flow mà không cần hỏi tác giả.
- Test có thể gọi policy trực tiếp.
- Một change request chỉ cần sửa owner đã xác định.
- Caller không cần biết implementation nội bộ.
- Debugging không còn phải đối chiếu nhiều bản sao rule.

Không phải mọi lợi ích đều cần một con số. Nhưng cần ví dụ hoặc quan sát cụ thể.

## 15. Quản lý debt backlog và lịch xem lại

Một debt register nên đủ ngắn để được duy trì, nhưng đủ thông tin để không mất ngữ cảnh.

Mẫu item:

~~~text
ID: DEBT-042
Title: Đồng bộ discount policy giữa checkout và invoice
Owner: Order domain team
Scope: checkout / invoice creation
Signal: hai implementation có predicate và rounding gần giống
Evidence: 2 incident, 3 change set cùng sửa cả hai module
Impact: tổng tiền hiển thị có thể lệch hóa đơn
Confidence: high
Fix options: characterize -> extract policy -> migrate consumers
Effort: medium, depends on invoice snapshot contract
Trigger: trước khi triển khai loyalty promotion
Review date: <date>
Acceptance: parity tests pass; invoice snapshot retained; old calculator unused
Residual risk: legacy report path cần kiểm tra riêng
Decision: planned
~~~

Không ghi thông tin nhạy cảm hoặc dữ liệu khách hàng trong debt register. Link tới incident/PR nội bộ theo quy trình của tổ chức nếu cần.

### 15.1. Owner và người chịu trách nhiệm

Mỗi item cần một owner chịu trách nhiệm cập nhật trạng thái và quyết định tiếp theo. Owner không nhất thiết tự thực hiện mọi công việc.

Nếu item liên quan nhiều team, xác định một người điều phối và các phụ thuộc cụ thể. “Everyone owns quality” không đủ để bảo đảm một khoản nợ được xử lý.

### 15.2. Review date và trigger

Một item chưa làm cần có ngày xem lại hoặc trigger:

- Trước feature cụ thể.
- Khi số lỗi vượt mức đã thống nhất.
- Khi dependency hết hỗ trợ.
- Khi module nhận thêm consumer.
- Trước migration hoặc release lớn.

Ngày xem lại không có nghĩa tự động refactor. Nó có nghĩa xem bằng chứng và quyết định lại.

### 15.3. Giới hạn backlog

Debt backlog quá dài sẽ mất giá trị. Nhóm có thể:

- Gộp item trùng nguyên nhân.
- Xóa item đã hết hiệu lực.
- Chia item quá lớn.
- Đưa việc điều tra thành item riêng.
- Đóng item đã được chấp nhận có chủ đích với trigger rõ.
- Ưu tiên theo rủi ro và roadmap, không theo tuổi item đơn thuần.

Không dùng tuổi backlog làm bằng chứng duy nhất rằng khoản nợ nghiêm trọng.

## 16. Kết hợp cải thiện với công việc sản phẩm

Có nhiều cách bố trí công việc:

### 16.1. Sửa trước feature

Phù hợp khi nợ đang chặn feature, tạo rủi ro dữ liệu hoặc khiến feature mới phải xây workaround trên cấu trúc sai.

### 16.2. Refactor cùng feature

Phù hợp khi feature đã phải chạm đúng vùng code và có thể chia một lát cắt an toàn. Cần tách rõ thay đổi cấu trúc với behavior mới để review và rollback dễ.

### 16.3. Dành capacity định kỳ

Nhóm có thể dành một phần capacity cho nợ kỹ thuật, nhưng tỷ lệ cố định không thay thế ưu tiên theo rủi ro. Có giai đoạn cần tập trung vào incident/security; có giai đoạn cần giao feature.

### 16.4. Không biến mọi PR thành cleanup

Chỉ mở rộng phạm vi khi cleanup cần thiết cho mục tiêu hiện tại và có safety net. Refactor không liên quan có thể làm PR khó review và tăng rủi ro release.

## 17. Những sai lầm thường gặp khi lập kế hoạch

1. **“Smell nào cũng phải sửa.”** Chỉ ưu tiên khi rủi ro hoặc chi phí thay đổi đủ rõ.
2. **“Metric cao nhất làm trước.”** Cần xét impact, likelihood, scope, confidence và roadmap.
3. **“Debt backlog càng dài càng minh bạch.”** Item không có owner, bằng chứng và trigger sẽ nhanh chóng thành danh sách bỏ quên.
4. **“Ước lượng effort chính xác từ đầu.”** Nợ kiến trúc thường có bất định; tách discovery/spike khỏi implementation.
5. **“Refactor và behavior change làm cùng lúc sẽ nhanh hơn.”** Có thể khó xác định nguyên nhân regression; tách bước khi có thể.
6. **“Xóa code cũ ngay khi có implementation mới.”** Cần xác minh mọi caller, job, reflection và consumer.
7. **“Test xanh là đủ.”** Cần kiểm tra contract, dữ liệu, transaction và side effect liên quan.
8. **“Feature flag luôn an toàn.”** Flag tạo trạng thái và cần owner, metric, rollback, ngày xóa.
9. **“Shadow run có thể gọi side effect thật.”** Chỉ chạy so sánh nếu không tạo charge, write hoặc event trùng.
10. **“Rollback code sẽ đảo ngược dữ liệu.”** Migration và side effect có thể cần forward-fix hoặc reconciliation.
11. **“Tách class là kết quả.”** Kết quả là giảm rủi ro và làm rõ trách nhiệm.
12. **“Một module common giải quyết duplication.”** Có thể tạo coupling và owner mơ hồ.
13. **“Không có incident nghĩa là nợ không nguy hiểm.”** Thiếu test/observability có thể khiến lỗi chưa được phát hiện.
14. **“Incident đã xảy ra nghĩa phải rewrite.”** Có thể containment hoặc một refactor nhỏ đủ giảm rủi ro.
15. **“Điểm ưu tiên là sự thật khách quan.”** Thang điểm là công cụ thảo luận; phải nêu giả định và confidence.
16. **“Nợ có chủ đích không cần review.”** Trade-off cần thời hạn hoặc trigger.
17. **“Mọi nhóm cùng chịu trách nhiệm nên không cần owner.”** Không có owner cụ thể thường dẫn đến không ai cập nhật item.
18. **“Một kế hoạch không được đổi giữa chừng.”** Kế hoạch phải cập nhật khi bằng chứng mới thay đổi giả thuyết.
19. **“Refactor xong phải giảm LOC.”** LOC không phải mục tiêu nếu contract, testability và trách nhiệm đã tốt hơn.
20. **“Đóng PR là đóng nợ.”** Cần xác nhận tiêu chí hành vi, design và vận hành.
21. **“Cần xử lý hết debt trước khi phát triển feature.”** Có thể làm chậm giá trị sản phẩm mà không giảm rủi ro tương ứng.
22. **“Chỉ chọn việc dễ để backlog trông tiến triển.”** Ưu tiên phải phản ánh tác động, không chỉ effort thấp.
23. **“Một lần đo sau refactor đủ chứng minh cải thiện lâu dài.”** Cần theo dõi qua các thay đổi tiếp theo.
24. **“Chấp nhận nợ là thất bại.”** Chấp nhận có chủ đích và trigger có thể là quyết định kinh tế hợp lý.
25. **“Cứ có thời gian trống thì cleanup.”** Cần item rõ, owner và điều kiện hoàn thành để tránh thay đổi không kiểm soát.

## 18. Bài tập vận dụng

### Tình huống A — Large Class nhưng ít thay đổi

Một class 900 dòng có nhiều method, nhưng chỉ thay đổi hai lần trong năm, có test tốt và không nằm trong roadmap.

Câu hỏi:

1. Số dòng đang là tín hiệu hay vấn đề đã xác minh?
2. Có cần điều tra nhóm trách nhiệm và caller không?
3. Chi phí trì hoãn hiện tại là gì?
4. Có thể ghi item theo dõi với trigger nào?
5. Điều gì sẽ khiến bạn nâng mức ưu tiên?

### Tình huống B — Duplicate Code gây sai tiền

Checkout và invoice có hai bản discount policy. Hai incident cho thấy tổng tiền khác nhau khi coupon hết hạn.

Câu hỏi:

1. Bằng chứng nào xác nhận cùng một rule?
2. Cần bảo vệ behavior nào trước khi refactor?
3. Có thể tách characterization và behavior change thành hai bước không?
4. Invoice cần lưu snapshot gì?
5. Tiêu chí nào cho phép xóa implementation cũ?

### Tình huống C — Test flaky và release gần kề

Test payment fail khi chạy song song và release quan trọng còn vài ngày.

Câu hỏi:

1. Cần reproduction nào để xác định shared state hay sandbox?
2. Containment nào có thể giảm rủi ro nhanh?
3. Có nên rewrite payment service ngay không?
4. Điều kiện rollback hoặc forward-fix là gì?
5. Khi nào đưa refactor đầy đủ vào kế hoạch?

### Tình huống D — Dependency sắp hết hỗ trợ

Một thư viện logging cũ sắp hết hỗ trợ, nhưng module dùng nó ít thay đổi.

Câu hỏi:

1. Tác động bảo mật/vận hành là gì?
2. Có cần nâng cấp ngay hay thay adapter?
3. Có compatibility test nào?
4. Chi phí trì hoãn sau ngày hết hỗ trợ?
5. Owner và trigger nào cần ghi?

### Tình huống E — Nhiều debt item cạnh tranh

Nhóm có 20 item, capacity chỉ đủ làm ba item trong iteration.

Câu hỏi:

1. Chọn chiều ưu tiên nào?
2. Item nào cần discovery trước?
3. Có item nào nên gộp hoặc retire?
4. Feature roadmap ảnh hưởng thứ tự ra sao?
5. Làm sao giải thích item bị hoãn và ngày xem lại?

### Tình huống F — Refactor làm metric xấu hơn

Sau khi tách một service thành nhiều class, LOC tăng 15%, fan-in tăng và test runtime giảm.

Câu hỏi:

1. Metric nào gắn với mục tiêu ban đầu?
2. LOC tăng có phải regression không?
3. Fan-in tăng là do contract ổn định hay coupling mới?
4. Có cần đo change fan-out và test setup?
5. Bằng chứng nào xác nhận refactor thành công?

### Bài tập tổng hợp — Kế hoạch cải thiện có thể kiểm chứng

Chọn một code smell hoặc khoản nợ trong hệ thống giả định và điền:

| Trường | Nội dung cần ghi |
| --- | --- |
| Problem statement | Hành vi/rủi ro cụ thể, module và người chịu ảnh hưởng |
| Signal | Metric, bug, test friction hoặc change history |
| Evidence | Reproduction, caller, test, incident, commit |
| Counter-evidence | Bối cảnh có thể giải thích tín hiệu |
| Debt type | Design, test, architecture, data, dependency hoặc operations |
| Impact | Hậu quả nếu lỗi xảy ra |
| Likelihood | Tần suất/thay đổi/điều kiện kích hoạt |
| Scope | Một class, module, consumer hay hệ thống |
| Confidence | Thấp, vừa, cao và lý do |
| Cost of delay | Chi phí lặp lại hoặc cửa sổ thời gian |
| Cost to fix | Effort, migration, phụ thuộc, rollback |
| Chosen response | Refactor, contain, investigate, monitor, accept hoặc retire |
| Owner | Người chịu trách nhiệm cập nhật và điều phối |
| Steps | Các lát cắt nhỏ theo thứ tự phụ thuộc |
| Safety net | Characterization, contract, integration, flag hoặc reconciliation |
| Verification | Tiêu chí behavior/design/operations |
| Baseline | Metric và revision trước thay đổi |
| Review trigger | Ngày hoặc sự kiện phải xem lại |
| Residual risk | Rủi ro còn lại sau khi hoàn tất |

Kết luận bằng một trong các lựa chọn:

- **ƯU TIÊN XỬ LÝ NGAY:** hậu quả và khả năng xảy ra cao, có đường giảm rủi ro khả thi.
- **LÊN KẾ HOẠCH THEO ROADMAP:** có vấn đề xác nhận nhưng thời điểm xử lý phụ thuộc feature/migration.
- **ĐIỀU TRA TRƯỚC:** tác động có thể lớn nhưng bằng chứng hoặc semantics chưa đủ.
- **CONTAIN VÀ THEO DÕI:** cần giảm rủi ro trước, refactor đầy đủ để sau.
- **CHẤP NHẬN CÓ THỜI HẠN:** trade-off được ghi rõ owner và trigger.
- **GIỮ NGUYÊN/LOẠI BỎ:** không có lợi ích đủ lớn hoặc code không còn cần.

Kế hoạch phải nêu ít nhất một điều kiện dừng và một dữ kiện có thể làm thay đổi thứ tự ưu tiên. Không chỉ viết danh sách task; hãy giải thích vì sao từng bước cần thiết và bằng chứng nào xác nhận nó đã đạt.

## Ghi nhớ

**Cải thiện thiết kế là một quyết định quản lý rủi ro, không phải cuộc thi xóa smell hoặc giảm metric.** Hãy biến tín hiệu thành problem statement có bằng chứng; đánh giá tác động, khả năng xảy ra, phạm vi, chi phí trì hoãn, effort và độ chắc chắn. Chọn phản hồi phù hợp, rồi chia thành các bước nhỏ có safety net, owner, tiêu chí hoàn tất và cách đo lại. Refactor từng lát cắt, giữ contract và dữ liệu, loại bỏ đường code cũ khi đã xác minh hết caller. Nếu bằng chứng thay đổi, cập nhật kế hoạch. **Một kế hoạch tốt làm rõ việc gì cần làm trước, vì sao làm, rủi ro nào được giảm và bằng cách nào ta biết cải thiện đã có hiệu quả.**
