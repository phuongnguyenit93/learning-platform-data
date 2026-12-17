# Kiểm thử tuyển mới, điều chuyển, thăng chức và thay đổi lương với phê duyệt theo tổ chức

## 1. Một giao dịch nhân sự chỉ đạt khi dữ liệu và phê duyệt cùng đúng

Thông báo lưu thành công không đủ để nghiệm thu một thay đổi nhân sự. Một yêu cầu có thể đã tạo workflow nhưng đi sai người duyệt; một thay đổi đã được duyệt nhưng chưa đến ngày hiệu lực; hoặc job information đã đúng còn compensation information vẫn giữ mức cũ. Người kiểm thử phải đọc cả dữ liệu, lịch sử và quá trình phê duyệt.

Bài thuộc chương **Vòng đời nhân sự** của **SAP_FUNCTIONAL**. Trọng tâm là kiểm chứng các giao dịch SAP SuccessFactors Employee Central liên quan tuyển mới, điều chuyển, thăng chức và thay đổi lương theo mô hình tổ chức. Các phép thử kết nối legal entity, department, job, position, manager, event reason, compensation và workflow; không coi chúng là những màn hình rời nhau.

Sau bài học, người học cần có khả năng:

- Chuyển chính sách nhân sự/phê duyệt thành tiêu chí kiểm thử có thể đối chiếu.
- Chọn dữ liệu và ngày hiệu lực đủ điều kiện để thử hire, transfer, promotion và pay change.
- Kiểm event/event reason và tuyến workflow được giải từ tổ chức source/target.
- Đối chiếu proposed values, dữ liệu đã phê duyệt và dữ liệu hiện hành tại đúng ngày.
- Tính đúng tỷ lệ tăng lương trên cùng pay component, currency và frequency.
- Kiểm negative cases như thiếu approver, sai quyền, inactive position, rejection/send-back và thay đổi vượt ngưỡng.
- Phân biệt giao dịch EC hoàn tất với các bước payroll, tích hợp hoặc hạch toán chưa thuộc phép thử.

Các mã nhân viên, tổ chức, mức lương và chính sách trong bài là **giả định phục vụ học tập**. Không có PRACTICE_CONTEXT riêng được giao. Chính sách ngưỡng10% trong ví dụ không phải mặc định SAP hoặc quy định pháp luật. Các ca được đánh dấu độc lập; không cộng mức lương hoặc trạng thái workflow giữa chúng.

Thực hiện kiểm thử trên tenant và dữ liệu mẫu được phép. Bài không yêu cầu gửi thông báo thật đến người ngoài phạm vi thử, không sử dụng dữ liệu lương cá nhân thật. Tên app/menu được dùng để định hướng; cần kiểm release, quyền và chức năng hiện có của tenant.

## 2. Phân biệt bốn loại giao dịch trước khi viết kịch bản

| Giao dịch | Điều gì thay đổi theo mục đích | Những thứ không được tự giả định |
|---|---|---|
| Tuyển mới | Tạo person/employment và dữ liệu công việc/lương phù hợp quy trình hire | Tạo candidate hoặc draft đã đồng nghĩa employment active/đã duyệt |
| Điều chuyển | Chuyển tổ chức, manager, position hoặc các thuộc tính thuộc phạm vi | Mọi transfer đều đổi legal entity hoặc đều phải tăng lương |
| Thăng chức | Thay đổi công việc/cấp độ/trách nhiệm được xác định là promotion | Job title đổi là chắc chắn promotion; promotion tự luôn tăng lương |
| Thay đổi lương | Điều chỉnh compensation/pay components theo ngày hiệu lực | Compensation record đã đổi nghĩa là payroll đã trả và FI đã hạch toán |

Một giao dịch có thể đổi cả job và compensation, nhưng phải xác định các phần được yêu cầu và rule nào xử lý chúng. Nếu chỉ đổi salary mà job/position/manager phải giữ nguyên, phép thử phải xác nhận chúng thật sự giữ nguyên.

SAP mô tả các thay đổi Job và Compensation có thể tạo event reasons, workflows và history records tùy cấu hình. Đây là lý do cần kiểm kết quả nhiều lớp thay vì chỉ nút Save. [SAP – Test Script FJ1, Manage Job and Compensation Information](https://help.sap.com/docs/successfactors-employee-central/sap-best-practices-for-sap-successfactors-employee-central-9a638633f8e14597b38021e269c4df76/03eb0b7b938f4db7b79d1577f3c4893e.html?version=2211).

### 2.1. Điều chuyển trong cùng legal entity và chuyển pháp nhân là phạm vi khác

Các ca transfer của bài là **điều chuyển nội bộ trong cùng legal entity**. Nếu employment thực sự đổi legal entity, cần quy trình và thiết kế phù hợp với kịch bản đó, có thể liên quan employment lifecycle và tích hợp khác. Không thử chuyển pháp nhân bằng cách đổi department rồi kết luận đã hoàn tất.

Khi báo cáo manager của nhân viên đổi sang người thuộc legal entity khác, legal employer của nhân viên không tự thay. Đọc từng trường và mục đích giao dịch.

### 2.2. Thăng chức có tiêu chí nghiệp vụ

Phải biết promotion của tổ chức được nhận diện bằng job level, job code, position, event reason hay tổ hợp nào. Một correction job title để sửa chính tả không phải promotion chỉ vì chuỗi tên thay đổi.

Ngược lại, promotion có thể bao gồm cả job code, level, position và lương. Kịch bản cần mô tả toàn bộ field changes mong đợi, tránh phê duyệt đúng salary nhưng bỏ sót position-led data.

### 2.3. Thay đổi lương trong EC không phải cả chu kỳ Compensation Planning

Bài tập trung Compensation Information và pay component data trong Employee Central. Một compensation planning worksheet, approval của một chiến dịch lương và publish về EC có cơ chế riêng; không mặc định workflow của MSS Change Job and Compensation Information cũng chạy nguyên vẹn cho publish từ sản phẩm/kênh khác.

Tương tự, nhập record qua API/import không tự có cùng rule/workflow path với thao tác UI. Kênh nào được triển khai thì phải có expected behavior và phép thử riêng.

## 3. Bốn trạng thái phải quan sát riêng

### 3.1. Draft hoặc dữ liệu nhập chưa gửi

Dữ liệu có thể đang ở wizard/draft hoặc một pending hire chờ người quản trị tiếp tục. Chưa có bằng chứng rằng workflow đã được khởi tạo hoặc employment đã hoàn tất.

Với new hire, cần phân biệt nguồn pending hire từ Recruiting/Onboarding, draft trong EC và yêu cầu đang chờ workflow. Tên màn hình có chữ pending không thay cho đọc trạng thái cụ thể. [SAP – Features of Manage Pending Hires](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/f348759075214a13a383e67d3eac1889.html).

### 3.2. Pending approval

Proposed values đã được gửi để duyệt theo workflow. Cần đọc request ID, subject, initiator, effective date, các trường thay đổi và participants đã resolve. Không dùng đề xuất đang chờ như dữ liệu cuối đã có hiệu lực trong báo cáo hiện hành.

Một workflow được tạo không chứng minh tuyến phê duyệt đúng. Tên workflow đúng cũng chưa đủ nếu dynamic role đang giải sai người từ department hoặc manager.

### 3.3. Approved nhưng còn ở tương lai

Workflow có thể hoàn tất trước ngàyD của giao dịch. Khi đó cần đọc future/history data phù hợp quyền để xác minh record đã được ghi đúng cho D; view current trước D vẫn có thể giữ giá trị cũ.

“Đã duyệt” và “đã có hiệu lực hôm nay” là hai câu khác nhau. Không tạo thêm một giao dịch ngày hiện tại chỉ vì current view chưa đổi theo future change.

### 3.4. Đã đến ngày hiệu lực và các follow-up trong scope đã hoàn tất

TạiD, đọc record có hiệu lực và các trường/quan hệ được yêu cầu. Nếu position synchronization, hierarchy adaptation hoặc integration trong phạm vi cần chạy, xác minh chúng bằng log/readback; approval không tự chứng minh mọi hệ thống đích đã xong.

Trạng thái workflow, effective record và dữ liệu ở hệ thống downstream nên được ghi thành các kết quả riêng. Không dùng một dấu PASS chung khi chỉ một lớp đã đạt.

## 4. Dữ liệu và cấu hình tiền điều kiện

### 4.1. Khóa phạm vi kiểm thử

| Nhóm | Dữ liệu phải ghi |
|---|---|
| Tenant/kênh | Môi trường, release, UI transaction/import/API hoặc luồng được phép |
| Tổ chức | Legal entity, department, business unit/division, location/cost center nếu dùng |
| Công việc | Job code/level, position, parent position, nguồn dẫn dắt Position–Job Information |
| Người | Subject employee, employment, initiator, source manager, target manager, HR approver |
| Thời gian | Ngày nộp, effective date, ngày/as-of date kiểm tra và các future records đã tồn tại |
| Lương | Pay component, amount, currency, frequency, FTE/standard hours và các thành phần trong scope |
| Workflow | Rule, event reason, workflow definition, participant type/context, no-approver behavior |
| Quyền | Quyền thao tác, target population, field access và quyền đọc lương của từng vai trò |
| Expected result | Fields trước/sau, tuyến duyệt, trạng thái pending/reject/approve và readback |

Không lấy một nhân viên bất kỳ rồi sửa lương để xem workflow có chạy không. Cần baseline đủ rõ và dữ liệu có thể khôi phục/đối chiếu theo quy trình kiểm thử.

### 4.2. Tổ chức và position phải hợp lệ tại ngàyD

Legal entity, department, job, position và manager relationships phải có record/trạng thái phù hợp tạiD. Position trống hiện tại nhưng inactive trướcD không tự hợp lệ cho hire tạiD. Target manager tương lai phải có dữ liệu/quan hệ đủ điều kiện theo cơ chế resolution được triển khai.

Nếu Position là nguồn dẫn dắt department/job code, dùng một position hợp lệ làm nguồn và kiểm các trường được default/sync. Không yêu cầu người thử nhập một bộ Job Information mâu thuẫn với position rồi gọi rule gán lại là lỗi.

### 4.3. Quyền initiator và approver là hai lớp

Initiator cần được phép thực hiện đúng action và thay đúng trường trên đúng target population. Approver cần được resolve và có quyền hiển thị/thao tác phù hợp; không chỉ cần tồn tại một user ID.

Một manager có quyền change job của direct reports không tự có quyền sửa mọi pay component. Một HR có quyền xem lương không tự là step approver của mọi department.

Kiểm bằng các vai trò thật trong mô hình thử, không chỉ dùng super admin. Nếu admin có thể bypass hoặc sửa history theo quyền, không lấy hành vi admin làm bằng chứng cho MSS end-user path.

### 4.4. Event và event reason

Event reason ghi lý do cụ thể của sự kiện và có thể được chọn hoặc derived bằng rule tùy ngữ cảnh. Các event reasons khả dụng còn liên quan permission và trạng thái được cấu hình. [SAP – Event Reasons in Employee Central](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/b14dd15ca58f43e0856184a740a4b212/67bdc75d869a43db961b1e981b38b7aa.html).

Bài dùng mã mẫu ER-HIRE55, ER-TRF55, ER-PROM55 và ER-PAY55. Đây là các mã giả định do doanh nghiệp cấu hình, không phải mã chuẩn phải có.

Khi Event Reason Derivation được dùng, test phải xác minh dữ liệu thay đổi đã dẫn đến event reason đúng. Không chỉ nhìn một dropdown ẩn rồi kết luận hệ thống không có event reason. Cũng không dùng quyền insert/correction trong history để thay thế giao dịch đang cần kiểm workflow.

### 4.5. Rule order và giao dịch đổi cả Job/Compensation

Một lần submit đổi cả job và compensation có thể chạy nhiều nhóm rule. Cần biết các field/defaults đã có giá trị gì trước khi event reason và workflow derivation được giải. SAP mô tả thứ tự rule handling trong MSS và việc event-reason/workflow rules có xử lý sau các rule khác theo cơ chế đó. [SAP – Rule Handling with Manager Self-Service](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-compensation-data/rule-handling-with-manager-self-service).

Không suy hai workflow names được gán ở hai entities sẽ tự hợp nhất thành đúng tuyến doanh nghiệp mong muốn. Thiết kế phải xác định kết quả thực tế cần có: một yêu cầu kết hợp hay nhiều yêu cầu liên quan, controls được bao phủ thế nào và completion được kiểm ra sao.

## 5. Chuyển chính sách phê duyệt thành ma trận expected result

### 5.1. Mô hình chính sách mẫu

Tenant học tập EC-T55 dùng một legal entity LE55, hai departments DP-A55/DP-B55. Manager nguồn M-A55, manager đích M-B55, HR theo tổ chức HR-A55/HR-B55 và tài chính FIN55 là các người/roles mẫu khác nhau, active và được chuẩn bị đúng trong scope. Initiator OPS55 khác các approvers trong ca cơ sở.

Chính sách mẫu được duyệt cho bài:

| Loại thay đổi | Người duyệt bắt buộc theo thứ tự logic |
|---|---|
| Hire | Target manager → HR của tổ chức đích |
| Transfer cùng LE55, đổi manager A sang B | Source manager → Target manager → HR tổ chức đích |
| Promotion không tăng base salary quá10% | Target manager → HR tổ chức đích |
| Promotion hoặc pay change tăng base salary **lớn hơn10%** | Target manager → HR tổ chức đích → FIN55 |
| Pay change tăng base salary từ0 đến10%, gồm đúng10% | Target manager → HR tổ chức đích |

Các giảm lương, đổi currency/frequency, base cũ bằng0, bonus one-time hoặc cross-entity transfer **không nằm trong nhánh tự động tính tỷ lệ của bảng**. Trong mô hình mẫu, chúng cần validation hoặc route ngoại lệ được xác định riêng, không được rơi vào nhánh approval thấp chỉ vì phép tính thiếu dữ liệu.

“Thứ tự logic” phải được đối chiếu với workflow thực sau resolution/skip rules. Nếu thiết kế tạo nhiều yêu cầu cho Job/Compensation, phải chứng minh tất cả kiểm soát cần thiết vẫn hiện diện và dữ liệu không được nghiệm thu trước khi đủ các yêu cầu. Không gọi một tuyến thiếu FIN là đạt chỉ vì một workflow khác đã approved.

### 5.2. Source/target phải được giải theo dữ liệu nào?

Khi manager đổi trong transfer, source manager là người trước thay đổi; target manager là người theo proposed target data. Với dynamic role dựa trên department hoặc cost center, context của dữ liệu dùng để resolve cũng phải được xác định.

SAP hướng dẫn Source/Target context cho các tình huống workflow thích hợp; ví dụ dynamic role có thể dùng giá trị database hiện tại hoặc proposed value để xác định approver. [SAP KBA 2277529 – How to Create a Workflow](https://userapps.support.sap.com/sap/support/knowledge/en/2277529).

Trong ca transfer A→B, phải resolve M-A55 ở bước nguồn, M-B55 ở bước đích và HR-B55 ở bước HR đích. Việc cả ba users đều “là người quản lý/HR” chưa đủ; phải đúng context.

### 5.3. Step approver, contributor và CC không đồng nghĩa

Một user nhận thông báo hoặc nằm ở CC không tự có nghĩa đã thực hiện step approval. Người kiểm tra phải đọc participant type và activity log; không dùng email được gửi làm bằng chứng một kiểm soát phê duyệt bắt buộc đã tồn tại.

Nếu group có nhiều thành viên, cần biết cơ chế hoàn tất step của loại group đó và quyền của các thành viên. Không tự giả định tất cả thành viên phải approve hoặc chỉ một người cần approve trong mọi loại workflow.

### 5.4. Missing approver là một ca bắt buộc

No-approver behavior có thể làm step bị bỏ hoặc workflow dừng theo cấu hình. Trong chính sách mẫu, các step bắt buộc phải không bị bỏ âm thầm khi không resolve được approver; expected result là giao dịch không được hoàn tất như đã đủ phê duyệt và có lỗi/trạng thái cần xử lý rõ.

Không đổi từ Stop sang Skip chỉ để một case chạy qua nếu nghiệp vụ vẫn yêu cầu approver. Cần sửa nguồn manager/job relationship/dynamic role hoặc thiết kế ngoại lệ đã duyệt.

### 5.5. Người khởi tạo trùng người duyệt

Phải có ca kiểm initiator hoặc subject được resolve làm approver. Step skipping, participant replacement và four-eye behavior có quy tắc riêng tùy loại participant và tính năng. Không kết luận “mọi workflow tự chặn self approval” nếu chưa đọc cấu hình và hành vi hỗ trợ.

SAP có chức năng Four-Eye Principle với hành vi khi initiator là người duyệt duy nhất và các lựa chọn no-approver liên quan. Cần thử đúng participant type/scenario, gồm trường hợp delegation nếu dùng. [SAP – Enabling Four-Eye Principle for Workflow Approvals](https://help.sap.com/docs/successfactors-employee-central/implementing-and-managing-workflows/enabling-four-eye-principle-for-workflow-approvals?q=available+email+template).

## 6. Kiểm dữ liệu lương trước khi kiểm ngưỡng phê duyệt

### 6.1. Khóa pay component và đơn vị so sánh

Trong các ca salary của bài, dùng recurring pay component BASE55, amount bằng **VND/tháng**, frequency monthly với annualization factor12. FTE, standard hours, currency và frequency giữ nguyên. Tỷ lệ tăng chỉ tính trên BASE55, không gồm allowance hoặc one-time bonus.

```text
Tỷ lệ tăng = (BASE mới − BASE cũ) / BASE cũ × 100%
```

Phải đọc đúng BASE cũ có hiệu lực để so sánh theo chính sách. Nếu có future salary record, không lấy tùy ý một giá trị current hoặc một pending request khác làm baseline. Quy tắc so old/new cần được nghiệp vụ xác nhận cho giao dịch backdated và future-dated.

### 6.2. Monthly amount và annualized amount

Nếu base30.000.000VND/tháng, annualized trong giả định là360.000.000VND/năm. Base33.000.000/tháng tương ứng396.000.000/năm.

```text
Mức tăng tháng = 33.000.000 − 30.000.000 = 3.000.000
Tỷ lệ tăng = 3.000.000 / 30.000.000 = 10%
Mức tăng annualized = 396.000.000 − 360.000.000 = 36.000.000
```

Annualized amount không phải tổng lương đã trả trong năm nếu thay đổi chỉ có hiệu lực từ giữa năm. Nó là giá trị quy đổi theo cấu hình pay component/frequency trong scope.

SAP mô tả annualization dựa trên pay component và frequency, với hourly frequency có cách xử lý khác. Không áp công thức monthly×12 cho mọi loại pay data. [SAP – Calculation of Annualized Values](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-compensation-data/calculation-of-annualized-values?q=currency).

### 6.3. Những trường hợp không được so hai số thô

| Thay đổi | Vì sao chưa đủ dùng công thức đơn giản |
|---|---|
| Monthly sang annual hoặc hourly | Amount có frequency khác, cần chuẩn hóa theo chính sách |
| VND sang USD | Khác currency, cần cơ sở/tỷ giá hoặc route ngoại lệ được duyệt |
| FTE/standard hours thay đổi | Cần biết so actual pay hay full-time-equivalent rate |
| Base cũ bằng0 hoặc không tồn tại | Không có denominator hợp lệ cho phần trăm tăng |
| Thêm bonus one-time | Không phải cùng recurring base trong chính sách mẫu |
| Sửa allowance nhưng base giữ nguyên | Phải biết policy dựa base hay total pay |
| Pay component theo percentage | Cần đọc basis và calculated amount, không chỉ entered value |

Hire mới không được coi là tăng lương vô hạn từ0 để chọn workflow cao. Nó thuộc hire policy riêng của mô hình bài.

### 6.4. Kiểm biên ngưỡng

Với base cũ30.000.000:

| BASE mới | Tỷ lệ tăng | Route theo chính sách mẫu |
|---|---:|---|
| 32.970.000 | 9,9% | Manager → HR |
| 33.000.000 | 10,0% | Manager → HR |
| 33.030.000 | 10,1% | Manager → HR → FIN55 |

Không chỉ thử12% và nói ngưỡng10% đã đạt. Cần kiểm dưới, đúng và trên biên. Nếu rule/display làm tròn, xác định precision và cơ sở so sánh được duyệt; không lấy phần trăm hiển thị đã làm tròn để mặc định route luôn đúng.

## 7. Quy trình kiểm thử chung cho một giao dịch

### Bước 1 — Xác minh baseline

Đọc employee/employment đúng ID, Job Information và Compensation Information hiện có, các records tương lai, position assignment, manager, pay components và nguồn dẫn dắt. Với hire, xác nhận người mẫu có/không có person/employment theo đúng quy trình; không tạo người trùng.

Lưu expected before-values của những trường cần giữ nguyên, không chỉ các trường định đổi. Điều này giúp phát hiện rule collateral như đổi job code khi chỉ định tăng lương.

### Bước 2 — Nhập đề xuất tại ngày hiệu lựcD

Dùng đúng transaction/kênh trong scope, nhập effective date và field changes. Đọc giá trị được default/derived sau khi chọn position hoặc tổ chức. Nếu value được rule gán lại, xác định nguồn trước khi submit.

Không dùng history correction để né workflow của MSS đang cần kiểm. Nếu history/import cũng là kênh triển khai, viết case riêng với expectation riêng.

### Bước 3 — Kiểm trước submit và sau tạo request

Kiểm event reason, proposed old/new values, tỷ lệ salary nếu có, workflow/routing preview nếu giao diện hỗ trợ. Sau submit, ghi request ID và xác minh participants thực đã resolve.

Một preview tên role có thể chưa chứng minh user cụ thể ở step đúng thời điểm; theo dõi actual step resolution và log. Không chỉ chụp một email.

### Bước 4 — Thử pending behavior

Trước final approval, mở lại bằng quyền thích hợp để đọc pending request và current/future data. Xác nhận proposed change không bị báo là final approved trong hồ sơ kiểm thử. Với current view, không diễn giải một hạn chế quyền xem pending thành “request không tồn tại”.

Kiểm đúng người có thể approve và người ngoài scope không thể thực hiện trái quyền. Không cấp quyền bổ sung rộng chỉ để test thuận tiện.

### Bước 5 — Hoàn tất từng bước approval

Đăng nhập/đóng vai theo môi trường thử đã được cho phép, approve theo thứ tự yêu cầu, đọc trạng thái chuyển bước và activity log. Với actor trùng nhau hoặc group, so kết quả theo resolution/skipping logic đã xác định, không chỉ đếm số dòng cấu hình.

Trong các ca cơ sở của bài, actors khác nhau và không cho approver sửa dữ liệu, để rõ đường đi. Các biến thể edit/send-back/delegation được thử riêng.

### Bước 6 — Readback sau final approval

Đọc history/future record có effective dateD, các event reasons, job/compensation fields và manager. Phân biệt đã ghi future record với đã đếnD. Không yêu cầu current view trướcD tự đổi sang giá trịD.

Nếu workflow bao phủ nhiều entities/requests, kiểm tất cả kết quả; không dừng khi Job Information đã có record nếu salary record vẫn pending hoặc không đúng.

### Bước 7 — Kiểm tại D−1 và D, cùng follow-up trong scope

Đọc as-of D−1 để xác nhận giữ baseline và D để xác nhận giá trị mới. Nếu có records sauD đã tồn tại trước, kiểm chúng theo policy propagation/overwrite của hệ thống.

Position sync, manager adaptation, reports và replication cần được kiểm riêng nếu thuộc case. Không báo payroll/FI hoàn tất khi chỉ có dữ liệu EC.

### Bước 8 — Kết luận theo từng lớp

Một case có thể “workflow route PASS, data readback FAIL” hoặc “EC data PASS, integration chưa kiểm”. Ghi rõ thay vì dùng một PASS chung.

## 8. Ca H độc lập: tuyển mới với manager và HR tổ chức đích

### 8.1. Dữ kiện

Ca H55 dùng tenant EC-T55, legal entity LE55, department DP-A55. Proposed hire dateD=01/07/N; ngày submit giả định15/06/N. Người mẫu H5501 chưa có employment trùng trong dữ kiện. Không có rehire, concurrent employment hoặc global assignment.

Position P-H55 active/available tạiD, targetFTE1, không cho nhiều incumbents, chưa có incumbent. Job J-ANL55 và các dữ liệu tổ chức liên quan active tạiD. Parent position có manager M-A55 hợp lệ theo hierarchy của ca.

Pay data: BASE55=24.000.000VND/tháng, monthly12, FTE1; không allowance/bonus hoặc pay component khác. Event reason mong đợi ER-HIRE55. Route theo chính sách là target manager M-A55 → HR-A55. Initiator OPS55; actors không trùng.

### 8.2. Các bước và điểm kiểm

| Mốc | Thao tác trong môi trường thử | Expected result |
|---|---|---|
| Trước nhập | Kiểm candidate/person/employment và position | Không tạo employment trùng; references hợp lệ tạiD |
| Nhập hire | Dùng hire wizard/pending hire flow thuộc scope | Legal entity/department/job/position đúng, manager M-A55 |
| Nhập salary | BASE55 monthly24.000.000 | Currency/frequency/FTE đúng, không nhầm annual amount |
| Submit | Gửi yêu cầu | Event reason ER-HIRE55, request subject H5501, effective dateD |
| Pending | Đọc request và status | M-A55 là first approver, HR-A55 tiếp theo; chưa nghiệm thu hire cuối |
| Approve | Hoàn tất cả hai steps | Audit thể hiện đúng actors và trạng thái hoàn tất |
| Sau approve | Đọc records ngàyD | Employment/Job/Compensation đúng các giá trị yêu cầu |
| Tại cutoffD | Kiểm position assignment và reporting | H5501 giữ P-H55, manager M-A55, FTE1 theo scope |

Annualized base theo dữ kiện là24.000.000×12=288.000.000VND/năm. Không tính tỷ lệ tăng từ0 vì đây là hire policy riêng.

### 8.3. Tiêu chí đạt và biến thể âm

Case không đạt nếu salary ghi288.000.000 với frequency monthly, thiếu HR step bắt buộc, gán sai manager hoặc position/Job Information có legal entity không nhất quán. Không đủ bằng chứng đạt chỉ vì workflow approved.

Các biến thể cần có:

- Position inactive tạiD hoặc thiếu job reference.
- Mandatory field thiếu.
- Person/employment trùng theo quy tắc nhận diện của dự án.
- Target manager không resolve được.
- Initiator không có quyền hire vào DP-A55 hoặc không được sửa pay component.
- Send-back yêu cầu sửa dữ liệu; kiểm đề xuất và routing sau khi resubmit.

Không tạo dummy manager để vượt thiếu approver. Sửa nguồn tổ chức hoặc áp quy trình ngoại lệ đã duyệt.

## 9. Ca T độc lập: điều chuyển giữa hai phòng ban trong cùng pháp nhân

### 9.1. Baseline và đề xuất

Nhân viên E5502 có baseline từ01/01/N:

| Trường | TrướcD | Đề xuất từD=01/07/N |
|---|---|---|
| Legal entity | LE55 | LE55 |
| Department | DP-A55 | DP-B55 |
| Position | P-A55 | P-B55 |
| Job code/level | J-SPEC55 / L2 | J-SPEC55 / L2 |
| Manager | M-A55 | M-B55 |
| BASE55 | 30.000.000VND/monthly | 30.000.000VND/monthly |
| FTE | 1 | 1 |

P-B55 là position hợp lệ tạiD với tổ chức/job/parent đúng dữ kiện, đủ capacity theo policy. Không có future record khác, cross-legal-entity transfer, payroll change hay salary adjustment trong ca. Event reason ER-TRF55.

Chính sách mong đợi: M-A55 ở source step → M-B55 ở target step → HR-B55 theo tổ chức đích.

### 9.2. Điều cần quan sát khi submit

Sau chọn P-B55, kiểm department/job/manager được default/sync phù hợp nguồn dẫn dắt. Không chỉ nhập trực tiếp DP-B55 trong khi vẫn để P-A55 thuộc A nếu policy là position-led.

Đọc workflow participants cụ thể. Nếu HR-A55 được resolve ở bước cuối trong khi chính sách cần HR-B55, đó là route FAIL dù cả hai đều là HR active.

Đối chiếu proposed salary vẫn30.000.000, frequency/currency không đổi. Transfer không có salary change không được tự đi vào route tăng lương cao hoặc tạo salary amount mới do rule ngoài scope.

### 9.3. Pending, rejection và approval

Trước khi final approval, ghi current/pending values đúng ngữ cảnh. Trong biến thể reject/send-back của bài, không được coi proposed transfer đã hoàn tất theoD; đọc trạng thái và bảo toàn dấu vết request. Không kết luận mọi artifact đề xuất đã bị xóa vì thao tác reject.

Ở nhánh approve cơ sở, sau khi đủ ba steps:

- As-of30/06: P-A55, DP-A55, manager M-A55.
- As-of01/07: P-B55, DP-B55, manager M-B55.
- Legal entity và job level giữ nguyên.
- BASE55 vẫn30.000.000VND/monthly.
- Position assignment cũ/mới phản ánh đúng ngày theo chức năng.
- Không có employee/employment mới được tạo chỉ để điều chuyển phòng ban.

Đọc actual manager Job Information và position hierarchy nếu thuộc scope; không nghiệm thu từ department đổi đúng mà manager còn cũ.

### 9.4. Các biến thể tổ chức có giá trị

Thử source/target manager là cùng một người trong một case riêng để xác nhận duplicate/skipping logic, thay vì áp nguyên số bước của ca khác. Thử một approver inactive hoặc thiếu HR relationship/dynamic mapping. Thử target position bắt đầuD+1 để xác nhận xử lý effective-date mismatch.

Nếu workflow dùng position relationship, cần thử future validity và thời điểm resolution thực tế. Không khẳng định chỉ cần record active tạiD là mọi participant luôn resolve đúng ngay ngày submit; đó chính là phần phải kiểm trong chức năng/release được triển khai.

## 10. Ca P độc lập: thăng chức kèm tăng base12%

### 10.1. Dữ kiện

E5503 có baseline30.000.000VND/monthly BASE55, job J-SPEC55 levelL2, position P-L255, department DP-A55, legal entity LE55, manager M-A55, FTE1.

Đề xuất từ01/07/N:

- Chuyển sang position P-L355 hợp lệ, job J-SEN55 levelL3.
- Department/legal entity vẫn DP-A55/LE55.
- Manager vẫn M-A55 theo parent position của target.
- BASE55 tăng lên33.600.000VND/monthly.
- Currency/frequency/FTE không đổi, không allowance/one-time pay.
- Event reason phù hợp promotion ER-PROM55; các job/compensation records cần được lưu theo thiết kế giao dịch của tenant.
- Thiết kế approval phải bao phủ promotion và tăng base lớn hơn10%: M-A55 → HR-A55 → FIN55.

### 10.2. Tính trước khi thao tác

```text
Mức tăng tháng = 33.600.000 − 30.000.000 = 3.600.000VND
Tỷ lệ tăng     = 3.600.000 / 30.000.000 ×100% = 12%
Annualized cũ  = 360.000.000VND
Annualized mới = 403.200.000VND
```

12% là tiêu chí chọn thêm FIN55 trong policy mẫu. Không lấy tổng lương hàng năm đã trả làm denominator; dữ kiện chỉ so recurring base cùng cơ sở.

### 10.3. Kiểm khi job và salary đổi cùng giao dịch

Chọn ngàyD và job/position mới, sau đó nhập salary. Kiểm defaults không gán job trở lại từ position cũ và pay data không bị giữ lại sai. Đọc event reason cùng các workflow outcomes thực được tạo từ Job/Compensation rules.

Không yêu cầu một số lượng workflow cố định nếu thiết kế tenant chưa quy định. Nếu thiết kế dùng một request kết hợp, phải xác nhận request chứa cả thay đổi job và pay, route đủ FIN. Nếu thiết kế dùng các requests liên quan, phải theo dõi chúng đến completion và đảm bảo các kiểm soát bắt buộc không bị bỏ. Không báo promotion hoàn tất khi chỉ job request approved còn salary request chưa xong.

Ở nhánh cơ sở, approvers không được sửa đề xuất; ca edit có route recalculation thử riêng.

### 10.4. Readback sau approval

| Nhóm dữ liệu | D−1 | D |
|---|---|---|
| Position | P-L255 | P-L355 |
| Job code/level | J-SPEC55/L2 | J-SEN55/L3 |
| BASE55 monthly | 30.000.000 | 33.600.000 |
| Legal entity/department | LE55/DP-A55 | LE55/DP-A55 |
| Manager | M-A55 | M-A55 |

Kiểm actual history effective date, event reason(s), completed requests và các trường phải giữ nguyên. Không coi salary đúng là đủ nếu job level cònL2 hoặc position vẫnP-L255.

Một biến thể quan trọng là promotion không đổi salary. Khi policy cho phép, nó vẫn phải có event reason/routing promotion, nhưng không tự tạo recurring base mới hoặc tăng lương mặc định.

## 11. Ca C độc lập: salary-only tại đúng ngưỡng10%

### 11.1. Dữ kiện và expected route

E5504 giữ nguyên LE55, DP-A55, position P-C55, job J-SPEC55/L2, manager M-A55 và FTE1. BASE55 trướcD là30.000.000VND/monthly. Đề xuất từ01/07/N là33.000.000, không đổi thành phần nào khác.

Theo bảng policy, tăng đúng10% dùng M-A55 → HR-A55, không có FIN55 bắt buộc. Event reason ER-PAY55.

### 11.2. Điều kiện đạt

- Rule phân biệt đúng “lớn hơn10%” với “lớn hơn hoặc bằng10%”.
- Proposed salary, currency, frequency và ngàyD đúng.
- Không tự đổi position, job, department hoặc manager.
- Workflow đủ các approvers theo route chuẩn.
- Readback BASE55 tạiD là33.000.000, tạiD−1 là30.000.000.
- Audit liên hệ được với request và actor đã hoàn tất.

Có thể có compensation history record mới; không bắt buộc phải có một Job Information change không cần thiết chỉ để cả hai khối cùng xuất hiện trong lịch sử. Kiểm theo những entities thực sự được thay đổi và cơ chế của tenant, tránh viết test đếm một số record máy móc.

### 11.3. Bộ thử biên trên baseline độc lập

Để không cộng dồn tăng lương, chạy các biến thể9,9%,10%,10,1% trên **baseline30.000.000 đã được xác định riêng cho từng case** hoặc reset theo quy trình thử được phép. Không lấy mức33.000.000 của case vừa approved làm base cho case tiếp mà vẫn ghi kỳ vọng10,1% từ30.000.000.

Biến thể33.030.000 phải thêm FIN55 theo policy. Nếu nó không thêm, đọc precision, old/new value và rule evaluation; không sửa tay request participants rồi đánh dấu business rule PASS.

## 12. Kiểm các nhánh workflow ngoài luồng thuận

### 12.1. Send back và resubmit

Thiết kế cần xác định người nhận khi send back, dữ liệu được phép sửa và routing sau resubmit. Người kiểm thử cần lưu request identity/status và proposed values trước/sau; không tự suy mọi send-back luôn tạo request ID mới hoặc luôn giữ nguyên toàn bộ participants.

Ví dụ mẫu: HR trả lại salary request vì nhập sai effective date hoặc thiếu lý do. Initiator sửa theo yêu cầu và submit lại. Expected result là các fields được duyệt phải đúng, audit giữ được quá trình xử lý và route cuối vẫn đáp ứng policy hiện hành. Không chỉ kiểm request đã quay về manager.

### 12.2. Reject, cancel và không coi proposal là final

Trong biến thể reject/cancel, cần kiểm trạng thái request và dữ liệu cuối theo ngày hiệu lực. Một đề xuất bị từ chối không được ghi nhận trong báo cáo nghiệm thu như salary mới đã approved.

Tuy nhiên, không khẳng định mọi draft, pending artifact hoặc audit record đều bị xóa. Hành vi lưu dấu của hệ thống phụ thuộc quy trình; test phải phân biệt không có thay đổi final hiệu lực với không còn bất kỳ record kỹ thuật/lịch sử nào.

Nếu có nhiều requests liên quan Job/Compensation, thử một phần được duyệt còn phần kia bị từ chối. Kết quả cần được đánh giá theo thiết kế tổng thể: có cần hoàn tác, xử lý bổ sung hay không được tuyên bố hoàn tất promotion. Không tự giả định giao dịch nhiều entities luôn all-or-nothing ở mọi kênh.

### 12.3. Approver được phép chỉnh đề xuất

SAP phân biệt các lựa chọn cho phép approver sửa có route change, sửa không đổi route hoặc không được sửa. Cần kiểm cơ chế thực tế cùng policy. [SAP Learning – Configuring Workflows in Employee Central](https://learning.sap.com/courses/sap-successfactors-employee-central-core-academy/configuring-workflows-during-implementation_a0840dea-10fb-4626-bd53-7c3795cbf3b8).

Biến thể mẫu: request ban đầu tăng9,9% không cần FIN. Một approver muốn sửa thành12%. Nếu policy yêu cầu mọi mức>10% phải có FIN, thiết kế phải đảm bảo route được xác định lại phù hợp hoặc hạn chế thao tác để không vượt kiểm soát. Cần thử cụ thể:

1. Actor có được phép sửa amount không?
2. Sau sửa, event reason và workflow/routing có được xác định lại theo lựa chọn hỗ trợ không?
3. FIN55 có xuất hiện khi giá trị cuối là12% không?
4. Các approvals trước đó được giữ/khởi động lại thế nào theo thiết kế?
5. Audit và final salary có phản ánh đúng giá trị cuối được phê duyệt không?

Không chấp nhận kết quả12% thiếu FIN chỉ vì request gốc9,9% đã có route hợp lệ. Nếu dùng Edit without Route Change, phải đánh giá policy/control đủ chưa; không đổi setting rộng toàn tenant để sửa tạm một case.

### 12.4. Thiếu approver

Với mỗi loại role/dynamic group/position relationship đang dùng, có case không resolve được người:

- Subject không có manager phù hợp.
- Target position cha trống hoặc dữ liệu future chưa resolve theo chức năng.
- HR dynamic role không có mapping cho department đích.
- Group không có thành viên active/đủ điều kiện.
- Quy tắc loại trùng/self-approval khiến một step không còn approver.

Theo policy mẫu, step bắt buộc không được tự bỏ để giao dịch hoàn tất. Kết quả cần có thông báo/trạng thái rõ và quy trình xử lý bởi người có thẩm quyền; sau sửa nguồn cần kiểm request có được xử lý đúng theo chức năng hay phải submit/correct theo thiết kế.

Không chỉ kiểm tên step “HR Approval” tồn tại trong workflow definition. Phải biết step thực đã resolve được ai và có bị skip không.

### 12.5. Actor trùng, delegation và thay approver

Thử initiator trùng subject, initiator trùng một approver, source/target manager trùng và một người xuất hiện ở hai step. Participant replacement/skipping có thể làm số steps thực khác cấu hình. Expected result cần dựa trên tính năng/quy tắc được áp dụng, không đếm cấu hình như số chữ ký độc lập.

Nếu delegation hoặc admin reassignment được sử dụng, kiểm quyền và audit của người được giao; không coi delegate là người không liên quan chỉ vì không có tên trong source role. Cũng không mặc định mọi chính sách four-eye được giữ giống hệt trong mọi đường delegation; phải thử phạm vi tổ chức thực yêu cầu.

Notification tới CC/contributor không thay step approval. Nếu một step biến mất nhưng người đó vẫn nhận email, đó chưa phải bằng chứng control được giữ.

### 12.6. Thay đổi tổ chức trong lúc request pending

Ví dụ transfer đã pending, source manager rời vị trí hoặc target department đổi HR mapping trước final approval. Cần biết participant resolution/revalidation của chức năng và quy trình vận hành; không tự khẳng định workflow luôn “đóng băng” hoặc luôn tự giải lại mọi approver.

Case phải ghi thời điểm submit, dữ liệu tổ chức sử dụng lúc đó, thời điểm thay đổi và actual outcome. Nếu cần admin xử lý request, giữ evidence về actor và lý do. Không tạo người giả hoặc đổi manager subject để chuyển request đến một approver thuận tiện.

## 13. Thời gian hiệu lực và các giao dịch chồng nhau

### 13.1. Approval trước ngàyD

Submit15/06, approve20/06, effective01/07 là một timeline bình thường trong ca mẫu. Kiểm future record ngày01/07 và current trước01/07 riêng. Nếu HR user không có quyền xem future data, báo giới hạn quyền; không tạo thêm request ngày20/06 để làm dữ liệu “hiện ngay”.

### 13.2. Approval sau ngàyD

Nếu request effective01/07 nhưng final approval05/07, cần kiểm policy của tenant và các hệ thống downstream. Ngày hiệu lực lịch sử có thể có tác động retroactive theo quy trình; approval date không tự là effective date mới.

Không tính truy lĩnh hoặc tạo FI accrual từ chính bài kiểm EC nếu chưa có dữ kiện payroll/kế toán. Ghi nhận rằng case EC đã approved với ngàyD và xác minh các bước tích hợp/retro nếu nằm trong phạm vi riêng.

### 13.3. Future record đã tồn tại

Baseline có salary record01/08 đã được ghi từ trước; nay thêm change01/07. Cần biết rule/propagation và chính sách xử lý record01/08. Không giả định mức mới01/07 tự áp dụng mãi hoặc tự sửa hết mọi record tương lai.

Một test có ích ghi salary tại30/06,01/07,31/07 và01/08. Nếu01/08 trở về mức cũ do record tương lai đã tồn tại, phải đánh giá theo thiết kế/nhu cầu; không gọi một màn hình current tháng7 là bằng chứng cho toàn bộ timeline.

### 13.4. Nhiều requests pending cho cùng người/khối dữ liệu

Có thể có chính sách hạn chế giao dịch chồng nhau hoặc cơ chế xử lý các changes khác ngày. Expected behavior phải được xác nhận. Không submit nhiều lần cùng dữ liệu chỉ vì người thử chưa thấy email; kiểm request list, log và readback để tránh tạo đề xuất trùng.

Nếu cần thử hai changes cùng ngày, phải hiểu sequence của đối tượng và chức năng được hỗ trợ. Không viết test yêu cầu một số history rows cố định cho mọi scenario, nhưng phải chứng minh trạng thái cuối và audit đúng.

## 14. Kiểm theo kênh và tác động ngoài EC

### 14.1. UI, history, import và API là các đường kiểm thử khác

| Kênh | Cần kiểm riêng |
|---|---|
| MSS/HR action UI | Field/defaults, event derivation, workflow route, quyền và pending behavior |
| History insert/correction | Quyền cao, rule/workflow behavior và mục đích correction so với sự kiện mới |
| Employee data import | Template, keys/dates, rule/workflow support, logs và readback từng record |
| API | Permissions, operation/options, validation/workflow support và response/correlation reference |
| Publish từ sản phẩm khác | Mapping, rule/workflow behavior được hỗ trợ và kết quả EC |

Không lấy UI PASS để suy API PASS. Ngược lại, import có workflow hoặc rule khác hành vi UI không tự là bug nếu đúng chức năng; cần đánh giá nó có đáp ứng yêu cầu kiểm soát của dự án không.

Một “success” ở lớp nhận file/API không đủ chứng minh approved effective record. Đọc processing results, workflow status và Job/Compensation readback.

### 14.2. Position-led synchronization phải được đưa vào expectation

Nếu chọn target position làm nguồn job/department, kiểm dữ liệu final sau sync, không chỉ proposed values người dùng nhập. Với ca promotion, position vẫn jobL2 mà employee đề xuấtL3 có thể bị rule gán lại; lỗi nằm ở nguồn hoặc transaction design cần sửa trước khi đánh giá workflow.

Nếu thay position master có workflow riêng, phân biệt approval position change với approval employee transfer/promotion. Duyệt position mới không tự là duyệt một employee assignment hoặc salary change nếu policy yêu cầu riêng.

### 14.3. Payroll, replication và FI là những kiểm soát tiếp nối

EC salary approved không chứng minh:

- Payroll đã nhận đúng record/ngày.
- Payroll đã tính và trả lương mới.
- Truy lĩnh/retroactive amount đã được xác định.
- Chi phí/công nợ/payroll posting đã hạch toán vào FI đúng account/cost object.

Nếu scope tích hợp được giao, thêm bước kiểm mapping, outbound/inbound log, effective date, payroll master/run và chứng từ FI liên quan. Nếu chưa kiểm, ghi rõ “EC approved/readback PASS; downstream chưa kiểm” thay vì báo toàn chu trình hoàn tất.

Department/cost center/manager changes cũng có thể ảnh hưởng workflow hoặc cost assignment theo cấu hình. Không tự tạo một bút toán điều chuyển chi phí chỉ vì employee department đổi.

### 14.4. Notification là bằng chứng hỗ trợ

To-Do, inbox hoặc notification có ích để xác minh delivery theo thiết kế, nhưng không thay request status và approval audit. Một email không tới có thể là vấn đề notification dù workflow vẫn pending đúng; một email tới không chứng minh dữ liệu đã approved.

Trong môi trường thử, dùng các cơ chế test notification được phép. Không gửi thử đến địa chỉ cá nhân thật chỉ để chứng minh mail hoạt động khi không thuộc scope.

## 15. Ma trận phát hiện và chẩn đoán

| Phát hiện | Kiểm tra ưu tiên | Cách xử lý cần tránh |
|---|---|---|
| Đổi department nhưng route vẫn HR nguồn | Context/dynamic role input và proposed data | Thêm tay HR đích rồi báo rule PASS |
| Tăng đúng10% vẫn vào route>10% | Điều kiện so sánh, baseline, precision, rounding | Đổi số lương để vượt test |
| Promotion approved nhưng job code cũ | Position source, sync rule và entity completion | Chỉ nhìn salary đúng để nghiệm thu |
| Pending request không thấy ở profile một user | Quyền pending/future view và request tools | Submit lại ngay |
| Workflow approved mà current trướcD chưa đổi | Effective date và future record | Tạo change ngày hôm nay |
| Target manager không resolve | Parent/incumbent/time slice, role và workflow context | Gán manager giả hoặc skip step bắt buộc |
| Base mới có vẻ lớn gấp12 | Amount/frequency và annualized display | Tự chia số trên report mà không sửa nguồn |
| Pay-only làm đổi manager/position | Rule side effect, source authority, defaults | Bỏ kiểm các fields “không liên quan” |
| Reject nhưng report vẫn có mức đề xuất | Report dùng pending/proposed hay final, refresh/cutoff | Ghi ngược salary khi chưa biết data state |
| Import thành công nhưng chưa có record cuối | Workflow/processing status và readback | Full purge/reimport theo thói quen |
| FIN step mất sau approver sửa12% | Edit transaction/route recalculation và policy | Chấp nhận route cũ9,9% |
| Manager tự duyệt request của mình | Actor identity, four-eye/skip/delegate behavior | Giả định feature luôn chặn mọi trường hợp |
| EC đúng nhưng payroll sai | Mapping/log/effective date ở downstream | Sửa salary EC thêm lần nữa để “đẩy lại” khi chưa chẩn đoán |

## 16. Hồ sơ kết quả để người khác kiểm lại được

Mỗi test case nên ghi:

```text
Case ID:
Loại giao dịch và kênh:
Subject person/employment/position:
Initiator và vai trò:
Effective date / thời điểm submit / cutoff kiểm:
Baseline fields, pay components và future records:
Proposed field changes:
Event reason mong đợi / thực tế:
Policy threshold và phép tính nếu có:
Workflow request IDs:
Expected participants và source/target context:
Actual resolved participants, step status và audit:
Pending-state check:
Approval/reject/send-back outcome:
Readback D−1 / D / ngày tương lai liên quan:
Position/sync/integration follow-up thuộc scope:
PASS/FAIL theo từng lớp:
Bằng chứng và giới hạn còn lại:
```

Không cần lưu dữ liệu nhạy cảm ngoài phạm vi cần kiểm. Dùng test IDs và cơ chế lưu evidence được tổ chức cho phép.

Ví dụ kết luận phù hợp với case salary-only:

> E5504, BASE55 tăng30.000.000→33.000.000VND/monthly từ01/07/N, đúng10%. Route actual có M-A55 và HR-A55 theo policy; final request đã hoàn tất. Readback30/06 giữ30.000.000,01/07 là33.000.000; job, position, department và manager giữ baseline. Payroll/replication/FI chưa nằm trong kết luận này.

Ví dụ không đạt:

> Event reason và salary mới đúng nhưng actual route thiếu FIN55 cho mức tăng12%. Không nghiệm thu chỉ vì một HR user đã approve; cần xử lý workflow policy/rule và đánh giá request đã tạo theo quy trình.

## 17. Bài tập thực hành

Các bài dưới đây **độc lập**. Mọi policy là giả định; không cộng mức lương giữa các bài. Tự giải trước khi xem mục18.

### Bài 1 — Trạng thái và phạm vi

Đánh dấu đúng hoặc sai và giải thích:

1. Request đã submit có nghĩa salary mới đã final approved.
2. Approval trước ngày hiệu lực có thể tạo record tương lai trong khi current view vẫn là giá trị cũ.
3. Một CC recipient nhận email đủ chứng minh họ là step approver.
4. Promotion nhất thiết phải có salary increase.
5. UI transfer PASS tự chứng minh import/API dùng cùng route.
6. EC salary approved tự chứng minh FI đã hạch toán payroll.
7. Report phải phân biệt pending/proposed values với final effective data.
8. Tăng lương phải so trên cùng pay component, currency, frequency và basis theo policy.

### Bài 2 — Tính ngưỡng approval

Policy độc lập: base increase lớn hơn10% cần manager→HR→Finance; từ0 đến10% cần manager→HR. BASE cũ25.000.000VND/monthly, annualization12, FTE không đổi.

Ba case dùng baseline độc lập: BASE mới27.475.000;27.500.000;27.750.000. Tính rate và route của từng case; tính annualized base cũ và mức27.750.000 mới. Có được lần lượt apply cả ba case trên cùng record mà vẫn dùng25.000.000 làm old value thực không?

### Bài 3 — Transfer theo source/target

E561 đang DP-X, manager M-X, HR role HR-X. Proposed transfer cùng legal entity từD sang DP-Y, manager M-Y, HR-Y. Salary/job level giữ nguyên. Policy: source manager→target manager→HR target.

Actual workflow có M-X→M-Y→HR-X. Fields proposed đúng. Kết quả route đạt chưa? Cần kiểm những context/mapping nào? Nếu target position còn thuộc DP-X, vì sao không nên chỉ đổi participant tay để hoàn tất?

### Bài 4 — Promotion và pay request chưa cùng hoàn tất

E562 có jobL2/base30triệuVND/monthly. Promotion từD lênL3/base33,6triệu. Thiết kế tenant tạo các requests liên quan Job/Compensation và yêu cầu đủ manager, HR và Finance cho phần pay>10%.

Job request approved; salary request vẫn pending Finance. Report job mới đã thấyL3 trong scope future view. Có thể nghiệm thu toàn promotion+pay chưa? Tính rate và annualized mới. Phải kiểm gì ởD−1/D và những dữ liệu nào không được coi đã hoàn tất?

### Bài 5 — Approver sửa qua ngưỡng

Case salary ban đầu tăng9%, route manager→HR. Trong tenant có lựa chọn approver edit; policy vẫn yêu cầu Finance cho mọi mức cuối>10%. HR sửa đề xuất thành12%, nhưng actual route vẫn kết thúc sau HR.

Hãy xác định control không đạt và những setting/rule cần đọc. Có đủ căn cứ chấp nhận vì request gốc là9% không? Nếu không muốn cho phép người duyệt sửa qua biên mà không kiểm lại, thiết kế cần làm rõ điều gì?

### Bài 6 — Không resolve approver bắt buộc

Một transfer cần target HR là step bắt buộc. Dynamic role của department mới không có người; workflow config dùng Skip this Step, request đi tiếp và hoàn tất. Các fields final đúng.

Case có đạt policy không? Nêu nguồn cần sửa và phép thử lại. Vì sao không đổi policy bằng lời “HR không có thì bỏ qua” chỉ để giữ test PASS?

### Bài 7 — Future data và request chồng nhau

Baseline salary20triệuVND/monthly có hiệu lực từ01/01/N. Đã có một future record22triệu từ01/09/N theo quyết định trước. Nay request23triệu effective01/08/N, submit15/07 và approved20/07. Không có dữ kiện rằng record01/09 được tự cập nhật.

Cần đọc salary ở những ngày nào? Có thể kết luận23triệu áp mãi từ01/08 không? Nếu current view20/07 vẫn20triệu, có cần submit thêm một change ngày20/07 để “kích hoạt” không?

### Bài 8 — Frequency, FTE và downstream

Ba tình huống độc lập:

1. Old BASE5.000USD/monthly, new60.000USD/annual; cùng annualization theo dữ kiện là12 và1. Có thể gọi đây là tăng1.100% từ hai amount thô không?
2. BASE đổi cùng FTE0,5→1,0. Policy muốn so full-time-equivalent rate nhưng case chỉ so entered amount. Cần làm rõ điều gì trước khi chọn route?
3. Salary EC mới đã approved đúng, nhưng chưa có log replication/payroll run. Có thể báo salary đã được trả hoặc chi phí FI đã ghi chưa? Cần bổ sung evidence gì nếu scope yêu cầu end-to-end?

## 18. Đáp án để tự đối chiếu

### Đáp án bài 1

1. **Sai.** Submit có thể chỉ tạo pending request; phải kiểm approvals và final data.
2. **Đúng.** Đọc future record và current/as-of date riêng.
3. **Sai.** CC notification không thay step approval.
4. **Sai.** Promotion có thể đổi công việc/cấp độ mà salary không đổi theo policy.
5. **Sai.** Các kênh cần case và expectation riêng theo chức năng hỗ trợ.
6. **Sai.** EC, payroll và FI là các bước/bằng chứng khác.
7. **Đúng.** Nếu report lẫn pending với approved, kết luận thực hiện thay đổi sẽ sai.
8. **Đúng.** Phải chuẩn hóa cơ sở trước khi tính percentage.

### Đáp án bài 2

| BASE mới | Tỷ lệ tăng | Route |
|---|---:|---|
| 27.475.000 | (2.475.000/25.000.000)=9,9% | Manager→HR |
| 27.500.000 | 10,0% | Manager→HR |
| 27.750.000 | 11,0% | Manager→HR→Finance |

Annualized cũ25.000.000×12=300.000.000VND/năm. Annualized mới của case27.750.000 là333.000.000VND/năm.

Không apply nối tiếp rồi coi old value vẫn25triệu nếu record baseline thực đã đổi. Mỗi case cần baseline riêng/reset có kiểm soát hoặc expected calculation mới theo trạng thái thực. Tránh cộng dồn dữ liệu của các bài/case độc lập.

### Đáp án bài 3

Route FAIL ở bước HR vì dùng HR-X thay vì HR-Y theo policy target. Cần đọc proposed department, workflow context, dynamic role inputs/mapping và actual resolved participant.

Nếu target position vẫn thuộc DP-X trong mô hình position-led, đề xuất có thể không nhất quán hoặc bị sync gán lại. Phải xác nhận/sửa nguồn position/assignment đúng nghiệp vụ và rule, không chỉ thay tay approver. Đổi participant thủ công có thể xử lý một request theo quyền nhưng không chứng minh rule của mô hình đã đúng.

### Đáp án bài 4

Chưa nghiệm thu toàn bộ promotion+pay. Job component có thể đã approved theo thiết kế, nhưng salary approval chưa hoàn tất.

```text
Rate = (33,6 −30)/30 = 12%
Annualized mới = 33,6×12 = 403,2triệuVND
```

Kiểm Job/Compensation request identities/status, Finance step, future/history records và readback trướcD/tạiD. Không gọi proposed salary33,6 là final approved chỉ vì jobL3 đã hiện. Nếu phần salary bị reject hoặc D đến trước approval, cần xử lý theo thiết kế và downstream scope, không tự báo transaction toàn vẹn đã hoàn tất.

### Đáp án bài 5

Control>10% cần Finance không được bao phủ với giá trị cuối12%. Request gốc9% không phải căn cứ bỏ Finance sau sửa.

Đọc Edit Transaction option, route recalculation/event reason derivation, rule inputs, permissions cho edit và activity log. Thiết kế phải quyết định cho phép sửa có rerouting thích hợp hay giới hạn editing để không vượt policy; cần thử thực tế sau thay đổi. Không thêm Finance tay rồi báo rule PASS.

### Đáp án bài 6

Không đạt policy dù final fields đúng. Step bắt buộc đã bị skip do thiếu mapping/approver.

Sửa nguồn dynamic role/HR assignment hoặc cấu hình exception được phê duyệt; kiểm no-approver behavior giữ đúng control. Thử lại với department có HR hợp lệ và biến thể không có HR để xác nhận không hoàn tất âm thầm.

Thay policy để giữ PASS là thay tiêu chí sau khi biết lỗi, không phải nghiệm thu. Nếu doanh nghiệp thực sự chấp nhận ngoại lệ, phải có quyết định rõ và update expectation/test trước khi kết luận.

### Đáp án bài 7

Cần đọc ít nhất20/07,31/07,01/08,31/08 và01/09 cùng history/future records và request đã approved. Tại20/07 current giữ20triệu là phù hợp timeline.

Không đủ căn cứ nói23triệu áp mãi vì có record22triệu từ01/09. Cần xác định policy và hành vi với record tương lai, xử lý nếu nghiệp vụ muốn thay đổi nó. Không submit thêm change ngày20/07 chỉ để “kích hoạt”; effective date của request là01/08.

### Đáp án bài 8

1. Không. Old annualized=5.000×12=60.000USD/năm; new=60.000×1=60.000USD/năm. Theo cơ sở annualized của dữ kiện không có tăng. Đây là đổi frequency cần route/validation phù hợp, không dùng policy same-frequency một cách máy móc.
2. Cần biết entered amount là actual pay hay rate nào, cách quy đổi theo FTE/standard hours và baseline được policy chọn. Chưa chuẩn hóa thì không có rate đáng tin để route. Không tự chia/nhân FTE theo suy đoán.
3. Chưa. Cần mapping/replication logs và records nhận ở payroll, kết quả payroll run/payment theo scope, cùng chứng từ payroll posting FI và account/cost assignment nếu end-to-end yêu cầu. EC approval chỉ chứng minh phần đã kiểm trong EC.

## 19. Câu hỏi chốt khi nghiệm thu

Một bộ kiểm thử đạt cần giải thích được ai đề xuất thay đổi cho ai, vào ngày nào, thay fields nào, vì event reason nào và đi qua những người duyệt nào theo tổ chức source/target. Nó phải giữ đủ bằng chứng từ pending request đến final records có hiệu lực.

Tuyển mới, điều chuyển, thăng chức và salary change cần những expected results khác nhau. Phần dùng chung là xác minh baseline, policy, resolved participants, ngày hiệu lực, history và các follow-up thật sự trong scope. Khi các lớp này được kiểm riêng, người thực hiện có thể chỉ ra chính xác lỗi nằm ở dữ liệu tổ chức, rule, phê duyệt hay hệ thống tiếp nhận.
