# Kiểm chứng nghỉ dài hạn, thôi việc, thanh toán cuối cùng và tuyển lại cùng lịch sử liên quan

Một nhân viên nghỉ dài hạn, một employment đã kết thúc và một tài khoản không đăng nhập được là ba tình trạng khác nhau. Tương tự, bảng lương cuối đã tính xong chưa có nghĩa tiền đã đến người nhận; tuyển lại thành công chưa chứng minh dữ liệu cũ đã được giữ đúng hoặc quyền cũ đã được thu hồi.

Kiểm chứng vòng đời nhân sự phải nối được **trạng thái theo ngày, lịch sử employment, kết quả time/payroll, chứng từ chi phí và thanh toán**. Bài học trình bày các điểm kiểm cho nghỉ dài hạn, trở lại làm việc, thôi việc và tuyển lại, rồi áp dụng vào một ca giả lập có số liệu đối chiếu.

## 1. Phạm vi sản phẩm và mục tiêu

### 1.1. Phạm vi áp dụng

Phần dữ liệu nhân sự trong bài dùng **SAP SuccessFactors Employee Central — EC** và **EC Time Off** nếu được triển khai. Payroll có thể là Employee Central Payroll, SAP HCM Payroll hoặc một hệ thống lương tích hợp khác. Chi phí và nghĩa vụ thanh toán được kiểm ở hệ thống kế toán tương ứng.

Các sản phẩm có cấu hình, quyền, mã trạng thái và giao diện khác nhau. Không xem một action EC là transaction payroll hoặc bút toán FI. Khi thực hành, ghi rõ release, People Profile/hiring experience, cơ chế tích hợp và nguồn quản trị từng loại dữ liệu.

Các khoản lương, phép thanh toán và khoản cuối hợp đồng của ca là **đầu vào giả lập đã được phê duyệt để kiểm thử**. Chúng không phải công thức xác định quyền lợi pháp lý hoặc chính sách mặc định của SAP. Bài bỏ qua thuế, bảo hiểm và các khoản không được nêu.

### 1.2. Kết quả cần đạt

Người học cần làm được:

- Phân biệt LOA, Return to Work, termination và rehire.
- Kiểm expected return date, actual return date, ngày chấm dứt và ngày trạng thái mới có hiệu lực.
- Chứng minh leave/time records nhất quán với Job Information khi dùng Time Off.
- Xác định đúng employment bị kết thúc hoặc được tuyển lại.
- Đối chiếu final payroll, payout, khoản tạm ứng, payable và bank evidence.
- Xử lý khoản bổ sung sau nghỉ việc theo employment và ngày công gốc.
- So sánh rehire trên old employment và new employment.
- Kiểm lịch sử, quyền, sự kiện tương lai và chống trùng khi xử lý lại.

## 2. Tách các trạng thái cần kiểm

### 2.1. Bốn nhóm trạng thái khác nhau

| Nhóm | Câu hỏi | Ví dụ |
|---|---|---|
| Quan hệ nhân sự | Employment đang active, nghỉ theo trạng thái LOA hay đã terminated? | Chấm dứt employment E-1 |
| Time/absence | Yêu cầu nghỉ đã được duyệt, hủy hay đã có actual return? | LOA từ 01/09 đến 20/09 |
| Payroll/accounting | Kết quả lương đã tính, duyệt, post và còn phải trả bao nhiêu? | Final payable 8,20 triệu |
| Identity/access | Tài khoản hoặc phiên còn được phép làm gì? | Chặn giao dịch của employment cũ |

Không suy một nhóm từ nhóm khác. Có thể nhân viên đã terminated nhưng vẫn còn một khoản phải trả hợp lệ. Có thể người đang LOA vẫn có quyền xem hồ sơ tự phục vụ nếu chính sách/quyền cho phép. Tài khoản bị khóa không tự tạo termination record.

### 2.2. LOA, return, termination và rehire

| Nghiệp vụ | Quan hệ lao động trong mô hình bài | Thao tác/luồng cần dùng | Điều không được nhầm |
|---|---|---|---|
| Nghỉ dài hạn — LOA | Employment tiếp tục, trạng thái nghỉ được quản lý | Time Off LOA hoặc giải pháp LOA đã thiết kế | Không terminate chỉ để ngừng trả một loại lương |
| Return to Work | Kết thúc giai đoạn LOA, quay lại làm việc | Trở lại từ LOA theo luồng hỗ trợ | Không tạo employment mới cho một lần trở lại |
| Termination | Kết thúc employment được chọn | Action termination chuyên biệt | Không chỉ đặt user Inactive |
| Rehire | Người từng kết thúc employment bắt đầu giai đoạn làm việc mới | Rehire old/new employment theo quyết định | Không chỉnh record termination thành active bằng tay để bỏ qua rehire |

SAP mô tả các events và giới hạn giao dịch chuyên biệt tại [Events in Employee Central](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/b14dd15ca58f43e0856184a740a4b212/77bc104be8a64138aee4349f2241b286.html?locale=en-US&state=PRODUCTION&version=2611). Return to Work dành cho trở lại sau LOA; rehire là nhánh khác.

### 2.3. Employment đã terminated mới là cơ sở tuyển lại

SAP nêu rằng chỉ đặt trạng thái user Inactive không đủ cho rehire; employment phải được kết thúc theo nghiệp vụ. Các lựa chọn old/new employment có điều kiện và giao diện riêng. Xem [Employee Rehire](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/employee-rehire).

Nếu một người vẫn có employment active, yêu cầu tạo thêm quan hệ làm việc có thể là concurrent employment hoặc nghiệp vụ khác. Không chọn rehire chỉ vì muốn một user ID mới.

## 3. Lập hồ sơ định danh và lịch sử

### 3.1. Person, employment và user không phải cùng một khóa

| Cấp | Ý nghĩa kiểm chứng | Ví dụ nhãn học tập |
|---|---|---|
| Person | Một người trong lịch sử tổ chức | P-009 |
| Employment | Một quan hệ/giai đoạn làm việc được quản lý | E-009-1, E-009-2 |
| User/assignment kỹ thuật | Khóa dùng trong các entity và tích hợp theo sản phẩm | U-009-1, U-009-2 |
| Logon/identity | Danh tính dùng để truy cập hệ thống | Theo cấu hình identity thực tế |
| Business request | Quyết định hoặc yêu cầu cụ thể | LOA-09, TER-09, REH-09 |
| Chứng từ | Payroll result, posting, payment hoặc bank document | FIN-09, JL-FIN-09, BK-FIN-09 |

Các nhãn E-009-1/E-009-2 là khóa hồ sơ của ca; cần map vào fields kỹ thuật của hệ thống. Không khẳng định một field có tên employment ID xuất hiện giống nhau ở mọi UI/API.

Tuyển lại trên new employment không có nghĩa tạo một person hoàn toàn khác. Tuyển lại trên old employment cũng không có nghĩa mọi trường cũ vẫn nguyên hoặc mọi báo cáo sẽ giữ cùng behavior.

### 3.2. Bộ liên kết cần giữ qua vòng đời

~~~text
Person
 ├─ Employment cũ
 │   ├─ Hire và các phân công lịch sử
 │   ├─ LOA và Return to Work
 │   ├─ Termination
 │   ├─ Final payroll/posting/payment
 │   └─ Khoản bổ sung sau termination, nếu có
 └─ Rehire
     ├─ Old employment hoặc new employment được chọn
     ├─ Assignment và điều kiện mới
     └─ Liên kết lịch sử được phép truy cập
~~~

Một bảng “current employees” không đủ làm hồ sơ vòng đời vì có thể không chứa người đã nghỉ hoặc employment cũ. Cần các truy vấn lịch sử theo ngày và quyền phù hợp.

### 3.3. Snapshot để đối chiếu không thay dữ liệu gốc

Trước khi xử lý termination/rehire, lưu bằng chứng được phép của:

- Employment và trạng thái theo ngày.
- Các reason/action và workflow liên quan.
- Time account, absences và các yêu cầu đang chờ.
- Payroll gốc, posting và payable đang mở.
- Future-dated changes và recurring payments liên quan.
- Khóa tích hợp và quyền cần thu hồi/cấp mới.

Không xuất toàn bộ dữ liệu lương hoặc hồ sơ cá nhân nếu không cần cho phép kiểm. Bản chụp hỗ trợ đối chiếu, không thay cơ chế audit và lưu trữ được quản trị.

## 4. Kiểm chứng nghỉ dài hạn

### 4.1. Chọn đúng giải pháp quản lý LOA

Nếu dùng Time Off, LOA time type liên kết event reason bắt đầu nghỉ và reason Return to Work. Các reason cần trạng thái phù hợp như Unpaid Leave và Active theo thiết kế. Xem [Creating a Leave of Absence (LOA) Time Type](https://help.sap.com/doc/792c74c0baa54438bafbdb0a7edbfafe/2605/en-US/baad6b8787ed4b8f9874d0fad13f24a5.pdf#page=82).

Một số tổ chức có luồng LOA không dùng Time Off; khi đó phải có thiết kế tương ứng. Không duy trì song song thủ công cả Employee Time và Job Information nếu hai luồng không được thiết kế phối hợp, vì dễ tạo trạng thái không nhất quán.

### 4.2. Các ngày nghỉ cần kiểm

| Trường/khái niệm | Câu hỏi |
|---|---|
| Start date | Ngày bắt đầu LOA? |
| Expected return date | Dự kiến ngày nào trở lại? |
| Actual return date | Thực tế ngày nào bắt đầu làm lại? |
| Absence end date | Ngày cuối của khoảng nghỉ trong cách biểu diễn đang dùng? |
| Approval date | Khi nào yêu cầu được duyệt? |
| Payroll period | Khoảng nghỉ ảnh hưởng kỳ lương nào? |
| Posting/payment dates | Khi nào chi phí và tiền được ghi nhận? |

Expected return là kế hoạch. Actual return là kết quả cần được ghi nhận và phê duyệt theo luồng. Không chỉ nhìn ngày dự kiến rồi khẳng định người đã trở lại.

Với cách biểu diễn của Time Off LOA trong tài liệu import, khi actual return được xác định, absence end là ngày trước actual return. Đây là cách diễn đạt cần được kiểm trên entity/kênh thực tế; không dùng một date field duy nhất để thay cả hai ý nghĩa.

### 4.3. Nhất quán Employee Time và Job Information

Khi dùng Time Off LOA, cần nối được Employee Time đến Job Information bắt đầu nghỉ và trở lại. Employee Time có các trường return dates và references liên quan. SAP mô tả tại [Employee Time](https://help.sap.com/docs/successfactors-employee-central/implementing-time-management-in-sap-successfactors/employee-time).

Bảng kiểm:

| Lớp | Bằng chứng |
|---|---|
| Yêu cầu nghỉ | Mã, time type, ngày, nhân viên/employment, approval |
| Time record | Khoảng nghỉ cuối cùng, expected/actual return |
| Job Information | Trạng thái đúng tại ngày bắt đầu nghỉ và trở lại |
| Lịch làm việc | Giờ/ngày dự kiến và các phần time bị ảnh hưởng |
| Payroll | Mapping nghỉ có trả/không trả theo quy tắc được cấu hình |
| Quyền | Khả năng thao tác theo vai trò trong giai đoạn nghỉ |
| Tích hợp | Đích đã nhận đúng time slice/status |

Không coi Approved của absence là bằng chứng payroll đã tính đúng tác động. Cần kiểm kết quả payroll hoặc dữ liệu nhận của hệ thống lương.

### 4.4. Đổi ngày trở lại

Ví dụ: dự kiến trở lại 16/09 nhưng thực tế 21/09. Cần kiểm khoảng 16–20/09 có còn được ghi là LOA đúng không và Active có bắt đầu đúng 21/09 không.

Nếu dùng Time Off quản lý LOA, sửa qua nguồn Employee Time/luồng Time Off phù hợp. SAP lưu ý không sửa sai LOA import chỉ bằng chỉnh Job Information; phải giữ hai lớp nhất quán. Xem [Limitations and Restrictions of Importing Leave Requests](https://help.sap.com/docs/successfactors-employee-central/implementing-time-management-in-sap-successfactors/limitations-and-restrictions-of-importing-leave-requests).

Không nhập thêm một Return to Work record tay mà bỏ absence vẫn kéo dài. Ngược lại, không rút ngắn absence mà để trạng thái nghỉ ở Job Information không được xử lý.

### 4.5. Kênh import có thể khác workflow UI

Trong phạm vi MDF import leave requests, SAP nêu approval workflow bị bỏ qua; các kênh Time Off UI/OData có điều kiện xử lý khác. Vì vậy một bản import ghi Approved không chứng minh đã có người duyệt qua workflow.

Nếu quy trình yêu cầu phê duyệt LOA/return, chọn kênh và quyền được thiết kế, giữ request/participant history và kiểm kết quả. Không dùng import bypass chỉ để vượt một approver không resolve được.

### 4.6. Payroll và time account không suy từ tên nghỉ

Một LOA không trả lương trong ca thử không có nghĩa mọi LOA đều không trả. Accrual phép, benefits, payroll status và các khoản recurring có thể có rule riêng.

Khi kiểm:

- Dùng đúng time type và mapping payroll đã phê duyệt.
- Kiểm liệu accrual/time account có được tính lại theo thiết kế không.
- Kiểm các khoản recurring cần dừng, giữ hoặc xử lý riêng.
- Kiểm direct reports/position/right-to-return nếu được triển khai.
- Không terminate nhân viên chỉ để dừng một khoản trả trong LOA.

## 5. Kiểm chứng trở lại sau nghỉ dài hạn

### 5.1. Return to Work không phải rehire

Nếu employment vẫn tiếp tục qua LOA, trở lại không tạo person/employment mới. Cần giữ lịch sử trước nghỉ, trong nghỉ và sau nghỉ.

| Ngày kiểm | Kết quả nghiệp vụ cần có |
|---|---|
| Ngày trước LOA | Trạng thái làm việc trước nghỉ |
| Ngày bắt đầu LOA | Trạng thái nghỉ theo reason |
| Ngày cuối LOA | Chưa chuyển Active sớm |
| Actual return date | Trở lại làm việc theo luồng |
| Ngày sau return | Trạng thái, assignment và quyền phù hợp |

Position, manager hoặc cost center sau return không phải lúc nào cũng giống trước nghỉ. Nếu có quyết định thay đổi, phải được phản ánh bằng cấu hình/nghiệp vụ hợp lệ. Không để dữ liệu default cũ tự quyết định công việc sau trở lại.

### 5.2. Ngày dự kiến và ngày thực tế cần được đối chiếu

Một hồ sơ return đạt yêu cầu phải cho biết:

~~~text
Kế hoạch ban đầu là gì?
Thực tế khác ở đâu?
Ai xác nhận/duyệt thay đổi?
Khoảng nghỉ cuối cùng là gì?
Status theo ngày đã khớp chưa?
Payroll/time account/target đã nhận tác động chưa?
~~~

Với trường hợp chưa biết actual return, giữ trạng thái và kế hoạch đúng khả năng sản phẩm; không tự điền expected thành actual chỉ để làm hồ sơ “hoàn tất”.

### 5.3. Quay lại quyền cần thiết, không tự khôi phục mọi quyền cũ

Chứng minh nhân viên thực hiện được công việc được cấp sau return, đồng thời không có quyền vượt phạm vi. Nếu manager tạm quyền hoặc assignment được thay trong LOA, kiểm quyền/quan hệ kế thừa và các ứng dụng liên quan.

Việc profile HR đã Active chưa chứng minh mọi ứng dụng đã cấp lại đúng quyền. Cần thử bằng tài khoản vai trò và phiên mới nếu thuộc phạm vi kiểm.

## 6. Kiểm chứng thôi việc trên đúng employment

### 6.1. Dùng nghiệp vụ termination chuyên biệt

Termination cần cập nhật đồng bộ Employment Information, Job Information và các follow-up phù hợp. Không chỉ sửa một trường status bằng History để mô phỏng nhân viên nghỉ.

SAP mô tả action, điều kiện, workflow và xử lý tiếp theo tại [Terminating an Employment](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/terminating-employment?locale=en-US).

Trước thao tác, xác nhận:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Người | Đúng person cần xử lý? |
| Employment | Đang kết thúc employment nào? |
| Ngày | Ngày cuối quan hệ và ngày trạng thái terminated bắt đầu? |
| Reason | Đúng lý do và trạng thái liên quan? |
| Approval | Ai được đề xuất, ai được duyệt? |
| Direct reports/relationships | Ai tiếp nhận trách nhiệm nếu cần? |
| Future records | Có thay đổi tương lai nào sau ngày kết thúc? |
| Time/payroll | Có dữ liệu chưa duyệt, accrual, recurring pay hoặc kết quả đã khóa? |
| Access | Những quyền nào cần dừng, quyền lưu trữ nào được giữ? |

Nếu người có nhiều employments, kết thúc một employment không tự chứng minh người đó không còn quan hệ nào trong tổ chức. Phải đọc đúng tập employments còn active và các quan hệ primary/secondary.

### 6.2. Chốt ý nghĩa ngày trước khi nhập

Trong mô hình EC được mô tả ở các tài liệu, Termination Date có thể là ngày cuối của employment; trạng thái Terminated trong Job Information bắt đầu ngày kế tiếp. Không nhập “ngày đầu không còn làm việc” vào mọi trường ngày.

SAP minh họa rõ sự khác nhau giữa termination date và effective start của terminated status tại [Employee Central Advanced Reporting — ví dụ ngày termination](https://help.sap.com/doc/9bc786dc81034062b3b263a87f045cff/LATEST/en-US/SF_EC_ADV_REP_USER.pdf#page=69).

Cách kiểm nghiệp vụ:

~~~text
Ngày cuối employment: D
Trạng thái sau termination áp dụng từ: D + 1
Đọc lại D và D + 1 trên entity/source và target
~~~

Trong tenant, kiểm label/semantics của Termination Date, Last Working Day, payroll end date và các ngày khác. Ngày làm việc thực cuối có thể khác ngày kết thúc trả lương hoặc kết thúc employment ở những thiết kế khác; không đồng nhất chúng nếu chưa có quy định.

### 6.3. Approved, effective và downstream completion

Một termination có thể được phê duyệt trước ngày cuối làm việc. Trước ngày có hiệu lực, current state có thể vẫn là employment đang làm; future record đã được lưu. Đến mốc hiệu lực, phải kiểm hệ thống đích và quyền theo lịch xử lý.

Không kết luận “đã thôi việc trên toàn hệ thống” từ một request Approved. Tách:

1. Quyết định và workflow đã hoàn tất.
2. Source data có đúng dates/statuses.
3. Tích hợp đã nhận đúng.
4. Follow-up time/payroll đã xử lý.
5. Quyền/giao dịch đã dừng theo phạm vi.
6. Nghĩa vụ tài chính đã được đối chiếu.

Các mục là tiêu chí kiểm, không phải một dãy status chuẩn bắt buộc của SAP.

### 6.4. Future-dated changes sau termination

Một tăng lương hoặc transfer đã được lập cho sau ngày termination có thể không còn phù hợp. Một số cấu hình cho phép tự xóa future Job Information records theo event reason khi terminate; không mặc định tất cả record tương lai đều bị xóa.

Cần lập danh sách trước/sau và quyết định từng nhóm:

| Nhóm | Cách kiểm |
|---|---|
| Job change sau termination | Có bị xóa/giữ đúng cấu hình và quyết định? |
| Pending workflow | Có cần hủy/xử lý lại theo chức năng được hỗ trợ? |
| Recurring payments/deductions | Có được delimit đúng trong nguồn và payroll? |
| Absence sau termination | Có bị xử lý và time accounts được tính lại phù hợp? |
| Position/manager relationships | Follow-up đã hoàn tất, không còn trách nhiệm không hợp lệ? |
| Tích hợp đã gửi future record | Đích có được thông báo thay đổi/hủy đúng không? |

Một record bị xóa ở source chưa chứng minh consumer đã loại bỏ trạng thái tương lai đã nhận trước đó. Phải kiểm message/delta và readback đích.

### 6.5. Offboarding không thay termination, payroll hay access control

Offboarding có thể được kích hoạt từ termination và hỗ trợ các tác vụ bàn giao. Tài liệu [Initiating Offboarding Process](https://help.sap.com/docs/successfactors-onboarding/implementing-onboarding/initiating-offboarding-process) mô tả quan hệ này.

Hoàn tất một checklist Offboarding không tự:

- Tính đúng số tiền lương cuối.
- Ghi sổ payroll.
- Thanh toán ngân hàng.
- Thu hồi quyền ở mọi ứng dụng.
- Xóa hoặc lưu trữ toàn bộ dữ liệu đúng chính sách.

Mỗi nhóm cần tiêu chí nghiệm thu và bằng chứng riêng.

## 7. Thanh toán cuối cùng: kiểm đủ khoản, đúng delta và đúng đối tượng

### 7.1. Chốt đầu vào đã được phê duyệt

Bảng kiểm final payroll không chỉ có một tổng “net pay”:

| Nhóm | Cần kiểm |
|---|---|
| Lương/công cuối kỳ | Phạm vi ngày, giờ, payroll period, dữ liệu đã duyệt |
| OT/phụ cấp | Ngày gốc, quyền duyệt và khoản chưa được trả |
| Leave payout nếu có | Số dư sau tính lại, đơn vị, rate và quyết định áp dụng |
| Khoản cuối hợp đồng | Đầu vào/policy được phê duyệt, không suy từ termination reason |
| Tạm ứng/receivable | Số dư thực, khoản được cấn trừ và bằng chứng |
| Khoản đã trả trước | Không ghi hoặc chi lần hai |
| Dữ liệu đến muộn | Cơ chế bổ sung sau final run |
| Payment details | Đúng người, employment và thông tin đã được xác minh |

Một time account balance dương không tự chứng minh được trả tiền toàn bộ. Cần chính sách/quyết định hợp lệ và mapping payout/payroll. Trong bài, mọi điều kiện payout của ca đều được cho là đầu vào đã duyệt.

### 7.2. Time account payout khác với bank payment

Time Off có thể quản lý lượng payout và chuyển dữ liệu sang pay component/payroll theo cấu hình. Rate có thể được xác định ở EC hoặc payroll tùy pay component; không suy tên “payout” là tiền đã được ngân hàng chuyển.

SAP mô tả sự khác nhau về monetary valuation trong [Setting Up Alerts and Notifications — Time Account Payout](https://help.sap.com/docs/successfactors-employee-central/implementing-time-management-in-sap-successfactors/setting-up-alerts-and-notifications).

Đối chiếu:

~~~text
Lượng được phê duyệt payout
        ↓
Giá trị hoặc input chuyển payroll
        ↓
Kết quả tính lương
        ↓
Chứng từ chi phí/payable
        ↓
Lệnh/tệp thanh toán
        ↓
Bank evidence và tất toán
~~~

Mỗi tầng có ID và trạng thái riêng. Tạo payout object không tự giảm payable FI; tạo file payment không tự chứng minh bank success.

### 7.3. Payroll posting và payment là hai luồng cần nối

Posting payroll results tạo chi phí và nghĩa vụ kế toán; payment xử lý nghĩa vụ tiền. SAP mô tả ở [Example: Posting a Salary](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/749809c7d9fa45109f25cadf78827f31/9c18dd5321e8424de10000000a174cb4.html).

Trong hệ thống dùng bank clearing, có thể có bước payable → clearing rồi statement clearing → bank theo thiết kế. Xem [Integration with the Posting of Payment Transactions](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8e44bafcbdcb4d6b85e4564d69a14500/4356c2531bb9b44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

Bài số bên dưới dùng bút toán trực tiếp đơn giản để dễ kiểm; không bắt hệ thống thật phải có cùng số dòng hoặc bỏ qua clearing account.

### 7.4. Kết quả post phải được kiểm ở cả run và chứng từ

Posting run có ID, trạng thái, các posting documents và lịch sử xử lý. SAP mô tả tại [Posting Run](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/749809c7d9fa45109f25cadf78827f31/9318dd5321e8424de10000000a174cb4.html).

Cần kiểm:

- Payroll result được dùng đúng, không post lại kết quả đã xử lý.
- Tổng expenses và payable đúng phạm vi.
- Cost center/account đúng theo ngày nguồn và mapping.
- Run không còn lỗi chưa giải quyết.
- Chứng từ đích thực sự đã ghi sổ.
- Các reversal/re-posting có liên kết và tổng ròng được giải thích.

Một simulation thành công hoặc thông báo tạo run không đủ thay readback chứng từ kế toán.

### 7.5. Khoản bổ sung sau nghỉ việc

Termination không cấm mọi nghĩa vụ tài chính phát sinh sau đó. Một khoản công cũ bị thiếu có thể cần payroll retro/off-cycle/adjustment theo sản phẩm và quy trình được phép.

Phải giữ:

~~~text
Ngày làm việc gốc
Employment gốc
Assignment/cost center theo ngày gốc
Kết quả gốc đã khóa
Delta được phê duyệt
Kỳ tính/ghi sổ hiện tại
Payment và bank evidence của delta
~~~

Không rehire nhân viên chỉ để trả khoản nợ lương cũ. Không dùng cost center của employment tuyển lại để chịu khoản gốc trước nghỉ nếu dữ kiện yêu cầu thuộc employment cũ.

## 8. Tuyển lại: chọn old employment hoặc new employment có căn cứ

### 8.1. Bảng quyết định

| Tiêu chí | Rehire trên old employment | Rehire trên new employment |
|---|---|---|
| Person | Giữ person tương ứng | Giữ person tương ứng |
| Employment | Tiếp tục dùng employment cũ theo cơ chế rehire | Tạo employment mới liên kết person |
| User ID theo luồng chuẩn được mô tả | Giữ user của employment cũ | Tạo user ID mới |
| Default data | Phụ thuộc Hire/Rehire Configuration | Không mặc định dùng Job/Compensation cũ |
| Lịch sử/riêng tư | Kiểm khả năng truy lịch sử sau reactivation | Tách dữ liệu employment mới, giữ liên kết được phép |
| Phạm vi dùng | Theo chính sách và điều kiện sản phẩm | Có thể cần khi đổi legal entity hoặc yêu cầu tách employment |
| Phép/benefits/seniority | Cần rule cụ thể | Cần rule cụ thể; không tự chuyển mọi balance |

Đây là điểm khởi đầu phân tích, không phải quy định mọi tổ chức phải chọn một cách. Nếu luồng latest/legacy hiring, Onboarding hoặc loại worker khác nhau, cần kiểm điều kiện riêng.

### 8.2. Old employment: giữ khóa không có nghĩa mọi ngày termination còn ở cùng field

SAP mô tả rehire trên employment cũ giữ Person ID/User ID, default theo cấu hình và các termination-related date fields được reset trong ngữ cảnh được nêu. Vì vậy báo cáo chỉ dựa trên các field đó có thể không còn cho cùng kết quả sau rehire. Xem [Rehiring an Inactive Employee in the Latest Hiring Experience](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/b14dd15ca58f43e0856184a740a4b212/3e52ed2f250248c0b86547f7894393ce.html?locale=en-US&state=PRODUCTION&version=2611).

Trước/sau rehire, kiểm lịch sử Job Information, action/workflow và các nguồn reporting phù hợp. Không dùng current Employment Details sau rehire như bản lưu duy nhất của lần termination cũ.

Việc reset các field cho cơ chế rehire không đồng nghĩa được xóa chứng từ payroll/FI/payment cũ. Các khoản lịch sử vẫn phải truy vết trong hệ thống tương ứng.

### 8.3. New employment: cùng person, employment/user mới

SAP mô tả latest hiring experience tạo employment mới, giữ Person ID và tạo User ID mới; dữ liệu mặc định và duplicate match có quy tắc riêng. Xem [Rehiring an Inactive Employee on New Employment in the Latest Hiring Experience](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/b14dd15ca58f43e0856184a740a4b212/bd3973c1a40646148de84930b97d1d4b.html?locale=en-US&state=PRODUCTION&version=2611).

Cần map rõ:

| Dữ liệu | Kiểm |
|---|---|
| Person | Không tạo person trùng do bỏ qua match hợp lệ |
| Employment mới | Đúng ngày bắt đầu, company và khóa tích hợp |
| User ID | Khác theo mô hình new employment; không nhầm với logon |
| Job/Compensation | Được nhập/duyệt theo điều kiện mới |
| Employment cũ | Vẫn terminated và truy lịch sử theo quyền |
| Payroll mapping | Không trả số dư cũ qua kỳ lương mới nếu chưa có thiết kế |
| Access | Cấp quyền theo vai trò mới, không copy mọi quyền cũ |

Nếu person có employment active, kiểm nghiệp vụ concurrent employment hoặc luồng thích hợp. Không cố “rehire” một quan hệ chưa được kết thúc chỉ bằng đổi user ID.

### 8.4. Duplicate match cần được xem là kiểm soát dữ liệu

Matching phụ thuộc Hire/Rehire Configuration và quyền/target population. Một match cùng tên chưa đủ xác nhận cùng người; một match hợp lệ cũng không được bỏ qua chỉ để tạo person mới cho nhanh.

Trên dữ liệu thử, dùng khóa giả lập và expected match rõ ràng. Trong vận hành, xử lý theo quy trình xác minh danh tính và quyền được cấp, không đưa thông tin cá nhân nhạy cảm vào log ngoài phạm vi.

### 8.5. Dữ liệu cũ cần kiểm lại khi rehire

| Nhóm | Rủi ro |
|---|---|
| Position/manager/relationships | Default cũ không phù hợp hoặc còn quan hệ cũ |
| Cost center/company | Chi phí mới bị gán employment/cost center cũ |
| Pay components | Khoản final one-time bị copy thành trả lặp |
| Recurring deductions | Khoản đã hết bị khôi phục không hợp lệ |
| Leave/time accounts | Balance cũ đã payout bị dùng lại |
| Seniority/service dates | Default bị coi là quyền lợi được duyệt |
| Payment details | Thông tin cũ chưa được xác minh lại |
| Roles/groups | Quyền cũ quay lại vượt phạm vi mới |
| Future records | Bản ghi sau termination còn tồn tại và ghi đè dữ liệu mới |

Giữ hoặc reset từng nhóm phải theo chính sách và cấu hình được chấp thuận. Không tự coi việc dùng cùng person ID là căn cứ chuyển mọi quyền lợi và số dư.

## 9. Ca chính LC-09: LOA, thôi việc, bổ sung sau nghỉ và tuyển lại

### 9.1. Dữ kiện chung

Đây là ca giả lập riêng của bài, không dùng dữ liệu của bài khác.

- Công ty: C090; tiền VND; giờ Việt Nam.
- Person: P-009; nhân viên nghiệp vụ NV-009.
- Employment cũ: E-009-1; user kỹ thuật minh họa U-009-1.
- Đơn vị cũ: A; cost center CC-A.
- Employment bắt đầu 01/03/2026.
- Chỉ một employment active trước khi nghỉ; không có concurrent/global assignment.
- Không dùng thuế, bảo hiểm, FX, lãi, khoản khác hoặc dữ liệu thật.
- Payroll tháng 9 không nằm trong số tiền final payroll được tính ở ca; chỉ kiểm dates/status LOA.
- Phép thanh toán và khoản cuối hợp đồng trong bảng là đầu vào thử đã được phê duyệt.
- Mọi chứng từ có opening balances bằng 0 trừ tạm ứng được nêu.
- Khoản chi được đối chiếu bằng bank evidence, không chỉ biên nhận tệp.

Timeline:

| Mốc | Ngày/dữ kiện |
|---|---|
| LOA bắt đầu | 01/09/2026 |
| Expected return ban đầu | 16/09/2026 |
| Actual return đã được xác nhận | 21/09/2026 |
| Khoảng LOA cuối cùng | 01/09–20/09, nghỉ không trả lương theo giả định thử |
| Trở lại làm việc | 21/09 |
| Termination request TER-09 được duyệt | 20/11 |
| Ngày cuối employment/termination date của ca | 30/11/2026 |
| Trạng thái sau termination | Từ 01/12/2026 |
| Final payroll FIN-09 ghi sổ | 30/11 |
| Bank payment final | 03/12 |
| Khoản OT cũ phát hiện/duyệt bổ sung | Phát hiện 06/12, duyệt/ghi sổ 07/12 |
| Bank payment delta | 08/12 |
| Rehire REH-09 được duyệt | 05/01/2027 |
| Rehire có hiệu lực | 10/01/2027 |

Nhánh chính chọn **new employment** E-009-2, user minh họa U-009-2, đơn vị B/CC-B. Old employment được kiểm ở bản sao độc lập, không đồng thời thực hiện hai cách tuyển lại trên cùng bộ dữ liệu.

### 9.2. LOA và actual return

Kết quả cần kiểm cuối luồng:

| Ngày | Employment | Trạng thái nghiệp vụ |
|---|---|---|
| 31/08 | E-009-1 | Làm việc trước LOA |
| 01/09 | E-009-1 | Bắt đầu LOA |
| 15/09 | E-009-1 | Vẫn LOA |
| 16/09 | E-009-1 | Vẫn LOA theo thực tế cuối cùng, chưa return |
| 20/09 | E-009-1 | Ngày cuối LOA |
| 21/09 | E-009-1 | Return to Work |
| 22/09 | E-009-1 | Làm việc sau return |

Expected return 16/09 được giữ trong dấu vết kế hoạch; actual return 21/09 và khoảng nghỉ cuối phải nhất quán. Không tạo employment mới ngày 21/09.

Nếu dữ liệu đã xử lý return sớm rồi phát hiện sai, sửa ở nguồn Time Off theo chức năng được hỗ trợ, kiểm lại Job Information và payroll/target có liên quan. Không chỉ thêm một LOA thủ công trong Job Information để che khoảng trống.

### 9.3. Termination theo biên ngày

TER-09 được duyệt 20/11 nhưng E-009-1 còn làm việc đến hết 30/11 trong ca.

~~~text
As of 29/11: E-009-1 còn quan hệ làm việc
As of 30/11: ngày cuối employment
As of 01/12: trạng thái sau termination
~~~

Cần kiểm request, Termination Details, Job Information và target cùng ý nghĩa. Không ngừng assignment từ 20/11 chỉ vì ngày đó đã approved.

Ca không giả định một offboarding checklist đã hoàn thành đồng nghĩa đã thanh toán. FIN-09 và ngân hàng được kiểm tiếp ở các bước sau.

### 9.4. Đầu vào final payroll đã được duyệt

Đơn vị số tiền: triệu VND.

| Khoản | Dữ kiện thử | Chi phí |
|---|---|---:|
| Lương phần cuối kỳ | Tổng được duyệt, không tự suy lịch prorate | 6,00 |
| OT đã duyệt | Khoản trong final run | 0,60 |
| Phép được duyệt payout | 16 giờ × 0,05 triệu/giờ | 0,80 |
| Khoản một lần cuối hợp đồng | Giá trị cố định đã được duyệt trong ca | 2,00 |
| **Gross/chi phí trước cấn trừ trong ca** | | **9,40** |
| Tạm ứng cần cấn trừ | Đã chi ADV-09 ngày 10/11 | **1,20** |
| **Còn thanh toán final run** | **9,40 − 1,20** | **8,20** |

16 giờ là số dư đủ điều kiện payout **sau** kiểm/tính lại cuối kỳ theo dữ kiện thử, không phải số dư chưa xét termination rules. Không tự tính quyền lợi phép từ thời gian làm việc của nhân viên.

Số dư time account phải phản ánh xử lý 16 giờ đúng một lần theo cấu hình. Payout record và payroll input 0,80 phải được nối để tránh vừa payout vừa mang 16 giờ đó sang employment mới như quyền dùng lại ngoài thiết kế.

### 9.5. Posting, cấn trừ và thanh toán

| Ngày | Nhãn | Nợ | Có | Triệu VND |
|---|---|---|---|---:|
| 10/11 | ADV-09 | Tạm ứng NV-009/E-009-1 | Tiền gửi | 1,20 |
| 30/11 | JL-FIN-09 | Chi phí CC-A | Lương phải trả | 9,40 |
| 30/11 | OFF-FIN-09 | Lương phải trả | Tạm ứng | 1,20 |
| 03/12 | BK-FIN-09 | Lương phải trả | Tiền gửi | 8,20 |

Đây là mô hình bút toán đơn giản của ca. Nếu hệ thống dùng clearing account, phải nối thêm các bước clearing thay vì cố gộp chứng từ thật thành đúng bốn dòng này.

Sau ngày 30/11:

~~~text
Chi phí đã ghi = 9,40
Tạm ứng = 1,20 debit - 1,20 credit = 0
Lương phải trả = 9,40 credit - 1,20 debit = 8,20 credit
~~~

Sau BK-FIN-09 ngày 03/12:

~~~text
Lương phải trả = 8,20 - 8,20 = 0
Tạm ứng = 0
Tiền đã ra trong phạm vi đến thời điểm này = 1,20 + 8,20 = 9,40
~~~

Nếu chỉ mới tạo tệp PAY-FIN-09 một dòng 8,20 và nhận transport receipt, payable chưa được coi đã tất toán theo tiêu chí ca. Cần bằng chứng BK-FIN-09 và đối chiếu đúng người/employment/reference.

### 9.6. Bổ sung OT sau termination

Ngày 06/12 phát hiện OT-LATE-09: 2 giờ làm thêm ngày **25/11**, đã bị bỏ sót. Đơn giá thử 0,075 triệu/giờ. HR/payroll duyệt ngày 07/12 theo quy trình bổ sung.

~~~text
Delta = 2 × 0,075 = 0,15 triệu
Ngày công gốc 25/11 → E-009-1 / CC-A
Posting kỳ tháng 12
Không thay FIN-09 đã khóa
Không rehire chỉ để trả khoản cũ
~~~

| Ngày | Nhãn | Nợ | Có | Triệu VND |
|---|---|---|---|---:|
| 07/12 | JL-ADJ-09 | Chi phí CC-A | Lương phải trả E-009-1 | 0,15 |
| 08/12 | BK-ADJ-09 | Lương phải trả | Tiền gửi | 0,15 |

Sau 08/12, payable và tạm ứng trong phạm vi bằng 0. Employment cũ vẫn terminated; thanh toán khoản cũ không kích hoạt lại quan hệ làm việc.

### 9.7. Đối chiếu toàn bộ tiền và chi phí

~~~text
Chi phí:
  Final run 9,40 + delta 0,15 = 9,55

Hai khoản thanh toán lương:
  8,20 + 0,15 = 8,35

Tiền ra, gồm tạm ứng:
  1,20 + 8,20 + 0,15 = 9,55

Sau tất cả:
  Tạm ứng = 0
  Lương phải trả = 0
~~~

Không gọi 8,35 là tổng chi phí; số đó đã trừ phần được chi trước dưới dạng tạm ứng. Không cộng tạm ứng vào chi phí 9,55 thành 10,75: tạm ứng được cấn trừ, không phải một chi phí bổ sung của ca.

Theo kỳ ghi sổ:

| Kỳ | Chi phí triệu VND |
|---|---:|
| Tháng 11/2026 | 9,40 |
| Tháng 12/2026 | 0,15 |
| **Tổng** | **9,55** |

Theo kỳ công việc của các khoản trong ca, phần OT 0,15 vẫn thuộc công việc tháng 11 và CC-A. Hai góc nhìn phải cùng tổng trên cùng phạm vi nhưng không nhất thiết cùng cột tháng.

### 9.8. Tuyển lại ngày 10/01/2027

REH-09 được duyệt 05/01, có hiệu lực 10/01. Nhánh chính tạo new employment:

| Dữ liệu | Trước rehire | Sau rehire có hiệu lực |
|---|---|---|
| Person | P-009 | Vẫn P-009 |
| Employment cũ | E-009-1 terminated từ 01/12 | Vẫn terminated |
| Employment mới | Chưa có trong lịch sử active | E-009-2 từ 10/01 |
| User kỹ thuật | U-009-1 thuộc employment cũ | U-009-2 theo mô hình mới |
| Assignment mới | Không áp dụng | B/CC-B |
| Khoản final cũ | Đã đối chiếu 9,55 | Không trả lại hoặc copy thành khoản kỳ mới |
| Phép đã payout | 16 giờ đã xử lý trong ca cũ | Không tự đưa lại 16 giờ vào balance mới |

Ngày 09/01 chưa áp dụng employment mới. Ngày 10/01 có đúng employment E-009-2 active theo dữ kiện. Báo cáo người khác nhau vẫn chỉ có một person P-009 trong phạm vi ca; tổng số employments lịch sử là hai.

Bài không tính lương tháng 1/2027. Không tự cộng một khoản payroll mới chỉ vì đã tạo rehire.

## 10. Đối chiếu lịch sử trước và sau tuyển lại

### 10.1. Mốc đọc phải bao gồm cả khoảng nghỉ

Với LC-09, cần đọc ít nhất:

| Ngày/nhóm bằng chứng | Kết quả cần kiểm |
|---|---|
| 31/08/2026 | Employment cũ làm việc trước LOA |
| 16/09/2026 sau cập nhật actual return | Vẫn thuộc khoảng LOA cuối cùng |
| 21/09/2026 | Return to Work trên cùng E-009-1 |
| 30/11/2026 | Ngày cuối employment cũ |
| 01/12/2026 | Trạng thái sau termination |
| 08/12/2026 | Khoản bổ sung cũ đã trả, không reactivation |
| 09/01/2027 | Chưa áp dụng rehire mới |
| 10/01/2027 | E-009-2 active ở B/CC-B |
| Lịch sử payroll/posting | FIN-09 và delta vẫn nối E-009-1/CC-A |

Không dùng một truy vấn current state ngày 10/01 để kết luận nhân viên đã active suốt tháng 12. Không dùng số dòng employment history để đếm headcount ngày 10/01.

### 10.2. Nhánh old employment trên bản sao

Nhánh này dùng cùng ngày rehire nhưng chạy riêng để so behavior, không tạo thêm một người/rehire đồng thời trong nhánh chính.

Cần kiểm:

- Person và user ID được giữ theo luồng old employment.
- Có record rehire hợp lệ, không chỉ sửa Terminated thành Active.
- Các termination-related fields có behavior reset như tài liệu/release.
- Job history và hồ sơ quyết định vẫn giải thích được khoảng terminated.
- Defaults về manager, position, cost center và pay được xem xét lại.
- Final payout và delta cũ không bị trả lần nữa.
- Time accounts đã xử lý cuối kỳ không bị khôi phục ngoài chính sách.
- Quyền hiện tại phù hợp công việc mới; không tự quay lại mọi nhóm cũ.
- Các báo cáo lịch sử dùng đúng nguồn sau khi current employment fields đổi.

So sánh old/new bằng kết quả, không chỉ bằng việc hai nút đều báo thành công.

### 10.3. Báo cáo có thể cần nguồn khác sau rehire

Một số field trong current Employment Information không giữ nguyên giá trị termination cũ khi rehire old employment. Người thiết kế report cần xác định nguồn lịch sử hợp lệ như Job Information events, workflow/action history hoặc mô hình reporting được hỗ trợ.

Không coi field termination hiện trống là bằng chứng nhân viên chưa từng nghỉ. Cũng không kết luận dữ liệu đã mất nếu một report dùng current fields không còn hiển thị ngày cũ. Cần kiểm các nguồn và behavior theo tài liệu của đúng sản phẩm.

Một report bàn giao nên nêu:

~~~text
Định nghĩa:
  Đếm người hay đếm employments?
  As of date hay lịch sử sự kiện?
  Bao gồm người đang LOA không?
  Bao gồm employment inactive nào?
  Chi phí theo ngày công hay posting period?

Nguồn:
  Entity/report model nào?
  Quyền/target population nào?
  Khóa person/employment/user được nối ra sao?
~~~

### 10.4. Chứng từ tài chính không được gán lại theo current assignment

Ngày 10/01 person đã có B/CC-B không làm JL-FIN-09 hoặc JL-ADJ-09 đổi sang CC-B. Chúng thuộc công việc employment cũ theo dữ kiện và kỳ posting đã ghi.

Một report join cost document với current cost center có thể trình bày sai lịch sử. Cần dùng account assignment đã ghi trên chứng từ hoặc mapping lịch sử đúng mục đích, không thay bằng master hiện tại.

Nếu phát hiện một chi phí bị gán sai trước đó, dùng quy trình correction/reversal/reposting được phép và giữ dấu vết. Không cập nhật master rồi cho rằng chứng từ lịch sử đã được sửa.

### 10.5. Dữ liệu để audit và dữ liệu được phép xem khác nhau

Giữ lịch sử không có nghĩa mọi manager mới được xem toàn bộ lương cũ. New employment và old employment có thể có quyền truy khác nhau; report, drill-down, export và API cần được kiểm riêng.

Người kiểm cần chứng minh người có thẩm quyền đọc được lịch sử phục vụ audit, trong khi tài khoản không có quyền không xem được chi tiết ngoài phạm vi.

Termination cũng không đồng nghĩa xóa ngay hồ sơ. Việc lưu trữ/purge theo quy trình quản trị dữ liệu riêng; không dùng thao tác xóa để giải quyết trùng person hoặc làm report gọn.

## 11. Quyền và phê duyệt qua các mốc vòng đời

### 11.1. Tách vai trò nghiệp vụ

| Vai trò | Trách nhiệm trong bài |
|---|---|
| HR khởi tạo | Chuẩn bị LOA, return, termination hoặc rehire đúng dữ kiện |
| Người duyệt nhân sự | Xác nhận nội dung/ngày và phạm vi được giao |
| Quản lý công | Xác nhận công/OT thuộc giai đoạn mình có trách nhiệm |
| Payroll preparer | Tính và kiểm dữ liệu, không tự duyệt mọi kết quả của mình |
| Payroll reviewer | Kiểm độc lập kết quả và delta |
| Kế toán | Kiểm posting, cost center và số dư |
| Người lập tệp chi | Tạo payment theo kết quả được duyệt |
| Người duyệt chi | Phê duyệt độc lập theo cơ chế được thiết kế |
| Quản trị identity/ứng dụng | Thu hồi/cấp quyền có bằng chứng theo phạm vi |
| Người lưu trữ/audit | Truy lịch sử được phép |

Trong hệ thống đào tạo có thể dùng ít tài khoản để minh họa, nhưng kết quả thử phải thể hiện các quyền được cho phép/từ chối. Một lần thành công bằng admin không chứng minh role người dùng đã đúng.

### 11.2. LOA không mặc định khóa mọi truy cập

Chính sách có thể cho người LOA xem phiếu lương hoặc gửi một số yêu cầu. Kiểm theo thiết kế cụ thể, không tự suy nghỉ dài hạn là phải chặn login.

Ngược lại, nếu quyền giao dịch công việc phải tạm dừng, cần thử thật trên ứng dụng liên quan. Trạng thái LOA ở EC không tự chứng minh một role đã bị thu hồi trong S/4HANA hoặc một ứng dụng khác.

### 11.3. Termination và rehire không copy quyền vô điều kiện

Với LC-09, giả định chính sách kiểm thử:

- Từ 01/12, U-009-1 không được tạo giao dịch công việc của employment cũ.
- Người được cấp quyền lưu trữ vẫn đọc lịch sử theo phạm vi.
- Không dùng reactivation U-009-1 để trả delta 0,15.
- Từ 10/01, employment mới được cấp quyền phù hợp B.
- Quyền A cũ không được dùng để tạo giao dịch hiện tại nếu không có căn cứ mới.

Khả năng login/self-service/alumni tùy cấu hình; khi kiểm, ghi rõ trạng thái nào được phép. Không tuyên bố mọi terminated user luôn không có bất kỳ truy cập nào trong mọi hệ thống.

SAP mô tả các quyền hire/rehire và truy inactive users tại [Permissions for User Management](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/b14dd15ca58f43e0856184a740a4b212/e3eaac7bba634596935c18b2c3e6bf19.html?locale=en-US&state=PRODUCTION&version=2611).

### 11.4. Thử bằng phiên mới và đúng ứng dụng

Khi đã thay role/group, mở phiên mới theo phương pháp được hỗ trợ và kiểm:

1. Giao dịch được giữ/cấp mới thành công đúng phạm vi.
2. Giao dịch cũ phải từ chối vẫn bị từ chối.
3. Quyền kế thừa từ nhóm cũ không còn tạo đường vượt.
4. Report/export/API không lộ dữ liệu ngoài phạm vi.
5. User/employment mapping của phiên là đúng.

Không suy quyền giao dịch từ việc vẫn nhìn thấy tile. Một app hiển thị được nhưng thao tác đích bị từ chối có thể là khác biệt giữa quyền điều hướng và quyền dữ liệu/giao dịch.

## 12. Ngoại lệ cần kiểm có chủ đích

### 12.1. Nghỉ dài hạn kéo dài hoặc trở lại sớm

Nếu actual return khác expected, kiểm lại:

- Khoảng absence và Job Information.
- Payroll đã chạy có ảnh hưởng hay không.
- Time accrual/payout đã tính có cần recalculation không.
- Assignment/position/manager của ngày return.
- Future events đã tạo trước đó.
- Message đã gửi đích có được cập nhật/cancel đúng không.

Không sửa trực tiếp mỗi nơi một giá trị để “khớp tổng”. Xác định nguồn quản trị của LOA, sửa qua luồng được hỗ trợ rồi đối chiếu consumer.

### 12.2. Termination bị đổi ngày hoặc hủy

Đây là nhánh xử lý riêng, không cộng vào ca chính. Thay đổi ngày termination có thể tác động payroll, time account, quyền, offboarding và future records đã bị loại.

Lập danh sách side effects trước khi sửa:

~~~text
Record termination và workflow
Absence/time account và payout
Final payroll/result đã khóa
Posting/payment đã ghi
Future records/relationships
Identity và ứng dụng đích
Onboarding/offboarding requests
~~~

Dùng chức năng được hỗ trợ cho loại thay đổi và kiểm lại từng lớp. Không xóa termination record rồi tự phục hồi quyền để coi như chưa từng có xử lý, đặc biệt khi đã post/pay.

### 12.3. Payment bị từ chối sau khi file đã gửi

Nếu file 8,20 được bank reject:

- Giữ trạng thái chưa được thanh toán của khoản đó.
- Ghi message/reason và người xử lý.
- Xác minh dữ liệu thanh toán trước khi phát lại.
- Dùng payment reference và trạng thái để tránh chi trùng.
- Đối chiếu statement/confirmation thực sự sau lần xử lý đúng.
- Không tạo thêm payroll expense chỉ vì phải gửi lại payment.

Phân biệt “tính thiếu lương” với “ngân hàng chưa trả”. Hai lỗi cần xử lý ở lớp khác nhau.

### 12.4. Có khoản nợ hoặc số phải thu còn lại

Ca chính đã cấn trừ hết tạm ứng 1,20. Trong trường hợp khác, final net có thể âm hoặc người còn nghĩa vụ hoàn lại. Không tự chuyển số âm thành một dòng chuyển khoản dương.

Cần xử lý receivable, giới hạn cấn trừ và quy trình thu theo đầu vào/chính sách được phê duyệt của tình huống đó. Bài không đưa một quy tắc khấu trừ pháp lý chung.

### 12.5. Rehire khi còn khoản lịch sử mở

Một khoản cũ còn mở không tự chứng minh phải từ chối mọi rehire, nhưng cần quyết định nghiệp vụ và thiết kế mapping rõ. Không âm thầm nhập khoản cũ vào gross pay employment mới.

Nếu doanh nghiệp quyết định chuyển/cấn trừ nghĩa vụ theo quy trình, giữ chứng từ và phê duyệt cụ thể. Người kiểm cần biết khoản thuộc employment cũ, cách xử lý kế toán và tác động thực tế; cùng Person ID chưa đủ làm bằng chứng chuyển nghĩa vụ.

### 12.6. Retry và trùng person

Các yêu cầu LOA-09, TER-09, FIN-09, OT-LATE-09 và REH-09 có khóa nghiệp vụ riêng. Phát lại cùng request/nội dung không được:

- Tạo person thứ hai.
- Tạo employment mới thứ hai do retry rehire.
- Ghi duplicate absence/return.
- Post final expense hoặc delta lần hai.
- Thêm dòng payment trùng.
- Tất toán lại bank posting đã xử lý.

Một message retry có log mới là hợp lệ nếu không tạo side effect nghiệp vụ mới. Cần kiểm số lượng đối tượng và tổng tiền, không chỉ số message.

## 13. Quy trình thực hành có bằng chứng

### 13.1. Chuẩn bị tập kiểm

Ghi rõ LC-09 là dữ liệu thử, product/release và các thành phần được bật. Chuẩn bị master person/employment cũ và khóa mapping; không dùng hồ sơ thật.

Đọc trước:

| Nhóm | Dữ liệu phải biết |
|---|---|
| LOA/return | Time type, reasons, date semantics, workflow và source |
| Termination | Action, dates/status, future-record behavior, rights |
| Payroll | Result types, khoản được duyệt, retro/off-cycle và posting |
| Finance | Account/cost center, advance/payable và clearing nếu có |
| Rehire | Old/new policy, match configuration và defaults |
| Integration | Time slices, keys, retry và target validation |
| Access | Chính sách theo LOA/terminated/rehired và ứng dụng cần thử |

Không tạo một số tiền final payroll từ tên event reason. Các số tính được dùng đúng từ bảng đầu vào ca.

### 13.2. Kiểm LOA và Return to Work

1. Khởi tạo LOA-09 qua kênh đã thiết kế, với expected return 16/09.
2. Kiểm approval và trạng thái tại 31/08, 01/09.
3. Duy trì actual return 21/09 qua luồng phù hợp.
4. Đọc lại absence cuối 01–20/09 và Job Information.
5. Kiểm các ngày 16/09, 20/09 và 21/09.
6. Kiểm target đã nhận và không tạo employment mới.
7. Kiểm quyền theo chính sách, không suy từ status.

Không áp dụng kết quả payroll tháng 9 vào final payroll tháng 11 của ca vì không có dữ kiện lương tháng 9.

### 13.3. Kiểm termination và final payroll

1. Đọc đúng E-009-1, các future records và payroll/time còn mở.
2. Khởi tạo TER-09 với ngày cuối 30/11, workflow được duyệt 20/11.
3. Kiểm trạng thái theo ngày 30/11 và 01/12.
4. Kiểm recurring pay, time account/16 giờ payout và các follow-up theo cấu hình.
5. Tính FIN-09 từ bốn khoản: 6,00 + 0,60 + 0,80 + 2,00 = 9,40.
6. Kiểm ADV-09 1,20 và cấn trừ, còn phải trả 8,20.
7. Kiểm posting document CC-A và payable.
8. Kiểm PAY-FIN-09 chỉ một dòng đúng phạm vi.
9. Đối chiếu BK-FIN-09 8,20 trước khi kết luận đã trả.
10. Thử quyền của employment cũ sau termination theo chính sách.

### 13.4. Kiểm khoản đến muộn

1. Đọc OT-LATE-09, ngày gốc 25/11, E-009-1/CC-A.
2. Kiểm phê duyệt và kết quả gốc FIN-09 vẫn được giữ.
3. Kiểm delta 0,15 và JL-ADJ-09 kỳ tháng 12.
4. Kiểm payment/bank 0,15 và payable cuối 0.
5. Phát lại cùng request/message và xác minh không tăng chi phí hoặc tiền chi.
6. Không rehire hoặc bật quyền công việc cũ chỉ để trả khoản này.

### 13.5. Kiểm rehire và lịch sử

1. Xác minh match P-009 và tình trạng terminated tại ngày rehire.
2. Chọn new employment theo nhánh chính.
3. Kiểm date 10/01, B/CC-B và dữ liệu job/pay được duyệt.
4. Kiểm E-009-1 không bị đổi thành employment mới.
5. Kiểm 09/01 chưa áp dụng mới và 10/01 đúng trạng thái mới.
6. Kiểm final components/16 giờ đã payout không tự trả lại.
7. Kiểm lịch sử người/employment, report rights và quyền giao dịch B.
8. Retry REH-09 không tạo thêm E-009-3 do phát lại.
9. Trên bản sao riêng, thử old employment và so behavior các fields/report.

### 13.6. Kết luận từng lớp

| Lớp | Có thể kết luận khi |
|---|---|
| LOA/return khớp | Employee Time, Job Information và dates theo actual đã nhất quán |
| Termination khớp | Đúng employment/dates/status và follow-up được kiểm |
| Final payroll khớp | Input, result và delta đúng phê duyệt, không trùng |
| Posting khớp | Chi phí/cost center/payable có chứng từ ghi thật |
| Payment khớp | Có bank evidence và số dư được giải thích |
| Rehire khớp | Đúng person, old/new employment, date và dữ liệu mới |
| Lịch sử/quyền khớp | Người được phép truy được, người không được phép bị từ chối |

Không dùng một dòng “employee lifecycle completed” để thay toàn bộ các kết luận này nếu còn lớp chưa có bằng chứng.

## 14. Ma trận kiểm thử

| Mã | Tình huống | Kết quả cần kiểm | Bằng chứng |
|---|---|---|---|
| L01 | LOA bắt đầu 01/09 | Employment tiếp tục, trạng thái nghỉ đúng | Employee Time/Job history |
| L02 | Expected 16/09, actual 21/09 | 16–20/09 vẫn nghỉ theo kết quả cuối | Dates và approval |
| L03 | Chỉ sửa Job Information để đổi LOA | Phát hiện sai nguồn/không nhất quán | Employee Time đối chiếu |
| L04 | Return 21/09 | Cùng E-009-1, không employment mới | Keys/readback |
| L05 | Import absence không qua workflow dự kiến | Không coi Approved kỹ thuật là phê duyệt người | Channel/log/request |
| T01 | TER-09 duyệt 20/11 | Không kết thúc sớm từ ngày duyệt | As-of read |
| T02 | Biên 30/11–01/12 | Ngày cuối và status mới đúng semantics | Employment/Job/target |
| T03 | Chỉ đặt user Inactive | Không coi là termination đủ điều kiện rehire | Employment status/history |
| T04 | Có future record sau termination | Được xử lý đúng policy/config, đích khớp | Danh sách trước/sau |
| P01 | Final input đầy đủ | Gross 9,40; advance 1,20; net 8,20 | Result và phép tính |
| P02 | Payout 16 giờ | Đúng 0,80, không payout hoặc carry lại trùng | Time/payroll link |
| P03 | File đã nhận nhưng chưa bank success | Chưa công nhận tất toán | Payable và bank status |
| P04 | Bank 03/12 | Payable cũ 0 theo ca | BK-FIN-09/readback |
| P05 | OT 25/11 bổ sung 07/12 | 0,15 về E-009-1/CC-A, posting tháng 12 | Time/result/JL |
| P06 | Retry OT/bank message | Không cost/payment thứ hai | Counts/totals |
| R01 | Rehire new employment 10/01 | Cùng P-009, E-009-2 mới, cũ vẫn terminated | Match và keys |
| R02 | Rehire current fields khác cũ | Không tự copy khoản final/quyền cũ | Defaults/role tests |
| R03 | Bỏ qua match để tạo person mới | Phát hiện duplicate không đúng thiết kế | Identity mapping |
| R04 | Retry REH-09 | Không tạo employment mới thêm | Business ID/readback |
| R05 | Old employment trên bản sao | Giữ khóa theo behavior, kiểm reset dates/report | Lịch sử trước/sau |
| A01 | Quyền sau termination/rehire | Đúng phạm vi A cũ/B mới và lịch sử | Tài khoản vai trò, phiên mới |

## 15. Chẩn đoán sai lệch

| Dấu hiệu | Kiểm trước | Hướng xử lý có căn cứ |
|---|---|---|
| Status Active trước actual return | Expected date hoặc Job record cũ chưa được xử lý | Đối chiếu nguồn LOA và target |
| Employee Time còn nghỉ nhưng Job đã Active | Sửa trực tiếp một lớp hoặc lỗi tích hợp | Sửa theo source workflow, không chắp dữ liệu |
| Người LOA bị coi là đã thôi việc | Nhầm status nghỉ với employment termination | Kiểm event/action và employment |
| Không rehire được user Inactive | Employment chưa terminate hoặc ngày/permission không phù hợp | Dùng đúng nghiệp vụ, không đổi cờ để lách |
| Final gross khác tổng input | Thiếu payout/OT, duplicate hoặc mapping wage type | Drill-down từng component |
| Net khác tiền chi | Có advance/receivable hoặc payment partial/reject | Cầu nối gross → net → bank |
| Tạo file nhưng payable còn mở | Chưa có payment/bank posting theo thiết kế | Kiểm clearing và statement |
| Delta sau termination về CC-B | Dùng current assignment của rehire | Đọc employment/ngày công gốc |
| Payout phép xuất hiện kỳ mới | Copy one-time component hoặc balance cũ | Kiểm defaults và time account mapping |
| Rehire tạo hai persons | Ignore match hoặc key mapping sai | Xác minh identity, xử lý theo quy trình |
| Lịch sử termination không hiện trong report cũ | Current termination fields reset trên old-employment rehire | Chọn nguồn lịch sử đúng |
| Employment mới không thấy job/pay cũ | Có thể đúng behavior new employment | Nhập/duyệt dữ liệu mới, kiểm quyền lịch sử riêng |
| Role A cũ quay lại sau rehire | Group/default/identity mapping khôi phục quá rộng | Thu hồi nguồn cấp và test lại |
| Future record tái kích hoạt dữ liệu cũ | Record sau termination chưa xử lý hoặc đích giữ snapshot | Kiểm source/target timeline |
| Retry tạo thêm khoản chi | Chống trùng chỉ ở một tầng | Nối request/result/posting/payment IDs |

Một dấu hiệu có thể có nhiều nguyên nhân. Ví dụ không thấy balance phép không tự nghĩa là phép bằng 0; có thể thiếu quyền hoặc chưa có account. Kiểm quyền và dữ liệu trước khi tính payout.

## 16. Bài tập độc lập LC-09B

Không cộng số của bài tập này vào LC-09. Tất cả số liệu là giả lập, bỏ thuế/bảo hiểm/ngoại tệ và không tính thêm lương kỳ tuyển lại.

### 16.1. Dữ kiện

Person P-B, employment cũ E-B1, company C090, CC-X.

- LOA bắt đầu 01/05/2026.
- Expected return 11/05, actual return 14/05 đã được duyệt.
- Khoảng nghỉ cuối là 01–13/05; employment không chấm dứt vì LOA.
- Termination đã duyệt 15/06; ngày cuối employment 30/06, trạng thái sau termination từ 01/07.
- Final payroll FIN-B gồm lương 5,00 triệu, OT 0,40, payout 10 giờ × 0,05 = 0,50 và khoản một lần đã duyệt 1,10.
- Tạm ứng trước đó ADV-B là 0,75 triệu, được cấn trừ toàn bộ.
- Opening payable/advance bằng 0 trước ADV-B; không có số dư khác.
- Final posting 30/06, bank trả net ngày 03/07.
- Sau đó phát hiện 3 giờ OT ngày 28/06 bị thiếu, rate thử 0,08 triệu/giờ.
- Delta được duyệt/ghi sổ 06/07, bank trả 07/07; final original được giữ.
- Rehire ngày 01/09 cùng person theo nhánh new employment E-B2, CC-Y; không tính payroll mới.
- Payout 10 giờ đã xử lý một lần; không có carry quyền dùng lại trong bài.

### 16.2. Yêu cầu

1. Nêu trạng thái vào 10/05, 11/05, 13/05 và 14/05 sau cập nhật actual return.
2. Vì sao return 14/05 không dùng rehire?
3. Nêu trạng thái ngày 30/06 và 01/07; phân biệt ngày duyệt 15/06.
4. Tính gross final, advance offset, net và payable sau bank.
5. Tính delta OT và xác định employment/cost center.
6. Tính tổng chi phí, tổng hai khoản trả lương và tổng tiền ra gồm tạm ứng.
7. Lập báo cáo chi phí theo kỳ posting tháng 6/7 và theo nguồn công việc gốc.
8. Nêu dữ liệu phải giữ khi tạo E-B2 và dữ liệu không tự copy lại.
9. Một người đề nghị tạo person P-B-NEW để tránh thấy hồ sơ cũ. Điểm nào cần bác/kiểm?
10. Nếu kiểm old-employment rehire trên bản sao, report termination cũ dựa vào current fields có rủi ro gì?
11. Tệp final được bank reject; có được tạo thêm expense bằng net để gửi chi lại không?
12. Replay FIN-B, delta và bank notification cần không làm tăng các đại lượng nào?

## 17. Đáp án tự đối chiếu

### 17.1. Ngày và trạng thái

Sau cập nhật actual return, 10/05, 11/05 và 13/05 vẫn thuộc LOA; từ 14/05 trở lại trên cùng E-B1. Expected 11/05 không thay actual 14/05.

Return kết thúc một khoảng nghỉ trong employment đang tiếp tục. Rehire dành cho quan hệ đã terminate theo nghiệp vụ, không dùng cho trường hợp này.

Ngày 30/06 là ngày cuối E-B1; từ 01/07 là trạng thái sau termination. Duyệt 15/06 không làm employment kết thúc sớm từ 15/06.

### 17.2. Tiền final và delta

~~~text
Gross final = 5,00 + 0,40 + 0,50 + 1,10 = 7,00 triệu
Cấn advance = 0,75
Net final = 7,00 - 0,75 = 6,25

Sau cấn:
  Advance = 0
  Payable = 6,25

Sau bank 03/07:
  Payable = 0
~~~

Delta OT:

~~~text
3 × 0,08 = 0,24 triệu
Ngày gốc 28/06 → E-B1 / CC-X
Posting 06/07 → kỳ tháng 7
Không đưa sang E-B2 / CC-Y
Không sửa trực tiếp FIN-B đã khóa
~~~

Sau bank 07/07, payable delta về 0.

### 17.3. Tổng và hai cách nhìn

~~~text
Tổng chi phí = 7,00 + 0,24 = 7,24
Hai khoản trả lương = 6,25 + 0,24 = 6,49
Tiền ra gồm advance = 0,75 + 6,25 + 0,24 = 7,24
~~~

Theo posting period: tháng 6 là 7,00, tháng 7 là 0,24. Theo công việc/nguồn của các khoản trong đề, tổng 7,24 thuộc E-B1/CC-X và kỳ công việc đã nêu; không thêm payroll tháng rehire.

Hai cách nhìn cùng tổng nhưng không cộng chúng thành hai lần chi phí.

### 17.4. Tuyển lại, lịch sử và retry

E-B2 là employment mới của cùng person P-B; giữ mapping đến E-B1 và các chứng từ lịch sử theo quyền. Không copy lại 10 giờ đã payout, final one-time components, deductions đã kết thúc hoặc roles cũ không phù hợp.

Không tạo person mới chỉ để tránh lịch sử của cùng người; cần match và phân quyền đúng. Tách employment/privacy không đồng nghĩa chia một người thành hai identities nghiệp vụ độc lập.

Trên old-employment rehire, termination-related current fields có thể reset theo behavior sản phẩm; report phải dùng nguồn lịch sử phù hợp và kiểm trước/sau.

Payment reject không tạo chi phí lương mới. Sửa payment issue và xử lý lại theo trạng thái/reference; không nhập expense 6,25 để làm “có số chi lại”.

Replay không tăng person/employment do retry, payout, payroll expense, payable mới, payment lines hoặc bank posting ròng. Có thể có log kỹ thuật ghi lần nhận lại, nhưng không có tác động nghiệp vụ thứ hai.

## 18. Mẫu hồ sơ bàn giao

~~~text
Phạm vi:
  Product/release, Time Off, payroll và accounting target
  Person / employment / user / logon mapping
  Các nhánh kiểm độc lập và số tiền loại trừ

LOA/return:
  Request, time type và approval
  Start, expected return, actual return, absence end
  Employee Time ↔ Job Information references
  Status theo ngày và target readback
  Payroll/time account impact đã kiểm

Termination:
  Employment bị kết thúc
  Termination date / status-effective date / last working day semantics
  Reason, approval và future records
  Time/payroll/position/relationship follow-up
  Quyền bị thu hồi hoặc được giữ có phạm vi

Final payment:
  Input components và payout balance
  Original result, delta và các kỳ
  Gross - offset = net
  Posting documents/cost center
  Payment reference, bank proof và số dư
  Retry không trùng

Rehire:
  Match person và lựa chọn old/new employment
  Ngày hiệu lực, company, manager, position, cost center
  Defaults và các khoản không được copy
  Lịch sử còn truy được theo quyền
  Quyền mới và quyền cũ bị từ chối
  Count persons/employments đúng định nghĩa

Kết luận:
  Lớp đã khớp, lớp còn ngoại lệ
  Người xác nhận, bằng chứng và thời điểm
~~~

Một vòng đời nhân sự được kiểm chứng khi lịch sử còn giải thích được sau mọi thay đổi: nghỉ dài hạn không bị biến thành thôi việc, khoản lương cũ không bị chuyển sang employment mới, và tuyển lại không tạo quyền hoặc khoản chi trùng. Trạng thái nhân sự, chứng từ chi phí và kết quả thanh toán cần được nối bằng khóa và mốc thời gian rõ ràng.
