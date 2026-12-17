# Thiết kế permission role, nhóm người dùng và target population trong SuccessFactors theo trách nhiệm

## 1. Mục tiêu của một thiết kế quyền có thể kiểm chứng

Một nhân viên điều chuyển từ đơn vị A sang B có thể vẫn nhìn thấy ứng dụng, nhưng không được ghi giao dịch cho B. Người quản lý cũ có thể đã mất quyền sửa hồ sơ hiện tại, trong khi vẫn cần xác nhận một phiếu làm thêm phát sinh khi nhân viên còn ở A. Nếu chỉ dùng một role “Quản lý” hoặc một nhóm “Nhân sự” quá rộng, rất khó diễn đạt đúng các trách nhiệm này.

Thiết kế quyền cần trả lời đồng thời: **ai được làm gì, trên dữ liệu của ai, qua chức năng nào và trong phạm vi trách nhiệm nào**. Sau đó phải chứng minh bằng cả phép thử được phép và phép thử phải từ chối. Tên role, số lượng thành viên hoặc một ảnh chụp dropdown không đủ để kết luận quyền thực tế đã đúng.

Bài thuộc chương **Quyền và đồng bộ HR** của **SAP_FUNCTIONAL**. Trọng tâm là Role-Based Permissions (RBP) trong SAP SuccessFactors: permission role, nhóm được cấp quyền, target population, quyền theo trường/hành động và cách đối chiếu quyền thực khi cơ cấu nhân sự thay đổi. Các điểm chạm công, lương, sổ cái, Fiori và BI được dùng để xác định ranh giới trách nhiệm; không giả định một cấu hình RBP trong hồ sơ HR tự bảo vệ mọi ứng dụng khác.

Sau bài học, người học cần làm được:

- Phân biệt permission role, granted users, target population và role assignment.
- Chuyển nhiệm vụ nghiệp vụ thành quyền đọc, nhập, sửa, duyệt, xuất và quản trị cụ thể.
- Thiết kế nhóm động/nhóm tĩnh theo nguồn dữ liệu có thể kiểm tra.
- Xác định quyền hiện tại, lịch sử và quyền xử lý hồi tố thay vì gộp thành “quyền quản lý nhân viên”.
- Truy mọi nguồn cấp quyền khi một user vẫn còn quyền cũ hoặc nhận quyền ngoài phạm vi.
- Kiểm sự chuyển quyền tại ngày hiệu lực và các ứng dụng nằm trong phạm vi triển khai.
- Giữ phân tách lập lương, duyệt lương, ghi sổ, lập tệp chi và duyệt chi.
- Bàn giao bằng chứng về cấu hình, dữ liệu, actor, target, thời gian và kết quả trước/sau.

Bài sử dụng đúng tình huống **HR-07 · Điều chuyển giữa kỳ và trả bổ sung tiền làm thêm**, thuộc bộ dữ liệu **nhan-su-tien-luong** được giao. Những role/group minh họa được đề xuất trong bài là tên thiết kế để giải thích trách nhiệm, không phải tên quyền chuẩn SAP phải tồn tại. Không có SPECIAL_NOTE bổ sung.

Mọi dữ liệu HR-07 là giả lập; không dùng hồ sơ, tài khoản hoặc thông tin ngân hàng thật. Các nhánh lỗi, Fiori và kết thúc hợp đồng phải được phân biệt đúng phạm vi; không cộng thêm lương thường kỳ tháng 8 hoặc một khoản lương do nhánh thôi việc.

## 2. Bốn thành phần của RBP

### 2.1. Permission role: được làm gì

Permission role là tập quyền cho một trách nhiệm. Nó có thể bao gồm truy cập chức năng, đọc trường dữ liệu, chỉnh sửa một loại record hoặc thực hiện tác vụ quản trị phù hợp. Không thiết kế bằng cách chọn toàn bộ category vì người dùng “thuộc HR”.

Ví dụ:

- Nhân viên cần gửi yêu cầu của mình, không tự duyệt.
- Người duyệt công cần đọc dữ liệu đủ để quyết định và duyệt trong phạm vi được phân công.
- Nhóm lập lương cần đọc đầu vào đã duyệt và tạo kết quả, không tự phê duyệt kết quả của mình.
- Người tra cứu lưu trữ cần đọc lịch sử có giới hạn, không sửa hoặc xuất mọi dữ liệu lương.

Một role có thể được tái sử dụng qua nhiều assignments với phạm vi khác nhau, nếu nhiệm vụ/quyền giống nhau. Nếu các quyền hoặc controls khác nhau, tách role theo trách nhiệm thay vì đổi tên một role rộng cho nhiều người.

### 2.2. Granted users: ai nhận role

Granted users là các user/nhóm hoặc người được xác định qua quan hệ theo cấu hình assignment. Họ là người thực hiện hành động, không phải mặc định những người có hồ sơ được truy cập.

Một nhóm “Quản lý công A” có thể dùng làm nhóm được cấp quyền. Một nhóm “Nhân viên A” có thể dùng làm target. Hai nhóm không được đổi chỗ chỉ vì cùng chứa chữ A.

SAP mô tả permission roles xác định điều được phép, còn permission groups giúp xác định người được cấp và người có dữ liệu nằm trong phạm vi. [SAP Learning – Discovering Role-Based Permissions in Employee Central](https://learning.sap.com/courses/sap-successfactors-employee-central-core-project-team-orientation/describing-sap-successfactors-permission-roles).

### 2.3. Target population: dữ liệu của ai

Target population giới hạn những người mà granted user được truy cập hoặc quản lý với các quyền hỗ trợ cơ chế đó. Nó không phải một bộ lọc báo cáo tùy chọn để người dùng tự bỏ.

Ví dụ, cấp quyền xem Job Information cho QL-B với target NV-07 không có nghĩa QL-B được xem Compensation Information của NV-07. Permission và target đều phải phù hợp. Cấp permission quá rộng rồi giới hạn target vẫn có thể cho actor sửa nhiều nội dung không thuộc trách nhiệm trên những người trong target.

Không phải mọi permission đều cần hoặc hỗ trợ target population. Một permission chỉ mở chức năng có thể không có target user theo cùng cách một quyền đọc employee field. Với secured MDF objects, target criteria và subject-user configuration cũng cần được đọc theo loại object. [SAP – Restricting Data Access of a Role with Target Population or Criteria](https://help.sap.com/docs/successfactors-employee-central/implementing-position-management/1353e784b68f4b0398926447416a709f.html).

### 2.4. Role assignment: nối role, actor và phạm vi

Role assignment liên kết role với nhóm/người nhận và target/relationship/criteria phù hợp. Role đã được tạo nhưng chưa có assignment đúng không tự tạo quyền cho user.

Một phiếu thiết kế nên ghi:

| Thành phần | Ví dụ thiết kế |
|---|---|
| Role | Đọc thông tin công việc cần thiết và xử lý công trong chức năng được hỗ trợ |
| Granted users | Nhóm người được giao duyệt công B |
| Target | Người/phạm vi thuộc trách nhiệm B theo mô hình đã duyệt |
| Trường/hành động | Chỉ dữ liệu/hành động cần thiết; không bao gồm lương cá nhân ngoài nhiệm vụ |
| Quan hệ | Dùng quan hệ thật hoặc nhóm được quản lý; không giả định department đồng nghĩa direct reports |
| Loại thời gian | Hiện tại, lịch sử hoặc kỳ trách nhiệm được hỗ trợ và phê duyệt |
| Ngoại lệ | Luồng hồi tố có phạm vi riêng, không khôi phục quyền hiện tại |
| Owner | Người chịu trách nhiệm nghiệp vụ và người quản trị assignment |

Công thức khái niệm:

```text
Role assignment =
    tập quyền của trách nhiệm
  + nhóm/người nhận quyền
  + target population hoặc quan hệ/criteria được hỗ trợ
```

Đây là mô hình giải thích, không phải cú pháp cấu hình hoặc cam kết mọi permission được kiểm bằng cùng một phép tính.

## 3. Quyền thực là kết quả của tất cả nguồn cấp

### 3.1. Role hẹp không tự phủ định role rộng

Một user có thể nhận cùng permission qua nhiều roles/assignments. Nếu role A không cấp quyền sửa một target nhưng role B vẫn cấp, bỏ quyền trong role A chưa chắc thu hồi quyền thực.

SAP có ví dụ chẩn đoán việc một role hạn chế nhưng role khác vẫn cho phép cùng quyền trên target; cần tìm nguồn còn cấp để xử lý. [SAP KBA 3716638 – Viewing permissions for a specific user, permission and target](https://userapps.support.sap.com/sap/support/knowledge/en/3716638).

Vì vậy, không mô tả một role “Không được xem lương” như một deny rule toàn cục để khắc chế mọi role khác. Thiết kế phải bảo đảm không có nguồn cấp trái chính sách trong bất kỳ assignment còn hiệu lực nào.

### 3.2. Các nguồn phải rà khi thu hồi quyền

Có thể có assignment trực tiếp qua nhóm, nhóm tĩnh cũ, nhóm động, quan hệ manager/HR hoặc quyền từ role dùng chung. Các cơ chế sản phẩm khác như proxy, quyền report, export hoặc integration user cũng cần kiểm nếu nằm trong phạm vi.

Không chỉ xóa U-07 khỏi một nhóm A rồi kết luận đã thu hồi nếu một group khác vẫn cấp thao tác A. Không chỉ chỉnh một target population mà bỏ một role Everyone đang có compensation access quá rộng.

### 3.3. Quyền RBP khác workflow approver

RBP xác định khả năng truy cập/thực hiện chức năng; workflow xác định người tham gia quyết định cho một yêu cầu theo cấu hình. Có quyền mở hồ sơ không tự là approver; xuất hiện trong CC của workflow không tự là step approval.

Ngược lại, chỉ định người duyệt phải có đủ khả năng xem dữ liệu cần quyết định theo chức năng, nhưng không cần mở toàn bộ lương hoặc quyền sửa history cho họ. Test phải kiểm cả routing và phạm vi dữ liệu/hành động được phép.

### 3.4. Quyền target user khác quyền của giao dịch theo đơn vị/ngày làm việc

Target population thường giới hạn người mà actor có thể truy cập; nó không tự quyết định mọi giao dịch của người đó được phép thuộc cost center nào hoặc ngày làm việc nào.

Trong HR-07, NV-07 là cùng một người trước/sau điều chuyển. U-07 có self-service target Self vẫn cần được chặn tạo yêu cầu cho A sau 16/07 theo mô hình ứng dụng. Nếu target vẫn là chính mình, chỉ RBP Self không đủ phân biệt transaction A với B.

Cần cơ chế validation, time responsibility, workflow hoặc authorization của ứng dụng cụ thể để kiểm phạm vi giao dịch. Không gán một target population tên “B” rồi tuyên bố mọi giao dịch B/A đã được bảo vệ khi chưa có phép thử ghi thực tế.

## 4. Thiết kế theo trách nhiệm và loại dữ liệu

### 4.1. Viết hành động cụ thể

“Có quyền nhân sự” không phải yêu cầu đủ rõ. Cần viết actor–action–data–target–condition:

> QL-B được duyệt phần công B của NV-07 thuộc trách nhiệm từ 16/07, đọc những trường cần cho quyết định, không sửa hồ sơ nhân sự/lương ngoài nhiệm vụ.

Hoặc:

> PAY-LAP được đọc đầu vào đã được duyệt để lập bảng lương; không duyệt bảng do mình lập và không phát hành lệnh chi.

Nếu chức năng công/lương nằm ngoài SuccessFactors, những yêu cầu này phải được mapping sang quyền của chính hệ thống đó. Role names của bài không tạo ra permission chuẩn ở mọi sản phẩm.

### 4.2. Tách đọc hiện tại, đọc lịch sử và sửa

Quyền EC effective-dated data có các mức như View Current, View History, Edit/Insert, Correct và Delete theo đối tượng/field và cách triển khai. Đọc lịch sử không đồng nghĩa được correction; quyền sửa hiện tại qua action không tự yêu cầu quyền delete history. [SAP – Employee Central Self-Service Permissions](https://learning.sap.com/courses/sap-successfactors-employee-central-core-academy/configuring-role-based-permissions-for-self-service-during-implementation_bfb869bd-b69c-4f29-a23b-e87138760682).

Không chọn tất cả actions chỉ để một manager xem được record cũ. Không cấp Correct/Delete compensation history cho nhóm duyệt công nếu nhiệm vụ chỉ cần xác nhận giờ.

### 4.3. Quyền field và quyền object/function là hai lớp cần phối hợp

Một người vào được profile không có nghĩa được xem mọi trường. Một người thấy field có thể chưa được sửa; quyền theo entity/action và field phải được đọc trong cùng ngữ cảnh.

Lương, pay components, bank/payment information hoặc dữ liệu cá nhân nhạy cảm cần thiết kế riêng theo nhiệm vụ. Không đưa compensation read vào role cơ sở của mọi nhân viên hoặc manager chỉ vì một báo cáo tổng hợp cần số người.

### 4.4. Phân tách các nhiệm vụ tạo và kiểm soát kết quả

Thiết kế tối thiểu của HR-07 phải giữ:

- PAY-LAP lập bảng, không duyệt bảng hoặc phát hành lệnh chi.
- PAY-DUYET kiểm tra/phê duyệt theo nhiệm vụ.
- Kế toán ghi sổ.
- Thủ quỹ lập tệp chi.
- Người được ủy quyền duyệt chi độc lập.

Các bước này có thể nằm trong nhiều hệ thống. Cần kiểm xung đột trên quyền tổng hợp và workflow thực, không chỉ bảo đảm mỗi role có một tên khác nhau. Cùng một user giữ cả role lập và role duyệt có thể phá mục đích dù từng role riêng nhìn đúng.

### 4.5. Quyền quản trị RBP là một trách nhiệm riêng

Người thay role/group/assignment có thể làm thay đổi quyền của nhiều người. Không gộp quyền quản trị RBP vào role payroll hoặc HR dùng thường ngày chỉ để xử lý lỗi nhanh.

Tách người yêu cầu thay đổi, người phê duyệt và người thực hiện theo quy trình của tổ chức; ghi đối tượng quyền, nguồn cấp, thời gian và kết quả kiểm. Không cấp quyền quản trị toàn tenant cho một account báo cáo hoặc integration chỉ vì thiếu một field.

## 5. Thiết kế permission groups

### 5.1. Nhóm động

Nhóm động chọn users theo tiêu chí dữ liệu như department, legal entity, job hoặc quan hệ có sẵn theo cấu hình. Ưu điểm là có thể theo biến động nhân sự; điều kiện là nguồn trường, logic nhóm và cập nhật membership phải được xác định đúng.

SAP mô tả các category trong cùng People Pool dùng logic AND, các People Pools dùng logic OR, cùng cơ chế exclusions và khả năng khóa nhóm trong chức năng được nêu. [SAP – Creating Dynamic Permission Groups](https://help.sap.com/docs/successfactors-compensation/implementing-and-managing-variable-pay/creating-dynamic-permission-groups).

Ví dụ khái niệm:

```text
Pool 1: Legal entity = NS01 AND Unit = B
Pool 2: Nhóm ngoại lệ được duyệt cho một nhiệm vụ cụ thể
Nhóm = Pool 1 OR Pool 2, sau khi áp exclusions theo cấu hình
```

Không thêm pool ngoại lệ rộng chỉ để đưa một người vào nhóm. Phải có owner, mục đích và vòng đời; trường “Unit” trong ví dụ phải mapping tới trường dữ liệu thật của tenant, không tự tạo một field chuẩn tưởng tượng.

### 5.2. Nhóm tĩnh

Nhóm tĩnh chứa danh sách người được quản lý theo quy trình. Dữ liệu department thay đổi không tự sửa danh sách đó. Nhóm tĩnh có thể phù hợp cho nhiệm vụ đặc biệt có danh sách rõ, nhưng phải có kiểm soát thêm/bớt và thu hồi.

Trong HR-07, một static assignment A bị giữ lại trên bản sao là cách tái hiện quyền cũ còn sót. Chuyển employee sang B không đủ để xóa membership tĩnh hoặc một assignment từ nguồn khác.

### 5.3. Một nhóm có thể dùng ở hai vai trò khác nhau

Permission group có thể được dùng làm granted population hoặc target population tùy assignment. Cần đặt tên và mô tả để phân biệt actor group với target group. Không suy từ membership count rằng mọi thành viên đều đang nhận role; phải đọc assignment.

Ví dụ tên thiết kế:

| Nhóm minh họa | Vai trò trong thiết kế |
|---|---|
| G-HR07-EMP-SELF | Nhóm nhân viên được nhận self-service role |
| G-HR07-TARGET-A | Tập employee targets A theo mô hình hiện hành |
| G-HR07-TARGET-B | Tập employee targets B theo mô hình hiện hành |
| G-HR07-TIME-A | Người được giao xử lý công A |
| G-HR07-TIME-B | Người được giao xử lý công B |
| G-HR07-PAY-PREP | Những người được lập lương theo scope |
| G-HR07-ARCHIVE | Những người được tra cứu lưu trữ có phê duyệt |

Các names chỉ minh họa. Không tạo group theo đúng tên này trên tenant thật nếu chưa có yêu cầu triển khai.

### 5.4. Membership cần kiểm bằng danh sách và nguồn

Sau khi cấu hình criteria, kiểm count và mở danh sách, đối chiếu users được đưa vào/loại ra cùng lý do. Đúng count không chứng minh đúng người: bỏ một người A và thêm nhầm một người B vẫn có thể giữ count.

Kiểm dữ liệu source, effective/current context, đồng bộ và refresh theo tính năng. Không cam kết mọi thay đổi nhóm có hiệu lực ngay tại thời điểm nhập future record. Nếu control yêu cầu quyền đúng từ 00:00 ngày 16/07, phải thiết kế vận hành và kiểm thực tế để đáp ứng mốc đó, không lấy thời gian refresh không chắc chắn làm ngoại lệ ngầm.

## 6. Target population phải phản ánh phạm vi trách nhiệm

### 6.1. Self, direct reports, department và danh sách được giao là những mô hình khác

Không chọn một kiểu target chỉ vì nó dễ cấu hình:

- **Self** phù hợp cho một số thao tác của chính người dùng, nhưng không cho phép tự phê duyệt hoặc tự thay mọi trường.
- **Direct reports/manager relationship** phù hợp khi nhiệm vụ thực theo quan hệ quản lý đó.
- **Department/unit group** phù hợp nếu quyền được giao theo đơn vị, bao quát đúng người và loại tác vụ.
- **Danh sách trường hợp đặc biệt** cần được kiểm soát theo nhiệm vụ/ngoại lệ, không trở thành quyền quản trị thường trực.
- **Everyone** chỉ phù hợp nếu nhiệm vụ thực sự cần mọi targets và các quyền được chọn có thể được chấp nhận trên phạm vi đó.

QL-A và QL-B trong HR-07 được xác định là **người duyệt công**. Dữ kiện không khẳng định họ là line managers trong Job Information. Vì vậy, không tự mapping QL-A sang “Manager of NV-07” nếu tenant không dùng đúng quan hệ đó. Có thể cần time responsibility, workflow assignment hoặc nhóm phù hợp; phải xác định theo ứng dụng được triển khai.

### 6.2. Không nhầm target nhân viên với phạm vi object/data

Một secured MDF object hoặc một đối tượng công việc có thể cần target criteria, subject user field hoặc cơ chế khác theo sản phẩm. Một record không có employee subject theo cùng cách Job Information không tự được giới hạn chỉ bằng target population của employee.

Cần ghi nguồn dữ liệu và authorization model của từng object. Không dùng permissions của Employee Time để suy permissions của một ứng dụng nghiệp vụ tùy chỉnh hoặc ngược lại.

### 6.3. Exclude self không phải quy trình chống tự duyệt toàn diện

Ở permissions/scenarios hỗ trợ, có thể dùng tùy chọn loại granted user khỏi truy cập chính mình theo assignment. Nhưng phải kiểm tác động lên quyền self-service hợp lệ và các nguồn role khác.

Để chặn U-07 tự duyệt công, còn cần workflow/approval design phù hợp. Không chỉ đánh dấu exclude self ở một role rồi giả định một ứng dụng ngoài SuccessFactors đã tự áp cùng control.

### 6.4. Quyền theo lịch sử không tự được cắt theo ngày trách nhiệm

Một người hiện quản lý target có thể có View History rộng hơn giai đoạn thực phụ trách nếu cấu hình không giới hạn. Ngược lại, người quản lý cũ có thể mất target hiện tại nhưng vẫn nhận quyền qua một role lịch sử khác.

Nếu dùng tính năng hạn chế truy cập theo responsibility period, phải kiểm release, permission categories và các roles kết hợp. SAP có mô tả hỗ trợ theo từng category và nhiều role ở phiên bản 2H 2026; đây không phải bằng chứng tenant tại một mốc trước đó đã có cùng hành vi. [SAP Learning – EC Core and Position Management 2H 2026: Responsibility Period Access](https://learning.sap.com/courses/sap-successfactors-employee-central-core-and-position-management/describing-key-sap-successfactors-employee-central-core-and-position-management-2h-2026-features-and-enhancements_a27e0fef-d71b-4aa0-81e7-21b407aff366).

HR-07 dùng các ngày tháng 7–9/2026. Phải xác nhận release/cấu hình của môi trường thử và cơ chế thực có tại thời điểm được kiểm. Không lấy một tính năng release sau để mặc định quyền lịch sử tháng 7 đã được bảo vệ.

Dù có hạn chế responsibility period, một role khác vẫn có thể cấp View Current hoặc quyền không hạn chế. Kiểm từng category và tổng nguồn cấp, không gán nhãn cả entity “đã hạn chế” từ một role.

### 6.5. Hồi tố nên đi qua nhiệm vụ hẹp

Nhu cầu xác nhận công cũ không tự yêu cầu mở lại hồ sơ hiện tại. Trong HR-07, QL-A xác nhận OT-07 của ngày 14/07 khi NV-07 còn thuộc A; nhóm HR/lương tiếp nhận theo quy trình hồi tố ngày 06/08.

Thiết kế cần bảo đảm actor được xử lý đúng chứng từ/period trong phạm vi được giao, không khôi phục quyền sửa Job Information hoặc Compensation hiện tại của NV-07 ở B. Cách thực hiện có thể là workflow/task chứng từ lịch sử hoặc cơ chế trách nhiệm thời gian được hỗ trợ; phải kiểm cụ thể, không tự tạo “quyền hồi tố” chuẩn SAP bằng tên gọi.

## 7. HR-07: dữ kiện tổ chức làm nền cho quyền

### 7.1. Những khóa không được nhập nhằng

Công ty giả lập **NS01**, giờ Việt Nam, tiền **VND**. NV-07 vào làm ngày **01/07/2026** theo quyết định **TD-07**, mã đăng nhập **U-07**. Đơn vị A dùng **CC-A**, B dùng **CC-B**; cả hai thuộc NS01.

Quyết định **DC-07** được duyệt ngày **13/07**, hiệu lực từ **00:00 ngày 16/07**. Dữ liệu phân công:

| Khóa hồ sơ phân công | Từ ngày | Đến hết ngày | Đơn vị | Trung tâm chi phí | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07 | 15/07 | A | CC-A | QL-A |
| NV-07/B | 16/07 | 31/08 | B | CC-B | QL-B |

Một nhân viên có hai bản ghi phân công, không phải hai nhân viên hoặc mặc định hai employments. External keys và thiết kế integration phải giữ quan hệ này rõ.

Nhập lại TD-07 hoặc DC-07 cùng mã và nội dung vẫn chỉ có một NV-07. Điều đó cần kiểm ở luồng xử lý dữ liệu/khóa nguồn, không được suy từ RBP đã đúng.

### 7.2. Điều khiển thời gian của bài

Ngày duyệt13/07 không làm quyền B có hiệu lực ngay13/07 nếu DC-07 quy định16/07. Cũng không để quyền A kéo dài qua16/07 chỉ vì group cũ chưa được rà.

Hai khoảng phải liên tục, không hở và không chồng:

```text
01/07 00:00 đến hết 15/07: phạm vi A
16/07 00:00 đến hết 31/08: phạm vi B
```

Trong hồ sơ thử ghi timezone Việt Nam và thời gian đầy đủ khi cần. Không dùng ngày UTC bị lệch để giải thích một transaction A được chấp nhận sau mốc16/07 theo giờ quy định của ca.

### 7.3. Các kỳ vọng quyền bắt buộc

| Mốc | Hành động được phép | Hành động phải từ chối |
|---|---|---|
| 15/07 | U-07 nhập yêu cầu công việc cho A | Ghi cho B, tự duyệt công, xem lương người khác |
| 16/07 | U-07 nhập yêu cầu cho B; QL-B duyệt phần công B | U-07 ghi cho A; QL-A sửa hồ sơ hiện tại của NV-07 |
| 06/08 | Nhóm lương đọc OT-07 đã được duyệt để chạy hồi tố | Sửa trực tiếp L-07 đã khóa hoặc tự duyệt tệp chi |
| 01/09, nhánh TV-07 riêng | Chỉ người có quyền lưu trữ tra lịch sử theo phạm vi | U-07 đăng nhập hoặc thực hiện giao dịch sau nghỉ việc |

“QL-A không sửa hồ sơ hiện tại” không có nghĩa xóa toàn bộ bằng chứng A hoặc cấm mọi quy trình xác nhận công lịch sử. Phải giữ khác biệt giữa current data maintenance và retroactive evidence/task.

## 8. Ma trận vai trò đề xuất cho HR-07

Bảng là **thiết kế khái niệm** để mapping sang permissions/function thực tế của từng ứng dụng. Không phải danh sách role được yêu cầu tạo bằng đúng tên trên tenant.

| Trách nhiệm | Nhóm nhận quyền | Quyền và dữ liệu tối thiểu theo nhiệm vụ | Target/phạm vi | Quyền không được cấp kèm |
|---|---|---|---|---|
| Nhân viên self-service | Nhân viên còn được phép giao dịch, gồm U-07 theo thời điểm | Đọc/nhập yêu cầu của mình theo chức năng | Self cùng đơn vị/ngày giao dịch hợp lệ | Tự duyệt công, sửa lương, xem lương người khác |
| Người duyệt công A | QL-A và người được giao tương ứng | Đọc/duyệt phần công A thuộc trách nhiệm | Dữ liệu/phần công A theo khoảng được giao | Sửa hồ sơ hiện tại NV-07 ở B, duyệt công B ngoài nhiệm vụ |
| Người duyệt công B | QL-B và người được giao tương ứng | Đọc/duyệt phần công B | Dữ liệu/phần công B từ16/07 theo ca | Mở toàn bộ quyền A hoặc payroll admin |
| HR duy trì phân công | Nhóm HR được ủy quyền | Giao dịch tuyển/điều chuyển và đọc lịch sử cần thiết | NS01/phạm vi nhân sự được giao | Quản trị RBP hoặc duyệt chi mặc định |
| Lập lương | PAY-LAP trong nhóm lập | Đọc công đã duyệt, lập L-07/RET-07 theo quy trình | Bộ dữ liệu lương được giao | Duyệt bảng hoặc phát hành lệnh chi |
| Kiểm tra/phê duyệt lương | PAY-DUYET | Đọc bằng chứng, kiểm kết quả và phê duyệt theo workflow | Bảng thuộc nhiệm vụ | Dùng quyền người lập để tự hoàn tất mọi bước |
| Kế toán ghi sổ | Người/nhóm kế toán được giao | Ghi/đối chiếu chứng từ theo ứng dụng kế toán | NS01, kỳ và tài khoản/phạm vi đã giao | Tự duyệt công thay QL hoặc duyệt chi nếu trái phân tách |
| Lập tệp chi | Thủ quỹ theo quyền ứng dụng chi | Lập tệp từ bảng đã duyệt/đã sẵn sàng | CHI-07 hoặc CHI-RET-07 có nguồn rõ | Tự duyệt chi |
| Duyệt chi | Người được ủy quyền độc lập | Kiểm và duyệt lệnh chi | Tệp/lệnh thuộc ủy quyền | Mặc định kiêm người lập lương/lập tệp trái chính sách |
| Hồi tố | HR/nhóm lương và actors theo nhiệm vụ | Xác nhận OT-07, đọc bằng chứng và lập delta được duyệt | OT ngày14/07, không mở lại L-07 | Khôi phục quyền QL-A sửa hiện tại hoặc trả trùng |
| Lưu trữ | Nhóm có quyền lưu trữ | Tra lịch sử cần thiết | Khoảng/object được ủy quyền | Sửa hồ sơ hiện tại, khôi phục login U-07 |
| Báo cáo tổng hợp | BI-A, BI-AB theo scope; BI-0 không có data | Xem số người tổng hợp được duyệt | A hoặc A+B | Drilldown/export salary cá nhân |

Một permission role SuccessFactors có thể hiện thực phần EC của ma trận. Những bước như phát hành lệnh chi, authorization Fiori hoặc bank reconciliation cần kiểm ở hệ thống sở hữu chúng. Không chép role name sang nhiều hệ thống rồi coi quyền tương đương.

### 8.1. Tách quyền dùng chung khỏi quyền đặc thù

Role self-service cơ sở chỉ nên gồm các chức năng/dữ liệu chung phù hợp. Quyền xem/sửa compensation hoặc export không được ẩn trong role dùng chung mà chủ thiết kế quên kiểm.

Role đọc lương của nhóm lương khác role duyệt công. Quyền audit quản trị cũng khác role BI tổng hợp vì audit có thể cho thấy dữ liệu chi tiết hoặc lịch sử nhạy cảm vượt yêu cầu đếm người.

### 8.2. Mô tả những quyền không có target

Khi một permission không hỗ trợ target population, ghi rõ phạm vi thực của nó và cách kiểm. Không ghi target=A vào tài liệu rồi giả định permission ứng dụng-wide đã được giới hạnA.

Nếu yêu cầu không thể đáp ứng bằng RBP permission đó, cần chọn chức năng/model có kiểm soát phù hợp hoặc ghi gap thiết kế. Không che gap bằng bộ lọc giao diện mà user có thể tự bỏ.

### 8.3. Người duyệt không tự cần quyền sửa nguồn

QL-A/QL-B duyệt công cần đọc giờ, ngày, đơn vị và dữ liệu đủ để quyết định theo chức năng. Họ không cần quyền correction compensation hoặc sửa bảng lương để hoàn thành nhiệm vụ này.

PAY-DUYET cần kiểm công đã duyệt và kết quả lương; không tự được quyền tạo lại TD-07/DC-07 hoặc thay manager để sửa một payroll variance. Mỗi lớp sửa cần owner và dấu vết riêng.

## 9. Thiết kế chuyển quyền tại mốc điều chuyển

### 9.1. Trước16/07

Xác nhận dữ liệu NV-07/A, source fields dùng cho dynamic groups/relationships và quyền U-07 theo A. Kiểm QL-A có đúng nhiệm vụ duyệt phần A và không có quyền lương ngoài scope.

Ngày13/07 khi DC-07 được duyệt, đọc record tương lai và kế hoạch chuyển quyền. Không cấp B sớm chỉ vì record đã được approved; không xóa quyền A sớm làm employee bị gián đoạn trước hiệu lực.

### 9.2. Từ00:00 ngày16/07

Nguồn dữ liệu có hiệu lực phải phản ánh B/CC-B/QL-B theo các thuộc tính được giao. Kiểm membership/group relationships và mọi assignments còn cấp A.

Ở phía ứng dụng nghiệp vụ, kiểm U-07 tạo yêu cầu B được phép, yêu cầu A bị từ chối. Ở phía HR, kiểm QL-A không sửa hồ sơ hiện tại NV-07. Hai phép thử cần được ghi riêng.

Một snapshot HR B đúng không chứng minh quyền công hoặc Fiori B đã có; một giao dịch Fiori B thành công không chứng minh QL-A đã mất EC write. Cần kết quả theo từng application.

### 9.3. Nhánh cố ý giữ role A trên bản sao

Dữ kiện yêu cầu tái hiện lỗi quyền cũ còn sót trên bản sao:

1. Giữ nhầm một nguồn cấp role A có kiểm soát trong bản thử.
2. Tạo yêu cầu A sau16/07 và ghi kết quả sai mong đợi của nhánh lỗi nếu quyền còn hiệu lực.
3. Dùng công cụ quyền và assignment/membership evidence để xác định **nguồn cấp thật**.
4. Thu hồi tại nguồn đó, có thay đổi được phê duyệt và phạm vi rõ.
5. Kiểm các nguồn khác vẫn có thể cấp cùng quyền A.
6. Dùng phiên mới để thử lại B thành công/A bị từ chối.
7. Ghi actor, request ID, thời gian và kết quả trước/sau.

Không chỉ ẩn tile A hoặc xóa một đường menu để gọi là đã thu hồi. Không thêm role B rộng hơn để “ưu tiên B” trong khi role A vẫn còn cấp quyền ghi.

### 9.4. Phiên mới và thời gian xử lý quyền

Sau cập nhật, kiểm quá trình refresh/synchronization và thử bằng phiên mới theo yêu cầu HR-07. Không đặt một thời gian chờ cố định trong thiết kế như bảo đảm của mọi tenant; dùng logs/trạng thái và quy trình sản phẩm đang triển khai.

Nếu quyền cũ vẫn hoạt động trong phiên mới, tiếp tục truy nguồn và scope. Không giải thích mọi quyền còn sót là cache khi chưa có bằng chứng. Nếu task cần quyền thay đúng mốc, một delay không được kiểm soát là vấn đề cần xử lý, không phải lý do bỏ negative test.

## 10. Truy quyền bằng công cụ phù hợp release

### 10.1. Đi từ actor–permission–target

Khi QL-A còn sửa được NV-07 sau điều chuyển, ghi rõ:

```text
Access user: QL-A
Action/permission: thao tác sửa cụ thể được thực hiện
Target: NV-07
Object/field: entity và trường thực tế
Thời gian: sau00:00 ngày16/07, giờ Việt Nam
Application/kênh: EC UI hoặc hệ thống thực sở hữu thao tác
Result: thành công ngoài kỳ vọng, kèm request/log/reference
```

Thông tin “manager cũ vẫn có quyền” quá mơ hồ để tìm đúng role.

### 10.2. RBP Troubleshooting

Ở các release hỗ trợ, RBP Troubleshooting cung cấp User Role and Permission Search, User Group Search, Compare Roles và Target Population Search. Công cụ giúp tìm permissions/roles của user và phạm vi target theo một permission cụ thể; phải đọc giới hạn loại permission/object của từng tab. [SAP – Searching for Target Population](https://help.sap.com/docs/successfactors-platform/using-role-based-permissions/searching-for-target-population?q=Search%2C+Sort%2C+and+Filter+Role+Assignments).

Quy trình khái niệm:

1. Tìm tất cả roles/permissions của actor.
2. Tìm nhóm và assignment tạo quyền đó.
3. Chọn permission cụ thể, kiểm target NV-07 và các targets ngoài scope.
4. So với user/role chuẩn nếu có baseline phù hợp.
5. Đọc dữ liệu source và refresh khi target/membership khác expected.
6. Thực hiện positive/negative transactions bằng account đúng vai trò.

Không kết luận không có quyền chỉ vì một permission không xuất hiện trong tab không hỗ trợ loại đó. Với secured MDF permissions hoặc báo cáo sản phẩm riêng, dùng phương tiện hỗ trợ tương ứng.

### 10.3. Tên công cụ cũ không phải điều kiện nghiệp vụ

Tài liệu cũ có thể nhắc View User Permissions hoặc User Role Search. SAP cập nhật các chức năng tìm quyền trong RBP Troubleshooting ở các release mới; khi làm việc cần đối chiếu tenant version thay vì yêu cầu một menu cũ phải còn. [SAP KBA 2321200 – Troubleshooting RBP Issues](https://userapps.support.sap.com/sap/support/knowledge/E/2321200).

Mục tiêu là chứng minh role/assignment/group/target nào cấp permission, không phải chụp đúng tên màn hình từ một hướng dẫn khác release.

### 10.4. Công cụ phân tích không thay phép thử nghiệp vụ

Danh sách quyền có ích để giải thích nguồn cấp. Kết quả cuối vẫn cần thử hành động: có thể đọc field ngoài phạm vi không, có submit giao dịch được không, có approve hoặc export được không.

Một nút bị ẩn không chứng minh backend đã từ chối mọi request; thử qua các kênh được phép và nằm trong scope, không vượt phạm vi kiểm thử. Một lỗi validation nghiệp vụ không đủ để chứng minh authorization đúng nếu actor vốn vẫn có quyền ngoài nhiệm vụ.

## 11. MAP-07: lỗi ánh xạ dữ liệu không được chữa bằng mở quyền rộng

### 11.1. Nhánh lỗi được giao

Trong nhánh lỗi HR-07, hệ thống đích chưa có **CC-B** khi nhận **DC-07**. Phải ghi ngoại lệ **MAP-07**, chặn chốt lương cho hồ sơ này và không tự gán toàn bộ tháng về CC-A.

Đây là vấn đề tham chiếu dữ liệu chủ hoặc mapping của integration. Cấp thêm payroll admin hay quyền A cho user không tạo ra CC-B ở hệ thống đích.

### 11.2. Trách nhiệm và quyền tối thiểu

Người theo dõi integration cần đọc lỗi, source reference DC-07 và key CC-B. Người đồng bộ dữ liệu chủ cần quyền phù hợp ở kênh/master đích; không mặc định HR hoặc người duyệt công được sửa cost center master.

Nhóm lương cần thấy cờ chặn và không được bỏ qua bằng thao tác riêng. HR và kế toán phải ký xác nhận trước khi bỏ chặn theo dữ kiện. Không gộp quyền đọc exception, xử lý mapping và phê duyệt bỏ chặn vào một người chỉ vì ca nhỏ.

### 11.3. Chuỗi xử lý cần kiểm

```text
DC-07 đến đích nhưng thiếu CC-B
→ tạo ngoại lệ MAP-07
→ chặn chốt lương NV-07
→ đồng bộ CC-B theo nguồn và quyền được giao
→ gửi bù DC-07
→ chạy lại, đọc hai khoảng ngày
→ HR và kế toán ký xác nhận
→ mới bỏ chặn
```

Bằng chứng cần có source/target keys, mã ngoại lệ, trạng thái chặn, log đồng bộ CC-B, kết quả gửi bù và readback:

- 01–15/07: A/CC-A/QL-A.
- 16/07–31/08: B/CC-B/QL-B.
- Một NV-07, hai bản ghi phân công; không tạo nhân viên mới.
- Không hở hoặc chồng hiệu lực.
- Không có cách xử lý tự đưa toàn tháng về CC-A.
- Có xác nhận của cả HR và kế toán trước khi bỏ chặn.

U-07 có target population B không tự làm mapping CC-B hợp lệ. Đồng bộ CC-B thành công cũng không tự cấp quyền giao dịch B cho U-07. Hai lớp phải có tiêu chí riêng.

### 11.4. Kiểm nhập lặp

Phát lại TD-07/DC-07 cùng mã và nội dung phải giữ một nhân viên và đúng hai khoảng. Kiểm source reference, identity mapping và số records sau xử lý.

Không dùng permission group để loại nhân viên trùng khỏi report rồi che dữ liệu đích bị nhân đôi. Nếu integration tạo trùng, xử lý tại keys, duplicate control hoặc correction phù hợp; quyền không sửa tính đúng của dữ liệu.

## 12. OT-07: cho phép hồi tố mà không khôi phục quyền hiện tại

### 12.1. Dữ kiện liên quan đến quyền

Ngày 05/08, QL-A xác nhận **OT-07** bị bỏ sót: **2 giờ làm thêm ngày 14/07**. HR duyệt bổ sung ngày 06/08 qua quy trình hồi tố. Không cấp lại quyền quản lý hồ sơ hiện tại cho QL-A.

Ngày 14/07 thuộc khoảng A/CC-A, dù người lao động đang ở B tại ngày phát hiện. Ngày làm việc gốc, ngày duyệt và ngày ghi sổ khác nhau; không lấy đơn vị hiện tại để đổi nguồn chi phí lịch sử.

### 12.2. Access cho nhiệm vụ lịch sử

| Actor | Nhiệm vụ cần làm | Phạm vi đúng | Không được suy rộng |
|---|---|---|---|
| QL-A | Xác nhận OT-07 theo trách nhiệm công A | Phiếu 2 giờ ngày 14/07 và dữ liệu cần kiểm | Sửa hồ sơ hiện tại NV-07 ở B |
| HR | Duyệt bổ sung theo quy trình hồi tố | OT-07, lý do bỏ sót, người xác nhận và ngày gốc | Sửa L-07 đã khóa |
| Nhóm lương | Đọc phiếu đã duyệt, tính delta | RET-07 và input đã approved | Tự duyệt tệp chi, chạy lại toàn L-07 như mới |
| Kế toán | Ghi phần chênh đúng kỳ/phạm vi | JL-RET-07 về CC-A | Chuyển sang CC-B vì employee hiện ở B |
| Người duyệt | Kiểm và bác phương án sai | Delta 150.000, CC-A và ngày 14/07 | Đồng ý phương án CC-B trái dữ kiện |

Nếu ứng dụng có workflow task cho chứng từ lịch sử, sử dụng khả năng xử lý task trong phạm vi hỗ trợ. Nếu dùng time responsibility, kiểm loại record, khoảng ngày và actions. Không gán target NV-07 toàn diện cho QL-A để làm một nhiệm vụ hẹp.

Quyền trên phiếu OT cũng không tự là quyền xem toàn bộ lương hoặc bank details. Chỉ cung cấp dữ liệu cần xác nhận giờ và nghiệp vụ.

### 12.3. Phép thử ngày 06/08

Cần có ít nhất các kết quả:

1. Nhóm lương đọc được OT-07 đã duyệt.
2. RET-07 chỉ ghi phần chênh.
3. QL-A không sửa được hồ sơ hiện tại NV-07.
4. Không sửa trực tiếp L-07 đã khóa.
5. PAY-LAP không tự duyệt tệp chi.
6. Khoản hồi tố giữ CC-A theo ngày làm việc gốc.
7. Phát lại OT-07 không tạo bảng, chi phí hoặc khoản chi thứ hai.

Form OT mở thành công chỉ chứng minh một phép đọc. Phải có negative tests cho current maintenance, locked payroll và tự duyệt theo yêu cầu.

### 12.4. Số liệu làm điểm đối chiếu

Đơn giá làm thêm đã duyệt là 75.000 VND/giờ:

```text
Delta OT-07 = 2 × 75.000 = 150.000 VND
```

L-07 đã khóa giữ **9.700.000 VND**. RET-07 chỉ bổ sung **150.000 VND trong tháng 8**; không mở lại L-07 hoặc đưa sang CC-B. JL-RET-07 ngày 06/08 ghi chi phí CC-A/lương phải trả 150.000; BK-RET-07 ngày 07/08 thanh toán khoản đó.

Báo cáo theo kỳ ghi sổ giữ tháng 7 ở 9.700.000 và tháng 8 thêm 150.000. Báo cáo theo tháng làm việc sau hồi tố phân **CC-A 4.550.000** và **CC-B 5.300.000**, tổng **9.850.000**. Không tính bảng lương thường kỳ tháng 8.

Những số này kiểm chứng hậu quả nghiệp vụ của quyền được thiết kế. Chúng không phải lý do mở lương cá nhân cho người chỉ được xem headcount tổng hợp.

### 12.5. Một nhiệm vụ không biến thành quyền thường trực

Sau khi OT-07 hoàn tất, nhiệm vụ lịch sử không được trở thành nguồn giữ current-write của QL-A. Kiểm role, group, assignment hoặc task liên quan và thử quyền thực trên NV-07 bằng phiên mới.

Nếu dùng quyền ngoại lệ theo thời hạn, phải có owner và cách kết thúc. Không giả định mọi role assignment đều tự hết hạn theo cách mong muốn; nếu cần quy trình thu hồi thủ công, ghi rõ và kiểm kết quả.

## 13. Phân tách quyền trong chuỗi lương–chi HR-07

### 13.1. Quyền đúng phải cho quy trình hợp lệ chạy được

Nhóm lương cần đọc công đã duyệt, người duyệt cần kiểm kết quả, kế toán cần ghi sổ và người có ủy quyền cần duyệt chi. Chặn mọi người không phải một thiết kế đạt.

Các điểm kiểm nghiệp vụ được giao:

- L-07 ghi chi phí 9.700.000 VND: CC-A 4.400.000 và CC-B 5.300.000.
- ADV-07 đã chi 1.000.000 ngày 10/07; OFF-07 cấn trừ làm tạm ứng về 0.
- Sau cấn trừ, lương phải trả 8.700.000; CHI-07 có một dòng NV-07.
- Biên nhận tệp chưa đủ tất toán; phải đối chiếu BK-07 ngày 03/08.
- RET-07/CHI-RET-07 bổ sung 150.000 một lần; BK-RET-07 ngày 07/08.
- Sau 07/08, lương phải trả và tạm ứng đều 0.
- Tổng hai tệp lương 8.850.000; cộng tạm ứng đã chi, tiền ra 9.850.000.

Không tính lương thường kỳ tháng 8 hoặc thêm lương trong nhánh TV-07. Người chỉ được đếm người không vì vậy cần truy cập các amounts cá nhân này.

### 13.2. Ma trận xung đột

| Actor | Được làm trong phạm vi | Phần phải từ chối hoặc giữ độc lập |
|---|---|---|
| PAY-LAP | Lập từ đầu vào đã duyệt | Duyệt bảng hoặc phát hành lệnh chi |
| PAY-DUYET | Kiểm tra/phê duyệt bảng | Tự vượt nhiệm vụ để hoàn tất mọi bước |
| Kế toán | Ghi sổ và đối chiếu | Tự xác nhận công thay QL hoặc duyệt chi ngoài ủy quyền |
| Thủ quỹ | Lập tệp từ nguồn đủ điều kiện | Tự duyệt tệp mình lập |
| Người được ủy quyền | Kiểm và duyệt chi độc lập | Dùng ACK làm bằng chứng phải trả đã tất toán |
| Nhóm lương hồi tố | Đọc OT-07 đã duyệt, lập delta | Sửa trực tiếp L-07 hoặc tạo lại cùng delta |

Một actor có thể vô tình nhận các roles qua nhiều nguồn. Kiểm identity và effective permissions, không chỉ từng role riêng lẻ.

### 13.3. Quyền không thay đối chiếu ngân hàng

Người có quyền lập/duyệt tệp vẫn cần bank outcome. ACK không chứng minh BK-07 hoặc BK-RET-07 thành công. Không cho một user tự sửa payable để tất toán sau upload mà thiếu bằng chứng ngân hàng theo dữ kiện.

Phát lại thông báo BK-RET-07 không tạo payment hay chi phí thứ hai. Authorization giới hạn ai được làm; duplicate control cần keys, reference và trạng thái của ứng dụng thanh toán/kế toán. RBP restriction không thay idempotency của luồng.

## 14. Nhánh Fiori INC-07: thấy app nhưng thiếu phạm vi B

### 14.1. Dữ kiện riêng của nhánh

Sau điều chuyển, U-07 vẫn thấy ứng dụng nhưng thao tác B bị từ chối lúc **08:10 ngày 16/07**. Phiếu **INC-07** cho thấy vai trò mới thiếu phạm vi B.

Sau khi được duyệt và chỉnh đúng scope, thử lại lúc **09:00 bằng phiên mới**:

- Yêu cầu B thành công.
- Yêu cầu A vẫn bị từ chối.
- Đính kèm cả kết quả trước và sau trước khi kết luận xử lý xong.

Nhánh này không phải bằng chứng SuccessFactors RBP tự điều khiển backend authorization của ứng dụng Fiori đó.

### 14.2. Ba lớp cần tách

1. Đăng nhập được.
2. Thấy hoặc mở ứng dụng.
3. Được thực hiện hành động cụ thể trên phạm vi B.

Tile xuất hiện không chứng minh organizational authorization đã đủ. SSO thành công cũng không làm role ở hệ thống đích tự có phạm vi cần thiết.

### 14.3. Phối hợp Functional và Operations

Functional xác nhận nghiệp vụ B phải được phép từ mốc điều chuyển, ghi transaction/input và expected result. Operations/security xác định role/scope đích còn thiếu, thực hiện thay đổi đã duyệt và cung cấp bằng chứng.

Cùng kiểm positive B và negative A. Không cấp mọi đơn vị hoặc role quản trị rộng để làm lỗi 08:10 biến mất. Nếu sau 09:00 cả A và B đều thành công, nhánh chưa đạt.

INC-07 cần user, app/action, thời gian, scope tổ chức, reference và result. Không chỉ ghi “không vào được SAP” khi user thực ra vẫn mở được app.

## 15. Nhánh TV-07: quyền sau kết thúc hợp đồng

### 15.1. Phạm vi thử

**TV-07** có hiệu lực từ **00:00 ngày 01/09**. Thử riêng trên bản sao, không tính thêm lương. Không cộng nhánh này vào các bảng lương hoặc hồi tố.

Kỳ vọng:

- U-07 không đăng nhập hoặc thực hiện giao dịch sau nghỉ việc.
- Chỉ người có quyền lưu trữ được tra lịch sử theo phạm vi.
- Lịch sử A/B và chứng từ được giữ theo quy trình; không xóa để chặn user.

### 15.2. Chặn giao dịch không đồng nghĩa xóa hồ sơ

Phối hợp trạng thái employment/account, identity/login, session/token và quyền từng ứng dụng trong scope. Termination record đúng không tự chứng minh mọi hệ thống đích đã thu hồi.

Thử login U-07 và các giao dịch đích theo kênh được phép. Kiểm người lưu trữ đọc đúng lịch sử, đồng thời không sửa/xuất dữ liệu ngoài quyền. Không bật lại U-07 chỉ để HR đọc được hồ sơ cũ.

### 15.3. Quyền lưu trữ có phạm vi riêng

Người lưu trữ có thể cần View History hoặc report phù hợp, nhưng không tự cần Correct/Delete hay bank details. Ghi rõ thời gian, object, field, population và export nếu có.

Nếu công cụ phân tích quyền không hỗ trợ inactive target trong cùng một cách, dùng phương tiện phù hợp và phép thử thực. Không suy target không tìm thấy trong một tool nghĩa là quyền lưu trữ không tồn tại.

## 16. Quyền báo cáo BI: số người tổng hợp không mở lương cá nhân

### 16.1. Dữ liệu đếm được giao

HR-07 bổ sung 9 nhân viên nền ở A và 7 ở B, không thay đổi trong kỳ. Họ chỉ tham gia phép đếm, không nằm trong payroll thử.

| As-of date | A | B | Tổng người khác nhau |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 | 9 | 8 | 17 |
| 31/07 | 9 | 8 | 17 |
| Sau TV-07 hiệu lực, nhánh riêng | 9 | 7 | 16 |

Sau TV-07, B giảm một vì NV-07 rời phạm vi; các nhân viên nền không đổi. Không cộng hai bản ghi NV-07/A và NV-07/B thành hai người. Nếu report chọn toàn kỳ, cần quy tắc distinct person/as-of rõ, không cộng snapshots các ngày thành headcount.

### 16.2. Kỳ vọng theo tài khoản

| Tài khoản | Được thấy | Phải từ chối |
|---|---|---|
| BI-A | Số người tổng hợp của A | B, lương cá nhân qua chi tiết hoặc xuất tệp |
| BI-AB | Số người tổng hợp của cả hai đơn vị | Lương cá nhân qua chi tiết hoặc xuất tệp |
| BI-0 | Không có dữ liệu | Truy cập dữ liệu A/B hoặc lương qua đường khác |

BI-A không thấy B không có nghĩa B bằng0. Report cần phản ánh hạn chế quyền theo hành vi được thiết kế, không đánh tráo số bị ẩn thành số kinh doanh không có người.

Tất cả ba accounts phải không xem lương cá nhân qua drilldown, export hoặc nguồn report khác có thể truy cập trong scope. Chỉ ẩn cột salary trong một report không đủ nếu người dùng có thể thêm field, mở detail, export dataset hoặc chạy một report rộng khác.

### 16.3. Report permission không đồng nghĩa field security tự đủ

Mỗi loại reporting có ngữ nghĩa quyền khác nhau: quyền chạy/chia sẻ report, row target, field/cell permission, schema access, scheduled/export và các quyền mở rộng. Cần đọc đúng sản phẩm/release.

SAP có các permissions riêng cho Story Reports, trong đó có quyền truy cập toàn bộ organizational data bao gồm thông tin nhạy cảm. Quyền này không phù hợp với accounts HR-07 chỉ được số người tổng hợp theo phạm vi. [SAP – List of Role-Based Permissions](https://help.sap.com/docs/SAP_SUCCESSFACTORS_PLATFORM/dad69084edb947e98ebede671ecd26f0/d77b76e71cf54201a4049906b9d8145a.html?locale=en-US&state=PRODUCTION&version=2611).

Một báo cáo audit quản trị có thể có quy tắc bảo vệ khác báo cáo nghiệp vụ. SAP mô tả Person and Employment Audit report không dùng như headcount report và có hành vi field/cell permissions cần hiểu riêng. Không cấp report audit để giải quyết nhu cầu BI-A đếm người. [SAP KBA 2080162 – Ad-Hoc Report Types and Permissions](https://userapps.support.sap.com/sap/support/knowledge/E/2080162).

### 16.4. Ma trận thử report

Với mỗi account BI:

1. Chạy đúng report/as-of15/07,16/07,31/07.
2. Kiểm population thật trả về và total phù hợp, không chỉ giao diện bộ lọc.
3. Thử chọn B hoặc nguồn dữ liệu ngoài scope nếu giao diện cho phép.
4. Thử mở detail tới cá nhân và các field salary.
5. Thử export/download/scheduled output thuộc scope, kiểm cả row lẫn field.
6. Thử nguồn/report khác đã được cấp để phát hiện role rộng còn sót.
7. Ở nhánh TV-07, kiểm total16 sau hiệu lực với người có phạm vi phù hợp.

Phải thử bằng đúng account BI-A/BI-AB/BI-0 hoặc cơ chế impersonation được phép và hiểu giới hạn. Không chạy bằng admin rồi thêm filterA thủ công làm bằng chứng row security của BI-A.

## 17. Quy trình triển khai thiết kế quyền

### Bước 1 — Chốt nhiệm vụ và chủ sở hữu

Đọc quy trình nghiệp vụ và định nghĩa các actors, actions, target data, ngày trách nhiệm, quyền xem/sửa/duyệt/xuất và các việc phải từ chối. Nêu các ứng dụng tham gia để không dồn tất cả vào RBP.

Đối với HR-07, chốt rõ U-07, QL-A/QL-B, HR, PAY-LAP/PAY-DUYET, kế toán, thủ quỹ, người duyệt chi, archive và BI accounts. Nếu tên actor là người hay nhóm, tài liệu triển khai phải giữ mapping thật; bài không tự gán một user chuẩn SAP cho các nhãn đó.

### Bước 2 — Kiểm dữ liệu điều khiển scope

Đối chiếu NV-07, U-07, NS01, hai khoảng A/B, CC-A/CC-B và người duyệt công. Kiểm sự khác nhau giữa data source cho grouping, reporting relationship và time responsibility.

Nếu CC-B thiếu ở đích, xử lý MAP-07 theo nhánh dữ liệu, không thay permission scope để bỏ qua lỗi.

### Bước 3 — Thiết kế role có quyền tối thiểu đủ nhiệm vụ

Chọn từng permission/function/field theo trách nhiệm. Tách đọc hiện tại/lịch sử, insert/correct/delete, import/export, admin và approve. Kiểm các quyền không target hoặc quyền cấp toàn cục.

Không viết role “Time A” có cả payroll approval để giảm số roles. Cũng không tạo một role cho từng user nếu nhiệm vụ giống nhau và khác biệt chỉ ở target assignment; thiết kế cần vừa kiểm được vừa bảo trì được.

### Bước 4 — Thiết kế groups và assignments

Xác định granted groups, target groups/relationships, AND/OR/exclusions, source fields và owner. Với nhóm tĩnh, có quy trình thu hồi; với nhóm động, có bằng chứng cập nhật theo mốc.

Không chỉ ghi tên groups. Mỗi assignment cần biết nó cấp permission nào cho actor nào trên targets nào. Kiểm tất cả assignments của actor khi tìm quyền cũ.

### Bước 5 — Kiểm workflow và phân tách nhiệm vụ

Map approver/responsibility theo chức năng. Chặn tự duyệt theo policy và khả năng của hệ thống; không dùng CC notification thay approval.

Kiểm user có thể nhận các quyền xung đột từ nhiều roles khác nhau. Nếu PAY-LAP còn role cũ duyệt chi, việc role lập lương mới không có approve vẫn chưa đủ đạt.

### Bước 6 — Triển khai thay đổi có dấu vết

Ghi yêu cầu, phê duyệt, role/group/assignment trước–sau, người thực hiện và thời gian. Thử trên môi trường/bản sao phù hợp trước thay đổi diện rộng.

Không sửa bằng quyền Everyone hoặc clone admin khi thiếu một quyềnB. Nếu cần một ngoại lệ, ghi mục đích, target, thời hạn và cách thu hồi; không để ngoại lệ trở thành role thường trực không owner.

### Bước 7 — Đọc quyền thực và thử bằng phiên mới

Dùng công cụ hỗ trợ release để giải thích nguồn role/group/target. Kiểm membership và permission propagation theo trạng thái thực tế. Thử lại bằng phiên mới theo HR-07, lưu positive/negative results.

Không dừng ở “role saved”. Không lặp thêm quyền khác khi chưa xác định vì sao quyền dự kiến chưa có.

### Bước 8 — Nghiệm thu nghiệp vụ và ranh giới ứng dụng

Xác nhận A/B đúng mốc, hồi tố không mở lại current write, payroll separation giữ được, reports không lộ salary và branchTV-07 chặn U-07.

Đối chiếu các outcomes lương/chi cần thiết với dữ liệu đã giao. Không mở rộng kết luận sang mọi ứng dụng khi mới thử EC; cũng không báo quyền đã đúng nếu giao dịchB vẫn bị từ chối dù report HR nhìn đúng.

## 18. Bộ phép thử tối thiểu cho HR-07

| Case gợi ý | Actor/target | Thời điểm | Expected result |
|---|---|---|---|
| RBP-07-01 | U-07, yêu cầuA của mình | 15/07 | Cho phép |
| RBP-07-02 | U-07, yêu cầuB | 15/07 | Từ chối |
| RBP-07-03 | U-07 tự duyệt công | 15/07 hoặc16/07 | Từ chối |
| RBP-07-04 | U-07 xem lương người khác | Các mốc trong scope | Từ chối |
| RBP-07-05 | U-07, yêu cầuB | Từ16/07 | Cho phép sau cấu hình/propagation đúng |
| RBP-07-06 | U-07, yêu cầuA | Từ16/07 | Từ chối |
| RBP-07-07 | QL-B duyệt phần côngB | Sau16/07, trước khóa theo dữ kiện | Cho phép đúng nhiệm vụ |
| RBP-07-08 | QL-A sửa hồ sơ hiện tạiNV-07 | Sau16/07 | Từ chối |
| RBP-07-09 | QL-A xác nhậnOT-07 ngày14/07 | 05/08 theo quy trình hồi tố | Cho phép nhiệm vụ lịch sử, không mở current write |
| RBP-07-10 | Nhóm lương đọcOT-07 đã duyệt | 06/08 | Cho phép; RET-07 chỉdelta150.000 |
| RBP-07-11 | Sửa trực tiếpL-07 | 06/08 | Từ chối |
| RBP-07-12 | PAY-LAP duyệt bảng/phát hành chi | Trong luồng | Từ chối |
| RBP-07-13 | User giữ nhầm roleA trên bản sao | Sau16/07 | Tái hiện lỗi, tìm nguồn, thu hồi và thử lại |
| RBP-07-14 | U-07 giao dịchB trên Fiori | 08:10 ngày16/07 | Từ chối do thiếuB theo INC-07 |
| RBP-07-15 | U-07 Fiori B/A bằng phiên mới | 09:00 ngày16/07 sau sửa đãduyệt | B thành công, A vẫn từ chối |
| RBP-07-16 | U-07 login/giao dịch | Từ01/09 trong nhánhTV-07 | Từ chối |
| RBP-07-17 | Archive user đọc lịch sử | NhánhTV-07 | Cho phép đúng scope, không mở sửa ngoài nhiệm vụ |
| RBP-07-18 | BI-A/BI-AB/BI-0 | Các as-of dates | Đúng population/count và không salary detail/export |

Các IDs RBP-07-xx là mã gợi ý của bài để tổ chức hồ sơ thử, không thay các mã nghiệp vụ TD-07/DC-07/MAP-07/OT-07/INC-07/TV-07. Không đổi dữ kiện nguồn cho phù hợp tên case.

Một case phải từ chối không được đánh PASS chỉ vì user không tìm thấy menu. Cần bằng chứng hành động và authorization/validation đúng lớp trong phạm vi được phép; nếu chỉ thử ẩn menu, ghi giới hạn đó.

## 19. Chẩn đoán khi kết quả ngoài kỳ vọng

| Hiện tượng | Cần kiểm | Hướng xử lý không phù hợp |
|---|---|---|
| U-07 còn ghi A sau 16/07 | Mọi role/group/assignment, static membership, app scope và session | Thêm role B rộng để “ghi đè” role A |
| QL-A còn sửa current NV-07 | Permission cụ thể, target và nguồn role khác | Chỉ bỏ View History hoặc ẩn field |
| QL-A không xác nhận được OT-07 | Task/workflow/time responsibility và phạm vi lịch sử | Cấp lại full current employee admin |
| QL-B không duyệt được B | Responsibility source, target, function và workflow | Cho quyền mọi đơn vị |
| EC profile đúng B nhưng app B từ chối | Authorization của app/backend, identity mapping, scope B | Kết luận RBP đã chứng minh mọi app đúng |
| Headcount 17 nhưng report có 18 rows | Distinct person và hai assignment records | Dùng role/filter để che lỗi đếm trùng |
| BI-A thấy salary qua export | Report/source/export và các roles khác | Chỉ ẩn cột salary ở một màn hình |
| PAY-LAP tự duyệt được | Effective roles và workflow/SoD liên ứng dụng | Nghiệm thu vì role mới riêng không có approve |
| CC-B chưa có | Master/mapping DC-07 và MAP-07 | Gán toàn tháng về CC-A |
| ACK có nhưng payable còn | Bank reference và BK-07/BK-RET-07 | Tự tất toán khi chưa có bank outcome |
| Tool không thấy role cũ nhưng transaction vẫn được | Session, nguồn khác, actual app authorization | Gán mọi lỗi cho cache mà thiếu bằng chứng |
| U-07 vẫn login sau TV-07 | Identity/account/session và các hệ thống đích | Xóa hồ sơ lịch sử để chặn |
| Quyền lịch sử quá rộng | View History/report scope và nguồn cấp | Coi archive đồng nghĩa all fields |

Một lỗi ngoài kỳ vọng cần được mô tả bằng actor, action, target, application và thời gian. Không gom tất cả thành “RBP chưa sync” trước khi xác định lớp gây lỗi.

## 20. Bằng chứng bàn giao

Một hồ sơ kiểm quyền nên có:

```text
Yêu cầu nghiệp vụ / case ID:
Nguồn quyết định: TD-07, DC-07 hoặc nhánh liên quan:
Application / kênh:
Actor / identity mapping:
Target employee hoặc object/transaction:
Hành động và field/data:
Ngày trách nhiệm / effective date / thời điểm thử / timezone:
Expected allow hoặc deny:
Role, group, assignment và nguồn cấp được xác định:
Cấu hình trước–sau và phê duyệt thay đổi:
Phiên thử / trạng thái refresh cần thiết:
Request hoặc log/reference:
Actual result:
Readback đủ phạm vi:
Positive và negative tests liên quan:
Giới hạn chưa kiểm:
Kết luận theo từng ứng dụng:
```

Với role A còn sót, cần bằng chứng tái hiện trước thu hồi, nguồn cấp gây quyền, thay đổi đã duyệt và kết quả A bị từ chối/B được phép trong phiên mới. Không chỉ bàn giao danh sách role sau sửa.

Với INC-07, giữ cặp kết quả 08:10 và 09:00 cùng negative test A. Với MAP-07, giữ block/unblock và xác nhận HR+kế toán. Với hồi tố, giữ quyền đọc OT-07, sự từ chối current write/locked L-07 và delta 150.000 về CC-A.

Giới hạn dữ liệu cá nhân và lương trong evidence theo nhiệm vụ. Không đưa toàn bộ export payroll vào hồ sơ BI-A chỉ để chứng minh tài khoản này không được xem payroll. Sử dụng test data HR-07 và kênh lưu hồ sơ được phép.

### 20.1. Cách ghi kết luận đạt

> Trong phạm vi HR-07 đã thử, U-07 được thao tác A ngày 15/07 và B từ 16/07; các thao tác ngoài đơn vị và tự duyệt bị từ chối. QL-A không sửa hồ sơ hiện tại NV-07 sau điều chuyển, nhưng được xác nhận OT-07 ngày 14/07 qua quy trình hồi tố. Nguồn cấp A còn sót trên bản sao đã được thu hồi; phiên mới cho B và chặn A. Quyền báo cáo, chi và termination chỉ được kết luận cho từng case có bằng chứng tương ứng.

Không dùng câu “RBP đã hoàn tất nên mọi hệ thống SAP đều đúng quyền”. Kết luận phải gắn permission, actor, target, thời điểm và ứng dụng thực đã kiểm.

## 21. Bài tập thực hành

Các bài dùng HR-07 ở phần liên quan. Bài logic nhóm có dữ kiện giả định riêng; không thay mã hoặc kết quả nghiệp vụ của ca nguồn. Tự giải trước khi xem mục 22.

### Bài 1 — Phân biệt thành phần

Đánh dấu đúng hoặc sai:

1. Permission role xác định tasks/actions; assignment xác định ai nhận và scope phù hợp.
2. Granted users và target population luôn là cùng một tập người.
3. Role hẹp không cấp salary tự phủ định mọi role rộng khác.
4. Target Self tự chặn mọi giao dịch A/B theo ngày điều chuyển.
5. QL-A là người duyệt công nên chắc chắn là line manager trong Job Information.
6. Quyền đọc lịch sử không tự là quyền Correct/Delete lịch sử.
7. SSO và tile Fiori hiện đủ chứng minh backend scope B.
8. Quyền workflow task lịch sử không tự cho phép sửa hồ sơ hiện tại.

### Bài 2 — Actor, permission và target

Yêu cầu: QL-B duyệt phần công B của NV-07 từ 16/07, chỉ đọc dữ liệu cần cho nhiệm vụ; không xem lương người khác hoặc sửa payroll.

Xác định granted actor/group, nhiệm vụ permission cần mapping, target/scope và những permissions không được cấp kèm. Vì sao không thể chỉ ghi “role Manager, target Department B” rồi nghiệm thu?

### Bài 3 — Logic nhóm động

Ví dụ độc lập: Pool 1 chọn Legal Entity=NS01 AND Unit=B. Pool 2 chọn Users={X1}. Exclusions={X2}. X1 thuộc NS02/A, X2 thuộc NS01/B, X3 thuộc NS01/B. Nhóm dùng OR giữa các pools rồi áp exclusions theo cấu hình này.

Ai được chọn trong ba users? Nếu X1 chỉ là ngoại lệ tạm thời, cần controls gì? Membership có chứng minh tất cả thành viên đã nhận một role không?

### Bài 4 — Quyền cũ từ nguồn khác

Sau 16/07, U-07 ra khỏi dynamic group A nhưng vẫn ở static group S-OLD cấp quyền ghi A. Role B đúng đã được cấp. Trên bản sao, yêu cầu A vẫn thành công.

Nêu nguyên nhân, nguồn cần thu hồi và các positive/negative outcomes phải thử lại. Có cần một role “Deny A” để ghi đè không?

### Bài 5 — OT-07 và quyền hồi tố

Ngày 06/08, một đề xuất muốn cấp lại quyền sửa toàn bộ Job/Compensation hiện tại NV-07 cho QL-A để xử lý OT-07.

Đánh giá đề xuất; nêu phạm vi hợp lệ của QL-A, HR, nhóm lương và cost center đúng cho 150.000. L-07 có được mở sửa trực tiếp không? Phát lại OT-07 có được tạo bảng và khoản chi thứ hai không?

### Bài 6 — MAP-07 và INC-07

Trong MAP-07, CC-B chưa có ở đích. Trong INC-07, U-07 thấy app nhưng B bị từ chối lúc 08:10.

Nêu nguồn sửa và bằng chứng cần riêng cho mỗi nhánh. Vì sao cấp role mọi đơn vị không phải cách xử lý đạt yêu cầu của cả hai nhánh?

### Bài 7 — Headcount và lương

Tính A/B/tổng tại 15/07, 16/07, 31/07 và sau TV-07. BI-A, BI-AB, BI-0 được xem gì? Nếu report đúng 17 người nhưng export có salary cá nhân, quyền có đạt không?

Vì sao không cộng NV-07/A và NV-07/B thành hai người trong báo cáo toàn kỳ?

### Bài 8 — Tách lập và duyệt

PAY-LAP có role lập lương mới không gồm approve, nhưng một assignment cũ vẫn cho phép duyệt bảng và phát hành lệnh chi. Test user tự duyệt được L-07 và tệp chi.

Có đạt chỉ vì role mới không có xung đột không? Nêu trình tự truy nguồn, thu hồi và thử lại, cùng điểm kiểm bank outcome phải giữ trong HR-07.

## 22. Đáp án để tự đối chiếu

### Đáp án bài 1

1. **Đúng.**
2. **Sai.** Granted users là actors; target là người/dữ liệu được truy cập trong các permissions hỗ trợ.
3. **Sai.** Phải kiểm mọi nguồn cấp; một role khác còn cho phép thì quyền có thể vẫn còn.
4. **Sai.** Cần cơ chế kiểm transaction, đơn vị và ngày của ứng dụng.
5. **Sai.** Dữ kiện chỉ nói người duyệt công, không tự là line manager.
6. **Đúng.**
7. **Sai.** Thấy app khác quyền thực hiện hành động B.
8. **Đúng.** Giới hạn đúng nhiệm vụ lịch sử.

### Đáp án bài 2

Granted actor là QL-B hoặc nhóm người được bổ nhiệm duyệt công B. Permission/function cần mapping tới quyền đọc và duyệt phần công cần thiết. Target employee/phạm vi giao dịch là NV-07 và phần B từ 16/07 theo mô hình ứng dụng được hỗ trợ.

Không cấp kèm Compensation write, payroll approval, payment release, salary của người khác hoặc HR admin rộng. “Manager/Department B” chưa xác định fields/actions, QL-B có thực là manager relationship không, ngày làm việc và authorization của phần công B. Phải thử hành động hợp lệ lẫn hành động phải bị chặn.

### Đáp án bài 3

X3 được chọn qua Pool 1. X1 được chọn qua Pool 2 dù không thuộc NS01/B. X2 đạt Pool 1 nhưng bị exclusion loại.

Ngoại lệ X1 cần mục đích, owner, phê duyệt, phạm vi, thời hạn và cách thu hồi/kiểm lại. Membership không tự chứng minh role đã được cấp; phải đọc assignment và quyền thực tế.

### Đáp án bài 4

Static group S-OLD vẫn cấp ghi A. Dynamic group A đã cập nhật không thu hồi nguồn cấp độc lập này. Xác định role/assignment và membership cũ, thu hồi đúng nguồn qua thay đổi được duyệt; rà các nguồn khác có cùng permission.

Thử bằng phiên mới: B thành công, A bị từ chối, self-service hợp lệ còn hoạt động và vẫn chặn tự duyệt/xem lương người khác. Không dùng role “Deny A” như một phủ định toàn cục của các quyền đã cấp qua role khác.

### Đáp án bài 5

Đề xuất mở rộng không đạt dữ kiện. QL-A chỉ xác nhận OT-07 ngày 14/07 thuộc A qua quy trình hồi tố. HR duyệt bổ sung; nhóm lương đọc phiếu đã duyệt và lập RET-07 chỉ ghi delta.

```text
2 giờ × 75.000 = 150.000 VND, thuộc CC-A
```

Không mở sửa trực tiếp L-07 đã khóa. Phát lại OT-07 không sinh bảng, chi phí hay khoản chi thứ hai. Không cấp lại current write cho QL-A hoặc chuyển delta sang CC-B theo đơn vị hiện tại.

### Đáp án bài 6

MAP-07 cần xử lý master/mapping CC-B, giữ block chốt NV-07, đồng bộ CC-B, gửi bù DC-07, đọc lại hai khoảng và chỉ bỏ chặn sau HR cùng kế toán ký xác nhận.

INC-07 cần sửa role/scope B đúng ứng dụng Fiori/backend qua thay đổi được duyệt. Giữ kết quả 08:10; thử lại 09:00 bằng phiên mới với B thành công và A vẫn bị từ chối.

Quyền mọi đơn vị không tạo CC-B, đồng thời phá điều kiện A phải bị từ chối. Dữ liệu mapping và authorization là hai lớp riêng.

### Đáp án bài 7

| Mốc | A | B | Tổng |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 | 9 | 8 | 17 |
| 31/07 | 9 | 8 | 17 |
| Sau TV-07 | 9 | 7 | 16 |

BI-A chỉ xem số người tổng hợp A; BI-AB xem cả A/B; BI-0 không có dữ liệu. Cả ba không được xem salary qua chi tiết hoặc export. Count đúng mà export lộ salary vẫn **FAIL**.

Hai assignments là các khoảng phân công của cùng NV-07, không phải hai người. Report phải dùng as-of/distinct identity phù hợp, không cộng snapshots hoặc records hiệu lực như headcount độc lập.

### Đáp án bài 8

Không đạt. Role mới đúng không loại bỏ nguồn cấp cũ; actor vẫn có xung đột thực tế.

Truy actor, permission và target qua mọi role/group/assignment, xác định nguồn cũ, thu hồi bằng thay đổi được duyệt rồi thử bằng phiên mới. PAY-LAP vẫn lập được từ input approved nhưng không duyệt bảng hoặc phát hành lệnh chi; các actors độc lập thực hiện được bước được giao.

Giữ kiểm soát biên nhận tệp chưa đủ tất toán. Cần BK-07 ngày 03/08 và BK-RET-07 ngày 07/08 theo dữ kiện. Phát lại thông báo không tạo chi phí hoặc payment mới.

## 23. Câu hỏi chốt trước khi nghiệm thu

Một thiết kế quyền đạt phải giải thích được nguồn cấp cho từng actor, hành động và target, đồng thời chỉ ra quyền cũ hoặc quyền ngoài nhiệm vụ đã được thu hồi ở đâu. Điều chuyển có hiệu lực theo ngày không tự bảo đảm mọi nhóm, phiên và hệ thống đích đã đổi quyền đúng.

Với HR-07, bằng chứng cần nối hai khoảng phân công đến quyền A/B, nhiệm vụ hồi tố OT-07, phân tách lương–chi và quyền báo cáo theo tài khoản. Mỗi ứng dụng được kết luận bằng phép thử trong phạm vi thực tế; quyền xem hồ sơ HR không thay bằng chứng cho quyền ghi nghiệp vụ, trả lương hoặc xuất dữ liệu.
