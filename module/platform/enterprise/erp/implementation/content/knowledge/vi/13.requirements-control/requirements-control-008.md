# Đưa nội dung chưa thiết yếu vào backlog sau go-live

> **Chương:** Kiểm soát yêu cầu  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt yêu cầu bắt buộc để go-live, yêu cầu có thể hoãn, lỗi hệ thống, sự cố vận hành và yêu cầu cải tiến phát sinh.
2. Đánh giá mức thiết yếu dựa trên giá trị nghiệp vụ, luật/tuân thủ, rủi ro tài chính, kiểm soát nội bộ, dữ liệu, tích hợp và khả năng vận hành.
3. Đưa một yêu cầu chưa thiết yếu vào backlog sau go-live bằng quyết định có chủ sở hữu, lý do, rủi ro, biện pháp tạm, phụ thuộc và hạn xem xét.
4. Thiết lập quy trình tiếp nhận, phân loại, ưu tiên, phê duyệt, lập kế hoạch release và nghiệm thu backlog.
5. Giữ được phạm vi go-live ổn định mà không biến backlog thành nơi che giấu lỗi nghiêm trọng, nghĩa vụ chưa hoàn thành hoặc nợ kỹ thuật không có kế hoạch.

## 2. Backlog sau go-live là gì?

Trong dự án ERP, khi thiết kế và kiểm thử, các bên thường phát hiện thêm báo cáo, tiện ích, luồng tự động hóa hoặc trường dữ liệu có ích. Không phải nội dung nào cũng cần hoàn thành trước ngày vận hành chính thức. **Backlog sau go-live** là danh mục công việc đã được ghi nhận và đánh giá, nhưng được phê duyệt thực hiện sau khi hệ thống đi vào hoạt động, theo thứ tự ưu tiên và kế hoạch release rõ ràng.

Quyết định hoãn phải trả lời được:

- Vì sao nội dung này chưa cần thiết cho hoạt động an toàn và đúng quy định ở ngày go-live?
- Nếu chưa có, người dùng thực hiện công việc bằng cách nào và kiểm soát nào vẫn được duy trì?
- Rủi ro còn lại là gì, ai chấp nhận và trong bao lâu?
- Khi nào sẽ xem xét lại, phụ thuộc điều kiện nào, ai chịu trách nhiệm đưa vào release?
- Điều kiện nghiệm thu là gì và bằng chứng nào chứng minh đã hoàn tất?

**Backlog không phải thùng chứa mọi thứ chưa xong.** Một lỗi làm sai bút toán, mất dữ liệu, lộ dữ liệu, thanh toán trùng hoặc phá vỡ kiểm soát bắt buộc không được đổi tên thành “cải tiến sau go-live” để giữ lịch triển khai.

### 2.1. Phân biệt các loại công việc

| Loại | Định nghĩa | Cách xử lý |
|---|---|---|
| **Requirement — yêu cầu** | Năng lực hoặc kết quả nghiệp vụ cần có, có tiêu chí chấp nhận | Đánh giá mức thiết yếu và phạm vi |
| **Deferred requirement — yêu cầu hoãn** | Yêu cầu đã được xác nhận nhưng có thể chưa cần ở ngày go-live | Backlog có owner, rủi ro, workaround và thời hạn |
| **Enhancement — cải tiến** | Nâng trải nghiệm, hiệu suất hoặc tiện ích ngoài baseline đã cam kết | Đánh giá giá trị, effort và release |
| **Defect — lỗi** | Hệ thống không hoạt động đúng thiết kế/yêu cầu đã duyệt | Ghi nhận, phân loại severity, sửa và retest |
| **Incident — sự cố** | Gián đoạn hoặc suy giảm dịch vụ đang vận hành | Xử lý theo incident management và SLA |
| **Technical debt — nợ kỹ thuật** | Thỏa hiệp kỹ thuật làm tăng chi phí/rủi ro bảo trì trong tương lai | Ghi nhận, lượng hóa và có kế hoạch trả nợ |
| **Change request — yêu cầu thay đổi** | Đề nghị đổi baseline, quy trình, phạm vi hoặc tiêu chí đã duyệt | Đánh giá tác động và phê duyệt theo change control |
| **Risk acceptance — chấp nhận rủi ro** | Quyết định có thẩm quyền cho phép tiếp tục khi rủi ro còn lại đã được hiểu | Có người duyệt, thời hạn, điều kiện và giám sát |

Một yêu cầu chưa hoàn thành có thể là defect nếu nó đã nằm trong phạm vi cam kết và không đạt tiêu chí nghiệm thu. Cũng có thể là deferred requirement nếu các bên đã phê duyệt rõ ràng việc chuyển nó ra khỏi baseline go-live. **Phân loại phải dựa trên hồ sơ yêu cầu và quyết định thay đổi**, không dựa vào tên gọi do nhóm dự án tự chọn.

## 3. Vì sao cần kiểm soát nội dung hoãn?

ERP là hệ thống liên phòng ban. Thêm một chức năng ngay trước go-live có thể kéo theo thay đổi cấu hình, quyền, dữ liệu, tích hợp, đào tạo và kiểm thử hồi quy. Nếu phạm vi liên tục tăng, nhóm triển khai có thể không đủ thời gian kiểm tra luồng đầu cuối và chuẩn bị người dùng.

Ngược lại, hoãn quá nhiều nội dung có thể khiến:

- Người dùng phải tiếp tục xử lý bằng bảng tính, email hoặc nhập liệu lặp.
- Kiểm soát thủ công tăng tải hoặc phụ thuộc vào một cá nhân.
- Dữ liệu không đồng nhất, báo cáo chậm hoặc khó đối soát.
- Tích hợp tạm thời thiếu giám sát, retry hoặc bằng chứng.
- Người dùng mất niềm tin vì các cam kết sau go-live không được thực hiện.
- Nợ kỹ thuật tích tụ, khiến mỗi lần nâng cấp hoặc mở rộng tốn kém hơn.

Vì vậy mục tiêu là **đưa đúng việc vào đúng thời điểm**, với giới hạn rủi ro và cam kết thực hiện. Một tính năng tiện ích có thể hoãn; một kiểm soát bảo vệ tiền hoặc tính đúng của sổ kế toán thì thường phải có trước khi xử lý giao dịch thật.

## 4. Xác định nội dung bắt buộc trước go-live

### 4.1. Các nhóm điều kiện không được tùy tiện hoãn

Một yêu cầu thường phải được hoàn tất trước go-live nếu thiếu nó có thể khiến doanh nghiệp không thể vận hành hợp pháp, an toàn, chính xác hoặc kiểm soát được.

| Nhóm | Câu hỏi kiểm tra | Ví dụ ERP |
|---|---|---|
| **Pháp lý/tuân thủ** | Có nghĩa vụ pháp luật, thuế, kế toán, hợp đồng hoặc giấy phép phải đáp ứng tại thời điểm vận hành không? | Trường bắt buộc trên chứng từ, báo cáo theo quy định, lưu trữ hồ sơ |
| **Tài chính/kế toán** | Có thể ghi nhận đúng, đối soát và khóa sổ không? | Bút toán AP/AR/GL, thuế, số dư đầu kỳ, kỳ kế toán |
| **Kiểm soát trọng yếu** | Có thể ngăn hoặc phát hiện hành vi gây tổn thất đáng kể không? | Phê duyệt thanh toán, SoD, chặn hóa đơn trùng, quyền sửa dữ liệu ngân hàng |
| **Dữ liệu** | Dữ liệu chủ và giao dịch có đủ đúng để vận hành không? | Mã hàng, UoM, nhà cung cấp, khách hàng, PO mở, tồn kho và công nợ |
| **Quy trình đầu cuối** | Một giao dịch trọng yếu có thể hoàn thành từ đầu tới cuối không? | PR → PO → GR → Invoice → Payment; SO → Delivery → AR |
| **Tích hợp bắt buộc** | Thiếu giao diện có làm mất, trùng hoặc sai dữ liệu cốt lõi không? | WMS gửi GR, ngân hàng nhận lệnh thanh toán, hệ thống hóa đơn |
| **Bảo mật/vận hành** | Có kiểm soát truy cập, sao lưu, giám sát, phục hồi và hỗ trợ cần thiết không? | Role, MFA/SSO theo chính sách, audit log, backup/restore, incident route |
| **Năng lực vận hành** | Có người, quyền, thiết bị và hướng dẫn để xử lý công việc thật không? | Key user, thủ kho, approver, help desk và quy trình dự phòng |

Đây là các **cổng đánh giá** chứ không phải danh sách tính năng cố định cho mọi dự án. Process owner, Finance, Legal/Compliance, Security và IT phải xác định điều kiện nào áp dụng cho pháp nhân, quy trình và kỳ go-live cụ thể.

### 4.2. Nội dung thường có thể cân nhắc hoãn

Nếu quy trình cốt lõi đã vận hành đúng và có cách thay thế an toàn, những nội dung sau có thể được xem xét:

- Dashboard nâng cao, biểu đồ tùy chỉnh hoặc bố cục báo cáo thuận tiện hơn khi báo cáo kiểm soát bắt buộc đã có.
- Tự động gửi nhắc việc bổ sung khi người dùng vẫn theo dõi được hàng đợi và có SLA rõ.
- Tối ưu số bước thao tác hoặc cải thiện giao diện không ảnh hưởng tính đúng của giao dịch.
- Tích hợp phụ trợ chưa cần cho giao dịch ngày đầu, nếu hệ thống nguồn/đích và đối soát tạm vẫn đáp ứng.
- Tự động hóa một báo cáo quản trị có thể lập bằng báo cáo chuẩn đã kiểm chứng.
- Mở rộng quy trình cho đơn vị/pháp nhân chưa thuộc wave hiện tại.
- Chức năng tự phục vụ bổ sung, nếu quy trình hiện tại vẫn có kênh hỗ trợ an toàn.
- Phân tích dự báo hoặc tối ưu nâng cao không phải điều kiện của kiểm soát hay nghĩa vụ vận hành.

**Không thể kết luận một nội dung là không thiết yếu chỉ vì ít người dùng.** Một chức năng chỉ có một người dùng nhưng liên quan duyệt lệnh chi, khóa kỳ hoặc phục hồi dữ liệu vẫn có thể là điều kiện bắt buộc.

### 4.3. Bài kiểm tra quyết định hoãn

Chỉ đưa vào backlog sau go-live khi tất cả câu hỏi dưới đây có câu trả lời được ghi nhận:

1. Yêu cầu đã có mã, mô tả và tiêu chí chấp nhận rõ chưa?
2. Chủ quy trình xác nhận nó không phải điều kiện cần cho luồng cốt lõi ngày go-live chưa?
3. Finance/Legal/Compliance/Security đã xác nhận không có nghĩa vụ bắt buộc bị bỏ sót chưa?
4. Có workaround an toàn, có người thực hiện, thời hạn và bằng chứng không?
5. Rủi ro còn lại đã được đánh giá và người có thẩm quyền chấp nhận chưa?
6. Có phụ thuộc và kế hoạch hoàn thành sau go-live chưa?
7. Việc hoãn có làm sai hợp đồng, baseline, cam kết nghiệm thu hoặc báo giá không?

Nếu thiếu một câu trả lời quan trọng, trạng thái phải là **OPEN / NEED DECISION**, chưa được coi là nội dung đã hoãn hợp lệ.

## 5. Phân loại và ưu tiên trước khi lập backlog

### 5.1. Dùng MoSCoW như công cụ trao đổi

| Nhãn | Ý nghĩa | Cách xử lý |
|---|---|---|
| **Must have** | Thiếu sẽ không đạt mục tiêu, vi phạm nghĩa vụ hoặc không vận hành an toàn | Hoàn tất trước go-live hoặc hoãn go-live/phạm vi giao dịch liên quan |
| **Should have** | Giá trị cao, nhưng có phương án tạm an toàn trong thời gian giới hạn | Ưu tiên release sớm, workaround và risk owner rõ |
| **Could have** | Hữu ích nhưng không ảnh hưởng đáng kể tới hoạt động cốt lõi | Xếp theo giá trị, effort và năng lực sau ổn định |
| **Won't have this release** | Đã quyết định không làm trong release hiện tại | Ghi lý do, phạm vi loại trừ và điều kiện xem xét lại nếu có |

MoSCoW không thay thế đánh giá pháp lý và kiểm soát. Một yêu cầu Must không thể bị hạ thành Could chỉ để đạt tiến độ. Nhãn Won't have this release cũng không đồng nghĩa xóa yêu cầu khỏi hồ sơ; cần giữ lịch sử quyết định để tránh yêu cầu xuất hiện lại mà không có bối cảnh.

### 5.2. Phân tích tác động của việc hoãn

Đánh giá ít nhất sáu chiều:

- **Nghiệp vụ:** giao dịch nào bị ảnh hưởng, số người dùng, tần suất và mùa vụ.
- **Tài chính:** doanh thu, chi phí, công nợ, tồn kho, dòng tiền và nguy cơ sai sổ.
- **Kiểm soát/tuân thủ:** phê duyệt, SoD, audit trail, thuế, bảo vệ dữ liệu.
- **Dữ liệu/tích hợp:** dữ liệu thiếu, nhập lặp, đồng bộ trễ, retry và đối soát.
- **Con người/vận hành:** workload thủ công, kỹ năng, ca trực, phụ thuộc cá nhân.
- **Kỹ thuật/lộ trình:** phụ thuộc module, kiến trúc, nâng cấp, nợ kỹ thuật và thời gian test.

Đừng chỉ ghi “ảnh hưởng thấp”. Hãy nêu rõ **ai chịu ảnh hưởng, loại giao dịch nào, trong bao lâu và điều gì chứng minh workaround đang hoạt động**.

### 5.3. Phân biệt hoãn yêu cầu với hoãn xử lý rủi ro

Một báo cáo quản trị có thể hoãn nếu báo cáo chuẩn đáp ứng yêu cầu bắt buộc. Nhưng nếu báo cáo đó là biện pháp duy nhất phát hiện thanh toán trùng hoặc điều chỉnh tồn bất thường, việc hoãn chức năng có thể đồng nghĩa hoãn một kiểm soát. Khi ấy phải thiết kế **kiểm soát bù trừ tương đương** và kiểm thử trước go-live; nếu không thể chứng minh, yêu cầu không đủ điều kiện hoãn.

## 6. Quy trình quản lý yêu cầu được hoãn

### Bước 1 — Tiếp nhận và định danh

Ghi mã yêu cầu duy nhất, nguồn yêu cầu, người đề xuất, quy trình, đơn vị, phạm vi, lý do, tiêu chí chấp nhận và mốc cần thiết. Nếu yêu cầu đã có trong baseline, ghi rõ mã baseline và phiên bản liên quan.

### Bước 2 — Phân loại

Xác định đây là requirement chưa làm, defect, incident, enhancement, technical debt hay change request. Kiểm tra có yêu cầu trùng, phụ thuộc hoặc đã có giải pháp trong cấu hình hiện tại không.

### Bước 3 — Đánh giá mức thiết yếu

Process owner và các bộ phận kiểm soát xác định Must/Should/Could/Won't. Ghi bằng chứng tại sao thiếu tính năng không làm mất điều kiện vận hành hoặc tuân thủ. Không dùng điểm ưu tiên trung bình để bỏ qua điều kiện bắt buộc.

### Bước 4 — Thiết kế workaround và đánh giá rủi ro

Nếu hoãn, mô tả quy trình tạm: người thực hiện, đầu vào, biểu mẫu, quyền, kiểm tra độc lập, nơi lưu bằng chứng, đối soát, SLA và phương án khi người phụ trách vắng. Đánh giá rủi ro còn lại, điều kiện dừng và thời hạn.

### Bước 5 — Phê duyệt thay đổi baseline

Đánh giá tác động tới phạm vi, lịch, chi phí, hợp đồng, nguồn lực, dữ liệu, tích hợp, kiểm thử và nghiệm thu. Người có thẩm quyền phê duyệt quyết định đưa ra khỏi release go-live. Cập nhật requirement traceability và release scope theo quy trình change control.

### Bước 6 — Đưa vào backlog có kế hoạch

Gắn owner nghiệp vụ, owner kỹ thuật, ưu tiên, phụ thuộc, effort sơ bộ, release mục tiêu, điều kiện bắt đầu, điều kiện nghiệm thu và ngày xem xét. Không để backlog chỉ có tên chức năng mà không có quyết định thực hiện.

### Bước 7 — Xem xét sau go-live và triển khai

Trong hypercare, rà soát ticket và dữ liệu thực tế để xác định ưu tiên có thay đổi không. Trước khi build, làm rõ yêu cầu; sau khi build, kiểm thử chức năng, quyền, dữ liệu và hồi quy; sau triển khai, xác nhận tiêu chí chấp nhận và cập nhật tài liệu vận hành.

~~~mermaid
flowchart TD
    A[Phát hiện yêu cầu chưa hoàn thành] --> B{Defect hoặc incident?}
    B -->|Có| C[Chuyển quy trình defect/incident]
    B -->|Không| D[Phân loại requirement/change/enhancement]
    D --> E{Must have hoặc điều kiện go-live?}
    E -->|Có| F[Hoàn tất trước go-live hoặc điều chỉnh go-live/scope]
    E -->|Không| G[Đánh giá workaround và rủi ro còn lại]
    G --> H{Workaround an toàn và được duyệt?}
    H -->|Không| F
    H -->|Có| I[Phê duyệt thay đổi baseline]
    I --> J[Ghi backlog: owner, ưu tiên, release, acceptance]
    J --> K[Review sau go-live]
    K --> L[Refine, build, test và release]
    L --> M[Xác nhận acceptance và đóng item]
~~~

## 7. Cổng go-live và quyết định không hoãn

### 7.1. Các điều kiện tối thiểu

Trước khi quyết định go/no-go, cần chứng minh:

- Luồng nghiệp vụ trọng yếu chạy đầu cuối với dữ liệu đại diện.
- Số dư, master data, giao dịch mở và mapping đã được đối soát theo tiêu chí.
- Quyền, SoD, phê duyệt, khóa kỳ và audit trail đáp ứng yêu cầu.
- Tích hợp cốt lõi có kiểm soát lỗi, retry và đối soát.
- Báo cáo pháp định/quản trị bắt buộc được kiểm chứng.
- Người dùng chủ chốt, thiết bị, hỗ trợ và phương án dự phòng sẵn sàng.
- Các defect nghiêm trọng đã đóng hoặc có quyết định chính thức theo tiêu chí rủi ro; không ngụy trang thành backlog cải tiến.
- Các rủi ro còn lại có owner, biện pháp, thời hạn và người có thẩm quyền chấp nhận.

### 7.2. Phân loại mức nghiêm trọng của lỗi

| Severity tham khảo | Mô tả | Ví dụ | Cách xử lý |
|---|---|---|---|
| **Critical / Sev 1** | Không thể vận hành luồng cốt lõi, dữ liệu sai nghiêm trọng, rủi ro pháp lý/bảo mật hoặc mất kiểm soát trọng yếu | Ghi trùng thanh toán, lộ dữ liệu pháp nhân, không đối soát được GL | Không go-live phạm vi bị ảnh hưởng cho đến khi khắc phục hoặc có quyết định theo quy chế rủi ro chính thức |
| **High / Sev 2** | Chức năng quan trọng suy giảm, workaround tốn kém hoặc rủi ro đáng kể | Không nhận được GR từ kho chính; phê duyệt PO không áp hạn mức | Ưu tiên khắc phục; chỉ xem xét workaround khi được kiểm soát và phê duyệt |
| **Medium / Sev 3** | Ảnh hưởng giới hạn, có workaround an toàn và không làm sai dữ liệu trọng yếu | Một báo cáo vận hành chậm nhưng báo cáo chuẩn khác đáp ứng | Có thể đưa vào backlog với owner và hạn |
| **Low / Sev 4** | Lỗi hiển thị/tiện ích nhỏ, không ảnh hưởng kết quả hoặc kiểm soát | Nhãn trường chưa thống nhất, bố cục dashboard | Backlog theo giá trị và effort |

Đây là thang tham khảo; tổ chức phải thống nhất định nghĩa, ví dụ và SLA. **Severity của defect** và **priority của backlog** là hai trường khác nhau: một lỗi nghiêm trọng có thể cần xử lý tức thời dù effort cao; một cải tiến giá trị cao có thể có priority cao nhưng không phải defect.

### 7.3. Quyết định theo phạm vi giao dịch

Nếu một phần ERP chưa sẵn sàng, có thể cân nhắc **giới hạn phạm vi go-live** thay vì đưa chức năng bắt buộc vào backlog. Ví dụ chỉ mở kho đã hoàn tất kiểm kê và UAT, tạm chưa mở kho thuê ngoài có tích hợp chưa đạt. Quyết định này cần đánh giá tác động liên phòng ban, hợp đồng, kế hoạch vận hành và phê duyệt chính thức. Không được để đơn vị tự ý tiếp tục giao dịch ngoài hệ thống mà không có kiểm soát.

## 8. Governance và trách nhiệm quản lý backlog

| Vai trò | Trách nhiệm |
|---|---|
| **Business requester** | Nêu vấn đề, giá trị, người dùng, điều kiện cần và ví dụ |
| **Product/Process Owner** | Xác nhận nhu cầu, tiêu chí chấp nhận, mức thiết yếu và kết quả nghiệp vụ |
| **Project Manager/PMO** | Quản lý baseline, change request, phụ thuộc, lịch và quyết định go-live |
| **Solution Architect** | Đánh giá kiến trúc, module, tích hợp, nợ kỹ thuật và ảnh hưởng nâng cấp |
| **Finance/Control/Legal/Security** | Xác nhận rủi ro, nghĩa vụ, kiểm soát bù trừ và giới hạn không thể hoãn |
| **Backlog Owner** | Làm rõ, ưu tiên, duy trì trạng thái, release mục tiêu và phụ thuộc |
| **Delivery Lead/Developer** | Ước lượng, thiết kế, phát triển, kiểm thử và tài liệu kỹ thuật |
| **Test Lead/Key User** | Xác nhận kịch bản, dữ liệu, UAT, hồi quy và nghiệm thu |
| **Service Owner/Operations** | Tiếp nhận vận hành, giám sát workaround, SLA và hỗ trợ sau release |
| **Steering Committee/Change Authority** | Phê duyệt thay đổi lớn, ngân sách, rủi ro và quyết định go/no-go theo thẩm quyền |

Không phải mọi backlog item đều cần Steering Committee. Thiết lập ngưỡng phê duyệt: cải tiến nhỏ do product owner quyết; thay đổi baseline, kiểm soát, hợp đồng hoặc chi phí lớn cần cấp cao hơn. Nhưng **rủi ro pháp lý, bảo mật và kiểm soát trọng yếu** phải được chuyển đúng người có thẩm quyền bất kể effort hay giá trị điểm số.

### 8.1. Quy tắc ownership

- Mỗi item có **một owner nghiệp vụ chịu trách nhiệm cuối cùng**.
- Có owner kỹ thuật khi cần thiết kế hoặc thay đổi hệ thống.
- Workaround có người thực hiện và người soát xét độc lập khi kiểm soát yêu cầu.
- Có ngày xem xét lại, không để trạng thái “sẽ làm sau” vô thời hạn.
- Khi owner nghỉ/chuyển việc, phải bàn giao quyết định và bằng chứng.
- Khi item bị hủy hoặc thay bằng giải pháp khác, ghi lý do và liên kết item thay thế.

## 9. Ưu tiên backlog một cách minh bạch

### 9.1. Tiêu chí sắp xếp

Sau khi loại những nội dung bắt buộc phải xử lý trước go-live, các item còn lại có thể xếp theo:

- Giá trị nghiệp vụ hoặc thời gian/công sức tiết kiệm được.
- Mức giảm rủi ro vận hành, dữ liệu hoặc kiểm soát còn lại.
- Mức cấp bách theo mùa vụ, hợp đồng, deadline hoặc phụ thuộc.
- Số người dùng/quy trình/đơn vị được hưởng lợi.
- Effort, chi phí, độ phức tạp và rủi ro thay đổi.
- Khả năng hoàn thành và kiểm thử mà không làm ảnh hưởng vận hành ổn định.

### 9.2. Mô hình điểm minh họa

Có thể dùng công thức để hỗ trợ workshop:

\[
\text{Priority Score} =
\frac{3V + 4R + 2U + 2D}{E}
\]

Trong đó:

- **V — Business Value (1–5):** giá trị nghiệp vụ.
- **R — Risk Reduction (1–5):** mức giảm rủi ro còn lại.
- **U — Urgency (1–5):** mức cấp bách.
- **D — Dependency/Reach (1–5):** mức phụ thuộc hoặc số đơn vị bị ảnh hưởng.
- **E — Effort (1–5):** nỗ lực tương đối; 5 là lớn.

Trọng số chỉ là **ví dụ**. Nhóm dự án phải thống nhất thang đo trước khi chấm. Điểm cao hơn thường được xem xét trước, nhưng không thay thế điều kiện bắt buộc, ngày pháp lý, năng lực release hoặc phụ thuộc kỹ thuật. Không chấm điểm dựa trên cảm tính của một người; ghi lý do và bằng chứng.

### 9.3. Ví dụ so sánh ba backlog item

| Item | V | R | U | D | E | Điểm xấp xỉ |
|---|---:|---:|---:|---:|---:|---:|
| BL-01: Dashboard mua hàng nâng cao | 4 | 1 | 2 | 3 | 2 | **13,0** |
| BL-02: Nhắc tự động PO chờ duyệt quá SLA | 3 | 3 | 4 | 4 | 2 | **18,5** |
| BL-03: Giao diện tự phục vụ nhà cung cấp | 4 | 2 | 2 | 4 | 5 | **6,4** |

Ví dụ tính BL-02: (3×3 + 4×3 + 2×4 + 2×4) / 2 = **18,5**. Các điểm là giả định để minh họa cách xếp hạng; không chứng minh item này được phép hoãn hay đã đủ điều kiện release. Nếu nhắc duyệt là kiểm soát bắt buộc của một giao dịch rủi ro cao, phải thiết kế kiểm soát thay thế trước go-live, không dùng điểm số để hoãn.

## 10. Thiết kế backlog register có thể vận hành

Một backlog register cần đủ trường để người khác hiểu quyết định và tiếp tục công việc mà không phải hỏi lại từ đầu.

| Trường | Nội dung |
|---|---|
| **Backlog ID** | Mã duy nhất, ví dụ BL-ERP-001 |
| **Requirement/CR ID gốc** | Mã yêu cầu baseline hoặc change request |
| **Tiêu đề/mô tả** | Vấn đề, hành vi mong đợi, quy trình và phạm vi |
| **Nguồn đề xuất** | Người/đơn vị, ngày, lý do |
| **Phân loại** | Deferred requirement, enhancement, defect, technical debt… |
| **MoSCoW/priority** | Nhãn và điểm, kèm giải thích |
| **Impact/risk** | Đơn vị, người dùng, giao dịch, tài chính, kiểm soát và tuân thủ |
| **Workaround** | Cách xử lý tạm, người thực hiện, người soát xét, SLA, bằng chứng |
| **Risk owner/approval** | Người chấp nhận rủi ro, thẩm quyền và ngày duyệt |
| **Dependencies** | Dữ liệu, module, API, nhà cung cấp, chính sách, các item khác |
| **Effort/cost** | Ước lượng, giả định, nguồn lực và ngân sách |
| **Release target** | Wave/release mục tiêu hoặc ngày review |
| **Acceptance criteria** | Điều kiện PASS đo được |
| **Test/traceability** | SIT/UAT, regression, tài liệu và requirement link |
| **Status** | New, triaged, approved, planned, in progress, blocked, tested, released, closed |
| **Decision history** | Ai quyết định, ngày, lý do, phiên bản và thay đổi |

### 10.1. Ví dụ một backlog item

| Trường | Giá trị minh họa |
|---|---|
| Backlog ID | BL-ERP-002 |
| Tiêu đề | Tự động gửi nhắc PO chờ duyệt quá SLA |
| Requirement gốc | CR-ERP-041, được duyệt đưa ra khỏi scope go-live |
| Phân loại | Deferred requirement / automation enhancement |
| Lý do hoãn | Workflow duyệt và danh sách PO chờ đã hoạt động; nhắc tự động chưa cần cho ngày đầu |
| Mức ưu tiên | Should have |
| Workaround | Buyer và approver xem hàng đợi mỗi ngày; PMO theo dõi PO quá SLA; lưu log xử lý |
| Risk owner | Procurement Process Owner |
| Thời hạn xem xét | Sau 4 tuần vận hành hoặc sớm hơn nếu tỷ lệ quá SLA vượt ngưỡng |
| Release mục tiêu | Release 1 sau hypercare, tùy review |
| Acceptance | Nhắc đúng người, đúng PO, đúng SLA; không gửi trùng; có log gửi/lỗi và tùy chọn xử lý |
| UAT | Case trong hạn, quá hạn, đã duyệt, bị từ chối, người thay thế, email lỗi |
| Trạng thái | Approved for backlog |

Điều kiện quan trọng là **workflow duyệt hiện tại đã hoạt động và được kiểm thử**. Nếu thiếu chức năng duyệt hoặc không biết PO nào đang chờ, BL-ERP-002 không thể thay thế yêu cầu kiểm soát bắt buộc.

## 11. Tổ chức backlog review và release sau go-live

### 11.1. Nhịp review

Một nhịp quản lý tham khảo:

- **Hypercare hằng ngày:** rà soát defect/incident, vấn đề quyền, dữ liệu và workaround có thể ảnh hưởng giao dịch.
- **Backlog triage hằng tuần:** phân loại item mới, loại trùng, làm rõ yêu cầu, cập nhật owner/risk/dependency.
- **Prioritization định kỳ:** product/process owner và delivery lead thống nhất thứ tự, effort và release capacity.
- **Release planning theo chu kỳ:** chốt scope, kiểm thử, dữ liệu, truyền thông, lịch triển khai và rollback.
- **Review sau release:** xác nhận acceptance, tác động, ticket phát sinh và đóng item.

Không đưa tất cả ticket hypercare vào backlog sản phẩm. Incident cần khôi phục dịch vụ; defect cần xử lý theo severity; backlog chứa những công việc được phép lập kế hoạch sau khi đã phân loại.

### 11.2. Vòng đời backlog item

| Trạng thái | Điều kiện chuyển |
|---|---|
| **New** | Đã ghi nhận đề xuất, còn chờ phân loại |
| **Triaged** | Đã xác định loại, phạm vi, owner sơ bộ và trùng lặp |
| **Needs decision** | Cần owner nghiệp vụ/kiểm soát quyết định mức thiết yếu hoặc rủi ro |
| **Approved for backlog** | Có quyết định hoãn, workaround, owner, hạn review và acceptance |
| **Ready** | Đã làm rõ yêu cầu, dependency, thiết kế, effort và test data |
| **Planned** | Được chọn vào release có capacity và nguồn lực |
| **In progress** | Đang thiết kế/xây dựng |
| **Blocked** | Thiếu phụ thuộc hoặc quyết định; có owner xử lý |
| **In test** | Đã build, đang SIT/UAT/regression |
| **Released** | Đã triển khai lên môi trường vận hành |
| **Closed** | Owner xác nhận acceptance, tài liệu và vận hành đã cập nhật |
| **Rejected/Cancelled** | Không làm; có lý do và người quyết định |

Một item có thể bị trả về Ready hoặc In progress nếu test không đạt. Không chuyển thẳng từ Planned sang Closed chỉ vì nhà cung cấp báo đã hoàn thành code.

### 11.3. Điều kiện đưa vào một release

Trước khi chọn backlog item vào release, cần:

- Yêu cầu và tiêu chí chấp nhận đã rõ.
- Chủ quy trình, người dùng, quyền và dữ liệu thử đã được xác định.
- Dependency và ảnh hưởng đến các module/đơn vị khác đã đánh giá.
- Effort, năng lực đội triển khai và cửa sổ release đã xác nhận.
- Kế hoạch regression, SIT/UAT và người ký nghiệm thu đã thống nhất.
- Tài liệu, đào tạo, hỗ trợ và kế hoạch rollback phù hợp.

Release nhỏ vẫn có thể tác động rộng nếu sửa global template, quyền, tích hợp hoặc dữ liệu dùng chung. Không được bỏ kiểm thử chỉ vì item được gọi là “enhancement”.

## 12. Workaround sau go-live: điều kiện và kiểm soát

### 12.1. Workaround cần được thiết kế như quy trình tạm

Một workaround an toàn phải có:

1. **Phạm vi:** giao dịch/đơn vị nào được áp dụng, trường hợp nào không được áp dụng.
2. **Người thực hiện:** vai trò, người thay thế và quyền được phép.
3. **Các bước:** đầu vào, biểu mẫu, nguồn dữ liệu, trình tự và thời hạn.
4. **Kiểm soát:** người soát xét độc lập, đối chiếu, ngưỡng và bằng chứng.
5. **Lưu trữ:** nơi giữ file/chứng từ, quyền truy cập, phiên bản và thời hạn lưu.
6. **Giám sát:** owner, SLA, số lượng tồn, báo cáo quá hạn và escalations.
7. **Điều kiện dừng:** khi nào phải dừng giao dịch hoặc xin phê duyệt mới.
8. **Ngày hết hạn:** thời điểm review/loại bỏ workaround.

Không dùng tài khoản dùng chung, file không kiểm soát phiên bản hoặc trao đổi chat không lưu bằng chứng để xử lý giao dịch tài chính trọng yếu.

### 12.2. Ví dụ: báo cáo quản trị chưa tự động

Nếu dashboard chi tiết theo nhóm hàng chưa sẵn sàng, doanh nghiệp có thể tạm dùng báo cáo tồn chuẩn và file tổng hợp có kiểm soát, nếu:

- Chỉ tiêu, nguồn dữ liệu và công thức đã được Controller xác nhận.
- File có owner, quyền truy cập, thời điểm trích xuất và phiên bản.
- Tổng số liệu đối chiếu với báo cáo tồn và sổ kế toán.
- Có người soát xét trước khi sử dụng trong quyết định quản trị.
- Không dùng file tạm để thay báo cáo pháp định hoặc kiểm soát bắt buộc.
- Có ngày hết hạn và backlog item để tự động hóa nếu giá trị được xác nhận.

### 12.3. Ví dụ: tích hợp chưa hoàn thành

Nếu giao diện tự động giữa hệ thống vận tải và ERP chưa sẵn sàng, có thể dùng file trao đổi tạm **chỉ khi** quy trình đó được phê duyệt, có ID giao dịch duy nhất, đối soát số lượng, người gửi/người nhận, xác nhận thành công, xử lý retry và lưu dấu vết. Nếu không có cách ngăn gửi trùng hoặc đối soát giao hàng, việc hoãn tích hợp có thể không an toàn cho luồng vận hành đã chọn.

## 13. Theo dõi backlog và ngăn việc hoãn vô thời hạn

### 13.1. Chỉ số quản trị

| KPI | Cách đo | Điều cần đọc cùng |
|---|---|---|
| **Backlog aging** | Số ngày từ lúc item được approved for backlog đến hiện tại | Priority, risk, release target và lý do chờ |
| **Overdue items** | Số item quá ngày review/target | Owner, dependency và quyết định escalations |
| **Backlog throughput** | Số item đóng trong kỳ | Độ phức tạp và giá trị, tránh chỉ chạy theo số lượng |
| **Carry-over rate** | Item đã planned nhưng chuyển sang release sau / tổng item planned | Nguyên nhân estimate, capacity, defect và thay đổi scope |
| **Workaround volume** | Số giao dịch/công việc đang xử lý tạm | Lỗi, sai sót, giờ công và kiểm soát |
| **Workaround exceptions** | Số lần workaround không theo quy trình hoặc quá SLA | Risk owner, nguyên nhân và điều kiện dừng |
| **Reopened rate** | Item đã đóng nhưng mở lại / item đóng | Chất lượng acceptance và test |
| **Requirement coverage** | Yêu cầu có test/evidence/owner / yêu cầu trong phạm vi | Các yêu cầu chưa được truy vết |

Không dùng số backlog giảm làm KPI duy nhất. Một đội có thể đóng nhiều item nhỏ nhưng để tồn tại một kiểm soát quan trọng chưa được khắc phục. Cần báo cáo theo **mức rủi ro, tuổi backlog, giá trị và mức sử dụng workaround**.

### 13.2. Cơ chế rà soát và đóng

- Review item quá hạn và item chưa có owner mỗi tuần.
- Mỗi tháng rà soát rủi ro còn lại, workaround, chi phí và khả năng thay đổi ưu tiên.
- Khi release mục tiêu bị lỡ, phải phê duyệt ngày mới hoặc phương án khác; không tự kéo dài risk acceptance.
- Khi workaround không còn an toàn hoặc volume vượt ngưỡng, kích hoạt điều kiện dừng/escalation.
- Khi item không còn giá trị, hủy bằng quyết định có lý do và cập nhật traceability.
- Khi hoàn tất, owner xác nhận kết quả, tài liệu, quyền, dữ liệu, hướng dẫn và KPI vận hành đã cập nhật.

## 14. Ví dụ tổng hợp: chọn nội dung đưa vào backlog sau go-live

> **Tình huống giả định:** Công ty phân phối An Phú chuẩn bị go-live ERP cho một pháp nhân, hai kho. Trong giai đoạn UAT và cutover rehearsal, nhóm dự án còn bốn nội dung. Dữ liệu bên dưới chỉ để thực hành quyết định scope.

| ID | Nội dung còn lại | Hiện trạng | Tác động nếu chưa có |
|---|---|---|---|
| **REQ-01** | Kiểm soát PO vượt hạn mức và phê duyệt độc lập | Workflow cơ bản chưa chặn người tạo tự duyệt | Rủi ro mua ngoài thẩm quyền, thiếu SoD |
| **REQ-02** | Dashboard phân tích mua hàng theo nhóm hàng và nhà cung cấp | Báo cáo chuẩn đã có tổng PO, giá trị và trạng thái; dashboard nâng cao chưa xong | Phân tích sâu chậm hơn, không cản giao dịch |
| **REQ-03** | Cảnh báo tự động khi PO chờ duyệt quá 24 giờ | Danh sách PO chờ có thể xem; PMO/Buyer đang rà soát mỗi ngày và lưu log | Có thể trễ xử lý nếu không theo dõi đúng SLA |
| **REQ-04** | Tự phục vụ nhà cung cấp để tra cứu trạng thái PO/hóa đơn | Hiện tại AP/Mua hàng trả lời qua kênh hỗ trợ có kiểm soát | Tăng tải hỗ trợ, chưa ảnh hưởng ghi nhận giao dịch |

### 14.1. Đề xuất phân loại

| ID | Phân loại | Quyết định trước go-live | Điều kiện |
|---|---|---|---|
| REQ-01 | **Must have / control gap** | Không đưa vào backlog như cải tiến; phải khắc phục trước khi cho phép loại giao dịch liên quan | UAT âm tính chứng minh người tạo không tự duyệt; role và audit log đạt |
| REQ-02 | **Could have / enhancement** | Đưa backlog | Báo cáo chuẩn đáp ứng kiểm soát và báo cáo bắt buộc; có owner dashboard |
| REQ-03 | **Should have / deferred automation** | Có thể hoãn nếu workaround được phê duyệt và giám sát | Buyer/PMO rà soát hằng ngày, lưu log, có escalation khi quá SLA |
| REQ-04 | **Could have / service enhancement** | Đưa backlog | AP/Mua hàng có kênh hỗ trợ, SLA và quyền truy cập dữ liệu an toàn |

Điểm quan trọng: REQ-01 không thể hoãn chỉ vì sửa workflow tốn thêm thời gian. Nếu không thể hoàn thành, ban dự án phải **điều chỉnh phạm vi giao dịch, hoãn go-live hoặc có biện pháp kiểm soát bù trừ đủ mạnh được cấp có thẩm quyền phê duyệt**; không được coi một kiểm soát chưa có là tiện ích.

### 14.2. Workaround và mốc xem xét

| ID | Workaround | Owner | Mốc xem xét/điều kiện dừng |
|---|---|---|---|
| REQ-02 | Dùng báo cáo chuẩn và file phân tích có kiểm soát | Procurement Process Owner | Review sau 6 tuần; dừng file tạm nếu đối soát sai hoặc thiếu owner |
| REQ-03 | Rà soát hàng đợi PO chờ mỗi ngày, ghi thời điểm và người follow-up | Buyer Lead + PMO | Review sau 4 tuần; escalation ngay khi giao dịch quá SLA không được xử lý |
| REQ-04 | Tiếp nhận qua email/hotline/ticket, xác minh danh tính trước khi cung cấp trạng thái | AP Service Owner | Review sau 8 tuần hoặc khi lượng yêu cầu vượt năng lực SLA |

Các mốc 4/6/8 tuần là **giả định cho ví dụ**, không phải tiêu chuẩn triển khai. Dự án thật phải xác định theo khối lượng giao dịch, thời hạn pháp lý, rủi ro và năng lực vận hành.

### 14.3. Đề bài cho người học

1. Vì sao REQ-01 không thể được đưa vào backlog như một cải tiến thông thường?
2. Những bằng chứng nào phải có để xác nhận workaround cho REQ-03 an toàn?
3. Dashboard REQ-02 được dùng để theo dõi một chỉ tiêu kiểm soát bắt buộc. Điều gì cần thay đổi trong quyết định?
4. Sau 4 tuần, PMO phát hiện 12 PO vượt SLA nhưng không có bằng chứng follow-up. Cần xử lý thế nào?
5. Nêu tối thiểu năm trường cần có trong backlog register cho REQ-04.

### 14.4. Tự đối chiếu

1. REQ-01 là kiểm soát SoD/ủy quyền chưa đạt. Không thể gọi là enhancement; phải hoàn tất kiểm soát hoặc giới hạn giao dịch/hoãn go-live có quyết định chính thức.
2. Có danh sách PO chờ, thời điểm snapshot, owner rà soát, log follow-up, người nhận escalations, SLA, bằng chứng và cách phát hiện giao dịch bị bỏ sót.
3. Nếu dashboard là cách duy nhất chứng minh kiểm soát, phải thiết kế báo cáo thay thế có độ tin cậy tương đương trước go-live; nếu không, yêu cầu không đủ điều kiện hoãn.
4. Xử lý như sự cố/điểm yếu vận hành: xác minh các giao dịch, thông báo owner, đánh giá rủi ro, khắc phục ngay, kiểm tra các case khác và xem xét workaround có còn an toàn không. Không chờ release dashboard nhắc tự động.
5. Backlog ID, requirement gốc, mô tả, owner, phân loại/priority, lý do hoãn, workaround/risk owner, release target, acceptance, dependency và test.

## 15. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Đưa mọi thứ chưa xong vào backlog | Lỗi và nghĩa vụ bắt buộc bị che khuất | Phân biệt defect, incident, requirement, enhancement |
| Hạ Must thành Could để giữ ngày go-live | Giao dịch không an toàn hoặc không tuân thủ | Cổng go-live và phê duyệt rủi ro đúng thẩm quyền |
| Không có workaround nhưng vẫn hoãn | Người dùng tự tạo cách xử lý ngoài hệ thống | Thiết kế và kiểm thử quy trình tạm trước khi duyệt |
| Không có owner hoặc ngày review | Backlog tồn tại vô thời hạn | Một owner, một hạn và escalations rõ |
| Chỉ ưu tiên theo điểm số | Bỏ qua kiểm soát bắt buộc hoặc nghĩa vụ pháp lý | Hard gate trước, scoring sau |
| Gộp incident hypercare với enhancement | Sự cố chưa được khôi phục bị đẩy sang release tương lai | Phân luồng incident/defect/backlog |
| Chỉ ghi tiêu đề chức năng | Không thể ước lượng, kiểm thử hoặc nghiệm thu | Mô tả hành vi, acceptance và traceability |
| Không theo dõi workaround | Rủi ro tạm trở thành quy trình vĩnh viễn | KPI, review và điều kiện dừng |
| Build xong coi như đóng | Chưa có UAT, hướng dẫn, quyền và hỗ trợ | Đóng sau acceptance và cập nhật vận hành |
| Không cập nhật baseline/hợp đồng | Tranh chấp phạm vi, chi phí và nghiệm thu | Change control, decision log và phê duyệt |

## 16. Checklist quản lý nội dung chưa thiết yếu sau go-live

- [ ] Mỗi nội dung có requirement ID, mô tả, nguồn và tiêu chí chấp nhận.
- [ ] Đã phân biệt requirement hoãn, defect, incident, enhancement, technical debt và change request.
- [ ] Các điều kiện pháp lý, tài chính, kiểm soát, dữ liệu, tích hợp và bảo mật được rà soát.
- [ ] Không có Must/điều kiện go-live bị hạ nhãn chỉ để giữ lịch.
- [ ] Workaround có phạm vi, owner, quyền, người soát xét, SLA, bằng chứng và điều kiện dừng.
- [ ] Rủi ro còn lại có owner, người chấp nhận đúng thẩm quyền và ngày hết hạn/review.
- [ ] Thay đổi baseline được đánh giá tác động tới scope, chi phí, lịch, hợp đồng và nghiệm thu.
- [ ] Backlog item có priority, dependency, effort, release target và acceptance criteria.
- [ ] Có nhịp triage, review, release planning và escalations.
- [ ] SIT/UAT/regression được xác định trước khi chọn item vào release.
- [ ] Workaround được theo dõi về volume, lỗi, giờ công và mức tuân thủ.
- [ ] Item hoàn thành chỉ đóng sau khi owner xác nhận kết quả và tài liệu vận hành cập nhật.
- [ ] Item bị hủy hoặc tiếp tục hoãn có lý do, lịch sử quyết định và người chịu trách nhiệm.

**Điểm cốt lõi:** Đưa nội dung chưa thiết yếu vào backlog sau go-live là một quyết định quản trị phạm vi có kiểm soát. Muốn hoãn an toàn, nhóm ERP phải chứng minh nội dung đó không phải điều kiện bắt buộc của hoạt động cốt lõi, có workaround phù hợp, rủi ro được chấp nhận đúng thẩm quyền và có kế hoạch hoàn thành. **Backlog tốt làm rõ điều gì sẽ được làm tiếp theo, ai chịu trách nhiệm và khi nào phải xem xét lại.**
