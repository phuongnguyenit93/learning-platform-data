# Đánh giá mức sẵn sàng theo đơn vị thay vì chỉ số tham dự đào tạo

## 1. Mục tiêu và bối cảnh triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, mức sẵn sàng thay đổi quyết định một đơn vị có thể tiếp nhận quy trình, vai trò, dữ liệu và cách làm việc mới khi ERP được đưa vào sử dụng hay không. Một chương trình có thể đạt tỷ lệ tham dự đào tạo rất cao nhưng vẫn chưa sẵn sàng: người dùng chưa thực hành được giao dịch, quản lý chưa nắm cách duyệt, dữ liệu chưa được làm sạch, quyền chưa được cấp, ca đêm thiếu hỗ trợ hoặc quy trình ngoại lệ chưa được thống nhất.

Vì vậy, đánh giá readiness cần được thực hiện theo **đơn vị chịu tác động** và các nhóm vai trò trong đơn vị. Đơn vị có thể là phòng ban, nhà máy, kho, chi nhánh, pháp nhân, trung tâm dịch vụ hoặc một nhóm vận hành theo ca. Mức sẵn sàng phải dựa trên bằng chứng về con người, lãnh đạo, quy trình, dữ liệu, hệ thống, hỗ trợ và khả năng thực hiện công việc.

Chỉ số tham dự đào tạo vẫn hữu ích để theo dõi độ bao phủ của hoạt động đào tạo, nhưng không đại diện cho khả năng vận hành. Bài này hướng dẫn xây dựng mô hình đánh giá có thể trả lời:

- Đơn vị nào đã sẵn sàng và đơn vị nào còn rủi ro?
- Vai trò trọng yếu nào chưa có người đủ năng lực?
- Quản lý tại đơn vị đã sẵn sàng dẫn dắt thay đổi và xử lý ngoại lệ chưa?
- Quy trình, dữ liệu, quyền truy cập và hỗ trợ tại chỗ đã đủ điều kiện chưa?
- Rủi ro nào phải đóng trước go-live và ai chịu trách nhiệm?
- Bằng chứng nào đủ để đưa ra quyết định go/no-go?

Kết quả cần đạt là một bức tranh readiness theo từng đơn vị, có điểm số, mức tin cậy, bằng chứng, hành động khắc phục và quyết định rõ ràng.

## 2. Readiness khác attendance và adoption

Ba khái niệm có liên quan nhưng đo những điều khác nhau:

| Khái niệm | Câu hỏi | Ví dụ chỉ số |
|---|---|---|
| Training attendance | Người được yêu cầu có tham dự buổi học không? | Tỷ lệ tham dự, hoàn thành khóa học. |
| Change readiness | Đơn vị đã có đủ điều kiện để bắt đầu làm việc theo cách mới chưa? | Năng lực thực hành, mức sẵn sàng quy trình/dữ liệu/quyền, hỗ trợ và lãnh đạo. |
| Adoption | Sau khi triển khai, người dùng có thực sự sử dụng cách làm mới đúng và ổn định không? | Tỷ lệ giao dịch trên ERP, tỷ lệ xử lý đúng quy trình, lỗi, workaround và mức sử dụng. |

Ví dụ, 98% nhân viên kho đã tham dự đào tạo nhưng bài mô phỏng nhận hàng chỉ có 55% người làm đúng; ca đêm không có super user; máy quét chưa được cấu hình. Attendance cao nhưng đơn vị chưa sẵn sàng vận hành.

Ngược lại, một số người có thể không cần tham gia một lớp chung nếu họ đã được đánh giá năng lực tương đương và hoàn thành bài thực hành phù hợp. Readiness cần đo năng lực và điều kiện thực tế, không chỉ đếm lượt có mặt.

## 3. Xác định đúng đơn vị đánh giá

### 3.1. Đơn vị phải phản ánh cách vận hành

Chọn đơn vị có chung:

- Người quản lý trực tiếp và cơ chế ra quyết định.
- Quy trình và nhóm vai trò chịu tác động.
- Dữ liệu, hệ thống hoặc phạm vi tổ chức.
- Lịch cutover, ca làm việc và phương thức hỗ trợ.
- Rủi ro vận hành tương tự.

Nếu một nhà máy có ca ngày và ca đêm với mức độ đào tạo, thiết bị và hỗ trợ khác nhau, không nên gộp thành một điểm duy nhất. Có thể đánh giá nhà máy ở cấp tổng hợp nhưng phải tách các ca hoặc nhóm vai trò có rủi ro khác biệt.

### 3.2. Chọn mức phân rã phù hợp

Quá ít đơn vị làm mất các điểm yếu cục bộ; quá nhiều đơn vị khiến khảo sát và quản trị hành động trở nên nặng nề. Hãy phân rã khi có khác biệt đáng kể về:

- Quy trình hoặc module ERP sử dụng.
- Mức thay đổi vai trò và trách nhiệm.
- Mức độ phức tạp dữ liệu và giao dịch.
- Mức phụ thuộc vào hệ thống/thiết bị.
- Ca làm việc, địa điểm hoặc ngôn ngữ.
- Mức độ quan trọng đối với hoạt động liên tục.

### 3.3. Xác định population và nhóm vai trò

Với mỗi đơn vị, lập danh sách:

- Tổng số người bị ảnh hưởng.
- Nhóm vai trò và số người theo từng vai trò.
- Vai trò trọng yếu và người thay thế.
- Quản lý đơn vị, process owner và super user/champion.
- Người dùng ít thường xuyên, người dùng thời vụ hoặc nhân sự làm việc theo ca.
- Người dùng có quyền nhạy cảm hoặc phê duyệt.

Không chỉ khảo sát nhân viên văn phòng. Nhân viên kho, sản xuất, giao nhận, cửa hàng và người dùng không thường xuyên đăng nhập có thể có rủi ro readiness cao.

## 4. Mô hình các chiều readiness

Nên đánh giá nhiều chiều thay vì dùng một câu hỏi “đã sẵn sàng chưa?”. Mô hình tham khảo gồm bảy chiều:

| Chiều đánh giá | Trọng số minh họa | Nội dung cần chứng minh |
|---|---:|---|
| 1. Lãnh đạo và ownership tại đơn vị | 10% | Quản lý hiểu tác động, ra quyết định, phân bổ nguồn lực và chịu trách nhiệm. |
| 2. Nhận thức và cam kết thay đổi | 10% | Nhân viên hiểu lý do, lợi ích, thay đổi và tác động tới công việc. |
| 3. Độ bao phủ vai trò và năng lực | 20% | Người thực hiện/duyệt công việc trọng yếu đã được đánh giá và làm được task. |
| 4. Quy trình và kiểm soát | 15% | Quy trình mới, ngoại lệ, phê duyệt, SoD và hướng dẫn đã rõ. |
| 5. Dữ liệu, hệ thống và quyền truy cập | 20% | Dữ liệu, thiết bị, cấu hình, role, interface và báo cáo cần thiết sẵn sàng. |
| 6. Năng lực hỗ trợ và nguồn lực vận hành | 10% | Có super user, help desk, phân ca, tài liệu và cơ chế escalation. |
| 7. Diễn tập, adoption và reinforcement | 15% | Đơn vị đã thực hành quy trình, xử lý tình huống và có kế hoạch củng cố sau go-live. |
| **Tổng** | **100%** | |

Trọng số chỉ là điểm xuất phát. Dự án cần điều chỉnh theo rủi ro, quy trình và đặc thù doanh nghiệp; Finance, kho, sản xuất hoặc đơn vị có hoạt động 24/7 có thể cần trọng số khác.

### 4.1. Lãnh đạo và ownership tại đơn vị

Kiểm tra:

- Quản lý giải thích được lý do và tác động của ERP đối với đơn vị.
- Có người chịu trách nhiệm readiness và quyết định tại địa phương.
- Đã xác nhận nguồn lực, lịch đào tạo, thời gian thực hành và ca trực.
- Biết cách xử lý phản đối, xung đột ưu tiên và tình huống thiếu người.
- Tham gia review rủi ro và chấp nhận hành động khắc phục thuộc thẩm quyền.

Một email thông báo của ban dự án không thay thế được cam kết và hành động của quản lý đơn vị.

### 4.2. Nhận thức và cam kết thay đổi

Kiểm tra người bị ảnh hưởng có thể:

- Nêu lý do triển khai và lợi ích liên quan tới công việc.
- Mô tả điều gì thay đổi trong vai trò và quy trình.
- Biết thời điểm chuyển đổi và nơi nhận hỗ trợ.
- Nêu được các mối lo ngại chính và cách phản hồi.
- Hiểu trách nhiệm cá nhân khi sử dụng ERP và tuân thủ kiểm soát.

Khảo sát nhận thức nên kết hợp phỏng vấn, pulse survey và trao đổi nhóm. Không nên chỉ dựa vào câu trả lời tự đánh giá tích cực.

### 4.3. Độ bao phủ vai trò và năng lực

Đây là chiều quan trọng hơn attendance. Cần kiểm tra:

- Tất cả vai trò trọng yếu có người được phân công.
- Người dùng hoàn thành bài thực hành theo nhiệm vụ thực tế.
- Approver biết kiểm tra, từ chối, chuyển cấp và xử lý ngoại lệ.
- Người dùng hiểu quyền được cấp và giới hạn dữ liệu.
- Có người thay thế cho vị trí trọng yếu trong kỳ nghỉ/ca đêm.
- Năng lực được xác nhận bằng bài thực hành hoặc quan sát công việc.

Không lấy tỷ lệ hoàn thành khóa học làm bằng chứng duy nhất cho năng lực.

### 4.4. Quy trình và kiểm soát

Kiểm tra:

- SOP/work instruction mới đã được phê duyệt và dễ tìm.
- RACI, quyền phê duyệt, hạn mức và SoD rõ.
- Quy trình ngoại lệ, từ chối, đảo, retry và escalation đã được thực hành.
- Điểm bàn giao giữa các phòng ban được xác định.
- Biểu mẫu, báo cáo và thời hạn xử lý phù hợp với cách vận hành.

### 4.5. Dữ liệu, hệ thống và quyền truy cập

Kiểm tra:

- Master data và dữ liệu mở đầu thuộc phạm vi đơn vị đã được xác nhận.
- Mapping đơn vị, cost center, kho, pháp nhân và tài khoản đúng.
- Người dùng có role và organizational scope đúng.
- Thiết bị, máy in, máy quét, mạng và endpoint hoạt động.
- Interface và báo cáo cần cho quy trình đã kiểm thử.
- Lỗi dữ liệu/quyền còn lại có owner, thời hạn và phương án.

### 4.6. Năng lực hỗ trợ và nguồn lực vận hành

Kiểm tra:

- Có super user/champion cho từng ca hoặc nhóm vai trò.
- Có help desk, support rota và đầu mối liên hệ rõ.
- Có quy trình tạo ticket, phân loại và escalation.
- Người hỗ trợ được đào tạo về lỗi thường gặp và runbook.
- Lịch go-live không thiếu nhân sự vận hành hoặc người phê duyệt.
- Có phương án hỗ trợ tại chỗ/remote phù hợp địa điểm.

### 4.7. Diễn tập, adoption và reinforcement

Kiểm tra:

- Đơn vị đã chạy kịch bản thực tế từ đầu đến cuối.
- Người dùng xử lý được tình huống bình thường và ngoại lệ.
- Có kết quả UAT/rehearsal và các lỗi đã được xử lý.
- Quản lý biết theo dõi chỉ số sử dụng và chất lượng sau go-live.
- Có kế hoạch coaching, nhắc lại, cập nhật SOP và chia sẻ bài học.
- Có cơ chế ghi nhận và xử lý workaround ngoài ERP.

## 5. Thang điểm và cách chấm có bằng chứng

### 5.1. Thang điểm 0–4

| Điểm | Mức độ | Diễn giải |
|---:|---|---|
| 0 | Chưa có bằng chứng | Chưa đánh giá, chưa có dữ liệu hoặc chưa xác minh được. |
| 1 | Chưa sẵn sàng | Có khoảng trống lớn; chưa có người, quy trình hoặc điều kiện cần thiết. |
| 2 | Đang chuẩn bị | Có một phần nhưng còn thiếu, chưa ổn định hoặc chưa được kiểm chứng. |
| 3 | Sẵn sàng | Đáp ứng yêu cầu; có bằng chứng và chỉ còn vấn đề nhỏ đã có kế hoạch. |
| 4 | Đã chứng minh | Đã thực hành thành công, ổn định và có cơ chế duy trì. |

Điểm 0 là “chưa có bằng chứng”, không tự động có nghĩa năng lực bằng không. Tuy nhiên, thiếu bằng chứng ở một điều kiện trọng yếu phải được xem là rủi ro readiness cho đến khi xác minh.

### 5.2. Quy tắc chấm

- Chấm theo bằng chứng quan sát được, không chấm theo cảm nhận chung.
- Chỉ chấm 3 hoặc 4 khi đã có bằng chứng phù hợp.
- Điểm 4 cần thể hiện khả năng thực hiện lặp lại hoặc duy trì, không chỉ một lần demo.
- Điểm 0–2 phải có gap, owner, hành động và hạn hoàn thành.
- Ghi mức tin cậy của bằng chứng: cao, trung bình hoặc thấp.
- Nếu không áp dụng một chiều, phải có lý do và phê duyệt; không tự bỏ chiều để nâng điểm.

### 5.3. Công thức điểm readiness của đơn vị

Với điểm từng chiều \(s_i\) từ 0 đến 4 và trọng số \(w_i\) có tổng bằng 100:

\[
R_{\text{unit}}=\frac{\sum_i w_i\times s_i}{4}
\]

Kết quả là điểm từ 0 đến 100. Công thức này dùng để tổng hợp và so sánh; quyết định go/no-go vẫn cần các điều kiện bắt buộc và đánh giá rủi ro, không dựa duy nhất vào điểm trung bình.

### 5.4. Không để điểm cao che một điều kiện trọng yếu

Một đơn vị có điểm tổng 88 nhưng chưa có quyền truy cập đúng, chưa có người duyệt hoặc chưa kiểm tra dữ liệu mở đầu vẫn chưa thể go-live. Các điều kiện như phân quyền, kiểm soát tài chính, dữ liệu trọng yếu, an toàn vận hành và hỗ trợ ca trực có thể là **hard gate**. Điểm trung bình không được bù cho hard gate chưa đạt.

## 6. Thu thập bằng chứng readiness

### 6.1. Nguồn bằng chứng

| Nguồn | Điều có thể chứng minh | Hạn chế |
|---|---|---|
| Pulse survey | Nhận thức, tự tin, lo ngại và mức cam kết. | Là tự báo cáo; có thể chịu ảnh hưởng tâm lý. |
| Phỏng vấn quản lý | Ownership, nguồn lực và quyết định tại đơn vị. | Cần đối chiếu với hành động thực tế. |
| Bài kiểm tra kiến thức | Hiểu quy tắc và khái niệm. | Không chứng minh làm được giao dịch. |
| Hands-on simulation | Khả năng thực hiện task theo vai trò. | Cần dữ liệu/kịch bản đại diện. |
| UAT/rehearsal result | Khả năng vận hành quy trình và ngoại lệ. | Phụ thuộc phạm vi test và mức đại diện. |
| Role/access report | Quyền và scope đã được cấp. | Cần kiểm tra runtime, không chỉ danh sách assignment. |
| Data quality/reconciliation | Dữ liệu mở đầu và mapping sẵn sàng. | Cần xác nhận đúng phạm vi đơn vị. |
| Support roster/ticket drill | Khả năng hỗ trợ và escalation. | Lịch trực trên giấy chưa chứng minh phản ứng thực tế. |
| Usage/transaction metrics | Adoption và hành vi sau go-live. | Chủ yếu có ý nghĩa sau khi bắt đầu vận hành. |

### 6.2. Tam giác bằng chứng

Với mỗi kết luận quan trọng, nên kết hợp:

1. **Tự đánh giá:** người dùng/quản lý nói họ đã sẵn sàng.
2. **Bằng chứng khách quan:** kết quả test, báo cáo quyền, dữ liệu, lịch hỗ trợ.
3. **Quan sát thực hành:** người dùng thực hiện được nhiệm vụ trong tình huống đại diện.

Nếu ba nguồn mâu thuẫn, cần điều tra và ghi rõ mức tin cậy. Không lấy khảo sát tích cực để phủ nhận kết quả thực hành thất bại.

### 6.3. Độ mới và độ bao phủ

Bằng chứng phải phản ánh trạng thái gần thời điểm go-live. Kết quả thực hành trước một đợt thay đổi role hoặc cấu hình lớn có thể không còn giá trị. Ghi ngày, phiên bản ERP, phiên bản quy trình, population và tỷ lệ bao phủ.

Với vai trò trọng yếu, nên kiểm tra toàn bộ người được phân công hoặc ít nhất xác minh từng vị trí/ca cần có coverage. Với nhóm lớn, có thể lấy mẫu đại diện nhưng phải bao gồm các nhóm rủi ro cao và ghi rõ giới hạn mẫu.

## 7. Đánh giá theo vai trò và mức độ trọng yếu

### 7.1. Không chỉ dùng điểm trung bình toàn đơn vị

Một đơn vị có thể có 90 nhân viên làm được thao tác xem tồn nhưng chỉ có một người duyệt xuất kho và người đó chưa được cấp quyền. Điểm trung bình của 91 người sẽ che khuất rủi ro này.

Phân loại vai trò:

- **Critical:** ảnh hưởng trực tiếp tới tiền, ghi sổ, phát hành, an toàn, dữ liệu trọng yếu hoặc hoạt động không thể dừng.
- **Key:** cần để quy trình vận hành bình thường nhưng có thể có phương án thay thế ngắn hạn.
- **Standard:** tác động thấp hơn, có thể xử lý bằng hỗ trợ hoặc quy trình thay thế đã được duyệt.

### 7.2. Coverage của vai trò trọng yếu

Với từng vai trò critical, kiểm tra:

- Có đủ số người theo ca/địa điểm không?
- Có ít nhất một người thay thế khi vắng mặt không?
- Người được phân công đã đạt bài thực hành chưa?
- Role và scope đúng chưa?
- Workflow approval có thể chạy được không?
- Có đầu mối escalation khi giao dịch bị chặn không?

Một vai trò critical chưa có người đạt năng lực là hard gate dù phần còn lại của đơn vị đạt điểm cao.

### 7.3. Ma trận role readiness

| Vai trò | Số người cần | Đã phân công | Đạt thực hành | Có backup | Kết luận |
|---|---:|---:|---:|---:|---|
| Warehouse Receiver | 12 | 12 | 11 | Có | Cần bổ sung 1 người chưa đạt. |
| Warehouse Supervisor | 2 | 2 | 2 | Có | Đạt. |
| Inventory Controller | 1 | 1 | 1 | Chưa | Cần phương án thay thế. |

Không được dùng “đã tham dự lớp” thay cho cột “đạt thực hành”.

## 8. Đánh giá readiness quy trình và điểm bàn giao liên phòng ban

Readiness theo đơn vị phải xem xét cả các bên mà đơn vị phụ thuộc:

- Kho phụ thuộc mua hàng để nhận PO và phụ thuộc kế toán để xử lý chênh lệch.
- AP phụ thuộc mua hàng/kho để có PO và GR khớp hóa đơn.
- Sales phụ thuộc kho để xác nhận tồn và giao hàng.
- Sản xuất phụ thuộc kế hoạch, kho nguyên liệu, bảo trì và chất lượng.
- HR/payroll phụ thuộc quản lý đơn vị, chấm công, Finance và ngân hàng.

Với mỗi điểm bàn giao, xác định:

1. Đơn vị gửi và đơn vị nhận.
2. Dữ liệu/chứng từ phải chuyển.
3. Thời điểm và SLA.
4. Người chịu trách nhiệm khi thiếu/sai.
5. Quy trình từ chối, sửa, retry hoặc escalation.
6. Bằng chứng hai bên xác nhận.

Một đơn vị có thể sẵn sàng nội bộ nhưng chưa sẵn sàng nếu đơn vị phụ thuộc chưa đáp ứng. Báo cáo readiness cần thể hiện dependency và owner ở cả hai phía.

## 9. Quy trình đánh giá readiness theo từng đợt

### 9.1. Xác định baseline

Trước đào tạo và trước thay đổi lớn, ghi nhận mức hiện tại:

- Năng lực và quy trình đang dùng.
- Lo ngại, mức hiểu biết và thái độ với thay đổi.
- Mức trưởng thành dữ liệu và công cụ.
- Nhân lực, ca làm và mô hình hỗ trợ.
- Các rủi ro vận hành đang tồn tại.

Baseline giúp phân biệt gap có từ trước với gap do thiết kế/triển khai ERP tạo ra.

### 9.2. Đánh giá theo mốc dự án

| Mốc | Trọng tâm |
|---|---|
| Sau impact assessment | Ai bị ảnh hưởng, thay đổi gì và mức độ tác động. |
| Sau thiết kế quy trình | Quản lý và người dùng hiểu vai trò, quyết định và gap chưa. |
| Trước SIT/UAT | Dữ liệu, role, tài liệu và nhóm test đã sẵn sàng chưa. |
| Khoảng 4 tuần trước go-live | Năng lực thực hành, role coverage, hỗ trợ và rủi ro còn lại. |
| Khoảng 1 tuần trước go-live | Hard gate, ca trực, dữ liệu, quyền, rehearsal và quyết định go/no-go. |
| Trong hypercare | Khả năng vận hành thực tế, adoption, ticket và nhu cầu coaching. |

Các mốc là gợi ý; dự án cần điều chỉnh theo wave và thời gian rollout.

### 9.3. Chu trình đánh giá

1. Chốt danh sách đơn vị và nhóm vai trò.
2. Xác định tiêu chí và trọng số theo rủi ro.
3. Thu thập survey, phỏng vấn, test result và dữ liệu hệ thống.
4. Chấm điểm theo chiều và ghi mức tin cậy.
5. Xác minh hard gate và vai trò critical.
6. Họp với quản lý/process owner để xác nhận gap.
7. Lập action plan, owner và hạn hoàn thành.
8. Đánh giá lại sau khắc phục.
9. Tổng hợp dashboard và đề xuất go/conditional/no-go.

## 10. Cách tính điểm và quyết định ở cấp chương trình

### 10.1. Điểm đơn vị

Mỗi đơn vị có điểm riêng theo công thức ở phần 5. Không gộp dữ liệu của các đơn vị trước khi chấm, vì việc gộp có thể làm mất điểm yếu tại một địa điểm hoặc một ca.

### 10.2. Tổng hợp chương trình

Nếu cần một chỉ số chương trình, có thể tính trung bình có trọng số theo mức độ quan trọng hoặc quy mô người bị ảnh hưởng:

\[
R_{\text{program}}=
\frac{\sum_j a_j\times R_j}{\sum_j a_j}
\]

Trong đó \(R_j\) là điểm readiness đơn vị và \(a_j\) là trọng số được phê duyệt. Chỉ số này phục vụ theo dõi xu hướng; không thay thế quyết định của từng đơn vị.

Không để một đơn vị văn phòng lớn có điểm cao bù cho kho, nhà máy hoặc chi nhánh trọng yếu chưa sẵn sàng. Dashboard phải hiển thị điểm từng đơn vị, vai trò critical, hard gate và rủi ro mở.

### 10.3. Ngưỡng tham khảo

| Điểm | Nhãn | Cách xử lý |
|---:|---|---|
| 85–100 | Ready | Có thể đề xuất go nếu hard gate và vai trò critical đều đạt. |
| 70–84 | Conditionally ready | Chỉ xem xét go có điều kiện khi không còn hard blocker; gap phải có owner, deadline và phương án dự phòng được duyệt. |
| Dưới 70 | Not ready | Không đề xuất go-live cho đơn vị; cần khắc phục và đánh giá lại. |

Ngưỡng là ví dụ quản trị, phải được ban chỉ đạo và owner phê duyệt. Một hard gate chưa đạt có thể dẫn đến no-go dù điểm lớn hơn 85.

### 10.4. Hard gate

Ví dụ hard gate:

- Vai trò critical chưa có người được phân công và xác nhận năng lực.
- Quyền hoặc organizational scope sai có thể gây giao dịch trái phép.
- Dữ liệu mở đầu trọng yếu chưa đối soát.
- Quy trình ghi sổ, thanh toán, xuất hàng hoặc an toàn vận hành chưa được xác nhận.
- Thiết bị/interface thiết yếu không hoạt động.
- Không có hỗ trợ trong khung giờ vận hành.
- Chưa có rollback/contingency cho rủi ro không thể chấp nhận.

Hard gate phải được định nghĩa trước khi chấm, không tạo sau để hợp thức hóa một quyết định đã có.

## 11. Kế hoạch khắc phục readiness gap

### 11.1. Phân loại gap

- **People:** thiếu năng lực, nhân sự hoặc backup.
- **Leadership:** thiếu quyết định, ownership hoặc thời gian hỗ trợ.
- **Process:** SOP, workflow, hạn mức hoặc ngoại lệ chưa rõ.
- **Data:** master data, mapping, open transaction hoặc reconciliation chưa đạt.
- **Technology:** role, thiết bị, endpoint, báo cáo hoặc hiệu năng chưa sẵn sàng.
- **Support:** thiếu super user, help desk, lịch trực hoặc escalation.
- **Adoption:** người dùng còn workaround, chưa thực hành hoặc chưa tin tưởng quy trình mới.

### 11.2. Action register

| Trường | Nội dung |
|---|---|
| Gap ID | Mã duy nhất. |
| Unit/role | Đơn vị và nhóm vai trò bị ảnh hưởng. |
| Dimension | Chiều readiness liên quan. |
| Evidence | Bằng chứng và mức độ ảnh hưởng. |
| Risk/severity | Mức nghiêm trọng và khả năng xảy ra. |
| Action | Hành động khắc phục cụ thể. |
| Owner | Người chịu trách nhiệm. |
| Due date | Hạn hoàn thành trước mốc cần thiết. |
| Dependency | Nhóm/đơn vị phụ thuộc. |
| Retest evidence | Bằng chứng xác minh sau khắc phục. |
| Decision | Close, accept with mitigation hoặc escalate. |

### 11.3. Ưu tiên hành động

Ưu tiên theo rủi ro vận hành, thời gian xử lý và dependency. Ví dụ, thiếu quyền của người duyệt thanh toán cần được xử lý trước một buổi truyền thông bổ sung. Một gap về tài liệu có thể khắc phục bằng hướng dẫn nhanh; thiếu người vận hành ca đêm có thể cần đổi lịch go-live hoặc bố trí hỗ trợ tại chỗ.

Không đóng gap chỉ vì đã tổ chức thêm lớp đào tạo. Phải kiểm tra lại năng lực hoặc điều kiện thực tế đã thiếu.

## 12. Quản trị, trách nhiệm và quyết định go/no-go

| Vai trò | Trách nhiệm |
|---|---|
| Change Manager | Phương pháp readiness, khảo sát, tổng hợp, action register và dashboard. |
| Unit Manager | Xác nhận population, vai trò, nguồn lực, gap và mức sẵn sàng tại đơn vị. |
| Process Owner | Xác nhận quy trình, kiểm soát, ngoại lệ và tiêu chí nghiệp vụ. |
| Training Lead | Kế hoạch đào tạo, bài thực hành và kết quả năng lực. |
| Data Owner | Chất lượng dữ liệu, mapping, open item và sign-off. |
| IT/Security/Integration | Quyền, thiết bị, interface, môi trường và hỗ trợ kỹ thuật. |
| Super User/Champion | Hỗ trợ đồng nghiệp, thu thập vấn đề và coaching tại đơn vị. |
| PMO/Cutover Lead | Dependency, lịch cutover, hard gate và điều phối quyết định. |
| Steering Committee | Chấp nhận rủi ro thuộc thẩm quyền và quyết định go/conditional/no-go. |

Quyết định go-live cần dựa trên readiness theo đơn vị và rủi ro tổng thể. Nếu một đơn vị trọng yếu chưa sẵn sàng, cần xem xét hoãn wave, giới hạn phạm vi, dùng phương án vận hành thay thế đã kiểm chứng hoặc bổ sung hỗ trợ. Không nên che rủi ro bằng một điểm trung bình toàn chương trình.

## 13. Theo dõi adoption sau go-live

Readiness là đánh giá trước và trong chuyển đổi; adoption được đo sau khi người dùng bắt đầu vận hành. Theo dõi:

- Tỷ lệ giao dịch được thực hiện trên ERP theo quy trình chuẩn.
- Tỷ lệ hoàn thành task đúng ngay lần đầu.
- Tỷ lệ lỗi, giao dịch bị trả lại và dữ liệu phải sửa.
- Số workaround ngoài hệ thống hoặc bảng tính song song.
- Thời gian xử lý và tồn đọng giao dịch.
- Ticket theo đơn vị, vai trò, ca và loại vấn đề.
- Tỷ lệ sử dụng đúng role và mức độ phụ thuộc super user.
- Kết quả kiểm soát, đối soát và audit.

Phân tích theo đơn vị giúp nhận ra nơi adoption chậm. Một đơn vị có thể đạt readiness trước go-live nhưng gặp vấn đề khi tải thực tế tăng; cần coaching, cải thiện quy trình hoặc bổ sung năng lực hỗ trợ.

### 13.1. Reinforcement

Sau go-live:

- Quản lý xem dashboard adoption theo đơn vị.
- Super user tổ chức coaching tại công việc.
- Cập nhật FAQ, SOP và hướng dẫn theo lỗi thực tế.
- Ghi nhận cải tiến và phản hồi người dùng.
- Rà soát workaround và kiểm soát việc quay lại quy trình cũ.
- Đánh giá lại readiness/adoption khi có wave, module hoặc vai trò mới.

## 14. Ví dụ thực hành: readiness của ba đơn vị

**Dữ liệu dưới đây là ví dụ minh họa**, không phải kết quả khảo sát của doanh nghiệp cụ thể. Dùng bảy chiều và trọng số ở phần 4.

### 14.1. Điểm theo chiều

| Chiều | Trọng số | Kho miền Bắc | Tài chính AP | Chi nhánh bán hàng |
|---|---:|---:|---:|---:|
| Lãnh đạo/ownership | 10% | 4 | 4 | 3 |
| Nhận thức/cam kết | 10% | 3 | 4 | 3 |
| Vai trò/năng lực | 20% | 3 | 4 | 2 |
| Quy trình/kiểm soát | 15% | 3 | 3 | 3 |
| Dữ liệu/hệ thống/quyền | 20% | 3 | 4 | 2 |
| Hỗ trợ/nguồn lực | 10% | 2 | 3 | 2 |
| Diễn tập/reinforcement | 15% | 3 | 3 | 2 |

### 14.2. Tính điểm

**Kho miền Bắc:**

\[
R=\frac{10(4)+10(3)+20(3)+15(3)+20(3)+10(2)+15(3)}{4}
=75
\]

**Tài chính AP:**

\[
R=\frac{10(4)+10(4)+20(4)+15(3)+20(4)+10(3)+15(3)}{4}
=90
\]

**Chi nhánh bán hàng:**

\[
R=\frac{10(3)+10(3)+20(2)+15(3)+20(2)+10(2)+15(2)}{4}
=58{,}75
\]

### 14.3. Quyết định theo đơn vị

| Đơn vị | Điểm | Nhãn tham khảo | Hành động |
|---|---:|---|---|
| Kho miền Bắc | 75 | Conditionally ready | Bổ sung backup cho ca, kiểm tra lịch hỗ trợ và chạy lại bài thực hành vai trò trọng yếu trước cutover. |
| Tài chính AP | 90 | Ready | Có thể đề xuất go nếu hard gate tài chính, quyền và dữ liệu đều đạt. |
| Chi nhánh bán hàng | 58,75 | Not ready | Chưa đề xuất go-live; khắc phục năng lực, quyền/dữ liệu và diễn tập lại. |

Trung bình đơn giản của ba điểm là khoảng 74,58. Con số này không làm cho chi nhánh bán hàng trở nên sẵn sàng. Quyết định chương trình phải xem từng đơn vị và mức trọng yếu; nếu chi nhánh thuộc wave bắt buộc hoặc ảnh hưởng quy trình trọng yếu, phải xử lý gap hoặc điều chỉnh phạm vi triển khai.

### 14.4. Kết luận từ ví dụ

- Tài chính AP có điểm cao nhưng vẫn cần kiểm tra hard gate.
- Kho miền Bắc cần xử lý năng lực backup và hỗ trợ theo ca; điểm 75 không tự động đồng nghĩa go.
- Chi nhánh bán hàng cần kế hoạch khắc phục trước khi tham gia wave.
- Báo cáo readiness cần nêu rõ chiều yếu, owner, deadline và bằng chứng retest, không chỉ tô màu xanh/vàng/đỏ.

## 15. Mẫu báo cáo readiness theo đơn vị

Một báo cáo tối thiểu nên có:

| Trường | Nội dung |
|---|---|
| Unit ID/name | Mã và tên đơn vị. |
| Wave/go-live date | Đợt và ngày dự kiến. |
| Impacted population | Số người và nhóm vai trò bị ảnh hưởng. |
| Critical roles | Coverage, năng lực và backup. |
| Dimension scores | Điểm bảy chiều và trọng số. |
| Overall readiness | Điểm 0–100 và nhãn. |
| Evidence confidence | Cao/trung bình/thấp, độ mới và độ bao phủ. |
| Hard gates | Đạt/chưa đạt, bằng chứng và owner. |
| Open risks/gaps | Mức rủi ro, tác động và dependency. |
| Actions | Owner, due date, retest và trạng thái. |
| Recommendation | Go, conditional go hoặc no-go. |
| Sign-off | Unit Manager, Process Owner, Change Manager và cấp quyết định. |

Dashboard cấp chương trình nên có heatmap theo đơn vị và chiều readiness, danh sách hard gate, vai trò critical chưa đạt, gap quá hạn và xu hướng qua các lần đánh giá.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng attendance làm readiness. | Không biết người dùng có làm được việc hay không. | Đánh giá thực hành và điều kiện vận hành. |
| Gộp mọi phòng ban/ca thành một điểm. | Che khuất đơn vị hoặc nhóm rủi ro cao. | Phân rã theo quy trình, vai trò, địa điểm và ca. |
| Chỉ khảo sát người quản lý. | Thiếu tiếng nói người trực tiếp làm việc. | Kết hợp survey, phỏng vấn, test và quan sát. |
| Chỉ lấy điểm trung bình. | Một vai trò critical chưa sẵn sàng bị che lấp. | Đặt hard gate và đo role coverage. |
| Chấm 3/4 không có bằng chứng. | Readiness bị thổi phồng. | Dùng rubric có neo điểm và evidence confidence. |
| Đánh giá một lần quá sớm. | Kết quả lỗi thời trước cutover. | Đánh giá theo nhiều mốc và cập nhật sau thay đổi. |
| Đóng gap sau khi tổ chức thêm lớp học. | Năng lực/điều kiện thực tế chưa được xác minh. | Retest task hoặc xác nhận điều kiện đã khắc phục. |
| Để điểm đơn vị lớn bù điểm đơn vị nhỏ. | Wave có thể chứa đơn vị chưa sẵn sàng. | Quyết định theo từng đơn vị và mức trọng yếu. |
| Không theo dõi sau go-live. | Không nhận ra adoption yếu và workaround. | Duy trì dashboard, coaching và reinforcement. |

## 17. Checklist đánh giá mức sẵn sàng theo đơn vị

### Đơn vị và population

- [ ] Đơn vị đánh giá phản ánh cách vận hành, địa điểm và ca làm việc.
- [ ] Có danh sách người bị ảnh hưởng và nhóm vai trò.
- [ ] Vai trò critical, người thay thế và người phê duyệt đã được xác định.
- [ ] Có dependency với đơn vị/phòng ban khác.

### Bằng chứng và chấm điểm

- [ ] Có tiêu chí và trọng số theo rủi ro.
- [ ] Đánh giá đủ bảy chiều readiness.
- [ ] Attendance được tách khỏi năng lực thực hành.
- [ ] Có survey, phỏng vấn, test, dữ liệu và quan sát phù hợp.
- [ ] Bằng chứng có ngày, version, population và mức tin cậy.
- [ ] Hard gate được kiểm tra riêng, không bị điểm trung bình bù trừ.

### Khắc phục và quyết định

- [ ] Mỗi gap có owner, action, deadline và retest evidence.
- [ ] Vai trò critical có đủ người đạt năng lực và backup.
- [ ] Quy trình, dữ liệu, quyền, thiết bị và support đã sẵn sàng.
- [ ] Điểm và nhãn readiness được cập nhật theo từng mốc.
- [ ] Unit Manager và Process Owner xác nhận.
- [ ] Steering/Cutover authority quyết định go/conditional/no-go theo rủi ro.

### Sau go-live

- [ ] Có dashboard adoption theo đơn vị và vai trò.
- [ ] Theo dõi giao dịch đúng quy trình, lỗi, workaround và ticket.
- [ ] Có super user, coaching và reinforcement.
- [ ] Rủi ro mới được đưa vào action register và đánh giá lại.

**Kết quả cần đạt:** readiness ERP phải phản ánh khả năng vận hành thực tế của từng đơn vị và nhóm vai trò tại thời điểm chuyển đổi. Điểm số cần dựa trên bằng chứng về lãnh đạo, nhận thức, năng lực, quy trình, dữ liệu/hệ thống, hỗ trợ và diễn tập; attendance chỉ là một chỉ số đầu vào. Quyết định go-live phải xét hard gate, vai trò trọng yếu và rủi ro tại từng đơn vị, sau đó tiếp tục theo dõi adoption và củng cố thay đổi trong giai đoạn vận hành.
