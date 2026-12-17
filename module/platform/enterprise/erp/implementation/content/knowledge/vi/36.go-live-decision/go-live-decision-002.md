# Defect tồn đọng cùng mức tác động hoặc phương án tạm

## 1. Mục tiêu và bối cảnh quyết định go-live

Trong dịch vụ **ERP_IMPLEMENTATION**, trước go-live thường vẫn còn defect chưa đóng, hạn chế đã biết hoặc vấn đề chỉ có thể khắc phục sau khi vận hành. Ban dự án cần đánh giá từng vấn đề theo tác động nghiệp vụ, dữ liệu, kiểm soát, khả năng phục hồi và phương án xử lý tạm thời. Mục tiêu không phải đưa số defect về 0 bằng mọi giá, mà là xác định rủi ro nào có thể chấp nhận, rủi ro nào phải khắc phục trước khi mở hệ thống và rủi ro nào buộc phải hoãn chuyển đổi.

Một defect tồn đọng không thể được đánh giá chỉ bằng số lượng hoặc nhãn severity do đội kỹ thuật gán. Lỗi giao diện nhỏ có thể có phương án tạm an toàn; một lỗi ánh xạ công nợ có thể làm sai khách hàng, tuổi nợ và đối chiếu dù tổng số dư vẫn cân. Một workaround chỉ có giá trị khi đã được kiểm chứng, có người chịu trách nhiệm, giới hạn rõ, thời hạn kết thúc và không phá vỡ kiểm soát.

Bài này trình bày cách:

- Phân loại defect và đánh giá tác động thực tế.
- Phân biệt severity, priority, business impact và residual risk.
- Xác định defect nào là hard gate không được phép mang vào go-live.
- Đánh giá phương án tạm theo tính an toàn, khả năng kiểm soát và khả năng đảo ngược.
- Ra quyết định Go, Conditional Go hoặc No-Go theo từng wave/đơn vị.
- Xác định bằng chứng, người có thẩm quyền chấp nhận rủi ro và điều kiện theo dõi sau mở hệ thống.

Quyết định go-live phải dựa trên dữ liệu đã đối soát, quy trình đã kiểm thử, quyền truy cập đúng, khả năng phục hồi và nhân sự trực. Điểm số hoặc số lượng defect không thể thay thế các điều kiện bắt buộc này.

## 2. Phân biệt defect, known issue, risk và workaround

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Defect | Hành vi thực tế khác yêu cầu hoặc thiết kế được duyệt. | Mapping AR-01 sang sai business partner. |
| Known issue | Vấn đề đã biết, có mô tả, phạm vi và cách xử lý. | Báo cáo xuất chậm ở một bộ lọc ít dùng. |
| Risk | Sự kiện chưa chắc xảy ra nhưng có thể gây tác động. | Interface ngân hàng có thể chậm trong giờ cao điểm. |
| Workaround | Cách xử lý tạm để duy trì công việc trong khi defect chưa được sửa triệt để. | Dùng một báo cáo đối soát đã kiểm chứng và yêu cầu reviewer độc lập. |
| Mitigation | Biện pháp làm giảm xác suất hoặc tác động của rủi ro. | Giới hạn batch, tăng giám sát và bố trí người trực. |
| Residual risk | Phần rủi ro còn lại sau khi áp dụng biện pháp. | Vẫn có độ trễ đối soát nhưng đã có kiểm soát và giới hạn thời gian. |
| Exception/risk acceptance | Quyết định có thẩm quyền chấp nhận rủi ro còn lại trong phạm vi và thời hạn cụ thể. | Process owner và steering committee chấp nhận một báo cáo phụ chậm 30 phút. |

Không gọi một lỗi dữ liệu là “known issue” để làm giảm mức nghiêm trọng. Không gọi thao tác thủ công là workaround nếu chưa xác định ai được làm, dữ liệu nào được xử lý, cách đối chiếu và cách ngăn xử lý trùng.

## 3. Nguyên tắc đánh giá defect tồn đọng

### 3.1. Đánh giá tác động, không đếm số lượng

Một defect có thể ảnh hưởng một người dùng hoặc toàn bộ pháp nhân; có thể chỉ làm chậm thao tác hoặc làm sai sổ cái, công nợ, tồn kho, quyền truy cập. Cần xác định hậu quả thực tế nếu lỗi xảy ra sau khi hệ thống mở.

### 3.2. Xem xét cả dữ liệu và kiểm soát

Đối chiếu tổng tiền cân bằng chưa đủ. Cần kiểm tra khóa đối tượng, số lượng, giá trị, tuổi nợ, tài khoản, đơn vị, quyền và trạng thái chứng từ. Một lỗi hoán đổi khách hàng có thể giữ nguyên tổng phải thu nhưng làm sai chủ thể và ngày đến hạn.

### 3.3. Workaround phải được kiểm thử

Không chấp nhận phương án tạm chỉ vì “người dùng có thể làm bằng Excel” hoặc “đội vận hành sẽ để ý”. Phải diễn tập với dữ liệu đại diện, đo thời gian, xác nhận kiểm soát và chứng minh có thể truy vết.

### 3.4. Chấp nhận rủi ro đúng thẩm quyền

Đội triển khai có thể đề xuất biện pháp và giải thích giới hạn kỹ thuật, nhưng không tự chấp nhận rủi ro tài chính/nghiệp vụ thay cho process owner hoặc ban chỉ đạo. Người chịu trách nhiệm phải có thẩm quyền tương ứng với phạm vi ảnh hưởng.

### 3.5. Không dùng workaround để vượt hard gate

Không có phương án tạm hợp lệ nếu nó làm sai số dư, sai đối tượng sở hữu, vi phạm phân tách nhiệm vụ, làm lộ dữ liệu, bỏ qua kiểm soát pháp lý hoặc khiến không thể phục hồi. Những trường hợp đó phải được sửa và kiểm chứng trước khi mở hệ thống, hoặc hoãn.

## 4. Các chiều tác động cần xem xét

Với từng defect, ghi rõ tác động trên các chiều sau:

| Chiều | Câu hỏi đánh giá | Ví dụ rủi ro |
|---|---|---|
| Tài chính/kế toán | Có làm sai số dư, bút toán, kỳ, thuế hoặc thanh toán không? | Công nợ sai đối tác dù tổng AR cân. |
| Dữ liệu | Có sai khóa, thiếu bản ghi, trùng, sai quan hệ hoặc mất lịch sử không? | Hai khách hàng bị gộp hoặc hoán đổi. |
| Vận hành | Có chặn nhận hàng, xuất hàng, sản xuất, bán hàng hoặc closing không? | Kho không thể xác nhận lượng xuất. |
| Khách hàng/nhà cung cấp | Có gửi sai thông tin, hóa đơn, thanh toán hoặc cam kết không? | Gửi thông báo quá hạn cho nhầm khách hàng. |
| Kiểm soát/phân quyền | Có cho phép sai người duyệt hoặc truy cập dữ liệu ngoài scope không? | Người lập tự duyệt giao dịch. |
| Pháp lý/tuân thủ | Có vi phạm yêu cầu lưu trữ, thuế, bảo mật hoặc kiểm soát bắt buộc không? | Mất dấu vết chứng từ. |
| Tích hợp | Có mất, trùng, sai thứ tự hoặc không đối soát được message không? | Một PO tạo hai chứng từ. |
| Hiệu năng/khả dụng | Có vượt cửa sổ batch, downtime hoặc SLA không? | Không kịp xử lý giao dịch trước giờ mở. |
| Khôi phục | Có thể rollback/restore trong cửa sổ đã định không? | Không đủ thời gian quay lui nếu R2 thất bại. |
| Con người/hỗ trợ | Có đủ người xử lý thủ công, phê duyệt và trực ca không? | Không có người thay thế cho vai trò critical. |

Đánh giá cả phạm vi affected population, tần suất, khả năng phát hiện, thời gian tồn tại, tính đảo ngược và phụ thuộc liên phòng ban.

## 5. Severity, priority và mức rủi ro

### 5.1. Severity

Severity mô tả mức độ nghiêm trọng của hậu quả nếu defect xảy ra:

| Mức | Diễn giải | Ví dụ |
|---|---|---|
| Critical | Sai dữ liệu tài chính trọng yếu, mất dữ liệu, vi phạm kiểm soát bắt buộc, không thể tiếp tục quy trình thiết yếu hoặc không thể khôi phục an toàn. | Hoán đổi khoản phải thu giữa hai khách hàng; sai số dư mở; không thể rollback trong hạn. |
| High | Ảnh hưởng đáng kể tới một quy trình/đơn vị hoặc có nguy cơ lan rộng; chưa có biện pháp kiểm soát đủ tin cậy. | Interface tạo PO trùng trong một nhóm giao dịch. |
| Medium | Ảnh hưởng giới hạn, có workaround đã kiểm thử và có thể đối soát. | Một báo cáo phụ chậm nhưng giao dịch nguồn vẫn chính xác. |
| Low | Ảnh hưởng nhỏ, không làm sai nghiệp vụ hoặc kiểm soát. | Lỗi căn lề không ảnh hưởng nội dung biểu mẫu. |

### 5.2. Priority

Priority xác định thứ tự và thời hạn xử lý. Một defect Medium có thể cần ưu tiên cao nếu chặn một đợt cutover sắp tới; một defect Low có thể được xếp sau nếu không ảnh hưởng người dùng hiện tại.

Không tự động suy ra priority từ severity. Ghi riêng:

- Severity.
- Priority và deadline.
- Affected process/unit.
- Workaround status.
- Residual risk.
- Người có thẩm quyền quyết định.

### 5.3. Chấm rủi ro hỗ trợ

Có thể dùng thang xác suất \(P\) và tác động \(I\), mỗi chiều từ 1 đến 5:

\[
Risk\ score=P\times I
\]

Điểm số hỗ trợ sắp xếp backlog, không thay thế hard gate. Một lỗi có xác suất thấp nhưng hậu quả mất dữ liệu hoặc sai thanh toán vẫn có thể bị cấm go-live theo policy.

### 5.4. Đánh giá phạm vi và khả năng phát hiện

Hai defect cùng severity có thể khác nhau đáng kể nếu một lỗi chỉ ảnh hưởng một báo cáo nội bộ, còn lỗi kia ảnh hưởng mọi giao dịch của nhiều pháp nhân. Bổ sung:

- Số đơn vị/người dùng/giao dịch bị ảnh hưởng.
- Khả năng phát hiện trước khi hậu quả xảy ra.
- Khả năng đảo ngược và khôi phục.
- Thời gian từ khi xảy ra tới khi phát hiện.
- Mức độ phụ thuộc vào thao tác thủ công.

## 6. Hard gate trước go-live

Một số điều kiện phải đạt trước khi mở hệ thống, bất kể tổng điểm test hay số defect đã đóng:

- Số dư mở và khoản mở tài chính được đối chiếu theo đúng đối tượng, tài khoản và giá trị.
- Không có sai lệch khóa, số lượng hoặc tiền ở dữ liệu trọng yếu.
- Quyền truy cập, organizational scope và SoD đúng.
- Quy trình thiết yếu như ghi sổ, thanh toán, nhận/xuất kho và xử lý đơn đã được xác nhận.
- Interface trọng yếu không mất/trùng giao dịch và có phương án khôi phục.
- Có thể phục hồi hoặc rollback trong thời hạn đã duyệt.
- Nhân sự vận hành, approver và hỗ trợ ca trực đã sẵn sàng.
- Có phê duyệt nghiệp vụ cho kết quả đối soát và các rủi ro còn lại.

Hard gate phải được định nghĩa trong kế hoạch cutover trước khi diễn tập. Không được hạ một điều kiện bắt buộc xuống Medium chỉ để đạt ngày go-live.

## 7. Khi nào một workaround được xem là chấp nhận được?

Một workaround chỉ được xem xét nếu đáp ứng đồng thời các điều kiện:

1. **Phạm vi rõ:** biết chính xác đơn vị, vai trò, giao dịch và thời gian bị ảnh hưởng.
2. **An toàn dữ liệu:** không làm sai khóa, số lượng, giá trị, trạng thái hoặc quan hệ chứng từ.
3. **Kiểm soát bù:** có người kiểm tra độc lập, phê duyệt và đối soát.
4. **Có thể thực hiện:** quy trình đã được diễn tập, đủ nhân lực và nằm trong năng lực xử lý.
5. **Có thể truy vết:** lưu ticket, người thao tác, thời gian, chứng từ và bằng chứng.
6. **Có giới hạn:** có ngưỡng volume, thời hạn và điều kiện dừng.
7. **Có thể quay lui:** biết cách đảo hoặc khôi phục nếu workaround gây sai lệch.
8. **Có kế hoạch sửa triệt để:** owner, deadline, release và retest đã xác định.
9. **Được phê duyệt:** process/data owner và cấp có thẩm quyền chấp thuận residual risk.

Nếu thiếu một điều kiện trọng yếu, workaround chưa đủ cơ sở để dùng trong production.

### 7.1. Ví dụ workaround có thể chấp nhận

Một báo cáo phụ chưa hỗ trợ bộ lọc mới nhưng dữ liệu giao dịch và báo cáo tài chính chuẩn vẫn đúng. Có thể dùng truy vấn/báo cáo thay thế đã được kiểm chứng, giới hạn cho một nhóm người dùng, có reviewer và thời hạn hết hiệu lực.

### 7.2. Ví dụ workaround không chấp nhận

- Dùng bảng tính tự nhập để thay thế kiểm soát thanh toán mà không có phê duyệt độc lập.
- Bỏ qua lỗi mapping khách hàng vì tổng công nợ vẫn cân.
- Cho phép người dùng dùng role rộng hơn để vượt lỗi phân quyền.
- Tắt validation để nhập dữ liệu không hợp lệ.
- Nhập lại giao dịch sau timeout mà không tra cứu trạng thái đích.
- Dùng thao tác thủ công nhưng không có cơ chế ngăn nhập trùng.

## 8. Quản lý risk acceptance và thời hạn workaround

Một quyết định chấp nhận rủi ro phải ghi:

- Defect ID, severity và mô tả tác động.
- Phạm vi người dùng/đơn vị/giao dịch.
- Residual risk sau mitigation.
- Lý do chưa sửa trước go-live.
- Workaround và bằng chứng đã kiểm thử.
- Người thực hiện, người kiểm tra và người phê duyệt.
- Giới hạn volume/giá trị/thời gian.
- Ngày hết hạn và điều kiện dừng.
- Kế hoạch sửa triệt để, release và retest.
- Phương án quay lui nếu workaround thất bại.

Không chấp nhận “tạm thời” không có ngày kết thúc. Khi hết hạn, workaround tự động hết hiệu lực trừ khi được đánh giá và phê duyệt lại theo đúng thẩm quyền.

### 8.1. Không chuyển trách nhiệm cho đội hỗ trợ

Đội hỗ trợ có thể vận hành workaround nhưng không mặc nhiên là chủ sở hữu rủi ro nghiệp vụ. Process owner chịu trách nhiệm về quy trình; data owner xác nhận dữ liệu; operations xác nhận khả năng vận hành; steering committee quyết định rủi ro vượt thẩm quyền đơn vị.

## 9. Backlog defect và cơ chế triage

### 9.1. Thông tin bắt buộc

Mỗi defect tồn đọng phải có:

- Defect ID và liên kết test case/requirement.
- Môi trường, release/config baseline và thời điểm tái hiện.
- Expected/actual và bằng chứng.
- Root cause hoặc giả thuyết đang điều tra.
- Severity, priority và affected scope.
- Workaround/mitigation, trạng thái kiểm thử.
- Residual risk và hard gate liên quan.
- Owner, due date, dependency và fix version.
- Người quyết định và lịch review tiếp theo.

### 9.2. Nhóm triage

Triage nên có đại diện functional, technical, integration, data, security, operations, QA và process owner theo loại defect. Cần thống nhất:

1. Lỗi có tái hiện được không?
2. Dữ liệu hoặc giao dịch nào đã bị ảnh hưởng?
3. Có thể lan rộng hoặc phát sinh lại không?
4. Có workaround đã kiểm thử không?
5. Lỗi có chạm hard gate không?
6. Cần sửa trước go-live hay có thể đưa vào release sau?
7. Ai có quyền chấp nhận phần rủi ro còn lại?

### 9.3. Không đóng defect chỉ bằng cách đổi trạng thái

Defect chỉ được đóng khi fix đã triển khai đúng version, retest đạt, regression phù hợp đạt và bằng chứng được lưu. Nếu chọn workaround, defect vẫn mở hoặc chuyển trạng thái Known Issue/Accepted Risk theo quy trình; không ghi “Fixed” khi nguyên nhân gốc chưa được sửa.

## 10. Ma trận quyết định Go, Conditional Go và No-Go

| Quyết định | Điều kiện | Hành động |
|---|---|---|
| Go | Hard gate đạt; defect còn lại có tác động thấp/được kiểm soát; dữ liệu, quyền, vận hành và rollback sẵn sàng. | Mở hệ thống theo kế hoạch và giám sát. |
| Conditional Go | Không còn hard blocker; residual risk có workaround đã test, giới hạn, owner, deadline và phê duyệt hợp lệ. | Chỉ mở phạm vi được phê duyệt; áp dụng điều kiện và theo dõi tăng cường. |
| No-Go/Postpone | Có hard gate chưa đạt, dữ liệu trọng yếu sai, workaround không an toàn, không đủ cửa sổ phục hồi hoặc thiếu phê duyệt. | Dừng cutover, bảo toàn bằng chứng và thực hiện rollback/khôi phục theo mốc quyết định. |

Conditional Go không có nghĩa được bỏ qua một phần hard gate. Nếu lỗi ảnh hưởng một đơn vị có thể tách biệt, steering committee có thể xem xét triển khai theo wave khác hoặc giới hạn phạm vi, nhưng phải chứng minh việc tách không làm hỏng quy trình liên đơn vị.

## 11. Quy trình ra quyết định theo thời gian cutover

### 11.1. Xác định decision deadline

Quyết định cuối phải được đưa ra đủ sớm để hoàn thành rollback hoặc phương án dự phòng. Tính ngược:

\[
T_{\text{decision}}=
T_{\text{service deadline}}
-T_{\text{restore}}
-T_{\text{verify}}
-T_{\text{buffer}}
\]

Nếu các bước có dependency, cộng thời gian tuần tự; không lấy thời gian trung bình khi cần bảo đảm cửa sổ an toàn.

### 11.2. Các checkpoint

- Trước freeze: xác nhận nguồn, backup/restore point, owner và điều kiện dừng.
- Sau load: đối chiếu số lượng, giá trị, khóa và trạng thái.
- Sau test: tổng hợp defect, workaround và residual risk.
- Trước decision deadline: chốt Go/Conditional/No-Go.
- Sau quyết định: triển khai mở hệ thống hoặc rollback đúng runbook.
- Sau mở lại: kiểm tra giao dịch ngoại tuyến, job nền, interface và số dư.

### 11.3. Không trì hoãn quyết định qua mốc rollback

Nếu thời gian fix/retest dự kiến vượt quá decision deadline, không tiếp tục chỉ với hy vọng kịp. Phải chọn phương án an toàn trước khi mất cửa sổ phục hồi. Người quyết định cần biết mốc cuối, thời gian khôi phục, thời gian xác minh và phần dự phòng.

## 12. Bằng chứng cần có trong hồ sơ Go-Live

Hồ sơ quyết định cần bao gồm:

- Defect backlog tại thời điểm chốt, severity/priority và trạng thái.
- Phân tích tác động và affected population.
- Danh sách hard gate cùng kết quả.
- Workaround, test evidence, giới hạn và ngày hết hạn.
- Risk acceptance có chữ ký đúng thẩm quyền.
- Reconciliation report và xác nhận của data/process owner.
- Cutover timeline, decision deadline và rollback calculation.
- Kết quả backup/restore hoặc rehearsal.
- Trạng thái interface, quyền, thiết bị và nhân sự trực.
- Quyết định Go/Conditional/No-Go và biên bản ban chỉ đạo.

Phải tách ba loại hồ sơ:

1. **Nhật ký kỹ thuật:** log hệ thống, mã lượt chạy, thời gian và lỗi.
2. **Xác nhận nghiệp vụ:** đối chiếu công nợ, kho, tài sản, ngân hàng và quy trình.
3. **Biên bản quyết định dự án:** lựa chọn go/no-go, rủi ro được chấp nhận, điều kiện và người ký.

Một log kỹ thuật không thay thế chữ ký xác nhận số liệu; một biên bản họp cũng không thay thế bằng chứng hệ thống đã chạy đúng.

## 13. Vai trò và quyền quyết định

| Vai trò | Trách nhiệm |
|---|---|
| Defect Owner | Điều tra, khắc phục, cập nhật trạng thái và bằng chứng. |
| Functional Lead | Đánh giá tác động quy trình/cấu hình và phương án nghiệp vụ. |
| Data Owner | Xác nhận khóa, số dư, chất lượng và reconciliation. |
| Finance Lead | Ký công nợ, số dư tài chính và sổ cái thuộc phạm vi. |
| Warehouse/Operations Lead | Ký số lượng, giá trị tồn và khả năng vận hành. |
| Technical/Integration Lead | Xác nhận interface, log, phục hồi và trạng thái hệ thống. |
| Cutover Manager | Điều phối timeline, checkpoint và decision deadline. |
| Business/Process Owner | Chấp nhận tác động nghiệp vụ và workaround trong thẩm quyền. |
| Steering Committee | Quyết định go/conditional/no-go và chấp nhận rủi ro cấp chương trình. |

Người đề xuất workaround không nên là người duy nhất xác nhận workaround đạt. Người tạo dữ liệu không thay thế người đối chiếu độc lập.

## 14. Ví dụ thực hành CD-09: dữ liệu chuyển đổi sai khóa khách hàng

### 14.1. Phạm vi và dữ liệu chốt

**Tình huống giả lập:** Công ty CT09 dùng VND. Giờ Việt Nam, chốt nguồn lúc 20:00 ngày 30/09/2026. Đích là môi trường thử có thể đặt lại. Các số dưới đây tính bằng triệu đồng. Dùng bộ số để kiểm tra di chuyển đối tượng khi triển khai mới hoặc đối chiếu trước/sau chuyển đổi. Hai phương án có công cụ và nhật ký riêng; không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Bảng cân đối thử:

| Bên Nợ | Triệu đồng | Bên Có | Triệu đồng |
|---|---:|---|---:|
| Phải thu | 130 | Hao mòn lũy kế | 30 |
| Tồn kho | 60 | Phải trả | 70 |
| Nguyên giá tài sản | 120 | Vốn | 250 |
| Tiền gửi | 40 |  |  |
| **Tổng** | **350** | **Tổng** | **350** |

Giá trị tài sản 90 là giá trị còn lại, không ghi thêm 90 vào sổ cái. Nếu nhập khoản mở đã tạo số dư tài khoản đối chiếu thì không nhập thêm số dư tổng tương ứng.

### 14.2. Defect R1 và tác động

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ sửa tay nhưng ghép nhầm:

- AR-01 (80, khách A-09, quá hạn) sang BP-B.
- AR-02 (50, khách B-09, chưa đến hạn) sang BP-A.

R1 vẫn có hai khoản phải thu, tổng 130 và sổ cái cân. Tuy nhiên, theo quy ước chênh lệch đích trừ nguồn:

| Đối tác | Số đúng theo nguồn | Số thực tế R1 | Chênh lệch |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| **Tổng** | **130** | **130** | **0** |

Khoản quá hạn thuộc sai khách hàng. Điều này có thể dẫn đến nhắc nợ, thu tiền, đối chiếu và báo cáo tuổi nợ sai đối tượng. Tổng AR cân không làm defect trở nên chấp nhận được.

**Phân loại:** defect Critical về tính toàn vẹn dữ liệu và kiểm soát công nợ. Không được ký R1 hoặc dùng workaround nhập tay để che chênh lệch. Bài thử quy định không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào.

### 14.3. Xử lý R1 trước khi chạy R2

1. Giữ nguyên nhật ký R1 và đánh dấu hai dòng ánh xạ sai.
2. Không nạp chồng hai khoản mới lên dữ liệu R1.
3. Sửa quy tắc chuẩn hóa để giữ phân biệt A-09 và B-09.
4. Sửa bảng ánh xạ đúng AR-01→BP-A và AR-02→BP-B.
5. Dùng thủ tục đặt lại hoặc đảo hợp lệ trong môi trường thử.
6. Chạy lại cùng đầu vào ở R2.
7. Xác minh đúng một dòng cho mỗi khóa nguồn.
8. Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.

Ở nhánh thử độc lập, bỏ trường bắt buộc của BP-B để xác minh đối tượng bị từ chối và thứ tự tải lại. Đây là nhánh kiểm tra riêng, không trộn vào kết quả R2 thành công.

### 14.4. Kiểm tra sau R2

Trong bản sao sau R2, thử thu 20 triệu cho AR-01:

| Khoản mục | Trước thu | Thu/chi | Sau thu |
|---|---:|---:|---:|
| BP-A / AR-01 | 80 | -20 | 60 |
| BP-B / AR-02 | 50 | 0 | 50 |
| NH-01 / BK-01 | 40 | +20 | 60 |

Giao dịch thu 20 triệu là giao dịch thử trong bản sao sau R2. Loại nó khỏi biên bản số dư lúc chốt 20:00 ngày 30/09/2026.

### 14.5. Quyết định ở lượt R1

Đồng hồ diễn tập:

| Giờ | Mốc và bằng chứng |
|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ/giao diện, chụp số dư nguồn và xác nhận bản phục hồi. |
| 20:30–21:40 | Chuẩn hóa khóa, nạp master data, số dư và khoản mở theo thứ tự phụ thuộc. |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi. |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút. |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ. |

Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng. Do đó:

\[
T_{\text{decision}}=00{:}00-45-15-15=22{:}45
\]

Nếu tiếp tục theo ước lượng ban đầu, R2 chỉ được xác nhận lúc 23:10. Trưởng vận hành báo không còn đủ cửa sổ dự phòng; chủ nghiệp vụ không ký số liệu R1. Ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ tới 23:10.

**Quyết định đúng cho lượt R1 là No-Go/Postpone.** Lý do không chỉ là còn defect, mà là defect Critical chưa được sửa và xác minh; dữ liệu R1 sai đối tượng; không có workaround an toàn; phương án sửa vượt decision deadline; nếu chờ tiếp sẽ mất thời gian dự phòng khôi phục.

### 14.6. Lần diễn tập độc lập tiếp theo

Ở lần diễn tập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước 22:35. Đây là lượt diễn tập độc lập, không cộng vào R1. Chỉ được phê duyệt khi đồng thời xác nhận:

- Số dư và khoản mở đúng theo đối tượng, tài khoản và giá trị.
- Phân quyền đúng và đã kiểm thử.
- Kết nối/interface hoạt động.
- Khả năng phục hồi được xác nhận.
- Nhân sự vận hành và hỗ trợ trực đầy đủ.

Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 phải được nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch. Không cộng OFF-09 vào ảnh chốt 20:00. Cần ghi nhận người giữ chứng từ ngoại tuyến, mã giao dịch, trạng thái nhập và kiểm tra chống nhập trùng sau mở lại.

## 15. Bàn giao, ký xác nhận và theo dõi sau mở hệ thống

### 15.1. Chữ ký theo phạm vi

| Người xác nhận | Nội dung phải ký |
|---|---|
| Trưởng tài chính | Đối chiếu công nợ và sổ cái. |
| Trưởng kho | Số lượng và giá trị tồn. |
| Trưởng vận hành | Thời gian diễn tập, khả năng phục hồi và sẵn sàng vận hành. |
| Ban chỉ đạo | Quyết định go/no-go và rủi ro được chấp nhận. |

Người ký phải xem bằng chứng thuộc trách nhiệm của mình. Không dùng một chữ ký chung thay cho xác nhận chi tiết của Finance, Warehouse và Operations.

### 15.2. Hồ sơ lưu

Lưu:

- Mã lượt chạy và thời điểm.
- Khóa sai và khóa đúng.
- Báo cáo chênh lệch trước/sau.
- Nhật ký R1, thao tác đặt lại/đảo và R2.
- Người thực hiện, người kiểm tra và người phê duyệt.
- Quyết định hoãn/khôi phục hoặc phê duyệt mở.
- Chứng từ OFF-09 và bằng chứng nhập đúng một lần.

Phân biệt biên bản quyết định của dự án với nhật ký kỹ thuật và xác nhận nghiệp vụ.

### 15.3. Theo dõi sau khi mở lại

- Theo dõi OFF-09 và các giao dịch ngoại tuyến khác.
- Theo dõi tác vụ nền, queue và interface.
- Đối chiếu số dư sau khi mở lại.
- Theo dõi giao dịch đầu tiên theo từng quy trình trọng yếu.
- Kiểm tra không có bản ghi R1 sót lại hoặc khoản mở bị nhập trùng.
- Giữ đội hỗ trợ và người có thẩm quyền trong hypercare theo lịch.

## 16. Mẫu defect register và risk acceptance

| Trường | Ví dụ nội dung |
|---|---|
| Defect ID | MIG-AR-009 |
| Summary | Hai khoản phải thu bị hoán đổi BP-A/B sau chuẩn hóa khóa. |
| Severity | Critical |
| Impact | Sai đối tác, tuổi nợ và đối chiếu; tổng AR vẫn cân. |
| Affected scope | CT09, AR-01, AR-02, BP-A, BP-B. |
| Hard gate | Có: đối chiếu khoản mở theo đối tượng phải chính xác. |
| Workaround | Không có workaround production được chấp nhận cho R1. |
| Corrective action | Sửa normalization/mapping, reset/đảo hợp lệ và chạy lại R2. |
| Evidence | Mapping report, AR detail, aging, GL reconciliation và log lượt chạy. |
| Owner | Data Migration Lead; Finance Data Owner xác nhận. |
| Decision | No-Go/Postpone cho R1; đánh giá lại ở lượt diễn tập độc lập. |

Đây là mẫu ghi nhận minh họa. Khi defect có workaround được chấp nhận, cần thêm giới hạn, thời hạn, người vận hành, reviewer độc lập, cách đảo và người ký residual risk. Không điền “Accepted” nếu chưa có quyết định hợp lệ.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ nhìn tổng số dư cân. | Sai đối tượng hoặc sai tuổi nợ vẫn bị bỏ sót. | Đối chiếu theo khóa, đối tác, chứng từ, hạn và tài khoản. |
| Dùng số defect đã đóng làm chỉ số go-live. | Rủi ro Critical có thể bị che. | Đánh giá hard gate và residual risk. |
| Gọi thao tác thủ công là workaround mà không diễn tập. | Có thể tạo sai hoặc trùng giao dịch. | Kiểm thử, giới hạn và đối soát trước. |
| Để người tạo dữ liệu tự ký đối chiếu. | Thiếu kiểm soát độc lập. | Tách maker/checker và owner nghiệp vụ. |
| Chạy R2 chồng lên R1. | Tạo duplicate và làm mất khả năng truy vết. | Giữ log, reset/đảo hợp lệ trước khi chạy lại. |
| Chờ fix vượt decision deadline. | Mất cửa sổ rollback an toàn. | Tính ngược mốc quyết định và hoãn đúng hạn. |
| Gộp các lượt diễn tập độc lập. | Số liệu không còn đại diện cho một lần chạy. | Reset và báo cáo từng lượt riêng. |
| Nhập giao dịch ngoại tuyến vào số dư snapshot. | Sai thời điểm và sai số dư mở đầu. | Theo dõi giao dịch phát sinh sau snapshot riêng. |
| Chấp nhận rủi ro không có ngày hết hạn. | Workaround tạm thành kiểm soát vĩnh viễn. | Gắn expiry, owner và lịch review. |

## 18. Checklist quyết định go-live khi còn defect

### Defect và tác động

- [ ] Backlog có severity, priority, affected scope và evidence.
- [ ] Tác động được đánh giá theo dữ liệu, tài chính, quy trình, kiểm soát và phục hồi.
- [ ] Hard gate được nhận diện và có kết quả riêng.
- [ ] Defect Critical/High có quyết định rõ, không bị che bởi pass rate.

### Workaround và residual risk

- [ ] Workaround đã được diễn tập và có kết quả.
- [ ] Phạm vi, volume, thời hạn và điều kiện dừng được xác định.
- [ ] Có maker/checker, reconciliation và audit trail.
- [ ] Có phương án đảo/khôi phục và owner sửa triệt để.
- [ ] Risk acceptance đúng thẩm quyền, có ngày hết hạn.

### Cutover và quyết định

- [ ] Decision deadline tính đủ restore, verify và buffer.
- [ ] Dữ liệu nguồn/đích và khoản mở đã đối chiếu theo khóa và đối tượng.
- [ ] Quyền, interface, nhân sự trực và khả năng phục hồi đã xác nhận.
- [ ] Go/Conditional Go/No-Go được ghi trong biên bản.
- [ ] Nếu No-Go, rollback bắt đầu trước hoặc tại mốc cuối.

### Bàn giao và hypercare

- [ ] Finance, Warehouse và Operations ký đúng phạm vi.
- [ ] Nhật ký kỹ thuật, xác nhận nghiệp vụ và biên bản quyết định được lưu riêng.
- [ ] Giao dịch ngoại tuyến được nhập đúng một lần sau khi mở.
- [ ] Tác vụ nền, interface và số dư được theo dõi sau mở lại.
- [ ] Defect còn lại có owner, deadline, fix release và lịch review.

**Kết quả cần đạt:** quyết định go-live khi còn defect phải dựa trên tác động thực tế và residual risk sau biện pháp kiểm soát. Chỉ được dùng workaround khi an toàn dữ liệu, kiểm soát, khả năng thực hiện, truy vết, thời hạn và thẩm quyền đều được xác nhận. Với defect Critical làm sai đối tượng hoặc số dư, không có workaround an toàn và không còn đủ cửa sổ phục hồi, dự án phải hoãn và rollback đúng mốc; chỉ phê duyệt lại sau một lượt diễn tập độc lập có số liệu, quyền, kết nối, khả năng phục hồi và nhân sự trực được xác nhận.
