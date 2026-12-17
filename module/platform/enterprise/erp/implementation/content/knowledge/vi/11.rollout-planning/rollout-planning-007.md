# Nguồn lực dùng chung khi nhiều wave chạy song song

## 1. Vì sao phải quản lý nguồn lực dùng chung theo chương trình?

Trong **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*), thiết kế, cấu hình đến tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống (*cutover*), nghiệm thu và hỗ trợ vận hành. Với doanh nghiệp có nhiều pháp nhân, nhà máy, kho hoặc quốc gia, triển khai thường được chia thành nhiều **wave** (đợt triển khai). Các wave có thể kế thừa một thiết kế lõi và mẫu cấu hình chung, nhưng vẫn cần khảo sát, chuẩn bị dữ liệu, kiểm thử, đào tạo và chuyển đổi theo từng phạm vi.

Khi nhiều wave chạy song song, một số nguồn lực trở thành **nút thắt dùng chung**: kiến trúc sư giải pháp, chuyên gia tích hợp, chuyên gia dữ liệu, chuyên viên phân quyền, kiểm thử, quản lý thay đổi, chủ quy trình toàn doanh nghiệp, key user, người phê duyệt nghiệp vụ, nhóm hạ tầng và môi trường kiểm thử. Nếu từng wave tự lập kế hoạch và giữ lịch riêng, cùng một chuyên gia có thể bị đặt lịch ở hai workshop, hai đợt UAT hoặc hai cutover cùng thời điểm. Kết quả thường là chậm quyết định, chờ kiểm tra, chất lượng giảm, làm thêm giờ và phát sinh chi phí đối tác.

**Quản lý nguồn lực dùng chung** là quá trình tổng hợp nhu cầu theo vai trò/kỹ năng và khoảng thời gian, so sánh với năng lực khả dụng thực tế, phân bổ ưu tiên giữa các wave, giải quyết xung đột và cập nhật kế hoạch khi có thay đổi. Mục tiêu là đưa đúng năng lực vào đúng công việc ở đúng thời điểm, đồng thời bảo vệ các mốc trọng yếu và chất lượng triển khai.

Điều này cần được thực hiện ở cấp **chương trình triển khai ERP** (*program*), vì một quyết định phân bổ cho Wave A có thể làm ảnh hưởng Wave B, nhóm thiết kế lõi và cả hoạt động vận hành hiện tại. Quản lý dự án của từng wave vẫn chịu trách nhiệm giao đầu ra của wave mình; cấp chương trình điều phối các nguồn lực và phụ thuộc xuyên wave.

### 1.1. Phân biệt các khái niệm năng lực

| Khái niệm | Ý nghĩa trong kế hoạch ERP |
|---|---|
| **Nhu cầu nguồn lực (demand)** | Khối lượng công việc cần theo vai trò/kỹ năng, số lượng người và khoảng thời gian. |
| **Năng lực danh nghĩa (gross capacity)** | Thời gian theo lịch làm việc của nguồn lực trước khi trừ nghỉ phép, ngày lễ hoặc nhiệm vụ khác. |
| **Năng lực khả dụng ròng (net capacity)** | Phần thời gian thực tế có thể phân bổ sau khi trừ các cam kết đã biết như vận hành thường kỳ, họp quản trị, hỗ trợ và nghỉ phép. |
| **Phân bổ (allocation)** | Phần năng lực đã được dành cho một công việc/wave trong khoảng thời gian xác định. |
| **Nỗ lực (effort)** | Tổng lượng công lao động, thường tính bằng giờ hoặc ngày công; không đồng nghĩa với thời lượng lịch. |
| **Thời lượng (duration)** | Khoảng thời gian từ khi bắt đầu đến khi kết thúc một công việc, có thể bao gồm thời gian chờ. |
| **Năng lực dự phòng (buffer)** | Phần năng lực giữ lại để xử lý biến động, lỗi, việc khẩn cấp hoặc sai số ước tính. |
| **Nút thắt (bottleneck)** | Vai trò, cá nhân, môi trường hoặc quyết định có năng lực thấp hơn nhu cầu và có thể làm chậm nhiều công việc phía sau. |

Ví dụ, một chuyên gia tích hợp có 5 ngày làm việc trong tuần nhưng phải dành 1 ngày cho hỗ trợ hệ thống đang vận hành và 0,5 ngày cho quản trị/đào tạo nội bộ. Năng lực ròng có thể chỉ còn 3,5 ngày cho các wave. Nếu ba wave cùng yêu cầu người này tổng cộng 4,5 ngày, lịch đã quá tải dù lịch làm việc trên danh nghĩa vẫn có 5 ngày.

## 2. Xác định phạm vi nguồn lực phải điều phối

Không chỉ nhân sự đối tác mới cần quản lý tập trung. Một wave có thể bị chặn bởi người dùng nghiệp vụ, chủ dữ liệu hoặc môi trường do khách hàng quản lý. Danh mục nguồn lực cần bao gồm **người, năng lực chuyên môn, thời gian, tài sản dùng chung và quyền quyết định**.

### 2.1. Nhóm nhân sự dùng chung thường gặp

| Nhóm/vai trò | Công việc có thể dùng chung giữa các wave | Rủi ro khi thiếu năng lực |
|---|---|---|
| **Program manager/PMO** | Tổng hợp kế hoạch, ngân sách, phụ thuộc, rủi ro, quyết định và báo cáo chương trình. | Các wave lập lịch không đồng bộ, xung đột không được phát hiện sớm. |
| **Enterprise/process owner** | Giữ chuẩn quy trình lõi, giải quyết khác biệt nghiệp vụ, phê duyệt thiết kế To-Be. | Mỗi wave diễn giải quy trình khác nhau, khó hợp nhất dữ liệu và vận hành. |
| **Solution architect** | Duy trì kiến trúc chung, rà soát thiết kế, quyết định fit–gap và extension. | Thiết kế lệch chuẩn, tăng tùy biến và khó nâng cấp. |
| **Chuyên gia tích hợp** | Thiết kế API, mapping, kết nối ngân hàng, hóa đơn, kho vận và ứng dụng khác. | SIT bị chờ, lỗi giao diện lặp lại, ảnh hưởng nhiều wave. |
| **Chuyên gia dữ liệu/MDM** | Chuẩn hóa mã, mapping, migration, đối soát và xử lý chất lượng dữ liệu. | Sai số dư, mã trùng, thiếu dữ liệu hoặc tải dữ liệu không đúng lịch. |
| **An toàn thông tin/kiểm soát nội bộ** | Rà soát quyền, SoD, nhật ký, bảo mật và kiểm soát bắt buộc. | UAT/go-live bị chặn vì rủi ro chưa được chấp nhận. |
| **Test manager/QA** | Chuẩn hóa chiến lược kiểm thử, quản lý môi trường, regression và báo cáo lỗi. | Các wave kiểm thử không nhất quán, dùng chung môi trường gây va chạm. |
| **Change/training lead** | Lập kế hoạch truyền thông, đào tạo, tài liệu và đo mức sẵn sàng. | Người dùng không được đào tạo đúng lúc hoặc tài liệu không thống nhất. |
| **Key user/chủ quy trình địa phương** | Xác nhận yêu cầu, cung cấp dữ liệu, thực hiện UAT và ký nghiệm thu. | Không có người hiểu nghiệp vụ để ra quyết định hoặc kiểm thử đúng hạn. |
| **Cutover/release lead** | Điều phối lịch đóng/mở hệ thống, triển khai bản phát hành, rollback và hypercare. | Nhiều wave cùng cần cửa sổ chuyển đổi hoặc chuyên gia trực hỗ trợ. |
| **IT vận hành/nhà cung cấp** | Hạ tầng, giám sát, backup/restore, quyền truy cập và hỗ trợ sau go-live. | Không đủ người trực, không đủ môi trường hoặc không đáp ứng SLA. |

Một cá nhân có thể giữ nhiều vai trò trong chương trình nhỏ, nhưng khi lập kế hoạch phải tách **nhóm kỹ năng và thời gian cam kết** để tránh tính trùng năng lực. Chẳng hạn, solution architect đồng thời là trưởng tích hợp không thể được phân bổ toàn thời gian cho cả hai vai trò trong cùng một tuần.

### 2.2. Nguồn lực phi nhân sự

| Nguồn lực | Điều cần lập lịch |
|---|---|
| Môi trường DEV/SIT/UAT/PRE-PROD | Thời gian đặt chỗ, cửa sổ refresh, dữ liệu thử, phiên bản cấu hình và quyền truy cập. |
| Hệ thống nguồn và đối tác tích hợp | Lịch cấp sandbox, chứng thư, API, tài khoản thử, người hỗ trợ và cửa sổ kiểm thử đầu cuối. |
| Công cụ kiểm thử/chuyển đổi | License, năng lực xử lý, dung lượng, lịch chạy batch và thời gian kiểm tra kết quả. |
| Cửa sổ cutover | Thời gian dừng hệ thống cũ, backup, migration, đối soát, xác nhận và mở hệ thống. |
| Phòng đào tạo/thiết bị/tài khoản người dùng | Số lượng lớp, lịch ca làm, thiết bị và tài khoản theo vai trò. |
| Ngân sách và quyền phê duyệt | Hạn mức thuê ngoài, hợp đồng đối tác, license, chi phí đi lại và làm ngoài giờ. |

Môi trường kiểm thử có thể là nút thắt như nhân sự. Nếu hai wave cùng refresh dữ liệu hoặc triển khai bản cấu hình vào một môi trường UAT, dữ liệu và kết quả kiểm thử của wave còn lại có thể bị thay đổi. Cần có lịch đặt chỗ, quy tắc khóa phiên bản, người quản trị và phương án môi trường dự phòng.

## 3. Lập bản đồ nhu cầu theo wave, vai trò và thời gian

Tổng số ngày công của toàn chương trình chưa đủ để chứng minh có đủ người. Điều quyết định là **nhu cầu xuất hiện vào tuần nào, cần kỹ năng nào, ở địa điểm nào và có thể thay thế bằng ai**.

### 3.1. Bắt đầu từ cấu trúc công việc của từng wave

Mỗi wave cần một kế hoạch có đầu ra và phụ thuộc rõ, chẳng hạn:

1. Khởi động, xác nhận phạm vi, khảo sát As-Is và fit–gap.
2. Thiết kế To-Be, thống nhất biến thể, xác nhận dữ liệu và tích hợp.
3. Cấu hình, phát triển, phân quyền và chuẩn bị môi trường.
4. Làm sạch, mapping, tải thử và đối soát dữ liệu.
5. SIT, kiểm thử hồi quy, sửa lỗi và UAT liên phòng ban.
6. Đào tạo, truyền thông, diễn tập cutover và chuẩn bị vận hành.
7. Cutover, go-live, hypercare, chuyển giao và đóng wave.

Từ WBS (*Work Breakdown Structure*), ước tính nhu cầu theo **vai trò/kỹ năng** thay vì chỉ gán tên một cá nhân. Một đầu việc “đối soát dữ liệu tồn kho” có thể cần chuyên gia dữ liệu, chủ dữ liệu kho, kế toán giá vốn và key user; không thể tính toàn bộ là một loại nguồn lực “ERP consultant”.

### 3.2. Tạo ma trận nhu cầu theo tuần

Ma trận nhu cầu có thể dùng ngày công, giờ hoặc FTE theo tuần. Mỗi dòng nên có:

- Mã wave, công việc, đầu ra và WBS ID.
- Vai trò/kỹ năng bắt buộc, mức seniority, địa điểm và ngôn ngữ nếu có.
- Ngày bắt đầu/kết thúc sớm nhất và muộn nhất; phụ thuộc trước/sau.
- Nỗ lực dự kiến theo từng tuần, không chỉ tổng ngày công.
- Người chịu trách nhiệm, người phối hợp và người phê duyệt.
- Mức ưu tiên, mức độ linh hoạt về lịch và hệ quả nếu trễ.
- Giả định, độ tin cậy ước tính và năng lực thay thế.

Ví dụ một vai trò cần 6 ngày công trong 3 tuần không có nghĩa có thể phân bổ tùy ý 2 ngày mỗi tuần. Nếu 4 ngày phải tập trung trước SIT để chốt mapping, lịch cần thể hiện đỉnh nhu cầu đó.

### 3.3. Phân biệt effort, duration và thời gian chờ

Giả sử một chuyên gia dữ liệu cần 4 ngày công để mapping, kiểm tra và sửa dữ liệu. Nếu chuyên gia chỉ có thể dành 50% thời gian cho wave, công việc có thể kéo dài khoảng 8 ngày làm việc, chưa kể thời gian chờ chủ dữ liệu cung cấp file hoặc phê duyệt mapping. Nếu hai công việc phụ thuộc tuần tự, thời gian lịch có thể dài hơn tổng effort.

Khi lập lịch phải ghi riêng:

- **Effort:** số giờ/ngày công thực hiện.
- **Duration:** số ngày lịch dự kiến để hoàn tất theo mức phân bổ.
- **Wait time:** thời gian chờ đầu vào, phê duyệt, môi trường hoặc đối tác.
- **Availability:** phần thời gian nguồn lực có thể dành cho công việc.

Không dùng phép cộng ngày công để suy ra ngày go-live. Lịch phải thể hiện phụ thuộc và đường găng (*critical path*).

### 3.4. Gom nhu cầu thành hồ sơ năng lực chương trình

PMO tổng hợp nhu cầu của tất cả wave thành một **resource demand profile** theo tuần/tháng. Nên có cả:

- Nhu cầu cơ sở theo kế hoạch đã duyệt.
- Nhu cầu dự báo theo rủi ro hoặc thay đổi có khả năng xảy ra.
- Năng lực đã cam kết cho hoạt động vận hành và các dự án khác.
- Các đỉnh nhu cầu gắn với design authority, SIT, UAT, migration rehearsal, cutover và hypercare.

Phải dùng cùng một lịch làm việc và đơn vị đo. Nếu wave tại các quốc gia có ngày nghỉ, múi giờ hoặc lịch ca khác nhau, hồ sơ chương trình cần giữ lịch riêng nhưng tổng hợp được năng lực theo người và kỹ năng.

## 4. Tính năng lực khả dụng và mức dự phòng

### 4.1. Tính năng lực ròng

Với một nguồn lực hoặc nhóm kỹ năng trong một kỳ:

\[
\text{Năng lực ròng} = \text{Năng lực theo lịch} - \text{Nghỉ/vắng mặt} - \text{Vận hành thường kỳ} - \text{Cam kết khác}
\]

Trong đó:

- Năng lực theo lịch lấy từ lịch làm việc thực tế, không mặc định mọi người có 5 ngày/tuần.
- Nghỉ phép, ngày lễ, đào tạo bắt buộc và công tác phải được phản ánh.
- Vận hành thường kỳ gồm hỗ trợ hệ thống đang chạy, xử lý sự cố, bảo trì và trực.
- Cam kết khác gồm dự án khác, quản trị, họp bắt buộc và nhiệm vụ đã được phân công.

Nếu một chuyên gia làm 5 ngày/tuần, nghỉ 0,5 ngày, dành 1 ngày hỗ trợ hệ thống cũ và 0,5 ngày cho hoạt động quản trị, năng lực ròng cho các wave chỉ còn **3 ngày/tuần**.

### 4.2. Tỷ lệ sử dụng và dự phòng

\[
\text{Tỷ lệ sử dụng} = \frac{\text{Nhu cầu đã phân bổ}}{\text{Năng lực ròng}} \times 100\%
\]

Tỷ lệ trên 100% cho thấy quá tải theo kỳ. Tỷ lệ sát 100% trong nhiều tuần liên tiếp cũng là tín hiệu rủi ro vì không còn không gian xử lý sự cố, hỗ trợ và sai số ước tính. Không nên lập kế hoạch mặc định mọi chuyên gia ở mức 100% liên tục.

**Dự phòng** cần được xác định theo độ bất định và mức quan trọng của vai trò. Các vai trò có nhiều phụ thuộc hoặc khó thay thế thường cần buffer lớn hơn; công việc lặp lại có ước tính tốt có thể cần ít hơn. Không áp dụng một tỷ lệ dự phòng giống nhau cho mọi vai trò và mọi wave.

Ví dụ, chương trình đặt mục tiêu chỉ phân bổ 80% năng lực ròng của chuyên gia tích hợp cho kế hoạch cơ sở, giữ 20% cho sự cố và việc phát sinh. Đây là giả định lập kế hoạch minh họa; PMO cần hiệu chỉnh bằng dữ liệu thực tế, chính sách tổ chức và mức rủi ro.

### 4.3. Năng lực theo nhóm kỹ năng và năng lực thay thế

Tổng số người không phản ánh đúng năng lực. Ba nhân sự mới chưa chắc thay thế được một kiến trúc sư có kinh nghiệm thiết kế tích hợp lõi hoặc một chủ dữ liệu có quyền xác nhận số dư. Nên phân cấp năng lực:

| Mức | Mô tả sử dụng trong lập kế hoạch |
|---|---|
| **L1 – Hỗ trợ** | Thực hiện tác vụ theo hướng dẫn, cần người kiểm tra. |
| **L2 – Độc lập** | Tự thực hiện công việc chuẩn, xử lý tình huống thường gặp. |
| **L3 – Chuyên gia** | Thiết kế/giải quyết vấn đề phức tạp, rà soát và hướng dẫn người khác. |
| **L4 – Quyết định/chủ sở hữu** | Có thẩm quyền xác nhận chuẩn, rủi ro hoặc quyết định nghiệp vụ thuộc phạm vi. |

Mức L1–L4 là thang tham khảo nội bộ, cần được tổ chức định nghĩa. Không thể dùng một người L1 để thay vai trò L4 chỉ vì cùng tên kỹ năng. Cần xác định **primary và backup** cho vai trò trọng yếu, điều kiện bàn giao và thời gian cần để backup đủ năng lực.

## 5. Phân bổ nguồn lực và giải quyết xung đột giữa các wave

Khi tổng nhu cầu vượt năng lực, PMO không nên tự động lấy người từ wave có PM ít tiếng nói hơn. Cần có tiêu chí ưu tiên minh bạch và quyết định ở cấp có quyền điều phối.

### 5.1. Nguyên tắc ưu tiên

Có thể dùng các tiêu chí sau để đánh giá công việc:

1. **Điều kiện bắt buộc và rủi ro:** yêu cầu pháp lý, kiểm soát kế toán, bảo mật, an toàn hoặc điều kiện go/no-go.
2. **Đường găng và tác động dây chuyền:** công việc chặn nhiều đầu ra, ảnh hưởng các wave sau hoặc mốc dùng chung.
3. **Mức sẵn sàng:** wave đã đủ dữ liệu, quyết định, môi trường và người dùng để sử dụng nguồn lực ngay chưa?
4. **Giá trị kinh doanh và cam kết:** lợi ích, yêu cầu hợp đồng, mùa vụ, ngày ngừng hệ thống cũ và cam kết với đơn vị.
5. **Khả năng thay thế và chuyển lịch:** có thể đổi người, thuê bổ sung, làm song song hoặc dời một đầu việc mà không tăng rủi ro không?

Không nên ưu tiên chỉ vì wave nào đã bắt đầu trước hoặc có nhiều công việc đã chi tiền. Cũng không nên chuyển người khỏi một công việc kiểm soát trọng yếu chỉ để giữ một mốc báo cáo đẹp.

### 5.2. Các cách xử lý khi quá tải

| Phương án | Khi phù hợp | Điều kiện và rủi ro cần kiểm soát |
|---|---|---|
| **Dịch chuyển lịch/leveling** | Công việc không nằm trên đường găng hoặc có thể thực hiện ở tuần khác. | Kiểm tra phụ thuộc, cửa sổ môi trường, lịch key user và tác động các mốc sau. |
| **Tách công việc để làm song song** | Có đầu việc độc lập và giao diện bàn giao rõ. | Chốt ownership, chuẩn tài liệu và kiểm tra tích hợp; không chia nhỏ một quyết định cần duy nhất chủ sở hữu. |
| **Dùng backup/đào tạo chéo** | Công việc có quy trình chuẩn, có người dự phòng đạt năng lực. | Có thời gian chuyển giao, rà soát chất lượng và quyền truy cập phù hợp. |
| **Bổ sung nguồn lực đối tác/thị trường** | Kỹ năng có thể mua ngoài hoặc tăng đội trong thời hạn cần thiết. | Kiểm tra năng lực, onboarding, quyền dữ liệu, chi phí, hợp đồng và thời gian làm quen. |
| **Giảm phạm vi hoặc chuyển giai đoạn** | Phần việc không bắt buộc cho wave hiện tại và có quyết định nghiệp vụ. | Phải đánh giá ảnh hưởng mục tiêu, hợp đồng, kiểm soát và tiêu chí nghiệm thu. |
| **Dời mốc wave** | Không còn phương án an toàn để đáp ứng lịch. | Tính lại chi phí, phụ thuộc, mùa vụ, nguồn lực và truyền thông; phê duyệt thay đổi baseline. |

Việc chia sẻ nguồn lực không nên biến thành việc một chuyên gia tham gia quá nhiều cuộc họp nhưng không có thời gian tạo đầu ra. Lịch phân bổ phải bao gồm **thời gian chuẩn bị, thực hiện, rà soát và bàn giao**, không chỉ thời lượng cuộc họp.

### 5.3. Resource leveling và resource smoothing

- **Resource leveling:** điều chỉnh ngày bắt đầu/kết thúc dựa trên năng lực có hạn; có thể làm thay đổi đường găng hoặc ngày hoàn tất chương trình.
- **Resource smoothing:** điều chỉnh công việc trong phần dự trữ để giảm đỉnh tải mà vẫn giữ mốc cuối đã định, nếu các phụ thuộc cho phép.

Ví dụ, workshop thiết kế Wave C có thể dịch một tuần trong khi chờ kiến trúc sư rảnh và vẫn nằm trong float. Đây có thể là smoothing. Nếu phải dời kiểm thử hoặc go-live vì nguồn lực không đủ, đó là leveling và cần đánh giá lại mốc.

### 5.4. Quy tắc đặt chỗ và xác nhận cam kết

Đối với vai trò khan hiếm, nên đặt chỗ theo **khoảng thời gian và đầu ra**, không giữ lịch mơ hồ “khi cần sẽ hỗ trợ”. Một booking cần có:

- Wave/WBS và kết quả cần hoàn thành.
- Vai trò/kỹ năng, người chính và người dự phòng.
- Thời gian bắt đầu/kết thúc, tỷ lệ phân bổ và lịch làm việc.
- Điều kiện đầu vào để booking được kích hoạt.
- Người xác nhận và ngày phải tái xác nhận.
- Quy tắc hủy/nhả chỗ khi wave chưa sẵn sàng.

Booking chưa đủ điều kiện không nên giữ kín năng lực vô thời hạn. Ví dụ, nếu key user chưa có dữ liệu và kịch bản UAT, PM wave phải đưa ra ngày sẵn sàng; nếu không đạt ngày đó, PMO có thể tái phân bổ nguồn lực theo quy tắc đã thống nhất.

## 6. Quản lý các vai trò và cửa sổ thời gian dễ trở thành nút thắt

Một số năng lực chỉ cần trong thời gian ngắn nhưng có thể chặn cả wave. Lập lịch theo từng vai trò giúp nhận diện đỉnh tải trước khi nó trở thành sự cố.

### 6.1. Kiến trúc sư và chủ quy trình toàn doanh nghiệp

Kiến trúc sư giải pháp và global process owner thường tham gia ở các mốc thiết kế, xử lý fit–gap, quyết định biến thể và phê duyệt thay đổi. Nhiều wave có thể cần cùng một người trong workshop hoặc design authority.

Cách quản lý:

- Chuẩn hóa template và nguyên tắc kiến trúc để giảm số buổi phải giải thích lại.
- Gom các quyết định chung thành phiên họp có agenda, tài liệu đọc trước và người có quyền quyết định.
- Phân biệt quyết định dùng chung với quyết định địa phương; giao local process owner xử lý nội dung đã được ủy quyền.
- Chỉ escalates vấn đề vượt ranh giới chuẩn, có rủi ro hoặc ảnh hưởng nhiều wave.
- Bảo đảm thời gian rà soát thiết kế, không đặt workshop liên tục khiến chuyên gia không có thời gian phản hồi.

### 6.2. Chuyên gia dữ liệu và chủ dữ liệu nghiệp vụ

Migration thường có các đợt tải thử, làm sạch, đối soát và tải chính thức. Một nhóm dữ liệu dùng chung có thể phải xử lý nhiều bộ master data; key user và kế toán từng wave cũng phải xác nhận số liệu.

Cần lập lịch theo:

- Loại dữ liệu và chủ dữ liệu: khách hàng, nhà cung cấp, vật tư, tài khoản, tồn kho, công nợ, số dư.
- Mốc cung cấp file, freeze dữ liệu nguồn, mapping, tải thử, đối soát và ký xác nhận.
- Số vòng sửa dự kiến, độ phức tạp, khối lượng bản ghi và chất lượng nguồn.
- Phụ thuộc với thiết kế mã chung và quyết định chuẩn hóa toàn doanh nghiệp.

Không xếp lịch hai đợt migration chính thức cùng lúc nếu chúng dùng chung người kiểm soát, môi trường hoặc công cụ và chưa có cơ chế tách dữ liệu/rollback. Việc key user bận vận hành cũng cần được phản ánh trong năng lực, không giả định họ sẵn sàng toàn thời gian.

### 6.3. Test manager, môi trường và key user

Nhu cầu kiểm thử thường tập trung vào SIT, UAT, regression và diễn tập cutover. Có thể dùng một nhóm QA chung để chuẩn hóa phương pháp, nhưng **người xác nhận nghiệp vụ phải thuộc phạm vi quy trình tương ứng**.

Lập lịch gồm:

- Phiên bản build/configuration và thời điểm môi trường ổn định.
- Thời gian refresh, nạp dữ liệu và khóa môi trường.
- Ca test, tester, key user, người sửa lỗi và người retest.
- Thời gian phân tích lỗi và kiểm thử hồi quy.
- Lịch tránh trùng các kỳ chốt sổ, kiểm kê hoặc mùa cao điểm của đơn vị.

Không nên xếp UAT của nhiều wave vào cùng một tuần nếu cùng một nhóm key user hoặc chủ quy trình phải xác nhận. Nếu có thể dùng tester thay thế, cần xác định họ được đào tạo và có quyền xác nhận ở mức nào.

### 6.4. Cutover lead và đội hypercare

Các wave có thể muốn go-live cùng kỳ để giảm thời gian chuyển đổi tổng thể, nhưng nhóm cutover và chuyên gia phân hệ thường chỉ có thể trực một số địa điểm tại một thời điểm. Cần kiểm tra:

- Cửa sổ đóng/mở hệ thống cũ và hệ thống mới.
- Mức độ sẵn sàng của migration, tích hợp, đối soát và người phê duyệt.
- Đội trực kỹ thuật, nghiệp vụ, đối tác và người có quyền quyết định rollback.
- Nhu cầu hỗ trợ song song cho wave mới và hệ thống đã go-live trước đó.
- Khả năng tách lịch go-live để không làm suy giảm hỗ trợ cho đơn vị đang vận hành.

Sau go-live, không mặc định đội triển khai được rút ngay sang wave tiếp theo. Hypercare cần đủ người để xử lý lỗi, theo dõi KPI, đối soát và chuyển giao; điều kiện kết thúc phải dựa trên tiêu chí ổn định đã thống nhất.

## 7. Cơ chế quản trị, phân quyền và nhịp điều phối

### 7.1. Cấp quản trị và quyền quyết định

| Cấp | Thành phần điển hình | Quyết định |
|---|---|---|
| **Wave team** | PM wave, workstream lead, key user và đối tác. | Ưu tiên nội bộ wave trong phạm vi nguồn lực đã cam kết; báo sớm xung đột. |
| **Resource/PMO forum** | Program manager, resource manager, PM các wave và trưởng nhóm chuyên môn. | Cân đối nhu cầu–năng lực, đề xuất điều chuyển, leveling và phương án bổ sung. |
| **Design authority/functional council** | Global process owner, solution architect, chủ dữ liệu và kiểm soát. | Giải quyết quyết định chuẩn dùng chung, thiết kế và ngoại lệ xuyên wave. |
| **Steering committee** | Nhà tài trợ, lãnh đạo nghiệp vụ, CNTT, tài chính và lãnh đạo đối tác. | Phê duyệt thay đổi lớn về ngân sách, phạm vi, mốc, nguồn lực trọng yếu và rủi ro. |

Ma trận thẩm quyền phải nêu rõ ai được phân bổ người, ai duyệt làm ngoài giờ/thuê thêm, ai có quyền đổi mốc go-live và ai chấp thuận thay đổi baseline. Resource manager không tự ý lấy người khỏi một wave nếu điều đó vượt quyền hoặc làm thay đổi cam kết đã ký.

### 7.2. RACI cho điều phối nguồn lực

| Hoạt động | Program manager/PMO | PM wave | Resource owner/line manager | Steering committee |
|---|---|---|---|---|
| Tổng hợp nhu cầu và năng lực | A/R | R | C | I |
| Xác nhận kỹ năng và người khả dụng | C | C | A/R | I |
| Đề xuất phân bổ giữa wave | A/R | C | C | I |
| Cam kết lịch cho từng wave | A | R | R | I |
| Xử lý quá tải trong ngưỡng ủy quyền | A/R | C | R | I |
| Điều chuyển làm đổi mốc/ngân sách lớn | R | C | C | A |
| Theo dõi và cập nhật dự báo | A/R | R | R | I |

R = thực hiện, A = chịu trách nhiệm cuối cùng, C = tham vấn, I = được thông báo. Mỗi hoạt động nên có một A duy nhất theo cấu trúc quản trị đã chọn. Nếu resource owner quản lý nhân sự nhưng không quản lý ngân sách đối tác, phải bổ sung người có thẩm quyền thương mại vào RACI.

### 7.3. Nhịp họp và cập nhật

- **Hằng tuần:** PM wave cập nhật nhu cầu 4–8 tuần tới, tình trạng booking, thay đổi phạm vi, nghỉ phép, phụ thuộc và rủi ro.
- **Resource forum hằng tuần hoặc hai tuần một lần:** xem heatmap năng lực, xử lý quá tải, xác nhận điều chuyển và quyết định các booking còn tranh chấp.
- **Hằng tháng:** steering committee xem xu hướng năng lực, chi phí, mốc chương trình, rủi ro thiếu kỹ năng và quyết định thuê ngoài/điều chỉnh wave.
- **Trước các cổng trọng yếu:** tái xác nhận nguồn lực trước design sign-off, SIT, UAT, migration rehearsal, cutover và kết thúc hypercare.

Khi có thay đổi lớn như wave dời lịch, đối tác rút chuyên gia hoặc phát sinh lỗi dữ liệu diện rộng, phải cập nhật dự báo ngay theo ngưỡng cảnh báo, không chờ kỳ báo cáo kế tiếp.

## 8. Ví dụ lập kế hoạch nguồn lực cho ba wave song song

### 8.1. Bối cảnh và giả định

Một doanh nghiệp triển khai ERP cho ba wave:

- **Wave A:** pháp nhân đã hoàn tất thiết kế, chuẩn bị SIT và migration rehearsal.
- **Wave B:** đang cấu hình, phát triển tích hợp và chuẩn bị dữ liệu.
- **Wave C:** bắt đầu khảo sát chi tiết, workshop thiết kế và xác nhận quy trình.

Ba wave dùng chung một solution architect tích hợp và một nhóm chuyên gia dữ liệu. Lịch làm việc minh họa là 5 ngày/tuần; các con số dưới đây là **ngày công trong một tuần cao điểm**, đã loại trừ nghỉ phép và vận hành thường kỳ.

Năng lực ròng được xác nhận:

| Nhóm nguồn lực | Năng lực ròng/tuần | Ghi chú |
|---|---:|---|
| Kiến trúc sư tích hợp (1 người) | 5 ngày công | Người duy nhất có quyền chốt thiết kế tích hợp lõi trong ví dụ. |
| Chuyên gia dữ liệu (2 người) | 8 ngày công | Mỗi người có 4 ngày cho chương trình sau khi trừ nhiệm vụ khác. |
| Test manager (1 người) | 4 ngày công | Còn 1 ngày cho quản trị và hỗ trợ hoạt động khác. |
| Key user nghiệp vụ dùng chung | 6 ngày công | Tổng năng lực của nhóm đại diện được các đơn vị xác nhận. |

### 8.2. Nhu cầu ở tuần cao điểm

| Nhóm nguồn lực | Wave A | Wave B | Wave C | Tổng nhu cầu | Năng lực ròng | Chênh lệch |
|---|---:|---:|---:|---:|---:|---:|
| Kiến trúc sư tích hợp | 2 | 3 | 2 | **7** | 5 | **-2** |
| Chuyên gia dữ liệu | 2 | 3 | 4 | **9** | 8 | **-1** |
| Test manager | 2 | 2 | 1 | 5 | 4 | **-1** |
| Key user nghiệp vụ | 2 | 3 | 2 | 7 | 6 | **-1** |

Nếu chỉ xem tổng ngày công cả chương trình, mức thiếu có thể bị che khuất. Ma trận theo tuần cho thấy bốn nhóm nguồn lực đều quá tải trong cùng giai đoạn; đặc biệt kiến trúc sư tích hợp là nút thắt có thể chặn cả Wave B và C.

### 8.3. Phương án cân bằng

PMO rà soát điều kiện sẵn sàng và phụ thuộc:

1. Wave C chưa có đủ mapping và quyết định từ chủ quy trình để thực hiện toàn bộ workshop tích hợp. Có thể dời 2 ngày công thiết kế tích hợp của Wave C sang tuần kế tiếp mà không làm đổi mốc đầu ra đang nằm trên đường găng.
2. Wave A cần kiến trúc sư rà soát hai ngày cho SIT; đây là đầu việc chặn kiểm thử và migration rehearsal nên giữ lịch.
3. Wave B cần ba ngày tích hợp; hai ngày còn lại có thể giao cho chuyên gia dự phòng của đối tác sau khi người này được kiến trúc sư hướng dẫn và xác nhận phạm vi.
4. Nhóm dữ liệu có thể dịch một phần công việc chuẩn hóa của Wave C sang tuần sau; giữ đủ người xác nhận dữ liệu và đối soát cho Wave A.
5. Test manager ưu tiên kế hoạch SIT của Wave A, chuẩn hóa test pack dùng lại cho Wave B; một QA đã được đào tạo có thể chuẩn bị dữ liệu test cho B nhưng test manager vẫn giữ quyền rà soát.
6. Key user của Wave C chỉ tham gia các quyết định thiết kế cần thiết trong tuần; dời buổi review không chặn các công việc độc lập khác.

Phân bổ sau cân bằng minh họa:

| Nhóm nguồn lực | Wave A | Wave B | Wave C | Tổng nhu cầu mới | Năng lực/nguồn bổ sung | Trạng thái |
|---|---:|---:|---:|---:|---:|---|
| Kiến trúc sư tích hợp | 2 | 2 (1 ngày kiến trúc sư + 1 ngày chuyên gia backup) | 1 | 4 ngày của kiến trúc sư + 1 ngày backup; còn 1 ngày buffer | 5 + 1 | Đạt nếu backup được xác nhận năng lực và review. |
| Chuyên gia dữ liệu | 2 | 3 | 3 (1 ngày chuyển sang tuần sau) | 8 | 8 | Đạt; Wave C còn 1 ngày công được tái lập lịch. |
| Test manager | 2 | 1 | 1 | 4 | 4 | Đạt; QA khác chuẩn bị test data cho Wave B. |
| Key user nghiệp vụ | 2 | 2 | 2 | 6 | 6 | Đạt; một buổi review Wave B được chuyển lịch trong tuần. |

Đây là phương án giả định để minh họa cách điều phối, không phải khuyến nghị luôn dời Wave C. Trước khi xác nhận phải kiểm tra lịch mới, thời gian bàn giao backup, điều kiện dữ liệu và ảnh hưởng đến mốc wave. Nếu việc dời một ngày làm chậm đường găng hoặc vi phạm thời điểm bắt buộc, cần trình phương án khác lên cấp có thẩm quyền.

### 8.4. Điều cần ghi trong quyết định điều phối

- Nêu rõ vai trò/người được điều chuyển, wave nhận và wave nhường, khoảng thời gian, đầu ra và tỷ lệ phân bổ.
- Xác nhận ai chịu trách nhiệm rà soát chất lượng và quyền phê duyệt.
- Ghi lại mốc nào thay đổi, mốc nào không đổi, dự trữ tiến độ còn lại và giả định.
- Cập nhật chi phí đối tác/thuê ngoài, điều khoản hợp đồng và quyền truy cập.
- Đặt ngày kiểm tra lại sau một tuần; nếu backup không đạt hoặc đầu vào chậm, kích hoạt phương án dự phòng.

## 9. Dashboard và chỉ số kiểm soát nguồn lực

Dashboard cấp chương trình cần trả lời nhanh: **nhu cầu đang ở đâu, năng lực nào thiếu, xung đột nào sắp xảy ra, quyết định nào cần đưa ra và hậu quả nếu không hành động**.

| KPI | Cách đo | Ý nghĩa quản trị |
|---|---|---|
| **Tỷ lệ sử dụng năng lực theo vai trò** | Nhu cầu đã phân bổ / năng lực ròng trong kỳ. | Phát hiện quá tải và năng lực còn trống; cần xem theo tuần và kỹ năng. |
| **Số tuần/vai trò quá tải** | Đếm kỳ có nhu cầu vượt năng lực hoặc vượt ngưỡng sử dụng đã quy định. | Nhận diện nút thắt kéo dài, không chỉ một đỉnh ngắn. |
| **Tỷ lệ booking được xác nhận** | Booking đã được resource owner xác nhận / tổng booking cần xác nhận. | Đánh giá độ tin cậy của lịch. |
| **Tỷ lệ thay đổi phân bổ** | Booking bị đổi sau khi xác nhận / tổng booking đã xác nhận. | Cho thấy độ ổn định của kế hoạch và chất lượng dự báo. |
| **Tỷ lệ đầu việc trễ do thiếu nguồn lực** | Đầu việc trễ có nguyên nhân thiếu năng lực / tổng đầu việc trễ. | Phân biệt vấn đề năng lực với vấn đề đầu vào, chất lượng hoặc quyết định. |
| **Tỷ lệ sử dụng backup** | Công việc do backup đảm nhiệm và đạt chuẩn / tổng công việc có kế hoạch backup. | Đánh giá khả năng thay thế thực tế. |
| **Chi phí nguồn lực ngoài kế hoạch** | Chi phí thuê bổ sung, làm thêm giờ, công tác hoặc kéo dài hợp đồng so với baseline. | Theo dõi tác động tài chính của quá tải và thay đổi wave. |
| **Tỷ lệ bàn giao/hypercare đủ người** | Vị trí trực có người đủ năng lực / vị trí trực yêu cầu. | Kiểm soát rủi ro sau go-live. |

Không nên dùng tỷ lệ sử dụng cao làm KPI thành tích cá nhân. Một nhóm ở 100% liên tục có thể đang quá tải và làm tăng lỗi, nghỉ việc hoặc phụ thuộc một người. Dashboard cần hiển thị cả **năng lực ròng, mức dự phòng, độ tin cậy của dự báo và các mốc đang bị chặn**.

### 9.1. Heatmap năng lực

Ví dụ quy ước minh họa cho heatmap:

| Mức | Điều kiện tham khảo | Hành động |
|---|---|---|
| **Xanh** | Nhu cầu không vượt năng lực và còn buffer theo ngưỡng chương trình. | Duy trì booking, tái xác nhận theo chu kỳ. |
| **Vàng** | Nhu cầu gần chạm ngưỡng, dự phòng mỏng hoặc có đầu vào chưa chắc chắn. | Kiểm tra phụ thuộc, xác nhận backup, xem xét dời việc linh hoạt. |
| **Đỏ** | Nhu cầu vượt năng lực, thiếu vai trò bắt buộc hoặc booking xung đột. | Escalate, quyết định leveling/bổ sung người/đổi mốc; ghi người chịu trách nhiệm. |

Ngưỡng phần trăm cụ thể phải được PMO và resource owner thống nhất. Không áp dụng một mức 80% hay 90% cho mọi vai trò mà không xét độ bất định và tính khan hiếm.

## 10. Rủi ro và phương án dự phòng

| Rủi ro | Dấu hiệu sớm | Phương án quản lý |
|---|---|---|
| **Phụ thuộc một chuyên gia** | Mọi quyết định kiến trúc hoặc mapping đều chờ một người. | Chỉ định backup, chuẩn hóa tài liệu, đào tạo chéo và giới hạn số việc phụ thuộc người đó. |
| **Đánh giá quá cao năng lực ròng** | Lịch có 5 ngày nhưng không trừ vận hành, họp và nghỉ phép. | Xác nhận capacity với line manager theo kỳ; dùng dữ liệu timesheet/lịch thực tế nếu phù hợp. |
| **Nhu cầu wave thay đổi muộn** | CR, dữ liệu thiếu, lỗi SIT làm tăng đỉnh tải. | Forecast rolling, buffer theo vai trò, trigger tái lập kế hoạch và quản lý thay đổi. |
| **Key user không có thời gian** | Workshop/UAT bị hủy, câu hỏi chờ phản hồi. | Cam kết thời gian từ lãnh đạo đơn vị, chỉ định người thay thế và tránh mùa cao điểm. |
| **Chia sẻ môi trường gây va chạm** | Refresh hoặc deploy của wave này ghi đè dữ liệu wave khác. | Booking môi trường, quản lý release, snapshot/backup và lịch freeze. |
| **Thuê bổ sung nhưng không kịp onboarding** | Chuyên gia mới thiếu hiểu biết về kiến trúc và dữ liệu. | Tính thời gian onboarding, tài liệu chuẩn, người hướng dẫn và review trước khi giao đầu việc trọng yếu. |
| **Điều chuyển làm giảm chất lượng** | Người mới tiếp quản không hiểu quyết định hoặc bối cảnh. | Checklist handover, log quyết định, tiêu chí chất lượng và thời gian overlap. |
| **Wave chạy đồng thời trong hypercare** | Đội triển khai vừa xử lý sự cố go-live vừa phải chuẩn bị UAT/cutover wave khác. | Lập đội hypercare riêng hoặc điều chỉnh khoảng cách go-live; giữ mức trực tối thiểu. |
| **Không có quyền quyết định khi xung đột** | PM các wave tranh người nhưng không ai chốt ưu tiên. | Ma trận thẩm quyền, thời hạn escalation và tiêu chí ưu tiên đã thống nhất. |

### 10.1. Kịch bản dự phòng cho vai trò trọng yếu

Với mỗi vai trò khan hiếm, lập kế hoạch tối thiểu gồm:

- Người chính và backup, mức năng lực hiện tại, kỹ năng còn thiếu.
- Công việc có thể chuyển giao và công việc chỉ người có thẩm quyền mới được làm.
- Tài liệu cần có: kiến trúc, quyết định, mapping, hướng dẫn vận hành, danh sách issue.
- Thời gian overlap để bàn giao và người xác nhận chất lượng.
- Điều kiện kích hoạt backup: nghỉ đột xuất, quá tải, rủi ro sức khỏe hoặc thay đổi hợp đồng đối tác.
- Kế hoạch thay thế cấp hai nếu cả người chính và backup không sẵn sàng.

Không ghi tên backup chỉ để hoàn thiện biểu mẫu. Cần có thời gian huấn luyện và kiểm tra khả năng thực hiện trước khi phụ thuộc vào họ trong SIT/UAT hoặc cutover.

## 11. Quy trình xử lý khi nhu cầu vượt năng lực

Khi heatmap xuất hiện trạng thái đỏ, PMO cần kích hoạt một quy trình nhất quán:

1. **Xác nhận dữ liệu:** kiểm tra nhu cầu, lịch, mức phân bổ, năng lực ròng, booking và giả định của các wave.
2. **Xác định nguyên nhân:** thiếu người, thiếu kỹ năng, lịch trùng, đầu vào chậm, công việc phát sinh hay ước tính sai?
3. **Đánh giá tác động:** xác định đầu việc bị chặn, đường găng, mốc go-live, chi phí, chất lượng và wave phụ thuộc.
4. **Lập phương án:** leveling/smoothing, backup, thuê ngoài, tách việc, đổi thứ tự, giảm phạm vi hoặc dời wave.
5. **Rà soát rủi ro và thẩm quyền:** kiểm tra điều kiện kiểm soát, hợp đồng, ngân sách, quyền điều chuyển và người phải ký.
6. **Ra quyết định và truyền thông:** ghi rõ phương án được chọn, người chịu trách nhiệm, mốc mới và các booking bị thay đổi.
7. **Cập nhật baseline và theo dõi:** cập nhật lịch, resource plan, forecast, chi phí và kiểm tra lại tại ngày đã định.

~~~~mermaid
flowchart TD
    A[Phát hiện quá tải hoặc xung đột booking] --> B[PMO xác nhận demand và net capacity]
    B --> C[Đánh giá nguyên nhân, đường găng và rủi ro]
    C --> D[Lập phương án leveling, backup, thuê ngoài hoặc đổi mốc]
    D --> E{Trong thẩm quyền đã ủy quyền?}
    E -- Có --> F[Resource owner và PMO phê duyệt]
    E -- Không --> G[Trình steering committee]
    G --> H{Quyết định}
    H -- Chấp thuận --> F
    H -- Yêu cầu sửa --> D
    H -- Từ chối --> I[Giữ baseline và lập phương án khác]
    F --> J[Cập nhật booking, lịch, chi phí và truyền thông]
    I --> J
    J --> K[Theo dõi kết quả và tái dự báo]
~~~~

Nếu không có phương án nào đáp ứng điều kiện an toàn hoặc kiểm soát, quyết định đúng có thể là **dời mốc**. Không nên ép người làm quá tải hoặc cắt bỏ UAT, đối soát dữ liệu, kiểm tra quyền và diễn tập cutover để giữ lịch.

## 12. Checklist lập kế hoạch nguồn lực dùng chung

### Trước khi khởi động các wave

- [ ] Xác định các wave, phạm vi, lịch mục tiêu và quan hệ phụ thuộc.
- [ ] Có WBS và đầu ra theo từng giai đoạn cho từng wave.
- [ ] Lập danh mục vai trò/kỹ năng, nguồn lực nội bộ, đối tác và tài sản dùng chung.
- [ ] Xác định resource owner, người chính, backup và thẩm quyền điều phối.
- [ ] Chốt lịch làm việc, nghỉ phép, vận hành thường kỳ và các cam kết khác.
- [ ] Ước tính demand theo tuần/tháng, vai trò và mức độ tin cậy.

### Trước mỗi giai đoạn trọng yếu

- [ ] Xác nhận nguồn lực theo design, SIT, migration, UAT, cutover và hypercare.
- [ ] Xác nhận dữ liệu, môi trường, quyền truy cập và người phê duyệt đã sẵn sàng.
- [ ] Kiểm tra booking trùng, mức sử dụng, buffer và các vai trò nút thắt.
- [ ] Xác nhận backup đủ năng lực, có tài liệu và thời gian handover.
- [ ] Rà soát lịch key user theo mùa vụ, kỳ chốt sổ, kiểm kê và vận hành.
- [ ] Xác nhận chi phí, hợp đồng và thẩm quyền khi cần bổ sung nguồn lực.

### Trong quá trình thực hiện

- [ ] Cập nhật actual effort, forecast còn lại và thay đổi nhu cầu.
- [ ] Theo dõi heatmap, booking chưa xác nhận và đầu việc bị chặn.
- [ ] Ghi nhận quyết định điều chuyển, tác động wave và baseline mới.
- [ ] Kiểm tra không giảm chất lượng kiểm thử, đối soát, phân quyền hoặc cutover.
- [ ] Tái dự báo sau CR, lỗi diện rộng, thay đổi đối tác hoặc dời mốc.

## 13. Bài tập áp dụng và tự đối chiếu

### Tình huống

Một chương trình ERP có ba wave A, B, C. Trong tuần chuẩn bị SIT, một chuyên gia tích hợp có **5 ngày công khả dụng**. Nhu cầu dự kiến là A cần 2 ngày, B cần 2 ngày, C cần 3 ngày. Chuyên gia là người duy nhất được giao rà soát thiết kế tích hợp lõi. Wave A có dữ liệu và môi trường sẵn sàng; Wave B còn chờ một mapping từ đối tác; Wave C chưa hoàn tất quyết định quy trình. Một chuyên gia backup có thể hỗ trợ cấu hình nhưng chưa được xác nhận đủ năng lực phê duyệt thiết kế.

Hãy trả lời:

1. Tổng nhu cầu và mức thiếu là bao nhiêu? Tại sao không thể phân bổ đủ 7 ngày công cho người có 5 ngày khả dụng?
2. Nên ưu tiên công việc nào trong tuần này? Đầu việc nào có thể dịch chuyển và cần điều kiện gì?
3. Có thể giao backup tự ký duyệt thiết kế tích hợp không? Cần làm gì để sử dụng backup an toàn?
4. Nếu Wave B không cung cấp mapping đúng hạn, cần cập nhật resource plan và lịch như thế nào?
5. Nêu các bằng chứng cần có trước khi PMO xác nhận lịch mới.

### Gợi ý tự đối chiếu

1. Nhu cầu là **2 + 2 + 3 = 7 ngày công**, vượt năng lực **2 ngày công**. Phân bổ 7 ngày cho một người chỉ có 5 ngày làm việc là quá tải; việc ghi lịch không làm tăng năng lực thực.
2. Giữ phần rà soát chặn SIT của A vì A đã sẵn sàng và có phụ thuộc rõ. B chỉ dùng thời gian tích hợp khi mapping đã được xác nhận; C có thể dời phần workshop/thiết kế tích hợp vì quyết định quy trình chưa hoàn tất, nếu không làm đổi đường găng hoặc mốc bắt buộc. Cần kiểm tra lại lịch và người tham gia.
3. Không giao backup tự phê duyệt nếu chưa có năng lực/thẩm quyền. Có thể giao cấu hình, chuẩn bị tài liệu và kiểm tra theo hướng dẫn; kiến trúc sư chính vẫn rà soát và ký. Nếu muốn backup đảm nhiệm độc lập, phải đào tạo, đánh giá và ủy quyền rõ.
4. Ghi mapping là điều kiện đầu vào, cập nhật forecast và booking; không giữ chuyên gia chờ vô thời hạn. Dịch công việc B sang khoảng thời gian sau khi mapping sẵn sàng và đánh giá ảnh hưởng SIT/đường găng; nếu tác động mốc, trình quyết định.
5. Cần có demand theo WBS, năng lực ròng đã xác nhận, trạng thái mapping/môi trường, lịch và phụ thuộc, phương án backup, người phê duyệt, chi phí và biên bản quyết định điều phối.

**Điểm cần ghi nhớ:** Khi nhiều wave ERP chạy song song, kế hoạch chỉ đáng tin khi nối được **nhu cầu theo vai trò và thời gian** với **năng lực ròng đã xác nhận**. PMO cần nhìn trước các đỉnh tải, bảo vệ vai trò nút thắt, phân bổ theo mức sẵn sàng và tác động đường găng, đồng thời có backup, buffer và cơ chế ra quyết định khi xung đột. Việc điều phối tốt giúp nhiều wave tận dụng chung chuẩn và chuyên gia mà vẫn giữ chất lượng kiểm thử, dữ liệu, kiểm soát và hỗ trợ sau go-live.
