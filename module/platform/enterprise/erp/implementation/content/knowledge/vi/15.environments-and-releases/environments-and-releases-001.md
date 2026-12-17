# Tách môi trường phát triển, kiểm thử, UAT, đào tạo và production

## 1. Vì sao dự án ERP cần tách môi trường?

Trong dịch vụ **ERP_IMPLEMENTATION**, triển khai ERP đi từ lựa chọn giải pháp, khảo sát hiện trạng và chênh lệch (fit-gap), thiết kế quy trình, cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống đến nghiệm thu và hỗ trợ vận hành. Các hoạt động này cần những môi trường khác nhau để đội dự án có thể cấu hình, thử lỗi, xác nhận nghiệp vụ và huấn luyện người dùng mà không gây tác động ngoài ý muốn tới giao dịch thật.

**Môi trường (environment)** là một không gian hệ thống có ranh giới riêng về ứng dụng, dữ liệu, cấu hình, kết nối, người dùng và quyền truy cập. Trong một dự án ERP, tên môi trường thường gồm:

- **DEV (Development):** phát triển, cấu hình thử và kiểm tra ban đầu.
- **TEST/SIT (Testing/System Integration Testing):** kiểm thử chức năng và luồng tích hợp giữa các phân hệ/hệ thống.
- **UAT (User Acceptance Testing):** người dùng nghiệp vụ xác nhận hệ thống đáp ứng quy trình và tiêu chí chấp nhận.
- **TRAINING:** đào tạo người dùng trên dữ liệu và quy trình phù hợp cho thực hành.
- **PROD (Production):** môi trường vận hành thật, chứa giao dịch và dữ liệu chính thức.

Một môi trường riêng không chỉ là một URL khác. Nếu DEV và PROD dùng chung cơ sở dữ liệu, tài khoản quản trị, endpoint ngân hàng hoặc hàng đợi tích hợp thì ranh giới chưa thực sự an toàn. Ngược lại, nhiều môi trường có thể chạy trên cùng nền tảng hạ tầng nếu được cô lập đúng về tenant/database, quyền, mạng, dữ liệu và cấu hình.

Mục tiêu của việc tách môi trường:

1. Giảm rủi ro thử nghiệm làm sai dữ liệu hoặc phát sinh giao dịch thật.
2. Bảo đảm mỗi loại kiểm thử dùng đúng dữ liệu, vai trò và điều kiện.
3. Kiểm soát phiên bản cấu hình, mã nguồn, tích hợp và dữ liệu qua từng bước.
4. Tạo bằng chứng rõ ràng cho SIT, UAT, đào tạo, cutover và nghiệm thu.
5. Cho phép phát hành, khôi phục và xử lý sự cố có kiểm soát.

## 2. Vai trò và ranh giới của từng môi trường

| Môi trường | Mục đích chính | Người dùng điển hình | Dữ liệu | Điều không nên làm |
|---|---|---|---|---|
| **DEV** | Cấu hình, phát triển, thử nghiệm đơn vị và prototype. | Developer, consultant, architect, key user được mời thử. | Dữ liệu giả lập hoặc đã che; bộ dữ liệu nhỏ phục vụ kiểm tra. | Không kết nối dịch vụ thật có thể phát sinh thanh toán, hóa đơn hoặc thông báo khách hàng. |
| **TEST/SIT** | Kiểm tra chức năng, tích hợp, luồng liên phòng ban, lỗi và hồi quy. | QA/tester, IT, tích hợp, consultant, đại diện nghiệp vụ. | Bộ dữ liệu kiểm thử có kiểm soát, đủ quan hệ và trường hợp biên. | Không dùng dữ liệu cá nhân thật nếu chưa có căn cứ, kiểm soát và phê duyệt phù hợp. |
| **UAT** | Xác nhận quy trình TO-BE và tiêu chí nghiệp vụ trước khi chấp nhận. | Process owner, key user, người phê duyệt, kế toán, kho và đơn vị liên quan. | Dữ liệu đại diện nghiệp vụ, được chuẩn bị/che phù hợp và có thể tái lập. | Không để developer tự ký thay người dùng nghiệp vụ; không dùng UAT làm nơi sửa tùy tiện sau mỗi lần test. |
| **TRAINING** | Hướng dẫn thao tác, mô phỏng công việc và đào tạo theo vai trò. | Người dùng cuối, key user, trainer, helpdesk. | Bộ dữ liệu học tập ổn định, có kịch bản và trạng thái đặt lại được. | Không gửi email/SMS thật, lập hóa đơn thật hoặc kết nối giao dịch thật ngoài phạm vi được duyệt. |
| **PROD** | Vận hành chính thức và ghi nhận giao dịch thật. | Người dùng đã được cấp quyền, đội vận hành và hỗ trợ được ủy quyền. | Dữ liệu chính thức của doanh nghiệp. | Không thử cấu hình, chạy script thử hoặc dùng tài khoản dùng chung không được kiểm soát. |

### 2.1. DEV — nơi xây dựng và thử nhanh

DEV thường được dùng để:

- Cấu hình phân hệ, biểu mẫu, workflow, trường dữ liệu và vai trò.
- Phát triển hoặc mở rộng theo thiết kế đã duyệt.
- Tạo dữ liệu giả để thử thao tác, rule, báo cáo và giao diện.
- Kiểm tra đơn vị (unit test), review code/config và khắc phục lỗi ban đầu.

DEV có thể thay đổi thường xuyên. Vì vậy, không dùng DEV làm bằng chứng duy nhất cho UAT hoặc làm nguồn phát hành production nếu chưa có cơ chế quản lý phiên bản và promotion. Những thay đổi thử nghiệm chưa được duyệt phải được tách khỏi gói release.

### 2.2. TEST/SIT — kiểm tra hệ thống và điểm giao

TEST/SIT cần tương đối ổn định trong một chu kỳ kiểm thử. Nó kiểm tra:

- Quy trình trong từng phân hệ và các luồng liên phòng ban.
- Giao diện ERP với ngân hàng thử nghiệm, CRM, HR, WMS, e-invoice sandbox hoặc hệ thống khác theo phạm vi.
- Dữ liệu nguồn/đích, mapping, trạng thái, chống gửi trùng, timeout và chạy lại.
- Vai trò, SoD, quyền ghi nhận, phê duyệt và truy cập dữ liệu.
- Hiệu năng, tải, lỗi, khôi phục và hồi quy khi phù hợp.

Mỗi vòng SIT phải gắn với **build, cấu hình, test data và test run ID** cụ thể. Nếu thay đổi build giữa chừng, phải ghi rõ test case nào cần chạy lại.

### 2.3. UAT — người dùng nghiệp vụ chấp nhận

UAT xác nhận hệ thống đáp ứng quy trình, chính sách và đầu ra đã được chủ nghiệp vụ duyệt. UAT thường dùng dữ liệu và vai trò gần với vận hành thực tế hơn DEV, nhưng vẫn phải tuân thủ chính sách bảo vệ dữ liệu và không phát sinh giao dịch thật.

Người dùng nghiệp vụ cần tự thực hiện các kịch bản trọng yếu: tạo/duyệt PO, nhận hàng, đối chiếu hóa đơn, ghi nhận công nợ, xử lý ngoại lệ, kiểm tra báo cáo và phân quyền. Đội triển khai có thể hỗ trợ, nhưng **process owner hoặc người được ủy quyền** mới là người chấp nhận kết quả nghiệp vụ.

### 2.4. TRAINING — môi trường thực hành ổn định

TRAINING nên có dữ liệu mẫu, bài tập, tài khoản theo vai trò và hướng dẫn theo đúng phiên bản dự kiến go-live. Người học cần có thể thực hành, mắc lỗi, làm lại và khôi phục bài tập mà không ảnh hưởng đến UAT hoặc production.

Nếu dùng chung một môi trường cho UAT và TRAINING, cần tách tenant/client/company hoặc bộ dữ liệu, phân quyền, lịch sử thao tác và thời gian đóng băng rõ ràng. Nếu không thể giữ được tính độc lập, nên tách môi trường để kết quả UAT không bị thay đổi do lớp đào tạo.

### 2.5. PROD — môi trường có dữ liệu và giao dịch thật

PROD là hệ thống chính thức. Thay đổi ở đây phải qua release/change management, có phê duyệt, kế hoạch triển khai, kiểm tra sau triển khai, backup/restore hoặc phương án khôi phục phù hợp. Tài khoản đặc quyền phải được hạn chế, theo dõi và sử dụng có mục đích.

Không dùng production để thử một quy tắc mới, nhập dữ liệu giả hoặc hướng dẫn người dùng. Nếu cần xác minh sự cố trên dữ liệu thật, phải có quy trình hỗ trợ được phê duyệt, giới hạn quyền, log và kiểm soát bảo vệ dữ liệu.

## 3. Kiến trúc môi trường và nguyên tắc cô lập

Tách môi trường phải được thiết kế từ tầng ứng dụng đến kết nối và dữ liệu. Mỗi môi trường cần có định danh rõ, chủ sở hữu và cấu hình có thể kiểm tra.

### 3.1. Các lớp cần tách

| Lớp | Yêu cầu |
|---|---|
| Ứng dụng/tenant | Phân biệt instance, tenant, company hoặc client; ghi rõ môi trường và phiên bản. |
| Cơ sở dữ liệu | Tách database/schema hoặc vùng dữ liệu theo kiến trúc sản phẩm; không để DEV ghi trực tiếp vào dữ liệu PROD. |
| Tài khoản và danh tính | Tài khoản, role, nhóm quyền và tài khoản dịch vụ theo môi trường; hạn chế dùng chung. |
| Mạng và endpoint | URL, API endpoint, webhook, IP allowlist, VPN, DNS và chứng thư theo môi trường. |
| Hàng đợi/tác vụ nền | Queue, scheduler, worker và job không được xử lý nhầm thông điệp của môi trường khác. |
| Tệp và lưu trữ | Bucket, thư mục, SFTP, backup và log có vùng riêng; kiểm soát chia sẻ và lưu giữ. |
| Dịch vụ ngoài | Sandbox/test endpoint cho ngân hàng, hóa đơn điện tử, email/SMS, CRM, HR hoặc nhà cung cấp. |
| Giám sát | Log, alert, dashboard, trace và thông tin định danh môi trường rõ ràng. |

### 3.2. Không để thử nghiệm tạo tác động thật

Các kết nối cần đặc biệt kiểm soát:

- **Ngân hàng/thanh toán:** TEST dùng sandbox hoặc dữ liệu mô phỏng; không gửi lệnh chi thật.
- **Hóa đơn điện tử:** dùng môi trường thử của nhà cung cấp; không phát hành hóa đơn thật từ UAT/Training.
- **Email/SMS:** chuyển tới hộp thư/số thử, mail sink hoặc chặn gửi ngoài; gắn nhãn rõ là thông báo thử.
- **CRM/HR/WMS:** dùng endpoint và dữ liệu riêng; không đồng bộ thay đổi giả sang hệ thống vận hành.
- **Nhà cung cấp/khách hàng:** không gửi PO, báo giá, thông báo hoặc tài liệu có hiệu lực tới đối tác thật từ môi trường không phải PROD.

Nếu một dịch vụ không có sandbox, phải có biện pháp cô lập khác được chủ dịch vụ và doanh nghiệp phê duyệt, ví dụ mock service, adapter giả lập hoặc danh sách cho phép rất hạn chế. Không tự ý dùng dịch vụ production với dữ liệu thử.

### 3.3. Định danh và cấu hình theo môi trường

Mỗi môi trường nên có một manifest hoặc hồ sơ cấu hình gồm:

- Environment ID, URL, owner, mục đích, mức độ quan trọng và thời gian sử dụng.
- Phiên bản ERP, module/add-on, build, schema và gói cấu hình.
- Database/tenant, endpoint tích hợp, queue, storage và scheduler.
- Nhóm người dùng, tài khoản dịch vụ, vai trò, chứng thư và nơi lưu secret.
- Chính sách dữ liệu, backup, refresh, log, retention và lịch bảo trì.
- Release hiện hành, lần triển khai gần nhất, thay đổi đang chờ và cách rollback.

Tên môi trường cần nhất quán trên giao diện, log và thông báo để người dùng nhận biết đang thao tác ở DEV, TEST, UAT, TRAINING hay PROD.

## 4. Quản lý dữ liệu giữa các môi trường

Dữ liệu là một trong những rủi ro lớn nhất khi tách môi trường ERP. Dữ liệu production có thể chứa thông tin khách hàng, nhà cung cấp, nhân viên, tài khoản ngân hàng, giá, hợp đồng, số dư và giao dịch. Sao chép dữ liệu thật sang TEST hoặc TRAINING mà không kiểm soát có thể làm lộ thông tin hoặc phát sinh nghĩa vụ lưu trữ ngoài dự kiến.

### 4.1. Chọn nguồn dữ liệu phù hợp

| Môi trường | Nguồn dữ liệu khuyến nghị | Kiểm soát |
|---|---|---|
| DEV | Dữ liệu giả, fixture, dataset nhỏ đã chuẩn hóa. | Có thể xóa/reset; không chứa secret hoặc thông tin thật không cần thiết. |
| TEST/SIT | Bộ dữ liệu tổng hợp hoặc dữ liệu đã che/mã hóa theo chính sách. | Có quan hệ khóa và trường hợp biên đủ để test; phiên bản dataset được ghi nhận. |
| UAT | Dữ liệu đại diện nghiệp vụ đã chuẩn bị và được phê duyệt. | Chỉ người được giao mới truy cập; dữ liệu nhạy cảm được giảm thiểu/che phù hợp. |
| TRAINING | Dataset học tập ổn định, có thể khôi phục. | Có tài khoản học viên, dữ liệu demo và reset sau khóa học. |
| PROD | Dữ liệu vận hành chính thức. | Backup, quyền, retention, audit và bảo vệ theo chính sách doanh nghiệp. |

### 4.2. Khi cần sao chép dữ liệu từ production

Chỉ thực hiện khi có căn cứ, phê duyệt và biện pháp phù hợp. Quy trình nên gồm:

1. Xác định mục đích cụ thể: tái hiện lỗi, kiểm thử hiệu năng, rehearsal migration hay UAT.
2. Chọn tập dữ liệu tối thiểu cần thiết và thời điểm snapshot.
3. Xác định trường nhạy cảm cần loại bỏ, che, token hóa hoặc thay thế; giữ quan hệ dữ liệu bằng khóa giả ổn định nếu cần.
4. Thực hiện che dữ liệu trong vùng kiểm soát, trước khi cấp quyền cho người dùng TEST/UAT/TRAINING.
5. Kiểm tra khả năng khôi phục định danh cá nhân hoặc thông tin tài chính từ dữ liệu đã xử lý; xác nhận biện pháp đủ theo chính sách.
6. Ghi người phê duyệt, người thực hiện, log, vị trí lưu, thời hạn giữ và cách xóa.
7. Kiểm tra lại kết nối để chắc chắn dữ liệu thử không thể kích hoạt dịch vụ hoặc giao dịch production.

**Masking không chỉ là thay tên hiển thị.** Cần xem xét số điện thoại, email, địa chỉ, mã số thuế, tài khoản ngân hàng, nội dung ghi chú, tệp đính kèm, log, bản sao lưu và dữ liệu trong hàng đợi. Nếu cần giữ tính nhất quán của khách hàng qua nhiều bảng, dùng phương pháp token hóa ổn định được phê duyệt, không dùng phép thay thế ngẫu nhiên khiến quan hệ bị hỏng.

### 4.3. Dữ liệu phải có phiên bản và vòng đời

Dataset kiểm thử nên ghi ID, nguồn, ngày snapshot, bộ lọc, cách che, phiên bản mapping, mục đích, owner và thời hạn. Khi dữ liệu thay đổi, test run phải tham chiếu đúng dataset đã dùng. Dữ liệu TRAINING cần reset theo lịch và sau mỗi lớp nếu bài học yêu cầu trạng thái ban đầu.

Không đồng bộ ngược giao dịch từ DEV/TEST/UAT/TRAINING về PROD. Nếu cần đưa kết quả kiểm thử thành dữ liệu chính thức, phải thực hiện qua quy trình migration/import được phê duyệt, đối soát và lưu dấu vết.

## 5. Quản lý cấu hình và phiên bản

ERP thường có nhiều loại thành phần thay đổi:

- **Cấu hình nghiệp vụ:** workflow, tham số mua hàng, tài khoản kế toán, thuế, kỳ, kho, đơn vị tính và quy tắc phê duyệt.
- **Mã nguồn/tùy chỉnh:** module, script, extension, report, API adapter và job nền.
- **Dữ liệu nền:** pháp nhân, danh mục, người dùng, vai trò, nhà cung cấp và khách hàng.
- **Dữ liệu giao dịch:** PO, receipt, invoice, journal, tồn kho và số dư.
- **Secret/kết nối:** mật khẩu, token, certificate, endpoint và khóa ký.

Không phải tất cả các loại này đều được chuyển giữa môi trường theo cùng một cách. Một gói release có thể chứa code và cấu hình đã chọn, nhưng **không nên chứa giao dịch thật hoặc secret của môi trường nguồn**.

### 5.1. Nguồn kiểm soát phiên bản

| Thành phần | Cách quản lý |
|---|---|
| Mã nguồn/tùy chỉnh | Version control, nhánh, tag/release, review và build có thể tái lập. |
| Cấu hình có thể xuất | Lưu gói cấu hình/manifest, so sánh khác biệt và gắn version; tránh sửa tay production không ghi nhận. |
| Schema/migration script | Quản lý phiên bản, thứ tự chạy, điều kiện tương thích và phương án phục hồi dữ liệu. |
| Role/permission | Ma trận quyền được duyệt, thay đổi qua quy trình và kiểm thử SoD. |
| Dữ liệu nền | Danh mục chuẩn theo từng pháp nhân; xác định trường dùng chung và trường địa phương. |
| Secret | Lưu trong kho bí mật được quản lý; cấp theo môi trường và không commit vào code hoặc file cấu hình công khai. |

### 5.2. Tránh drift giữa các môi trường

**Configuration drift** xảy ra khi DEV, TEST, UAT và PROD khác nhau ngoài các khác biệt được chủ ý quản lý. Ví dụ, một consultant sửa workflow trực tiếp ở UAT nhưng không đưa thay đổi về gói cấu hình; khi release lên PROD, hành vi khác với UAT đã ký.

Để hạn chế drift:

1. Có nguồn kiểm soát cho code và cấu hình.
2. Hạn chế chỉnh sửa trực tiếp trên môi trường sau khi đã baseline.
3. Ghi nhận thay đổi khẩn cấp ở PROD và đưa trở lại nguồn phiên bản để đồng bộ.
4. So sánh manifest/configuration trước các cổng SIT, UAT và production release.
5. Dùng cùng phiên bản gói khi triển khai lên các môi trường kế tiếp; chỉ thay endpoint/secret/giá trị môi trường được phép.
6. Kiểm tra dữ liệu nền và tham số theo từng pháp nhân để không ghi đè khác biệt địa phương hợp lệ.

## 6. Luồng promotion từ DEV đến PROD

**Promotion** là quá trình đưa một phiên bản code/cấu hình đã được kiểm tra qua các môi trường theo thứ tự. Mục tiêu là cùng một gói thay đổi được kiểm tra và phê duyệt trước khi tới production.

### 6.1. Luồng tham khảo

~~~text
DEV
  | cấu hình/phát triển + unit test + review
  v
Gói build/configuration có version
  |
  | triển khai có kiểm soát
  v
TEST / SIT
  | integration test + defect fix + regression
  v
UAT
  | process owner/key user xác nhận + sign-off
  v
TRAINING (theo lịch phát hành và kế hoạch đào tạo)
  | xác nhận tài liệu, tài khoản, dataset và bài học
  v
PROD
  | phê duyệt release + backup + cutover/deploy
  v
Smoke test + giám sát + hypercare
~~~

TRAINING không nhất thiết luôn phải nằm sau UAT theo thứ tự kỹ thuật; lớp đào tạo có thể diễn ra song song hoặc dùng một bản ổn định trước UAT nếu kế hoạch cho phép. Điều quan trọng là **phiên bản đào tạo phải được nhận diện**, tài liệu phải phù hợp với quy trình sẽ go-live và mọi thay đổi sau đó phải được đánh giá tác động tới nội dung học.

### 6.2. Điều kiện promotion

Trước khi đưa gói từ môi trường này sang môi trường kế tiếp, kiểm tra:

- Build/package ID, commit/tag và phiên bản cấu hình đúng.
- Các test bắt buộc ở môi trường trước đã đạt hoặc ngoại lệ được duyệt.
- Danh sách thay đổi và phụ thuộc đã được review.
- Schema/database migration tương thích với phiên bản đích.
- Secret, endpoint, tài khoản dịch vụ được thay theo cấu hình môi trường đích.
- Dữ liệu nền bắt buộc đã có và không bị ghi đè ngoài ý muốn.
- Có kế hoạch deploy, kiểm tra, rollback và người chịu trách nhiệm.
- Không có thay đổi chưa kiểm soát trong gói.

### 6.3. Không promotion dữ liệu giao dịch như promotion code

Code/config có thể được phát hành theo package. Dữ liệu giao dịch phải đi theo quy trình riêng:

- Dữ liệu thử được tạo lại hoặc nạp theo dataset có version.
- Dữ liệu master của production được chuẩn bị qua migration/import có kiểm soát.
- Giao dịch mở và số dư được chuyển theo cutover plan, đối soát và ký xác nhận.
- Không copy nguyên database TEST/UAT sang PROD để “đưa kết quả test lên thật”.

## 7. Quản lý refresh và reset môi trường

Môi trường TEST/UAT/TRAINING có thể cần làm mới dữ liệu hoặc reset sau nhiều vòng thử. Refresh là thao tác có rủi ro, đặc biệt khi nguồn dữ liệu là production hoặc khi môi trường đang chứa bằng chứng UAT.

### 7.1. Chính sách refresh

| Môi trường | Nguồn refresh | Tần suất/trigger | Điều kiện |
|---|---|---|---|
| DEV | Dataset giả hoặc fixture từ repository dữ liệu thử. | Theo nhánh phát triển hoặc khi cần tái lập. | Có thể reset, giữ đúng version và không chứa secret. |
| TEST/SIT | Dataset đã chuẩn bị hoặc snapshot đã che. | Trước vòng test lớn hoặc sau thay đổi schema/mapping. | Lưu test run cũ, snapshot và phiên bản dataset; thông báo QA. |
| UAT | Dataset UAT được duyệt. | Chỉ theo kế hoạch và sau khi process owner chấp thuận. | Không xóa bằng chứng, trạng thái hoặc dữ liệu đang dùng cho sign-off. |
| TRAINING | Dataset mẫu chuẩn. | Trước khóa học hoặc sau mỗi lớp cần reset. | Giữ bài tập, tài khoản và tài liệu đúng phiên bản. |
| PROD | Không refresh từ môi trường khác. | Backup/restore theo chính sách vận hành. | Mọi khôi phục phải theo incident/DR/change process và thẩm quyền. |

### 7.2. Checklist trước khi refresh

1. Xác nhận đúng environment ID, nguồn và đích; có người yêu cầu và người phê duyệt.
2. Xác định dữ liệu sẽ mất, cần giữ và bằng chứng cần lưu trước thao tác.
3. Sao lưu hoặc snapshot theo mức rủi ro; kiểm tra khả năng khôi phục.
4. Chặn người dùng/tác vụ nền có thể ghi trong lúc refresh.
5. Chạy che dữ liệu nếu lấy nguồn từ production; xác minh sau che.
6. Cấp lại endpoint, secret và tài khoản phù hợp với môi trường đích.
7. Kiểm tra email, SMS, ngân hàng, hóa đơn, webhook, scheduler và queue không thể kích hoạt giao dịch thật.
8. Chạy smoke test sau refresh, xác nhận quyền, dữ liệu và trạng thái môi trường.
9. Thông báo môi trường sẵn sàng; ghi log, người thực hiện và thời gian.

**Không refresh UAT giữa vòng ký nghiệm thu** nếu chưa lưu bằng chứng và chưa được chủ UAT chấp thuận. Nếu UAT cần dữ liệu mới, tạo một baseline/test cycle mới và xác định lại kết quả nào còn hiệu lực.

## 8. Quản lý phát hành (release management)

Một release ERP có thể bao gồm code, cấu hình, workflow, giao diện, báo cáo, migration script và thay đổi quyền. Vì vậy, release phải được quản lý như một gói thay đổi có tác động nghiệp vụ và vận hành.

### 8.1. Nội dung của release package

- Release ID, phiên bản ứng dụng/build, package ID và ngày dự kiến.
- Danh sách CR/defect/feature được bao gồm và liên kết baseline.
- Các module, code, config, report, API, schema và script thay đổi.
- Phụ thuộc, điều kiện trước khi triển khai và tương thích với dữ liệu hiện tại.
- Kết quả unit/SIT/UAT/regression và các ngoại lệ đã duyệt.
- Runbook deploy, thứ tự triển khai, thời lượng và người thực hiện.
- Backup, rollback/forward-fix, điều kiện dừng và người ra quyết định.
- Smoke test, giám sát, liên hệ hỗ trợ và tiêu chí thành công sau release.

### 8.2. Quy trình release tham khảo

1. **Đề nghị release:** xác định phạm vi, lý do, thời điểm và hệ thống chịu ảnh hưởng.
2. **Đánh giá:** kiểm tra nội dung gói, phụ thuộc, rủi ro, bảo mật, dữ liệu, downtime và người dùng bị ảnh hưởng.
3. **Phê duyệt:** release manager/CCB hoặc cấp có thẩm quyền chấp thuận theo governance.
4. **Chuẩn bị:** backup, kiểm tra điều kiện, thông báo, đóng băng thay đổi và xác nhận đội trực.
5. **Triển khai:** thực hiện đúng runbook, ghi log, kiểm tra từng bước và không bỏ qua checkpoint.
6. **Xác minh:** smoke test, đối soát, kiểm tra quyền, tích hợp và giao dịch trọng yếu.
7. **Quyết định:** tiếp tục, giữ hệ thống ở chế độ hạn chế, rollback hoặc kích hoạt phương án khắc phục.
8. **Đóng release:** cập nhật phiên bản, kết quả, incident, bài học và tài liệu vận hành.

### 8.3. Release freeze

Trước cutover hoặc kỳ đóng sổ quan trọng, doanh nghiệp có thể thiết lập **release freeze**: chỉ cho phép thay đổi khẩn cấp đã được phê duyệt. Freeze phải có thời điểm bắt đầu/kết thúc, phạm vi môi trường và quy trình ngoại lệ. Không nên khóa mọi hoạt động bảo trì mà không có cơ chế xử lý lỗ hổng bảo mật hoặc sự cố nghiêm trọng.

## 9. Rollback, phục hồi và tính toàn vẹn dữ liệu

Rollback trong ERP không đơn giản là cài lại phiên bản phần mềm. Một release có thể đã tạo giao dịch, thay schema, thay mapping hoặc gửi thông điệp tới hệ thống ngoài. Vì vậy cần phân biệt:

- **Rollback ứng dụng/code:** quay về package trước nếu tương thích với schema và dữ liệu hiện tại.
- **Rollback cấu hình:** khôi phục cấu hình đã lưu hoặc áp dụng cấu hình bù có kiểm soát.
- **Database restore:** phục hồi bản sao lưu; có thể làm mất giao dịch phát sinh sau thời điểm backup nếu không có phương án bảo toàn.
- **Forward fix:** sửa lỗi bằng release mới khi rollback không an toàn hoặc không thể đảo giao dịch đã phát sinh.
- **Business reversal:** đảo/điều chỉnh chứng từ theo nghiệp vụ và quy tắc kế toán, không xóa lịch sử tùy tiện.

### 9.1. Nội dung rollback plan

| Thành phần | Câu hỏi |
|---|---|
| Trigger | Lỗi nào, thời gian nào hoặc tác động nào khiến phải dừng/rollback? |
| Authority | Ai có quyền quyết định rollback hoặc tiếp tục với điều kiện? |
| Điểm khôi phục | Backup/snapshot nào, thời điểm và cách kiểm tra tính dùng được? |
| Phạm vi | Ứng dụng, schema, cấu hình, queue, file hay hệ thống ngoài nào bị tác động? |
| Giao dịch phát sinh | Xử lý chứng từ đã tạo, thông điệp đã gửi, hóa đơn/chi tiền hoặc hàng đã xuất ra sao? |
| Trình tự | Ai dừng ghi, ai khôi phục, ai đối soát và ai cho phép mở lại? |
| Bằng chứng | Log, backup verification, reconciliation, sign-off và incident record. |

### 9.2. RTO và RPO

- **RTO (Recovery Time Objective):** mục tiêu thời gian khôi phục dịch vụ sau gián đoạn.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa tính theo thời gian mà doanh nghiệp chấp nhận trong kịch bản khôi phục.

Hai chỉ tiêu cần được chủ hệ thống và chủ nghiệp vụ xác nhận theo mức quan trọng, kiến trúc và khả năng backup/replication. Không lấy thông số mặc định của nhà cung cấp làm cam kết nếu chưa kiểm thử khôi phục.

### 9.3. Thử phục hồi

Kế hoạch backup chỉ đáng tin khi có thử restore. Cần ghi phiên bản backup, thời gian, môi trường phục hồi, thời lượng, tính toàn vẹn, kiểm tra ứng dụng, quyền, tích hợp và đối soát giao dịch. Với ERP có nhiều hệ thống liên quan, phục hồi database ERP nhưng không đồng bộ hàng đợi hoặc hệ thống ngoài có thể gây giao dịch thiếu hoặc lặp.

## 10. Quản lý quyền và thay đổi theo môi trường

| Vai trò | DEV | TEST/SIT | UAT | TRAINING | PROD |
|---|---|---|---|---|---|
| Developer/consultant | Quyền phát triển/cấu hình theo nhiệm vụ. | Triển khai build hoặc hỗ trợ lỗi theo quyền. | Quyền hỗ trợ hạn chế, có log; không tự ký UAT. | Có thể hỗ trợ trainer. | Không có quyền thường trực; truy cập khẩn cấp theo phê duyệt. |
| QA/tester | Tạo dữ liệu thử và kiểm tra. | Quyền chạy test, ghi defect, xem log phù hợp. | Có thể hỗ trợ test nhưng không thay process owner. | Không mặc định cần quyền. | Không có quyền tác nghiệp sản xuất trừ nhiệm vụ được duyệt. |
| Key user/process owner | Có thể xem prototype. | Xác nhận nghiệp vụ SIT theo vai trò. | Thực hiện và ký UAT. | Học/thực hành hoặc hướng dẫn. | Tác nghiệp theo quyền chính thức. |
| Trainer | Có thể chuẩn bị tài liệu. | Có thể kiểm tra kịch bản đào tạo. | Không thay đổi dữ liệu UAT đã khóa. | Quản lý lớp và tài khoản học viên. | Không cần quyền giao dịch nếu không có nhiệm vụ vận hành. |
| System administrator | Quản trị môi trường được giao. | Quản trị theo phạm vi. | Quản trị theo phạm vi. | Quản trị theo phạm vi. | Quyền đặc quyền hạn chế, phê duyệt, MFA và audit theo chính sách. |

Ma trận chỉ là khung tham khảo. Quyền thực tế phải theo SoD, chính sách truy cập, yêu cầu bảo mật và phân quyền của doanh nghiệp. Tài khoản dịch vụ cần có owner, secret riêng theo môi trường, quyền tối thiểu, thời hạn và cơ chế xoay vòng/thu hồi.

### 10.1. Truy cập hỗ trợ production

Khi đối tác cần hỗ trợ PROD:

1. Có ticket/incident và lý do cụ thể.
2. Xác định người phê duyệt phía doanh nghiệp, phạm vi và thời hạn truy cập.
3. Cấp quyền tối thiểu, có giám sát và log; dùng MFA hoặc cơ chế mạnh tương ứng.
4. Hạn chế truy cập dữ liệu không liên quan; che thông tin nhạy cảm khi có thể.
5. Thu hồi quyền sau công việc và review hành động đã thực hiện.
6. Đưa thay đổi hợp lệ trở lại nguồn version control/configuration để tránh drift.

## 11. Ví dụ thực hành: phát hành thay đổi quy trình nhận hàng

**Bối cảnh giả định:** Doanh nghiệp phân phối triển khai ERP cho pháp nhân TM01, kho K01. Sau vòng SIT, nhóm dự án bổ sung kiểm tra bắt buộc mã lô khi nhận một nhóm hàng. Thay đổi đã được chấp thuận và có CR riêng; bài này tập trung vào cách đưa thay đổi qua các môi trường, không đánh giá lại nội dung nghiệp vụ của CR.

### 11.1. Đường đi của thay đổi

| Môi trường | Việc thực hiện | Bằng chứng trước khi chuyển |
|---|---|---|
| DEV | Cấu hình trường mã lô, validation, quyền và thông báo lỗi. | Package/version, unit test, review và ảnh cấu hình. |
| TEST/SIT | Kiểm tra nhận có mã lô, thiếu mã lô, lô trùng, giao diện gửi lại và ảnh hưởng tồn kho. | Test run ID, log, kết quả đối soát và defect đã xử lý. |
| UAT | Key user kho nhận hàng theo quy trình thực tế; kế toán kiểm tra chứng từ liên quan. | UAT sign-off, dữ liệu test và bằng chứng theo vai trò. |
| TRAINING | Cập nhật bài học, hướng dẫn nhập mã lô và tài khoản thực hành. | Tài liệu phiên bản mới, danh sách lớp và kết quả thực hành. |
| PROD | Release theo cửa sổ đã duyệt, backup, triển khai và smoke test. | Release approval, deploy log, smoke test, đối soát và quyết định mở tác nghiệp. |

### 11.2. Điều kiện trước production release

- Gói triển khai có version và chỉ chứa thay đổi đã được phê duyệt.
- SIT đạt, UAT được process owner ký; lỗi chặn đã đóng.
- Dataset migration/production master data có mã lô hợp lệ theo phạm vi; không tự sao chép dữ liệu UAT.
- Người dùng kho đã được đào tạo và quyền nhập/sửa/duyệt mã lô đúng SoD.
- Kế hoạch rollback hoặc forward fix có đánh giá tác động tới giao dịch đã nhận.
- Kho, kế toán, IT, đối tác và helpdesk có người trực.

### 11.3. Kiểm tra sau phát hành

Thực hiện giao dịch nhận thử theo quy trình production được phê duyệt, kiểm tra mã lô, tồn kho, chứng từ kế toán và báo cáo. Nếu hệ thống không chặn trường hợp thiếu mã lô như yêu cầu, giữ phạm vi tác nghiệp bị ảnh hưởng, ghi incident và thực hiện phương án khắc phục đã duyệt. Không tạo hàng loạt giao dịch giả trong PROD để thử.

## 12. Checklist trước mỗi lần phát hành

### 12.1. Trước khi promotion vào TEST/SIT hoặc UAT

- [ ] Đúng môi trường, build, package và phiên bản cấu hình.
- [ ] Danh sách thay đổi, CR, phụ thuộc và phạm vi kiểm thử đã được review.
- [ ] Dữ liệu test có nguồn, version, owner và biện pháp che phù hợp.
- [ ] Endpoint, tài khoản dịch vụ, queue, email/SMS và scheduler trỏ đúng sandbox.
- [ ] Vai trò và quyền theo môi trường được xác minh.
- [ ] Có test case, expected result, người chạy và tiêu chí pass/fail.
- [ ] Có snapshot/backup nếu thao tác có nguy cơ làm mất dữ liệu thử.
- [ ] Kết quả test trước và các lỗi mở được ghi nhận.

### 12.2. Trước production release

- [ ] Release package có ID/version, danh sách nội dung và người chịu trách nhiệm.
- [ ] SIT/UAT, regression và các cổng nghiệm thu liên quan đã đạt.
- [ ] Không còn blocker; ngoại lệ được duyệt đúng thẩm quyền và có owner/hạn.
- [ ] Dữ liệu production/migration đã được chuẩn bị và đối soát.
- [ ] Quyền production, secret, endpoint, certificate và tài khoản dịch vụ đã được kiểm tra.
- [ ] Backup và khả năng restore/rollback đã được xác minh theo kế hoạch.
- [ ] Runbook, downtime, thông báo, freeze, đội trực và escalation đã sẵn sàng.
- [ ] Smoke test, đối soát sau triển khai và tiêu chí dừng đã rõ.
- [ ] Có người có thẩm quyền ra quyết định tiếp tục, giữ hoặc rollback.

### 12.3. Sau production release

- [ ] Build/version thực tế khớp release đã duyệt.
- [ ] Smoke test các luồng trọng yếu đạt.
- [ ] Không có giao dịch trùng, lỗi queue hoặc đồng bộ sai môi trường.
- [ ] Quyền người dùng và tài khoản hỗ trợ đúng.
- [ ] Báo cáo, tồn kho, công nợ và dữ liệu liên quan được kiểm tra theo phạm vi.
- [ ] Incident/defect phát sinh có owner, mức độ và thời hạn.
- [ ] Release record, log, cấu hình và tài liệu vận hành được cập nhật.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ tạo nhiều URL nhưng dùng chung database và endpoint. | Thử nghiệm có thể tác động giao dịch thật. | Cô lập cả dữ liệu, quyền, queue, mạng và dịch vụ ngoài. |
| Sao chép dữ liệu PROD nguyên trạng sang UAT/TRAINING. | Lộ thông tin nhạy cảm và vi phạm chính sách dữ liệu. | Tối thiểu hóa, masking/tokenization, phê duyệt và kiểm tra sau che. |
| Sửa trực tiếp UAT nhưng không đưa về version control. | UAT và PROD khác cấu hình. | Quản lý package/config version và kiểm soát promotion. |
| Dùng tài khoản admin cho mọi người test. | Không phát hiện lỗi SoD và quyền người dùng. | UAT theo vai trò thật, test quyền và lưu audit. |
| Cho TRAINING dùng chung dữ liệu UAT đang ký. | Người học thay đổi bằng chứng hoặc trạng thái UAT. | Tách dataset/tenant hoặc lịch freeze và reset được duyệt. |
| Để TEST gửi email, SMS, lệnh ngân hàng hoặc hóa đơn thật. | Tạo nghĩa vụ hoặc thông báo thật ngoài ý muốn. | Sandbox/mock, chặn egress và xác minh endpoint. |
| Chỉ backup mà chưa từng thử restore. | Không biết có thể khôi phục trong thời gian yêu cầu không. | Thực hiện restore test, ghi RTO/RPO thực tế và kết quả. |
| Rollback code nhưng bỏ qua giao dịch đã phát sinh. | Dữ liệu và hệ thống ngoài mất đồng bộ. | Phân tích business reversal, queue, database và forward-fix. |
| Release không có người quyết định dừng. | Không kiểm soát được khi smoke test thất bại. | Chỉ định authority, trigger và runbook trước triển khai. |

## 14. Checklist thiết kế môi trường và phát hành ERP

Trước khi chốt kiến trúc hoặc vận hành rollout, xác nhận:

- [ ] Có mục đích, owner, ID và ranh giới rõ cho DEV, TEST/SIT, UAT, TRAINING và PROD.
- [ ] Ứng dụng, database/tenant, user/role, network, queue, file storage và endpoint được cô lập phù hợp.
- [ ] Mỗi môi trường có phiên bản ERP, module, cấu hình, build và release record có thể truy vết.
- [ ] Dữ liệu có nguồn, mục đích, phân loại nhạy cảm, masking, retention và quy trình refresh/reset.
- [ ] Không có đồng bộ ngược từ môi trường thử sang PROD; giao dịch thật chỉ qua quy trình được duyệt.
- [ ] Có nguồn version control cho code/config và cách promotion không làm mất khác biệt địa phương hợp lệ.
- [ ] Secret và tài khoản dịch vụ được tách, quản lý an toàn và cấp quyền tối thiểu.
- [ ] Có chính sách kết nối sandbox/mock cho ngân hàng, hóa đơn, email/SMS và hệ thống ngoài.
- [ ] Release package có ID, nội dung, phụ thuộc, test evidence, phê duyệt, runbook và rollback plan.
- [ ] Backup/restore được thử; RTO/RPO phù hợp mức quan trọng và được chủ hệ thống xác nhận.
- [ ] UAT, TRAINING và PROD có trách nhiệm riêng; kết quả UAT và đào tạo được bảo vệ khỏi refresh ngoài kế hoạch.
- [ ] Có quy trình hỗ trợ production, quyền khẩn cấp, audit và thu hồi quyền đối tác.
- [ ] Smoke test, hypercare, incident, đối soát và bàn giao vận hành được chuẩn bị.

**Kết quả cần đạt:** môi trường phát triển, kiểm thử, UAT, đào tạo và production phải có mục đích, dữ liệu, quyền, kết nối và quy trình thay đổi riêng; phiên bản được promotion có kiểm soát và mọi lần phát hành có bằng chứng kiểm thử, phê duyệt, khôi phục và xác nhận sau triển khai. Khi đó, nhóm dự án có thể phát triển và xác nhận giải pháp ERP mà vẫn bảo vệ dữ liệu, giao dịch và hoạt động vận hành chính thức.
