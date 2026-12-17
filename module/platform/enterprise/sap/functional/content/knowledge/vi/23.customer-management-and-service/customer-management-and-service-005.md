# Cấu hình loại case, mức ưu tiên, phân công, cam kết phản hồi và chuyển cấp trong chăm sóc khách hàng

> **Phạm vi:** SAP_FUNCTIONAL — cấu hình và kiểm chứng quy trình nghiệp vụ SAP. Bài này tập trung vào xử lý **case chăm sóc khách hàng** và cách đối chiếu thông tin khách hàng, đơn bán hàng, giao hàng, hóa đơn, hợp đồng dịch vụ và chứng từ liên quan khi giải quyết yêu cầu. Các tên màn hình, đối tượng cấu hình và khả năng tự động hóa phụ thuộc phiên bản SAP Service Cloud, SAP Sales/Service Cloud, SAP CRM hoặc SAP S/4HANA Service được triển khai.

## 1. Mục tiêu và ranh giới nghiệp vụ

Sau bài học, người học có thể:

1. Thiết kế danh mục **loại case** đủ rõ để phân loại và báo cáo, nhưng không quá chi tiết đến mức khó vận hành.
2. Xây dựng quy tắc xác định **mức ưu tiên** từ mức ảnh hưởng, độ khẩn cấp và cam kết với khách hàng.
3. Cấu hình và kiểm thử **phân công** theo nhóm xử lý, năng lực, khu vực, sản phẩm; có tuyến dự phòng khi không tìm thấy người nhận.
4. Định nghĩa **SLA** (Service Level Agreement): khi nào bắt đầu tính, thời gian phản hồi đầu tiên, thời gian xử lý, lịch làm việc, điều kiện tạm dừng và ngưỡng cảnh báo.
5. Thiết kế **chuyển cấp** (escalation) khi case phức tạp, gần quá hạn hoặc đã vi phạm SLA, đồng thời kiểm chứng dấu vết xử lý và dữ liệu liên phân hệ.

Case là hồ sơ theo dõi một sự việc/yêu cầu của khách hàng. **Case không đồng nghĩa với lệnh dịch vụ, giao hàng hay bút toán kế toán.** Nếu giải quyết case cần đổi hàng, sửa chữa có tính phí, hoàn tiền hoặc cấp phụ tùng, nhân viên phải tạo hoặc liên kết đúng chứng từ nghiệp vụ theo quy trình hệ thống. Khi đó các bước giao hàng, lập hóa đơn, xuất kho hoặc hạch toán ở phân hệ liên quan mới có thể phát sinh chứng từ FI/CO hoặc material document.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa quản trị | Ví dụ |
| --- | --- | --- |
| **Case type** (loại case) | Phân loại lý do khách hàng liên hệ; quyết định dữ liệu bắt buộc, biểu mẫu và tuyến xử lý | Giao hàng chậm, lỗi sản phẩm, sai hóa đơn |
| **Category / subcategory** | Nhóm vấn đề chi tiết bên trong loại case; hữu ích cho phân tích nguyên nhân | Giao hàng chậm → thiếu hàng / vận chuyển |
| **Priority** (ưu tiên) | Mức độ cần xử lý trước, thường dựa vào ảnh hưởng và độ khẩn cấp | P1 nghiêm trọng, P2 cao, P3 thông thường |
| **Queue / support team** | Hàng đợi/nhóm chịu trách nhiệm tiếp nhận | CS-L1-MIEN-NAM |
| **Processor / owner** | Cá nhân hoặc nhóm được giao xử lý ở một thời điểm | Nhân viên chăm sóc khách hàng cấp 1 |
| **SLA policy** | Chính sách cam kết áp dụng cho tổ hợp khách hàng, hợp đồng, loại case và mức ưu tiên | P2: phản hồi trong 4 giờ làm việc |
| **First response** | Lần phản hồi thực chất đầu tiên gửi tới khách hàng theo kênh được ghi nhận | Email xác nhận hướng xử lý và thời điểm cập nhật |
| **Resolution** | Đã thực hiện hành động giải quyết và ghi nhận kết quả; khác với thao tác đóng hành chính | Xác nhận giao hàng xong, gửi bằng chứng |
| **Escalation** | Chuyển việc hoặc báo cấp có thẩm quyền khi xảy ra điều kiện xác định | Chuyển L1 → L2, báo trưởng nhóm khi quá hạn |
| **SLA breach** | Một mục tiêu thời hạn bị vượt, dựa trên đồng hồ và chính sách đã xác định | Hết hạn phản hồi nhưng chưa có phản hồi hợp lệ |

**Chú ý phiên bản:** SAP Service Cloud có thể dùng tên *Case*, một số triển khai C4C cũ dùng *Ticket*, còn SAP S/4HANA Service có thể xử lý bằng *Service Request* và các đối tượng liên quan. Các bước dưới đây mô tả **thiết kế chức năng và tiêu chí nghiệm thu**; không mặc định rằng mọi sản phẩm SAP đều có một màn hình, đường dẫn menu hay quy tắc SLA giống nhau.

## 3. Quy trình từ tiếp nhận đến đóng case

```mermaid
flowchart TD
    A["Tiếp nhận: email, cổng khách hàng, điện thoại"] --> B["Xác thực khách hàng và dữ liệu liên quan"]
    B --> C["Xác định loại case, ảnh hưởng, độ khẩn cấp"]
    C --> D["Gán ưu tiên và chính sách SLA"]
    D --> E["Định tuyến đến nhóm / người xử lý"]
    E --> F["Phản hồi đầu tiên và điều tra"]
    F --> G{"Đã giải quyết?"}
    G -- "Chưa" --> H{"Cần chuyên gia hoặc gần/quá hạn?"}
    H -- "Có" --> I["Chuyển cấp và ghi lịch sử"]
    H -- "Không" --> F
    I --> F
    G -- "Có" --> J["Xác minh kết quả với khách hàng"]
    J --> K["Đóng case và lưu dấu vết"]
```

Một case phải có **mã duy nhất, người/nhóm chịu trách nhiệm, trạng thái, dấu thời gian và lịch sử thay đổi**. Tùy kênh tiếp nhận, cần liên kết cuộc gọi, email, tệp đính kèm hoặc tài liệu khách hàng cung cấp. Việc chuyển người phụ trách phải giữ nguyên lịch sử case, tránh tạo case mới chỉ để đổi đội xử lý.

### 3.1. Trạng thái và tác động đến đồng hồ SLA

| Trạng thái tham chiếu | Ý nghĩa | Quy tắc kiểm soát |
| --- | --- | --- |
| New | Đã tạo, chưa phân loại đủ | Phải có cơ chế nhận diện case chưa được gán nhóm |
| Triaged / Assigned | Đã phân loại và giao nhóm xử lý | Ghi thời điểm, quy tắc định tuyến và owner |
| In Progress | Đang điều tra/xử lý | Cập nhật hành động, bằng chứng và thời điểm tiếp theo |
| Waiting for Customer | Chờ khách hàng cung cấp dữ liệu | Chỉ dừng đồng hồ xử lý **nếu chính sách SLA được phê duyệt cho phép**; lưu lý do và thời gian |
| Waiting for Third Party | Chờ hãng vận chuyển/nhà cung cấp | Không tự động dừng SLA nếu hợp đồng không cho phép |
| Resolved | Đã giải quyết theo tiêu chuẩn nghiệp vụ | Lưu cách giải quyết, chứng từ liên quan và thời điểm dừng mục tiêu resolution |
| Closed | Đã hoàn tất xác nhận/lưu hồ sơ | Hạn chế sửa thông tin; lịch sử SLA phải được giữ |
| Reopened | Khách hàng phản hồi vấn đề chưa được giải quyết | Xử lý theo quy tắc mở lại; không xóa kết quả vi phạm SLA đã phát sinh |

**Hai mốc phải được quy định riêng:** thời điểm dừng **first-response SLA** và thời điểm dừng **resolution SLA**. Một tin nhắn tự động “đã nhận yêu cầu” không đương nhiên được tính là phản hồi đầu tiên; quy định này phải được kiểm chứng với nghiệp vụ và cách hệ thống ghi nhận tương tác.

## 4. Chuẩn bị dữ liệu nền trước khi cấu hình

| Nhóm dữ liệu | Kiểm tra đầu vào | Hệ quả nếu sai |
| --- | --- | --- |
| Khách hàng / Business Partner | Mã khách hàng hợp lệ, tài khoản hợp nhất, đầu mối liên hệ và kênh liên lạc | Case gắn sai khách hàng hoặc không gửi được phản hồi |
| Sản phẩm, thiết bị, serial, installed base | Sản phẩm/thiết bị đúng khách hàng, tình trạng bảo hành | Sai nhóm kỹ thuật, sai điều kiện miễn phí/thu phí |
| Đơn bán, giao hàng, hóa đơn | Khóa liên kết, trạng thái giao hàng, ngày chứng từ, mã công ty | Truy vết nhầm đơn hàng, kết luận nguyên nhân sai |
| Hợp đồng dịch vụ / bảo hành | Ngày hiệu lực, đối tượng được bảo vệ, cấp dịch vụ, vùng phục vụ | Áp sai chính sách SLA hoặc trách nhiệm xử lý |
| Tổ chức dịch vụ | Nhóm L1/L2, người quản lý, khu vực, kỹ năng, lịch trực, người thay thế | Case không có người nhận hoặc không được chuyển cấp |
| Lịch SLA | Múi giờ, ngày làm việc, ngày nghỉ, ca trực, khoảng nghỉ | Deadline sai ngay cả khi công thức số giờ đúng |
| Danh mục case | Mã loại, nhánh phân loại, giá trị bắt buộc, mặc định | Dữ liệu báo cáo không nhất quán |
| Kênh tiếp nhận | Định danh nguồn, quyền truy cập thư, luồng tạo case, chống trùng | Tạo hai case cho cùng một email hoặc bỏ sót yêu cầu |

**Đối chiếu liên phân hệ:** khi khách hàng hỏi về hàng chưa đến, xác minh chuỗi **khách hàng → sales order → outbound delivery → goods issue / vận chuyển → billing document** theo nghiệp vụ thực tế. Khi khách hàng khiếu nại tiền, đối chiếu hóa đơn, điều chỉnh, chứng từ kế toán và công nợ trên đúng công ty/mã khách hàng. Case chỉ lưu **liên kết và kết luận điều tra**; bản thân việc ghi nhận case không tạo bút toán FI/CO.

## 5. Thiết kế danh mục loại case

Loại case nên phản ánh **cách xử lý** và **đơn vị phụ trách**, không chỉ từ ngữ khách hàng dùng trong email. Bắt đầu bằng nhóm đủ rộng, thêm subcategory khi có quy trình, SLA, đội hoặc báo cáo khác biệt rõ ràng.

| Mã loại minh họa | Loại case | Dữ liệu bắt buộc | Nhóm mặc định | Chứng từ cần đối chiếu |
| --- | --- | --- | --- | --- |
| PRODUCT_ISSUE | Sự cố sản phẩm | Customer, product/serial, triệu chứng, ảnh hưởng | CS-L1 → TECH-L2 | Thiết bị, bảo hành, service order nếu có |
| DELIVERY_DELAY | Giao hàng chậm | Customer, sales order, delivery nếu đã tạo, ngày cam kết | CS-LOGISTICS | Sales order, delivery, trạng thái xuất hàng |
| BILLING_DISPUTE | Khiếu nại hóa đơn | Customer, billing document, mục tranh chấp, số tiền | CS-BILLING | Invoice, credit/debit memo, FI/AR tùy trường hợp |
| SERVICE_REQUEST | Yêu cầu dịch vụ thông thường | Customer, nội dung, hợp đồng nếu có | CS-L1 | Service contract hoặc đối tượng dịch vụ |

Quy tắc dữ liệu gợi ý:

- Không cho **BILLING_DISPUTE** hoàn tất phân loại nếu thiếu mã hóa đơn hoặc lý do “không xác định được hóa đơn” đã được chọn rõ.
- Với **PRODUCT_ISSUE**, bắt buộc ghi sản phẩm/thiết bị và tình trạng ảnh hưởng. Nếu chưa biết số serial, cho phép trạng thái chờ bổ sung dữ liệu thay vì gán serial bất kỳ.
- Với **DELIVERY_DELAY**, số delivery có thể chưa tồn tại; phải kiểm tra trước khi buộc nhập. Sales order hoặc mã tham chiếu đặt hàng là căn cứ ban đầu.
- Phân biệt **case type** với **root cause**: nguyên nhân gốc chỉ kết luận sau điều tra, có thể khác mô tả tiếp nhận.

Khi đổi loại case sau khi đã tiếp nhận, hệ thống cần **tính lại định tuyến và xác định chính sách SLA theo quy tắc được phê duyệt**, ghi giá trị cũ/mới, người sửa, lý do và ảnh hưởng tới deadline. Không âm thầm đặt lại thời điểm bắt đầu tính SLA để xóa vi phạm.

## 6. Cấu hình mức ưu tiên

### 6.1. Xây từ ảnh hưởng và độ khẩn cấp

- **Ảnh hưởng (impact):** bao nhiêu khách hàng/quy trình bị tác động; ảnh hưởng có làm dừng giao hàng, sản xuất hoặc dịch vụ thiết yếu không?
- **Độ khẩn cấp (urgency):** cần can thiệp trong bao lâu để ngăn thiệt hại hoặc đáp ứng hạn nghiệp vụ?
- **Ưu tiên (priority):** kết quả từ ma trận đã thống nhất. Cấp ưu tiên không đồng nhất với tình cảm, mức độ bức xúc trong tin nhắn.

Ma trận mẫu (cần hiệu chỉnh theo hợp đồng và năng lực thực tế):

| Ảnh hưởng \ Độ khẩn cấp | Ngay lập tức | Trong ngày | Thông thường |
| --- | --- | --- | --- |
| Cao: dừng dịch vụ/quy trình trọng yếu | **P1** | **P1** | **P2** |
| Trung bình: một khách hàng/quy trình bị cản trở | **P1** | **P2** | **P3** |
| Thấp: yêu cầu thông tin, không làm ngừng hoạt động | **P2** | **P3** | **P3** |

Ví dụ P1: lỗi dịch vụ diện rộng làm khách hàng không thể vận hành và cần ứng cứu ngay. Ví dụ P2: một khách hàng có đơn hàng gấp bị trì hoãn vận chuyển. Ví dụ P3: hướng dẫn tra cứu lịch sử hóa đơn.

**Thứ tự quyết định đề xuất:** xác định impact và urgency → tra ma trận priority → kiểm tra quyền override → xác định SLA theo hợp đồng/nhóm khách hàng/loại case/priority. Nhân viên chỉ được đổi P1/P2/P3 bằng quyền thích hợp và phải nhập lý do. Khách hàng cấp dịch vụ cao có thể được **SLA chặt hơn**, nhưng không nên mặc định nâng priority nếu mức ảnh hưởng thực tế không thay đổi.

### 6.2. Cẩn trọng khi một case đổi priority

Phải chốt trước quy định: deadline mới được tính từ **thời điểm tạo**, **thời điểm thay đổi**, hay áp dụng riêng cho từng mốc; chỉ người có thẩm quyền nào được làm; mục tiêu đã vi phạm có giữ nguyên lịch sử không. Không có một quy tắc duy nhất đúng cho mọi sản phẩm/phiên bản SAP. Trong kiểm thử, phải đối chiếu **giá trị đầu vào, cấu hình chính sách, deadline trước/sau và audit log**.

## 7. Quy tắc phân công và tuyến dự phòng

Thiết kế phân công ở **cấp nhóm trước**, sau đó tới **người xử lý** nếu phiên bản và dữ liệu nhân sự hỗ trợ. Thứ tự ưu tiên của rule cần rõ ràng, tránh hai rule cùng đúng nhưng trả về hai nhóm khác nhau.

| Thứ tự | Điều kiện mẫu | Kết quả |
| --- | --- | --- |
| 1 | PRODUCT_ISSUE và sản phẩm thuộc nhóm thiết bị chuyên dụng | TECH-L2 nếu quy trình cho phép chuyển thẳng |
| 2 | BILLING_DISPUTE, bất kể vùng | CS-BILLING |
| 3 | DELIVERY_DELAY, khu vực Miền Nam | CS-LOGISTICS-SOUTH |
| 4 | SERVICE_REQUEST, mọi khu vực | CS-L1 |
| 5 | Không khớp bất kỳ rule nào | CS-TRIAGE; gắn cờ cần phân loại |

Sau khi chọn nhóm, dùng quy tắc phân việc theo lịch trực, năng lực, sản phẩm hoặc khối lượng đang mở. Cần thiết kế các ngoại lệ: nhân viên nghỉ, nhóm không có thành viên đang hoạt động, case được tạo ngoài giờ, case chuyển đổi loại, khách hàng cần đội chuyên môn và phân công thủ công.

**Tiêu chí bắt buộc:** không được để case nằm ở trạng thái “đã phân công” nhưng owner trống mà không có cảnh báo; chuyển nhóm phải ghi **từ nhóm nào → sang nhóm nào, lúc nào, ai/rule nào, vì sao**. Nếu có hàng đợi chờ tiếp nhận, đặt ngưỡng tuổi case để trưởng nhóm phát hiện case bị bỏ quên.

## 8. Thiết kế SLA có thể tính và kiểm chứng

### 8.1. Chính sách SLA minh họa

Giả định dùng lịch làm việc **thứ Hai–thứ Sáu, 08:00–17:00, múi giờ Asia/Ho_Chi_Minh**, không loại trừ giờ nghỉ trưa, bỏ qua ngày lễ đã khai báo. Một giờ SLA trong bảng là **60 phút nằm trong lịch làm việc**. Mọi số liệu trong bảng là ví dụ học tập, không phải chính sách mặc định của SAP hay cam kết hợp đồng thực tế.

| Priority | First response | Resolution | Cảnh báo sớm | Chuyển cấp vi phạm |
| --- | ---: | ---: | --- | --- |
| P1 | 1 giờ làm việc | 8 giờ làm việc | Khi dùng 75% ngân sách từng mốc | Ngay khi vượt 100% |
| P2 | 4 giờ làm việc | 16 giờ làm việc | Khi dùng 75% ngân sách từng mốc | Ngay khi vượt 100% |
| P3 | 8 giờ làm việc | 40 giờ làm việc | Khi dùng 75% ngân sách từng mốc | Ngay khi vượt 100% |

Cần khai báo đầy đủ:

1. **Đối tượng áp dụng:** loại case, priority, khách hàng/nhóm khách hàng, hợp đồng, kênh, đơn vị phục vụ.
2. **Thứ tự chọn chính sách:** nếu hợp đồng riêng và chính sách chuẩn đều khớp, quy tắc nào thắng? Phải có phương án khi không tìm được chính sách.
3. **Sự kiện bắt đầu:** trong bài này tính từ **thời điểm tạo case**; tenant thực tế có thể cấu hình theo sự kiện khác.
4. **Sự kiện kết thúc:** first response dừng khi nhân viên gửi **phản hồi thực chất** tới khách hàng; resolution dừng khi case đạt trạng thái **Resolved** với đủ bằng chứng.
5. **Lịch và múi giờ:** lịch của nhóm phục vụ/hợp đồng, ngày lễ, ca làm việc, và cách xử lý case tạo lúc ngoài giờ.
6. **Pause/resume:** trạng thái nào được tạm dừng đồng hồ nào, ai được kích hoạt và bằng chứng bắt buộc. Không mặc định tất cả trạng thái chờ đều dừng đồng hồ.
7. **Thay đổi priority, type, hợp đồng; reopen:** deadline có được tái tính, giữ deadline cũ hay khởi tạo mục tiêu mới; phải giữ lịch sử.

Các mục tiêu first response và resolution có thể có bộ đếm, điều kiện và ngoại lệ khác nhau. Một case đã phản hồi đúng hạn vẫn có thể **vi phạm thời hạn xử lý**.

### 8.2. Tính hạn bằng giờ làm việc: ví dụ kiểm chứng

Case thuộc P2 được tạo **thứ Năm 19/11/2026 lúc 16:30**, không có ngày lễ xen giữa, không pause và không đổi ưu tiên.

| Mốc | Cách tính | Kết quả |
| --- | --- | --- |
| Hạn phản hồi 4 giờ | Thứ Năm 16:30–17:00 = 0,5 giờ; thứ Sáu 08:00–11:30 = 3,5 giờ | **Thứ Sáu 20/11/2026 11:30** |
| Cảnh báo phản hồi 75% | 3 giờ tích lũy: 0,5 giờ thứ Năm + 2,5 giờ thứ Sáu | **Thứ Sáu 20/11/2026 10:30** |
| Hạn xử lý 16 giờ | 0,5 giờ thứ Năm + 9 giờ thứ Sáu + 6,5 giờ thứ Hai | **Thứ Hai 23/11/2026 14:30** |
| Cảnh báo xử lý 75% | 12 giờ tích lũy: 0,5 giờ thứ Năm + 9 giờ thứ Sáu + 2,5 giờ thứ Hai | **Thứ Hai 23/11/2026 10:30** |

Nếu nhân viên phản hồi thực chất lúc **10:45 thứ Sáu**, mục tiêu phản hồi được đáp ứng dù đã phát cảnh báo lúc 10:30. Nếu chỉ phản hồi lúc **11:40**, mục tiêu phản hồi đã vi phạm 10 phút làm việc. Nếu case được giải quyết lúc **11:20 thứ Hai**, mục tiêu xử lý được đáp ứng, dù cảnh báo xử lý đã phát lúc 10:30.

**Kiểm thử biên:** case tạo đúng 17:00 phải tính từ ca làm việc tiếp theo theo lịch; case tạo tối thứ Sáu không tự tiêu tốn giờ SLA cuối tuần. Với P1 cần cân nhắc lịch trực 24/7 khi thực tế có hỗ trợ ngoài giờ; không áp dụng lịch văn phòng cho cam kết vận hành liên tục nếu hợp đồng quy định khác.

## 9. Chuyển cấp: phân biệt chuyển việc và cảnh báo quản lý

| Kiểu escalation | Điều kiện kích hoạt | Hành động | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| **Chuyên môn (functional)** | L1 không đủ quyền/kỹ năng, cần SAP MM/SD/FI hoặc đội kỹ thuật | Chuyển queue/owner sang L2, gán nhiệm vụ có hạn | Lý do chuyển, tài liệu đã kiểm tra, người nhận |
| **Theo thời gian (SLA warning)** | Dùng 75% ngân sách của mục tiêu, chưa hoàn thành | Thông báo owner và trưởng nhóm; yêu cầu kế hoạch xử lý | Mốc cảnh báo, deadline, người được thông báo |
| **Vi phạm SLA** | Vượt 100% deadline mà chưa đạt điều kiện dừng | Cảnh báo trưởng nhóm/manager, ưu tiên hành động khắc phục | Timestamp vi phạm, mục tiêu bị vi phạm, hành động tiếp theo |
| **Theo mức ảnh hưởng** | Sự cố diện rộng hoặc rủi ro hợp đồng lớn | Kích hoạt nhóm điều phối sự cố theo quy trình được phê duyệt | Phạm vi tác động, quyết định, thời điểm báo khách |
| **Theo trách nhiệm** | Case không có owner, bị trả qua lại, thiếu người trực | Chuyển vào queue dự phòng và cảnh báo người giám sát | Rule lỗi, số lần chuyển, người chịu trách nhiệm cuối |

Escalation nên có **quy tắc chống thông báo trùng**, ví dụ chỉ một sự kiện warning cho một mục tiêu và một lần breach ban đầu, trừ khi chính sách quy định nhắc lại. Chuyển nhóm không được ngầm reset thời hạn. Nếu người được thông báo vắng mặt, dùng người thay thế hoặc hàng đợi giám sát.

Với khiếu nại hóa đơn, escalation sang FI/AR để kiểm tra phải có chứng từ và kết luận rõ ràng; **không cấp quyền điều chỉnh hóa đơn hoặc ghi bút toán cho nhân viên CS chỉ vì case đã chuyển cấp**.

## 10. Trình tự cấu hình chức năng trong dự án SAP

Tên menu và đối tượng kỹ thuật phải tra theo **sản phẩm, phiên bản, bản phát hành và phạm vi kích hoạt của tenant**. Trình tự triển khai khuyến nghị:

1. **Workshop chính sách:** thống nhất danh mục case, ma trận impact × urgency, nhóm xử lý, quyền đổi priority, SLA, trạng thái pause/resume, escalation và các trường bằng chứng.
2. **Chuẩn bị dữ liệu chủ:** đối chiếu Business Partner, contact, thiết bị/sản phẩm, hợp đồng, nhóm phục vụ, thành viên, múi giờ và lịch ngày nghỉ.
3. **Khai báo case type/category:** mã ổn định, nhãn hiển thị tiếng Việt, trường bắt buộc theo loại, quy tắc tạo case đa kênh, quy trình trạng thái.
4. **Cấu hình priority:** bảng tham chiếu hoặc quy tắc phân loại, giới hạn quyền chỉnh sửa và ghi lịch sử khi override.
5. **Thiết lập routing:** ưu tiên rule, queue, xử lý vùng/sản phẩm, chỉ định người xử lý, hàng đợi dự phòng và thông báo case chưa được nhận.
6. **Thiết lập SLA:** chính sách theo hợp đồng/segment/type/priority, thứ tự chọn, business calendar, thời điểm start/stop, pause/resume, warning và breach.
7. **Thiết lập escalation:** nhóm L1/L2, trưởng nhóm, cách chuyển việc, thông báo theo ngưỡng, chống lặp và phản ứng khi không có người nhận.
8. **Liên kết nghiệp vụ:** ánh xạ các đối tượng khách hàng, sales order, delivery, billing document, service order; phân quyền đọc/ghi theo vai trò.
9. **Kiểm thử tích hợp và nghiệm thu:** chạy case ở các kênh khác nhau, so deadline bằng tay, kiểm tra lịch sử, báo cáo, phân quyền và trường hợp lỗi.
10. **Đưa vào vận hành:** sử dụng quy trình quản lý thay đổi/transport phù hợp sản phẩm; giám sát hàng đợi, case gần/quá hạn và thống kê chất lượng sau triển khai.

Ở bước nghiệm thu, mỗi rule cần có **đầu vào mẫu, kết quả mong đợi, ảnh chụp/log hoặc trích xuất chứng cứ, người phê duyệt**. Ưu tiên kiểm thử các case chạy qua ranh giới ca làm việc và những case thay đổi priority, owner hoặc loại.

### 10.1. Ví dụ quy tắc dễ đọc cho nghiệp vụ

Đây là **mã giả mô tả logic**, không phải cú pháp cấu hình SAP hoặc API có thể chạy trực tiếp:

```text
on_case_created(case):
    validate_customer_and_required_fields(case)
    case.priority = priority_matrix[case.impact, case.urgency]
    case.team = first_matching_routing_rule(case) or "CS-TRIAGE"
    case.sla = best_applicable_policy(
        case.customer, case.contract, case.type, case.priority
    )
    case.response_due = add_business_time(case.created_at, case.sla.response)
    case.resolution_due = add_business_time(case.created_at, case.sla.resolution)
    record_rule_and_policy_used(case)

on_customer_facing_response(case, message):
    if message.is_substantive and case.first_response_at is empty:
        case.first_response_at = message.sent_at
        evaluate_response_sla(case)

on_sla_threshold(case, target, threshold):
    notify_configured_recipients_once(case, target, threshold)
    record_escalation_event(case, target, threshold)
```

Khi triển khai, phải xác nhận hệ thống thực tế có hỗ trợ từng điều kiện, hành động, sự kiện và cách lập lịch hay cần workflow/tích hợp phù hợp. Đặc biệt, không suy luận rằng một workflow đang chạy sẽ tự thực hiện chính xác phép cộng **business time** nếu chưa được cấu hình lịch.

## 11. Bài thực hành tổng hợp: case giao hàng chậm

**Bối cảnh giả lập:** Công ty Minh An có mã khách hàng **C000420** tại miền Nam. Khách hàng phản ánh một đơn giao hàng trễ. Nhân viên đã xác thực người liên hệ và tra được **sales order SO-45001234**; **delivery DN-80001234** đã tồn tại. Chưa có hóa đơn cho lô giao bị trễ ở thời điểm tiếp nhận. Đây là dữ liệu học tập minh họa, không phải dữ liệu của một hệ thống SAP cụ thể.

**Chính sách của bài thực hành:**

| Thuộc tính | Giá trị |
| --- | --- |
| Loại case | DELIVERY_DELAY |
| Impact / Urgency | Trung bình / Trong ngày |
| Priority kết quả | P2 |
| Khu vực | Miền Nam |
| Nhóm được chọn | CS-LOGISTICS-SOUTH |
| Lịch SLA | Thứ Hai–thứ Sáu, 08:00–17:00, Asia/Ho_Chi_Minh; không nghỉ trưa; không có ngày lễ liên quan |
| Bắt đầu SLA | Khi tạo case |
| SLA mục tiêu | Phản hồi 4 giờ làm việc; giải quyết 16 giờ làm việc |
| Cảnh báo/chuyển cấp | Cảnh báo 75%; breach khi vượt 100% |

**Diễn biến:**

1. Tạo case **CS-00057** lúc **16:30 thứ Năm 19/11/2026**. Gắn đúng customer C000420, SO-45001234, DN-80001234, loại DELIVERY_DELAY, impact và urgency.
2. Kiểm tra engine chọn **P2**, áp dụng chính sách SLA của P2, định tuyến vào **CS-LOGISTICS-SOUTH**. Nếu nhóm không có người nhận, case phải còn trong queue có chủ sở hữu nhóm và bị cảnh báo theo quy tắc tiếp nhận.
3. Kiểm tra trạng thái và ngày chứng từ delivery, kế hoạch xuất hàng, bằng chứng vận chuyển. Không tự kết luận đã xuất kho chỉ vì delivery đã được tạo.
4. Hệ thống phát **cảnh báo phản hồi 10:30 thứ Sáu 20/11** nếu chưa có phản hồi hợp lệ. Nhân viên gửi cập nhật có nội dung và kế hoạch xử lý lúc **10:45**, ghi liên kết tương tác vào case.
5. Hệ thống phát **cảnh báo resolution 10:30 thứ Hai 23/11** nếu chưa đạt điều kiện Resolved. Nhân viên kiểm tra bằng chứng giao hàng hoàn tất và xác nhận với khách hàng; đánh dấu **Resolved lúc 11:20** cùng kết quả xử lý.
6. Đóng case theo chính sách xác nhận; giữ nguyên lịch sử cảnh báo, phân công, lần phản hồi đầu tiên, chứng từ đã đối chiếu và thời điểm giải quyết.

**Kết quả mong đợi:** P2; queue CS-LOGISTICS-SOUTH; hạn first response **20/11/2026 11:30**; hạn resolution **23/11/2026 14:30**; hai mục tiêu **không vi phạm** với các mốc thực tế ở trên. Cảnh báo 75% vẫn có thể phát vì phản hồi và giải quyết đều diễn ra **sau ngưỡng cảnh báo nhưng trước deadline**.

**Bài tập biến thể:** giả sử case không có phản hồi hợp lệ đến **11:40 thứ Sáu**. Hãy xác định mục tiêu bị vi phạm, độ trễ và đích escalation. Đáp án: **first-response SLA vi phạm 10 phút làm việc**, phát sự kiện breach và báo trưởng nhóm theo policy; resolution SLA vẫn được tính độc lập. Không tạo case mới để xóa breach.

## 12. Ma trận kiểm thử nghiệp vụ tối thiểu

| ID | Tình huống | Điều cần xác minh |
| --- | --- | --- |
| TC01 | Tạo DELIVERY_DELAY tại miền Nam | Type, priority, đội CS-LOGISTICS-SOUTH và dấu vết rule đúng |
| TC02 | Tạo BILLING_DISPUTE tại miền Nam | Rule chuyên biệt chọn CS-BILLING thay vì rule khu vực |
| TC03 | Không rule nào phù hợp | Chuyển CS-TRIAGE; có cờ/cảnh báo chưa phân loại |
| TC04 | P2 tạo thứ Năm 19/11/2026 16:30 | Deadline phản hồi thứ Sáu 11:30; resolution thứ Hai 14:30 |
| TC05 | Case tạo ngoài giờ, qua cuối tuần hoặc ngày lễ | Chỉ cộng thời gian nằm trong business calendar thực tế |
| TC06 | Phản hồi tự động từ hệ thống | Không dừng first-response SLA nếu policy đòi phản hồi thực chất |
| TC07 | Warning 75% rồi hoàn thành trước 100% | Có cảnh báo và lịch sử; không gán nhầm trạng thái breach |
| TC08 | Quá deadline mà chưa có phản hồi | Ghi breach đúng mục tiêu và chỉ báo đúng cấp quản lý |
| TC09 | Owner vắng hoặc queue không có thành viên hoạt động | Fallback/nhắc nhận case theo quy tắc; không làm mất case |
| TC10 | Đổi type/priority sau khi tiếp nhận | Đúng quyền sửa, lý do, quy tắc tái tính hạn và audit log |
| TC11 | Waiting for Customer và mở lại case | Pause/resume đúng policy; giữ dấu vết SLA cũ khi reopen |
| TC12 | Hợp đồng riêng khác chính sách chuẩn | Đúng rule ưu tiên SLA; deadline và hợp đồng lưu cùng case |
| TC13 | Liên kết sales order, delivery, billing | Chỉ đúng khách hàng và đúng chuỗi chứng từ; không giả định chứng từ chưa tồn tại |
| TC14 | Nhân viên CS truy cập chứng từ kế toán | Chỉ có quyền phù hợp; không thể sửa bút toán ngoài vai trò |
| TC15 | Hai email về cùng một sự việc | Chống trùng/liên kết case theo chính sách; không đếm hai SLA vô cớ |
| TC16 | Chuyển L1 → L2 rồi L2 → L1 | Lịch sử phân công đầy đủ; deadline không tự reset |

Với mỗi ca, người kiểm thử ghi: **mã case, dữ liệu đầu vào, policy/rule đã chọn, expected, actual, bằng chứng và kết quả Pass/Fail**. Nếu lỗi, tách rõ lỗi **master data**, **routing**, **calendar**, **định nghĩa SLA**, **workflow** hay **quyền truy cập** trước khi sửa.

## 13. Đối chiếu dữ liệu và chỉ số vận hành

### 13.1. Kiểm tra dữ liệu tại thời điểm xử lý

Với **khiếu nại giao hàng**, đối chiếu mã khách hàng trên case và sales order, số lượng/ngày hứa giao với delivery, ngày post goods issue (nếu có), thông tin vận chuyển, và trạng thái hóa đơn khi có phát sinh. Với **khiếu nại hóa đơn**, xác minh billing document, thuế, số tiền, công nợ và chứng từ điều chỉnh theo luồng SD–FI thực tế. Với **sự cố sản phẩm**, đối chiếu product, serial/installed base, bảo hành, service order và các vật tư/công việc phát sinh.

Nếu có service order, xuất kho, hóa đơn hoặc bút toán đi kèm, kiểm tra tính nhất quán của số lượng, đơn giá, đối tượng chi phí, mã công ty và mã khách hàng giữa **đối tượng dịch vụ và chứng từ hậu cần/kế toán**. Không tự tạo quan hệ hạch toán chỉ từ số case. Quyền thay đổi chứng từ vẫn tuân theo phân quyền và phê duyệt của phân hệ nguồn.

### 13.2. KPI cần đo có định nghĩa thống nhất

| KPI | Công thức/định nghĩa đề xuất | Điều kiện cần chú ý |
| --- | --- | --- |
| First Response SLA Compliance | Số case có mục tiêu phản hồi đạt hạn / số case có mục tiêu phản hồi cần đánh giá | Thống nhất cách xử lý case chưa đến hạn và case bị hủy |
| Resolution SLA Compliance | Số case giải quyết trong hạn / số case có mục tiêu resolution cần đánh giá | Không dùng thời điểm đóng hành chính thay cho resolution nếu policy khác |
| Unassigned Case Aging | Thời gian case nằm trong queue chưa có người nhận | Tính theo lịch vận hành đã quy định |
| Reassignment Rate | Case đổi owner/nhóm / tổng case | Phân biệt chuyển cấp hợp lệ và chuyển nhầm |
| Reopen Rate | Case mở lại / case đã resolved hoặc closed trong kỳ | Chốt mẫu số và cửa sổ theo dõi |
| Escalation Volume | Số cảnh báo/chuyển cấp theo loại, priority, nhóm | Tránh nhân đôi sự kiện cùng ngưỡng |

Báo cáo SLA nên lưu **deadline tại thời điểm đánh giá, bản chính sách áp dụng và các mốc tạm dừng**. Nếu chỉ xem trạng thái hiện tại, một case từng quá hạn rồi được đóng có thể bị hiểu sai là chưa từng vi phạm.

## 14. Lỗi thường gặp và cách phân tích

| Triệu chứng | Nguyên nhân cần kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Hạn phản hồi sớm/trễ một ngày | Múi giờ, ngày lễ, lịch làm việc, giờ nghỉ | So sánh lịch được gán với ví dụ cộng giờ bằng tay |
| SLA không xuất hiện | Chưa khớp policy, thiếu hợp đồng/type/priority, thứ tự rule | Kiểm tra điều kiện chọn policy và quy tắc fallback |
| Case liên tục đổi nhóm | Routing rule chồng nhau, thay đổi dữ liệu kích hoạt rule | Chốt thứ tự rule, giới hạn chạy lại và ghi lý do |
| Đã gửi email nhưng vẫn quá hạn phản hồi | Email không liên kết case; kênh/loại nội dung không thỏa điều kiện stop | Kiểm tra tương tác và quy tắc phản hồi hợp lệ |
| Waiting nhưng đồng hồ không dừng | Trạng thái không nằm trong policy hoặc chưa có sự kiện pause | So sánh thỏa thuận SLA với cấu hình cụ thể |
| Mở lại case làm mất dấu breach | Logic reset/reopen hoặc báo cáo lấy trạng thái mới nhất | Giữ lịch sử từng mục tiêu và sự kiện SLA |
| Case có invoice không thuộc khách hàng | Khóa tham chiếu nhập sai hoặc dữ liệu đồng bộ lỗi | Đối chiếu Business Partner, sales/billing document và công ty |
| Case resolved nhưng chưa xử lý nghiệp vụ | Đóng sớm trước khi xác minh giao hàng, sửa chữa hoặc điều chỉnh | Bổ sung điều kiện bằng chứng và quyền chuyển Resolved |

Không sửa kết quả bằng cách đổi ngược dấu thời gian case hoặc xóa sự kiện breach. Mọi điều chỉnh cấu hình cần tạo phiên bản thay đổi, có test hồi quy cho cả case đang mở và case mới.

## 15. Tiêu chí nghiệm thu và tự kiểm tra

Một cấu hình có thể được đưa vào nghiệm thu khi đáp ứng đồng thời: (1) các loại case và trường bắt buộc hoạt động đúng; (2) cùng một tổ hợp input luôn dẫn đến một mức priority, nhóm và policy xác định; (3) deadline kiểm chứng được bằng lịch làm việc và múi giờ; (4) cảnh báo, breach và chuyển cấp có log đầy đủ, không lặp ngoài ý muốn; (5) liên kết chứng từ đúng khách hàng và không vượt phân quyền; (6) ca ngoại lệ, tái mở và thay đổi thông tin không làm mất lịch sử.

**Câu hỏi tự đối chiếu:**

1. Nếu email xác nhận tự động được gửi ngay khi tạo case nhưng SLA yêu cầu “phản hồi thực chất”, đồng hồ first response đã dừng chưa? **Chưa**, trừ khi hợp đồng/chính sách quy định khác.
2. Một case P2 đã phản hồi đúng hạn nhưng giải quyết trễ có được xem là đạt toàn bộ SLA không? **Không**; hai mục tiêu phải được đánh giá riêng.
3. Chuyển case từ CS-L1 sang TECH-L2 có làm thay đổi thời điểm tạo case không? **Không**; mọi quy tắc tái tính SLA phải được quy định và kiểm toán riêng.
4. Vì sao case giao hàng chậm không mặc định có hóa đơn hoặc bút toán FI? **Vì** tiến trình giao hàng/xuất hàng và billing/hạch toán phụ thuộc chứng từ nghiệp vụ nguồn, không phát sinh chỉ nhờ tạo case.
5. Trong ví dụ ngày 19/11/2026, P2 phản hồi 10:45 thứ Sáu có vi phạm không? **Không**: cảnh báo lúc 10:30, deadline lúc 11:30. Phải giữ lại cảnh báo nhưng không ghi breach.

**Đầu ra học tập cần lưu:** danh mục case và trường bắt buộc; ma trận impact–urgency; bảng routing kèm fallback; định nghĩa SLA với business calendar; sơ đồ escalation; các ca kiểm thử có kết quả thực tế và bằng chứng liên kết chứng từ. Đây là bộ hồ sơ giúp nhóm vận hành, người cấu hình và kiểm toán nghiệp vụ thống nhất cách đo chất lượng dịch vụ.
