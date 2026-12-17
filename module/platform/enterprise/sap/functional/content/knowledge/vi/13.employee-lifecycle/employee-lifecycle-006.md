# Xử lý thay đổi hồi tố, thay đổi tương lai và nhiều sự kiện nhân sự có cùng ngày hiệu lực

Một thay đổi nhân sự được nhập hôm nay có thể có hiệu lực trong quá khứ hoặc tương lai. Hai sự kiện có cùng ngày hiệu lực có thể là hai thay đổi hợp lệ, nhưng cũng có thể chỉ là một thông điệp được phát lại. Nếu xử lý bằng cách luôn lấy bản ghi sửa gần nhất, nhân viên có thể bị gán sai đơn vị, tính chi phí sai trung tâm hoặc mất lịch sử.

Bài học tập trung vào cách xác định **đúng mốc thời gian, đúng bản ghi và đúng thứ tự sự kiện**, rồi kiểm ảnh hưởng đến dữ liệu đích và chứng từ chi phí. Tình huống chính là HR-07: điều chuyển giữa tháng, sau đó bổ sung tiền làm thêm của giai đoạn trước điều chuyển.

## 1. Phạm vi và kết quả cần đạt

### 1.1. Sản phẩm và ranh giới

Phần mô hình effective-dated records, Job Information, sequence và multiple changes per day — MCPD trong bài thuộc **SAP SuccessFactors Employee Central — EC**. Tên trường, UI, behavior import/API và centralized services cần được kiểm theo entity và release.

Không mặc định các infotype của SAP ERP HCM, các đối tượng MDF hoặc dữ liệu payroll đều có cùng khóa và cùng cơ chế MCPD. Khi EC tích hợp với payroll hoặc S/4HANA, cần xác định dữ liệu đích nhận time slices, trạng thái theo kỳ hay các sự kiện riêng.

Các mã bổ sung như JX-07 và FUT-07 trong nhánh minh họa chỉ dùng trên bản sao kiểm thử. Chúng không phải chứng từ gốc HR-07 và không tạo thêm lương trong các tổng tiền của bài.

### 1.2. Người học cần làm được

- Phân biệt effective date, ngày làm việc, ngày phê duyệt, timestamp sửa và kỳ ghi sổ.
- Chọn insert, correction hoặc xử lý hồi tố theo bản chất thay đổi.
- Kiểm thay đổi tương lai trước và sau ngày bắt đầu áp dụng.
- Đọc nhiều record cùng ngày bằng sequence, không cộng chúng như nhiều người.
- Phân biệt sự kiện mới, correction và retry giống hệt.
- Kiểm ảnh hưởng lan sang record tương lai trước khi kết luận một thay đổi quá khứ đã xong.
- Nối phân công lịch sử đến chi phí gốc và phần chênh hồi tố.
- Lập bằng chứng trước/sau cho nguồn, tích hợp và báo cáo.

## 2. Dữ kiện HR-07 được sử dụng

Công ty giả lập NS01, giờ Việt Nam, tiền VND. Các mức tiền và lịch công chỉ dùng kiểm thử; bỏ qua thuế, bảo hiểm và khoản ngoài đề. Không dùng hồ sơ hay tài khoản thật.

NV-07 vào làm **01/07/2026**, quyết định TD-07, mã đăng nhập U-07. DC-07 được duyệt **13/07/2026**, có hiệu lực từ **00:00 ngày 16/07/2026**.

| Phân công nghiệp vụ | Từ ngày | Đến hết ngày trong phạm vi bài | Đơn vị | Cost center | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07/2026 | 15/07/2026 | A | CC-A | QL-A |
| NV-07/B | 16/07/2026 | 31/08/2026 | B | CC-B | QL-B |

Đây là một nhân viên với hai bản ghi phân công. Hai khoảng nghiệp vụ không được hở hoặc chồng nhau. Phát lại TD-07 hoặc DC-07 cùng mã/nội dung không tạo nhân viên thứ hai.

Trong nhánh lỗi, hệ thống đích chưa có CC-B: ghi MAP-07 và chặn chốt lương NV-07, không chuyển toàn tháng sang CC-A. Sau đồng bộ CC-B và gửi bù DC-07, phải đối chiếu hai khoảng ngày; chỉ bỏ chặn sau HR và kế toán ký.

L-07 đã khóa ngày 31/07 có chi phí 9.700.000 đồng. Ngày 05/08 phát hiện OT-07 gồm 2 giờ làm thêm ngày **14/07**; HR duyệt bổ sung ngày 06/08. RET-07 ghi chênh **150.000 đồng** trong tháng 8 về **CC-A**, giữ nguyên L-07.

Nhánh TV-07 chấm dứt từ 00:00 ngày 01/09 chỉ thử riêng trên bản sao, không tính thêm lương. Các nhánh quyền hoặc báo cáo khác chỉ được nhắc khi cần kiểm hệ quả của mốc thời gian; không cộng chúng vào chi phí thử.

## 3. Xây dựng trục thời gian trước khi chọn thao tác

### 3.1. Các mốc trả lời những câu hỏi khác nhau

| Mốc | Câu hỏi | Ví dụ HR-07 |
|---|---|---|
| Ngày hiệu lực | Từ ngày nào dữ liệu nhân sự áp dụng? | DC-07 từ 16/07 |
| Ngày làm việc gốc | Công việc/giờ công phát sinh lúc nào? | OT-07 ngày 14/07 |
| Ngày gửi/nhập | Người dùng hoặc integration gửi yêu cầu lúc nào? | Có thể trước hoặc sau effective date |
| Ngày phê duyệt | Khi nào người có trách nhiệm chấp thuận? | DC-07 duyệt 13/07; OT bổ sung duyệt 06/08 |
| Created/last-modified timestamp | Bản ghi được tạo/sửa lúc nào để audit/delta? | Không dùng thay ngày hiệu lực |
| Ngày/kỳ ghi sổ | Chi phí hoặc delta được ghi vào kỳ nào? | JL-RET-07 ngày 06/08 |
| Ngày thanh toán | Khi nào nghĩa vụ tiền được thanh toán? | BK-RET-07 ngày 07/08 |

Một record được sửa ngày 06/08 có thể mô tả một công việc ngày 14/07. Một record được duyệt 13/07 có thể chỉ áp dụng từ 16/07. Không sắp xếp bằng timestamp rồi coi dòng cuối là phân công đúng cho mọi ngày.

### 3.2. Hai trục cần giữ khi đọc lịch sử

Trục hiệu lực trả lời “nhân viên thuộc đâu vào ngày D”. Trục thao tác trả lời “đến thời điểm T, hệ thống đã biết và ghi nhận điều gì”.

~~~text
DC-07:
  Đã duyệt: 13/07
  Có hiệu lực: 16/07

OT-07:
  Làm việc gốc: 14/07
  Xác nhận thiếu: 05/08
  Duyệt bổ sung và ghi chênh: 06/08
~~~

Khi giải thích một báo cáo đã phát hành trước khi biết OT-07, cần giữ cả bản chốt và phần bổ sung sau đó. Không xóa dấu vết bản chốt chỉ để mọi báo cáo luôn hiển thị một số mới.

### 3.3. Ngày và timestamp không đồng nhất

Job Information quản lý effective date và có thể nhiều sequence trong cùng ngày. Sequence không phải số giờ trong ngày. Việc HR-07 quy định hiệu lực từ 00:00 giờ Việt Nam là ranh giới nghiệp vụ; cần map đúng cách sản phẩm và integration biểu diễn ngày, không tự dịch ngày sang hôm trước do chuyển timezone của timestamp.

Đối với payload sử dụng kiểu datetime, kiểm encoding và semantics của trường theo metadata. Một effective-date field không được xử lý tùy tiện như timestamp audit có múi giờ.

SAP mô tả các khái niệm date handling trong [Date Handling for Employee Central Entities](https://help.sap.com/docs/SAP_SUCCESSFACTORS_PLATFORM/d599f15995d348a1b45ba5603e2aba9b/6853fe11d20740a180cfb355895a6ae8.html).

## 4. Đọc trạng thái theo ngày và đọc lịch sử là hai việc khác nhau

### 4.1. Trạng thái có hiệu lực vào một ngày

Với HR-07, kết quả chuẩn hóa theo ngày phải là:

| Ngày đọc | Assignment áp dụng | Cost center |
|---|---|---|
| 01/07 | A | CC-A |
| 14/07 | A | CC-A |
| 15/07 | A | CC-A |
| 16/07 | B | CC-B |
| 21/07 | B | CC-B |
| 31/07 | B | CC-B |

Một truy vấn current-date ở tháng 8 không đủ trả lời ngày 14/07. Cần đọc as-of hoặc history trong phạm vi ngày gốc.

### 4.2. Lịch sử gồm nhiều dòng không làm tăng số người

Một nhân viên có thể có nhiều:

- Record hiệu lực khác ngày.
- Sequence cùng ngày ở entity hỗ trợ.
- Workflow requests.
- Messages tích hợp.
- Dòng chi phí của các kỳ hoặc cost center khác nhau.

Đó không phải từng ấy người. Headcount phải dùng định danh người/employment theo định nghĩa đã thống nhất và ngày chốt phù hợp, không đếm thẳng số dòng Job Information.

Cũng không cộng tất cả giá trị trong từng trạng thái lịch sử để thành chi phí. Ví dụ trạng thái bảng lương cũ và bảng kết quả tính lại để so chênh không phải hai khoản lương độc lập được trả đầy đủ.

### 4.3. Biên ngày không hở/chồng trong góc nhìn phân công

Với khoảng ngày inclusive:

~~~text
A: đến hết 15/07
B: bắt đầu 16/07
~~~

Có đúng một phân công nghiệp vụ áp dụng mỗi ngày trong phạm vi. Không kéo end của A sang 16/07 đồng thời để B bắt đầu 16/07 trong một bảng phân công không có cơ chế sequence.

Tuy nhiên raw MCPD records có thể cùng start date theo thiết kế. Phải chuẩn hóa trạng thái ngày theo semantics MCPD rồi mới kiểm hai khoảng phân công. Không coi mọi cặp raw records cùng ngày là lỗi overlap.

Bảng phân công HR-07 chỉ giới hạn đến 31/08. Nếu entity kỹ thuật dùng high date cho record cuối, dùng đúng phạm vi truy vấn để đối chiếu; không suy một người đã nghỉ chỉ vì bản trích dừng 31/08. TV-07 là nhánh riêng cần action/status tương ứng.

## 5. Chọn insert, correction hay hồi tố

### 5.1. Bảng quyết định thao tác

| Bản chất yêu cầu | Hướng xử lý cần xem xét | Dấu vết phải giữ |
|---|---|---|
| Có quyết định mới từ một ngày mới | Insert record hiệu lực mới qua luồng được phép | Record cũ và mới, reason, approval |
| Dữ liệu trên một record đã sai ngay từ lúc ghi | Correction có kiểm soát | Giá trị trước/sau và lý do sửa |
| Thiếu một sự kiện nghiệp vụ có hiệu lực quá khứ | Backdated insert/quy trình được phép | Ngày gốc, phạm vi ảnh hưởng và phê duyệt |
| Thiếu công/lương của quá khứ nhưng assignment đã đúng | Quy trình time/payroll retro | Phiếu gốc, delta và chứng từ |
| Nhận lại cùng quyết định đã xử lý | Retry không tạo tác động trùng | Request ID, record đã map và kết quả cũ |
| Có sự kiện thứ hai hợp lệ cùng ngày | MCPD nếu entity hỗ trợ, hoặc thiết kế riêng | Thứ tự và trạng thái tổng hợp đúng |

Không dùng “hồi tố” để gọi mọi correction. Không tạo một thay đổi nhân sự mới nếu chỉ đang bổ sung dữ liệu công bị thiếu.

### 5.2. DC-07 là thay đổi mới có hiệu lực 16/07

Thao tác phải giữ A/CC-A trước 16/07 và B/CC-B từ 16/07. Sửa record 01/07 thành B bằng correction sẽ làm sai phần A từ đầu tháng.

DC-07 được duyệt sớm là future-dated so với ngày duyệt, dù khi người học mở tenant sau tháng 7 thì nó đã là lịch sử. Phân loại cần dựa trên thời điểm phát sinh/xử lý trong tình huống, không thay mọi ngày bằng Today.

### 5.3. OT-07 là thiếu công quá khứ, không phải điều chuyển lùi

Ngày 14/07 đã có assignment A/CC-A hợp lệ. Việc phát hiện 2 giờ OT vào tháng 8 không cần tạo một record Job Information quay về A ngày 14/07 nếu lịch sử assignment hiện có đã đúng.

Cần sửa/bổ sung dữ liệu time theo luồng được phép, tính delta và đọc assignment ngày gốc. Master hiện tại sau 16/07 vẫn là B. Đây là ví dụ rõ để tách hồi tố giao dịch khỏi sửa lịch sử tổ chức.

### 5.4. Previous value phụ thuộc loại thao tác

Với model object, previous value của insert effective-dated record có thể lấy record hiệu lực trước theo date + sequence; correction có thể so với chính record đang sửa. Không luôn là “record hiện tại hôm nay”.

SAP mô tả sự khác biệt này tại [Common Problems for Business Rules in Employee Central](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/b14dd15ca58f43e0856184a740a4b212/0222e43acab040e7bec3bededa62371d.html?locale=en-US&state=PRODUCTION&version=2611).

Trước khi thiết kế rule phát hiện A → B hoặc kiểm dữ liệu đã đổi chưa, thử cả insert và correction với cùng entity. Nếu previous value sai giả định, reason/workflow được chọn cũng có thể sai.

## 6. Xử lý thay đổi tương lai từ lúc duyệt đến lúc có hiệu lực

### 6.1. Trước ngày 16/07

Sau khi DC-07 được duyệt ngày 13/07:

- Dữ liệu future-dated B có thể đã được lưu đúng theo luồng.
- Khi đọc as of 15/07, assignment vẫn A/CC-A.
- Quyền xem/chỉnh future records phải theo RBP.
- Payroll/integration cần biết dữ liệu tương lai để chuẩn bị, nhưng không áp B cho phần công trước 16/07.
- Mapping/master đích cần sẵn sàng theo mốc vận hành được thiết kế.

Một workflow approved không có nghĩa mọi consumer đã sẵn sàng. Cần tách trạng thái phê duyệt, trạng thái hiệu lực và trạng thái truyền nhận.

### 6.2. Tại mốc có hiệu lực

Bài yêu cầu B/CC-B áp dụng từ 16/07. Cần kiểm:

| Nơi kiểm | Kết quả cần có |
|---|---|
| EC as-of read | B/CC-B đúng từ 16/07 |
| Target assignment | Nhận đúng khoảng hiệu lực |
| Công ngày 15/07 | Thuộc A |
| Công ngày 16/07 trở đi trong phạm vi | Thuộc B |
| Quyền ứng dụng liên quan | Được cập nhật theo quy trình thực tế |
| Ngoại lệ | Không có lỗi chưa giải quyết bị che bằng fallback |

Không suy một onSave rule sẽ tự chạy lại trên mọi hệ thống đúng 00:00. Save, replication, event publishing và job kích hoạt ngày hiệu lực là những cơ chế khác nhau.

SAP mô tả việc dùng cấu hình và Off-Cycle Event batch để phát Intelligent Services khi ngày tương lai trở thành hiện tại tại [Publishing Effective-Dated Employee Central Events](https://help.sap.com/doc/e3eafa2654d84564a039e8bcb6218ea0/2611/en-US/SF_IS_SettingUp_Impl.pdf#page=104). Tùy kiến trúc, không phải mọi consumer đều dùng cơ chế này.

### 6.3. Nếu phê duyệt sau ngày hiệu lực đã đề xuất

Đây là câu hỏi thiết kế, không phải dữ kiện của DC-07 gốc. Cần quyết định có cho phép duyệt backdated, yêu cầu gửi lại hay chọn ngày hiệu lực mới qua quy trình.

Không tự đổi effective date sang ngày approve mà bỏ dấu vết. Nếu chấp nhận backdated, phải phân tích công/lương, assignment đích và các record tương lai đã có. Nếu từ chối, giữ lý do và yêu cầu nghiệp vụ thay thế được phê duyệt.

## 7. Nhiều sự kiện cùng ngày: đọc đúng MCPD và sequence

### 7.1. Entity có hỗ trợ nhiều thay đổi trong ngày không?

Không phải mọi effective-dated entity đều cho nhiều record cùng ngày. Trước khi tạo hai sự kiện cùng ngày, kiểm metadata/entity và business keys.

Với EmpJob, SAP mô tả khóa **userId + startDate + seqNumber** và hỗ trợ MCPD. Có thể dùng effectiveLatestChange để lấy trạng thái cuối có hiệu lực của mỗi ngày trong date-range query. Xem [EmpJob — SAP SuccessFactors OData V2 API Reference](https://help.sap.com/docs/successfactors-platform/sap-successfactors-api-reference-guide-odata-v2/empjob).

Đối với MDF, kiểu None, Basic, MCPD hoặc From Parent là thuộc tính định nghĩa object; không suy chúng từ tên object. SAP phân biệt effective dating với audit history tại [Basic Configurations in Object Definition](https://help.sap.com/docs/SAP_SUCCESSFACTORS_PLATFORM/e4a4ce68589841709a8202928c23803a/3e865d9127704717b357b88ef5496464.html).

Nếu entity không hỗ trợ MCPD, không thêm một trường sequence tự tạo rồi cho rằng nền tảng sẽ xử lý như EmpJob. Cần mô hình hoặc quy trình phù hợp với khả năng entity đó.

### 7.2. Sequence là thứ tự trạng thái, không phải giờ thực tế

Trong cùng một ngày hiệu lực, sequence giúp phân biệt và sắp các record của entity hỗ trợ. Nó không tự biểu thị “buổi sáng ở A, buổi chiều ở B”.

Nếu doanh nghiệp cần phân chia theo giờ trong ngày, phải có dữ liệu thời gian và giải pháp xử lý theo giờ phù hợp. Chỉ có hai sequence ngày 16/07 không đủ tính số giờ tại mỗi đơn vị.

Đừng đặt seqNumber = 810 để biểu thị 08:10, hoặc lấy timestamp nhận message làm thứ tự nghiệp vụ duy nhất. Sự kiện được gửi muộn có thể có thứ tự nghiệp vụ trước một sự kiện đã gửi.

### 7.3. Nhánh thử cùng ngày trên bản sao HR-07

Nhánh sau dùng để học MCPD, không thay đổi lương hoặc dữ kiện chính. Giả định tenant có trường chức danh trong Job Information phù hợp:

- DC-07 vẫn là điều chuyển A/CC-A → B/CC-B từ 16/07.
- Thêm yêu cầu minh họa **JX-07** có cùng ngày hiệu lực 16/07, đổi chức danh từ “Chuyên viên” sang “Điều phối”.
- JX-07 không đổi công ty, cost center, người duyệt công, giờ hoặc giá lương.
- Hai sự kiện đã được phê duyệt theo luồng được thiết kế.
- Có một employment của NV-07; userId kỹ thuật đã được map, không mặc định luôn bằng mã đăng nhập.

Trạng thái trước 16/07:

| Ngày bắt đầu | Đơn vị | Cost center | Chức danh |
|---|---|---|---|
| 01/07 | A | CC-A | Chuyên viên |

Một kết quả kỹ thuật minh họa sau hai sự kiện:

| Ngày bắt đầu | Sequence minh họa | Sự kiện | Đơn vị | Cost center | Chức danh |
|---|---:|---|---|---|---|
| 16/07 | 1 | DC-07 | B | CC-B | Chuyên viên |
| 16/07 | 2 | JX-07 | B | CC-B | Điều phối |

Các số 1/2 là kết quả mong đợi của nhánh đơn giản; trong tenant đã có record khác, sequence thực có thể khác. Cần đọc lại khóa hệ thống trả về thay vì bắt mọi môi trường có cùng số.

Trạng thái có hiệu lực cuối ngày 16/07 phải giữ **cả hai kết quả**: B/CC-B và chức danh Điều phối. Không được hiểu sequence 2 chỉ cần có chức danh mới mà có thể quay về A/CC-A.

### 7.4. Lỗi stale payload ở sự kiện gửi sau

Giả sử JX-07 được chuẩn bị từ dữ liệu cũ trước khi DC-07 hoàn tất:

| Record gửi sau | Đơn vị trong dữ liệu gửi | Cost center | Chức danh |
|---|---|---|---|
| JX-07 bị sai trạng thái | A | CC-A | Điều phối |

Nếu dữ liệu này làm trạng thái sequence cuối quay về A, kết quả điều chuyển đã bị mất trong góc nhìn có hiệu lực dù lịch sử vẫn có DC-07.

Trước khi lưu/gửi sự kiện thứ hai, cần xác định nó là:

- Delta thay riêng trường được phép.
- Một trạng thái đầy đủ cần được dựng từ kết quả hiện có.
- Một update/correction có ý định thay thế dữ liệu cụ thể.

Semantics của trường bỏ qua, trường rỗng và NO_OVERWRITE phụ thuộc entity/kênh. Không coi chúng đồng nghĩa. Dùng template/metadata và quy trình API thực tế để kiểm cách cập nhật, rồi đọc lại toàn bộ nhóm trường liên quan.

Đích kiểm của nhánh JX-07 là trạng thái cuối B/CC-B/Điều phối. Việc request JX-07 trả HTTP thành công chưa đủ.

### 7.5. Thứ tự phải dựa trên phụ thuộc nghiệp vụ

Trong nhánh này, JX-07 là thay đổi chức danh trên phân công đã điều chuyển, nên thiết kế kiểm thử xử lý nó trên kết quả DC-07. Không để thứ tự message ngẫu nhiên quyết định trạng thái cuối.

Nếu hai yêu cầu thay **cùng một trường** sang hai giá trị khác nhau cùng ngày, cần người có thẩm quyền xác định:

1. Cả hai có hợp lệ và cần giữ hai sự kiện không?
2. Sự kiện nào có kết quả cuối cùng?
3. Một yêu cầu có thay thế/correction yêu cầu kia không?
4. Có cần gửi lại để phê duyệt vì xung đột nội dung không?

Không dùng quy tắc “message đến sau thắng” làm thay quyết định nghiệp vụ. Cũng không tăng sequence để che xung đột chưa được giải quyết.

### 7.6. Thay đổi ở hai entity không dùng chung sequence

Một Job Information record ngày 16/07 và một Compensation Information record ngày 16/07 có vòng đời/khóa riêng. Sequence 2 của entity này không có nghĩa phải ghép với sequence 2 của entity kia.

Khi có thay đổi công việc và lương cùng ngày, cần kiểm tương quan theo nhân viên/employment, ngày hiệu lực, request và nội dung nghiệp vụ. Không join hai bảng chỉ bằng startDate + seqNumber.

HR-07 không đổi đơn giá giờ khi điều chuyển; bài không thêm một record tăng lương vào ca gốc.

## 8. Đọc nhiều record cùng ngày phục vụ các mục đích khác nhau

### 8.1. Ba đầu ra nên được tách

| Đầu ra | Cần giữ gì? | Mục đích |
|---|---|---|
| Lịch sử sự kiện | Các sự kiện hợp lệ và liên kết request/sequence | Audit, giải thích diễn biến |
| Trạng thái theo ngày | Trạng thái cuối áp dụng trong ngày theo semantics entity | Công, phân công và báo cáo as-of |
| Thông điệp cho hệ thống đích | Theo hợp đồng tích hợp của consumer | Đồng bộ đúng trạng thái hoặc xử lý event |

Không lấy một bản trích chỉ có record cuối rồi kết luận sự kiện trước không từng tồn tại. Ngược lại, không gửi mọi raw record như các nhân viên độc lập.

### 8.2. Raw records không phải các khoảng phân công song song

Trong nhánh cùng ngày, hai record 16/07 có thể được lưu cùng start date với sequence khác nhau. Record sequence thấp có thể có endDate bằng startDate trong cách biểu diễn của API. Đây không phải căn cứ trả lương hai phân công trọn ngày.

Với bản đọc trạng thái chuẩn hóa:

~~~text
Đến hết 15/07: A / CC-A / Chuyên viên
Từ 16/07: B / CC-B / Điều phối trong nhánh thử
~~~

Nếu mục tiêu là lịch sử sự kiện, giữ cả DC-07 và JX-07. Nếu mục tiêu là assignment áp dụng trong ngày, chọn trạng thái hiệu lực phù hợp. Hai kiểu báo cáo không có cùng số dòng là điều có thể hợp lệ.

SAP mô tả mối quan hệ giữa events và sequence trong [Event Information — CompoundEmployee API](https://help.sap.com/docs/successfactors-employee-central/employee-central-compound-employee-api/event-information).

### 8.3. Truy vấn phải nêu ngày và mức chi tiết

Đề bài kiểm chứng nên ghi:

~~~text
Đọc trạng thái:
  NV-07/employment tương ứng, as of 15/07
  NV-07/employment tương ứng, as of 16/07

Đọc lịch sử:
  Khoảng 01/07–31/08
  Giữ startDate, endDate, sequence, reason và request link

Đọc trạng thái cuối từng ngày:
  Dùng cơ chế latest-effective được entity/API hỗ trợ
  Không tự chọn bằng MAX(lastModifiedDateTime)
~~~

Khi API không được truyền ngày, có thể mặc định đọc hiện tại theo behavior của endpoint. Vì vậy một truy vấn thành công nhưng không có dữ liệu A không đủ chứng minh lịch sử A đã mất; trước hết kiểm tham số ngày.

Không đưa một câu query của OData sang CompoundEmployee hoặc report UI rồi mặc định semantics giống nhau. Mỗi API có date/delta behavior và mức chi tiết riêng.

### 8.4. Không suy truyền đủ sự kiện từ một payload chỉ có trạng thái cuối

Trong một số mode của CompoundEmployee, dữ liệu business của time slice có thể lấy sequence cao nhất, còn event information được biểu diễn theo cơ chế riêng. Consumer cần hợp đồng rõ: nó cần trạng thái cuối, cần tất cả sự kiện hay cả hai.

Nếu consumer chỉ cần assignment để phân bổ chi phí, nó có thể không lưu một record cho mọi sequence như EC. Tiêu chí nghiệm thu vẫn phải chứng minh trạng thái B/CC-B từ 16/07 và không làm mất lịch sử A cần cho hồi tố.

Nếu consumer phải thực hiện hai side effects khác nhau theo hai event, chỉ đồng bộ final state có thể chưa đủ. Cần kiểm các event segments, trạng thái xử lý và chống trùng theo thiết kế, không tự giả định final-state query cung cấp đầy đủ event log.

## 9. Retry, correction và sự kiện mới cùng ngày

### 9.1. Phân loại trước khi ghi

| Tình huống nhận | Phân loại | Cách xử lý cần thiết kế |
|---|---|---|
| DC-07, cùng mã, ngày, nhân viên và nội dung như lần đã xử lý | Retry | Trả lại/ghi nhận kết quả đã có, không tạo tác động nghiệp vụ mới |
| DC-07 cùng mã nhưng cost center khác | Xung đột hoặc phiên bản thay thế | Chặn/đưa vào quy trình quyết định, không âm thầm coi là retry |
| JX-07 là quyết định khác cùng ngày, nội dung hợp lệ | Sự kiện mới | Giữ quan hệ và thứ tự nghiệp vụ, MCPD nếu entity hỗ trợ |
| Dòng đã lưu đúng yêu cầu nhưng một trường bị nhập sai | Correction | Quyền và audit phù hợp, kiểm tác động liên quan |
| Hai message khác ID nhưng thực ra cùng một quyết định | Duplicate nghiệp vụ | Khóa theo business request, không chỉ message ID |

Một message ID mới không tự tạo ra một sự kiện nhân sự mới. Một sequence mới cũng không chứng minh một quyết định đã được phê duyệt.

### 9.2. Khóa chống trùng và khóa record khác nhau

Hồ sơ mapping nên có:

~~~text
Business request: DC-07
Nhân viên / employment: NV-07 và khóa kỹ thuật đã map
Ngày hiệu lực: 16/07/2026
Phiên bản/nội dung được phê duyệt
Target entity và record keys
Workflow request/result
Outbound/inbound message IDs và trạng thái
Tác động payroll/accounting liên quan nếu có
~~~

Khóa record giúp cập nhật đúng dòng. Khóa business request giúp biết một quyết định đã được xử lý hay chưa. Cần cả hai để tránh replay tạo thêm record và tránh correction ghi nhầm một sequence hợp lệ khác.

Không coi identical record suppression của một import là cơ chế chống trùng toàn quy trình lương/chi trả. Nó không tự ngăn một tệp thanh toán hoặc message ngân hàng bị xử lý hai lần.

### 9.3. Sequence có thể được hệ thống tạo hoặc điều chỉnh

Imports có quy tắc sinh/correct sequence và xử lý identical records. Khi bỏ seq-number, không phải mọi bộ nhiều dòng cùng ngày đều được hệ thống sắp đúng theo ý định; có trường hợp hệ thống không xác định được chuỗi.

SAP mô tả tại [Sequence Number Generation and Correction with Data Imports](https://help.sap.com/docs/successfactors-employee-central/managing-mass-changes-in-employee-central/sequence-number-generation-and-correction-with-data-imports?locale=en-us).

Vì vậy:

- Chuẩn bị thứ tự nghiệp vụ rõ trước khi import.
- Đọc lại khóa/sequence được lưu thực tế.
- Lưu mapping request → record.
- Không dùng số sequence dự kiến trong file làm bằng chứng duy nhất.
- Khi retry, tìm kết quả đã xử lý trước khi quyết định tạo record mới.

Nếu tenant có records cùng ngày đã tồn tại, cần đối chiếu toàn chuỗi thay vì chỉ chèn thêm “số lớn nhất + 1” cho mọi yêu cầu đến.

### 9.4. Identical record suppression không thay việc chọn import mode

SAP mô tả các ví dụ giống nhau/khác nhau trong Incremental Load và Full Purge tại [Use Cases: Identical Record Suppression](https://help.sap.com/docs/successfactors-employee-central/managing-mass-changes-in-employee-central/use-cases-identical-record-suppression?locale=en-US&state=PRODUCTION&version=2605).

Full Purge có thể thay thế tập lịch sử trong phạm vi import. Một dòng giống record cũ bị suppression không có nghĩa các record khác được giữ nguyên nếu mode yêu cầu thay toàn bộ tập.

Không dùng Full Purge để gửi bù riêng DC-07 trừ khi thiết kế và dữ liệu đầy đủ đã được xác định cho mục tiêu thay thế lịch sử. Retry một quyết định không phải lý do để xóa/tải lại toàn bộ timeline.

## 10. Thay đổi hồi tố có thể ảnh hưởng record tương lai

### 10.1. Kiểm cả sau mốc thay đổi

Một insert có hiệu lực quá khứ có thể làm thay đổi các record tương lai qua forward propagation. Không chỉ đọc record vừa tạo rồi kết luận dữ liệu đã đúng.

SAP mô tả forward propagation theo field và quan hệ parent–child; propagation dừng khi gặp giá trị tương lai đã khác theo điều kiện áp dụng. Behavior cũng khác giữa insert và correction, và rules không được chạy lại cho các record chỉ thay đổi do propagation. Xem [Forward Propagation in Job Information](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/forward-propagation-in-job-information).

### 10.2. Ví dụ độc lập về propagation

Ví dụ LAB-PROP dùng nhân viên giả lập NV-X trên bản sao, không phải NV-07 và không tính lương.

Giả định field Location độc lập với nhóm Department/Cost Center trong thiết kế kiểm thử; không có rule hoặc association khác tác động.

Trước thay đổi:

| Ngày hiệu lực | Department | Cost center | Location |
|---|---|---|---|
| 01/06 | D1 | C1 | L1 |
| 01/08, future-dated đã có | D2 | C2 | L1 |

Chèn một thay đổi hiệu lực 01/07:

| Ngày hiệu lực mới | Department | Cost center | Location |
|---|---|---|---|
| 01/07 | D3 | C3 | L2 |

Kỳ vọng cần kiểm theo behavior đã cấu hình:

- Department/cost center của record 01/08 đã là thay đổi riêng D2/C2; không được tự coi sẽ chuyển thành D3/C3.
- Location 01/08 còn L1 như giá trị cũ trước thay đổi; có thể được propagate thành L2 theo logic field độc lập.
- Cần đọc lại record 01/08, không chỉ record 01/07.

Trong tenant có parent–child associations, nhóm trường có thể propagate theo quan hệ thay vì từng field độc lập. Khi đó phải lập kỳ vọng theo association thực tế; không dùng ví dụ đơn giản này để ép kết quả.

### 10.3. Correction có behavior khác insert

Nếu Make Correction sửa một record cũ, không mặc định các record tương lai sẽ đổi giống insert. Nếu không propagate, future record có thể giữ giá trị cần được xem xét riêng.

Một cách kiểm hữu ích:

~~~text
Trước thay đổi:
  lưu timeline và các field liên quan

Sau thay đổi:
  đọc record tác động trực tiếp
  đọc từng record tương lai có liên quan
  kiểm field giữ nguyên/propagate theo kỳ vọng
  kiểm audit và dữ liệu đích
~~~

Không chạy một loạt correction để làm tương lai giống hiện tại nếu chưa xác định thay đổi tương lai nào là quyết định riêng hợp lệ.

### 10.4. Rules không tự chạy trên mọi propagated record

Khi giá trị future record bị đổi do propagation, không giả định validation, ERD hay workflow của record tương lai đã được chạy như một giao dịch mới.

Cần kiểm nhất quán giữa các field phụ thuộc. Ví dụ location hoặc cost center thay đổi có thể ảnh hưởng rule downstream, mapping hoặc receiver ở đích. Phần nào không được cơ chế propagation tự bảo đảm phải có bước kiểm/đối chiếu bổ sung.

Không tạo thêm một workflow tương lai chỉ để chứng minh propagation đã xảy ra. Cần hiểu giao dịch nào tạo request và giao dịch nào chỉ là hệ quả cập nhật dữ liệu.

### 10.5. Pending future requests cũng cần được xem xét

Một yêu cầu tương lai đang chờ duyệt có thể dựa trên dữ liệu cũ. Khi chèn thay đổi quá khứ, cần xác định:

- Request đang pending có bị ảnh hưởng nội dung không?
- Approver cần xem lại dữ liệu nào?
- Có phải hủy/gửi lại hoặc xử lý theo chức năng được hỗ trợ?
- Khi được duyệt, nó có ghi lại trạng thái cũ và làm mất thay đổi mới không?

Không suy behavior của pending workflow từ behavior của effective records đã lưu. Lập test riêng theo release và loại giao dịch.

## 11. Rule, workflow và kênh cập nhật trong xử lý timeline

### 11.1. Luồng self-service và thao tác quản trị khác nhau

Một luồng Take Action có thể derive reason và workflow; History/Make Correction, import và API có điều kiện quyền và workflow khác.

Mục tiêu kiểm là: cùng yêu cầu nghiệp vụ có được xử lý đúng, không phải mọi kênh phải có màn hình hoặc status giống hệt nhau.

| Đường cập nhật | Cần xác minh |
|---|---|
| Self-service | Effective date, previous/proposed values, reason, approver và dữ liệu sau duyệt |
| History insert | Quyền, record/sequence và behavior propagation |
| Correction | Đúng record, audit, phạm vi tương lai và workflow thực tế |
| Import | Mode, business keys, sequence, rules/workflow permissions |
| API | Operation semantics, dates, concurrency và kết quả từng record |
| Time/payroll retro | Khóa kỳ, ngày công gốc, delta và hạch toán |

### 11.2. Nhiều record cùng user trong một import có workflow

Khả năng MCPD không có nghĩa mọi phương án import nhiều dòng cùng user sẽ tạo workflow như mong đợi.

Tài liệu Job Information Imports nêu giới hạn về một record mỗi user khi có workflow, và workflow cho insert khác update/delete trong phạm vi chức năng được mô tả. Xem [Job Information Imports](https://help.sap.com/docs/successfactors-employee-central/managing-mass-changes-in-employee-central/job-information-imports).

Trước khi import DC-07 và JX-07 cùng ngày trong một file, kiểm behavior của release và quy trình approval. Có thể cần xử lý tuần tự bằng các giao dịch được hỗ trợ; không cho rằng một batch chứa hai dòng sẽ tự tạo hai approval đầy đủ.

Không chuyển sang tài khoản có quyền bypass rộng để làm file chạy qua rồi coi việc phê duyệt đã hoàn tất.

### 11.3. Future và retro permissions là điều kiện truy cập, không là phê duyệt

Các quyền xem dữ liệu tương lai, sửa lịch sử và thay đổi retro có phạm vi riêng. Giới hạn earliest retroactive change date còn liên quan pay group/cấu hình.

SAP liệt kê tại [List of Role-Based Permissions](https://help.sap.com/docs/SAP_SUCCESSFACTORS_PLATFORM/dad69084edb947e98ebede671ecd26f0/d77b76e71cf54201a4049906b9d8145a.html?locale=en-US&state=PRODUCTION&version=2611).

Có quyền thao tác không tự đồng nghĩa giao dịch đã được phê duyệt. Có quyền xem lịch sử không tự là quyền sửa hồ sơ hiện tại. Với HR-07, QL-A xác nhận phần OT ngày 14/07 không được cấp lại vai trò quản lý hiện tại sau điều chuyển.

## 12. Tích hợp phải giữ được ngữ nghĩa thời gian

### 12.1. Đích nhận time slices hay trạng thái theo kỳ?

| Mô hình consumer | Điều cần truyền/đối chiếu |
|---|---|
| Lưu effective-dated history | Start/end và trạng thái từng time slice liên quan |
| Chỉ xử lý dữ liệu theo payroll period | Các record liên quan kỳ và thay đổi retro theo hợp đồng |
| Xử lý event để thực hiện side effect | Event ID, ngày hiệu lực, trạng thái và chống trùng |
| Chỉ cần trạng thái hiện tại | Quy tắc cập nhật khi future change đến ngày áp dụng |
| Báo cáo lịch sử | Dữ liệu theo ngày và khả năng giải thích các bản chốt |

Không cắt toàn bộ quá khứ chỉ vì đích cần trạng thái hiện tại cho một màn hình. Payroll retro hoặc báo cáo chi phí có thể cần lịch sử riêng.

### 12.2. Delta theo lần sửa và delta theo kỳ khác nhau

CompoundEmployee có effective-dated và period-based delta transmission cho các nhu cầu consumer khác nhau. Đích cần hiểu time slices hoặc nhận tập liên quan kỳ theo mô hình đã chọn. Xem [Effective-Dated and Period-Based Delta Transmission](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL/5bb9a5b997a843c88e769a105e4af4d4/a091a70daf7b404b83b01d00b212572c.html).

Một future record đã được gửi khi tạo không nhất thiết xuất hiện lại như một “record vừa sửa” đúng ngày hiệu lực. Nếu consumer cần tác động tại ngày hiệu lực, phải có chiến lược scheduling/period evaluation/event phù hợp.

Ngược lại, một record sửa hôm nay có hiệu lực quá khứ có thể cần cập nhật lại phạm vi kỳ cũ. Lọc duy nhất effectiveDate >= ngày đồng bộ trước có thể bỏ sót retro.

### 12.3. MAP-07 và gửi bù không được đổi timeline

Trong HR-07, đích thiếu CC-B khi nhận DC-07. Phải ghi MAP-07, hold lương NV-07, đồng bộ CC-B rồi gửi bù cùng thay đổi đúng từ 16/07.

Không xử lý bằng:

- Đổi startDate thành ngày retry thành công.
- Gán CC-A cho cả tháng.
- Tạo NV-07 thứ hai để giữ B.
- Chỉ gửi trạng thái B hiện tại mà mất assignment A cần tính lịch sử.
- Xóa lỗi cũ rồi coi chưa từng có exception.

Sau retry, đích phải đối chiếu A đến 15/07 và B từ 16/07 trong phạm vi đến 31/08. HR và kế toán ký trước bỏ hold. Cơ chế hold, retry và mapping là thiết kế tích hợp/payroll của tình huống, không tự có chỉ nhờ cấu hình MCPD.

### 12.4. Đối chiếu response ở mức record và nghiệp vụ

Một batch có thể có nhiều record, nhiều response. Không kết luận toàn NV-07 đã hoàn tất chỉ từ HTTP status chung.

Cần lưu:

~~~text
Request/business ID
Employment/employee mapping
Ngày hiệu lực, sequence và nội dung
Operation/mode đã dùng
Response từng record
Trạng thái target application
Kết quả đọc lại timeline
Kết quả downstream: time/payroll/cost
~~~

Nếu retry sau timeout, trước hết kiểm đích đã xử lý lần đầu hay chưa. Timeout của caller không chứng minh server chưa lưu.

## 13. Hồi tố HR-07: từ ngày làm việc đến phần chênh kế toán

### 13.1. Chốt dữ liệu đầu tiên

Lịch thử từ thứ Hai đến thứ Sáu, 8 giờ/ngày. Giờ thường và phép có lương cùng giá 50.000 đồng/giờ. Giờ làm thêm đã duyệt trả trọn 75.000 đồng/giờ, ngoài giờ thường. Ngày 09/07 nghỉ 8 giờ phép; số dư phép từ 16 còn 8 giờ.

Bảng đã duyệt lúc 18:00 ngày 31/07:

| Nguồn công | Cost center | Giờ thường | Phép có lương | OT | Phụ cấp một lần | Chi phí |
|---|---|---:|---:|---:|---:|---:|
| TS-A | CC-A | 80 | 8 | 0 | 0 | 4.400.000 |
| TS-B | CC-B | 96 | 0 | 4 | 200.000 | 5.300.000 |

Bốn giờ OT của B diễn ra ngày 21/07. QL-A và QL-B đã duyệt phần đơn vị mình trước khóa.

~~~text
Giờ theo lịch = 80 + 8 + 96 = 184
Trong đó làm thực trong ca = 80 + 96 = 176
Phép có lương = 8
OT ban đầu = 4, nằm ngoài 184 giờ theo lịch

CC-A = (80 + 8) × 50.000 = 4.400.000
CC-B = 96 × 50.000 + 4 × 75.000 + 200.000 = 5.300.000
L-07 = 9.700.000
~~~

Không phân bổ theo tỷ lệ ngày lịch 15/31 và 16/31 khi đề đã có giờ công được duyệt. Không đổi giá giờ vì điều chuyển: HR-07 không cho một thay đổi mức trả nào.

### 13.2. Nhận yêu cầu bổ sung quá khứ

Ngày 05/08, QL-A xác nhận OT-07 thiếu 2 giờ ngày 14/07. Hồ sơ cần giữ:

| Thuộc tính | Giá trị phải giữ |
|---|---|
| Nhân viên | NV-07 |
| Mã phiếu | OT-07 |
| Ngày làm việc | 14/07/2026 |
| Khối lượng bổ sung | 2 giờ OT |
| Đơn giá thử | 75.000 đồng/giờ |
| Assignment ngày gốc | A/CC-A |
| Người xác nhận phần lịch sử | QL-A |
| Ngày HR duyệt bổ sung | 06/08 |
| Bảng gốc | L-07 đã khóa, giữ nguyên |
| Bảng chênh | RET-07 |
| Kỳ ghi sổ chênh | Tháng 8 |

Đây là giao dịch bổ sung time/payroll. Không gắn một sequence Job Information mới chỉ vì phiếu OT được duyệt cùng ngày với một nghiệp vụ HR khác.

### 13.3. Tính và ghi đúng delta

~~~text
Delta OT-07 = 2 × 75.000 = 150.000
Chi phí sau bổ sung thuộc A = 4.400.000 + 150.000 = 4.550.000
Chi phí B không đổi = 5.300.000
Tổng chi phí cùng phạm vi = 9.850.000
~~~

Chứng từ:

| Ngày | Mã | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| 31/07 | JL-07-A | Chi phí CC-A | Lương phải trả | 4.400.000 |
| 31/07 | JL-07-B | Chi phí CC-B | Lương phải trả | 5.300.000 |
| 06/08 | JL-RET-07 | Chi phí CC-A | Lương phải trả | 150.000 |

Người duyệt bác phương án đưa 150.000 sang CC-B. Ngày approve/posting tháng 8 không làm thay đổi cost center của công việc ngày 14/07.

### 13.4. Giữ nguyên bảng đã khóa không có nghĩa cấm mọi tính lại

Một payroll engine có thể tính lại thông tin kỳ cũ để xác định chênh lệch. Điều này không đồng nghĩa cho phép sửa trực tiếp L-07 đã khóa hoặc ghi lại toàn bộ số tiền cũ như một nghĩa vụ mới.

Theo yêu cầu HR-07:

~~~text
Kết quả gốc được giữ    9.700.000
Chênh được ghi thêm       150.000
Tổng cùng phạm vi       9.850.000
~~~

Không ghi thêm toàn bộ 9.850.000 bên cạnh L-07 9.700.000. Không sửa bảng gốc thành 9.850.000 rồi vẫn cộng RET-07 150.000.

Người làm SAP Functional phải mô tả rõ payroll result/delta nào được dùng để posting, original period và current processing period được giữ ở đâu, theo sản phẩm payroll thực tế. Bài không giả định một transaction chuẩn EC tự tạo JL-RET-07.

### 13.5. Hai báo cáo cùng đúng nhưng khác thời gian phân loại

Theo **kỳ ghi sổ**:

| Kỳ | Chi phí thuộc phạm vi HR-07 |
|---|---:|
| Tháng 7/2026 | 9.700.000 |
| Tháng 8/2026 | 150.000 |
| **Tổng** | **9.850.000** |

Theo **tháng làm việc gốc sau hồi tố**:

| Tháng làm việc | CC-A | CC-B | Tổng |
|---|---:|---:|---:|
| 7/2026 | 4.550.000 | 5.300.000 | 9.850.000 |

Không sửa báo cáo theo posting period để đưa JL-RET-07 lùi sang tháng 7 chỉ vì ngày OT là 14/07. Cũng không gán OT vào công việc tháng 8 chỉ vì chứng từ ghi tháng 8.

Hai báo cáo là hai góc nhìn của cùng số tiền, không cộng chúng thành một tổng lớn hơn. Bỏ bảng lương thường kỳ tháng 8 khỏi phạm vi, đúng dữ kiện đề.

### 13.6. Đối chiếu nghĩa vụ tiền là kiểm tra khác với assignment

HR-07 có ADV-07 1.000.000 ngày 10/07. Sau OFF-07 cấn trừ ngày 31/07, tạm ứng bằng 0 và còn phải trả 8.700.000. CHI-07 có một dòng NV-07; chỉ đối chiếu thanh toán khi có BK-07 ngày 03/08.

RET-07 150.000 được chi qua CHI-RET-07 một dòng, có BK-RET-07 ngày 07/08.

~~~text
Hai tệp lương = 8.700.000 + 150.000 = 8.850.000
Cộng tạm ứng đã chi = 1.000.000
Tiền ra = 9.850.000

Sau 07/08:
  Lương phải trả = 0
  Tạm ứng = 0
~~~

Biên nhận file không đủ chứng minh tất toán. Một assignment ngày gốc đúng cũng chưa chứng minh đã trả đúng một lần. Cần giữ bằng chứng riêng cho posting và payment.

### 13.7. Chống trùng ở từng tầng hồi tố

| Tầng | Retry phải không tạo thêm gì? |
|---|---|
| Phiếu time | Không tạo OT-07 thứ hai cho cùng nội dung |
| Duyệt | Không phát sinh một yêu cầu hợp lệ mới chỉ do replay |
| Payroll delta | Không tạo RET-07 thứ hai cho cùng chênh |
| Kế toán | Không ghi thêm 150.000 lần hai |
| Payment | Không thêm dòng chi trùng vào CHI-RET-07 |
| Bank notification | Không ghi BK-RET-07 hoặc tiền ra lần hai |

Một check duplicate ở EmpJob không bảo vệ toàn bộ sáu tầng này. Thiết kế cần ID/correlation và trạng thái xử lý của từng tầng; trước retry sau timeout phải kiểm đã có side effect hay chưa.

## 14. Quy trình thực hành xử lý một thay đổi trên timeline

### 14.1. Bước 1 — Xác định bản chất yêu cầu

Trước khi mở màn hình sửa, trả lời:

~~~text
Đang có quyết định mới, sửa lỗi record hay bổ sung giao dịch thiếu?
Nhân viên/employment nào?
Ngày hiệu lực hoặc ngày làm việc gốc nào?
Yêu cầu đã được xử lý ở đâu?
Có record tương lai/pending request nào?
Có payroll đã khóa, posting hoặc payment nào liên quan?
~~~

Với DC-07: quyết định điều chuyển có hiệu lực mới 16/07. Với OT-07: thiếu time của ngày 14/07, assignment đã đúng, cần retro delta.

### 14.2. Bước 2 — Chụp timeline và khóa trước khi thay đổi

Giữ dữ liệu tối thiểu:

| Nhóm | Trường/dấu vết |
|---|---|
| Định danh | Person, employment, user mapping |
| Hiệu lực | Start/end, sequence nếu entity hỗ trợ |
| Trạng thái | Company, unit, cost center, employee status |
| Sự kiện | Event/reason, mã quyết định hoặc correlation |
| Audit | Created/last-modified, người thực hiện |
| Workflow | Pending/approved, participants và nội dung đề xuất |
| Tương lai | Records và requests sau ngày tác động |
| Downstream | Message, payroll/result và chứng từ liên quan |

Không cần sao chép dữ liệu cá nhân ngoài phạm vi. Với bài thử, chỉ dùng các mã giả lập đã cho.

### 14.3. Bước 3 — Lập kỳ vọng trước khi lưu

Ví dụ DC-07:

~~~text
As of 15/07: A/CC-A
As of 16/07: B/CC-B
Một NV-07, không phải hai nhân viên
Không đổi giá giờ theo đề
Đích đúng cùng timeline
Nếu CC-B thiếu: MAP-07 và hold, không fallback
~~~

Nhánh JX-07:

~~~text
Giữ lịch sử DC-07 và JX-07
Trạng thái cuối 16/07: B/CC-B/Điều phối
Không tạo tiền lương mới
Retry DC-07 không tạo sequence nghiệp vụ thứ ba
~~~

Kỳ vọng phải đủ cụ thể để phát hiện một request thành công nhưng dữ liệu sai.

### 14.4. Bước 4 — Dùng thao tác và kênh đã được phép

Chọn đúng insert/correction/import/API theo quy trình. Kiểm permission, trigger/context và approval behavior.

Không chuyển sang Full Purge hoặc quyền admin chỉ vì update hiện tại bị chặn. Thông báo chặn có thể phản ánh retro limit, workflow, association hoặc khóa record; phải tìm đúng nguyên nhân.

Nếu yêu cầu cần một quyết định nghiệp vụ mới vì thay đổi effective date/nội dung, giữ request cũ và tạo/sửa theo quy trình được phê duyệt, không âm thầm đổi dữ liệu đã duyệt.

### 14.5. Bước 5 — Đọc lại cả quá khứ, hiện tại và tương lai

Sau lưu/approve, kiểm:

- Record tác động trực tiếp.
- Record liền trước và liền sau.
- Các sequence cùng ngày.
- Records tương lai có field liên quan.
- Pending requests có thể chứa snapshot cũ.
- Kết quả as-of ở biên ngày.
- Audit và log/message sau thao tác.

Với một correction ngày cũ, việc profile hôm nay nhìn đúng chưa đủ chứng minh lịch sử đã đúng.

### 14.6. Bước 6 — Đối chiếu nguồn và đích

Nếu source success nhưng target lỗi, giữ ngoại lệ và trạng thái đang chưa hoàn tất. Không dùng việc đã xuất message làm bằng chứng đích nhận đúng.

Đích cần được kiểm bằng dữ liệu ứng dụng/readback, không chỉ một response transport. Với HR-07, readback phải cho đúng hai khoảng, cost center và một NV-07.

### 14.7. Bước 7 — Kiểm downstream và retry

DC-07 ảnh hưởng phân chia công và chi phí giữa A/B. OT-07 ảnh hưởng chênh payroll về A và posting tháng 8. Nhánh cùng ngày không đổi pay thì không được phát sinh payroll delta ngoài thiết kế.

Sau lần đầu đạt, phát lại cùng ID/nội dung để kiểm không tạo thêm:

~~~text
Nhân viên
Sự kiện nghiệp vụ
Assignment hoặc sequence do retry
Payroll delta
Chứng từ chi phí
Dòng thanh toán
Bank posting
~~~

Có thể vẫn có log kỹ thuật mới ghi nhận một lần nhận lại. Log retry tăng không phải bằng chứng nghiệp vụ bị nhân đôi; phải đếm đúng loại đối tượng.

## 15. Ma trận kiểm thử biên thời gian và thứ tự

Các ca sau là yêu cầu kiểm trên môi trường đào tạo, không phải kết quả đã chạy trên tenant thật.

| Mã thử | Tình huống | Kết quả cần kiểm | Bằng chứng |
|---|---|---|---|
| T01 | DC-07 duyệt 13/07, hiệu lực 16/07 | 15/07 vẫn A, 16/07 là B | Workflow và as-of reads |
| T02 | Truy vấn không truyền ngày ở thời điểm sau điều chuyển | Không dùng kết quả current để khẳng định 14/07 thuộc B | Query/filter và history read |
| T03 | Correction record 01/07 thành B | Phát hiện phương án làm sai lịch sử, không dùng cho DC-07 | Snapshot trước/sau trên bản sao |
| T04 | Hai sự kiện DC-07/JX-07 cùng 16/07 | Giữ hai event, trạng thái cuối B/CC-B/Điều phối | Sequence/readback |
| T05 | JX-07 mang A/CC-A cũ | Phát hiện stale payload, không chấp nhận làm mất transfer | Field comparison và result |
| T06 | Retry DC-07 giống hệt | Không thêm người/record nghiệp vụ/sequence mới | Correlation và counts |
| T07 | Cùng DC-07 nhưng nội dung khác | Bị nhận diện xung đột/phiên bản cần duyệt | Exception và audit |
| T08 | Hai event cùng ngày cùng sửa một field khác nhau | Thứ tự cuối do nghiệp vụ quyết định | Phê duyệt và state cuối |
| T09 | Import nhiều dòng cùng user cần workflow | Kiểm giới hạn của release, không mặc định mọi dòng được duyệt | Import log và workflow requests |
| T10 | Insert backdated khi đã có future records | Record tương lai giữ/propagate đúng kỳ vọng | Timeline trước/sau và associations |
| T11 | Make Correction tương tự T10 | Không giả định propagation giống insert | Trace/readback |
| T12 | MAP-07 thiếu CC-B ở đích | Hold lương, không fallback A | Error/hold log |
| T13 | Đồng bộ CC-B rồi gửi bù DC-07 | Timeline đúng, HR/kế toán ký trước bỏ hold | Retry và target readback |
| T14 | OT-07 ngày 14/07, duyệt 06/08 | CC-A, delta 150.000 tháng 8, giữ L-07 | Time/RET/posting |
| T15 | Dùng current CC-B cho OT-07 | Bị bác, chi phí không chuyển sang B | Review và kết quả đúng |
| T16 | Replay OT-07/BK-RET-07 | Không chi phí/khoản chi thứ hai | Counts, totals và bank match |
| T17 | Future change đến effective date | Consumer có hành vi đúng theo lịch, không trông chờ onSave tự chạy lại | Job/event/replication log |
| T18 | TV-07 trên bản sao | Mốc 01/09 và lịch sử trước đó đúng; không cộng thêm lương | Action/status và kiểm quyền phiên mới |

Đối với TV-07, kết quả nghiệp vụ là không còn làm việc từ 00:00 ngày 01/09. Cần map theo semantics last working day/termination/effective date của sản phẩm, không nhập 01/09 vào mọi trường ngày. Kiểm đúng kết quả tại 31/08 và 01/09.

## 16. Chẩn đoán sai lệch theo dấu hiệu

| Dấu hiệu | Kiểm đầu tiên | Hướng kết luận |
|---|---|---|
| Ngày 15/07 đã hiện B | Có dùng approval date hoặc current record thay effective date không? | Đọc đúng as-of và nội dung DC-07 |
| Ngày 16/07 vẫn A | Workflow chưa hoàn tất, query sai, record đích chưa cập nhật? | Tách source, approval, effective và target |
| Hai raw rows cùng ngày bị báo overlap | Entity có MCPD và sequence không? | Chuẩn hóa state trước kiểm khoảng nghiệp vụ |
| Headcount tăng sau transfer | Đang đếm history rows hoặc tạo nhầm employment/user? | Đếm người khác nhau theo ngày |
| Chức danh mới làm đơn vị quay về A | Stale state trong event thứ hai | So các field cuối, không chỉ field thay đổi chính |
| Retry làm tăng sequence | Thiếu correlation hoặc dùng create mỗi lần | Map lại request → record đã xử lý |
| Same ID khác nội dung bị ghi đè | Không phân biệt retry và revision | Giữ conflict/approval history |
| Chỉnh quá khứ làm future records thay đổi | Forward propagation theo field/association | So toàn timeline và log |
| Chỉnh quá khứ nhưng future không đổi | Correction hoặc field không propagate | Kiểm behavior thay vì coi là lỗi ngay |
| Rules không chạy ở record tương lai | Record chỉ thay do propagation | Kiểm cơ chế và validation liên quan |
| Import “thành công” nhưng mất lịch sử | Mode/scope tải thay thế không đúng | Đối chiếu full timeline, không chỉ dòng mới |
| Một file hai event không có approval kỳ vọng | Giới hạn workflow cho import | Đọc log/entity/release và đường xử lý |
| Đích thiếu assignment A | Consumer chỉ nhận current hoặc cắt timeline | Sửa hợp đồng truyền/đọc dữ liệu lịch sử |
| Delta bỏ sót record retro | Filter theo effective date mới, không xét last-change semantics | Kiểm mode delta và checkpoint |
| OT-07 về CC-B | Lookup theo hiện tại thay ngày 14/07 | Truy assignment gốc A/CC-A |
| Tháng 7 bị đổi trực tiếp sau khóa | Trộn tính lại để xác định delta với sửa bảng đã khóa | Giữ original và chứng từ chênh |
| Tệp nhận thành công nhưng còn phải trả | Chưa có bank evidence | Đối chiếu BK-07/BK-RET-07 |
| Quyền A vẫn dùng được sau transfer | Nguồn cấp/kế thừa hoặc consumer chưa thu hồi | Kiểm từng ứng dụng và phiên mới |

Một dấu hiệu không quyết định nguyên nhân duy nhất. Ví dụ ngày 16/07 hiện A có thể do đang đọc source chưa approved hoặc target còn MAP-07; không sửa record date trước khi xác định lớp lỗi.

## 17. Bài tập tự thực hành

Dùng đúng HR-07 cho phần A. Phần B/C là nhánh kỹ thuật trên bản sao, không cộng thêm công, lương hay tiền chi.

### 17.1. Phần A — tương lai và hồi tố HR-07

1. Phân loại DC-07 ở thời điểm duyệt 13/07 và OT-07 ở thời điểm phát hiện 05/08.
2. Lập bảng assignment cho 09/07, 14/07, 15/07, 16/07, 21/07, 31/07.
3. Giải thích vì sao correction record 01/07 thành B không phù hợp DC-07.
4. Tính chi phí L-07 và phần RET-07; xác định cost center và kỳ ghi sổ.
5. Nêu điều kiện bỏ hold MAP-07; có được đổi effective date thành ngày retry không?
6. Lập hai báo cáo sau hồi tố theo kỳ posting và tháng làm việc.
7. Nêu các đối tượng không được tăng khi replay DC-07, OT-07 và BK-RET-07.
8. Vì sao QL-A xác nhận OT lịch sử không được đồng nghĩa cấp lại quyền quản lý hiện tại?
9. Phân biệt log retry mới với nghiệp vụ trùng.
10. Nêu ba loại bằng chứng cần có trước khi kết luận đích đã đúng timeline.

### 17.2. Phần B — hai sự kiện cùng ngày

Trên bản sao đã có DC-07 sequence 1 ngày 16/07. Thêm JX-07 đổi chức danh, không thay pay hoặc cost center. Record đề xuất bị chuẩn bị từ trạng thái cũ:

| Thuộc tính | Nội dung JX-07 đang được đề xuất |
|---|---|
| Ngày hiệu lực | 16/07 |
| Đơn vị | A |
| Cost center | CC-A |
| Chức danh | Điều phối |

Yêu cầu:

1. Xác định lỗi có thể xảy ra nếu lưu làm sequence cuối.
2. Viết trạng thái cuối đúng sau cả hai sự kiện.
3. Phân biệt kết quả cần lấy cho event-history report và assignment-as-of report.
4. Một retry DC-07 đến sau JX-07: có được tạo sequence 3 theo payload DC-07 cũ không?
5. Có thể dùng MAX(lastModifiedDateTime) thay sequence để chọn trạng thái đúng cho mọi ngày không?
6. Nếu một entity khác không hỗ trợ MCPD, có được tự thêm sequence rồi áp logic EmpJob không?

### 17.3. Phần C — propagation và import

Dùng ví dụ NV-X ở mục 10, field Location độc lập như giả định. Có D1/C1/L1 từ 01/06, future D2/C2/L1 từ 01/08. Chèn D3/C3/L2 từ 01/07.

1. Những record nào phải đọc lại sau insert?
2. Vì sao D2/C2 tương lai không được tự coi là sẽ đổi D3/C3?
3. Location có thể thay thế nào theo giả định; nếu có association khác cần làm gì?
4. Có thể tin onSave rule đã chạy lại cho mọi propagated future record không?
5. Nếu muốn gửi bù một quyết định, vì sao Full Purge và identical-record suppression không phải bảo đảm giữ nguyên toàn timeline?
6. Nếu hai record cùng user trong một file đều cần workflow, cần kiểm hạn chế gì?
7. Sau timeout, cần kiểm gì trước retry?

## 18. Đáp án tự đối chiếu

### 18.1. Phần A

DC-07 là thay đổi tương lai tại ngày duyệt 13/07, bắt đầu áp dụng 16/07. OT-07 là giao dịch time quá khứ bị thiếu được phát hiện sau, cần hồi tố delta; không tạo transfer ngược.

| Ngày | Assignment đúng |
|---|---|
| 09/07 | A/CC-A |
| 14/07 | A/CC-A |
| 15/07 | A/CC-A |
| 16/07 | B/CC-B |
| 21/07 | B/CC-B |
| 31/07 | B/CC-B |

Correction 01/07 thành B làm sai lịch sử đầu tháng; DC-07 cần giữ record A và áp B từ 16/07.

~~~text
CC-A bảng đầu = (80 + 8) × 50.000 = 4.400.000
CC-B bảng đầu = 96 × 50.000 + 4 × 75.000 + 200.000 = 5.300.000
L-07 = 9.700.000

RET-07 = 2 × 75.000 = 150.000
Ngày gốc 14/07 → CC-A
Posting 06/08 → kỳ tháng 8
L-07 đã khóa giữ nguyên
~~~

MAP-07 chỉ bỏ hold sau đồng bộ CC-B, gửi bù DC-07, đối chiếu hai khoảng và HR/kế toán ký. Không thay hiệu lực 16/07 bằng ngày retry.

Báo cáo posting giữ tháng 7 9.700.000, tháng 8 150.000. Báo cáo theo tháng làm việc sau hồi tố cho CC-A 4.550.000, CC-B 5.300.000. Cùng phạm vi tổng 9.850.000.

Replay không tạo người/assignment nghiệp vụ mới, RET hoặc chi phí trùng, dòng chi hoặc bank posting trùng. Log kỹ thuật có thể ghi nhận lần replay; cần tách log count khỏi business-object count.

QL-A chỉ xác nhận phần lịch sử theo thẩm quyền của quy trình. Hồ sơ hiện tại vẫn thuộc B, không cấp lại quyền sửa hiện tại của NV-07 cho QL-A.

Ba nhóm bằng chứng tối thiểu: source timeline và approval; message/error/retry theo request; target readback cùng kết quả time/payroll/cost liên quan.

### 18.2. Phần B

Nếu JX-07 làm trạng thái cuối A/CC-A/Điều phối, nó làm mất kết quả transfer trong góc nhìn áp dụng ngày 16/07. Trạng thái đúng phải là **B/CC-B/Điều phối**; event history giữ cả DC-07 và JX-07.

Assignment report cần trạng thái có hiệu lực, không đếm hai sequence thành hai nhân viên hoặc hai phân công trọn ngày. Event-history report giữ hai sự kiện và quan hệ record/request.

Retry DC-07 không tạo sequence 3 từ payload cũ vì đó là cùng quyết định đã xử lý. Nếu tạo sequence mới theo snapshot B/CC-B/Chuyên viên cũ, nó còn có thể làm mất chức danh của JX-07. Cần trả/ghi nhận kết quả đã có hoặc xử lý theo thiết kế chống trùng.

MAX(lastModifiedDateTime) không thay semantics effective date + sequence. Correction lịch sử hoặc propagation có thể làm timestamp thay đổi mà không có nghĩa record đó là trạng thái áp dụng cho mọi ngày.

Entity không hỗ trợ MCPD cần thiết kế khác; một custom field sequence không tự đổi khả năng effective-dating của nền tảng.

### 18.3. Phần C

Sau insert, đọc record 01/07, record trước 01/06 và future 01/08, cùng các record liên quan nếu có. D2/C2 là thay đổi riêng đã có ở tương lai nên không tự thay bằng D3/C3 theo một phép copy toàn dòng.

Theo giả định field Location độc lập và giá trị future vẫn bằng giá trị cũ L1, nó có thể propagate thành L2. Nếu association khác tồn tại, phải tính lại kỳ vọng theo quan hệ thực tế và kiểm bằng dữ liệu tenant.

Không giả định rules chạy lại cho mọi propagated record. Kiểm trực tiếp các field phụ thuộc, audit và downstream.

Full Purge có thể thay thế/xóa lịch sử trong scope; suppression một record giống không bảo vệ các record khác khỏi behavior của mode. Gửi bù cần đúng operation/mode và đủ mapping request–record.

Import nhiều records cùng user có workflow có các giới hạn cần kiểm theo Job Information Imports/release; không suy MCPD hỗ trợ thì approval batch cũng hỗ trợ mọi tổ hợp.

Sau timeout, kiểm message/result và target readback để biết side effects đã xảy ra hay chưa, rồi mới retry có chống trùng.

## 19. Mẫu hồ sơ bàn giao một thay đổi có yếu tố thời gian

~~~text
Yêu cầu:
  Mã quyết định/phiếu và phiên bản nội dung
  Nhân viên/employment/user mapping
  Loại: future / backdated / correction / time-payroll retro / retry

Các mốc:
  Ngày hiệu lực hoặc ngày làm việc gốc
  Ngày gửi, phê duyệt
  Timestamp audit
  Kỳ payroll và kỳ posting liên quan

Timeline trước:
  Start/end, sequence, assignment và field liên quan
  Future records và pending requests
  Original payroll/posting đã khóa

Thao tác:
  Entity, channel, operation/import mode
  Rule/workflow và quyền thực tế
  Business order của các sự kiện cùng ngày
  Tác động propagation dự kiến
  Correlation và khóa chống trùng

Readback:
  Record trực tiếp, record trước/sau
  Latest effective state và event history
  Future records sau xử lý
  Source/target mapping và message outcomes

Kết quả downstream:
  Time/assignment theo ngày gốc
  Original và delta riêng
  Cost center và posting period
  Payment/bank evidence nếu thuộc phạm vi
  Replay không tạo tác động nghiệp vụ mới

Kết luận:
  Điều đã kiểm khớp
  Ngoại lệ/hold còn lại
  Người xác nhận và mốc hoàn tất
~~~

Với HR-07, hồ sơ đạt phải nối được A/CC-A đến hết 15/07, B/CC-B từ 16/07 và OT ngày 14/07 về đúng CC-A khi ghi chênh tháng 8. Nhánh MCPD bổ sung phải giữ lịch sử hợp lệ và trạng thái cuối đúng, đồng thời retry không tạo thêm sự kiện hoặc chi phí.
