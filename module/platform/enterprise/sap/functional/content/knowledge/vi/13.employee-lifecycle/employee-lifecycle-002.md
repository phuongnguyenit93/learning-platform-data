# Thiết lập legal entity, department, job, position và quan hệ báo cáo trong Employee Central theo mô hình tổ chức

## 1. Kết quả cần đạt và phạm vi thiết lập

Một sơ đồ tổ chức được vẽ đúng chưa đủ để Employee Central ghi nhận đúng nhân sự. Hệ thống cần biết nhân viên ký hợp đồng với legal entity nào, làm việc trong đơn vị nào, thuộc loại công việc nào, giữ position nào và báo cáo cho ai tại một ngày hiệu lực cụ thể. Những thông tin đó liên quan với nhau nhưng không phải cùng một đối tượng.

Bài thuộc chương **Vòng đời nhân sự** của **SAP_FUNCTIONAL**. Trọng tâm là thiết kế và kiểm chứng dữ liệu tổ chức trong SAP SuccessFactors Employee Central: từ foundation objects và position đến Job Information, quan hệ báo cáo và những điểm liên quan tích hợp tài chính/nhân sự. Bài không hướng dẫn tính lương, xác định nghĩa vụ pháp lý của người sử dụng lao động hoặc triển khai toàn bộ Recruiting/Payroll.

Sau bài học, người học cần có khả năng:

- Phân biệt legal entity, department, Job Classification, position và người giữ vị trí.
- Chuyển mô hình nghiệp vụ thành danh sách đối tượng, mã, quan hệ và lịch hiệu lực.
- Thiết lập hoặc kiểm tra associations, value help và business rules theo đúng mục đích.
- Chọn mô hình quản lý hierarchy, xác định trường nào do position dẫn dắt và trường nào được nhập ở nhân viên.
- Kiểm tra đồng bộ Position–Job Information và manager mà không giả định mọi kênh UI/import/API có cùng hành vi.
- Thực hiện một phép thử tuyển mới/chuyển tổ chức trong môi trường được phép, xác minh dữ liệu trước và sau ngày hiệu lực.
- Phân biệt lỗi dữ liệu chủ, quyền, hiệu lực, rule và xử lý follow-up.

Các mã legal entity, phòng ban, công việc, position và nhân viên trong bài là **giả định học tập**. Không có PRACTICE_CONTEXT riêng được giao. Tên quốc gia trong mô hình dùng để minh họa phạm vi legal entity, không cung cấp tư vấn pháp lý hoặc mẫu payroll theo quốc gia. Các ca độc lập không cộng số lượng với nhau.

Các tên công cụ như Manage Data, Configure Object Definitions, Position Management Settings hoặc Position Organization Chart là chỉ dẫn chức năng; giao diện, quyền và khả năng có thể khác theo release, phạm vi đã triển khai và tenant. Luôn xác nhận cấu hình hiện hành trước khi thao tác.

## 2. Năm câu hỏi nghiệp vụ, năm lớp dữ liệu

| Câu hỏi | Đối tượng/thông tin chủ yếu | Ví dụ giả định |
|---|---|---|
| Ai là bên sử dụng lao động của employment này? | Legal Entity trên Job Information và cấu trúc liên quan | LE-VN21 |
| Nhân viên thuộc đơn vị chức năng nào? | Department cùng các foundation objects tổ chức được chọn | DP-VN-SUP21 |
| Đây là loại công việc gì? | Job Classification, thường được tham chiếu bằng Job Code | J-SPEC21 |
| Doanh nghiệp có chỗ làm việc được hoạch định nào? | Position, tồn tại độc lập với incumbent | P-VNSP121 |
| Ai đang giữ vị trí và báo cáo trực tiếp cho ai? | Position assignment và manager trong Job Information; hierarchy settings | E2103 giữ P-VNSP121, manager E2102 |

### 2.1. Legal entity không phải một bộ phận hoặc địa điểm

Legal entity thể hiện công ty/pháp nhân nơi người lao động được tuyển và có quan hệ employment theo thiết kế dữ liệu. Country/region của legal entity ảnh hưởng các dữ liệu quốc gia được cung cấp trong các khối nhân sự liên quan. Một legal entity không được dùng như một đối tượng gom tùy ý nhiều quốc gia chỉ để giảm số mã.

SAP Learning mô tả legal entity ở đỉnh cơ cấu tổ chức Employee Central và phân biệt nó với các đơn vị chức năng bên dưới. [SAP Learning – Introducing Foundation Objects](https://learning.sap.com/courses/sap-successfactors-employee-central-core-administration/introducing-foundation-objects).

Không tạo một legal entity mới chỉ vì mở văn phòng tại thành phố khác nếu quan hệ employment không đổi. Cũng không dùng department thay legal entity khi thực sự có hai công ty sử dụng lao động khác nhau.

Nếu tích hợp với ECP, SAP HCM hoặc S/4HANA, cần xác nhận mapping legal entity/company code theo kiến trúc tích hợp. Tên gần giống hoặc external code trùng chưa chứng minh mapping đã được cấu hình, dữ liệu đã được gửi hoặc company code đích đã sẵn sàng.

### 2.2. Department là đơn vị tổ chức, không phải manager

Department mô tả đơn vị chức năng theo mô hình tổ chức đã duyệt. Nó có mã, tên, trạng thái, hiệu lực và quan hệ được cấu hình. Một department có thể tồn tại trước khi có đủ nhân sự hoặc sau khi người đứng đầu thay đổi.

Tên “Phòng Hỗ trợ” không tự xác định một user là manager của mọi nhân viên trong phòng. Báo cáo trực tiếp được xác định qua dữ liệu/hierarchy của người và position theo thiết kế. Trường head of unit nếu được dùng cũng không tự đồng nhất với line manager trong mọi nghiệp vụ.

### 2.3. Job Classification là loại công việc

Trong phạm vi bài này, từ **job** chỉ Job Classification, được tham chiếu qua Job Code; không chỉ một chuỗi job title tự do. Job Classification có thể chứa các thuộc tính như job title, job level, employee class hoặc pay grade theo cấu hình.

Một job code “Chuyên viên Hỗ trợ” có thể được dùng cho nhiều positions. Không cần tạo job code riêng cho từng nhân viên nếu bản chất loại công việc giống nhau. Ngược lại, không dùng một job code chung duy nhất để thay cả kiến trúc công việc nếu doanh nghiệp cần phân biệt cấp độ/trách nhiệm.

Job Profile Builder, families/roles và hồ sơ năng lực là các lớp chức năng liên quan nhưng không đồng nhất với Job Classification. Bài này không coi việc tạo job code là đã hoàn tất một job profile hoặc role mapping cho Talent.

### 2.4. Position là một chỗ làm việc được tổ chức quản lý

Position mô tả một vị trí trong cơ cấu, có thể có legal entity, department, job code, location, target FTE và higher-level position theo dữ liệu đã triển khai. Nó có thể tồn tại khi chưa có incumbent.

SAP mô tả Position Management cho phép hoạch định các vị trí độc lập với việc một người đang giữ chúng, và có thể hỗ trợ một hoặc nhiều incumbents theo thiết kế. [SAP – Manage Positions](https://help.sap.com/docs/successfactors-employee-central/employee-central-scope-items/manage-positions).

Không tạo position bằng tên nhân viên như định danh duy nhất. Khi E2103 rời P-VNSP121, position có thể tiếp tục tồn tại để tuyển người khác. Cần phân biệt **vị trí không còn cần dùng** với **vị trí còn cần nhưng đang trống**.

### 2.5. Incumbent và manager là dữ liệu theo employment và thời gian

Assignment người–position được thể hiện qua position field trên Job Information, không phải chỉ bằng việc gõ một tên người vào một màn hình vị trí bất kỳ. Manager của nhân viên cũng phải được đọc trong đúng record và ngày hiệu lực.

Một position có parent position không có nghĩa mọi thời điểm đều có sẵn đúng một manager user ở parent. Parent có thể trống, có nhiều incumbents hoặc có bản ghi tương lai. Cần cấu hình và kiểm hành vi hierarchy phù hợp, không tự chọn một người bất kỳ có cùng department.

## 3. Ba cấu trúc cần thiết kế riêng

### 3.1. Cơ cấu tổ chức qua foundation objects

Có thể dùng Legal Entity, Business Unit, Division, Department và các đối tượng phù hợp để diễn tả các đơn vị. Không bắt buộc mô hình nghiệp vụ của mọi khách hàng phải có đủ mọi tầng với cùng ý nghĩa.

Một mô hình khái niệm đơn giản:

```text
Legal Entity / phạm vi employment
    ↔ các đơn vị vận hành được phép theo thiết kế
Business Unit
    → Division
        → Department
```

Mũi tên ở sơ đồ là quan hệ nghiệp vụ cần thiết kế, không phải chỉ dẫn kỹ thuật rằng association luôn phải đặt trên đối tượng bên trái với cùng multiplicity. Định nghĩa source/target, field criteria và dữ liệu association phải được xác định theo metadata và cơ chế Employee Central.

### 3.2. Cấu trúc job

Job Classification tổ chức loại công việc, cấp độ và các thuộc tính dùng chung. Một job có thể được dùng trong nhiều phòng ban hoặc pháp nhân nếu kiến trúc job và các hạn chế được duyệt cho phép.

Không đặt legal entity/department vào external code của job như một quy tắc bắt buộc. Nếu cùng loại công việc được dùng ở hai pháp nhân, cần quyết định dùng một job chung hay hai biến thể dựa trên khác biệt nghiệp vụ thực, báo cáo và các phụ thuộc; không dựa trên thói quen mã hóa.

### 3.3. Cây position và reporting line

Position hierarchy mô tả quan hệ giữa các positions. Reporting hierarchy mô tả manager–employee. Hai cấu trúc có liên hệ nhưng cần thiết lập cơ chế dẫn dắt/điều chỉnh để giữ nhất quán.

Một nhân viên của legal entity SG có thể theo thiết kế báo cáo cho manager ở legal entity VN trong mô hình quản trị khu vực. Quan hệ báo cáo đó không tự đổi legal employer của người lao động. Việc được hỗ trợ còn phải kiểm tra quyền, dữ liệu và quy tắc của tenant; không bỏ mọi restriction để đạt một mô hình chưa được duyệt.

### 3.4. Quan hệ matrix là quan hệ khác

Dotted-line manager, HR manager hoặc các job relationships khác có thể được quản lý qua cơ chế matrix/job relationships nếu được triển khai. Không đưa đồng thời hai parent positions trực tiếp vào cây line hierarchy để mô phỏng matrix.

Một position cha trực tiếp và một matrix relationship có vai trò khác nhau trong đồng bộ, workflow và báo cáo. Phải đặt tên relation type rõ và xác định ai là người duy trì, ngày hiệu lực và cách cập nhật incumbent.

## 4. Effective dating: mọi quan hệ phải đúng tại cùng một ngày

### 4.1. Mã tồn tại chưa có nghĩa dùng được tại ngày giao dịch

Khi tuyển người ngày D, phải kiểm legal entity, department, job và position ở ngày D. Một department bắt đầu D+1 không tự hợp lệ cho Job Information ngày D chỉ vì người quản trị nhìn thấy nó trên màn hình hiện tại.

Một record “Active” hôm nay không chứng minh nó active ở ngày lịch sử hoặc ngày tương lai đang xử lý. Cần đọc đúng as-of date và các time slices liên quan.

| Kiểm tra | Câu hỏi |
|---|---|
| Mã và trạng thái | Record nào có hiệu lực, active/inactive vào ngày D? |
| Quan hệ tổ chức | Department được phép với các giá trị legal entity/BU/division tại D không? |
| Job | Job code có hiệu lực cho position/Job Information tại D không? |
| Position | Vị trí active, đúng thuộc tính và parent tại D không? |
| Incumbent | Người đang giữ parent position vào D là ai? |
| Manager | Job Information manager tại D có đúng mô hình không? |
| Workflow/follow-up | Dữ liệu đã được phê duyệt/xử lý hay mới ở trạng thái pending? |

### 4.2. Thay đổi tương lai và sửa lỗi lịch sử là hai việc

Nếu department đổi từ 01/07/N, cần một bản ghi thay đổi có hiệu lực từ ngày đó trong các đối tượng liên quan, giữ trạng thái trước ngày 01/07 theo thiết kế lịch sử. Không dùng correction của record 01/01 chỉ để làm như department luôn có tên/quan hệ mới.

Correction phù hợp khi sửa một lỗi đã nhập của record đó theo quy trình; insert effective-dated record phù hợp khi mô tả một sự kiện mới theo thời gian. Tên nút, quyền và hành vi phụ thuộc đối tượng/giao diện, nên phải xác nhận ngữ cảnh trước thao tác.

### 4.3. Không áp một lịch thay đổi cho mọi đối tượng mà không kiểm phụ thuộc

Reorganization có thể yêu cầu department mới effective D, positions đổi department D, một parent position mới effective D và manager Job Information được điều chỉnh D. Nếu một mắt xích bắt đầu D+1, dữ liệu tại D có thể không đồng bộ hoặc bị từ chối.

Ngược lại, tạo department sớm không tự chuyển incumbents. Data master, position attributes, employee records và hierarchy follow-up là các bước có quan hệ, không phải một nút đổi department duy nhất cho cả tổ chức.

## 5. Associations: biến mô hình thành danh sách lựa chọn và kiểm tra hợp lệ

### 5.1. Tách định nghĩa association khỏi dữ liệu association

Định nghĩa association nói đối tượng nào liên hệ với đối tượng nào, multiplicity và các thuộc tính kỹ thuật theo cơ chế hỗ trợ. Dữ liệu association nói record cụ thể nào được liên kết với record nào và trong thời gian nào.

Cấu hình một association Department–Division chưa tự nạp danh sách phòng ban của từng division. Ngược lại, có dữ liệu master nhưng field criteria/value help chưa dùng đúng association có thể làm người dùng chọn ngoài mô hình hoặc không thấy giá trị cần chọn.

SAP có ví dụ associations như Business Unit–Division hoặc Division–Department, nhưng đây là ví dụ thiết kế; quan hệ khách hàng có thể khác. [SAP – Examples of Foundation Object Associations](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/b14dd15ca58f43e0856184a740a4b212/984242477318499da99ca7df00f6f727.html).

### 5.2. Không suy hướng kỹ thuật từ sơ đồ phòng ban

Trong tài liệu cấu hình, source/target và driving field có ý nghĩa kỹ thuật. Một người viết “một division có nhiều departments” ở mô hình nghiệp vụ chưa đủ để sao chép association vào metadata. Phải đọc object definition và field dùng để lọc value help trong ngữ cảnh nhập liệu.

Các multiplicity không được hỗ trợ không nên được đưa vào chỉ để thể hiện sơ đồ mong muốn. Nếu mô hình cần dùng lại một department qua nhiều đơn vị, phải quyết định mô hình dữ liệu và chức năng phù hợp; không giả định mỗi hierarchy có cùng quy tắc parent uniqueness. [SAP – Using Associations to Structure Your Business](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/using-associations-to-structure-your-business?locale=en-US&q=foundation+objects).

### 5.3. Value help không phải toàn bộ validation

Lọc dropdown giúp người dùng nhập đúng, nhưng cần kiểm hành vi khi sửa các trường trước đó và khi dữ liệu đến qua import/API. Không mặc định mọi validation UI tự chạy giống hệt trong mọi kênh.

Ví dụ, khi đổi legal entity từ LE-VN21 sang LE-SG21, department cũ DP-VN-SUP21 có thể phải được xóa/chọn lại hoặc bị rule kiểm tra theo thiết kế. Chỉ thấy dropdown SG đúng chưa chứng minh một record cũ mang department VN đã được xử lý.

### 5.4. Ba phép thử association tối thiểu

1. Chọn bộ giá trị hợp lệ và kiểm các lựa chọn đúng xuất hiện tại ngày D.
2. Thử một bộ giá trị ngoài mô hình và kiểm hệ thống có chặn/điều chỉnh đúng tại kênh được phép.
3. Đổi driving field sau khi dependent field đã có giá trị, xác minh dữ liệu phụ thuộc không giữ trạng thái không nhất quán.

Chạy các phép thử bằng vai trò end user dự kiến, không chỉ admin toàn quyền. Khi dropdown trống, cần kiểm quyền, hiệu lực và association trước khi tạo record trùng.

## 6. Quyết định nguồn dẫn dắt trước khi bật đồng bộ

### 6.1. Ma trận sở hữu dữ liệu

Khi Position Management được sử dụng, cần ghi rõ trường nào thuộc cấu trúc position và trường nào thuộc employment cá nhân. Bảng dưới là **thiết kế mẫu của bài**, không phải quy tắc bắt buộc cho mọi tenant.

| Trường/thông tin | Nguồn dẫn dắt trong mẫu | Cách kiểm |
|---|---|---|
| Legal entity, department, job code của chỗ làm | Position | Incumbent Job Information nhận đúng theo rule/sự kiện hỗ trợ |
| Target FTE, cho phép nhiều incumbents | Position | Capacity và hành vi gán người phù hợp |
| Position assignment của nhân viên | Job Information và giao dịch nhân sự | Đúng position theo ngày hiệu lực |
| Manager trực tiếp | Position hierarchy làm leading hierarchy trong mẫu | Incumbent của parent position dẫn đến manager theo cấu hình |
| Các trường employment riêng | Job Information/khối dữ liệu tương ứng | Không ghi đè từ position khi không thuộc mapping |
| Matrix relationship | Cấu hình matrix/job relationships riêng nếu dùng | Không thay parent line position một cách tùy ý |

Không đưa compensation hoặc các trường cá nhân vào sync chỉ vì xuất hiện ở cùng màn hình với job data. Chỉ những trường chung và phạm vi được hỗ trợ, được nghiệp vụ phê duyệt mới được đồng bộ.

### 6.2. Chọn leading hierarchy

Position hierarchy leading nghĩa là quan hệ position là nguồn dẫn dắt việc điều chỉnh reporting line theo các sự kiện/cấu hình hỗ trợ. Reporting hierarchy leading là mô hình khác, trong đó thay đổi manager của nhân viên có thể dẫn đến điều chỉnh position hierarchy theo thiết lập. Một số thiết kế không tự động dẫn dắt theo hai cách đó.

Không đổi leading hierarchy để xử lý tạm một manager bị sai trước khi biết toàn tổ chức đang sử dụng mô hình nào. Đây là quyết định ảnh hưởng nhiều giao dịch, đặc biệt khi shared positions hoặc imports tham gia.

SAP Learning mô tả các thiết lập hierarchy adaptation và synchronization trong Position Management Settings. Cần đối chiếu cùng release và kênh thay đổi thay vì giả định mọi thao tác manager đều có cùng hiệu ứng. [SAP Learning – Configuring Position Management Settings](https://learning.sap.com/courses/sap-successfactors-employee-central-position-management-academy/configuring-position-management-settings_e1975254-41b7-4758-8e4c-19ad99aea088).

### 6.3. Hai hướng sync không phải hai quyền sửa tự do

Position-to-Job Information sync và Job Information-to-Position sync có mục đích khác nhau. Bật cả hai không đồng nghĩa người dùng được sửa cùng trường ở bất cứ nơi đâu và hệ thống luôn tự giải quyết mọi mâu thuẫn.

Trong mẫu position-led, legal entity/department/job code của vị trí phải được sửa từ nguồn đã xác định, rồi kiểm Job Information theo rule và sự kiện hỗ trợ. Nếu quản trị viên sửa job code trực tiếp ở nhân viên trong khi position-led sync tiếp tục gán lại giá trị cũ, cần sửa quy trình hoặc thiết kế mapping; không tắt rule toàn tổ chức chỉ để một thay đổi lưu được.

Nếu có use case position transfer/reclassification lấy Job Information làm đầu vào, phải định nghĩa rule và kết quả position tương ứng. Không dùng Job Information-to-Position sync như một lệnh cập nhật ngược tất cả thuộc tính trong mọi trường hợp.

### 6.4. Job Classification → Position là một cơ chế riêng

Chọn jobCode trên Position có thể dùng business rule để điền job title, job level, pay grade hoặc các trường chung đã chọn. SAP Learning nêu việc propagation từ Job Classification sang Position phải được cấu hình bằng rule; không tự xảy ra chỉ vì có cùng tên trường. [SAP Learning – Configuring the Position Object](https://learning.sap.com/courses/sap-successfactors-employee-central-position-management-academy/configuring-the-position-object_bf49ecbc-fe31-4909-ace8-202e8e5e5933).

Ba cơ chế cần tách:

1. Điền thuộc tính position khi chọn/thay job code.
2. Đồng bộ thuộc tính Position sang incumbent Job Information.
3. Điều chỉnh manager theo position/reporting hierarchy.

Một bước thành công không chứng minh hai bước còn lại đã được cấu hình. Sửa job title trong master Job Classification cũng không tự chứng minh mọi position và mọi employee record cũ sẽ được cập nhật hàng loạt.

## 7. Quy trình thiết lập trong môi trường được phép

### Bước 1 — Chốt mô hình và danh mục mã

Lập danh sách legal entities, cơ cấu đơn vị, jobs, positions và reporting relationships được duyệt. Với mỗi record cần có external code, tên, ngày hiệu lực, trạng thái và owner nghiệp vụ. Đừng dùng tên hiển thị làm khóa duy nhất: các bộ phận có thể cùng tên “Hỗ trợ” nhưng thuộc phạm vi khác.

Quy ước mã nên ổn định khi đổi tên hoặc đổi người giữ vị trí. Nếu code mang quá nhiều thông tin có thể thay đổi như tên manager, mã dễ phải đổi dù đối tượng vẫn là cùng một position.

### Bước 2 — Đọc cấu hình hiện có trước khi thêm

Kiểm tra object definitions, các trường đã expose trên Position/Job Information, associations, field criteria, rules, permissions và Position Management Settings liên quan. Không tạo custom object/field trùng chức năng chuẩn chỉ vì chưa được cấp quyền xem trường chuẩn.

Xác định tenant đã dùng MDF foundation objects và các công cụ duy trì tương ứng. Có thể gặp Manage Data cho MDF objects và Manage Organization, Pay and Job Structures cho các đối tượng/luồng phù hợp; không áp một màn hình cho mọi object mà không kiểm.

### Bước 3 — Thiết lập quyền và quy trình thay đổi đủ cho phạm vi

Phân biệt quyền mở công cụ, quyền đọc/ghi từng object, quyền field, target population và quyền xem dữ liệu tương lai. Một admin vào được Manage Data chưa chắc có quyền đọc/sửa mọi MDF object hoặc Job Information của mọi incumbent.

SAP mô tả RBP cho các công cụ, foundation objects và MDF objects riêng. Cần kiểm quyền theo vai trò thực hiện và vai trò sử dụng sau khi cấu hình. [SAP – Administrator Permissions for Employee Central](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/administrator-permissions-for-employee-central).

Nếu thiết kế có workflow, xác định thay đổi object/Job Information nào cần approval và tại kênh nào. Không suy một thao tác đã save hoặc một file import thành công đồng nghĩa workflow kỳ vọng đã chạy.

### Bước 4 — Duy trì foundation data theo phụ thuộc

Tạo/kiểm các record cần tham chiếu theo ngày hiệu lực: legal entities, các organizational objects của mô hình, locations/cost centers nếu dùng, jobs và các giá trị phụ thuộc. Dữ liệu tham chiếu phải sẵn sàng trước record sử dụng nó trong phép thử.

Cùng lúc, nạp dữ liệu association cụ thể và kiểm active/effective dates. Không chỉ tạo tên đối tượng rồi để liên kết trống; value help không tự đoán department thuộc division nào.

### Bước 5 — Duy trì Job Classifications

Nhập job codes và thuộc tính được duyệt. Phân biệt title dùng chung của job với title cụ thể của một position nếu thiết kế cho phép khác. Kiểm rule propagation có ghi đè những trường cần được giữ riêng hay không.

Nếu jobs được dùng chung giữa hai legal entities, kiểm association/criteria và country-specific dependencies để quyết định chúng có thực sự dùng chung được trong mô hình. Không tạo bản sao chỉ để tránh một dropdown đang cấu hình sai.

### Bước 6 — Tạo positions và quan hệ parent

Tạo parent positions trước các child positions tham chiếu chúng hoặc dùng trình tự import được chức năng hỗ trợ. Với từng position, kiểm ngày bắt đầu, trạng thái, legal entity, department, job code, parent, target FTE và multiple-incumbent/position-control settings nếu thuộc phạm vi.

Kiểm không có self-parent hoặc vòng lặp. Một chuỗi P1 → P2 → P3 → P1 không trở thành hợp lệ chỉ vì mỗi mã position đều tồn tại. Parent phải đúng thời điểm, không chỉ đúng external code.

### Bước 7 — Cấu hình và kiểm rules/synchronization

Trong công cụ business rules được hỗ trợ, chọn rule scenario/base object phù hợp, gán rule đúng điểm trigger và cấu hình Position Management Settings. Ghi danh sách trường sync; không chỉ lưu tên rule.

Pseudocode sau chỉ mô tả quyết định nghiệp vụ, **không phải cú pháp có thể dán trực tiếp vào rule editor**:

```text
Khi một sự kiện Position-to-Job Information được hỗ trợ xảy ra tại D:
  lấy record Position có hiệu lực tại D
  đồng bộ các trường đã được duyệt trong mapping
  giữ các trường cá nhân không thuộc mapping
  sử dụng event reason và follow-up đúng thiết kế
  kiểm kết quả incumbent Job Information tại D
```

SAP mô tả việc sync các trường chung cần rule và các kịch bản hỗ trợ; thao tác import/API còn có tham số/cách kích hoạt riêng. [SAP – Sync Common Position and Job Information Fields](https://help.sap.com/docs/successfactors-employee-central/implementing-position-management/sync-common-position-and-job-information-fields?ai=true).

### Bước 8 — Gán nhân viên bằng giao dịch phù hợp

Dùng hire/transfer/change job information phù hợp dữ kiện và quyền. Xác định legal entity của employment, position và ngày hiệu lực. Kiểm các trường được điền từ position, manager được xác định đúng và các rule/validation/workflow của giao dịch.

Không giả vờ thực hiện legal entity transfer bằng cách chỉ sửa department. Nếu employment đổi legal entity thực sự, cần quy trình employment/transfer phù hợp và đánh giá downstream; bài chính không yêu cầu thực hiện một chuyển pháp nhân.

### Bước 9 — Kiểm ba lớp sau khi ghi nhận

1. Foundation/position records tại D có đúng không?
2. Incumbent Job Information tại D có đúng các trường được dẫn dắt không?
3. Reporting line/position chart và các bước tích hợp đã trong phạm vi kiểm tra có phản ánh đúng không?

Không dùng một org chart duy nhất làm bằng chứng cho tất cả. Cây position có thể đúng nhưng Job Information chưa đồng bộ; Job Information có thể đúng mà chart người chưa được cập nhật theo cơ chế nền tảng.

## 8. Capacity và vị trí trống: đọc đúng chỉ tiêu

### 8.1. Headcount khác FTE

Headcount đếm người/employments theo quy tắc báo cáo. FTE đo mức quy đổi làm việc toàn thời gian. Một position target FTE1 có một incumbent FTE0,6 là 1 người và 0,6FTE, không phải 0,6 người trong headcount.

Nếu báo cáo có concurrent employment hoặc global assignment, cần thêm quy tắc đếm theo person/employment. Các ca chính của bài không có những trường hợp đó.

### 8.2. Target FTE, multiple incumbents và position control là những thiết lập riêng

Target FTE mô tả capacity được hoạch định. Multiple Incumbents Allowed/Mass Position quyết định khả năng nhiều người cùng giữ position trong phạm vi hỗ trợ. Position control quyết định kiểm tra capacity theo thiết lập. Không suy target FTE1 tự chặn mọi trường hợp gán người vượt1 nếu các cơ chế kiểm soát chưa được cấu hình đúng.

SAP mô tả các trường này cùng To Be Hired trên position object. To Be Hired thể hiện nhu cầu tuyển theo thiết kế, không chỉ là phép tính “không có ai thì luôn true”. [SAP – Fields in the Position Object](https://help.sap.com/docs/successfactors-employee-central/implementing-position-management/understanding-position-object).

Không tắt position control hoặc cho phép multiple incumbents chỉ để import một record bị lỗi. Cần biết nhu cầu và ảnh hưởng thật, rồi thử đúng kênh nhập dữ liệu.

### 8.3. Remaining FTE không luôn là số positions trống

Một position không có incumbent target1 tạo gap1. Một position đã có người0,6/target1 tạo gap0,4. Cộng lại gap1,4 không có nghĩa có 1,4 mã position trống hoặc có thể tuyển thêm 1,4 người mà không xét multiple-incumbent policy.

Nếu một chỗ chỉ cho một incumbent, phần0,4 còn lại có thể cần quyết định tăng giờ người hiện có hoặc thay đổi thiết kế, không tự được dùng để thêm người thứ hai. Phép tính capacity và khả năng gán dữ liệu là hai phép kiểm khác nhau.

## 9. Ca chính: hai legal entities và một cơ cấu quản lý khu vực

### 9.1. Phạm vi và giả định

Tenant kiểm thử giả định EC-H21 dùng Employee Central Core và Position Management. Ngày cơ sở D0 là **01/01/N**; các record trong bảng có hiệu lực từ D0 và active, trừ khi nêu khác. Không có concurrent employment, global assignment, matrix relationship, payroll posting hoặc tích hợp tài chính chạy trong ca.

Thiết kế được duyệt:

- Hai legal entities LE-VN21 và LE-SG21, có country/region tương ứng theo dữ liệu mẫu.
- Business Unit BU-OPS21 và Division DV-SVC21 được dùng theo các quan hệ đã cấu hình.
- Hai departments riêng: DP-VN-SUP21 và DP-SG-SUP21.
- Mô hình cho phép BU/division dùng chung theo association được duyệt; department hợp lệ được xác định theo legal entity và cơ cấu đã nêu. Không giả định hệ thống tự áp hạn chế này khi chưa cấu hình.
- Position hierarchy là leading hierarchy.
- Position dẫn dắt legal entity, department và job code cho incumbent Job Information qua rule đã cấu hình ở các sự kiện hỗ trợ.
- Mỗi position chỉ cho một incumbent; targetFTE1, position-control policy của ca đã được cấu hình.
- Có một reporting relationship quản lý khu vực từ position SG đến parent position VN, được nghiệp vụ cho phép và cần kiểm như một ca cross-legal-entity reporting. Nó không chuyển legal employer.
- Quyền kiểm thử và workflow của ca đã được chuẩn bị để các bước thử có thể được hoàn tất; không dùng dữ liệu cá nhân thật.

### 9.2. Danh sách foundation data

| Loại | Mã | Nội dung/quan hệ hợp lệ trong ca |
|---|---|---|
| Legal Entity | LE-VN21 | Pháp nhân mẫu VN |
| Legal Entity | LE-SG21 | Pháp nhân mẫu SG |
| Business Unit | BU-OPS21 | Khối vận hành dùng trong phạm vi được duyệt |
| Division | DV-SVC21 | Dịch vụ, dưới BU-OPS21 theo mô hình |
| Department | DP-VN-SUP21 | Hỗ trợ VN, hợp lệ với LE-VN21/DV-SVC21 |
| Department | DP-SG-SUP21 | Hỗ trợ SG, hợp lệ với LE-SG21/DV-SVC21 |
| Job Classification | J-DIR21 | Giám đốc khu vực |
| Job Classification | J-MGR21 | Quản lý hỗ trợ |
| Job Classification | J-SPEC21 | Chuyên viên hỗ trợ |
| Job Classification | J-ANL21 | Chuyên viên phân tích |

Jobs được dùng chung trong phạm vi được duyệt, không mang mã legal entity theo mặc định. Việc J-MGR21 được dùng ở VN và SG không làm hai positions trở thành một position chung.

Không có requirement giữ thêm một tầng tổ chức khác trong ca. Nếu thực tế doanh nghiệp có thêm cấp, phải thiết kế đúng nhu cầu và cơ chế hỗ trợ, không tạo division/department giả chỉ để đủ số tầng trên hình mẫu.

### 9.3. Danh sách position và incumbents

Tất cả positions targetFTE1 và không cho nhiều incumbents:

| Position | Legal entity | Department | Job code | Parent position | Incumbent | FTE thực |
|---|---|---|---|---|---|---:|
| P-VNDIR21 | LE-VN21 | DP-VN-SUP21 | J-DIR21 | Không có parent trong phạm vi ca | E2101 | 1,0 |
| P-VNMGR21 | LE-VN21 | DP-VN-SUP21 | J-MGR21 | P-VNDIR21 | E2102 | 1,0 |
| P-VNSP121 | LE-VN21 | DP-VN-SUP21 | J-SPEC21 | P-VNMGR21 | E2103 | 0,6 |
| P-VNSP221 | LE-VN21 | DP-VN-SUP21 | J-SPEC21 | P-VNMGR21 | Chưa có | 0 |
| P-SGMGR21 | LE-SG21 | DP-SG-SUP21 | J-MGR21 | P-VNDIR21 | E2104 | 1,0 |
| P-SGANL21 | LE-SG21 | DP-SG-SUP21 | J-ANL21 | P-SGMGR21 | E2105 | 1,0 |

Parent của director không được đặt về chính director chỉ để tránh trường trống. Nếu tenant yêu cầu quy tắc manager/root ngoài phạm vi mẫu, cần xác định quy tắc đó riêng; ca không đặt một manager user giả.

Cây position khái niệm:

```text
P-VNDIR21 [E2101]
├─ P-VNMGR21 [E2102]
│  ├─ P-VNSP121 [E2103, FTE 0,6]
│  └─ P-VNSP221 [chưa có incumbent]
└─ P-SGMGR21 [E2104]
   └─ P-SGANL21 [E2105]
```

Cây này không đồng nhất với hierarchy Legal Entity → Department. Một position SG báo cáo lên position VN theo mô hình khu vực, trong khi legal entity của incumbent SG vẫn là LE-SG21.

### 9.4. Kết quả Job Information mong đợi

Với các parent positions đều có đúng một incumbent tại D0 trong quan hệ cần kiểm:

| Nhân viên | Position | Legal entity | Department | Job code | Manager mong đợi |
|---|---|---|---|---|---|
| E2102 | P-VNMGR21 | LE-VN21 | DP-VN-SUP21 | J-MGR21 | E2101 |
| E2103 | P-VNSP121 | LE-VN21 | DP-VN-SUP21 | J-SPEC21 | E2102 |
| E2104 | P-SGMGR21 | LE-SG21 | DP-SG-SUP21 | J-MGR21 | E2101 |
| E2105 | P-SGANL21 | LE-SG21 | DP-SG-SUP21 | J-ANL21 | E2104 |

Manager E2101 của E2104 không làm E2104 đổi sang LE-VN21. Ngược lại, E2103 không thể được coi là giữ một position SG chỉ vì cả hai positions cùng job code J-SPEC21; phải có đúng position assignment và legal entity theo thiết kế.

P-VNSP221 chưa có employee nên không có một record Job Information của “nhân viên trống”. Position và nhu cầu tuyển có thể được quản lý khi chưa có người; không tạo dummy employee để lấp chỗ trống.

### 9.5. Các bước dựng ca theo thứ tự

1. Xác nhận các record foundation data và associations hợp lệ tại D0.
2. Duy trì jobs cùng thuộc tính cần propagation.
3. Tạo P-VNDIR21, sau đó positions quản lý và các child positions.
4. Kiểm ba nhóm thuộc tính position: tổ chức, job và reporting/capacity.
5. Cấu hình/kiểm các rules cùng leading hierarchy như thiết kế đã nêu.
6. Gán incumbents bằng các giao dịch nhân sự đúng ngày, kiểm các trường default/sync.
7. Đối chiếu bảng Job Information với parent/incumbent thực tại D0.
8. Kiểm position chart và people reporting chart bằng vai trò thích hợp.
9. Kiểm capacity và vị trí trống theo cùng cutoff.

Các bước này là cách thực hiện một môi trường mẫu, không phải chỉ dẫn tạo lại dữ liệu đã có. Nếu tenant đã có record đúng, đọc và tái sử dụng theo phạm vi được phép; không tạo bản sao mã mới cho cùng đối tượng.

### 9.6. Phép tính kiểm soát số lượng

```text
Planned positions = 6
Tổng target FTE   = 6 × 1 = 6,0
Incumbents        = 5
Assigned FTE      = 1 + 1 + 0,6 + 1 + 1 = 4,6
Unassigned capacity theo phép tính = 6,0 − 4,6 = 1,4
```

1,4 gồm1,0 tại P-VNSP221 chưa có incumbent và0,4 tại P-VNSP121 đã có một incumbent FTE0,6. Không nói có1,4 positions trống.

Theo policy một incumbent/position của ca, không tự gán một người thứ hai FTE0,4 vào P-VNSP121 chỉ vì capacity còn0,4. Cần thay đổi được phê duyệt về giờ làm/position hoặc mô hình sharing nếu doanh nghiệp thực sự cần, rồi kiểm các thiết lập liên quan.

Headcount5 và FTE4,6 cùng đúng. Một report headcount dùng person hoặc employment phải ghi quy tắc, dù ca này không có trường hợp nhiều employment để gây khác biệt.

### 9.7. Các phép thử âm của mô hình

| Tình huống thử | Kết quả mong đợi theo thiết kế ca |
|---|---|
| Chọn LE-VN21 nhưng dùng DP-SG-SUP21 | Không được lưu một tổ hợp không hợp lệ; cơ chế chặn/điều chỉnh theo rule/association đã duyệt |
| Gán E2103 đến một position thuộc LE-SG21 trong khi giữ employment VN | Phải xử lý sự không nhất quán theo chính sách và validation; không coi như đổi department thông thường |
| Đặt parent P-VNMGR21 bằng chính P-VNMGR21 | Không chấp nhận self-cycle |
| Đặt P-VNDIR21 làm con của P-VNSP121 | Không tạo vòng lặp qua manager và specialist |
| Dùng job code inactive tại D0 | Không cho phép một reference không phù hợp ngày của giao dịch theo thiết kế |
| Gán thêm incumbent thứ hai vào position đơn | Không đạt policy ca dù tổng FTE có thể chưa vượt1 |
| Xem chart bằng user bị giới hạn target population | Phân biệt hạn chế quyền với record không tồn tại |

Những kết quả mong đợi này cần được chứng minh tại từng kênh đã nằm trong phạm vi triển khai. Không xem một thử nghiệm UI đã chặn là bằng chứng import/API cũng chặn giống hệt.

## 10. Ca tái tổ chức tương lai: thêm một cấp quản lý từ 01/07/N

### 10.1. Dữ kiện thay đổi

Đây là **nhánh tiếp tục ca chính**, không phải ca độc lập để cộng số lượng. Ngày D là **01/07/N**. Trước D giữ nguyên mô hình mục9.

Thay đổi được duyệt:

- Department mới DP-VN-CS21 bắt đầu D, hợp lệ trong cơ cấu LE-VN21/BU-OPS21/DV-SVC21.
- Position mới P-VNOPS21 bắt đầu D, thuộc LE-VN21, DP-VN-CS21, job J-MGR21, parent P-VNDIR21, targetFTE1, một incumbent.
- Nhân viên mẫu E2106 bắt đầu giữ P-VNOPS21 từ D, FTE1 theo giao dịch đã được phê duyệt.
- P-VNMGR21 đổi department sang DP-VN-CS21 và đổi parent sang P-VNOPS21 từ D.
- P-VNSP121 và P-VNSP221 đổi department sang DP-VN-CS21 từ D; parent vẫn là P-VNMGR21.
- Các positions SG và P-VNDIR21 giữ thuộc tính như trước.
- Jobs hiện có vẫn đúng; không tạo một job mới chỉ vì department của position đổi.
- Không có thay đổi legal employer cho E2102/E2103.

### 10.2. Kết quả theo thời điểm

| Kiểm tra | Ngày 30/06/N | Ngày 01/07/N sau xử lý đủ |
|---|---|---|
| Department của P-VNMGR21 | DP-VN-SUP21 | DP-VN-CS21 |
| Parent của P-VNMGR21 | P-VNDIR21 | P-VNOPS21 |
| Manager của E2102 | E2101 | E2106 |
| Department của E2103 | DP-VN-SUP21 | DP-VN-CS21 |
| Manager của E2103 | E2102 | E2102 |
| Position P-VNOPS21 | Chưa thuộc phạm vi active trước D | Active và E2106 là incumbent |
| E2104 legal entity/manager | LE-SG21 / E2101 | LE-SG21 / E2101 |

Manager của E2103 không đổi vì parent position trực tiếp của P-VNSP121 vẫn là P-VNMGR21 có E2102. Cấp trên của manager đổi không có nghĩa mọi nhân viên dưới đó lập tức báo cáo trực tiếp cho E2106.

P-VNSP221 vẫn không có Job Information incumbent; tuy nhiên department trên position phải đổi theo thiết kế. Không chỉ update positions đang có người rồi bỏ quên vị trí trống.

### 10.3. Phụ thuộc ngày D

DP-VN-CS21, P-VNOPS21 và assignment E2106 phải có trạng thái phù hợp tại D. Nếu E2106 chỉ bắt đầu D+1, vị trí cha có thể trống tại D; ca sẽ không còn đủ giả định để mặc định manager của E2102 là E2106 tại D.

Trước khi triển khai cần giải quyết rõ phương án một ngày trống: đổi kế hoạch hiệu lực nếu đó là lỗi, hoặc cấu hình/xác nhận xử lý vacant-parent phù hợp. Không tự điền một user manager khác để che thiếu dữ kiện rồi coi hierarchy đã nhất quán.

### 10.4. Xác minh sau thay đổi

Kiểm riêng:

1. Các history records của department và positions tại D−1 và D.
2. Rule mapping Position-to-Job Information đã đồng bộ đúng department/job fields.
3. Hierarchy adaptation đã tạo manager E2106 cho E2102 theo thiết kế và đúng ngày.
4. E2103 vẫn manager E2102, tránh thay cả cấp trên do nhầm level.
5. Positions SG và director không bị cập nhật ngoài scope.
6. Records tương lai khác đã có của incumbents không bị bỏ qua hoặc ghi đè sai.
7. Workflow/follow-up và report as-of-date đã phản ánh trạng thái actual/approved cần kiểm.

Một thay đổi parent position có thể liên quan cả hierarchy adaptation và sync các thuộc tính chung. Không mặc định chỉ được có một Job Information history record cho mọi scenario; đọc event reasons, effective date và kết quả theo chức năng trước khi gọi một record phát sinh là trùng.

### 10.5. Kiểm tổng sau D

Nếu tất cả thay đổi của ca được thực hiện:

```text
Planned positions = 7
Target FTE        = 7,0
Incumbents        = 6
Assigned FTE      = 4,6 + 1,0 = 5,6
Gap capacity      = 7,0 − 5,6 = 1,4
```

Gap không đổi1,4 vì chỉ thêm một position1FTE cùng incumbent1FTE. Bộ phận VN đổi cách tổ chức và reporting, không tạo thêm một vacancy ngoài dữ kiện.

Số lượng khớp là một kiểm soát cần thiết nhưng chưa đủ: nếu E2102 vẫn manager E2101 ngày D thì capacity vẫn đúng còn quan hệ báo cáo sai. Phải đối chiếu cả count/FTE và dữ liệu từng record.

## 11. Import, API và các tác vụ follow-up

### 11.1. Không mặc định cùng hành vi với UI

Một position import thành công có thể chưa đồng bộ Job Information nếu follow-up/sync chưa được cấu hình hoặc chưa được kích hoạt đúng kênh. Ngược lại, import có thể kích hoạt thay đổi nhiều incumbents khi các cơ chế liên quan được bật.

Tài liệu SAP mô tả follow-up sau position import gồm hierarchy adaptation, Position-to-Job Information sync, matrix/job relationship sync và cập nhật To Be Hired, với điều kiện cần thiết lập riêng. [SAP – Follow-Up Processes after Position Import](https://help.sap.com/docs/successfactors-employee-central/implementing-position-management/follow-up-processes-after-position-import?ai=true).

Khi dùng import, đọc template hiện hành, effective dates, keys, các tham số follow-up được hỗ trợ và log. Không tự suy file có cột department là đủ để đổi cả employee department và manager.

### 11.2. Các kiểm soát trước và sau import

Trước import:

- Chốt một tập record nhỏ có thể kiểm được và ngày hiệu lực.
- Nạp/có sẵn các record tham chiếu theo đúng phụ thuộc.
- Xác định rule, sync và workflow nào có thể chạy hoặc không chạy ở kênh đó.
- Kiểm future records, shared positions và phạm vi incumbents.
- Lưu hiện trạng cần đối chiếu trong hồ sơ thử nghiệm được phép.

Sau import:

- Đọc trạng thái từng record, lỗi/warnings và phần follow-up.
- Đọc lại position đúng ngày, không chỉ nhìn tổng số file đã xử lý.
- Đọc Job Information của các incumbents và manager outcomes.
- Kiểm những dòng không có incumbent và những dòng tương lai.
- Xác nhận không tác động đối tượng ngoài scope.
- Kiểm các validation quan trọng bằng dữ liệu đầu ra; không suy mọi Job Information validation UI đã được chạy trong follow-up.

Không dùng full-purge hoặc xóa lịch sử như một thao tác mặc định để “nạp lại cho sạch”. Cách cập nhật và phục hồi phải theo loại object, quy trình và phạm vi được phép.

### 11.3. Tác vụ nền không thay thế thiết kế đúng

Automated hierarchy adaptation có thể giúp đồng bộ manager theo position hierarchy trong các tình huống hỗ trợ. Tác vụ Position-to-Job Information synchronization cho các record tương lai có phạm vi và tham số riêng. Không coi hai job là một hoặc tạo nhiều lịch chạy để chữa một rule sai.

SAP mô tả daily hierarchy adaptation áp dụng toàn tổ chức và có điều kiện lịch chạy. Vì vậy, đánh giá phạm vi tác động trước khi bật hoặc chạy job trong một tenant thật; không dùng nó như correction riêng cho một nhân viên mà bỏ qua toàn cục. [SAP – Setting Up Automated Hierarchy Adaptation](https://help.sap.com/docs/successfactors-employee-central/implementing-position-management/setting-up-automated-hierarchy-adaptation?locale=en-US).

Nếu chart/report chưa phản ánh đúng, lần theo record và job/log trước. Không tạo lại positions hoặc sửa manager bằng nhiều kênh cùng lúc vì sẽ khó biết nguồn nào đang dẫn dắt.

## 12. Chẩn đoán khi cấu trúc nhìn có vẻ đúng nhưng dữ liệu chưa nhất quán

| Hiện tượng | Kiểm tra trước | Không kết luận vội |
|---|---|---|
| Không thấy legal entity trong dropdown | Quyền value help/object, ngày hiệu lực, status, criteria | Chắc chắn phải tạo legal entity mới |
| Chọn legal entity nhưng department vẫn sai | Association data, dependent field handling, validation theo kênh | Tên department giống là đủ |
| Job code có nhưng job level không điền vào position | Rule propagation, trigger, field mapping và hiệu lực | Job master bị mất |
| Position đúng department nhưng employee vẫn department cũ | Sync setting/rule, event, effective date, workflow/follow-up và quyền | Chỉ cần sửa org chart |
| Sửa job code trên employee rồi bị quay lại | Source authority và Position-to-Job Information rule | Hệ thống không cho đổi nghề |
| Parent position đúng nhưng manager sai | Leading hierarchy, incumbent tại ngày D, adaptation và log | Department head tự phải là manager |
| Có vị trí trống nhưng không chọn được khi hire | Status/effective date, company filter, To Be Hired filter, quyền và các điều kiện | Position không tồn tại |
| Count đúng nhưng FTE sai | Unit/standard hours/FTE source, target và assignment | Có đủ người nghĩa là đủ capacity |
| Import báo thành công, Job Information không đổi | Follow-up/sync configuration và trigger của import | Import đã xử lý đầy đủ mọi bước |
| Chart người khác cây position | Job Information manager, hierarchy adaptation, cơ chế cập nhật chart và quyền | Xóa/tạo lại position sẽ sửa được |
| SG manager báo cáo VN và có cùng job code | Mô hình cross-entity reporting đã duyệt và từng legal entity assignment | Quan hệ báo cáo làm hợp nhất hai pháp nhân |
| Tạo legal entity EC nhưng payroll/FI không thấy | Mapping, replication, dữ liệu đích và log tích hợp | Lưu EC tự tạo company code ở hệ thống khác |

### 12.1. Tách quyền khỏi sự tồn tại của record

Một người dùng không có quyền xem future data có thể không thấy thay đổi 01/07 trước khi nó có hiệu lực trong một ngữ cảnh nhất định. Một người không có quyền đọc MDF object có thể không thấy value help. Không tạo record trùng để “hiện lại” dữ liệu.

Xác minh bằng vai trò phù hợp và nguồn được phép, rồi đối chiếu cùng as-of date. Nếu cần người có quyền hỗ trợ, báo rõ thuộc tính chưa đọc được; không suy đoán nó rỗng.

### 12.2. Tách dữ liệu nguồn khỏi lỗi hiển thị

Đọc Position record và employee Job Information trước khi kết luận chart sai nguồn. Nếu chúng không nhất quán, xác định mapping/event/job liên quan. Nếu chúng đã đúng mà một chart chưa phản ánh, xem cơ chế cập nhật hiển thị/nền tảng phù hợp và các bộ lọc/quyền.

Không thay lại manager nhiều lần trên employee trong mô hình position-led để đuổi theo chart. Làm vậy có thể tạo history không cần thiết hoặc bị rule gán lại, trong khi parent/incumbent nguồn vẫn sai.

### 12.3. Parent trống và nhiều incumbents cần phương án cụ thể

Một parent position trống có thể dẫn đến tìm manager ở cấp cao hơn hoặc cách xử lý khác theo chức năng/settings. Nếu parent có nhiều incumbents, hệ thống cần cơ chế xác định manager trong các tình huống hỗ trợ. Không giả định luôn chọn incumbent được tạo đầu tiên hay người có FTE cao nhất.

Trong mô hình nhiều người cùng position, thay parent hoặc thuộc tính position có thể tác động nhiều incumbents. Cần đưa tất cả họ vào phạm vi thử, không chỉ nhân viên đang được người dùng mở màn hình.

### 12.4. Matrix không được dùng để che line hierarchy sai

Nếu yêu cầu là dotted-line manager, sử dụng relation type và cơ chế đồng bộ phù hợp. Nếu line manager đang sai do parent position không đúng, thêm matrix relationship không sửa line reporting.

Khi một matrix manager rời vị trí, cần chính sách xử lý vacancy, người thay thế và ngày kết thúc quan hệ. Không tự giữ một relationship tới employment đã kết thúc chỉ vì department chưa đổi.

## 13. Đối chiếu khi có tích hợp payroll, tài chính hoặc hệ thống nhân sự khác

Tạo legal entity, department hoặc position trong EC không tự tạo chứng từ FI, company code, cost center master hoặc kết quả payroll ở hệ thống khác. Tích hợp cần mapping đối tượng, giá trị mã, ngày hiệu lực và trạng thái gửi/nhận rõ.

Trong phạm vi thiết kế có tích hợp, cần kiểm:

1. Mỗi mã EC được mapping đến đối tượng đích nào; có yêu cầu dùng cùng mã hay có bảng chuyển đổi?
2. Dữ liệu tổ chức nào là nguồn chuẩn ở EC, dữ liệu nào do hệ thống khác sở hữu?
3. Đối tượng được nạp trước hay sau employee assignment ở đích?
4. Effective date, code length, country/region và các giá trị phụ thuộc có tương thích không?
5. Record đã được gửi, nhận thành công hay chỉ có trong EC?
6. Thay đổi department/manager có tác động được cấu hình nào đến cost assignment, workflow hoặc payroll scope?
7. Có history và future records nào bị cắt/mapping khác ở đích không?

Bài không mặc định legal entity code phải bằng company code code trong mọi integration. Cần xác nhận thiết kế và mapping theo sản phẩm/kịch bản. Nếu mô hình quy định quan hệ một-một, phải kiểm cả mapping và record đích chứ không suy từ tên.

Cost center là một đối tượng liên quan nhưng không đồng nhất department. Một department có thể dùng cost assignment theo quy tắc riêng; đổi department không tự có nghĩa phải chuyển toàn bộ chi phí hoặc tạo một journal entry mới. Những xử lý đó thuộc cấu hình/tích hợp và quy trình kế toán liên quan, cần kiểm riêng khi nằm trong yêu cầu.

## 14. Bộ bằng chứng nghiệm thu

Một kết quả thiết lập có thể kiểm chứng cần bao gồm:

| Phần hồ sơ | Nội dung tối thiểu |
|---|---|
| Mô hình nghiệp vụ | Legal entities, cơ cấu tổ chức, job architecture, positions và các reporting/matrix relationships |
| Quy tắc mã | External codes, tên, owner và quy tắc giữ mã khi đổi tên/người |
| Hiệu lực | Ngày bắt đầu/trạng thái của master, association, position và employee records |
| Cấu hình | Association definitions/data, field criteria, rules, source authority, leading hierarchy và sync mappings |
| Quyền và workflow | Vai trò thực hiện, vai trò sử dụng, target population và các phê duyệt áp dụng |
| Dữ liệu thử | Position/employee IDs mẫu, sự kiện, ngày, expected result và kênh UI/import/API |
| Readback | Master/position/Job Information đúng as-of date; manager và các thuộc tính dẫn dắt |
| Capacity | Position count, incumbent count, target/assigned FTE, To Be Hired theo thiết kế |
| Follow-up | Trạng thái/log của sync/adaptation và các xử lý nền trong scope |
| Ngoài phạm vi | Những integration, quốc gia hoặc use case chưa được thử |
| Phát hiện còn lại | Record, ngày, trường và bằng chứng còn thiếu; không gộp thành “lỗi org” chung |

Ví dụ kết luận phù hợp với ca cơ sở:

> Tại D0 trong EC-H21, sáu positions hợp lệ theo foundation data và năm incumbents được gán đúng; assigned FTE4,6 so target6,0. Manager của E2102/E2103/E2104/E2105 lần lượt là E2101/E2102/E2101/E2104. Position trống P-VNSP221 không có dummy employee. Đã xác minh các trường đồng bộ trong mapping và value-help tests của kênh UI được giao; chưa suy rộng sang import/API nếu chưa thử.

Ví dụ kết luận phù hợp với tái tổ chức:

> Tại30/06/N, dữ liệu giữ cấu trúc cũ. Tại01/07/N sau các bước đã phê duyệt, P-VNMGR21 thuộc department mới, parent P-VNOPS21 và E2102 có manager E2106; E2103 vẫn manager E2102. Bảy positions, sáu incumbents và FTE5,6/7,0 khớp dữ kiện. Các record SG không đổi.

Lưu ý phạm vi của kết luận: master đúng chưa chứng minh workflow approvals, payroll replication hoặc chart platform đã đạt nếu các bước đó chưa có bằng chứng. Không báo “hoàn tất vòng đời nhân sự” chỉ từ việc tạo được Position object.

## 15. Bài tập thực hành

Các bài dưới đây **độc lập với ca chính và với nhau**. Tất cả mã là giả định, ngày dùng nămN. Tự giải trước khi đọc đáp án.

### Bài 1 — Phân biệt đối tượng

Đánh dấu đúng hoặc sai và giải thích ngắn:

1. Một Job Classification bắt buộc tương ứng đúng một position và một nhân viên.
2. Department name giống nhau chứng minh hai record là cùng một đơn vị.
3. Legal entity của nhân viên tự đổi khi manager chuyển sang pháp nhân khác.
4. Position có thể tồn tại khi chưa có incumbent.
5. Chọn job code trên Position tự bảo đảm mọi trường Job Classification đã propagate dù chưa cấu hình rule.
6. Parent position đúng tại hôm nay bảo đảm manager đúng cho mọi ngày lịch sử.
7. Matrix relationship và parent line position là hai cách thể hiện cùng một trường dữ liệu.
8. Cần kiểm Position record, employee Job Information và reporting outcome ở cùng ngày hiệu lực.

### Bài 2 — Dùng job chung và tính capacity

Ca H221 có năm positions targetFTE1, cùng hiệu lực và active. Ba positions dùng job J-SPEC, hai positions dùng J-MGR. Tất cả positions chỉ cho một incumbent. Bốn positions đã có người với FTE1,0;1,0;1,0;0,5. Position còn lại chưa có incumbent. Không có nhiều employment.

Hỏi:

1. Có cần năm job codes chỉ vì có năm positions không?
2. Headcount, planned FTE, assigned FTE và gap capacity là bao nhiêu?
3. Có bao nhiêu mã position hoàn toàn không có incumbent?
4. Có thể tự gán thêm người FTE0,5 vào position đã có người0,5 chỉ vì còn capacity không?

### Bài 3 — Ngày hiệu lực không khớp

Department DP-NEW222 bắt đầu01/08/N. Position P222 có một record đổi sang DP-NEW222 từ31/07/N. Employee E222 đang được xử lý Job Information thay đổi từ31/07/N. Các record khác được xác nhận hợp lệ.

Hãy xác định xung đột và ngày nào cần kiểm. Có thể correction department về01/01 chỉ để tránh lỗi mà không hỏi lại dữ kiện nghiệp vụ không? Nếu ngày dự kiến thực tế là01/08, cần xử lý những lớp dữ liệu nào để nhất quán?

### Bài 4 — Dropdown trống và dữ liệu ngoài mô hình

Ca A223 dùng mô hình đã duyệt: LE-A chỉ được chọn DP-A, LE-B chỉ được chọn DP-B tại ngàyD. Admin thấy đủ các record active nhưng một HR user không thấy DP-A trong value help. Một file import khác đã tạo một tổ hợp LE-A/DP-B.

Hãy nêu ba nhóm nguyên nhân cần kiểm cho dropdown và vì sao không được tạo DP-A bản sao. Đối với import, vì sao việc UI đã lọc đúng chưa đủ chứng minh toàn bộ kênh nhập hợp lệ? Cần đối chiếu dữ liệu/config/log nào?

### Bài 5 — Job Information bị gán lại từ Position

Ca S224 đã chọn mô hình position-led. Position P224 có job code J-OLD; rule Position-to-Job Information có mapping job code và đang hoạt động trong scenario được thử. Người dùng đổi employee job code sang J-NEW nhưng vẫn giữ P224; kết quả lại là J-OLD. Nhu cầu được duyệt là thay công việc của chỗ làm từ ngàyD, không chỉ đổi một nhãn cá nhân.

Hãy giải thích nguồn gán lại và vị trí cần xem xét thay đổi. Vì sao không nên tắt toàn bộ sync hoặc tạo job code thứ ba để làm giao dịch lưu được? Nếu use case thực tế là một ngoại lệ cá nhân, cần làm rõ thêm quyết định gì?

### Bài 6 — Thay parent của manager

Tại30/09/N:

```text
P-DIR [E-DIR]
└─ P-MGR [E-MGR]
   └─ P-SPEC [E-SPEC]
```

Từ01/10/N, thiết kế thêm P-OPS có incumbent E-OPS và chuyển parent của P-MGR sang P-OPS. P-OPS thuộc dưới P-DIR; P-SPEC vẫn thuộc P-MGR. Position hierarchy leading và các bước follow-up đã hoàn tất trong scenario hỗ trợ.

Manager của E-MGR và E-SPEC từ01/10 phải là ai? Nếu E-OPS chỉ bắt đầu02/10, có đủ dữ kiện để mặc định E-MGR báo cáo E-OPS ngày01/10 không? Cần kiểm những time slices nào?

### Bài 7 — Import Position thành công nhưng người không đổi

Ca I225 import đổi department của P225 từ ngàyD. Log ghi record position được xử lý thành công, nhưng incumbent Job Information vẫn department cũ. Chưa có bằng chứng về sync parameters/follow-up hoặc workflow.

Hãy liệt kê trình tự kiểm tra trước khi chạy lại import. Vì sao không nên sửa employee trực tiếp ngay khi chưa xác định nguồn dẫn dắt? Có thể kết luận mọi Job Information validation/workflow UI đã chạy chỉ từ log import thành công không?

### Bài 8 — Shared position và capacity

Ca F226 độc lập cho phép multiple incumbents theo thiết kế, position control bật và target FTE1,5. Hai incumbents có FTE0,8 và0,6 tại ngàyD. Có đề xuất thêm một incumbent FTE0,2 cũng từD. Không có ai rời đi hoặc giảm FTE trong ngày.

Tính assigned FTE trước/sau đề xuất, gap trước và phần vượt sau. Headcount tại position trước/sau là bao nhiêu nếu đề xuất được chấp nhận? Vì sao không được suy “multiple incumbents allowed” nghĩa là không kiểm FTE? Có thể xác định To Be Hired cuối cùng chỉ bằng phép tính này mà không đọc setting không?

## 16. Đáp án để tự đối chiếu

### Đáp án bài 1

1. **Sai.** Job Classification là loại công việc và có thể được nhiều positions dùng; position/incumbent là lớp khác.
2. **Sai.** Phải đọc external code, phạm vi, effective date và các quan hệ. Tên giống không phải khóa định danh.
3. **Sai.** Manager/reporting không tự thay legal employer của employment.
4. **Đúng.** Vị trí có thể được hoạch định và duy trì khi chưa có người.
5. **Sai.** Propagation cần business rule/trigger/mapping được cấu hình và scenario hỗ trợ.
6. **Sai.** Parent, incumbent và Job Information có lịch hiệu lực; phải đọc đúng ngày.
7. **Sai.** Matrix/job relationship có loại và cơ chế riêng, không thay parent line hierarchy một cách tùy ý.
8. **Đúng.** Một lớp đúng chưa đủ chứng minh các lớp kia đã đồng bộ.

### Đáp án bài 2

1. Không. Theo dữ kiện có thể dùng hai job codes J-SPEC và J-MGR cho năm positions. Chỉ tách thêm job khi có khác biệt kiến trúc công việc được phê duyệt.
2. Planned FTE5,0; headcount4; assigned FTE3,5; gap capacity1,5.
3. Một position hoàn toàn chưa có incumbent. Gap1,5 gồm1,0 ở vị trí trống và0,5 ở vị trí đã có người làm0,5.
4. Không theo policy một incumbent/position của ca. Cần quyết định hợp lệ về FTE của người hiện có hoặc thiết kế positions/sharing; capacity dư không tự cho phép một incumbent thứ hai.

### Đáp án bài 3

Position/employee đang tham chiếu department vào31/07, sớm hơn hiệu lực01/08 của DP-NEW222. Cần đọc records tại31/07,01/08 và các future records liên quan.

Không correction về01/01 chỉ để tránh lỗi nếu nghiệp vụ không có căn cứ cho department tồn tại từ ngày đó. Nếu ngày đúng là01/08, điều chỉnh kế hoạch record Position, employee Job Information và các follow-up/associations có liên quan cho cùng hiệu lực, giữ lịch sử trước đó đúng. Nếu ngày đúng thực sự31/07, cần quyết định sửa foundation effective date cùng đánh giá phụ thuộc, không tự suy.

### Đáp án bài 4

Dropdown cần kiểm ít nhất:

- Quyền đọc/value help/object và phạm vi người dùng.
- As-of date, trạng thái và record hiệu lực.
- Association definitions/data, field criteria hoặc filters/rules trong ngữ cảnh nhập.

Không tạo bản sao vì DP-A đã tồn tại; bản sao có thể làm báo cáo và integration chia đôi cùng một đơn vị mà không giải quyết quyền/criteria.

UI filtering chỉ chứng minh hành vi UI được thử. Import có đường validation/follow-up riêng cần xác nhận. Đọc file/record effective date, keys, association data, rule setup của kênh, import logs và dữ liệu readback. Tổ hợp LE-A/DP-B không đạt mô hình đã duyệt dù record được nạp; cần xử lý nguồn/validation và correction theo quy trình, không coi import success là nghiệm thu nghiệp vụ.

### Đáp án bài 5

Rule position-led đang lấy J-OLD từ P224 và gán lại employee. Theo nhu cầu “đổi công việc của chỗ làm”, cần xem record P224 effective D, Job Classification J-NEW và propagation/sync mappings, sau đó kiểm incumbent Job Information tại D.

Tắt sync toàn tổ chức có thể gây bất nhất các fields/nhân viên khác. Job code thứ ba không giải quyết nguồn dẫn dắt; cùng rule có thể tiếp tục gán lại.

Nếu thật sự là ngoại lệ cá nhân, cần chốt job code có còn là thuộc tính chung của position hay không, có cần position transfer/reclassification hoặc một trường title/attribute riêng, và ai có quyền thay đổi. Không tự sửa mapping hai chiều chỉ vì một lần lưu chưa đạt.

### Đáp án bài 6

Từ01/10 theo dữ kiện đầy đủ:

- E-MGR có manager E-OPS.
- E-SPEC vẫn manager E-MGR.
- E-OPS có manager E-DIR theo parent của P-OPS.

E-SPEC không trực tiếp chuyển manager sang E-OPS chỉ vì cấp trên của manager đổi.

Nếu E-OPS chỉ bắt đầu02/10, chưa đủ dữ kiện để mặc định E-MGR có manager E-OPS ngày01/10. Cần kiểm P-OPS, parent hierarchy, assignment/incumbent E-OPS và Job Information của các người liên quan tại30/09,01/10,02/10, cùng chính sách vacant-parent. Không tự điền manager người chưa có assignment hiệu lực tại ngày cần kiểm.

### Đáp án bài 7

Đọc lại position effective D trước; xác nhận import đúng record/field và trạng thái approved cần thiết. Sau đó kiểm Position-to-Job Information setting, rule mapping, trigger/parameters của import, follow-up log, quyền, event reason, incumbent assignment và future Job Information records.

Xác định nguồn dẫn dắt trước correction. Nếu Position là nguồn, sửa employee trực tiếp có thể bị gán lại hoặc che việc follow-up chưa chạy. Nếu thiết kế không yêu cầu sync field đó, cần làm rõ nhu cầu thay vì coi hệ thống lỗi.

Không thể kết luận mọi validation/workflow UI đã chạy từ log position import. Phải đọc hành vi của kênh và các kết quả Job Information/follow-up cụ thể; test run hoặc import một bước thành công chưa chứng minh toàn luồng đã hoàn tất.

### Đáp án bài 8

```text
Assigned trước = 0,8 + 0,6 = 1,4 FTE
Gap trước      = 1,5 − 1,4 = 0,1 FTE

Assigned sau đề xuất = 1,4 + 0,2 = 1,6 FTE
Phần vượt target     = 1,6 − 1,5 = 0,1 FTE
```

Headcount trước là2. Nếu đề xuất được chấp nhận thì headcount sẽ là3, nhưng trong ca cần kiểm/reject hoặc xử lý phần vượt theo policy position control, không coi đề xuất đã hợp lệ.

Multiple incumbents allowed cho phép nhiều người về cấu trúc assignment, không tự bỏ kiểm capacity. To Be Hired còn phụ thuộc settings và nhu cầu tuyển; không suy trạng thái cuối chỉ từ arithmetic mà chưa đọc các thiết lập cập nhật.

## 17. Câu hỏi chốt trước khi hoàn tất thiết lập

Một mô hình Employee Central có thể vận hành cần trả lời rõ: legal entity nào sở hữu employment, department nào hợp lệ, job nào mô tả công việc, position nào là chỗ làm được hoạch định và hierarchy nào dẫn dắt manager. Những câu trả lời phải đúng tại cùng ngày hiệu lực.

Trước nghiệm thu, đối chiếu các foundation records, position attributes, incumbent Job Information và manager outcomes; kiểm vai trò người dùng, các kênh nhập đã triển khai và follow-up thực sự hoàn tất. Count/FTE đúng giúp kiểm capacity, còn quan hệ và lịch sử đúng mới giải thích được nhân viên đang thuộc đâu và báo cáo cho ai.

Mô hình tổ chức là nền cho những sự kiện vòng đời tiếp theo. Dữ liệu chủ và nguồn dẫn dắt rõ ràng giúp tuyển mới, điều chuyển, thay manager và tích hợp downstream có thể được kiểm chứng bằng record, ngày và quy tắc cụ thể.
