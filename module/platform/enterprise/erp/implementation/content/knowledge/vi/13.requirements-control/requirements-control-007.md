# Kiểm soát thay đổi nhỏ tích lũy thành mở rộng phạm vi lớn

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích cách nhiều yêu cầu nhỏ làm thay đổi đáng kể phạm vi, ngân sách, lịch, độ phức tạp tích hợp và khối lượng kiểm thử của một chương trình ERP.
2. Phân biệt yêu cầu làm rõ, lỗi so với baseline đã duyệt, thay đổi phạm vi, thay đổi kỹ thuật và công việc vận hành thường xuyên.
3. Thiết lập baseline và sổ đăng ký thay đổi để theo dõi cả tác động từng yêu cầu lẫn tác động cộng dồn theo quy trình, wave, pháp nhân, phân hệ và hợp đồng.
4. Xác định ngưỡng chuyển cấp dựa trên chi phí, đường găng, nguồn lực, kiểm soát, dữ liệu, tích hợp và kiểm thử; không để việc chia nhỏ yêu cầu làm mất dấu tổng tác động.
5. Tổ chức quy trình change request (CR), đánh giá tác động, lựa chọn phương án, phê duyệt, triển khai và nghiệm thu có truy vết.
6. Quản lý các yêu cầu nhỏ phát sinh trong workshop, cấu hình, SIT/UAT và hypercare mà không tạo ra thay đổi ngoài thẩm quyền.
7. Xây dựng báo cáo xu hướng scope creep, dự báo phần ngân sách/lịch còn lại và quyết định giữ, hoãn hoặc loại bỏ thay đổi.

## 1. Vì sao các thay đổi nhỏ có thể làm dự án ERP mất kiểm soát?

Trong triển khai ERP, phạm vi ban đầu thường được hình thành từ hợp đồng, business case, yêu cầu đã duyệt, quy trình mục tiêu, danh sách pháp nhân/phân hệ, kế hoạch tích hợp và tiêu chí nghiệm thu. Sau khi cấu hình và kiểm thử bắt đầu, các nhóm nghiệp vụ liên tục phát hiện những điều muốn bổ sung:

- Thêm một trường trên biểu mẫu hoặc báo cáo.
- Bổ sung một cấp phê duyệt cho một nhóm giao dịch.
- Thêm điều kiện kiểm tra khi tạo đơn mua.
- Thay đổi cách phân bổ chi phí hoặc dung sai nhận hàng.
- Thêm một mã trạng thái, một lý do từ chối hoặc một thông báo.
- Bổ sung mapping cho một nhóm nhà cung cấp.
- Thêm một cột vào tệp trao đổi với WMS, ngân hàng hoặc hệ thống báo cáo.
- Thay đổi cách xử lý một ngoại lệ sau khi UAT.

Mỗi yêu cầu có thể trông nhỏ khi đứng riêng. Tuy nhiên, một thay đổi trường dữ liệu có thể ảnh hưởng đồng thời tới form, API, mapping, quyền truy cập, migration, báo cáo, kiểm thử và hướng dẫn người dùng. Một quy tắc phê duyệt mới có thể kéo theo thay đổi SoD, workflow, audit trail, tài khoản tích hợp và kịch bản kiểm thử âm tính.

**Scope creep** xảy ra khi phạm vi thực tế tăng dần mà không được đánh giá, phê duyệt, tài trợ và cập nhật baseline theo quy trình quản trị thay đổi. Nó có thể đến từ yêu cầu được duyệt không đúng thẩm quyền, nhưng cũng có thể đến từ các việc “làm thêm cho tiện”, ticket kỹ thuật, cấu hình nhanh hoặc cam kết miệng của đội triển khai.

Điều nguy hiểm không chỉ là tổng chi phí tăng. Các thay đổi nhỏ có thể làm:

- Đường găng dài hơn và mốc go-live bị đẩy lùi.
- Số lượng biến thể kiểm thử tăng nhanh.
- Giao diện tích hợp có thêm trường và điều kiện tương thích.
- Dữ liệu migration cần bổ sung mapping, làm sạch hoặc nạp lại.
- Phân quyền trở nên phức tạp, tạo xung đột nhiệm vụ.
- Tài liệu đào tạo và runbook lỗi thời.
- Đội vận hành phải duy trì nhiều ngoại lệ và workaround.
- Nhà cung cấp tính phí bổ sung hoặc phát sinh tranh chấp trách nhiệm.

Vì vậy, kiểm soát thay đổi phải xem **từng CR và tổng tác động của cả nhóm CR**, kể cả các CR riêng lẻ đã được phê duyệt trước đó.

## 2. Phạm vi, baseline và thay đổi là gì?

### Baseline là đường cơ sở được phê duyệt

Trong một dự án ERP, baseline thường gồm nhiều thành phần được quản lý phiên bản:

| Baseline | Nội dung được chốt |
|---|---|
| **Scope baseline** | Quy trình, phân hệ, pháp nhân, địa điểm, chức năng và deliverable nằm trong phạm vi |
| **Requirements baseline** | Yêu cầu nghiệp vụ, phi chức năng, kiểm soát và tiêu chí chấp nhận |
| **Solution/design baseline** | Blueprint, kiến trúc, mô hình dữ liệu, tích hợp, cấu hình và phân quyền đã duyệt |
| **Schedule baseline** | Mốc, phụ thuộc, nguồn lực và đường găng đã được phê duyệt |
| **Cost baseline** | Ngân sách theo hạng mục, hợp đồng, dự phòng và quy tắc sử dụng dự phòng |
| **Test/acceptance baseline** | Phạm vi SIT/UAT, tiêu chí nghiệm thu và điều kiện go-live |
| **Migration/cutover baseline** | Đối tượng dữ liệu, chiến lược chuyển đổi, cửa sổ cutover và phương án khôi phục |

Một yêu cầu chỉ được xem là thay đổi khi so với **baseline có hiệu lực**. Nếu chưa có baseline hoặc tài liệu đang mâu thuẫn, trước hết cần xác định bản nào được duyệt, ngày hiệu lực và người có quyền xác nhận.

### Thay đổi không chỉ là chức năng mới

Một thay đổi có thể làm tăng, giảm hoặc dịch chuyển phạm vi; có thể thay quy tắc, thứ tự, cách thực hiện hoặc điều kiện chấp nhận. Ví dụ:

- Thêm chức năng mới.
- Bỏ một báo cáo đã cam kết.
- Đổi quy trình từ một cấp duyệt thành hai cấp.
- Thay hệ thống sở hữu dữ liệu hoặc nguồn sự thật.
- Thay định dạng/tần suất giao diện.
- Thay tiêu chí đối soát hoặc cách xử lý dữ liệu lịch sử.
- Đổi thứ tự wave, pháp nhân hoặc ngày cutover.
- Thay phương pháp kiểm thử, tiêu chí pass hoặc mức hỗ trợ sau go-live.

Không phải thay đổi nào cũng làm tăng chi phí. Một thay đổi có thể giảm phạm vi hoặc loại bỏ một chức năng, nhưng vẫn cần ghi nhận nếu ảnh hưởng hợp đồng, thiết kế, rủi ro hoặc nghiệm thu.

## 3. Phân biệt clarification, defect, change và technical debt

Nếu tất cả yêu cầu phát sinh đều được gọi là “change request”, sổ thay đổi sẽ không phản ánh đúng nguyên nhân. Cần phân loại trước khi đánh giá.

| Loại | Định nghĩa | Ví dụ ERP | Cách xử lý |
|---|---|---|---|
| **Clarification** | Làm rõ nội dung đã nằm trong yêu cầu/baseline, không đổi ý nghĩa hoặc tiêu chí | Xác nhận tên hiển thị của trường đã được mô tả nhưng chưa rõ | Cập nhật đặc tả/biên bản, lưu lịch sử; không tự động coi là CR |
| **Defect** | Giải pháp không đáp ứng baseline hoặc thiết kế đã duyệt | ERP cho phép người tạo tự duyệt dù yêu cầu SoD đã chốt | Quản lý lỗi, phân tích nguyên nhân, sửa và retest theo trách nhiệm hợp đồng |
| **Scope change** | Thêm, bỏ hoặc thay yêu cầu/deliverable, tiêu chí hay phạm vi được duyệt | Thêm pháp nhân mới hoặc thêm một cấp duyệt không có trong baseline | CR, impact assessment và phê duyệt |
| **Technical change** | Thay thiết kế, nền tảng, API, cấu hình hoặc cách triển khai | Chuyển từ batch sang API sự kiện | Đánh giá kiến trúc, bảo mật, chi phí, lịch và regression; có thể cần CR |
| **Operational request** | Yêu cầu vận hành thường xuyên trong phạm vi đã bàn giao | Tạo tài khoản người dùng theo vai trò đã chuẩn hóa | Quy trình service/request và phân quyền vận hành |
| **Data remediation** | Sửa dữ liệu nguồn theo quy tắc đã duyệt để đạt chất lượng yêu cầu | Chuẩn hóa mã nhà cung cấp bị trùng theo quy tắc master data | Data issue/remediation, data owner phê duyệt |
| **New data requirement** | Bổ sung dữ liệu hoặc lịch sử vượt phạm vi migration đã duyệt | Yêu cầu nạp thêm 10 năm lịch sử chi tiết | CR và đánh giá lưu trữ, chi phí, kiểm thử |
| **Workaround** | Cách làm tạm để xử lý giới hạn đã biết | Đối soát thủ công một giao dịch lỗi trong thời gian ngắn | Phê duyệt, kiểm soát bù, owner và ngày hết hạn |

Một defect không nên bị biến thành CR tính phí chỉ vì nhà cung cấp muốn phân loại lại. Ngược lại, yêu cầu mới không nằm trong baseline không nên được gọi là defect để né change control. Cần dựa vào yêu cầu, thiết kế và trách nhiệm hợp đồng đã được duyệt.

### Câu hỏi phân loại nhanh

1. Yêu cầu này đã có trong baseline hoặc tiêu chí nghiệm thu chưa?
2. Kết quả hiện tại có sai so với baseline đã duyệt không?
3. Người yêu cầu đang làm rõ nội dung cũ hay muốn có hành vi mới?
4. Có thay đổi dữ liệu, quyền, giao diện, báo cáo, kiểm thử, đào tạo hoặc vận hành không?
5. Nếu không làm, có vi phạm yêu cầu bắt buộc hay chỉ mất một tiện ích mới được đề xuất?

Nếu giải pháp hiện tại không đáp ứng baseline, ghi defect. Nếu baseline chưa mô tả rõ và các bên thống nhất cách hiểu trong phạm vi, ghi clarification có phê duyệt phù hợp. Nếu yêu cầu thay đổi hành vi hoặc phạm vi đã chốt, tạo CR.

## 4. Các con đường khiến scope creep tích lũy

Scope creep thường không đến từ một quyết định lớn. Nó hình thành qua nhiều kênh:

- **Workshop:** một câu “thêm giúp trường này” được ghi vào action log rồi chuyển thẳng cho developer.
- **Demo:** người dùng thấy chức năng ở sản phẩm khác và yêu cầu bổ sung vào giải pháp hiện tại.
- **Cấu hình:** một rule mới được thêm để xử lý một trường hợp, sau đó tạo nhiều nhánh ngoại lệ.
- **SIT/UAT:** người dùng thay đổi kỳ vọng khi nhìn thấy kết quả thật; defect và yêu cầu mới bị trộn lẫn.
- **Migration:** phát hiện cần thêm dữ liệu lịch sử hoặc trường mapping mà baseline không có.
- **Integration:** mỗi bên yêu cầu thêm một cột hoặc một mã trạng thái, khiến interface phức tạp dần.
- **Báo cáo:** mỗi phòng ban đề nghị một biến thể báo cáo, dù dữ liệu và định nghĩa chỉ tiêu chưa thống nhất.
- **Cam kết miệng:** đội dự án nhận làm để giữ quan hệ hoặc giữ tiến độ buổi họp mà chưa kiểm tra thẩm quyền.
- **Chia nhỏ yêu cầu:** một yêu cầu lớn được tách thành nhiều ticket dưới ngưỡng phê duyệt.
- **Tích lũy ngoại lệ:** từng workaround được coi là tạm thời nhưng không có thời hạn và kế hoạch thay thế.

### Dấu hiệu cảnh báo

- Tỷ lệ CR tăng trong các tuần cuối trước UAT hoặc cutover.
- Số lượng cấu hình, API, báo cáo và vai trò tăng nhưng baseline không đổi.
- Test case liên tục được thêm sau khi kế hoạch UAT đã khóa.
- Số lượng ngoại lệ migration và mapping tăng sau mỗi lần rehearsal.
- Một quy trình có nhiều trường hợp “riêng cho đơn vị này”.
- Các CR có tiêu đề khác nhau nhưng cùng mục đích hoặc cùng điểm tích hợp.
- Đội vận hành không biết chức năng nào là chuẩn, cấu hình hay tùy chỉnh.
- Dự phòng chi phí bị tiêu thụ nhanh mà chưa có dự báo đến cuối dự án.

## 5. Thiết lập change register và mã định danh

Mọi thay đổi được đề xuất phải có một bản ghi thống nhất, kể cả thay đổi nhỏ được xử lý theo quyền ủy quyền. Việc ghi nhận không đồng nghĩa mọi CR đều phải họp cấp cao; nó bảo đảm không mất dấu tác động và có thể tổng hợp.

### Trường dữ liệu tối thiểu

| Nhóm | Trường | Mục đích |
|---|---|---|
| Định danh | CR ID, tiêu đề, ngày đề xuất, người yêu cầu | Theo dõi duy nhất |
| Nguồn | Requirement ID, gap/defect ID, workshop/test ID | Phân loại nguyên nhân |
| Phạm vi | Quy trình, phân hệ, pháp nhân, wave, địa điểm | Xác định nơi bị ảnh hưởng |
| Nội dung | Baseline hiện tại, thay đổi mong muốn, lý do | Hiểu rõ trước/sau |
| Loại | Clarification, defect, scope, technical, data, operational | Chọn quy trình xử lý |
| Ưu tiên | Bắt buộc, pháp lý/kiểm soát, giá trị, tiện ích | Phân loại quyết định |
| Tác động | Chi phí, lịch, nguồn lực, dữ liệu, tích hợp, quyền, test | Cơ sở ra quyết định |
| Phụ thuộc | CR liên quan, nhóm yêu cầu, hệ thống dùng chung | Phát hiện tác động cộng dồn |
| Phương án | Làm, hoãn, loại, thay quy trình, workaround | So sánh lựa chọn |
| Phê duyệt | Người/cấp duyệt, ngày, điều kiện, ngân sách | Chứng minh thẩm quyền |
| Thực hiện | Owner, work item, version, mốc hoàn thành | Theo dõi delivery |
| Nghiệm thu | Test ID, bằng chứng, sign-off | Đóng CR |
| Lịch sử | Trạng thái, revision, supersedes, lý do | Audit trail |

### Mã định danh và nhóm thay đổi

Dùng mã ổn định như **CR-ERP-026**. Không dùng số dòng Excel làm ID vì bảng có thể sắp xếp. Nếu nhiều CR thuộc cùng một yêu cầu lớn, gắn thêm **Change Cluster ID** hoặc **Parent CR ID**.

Ví dụ:

~~~text
CL-P2P-004: Mở rộng quy trình mua hàng
  CR-021: Thêm trường tham chiếu nhà cung cấp
  CR-024: Thêm rule kiểm tra mã tham chiếu
  CR-027: Thêm mapping vào API WMS/Procurement
  CR-031: Thêm cột đối chiếu vào báo cáo
~~~

Bốn CR có thể được đề xuất ở các thời điểm khác nhau và do các nhóm khác nhau tạo, nhưng cùng một cụm quy trình và có thể tác động lên một interface hoặc cùng một tiêu chí kiểm soát. Change Cluster giúp tổng hợp chúng mà không làm mất tính độc lập của từng quyết định.

## 6. Đo tác động từng CR và tác động cộng dồn

### Đánh giá từng thay đổi

Mỗi CR cần phân tích ít nhất các chiều sau:

| Chiều | Câu hỏi |
|---|---|
| Nghiệp vụ | Quy trình nào thay đổi? Có thêm bước, vai trò, ngoại lệ hay tiêu chí không? |
| Chi phí | Phát triển/cấu hình, license, tư vấn, kiểm thử, đào tạo và vận hành tăng bao nhiêu? |
| Lịch | Có ảnh hưởng đường găng, phụ thuộc, cửa sổ test hoặc cutover không? |
| Nguồn lực | Cần chuyên gia nào, có cạnh tranh với wave khác không? |
| Dữ liệu | Có thêm trường, mapping, làm sạch, migration hoặc đối soát không? |
| Tích hợp | API, batch, event, WMS/MES/bank/CRM có thay đổi không? |
| Phân quyền | Có thêm vai trò, quyền xem/sửa/duyệt hoặc xung đột SoD không? |
| Kiểm thử | Có thêm test case, regression, dữ liệu kiểm thử và thời gian retest không? |
| Vận hành | Monitoring, runbook, hỗ trợ, SLA và nâng cấp có phức tạp hơn không? |
| Hợp đồng | Có thay đổi phạm vi nhà cung cấp, license, bảo hành hoặc trách nhiệm không? |

### Tác động cộng dồn

Không chỉ cộng chi phí. Cần tổng hợp theo:

- **Tổng chương trình:** toàn bộ CR đã duyệt và phần đang xin duyệt.
- **Wave/release:** những thay đổi tác động đến mốc triển khai gần nhất.
- **Quy trình:** P2P, O2C, R2R, Plan-to-Produce, H2R, v.v.
- **Phân hệ và dữ liệu:** master data, finance, inventory, manufacturing.
- **Hệ thống/giao diện:** mỗi API, batch, middleware hoặc đối tác ngoài.
- **Pháp nhân/địa điểm:** yêu cầu riêng và tác động chuẩn hóa dùng chung.
- **Hợp đồng/nhà cung cấp:** phạm vi bổ sung và chi phí theo bên chịu trách nhiệm.
- **Nhóm kiểm soát:** SoD, phê duyệt, tài chính, chất lượng, bảo mật.

Một thay đổi 10 triệu có thể rất nhỏ ở cấp chương trình nhưng là thay đổi lớn đối với một interface trọng yếu. Một thay đổi không tốn tiền vẫn có thể tạo thêm rủi ro hoặc làm mất khả năng nghiệm thu.

### Không cộng trùng các tác động

Khi nhiều CR dùng chung một phần công việc, phải phân biệt:

- **Effort gross:** tổng giờ ước tính của từng CR trước khi tối ưu.
- **Effort shared/reuse:** công việc dùng chung có thể tái sử dụng.
- **Incremental effort:** phần công sức thực sự tăng so với baseline sau khi loại phần trùng.
- **Schedule impact:** tác động đường găng, không nhất thiết bằng tổng ngày công.
- **Cost impact:** chi phí tăng thực tế, không phải tổng mọi ước tính nếu cùng một nguồn lực đã được tính hai lần.

Ngược lại, cũng không được trừ một khoản “reuse” nếu chưa có bằng chứng phần việc dùng chung thật sự được tái sử dụng và không phát sinh kiểm thử bổ sung.

## 7. Đặt ngưỡng kiểm soát nhiều chiều

Ngưỡng giúp quyết định khi nào thay đổi nhỏ phải được tổng hợp và chuyển cấp. **Không có một ngưỡng phổ quát** cho mọi dự án ERP. Chương trình phải quy định trước trong Project Governance/Change Control Plan.

### Ví dụ các ngưỡng tham khảo

| Chiều | Ngưỡng xem xét chuyển cấp minh họa | Vì sao cần theo dõi |
|---|---|---|
| Chi phí | Tổng CR đã duyệt đạt 50% change reserve hoặc dự báo vượt dự phòng | Tránh tiêu hết dự phòng trước giai đoạn test/cutover |
| Lịch | Tác động cộng dồn lên đường găng đạt 10 ngày làm việc | Tránh trễ mốc go-live |
| Tích hợp | Từ 3 interface dùng chung trở lên bị thay đổi trong một release | Rủi ro regression và vận hành tăng |
| Kiểm thử | Số test case tăng trên 20% so với baseline hoặc không đủ thời gian regression | Không hạ chất lượng kiểm thử để giữ lịch |
| Dữ liệu | Bổ sung một nhóm đối tượng migration hoặc thay quy tắc khóa/mapping chung | Tăng rủi ro dữ liệu và đối soát |
| Kiểm soát | Bất kỳ thay đổi nào ảnh hưởng SoD, quyền trọng yếu hoặc hạch toán | Cần chủ kiểm soát xác nhận, bất kể chi phí |
| Phạm vi | Thêm pháp nhân, nhà máy hoặc quy trình end-to-end | Thay đổi quy mô và mô hình vận hành |
| Hợp đồng | Thay đổi trách nhiệm, license, SLA hoặc bảo hành | Có thể phát sinh nghĩa vụ/chi phí dài hạn |

Các ngưỡng trên là ví dụ để thiết kế cơ chế, không phải chuẩn bắt buộc. Doanh nghiệp có thể chọn ngưỡng thấp hơn hoặc cao hơn dựa trên quy mô, rủi ro và quy chế ủy quyền.

### Quy tắc “bất kỳ cổng trọng yếu nào cũng chuyển cấp”

Một CR chỉ có chi phí 2 triệu vẫn cần được xem xét ở cấp phù hợp nếu nó:

- Thay đổi quyền phê duyệt hoặc kiểm soát SoD.
- Thay cách ghi nhận tài chính, thuế hoặc số dư.
- Thay định nghĩa nguồn sự thật hoặc khóa định danh giao dịch.
- Thay đổi dữ liệu nhạy cảm hoặc phạm vi truy cập.
- Tạo đường tích hợp mới ra ngoài tổ chức.
- Ảnh hưởng tiêu chí nghiệm thu hoặc khả năng rollback.

Không dùng ngưỡng chi phí để miễn đánh giá rủi ro bắt buộc.

## 8. Tổng hợp theo cụm để ngăn chia nhỏ CR né phê duyệt

Một lỗi quản trị thường gặp là mỗi CR đều nằm dưới ngưỡng duyệt, nhưng nhiều CR cộng lại vượt quyền của cấp phê duyệt ban đầu. Cần có quy tắc tổng hợp:

1. Gom các CR có cùng **mục tiêu nghiệp vụ, quy trình, interface, đối tượng dữ liệu hoặc nguyên nhân**.
2. Tổng hợp theo **cửa sổ thời gian** được chương trình quy định, ví dụ từ đầu wave đến hết release hoặc toàn bộ giai đoạn baseline.
3. Xem cả CR đã duyệt, CR đang chờ, CR bị tách thành task kỹ thuật và yêu cầu chưa chính thức hóa nhưng đã được giao làm.
4. So sánh với baseline và change reserve; tính phần dự báo còn lại, không chỉ chi phí đã chi.
5. Khi cụm vượt ngưỡng, chuyển cấp đánh giá **toàn cụm**, không chỉ CR cuối cùng.
6. Ghi rõ quan hệ giữa các CR và quyết định tổng thể.

### Không chia nhỏ để lách thẩm quyền

Nếu một yêu cầu “mở rộng P2P đa pháp nhân” được tách thành 8 ticket: trường mới, rule, API, báo cáo, quyền, migration, UAT và training, không thể xem chúng là 8 thay đổi không liên quan nếu cùng một mục tiêu và phụ thuộc. Tổ chức phải đánh giá **tổng tác động theo cụm**.

Tuy nhiên, gom cụm không có nghĩa gộp mất trách nhiệm: mỗi CR vẫn cần owner, mô tả, bằng chứng và trạng thái riêng; quyết định tổng thể chỉ bổ sung cấp đánh giá và phê duyệt phù hợp.

## 9. Quy trình change control từ đề xuất đến đóng

~~~mermaid
flowchart TD
    A["Phát sinh yêu cầu"] --> B["Ghi CR và nguồn yêu cầu"]
    B --> C{"Phân loại"}
    C -->|"Clarification / defect"| D["Quy trình làm rõ hoặc defect"]
    C -->|"Thay đổi phạm vi/kỹ thuật/dữ liệu"| E["Impact assessment"]
    E --> F["Tổng hợp theo cụm và kiểm tra ngưỡng"]
    F --> G{"Có cần chuyển cấp?"}
    G -->|"Có"| H["CCB / cấp có thẩm quyền xem xét"]
    G -->|"Không"| I["Người được ủy quyền xem xét"]
    H --> J{"Quyết định"}
    I --> J
    J -->|"Approve"| K["Cập nhật baseline, ngân sách, lịch và kế hoạch"]
    J -->|"Reject / Defer"| L["Lưu lý do, thông báo và backlog"]
    K --> M["Triển khai có kiểm soát"]
    M --> N["SIT / UAT / regression / đối soát"]
    N --> O{"Đạt tiêu chí?"}
    O -->|"Không"| P["Defect / sửa / retest"]
    P --> M
    O -->|"Có"| Q["Nghiệm thu CR và cập nhật tài liệu"]
~~~

### Bước 1 — Ghi nhận yêu cầu

Ghi CR ID, người đề xuất, mục tiêu, nguồn yêu cầu, quy trình và phạm vi. Không bắt đầu triển khai chỉ dựa vào email hoặc tin nhắn không được ghi vào hệ thống theo dõi.

### Bước 2 — Phân loại

Xác định đó là clarification, defect, change, technical change, data remediation hay operational request. Nếu chưa rõ, chuyển trạng thái **NEEDS_TRIAGE** và chỉ định người phân loại.

### Bước 3 — Phân tích tác động

Solution owner phối hợp với nghiệp vụ, kiến trúc, dữ liệu, tích hợp, bảo mật, kiểm thử, tài chính và vận hành để lượng hóa ảnh hưởng.

### Bước 4 — Tổng hợp và kiểm tra ngưỡng

Kiểm tra CR riêng lẻ và cụm thay đổi; cập nhật tổng chi phí, ngày đường găng, số interface, test case, nguồn lực và các cổng trọng yếu.

### Bước 5 — Phê duyệt đúng thẩm quyền

Cấp có quyền quyết định phương án, ngân sách, lịch và rủi ro. Nếu thay đổi vượt baseline hợp đồng hoặc quyền ủy nhiệm, chuyển cấp theo Project Governance.

### Bước 6 — Cập nhật baseline

Sau phê duyệt, cập nhật phạm vi, requirement, thiết kế, lịch, chi phí, test, migration và cutover. Giữ phiên bản cũ và quan hệ thay thế; không sửa ngược lịch sử.

### Bước 7 — Triển khai và kiểm thử

Chỉ triển khai theo CR được duyệt. Kiểm thử cả chức năng mới và hồi quy các luồng liên quan, nhất là quyền, tích hợp, dữ liệu và hạch toán.

### Bước 8 — Nghiệm thu và đóng CR

Đóng khi tiêu chí chấp nhận đạt, bằng chứng đầy đủ, tài liệu cập nhật và owner xác nhận. CR đã duyệt nhưng chưa triển khai phải ở trạng thái APPROVED/IMPLEMENTING, không phải CLOSED.

## 10. Đánh giá tác động phải theo chuỗi ERP end-to-end

Thay đổi nhỏ ở một điểm có thể ảnh hưởng toàn bộ luồng.

### Quy trình nghiệp vụ

- Thêm trường hoặc trạng thái có làm thay đổi điều kiện chuyển bước không?
- Có ảnh hưởng người tạo, người duyệt, người nhận hàng hoặc kế toán không?
- Có tạo ngoại lệ mới, trường hợp hủy, trả lại hoặc xử lý một phần không?
- Có làm thay đổi SLA hoặc cam kết với khách hàng/nhà cung cấp?

### Dữ liệu và migration

- Trường mới có cần nạp lịch sử hay chỉ phát sinh từ ngày hiệu lực?
- Có cần backfill dữ liệu hiện có?
- Khóa, mapping, UOM, ngày hiệu lực và quan hệ cha–con có đổi?
- Có ảnh hưởng đối soát số dư, số lượng, trạng thái hoặc audit trail?
- Dữ liệu thiếu có tạo blocker cho wave hoặc cutover?

### Tích hợp

- API, batch, event schema hoặc file có thay đổi?
- Hệ thống ngoài có chấp nhận trường mới và phiên bản mới không?
- Có backward compatibility với wave đã go-live?
- Retry, chống trùng, thứ tự sự kiện và xử lý lỗi có còn đúng?
- Có thêm chứng thư, tài khoản dịch vụ, quyền hoặc chi phí đối tác?

### Phân quyền và kiểm soát

- Ai được xem, tạo, sửa, duyệt và gỡ khóa?
- Có phát sinh xung đột SoD?
- Người dùng một pháp nhân có thể truy cập dữ liệu pháp nhân khác?
- Audit trail có giữ người, thời gian, giá trị trước/sau?
- Tài khoản tích hợp có quyền vượt phạm vi cần thiết?

### Kiểm thử, đào tạo và vận hành

- Cần thêm positive, negative, boundary và regression test nào?
- Có cần dữ liệu kiểm thử hoặc môi trường mới?
- Hướng dẫn, đào tạo và runbook nào phải cập nhật?
- Monitoring, SLA và đội hỗ trợ có cần thay đổi?
- Khi lỗi xảy ra có rollback/forward recovery không?

**Một CR chưa có impact assessment cho các chiều liên quan thì chưa đủ điều kiện trình phê duyệt.** Ghi N/A chỉ khi có lý do và người chịu trách nhiệm xác nhận.

## 11. Ví dụ định lượng: tám thay đổi nhỏ trong quy trình P2P

*Tất cả mã, số tiền, số ngày và ngưỡng trong ví dụ này là giả định học tập. Không đại diện cho ngân sách, hợp đồng hoặc quy chế phê duyệt của một doanh nghiệp cụ thể.*

### Baseline và quy tắc ủy quyền giả định

- Wave 1 đã có baseline phạm vi P2P cho một pháp nhân, một luồng mua hàng, nhận hàng và công nợ.
- Change reserve được duyệt: **200 triệu VND**.
- Ngưỡng chuyển cấp nếu tổng thay đổi đã duyệt đạt **50% change reserve**, hoặc tác động đường găng cộng dồn đạt **10 ngày làm việc**.
- Một CR đơn lẻ có thể do Change Manager xử lý nếu chi phí không quá **30 triệu VND**, tác động đường găng không quá **3 ngày**, không thêm pháp nhân và không chạm kiểm soát trọng yếu.
- Các cổng SoD, hạch toán, bảo mật và tích hợp trọng yếu luôn cần chủ kiểm soát/kiến trúc xác nhận, bất kể chi phí.

### Danh sách CR phát sinh

| CR | Nội dung nhỏ | Chi phí tăng (triệu VND) | Tác động đường găng (ngày) | Phụ thuộc nổi bật |
|---|---|---:|---:|---|
| CR-01 | Thêm trường tham chiếu nội bộ trên PR | 18 | 2 | Form, báo cáo |
| CR-02 | Thêm mã tham chiếu nhà cung cấp | 22 | 2 | Vendor master, API |
| CR-03 | Bổ sung cột trên bản in PO | 16 | 1 | Report/template |
| CR-04 | Thêm kiểm tra mã thuế khi phát hành PO | 14 | 1 | Rule, dữ liệu thuế, interface |
| CR-05 | Đính kèm hồ sơ chứng từ qua kho tài liệu | 25 | 3 | DMS/API, quyền |
| CR-06 | Thêm cấp duyệt cho nhóm mua đặc biệt | 20 | 2 | Workflow, SoD, audit |
| CR-07 | Điều chỉnh dung sai nhận hàng | 17 | 2 | WMS, inventory, UAT |
| CR-08 | Thêm báo cáo đối chiếu PO–nhận–hóa đơn | 28 | 3 | ETL, data model, finance |
| **Tổng** | **8 yêu cầu** | **160** | **16** | **5 interface bị tác động** |

Từng CR đều không vượt 30 triệu và không quá 3 ngày theo giả định. Nhưng nếu tất cả nằm trên cùng đường găng và đều là tác động tăng thêm, tổng là **160 triệu VND** và **16 ngày làm việc**.

### Xác định thời điểm phải chuyển cấp

Sau CR-01 đến CR-05:

- Chi phí = 18 + 22 + 16 + 14 + 25 = **95 triệu VND**.
- Tỷ lệ change reserve = 95 / 200 = **47,5%**.
- Tác động đường găng = 2 + 2 + 1 + 1 + 3 = **9 ngày**.

Theo ngưỡng giả định, chưa vượt hai cổng định lượng 50% và 10 ngày, nhưng các tác động về thuế, dữ liệu và tích hợp vẫn phải được chủ chuyên môn xác nhận.

Sau CR-06:

- Chi phí lũy kế = 95 + 20 = **115 triệu VND**.
- Tỷ lệ change reserve = 115 / 200 = **57,5%**.
- Đường găng cộng dồn = 9 + 2 = **11 ngày**.

**Cả hai ngưỡng đều bị vượt** tại CR-06. Vì vậy, CR-06 không thể chỉ được duyệt theo thẩm quyền đơn lẻ. Cần chuyển toàn bộ cụm thay đổi P2P lên cấp có quyền xem xét tổng tác động, kể cả các CR-01 đến CR-05 đã được duyệt trước đó.

Sau cả tám CR:

- Chi phí tăng = **160 triệu VND**, bằng **80%** change reserve.
- Đường găng tăng = **16 ngày làm việc**, nếu các ảnh hưởng nối tiếp trên cùng đường găng.
- Năm interface có thay đổi: vendor API, kiểm tra thuế/tích hợp liên quan, DMS, WMS và ETL/reporting.
- Test case tăng từ **100 lên 140**, tức tăng **40%** so với baseline kiểm thử.

Không thể kết luận dự án vẫn nằm trong ngân sách chỉ vì 160 triệu nhỏ hơn 200 triệu. Cần cộng chi phí vận hành/lưu trữ/giấy phép nếu có, kiểm tra phần dự phòng còn lại và dự báo CR chưa được duyệt.

### Bảng diễn biến tích lũy

| Mốc | Chi phí lũy kế | % reserve | Ngày lũy kế | Quyết định quản trị |
|---|---:|---:|---:|---|
| Sau CR-01 | 18 | 9% | 2 | Theo quyền ủy quyền nếu các cổng chuyên môn đạt |
| Sau CR-03 | 56 | 28% | 5 | Theo dõi cụm và dự báo |
| Sau CR-05 | 95 | 47,5% | 9 | Cảnh báo gần ngưỡng |
| Sau CR-06 | 115 | 57,5% | 11 | **Chuyển cấp toàn cụm** |
| Sau CR-08 | 160 | 80% | 16 | Xem xét lại baseline, lịch và phần dự phòng |

### Điều gì cần làm sau khi vượt ngưỡng?

1. Tạm dừng phê duyệt các thay đổi tùy chọn trong cụm để hoàn thành impact assessment; vẫn xử lý defect nghiêm trọng và yêu cầu bắt buộc theo quy trình riêng.
2. Xác định CR nào thực sự cần cho go-live, CR nào có thể hoãn wave sau, CR nào trùng hoặc có thể giải quyết bằng quy trình.
3. Cập nhật dự báo ngân sách, đường găng, nguồn lực, test effort và chi phí vận hành.
4. Đánh giá năm interface và tác động tới wave đã go-live hoặc sắp cutover.
5. Đề xuất giữ, giảm, chia giai đoạn hoặc loại các CR; trình cấp có thẩm quyền phê duyệt baseline mới.
6. Chỉ tiếp tục triển khai phần đã được duyệt và có owner.

## 12. Đừng nhầm ngày công với tác động đường găng

Một CR có thể cần 5 ngày công của developer nhưng không làm trễ dự án nếu công việc có thể chạy song song và không phụ thuộc đường găng. Ngược lại, một thay đổi chỉ cần 1 ngày cấu hình nhưng phải chờ ngân hàng, nhà cung cấp hoặc cửa sổ kiểm thử có thể làm trễ cutover.

Cần ghi riêng:

- **Effort:** giờ/ngày công của từng vai trò.
- **Elapsed duration:** thời gian thực từ lúc bắt đầu tới lúc hoàn thành, gồm chờ.
- **Critical-path impact:** số ngày thực sự làm dịch mốc cuối theo mạng phụ thuộc.
- **Resource loading:** chuyên gia bị chiếm dụng và ảnh hưởng công việc khác.
- **Test window impact:** thời gian cần thêm để tạo dữ liệu, regression và retest.

Khi nhiều CR tác động cùng một mốc, không cộng ngày một cách máy móc. Lập lại lịch với quan hệ trước–sau, khả năng song song, tài nguyên và cửa sổ kiểm thử. Trong ví dụ định lượng ở phần trước, phép cộng 16 ngày được giả định là tác động nối tiếp trên cùng đường găng để minh họa; lịch thật cần tính lại bằng kế hoạch phụ thuộc.

## 13. Kiểm soát thay đổi trong các giai đoạn khác nhau của ERP

### Khảo sát và fit-gap

- Ghi yêu cầu mới vào backlog phân tích, chưa hứa sẽ thực hiện.
- Phân biệt yêu cầu hiện trạng, yêu cầu mục tiêu và tiện ích mong muốn.
- Chốt nguồn, owner, mức bắt buộc và tiêu chí chấp nhận.
- Không để một yêu cầu mới tự động biến thành phạm vi hợp đồng.

### Thiết kế và cấu hình

- Quản lý phiên bản blueprint, workflow, form, mapping và role.
- Phân biệt cấu hình trong phạm vi với thay đổi nghiệp vụ.
- Lưu ai thay đổi, lý do, tác động và kết quả test.
- Định kỳ tổng hợp cấu hình mới so với baseline, không chỉ xem từng ticket.

### SIT/UAT

- Phân loại defect với yêu cầu mới theo baseline đã ký.
- CR mới phải đánh giá tác động tới test plan, dữ liệu và lịch retest.
- Không đưa thay đổi vào môi trường kiểm thử chính thức nếu chưa có version và phê duyệt thích hợp.
- Khi sửa lỗi, kiểm tra hồi quy các quy trình dùng chung.

### Migration và cutover

- Bổ sung trường hoặc đối tượng dữ liệu phải đánh giá mapping, delta, đối soát và thời gian nạp.
- Thay đổi tiêu chí chốt dữ liệu cần chủ dữ liệu/kế toán xác nhận.
- Không thêm dữ liệu ngoài phạm vi migration ngay trước cutover mà thiếu rehearsal.
- Thay đổi cutover runbook phải được phê duyệt, diễn tập lại nếu ảnh hưởng đường găng hoặc rollback.

### Hypercare và vận hành

- Phân biệt defect bảo hành, yêu cầu vận hành và yêu cầu phát triển mới.
- Theo dõi các workaround tạm và ngày hết hạn.
- Thay đổi sau go-live vẫn cần change control, nhưng theo quy trình release/IT service đã bàn giao.
- Không dùng hypercare để thực hiện một backlog tính năng lớn ngoài phạm vi mà không có phê duyệt và nguồn lực.

## 14. Cấu trúc thẩm quyền và vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Requestor | Mô tả vấn đề, mục tiêu và lợi ích mong đợi |
| Business owner | Xác nhận yêu cầu, ưu tiên và tác động nghiệp vụ |
| Solution owner | Đánh giá phương án, thiết kế và effort kỹ thuật |
| Data owner | Đánh giá trường dữ liệu, mapping, migration và đối soát |
| Integration/architecture owner | Đánh giá API, event, bảo mật, tương thích và phụ thuộc |
| Security/control owner | Xác nhận SoD, quyền, audit và rủi ro kiểm soát |
| Test lead | Đánh giá test effort, regression, môi trường và tiêu chí nghiệm thu |
| PM/PMO | Cập nhật lịch, đường găng, chi phí, cụm CR và báo cáo |
| Change manager | Điều phối triage, kiểm tra ngưỡng, chuẩn bị gói quyết định |
| CCB/decision authority | Phê duyệt, bác, hoãn hoặc chuyển cấp theo quyền |
| Vendor/delivery partner | Ước lượng, cam kết delivery và bảo trì theo hợp đồng |
| Operations owner | Đánh giá monitoring, support, runbook và chi phí vận hành |

### Phân tách trách nhiệm

Người đề xuất không tự phê duyệt thay đổi có tác động tới ngân sách, quyền hoặc kiểm soát của mình. Người phát triển không tự xác nhận nghiệm thu nghiệp vụ. PMO có thể quản lý sổ CR nhưng không mặc nhiên có quyền miễn trừ cổng tài chính hoặc an ninh.

Một CCB có thể gồm sponsor, PM, chủ nghiệp vụ, kiến trúc, tài chính và kiểm soát. Thành phần và quyền biểu quyết phải được xác định trong điều lệ dự án, không tự suy từ chức danh.

## 15. Phương án xử lý khi tổng thay đổi vượt ngưỡng

Khi cụm thay đổi vượt ngưỡng, không phải mọi CR đều phải bị bác. Cần lựa chọn có căn cứ.

| Phương án | Khi phù hợp | Hệ quả cần đánh giá |
|---|---|---|
| **Giữ trong wave hiện tại** | Thay đổi bắt buộc hoặc lợi ích/kiểm soát cần thiết để vận hành an toàn | Ngân sách, lịch, test và baseline mới |
| **Hoãn wave sau** | Không bắt buộc ngày đầu, có cách vận hành hiện tại được duyệt | Chi phí duy trì tạm, migration tương lai, regression |
| **Loại bỏ** | Giá trị thấp, trùng chức năng hoặc không còn phù hợp | Truyền thông, cập nhật requirement và kỳ vọng |
| **Thay đổi quy trình** | Có thể dùng chức năng chuẩn với quy trình hợp lệ hơn | Đào tạo, chính sách, tác động các phòng ban |
| **Tái sử dụng giải pháp** | Nhiều CR có thể gom vào một thiết kế chung | Xác nhận không tạo phụ thuộc/chi phí ẩn |
| **Tăng nguồn lực** | Thay đổi thật sự cần và có thể bổ sung năng lực | Chi phí, onboarding, chất lượng và quản trị nhà cung cấp |
| **Điều chỉnh mốc go-live** | Không đủ thời gian kiểm thử/đối soát an toàn | Hợp đồng, truyền thông, kế hoạch vận hành cũ |
| **Đàm phán lại phạm vi/hợp đồng** | Thay đổi vượt phạm vi thương mại đã ký | Giá, trách nhiệm, SLA, bảo hành và quyền sở hữu |

Không nên dùng “tăng người” như giải pháp mặc định. Với công việc phụ thuộc kiến thức nghiệp vụ hoặc kiểm soát, thêm nhân lực mới có thể tăng thời gian hướng dẫn và rủi ro chất lượng.

## 16. Quản lý thay đổi khẩn cấp và yêu cầu bắt buộc

Có thay đổi phát sinh do yêu cầu pháp lý, lỗ hổng bảo mật, sai hạch toán hoặc sự cố vận hành. Quy trình khẩn cấp có thể rút ngắn thời gian họp nhưng không được xóa trách nhiệm.

Một quy trình khẩn cấp cần:

1. Ghi nhận lý do khẩn cấp và hậu quả nếu không xử lý.
2. Xác định phạm vi tối thiểu để khôi phục kiểm soát.
3. Có người phê duyệt khẩn cấp đúng quyền theo quy chế.
4. Thực hiện kiểm tra tối thiểu phù hợp rủi ro, sao lưu/rollback nếu cần.
5. Ghi log người thay đổi, thời gian, phiên bản và kết quả.
6. Hoàn thiện hồ sơ CR, impact assessment và hậu kiểm trong thời hạn được quy định.
7. Chạy regression và cập nhật baseline/tài liệu.

Một yêu cầu được gắn nhãn “urgent” bởi người dùng không tự động trở thành thay đổi khẩn cấp. Cần phân biệt **khẩn cấp thật** với yêu cầu đến muộn do lập kế hoạch thiếu.

## 17. Đo lường xu hướng scope creep

Dashboard nên hiển thị không chỉ số CR đã đóng mà còn lượng thay đổi đang làm và phần dự báo.

| KPI | Cách tính/ý nghĩa |
|---|---|
| CR mới theo tuần | Số CR được ghi nhận, phân theo loại và nguồn |
| CR được duyệt/từ chối/hoãn | Số lượng và giá trị, không gộp các trạng thái |
| Approved change cost | Tổng chi phí tăng đã được duyệt |
| Pending exposure | Tổng ước tính của CR đang chờ quyết định |
| Forecast at completion | Chi phí dự kiến cuối cùng gồm phần đã duyệt và rủi ro đã nhận diện |
| Change reserve consumption | Chi phí thay đổi đã duyệt / change reserve |
| Cumulative critical-path impact | Tác động ngày lên đường găng theo lịch đã cập nhật |
| Test scope growth | Test case hiện tại so với baseline, phân theo positive/negative/regression |
| Interface change count | Số interface có schema, mapping, logic hoặc security thay đổi |
| Reopened CR | CR đóng nhưng phải mở lại do thiếu tiêu chí hoặc thay đổi |
| Unapproved work | Công việc thay đổi đã bắt đầu trước khi phê duyệt |
| Change aging | Thời gian từ đề xuất đến triage, quyết định và hoàn thành |

### Cách đọc số liệu

- CR mới tăng đột biến gần UAT có thể phản ánh yêu cầu chưa được chốt ở thiết kế.
- Approved change cost thấp nhưng pending exposure cao vẫn là rủi ro.
- CR đóng nhanh nhưng tỷ lệ reopen cao cho thấy tiêu chí nghiệm thu yếu.
- Ít CR nhưng nhiều task không có CR có thể là dấu hiệu scope creep đang bị ghi nhận thiếu.
- Test case tăng mạnh mà lịch không đổi có thể dẫn đến cắt giảm kiểm thử hoặc chất lượng nghiệm thu.

Mỗi KPI cần có kỳ đo, phạm vi, mẫu số, nguồn dữ liệu và người chịu trách nhiệm. Không dùng một tỷ lệ tổng để che thay đổi kiểm soát bắt buộc.

## 18. Mẫu biểu kiểm soát thay đổi

### Mẫu CR tối thiểu

~~~text
CR ID / CHANGE CLUSTER ID:
NGƯỜI ĐỀ XUẤT / NGÀY / NGUỒN YÊU CẦU:
REQUIREMENT / GAP / DEFECT / TEST ID LIÊN QUAN:
BASELINE HIỆN TẠI VÀ PHIÊN BẢN:
MÔ TẢ THAY ĐỔI / LÝ DO / KẾT QUẢ MONG MUỐN:
LOẠI: CLARIFICATION / DEFECT / SCOPE / TECHNICAL / DATA / OPERATIONAL:
QUY TRÌNH / PHÂN HỆ / PHÁP NHÂN / WAVE:
PHƯƠNG ÁN KHÁC ĐÃ XEM XÉT:
CHI PHÍ MỘT LẦN / ĐỊNH KỲ / NGUỒN TÀI TRỢ:
EFFORT / DURATION / CRITICAL-PATH IMPACT:
DỮ LIỆU / MIGRATION / RECONCILIATION:
API / INTERFACE / EXTERNAL DEPENDENCIES:
ROLE / SoD / SECURITY / AUDIT:
SIT / UAT / REGRESSION / TEST DATA:
ĐÀO TẠO / RUNBOOK / HYPERCARE:
TÁC ĐỘNG CỘNG DỒN THEO CỤM / WAVE / CHƯƠNG TRÌNH:
RỦI RO / GIẢ ĐỊNH / PHƯƠNG ÁN ROLLBACK:
KHUYẾN NGHỊ / LÝ DO:
CẤP DUYỆT / NGÀY / ĐIỀU KIỆN:
SOLUTION OWNER / DEADLINE / RELEASE:
TIÊU CHÍ NGHIỆM THU / EVIDENCE / SIGN-OFF:
TRẠNG THÁI / LỊCH SỬ / CR THAY THẾ:
~~~

### Mẫu bảng tổng hợp cụm CR

| Cluster ID | Số CR | Approved cost | Pending exposure | Critical path | Interfaces | Test growth | Gate/rủi ro |
|---|---:|---:|---:|---:|---:|---:|---|
| CL-P2P-004 | 8 | 160 triệu | 0 trong ví dụ | 16 ngày | 5 | +40% | Đã vượt ngưỡng chuyển cấp |

Bảng này là số liệu giả định từ ví dụ ở mục 11. Trong thực tế cần phân biệt chi phí đã cam kết, đã chi, dự báo còn lại và khoản có thể tái sử dụng; không dùng một cột “cost” không rõ ý nghĩa.

### Mẫu biên bản quyết định CCB

~~~text
MEETING / DECISION ID:
CHANGE CLUSTER / CR LIST:
BASELINE VERSION:
CUMULATIVE IMPACT BEFORE / AFTER:
MANDATORY CONTROL GATES:
OPTIONS CONSIDERED:
DECISION: APPROVE / REJECT / DEFER / SPLIT / ESCALATE:
SCOPE APPROVED / OUT OF SCOPE:
BUDGET SOURCE / CHANGE RESERVE REMAINING:
SCHEDULE / MILESTONE / CRITICAL PATH:
DATA / INTEGRATION / SECURITY / TEST IMPACT:
CONDITIONS / RISK OWNER / EXPIRY:
DECISION AUTHORITY / APPROVERS / TIMESTAMP:
BASELINE REVISION / LINKED CR / DELIVERY OWNER:
REVIEW DATE / EVIDENCE REQUIRED:
~~~

## 19. Điều kiện đóng CR và cập nhật baseline

Một CR chỉ được đóng khi:

- Thay đổi đã được phê duyệt đúng thẩm quyền.
- Phạm vi thực hiện khớp nội dung được duyệt.
- Cấu hình, code, interface, mapping và tài liệu đã được cập nhật đúng phiên bản.
- Các test case bắt buộc và regression liên quan đạt.
- Dữ liệu/đối soát đã hoàn tất nếu thay đổi ảnh hưởng dữ liệu.
- Quyền, SoD, audit và bảo mật được xác nhận nếu có tác động.
- Người dùng, vận hành và tài liệu hỗ trợ đã được cập nhật.
- Chủ nghiệp vụ/kiểm soát ký nghiệm thu theo trách nhiệm.
- Chi phí và lịch thực tế được cập nhật vào báo cáo.
- Quan hệ tới requirement, gap, release, defect và quyết định còn truy xuất được.

CR được duyệt nhưng chưa triển khai phải là **APPROVED** hoặc **IMPLEMENTING**. CR triển khai xong nhưng chưa test là **VERIFYING**. Nếu bị từ chối, giữ lý do và ngày; không xóa bản ghi.

### Cập nhật baseline theo revision

Khi một nhóm thay đổi được duyệt, phát hành baseline mới với:

- Mã revision và ngày hiệu lực.
- Danh sách CR được tích hợp.
- Phạm vi/requirement/design/test/schedule/cost được thay đổi.
- Các hạng mục giữ nguyên và lý do.
- Người phê duyệt.
- Tài liệu và môi trường áp dụng.

Không sửa file baseline cũ như thể chưa từng có thay đổi. Lưu lịch sử để khi kiểm toán hoặc điều tra sự cố có thể biết quyết định nào có hiệu lực tại thời điểm giao dịch.

## 20. Những lỗi quản trị thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ xét từng CR riêng lẻ | Không thấy tổng chi phí và trễ lịch | Báo cáo cộng dồn theo cụm, wave và chương trình |
| Chia một thay đổi lớn thành nhiều ticket | Né cấp phê duyệt | Cluster ID, parent CR và tổng hợp theo mục tiêu/phụ thuộc |
| Bắt đầu làm trước khi duyệt | Chi phí chìm và tranh chấp phạm vi | Kiểm soát work authorization |
| Gọi mọi yêu cầu là defect | Nhà cung cấp/đội dự án chịu sai trách nhiệm | Đối chiếu baseline và tiêu chí nghiệm thu |
| Gọi defect là CR | Tính phí hoặc đẩy rủi ro không đúng bên | Quản lý defect theo hợp đồng |
| Chỉ đo chi phí, bỏ qua quyền và dữ liệu | Thay đổi nhỏ tạo rủi ro lớn | Gate chuyên môn độc lập |
| Cộng ngày công thành ngày trễ | Lịch sai và nguồn lực phân bổ sai | Phân biệt effort, duration, critical path |
| Duyệt nhưng không cập nhật baseline | Các nhóm làm theo phiên bản khác nhau | Revision control và thông báo hiệu lực |
| Đóng CR khi code xong | Chưa chứng minh nghiệp vụ đạt | Test, đối soát và sign-off |
| Không ghi workaround hết hạn | Giải pháp tạm tồn tại vĩnh viễn | Owner, expiry date và trigger |
| Không tính phí vận hành dài hạn | TCO bị đánh giá thấp | License, support, storage, monitoring và upgrade |
| Thêm test nhưng không tăng thời gian | Kiểm thử bị rút ngắn hoặc bỏ qua | Cập nhật test plan và lịch regression |
| Bỏ qua tác động tới wave đã go-live | Regression làm gián đoạn vận hành | Impact assessment xuyên wave và release |

## 21. Bài tập vận dụng

### Đề bài

Một dự án ERP có change reserve được duyệt **200 triệu VND**. Quy tắc nội bộ của bài tập yêu cầu chuyển cấp khi chi phí thay đổi lũy kế đạt **50% reserve** hoặc tác động đường găng đạt **10 ngày làm việc**. Từng CR đơn lẻ được phép xử lý theo ủy quyền nếu chi phí không quá 30 triệu và tác động không quá 3 ngày, với điều kiện không chạm cổng kiểm soát trọng yếu.

Tám CR phát sinh:

| CR | Chi phí (triệu VND) | Ngày đường găng |
|---|---:|---:|
| CR-01 | 18 | 2 |
| CR-02 | 22 | 2 |
| CR-03 | 16 | 1 |
| CR-04 | 14 | 1 |
| CR-05 | 25 | 3 |
| CR-06 | 20 | 2 |
| CR-07 | 17 | 2 |
| CR-08 | 28 | 3 |

Giả định cả tám CR cùng một cụm P2P, tác động ngày đều nối tiếp trên cùng đường găng. Các thay đổi còn làm số test case tăng từ 100 lên 140 và tác động tới năm interface. CR-06 bổ sung cấp phê duyệt, cần kiểm tra SoD độc lập.

**Yêu cầu:**

1. Tính chi phí và ngày lũy kế sau CR-05, CR-06 và CR-08.
2. Xác định CR nào khiến cụm thay đổi vượt ngưỡng chuyển cấp; giải thích vì sao không được tiếp tục xét từng CR độc lập.
3. Tính phần trăm change reserve đã dùng sau CR-08 và số tiền còn lại.
4. Đánh giá tác động của test case tăng 40% và năm interface bị thay đổi.
5. Đề xuất cách chia CR thành nhóm bắt buộc cho go-live, có thể hoãn và cần loại bỏ/thay bằng quy trình.
6. Nêu những baseline và hồ sơ phải cập nhật sau khi quyết định.
7. Đề xuất ít nhất bốn tiêu chí để đóng CR.

### Gợi ý tự đối chiếu

- Sau CR-05: chi phí 95 triệu, bằng **47,5%** reserve; đường găng 9 ngày. Chưa vượt hai ngưỡng định lượng giả định.
- Sau CR-06: chi phí 115 triệu, bằng **57,5%** reserve; đường găng 11 ngày. Cả hai ngưỡng đều vượt. Cần chuyển cấp **toàn cụm**, kể cả các CR trước đó.
- Sau CR-08: tổng chi phí 160 triệu, bằng **80%** reserve; còn **40 triệu** nếu chưa có chi phí khác. Tổng tác động đường găng 16 ngày theo giả định nối tiếp.
- Test case tăng 40% cần đánh giá thêm dữ liệu, môi trường, effort và thời gian regression; không được giữ nguyên lịch UAT rồi bỏ test.
- Năm interface phải có danh sách cụ thể, owner, version, schema/mapping, test và kế hoạch tương thích với wave đang chạy.
- CR-06 cần kiểm tra SoD, tuyến duyệt, người tạo/người duyệt, audit trail và negative test, không chỉ tính chi phí.
- Nhóm bắt buộc cần được chứng minh bằng yêu cầu kiểm soát/điều kiện vận hành; nhóm tiện ích có thể hoãn nếu quy trình hiện tại vẫn an toàn và được chấp thuận; yêu cầu trùng hoặc giá trị thấp có thể loại bỏ.
- Baseline cần cập nhật scope, requirements, design, schedule, cost, test, migration/cutover và tài liệu vận hành.
- CR chỉ đóng khi được duyệt, triển khai đúng phiên bản, test/regression đạt, dữ liệu/kiểm soát được xác nhận, có sign-off và lưu dấu vết.

## 22. Checklist kiểm soát thay đổi

### Khi tiếp nhận

- [ ] Có CR ID, người đề xuất, nguồn yêu cầu và mô tả trước/sau.
- [ ] Đã xác định baseline có hiệu lực.
- [ ] Đã phân biệt clarification, defect, scope change, technical change và data remediation.
- [ ] Có quy trình, phân hệ, pháp nhân, wave và hệ thống liên quan.
- [ ] Đã gắn CR vào cluster/parent khi có quan hệ.

### Trước khi phê duyệt

- [ ] Có impact assessment nghiệp vụ, chi phí, lịch, dữ liệu, tích hợp, quyền, test và vận hành.
- [ ] Đã tổng hợp chi phí/effort/đường găng và pending exposure.
- [ ] Đã kiểm tra ngưỡng theo cụm, wave, release và toàn chương trình.
- [ ] Các cổng SoD, bảo mật, tài chính và dữ liệu được chủ chuyên môn xác nhận.
- [ ] Có phương án giữ, hoãn, loại hoặc thay quy trình cùng lý do.
- [ ] Người duyệt có thẩm quyền và nguồn ngân sách được xác định.
- [ ] Điều kiện, owner, deadline và tiêu chí nghiệm thu rõ.

### Trước khi đóng

- [ ] Triển khai đúng nội dung được duyệt và có version.
- [ ] Test dương tính, âm tính, biên và regression liên quan đạt.
- [ ] Dữ liệu, mapping và đối soát hoàn tất nếu bị ảnh hưởng.
- [ ] Tích hợp và quyền được kiểm tra, không phát sinh bypass.
- [ ] Tài liệu, đào tạo, runbook và monitoring đã cập nhật.
- [ ] Baseline và báo cáo chi phí/lịch được revision.
- [ ] Có sign-off và bằng chứng có thể truy xuất.
- [ ] Workaround còn lại có owner, thời hạn và quyết định riêng.

## 23. Ghi nhớ

Scope creep trong ERP thường tích lũy từ nhiều yêu cầu nhỏ, nhiều kênh và nhiều nhóm thực hiện. Kiểm soát hiệu quả cần **baseline rõ, phân loại đúng, sổ CR có mã, gom cụm theo quan hệ, đo tác động nhiều chiều và chuyển cấp theo ngưỡng cộng dồn**. Không dùng chi phí từng CR để bỏ qua tác động lên lịch, dữ liệu, tích hợp, quyền, kiểm thử và vận hành.

Một thay đổi chỉ được triển khai khi có thẩm quyền và nguồn lực phù hợp; chỉ được đóng khi đã kiểm chứng, nghiệm thu và cập nhật baseline. Cách làm này giúp chương trình ERP giữ được phạm vi có kiểm soát, bảo vệ chất lượng end-to-end, minh bạch chi phí và lịch, đồng thời tránh để các cam kết nhỏ biến thành một dự án lớn hơn mà không ai chính thức quyết định.

