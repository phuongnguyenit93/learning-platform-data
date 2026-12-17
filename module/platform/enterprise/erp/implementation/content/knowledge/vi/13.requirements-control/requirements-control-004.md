# Ưu tiên theo giá trị, rủi ro và tính cần thiết cho go-live

## 1. Vì sao không thể ưu tiên yêu cầu chỉ bằng cảm nhận?

Trong dự án ERP, danh sách yêu cầu thường dài hơn nguồn lực, ngân sách và thời gian có thể đáp ứng trước ngày go-live. Bán hàng muốn thêm báo cáo và quy tắc giá; kho muốn quét mã vạch; kế toán cần đối soát số dư; IT cần kiểm soát tích hợp và quyền; ban lãnh đạo muốn có dashboard hợp nhất. Nếu mỗi bộ phận đều đánh dấu mọi yêu cầu là “khẩn cấp”, nhóm dự án không còn cơ sở để quyết định việc nào phải làm trước, việc nào có thể dùng giải pháp tạm và việc nào nên đưa sang giai đoạn sau.

**Ưu tiên yêu cầu** là quyết định có căn cứ về thứ tự, thời điểm và điều kiện thực hiện từng yêu cầu trong phạm vi, năng lực và mục tiêu triển khai đã được phê duyệt. Đối với dịch vụ **ERP_IMPLEMENTATION**, quyết định này phải gắn với lựa chọn giải pháp, fit-gap, thiết kế quy trình, tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban, cutover, nghiệm thu và vận hành sau go-live.

Một yêu cầu nên được đánh giá theo ba câu hỏi độc lập:

1. **Giá trị (Value):** Nếu đáp ứng, yêu cầu tạo lợi ích gì cho doanh nghiệp, người dùng, khách hàng hoặc khả năng quản trị?
2. **Rủi ro (Risk):** Nếu không đáp ứng hoặc trì hoãn, khả năng xảy ra và hậu quả của sai lệch, gián đoạn, mất kiểm soát hay không tuân thủ là gì?
3. **Tính cần thiết cho go-live (Go-live necessity):** Yêu cầu có phải điều kiện để phạm vi ERP đã cam kết vận hành an toàn và liên tục ngay từ ngày chuyển đổi không?

Ba chiều này không thể thay thế nhau. Một yêu cầu có giá trị thương mại cao chưa chắc là điều kiện go-live; một kiểm soát ít sử dụng vẫn có thể là điều kiện bắt buộc; một tiện ích xuất hiện hằng ngày có thể tạo lợi ích nhưng có workaround được duyệt. Điểm tổng hợp hỗ trợ sắp thứ tự, **không được dùng để bù trừ một điều kiện tuân thủ hoặc kiểm soát bắt buộc**.

### Kết quả học tập

Sau bài học, người học có thể:

- Phân loại yêu cầu và xác minh nguồn, chủ sở hữu, phạm vi cùng tiêu chí chấp nhận.
- Đánh giá giá trị bằng lợi ích có thể đo, đối tượng hưởng lợi, thời điểm và độ tin cậy của giả định.
- Đánh giá rủi ro nếu không đáp ứng, phân biệt với rủi ro khi triển khai giải pháp.
- Xác định yêu cầu nào là hard gate, yêu cầu nào cần trước go-live và yêu cầu nào có thể trì hoãn.
- Sử dụng ma trận điểm có trọng số nhưng vẫn giữ nguyên các điều kiện chặn và quyền phê duyệt.
- Lập danh sách ưu tiên, quyết định hoãn/loại bỏ, workaround và traceability đến SIT, UAT, cutover và BAU.

## 2. Xác định đúng yêu cầu trước khi ưu tiên

Không nên chấm điểm một câu như “cần hệ thống linh hoạt hơn” hoặc “báo cáo phải nhanh”. Trước khi đánh giá, yêu cầu cần có **ID, bối cảnh, kết quả mong đợi và điều kiện kiểm chứng**.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Requirement ID** | Là yêu cầu duy nhất nào? | O2C-CR-014 |
| **Nguồn và lý do** | Ai đề xuất, vì sao phát sinh? | Chủ tín dụng; chính sách phê duyệt hạn mức |
| **Chủ sở hữu nghiệp vụ** | Ai chịu trách nhiệm xác nhận nhu cầu và kết quả? | Trưởng bộ phận tín dụng |
| **Phạm vi** | Áp dụng cho pháp nhân, chi nhánh, quy trình, vai trò hay kênh nào? | TM01, đơn bán chịu B2B |
| **Hiện trạng và mục tiêu** | Hiện đang làm thế nào, muốn thay đổi kết quả gì? | Người bán có thể tự giải phóng đơn vượt hạn mức; mục tiêu là bắt buộc duyệt độc lập |
| **Điều kiện và ngoại lệ** | Khi nào áp dụng, trường hợp nào được miễn hoặc chuyển duyệt? | Đơn trả trước có thể theo luồng khác nếu chính sách cho phép |
| **Bằng chứng** | Có quy định, số liệu, ticket, quy trình hoặc dữ liệu mẫu nào? | Chính sách tín dụng, log đơn bị giữ, báo cáo nợ quá hạn |
| **Tiêu chí chấp nhận** | Làm sao biết yêu cầu đã đáp ứng? | User không đủ quyền bị chặn; user có quyền duyệt để lại audit log |
| **Phụ thuộc** | Cần dữ liệu, API, cấu hình, quyết định hay deliverable nào trước? | Master khách hàng, số dư AR, role matrix |

### 2.1. Phân loại yêu cầu để không chấm sai đối tượng

| Loại yêu cầu | Ví dụ ERP | Điểm cần kiểm soát |
|---|---|---|
| **Nghiệp vụ/chức năng** | Xác nhận đơn, giữ tồn, lập hóa đơn, phân bổ tiền | Kịch bản đầu cuối và quy tắc ngoại lệ |
| **Dữ liệu** | Chuyển số dư AR/AP, lô/serial, khách hàng và nhà cung cấp | Chất lượng, mapping, chủ dữ liệu và đối soát |
| **Tích hợp** | CRM → ERP, ERP → WMS, sao kê ngân hàng → AR | ID tham chiếu, retry, chống trùng và giám sát |
| **Kiểm soát/phân quyền** | Phê duyệt hạn mức, SoD, quyền sửa giá và credit note | Chủ kiểm soát, audit trail và thử quyền không hợp lệ |
| **Phi chức năng** | Hiệu năng, sẵn sàng, khôi phục, bảo mật | Điều kiện đo, tải, môi trường và SLA |
| **Báo cáo/quản trị** | Aging, doanh thu theo đơn vị, đối soát AR–GL | Định nghĩa chỉ tiêu, nguồn dữ liệu và thời điểm chốt |
| **Chuyển đổi/vận hành** | Cutover, runbook, hỗ trợ, bàn giao | Readiness, năng lực BAU và điều kiện thoát hypercare |

Một yêu cầu có thể bao gồm nhiều loại. Ví dụ “không tạo trùng đơn khi API retry” vừa là yêu cầu nghiệp vụ, vừa là yêu cầu tích hợp và toàn vẹn dữ liệu. Nếu các phần có chủ sở hữu hoặc tiêu chí khác nhau, tách thành các yêu cầu liên kết thay vì gom thành một dòng khó nghiệm thu.

### 2.2. Phân biệt yêu cầu, gap, defect và change request

- **Requirement:** kết quả hoặc ràng buộc doanh nghiệp đã xác định cần có.
- **Gap:** giải pháp được đánh giá chưa đáp ứng yêu cầu trong phiên bản/cấu hình/phạm vi đang xét.
- **Defect:** chức năng đã cam kết hoặc thiết kế đã duyệt hoạt động sai.
- **Change request (CR):** đề nghị thay đổi baseline đã phê duyệt về phạm vi, quy tắc, lịch hoặc nguồn lực.
- **Assumption/open question:** giả định hoặc vấn đề chưa đủ bằng chứng để kết luận.

Ưu tiên một defect nghiêm trọng để khắc phục là cần thiết, nhưng không nên tính nó như một tính năng mới để so giá trị thương mại. Tương tự, yêu cầu mới ngoài baseline phải đi qua change control; không được tự đưa vào danh sách “bắt buộc go-live” chỉ vì người đề xuất gửi muộn.

## 3. Chiều thứ nhất: đánh giá giá trị của yêu cầu

Giá trị mô tả lợi ích nếu yêu cầu được đáp ứng. Lợi ích có thể đến từ doanh thu, năng suất, chất lượng phục vụ, giảm thao tác, khả năng ra quyết định, kiểm soát dữ liệu hoặc khả năng mở rộng kinh doanh.

### 3.1. Các chiều giá trị cần xem xét

| Chiều giá trị | Câu hỏi đánh giá | Bằng chứng gợi ý |
|---|---|---|
| **Tài chính/doanh thu** | Có tăng doanh thu, biên lợi nhuận, tốc độ thu tiền hoặc giảm chi phí có thể xác minh không? | Dữ liệu bán hàng, chi phí xử lý, dự báo dòng tiền, báo cáo tài chính |
| **Năng suất/vận hành** | Có giảm thời gian xử lý, nhập liệu, đối soát, lỗi lặp hoặc thời gian chờ không? | Time study, ticket, số bước, khối lượng giao dịch |
| **Khách hàng/đối tác** | Có cải thiện giao hàng, độ chính xác hóa đơn, minh bạch trạng thái hoặc thời gian phản hồi không? | SLA, khiếu nại, OTIF, khảo sát có phương pháp |
| **Quản trị/dữ liệu** | Có tăng khả năng truy xuất, báo cáo, dự báo và kiểm soát liên đơn vị không? | Thời gian lập báo cáo, tỷ lệ dữ liệu thiếu, số chênh lệch |
| **Chiến lược/khả năng mở rộng** | Có hỗ trợ mở pháp nhân, kho, kênh hoặc thị trường mới không? | Kế hoạch kinh doanh, lộ trình mở rộng được duyệt |
| **Năng lực kiểm soát** | Có giúp thực hiện chính sách và giảm thao tác phụ thuộc cá nhân không? | Ma trận quyền, audit finding, kết quả thử kiểm soát |

Không cộng một lợi ích nhiều lần ở các chiều khác nhau. Ví dụ, giảm 20 giờ thao tác có thể là lợi ích năng suất; nếu đã quy đổi thành giá trị nhân công thì không cộng thêm toàn bộ giá trị tiền lương lần nữa như một khoản tiết kiệm độc lập.

### 3.2. Thang giá trị V1–V5

Thang sau là **mẫu đánh giá định tính**; dự án phải hiệu chỉnh theo quy mô, mục tiêu và tiêu chí đã được Ban chỉ đạo phê duyệt.

| Mức | Ý nghĩa | Dấu hiệu |
|---|---|---|
| **V1 – Rất thấp** | Lợi ích nhỏ, chủ yếu tiện ích hoặc trình bày | Ít ảnh hưởng thời gian, chi phí hay quyết định |
| **V2 – Thấp** | Cải thiện cục bộ cho một nhóm nhỏ | Có giảm thao tác nhưng ít tác động toàn quy trình |
| **V3 – Trung bình** | Cải thiện đáng kể một quy trình/bộ phận | Giảm thời gian, lỗi hoặc độ trễ có thể đo |
| **V4 – Cao** | Lợi ích rõ ở nhiều bộ phận hoặc nhiều đơn vị | Tăng năng suất, chất lượng dữ liệu hoặc hiệu quả tài chính có căn cứ |
| **V5 – Rất cao** | Tác động trực tiếp đến mục tiêu chiến lược hoặc kết quả kinh doanh trọng yếu | Tạo năng lực mở rộng, cải thiện dòng tiền đáng kể hoặc tháo gỡ nút thắt chính |

### 3.3. Đánh giá độ tin cậy của lợi ích

Điểm V không nên chỉ dựa trên con số lợi ích do người đề xuất tự ước tính. Ghi thêm **mức độ tin cậy**:

- **Đã đo:** có dữ liệu nguồn và phương pháp đo lặp lại.
- **Có căn cứ:** có mẫu, pilot hoặc dữ liệu tương tự nhưng còn giả định.
- **Ước lượng:** chủ yếu dựa trên phỏng vấn/chuyên gia, cần xác minh.

Một yêu cầu có V5 nhưng lợi ích chỉ là ước lượng cần kế hoạch đo, KPI và người chịu trách nhiệm hiện thực hóa lợi ích. Điểm cao không bảo đảm lợi ích sẽ tự xuất hiện sau go-live.

### 3.4. Ví dụ quy đổi năng suất thành giá trị

Một yêu cầu tự động gộp nhiều lần giao hàng vào một hóa đơn được kỳ vọng giảm thao tác:

- **400 nhóm giao hàng/tháng** cần xử lý.
- Quy trình hiện tại mất **6 phút/nhóm**.
- Quy trình mục tiêu mất **2 phút/nhóm**.
- Đơn giá công chuẩn để ước tính là **180.000 VND/giờ**.

\[
\begin{aligned}
\text{Giờ công giải phóng/tháng}
&=400\times(6-2)/60\\
&=26{,}67\text{ giờ/tháng},\\
\text{Giá trị công suất/tháng}
&=26{,}67\times180.000\\
&\approx4.800.000\text{ VND}.
\end{aligned}
\]

Nếu sản lượng ổn định 12 tháng, giá trị công suất ước tính là **57.600.000 VND/năm**. Đây là năng lực có thể giải phóng, chưa chắc là tiền mặt tiết kiệm. Cần xác minh số nhóm thực tế, thời gian thao tác, chi phí triển khai và khả năng sử dụng thời gian được giải phóng cho công việc tạo giá trị.

## 4. Chiều thứ hai: đánh giá rủi ro nếu không đáp ứng

Rủi ro ở chiều này là **rủi ro còn lại nếu yêu cầu không được thực hiện hoặc bị trì hoãn**. Cần đánh giá khả năng xảy ra và hậu quả trong phạm vi, thời gian và biện pháp kiểm soát thực tế.

### 4.1. Các nhóm rủi ro

| Nhóm | Ví dụ ERP | Điều cần đánh giá |
|---|---|---|
| **Tuân thủ/pháp lý** | Thiếu chứng từ, báo cáo hoặc kiểm soát bắt buộc | Phạm vi quy định, ngày hiệu lực, người có thẩm quyền xác nhận |
| **Tài chính/kế toán** | Ghi trùng doanh thu, AR/AP sai, không đối soát được số dư | Giá trị, tần suất, khả năng phát hiện và sửa |
| **Vận hành/liên tục** | Không thể giao hàng, nhận hàng, đóng kỳ hoặc xử lý thanh toán | Phạm vi gián đoạn, thời gian phục hồi, mùa cao điểm |
| **Dữ liệu** | Mất liên kết chứng từ, trùng master, thiếu lịch sử lô | Khả năng khôi phục, truy nguyên và tác động quyết định |
| **Bảo mật/phân quyền** | User vượt quyền, không có audit trail, lộ dữ liệu | Loại dữ liệu, phạm vi truy cập, khả năng phát hiện và ứng phó |
| **Khách hàng/đối tác** | Giao sai, lập hóa đơn sai, chậm xử lý khiếu nại | Số khách, nghĩa vụ dịch vụ, tổn hại uy tín |
| **Tích hợp** | Retry tạo trùng, message mất hoặc trạng thái hai hệ thống lệch | Tính toàn vẹn, độ trễ, hàng đợi lỗi và khả năng đối soát |

### 4.2. Đánh giá khả năng xảy ra và mức độ hậu quả

Có thể dùng ma trận xác suất (L) và hậu quả (I) để tạo **mức rủi ro nếu thiếu yêu cầu**. Ví dụ:

| Mức L | Diễn giải |
|---|---|
| **L1 – Hiếm** | Chỉ có thể xảy ra trong tình huống bất thường, chưa ghi nhận trong dữ liệu đại diện |
| **L2 – Thấp** | Có thể xảy ra nhưng không thường xuyên |
| **L3 – Có thể** | Đã có trường hợp hoặc điều kiện tái diễn hợp lý |
| **L4 – Cao** | Thường xuyên xuất hiện hoặc có nhiều điều kiện kích hoạt |
| **L5 – Rất cao** | Gần như chắc chắn xảy ra nếu không có kiểm soát |

| Mức I | Hậu quả |
|---|---|
| **I1 – Không đáng kể** | Không làm sai kết quả nghiệp vụ trọng yếu, dễ khôi phục |
| **I2 – Thấp** | Ảnh hưởng cục bộ, xử lý được trong thời gian ngắn |
| **I3 – Trung bình** | Tăng đáng kể công xử lý hoặc chậm một nhóm quy trình |
| **I4 – Cao** | Ảnh hưởng nhiều bộ phận, tiền, khách hàng, dữ liệu hoặc mốc đóng sổ |
| **I5 – Nghiêm trọng** | Có thể vi phạm kiểm soát bắt buộc, mất dữ liệu trọng yếu, sai lệch tài chính lớn hoặc gián đoạn thiết yếu |

Điểm rủi ro tham khảo:

\[
R_{\text{raw}}=L\times I
\]

Nếu cần quy đổi sang R1–R5 để kết hợp với thang khác, dự án có thể định nghĩa dải nội bộ, chẳng hạn:

| Điểm L×I | Mức R tham khảo |
|---:|---|
| 1–4 | **R1 – Rất thấp** |
| 5–8 | **R2 – Thấp** |
| 9–12 | **R3 – Trung bình** |
| 13–19 | **R4 – Cao** |
| 20–25 | **R5 – Rất cao** |

Các dải này là ví dụ phương pháp, phải được tổ chức hiệu chỉnh theo khẩu vị rủi ro và chính sách nội bộ. Ghi cả L, I và lý do; không chỉ lưu một con số R.

### 4.3. Rủi ro nếu không làm khác với rủi ro khi làm

Hai loại rủi ro cần được quản lý ở hai nơi khác nhau:

- **Rủi ro nếu không đáp ứng:** không có kiểm soát tín dụng, không đối soát được số dư, không truy xuất được lô hàng.
- **Rủi ro triển khai giải pháp:** tùy biến làm khó nâng cấp, migration sai dữ liệu, API mới gây gián đoạn, thay đổi quy trình làm người dùng thao tác sai.

Một yêu cầu có thể giảm rủi ro thứ nhất nhưng làm tăng rủi ro thứ hai. Ví dụ, tùy biến sâu để tự động phân bổ khoản thu có thể giảm thao tác thủ công nhưng tạo phụ thuộc mã tùy biến và khó kiểm thử khi nâng cấp. Khi so phương án, phải ghi **rủi ro trước xử lý, rủi ro còn lại sau xử lý và rủi ro phát sinh do phương án**.

## 5. Chiều thứ ba: tính cần thiết đối với go-live

Không phải yêu cầu nào có giá trị cao hoặc rủi ro cao cũng phải hoàn thành trước go-live. Ngược lại, một số yêu cầu có giá trị kinh tế không lớn nhưng là điều kiện để hệ thống mới vận hành đúng, an toàn và tuân thủ ngay từ ngày chuyển đổi.

### 5.1. Xác định phạm vi go-live trước khi phân loại

Tính cần thiết chỉ có ý nghĩa khi biết:

- Pháp nhân, đơn vị, kho, phân hệ và quy trình nào nằm trong wave.
- Luồng nghiệp vụ nào phải chạy từ đầu đến cuối ngay ngày đầu.
- Dữ liệu và số dư nào phải chuyển, đối soát và có hiệu lực.
- Hệ thống cũ nào còn hoạt động, với chức năng nào và trong bao lâu.
- Nghĩa vụ pháp lý, hợp đồng, kiểm soát và báo cáo nào bắt đầu áp dụng từ ngày chuyển đổi.

Một yêu cầu có thể chưa cần cho pilot tại một kho nhưng trở thành bắt buộc trước khi mở wave có thêm kho lạnh, quản lý lô/hạn dùng hoặc giao dịch liên công ty. Vì vậy, phân loại go-live phải ghi **phạm vi và wave cụ thể**, không gắn vĩnh viễn cho mọi dự án.

### 5.2. Thang G1–G5 và hard gate

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| **G5 – Hard gate** | Điều kiện bắt buộc để go-live theo quy định, kiểm soát hoặc quyết định có thẩm quyền; không được bỏ qua bằng điểm tổng | Quyền phê duyệt bắt buộc, đối soát số dư trọng yếu, bảo vệ dữ liệu nhạy cảm |
| **G4 – Thiết yếu cho luồng E2E** | Không có thì quy trình cốt lõi trong phạm vi go-live không thể hoàn tất đúng | Tạo đơn, giữ/xuất kho, lập chứng từ, ghi nhận AR/AP cần thiết |
| **G3 – Cần trước go-live nếu không có workaround đủ kiểm soát** | Có thể vận hành tạm nhưng workaround tạo tải/rủi ro đáng kể | Báo cáo vận hành cần cho giám sát hàng ngày |
| **G2 – Có thể hoãn với workaround được phê duyệt** | Vẫn vận hành được trong thời hạn xác định, có owner và đối soát | Một báo cáo quản trị có thể xuất tạm từ nguồn đã kiểm soát |
| **G1 – Sau go-live/tối ưu** | Không ảnh hưởng điều kiện vận hành ban đầu hoặc đã có phương án đáp ứng | Tùy biến giao diện, tiện ích bổ sung, dashboard nâng cao |

**G5 phải có cờ hard gate riêng**, không chỉ là điểm số. Cần nêu nguồn ràng buộc, người xác nhận, bằng chứng đạt và thẩm quyền quyết định. Nếu pháp luật hoặc kiểm soát không cho phép miễn trừ, không được chuyển nó thành G2 chỉ vì có workaround thủ công.

### 5.3. Kiểm tra workaround trước khi cho phép hoãn

Một workaround chỉ được coi là khả thi khi trả lời được:

1. Ai thực hiện, ai kiểm tra và ai phê duyệt?
2. Khối lượng tối đa mỗi ngày/tháng là bao nhiêu; có chịu được cao điểm không?
3. Có log, bằng chứng và đối soát để phát hiện sai sót không?
4. Có giữ được quyền, SoD, bảo mật và yêu cầu lưu trữ không?
5. Khi người thực hiện nghỉ hoặc quy trình tăng tải, ai thay thế?
6. Workaround hết hiệu lực khi nào và tiêu chí đóng là gì?

Nếu câu trả lời chưa rõ, không nên ghi “có thể làm tay” như một giải pháp đã được phê duyệt.

## 6. Kết hợp giá trị, rủi ro và tính cần thiết

Một mô hình sàng lọc có thể sử dụng ba điểm:

- **V:** giá trị kỳ vọng, thang 1–5.
- **R:** rủi ro nếu không đáp ứng, thang 1–5.
- **G:** tính cần thiết cho go-live, thang 1–5.

Ví dụ công thức:

\[
P=0{,}30V+0{,}35R+0{,}35G
\]

P nằm trong khoảng 1–5. Trọng số trên chỉ là **mẫu minh họa**; doanh nghiệp phải thống nhất trọng số và cách chấm trước khi dùng. Nếu yêu cầu là G5 hard gate, nó được đưa vào danh mục điều kiện chặn bất kể P. Nếu dữ liệu V/R/G chưa đủ, trạng thái là **chưa đánh giá**, không tự gán điểm trung bình.

### 6.1. Nhóm ưu tiên tham khảo

| Nhóm | Tiêu chí | Cách xử lý |
|---|---|---|
| **P0 – Hard gate** | G5 hoặc điều kiện bắt buộc theo quy chế/tuân thủ | Phải có giải pháp và bằng chứng đạt trước gate liên quan; chỉ ngoại lệ nếu quy định cho phép và được duyệt đúng thẩm quyền |
| **P1 – Go-live critical** | G4, rủi ro cao hoặc cần để luồng E2E vận hành | Ưu tiên hoàn thành, SIT/UAT và rehearsal trước cutover |
| **P2 – High value / controlled defer** | V/R cao nhưng G2–G3, có workaround đủ kiểm soát | Cân đối nguồn lực; nếu hoãn phải có owner, thời hạn, KPI và kế hoạch hoàn tất |
| **P3 – Post go-live improvement** | G1–G2, tác động thấp hoặc tối ưu trải nghiệm | Đưa vào backlog sau go-live và đánh giá lại theo dữ liệu vận hành |
| **P4 – Defer/reject candidate** | Giá trị thấp, không có ràng buộc, chi phí/phụ thuộc không hợp lý | Có thể hoãn hoặc loại khỏi phạm vi bằng quyết định được ghi nhận |

Không dùng P làm thứ tự tuyệt đối khi hai yêu cầu phụ thuộc nhau. Ví dụ, dashboard quản trị có thể có điểm thấp hơn nhưng không thể xây đúng nếu master data và mapping chưa hoàn thành. Phải lập **dependency graph** và xếp lịch theo đường găng.

### 6.2. Không để điểm trung bình che rủi ro nghiêm trọng

Giả sử một yêu cầu có V5, R5 nhưng G2 do có workaround được duyệt. Điểm tổng có thể vẫn cao và xếp P2; điều đó không tự biến yêu cầu thành P0. Ngược lại, yêu cầu G5 phải được xử lý theo hard gate ngay cả khi V1 hoặc xuất hiện hiếm.

Để bảo đảm minh bạch, phiếu ưu tiên nên hiển thị đồng thời **V, L, I, R, G, hard gate, P, workaround, phụ thuộc và người quyết định**, không chỉ một cột tổng điểm.

## 7. Ví dụ đánh giá danh mục yêu cầu ERP thương mại

Giả sử doanh nghiệp chuẩn bị go-live phạm vi mua hàng, kho, bán hàng và kế toán cho một pháp nhân. Các số liệu sau **là dữ liệu học tập** để minh họa cách chấm, không phải kết quả thực tế của một nhà cung cấp:

| ID | Yêu cầu | V | L | I | R | G | P tham khảo | Nhận định |
|---|---|---:|---:|---:|---:|---:|---:|---|
| **REQ-01** | Chặn giải phóng đơn bán vượt hạn mức nếu chưa có phê duyệt độc lập | 4 | 3 | 5 | 4 | **5** | 4,35 | Hard gate theo chính sách tín dụng đã duyệt |
| **REQ-02** | Hỗ trợ giao một phần và theo dõi lượng đơn còn mở | 5 | 4 | 4 | 4 | **4** | 4,30 | Thiết yếu cho quy trình giao hàng của phạm vi |
| **REQ-03** | Chuyển và đối soát số dư AR/AP mở trước khi khóa hệ cũ | 4 | 4 | 5 | 5 | **5** | 4,70 | Hard gate dữ liệu/kế toán |
| **REQ-04** | Dashboard doanh thu theo sản phẩm cập nhật gần thời gian thực | 4 | 3 | 2 | 2 | 2 | 2,60 | Có thể dùng báo cáo kiểm soát tạm nếu được duyệt |
| **REQ-05** | Tùy biến màu sắc email xác nhận đơn | 1 | 1 | 1 | 1 | 1 | 1,00 | Tối ưu sau go-live |
| **REQ-06** | Chống tạo trùng đơn khi API retry cùng mã yêu cầu nguồn | 4 | 4 | 5 | 5 | **5** | 4,70 | Hard gate về toàn vẹn giao dịch |
| **REQ-07** | Tự động gộp nhiều chuyến giao vào một hóa đơn | 4 | 3 | 3 | 3 | 3 | 3,30 | Có thể ưu tiên cao; xem workaround và khối lượng |

Trong ví dụ, điểm được tính theo công thức \(P=0{,}30V+0{,}35R+0{,}35G\). Chẳng hạn REQ-03:

\[
P=0{,}30(4)+0{,}35(5)+0{,}35(5)=4{,}70.
\]

**Cách diễn giải:**

- REQ-01, REQ-03 và REQ-06 là hard gate theo giả định đã được chủ kiểm soát, kế toán và IT xác nhận. Không được bỏ qua chỉ vì ngân sách hoặc lịch.
- REQ-02 là yêu cầu cốt lõi của quy trình giao một phần trong phạm vi; phải được kiểm thử từ đơn đến kho và hóa đơn.
- REQ-04 có giá trị nhưng có thể dùng báo cáo theo lô hoặc cuối ngày trong thời hạn nếu số liệu và người kiểm tra được kiểm soát.
- REQ-05 không ảnh hưởng tính đúng đắn giao dịch trong giả định, nên có thể đưa vào backlog.
- REQ-07 cần đo số nhóm giao, thời gian thao tác và lỗi; nếu workaround an toàn và tải thấp, có thể hoãn; nếu số lượng lớn hoặc là điều kiện hợp đồng, G có thể tăng sau khi xác minh.

### 7.1. Thứ tự thực hiện có tính đến phụ thuộc

Một trình tự hợp lý trong giả định này:

1. Chốt chủ dữ liệu, chính sách tín dụng, mapping và điều kiện kiểm soát.
2. Xử lý migration số dư AR/AP, master data và kiểm tra chống trùng tích hợp.
3. Hoàn thiện luồng đơn – giữ tồn – giao một phần – lập hóa đơn – ghi công nợ.
4. SIT/UAT liên phòng ban và kiểm thử quyền không hợp lệ.
5. Chạy thử đối soát, cutover rehearsal và quyết định go/no-go.
6. Đưa dashboard nâng cao và tùy biến email vào kế hoạch cải tiến sau go-live nếu được phê duyệt.

Đây không phải thứ tự bắt buộc cho mọi ERP; cần điều chỉnh theo kiến trúc, phụ thuộc, nguồn lực và wave cụ thể.

## 8. Tách ưu tiên yêu cầu khỏi ước lượng công sức và rủi ro thực hiện

Yêu cầu có ưu tiên cao không đồng nghĩa có thể hoàn thành ngay. Để lập kế hoạch thực tế, cần đánh giá riêng:

- **Effort/size:** khối lượng phân tích, cấu hình, phát triển, migration, kiểm thử và tài liệu.
- **Delivery risk:** rủi ro kỹ thuật, phụ thuộc nhà cung cấp, độ chưa rõ, thiếu môi trường hoặc dữ liệu.
- **Cost/TCO:** chi phí triển khai, license, tích hợp, support, bảo trì và nâng cấp.
- **Capacity:** người có kỹ năng và thời gian thực tế trong từng giai đoạn.
- **Dependency:** yêu cầu nào phải xong trước để yêu cầu khác có thể thực hiện.

### Ví dụ ma trận ưu tiên và khả năng thực hiện

| Yêu cầu | Ưu tiên nghiệp vụ | Effort | Rủi ro triển khai | Phụ thuộc | Cách lập kế hoạch |
|---|---|---|---|---|---|
| Chống tạo trùng đơn API | P0 | Trung bình | Trung bình | Khóa ID nguồn, middleware, SIT | Đưa vào đường găng tích hợp |
| Đối soát AR/AP mở | P0 | Cao | Cao | Data cleansing, mapping, cut-off | Bắt đầu sớm, chạy nhiều vòng thử |
| Dashboard nâng cao | P2 | Trung bình | Thấp–trung bình | Dữ liệu chuẩn, KPI thống nhất | Sau khi master và sổ đã ổn định |
| Tùy biến email | P3 | Thấp | Thấp | Template thương hiệu | Backlog sau go-live |

Nếu một P0 có effort lớn và rủi ro triển khai cao, giải pháp là **chia nhỏ, tạo prototype, bổ sung chuyên gia, giảm phạm vi không thiết yếu hoặc điều chỉnh kế hoạch có phê duyệt**. Không tự hạ ưu tiên nghiệp vụ chỉ vì khó làm.

### 8.1. Chia yêu cầu lớn thành phần có thể nghiệm thu

Ví dụ “đối soát công nợ tự động” có thể tách:

1. Chuẩn hóa mã khách hàng, nhà cung cấp và mã tham chiếu chứng từ.
2. Chuyển số dư mở theo từng hóa đơn và ngày đến hạn.
3. Nhận sao kê và phát hiện giao dịch trùng.
4. Gợi ý matching khoản thu với hóa đơn.
5. Phê duyệt phân bổ ngoại lệ và lưu audit trail.
6. Báo cáo khoản chưa phân bổ và chênh lệch AR–GL.

Các phần có thể triển khai theo thứ tự nhưng phải giữ **mục tiêu kiểm soát cuối**. Không nghiệm thu một phần như thể toàn bộ yêu cầu tự động đối soát đã hoàn tất.

## 9. Workaround và quyết định trì hoãn có kiểm soát

Trì hoãn không có nghĩa là quên yêu cầu. Một yêu cầu được hoãn cần có **quyết định, điều kiện, thời hạn và cách giám sát**.

### 9.1. Phiếu đánh giá workaround

| Trường | Nội dung cần ghi |
|---|---|
| Requirement ID | Yêu cầu nào đang đề xuất hoãn |
| Phạm vi và thời hạn | Pháp nhân, quy trình, số người dùng và ngày hết hiệu lực |
| Lý do hoãn | Phụ thuộc, nguồn lực, chi phí, mức sẵn sàng hoặc ưu tiên đã duyệt |
| Quy trình thay thế | Các bước thủ công/tích hợp tạm và người thực hiện |
| Kiểm soát bù | Phân quyền, kiểm tra độc lập, log, đối soát, phê duyệt |
| Giới hạn vận hành | Số giao dịch/ngày, giờ làm, ngưỡng cảnh báo, trường hợp không được xử lý |
| Rủi ro còn lại | Mô tả, mức độ, biện pháp ứng phó và người chấp nhận |
| Owner và approver | Chủ quy trình, chủ kiểm soát, IT, tài chính và cấp có quyền |
| Kế hoạch hoàn thiện | Ngày bắt đầu, ngày kết thúc, nguồn lực và tiêu chí nghiệm thu |

### 9.2. Ví dụ workaround cho dashboard gần thời gian thực

Nếu REQ-04 chưa sẵn sàng, doanh nghiệp có thể dùng báo cáo theo lô cuối ngày từ nguồn dữ liệu đã đối soát. Điều kiện tối thiểu:

- Báo cáo có thời điểm trích xuất và kỳ dữ liệu rõ ràng.
- Chủ báo cáo kiểm tra tổng với nguồn ERP và ký xác nhận theo lịch.
- Người dùng được thông báo dữ liệu không phải real-time; không dùng để ra quyết định tồn kho tức thời.
- Có cảnh báo khi batch thất bại hoặc dữ liệu trễ quá ngưỡng.
- Có ngày hết hiệu lực workaround và người chịu trách nhiệm hoàn tất dashboard.

Nếu báo cáo đó được dùng cho một quyết định an toàn hoặc nghĩa vụ bắt buộc cần dữ liệu tức thời, workaround không phù hợp và phải đánh giá lại G.

## 10. Quản trị thay đổi yêu cầu và giữ baseline

Yêu cầu có thể thay đổi sau fit-gap do quy định mới, phát hiện dữ liệu, thay đổi mô hình kinh doanh hoặc lỗi trong SIT/UAT. Mọi thay đổi phải được đánh giá lại tác động, không tự cập nhật điểm để phù hợp với tiến độ.

### 10.1. Quy trình change control

~~~text
Đề xuất yêu cầu mới/thay đổi
          |
          v
Ghi ID, nguồn, lý do và baseline bị ảnh hưởng
          |
          v
Phân loại: requirement / defect / CR / assumption
          |
          v
Đánh giá lại V, R, G và hard gate
          |
          v
Đánh giá effort, chi phí, TCO, lịch và phụ thuộc
          |
          v
Chủ nghiệp vụ + IT + tài chính + kiểm soát review
          |
          v
Người có thẩm quyền quyết định
     /              \
    v                v
Approve           Defer/Reject
    |                |
    v                v
Cập nhật baseline   Ghi lý do, workaround,
và test trace       owner và thời điểm xem lại
~~~

### 10.2. Nội dung decision log

Mỗi quyết định nên lưu:

- Requirement ID và phiên bản baseline trước/sau.
- Điểm V/R/G, hard gate, điểm P và nguồn chứng cứ.
- Các phương án đã xem xét cùng effort, chi phí và rủi ro còn lại.
- Ý kiến của chủ quy trình, dữ liệu, kế toán, IT, bảo mật/kiểm soát khi liên quan.
- Người phê duyệt đúng thẩm quyền, ngày quyết định và điều kiện.
- Hệ quả đến deliverable, lịch, hợp đồng, SIT/UAT, cutover và BAU.

**Không được tự hạ G5 hoặc gỡ hard gate** chỉ bằng thay đổi trọng số. Nếu yêu cầu bắt buộc được xác định sai hoặc quy định thay đổi, cần có xác nhận chính thức của chủ kiểm soát/pháp chế và phê duyệt lại.

## 11. Traceability từ yêu cầu đến go-live

Ưu tiên chỉ có giá trị khi được chuyển thành công việc và tiêu chí nghiệm thu có thể kiểm chứng.

~~~text
Nguồn yêu cầu / chính sách / mục tiêu kinh doanh
                    |
                    v
Requirement ID + owner + acceptance criteria
                    |
                    v
Fit-gap và đánh giá V / R / G / hard gate
                    |
                    v
Decision log / baseline / CR
                    |
                    v
Solution design / configuration / integration
                    |
                    v
SIT + data migration + reconciliation
                    |
                    v
UAT liên phòng ban + security/control tests
                    |
                    v
Cutover readiness + go/no-go
                    |
                    v
Hypercare + BAU owner + KPI theo dõi
~~~

### 11.1. Bảng traceability tối thiểu

| Requirement ID | Thiết kế/CR | Test case | Bằng chứng | Trạng thái nghiệm thu |
|---|---|---|---|---|
| REQ-01 | Credit policy + role matrix | UAT-CREDIT-01/02 | Log user, phê duyệt và kết quả chặn | Chưa đóng cho đến khi cả hai nhánh đạt |
| REQ-02 | Sales order + fulfillment design | SIT-O2C-03 | PO/SO, delivery, số lượng còn mở | Xác nhận chủ quy trình bán và kho |
| REQ-03 | Migration mapping + opening balance | MIG-ARAP-01 | Báo cáo nguồn–đích, AP/AR/GL | Chủ dữ liệu và kế toán xác nhận |
| REQ-06 | API contract + idempotency design | SIT-API-01/02 | Request ID, order ID, retry log | IT tích hợp và chủ nghiệp vụ xác nhận |

Không đánh dấu “Done” khi chỉ hoàn thành cấu hình. Nên có trạng thái riêng như **Proposed → Assessed → Approved → Implemented → Tested → Accepted**, cùng các trạng thái **Deferred/Rejected/Blocked**. “Implemented” chưa đồng nghĩa “Accepted”.

### 11.2. Tiêu chí chấp nhận phải đo được

Ví dụ REQ-06:

> Với cùng một mã yêu cầu nguồn được gửi lại sau timeout hoặc gửi đồng thời, hệ thống chỉ tạo một đơn nghiệp vụ; các lần gửi lại trả về cùng mã đơn hoặc trạng thái xử lý; log lưu đủ mã tương quan, thời điểm và kết quả; đối soát kênh nguồn với ERP không phát hiện đơn trùng trong bộ ca kiểm thử đã duyệt.

Ví dụ REQ-03:

> Tất cả khoản AR/AP mở thuộc phạm vi cutover được chuyển theo đúng pháp nhân, đối tượng, chứng từ, tiền tệ và ngày đến hạn; tổng số dư nguồn tại mốc chốt đối chiếu được với số dư ERP mới và GL; mọi sai lệch có mã, nguyên nhân, owner và quyết định xử lý trước khi đóng gate dữ liệu.

## 12. Ai được quyền quyết định ưu tiên?

Ưu tiên yêu cầu là quyết định liên chức năng. Người đề xuất cung cấp nhu cầu; người chịu trách nhiệm quy trình xác nhận giá trị; chủ kiểm soát xác nhận ràng buộc; IT đánh giá khả thi; tài chính đánh giá chi phí; PMO tổng hợp và người có thẩm quyền chốt baseline.

| Vai trò | Trách nhiệm |
|---|---|
| **Người đề xuất/key user** | Mô tả vấn đề, ví dụ, khối lượng và lợi ích mong đợi |
| **Process owner** | Xác nhận kết quả nghiệp vụ, phạm vi, workaround và tiêu chí chấp nhận |
| **Data owner** | Xác nhận chất lượng, nguồn, mapping và quyền sử dụng dữ liệu |
| **Finance/controller** | Xác nhận tác động tài chính, số dư, TCO và chính sách hạch toán |
| **IT/solution architect** | Đánh giá cấu hình, tích hợp, bảo mật, phụ thuộc và rủi ro kỹ thuật |
| **Risk/compliance/internal control** | Xác nhận ràng buộc, kiểm soát bắt buộc và mức rủi ro được chấp nhận |
| **PMO/PM** | Điều phối đánh giá, capacity, đường găng, decision log và baseline |
| **Steering committee/delegate** | Quyết định ưu tiên, nguồn lực, ngoại lệ và thay đổi phạm vi theo ủy quyền |

Đối tác triển khai có thể đề xuất phương án và ước tính effort, nhưng **không tự quyết định yêu cầu nào là bắt buộc với doanh nghiệp**. Tương tự, PM không nên tự miễn một điều kiện kế toán, pháp lý hoặc bảo mật thuộc thẩm quyền chuyên môn.

## 13. Theo dõi ưu tiên trong suốt dự án

Ưu tiên không cố định từ ngày đầu. Khi dữ liệu thật, cấu hình, quy định, sản lượng hoặc phạm vi rollout thay đổi, đánh giá có thể thay đổi. Cần rà soát theo các mốc:

- **Sau fit-gap:** xác minh yêu cầu, gap, nguồn ràng buộc và quyết định phạm vi.
- **Trước thiết kế baseline:** kiểm tra phụ thuộc, chi phí, effort và điều kiện go-live.
- **Sau SIT:** cập nhật defect, khả năng đáp ứng và rủi ro tích hợp.
- **Sau migration rehearsal:** cập nhật mức sẵn sàng dữ liệu, đối soát và các yêu cầu dữ liệu còn thiếu.
- **Trước UAT/go-live:** xác nhận hard gate, workaround, lỗi chặn và năng lực BAU.
- **Sau hypercare:** đánh giá backlog hoãn theo số liệu vận hành, ticket và lợi ích thực tế.

Mỗi lần cập nhật phải giữ lịch sử: điểm trước, điểm sau, bằng chứng mới và người phê duyệt. Không ghi đè lịch sử khiến nhóm không biết tại sao yêu cầu đã chuyển từ P2 sang P0 hoặc ngược lại.

## 14. Những lỗi thường gặp khi ưu tiên yêu cầu

**1. Tất cả yêu cầu đều được gắn “Must have”.** Điều này làm mất khả năng phân bổ nguồn lực. Yêu cầu bắt buộc phải có căn cứ và người xác nhận.

**2. Chỉ chọn theo giá trị kinh doanh.** Một dashboard có thể tạo giá trị nhưng không thể đứng trước kiểm soát dữ liệu và số dư bắt buộc cho go-live.

**3. Chỉ chọn theo rủi ro mà không xét tính cần thiết.** Một rủi ro có thể được giảm bằng kiểm soát tạm đã duyệt; phải xem khả năng và giới hạn của workaround.

**4. Dùng điểm tổng để bù hard gate.** Một yêu cầu G5 không được chuyển xuống backlog vì tổng P thấp.

**5. Đánh đồng rủi ro thiếu chức năng với rủi ro triển khai chức năng.** Cần so cả rủi ro trước xử lý và rủi ro phát sinh từ giải pháp.

**6. Không đo lợi ích.** Ước tính tiết kiệm thời gian phải có khối lượng, thời gian trước/sau, đơn giá và mức độ tin cậy.

**7. Không xét phụ thuộc và năng lực.** Một yêu cầu điểm cao vẫn không thể triển khai nếu thiếu master data, API, chủ quyết định hoặc môi trường; phải giải quyết đường găng.

**8. Hoãn mà không có thời hạn.** Workaround không có owner, kiểm soát và ngày hết hiệu lực sẽ trở thành quy trình lâu dài ngoài ý muốn.

**9. Đóng yêu cầu khi đã cấu hình.** Cần SIT/UAT, bằng chứng, người chấp nhận và điều kiện bàn giao.

**10. Không đánh giá lại khi phạm vi rollout thay đổi.** Yêu cầu cho pilot một đơn vị có thể chưa đủ cho toàn tập đoàn; phải gắn ưu tiên với wave và phạm vi.

## 15. Bài tập vận dụng

### Đề bài

Một doanh nghiệp thương mại chuẩn bị go-live ERP cho bán hàng, kho và kế toán. Ban dự án thống nhất công thức tham khảo:

\[
P=0{,}30V+0{,}35R+0{,}35G
\]

Trong đó V/R/G dùng thang 1–5; G5 có thể là hard gate nếu chủ kiểm soát xác nhận. Danh sách yêu cầu:

| ID | Yêu cầu | V | R | G | Ghi chú |
|---|---|---:|---:|---:|---|
| A | Chặn giải phóng đơn vượt hạn mức nếu chưa có duyệt độc lập | 4 | 4 | 5 | Chính sách tín dụng đã được phê duyệt |
| B | Dashboard doanh thu gần thời gian thực theo sản phẩm | 4 | 2 | 2 | Có thể dùng báo cáo cuối ngày có đối soát trong thời hạn |
| C | Chuyển và đối soát AR/AP mở trước khi khóa hệ cũ | 4 | 5 | 5 | Kế toán xác nhận là điều kiện cutover |
| D | Tùy biến email xác nhận đơn theo màu thương hiệu | 1 | 1 | 1 | Không có cam kết bắt buộc |
| E | Chống tạo trùng đơn khi API retry cùng mã nguồn | 4 | 5 | 5 | Tích hợp hiện có rủi ro tạo chứng từ trùng |

**Yêu cầu thực hành:**

1. Tính P cho từng yêu cầu và xếp nhóm P0–P4 theo hard gate và tính cần thiết.
2. Giải thích vì sao A, C và E phải được xử lý trước go-live trong giả định, dù giá trị của chúng không cao nhất.
3. Đề xuất workaround có kiểm soát cho B và nêu điều kiện hết hiệu lực.
4. Xác định các phụ thuộc chính để triển khai C và E.
5. Viết một tiêu chí chấp nhận có thể kiểm chứng cho A và một tiêu chí cho E.
6. Nêu người cần tham gia phê duyệt và bằng chứng phải lưu trước khi đóng từng yêu cầu.

### Gợi ý tự đối chiếu

| ID | Tính điểm | Nhóm tham khảo | Lý do |
|---|---:|---|---|
| **A** | \(0,30×4+0,35×4+0,35×5=4,35\) | **P0 – Hard gate** | G5 theo chính sách tín dụng; phải thử quyền và phê duyệt độc lập |
| **B** | \(0,30×4+0,35×2+0,35×2=2,60\) | **P2 – Có thể hoãn có kiểm soát** | Có báo cáo cuối ngày nếu số liệu được đối soát và người dùng biết giới hạn |
| **C** | \(0,30×4+0,35×5+0,35×5=4,70\) | **P0 – Hard gate** | Không chuyển/đối soát số dư mở thì không thể đóng hệ cũ và mở sổ mới an toàn |
| **D** | \(0,30×1+0,35×1+0,35×1=1,00\) | **P3 – Sau go-live** | Giá trị và rủi ro thấp trong giả định |
| **E** | \(0,30×4+0,35×5+0,35×5=4,70\) | **P0 – Hard gate** | Ngăn giao dịch và chứng từ trùng, bảo đảm toàn vẹn tích hợp |

Với B, báo cáo cuối ngày cần có timestamp, chủ kiểm tra, đối chiếu tổng với ERP và cảnh báo batch lỗi; không được dùng cho quyết định cần tồn kho tức thời. Workaround phải có owner và ngày kết thúc.

Phụ thuộc của C gồm dữ liệu nguồn sạch, mapping pháp nhân/đối tượng/chứng từ/tiền tệ, cut-off, opening balance, báo cáo nguồn–đích và xác nhận của kế toán AR/AP/GL. Phụ thuộc của E gồm mã yêu cầu nguồn duy nhất, API contract, logic idempotency, log tương quan, xử lý timeout/retry và SIT lỗi mạng/gửi đồng thời.

Ví dụ tiêu chí A: user không có quyền không thể giải phóng đơn vượt hạn mức; user có quyền duyệt theo ma trận đã duyệt; hệ thống lưu người duyệt, lý do, thời điểm và trạng thái. Chủ tín dụng/process owner và chủ kiểm soát xác nhận.

Ví dụ tiêu chí E: gửi lại cùng mã yêu cầu nguồn sau timeout hoặc gửi đồng thời chỉ tạo một đơn ERP; mọi lần retry trả về cùng ID đơn/trạng thái và log có thể truy vết; đối soát nguồn–đích không có đơn trùng. Chủ nghiệp vụ bán hàng và IT tích hợp nghiệm thu, kiểm soát nội bộ tham vấn khi liên quan.

## 16. Checklist trước khi khóa baseline yêu cầu

- [ ] Mỗi yêu cầu có ID, nguồn, owner, phạm vi, lý do và tiêu chí chấp nhận.
- [ ] Đã phân biệt requirement, fit/gap, defect, change request và assumption.
- [ ] Giá trị có lợi ích, đối tượng hưởng lợi, số liệu và độ tin cậy của giả định.
- [ ] Rủi ro nếu không đáp ứng có đánh giá khả năng xảy ra, hậu quả và biện pháp hiện có.
- [ ] Rủi ro khi triển khai giải pháp được theo dõi riêng, không trộn với rủi ro nếu không làm.
- [ ] Go-live necessity gắn với pháp nhân, quy trình, wave và phạm vi cụ thể.
- [ ] Hard gate có nguồn ràng buộc, người xác nhận, bằng chứng và người có thẩm quyền.
- [ ] Điểm tổng chỉ hỗ trợ sắp thứ tự; không bù trừ hard gate hoặc phụ thuộc đường găng.
- [ ] Effort, delivery risk, TCO, capacity và dependency được đánh giá độc lập.
- [ ] Workaround có owner, kiểm soát bù, giới hạn tải, thời hạn và kế hoạch kết thúc.
- [ ] Yêu cầu được liên kết với thiết kế, CR, SIT/UAT, migration, cutover và BAU.
- [ ] Mọi quyết định ưu tiên/hoãn/loại bỏ có decision log và phiên bản baseline.
- [ ] Có lịch đánh giá lại sau fit-gap, SIT, migration rehearsal, UAT và trước go-live.
- [ ] Người nghiệm thu và người có quyền quyết định được xác định trước khi thực hiện.

## Kết luận

Ưu tiên yêu cầu ERP cần kết hợp **giá trị tạo ra, rủi ro nếu không đáp ứng và tính cần thiết đối với go-live**. Giá trị giúp xác định lợi ích; rủi ro cho biết hậu quả và khả năng xảy ra; tính cần thiết xác định điều kiện tối thiểu để phạm vi chuyển đổi vận hành an toàn. Điểm có trọng số giúp sắp thứ tự nhưng không thay thế hard gate, phụ thuộc, nguồn lực hay thẩm quyền phê duyệt. Khi mọi yêu cầu có ID, bằng chứng, owner, workaround, quyết định và liên kết kiểm thử, doanh nghiệp có thể khóa baseline rõ ràng, kiểm soát thay đổi và đưa ERP vào vận hành với những điều kiện đã được xác nhận.
