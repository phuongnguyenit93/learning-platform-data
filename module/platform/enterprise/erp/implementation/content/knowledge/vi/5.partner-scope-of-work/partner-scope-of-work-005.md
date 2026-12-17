# Kế hoạch nhân sự chủ chốt và cơ chế thay thế nhân sự trong phạm vi đối tác triển khai ERP

## 1. Vai trò của kế hoạch nhân sự trong hợp đồng triển khai

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch, thiết kế, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban đến nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Kết quả phụ thuộc lớn vào việc đúng chuyên gia **có mặt đúng thời điểm**, hiểu quy trình và đủ thẩm quyền chuyên môn để giải quyết vấn đề.

Hồ sơ đề xuất có thể nêu một kiến trúc sư ERP nhiều kinh nghiệm nhưng đến giai đoạn thiết kế người đó chỉ tham gia vài cuộc họp; chuyên gia dữ liệu có thể rời dự án ngay trước đối soát số dư; hoặc người hiểu tích hợp giữa ERP và kho nghỉ giữa kiểm thử SIT. Những khoảng trống này dẫn tới chậm quyết định, mất kiến thức, phát sinh lỗi và rủi ro go-live, ngay cả khi phần mềm được chọn là phù hợp.

Vì vậy, trong **phạm vi công việc của đối tác (Statement of Work – SOW)**, kế hoạch nhân sự phải quy định được **vai trò, năng lực, người được phân công, tỷ lệ tham gia, giai đoạn, sản phẩm bàn giao, người dự phòng, cách thay thế và trách nhiệm duy trì tiến độ/chất lượng**. Không nên chỉ đính kèm danh sách CV.

Sau bài này, người học có thể:

- Xác định vị trí nhân sự chủ chốt theo các luồng ERP và mốc triển khai có rủi ro.
- Lập bảng phân bổ nguồn lực theo giai đoạn, kiểm tra tính khả dụng thực tế và tránh dùng một người cho nhiều việc cùng lúc.
- Viết điều khoản SOW có thể kiểm chứng về cam kết nhân sự, việc thay đổi và bảo đảm chuyển giao kiến thức.
- Xử lý tình huống nhân sự thay thế không tương đương hoặc rời dự án sát SIT, UAT, cutover và hypercare.

## 2. Phân biệt nhân sự chủ chốt, nhân sự hỗ trợ và người dự phòng

| Khái niệm | Ý nghĩa trong dự án | Điều cần thể hiện trong SOW |
|---|---|---|
| **Nhân sự chủ chốt (key personnel)** | Vai trò có ảnh hưởng đáng kể tới kiến trúc, nghiệp vụ trọng yếu, dữ liệu, tích hợp, kiểm soát hoặc quyết định chuyển giai đoạn. | Vai trò, tiêu chuẩn năng lực, người cụ thể hoặc cơ chế chốt người, thời gian tham gia và quyền phê duyệt thay thế. |
| **Nhân sự thực hiện (delivery team)** | Tư vấn cấu hình, lập trình, kiểm thử, hỗ trợ dữ liệu, đào tạo và các công việc theo kế hoạch. | Quy mô, năng lực theo nhóm, sản lượng cam kết, trách nhiệm chất lượng và điều kiện bổ sung/giảm tải. |
| **Người dự phòng (backup/deputy)** | Người được tiếp cận thông tin phù hợp và có thể tiếp quản một phần hoặc toàn bộ nhiệm vụ theo kế hoạch liên tục. | Phạm vi dự phòng, mức sẵn sàng, năng lực, lịch bàn giao định kỳ, giới hạn quyền truy cập. |
| **Người thay thế chính thức (replacement)** | Nhân sự tiếp nhận vai trò lâu dài khi người được chỉ định không còn đáp ứng cam kết. | Điều kiện kích hoạt, hồ sơ đánh giá, phê duyệt, thời gian chồng lấn và tiêu chí bàn giao. |
| **Chuyên gia theo đợt (on-demand specialist)** | Chuyên gia bảo mật, hiệu năng, thuế, hạ tầng hoặc sản phẩm xuất hiện tại những mốc cụ thể. | Thời điểm gọi, thời gian phản hồi, sản phẩm cần tạo, giới hạn công việc và điều kiện phát sinh phí. |

**Key personnel không đồng nghĩa toàn bộ nhân sự đều phải có tên trong hợp đồng.** Với vị trí có thể thay đổi theo khối lượng, có thể cam kết tiêu chuẩn kỹ năng và năng lực đội. Nhưng các vai trò quyết định chất lượng như Solution Architect, Functional Lead, Data Migration Lead hay Cutover Lead cần cách kiểm soát người đảm nhiệm nghiêm ngặt hơn.

Đồng thời, **nhân sự chủ chốt của đối tác không thay thế vai trò chịu trách nhiệm phía doanh nghiệp**. Chủ quy trình khách hàng vẫn có quyền xác nhận thiết kế/UAT; chủ dữ liệu/tài chính vẫn ký đối soát; cấp quản trị được ủy quyền vẫn quyết định go-live. Đối tác chịu trách nhiệm chuẩn bị, thực hiện và chứng minh phần việc đã nhận.

## 3. Từ phạm vi triển khai đến nhu cầu nhân sự

### 3.1. Các đầu vào bắt buộc trước khi lập kế hoạch

Trưởng dự án hai bên cần thống nhất tối thiểu:

1. **Phạm vi:** pháp nhân, quốc gia, chi nhánh, nhà máy/kho, phân hệ và số đợt triển khai; ranh giới cấu hình chuẩn, tùy chỉnh và sản phẩm bên thứ ba.
2. **Quy trình trọng yếu:** procure-to-pay (P2P), order-to-cash (O2C), record-to-report (R2R), sản xuất nếu áp dụng; các bước liên phòng ban và ngoại lệ.
3. **Tích hợp:** danh sách hệ thống nguồn/đích, số lượng giao diện, mức độ phức tạp, điểm kiểm soát dữ liệu, môi trường và người sở hữu đầu cuối.
4. **Dữ liệu:** quy mô bản ghi, chất lượng nguồn, quy tắc ánh xạ, số lần chạy thử migration, số dư và giao dịch mở cần đối soát.
5. **An ninh và kiểm soát:** vai trò truy cập, xung đột nhiệm vụ (SoD), dấu vết kiểm toán, kiểm thử bảo mật và yêu cầu tuân thủ áp dụng.
6. **Mốc dự án:** thời điểm design sign-off, build, SIT, UAT, diễn tập cutover, go/no-go, go-live, hypercare và chuyển giao vận hành.
7. **Ràng buộc huy động:** làm việc tại chỗ/từ xa, múi giờ, ngày nghỉ, ngôn ngữ làm việc, thời gian hỗ trợ ngoài giờ, quy tắc truy cập môi trường.

Mỗi đầu vào cần người xác nhận và trạng thái **đã chốt / giả định / cần làm rõ**. Một lịch go-live sớm nhưng chưa xác nhận số interface hoặc độ bẩn của dữ liệu chỉ cho phép lập **kế hoạch nguồn lực sơ bộ**; cần quy định cách điều chỉnh sau khảo sát chi tiết.

### 3.2. Lập bản đồ công việc – năng lực

| Dòng công việc | Năng lực dẫn dắt cần có | Rủi ro nếu không đủ người |
|---|---|---|
| Khảo sát và thiết kế quy trình | Functional Lead theo phân hệ, Solution Architect | Thiết kế không phản ánh ngoại lệ liên phòng ban. |
| Cấu hình và mở rộng | Chuyên gia cấu hình, kỹ sư phát triển, người review kỹ thuật | Tùy chỉnh khó nâng cấp; lỗi chất lượng cấu hình. |
| Tích hợp | Integration Lead, chủ hệ thống nguồn/đích, kỹ sư API | Giao dịch mất/trùng, lỗi không được theo dõi hoặc khôi phục. |
| Chuyển đổi dữ liệu | Data Migration Lead, chuyên gia ETL, chủ dữ liệu phía khách hàng | Sai ánh xạ, thiếu chứng từ mở, không đối soát được số dư. |
| Phân quyền và kiểm soát | Security/Authorization Lead, chủ kiểm soát khách hàng | Lộ dữ liệu, xung đột phân nhiệm, thiếu nhật ký. |
| SIT/UAT liên phòng ban | Test Lead, chức năng/tích hợp/dữ liệu và key users | Test không phủ luồng trọng yếu, thiếu bằng chứng nghiệm thu. |
| Cutover/go-live | Cutover Lead, kiến trúc, dữ liệu, tích hợp, hỗ trợ vận hành | Bỏ sót bước, không biết ai ra lệnh dừng/khôi phục. |
| Hypercare và bàn giao | Service Transition Lead, các chuyên gia phân hệ | Sự cố kéo dài, kiến thức ở lại đội dự án thay vì đội vận hành. |

**Cách chọn vị trí chủ chốt:** đánh giá cả mức độ ảnh hưởng, tính khan hiếm của kỹ năng, kiến thức ngầm khó chuyển giao, số hệ thống phụ thuộc và khả năng thay thế đúng thời điểm. Một chuyên gia tích hợp duy nhất hiểu sáu giao diện trọng yếu có thể là key person dù không có chức danh quản lý.

## 4. Cấu trúc đội dự án và quyền quyết định

Một đội triển khai ERP thường có hai tuyến trách nhiệm: phía **khách hàng** sở hữu yêu cầu, dữ liệu và quyền nghiệm thu; phía **đối tác** chịu trách nhiệm giao giải pháp và tổ chức nhân lực theo SOW.

| Vị trí phía đối tác | Trách nhiệm chuyên môn | Sản phẩm/bằng chứng điển hình |
|---|---|---|
| **Partner Project Manager** | Điều phối tiến độ, nhân lực, chi phí dịch vụ, rủi ro, phụ thuộc và escalation. | Kế hoạch triển khai, resource plan, RAID log, báo cáo tuần, hồ sơ thay đổi. |
| **Solution Architect / Design Authority** | Kiến trúc end-to-end, nhất quán giữa phân hệ, tích hợp, dữ liệu, bảo mật và tùy chỉnh. | Tài liệu kiến trúc, quyết định thiết kế, log trade-off, phê duyệt chuyên môn theo phân quyền. |
| **Finance Functional Lead** | R2R, công nợ, thuế/báo cáo trong phạm vi, bút toán và kiểm soát tài chính. | Thiết kế quy trình và cấu hình tài chính, kịch bản SIT/UAT, hỗ trợ đối soát. |
| **Supply Chain / Procurement Functional Lead** | P2P, kho, bán hàng hoặc luồng chuỗi cung ứng được giao. | Thiết kế và cấu hình, kịch bản ngoại lệ, tài liệu sử dụng. |
| **Integration Lead** | Kiến trúc giao diện, mapping, xử lý lỗi, retry, logging và giám sát. | Interface catalogue, đặc tả API, bằng chứng SIT, runbook tích hợp. |
| **Data Migration Lead** | Công cụ chuyển đổi, mapping, cleansing support, dry-run, nạp dữ liệu và đối soát. | Migration plan, mapping book, logs, reconciliation pack. |
| **Security / Role Lead** | Thiết kế quyền, áp dụng SoD và hỗ trợ kiểm thử truy cập. | Role matrix, audit log, test evidence, hướng dẫn cấp quyền. |
| **SIT / Test Lead** | Điều phối test plan, traceability, chất lượng bằng chứng và defect management. | Test plan, execution report, defect dashboard, exit recommendation. |
| **Cutover Lead** | Điều phối runbook, diễn tập, mốc phụ thuộc, dừng/khôi phục và giao ca. | Cutover checklist, rehearsal report, command log và handover. |
| **Training / Change Lead** | Phối hợp đào tạo, tài liệu quy trình, hướng dẫn key users và truyền thông. | Tài liệu, lịch đào tạo, log tham gia, đánh giá mức sẵn sàng. |
| **Service Transition / Hypercare Lead** | Thiết lập kênh hỗ trợ, phân luồng lỗi, SLA và tiếp nhận vận hành. | Hypercare roster, knowledge base, issue log, operational acceptance pack. |

Không nhất thiết mỗi dòng là một người toàn thời gian. Một người có thể kiêm vai trò khi đủ năng lực và **không trùng đỉnh tải**; kế hoạch phải ghi rõ phần trăm phân bổ và người kiểm tra chéo. Với công việc trọng yếu có xung đột lợi ích, không để chính người tự thực hiện cũng là người duy nhất tự xác minh toàn bộ.

Đối tác có thể dùng nhân sự của hãng phần mềm, nhà thầu phụ và chuyên gia chuyên biệt, nhưng **mỗi đầu việc vẫn cần một đầu mối chịu trách nhiệm thuộc đối tác chính**. Trách nhiệm liên đới, quyền phê duyệt nhà thầu phụ và cách bảo đảm hợp đồng phải được xác định trong SOW/hợp đồng.

## 5. Kế hoạch huy động nguồn lực theo từng giai đoạn

### 5.1. Định nghĩa thời gian và mức tham gia

Nên lập kế hoạch theo tuần hoặc tháng và dùng một đơn vị nhất quán:

- **1,0 FTE**: tương đương một người làm toàn thời gian theo lịch dự án được định nghĩa.
- **0,5 FTE**: tương đương một nửa công suất trong giai đoạn đó, không mặc nhiên có mặt mọi ngày hay mọi cuộc họp.
- **Person-day (ngày công)**: lượng công việc tương đương một ngày làm việc theo quy ước hợp đồng.
- **Availability (khả dụng)**: khoảng thời gian thực tế có thể huy động sau khi trừ cam kết dự án khác, phép, đào tạo và ràng buộc lịch.

Công thức tham khảo:

\[
\text{Ngày công khả dụng} = \text{Số ngày làm việc của giai đoạn} \times \text{FTE được cam kết}
\]

Ví dụ: giai đoạn SIT có **6 tuần, mỗi tuần 5 ngày làm việc**, Integration Lead được cam kết **0,8 FTE** thì năng lực theo kế hoạch bằng **30 × 0,8 = 24 ngày công**. Nếu chuyên gia đó còn bị phân công **0,5 FTE** ở dự án khác cùng thời gian, tổng **1,3 FTE** là xung đột cam kết cần điều chỉnh; không thể giả định đủ 24 ngày công.

Ngày công là cơ sở hoạch định, **không chứng minh công việc đã hoàn tất**. Hợp đồng còn cần deliverable, kết quả kiểm thử và điều kiện nghiệm thu. Nghỉ lễ, hỗ trợ ban đêm, trực cutover và công việc nhiều múi giờ phải được thể hiện riêng khi ảnh hưởng đến nguồn lực.

### 5.2. Ma trận phân bổ minh họa

Giả sử một doanh nghiệp triển khai **3 pháp nhân**, các phân hệ tài chính và chuỗi cung ứng, **6 giao diện trọng yếu**, hai đợt chuyển đổi thử và go-live chung. Các tỷ lệ sau **chỉ là ví dụ để thiết kế SOW**, không phải chuẩn định biên cố định.

| Vai trò của đối tác | Thiết kế | Cấu hình/tích hợp | SIT/UAT | Cutover | Hypercare |
|---|---:|---:|---:|---:|---:|
| Partner PM | 1,0 | 1,0 | 1,0 | 1,0 | 0,5 |
| Solution Architect | 1,0 | 0,6 | 0,5 | 0,8 | 0,3 |
| Finance Functional Lead | 1,0 | 1,0 | 1,0 | 1,0 | 0,8 |
| Supply Chain Functional Lead | 1,0 | 1,0 | 1,0 | 1,0 | 0,8 |
| Integration Lead | 0,6 | 1,0 | 0,8 | 1,0 | 0,8 |
| Data Migration Lead | 0,7 | 0,8 | 1,0 | 1,0 | 0,5 |
| Security/Role Lead | 0,4 | 0,6 | 0,6 | 0,8 | 0,3 |
| Test Lead | 0,2 | 0,4 | 1,0 | 0,7 | 0,3 |
| Cutover Lead | 0,1 | 0,2 | 0,5 | 1,0 | 0,5 |
| Service Transition Lead | 0,1 | 0,2 | 0,5 | 1,0 | 1,0 |

Tỷ lệ trong bảng là **công suất bình quân theo giai đoạn**, chưa thể hiện số người của mỗi vai trò, tên nhân sự, lịch nghỉ hoặc các tuần đỉnh tải. Khi đưa vào hợp đồng, cần thêm các cột: **Resource ID/người**, nhân sự dự phòng, thời điểm bắt đầu/kết thúc, địa điểm, mức huy động theo tuần, deliverable phụ trách, điều kiện tăng cường và phụ thuộc vào nguồn lực khách hàng.

Một số ngày trong SIT, các lỗi tích hợp có thể làm Integration Lead cần 100% dù trung bình giai đoạn chỉ là 80%. Vì vậy phải đánh dấu **tuần cao điểm** và chế độ trực/phản hồi; không lấy bình quân 0,8 FTE để mặc nhiên chứng minh luôn có người xử lý mọi sự cố.

### 5.3. Kiểm tra kế hoạch trước khi cam kết

Với từng key person, đối chiếu **lịch công việc của chính họ** với lịch milestone: có mặt tại workshop thiết kế, sign-off, lần chạy migration, tuần SIT/UAT, rehearsal, cutover và tuần hypercare đầu hay không. Nếu một người được đề xuất cho hai dự án, yêu cầu đối tác chứng minh khả năng đáp ứng bằng lịch huy động thực tế và người thay thế.

Kế hoạch cũng phải tính **người phía doanh nghiệp**: business owners, key users, Data Owner, IT, chủ kiểm soát, bộ phận vận hành. Đối tác không thể bù phần lớn thời gian thiếu của khách hàng bằng cách tự ký thiết kế, UAT hay đối soát dữ liệu thay họ.

## 6. Yêu cầu hồ sơ và cam kết cho nhân sự chủ chốt

Một danh sách key personnel đưa vào SOW nên có các trường sau:

| Trường | Ví dụ / mục đích |
|---|---|
| **Resource ID và chức danh** | `KP-INT-01` – Integration Lead. |
| **Tên hoặc phương thức chốt người** | Người cụ thể được hai bên xác nhận; nếu chưa thể nêu tên, đặt mốc chốt trước khi huy động. |
| **Năng lực bắt buộc** | Kinh nghiệm dự án ERP, nghiệp vụ liên quan, giải pháp/API, quản lý lỗi và kỹ năng giao tiếp. |
| **Kinh nghiệm có thể kiểm chứng** | Vai trò thực tế ở dự án tương tự, chứng chỉ khi thích hợp, phỏng vấn chuyên môn/demo. |
| **Công suất và lịch** | 0,8 FTE trong SIT; thời gian onsite/remote; mốc phải tham dự. |
| **Nhiệm vụ và deliverable** | Danh sách 6 interface, tài liệu mapping, log lỗi, SIT evidence, runbook. |
| **Nhân sự dự phòng** | Resource ID, phạm vi công việc tiếp nhận được, thời gian kích hoạt. |
| **Điều kiện thay thế** | Ngưỡng thông báo, hồ sơ thay thế tương đương, phê duyệt của khách hàng, chuyển giao. |
| **Trách nhiệm/phê duyệt** | Ai xác nhận nhân sự, ai đánh giá chuyên môn, ai quyết định chấp thuận thay thế. |

Không nên dùng riêng số năm kinh nghiệm làm tiêu chí tương đương. Cần xét mức hiểu sản phẩm ERP cụ thể, luồng nghiệp vụ, thiết kế liên pháp nhân, khả năng xử lý lỗi tích hợp và mức độ quen hệ thống hiện tại. Với vị trí dẫn dắt, có thể thực hiện **phỏng vấn tình huống, review một mẫu thiết kế hoặc chạy thử tình huống kỹ thuật** trước khi phê duyệt.

Khách hàng có thể yêu cầu **chỉ định nhân sự trước khi ký hợp đồng** hoặc **xác nhận trước khi huy động** tùy quy mô và chính sách mua sắm. Những cam kết về tên và mức huy động phải thống nhất giữa đề xuất, phụ lục SOW, lịch dự án và báo cáo vận hành; không để một CV dùng cho tiếp thị nhưng người thực hiện thực tế khác.

## 7. Cơ chế thay thế nhân sự có kiểm soát

### 7.1. Khi nào kích hoạt?

Các trường hợp cần cơ chế thay thế hoặc bổ sung năng lực gồm:

- Nhân sự chủ chốt thôi tham gia, nghỉ dài ngày hoặc không còn khả dụng đúng tỷ lệ cam kết.
- Năng lực/chất lượng không đạt tiêu chí công việc dù đã được hướng dẫn và có kế hoạch cải thiện phù hợp.
- Nhân sự được điều chuyển sang dự án khác hoặc có xung đột nguồn lực.
- Yêu cầu bảo mật, quyền truy cập, xung đột lợi ích hoặc chính sách của tổ chức khiến người đó không thể tiếp tục nhiệm vụ.
- Phạm vi, độ phức tạp hoặc tiến độ thay đổi hợp lệ và cần thêm chuyên gia hoặc cơ cấu đội mới.

**Thay thế vì thiếu năng lực/cam kết của đối tác** cần phân biệt với **tăng nguồn lực do thay đổi phạm vi được phê duyệt**. Quy định rõ trường hợp nào đối tác tự chịu chi phí chuyển giao, trường hợp nào cần CR/SOW amendment; tránh nhập nhằng thành phí phát sinh.

Thông báo lý do nên tập trung vào **ảnh hưởng tới công việc, lịch và biện pháp duy trì dịch vụ**, không yêu cầu công bố thông tin cá nhân nhạy cảm của người nghỉ việc.

### 7.2. Quy trình quyết định thay thế

~~~mermaid
flowchart TD
    A["Phát sinh rủi ro thiếu nhân sự"] --> B["Đối tác thông báo, nêu ảnh hưởng và kế hoạch duy trì"]
    B --> C["PM hai bên phân loại: tạm thời / thay thế chính thức / tăng phạm vi"]
    C --> D["Đối tác đề xuất người thay và hồ sơ năng lực"]
    D --> E["Đánh giá năng lực, công suất, bảo mật và rủi ro milestone"]
    E --> F{"Khách hàng chấp thuận bằng văn bản?"}
    F -->|Không| G["Đề xuất lại hoặc leo thang; áp dụng dự phòng hợp lệ"]
    G --> D
    F -->|Có| H["Handover có kiểm chứng và kế hoạch chồng lấn"]
    H --> I{"Đạt tiêu chí tiếp quản?"}
    I -->|Chưa| J["Khắc phục, tăng hỗ trợ hoặc giữ cổng"]
    J --> H
    I -->|Đạt| K["Cập nhật resource plan, quyền truy cập và log quyết định"]
    K --> L["Theo dõi kết quả trong giai đoạn ổn định"]
~~~

**Các bước tối thiểu:**

1. **Thông báo và khoanh vùng:** đối tác ghi rõ vị trí, thời điểm ảnh hưởng, công việc/milestone bị đe dọa, đề xuất người trực tạm thời và quyền cần giới hạn.
2. **Đề xuất ứng viên:** trình năng lực, kinh nghiệm tương tự, lịch khả dụng, ràng buộc dự án khác, người dự phòng và tài liệu xác minh.
3. **Đánh giá tương đương:** đại diện chuyên môn khách hàng phỏng vấn/demo, kiểm tra cả kỹ năng và năng lực tiếp quản đúng giai đoạn.
4. **Phê duyệt:** người được SOW ủy quyền chấp thuận hoặc từ chối có lý do; PMO lưu quyết định. Đối tác không tự đổi key person khi chưa hoàn thành điều kiện hợp đồng.
5. **Chuyển giao:** chồng lấn công việc nếu có thể, bàn giao hiện trạng kỹ thuật, backlog, rủi ro, lịch và đầu mối; xác nhận quyền truy cập.
6. **Xác nhận tiếp quản:** thực hiện một hoặc nhiều đầu việc thực tế, kiểm tra chất lượng, cập nhật kế hoạch và theo dõi lỗi tái phát.

**Thời gian thông báo, đề xuất và chồng lấn phải được ghi cụ thể trong SOW**; không có một số ngày áp dụng chung cho mọi dự án hay tình huống nhân sự. Cần có cơ chế khẩn cấp khi tình huống đột ngột khiến không thể bàn giao trực tiếp.

### 7.3. Ngưỡng thời gian và điều kiện minh họa

Bảng dưới đây là **đề xuất để thảo luận hợp đồng**, không phải quy định pháp luật hoặc SLA mặc định:

| Tình huống | Phản ứng hợp đồng minh họa | Điều kiện bảo vệ dự án |
|---|---|---|
| **Thay người có kế hoạch** | Đối tác báo trước tối thiểu **15 ngày làm việc**, đề xuất ứng viên và lịch tiếp quản trước khi người cũ rời. | Có phê duyệt bằng văn bản và ít nhất **5 ngày làm việc chồng lấn** cho vị trí trọng yếu, trừ khi hai bên chấp thuận phương án tương đương. |
| **Vắng đột xuất / mất khả dụng** | Thông báo trong **1 ngày làm việc** kể từ khi xác nhận rủi ro, lập phương án duy trì hoạt động; đề xuất ứng viên trong **3 ngày làm việc**. | Người dự phòng đã được xác định tiếp nhận đầu việc ưu tiên; không tự cấp quyền production ngoài quy trình. |
| **Ứng viên bị từ chối hợp lệ** | Đối tác đề xuất ứng viên khác theo thời hạn bổ sung được hai bên ghi nhận. | Công việc không có người đủ năng lực phải đưa vào RAID log và xem xét lại lịch/cổng chất lượng. |
| **Thay gần cutover** | Ngoài thủ tục nhân sự, phải có đánh giá rủi ro cutover và xác nhận riêng của Cutover Lead/IT/Business Owner liên quan. | Chỉ tiếp tục khi người mới chứng minh hiểu runbook, hệ thống, các điểm dừng và có hỗ trợ dự phòng. |

Thời hạn phải tính theo **lịch làm việc được hai bên thống nhất**, kể cả ngày nghỉ và múi giờ. Nếu người cũ rời trước khi đủ thời gian chồng lấn, đối tác phải có **phương án chuyển giao qua backup, tài liệu, thực hành có giám sát và người chịu trách nhiệm rủi ro**; không giả định sẽ có chồng lấn khi điều kiện thực tế không cho phép.

## 8. Thế nào là “người thay thế tương đương”?

### 8.1. Ma trận đánh giá ứng viên

| Tiêu chí | Câu hỏi cần xác minh | Bằng chứng phù hợp |
|---|---|---|
| **Năng lực sản phẩm** | Có làm trên phiên bản/kiến trúc ERP và các tính năng liên quan không? | Dự án tương tự, phỏng vấn kỹ thuật, bài review thiết kế. |
| **Hiểu quy trình trọng yếu** | Nắm P2P/O2C/R2R, ngoại lệ và tác động liên phòng ban tới mức nào? | Xử lý tình huống end-to-end, nhận diện rủi ro. |
| **Năng lực theo vai trò** | Có tự dẫn dắt thiết kế, migration, integration, UAT hoặc cutover không? | Deliverable mẫu, mô tả trách nhiệm trước đây, bài kiểm tra thực tế. |
| **Bối cảnh dự án hiện tại** | Biết baseline, quyết định thiết kế, các giao diện, issue mở và điểm chặn ra sao? | Phiên bàn giao và nhiệm vụ thử có giám sát. |
| **Khả dụng thực tế** | Có đủ FTE và có mặt tại các milestone phải tham dự? | Resource allocation được trưởng đơn vị cam kết, lịch huy động. |
| **Bảo mật và cộng tác** | Đã hoàn thành yêu cầu onboarding, NDA, quyền truy cập, ngôn ngữ và kênh phối hợp chưa? | Checklist onboarding, phê duyệt truy cập theo vai trò. |

Nếu dùng bảng điểm 1–5 để so sánh ứng viên, phải xác định tiêu chí **bắt buộc** (ví dụ hiểu cách phục hồi giao diện thanh toán trọng yếu) và mức tối thiểu trước khi chấm. Tổng điểm cao **không bù được** việc thiếu một năng lực chặn ở cutover.

Một ứng viên có nhiều năm kinh nghiệm nhưng mới làm cấu hình phân hệ, chưa từng chạy migration hoặc xử lý lỗi tích hợp, không tự động phù hợp để thay Data/Integration Lead trong tuần kiểm thử cuối. Khi thiếu một kỹ năng nhất định, có thể đề xuất **cặp chuyên gia cùng đảm nhiệm**, nhưng phải ghi rõ ai là người chịu trách nhiệm cuối và ai chịu chi phí tăng cường.

### 8.2. Thủ tục tiếp quản phải có bài kiểm chứng

Ví dụ người mới thay Integration Lead có thể cần:

- Giải thích chính xác luồng và nguồn dữ liệu của **6 giao diện trọng yếu**, chỉ ra phụ thuộc, cảnh báo và thứ tự khôi phục.
- Truy vết một giao dịch lỗi từ ERP sang hệ thống đích và giải thích cách thử lại không tạo chứng từ trùng.
- Chỉ ra danh sách lỗi Sev-1/Sev-2 đang mở, người chịu trách nhiệm, kịch bản SIT hồi quy và tiêu chí đóng.
- Thực hiện hoặc đồng điều hành một lần kiểm thử/diễn tập với đại diện kỹ thuật khách hàng chứng kiến.

Đầu ra là **biên bản tiếp quản** nêu nội dung bàn giao, việc đã thực hành, tồn tại, người xác nhận và ngày có hiệu lực. Chữ ký đồng ý thay người không có nghĩa tự động chấp nhận các deliverable trước đó hoặc bỏ qua lỗi chưa xử lý.

## 9. Bảo đảm liên tục công việc khi nhân sự chưa thể thay ngay

Giải pháp dự phòng cần được thiết kế **trước khi có sự cố**, đặc biệt cho những vị trí chỉ có một người hiểu logic sản phẩm hoặc dữ liệu.

### 9.1. Cơ chế dự phòng chủ động

| Cơ chế | Cách thực hiện | Giá trị |
|---|---|---|
| **Deputy được chỉ định** | Mỗi vai trò rủi ro cao có người thứ hai biết phạm vi và tài liệu chính; lịch cập nhật kiến thức. | Không phụ thuộc hoàn toàn một người. |
| **Review chéo định kỳ** | Kiến trúc, mapping, interface design, quyền và runbook được một người đủ năng lực khác review. | Phát hiện sai sót và chia sẻ hiểu biết. |
| **Tài liệu trong kho chung được kiểm soát** | Lưu phiên bản thiết kế, thay đổi, lỗi, test evidence, trạng thái giao diện và lịch công việc. | Người mới tiếp nhận nhanh, có dấu vết để kiểm toán. |
| **Pairing ở điểm nhạy cảm** | Cùng làm migration rehearsal, SIT luồng trọng yếu hoặc diễn tập cutover. | Backup có trải nghiệm thực tế thay vì chỉ đọc tài liệu. |
| **Danh sách hỗ trợ khẩn cấp** | Chỉ rõ người trực, quyền điều phối, kênh báo động và thời gian phản hồi. | Không mất thời gian tìm đúng chuyên gia khi lỗi xảy ra. |
| **Quản lý truy cập** | Quyền cấp theo vai trò và thời hạn, thu hồi khi rời dự án, chuyển quyền đúng quy trình. | Tránh gián đoạn lẫn rò rỉ thông tin. |

Các tệp cấu hình, tài liệu, mã nguồn và hướng dẫn vận hành phải nằm trong kho do các bên **được quyền truy cập theo thỏa thuận**, có phiên bản, lịch sử thay đổi và khả năng sao lưu. Không phụ thuộc vào máy cá nhân hoặc tài khoản riêng của một chuyên gia. Với secrets/API keys, dùng kho bí mật và quy trình cấp quyền, **không đưa mật khẩu vào biên bản bàn giao**.

### 9.2. Checklist bàn giao tối thiểu cho key person

1. **Danh mục công việc:** phạm vi đã nhận, phần hoàn thành/chưa hoàn thành, tài liệu và deliverable đang chờ ký.
2. **Baseline và quyết định:** phiên bản cấu hình, thiết kế, CR được duyệt, quyết định ngoại lệ và thay đổi đang xem xét.
3. **Tình trạng lỗi/rủi ro:** issue, severity, nguyên nhân, workaround, owner, ngày cần xử lý, điều kiện chặn.
4. **Tích hợp/dữ liệu:** giao diện, trường mapping, lịch batch, đối soát, log và quy trình xử lý thất bại.
5. **Môi trường và công cụ:** hệ thống liên quan, quy trình truy cập, repository, dashboard/monitoring, cách xây dựng/phát hành theo quyền cho phép.
6. **Lịch và đầu mối:** cuộc họp bắt buộc, điểm phụ thuộc, liên hệ khách hàng/đối tác phụ, ngày kiểm tra tiếp theo.
7. **Bàn giao thực hành:** walkthrough, chạy thử, hỏi đáp, người chứng kiến, kết quả đạt/chưa đạt.
8. **Thu hồi và cấp lại quyền:** xác minh người rời dự án bị thu hồi quyền không cần thiết; người mới được cấp đúng mức theo phê duyệt.

## 10. Quyền phê duyệt, leo thang và phối hợp giữa hai bên

Một ma trận trách nhiệm nên chỉ ra **ai có quyền đề xuất, thẩm định, chấp thuận và quản lý hậu quả** của thay đổi nhân sự. Ví dụ:

| Hoạt động | Partner PM | Resource Manager đối tác | Customer PM/PMO | Chuyên môn khách hàng | Sponsor/Steering Committee |
|---|---|---|---|---|---|
| Lập và cập nhật resource plan | **R** | **R** | C | C | I |
| Cam kết người và mức FTE | C | **A/R** | C | I | I |
| Đề nghị thay key person | **R** | **A** phía đối tác | C | C | I |
| Đánh giá ứng viên tương đương | C | C | **R** điều phối | **R** đánh giá | I |
| Chấp thuận thay key person | I | I | **A** nếu được SOW ủy quyền | C/bắt buộc xác nhận | A khi vượt cấp ủy quyền |
| Bàn giao và đánh giá tiếp quản | **A/R** phía đối tác | C | **R** xác nhận hồ sơ | **R** kiểm chứng | I |
| Giải quyết thiếu người ảnh hưởng milestone/go-live | **R** phương án khắc phục | C | **R** tổng hợp tác động | C | **A** cho quyết định vượt thẩm quyền PM |

**R** là thực hiện, **A** là người chịu trách nhiệm cuối cùng, **C** được tham vấn, **I** được thông báo. Bảng biểu diễn cả hai tổ chức nên có các chữ A cho **những quyết định khác nhau**; trong bản SOW áp dụng thật, mỗi quyết định phê duyệt phải xác định **một đầu mối A phía tổ chức có quyền quyết định**, không để “Customer PM hoặc Sponsor tùy ý”.

**Đường leo thang tham khảo:** Partner PM và Customer PM xử lý tác động trong thẩm quyền đã ủy quyền; vấn đề vượt năng lực nguồn lực/điều khoản thương mại chuyển Resource Director và Procurement/Legal; ảnh hưởng critical path, ngân sách hoặc go-live trình Sponsor/Ban chỉ đạo theo quy chế. Việc họp leo thang **không mặc nhiên sửa được baseline hay mở quyền cho nhân sự mới**.

## 11. Ràng buộc trong SOW và hợp đồng

### 11.1. Nhóm điều khoản nên có

| Chủ đề | Nội dung cần thống nhất | Cách kiểm chứng |
|---|---|---|
| **Nhân sự được chỉ định** | Danh sách key personnel, vai trò, bằng chứng năng lực và người phê duyệt ban đầu. | Phụ lục nhân sự ký cùng SOW hoặc được chấp thuận trước khi huy động. |
| **Cam kết phân bổ** | FTE theo giai đoạn/tuần, onsite/remote, tuần cao điểm, lịch vắng mặt có kế hoạch. | Resource plan phiên bản kiểm soát, báo cáo tuần/tháng và đối chiếu milestone. |
| **Quyền thay thế** | Trường hợp được thay, thời hạn thông báo, tiêu chuẩn tương đương và quyền chấp thuận/từ chối có lý do. | Phiếu thay thế, hồ sơ ứng viên, phê duyệt bằng văn bản. |
| **Chuyển giao và liên tục** | Backup, overlap, tài liệu, thực hành, điều kiện chấp nhận và hỗ trợ tạm thời. | Handover checklist, demonstration và biên bản tiếp quản. |
| **Trách nhiệm chi phí** | Ai chịu chi phí tuyển người thay, chồng lấn, đào tạo, khắc phục lỗi; khi nào cần CR vì phạm vi tăng. | Bảng chi phí, đối chiếu nguyên nhân phát sinh, CR được duyệt khi cần. |
| **Nhà thầu phụ** | Điều kiện dùng, thông báo, quyền phê duyệt, bảo mật, trách nhiệm đầu mối và nghĩa vụ bàn giao. | Danh sách bên phụ, NDA/phê duyệt, RACI và lịch. |
| **Hiệu suất và xử lý vi phạm** | Chỉ số nguồn lực, quy trình khắc phục, xử lý chậm trễ, quyền sử dụng biện pháp hợp đồng. | Báo cáo định kỳ và các biên bản vi phạm/khắc phục. |
| **Kết thúc và chuyển giao** | Nghĩa vụ bàn giao tài liệu, cấu hình, hướng dẫn, hỗ trợ người thay hoặc đội vận hành. | Operational handover, tài liệu cuối, danh sách tồn đọng được ký. |

**Ví dụ cách diễn đạt điều khoản để thương thảo** (nội dung minh họa, cần Procurement/Legal và các bên rà soát):

> “Đối tác duy trì nhân sự chủ chốt và mức phân bổ tại Phụ lục Nhân sự. Mọi thay đổi nhân sự chủ chốt phải được thông báo và được đại diện khách hàng có thẩm quyền chấp thuận bằng văn bản trước khi có hiệu lực, trừ phương án dự phòng khẩn cấp đã được phê duyệt. Nhân sự thay phải đáp ứng tiêu chí năng lực và khả dụng của vai trò. Đối tác có trách nhiệm chuyển giao kiến thức, bảo đảm liên tục dịch vụ và lập kế hoạch khắc phục ảnh hưởng tiến độ hoặc chất lượng phát sinh do việc thay người thuộc trách nhiệm của mình.”

Điều khoản thực tế cần bổ sung **thời hạn, thủ tục, ngoại lệ hợp lý, hậu quả khi không đạt và thứ tự ưu tiên tài liệu**; không nên sao chép nguyên một câu mẫu rồi cho rằng hợp đồng đã đủ.

### 11.2. Các điểm dễ gây tranh chấp

**“Tương đương” không được định nghĩa:** một người chỉ có chứng chỉ nhưng chưa dẫn dắt dự án có thể bị giới thiệu như người thay thế đủ năng lực. Cần tiêu chí theo vai trò và bài kiểm chứng khi phù hợp.

**Không có số giờ/tuần:** nhà cung cấp ghi “có chuyên gia cao cấp hỗ trợ” nhưng không cam kết ngày công hay phản hồi tại cổng quan trọng. Cần quy định mức phân bổ và chế độ huy động rõ.

**“Được coi là đồng ý nếu không trả lời” không được xử lý kỹ:** có thể làm mất kiểm soát khi thay người quan trọng sát go-live. Cần đặt quy tắc phản hồi, leo thang và bằng chứng phê duyệt phù hợp quy chế hợp đồng, tránh suy diễn chấp thuận im lặng.

**Chỉ phạt chậm tiến độ mà không yêu cầu khắc phục:** không giải quyết được thiếu người ở thời điểm cần nhất. Cần đòi phương án duy trì, nhân sự bổ sung và bằng chứng năng lực trước khi xem xét chế tài.

**Phụ thuộc nhà thầu phụ vô hình:** người làm interface thuộc bên thứ ba không nằm trong kế hoạch, gây tranh cãi ai hỗ trợ khi lỗi. Cần rõ trách nhiệm quản lý, SLA, phân quyền và thời hạn hợp đồng phụ.

**Lẫn lộn thay người với change request:** thay do đối tác điều phối nội bộ không tự động là CR tính thêm chi phí; CR được dùng khi **phạm vi công việc hợp lệ thay đổi** theo cơ chế phê duyệt.

## 12. Theo dõi nguồn lực bằng chỉ số và cổng kiểm soát

### 12.1. Chỉ số theo dõi định kỳ

| Chỉ số | Cách tính / cách đọc | Điểm cần tránh |
|---|---|---|
| **Mức huy động thực tế so với cam kết** | Ngày công có bằng chứng / ngày công cam kết của vai trò trong kỳ. | Chỉ số cao không đồng nghĩa giao đúng kết quả; phải xem deliverable. |
| **Độ phủ vai trò chủ chốt** | Số vai trò trọng yếu đã có người được chấp thuận và đủ khả dụng / tổng số vai trò trọng yếu cần tại kỳ. | Một tên người trên giấy không đủ nếu đang được phân bổ cho hai dự án. |
| **Tỷ lệ hoàn thành bàn giao** | Các mục handover bắt buộc đạt / tổng mục phải bàn giao. | Một mục kiểm soát bắt buộc chưa đạt có thể vẫn chặn tiếp quản dù tỷ lệ cao. |
| **Tồn đọng gây nghẽn do thiếu người** | Số issue, số ngày chậm hoặc nhiệm vụ critical path bị ảnh hưởng vì nguồn lực. | Cần phân biệt lỗi do nhân sự với lỗi do thay đổi phạm vi/khách hàng. |
| **Mức sẵn sàng tại cổng** | Các điều kiện nhân sự, trực, backup, quyền và runbook đã được xác nhận cho SIT/UAT/cutover. | Không tự cho GO chỉ nhờ đạt số giờ làm. |

Ví dụ ngưỡng cảnh báo nội bộ có thể là **chênh lệch phân bổ trên 10% trong một kỳ** hoặc **thiếu key person tại milestone bắt buộc**; ngưỡng này chỉ có ý nghĩa khi được thống nhất về phương pháp đo và cách xử lý. Một thiếu hụt nhỏ ở đúng ngày rehearsal vẫn có thể nguy hiểm hơn thiếu hụt nhiều giờ trong giai đoạn ít hoạt động.

### 12.2. Những điểm phải kiểm tra trước các cổng quan trọng

- **Design sign-off:** Solution Architect và Functional Leads có đủ thời gian giải quyết gap, xung đột quy trình và chịu trách nhiệm tài liệu phiên bản được ký.
- **SIT:** Integration/Data/Test Leads sẵn sàng xử lý lỗi E2E; có chuyên gia nguồn/đích và môi trường phù hợp.
- **UAT:** có tư vấn chức năng hỗ trợ người dùng, cơ chế phân loại lỗi, năng lực sửa/retest trong lịch đã chốt; khách hàng có business owners và key users.
- **Migration rehearsal:** Data Migration Lead có mặt, báo cáo đối soát và người sở hữu dữ liệu phía khách hàng được bố trí để quyết định về chênh lệch.
- **Cutover/go-live:** Cutover Lead có mặt; có lịch trực kỹ thuật/nghiệp vụ, backup, escalation, quyết định dừng/rollback và bằng chứng diễn tập.
- **Hypercare/handover:** người vận hành được đào tạo, danh sách trực, tài liệu và chủ sở hữu sự cố đã xác nhận; không rút toàn bộ chuyên gia ngay sau go-live.

## 13. Tình huống thực tế giả định: Integration Lead rời dự án trước go-live

### 13.1. Dữ kiện bài toán

Doanh nghiệp **Minh Long** triển khai ERP cho **3 pháp nhân**, phân hệ tài chính, mua hàng và kho, có **6 giao diện tích hợp** với các hệ thống hiện hữu. Kế hoạch giả định:

- Go-live dự kiến **30/09/2027**; hypercare **4 tuần**.
- SIT dự kiến **6 tuần × 5 ngày làm việc = 30 ngày làm việc**.
- Integration Lead `KP-INT-01` cam kết **0,8 FTE** trong SIT, tương đương **24 ngày công**.
- Ngày **09/09/2027**, đối tác thông báo người này phải rời vai trò từ **15/09/2027** vì điều chuyển nội bộ; còn lỗi giao diện `IF-03` chưa xử lý xong.
- Đối tác đề xuất người `KP-INT-02` có kinh nghiệm API chung nhưng chưa từng triển khai luồng ERP–WMS của Minh Long; cam kết **1,0 FTE** từ 15/09/2027.
- SOW minh họa yêu cầu thay key person được phê duyệt bằng văn bản, bàn giao có thực hành và đánh giá rủi ro riêng nếu ảnh hưởng cutover.

**Vấn đề:** người mới có công suất lớn hơn nhưng thiếu hiểu biết bối cảnh và chưa chứng minh đủ năng lực điều hành lỗi tích hợp trọng yếu. Chỉ nhìn số FTE hoặc CV là chưa đủ để quyết định.

### 13.2. Cách phân tích và xử lý

**Bước 1 – Định lượng khoảng trống.** Nếu người cũ vắng **10 ngày làm việc** trong phần lịch được cam kết, phần công suất tương đương bị mất là **10 × 0,8 = 8 ngày công** so với kế hoạch. Đây là *ước tính năng lực*, không phải phép cộng tự động vào phí hoặc khẳng định toàn bộ 8 ngày đều nằm trên critical path. Phải rà từng công việc thực tế, lịch người cũ đã làm và phần có thể chuyển.

**Bước 2 – Bảo vệ mốc trọng yếu.** Partner PM và Customer PM lập danh sách công việc chịu ảnh hưởng: sửa lỗi `IF-03`, SIT hồi quy, kiểm thử retry/trùng chứng từ, runbook tích hợp, diễn tập cutover và phân công trực. Xác định việc nào có thể chậm, việc nào là **điều kiện chặn** quyết định go-live.

**Bước 3 – Đánh giá người thay.** Yêu cầu `KP-INT-02` trình bày luồng dữ liệu sáu giao diện, phân tích lỗi `IF-03`, mô tả quy tắc xử lý phát lại và thực hiện thử trong môi trường được phép. Nếu chưa đạt, đối tác cần cung cấp chuyên gia ERP–WMS bổ trợ hoặc đề xuất ứng viên khác.

**Bước 4 – Duy trì và chuyển giao.** Trong những ngày người cũ còn sẵn sàng, ưu tiên workshop chuyển giao rủi ro/thiết kế, danh sách issue, quyền truy cập theo quy định và một phiên test có chứng kiến. Nếu thời gian chồng lấn không đủ, ghi thiếu hụt rõ cùng người dự phòng; không ký “đã bàn giao hoàn tất” chỉ vì tài liệu đã được gửi.

**Bước 5 – Quyết định theo đúng cấp.** Đại diện chuyên môn kiểm chứng ứng viên; Customer PM hoặc cấp được SOW ủy quyền ký thay đổi nhân sự. Cutover Lead và các chủ kỹ thuật/nghiệp vụ đánh giá điều kiện go-live. Việc phê duyệt `KP-INT-02` **không tự động cho phép GO** nếu `IF-03` còn là lỗi chặn.

**Bước 6 – Xử lý chi phí và trách nhiệm.** Nếu lý do là điều chuyển nhân lực chủ động của đối tác trong phạm vi cam kết, đối tác cần đề xuất phương án khắc phục ảnh hưởng theo SOW; chi phí chồng lấn và chuyên gia bổ sung xử lý theo cơ chế đã ký. Nếu doanh nghiệp phát sinh yêu cầu tích hợp mới, phần mới phải được đánh giá bằng CR riêng.

### 13.3. Mẫu phiếu thay thế minh họa

| Trường | Nội dung |
|---|---|
| Mã phiếu | `RESOURCE-CHG-014` |
| Vai trò | Integration Lead – `KP-INT-01` |
| Lý do | Điều chuyển nội bộ của đối tác; hết khả dụng từ 15/09/2027 |
| Ứng viên | `KP-INT-02`; 1,0 FTE; cần kiểm chứng luồng ERP–WMS |
| Tác động | `IF-03`, SIT hồi quy, runbook, rehearsal, quyết định go-live |
| Phương án duy trì | Chuyên gia ERP–WMS dự phòng; bàn giao 6 giao diện và log lỗi, có test chứng kiến |
| Bằng chứng chấp thuận | Hồ sơ năng lực, lịch huy động, kiểm tra kỹ thuật, handover và quyết định đúng cấp |
| Điều kiện đóng | `IF-03` được xử lý theo severity; người thay điều hành thành công ca test; cập nhật tất cả hồ sơ |
| Trạng thái | **Chờ đánh giá** cho tới khi đủ các điều kiện; chưa được coi là phê duyệt |

Nếu thử nghiệm không đạt hoặc còn lỗi chặn, PMO đưa vấn đề lên đúng cấp quản trị để quyết định kế hoạch khắc phục, hỗ trợ tăng cường, lùi rehearsal hay **no-go**. Không được đổi mức độ nghiêm trọng của lỗi để hợp thức hóa quyết định nhân sự.

## 14. Bài thực hành: lập kế hoạch và cơ chế thay cho một vị trí dữ liệu

### Đề bài

Một đối tác phụ trách chuyển đổi dữ liệu ERP cho hai pháp nhân. Họ cam kết Data Migration Lead **0,6 FTE trong 5 tuần**, mỗi tuần **5 ngày làm việc**. Phạm vi có **hai đợt chạy thử** và đối soát số dư đầu kỳ, công nợ phải thu/phải trả cùng chứng từ đang mở. Vào tuần thứ hai, đối tác muốn thay chuyên gia đang đảm nhiệm bằng một ứng viên giỏi ETL nhưng chưa từng phụ trách đối soát dữ liệu tài chính. Đối tác chưa gửi danh sách mapping đang mở và khẳng định người mới “rảnh 100% nên đủ tương đương”.

Hãy thực hiện:

1. Tính **ngày công cam kết** của vị trí theo giả định trên.
2. Liệt kê tối thiểu **năm bằng chứng** cần có trước khi đồng ý thay.
3. Thiết kế **hai tình huống kiểm tra năng lực** của người mới và người nào phía khách hàng cần xác nhận kết quả.
4. Nêu phương án backup nếu chuyên gia cũ phải rời ngay và các điều kiện có thể chặn migration rehearsal/go-live.
5. Viết một đoạn yêu cầu đưa vào SOW về phê duyệt thay người và chuyển giao có kiểm chứng.

### Gợi ý tự đối chiếu

**Ngày công theo kế hoạch:** `0,6 × (5 × 5) = 15 ngày công`; khả dụng 100% của người mới không tự chứng minh kỹ năng và không thể thay thế việc đối soát đang thiếu. Hồ sơ tối thiểu phải có mapping book và các quyết định chuyển đổi, danh sách nguồn–đích, kết quả/issue của lần rehearsal gần nhất, trạng thái chênh lệch, kế hoạch các đợt chuyển tiếp, lịch và người có trách nhiệm ký.

Hai bài kiểm chứng có thể là: **(a)** đối soát số dư phải thu theo pháp nhân, giải thích chênh lệch và chỉ ra cách sửa dữ liệu; **(b)** xử lý chứng từ mở bị trùng/thiếu sau nạp lại mà không nhân đôi công nợ. Finance/Data Owner phía khách hàng xác nhận đúng nghiệp vụ và số dư; đội kỹ thuật xác minh thao tác, báo cáo và khả năng chạy lại. Biên bản thay người phải nêu người phê duyệt và **điều kiện chưa đạt**; nếu dữ liệu tài chính chưa đối soát hoặc thiếu người thực hiện mốc quan trọng, cần giữ cổng theo tiêu chí đã được duyệt.

## 15. Checklist kiểm tra phụ lục nhân sự trước khi ký SOW

- [ ] Các vai trò chủ chốt được chọn theo **độ rủi ro của quy trình, tích hợp, dữ liệu và mốc triển khai**, không chỉ theo chức danh quản lý.
- [ ] Có danh sách vai trò, mô tả công việc, năng lực cần kiểm chứng, người hoặc thời hạn chốt người, deliverable và mức FTE theo giai đoạn.
- [ ] Lịch nguồn lực khớp design, build, SIT, UAT, migration rehearsal, cutover, hypercare; ghi rõ ngày bắt buộc và đỉnh tải.
- [ ] Có kiểm tra xung đột phân bổ nhiều dự án, nghỉ phép/ngày nghỉ và nhu cầu onsite/ngoài giờ.
- [ ] Có nhân sự dự phòng cho vai trò rủi ro cao; tài liệu và quyền truy cập được quản lý trong kho dùng chung.
- [ ] Quy trình thay người có điều kiện kích hoạt, thông báo, hồ sơ ứng viên, tiêu chuẩn tương đương, phỏng vấn/demo và người chấp thuận bằng văn bản.
- [ ] Có checklist bàn giao, phiên thực hành tiếp quản, tiêu chí hoàn thành và cơ chế theo dõi hậu thay thế.
- [ ] Có phương án khẩn cấp nếu không thể chồng lấn; không bỏ qua điều kiện kiểm soát, bảo mật hay cổng go-live.
- [ ] Phân định trách nhiệm và chi phí khi thay người do đối tác với khi mở rộng phạm vi theo CR.
- [ ] Cơ chế quản lý nhà thầu phụ, hiệu suất nguồn lực, leo thang và biện pháp khắc phục được ghi trong SOW/hợp đồng.
- [ ] Cam kết nhân sự phù hợp với kế hoạch giá, lịch, RACI, điều kiện nghiệm thu và bàn giao vận hành.

**Kết luận:** kế hoạch nhân sự chủ chốt là cam kết về **năng lực thực thi và tính liên tục** của đối tác trong toàn bộ dự án ERP. Một kế hoạch tốt cho biết không chỉ *ai được phân công*, mà còn *người đó làm gì, khi nào phải có mặt, chứng minh năng lực ra sao và dự án được bảo vệ như thế nào khi cần thay người*. Những cam kết này cần đủ cụ thể để kiểm chứng, quản trị rủi ro, bảo vệ cổng nghiệm thu/go-live và được ràng buộc trong SOW.
