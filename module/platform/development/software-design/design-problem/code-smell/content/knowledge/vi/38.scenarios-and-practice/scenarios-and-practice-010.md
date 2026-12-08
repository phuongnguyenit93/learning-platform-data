# Phân biệt Divergent Change và Shotgun Surgery qua lịch sử yêu cầu

## Mục tiêu bài học

Divergent Change và Shotgun Surgery đều khiến việc sửa đổi trở nên tốn kém, nhưng chúng mô tả hai hướng phân tán khác nhau.

- **Divergent Change:** một module, class hoặc file thường xuyên phải thay đổi vì nhiều loại yêu cầu khác nhau. Nhiều nguyên nhân nghiệp vụ cùng hội tụ vào một nơi.
- **Shotgun Surgery:** một loại yêu cầu hoặc một thay đổi nghiệp vụ buộc phải sửa nhiều module, class hoặc file ở nhiều nơi. Một nguyên nhân thay đổi lan ra nhiều nơi.

Nếu chỉ nhìn số dòng, số commit hoặc số file trong một pull request, hai smell này rất dễ bị nhầm. Lịch sử yêu cầu giúp tìm ra **đơn vị thay đổi**: yêu cầu nào đã tạo ra diff, vì sao một vùng mã phải sửa, và một thay đổi tương tự có lặp lại ở những nơi nào.

Bài học **“Phân biệt Divergent Change và Shotgun Surgery qua lịch sử yêu cầu”** hướng dẫn cách đọc issue, pull request, commit, diff, test và dependency để phân biệt hai mẫu. Ta sẽ lập ma trận yêu cầu–module, so sánh các thay đổi cùng loại qua thời gian, xác định trách nhiệm bị tập trung hoặc phân tán, rồi chọn hướng refactoring có thể kiểm chứng.

Nội dung thuộc module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; đồng thời rèn cách kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi chọn kỹ thuật refactoring. Divergent Change là một smell liên quan chặt chẽ vì một class bị kéo theo nhiều lý do thay đổi khác nhau.

Sau bài học, bạn có thể:

- Nêu đúng định nghĩa và hướng phân tán của Divergent Change và Shotgun Surgery.
- Dùng lịch sử issue/requirement để xác định một lần thay đổi bắt nguồn từ loại yêu cầu nào.
- Đọc PR, commit và diff để lập bản đồ module bị tác động.
- Phân biệt một class có nhiều lý do thay đổi với một yêu cầu phải sửa nhiều class.
- Tính và diễn giải change dispersion, requirement dispersion và co-change mà không coi metric là kết luận.
- Nhận biết các trường hợp một pull request lớn chỉ vì thay đổi xuyên tầng hoặc migration.
- Kiểm tra giả thuyết bằng ownership, cohesion, dependency graph, test và domain invariant.
- Chọn Extract Class, Move Method, Extract Policy, tạo boundary hoặc chuẩn hóa contract khi có bằng chứng.
- Biết khi nào nhiều module cùng thay đổi là hợp lý và nên giữ nguyên.
- Viết một kết luận review có ví dụ lịch sử, bằng chứng phản bác và hành động cụ thể.

## 1. Hai smell, hai hướng phân tán

Hãy bắt đầu bằng hai câu hỏi:

1. **Một vùng mã bị thay đổi vì bao nhiêu loại lý do khác nhau?**
2. **Một loại thay đổi phải chạm tới bao nhiêu vùng mã khác nhau?**

Hai câu hỏi này tạo ra hai hướng điều tra.

| Khía cạnh | Divergent Change | Shotgun Surgery |
| --- | --- | --- |
| Điểm bắt đầu | Một class/module | Một loại yêu cầu hoặc một thay đổi |
| Mẫu hình | Nhiều lý do thay đổi cùng hội tụ vào một nơi | Một lý do thay đổi lan ra nhiều nơi |
| Câu hỏi | Tại sao class này phải sửa cho nhiều loại việc? | Tại sao thay đổi này phải sửa nhiều class? |
| Rủi ro thiết kế | Nhiều trách nhiệm bị gom vào một đơn vị | Một trách nhiệm hoặc rule bị phân tán |
| Dấu hiệu lịch sử | Cùng file xuất hiện trong nhiều nhóm issue khác nhau | Cùng nhóm issue làm thay đổi nhiều file/module |
| Hướng xem xét | Tách trách nhiệm, class hoặc capability | Tập trung ownership, policy hoặc contract |

### Ví dụ trực quan

~~~text
DIVERGENT CHANGE
Requirement A: đổi chính sách học bổng ─┐
Requirement B: thay quy tắc thanh toán ─┼──► EnrollmentManager
Requirement C: đổi báo cáo chứng nhận ─┘

SHOTGUN SURGERY
Requirement: thêm trạng thái WAITING
       ├──► EnrollmentService
       ├──► EnrollmentController
       ├──► PaymentAdapter
       ├──► NotificationHandler
       ├──► CertificateService
       └──► EnrollmentReport
~~~

Trong sơ đồ đầu, nhiều nguyên nhân khác nhau cùng làm một class thay đổi. Trong sơ đồ sau, một nguyên nhân thay đổi buộc nhiều class phải sửa.

Hai smell có thể cùng xuất hiện trong một hệ thống. Một class lớn có thể thay đổi vì nhiều lý do (Divergent Change), đồng thời một rule bên trong class đó lại được sao chép ra nhiều module khiến một yêu cầu phải sửa nhiều nơi (Shotgun Surgery).

## 2. Xác định đúng đơn vị phân tích

Không nên mặc định đơn vị phân tích luôn là file. Tùy câu hỏi, có thể dùng:

- Class hoặc module.
- Package hoặc capability.
- Một behavior/policy.
- Một requirement/issue.
- Một PR hoặc nhóm commit cùng mục đích.
- Một loại thay đổi lặp lại qua nhiều release.

Ví dụ, một PR thêm trạng thái mới có thể sửa 12 file. Nếu các file đó là DTO, serializer, UI mapping, contract test và consumer adapter cần cập nhật theo một contract công khai, số lượng file chưa chứng minh Shotgun Surgery.

Ngược lại, một class có 15 method nhưng tất cả đều phục vụ một capability duy nhất cũng chưa chắc có Divergent Change.

**Đơn vị phân tích phải khớp với câu hỏi.** Khi điều tra Divergent Change, bắt đầu từ class/module và phân nhóm lý do thay đổi. Khi điều tra Shotgun Surgery, bắt đầu từ một loại requirement và nhóm các file bị chạm qua những lần thực hiện tương tự.

## 3. Ví dụ xuyên suốt: hệ thống ghi danh

Giả sử sản phẩm có các capability:

- Enrollment: tạo và quản lý ghi danh.
- Payment: thu phí, hoàn tiền và đối soát.
- Certificate: cấp chứng nhận.
- Notification: gửi email và thông báo.
- Reporting: tạo báo cáo.
- Tenant: cấu hình chính sách theo tenant.

Một class ban đầu tên EnrollmentManager dần có thêm method để xử lý eligibility, payment, certificate, notification và report.

Trong lịch sử 3 tháng, ta thấy:

| Issue | Yêu cầu | File/module thay đổi |
| --- | --- | --- |
| ENR-101 | Thay điều kiện eligibility | EnrollmentManager, EnrollmentPolicy |
| PAY-204 | Thêm phương thức thanh toán | EnrollmentManager, PaymentAdapter |
| CERT-088 | Đổi điều kiện cấp chứng nhận | EnrollmentManager, CertificateService |
| RPT-031 | Thêm trường báo cáo | EnrollmentManager, EnrollmentReport |
| ENR-117 | Thêm tenant override | EnrollmentManager, TenantPolicy |
| NOTI-052 | Thay nội dung thông báo | EnrollmentManager, NotificationHandler |

Nhìn từ EnrollmentManager, class này thay đổi vì nhiều loại yêu cầu: eligibility, payment, certificate, report, tenant và notification. Đây là giả thuyết Divergent Change.

Nhìn từ từng issue, có thể thấy một số yêu cầu chỉ sửa hai file, trong khi một thay đổi status khác phải sửa nhiều module. Nếu cùng một loại yêu cầu thường xuyên làm nhiều module sửa rule giống nhau, đó có thể là Shotgun Surgery.

Không thể kết luận chỉ từ bảng. Cần đọc diff để biết EnrollmentManager chỉ điều phối hay thực sự chứa logic của các capability khác.

## 4. Dùng lịch sử requirement thay vì chỉ đếm commit

Commit message có thể nói “update enrollment”, nhưng không mô tả đầy đủ mục đích. Issue, ticket hoặc requirement thường giúp xác định loại thay đổi rõ hơn.

Với mỗi thay đổi, thu thập:

- Requirement/issue ID.
- Loại yêu cầu: feature, bug fix, policy change, migration, refactor, dependency upgrade.
- Capability hoặc domain concept bị tác động.
- PR/commit liên quan.
- File/module thực sự có thay đổi logic.
- Lý do từng file phải thay đổi.
- Test được thêm hoặc sửa.
- Owner của behavior trước và sau thay đổi.

Một bảng lịch sử hữu ích:

| Change ID | Loại yêu cầu | Capability | File chính | Lý do thay đổi |
| --- | --- | --- | --- | --- |
| ENR-101 | Policy change | Eligibility | EnrollmentPolicy | Rule prerequisite |
| PAY-204 | Feature | Payment | PaymentAdapter | Tích hợp provider |
| CERT-088 | Policy change | Certificate | CertificatePolicy | Điều kiện cấp |
| RPT-031 | Feature | Reporting | EnrollmentReport | Projection báo cáo |

Không gộp mọi commit trong một PR thành một requirement nếu PR chứa nhiều mục tiêu độc lập. Nếu ticket bị gộp hoặc commit message thiếu ngữ cảnh, đánh dấu độ tin cậy thấp và tìm PR description hoặc quyết định thiết kế có sẵn trong phạm vi công việc.

## 5. Quy trình điều tra Divergent Change

Bắt đầu từ một class/module nghi ngờ:

1. Chọn cửa sổ thời gian phù hợp.
2. Liệt kê issue/PR có thay đổi vùng mã.
3. Nhóm thay đổi theo loại requirement hoặc capability.
4. Đọc diff để xác định method/field nào bị sửa.
5. Xem mỗi nhóm thay đổi có cùng invariant và cùng owner không.
6. Kiểm tra class có nhiều nhóm method phục vụ các lý do khác nhau không.
7. Xem test setup và dependency của từng nhóm method.
8. Đánh giá giả thuyết tách trách nhiệm.

### Ví dụ

EnrollmentManager xuất hiện trong các nhóm issue:

| Nhóm yêu cầu | Số issue | Method trong class bị sửa |
| --- | ---: | --- |
| Eligibility | 7 | evaluateEligibility, confirm |
| Payment | 5 | capturePayment, refund |
| Certificate | 4 | issueCertificate |
| Reporting | 3 | buildReportRow |
| Notification | 4 | notifyLearner |

Số issue chỉ là một tín hiệu. Cần kiểm tra xem class có đang chứa nhiều behavior độc lập hay các method chỉ là adapter điều phối.

Nếu evaluateEligibility và capturePayment có dữ liệu, invariant và collaborator khác nhau, class có thể đang gom nhiều trách nhiệm. Nếu tất cả method chỉ gọi một application use case theo một workflow thống nhất, class có thể là coordinator hợp lý.

## 6. Quy trình điều tra Shotgun Surgery

Bắt đầu từ một loại requirement:

1. Chọn một thay đổi nghiệp vụ cụ thể, chẳng hạn thêm trạng thái ghi danh.
2. Tìm các issue tương tự đã xảy ra trước đó.
3. Với mỗi lần, liệt kê module/file bị thay đổi.
4. Đọc diff để phân biệt code logic, adapter, test và generated output.
5. Xác định rule nào bị lặp hoặc mapping nào phải cập nhật thủ công.
6. Xem các module có phụ thuộc vào contract ổn định không.
7. Xác định một owner hợp lý cho behavior.
8. Đánh giá liệu việc tập trung rule có giảm thay đổi lặp mà không phá boundary.

### Ví dụ

Ba lần thêm trạng thái:

| Requirement | Module bị sửa |
| --- | --- |
| Thêm WAITING | Enrollment, Payment, Notification, Certificate, Report |
| Thêm SUSPENDED | Enrollment, Payment, Notification, Certificate, Report |
| Thêm EXPIRED | Enrollment, Payment, Notification, Certificate, Report |

Nếu mỗi module có switch riêng và tự diễn giải cùng một state transition, lịch sử củng cố giả thuyết Shotgun Surgery hoặc Duplicate Code.

Nếu mỗi module chỉ xử lý một phản ứng khác nhau theo event contract, việc sửa các consumer có thể là thiết kế có chủ đích. Hãy đọc code và contract trước khi gom logic.

## 7. Ma trận requirement–module

Một công cụ đơn giản là ma trận có hàng là requirement và cột là module. Đánh dấu một ô khi requirement làm thay đổi behavior trong module đó.

Ví dụ:

| Requirement | Enrollment | Payment | Certificate | Notification | Reporting |
| --- | ---: | ---: | ---: | ---: | ---: |
| Eligibility policy | 1 | 0 | 0 | 0 | 0 |
| Payment provider | 1 | 1 | 0 | 0 | 0 |
| Certificate rule | 1 | 0 | 1 | 0 | 0 |
| Report field | 1 | 0 | 0 | 0 | 1 |
| Notification template | 1 | 0 | 0 | 1 | 0 |
| Add enrollment status | 1 | 1 | 1 | 1 | 1 |

Ma trận giúp nhìn hai hướng:

- **Theo cột:** một module bị tác động bởi bao nhiêu loại requirement khác nhau? Đây là điểm bắt đầu để điều tra Divergent Change.
- **Theo hàng:** một requirement tác động bao nhiêu module? Đây là điểm bắt đầu để điều tra Shotgun Surgery.

### Đừng đếm mọi ô như nhau

Một file test thay đổi vì assertion được cập nhật không tương đương module chứa policy bị sửa. Nên phân loại loại thay đổi:

- Logic nghiệp vụ.
- Adapter/serialization.
- UI/view mapping.
- Test.
- Schema/migration.
- Generated code.
- Documentation.
- Formatting.

Có thể tạo ma trận riêng cho logic nghiệp vụ và cho toàn bộ file để tránh kết luận dựa trên số lượng file thô.

## 8. Đọc hai hướng phân tán bằng chỉ số

Các chỉ số sau giúp sàng lọc lịch sử, nhưng không có ngưỡng phổ quát để tự động xác nhận smell.

### 8.1. Requirement dispersion của một module

Có thể đếm số nhóm requirement khác nhau đã làm module thay đổi trong cửa sổ:

\[
RequirementDispersion(M) = \left|\{R : R \text{ thay đổi } M\}\right|
\]

Ví dụ EnrollmentManager bị thay đổi bởi 6 nhóm requirement khác nhau. Đây là tín hiệu cần đọc xem chúng có thuộc cùng capability hay không.

Nếu nhóm requirement được phân loại quá rộng, chỉ số sẽ thấp giả tạo. Nếu mỗi issue nhỏ được coi là một loại riêng, chỉ số sẽ cao giả tạo. Phân nhóm theo lý do nghiệp vụ, không chỉ theo ticket ID.

### 8.2. Module dispersion của một requirement

Đếm số module logic khác nhau bị thay đổi bởi một loại requirement:

\[
ModuleDispersion(R) = \left|\{M : R \text{ thay đổi } M\}\right|
\]

Nếu một loại thay đổi trạng thái thường xuyên chạm 7 module, hãy xem từng module làm gì và liệu rule có bị sao chép hay không.

### 8.3. Co-change

Co-change đo hai file/module cùng thay đổi trong một commit hoặc một nhóm thay đổi có cùng mục đích. Nó giúp tìm cụm file thường đi cùng nhau, nhưng không chứng minh dependency trực tiếp.

Có thể dùng:

\[
P(B|A) = \frac{CoChange(A,B)}{Changes(A)}
\]

và Jaccard:

\[
J(A,B)=\frac{CoChange(A,B)}{Changes(A)+Changes(B)-CoChange(A,B)}
\]

Báo cả số lần quan sát và cửa sổ thời gian. Một tỷ lệ 100% từ hai commit không đủ mạnh để kết luận coupling.

### 8.4. Tỷ lệ logic trên tổng file thay đổi

Có thể phân loại file thay đổi theo logic nghiệp vụ, adapter, test, generated và docs. Tỷ lệ file logic giúp giảm nhiễu khi một requirement cập nhật nhiều snapshot hoặc schema.

Không nên coi metric này là chuẩn chất lượng. Cách phân loại phải được ghi rõ và nhất quán.

## 9. Một pull request lớn chưa chắc là Shotgun Surgery

Một PR thay đổi 25 file có thể là thay đổi xuyên tầng cần thiết:

- API request/response schema.
- Domain model.
- Persistence mapping.
- Event contract.
- UI mapping.
- Test.
- Documentation.

Nếu mỗi file thực hiện một vai trò khác nhau, behavior được sở hữu rõ và không lặp logic, đó có thể là thay đổi bình thường.

Ngược lại, một PR chỉ sửa 4 file có thể là Shotgun Surgery nếu cùng một rule được sao chép trong 4 module và phải chỉnh từng bản sao mỗi lần rule thay đổi.

Cần phân biệt:

| Dấu hiệu | Có thể là hợp lý | Có thể là Shotgun Surgery |
| --- | --- | --- |
| Nhiều file trong một PR | Contract thay đổi và mỗi adapter cần cập nhật | Cùng một policy bị lặp ở nhiều nơi |
| Nhiều module cùng đổi | Mỗi module phản ứng theo trách nhiệm riêng | Không có owner, mỗi module tự diễn giải rule |
| Test ở nhiều package đổi | Test bảo vệ behavior từng boundary | Test lặp cùng rule vì implementation bị sao chép |
| Một enum mới chạm nhiều switch | Consumer có behavior riêng theo trạng thái | Mọi switch lặp cùng state transition |
| Nhiều file mapping đổi | Schema contract có thay đổi | Mapping logic không có nguồn chuẩn |

## 10. Một class thay đổi nhiều lần chưa chắc là Divergent Change

Một class có thể thay đổi thường xuyên vì nó sở hữu một capability đang phát triển. Ví dụ, EnrollmentPolicy có thể thay đổi nhiều lần vì mọi thay đổi đều liên quan tới quy tắc eligibility.

Đây là cohesion hợp lý nếu:

- Các thay đổi đều cùng một lý do nghiệp vụ.
- Method và field cùng phục vụ một invariant.
- Collaborator có quan hệ rõ.
- Test có thể kiểm class như một đơn vị có ý nghĩa.
- Caller dùng cùng một contract.
- Ownership không bị chia cho các capability khác nhau.

Divergent Change đáng nghi hơn khi:

- Nhiều loại yêu cầu không liên quan cùng sửa class.
- Các nhóm method dùng những field và dependency khác nhau.
- Một thay đổi reporting làm ảnh hưởng payment code hoặc ngược lại.
- Nhiều team có roadmap khác nhau phải sửa cùng class.
- Class có nhiều lý do độc lập để thay đổi.

## 11. Phân biệt Divergent Change với Shotgun Surgery trong cùng lịch sử

Dùng một bảng đối chiếu:

| Câu hỏi | Nếu câu trả lời là “có” | Giả thuyết cần xem |
| --- | --- | --- |
| Cùng một class bị sửa vì nhiều capability không liên quan? | Nhiều nguyên nhân hội tụ vào một class | Divergent Change |
| Cùng một policy change phải sửa nhiều class chứa logic tương tự? | Một nguyên nhân lan ra nhiều nơi | Shotgun Surgery |
| Một class điều phối nhiều module nhưng không chứa policy? | Có thể là coordinator | Chưa đủ bằng chứng |
| Nhiều module cùng đổi vì public contract mới? | Có thể là consumer adaptation | Chưa đủ bằng chứng |
| Một module có nhiều issue nhưng cùng invariant? | Có thể là cohesion tốt | Chưa đủ bằng chứng |
| Nhiều file cùng đổi qua các feature khác nhau? | Có thể là coupling hoặc co-change | Cần đọc issue/diff |

### Câu hỏi chẩn đoán ngắn

- Với Divergent Change: “Nếu tách class này theo capability, các nhóm requirement có thể thay đổi độc lập không?”
- Với Shotgun Surgery: “Nếu thay đổi rule này lần nữa, có thể sửa tại một owner và để các consumer dùng contract ổn định không?”

Hai câu hỏi dẫn tới hai hướng refactoring khác nhau.

## 12. Kết hợp với Large Class và Long Method

Divergent Change thường có thể đi cùng Large Class hoặc Long Method.

Ví dụ một class bị sửa cho eligibility, payment, reporting và certificate. Một method lớn trong class có thể chứa các bước của nhiều capability.

Kiểm chứng:

- Nhóm method theo requirement history.
- So sánh field/collaborator mỗi nhóm dùng.
- Đọc method dài và phân đoạn theo behavior.
- Kiểm tra có nhiều lý do thay đổi độc lập trong cùng method không.
- Xác định test cần dựng toàn bộ class dù chỉ kiểm một policy.
- Tách phần có invariant và owner riêng.

Nếu class nhỏ nhưng một method có nhiều bước thuộc cùng một workflow, có thể Long Method mà không phải Divergent Change. Nếu class lớn nhưng mọi method phục vụ một aggregate cohesive, không nên tách chỉ vì LOC.

## 13. Kết hợp với Duplicate Code

Shotgun Surgery thường đi cùng Duplicate Code khi cùng một rule được sao chép ở nhiều module.

Ví dụ eligibility rule được viết lại trong:

- Enrollment API.
- Admin job.
- Payment event consumer.
- Certificate handler.

Mỗi lần thêm điều kiện, cả bốn implementation phải cập nhật.

Kiểm chứng:

1. So sánh điều kiện và thứ tự thực thi.
2. So sánh test case và expected result.
3. Xác nhận cùng domain concept và cùng invariant.
4. Xem lịch sử bug fix có sửa các bản sao song song không.
5. Xác định một owner có thể cung cấp policy hoặc contract.
6. Kiểm tra consumer cần kết quả hay cần toàn bộ implementation.

Nếu semantics giống nhau, cân nhắc Extract Policy/Function hoặc shared module. Nếu consumer có policy khác nhau theo boundary, đừng ép chung một abstraction.

## 14. Kết hợp với Feature Envy

Một class có thể thay đổi vì nhiều capability (Divergent Change), nhưng method bên trong lại thao tác chủ yếu trên dữ liệu của class khác (Feature Envy).

Ví dụ EnrollmentManager có method tạo certificate, đọc nhiều field của CertificatePolicy và Course. History cho thấy các issue certificate đều sửa method trong EnrollmentManager và field trong CertificatePolicy.

Điều tra:

- Method thuộc use case điều phối hay thuộc policy certificate?
- Dữ liệu nào sở hữu invariant?
- Có thể Move Method mà không tạo dependency ngược không?
- EnrollmentManager có còn cần biết chi tiết nội bộ của CertificatePolicy?
- Caller có cần behavior hay chỉ cần kết quả?

Move Method chỉ phù hợp khi behavior thực sự thuộc object đích. Không di chuyển workflow qua entity chỉ để giảm số dòng của manager.

## 15. Kết hợp với Change Coupling và ownership

Change coupling là quan hệ giữa các thành phần thường xuyên thay đổi cùng nhau. Nó có thể gợi ý một boundary cần review.

Nhưng cần phân biệt:

- **Change coupling:** hai module cùng thay đổi trong lịch sử.
- **Runtime coupling:** một module gọi hoặc phụ thuộc module khác khi chạy.
- **Semantic coupling:** hai module phải hiểu cùng một quy tắc hoặc invariant.
- **Organizational coupling:** nhiều nhóm phải phối hợp để hoàn tất một thay đổi.

Shotgun Surgery thường đáng lo khi change coupling và semantic coupling cùng xuất hiện: cùng một rule bị triển khai ở nhiều nơi. Change coupling đơn lẻ có thể chỉ là các consumer cùng phản ứng với một contract.

Divergent Change thường đáng lo khi một module có nhiều lý do thay đổi độc lập và ownership khác nhau cùng hội tụ vào đó.

### Ownership map

| Capability | Owner nghiệp vụ | Module có behavior chính | Consumer |
| --- | --- | --- | --- |
| Eligibility | Enrollment domain | EligibilityPolicy | API, admin job |
| Payment capture | Payment domain | PaymentService | Enrollment use case |
| Certificate issue | Certificate domain | CertificateService | Event consumer |
| Notification | Communication domain | NotificationHandler | Event consumer |
| Reporting | Reporting domain | EnrollmentProjection | Report API |

Bảng chỉ minh họa cách đặt câu hỏi. Owner thực tế phải được xác minh với domain team và kiến trúc hiện tại.

## 16. Đọc PR và commit để tìm nguyên nhân thay đổi

Một quy trình đọc lịch sử:

1. Lấy issue ID và requirement description.
2. Tìm PR/commit tương ứng.
3. Đọc phần mục tiêu và acceptance criteria.
4. Liệt kê file/module thay đổi.
5. Phân loại file theo vai trò.
6. Đọc diff của file logic, không chỉ test/generated output.
7. Xem test mới chứng minh behavior nào.
8. Ghi lại lý do từng module phải đổi.
9. So sánh với các issue tương tự trước đó.
10. Kiểm tra ai sở hữu policy và contract.

Lệnh Git có thể hỗ trợ tìm lịch sử:

~~~bash
git log --oneline --all --grep="ENR-"
git log --since="90 days ago" --name-status -- path/to/module
git show --stat --find-renames <commit>
git show <commit> -- path/to/EnrollmentManager.ts
git log --follow --oneline -- path/to/EnrollmentManager.ts
~~~

Lệnh grep chỉ tìm nội dung commit message. Nếu issue ID không được ghi trong commit, cần truy PR hoặc hệ thống issue bằng công cụ nội bộ có sẵn. Không suy ra mục đích từ tên commit mơ hồ.

## 17. Dùng diff để phân biệt logic với adapter

Khi một requirement chạm nhiều module, hãy xem thay đổi trong từng file thuộc loại nào:

| Loại diff | Ví dụ | Cách diễn giải |
| --- | --- | --- |
| Domain policy | Điều kiện eligibility | Có thể là behavior bị phân tán |
| State transition | Pending → Confirmed | Cần xác định owner của lifecycle |
| Adapter mapping | Domain state sang HTTP status | Có thể là trách nhiệm riêng của adapter |
| Serialization | Thêm field JSON | Contract adaptation |
| Persistence mapping | Thêm cột hoặc enum DB | Schema boundary |
| UI mapping | Hiển thị nhãn trạng thái | Presentation concern |
| Test | Thêm case tương ứng | Bằng chứng bảo vệ behavior |
| Generated code | Client/schema output | Không coi như logic trùng |

Nếu 5 module cùng có một switch chứa logic nghiệp vụ, đáng nghi hơn 5 module chỉ có mapping riêng để trình bày cùng một state.

## 18. Kiểm tra số lượng lý do thay đổi bằng change matrix

Một cách tổ chức dữ liệu là lập bảng class/module × loại requirement:

| Module | Eligibility | Payment | Certificate | Reporting | Notification |
| --- | ---: | ---: | ---: | ---: | ---: |
| EnrollmentManager | 1 | 1 | 1 | 1 | 1 |
| EligibilityPolicy | 1 | 0 | 0 | 0 | 0 |
| PaymentService | 0 | 1 | 0 | 0 | 0 |
| CertificateService | 0 | 0 | 1 | 0 | 0 |
| ReportProjection | 0 | 0 | 0 | 1 | 0 |
| NotificationHandler | 0 | 0 | 0 | 0 | 1 |

EnrollmentManager bị thay đổi bởi nhiều loại requirement khác nhau, là ứng viên Divergent Change. Các module chuyên trách có pattern tập trung hơn.

Một ma trận khác theo một loại requirement:

| Requirement | EnrollmentManager | EnrollmentPolicy | AdminJob | API Controller | Report |
| --- | ---: | ---: | ---: | ---: | ---: |
| Thay eligibility rule lần 1 | 1 | 1 | 1 | 1 | 0 |
| Thay eligibility rule lần 2 | 1 | 1 | 1 | 1 | 0 |
| Thay eligibility rule lần 3 | 1 | 1 | 1 | 1 | 0 |

Nếu diff cho thấy cùng rule bị sửa trong nhiều nơi, có cơ sở điều tra Shotgun Surgery. Nếu các file chỉ điều chỉnh adapter theo contract mới, chưa đủ bằng chứng.

## 19. Tránh các bẫy trong lịch sử yêu cầu

### Ticket quá rộng

Một ticket “Enrollment improvements” có thể gom eligibility, payment và reporting. Nếu coi nó là một loại requirement, Divergent Change sẽ bị đánh giá thấp.

Giải pháp: phân nhóm theo behavior/acceptance criteria hoặc các phần độc lập trong PR.

### Ticket quá nhỏ

Một requirement có thể bị chia thành nhiều ticket kỹ thuật, làm một thay đổi logic trông như nhiều lý do độc lập.

Giải pháp: nhóm ticket theo capability và mục tiêu nghiệp vụ.

### PR chứa nhiều mục tiêu

Một PR có thể gom bug fix, refactor và feature. Không nên dùng số file của PR làm thước đo Shotgun Surgery mà chưa phân loại diff.

### Mass migration hoặc rename

Migration có thể chạm hàng trăm file. Nếu không tách migration khỏi thay đổi logic, co-change và dispersion sẽ bị phóng đại.

### Generated code và snapshot

Generated client, snapshot và lockfile có thể tạo nhiều file thay đổi nhưng không đại diện cho nơi sở hữu rule.

### Thiếu metadata

Nếu issue ID không có trong commit, commit bị squash hoặc PR history không truy cập được, độ tin cậy giảm. Ghi giới hạn thay vì tự suy đoán.

## 20. Khi nhiều module cùng thay đổi là đúng thiết kế

Không phải mọi Shotgun-like diff đều là Shotgun Surgery.

Ví dụ thêm một field bắt buộc vào public API có thể cần:

- Domain model lưu field.
- Repository mapping.
- API DTO.
- Serializer.
- Consumer client.
- Validation.
- Contract test.
- Documentation.

Đây là cập nhật contract xuyên boundary. Mỗi module có thể sở hữu một trách nhiệm khác nhau.

Một thay đổi status có thể yêu cầu nhiều consumer phản ứng theo policy riêng. Nếu mỗi consumer chỉ chuyển event thành hành động của chính nó, không nhất thiết phải tập trung mọi behavior vào một module.

Hãy giữ thiết kế khi:

- Mỗi module có một lý do thay đổi rõ.
- Không có policy bị copy.
- Contract giữa module ổn định và có test.
- Data ownership rõ.
- Thay đổi ở một consumer không làm thay đổi invariant của consumer khác.
- Việc tập trung logic sẽ tạo dependency ngược hoặc coupling mới.

## 21. Chọn refactoring cho Divergent Change

Khi một class thay đổi vì nhiều lý do độc lập, hãy xác định nhóm behavior và dữ liệu có thể tách.

Các kỹ thuật có thể phù hợp:

- **Extract Class:** tách một nhóm behavior và state có cohesion riêng.
- **Move Method:** chuyển method tới class sở hữu dữ liệu hoặc invariant.
- **Extract Policy:** tách quy tắc nghiệp vụ có thể thay đổi độc lập.
- **Split Phase:** tách các giai đoạn xử lý có input/output rõ.
- **Introduce Parameter Object:** gom dữ liệu liên quan khi danh sách tham số phản ánh một khái niệm.
- **Facade/Application Service:** giữ điều phối ở một nơi trong khi policy nằm ở capability owner.

Ví dụ EnrollmentManager đang xử lý payment, certificate và reporting. Có thể chuyển các capability này về service tương ứng và giữ manager/application service chỉ điều phối use case.

### Không tách theo tên method một cách máy móc

Trước khi Extract Class, xác nhận:

- Các method có dùng chung dữ liệu và invariant không?
- Chúng thay đổi vì cùng một lý do không?
- Có caller độc lập không?
- Class mới có owner rõ không?
- Tách ra có làm tăng dependency vòng hoặc call chain không?
- Test có thể bảo vệ contract mới không?

## 22. Chọn refactoring cho Shotgun Surgery

Khi một loại requirement buộc sửa nhiều nơi, hãy tìm behavior bị lặp hoặc ownership chưa rõ.

Các kỹ thuật có thể phù hợp:

- **Extract Function/Policy:** đưa rule giống semantics về một nơi có owner.
- **Move Method:** chuyển behavior về nơi sở hữu invariant.
- **Introduce Shared Contract:** chuẩn hóa schema hoặc interface giữa producer và consumer.
- **Encapsulate Collection/State:** kiểm soát nơi thay đổi state.
- **Replace Conditional with Polymorphism/State:** khi nhiều switch lặp cùng state behavior và mô hình domain phù hợp.
- **Event/Domain Event:** tách producer khỏi consumer khi consistency và eventual processing chấp nhận được.
- **Module Boundary:** đặt API rõ để consumer dùng behavior mà không biết implementation.

### Event không tự động chữa Shotgun Surgery

Chuyển sang event có thể giảm dependency đồng bộ, nhưng mỗi consumer vẫn cần hiểu contract và phản ứng theo nghiệp vụ. Nếu rule bị copy trong mọi consumer, event chỉ chuyển nơi phân tán logic.

Cần kiểm tra:

- Event chứa sự kiện đã xảy ra hay command yêu cầu consumer làm việc?
- Ai sở hữu state transition?
- Consumer có cần cùng một policy hay có hành động riêng?
- Versioning và backward compatibility ra sao?
- Duplicate delivery và idempotency được xử lý thế nào?
- Eventual consistency có chấp nhận được không?

## 23. Tránh refactoring tạo smell mới

Một giải pháp có thể giảm một smell nhưng làm tăng smell khác:

- Tách EnrollmentManager thành 12 service nhỏ nhưng tất cả gọi qua lại: Inappropriate Intimacy hoặc Middle Man.
- Gom mọi rule vào SharedPolicy: Large Class hoặc God Object mới.
- Tạo một utility dùng chung với nhiều flag: Long Method và conditional complexity.
- Đưa mọi status vào một event consumer trung tâm: central coordinator trở thành hotspot.
- Move Method vào entity nhưng entity phải gọi repository: dependency direction bị đảo.
- Tạo một abstraction cho hai rule chỉ giống cú pháp: coupling giữa các policy khác nhau.

Sau refactor, lập lại ma trận requirement–module và kiểm tra xem dispersion có thực sự giảm theo mục tiêu, đồng thời test và boundary có còn rõ không.

## 24. Ví dụ phân tích hoàn chỉnh

Một nhóm ghi nhận 12 thay đổi trong 6 tháng:

| ID | Loại requirement | EnrollmentManager | PaymentService | CertificateService | ReportService |
| --- | --- | ---: | ---: | ---: | ---: |
| R1 | Eligibility | 1 | 0 | 0 | 0 |
| R2 | Payment provider | 1 | 1 | 0 | 0 |
| R3 | Certificate rule | 1 | 0 | 1 | 0 |
| R4 | Report field | 1 | 0 | 0 | 1 |
| R5 | Eligibility | 1 | 0 | 0 | 0 |
| R6 | Refund policy | 1 | 1 | 0 | 0 |
| R7 | Certificate rule | 1 | 0 | 1 | 0 |
| R8 | Payment retry | 1 | 1 | 0 | 0 |
| R9 | Report export | 1 | 0 | 0 | 1 |
| R10 | Add WAITING status | 1 | 1 | 1 | 1 |
| R11 | Eligibility | 1 | 0 | 0 | 0 |
| R12 | Notification/report | 1 | 0 | 0 | 1 |

Quan sát ban đầu:

- EnrollmentManager xuất hiện trong 12/12 requirement.
- PaymentService xuất hiện trong 4/12.
- CertificateService xuất hiện trong 3/12.
- ReportService xuất hiện trong 4/12.
- R10 chạm cả bốn module.

### Phân tích Divergent Change

EnrollmentManager bị sửa vì eligibility, payment, certificate, reporting và notification. Đây là tín hiệu mạnh để điều tra nhiều lý do thay đổi hội tụ vào một class.

Cần đọc diff để biết manager chứa logic hay chỉ điều phối. Nếu các method có invariant và dependency riêng, Extract Class/Move Method có thể phù hợp.

### Phân tích Shotgun Surgery

R10 thêm WAITING và chạm bốn module. Một issue đơn lẻ chưa đủ kết luận. Hãy tìm các lần thêm status trước đó hoặc thay đổi eligibility tương tự.

Nếu mỗi module có một mapping adapter riêng và event consumer riêng, có thể hợp lý. Nếu cùng một điều kiện eligibility được sao chép trong cả bốn module và phải sửa mỗi lần, Shotgun Surgery/ Duplicate Code đáng nghi.

### Quyết định cần thêm bằng chứng

- Đọc issue và acceptance criteria của R10.
- Đọc diff logic ở từng module.
- Tìm các lần thay đổi cùng loại trước đó.
- Xem policy owner và contract.
- Kiểm tra test có xác nhận một nguồn rule hay nhiều bản sao.
- Lập đề xuất refactor nhỏ, rồi đo lại change matrix sau đó.

## 25. Decision tree: chọn hướng điều tra

~~~mermaid
flowchart TD
    A["Chọn một vùng mã hoặc requirement"] --> B{"Bắt đầu từ class/module?"}
    B -- "Có" --> C["Nhóm lịch sử theo lý do requirement"]
    C --> D{"Nhiều lý do độc lập cùng sửa một class?"}
    D -- "Có" --> E["Điều tra Divergent Change"]
    D -- "Không" --> F["Kiểm tra cohesion và trách nhiệm"]
    B -- "Không, bắt đầu từ requirement" --> G["Nhóm file/module qua các lần thay đổi tương tự"]
    G --> H{"Một rule bị sửa lặp ở nhiều nơi?"}
    H -- "Có" --> I["Điều tra Shotgun Surgery và Duplicate Code"]
    H -- "Không" --> J["Kiểm tra adapter, contract và boundary"]
    E --> K["Đọc diff, caller, test, ownership"]
    I --> K
    F --> K
    J --> K
    K --> L{"Có bằng chứng đủ mạnh?"}
    L -- "Không" --> M["Ghi giới hạn và theo dõi"]
    L -- "Có" --> N["Chọn refactor nhỏ và test bảo vệ"]
~~~

## 26. Checklist review theo lịch sử yêu cầu

~~~text
Phạm vi:
  Repository / branch:
  Cửa sổ thời gian:
  Capability:

Dữ liệu lịch sử:
  Requirement/issue:
  PR/commit:
  Loại thay đổi:
  File/module logic:
  File test/adapter/generated:

Divergent Change:
  Class/module được xem:
  Các nhóm requirement:
  Method/field bị tác động:
  Lý do thay đổi độc lập:
  Bằng chứng ủng hộ:
  Bằng chứng phản bác:

Shotgun Surgery:
  Loại requirement được xem:
  Các lần thay đổi tương tự:
  Module/file phải sửa:
  Rule/mapping bị lặp:
  Owner hiện tại:
  Bằng chứng ủng hộ:
  Bằng chứng phản bác:

Kiểm chứng:
  Diff:
  Caller/dependency:
  Tests/contracts:
  Domain owner:
  Giới hạn dữ liệu:

Quyết định:
  [giữ / theo dõi / refactor]
Kỹ thuật:
  [...]
Test bảo vệ:
  [...]
Metric xem lại:
  [...]
Trigger review tiếp:
  [...]
~~~

## 27. Bài tập thực hành: thêm trạng thái WAITING

Một sản phẩm có ba release. Mỗi lần thêm hoặc thay đổi trạng thái ghi danh, nhóm ghi lại file thay đổi:

| Requirement | Mục đích | File thay đổi |
| --- | --- | --- |
| ENR-10 | Thêm trạng thái PENDING | EnrollmentManager, EnrollmentStatus, AdminController |
| ENR-24 | Thêm trạng thái CONFIRMED | EnrollmentManager, EnrollmentStatus, PaymentAdapter, ReportMapper |
| ENR-39 | Thêm trạng thái WAITING | EnrollmentManager, EnrollmentStatus, PaymentAdapter, CertificateService, NotificationHandler, ReportMapper |
| ENR-45 | Thay rule eligibility | EnrollmentManager, EligibilityPolicy, AdminController |
| PAY-18 | Thêm payment provider | EnrollmentManager, PaymentAdapter |
| CERT-21 | Đổi điều kiện cấp certificate | EnrollmentManager, CertificateService |

Đọc diff thêm:

- EnrollmentManager chứa các switch xử lý status, eligibility, payment và certificate.
- PaymentAdapter có mapping riêng sang provider status.
- CertificateService có policy kiểm tra trạng thái được phép cấp.
- ReportMapper chỉ chuyển status sang nhãn báo cáo.
- AdminController gọi EnrollmentManager và hiển thị error code.
- Một số điều kiện eligibility giống nhau được sao chép giữa EnrollmentManager và AdminController.

### Câu hỏi

1. EnrollmentManager có dấu hiệu Divergent Change không? Những nhóm requirement nào hỗ trợ giả thuyết?
2. ENR-39 có đủ chứng minh Shotgun Surgery không? Vì sao?
3. Những file trong ENR-39 có vai trò khác nhau thế nào?
4. Rule eligibility bị sao chép giữa EnrollmentManager và AdminController là smell gì?
5. PaymentAdapter mapping provider status có nên chuyển vào EnrollmentManager không? Nêu lý do.
6. CertificateService có sở hữu invariant cấp chứng nhận không? Bằng chứng nào cần xem?
7. Nếu mỗi lần thêm status phải sửa switch ở 5 consumer, bạn sẽ kiểm tra contract và state ownership ra sao?
8. Đề xuất một refactoring xử lý Divergent Change và một refactoring xử lý Shotgun Surgery.
9. Test nào cần có trước khi thay đổi?
10. Sau refactor, ma trận requirement–module cần thay đổi như thế nào để chứng minh cải thiện?
11. Nêu ít nhất hai bằng chứng phản bác giả thuyết smell.
12. Viết kết luận review có mức độ chắc chắn và điều kiện xem lại.

### Gợi ý đối chiếu

- EnrollmentManager xuất hiện trong nhiều nhóm requirement khác nhau: eligibility, payment, certificate, status. Đây là bằng chứng hỗ trợ Divergent Change, nhưng cần xác định manager chứa logic hay chỉ điều phối.
- ENR-39 chạm sáu file, nhưng các file có thể thực hiện state definition, provider mapping, certificate policy, notification và report presentation. Số file không tự chứng minh Shotgun Surgery.
- Eligibility bị sao chép ở EnrollmentManager và AdminController là ứng viên Duplicate Code; so sánh semantics và test trước khi tạo shared policy.
- PaymentAdapter có thể nên sở hữu mapping riêng vì đó là boundary của provider.
- CertificateService có thể sở hữu policy cấp chứng nhận nếu invariant thuộc capability certificate.
- State transition cần có owner rõ; consumer có thể phản ứng qua contract/event mà không sao chép toàn bộ policy.
- Refactor Divergent Change có thể tách Payment/Certificate behavior khỏi EnrollmentManager.
- Refactor Shotgun Surgery có thể đưa eligibility rule về một EligibilityPolicy và để controller/job gọi cùng contract.
- Test cần bảo vệ state transition, error mapping, payment provider mapping, certificate eligibility và report presentation.
- Ma trận sau refactor nên cho thấy requirement eligibility chủ yếu thay đổi policy owner và adapter cần thiết; manager không còn bị sửa cho các capability độc lập.
- Bằng chứng phản bác: manager chỉ điều phối; mỗi module có policy khác nhau; các file chỉ đổi adapter/contract; lịch sử requirement bị gộp ticket.
- Kết luận nên ghi mức chắc chắn, phạm vi dữ liệu, test và phần cần xác minh với domain owner.

## 28. Những sai lầm thường gặp

### 28.1. Nhầm nhiều file với Shotgun Surgery

Một thay đổi xuyên tầng có thể đúng thiết kế. Hãy tìm logic bị lặp hoặc owner không rõ.

### 28.2. Nhầm nhiều commit với Divergent Change

Một class có thể thay đổi nhiều lần vì cùng một capability. Nhóm theo lý do nghiệp vụ, không chỉ đếm commit.

### 28.3. Dùng ticket ID làm loại requirement

Một ticket có thể gom nhiều mục tiêu; nhiều ticket có thể cùng mô tả một loại thay đổi. Phân loại theo behavior và acceptance criteria.

### 28.4. Coi mọi consumer là duplication

Consumer có thể cần phản ứng khác nhau. Chỉ hợp nhất behavior có cùng semantics.

### 28.5. Chuyển mọi thứ vào một shared module

Shared module có thể trở thành Large Class, God Object hoặc điểm coupling trung tâm. Xác định owner và boundary.

### 28.6. Tách class chỉ để giảm số lý do trên giấy

Nếu class mới vẫn phụ thuộc qua lại và cùng thay đổi, smell chưa được giải quyết.

### 28.7. Bỏ qua test và compatibility

Thay đổi owner hoặc contract có thể làm đổi error mapping, event order, state transition và consumer behavior.

### 28.8. Kết luận từ lịch sử thiếu dữ liệu

Squash, merge, ticket thiếu metadata và migration lớn có thể làm số liệu sai lệch. Ghi rõ giới hạn.

## 29. Ghi nhớ

Divergent Change và Shotgun Surgery đều phản ánh chi phí thay đổi, nhưng cần bắt đầu điều tra từ hai hướng khác nhau:

- **Divergent Change:** bắt đầu từ class/module, hỏi vì sao nhiều loại requirement khác nhau cùng làm nơi đó thay đổi.
- **Shotgun Surgery:** bắt đầu từ requirement, hỏi vì sao một loại thay đổi phải sửa nhiều module hoặc nhiều bản sao logic.

Lịch sử yêu cầu giúp phân biệt nguyên nhân với nơi bị tác động. Ma trận requirement–module, diff, caller, ownership, test và co-change cung cấp bằng chứng để kiểm chứng. Số commit, số file hay số module chỉ là tín hiệu sàng lọc.

Trước khi refactor, hãy hỏi:

1. **Một module đang thay đổi vì nhiều capability độc lập hay vì một trách nhiệm cốt lõi?**
2. **Một requirement phải chạm nhiều module vì contract xuyên tầng hay vì rule bị phân tán?**
3. **Các diff có sửa cùng một logic hay chỉ adapter và presentation riêng?**
4. **Ai sở hữu invariant và behavior cần thay đổi?**
5. **Có thể tách trách nhiệm hoặc tập trung policy mà không tạo dependency mới không?**
6. **Test nào chứng minh semantics được giữ và consumer vẫn hoạt động?**
7. **Sau refactor, lịch sử thay đổi tương tự có ít phân tán hơn không?**

Mục tiêu không phải làm mọi requirement chỉ sửa một file hoặc mọi class chỉ có một loại commit. Mục tiêu là **mỗi capability có nơi sở hữu rõ, một thay đổi chỉ lan qua những boundary thực sự cần phản ứng, và lịch sử requirement cho thấy chi phí thay đổi đang giảm theo hướng có ý nghĩa**.
