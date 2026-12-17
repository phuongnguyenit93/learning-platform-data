# Kế hoạch cấp môi trường phù hợp tiến độ các nhóm

## 1. Vì sao phải lập kế hoạch môi trường theo tiến độ triển khai?

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*), thiết kế, cấu hình đến tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống (*cutover*), nghiệm thu và hỗ trợ vận hành. Các workstream nghiệp vụ, kỹ thuật, dữ liệu, tích hợp, kiểm thử, đào tạo và vận hành thường làm việc đồng thời. Mỗi nhóm cần một môi trường có cấu hình, dữ liệu, phiên bản và quyền truy cập phù hợp với công việc tại thời điểm đó.

**Kế hoạch cấp môi trường** là kế hoạch xác định cần những môi trường ERP nào, dùng cho mục đích gì, khi nào phải sẵn sàng, ai sở hữu, cần cấu hình và dữ liệu ra sao, nhóm nào được sử dụng, khi nào được refresh hoặc triển khai phiên bản mới, và điều kiện bàn giao/thu hồi là gì.

Nếu môi trường được cấp quá muộn, nhóm cấu hình phải chờ, nhóm tích hợp không thể kiểm thử, UAT bị dồn lịch và cutover rehearsal không có đủ thời gian. Nếu cấp quá sớm nhưng không quản lý phiên bản, quyền và dữ liệu, các nhóm có thể kiểm thử trên cấu hình không ổn định, dùng nhầm endpoint hoặc ghi đè kết quả của nhau. Nhiều môi trường nhưng không có kế hoạch sử dụng cũng làm tăng chi phí license, hạ tầng, quản trị và bảo trì.

Kế hoạch tốt phải kết nối ba lịch:

1. **Lịch dự án/workstream:** thiết kế, cấu hình, SIT, migration rehearsal, UAT, đào tạo, cutover và hypercare.
2. **Lịch môi trường:** yêu cầu cấp mới, cấu hình, tích hợp, nạp dữ liệu, refresh, khóa thay đổi, nâng cấp và bảo trì.
3. **Lịch phát hành:** build, kiểm thử, phê duyệt, triển khai phiên bản, rollback và xác nhận sau phát hành.

Không thể chỉ ghi “môi trường UAT sẵn sàng vào đầu tháng”. Cần xác định phiên bản nào, dữ liệu nào, tích hợp nào, quyền nào, nhóm nào được dùng và bằng chứng nào chứng minh sẵn sàng.

## 2. Xác định danh mục môi trường và mục đích sử dụng

Tên và số lượng môi trường phụ thuộc kiến trúc ERP, mô hình SaaS/on-premises/hybrid, license, chính sách bảo mật và năng lực hạ tầng. Các tên dưới đây là mô hình tham khảo; doanh nghiệp có thể gộp hoặc tách môi trường nhưng phải giữ rõ mục đích và kiểm soát.

| Môi trường | Mục đích chính | Nhóm sử dụng điển hình | Nguyên tắc quản lý |
|---|---|---|---|
| **DEV/CONFIG** | Cấu hình, phát triển extension, unit test và thử nghiệm kỹ thuật. | Đối tác triển khai, cấu hình viên, developer, solution architect. | Có thể thay đổi thường xuyên; quản lý branch/package, quyền phát triển và dữ liệu thử. |
| **SIT** | Kiểm thử tích hợp giữa phân hệ ERP và hệ thống ngoài. | Nhóm tích hợp, QA, chuyên gia dữ liệu và đại diện nghiệp vụ. | Giữ phiên bản build và endpoint ổn định trong từng đợt kiểm thử; quản lý test data và log. |
| **UAT** | Người dùng nghiệp vụ xác nhận quy trình, quyền, báo cáo và kết quả. | Key user, process owner, UAT lead, QA hỗ trợ. | Chỉ đưa build đã qua kiểm tra cần thiết; hạn chế thay đổi giữa một chu kỳ UAT. |
| **PRE-PROD/STAGING** | Diễn tập triển khai gần với sản xuất, kiểm tra cutover, hiệu năng, cấu hình và rollback. | Release manager, IT vận hành, đối tác và người phê duyệt. | Mức tương đồng với PROD theo yêu cầu; quyền và thay đổi được kiểm soát chặt. |
| **PROD** | Xử lý giao dịch thật và vận hành doanh nghiệp. | Người dùng sản xuất, IT vận hành và nhóm hỗ trợ được cấp quyền. | Có change control, giám sát, backup/restore, phân quyền và quy trình sự cố. |
| **TRAINING** | Đào tạo theo vai trò, mô phỏng quy trình và thực hành. | Người dùng, key user, đội đào tạo. | Dữ liệu mô phỏng hoặc đã được bảo vệ; refresh theo lịch lớp và tránh ảnh hưởng UAT. |
| **SANDBOX/POC** | Thử tính năng, đánh giá giải pháp, kiểm chứng ý tưởng hoặc đào tạo đối tác. | Kiến trúc sư, chuyên gia giải pháp, nhóm nghiên cứu. | Không dùng làm nguồn chuẩn cho nghiệm thu hoặc vận hành; thời hạn tồn tại rõ ràng. |

Một môi trường có thể phục vụ nhiều mục đích nếu công nghệ cho phép và kiểm soát được xung đột. Tuy nhiên, **không nên để UAT và DEV cùng thay đổi tùy ý trên một tenant** nếu điều đó làm kết quả kiểm thử không thể tái lập.

### 2.1. Phân biệt môi trường với hệ thống/tenant và dữ liệu

- **Môi trường** là tập hợp hạ tầng, ứng dụng, cấu hình, kết nối và kiểm soát được vận hành cho một mục đích.
- **Tenant/instance** là đơn vị triển khai logic hoặc vật lý theo kiến trúc của sản phẩm; một môi trường có thể gồm một hoặc nhiều tenant/instance.
- **Client/company code/legal entity** là phạm vi tổ chức hoặc dữ liệu bên trong ERP, không đồng nghĩa với môi trường riêng.
- **Bộ dữ liệu** là dữ liệu master, giao dịch, dữ liệu thử hoặc dữ liệu đã được ẩn danh được nạp vào môi trường.

Không mặc định mỗi pháp nhân cần một môi trường riêng. Quyết định tách môi trường phải dựa trên yêu cầu cô lập dữ liệu, tuân thủ, kiểm thử, lịch triển khai, hiệu năng, license và chi phí vận hành.

## 3. Thu thập nhu cầu môi trường từ các workstream

Mỗi nhóm cần cung cấp nhu cầu theo **công việc và thời điểm**, không chỉ tên môi trường mong muốn. PMO hoặc environment manager tổng hợp thành một danh mục yêu cầu thống nhất.

### 3.1. Câu hỏi cần trả lời khi yêu cầu cấp môi trường

| Nhóm thông tin | Câu hỏi |
|---|---|
| Mục đích | Môi trường dùng cho cấu hình, SIT, UAT, đào tạo, diễn tập hay vận hành? |
| Thời gian | Cần từ ngày nào đến ngày nào? Có mốc bắt đầu, kết thúc và khoảng dự phòng không? |
| Phiên bản | Cần release/build, cấu hình, extension và schema nào? |
| Phạm vi nghiệp vụ | Phân hệ, pháp nhân, kho, quy trình, vai trò và kịch bản nào sẽ chạy? |
| Tích hợp | Cần endpoint, API, chứng thư, VPN, tài khoản dịch vụ, hệ thống sandbox hay batch schedule nào? |
| Dữ liệu | Cần dữ liệu mẫu, dữ liệu migration thử, dữ liệu masked hay dữ liệu giả lập? Dung lượng và thời điểm snapshot? |
| Tải | Bao nhiêu người dùng đồng thời, giao dịch/giờ, batch, dung lượng lưu trữ và thời gian đáp ứng cần kiểm tra? |
| Truy cập | Ai được cấp quyền, vai trò nào, cần thời hạn bao lâu và ai phê duyệt? |
| Phụ thuộc | Môi trường cần kết quả từ nhóm nào, license nào, mạng hoặc dịch vụ bên ngoài nào? |
| Bàn giao | Ai xác nhận môi trường sẵn sàng và bằng chứng nào được lưu? |

### 3.2. Ánh xạ nhu cầu theo từng workstream

| Workstream | Nhu cầu môi trường điển hình | Điểm cần đồng bộ |
|---|---|---|
| Nghiệp vụ/thiết kế | Sandbox hoặc DEV để trình diễn quy trình, thử business rule. | Phiên bản thiết kế, dữ liệu mẫu, người duyệt và lịch workshop. |
| Cấu hình/phát triển | DEV/CONFIG để tạo cấu hình, extension, báo cáo và unit test. | Branch/package, quyền phát triển, lịch merge và baseline cấu hình. |
| Tích hợp | DEV/SIT và sandbox của hệ thống ngoài. | Endpoint, chứng thư, mapping, dữ liệu, lịch batch và người hỗ trợ. |
| Migration/data | DEV/SIT/UAT hoặc môi trường migration chuyên dụng. | Snapshot nguồn, mapping, công cụ tải, dung lượng, đối soát và thời điểm freeze. |
| QA/SIT | SIT ổn định theo build và bộ test. | Release candidate, test data, lịch deploy, defect retest và regression. |
| Nghiệp vụ/UAT | UAT với vai trò và dữ liệu đại diện. | Kịch bản, người dùng, đào tạo, tiêu chí nghiệm thu và change freeze. |
| Đào tạo/change | TRAINING hoặc tenant đào tạo riêng. | Lịch lớp, dữ liệu mô phỏng, tài khoản theo vai trò và lịch refresh. |
| Cutover/release | PRE-PROD/STAGING và PROD. | Diễn tập, backup, rollback, cửa sổ triển khai, quyền khẩn cấp và phê duyệt. |
| Vận hành | PROD và môi trường hỗ trợ phù hợp. | Monitoring, backup/restore, incident, patch, capacity và SLA. |

### 3.3. Lập ma trận môi trường – workstream – mốc

Một ma trận cấp chương trình có thể dùng các cột: mã môi trường, mục đích, workstream sử dụng, ngày cần, ngày cấp, phiên bản, dữ liệu, tích hợp, người sở hữu, nhóm được truy cập, thời điểm khóa thay đổi và ngày thu hồi. Ma trận cần gắn với WBS/mốc dự án để khi lịch workstream thay đổi, lịch môi trường cũng được cập nhật.

Không cấp môi trường chỉ vì một nhóm gửi yêu cầu. Environment manager phải kiểm tra mục đích, trùng lặp, phụ thuộc, năng lực, quyền và ngân sách trước khi xác nhận.

## 4. Lập kế hoạch năng lực và cấu hình môi trường

### 4.1. Xác định tải theo mục đích

DEV có thể cần nhiều khả năng thử cấu hình nhưng ít người dùng đồng thời; UAT cần ổn định cho nhiều key user; PRE-PROD có thể cần cấu hình và tải gần sản xuất để kiểm tra cutover hoặc hiệu năng. Vì vậy không nên cấp cùng một cấu hình tài nguyên cho mọi môi trường.

Các thông số cần xem xét:

- Số người dùng đồng thời và mô hình hoạt động theo giờ.
- Số lượng giao dịch, kích thước batch, thời gian chạy và đỉnh tải.
- Dung lượng database, file, log, attachment và tốc độ tăng trưởng.
- Tài nguyên ứng dụng, database, queue, integration runtime và dịch vụ nền.
- Băng thông, độ trễ mạng, VPN, firewall, DNS, chứng thư và kết nối đối tác.
- Khả năng backup, restore, refresh, snapshot và lưu trữ log.
- License, số tenant/instance, môi trường tạm và chi phí duy trì.

Sizing phải dựa trên hướng dẫn của nhà cung cấp, kiến trúc đã duyệt, kết quả kiểm thử và dự báo tăng trưởng. Một môi trường UAT có ít người dùng có thể vẫn cần dữ liệu lớn để kiểm thử báo cáo; số tài khoản đăng nhập không phải yếu tố sizing duy nhất.

### 4.2. Xác định năng lực dùng chung

Các tài nguyên dùng chung có thể gồm database server, integration gateway, license, môi trường UAT, hệ thống hóa đơn sandbox, công cụ migration, máy chủ batch và đội vận hành. Khi nhiều workstream cùng chạy, cần xác định:

1. Tài nguyên nào có thể dùng chung mà không ảnh hưởng dữ liệu và kết quả kiểm thử?
2. Tài nguyên nào cần cô lập theo môi trường, pháp nhân hoặc wave?
3. Giờ cao điểm và cửa sổ batch nào có thể xung đột?
4. Ai được quyền đặt lịch, khóa môi trường, refresh hoặc triển khai release?
5. Nếu quá tải, ưu tiên theo tiêu chí nào và có phương án dự phòng không?

Ví dụ, hai wave có thể dùng chung một SIT tenant nếu dữ liệu, company code, quyền và test window được tách rõ. Nhưng nếu hai nhóm cùng thay đổi cấu hình global hoặc chạy batch đối soát trên cùng dữ liệu, cần tách tenant hoặc đặt lịch tuần tự.

### 4.3. Ước lượng công suất và dự phòng

Có thể theo dõi mức sử dụng tài nguyên theo công thức:

\[
\text{Tỷ lệ sử dụng tài nguyên} =
\frac{\text{Mức tiêu thụ trong kỳ}}{\text{Năng lực khả dụng trong kỳ}}\times100\%
\]

Với môi trường có lịch đặt chỗ:

\[
\text{Tỷ lệ sử dụng cửa sổ} =
\frac{\text{Thời lượng đã booking}}{\text{Thời lượng có thể sử dụng}}\times100\%
\]

Hai chỉ số này không giống nhau. Môi trường có thể được booking cả ngày nhưng mức CPU thấp; hoặc có mức sử dụng tài nguyên cao dù lịch booking chưa kín. Cần theo dõi cả capacity kỹ thuật và lịch sử dụng.

Không vận hành môi trường kiểm thử ở sát giới hạn tài nguyên liên tục. Dự phòng cần phù hợp với đỉnh tải, batch, thời gian refresh, nhu cầu test lại và các đợt wave chồng lấn. Ngưỡng cảnh báo phải được đội hạ tầng/nhà cung cấp xác định theo nền tảng, không sao chép một tỷ lệ chung cho mọi hệ thống.

## 5. Lập lịch cấp phát theo lead time và phụ thuộc

### 5.1. Tách các mốc trong vòng đời cấp môi trường

Một môi trường cần nhiều bước trước khi nhóm có thể sử dụng. Lịch cần phân biệt:

1. **Request:** nhận yêu cầu, xác định mục đích và phạm vi.
2. **Approve:** xác nhận ngân sách, license, bảo mật, chủ sở hữu và ưu tiên.
3. **Provision:** tạo tenant/instance, hạ tầng, database, network và tài khoản quản trị.
4. **Configure:** cài ứng dụng, cấu hình tổ chức, phân quyền, tham số, endpoint và monitoring.
5. **Load data:** nạp dữ liệu mẫu/masked, master data, dữ liệu migration thử và kiểm tra chất lượng.
6. **Connect:** thiết lập API, chứng thư, VPN, firewall, tài khoản dịch vụ và hệ thống ngoài.
7. **Validate:** smoke test, kiểm tra quyền, luồng tích hợp, backup/restore và hiệu năng cơ bản.
8. **Handover:** ghi nhận phiên bản, hướng dẫn, owner, lịch hỗ trợ và xác nhận ready-for-use.

Lead time phụ thuộc nhà cung cấp, kiến trúc, phê duyệt bảo mật, license, mạng, chứng thư và dữ liệu. Không dùng một con số cố định cho mọi môi trường; phải thu thập lead time thực tế và đặt ngày yêu cầu ngược từ mốc sử dụng.

### 5.2. Lập lịch ngược từ ngày cần sử dụng

Giả sử UAT bắt đầu ngày D. Môi trường cần được cấp và cấu hình trước ngày D, nhưng còn cần thời gian nạp dữ liệu, kiểm tra quyền, kết nối và smoke test. Kế hoạch phải tính các bước này thành công việc có người sở hữu, phụ thuộc và buffer.

Ví dụ thời lượng minh họa:

| Công việc | Thời lượng giả định | Phụ thuộc chính |
|---|---:|---|
| Request và phê duyệt | 2 ngày làm việc | Phạm vi, ngân sách và owner đã rõ. |
| Provision tenant/instance | 3 ngày | License, tài nguyên và phê duyệt bảo mật. |
| Cấu hình và kết nối mạng | 3 ngày | Provision hoàn tất, firewall/VPN được cấp. |
| Nạp dữ liệu và cấp quyền | 2 ngày | Snapshot/mapping, danh sách người dùng và vai trò. |
| Smoke test và xác nhận | 1 ngày | Cấu hình, dữ liệu và kết nối hoàn tất. |

Nếu các bước hoàn toàn tuần tự, tổng thời lượng là 11 ngày làm việc. Nếu một phần phê duyệt, chuẩn bị dữ liệu và kết nối có thể chạy song song, thời gian lịch có thể ngắn hơn; phải tính theo phụ thuộc thật thay vì cộng máy móc. Các con số chỉ là ví dụ, cần hiệu chỉnh bằng SLA và kinh nghiệm của dự án.

### 5.3. Đặt mốc môi trường vào integrated master schedule

Các mốc tối thiểu nên có:

- Ngày gửi và phê duyệt yêu cầu môi trường.
- Ngày provision, cấu hình, kết nối và hoàn thành smoke test.
- Ngày nạp/refresh dữ liệu và xác nhận chất lượng.
- Ngày bắt đầu/kết thúc SIT, UAT, training và cutover rehearsal.
- Cửa sổ release, freeze, bảo trì và nâng cấp.
- Ngày kết thúc booking, archive hoặc thu hồi môi trường.

Khi workstream dời SIT hoặc UAT, phải đánh giá lại lịch refresh, release candidate, dữ liệu, key user, endpoint và booking môi trường. Nếu môi trường được chia sẻ giữa các wave, một thay đổi lịch của wave này có thể làm wave khác mất cửa sổ kiểm thử.

## 6. Quản lý dữ liệu, phiên bản và quyền trên từng môi trường

### 6.1. Quy tắc dữ liệu theo mục đích

| Môi trường | Loại dữ liệu nên dùng | Kiểm soát |
|---|---|---|
| DEV/CONFIG | Dữ liệu giả lập, dữ liệu mẫu tối thiểu hoặc dữ liệu đã bảo vệ. | Tránh sao chép dữ liệu sản xuất không cần thiết; giới hạn quyền developer. |
| SIT | Dữ liệu đại diện cho luồng tích hợp, gồm trường hợp chuẩn và ngoại lệ. | Có test data set, khóa định danh, quy tắc reset và dữ liệu nhất quán giữa hệ thống nguồn/đích. |
| UAT | Dữ liệu nghiệp vụ đủ đại diện cho người dùng kiểm thử. | Dữ liệu được chủ sở hữu phê duyệt, masked nếu cần, giữ ổn định trong chu kỳ test. |
| PRE-PROD | Snapshot hoặc dữ liệu đã xử lý phù hợp với diễn tập và kiểm thử gần sản xuất. | Kiểm soát nghiêm ngặt việc sao chép, truy cập, lưu trữ và xóa. |
| TRAINING | Dữ liệu giả lập phù hợp bài học và vai trò. | Không dùng thông tin thật nhạy cảm nếu không có căn cứ và kiểm soát. |
| PROD | Dữ liệu giao dịch thật. | Theo chính sách bảo mật, phân quyền, lưu trữ, backup và giám sát sản xuất. |

Khi cần dùng dữ liệu từ PROD cho non-prod, phải xác định mục đích, trường nhạy cảm, căn cứ xử lý, phương pháp masking/pseudonymization, nơi lưu, người truy cập và thời hạn xóa. Masking cần giữ tính nhất quán giữa các bảng và hệ thống liên quan để test vẫn có ý nghĩa. Không coi việc đổi tên khách hàng là đã ẩn danh nếu còn số điện thoại, mã số thuế, địa chỉ hoặc thông tin có thể nhận diện.

### 6.2. Quy tắc refresh và reset

Mỗi môi trường cần có lịch refresh/reset, nguồn snapshot, người phê duyệt, phạm vi dữ liệu, thời gian dừng, kiểm tra sau refresh và thông báo tới người dùng. Trước khi refresh cần:

- Kiểm tra booking đang hoạt động và thông báo thời điểm khóa.
- Lưu kết quả test, defect, log và cấu hình cần giữ.
- Xác định dữ liệu nào được giữ, thay thế hoặc tạo lại.
- Xác nhận endpoint, tài khoản dịch vụ, chứng thư và lịch batch sau refresh.
- Chạy smoke test, kiểm tra quyền, masking và luồng tích hợp sau khi hoàn tất.

Refresh không chỉ là copy database. Nếu endpoint, secret, job schedule hoặc tài khoản của PROD bị sao chép sang non-prod mà không thay thế, có thể gây gửi email thật, tạo hóa đơn thật, gọi ngân hàng hoặc ghi dữ liệu vào hệ thống sản xuất. Cần có checklist hậu refresh để cô lập các kết nối và tác vụ.

### 6.3. Quản lý phiên bản và cấu hình

Mỗi lần triển khai vào SIT/UAT/PRE-PROD cần ghi:

- Mã release/build, commit/package hoặc số phiên bản theo công cụ.
- Phiên bản cấu hình, extension, schema, mapping và tham số.
- Ngày giờ triển khai, người thực hiện, người phê duyệt và môi trường đích.
- Test result, known issues, dependency và kế hoạch rollback.
- Những thay đổi dữ liệu hoặc script cần chạy sau deploy.

Không để các nhóm sửa trực tiếp cấu hình UAT mà không ghi nhận. Nếu cần thay đổi khẩn cấp trong chu kỳ test, ghi change log, thông báo tester, xác định test case bị ảnh hưởng và chạy lại regression phù hợp. Kết quả UAT chỉ có ý nghĩa với phiên bản đã được kiểm thử và ký xác nhận.

## 7. Booking môi trường và xử lý xung đột giữa các nhóm

### 7.1. Quy tắc booking

Mỗi lượt sử dụng môi trường chia sẻ cần có:

- Mã wave/workstream và mục đích.
- Người đặt, người chịu trách nhiệm và nhóm được cấp quyền.
- Môi trường, phiên bản, dữ liệu và tích hợp cần có.
- Thời gian bắt đầu/kết thúc, buffer cho setup và cleanup.
- Mức độ ưu tiên, đầu ra cần hoàn thành và điều kiện giải phóng môi trường.
- Quy tắc khi lịch trễ, không sử dụng hoặc cần gia hạn.

Không nên booking UAT “cả tháng” nếu chỉ có ba ngày kiểm thử thực tế. Lịch cần đủ thời gian chuẩn bị và retest, nhưng phải nhả chỗ khi nhóm không còn sử dụng để wave khác có thể lập kế hoạch.

### 7.2. Thứ tự ưu tiên khi xung đột

Khi hai nhóm cần cùng môi trường hoặc cửa sổ release, có thể xem xét:

1. Hoạt động bắt buộc theo cổng nghiệm thu hoặc kiểm soát an toàn.
2. Công việc trên đường găng và có đầy đủ điều kiện đầu vào.
3. Công việc có cửa sổ bên ngoài cố định, ví dụ sandbox ngân hàng hoặc đối tác.
4. Mức sẵn sàng của dữ liệu, build, tester và người phê duyệt.
5. Khả năng chuyển sang môi trường khác hoặc dời lịch mà không ảnh hưởng mốc.

Không ưu tiên chỉ dựa trên thứ tự yêu cầu đến trước. Environment manager phối hợp PMO và PM wave đề xuất phương án; người có thẩm quyền quyết định nếu ảnh hưởng baseline hoặc mốc quan trọng.

### 7.3. Lịch khóa thay đổi (freeze window)

Trong UAT cuối, migration rehearsal và cutover rehearsal, cần xác định khoảng thời gian môi trường ổn định. Trong freeze:

- Chỉ cho phép thay đổi đã được duyệt và có đánh giá tác động.
- Ghi rõ phiên bản đang kiểm thử và các thay đổi được phép.
- Không refresh dữ liệu hoặc deploy bản mới tùy tiện.
- Có ngoại lệ khẩn cấp với người phê duyệt, kiểm tra hồi quy và thông báo.
- Xác nhận lại môi trường sau mọi thay đổi có ảnh hưởng.

Freeze không có nghĩa dừng sửa mọi lỗi. Lỗi nghiêm trọng vẫn phải xử lý theo quy trình; nhưng cần đánh giá tác động và quyết định liệu có phải chạy lại một phần hoặc toàn bộ UAT.

## 8. Kế hoạch phát hành giữa các môi trường

### 8.1. Luồng phát hành có kiểm soát

Một luồng phổ biến:

~~~~mermaid
flowchart LR
    A[DEV / CONFIG] --> B[Build và Unit Test]
    B --> C[SIT]
    C --> D[Integration / Regression Test]
    D --> E[UAT]
    E --> F[Business Acceptance]
    F --> G[PRE-PROD]
    G --> H[Cutover Rehearsal / Release Validation]
    H --> I[PROD]
    I --> J[Post-deploy Smoke Test và Monitoring]
~~~~

Đường đi thực tế phụ thuộc kiến trúc và công cụ của ERP. Có thể có bước kiểm tra bảo mật, kiểm thử hiệu năng hoặc phê duyệt CAB ở giữa. Điều quan trọng là mỗi lần chuyển môi trường phải có **gói phát hành xác định, người phê duyệt, kết quả kiểm tra và phương án xử lý khi thất bại**.

### 8.2. Nội dung release package

Một release package cần chỉ rõ:

| Thành phần | Nội dung |
|---|---|
| Mã release | ID duy nhất, phiên bản, ngày tạo và trạng thái. |
| Phạm vi | Yêu cầu, defect, CR, module, pháp nhân và wave liên quan. |
| Artifact | Package, extension, cấu hình, script, schema, mapping và tài liệu. |
| Phụ thuộc | Phiên bản ERP, middleware, API, chứng thư, license và hệ thống ngoài. |
| Test evidence | Unit/SIT/UAT/regression, security/performance nếu cần, known issues. |
| Triển khai | Thứ tự bước, người thực hiện, thời gian, downtime và điều kiện đầu vào. |
| Rollback/recovery | Điều kiện kích hoạt, backup/restore, bước khôi phục và người ra quyết định. |
| Xác nhận sau deploy | Smoke test, log, kiểm tra giao dịch, người xác nhận và thời gian theo dõi. |

Không dùng một release package khác nhau cho mỗi môi trường nếu các thay đổi không được truy vết. Nên promote cùng artifact đã kiểm thử qua các môi trường, còn tham số riêng theo môi trường được quản lý bằng cấu hình có kiểm soát.

### 8.3. Quy tắc version và promotion

- Mọi thay đổi cần có mã và liên kết với requirement/defect/CR.
- Build đưa vào SIT phải được định danh để tester biết chính xác đang kiểm tra gì.
- Bản đưa vào UAT cần qua tiêu chí kỹ thuật và kiểm thử tích hợp đã thống nhất.
- Bản đưa vào PRE-PROD/PROD phải qua phê duyệt phát hành, kiểm tra phụ thuộc và kế hoạch rollback.
- Nếu artifact thay đổi sau UAT sign-off, phải đánh giá lại tác động và xác định test cần chạy lại; không mặc định chữ ký cũ vẫn áp dụng.

### 8.4. Rollback và khôi phục

Rollback không phải lúc nào cũng chỉ là đưa code về phiên bản trước. ERP có thể đã phát sinh dữ liệu hoặc bút toán mới sau deploy. Kế hoạch phải phân biệt:

- **Application rollback:** quay về package/configuration trước nếu được nền tảng hỗ trợ.
- **Database/data recovery:** phục hồi snapshot hoặc sửa dữ liệu theo quy trình được phê duyệt; phải xem xét giao dịch đã phát sinh.
- **Integration recovery:** xử lý hàng đợi, retry, giao dịch trùng và trạng thái giữa các hệ thống.
- **Business fallback:** quy trình thủ công tạm thời có kiểm soát nếu hệ thống chưa thể khôi phục.

Phải xác định trước điều kiện rollback, RTO/RPO áp dụng, người ra quyết định và cách đối soát sau khôi phục. Không chạy script rollback chưa thử trong môi trường phù hợp nếu có nguy cơ mất hoặc nhân đôi giao dịch.

## 9. Bảo mật, quyền truy cập và vận hành môi trường

Mỗi môi trường cần owner, quản trị viên, người dùng, nhóm hỗ trợ, chính sách truy cập và cách lưu log. Nguyên tắc tối thiểu:

- Cấp quyền theo vai trò và mục đích; chỉ cấp quyền quản trị cho người cần thiết.
- Dùng tài khoản cá nhân hoặc cơ chế định danh được quản lý; tài khoản dịch vụ có owner, secret rotation và phạm vi quyền hạn.
- Tách thông tin xác thực, endpoint và chứng thư giữa non-prod và PROD.
- Giới hạn truy cập dữ liệu nhạy cảm, ghi log truy cập và hành động quản trị.
- Có thời hạn cấp quyền cho đối tác và thu hồi khi hết công việc.
- Xác nhận masking, backup, lưu trữ và xóa dữ liệu theo chính sách áp dụng.
- Giám sát CPU, memory, database, queue, batch, dung lượng, log, certificate expiry và kết nối.

Môi trường non-prod không mặc nhiên ít rủi ro. Nếu chứa bản sao dữ liệu thật, tài khoản đặc quyền hoặc kết nối đến hệ thống sản xuất, nó có thể tạo ra rủi ro tương đương hoặc lớn hơn PROD do ít được giám sát. Cần đánh giá theo dữ liệu và kết nối thực tế.

### 9.1. Monitoring và hỗ trợ

Dashboard vận hành môi trường nên hiển thị:

- Tình trạng sẵn sàng và sự cố.
- Mức sử dụng tài nguyên, dung lượng và xu hướng tăng.
- Trạng thái job/batch, queue, API và tích hợp.
- Phiên bản/build/configuration hiện tại.
- Lịch booking, freeze, refresh, backup và bảo trì.
- Ticket đang mở, người xử lý, thời gian phản hồi và ảnh hưởng đến workstream.

Khi môi trường không sẵn sàng, phải phân loại nguyên nhân: ứng dụng, database, network, quyền, dữ liệu, endpoint bên ngoài hay lịch bảo trì. Thông báo tới các nhóm bị ảnh hưởng cùng ETA hoặc thời điểm cập nhật tiếp theo; đồng thời đánh giá ảnh hưởng đến lịch SIT/UAT và các mốc phụ thuộc.

## 10. Vai trò và cơ chế quản trị

| Vai trò | Trách nhiệm |
|---|---|
| **Environment manager** | Quản lý danh mục, capacity, lịch cấp phát, booking, refresh, quyền, trạng thái và báo cáo môi trường. |
| **Infrastructure/cloud/platform team** | Provision, cấu hình nền tảng, network, database, monitoring, backup và capacity. |
| **ERP solution architect** | Xác nhận topology, phiên bản, kiến trúc tenant, tích hợp và phụ thuộc kỹ thuật. |
| **Release manager** | Quản lý package, promotion, release calendar, phê duyệt và rollback. |
| **Integration lead** | Endpoint, API, chứng thư, kết nối, log, retry và phối hợp hệ thống ngoài. |
| **Data lead/data owner** | Dữ liệu thử, masking, refresh, migration, chất lượng và đối soát. |
| **Security/IT control** | Quyền, SoD, bảo mật, audit, dữ liệu nhạy cảm và phê duyệt ngoại lệ. |
| **PM/workstream lead** | Nêu nhu cầu, lịch, mức ưu tiên, đầu ra, booking và thông báo thay đổi tiến độ. |
| **QA/UAT lead** | Xác nhận build/test data, lịch kiểm thử, kết quả, freeze và tác động khi môi trường thay đổi. |
| **Operations/service owner** | Tiếp nhận PROD, giám sát, incident, backup/restore và vận hành thường kỳ. |

### 10.1. RACI tham khảo

| Hoạt động | Environment manager | Platform/IT | PM/workstream | Release manager | Security/data owner |
|---|---|---|---|---|---|
| Tổng hợp nhu cầu và lịch | A/R | C | R | C | I |
| Provision và cấu hình nền tảng | C | A/R | I | C | C |
| Cấp quyền và dữ liệu | C | R | C | I | A/R |
| Booking/refresh môi trường | A/R | R | C | C | C |
| Promotion release | C | R | C | A/R | C |
| Xác nhận sẵn sàng SIT/UAT | R | C | A/R | C | C |
| PROD release/rollback | C | R | C | A/R | C |

R = thực hiện, A = chịu trách nhiệm cuối cùng, C = tham vấn, I = được thông báo. Ma trận phải được điều chỉnh theo cơ cấu tổ chức; các phê duyệt bảo mật, dữ liệu, hợp đồng và thay đổi sản xuất vẫn tuân theo quy chế chính thức của doanh nghiệp.

### 10.2. Nhịp điều phối

- **Hằng tuần:** xem yêu cầu cấp mới, booking, môi trường sắp refresh, lịch SIT/UAT và xung đột giữa wave.
- **Trước mỗi chu kỳ test:** xác nhận build, dữ liệu, quyền, endpoint, dung lượng và freeze window.
- **Trước mỗi release:** kiểm tra release package, phê duyệt, backup, rollback, downtime và người trực.
- **Hằng tháng:** rà soát capacity, license, chi phí, môi trường không còn sử dụng, rủi ro bảo mật và kế hoạch wave tiếp theo.

Khi PM thay đổi mốc, phải cập nhật integrated master schedule và environment calendar cùng lúc. Không để lịch môi trường tiếp tục theo ngày cũ trong khi SIT/UAT đã được dời.

## 11. Ví dụ lập lịch môi trường cho ba workstream

### 11.1. Bối cảnh giả định

Một chương trình ERP có ba nhóm làm việc đồng thời:

- **Workstream A – Cấu hình:** cần DEV để hoàn thiện cấu hình và unit test, sau đó promote sang SIT.
- **Workstream B – Tích hợp:** cần SIT cùng sandbox hóa đơn và hệ thống ngân hàng để kiểm tra luồng đầu-cuối.
- **Workstream C – Nghiệp vụ:** cần UAT ổn định, dữ liệu đại diện và tài khoản theo vai trò để kiểm thử.

Chương trình có một DEV dùng chung, một SIT dùng chung, một UAT và một PRE-PROD. Thời lượng dưới đây chỉ là giả định lập kế hoạch; lịch thực tế phải theo vendor SLA và lịch của hệ thống ngoài.

### 11.2. Lịch cấp phát và sử dụng

| Giai đoạn | DEV/CONFIG | SIT | UAT | PRE-PROD | Điều kiện bàn giao |
|---|---|---|---|---|---|
| Tuần 1 | Provision, cấu hình baseline. | Provision, network và endpoint. | Chưa cần cấp người dùng. | Chưa provision. | Owner, license, quyền quản trị và kiến trúc được duyệt. |
| Tuần 2 | Cấu hình phân hệ, unit test. | Kết nối sandbox, nạp test data. | Provision, cấu hình vai trò và dữ liệu. | Provision cơ bản. | Smoke test, endpoint và dữ liệu thử được xác nhận. |
| Tuần 3 | Hoàn thiện build candidate. | SIT vòng 1 cho tích hợp. | Chuẩn bị test script, key user và đào tạo. | Cấu hình gần production. | Build/version được khóa cho SIT; UAT test pack được duyệt. |
| Tuần 4 | Chỉ sửa lỗi theo nhánh có kiểm soát. | SIT retest và regression. | UAT vòng 1. | Diễn tập triển khai thử nếu đủ điều kiện. | Lỗi chặn được xử lý; không refresh UAT giữa chu kỳ. |
| Tuần 5 | Chuẩn bị bản sửa đã duyệt. | Kiểm thử tích hợp cuối. | UAT retest và ký nghiệp vụ. | Cutover rehearsal và rollback test. | UAT sign-off, release package và rehearsal evidence. |
| Tuần 6 | Môi trường phát triển tiếp tục theo backlog. | Giữ cho kiểm tra cuối hoặc giải phóng booking. | Khóa thay đổi sau sign-off. | Release validation. | Go/No-Go và phê duyệt PROD theo thẩm quyền. |

### 11.3. Xử lý xung đột môi trường SIT

Giả sử Workstream B cần SIT liên tục trong tuần 3 để kiểm thử tích hợp hóa đơn, trong khi Workstream A muốn deploy cấu hình mới vào cùng tenant. Nếu deploy giữa lúc B đang chạy test, kết quả có thể không còn tái lập.

Phương án:

1. Chốt build và cấu hình SIT trước khi bắt đầu test tích hợp vòng 1.
2. Workstream A tiếp tục phát triển trên DEV; chỉ promote sang SIT trong cửa sổ release đã đặt.
3. Nếu B phát hiện lỗi, ghi defect và chỉ triển khai bản sửa khi đã đánh giá test bị ảnh hưởng.
4. Chạy lại các test case liên quan và regression tối thiểu theo phạm vi tác động.
5. Nếu cần deploy khẩn cấp, Release Manager và QA lead phê duyệt, thông báo thời gian khóa, snapshot kết quả và xác nhận lại môi trường sau deploy.

Không giải quyết xung đột bằng cách cho hai nhóm tự deploy theo thỏa thuận miệng. Mọi thay đổi ảnh hưởng phiên bản và kết quả test phải có lịch và log.

### 11.4. Tiêu chí xác nhận môi trường sẵn sàng cho UAT

Trước khi mời key user vào UAT, cần xác nhận:

- Build/configuration đúng phiên bản được duyệt.
- Dữ liệu đại diện đã nạp, được chủ dữ liệu xác nhận và đã bảo vệ theo chính sách.
- Tài khoản và vai trò người dùng đúng phạm vi; các quyền nhạy cảm đã kiểm tra.
- Các endpoint cần thiết hoạt động; giao dịch thử đầu-cuối có log.
- Smoke test và các kiểm tra kỹ thuật đã đạt.
- Không có lịch refresh/deploy gây gián đoạn trong cửa sổ UAT đã booking.
- Test script, expected result, đầu mối hỗ trợ và quy trình ghi defect đã sẵn sàng.

## 12. Chỉ số theo dõi và tiêu chí đánh giá kế hoạch môi trường

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| **Tỷ lệ môi trường sẵn sàng đúng hạn** | Số môi trường đạt điều kiện trước ngày cần / tổng môi trường cần cho mốc. | Đánh giá khả năng cấp phát theo lịch dự án. |
| **Thời gian cấp môi trường** | Thời gian từ request hợp lệ đến handover ready-for-use. | Theo dõi lead time thực tế và cải thiện dự báo. |
| **Tỷ lệ booking bị xung đột** | Số booking trùng hoặc phải đổi do xung đột / tổng booking. | Đánh giá hiệu quả điều phối và capacity. |
| **Thời gian gián đoạn non-prod** | Tổng thời gian môi trường không sử dụng được trong cửa sổ đã cam kết. | Đo ảnh hưởng tới SIT/UAT và năng suất nhóm. |
| **Tỷ lệ refresh đúng lịch** | Số lần refresh hoàn thành và xác nhận theo kế hoạch / tổng lần dự kiến. | Đánh giá khả năng chuẩn bị dữ liệu và kiểm soát. |
| **Tỷ lệ release thành công lần đầu** | Số release không cần rollback hoặc sửa nóng do lỗi triển khai / tổng release. | Đánh giá chất lượng package và quy trình promotion. |
| **Số lỗi do lệch phiên bản/môi trường** | Defect do sai build, cấu hình, endpoint hoặc dữ liệu môi trường. | Nhận diện vấn đề quản lý baseline. |
| **Chi phí môi trường** | License, hạ tầng, vận hành và môi trường tạm theo kỳ. | Kiểm soát TCO và môi trường không còn sử dụng. |

Mỗi KPI cần có định nghĩa, nguồn dữ liệu, cửa sổ đo, người sở hữu và mục tiêu được duyệt. Không chỉ đo “môi trường đã tạo” mà phải đo **môi trường sẵn sàng đúng mục đích**. Một tenant tồn tại nhưng thiếu dữ liệu, endpoint hoặc quyền chưa thể coi là ready-for-use.

## 13. Checklist và bài tập áp dụng

### 13.1. Checklist lập kế hoạch và cấp phát

- [ ] Danh mục môi trường và mục đích sử dụng đã được duyệt.
- [ ] Nhu cầu của từng workstream có ngày cần, phiên bản, dữ liệu, tích hợp và owner.
- [ ] Lịch provision/configure/load/connect/validate/handover được đưa vào master schedule.
- [ ] Capacity, sizing, license, network và lead time đã được xác nhận.
- [ ] Lịch booking, freeze, refresh, maintenance và release không xung đột.
- [ ] Quyền truy cập, tài khoản dịch vụ, endpoint và chứng thư được tách theo môi trường.
- [ ] Dữ liệu non-prod được phê duyệt, masking và có thời hạn lưu/xóa.
- [ ] Phiên bản build/configuration và release package được truy vết.
- [ ] Có smoke test, test evidence và tiêu chí ready-for-use.
- [ ] Có backup/restore, rollback và người ra quyết định cho môi trường trọng yếu.
- [ ] Có monitoring, support owner và quy trình thông báo gián đoạn.
- [ ] Môi trường hết nhu cầu có lịch archive/thu hồi và xử lý license/chi phí.

### 13.2. Bài tập

Một dự án ERP cần bắt đầu SIT vào ngày 20/05. Đội tích hợp cần endpoint của hệ thống hóa đơn và ngân hàng; nhóm dữ liệu cần tải thử master data; QA cần build đã unit test; key user cần UAT tenant cho giai đoạn kế tiếp. Theo ước tính ban đầu, cấp tenant mất 3 ngày làm việc, cấu hình và kết nối mạng mất 4 ngày, nạp dữ liệu mất 2 ngày, smoke test mất 1 ngày. Trong thời gian đó, phê duyệt firewall có thể kéo dài thêm 2 ngày và có thể chạy song song với provision. Các ngày là giả định để làm bài, không phải SLA tiêu chuẩn.

Hãy trả lời:

1. Nếu mọi bước thực hiện tuần tự, tổng lead time là bao nhiêu ngày làm việc?
2. Nếu provision và phê duyệt firewall chạy song song, còn các bước khác tuần tự theo phụ thuộc, lead time dự kiến thay đổi thế nào?
3. Cần gửi yêu cầu cấp môi trường muộn nhất khi nào nếu không có buffer? Vì sao kế hoạch thực tế nên có buffer?
4. Những điều kiện nào phải đạt trước khi xác nhận SIT ready-for-use?
5. Nếu DEV cần deploy bản mới trong khi SIT đang chạy test, quy trình xử lý nên như thế nào?
6. Dữ liệu UAT lấy từ hệ thống sản xuất cần những kiểm soát gì?

### 13.3. Gợi ý tự đối chiếu

1. Nếu firewall được phê duyệt tuần tự sau khi cấp tenant, tổng lead time là **3 + 2 + 4 + 2 + 1 = 12 ngày làm việc**.
2. Nếu provision 3 ngày và phê duyệt firewall 2 ngày chạy song song, nhánh chuẩn bị kéo dài theo nhánh lâu hơn là 3 ngày; sau đó cấu hình/kết nối 4 ngày, nạp dữ liệu 2 ngày và smoke test 1 ngày: **max(3, 2) + 4 + 2 + 1 = 10 ngày làm việc**. Kết quả này giả định cấu hình/kết nối chỉ bắt đầu khi cả provision và firewall sẵn sàng. Nếu một phần cấu hình chạy song song được, cần mô hình lại phụ thuộc.
3. Theo phương án song song, không có buffer thì cần gửi yêu cầu trước 10 ngày làm việc so với ngày 20/05 theo lịch làm việc thực tế; nếu không thể chạy song song, cần 12 ngày. Cần buffer cho phê duyệt chậm, lỗi kết nối, dữ liệu không đạt, ngày nghỉ và sửa lỗi smoke test; không thể tính ngày lịch chính xác nếu chưa có lịch nghỉ.
4. Build đúng phiên bản, endpoint và chứng thư hoạt động, dữ liệu thử được xác nhận, tài khoản/quyền sẵn sàng, smoke test đạt, log/monitoring hoạt động, booking không xung đột và có người hỗ trợ.
5. Không deploy tùy ý giữa chu kỳ test. Tạo release/change record, đánh giá test bị ảnh hưởng, đặt cửa sổ deploy, thông báo QA, snapshot kết quả, triển khai có phê duyệt rồi chạy lại smoke/regression liên quan.
6. Xác định căn cứ và mục đích, tối thiểu hóa trường dữ liệu, masking/pseudonymization nhất quán, giới hạn quyền, log truy cập, thời hạn lưu/xóa và kiểm tra endpoint/tài khoản sau refresh để không kết nối nhầm PROD.

**Điểm cần ghi nhớ:** Kế hoạch môi trường ERP phải được lập ngược từ lịch công việc và mốc sử dụng của từng nhóm, tính đủ lead time cấp phát, cấu hình, dữ liệu, tích hợp, kiểm tra và bàn giao. Mỗi môi trường cần mục đích, owner, phiên bản, quyền, lịch booking/refresh và tiêu chí sẵn sàng rõ ràng. Khi tiến độ workstream thay đổi, environment calendar và release calendar phải thay đổi cùng để các nhóm có môi trường đúng lúc, đúng trạng thái và có thể kiểm thử kết quả một cách tin cậy.
