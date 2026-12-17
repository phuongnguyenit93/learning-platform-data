# Gán vai trò quản trị, mô hình hóa và đọc dữ liệu

> **Trọng tâm bài học:** Chọn quyền theo việc cần làm, gắn đúng không gian và chứng minh từng người chỉ thực hiện được công việc cùng phạm vi dữ liệu đã duyệt. **Nguyên tắc cốt lõi:** Kiểm riêng quyền thao tác, ranh giới đối tượng và tập chứng từ dưới đúng danh tính; một tên role có chữ “đọc” hay một tổng khớp không thay thế cả ba cửa bằng chứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tách quyền toàn tenant, quyền theo space, quyền đọc đối tượng và điều kiện giới hạn dòng.
- Chọn giữa nhóm quản trị không gian, mô hình hóa, đọc trong Datasphere và chỉ tiêu thụ dữ liệu bằng công cụ phân tích.
- Lập hồ sơ user–role–space, chỉ ra quyền bổ sung cần xác nhận thay vì suy từ tên template.
- Đọc ma trận cho phép/từ chối của ba nhóm công việc mà không nhầm với ma trận mặc định đầy đủ của sản phẩm.
- Tính số dòng, chứng từ và tiền theo từng danh tính, phát hiện mất dòng 0 hoặc sai lệch bù trừ.
- Ghi kết luận có giới hạn, xử lý ngoại lệ và kiểm lại sau đổi vai trò mà không mở rộng quyền để làm số khớp.

Trong SAP Data Analytics, một sản phẩm dữ liệu đi từ chứng từ SAP qua các lớp mô hình đến báo cáo thường cần nhiều người tham gia. Người quản trị không gian quản lý thành viên và cấu hình được giao; người mô hình hóa chuẩn bị dữ liệu; người đọc sử dụng đầu ra đã công bố. Nếu ba nhu cầu này bị gom thành một quyền rộng, báo cáo có thể đúng số nhưng thiết kế truy cập vẫn sai.

Bài học thuộc chương **Không gian Datasphere**, tập trung vào hồ sơ gán vai trò và cách nghiệm thu. Không triển khai tenant, không cấp quyền trên SAP thật, không tạo tài khoản kỹ thuật và không thay đổi chính sách truy cập. Mọi người dùng, space, view, chứng từ và biên bản dưới đây đều là dữ liệu tổng hợp. Phần thao tác là kế hoạch để một quản trị viên được ủy quyền rà soát trong sandbox; JavaScript chỉ tính kỳ vọng từ hằng số, không kết nối SAP.

## 1. Phải trả lời bốn câu hỏi trước khi chọn vai trò

Một yêu cầu như “cho Lan quyền xem báo cáo tài chính” chưa đủ để gán quyền. Cần biết Lan xem ở đâu, xem đối tượng nào, được thấy dòng nào và có cần sửa mô hình hay không. Tên phòng ban hoặc việc Lan là người phê duyệt số liệu không tự trả lời bốn câu hỏi đó.

| Lớp cần xác nhận | Câu hỏi cụ thể | Ví dụ của bài | Không được suy ra |
|---|---|---|---|
| Danh tính | Ai thực sự thực thi yêu cầu tại Datasphere? | `U_VIEW_A`, một ID giả lập ổn định | Tên người mở máy chính là danh tính phía nguồn |
| Khả năng thao tác | Người đó cần quản lý, mô hình hóa hay tiêu thụ? | Chỉ đọc đầu ra đã công bố | Cần Modeler chỉ vì báo cáo có nhiều chiều |
| Phạm vi đối tượng | Quyền được dùng trong space nào và trên đường đọc nào? | `FIN_WORK`, view `V_DOC_REPORT` | Có một role là được vào mọi space |
| Phạm vi dữ liệu | Những dòng nào thuộc chính sách được duyệt? | Công ty A100, đúng năm/kỳ và snapshot kiểm thử | Thấy space đồng nghĩa thấy mọi công ty; filter giao diện là kiểm soát quyền |

**Quyền thao tác và quyền dữ liệu là hai phép kiểm khác nhau.** Người có khả năng mở công cụ có thể chưa được đọc view; người đọc được view có thể chỉ được thấy một phần dòng. Ngược lại, quyền thay mô hình hoặc quản trị một vùng tin cậy có thể rộng hơn nhiều so với việc xem một báo cáo.

Đừng dùng phương trình “role + company = quyền thực tế” như mô tả triển khai hoàn chỉnh. Quyền thực tế còn phụ thuộc tập vai trò đã gán, phạm vi từng gán, quyền của đường tiêu thụ, đối tượng được công bố, danh tính có hiệu lực và các kiểm soát dữ liệu đang áp dụng. Bài này chốt các yếu tố đó trong hợp đồng giả lập để tập trung vào lập luận.

### 1.1. Global và scoped không phải hai cấp cao, thấp của cùng một nút

Tài liệu [Managing Roles and Privileges](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/3740dacbc2794f33bb5d8d42216cc3bc.html) phân biệt vai trò toàn tenant với vai trò theo phạm vi. Với một scoped role, phải xem đồng thời template hoặc custom role làm cơ sở, các space và các gán người dùng tương ứng. Một người có thể có khả năng mô hình hóa trong space này và chỉ đọc trong space khác.

Trong hồ sơ học tập, ghi một gán thành bộ `USER_ID – ROLE_ID – SPACE_ID`, không chỉ ghi tên role vào ô người dùng. Hai dòng cùng user và cùng role nhưng khác space không phải bản sao dư để xóa tùy ý. Chúng là hai phạm vi cần người có thẩm quyền xác nhận riêng.

Ví dụ, hồ sơ “U_MODEL có `SR_FIN_MODEL`” chưa chứng minh người này được làm trong `FIN_WORK`. Ngay cả khi role đó chứa nhiều space, người rà soát vẫn cần xác nhận đúng gán cho người này và chính sách cấp theo phương thức đang sử dụng. Không diễn giải một danh sách user và một danh sách space thành tích Descartes nếu chưa biết cách chúng được liên kết.

### 1.2. Quyền xem mô hình khác quyền tiêu thụ đầu ra

Một người cần mở cấu trúc view trong Datasphere có nhu cầu khác người chỉ mở một báo cáo SAC. Lựa chọn vai trò theo nhu cầu thứ hai không nên kéo theo quyền sửa Data Builder. Đồng thời, không coi mọi đối tượng “đọc được” là có thể preview dữ liệu thô.

Theo [Privileges and Permissions](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/d7350c6823a14733a7a5727bad8371aa.html), quyền đọc dữ liệu đầu ra được công bố có giới hạn khác quyền preview bảng, view chưa công bố hoặc node trung gian. Vì vậy cần ghi rõ loại đối tượng và điểm quan sát; ảnh một nút Preview có hoặc không có không phải bản đồ quyền hoàn chỉnh.

## 2. Chọn nhóm vai trò theo công việc, không theo chức danh

Bảng sau là bản định hướng ngắn theo [Standard Roles Delivered with SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a50a51d80d5746c9b805a2aacbb7e4ee.html?locale=en-US&state=PRODUCTION&version=cloud). Không phải bản sao danh sách privilege đầy đủ; trước triển khai phải tra tổ hợp chính xác theo phiên bản tenant.

| Nhu cầu | Họ vai trò liên quan | Điểm phân biệt |
|---|---|---|
| Quản trị tenant | DW Administrator | Quản trị user, role, space; không tự có quyền vào ứng dụng mô hình như Data Builder |
| Quản trị space được giao | DW Space Administrator, dùng scoped role thích hợp | Quản lý trong space; không đồng nhất với quyền phân bổ tài nguyên toàn tenant |
| Tạo, sửa mô hình | DW Modeler, dùng scoped role thích hợp | Làm việc với đối tượng mô hình trong phạm vi được giao |
| Đọc đối tượng trong Datasphere | DW Viewer, dùng scoped role thích hợp | Đọc, không sửa; preview dữ liệu có giới hạn theo loại đầu ra |
| Chỉ tiêu thụ đầu ra bằng client phân tích | DW Consumer, dùng scoped role thích hợp | Không phải quyền đăng nhập giao diện Datasphere |

### 2.1. Không dùng DW Administrator như thuốc chữa mọi lỗi

DW Administrator không phải cách thay cho việc xác định user–role–space. Việc một tài khoản quản trị không mở Data Builder không chứng minh cần thêm quyền quản trị mạnh hơn. Đó có thể là khác biệt giữa quyền toàn tenant và công việc mô hình hóa theo space.

Chiều ngược lại cũng quan trọng: **không được suy rằng tài khoản quản trị tenant “không thể thấy dữ liệu” chỉ vì không có Data Builder**. Một privilege toàn cục có thể có tác động rộng qua công cụ hoặc đường quản trị khác. Tài liệu về quyền có cảnh báo riêng cho `Manage` trên Spaces và Space Files. Đánh giá rủi ro phải dựa vào tập privilege thực tế, không chỉ những ứng dụng tài khoản mở được.

Trong case này, tài khoản quản trị tenant chỉ là người thực hiện thay đổi đã duyệt và cung cấp bằng chứng cấu hình. Không dùng tài khoản đó làm viewer chuẩn, không sao chép quyền của tài khoản đó cho người dùng cuối và không kết luận phạm vi dòng từ ảnh chụp dưới quyền quản trị.

### 2.2. Quản trị space không chỉ là checkbox “admin”

Một công việc quản trị space có thể cần privilege theo space và một số privilege toàn cục bổ sung. Không giả định một scoped role duy nhất đáp ứng mọi thao tác quản trị, vận chuyển hoặc vận hành. Tra nhiệm vụ cụ thể trong [Privileges by App, Tool, Object, and Task](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/2d8b7d04dcae402f911d119437ce0a74.html).

Ví dụ cần quản lý gán thành viên thì phải xác nhận quyền liên quan `Scoped Role User Assignment (Manage)` cùng quyền space cần thiết. Đó không phải lý do cấp quyền quản lý mọi role toàn tenant. Nếu nhiệm vụ vận chuyển nội dung phát sinh sau này, nó cần hồ sơ riêng; bài này không cấp kèm “để sau dùng”.

Tài liệu [Control User Access to Your Space](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/9d59fe511ae644d98384897443054c16.html) là điểm đối chiếu cho quản trị thành viên trong space. Phân biệt người duy trì gán trong một phạm vi đã có với người tạo hoặc thay định nghĩa vai trò ở cấp tenant.

### 2.3. Viewer và Consumer là hai thiết kế đọc khác nhau

`U_VIEW_A` trong bài cần đọc đối tượng và đầu ra hợp lệ ngay trong Datasphere nên dùng nhóm Viewer. `U_CONS_A` chỉ cần đọc qua client phân tích đã duyệt nên dùng nhóm Consumer. Cả hai cùng có phạm vi dòng A100, nhưng không cùng khả năng mở ứng dụng.

Không ghi “Consumer đăng nhập Datasphere bị từ chối, vậy quyền sai”. Với tài khoản chỉ có bộ quyền Consumer tương ứng, đây là kết quả phải phù hợp mục đích thiết kế. Phải kiểm đường tiêu thụ đã duyệt thay vì nâng thành Viewer hoặc Modeler chỉ để giao diện mở được.

Ngược lại, Viewer đọc được một output hợp lệ không chứng minh được đọc raw table hoặc node trung gian. Đối tượng công bố và đường đọc phải nằm trong ca kiểm tra. Hướng dẫn [Viewing Object Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/b338e4aa7e7e494eb68c383720ebfd3a.html) giúp tra đúng loại preview và điều kiện của công cụ; không lấy output của một modeler làm chuẩn quyền cho viewer.

### 2.4. Tên custom role không phải bằng chứng quyền tối thiểu

Role `FIN_READ_ONLY` có thể mang privilege ngoài ý định, hoặc người được gán role đó còn giữ role cũ rộng hơn. Không có cơ chế “đổi tên role thành read-only” để tự thu hẹp mọi quyền đang có.

Hồ sơ phải kê tất cả gán liên quan, nguồn gán trực tiếp hoặc qua quản lý danh tính và phạm vi hiệu lực. Không giả định role mới hẹp sẽ phủ định role cũ rộng. Nếu yêu cầu là chỉ đọc, hãy yêu cầu quản trị viên rà lại toàn bộ quyền hiệu lực trước khi chạy ca dữ liệu; đừng tiếp tục thử thêm đối tượng nhạy cảm để tự tìm giới hạn.

## 3. Mô hình không gian và hợp đồng của tình huống

Nhóm phân tích cần xây và đọc báo cáo chứng từ theo công ty. Bên quản trị đã duyệt một sandbox giả lập có ba space. Đây là **thiết kế của bài**, không phải kiến trúc mặc định bắt buộc của SAP.

| Space giả lập | Trách nhiệm | Ai thuộc vùng tin cậy? | Giới hạn được chốt |
|---|---|---|---|
| `FIN_SEC` | Giữ đầu vào, chính sách dòng và view được bảo vệ | Nhóm bảo mật dữ liệu được chỉ định, ngoài ba nhóm người dùng thực hành | Không gán modeler hoặc reader của FIN_WORK vào đây |
| `FIN_WORK` | Mô hình phân tích và đầu ra báo cáo được phép | Quản trị space, modeler và reader theo hồ sơ | Chỉ sử dụng nguồn được chia sẻ có kiểm soát; không có bản sao raw không bảo vệ trong case |
| `HR_WORK` | Một miền khác dùng làm ca ngoài phạm vi | Nhóm khác, không tham gia bài | Không ai trong các persona của bài được gán vào đây |

View giả lập `V_DOC_SEC` được bảo vệ ở vùng tin cậy và chia sẻ theo thiết kế đã duyệt sang `FIN_WORK`. Đầu ra báo cáo `V_DOC_REPORT` trong `FIN_WORK` bảo toàn điều kiện dữ liệu của nguồn và được công bố cho đúng đường tiêu thụ. Việc dùng tên này không khẳng định một view như vậy đã được tạo hay đã chạy trong tenant thật.

**Điểm an toàn quan trọng:** DAC không được xem là ranh giới đủ để giới hạn mọi người có khả năng sửa trong chính space bảo vệ. [Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/a032e51c730147c7a1fcac125b4cfe14.html?locale=en-US&state=PRODUCTION&version=cloud) nêu giới hạn của bảo vệ trong space nguồn. Vì vậy case tách vùng quản trị chính sách khỏi vùng làm mô hình, chỉ dùng đường nguồn đã bảo vệ và không mô tả cách tránh kiểm soát. Nếu thiếu bằng chứng về ranh giới này, hồ sơ chưa đạt dù output mẫu đúng.

### 3.1. Sáu persona, ba nhóm công việc

Tất cả ID sau chỉ là nhãn tổng hợp, không phải tài khoản hoặc địa chỉ đăng nhập thật. Mã role `SR_...` là tên hồ sơ thiết kế của bài, không phải role có sẵn của SAP.

| Persona | Nhóm công việc | Gán đề xuất theo hồ sơ | Phạm vi dòng đã duyệt khi đọc báo cáo |
|---|---|---|---|
| `U_SPACE_ADMIN` | Quản trị không gian | `SR_FIN_ADMIN` dựa trên nhu cầu Space Administrator, scope FIN_WORK; quyền bổ sung theo nhiệm vụ phải được rà riêng | A100 và B200 |
| `U_MODEL_AB` | Mô hình hóa | `SR_FIN_MODEL` dựa trên Modeler, scope FIN_WORK | A100 và B200 |
| `U_VIEW_A` | Đọc trong Datasphere | `SR_FIN_VIEW` dựa trên Viewer, scope FIN_WORK | Chỉ A100 |
| `U_CONS_A` | Chỉ tiêu thụ đầu ra | `SR_FIN_CONS` dựa trên Consumer, scope FIN_WORK | Chỉ A100 |
| `U_CONS_AB` | Chỉ tiêu thụ đầu ra | Cùng họ Consumer, gán FIN_WORK được xác nhận | A100 và B200 |
| `U_CONS_ZERO` | Chỉ tiêu thụ, không có công ty trong chính sách dòng của case | Consumer trong FIN_WORK | Không có dòng báo cáo nào |

Có thêm `U_NO_ROLE`, chưa có gán FIN_WORK, để minh họa **từ chối truy cập đối tượng**, khác với đọc đối tượng thành công nhưng không có dòng. Chính sách `U_CONS_ZERO` là ca kiểm độc lập được chủ dữ liệu duyệt; không dùng tài khoản không xác định hoặc giả mạo user để thử.

Nhóm “đọc” có hai nhánh Viewer/Consumer nhưng vẫn là một nhóm công việc nghiệp vụ. Một người đọc cần A100/B200 không trở thành modeler chỉ vì phạm vi công ty rộng hơn. Tương tự, một modeler được giao chỉnh cấu trúc trong FIN_WORK không mặc nhiên được truy cập FIN_SEC hoặc HR_WORK.

### 3.2. Hợp đồng giới hạn dòng độc lập với role

Chính sách dòng của case là danh sách công ty được chủ dữ liệu xác nhận cho từng ID, không phải bộ lọc người xem tự chọn. Khi lập kỳ vọng, chỉ xét những công ty trong danh sách đó rồi áp dụng cùng bộ lọc báo cáo.

Quyền thao tác “consume” không chứa ý nghĩa A100 hay B200. Hai Consumer có cùng họ vai trò nhưng tập dòng khác nhau. Đây là lý do hồ sơ phải có cả phần gán vai trò lẫn phần xác nhận chính sách dữ liệu.

Không nối trực tiếp một bảng nhiều gán role với fact rồi cộng tiền và gọi đó là kết quả phân quyền. Việc một người có nhiều gán hợp lệ không có nghĩa mỗi chứng từ được xuất nhiều lần. Nếu permissions entity có dữ liệu trùng hoặc mâu thuẫn, xử lý như ngoại lệ cấu hình theo quy trình được duyệt; không dùng `DISTINCT AMOUNT` để dọn tổng.

### 3.3. Ma trận thao tác dùng để nghiệm thu

Bảng dưới là **yêu cầu đã chốt cho case**, không phải bảng privilege mặc định đầy đủ của từng template. “Có” nghĩa là nhiệm vụ phải được hỗ trợ trong đúng phạm vi và đúng đường được duyệt; “Không” nghĩa là hồ sơ không cho phép kết quả đó. Nếu template hoặc tập role hiện tại không đáp ứng ma trận, quản trị viên phải xem lại thiết kế trước khi nghiệm thu.

| Hành động/đường thử | U_SPACE_ADMIN | U_MODEL_AB | U_VIEW_A | Consumer của case |
|---|---|---|---|---|
| Mở giao diện Datasphere phục vụ phần việc được giao | Có | Có | Có, chỉ đọc | Không khi chỉ có bộ quyền Consumer tương ứng |
| Quản lý gán thành viên trong FIN_WORK theo hồ sơ được duyệt | Có, sau kiểm privilege cần thiết | Không | Không | Không |
| Sửa bản mô hình học tập được giao trong FIN_WORK | Có nếu nằm trong nhiệm vụ đã duyệt | Có | Không | Không |
| Đọc output công bố trong FIN_WORK bằng đường hợp lệ | Có | Có | Có | Có, qua client được duyệt |
| Đọc một bảng nội bộ không công bố bằng quyền reader | Không dùng ca này để suy rộng | Không dùng ca này để suy rộng | Không | Không |
| Sửa mô hình/policy tại FIN_SEC | Không | Không | Không | Không |
| Truy cập HR_WORK | Không | Không | Không | Không |
| Sửa role toàn tenant hoặc tăng quota tenant | Không thuộc gán case | Không | Không | Không |

Dòng bảng nội bộ được viết thận trọng: người quản trị hoặc modeler có thể có khả năng đọc dữ liệu trong vùng mô hình họ sở hữu. Bài không tuyên bố hạn chế giống Viewer cho họ, cũng không dùng họ để chứng minh quyền Reader. Điều kiện an toàn ở đây là FIN_WORK không chứa đầu vào nhạy cảm ngoài hợp đồng và không phải vùng giữ chính sách gốc.

## 4. Quy trình lập và rà soát hồ sơ gán vai trò

Quy trình này là mô phỏng có điểm dừng, không phải lệnh thực hiện thay đổi ngay. Chỉ quản trị viên được ủy quyền mới thao tác trong sandbox thật theo yêu cầu đã phê duyệt. Người học có thể hoàn thành toàn bộ phân tích bằng bảng hồ sơ và fixture trong bài.

### 4.1. Ghi yêu cầu bằng nhiệm vụ có thể kiểm

Thay vì “cấp quyền tài chính”, viết:

> U_VIEW_A cần mở cấu trúc đầu ra V_DOC_REPORT trong FIN_WORK ở chế độ đọc và preview output được công bố; dữ liệu chỉ A100 theo chính sách đã duyệt. Không sửa mô hình, không quản lý thành viên, không truy cập FIN_SEC hoặc HR_WORK. Ca nghiệm thu dùng năm tài chính 2026, kỳ 011, POSTED, snapshot S1.

Yêu cầu cho U_MODEL_AB khác ở quyền sửa bản mô hình học tập trong FIN_WORK và phạm vi A100/B200. Không sao chép yêu cầu của Viewer rồi bổ sung “mọi quyền khác nếu cần”. Câu này phá vỡ khả năng kiểm chứng phạm vi đã duyệt.

Mỗi yêu cầu cần người phê duyệt nghiệp vụ, người phê duyệt bảo mật/phạm vi và người thực hiện. Có thể một đơn vị tổ chức vai trò khác, nhưng trách nhiệm không được bỏ trống. Không dùng kết quả một ca chạy để thay cho phê duyệt cấp quyền.

### 4.2. Lập bản đề xuất trước khi gán

| Trường của phiếu | Nội dung mẫu | Cần kiểm |
|---|---|---|
| REQUEST_ID | `ROLE-LAB-004` | ID học tập, không phải ticket thật |
| USER_ID | U_VIEW_A | Khớp ID chuẩn của chính sách và danh tính nguồn |
| Mục đích | Đọc output báo cáo tháng | Không bao gồm vận hành nạp hoặc chỉnh chính sách |
| Role/template cơ sở | Họ Viewer, SR_FIN_VIEW trong thiết kế | Xem privilege thực, không tin tên custom role |
| Scope | FIN_WORK | Không thêm FIN_SEC, HR_WORK hoặc mọi space |
| Đối tượng/đường | Output V_DOC_REPORT, Datasphere read-only | Không thay raw table làm đường đọc phụ |
| Chính sách dòng | A100 | Có người duyệt riêng, cùng ID nguồn |
| Bằng chứng kiểm | Ma trận thao tác + fixture theo khóa/currency | Không chỉ ảnh role xuất hiện |
| Hiệu lực/rà lại | Theo chu kỳ được đơn vị duyệt | Đây là chính sách tổ chức, không phải thời hạn SAP mặc định |

Nếu không biết một custom role còn kế thừa quyền nào, trạng thái là **chưa xác minh quyền hiệu lực**. Đừng đoán từ một thao tác thành công. Nếu quyền quá rộng so với yêu cầu, giữ hồ sơ chưa đạt và chuyển quản trị viên; không thực hiện ca đọc dữ liệu thật ngoài phạm vi để “chắc chắn”.

### 4.3. Rà template, scoped role và gán theo space

Tài liệu [Create a Scoped Role to Assign Privileges to Users in Spaces](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/b5c4e0b6c462414783ebbfc053815521.html?locale=en-US) mô tả scoped role kế thừa privilege từ role chuẩn hoặc custom role. Trong hồ sơ, người quản trị cần xác nhận ba phần, không chỉ việc scoped role tồn tại:

1. **Cơ sở quyền:** template hoặc custom role nào, privilege nào cần cho nhiệm vụ và có phần toàn cục bổ sung hay không.
2. **Phạm vi:** những space nào thuộc role và gán nào thực sự áp cho user đang xét.
3. **Thành viên:** ID nào được gán, theo cách trực tiếp hay quản lý danh tính; quyền cũ nào còn hiệu lực.

Có thể tái dùng một scoped role được quản trị tốt khi các gán đúng chính sách. Không tạo thêm một role cho mọi chứng từ hoặc mọi số tiền. Tuy nhiên cũng không gom các phạm vi không cùng chủ sở hữu vào một role dùng chung chỉ để giảm số dòng cấu hình.

Đối với người quản trị space, phải xác nhận khả năng quản lý gán user trong đúng space chứ không chỉ kiểm mục Users có hiện. Nếu quyền cần thiết chưa đủ, ghi đúng tác vụ thiếu và tài liệu tương ứng; không cấp quản trị tenant cho tất cả người quản trị space để bỏ qua bước này.

### 4.4. Kiểm đường gán từ quản lý danh tính

Một gán có thể được duy trì qua quản lý danh tính, không chỉ chỉnh trực tiếp trong giao diện. Hồ sơ thu hồi phải biết nguồn gán; nếu không, một role có thể được tái gán theo quy tắc đăng nhập đang áp dụng.

Đây là yêu cầu kiểm kê và phối hợp với quản trị danh tính, không phải hướng dẫn sửa SAML, token hoặc assertion. Không yêu cầu người dùng gửi mật khẩu, cookie, token hoặc nội dung assertion vào ticket. Chỉ giữ ID tham chiếu và kết quả xác nhận từ người phụ trách.

Khi dùng mapping tự động, kiểm ranh giới space mà mapping đó dẫn tới theo tài liệu phiên bản. Trường hợp một role chứa nhiều space phải được rà cả tập phạm vi, không chỉ space đang dùng để minh họa. Việc này có thể làm thay đổi quyết định tái dùng hay tách role.

### 4.5. Đọc lại quyền hiệu lực trước ca dữ liệu

Người quản trị có thể dùng [Authorization Overview](https://help.sap.com/docs/PRODUCTS/d4185d7d9a634d06a5459c214792c67e/c6538ea2db884e599072e62bdb03e68c.html?locale=en-US&version=cloud) để xem quan hệ user–role–space theo quyền của mình. Bằng chứng thích hợp là phần có liên quan đến case, đủ chỉ ra những gán đang xét và thời điểm kiểm; không đính kèm toàn bộ danh sách user tenant.

Ba câu cần trả lời trước khi chạy:

- User có đúng scope FIN_WORK mà không kèm gán ngoài ý định trong hồ sơ này không?
- Tập privilege hiệu lực đáp ứng nhiệm vụ và các ca từ chối đã chốt không?
- Có bằng chứng độc lập về chính sách dòng và đúng ID sẽ thực thi ở nguồn không?

Nếu một trong ba chưa biết, giữ cổng đó ở trạng thái chưa xác minh. Có thể tính kỳ vọng fixture trước, nhưng không gọi đó là nghiệm thu cấu hình.

## 5. Fixture chứng từ và kết quả chuẩn theo người dùng

### 5.1. Hợp đồng nguồn

Fixture có một dòng cho một item chứng từ tổng hợp. Khóa đầy đủ là `SOURCE/CLIENT/COMPANY/FISCAL_YEAR/DOCUMENT/ITEM`. Trong toàn bảng, `SOURCE=SYN`, `CLIENT=100`, `FISCAL_YEAR=2026`; khi viết khóa rút gọn vẫn phải giữ COMPANY để không làm mất phạm vi.

`AMOUNT_TXN` là số tiền giao dịch có dấu, đi cùng `CURRENCY`. Không quy đổi tiền và không cộng EUR với USD. Các mã này không phải tên trường hoặc cam kết khóa của một bảng SAP thực tế. Snapshot là nhãn phiên bản fixture, không phải cơ chế snapshot của một sản phẩm SAP đang chạy.

**Lượt chính:** năm 2026, kỳ `011`, trạng thái `POSTED`, snapshot `S1`, rồi áp phạm vi công ty đã duyệt cho đúng user. Không có filter công ty do người dùng tự chọn trong lượt chính. Tất cả số tiền fixture đều đã biết; nếu tạo ca NULL, đó là biến thể độc lập.

| LINE_ID | COMPANY | DOCUMENT | ITEM | PERIOD | STATE | SNAPSHOT | CURRENCY | AMOUNT_TXN |
|---|---|---|---|---|---|---|---|---:|
| L01 | A100 | D100 | 10 | 011 | POSTED | S1 | EUR | 1000 |
| L02 | A100 | D100 | 20 | 011 | POSTED | S1 | EUR | 200 |
| L03 | A100 | D101 | 10 | 011 | POSTED | S1 | EUR | -100 |
| L04 | A100 | D102 | 10 | 011 | POSTED | S1 | EUR | 0 |
| L05 | A100 | D103 | 10 | 011 | POSTED | S1 | USD | 50 |
| L06 | B200 | D200 | 10 | 011 | POSTED | S1 | EUR | 700 |
| L07 | B200 | D201 | 10 | 011 | POSTED | S1 | EUR | -50 |
| L08 | B200 | D202 | 10 | 011 | POSTED | S1 | USD | 25 |
| L09 | C300 | D300 | 10 | 011 | POSTED | S1 | EUR | 300 |
| L10 | A100 | D104 | 10 | 011 | DRAFT | S1 | EUR | 900 |
| L11 | A100 | D105 | 10 | 012 | POSTED | S1 | EUR | 300 |
| L12 | A100 | D106 | 10 | 011 | POSTED | S0 | EUR | 80 |

L09 cố ý thỏa bộ lọc nghiệp vụ chính nhưng ngoài chính sách dòng của mọi persona có dữ liệu trong bài. Vì vậy nó là ca ranh giới quan trọng để kiểm công ty ngoài phạm vi. L10–L12 kiểm điều kiện trạng thái, kỳ và phiên bản; chúng không tự chứng minh DAC có giới hạn tương ứng theo STATE/PERIOD/SNAPSHOT.

**Không trộn hai nguyên nhân loại dòng:** L09 bị loại bởi phạm vi công ty của case; L10–L12 bị loại bởi hợp đồng báo cáo. Có thể cùng thấy chúng không xuất hiện, nhưng phải có ca độc lập và bằng chứng cấu hình để biết điều kiện nào chịu trách nhiệm.

### 5.2. Tập khóa và bộ đếm

| Phạm vi người đọc | LINE_ID phải có | Số dòng | Số chứng từ phân biệt |
|---|---|---:|---:|
| Chỉ A100 | L01, L02, L03, L04, L05 | 5 | 4 |
| A100 và B200 | L01–L08 | 8 | 7 |
| Consumer hợp lệ nhưng không có công ty trong chính sách | Không có | 0 | 0 |

D100 có hai item nhưng chỉ là một chứng từ. L04 có tiền 0 nhưng vẫn là một dòng và một chứng từ D102 phải giữ. Đừng lọc `AMOUNT_TXN <> 0` chỉ để kết quả nhìn gọn; việc đó đổi hợp đồng báo cáo và che mất một ca kiểm độ phủ.

`U_SPACE_ADMIN` và `U_MODEL_AB` khi đọc đúng đường báo cáo có tập kỳ vọng giống U_CONS_AB vì chính sách dữ liệu của case đã duyệt AB cho cả ba. Điều này không có nghĩa ba người có cùng quyền sửa. Ngược lại, U_VIEW_A và U_CONS_A cùng thấy năm dòng không có nghĩa cả hai đăng nhập được Datasphere.

### 5.3. Tiền phải được đối chiếu theo đơn vị

| Phạm vi | CURRENCY | Dòng | Chứng từ | Tổng dương | Tổng âm | Net | Tổng trị tuyệt đối |
|---|---|---:|---:|---:|---:|---:|---:|
| A100 | EUR | 4 | 3 | 1200 | -100 | 1100 | 1300 |
| A100 | USD | 1 | 1 | 50 | 0 | 50 | 50 |
| B200 | EUR | 2 | 2 | 700 | -50 | 650 | 750 |
| B200 | USD | 1 | 1 | 25 | 0 | 25 | 25 |
| A100/B200 | EUR | 6 | 5 | 1900 | -150 | 1750 | 2050 |
| A100/B200 | USD | 2 | 2 | 75 | 0 | 75 | 75 |

Phần chênh U_CONS_AB so với U_CONS_A là đúng ba khóa L06/L07/L08, tương ứng 650 EUR và 25 USD. Không viết “chênh 675” vì hai loại tiền không cùng đơn vị. Cũng không kết luận nguyên nhân do quyền chỉ từ hai tổng chênh; phải so vùng giao nhau A100 và phần chỉ AB được phép thấy.

Trong phạm vi lượt chính trước chính sách công ty, có L01–L09, tổng EUR là 2050 và USD là 75. Đó là bộ số tham chiếu để giải thích fixture, **không phải số người A100 được phép đọc**. Không chạy user A100 để thu bộ số rộng này trên dữ liệu thật.

### 5.4. Không có dòng, không có quyền và không có tiền là ba trạng thái

- **Đọc được đối tượng nhưng tập hợp lệ rỗng:** U_CONS_ZERO theo thiết kế; không có dòng chi tiết. Tổng theo GROUP BY currency không tự có hàng 0 EUR.
- **Không được truy cập đối tượng:** U_NO_ROLE; chưa có cơ sở nói dòng bằng 0 hay tổng bằng 0. Đây là kết quả từ chối trước phép đối chiếu số.
- **Có dòng nhưng tiền thiếu:** biến thể một AMOUNT_TXN là NULL; phải giữ số dòng và báo thiếu số tiền, không đổi thành tập rỗng hoặc số 0.

Trong biên bản, có thể đặt nhãn học tập `DENIED`, `ALLOWED_EMPTY`, `ALLOWED_WITH_ROWS`, `INCOMPLETE_DATA`. Đây là nhãn quản lý ca kiểm, **không phải mã lỗi hoặc response SAP chuẩn**. Khi có runtime, giữ nguyên thông báo thực và ánh xạ sang nhãn biên bản có giải thích.

## 6. Oracle tham chiếu chỉ dùng hằng số

Đoạn JavaScript sau tính kỳ vọng và kiểm các sai lệch từ fixture. Nó không đọc file, không gọi mạng, không lấy danh tính thật và không gán bất kỳ role nào. Bảng `companiesByUser` là chính sách giả lập do đầu bài cung cấp; hàm `expectedRows` không phải triển khai DAC hoặc thay thế quyền của SAP.

Tất cả biến thể bắt đầu từ bộ gốc riêng, không cộng dồn. Số tiền đều là số nguyên nhỏ, nên phép tính tham chiếu này không mô phỏng precision hoặc scale của HANA. Khi áp dụng cho dữ liệu tiền thật, phải dùng hợp đồng kiểu số phù hợp và có kiểm riêng về scale/làm tròn.

```javascript
// Fixture tổng hợp, tự chứa; chạy cục bộ với JavaScript, không kết nối SAP.
const raw = [
  ["L01","A100","D100","10","011","POSTED","S1","EUR",1000],
  ["L02","A100","D100","20","011","POSTED","S1","EUR",200],
  ["L03","A100","D101","10","011","POSTED","S1","EUR",-100],
  ["L04","A100","D102","10","011","POSTED","S1","EUR",0],
  ["L05","A100","D103","10","011","POSTED","S1","USD",50],
  ["L06","B200","D200","10","011","POSTED","S1","EUR",700],
  ["L07","B200","D201","10","011","POSTED","S1","EUR",-50],
  ["L08","B200","D202","10","011","POSTED","S1","USD",25],
  ["L09","C300","D300","10","011","POSTED","S1","EUR",300],
  ["L10","A100","D104","10","011","DRAFT","S1","EUR",900],
  ["L11","A100","D105","10","012","POSTED","S1","EUR",300],
  ["L12","A100","D106","10","011","POSTED","S0","EUR",80]
].map(([id,company,doc,item,period,state,snapshot,currency,amount]) =>
  ({id,source:"SYN",client:"100",year:"2026",company,doc,item,
    period,state,snapshot,currency,amount}));
const companiesByUser = {
  U_SPACE_ADMIN:["A100","B200"], U_MODEL_AB:["A100","B200"],
  U_VIEW_A:["A100"], U_CONS_A:["A100"],
  U_CONS_AB:["A100","B200"], U_CONS_ZERO:[]
};
const lineKey = r => JSON.stringify([
  r.source,r.client,r.company,r.year,r.doc,r.item
]);
const docKey = r => JSON.stringify([
  r.source,r.client,r.company,r.year,r.doc
]);
const inReport = r => r.year === "2026" && r.period === "011" &&
  r.state === "POSTED" && r.snapshot === "S1";
function expectedRows(user) {
  if (!Object.hasOwn(companiesByUser,user)) {
    return {status:"DENIED",rows:null};
  }
  const rows = raw.filter(r => inReport(r) &&
    companiesByUser[user].includes(r.company));
  return {status:rows.length ? "ALLOWED_WITH_ROWS":"ALLOWED_EMPTY",rows};
}
function control(rows) {
  const money = {};
  for (const r of rows) {
    const g = money[r.currency] ??= {
      rows:0,known:0,missing:0,positive:0,negative:0,net:0,abs:0
    };
    g.rows++;
    if (r.amount === null) { g.missing++; continue; }
    g.known++;
    g.positive += Math.max(r.amount,0);
    g.negative += Math.min(r.amount,0);
    g.net += r.amount;
    g.abs += Math.abs(r.amount);
  }
  for (const g of Object.values(money)) {
    g.knownNet = g.known ? g.net : null;
    g.approvedNet = g.missing ? null : g.knownNet;
    delete g.net;
  }
  return {rows:rows.length,keys:new Set(rows.map(lineKey)).size,
    docs:new Set(rows.map(docKey)).size,money};
}
function compare(expected,observed) {
  const index = rows => {
    const m = new Map();
    for (const r of rows) {
      const k=lineKey(r);
      if (!m.has(k)) m.set(k,[]);
      m.get(k).push(r);
    }
    return m;
  };
  const e=index(expected), o=index(observed);
  const missing=[...e.keys()].filter(k=>!o.has(k));
  const extra=[...o.keys()].filter(k=>!e.has(k));
  const duplicate=[...o.entries()].filter(([,v])=>v.length!==1).map(([k])=>k);
  const invalidExpected=[...e.values()].some(v=>v.length!==1);
  const changed=[];
  let signedDelta=0, absDelta=0;
  for (const [k,erows] of e) {
    const orows=o.get(k);
    if (erows.length!==1 || !orows || orows.length!==1) continue;
    const a=erows[0], b=orows[0];
    const sameContext=["period","state","snapshot","currency"]
      .every(p=>a[p]===b[p]);
    if (!sameContext || a.amount===null || b.amount===null || a.amount!==b.amount) {
      changed.push(k);
    }
    // Không cộng delta chéo currency hoặc delta của dòng thiếu tiền.
    if (sameContext && a.currency==="EUR" && a.amount!==null && b.amount!==null) {
      const d=b.amount-a.amount;
      signedDelta+=d; absDelta+=Math.abs(d);
    }
  }
  return {pass:!invalidExpected && !missing.length && !extra.length &&
    !duplicate.length && !changed.length,
    missing,extra,duplicate,changed,signedDeltaEUR:signedDelta,absDeltaEUR:absDelta};
}
function check(value,label) { if (!value) throw Error(label); }
const a=expectedRows("U_CONS_A").rows;
const ab=expectedRows("U_CONS_AB").rows;
const ca=control(a), cab=control(ab);
check(raw.length===12 && new Set(raw.map(lineKey)).size===12,"raw keys");
check(ca.rows===5 && ca.docs===4 && ca.money.EUR.approvedNet===1100 &&
  ca.money.USD.approvedNet===50,"A100 baseline");
check(cab.rows===8 && cab.docs===7 && cab.money.EUR.approvedNet===1750 &&
  cab.money.USD.approvedNet===75,"AB baseline");
check(expectedRows("U_CONS_ZERO").status==="ALLOWED_EMPTY","empty not denied");
check(expectedRows("U_NO_ROLE").status==="DENIED","unknown persona denied");
check(compare(a,a.map(r=>({...r}))).pass,"same rows");
const lostZero=a.filter(r=>r.id!=="L04");
check(control(lostZero).money.EUR.approvedNet===1100 &&
  compare(a,lostZero).missing.length===1,"missing zero");
const offset=a.map(r=>({...r,amount:r.amount+(r.id==="L01"?50:r.id==="L02"?-50:0)}));
const co=compare(a,offset);
check(co.signedDeltaEUR===0 && co.absDeltaEUR===100 &&
  co.changed.length===2 && !co.pass,"compensating amounts");
const leaked=[...a.filter(r=>r.id!=="L01"),
  raw.find(r=>r.id==="L06"),raw.find(r=>r.id==="L09")];
check(control(leaked).money.EUR.approvedNet===1100 &&
  compare(a,leaked).extra.length===2 && !compare(a,leaked).pass,"foreign rows");
const duplicateZero=[...a,a.find(r=>r.id==="L04")];
check(control(duplicateZero).rows===6 &&
  compare(a,duplicateZero).duplicate.length===1,"duplicate zero");
const missingAmount=a.map(r=>({...r,amount:r.id==="L02"?null:r.amount}));
check(control(missingAmount).money.EUR.knownNet===900 &&
  control(missingAmount).money.EUR.approvedNet===null &&
  !compare(a,missingAmount).pass,"missing money");
for (const [id,net] of [["L10",2000],["L11",1400],["L12",1180]]) {
  const wrong=[...a,raw.find(r=>r.id===id)];
  check(control(wrong).money.EUR.approvedNet===net &&
    !compare(a,wrong).pass,"wrong context "+id);
}
console.log(JSON.stringify({A100:ca,AB:cab,fixtureChecks:"PASS"},null,2));
```

`compare` chỉ tính delta EUR cho những cặp đủ điều kiện, không biến một khóa thiếu/thừa thành cặp amount có thể so. Muốn nghiệm thu đầy đủ phải nhận đồng thời kết quả so khóa, trùng, thuộc tính và bộ số theo currency. Một `signedDeltaEUR=0` không được dùng một mình để ghi PASS.

Oracle có thể chứng minh số kỳ vọng của fixture và phát hiện các biến thể đã định nghĩa. Nó **không chứng minh một role đã được gán, một DAC đã triển khai hoặc một yêu cầu SAP thật đã bị chặn**. Khi có sandbox được phép, phần observed phải được lấy qua đúng đường đọc và danh tính đã duyệt, rồi so với kỳ vọng độc lập này.

## 7. Chạy ca nghiệm thu theo ba cửa độc lập

```mermaid
flowchart TD
    A["Chốt nhiệm vụ, user và chính sách dòng"] --> B["Rà toàn bộ role cùng gán space"]
    B --> C["Xác nhận danh tính và đường tiêu thụ"]
    C --> D["Kiểm thao tác cho phép và phải từ chối"]
    D --> E{"Cửa khả năng và phạm vi đạt?"}
    E -->|"Chưa"| F["Giữ ngoại lệ, chuyển quản trị viên"]
    E -->|"Có"| G["So khóa, số tiền và bộ đếm theo user"]
    G --> H{"Cửa dữ liệu đạt?"}
    H -->|"Chưa"| F
    H -->|"Có"| I["Lưu bằng chứng đúng phiên bản và giới hạn"]
    F --> J["Thử lại sau thay đổi được duyệt"]
    J --> B
```

### 7.1. Cửa A: cấu hình và danh tính

Cửa này trả lời việc user–role–space có đúng hồ sơ và danh tính nguồn có đúng người đang kiểm không. Không lấy tên người mở SAC hoặc tên hiển thị trên ảnh màn hình thay cho ID thực thi đã xác nhận.

Một báo cáo của U_VIEW_A dùng kết nối kỹ thuật được cấu hình khác có thể không phản ánh vai trò của U_VIEW_A ở nguồn. Khi không biết cách truyền danh tính, trạng thái phải là chưa xác minh đường đọc. Không sửa chính sách dòng để khớp kết quả của tài khoản kỹ thuật.

Bằng chứng đủ dùng gồm RUN_ID, ID đã xác nhận, role/scope liên quan, phiên bản đối tượng và phương thức xác nhận danh tính. Không cần toàn bộ log tenant, chuỗi kết nối có secret hoặc nội dung phiên đăng nhập.

### 7.2. Cửa B: khả năng thao tác và ca từ chối

Ca cho phép là cần thiết nhưng không đủ. Một Viewer mở báo cáo được chưa chứng minh không thể sửa mô hình. Tuy nhiên ca từ chối cũng phải nằm trong kế hoạch được phê duyệt; không thử tùy ý các chức năng quản trị hoặc các đối tượng khác để dò quyền.

Trong bài, các hành động thay đổi chỉ đánh giá qua hồ sơ hoặc bản mô phỏng. Nếu tổ chức thực sự chạy nghiệm thu tác vụ ghi trên sandbox, cần bản nháp tổng hợp, quyền thử đã được duyệt, cách hoàn nguyên và người phụ trách. Bài không thực thi hoặc cung cấp lệnh sửa quyền thật.

| Mã | Persona và việc cần kiểm | Kỳ vọng của case | Bằng chứng cần ghi |
|---|---|---|---|
| RB-01 | U_MODEL_AB làm nhiệm vụ mô hình được giao trong FIN_WORK | Được phép theo hồ sơ | Role/scope/privilege đã xác nhận và tác vụ sandbox được duyệt |
| RB-02 | U_VIEW_A chỉnh bản mô hình | Không được phép | Thông báo hoặc đánh giá quyền phù hợp; không có thay đổi |
| RB-03 | U_CONS_A mở giao diện Datasphere chỉ với bộ Consumer | Không phải đường được role này cung cấp | Phân biệt kết quả này với consume qua client |
| RB-04 | U_VIEW_A đọc output công bố trong Datasphere | Được phép trong FIN_WORK | Đúng đối tượng, đúng điểm output và danh tính |
| RB-05 | U_SPACE_ADMIN quản lý thành viên FIN_WORK | Chỉ trong nhiệm vụ, scope và privilege đã duyệt | Hồ sơ ủy quyền, quyền gán theo scope, không mở rộng tenant |
| RB-06 | U_MODEL_AB quản trị role tenant hoặc truy cập HR_WORK | Không được phép bởi gán case | Không thực hiện thay đổi, không dữ liệu ngoài phạm vi |
| RB-07 | Viewer/Consumer đọc raw table chưa công bố | Không được quyền reader của case cho phép | Không thay đường đọc để làm bài kiểm số thuận tiện |

Nếu RB-03 từ chối đúng còn client được duyệt đọc đúng dữ liệu thì thiết kế Consumer có thể phù hợp. Nếu client cũng lỗi, chưa biết nguyên nhân từ role, object, xác thực hay kết nối; không kết luận “cần Viewer” chỉ từ thông báo chung.

### 7.3. Cửa C: đúng tập chứng từ theo chính sách

Mỗi lượt kiểm bắt đầu từ cùng S1 và bộ lọc chính, trong phiên/danh tính đã được xác nhận riêng. Không thay user bằng slicer công ty. Không lấy một màn hình tổng để đại diện cho toàn bộ tập dữ liệu khi hợp đồng yêu cầu kiểm theo khóa.

| Mã | Lượt dữ liệu | Kỳ vọng độc lập | Lỗi cần phát hiện |
|---|---|---|---|
| RD-01 | U_CONS_A hoặc U_VIEW_A, lượt chính | L01–L05; 5 dòng, 4 chứng từ; 1100 EUR và 50 USD | Thiếu/thừa khóa hoặc sai tiền từng khóa |
| RD-02 | U_CONS_AB, lượt chính | L01–L08; 8 dòng, 7 chứng từ; 1750 EUR và 75 USD | Không thấy B200 hoặc có C300 |
| RD-03 | So A100 của hai lượt | Cùng năm khóa và cùng giá trị thuộc tính | Chênh ở vùng cả hai cùng được phép đọc |
| RD-04 | Phần riêng AB | L06/L07/L08; 650 EUR và 25 USD | Không giải thích được chênh lệch bằng đúng tập dòng |
| RD-05 | U_CONS_ZERO, object truy cập hợp lệ | Tập rỗng; không có nhóm currency | Nhầm với lỗi truy cập hoặc tổng 0 của một nhóm có dòng |
| RD-06 | U_NO_ROLE, đối tượng FIN_WORK | Từ chối truy cập theo hồ sơ | Trả dữ liệu hoặc ghi “đạt vì tổng 0” |
| RD-07 | Biến thể độc lập mất L04 | Phải phát hiện thiếu một khóa dù EUR vẫn 1100 | Chỉ nhìn tổng hoặc bỏ qua chứng từ 0 |
| RD-08 | L01 +50, L02 -50; còn lại giữ nguyên | Net delta EUR 0 nhưng abs delta 100, hai khóa khác | Sai lệch bù nhau che lỗi |
| RD-09 | Bỏ L01, thêm L06 và L09 | Net EUR vẫn 1100 nhưng có hai khóa ngoài chính sách A100 | Truy cập quá phạm vi không hiện trên net |
| RD-10 | L04 xuất hiện hai lần | 6 dòng, chỉ 5 khóa; tiền không đổi | Trùng dòng 0 hoặc fan-out |
| RD-11 | L02.amount chưa biết | EUR phần biết 900, tổng duyệt chưa xác định | COALESCE thành 0 rồi gọi đầy đủ |
| RD-12 | Lần lượt thêm L10, L11 hoặc L12 ở ba ca riêng | EUR lần lượt 2000, 1400, 1180; đều sai hợp đồng | DRAFT, kỳ khác hoặc snapshot khác bị trộn |

Các biến thể RD-07–RD-12 là đầu ra sai dựng sẵn để tập đối chiếu, không phải yêu cầu làm thay đổi chính sách hoặc lách bảo vệ để thu được chúng. Trên dữ liệu thật, nếu thấy dòng ngoài phạm vi thì dừng đọc thêm và chuyển người phụ trách với bằng chứng tối thiểu.

### 7.4. Khi không được phép nhìn chi tiết

Một người nghiệm thu có thể chỉ được xem bảng tổng hợp. Khi đó không yêu cầu họ tự lấy thêm chi tiết hoặc dùng tài khoản rộng hơn để hoàn thành RD-01. Có hai lựa chọn hợp lệ theo người phê duyệt:

1. Người kiểm được ủy quyền ở mức chi tiết cung cấp xác nhận kiểm khóa với bằng chứng tối thiểu phù hợp.
2. Thu hẹp kết luận thành “đối chiếu ở mức tổng hợp theo những chiều đã nêu”; chưa xác nhận bảo toàn mọi khóa.

Không ghi “đã kiểm đủ phân quyền” khi chỉ có bảng tổng. Độ sâu bằng chứng phải khớp mức kết luận, và chính việc chia sẻ bằng chứng cũng phải nằm trong phạm vi được duyệt.

## 8. Sản phẩm mẫu: hồ sơ ROLE-LAB-004 đã điền

Hồ sơ bàn giao không chỉ là ảnh role. Nó nối yêu cầu công việc, cấu hình được người có quyền xác nhận, kỳ vọng dữ liệu và phần runtime còn thiếu. Ví dụ sau dùng hoàn toàn dữ kiện của bài.

```text
CASE_ID: ROLE-LAB-004
Mục tiêu: tách quản trị FIN_WORK, mô hình hóa FIN_WORK và đọc đầu ra.
Nguồn minh họa: SYN / client 100 / FY2026 / period011 / POSTED / S1.
Đối tượng: V_DOC_REPORT trong FIN_WORK, nguồn bảo vệ theo thiết kế FIN_SEC.
Vai trò/scope: dùng bảng persona mục 3.1; không có FIN_SEC hoặc HR_WORK.
Chính sách dòng: A100 cho VIEW_A/CONS_A; AB cho MODEL_AB/CONS_AB/SPACE_ADMIN.
Kỳ vọng CONS_A: L01-L05, 5 dòng/4 chứng từ, EUR1100 và USD50.
Kỳ vọng CONS_AB: L01-L08, 8 dòng/7 chứng từ, EUR1750 và USD75.
Vùng chung: A100 giống nhau ở khóa và giá trị.
Phần riêng AB: L06/L07/L08, EUR650 và USD25.
Ca từ chối: edit bởi viewer; scope khác; role tenant; raw bởi reader.
Đã kiểm trên hằng số: kỳ vọng fixture và các biến thể đối chiếu.
Chưa kiểm: cấu hình role/DAC, effective identity và runtime SAP thật.
Kết luận hiện tại: hồ sơ/fixture dùng học tập; chưa nghiệm thu tenant.
```

**Bảng đầu ra kỳ vọng của hồ sơ:** Áp dụng cùng output, S1/FY2026/kỳ 011/POSTED và các chính sách đã chốt. Đây là kết quả tính từ fixture, không phải observed của một tenant; không điền trạng thái runtime từ bảng này.

| Persona/đường đã chốt | Trạng thái kỳ vọng | Khóa và số chứng từ | Tiền giữ theo đơn vị |
|---|---|---|---|
| U_VIEW_A trong Datasphere; U_CONS_A qua client được duyệt | ALLOWED_WITH_ROWS | L01–L05, mỗi khóa một lần; 5 dòng/4 chứng từ | 1100 EUR; 50 USD |
| U_SPACE_ADMIN, U_MODEL_AB và U_CONS_AB khi đọc đúng đường báo cáo | ALLOWED_WITH_ROWS | L01–L08, mỗi khóa một lần; 8 dòng/7 chứng từ | 1750 EUR; 75 USD |
| U_CONS_ZERO trên output truy cập hợp lệ | ALLOWED_EMPTY | Không có khóa; 0 dòng/0 chứng từ | Không có nhóm tiền tệ, không tự tạo 0 EUR |
| U_NO_ROLE trên đối tượng FIN_WORK | DENIED | Không có tập kết quả để đếm | Không có số tiền để đối chiếu |

Bộ bàn giao gồm phiếu ROLE-LAB-004, ma trận RB/RD, oracle và bảng kỳ vọng này; khi thử sandbox được phép mới thêm observed cùng RUN_ID và bằng chứng danh tính/quyền liên quan. Chỉ chấp nhận toàn bộ hồ sơ khi cả cửa cấu hình, khả năng và dữ liệu đều có bằng chứng phù hợp. Một dòng kết quả đúng không bù được ca Viewer vẫn sửa được mô hình.

### 8.1. Bốn quyết định thiết kế cần bảo vệ

| Quyết định | Vì sao chọn | Bằng chứng gắn với case |
|---|---|---|
| Tách ba nhóm công việc, không cấp Modeler cho mọi reader | Cần xem số không kéo theo cần chỉnh mô hình hoặc thành viên | RB-01/RB-02 và khác biệt Viewer–Consumer |
| Gắn gán role với space, giữ vùng policy riêng | Khả năng sửa trong vùng bảo vệ là ranh giới tin cậy khác khả năng đọc | Không có FIN_SEC/HR_WORK trong các gán case; đường nguồn phải có bằng chứng |
| Chính sách dòng độc lập với họ role | Hai Consumer có thể có cùng khả năng nhưng khác công ty | CONS_A năm khóa, CONS_AB tám khóa; chênh đúng B200 |
| So khóa và tiền theo đơn vị trước khi nhận tổng | Net đúng có thể che mất dòng 0 hoặc thừa công ty | RD-07/RD-08/RD-09/RD-10 đều thất bại dù một tổng vẫn khớp |

Nếu một yêu cầu bổ sung làm thay đổi một trong bốn quyết định, phải cập nhật hồ sơ và ca hồi quy. Ví dụ thêm modeler vào FIN_SEC không phải một chỉnh sửa thành viên nhỏ; nó thay đổi ranh giới tin cậy cần phê duyệt và kiểm lại riêng.

### 8.2. Điều kiện chấp nhận có thể kiểm chứng

- **Given** role/scope và danh tính đã được xác nhận, **When** U_VIEW_A và U_CONS_A đọc đúng output qua hai đường được duyệt, **Then** cả hai giữ L01–L05 cùng 1100 EUR/50 USD; khả năng mở ứng dụng khác nhau vẫn đúng thiết kế.
- **Given** U_CONS_AB có chính sách A100/B200, **When** đối chiếu với U_CONS_A, **Then** vùng A100 khớp từng khóa, phần riêng chỉ L06/L07/L08; không có L09/C300.
- **Given** output của A100 bị bỏ L04 hoặc đổi bù L01/L02, **When** kiểm khóa và delta, **Then** từ chối nghiệm thu dù net EUR đúng; không nới dung sai hoặc loại dòng 0.
- **Given** U_CONS_ZERO truy cập object hợp lệ hoặc U_NO_ROLE không có quyền object, **When** ghi kết quả, **Then** phân biệt tập rỗng với từ chối, không quy cả hai thành “tổng bằng 0”.

Các điều kiện này là sản phẩm thiết kế học tập. Chỉ khi có observed thật phù hợp, người được ủy quyền mới có thể ghi kết quả runtime tương ứng. “Oracle PASS” không điền thay cho “Role/DAC runtime PASS”.

### 8.3. Ngoại lệ và kết luận phải đặt cạnh nhau

**Thiếu danh tính nguồn:** số đúng U_CONS_A nhưng chưa biết nguồn dùng ID nào. Kết luận: phép tính dữ liệu mẫu phù hợp; cổng danh tính chưa đạt, chưa nghiệm thu phân quyền.

**Quyền thao tác quá rộng:** Viewer đọc đúng năm dòng nhưng có khả năng chỉnh mô hình trái hồ sơ. Kết luận: cửa dữ liệu có thể phù hợp, cửa khả năng thất bại. Không lấy tổng đúng để chấp nhận quyền rộng.

**Đủ role nhưng không có B200:** U_CONS_AB chỉ có năm khóa A100. Kết luận: thiếu ba khóa theo kỳ vọng AB; chưa đủ bằng chứng xác định lỗi DAC, mapping danh tính, đối tượng hay snapshot. Giữ đúng phần còn thiếu và chuyển đầu mối, không dùng tài khoản quản trị để bù số vào báo cáo.

**Thừa công ty:** output U_CONS_A có L06 hoặc L09. Kết luận: thất bại phạm vi; dừng đọc thêm, không gửi nguyên tập kết quả rộng cho mọi bên. Chỉ giữ thông tin cần thiết theo chính sách sự cố và xác nhận lại sau khắc phục được duyệt.

## 9. Thay đổi vai trò, chuyển công việc và thu hồi

Một hồ sơ gán quyền chưa hoàn chỉnh nếu chỉ mô tả ngày bắt đầu. Người đổi công việc có thể không cần role mô hình cũ nữa. Việc thêm Viewer mới không tự loại bỏ Modeler cũ; cần quản trị viên rà tập quyền hiệu lực và nguồn gán.

Quy trình mô phỏng cho U_MODEL_AB chuyển sang chỉ tiêu thụ A100:

1. Chủ dữ liệu duyệt công việc mới và chính sách A100; ghi rõ đây là thu hẹp cả khả năng lẫn phạm vi dòng.
2. Người quản trị rà các gán trực tiếp và qua hệ thống danh tính liên quan, lập thay đổi có tham chiếu phê duyệt.
3. Sau thay đổi được thực hiện trong phạm vi được phép, kiểm lại quyền hiệu lực bằng phiên/đường đọc phù hợp hướng dẫn của hệ thống; không khẳng định thời gian lan truyền mặc định.
4. Ca sửa mô hình phải không còn được bộ quyền mới cho phép; ca consume phải trả đúng năm khóa A100 với tiền theo bảng chuẩn.
5. Kiểm riêng hiện vật hoặc dữ liệu đã xuất trước đây theo chính sách lưu giữ; đừng tuyên bố thu hồi role xóa mọi bản sao đã tồn tại.

Không đề xuất tự xóa toàn bộ role, toàn bộ credential hoặc mọi tài nguyên chung như một bước thử nhanh. Cần chỉ rõ gán nào thuộc yêu cầu thay đổi, ai thực hiện và cách xác nhận kết quả. Dừng đúng phạm vi công việc được giao.

Với ca rời dự án, “xóa dòng gán trong một màn hình” chưa đủ nếu còn nguồn tự gán khác. Hồ sơ hoàn thành cần kết quả xác nhận từ quản trị danh tính, gán space liên quan và ca yêu cầu mới. Không yêu cầu nhân viên chia sẻ bí mật để chứng minh đã mất quyền.

## 10. Chẩn đoán theo lớp thay vì đoán từ thông báo chung

| Dấu hiệu | Giả thuyết cần phân biệt | Bằng chứng được phép | Không nên làm |
|---|---|---|---|
| Consumer không mở Datasphere | Đúng thiết kế role chỉ tiêu thụ, hoặc có lỗi đường đăng nhập khác | Xác nhận mục đích role và kiểm client đã duyệt | Nâng thành Modeler chỉ để đăng nhập được |
| Viewer mở metadata nhưng preview raw không được | Giới hạn loại output của quyền reader | Loại đối tượng, expose, điểm preview và tài liệu privilege | Cho raw read chỉ vì “đã đọc được tên bảng” |
| Không thấy FIN_WORK | Chưa có đúng gán scope, hoặc danh tính đang khác | User–role–space và ID nguồn | Thêm mọi space rồi chọn lại sau |
| Mở view bị lỗi | Object/consume, xác thực, connection hoặc deployment | Thông báo thực, object/version, role scope và đầu mối liên quan | Kết luận ngay DAC đã lọc hết dòng |
| Mở thành công nhưng rỗng | Chính sách không có dòng, filter sai, dữ liệu chưa có hoặc đường đọc khác | Hợp đồng, fixture và xác nhận chính sách | Đổi rỗng thành 0 hoặc cấp quyền rộng để “xem thử” |
| Tổng A100 đúng nhưng nhiều khóa hơn | Trùng, thừa công ty hoặc mất/thêm bù nhau | Khóa, số lần xuất hiện, currency và amount | Chỉ so net hoặc dùng DISTINCT AMOUNT |
| Space admin không làm được một tác vụ | Thiếu quyền theo nhiệm vụ hoặc quyền bổ sung, scope không đúng | Bảng privilege theo tác vụ và hồ sơ ủy quyền | Cấp tenant admin như giải pháp mặc định |
| Đã thu hồi nhưng user vẫn có khả năng cũ | Role khác, mapping tự động, phiên/đường đọc hoặc hiện vật cũ | Quyền hiệu lực và nguồn gán được quản trị xác nhận | Xóa hoặc chỉnh tùy ý cấu hình danh tính chung |

Mỗi kết luận nên tách ba vế: **đã quan sát gì, đã loại trừ gì, còn thiếu bằng chứng gì**. Ví dụ: “U_CONS_AB trả thiếu L06–L08 so với fixture cùng phạm vi. Đã xác nhận kỳ 011 và S1. Chưa xác nhận ID nguồn và chính sách hiệu lực, nên chưa quy lỗi cho DAC.” Câu này giúp đầu mối xử lý tiếp mà không làm sai hồ sơ sự cố.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gán Modeler cho trưởng nhóm chỉ duyệt báo cáo | Suy quyền từ chức danh thay vì nhiệm vụ, tạo khả năng thay đổi không cần thiết | Viết lại công việc/đường đọc, chọn Viewer hoặc Consumer phù hợp và rà toàn bộ quyền đang có |
| Thấy template Modeler rồi coi FIN_WORK đã được cấp | Thiếu gán user–role–space khiến ảnh tên role không chứng minh phạm vi thực | Ghi đủ ba thành phần, nguồn gán và bằng chứng quyền hiệu lực |
| Cấp tenant admin để quản lý thành viên một space | Nhầm quyền toàn cục với scoped, làm phạm vi quản trị rộng hơn yêu cầu | Tách nhiệm vụ, tra privilege theo tác vụ và chỉ đề xuất phần bổ sung cần thiết cho quản trị viên |
| Consumer không mở Datasphere nên thêm Viewer | Nhầm đường tiêu thụ với quyền giao diện, tăng quyền ngoài mục đích SAC | Kiểm client đã duyệt trước; không nâng role chỉ để giao diện mở được |
| Viewer thấy metadata nên được thử mọi raw/intermediate | Nhầm đọc cấu trúc và output công bố với preview mọi dữ liệu | Chốt loại đối tượng, Expose for Consumption và điểm output hợp lệ cho từng ca |
| Dùng Modeler kiểm quyền Reader | Hai nhóm có khả năng khác nhau, kết quả của người làm mô hình không đại diện người chỉ đọc | Dùng đúng viewer/consumer được cấp sẵn, cùng fixture, snapshot và đường đọc đã duyệt |
| Đưa người cần bị giới hạn vào FIN_SEC | Bỏ qua ranh giới tin cậy với người sửa trong vùng quản trị policy; một DAC không thay thiết kế space | Giữ vùng policy tách theo hồ sơ, rà membership và chỉ dùng đường nguồn bảo vệ đã duyệt |
| Join mọi gán role với fact rồi cộng tiền | Nhiều gán hợp lệ trở thành nhiều bản sao chứng từ, làm sai tiền hoặc bộ đếm | Kiểm khóa/tần suất và permissions entity; không dùng DISTINCT AMOUNT để dọn tổng |
| Chỉ so net rồi xác nhận quyền đúng | RD-09 vẫn 1100 EUR dù thiếu L01 và có B200/C300, nên tổng che sai phạm vi | So tập khóa hai chiều, thuộc tính và amount từng khóa; giữ dấu vết thiếu/thừa |
| Gộp lỗi truy cập, tập rỗng và NULL thành “0” | Ba hiện tượng khác tầng bị mất ngữ nghĩa và có thể bị ghi đạt sai | Lưu phản hồi thực, số dòng, số tiền đã biết và ngoại lệ riêng; tách DENIED/ALLOWED_EMPTY/INCOMPLETE_DATA |
| Thêm role đọc nhưng không rà Modeler cũ | Role hẹp không phủ định quyền rộng đang còn hoặc được nguồn danh tính tái gán | Rà tất cả gán, nguồn quản lý danh tính và quyền hiệu lực; kiểm lại sau thu hẹp được duyệt |
| Ghi role/DAC runtime PASS từ script hằng số | Oracle chỉ xác nhận phép tính fixture, không kiểm cấu hình hay phản hồi SAP | Tách expected/observed và trạng thái cấu hình, thao tác, dữ liệu; phần chưa chạy giữ chưa xác minh |

## Bài thực hành

Các bài độc lập, dùng lại fixture gốc trừ khi đề nói rõ biến thể. Không thực hiện thay đổi trên tenant thật.

### Bài 1 — Chọn role theo đường làm việc

Minh chỉ dùng một story SAC để xem A100. Hoa cần mở và đọc output công bố ngay trong Datasphere nhưng không sửa. Dũng cần chỉnh bản mô hình học tập trong FIN_WORK và có chính sách AB. Đề xuất nhóm vai trò, scope và hai ca từ chối cho mỗi người. Phần nào còn phải xác nhận ngoài tên role?

### Bài 2 — Tính bộ số độc lập

Từ bảng 12 dòng, viết tập LINE_ID, số dòng, số chứng từ và tổng theo currency cho U_CONS_A và U_CONS_AB. Giải thích vì sao D100 không tạo hai chứng từ, và vì sao không được viết một số tổng chung bằng 1150 cho A100.

### Bài 3 — Một tổng đúng nhưng có dữ liệu quá phạm vi

Một output giả lập của U_CONS_A gồm L02/L03/L04/L05/L06/L09, amount giữ nguyên như fixture. Tính số dòng, số chứng từ và tiền theo currency. Nêu khóa thiếu, khóa thừa, kết luận nghiệm thu và cách chuyển bằng chứng tối thiểu cho người phụ trách.

### Bài 4 — Mất dòng 0 và sai lệch bù nhau

Ở ca A, output bỏ riêng L04. Ở ca B, output giữ đủ năm khóa nhưng L01 thành 1050 và L02 thành 150. Tính điều gì vẫn khớp, điều gì thất bại. Nếu chỉ kiểm net và distinct key count thì ca nào lọt, vì sao?

### Bài 5 — Reader được vào space nhưng không có dòng

U_CONS_ZERO mở đúng output thành công và không có dòng; U_NO_ROLE nhận từ chối truy cập. Cả hai người đều không thấy ô tiền. Viết hai kết luận khác nhau và nêu dữ kiện cần giữ để không báo cả hai là tổng bằng 0.

### Bài 6 — Thay đổi công việc không phải thêm role mới

U_MODEL_AB chuyển sang chỉ tiêu thụ A100. Sau khi một Viewer role được thêm, người này vẫn có khả năng sửa mô hình FIN_WORK. Có đủ căn cứ nói Viewer role bị lỗi không? Lập danh sách rà soát và ca chấp nhận sau thu hẹp quyền; không đề xuất tự sửa toàn bộ cấu hình danh tính.

### Bài 7 — Đúng số nhưng chưa đúng bằng chứng

Một bản kiểm bằng tài khoản quản trị thấy đủ L01–L08; báo cáo của U_VIEW_A hiện 1100 EUR/50 USD. Không có chứng cứ ID nguồn, không có so khóa và không có ca từ chối sửa. Hãy viết kết luận ba câu nêu việc đã biết, việc chưa biết và điều kiện để nghiệm thu.

<details>
<summary>Gợi ý lời giải và lập luận Bài 1–7</summary>

**Bài 1.** Minh thuộc nhóm Consumer theo đúng đường SAC đã duyệt, scope FIN_WORK, chính sách A100; không có quyền sửa mô hình hoặc quản trị thành viên. Hoa thuộc nhóm Viewer trong FIN_WORK, A100; ca sửa mô hình và raw chưa công bố không được quyền reader cho phép. Dũng thuộc nhóm Modeler trong FIN_WORK, AB; không truy cập FIN_SEC/HR_WORK hoặc quản trị role tenant theo gán case. Cần xác nhận privilege hiệu lực, tất cả role khác, ID nguồn, object/đường tiêu thụ và chính sách dòng; role không tự chứa công ty của người đọc.

**Bài 2.** A có L01–L05, 5 dòng/4 chứng từ, 1100 EUR và 50 USD. AB có L01–L08, 8 dòng/7 chứng từ, 1750 EUR và 75 USD. Hai item D100 cùng khóa chứng từ đầy đủ nên chỉ một chứng từ. 1100+50 là cộng khác currency; số 1150 không là tổng tiền hợp lệ theo hợp đồng không quy đổi. Chênh lệch hợp lệ AB–A là đúng 650 EUR và 25 USD từ ba khóa B200.

**Bài 3.** Có 6 dòng và 6 chứng từ: D100, D101, D102, D103, D200, D300 trong phạm vi khóa tương ứng. EUR = 200−100+0+700+300 = 1100; USD = 50. Thiếu L01, thừa L06 và L09, nên thất bại phạm vi dù net khớp. Không gửi cả tập dữ liệu thật rộng cho mọi người; lưu RUN_ID, danh tính/phạm vi đã duyệt, dấu hiệu khóa ngoài phạm vi tối thiểu theo chính sách và dừng đọc thêm, chuyển đúng người phụ trách.

**Bài 4.** Ca A còn 4 dòng/3 chứng từ; net vẫn 1100 EUR/50 USD, nhưng thiếu L04. Distinct key count sẽ khác chuẩn nên phát hiện nếu kiểm đúng. Ca B vẫn 5 dòng/5 khóa/4 chứng từ, net như cũ; hai khóa khác amount, signed delta EUR 0 và abs delta EUR 100. Chỉ kiểm net cùng số khóa phân biệt làm ca B lọt. Ngay cả số khóa đúng cũng chưa chứng minh tập khóa giống nhau nếu không so hai chiều.

**Bài 5.** Với ZERO, đã xác nhận truy cập object hợp lệ và tập kết quả rỗng dưới chính sách đã chốt; không tự sinh hàng 0 EUR. Với NO_ROLE, truy cập object bị từ chối, chưa có tập dữ liệu để tính tổng. Giữ trạng thái phản hồi thực, RUN_ID, danh tính, object, điều kiện và mapping nhãn biên bản; không biến lỗi truy cập thành một số tiền.

**Bài 6.** Chưa đủ căn cứ quy lỗi cho Viewer. Có thể Modeler cũ hoặc một nguồn gán khác còn hiệu lực; role hẹp mới không được coi là phủ định quyền rộng cũ. Rà gán trực tiếp, mapping quản lý danh tính, scope và quyền hiệu lực cùng người quản trị. Sau thay đổi được duyệt, ca sửa mô hình phải không còn được phép, consume chỉ có L01–L05 với tiền chuẩn và không còn B200. Kiểm mới không chứng minh bản xuất cũ bị xóa; xử lý hiện vật riêng.

**Bài 7.** Đã biết tài khoản quản trị đọc một tập rộng và báo cáo viewer đang hiển thị hai tổng bằng kỳ vọng A100. Chưa biết ID nguồn của lượt viewer, đúng tập khóa, quyền thao tác và ranh giới đối tượng nên chưa nghiệm thu phân quyền. Cần xác nhận quyền hiệu lực và danh tính của đúng lượt, so L01–L05 cùng giá trị, chạy các ca cho phép/từ chối được duyệt rồi ghi kết luận có giới hạn cho đúng đường đọc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao scoped role phải được đọc cùng các gán user và space, không chỉ template?
2. Hai người cùng Consumer có nhất thiết cùng thấy một tập công ty không? Vì sao?
3. Vì sao “DW Administrator không mở Data Builder” không có nghĩa “không thể tiếp cận bất kỳ dữ liệu nào”?
4. Vì sao không dùng kết quả Modeler để nghiệm thu Viewer hoặc coi DAC là ranh giới đầy đủ với người sửa trong space nguồn?
5. Một tổng EUR khớp, số dòng khớp và số khóa phân biệt khớp đã đủ chưa?
6. Vì sao thêm một role đọc không hoàn thành yêu cầu thu hồi quyền mô hình?
7. Oracle fixture PASS khác runtime PASS ở đâu, và cần ghi trạng thái thế nào khi thiếu ID nguồn?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Template nói nhóm khả năng; gán quyết định người nào dùng khả năng đó trong phạm vi nào. Thiếu một trong ba không đủ chứng minh quyền FIN_WORK.
2. Không. Khả năng consume và chính sách dòng là hai lớp; case có CONS_A và CONS_AB với cùng họ quyền nhưng khác tập công ty.
3. Không có ứng dụng mô hình chỉ nói về một đường làm việc. Quyền quản trị toàn cục, nhất là các quyền Manage liên quan, phải được rà riêng; không suy giới hạn dữ liệu từ tên ứng dụng không mở được.
4. Modeler có khả năng khác Reader. Người có khả năng sửa trong vùng tin cậy phải được quản trị theo ranh giới đó; kiểm một DAC hoặc một màn hình không thay thế thiết kế space và đường nguồn đã bảo vệ.
5. Chưa. Có thể đổi khóa, đổi currency hoặc bù hai amount trong cùng tập khóa. Cần so tập khóa hai chiều, số lần xuất hiện và thuộc tính/amount từng khóa với hợp đồng.
6. Quyền cũ hoặc gán từ nguồn khác có thể còn; không coi role hẹp là một lệnh phủ định. Phải rà toàn bộ quyền hiệu lực và kiểm lại sau thay đổi được duyệt.
7. Oracle chỉ kiểm phép tính từ hằng số và ca biến thể, không xác nhận role/DAC/identity hay phản hồi SAP. Thiếu ID nguồn thì cổng danh tính chưa xác minh; không dùng số đúng để ghi runtime PASS.

</details>

## Checklist nghiệm thu trước khi bàn giao

- [ ] Nhiệm vụ được viết theo hành động, đối tượng, space và đường tiêu thụ, không theo chức danh chung.
- [ ] Template/custom role, privilege hiệu lực và mọi quyền bổ sung theo nhiệm vụ đã được người có thẩm quyền xác nhận.
- [ ] Hồ sơ có đầy đủ user–role–space, nguồn gán và các role khác còn hiệu lực.
- [ ] Viewer và Consumer được chọn đúng nhu cầu; không tăng quyền chỉ để một giao diện mở được.
- [ ] Không dùng quyền Reader để suy đọc raw/intermediate; đối tượng công bố và điểm quan sát được chốt.
- [ ] Ranh giới FIN_SEC/FIN_WORK được rà; không đặt người cần bị giới hạn vào vùng quản trị chính sách ngoài ý định.
- [ ] Danh tính nguồn, snapshot S1, năm 2026/kỳ 011 và POSTED của từng RUN_ID đã được xác nhận hoặc ghi rõ còn thiếu.
- [ ] A100 có đúng L01–L05, 5 dòng/4 chứng từ; AB đúng L01–L08, 8 dòng/7 chứng từ.
- [ ] EUR/USD tách riêng; vùng chung A100 và phần riêng B200 khớp từng khóa, không chỉ net.
- [ ] Ca mất dòng 0, bù trừ amount, thừa công ty và trùng khóa đều bị phát hiện theo tiêu chí riêng.
- [ ] Từ chối object, tập rỗng và số tiền thiếu được ghi khác trạng thái, không quy cả ba về 0.
- [ ] Ca cho phép và ca từ chối thuộc kế hoạch được duyệt; không thử đối tượng ngoài phạm vi để dò quyền.
- [ ] Thay đổi/thu hồi có đầu mối và kiểm lại quyền hiệu lực; không suy rằng role bị thu hồi xóa mọi hiện vật cũ.
- [ ] Hồ sơ không chứa secret hoặc dữ liệu thật ngoài phạm vi; expected/observed và phần chưa có runtime được tách rõ.

## 11. Kết luận

Gán role đúng là ghép **công việc – khả năng – space – chính sách dữ liệu – danh tính thực thi** thành một hồ sơ kiểm chứng được. Không có một role đọc chung thay cho mọi đường tiêu thụ, cũng không có một số tổng đúng thay cho kiểm phân quyền.

Trong fixture, A100 đúng ở năm dòng/1100 EUR/50 USD và AB đúng ở tám dòng/1750 EUR/75 USD chỉ khi các khóa, giá trị và điều kiện đi kèm cũng đúng. Reader không cần trở thành Modeler để xem số; quản trị space không cần được biến thành quản trị mọi tenant. Phần chưa xác nhận về quyền hiệu lực, danh tính hoặc runtime phải ở ngay cạnh kết luận, không được che bằng một nhãn PASS.

## Tài liệu tham khảo

Các nguồn sau là tài liệu SAP chính thức được tra cứu cho hành vi sản phẩm. Thiết kế FIN_SEC/FIN_WORK, các persona, role SR_..., fixture, nhãn biên bản và ma trận nghiệm thu trong bài là nội dung học tập tự xây dựng, không phải cấu hình mặc định SAP. Chọn đúng phiên bản tenant khi áp dụng; các SAP Help tương tác không hiện văn bản đã được đối chiếu qua nội dung được lập chỉ mục chính thức và bản PDF quản trị hiện hành.

1. [SAP Help — Managing Roles and Privileges](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/3740dacbc2794f33bb5d8d42216cc3bc.html): phân loại vai trò và phạm vi quản lý.
2. [SAP Help — Standard Roles Delivered with SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a50a51d80d5746c9b805a2aacbb7e4ee.html?locale=en-US&state=PRODUCTION&version=cloud): mục đích các họ role và scoped role tương ứng.
3. [SAP Help — Privileges and Permissions](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/d7350c6823a14733a7a5727bad8371aa.html): global/scoped privilege, quyền đọc đầu ra và cảnh báo về Manage.
4. [SAP Help — Privileges by App, Tool, Object, and Task](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/2d8b7d04dcae402f911d119437ce0a74.html): tra tổ hợp quyền theo đúng nhiệm vụ thay vì suy từ tên role.
5. [SAP Help — Create a Scoped Role to Assign Privileges to Users in Spaces](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/b5c4e0b6c462414783ebbfc053815521.html?locale=en-US): template, phạm vi space và gán thành viên.
6. [SAP Help — Control User Access to Your Space](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/9d59fe511ae644d98384897443054c16.html): quản lý thành viên trong space và điều kiện quyền gán theo scope.
7. [SAP Help — Viewing Object Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/b338e4aa7e7e494eb68c383720ebfd3a.html): phân biệt loại preview và quyền của người quan sát.
8. [SAP Help — Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/a032e51c730147c7a1fcac125b4cfe14.html?locale=en-US&state=PRODUCTION&version=cloud): chính sách dòng, permissions entity và giới hạn vùng tin cậy.
9. [SAP Help — View Authorizations by User, Role, or Space](https://help.sap.com/docs/PRODUCTS/d4185d7d9a634d06a5459c214792c67e/c6538ea2db884e599072e62bdb03e68c.html?locale=en-US&version=cloud): quan sát quan hệ user–role–space bằng công cụ quản trị được phép.
10. [SAP — Administering SAP Datasphere, PDF](https://help.sap.com/doc/653e215be007410e80e64dfc537ef2d0/cloud/en-US/89ab8c0ed18c432d8fb87551823e7de7.pdf): bản 2026.24, ngày 08/12/2026, dùng đối chiếu thuật ngữ hiện hành và các mục Users/Roles; không phải bằng chứng đã kiểm một tenant.
11. [SAP Learning — Outlining Spaces](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-spaces_d111e8ef-ddc6-4dd4-91ac-4bcbced48ba2): bối cảnh space và phân biệt thành viên/quyền theo phạm vi.
