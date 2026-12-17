# Kiểm tra quyền hưởng phúc lợi, khoản lương định kỳ và khoản một lần khi trạng thái việc làm thay đổi

## 1. Mục tiêu: kiểm tra từng quyền lợi theo đúng trạng thái và thời gian

Một nhân viên chuyển sang nghỉ không lương nhưng vẫn nhìn thấy mức lương cơ bản trong Compensation Information. Đây chưa chắc là lỗi trả lương. Record đó có thể lưu mức lương hợp đồng, còn số tiền thực trả trong kỳ do payroll tính theo thời gian nghỉ. Ngược lại, nhân viên đã thôi việc vẫn có thể được xử lý một khoản thưởng đã được hưởng trước ngày chấm dứt, nếu chính sách và kênh xử lý cho phép.

Không thể quyết định mọi quyền lợi chỉ bằng một nhãn Active/Inactive. Cần xác định trạng thái của employment nào, tại ngày nào, quyền lợi nào, cơ sở đủ điều kiện nào và bước xử lý nào đã hoàn tất.

Bài thuộc chương **Vòng đời nhân sự** của **SAP_FUNCTIONAL**. Trọng tâm là kiểm chứng dữ liệu và quy trình SAP SuccessFactors Employee Central, Global Benefits, recurring pay components và One-Time Payments khi có nghỉ phép, nghỉ không lương, trở lại làm việc, chấm dứt hoặc tuyển lại. Các điểm liên quan payroll, nhà cung cấp phúc lợi và kế toán được dùng để xác định giới hạn của bằng chứng.

Sau bài học, người học cần có khả năng:

- Tách employee status, trạng thái tài khoản người dùng và trạng thái của một quyền lợi.
- Phân biệt eligibility, entitlement, enrollment, claim, pay component và tiền đã thanh toán.
- Chọn đúng ngày đánh giá cho quyền hưởng, thời gian bảo hiểm, khoản định kỳ và khoản một lần.
- Kiểm recurring rate khác với số tiền payroll tính cho một phần kỳ hoặc kỳ nghỉ không lương.
- Theo dõi quyền lợi đã hưởng trước khi mất điều kiện, thay vì xóa hoặc khôi phục hàng loạt.
- Kiểm các record tương lai, return to work, termination và rehire để tránh trả trùng hoặc tiếp tục trả sai.
- Truy sai lệch từ employee records, eligibility rules, enrollment/event logs đến dữ liệu payroll/tích hợp trong phạm vi được giao.

Các policies, mã và số tiền trong bài là **giả định học tập**, không phải mặc định SAP hoặc quy định bắt buộc. Không có PRACTICE_CONTEXT riêng được giao. Các ca độc lập không cộng dữ liệu với nhau. Bài không xác định quyền lợi pháp lý thực tế tại một quốc gia; trong công việc, sử dụng chính sách và quy định đã được tổ chức xác nhận.

Các thao tác chỉ được thử trên dữ liệu mẫu và môi trường được phép. Tên công cụ/chức năng có thể khác theo release, quyền và phạm vi đã triển khai; cần xác nhận khả năng hiện hành trước khi dùng.

## 2. Sáu lớp thông tin thường bị gọi chung là “quyền lợi”

| Lớp | Câu hỏi nó trả lời | Ví dụ giả định |
|---|---|---|
| Eligibility | Người này có đủ điều kiện cho benefit hoặc khoản này tại ngày đánh giá không? | Được tham gia medical plan trong thời gian nghỉ được duyệt |
| Entitlement | Đủ điều kiện với mức/hạn mức nào? | Hạn mức hoàn trả6triệu/năm |
| Enrollment/coverage | Đã đăng ký/được ghi nhận tham gia và được bảo vệ từ ngày nào đến ngày nào? | Medical coverage còn đến30/09 |
| Claim/payment request | Đã yêu cầu hoàn trả hoặc chi một khoản cụ thể chưa, đang ở trạng thái nào? | Claim0,8triệu đang chờ duyệt |
| Pay/deduction record | Dữ liệu nào được chuyển làm đầu vào tính trả/khấu trừ? | Recurring allowance1,5triệu/tháng hoặc one-time award3triệu |
| Actual processing | Payroll/provider/payment/FI đã xử lý gì? | Payroll result, chứng từ thanh toán, phản hồi nhà bảo hiểm |

Một nhân viên có thể eligible nhưng chưa enroll; đã enroll nhưng thay đổi đang pending approval; có claim approved nhưng chưa thanh toán; có recurring record nhưng payroll trả0 trong kỳ nghỉ. Mỗi lớp cần bằng chứng riêng.

### 2.1. Eligible không tự đồng nghĩa đã được tham gia

Một benefit có thể yêu cầu enrollment, có window và workflow. Nếu người dùng chỉ lưu lựa chọn nhưng chưa submit, hoặc workflow chưa được duyệt, không coi enrollment cuối đã active. SAP mô tả review/submit và approval trong luồng enrollment có cấu hình workflow. [SAP – Review Your Benefits](https://help.sap.com/docs/successfactors-employee-central/implementing-global-benefits/f2ba4655e6514b2eb0fa5ba48e0505a4.html).

Một số benefits không yêu cầu enrollment như cách của insurance/savings plan; cần đọc benefit type và thiết kế. Không ép mọi quyền lợi vào cùng một màn hình enrollment rồi kết luận thiếu record.

### 2.2. Enrollment không tự là khoản lương

Bảo hiểm y tế do công ty tài trợ có thể là chi phí trả nhà cung cấp, không phải một khoản tiền lương cộng vào bank transfer của nhân viên. Nhân viên cũng có thể đóng một phần contribution; đó là dữ liệu khấu trừ hoặc thu hồi theo thiết kế, không phải cùng một earning.

Nếu một benefit allowance được cấu hình tạo pay record, cần biết record nào được sinh và hệ thống nào sở hữu nó. Không nhập thêm pay component thủ công cho cùng khoản khi benefit integration đã tạo dữ liệu, vì có thể trả trùng.

### 2.3. Entitlement không phải tiền sẵn có để trả toàn bộ

Hạn mức hoàn trả6triệu/năm không có nghĩa phải trả6triệu ngay khi nhân viên eligible. Cần claim đủ điều kiện, phê duyệt và kiểm hạn mức theo các trạng thái được tính. Pending claim có giữ chỗ hạn mức hay không là một quyết định/thiết kế cụ thể, không áp quy tắc chung cho mọi benefit.

Đối với insurance, coverage amount cũng không tự là số tiền công ty phải chuyển cho nhân viên. Phân biệt coverage, premium, contribution và reimbursement amount.

## 3. Đọc đúng trạng thái của đúng employment

### 3.1. Employee status và user status không phải cùng câu hỏi

Employee status trong Job Information gắn với các sự kiện như Active, Paid Leave, Unpaid Leave hoặc Terminated theo cấu hình chuẩn và event reason phù hợp. User/basic-user status liên quan quyền hoạt động trong nền tảng và các cơ chế đồng bộ; không dùng nó thay chính sách eligibility.

SAP mô tả Paid Leave và Unpaid Leave có thể vẫn được phản ánh là active employment/basic-user status trong mapping nền tảng. Vì vậy, “user còn active” không chứng minh người đó đang làm việc có hưởng đủ các khoản. [SAP – Picklist Configuration for Employee Status and Job Relationship Type](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/b14dd15ca58f43e0856184a740a4b212/e2aa8c2584e24125a4b327420cecebd9.html?locale=en-US).

Không tự sửa external codes của status picklist hoặc đặt một employment terminated thành Active để một payment được lưu. Nếu hệ thống không cho xử lý khoản đã được hưởng sau termination, cần kênh/quy trình post-termination payment được hỗ trợ, không làm sai trạng thái việc làm.

### 3.2. Event reason là nguồn xác định trạng thái, không chỉ là nhãn báo cáo

Đọc event, event reason, status kết quả và effective date của Job Information. Với Leave of Absence và Return to Work, kiểm luồng Time Off/EC được triển khai thay vì nhập một status tùy ý để làm phép thử.

Nếu leave request mới pending, phải xác định nó đã tạo effective records nào theo chức năng và thời điểm nào được policy dùng. Không báo “đã nghỉ không lương” chỉ từ đề xuất chưa được duyệt hoặc một draft.

### 3.3. Một người có thể có nhiều employments

Nếu có concurrent employment hoặc global assignment, eligibility/payment phải xác định đúng employment/assignment và quy tắc benefits. Một người active ở employment khác không tự kéo dài mọi quyền lợi của employment đã chấm dứt.

Các ca số học chính của bài chỉ có một employment. Khi mở rộng sang mô hình nhiều employment, cần khóa person ID, employment/assignment ID, legal entity và benefit ownership để tránh trùng enrollment hoặc payment.

### 3.4. Trạng thái là một yếu tố, không phải toàn bộ eligibility rule

Rule có thể phụ thuộc legal entity, employee class, job level, location, FTE, service date, country/region hoặc dữ liệu dependents theo benefit. Phải kiểm rule đang đọc trường nào, ở ngày nào, có giá trị thiếu và nhánh mặc định ra sao.

Người Active nhưng FTE thấp hơn ngưỡng có thể không eligible theo policy. Người Unpaid Leave có thể vẫn được duy trì medical coverage theo policy riêng. Không áp “A=true, mọi trạng thái khác=false” cho mọi quyền lợi.

## 4. Lịch ngày quyết định kết quả

### 4.1. Danh sách ngày cần phân biệt

| Ngày/mốc | Ý nghĩa cần kiểm |
|---|---|
| Event effective date | Từ khi employment/job record thay đổi theo giao dịch |
| Leave start/end và return date | Khoảng nghỉ và ngày quay lại làm việc theo quy trình |
| Eligibility evaluation/base date | Ngày được rule/job dùng để đánh giá điều kiện |
| Eligibility start/loss date | Khi quyền đủ điều kiện bắt đầu hoặc mất theo policy |
| Enrollment window | Khoảng được phép thực hiện lựa chọn/đăng ký |
| Coverage start/end | Khoảng bảo vệ/tham gia thực tế được duyệt |
| Service/expense date của claim | Khi phát sinh chi phí/sự kiện được xin hoàn trả |
| Claim submission/approval date | Khi nộp và khi quyết định claim |
| Recurring effective start/end | Khoảng hiệu lực dữ liệu khoản định kỳ |
| One-time pay date/reference | Ngày và khóa của record một lần theo chức năng |
| Payroll period/cutoff/payday | Kỳ tính, chốt dữ liệu và ngày chi thực |
| Salary/benefits/payroll end dates | Các mốc termination liên quan theo thiết kế |
| Replication/processing timestamp | Khi dữ liệu được gửi/nhận, không tự là ngày quyền lợi |

Không dùng ngày submit claim thay cho service date nếu policy kiểm thời điểm phát sinh chi phí. Không dùng payday thay cho ngày earning được hưởng khi policy cho phép chi khoản đã phát sinh trước termination.

### 4.2. Ngày cuối cùng được hưởng phải được mô tả rõ

Khi policy nói “đến20/09”, phải xác định ngày20/09 có được bao gồm không. Khi một record dừng từ21/09, số ngày có quyền có thể là01–20/09 theo dữ kiện. Nếu dùng end-dated recurring component, phải kiểm hệ thống thể hiện time slices và ngày loại bỏ như thế nào; không mặc định trừ một ngày theo thói quen.

Termination date, last date worked, Job Information status record và benefits end date có thể không trùng vì ý nghĩa khác nhau. Chỉ kết luận các ngày cần giống khi policy và kịch bản thực sự yêu cầu.

### 4.3. Future-dated và backdated events

Sự kiện đã approved nhưng effective ở tương lai cần đọc future records. Một current view chưa đổi trướcD không chứng minh rule không chạy. Ngược lại, một backdated termination có thể yêu cầu đánh giá lại enrollment, recurring inputs và payroll đã chốt; không tự coi nó chỉ ảnh hưởng tương lai.

Chốt cutoff của phép kiểm. Báo cáo đã refresh trước event-processing job có thể chưa phản ánh kết quả mới; cần phân biệt dữ liệu pending xử lý với mất quyền do rule.

### 4.4. Không lấy ngày có sẵn làm policy thay thế

Các trường như Benefits End Date hoặc Salary End Date có thể cần được nhập/derive theo cấu hình. Chỉ nhìn thấy trường có giá trị không chứng minh mọi enrollment, deduction hoặc payroll record đã được delimit. Phải lần theo cơ chế sử dụng trường đó và readback từng lớp liên quan.

## 5. Khoản định kỳ: kiểm rate, hiệu lực và cơ chế tính trả

### 5.1. Recurring amount khác payroll amount của kỳ

Compensation Information có thể lưu mức lương hợp đồng30triệuVND/tháng. Payroll có thể áp unpaid absence, proration, salary continuation hoặc quy tắc khác để ra amount thực trả. Không cần đổi mức lương hợp đồng thành0 nếu thiết kế đúng là giữ rate và dùng absence/status để tính.

Ngược lại, một allowance chỉ được hưởng khi đang làm việc có thể được delimit/resume theo effective records nếu đó là thiết kế. Không có một cách xử lý chung “mọi recurring component đều giữ” hoặc “mọi component đều đặt0”.

### 5.2. Tách earning, target và deduction

Một recurring pay component có thể có loại amount/percentage/number và vai trò khác nhau. Recurring deduction cũng có đối tượng/cách duy trì riêng trong những thiết kế được hỗ trợ. Không sửa recurring earning để thu hồi employee premium nếu quy trình đúng là deduction/receivable.

Pay component group/annualized amount là chỉ tiêu tính từ cấu hình, không tự là payroll result đã trả. Monthly rate×12 không phải lương thực nhận cả năm khi có nghỉ không lương, termination giữa năm hoặc thành phần khác.

### 5.3. End-dated payments cần cấu hình và readback

SAP có chức năng thêm end date cho các recurring pay components được enable và cấu hình phù hợp; việc này có thể tạo time slices của Compensation Information. Tài liệu cũng lưu ý thêm/đổi end date không tự kích hoạt rule execution theo chức năng đó. Vì vậy, không dùng “đã đặt end date” làm bằng chứng rằng một eligibility/workflow rule khác đã chạy. [SAP – Adding an End Date to Recurring Pay Components](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-compensation-data/adding-end-date-to-recurring-pay-components).

Kiểm record trước ngày kết thúc, ngày cuối có khoản, ngày đầu không còn khoản và các future records sau đó. Một record tương lai đã tồn tại có thể cần được đánh giá để không khôi phục allowance ngoài ý muốn.

### 5.4. Không sửa master pay component để chặn một người

Pay component definition dùng chung cho nhiều nhân viên/quy trình. Đổi recurring/non-recurring, currency hoặc status của master đang được dùng có thể bị chặn và ảnh hưởng phạm vi rộng. Một nhân viên mất quyền hưởng không có nghĩa phải inactivate pay component toàn công ty.

SAP cung cấp kiểm tra nơi sử dụng và phụ thuộc pay components, gồm pending workflows. Dùng đúng record nhân viên/benefit và quy trình correction, không xóa lịch sử để làm master sửa được. [SAP – Check for Pay Components Already in Use](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-compensation-data/check-for-pay-components-already-in-use?q=prevent).

## 6. Khoản một lần: kiểm điều kiện hưởng và bản ghi riêng

### 6.1. Không có frequency không có nghĩa không cần lịch và khóa

Trong Employee Central, One-Time Payments là nhãn cho non-recurring pay components. Chức năng không dùng frequency/end date như recurring payments; cùng một pay component có thể có nhiều payments trong một ngày. Khi sửa qua import/API, sequence-number có thể là phần cần thiết để phân biệt các records theo cấu hình. [SAP – One-Time Payments](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-compensation-data/non-recurring-pay-components?locale=en-US).

Vì vậy, employee + pay component + pay date không luôn đủ làm khóa chống trùng. Cần giữ sequence hoặc khóa entity theo metadata và business reference của khoản đã được phê duyệt.

### 6.2. Phải biết khoản được hưởng khi nào

Một award có thể dùng ngày đạt điều kiện, ngày quyết định, kỳ earning hoặc ngày chi để đánh giá policy. Không áp chung ngày trả cho mọi loại one-time.

Ví dụ giả định: nhân viên đạt mốc hoàn thành dự án ngày25/06 khi Active, được duyệt award3triệu và pay date25/07. Tháng7 người đó Unpaid Leave. Nếu policy cho phép chi khoản đã được hưởng trước nghỉ, không tự hủy award chỉ vì status tạipay date làU. Nhưng một đề xuất spot award mới trong thời gianU có thể bị chặn theo policy khác.

Các ngày “earned/decision/service period” có thể đến từ hồ sơ phê duyệt hoặc hệ thống nguồn, không nhất thiết đều là trường chuẩn trên One-Time Payments. Test cần nêu nguồn căn cứ; không bịa thêm field chuẩn hoặc coi pay date tự đại diện toàn bộ lịch sử.

### 6.3. Pending, approved, recorded và paid là các mức khác nhau

Đọc request/approval, one-time record và outbound/payroll processing separately. Một record approved chưa có nghĩa bank payment đã thực hiện. Một record đã gửi rồi không được tạo mới lần nữa chỉ vì giao diện EC không có nhãn “paid” theo cách người dùng mong đợi.

Nếu event bị hủy hoặc người dùng withdraw request, cần biết khoản một lần đã chuyển sang payroll chưa. Correction trước khi payroll chốt khác với thu hồi/sửa sau khi đã chi; không xóa EC record để giả sử tiền đã được thu lại.

### 6.4. Không tự xóa mọi khoản tương lai khi termination

Một one-time còn hiệu lực có thể là khoản được hưởng trước termination và trả sau, hoặc là đề xuất phụ thuộc còn làm việc tại một ngày tương lai. Hai trường hợp cần quyết định khác nhau theo policy.

Lập danh sách khoản chưa xử lý, đọc điều kiện và approvals rồi xác định keep/cancel/correct qua kênh hỗ trợ. Không chuyển status employee trở lạiActive để chạy khoản cuối cùng hoặc dùng cùng sequence cho hai awards khác nhau.

## 7. Kiểm eligibility và enrollment trong Global Benefits

### 7.1. Đọc điều kiện, entitlement và ngày rule đánh giá

Với từng benefit trong scope, xác định:

- Legal entities và benefit type.
- Eligibility rule cùng tham số dữ liệu đang đọc.
- Entitlement/contribution rule, currency và kỳ hạn mức.
- Schedule/schedule period, enrollment window và coverage/claim dates.
- Cơ chế manual/auto enrollment, workflow và exceptions.
- Work/life event configuration cùng processing mechanism được triển khai.
- Mapping tạo pay component/deduction hoặc gửi nhà cung cấp nếu có.

Một business rule trả eligible=true chưa chứng minh enrollment tồn tại hoặc coverage được extend đúng. Một enrollment cũ vẫn còn hiển thị cũng chưa chứng minh eligibility được đánh giá lại theo status mới.

### 7.2. Tách evaluation job khỏi xử lý enrollment

SAP có job Evaluate Benefit Eligibility for Employees với các điều kiện cấu hình, bao gồm tham số eligibility, date configuration và caching theo chức năng được nêu. Kết quả phục vụ lưu/đọc eligibility; không coi job này tự thay thế mọi enrollment, claim hoặc payroll processing. [SAP – Evaluate Benefit Eligibility for Employees](https://help.sap.com/docs/successfactors-employee-central/implementing-global-benefits/imputed-income-61ca4484f8824ffda173f3ca7408b192).

Nếu kết quả cache khác expected, kiểm ngày đánh giá, scope legal entity/benefit, dữ liệu nguồn và lần chạy. Không tự chạy job toàn công ty khi chỉ được giao một phạm vi hẹp hoặc gọi không có record eligibility là bằng chứng chắc chắn toàn bộ benefits ineligible.

### 7.3. Work/life event processing phải có dấu vết

SAP mô tả khả năng tự động hóa các work events như hire, rehire, transfer và termination thông qua các cấu phần cấu hình tương ứng. Cần xác định đúng event, rule determination, template/configuration, ngày và log. [SAP – Automating Work Events](https://help.sap.com/docs/successfactors-employee-central/implementing-global-benefits/automating-work-events?locale=en-US&state=PRODUCTION&version=2605).

Không mặc định một leave status change ở mọi tenant đều tự delimit tất cả benefits bằng Intelligent Services. Nếu event đó không được tự động hỗ trợ/triển khai, cần quy trình/job/luồng được duyệt khác và kiểm riêng. Tên “auto enrollment” không cho biết toàn bộ behavior của mọi work event.

### 7.4. Window, coverage và claim period có thể khác nhau

Enrollment window quyết định khi nào lựa chọn được gửi; coverage period quyết định thời gian tham gia; claim deadline quyết định khi nào còn được nộp hồ sơ theo policy. Không kéo dài coverage chỉ vì vẫn còn cửa sổ nộp claim cho chi phí đã phát sinh trước đó.

Một exception có thể mở cửa sổ ngoài kỳ, cho phép sửa enrollment hoặc điều chỉnh entitlement trong phạm vi hỗ trợ. Exception không tự chứng minh người dùng được hưởng mọi khoản đã bị policy loại trừ. Phải lưu lý do và phê duyệt theo tổ chức.

### 7.5. Dependent coverage và contribution cần scope riêng

Nếu employee mất hoặc đổi eligibility, dependents có thể có quy tắc continuation riêng. Không tự xóa mọi dependent master data chỉ để kết thúc coverage của một plan. Kiểm enrollment member records, coverage dates và contributions theo dữ kiện.

Employer contribution, employee contribution và benefit reimbursement là ba luồng giá trị khác nhau. Nếu employee không có lương để khấu trừ, cách thu employee contribution phải được policy/payroll quy định; việc coverage tiếp tục không tự tạo một khoản salary dương để bù khấu trừ.

## 8. Ma trận chính sách mẫu trước khi chạy case

Tenant mẫu EC-B81 dùng một employment cho mỗi nhân viên của ca. LE81 là legal entity giả định. Bảng dưới là **chính sách được đặt riêng cho ca L ở mục9**, không phải rule chuẩn áp dụng mọi hệ thống.

| Khoản | Khi Active | Khi nghỉ có lương đã duyệt | Khi nghỉ không lương đã duyệt | Khi Return to Work |
|---|---|---|---|---|
| BASE81, mức lương hợp đồng | Lưu rate đã duyệt | Giữ rate; payroll tính theo policy | Giữ rate; payroll loại thời gian nghỉ theo policy mẫu | Tiếp tục rate nếu không có pay change khác |
| MEAL81, allowance định kỳ | Được hưởng | Dừng nếu policy khoản này yêu cầu hiện diện; ca chính chỉ thửU | Không hưởng trong toàn khoảngU; delimit/resume theo thiết kế | Khôi phục từ ngày return theo phê duyệt |
| MED81, medical insurance | Đủ điều kiện nếu enrollment hợp lệ | Coverage tiếp tục theo policy mẫu | Coverage tiếp tục trong khoảng nghỉ đã được duyệt của ca | Tiếp tục, không tạo duplicate enrollment |
| WELL81, quyền reimbursement mới | Theo điều kiện/schedule | Theo policy riêng | Không mở quyền phát sinh chi phí mới trongU | Được đánh giá lại từ return; không tự reset hạn mức năm |
| Award đã earned trước nghỉ | Theo phê duyệt khoản | Giữ quyền nếu policy xác nhận | Giữ quyền nếu policy cho phép; không coi là award mới trongU | Không trả lại lần nữa chỉ vì status vềA |
| Spot award mới trongU | Không áp dụng | Theo policy khoản | Không được tạo/duyệt theo nhánh chuẩn của ca | Xét đề xuất mới theo điều kiện mới |

Một khoản có thể cần thêm điều kiện FTE, tenure hoặc job class. Trong ca chính, những điều kiện khác được xác nhận đều đạt để tập trung vào trạng thái và timeline. Không lấy dòng trống của một policy làm “cho phép” hoặc “không cho phép” theo suy đoán.

## 9. Ca L: nghỉ không lương trọn tháng rồi trở lại làm việc

### 9.1. Dữ kiện tự chứa

E8101 tại LE81 có một employment. Trước tháng7/N:

- Job Information làActive, đã có các approvals cần thiết.
- BASE81 rate30.000.000VND/tháng, monthly; không đổi rate trong ca.
- MEAL81 recurring allowance1.500.000VND/tháng.
- MED81 enrollment đã active, coverage liên tục; employer premium600.000VND/tháng, employee contribution200.000VND/tháng.
- WELL81 reimbursement cap6.000.000VND cho nămN; approved claims đã tiêu dùng2.000.000. Chưa có pending claim/reservation trong dữ kiện.
- One-time AW81 amount3.000.000VND, business reference AW-L81, đã earned ngày25/06/N và được phê duyệt; pay date25/07/N.
- Không có thuế, bảo hiểm bắt buộc, other deductions, salary advances, currency conversion hoặc khoản khác trong bài tính.

Leave được duyệt từ01/07/N đến31/07/N, return date01/08/N. Expected Job Information status làUnpaid Leave trong toàn tháng7 vàActive từ01/08. Luồng leave/return của tenant đã được cấu hình và phải được kiểm actual output; không chỉ gán label theo tay.

Theo policy mẫu:

1. BASE contract rate vẫn30triệu trong EC, payroll salary earning tháng7 bằng0 do unpaid absence trọn tháng.
2. MEAL81 không có quyền trong tháng7, không được khôi phục bởi future record cũ; từ01/08 được hưởng lại1,5triệu nếu không có thay đổi khác.
3. MED81 tiếp tục coverage, employer premium0,6triệu và employee contribution0,2triệu tháng7 vẫn phát sinh.
4. Payroll tháng7 không tự khấu trừ0,2triệu contribution từ AW81 trong ca. Khoản này được theo dõi thu hồi riêng theo quy trình đã duyệt; chưa thanh toán/thu trong dữ kiện.
5. WELL81 không chấp nhận service expense mới phát sinh trong tháng7. Claim cho service date trước01/07 có thể nộp đến31/08 nếu đủ chứng từ và policy.
6. AW81 earned trước nghỉ vẫn được xử lý một lần, không tạo thêm bản sao khi return.
7. Return không làm reset WELL81 cap/usage của nămN.

Tất cả số tiền sau đây cũng được thể hiện theo **triệu VND** để dễ đối chiếu. Provider invoice/payment không được cho trong dữ kiện; premium là nghĩa vụ/đóng góp theo policy, chưa phải chứng từ tiền ra nhà cung cấp.

### 9.2. Câu hỏi cần tự trả lời

- Compensation Information còn BASE30 trong tháng7 có tự là lỗi không?
- Những records nào cần không còn MEAL tại01/07 nhưng có lại01/08?
- MED coverage có phải bị kết thúc vì statusU không?
- AW81 có bị hủy vì payday thuộc thángU không?
- Cash payroll mẫu tháng7 là bao nhiêu nếu không có khấu trừ khác?
- Employee contribution0,2 đã được khấu trừ chưa?
- Sau return, cap6 và usage2 của WELL81 thay đổi ra sao?

### 9.3. Expected readback theo mốc

| Lớp kiểm tra | 30/06/N | 01–31/07/N | 01/08/N |
|---|---|---|---|
| Employee status | Active | Unpaid Leave | Active |
| BASE81 contract rate | 30 | 30 | 30 |
| Payroll salary earning | Theo kỳ trước, không tính trong ca | 0 cho tháng7 | Chưa có payroll result tháng8 trong dữ kiện |
| MEAL81 quyền hưởng/đầu vào hiệu lực | 1,5/tháng | Không hưởng, không gửi earning meal tháng7 | Khôi phục1,5 từ ngày return theo thiết kế |
| MED81 coverage | Active | Tiếp tục | Tiếp tục |
| WELL81 expense mới | Đủ điều kiện theo rule/schedule | Không đủ điều kiện theo policy mẫu | Đánh giá lại, không reset usage |
| AW81 | Approved future payment | Xử lý một lần tại25/07 | Không tạo lại |

Bảng không yêu cầu cách lưu BASE rate khác thiết kế đã nêu. Với MEAL, phương án delimit/resume phải dùng chức năng hỗ trợ và phê duyệt; kết quả cần đạt là không có quyền/earning meal tháng7. Không tạo một component −1,5triệu ở one-time để bù một recurring input sai mà chưa xử lý nguồn.

### 9.4. Đối chiếu tháng7

```text
Payroll salary earning        = 0
Meal earning                  = 0
One-time award đã earned      = 3,0
Các deduction trong cash payroll ca = 0
Cash payroll mẫu tháng7       = 3,0 triệu VND

Employer premium obligation   = 0,6 triệu
Employee contribution phát sinh = 0,2 triệu
Employee contribution đã thu trong dữ kiện = 0
Employee contribution còn theo dõi = 0,2 triệu
```

Không cộng employer premium0,6 vào cash3,0 để gọi là lương3,6 đã trả. Không tự trừ employee contribution0,2 khỏi award để báo net2,8 khi dữ kiện đã quy định chưa thu qua payroll này.

Số3,0 là kết quả tính của ca, không tự là bank confirmation. Muốn báo đã chi tiền, cần payroll/payment result và bằng chứng thanh toán trong scope.

### 9.5. Kiểm reimbursement và hạn mức

Trước leave, remaining cap là6−2=4triệu theo dữ kiện không có pending reservations. Nếu E8101 nộp claim0,8triệu ngày10/07 cho service date20/06 và đủ điều kiện, vẫn phải kiểm claim window, approval và amount. Việc nộp trong thángU không tự làm service trước nghỉ mất quyền.

Nếu claim0,8 được approved và policy tiêu dùng cap tại approval trong nhánh bài tính:

```text
Usage mới = 2,0 + 0,8 = 2,8
Remaining = 6,0 − 2,8 = 3,2 triệu VND
```

Claim khác0,5triệu cho service date15/07 không được chấp nhận theo policy mẫu, dù cap còn3,2. Còn hạn mức không thay điều kiện về service date/status. Không approve một claim ngoài điều kiện chỉ vì tổng chưa vượt6.

Khi trở lại01/08, remaining vẫn3,2 nếu nhánh claim0,8 đã approved; nếu chưa có nhánh đó thì remaining4. Người học phải nói rõ trạng thái claim đang dùng, không cộng cả hai phương án.

### 9.6. Phép kiểm return không đếm trùng

Đọc statusActive, recurring meal được khôi phục đúng ngày, MED tiếp tục một enrollment timeline hợp lệ và awardAW-L81 không tái phát sinh. Kiểm WELL cap/usage liên tục trong năm.

Không nhân đôi medical enrollment để “khởi động lại” sau nghỉ khi coverage chưa bị kết thúc. Không trả lại AW81 lần nữa vì hệ thống phát eventReturn to Work. Business reference cùng entity keys và payroll processed references phải chứng minh khoản một lần chỉ được xử lý theo đúng quyết định ban đầu.

### 9.7. Bằng chứng cần có

- Leave/return request và Job Information history đúng mốc.
- Compensation recurring time slices/rate và dữ liệu meal trước/trong/sauU.
- Benefit rule/coverage decision, enrollment dates và contribution basis.
- Event/job processing logs thuộc các benefits có tự động xử lý.
- One-time record, sequence/key và referenceAW-L81, trạng thái approved/sent/processed.
- Claim service/submission/approval dates và usage theo nhánh đã thử.
- Payroll inputs/results nếu kết luận actual earning/net pay; contribution receivable/recovery nếu đã xử lý.
- Giới hạn: không có bank/provider settlement hoặc tax calculations ngoài dữ kiện.

## 10. Ca T độc lập: thôi việc giữa tháng, bảo hiểm đến cuối tháng và khoản cuối trả sau

### 10.1. Phạm vi và dữ kiện

E8201 có một employment tại LE82. Dữ kiện tháng9/N, mọi amount bằng **triệu VND**, không có thuế, tỷ giá, employee deductions, salary continuation, leave payout hoặc khoản khác.

Các mốc đã được phê duyệt và xác nhận theo giao diện/mapping của ca:

| Mốc | Ngày |
|---|---|
| Last date worked | 18/09/N |
| Ngày cuối employment/termination date theo dữ kiện | 20/09/N |
| Job Information status Terminated bắt đầu | 21/09/N |
| Salary/meal entitlement cuối cùng, bao gồm ngày này | 20/09/N |
| MED82 coverage cuối cùng, bao gồm ngày này | 30/09/N |
| Final payroll/payment date dự kiến | 10/10/N |

Các ngày này là dữ kiện riêng; không lấy chúng làm quy tắc mặc định của mọi quốc gia hoặc loại termination. Last worked18/09 không tự làm mất quyền lương19–20/09 trong ca vì policy đã xác định salary đến20/09.

Dữ liệu trước termination:

- BASE82 rate36triệuVND/tháng.
- MEAL82 rate1,8triệuVND/tháng.
- Final period tháng9 có30ngày; policy ca tính salary và meal theo **ngày lịch đủ điều kiện**, bao gồm01–20/09.
- Khoản một lần AW82 amount1,8triệu, earned15/09, approved16/09, đã có record hợp lệ trước khi termination được xử lý; pay date10/10, business referenceAW-T82.
- Policy cho phép xử lý AW82 đã được hưởng trước termination qua luồng final payment đã được triển khai.
- MED82 employer premium0,9triệu cho coverage trọn tháng9; không có employee contribution trong ca.
- Chưa có khoản lương/thưởng nào của final run được trả trước; không có payroll run điều chỉnh khác.
- Không có quyền salary/meal mới từ21/09, không tạo recurring earning tháng10 ngoài các final-period amounts đã nêu.

Kịch bản này phân biệt tháng earning và payday. Không gọi các amount trả10/10 là entitlement cho công việc tháng10.

### 10.2. Bảng expected theo ngày

| Lớp | 18/09 | 20/09 | 21/09 | 30/09 | 01/10 |
|---|---|---|---|---|---|
| Việc làm theo dữ kiện | Ngày cuối làm việc thực tế | Employment ngày cuối | Đã terminated | Đã terminated | Đã terminated |
| Salary/meal quyền trong ngày | Có | Có | Không | Không | Không |
| Medical coverage | Có | Có | Có theo continuation của ca | Có, ngày cuối | Không |
| AW82 đã earned/approved | Giữ quyền | Giữ quyền | Giữ quyền xử lý final | Giữ quyền đến xử lý | Chờ final run, không tạo bản sao |

Bảo hiểm tiếp tục đến30/09 không làm employee status trở lạiActive. Quyền nhận award đã earned cũng không đồng nghĩa còn quyền nhận recurring salary tháng10.

### 10.3. Tính final amount theo policy mẫu

```text
Salary earning tháng9 = 36 × 20/30 = 24,0
Meal earning tháng9   = 1,8 × 20/30 = 1,2
Recurring earnings của final period = 25,2

One-time award AW82 = 1,8
Tổng earnings final run theo dữ kiện = 25,2 + 1,8 = 27,0triệuVND
```

Không có deductions/tax trong ca nên net theo bài tính cũng27,0. Đây là số dự kiến của run mẫu, chưa tự là tiền ngân hàng đã chi.

Employer premium0,9 không được cộng vào cash earnings27,0. Nó là chi phí/nghĩa vụ liên quan coverage theo thiết kế, cần provider/payment evidence riêng nếu được yêu cầu đối chiếu.

### 10.4. Đối chiếu recurring data không xóa lịch sử

Trong EC/payroll design thực tế, BASE rate36 có thể tiếp tục tồn tại như lịch sử hợp đồng trong record trước termination. Phải đọc entitlement/end-date logic và payroll result, không chỉ nhìn có còn thấy con số36 khi mở history.

Kết quả cần đạt trong ca là không tạo salary/meal entitlement mới sau20/09 và final period được tính đúng20ngày. Nếu phương án dùng end-dated component, kiểm time slices trước/sau; nếu payroll dùng status/salary end date để giới hạn, kiểm mapping và result. Không yêu cầu cả hai phương án cùng sửa một khoản rồi làm giảm hai lần.

Không xóa BASE82 khỏi toàn bộ lịch sử hoặc inactivate masterBASE82 toàn công ty để dừng trả E8201. Không làm mất bằng chứng rate dùng tính final pay.

### 10.5. Đối chiếu AW82 sau termination

Giữ record đã approved, pay date và source referenceAW-T82; kiểm các hạn chế của UI/import/API và luồng final payment được triển khai. Nếu một actor không còn quyền thao tác dữ liệu terminated employee, đó là vấn đề quyền/quy trình phải xử lý qua kênh được hỗ trợ, không bật lại employment status.

Kiểm payroll nhận đúng một khoản1,8 và chưa từng processed cùng business reference trước. Một upload lại file không được tạo sequence mới cho cùng award đã gửi chỉ để vượt update error.

Một khoản khác chưa earned, phụ thuộc điều kiện “còn làm việc tại31/12” sẽ cần đánh giá riêng; không dùng chính sáchAW82 để giữ mọi bonus tương lai.

### 10.6. Kiểm Benefit Event Processing

Xác minh event termination được ghi nhận với ngày/phạm vi đúng, configuration có MED82 và đã tạo enrollment end30/09 theo policy. Sau01/10, không còn coverage mới trong phạm vi; nếu integration tới provider, kiểm file/message và phản hồi.

Không coi chỉ Benefits End Date trên employment bằng30/09 là đủ bằng chứng nhà bảo hiểm đã kết thúc đúng. Nếu event log có lỗi, xử lý nguyên nhân và kiểm enrollment/provider data; không sửa status employee để kích lại mọi flow không có kiểm soát.

### 10.7. Biến thể backdated termination

Nếu termination20/09 được nhập sau khi payroll tháng9 đã trả đủ37,8 theo một baseline khác, phải đối chiếu số đã trả, expected mới và correction/retro theo chính sách. Không tự giả định payroll sẽ thu hồi ngay hoặc bank có thể đảo payment.

Trong một **nhánh tính thay thế** dùng số đã trả37,8 và không cóaward trong lần trả đó:

```text
Recurring đã trả = 36 + 1,8 = 37,8
Recurring phải hưởng theo ca = 25,2
Chênh recurring cần xử lý = 37,8 − 25,2 = 12,6
```

12,6 là khoản cần điều tra/xử lý recovery hoặc điều chỉnh theo quy trình, không phải bằng chứng đã thu hồi. Không cộng nhánh này với final run27,0 của ca cơ sở như hai nghĩa vụ cùng tồn tại. Ca cơ sở đã giả định chưa trả trước; nhánh chỉ minh họa vì sao cutoff/payment history quan trọng.

## 11. Ca F độc lập: employee vẫn Active nhưng FTE làm thay đổi eligibility

### 11.1. Dữ kiện

E8301 thuộc LE83, statusActive suốt tháng11/N. Thay đổi FTE từ1,0 xuống0,6 có hiệu lực16/11/N; tháng có30ngày. Không có leave, termination, thuế, tỷ giá, overtime hoặc one-time pay.

Chính sách và dữ liệu đã được duyệt:

- BASE83 trước16/11 là24triệuVND/tháng actual recurring amount cho FTE1.
- Từ16/11, BASE83 actual recurring amount là14,4triệu/tháng cho FTE0,6; đây đã là amount được giảm theo FTE, không nhân0,6 lần nữa.
- AllowanceAL83 trước16/11 là1,2triệu/tháng; từ16/11 là0,72triệu/tháng.
- Payroll ca tính theo ngày lịch,15ngày rate cũ và15ngày rate mới.
- MED83 eligibility cho enrollment mới yêu cầuFTE≥0,75; employee mất điều kiện từ16/11.
- Coverage đang có được duy trì đến cuối tháng phát sinh mất điều kiện, nghĩa là30/11, rồi kết thúc từ01/12.
- Employer premium của tháng11 giữ theo điều kiện coverage trọn tháng đã được duyệt; không có số premium cụ thể cần tính.
- Không có điều kiện service hoặc country khác bị thay đổi.

### 11.2. Hai phép kiểm khác nhau

Eligibility evaluation tại16/11 phải nhậnFTE0,6 và kết quả không đủ điều kiện cho quyền mới theo threshold. Enrollment/coverage hiện có vẫn kết thúc30/11 vì continuation policy của ca. Hai kết quả này không mâu thuẫn.

Nếu chỉ đọc statusActive, người kiểm sẽ bỏ sót mất quyền từFTE. Nếu thấy eligibility=false rồi cắt coverage15/11, người kiểm đã bỏ qua continuation policy.

### 11.3. Tính earning tháng11

```text
Salary = 24 × 15/30 + 14,4 × 15/30
       = 12 + 7,2 = 19,2triệuVND

Allowance = 1,2 ×15/30 + 0,72 ×15/30
          = 0,6 + 0,36 = 0,96triệuVND

Tổng earnings = 19,2 + 0,96 = 20,16triệuVND
```

Không lấy20,16×0,6 vì amounts từ16/11 đã phản ánhFTE mới. Cũng không coi full-month new rate14,4+0,72 là toàn bộ earning tháng11; phải giữ15ngày cũ.

Đây là công thức của policy mẫu, không phải cam kết mọi payroll prorate theo ngày lịch. Nếu payroll thực dùng ngày làm việc hoặc divisor khác, expected result phải thay theo quy tắc đã xác nhận.

### 11.4. Readback và thử biên

Kiểm Job InformationFTE trước/sau16/11, compensation time slices, benefit eligibility tại15/11/16/11, enrollment end30/11 và coverage01/12.

Bộ thử threshold cần cóFTE0,74,0,75 và0,76 trên baseline riêng. Điều kiện≥0,75 cho0,75 eligible theo policy. Không làm tròn0,749 thành0,75 trong expected result nếu rule đang dùng precision khác; phải xác định cách so được duyệt.

## 12. Ca R độc lập: tuyển lại trong cùng năm không hồi sinh khoản cũ

### 12.1. Dữ kiện và policy

Người mẫuR8401 có employment cũEMP-OLD84 đã kết thúc30/06/N. Employment cũ có:

- Reimbursement cap nămN6triệu, approved usage4,5triệu.
- One-timeAW-OLD84 amount2triệu đã processed/paid đúng một lần theo bằng chứng.
- Medical enrollment cũ đã kết thúc theo policy; không còn active coverage.
- Không có công nợ hoặc payment chưa xử lý khác trong ca.

Người này được tuyển lại với employment mớiEMP-NEW84 từ01/12/N, statusActive. Đây là **new employment rehire theo dữ kiện**, không dùng để suy mọi rehire phải có employment mới.

Policy mẫu:

1. Reimbursement cap nămN quản lý theo **person**, cộng usage của cả employment cũ/mới; rehire không reset.
2. Employment mới phải được đánh giá eligibility/enrollment riêng theo cấu hình.
3. Window đăng ký medical01–15/12; nếu đủ điều kiện, submit và approved đúng hạn thì coverage mới từ01/01/N+1.
4. Recurring allowance được hưởng mới từ01/12 theo hồ sơ hire đã duyệt; không sao chép các end dates cũ.
5. AW-OLD84 đã paid không được tạo lại.
6. Không có rehire bonus mới trong dữ kiện.

### 12.2. Kết quả phải xác nhận

```text
Remaining reimbursement cap nămN
= 6,0 −4,5 = 1,5triệuVND
```

Không tạo thêm cap6triệu chỉ vì employment ID mới. Cần rule/report/mapping có đủ person và employment context để đánh giá theo policy person-level. Ngược lại, một hệ thống dùng policy per-employment sẽ cần expected khác; không coi cách của ca là chuẩn SAP toàn cầu.

StatusActive từ01/12 không có nghĩa medical coverage phải active ngay ngày đó. Theo policy ca, có window và approval, coverage bắt đầu01/01/N+1. Nếu chưa enroll hoặc chưa approved, không gọi chỉ đủ điều kiện là đã hoàn tất.

AW-OLD84 vẫn là lịch sử đã chi, không phải một record cần copy vàoEMP-NEW84. Nếu có một rehire award thật sự mới thì cần quyết định, reference và record riêng; không tái sử dụng khoản cũ như nghĩa vụ mới.

### 12.3. Truy lỗi điển hình

- Cap hiện6thay vì1,5: kiểm benefit scope person/employment, usage aggregation, schedule năm và reference.
- Medical bị mở01/12: kiểm effective-from/window/approval và template rehire.
- AW2triệu xuất hiện trong payroll mới: kiểm copy rule, one-time identifiers, source reference và processed history.
- Recurring allowance không có vì record cũ đã ended: kiểm hồ sơ hire mới và rule khởi tạo, không kéo dài employment cũ để “khôi phục quyền”.
- Employee bị xem terminated do extract dùng employment cũ: sửa selection/context, không đổi lịch sử termination cũ.

## 13. Quy trình kiểm tra theo sự kiện

### Bước 1 — Xác định người, employment và sự kiện

Ghi person/employment IDs, legal entity, event/event reason, workflow status, effective date và status trước/sau. Với leave, ghi leave range và return date; với termination, ghi từng end date có ý nghĩa.

Không bắt đầu bằng xóa pay components. Chưa biết sự kiện thực đã được approved/effective thì chưa xác định được quyền cần dừng.

### Bước 2 — Lập danh mục quyền lợi và người sở hữu nguồn dữ liệu

Lập riêng từng benefit, recurring earning, recurring deduction, one-time earning và claim pending/approved. Ghi source owner làHR, benefits, compensation, payroll hay hệ thống ngoài.

Nếu benefit integration sở hữu deduction record, không đồng thời sửa tay compensation để “đồng bộ” mà không hiểu nguồn. Nếu payroll chỉ đọc rate và absence, không épEC rate0để thay logic payroll đã duyệt.

### Bước 3 — Chuyển policy thành bảng ngày và kết quả

Với mỗi khoản, ghi eligible start/loss, coverage/earning last day, claim deadline, pay date và cách xử lý phần đã earned. Xác định xử lý theo ngày, kỳ tròn hay end-of-month; không tự áp một quy tắc cho mọi khoản.

Ghi rõ amount làrate, full entitlement, prorated expected, contribution hoặc actual paid. Mọi phép tính phải giữcurrency/frequency/FTE và divisor.

### Bước 4 — Đọc cấu hình/rule và hiện trạng

Kiểm benefit/rule effective records, enrollment schedule, contribution basis, work event setup, recurring component enable/end-date behavior, one-time keys/approvals, future records và quyền.

Nếu thiếu trường do permission, báo phần chưa đọc được. Nếu có record hiệu lực trong tương lai, kiểm nó có khôi phục quyền ngoài ý muốn không.

### Bước 5 — Thực hiện sự kiện bằng kênh được giao

Dùng workflow/giao dịch leave, return, termination, change job/FTE hoặc rehire phù hợp. KiểmUI/import/API riêng theo phạm vi chức năng. Không dùng direct history correction để né workflow khi đang kiểm giao dịch chuẩn.

Nếu event tạo pending request, kiểm proposed data và route trước final approval. Không báo quyền đã thay đổi cuối chỉ vì người dùng đã submit.

### Bước 6 — Kiểm eligibility và processing từng lớp

Theo dõi event/job logs, ngày evaluation/cache nếu có, enrollment/coverage changes, recurring time slices, contribution/deduction records và one-time states. Chỉ chạy các jobs/reruns được phép và cần cho case.

Không coi eligibility evaluation thành công là mọi enrollment đã xử lý. Không coi import success là payroll đã nhận và không coi workflow approved làbank paid.

### Bước 7 — Đối chiếu đầu vào/đầu ra và chống trùng

Đối chiếu expected records theo từng khoản, business reference và effective date. Với one-time, giữsequence/key theo entity và source decision; với recurring/benefit, bao quát both start/end và các future slices.

Nếu rerun sau lỗi, xác nhận phần đã thành công và cơ chếreprocess của chức năng. Không tự tạo new sequence cho cùng payment vì file cũ báo timeout, cũng không khẳng định mọi rerun chắc chắn idempotent.

### Bước 8 — Kết luận có phạm vi

Tách kết quảemployee status, eligibility, enrollment, pay data, payroll processing, provider/payment vàFI. Mộtcase có thểEC PASS nhưng provider chưa phản hồi hoặc payroll chưa chạy. Ghi rõ chứ không kết luận tất cả đã xong.

## 14. Những tình huống dễ làm sai kết quả

### 14.1. Sự kiện bị hủy hoặc đổi ngày

Leave bị hủy hoặc termination được correction có thể làm quyền lợi cần đánh giá lại. Không chỉ đảo status rồi giả định enrollment, deductions, one-time records và payroll đã tự trở về trạng thái trước.

Lập danh sách artifacts của sự kiện gốc, xác định chức năng hỗ trợ reversal/revert/reprocessing trong release và quy trình đã triển khai. Kiểm những gì đã được gửi/paid trước khi xử lý. Nếu một enrollment được tạo bởi event và đã gửi provider, việc sửa dữ liệu EC chưa tự chứng minh provider đã nhận correction.

Không xóa lịch sử payment đã trả để làm báo cáo “chưa từng có”. Cần correction hoặc recovery theo quy trình phù hợp, giữ source references.

### 14.2. Return date thay đổi

Nếu leave dự kiến kết thúc31/07 nhưng được kéo dài đến15/08, recurring meal đã lên lịch khôi phục01/08 có thể không còn phù hợp. Cần kiểm future records, return event và các khoản đã đưa vào payroll.

Không chỉ sửa leave end date rồi bỏ qua scheduled pay records. Ngược lại, nếu trở lại sớm, cần đánh giá policy resume từ ngày thực tế hoặc kỳ sau theo thiết kế, không tự mở lại từ ngày nhập hồ sơ.

### 14.3. Hạn mức giảm sau khi đã sử dụng

Nếu eligibility hoặc entitlement mới làm cap giảm, cần chính sách xử lý usage đã phát sinh: grandfathering, không tạo thêm quyền mới, hoặc recovery được duyệt. Không tự đưa usage về0 để tránh remaining âm.

Ví dụ riêng: cap cũ6, approved usage4, cap mới3 theo một thay đổi policy được duyệt. Con số4 không biến mất vì cap mới3. Phải xác định cách xử lý phần đã dùng và ngừng claim mới theo quy tắc; không kết luận hệ thống “thiếu1triệu” rồi tăng cap cho cân.

### 14.4. Pending claim và reservation

Một report chỉ cộng approved claims có thể không cho biết available-to-request nếu policy giữ chỗ cho pending claims. Cần định nghĩa:

```text
Remaining theo approved usage = Cap − Approved usage

Available sau reservation =
    Cap − Approved usage − Pending amounts được giữ chỗ theo policy
```

Hai chỉ tiêu khác nhau không tự là lỗi. Nếu pending claim bị reject/cancel, reservation được giải phóng như thế nào phải kiểm trong chức năng được triển khai. Không coi mọi pending amount đều đã thanh toán.

### 14.5. Phúc lợi cùng tên ở nhiều kỳ hoặc legal entities

Tên “Medical” có thể được dùng cho nhiều benefit/plan/schedule khác nhau. Khi nhân viên chuyển tổ chức hoặc tuyển lại, giữ đúng benefit code, plan, period và legal entity, không chỉ đối chiếu tên hiển thị.

Không cộng cap năm cũ với cap năm mới khi policy không cho carry forward. Không copy coverage end date của employment cũ sang enrollment mới chỉ vì cùng person.

### 14.6. Được xem benefit khác với được phép thao tác

Khi employee trở thành inactive trong nền tảng, khả năng đăng nhập/nộp claim có thể thay đổi. Policy có thể vẫn cho xử lý claim phát sinh trước ngày mất quyền qua HR hoặc kênh được hỗ trợ. Phải có quy trình đủ quyền và audit, không cấp lại trạng thái employment Active để người đó tự thao tác.

Đối với HR user, quyền đọc lương, benefits và terminated employees có thể khác. Dropdown trống hoặc không thấy một record không đủ chứng minh record không tồn tại; kiểm target population, quyền field/object và ngày hiệu lực.

## 15. Đối chiếu với payroll, provider và kế toán

### 15.1. Mô hình nguồn sở hữu

| Loại dữ liệu | Câu hỏi nguồn chuẩn | Câu hỏi ở hệ thống nhận |
|---|---|---|
| Employment status/absence | EC/Time Off record nào được duyệt và effective? | Payroll/provider đã nhận đúng date/status chưa? |
| Contract rate | Compensation record nào dẫn dắt? | Có bị prorate hoặc scale FTE hai lần không? |
| Recurring benefit contribution | Benefit/compensation/deduction object nào sinh dữ liệu? | Được xử lý đúng kỳ và đúng một nguồn chưa? |
| One-time earning | Quyết định/reference và entity record nào là gốc? | Có duplicate hoặc chưa processed do inactive status không? |
| Claim reimbursement | Claim approval và benefit period nào là căn cứ? | Payment/wage type/account mapping đúng chưa? |
| Recovery | Nguồn overpayment/debt và phê duyệt thu hồi là gì? | Đã thu thật, còn balance hay chỉ có đề xuất? |

Một payment mode có thể qua payroll, ngoài payroll hoặc provider. Chỉ đánh giá các nhánh thực có trong thiết kế. Không tự coi mọi benefit phải ánh xạ thành recurring pay component.

### 15.2. Bốn số không nên gộp

1. **Expected entitlement/earning** theo policy.
2. **Record amount/rate** trong EC hoặc benefit object.
3. **Payroll calculated/result amount** sau proration, absence và các quy tắc trong scope.
4. **Actual paid/posted amount** qua payment và accounting.

Nếu lương hợp đồng30, payroll earning0 và one-time award3 trong ca L, không có một số duy nhất “lương của nhân viên là bao nhiêu” mà không nói thước đo. Khi bàn giao, ghi rõ từng số và nguồn.

### 15.3. Dấu vết đến FI khi scope yêu cầu

Nếu yêu cầu kiểm cả accounting, đi từ employee/pay component hoặc benefit payment reference sang payroll result/payment run và posting document phù hợp. Kiểm account/wage-type mapping, cost assignment, company code, posting period, currency và các dòng đối ứng.

Benefit eligibility=true không tự tạo chi phí FI; employer premium được định nghĩa cũng chưa tự là invoice đã posted. Payroll posted không tự chứng minh bank settled, và bank settled không tự thay cho việc cost assignment đúng.

Nếu một kỳ không có salary để khấu trừ contribution, cần đọc debt/recovery mechanism và chứng từ phát sinh thực tế. Không tự tạo G/L receivable từ số contribution trong bài nếu tenant chỉ đang quản lý eligibility và chưa có quy trình tài chính được giao.

### 15.4. Khi dữ liệu nguồn đúng nhưng đích chưa đúng

Trước khi sửa EC thêm lần nữa, kiểm outbound/inbound logs, cutoff, retries, mapping keys, effective dates và processed history. Một integration timeout có thể xảy ra sau khi phía nhận đã ghi; tạo record một lần mới có thể làm trùng.

Với pay component đã được benefit integration tạo, không giữ đồng thời một dòng thủ công cho cùng quyền hưởng nếu thiết kế chỉ cho một nguồn. So business reference và entity keys trước khi cộng total.

## 16. Ma trận chẩn đoán

| Hiện tượng | Kiểm tra ưu tiên | Không xử lý bằng cách |
|---|---|---|
| StatusU nhưng user vẫn Active | Mapping employee/basic-user status và policy | Đổi status code để tắt tài khoản cho “giống” |
| Contract BASE còn trong tháng nghỉ | Payroll absence/rate design và actual earning | Xóa lịch sử rate |
| Allowance xuất hiện lại khi đang nghỉ | Future compensation records, resume date, rules | Thêm one-time âm tùy ý |
| Medical vẫn có sau termination | Coverage end policy, enrollment dates, event log | Cắt mọi benefit tại last worked theo thói quen |
| Claim nộp khi terminated | Service date, window, quyền/kênh xử lý và policy | Reject mọi claim chỉ theo submit date |
| One-time payday sau termination | Earned condition, approval, final payment process | Bật lại employeeActive |
| Hai payments cùng component/ngày | Sequence/entity key và source references | Xóa một dòng chỉ vì date/component giống |
| Award tái xuất hiện sau return/rehire | Copy/trigger rule và processed history | Đổi reference để cho payroll chạy |
| Eligibility thay đổi nhưng enrollment không đổi | Evaluation và event/enrollment processing riêng | Kết luận evaluation job đã xử lý mọi thứ |
| Enrollment active nhưng provider chưa cập nhật | Integration log và provider acknowledgment | Báo coverage đích đã xong từ màn hình EC |
| Cap năm bị reset sau rehire | Person/employment scope, usage aggregation, period | Bỏ qua claims cũ |
| Active nhưng mất benefit doFTE | Threshold, base date và continuation policy | GánActive lại để lấy quyền |
| End-date payment không chạy rule khác | Chức năng end-date và trigger được hỗ trợ | Chạy nhiều save ngẫu nhiên để kích rule |
| Final pay sai một ngày | Inclusive/exclusive dates, status date, divisor | Sửa amount tay trước khi xác định timeline |
| Contribution bị trừ hai lần | Benefit-generated và manual deduction sources | Xóa master pay component chung |

## 17. Bằng chứng nghiệm thu và cách kết luận

Một hồ sơ đủ để tái hiện phép kiểm cần có:

| Nhóm | Nội dung tối thiểu |
|---|---|
| Phạm vi | Tenant/release, kênh, person/employment, legal entity, cutoff |
| Sự kiện | Event/reason, approval, ngày bắt đầu/kết thúc và status timeline |
| Policy | Điều kiện từng khoản, entitlement, continuation, proration, claim/earning dates |
| Benefit | Benefit/plan/period, rule, evaluation date, enrollment/coverage và contributions |
| Recurring | Pay component, amount/rate, currency/frequency/FTE, time slices và end/resume behavior |
| One-time | Entity keys/sequence, pay date, earned reference, approval và xử lý trước đó |
| Claim | Service/submission/approval dates, cap/usage/reservation theo policy |
| Processing | Event/job/import/replication logs và phạm vi đã thành công/còn lỗi |
| Downstream | Payroll result, provider response, payment/FI khi được giao |
| Readback | D−1, D, ngày cuối được hưởng, ngày đầu mất quyền, return/rehire và future slices |
| Kết luận | PASS/FAIL theo từng lớp, residual hoặc giới hạn chưa kiểm |

Ví dụ kết luận đúng với ca L:

> Tháng7/N, E8101 có statusU, contract BASE30triệu giữ đúng thiết kế nhưng salary earning0 và MEAL không hưởng. Medical coverage tiếp tục; premium/contribution được đối chiếu riêng. AW-L81 vẫn được xử lý một lần theo quyền đã earned trước nghỉ; cash payroll mẫu3triệu, contribution0,2triệu chưa thu trong dữ kiện. Return01/08 không reset cap hoặc copy lại award. Chưa kết luận bank/provider payment nếu chưa có bằng chứng.

Ví dụ chưa đủ bằng chứng:

> Job Information đã chuyểnTerminated đúng ngày, nhưng Benefits Event Log còn lỗi và chưa đọc được enrollment/provider outcome. Chưa kết luận coverage đã kết thúc, dù employment có Benefits End Date.

Không báo “đã khóa mọi quyền lợi” khi chỉ kiểm status. Một kết luận tốt nói khoản nào còn, khoản nào dừng, từ ngày nào và những xử lý nào đã thực sự hoàn tất.

## 18. Bài tập thực hành

Các bài dưới đây **độc lập với nhau và với các ca đã giải**. Policy của từng bài là dữ kiện học tập. Tự giải trước khi xem mục 19.

### Bài 1 — Phân biệt trạng thái và bằng chứng

Đánh dấu đúng hoặc sai và giải thích:

1. Unpaid Leave luôn làm basic-user status thành Inactive và mất mọi benefit.
2. Eligible=true đủ chứng minh đã enroll và coverage active.
3. Contract rate có thể giữ nguyên trong khi payroll earning của kỳ nghỉ bằng 0 theo thiết kế.
4. One-time payment chỉ có một record cho mỗi employee/component/pay date.
5. Payday sau termination tự làm mọi award trước đó không được trả.
6. End date của recurring payment tự chứng minh mọi business rule liên quan đã chạy.
7. Cap còn đủ không thay điều kiện về service date và eligibility.
8. Employee Active vẫn có thể mất eligibility theo FTE hoặc job class.

### Bài 2 — Nghỉ không lương trọn tháng

Ca L861 có một employment, nghỉ không lương trọn tháng 8/N rồi return 01/09. Dữ kiện:

- Contract base 24 triệu VND/tháng được giữ trong EC; payroll salary earning tháng 8 bằng 0 theo policy.
- Recurring allowance 1,2 triệu dừng trong toàn tháng 8.
- Medical coverage tiếp tục; employer premium 0,5 triệu và employee contribution 0,15 triệu vẫn phát sinh.
- One-time award 2 triệu đã earned trước nghỉ, được phép xử lý trong tháng 8.
- Không khấu trừ contribution từ award; chưa có recovery.
- Không thuế hoặc khoản khác.

Tính cash payroll mẫu tháng 8, contribution còn theo dõi và khoản không được cộng vào cash. Có cần sửa contract base thành 0 không?

### Bài 3 — Termination giữa tháng

Ca T862 có tháng 30 ngày, quyền salary/allowance đến ngày 15, bao gồm ngày đó. Base 30 triệu VND/tháng, allowance 1,5 triệu/tháng. Policy tính ngày lịch 15/30. Medical coverage đến cuối tháng, employer premium 0,8 triệu không trả cho employee. Award 2 triệu đã earned/approved được trả cùng final run sau termination. Chưa có payment trước, không có tax/deduction khác.

Tính recurring final earnings, total earnings/net mẫu và premium riêng. Nếu last worked là ngày 13 nhưng entitlement vẫn đến 15, có được tự chỉ tính 13 ngày không?

### Bài 4 — Claim date và available amount

Ca C863 có cap 8 triệu VND/năm, approved usage 3 triệu và pending reservation 1 triệu. Policy giữ chỗ pending khi tính available. Từ 01/07 employee nghỉ không lương; không được hưởng cho service expense mới trong khoảng nghỉ nhưng được nộp claim cho service trước 01/07 đến 31/08.

Hai đề xuất độc lập trước khi usage thay đổi:

- Claim X: 0,6 triệu, service 20/06, submit 10/07.
- Claim Y: 0,4 triệu, service 15/07, submit 20/07.

Tính remaining theo approved và available sau reservation. Claim nào có thể tiếp tục xét theo date policy? Nếu X approved và không tạo thêm reservation, tính usage/remaining/available mới, giữ pending cũ 1 triệu.

### Bài 5 — Active nhưng FTE đổi

Ca F864 có employee Active toàn tháng 30 ngày. Từ ngày 16, FTE 1→0,5; actual base rate đã được duyệt từ 20 triệu/tháng xuống 10 triệu, allowance 1 triệu xuống 0,5 triệu. Policy tính 15 ngày cũ và 15 ngày mới. Không có khoản khác.

Benefit eligibility cho quyền mới yêu cầu FTE≥0,75 nhưng coverage hiện có được giữ đến cuối tháng mất điều kiện.

Tính salary, allowance earning và total. Tại ngày 16, eligibility và coverage có cùng phải bằng false không? Có được nhân amount mới với FTE 0,5 thêm lần nữa không?

### Bài 6 — Hai khoản một lần cùng ngày

Ca O865 có hai awards khác nhau, cùng pay component và pay date: 3 triệu với reference A/sequence 1 và 2 triệu với reference B/sequence 2. Cả hai hợp lệ, approved và chưa paid. API retry payload của A do timeout; phía nhận có thể đã ghi thành công nhưng chưa xác minh.

Tính total quyền hưởng của hai awards gốc. Có được xóa B vì trùng component/date, hoặc tạo A bằng sequence 3 để chắc chắn ghi được không? Cần keys/logs nào trước retry/correction?

### Bài 7 — Rehire cùng năm

Ca R866 có cap 6 triệu VND/năm theo person. Employment cũ đã dùng approved 4 triệu và có award 1,5 triệu đã paid. Employment mới bắt đầu 01/12 cùng năm; policy không reset usage, không có rehire bonus. Medical cần enrollment 01–15/12 và coverage mới từ 01/01 năm sau nếu approved.

Tính remaining cap. Active ngày 01/12 có nghĩa medical coverage đã bắt đầu ngay không? Award cũ có được copy vào employment mới không? Nêu nguồn cần đọc nếu report mới hiện cap 6 và award 1,5 đang chờ payroll.

### Bài 8 — Đổi ngày return và downstream

Ca D867 ban đầu nghỉ 01–31/07, meal allowance đã lên lịch resume 01/08. Leave sau đó được duyệt kéo dài đến 15/08, return 16/08. Policy không hưởng meal trong khoảng nghỉ và resume từ return date.

Nêu dates/records cần kiểm để tránh trả meal sớm. Nếu benefits enrollment đã chỉnh đúng nhưng provider file vẫn lỗi, có thể kết luận provider coverage hoàn tất không? Nếu payroll đã chốt dựa trên return cũ, sửa EC return date có tự chứng minh đã thu hồi payment không?

## 19. Đáp án để tự đối chiếu

### Đáp án bài 1

1. **Sai.** Employee/basic-user status và benefit policy là các lớp khác. U không tự làm mất mọi quyền.
2. **Sai.** Cần enrollment, approval và coverage records phù hợp, hoặc xác nhận benefit không yêu cầu enrollment.
3. **Đúng.** Đối chiếu rate và cơ chế payroll absence/proration thay vì mặc định xóa rate.
4. **Sai.** Có thể có nhiều records cùng component/ngày; entity key, sequence và business reference phân biệt chúng.
5. **Sai.** Khoản đã earned có thể được chi sau termination theo policy và kênh hỗ trợ.
6. **Sai.** End-dated payment có cơ chế riêng; phải kiểm trigger/rule output thực tế.
7. **Đúng.** Hạn mức và điều kiện hưởng phải cùng đạt.
8. **Đúng.** Status chỉ là một yếu tố của rule.

### Đáp án bài 2

```text
Cash payroll mẫu = salary 0 + allowance 0 + award 2 = 2 triệu VND
Employee contribution còn theo dõi = 0,15 triệu
Employer premium = 0,5 triệu, không cộng vào cash 2 triệu
```

Không tự khấu trừ 0,15 để báo net 1,85 vì dữ kiện đã quy định chưa thu. Không sửa contract base 24 thành 0 nếu thiết kế giữ rate và payroll xử lý unpaid absence. Kiểm allowance dừng/resume, coverage và one-time được xử lý đúng một lần; số tính 2 triệu chưa tự là bằng chứng bank paid.

### Đáp án bài 3

```text
Salary = 30 × 15/30 = 15 triệu
Allowance = 1,5 × 15/30 = 0,75 triệu
Recurring final earnings = 15,75 triệu
Total earnings/net mẫu = 15,75 + 2 = 17,75 triệu VND
Employer premium riêng = 0,8 triệu
```

Không lấy 13 ngày nếu policy đã nêu quyền đến ngày 15. Last worked và entitlement end khác ý nghĩa trong dữ kiện. Medical đến cuối tháng không có nghĩa salary cũng đến cuối tháng; award trả sau không làm employment trở lại Active.

### Đáp án bài 4

Trước các claims:

```text
Remaining theo approved = 8 − 3 = 5 triệu
Available sau reservation = 8 − 3 − 1 = 4 triệu
```

X có service trước 01/07 và submit trong window nên có thể tiếp tục xét chứng từ, approval và các điều kiện còn lại. Y có service trong khoảng nghỉ không lương nên không đạt date policy, dù cap còn.

Nếu X được approved:

```text
Approved usage = 3 + 0,6 = 3,6 triệu
Remaining = 8 − 3,6 = 4,4 triệu
Available = 8 − 3,6 − 1 = 3,4 triệu
```

Pending reservation 1 triệu không tự là khoản đã paid. Không trừ X hai lần vừa vào approved usage vừa vào một reservation mới khi dữ kiện đã nói không tạo thêm reservation.

### Đáp án bài 5

```text
Salary = 20 × 15/30 + 10 × 15/30 = 15 triệu
Allowance = 1 × 15/30 + 0,5 × 15/30 = 0,75 triệu
Total = 15,75 triệu VND
```

Tại ngày 16, FTE 0,5 không đạt threshold 0,75 cho quyền mới, nhưng coverage hiện có vẫn được giữ đến cuối tháng theo policy. Eligibility và coverage không cần kết thúc cùng ngày trong ca.

Amounts 10 và 0,5 đã là actual rates cho FTE mới, không nhân 0,5 thêm. Đọc đúng frequency, effective records và proration rule.

### Đáp án bài 6

Total quyền hưởng gốc là 3+2=5 triệu VND. Không xóa B chỉ vì cùng component/date; đó là award khác có reference và sequence riêng.

Không tạo A bằng sequence 3 để vượt timeout vì có thể ghi/payment trùng. Cần đọc entity key đầy đủ theo API, employee/employment, component, pay date, sequence, business reference, responses/correlation và trạng thái phía nhận. Sau đó retry/update/correct theo cơ chế được hỗ trợ. Tổng mong đợi vẫn 5, không phải 8 triệu.

### Đáp án bài 7

Remaining cap = 6−4=2 triệu VND theo person. Active từ 01/12 không tự mở medical coverage trong tháng 12; cần window, enrollment/approval và ngày 01/01 năm sau theo policy.

Award 1,5 đã paid không được copy thành nghĩa vụ mới. Nếu report hiện cap 6 và award pending, kiểm person/employment mapping, benefit period, usage aggregation, rehire copy rules, one-time keys/source reference và processed history. Không chỉnh employment cũ thành Active hoặc bỏ claims cũ để làm dữ liệu mới trông khớp.

### Đáp án bài 8

Kiểm leave được duyệt mới, Job Information trong khoảng nghỉ đến 15/08, Return to Work từ 16/08, future meal record resume 01/08 cũ và record đúng từ 16/08, compensation time slices, event/job follow-up và payroll cutoff. Đối chiếu 31/07, 01/08, 15/08 và 16/08; không chỉ đọc current record sau return.

Enrollment EC đúng không chứng minh provider đã nhận. Cần xử lý file/message lỗi và kiểm phản hồi hoặc dữ liệu đích trong scope. Sửa return trong EC không tự chứng minh payroll đã tính lại hoặc tiền đã thu hồi; cần correction/retro/recovery result cùng payment/accounting evidence phù hợp.

## 20. Câu hỏi chốt trước khi kết luận

Với mỗi thay đổi trạng thái, hãy trả lời riêng: người nào và employment nào, quyền lợi nào, ngày nào quyết định eligibility, khoảng nào được hưởng, khoản nào đã earned và bước nào đã thực sự processed. Mỗi câu trả lời cần record, rule, approval hoặc processing reference cụ thể.

Một phép kiểm có căn cứ giữ đúng rate và lịch sử, quyền đã phát sinh, coverage continuation và các khoản phải dừng; đồng thời chống trả trùng khi return/rehire. Giới hạn giữa EC, payroll, provider, payment và FI phải rõ để kết luận đúng phạm vi đã xác minh.
