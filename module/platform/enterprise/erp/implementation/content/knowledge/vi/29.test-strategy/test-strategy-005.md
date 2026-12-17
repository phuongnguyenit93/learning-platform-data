# Phân công người thực hiện, người xác nhận và môi trường

## 1. Mục tiêu và phạm vi

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lựa chọn giải pháp ERP, khảo sát chênh lệch, thiết kế quy trình, tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Chiến lược kiểm thử cần xác định ai chuẩn bị và thực hiện từng phép thử, ai kiểm tra độc lập kết quả, ai chịu trách nhiệm nghiệp vụ, môi trường nào được sử dụng và điều kiện nào cho phép chuyển sang giai đoạn tiếp theo.

ERP liên kết nhiều bộ phận và nhiều loại dữ liệu. Một thay đổi ở cấu hình mua hàng có thể ảnh hưởng tồn kho, công nợ phải trả, thuế, ngân sách, sổ cái và báo cáo. Vì vậy, kiểm thử không thể chỉ giao cho đội kỹ thuật hoặc chỉ dựa vào người dùng cuối. Cần phân công theo năng lực và trách nhiệm, đồng thời bảo đảm người xác nhận có đủ độc lập để đánh giá kết quả.

Bài học tập trung vào ba nội dung:
- **Phân công người thực hiện:** ai thiết kế test, chuẩn bị dữ liệu, chạy test, ghi nhận bằng chứng và xử lý lỗi.
- **Phân công người xác nhận:** ai xác nhận kỹ thuật, nghiệp vụ, dữ liệu, kiểm soát và quyết định nghiệm thu.
- **Phân công môi trường:** test nào chạy ở DEV, SIT, UAT, Pre-production, Production và môi trường huấn luyện; dữ liệu nào được phép dùng; cách quản lý refresh, truy cập và thay đổi.

Sau bài này, người học có thể xây dựng ma trận trách nhiệm kiểm thử, xác định quyền quyết định và cơ chế độc lập, lập kế hoạch môi trường, tổ chức bàn giao giữa các vòng kiểm thử và thiết lập tiêu chí exit/go-no-go.

## 2. Vì sao cần tách người thực hiện và người xác nhận?

Người thực hiện tập trung chứng minh hệ thống xử lý đúng theo kịch bản. Người xác nhận đánh giá bằng chứng có đủ để kết luận yêu cầu đã đạt hay chưa. Hai vai trò có thể trao đổi và phối hợp, nhưng không nên mặc nhiên coi một người vừa chạy test vừa tự phê duyệt kết quả trọng yếu.

Ví dụ, consultant cấu hình quy tắc thuế và chạy test hóa đơn. Người này có thể ghi nhận kết quả kỹ thuật, nhưng Finance/Tax Owner phải xác nhận thuế, tài khoản và cách xử lý phù hợp chính sách. Tương tự, Data Migration Lead có thể chạy tải dữ liệu, nhưng Data Owner hoặc Finance Controller cần xác nhận dữ liệu được chuyển đúng và đầy đủ.

Việc phân tách giúp:
- Giảm nguy cơ bỏ qua lỗi do người thực hiện quá quen với cấu hình.
- Xác định rõ ai chịu trách nhiệm về kết quả kỹ thuật và ai chịu trách nhiệm về ý nghĩa nghiệp vụ.
- Bảo đảm người dùng thực tế tham gia xác nhận quy trình.
- Tạo bằng chứng độc lập cho nghiệm thu, kiểm toán và go-live.
- Tránh xung đột lợi ích trong các kiểm soát quan trọng như thanh toán, phân quyền, bút toán và dữ liệu chủ.

Không phải mọi test nhỏ đều cần nhiều chữ ký. Mức độc lập phải tương xứng với rủi ro, tác động tài chính, dữ liệu nhạy cảm và yêu cầu kiểm soát của doanh nghiệp.

## 3. Các vai trò chính trong kiểm thử ERP

Tên chức danh có thể khác giữa các dự án. Điều quan trọng là xác định trách nhiệm và quyền quyết định, không phụ thuộc tên gọi.

| Vai trò | Trách nhiệm chính |
|---|---|
| Executive Sponsor / Steering Committee | Bảo trợ, giải quyết xung đột nguồn lực, quyết định go/no-go theo thẩm quyền. |
| Project Manager | Kế hoạch tổng thể, nguồn lực, tiến độ, phụ thuộc, rủi ro và báo cáo. |
| Test Manager / Test Lead | Test strategy, test plan, coverage, lịch chạy, defect triage và test status. |
| Business Process Owner | Định nghĩa quy trình mục tiêu, tiêu chí nghiệp vụ và chấp nhận quy trình. |
| Key User / UAT Tester | Chạy kịch bản theo vai trò người dùng, xác nhận tính phù hợp và khả năng sử dụng. |
| Functional Consultant | Cấu hình, giải thích thiết kế, chuẩn bị test script và hỗ trợ phân tích lỗi. |
| Technical / Development Lead | Phát triển, unit test, code review, technical fix và technical evidence. |
| Integration Lead | Kiểm thử API, middleware, file, event, retry, mapping và interface monitoring. |
| Data Migration Lead | Mapping, tải dữ liệu, kiểm tra số dòng, log và xử lý lỗi migration. |
| Data Owner / Data Steward | Xác nhận chất lượng, định nghĩa, mapping và tính đúng của dữ liệu thuộc miền. |
| Security / IAM Lead | Role design, SoD, quyền truy cập và kiểm thử bảo mật. |
| Environment / Basis / Platform Lead | Cấp phát, cấu hình, refresh, backup, kết nối và ổn định môi trường. |
| Finance / Control Owner | Xác nhận GL, AR/AP, thuế, kỳ, kiểm soát và đối soát tài chính. |
| Operations / Support Lead | Xác nhận runbook, giám sát, xử lý sự cố và khả năng vận hành. |
| Independent QA / Internal Control | Rà soát độc lập theo phạm vi, phương pháp và yêu cầu kiểm soát. |

Một người có thể giữ nhiều vai trò trong dự án nhỏ, nhưng cần ghi rõ xung đột trách nhiệm và cách bù đắp. Ví dụ, nếu không đủ nhân lực để tách người chạy và người review, có thể yêu cầu Process Owner hoặc QA độc lập kiểm tra bằng chứng trước khi đóng test trọng yếu.

## 4. Phân biệt các loại trách nhiệm

Cần phân biệt người làm, người chịu trách nhiệm cuối, người được tham vấn và người nhận thông tin.

- **Responsible (R):** trực tiếp thực hiện công việc và tạo đầu ra.
- **Accountable (A):** chịu trách nhiệm cuối cùng và có quyền chấp nhận trong phạm vi được giao.
- **Consulted (C):** cung cấp ý kiến/chuyên môn trước quyết định.
- **Informed (I):** được thông báo về trạng thái hoặc kết quả.

Mỗi hoạt động nên có một Accountable rõ ràng. Có thể có nhiều Responsible, Consulted hoặc Informed. Không để một công việc quan trọng không có người chịu trách nhiệm cuối, hoặc có nhiều người cùng nghĩ người khác sẽ quyết định.

### 4.1. Ví dụ RACI cho kiểm thử

| Hoạt động | Test Lead | Functional/Technical | Process Owner | Key User | Data Owner | Security/IAM | PM |
|---|---|---|---|---|---|---|---|
| Phê duyệt test strategy | R | C | C | I | C | C | A |
| Thiết kế test case | A/R | R | C | C | C | C | I |
| Unit test | C | A/R | I | I | I | C | I |
| SIT | A | R | C | C | C | C | I |
| UAT scenario | R | C | A | R | C | C | I |
| UAT sign-off nghiệp vụ | C | C | A | R | C | C | I |
| Migration reconciliation | C | R | C | I | A/R | I | I |
| Security/SoD test | C | C | C | I | I | A/R | I |
| Defect triage | A/R | R | C | C | C | C | I |
| Go/no-go recommendation | R | C | C | C | C | C | A |

RACI là ví dụ khung. Dự án phải điều chỉnh theo mô hình quản trị, quy mô và quyền hạn thực tế. Sign-off của từng domain vẫn thuộc owner được chỉ định; RACI tổng không làm mất trách nhiệm chuyên môn đó.

## 5. Phân công theo cấp kiểm thử

Các cấp kiểm thử cần người thực hiện và người xác nhận khác nhau tùy mục tiêu.

| Cấp kiểm thử | Người thực hiện chính | Người xác nhận chính | Mục tiêu |
|---|---|---|---|
| Unit test | Developer/Configurator | Technical Lead hoặc peer reviewer | Kiểm tra thành phần nhỏ và logic cấu hình. |
| System/Functional test | Functional Consultant | Functional Lead/Process Owner theo nghiệp vụ | Kiểm tra chức năng trong một module. |
| SIT | Integration/Test Team | Test Lead và Integration Owner | Kiểm tra luồng xuyên hệ thống. |
| Data Migration test | Migration Team | Data Owner/Finance/Operations Owner | Xác nhận dữ liệu và số dư. |
| Security/SoD test | Security/IAM Team | Security Owner và Control Owner | Xác nhận quyền và kiểm soát. |
| UAT | Key User/Business Tester | Business Process Owner | Xác nhận hệ thống đáp ứng quy trình thực tế. |
| Regression test | QA/Functional/Automation Team | Test Lead và domain owner theo phạm vi | Bảo đảm thay đổi không làm hỏng chức năng đã đạt. |
| Performance test | Performance/Technical Team | Architecture/Operations Owner | Xác nhận tải, thời gian đáp ứng và khả năng mở rộng. |
| Cutover rehearsal | Cutover Team và domain teams | Cutover Manager/Steering Committee | Chứng minh kế hoạch chuyển đổi có thể thực hiện. |
| Operational readiness test | Operations/Support Team | Service Owner | Xác nhận giám sát, hỗ trợ và khôi phục. |

Không dùng kết quả unit test thay cho SIT hoặc UAT. Unit test có thể chứng minh một hàm xử lý đúng, nhưng không chứng minh luồng order-to-cash, procure-to-pay hoặc record-to-report hoạt động xuyên phòng ban.

## 6. Vai trò người thực hiện test

Người thực hiện chịu trách nhiệm tạo bằng chứng đủ để người khác có thể xem lại và tái hiện.

### 6.1. Trước khi chạy

- Đọc test case, requirement ID và expected result.
- Kiểm tra đúng môi trường, build, configuration và test data version.
- Xác nhận quyền truy cập theo vai trò.
- Kiểm tra phụ thuộc như master data, interface, batch và service.
- Ghi nhận điều kiện đầu vào và trạng thái ban đầu.
- Không tự thay expected result để làm cho test pass.

### 6.2. Trong khi chạy

- Thực hiện đúng bước và ghi timestamp.
- Ghi input, transaction/document ID và user role.
- Lưu screenshot, log, API response hoặc báo cáo theo yêu cầu.
- Ghi actual result và so với expected result.
- Dừng khi phát hiện tác động ngoài dự kiến hoặc dữ liệu có nguy cơ bị ghi sai.
- Tạo defect/incident với mức độ và bằng chứng ban đầu.

### 6.3. Sau khi chạy

- Đánh dấu Pass/Fail/Blocked/Not Run theo tiêu chí.
- Gắn bằng chứng với test run ID.
- Ghi defect ID nếu không đạt.
- Không tự đóng lỗi trọng yếu nếu chưa có review.
- Bàn giao kết quả cho người xác nhận.
- Dọn dữ liệu thử theo quy trình và giữ lại bằng chứng cần thiết.

Người chạy test không được dùng tài khoản của người khác hoặc mượn quyền admin để vượt bước kiểm soát. Nếu test cần quyền đặc biệt, phải có cấp quyền tạm thời được phê duyệt và log đầy đủ.

## 7. Vai trò người xác nhận và reviewer độc lập

Người xác nhận không chỉ kiểm tra dấu Pass. Họ phải xác định test đã kiểm tra đúng yêu cầu và có đủ bằng chứng.

Người xác nhận cần kiểm tra:
1. Requirement và test case có liên kết rõ không?
2. Môi trường/build có đúng phiên bản cần kiểm tra không?
3. Test data có đại diện và đúng phạm vi không?
4. Actual result có bằng chứng độc lập hay chỉ là mô tả?
5. Có kiểm tra hậu điều kiện trong ERP và hệ thống liên quan không?
6. Có defect mở hoặc ngoại lệ ảnh hưởng kết luận không?
7. Người chạy có đúng quyền và vai trò không?
8. Kết quả có đủ để chấp nhận theo tiêu chí đã duyệt không?

### 7.1. Các lớp xác nhận

- **Technical review:** kiểm tra log, response, cấu hình, interface và lỗi kỹ thuật.
- **Data validation:** kiểm tra số dòng, khóa, số dư, mapping và đối soát.
- **Business acceptance:** xác nhận quy trình, kết quả và ngoại lệ phù hợp nghiệp vụ.
- **Control/security review:** xác nhận phân quyền, SoD, audit và kiểm soát.
- **Release approval:** quyết định cho phép chuyển môi trường hoặc go-live theo governance.

Một chữ ký UAT không thay thế security sign-off hoặc data reconciliation sign-off nếu các phần đó thuộc phạm vi nghiệm thu riêng.

## 8. Người xác nhận theo miền nghiệp vụ

ERP cần chủ sở hữu xác nhận theo từng miền, vì mỗi miền có tiêu chí khác nhau.

| Miền | Người thực hiện | Người xác nhận |
|---|---|---|
| Order-to-cash | Sales consultant, AR tester, warehouse/integration tester | Sales Process Owner, AR Owner, Warehouse Owner |
| Procure-to-pay | Procurement consultant, AP tester, receiving tester | Procurement Owner, AP Owner, Inventory Owner |
| Record-to-report | Finance consultant, GL tester | Finance Controller, GL Owner |
| Inventory/Warehouse | WMS/Inventory tester, key user | Warehouse/Inventory Owner |
| Fixed assets | Asset Accounting tester | Asset Accounting Owner |
| Bank/payment | Treasury/Bank integration tester | Treasury Owner, AP/Finance Control Owner |
| HR/payroll nếu thuộc scope | HRIS/payroll tester | HR Owner, Payroll/Finance Owner |
| Reporting/analytics | BI/Data tester | KPI Owner, Data Owner, Finance/Operations Owner |
| Security/IAM | IAM tester | Security Owner, Process Control Owner |

Nếu một quy trình liên quan nhiều owner, cần chữ ký theo phần trách nhiệm và một người tổng hợp kết quả. Không yêu cầu một owner xác nhận lĩnh vực mà họ không có chuyên môn hoặc quyền hạn.

## 9. Phân tách trách nhiệm và SoD trong kiểm thử

Kiểm thử cũng phải tuân thủ Separation of Duties (SoD), nhất là với tài chính, thanh toán, master data và quyền truy cập.

Ví dụ:
- Người tạo nhà cung cấp không tự xác minh và phê duyệt thay đổi tài khoản ngân hàng.
- Người lập payment không tự duyệt payment.
- Developer không tự approve thay đổi production của chính mình.
- Người thực hiện migration không tự ký độc lập toàn bộ kết quả migration.
- Người tạo role không tự phê duyệt quyền truy cập của mình.
- Người quản trị môi trường không tự chấp nhận ngoại lệ nghiệp vụ chỉ vì đã khắc phục lỗi kỹ thuật.

Trong môi trường thử, có thể dùng role test account được quản trị, nhưng phải phản ánh đúng ma trận quyền dự kiến và giữ được log. Không dùng tài khoản siêu người dùng cho mọi kịch bản vì kết quả sẽ không chứng minh phân quyền thực tế.

Nếu dự án nhỏ không thể tách hoàn toàn, dùng kiểm soát bù đắp: reviewer độc lập, log bất biến, phê duyệt hai cấp hoặc giám sát của Control Owner. Ghi rõ giới hạn và người chấp nhận rủi ro.

## 10. Chiến lược môi trường kiểm thử

Mỗi môi trường cần có mục đích, owner, phiên bản, loại dữ liệu, quyền, kết nối và điều kiện sử dụng.

| Môi trường | Mục đích chính | Người dùng chính | Dữ liệu điển hình |
|---|---|---|---|
| DEV | Phát triển, cấu hình, unit test. | Developer, configurator. | Dữ liệu giả lập hoặc đã mask. |
| SIT | Kiểm thử tích hợp, luồng xuyên module/hệ thống. | Integration team, functional team, QA. | Bộ dữ liệu tích hợp được kiểm soát. |
| UAT | Người dùng nghiệp vụ xác nhận quy trình. | Key User, Process Owner, Data Owner. | Dữ liệu đại diện, đã phê duyệt và bảo vệ. |
| Pre-production | Diễn tập cutover, kiểm tra cấu hình gần production, readiness. | Cutover, Operations, release team. | Bản sao được kiểm soát/masked hoặc dữ liệu synthetic. |
| Production | Vận hành thật và smoke test sau release. | Người dùng production, support được cấp quyền. | Dữ liệu thật theo quyền và policy. |
| Training/Sandbox | Đào tạo, khám phá và thử quy trình. | End users, trainer. | Dữ liệu giả lập hoặc đã ẩn danh. |

Không phải dự án nào cũng cần đủ sáu môi trường vật lý. Có thể dùng chung hạ tầng nhưng phải tách tenant/client/schema, quyền, dữ liệu, kết nối và lịch refresh để tránh test ảnh hưởng lẫn nhau. Việc gộp môi trường phải được Architecture/Environment Owner phê duyệt.

## 11. DEV: phát triển và unit test

DEV là nơi developer/configurator thay đổi code và cấu hình, thử logic cục bộ và sửa lỗi nhanh.

Kiểm soát chính:
- Version control cho code và cấu hình có thể quản lý.
- Peer review trước khi đưa thay đổi sang SIT.
- Dữ liệu synthetic hoặc masked.
- Không kết nối trực tiếp tới dịch vụ thanh toán/đối tác production.
- Ghi build/version và test result.
- Không coi test pass ở DEV là bằng chứng UAT.
- Làm mới môi trường theo lịch và có backup cần thiết.

DEV có thể không ổn định vì nhiều thay đổi đồng thời. Không dùng DEV làm môi trường ký nghiệm thu chính thức.

## 12. SIT: kiểm thử tích hợp hệ thống

SIT kiểm tra sự phối hợp giữa module ERP và các hệ thống liên quan như WMS, CRM, ngân hàng, hóa đơn điện tử, HRIS, data platform hoặc middleware.

SIT cần:
- Build/configuration baseline rõ ràng.
- Endpoint và credential riêng cho môi trường thử.
- Message/file mẫu, event sequence và test partner được kiểm soát.
- Test dữ liệu đầu-cuối và đối chiếu ở cả nguồn lẫn đích.
- Retry, timeout, duplicate, out-of-order event và recovery.
- Kiểm tra interface queue, dead-letter và error handling.
- Không phát sinh giao dịch thật ở ngân hàng hoặc đối tác production.
- Ghi rõ hệ thống mô phỏng và giới hạn so với môi trường thật.

Integration Lead điều phối luồng; Functional Lead xác nhận logic ERP; Data Owner xác nhận dữ liệu; Test Lead theo dõi coverage và defect.

## 13. UAT: xác nhận nghiệp vụ

UAT chứng minh người dùng có thể thực hiện quy trình mục tiêu trong bối cảnh gần thực tế và kết quả đáp ứng yêu cầu đã thống nhất.

UAT nên:
- Dùng kịch bản end-to-end theo vai trò thực tế.
- Có dữ liệu đại diện và trạng thái đầu vào được kiểm soát.
- Thực hiện bằng user role dự kiến dùng sau go-live.
- Bao gồm trường hợp bình thường, ngoại lệ và phân quyền.
- Có expected result được Business Owner duyệt trước.
- Lưu bằng chứng, defect và quyết định chấp nhận.
- Có thời gian retest và regression sau khi sửa lỗi.

Key User thực hiện các kịch bản được phân công; Process Owner chịu trách nhiệm chấp nhận quy trình. Consultant hướng dẫn và hỗ trợ, không làm thay người dùng tất cả bước rồi yêu cầu ký UAT.

## 14. Pre-production và cutover rehearsal

Pre-production mô phỏng gần nhất có thể với cấu hình production để xác nhận phát hành, dữ liệu, tích hợp, bảo mật và vận hành.

Cutover rehearsal phải thử:
- Trình tự freeze và thời điểm chốt nguồn.
- Backup, restore hoặc phương án rollback.
- Tải dữ liệu và thời gian thực tế.
- Đối soát opening balances/open items.
- Bật/tắt interface và background jobs.
- Chuyển quyền, user provisioning và khóa tài khoản.
- Smoke test sau cutover.
- Kênh thông báo, escalation và người trực.
- Tiêu chí go/no-go và mốc quyết định rollback.

Rehearsal không được dùng kết nối ngân hàng thật hoặc gửi giao dịch thật trừ khi có phê duyệt riêng, sandbox và kiểm soát từ ngân hàng. Kết quả rehearsal cần lưu runbook version, timestamp, duration, issue và action owner.

## 15. Production và smoke test

Production chứa dữ liệu và giao dịch thật. Mọi hoạt động test phải được giới hạn trong release/change window, quyền được phê duyệt và phạm vi an toàn.

Smoke test sau release chỉ kiểm tra các chức năng tối thiểu để xác nhận dịch vụ sẵn sàng, ví dụ:
- Đăng nhập bằng role được cấp.
- Mở dashboard hoặc màn hình quan trọng.
- Đọc một số record kiểm tra được phép.
- Kiểm tra interface/job health.
- Xác nhận không có lỗi hệ thống nghiêm trọng.
- Xác minh kết nối và queue ở trạng thái mong đợi.

Không tạo hóa đơn, thanh toán, bút toán hoặc điều chỉnh tồn thật chỉ để kiểm tra nếu chưa có kịch bản, quyền và phương án đảo được phê duyệt. Dùng transaction kiểm tra được thiết kế riêng hoặc phương pháp read-only phù hợp. Nếu phải tạo giao dịch thật, cần ghi nhận và xử lý theo quy trình chính thức.

## 16. Dữ liệu kiểm thử và quyền riêng tư

Dữ liệu test phải đủ đại diện để kiểm tra logic nhưng không làm lộ thông tin không cần thiết.

Các lựa chọn:
- **Synthetic data:** tạo dữ liệu giả lập từ đầu.
- **Masked data:** thay hoặc che trường nhạy cảm trong bản sao.
- **Tokenized/pseudonymized data:** thay định danh bằng mã có thể liên kết trong môi trường được quản lý.
- **Approved subset:** trích tập dữ liệu tối thiểu sau khi có phê duyệt và kiểm soát.

Cần kiểm soát:
- Customer/vendor, tài khoản ngân hàng, số định danh và thông tin nhân viên.
- Password, token, API key và secret.
- Dữ liệu lương, hợp đồng, giá mua và margin.
- File export, screenshot, log và backup.
- Người được truy cập và thời hạn lưu.
- Việc copy dữ liệu giữa môi trường.

Không giả định dữ liệu đã mask chỉ vì được copy sang SIT/UAT. Data Owner và Security/Privacy Owner phải xác nhận phương pháp masking và khả năng tái nhận diện.

## 17. Quản lý cấu hình, phiên bản và promotion giữa môi trường

Mọi thay đổi cần có mã change/release, người tạo, reviewer, thời điểm và môi trường đích.

Quy trình tham chiếu:
1. Developer/configurator tạo thay đổi trong DEV.
2. Peer review và unit test.
3. Package/build được định danh version.
4. Deploy sang SIT theo release plan.
5. Chạy integration/regression test.
6. Promote package đã duyệt sang UAT.
7. UAT và các domain owner ký.
8. Promote đúng artifact đã kiểm thử sang Pre-production.
9. Diễn tập cutover và readiness.
10. Change authority phê duyệt production release.
11. Deploy, smoke test, monitor và rollback nếu cần.

Không sửa tay một cấu hình trên UAT sau khi test rồi triển khai một cấu hình khác sang production. Artifact được phát hành phải là artifact đã được kiểm thử và phê duyệt, hoặc phải chạy lại test sau khi thay đổi.

## 18. Refresh và quản lý vòng đời môi trường

Refresh có thể xóa dữ liệu test, reset trạng thái, thay user, endpoint hoặc cấu hình. Cần có lịch và quy trình.

Trước refresh:
- Thông báo owner và người dùng.
- Lưu bằng chứng/defect cần giữ.
- Xác định dữ liệu, cấu hình và test run sẽ mất.
- Backup hoặc export cần thiết theo policy.
- Chốt ai có quyền yêu cầu và phê duyệt refresh.

Sau refresh:
- Xác minh version, configuration và connection.
- Reapply role/test user theo quy trình.
- Nạp lại test data và master data.
- Kiểm tra interface endpoint trỏ đúng sandbox.
- Kiểm tra job schedule, email và notification không gửi ra ngoài.
- Chạy smoke test môi trường.
- Công bố môi trường sẵn sàng với timestamp và owner.

Không refresh UAT ngay trước sign-off nếu chưa bảo toàn test evidence và dữ liệu cần tái hiện defect.

## 19. Phân công quyền sở hữu môi trường

| Hoạt động | Người thực hiện | Người phê duyệt/xác nhận |
|---|---|---|
| Cấp phát môi trường | Basis/Platform Team | Environment Owner/Architecture |
| Cấu hình kết nối | Integration/Basis Team | Integration Owner/Security |
| Tạo user/role test | IAM/Security Admin | Security Owner/Process Owner |
| Nạp test data | Data/QA Team | Data Owner/Privacy Owner nếu cần |
| Refresh/reset | Basis/Environment Team | Environment Owner và Test Lead |
| Deploy build/config | Release/DevOps Team | Change Authority |
| Kiểm tra health | Operations/Platform Team | Service Owner |
| Ngừng môi trường | Platform Team | Project/Environment Owner |

Mỗi môi trường cần owner, mục đích, data classification, access list, refresh schedule, integration endpoints, backup/restore, monitoring, support contact và ngày dự kiến ngừng.

## 20. Lập ma trận phân công test case

Một test case cần được gán rõ người chạy, người xác nhận, môi trường và bằng chứng.

| Trường | Ví dụ |
|---|---|
| Test Case ID | SIT-P2P-014 |
| Requirement ID | REQ-P2P-032 |
| Process/Module | Procure-to-Pay / AP |
| Scenario | Tạo PO, nhận hàng và đối chiếu hóa đơn |
| Environment | SIT-01 |
| Test data ID | TD-P2P-014 |
| Executor | Integration Tester |
| Business witness | AP Key User |
| Reviewer | Test Lead |
| Approver | AP Process Owner |
| Expected result | GR/IR và AP status đúng rule |
| Evidence | Screenshot, document IDs, interface log |
| Defect ID | Nếu có |
| Run/version | Build, config, test run ID |
| Status | Not Run / Pass / Fail / Blocked |

Tránh chỉ ghi tên phòng ban như “Finance” hoặc “IT”. Cần gán người hoặc role group cụ thể, có người thay thế khi vắng mặt và deadline xác nhận.

## 21. Lập kế hoạch năng lực và lịch kiểm thử

Test plan phải tính đến thời gian thực hiện, thời gian review, retest và regression. Nếu chỉ lập lịch người chạy mà không giữ thời gian cho owner xác nhận, test có thể hoàn thành kỹ thuật nhưng không đủ sign-off.

Kế hoạch cần:
- Danh sách test theo module và end-to-end process.
- Số test case và ước lượng thời lượng.
- Người chạy, reviewer, approver và người dự phòng.
- Lịch môi trường và cửa sổ tích hợp.
- Dữ liệu và phụ thuộc cần chuẩn bị.
- Thời gian defect triage và fix.
- Thời gian retest/regression.
- Thời gian UAT và sign-off.
- Cutover rehearsal và release freeze.
- Ngày hết hạn môi trường hoặc sandbox.

Không phân công một key user cho nhiều kịch bản trọng yếu cùng thời điểm. Dành thời gian đào tạo và hỗ trợ người dùng trước UAT.

## 22. Defect management và quyền đóng lỗi

Một defect cần có:
- Defect ID, severity và priority.
- Test case, requirement và environment.
- Build/configuration version.
- Steps to reproduce.
- Expected/actual result.
- Evidence, document ID và timestamp.
- Business impact và phạm vi ảnh hưởng.
- Owner sửa, target fix version.
- Retest result và regression evidence.
- Người xác nhận đóng lỗi.

Developer/consultant có thể sửa và đề xuất trạng thái Resolved. Người thực hiện retest kiểm tra lại. Test Lead hoặc owner được chỉ định đóng defect theo severity. Với lỗi ảnh hưởng tài chính, dữ liệu, bảo mật hoặc kiểm soát, cần domain/control owner xác nhận trước khi đóng.

Không đổi severity từ Critical xuống Low chỉ vì đã có workaround. Phải đánh giá rủi ro còn lại và xin chấp nhận ngoại lệ đúng thẩm quyền.

## 23. Tiêu chí entry và exit theo môi trường

Mỗi vòng kiểm thử cần điều kiện vào và điều kiện ra.

| Giai đoạn | Entry criteria | Exit criteria |
|---|---|---|
| DEV/Unit | Requirement, code/config và test data sẵn sàng. | Unit test đạt, review xong, build có version. |
| SIT | Build ổn định, interface và endpoint sẵn sàng, test data được nạp. | Luồng tích hợp trọng yếu đạt, defect blocker được xử lý, log/reconciliation đầy đủ. |
| UAT | SIT exit, kịch bản nghiệp vụ và user role sẵn sàng. | Business Owner ký, lỗi trọng yếu xử lý hoặc được chấp nhận theo governance. |
| Pre-production | UAT sign-off, release package và cutover plan được duyệt. | Rehearsal, restore/rollback, readiness và security đạt. |
| Production | Change approval, backup, support roster và go/no-go. | Smoke test, health check, monitoring và handover đạt. |

Không chuyển sang giai đoạn tiếp theo chỉ dựa trên tỷ lệ test pass nếu còn lỗi critical hoặc thiếu chữ ký bắt buộc.

## 24. Go/no-go và quyền quyết định

Quyết định go-live cần tổng hợp bằng chứng từ Test Lead, Process Owner, Data Owner, Security, Operations và Project Manager.

Một bộ tiêu chí tham chiếu:
- 100% test trọng yếu đã chạy và có kết quả.
- Không còn defect Critical chưa giải quyết.
- Defect High có quyết định xử lý/acceptance đúng thẩm quyền và kiểm soát bù đắp.
- UAT sign-off của các process owner trong scope.
- Migration/reconciliation sign-off của data owner và Finance.
- Security/SoD và quyền production đã được xác nhận.
- Integration, batch, backup/restore và monitoring sẵn sàng.
- Cutover rehearsal đạt và còn đủ cửa sổ rollback.
- Người trực, hỗ trợ và escalation path đã được bố trí.
- Steering Committee/Change Authority quyết định theo governance.

Test Lead đưa ra khuyến nghị dựa trên bằng chứng; Project Manager điều phối; Steering Committee hoặc Change Authority có quyền quyết định cuối theo charter. Không để người chạy test tự quyết định go-live chỉ vì tất cả test của họ đã pass.

## 25. Ví dụ phân công cho luồng Procure-to-Pay

Giả sử test luồng mua hàng gồm PR, PO, GR, invoice và payment proposal.

| Bước | Executor | Reviewer/Validator | Business Approver |
|---|---|---|---|
| Tạo PR | Requester Key User | Procurement Tester | Procurement Owner |
| Duyệt PR | Approver Test User | Test Lead kiểm tra log | Budget/Procurement Approver |
| Tạo PO | Buyer Key User | Procurement Consultant | Procurement Owner theo policy |
| Nhận hàng GR | Warehouse Key User | Inventory Tester | Warehouse Owner |
| Ghi nhận invoice | AP Key User | Finance Tester | AP Owner |
| Payment proposal | Treasury Tester | Bank Integration Tester | Treasury Approver |
| Đối chiếu GL | Finance Tester | GL Reconciliation Lead | Finance Controller |

Test được chạy ở SIT để kiểm tra luồng tích hợp và ở UAT để người dùng nghiệp vụ xác nhận. Dữ liệu nhà cung cấp và tài khoản ngân hàng trong môi trường thử phải là dữ liệu giả lập hoặc đã được phê duyệt/che thông tin. Không gửi payment test sang ngân hàng production.

## 26. Ví dụ phân công kiểm thử migration và báo cáo

### 26.1. Data migration

- Migration Team thực hiện extract, transform và load.
- Data Migration Lead kiểm tra run log, số dòng và lỗi kỹ thuật.
- Data Owner xác nhận mapping, completeness và giá trị nghiệp vụ.
- Finance Controller xác nhận trial balance, AR/AP, GL và opening balances thuộc phạm vi.
- Independent Reviewer kiểm tra mẫu hoặc toàn bộ tiêu chí trọng yếu theo kế hoạch.
- Test Lead tổng hợp kết quả và defect.

### 26.2. Reporting

- BI/Data Team xây dựng metric và report.
- Data Owner xác nhận nguồn, mapping và lineage.
- KPI/Business Owner xác nhận định nghĩa, công thức và cách diễn giải.
- Finance/Operations xác nhận số liệu với nguồn nghiệp vụ.
- Security Owner xác nhận row-level/column-level access.
- Key User xác nhận filter, drill-down và layout trong UAT.

Không để đội phát triển báo cáo tự xác nhận tất cả công thức và quyền truy cập mà không có owner nghiệp vụ.

## 27. Bằng chứng cần lưu cho từng lần test

Mỗi test run cần liên kết:
- Test Case ID và Requirement ID.
- Executor, reviewer, approver hoặc witness.
- Environment, build, configuration version.
- Test data ID và trạng thái ban đầu.
- Timestamp, timezone và run ID.
- Input và transaction/document IDs.
- Expected result và actual result.
- Screenshot, log, API response hoặc report.
- Defect/exception ID.
- Retest result và người xác nhận.
- Quyết định pass/fail/waiver.

Bằng chứng phải đủ để người khác có thể tái hiện hoặc kiểm tra mà không phụ thuộc trí nhớ của người chạy. Không lưu secret hoặc dữ liệu nhạy cảm ngoài kho được kiểm soát. Nếu screenshot chứa thông tin cá nhân, cần masking theo policy.

## 28. Kiểm soát khi thiếu người hoặc thay đổi phân công

Trong dự án dài, key user có thể nghỉ, consultant đổi nhóm hoặc owner thay đổi. Mỗi test case cần:
- Role chịu trách nhiệm, người chính và người thay thế.
- Hướng dẫn thực hiện và expected result.
- Bằng chứng đã có và trạng thái hiện tại.
- Người tiếp nhận và thời điểm bàn giao.
- Quyền truy cập cần cấp lại hoặc thu hồi.

Không chuyển quyền sign-off cho người thay thế chỉ bằng email thông báo. Cần xác nhận ủy quyền theo governance và cập nhật danh sách approver. Khi người xác nhận thay đổi, rà soát lại các test đã ký nếu thẩm quyền trước đó không còn hợp lệ.

## 29. Dashboard quản trị test và môi trường

Test Lead nên theo dõi:
- Tổng test case theo module, process và environment.
- Not Run, Pass, Fail, Blocked và Retest.
- Coverage theo requirement và risk.
- Defect theo severity, age, owner và target fix.
- Tỷ lệ retest pass và regression result.
- UAT sign-off theo process owner.
- Data reconciliation sign-off theo domain.
- Environment availability, refresh, build version và incident.
- Test data readiness và privacy exception.
- Thời gian chờ reviewer/approver.
- Các dependency có thể ảnh hưởng critical path.

Không dùng tỷ lệ pass tổng làm chỉ số duy nhất. Một số test low-risk pass không bù được một test critical về payment, posting, quyền hoặc dữ liệu sai.

## 30. Checklist nghiệm thu chiến lược phân công và môi trường

- [ ] Mỗi vai trò thực hiện, xác nhận và quyết định được định nghĩa.
- [ ] Mỗi test case có executor, reviewer, approver và người thay thế khi cần.
- [ ] RACI có Accountable rõ cho từng hoạt động.
- [ ] Process Owner và Data Owner xác nhận đúng phạm vi chuyên môn.
- [ ] SoD được xem xét cho payment, master data, posting và quyền.
- [ ] DEV, SIT, UAT, Pre-production, Production và Training/Sandbox có mục đích rõ.
- [ ] Môi trường có owner, version, endpoint, access list và refresh schedule.
- [ ] Test data được phân loại, masking/synthetic và phê duyệt.
- [ ] Không gửi giao dịch thử sang hệ thống production ngoài quy trình được duyệt.
- [ ] Artifact được kiểm thử là artifact được promote.
- [ ] Refresh/reset có thông báo, backup evidence và kiểm tra sau refresh.
- [ ] Entry/exit criteria cho từng vòng được phê duyệt.
- [ ] Defect có severity, owner, evidence, retest và closure authority.
- [ ] UAT có key user thực hiện và Process Owner ký.
- [ ] Migration, finance, security và integration có sign-off riêng theo domain.
- [ ] Dashboard hiển thị coverage, blocker, defect và môi trường.
- [ ] Go/no-go có đủ bằng chứng và người quyết định đúng thẩm quyền.
- [ ] Runbook, hỗ trợ, người trực và escalation sẵn sàng.

**Kết luận:** chiến lược kiểm thử ERP chỉ đáng tin cậy khi trách nhiệm được phân công rõ, người xác nhận có thẩm quyền và đủ độc lập, và mỗi vòng kiểm thử diễn ra trong môi trường có mục đích, dữ liệu, quyền và phiên bản được kiểm soát. DEV chứng minh logic thành phần, SIT chứng minh tích hợp, UAT chứng minh quy trình nghiệp vụ, Pre-production chứng minh khả năng cutover và Production smoke test xác nhận dịch vụ sau phát hành. RACI, SoD, bằng chứng, entry/exit criteria và quyết định go/no-go liên kết các vòng này thành một cơ chế nghiệm thu có thể truy vết và bàn giao vận hành.
