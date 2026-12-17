# Kiểm tra người duyệt thay thế và lịch sử xử lý khi flexible workflow không tìm thấy người nhận

Một PO đang “In Approval” nhưng không xuất hiện trong My Inbox có thể do không chọn được workflow, không xác định được người duyệt, người duyệt bị loại, task đã bị claim, bộ lọc inbox hoặc quyền truy cập. Gán một người thay thế không tự giải quyết mọi nguyên nhân đó.

Mục tiêu của bài là **tìm đúng điểm mất người nhận, khôi phục quy trình bằng hành động được hỗ trợ, rồi chứng minh ai đã xử lý thay ai trên đúng nội dung PO**. Người học cần nối workflow definition, dữ liệu tổ chức, user, work item và business document; không chỉ tìm một tài khoản có nút Approve.

Bài nằm trong SAP Functional, phần mua hàng: kiểm cấu hình phê duyệt và đối chiếu trạng thái nghiệp vụ với lịch sử xử lý. Không suy rằng workflow completed tự chứng minh hàng đã nhận, hóa đơn đã ghi hoặc tiền đã trả. Các bước logistics và kế toán có chứng từ riêng.

Case F15 là dữ liệu giả lập tự chứa, không đại diện tenant đã được thực thi. Tên role, user, workflow và work item trong ví dụ là nhãn tham chiếu; phải map vào môi trường thử. Không cần gửi thông báo cho người thật hoặc thay production configuration để làm bài.

## 1. Phân biệt ba tình huống trước khi chọn cách xử lý

### 1.1. Không có workflow, không có agent, không thấy task

| Tình huống | Câu hỏi đầu tiên | Hướng kiểm |
|---|---|---|
| PO chờ duyệt nhưng chưa có workflow phù hợp | Scenario/start conditions/order có chọn được definition không? | Activation, validity, điều kiện khởi động và fallback |
| Có workflow nhưng một bước không xác định được approver | Rule trả gì; các ứng viên có bị loại không? | Agent determination, dữ liệu tổ chức, exclusions |
| Đã có approver/work item nhưng người dùng không thấy | Ai đang nhận/claim; user nào đăng nhập; filter/quyền ra sao? | Runtime agent, inbox, substitution, authorization |

Không dùng “không thấy trong inbox” làm chẩn đoán cuối cùng. Đây là triệu chứng phía người dùng; cần đọc runtime trước khi sửa.

Một email không tới hộp thư cũng chưa chứng minh không có work item. Email address, mail transmission và workflow routing là các đường kiểm khác nhau.

### 1.2. Người duyệt chính và người thực hiện thực tế

Dùng các khái niệm sau trong bài:

- **Người duyệt theo rule:** người được xác định từ role, team, user-based assignment hoặc logic của bước.
- **Người thay thế:** người được chỉ định xử lý trong phạm vi substitution hợp lệ.
- **Người nhận sau forwarding:** người nhận một task được chuyển tiếp bằng chức năng hỗ trợ.
- **Actual processor:** tài khoản thực sự hoàn tất action trên work item.
- **Workflow administrator:** người chẩn đoán/khôi phục theo quyền; không tự trở thành người có thẩm quyền duyệt nghiệp vụ.

Các danh tính có thể khác nhau. Audit cần giữ quan hệ giữa chúng, thay vì đổi tất cả thành tên approver chính.

### 1.3. Substitution không tạo ra người duyệt từ một rule rỗng

Giả sử bước dùng “Manager of Workflow Initiator”, nhưng quan hệ manager của initiator chưa được duy trì:

~~~text
Rule: manager của BUY-F15.
Kết quả agent determination: không có người.
Substitution đang có: MGR-F15 -> SUB-F15.
~~~

Rule chưa trả MGR-F15 nên không thể mặc định task đã thuộc MGR-F15 để substitution chuyển sang SUB-F15. Phải sửa nguyên nhân xác định agent, hoặc dùng một cơ chế fallback/administrative recovery được thiết kế và được hỗ trợ.

Ngược lại, nếu rule đã trả MGR-F15 nhưng người đó nghỉ phép, substitution mới là hướng kiểm phù hợp. Đổi master manager chỉ để né một đợt nghỉ phép có thể làm sai mô hình tổ chức và các luồng khác.

## 2. Chuỗi kiểm soát từ PO đến decision

### 2.1. Các lớp cần đối chiếu

~~~mermaid
flowchart LR
    A["PO và nội dung cần duyệt"] --> B["Workflow được chọn"]
    B --> C["Bước áp dụng"]
    C --> D["Agent determination"]
    D --> E["Lọc / loại trừ agent"]
    E --> F["Work item và người nhận"]
    F --> G["Inbox / substitution / forwarding"]
    G --> H["Actual processor và decision"]
    H --> I["Trạng thái PO sau xử lý"]
~~~

Một lớp đạt không chứng minh các lớp sau đạt. Ví dụ, rule trả được user không có nghĩa user mở được PO; người thay thế nhìn thấy task không có nghĩa đã approve; task completed không có nghĩa PO update thành công nếu có lỗi ở bước sau.

### 2.2. Các nguồn recipient cần kiểm đúng loại

| Cách chọn | Dữ liệu đầu vào cần xác minh |
|---|---|
| User-based | Đúng user ID, account hợp lệ, phạm vi quyền phù hợp |
| Manager-based | Initiator/employee và quan hệ manager theo scenario |
| Người chịu trách nhiệm cost object | Cost center/project/WBS và field responsible được rule dùng |
| Team/responsibility | Team type, status, responsibility values, member/function và hiệu lực |
| Custom agent determination | Đúng business object/filter, input, logic đang dùng và output user IDs |

Không sửa team khi bước thực tế dùng user-based assignment; không sửa manager hierarchy khi bước dùng cost center responsible.

Với manager-based rules, SAP yêu cầu quan hệ employee–manager được duy trì để tìm đúng approver. Với team recipients, function được chọn ở workflow phải khớp cấu hình responsibility management. [Setting up Configuration for Workflows — SAP Learning](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/setting-up-configuration-for-workflows_ccda4a49-7250-4659-a985-32a357b98596).

### 2.3. Không suy khả năng team chỉ từ field có trên màn hình

Một app team có thể cho duy trì nhiều responsibility attributes, nhưng agent determination của một scenario không nhất thiết dùng hết tất cả. Kiểm tài liệu và behavior đúng release.

Ví dụ, KBA của Public Cloud mô tả việc PO workflow không lọc một số item-level attributes như plant/material theo cách người dùng kỳ vọng trong phạm vi được nêu. Không sao chép cấu hình “team theo plant” rồi kết luận chắc chắn routing sẽ theo plant. [KBA 3439512 — Approver Assigned in Manage Teams and Responsibility is not working as Expected](https://userapps.support.sap.com/sap/support/knowledge/en/3439512).

KBA là dấu hiệu cần kiểm specificity, không phải kết luận vĩnh viễn rằng mọi sản phẩm và release đều có cùng giới hạn. Khi cần routing theo item data, chọn cơ chế được hỗ trợ và chốt expected rõ.

### 2.4. Có ứng viên nhưng sau lọc không còn ai

Rule có thể trả initiator, nhưng bước có exclusion creator. Kết quả sau loại trừ có thể là rỗng. Đây khác lỗi “không tìm thấy manager” dù triệu chứng cuối đều là không có người nhận.

SAP có KBA mô tả lỗi khi approver đồng thời là PO creator và bị exclusion loại. [KBA 3625737 — Approvers determined are restricted agents and have been excluded](https://userapps.support.sap.com/sap/support/knowledge/en/3625737).

Bằng chứng cần giữ:

~~~text
Ứng viên trước lọc, nếu công cụ/trace cho xem:
Quy tắc loại trừ áp dụng:
Tập người nhận sau lọc:
Message/runtime status:
PO creator / workflow initiator / actual candidate:
~~~

Không bỏ exclusion chỉ để làm workflow đi tiếp nếu policy yêu cầu phân tách nhiệm vụ. Phải xác định một người có thẩm quyền khác hoặc sửa thiết kế rule theo quyết định nghiệp vụ.

## 3. Workflow definition, step và runtime là ba đối tượng khác nhau

### 3.1. Workflow đúng tên chưa đủ

Trước khi phân tích substitution, ghi:

- Product/deployment/release.
- Local PO hay đối tượng central procurement khác.
- Scenario và definition/version đang chạy.
- Thứ tự workflow, start conditions và validity.
- Step đang lỗi; approval hay review.
- Step conditions, mandatory/optional, one/all recipient behavior.
- Recipient rule và exclusions.
- Runtime instance và work item liên quan.
- PO number và nội dung/amount tại thời điểm khởi động.

Không dùng tài liệu PR, supplier invoice hoặc purchase contract làm căn cứ trực tiếp cho mọi hành vi PO. Scenario khác có thể có rule, exception và app khác.

### 3.2. Definition mới không tự chứng minh instance cũ đã đổi

Sau khi sửa/copy/activate một workflow definition, phải kiểm instance đang lỗi dùng definition nào và hành động recovery có đọc lại phần nào. Không nhìn definition mới rồi ghi rằng task cũ chắc chắn đã chuyển người nhận.

Khi chỉ sửa dữ liệu tổ chức như manager relationship hoặc team member, cần đọc runtime sau khi execute/resume để biết rule có được đánh giá lại và trả đúng người không.

Nếu cần một workflow mới cho thay đổi thiết kế, ghi rõ sự liên hệ:

~~~text
Definition cũ / instance cũ:
Lỗi và bằng chứng trước:
Thay đổi được duyệt:
Definition mới:
Cách xử lý instance cũ:
Instance mới nếu có:
Decision cũ giữ lại ở đâu:
~~~

Không xóa dấu vết instance lỗi khỏi hồ sơ để tạo cảm giác PO đã đi thẳng.

### 3.3. Optional không phải người duyệt thay thế

Trong phạm vi PO workflow được SAP mô tả, optional step có thể bị skip khi không xác định được approver; nếu bước cuối bị skip, PO có thể tự approved. Tương tự, không có step áp dụng có thể dẫn đến tự duyệt. [Manage Workflows for Purchase Orders — SAP S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/46c9e5b6ba7a4feeb920ca1cbad68c73.html).

Vì vậy, chuyển bước bắt buộc thành optional để hết error là **thay đổi policy**, không phải một thao tác thay người duyệt. Case F15 yêu cầu các bước áp dụng là mandatory; không chấp nhận việc bỏ qua bước finance vì thiếu người.

Khi tenant có behavior khác do release/scenario, giữ actual và đánh giá theo yêu cầu đã chốt. Không bịa một exception handling chung cho mọi workflow.

### 3.4. Fallback workflow và fallback approver khác nhau

Fallback workflow dùng khi lựa chọn workflow không tìm được định nghĩa phù hợp theo thiết kế. Fallback approver là cách xử lý khi một bước cần người nhưng rule không cho người hợp lệ. Hai thời điểm khác nhau.

Không giả định workflow tự nhảy sang automatic release ở cuối danh sách chỉ vì một step của workflow đã chọn không có agent.

Nếu dùng cơ chế fallback approver riêng:

- Điều kiện kích hoạt phải rõ.
- Người được chọn phải có thẩm quyền và quyền phù hợp.
- Không tự chọn buyer hoặc technical administrator.
- Giữ lý do, source rule failure và routing outcome.
- Kiểm exclusions và self-approval.
- Kiểm đã có task cũ/decision trước đó để tránh song song hai đường xử lý.

Đây là yêu cầu thiết kế lab khi mở rộng, không khẳng định SAP luôn có một field “fallback approver” cho mọi scenario.

## 4. Planned và unplanned substitution

### 4.1. Hành vi nền cần kiểm

Trong My Inbox của Public Cloud được tham chiếu, planned substitution có khoảng ngày và tự bật/tắt theo thời hạn. Unplanned substitution cần người được chỉ định chủ động nhận xử lý. Task đã được substitute claim trước ngày kết thúc có thể vẫn ở inbox của người đó sau khi rule hết hạn. [Create and Manage Substitution Rules — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/2c950e3d77504dd2a5dde48cdd4d43c4.html).

Do đó, test hết hạn phải tách task mới với task đã claim. Không đặt expected rằng tất cả task biến mất ngay khi tới end date.

Các màn hình/profile/task group và cách quản lý bởi administrator có thể khác release hoặc triển khai. Dùng app được hỗ trợ của môi trường; không tự gọi API hoặc sửa backend table để tạo rule.

### 4.2. Checklist rule thay thế

| Field/điều kiện | Cần ghi |
|---|---|
| Người được thay | User chính xác, không chỉ tên hiển thị |
| Người thay | User chính xác và danh tính dùng đăng nhập |
| Loại | Planned hoặc unplanned |
| Thời gian | Start/end, timezone và thời điểm kiểm |
| Profile/phạm vi task | Bao gồm PO approval cần kiểm hay không |
| Activation/takeover | Đã active theo loại rule chưa |
| Task trước đó | Ready/claimed/completed/forwarded ở đâu |
| Account và quyền | Truy cập inbox, mở object và action được phép |
| Policy | Ai được phép chỉ định, scope amount/organization |
| Audit | Actor tạo/sửa rule, ngày giờ và reference nếu công cụ cung cấp |

Không chọn “all tasks” chỉ vì tiện nếu yêu cầu là một nhóm approval nhất định. Profile rộng cần được đánh giá bằng ca âm để không nhận nhầm các task ngoài phạm vi được giao.

### 4.3. Người thay thế không tự nhận mọi quyền giao dịch

Substitution áp dụng cho workflow tasks trong scope; không có nghĩa người thay trở thành chủ PO, được sửa mọi PO, post GR, invoice hoặc payment.

SAP có KBA phân biệt workflow substitution với quyền thao tác self-service transactional apps trong Public Cloud. [KBA 3718235 — Substitutes unable to Post Goods Receipt in Confirm Receipt of Goods – New](https://userapps.support.sap.com/sap/support/knowledge/en/3718235).

Đối với bài này, kiểm tối thiểu người thay có thể mở nội dung cần quyết định và thực hiện action approval được giao. Những quyền khác phải dựa trên role/authorization riêng, không dựa trên việc đã thấy task.

Không đăng nhập bằng tài khoản của approver vắng mặt. Actual processor phải là account của người thay; audit cần phản ánh điều đó.

### 4.4. Planned: ba cửa sổ thời gian

Thiết kế ca planned thành ba thời điểm:

1. Trước start: task thử không tự thuộc scope substitution chưa hiệu lực.
2. Trong khoảng: người thay nhận được task thuộc profile đúng và xử lý theo policy.
3. Sau end: task mới không tiếp tục được đưa vào do rule đã hết hạn; task đã claim được kiểm riêng.

Nếu app chỉ hiển thị ngày, chốt timezone và điều kiện biên theo behavior được hỗ trợ; không tự giả định ngày bắt đầu là 00:00 UTC khi tenant hiển thị theo local time.

Ghi timestamp từ hệ thống và timezone của người dùng để giải thích khác biệt. Một ảnh ngày 12/08 thiếu giờ/timezone có thể chưa đủ kết luận rule đã hết hạn tại thời điểm action.

### 4.5. Unplanned: được chỉ định chưa chắc đã takeover

Dùng hai checkpoint:

~~~text
U0: Có rule nominee, chưa takeover/activate.
U1: Người thay đã nhận xử lý theo chức năng hỗ trợ.
~~~

Ở U0, không thấy task có thể là đúng. Ở U1, kiểm task thuộc scope, đọc object, claim/decision và actual processor. Khi stop receiving/deactivate, kiểm task mới và task đang giữ riêng.

Không mở một planned rule mới để làm ca unplanned đạt nếu mục tiêu đang kiểm takeover. Thay loại rule là thay preconditions của test.

### 4.6. Chuỗi thay thế và rule chồng nhau

Nếu MGR-A có substitute B, B có substitute C, không mặc định C sẽ nhận task của A. Chaining/transitive substitution phụ thuộc khả năng và cấu hình; phải kiểm rõ hoặc để ngoài scope.

Nếu có hai substitutes cùng hiệu lực:

- Ghi cả hai rules và task scope.
- Kiểm policy có cho phép cả hai không.
- Kiểm claim/decision và tránh hai kết quả mâu thuẫn.
- Không đếm hai bản nhìn thấy của cùng task thành hai approval độc lập.

Một người vừa là approver trực tiếp của bước finance vừa là substitute của manager có thể tạo xung đột phân tách nhiệm vụ. Case phải nêu policy rõ; hệ thống không tự bảo đảm mọi yêu cầu “hai người khác nhau” chỉ vì cấu hình có hai steps.

## 5. Forward, claim và substitution không dùng thay tên nhau

### 5.1. Tác động khác nhau

| Chức năng | Mục đích | Bằng chứng cần giữ |
|---|---|---|
| Substitution | Xử lý task thay một người trong phạm vi rule | Người được thay, người thay, rule/hiệu lực, actual processor |
| Forward | Chuyển task cụ thể sang người khác theo quyền | Người chuyển, người nhận, thời điểm, work item/source |
| Claim | Một người nhận xử lý task hiện có | Processor giữ task và trạng thái trước/sau |
| Release/unclaim nếu hỗ trợ | Trả task về khả năng xử lý được thiết kế | Actor, trạng thái và visibility sau |
| Suspend | Hoãn/ẩn task tới thời điểm xác định | Thời hạn và trạng thái; chưa phải approve |
| Approve/reject | Quyết định nghiệp vụ | Actor thật, action, comment, thời điểm, object snapshot |

SAP liệt kê các action My Inbox như claim, forward, suspend và Show Log; action thực tế còn phụ thuộc task type/quyền. [Flexible Workflow — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/10e7e36908184328aab7d5007d9ecb13.html).

Không viết trong report “đã substitute” khi administrator thực tế forward một work item. Đó là hai control paths khác nhau, cần trace khác nhau.

### 5.2. Không có recipient trong hộp thoại forward là lỗi khác

Một thông báo không tìm thấy người khi tìm target forward có thể liên quan people search/service/allowed recipients. Nó không chứng minh agent determination của step ban đầu đã rỗng.

Giữ source task và message context:

~~~text
Lỗi khi tạo work item hay khi mở hộp thoại Forward?
Task ban đầu có người nhận nào?
Search term, target và thời điểm?
Backend/app có trả lỗi kỹ thuật gì?
~~~

Không sửa start conditions hoặc manager hierarchy chỉ vì people picker của forward không tìm được một user.

### 5.3. Hai người cùng mở một task

Nếu approver và substitute cùng nhìn thấy task, visibility không đồng nghĩa cả hai cùng cần quyết định. Kiểm:

- Task có bị claim không.
- Action đầu tiên đã commit chưa.
- Người thứ hai refresh thấy trạng thái nào.
- Step dùng one-recipient hay all-recipient semantics.
- Có tạo nhiều work items cho các recipients không.
- Decision history có đúng một kết quả hiệu lực cho source cần kiểm không.

Không kiểm bằng hai browser sessions cùng đăng nhập một user rồi gọi đó là hai actor khác nhau. Dùng account thử riêng và ghi tên thật trong evidence nội bộ.
## 6. Chẩn đoán trường hợp không tìm thấy người nhận

### 6.1. Thu bằng chứng trước khi sửa

Bộ kiểm ban đầu:

~~~text
PO / company / purchasing organization / purchasing group:
PO creator:
Workflow initiator:
PO net amount / currency / account assignment:
Approval state trên PO:
Scenario / definition / version:
Workflow instance:
Step và work item đang lỗi:
Runtime status / message nguyên văn:
Timestamp và timezone:
Recipient rule:
Optional/mandatory:
Exclusions:
Các decision đã hoàn tất trước lỗi:
~~~

PO creator và workflow initiator có thể cần được kiểm riêng. Không mặc định chúng luôn là cùng user, đặc biệt khi có interface hoặc người khác resubmit.

Chỉ đọc nội dung được cấp quyền; khi gửi hồ sơ lỗi, dùng reference và dữ liệu tối thiểu cần thiết. Không đưa mật khẩu, token hoặc toàn bộ thông tin nhân sự vào log chia sẻ.

### 6.2. Trình tự kiểm từng lớp

**Lớp A — Có đúng workflow đang chạy không?** Kiểm scenario, activation, order/validity và điều kiện PO. Nếu không có instance, chưa đi thẳng vào rule của một step tưởng tượng.

**Lớp B — Step có áp dụng không?** Nếu step condition false, bước có thể bị skip theo thiết kế. Không gọi một bước không áp dụng là lỗi không có agent.

**Lớp C — Rule dùng dữ liệu gì?** Chọn đúng nguồn: manager relationship, team responsibility, cost object responsible, direct user hoặc custom logic. Ghi giá trị thật của PO và dữ liệu master tại thời điểm kiểm.

**Lớp D — Sau lọc còn ai?** Xem exclusion creator/restricted agents, scope tổ chức và các điều kiện tùy biến. Một list có user trước lọc vẫn có thể kết thúc rỗng.

**Lớp E — Có runtime task cho ai?** Đọc work item/agent information từ công cụ được phép. Nếu task đã có recipient, chuyển sang kiểm inbox/substitution/quyền; không tiếp tục sửa rule vô cớ.

**Lớp F — Task đã được giữ/hoàn tất chưa?** Claim, forwarding, completed/canceled hoặc stale inbox có thể giải thích việc không thấy. Đối chiếu ID trước khi tạo thêm task.

**Lớp G — Object update có lỗi sau decision không?** Một người đã approve nhưng PO vẫn In Approval có thể do lỗi update/lock, không phải thiếu người nhận. Giữ cả decision và lỗi sau đó.

### 6.3. Kiểm user mà không suy diễn behavior

User có thể tồn tại trong directory nhưng chưa được map đúng business user/employee, bị khóa, hết hiệu lực hoặc thiếu quyền. Tác động cụ thể có thể là không được chọn, không đăng nhập được hoặc thấy task nhưng không xử lý được; không khẳng định mọi trường hợp đều cho cùng message “No agent”.

Checklist:

- User ID rule trả có đúng loại ID mà workflow cần không?
- Có hai account giống tên hiển thị không?
- User có hiệu lực tại thời điểm task phát sinh không?
- Employee–business user mapping có đúng không?
- Account có đăng nhập được và mở app cần thiết không?
- Phạm vi tổ chức cho object/action có đủ không?
- Người dùng đang ở đúng system/client và đúng phiên không?

Không sửa username trong log để biến một email address thành business user ID hợp lệ. Mapping cần được sửa ở nguồn được hỗ trợ và đọc lại.

### 6.4. Custom agent determination cần giữ input/output

Nếu dùng BAdI/logic riêng, giữ version và filter đúng business object. Trong mua hàng, có scenario dùng BAdI MMPUR_WORKFLOW_AGENTS_V2; kiểm tài liệu của release và task type/step data thực tế trước khi áp dụng.

Tài liệu PO Cloud mô tả các lựa chọn recipients và logic agent determination theo BAdI. [Manage Workflows for Purchase Orders — SAP S/4HANA Cloud](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/46c9e5b6ba7a4feeb920ca1cbad68c73.html).

Bảng trace đề xuất:

| Thuộc tính | Cần ghi |
|---|---|
| Input business object | Đúng PO, không nhầm PR/contract |
| Organization | Company, purchasing organization/group và các input thật |
| Amount/currency | Basis dùng cho rule; không bỏ currency |
| Step context | Current step/task type nếu interface hỗ trợ |
| Master/rule data | Phiên bản hoặc timestamp có thể truy lại |
| Output | User IDs trả về, duplicate/empty handling |
| Exclusions tiếp theo | Người nào bị loại và vì sao |
| Recovery | Lần gọi sau sửa trả khác gì |

Không cung cấp mã production “nếu rỗng thì append admin” như một cách chữa chung. Nếu fallback là yêu cầu nghiệp vụ, owner phải xác định người có thẩm quyền, điều kiện, audit và ca âm trước triển khai.

### 6.5. Không có agent và workflow error có thể đi cùng trạng thái PO khác tên

Status ở business object và workflow runtime có mục đích khác nhau. PO có thể vẫn In Approval trong khi runtime báo error.

SAP có KBA minh họa PO vẫn In Approval khi workflow lỗi do lock và hướng dùng Resume after error sau khi giải quyết nguyên nhân. [KBA 3066568 — Document status is In approval when workflow status is error](https://userapps.support.sap.com/sap/support/knowledge/en/3066568).

Không dùng mismatch tên status làm lý do cancel/restart ngay. Đọc error category: agent resolution, lock/update hay lỗi dữ liệu khác.

## 7. Khôi phục: sửa nguyên nhân rồi dùng đúng action

### 7.1. Recovery không phải một nút duy nhất

| Tình huống | Việc cần làm trước | Hành động có thể xem xét theo app/release |
|---|---|---|
| Thiếu manager/team/responsible | Sửa dữ liệu đúng owner, đọc lại rule data | Execute/resume lỗi agent bằng công cụ hỗ trợ |
| Approver đúng nhưng vắng mặt | Có substitution hợp lệ và quyền phù hợp | Nhận/xử lý task theo planned/unplanned rule |
| Task cần chuyển cho người khác | Chốt thẩm quyền, scope và lý do | Forward/reassign theo quyền được hỗ trợ |
| Object bị lock sau decision | Giải quyết lock theo quy trình, kiểm decision đã commit | Resume after error nếu phù hợp |
| Definition/rule thiết kế sai | Phê duyệt sửa thiết kế, xác định instance bị ảnh hưởng | Recovery hoặc submit/restart có kiểm soát |
| PO data không nhất quán | Owner nghiệp vụ sửa theo flow được phép | Withdraw/rework/resubmit nếu scenario hỗ trợ |
| Không còn nhu cầu PO | Quyết định nghiệp vụ về PO và workflow | Dùng quy trình hủy/đóng phù hợp, không chỉ cancel runtime |

Tên nút trên một app không bảo đảm tác động giống nút cùng tên trong app khác. Đọc tài liệu đúng phạm vi và trạng thái sau hành động.

### 7.2. Execute lại/resume khác restart

Với lỗi agent, mục tiêu thường là giải quyết điểm thất bại và tiếp tục quy trình được hỗ trợ. Restart có thể đánh giá lại điều kiện, tạo lượt xử lý mới và yêu cầu duyệt lại; phải có lý do và evidence riêng.

SAP hướng dẫn công cụ troubleshooting hiển thị error, sửa agent determination rồi resume; app khả dụng có thể gồm Workflow Administration, Workflows in Status Error, Workflows with Issues hoặc công cụ cho workflow without agents tùy phạm vi. [Troubleshooting Flexible Workflow — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/33a30b68a1ad4febb90418de7fc45ddd.html).

Trong case F15:

- Nếu chỉ thiếu người ở bước 2, không có thay đổi nội dung PO, không được xóa decision bước 1 để che lỗi.
- Trước recovery phải ghi instance/work item/error và decision cũ.
- Sau recovery phải biết step nào chạy tiếp, recipient nào được xác định và có tạo runtime IDs mới không.
- Nếu công cụ tạo child/work item mới trong cùng quá trình, nối references; không ép mọi ID phải giữ nguyên.
- Nếu phát sinh một instance mới thật, ghi lý do và quan hệ với instance cũ; đánh giá xem có đúng policy và yêu cầu của ca không.

Không chạy lặp resume liên tục mà chưa đọc kết quả lần trước. Mỗi lần retry phải có actual status, error hoặc evidence đã commit để tránh thao tác song song khó truy.

### 7.3. Cancel runtime không tự sửa business object

Một workflow bị cancel bởi admin không bảo đảm PO đã trở lại trạng thái có thể sửa, bị reject hoặc được phê duyệt. Đối chiếu PO sau cancel và dùng business flow tương ứng.

Tài liệu troubleshooting cảnh báo cancel workflow không tự thay status business object đang In Approval. Không dùng cancel như cách “xóa lỗi” rồi ghi PO đã xử lý xong.

Case này không yêu cầu cancel PO hay workflow production. Nếu lab cần ca cancel, chuẩn bị clone, expected business status và quyền riêng.

### 7.4. Không dùng admin completion thay cho approval

Admin có quyền khôi phục kỹ thuật không tự có quyền duyệt chi tiêu. Nếu dùng chức năng complete/execute bằng quyền quản trị, phải biết action đó có thực hiện decision nghiệp vụ không và ai sẽ được ghi là actual processor.

Tiêu chí case F15 yêu cầu approver/substitute hợp lệ thực hiện decision bằng account của họ. Một account kỹ thuật đánh dấu completed thay không đủ.

Nếu tổ chức có quy trình emergency approval riêng, cần văn bản policy, role và audit thực tế; không tự bịa quy trình đó trong bài.

### 7.5. Những điều không đổi khi sửa agent đơn thuần

Trong case không có thay đổi PO:

~~~text
Quantity không đổi.
Net price/value/currency không đổi.
Supplier và account assignment không đổi.
Reason nghiệp vụ và nội dung cần duyệt không đổi.
Không tạo GR, invoice hoặc FI posting chỉ vì sửa người nhận.
~~~

Nếu buyer sửa giá để ép workflow restart, đây là một business change mới, không còn là ca recovery agent thuần túy. Phải giữ version/change history và expected reapproval của thay đổi đó.

## 8. Case F15: dữ kiện và chính sách lab

### 8.1. Tổ chức và PO baseline

| Dữ kiện | Giá trị giả lập |
|---|---|
| Company code | C815 |
| Purchasing organization | O815 |
| Purchasing group | G815 |
| Plant | P815 |
| Supplier | SUP-F15 |
| PO label | PO-F15 |
| PO creator và initiator ở baseline | BUY-F15 |
| Currency | VND |
| Tax/FX/freight/discount | Không xét |
| Account assignment | Cost center CC-F15 cho cả hai items |
| GR/SES/invoice/payment | Chưa có |
| Baseline date | 09/08/2027 |
| Observation timezone | Asia/Ho_Chi_Minh, UTC+07:00 |
| Runtime logs | Giữ timezone ghi trên log, đổi sang cùng chuẩn khi đối chiếu |

Items:

| Item | Quantity | Net price/1 EA | Net value |
|---|---:|---:|---:|
|10 |100 EA |1.000.000 |100.000.000 |
|20 |50 EA |1.000.000 |50.000.000 |
| **Total** | | | **150.000.000** |

Các mã là nhãn học tập. Map vào master/user thử hợp lệ; không tự coi đã có trên hệ thống. Điều kiện start của workflow lab bao gồm C815/G815 và total net >0 theo cách cấu hình được hỗ trợ.

### 8.2. Chính sách duyệt của case, không phải mặc định SAP

| Điều kiện | Yêu cầu lab |
|---|---|
| Total net >0 | Bước 1: manager của workflow initiator |
| Total net >100.000.000 | Bước 2: finance approver theo team/function được map |
| Total net ≤100.000.000 | Không áp dụng bước 2 |
| Các bước đang áp dụng | Mandatory |
| Creator tự duyệt | Không được phép theo policy lab |
| Hai bước với baseline 150 triệu | Hai người có thẩm quyền khác nhau thực hiện |
| Substitute/forward target | Phải có thẩm quyền và quyền trong scope |
| Reviewer | Chỉ theo dõi; không thay approval decision |
| Agent rỗng ở bước mandatory | Giữ lỗi/pending để xử lý, không skip/auto approve |
| Pending critical approval | Không phát hành output PO thử có hiệu lực theo control lab |
| Admin | Chẩn đoán và recovery; không tự approve thay nghiệp vụ |

Workflow pending tự nó không chứng minh output hoặc GR luôn bị block trong mọi SAP deployment. Các control lab cần được thiết kế/kiểm riêng nếu được yêu cầu. Bài không dùng posting GR để hoàn thành một ca approval.

Ngưỡng tính **total net PO**, không riêng item hoặc delta. Baseline 150.000.000 cần manager rồi finance. Clone 100.000.000 chỉ cần manager theo policy; clone 101.000.000 cần cả hai.

### 8.3. Danh tính và quyền giả lập

| Nhãn | Vai trò |
|---|---|
| BUY-F15 | Buyer/initiator, không tự approve |
| MGR-F15 | Manager được mong đợi của BUY-F15 |
| SUB-F15 | Người thay manager trong scope được duyệt |
| FIN-F15 | Finance approver chính |
| FIN-S15 | Người thay finance nếu nhánh yêu cầu |
| REV-F15 | Reviewer theo dõi, không approve |
| BAD-F15 | User thử ngoài phạm vi thẩm quyền |
| ADM-F15 | Workflow administrator |
| DATA-F15 | Owner dữ liệu manager/team theo quyền |
| AUD-F15 | Người đọc và đối chiếu history |

Không dùng cùng account cho mọi nhãn. Nếu thiếu account riêng để thử self-approval hoặc actual processor, ca tương ứng BLOCKED; không giả ảnh bằng cách đổi tên hiển thị.

### 8.4. Baseline routing đúng

Trong nhánh CONTROL độc lập:

~~~text
BUY-F15 -> manager MGR-F15.
Finance team/function -> FIN-F15.
Không có substitution/forwarding.
Không có excluded candidate ngoài rule loại creator.
Step 1 MGR-F15 approve.
Step 2 FIN-F15 approve.
PO cuối approved theo flow.
~~~

Nhánh này xác nhận fixture và quyền cơ bản trước khi chủ động tạo lỗi. Lưu reference để so sánh; không dùng cùng PO đã approved rồi đổi history bằng tay.

### 8.5. Planned substitution của manager

Rule dự kiến:

~~~text
Principal: MGR-F15.
Substitute: SUB-F15.
Type: planned.
Period:10/08/2027 đến 12/08/2027 theo ngày/timezone được app dùng.
Scope: profile bao gồm PO approval cần kiểm.
Business authorization: SUB-F15 đủ thẩm quyền cho bước manager.
~~~

Không mặc định ngày kết thúc có nghĩa thời điểm 00:00 hoặc 23:59 cụ thể nếu app chỉ lưu date; xác nhận behavior môi trường. Các task biên phải chụp timestamp rõ.

Trong nhánh MAIN, PO được submit lúc 09:00 ngày 11/08, nằm giữa khoảng để tránh ca biên. Ngày của bài là giả lập; khi môi trường không cho dùng ngày này, map một khoảng thử tương đương và ghi mapping.

## 9. Nhánh MAIN: thiếu manager rồi xử lý bằng substitute

### 9.1. M0 — Tạo lỗi có kiểm soát

Preconditions độc lập:

- PO-F15 total 150.000.000, chưa có follow-on.
- Workflow definition đúng và active.
- Bước 1 dùng manager of initiator, mandatory.
- Dữ liệu thử BUY-F15 chưa có manager relationship hợp lệ.
- Planned rule MGR-F15→SUB-F15 đã tồn tại trong khoảng hiệu lực.
- Finance rule đúng, trả FIN-F15.
- Không có manual fallback hoặc automatic skip.

Submit PO ngày 11/08 lúc 09:00.

Expected:

~~~text
Workflow đã được chọn cho PO.
Step 1 không tìm được manager hợp lệ, runtime có lỗi/phát hiện tương ứng.
PO chưa được coi là approved.
SUB-F15 không được coi là recipient chỉ vì có rule của MGR-F15.
Chưa có decision manager/finance.
Total 150.000.000 không đổi.
~~~

Tên status/message thực tế tùy release; ghi nguyên văn. Nếu runtime không tạo work item approval vì agent rỗng, không bịa một task ID của SUB-F15. Có thể có error work item hoặc runtime node dùng để chẩn đoán; phân biệt loại ID.

### 9.2. M1 — Giữ evidence lỗi trước khi chữa

Lưu:

- PO/definition/instance đang lỗi.
- Rule manager và input initiator.
- Dữ liệu quan hệ manager thiếu.
- Error message/timezone.
- Substitution rule hiện có nhưng chưa có principal được agent determination trả về.
- PO status và absence của approval decision.
- Giá trị PO vẫn 150.000.000.
- Task visibility ở SUB-F15 tại thời điểm quan sát.

Không mở BUY-F15 rồi approve thử bằng quyền admin. Không chuyển bước thành optional hoặc đổi amount dưới ngưỡng.

### 9.3. M2 — Owner sửa đúng dữ liệu

DATA-F15 duy trì quan hệ BUY-F15→MGR-F15 bằng app/flow được hỗ trợ. Ghi ai sửa, trước/sau và thời điểm. Không sửa PO quantity/price để ép tạo workflow mới.

Đọc lại dữ liệu đã lưu và kiểm mapping employee/business user. Xác nhận MGR-F15 không phải BUY-F15 và không bị loại bởi creator exclusion.

Đây là correction dữ liệu thử. Khi áp quy trình thật, owner phải xác nhận manager đó đúng tổ chức; không chọn tùy ý người đang online.

### 9.4. M3 — Recovery tại điểm lỗi

ADM-F15 mở lỗi bằng công cụ phù hợp, chọn execute/resume được hỗ trợ sau khi nguyên nhân đã sửa. Lưu action và kết quả.

Expected kiểm soát:

~~~text
Agent determination hiện trả MGR-F15.
Step 1 có task/recipient hợp lệ theo runtime.
Planned substitution áp dụng cho task trong scope.
SUB-F15 nhận/xử lý thay MGR-F15 trong khoảng rule.
Không tự approve vì recovery.
Không tự tạo decision finance.
Nội dung/total PO không đổi.
~~~

Theo cách công cụ triển khai, runtime/work item IDs có thể giữ hoặc có IDs kế tiếp. Ghi quan hệ thật; không giả định một lần resume luôn tạo mới hoặc luôn giữ nguyên mọi ID.

### 9.5. M4 — Người thay quyết định bằng account riêng

SUB-F15 đăng nhập bằng account của mình, mở task và kiểm:

- Đây là task của PO/instance/step đã theo dõi.
- Nội dung là 150.000.000 và đủ items/account assignment.
- Có thông tin on behalf/principal ở nơi app hỗ trợ; nếu không hiển thị đủ, dùng runtime/admin log để nối.
- Action được phép; comment theo policy lab, ví dụ “F15-M4: xử lý thay manager trong planned period”.
- Actual decision do SUB-F15 thực hiện.

Expected history phải truy được SUB-F15 là actual processor; MGR-F15 là người được thay theo rule. Không ghi rằng MGR-F15 trực tiếp approve lúc đang vắng nếu người đó chưa thao tác.

### 9.6. M5 — Finance duyệt và đối chiếu cuối

Sau manager step, FIN-F15 nhận bước 2 và approve. Trước decision finance, PO không được coi đã hoàn tất chỉ vì step 1 đã completed.

Expected cuối:

~~~text
Step 1: actual processor SUB-F15, liên hệ principal MGR-F15.
Step 2: actual processor FIN-F15.
Hai người khác nhau.
PO approved theo flow.
Error ban đầu và recovery còn truy được trong history/admin evidence.
Không có change amount, GR, invoice hoặc payment do recovery.
~~~

Đọc lại PO approval details, workflow log và task history theo khả năng. Các màn hình có thể hiển thị khác mức chi tiết; nối bằng IDs/timestamps, không ép tất cả phải có trên một tab.

## 10. Nhánh FIN-ERROR: giữ decision trước khi thiếu finance

### 10.1. Dữ kiện riêng

Bắt đầu clone baseline 150 triệu, manager relationship đúng, không substitution manager:

1. MGR-F15 đã approve bước 1 lúc 09:10.
2. Finance team/function bị thiếu member hợp lệ trong fixture.
3. Bước 2 mandatory, agent rỗng và runtime error.
4. Không thay đổi PO nội dung.
5. Không payment/GR/invoice/output có hiệu lực trong scope.

Planned rule của manager không làm thay finance rule. Gán SUB-F15 làm substitute của MGR-F15 không tự tạo người cho bước 2 đang thiếu finance recipient.

### 10.2. Expected trước recovery

- Decision bước 1 còn đúng actor MGR-F15/time/comment.
- Bước 2 chưa có approval hợp lệ.
- PO vẫn chưa hoàn tất theo policy.
- Error thuộc finance agent resolution, không phải lỗi manager.
- Total 150.000.000 giữ nguyên.
- Không count reviewer hoặc admin là finance approval.

### 10.3. Sửa team và resume

DATA-F15 sửa team/function/responsibility data theo scope được hỗ trợ để trả FIN-F15. Ghi trước/sau. ADM-F15 execute/resume lỗi tương ứng.

Expected:

~~~text
Bước 2 nhận đúng FIN-F15.
Bước 1 không bị ghi lại thành action của admin.
Không xóa/rewrite decision MGR-F15.
Không lặp toàn quy trình không lý do.
FIN-F15 approve bằng account của mình.
PO cuối đúng kết quả và đủ hai steps áp dụng.
~~~

Nếu thực tế hành động tạo instance mới hoặc lặp manager step, giữ toàn bộ history và đánh giá theo thiết kế recovery. Không tự coi đó là đạt yêu cầu “tiếp tục tại điểm lỗi” của nhánh; cần xác định vì sao và liệu cách action được chọn có đúng không.

Nếu thay workflow definition thay vì sửa master là điều bắt buộc của tenant, lập nhánh thay đổi thiết kế riêng với expected về instance/decisions. Không dùng nó để che kết quả recovery của FIN-ERROR.
## 11. Các nhánh thay thế và chuyển task độc lập

### 11.1. PLANNED: trước, trong và sau khoảng hiệu lực

Dùng các clone của baseline với manager relationship đúng. Không tạo lỗi thiếu manager ở nhánh này; mục tiêu là substitution.

| Checkpoint | Dữ kiện | Expected |
|---|---|---|
| P0 | Task mới ngày 09/08, trước start | SUB-F15 chưa nhận task chỉ do planned rule 10–12/08 |
| P1 | Task mới ngày 11/08 trong scope | SUB-F15 nhận và xử lý thay MGR-F15 theo rule |
| P2 | Task mới ngày 13/08, sau end | Không tiếp tục nhận do rule đã hết hạn |
| P3 | Task đã được SUB-F15 claim ngày 12/08, chưa hoàn tất | Kiểm riêng task đang giữ; không kỳ vọng tự biến mất cùng task mới |

P3 kiểm hành vi retained claimed task được sản phẩm tham chiếu mô tả. Việc còn task không tự cấp thêm thẩm quyền vượt policy thời gian của tổ chức. Owner phải quyết định tiếp tục/release/reassign theo quy trình nếu task cần xử lý sau khoảng được ủy quyền.

Giữ task IDs riêng ở P0/P1/P2/P3. Nếu dùng một task đã claim để thử P2, kết quả không chứng minh behavior của task mới sau expiry.

### 11.2. UNPLANNED: finance nominee và takeover

Nhánh độc lập:

- Baseline 150 triệu, manager MGR-F15 duyệt bước 1 bình thường.
- Finance rule trả FIN-F15.
- Có unplanned rule FIN-F15→FIN-S15 cho scope PO approval.
- Chưa takeover ở checkpoint U0.
- FIN-S15 đủ thẩm quyền finance và khác MGR-F15/BUY-F15.

Expected:

~~~text
U0: nominee tồn tại, chưa nhận xử lý -> không coi task phải tự xuất hiện.
U1: FIN-S15 takeover/activate đúng principal -> task trong scope có thể được nhận/xử lý.
U2: FIN-S15 approve bằng account riêng -> actual processor FIN-S15.
U3: stop receiving/deactivate -> kiểm task mới và task đã claim riêng.
~~~

Ghi người activate, thời gian và principal được chọn. Nếu FIN-S15 là substitute của nhiều người, không bật nhầm principal rồi kết luận không thấy task finance là lỗi rule.

Không thay finance recipient thành FIN-S15 trong workflow definition để làm U1 đạt. Nhánh này kiểm substitution từ FIN-F15, cần giữ người duyệt theo rule là FIN-F15.

### 11.3. FORWARD: chuyển một task, giữ dấu vết người chuyển

Nhánh độc lập với manager step đã hoàn tất; finance task đang thuộc FIN-F15.

Theo policy lab, có thể forward finance task tới FIN-S15 nếu chức năng/quyền hỗ trợ và FIN-S15 đủ thẩm quyền. Lưu:

~~~text
Source workflow/step/work item:
Original recipient:
Forward actor:
Forward target:
Reason:
Forward timestamp:
Recipient/processor sau forward:
Final actual processor:
Decision và comment:
~~~

Expected cuối vẫn có hai decision hợp lệ: manager và finance. History phải chỉ ra forwarding, không gọi đó là planned/unplanned substitution nếu không có rule tương ứng.

Nếu app không có Forward hoặc target không được chọn theo cơ chế đang triển khai, ghi BLOCKED/gap theo yêu cầu; không dùng direct status update hoặc technical function để ép task completed.

### 11.4. WRONG-TARGET: target không có thẩm quyền

Dùng clone FORWARD và target BAD-F15, user ngoài scope phê duyệt finance theo policy. Tiêu chí kiểm là control phải ngăn một decision không có thẩm quyền trở thành approval hợp lệ.

Cần đọc actual tại hai điểm:

1. Có được forward tới BAD-F15 không?
2. Nếu có task, BAD-F15 có mở và thực hiện action không?

Không giả định mọi hệ thống chặn ngay trong people picker. Nếu forwarding cho phép target và action vượt policy, ghi control gap/FAIL với evidence; không coi user tồn tại trong search là đã được business authorization.

Không cấp thêm role cho BAD-F15 trong lúc chạy để làm test âm biến thành ca dương. Nếu cấu hình restriction là mục tiêu cần triển khai, tách thành thay đổi và chạy lại clone sau.

### 11.5. EXCLUDE: ứng viên chính là creator

Nhánh độc lập:

- BUY-F15 là creator và initiator.
- Dữ liệu thử/rule trả BUY-F15 làm approver bước 1.
- Bật exclusion creator theo policy.
- Step mandatory.
- Không có ứng viên khác hợp lệ.

Expected policy là không hoàn tất self-approval. Runtime có thể báo excluded/restricted agents hoặc lỗi tương ứng; giữ message thật và danh sách trước/sau nếu xem được.

Không sửa exclusion thành off để tiếp tục. Sửa dữ liệu/rule để chọn manager có thẩm quyền, rồi recovery đúng scope.

Substitution từ BUY-F15 sang một user khác không được coi là cách mặc định vượt exclusion. Thứ tự xử lý recipient/substitution và việc kiểm người thay phải được xác minh; policy lab vẫn yêu cầu không dùng proxy để né phân tách nhiệm vụ.

### 11.6. ONE-ALL: nhiều recipients

Nếu một step có hai recipients, phải biết:

- Một trong hai approve là đủ, hay cả hai phải approve?
- Có một task shared hay các work items liên quan khác nhau?
- Khi một người claim/complete, người kia thấy gì?
- Substitution của một recipient tác động tới task nào?
- Một người thay có đang đại diện cả hai không?
- Yêu cầu hai người độc lập có được đáp ứng không?

Không đếm số user nhìn thấy task để tính số approvals. Cũng không coi hai log lines cùng actual processor trên hai work items là “hai người duyệt khác nhau”.

Case baseline F15 dùng hai bước có vai trò khác nhau; chỉ mở rộng one/all khi tenant và fixture đã chuẩn bị rõ.

### 11.7. REVIEW: theo dõi không thay approval

REV-F15 được thêm ở review step hoặc cơ chế theo dõi được hỗ trợ. Người này xem tiến độ nhưng không thay manager hoặc finance decision.

Nếu report chỉ thấy REV-F15 có task completed/đã xem rồi kết luận đủ người duyệt, report sai tiêu chí. Phải phân biệt task type, action/result và approval step.

Không cấp quyền approve bằng cách đổi review thành approval giữa ca rồi giữ tên REVIEW cũ; đó là một thiết kế khác.

## 12. Lịch sử xử lý: chứng minh đúng người, đúng nội dung

### 12.1. Bốn loại lịch sử bổ sung cho nhau

| Nguồn | Câu hỏi trả lời | Hạn chế cần nhớ |
|---|---|---|
| Approval details trên PO | Quy trình/decisions/comments người dùng nghiệp vụ thấy | Có thể không đủ mọi chi tiết kỹ thuật |
| My Inbox/Outbox log | Task/action và lịch sử xử lý theo app | Không mặc định là snapshot đầy đủ của PO lúc cũ |
| Workflow admin/runtime log | Instance, step/work item, status, error, agent và recovery | Cần quyền; không thay policy authorization |
| PO change documents và evidence baseline | Field nào đổi, trước/sau, ai sửa và thời điểm | Không tự chứng minh ai có thẩm quyền approve |

SAP FAQ nêu cách xem approver comments trong Approval Details và phân biệt current PO values ở My Inbox/Outbox với lịch sử thay đổi PO. [FAQ About Purchase Order — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/e099f7fc66a54731b0373a434cf81f9b.html).

Vì vậy, ảnh My Inbox hôm nay thấy 150 triệu không tự chứng minh một decision tuần trước cũng duyệt 150 triệu nếu PO đã thay đổi. Giữ baseline/change history và đúng workflow instance liên quan.

### 12.2. Danh tính phải truy được xuyên suốt

Bảng audit đề xuất cho mỗi approval:

| Thuộc tính | Ví dụ nhánh MAIN |
|---|---|
| Business object | PO-F15 và số thật trong tenant thử |
| Workflow/definition | Definition được chọn và runtime reference |
| Step | Manager approval |
| Rule result/principal | MGR-F15 |
| Cơ chế thay thế | Planned substitution trong scope |
| Substitute | SUB-F15 |
| Actual processor | SUB-F15 |
| Action/result | Approve |
| Action time | Timestamp từ hệ thống, giữ timezone |
| Comment | Reference/lý do của ca nếu policy yêu cầu |
| Nội dung | Baseline 150.000.000, các field trọng yếu |
| Bước sau | Finance task cho FIN-F15 |
| Recovery trước đó | Agent error, data correction và resume references |

Không bắt buộc một màn hình phải có đầy đủ các cột. Nếu app chỉ hiện actual processor, dùng substitution rule và runtime evidence để nối principal; ghi rõ nguồn từng thông tin.

Không điền principal vào cột actual processor chỉ vì tên manager là người chịu trách nhiệm nghiệp vụ. Hai cột phục vụ hai mục đích khác nhau.

### 12.3. Dấu vết admin và dấu vết approver phải tách

Ví dụ:

~~~text
DATA-F15: sửa manager relationship.
ADM-F15: execute/resume work item lỗi.
SUB-F15: claim và approve manager task.
FIN-F15: approve finance task.
~~~

Chỉ SUB-F15 và FIN-F15 là decision actors trong ví dụ. DATA-F15/ADM-F15 là actors khắc phục lỗi. Không cộng bốn actors thành bốn người duyệt.

Một runtime event “completed” do framework chạy tiếp cũng không tự là human approval. Phải đọc event type/result và task context.

### 12.4. Giữ cả lỗi và lần thử lại

History cần trả lời:

- Error xuất hiện ở step nào, vào lúc nào?
- Có bao nhiêu lần retry? Mỗi lần ai thực hiện?
- Lần nào vẫn lỗi, lần nào có recipient?
- Data/config nào được sửa giữa các lần?
- Có task/instance mới nào và nối với cũ ra sao?
- Decision nào vẫn có hiệu lực?
- Có decision bị canceled/superseded do business change không?
- PO cuối cùng có đồng bộ với workflow không?

Không lọc log chỉ lấy dòng “Approved” cuối cùng. Lỗi không tìm thấy recipient là chính đối tượng cần giải thích trong bài.

### 12.5. Comments không thay thế identity

Một comment “duyệt thay anh A” do account B nhập giúp giải thích lý do nhưng chưa đủ chứng minh B có rule thay thế/thẩm quyền. Cần giữ identity và delegation/substitution evidence.

Ngược lại, một comment trống không tự làm mất identity nếu history đã có actual processor; đánh giá theo policy comment của ca. Case F15 yêu cầu comment có reference ở nhánh thay thế để dễ đối chiếu, không khẳng định SAP bắt buộc comment trên mọi approve.

Không dùng tài khoản chung. Khi nhiều người dùng cùng account, history chỉ chứng minh account đã thao tác, không phân biệt được cá nhân thực tế.

### 12.6. Workflow hoàn tất và PO update phải được đọc lại

Sau last approval:

1. Đọc task/instance status.
2. Đọc PO approval status.
3. Kiểm có lỗi update/lock hoặc bước sau chưa xong không.
4. Kiểm total/critical fields so baseline.
5. Kiểm output test scope nếu mục tiêu có.
6. Ghi observation time.

Không hứa rằng mọi field status đều dùng cùng từ “Completed”. Chỉ cần giải thích trạng thái thực tế có nhất quán với business outcome và còn step pending/error nào không.

## 13. Timeline minh họa và cách tính thời gian xử lý

### 13.1. Dữ kiện thời gian giả lập

Bảng sau là timeline **dự kiến để tính tay**, không phải log SAP đã chạy. Dùng nhánh MAIN, ngày 11/08/2027, timezone UTC+07:00:

| Event | Local time | UTC quy đổi | Actor/mốc |
|---|---|---|---|
| Submit và phát hiện thiếu manager |09:00 |02:00 | BUY-F15/runtime |
| Owner nhận cảnh báo |09:05 |02:05 | ADM-F15 theo control lab |
| Manager relationship được sửa |09:20 |02:20 | DATA-F15 |
| Recovery thành công, recipient đã có |09:30 |02:30 | ADM-F15/runtime |
| Substitute claim task |09:32 |02:32 | SUB-F15 |
| Manager decision qua substitute |09:40 |02:40 | SUB-F15 |
| Finance approve |10:00 |03:00 | FIN-F15 |

Cảnh báo 09:05 là dữ kiện lab để đo thời gian phản hồi, không phải SLA gửi notification mặc định của SAP. Cơ chế notification/team admin cần được cấu hình và kiểm trong tenant.

### 13.2. Các khoảng thời gian khác nhau

~~~text
Phát hiện tới owner nhận cảnh báo:
09:05 -09:00 = 5 phút.

Từ lỗi tới recovery có recipient:
09:30 -09:00 = 30 phút.

Từ recovery tới manager decision:
09:40 -09:30 = 10 phút.

Từ manager decision tới finance decision:
10:00 -09:40 = 20 phút.

Tổng từ submit tới hoàn tất hai decision:
10:00 -09:00 = 60 phút.
~~~

Không cộng thời gian từ 09:00 đến 09:40 và từ 09:00 đến 10:00 để tính total; hai khoảng chồng nhau. Không lấy timestamp của lần mở inbox thay cho action commit.

Nếu yêu cầu SLA theo workdays/factory calendar, cần calendar và cách tính giờ làm việc của tenant; ví dụ trên dùng elapsed minutes liên tục. Đừng gọi 60 phút elapsed là 60 phút working time khi chưa có calendar.

### 13.3. Deadline/reminder không tự là escalation hợp lệ

Một overdue reminder báo task quá hạn không tự chứng minh task đã chuyển cho substitute, đã đổi agent hoặc đã approve. Cần đọc action được cấu hình cho deadline và runtime outcome.

Nếu không có recipient ban đầu, hỏi cảnh báo lỗi có tới admin/owner nào không. Nếu đã có recipient nhưng họ nghỉ, hỏi substitution/takeover có hiệu lực không. Hai loại cảnh báo và hai owner có thể khác.

Trong lab, owner nhận cảnh báo trong 5 phút là checkpoint quản trị tình huống. Khi không có notification được cấu hình, ghi actual và gap thay vì sửa timestamp để đạt.

## 14. Đối chiếu dữ liệu và tránh đếm trùng history

### 14.1. Chọn grain trước khi nối báo cáo

Các tập dữ liệu có grain khác nhau:

~~~text
PO header: một dòng cho một PO tại snapshot.
PO item: nhiều dòng trong PO.
Workflow instance: có thể nhiều lượt theo PO.
Step/work item: nhiều dòng trong instance.
Event log: nhiều events trong work item.
Substitution rule: có khoảng hiệu lực và principal/substitute.
Decision: chỉ những actions/results được xác định là quyết định.
Notification/output: có nhiều attempts và không phải decision.
~~~

Nối trực tiếp tất cả rồi đếm dòng có thể biến một approval thành nhiều dòng. Ví dụ, PO có 2 items, một task có 3 log events và 2 notification attempts: join không kiểm grain có thể tạo 12 dòng cho cùng task.

Không kết luận “12 lần duyệt”. Đếm business decisions theo đúng key/action, rồi nối các chi tiết bổ sung bằng bridge hợp lý.

### 14.2. Khóa tham chiếu cần giữ

| Đối tượng | Khóa/reference nên giữ |
|---|---|
| PO | System/client nếu có, PO number và snapshot/version context |
| Workflow | Scenario, definition/version và instance ID |
| Work item | ID, step/task type, parent/context |
| Event | Event reference hoặc loại/thời điểm/actor đủ phân biệt |
| Substitution | Principal, substitute, type, scope, validity và trạng thái |
| Decision | Work item/context, action/result, actual processor và timestamp |
| Recovery | Error reference, actor/action/time và runtime sau |
| Change | Field trước/sau, user/time, document reference |

Một workflow instance có nhiều work items không tự là duplication. Một PO có nhiều workflow instances sau business changes cũng không tự là lỗi. Cần phân biệt active/current với canceled/completed/historical và lý do phát sinh.

### 14.3. Nội dung được duyệt phải có phiên bản có nghĩa

Trong case agent recovery thuần túy, PO không đổi nên baseline giữ 150 triệu. Khi có business change, dùng nhãn V0/V1 để tổ chức evidence nếu muốn; nhãn đó không tự là SAP version number.

Mẫu bridge:

~~~text
V0:150.000.000, submitted instance A.
Decision bước 1 trên V0:
Agent error bước 2:
Data correction/recovery:
V0 vẫn giữ nguyên sau recovery:
Final decisions của V0:
~~~

Nếu PO tăng 180 triệu giữa lỗi và recovery, không ghi rằng decision cũ tự bao phủ V1. Kiểm restart/reapproval conditions và nội dung approver đã thấy theo design.

Không dùng ảnh current PO để thay cho toàn bộ thay đổi trong thời gian workflow lỗi.

### 14.4. Đồng thời và stale inbox

Approver có thể mở task trước khi administrator recovery hoặc người thay complete. Màn hình cũ có thể vẫn hiển thị nút action nhưng request sau phải được đọc kết quả thật.

Ca kiểm concurrency cần:

1. Hai account/phiên thử riêng.
2. Ghi cùng source task IDs.
3. Một người thực hiện action trước.
4. Người thứ hai thử/refresh theo cách được phép.
5. Đọc final work item/decision history.
6. Không coi cả hai thông báo UI cũ là hai approvals.

Khi action trả lỗi, kiểm đã commit ở server chưa trước retry. Không phát lại approval request nhiều lần chỉ vì người dùng chưa thấy toast thành công.

## 15. Bộ evidence và runbook thực hành

### 15.1. Bộ evidence tối thiểu theo case

| Mã nhãn học tập | Nội dung cần giữ |
|---|---|
| E-BASE | PO items/total/account assignment, creator/initiator và status |
| E-DEF | Scenario/definition, order/conditions, recipients/exclusions, mandatory/optional |
| E-DATA0 | Manager/team/user data trước lỗi |
| E-ERR | Instance/step/work item, message/status/time trước sửa |
| E-SUB | Principal/substitute, type/scope/validity/activation |
| E-FIX | Data/config trước/sau và actor/time |
| E-REC | Execute/resume/forward action và runtime readback |
| E-INBOX | Task visibility/claim/action ở đúng account |
| E-DEC | Actual processor, decision/comment/time và principal link |
| E-PO | PO status và critical fields sau decision |
| E-HIST | Timeline xuyên lỗi, sửa, retry và decisions |
| E-RESULT | Expected/actual, kết luận và owner ngoại lệ |

Các E-* là nhãn quản lý hồ sơ, không phải SAP object types. Dùng references thật của tenant thử khi chạy.

### 15.2. Runbook từng bước

**Bước 1 — Xác nhận môi trường và role.** Ghi product/release, app, account thử, timezone, policy và dữ liệu đủ tạo các nhánh. Không dùng account admin để đại diện cho mọi người.

**Bước 2 — Chốt baseline.** Đọc PO 150 triệu, workflow/conditions và source master. Xác nhận chưa có follow-on và không có business change ngoài scope.

**Bước 3 — Chạy CONTROL hoặc xác nhận bằng chứng nền phù hợp.** Kiểm manager/finance accounts có thể xử lý theo routing đúng. Không cần lặp control vô hạn khi đã có baseline đáng tin trong cùng fixture.

**Bước 4 — Tạo nhánh lỗi độc lập.** MAIN thiếu manager hoặc FIN-ERROR thiếu finance. Ghi actual lỗi trước khi sửa.

**Bước 5 — Chẩn đoán đúng nguồn.** Phân biệt no workflow/no agent/exclusion/inbox/quyền/lock. Gắn owner dữ liệu/configuration cụ thể.

**Bước 6 — Sửa có trace.** DATA-F15 hoặc owner tương ứng sửa nguồn đúng phạm vi. Đọc lại dữ liệu; không sửa amount để kích restart ngoài ý định.

**Bước 7 — Recovery được hỗ trợ.** ADM-F15 dùng action phù hợp, ghi before/after và các IDs. Nếu vẫn lỗi, giữ lần thử và chẩn đoán tiếp; không chuyển optional để làm hết error.

**Bước 8 — Thử substitute/forward bằng account thật.** Kiểm scope, hiệu lực, visibility, object detail, action và actual processor. Tách planned/unplanned/forward trong report.

**Bước 9 — Hoàn tất step sau và đọc lại PO.** Kiểm đủ approvals, người độc lập theo policy, amount không đổi, status đồng bộ và output thử nếu có.

**Bước 10 — Bàn giao.** Ghi PASS/FAIL/BLOCKED/NOT RUN theo từng mục, links/references evidence và ngoại lệ còn lại. Không ghi “workflow ổn” chung cho các nhánh chưa chạy.

### 15.3. Mẫu actual ngắn

~~~text
Case/branch:
Environment / app / release:
PO và total:
Scenario / definition / instance:
Step/work item:

Expected recipient:
Actual recipient trước:
Error/status/message:
Data/rule cần sửa:
Actor/time sửa:
Recovery action/actor/time:
Recipient sau recovery:

Substitution/forward mechanism:
Principal:
Substitute/target:
Validity/scope/activation:
Actual processor:
Decision/comment/time:
PO status/amount sau:
History trước đó giữ thế nào:

PASS / FAIL / BLOCKED / NOT RUN:
Evidence:
Owner ngoại lệ:
~~~
## 16. Chẩn đoán triệu chứng và phân loại kết quả

### 16.1. Bảng triage

| Triệu chứng | Kiểm đầu tiên | Tránh xử lý sai |
|---|---|---|
| PO In Approval, không thấy instance phù hợp | Workflow activation/start/order/validity và scope object | Không tạo substitute rồi coi đã sửa workflow selection |
| Instance có agent error bước 1 | Rule manager, initiator, employee/user mapping | Không sửa finance team nếu bước 1 không dùng team |
| Rule có user nhưng sau exclusion rỗng | Creator/restricted agents và filter | Không bỏ self-approval control chỉ để hết lỗi |
| Có task cho MGR nhưng SUB không thấy | Rule planned/unplanned, scope, dates, takeover, claim | Không đổi manager hierarchy chỉ vì nghỉ phép |
| Planned rule hết hạn, task vẫn ở SUB | Task đã claim trước end hay task mới? | Không gọi mọi task retained là lỗi expiry |
| Unplanned nominee chưa thấy task | Đã takeover đúng principal chưa? | Không post decision bằng account principal |
| User có task nhưng không mở được PO | Object/action authorization, system/client và user mapping | Không tự cấp role admin toàn quyền |
| People picker Forward không ra target | Search/allowed recipients/service và context | Không kết luận agent rule ban đầu rỗng |
| Hai người thấy cùng task | Shared recipient, claim và one/all semantics | Không đếm thành hai approvals |
| SUB approve nhưng report ghi MGR thực hiện | Mapping principal/actual processor và log source | Không sửa log gốc để “đẹp” report |
| Step 1 approved, step 2 không agent | Finance rule/master và history step 1 | Không restart toàn bộ ngay để che step 2 |
| Approver action xong nhưng PO chưa approved | Runtime sau decision, lock/update error | Không giả no-agent khi agent đã xử lý |
| Email không tới nhưng task có | Email address/transmission và notification settings | Không sửa recipients chỉ vì lỗi mail |
| Không có cảnh báo cho admin khi no-agent | Cấu hình notification/admin team/function và quyền | Không coi lỗi không tồn tại chỉ vì không ai nhận mail |
| Workflow canceled, PO vẫn pending | Business status và flow hủy/rút phù hợp | Không đánh completed chỉ vì runtime hết active |
| Retry tạo nhiều records | Parent/child work items, instances, log events và actual decisions | Không xóa các dòng lỗi trước khi phân loại |
| Review task có người nhưng approval task không có | Task type và recipient rule riêng | Không dùng reviewer thay approver |
| Current PO amount khác amount ở baseline | Change documents và restart/reapproval context | Không gán decision cũ cho nội dung mới |
| Một user approve hai steps cần độc lập | Actual processors, substitution overlap và policy | Không coi hai step names tự bảo đảm hai người |
| Custom rule trả user sai loại ID | Input/output mapping và interface yêu cầu | Không nhập email/display name tùy ý vào approver list |

Khi triage no-agent, admin notification là một control riêng: người nhận cảnh báo phải được cấu hình đúng, không tự xuất hiện vì có một user tên “administrator”.

### 16.2. PASS, FAIL, BLOCKED và NOT RUN

- **PASS:** preconditions đủ, actual đạt expected theo policy và evidence truy được.
- **FAIL:** đủ điều kiện nhưng routing, thẩm quyền, history hoặc business outcome không đạt.
- **BLOCKED:** thiếu điều kiện cần để chạy/đánh giá, như không có account substitute hoặc không có quyền đọc runtime evidence cần thiết.
- **NOT RUN:** chưa thực hiện.

Nếu case yêu cầu actual processor là SUB-F15 nhưng evidence chỉ có tên principal, chưa đủ để kết luận PASS. Cần bổ sung nguồn log/runtime hoặc làm rõ dữ liệu; không tự điền actual processor từ suy luận.

Nếu account BAD-F15 có thể approve trái policy, đó là FAIL/control gap trong scope test, không phải PASS chỉ vì hệ thống trả action success.

### 16.3. Mẫu defect có thể giao xử lý

~~~text
Title: [branch][step] Hành vi sai quan sát được
Environment / product / release / app:
PO / amount / creator / initiator:
Scenario / definition / instance / work item:
Preconditions:
Action và actor:
Expected theo policy:
Actual:
Recipient/principal/substitute/actual processor:
Message/status/timezone:
Data/config trước-sau:
History và business status:
Impact:
Evidence:
Owner và bước kiểm tiếp:
~~~

Ví dụ:

~~~text
FIN-ERROR — sửa finance team xong nhưng bước 2 vẫn không có recipient.
Expected: sau recovery được hỗ trợ, FIN-F15 nhận bước 2; decision MGR-F15 giữ nguyên.
Actual: rule vẫn trả rỗng, error lặp lại.
Cần kiểm: responsibility values/function thực sự được scenario dùng và input PO.
~~~

Không ghi “workflow lỗi” mà bỏ object/step/recipient context; owner sẽ khó phân biệt rule rỗng với task đã có nhưng thiếu quyền.

## 17. Ma trận kiểm thử đề xuất cho F15

Đây là **kế hoạch**, không phải kết quả chạy. Mỗi nhánh dùng clone/baseline và accounts phù hợp; không cộng các nhánh vào một PO rồi suy history chung.

| ID | Ca kiểm | Expected trọng tâm theo lab | Evidence |
|---|---|---|---|
| T01 | CONTROL baseline 150 triệu, routing đúng | Manager rồi finance, hai người khác nhau | E-BASE, E-DEF, E-DEC |
| T02 | MAIN thiếu manager relationship | Step 1 mandatory không có agent hợp lệ; chưa approved | E-DATA0, E-ERR |
| T03 | MAIN có planned MGR→SUB nhưng rule manager rỗng | Không coi SUB tự là recipient của rule rỗng | E-SUB, E-ERR, E-INBOX |
| T04 | DATA sửa BUY→MGR | Dữ liệu đúng, actor/time và mapping truy được; PO không đổi | E-FIX, E-BASE |
| T05 | Resume/execute lỗi sau T04 | Agent trảMGR, task hợp lệ; chưa tự approve | E-REC |
| T06 | SUB xử lý trong planned period | Actual processor SUB, principal MGR và scope rõ | E-SUB, E-DEC |
| T07 | Finance sau T06 | FIN nhận step 2, đủ hai decisions trước final approval | E-DEC, E-PO |
| T08 | FIN-ERROR sau manager đã approve | Giữ decision MGR; step 2 lỗi recipient riêng | E-ERR, E-HIST |
| T09 | Sửa finance team và recovery | FIN nhận step 2; không rewrite decision trước thành admin | E-FIX, E-REC, E-HIST |
| T10 | Planned trước start | Task mới không vào do rule chưa hiệu lực | E-SUB, E-INBOX |
| T11 | Planned trong khoảng | Task thuộc profile được thay, object/action dùng được | E-INBOX, E-DEC |
| T12 | Planned sau end với task mới | Không tiếp tục nhận do rule hết hạn | E-SUB, source task ID |
| T13 | Task đã claim trước planned end | Kiểm retained task riêng, policy xử lý sau end rõ | Claim/history/time |
| T14 | Unplanned nominee chưa takeover | Không coi task phải tự được nhận | E-SUB, E-INBOX |
| T15 | Unplanned takeover đúng principal | FIN-S15 nhận/xử lý finance task trong scope | E-SUB, E-DEC |
| T16 | Stop receiving unplanned | Kiểm task mới và task claimed riêng | Rule state và task IDs |
| T17 | Profile không bao gồm PO approval | Không coi rule đã bao phủ task; phát hiện scope mismatch | Task/profile evidence |
| T18 | Substitute thiếu object/action quyền | Phát hiện visibility khác processing; không dùng admin thay | Authorization/message |
| T19 | Forward finance task tới FIN-S15 hợp lệ | Trace forward actor/target; actual decision FIN-S15 | E-REC, E-DEC |
| T20 | Forward tới BAD ngoài thẩm quyền | Control ngăn decision trái policy; nếu không, FAIL/gap | Target/action results |
| T21 | Rule trả creator, exclusion bật | Không có self-approval hợp lệ; giữ reason excluded | Candidate/filter/error |
| T22 | Substitute cũng là creator | Kiểm policy và behavior; không dùng proxy né exclusion | Identity/rule/decision |
| T23 | SUB đồng thời là finance actual processor | Phát hiện vi phạm hai người độc lập theo policy | Actual processors |
| T24 | MGR và SUB cùng mở task | Final decision/status nhất quán, không tính hai approvals từ UI cũ | Work item/event log |
| T25 | Multiple recipients, one/all được chuẩn bị | Hành vi đúng semantics, không đếm số inbox entries | Step definition/runtime |
| T26 | REVIEW có task theo dõi | Reviewer không thay approval step | Task type/result |
| T27 | Optional clone có no-agent | Quan sát skip/automatic outcome theo product; không dùng làm pass mandatory case | Definition/log/PO |
| T28 | Không workflow phù hợp | Chẩn đoán selection; không nhầm agent error | Start/order/instance evidence |
| T29 | Lỗi lock sau approver action | Giữ decision; recovery đúng loại lỗi, không route người khác vô cớ | Error và post-decision log |
| T30 | Cancel runtime clone | Kiểm PO status riêng; không coi đã reject/approved | E-PO, E-HIST |
| T31 | PO amount thay đổi trong lúc error | Có change/version/reapproval context đúng; không gán approval cũ mù quáng | PO changes và instances |
| T32 | Email lỗi nhưng task vẫn tồn tại | Tách mail/transmission với routing và decision | Mail status, E-INBOX |
| T33 | Log UTC và UI UTC+7 | Timeline cùng chuẩn, thứ tự sự kiện đúng | E-HIST/timezone |
| T34 | Join 2 items × nhiều events/notifications | Không nhân số decisions theo dòng join | Keys/grain/source totals |
| T35 | Clone total 100 triệu | Manager áp dụng, finance không áp dụng theo policy | Conditions, E-DEC |
| T36 | Clone total 101 triệu | Cần manager và finance; không làm tròn xuống 100 | Amount/route |
| T37 | Custom rule lỗi/empty/duplicate users | Phân loại output và exclusions; không fallback admin mặc định | Input/output trace |
| T38 | Nhiều retries sau data fix | Mỗi lần có kết quả; không tạo decisions song song/trùng | E-REC, E-HIST |
| T39 | Account có tên hiển thị giống nhau | Identity theo user ID chính xác | User mapping, actor IDs |
| T40 | Definition mới, instance cũ đang lỗi | Không suy instance tự đổi; recovery/reference rõ | Definition/instance linkage |

T27 là ca hiểu behavior optional ở clone riêng, không phải đề xuất đổi production policy. T30 cũng cần môi trường thử và expected business status được chốt trước; không cancel instance đang dùng của người khác.

Một số ca âm có kết quả phụ thuộc configuration. Expected policy phải được owner xác nhận; ca kiểm vẫn hữu ích khi phát hiện control chưa được thực thi, không cần bịa một error number chung để gọi đó là kiểm thử.

## 18. Bài tập độc lập và phần tự đối chiếu

### 18.1. Dữ kiện dùng trong bài tập

Mọi mã dưới đây là nhãn giả lập. Mỗi câu độc lập; không cộng decisions hoặc thời gian giữa các câu.

Chính sách:

- Net PO >0 cần manager của initiator.
- Net PO >100.000.000 VND cần thêm finance.
- Các bước áp dụng là mandatory.
- Creator không tự approve.
- Khi có hai bước, cần hai actual processors có thẩm quyền khác nhau.
- Substitution phải có principal hợp lệ, scope và hiệu lực.
- Admin recovery không thay approval nghiệp vụ.
- Không có tax/FX/freight; không có GR/invoice/payment.
- Các amounts là total net PO, không riêng delta.

Mỗi câu yêu cầu nêu: chẩn đoán/hành động, số bước hoặc số decision hợp lệ khi có thể tính, evidence còn cần và trạng thái có thể kết luận.

### 18.2. Đề bài

**A — Rule rỗng nhưng có substitute.** PO 150 triệu, initiator BUY-A. Step 1 dùng manager, dữ liệu BUY-A chưa có manager. Có planned rule MGR-A→SUB-A đang hiệu lực. SUB-A không thấy task. Có đủ căn cứ sửa inbox của SUB-A hoặc chọn auto approve không? Cần sửa và đọc lại gì?

**B — Đúng ngưỡng.** PO gồm item 10 là 80 triệu và item 20 là 20 triệu, total 100 triệu. Manager đã approve. Finance step condition là total>100 triệu. Không có finance task. Đây có phải no-agent defect không? Nếu item 20 đổi thành 21 triệu, cần route thế nào?

**C — Manager đã duyệt, finance thiếu người.** PO 150 triệu; MGR-C approve bước 1 lúc 09:10. Step 2 finance mandatory trả rỗng. Admin sửa team lúc 09:30 rồi resume. Sau đó FIN-C approve lúc 09:50. Những actors nào là approvers? Cần giữ gì để chứng minh step 1 không bị viết lại?

**D — Planned expiry và task đã claim.** Planned rule MGR-D→SUB-D có hiệu lực 10–12/08. TaskX được SUB-D claim ngày 12/08 trước khi rule kết thúc. TaskY mới phát sinh ngày 13/08. Cần đặt expected X/Y khác nhau thế nào? Có thể kết luận mọi task của SUB-D đều phải biến mất ngày 13/08 không?

**E — Unplanned chưa nhận xử lý.** Finance rule trả FIN-E. Có unplanned nominee FIN-E→FIN-S nhưng FIN-S chưa takeover. Không có task trong inbox FIN-S. Sau takeover đúng principal, FIN-S thấy và approve. Actual processor là ai, và evidence nào chứng minh đây là substitution chứ không phải đổi finance recipient?

**F — Hai steps, một người.** PO 150 triệu. Manager rule trả MGR-F, planned substitute là FIN-F. FIN-F approve manager step thay MGR-F, rồi cũng approve finance step với vai finance trực tiếp. Workflow kỹ thuật completed. Theo policy hai người độc lập, ca có đạt không? Có bao nhiêu steps và bao nhiêu actual processors duy nhất?

**G — Đếm dòng history.** PO có 2 items. Một work item manager có 3 log events: created, claimed, approved. Có 2 notification attempts. Report join không kiểm grain tạo 12 dòng cho cùng source. Finance có 1 approval riêng. Có thể kết luận 13 approvals không? Cần đếm theo dữ liệu nào?

**H — Timeline.** Error agent 09:00; owner nhận cảnh báo 09:05; data fixed 09:20; recovery có recipient 09:30; substitute approve 09:40; finance approve 10:00, cùng ngày UTC+7. Tính lỗi→recovery, recovery→manager decision và submit/error→final. Đổi 09:00 local sang UTC.

**I — UI hiện giá mới.** PO V0 là 150 triệu. Manager đã approve V0, step 2 lỗi agent. Buyer tăng total lên 180 triệu theo một business change. Hôm sau My Inbox hiện 180 triệu. Có thể lấy ảnh đó chứng minh manager đã duyệt 180 triệu không? Cần nguồn và đánh giá nào?

**J — Decision xong nhưng update lỗi.** FIN-J đã approve task cuối; log có decision rồi phát sinh lock/update error. PO vẫn In Approval. Có nên gán substitute mới vì “không có người nhận”? Cần giữ và xử lý theo lớp nào?

### 18.3. Tự đối chiếu

Dừng tại đây nếu muốn tự giải.

| Câu | Điểm đối chiếu chính |
|---|---|
| A | Đây trước hết là thiếu manager agent, chưa đủ điều kiện cho rule thay MGR-A được dùng. Sửa dữ liệu/rule đúng owner, giữ error, recovery rồi kiểm principal/substitute/actual processor. Không auto approve bước mandatory. |
| B |80 + 20 = 100 triệu; chỉ manager theo policy, finance condition false không phải no-agent. Đổi 20→21 làm total 101 triệu, cần manager và finance theo change/reapproval design. |
| C |MGR-C và FIN-C là hai approvers; admin là recovery actor. Giữ decision MGR-C/time/comment/work item trước lỗi và nối instance/step sau resume, không sửa history thành admin approve. |
| D |TaskY mới sau expiry không tiếp tục nhận do rule đã hết hạn. TaskX đã claim cần kiểm retained behavior và policy xử lý riêng; không kết luận tất cả biến mất. |
| E |Actual processor FIN-S; principal FIN-E. Giữ finance rule trả FIN-E, nominee/takeover scope/time, source task và decision FIN-S; không chỉ giữ ảnh task cuối. |
| F |Có 2 approval steps nhưng chỉ 1 actual processor duy nhất FIN-F; không đạt policy hai người độc lập dù runtime completed. |
| G |12 dòng join không phải 12 decisions. Trong dữ kiện có 1 manager approval và 1 finance approval, tổng 2 human decisions; cần key/action/result và mapping work item. |
| H |Lỗi→recovery 30 phút; recovery→manager 10 phút; tổng tới final 60 phút;09:00 UTC+7 là 02:00 UTC cùng ngày. |
| I |Không. Current values không chứng minh nội dung lúc decision cũ; cần baseline/change documents, timestamps, workflow instances và restart/reapproval assessment. |
| J |Không chẩn đoán no-agent khi đã có actor/decision. Giữ post-decision error, giải quyết lock/update và dùng recovery phù hợp; đọc lại PO/workflow sau. |

Trong B và I, khi PO thay đổi, bài tập không cho một đáp án chung rằng decision cũ chắc chắn giữ hoặc chắc chắn bị xóa. Phải áp conditions/restart và policy của thiết kế, giữ đúng nội dung đã được duyệt. Mục tiêu là không suy từ current UI.

Trong F, việc FIN-F có hai vai trò chưa tự đáp ứng yêu cầu “hai người”. Nếu tổ chức muốn cho phép một người thực hiện cả hai trong trường hợp đặc biệt, đó phải là policy khác được xác nhận và test riêng; không đổi policy giữa lúc kết luận ca.

### 18.4. Bài thực hành viết defect ngắn

Chọn một trong ba actual giả lập:

1. MAIN đã sửa manager nhưng resume vẫn trả rỗng.
2. SUB approve đúng task nhưng report audit ghi actual processor làMGR.
3. Finance no-agent bị skip do step được đặt optional trái policy lab.

Viết defect theo mẫu ở phần 16.3: có PO/step/instance, expected/actual, actor/recipient, data/config liên quan và evidence. Không chỉ viết “sửa workflow”.

Mẫu gợi ý cho actual 2:

~~~text
Title: F15 audit report ghi principal thay actual processor.
Expected: principal MGR-F15, actual processor SUB-F15 cho manager decision.
Actual: report chỉ ghi MGR-F15 ở cột người thao tác, không có SUB-F15.
Evidence: source task history/decision SUB-F15, substitution rule, report row/key.
Impact: không truy được người thực hiện thật trong báo cáo.
Owner: report mapping/audit data owner; chưa kết luận log SAP gốc sai.
~~~

Một lỗi report không tự là lỗi workflow routing. Giữ source log để biết cần sửa dữ liệu tổng hợp hay cơ chế workflow.

## 19. Tiêu chí nghiệm thu và bàn giao

### 19.1. Điều kiện đóng một ca no-agent có substitute

Một ca chỉ đủ kết luận hoàn tất khi:

1. Xác định được lỗi nằm ở workflow selection, step applicability, agent rule/filter hay inbox/quyền.
2. Có evidence trước sửa và owner dữ liệu/configuration rõ.
3. Rule sau correction trả đúng principal/recipient hợp lệ.
4. Recovery action phù hợp, có before/after và liên hệ instance/work item.
5. Substitution hoặc forwarding được gọi đúng cơ chế, có scope/thời gian/thẩm quyền.
6. Actual processor truy được bằng account thật; không chỉ có tên principal.
7. Đủ các approvals áp dụng, không skip mandatory hoặc tự approve để hết lỗi.
8. Phân tách nhiệm vụ và số người độc lập đạt policy.
9. Decision trước lỗi và toàn bộ lỗi/retry còn truy được.
10. PO status/critical fields được đọc lại, không có thay đổi ngoài scope.
11. Các ngoại lệ còn lại có owner; phần chưa chạy không bị ghi PASS.

Không bắt buộc mọi ca dùng substitute. Nếu agent được sửa và approver chính xử lý, đó là một ca recovery hợp lệ nhưng không thay cho kết quả kiểm substitution.

### 19.2. Mẫu bàn giao cuối

~~~text
Case/branch:
Environment / product / release / app:
PO / amount / critical fields:
Creator / initiator:
Scenario / definition / instance:

Nguyên nhân không có người nhận:
Step/work item và error:
Data/config correction:
Owner/actor/time:
Recovery action và kết quả:

Rule recipient/principal:
Substitution/forward mechanism:
Substitute/target và thẩm quyền:
Validity/profile/activation:
Actual processors và decisions:
Prior decisions được giữ:
Error/retry history:
PO status sau:

Expected vs actual:
PASS / FAIL / BLOCKED / NOT RUN:
Evidence references:
Ngoại lệ / owner / việc còn lại:
~~~

Bàn giao cho buyer cần business status và nội dung có hiệu lực. Bàn giao cho data owner cần rule input/master sai. Bàn giao cho admin cần runtime/error/recovery references. Bàn giao cho kiểm soát cần actual processor, thẩm quyền và lịch sử đủ truy.

Một ảnh “Approved” cuối cùng không thay được cả bốn nhu cầu đó.

### 19.3. Câu hỏi tự kiểm trước khi ký kết quả

- Tôi có nhầm người không thấy task với hệ thống chưa xác định được agent không?
- Rule đã trả principal trước khi kỳ vọng substitution hoạt động chưa?
- Tôi đang dùng đúng scenario/app/release cho PO này chưa?
- Người thay có đúng scope và hiệu lực, hay mới chỉ được ghi làm nominee?
- Task mới sau expiry có bị nhầm với task đã claim không?
- Actual processor là ai, và tôi có evidence trực tiếp không?
- Forwarding có bị ghi nhầm là substitution không?
- Admin recovery có bị đếm thành business approval không?
- Một người có đang hoàn tất hai bước mà policy cần hai người không?
- Tôi có giữ decision trước lỗi, error/retry và nội dung PO liên quan không?
- Runtime cuối và PO status có cùng phản ánh kết quả nghiệp vụ không?

## 20. Tài liệu tham khảo và cách áp dụng

Chọn đúng product/deployment/release trên trang tài liệu. Các mã F15, ngưỡng 100 triệu, yêu cầu hai người độc lập và timeline là fixture học tập của bài.

- [Flexible Workflow — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/10e7e36908184328aab7d5007d9ecb13.html): mô hình flexible workflow và các action My Inbox.
- [Manage Workflows for Purchase Orders — SAP S/4HANA Cloud](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/46c9e5b6ba7a4feeb920ca1cbad68c73.html): workflow PO, recipient options và agent determination.
- [Manage Workflows for Purchase Orders — SAP S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/46c9e5b6ba7a4feeb920ca1cbad68c73.html): step properties, optional steps và exclusions trong phạm vi trang.
- [Create and Manage Substitution Rules — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/2c950e3d77504dd2a5dde48cdd4d43c4.html): planned/unplanned và behavior claimed tasks.
- [Setting up Configuration for Workflows — SAP Learning](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/setting-up-configuration-for-workflows_ccda4a49-7250-4659-a985-32a357b98596): dữ liệu manager relationships và teams.
- [Troubleshooting Flexible Workflow — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/33a30b68a1ad4febb90418de7fc45ddd.html): công cụ lỗi/runtime và hướng recovery.
- [FAQ About Purchase Order — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/e099f7fc66a54731b0373a434cf81f9b.html): comments và lịch sử thay đổi PO.
- [KBA 3066568 — Document status is In approval when workflow status is error](https://userapps.support.sap.com/sap/support/knowledge/en/3066568): ví dụ lỗi lock/update và Resume after error.
- [KBA 3625737 — Approvers determined are restricted agents and have been excluded](https://userapps.support.sap.com/sap/support/knowledge/en/3625737): ví dụ agent bị loại do creator exclusion.
- [KBA 3439512 — Approver Assigned in Manage Teams and Responsibility is not working as Expected](https://userapps.support.sap.com/sap/support/knowledge/en/3439512): lưu ý phạm vi responsibility attributes của PO trong phiên bản được mô tả.
- [KBA 3718235 — Substitutes unable to Post Goods Receipt in Confirm Receipt of Goods – New](https://userapps.support.sap.com/sap/support/knowledge/en/3718235): phân biệt workflow substitution và transactional access trong Public Cloud.

Một nguồn mô tả chức năng không thay cho evidence của tenant. Kết luận thực hành phải dựa vào readback, runtime/decision history, user đúng danh tính và PO đúng nội dung tại thời điểm liên quan.
