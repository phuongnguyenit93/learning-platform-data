# Thời hạn hỗ trợ, mức dịch vụ và điều kiện chuyển sang vận hành

## 1. Vì sao cần thỏa thuận hỗ trợ ngay trong phạm vi đối tác triển khai ERP?

Một hệ thống ERP có thể đã vượt qua kiểm thử, được phê duyệt Go-live và cho phép người dùng đăng nhập, nhưng doanh nghiệp vẫn chưa chắc đã sẵn sàng tự vận hành. Những giao dịch đầu tiên trên môi trường thật có thể phát sinh sai lệch công nợ, lỗi tích hợp, phân quyền thiếu, khối lượng xử lý lớn hơn dự kiến hoặc tình huống nghiệp vụ chưa xuất hiện khi kiểm thử. Nếu hợp đồng chỉ ghi “nhà cung cấp hỗ trợ sau triển khai” mà không định nghĩa thời hạn, cách tiếp nhận sự cố và tiêu chí bàn giao, doanh nghiệp dễ rơi vào khoảng trống trách nhiệm.

Trong phạm vi **ERP_IMPLEMENTATION**, công việc của đối tác không dừng ở lựa chọn giải pháp, fit–gap, cấu hình và tích hợp. Nó còn liên quan đến di chuyển, đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống, nghiệm thu và hỗ trợ người dùng sau khi vận hành thật. Vì vậy, **phạm vi công việc của đối tác (Statement of Work – SOW)** và các phụ lục dịch vụ cần làm rõ ba nhóm cam kết:

1. **Thời hạn:** hỗ trợ bắt đầu và kết thúc khi nào, theo mốc thời gian hay theo điều kiện đạt được, có gia hạn và chuyển tiếp ra sao.
2. **Mức dịch vụ:** tiếp nhận yêu cầu qua kênh nào, vào giờ nào, phân loại mức nghiêm trọng, thời gian phản hồi/khôi phục/xử lý, cơ chế chuyển cấp và bằng chứng đo lường.
3. **Điều kiện chuyển giao:** ai nhận trách nhiệm vận hành, cần tài liệu và năng lực gì, những lỗi nào được phép tồn, dựa trên chứng cứ nào để ký biên bản.

Những điều khoản này phải gắn với **phân chia trách nhiệm doanh nghiệp – đối tác ERP – nhà cung cấp nền tảng – bên vận hành hạ tầng và tích hợp**. Không nên mặc nhiên giao mọi sự cố cho một bên chỉ vì lỗi được người dùng nhìn thấy trên màn hình ERP.

### Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt **hypercare**, bảo hành/khắc phục lỗi theo hợp đồng, bảo trì, hỗ trợ ứng dụng thường xuyên và nghĩa vụ của nhà cung cấp nền tảng.
- Xác định rõ phạm vi, thời hạn và mức dịch vụ có thể đo lường trong SOW hoặc phụ lục hỗ trợ.
- Tính và diễn giải các chỉ tiêu SLA, phân biệt phản hồi, khôi phục, giải quyết triệt để và thời gian dừng hệ thống.
- Thiết kế cơ chế phối hợp xử lý sự cố ERP giữa nghiệp vụ, CNTT, đối tác, nhà cung cấp hạ tầng và bên tích hợp.
- Xây dựng **cổng điều kiện thoát hypercare và tiếp nhận vận hành (operational handover)** dựa trên bằng chứng.
- Xử lý tình huống còn lỗi, còn chênh lệch dữ liệu hoặc chưa đủ tài liệu khi thời hạn hỗ trợ sắp hết.

## 2. Các giai đoạn cần phân biệt

Những thuật ngữ trong thực tế có thể khác nhau theo hợp đồng; điều quan trọng là định nghĩa chính xác **đầu ra, ngày hiệu lực và quyền lợi/nghĩa vụ** của từng giai đoạn.

| Giai đoạn | Mục tiêu | Hoạt động điển hình | Điều kiện chuyển giai đoạn |
| --- | --- | --- | --- |
| **Chuẩn bị Go-live và cutover** | Đưa hệ thống vào hoạt động theo kế hoạch có kiểm soát | Đóng băng dữ liệu, nạp cuối, đối soát, cấu hình tích hợp, phân quyền, diễn tập/rollback | Go/No-Go được phê duyệt và các tiêu chí cutover đạt |
| **Hypercare – hỗ trợ tăng cường** | Ổn định giao dịch thực tế sau Go-live | Bố trí chuyên gia trực, xử lý sự cố ưu tiên, đối soát hằng ngày, hướng dẫn người dùng, theo dõi tích hợp | Đạt tiêu chí thoát hypercare và bên nhận đã sẵn sàng |
| **Bảo hành/khắc phục lỗi triển khai** | Khắc phục lỗi thuộc trách nhiệm bàn giao đã thỏa thuận | Sửa lỗi cấu hình, mã tùy biến, tích hợp hoặc tài liệu theo cam kết | Hết thời hạn hoặc hoàn thành nghĩa vụ theo điều khoản áp dụng |
| **Hỗ trợ và bảo trì thường xuyên (BAU/AMS)** | Duy trì hệ thống ổn định theo quy trình vận hành | Service desk, giám sát, quản lý sự cố, yêu cầu dịch vụ, bản vá, thay đổi được phê duyệt | Tiếp tục theo hợp đồng vận hành và các kỳ đánh giá dịch vụ |

**BAU** viết tắt của *Business as Usual* (vận hành thường nhật); **AMS** là *Application Management Services* (dịch vụ quản trị và hỗ trợ ứng dụng). Trong một dự án, hypercare và bảo hành có thể diễn ra **đồng thời**. Việc kết thúc hypercare không đương nhiên kết thúc bảo hành, và việc bắt đầu BAU không có nghĩa toàn bộ lỗi tồn đọng được xóa khỏi trách nhiệm của đối tác.

### 2.1. Phân biệt bốn mốc thường bị nhầm

- **Go-live:** hệ thống bắt đầu xử lý giao dịch thực tế theo quyết định của người có thẩm quyền.
- **Nghiệm thu hạng mục/giai đoạn:** bên có thẩm quyền xác nhận các sản phẩm bàn giao đáp ứng tiêu chí cụ thể; có thể kèm danh sách tồn đọng được chấp thuận.
- **Thoát hypercare:** doanh nghiệp và đối tác xác nhận vận hành đủ ổn định để giảm mức hỗ trợ tăng cường.
- **Kết thúc nghĩa vụ hợp đồng:** căn cứ các điều khoản nghiệm thu, thanh toán, bảo hành, hỗ trợ và các nghĩa vụ còn hiệu lực; không suy ra chỉ từ ngày Go-live.

SOW phải ghi rõ các mốc trên liên hệ với nhau thế nào. Ví dụ: “Hypercare bắt đầu từ thời điểm Go-live được xác nhận, dự kiến bốn tuần; kết thúc sau khi đạt cổng chất lượng và ký biên bản chuyển giao; nếu chưa đạt thì áp dụng cơ chế gia hạn/khắc phục đã thỏa thuận.” Câu này vẫn cần bổ sung **điều kiện đo lường, trách nhiệm và phương án chi phí khi kéo dài** để có thể thực thi.

## 3. Xác định thời hạn hỗ trợ và điểm kích hoạt

### 3.1. Điều khoản thời gian tối thiểu

| Nội dung | Cần ghi trong SOW/phụ lục | Rủi ro nếu bỏ trống |
| --- | --- | --- |
| **Mốc bắt đầu** | Sau quyết định Go-live hay sau biên bản nghiệm thu nào; ngày, giờ và múi giờ | Mỗi bên tính thời hạn hỗ trợ từ một ngày khác nhau |
| **Thời lượng dự kiến** | Số ngày/tuần, tính ngày lịch hay ngày làm việc; hỗ trợ theo từng đợt rollout | Hiểu nhầm bốn tuần thành 20 hay 28 ngày |
| **Khung giờ trực** | 8×5, mở rộng theo ca hoặc 24×7; ngày lễ, múi giờ, địa điểm trực | Sự cố cuối tuần không biết ai nhận |
| **Quy mô nhân sự** | Vai trò, số người, mức độ hiện diện/on-call, người thay thế, năng lực ngôn ngữ | Cam kết “có chuyên gia hỗ trợ” nhưng không bảo đảm năng lực xử lý |
| **Gia hạn** | Điều kiện kích hoạt, người phê duyệt, đơn giá và cơ chế không để gián đoạn hỗ trợ | Chưa đạt tiêu chí nhưng đội hỗ trợ đã rút |
| **Giảm dần hỗ trợ** | Điều kiện chuyển từ hỗ trợ trực tiếp sang từ xa; lịch chuyển ca | Rút người khi nhóm vận hành chưa tiếp nhận |
| **Thời gian tồn tại nghĩa vụ sau bàn giao** | Xử lý ticket mở, bảo hành, lỗi ẩn, bảo mật, dữ liệu, hỗ trợ đối soát | Tồn đọng bị coi như trách nhiệm mới của doanh nghiệp |
| **Hợp đồng kế tiếp** | BAU do bên nào cung cấp; ngày hiệu lực, điều kiện chuyển ticket | Khoảng trống dịch vụ giữa dự án và vận hành |

Các thời lượng như “4 tuần hypercare” hoặc “12 tháng bảo hành” chỉ là **ví dụ thường dùng để thiết kế phương án**, không phải chuẩn bắt buộc. Điều kiện thực tế phụ thuộc phạm vi triển khai, số địa điểm, mùa cao điểm nghiệp vụ, nghĩa vụ hợp đồng và khả năng tiếp nhận.

### 3.2. Triển khai theo nhiều đợt: tính hỗ trợ theo đối tượng

Nếu một chương trình ERP có ba đợt Go-live cho ba công ty con, cần chỉ rõ thời hạn hypercare bắt đầu **riêng theo từng đợt**, hay dùng một giai đoạn hỗ trợ chung với năng lực tăng cường. Một đợt đã ổn định không nên tự động kết thúc hỗ trợ cho đợt đang nạp dữ liệu và đối soát.

Nên dùng bảng theo dõi gồm **mã đợt triển khai, phạm vi phân hệ/đơn vị, ngày Go-live, ngày dự kiến thoát, tiêu chí, owner và tình trạng bàn giao**. Khi có thay đổi ngày Go-live, cập nhật lịch trực, hợp đồng bên liên quan và kỳ kế toán/kho cần đối soát.

### 3.3. Ranh giới bảo hành và yêu cầu thay đổi

Không gọi mọi yêu cầu mới là “lỗi cần sửa miễn phí”; cũng không tự coi mọi vấn đề sau Go-live là “yêu cầu nâng cấp tính phí”. Cần cách phân loại dựa trên **baseline được phê duyệt**:

- **Defect (lỗi):** hệ thống không đáp ứng yêu cầu/thiết kế/tiêu chí chấp nhận đã thống nhất, trong điều kiện và phạm vi phù hợp.
- **Change Request (yêu cầu thay đổi):** phát sinh yêu cầu hoặc quy tắc mới so với baseline; cần đánh giá tác động, phê duyệt và điều khoản giá/tiến độ.
- **Service Request (yêu cầu dịch vụ):** đề nghị thao tác theo quy trình vận hành như cấp quyền, chạy báo cáo định kỳ hoặc hỗ trợ người dùng.
- **Incident (sự cố):** suy giảm hoặc gián đoạn dịch vụ đang hoạt động, cần khôi phục nhanh; nguyên nhân có thể là lỗi sản phẩm, dữ liệu, vận hành hoặc hạ tầng.
- **Problem (vấn đề nguyên nhân gốc):** điều tra nguyên nhân của một hay nhiều sự cố và đề xuất giải pháp lâu dài.

Một incident có thể cần workaround để khôi phục trước, rồi tiếp tục theo dõi problem hoặc defect để sửa tận gốc. **Khôi phục dịch vụ** và **đóng nghĩa vụ khắc phục lỗi** không phải lúc nào là cùng một việc.

## 4. Phạm vi đối tác: bao gồm, loại trừ và phụ thuộc

### 4.1. Danh mục dịch vụ phải chỉ ra hành động cụ thể

| Nhóm dịch vụ ERP | Công việc cần xét đưa vào phạm vi hỗ trợ | Điểm bàn giao hoặc ranh giới cần ghi |
| --- | --- | --- |
| **Ứng dụng, cấu hình và quy trình** | Phân tích sự cố nghiệp vụ, sửa cấu hình thuộc phạm vi, hỗ trợ xử lý chứng từ lỗi | Ai được phê duyệt thay đổi cấu hình trên production, ai làm kiểm thử hồi quy |
| **Mã tùy biến và báo cáo** | Chẩn đoán/sửa lỗi tính toán, logic mở rộng, báo cáo tùy biến | Nguồn mã, tài liệu, quyền triển khai, tương thích phiên bản, bên chịu bảo trì |
| **Tích hợp liên hệ thống** | Giám sát giao diện, xử lý hàng đợi, bản tin lỗi, gửi lại, đối soát nguồn–đích | Ai sở hữu ERP, middleware, hệ thống nguồn, khóa kết nối và cơ chế chống trùng |
| **Dữ liệu và tài chính** | Tra soát dữ liệu sau chuyển đổi, hỗ trợ chạy đối soát, sửa lỗi mapping/ETL | Chủ dữ liệu xác nhận giá trị đúng; ai được thực hiện chỉnh sửa dữ liệu |
| **Phân quyền và kiểm soát** | Xử lý lỗi vai trò, giới hạn quyền, phê duyệt, lịch sử thao tác | Bộ phận nghiệp vụ/kiểm soát quyết quyền cấp; IT áp dụng và kiểm chứng |
| **Nền tảng, cơ sở dữ liệu, hạ tầng** | Theo dõi khả dụng, dung lượng, sao lưu, phục hồi, hiệu năng theo hợp đồng | SaaS, cloud, on-premises có thể do các bên khác nhau chịu trách nhiệm |
| **Hướng dẫn và hỗ trợ người dùng** | Service desk, hướng dẫn quy trình, cập nhật FAQ, đào tạo bổ sung do lỗi triển khai | Kênh người dùng gửi yêu cầu; giới hạn số buổi và đối tượng |
| **Giám sát và điều hành vận hành** | Trực sự cố, họp điều phối, báo cáo SLA, theo dõi backlog, escalation | Người trực của từng bên, cơ chế đánh giá chất lượng dịch vụ |

Mỗi mục dịch vụ nên có các trường: **bên thực hiện – bên chịu trách nhiệm cuối cùng – người phê duyệt – đầu ra – thời hạn – khung giờ – giới hạn phạm vi – cách chấm nghiệm thu**.

### 4.2. Loại trừ phạm vi phải rõ và có phương án xử lý

Ví dụ có thể loại trừ nâng cấp major version, phát triển tính năng chưa được phê duyệt, làm sạch dữ liệu lịch sử ngoài phạm vi chuyển đổi, vận hành mạng nội bộ, sửa lỗi thiết bị đầu cuối hoặc các giao diện chưa đưa vào SOW. Nhưng với mỗi loại trừ, cần xác định:

1. **Bên nào thực hiện** và kênh chuyển yêu cầu.
2. **Bên nào phối hợp chẩn đoán** để không đẩy toàn bộ trách nhiệm qua lại giữa các bên.
3. **Ai quyết định** khi sự cố có nhiều nguyên nhân hoặc chưa rõ nguồn lỗi.
4. **Rủi ro và chi phí phát sinh** được báo cáo, phê duyệt theo quy trình nào.

Ví dụ, đối tác ERP không vận hành mạng của doanh nghiệp, nhưng vẫn có thể có nghĩa vụ cung cấp log và phối hợp xác định lỗi API do mạng. Việc “không thuộc phạm vi sửa mạng” không có nghĩa họ không cần phối hợp điều tra theo SOW.

### 4.3. Phân biệt nhà cung cấp sản phẩm và đối tác triển khai

Trong mô hình ERP SaaS, nhà cung cấp phần mềm có thể cam kết khả dụng hạ tầng và nền tảng theo hợp đồng dịch vụ riêng, trong khi đối tác triển khai chịu trách nhiệm cấu hình, tùy biến và hỗ trợ nghiệp vụ. Với hệ thống on-premises, doanh nghiệp hoặc nhà vận hành hạ tầng có thể chịu phần máy chủ, lưu trữ, mạng và sao lưu.

SOW phải tránh **cam kết vượt quyền kiểm soát**. Đối tác triển khai khó có thể bảo đảm 99,9% uptime toàn hệ thống nếu họ không kiểm soát môi trường sản xuất. Thay vào đó, định nghĩa nghĩa vụ **giám sát, phối hợp, chẩn đoán, chuyển cấp và thời gian xử lý phần thuộc quyền kiểm soát của họ**, đồng thời dẫn chiếu các SLA nền tảng liên quan.

## 5. Định nghĩa SLA, SLO, OLA và các mốc thời gian

**SLA (Service Level Agreement)** là cam kết mức dịch vụ có thể đo lường giữa bên cung cấp và bên nhận. **SLO (Service Level Objective)** là mục tiêu đo lường cụ thể, có thể nằm trong SLA hoặc được dùng để theo dõi nội bộ. **OLA (Operational Level Agreement)** là thỏa thuận phối hợp giữa các nhóm tham gia cung cấp dịch vụ, ví dụ L1, L2, L3, hạ tầng và tích hợp.

Với mỗi chỉ tiêu, cần ghi rõ **đơn vị đo, điểm bắt đầu/kết thúc, lịch tính thời gian, nguồn dữ liệu, ngoại lệ và người xác nhận**.

### 5.1. Không được đánh đồng các mốc xử lý ticket

| Mốc | Ý nghĩa thực tế | Bằng chứng |
| --- | --- | --- |
| **Tiếp nhận/ghi nhận (acknowledgement)** | Hệ thống hoặc người trực xác nhận đã nhận yêu cầu | Mã ticket, thời điểm tạo, thông báo tiếp nhận |
| **Phản hồi có ý nghĩa (first meaningful response)** | Nhân sự được phân công bắt đầu xử lý, xác định mức độ và bước tiếp theo; khác thông báo tự động | Nhận xét trong ticket, người phụ trách và kế hoạch ban đầu |
| **Khôi phục dịch vụ (restore/recovery)** | Giao dịch hoặc chức năng trọng yếu hoạt động trở lại trong trạng thái kiểm soát được, có thể qua workaround hợp lệ | Kết quả kiểm tra nghiệp vụ và xác nhận của owner |
| **Khắc phục triệt để (permanent resolution)** | Nguyên nhân đã được sửa, kiểm thử và triển khai phù hợp, không còn cần workaround | Bằng chứng sửa lỗi, kiểm thử hồi quy, biên bản xác nhận |
| **Đóng ticket (closure)** | Sau xác nhận hoặc cơ chế đóng được định nghĩa, hồ sơ đủ thông tin | Trạng thái, nguyên nhân, giải pháp, người chấp nhận, liên kết problem/defect |

Một email “đã nhận” phát tự động **không nên tự được tính** là phản hồi có ý nghĩa nếu SLA hứa người thực sự bắt đầu chẩn đoán. Tương tự, đánh dấu ticket là “resolved” trong hệ thống quản lý yêu cầu không chứng minh nghiệp vụ đã chạy lại thành công.

### 5.2. Đồng hồ SLA phải được định nghĩa

Những quy tắc nên thống nhất trước:

- **Múi giờ:** ví dụ Asia/Ho_Chi_Minh (UTC+7) cho hệ thống và báo cáo hỗ trợ tại Việt Nam.
- **Lịch hỗ trợ:** 24×7, hay 08:00–12:00 và 13:00–17:00 từ thứ Hai đến thứ Sáu, loại trừ ngày nghỉ đã liệt kê.
- **Điểm bắt đầu:** thời điểm ticket vào kênh chính thức với thông tin tối thiểu; với P1 có thể kích hoạt qua hotline và xác nhận bằng ticket sau.
- **Thời điểm dừng:** khi có bằng chứng phản hồi/khôi phục/giải quyết và xác nhận phù hợp, không phải khi nhân sự tự gán lại trạng thái.
- **Tạm dừng đồng hồ:** chỉ theo các điều kiện rõ ràng, ví dụ đang chờ thông tin bắt buộc từ doanh nghiệp; cần ghi thời gian, lý do, bên sở hữu bước tiếp theo; không tự tạm dừng do thiếu nguồn lực đối tác.
- **Nâng/hạ mức ưu tiên:** ghi thời gian, lý do, người phê duyệt; không sửa ngược lịch sử để làm đẹp chỉ số.
- **Nhiều bên cùng chịu trách nhiệm:** cách tính cho khoảng thời gian chờ nhà cung cấp thứ ba; không loại trừ tùy ý những khoảng chậm trễ chưa được thỏa thuận.

Nếu dùng SLA 8×5, cần định nghĩa “giờ làm việc” thật chính xác. Hai bên có thể hiểu khác nhau về giờ nghỉ trưa, ngày lễ và những ca hỗ trợ cutover cuối tuần.

## 6. Ma trận mức nghiêm trọng và mức dịch vụ minh họa

Mức nghiêm trọng nên căn cứ **tác động nghiệp vụ, phạm vi ảnh hưởng, mất an toàn thông tin hoặc sai lệch dữ liệu**, không chỉ số lượng người báo lỗi. Ví dụ, một lỗi hạch toán sai có thể ảnh hưởng ít người dùng nhưng rủi ro tài chính rất cao.

### 6.1. Ví dụ phân hạng mức độ

| Mức | Dấu hiệu minh họa | Hành động ưu tiên |
| --- | --- | --- |
| **P1 – Nghiêm trọng nhất** | Nhiều đơn vị không thể xử lý giao dịch thiết yếu; nguy cơ sai lệch tài chính trọng yếu đang phát sinh; mất dữ liệu hoặc sự cố bảo mật nghiêm trọng | Trực xử lý ngay, điều phối liên nhóm, ngăn phát sinh thiệt hại và cập nhật lãnh đạo theo quy chế |
| **P2 – Cao** | Một quy trình trọng yếu bị cản trở, nhiều người dùng ảnh hưởng, có workaround hạn chế hoặc nguy cơ vượt thời hạn kinh doanh | Ưu tiên chẩn đoán và khôi phục trong cùng ca hỗ trợ nếu khả thi |
| **P3 – Trung bình** | Chức năng phụ hoặc nhóm nhỏ gặp lỗi, còn cách xử lý có kiểm soát, không cản mốc trọng yếu | Xếp kế hoạch sửa, thông báo hạn và kiểm chứng |
| **P4 – Thấp** | Câu hỏi sử dụng, điều chỉnh nhỏ, vấn đề trình bày hoặc yêu cầu dịch vụ thông thường | Xử lý trong hàng đợi thường xuyên theo loại ticket |

**Mức P1–P4 và ngưỡng đo cụ thể phải được doanh nghiệp và đối tác phê duyệt trong hợp đồng.** Có thể cần mức riêng cho sự cố an ninh, dữ liệu cá nhân hoặc giao dịch tài chính theo chính sách và quy định áp dụng.

### 6.2. Ma trận SLA tham khảo

Bảng dưới là **mẫu để thương lượng**, không phải tiêu chuẩn chung cho ERP và không tự động là cam kết của bất kỳ nhà cung cấp nào.

| Mức | Lịch tính | Phản hồi có ý nghĩa | Mục tiêu khôi phục dịch vụ | Cập nhật tiến độ |
| --- | --- | --- | --- | --- |
| **P1** | 24×7 | ≤ 30 phút | ≤ 4 giờ, khi có phương án khôi phục khả thi | 30–60 phút/lần, hoặc theo điều khoản |
| **P2** | Giờ hỗ trợ đã định nghĩa | ≤ 1 giờ làm việc | ≤ 8 giờ làm việc | Ít nhất mỗi 2 giờ làm việc |
| **P3** | Giờ hỗ trợ đã định nghĩa | ≤ 4 giờ làm việc | Phương án/khôi phục trong 3 ngày làm việc | Hằng ngày hoặc theo lịch hẹn |
| **P4** | Giờ hỗ trợ đã định nghĩa | ≤ 1 ngày làm việc | Thời hạn xử lý được thỏa thuận theo loại yêu cầu | Theo kỳ báo cáo hoặc mốc cam kết |

Các giá trị **khôi phục** trên là mục tiêu minh họa và có thể không thích hợp cho mọi loại sự cố. Với lỗi dữ liệu cần đối soát toàn bộ, khôi phục trước có thể bao gồm cô lập luồng sai và dùng phương án nghiệp vụ thay thế đã phê duyệt; việc sửa tận gốc có kế hoạch riêng. Với hệ thống không thể bảo đảm mốc khôi phục cố định, nên cam kết **thời gian bắt đầu chẩn đoán, chuyển cấp, cập nhật và kế hoạch khắc phục** theo cấp, đồng thời làm rõ cam kết nào là nghĩa vụ hợp đồng hay chỉ là mục tiêu.

**Không dùng mức P4 cho yêu cầu thay đổi mới** để mặc định hứa hoàn thành trong một ngày. Yêu cầu thay đổi có chu trình đánh giá phạm vi, báo giá và phê duyệt riêng.

### 6.3. Ví dụ tính thời hạn phản hồi

**Tình huống A – P1, hỗ trợ 24×7:** một sự cố làm dừng xử lý thanh toán xuất hiện lúc **22:10 thứ Sáu**, ticket P1 ghi nhận đúng thời điểm. Với SLA phản hồi 30 phút và mục tiêu khôi phục 4 giờ:

- Hạn phản hồi có ý nghĩa: **22:40 thứ Sáu**.
- Hạn khôi phục theo mục tiêu: **02:10 thứ Bảy**.
- Cả hai đồng hồ đều chạy qua nửa đêm vì là **24×7**.

**Tình huống B – P2, giờ hỗ trợ 08:00–12:00 và 13:00–17:00 từ thứ Hai đến thứ Sáu:** ticket hợp lệ đến lúc **16:30 thứ Hai**, không có ngày nghỉ xen giữa. Với SLA phản hồi **1 giờ làm việc**, 30 phút được tính trong ngày thứ Hai và 30 phút còn lại từ 08:00 thứ Ba. Hạn phản hồi là **08:30 thứ Ba**. Nếu tính nhầm theo giờ liên tục sẽ đưa ra 17:30 thứ Hai, trái lịch hỗ trợ đã thỏa thuận.

Nếu P2 xảy ra trong đợt cutover có cam kết trực đêm riêng, phải áp dụng **lịch hỗ trợ cutover** phù hợp thay vì mặc nhiên dùng 8×5.

### 6.4. Tính tỷ lệ đáp ứng SLA

Ví dụ trong kỳ báo cáo, có **50 ticket thuộc phạm vi đo** và **47 ticket đạt thời hạn phản hồi**. Khi không có ticket được loại trừ theo quy tắc đã duyệt:

\[
\text{Tỷ lệ đáp ứng SLA phản hồi}=\frac{47}{50}\times100\%=94\%
\]

Nếu hợp đồng quy định mục tiêu 95%, kết quả **94% chưa đạt**. Cần phân tích ticket trễ theo mức ưu tiên, đơn vị, giờ phát sinh và nguyên nhân; không chỉ nhìn một con số tổng hợp. Khi có ngoại lệ được loại trừ, phải công bố **tổng số, số loại trừ, lý do, số hợp lệ và số đạt**, tránh thay mẫu số mà không có bằng chứng.

Đối với **khả dụng hệ thống**, chỉ số có thể được định nghĩa bằng:

\[
\text{Availability}=\frac{\text{Thời gian đủ điều kiện}-\text{Thời gian gián đoạn thuộc phạm vi}}{\text{Thời gian đủ điều kiện}}\times100\%
\]

Ví dụ một kỳ có 720 giờ đủ điều kiện và 2 giờ gián đoạn thuộc phạm vi: tỷ lệ là **718 ÷ 720 × 100% ≈ 99,72%**. Chỉ dùng phép tính này khi đã chốt rõ các thành phần giám sát, tiêu chí “dịch vụ không khả dụng”, thời điểm ghi nhận, cửa sổ bảo trì được loại trừ hay không và **bên nào thực sự chịu trách nhiệm về uptime**.

## 7. Mô hình tiếp nhận và chuyển cấp sự cố ERP

Khả năng hoàn thành SLA phụ thuộc vào việc yêu cầu được đưa đúng người và có đủ thông tin. Mô hình dưới đây là một phương án tham khảo:

~~~mermaid
flowchart TD
    A["Người dùng / hệ thống giám sát phát hiện"] --> B["Service Desk / đầu mối L1 ghi ticket"]
    B --> C{"Có dấu hiệu P1, sai lệch dữ liệu hoặc bảo mật?"}
    C -- "Có" --> D["Kích hoạt trực khẩn cấp, bảo toàn chứng cứ, cô lập nếu cần"]
    C -- "Không" --> E["Phân loại, hướng dẫn và xử lý L1"]
    D --> F["Điều phối L2: nghiệp vụ, IT, dữ liệu, vận hành"]
    E --> F
    F --> G{"Cần chuyên gia sản phẩm/đối tác/nhà cung cấp khác?"}
    G -- "Có" --> H["L3/đối tác ERP, vendor SaaS, middleware, hạ tầng"]
    G -- "Không" --> I["Khôi phục và kiểm chứng nghiệp vụ"]
    H --> I
    I --> J["Ghi nguyên nhân, workaround, kế hoạch sửa triệt để"]
    J --> K["Owner nghiệp vụ/IT xác nhận và đóng ticket theo quy chế"]
    K --> L["Đưa tri thức và lỗi lặp lại vào knowledge base / problem log"]
~~~

**L1** là đầu mối tiếp nhận, phân loại và hỗ trợ thao tác thường gặp; **L2** là nhóm có chuyên môn nghiệp vụ hoặc quản trị ứng dụng; **L3** là chuyên gia triển khai, nhà phát triển hoặc nhà cung cấp nền tảng. Việc phân cấp này chỉ hữu ích khi có **danh bạ trực, thời hạn phản hồi giữa các cấp (OLA), quyền truy cập và đường chuyển cấp**.

### 7.1. Ticket tối thiểu gồm những gì?

- ID ticket, thời điểm tiếp nhận và kênh báo cáo.
- Đơn vị, người báo, quy trình ERP bị ảnh hưởng và môi trường liên quan.
- Mức nghiêm trọng, tác động kinh doanh, số giao dịch/số người dùng bị ảnh hưởng.
- Mã chứng từ hoặc mã thông điệp có thể truy vết; **không** gửi mật khẩu, thông tin cá nhân nhạy cảm vào ticket nếu không có kiểm soát phù hợp.
- Kết quả kỳ vọng, kết quả thực tế, bước tái hiện, ảnh/log được phép cung cấp.
- Owner hiện tại, nhóm phối hợp, mốc SLA, biện pháp tạm thời, thời điểm cập nhật tiếp theo.
- Cách khôi phục, kết quả kiểm chứng, liên kết defect/problem/change request và người chấp nhận.

Nếu hệ thống chưa có dữ liệu đủ để phân loại, L1 cần chủ động liên hệ người báo; đối với P1 không nên trì hoãn kích hoạt đội trực chỉ vì thiếu ảnh màn hình khi đã biết tác động nghiêm trọng.

### 7.2. Ma trận trách nhiệm mẫu

Ký hiệu: **A** = chịu trách nhiệm cuối cùng; **R** = thực hiện; **C** = được tham vấn; **I** = được thông báo. Ma trận cần được gắn **tên người/tổ chức cụ thể** trong dự án.

| Công việc | Chủ dự án | Owner nghiệp vụ / dữ liệu | IT / vận hành ERP | Đối tác triển khai | Nhà cung cấp nền tảng / tích hợp |
| --- | :---: | :---: | :---: | :---: | :---: |
| Xác định giao dịch đúng, quy tắc nghiệp vụ | I | **A/R** | C | C | I |
| Tiếp nhận và điều phối sự cố sau bàn giao | I | C | **A/R** | C | C |
| Sửa lỗi cấu hình thuộc bảo hành triển khai | I | C | C | **A/R** | C |
| Sửa lỗi kỹ thuật do nền tảng SaaS thuộc phạm vi vendor | I | I | **A** (phối hợp dịch vụ doanh nghiệp) | C | **R** |
| Phê duyệt thay đổi quyền nhạy cảm | I | **A** | R | C | I |
| Thực thi chuyển dữ liệu/khắc phục mapping thuộc SOW | I | **A** (phê duyệt dữ liệu) | C | R | C |
| Đối soát số dư và ký xác nhận kết quả | I | **A/R** | C | R (cung cấp báo cáo) | I |
| Báo cáo SLA và vấn đề tồn của dịch vụ đối tác | I | C | **A** (đầu mối doanh nghiệp) | R | C |
| Chấp nhận bàn giao và kết thúc hypercare | **A** | **R** (xác nhận nghiệp vụ) | R | R | C |

Trong bảng minh họa, **chủ dự án là A của quyết định chấp nhận bàn giao**; nếu điều lệ hoặc hợp đồng giao thẩm quyền này cho người khác thì phải ghi đúng người có quyền ký. Đối tác chỉ là A của công việc sửa lỗi cấu hình thuộc nghĩa vụ của mình, không thay doanh nghiệp ký đối soát dữ liệu hoặc duyệt quyền nghiệp vụ. Khi đối tác còn trực tiếp vận hành service desk, vai trò A/R về tiếp nhận sẽ được điều chỉnh theo SOW. Mỗi hàng cần giữ **đúng một A** sau khi điều chỉnh và gắn với một đầu ra cụ thể.

### 7.3. Quy tắc chuyển cấp

Một mô hình khả thi cần quy định cả **chuyển cấp chuyên môn** và **chuyển cấp quản trị**:

- **Chuyên môn:** L1 không giải quyết được → L2 nghiệp vụ/IT → L3 đối tác ERP, vendor, middleware, hạ tầng; mỗi bước vẫn giữ một đầu mối điều phối ticket.
- **Quản trị:** sự cố ảnh hưởng cutover, lịch chốt sổ, tiền hàng, an toàn dữ liệu, chi phí hoặc vượt ngưỡng phải được báo chủ dự án/ban điều hành theo ma trận thẩm quyền.
- **Bảo mật và dữ liệu:** kích hoạt quy trình ứng phó sự cố chuyên biệt nếu có dấu hiệu xâm nhập, mất dữ liệu hoặc truy cập trái phép; giữ chứng cứ và quyền xử lý phù hợp.
- **Liên quan nhiều nhà cung cấp:** chỉ định một **đầu mối điều phối chính**; phối hợp xử lý không đồng nghĩa miễn trách nhiệm cho từng bên theo hợp đồng.

## 8. Hypercare cần hỗ trợ những hoạt động nào?

Hypercare là giai đoạn dự án và vận hành **cùng hiện diện**, nhằm ổn định các giao dịch thật, phát hiện lỗi và chuyển tri thức. Nó cần kế hoạch năng lực cụ thể thay vì chỉ thêm nhóm chat hỗ trợ.

### 8.1. Nhiệm vụ theo từng luồng ERP

| Luồng | Hoạt động hypercare cần theo dõi | Bằng chứng |
| --- | --- | --- |
| **Mua hàng – công nợ phải trả** | Đặt hàng, nhận hàng, xử lý QC, đối chiếu hóa đơn, thanh toán | Chứng từ theo luồng, đối soát 3 bên, lỗi chặn thanh toán |
| **Bán hàng – công nợ phải thu** | Hạn mức tín dụng, giao hàng, xuất hóa đơn, ghi nhận và thu tiền | Đơn, hóa đơn, công nợ, giao dịch bị giữ đúng quyền |
| **Kho và chuỗi cung ứng** | Tồn khả dụng, hàng cách ly, điều chỉnh, hàng đang đi đường, truy xuất lô | Báo cáo tồn nguồn–đích, phiếu kiểm kê/điều chỉnh |
| **Tài chính – kế toán** | Số dư đầu kỳ, bút toán tích hợp, công nợ, khóa kỳ, báo cáo trọng yếu | Biên bản đối soát, báo cáo chênh lệch, người ký |
| **Tích hợp** | Số giao dịch nguồn–đích, thông điệp lỗi, retry, chống ghi trùng | Dashboard giao diện, log có mã tham chiếu, số chênh |
| **Quyền và kiểm soát** | Quyền theo vai trò, phê duyệt, SoD, tài khoản khẩn cấp | Kết quả thử quyền, nhật ký thay đổi, hồ sơ ngoại lệ |
| **Người dùng và hỗ trợ** | Tỷ lệ sử dụng, câu hỏi lặp lại, hướng dẫn, tải service desk | Ticket, FAQ, tài liệu đào tạo và phản hồi người dùng |

### 8.2. Nhịp điều hành hypercare

**Ví dụ nhịp triển khai:** đầu ca kiểm tra sức khỏe giao diện, dữ liệu và giao dịch trọng yếu; họp nhanh để phân công các lỗi mới và xác nhận các ticket sắp vi phạm SLA; trong ca xử lý và cập nhật liên tục P1/P2; cuối ca đối soát chỉ số nghiệp vụ, danh sách lỗi mở và người trực tiếp nhận ca sau. Chủ dự án/PMO nhận báo cáo tổng hợp hằng ngày trong thời gian cao điểm.

Hồ sơ **war room** nên theo dõi: số lượng P1/P2 mở theo tuổi ticket, giao dịch bị tắc, chênh lệch chưa đối soát, luồng tích hợp lỗi, thời gian phản hồi, thời điểm cập nhật kế tiếp, hành động ngăn chặn, owner và phương án dự phòng.

Nhân sự hỗ trợ cần có ca trực bảo đảm **khả năng điều động chuyên gia nghiệp vụ và kỹ thuật** tại các thời điểm khóa sổ, chạy lương, xuất hóa đơn, giao hàng hoặc các sự kiện đặc biệt của doanh nghiệp. Một lịch hỗ trợ “8×5” có thể cần phụ lục trực cao điểm bổ sung nếu nghiệp vụ thiết yếu chạy ngoài giờ.

## 9. Điều kiện đủ để chuyển từ hypercare sang vận hành thường xuyên

**Nguyên tắc:** kết thúc hypercare là một **cổng chất lượng (exit gate)**, không chỉ là hết số ngày trên lịch. Doanh nghiệp cần thống nhất tiêu chí đo từ trước Go-live để tránh đến hạn mới tranh luận liệu “đã ổn định” nghĩa là gì.

### 9.1. Danh sách tiêu chí nghiệm thu vận hành

| Nhóm tiêu chí | Bằng chứng tối thiểu | Bên xác nhận chính |
| --- | --- | --- |
| **Giao dịch trọng yếu hoạt động** | Đã chạy và đối chiếu các quy trình end-to-end thực tế theo phạm vi, trong đó có ngoại lệ quan trọng | Chủ quy trình nghiệp vụ |
| **Số liệu chính xác** | Số dư, công nợ, tồn kho, bút toán, báo cáo và dữ liệu chuyển đổi đã đối soát theo ngưỡng phê duyệt | Chủ dữ liệu/kế toán và bộ phận sở hữu |
| **Không còn rủi ro vận hành không chấp nhận được** | P1 đã khôi phục/khắc phục, P2 có quyết định xử lý rõ, ngoại lệ được duyệt theo thẩm quyền | Chủ dự án, nghiệp vụ, IT, kiểm soát |
| **Tích hợp được giám sát** | Luồng nguồn–đích, hàng đợi lỗi, cách retry và đối soát có owner; đã thử quy trình khắc phục | IT/tích hợp và chủ hệ thống |
| **Phân quyền và an toàn** | Vai trò, quyền nhạy cảm, SoD, tài khoản đặc quyền, log và kiểm soát truy cập đã xác nhận | IT, an toàn thông tin, chủ quy trình |
| **Vận hành có năng lực** | Service desk chạy thử, lịch trực, phân tuyến escalation, môi trường/quyền công cụ sẵn sàng | Trưởng bộ phận vận hành |
| **Tài liệu đủ và tìm được** | Runbook, kiến trúc, cấu hình, hỗ trợ dữ liệu, bản đồ giao diện, FAQ, SOP, sơ đồ luồng xử lý | IT/vận hành, các chủ sở hữu liên quan |
| **Chuyển giao tri thức hoàn tất** | Buổi hướng dẫn, thực hành xử lý ticket, kết quả mô phỏng sự cố và danh sách người tham dự | IT/vận hành, đối tác |
| **Danh sách tồn đọng có cam kết** | Mã lỗi, tác động, workaround, owner, hạn xử lý, hỗ trợ khi lỗi lặp lại, tình trạng bảo hành | Chủ dự án/PMO và đối tác |
| **Dịch vụ BAU có hiệu lực** | Hợp đồng/kênh hỗ trợ tiếp theo, OLA và escalation, tài khoản truy cập, lịch báo cáo | Chủ sở hữu dịch vụ/IT và nhà cung cấp |

**Kết luận không được suy diễn:** “không có ticket mới hôm nay” không chứng minh số dư đúng, tích hợp đầy đủ hoặc đội vận hành biết khôi phục. Các tiêu chí phải kết hợp **chỉ số ổn định** với **bằng chứng kỹ thuật, nghiệp vụ và chuyển giao**.

### 9.2. Ví dụ bộ ngưỡng thoát hypercare

Dưới đây là **bộ giả định minh họa**, cần hiệu chỉnh theo quy mô và quy định thực tế:

1. Trong **14 ngày lịch liên tiếp** trước cổng đánh giá, không còn P1 chưa khôi phục và không phát sinh tình trạng phải tạm dừng các quy trình thiết yếu do lỗi thuộc phạm vi triển khai.
2. Không có **P2 tồn đọng vượt ngưỡng chấp nhận**; mọi P2 còn mở phải được phân tích rủi ro, có workaround kiểm soát được, owner, hạn xử lý và phê duyệt ngoại lệ của người có thẩm quyền.
3. **100% các đối soát tài chính trọng yếu bắt buộc** đã được chủ dữ liệu chấp thuận; không còn khoản chênh chưa giải thích vượt ngưỡng quy định.
4. Các luồng tích hợp trọng yếu có dashboard hoặc cơ chế cảnh báo vận hành; đã thử ít nhất một tình huống lỗi và xử lý lại theo quy trình.
5. Tỷ lệ ticket đáp ứng SLA phản hồi trong kỳ đánh giá đạt **mục tiêu được phê duyệt**; nếu dùng ngưỡng 95%, phải định nghĩa rõ số ticket hợp lệ và cách loại trừ.
6. Người nhận vận hành đã tiếp nhận **100% các runbook và quyền truy cập bắt buộc**, thực hành thành công các ca thường gặp và một ca khẩn cấp theo điều kiện kiểm thử an toàn.
7. BAU đã có hiệu lực từ thời điểm bàn giao; toàn bộ ticket còn mở được chuyển kèm lịch sử và trách nhiệm tiếp tục xử lý.

Các ngưỡng ví dụ không cho phép “bỏ qua” yêu cầu tuân thủ hoặc kiểm soát tài chính. Nếu một điều kiện bắt buộc chưa đạt, quyết định có thể là **gia hạn hypercare**, **tiếp tục hỗ trợ có điều kiện được chấp thuận hợp lệ** hoặc **tạm hoãn bàn giao**. Phương án nào cũng phải chỉ ra cơ chế xử lý, người quyết và tác động chi phí, nguồn lực.

### 9.3. Tiêu chí cần theo dõi đủ một chu kỳ nghiệp vụ

Một ERP có thể chạy êm trong tuần đầu nhưng phát sinh lỗi khi chốt tháng, tính giá vốn, đối chiếu ngân hàng hoặc xử lý đơn hàng cao điểm. Với các chức năng mang tính chu kỳ, cổng thoát hypercare phải xét **đã hoàn thành một chu kỳ thực tế quan trọng hay chưa**. Nếu chưa có kỳ cuối tháng trong thời gian hypercare, cần quy định một hình thức thay thế có kiểm chứng, lịch hỗ trợ tăng cường cho kỳ chốt đầu tiên hoặc một điều kiện bàn giao có trách nhiệm rõ ràng. Không tuyên bố quy trình “đã được chứng minh” khi chưa chạy đủ dữ kiện tương ứng.

## 10. Bộ hồ sơ cần bàn giao cho đội vận hành

Tài liệu bàn giao phải là bản **as-built / as-operated**: phản ánh cấu hình và kiến trúc thực tế đã triển khai, không chỉ bản thiết kế đề xuất nhiều tháng trước.

### 10.1. Hồ sơ kỹ thuật và kiến trúc

- Danh sách môi trường, phiên bản ERP, module, gói mở rộng, cấu hình quan trọng và yêu cầu cấp phép.
- Sơ đồ tích hợp nguồn–đích, API/job, giao thức, lịch chạy, quy tắc gửi lại, chống giao dịch trùng và đối soát.
- Tài liệu tham số, mã tùy biến, vị trí nguồn mã và bản triển khai, hướng dẫn release/rollback theo phạm vi chuyển giao.
- Sơ đồ giám sát, log, cảnh báo, phân quyền truy cập và đầu mối bên thứ ba.
- Tài liệu sao lưu, phục hồi, RPO/RTO theo hợp đồng vận hành; **bằng chứng thử phục hồi** nếu đây là tiêu chí áp dụng.
- Danh sách tài khoản dịch vụ/khóa kết nối do tổ chức quản lý **theo cơ chế bảo mật**; không đưa mật khẩu hoặc secret trực tiếp vào tài liệu chung.

### 10.2. Hồ sơ nghiệp vụ và dữ liệu

- Quy trình nghiệp vụ đã phê duyệt, điểm kiểm soát, trường hợp ngoại lệ và thẩm quyền xử lý.
- Ma trận vai trò, phân quyền, phê duyệt, SoD và ngoại lệ còn hiệu lực.
- Từ điển dữ liệu, quy tắc mapping, nguồn dữ liệu chuẩn, kết quả từng đợt chuyển đổi và biên bản đối soát.
- Danh sách giao dịch/chứng từ tham chiếu cho đối chiếu cuối, quy tắc tính số dư, lịch chốt sổ và báo cáo chuẩn.
- Hướng dẫn thao tác, FAQ, tài liệu đào tạo và các lỗi thường gặp đã có workaround.

### 10.3. Hồ sơ vận hành và quản trị dịch vụ

- Service catalog, kênh yêu cầu, lịch hỗ trợ, SLA/OLA, danh bạ trực và quy trình escalation.
- Runbook xử lý P1/P2, lỗi tích hợp, treo batch, sai lệch dữ liệu, hết dung lượng và sự cố phân quyền.
- Danh sách ticket/problem/defect còn mở, các bản vá chờ đưa lên, kế hoạch kiểm thử hồi quy và công việc bảo hành.
- Báo cáo kết quả hypercare, chỉ số SLA, số lượng giao dịch và xu hướng sự cố.
- Biên bản bàn giao, người nhận tài sản/quyền quản trị, ngoại lệ và các nghĩa vụ chưa hoàn thành.

**Kiểm tra tài liệu:** không chỉ xác nhận “đã gửi file”. Người nhận phải mở được tài liệu, làm theo runbook với quyền phù hợp, tìm được dashboard và truy xuất được mã giao dịch minh họa. Nếu cần tài liệu thuộc quyền sở hữu trí tuệ bên thứ ba, SOW phải quy định phạm vi quyền sử dụng và mức truy cập hợp lệ để đội vận hành thực hiện nhiệm vụ.

## 11. Chuyển giao tri thức (Knowledge Transfer – KT) có kiểm chứng

Một buổi trình chiếu cấu hình ERP chưa chứng minh đội BAU có thể xử lý sự cố lúc đối tác không trực. Nên tổ chức KT theo **vai trò và bài tập vận hành**:

| Vai trò nhận bàn giao | Nội dung cần thực hành | Đầu ra chứng minh |
| --- | --- | --- |
| L1 / Service Desk | Nhận và phân loại ticket; kiểm tra thông tin, phân tuyến, cảnh báo P1 | Ticket thử có priority, owner, thời điểm và nhật ký |
| L2 – nghiệp vụ | Tìm chứng từ, xử lý giao dịch bị giữ, đối soát báo cáo, xác nhận workaround | Kịch bản xử lý và biên bản xác nhận từ chủ quy trình |
| L2 – IT / ứng dụng | Kiểm tra job, log, batch, quyền truy cập, cấu hình và giám sát | Thực hiện được runbook trên môi trường cho phép |
| Đội tích hợp | Phát hiện thông điệp lỗi, chống gửi trùng, retry có kiểm soát, đối soát hai đầu | Log/các mã tham chiếu và kết quả thử phục hồi |
| Quản trị dữ liệu | Xác định bản ghi sai, chạy đối soát, quản lý thay đổi dữ liệu theo phê duyệt | Báo cáo chênh lệch, biên bản xử lý và chữ ký |
| Điều phối sự cố | Kích hoạt war room, cập nhật stakeholder, ra quyết định chuyển cấp | Diễn tập P1 và rút kinh nghiệm |

Quy trình nên gồm **đối tác trình diễn → đội BAU thực hành có hướng dẫn → đội BAU tự xử lý ca mô phỏng → đối tác quan sát và xác nhận khoảng trống**. Các buổi KT cần có danh sách tham dự, tài liệu, kết quả kiểm tra và công việc bổ sung.

Với các lỗi chỉ xuất hiện theo kỳ như khóa sổ tháng, có thể yêu cầu **buổi hỗ trợ thực chiến đầu tiên sau bàn giao** với lịch và trách nhiệm đã chốt; đây là phần bổ sung rõ ràng trong SOW, không nên dựa vào lời hứa miệng.

## 12. Quản lý ticket tồn và nghĩa vụ sau bàn giao

Không phải mọi ticket đều cần đóng sạch trước khi kết thúc hypercare. Tuy nhiên, không được dùng việc chuyển sang BAU để xóa trách nhiệm sửa lỗi triển khai còn hiệu lực. Cần lập **backlog chuyển tiếp**:

| Trường | Ví dụ cần quản lý |
| --- | --- |
| Mã, mức độ, quy trình | INC-1087, P2, nhập hóa đơn nhà cung cấp |
| Mô tả và tác động | Một nhóm hóa đơn nhận trước hàng bị giữ không đúng quy tắc |
| Nguyên nhân sơ bộ/đã xác định | Mapping trạng thái QC sai; liên kết defect cụ thể |
| Workaround | Nhân sự có quyền xử lý theo quy trình tạm đã được xác nhận |
| Phạm vi trách nhiệm | Lỗi cấu hình thuộc bảo hành của đối tác hoặc thay đổi đã phê duyệt |
| Người chịu trách nhiệm, bên phối hợp | Owner có tên và người thay thế |
| Hạn khắc phục, cột mốc | Ngày dự kiến, bản sửa, SIT/UAT hồi quy và lịch triển khai |
| Điều kiện chấp thuận | Chứng từ mẫu chạy đúng, báo cáo đối soát và người ký |
| Cơ chế hỗ trợ khi tái phát | Trực hotline hoặc SLA P1/P2 trong thời gian còn nghĩa vụ |

Các tồn đọng được chấp nhận phải có **phê duyệt đúng thẩm quyền, đánh giá rủi ro, hạn và phương án kiểm soát**. Nếu không thể chấp nhận rủi ro, cần kéo dài hỗ trợ hoặc hoãn chuyển giao. Đối với chênh lệch số dư chưa giải thích hay lỗi phân quyền nghiêm trọng, “không còn người dùng báo” không phải bằng chứng được phép đóng.

### 12.1. Thỏa thuận chuyển quyền sở hữu ticket

Khi thay hệ thống quản lý ticket giữa dự án và BAU, cần chuyển các trường lịch sử: ID gốc, thời điểm mở, mốc SLA, đánh giá mức nghiêm trọng, nội dung xử lý, bằng chứng, chủ sở hữu, liên kết các bug/change, và thỏa thuận thời hạn còn lại. Phải xác nhận **một ticket có một đầu mối điều phối** sau chuyển giao, dù người sửa tận gốc ở bên khác.

Không đặt lại thời gian mở ticket trong công cụ mới rồi coi các ticket lâu ngày là mới. Việc đổi công cụ không tự động làm lại mốc SLA hoặc thời hạn nghĩa vụ đã thỏa thuận.

## 13. Điều hành thay đổi, bản vá và quyền quyết định trên production

Trong hypercare, áp lực “sửa nhanh” dễ dẫn đến chỉnh dữ liệu trực tiếp, đổi tham số hoặc phát hành hotfix khi chưa có bằng chứng. SOW cần nói rõ quy trình **Change Management** áp dụng cho các loại:

1. **Emergency change:** thay đổi khẩn để ngăn thiệt hại hoặc khôi phục dịch vụ, có người phê duyệt được ủy quyền và hồ sơ kiểm chứng sau thay đổi.
2. **Normal change:** thay đổi theo lịch, có đánh giá tác động, phê duyệt, thử nghiệm và thông báo người dùng.
3. **Standard/pre-approved change:** thao tác lặp lại, rủi ro thấp, đã có quy trình chuẩn và phê duyệt trước trong phạm vi xác định.

Mọi thay đổi có khả năng ảnh hưởng bút toán, số dư, định nghĩa dữ liệu, phân quyền nhạy cảm hoặc tích hợp cần **bằng chứng kiểm thử và phương án khôi phục phù hợp**. Đối tác có thể đề xuất và thực hiện, nhưng người có thẩm quyền phía doanh nghiệp phải chấp thuận thay đổi trong phạm vi chính sách và hợp đồng.

Đối với phần mềm SaaS, đối tác triển khai cần cùng doanh nghiệp xác định **cách theo dõi release của nhà cung cấp**, môi trường thử, kiểm thử hồi quy các luồng quan trọng, quản lý API và thông báo thay đổi. Chức năng nâng cấp phiên bản có thể thuộc vendor; trách nhiệm kiểm tra tích hợp/tùy biến thuộc bên nào phải ghi thành công việc cụ thể.

## 14. Theo dõi chất lượng dịch vụ và đánh giá định kỳ

Ngoài việc đếm ticket, báo cáo dịch vụ cần thể hiện **khả năng duy trì nghiệp vụ** và xu hướng ổn định:

| Chỉ tiêu | Cách quan sát | Giải thích cần thận trọng |
| --- | --- | --- |
| Tỷ lệ đạt SLA phản hồi theo mức | Số ticket đạt thời hạn / số ticket hợp lệ | Không thay thế chỉ số khôi phục hoặc sửa triệt để |
| Thời gian khôi phục P1/P2 | Trung bình và phân vị/giá trị cao nhất, theo điều kiện đo | Một vài ca nghiêm trọng có thể bị che bởi trung bình |
| Ticket tồn theo tuổi và mức | Số P1/P2/P3 mở, ngày tuổi, owner, gần quá hạn | Cần phân biệt ticket chờ dữ liệu, chờ vendor và chờ sửa |
| Lỗi lặp lại | Số sự cố tái diễn cùng nguyên nhân, số problem chưa đóng | Chỉ khởi động lại dịch vụ có thể làm đẹp thống kê mà không giảm lỗi |
| Giao dịch trọng yếu thành công | Số chứng từ đầu cuối hoàn tất và đối soát đúng | Cần phân biệt lỗi ERP với lỗi dữ liệu nguồn hoặc quy trình |
| Tình trạng tích hợp | Bản tin lỗi, hàng đợi, độ trễ, số bản tin trùng bị chặn | Không đánh đồng HTTP thành công với nghiệp vụ đã ghi nhận đúng |
| Chất lượng dữ liệu | Chênh lệch chưa giải thích, số lần nạp lại, độ trùng | Phải có owner nghiệp vụ ký xác nhận |
| Mức sẵn sàng BAU | Runbook, quyền truy cập, nhân sự đã thực hành, bài diễn tập | Hoàn thành tài liệu không đồng nghĩa đủ năng lực nếu chưa thử |
| Chất lượng hỗ trợ người dùng | Vấn đề lặp lại, phản hồi sau giải quyết, nhu cầu đào tạo | Ticket tăng có thể do người dùng bắt đầu sử dụng nhiều hơn |

### 14.1. Cuộc họp dịch vụ cần quyết định được việc gì?

Trong hypercare có thể họp ngắn mỗi ngày. Sau khi vào BAU, tần suất chuyển sang hằng tuần/hằng tháng tùy mức rủi ro. Biên bản nên nêu:

- SLA đạt/chưa đạt, nguyên nhân, hành động khắc phục và người chịu trách nhiệm.
- Xu hướng sự cố theo phân hệ, mức độ và nơi phát sinh.
- Các problem, lỗi lặp và kế hoạch sửa tận gốc.
- Thay đổi/hotfix sắp tới, kiểm thử hồi quy, tác động đến người dùng.
- Backlog bảo hành còn nghĩa vụ và các phê duyệt cần chuyển cấp.
- Quyết định về mở rộng hoặc thu hẹp phạm vi hỗ trợ, nếu có thay đổi được phê duyệt.

Nếu hợp đồng có **service credit, giảm phí, bồi thường hoặc cơ chế khiếu nại SLA**, phải dẫn chiếu chính xác điều kiện và thẩm quyền của hợp đồng áp dụng. Chỉ tiêu đo lường và nghĩa vụ thanh toán cần được thống nhất; không tự suy ra mức phạt từ bảng SLA minh họa trong bài.

## 15. Tình huống thực hành tổng hợp: gần hết hypercare nhưng dữ liệu còn sai lệch

### 15.1. Đề bài giả định

Một doanh nghiệp triển khai ERP gồm mua hàng, kho, tài chính và kết nối với hệ thống bán hàng. Kế hoạch hỗ trợ tăng cường kéo dài **28 ngày lịch** từ Go-live. Đến **ngày thứ 25**, nhóm dự án báo cáo:

| Tiêu chí | Kết quả thực tế trong tình huống |
| --- | --- |
| P1 | Không có P1 còn mở |
| P2 | Còn 2 ticket: lỗi gửi lại thông điệp bán hàng và lỗi đối soát công nợ |
| Đối soát công nợ phải thu | Hệ thống nguồn 5.200.000.000 đồng, ERP mới 5.155.000.000 đồng |
| Chênh lệch | 45.000.000 đồng, chưa có giải thích và ký xác nhận |
| Tích hợp | Một số bản tin được gửi lại có nguy cơ tạo giao dịch trùng |
| Tài liệu | Hướng dẫn người dùng đã hoàn thành, runbook retry giao diện chưa bàn giao |
| Đội BAU | Service desk đã thực hành tiếp nhận ticket, đội tích hợp chưa diễn tập xử lý trùng |
| Hợp đồng vận hành tiếp theo | Dự kiến bắt đầu ngày 29 nhưng phụ lục đầu mối trực chưa ký |

Trong SOW giả định, **cổng thoát hypercare yêu cầu không có sai lệch tài chính trọng yếu chưa xử lý và đội BAU phải có runbook cũng như diễn tập tích hợp**, đồng thời các ticket nghiêm trọng còn lại phải được chấp thuận theo thẩm quyền.

**Câu hỏi:** Doanh nghiệp có nên ký kết thúc hypercare ngày 28 chỉ vì đã hết thời hạn dự kiến? Ai làm gì để quyết định? Nếu đối tác khẳng định lỗi tích hợp thuộc middleware của bên thứ ba, trách nhiệm phối hợp cần xác định thế nào?

### 15.2. Hướng xử lý và tự đối chiếu

**Bước 1 – Không đánh đồng hết thời gian với đạt cổng chất lượng.** Hai tiêu chí đã biết là **chưa đạt**: chênh lệch công nợ 45 triệu đồng chưa giải thích và chưa có runbook/diễn tập tích hợp. Chưa có căn cứ ký “đã chuyển giao đủ điều kiện” theo SOW giả định.

**Bước 2 – Bảo vệ dữ liệu và xử lý nguyên nhân.** Chủ dữ liệu/kế toán xác định các hóa đơn hoặc giao dịch góp phần tạo chênh lệch và chịu trách nhiệm ký đối soát. Đội dữ liệu/đối tác kiểm tra mapping, logic chuyển đổi và bút toán. Đội tích hợp kiểm tra khóa tham chiếu, idempotency, log nguồn–đích và cơ chế gửi lại; không chạy thử trên dữ liệu sản xuất khi có nguy cơ tạo trùng mà chưa có phương án kiểm soát.

**Bước 3 – Kích hoạt trách nhiệm phối hợp đa bên.** IT doanh nghiệp giữ đầu mối điều phối incident; đối tác ERP cung cấp log, kiểm tra luồng vào ERP và sửa hạng mục thuộc SOW; bên middleware sửa phần thuộc quyền kiểm soát của mình; nghiệp vụ xác nhận giao dịch đúng sau khôi phục. Nguồn gốc lỗi chỉ được kết luận theo bằng chứng, không theo phỏng đoán hoặc theo nơi người dùng nhìn thấy lỗi.

**Bước 4 – Báo cáo quyết định.** PMO tập hợp các lỗi, phương án khắc phục, tác động vận hành, khả năng rollback/workaround, lịch chuyên gia trực và chi phí gia hạn. Chủ dự án đề xuất **gia hạn hypercare hoặc phương án hỗ trợ có điều kiện** theo ma trận thẩm quyền; người ký hợp lệ quyết định. Nếu phải đổi phạm vi/chi phí hợp đồng, cần thủ tục thay đổi đã thỏa thuận.

**Bước 5 – Đóng khoảng trống bàn giao.** Đối tác và đội tích hợp hoàn thiện runbook chống trùng, diễn tập retry và ghi kết quả; ký phụ lục đầu mối hỗ trợ BAU; chuyển ticket giữ nguyên lịch sử và trách nhiệm. Chỉ khi chủ dữ liệu xác nhận chênh lệch và các tiêu chí khác đạt/được xử lý hợp lệ mới xem xét ký cổng thoát.

**Kết quả mong đợi:** quyết định có bằng chứng, kế hoạch duy trì hỗ trợ liên tục và người chịu trách nhiệm rõ ràng. Việc đối tác có phải gia hạn miễn phí hay tính phí phụ thuộc nguyên nhân và điều khoản hợp đồng thực tế, không thể suy đoán chỉ từ tình huống.

## 16. Bộ biểu mẫu dùng trong SOW và bàn giao

### 16.1. Bảng định nghĩa dịch vụ

| Mã | Dịch vụ/đầu ra | Phạm vi được bao gồm | Bên thực hiện | Giờ hỗ trợ | Chứng cứ hoàn thành |
| --- | --- | --- | --- | --- | --- |
| SUP-01 | Hỗ trợ P1 ứng dụng ERP | Chẩn đoán, phối hợp khôi phục giao dịch trọng yếu | Đối tác ERP + IT | 24×7 theo thỏa thuận | Ticket, timeline, kiểm chứng nghiệp vụ |
| SUP-02 | Xử lý lỗi tích hợp trong SOW | Log, mapping, retry, đối soát hai đầu | Đối tác, đội tích hợp | Theo mức độ ticket | Mã thông điệp, kết quả xử lý và đối soát |
| SUP-03 | Hỗ trợ sai lệch dữ liệu chuyển đổi | Phân tích mapping và báo cáo chênh | Đối tác + data team | Theo lịch hỗ trợ | Báo cáo và xác nhận chủ dữ liệu |
| SUP-04 | KT và bàn giao vận hành | Tài liệu as-built, chạy thử runbook, diễn tập | Đối tác + BAU | Theo kế hoạch bàn giao | Biên bản KT, danh sách người nhận, bài thực hành |

Các dòng này là **mẫu cách điền**, không tạo ra nghĩa vụ nếu chưa được các bên phê duyệt.

### 16.2. Biên bản đánh giá thoát hypercare

Một mẫu có thể chứa:

1. **Thông tin dự án:** phạm vi phân hệ, công ty/đợt rollout, ngày Go-live, kỳ hypercare, phiên bản hệ thống.
2. **Đối chiếu tiêu chí:** mã tiêu chí, ngưỡng đã phê duyệt, kết quả, bằng chứng, chủ sở hữu xác nhận.
3. **Số liệu dịch vụ:** P1/P2 mở, SLA, xu hướng giao dịch, chênh lệch tài chính và dữ liệu, trạng thái tích hợp.
4. **Tồn đọng:** danh sách ticket, mức độ, đánh giá rủi ro, workaround, người xử lý và hạn, trách nhiệm bảo hành.
5. **Tình trạng BAU:** runbook, đào tạo, tài khoản truy cập, công cụ giám sát, danh bạ, hợp đồng hỗ trợ.
6. **Kết luận:** đạt điều kiện chuyển giao; chưa đạt và gia hạn; hoặc chuyển giao có điều kiện theo thẩm quyền hợp lệ, nêu rõ điều kiện/đầu việc còn thiếu.
7. **Chữ ký:** chủ dự án/cấp có thẩm quyền, đại diện vận hành nhận bàn giao, chủ dữ liệu/chủ quy trình khi liên quan và đại diện đối tác theo phạm vi.

Không gộp một chữ ký “chấp nhận kỹ thuật” thành “đã đối soát số dư nghiệp vụ”. Mỗi đầu ra trọng yếu cần người thực sự có trách nhiệm xác nhận.

### 16.3. Ví dụ cách diễn đạt điều khoản cần làm rõ

> **Ví dụ phục vụ học tập, cần pháp chế và các bên thẩm quyền rà soát trước khi đưa vào hợp đồng:** “Thời gian hỗ trợ tăng cường dự kiến kéo dài 28 ngày lịch kể từ thời điểm Go-live được xác nhận trong biên bản. Việc kết thúc giai đoạn hỗ trợ tăng cường phải có biên bản đánh giá đáp ứng các tiêu chí tại Phụ lục A. Các sự cố và khiếm khuyết còn mở được chuyển vào Danh mục tồn đọng Phụ lục B, ghi rõ đơn vị chịu trách nhiệm, hạn xử lý và cơ chế áp dụng nghĩa vụ khắc phục theo hợp đồng. Trường hợp các tiêu chí bắt buộc chưa đạt, các bên thực hiện quy trình quyết định gia hạn/điều chỉnh hỗ trợ được quy định tại Điều ...; việc chuyển tiếp dịch vụ phải bảo đảm có đầu mối tiếp nhận trong thời gian xử lý.” 

Đoạn mẫu trên chỉ minh họa **cấu trúc trách nhiệm**. Trong hợp đồng thật cần xác định phụ lục, ngưỡng, lịch hỗ trợ, quyền phê duyệt, nguyên tắc phân bổ chi phí, luật áp dụng và thứ tự ưu tiên tài liệu để tránh mâu thuẫn.

## 17. Sai lầm thường gặp và cách xử lý

| Sai lầm | Hệ quả | Biện pháp |
| --- | --- | --- |
| Chỉ ghi “hỗ trợ sau Go-live 1 tháng” | Không rõ giờ trực, người trực, hạng mục, điều kiện thoát | Bổ sung phạm vi, khung giờ, SLA, tiêu chí nghiệm thu và gia hạn |
| Đánh đồng phản hồi với sửa xong | Báo cáo đạt SLA dù nghiệp vụ vẫn dừng | Tách thời gian phản hồi, khôi phục, sửa triệt để và xác nhận |
| Kết thúc hypercare tự động theo ngày | BAU nhận hệ thống còn chênh lệch và không đủ tri thức | Dùng exit gate, danh sách tồn và biên bản ký đúng thẩm quyền |
| Toàn bộ sự cố đưa về đối tác ERP không phân tuyến | Chậm xử lý lỗi mạng, middleware, dữ liệu nguồn | RACI, OLA, đầu mối điều phối incident và danh bạ trực |
| Đối tác tuyên bố “dữ liệu đã nạp” nên coi là đạt | Sai số dư, mất chứng từ, sai công nợ | Yêu cầu chủ dữ liệu đối soát và ký xác nhận |
| Không có trực trong kỳ khóa sổ đầu tiên | Không xử lý kịp sự cố chỉ xuất hiện cuối tháng | Bố trí hỗ trợ kỳ nghiệp vụ đầu và kênh khẩn cấp |
| Ký bàn giao khi chưa có quyền công cụ và runbook | BAU phụ thuộc vào một chuyên gia không còn trực | KT có thực hành, quyền truy cập và diễn tập trước ký |
| Tự reset ticket khi chuyển công cụ | Mất lịch sử và che giấu thời gian trễ | Di chuyển ID, timestamp, owner và trách nhiệm còn hiệu lực |
| Dùng một SLA uptime cho nhiều bên thiếu kiểm soát chung | Tranh cãi khi nhà cung cấp ứng dụng không quản hạ tầng | Phân tách SLA/OLA theo bên kiểm soát, định nghĩa phối hợp |
| Không ghi trách nhiệm với bug đã tồn từ trước bàn giao | Tồn đọng bị chuyển hết cho BAU | Bảng backlog ký xác nhận, nghĩa vụ bảo hành và hạn xử lý |

## 18. Câu hỏi ôn tập

1. Tại sao một hệ thống ERP đã Go-live chưa chắc đã được phép kết thúc hypercare?
2. Đối tác gửi tin nhắn “đã nhận lỗi” sau 10 phút nhưng chưa có người kiểm tra ticket. Có nên tính là đạt SLA phản hồi có ý nghĩa không? Điều đó phụ thuộc định nghĩa nào?
3. Nếu P2 mở lúc 16:30 thứ Hai, lịch hỗ trợ 08:00–12:00 và 13:00–17:00 ngày làm việc, SLA phản hồi 1 giờ làm việc, hạn phản hồi là mấy giờ?
4. Ai có quyền ký chấp nhận chênh lệch số dư sau chuyển đổi dữ liệu? PMO có thể thay người đó ký không?
5. Nếu đơn vị BAU chưa diễn tập xử lý bản tin tích hợp bị gửi trùng, cần bổ sung chứng cứ nào trước bàn giao?
6. Vì sao lỗi khắc phục tạm thời trong hypercare vẫn cần theo dõi tiếp sau khi dịch vụ hoạt động trở lại?
7. Một nhà cung cấp SaaS chịu trách nhiệm hạ tầng, còn đối tác ERP phụ trách tùy biến. SOW nên xác định điểm phối hợp nào khi người dùng thấy hệ thống chậm?

### Gợi ý tự đối chiếu

**1.** Hypercare phải có tiêu chí ổn định, đối soát, mức độ sự cố và khả năng tiếp nhận vận hành; ngày kết thúc dự kiến không đủ. **2.** Chỉ tính nếu hợp đồng định nghĩa tin nhắn đó là phản hồi hợp lệ; với “phản hồi có ý nghĩa”, cần bằng chứng con người hoặc quy trình đủ năng lực đã bắt đầu xử lý. **3.** 08:30 thứ Ba, nếu không có ngày nghỉ và ticket đủ điều kiện tính thời gian. **4.** Chủ dữ liệu hoặc người đại diện nghiệp vụ có thẩm quyền; PMO điều phối bằng chứng, không tự thay chữ ký chuyên môn. **5.** Runbook, log, kết quả diễn tập với vai trò thực tế, phân tuyến escalation và xác nhận đội BAU. **6.** Workaround giải quyết gián đoạn trước mắt nhưng có thể chưa xử lý nguyên nhân gốc; cần defect/problem, owner, hạn và kiểm thử hồi quy. **7.** Cần phân định nơi giám sát, log, các bước chẩn đoán, người phối hợp, SLA/OLA tương ứng và đầu mối điều phối đến khi xác định nguyên nhân.

## 19. Checklist trước khi ký điều khoản hỗ trợ và bàn giao

- [ ] Phạm vi hỗ trợ mô tả rõ từng phân hệ, tùy biến, dữ liệu, tích hợp, phân quyền, hạ tầng và bên chịu trách nhiệm.
- [ ] Có ngày/mốc bắt đầu, thời hạn dự kiến, lịch trực, múi giờ, ngày nghỉ, ca hỗ trợ sự kiện đặc biệt và quy tắc gia hạn.
- [ ] SLA phân biệt phản hồi có ý nghĩa, khôi phục dịch vụ và khắc phục triệt để, có nguồn timestamp và ngoại lệ đo lường.
- [ ] Ma trận P1–P4 dựa trên tác động nghiệp vụ, dữ liệu, bảo mật; không chỉ số người dùng ảnh hưởng.
- [ ] Có kênh nhận P1 ngoài giờ, danh bạ trực và cơ chế chuyển cấp chuyên môn/quản trị.
- [ ] Có ranh giới trách nhiệm với vendor SaaS, middleware, hạ tầng và hệ thống nguồn; có đầu mối điều phối xuyên bên.
- [ ] Bộ tiêu chí thoát hypercare được phê duyệt trước Go-live, bao gồm đối soát dữ liệu và các kỳ nghiệp vụ quan trọng.
- [ ] Ticket tồn đọng có chủ sở hữu, hạn, cách xử lý, workaround, nghĩa vụ bảo hành và lịch sử đầy đủ.
- [ ] Hồ sơ as-built, cấu hình, tích hợp, runbook, giám sát, backup/restore và quyền truy cập đã bàn giao và được thử.
- [ ] Đội BAU đã thực hành kịch bản tiếp nhận, P1/P2, lỗi dữ liệu và thông điệp tích hợp.
- [ ] Hợp đồng hoặc cơ chế BAU tiếp nối có hiệu lực, không có khoảng trống hỗ trợ giữa dự án và vận hành.
- [ ] Cơ chế thay đổi, sửa lỗi khẩn, phân bổ chi phí gia hạn và thẩm quyền quyết định đã rõ.
- [ ] Biên bản đánh giá chuyển giao có bằng chứng, các chữ ký chuyên môn và người quyết định cuối cùng theo điều lệ/hợp đồng.

**Điểm cần ghi nhớ:** một phạm vi hỗ trợ ERP tốt phải làm rõ **ai hỗ trợ việc gì, trong bao lâu, đạt mức dịch vụ nào, và bằng chứng nào chứng minh đội vận hành đã tiếp nhận an toàn**. Hypercare, bảo hành và BAU có thể giao thoa nhưng không thay thế nghĩa vụ của nhau. Hệ thống chỉ nên chuyển sang vận hành thường xuyên khi quy trình trọng yếu ổn định, dữ liệu được đối soát, lỗi còn lại được quản lý minh bạch và người nhận thực sự đủ năng lực xử lý tình huống xảy ra tiếp theo.
