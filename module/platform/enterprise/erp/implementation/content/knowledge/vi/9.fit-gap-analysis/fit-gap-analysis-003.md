# Đánh giá mức bắt buộc, tần suất và tác động của từng gap

## 1. Vì sao phải đánh giá gap theo ba chiều?

Trong triển khai ERP, **fit-gap analysis** là hoạt động đối chiếu quy trình và yêu cầu mục tiêu của doanh nghiệp với khả năng đáp ứng thực tế của giải pháp ở **phiên bản và cấu hình đang xem xét**. Một yêu cầu có thể được đáp ứng hoàn toàn bằng chức năng chuẩn (*fit*), đáp ứng sau khi cấu hình, cần thay đổi quy trình, cần tích hợp, cần phát triển bổ sung hoặc chưa có phương án khả thi. Phần chênh lệch giữa yêu cầu đã thống nhất và cách giải pháp đáp ứng là **gap** cần được phân tích, quyết định và theo dõi.

Trong dịch vụ **ERP_IMPLEMENTATION**, fit-gap ảnh hưởng trực tiếp đến lựa chọn giải pháp, ngân sách, thiết kế quy trình, cấu hình/tùy biến, tích hợp, phân quyền, di chuyển dữ liệu, đối soát, kiểm thử liên phòng ban, cutover và hỗ trợ vận hành. Nếu ưu tiên gap chỉ bằng nhận xét “quan trọng” hoặc “dễ sửa”, nhóm triển khai có thể dành nhiều nguồn lực cho giao diện trong khi bỏ sót một điểm kiểm soát tín dụng hoặc đối soát công nợ.

**Ba câu hỏi cần được trả lời riêng cho từng gap:**

1. **Mức bắt buộc (mandatory/criticality):** Vì sao yêu cầu phải được đáp ứng? Có ràng buộc pháp lý, hợp đồng, kiểm soát, nghiệp vụ cốt lõi hoặc cam kết đã được phê duyệt không?
2. **Tần suất (frequency/exposure):** Tình huống cần chức năng này xuất hiện bao nhiêu lần trong một khoảng thời gian và phạm vi xác định? Đo theo đơn hàng, chứng từ, giao dịch hay sự kiện nào?
3. **Tác động (impact/severity):** Nếu gap không được giải quyết hoặc biện pháp thay thế thất bại, hệ quả đến tiền, thời gian, dữ liệu, an toàn, tuân thủ, khách hàng và vận hành nghiêm trọng đến đâu?

Ba chiều này **không thể thay thế nhau**. Một giao dịch hiếm gặp vẫn có thể là yêu cầu bắt buộc vì liên quan đến tuân thủ hoặc an toàn dữ liệu. Ngược lại, một thao tác xuất hiện hàng nghìn lần mỗi tháng có thể chỉ gây bất tiện nhỏ nhưng có tiềm năng cải thiện năng suất. **Số điểm cao không tự tạo quyền bỏ qua yêu cầu bắt buộc**, và nhãn “bắt buộc” cũng không thay thế việc kiểm tra nguồn chứng cứ và người có quyền xác nhận.

Sau bài học, người học có thể:

- Lập danh mục gap có ID, baseline, điều kiện tái hiện và chứng cứ rõ ràng.
- Xác định mức bắt buộc dựa trên ràng buộc thực sự, phân biệt với sở thích cá nhân.
- Đo tần suất theo đơn vị, thời gian, mẫu số và kịch bản cao điểm phù hợp.
- Đánh giá tác động đa chiều, dùng thang điểm nhất quán và không làm mờ rủi ro nghiêm trọng bằng trung bình.
- Ưu tiên phương án xử lý, gắn người quyết định, thay đổi phạm vi, tiêu chí nghiệm thu và rủi ro còn lại.

## 2. Trước khi chấm điểm: xác định đúng một gap

Một dòng gap phải mô tả **yêu cầu mục tiêu cụ thể** và **chênh lệch đã quan sát hoặc được xác minh**. Không nên dùng tên tính năng hoặc lời phàn nàn chung làm một gap hoàn chỉnh.

| Mô tả mơ hồ | Mô tả có thể đánh giá |
|---|---|
| “ERP không đủ linh hoạt.” | Khi đơn vượt hạn mức khách hàng, hệ thống thử nghiệm vẫn cho phép giải phóng hàng mà không yêu cầu người có quyền duyệt theo chính sách tín dụng đã chốt. |
| “Tích hợp chậm.” | Sau khi CRM gửi lại cùng mã yêu cầu do timeout, môi trường tích hợp tạo thêm một đơn bán thay vì trả về trạng thái của đơn đã nhận. |
| “Chuyển đổi dữ liệu khó.” | Bản mapping khách hàng hiện không xác định quy tắc xử lý hai hồ sơ có cùng mã đăng ký nhưng khác tài khoản thanh toán. |
| “Hóa đơn thiếu tiện ích.” | Người dùng phải thao tác thủ công sáu phút cho mỗi nhóm giao nhiều chuyến khi cần lập một hóa đơn tổng hợp, thay vì hai phút theo phương án đích đã thiết kế. |

### Điều kiện để một phát hiện được đưa vào gap register

Một gap cần trả lời đủ:

1. **Yêu cầu được duyệt là gì?** Có mã requirement, chủ sở hữu và lý do nghiệp vụ.
2. **Baseline kiểm tra là gì?** Phân hệ, phiên bản, edition, license, cấu hình, quyền và tích hợp của giải pháp.
3. **Tái hiện bằng cách nào?** Bộ dữ liệu, bước thao tác, trạng thái đầu vào và kết quả mong đợi.
4. **Đã quan sát điều gì?** Ảnh chụp, log, chứng từ, báo cáo hoặc kết quả demo; ngày thực hiện.
5. **Cần xác minh điều gì trước khi kết luận?** Có thể chưa bật chức năng, thiếu quyền, dữ liệu chưa đủ, cấu hình sai hoặc đối tác chưa triển khai xong.

**Không đồng nhất gap với defect.** Một lỗi lập trình khiến tính năng đã cam kết chạy sai là *defect* cần sửa theo cơ chế chất lượng. Một yêu cầu mới ngoài baseline là *change request* cần xét thay đổi phạm vi. Một tính năng hiện có nhưng chưa cấu hình có thể là **fit with configuration**, chứ chưa chắc là gap cần tùy biến. Cần phân loại đúng để tránh tính phí hai lần hoặc đánh giá sai sản phẩm.

| Kết quả so sánh | Cách ghi phù hợp | Điều cần làm |
|---|---|---|
| Chức năng chuẩn đáp ứng yêu cầu | **Fit** | Chỉ rõ cấu hình và test case chứng minh. |
| Đáp ứng sau cấu hình hoặc thay quy trình được chấp thuận | **Fit with change/configuration** | Ước tính công, đào tạo, kiểm soát và chạy test. |
| Chưa đáp ứng, cần giải pháp bổ sung | **Gap** | Chấm mức bắt buộc, tần suất, tác động, chọn phương án xử lý. |
| Chưa có đủ quyền/dữ liệu/môi trường để kiểm tra | **Open / Unverified** | Ghi người cung cấp đầu vào; chưa chấm là sản phẩm không đáp ứng. |
| Hành vi khác thiết kế đã duyệt | **Defect** | Liên kết defect ID, kiểm thử sửa lỗi và hồi quy. |
| Nhu cầu mới sau khi khóa phạm vi | **Change request** | Đánh giá chi phí, lịch, TCO và phê duyệt theo thẩm quyền. |

## 3. Chiều thứ nhất: mức bắt buộc của yêu cầu

**Mức bắt buộc** nói về **quyền được phép bỏ qua hoặc trì hoãn**, không nói về số lần tình huống xuất hiện. Để tránh việc mọi bộ phận tự gắn nhãn “Critical”, dùng một hệ phân loại rõ ý nghĩa. Bảng sau là **thang minh họa cho quản trị dự án**, không phải chuẩn bắt buộc của mọi doanh nghiệp:

| Mức | Định nghĩa | Ví dụ | Quy tắc ra quyết định |
|---|---|---|---|
| **B2 – Bắt buộc/cổng chặn** | Yêu cầu có ràng buộc tuân thủ, kiểm soát không thể miễn trừ, điều kiện an toàn hay điều kiện vận hành cốt lõi không có biện pháp thay thế hợp lệ | Không ghi trùng khoản thu; tuân thủ kiểm soát quyền bắt buộc; đối soát số dư quan trọng trước go-live | Phải có giải pháp đáp ứng **hoặc** quyết định ngoại lệ hợp lệ theo quy chế nếu loại ràng buộc cho phép; không được lẳng lặng bỏ qua để đạt điểm tổng. |
| **B1 – Cần thiết cho quy trình mục tiêu** | Yêu cầu quan trọng với chất lượng/năng suất vận hành nhưng có thể tạm xử lý bằng cách khác đã đánh giá và phê duyệt | Hỗ trợ lập một hóa đơn cho nhiều chuyến giao; tự động hóa nhập dữ liệu chủ thường xuyên | Ưu tiên theo tần suất, tác động, chi phí, phụ thuộc; nếu hoãn phải có workaround, người chịu trách nhiệm và ngày xem lại. |
| **B0 – Mong muốn/tối ưu** | Yêu cầu cải thiện trải nghiệm, trình bày hoặc tiện ích mà chưa có ràng buộc trọng yếu | Tùy biến màu sắc email hoặc bố cục màn hình ngoài nhu cầu nghiệp vụ | Có thể đưa vào backlog cải tiến sau go-live; vẫn đánh giá lợi ích so với chi phí. |

### 3.1. Chứng minh vì sao một yêu cầu là B2

Nhãn B2 phải có **nguồn ràng buộc và người xác nhận**, ví dụ:

- Quy định pháp luật hoặc nghĩa vụ báo cáo áp dụng tại nơi triển khai, do bộ phận pháp chế/tuân thủ đánh giá chính xác điều khoản và phạm vi.
- Chính sách kiểm soát nội bộ hoặc phân tách nhiệm vụ (*Segregation of Duties – SoD*) được tổ chức phê duyệt.
- Điều khoản hợp đồng/SLA hoặc cam kết giao dịch cụ thể mà doanh nghiệp không thể vi phạm.
- Tiêu chí chất lượng dữ liệu và nghiệm thu được người có thẩm quyền đặt thành điều kiện go-live.
- Điều kiện an toàn vận hành, bảo vệ dữ liệu hoặc liên tục hoạt động được chủ rủi ro phê duyệt.

**Ví dụ:** yêu cầu không cho nhân viên bán hàng tự gỡ khóa tín dụng có thể là B2 nếu doanh nghiệp đã quy định phân tách phê duyệt hạn mức. Nhưng không nên tuyên bố mọi phương án kiểm soát tín dụng của mọi doanh nghiệp đều có cùng cơ sở pháp lý. Cần trích đúng quy định, phân vai và quyết định áp dụng vào phạm vi dự án.

### 3.2. Ba câu hỏi chống lạm dụng nhãn “bắt buộc”

1. Nếu không đáp ứng đúng cách hiện tại, **mục tiêu kiểm soát** có thể được đáp ứng bằng quy trình/cấu hình tiêu chuẩn khác không?
2. Yêu cầu là **kết quả nghiệp vụ** bắt buộc hay chỉ là **cách thao tác quen thuộc** của hệ thống cũ?
3. Ai có quyền chấp nhận phương án tương đương hoặc ngoại lệ? Quy trình phê duyệt nào phải hoàn tất?

Không gắn B2 cho một yêu cầu chỉ vì người đề xuất là quản lý cấp cao; cũng không hạ B2 thành B1 vì sản phẩm khó tùy biến hoặc lịch dự án quá gấp. **Khả năng triển khai** và **mức bắt buộc** là hai thông tin độc lập.

## 4. Chiều thứ hai: tần suất phát sinh và độ phơi nhiễm

Tần suất cho biết **số cơ hội phát sinh** vấn đề trong một kỳ hoặc phạm vi, từ đó dự báo khối lượng thao tác và mức phơi nhiễm rủi ro. Nó phải có **đơn vị, kỳ đo, mẫu số và nguồn số liệu**.

Ví dụ: “70 lần/tháng” chưa đủ nghĩa nếu không biết đó là 70 đơn hàng, 70 lần hệ thống gửi lại API, 70 chứng từ bị lỗi hay 70 phiên đăng nhập. Hai gap dùng mẫu số khác nhau không nên được so bằng tỷ lệ phần trăm thô.

### 4.1. Ghi đồng thời tần suất tuyệt đối và tỷ lệ trong phạm vi

\[
\text{Tỷ lệ tình huống phát sinh} =
\frac{\text{Số sự kiện thuộc định nghĩa cần đánh giá trong kỳ}}
{\text{Tổng số cơ hội tương ứng trong cùng kỳ}} \times 100\%.
\]

**Ví dụ:** trong tháng có 2.000 đơn đặt hàng và 12 đơn phải xin ngoại lệ tín dụng. Khi đó:

- Tần suất tuyệt đối: **12 đơn/tháng**.
- Tần suất tương đối: **12 / 2.000 = 0,6% đơn**.

Không viết “xác suất bị thất thoát là 0,6%”: 0,6% ở đây chỉ là tỷ lệ đơn kích hoạt **quy trình kiểm soát**, không phải tỷ lệ gian lận hay thiệt hại thực tế. Tương tự, 70 thông điệp API gửi lại trong tháng là **70 lần có nhu cầu xử lý retry**, chưa chứng minh rằng 70 đơn đã bị tạo trùng.

### 4.2. Chuẩn hóa kỳ đo

| Câu hỏi | Quy tắc đo |
|---|---|
| **Đơn vị?** | Số đơn, dòng đơn, lần giao, hóa đơn, lần nhập khách hàng, lần gửi lại API, khoản thanh toán hoặc yêu cầu truy vết. |
| **Kỳ đo?** | Ngày, tuần, tháng, quý; đối với sự kiện hiếm có thể đo cả năm hoặc dùng nhận định chuyên gia có ghi giả định. |
| **Phạm vi?** | Pháp nhân, chi nhánh, kho, thị trường, phân hệ, luồng bán B2B/B2C, kênh giao dịch. |
| **Nguồn?** | Báo cáo vận hành hệ thống cũ, transaction log, ticket, dữ liệu mẫu đã kiểm tra, phỏng vấn có đối chứng. |
| **Biến động?** | Cao điểm tháng/quý, mùa bán hàng, tăng trưởng, thay đổi quy trình, số người dùng mới. |
| **Thiếu dữ liệu?** | Ghi **U – Unknown** kèm kế hoạch đo. Không tự thay giá trị chưa biết bằng 0. |

Nếu doanh nghiệp chỉ có mẫu dữ liệu một tuần mà mùa cao điểm chiếm phần lớn doanh thu, không nhân thẳng lên cả năm rồi coi là dự báo chắc chắn. Cần một **kịch bản thường**, **kịch bản cao điểm** và giải thích giả định về tính đại diện.

### 4.3. Quy đổi tần suất thành mức tham khảo

Để dùng trong ví dụ tính điểm ở phần sau, áp dụng một **thang minh họa F1–F3** sau khi quy về cơ hội/tháng:

| Mức | Số cơ hội phát sinh mỗi tháng | Ghi chú |
|---|---:|---|
| **F1 – Hiếm** | Dưới 1 | Ví dụ một yêu cầu truy vết mỗi quý; không có nghĩa rủi ro thấp. |
| **F2 – Thỉnh thoảng** | Từ 1 đến 50 | Có thể xử lý thủ công nếu kiểm soát và năng lực cho phép. |
| **F3 – Thường xuyên** | Trên 50 | Cần đánh giá tải người dùng, độ trễ tích hợp và mức nhân lực tái diễn. |
| **U – Chưa đủ bằng chứng** | Chưa xác định | Không áp điểm số; lên kế hoạch thu thập dữ liệu. |

**Các ngưỡng này chỉ dùng cho ca minh họa**; dự án khác phải xác nhận theo quy mô. Với 20.000 hóa đơn/ngày, 50 lần/tháng có thể là rất nhỏ; với 15 lần khóa sổ/năm, một lỗi ở kỳ khóa sổ đã đủ nghiêm trọng. Không dùng F1–F3 thay cho đánh giá tác động hay ràng buộc B2.

## 5. Chiều thứ ba: tác động nếu gap chưa được xử lý

**Tác động** cần mô tả hệ quả thực tế của việc không có khả năng mong muốn hoặc của workaround, trên các chiều:

| Chiều tác động | Cần xác minh | Bằng chứng phù hợp |
|---|---|---|
| **Tài chính** | Sai số dư, mất doanh thu, sai giá vốn, phí phạt, thời gian lao động và chi phí vận hành | Đối chiếu AR/AP/GL, hóa đơn, báo cáo sai lệch, công chuẩn theo giờ. |
| **Nghiệp vụ/vận hành** | Đơn bị giữ, giao hàng chậm, phải xử lý thủ công, không đóng kỳ đúng hạn | SLA, số đơn chậm, độ trễ, ticket, số giờ làm lại. |
| **Dữ liệu/chất lượng báo cáo** | Tạo trùng hồ sơ, mất liên kết nguồn–đích, sai lịch sử giao dịch hoặc không truy được bản ghi | Data profiling, mapping, báo cáo dữ liệu nguồn–đích, lineage. |
| **Kiểm soát/tuân thủ** | Bỏ duyệt, xung đột SoD, không đáp ứng nghĩa vụ chứng từ/báo cáo | Chính sách kiểm soát, ma trận quyền, đánh giá pháp chế/tuân thủ, audit trail. |
| **Khách hàng/đối tác** | Gửi sai hóa đơn, giao trễ, sai hạn mức, tranh chấp và mất độ tin cậy | Phản ánh khách hàng, POD, khiếu nại, giá trị nợ tranh chấp. |
| **Tích hợp/an toàn vận hành** | API gửi lại tạo trùng, lệnh thanh toán bị xử lý hai lần, thiếu phục hồi | Log idempotency, thử timeout/retry, báo cáo đối soát, RTO/RPO được duyệt. |
| **Triển khai dài hạn** | Tăng tùy biến, chi phí duy trì, phụ thuộc nhà cung cấp, khó nâng cấp | Phương án kiến trúc, ước tính công nâng cấp, báo giá và TCO. |

Đánh giá **tác động khi rủi ro xảy ra** và **chi phí workaround trong vận hành bình thường** riêng; một gap có thể có cả hai. Không cộng doanh thu có nguy cơ bị giữ lại, doanh thu mất chắc chắn và chi phí xử lý cùng một sự kiện như ba khoản tổn thất độc lập.

### 5.1. Thang mức tác động minh họa I1–I5

| Mức | Diễn giải | Ví dụ |
|---|---|---|
| **I1 – Không đáng kể** | Bất tiện nhỏ, không làm mất thông tin hoặc vi phạm kiểm soát | Khác bố cục email nhưng giao dịch vẫn chính xác. |
| **I2 – Thấp** | Phát sinh thao tác bổ sung cục bộ, dễ phục hồi, không ảnh hưởng quyết định trọng yếu | Điều chỉnh thủ công một trường hiển thị với log đầy đủ. |
| **I3 – Trung bình** | Tăng tải công việc đáng kể, chậm phục vụ hoặc kéo dài đối soát trong một nhóm | Nhiều hóa đơn phải gộp thủ công, mất thêm nhiều giờ/tháng. |
| **I4 – Cao** | Ảnh hưởng nhiều bộ phận, giao hàng, dòng tiền, chất lượng dữ liệu hoặc mốc dự án | Trả hàng không tự cập nhật AR khiến kho và kế toán phải đối chiếu nhiều bước. |
| **I5 – Rất cao/nghiêm trọng** | Có thể vi phạm điều kiện kiểm soát trọng yếu, gây ghi trùng tài chính đáng kể, mất dữ liệu nhạy cảm hoặc gián đoạn quy trình thiết yếu | Retry tạo trùng lệnh chi hoặc hệ thống cho phép bỏ qua kiểm soát bắt buộc. |

**Không mặc định ngưỡng tiền cố định** cho I3, I4, I5: quy mô doanh nghiệp khác nhau. Với các tác động liên quan pháp luật, bảo mật, an toàn và kiểm soát tài chính, chuyên gia có thẩm quyền phải xác nhận ngưỡng và tính trọng yếu.

### 5.2. Chấm theo chiều nghiêm trọng nhất có cơ sở

Một thực hành hữu ích là đánh giá từng chiều tác động rồi chọn **mức cao nhất được chứng minh** làm I tổng:

\[
I = \max(I_{\text{tài chính}}, I_{\text{vận hành}},
I_{\text{dữ liệu}}, I_{\text{kiểm soát}},
I_{\text{khách hàng}}, I_{\text{tích hợp}}).
\]

Cách chọn cực đại tránh lỗi **lấy trung bình** một rủi ro rất nghiêm trọng với nhiều tác động nhỏ rồi hạ mức cảnh báo. Nếu tác động cao mới là giả thuyết, cần gắn nhãn **“ước lượng cần xác minh”**, không tự khẳng định đã xảy ra thiệt hại. Với gap B2, đánh giá này vẫn không thay thế cổng phê duyệt và kiểm soát.

## 6. Phương pháp ưu tiên kết hợp ba chiều

Một dự án có thể sử dụng công thức điểm đơn giản để **sắp thứ tự làm việc**, đồng thời đặt cổng chặn cho B2:

\[
\text{Điểm tham khảo } P = F \times I
\]

Trong đó **F ∈ {1, 2, 3}**, **I ∈ {1, 2, 3, 4, 5}**, nên **P nằm từ 1 đến 15**. Chỉ tính khi có dữ liệu hợp lệ và thang mức đã được phê duyệt. Đây là điểm **sàng lọc**, không phải xác suất rủi ro hoặc mô hình định giá thiệt hại.

| Kết quả minh họa | Cách quản trị |
|---|---|
| **B2 ở bất kỳ P nào** | Đưa vào **danh mục điều kiện bắt buộc**. Xác định giải pháp, bằng chứng đạt và người ký chấp nhận trước cổng liên quan. |
| **B1/B0, P từ 12–15** | Ưu tiên đánh giá phương án và đưa vào kế hoạch thực hiện gần. |
| **B1/B0, P từ 7–11** | Lập phương án, chi phí/giá trị, kiểm tra phụ thuộc rồi xếp lịch. |
| **B1/B0, P từ 1–6** | Có thể theo dõi backlog nếu có workaround và không còn ràng buộc trọng yếu chưa xử lý. |
| **F hoặc I chưa xác định** | Chưa được gán ưu tiên chắc chắn; cần thu bằng chứng và quy định hạn đánh giá. |

**Thứ tự ra quyết định:** xác minh **B**, đánh giá **F** và **I**, tính **P** như tín hiệu tham khảo, sau đó chọn cách xử lý dựa trên giải pháp khả thi, thời hạn, ngân sách và phụ thuộc. Không chọn một phương án kỹ thuật chỉ vì điểm số cao; phải kiểm tra liệu cách xử lý có đạt tiêu chí nghiệp vụ và kiểm soát hay không.

### Ví dụ phản trực giác

Một yêu cầu truy xuất nguồn gốc lô hàng chỉ phát sinh **một lần mỗi quý** (F1) nhưng có nghĩa vụ truy xuất đã được chủ tuân thủ xác nhận (B2) và hậu quả cao nếu thất bại (I5). Khi đó **P = 5**, nhưng gap **vẫn có thể chặn go-live**. Ngược lại, 1.800 email/tháng cần đổi màu thương hiệu (F3, I1) cho **P = 3** và B0; không nên đẩy việc này lên trước kiểm soát nguồn gốc.

## 7. Ví dụ: chấm một danh mục gap của dự án ERP thương mại

Giả sử doanh nghiệp đang triển khai bán hàng – kho – công nợ, có khoảng **2.000 đơn bán/tháng**. Nhóm khảo sát ghi nhận các tình huống sau trong hệ thống nguồn và mẫu thử giải pháp. **Toàn bộ số liệu, phân loại và ngưỡng là giả định học tập**, chưa phải kết luận về một nhà cung cấp cụ thể. Những điểm chưa được chứng minh trên môi trường ERP đích vẫn cần test trước khi xác nhận gap.

| ID / vấn đề cần đánh giá | Cơ hội phát sinh trong kỳ | Mức B | Mức F | Mức I | P = F×I | Lý do và hướng kiểm tra |
|---|---|:---:|:---:|:---:|---:|---|
| **G-01. Không chặn giải phóng hàng khi đơn vượt hạn mức đã duyệt** | 12 yêu cầu ngoại lệ trên 2.000 đơn/tháng (**0,6%**) | **B2** | F2 | I5 | 10 | Quy chế tín dụng yêu cầu duyệt độc lập; kiểm thử user không đủ quyền. |
| **G-02. Retry API có nguy cơ tạo đơn trùng** | 70 thông điệp gửi lại trên 2.000 đơn/tháng (**3,5%**) | **B2** | F3 | I5 | 15 | Tần suất là retry, không phải 70 đơn trùng đã xảy ra; test idempotency và audit log. |
| **G-03. Trả hàng sau lập hóa đơn chưa liên kết tự động với điều chỉnh công nợ** | 18 yêu cầu trả hàng/tháng | **B1** | F2 | I4 | 8 | Kiểm tra RMA, credit note, AR và phân quyền điều chỉnh. |
| **G-04. Lập một hóa đơn từ nhiều lần giao phải thao tác tay** | 400 nhóm giao đủ điều kiện lập hóa đơn/tháng | **B1** | F3 | I3 | 9 | Đo giờ thao tác, rủi ro lập trùng và khả năng cấu hình chuẩn. |
| **G-05. Cập nhật dữ liệu khách hàng phải nhập lại hai hệ thống** | 90 thay đổi hồ sơ/tháng | **B1** | F3 | I3 | 9 | Xác định nguồn dữ liệu chuẩn, API, chất lượng và quy tắc đồng bộ. |
| **G-06. Màu sắc email xác nhận đơn chưa giống nhận diện mong muốn** | 1.800 email/tháng | **B0** | F3 | I1 | 3 | Nhu cầu trình bày, không có tiêu chí kiểm soát hay hợp đồng bắt buộc trong giả định. |
| **G-07. Thiếu đường truy xuất đầy đủ lịch sử lô khi bị yêu cầu** | Một yêu cầu truy xuất/quý, tương đương **0,33 lần/tháng** | **B2** | F1 | I5 | 5 | Giả định có nghĩa vụ truy vết áp dụng; chủ tuân thủ xác nhận phạm vi và bằng chứng. |

**Đọc kết quả đúng cách:**

- G-01, G-02 và G-07 đều **B2**, phải được xử lý theo cổng kiểm soát liên quan, dù P của G-07 chỉ là 5.
- G-04 và G-05 cùng **P = 9** không có nghĩa lợi ích hoặc công triển khai bằng nhau. Cần đo số giờ, lỗi, tích hợp, chi phí vận hành và rủi ro riêng.
- G-06 xuất hiện nhiều nhất nhưng vẫn là **B0/I1**; tần suất cao không biến yêu cầu thẩm mỹ thành điều kiện kế toán hay pháp lý.
- Tần suất G-07 đo theo **yêu cầu truy xuất**, chưa đo được xác suất phát sinh sự cố an toàn; nếu nghĩa vụ yêu cầu truy xuất mọi lô, tiêu chí chấp nhận cần bao phủ đủ dữ liệu, không chỉ thử một sự kiện/quý.
- Các điểm P ở bảng là **thang định tính quy đổi**, không phải kết quả nhân số giao dịch với tiền thiệt hại.

### 7.1. Ưu tiên thực tế không phải thứ tự P từ cao đến thấp

Ví dụ, G-01 (P10) có thể phải được chốt **trước SIT hoặc trước cho phép xuất hàng** vì là kiểm soát tín dụng. G-07 (P5) có thể phải có dữ liệu lot/serial được thiết kế **ngay trước chuyển đổi dữ liệu** vì thiếu nguồn lịch sử sẽ khó khôi phục sau go-live. G-04 (P9) có thể trì hoãn nếu workaround đã được phê duyệt, người vận hành đủ công và không tạo rủi ro không kiểm soát.

**Đầu ra của phiên họp ưu tiên** phải là **quyết định có người phụ trách và hạn**, không chỉ một cột điểm.

## 8. Định lượng tác động của thao tác lặp lại

Với gap gây thêm công thủ công, có thể lập **ước tính tải vận hành**, tách khỏi rủi ro hiếm nhưng nghiêm trọng.

Xét **G-04** với số liệu học tập:

- Có **400 nhóm giao/tháng** cần lập một hóa đơn tổng hợp.
- Cách thủ công hiện tại cần **6 phút/nhóm**.
- Phương án đề xuất giả định giảm còn **2 phút/nhóm**.
- Đơn giá phân bổ để tính tải nhân sự: **180.000 VND/giờ**.
- Khối lượng ổn định 12 tháng/năm; không có chi phí tăng trưởng hay phát sinh khác trong phép tính này.

\[
\begin{aligned}
\text{Giờ thao tác hiện tại/tháng} &= 400 \times 6/60=40\ \text{giờ},\\
\text{Giờ thao tác mục tiêu/tháng} &=400 \times 2/60=13{,}33\ \text{giờ},\\
\text{Giờ có thể giải phóng/tháng} &=400\times(6-2)/60=26{,}67\ \text{giờ},\\
\text{Giá trị giờ công ước tính/tháng} &=
26{,}67 \times 180.000 \approx 4.800.000\ \text{VND}.
\end{aligned}
\]

Tương đương **57.600.000 VND/năm** nếu khối lượng và giả định không đổi. Con số này là **giá trị công suất có thể giải phóng**, không tự động là tiền mặt tiết kiệm. Chỉ ghi tiết kiệm tiền lương hoặc chi phí thuê ngoài khi có bằng chứng nguồn lực thực sự giảm hoặc được điều chuyển tạo giá trị xác định.

Giả sử một phương án cấu hình/tùy biến có **chi phí ban đầu 120 triệu VND** và **bảo trì thêm 12 triệu VND/năm**, xét ba năm sau go-live:

| Khoản so sánh | Phép tính | Giá trị |
|---|---|---:|
| Giá trị công suất có thể giải phóng trong 3 năm | 57,6 × 3 | **172,8 triệu VND** |
| Chi phí phát triển ban đầu và bảo trì 3 năm | 120 + 12 × 3 | **156,0 triệu VND** |
| Chênh lệch đơn giản trước chiết khấu và rủi ro | 172,8 − 156,0 | **16,8 triệu VND** |

**Không kết luận chắc chắn nên làm tùy biến chỉ từ chênh lệch 16,8 triệu.** Cần kiểm tra phí license, nâng cấp, kiểm thử hồi quy, chi phí cơ hội, khả năng tái sử dụng tính năng chuẩn, chất lượng ước tính và liệu doanh nghiệp có thật sự hiện thực hóa công suất giải phóng. Đây là bài toán TCO và lợi ích, khác với việc quyết định một yêu cầu có **bắt buộc** hay không.

### Khi nào phải sử dụng phân tích kịch bản?

Nếu tần suất phụ thuộc sản lượng, so ít nhất:

- **Cơ sở:** 400 nhóm giao/tháng, 4 phút giảm mỗi nhóm.
- **Thấp:** 200 nhóm/tháng, các giả định khác không đổi → **2,4 triệu VND/tháng** giá trị công suất.
- **Cao:** 600 nhóm/tháng → **7,2 triệu VND/tháng** giá trị công suất.

Với chi phí cao hơn, thời gian kiểm thử dài hơn hoặc chức năng tiêu chuẩn thay đổi, phương án ưu tiên có thể khác. Ghi rõ nguồn và độ tin cậy của giả định thay vì chọn duy nhất kết quả thuận lợi nhất.

## 9. Từ điểm gap đến phương án xử lý và quyết định triển khai

Điểm số giúp nêu **vấn đề cần xem trước**, nhưng phương án xử lý phải so **khả năng đạt kết quả và tác động vòng đời**. Với mỗi gap, cân nhắc ít nhất các nhóm sau:

| Phương án | Khi phù hợp | Điểm cần thẩm định |
|---|---|---|
| **Dùng chuẩn ERP (fit)** | Chức năng hiện có đáp ứng mục tiêu nhưng cách thao tác khác hệ thống cũ | Bằng chứng chạy ca nghiệp vụ; hướng dẫn người dùng; phân quyền. |
| **Cấu hình chuẩn** | Có tham số/workflow/báo cáo tiêu chuẩn đáp ứng | Độ ổn định, tác động liên phòng ban, hiệu năng, quyền và test hồi quy. |
| **Chuẩn hóa/thay đổi quy trình** | Yêu cầu chủ yếu xuất phát từ thói quen hoặc thao tác không cần thiết | Chủ quy trình chấp nhận, kiểm soát được giữ, đào tạo và truyền thông thay đổi. |
| **Tích hợp** | Chức năng nằm ở CRM, WMS, ngân hàng, DMS hoặc hệ thống khác | Chủ dữ liệu, mapping, khóa chống trùng, đồng bộ lỗi, giám sát, TCO. |
| **Tùy biến/extension** | Yêu cầu thực sự chưa đáp ứng bởi chuẩn và có lợi ích/điều kiện đủ | Công phát triển, kiểm thử, bảo mật, khả năng nâng cấp, trách nhiệm bảo trì. |
| **Workaround có kiểm soát** | Có thể xử lý tạm mà không vi phạm cổng bắt buộc | Khối lượng, hướng dẫn thao tác, đối soát, phân quyền, thời hạn hết hiệu lực. |
| **Hoãn/loại khỏi phạm vi** | Không bắt buộc hoặc đã có giải pháp thay thế được duyệt | Quyết định của người có quyền, tài liệu backlog, tác động và kế hoạch xem lại. |

Một phương án “có thể thực hiện” còn cần đánh giá các yếu tố sau độc lập với B/F/I: **chi phí triển khai**, **chi phí vận hành dài hạn**, **khả năng thay đổi**, **độ khó tích hợp**, **nguồn lực**, **rủi ro triển khai**, **khả năng nâng cấp** và **ảnh hưởng lịch cutover**.

### Ví dụ chọn hướng giải quyết G-02

Yêu cầu đích: một sự kiện đặt hàng có cùng mã nguồn chỉ tạo **một đơn nghiệp vụ** dù API gửi lại. Nếu giải pháp cung cấp sẵn khóa idempotency hoặc cơ chế loại thông điệp trùng ở tầng tích hợp, có thể cấu hình và SIT để chứng minh. Nếu không, phải thiết kế giải pháp bổ sung với:

1. Mã yêu cầu nguồn duy nhất và phạm vi hiệu lực của khóa.
2. Quy tắc xử lý khi timeout rồi gửi lại, khi hai yêu cầu đến đồng thời và khi sửa nội dung sau tạo.
3. Bằng chứng trước/sau retry: số đơn ERP, mã liên kết, log sự kiện và không tạo chứng từ kho/hóa đơn trùng.
4. Quyền mở khóa hoặc xử lý lỗi, cảnh báo và quy trình hỗ trợ vận hành.

**Điều kiện nghiệm thu** liên quan đến kết quả và log, không quy định bắt buộc phải viết một loại mã nguồn hoặc dùng một middleware cụ thể. Điều này giúp so giải pháp công bằng.

## 10. Tác động chéo giữa các gap và cổng dự án

Một gap có thể ảnh hưởng nhiều đầu ra triển khai. Do đó cần lập **dependency map** để xử lý theo thứ tự:

~~~text
GAP về chính sách quy trình và dữ liệu chuẩn
                  |
                  v
Quyết định to-be + chủ sở hữu + ngưỡng/ngoại lệ
                  |
                  v
Thiết kế ERP / tích hợp / phân quyền / mapping
                  |
                  v
Cấu hình và phát triển → SIT liên hệ thống
                  |
                  v
Di chuyển và đối soát dữ liệu → UAT liên phòng ban
                  |
                  v
Cutover / go-no-go → Hypercare / BAU
~~~

| Loại gap | Tác động phụ thuộc thường gặp | Không nên bỏ qua khi lên lịch |
|---|---|---|
| **G-01 – Tín dụng** | Quy trình xác nhận đơn, quyền duyệt, luồng giữ/giao, dữ liệu công nợ | UAT với user không đủ quyền; đối soát hạn mức và công nợ mở chuyển đổi. |
| **G-02 – Retry tích hợp** | Contract API, khóa chứng từ, hàng đợi, logging, cảnh báo | SIT lỗi mạng/gửi trùng và kiểm tra đối soát kênh bán ↔ ERP. |
| **G-03 – Trả hàng** | Kho, RMA, credit note, AR/GL, thuế theo chính sách | Ca UAT giao–hóa đơn–trả–đối trừ và quyền điều chỉnh. |
| **G-04 – Hóa đơn gộp** | Liên kết nhiều dòng giao với hóa đơn, báo cáo và trách nhiệm billing | Kiểm soát không lập trùng phần đã giao và nhận đúng dữ liệu sau cutover. |
| **G-05 – Khách hàng** | Chủ dữ liệu, CRM–ERP mapping, quy tắc làm sạch và cập nhật đồng bộ | Migration mẫu, dữ liệu trùng, quyền sửa trường nhạy cảm và reconciliation. |
| **G-07 – Truy vết lô** | Lot/batch, vị trí, lịch sử nhập–xuất–trả, dữ liệu từ kho cũ | Kiểm tra truy ngược lô từ giao dịch đến nhập nguồn trước khi khóa dữ liệu. |

**Cổng nghiệm thu:** một gap B2 chưa đóng phải được thể hiện rõ trong báo cáo readiness. Nếu quy chế cho phép giải pháp tạm thời hoặc ngoại lệ, hồ sơ phải có **người có thẩm quyền chấp thuận, điều kiện, thời hạn, kiểm soát bù và mức rủi ro còn lại**. Không dùng trạng thái “UAT đạt 98%” để che một lỗi còn tồn làm hỏng đối soát kế toán hoặc bypass phân quyền bắt buộc.

## 11. Quy trình vận hành fit-gap register

### Bước 1. Thu nhận yêu cầu từ nhiều nguồn

Phỏng vấn chủ quy trình mua–bán–kho–kế toán–IT, theo dõi walkthrough đầu cuối, xem chính sách và báo cáo nguồn, đối chiếu yêu cầu với danh mục phân hệ. Mỗi yêu cầu cần **ID, chủ sở hữu và bằng chứng**; không ghi trùng cùng một yêu cầu với tên khác nhau.

### Bước 2. Chạy thử hành vi chuẩn theo phiên bản và cấu hình

Kiểm tra **happy path và ngoại lệ** trên hệ thống có phiên bản, quyền, dữ liệu và phạm vi thực tế. Lưu log/chứng từ, trạng thái và kết quả. Nếu chưa có môi trường hoặc dữ liệu, đánh dấu **chưa kiểm chứng** và nêu người cung cấp điều kiện.

### Bước 3. Định nghĩa gap thành một câu có thể kiểm thử

Viết **bối cảnh → hành động → kết quả mong đợi → kết quả quan sát → khác biệt**. Nếu có hai nguyên nhân và hai chủ sở hữu khác nhau, tách dòng. Ví dụ, “không đồng bộ khách hàng” có thể tách thành **quy tắc nhận diện dữ liệu trùng** và **cơ chế retry khi API lỗi**.

### Bước 4. Xác minh mức bắt buộc trước

Đính kèm chính sách/quy định/điều khoản hoặc quyết định của chủ quy trình. Người phụ trách pháp chế, kiểm soát, dữ liệu, tài chính hoặc an toàn phải xác nhận phần thuộc thẩm quyền. Nếu không rõ, đánh dấu **chờ xác nhận B** thay vì mặc định B0.

### Bước 5. Đo F và I theo dữ liệu

Ghi kỳ đo, đơn vị, mẫu số, cao điểm, nguồn và độ tin cậy; đánh giá tác động từng chiều và lý do chọn I cao nhất. Dùng **U** nếu chưa biết; lập công việc thu thập và ngày đánh giá lại.

### Bước 6. So phương án và chốt quyết định

Đánh giá cấu hình, đổi quy trình, tích hợp, tùy biến hoặc hoãn. Trình **chi phí dự án, vận hành dài hạn, thời hạn, phụ thuộc và rủi ro**. Giao một người có thẩm quyền quyết định theo quy chế; ghi lý do, các ý kiến tham vấn và giới hạn ngoại lệ.

### Bước 7. Gắn kết quả với triển khai và nghiệm thu

Đưa yêu cầu vào backlog/solution design/CR, liên kết test case, bằng chứng UAT, mapping dữ liệu và cổng go-live. Sau khi xử lý, ghi trạng thái **đã triển khai** và **đã kiểm chứng** riêng; không đóng gap chỉ vì đối tác báo “đã cấu hình xong”.

### Luồng quyết định

~~~mermaid
flowchart TD
  A["Yêu cầu và phiên bản ERP cụ thể"] --> B{"Có đủ bằng chứng so sánh?"}
  B -- "Chưa" --> C["Open: bổ sung dữ liệu, quyền, cấu hình"]
  C --> B
  B -- "Có" --> D{"Đáp ứng đúng kết quả?"}
  D -- "Đạt" --> E["Fit: ghi test và baseline"]
  D -- "Chưa" --> F["Mô tả gap và chứng cứ"]
  F --> G["Xác định B, đo F, đánh giá I"]
  G --> H{"Gap B2?"}
  H -- "Có" --> I["Điều kiện bắt buộc và cổng duyệt"]
  H -- "Không" --> J["Sắp thứ tự với P, lợi ích và nguồn lực"]
  I --> K["Chọn phương án và người phê duyệt"]
  J --> K
  K --> L["Thiết kế / CR / cấu hình / kiểm thử"]
  L --> M{"Đạt tiêu chí chấp nhận?"}
  M -- "Không" --> N["Sửa và kiểm thử lại"]
  N --> M
  M -- "Đạt" --> O["Lưu bằng chứng, đóng gap theo thẩm quyền"]
~~~

## 12. Mẫu bảng gap register dùng trong dự án

Một bảng tổng hợp nên có đủ các trường sau; có thể tách cột thành *requirements*, *gap register*, *decision log* và *test management* nếu công cụ dự án đã hỗ trợ liên kết bằng ID.

| Nhóm trường | Nội dung tối thiểu |
|---|---|
| **Nhận diện** | Gap ID, Requirement ID, tên ngắn, quy trình/phân hệ, công ty/kho/kênh áp dụng. |
| **Baseline** | Phiên bản ERP, module, license, cấu hình, thời điểm đánh giá, môi trường, điều kiện dữ liệu. |
| **Hiện trạng và mục tiêu** | As-is, to-be, bước tái hiện, kết quả mong đợi/thực tế, bằng chứng. |
| **Phân loại** | Fit/config/process change/true gap/defect/CR/chưa kiểm chứng. |
| **Mức bắt buộc B** | B0/B1/B2, nguồn ràng buộc, người xác nhận, điều kiện ngoại lệ. |
| **Tần suất F** | Đơn vị, kỳ, số sự kiện, mẫu số, tỷ lệ, F1/F2/F3/U, nguồn và thời gian đo. |
| **Tác động I** | Tài chính, vận hành, dữ liệu, kiểm soát, khách hàng, tích hợp; mức cao nhất và bằng chứng. |
| **Ưu tiên** | P nếu có, mức cổng bắt buộc, deadline, phụ thuộc và lý do điều chỉnh ưu tiên. |
| **Giải pháp** | Các phương án, lựa chọn đã chốt, effort, chi phí/TCO, workaround, rủi ro còn lại. |
| **Trách nhiệm** | Chủ quy trình/chủ dữ liệu/IT, đối tác chuẩn bị, người quyết định, người kiểm chứng. |
| **Thực hiện** | CR/solution design/story ID, ngày cam kết, test case SIT/UAT, phiên bản đã sửa. |
| **Đóng gap** | Kết quả test, người chấp nhận, ngày đóng, quyết định ngoại lệ và tài liệu bàn giao. |

### Mẫu ghi một gap

~~~text
GAP ID: G-02
Requirement ID: O2C-INT-01
Quy trình: Nhận đơn từ kênh bán sang ERP
Baseline: phiên bản, cấu hình và môi trường tích hợp đã thử
To-be: Một mã yêu cầu nguồn chỉ sinh một đơn nghiệp vụ
Observed: Khi gửi lại cùng mã do timeout có nguy cơ sinh đơn thứ hai
Evidence: message ID, request/response, ERP order ID, test case

B: B2; nguồn: chính sách toàn vẹn giao dịch đã được duyệt
F: 70 retry/2.000 đơn trong tháng = 3,5%; F3
I: I5 khi tạo trùng giao dịch và phát sinh chứng từ sai
P: 3 x 5 = 15; B2 là cổng chặn

Options: Cấu hình khóa yêu cầu / middleware idempotency /
         giải pháp bổ sung được kiểm thử
Owner nghiệp vụ: Chủ quy trình bán hàng
Owner kỹ thuật: Kiến trúc IT / nhóm tích hợp
Reviewer: Chủ dữ liệu, kế toán, an toàn theo phạm vi
Decision approver: Người được ủy quyền cho thiết kế liên quan
Acceptance: Gửi lại và gửi đồng thời cùng khóa vẫn chỉ tạo
            một đơn hợp lệ; log và trạng thái truy được
Tests: SIT-API-01, SIT-API-02, UAT-O2C-xx
Status: Open -> Solution approved -> Implemented -> Verified
~~~

Trong mẫu này, “có nguy cơ” là **điểm cần xác minh** từ hành vi hệ thống thử nghiệm. Nếu retry được xử lý đúng trong cấu hình chuẩn, chuyển kết luận sang **fit có bằng chứng**, không cố duy trì G-02 như một gap thật chỉ vì đã cấp ID.

## 13. Những sai lầm cần tránh

**1. Dùng một thang điểm “quan trọng” cho tất cả.** Điều này trộn yêu cầu bắt buộc với tần suất sử dụng và hậu quả. Tách B/F/I và nêu quy tắc B2 vượt điểm tổng.

**2. Coi tần suất nhỏ đồng nghĩa rủi ro nhỏ.** Yêu cầu truy vết lô, khôi phục dữ liệu hoặc phê duyệt thanh toán có thể ít gặp nhưng rất nghiêm trọng khi phát sinh.

**3. Chấm tần suất bằng cảm nhận mà không có mẫu số.** “Thường xuyên” phải được chuyển thành số giao dịch/kỳ hoặc nêu rõ đây là ước lượng chưa xác minh. Đừng trộn số dòng hàng với số đơn hoặc số API retry với số đơn trùng.

**4. Nhận định hệ thống thiếu tính năng khi môi trường chưa cấu hình.** Thiếu license, quyền, dữ liệu mẫu hoặc cấu hình chưa hoàn tất phải có trạng thái chờ kiểm chứng.

**5. Để người đề xuất tự khẳng định B2 không qua kiểm soát.** Cần người có thẩm quyền xác nhận nguồn ràng buộc. Ngược lại, không để áp lực tiến độ hạ mức yêu cầu bắt buộc.

**6. Tính một khoản thiệt hại hai lần.** Giờ nhân viên xử lý lỗi, tiền thuê dịch vụ ngoài và doanh thu giảm cần được phân loại để tránh cộng trùng cùng tác động.

**7. So phương án chỉ theo chi phí triển khai.** Một tùy biến rẻ lúc xây có thể tốn phí bảo trì và kiểm thử hồi quy nhiều năm; tính TCO và phụ thuộc nhà cung cấp.

**8. Đóng gap ngay khi phần mềm chạy được happy path.** Cần kiểm thử ngoại lệ, phân quyền, tích hợp, lỗi, báo cáo đối soát và trạng thái dữ liệu sau thực thi.

**9. Không cập nhật đánh giá sau thay đổi phạm vi.** Thay đổi số chi nhánh, lưu lượng API hoặc chính sách kế toán có thể làm đổi F, I và cả B; phải lưu phiên bản để có thể truy nguyên.

**10. Biến đánh giá thành bảng xếp hạng cá nhân.** Gap là công cụ quyết định giải pháp và nguồn lực, không phải công cụ trách lỗi phòng ban. Ghi sự kiện và bằng chứng trước, chủ sở hữu và phương án sau.

## 14. Bài tập vận dụng

### Đề bài

Bạn là nhóm fit-gap của một doanh nghiệp đang triển khai ERP cho bán hàng và kho. Trong tháng khảo sát, doanh nghiệp có **2.000 đơn bán**. Dữ liệu giả định cho ba yêu cầu:

| Gap | Mô tả | Bằng chứng tình huống | Tác động đã đánh giá |
|---|---|---|---|
| **A** | Hệ thống chưa chặn người bán tự giải phóng đơn vượt hạn mức theo chính sách đã duyệt | **12 đơn/tháng** phải xét ngoại lệ; chủ tín dụng xác nhận đây là kiểm soát bắt buộc | **I5** |
| **B** | Hóa đơn gộp từ nhiều lượt giao cần thao tác tay | **400 nhóm/tháng**, mỗi nhóm hiện 6 phút; phương án mới còn 2 phút | **I3** |
| **C** | Email xác nhận đơn chưa đúng màu nhận diện mong muốn | **1.800 email/tháng**; không có ràng buộc pháp lý hoặc hợp đồng bắt buộc trong tình huống | **I1** |

Dự án thống nhất thang **B0/B1/B2**, **F1 dưới 1/tháng, F2 từ 1 đến 50/tháng, F3 trên 50/tháng**, và **P = F×I** cho ưu tiên tham khảo.

**Yêu cầu:**

1. Chấm B, F và P cho cả ba gap; giải thích vì sao gap A phải xử lý theo cổng kiểm soát dù không có tần suất cao nhất.
2. Tính tỷ lệ đơn yêu cầu duyệt ngoại lệ tín dụng trong tháng. Giải thích tỷ lệ đó có phải xác suất mất tiền hay không.
3. Với giá công chuẩn **180.000 VND/giờ**, tính số giờ và giá trị công suất có thể giải phóng mỗi tháng của gap B nếu phương án mới thực hiện được.
4. Đối với gap C, đề xuất cách xử lý khi phải ưu tiên nguồn lực cho SIT liên phòng ban.
5. Viết **hai test case** tối thiểu cho gap A, gồm một người có quyền và một người không có quyền. Nêu người cần ký chấp thuận trước khi đóng gap.

### Gợi ý tự đối chiếu

| Gap | B | F | I | P | Giải thích |
|---|:---:|:---:|:---:|---:|---|
| **A** | **B2** | F2 | I5 | **10** | Tần suất 12/tháng nhưng là ràng buộc kiểm soát; không cho tự giải phóng đơn khi chưa được duyệt hợp lệ. |
| **B** | **B1** | F3 | I3 | **9** | Nhu cầu vận hành thường xuyên, có thể so tự động hóa với workaround và TCO. |
| **C** | **B0** | F3 | I1 | **3** | Mong muốn trình bày; có thể đưa sau go-live nếu được phê duyệt. |

Tỷ lệ ngoại lệ tín dụng của A: **12/2.000 × 100 = 0,6% số đơn**. Đây là tỷ lệ đơn cần xử lý qua bước duyệt, không phải xác suất gian lận, mất doanh thu hay nợ xấu.

Gap B giải phóng tối đa theo giả định: **400 × (6−2) / 60 = 26,67 giờ/tháng**; giá trị công suất **26,67 × 180.000 ≈ 4.800.000 VND/tháng**. Đây là ước lượng năng lực, chưa chứng minh dòng tiền tiết kiệm.

Gap C có thể lưu backlog cải tiến kèm người sở hữu, kỳ đánh giá lại và kiểm tra rằng điều chỉnh giao diện không thuộc một cam kết bắt buộc đã bị bỏ sót.

Với gap A, cần thử **người không đủ quyền** cố giải phóng đơn vượt hạn mức và bị chặn/chuyển phê duyệt, và **người có quyền** duyệt ngoại lệ sau khi kiểm tra chính sách, tạo audit log đầy đủ. Chủ quy trình bán hàng và chủ kiểm soát tín dụng được ủy quyền phải chấp nhận hành vi; IT/đối tác cung cấp bằng chứng cấu hình và test, an toàn/kiểm soát được tham vấn khi liên quan.

## 15. Checklist trước khi khóa danh mục fit-gap

- [ ] Mỗi gap có ID, requirement ID, phiên bản cấu hình và bằng chứng; chưa kiểm chứng được đánh dấu rõ.
- [ ] Đã phân biệt **gap thực sự**, fit có cấu hình, defect và CR.
- [ ] B2 có nguồn quy định/chính sách và người đủ thẩm quyền xác nhận; ngoại lệ được kiểm soát đúng quy chế.
- [ ] Tần suất có **đơn vị, kỳ, số lần, mẫu số và phạm vi**; không coi thiếu dữ liệu là bằng 0.
- [ ] Đã xem mùa cao điểm, tăng trưởng, giao dịch hiếm nhưng nghiêm trọng và tác động tại nhiều pháp nhân/kho.
- [ ] Impact xem xét tài chính, vận hành, khách hàng, dữ liệu, kiểm soát và tích hợp; điểm I có lý do và bằng chứng.
- [ ] Điểm P chỉ dùng làm tín hiệu ưu tiên, không ghi đè điều kiện bắt buộc hoặc quyền phê duyệt.
- [ ] Đã đánh giá ít nhất một giải pháp đáp ứng bằng cấu hình/quy trình chuẩn trước khi quyết định tùy biến.
- [ ] Tác động đến ngân sách triển khai, vận hành dài hạn, tích hợp, dữ liệu, phân quyền, SIT/UAT và cutover được ghi rõ.
- [ ] Workaround hoặc quyết định hoãn có người sở hữu, mức rủi ro, thời hạn và điều kiện xem lại.
- [ ] Mỗi gap đã chọn có tiêu chí chấp nhận đo được, test case, người thực hiện và người có quyền chốt.
- [ ] Có cơ chế cập nhật gap register sau thay đổi phạm vi, thay cấu hình, test thất bại hoặc phát hiện mới.

## Kết luận

**Đánh giá gap tốt là đánh giá được quyết định**, không chỉ tạo ra thứ tự điểm số. **Mức bắt buộc** xác định giới hạn có thể chấp nhận và quyền phê duyệt; **tần suất** cho biết tình huống xuất hiện với quy mô nào; **tác động** phản ánh hậu quả nếu yêu cầu không được đáp ứng. Khi gắn cả ba với nguồn bằng chứng, phiên bản giải pháp, chi phí vòng đời, phụ thuộc liên phòng ban và tiêu chí nghiệm thu, doanh nghiệp có thể ưu tiên đúng những thay đổi giúp ERP vận hành an toàn, nhất quán và có thể kiểm chứng từ fit-gap đến go-live.
