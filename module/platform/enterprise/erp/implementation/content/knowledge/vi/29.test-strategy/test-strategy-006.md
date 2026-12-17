# Quản lý defect theo mức nghiêm trọng và tác động nghiệp vụ

## 1. Mục tiêu quản lý defect trong triển khai ERP

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (fit–gap) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Một defect trong ERP có thể ảnh hưởng đến nhiều quy trình nối tiếp: đơn mua tạo công nợ phải trả, phiếu nhập làm tăng tồn kho, hóa đơn cập nhật sổ cái, hoặc giao dịch bán hàng kích hoạt xuất kho và ghi nhận doanh thu.

**Defect (lỗi sản phẩm/phần mềm)** là sai khác có thể tái hiện giữa hành vi thực tế và yêu cầu, thiết kế, quy tắc nghiệp vụ hoặc kết quả được chấp nhận. Defect có thể nằm trong cấu hình, mã nguồn, mapping, dữ liệu, phân quyền, tích hợp, báo cáo, quy trình hoặc tài liệu vận hành.

Quản lý defect là quy trình ghi nhận, phân loại, đánh giá tác động, quyết định xử lý, giao trách nhiệm, sửa lỗi, kiểm thử lại và xác nhận đóng. Mục tiêu không chỉ là giảm số lỗi còn mở, mà là bảo đảm rủi ro nghiệp vụ được hiểu và kiểm soát trước khi phát hành hoặc go-live.

Trong ERP, một lỗi kỹ thuật nhỏ có thể gây hậu quả lớn. Ví dụ, một trường mã thụ hưởng hiển thị sai có thể khiến lệnh thanh toán bị ngân hàng trả; một lỗi hệ số đơn vị tính có thể làm sai tồn kho và giá trị; một rule phân quyền sai có thể làm lộ dữ liệu giữa các pháp nhân. Vì vậy, không thể đánh giá defect chỉ theo số người báo lỗi, số màn hình bị ảnh hưởng hoặc độ khó sửa.

**Nguyên tắc:** Severity phản ánh mức độ tác động của defect; priority phản ánh thứ tự và thời điểm cần xử lý. Hai giá trị phải được đánh giá riêng, có bằng chứng và được rà soát khi phạm vi hoặc thông tin mới thay đổi.

## 2. Phân biệt defect, incident, problem và change

Các khái niệm có liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ trong ERP |
|---|---|---|
| **Defect** | Hành vi hoặc kết quả không đáp ứng yêu cầu đã thống nhất. | Hệ thống tính thuế sai cho một nhóm hóa đơn. |
| **Incident** | Sự cố đang làm gián đoạn hoặc suy giảm dịch vụ. | Người dùng không thể ghi nhận phiếu nhập trong production. |
| **Problem** | Nguyên nhân gốc hoặc điều kiện tiềm ẩn gây ra một hay nhiều incident. | Cấu hình định tuyến kho sai khiến nhiều giao dịch nhập bị lỗi. |
| **Change request** | Yêu cầu thay đổi chức năng, quy tắc hoặc phạm vi đã được duyệt. | Bổ sung phương pháp phân bổ chi phí mới. |
| **Known error** | Vấn đề đã biết nguyên nhân hoặc có workaround được ghi nhận nhưng chưa sửa triệt để. | Một báo cáo chậm do truy vấn chưa tối ưu, đang dùng bản tổng hợp tạm. |

Một incident có thể do defect gây ra, nhưng không phải mọi incident đều là defect. Mất kết nối mạng có thể là sự cố hạ tầng; nếu phần mềm xử lý retry sai và tạo giao dịch trùng, đó còn là defect ứng dụng. Một yêu cầu tính năng mới không phải defect nếu hành vi hiện tại đúng với yêu cầu đã phê duyệt.

Khi tiếp nhận, đội kiểm thử cần xác định:

- Đây là hành vi sai so với baseline hay là yêu cầu mới?
- Có ảnh hưởng đang xảy ra trong production hay chỉ xuất hiện trong môi trường kiểm thử?
- Có cần mở incident để khôi phục dịch vụ song song với defect record không?
- Có dấu hiệu nguyên nhân gốc dùng chung với các lỗi khác không?
- Thay đổi cần thực hiện có vượt phạm vi yêu cầu đã phê duyệt không?

Không đóng defect bằng cách đổi nhãn thành change request chỉ để tránh thống kê lỗi. Nếu yêu cầu thực sự thay đổi, cần giữ liên kết giữa defect/decision và change được phê duyệt.

## 3. Severity và priority là hai quyết định khác nhau

### 3.1. Severity – mức nghiêm trọng

Severity trả lời: **Nếu defect tồn tại, mức độ thiệt hại hoặc rủi ro nghiệp vụ là bao nhiêu?**

Đánh giá severity dựa trên hậu quả đối với:

- Khả năng thực hiện quy trình nghiệp vụ trọng yếu.
- Tính chính xác, đầy đủ và toàn vẹn dữ liệu.
- Số tiền, số lượng, định giá, công nợ và báo cáo tài chính.
- Bảo mật, quyền riêng tư và phân tách nhiệm vụ.
- Nghĩa vụ pháp lý, thuế, kiểm toán và tuân thủ.
- Phạm vi pháp nhân, đơn vị, người dùng và hệ thống liên quan.
- Khả năng phục hồi, đối soát và truy vết.
- Khả năng có workaround an toàn.

Severity không phụ thuộc duy nhất vào số người bị ảnh hưởng. Một defect chỉ ảnh hưởng một giao dịch thanh toán nhưng có thể chuyển tiền sai người nhận vẫn có severity rất cao.

### 3.2. Priority – mức ưu tiên xử lý

Priority trả lời: **Khi nào defect cần được xử lý so với các công việc và rủi ro khác?**

Priority phụ thuộc:

- Thời điểm go-live, cutover, đóng kỳ hoặc hạn nghĩa vụ.
- Quy trình có đang bị chặn hay có workaround an toàn.
- Số lượng giao dịch tích lũy và tốc độ tăng ảnh hưởng.
- Phụ thuộc của các đội hoặc hệ thống khác.
- Thời gian cần để sửa, kiểm thử hồi quy và triển khai.
- Mức độ rủi ro nếu trì hoãn.
- Cam kết SLA và nguồn lực có sẵn.

Một defect severity cao thường cần priority cao, nhưng không phải mọi trường hợp đều giống nhau. Ví dụ, một lỗ hổng quyền nghiêm trọng trong môi trường production có thể cần xử lý ngay; một defect nghiêm trọng trong module chưa nằm trong đợt go-live có thể được cô lập và xử lý trước khi module đó được mở. Việc trì hoãn phải có quyết định rủi ro được phê duyệt, không phải tự hạ severity.

### 3.3. Ma trận Severity tham chiếu

Doanh nghiệp cần thống nhất tên và ngưỡng cụ thể trong test strategy. Bảng sau là một mô hình tham chiếu:

| Mức | Tên | Tiêu chí tác động | Ví dụ ERP |
|---|---|---|---|
| **S1** | Critical | Quy trình trọng yếu bị dừng diện rộng; dữ liệu tài chính/dữ liệu chủ bị sai nghiêm trọng; rủi ro bảo mật hoặc tuân thủ nghiêm trọng; không có workaround an toàn. | Ghi sổ hàng loạt sai tài khoản; lộ dữ liệu giữa pháp nhân; thanh toán trùng hoặc sai người nhận trên diện rộng. |
| **S2** | High | Một quy trình hoặc phân hệ quan trọng bị ảnh hưởng đáng kể; nhiều người/đơn vị không thể hoàn thành nghiệp vụ; dữ liệu sai có thể lan truyền; workaround hạn chế hoặc tốn kém. | Không thể phát hành hóa đơn cho một nhóm công ty; mapping UOM làm sai tồn kho của một plant. |
| **S3** | Medium | Chức năng bị suy giảm hoặc một nhóm giao dịch bị ảnh hưởng nhưng có workaround được kiểm soát; tác động hạn chế và có thể đối soát. | Một báo cáo chi tiết lỗi lọc, nhưng báo cáo thay thế đã được kiểm chứng. |
| **S4** | Low | Ảnh hưởng nhỏ, không làm sai nghiệp vụ hoặc dữ liệu; có thể xử lý theo kế hoạch. | Nhãn trường chưa nhất quán, căn chỉnh màn hình hoặc thông báo trợ giúp chưa rõ. |

Không nên chỉ gán S1 cho lỗi “toàn hệ thống”. Một defect phạm vi hẹp vẫn có thể là S1 nếu gây sai lệch trọng yếu hoặc vi phạm kiểm soát bắt buộc.

### 3.4. Ma trận Priority tham chiếu

| Mức | Tên | Hướng xử lý |
|---|---|---|
| **P1** | Immediate | Xử lý ngay; có thể chặn test cycle, release hoặc go-live; chỉ trì hoãn theo quyết định quản trị rủi ro có thẩm quyền. |
| **P2** | High | Đưa vào chu kỳ sửa gần nhất; xử lý trước mốc nghiệp vụ/release liên quan. |
| **P3** | Normal | Lên kế hoạch theo backlog và capacity; có workaround hoặc phạm vi tác động hạn chế. |
| **P4** | Low | Xử lý khi phù hợp với kế hoạch cải tiến, thường không chặn release nếu được chấp thuận. |

Priority có thể thay đổi khi đến gần cutover, khi số giao dịch ảnh hưởng tăng hoặc khi workaround không còn an toàn. Severity chỉ thay đổi khi có bằng chứng mới làm thay đổi đánh giá hậu quả hoặc phạm vi.

### 3.5. Ví dụ phân biệt severity và priority

| Tình huống | Severity | Priority có thể chọn | Lý do |
|---|---|---|---|
| Lỗi font ở màn hình ít dùng, không ảnh hưởng dữ liệu. | S4 | P4 | Tác động nhỏ và không có hạn nghiệp vụ. |
| Báo cáo quản trị lỗi ở một chỉ tiêu, có báo cáo thay thế đã đối soát. | S3 | P2 nếu cần cho cuộc họp/đóng kỳ gần; nếu không có thể P3. | Hạn sử dụng quyết định thứ tự sửa. |
| Lỗi tính thuế làm sai hóa đơn sắp phát hành cho một pháp nhân. | S1/S2 tùy phạm vi và nghĩa vụ | P1 | Rủi ro tài chính/tuân thủ và mốc phát hành gần. |
| Lỗ hổng cho phép xem dữ liệu lương ngoài phạm vi. | S1 | P1 | Rủi ro bảo mật và dữ liệu cá nhân dù chỉ có một nhóm nhỏ phát hiện. |
| Lỗi tính năng của module sẽ triển khai ở đợt sau, hiện đã cô lập. | S2 | P2/P3 theo kế hoạch | Severity vẫn cao nhưng có thể xếp lịch trước khi module mở. |

Không dùng priority thấp để che severity cao. Nếu chấp nhận trì hoãn, phải ghi lý do, biện pháp cô lập, người phê duyệt, thời hạn và điều kiện kích hoạt lại.

## 4. Đánh giá tác động nghiệp vụ có cấu trúc

### 4.1. Quy trình và mức độ trọng yếu

Xác định defect nằm ở quy trình nào:

- Record-to-Report: ghi sổ, đối chiếu, đóng kỳ, báo cáo.
- Procure-to-Pay: nhà cung cấp, đơn mua, nhận hàng, hóa đơn, thanh toán.
- Order-to-Cash: đơn bán, giao hàng, hóa đơn, thu tiền.
- Plan-to-Produce: kế hoạch, định mức, sản xuất, tiêu hao và thành phẩm.
- Inventory Management: nhập, xuất, chuyển kho, kiểm kê và định giá.
- Hire-to-Retire: hồ sơ nhân sự, chấm công, lương và quyền truy cập.
- Asset Management: ghi tăng, khấu hao, điều chuyển và thanh lý tài sản.

Một defect ở bước đầu có thể ảnh hưởng nhiều bước sau. Ví dụ, mapping vật tư sai có thể tác động MRP, mua hàng, nhận hàng, định giá tồn, sản xuất và báo cáo. Cần lập sơ đồ phụ thuộc thay vì chỉ ghi tên màn hình phát hiện lỗi.

### 4.2. Phạm vi ảnh hưởng

Đánh giá theo các chiều:

- Số người dùng, nhóm và vai trò.
- Số pháp nhân/company code.
- Số plant, warehouse, sales organization hoặc cost center.
- Số giao dịch và số kỳ bị ảnh hưởng.
- Số lượng dữ liệu đã tạo hoặc cập nhật sai.
- Hệ thống downstream nhận dữ liệu sai.
- Khả năng tái hiện và tốc độ phát sinh.

Phân biệt **phạm vi đã quan sát** với **phạm vi có khả năng bị ảnh hưởng**. Nếu một defect do crosswalk dùng chung, các giao dịch khác có thể cùng bị ảnh hưởng dù chưa được phát hiện.

### 4.3. Tác động tài chính và dữ liệu

Định lượng nếu có thể:

- Giá trị giao dịch sai hoặc đang bị chặn.
- Số dư AR/AP, tồn kho, tài sản hoặc GL bị ảnh hưởng.
- Số lượng bản ghi cần sửa/đối soát.
- Kỳ kế toán và báo cáo có nguy cơ sai.
- Chi phí vận hành, phạt, lãi, thất thoát hoặc ảnh hưởng dòng tiền.

Không chỉ ghi “ảnh hưởng tài chính cao”. Nêu số tiền ước tính, phương pháp ước tính, độ tin cậy và dữ liệu còn thiếu. Nếu chưa định lượng được, ghi rõ unknown và giao người xác minh.

### 4.4. Bảo mật, SoD và tuân thủ

Defect có thể cho phép:

- Người dùng xem dữ liệu ngoài company code/plant/department.
- Một người vừa tạo vừa duyệt giao dịch trái SoD.
- Tài khoản dịch vụ truy cập rộng hơn mục đích tích hợp.
- Người dùng export dữ liệu nhạy cảm ngoài chính sách.
- Log hoặc bằng chứng kiểm toán bị thiếu/sửa.
- Dữ liệu cá nhân hoặc tài chính được chuyển đến môi trường không được phép.

Các defect này phải được đánh giá theo hậu quả và nghĩa vụ kiểm soát, không theo số lượng ticket hoặc số người dùng báo cáo.

### 4.5. Workaround và khả năng phục hồi

Một workaround chỉ được coi là giảm tác động khi:

- Có hướng dẫn rõ và đã được kiểm thử.
- Không tạo thêm rủi ro dữ liệu, tài chính, bảo mật hoặc SoD.
- Có người chịu trách nhiệm thực hiện và kiểm tra.
- Có giới hạn phạm vi, số lượng và thời hạn.
- Có cách đối soát, hoàn nguyên hoặc nhập bù.
- Không phụ thuộc vào thao tác thủ công không thể kiểm soát.

Nếu workaround yêu cầu ghi dữ liệu vào bảng ngoài ERP, sửa trực tiếp database hoặc bỏ qua phê duyệt, không được coi là an toàn nếu chưa có phê duyệt và kiểm soát bù chính thức.

## 5. Quy trình tiếp nhận và ghi nhận defect

### 5.1. Thông tin bắt buộc

Một defect record cần đủ thông tin để người khác tái hiện và đánh giá:

| Trường | Nội dung |
|---|---|
| Defect ID | Mã duy nhất, không tái sử dụng. |
| Title | Mô tả ngắn gọn hành vi sai và đối tượng. |
| Summary | Kết quả thực tế so với kết quả mong đợi. |
| Business process | Quy trình, phân hệ và bước nghiệp vụ. |
| Requirement/test case | Yêu cầu, acceptance criteria hoặc test case liên quan. |
| Environment | DEV/TEST/SIT/UAT/PRE-PROD/PROD, tenant/client và cấu hình. |
| Build/config version | Phiên bản phần mềm, transport, cấu hình và mapping version. |
| Preconditions | Dữ liệu, vai trò, trạng thái và điều kiện trước khi chạy. |
| Steps to reproduce | Các bước tái hiện tuần tự, đủ chi tiết. |
| Expected result | Kết quả đúng theo yêu cầu đã duyệt. |
| Actual result | Kết quả thực tế, lỗi hoặc sai lệch. |
| Evidence | Screenshot, log, payload, query result, file và timestamp đã che dữ liệu nhạy cảm. |
| Scope | Người dùng, pháp nhân, plant, giao dịch và hệ thống downstream. |
| Severity/priority | Mức nghiêm trọng và thứ tự xử lý cùng lý do. |
| Workaround | Có/không, hướng dẫn, giới hạn và rủi ro. |
| Owner | Người phân tích, người sửa, người kiểm thử lại và approver nếu cần. |
| Status/history | Trạng thái, thời điểm, người thay đổi và lý do. |

### 5.2. Viết tiêu đề và mô tả có thể hành động

Tiêu đề nên nêu đối tượng, điều kiện và hành vi sai. Ví dụ:

- Tốt: “Company code 2000 – hóa đơn ngoại tệ dùng tỷ giá ngày chứng từ thay vì ngày hạch toán”.
- Chưa đủ: “Tỷ giá lỗi”.
- Tốt: “WMS gửi lại receipt event làm ERP tăng tồn kho hai lần khi ACK bị timeout”.
- Chưa đủ: “Tồn kho không đúng”.

Không đưa dữ liệu cá nhân, số tài khoản hoặc thông tin xác thực đầy đủ vào title/description.

### 5.3. Bằng chứng tái hiện

Đính kèm bằng chứng có thể kiểm tra:

- Ảnh màn hình trước/sau, che dữ liệu nhạy cảm.
- Log ứng dụng, interface ID, correlation ID và timestamp.
- Mã chứng từ, khóa nguồn/đích và dữ liệu thử.
- Request/response đã loại secret và thông tin không cần thiết.
- Bản mapping/cấu hình có version.
- Kết quả truy vấn hoặc báo cáo đối chiếu.

Không chỉ gửi ảnh lỗi mà thiếu bước tái hiện hoặc thiếu dữ liệu tham chiếu. Không sao chép production data vào ticket nếu chưa được phép; dùng dữ liệu giả lập hoặc mask khi có thể.

## 6. Triage và xác nhận defect

### 6.1. Triage là gì?

Triage là bước đánh giá ban đầu để xác định ticket có phải defect không, mức độ tác động, phạm vi, owner, priority và bước xử lý tiếp theo. Triage không nhất thiết tìm được root cause ngay.

Nhóm triage nên có đại diện:

- QA/test lead.
- Business process owner hoặc key user.
- Functional consultant/module lead.
- Technical/integration/data lead khi liên quan.
- Security/Finance/Compliance nếu rủi ro thuộc phạm vi.
- Release manager/PMO khi ảnh hưởng lịch phát hành.

### 6.2. Câu hỏi triage

1. Có thể tái hiện không? Dùng dữ liệu và điều kiện nào?
2. Hành vi mong đợi có trong requirement hoặc quyết định được duyệt không?
3. Lỗi xuất hiện ở build/config nào và có tái hiện ở môi trường khác không?
4. Có giao dịch hoặc dữ liệu production bị ảnh hưởng không?
5. Có thể khoanh vùng theo pháp nhân, vai trò, loại chứng từ hoặc cấu hình không?
6. Có workaround an toàn và đã được kiểm thử không?
7. Có defect tương tự hoặc nguyên nhân dùng chung không?
8. Có cần dừng test, chặn release, cô lập interface hoặc thông báo incident không?

### 6.3. Kết quả triage

Một ticket có thể được phân loại:

- Confirmed defect: có bằng chứng sai khác so với baseline.
- Duplicate: đã có defect khác theo dõi cùng vấn đề; giữ liên kết và bằng chứng mới.
- Not reproducible: chưa tái hiện được; cần thêm log/dữ liệu hoặc theo dõi.
- Not a defect: hành vi đúng theo baseline; giải thích và trích dẫn yêu cầu.
- Change request: cần thay đổi ngoài baseline đã duyệt.
- Environment/data issue: vấn đề do dữ liệu thử, cấu hình môi trường hoặc hạ tầng; vẫn theo dõi đến khi xử lý.

Không đóng “Not reproducible” chỉ vì người sửa không tái hiện được trong môi trường khác. Cần so sánh dữ liệu, role, phiên bản, cấu hình và thời điểm.

## 7. Phân loại severity bằng ma trận tác động

### 7.1. Các chiều đánh giá

Một ma trận đánh giá nên xem xét ít nhất:

| Chiều | Câu hỏi |
|---|---|
| Business criticality | Quy trình có thiết yếu cho hoạt động hoặc nghĩa vụ không? |
| Data integrity | Dữ liệu sai, mất, trùng hoặc không thể đối soát không? |
| Financial impact | Có ảnh hưởng số tiền, định giá, công nợ, thuế hoặc báo cáo không? |
| Security/privacy | Có lộ dữ liệu, vượt quyền hoặc vi phạm SoD không? |
| Compliance/audit | Có vi phạm quy định, thời hạn, lưu trữ hoặc bằng chứng không? |
| Scope | Bao nhiêu pháp nhân, đơn vị, giao dịch và hệ thống bị ảnh hưởng? |
| Duration/recurrence | Lỗi kéo dài, lặp lại hay tích lũy theo thời gian không? |
| Workaround/recovery | Có biện pháp thay thế an toàn và phục hồi được không? |

Không nên cộng điểm máy móc nếu một chiều có thể tạo rủi ro không chấp nhận được. Ví dụ, lộ dữ liệu lương trái phép không thể bị hạ severity chỉ vì số người bị ảnh hưởng ít.

### 7.2. Quy tắc phân loại đề xuất

- Xếp S1 nếu có nguy cơ nghiêm trọng về tính toàn vẹn tài chính/dữ liệu, bảo mật, tuân thủ hoặc quy trình trọng yếu bị dừng mà không có workaround an toàn.
- Xếp S2 nếu quy trình quan trọng bị ảnh hưởng đáng kể, nhiều giao dịch/đơn vị bị chặn hoặc dữ liệu có nguy cơ sai lan rộng nhưng có thể khoanh vùng.
- Xếp S3 nếu tác động giới hạn, có workaround an toàn đã kiểm chứng và có thể xử lý trong kế hoạch.
- Xếp S4 nếu ảnh hưởng nhỏ, không làm sai kết quả nghiệp vụ hoặc kiểm soát bắt buộc.

Nếu chưa đủ thông tin, ghi severity tạm thời cùng giả định và người xác minh. Không tự hạ mức để giữ KPI đẹp.

### 7.3. Severity có thể thay đổi

Severity ban đầu dựa trên thông tin đang có. Cần đánh giá lại khi:

- Phát hiện thêm pháp nhân, plant hoặc giao dịch bị ảnh hưởng.
- Root cause cho thấy lỗi có thể lan sang dữ liệu lịch sử.
- Workaround thất bại hoặc tạo rủi ro mới.
- Có bằng chứng ngân hàng, kiểm toán hoặc hệ thống downstream xác nhận hậu quả.
- Phát hiện lỗ hổng quyền hoặc dữ liệu nhạy cảm.

Mọi thay đổi severity phải lưu người thay đổi, thời điểm, lý do và bằng chứng. Không xóa mức đánh giá ban đầu.

## 8. Ưu tiên xử lý, SLA và điều phối

### 8.1. Xác định priority

Sau khi severity được đánh giá, xác định priority dựa trên urgency và lịch:

- Có chặn test cycle, UAT sign-off hoặc go-live không?
- Có hạn đóng sổ, nộp thuế, trả lương hoặc thanh toán không?
- Số lượng giao dịch đang tích lũy có tăng nhanh không?
- Workaround có giới hạn số lượng hoặc thời gian không?
- Sửa lỗi có cần migration, downtime hoặc phối hợp nhiều bên không?
- Có thể cô lập module hoặc feature flag để giảm tác động không?

Priority phải phản ánh quyết định điều phối, không thay thế severity.

### 8.2. SLA tham chiếu

Tổ chức có thể đặt SLA theo mức và giai đoạn. Ví dụ minh họa:

| Mức ưu tiên | Phản hồi/triage | Kế hoạch xử lý | Cập nhật |
|---|---|---|---|
| P1 | Ngay trong cửa sổ hỗ trợ sự cố | Bắt đầu containment/khôi phục ngay | Cập nhật liên tục theo incident cadence. |
| P2 | Trong ngày làm việc hoặc SLA dự án | Xác định owner và kế hoạch sửa gần nhất | Cập nhật ít nhất mỗi ngày làm việc. |
| P3 | Theo lịch triage định kỳ | Xếp backlog theo capacity và mốc release | Cập nhật theo chu kỳ sprint/test cycle. |
| P4 | Theo kế hoạch cải tiến | Xử lý khi có capacity | Cập nhật khi thay đổi kế hoạch hoặc trước release liên quan. |

Đây không phải SLA bắt buộc cho mọi doanh nghiệp. Cần thống nhất múi giờ, ngày làm việc, thời gian ngoài giờ, thời điểm bắt đầu tính và cách dừng đồng hồ khi chờ thông tin. Với P1 production, SLA incident response có thể khác SLA defect fix.

### 8.3. Phân biệt response, workaround, restore và resolution

- **Response time:** thời gian từ lúc ghi nhận đến khi có người nhận trách nhiệm và phản hồi.
- **Containment time:** thời gian khoanh vùng để ngăn lỗi lan rộng.
- **Restore time:** thời gian khôi phục dịch vụ ở mức chấp nhận được.
- **Resolution time:** thời gian có bản sửa triệt để đã kiểm thử và triển khai.

Một workaround có thể khôi phục dịch vụ trước khi có permanent fix. Báo cáo SLA cần phân biệt các mốc, tránh ghi “đã xử lý” khi chỉ mới có workaround.

## 9. Vòng đời defect và trạng thái

### 9.1. Luồng trạng thái tham chiếu

~~~~mermaid
flowchart TD
    A[New] --> B[Triage]
    B --> C{Confirmed defect?}
    C -- No --> D[Duplicate / Not a defect / Need information]
    C -- Yes --> E[Prioritized and Assigned]
    E --> F[In Progress]
    F --> G[Fixed / Ready for Retest]
    G --> H[Retest]
    H --> I{Passed?}
    I -- No --> J[Reopened]
    J --> F
    I -- Yes --> K[Regression / Impact Check]
    K --> L{Accepted?}
    L -- No --> J
    L -- Yes --> M[Closed]
~~~~

Tên trạng thái có thể khác theo công cụ. Điều quan trọng là mỗi chuyển trạng thái có điều kiện, owner và bằng chứng.

### 9.2. Ý nghĩa trạng thái

| Trạng thái | Điều kiện |
|---|---|
| New | Ticket được ghi nhận, chưa triage. |
| Triage | Đang xác minh, phân loại và đánh giá tác động. |
| Need Information | Thiếu dữ liệu tái hiện hoặc bằng chứng; có người cung cấp và hạn bổ sung. |
| Confirmed | Đã xác nhận là defect so với baseline. |
| Assigned/Prioritized | Có severity, priority, owner và kế hoạch. |
| In Progress | Đang phân tích hoặc sửa. |
| Fixed/Ready for Retest | Bản sửa đã được chuyển đến môi trường kiểm thử, kèm build/config reference. |
| Retest | QA/key user kiểm tra lại theo bước tái hiện. |
| Reopened | Retest thất bại hoặc lỗi tái xuất hiện. |
| Closed | Retest, regression và tiêu chí chấp nhận đạt; có người xác nhận. |
| Deferred/Accepted Risk | Có quyết định trì hoãn/chấp nhận rủi ro, owner, biện pháp và ngày xem xét. |
| Rejected/Not a Defect | Có căn cứ cho thấy hành vi đúng baseline hoặc ticket không phải defect. |

“Fixed” không đồng nghĩa “Closed”. Người sửa không tự đóng defect chỉ vì code/config đã được thay đổi.

### 9.3. Quy tắc reopen

Reopen khi:

- Bước tái hiện vẫn thất bại.
- Lỗi xuất hiện lại ở build/config mới.
- Bản sửa giải quyết triệu chứng nhưng không xử lý nguyên nhân.
- Regression làm hỏng quy trình liên quan.
- Phạm vi ảnh hưởng lớn hơn đánh giá ban đầu.

Khi reopen, giữ lịch sử lần sửa, kết quả retest và bằng chứng mới. Không tạo ticket mới cho cùng defect chỉ để tránh tăng số lần reopen.

## 10. Phân tích nguyên nhân gốc và lựa chọn cách sửa

### 10.1. Phân loại nguyên nhân

Các nhóm thường gặp trong ERP:

- Requirement gap hoặc yêu cầu mơ hồ.
- Cấu hình sai hoặc thiếu.
- Custom code/extension có lỗi.
- Mapping/crosswalk sai.
- Dữ liệu chủ hoặc dữ liệu migration không đạt.
- Interface/API/message lỗi.
- Phân quyền/RLS/SoD sai.
- Hạ tầng, hiệu năng hoặc môi trường.
- Test data hoặc test procedure không phù hợp.
- Vận hành, hướng dẫn hoặc đào tạo chưa đầy đủ.

### 10.2. Phân tích nguyên nhân

Không dừng ở “người dùng nhập sai” hoặc “hệ thống lỗi”. Dùng bằng chứng để xác định:

1. Điều kiện kích hoạt lỗi.
2. Thành phần và rule có liên quan.
3. Tại sao kiểm soát hiện tại không phát hiện sớm.
4. Dữ liệu hoặc giao dịch nào đã bị ảnh hưởng.
5. Có lỗi tương tự ở module/pháp nhân khác không.
6. Cần sửa dữ liệu, cấu hình, code, mapping hay quy trình?
7. Cần biện pháp phòng ngừa tái diễn nào?

Có thể dùng 5 Whys, fishbone hoặc phân tích fault tree. Không coi một kỹ thuật phân tích là bằng chứng; kết luận phải dựa trên log, dữ liệu, cấu hình và tái hiện.

### 10.3. Đánh giá phạm vi fix

Trước khi sửa:

- Xác định component, transport, config object hoặc mapping version.
- Xác định các module và interface phụ thuộc.
- Kiểm tra có thay đổi schema hoặc dữ liệu không.
- Đánh giá backward compatibility.
- Xác định cần chuyển dữ liệu đã sai về trạng thái đúng như thế nào.
- Xác định rollback và tiêu chí dừng.

Không chỉ sửa code để ngăn lỗi phát sinh mới nếu dữ liệu cũ vẫn sai. Cần kế hoạch correction/reconciliation cho dữ liệu đã bị ảnh hưởng.

## 11. Retest, regression và xác nhận đóng

### 11.1. Retest

Retest kiểm tra đúng defect đã được sửa:

- Dùng lại bước tái hiện và dữ liệu kiểm thử phù hợp.
- Xác nhận build/config/mapping version đã cài.
- Kiểm tra kết quả mong đợi và actual result.
- Lưu log, ảnh hoặc kết quả truy vấn.
- Kiểm tra cả trường hợp lỗi ban đầu và điều kiện biên liên quan.

Nếu lỗi không còn tái hiện nhưng môi trường hoặc dữ liệu khác bản ban đầu, cần ghi rõ khác biệt và đánh giá độ tin cậy.

### 11.2. Regression testing

Regression kiểm tra thay đổi không làm hỏng chức năng liên quan. Chọn phạm vi dựa trên impact analysis:

- Cùng module và quy trình.
- Module downstream/upstream.
- Interface và batch job.
- Quyền và phạm vi dữ liệu.
- Báo cáo và đối soát.
- Phân hệ tài chính hoặc kiểm soát liên quan.

Ví dụ sửa hệ số UOM trong mua hàng cần regression nhận hàng, tồn kho, định giá, hóa đơn, MRP và báo cáo tồn. Không chỉ kiểm tra màn hình tạo PO.

### 11.3. Điều kiện đóng defect

Defect chỉ được đóng khi:

- Bản sửa đúng phiên bản và môi trường.
- Retest đạt.
- Regression theo impact analysis đạt.
- Dữ liệu bị ảnh hưởng đã được xử lý hoặc có kế hoạch được phê duyệt.
- Workaround cũ được gỡ hoặc hướng dẫn được cập nhật.
- Tài liệu/config/interface contract có liên quan đã cập nhật.
- Severity/priority cuối và quyết định chấp nhận được ghi nhận.
- Business owner hoặc QA approver xác nhận theo quy trình.

### 11.4. Deferred và accepted risk

Defect chưa sửa trước release chỉ có thể được trì hoãn khi:

- Tác động đã được đánh giá và ghi rõ.
- Có workaround an toàn hoặc đã cô lập chức năng.
- Có owner chịu trách nhiệm.
- Có approver đúng thẩm quyền.
- Có hạn xử lý và ngày đánh giá lại.
- Có điều kiện tự động nâng priority hoặc chặn release nếu rủi ro tăng.

Không dùng trạng thái Deferred để che defect chưa được triage hoặc không có người xử lý.

## 12. Quản lý defect trong các giai đoạn ERP

### 12.1. Unit test và cấu hình

Ở giai đoạn cấu hình/module:

- Gắn defect với config object, transport và requirement.
- Kiểm tra ảnh hưởng đến quy trình liên quan.
- Không đưa thay đổi chưa kiểm thử vào môi trường dùng chung.
- Phân biệt lỗi cấu hình với thiếu dữ liệu test.

### 12.2. SIT – System Integration Test

SIT tập trung luồng xuyên hệ thống:

- Source-target mapping và khóa đối chiếu.
- Retry, timeout, duplicate và event ordering.
- Dữ liệu master/reference và dependency.
- Posting, status và reconciliation.
- Lỗi ở một hệ thống có lan sang hệ thống khác không.

Defect tích hợp cần lưu correlation ID, interface ID, message ID và payload đã mask để truy vết.

### 12.3. UAT – User Acceptance Test

UAT đánh giá quy trình và kết quả theo vai trò người dùng:

- Có hoàn thành được quy trình đầu-cuối không?
- Số liệu và báo cáo có đúng không?
- Người dùng có nhìn thấy dữ liệu đúng phạm vi không?
- Có workaround và hướng dẫn phù hợp không?
- Các lỗi còn mở có ảnh hưởng tiêu chí nghiệm thu không?

Business owner quyết định chấp nhận nghiệp vụ; QA không tự thay thế quyền phê duyệt của owner.

### 12.4. Performance, security và migration testing

- Performance defect cần ghi tải, concurrency, latency, throughput và ngưỡng SLA.
- Security defect cần ghi vector truy cập, dữ liệu/role bị ảnh hưởng và bằng chứng không chứa secret.
- Migration defect cần source key, target key, batch/run ID, mapping version, control totals và reconciliation.
- Data quality defect cần số lượng bản ghi, quy tắc vi phạm, tỷ lệ ảnh hưởng và owner dữ liệu.

### 12.5. Cutover và hypercare

Trong cutover/hypercare:

- Phân biệt defect từ bản phát hành với incident vận hành và dữ liệu phát sinh sau cutover.
- Có kênh triage nhanh và người trực theo module.
- Ghi rõ mốc cut-off, run ID và giao dịch bị ảnh hưởng.
- Cô lập lỗi có nguy cơ nhân bản dữ liệu hoặc thanh toán.
- Theo dõi backlog, tuổi defect và xu hướng reopen.
- Không đóng lỗi chỉ vì hết giai đoạn hypercare; chuyển giao owner và SLA hỗ trợ.

## 13. Quản trị, vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Tester/Reporter | Ghi defect, tái hiện, cung cấp bằng chứng và retest theo phân công. |
| QA/Test Lead | Triage, kiểm tra chất lượng ticket, severity đề xuất, test scope và regression. |
| Business/Process Owner | Xác nhận tác động nghiệp vụ, workaround và chấp nhận rủi ro. |
| Functional Consultant | Phân tích cấu hình và quy tắc nghiệp vụ, đề xuất sửa. |
| Technical/Integration Lead | Phân tích code, API, interface, hiệu năng và triển khai fix. |
| Data Owner/Steward | Đánh giá dữ liệu, mapping, correction và reconciliation. |
| Security/Compliance | Đánh giá quyền, bảo mật, SoD và nghĩa vụ tuân thủ. |
| Defect Owner | Theo dõi từ triage đến fix, retest và đóng. |
| Release Manager/PMO | Điều phối backlog, dependency, lịch và release gate. |
| Steering Committee | Quyết định ngoại lệ, chấp nhận rủi ro lớn và Go/No-Go theo thẩm quyền. |

Mỗi defect phải có một owner chịu trách nhiệm điều phối đến khi đóng hoặc có quyết định deferred/accepted risk. Có thể có nhiều người thực hiện phân tích và sửa nhưng không để ticket vô chủ.

## 14. Defect review và release gate

### 14.1. Nhịp defect review

Nhóm dự án nên tổ chức review theo mức độ:

- P1: theo dõi liên tục trong incident/war room; cập nhật theo cadence đã thống nhất.
- P2: review thường xuyên, kiểm tra blocker và phụ thuộc trước mốc release.
- P3/P4: review theo chu kỳ backlog hoặc test cycle.
- Defect security/data integrity: mời owner chuyên môn và kiểm soát riêng, không đợi cuộc họp backlog thông thường.

Agenda review:

1. Defect mới và ticket thiếu bằng chứng.
2. Thay đổi severity/priority.
3. Defect quá SLA hoặc không có owner.
4. Defect đang chặn test hoặc release.
5. Reopen và lỗi tái diễn.
6. Workaround và rủi ro tồn đọng.
7. Dependency, build và ngày dự kiến fix.
8. Quyết định escalation/Go-No-Go.

### 14.2. Điều kiện release gate

Trước release hoặc go-live, xem xét:

- Không còn defect S1 chưa giải quyết hoặc chưa có quyết định ngoại lệ được phép theo governance.
- Defect S2 có đánh giá, workaround, owner và phê duyệt nếu được phép tồn tại.
- Không còn lỗi critical về tài chính, bảo mật, SoD, dữ liệu hoặc đối soát.
- Retest và regression cho fix đã đạt.
- Dữ liệu migration và control totals đã được xác nhận.
- Interface trọng yếu có retry/reconciliation và monitoring.
- Người dùng có quyền đúng phạm vi.
- Runbook, rollback và support readiness được xác nhận.
- Business owner ký UAT và Steering Committee quyết định Go/No-Go.

Không dùng một con số “defect còn mở” duy nhất làm điều kiện go-live. Mười lỗi S4 có thể chấp nhận theo kế hoạch; một lỗi S1 về thanh toán hoặc quyền truy cập có thể đủ để chặn.

### 14.3. Quyết định ngoại lệ

Nếu chấp nhận một defect chưa sửa:

- Ghi severity, priority và tác động còn lại.
- Mô tả workaround, giới hạn và rủi ro.
- Chỉ rõ đơn vị/giao dịch bị ảnh hưởng.
- Nêu approver và căn cứ thẩm quyền.
- Xác định thời hạn và trigger dừng.
- Ghi cách theo dõi và kế hoạch fix.

Không chấp nhận rủi ro vượt thẩm quyền hoặc vi phạm nghĩa vụ pháp lý chỉ bằng biên bản họp dự án.

## 15. KPI và báo cáo defect

### 15.1. Chỉ số cơ bản

| KPI | Cách tính/ý nghĩa |
|---|---|
| Defect arrival rate | Số defect mới theo ngày/tuần/test cycle. |
| Open defect by severity | Số defect đang mở theo S1–S4. |
| Open defect by priority | Số defect theo P1–P4. |
| Aging | Thời gian defect ở trạng thái mở hoặc từng trạng thái. |
| Mean time to acknowledge | Thời gian trung bình từ tạo ticket đến nhận owner. |
| Mean time to restore | Thời gian từ incident/defect đến khi dịch vụ được khôi phục. |
| Mean time to resolve | Thời gian từ tạo đến khi fix được xác nhận/đóng, theo định nghĩa thống nhất. |
| Reopen rate | Tỷ lệ defect đã retest nhưng bị mở lại. |
| Fix success rate | Tỷ lệ fix vượt retest và regression. |
| Escape rate | Defect phát hiện sau release/go-live so với tổng defect theo phạm vi đo. |
| Duplicate rate | Tỷ lệ ticket trùng, phản ánh chất lượng intake/triage. |
| Workaround usage | Số lượng/thời gian giao dịch xử lý bằng workaround. |

### 15.2. KPI theo tác động nghiệp vụ

Ngoài số ticket, nên theo dõi:

- Số giao dịch và giá trị tài chính bị ảnh hưởng.
- Số pháp nhân/plant/đơn vị bị ảnh hưởng.
- Số lượng bản ghi cần correction.
- Số lỗi dữ liệu đã lan sang downstream.
- Số lỗi bảo mật hoặc SoD.
- Thời gian gián đoạn quy trình trọng yếu.
- Số defect lặp lại cùng root cause.

Không dùng KPI để khuyến khích hạ severity, đóng ticket sớm hoặc chia nhỏ một lỗi thành nhiều ticket. Báo cáo cần công khai định nghĩa, mẫu số, thời điểm chốt và cách xử lý reopened/deferred.

### 15.3. Dashboard defect

Dashboard quản trị nên cho phép lọc theo:

- Severity, priority và trạng thái.
- Module, quy trình, pháp nhân và môi trường.
- Owner, team và vendor.
- Ngày tạo, tuổi defect và SLA.
- Root cause và loại lỗi.
- Release/build/config version.
- Tác động dữ liệu, tài chính, bảo mật và nghiệp vụ.

Nên hiển thị xu hướng và rủi ro tồn đọng, không chỉ biểu đồ số lỗi mở/đóng.

## 16. Ví dụ thực hành: lỗi tính số lượng nhận hàng và ảnh hưởng kế toán

### 16.1. Bối cảnh

Trong SIT, nhóm kiểm thử phát hiện một vật tư mua theo BOX nhưng quản lý tồn kho theo EA. Crosswalk quy định 1 BOX = 12 EA. Đơn mua có 100 BOX; hệ thống nhận hàng ghi tăng 100 EA thay vì 1.200 EA. Lỗi ảnh hưởng đến tồn kho và có thể kéo theo định giá, hóa đơn, MRP và báo cáo.

### 16.2. Phân tích ban đầu

Các bằng chứng cần thu:

- Material ID, PO ID và dòng PO.
- UOM mua, base UOM và hệ số được phê duyệt.
- Mapping version và cấu hình tại môi trường SIT.
- Số lượng đặt, số lượng nhận, số lượng tồn trước/sau.
- Bút toán định giá và tài khoản GL liên quan.
- Plant/storage location/stock status.
- Log nhận hàng và bước xử lý tiếp theo.

Số lượng đúng:

\[
100\ \text{BOX}\times12=1.200\ \text{EA}
\]

Số lượng thực tế được ghi nhận là 100 EA, chênh lệch:

\[
100-1.200=-1.100\ \text{EA}
\]

### 16.3. Đánh giá severity và priority

Nếu lỗi chỉ xuất hiện trong một test dataset cô lập, chưa có dữ liệu production và có thể chặn luồng nhận hàng trước khi ghi sổ, nhóm có thể đề xuất S2 hoặc S3 tùy tiêu chí dự án. Nếu mapping dùng chung cho nhiều vật tư/plant, đã lan vào production hoặc làm sai giá trị tồn kho/báo cáo, severity có thể tăng lên S1/S2.

Priority thường cao trước khi hoàn tất SIT/UAT hoặc trước khi mở nhận hàng production vì lỗi có thể làm sai tồn kho và downstream. Workaround chỉ được chấp nhận nếu đã kiểm thử, giới hạn rõ và có đối soát; không yêu cầu người dùng tự nhân số lượng bằng tay mà thiếu kiểm soát.

### 16.4. Sửa và xác nhận

1. Khoanh vùng vật tư, plant và các giao dịch đã bị ảnh hưởng.
2. Xác định nguyên nhân là sai hệ số, sai chiều mapping hay cấu hình base UOM.
3. Sửa tại crosswalk/config có version và approval.
4. Kiểm tra dữ liệu đã ghi nhận sai; xác định cách reset/đảo hợp lệ trong môi trường test.
5. Retest PO 100 BOX, xác nhận 1.200 EA.
6. Regression nhận hàng, tồn kho, định giá, hóa đơn, MRP và báo cáo.
7. Đối soát số lượng và giá trị; lưu bằng chứng.
8. QA và process owner xác nhận trước khi đóng.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Đánh giá severity theo số người báo lỗi. | Lỗi nghiêm trọng phạm vi nhỏ bị hạ mức. | Đánh giá hậu quả tài chính, dữ liệu, bảo mật và tuân thủ. |
| Dùng priority thay severity. | Defect bị hạ mức để phù hợp lịch. | Ghi hai trường riêng, lý do riêng. |
| Chỉ ghi “hệ thống lỗi”. | Không tái hiện và không tìm được nguyên nhân. | Steps, expected/actual, version và evidence. |
| Đóng defect khi developer báo fixed. | Lỗi chưa được retest hoặc regression. | Chỉ đóng sau QA/business acceptance theo rule. |
| Xem workaround là permanent fix. | Rủi ro tích lũy và lỗi tái diễn. | Ghi giới hạn, owner, expiry và kế hoạch fix. |
| Sửa triệu chứng, không sửa dữ liệu đã sai. | Số dư hoặc giao dịch cũ vẫn sai. | Correction và reconciliation theo phạm vi. |
| Retry giao dịch tích hợp mà không idempotency. | Tạo giao dịch trùng. | Kiểm tra trạng thái gốc và duplicate key. |
| Dùng số defect mở làm tiêu chí go-live duy nhất. | Bỏ qua một lỗi trọng yếu hoặc trì hoãn vô lý nhiều lỗi nhỏ. | Release gate theo severity và tác động nghiệp vụ. |
| Không lưu lịch sử đổi severity/priority. | Không giải thích được quyết định. | Audit trail cho mọi thay đổi và approver. |
| Không có owner cho defect. | Ticket bị treo và không ai chịu trách nhiệm. | Một defect owner xuyên suốt vòng đời. |

## 18. Checklist và bài tập áp dụng

### 18.1. Checklist ghi nhận và triage

- [ ] Defect có ID duy nhất và tiêu đề mô tả hành vi sai.
- [ ] Có requirement/test case hoặc baseline đối chiếu.
- [ ] Có môi trường, build, config và mapping version.
- [ ] Steps to reproduce, expected result và actual result rõ.
- [ ] Evidence đủ để tái hiện, đã mask dữ liệu nhạy cảm.
- [ ] Xác định quy trình, pháp nhân, đơn vị, giao dịch và hệ thống liên quan.
- [ ] Phân biệt defect, incident, problem, change và environment issue.
- [ ] Severity dựa trên tác động dữ liệu, tài chính, bảo mật, tuân thủ và vận hành.
- [ ] Priority dựa trên urgency, deadline, dependency và workaround.
- [ ] Workaround đã được kiểm thử và có giới hạn/owner.
- [ ] Có defect owner, approver và kế hoạch xử lý.

### 18.2. Checklist trước khi đóng

- [ ] Root cause và phạm vi ảnh hưởng đã được xác định đủ.
- [ ] Fix đúng build/config/version đã được triển khai vào môi trường test.
- [ ] Retest đạt theo bước tái hiện.
- [ ] Regression theo impact analysis đạt.
- [ ] Dữ liệu/giao dịch cũ bị ảnh hưởng đã được correction/reconciliation.
- [ ] Workaround cũ được gỡ hoặc cập nhật.
- [ ] Severity/priority cuối và lịch sử thay đổi được lưu.
- [ ] Business owner/QA approver xác nhận theo thẩm quyền.
- [ ] Bằng chứng, release note và tài liệu vận hành được cập nhật.

### 18.3. Bài tập

Trong UAT ERP, nhóm dự án ghi nhận bốn defect:

- **D-01:** Một báo cáo doanh thu hiển thị sai định dạng ngày ở một bộ lọc. Số tiền và dữ liệu giao dịch vẫn đúng; người dùng có báo cáo thay thế đã được xác nhận.
- **D-02:** Một lỗi phân quyền cho phép nhân viên company code 1000 xem chi tiết hóa đơn của company code 2000 qua chức năng export. Chưa phát hiện tải dữ liệu nhưng có thể tái hiện.
- **D-03:** Một interface WMS retry receipt event sau timeout và làm tăng tồn kho hai lần cho một số giao dịch. Có thể khoanh vùng bằng event ID nhưng cần đối soát các bản ghi đã nhận.
- **D-04:** Một nhãn nút trên màn hình chưa đúng thuật ngữ nội bộ, không ảnh hưởng hành vi hoặc dữ liệu.

Các mốc cutover dự kiến còn hai tuần. D-03 đang ảnh hưởng luồng SIT cuối; D-02 liên quan dữ liệu tài chính giữa pháp nhân; D-01 có workaround được xác nhận; D-04 không chặn quy trình.

Hãy trả lời:

1. Đề xuất severity S1–S4 cho từng defect và nêu bằng chứng cần bổ sung.
2. Đề xuất priority P1–P4 theo thời điểm cutover và tác động hiện tại.
3. Defect nào cần chặn test/release cho đến khi có biện pháp an toàn?
4. Workaround nào có thể chấp nhận và cần kiểm soát gì?
5. D-02 và D-03 cần những bước containment, correction và regression nào?
6. Điều kiện nào để đóng từng defect?
7. Dashboard defect nên hiển thị chỉ số nào để ban chỉ đạo quyết định Go/No-Go?

### 18.4. Gợi ý tự đối chiếu

1. D-01 thường S3 hoặc S4 tùy ảnh hưởng báo cáo; D-02 có thể S1 do lộ dữ liệu giữa pháp nhân dù chưa có bằng chứng tải xuống; D-03 thường S1/S2 vì tồn kho bị ghi trùng và có thể lan downstream; D-04 thường S4. Cần xác minh scope, số giao dịch, dữ liệu thực tế và yêu cầu kiểm soát.
2. D-02 và D-03 thường P1 vì liên quan bảo mật/tính toàn vẹn và đang ảnh hưởng luồng kiểm thử; D-01 có thể P2/P3 theo mốc báo cáo; D-04 P4. Priority phải được xác nhận trong triage và có thể đổi theo bằng chứng mới.
3. D-02 cần chặn export/truy cập chéo ngay và không release khi chưa chứng minh RLS/export được thực thi đúng. D-03 cần chặn luồng gây duplicate hoặc có containment idempotent và reconciliation trước khi mở lại. Không dùng số lỗi mở để thay quyết định.
4. D-01 có thể dùng báo cáo thay thế đã đối soát, có owner và thời hạn. D-03 chỉ có thể dùng xử lý thủ công nếu có kiểm soát duplicate, log, đối chiếu từng event và phê duyệt; không tự nhập tồn lần hai.
5. D-02: cô lập export hoặc thu hẹp quyền, rà soát log truy cập, xác định dữ liệu đã lộ, sửa policy tại backend, test report/API/export/cache và recertify. D-03: dừng retry gây tác động, xác định event/receipt đã xử lý, sửa idempotency/dedup, correction tồn kho, retest timeout/ACK loss/replay và regression WMS–ERP–GL/reporting.
6. Mỗi defect cần fix đúng phiên bản, retest, regression, xử lý dữ liệu bị ảnh hưởng, xác nhận business owner/QA và lưu bằng chứng. D-01/D-04 có thể deferred theo quyết định nếu tiêu chí chấp nhận đáp ứng; D-02/D-03 không được đóng chỉ vì đã có workaround tạm.
7. Hiển thị open defects theo severity/priority, tuổi và SLA, quy trình/pháp nhân, dữ liệu/tài chính bị ảnh hưởng, security/SoD, owner, workaround, reopen, release blocker, trạng thái retest/regression và quyết định accepted risk.

**Điểm cần ghi nhớ:** Quản lý defect ERP phải gắn lỗi với quy trình và hậu quả nghiệp vụ. Severity đo mức nghiêm trọng; priority xác định thứ tự xử lý theo urgency và lịch. Một defect chỉ được đóng sau khi fix đã retest, regression và xử lý dữ liệu bị ảnh hưởng. Release gate cần dựa trên rủi ro còn lại, bằng chứng và quyết định của đúng owner, không chỉ dựa trên tổng số ticket còn mở.
