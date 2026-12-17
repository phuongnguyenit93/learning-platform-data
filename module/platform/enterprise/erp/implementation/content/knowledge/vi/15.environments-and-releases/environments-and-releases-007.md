# Refresh môi trường và bảo toàn dữ liệu hoặc bằng chứng cần giữ

## 1. Mục tiêu và rủi ro của thao tác refresh

Trong **ERP_IMPLEMENTATION**, các môi trường DEV, SIT, UAT, PRE-PROD và PROD phục vụ những mục đích khác nhau. Nhóm triển khai có thể cần làm mới UAT từ một bản dữ liệu nguồn mới, khôi phục môi trường sau thử nghiệm lỗi, đồng bộ cấu hình giữa các đợt phát hành hoặc tạo lại môi trường để diễn tập cutover. Thao tác này thường được gọi là **refresh môi trường**.

Refresh có thể thay thế cơ sở dữ liệu, tệp đính kèm, cấu hình hoặc các thành phần vận hành ở môi trường đích bằng một trạng thái khác. Nếu không chuẩn bị, dự án có thể mất kết quả UAT, bằng chứng nghiệm thu, lịch sử lỗi, dữ liệu kiểm thử, tệp đính kèm, log, cấu hình riêng và trạng thái tích hợp. Một rủi ro khác là sao chép dữ liệu production sang môi trường không được bảo vệ, làm lộ thông tin cá nhân, tài chính hoặc bí mật thương mại.

Vì vậy, refresh không đơn thuần là sao chép database. Đây là một thay đổi có kiểm soát, cần xác định **cái gì được thay thế, cái gì phải giữ, dữ liệu nào cần bảo vệ, ai phê duyệt và làm sao chứng minh môi trường đã sẵn sàng sau refresh**.

Sau bài học, người học có thể:

1. Phân biệt dữ liệu nghiệp vụ, dữ liệu kiểm thử, cấu hình, tệp đính kèm, log và bằng chứng cần bảo toàn.
2. Đánh giá nguồn, đích, phạm vi, rủi ro và quyền trước khi refresh.
3. Lập kế hoạch backup/snapshot, xuất bằng chứng, masking dữ liệu và cô lập tích hợp.
4. Thực hiện refresh theo runbook có điểm dừng, kiểm tra phục hồi và đối soát sau thao tác.
5. Xác nhận môi trường đích đủ điều kiện để tiếp tục SIT/UAT hoặc diễn tập phát hành.
6. Lưu hồ sơ refresh để truy vết ai đã làm, dữ liệu nào được sử dụng, thay đổi gì và kết quả kiểm tra ra sao.

## 2. Phân biệt refresh, restore, clone và reset

Các thuật ngữ có thể được nhà cung cấp hoặc đội kỹ thuật sử dụng khác nhau. Dự án cần định nghĩa theo mục tiêu và tác động thực tế:

| Thao tác | Ý nghĩa | Ví dụ trong ERP | Rủi ro chính |
|---|---|---|---|
| **Refresh** | Làm mới một môi trường đích từ nguồn hoặc snapshot đã chọn, có thể thay dữ liệu và một phần cấu hình. | Làm mới UAT từ snapshot dữ liệu đã được phê duyệt để chạy vòng kiểm thử mới. | Ghi đè dữ liệu, evidence hoặc cấu hình riêng của UAT. |
| **Restore** | Khôi phục một môi trường từ bản backup/snapshot cụ thể về một thời điểm hoặc trạng thái trước đó. | Khôi phục UAT trước một lần nâng cấp gây lỗi. | Mất các thay đổi phát sinh sau thời điểm backup. |
| **Clone** | Tạo một bản sao mới từ môi trường nguồn để thử nghiệm hoặc phân tích. | Tạo bản sao SIT để điều tra lỗi dữ liệu mà không ảnh hưởng SIT đang dùng. | Nhân bản dữ liệu nhạy cảm, bí mật, endpoint và lịch chạy từ nguồn. |
| **Reset** | Đưa một phần hoặc toàn bộ môi trường về trạng thái khởi đầu được định nghĩa. | Xóa dữ liệu test của một kịch bản và nạp bộ dữ liệu chuẩn. | Xóa nhầm dữ liệu, cấu hình hoặc kết quả vẫn cần giữ. |
| **Rebuild** | Dựng lại môi trường từ hạ tầng, gói phát hành và cấu hình được quản lý. | Tạo lại SIT bằng image, release package và configuration baseline. | Thiếu thành phần ngoài mã nguồn hoặc khác biệt cấu hình không được ghi nhận. |

Một số thao tác có thể kết hợp. Ví dụ, nhóm có thể clone database từ PRE-PROD, masking dữ liệu, rồi refresh UAT và áp lại cấu hình riêng của UAT. Trong hồ sơ, cần ghi rõ **thực tế đã làm gì**, không chỉ ghi một từ “refresh”.

### 2.1. Môi trường nào được refresh từ nguồn nào?

| Môi trường đích | Nguồn thường được cân nhắc | Điều cần kiểm soát |
|---|---|---|
| DEV | Bộ dữ liệu mẫu, snapshot phát triển hoặc nguồn đã được masking. | Không làm lộ dữ liệu production; giữ dữ liệu seed và tài khoản phát triển. |
| SIT | Bộ dữ liệu tích hợp chuẩn, snapshot test được quản lý hoặc bản nguồn đã masking. | Giữ log tích hợp, test fixture, endpoint mô phỏng và khóa chống trùng. |
| UAT | Snapshot được phê duyệt, dữ liệu test đại diện hoặc bản production đã xử lý bảo vệ. | Bảo toàn kết quả UAT, defect, chữ ký, evidence và dữ liệu test đang chạy. |
| PRE-PROD | Cấu hình và gói phát hành gần production, dữ liệu được kiểm soát. | Tính tương đồng cấu hình, masking, tích hợp sandbox và kế hoạch cutover. |
| PROD | Không xem là đích refresh thông thường từ môi trường thấp hơn. | Mọi restore/recovery phải theo quy trình vận hành production, phê duyệt và kế hoạch khôi phục thảm họa. |

Không lấy dữ liệu từ môi trường thấp hơn để ghi đè production như một thao tác refresh thông thường. Nếu cần khôi phục production, phải dùng quy trình backup/restore hoặc disaster recovery đã được phê duyệt, có người chịu trách nhiệm và đánh giá tính toàn vẹn giao dịch.

## 3. Xác định những gì cần giữ trước khi refresh

Trước khi lên lịch, lập **danh mục bảo toàn (preservation inventory)**. Không phải mọi dữ liệu trong môi trường đích đều có giá trị lâu dài, nhưng phải quyết định trước khi ghi đè.

| Nhóm | Ví dụ ERP | Có thể bị mất khi refresh? | Cách bảo toàn |
|---|---|---|---|
| **Dữ liệu nghiệp vụ** | PO, GR, hóa đơn, tồn kho, công nợ, khách hàng, nhà cung cấp. | Có, nếu database đích bị thay. | Xác định bộ dữ liệu cần giữ, export/backup có kiểm soát hoặc tái tạo từ fixture đã quản lý. |
| **Dữ liệu kiểm thử** | Đơn hàng test, tài khoản thử, mã lô giả, trạng thái workflow. | Có. | Lưu seed script, fixture, manifest, hoặc snapshot test được duyệt. |
| **Bằng chứng UAT/SIT** | Kết quả test, ảnh màn hình, báo cáo đối soát, log, chữ ký, biên bản. | Có thể, nhất là khi nằm trong database hoặc thư mục của môi trường. | Xuất sang kho evidence có quyền truy cập và retention riêng trước refresh. |
| **Defect và issue** | Mã lỗi, bước tái hiện, liên kết test, trạng thái xử lý. | Có thể nếu tracker nội bộ hoặc dữ liệu liên kết nằm trong môi trường. | Lưu trong công cụ quản lý công việc chính thức; xuất snapshot nếu cần. |
| **Tệp đính kèm** | Hóa đơn scan, hợp đồng mẫu, ảnh kiểm tra, phiếu giao nhận. | Có nếu object storage/file share không được backup cùng database. | Backup riêng và xác minh quan hệ metadata–tệp. |
| **Cấu hình môi trường** | Company, warehouse, workflow, role, report, tham số và localization. | Có thể bị thay bằng cấu hình của nguồn. | Export cấu hình hoặc áp lại configuration baseline theo đích. |
| **Tích hợp và hàng đợi** | Queue, webhook, message log, retry, trạng thái đồng bộ. | Có thể bị xóa hoặc phát lại ngoài ý muốn. | Chụp trạng thái, dừng consumer, xác định message cần giữ/loại và chống gửi lặp. |
| **Log và audit trail** | Nhật ký người dùng, lịch sử sửa, log bảo mật và giao dịch. | Có thể bị ghi đè hoặc hết hạn theo retention. | Lưu vào hệ thống log tập trung hoặc archive bất biến theo chính sách. |
| **Bí mật và tài khoản** | API token, password, certificate, signing key. | Có thể bị sao chép từ nguồn hoặc ghi đè. | Không giữ bí mật production trong môi trường thấp; cấp lại secret theo môi trường đích. |
| **Lịch chạy và tác vụ nền** | Job gửi hóa đơn, đồng bộ ngân hàng, nhắc nợ, tự động gửi email. | Có thể chạy ngoài dự kiến sau refresh. | Ghi nhận, tắt hoặc thay endpoint; chỉ bật lại sau khi kiểm tra. |

### 3.1. Bảo toàn bằng chứng không đồng nghĩa giữ nguyên database test

Một kết quả UAT có thể cần giữ lâu hơn môi trường đã tạo ra nó. Ví dụ, UAT v1.0 đã được process owner ký nhận, nhưng nhóm cần refresh UAT để chạy vòng hồi quy sau bản vá. Có thể giữ mã test case và phiên bản test plan; mã lần chạy, thời điểm, người thực hiện và môi trường/phiên bản ERP; kết quả thực tế, expected result và trạng thái; ảnh/báo cáo đã che dữ liệu nhạy cảm; log, mã chứng từ giả lập, file đối soát và hash khi phù hợp; biên bản phê duyệt, defect, ngoại lệ được chấp nhận và chữ ký.

Các bằng chứng phải được lưu ở **kho kiểm soát độc lập với môi trường sắp bị ghi đè**. Nếu chỉ lưu trong database UAT, thao tác refresh có thể xóa chính bằng chứng dùng để chứng minh nghiệm thu.

### 3.2. Quyết định giữ, chuyển, tái tạo hay loại bỏ

Với từng tài sản, chọn một cách xử lý:

1. **Giữ nguyên:** không bị thay thế trong lần refresh; ví dụ test report đã lưu ở kho evidence.
2. **Xuất và lưu:** chuyển ra kho được phê duyệt trước khi refresh; ví dụ log, biên bản và file đối soát.
3. **Tái tạo:** tạo lại sau refresh từ script/fixture được quản lý; ví dụ bộ dữ liệu test chuẩn.
4. **Mask hoặc giả danh:** bảo toàn cấu trúc cần test nhưng loại bỏ hoặc thay dữ liệu định danh nhạy cảm.
5. **Loại bỏ có phê duyệt:** dữ liệu tạm không còn cần, đã hết thời hạn hoặc có yêu cầu xóa.

Không chọn “giữ tất cả” theo mặc định. Giữ dữ liệu không cần thiết làm tăng rủi ro bảo mật, chi phí lưu trữ và trách nhiệm quản lý. Không chọn “xóa tất cả” nếu chưa xác định nghĩa vụ lưu evidence, audit và retention.

## 4. Lập kế hoạch refresh và xin phê duyệt

Một refresh có kiểm soát cần được ghi thành **Refresh Request** hoặc change record. Hồ sơ tối thiểu:

| Trường | Nội dung |
|---|---|
| Refresh ID | Mã duy nhất, ví dụ REF-UAT-007. |
| Mục đích | Vì sao cần refresh, vòng test/phát hành nào phụ thuộc. |
| Môi trường nguồn/đích | Tên, URL/ID môi trường, owner, phân loại dữ liệu. |
| Phạm vi thay thế | Database, file storage, cấu hình, queue, log hay thành phần nào. |
| Nguồn snapshot | Mã backup/snapshot, ngày giờ, phiên bản ứng dụng và mốc dữ liệu. |
| Tài sản phải giữ | Evidence, defect, test data, cấu hình riêng và log cần archive. |
| Dữ liệu nhạy cảm | Loại dữ liệu, phương án masking, quyền truy cập và nơi lưu. |
| Tích hợp/tác vụ nền | Endpoint, queue, email, job, API, payment/bank gateway cần cô lập. |
| Thời gian gián đoạn | Cửa sổ refresh, người bị ảnh hưởng và lịch thông báo. |
| Người thực hiện/phê duyệt | Application owner, environment owner, data owner, security, QA/UAT owner theo phạm vi. |
| Phương án rollback | Snapshot đích trước refresh, tiêu chí dừng và cách khôi phục. |
| Tiêu chí hậu kiểm | Kiểm tra kỹ thuật, dữ liệu, phân quyền, tích hợp, evidence và xác nhận mở lại. |

### 4.1. Ai phải tham gia?

| Vai trò | Trách nhiệm |
|---|---|
| **Environment owner** | Chịu trách nhiệm môi trường đích, lịch refresh, khả năng truy cập và xác nhận sẵn sàng. |
| **Application/ERP owner** | Xác nhận phiên bản, module, cấu hình và quy trình khởi động hệ thống. |
| **Data owner/steward** | Phê duyệt nguồn dữ liệu, phạm vi dữ liệu cần giữ, masking và đối soát. |
| **Security/Privacy** | Đánh giá dữ liệu nhạy cảm, quyền truy cập, bí mật, vị trí lưu và phương án xóa. |
| **QA/UAT lead** | Bảo toàn test plan, evidence, defect, fixture và xác nhận môi trường có thể tiếp tục kiểm thử. |
| **Integration owner** | Cô lập endpoint, queue, job, webhook và kiểm soát gửi lặp. |
| **Operations/DBA/Platform** | Thực hiện backup, snapshot, restore, refresh và giám sát hạ tầng. |
| **Process owner** | Xác nhận tác động tới hoạt động nghiệp vụ và bằng chứng nghiệm thu khi cần. |
| **Project Manager/Change Authority** | Phê duyệt lịch, phụ thuộc, rủi ro và thay đổi theo thẩm quyền. |

Không phải mọi refresh nhỏ đều cần chữ ký của tất cả vai trò. Ma trận phê duyệt phải dựa trên loại dữ liệu, phạm vi thay thế và tác động. Tuy nhiên, nếu refresh có dữ liệu production hoặc làm mất evidence nghiệm thu, các chủ trách nhiệm tương ứng phải tham gia trước khi thực hiện.

### 4.2. Điều kiện không được bỏ qua

- Có backup/snapshot của **đích trước refresh** để hoàn nguyên nếu thao tác sai.
- Có snapshot nguồn được xác định rõ và đủ nhất quán.
- Đã xác nhận dữ liệu/evidence phải giữ và nơi lưu đã sẵn sàng.
- Đã đánh giá dữ liệu cá nhân, tài chính, bí mật và quyền được phép sao chép.
- Đã cô lập tích hợp và tác vụ nền có thể gây giao dịch thật.
- Đã có runbook, người trực, thời gian, tiêu chí dừng và rollback.
- Đã thông báo người dùng, đóng hoặc tạm dừng phiên test đang chạy.

## 5. Backup, snapshot và khả năng phục hồi

### 5.1. Backup nguồn và backup đích phục vụ hai mục đích khác nhau

| Bản sao | Mục đích | Khi nào tạo? |
|---|---|---|
| **Snapshot nguồn** | Xác định dữ liệu/cấu hình sẽ được dùng để tạo trạng thái mới cho đích. | Trước khi trích xuất hoặc clone nguồn. |
| **Backup đích trước refresh** | Khôi phục UAT/SIT về trạng thái trước khi bị ghi đè nếu cần. | Ngay trước thời điểm refresh, sau khi dừng hoạt động ghi. |
| **Archive evidence** | Bảo toàn kết quả kiểm thử, phê duyệt, log và tài liệu cần giữ độc lập. | Trước khi thay thế bất kỳ thành phần nào có thể chứa evidence. |
| **Snapshot sau refresh** | Tạo điểm khôi phục sạch sau khi đã hậu kiểm và mở môi trường. | Sau khi refresh, masking, cấu hình và smoke test đạt. |

Không xem snapshot nguồn là phương án rollback cho đích. Nếu nguồn có dữ liệu production còn đích có cấu hình và test data riêng, restore snapshot nguồn sẽ không đưa đích về trạng thái trước refresh. Cần backup đích riêng.

### 5.2. Tính nhất quán của bản backup

ERP thường lưu dữ liệu ở nhiều nơi: database, file/object storage, search index, message queue và dịch vụ ngoài. Backup database mà không có tệp đính kèm tương ứng có thể khiến chứng từ còn metadata nhưng không mở được file. Backup file riêng mà không đồng bộ mốc database có thể để lại tệp mồ côi hoặc tham chiếu sai.

Trước khi chấp nhận snapshot, xác minh thời điểm snapshot và phương thức tạo có bảo đảm nhất quán theo yêu cầu của nền tảng; database và file storage có cùng mốc hoặc có cơ chế xác định quan hệ phiên bản; giao dịch đang chạy, queue và job đã được xử lý; bản sao có checksum/manifest hoặc bằng chứng toàn vẹn phù hợp; khóa mã hóa, quyền truy cập và nơi lưu backup được quản lý riêng; có thể khôi phục và đăng nhập kiểm tra trên môi trường cô lập.

**Có file backup không đồng nghĩa có khả năng restore.** Với môi trường quan trọng, cần thử khôi phục theo lịch, đo thời gian và ghi kết quả. RPO (mức mất dữ liệu có thể chấp nhận) và RTO (thời gian khôi phục mục tiêu) cần được xác định theo mức quan trọng của môi trường và chính sách tổ chức; không tự gán một con số chung cho mọi ERP.

### 5.3. Lưu trữ và thời hạn

Backup, evidence và dữ liệu test có thể chịu các chính sách retention khác nhau. Xác định chủ sở hữu và mục đích lưu; thời hạn lưu theo chính sách dự án, kiểm toán, hợp đồng và yêu cầu pháp lý áp dụng; vị trí lưu, mã hóa, quyền đọc, khả năng tải và lịch sử truy cập; quy trình xóa an toàn sau khi hết hạn; cách giữ bằng chứng khi dự án đóng, môi trường bị hủy hoặc nhà cung cấp thay đổi.

Không lưu backup vô thời hạn chỉ vì chưa có người dọn. Ngược lại, không xóa evidence đang thuộc diện kiểm toán, tranh chấp, nghiệm thu hoặc yêu cầu lưu giữ.

## 6. Bảo vệ dữ liệu nhạy cảm khi refresh từ production

### 6.1. Đánh giá dữ liệu trước khi sao chép

Dữ liệu ERP có thể chứa tên, địa chỉ, số định danh, tài khoản ngân hàng, lương, giá mua, chiết khấu, hợp đồng, công nợ và thông tin khách hàng. Trước khi dùng bản production để refresh môi trường thấp:

1. Phân loại trường và đối tượng dữ liệu theo chính sách của tổ chức.
2. Xác định mục đích test nào thực sự cần dữ liệu gần thực tế.
3. Kiểm tra quyền và cơ sở cho phép sao chép sang môi trường đích.
4. Chọn phương án masking, giả danh, tổng hợp hoặc dùng dữ liệu tổng hợp.
5. Giới hạn người có thể truy cập dữ liệu nguồn và bản đã xử lý.
6. Xác nhận dữ liệu đã được xử lý trước khi mở môi trường cho người thử.

Nếu không cần dữ liệu production, ưu tiên fixture hoặc dữ liệu tổng hợp có cấu trúc và phân bố phù hợp. Dữ liệu tổng hợp cần được kiểm tra để không vô tình tái tạo thông tin có thể nhận diện người thật.

### 6.2. Masking và giả danh

| Phương pháp | Mục đích | Lưu ý |
|---|---|---|
| **Masking** | Thay hoặc che giá trị nhạy cảm trong bản sao test. | Đảm bảo không thể khôi phục giá trị gốc từ bản test nếu không có quyền/khóa được kiểm soát. |
| **Pseudonymization (giả danh)** | Thay định danh bằng mã giả nhưng vẫn giữ khả năng liên kết khi có khóa riêng. | Bản giả danh vẫn có thể là dữ liệu cá nhân nếu có thể liên kết lại; bảo vệ bảng ánh xạ riêng. |
| **Anonymization (ẩn danh)** | Loại bỏ khả năng nhận diện theo tiêu chuẩn áp dụng. | Cần đánh giá khả năng tái nhận diện từ các trường kết hợp, không chỉ xóa tên. |
| **Synthetic data** | Tạo dữ liệu giả phục vụ test. | Phải bảo đảm dữ liệu không chứa thông tin thật và vẫn đủ quan hệ nghiệp vụ. |

Ví dụ: thay tên khách hàng bằng tên giả nhất quán trong các chứng từ liên quan, thay số tài khoản bằng giá trị giả có định dạng hợp lệ cho kiểm thử giao diện, thay email thật bằng địa chỉ thuộc miền thử nghiệm. Không thay tất cả mã liên kết một cách ngẫu nhiên nếu test cần kiểm tra quan hệ PO–GR–Invoice.

Masking cần giữ **tính nhất quán tham chiếu**: cùng một khách hàng phải được thay bằng cùng một mã giả trên đơn hàng, hóa đơn và công nợ. Với trường số tiền, ngày hoặc địa chỉ, cần cân nhắc liệu việc biến đổi có làm hỏng phân bố và quy tắc cần kiểm thử. Nếu cần dữ liệu gần thực để kiểm tra hiệu năng, thực hiện trong môi trường được phê duyệt với kiểm soát truy cập phù hợp.

### 6.3. Không mang bí mật production sang môi trường thấp

Khi clone dữ liệu/config, có thể vô tình sao chép API token, password, certificate, private key, endpoint production của ngân hàng, hóa đơn điện tử, cổng thanh toán, email/SMS thật, webhook và lịch chạy tự động.

Sau refresh phải **thay secret bằng thông tin riêng cho môi trường**, tắt hoặc chuyển endpoint sang sandbox/mock, vô hiệu hóa gửi email/SMS ra ngoài và ngăn job tạo giao dịch thật. Không chỉ dựa vào việc đổi tên URL môi trường; cần thử một yêu cầu kiểm soát để chứng minh không thể gửi lệnh ra production.

## 7. Bảo toàn evidence và dữ liệu kiểm thử

### 7.1. Evidence cần lưu trước khi ghi đè

| Bằng chứng | Nội dung phải có | Vị trí bảo quản |
|---|---|---|
| Test execution | Test ID, version, run ID, người chạy, thời gian, môi trường và kết quả. | Test management/repository kiểm soát. |
| Screenshot/recording | Bước thực hiện, trạng thái, mã chứng từ; đã che dữ liệu nhạy cảm. | Evidence repository có quyền đọc và retention. |
| Báo cáo đối soát | Nguồn/đích, kỳ, bộ lọc, số lượng, giá trị, sai lệch và người xác nhận. | Kho hồ sơ dữ liệu/kiểm thử. |
| Defect log | ID, mức độ, cách tái hiện, liên kết test, trạng thái và owner. | Công cụ quản lý lỗi chính thức. |
| Approval/sign-off | Người phê duyệt, phạm vi, phiên bản, ngày và điều kiện. | Kho tài liệu có kiểm soát. |
| Audit/security log | Hoạt động cần truy vết theo chính sách. | Hệ thống log tập trung hoặc archive được bảo vệ. |
| Environment manifest | ERP release, app, config, DB snapshot ID, endpoint mode và thời điểm refresh. | Hồ sơ phát hành/môi trường. |

Evidence nên có mã duy nhất và liên kết đến test case, yêu cầu, defect hoặc quyết định. Nếu file evidence được xuất, có thể lưu checksum để phát hiện thay đổi; checksum không thay thế việc xác minh nội dung và thẩm quyền phê duyệt.

### 7.2. Bảo toàn dữ liệu test cần tái sử dụng

Không phải dữ liệu test nào cũng cần giữ nguyên database. Hãy xác định cách tái tạo: bộ dữ liệu chuẩn được lưu dưới dạng fixture hoặc script có version; danh mục mã test, quan hệ cha–con và điều kiện đầu kỳ được ghi trong test data catalog; test account được cấp lại theo ma trận vai trò, không sao chép mật khẩu cũ; test case có bước cleanup/reset và expected result; dữ liệu regression được nạp bằng script lặp lại được.

Nếu dữ liệu test phụ thuộc vào số chứng từ tự tăng, timestamp hoặc trạng thái tích lũy, cần xác định cách khởi tạo và cách so kết quả để test có thể chạy lại mà không dựa vào một database duy nhất.

### 7.3. Khi nào phải giữ nguyên snapshot cũ?

Giữ một snapshot độc lập khi cần tái hiện defect chỉ xuất hiện trong dữ liệu hoặc trạng thái cụ thể; đang điều tra sai lệch số dư, giao dịch trùng hoặc vấn đề audit; UAT đã ký nhận và cần lưu bằng chứng gắn với đúng dữ liệu/phiên bản tại thời điểm ký; cần so sánh trước–sau một lần refresh hoặc nâng cấp; hoặc có yêu cầu lưu giữ đã được xác nhận.

Snapshot phải được gắn nhãn, quyền truy cập và thời hạn lưu; không mở như môi trường test dùng chung. Khi có dữ liệu nhạy cảm, áp dụng bảo vệ tương ứng.

## 8. Quy trình refresh chuẩn

### Giai đoạn A – Chuẩn bị và phê duyệt

1. Tạo Refresh Request và nêu mục đích, nguồn, đích, phạm vi thay thế.
2. Xác định người dùng, phiên test, job và tích hợp bị ảnh hưởng; thông báo thời gian dừng.
3. Lập preservation inventory và xác định evidence cần export, dữ liệu cần giữ/tái tạo/loại bỏ.
4. Đánh giá phân loại dữ liệu, quyền sao chép, masking và nơi lưu.
5. Chốt snapshot nguồn, backup đích, tiêu chí rollback và người phê duyệt.
6. Kiểm tra runbook, quyền thao tác, thời gian và kênh liên lạc sự cố.

### Giai đoạn B – Đóng băng và bảo toàn

1. Tạm dừng phiên UAT/SIT và yêu cầu người dùng đăng xuất theo thông báo.
2. Dừng scheduler, worker, queue consumer, webhook và tích hợp có thể tạo giao dịch ngoài ý muốn.
3. Hoàn tất hoặc ghi nhận trạng thái giao dịch đang chạy; không xóa queue chưa phân loại.
4. Export evidence, defect, approval, log và dữ liệu test cần giữ.
5. Tạo backup/snapshot của môi trường đích và xác nhận có thể truy cập bản sao.
6. Tạo hoặc xác minh snapshot nguồn nhất quán; ghi manifest, thời điểm và phiên bản.

### Giai đoạn C – Thực hiện refresh

1. Xác nhận đúng đích bằng environment ID, URL, tên và owner; dùng bước xác nhận độc lập nếu thao tác có nguy cơ ghi đè.
2. Thực hiện clone/restore/refresh theo runbook đã được duyệt.
3. Kiểm tra database và file/object storage cùng mốc; ghi log thao tác và kết quả.
4. Áp dụng masking hoặc dữ liệu tổng hợp theo kế hoạch trước khi mở truy cập người dùng.
5. Thay secret, endpoint, tài khoản dịch vụ và thông tin tích hợp bằng giá trị riêng của đích.
6. Áp lại cấu hình đích đã được quản lý; không ghi đè cấu hình môi trường bằng giá trị production.

### Giai đoạn D – Hậu kiểm và mở lại

1. Kiểm tra phiên bản ERP, module/add-on, schema và manifest.
2. Kiểm tra số dòng, tổng kiểm soát và quan hệ dữ liệu trọng yếu.
3. Kiểm tra file đính kèm, ảnh, báo cáo và quyền truy cập.
4. Kiểm tra masking và xác nhận không còn endpoint/secret production.
5. Kiểm tra job, queue, webhook và email vẫn ở trạng thái an toàn.
6. Chạy smoke test, luồng đăng nhập và một số giao dịch test có kiểm soát.
7. Xác nhận evidence cũ vẫn truy cập được, test fixture được nạp lại và defect liên kết đúng.
8. Environment owner và QA/UAT lead xác nhận điều kiện mở lại; thông báo phiên bản/snapshot mới.
9. Tạo snapshot sau refresh nếu môi trường đã đạt, cập nhật hồ sơ và theo dõi sau mở.

~~~mermaid
flowchart TD
    A["Yêu cầu refresh"] --> B["Đánh giá nguồn, đích, dữ liệu và tác động"]
    B --> C{"Đã phê duyệt và đủ backup/evidence?"}
    C -->|Chưa| X["Dừng, bổ sung điều kiện"]
    C -->|Đủ| D["Đóng băng người dùng, job và tích hợp"]
    D --> E["Archive evidence + backup đích + snapshot nguồn"]
    E --> F["Refresh/restore/clone theo runbook"]
    F --> G["Mask dữ liệu và áp cấu hình đích"]
    G --> H["Hậu kiểm kỹ thuật, dữ liệu, bảo mật và smoke test"]
    H --> I{"Đạt tiêu chí mở lại?"}
    I -->|Không| R["Rollback hoặc xử lý theo incident"]
    I -->|Có| J["Ký xác nhận, snapshot mới và mở môi trường"]
~~~

## 9. Runbook chi tiết và các điểm dừng

Một runbook nên có các cột **bước, người thực hiện, đầu vào, hành động, kết quả mong đợi, bằng chứng, điểm dừng và phương án xử lý**. Mẫu:

| Bước | Hành động | Kết quả cần có | Điểm dừng |
|---|---|---|---|
| 1 | Đối chiếu Refresh ID, nguồn, đích và phê duyệt. | Đúng môi trường, đúng phạm vi và đúng cửa sổ. | Sai environment ID hoặc thiếu phê duyệt: dừng. |
| 2 | Thông báo và đóng phiên test. | Không còn người dùng ghi dữ liệu; phiên chạy đã kết thúc/được ghi nhận. | Còn giao dịch quan trọng đang chạy: dừng để xử lý. |
| 3 | Dừng tích hợp và scheduler. | Không phát sinh giao dịch thật hoặc gửi lặp. | Không xác định được job/endpoint: dừng. |
| 4 | Xuất evidence và dữ liệu phải giữ. | File mở được, có manifest/hash khi phù hợp và quyền đúng. | Evidence trọng yếu thiếu: không ghi đè. |
| 5 | Backup đích và snapshot nguồn. | Bản sao có ID, thời điểm, dung lượng/trạng thái và khả năng restore. | Backup lỗi hoặc chưa kiểm chứng: dừng. |
| 6 | Refresh dữ liệu và tệp. | Database/file storage nhất quán, log không có lỗi chưa xử lý. | Sai nguồn/đích, lỗi restore hoặc lệch tệp: dừng và đánh giá rollback. |
| 7 | Mask dữ liệu, thay secret và cấu hình endpoint. | Không còn dữ liệu/credential production ngoài phạm vi được duyệt. | Phát hiện thông tin thật hoặc endpoint thật: cô lập môi trường. |
| 8 | Áp cấu hình riêng của đích. | Role, company, warehouse, workflow, URL và job đúng baseline. | Cấu hình chưa được duyệt: không mở người dùng. |
| 9 | Chạy hậu kiểm và smoke test. | Các kiểm tra bắt buộc đạt, issue còn lại được phân loại. | Sai số liệu trọng yếu, quyền hoặc bảo mật: không mở. |
| 10 | Ký xác nhận và thông báo. | Evidence refresh, manifest và owner sign-off được lưu. | Chưa có xác nhận: giữ môi trường ở trạng thái hạn chế. |

### 9.1. Mẫu manifest refresh

~~~yaml
refresh_id: REF-UAT-007
target_environment: UAT-ERP-01
source_environment: PREPROD-SNAPSHOT-2026-06-15
requested_by: project-data-lead
approved_by: environment-owner-and-data-owner
refresh_window: "<thời gian đã được phê duyệt, kèm múi giờ>"
erp_release: "<phiên bản thực tế>"
database_snapshot_id: "<snapshot ID>"
file_store_snapshot_id: "<snapshot ID hoặc n/a có lý do>"
target_backup_id: "<backup của UAT trước refresh>"
preservation_archive: "<mã kho evidence và manifest>"
masking_profile: "<phiên bản quy tắc masking>"
target_configuration_baseline: "<mã baseline cấu hình UAT>"
integration_mode: sandbox
outbound_jobs: disabled
post_refresh_status: pending-validation
~~~

Các giá trị trong dấu ngoặc nhọn là chỗ điền, không phải dữ kiện thật. Không đưa password, token, private key hoặc thông tin nhạy cảm vào manifest. Người thực hiện phải ghi ID snapshot thực tế và kết quả kiểm tra, không chỉ ghi “backup thành công”.

## 10. Hậu kiểm dữ liệu và cấu hình sau refresh

### 10.1. Kiểm tra tính toàn vẹn dữ liệu

Chọn các đối tượng trọng yếu theo môi trường và mục đích: số công ty/pháp nhân, kho, tài khoản và kỳ kế toán; số dòng khách hàng, nhà cung cấp, hàng hóa và danh mục tham chiếu; số chứng từ theo trạng thái, ngày và nguồn; tổng tồn theo mã hàng–kho–vị trí–lô; tổng công nợ và số dư sổ cái nếu có; quan hệ PO–GR–Invoice và đơn bán–giao hàng–hóa đơn; tệp đính kèm, metadata và khả năng mở tài liệu.

Đối với snapshot đã masking, không so giá trị nhạy cảm gốc với bản test như thể chúng phải bằng nhau. Thay vào đó, kiểm tra **số lượng, cấu trúc, quan hệ, quy tắc biến đổi và tính nhất quán** theo thiết kế masking.

### 10.2. Kiểm tra cấu hình riêng của môi trường đích

| Thành phần | Kiểm tra |
|---|---|
| Company/entity | Chỉ có phạm vi pháp nhân được phép cho môi trường test. |
| Kho/vị trí | Mã và quyền truy cập đúng; không dùng nhầm kho production. |
| Role/user | Tài khoản thử và vai trò được cấp theo ma trận; người không có quyền bị chặn. |
| Workflow | Tuyến phê duyệt, điều kiện trạng thái và thông báo phù hợp UAT. |
| Kế toán/thuế | Cấu hình test được xác nhận; không gửi chứng từ thật tới cơ quan/đối tác. |
| Endpoint/API | Tất cả kết nối ngoài dùng sandbox/mock hoặc bị vô hiệu hóa. |
| Email/SMS | Chuyển sang sink/mailbox test hoặc tắt gửi ra ngoài. |
| Job/queue | Không tự chạy thanh toán, gửi hóa đơn, đồng bộ hoặc nhắc nợ thật. |
| Secret/certificate | Dùng secret riêng môi trường; quyền và thời hạn được kiểm soát. |
| Logging/monitoring | Log ghi đúng environment ID, không đẩy dữ liệu nhạy cảm không cần thiết. |

### 10.3. Smoke test sau refresh

Smoke test xác nhận các chức năng cơ bản hoạt động sau khi môi trường được làm mới. Một bộ tối thiểu có thể gồm:

1. Đăng nhập bằng tài khoản test và kiểm tra phạm vi company/role.
2. Mở một chứng từ mẫu và file đính kèm.
3. Tạo một giao dịch test nhỏ trong phạm vi sandbox, kiểm tra trạng thái và log.
4. Chạy một báo cáo trọng yếu và xác nhận bộ lọc/kỳ đúng.
5. Kiểm tra API mock hoặc luồng tích hợp thử, xác nhận gửi lặp không tạo giao dịch kép.
6. Xác nhận không gửi email/SMS hoặc giao dịch đến endpoint production.
7. Kiểm tra quyền người dùng không được phép truy cập dữ liệu ngoài phạm vi.

Smoke test không thay SIT/UAT đầy đủ. Nếu thay đổi phiên bản hoặc cấu hình ảnh hưởng sâu đến chức năng, cần chạy regression test theo phạm vi tác động.

## 11. Khi refresh thất bại: rollback, phục hồi và xử lý sự cố

Không phải mọi lỗi đều cần rollback toàn bộ. Cần phân loại:

| Sự cố | Hành động ban đầu | Quyết định tiếp theo |
|---|---|---|
| Refresh sai environment ID | Dừng ngay, cô lập môi trường, không tiếp tục thao tác ghi. | Kiểm tra phạm vi ảnh hưởng và khôi phục theo backup đã phê duyệt. |
| Database restore lỗi | Giữ log và snapshot; không mở người dùng. | Thử lại theo runbook hoặc khôi phục đích từ backup trước refresh. |
| Database và file storage lệch mốc | Không chạy nghiệp vụ; bảo toàn các bản sao và log. | Khôi phục cặp snapshot nhất quán hoặc tái tạo tệp theo manifest. |
| Masking chưa hoàn tất | Cô lập môi trường, thu hồi quyền truy cập. | Chạy lại masking đã duyệt và kiểm tra độc lập trước mở. |
| Endpoint production còn bật | Tắt outbound, revoke/rotate secret nếu cần. | Kiểm tra log xem có giao dịch nào đã gửi; xử lý incident theo quy trình. |
| Evidence không mở được | Không xóa bản gốc; giữ các bản sao và checksum. | Khôi phục từ kho archive hoặc bản sao độc lập; kiểm tra quyền và định dạng. |
| Cấu hình đích bị ghi đè | Không tự chỉnh không có kiểm soát. | Áp lại configuration baseline đã duyệt và chạy smoke/regression. |
| Smoke test thất bại | Giữ môi trường ở trạng thái hạn chế. | Phân loại defect, đánh giá rollback hoặc sửa và xác minh lại. |

### 11.1. Điều kiện rollback

Quyết định rollback nên dựa trên tiêu chí đã xác định trước, chẳng hạn:

- Không thể khôi phục dữ liệu hoặc tệp cần thiết.
- Dữ liệu quan trọng không toàn vẹn hoặc quan hệ chứng từ bị sai.
- Dữ liệu nhạy cảm chưa được bảo vệ.
- Endpoint production hoặc job có nguy cơ gây giao dịch thật.
- Quyền truy cập bị mở rộng ngoài phạm vi hoặc không thể kiểm soát.
- Cấu hình/phiên bản không tương thích và không thể khắc phục trong cửa sổ được duyệt.

Rollback có thể khôi phục đích về backup trước refresh, nhưng cần xác định **các thay đổi phát sinh trong thời gian refresh** có cần giữ không. Không khôi phục mù quáng rồi xóa bằng chứng sự cố; giữ log, Refresh Request, snapshot, quyết định và kết quả phục hồi.

### 11.2. Xác nhận sau rollback

- Môi trường đã trở về đúng trạng thái và version trước refresh.
- Người dùng và tích hợp được mở lại theo phê duyệt.
- Dữ liệu/evidence phát sinh trong quá trình thử đã được đánh giá, lưu hoặc loại bỏ đúng quy trình.
- Nguyên nhân lỗi và hành động phòng ngừa đã được ghi nhận.
- Lịch refresh mới chỉ được lên sau khi điều kiện chặn đã được xử lý.

## 12. Tình huống thực hành: refresh UAT trước vòng regression

Một dự án ERP thương mại đã hoàn tất UAT vòng 1 cho mua hàng, kho và công nợ. Nhóm cần làm mới UAT để lấy snapshot PRE-PROD mới, sau đó chạy regression cho bản phát hành kế tiếp. UAT hiện có:

- 12 test execution đã hoàn tất; trong đó 9 đạt và 3 không đạt.
- 3 defect đang mở, có mã liên kết đến test case.
- 2 biên bản xác nhận quy trình đã ký.
- Một bộ dữ liệu test gồm PO, GR, hóa đơn và tồn theo lô được key user tạo thủ công.
- Một số ảnh chụp và báo cáo đối soát đang nằm trong thư mục của máy chủ UAT.
- Một job gửi email và một webhook tích hợp đang được bật trong môi trường.

Snapshot PRE-PROD dự kiến chứa dữ liệu gần production. Dự án đã có chính sách yêu cầu masking dữ liệu cá nhân và không cho phép UAT gửi giao dịch đến endpoint thật.

### 12.1. Yêu cầu

1. Chỉ ra những tài sản phải bảo toàn trước khi refresh và nơi nên lưu.
2. Nêu các điều kiện phải kiểm tra trước khi dùng snapshot PRE-PROD.
3. Lập thứ tự hành động để dừng email/webhook và tránh giao dịch thật.
4. Xác định các kiểm tra hậu refresh trước khi mở UAT cho key user.
5. Nếu phát hiện một ảnh evidence bị mất sau refresh, nhóm nên xử lý thế nào?

### 12.2. Hướng tự đối chiếu

| Tài sản | Cách xử lý phù hợp |
|---|---|
| 12 test execution | Xuất test ID, run ID, kết quả, người chạy, thời gian và environment manifest sang kho test/evidence. |
| 3 defect đang mở | Giữ trong công cụ quản lý lỗi chính thức; kiểm tra liên kết tới test và trạng thái. |
| 2 biên bản đã ký | Lưu bản ký và metadata phiên bản ở kho tài liệu kiểm soát. |
| Dữ liệu test tạo thủ công | Xuất hoặc mô tả fixture, seed script, khóa liên kết và expected result; nếu không thể tái tạo, snapshot riêng được phê duyệt. |
| Ảnh và báo cáo trên máy UAT | Archive trước refresh; kiểm tra mở được, quyền và liên kết tới test. |
| Email/webhook | Dừng job/consumer, chuyển endpoint sang sink/mock hoặc vô hiệu hóa; thay secret và kiểm tra outbound trước khi mở. |

Snapshot PRE-PROD chỉ được dùng sau khi đã xác minh nguồn, mốc, quyền sao chép và quy trình masking. Sau refresh, kiểm tra dữ liệu đã mask, database và tệp đính kèm đồng bộ, cấu hình UAT được áp lại, người dùng có đúng quyền, endpoint thật bị cô lập, job an toàn và smoke test đạt.

Nếu một ảnh evidence bị mất, **không dựng ảnh mới rồi coi là bằng chứng gốc**. Truy tìm archive, backup và bản sao độc lập; ghi nhận sự cố, đánh giá ảnh có thể tái tạo từ log/báo cáo gốc hay không. Nếu không thể phục hồi, ghi thiếu evidence và xin người có thẩm quyền đánh giá mức ảnh hưởng tới kết luận UAT. Không tự chuyển trạng thái test sang đạt.

## 13. Checklist trước, trong và sau refresh

### Trước refresh

- [ ] Có Refresh ID, mục đích, nguồn, đích, phạm vi thay thế và cửa sổ được phê duyệt.
- [ ] Đã xác định người dùng, phiên test, tác vụ nền và tích hợp bị ảnh hưởng.
- [ ] Đã lập preservation inventory cho dữ liệu, evidence, file, log, defect và cấu hình.
- [ ] Đã xác nhận quyền sử dụng snapshot nguồn và phương án masking.
- [ ] Đã xuất evidence cần giữ ra kho độc lập và kiểm tra mở được.
- [ ] Đã tạo backup đích trước refresh và xác minh khả năng khôi phục.
- [ ] Đã có snapshot nguồn nhất quán cùng manifest và phiên bản.
- [ ] Đã có runbook, rollback criteria, người trực và thông báo.

### Trong refresh

- [ ] Đúng environment ID, nguồn, đích và snapshot.
- [ ] Người dùng đã dừng ghi; job, queue, webhook và tích hợp đã được xử lý.
- [ ] Không có thao tác ngoài runbook; lỗi và thời điểm được ghi lại.
- [ ] Database và file/object storage được xử lý cùng mốc.
- [ ] Masking, thay secret và cô lập endpoint được thực hiện trước khi mở truy cập.
- [ ] Cấu hình riêng của môi trường đích được áp lại từ baseline có hiệu lực.

### Sau refresh

- [ ] Phiên bản ERP, module, app và cấu hình khớp manifest.
- [ ] Dữ liệu, số dòng, quan hệ và tệp đính kèm đạt kiểm tra.
- [ ] Dữ liệu nhạy cảm được bảo vệ; không còn secret hoặc endpoint production ngoài ý muốn.
- [ ] Role, company, kho, workflow và quyền được kiểm tra.
- [ ] Job, queue, email, webhook và tích hợp ở chế độ an toàn.
- [ ] Smoke test đạt; regression bổ sung được xác định nếu có thay đổi liên quan.
- [ ] Evidence, defect và biên bản trước refresh vẫn truy cập được.
- [ ] Environment owner và QA/UAT lead ký xác nhận mở lại.
- [ ] Manifest, log, backup ID, kết quả và snapshot sau refresh được lưu.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ backup database | Mất file đính kèm, log hoặc quan hệ với object storage. | Xác định toàn bộ thành phần dữ liệu và snapshot đồng bộ. |
| Chỉ backup nguồn, không backup đích | Không thể trở về trạng thái UAT trước refresh. | Tạo và kiểm tra backup đích riêng. |
| Không archive evidence | Mất kết quả UAT, chữ ký và bằng chứng nghiệm thu. | Export sang kho độc lập trước khi ghi đè. |
| Clone nguyên dữ liệu production vào UAT | Lộ dữ liệu cá nhân, tài chính và bí mật. | Phân loại, masking/giả danh hoặc dữ liệu tổng hợp được duyệt. |
| Giữ nguyên secret và endpoint production | UAT có thể gửi email, hóa đơn, thanh toán hoặc giao dịch thật. | Cô lập outbound, thay secret và kiểm tra endpoint. |
| Mở UAT ngay sau khi restore | Người dùng làm việc trên cấu hình sai hoặc dữ liệu chưa kiểm tra. | Hậu kiểm, smoke test và ký mở lại. |
| Refresh khi đang chạy test | Test result không nhất quán, giao dịch dở dang. | Đóng băng, ghi trạng thái và lên lịch. |
| Không lưu manifest | Không biết snapshot, version và cấu hình nào đã tạo môi trường. | Ghi Refresh ID và manifest đầy đủ. |
| Tái tạo evidence từ trí nhớ | Bằng chứng không phản ánh lần chạy gốc. | Khôi phục archive/log; ghi rõ evidence bị thiếu nếu không thể phục hồi. |
| Xóa backup không theo retention | Mất khả năng điều tra hoặc vi phạm nghĩa vụ lưu giữ. | Áp dụng retention và phê duyệt xóa. |

## 15. Bàn giao và quản trị vòng đời môi trường

Refresh không kết thúc khi database đã mở. Hồ sơ cần được bàn giao để các nhóm biết môi trường đang ở trạng thái nào:

- Refresh ID và mục đích.
- Môi trường nguồn/đích, snapshot ID, thời điểm và ERP release.
- Danh sách tài sản đã archive, nơi lưu, retention và người sở hữu.
- Masking profile và xác nhận kiểm tra dữ liệu.
- Cấu hình riêng của đích, endpoint mode, secret rotation và job state.
- Kết quả hậu kiểm, smoke test, defect và ngoại lệ còn mở.
- Backup trước refresh, snapshot sau refresh và phương án phục hồi.
- Người phê duyệt, người thực hiện và xác nhận mở lại.

### 15.1. Nhịp refresh và nguyên tắc sử dụng

Tần suất refresh phụ thuộc tiến độ kiểm thử, mức thay đổi dữ liệu nguồn và chi phí bảo toàn. Không refresh chỉ vì “đã lâu chưa làm mới”. Nên lên lịch theo các mốc: trước một vòng UAT mới khi bộ dữ liệu nguồn cần cập nhật; trước regression sau nâng cấp lớn hoặc thay đổi cấu hình có ảnh hưởng; trước diễn tập cutover khi cần dữ liệu và cấu hình đại diện; hoặc sau khi môi trường bị lỗi hay dữ liệu test không còn tin cậy.

Trong thời gian kiểm thử quan trọng, giữ ổn định môi trường để các kết quả có thể tái lập. Mọi refresh giữa vòng test phải được thông báo và đánh giá tác động đến kết quả đang thu thập.

### 15.2. Chỉ số theo dõi chất lượng refresh

| Chỉ số | Cách đo gợi ý | Mục đích |
|---|---|---|
| Tỷ lệ refresh thành công | Số refresh qua hậu kiểm / tổng refresh. | Theo dõi độ ổn định quy trình. |
| Thời gian refresh | Từ lúc đóng băng đến khi được ký mở lại. | Lập lịch và đánh giá gián đoạn. |
| Tỷ lệ evidence bảo toàn | Bằng chứng bắt buộc còn truy cập được / tổng bằng chứng bắt buộc. | Đo nguy cơ mất bằng chứng. |
| Tỷ lệ hậu kiểm đạt lần đầu | Số kiểm tra đạt lần đầu / tổng kiểm tra. | Phát hiện lỗi trong runbook hoặc masking/config. |
| Sự cố outbound | Số lần môi trường thấp gửi tới endpoint production. | Chỉ số rủi ro cần kiểm soát chặt. |
| Khả năng restore | Số lần thử khôi phục thành công / số lần diễn tập. | Chứng minh backup có thể sử dụng. |

Đặt ngưỡng theo mức độ quan trọng. Một lần refresh mất evidence nghiệm thu hoặc để UAT gửi giao dịch thật cần được điều tra như sự cố nghiêm trọng, ngay cả khi thời gian refresh trung bình vẫn đạt.

**Đầu ra cần đạt:** một quy trình refresh có phê duyệt, preservation inventory, backup nguồn và đích, archive evidence, masking, cô lập tích hợp, runbook, tiêu chí rollback, hậu kiểm và xác nhận mở lại. Nhờ đó, nhóm ERP có thể làm mới môi trường để tiếp tục cấu hình, kiểm thử và phát hành mà vẫn giữ được dữ liệu, bằng chứng và khả năng truy vết cần thiết.
