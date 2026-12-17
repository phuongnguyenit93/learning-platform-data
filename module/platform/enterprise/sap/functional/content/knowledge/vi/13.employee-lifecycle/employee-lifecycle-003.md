# Cấu hình event reason, business rule, effective dating và workflow cho các thay đổi nhân sự

Một quyết định điều chuyển có thể đã được duyệt nhưng chưa đến ngày hiệu lực. Một bản ghi nhân sự đúng ở hệ thống nguồn vẫn có thể chưa được hệ thống kế toán đích chấp nhận. Một phiếu làm thêm bổ sung sau điều chuyển vẫn có thể thuộc trung tâm chi phí cũ theo ngày làm việc gốc.

Cấu hình thay đổi nhân sự phải giữ được các quan hệ này. **Event reason xác định ý nghĩa thay đổi; business rule kiểm tra hoặc suy ra dữ liệu; effective dating xác định thời gian áp dụng; workflow xác định cách phê duyệt.** Bốn thành phần cần được kiểm chung với dữ liệu tổ chức, quyền và trạng thái tích hợp để kết quả cuối cùng có thể truy đến chứng từ chi phí.

## 1. Phạm vi sản phẩm và mục tiêu kiểm chứng

### 1.1. Phạm vi cấu hình

Các khái niệm và công cụ chính trong bài thuộc **SAP SuccessFactors Employee Central — EC**: Event Reason, Job Information, Configure Business Rules, Manage Business Configuration và workflow của EC. Tên màn hình, rule scenario, quyền và hành vi có thể thay đổi theo release và trải nghiệm People Profile.

Không xem event reason của EC là cùng một cấu hình với personnel action/action reason của SAP ERP HCM. Nếu doanh nghiệp dùng EC tích hợp payroll hoặc S/4HANA, cần xác định mapping và chương trình tích hợp tương ứng. Một rule trong EC không tự thay thế cấu hình payroll, FI hoặc quyền giao dịch trên ứng dụng khác.

Các mã rule/workflow/event reason bắt đầu bằng Z trong bài là **thiết kế minh họa**, không phải mã SAP cung cấp sẵn. Mã NV-07, DC-07, OT-07 và chứng từ chi phí thuộc dữ liệu thực hành HR-07.

### 1.2. Kết quả cần đạt

Người học cần làm được:

- Phân biệt event, event reason, mã quyết định và workflow request.
- Chọn đúng thao tác tạo thay đổi có hiệu lực mới và sửa dữ liệu đã ghi sai.
- Thiết kế điều kiện rule dựa trên dữ liệu trước/sau tại đúng mốc hiệu lực.
- Gắn rule vào đúng entity, scenario, trigger và context.
- Kiểm event reason được xác định trước bước lựa chọn workflow.
- Xác nhận approver thực tế, dữ liệu đề xuất, quyền và kết quả sau duyệt.
- Giữ nguyên hai khoảng phân công của HR-07 khi gặp lỗi mapping hoặc hồi tố.
- Nối ngày làm việc gốc đến cost center và chứng từ chi phí.

Bài không dùng mức lương thực tế hay hồ sơ cá nhân thật. Mức tiền trong HR-07 chỉ dùng kiểm thử; bỏ qua thuế, bảo hiểm và các khoản ngoài đề.

## 2. Dữ kiện HR-07 dùng trong bài

### 2.1. Nhân viên và quyết định điều chuyển

Công ty giả lập NS01, giờ Việt Nam, tiền VND. NV-07 vào làm ngày **01/07/2026** theo TD-07, mã đăng nhập U-07. Quyết định DC-07 được duyệt ngày **13/07/2026**, có hiệu lực từ **00:00 ngày 16/07/2026**. A và B cùng thuộc NS01.

| Khóa phân công nghiệp vụ | Khoảng ngày thuộc tình huống | Đơn vị | Trung tâm chi phí | Người duyệt công |
|---|---|---|---|---|
| NV-07/A | 01/07–15/07/2026, gồm cả hai đầu | A | CC-A | QL-A |
| NV-07/B | 16/07–31/08/2026, gồm cả hai đầu | B | CC-B | QL-B |

Một nhân viên có hai bản ghi phân công. Không tạo nhân viên thứ hai khi ghi DC-07. Phát lại TD-07 hoặc DC-07 cùng mã và cùng nội dung phải không làm tăng số người hoặc tạo thay đổi trùng.

Trong EC, khóa kỹ thuật của person, employment, user và effective-dated record cần được map rõ; không mặc định NV-07/A và NV-07/B là hai userId. Chúng là khóa phân công nghiệp vụ của đề.

### 2.2. Nhánh lỗi và nhánh hồi tố liên quan

- Khi nhận DC-07, hệ thống đích chưa có CC-B: ghi ngoại lệ MAP-07, chặn chốt lương NV-07, không tự gán cả tháng sang CC-A.
- Sau khi đồng bộ CC-B, gửi bù DC-07, chạy lại và đối chiếu hai khoảng ngày. Chỉ bỏ chặn sau khi HR và kế toán ký xác nhận.
- Ngày 05/08, QL-A xác nhận OT-07 bị bỏ sót: 2 giờ làm thêm ngày **14/07**.
- Ngày 06/08, HR duyệt bổ sung qua quy trình hồi tố; giữ nguyên L-07 đã khóa.
- RET-07 chỉ ghi chênh **150.000 đồng** trong tháng 8 về **CC-A** theo ngày làm việc gốc.
- Không cấp lại quyền quản lý hồ sơ hiện tại cho QL-A để xử lý phiếu lịch sử.

Nhánh nghỉ việc TV-07 có hiệu lực từ 00:00 ngày 01/09 được thử riêng trên bản sao, không tính thêm lương. Bài chỉ dùng nhánh này để phân biệt thao tác kết thúc hợp đồng với rule suy ra một thay đổi công việc thông thường.

## 3. Phân biệt bốn thành phần cấu hình

| Thành phần | Vai trò | Ví dụ trong bài | Không được tự suy ra |
|---|---|---|---|
| Event | Phân loại sự kiện nhân sự cấp hệ thống | Hire, Transfer, Data Change, Termination | Không phải mã quyết định DC-07 |
| Event reason | Lý do cụ thể gắn với event và hành vi trạng thái liên quan | Z_TRF_UNIT_CC | Không tự là một luồng phê duyệt |
| Business rule | Kiểm dữ liệu, đề xuất giá trị hoặc xác định reason/workflow trong context hỗ trợ | Z_ERD_JOB_CHANGE | Tạo rule chưa có nghĩa rule đã được gắn và chạy |
| Effective dating | Lưu và đọc thay đổi theo thời gian có hiệu lực | A đến 15/07; B từ 16/07 | Ngày duyệt không tự trở thành ngày hiệu lực |
| Workflow | Gửi đề xuất đến người có trách nhiệm và ghi lịch sử quyết định | Z_WF_TRANSFER | Được duyệt không chứng minh tích hợp đích đã thành công |

SAP mô tả yêu cầu event/event reason đối với thay đổi Job/Compensation Information tại [Event Reasons in Employee Central](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/b14dd15ca58f43e0856184a740a4b212/67bdc75d869a43db961b1e981b38b7aa.html).

### 3.1. Mã lý do không phải mã giao dịch

Một event reason như Z_TRF_UNIT_CC có thể được dùng cho nhiều nhân viên, nhiều quyết định điều chuyển. DC-07 chỉ định một quyết định cụ thể cho NV-07; workflow request còn có ID riêng.

Hồ sơ cần giữ quan hệ:

~~~text
NV-07 / employment tương ứng
    └─ quyết định DC-07
        ├─ event: Transfer
        ├─ event reason: Z_TRF_UNIT_CC, mã minh họa
        ├─ ngày hiệu lực: 16/07/2026
        ├─ workflow request: ID do hệ thống ghi nhận
        └─ message tích hợp: ID gửi/nhận và trạng thái đích
~~~

Dùng event reason làm khóa chống trùng sẽ sai: hai quyết định khác nhau có thể cùng lý do. Chống trùng cần dựa trên định danh yêu cầu và khóa dữ liệu phù hợp của quy trình.

### 3.2. Trạng thái của event reason và employee status

Cần phân biệt:

- Bản ghi reason có đang hoạt động, đúng hiệu lực và được phép sử dụng không?
- Reason có làm thay đổi employee status không?

Với điều chuyển A → B trong cùng NS01, yêu cầu là giữ quan hệ lao động đang hoạt động. Reason cho thay đổi công việc thông thường cần được cấu hình theo cách **không đổi employee status**, thường gặp giá trị No Selection trong trường employee status của reason. Không tùy ý đặt Active cho mọi reason chỉ vì nhân viên đang active; điều đó có thể thay đổi cách reason xuất hiện trong giao diện và hành vi hệ thống.

Hire và Termination có yêu cầu trạng thái riêng, được xử lý bằng nghiệp vụ chuyên biệt. SAP giải thích các khác biệt giao diện và điều kiện reason trong [Event Reasons in Employee Central](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/b14dd15ca58f43e0856184a740a4b212/67bdc75d869a43db961b1e981b38b7aa.html).

## 4. Thiết kế danh mục event reason

### 4.1. Lập bảng quyết định trước khi tạo mã

Bảng minh họa cho tenant đào tạo:

| Mục đích | Event tương ứng cần chọn trong tenant | Event reason minh họa | Tác động trạng thái dự kiến | Cách khởi tạo |
|---|---|---|---|---|
| Tuyển mới theo TD-07 | Hire | Z_HIRE_STD | Nhân viên bắt đầu quan hệ làm việc | Luồng hire chuyên biệt |
| Điều chuyển đơn vị và cost center trong cùng công ty | Transfer | Z_TRF_UNIT_CC | Không đổi employee status | Job change có kiểm tra và workflow |
| Sửa thuộc tính công việc thông thường được cho phép | Data Change | Z_JOB_DATA | Không đổi employee status | Job change hoặc thao tác quản trị được kiểm soát |
| Kết thúc hợp đồng trong nhánh TV-07 | Termination | Z_TERM_CONTRACT | Kết thúc theo quy trình termination | Luồng termination chuyên biệt |
| Bổ sung OT-07 | Quy trình time/payroll tương ứng | Không mặc định cần reason Job Information mới | Không chuyển đơn vị hiện tại | Phê duyệt hồi tố công/lương |

Không tạo một Job Information transfer ngược về A chỉ để tính 2 giờ OT-07 ngày 14/07. Chi phí lịch sử cần đọc phân công theo ngày làm việc; master hiện tại vẫn thuộc B sau 16/07.

### 4.2. Kiểm cấu hình reason

Với từng reason, ghi rõ:

1. Code và tên có nghĩa ổn định.
2. Event hệ thống được gán.
3. Employee status/hành vi có liên quan.
4. Hiệu lực và trạng thái bản ghi reason.
5. Phạm vi quyền được chọn reason nếu dùng chọn tay.
6. Rule nào suy ra hoặc kiểm reason.
7. Workflow nào được lựa chọn khi reason này dùng.
8. Kênh UI/import/API nào được phép sử dụng.

Việc tạo reason có thể được thực hiện qua Manage Organization, Pay and Job Structures theo cấu hình/release. SAP trình bày quy trình và vai trò reason trong [Creating Event Reasons in SAP SuccessFactors Employee Central](https://learning.sap.com/courses/sap-successfactors-employee-central-core-academy/creating-event-reasons-during-implementation_c7d86a74-dd22-4a27-8094-ea6b083a942d).

Không tái sử dụng một mã reason cũ cho ý nghĩa mới khi đã có lịch sử dùng. Điều đó làm người đọc lịch sử khó xác định giao dịch trước đây thực sự mang nghĩa gì.

### 4.3. Chọn tay và derivation là hai đường cần kiểm

Nếu bật Event Reason Derivation, một số giao diện self-service không hiện event/reason để người khởi tạo chọn tay; rule suy ra reason theo thay đổi. Giao diện history hoặc import có thể có hành vi khác.

Không suy “đã bật derivation nên không ai có thể nhập reason khác”. Người có quyền quản trị hoặc kênh import có thể đi theo đường khác với self-service. Kiểm cả quyền và context thay vì chỉ kiểm một màn hình.

## 5. Effective dating: giữ đúng thời gian nghiệp vụ

### 5.1. Bốn ngày không được trộn

| Mốc | HR-07 | Ý nghĩa |
|---|---|---|
| Ngày nghiệp vụ hoặc ngày làm việc | OT-07: 14/07 | Quyết định phân công/cost center của phần công việc |
| Ngày duyệt quyết định | DC-07: 13/07 | Phê duyệt một thay đổi sẽ có hiệu lực |
| Ngày hiệu lực thay đổi | DC-07: 16/07 | Từ ngày này phân công B áp dụng |
| Ngày ghi sổ điều chỉnh | JL-RET-07: 06/08 | Chi phí bổ sung được hạch toán kỳ tháng 8 |

Ngoài ra còn created/last-modified timestamp để audit. Timestamp thao tác không thay cho startDate có hiệu lực. EC Job Information có các trường thời gian và sequence; SAP mô tả tại [EmpJob — OData API Reference](https://help.sap.com/docs/successfactors-platform/sap-successfactors-api-reference-guide-odata-v2/empjob).

### 5.2. Điều chuyển được duyệt sớm

DC-07 được duyệt ngày 13/07 nhưng chưa có hiệu lực ngày 15/07:

~~~text
Ngày 15/07: phân công A, CC-A, duyệt công bởi QL-A
Ngày 16/07: phân công B, CC-B, duyệt công bởi QL-B
~~~

Có thể đã lưu một thay đổi future-dated được duyệt để áp dụng 16/07. Khi truy vấn “as of 15/07”, không lấy bản ghi B chỉ vì nó là bản ghi tạo/sửa mới nhất.

Cũng không tự đổi ngày hiệu lực thành 13/07 vì đó là ngày duyệt cuối. Phê duyệt xác nhận nội dung đã đề xuất, bao gồm ngày hiệu lực.

### 5.3. Không hở, không chồng hai khoảng nghiệp vụ

Với khoảng ngày bao gồm cả ngày đầu và cuối:

~~~text
A: 01/07 đến hết 15/07
B: 16/07 đến hết 31/08 trong phạm vi tình huống
~~~

Điều kiện kiểm tại biên:

~~~text
15/07 có đúng một phân công áp dụng: A
16/07 có đúng một phân công áp dụng: B
Không có ngày thuộc phạm vi mà thiếu phân công
Không có ngày thuộc phạm vi mà cùng áp dụng cả A và B
~~~

Trong EC, endDate có thể được hệ thống xác định theo bản ghi kế tiếp, và entity hỗ trợ nhiều thay đổi cùng ngày có sequence. Không tự sửa mọi endDate bằng tay để mô phỏng một bảng khoảng ngày. Cần xác minh biểu diễn kỹ thuật và kết quả đọc theo ngày.

Bảng HR-07 giới hạn phạm vi kiểm đến 31/08. Nếu dữ liệu kỹ thuật dùng high date cho bản ghi cuối, truy vấn trong đúng phạm vi này để đối chiếu; việc chưa có bản ghi sau 31/08 trong bản trích không tự chứng minh nhân viên đã nghỉ việc. Nhánh TV-07 được kiểm riêng theo quy trình termination.

### 5.4. Insert khác correction

| Nhu cầu | Cách xử lý cần xem xét | Câu hỏi kiểm chứng |
|---|---|---|
| Thay đổi nghiệp vụ mới từ 16/07 | Tạo record hiệu lực mới qua luồng được phép | Lịch sử A còn nguyên đến 15/07? |
| Bản ghi đã lưu sai một thuộc tính từ đầu | Correction có kiểm soát trên record sai | Có đúng là sửa lỗi dữ liệu, có audit và quyền? |
| Ghi bổ sung một thay đổi có hiệu lực trong quá khứ | Luồng retro/backdated được phép | Có vượt giới hạn retro và ảnh hưởng payroll không? |
| Thêm giao dịch hợp lệ thứ hai cùng ngày | Sequence đúng theo entity | Không bị coi là retry trùng hoặc ghi đè sai? |

Không dùng correction để thay A thành B trên bản ghi 01/07: điều đó có thể làm mất ý nghĩa điều chuyển giữa tháng. Không tạo thêm record cùng ngày mỗi khi retry: có thể sinh sequence thừa.

SAP mô tả effective dating và các thao tác trên foundation records tại [Creating Foundation Object Records](https://learning.sap.com/courses/sap-successfactors-employee-central-core-academy/creating-foundation-object-records-during-implementation_af193388-9df9-4517-a5ce-09273fa4f21f). Với employee entity, phải kiểm đúng behavior của entity và đường thao tác đang dùng.

### 5.5. “Previous value” phải đúng context

Khi rule so dữ liệu cũ/mới, không mặc định previous value là hồ sơ “hôm nay”. Với effective-dated entity, previous value trong thao tác insert có thể lấy record hiệu lực trước đó theo date + sequence; correction so trên chính record đang sửa có thể có ý nghĩa khác.

SAP nêu sự khác biệt tại [Common Problems for Business Rules in Employee Central](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/b14dd15ca58f43e0856184a740a4b212/0222e43acab040e7bec3bededa62371d.html?locale=en-US&state=PRODUCTION&version=2611).

Với DC-07, kiểm trước/sau phải thấy A/CC-A → B/CC-B cho record hiệu lực 16/07. Với OT-07, việc đọc assignment ngày 14/07 phải trả A; không lấy record hiện tại B làm “previous” cho mọi phép tính lịch sử.

## 6. Thiết kế business rule theo trách nhiệm

### 6.1. Không gộp mọi việc vào một rule

| Nhóm rule/kiểm soát | Mục đích trong HR-07 | Kết quả mong đợi |
|---|---|---|
| Đề xuất dữ liệu | Gợi ý cost center theo đơn vị và ngày hiệu lực | B đề xuất CC-B cho record từ 16/07 |
| Validation dữ liệu | Kiểm đơn vị, cost center, công ty và ngày | Không lưu một thay đổi sai quan hệ đã quy định |
| Event reason derivation | Xác định ý nghĩa thay đổi Job Information | Điều chuyển A → B có reason transfer phù hợp |
| Workflow derivation | Chọn workflow từ thay đổi/reason | Chọn workflow điều chuyển được phê duyệt |
| Integration validation | Kiểm mapping và điều kiện xử lý ở hệ thống đích | MAP-07 nếu CC-B chưa sẵn sàng |
| Payroll readiness | Kiểm nguồn công, assignment và trạng thái ngoại lệ | Chưa chốt lương NV-07 khi MAP-07 chưa được giải quyết |

Bốn nhóm đầu có thể dùng khả năng rule của EC trong context phù hợp. Hai nhóm cuối cần thiết kế tích hợp/vận hành tương ứng; không khẳng định chúng tự có sẵn chỉ vì tạo rule EC.

SAP mô tả các rule scenario chuyên biệt, gồm event reason derivation và Trigger Workflows, tại [Rule Scenarios for Employee Central Core](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/rule-scenarios-for-employee-central-core?locale=en-US).

### 6.2. Hồ sơ cho mỗi rule

Trước khi tạo rule, ghi:

~~~text
Mã và mục đích:
Rule scenario:
Base object/model:
Entity/field được gắn:
Trigger:
Context được áp dụng:
Ngày hiệu lực dùng để lookup:
Dữ liệu trước/sau cần đọc:
Điều kiện:
Hành động:
Điều kiện không được chạy:
Message hoặc kết quả:
Rule liên quan và thứ tự xử lý:
Các test case dương/âm:
~~~

Một rule hiển thị đúng trong Configure Business Rules nhưng chưa gắn ở entity/trigger phù hợp sẽ không đáp ứng yêu cầu.

### 6.3. Chọn trigger theo đường thực thi

| Trigger/đường xử lý | Công dụng cần xem xét | Giới hạn cần kiểm |
|---|---|---|
| onInit | Đề xuất trong các luồng khởi tạo được hỗ trợ | Không mặc định chạy cho mọi job change |
| onChange | Phản ứng khi trường thay đổi trong context hỗ trợ | Không dùng riêng nó để bảo đảm mọi kênh đều bị kiểm |
| onSave | Kiểm/derive khi lưu theo scenario hỗ trợ | Cần đúng entity, context và quyền của kênh |
| Workflow derivation | Chọn cấu hình workflow | Không tự tạo workflow configuration |
| Integration processing | Map, validate, retry và theo dõi đích | Có vòng đời khác với save/workflow EC |

Các hành vi chi tiết phải được xác nhận theo entity, release và channel. Không giả định một onChange gắn field trong UI sẽ bảo vệ cả file import hoặc mọi API.

### 6.4. Thứ tự event reason và workflow

Với Job Information, SAP mô tả thứ tự xử lý gồm Job Information rules, Event Reason Derivation, HRIS element validation rồi Workflow Derivation; dùng scenario chuyên biệt giúp đúng thứ tự. Xem [Event Reason Derivation Business Rules](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/event-reason-derivation-business-rules?q=Event+reason+derivation).

~~~text
Dữ liệu thay đổi trong Job Information
       ↓
Các rule Job Information tương ứng
       ↓
Event reason được derive
       ↓
HRIS element validation
       ↓
Workflow được derive từ dữ liệu/reason phù hợp
~~~

Không viết một custom validation chạy sớm rồi mặc định reason do rule chạy sau đã có. Với validation cần biết ý nghĩa thay đổi, có thể kiểm trực tiếp tổ hợp dữ liệu trước/sau hoặc dùng scenario/điểm thực thi được hỗ trợ; phải chứng minh bằng trace.

Không giải quyết mọi xung đột chỉ bằng kéo một rule lên/xuống trong danh sách. Thứ tự theo scenario và context cũng quan trọng.

## 7. Rule minh họa cho điều chuyển DC-07

Các đoạn sau là **pseudocode nghiệp vụ**, không phải cú pháp có thể dán nguyên vào EC. Người cấu hình chọn field/operator tương ứng trong model của tenant.

### 7.1. Bảng quyết định lý do thay đổi

| Tổ hợp thay đổi | Kỳ vọng reason/đường xử lý trong mô hình bài |
|---|---|
| Đơn vị A → B, CC-A → CC-B, cùng NS01 | Z_TRF_UNIT_CC |
| Đơn vị không đổi, chỉ thay thuộc tính công việc được phép | Reason Data Change phù hợp |
| Đổi đơn vị nhưng cost center không hợp lệ theo thiết kế | Validation lỗi, không che bằng fallback |
| Đổi legal entity | Ngoài nhánh điều chuyển cùng công ty; dùng thiết kế riêng |
| Hire/Rehire/Termination | Luồng chuyên biệt, không dùng rule job-change chung để thay thế |
| Chỉ bổ sung OT lịch sử ngày 14/07 | Luồng time/payroll retro, không tạo transfer ngược |

Nếu doanh nghiệp cho phép một đơn vị dùng nhiều cost center, validation phải theo quan hệ được phê duyệt, không ép một-một. Trong HR-07, quan hệ A–CC-A và B–CC-B là dữ kiện của tình huống.

### 7.2. Rule đề xuất cost center

~~~text
Khi đơn vị được chọn hoặc ngày hiệu lực thay đổi:
    đọc mapping tổ chức theo ngày hiệu lực của đề xuất
    nếu đơn vị B trong NS01 và mapping hợp lệ:
        đề xuất CC-B

Không dùng ngày chạy rule thay cho ngày hiệu lực
Không tự gán CC-A khi lookup CC-B lỗi
~~~

Một default giúp giảm nhập tay; nó chưa chứng minh association đúng tại lúc save. Validation vẫn cần kiểm lựa chọn cuối cùng, bao gồm trường hợp user/import đã cung cấp cost center.

Foundation objects có hiệu lực theo thời gian. Một CC-B tồn tại từ ngày sau 16/07 không đủ cho assignment bắt đầu 16/07. Cần kiểm validity và trạng thái theo đúng ngày dùng.

### 7.3. Rule validation dữ liệu EC

~~~text
Trước khi chấp nhận đề xuất DC-07:
    nhân viên/employment được xác định đúng
    effective start date = 16/07/2026 theo quyết định
    company không đổi: NS01
    proposed unit = B
    proposed cost center = CC-B
    dữ liệu tổ chức được tham chiếu hợp lệ tại ngày hiệu lực
    không thay record A bắt đầu 01/07 thành B bằng correction
    không tạo bản ghi nghiệp vụ trùng khi xử lý lại cùng quyết định
~~~

Một số điều kiện là validation standard/association, một số cần rule hoặc kiểm soát tích hợp bổ sung. Hồ sơ thiết kế phải ghi ai thực hiện từng điều kiện; không gọi tất cả là “mặc định SAP tự kiểm”.

Thông báo validation nên chỉ rõ lỗi và trường cần xử lý. Ví dụ “Cost center được chọn không phù hợp với đơn vị/ngày hiệu lực của đề xuất” có giá trị hơn một thông báo “Dữ liệu không hợp lệ”.

MAP-07 là lỗi hệ thống đích của tình huống, được tách khỏi validation EC này.

### 7.4. Rule event reason derivation

~~~text
Nếu event reason chưa được cung cấp trong context được phép derive:
    nếu company trước/sau đều là NS01
       và thay đổi đơn vị thuộc trường hợp điều chuyển đã định nghĩa:
           đặt event reason = Z_TRF_UNIT_CC
    ngược lại nếu chỉ có thay đổi thông thường đã cho phép:
           đặt reason Data Change phù hợp
    ngược lại:
           đưa vào nhánh xử lý/validation được quy định
~~~

Các điều kiện cụ thể hơn cần được ưu tiên trước nhánh chung. Không để một nhánh “mọi thay đổi đều Data Change” che việc điều chuyển.

Nếu reason đã được cung cấp bởi user/import, không giả định derivation chắc chắn ghi đè nó. SAP nêu quy tắc ưu tiên của reason được cung cấp trong template; vì vậy consistency validation cần được thiết kế riêng cho các đường đó.

Fallback Data Change chỉ nên dùng cho tập thay đổi thông thường đã định nghĩa. Nó không giải quyết thiếu mapping CC-B, sai company hoặc một sự kiện chưa có quy trình.

### 7.5. Rule workflow derivation

~~~text
Sau khi dữ liệu và reason phù hợp:
    nếu event reason = Z_TRF_UNIT_CC:
        chọn workflow configuration Z_WF_TRANSFER
    nếu thuộc nhóm thay đổi khác:
        chọn workflow tương ứng đã phê duyệt
~~~

Rule chọn workflow không tạo các bước duyệt, không tự bảo đảm mọi approver đã resolve đúng và không tự đồng bộ dữ liệu sang kế toán.

Với hire và termination, dùng scenario/luồng chuyên biệt được hỗ trợ. Không dùng ERD job-change chung để tạo các thay đổi employee status thay cho action tương ứng. SAP khuyến nghị reason derivation cho Job/Compensation Information không đặt reason làm đổi employee status; xem [Event Reason Derivation Business Rules](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/event-reason-derivation-business-rules?q=Event+reason+derivation).

### 7.6. Rule trace phải giải thích được một kết quả

Với DC-07, trace kiểm thử cần trả lời:

| Câu hỏi | Kết quả kỳ vọng |
|---|---|
| Kênh khởi tạo nào? | Kênh được cấu hình cho bài kiểm |
| Effective date rule đang dùng? | 16/07, không phải 13/07 hoặc ngày chạy |
| Previous/proposed values? | A/CC-A → B/CC-B |
| Nhánh condition nào đúng? | Điều chuyển cùng NS01 |
| Reason cuối? | Z_TRF_UNIT_CC trong mô hình minh họa |
| Workflow được chọn? | Z_WF_TRANSFER |
| Có rule khác ghi đè giá trị không? | Phải xác minh không có tác động ngoài thiết kế |
| Có message validation? | Không có ở nhánh dữ liệu EC hợp lệ |

Có thể dùng công cụ rule diagnostic/log phù hợp của tenant và quyền được cấp. Không ghi “rule đã chạy” chỉ vì đã thấy tên rule trong cấu hình.

## 8. Cấu hình workflow để duyệt đúng nội dung và đúng người

### 8.1. Workflow configuration và workflow derivation

Workflow configuration định nghĩa các bước/participants/hành vi. Workflow derivation rule quyết định chọn cấu hình nào khi giao dịch xảy ra.

SAP trình bày approver types, Source/Target context và các thuộc tính workflow tại [Configuring Workflows in SAP SuccessFactors Employee Central](https://learning.sap.com/courses/sap-successfactors-employee-central-core-academy/configuring-workflows-during-implementation_a0840dea-10fb-4626-bd53-7c3795cbf3b8).

Một thiết kế minh họa cho DC-07 có thể gồm:

| Bước | Trách nhiệm cần phê duyệt | Cách gán cần thiết kế |
|---|---|---|
| 1 | Thông tin điều chuyển và ngày hiệu lực | Vai trò/nhóm HR phù hợp phạm vi NS01 |
| 2 | Đơn vị và trung tâm chi phí nhận | Cost owner/kế toán được chỉ định theo tổ chức đích |
| Hoàn tất | Ghi nhận kết quả và chuyển sang theo dõi tích hợp | Log workflow và thông điệp đích |

Đây là **phương án cấu hình minh họa**, không bổ sung một danh sách người duyệt DC-07 chưa có trong đề. Dữ kiện đã xác nhận DC-07 được duyệt ngày 13/07; approver cụ thể phải được map theo tenant và quy trình được phê duyệt.

QL-A và QL-B trong HR-07 là người duyệt công theo khoảng ngày. Không tự coi họ là hai approver của quyết định điều chuyển nếu thiết kế workflow chưa quy định.

### 8.2. Source và Target context

Với loại approver hỗ trợ context:

| Nhu cầu | Context cần xem xét | Kết quả phải kiểm |
|---|---|---|
| Người có trách nhiệm trước thay đổi xác nhận bàn giao | Source | Resolve từ quan hệ trước thay đổi |
| Người có trách nhiệm sau thay đổi xác nhận tiếp nhận | Target | Resolve từ dữ liệu đề xuất sau thay đổi |
| HR/cost owner theo tổ chức | Dynamic role/group hoặc cách gán phù hợp | Phạm vi tổ chức và người resolve thực tế |

Không phải mọi approver type có cùng thuộc tính context. Đọc cấu hình loại đang dùng.

Một workflow ngày 13/07 cho thay đổi có hiệu lực 16/07 cần kiểm danh sách participants từ dữ liệu cũ/mới, không chỉ xem manager hiện tại trong profile. Nếu toàn bộ bước đều resolve theo source, có thể thiếu xác nhận của bên nhận; nếu toàn bộ theo target, có thể thiếu bên bàn giao. Thiết kế phải quyết định nhu cầu trước khi chọn context.

### 8.3. Không có approver không được bị hiểu nhầm là đã duyệt

Kiểm điều kiện resolve từng bước:

- Có người hợp lệ tại vai trò/nhóm không?
- Người đó có thể nhận và xem đúng request không?
- Nếu nhiều người trong dynamic group, ai được hành động và một hay nhiều người phải duyệt?
- Nếu người khởi tạo cũng thuộc nhóm, cơ chế tự duyệt được xử lý thế nào?
- Nếu không resolve được người, hệ thống bỏ bước hay dừng theo cấu hình và loại approver?

Không mặc định No Approver Behavior “Stop” sẽ có tác dụng giống nhau với mọi approver type. SAP nêu những khác biệt, gồm trường hợp dynamic role không resolve có thể khiến bước bị loại theo behavior được mô tả. Vì vậy test thiếu approver là bắt buộc để chứng minh bước duyệt quan trọng không bị bỏ qua.

Nếu thiết kế yêu cầu một bước bắt buộc, phải có cấu hình/kiểm soát bảo đảm resolve được và xử lý ngoại lệ phù hợp. Không chấp nhận request “completed” với danh sách participants thiếu bước bắt buộc.

### 8.4. Quyền xem và phân tách nhiệm vụ

Workflow participant cần thấy đủ trường để quyết định, trong phạm vi được phép. Thuộc tính Respect Permission và quyền liên quan cần được cấu hình theo nhu cầu; không mở mọi trường lương chỉ để approver xem được cost center.

HR-07 quy định PAY-LAP không được duyệt bảng lương hoặc phát hành lệnh chi. Đây là yêu cầu của quy trình payroll/payment bên cạnh workflow thay đổi nhân sự. Bật một cơ chế bốn mắt trong EC không tự chứng minh phân tách nhiệm vụ đã đúng ở hệ thống lương, kế toán và ngân hàng.

Kiểm thử cần dùng đúng tài khoản vai trò. Một lần thành công bằng admin không chứng minh manager hoặc nhóm lương thực hiện được đúng phạm vi.

### 8.5. Pending, approved và effective là các trạng thái khác nhau

Một thay đổi có thể:

1. Đã gửi nhưng đang chờ duyệt.
2. Đã duyệt ngày 13/07, có hiệu lực tương lai 16/07.
3. Đã đến ngày hiệu lực và được đọc như phân công hiện hành.
4. Đã ghi đúng ở EC nhưng đích tích hợp còn lỗi MAP-07.
5. Đã được đối chiếu đích và đủ điều kiện xử lý lương theo quy trình.

Danh sách trên là trạng thái hồ sơ kiểm thử, không phải danh sách status chuẩn dùng chung cho mọi màn hình EC.

Không dùng đề xuất pending như dữ liệu master đã có hiệu lực. Cũng không giả định “approved” đồng nghĩa “đã hạch toán” hoặc “đã thu hồi quyền A trên mọi ứng dụng”.

## 9. Kiểm cùng một yêu cầu trên các kênh cập nhật

### 9.1. Ma trận kênh

| Kênh | Điều cần kiểm |
|---|---|
| Self-service/Take Action theo thiết kế | Defaults, validation, ERD, workflow participants và kết quả sau duyệt |
| Edit của People Profile | Context, quyền và workflow thực tế của release |
| History/Insert hoặc Make Correction | Quyền quản trị, chọn reason và khả năng bypass luồng thông thường |
| Import | Quyền chạy business rules/workflows, reason được cung cấp và log lỗi |
| API/tích hợp | Entity/key, behavior của endpoint, rule context, workflow và quyền riêng |
| Time/payroll retro | Workflow/khóa kỳ và assignment theo ngày gốc, không suy từ Job Information UI |

SAP mô tả việc HR Edit qua History có thể đi khác self-service trong [Managing Events and Event Reasons](https://learning.sap.com/courses/sap-successfactors-employee-central-core-administration/managing-events-and-event-reasons). Vì vậy người dùng thông thường không được nhận quyền correction/history rộng chỉ để tránh một workflow đang lỗi.

### 9.2. Import reason có giá trị không rỗng

Nếu template có event reason cụ thể, giá trị đó có thể được ưu tiên thay vì bị derivation ghi đè. Một import ghi Data Change cho điều chuyển vẫn cần được kiểm consistency, không trông chờ rule transfer tự sửa mọi trường hợp.

Nếu muốn import chạy rules/workflows, phải kiểm các permission và tùy chọn của entity/kênh. SAP liệt kê các quyền Employee Central Import Entities tại [List of Role-Based Permissions](https://help.sap.com/docs/SAP_SUCCESSFACTORS_PLATFORM/dad69084edb947e98ebede671ecd26f0/d77b76e71cf54201a4049906b9d8145a.html?locale=en-US&state=PRODUCTION&version=2611).

Đừng suy behavior của ô rỗng, cột bị bỏ hoặc giá trị NO_OVERWRITE từ một phiên bản tài liệu khác. Với template/release đang dùng, lập test riêng cho từng trường hợp; không sử dụng chúng như cùng một thao tác.

### 9.3. API và chống trùng

Job Information có khóa theo employment/user, effective start date và sequence phù hợp mô hình entity. API có các trường sequence và effective-latest-change được SAP mô tả trong [EmpJob](https://help.sap.com/docs/successfactors-platform/sap-successfactors-api-reference-guide-odata-v2/empjob).

Thiết kế chống trùng cần map:

~~~text
Mã quyết định DC-07
  → đúng NV-07/employment
  → ngày hiệu lực 16/07
  → record/sequence được xác định
  → nội dung thay đổi đã xử lý
  → workflow/message/result tương ứng
~~~

Không tăng sequence mỗi lần nhận lại cùng DC-07. Không tạo user mới vì một bản ghi ngày 16/07 có cost center khác.

Nếu cùng mã DC-07 nhưng nội dung khác, đó không còn là retry giống hệt. Cần phát hiện xung đột và đi theo quy trình sửa/phiên bản được kiểm soát, không âm thầm ghi đè một quyết định đã duyệt.

## 10. MAP-07: tách kiểm tra dữ liệu EC khỏi trạng thái hệ thống đích

### 10.1. Ba câu hỏi khác nhau về cost center

| Câu hỏi | Nơi phải có bằng chứng |
|---|---|
| CC-B có thể được dùng trong Job Information tại 16/07 không? | Master/association/validity ở EC |
| CC-B map sang đúng khóa tổ chức/kế toán đích không? | Value mapping và cấu hình tích hợp |
| Hệ thống đích đã có CC-B hợp lệ và nhận DC-07 chưa? | Master và message/result ở hệ thống đích |

Một lookup thành công ở EC mới trả lời câu hỏi đầu. Nó không tự chứng minh hai câu còn lại.

Trong các mô hình tích hợp SAP, cost center có thể do hệ thống kế toán làm master rồi replicate sang EC. Không mặc định EC là nguồn tạo cost center. Tài liệu [Configuration of the Cost Center Replication Program for Initial Replication](https://help.sap.com/docs/successfactors-employee-central-integration-to-business-suite/replicating-cost-centers-from-sap-s-4hana-on-premise-to-employee-central/configuration-of-cost-center-replication-program-for-initial-replication) nhấn mạnh quan hệ validity của cost center và employee record.

### 10.2. Trình tự xử lý đúng dữ kiện HR-07

~~~text
DC-07 đã có nội dung và phê duyệt
       ↓
Đích chưa có CC-B
       ↓
Ghi MAP-07, giữ dấu vết message và nhân viên bị ảnh hưởng
       ↓
Chặn chốt lương NV-07 trong quy trình kiểm soát đã thiết kế
       ↓
Đồng bộ CC-B từ nguồn master có thẩm quyền
       ↓
Gửi bù DC-07 và xử lý lại
       ↓
Đối chiếu A: 01–15/07, B: 16/07–31/08 trong phạm vi bài
       ↓
HR và kế toán ký xác nhận
       ↓
Bỏ chặn theo quy trình
~~~

Không thay CC-B bằng CC-A để thông điệp “chạy được”. Không sửa effective date thành ngày đồng bộ thành công. Nội dung nghiệp vụ đã duyệt vẫn là B/CC-B từ 16/07.

Cơ chế chặn lương và ngoại lệ MAP-07 là yêu cầu thiết kế của tình huống. Nó cần được triển khai ở integration/payroll control phù hợp; bài không khẳng định một checkbox chuẩn trong event reason tự tạo cơ chế đó.

### 10.3. Bằng chứng sau retry

| Bằng chứng | Kết quả kỳ vọng |
|---|---|
| Master CC-B ở đích | Có đúng khóa và hiệu lực cần dùng |
| Log xử lý DC-07 | Có lần lỗi và lần gửi bù thành công, không mất liên kết |
| Số nhân viên | Vẫn một NV-07 |
| Phân công trước/sau | Hai khoảng đúng, không hở/chồng |
| Cost center | A/CC-A đến 15/07; B/CC-B từ 16/07 |
| Ngoại lệ | MAP-07 có kết quả xử lý và người xác nhận |
| Bỏ chặn | Chỉ sau HR và kế toán ký, có thời điểm/người thực hiện |
| Chống trùng | Phát lại cùng DC-07 không sinh record/quy trình nghiệp vụ thứ hai |

Mã externalCode của cost center ở EC có thể khác khóa kế toán đích. SAP mô tả các lựa chọn key/mapping trong [Configuring the Integration Flow for Cost Center Replication](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL_INTEGRATION_TO_SAP_BUSINESS_SUITE/225ab53c0b2c4cb69345d34c2d96a18a/configuring-integration-flow-for-cost-center-replication). Không dùng tên hiển thị giống nhau làm bằng chứng đủ cho mapping đúng.

## 11. Nối effective dating đến công, lương và chứng từ chi phí HR-07

### 11.1. Tách phân công theo ngày, không chia đều tháng theo cảm tính

Lịch giả lập từ thứ Hai đến thứ Sáu, 8 giờ/ngày. Giờ thường và phép có lương đều 50.000 đồng/giờ; làm thêm đã duyệt trả trọn 75.000 đồng/giờ và nằm ngoài giờ thường.

Đầu vào đã duyệt lúc 18:00 ngày 31/07:

| Bảng công | Phân công áp dụng | Giờ thường | Phép có lương | Làm thêm | Phụ cấp một lần |
|---|---|---:|---:|---:|---:|
| TS-A | A/CC-A, phần ngày 01–15/07 | 80 | 8 | 0 | 0 |
| TS-B | B/CC-B, phần ngày 16–31/07 | 96 | 0 | 4 | 200.000 |

Ngày 09/07 có 8 giờ phép có lương thuộc A; số dư phép từ 16 còn 8 giờ. Bốn giờ thêm của B diễn ra ngày 21/07.

~~~text
Giờ trong lịch = 80 + 8 + 96 = 184
Giờ thực làm trong ca = 80 + 96 = 176
Phép có lương = 8
Làm thêm đã có ở bảng đầu = 4, nằm ngoài 184 giờ lịch
~~~

Không cộng phép thành một ngày làm việc mới. Không lấy 4 giờ OT vào 184 rồi giảm giờ thường của B. Cũng không chia lương theo tỷ lệ ngày lịch 15/31 và 16/31 khi đề đã cho giờ được duyệt.

### 11.2. Tính chi phí bảng đầu

~~~text
CC-A:
  (80 giờ thường + 8 giờ phép) × 50.000
  = 4.400.000

CC-B:
  96 × 50.000 + 4 × 75.000 + 200.000
  = 4.800.000 + 300.000 + 200.000
  = 5.300.000

Tổng L-07 = 9.700.000
~~~

Hai khoản chi phí được nối đến:

| Chứng từ | Ngày ghi sổ | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| JL-07-A | 31/07 | Chi phí CC-A | Lương phải trả | 4.400.000 |
| JL-07-B | 31/07 | Chi phí CC-B | Lương phải trả | 5.300.000 |

Đây là kết quả kiểm thử được HR-07 quy định, không phải một quy tắc lương mặc định của EC.

Nếu hệ thống dùng payroll engine riêng, phải chứng minh assignment theo ngày và account assignment được truyền/đọc đúng. Việc EC hiện CC-B ngày 31/07 không đủ để gán cả 9.700.000 cho CC-B; assignment lịch sử A vẫn phải được dùng cho phần 01–15/07.

### 11.3. Nhánh MAP-07 phải chặn trước kết quả sai

Nếu CC-B chưa sẵn sàng ở đích, không chấp nhận một bảng lương tạm phân hết 9.700.000 cho CC-A rồi coi là kết quả đạt.

Hồ sơ chỉ được thông qua sau khi:

1. CC-B và mapping hợp lệ đã sẵn sàng.
2. DC-07 đã được xử lý bù, không tạo người/bản ghi nghiệp vụ trùng.
3. Hai khoảng ngày đã được đối chiếu.
4. TS-A và TS-B được xử lý đúng phạm vi.
5. HR và kế toán ký xác nhận bỏ chặn.
6. Chi phí được kiểm lại thành 4.400.000 tại A và 5.300.000 tại B.

Không che lỗi đích bằng cách thay đổi reason, sửa ngày hiệu lực hoặc chọn một cost center dự phòng không được phê duyệt.

### 11.4. Hồi tố OT-07 đọc ngày làm việc gốc

OT-07 gồm 2 giờ làm thêm **ngày 14/07**. Ngày đó NV-07 thuộc A/CC-A. QL-A xác nhận ngày 05/08, HR duyệt bổ sung ngày 06/08.

~~~text
Ngày làm việc gốc = 14/07
Phân công theo ngày gốc = A / CC-A
Chi phí bổ sung = 2 × 75.000 = 150.000
Kỳ ghi sổ bổ sung theo HR-07 = tháng 8
~~~

| Chứng từ | Ngày ghi sổ | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| JL-RET-07 | 06/08 | Chi phí CC-A | Lương phải trả | 150.000 |

Không đổi cost center sang CC-B chỉ vì hồ sơ hiện tại tháng 8 là B. Người duyệt phải bác phương án đó theo dữ kiện bài.

Không tạo một record Job Information “về A ngày 14/07” chỉ để tính OT nếu lịch sử phân công A ngày đó đã đúng. Bổ sung là dữ liệu công/lương bị thiếu, không phải phát sinh một quyết định điều chuyển mới.

### 11.5. Giữ L-07 đã khóa và chỉ ghi delta

HR-07 yêu cầu giữ L-07 đã khóa; RET-07 chỉ ghi 150.000 chênh trong tháng 8. Không sửa trực tiếp L-07 thành 9.850.000 rồi đồng thời tạo RET-07 150.000: làm vậy sẽ ghi nhận phần bổ sung hai lần.

Một payroll engine có thể có cơ chế tính lại kỳ trước để xác định chênh; điều đó khác với sửa trực tiếp bảng/chứng từ đã khóa. Thiết kế phải bảo đảm kết quả đầu ra của tình huống:

~~~text
L-07 giữ nguyên         9.700.000
RET-07 bổ sung            150.000
Tổng chi phí cùng phạm vi 9.850.000
~~~

Quyền và giới hạn thay đổi retro trong EC/pay group cần được xét theo cấu hình. Quyền cho phép thay đổi employee data hồi tố không tự là quyền duyệt công lịch sử, mở payroll đã khóa hoặc phát hành lệnh chi. SAP liệt kê các quyền và kiểm tra retro tại [List of Role-Based Permissions](https://help.sap.com/docs/SAP_SUCCESSFACTORS_PLATFORM/dad69084edb947e98ebede671ecd26f0/d77b76e71cf54201a4049906b9d8145a.html?locale=en-US&state=PRODUCTION&version=2611).

### 11.6. Hai góc nhìn báo cáo sau hồi tố

| Góc nhìn | Tháng 7 | Tháng 8 trong phạm vi đề | Tổng |
|---|---:|---:|---:|
| Theo kỳ ghi sổ | 9.700.000 | 150.000 | 9.850.000 |

Theo tháng làm việc gốc sau hồi tố:

| Cost center | Chi phí tháng làm việc 7/2026 |
|---|---:|
| CC-A | 4.400.000 + 150.000 = 4.550.000 |
| CC-B | 5.300.000 |
| **Tổng** | **9.850.000** |

Không cộng hai báo cáo thành 19.700.000: chúng là hai cách nhìn cùng chi phí. Không tính bảng lương thường kỳ tháng 8, vì đề chỉ xét các chứng từ đã nêu.

### 11.7. Một kiểm tra cuối về nghĩa vụ và chống trùng

HR-07 có tạm ứng 1.000.000 ngày 10/07. Sau cấn trừ bảng đầu, khoản trả theo CHI-07 là 8.700.000 và được đối chiếu với BK-07 ngày 03/08. Bổ sung CHI-RET-07 là 150.000, đối chiếu BK-RET-07 ngày 07/08.

~~~text
Tổng hai tệp lương = 8.700.000 + 150.000 = 8.850.000
Cộng tạm ứng đã chi = 1.000.000
Tiền ra trong phạm vi = 9.850.000
~~~

Biên nhận tệp không thay cho bằng chứng ngân hàng. Phát lại OT-07 hoặc thông báo BK-RET-07 không được tạo bảng, chi phí hay khoản chi thứ hai.

Phần này là kiểm tra kết quả tích hợp của cấu hình, không phải chức năng được tạo chỉ bằng event reason/workflow EC.

## 12. Trình tự cấu hình trong môi trường đào tạo

### 12.1. Chuẩn bị và chốt các quyết định thiết kế

Trước khi chỉnh tenant, xác định:

| Nội dung | Quyết định phải có |
|---|---|
| Product/release | EC và các thành phần tích hợp đang dùng |
| Source of truth | Ai quản trị employee, cost center, lương và chứng từ |
| Object mapping | Trường EC nào biểu diễn đơn vị A/B, cost center và người quản lý |
| Key mapping | NV-07, user U-07, employment và mã ở hệ thống đích |
| Event reason | Mã minh họa được thay bằng mã tenant phù hợp |
| Rule scope | Entity, scenario, trigger, context và thứ tự |
| Workflow | Người/nhóm resolve, Source/Target nếu phù hợp, xử lý thiếu approver |
| Kênh cập nhật | Self-service, quản trị, import/API được cho phép |
| Retro | Ngưỡng, phê duyệt và cách giữ kết quả đã khóa |
| Ngoại lệ tích hợp | MAP-07, cơ chế hold và bằng chứng bỏ hold |

Đơn vị A/B là khái niệm nghiệp vụ trong đề; tùy tổ chức, có thể map vào department, business unit hoặc trường phù hợp. Không tự tạo đồng thời một department A, business unit A và position A rồi coi chúng là cùng một đối tượng.

### 12.2. Cấu hình theo phụ thuộc

1. Kiểm dữ liệu tổ chức và hiệu lực CC-A/CC-B, quan hệ với NS01.
2. Tạo/kiểm event reasons và quyền sử dụng phù hợp.
3. Tạo workflow configuration và các vai trò/nhóm cần resolve.
4. Tạo rules theo scenario, dùng base object/model phù hợp.
5. Gắn rules vào entity/trigger/context trong Manage Business Configuration theo khả năng tenant.
6. Kiểm quyền của người khởi tạo, approver và admin; giới hạn đường bypass.
7. Chuẩn bị mapping, log và cơ chế ngoại lệ phía tích hợp.
8. Chạy kiểm thử từ nguồn đến chứng từ, sau đó kiểm phát lại.

Các bước tạo rule/workflow phải giữ version, người sửa, ngày sửa và phạm vi tác động. Nếu tenant dùng Position Management hoặc propagation từ position, cần kiểm nguồn đang đặt department/cost center/manager để rule mới không bị một cơ chế khác ghi đè.

### 12.3. Khi dữ liệu kiểm thử có ngày quá khứ

HR-07 cố định các ngày tháng 7–9/2026. Không đổi ngày hiệu lực DC-07 thành Today chỉ để thao tác thuận tiện.

Khi chạy mô phỏng ở thời điểm sau các mốc đó, dùng môi trường đào tạo và quyền/quy trình backdated được cấp. Đọc dữ liệu theo as-of dates đã cho; không nhầm trạng thái “hôm nay” với trạng thái ngày 15/07 hoặc 16/07.

Nếu hệ thống chặn vì retro limit, ghi rõ điều kiện chặn và cấu hình cần dùng cho bài kiểm. Không cấp quyền retro rộng cho người dùng vận hành chỉ để vượt một test case.

### 12.4. Kiểm deployment không dừng ở “đã import cấu hình”

Sau khi đưa cấu hình vào môi trường đích:

- Reason có đúng code/event và hiệu lực không?
- Rule có đúng scenario và được gắn vào entity chưa?
- Workflow code được rule tham chiếu có tồn tại không?
- Dynamic roles/groups resolve được người ở môi trường đó không?
- Mapping CC-A/CC-B và source keys có đúng không?
- Context/import permissions có giống thiết kế đã kiểm không?
- Một giao dịch mới có thật sự đi qua chuỗi dự kiến không?

Không dùng trạng thái thành công của gói cấu hình để thay kết quả kiểm nghiệp vụ.

## 13. Ma trận kiểm thử trọng tâm

Các mục dưới đây là ca kiểm cần thực hiện; bài không khẳng định đã chạy trên một tenant thật.

| Mã thử | Đầu vào/đường xử lý | Kết quả phải kiểm | Bằng chứng cần giữ |
|---|---|---|---|
| E01 | TD-07 đúng dữ liệu | Một NV-07, đúng ngày bắt đầu 01/07 | Employee/employment keys và log |
| E02 | DC-07, A/CC-A → B/CC-B, hiệu lực 16/07 | Reason transfer phù hợp, không đổi employee status | Rule trace và dữ liệu đề xuất |
| E03 | DC-07 được duyệt 13/07 | Chưa đổi phân công as of 15/07 | Workflow log và truy vấn 15/07 |
| E04 | Truy vấn as of 16/07 | B/CC-B áp dụng | Hai record/interval và dữ liệu đích |
| E05 | Đơn vị B nhưng CC-A | Bị xử lý theo validation thiết kế; không lọt như nhánh hợp lệ | Message và không có kết quả sai |
| E06 | CC-B không hợp lệ tại ngày hiệu lực trong EC | Không chấp nhận dữ liệu sai theo kiểm soát đã cấu hình | Master validity và trace |
| E07 | CC-B đúng ở EC nhưng thiếu ở đích | MAP-07, hold lương NV-07; không fallback CC-A | Log nguồn/đích và trạng thái hold |
| E08 | Đồng bộ CC-B, gửi bù DC-07 | Đích khớp hai khoảng; HR và kế toán ký trước bỏ hold | Retry log, đối chiếu và ký xác nhận |
| E09 | Phát lại cùng TD-07/DC-07 | Không thêm người hoặc thay đổi nghiệp vụ trùng | Khóa chống trùng và so trước/sau |
| E10 | Import có reason không phù hợp | Kiểm consistency; không giả định ERD ghi đè | Template, permission, log và dữ liệu cuối |
| E11 | Thiếu approver bắt buộc | Không kết luận duyệt đủ nếu bước bị bỏ/không resolve | Participant list và trạng thái từng bước |
| E12 | Người thường dùng History/correction trái phạm vi | Bị từ chối theo quyền thiết kế | Tài khoản vai trò và kết quả thử |
| E13 | Lương đầu theo TS-A/TS-B đã duyệt | CC-A 4.400.000; CC-B 5.300.000 | Time input, assignment và JL-07-A/B |
| E14 | OT-07 ngày 14/07 được duyệt bổ sung 06/08 | Delta 150.000 về CC-A, L-07 không sửa trực tiếp | Phiếu gốc, approval, RET-07/JL-RET-07 |
| E15 | Đề xuất đưa OT-07 sang CC-B | Bị bác theo ngày làm việc gốc | Quyết định xử lý và dữ liệu không sai |
| E16 | Phát lại OT-07 và BK-RET-07 | Không sinh bảng/chi phí/khoản chi thứ hai | ID message và số dòng trước/sau |
| E17 | TV-07 trên bản sao | Từ 01/09 dừng quyền/giao dịch theo yêu cầu; không cộng thêm lương | Action/status và thử bằng phiên mới |

Với E17, ngày TV-07 có ý nghĩa “bắt đầu không còn làm việc từ 00:00 ngày 01/09”. Khi map vào màn hình termination, kiểm ngữ nghĩa các trường last working day/termination/effective date của sản phẩm; không điền 01/09 vào mọi trường ngày. Kết quả nghiệp vụ cần bảo đảm phần đến hết 31/08 được giữ đúng và mốc 01/09 phản ánh trạng thái mới theo nhánh thử.

Các thử quyền ứng dụng khác phải theo cấu hình thực tế. Quyền xem HR không tự chứng minh U-07 có quyền tạo giao dịch ở Fiori, hay quyền A đã bị thu hồi trên mọi hệ thống.

## 14. Chẩn đoán lỗi theo lớp cấu hình

| Dấu hiệu | Cần kiểm trước | Kết luận/hướng xử lý có căn cứ |
|---|---|---|
| Không thấy reason điều chuyển | Event, employee status của reason, hiệu lực, quyền và UI | Không đổi employee-status picklist để “làm hiện” |
| Reason luôn là Data Change | Nhánh fallback hoặc thứ tự rule quá rộng | Sửa điều kiện/ưu tiên sau khi trace |
| Workflow chọn sai | Reason cuối và thời điểm workflow derivation | Kiểm scenario, trigger và dữ liệu trước/sau |
| Rule có trong danh sách nhưng không chạy | Entity, trigger, context và channel | Xác nhận assignment chứ không chỉ rule definition |
| Rule suy khác khi correction | Previous value có ý nghĩa khác | Đọc đúng record date + sequence của thao tác |
| B áp dụng từ 13/07 | Approval date bị dùng làm effective date | Giữ hiệu lực 16/07 và sửa theo quy trình |
| Mất phân công A đầu tháng | Dùng correction ghi đè record 01/07 | Khôi phục lịch sử bằng cách được hỗ trợ, giữ audit |
| Hai phân công bị hiểu thành hai người | Nhầm assignment key với person/employment | Map đúng khóa, kiểm số người khác nhau |
| CC-B hợp lệ nhưng đích vẫn lỗi | Master/mapping/validity ở đích chưa đủ | MAP-07, không đổi dữ liệu nghiệp vụ để lách |
| Workflow completed nhưng thiếu bước | Approver không resolve hoặc behavior bỏ bước | Kiểm participant list, không chỉ nhãn completed |
| Import không giống self-service | Permission, reason được cung cấp và rule context khác | Kiểm matrix kênh và dữ liệu cuối |
| OT-07 về CC-B | Dùng current assignment thay ngày 14/07 | Đọc lịch sử A/CC-A cho phần OT |
| Phải cấp lại quyền A để xử lý OT | Nhầm xác nhận lịch sử với quản lý hiện tại | Dùng luồng retro được ủy quyền, giữ quyền hiện tại đúng |
| Phát lại sinh thêm record/chi phí | Khóa chống trùng hoặc sequence sai | Xác định request/version và trạng thái đã xử lý |
| Sau đổi đơn vị vẫn có quyền cũ | Nguồn cấp quyền/kế thừa hoặc đồng bộ ứng dụng khác | Thu hồi đúng nguồn và thử phiên mới |
| Báo cáo tháng 7 bị sửa thành 9.850.000 ở góc kỳ ghi sổ | Trộn tháng làm việc và kỳ posting | Giữ 9.700.000 tháng 7, delta 150.000 tháng 8 |

Một nguyên nhân ở lớp quyền không được “sửa” bằng đổi reason nghiệp vụ. Một lỗi mapping không được giải quyết bằng đưa nhân viên về đơn vị cũ. Mỗi lỗi cần chứng minh ở đúng lớp trước khi sửa.

## 15. Bài tập tự thực hành trên HR-07

Dùng đúng dữ kiện đã cho trong bài. Không tính bảng lương thường kỳ tháng 8 và không cộng thêm lương cho nhánh TV-07.

### 15.1. Yêu cầu

1. Lập bảng event/event reason/employee status cho tuyển mới, điều chuyển cùng NS01 và termination; phân biệt mã minh họa với TD-07/DC-07/TV-07.
2. Viết pseudocode ERD cho DC-07, có nhánh cụ thể và fallback được giới hạn.
3. Ghi entity, scenario, trigger và context cần kiểm cho ERD và workflow derivation.
4. Nêu tại sao ngày duyệt 13/07 không thể thay hiệu lực 16/07.
5. Cho biết assignment được dùng ngày 09/07, 14/07, 15/07, 16/07 và 21/07.
6. Một admin định correction record 01/07 từ A thành B. Sai mục tiêu nghiệp vụ ở đâu?
7. Một import cung cấp reason Data Change cho DC-07. Có thể tin rule ERD chắc chắn đổi thành transfer không?
8. Một workflow không resolve được cost owner. Cần xem gì trước khi kết luận request đã duyệt đủ?
9. EC đã có CC-B nhưng đích chưa có. Lập các bước xử lý MAP-07 và điều kiện bỏ hold.
10. Tính chi phí L-07 theo A/B từ giờ đã duyệt và chứng minh không cộng OT vào giờ lịch.
11. Tính OT-07 và xác định cost center, tháng ghi sổ và bảng bị giữ nguyên.
12. Thiết kế một test phát lại DC-07 và một test phát lại OT-07; nêu đại lượng không được tăng.
13. Phân biệt quyền QL-A xác nhận phần lịch sử với quyền sửa hồ sơ hiện tại sau điều chuyển.
14. Lập hai bảng chi phí theo kỳ ghi sổ và theo tháng làm việc sau hồi tố.
15. Nêu bộ bằng chứng tối thiểu để nói cấu hình đã đạt yêu cầu HR-07.

### 15.2. Mẫu đầu ra

~~~text
A. Danh mục reason và ngữ nghĩa trạng thái
B. Ma trận rule: scenario / base object / trigger / context
C. Workflow: code / participant resolution / nhánh thiếu approver
D. Timeline: approval date / effective date / work date / posting date
E. MAP-07: lỗi / retry / kết quả / ký bỏ hold
F. Đối chiếu chi phí: A / B / delta retro / hai cách nhìn
G. Chống trùng và thử quyền
~~~

## 16. Đáp án và điểm tự đối chiếu

### 16.1. Event reason và rule

Hire dùng luồng tuyển mới với reason phù hợp trạng thái bắt đầu làm việc. Transfer trong cùng NS01 dùng reason không làm đổi employee status. Termination dùng action chuyên biệt và reason tương ứng trạng thái kết thúc.

Z_HIRE_STD, Z_TRF_UNIT_CC, Z_TERM_CONTRACT là mã cấu hình minh họa; TD-07, DC-07, TV-07 là mã quyết định. Không dùng một mã reason như khóa duy nhất của một quyết định.

Pseudocode ERD cần nhận ra A/CC-A → B/CC-B, cùng NS01, ngày hiệu lực theo quyết định. Nhánh Data Change chỉ áp dụng tập thay đổi thông thường đã xác định. Lỗi thiếu/sai cost center phải được xử lý bằng validation hoặc ngoại lệ đúng lớp, không fallback sang CC-A.

ERD và workflow dùng scenario chuyên biệt phù hợp Job Information, được gắn onSave/context theo khả năng tenant. Kết quả cần chứng minh reason đúng trước khi workflow được lựa chọn. Import reason được cung cấp có thể được ưu tiên; consistency validation và test kênh vẫn cần có.

### 16.2. Các mốc ngày và assignment

| Ngày cần đọc | Kết quả |
|---|---|
| 09/07 | A/CC-A; 8 giờ phép có lương thuộc A |
| 14/07 | A/CC-A; OT-07 bổ sung sau này vẫn thuộc A |
| 15/07 | A/CC-A |
| 16/07 | B/CC-B bắt đầu áp dụng |
| 21/07 | B/CC-B; 4 giờ thêm của bảng đầu thuộc B |

Duyệt 13/07 là xác nhận một thay đổi tương lai, không đưa B áp dụng sớm ba ngày. Correction record 01/07 thành B sẽ làm sai lịch sử A đầu tháng và đường truy chi phí.

### 16.3. Workflow và MAP-07

Trước khi công nhận workflow đã duyệt đủ, kiểm participant list, trạng thái từng bước, người thực hiện và behavior khi không có approver. Không dựa riêng vào trạng thái tổng của request.

MAP-07 cần giữ lỗi và hold cho NV-07, đồng bộ CC-B, gửi bù DC-07, kiểm hai khoảng ngày và ký xác nhận HR/kế toán trước bỏ hold. Không fallback CC-A, không đổi effective date và không tạo người mới.

Phát lại DC-07 giống hệt phải không thêm nhân viên, assignment nghiệp vụ hoặc quy trình thay đổi thứ hai do retry. Một thay đổi cùng mã nhưng khác nội dung phải bị nhận diện là xung đột/phiên bản cần xử lý, không là retry bình thường.

### 16.4. Tính công và chi phí

~~~text
Trong lịch:
  80 + 8 + 96 = 184 giờ

L-07:
  CC-A = (80 + 8) × 50.000 = 4.400.000
  CC-B = 96 × 50.000 + 4 × 75.000 + 200.000 = 5.300.000
  Tổng = 9.700.000

RET-07:
  2 × 75.000 = 150.000
  Ngày làm việc 14/07 → CC-A
  Ghi sổ 06/08 theo dữ kiện
  L-07 giữ nguyên
~~~

Bốn giờ OT của B và hai giờ OT bổ sung của A nằm ngoài giờ thường; không thay thế 184 giờ lịch.

Theo kỳ ghi sổ:

~~~text
Tháng 7: 9.700.000
Tháng 8:   150.000
Tổng:    9.850.000
~~~

Theo tháng làm việc sau hồi tố:

~~~text
CC-A: 4.550.000
CC-B: 5.300.000
Tổng: 9.850.000
~~~

### 16.5. Quyền và chống trùng retro

QL-A xác nhận phiếu lịch sử ngày 14/07 không có nghĩa được cấp lại quyền sửa Job Information hiện tại của NV-07. Luồng retro phải có thẩm quyền giới hạn và HR phê duyệt như dữ kiện.

Phát lại OT-07 không tạo RET-07 thứ hai, không ghi thêm chi phí 150.000 và không phát hành khoản chi bổ sung trùng. Phát lại BK-RET-07 không tất toán hoặc ghi tiền ra lần hai. Giữ request/message ID và so số dòng, tổng tiền, trạng thái trước/sau.

### 16.6. Bộ bằng chứng đạt yêu cầu

Một hồ sơ đủ để kiểm có ít nhất:

- Reason và rule definition/assignment có version, scenario, trigger, context.
- Rule trace cho DC-07 và kết quả reason/workflow cuối.
- Workflow request, participants, effective date và lịch sử duyệt ngày 13/07.
- Hai khoảng assignment được đọc theo ngày, có mapping nguồn/đích.
- MAP-07, retry log và xác nhận HR/kế toán trước bỏ hold.
- TS-A/TS-B, chi phí JL-07-A/B, OT-07/RET-07/JL-RET-07.
- Kết quả hai góc nhìn báo cáo tổng cùng 9.850.000.
- Kiểm phát lại không tạo trùng và thử quyền theo đúng vai trò.
- Nhánh TV-07 được tách riêng, không cộng thêm lương.

## 17. Mẫu bàn giao cấu hình

~~~text
Phạm vi:
  EC release / People Profile / payroll và hệ thống đích
  Công ty và tập nhân viên thử
  Entity/field mapping và source of truth

Event reason:
  Code / event / employee status behavior
  Hiệu lực / quyền sử dụng
  Kênh chọn tay hoặc derive

Business rules:
  Scenario / base object / trigger / context
  Điều kiện cụ thể và fallback
  Previous/proposed values và ngày lookup
  Rule assignment và trace

Workflow:
  Configuration được chọn
  Approver types, Source/Target nếu hỗ trợ
  Participants thực tế
  Nhánh thiếu approver và tự duyệt
  Kết quả pending/approved và ngày hiệu lực

Tích hợp:
  Employee/employment keys và request ID
  Cost center mapping/validity
  MAP-07 / hold / retry / xác nhận bỏ hold
  Cơ chế không tạo trùng

Đối chiếu:
  A/CC-A: 01–15/07
  B/CC-B: từ 16/07 trong phạm vi đến 31/08
  L-07: 4.400.000 + 5.300.000
  RET-07: 150.000 về CC-A
  Kỳ ghi sổ và tháng làm việc được tách rõ

Kết luận:
  Test đã đạt
  Điều kiện hoặc kênh còn chưa được kiểm
  Người xác nhận và hồ sơ chứng từ
~~~

Cấu hình đạt mục tiêu khi một thay đổi có đúng ý nghĩa, đúng ngày hiệu lực, đúng người duyệt và đúng kết quả ở hệ thống tiêu thụ. Với HR-07, điểm kiểm quyết định là giữ được phân công lịch sử A và phân công mới B, kể cả khi dữ liệu đích bị lỗi hoặc một khoản làm thêm cũ được bổ sung sau điều chuyển.
