# Tổ chức ca hỗ trợ theo giờ hoạt động của kho, bán hàng, thanh toán và khóa kỳ

## 1. Mục tiêu và bối cảnh hỗ trợ ERP sau bàn giao

Trong dịch vụ **ERP_IMPLEMENTATION**, sau khi dự án hoàn tất bàn giao, hệ thống ERP bước vào vận hành thường xuyên. Giờ làm việc của các bộ phận không giống nhau: kho có thể nhận và xuất hàng từ sáng sớm đến tối; bán hàng có thể làm việc cuối tuần hoặc ngoài giờ văn phòng; thanh toán phụ thuộc giờ cut-off của ngân hàng; kế toán cần tăng cường hỗ trợ trong các ngày đóng kỳ, khóa sổ và lập báo cáo.

Nếu chỉ bố trí help desk theo giờ hành chính, người dùng có thể không nhận được hỗ trợ đúng lúc quy trình đang diễn ra. Một lỗi không thể in phiếu xuất lúc xe chờ ở cổng có tác động khác với lỗi hiển thị trên một báo cáo ít dùng. Ngược lại, mở đội hỗ trợ 24/7 cho mọi module có thể tốn kém mà không làm tăng chất lượng nếu không có nhu cầu hoặc người xử lý phù hợp.

Tổ chức ca hỗ trợ phải dựa trên **cửa sổ hoạt động nghiệp vụ, mức độ trọng yếu, thời gian đáp ứng cần thiết và năng lực xử lý theo từng tầng**. Bài này hướng dẫn:

- Thu thập giờ hoạt động và điểm cao tải của từng quy trình.
- Thiết kế coverage theo ca, ngày trong tuần, ngày nghỉ và các mốc đặc biệt.
- Phân tầng Service Desk, ERP functional, technical/integration và business owner.
- Tính nhu cầu nhân sự, bố trí on-call và người thay thế.
- Thiết lập SLA, escalation, bàn giao ca và runbook.
- Bảo đảm bảo mật, quyền truy cập và kiểm soát khi hỗ trợ ngoài giờ.
- Theo dõi hiệu quả và điều chỉnh lịch theo dữ liệu thực tế.

Mục tiêu là người dùng có thể nhận được hỗ trợ đúng mức trong toàn bộ cửa sổ nghiệp vụ đã cam kết, các sự cố trọng yếu được xử lý kịp thời và trách nhiệm giữa các ca không bị đứt đoạn.

## 2. Nguyên tắc thiết kế coverage

### 2.1. Theo giờ nghiệp vụ, không chỉ theo giờ văn phòng

Lịch hỗ trợ cần phản ánh lúc giao dịch thực sự phát sinh và lúc chậm trễ gây thiệt hại. Ví dụ:

- Kho cần hỗ trợ trước giờ nhận hàng, lúc giao ca, xuất hàng và kiểm kê.
- Bán hàng cần hỗ trợ trong giờ tiếp nhận đơn, xác nhận tồn, xuất hóa đơn và giao hàng.
- Thanh toán cần hỗ trợ trước giờ duyệt lệnh, tạo file ngân hàng và cut-off của ngân hàng.
- Đóng kỳ cần hỗ trợ trong cửa sổ batch, đối chiếu, journal, báo cáo và khóa posting period.

Không mặc định các bộ phận đều bắt đầu lúc 08:00 và kết thúc lúc 17:00.

### 2.2. Theo rủi ro và thời gian chịu đựng gián đoạn

Với từng quy trình, xác định:

- Mức độ ảnh hưởng nếu dừng.
- Thời gian tối đa có thể chờ trước khi ảnh hưởng lan rộng.
- Giao dịch có thể xếp hàng hoặc phải xử lý ngay.
- Có phương án thủ công được phê duyệt hay không.
- Thời điểm cuối cùng cần hoàn tất giao dịch.
- Nhóm nào có quyền quyết định nghiệp vụ.

Một giao dịch kho có xe chờ, một lệnh thanh toán sắp tới cut-off và một lỗi báo cáo nội bộ cần mức ưu tiên khác nhau.

### 2.3. Đúng kỹ năng ở đúng thời điểm

Có Service Desk trực không có nghĩa là đã có đủ năng lực xử lý. Ca hỗ trợ phải có đường tiếp cận tới người hiểu module, interface, dữ liệu và nghiệp vụ. Nếu L1 không giải quyết được, cần biết ai nhận L2/L3 và trong bao lâu.

### 2.4. Một đầu mối điều phối, nhiều nhóm chuyên môn

Người dùng cần một kênh tiếp nhận thống nhất. Sau khi ghi nhận, Service Desk/Incident Manager phân loại và điều phối tới đúng nhóm. Không để người dùng tự tìm từng chuyên gia hoặc gửi nhiều ticket cho cùng một sự cố.

### 2.5. Bảo đảm bàn giao liên tục

Ca sau phải nhận được trạng thái, bằng chứng, hành động tiếp theo, người đang xử lý và deadline. Sự cố P1 không được coi là đã bàn giao chỉ bằng cách gửi email cuối ca.

## 3. Khảo sát giờ hoạt động và nhu cầu hỗ trợ

### 3.1. Thu thập dữ liệu từ đơn vị nghiệp vụ

Với từng kho, cửa hàng, nhóm bán hàng, treasury/AP và nhóm đóng kỳ, ghi:

- Ngày hoạt động trong tuần và ngày nghỉ.
- Giờ bắt đầu/kết thúc theo mùa hoặc theo ca.
- Thời điểm nhận đơn, nhận hàng, xuất hàng, giao hàng.
- Cut-off thanh toán và giờ xử lý của ngân hàng/đối tác.
- Lịch batch, MRP, interface, closing và báo cáo.
- Khoảng thời gian có nhiều người dùng/giao dịch.
- Vai trò có mặt tại từng khung giờ.
- Sự cố nào cần phản hồi tức thời và sự cố nào có thể chờ.

### 3.2. Phân biệt giờ hoạt động và giờ hỗ trợ

Giờ hoạt động là lúc đơn vị thực hiện nghiệp vụ. Giờ hỗ trợ là lúc đội hỗ trợ có năng lực tiếp nhận và xử lý theo cam kết. Hai khoảng này có thể khác nhau:

- Kho hoạt động 06:00–22:00; L1 trực toàn cửa sổ, functional L2 có mặt theo ca, chuyên gia L3 on-call ngoài giờ cao điểm.
- Bán hàng hoạt động 08:00–20:00; hỗ trợ có thể kéo dài tới khi hoàn tất đơn/giao hàng cuối ngày.
- Thanh toán phụ thuộc cut-off ngân hàng; cần người có thẩm quyền xác nhận trước giờ gửi lệnh.
- Đóng kỳ có thể phát sinh công việc ngoài giờ; lịch tăng cường phải được phê duyệt trước.

Không quảng bá “hỗ trợ 24/7” nếu chỉ có người nhận ticket mà không có người có kỹ năng và quyền xử lý.

### 3.3. Xác định cửa sổ trọng yếu

Lập danh sách các khoảng thời gian mà gián đoạn gây hậu quả cao:

- Trước khi kho bắt đầu nhận/xuất hàng.
- Lúc bàn giao ca và kiểm kê.
- Trước cut-off xác nhận đơn hoặc giao hàng.
- Trước giờ duyệt và gửi payment file.
- Trong giờ chạy batch hoặc tích hợp với đối tác.
- Trong các bước close, reconciliation và period lock.

Các cửa sổ này là cơ sở để bố trí overlap, on-call và escalation sớm.

## 4. Ma trận giờ hoạt động theo quy trình

Bảng dưới đây là ví dụ ban đầu để thiết kế; dự án phải xác nhận theo lịch thực tế của từng địa điểm, đối tác và ngân hàng.

| Quy trình | Cửa sổ hoạt động minh họa | Điểm cần hỗ trợ | Nhu cầu trực |
|---|---|---|---|
| Kho/nhận hàng | 06:00–14:00 và 14:00–22:00 | In phiếu, nhận hàng, put-away, picking, xuất kho, scanner/WMS. | L1 xuyên hai ca; Warehouse/ERP L2 theo giờ cao điểm; L3 on-call. |
| Bán hàng | 08:00–20:00, có thể cả cuối tuần | Nhập đơn, giá/chiết khấu, tồn khả dụng, giao hàng, hóa đơn. | L1 trong cửa sổ bán; Sales/SD L2 và đầu mối kho. |
| Thanh toán | Theo lịch ngân hàng, ví dụ 08:30–17:00 | Payment proposal, phê duyệt, file ngân hàng, clearing, bank statement. | Treasury/AP owner trước cut-off; technical L2 theo lịch gửi file. |
| Đóng kỳ | Theo close calendar; tăng cường ngày cuối và đầu kỳ | Batch, posting, accrual, đối chiếu, báo cáo, khóa kỳ. | Close lead và chuyên gia module theo checkpoint; on-call ngoài giờ nếu được duyệt. |

### 4.1. Cửa sổ hỗ trợ phải tính cả thời gian chuẩn bị

Nếu ngân hàng đóng nhận lệnh lúc 16:00, hỗ trợ không nên chỉ bắt đầu lúc 15:55. Cần thời gian để kiểm tra payment proposal, xử lý lỗi, phê duyệt và gửi lại nếu được phép. Tương tự, kho cần hỗ trợ trước giờ xe đầu tiên tới, không chỉ sau khi phát sinh sự cố.

### 4.2. Khác biệt theo địa điểm

Mỗi kho/chi nhánh có thể có lịch riêng. Dùng lịch theo site/plant/warehouse, không áp một lịch chung nếu địa điểm có ca, ngày nghỉ hoặc múi giờ khác nhau. Các ngày lễ địa phương và lịch ngân hàng phải được đưa vào calendar.

## 5. Mô hình hỗ trợ nhiều tầng

### 5.1. L1 — Service Desk/First Line

L1 là đầu mối tiếp nhận:

- Ghi ticket, người dùng, đơn vị, quy trình và thời điểm.
- Xác định mức ảnh hưởng và deadline nghiệp vụ.
- Hướng dẫn thao tác đã có trong knowledge base.
- Kiểm tra thông tin cơ bản, trạng thái dịch vụ và thông báo đã biết.
- Thu thập business key, document ID, message ID và ảnh/log phù hợp.
- Chuyển L2 khi vượt quyền hoặc cần chuyên môn.

L1 không tự sửa dữ liệu, mở quyền rộng hoặc retry giao dịch chưa rõ trạng thái.

### 5.2. L2 — Chuyên gia nghiệp vụ và kỹ thuật

Có thể chia thành các nhóm:

- ERP Functional: FI/CO, MM, SD, PP, HCM và module liên quan.
- Integration/Middleware: API, EDI, queue, mapping và message.
- Basis/Platform/Database: job, hiệu năng, kết nối, database và hạ tầng.
- Security/IAM: user, role, authorization và SoD.
- Data/Migration: master data, số dư và reconciliation.

L2 điều tra nguyên nhân, xử lý theo runbook và phối hợp process owner. Các thay đổi cấu hình phải theo change control.

### 5.3. L3 — Product/Vendor/Development

L3 xử lý lỗi sản phẩm, code, nền tảng hoặc vấn đề cần nhà cung cấp. Cần có:

- Hợp đồng support và severity matrix.
- Kênh mở case và điều kiện escalation.
- Phiên bản, log và bằng chứng cần gửi.
- Thời gian phản hồi/khắc phục theo hợp đồng.
- Phương án tạm và cách theo dõi bản vá.

L3 không thay thế người chịu trách nhiệm nghiệp vụ nội bộ.

### 5.4. Business owner và người có thẩm quyền

Một số vấn đề cần quyết định nghiệp vụ chứ không phải thao tác kỹ thuật:

- Có cho phép xử lý đơn ngoại lệ không?
- Có mở lại posting period không?
- Có duyệt thanh toán hoặc journal không?
- Có chấp nhận giao hàng theo phương án tạm không?
- Có dừng nhận hàng hoặc dừng bán không?

Các quyết định này thuộc process owner/người được ủy quyền. Đội IT không tự phê duyệt thay.

## 6. Thiết kế ca trực và overlap

### 6.1. Ca trực liên tục cho cửa sổ dài

Với kho hoạt động 06:00–22:00, có thể thiết kế hai ca L1/L2 có phần giao nhau:

| Ca | Giờ minh họa | Mục đích |
|---|---|---|
| Ca sáng | 05:45–14:15 | Chuẩn bị trước khi kho mở, hỗ trợ cao điểm buổi sáng. |
| Ca chiều | 13:45–22:15 | Nhận bàn giao trước khi ca sáng kết thúc, hỗ trợ đến khi kho đóng. |

Khoảng overlap 30 phút dùng để bàn giao incident, backlog, lịch batch và các giao dịch đang xử lý. Thời gian làm việc, nghỉ giữa ca, giới hạn giờ làm và chế độ trực phải được HR/đơn vị sử dụng lao động phê duyệt theo quy định áp dụng.

### 6.2. Ca mở rộng cho bán hàng

Nếu bán hàng kết thúc lúc 20:00, cần bảo đảm L1 còn trực đến khi đơn cuối cùng được xác nhận hoặc có quy trình chuyển ticket ngoài giờ. Chuyên gia Sales/SD có thể trực luân phiên hoặc on-call theo mức rủi ro và volume.

### 6.3. Thanh toán theo cut-off

Không nhất thiết duy trì một chuyên gia Treasury trực toàn ngày nếu chỉ có một số cửa sổ thanh toán. Có thể:

- Bố trí Treasury/AP owner có mặt trước giờ tạo/duyệt lệnh.
- Bố trí technical/integration support trong cửa sổ gửi file và nhận response.
- Có người thay thế được ủy quyền khi approver chính vắng mặt.
- Quy định cách xử lý lệnh đã gửi nhưng chưa có trạng thái cuối.

### 6.4. Đóng kỳ theo lịch tăng cường

Close calendar cần chỉ rõ ngày và giờ cần thêm người:

- Trước cut-off giao dịch.
- Khi chạy batch/depreciation/valuation.
- Khi đối chiếu AP/AR/Inventory/FA/Bank.
- Khi xử lý journal và accrual.
- Khi review Trial Balance và báo cáo.
- Khi khóa kỳ và kiểm tra quyền posting.

Không cần trực tăng cường như nhau trong mọi ngày của tháng. Tăng ca theo checkpoint và workload dự báo.

## 7. Bố trí nhân sự và tính nhu cầu coverage

### 7.1. Tách nhu cầu phủ giờ khỏi nhu cầu xử lý ticket

Có hai bài toán:

1. **Coverage:** cần có người ở những khung giờ nào, với kỹ năng nào.
2. **Capacity:** có đủ người xử lý số lượng và độ phức tạp ticket trong các khung giờ đó không.

Một người có thể đủ xử lý ticket trung bình nhưng không thể đồng thời trực kho, thanh toán và hỗ trợ closing. Cần xét concurrency và kỹ năng thay thế.

### 7.2. Ước lượng khối lượng công việc

Có thể ước lượng workload theo:

\[
W=\sum_i N_i\times T_i
\]

Trong đó \(N_i\) là số ticket dự kiến của nhóm \(i\) trong kỳ và \(T_i\) là thời gian xử lý trung bình của nhóm đó. Tính riêng thời gian xử lý, thời gian chờ người dùng và thời gian chờ nhóm khác.

Nếu dùng dữ liệu ticket, nên phân tích theo giờ, ngày trong tuần, module, severity và địa điểm. Trung bình ngày có thể che peak ở đầu ca hoặc trước cut-off.

### 7.3. Ước lượng số người trực

Với coverage cần \(H\) giờ-người mỗi tuần và thời lượng làm việc hữu ích đã được phê duyệt của một nhân sự là \(h\) giờ/tuần:

\[
FTE_{\text{base}}=\frac{H}{h}
\]

Đây chỉ là mức nền. Kế hoạch thực tế cần cộng/điều chỉnh theo nghỉ phép, đào tạo, họp, bệnh, overlap, trực dự phòng, kỹ năng chuyên biệt và giới hạn giờ làm. Không dùng công thức này để tự đặt lịch làm vượt quy định hoặc không có ngày nghỉ.

### 7.4. Kỹ năng dự phòng

Với mỗi ca, xác định:

- Ai là primary và secondary.
- Ai có thể thay thế theo từng module.
- Người có quyền phê duyệt nghiệp vụ có sẵn không.
- L3/vendor contact có sẵn trong khung cần thiết không.
- Có nguy cơ một người duy nhất nắm kiến thức hoặc quyền xử lý không.

Không xếp lịch mà mọi ticket FI đều phụ thuộc vào một chuyên gia duy nhất không có backup.

## 8. On-call và hỗ trợ ngoài giờ

### 8.1. Khi nào cần on-call?

On-call phù hợp với sự cố ít xảy ra nhưng tác động lớn, hoặc kỹ năng chỉ cần trong một số tình huống:

- ERP/Integration outage ảnh hưởng nhiều đơn vị.
- Không thể post hoặc ghi nhận giao dịch trọng yếu.
- Interface ngân hàng hoặc WMS dừng trong cửa sổ quan trọng.
- Lỗi dữ liệu có nguy cơ tạo duplicate hoặc sai số dư.
- Cần quyết định khôi phục/rollback.
- Sự cố trong thời gian batch hoặc close ngoài giờ.

On-call không có nghĩa nhân sự phải luôn mở máy và tự theo dõi mọi dashboard. Cần có hệ thống paging, người điều phối, thời gian phản hồi và quy tắc kích hoạt rõ.

### 8.2. Lịch on-call

Lịch phải ghi:

- Primary và backup.
- Kỹ năng/module phụ trách.
- Khung giờ và ngày hiệu lực.
- Kênh liên hệ/paging.
- Thời gian xác nhận nhận cuộc gọi.
- Điều kiện triệu tập incident bridge.
- Cách chuyển giao nếu người trực không phản hồi.

### 8.3. Bảo vệ sức khỏe và tính bền vững

Thiết kế lịch trực theo chính sách nhân sự và quy định lao động tại nơi làm việc. Cần có luân phiên, nghỉ bù khi áp dụng, giới hạn số đêm trực liên tiếp và người thay thế. Không để cùng một người vừa trực ca dài vừa tiếp tục on-call đêm mà không đánh giá rủi ro mệt mỏi.

## 9. SLA, mức độ sự cố và thời gian phản hồi

### 9.1. Phân loại mức độ

| Mức | Ví dụ | Cách điều phối |
|---|---|---|
| P1/Critical | Kho không thể xuất hàng trên diện rộng; payment run không thể hoàn tất sát cut-off; closing bị chặn; nguy cơ sai dữ liệu trọng yếu. | Kích hoạt incident bridge, gọi primary/backup và business owner ngay. |
| P2/High | Một quy trình/đơn vị bị ảnh hưởng đáng kể, có workaround giới hạn. | Giao L2 theo module, cập nhật định kỳ và theo dõi deadline. |
| P3/Medium | Một nhóm nhỏ bị ảnh hưởng, nghiệp vụ còn cách xử lý được phê duyệt. | Xử lý theo hàng đợi có ưu tiên. |
| P4/Low | Yêu cầu hướng dẫn hoặc lỗi hình thức không ảnh hưởng giao dịch. | Xử lý trong giờ hỗ trợ tiêu chuẩn. |

Mức độ phải dựa trên tác động, phạm vi và deadline, không chỉ theo cảm nhận người báo lỗi.

### 9.2. Response, restore và resolution

- **Response time:** thời gian tới khi có người tiếp nhận và xác nhận.
- **Restore/workaround time:** thời gian khôi phục dịch vụ hoặc cung cấp cách làm an toàn.
- **Resolution time:** thời gian xử lý nguyên nhân gốc.

Ba thời gian này khác nhau. Một P1 có thể cần khôi phục trong thời gian ngắn bằng phương án tạm được duyệt, trong khi fix triệt để cần release sau.

### 9.3. SLA minh họa

| Mức | Xác nhận tiếp nhận | Cập nhật tình hình | Mục tiêu khôi phục ban đầu |
|---|---:|---:|---:|
| P1 | 15 phút | Mỗi 30 phút | Theo RTO/incident plan đã phê duyệt. |
| P2 | 30 phút | Mỗi 60 phút | Theo SLA của quy trình. |
| P3 | 4 giờ làm việc | Mỗi ngày làm việc | Theo backlog priority. |
| P4 | 1 ngày làm việc | Khi có thay đổi | Theo lịch service request. |

Đây là ví dụ để xây dựng service catalogue, không phải cam kết mặc định. Hợp đồng, năng lực đội hỗ trợ, RTO, lịch nghiệp vụ và mức criticality phải quyết định SLA chính thức.

## 10. Escalation và điều phối incident

### 10.1. Luồng escalation

1. Người dùng báo qua portal/hotline/kênh được công bố.
2. L1 ghi nhận và xác định process, site, business impact, deadline.
3. Nếu P1/P2, L1 chuyển ngay tới incident coordinator và resolver group.
4. L2 xác định điểm dừng, phạm vi, workaround và nhu cầu L3.
5. Business/Process Owner quyết định ngoại lệ nghiệp vụ.
6. Incident Manager cập nhật stakeholder và theo dõi SLA.
7. Sau khôi phục, owner xác nhận giao dịch và dữ liệu.
8. Problem Manager theo dõi root cause và phòng ngừa tái diễn.

### 10.2. Điều kiện escalation ngay

- Nhiều địa điểm hoặc pháp nhân cùng bị ảnh hưởng.
- Giao dịch tiền, hàng hoặc dữ liệu trọng yếu có nguy cơ sai/trùng.
- Sắp tới cut-off ngân hàng, giao hàng hoặc khóa kỳ.
- Không có người có quyền xử lý trong ca.
- Vượt response/restore target.
- Cần quyết định dừng quy trình, rollback hoặc mở lại kỳ.

### 10.3. Một incident, một coordinator

Có thể có nhiều ticket liên quan cùng một outage. Tạo major incident cha và liên kết ticket con để tránh nhiều nhóm xử lý độc lập. Incident Coordinator duy trì timeline, decision log và cập nhật chung.

## 11. Bàn giao giữa các ca

### 11.1. Nội dung bàn giao bắt buộc

- Ca bàn giao, người giao và người nhận.
- Incident ID, severity và process/site bị ảnh hưởng.
- Business key, document ID, message/correlation ID nếu có.
- Trạng thái cuối đã xác minh và timestamp.
- Hành động đã thực hiện, kết quả và bằng chứng.
- Retry/queue/job đang chạy hoặc cần dừng.
- Rủi ro duplicate, dữ liệu hoặc deadline.
- Owner hiện tại, next action và hạn hoàn thành.
- Người cần escalation và lần cập nhật tiếp theo.

### 11.2. Handover overlap

Dành thời gian overlap đủ để người nhận hỏi lại và xác nhận đã nhận ownership. Với P1, tổ chức cuộc gọi bàn giao trực tiếp; không chỉ gửi email hoặc cập nhật ticket rồi rời ca.

### 11.3. Xác nhận bàn giao

Người nhận xác nhận:

- Đã đọc timeline và evidence.
- Biết trạng thái thực tế, không dựa trên giả định.
- Có quyền và công cụ cần thiết.
- Biết người liên hệ và deadline.
- Chấp nhận ownership hoặc chỉ rõ blocker cần escalation.

Nếu không có người nhận phù hợp, ca hiện tại phải escalates theo quy trình; không được đóng ticket hoặc bỏ trực mà không có người tiếp quản.

## 12. Lịch hỗ trợ mẫu theo ngày

Ví dụ lịch vận hành cho một doanh nghiệp có kho hai ca, bán hàng kéo dài và thanh toán theo giờ ngân hàng:

| Giờ | Kho | Bán hàng | Thanh toán | Hỗ trợ chung |
|---|---|---|---|---|
| 05:45–06:00 | Ca sáng chuẩn bị | Chưa mở | Chưa mở | L1 mở ca, kiểm tra dashboard và incident đêm. |
| 06:00–08:00 | Nhận hàng/xuất sớm | Chuẩn bị đơn | Chuẩn bị payment nếu có | L1 + Warehouse L2. |
| 08:00–13:45 | Hoạt động | Hoạt động cao điểm | Payment/approval | L1 + Warehouse/Sales/Finance L2 theo lịch. |
| 13:45–14:15 | Bàn giao kho | Hoạt động | Payment/clearing | Overlap ca kho, bàn giao incident. |
| 14:15–17:00 | Ca chiều | Hoạt động | Cut-off và đối chiếu | L1 + L2 liên quan; Treasury trước cut-off. |
| 17:00–20:00 | Hoạt động | Bán hàng đến cuối ngày | Theo dõi trạng thái lệnh đã gửi | L1 + Warehouse/Sales L2; on-call cho P1 ngoài lịch. |
| 20:00–22:00 | Hoàn tất xuất/đóng kho | Chốt đơn/giao hàng | Theo dõi exception nếu có | L1 + Warehouse L2; bàn giao sang on-call. |
| 22:00–22:15 | Đóng kho | Ngoài giờ | Ngoài giờ | Xác nhận queue, giao dịch treo và handover. |

Lịch này là minh họa. Nếu kho làm cuối tuần, phải thêm lịch cuối tuần và người thay thế. Nếu bán hàng có đơn sau 20:00, cần định nghĩa rõ ai nhận hỗ trợ và cách xử lý ticket đến sáng hôm sau.

## 13. Lịch tăng cường cho thanh toán và đóng kỳ

### 13.1. Ngày thanh toán

Lập lịch ngược từ bank cut-off:

1. Kiểm tra payment proposal và master bank detail.
2. Xử lý invoice block/exception.
3. Treasury/Approver duyệt theo thẩm quyền.
4. Technical/Integration kiểm tra file, kết nối và ACK.
5. Theo dõi business response hoặc bank status cuối.
6. Đối chiếu clearing và bank statement.

Bố trí primary và backup cho cả approver nghiệp vụ lẫn người hỗ trợ kỹ thuật. Không để một người duy nhất vừa tạo vừa duyệt lệnh nếu kiểm soát SoD yêu cầu tách biệt.

### 13.2. Ngày đóng kỳ

Tạo roster riêng theo close calendar:

| Cửa sổ | Nhóm cần có | Điểm kiểm soát |
|---|---|---|
| Trước cut-off | AP, AR, Warehouse, Sales, Integration | Giao dịch mở, queue, giao dịch offline. |
| Subledger close | AP, AR, Inventory, FA, Payroll | Báo cáo chi tiết và reconciliation. |
| GL close | Finance/GL, CO, Treasury | Journal, accrual, depreciation, FX. |
| Review | Finance Lead, Controller, Data Owner | Chênh lệch, exception, sign-off. |
| Period lock | Finance, Basis/Security, Operations | Quyền posting, lock evidence và báo cáo cuối. |

Nếu có batch chạy ngoài giờ, xác định ai nhận alert, ai được phép restart job và ai xác nhận dữ liệu sau khi chạy lại.

### 13.3. Không tự động mở rộng quyền trong mùa cao điểm

Tăng nhân sự trực không đồng nghĩa cấp quyền rộng hơn. Quyền hỗ trợ cần theo least privilege, thời hạn và phê duyệt; truy cập khẩn cấp phải có audit log và review sau sự cố.

## 14. Bảo mật và kiểm soát khi hỗ trợ ngoài giờ

### 14.1. Xác thực và quyền

- Dùng tài khoản cá nhân, MFA và quyền theo vai trò.
- Không chia sẻ tài khoản admin hoặc dùng chung credential.
- Quyền nâng cao chỉ cấp theo quy trình emergency access, có thời hạn.
- Mọi thay đổi cấu hình/production phải có change record và approval.
- Người hỗ trợ không tự phê duyệt giao dịch nghiệp vụ thay người có thẩm quyền.

### 14.2. Bằng chứng và dữ liệu

- Chỉ thu thập log/payload cần thiết.
- Che thông tin cá nhân, tài khoản ngân hàng và dữ liệu nhạy cảm khi chia sẻ.
- Dùng kênh lưu trữ được phê duyệt, giới hạn quyền truy cập.
- Ghi ai truy cập, tải hoặc thay đổi dữ liệu.
- Thu hồi quyền tạm sau khi kết thúc incident.

### 14.3. Emergency access

Nếu cần truy cập khẩn cấp:

1. Ghi incident/change ID và lý do.
2. Xin phê duyệt theo emergency access policy.
3. Cấp đúng role/phạm vi và thời hạn.
4. Ghi log hành động.
5. Người độc lập review sau sự cố.
6. Thu hồi quyền và lưu bằng chứng.

## 15. Công cụ và tài liệu hỗ trợ ca trực

Mỗi ca cần truy cập tới:

- Service desk/ITSM và major incident channel.
- Dashboard ERP, integration, queue và batch.
- Knowledge base, SOP và runbook theo module.
- Contact tree, on-call roster và escalation matrix.
- Close calendar, bank cut-off và lịch hoạt động theo site.
- Danh sách known issue, workaround được duyệt và expiry.
- Mẫu handover và decision log.
- Công cụ kiểm tra quyền, log và trạng thái chứng từ theo phạm vi được cấp.

Runbook phải ghi điều kiện bắt đầu, bước kiểm tra, hành động được phép, điều kiện dừng, cách rollback và người cần phê duyệt. Không chỉ liệt kê lệnh kỹ thuật mà thiếu hậu quả nghiệp vụ.

## 16. Chỉ số đo hiệu quả ca hỗ trợ

| Chỉ số | Ý nghĩa |
|---|---|
| Coverage adherence | Tỷ lệ thời gian có đúng kỹ năng theo roster đã cam kết. |
| First response time | Thời gian từ ticket tới phản hồi đầu tiên. |
| Restore/resolution time | Thời gian khôi phục và thời gian xử lý dứt điểm. |
| SLA breach by business window | Số lần vi phạm SLA theo khung giờ nghiệp vụ. |
| Backlog at shift handover | Số ticket còn mở khi đổi ca. |
| Reopen/repeat incident rate | Sự cố mở lại hoặc lặp lại. |
| On-call activation rate | Tần suất gọi trực ngoài giờ. |
| Workaround expiry breach | Workaround quá hạn chưa được thay thế. |
| Business downtime | Thời gian quy trình bị gián đoạn. |
| User satisfaction by unit | Mức hài lòng theo kho, bán hàng, Finance và địa điểm. |

Đọc chỉ số theo từng khung giờ và nhóm kỹ năng. SLA tổng thể đạt vẫn có thể che việc ca đêm thường xuyên không có người L2.

## 17. Rà soát và cải tiến lịch trực

Theo chu kỳ đã thống nhất, review:

- Ticket volume theo giờ/ngày/site/module.
- P1/P2 và các lần vượt SLA.
- Queue/incident phát sinh trước cut-off.
- Thời gian chờ L2/L3.
- Số lần on-call bị kích hoạt.
- Backlog và lỗi lặp qua các ca.
- Nghỉ phép, overtime và mức độ mệt mỏi của nhân sự.
- Thay đổi giờ hoạt động, rollout thêm kho/chi nhánh hoặc ngân hàng.

Điều chỉnh roster dựa trên dữ liệu, không chỉ dựa vào phàn nàn riêng lẻ. Khi thêm địa điểm, module hoặc thay đổi lịch bán hàng/kho, phải cập nhật coverage matrix, contact tree, SLA và ngân sách.

## 18. Ví dụ thực hành: một ngày có thanh toán và đóng kỳ

**Tình huống minh họa:** Kho hoạt động 06:00–22:00, bán hàng 08:00–20:00, ngân hàng nhận payment file tới 16:00 và ngày cuối tháng cần hoàn tất đối chiếu/khóa kỳ trước 22:00.

### 18.1. Phân bổ người trực

| Nhóm | Coverage minh họa | Người chịu trách nhiệm |
|---|---|---|
| Service Desk L1 | 05:45–22:15 | Shift Lead và nhân sự L1 theo ca. |
| Warehouse/Inventory L2 | 05:45–22:15, overlap lúc đổi ca | Functional primary và backup. |
| Sales/SD L2 | 08:00–20:00 | Sales functional owner/on-call. |
| Treasury/AP L2 | 08:00–16:30 | Treasury primary, approver backup. |
| Finance/GL Close L2 | 16:00–22:30 trong ngày close | Close Lead và GL/CO support. |
| Integration/Platform | Giờ cao điểm + on-call P1 | Integration primary/secondary. |
| Incident Manager | Giờ vận hành; P1 ngoài giờ qua paging | Incident Coordinator. |

### 18.2. Sự cố phát sinh

Lúc 15:35, payment file bị từ chối do bank account reference không hợp lệ. Treasury L2 kiểm tra beneficiary và xác nhận dữ liệu master cần được sửa theo quy trình. Integration L2 kiểm tra file chưa được ngân hàng chấp nhận; Finance Owner phê duyệt thay đổi dữ liệu. Nhóm gửi lại file theo business reference đã giữ nguyên, sau đó đối chiếu bank response. Không gửi lại lệnh mới khi trạng thái ngân hàng chưa rõ.

Lúc 19:50, kho phát hiện queue WMS tăng. L1 tạo incident và gọi Warehouse/Integration L2 trong ca. Nhóm xác minh queue age, kiểm tra worker và trạng thái chứng từ đích trước khi retry. Nếu cần tiếp tục sau 22:15, ca chiều bàn giao incident cho on-call với business key, message ID, queue age, kết quả tra cứu và next action.

Trong close window, Finance/GL L2 theo dõi batch và reconciliation. Nếu còn chênh lệch trọng yếu hoặc giao dịch Unknown, Close Lead báo Finance Owner và không tự khóa kỳ chỉ để kịp giờ. Incident Manager điều phối kỹ thuật; người có thẩm quyền quyết định hoãn hoặc xử lý theo close policy.

### 18.3. Bài học từ ví dụ

- Treasury phải được bố trí trước bank cut-off, không chỉ trong giờ văn phòng chung.
- Kho cần L2 có mặt theo hai ca vì sự cố WMS có thể chặn hàng.
- Integration cần on-call có paging và người thay thế.
- Close window cần roster riêng và quyền quyết định thuộc Finance.
- Handover phải giữ nguyên business key và trạng thái đã xác minh.

## 19. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng giờ hành chính cho mọi module. | Kho/bán hàng/thanh toán thiếu hỗ trợ đúng giờ. | Khảo sát cửa sổ hoạt động theo site và quy trình. |
| Có L1 nhưng không có L2 phù hợp. | Ticket được nhận nhưng không được xử lý. | Roster theo kỹ năng và backup. |
| Gọi on-call không có paging/response target. | Không biết ai đã nhận sự cố. | Quy định primary, secondary và escalation timeout. |
| Không có overlap giữa ca. | Mất thông tin, xử lý trùng hoặc bỏ sót incident. | Handover có xác nhận và thời gian giao ca. |
| Coi mọi giao dịch treo là lỗi để retry. | Tạo duplicate hoặc side effect. | Kiểm tra trạng thái đích và business key trước. |
| Dùng tài khoản admin chung ngoài giờ. | Mất audit và tăng rủi ro bảo mật. | Emergency access có thời hạn và review. |
| Không bố trí backup cho approver. | Lệnh thanh toán/close bị chặn khi người chính vắng mặt. | Ủy quyền đúng policy và SoD. |
| Không tăng cường vào ngày đóng kỳ. | Chậm báo cáo hoặc khóa kỳ thiếu kiểm soát. | Roster theo close calendar và checkpoint. |
| Chỉ đo SLA toàn tháng. | Che khung giờ thiếu coverage. | Phân tích theo giờ, ca, module và site. |
| Duy trì lịch trực không xem lại. | Thiếu người khi hoạt động thay đổi, lãng phí khi nhu cầu giảm. | Review roster bằng ticket và business volume. |

## 20. Checklist tổ chức ca hỗ trợ sau bàn giao

### Nhu cầu và coverage

- [ ] Đã khảo sát giờ hoạt động kho, bán hàng, thanh toán và đóng kỳ.
- [ ] Có lịch theo site, ca, ngày trong tuần, ngày nghỉ và múi giờ.
- [ ] Cửa sổ trọng yếu và deadline nghiệp vụ đã xác định.
- [ ] Coverage L1/L2/L3 và business owner được lập theo kỹ năng.
- [ ] Có primary, secondary và phương án thay thế.

### Lịch ca và on-call

- [ ] Ca trực có overlap và thời gian handover.
- [ ] On-call có paging, response target và escalation.
- [ ] Close calendar và bank cut-off được đưa vào roster.
- [ ] Nhân sự có nghỉ ngơi, luân phiên và phê duyệt theo chính sách.
- [ ] Có người thay thế cho approver và vai trò critical.

### Quy trình và kiểm soát

- [ ] SLA tách response, restore và resolution.
- [ ] P1/P2 có incident coordinator và major incident channel.
- [ ] Runbook có điều kiện dừng, rollback và business approval.
- [ ] Emergency access có thời hạn, log và review.
- [ ] Handover có business key, status, evidence, owner và next action.

### Theo dõi và cải tiến

- [ ] Dashboard hiển thị backlog, SLA, queue age và coverage theo ca.
- [ ] Có KPI theo site, module và khung giờ.
- [ ] Roster được review khi giờ hoạt động hoặc volume thay đổi.
- [ ] Người dùng biết kênh hỗ trợ và giờ cam kết.
- [ ] Operations/Service Owner xác nhận mô hình hỗ trợ trước khi bàn giao hoàn tất.

**Kết quả cần đạt:** ca hỗ trợ ERP phải được tổ chức theo thời điểm và mức độ trọng yếu của công việc thực tế tại kho, bán hàng, thanh toán và đóng kỳ. Mỗi cửa sổ nghiệp vụ cần có đầu mối tiếp nhận, kỹ năng xử lý, người thay thế, SLA, escalation và bàn giao rõ ràng. Lịch trực phải được kiểm chứng bằng dữ liệu ticket và hoạt động, bảo đảm bảo mật và sức khỏe nhân sự, đồng thời được cập nhật khi giờ vận hành hoặc quy mô doanh nghiệp thay đổi.
