# Xử lý gap quan trọng bằng so sánh đổi quy trình với tùy chỉnh

## 1. Mục tiêu và bối cảnh tình huống

Trong triển khai ERP, fit-gap analysis thường phát hiện khác biệt giữa cách doanh nghiệp đang làm việc, yêu cầu nghiệp vụ đã được phê duyệt và khả năng của giải pháp chuẩn. Không phải gap nào cũng cần phát triển thêm chức năng. Một số gap có thể được giải quyết bằng cách chuẩn hóa quy trình, thay đổi chính sách nội bộ, cấu hình chức năng sẵn có, đào tạo người dùng hoặc điều chỉnh phân công trách nhiệm. Một số gap khác liên quan đến nghĩa vụ pháp lý, kiểm soát trọng yếu hoặc mô hình kinh doanh cốt lõi, có thể cần extension/customization.

**Xử lý gap quan trọng bằng so sánh đổi quy trình với tùy chỉnh** là cách đánh giá có cấu trúc để lựa chọn phương án phù hợp với mục tiêu kinh doanh, kiểm soát, chi phí vòng đời, khả năng nâng cấp và năng lực vận hành. Quyết định phải dựa trên yêu cầu đã xác nhận, bằng chứng về chức năng chuẩn, tác động quy trình và rủi ro của từng lựa chọn.

Bài học thuộc chương **Tình huống tổng hợp** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, quyết định xử lý gap phải xem xét toàn bộ vòng đời: fit-gap, thiết kế, cấu hình/phát triển, tích hợp, dữ liệu, kiểm thử, cutover, hỗ trợ và nâng cấp sau này.

Sau bài học, người học có thể:
- Phân biệt yêu cầu nghiệp vụ, gap thực sự, lỗi cấu hình và vấn đề do dữ liệu hoặc đào tạo.
- Xác định mức độ quan trọng của gap theo tác động và nghĩa vụ kiểm soát.
- Xây dựng các phương án process redesign và customization có thể so sánh.
- Đánh giá tác động đến người dùng, dữ liệu, tích hợp, bảo mật, vận hành và nâng cấp.
- Dùng ma trận tiêu chí có trọng số mà vẫn giữ các điều kiện bắt buộc.
- Ra quyết định, ghi nhận giả định, rủi ro và người phê duyệt.
- Chuyển quyết định thành thiết kế, test case, kế hoạch triển khai và KPI theo dõi.

**Phạm vi:** tình huống và số liệu trong bài là giả lập để học phương pháp. Điểm số, chi phí, ngưỡng phê duyệt và thời gian không phải tiêu chuẩn chung. Khi áp dụng thật, phải xác nhận chức năng chuẩn của đúng phiên bản ERP, chính sách doanh nghiệp, hợp đồng, yêu cầu pháp lý và khẩu vị rủi ro.

## 2. Tình huống doanh nghiệp giả lập CT09

CT09 là doanh nghiệp phân phối thiết bị công nghiệp, vận hành hai pháp nhân và nhiều kho. Công ty đang triển khai ERP để chuẩn hóa Procure-to-Pay (P2P), kiểm soát ngân sách mua hàng và cải thiện khả năng truy vết quyết định phê duyệt.

Chính sách mua hàng hiện hành quy định: các yêu cầu mua có cùng **nhà cung cấp, dự án, trung tâm chi phí và kỳ ngân sách** phải được xem xét theo tổng cam kết. Khi tổng cam kết vượt 200 triệu VND, hồ sơ phải có phê duyệt bổ sung của Giám đốc mua hàng. Chính sách được thiết kế để hạn chế chia nhỏ yêu cầu nhằm né ngưỡng phê duyệt.

Qua fit-gap workshop, nhóm dự án xác nhận giải pháp ERP chuẩn hiện tại:
- Có workflow phê duyệt theo giá trị của từng purchase requisition (PR).
- Có phân cấp phê duyệt theo pháp nhân, trung tâm chi phí và hạn mức.
- Có ngân sách và kiểm tra ngân sách theo cấu hình được chọn.
- Có thể tạo một PR với nhiều dòng hàng và nhiều lịch giao.
- Có thể tạo nhiều PO tham chiếu cùng một PR đã được duyệt, theo quy trình được cấu hình.
- Không tự động cộng gộp theo thời gian thực các PR độc lập có cùng nhà cung cấp, dự án, trung tâm chi phí và kỳ để tính ngưỡng phê duyệt tổng hợp theo chính sách hiện tại.

Gap quan trọng là: **workflow chuẩn xét từng PR, trong khi chính sách CT09 yêu cầu xét tổng cam kết của một nhóm PR/PO có cùng khóa nghiệp vụ**.

### 2.1. Ví dụ số liệu hiện trạng

Trong một tháng giả lập, nhóm mua hàng ghi nhận:

| Chỉ tiêu | Giá trị minh họa |
|---|---:|
| PR được tạo | 420 |
| PR có cùng nhà cung cấp/dự án/trung tâm chi phí/kỳ | 36 |
| Nhóm khóa có tổng cam kết vượt 200 triệu | 8 |
| Nhóm có nhiều PR nhỏ riêng lẻ | 6 |
| PR phát sinh theo yêu cầu khẩn cấp | 14 |
| Thời gian tổng hợp thủ công mỗi tuần | 6 giờ |
| Số trường hợp phát hiện muộn cần rà soát | 3 |

Số liệu cho thấy vấn đề không chỉ là thiếu một trường trên màn hình. Nó liên quan đến cách tiếp nhận nhu cầu, cách gom yêu cầu, trách nhiệm của bộ phận mua hàng, cách xác định commitment và cách ngăn chia nhỏ giao dịch.

### 2.2. Một tình huống cụ thể làm lộ gap

Giả sử cùng một supplier S-017, dự án PRJ-09, cost center CC-210 và kỳ ngân sách 09/2026 có hai nhu cầu:

| Nhu cầu | Giá trị | Khóa tổng hợp |
|---|---:|---|
| PR-101: vật tư bảo trì | 120 triệu | S-017 / PRJ-09 / CC-210 / 09-2026 / CT09 |
| PR-102: phụ tùng thay thế | 120 triệu | S-017 / PRJ-09 / CC-210 / 09-2026 / CT09 |
| **Tổng cam kết** | **240 triệu** | Cùng một nhóm |

Nếu workflow chỉ xét từng PR, cả PR-101 và PR-102 đều dưới ngưỡng 200 triệu nên có thể chỉ đi qua cấp duyệt thông thường. Nhưng tổng hai nhu cầu là 240 triệu, vượt ngưỡng và theo chính sách hiện tại cần Giám đốc mua hàng phê duyệt.

Với process redesign, buyer gom hai nhu cầu thành một PR tổng trị giá 240 triệu trước khi gửi duyệt. Với customization, extension nhận diện hai PR độc lập có cùng khóa và cộng commitment theo state model; PR thứ hai phải kích hoạt cấp duyệt bổ sung. Đây là khác biệt trọng tâm cần kiểm thử, không thể kết luận chỉ từ việc một PR đơn lẻ chạy thành công.

## 3. Xác nhận gap trước khi chọn giải pháp

### 3.1. Kiểm tra yêu cầu nghiệp vụ

Làm rõ:
- Mục tiêu của ngưỡng 200 triệu là gì?
- Ngưỡng áp dụng cho PR, PO, hợp đồng, cam kết ngân sách hay tổng các đối tượng?
- Khóa tổng hợp gồm những trường nào?
- Kỳ ngân sách là tháng lịch, kỳ tài chính hay thời hạn dự án?
- Giao dịch nào được tính: draft, submitted, approved, ordered, partially received, cancelled?
- Một PO được tạo từ PR có bị tính thêm lần nữa không?
- Giao dịch khẩn cấp hoặc nhà cung cấp độc quyền có ngoại lệ không?
- Ai có thẩm quyền phê duyệt ngoại lệ?
- Có yêu cầu pháp lý, hợp đồng hoặc kiểm soát nội bộ bắt buộc phải cộng gộp hay đây là chính sách có thể thay đổi?

Nếu chưa trả lời được các câu hỏi này, chưa thể thiết kế đúng quy tắc dù đã biết giải pháp chuẩn không có chức năng tổng hợp mong muốn.

### 3.2. Kiểm tra giải pháp chuẩn

Functional Lead và Solution Architect phải:
1. Kiểm tra tài liệu chức năng của đúng phiên bản.
2. Trình diễn workflow với PR một dòng và nhiều dòng.
3. Kiểm tra approval theo amount, entity, cost center và budget.
4. Kiểm tra quan hệ PR-to-PO và trường hợp chia lịch giao.
5. Kiểm tra báo cáo commitment hiện có.
6. Xác định điểm cấu hình và giới hạn thực sự.
7. Lưu test evidence, cấu hình và kết luận.

Không kết luận “ERP không hỗ trợ” chỉ vì người triển khai chưa tìm thấy cấu hình. Cũng không tuyên bố “có thể làm bằng standard” nếu mới chỉ trình diễn một happy path.

### 3.3. Phân loại nguyên nhân

Một gap có thể thực chất là:
- **Configuration gap:** chức năng chuẩn có nhưng chưa cấu hình đúng.
- **Data gap:** thiếu hoặc sai master/reference data.
- **Process gap:** quy trình hiện tại khác cách vận hành chuẩn.
- **Role/authorization gap:** quyền và trách nhiệm chưa được thiết kế.
- **Integration gap:** dữ liệu hoặc sự kiện không đến đúng hệ thống.
- **Reporting gap:** thiếu báo cáo hoặc chỉ số giám sát.
- **Product gap:** chức năng chuẩn không đáp ứng yêu cầu đã xác nhận.
- **Requirement conflict:** hai yêu cầu của các phòng ban mâu thuẫn.
- **Training/adoption gap:** người dùng chưa biết hoặc chưa tuân thủ quy trình.

Chỉ sau khi loại trừ các nguyên nhân có thể xử lý bằng cấu hình, dữ liệu, phân quyền, báo cáo hoặc đào tạo mới nên đưa product gap sang bước so sánh process redesign và customization.

## 4. Phân loại mức độ quan trọng của gap

| Mức | Đặc điểm | Hướng xử lý |
|---|---|---|
| Critical | Có thể vi phạm pháp luật, gây sai lệch tài chính trọng yếu, mất kiểm soát hoặc dừng quy trình cốt lõi | Phải có giải pháp đạt trước Go-live hoặc quyết định No-go/giới hạn scope |
| High | Ảnh hưởng đáng kể đến kiểm soát, năng suất hoặc trải nghiệm nhiều đơn vị | So sánh phương án và có owner, deadline, test |
| Medium | Có workaround hợp lệ, tác động giới hạn | Có thể ưu tiên process/config/reporting nếu kiểm soát được |
| Low | Chủ yếu là tiện ích hoặc khác biệt giao diện | Thường đưa vào backlog cải tiến |

Đánh giá criticality theo:
- Nghĩa vụ pháp lý/hợp đồng.
- Rủi ro tài chính và gian lận.
- An toàn, chất lượng và hoạt động.
- Tác động đến dữ liệu và báo cáo.
- Số lượng người dùng/giao dịch.
- Khả năng phát hiện và khôi phục.
- Khả năng có workaround.
- Mức độ khó đảo ngược sau khi phát sinh giao dịch.

Không dùng điểm trung bình để hạ thấp một điều kiện bắt buộc. Một gap có thể có chi phí thấp nhưng vẫn không được phép chấp nhận nếu làm mất kiểm soát phê duyệt.

## 5. Xây dựng hai phương án để so sánh

### 5.1. Phương án A – đổi quy trình, tận dụng chức năng chuẩn

CT09 xem xét tổ chức lại quy trình:
- Người dùng các phòng ban gửi nhu cầu mua vào một đầu mối theo dự án và trung tâm chi phí.
- Bộ phận mua hàng rà soát nhu cầu trùng và gom các dòng có cùng nhà cung cấp/dự án/trung tâm chi phí/kỳ thành một PR tổng hợp.
- Tổng giá trị của PR phản ánh toàn bộ gói mua trước khi phê duyệt.
- Workflow chuẩn xét tổng giá trị PR và định tuyến đến đúng cấp phê duyệt.
- Một PR đã được duyệt có thể được chuyển thành nhiều PO hoặc nhiều lịch giao nếu cần, nhưng vẫn giữ tham chiếu về PR gốc.
- Yêu cầu phát sinh sau khi PR đã duyệt phải được đánh giá như một commitment mới và được rà soát theo quy tắc nội bộ.
- Báo cáo chuẩn theo dõi các PR/PO có cùng khóa, phát hiện nguy cơ chia nhỏ và danh sách ngoại lệ.
- Mọi yêu cầu khẩn cấp đi qua luồng exception được phê duyệt, có lý do và hậu kiểm.

Điều kiện để phương án này đạt:
- Chính sách và governance cho phép gom nhu cầu trước khi tạo PR.
- Bộ phận mua hàng có đủ năng lực và thẩm quyền điều phối.
- Các phòng ban chấp nhận thời gian gom và rà soát.
- Không có nhóm người dùng được phép tự tạo cam kết ngoài quy trình mà không có kiểm soát.
- Báo cáo phát hiện phân mảnh được chạy đủ thường xuyên.
- Kiểm soát bổ sung có owner và bằng chứng.

Phương án này thay đổi cách tổ chức công việc và thời điểm phê duyệt. Nó không tạo ra khả năng cộng gộp real-time cho các PR độc lập. Nếu chính sách yêu cầu hệ thống tự động chặn mọi giao dịch vượt ngưỡng theo tổng cam kết bất kể ai tạo và khi nào tạo, phương án A có thể chưa đủ.

### 5.2. Phương án B – customization/extension

CT09 xây dựng một extension kiểm tra commitment tích lũy:
- Khi PR được gửi duyệt hoặc ở bước kiểm soát đã xác định, extension xác định khóa tổng hợp.
- Tính tổng commitment còn hiệu lực của cùng nhà cung cấp, dự án, trung tâm chi phí và kỳ.
- So sánh tổng với ngưỡng 200 triệu VND.
- Nếu vượt ngưỡng, bổ sung cấp phê duyệt Giám đốc mua hàng.
- Ghi lại thành phần commitment, nguồn, trạng thái và kết quả tính.
- Khi PR/PO bị hủy, giảm, đóng hoặc thay đổi, commitment được cập nhật theo state model đã duyệt.
- Audit log lưu ai gửi, giá trị trước/sau, lý do, người duyệt và rule version.

Phải định nghĩa chính xác commitment để tránh đếm trùng:
- PR submitted có thể là yêu cầu đang chờ duyệt.
- PR approved là cam kết đã được duyệt.
- PO tạo từ PR là chuyển trạng thái của cùng nhu cầu, không được cộng thêm lần nữa.
- PO độc lập không có PR phải được xử lý theo rule riêng.
- Invoice đã post không được cộng thêm nếu commitment PO tương ứng vẫn còn được tính.
- Cancelled/rejected/closed records được giải phóng theo quy tắc được duyệt.
- Change order hoặc tăng giá trị PO phải tính phần chênh lệch phù hợp.

Customization không chỉ là thêm một điều kiện if. Nó tạo ra logic kiểm soát xuyên giao dịch, phải được thiết kế, kiểm thử và vận hành như một thành phần quan trọng của hệ thống.

## 6. So sánh định tính hai phương án

| Tiêu chí | Đổi quy trình | Customization |
|---|---|---|
| Mức độ phù hợp với chuẩn ERP | Cao, tận dụng workflow PR hiện có | Cần extension và tích hợp với workflow |
| Kiểm soát tổng hợp real-time | Phụ thuộc gom nhu cầu và kiểm tra bổ sung | Có thể kiểm tra tự động nếu thiết kế đúng |
| Thay đổi thói quen | Cao, cần người dùng gửi nhu cầu sớm và qua đầu mối | Thấp hơn ở thao tác người dùng, nhưng cần hiểu rule mới |
| Tốc độ triển khai | Thường nhanh hơn nếu governance và tổ chức sẵn sàng | Cần thiết kế, phát triển, kiểm thử và release |
| Chi phí ban đầu | Đào tạo, thay đổi quy trình, báo cáo và quản trị | Phân tích, phát triển, test, triển khai |
| Chi phí vòng đời | Thường thấp hơn | Có thể cao do bảo trì và regression |
| Rủi ro nâng cấp | Thấp hơn nếu không sửa core | Tùy kiến trúc extension và phụ thuộc API |
| Tính linh hoạt | Linh hoạt qua điều chỉnh vai trò và cách gom nhu cầu | Linh hoạt theo rule nhưng phụ thuộc code |
| Rủi ro vận hành | Có thể bỏ sót nếu quy trình gom không được tuân thủ | Có thể lỗi logic, concurrency hoặc dữ liệu |
| Khả năng audit | Dựa trên PR tổng hợp, approval và báo cáo kiểm tra | Có thể có log chi tiết nếu xây dựng đầy đủ |
| Phụ thuộc nhân sự | Phụ thuộc đầu mối mua hàng và kiểm soát | Phụ thuộc đội phát triển và owner extension |

Không có phương án tốt nhất trong mọi hoàn cảnh. Câu hỏi quyết định là mức kiểm soát bắt buộc cần đạt và khả năng doanh nghiệp thực hiện quy trình mới một cách nhất quán.

## 7. Ma trận chấm điểm có trọng số

### 7.1. Xác định tiêu chí và trọng số

Ví dụ CT09 dùng sáu tiêu chí:

| Tiêu chí | Trọng số | Câu hỏi |
|---|---:|---|
| Kiểm soát và tuân thủ | 30% | Có ngăn được chia nhỏ và đảm bảo phê duyệt đúng không? |
| Trải nghiệm và liên tục nghiệp vụ | 20% | Có gây chậm hoặc tạo bước thủ công quá mức không? |
| Chi phí và thời gian triển khai | 15% | Nguồn lực và lịch có phù hợp không? |
| Khả năng bảo trì/nâng cấp | 15% | Có ít phụ thuộc và dễ nâng cấp không? |
| Toàn vẹn dữ liệu | 10% | Commitment, trạng thái và traceability có đúng không? |
| Vận hành và hỗ trợ | 10% | Đội BAU có thể giám sát và xử lý không? |
| **Tổng** | **100%** | |

Trọng số phải được Business Owner, Process Owner, IT và Finance thống nhất trước khi chấm.

### 7.2. Thang điểm

- 1: Rất kém, rủi ro hoặc thiếu năng lực lớn.
- 2: Kém, cần nhiều kiểm soát bù.
- 3: Đạt một phần, có điều kiện.
- 4: Tốt, rủi ro có thể quản lý.
- 5: Rất tốt, đáp ứng rõ và có bằng chứng.

Điểm cao là tốt hơn. Với tiêu chí rủi ro, hãy viết lại câu hỏi theo hướng “mức độ kiểm soát/rủi ro được quản lý” để cùng chiều chấm điểm.

### 7.3. Ví dụ chấm điểm CT09

| Tiêu chí | Trọng số | Đổi quy trình | Customization |
|---|---:|---:|---:|
| Kiểm soát và tuân thủ | 30 | 4 | 5 |
| Trải nghiệm và liên tục nghiệp vụ | 20 | 3 | 5 |
| Chi phí và thời gian triển khai | 15 | 5 | 2 |
| Khả năng bảo trì/nâng cấp | 15 | 5 | 2 |
| Toàn vẹn dữ liệu | 10 | 4 | 4 |
| Vận hành và hỗ trợ | 10 | 4 | 2 |
| **Tổng điểm có trọng số** | **100** | **410/500** | **370/500** |
| **Điểm quy đổi** | | **82/100** | **74/100** |

Cách tính phương án đổi quy trình:

\[
(30 \times 4 + 20 \times 3 + 15 \times 5 + 15 \times 5 + 10 \times 4 + 10 \times 4) / 5 = 82
\]

Cách tính customization:

\[
(30 \times 5 + 20 \times 5 + 15 \times 2 + 15 \times 2 + 10 \times 4 + 10 \times 2) / 5 = 74
\]

Điểm số chỉ minh họa cách ra quyết định. Trước khi chốt, nhóm phải xác minh giả định, lấy báo giá, thử quy trình và đánh giá khả năng kiểm soát. Không được dùng ma trận điểm để vượt qua điều kiện bắt buộc về pháp lý hoặc kiểm soát.

## 8. Điều kiện loại trừ và cổng quyết định

Trước khi xem tổng điểm, kiểm tra các điều kiện cứng:
1. Yêu cầu có phải nghĩa vụ pháp lý, hợp đồng hoặc policy không thể thay đổi?
2. Có rủi ro gian lận hoặc vi phạm kiểm soát nếu bỏ cơ chế cộng gộp?
3. Process redesign có thực sự chặn được đường vòng?
4. Có bằng chứng người dùng và bộ phận mua hàng tuân thủ mô hình mới?
5. Có thể phát hiện ngoại lệ đủ sớm trước khi cam kết không thể đảo ngược?
6. Customization có thể đảm bảo concurrency, idempotency, audit và hiệu năng?
7. Đội BAU có đủ năng lực sở hữu extension?
8. Có cách triển khai an toàn và quay lui?

Quy tắc:
- Nếu điều kiện pháp lý/kiểm soát bắt buộc không được đáp ứng, loại phương án không đáp ứng dù điểm tổng cao.
- Nếu quy trình mới đảm bảo mục tiêu, có owner, có kiểm soát bù và được Process Owner phê duyệt, có thể ưu tiên đổi quy trình.
- Nếu cần chặn real-time, không thể gom nhu cầu trước, và kiểm soát thủ công không đủ, customization có thể là phương án phù hợp.
- Nếu cả hai phương án đều không đạt điều kiện bắt buộc, ghi No-go hoặc giới hạn scope; không chọn phương án “ít tệ hơn” rồi gọi là đạt.

## 9. Phân tích TCO thay vì chỉ nhìn chi phí phát triển

### 9.1. Chi phí đổi quy trình

- Phân tích và thiết kế quy trình.
- Workshop với các phòng ban.
- Cập nhật policy, SOP và RACI.
- Đào tạo requester, buyer và approver.
- Thời gian gom nhu cầu và xử lý exception.
- Báo cáo kiểm soát và effort rà soát.
- Năng lực điều phối của bộ phận mua hàng.
- Chi phí gián tiếp do lead time thay đổi.

### 9.2. Chi phí customization

- Discovery và thiết kế chi tiết.
- Phát triển extension/API/workflow.
- Thiết lập môi trường và pipeline release.
- Unit, integration, regression và performance testing.
- Security review và threat assessment.
- Tài liệu, monitoring và alert.
- Bảo trì, sửa lỗi và hỗ trợ vendor.
- Regression sau mỗi lần nâng cấp.
- Chi phí cơ hội do phụ thuộc chuyên gia.
- Rủi ro lỗi production và chi phí khôi phục.

### 9.3. Mẫu tính TCO

~~~text
TCO = Chi phí ban đầu + Chi phí vận hành theo kỳ
      + Chi phí nâng cấp + Chi phí rủi ro có cơ sở ước lượng
~~~

Trong đó chi phí ban đầu gồm phân tích, thay đổi quy trình hoặc phát triển; chi phí vận hành gồm hỗ trợ, kiểm soát và duy trì; chi phí nâng cấp gồm tương thích và regression. Không cộng trùng thời gian nhân sự vào cả chi phí triển khai và chi phí vận hành. Phân biệt chi phí tiền mặt, chi phí nội bộ và lợi ích thời gian được giải phóng.

### 9.4. Ví dụ so sánh giả lập

| Khoản mục 3 năm | Đổi quy trình | Customization |
|---|---:|---:|
| Thiết kế ban đầu | 120 triệu | 180 triệu |
| Đào tạo/thay đổi | 90 triệu | 30 triệu |
| Phát triển và kiểm thử | 20 triệu | 420 triệu |
| Vận hành/kiểm soát 3 năm | 210 triệu | 180 triệu |
| Regression/nâng cấp | 30 triệu | 180 triệu |
| **Tổng minh họa** | **470 triệu** | **990 triệu** |

Các con số là giả định để minh họa cách so sánh, chưa bao gồm mọi chi phí gián tiếp hoặc tổn thất rủi ro. Khi làm business case thật, lấy estimate có cơ sở từ team, vendor và Finance.

## 10. Rủi ro riêng của process redesign

| Rủi ro | Hệ quả | Kiểm soát |
|---|---|---|
| Requester tiếp tục gửi PR riêng | Không gom được tổng cam kết | Chỉ định đầu mối nhận nhu cầu, theo dõi ngoại lệ |
| Buyer bỏ qua bước gom | Ngưỡng bị né | Checklist trước tạo PR, báo cáo phân mảnh |
| Nhu cầu phát sinh sau approval | Tổng commitment vượt ngưỡng sau đó | Quy trình bổ sung và rà soát trước khi phát hành PO |
| PR gộp làm chậm nhu cầu khẩn | Gián đoạn mua hàng | Emergency route có approval và hậu kiểm |
| Nhiều site cần giao riêng | Khó gom theo giao hàng | Một PR tổng, nhiều lịch giao/PO tham chiếu nếu giải pháp hỗ trợ |
| Vai trò buyer quá tập trung | Bottleneck hoặc xung đột SoD | Backup, maker-checker và phân tách tạo/duyệt |
| Báo cáo phát hiện muộn | Kiểm soát chỉ mang tính hậu kiểm | Đặt tần suất và deadline trước cam kết không thể đảo ngược |

Process redesign chỉ đạt nếu tổ chức thực hiện được và có bằng chứng. SOP mới nhưng người dùng vẫn tạo PR ngoài luồng là chưa giải quyết gap.

## 11. Rủi ro riêng của customization

| Rủi ro | Hệ quả | Kiểm soát |
|---|---|---|
| Sai logic tổng hợp | Thiếu hoặc cộng trùng commitment | Định nghĩa state model, test theo trạng thái |
| Race condition | Hai PR cùng vượt ngưỡng nhưng cùng được duyệt | Lock/serialize theo aggregation key hoặc cơ chế giao dịch an toàn |
| Currency conversion sai | Ngưỡng VND bị tính sai | Nguồn tỷ giá, ngày tỷ giá và rounding rule |
| Cancel/reduce không giải phóng đúng | Commitment bị treo hoặc âm | State transition và reconciliation |
| PR-to-PO double count | Tổng cam kết bị nhân đôi | Một commitment lineage và quy tắc chuyển trạng thái |
| Extension lỗi khi upgrade | Workflow không chạy hoặc approval sai | API ổn định, regression suite và owner |
| Thiếu audit | Không giải thích được quyết định | Log rule version, inputs, result và approver |
| Hiệu năng kém | Workflow chậm khi volume tăng | Load test, index và cache policy phù hợp |
| Lỗi quyền | User sửa được ngưỡng hoặc bỏ qua extension | Least privilege, privileged access review |
| Thiếu BAU owner | Không ai sửa rule hoặc theo dõi lỗi | Product owner, support model và runbook |

Một customization kiểm soát tài chính cần được xem như control component. Không triển khai nó như một tiện ích giao diện không có monitoring hoặc người sở hữu.

## 12. Thiết kế commitment và khóa tổng hợp

### 12.1. Aggregation key

Trong tình huống CT09:

~~~text
K = Supplier + Project + CostCenter + BudgetPeriod + Entity
~~~

Bổ sung Entity nếu các pháp nhân có ngân sách và thẩm quyền riêng. Nếu chính sách thực tế gom xuyên pháp nhân, phải xác định cách xử lý intercompany và người phê duyệt cấp tập đoàn.

### 12.2. Định nghĩa giá trị commitment

Commitment có thể là:
- PR submitted đang chờ duyệt.
- PR approved.
- PO còn hiệu lực.
- Phần tăng/giảm của change order.
- Phần còn lại sau khi hủy hoặc đóng.

Phải chọn một state model không đếm cùng một nhu cầu hai lần. Khi PR approved được chuyển thành PO, commitment phải chuyển trạng thái từ PR sang PO, không cộng PR và PO như hai cam kết độc lập.

### 12.3. Quy tắc trạng thái

| Sự kiện | Xử lý commitment |
|---|---|
| PR Draft | Chưa tính hoặc tính trong forecast riêng theo policy |
| PR Submitted | Tính là pending commitment nếu policy quy định |
| PR Approved | Chuyển sang approved commitment |
| PO Created from PR | Chuyển lineage PR sang PO, không double count |
| PO Increased | Cộng phần tăng |
| PO Reduced | Giảm phần giảm theo approval |
| PO Partially Received | Xử lý theo commitment còn lại và actual spend theo policy |
| PO Cancelled/Closed | Giải phóng phần chưa sử dụng |
| Invoice Posted | Chuyển từ commitment sang actual theo thiết kế, không cộng thêm toàn bộ |

Đây là ví dụ thiết kế. Kế toán quản trị và Procurement Owner phải xác nhận commitment được đo theo cam kết mua, PO còn mở hay actual spend.

### 12.4. Đồng thời và khóa xử lý

Hai PR cùng aggregation key có thể được gửi duyệt gần như cùng lúc. Nếu cả hai đọc cùng một tổng cũ rồi cùng pass, ngưỡng có thể bị vượt. Extension cần:
- Cơ chế khóa hoặc serialize theo aggregation key.
- Đọc lại tổng commitment tại điểm kiểm soát cuối.
- Xử lý retry idempotent.
- Ghi transaction ID và correlation ID.
- Có timeout/recovery rõ.
- Không cho bypass khi service không phản hồi; phải chuyển trạng thái fail-safe theo policy.

## 13. Kiến trúc phương án đổi quy trình

~~~text
Phòng ban phát sinh nhu cầu
          |
          v
Đầu mối tiếp nhận nhu cầu mua
          |
          v
Gom theo supplier/project/cost center/period
          |
          v
Tạo một PR tổng hợp trên ERP
          |
          v
Workflow chuẩn xét tổng giá trị PR
          |
          v
Đủ cấp phê duyệt?
     |            |
    Có           Không
     |            |
     v            v
Phát hành PO    Bổ sung approval
     |
     v
Nhiều lịch giao/PO tham chiếu PR gốc nếu cần
     |
     v
Báo cáo phát hiện PR phân mảnh và exception
~~~

Các kiểm soát cần có:
- Request intake register có ID và owner.
- Trường supplier/project/cost center/period được xác thực.
- Buyer kiểm tra nhu cầu trùng trước khi tạo PR.
- Quyền tạo PR được phân theo policy.
- PR tổng có đầy đủ dòng hàng và lịch giao.
- Approval history được lưu.
- Báo cáo kiểm tra nhóm khóa có nhiều PR.
- Exception được xử lý trước mốc cam kết theo quy định.
- Định kỳ đối chiếu request register với PR/PO trong ERP.

## 14. Kiến trúc phương án customization

~~~text
PR submitted / approval event
          |
          v
Validate entity and aggregation key
          |
          v
Read commitment ledger
          |
          v
Reconcile PR-to-PO lineage and states
          |
          v
Calculate cumulative commitment
          |
          v
Compare with threshold
       |             |
   Within limit   Over limit
       |             |
       v             v
Standard route   Add approval level
       |             |
       +------v------+
              |
              v
       Persist decision and audit
              |
              v
      Continue ERP workflow
~~~

Thiết kế phải trả lời:
- Extension chạy ở event nào?
- Dữ liệu nào là source of truth?
- Có xử lý đồng thời theo key không?
- Nếu service timeout thì giao dịch ở trạng thái nào?
- Ai được thay đổi threshold?
- Rule có effective date/version không?
- Có thể replay event mà không tạo duplicate không?
- Cách kiểm tra commitment ledger với PR/PO thực tế?
- Alert khi tổng commitment không khớp?
- Quy trình vận hành khi extension unavailable?

Nếu không thể trả lời các câu hỏi này, chưa đủ điều kiện estimate và phát triển.

## 15. Đưa quyết định vào governance và change control

Decision record cần lưu:
- Gap ID và mô tả.
- Requirement và nguồn yêu cầu.
- Mức độ criticality.
- Bằng chứng chức năng chuẩn đã kiểm tra.
- Các phương án được xem xét.
- Giả định và phụ thuộc.
- Ma trận chấm điểm và trọng số.
- TCO và lợi ích.
- Rủi ro và kiểm soát bù.
- Kết luận và lý do.
- Người đề xuất, reviewer và approver.
- Ngày hiệu lực.
- Điều kiện xem xét lại.

Nếu chọn đổi quy trình:
- Cập nhật policy/SOP/RACI.
- Cập nhật process design và training.
- Xác định báo cáo kiểm soát.
- Xác nhận Process Owner chấp nhận.

Nếu chọn customization:
- Tạo change request và solution design.
- Xác định owner code/configuration.
- Thực hiện architecture/security review.
- Lập test, deployment, monitoring và rollback.
- Cập nhật tài liệu BAU và TCO.

Không để quyết định nằm trong biên bản workshop mà không chuyển thành baseline, design, test và deliverable.

## 16. Kế hoạch triển khai phương án đổi quy trình

1. Xác nhận policy cho phép gom nhu cầu theo aggregation key.
2. Thiết kế request intake và trách nhiệm buyer.
3. Cập nhật approval matrix và quy tắc emergency.
4. Cấu hình PR workflow chuẩn.
5. Thiết kế báo cáo PR phân mảnh và exception.
6. Thiết lập role, quyền tạo và quyền duyệt.
7. Cập nhật SOP, RACI và hướng dẫn.
8. Đào tạo requester, buyer, budget owner và approver.
9. Chạy pilot ở một pháp nhân/site.
10. Đo thời gian gom nhu cầu, số exception và tỷ lệ PR ngoài luồng.
11. Điều chỉnh quy trình và mở rộng theo quyết định.
12. Theo dõi định kỳ và audit các nhóm vượt ngưỡng.

Không chuyển sang production chỉ dựa trên việc người dùng đã tham dự đào tạo. Cần chứng minh họ tạo, gom, duyệt và theo dõi PR đúng trong tình huống bình thường và ngoại lệ.

## 17. Kế hoạch triển khai customization

1. Chốt requirement và aggregation key.
2. Chốt state model và commitment source of truth.
3. Thiết kế extension/API và transaction boundary.
4. Threat model, authorization và audit design.
5. Prototype với case đơn giản và case đồng thời.
6. Phát triển theo coding/review standard.
7. Unit test từng state transition.
8. Integration test PR, PO, cancellation và change order.
9. Concurrency/load test theo volume dự kiến.
10. Security test threshold maintenance và bypass.
11. Regression test toàn bộ approval flow.
12. UAT với Procurement, Finance, Budget Owner và Internal Control.
13. Deploy qua change/release process.
14. Monitoring, alert và support runbook.
15. Theo dõi reconciliation ledger với PR/PO sau Go-live.

Cần có rollback hoặc feature toggle được kiểm soát. Nếu extension không hoạt động, không tự động chuyển mọi PR sang standard approval nếu điều đó làm mất kiểm soát tổng hợp; phải có fallback được policy phê duyệt.

## 18. Bộ test case so sánh và xác nhận phương án

| ID | Kịch bản | Process redesign – kết quả mong đợi | Customization – kết quả mong đợi |
|---|---|---|---|
| GAP-01 | Một PR 150 triệu | Gom và xét đúng theo tổng PR | Dưới ngưỡng, route chuẩn |
| GAP-02 | Hai nhu cầu cùng key, tổng 230 triệu | Gom thành PR tổng trước approval | Extension cộng gộp và thêm approver |
| GAP-03 | Hai PR độc lập cùng key, mỗi PR 120 triệu | Báo cáo phát hiện phân mảnh; xử lý theo control | Giao dịch thứ hai kích hoạt ngưỡng |
| GAP-04 | Khác supplier | Không gom chung | Không cộng chung key |
| GAP-05 | Cùng supplier nhưng khác project | Tách theo policy | Tách aggregation key |
| GAP-06 | Khác pháp nhân | Xử lý theo governance từng entity | Không cộng xuyên entity nếu policy không yêu cầu |
| GAP-07 | Một PR nhiều dòng hàng | Tổng PR được xét | Commitment tổng các dòng được xét |
| GAP-08 | Một PR tạo nhiều PO giao nhiều site | Giữ PR gốc và traceability | Không double count PR và các PO |
| GAP-09 | PR bị từ chối | Không đưa vào approved commitment | Giải phóng pending theo state model |
| GAP-10 | PO bị hủy | Cập nhật báo cáo và commitment | Giải phóng phần còn hiệu lực |
| GAP-11 | PO tăng giá trị | Yêu cầu đánh giá lại theo policy | Tính phần tăng và re-trigger approval |
| GAP-12 | Hai PR cùng key gửi gần đồng thời | Buyer phải gom trước khi gửi | Không race vượt ngưỡng |
| GAP-13 | Emergency purchase | Dùng exception approval và hậu kiểm | Áp dụng emergency rule và audit |
| GAP-14 | Extension unavailable | Không áp dụng cho phương án này; quy trình intake tiếp tục có kiểm soát | Fail-safe, không bypass ngưỡng |
| GAP-15 | Thiếu project/cost center | L1/buyer bổ sung trước khi tạo PR | Reject hoặc route exception |
| GAP-16 | Currency khác VND | Chuẩn hóa theo policy và nguồn tỷ giá | Dùng rate/date/rounding đã duyệt |
| GAP-17 | Cùng key nhưng khác kỳ ngân sách | Tách kỳ nếu policy quy định | Tách aggregation key theo period |
| GAP-18 | Buyer tạo PR ngoài intake register | Alert/audit và xử lý vi phạm | Extension vẫn tính tổng nếu dữ liệu đủ |
| GAP-19 | Thay đổi threshold | Cập nhật policy, approval và effective date | Rule version, approval và audit |
| GAP-20 | Nâng cấp ERP | Regression workflow chuẩn và báo cáo | Regression extension, API và concurrency |
| GAP-21 | PO đã chuyển sang invoice | Không tính trùng commitment và actual | State transition không double count |
| GAP-22 | Một nhóm PR có ngoại lệ hợp lệ | Ghi reason, approver và evidence | Bypass chỉ qua rule/role được phê duyệt |
| GAP-23 | Report commitment chậm cập nhật | Xác định SLA và mốc kiểm tra trước release | Ledger phải cập nhật theo transaction boundary |
| GAP-24 | Kiểm toán truy vết quyết định | Có intake, PR tổng, approval và exception | Có key, input, calculation, rule version và audit |

## 19. Tiêu chí chọn phương án cuối cùng cho CT09

Theo giả định của case study:
- Chính sách tổng hợp có thể được thực hiện bằng cách gom nhu cầu trước khi tạo PR.
- Bộ phận mua hàng có thẩm quyền và năng lực làm đầu mối.
- Workflow chuẩn xử lý được tổng giá trị PR.
- Nhu cầu nhiều lịch giao có thể tham chiếu PR đã duyệt.
- Báo cáo kiểm tra PR phân mảnh có thể được thiết lập.
- Rủi ro còn lại có thể được kiểm soát bằng quyền, exception approval và audit.

Vì vậy, phương án A – **đổi quy trình, tận dụng workflow chuẩn** – được đề xuất cho pilot. Điểm minh họa 82/100 cao hơn customization 74/100, TCO giả lập thấp hơn và ít phụ thuộc code hơn.

Đây là quyết định có điều kiện, không phải kết luận áp dụng cho mọi doanh nghiệp. Chỉ triển khai rộng khi pilot chứng minh:
- Nhu cầu được gom đúng trước approval.
- Không có đường vòng phổ biến.
- Báo cáo phân mảnh phát hiện ngoại lệ trong thời gian đủ sớm.
- Không làm chậm hoạt động mua hàng vượt ngưỡng chấp nhận.
- Emergency process có kiểm soát và hậu kiểm.
- Procurement, Finance và Internal Control cùng ký kết quả.

Nếu policy hoặc nghĩa vụ bắt buộc yêu cầu hệ thống chặn real-time trên mọi PR độc lập, hoặc pilot cho thấy quy trình gom không kiểm soát được việc chia nhỏ, phải mở lại quyết định và đánh giá customization hoặc một giải pháp kiểm soát thay thế đạt yêu cầu.

## 20. KPI theo dõi sau triển khai

| KPI | Cách đo | Mục tiêu quản trị |
|---|---|---|
| PR consolidation rate | Số nhu cầu đủ điều kiện được gom đúng / tổng nhu cầu đủ điều kiện | Đánh giá adoption |
| Split request exception | Số nhóm cùng key có nhiều PR cần review | Phát hiện phân mảnh |
| Approval compliance | Giao dịch được duyệt đúng cấp / giao dịch cần duyệt | Bảo vệ kiểm soát |
| Emergency exception rate | Số yêu cầu khẩn cấp / tổng PR | Theo dõi mức lệ thuộc ngoại lệ |
| PR cycle time | Thời gian từ request đến approval | Theo dõi ảnh hưởng vận hành |
| Commitment reconciliation | Nhóm key đối chiếu khớp / tổng nhóm key | Đảm bảo dữ liệu |
| Late detection rate | Ngoại lệ phát hiện sau khi phát hành PO / tổng ngoại lệ | Đo hiệu quả kiểm soát |
| Manual review effort | Giờ rà soát mỗi kỳ | Theo dõi chi phí vận hành |
| Customization incident rate | Incident liên quan extension / kỳ | Nếu chọn custom |
| Upgrade regression pass | Test pass / test bắt buộc | Bảo vệ khả năng nâng cấp |

KPI phải có population, denominator, nguồn, tần suất, owner và target được phê duyệt. Không đánh giá phương án process redesign chỉ bằng tỷ lệ PR được gom; cần theo dõi cả split exception, thời gian chu trình và sai lệch kiểm soát.

## 21. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách tránh |
|---|---|---|
| Gọi mọi khác biệt là product gap | Tùy chỉnh không cần thiết | Kiểm tra configuration, data, role và process trước |
| Chỉ so chi phí phát triển | Bỏ qua TCO nâng cấp và vận hành | Tính chi phí vòng đời |
| Đổi quy trình nhưng không sửa policy | Người dùng không có căn cứ tuân thủ | Phê duyệt policy/SOP/RACI |
| Chọn customization vì người dùng quen cách cũ | Giữ lại quy trình kém hiệu quả | Đánh giá mục tiêu, không chỉ thói quen |
| Chấm điểm sau khi đã quyết định | Ma trận chỉ hợp thức hóa kết luận | Chốt tiêu chí và trọng số trước |
| Để điểm trung bình lấn át control critical | Chấp nhận rủi ro không được phép | Dùng điều kiện loại trừ |
| Không định nghĩa commitment | Đếm trùng hoặc bỏ sót | Chốt key và state model |
| Không test đồng thời | Hai giao dịch cùng vượt ngưỡng | Concurrency test và transaction control |
| Không có BAU owner cho extension | Lỗi sau nâng cấp không ai xử lý | Chỉ định owner, runbook và ngân sách |
| Không đo adoption sau đổi quy trình | Quy trình mới tồn tại trên giấy | KPI, audit và review định kỳ |

## 22. Mẫu decision record cho một gap quan trọng

~~~text
GAP ID:
Tên gap:
Business process:
Requirement/source:
Current process:
Standard ERP behavior:
Evidence of standard capability:
Criticality:
Legal/contract/control constraint:

OPTION A – PROCESS REDESIGN
Process/policy change:
Standard functions used:
Role/ownership change:
Controls and reports:
User impact:
Cost/TCO:
Residual risk:
Test evidence required:

OPTION B – CUSTOMIZATION
Functional design:
Technical design/API:
Data and state model:
Security/SoD/audit:
Concurrency/idempotency:
Upgrade and support impact:
Cost/TCO:
Residual risk:
Test evidence required:

SCORING
Criteria and weights:
Option A score:
Option B score:
Assumptions and sensitivity:

DECISION
Selected option:
Reason:
Rejected option and reason:
Conditions/limitations:
Pilot or rollout scope:
Owner:
Approver:
Decision date:
Review trigger:
~~~

Decision record phải liên kết với requirement, fit-gap register, solution design, change request, test plan và acceptance evidence. Khi giả định thay đổi, phải đánh giá lại quyết định.

## 23. Checklist nghiệm thu xử lý gap

### Xác nhận gap
- [ ] Requirement có nguồn và owner.
- [ ] Chức năng chuẩn đã được kiểm tra trên đúng phiên bản.
- [ ] Đã loại trừ lỗi cấu hình, dữ liệu, role, integration và training.
- [ ] Criticality và nghĩa vụ kiểm soát được xác nhận.
- [ ] Khóa nghiệp vụ, trạng thái và population được định nghĩa.

### So sánh phương án
- [ ] Có mô tả process redesign và customization.
- [ ] Có tác động người dùng, tổ chức và policy.
- [ ] Có đánh giá control, data, integration, security và SoD.
- [ ] Có TCO ban đầu, vận hành và nâng cấp.
- [ ] Có ma trận tiêu chí/trọng số được duyệt trước khi chấm.
- [ ] Có điều kiện loại trừ cho yêu cầu bắt buộc.

### Phê duyệt và triển khai
- [ ] Có Decision Record và approver đúng thẩm quyền.
- [ ] Policy/SOP/RACI hoặc change request đã cập nhật.
- [ ] Có thiết kế, test case và acceptance criteria.
- [ ] Có pilot/UAT và bằng chứng xử lý ngoại lệ.
- [ ] Có rollback/fallback và kế hoạch hỗ trợ.
- [ ] BAU có owner, monitoring và runbook.

### Theo dõi lợi ích
- [ ] Có baseline, target và KPI owner.
- [ ] Theo dõi adoption, compliance, exception và cycle time.
- [ ] Có review trigger để mở lại quyết định.
- [ ] Không có đường vòng hoặc control bypass chưa xử lý.
- [ ] Có bằng chứng Process Owner và Internal Control chấp nhận kết quả.

**Ghi nhớ:** Chọn đổi quy trình hay tùy chỉnh phải bắt đầu từ mục tiêu và mức kiểm soát bắt buộc. Nếu quy trình mới có thể đáp ứng yêu cầu, tổ chức thực hiện được và có kiểm soát bù đo được, tận dụng chức năng chuẩn thường giảm chi phí vòng đời và rủi ro nâng cấp. Nếu yêu cầu cần chặn tự động theo thời gian thực và quy trình không thể bảo đảm, customization có thể cần thiết nhưng phải có thiết kế dữ liệu/trạng thái, kiểm soát đồng thời, audit, test nâng cấp và owner vận hành. Quyết định cuối phải có bằng chứng, điều kiện, người phê duyệt và KPI theo dõi sau triển khai.
