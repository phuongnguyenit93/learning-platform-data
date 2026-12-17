# Cơ chế họp, báo cáo và đưa vấn đề vượt cấp

## 1. Mục tiêu và bối cảnh áp dụng

Triển khai ERP là chương trình thay đổi liên phòng ban: từ chọn giải pháp, khảo sát quy trình và phân tích chênh lệch (fit–gap), cấu hình, tích hợp, phân quyền, chuyển đổi dữ liệu đến kiểm thử, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Một quyết định ở luồng tài chính có thể ảnh hưởng đến kho, bán hàng, mua hàng, kỹ thuật tích hợp và thời điểm đưa hệ thống vào sử dụng. Vì thế, dự án cần một **cơ chế điều hành có nhịp cố định và đường xử lý ngoại lệ rõ ràng**.

Bài học này thuộc chương **Quản trị dự án** của dịch vụ **ERP_IMPLEMENTATION** – lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành, bao gồm tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

Sau bài học, người học có thể:

- Thiết kế lịch họp theo cấp điều hành và giai đoạn triển khai, xác định rõ ai tham gia, ai quyết định và sản phẩm đầu ra của từng cuộc họp.
- Lập báo cáo tiến độ theo đường cơ sở, rủi ro, chất lượng, dữ liệu, tích hợp, kiểm thử và mức sẵn sàng vận hành.
- Phân biệt vấn đề, rủi ro, yêu cầu thay đổi và quyết định; xác định khi nào phải đưa vấn đề lên cấp có đủ thẩm quyền.
- Chuẩn bị hồ sơ vượt cấp có bằng chứng, lựa chọn xử lý, tác động và thời hạn ra quyết định.
- Theo dõi quyết định cho đến khi hoàn tất hành động, xác minh kết quả và đóng vấn đề.

**Nguyên tắc:** họp để phối hợp và ra quyết định; báo cáo để tạo cùng một bức tranh dự án; vượt cấp để giải quyết việc vượt quá thẩm quyền hoặc khả năng xử lý của cấp hiện tại. Cả ba phải dùng cùng bộ dữ liệu và sổ theo dõi.

## 2. Thiết kế bộ máy điều hành và quyền quyết định

### 2.1. Các vai trò thường gặp

| Vai trò | Trách nhiệm liên quan đến họp, báo cáo và vượt cấp |
|---|---|
| Nhà tài trợ (Sponsor) | Bảo trợ mục tiêu kinh doanh, giải quyết xung đột ưu tiên cấp cao, phê duyệt quyết định thuộc thẩm quyền được giao. |
| Ban chỉ đạo (Steering Committee, SteerCo) | Xem xét sức khỏe chương trình, chốt quyết định liên phòng ban và thay đổi lớn về phạm vi, nguồn lực, chi phí, mốc quan trọng theo điều lệ dự án. |
| Giám đốc chương trình / quản lý dự án (PM) phía doanh nghiệp | Điều phối tổng thể, quản lý đường cơ sở, hợp nhất báo cáo, kiểm soát vấn đề và tổ chức vượt cấp. |
| PM phía đối tác triển khai | Cam kết tiến độ, chất lượng và nguồn lực của đối tác; báo cáo lệch kế hoạch; cùng PM doanh nghiệp đưa phương án xử lý. |
| Chủ quy trình nghiệp vụ (Process Owner) | Xác nhận yêu cầu, quyết định quy trình trong phạm vi được ủy quyền, phê duyệt kết quả kiểm thử nghiệp vụ và đề xuất chấp nhận hoặc từ chối rủi ro. |
| Trưởng luồng nghiệp vụ/kỹ thuật | Quản lý công việc, phụ thuộc và vấn đề trong luồng; chuẩn bị bằng chứng, phương án và báo cáo đúng hạn. |
| Đầu mối dữ liệu, tích hợp, kiểm thử, bảo mật, quản trị thay đổi | Cung cấp chỉ số và bằng chứng chuyên môn; cảnh báo sớm các điểm chặn; xác nhận điều kiện sẵn sàng thuộc lĩnh vực phụ trách. |
| PMO / thư ký điều hành | Duy trì lịch họp, biên bản, sổ hành động, sổ rủi ro–vấn đề–quyết định–thay đổi, nhắc hạn và bảo đảm truy vết. |

Tên vai trò có thể khác giữa các tổ chức. **Điều lệ dự án (project charter), ma trận phân quyền và quy trình quản lý thay đổi mới là căn cứ cuối cùng về thẩm quyền**, đặc biệt với phê duyệt ngân sách, thay đổi hợp đồng, miễn trừ kiểm soát bảo mật và quyết định go/no-go.

### 2.2. Xác định cấp quyết định từ đầu

| Loại tình huống | Cấp giải quyết ban đầu | Khi nào cần chuyển cấp |
|---|---|---|
| Vướng mắc tác nghiệp trong một luồng, không ảnh hưởng đường cơ sở | Trưởng luồng và chủ quy trình liên quan | Không giải quyết được trong thời hạn cam kết hoặc cần quyết định liên phòng ban. |
| Xung đột giữa hai luồng, thiếu nguồn lực, phụ thuộc tích hợp | PM hai phía và các chủ luồng | Ảnh hưởng mốc trọng yếu, chi phí/phạm vi vượt mức ủy quyền hoặc chưa thống nhất phương án. |
| Thay đổi phạm vi, chi phí, mốc triển khai quan trọng | Hội đồng kiểm soát thay đổi hoặc SteerCo theo charter | Vượt ngưỡng phê duyệt của cấp dự án; cần quyết định chính thức, cập nhật đường cơ sở sau khi duyệt. |
| Nguy cơ lộ dữ liệu, vi phạm phân quyền hoặc sự cố an toàn hệ thống | Đầu mối an toàn thông tin/ứng cứu sự cố và lãnh đạo liên quan | Kích hoạt ngay quy trình ứng cứu sự cố song song với thông báo điều hành; không chờ phiên họp định kỳ. |
| Quyết định go/no-go trước chuyển đổi hệ thống | Hội đồng go/no-go có đại diện nghiệp vụ, kỹ thuật, dữ liệu, vận hành | Đưa lên cấp phê duyệt đã được quy định; không dùng sự đồng thuận ngầm thay chữ ký/chấp thuận bắt buộc. |

Một cá nhân có thể giữ nhiều vai trò, nhưng phải tách rõ người **đề xuất**, người **đánh giá tác động**, người **phê duyệt** và người **thực hiện** khi kiểm soát nội bộ yêu cầu.

## 3. Tổ chức nhịp họp theo tầng quản trị

Lịch dưới đây là **khung tham khảo**, phải điều chỉnh theo quy mô dự án, múi giờ, khả năng sẵn sàng của lãnh đạo và giai đoạn triển khai. Mỗi cuộc họp chỉ nên tồn tại nếu có mục đích, đầu vào và đầu ra khác biệt.

| Cuộc họp | Tần suất gợi ý | Thành phần chính | Nội dung cần quyết định / đầu ra |
|---|---|---|---|
| Đồng bộ thực thi (daily stand-up) | 15 phút mỗi ngày làm việc, tăng cường khi cận go-live | Trưởng luồng, nhóm thực hiện, PM hoặc điều phối viên | Việc xong, việc kế tiếp, điểm chặn, người nhận xử lý và thời hạn; việc khó chuyển sang phiên chuyên đề. |
| Phối hợp liên luồng | 2–3 lần/tuần hoặc theo phụ thuộc | Nghiệp vụ, tích hợp, dữ liệu, kiểm thử, kỹ thuật | Quyết định giao diện, đầu–cuối quy trình, phụ thuộc, lịch bàn giao môi trường và dữ liệu kiểm thử. |
| Họp điều hành dự án / PMO | Hằng tuần, 45–60 phút | PM hai phía, trưởng luồng, PMO | Đối chiếu đường cơ sở, thống nhất RAG, ưu tiên vấn đề, đề xuất thay đổi và nội dung cần đưa SteerCo. |
| Hội đồng thay đổi (CCB) | Theo lịch hoặc khi có thay đổi cần quyết định | Chủ quy trình, PM, tài chính, kỹ thuật, người có thẩm quyền | Phê duyệt/từ chối/hoãn yêu cầu thay đổi, kèm tác động lịch, chi phí, phạm vi, kiểm thử. |
| Ban chỉ đạo / SteerCo | Hai tuần hoặc hằng tháng; họp bất thường khi cần | Sponsor, lãnh đạo các khối, giám đốc chương trình, PM | Chốt các ngoại lệ cấp chương trình, ưu tiên nguồn lực, ngân sách, thay đổi trọng yếu và quyết định chiến lược. |
| Phòng điều hành cutover (command center) | Theo từng mốc giờ hoặc 1–2 lần/ngày trong thời gian chuyển đổi | Chỉ huy cutover, chủ nhiệm vụ, dữ liệu, tích hợp, bảo mật, nghiệp vụ, vận hành | Xác nhận checklist, quyết định chuyển bước, tạm dừng, rollback hoặc kích hoạt phương án dự phòng theo kịch bản. |
| Họp xử lý tồn đọng sau go-live (hypercare) | Hằng ngày ban đầu rồi giảm dần | Vận hành, hỗ trợ, nghiệp vụ, đối tác, PM | Phân loại sự cố, ưu tiên xử lý, tình hình giao dịch, chuyển giao tri thức và điều kiện kết thúc hypercare. |

**Không trùng thẩm quyền:** daily không tự phê duyệt thay đổi phạm vi; SteerCo không thay nhóm kỹ thuật thiết kế API; CCB không thay đầu mối bảo mật chấp nhận ngoại lệ an toàn thông tin nếu quy định nội bộ yêu cầu phê duyệt riêng.

### 3.1. Quy trình trước, trong và sau mỗi cuộc họp

**Trước họp:** người điều phối công bố mục tiêu, lịch và danh sách quyết định cần đưa ra; gửi trước bộ số liệu đã chốt tại thời điểm báo cáo. Mỗi chủ đề phải có mã tham chiếu, người phụ trách, trạng thái, phương án và hạn cần quyết định. Các cuộc họp cấp cao nên gửi pre-read đủ sớm để người có thẩm quyền nghiên cứu.

**Trong họp:** xác nhận người tham dự và quyền ủy nhiệm, nhắc lại ngưỡng thẩm quyền, ghi quyết định đúng nguyên văn nội dung đã thống nhất. Tách thảo luận thông tin, xử lý nghiệp vụ và phê duyệt. Nếu thiếu dữ liệu hoặc không đủ người quyết định, ghi rõ **chưa quyết định**, nêu người bổ sung thông tin và hạn họp lại.

**Sau họp:** phát hành biên bản trong thời gian đã thống nhất (ví dụ không quá 24 giờ làm việc), cập nhật sổ quyết định và sổ hành động. Mỗi hành động có **một người chịu trách nhiệm chính**, ngày hạn, bằng chứng hoàn thành và trạng thái. Tại cuộc họp tiếp theo, rà các mục quá hạn trước khi thêm chủ đề mới.

Biên bản tối thiểu gồm: mã/tên cuộc họp, ngày giờ, thành phần, tài liệu tham chiếu, quyết định và căn cứ, việc cần làm, chủ sở hữu, hạn, người phê duyệt, liên kết đến mã rủi ro/vấn đề/thay đổi. Nếu biên bản không khớp thỏa thuận, chủ trì xác nhận phiên bản cuối; không coi im lặng là phê duyệt khi không có quy tắc ủy quyền rõ ràng.

## 4. Báo cáo phục vụ quyết định

### 4.1. Ba tầng thông tin

1. **Tác nghiệp:** theo dõi công việc, lỗi, độ sẵn sàng môi trường, phiên kiểm thử, từng gói dữ liệu và phụ thuộc; chủ luồng cập nhật thường xuyên.
2. **Điều hành dự án:** PM hợp nhất tiến độ so với baseline, dự báo hoàn thành, các điểm chặn, tiêu thụ nguồn lực, rủi ro và quyết định chờ xử lý; gửi trước họp PMO.
3. **Lãnh đạo:** bản tóm tắt một trang nêu tình trạng chương trình, thay đổi so với kỳ trước, ba vấn đề lớn nhất, tác động kinh doanh và **quyết định cụ thể cần lãnh đạo chốt**; có liên kết đến bằng chứng chi tiết.

Mỗi chỉ số phải có **định nghĩa, nguồn dữ liệu, thời điểm chốt, người xác nhận và cách đo nhất quán**. Không báo "hoàn thành 90%" nếu không biết đó là 90% số tác vụ, 90% khối lượng hay 90% đầu ra đã được nghiệm thu.

### 4.2. Nội dung của báo cáo tuần

| Thành phần | Câu hỏi cần trả lời | Ví dụ bằng chứng |
|---|---|---|
| Tiến độ và mốc | Việc nào trễ/sớm hơn đường cơ sở? Mốc kế tiếp còn khả thi không? | Kế hoạch baseline, mốc thực tế, dự báo hoàn tất, đường găng. |
| Phạm vi / fit–gap | Điểm chênh lệch nào chưa chốt? Yêu cầu thay đổi nào đang chờ phê duyệt? | Danh sách fit–gap, mã change request (CR), quyết định thiết kế. |
| Cấu hình và tích hợp | Bao nhiêu giao diện đã kiểm thử đầu–cuối? Có lỗi ảnh hưởng quy trình liên phòng ban không? | Danh mục interface, log chạy thử, kết quả E2E, lỗi còn mở theo mức nghiêm trọng. |
| Dữ liệu | Tiến độ trích xuất–làm sạch–nạp–đối soát thế nào? Sai lệch có được giải thích và phê duyệt không? | Biên bản đối soát theo đối tượng, số lượng bản ghi, tổng giá trị, lỗi mapping. |
| Phân quyền và kiểm soát | Vai trò đã được chủ sở hữu nghiệp vụ duyệt chưa? Có xung đột phân tách nhiệm vụ (SoD) hoặc quyền đặc biệt chưa xử lý? | Ma trận role–permission, kết quả kiểm thử quyền, danh sách ngoại lệ. |
| Kiểm thử và nghiệm thu | Kịch bản quan trọng đã chạy qua chưa? Có lỗi chặn nghiệm thu hoặc điều kiện go-live không? | Test coverage, pass/fail, lỗi Sev1/Sev2, biên bản UAT. |
| Người dùng và vận hành | Đào tạo, tài liệu quy trình, đội hỗ trợ, chuyển giao và kế hoạch hypercare đã sẵn sàng chưa? | Danh sách người được đào tạo, checklist hỗ trợ, runbook, lịch trực. |
| Rủi ro, vấn đề và quyết định | Mục nào quá hạn hoặc có thể làm trượt mốc? Ai phải ra quyết định, trước lúc nào? | Sổ RAID, sổ quyết định, bảng vượt cấp, hành động phòng ngừa. |
| Chi phí và nguồn lực | Có tiêu hao vượt mức đã duyệt, thiếu chuyên gia hay tranh chấp ưu tiên không? | Kế hoạch nhân lực, effort thực tế, dự báo chi phí và phê duyệt. |

Trong báo cáo tuần, **xu hướng và dự báo** có giá trị hơn ảnh chụp trạng thái đơn lẻ. Ví dụ: số lỗi nghiêm trọng giảm nhưng tốc độ đóng lỗi chậm hơn tốc độ phát hiện mới vẫn là tín hiệu cần can thiệp.

### 4.3. Quy ước màu RAG có tiêu chí kiểm chứng

RAG = Red/Amber/Green (đỏ/vàng/xanh). Các ngưỡng dưới đây **chỉ là ví dụ để minh họa cách vận hành**; dự án phải phê duyệt ngưỡng riêng trước khi báo cáo và dùng nhất quán giữa các kỳ.

| Chiều đánh giá | Xanh | Vàng | Đỏ |
|---|---|---|---|
| Mốc tiến độ trọng yếu | Dự báo đúng hạn; phụ thuộc được xử lý | Có nguy cơ chậm 1–3 ngày, còn phương án bù khả thi | Dự báo chậm trên 3 ngày hoặc đe dọa mốc go-live đã phê duyệt |
| Chất lượng E2E/UAT | Đạt tiêu chí chấp nhận đã ký, không còn lỗi chặn | Còn lỗi lớn với phương án sửa và kiểm thử lại có chủ | Có lỗi chặn nghiệp vụ quan trọng, chưa có phương án đạt điều kiện nghiệm thu |
| Dữ liệu tài chính | Đối soát đạt tiêu chí đã thống nhất và được chủ dữ liệu ký | Còn sai lệch có nguyên nhân, hạn xử lý rõ, chưa ảnh hưởng mốc | Sai lệch trọng yếu chưa giải thích hoặc chưa được phê duyệt theo kiểm soát tài chính |
| Phân quyền và bảo mật | Quyền đã kiểm thử, ngoại lệ được xử lý/phê duyệt | Ngoại lệ có biện pháp tạm thời được người có thẩm quyền chấp thuận | Có nguy cơ truy cập trái phép hoặc vi phạm kiểm soát chưa được xử lý |
| Nguồn lực / quyết định | Không có quyết định quá hạn trên đường găng | Có phụ thuộc quá hạn ngắn nhưng chưa cản mốc | Thiếu nguồn lực/quyết định làm chặn đường găng hoặc vượt khả năng xử lý của PM |

Một hạng mục **đỏ** không được chuyển thành xanh chỉ vì đã có cuộc họp hoặc đã nêu kế hoạch khắc phục. Phải có bằng chứng rủi ro đã giảm, tiêu chí đã đạt và người có thẩm quyền xác nhận. Tình trạng tổng thể thường phải phản ánh ít nhất các điều kiện chặn quan trọng, tránh lấy trung bình các hạng mục để che một điểm đỏ.

### 4.4. Mẫu tóm tắt báo cáo điều hành

> **Kỳ báo cáo:** Tuần W; dữ liệu chốt lúc 17:00 ngày cuối kỳ. **Tổng thể:** VÀNG.  
> **Đường cơ sở:** UAT kết thúc W+1; chốt dữ liệu W+2; go-live W+3.  
> **Tiến triển:** 42/50 kịch bản E2E trọng yếu đạt, 8 kịch bản đang kiểm thử lại; 6/7 interface đạt vòng kiểm thử mục tiêu.  
> **Vấn đề lớn:** giao diện tồn kho còn lỗi đồng bộ (ISS-021), chủ sở hữu trưởng luồng tích hợp, dự báo sửa sau hai ngày; phải xác nhận tác động đến kiểm thử UAT trước 12:00 ngày kế tiếp.  
> **Quyết định yêu cầu:** có bổ sung chuyên gia tích hợp trong ba ngày để bảo vệ mốc UAT hay không; PM đề xuất phương án A, hạn chốt 15:00 ngày kế tiếp.  
> **Thay đổi từ kỳ trước:** số lỗi chặn giảm từ 3 xuống 1; rủi ro tồn kho tăng từ vàng lên đỏ.

Đây là **số liệu giả định để học cách báo cáo**, không phải chỉ tiêu hoặc trạng thái của một dự án thực tế. Trong thực tế, mỗi con số cần liên kết tới log kiểm thử, lịch và mã vấn đề.

## 5. Phân biệt đúng đối tượng phải theo dõi

| Đối tượng | Bản chất | Ví dụ trong ERP | Nơi ghi nhận |
|---|---|---|---|
| Rủi ro (Risk) | Sự kiện **có thể** xảy ra trong tương lai | Nhà cung cấp API có thể giao đặc tả chậm | Risk register với xác suất, tác động, chủ rủi ro, biện pháp giảm thiểu. |
| Vấn đề (Issue) | Trở ngại **đã xảy ra**, cần xử lý | Giao diện đơn hàng đang gửi trùng giao dịch | Issue log với mức ưu tiên, ảnh hưởng, chủ xử lý, ETA. |
| Lỗi (Defect) | Hành vi hệ thống sai so với yêu cầu hoặc kết quả mong đợi | Bút toán lên sai tài khoản tổng hợp | Defect tracker có bước tái hiện, mức nghiêm trọng, bản sửa, kết quả kiểm thử lại. |
| Yêu cầu thay đổi (Change request) | Đề xuất sửa phạm vi, thiết kế, chi phí hoặc kế hoạch được kiểm soát | Bổ sung luồng duyệt mua hàng ngoài baseline | CR log, phân tích tác động, người phê duyệt, phiên bản baseline mới. |
| Quyết định (Decision) | Kết luận có thẩm quyền giữa các phương án | Lùi mốc chốt dữ liệu hai ngày | Decision log ghi người duyệt, căn cứ, điều kiện, hiệu lực, việc triển khai. |
| Hành động (Action) | Công việc cụ thể để thực hiện phương án | Chạy lại nạp dữ liệu và ký biên bản đối soát | Action log với một owner, hạn, bằng chứng hoàn tất. |

Một tình huống có thể xuất hiện ở nhiều sổ nhưng cần **liên kết ID**, không tạo những câu chuyện độc lập. Ví dụ, lỗi DEF-104 gây vấn đề ISS-027; phương án sửa làm thay đổi lịch nên phát sinh CR-012; sau phê duyệt có quyết định DEC-008 và các nhiệm vụ ACT-*. Trạng thái được cập nhật ở nguồn tương ứng và tổng hợp về dashboard.

## 6. Cơ chế đưa vấn đề vượt cấp

### 6.1. Khi nào phải vượt cấp?

Không phải mọi vấn đề đều cần đến SteerCo. Trước hết trưởng luồng phân loại mức ảnh hưởng, xử lý trong quyền hạn và ấn định thời gian cập nhật. **Kích hoạt vượt cấp ngay khi có ít nhất một điều kiện**:

- Vượt thẩm quyền: cần ngân sách, đổi mốc/phạm vi, ưu tiên nguồn lực liên phòng ban hoặc chấp nhận ngoại lệ mà nhóm dự án không được tự quyết.
- Vượt khả năng xử lý: chủ luồng đã thử biện pháp hợp lý nhưng không thể gỡ phụ thuộc, hoặc các bên không thống nhất trách nhiệm/ưu tiên trong hạn cho phép.
- Vượt ngưỡng ảnh hưởng: rủi ro đến dữ liệu tài chính, an toàn thông tin, vận hành kinh doanh, tuân thủ, UAT hay go-live.
- Vượt thời hạn: cam kết khắc phục hoặc quyết định đã quá hạn; thời gian còn lại trước mốc chặn không đủ để chờ cuộc họp định kỳ.
- Sự cố đặc biệt: phát hiện rò rỉ dữ liệu, truy cập trái phép hoặc sự cố sản xuất; phải đồng thời kích hoạt **quy trình ứng cứu sự cố** của tổ chức và kênh lãnh đạo phù hợp.

Ví dụ một ma trận ưu tiên, cần được dự án thống nhất và hiệu chỉnh:

| Mức | Dấu hiệu | Hành động thông báo và điều hành tham khảo |
|---|---|---|
| P0 – khẩn cấp | Dịch vụ sản xuất trọng yếu ngừng hoạt động, nguy cơ mất/lộ dữ liệu, không bảo đảm sổ sách hoặc yêu cầu dừng cutover | Gọi ngay chỉ huy sự cố và đầu mối có thẩm quyền; mở kênh xử lý liên tục, cập nhật theo nhịp sự cố; không đợi SLA báo cáo tuần. |
| P1 – nghiêm trọng | Lỗi chặn UAT/go-live, phụ thuộc trên đường găng, sai lệch đối soát trọng yếu, nhiều luồng cùng bị ảnh hưởng | Thông báo PM/chủ luồng ngay khi xác nhận; đề xuất phương án và hạn quyết định trong ngày làm việc hoặc sớm hơn nếu gần mốc chặn. |
| P2 – đáng chú ý | Vấn đề có thể làm chậm một đầu việc nhưng còn phương án bù trong quyền hạn | Chủ luồng quản lý, cập nhật trong kỳ điều hành gần nhất; vượt cấp khi trễ hạn hoặc tăng ảnh hưởng. |
| P3 – thông thường | Hạng mục cục bộ, ảnh hưởng nhỏ, không chặn phụ thuộc | Theo dõi trong issue/action log, xử lý theo kế hoạch và xác minh khi đóng. |

Thời gian phản hồi, liên lạc ngoài giờ, phân cấp sự cố và cam kết giải quyết phải được quy định cụ thể trong **escalation matrix**. Không dùng bảng tham khảo này thay thế hợp đồng SLA, kế hoạch ứng cứu sự cố hoặc chính sách bảo mật.

### 6.2. Luồng xử lý chuẩn

**Bước 1 – Ghi nhận và xác thực.** Người phát hiện lập mã issue, mô tả hiện tượng, thời điểm phát hiện, phạm vi ảnh hưởng, bằng chứng, hệ thống/luồng liên quan. Xác minh số liệu, tránh báo động từ dữ liệu chưa kiểm chứng; tình huống khẩn cấp phải thông báo ngay cả khi đang điều tra.

**Bước 2 – Phân loại và giao chủ.** Trưởng luồng chỉ định **một issue owner** chịu trách nhiệm điều phối, xác định mức P0–P3, mốc cần được giải quyết, mức độ ảnh hưởng tới đường găng và các bộ phận phải tham gia. Owner có thể giao nhiều việc cho nhiều người nhưng không bỏ trống trách nhiệm tổng thể.

**Bước 3 – Xử lý ở cấp hiện tại.** Đưa ra ít nhất một phương án, chỉ rõ điều kiện, nỗ lực và thời gian thực hiện. Nếu vượt quyền hoặc ngưỡng, chuyển ngay bước tiếp theo; không kéo dài vì muốn tự giải quyết hết.

**Bước 4 – Lập gói vượt cấp.** PM tổng hợp sự thật đã xác minh, tác động, các lựa chọn, khuyến nghị và hạn quyết định. Xác định đúng người có thẩm quyền theo charter/ma trận phân quyền.

**Bước 5 – Ra quyết định và thông báo.** Người phê duyệt ghi rõ chọn phương án nào, điều kiện kèm theo, ai thực hiện, hạn hoàn tất, khi nào phải quay lại xin quyết định. Nếu cần CR, xử lý trong quy trình thay đổi trước khi sửa đường cơ sở. Nếu từ chối cả hai phương án, ghi rõ yêu cầu bổ sung dữ liệu và thời hạn.

**Bước 6 – Theo dõi và đóng.** Chủ xử lý cập nhật tiến độ theo nhịp cam kết. Người kiểm chứng xác nhận kết quả bằng dữ liệu, log, biên bản kiểm thử hoặc đối soát. Chỉ đóng issue khi tiêu chí hoàn tất được đáp ứng; nếu tái diễn phải mở lại hoặc tạo issue liên kết và xem xét nguyên nhân gốc.

Luồng thông tin thông thường là **nhóm thực hiện → trưởng luồng → PM hai phía / ban điều hành → CCB hoặc SteerCo / Sponsor theo thẩm quyền**. Với sự cố bảo mật và vận hành nghiêm trọng, nhánh thông báo khẩn chạy **song song** theo quy trình của tổ chức. Vượt cấp không có nghĩa là chuyển toàn bộ trách nhiệm xử lý cho lãnh đạo: issue owner vẫn theo đến cùng.

### 6.3. Hồ sơ vượt cấp đủ để người phê duyệt ra quyết định

| Trường | Câu hỏi phải trả lời |
|---|---|
| ID, mức, người chịu trách nhiệm | Đây là vấn đề nào? Ai đang điều phối và có thể trả lời ngay? |
| Hiện trạng và bằng chứng | Điều gì đã xảy ra, ảnh hưởng số lượng/giá trị/quy trình nào, số liệu kiểm chứng ở đâu? |
| Tác động dự báo | Nếu không quyết định trước hạn, mốc nào, chi phí nào, nghĩa vụ kiểm soát nào bị ảnh hưởng? |
| Căn nguyên và việc đã thử | Nguyên nhân đã xác minh hay chỉ là giả thuyết? Nhóm đã làm gì? |
| Phương án và đánh đổi | A/B/C khác nhau ra sao về thời gian, chi phí, chất lượng, kiểm soát và khả năng rollback? |
| Kiến nghị và thẩm quyền | PM/chủ nghiệp vụ đề xuất gì? Ai có quyền duyệt theo charter? |
| Thời hạn và hành động sau duyệt | Quyết định cần trước giờ/ngày nào, ai làm bước đầu và cách đo hoàn thành? |

Một thông báo kiểu "Dữ liệu chưa xong, cần lãnh đạo hỗ trợ" không đủ điều kiện ra quyết định. Thông báo hữu ích phải nêu được **điều cần phê duyệt**, **hệ quả của việc chậm quyết định** và **bằng chứng**.

## 7. Tình huống xuyên suốt: sai lệch đối soát trước go-live

**Giả định học tập:** tại mốc **T-8** (8 ngày trước go-live dự kiến), nhóm dữ liệu chạy thử chuyển đổi 10.000 khoản phải thu; 120 khoản sai lệch so với nguồn, tương đương **1,2% số khoản**, tổng chênh lệch giá trị **460 triệu đồng**. Kết quả đối chiếu chi tiết chưa được trưởng bộ phận tài chính xác nhận. Hạn khóa dữ liệu dự kiến là T-3. Nhóm kỹ thuật nghi ngờ trùng ánh xạ mã khách hàng, cần 3 ngày để sửa, nạp lại và kiểm tra; nguyên nhân vẫn đang xác minh.

**Diễn biến điều hành đúng:**

1. **Phát hiện:** đầu mối dữ liệu mở ISS-027 mức P1, đính kèm danh sách 120 khoản sai lệch, kết quả tổng hợp theo tài khoản, nhật ký nạp và thời điểm chốt dữ liệu. Ghi riêng giả thuyết trùng mapping, không trình bày như nguyên nhân đã chắc chắn.
2. **Khoanh ảnh hưởng:** PM và chủ quy trình tài chính đánh giá nguy cơ không hoàn thành đối soát trước T-3, ảnh hưởng nghiệm thu dữ liệu và quyết định go/no-go. Đội kiểm thử kiểm tra những luồng nghiệp vụ liên quan, tránh coi dữ liệu tài chính là một vấn đề kỹ thuật đơn lẻ.
3. **Phương án:** (A) bổ sung nguồn lực để sửa ánh xạ, nạp lại toàn bộ tập bị ảnh hưởng, đối soát và kiểm thử hồi quy trước T-3; (B) nếu A không đáp ứng tiêu chí trước thời điểm chốt, đề xuất dịch mốc chuyển đổi và cập nhật kế hoạch phụ thuộc. Mọi phương án phải giữ yêu cầu đối soát và phê duyệt của tài chính; không bỏ qua sai lệch chưa giải thích.
4. **Vượt cấp:** PM trình SteerCo hoặc cấp được charter quy định để chốt khả năng bổ sung nguồn lực và thẩm quyền thay đổi mốc. Chủ dữ liệu/tài chính giữ quyền xác nhận dữ liệu; chỉ huy cutover theo dõi điều kiện khóa dữ liệu. Nêu hạn quyết định trước khi thời gian sửa còn lại không đủ.
5. **Theo dõi:** cập nhật ISS-027 theo ngày, gắn task sửa mapping, chạy nạp thử, đối soát và xác nhận của tài chính. Nếu đổi baseline, lập CR tương ứng và ghi quyết định có hiệu lực.
6. **Đóng:** chỉ khi đã có kết quả nạp lại, đối soát đạt tiêu chí được duyệt, các lỗi liên quan được kiểm thử lại và bên chịu trách nhiệm xác nhận. Nếu không đạt tại checkpoint T-3, kích hoạt nhánh go/no-go và phương án lùi/rollback theo quyền quyết định.

**Ví dụ gói trình lãnh đạo:**

| Mục | Nội dung |
|---|---|
| Mã và mức độ | ISS-027, P1; owner: trưởng luồng chuyển đổi dữ liệu |
| Sự thật | 120/10.000 khoản phải thu sai lệch (1,2%); giá trị chênh 460 triệu đồng; chưa có biên bản đối soát đạt |
| Mốc bị đe dọa | Khóa dữ liệu T-3; go-live T0 |
| Nguyên nhân | Đang điều tra nghi vấn ánh xạ trùng; chưa kết luận |
| Quyết định yêu cầu | Cho phép điều chuyển nguồn lực xử lý phương án A; nếu thất bại tại checkpoint, kích hoạt đánh giá thay đổi mốc theo phương án B |
| Hạn cần quyết định | Trước checkpoint phân bổ nguồn lực do PM và chỉ huy cutover xác định |
| Điều kiện đóng | Kết quả đối soát tài chính đạt chuẩn đã ký; kiểm thử lại đạt; có người phê duyệt |

Điểm cần học: **1,2% số khoản sai lệch không đồng nghĩa được phép chấp nhận 1,2% sai số tài chính**. Giá trị chênh lệch, tính trọng yếu, quy định kiểm soát và tiêu chí nghiệm thu dữ liệu mới quyết định có thể chuyển bước hay không.

## 8. Kết nối điều hành với các cổng chất lượng của ERP

Cơ chế họp và báo cáo cần đổi trọng tâm theo giai đoạn:

| Giai đoạn | Họp/báo cáo ưu tiên | Vấn đề thường phải vượt cấp |
|---|---|---|
| Lựa chọn giải pháp và khởi động | Quyền quyết định, phạm vi, kế hoạch nguồn lực, rủi ro nhà cung cấp | Không thống nhất mục tiêu, thay đổi ngân sách hoặc cam kết hợp đồng. |
| Khảo sát, fit–gap và thiết kế | Phê duyệt quy trình đích, chênh lệch, yêu cầu thay đổi | Hai bộ phận bất đồng chính sách dữ liệu, quy trình duyệt hoặc quyền sở hữu. |
| Cấu hình và tích hợp | Quản lý phụ thuộc, thiết kế interface, môi trường, quyền | Vướng đặc tả hệ thống vệ tinh, bảo mật hoặc phụ thuộc làm trễ đường găng. |
| Làm sạch và chuyển đổi dữ liệu | Mức hoàn thành làm sạch, đối soát theo đối tượng, vòng mock migration | Sai lệch trọng yếu, thiếu chủ dữ liệu ký, không đạt tiêu chí chốt. |
| SIT, E2E, UAT | Bao phủ nghiệp vụ, lỗi chặn, kết quả kiểm thử hồi quy, điều kiện nghiệm thu | Lỗi nghiệp vụ liên phòng ban chưa xử lý, tranh chấp về tiêu chí chấp nhận. |
| Cutover và go-live | Chốt checkpoint, danh sách điều kiện go/no-go, kế hoạch rollback | Dữ liệu/kiểm soát chưa đạt, thiếu xác nhận, điểm chặn nghiêm trọng tại cửa sổ chuyển đổi. |
| Hypercare và chuyển giao | Tồn đọng theo mức nghiêm trọng, SLA xử lý, mức ổn định vận hành | Giao dịch trọng yếu thất bại liên tục, vận hành không tiếp nhận được hoặc cần kéo dài hỗ trợ. |

Trước **go/no-go**, báo cáo phải đặt các điều kiện bắt buộc thành từng dòng có người xác nhận, ví dụ: đối soát tài chính, UAT của quy trình trọng yếu, tích hợp, phân quyền/SoD, khả năng sao lưu và phục hồi, đào tạo người dùng, kịch bản rollback và năng lực hỗ trợ. Một điều kiện chưa đạt phải có quyết định chính thức theo đúng quyền hạn; không tự động coi màu xanh tổng thể là giấy phép go-live.

## 9. Công cụ và mẫu vận hành tối thiểu

Không nhất thiết phải có phần mềm quản trị phức tạp. Dự án cần **một nguồn dữ liệu chính thức** (có thể là công cụ quản lý dự án và kho tài liệu hiện dùng) với quyền truy cập phù hợp, lịch sử sửa đổi, mã liên kết và người chịu trách nhiệm cập nhật. Tránh duy trì nhiều bảng sao chép số liệu không đồng bộ.

### 9.1. Các cột nên có trong issue/decision/action log

| Sổ | Trường tối thiểu |
|---|---|
| Issue | ID, mô tả, ngày phát hiện, luồng, mức độ, tác động, bằng chứng, owner, phương án, hạn, trạng thái, cấp đang xử lý, ngày cập nhật, liên kết defect/CR/decision. |
| Risk | ID, sự kiện có thể xảy ra, nguyên nhân, xác suất, tác động, trigger, chủ rủi ro, biện pháp phòng ngừa và ứng phó, trạng thái. |
| Decision | ID, câu hỏi quyết định, lựa chọn đã cân nhắc, người có thẩm quyền, ngày quyết định, nội dung đã phê duyệt, điều kiện, người thực thi, liên kết bằng chứng. |
| Action | ID, nguồn phát sinh (cuộc họp/issue/decision), hành động có thể kiểm chứng, một owner, hạn, trạng thái, kết quả và người xác nhận. |
| Change request | ID, lý do, phạm vi thay đổi, tác động lịch/chi phí/chất lượng/rủi ro, phân tích lựa chọn, cấp phê duyệt, quyết định và phiên bản baseline. |

### 9.2. Mẫu agenda cho cuộc họp PMO hằng tuần (60 phút)

| Phần | Thời lượng gợi ý | Kết quả bắt buộc |
|---|---:|---|
| Chốt số liệu baseline và RAG từ kỳ trước | 10 phút | Một phiên bản trạng thái được thống nhất, ghi rõ chỗ chưa xác nhận. |
| Rà đường găng, phụ thuộc, dữ liệu, tích hợp và kiểm thử | 15 phút | Danh sách lệch kế hoạch có owner/ETA. |
| Xử lý P0/P1, rủi ro tăng cấp và quyết định quá hạn | 20 phút | Phương án, hạn, người quyết định hoặc hồ sơ vượt cấp. |
| CR, nguồn lực và nội dung trình SteerCo | 10 phút | Quyết định thuộc PM và hồ sơ chuyển đúng cấp. |
| Đọc lại quyết định, việc mới và hạn | 5 phút | Sổ action/decision cập nhật và lịch checkpoint. |

Nếu không có mục cần quyết định, có thể rút ngắn họp và phát báo cáo bằng văn bản. Nếu có P0, bỏ lịch thông thường để kích hoạt kênh khẩn theo quy trình sự cố.

### 9.3. Mẫu thông điệp vượt cấp ngắn

> **Tiêu đề:** [P1][ISS-027] Sai lệch đối soát khoản phải thu – cần quyết định về nguồn lực trước checkpoint.  
> **Bằng chứng:** 120/10.000 khoản sai lệch, chênh 460 triệu đồng; file đối chiếu và log nạp liên kết trong ISS-027.  
> **Ảnh hưởng:** nguy cơ không khóa dữ liệu vào T-3, tác động go-live T0.  
> **Đã làm:** tách tập sai lệch, kiểm tra mapping, đang xác minh nguyên nhân.  
> **Lựa chọn:** A – bổ sung nguồn lực sửa/nạp/đối soát/kiểm thử lại; B – trình thay đổi mốc nếu không đáp ứng checkpoint.  
> **Kiến nghị:** chốt phương án A và điều kiện kích hoạt B; người có thẩm quyền theo charter phê duyệt.  
> **Sau quyết định:** trưởng luồng dữ liệu cập nhật kết quả mỗi ngày; chủ tài chính xác nhận đối soát; PM cập nhật đường găng.

Khi chia sẻ báo cáo ngoài nhóm được phân quyền, che dữ liệu cá nhân, thông tin tài khoản, chi tiết lỗi bảo mật và dữ liệu tài chính nhạy cảm; chỉ dẫn liên kết tới kho bằng chứng có kiểm soát quyền.

## 10. Đo hiệu quả và tránh những lỗi quản trị thường gặp

Có thể theo dõi một số chỉ số để cải tiến cơ chế, không dùng riêng chúng thay đánh giá chất lượng dự án:

- **Tỷ lệ quyết định đúng hạn:** số quyết định có kết quả trước hạn chia cho tổng quyết định đến hạn trong kỳ.
- **Thời gian từ phát hiện đến đưa đúng cấp:** đo theo mức P0/P1/P2; phát hiện chậm hoặc phân cấp sai làm tăng nguy cơ bỏ lỡ checkpoint.
- **Tuổi tồn đọng P1/P2:** số ngày vấn đề còn mở so với cam kết; rà thêm số lần gia hạn.
- **Tỷ lệ hoàn tất hành động đúng hạn:** theo owner và luồng; kiểm tra cả bằng chứng hoàn tất.
- **Độ ổn định của dự báo mốc:** mức chênh giữa dự báo qua các kỳ với mốc thực tế.
- **Tỷ lệ báo cáo được đối chứng nguồn:** chỉ số có định nghĩa, nguồn và thời điểm chốt rõ.

Các lỗi phổ biến và cách khắc phục:

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Họp nhiều nhưng không quyết định, không có owner | Việc cũ lặp lại, không tiến triển | Mọi cuộc họp phải có đầu ra, mã quyết định/hành động và hạn. |
| Chỉ báo cáo phần trăm hoàn thành | Che khuất lỗi chặn, phụ thuộc và chất lượng | Dùng baseline, bằng chứng nghiệm thu, dự báo và điểm chặn cụ thể. |
| Dồn P1/P0 đến SteerCo định kỳ | Mất cơ hội khắc phục trước mốc | Thiết lập kênh khẩn và thời hạn vượt cấp theo mức độ. |
| Đổi màu RAG bằng cảm nhận | Lãnh đạo không thấy rủi ro thực | Phê duyệt tiêu chí RAG, có người xác nhận và dấu vết số liệu. |
| "Đã escalated" đồng nghĩa "đã xử lý" | Chủ đề bị bỏ quên sau khi gửi email | Giữ issue owner, theo dõi đến lúc kiểm chứng và đóng. |
| Thay đổi mốc bằng thỏa thuận miệng | Mất kiểm soát baseline, hợp đồng và ngân sách | Dùng CR, quyết định có thẩm quyền, cập nhật lịch và truyền thông. |
| Chấp nhận dữ liệu/kiểm soát chưa đạt để kịp go-live | Tăng rủi ro hạch toán, bảo mật và gián đoạn | Áp dụng tiêu chí go/no-go, chữ ký chuyên môn và kịch bản dự phòng. |

## 11. Bài tập áp dụng và tự đối chiếu

**Tình huống:** một ngày trước khi khóa danh sách người dùng UAT, nhóm kiểm thử phát hiện vai trò "Nhân viên mua hàng" có thể vừa tạo đơn mua, vừa tự phê duyệt đơn vượt hạn mức. Trưởng luồng cấu hình cho rằng cần hai ngày để sửa và kiểm thử lại; chủ quy trình mua hàng cần hoàn tất UAT trong ngày kế tiếp. Trong khi đó, PM đang chuẩn bị báo cáo tuần cho SteerCo.

Hãy trả lời:

1. Đây là loại ghi nhận nào, cần liên kết thêm sổ nào, và ai phải được thông báo?
2. Khi nào đưa vấn đề vượt cấp? Báo cáo nên nêu gì ngoài tình trạng "UAT bị chậm"?
3. Những điều kiện nào cần kiểm chứng trước khi đóng vấn đề và trình go/no-go?

**Gợi ý tự đối chiếu:**

1. Ghi một **defect về phân quyền/SoD**, liên kết **issue** vì đã đe dọa lịch UAT và có thể phát sinh **risk** về kiểm soát khi vận hành. Thông báo trưởng luồng, PM, chủ quy trình mua hàng và đầu mối quản lý truy cập/kiểm soát nội bộ; xác định mức nghiêm trọng theo chính sách thực tế.
2. Vượt cấp sớm khi cần quyết định ưu tiên nguồn lực, đổi kế hoạch UAT hoặc có nguy cơ vi phạm kiểm soát không thuộc quyền PM tự chấp nhận. Hồ sơ phải ghi kịch bản tái hiện, nhóm quyền bị ảnh hưởng, tác động, phương án sửa–kiểm thử lại, mốc, người phê duyệt và thời hạn; không dùng việc "sẽ sửa sau" để mặc nhiên cho qua kiểm soát.
3. Kiểm tra cấu hình quyền đã sửa, kiểm thử âm tính với hành động không được phép, kiểm thử dương tính với vai trò hợp lệ, xác minh phân tách nhiệm vụ và ký xác nhận của chủ nghiệp vụ/kiểm soát có thẩm quyền. Chỉ khi tiêu chí và bằng chứng đạt mới đóng defect/issue; quyết định chuyển đổi hệ thống vẫn cần hội đồng go/no-go theo quy định.

## 12. Ghi nhớ để triển khai

Một cơ chế hiệu quả thường bắt đầu từ **năm thỏa thuận có thể kiểm tra**: (1) ai quyết định vấn đề gì; (2) cuộc họp nào dùng số liệu nào và tạo đầu ra gì; (3) tiêu chí RAG và ngưỡng vượt cấp được công bố trước; (4) mỗi vấn đề, quyết định và hành động có mã, owner, hạn và bằng chứng; (5) điều kiện nghiệm thu, cutover và go/no-go chỉ được xác nhận bởi đúng người có thẩm quyền.

Khi các thỏa thuận này hoạt động xuyên suốt từ fit–gap đến hypercare, dự án ERP có thể cảnh báo sớm, xử lý phụ thuộc liên phòng ban và bảo vệ chất lượng dữ liệu, phân quyền, tích hợp, kiểm thử cũng như tính liên tục vận hành.
