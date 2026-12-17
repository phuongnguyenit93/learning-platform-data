# Retest lỗi đã sửa và regression các luồng liên quan

## 1. Vì sao phải retest và regression sau khi sửa lỗi?

Một lỗi được đánh dấu “đã sửa” mới chỉ cho biết đội phát triển đã thay đổi code, cấu hình, mapping hoặc dữ liệu liên quan. Điều đó chưa chứng minh lỗi đã biến mất trong môi trường kiểm thử, cũng chưa chứng minh thay đổi không làm hỏng một quy trình khác. Trong ERP, một thay đổi nhỏ ở quy tắc thuế, phân quyền, trạng thái chứng từ, định giá hoặc interface có thể tác động tới nhiều module và nhiều pháp nhân.

Ví dụ, sửa điều kiện phê duyệt PO có thể làm đúng trường hợp vượt hạn mức nhưng đồng thời bỏ qua bước phê duyệt ở một purchasing organization khác. Sửa mapping mã vật tư có thể làm interface nhận đúng một mã nhưng làm sai các mã có cùng tiền tố. Sửa cách tính giá vốn có thể giải quyết một giao dịch xuất kho nhưng làm lệch báo cáo tồn hoặc giá trị sổ cái.

Vì vậy, sau mỗi lần sửa cần thực hiện hai hoạt động liên quan:

- **Retest (kiểm thử xác nhận lỗi đã sửa):** chạy lại trường hợp đã thất bại để xác nhận đúng lỗi cũ không còn xảy ra và kết quả đáp ứng yêu cầu.
- **Regression testing (kiểm thử hồi quy):** chạy các trường hợp đã chọn ở những chức năng, dữ liệu, tích hợp và quy trình liên quan để phát hiện tác động ngoài dự kiến do thay đổi gây ra.

Retest trả lời: “Lỗi cụ thể này đã được khắc phục chưa?” Regression trả lời: “Sau thay đổi, những gì trước đây hoạt động đúng vẫn hoạt động đúng chứ?” Hai hoạt động bổ sung cho nhau; một test case có thể được dùng cho cả hai mục tiêu nếu nêu rõ mục đích và tiêu chí đánh giá.

Trong dịch vụ **ERP_IMPLEMENTATION**, retest và regression là một phần của quản lý defect, kiểm thử SIT/UAT, kiểm soát thay đổi, cutover và nghiệm thu. Chúng cần gắn với yêu cầu, defect, phiên bản build/configuration, dữ liệu, môi trường và bằng chứng thực thi.

### Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt retest, confirmation testing, regression testing và smoke testing.
- Xác định điều kiện để retest một defect đã được sửa.
- Phân tích phạm vi ảnh hưởng của thay đổi trên module, quy trình, pháp nhân, role, dữ liệu và interface.
- Chọn regression suite theo rủi ro và mức độ phụ thuộc.
- Thiết kế dữ liệu, bước chạy và expected result có thể tái lập.
- Quản lý retest thất bại, defect mở lại và lỗi hồi quy mới.
- Tổ chức kiểm thử sau thay đổi ở SIT, UAT, pre-production và sau go-live.
- Đánh giá bằng chứng, tiêu chí thoát và quyết định phát hành.

## 2. Phân biệt các loại kiểm thử sau thay đổi

| Hoạt động | Mục tiêu | Phạm vi điển hình | Câu hỏi chính |
|---|---|---|---|
| Retest/confirmation test | Xác nhận defect cụ thể đã được sửa | Test case đã tái hiện lỗi và biến thể cần thiết | Lỗi cũ còn xảy ra không? |
| Regression test | Phát hiện tác động ngoài dự kiến của thay đổi | Các chức năng và luồng có liên quan hoặc có rủi ro | Chức năng đang chạy đúng có bị hỏng không? |
| Smoke test | Kiểm tra nhanh build/môi trường có đủ ổn định để test tiếp | Các đường đi quan trọng, mức cơ bản | Hệ thống có thể bắt đầu kiểm thử không? |
| Sanity test | Kiểm tra hẹp một thay đổi hoặc vùng chức năng sau khi tích hợp | Phạm vi nhỏ, tập trung vào tính hợp lý | Thay đổi có hoạt động ở mức cơ bản không? |
| Re-test toàn bộ | Chạy lại một bộ test hoặc phạm vi lớn sau thay đổi lớn | Có thể là một phần hoặc toàn bộ regression suite | Phạm vi đã chọn có còn đạt không? |
| UAT retest | Người dùng nghiệp vụ xác nhận lỗi ảnh hưởng chấp nhận đã được sửa | Kịch bản nghiệp vụ và tiêu chí chấp nhận | Nghiệp vụ có thể tiếp tục chấp nhận quy trình không? |

Retest không đồng nghĩa chạy lại toàn bộ bộ kiểm thử. Regression cũng không có nghĩa phải chạy mọi test case sau mọi thay đổi. Phạm vi được chọn dựa trên rủi ro, tác động và bằng chứng về các phụ thuộc.

### 2.1. Một lần chạy có thể mang hai mục tiêu

Giả sử lỗi khiến PO dưới ngưỡng vẫn bị chuyển sang phê duyệt cấp cao. Test case tái hiện PO dưới ngưỡng sau khi sửa là retest. Cùng test case đó có thể nằm trong regression suite của quy trình mua hàng vì nó bảo vệ một hành vi vốn phải hoạt động đúng. Khi lập báo cáo, ghi rõ test case được dùng để xác nhận defect nào và bảo vệ quy trình nào.

### 2.2. Những điều không thể thay thế cho retest/regression

- Developer tự chạy unit test không thay thế kiểm thử tích hợp khi lỗi nằm ở luồng ERP–middleware–hệ thống đối tác.
- Build thành công không chứng minh logic nghiệp vụ đúng.
- Smoke test đạt không chứng minh các nhánh điều kiện và trường hợp biên đều đúng.
- Không có defect mới được báo cáo không chứng minh regression đã được kiểm thử đầy đủ.
- Người dùng nói “đã thử và thấy ổn” không thay thế evidence có dữ liệu, bước chạy và expected result.

## 3. Vòng đời defect và điểm bắt đầu retest

### 3.1. Trạng thái defect

Một quy trình defect điển hình:

1. **New/Logged:** ghi nhận lỗi cùng bước tái hiện và bằng chứng.
2. **Triaged:** xác nhận mức độ, phạm vi, owner và ưu tiên.
3. **Assigned/In progress:** giao người xử lý và phân tích nguyên nhân.
4. **Fixed/Resolved:** người phát triển khai báo đã sửa, ghi build/configuration hoặc change reference.
5. **Ready for retest:** thay đổi đã được triển khai vào môi trường kiểm thử, dữ liệu và điều kiện đã sẵn sàng.
6. **Retest passed:** lỗi cũ không tái hiện và expected result đạt.
7. **Regression passed:** phạm vi hồi quy được chọn đã chạy đạt.
8. **Closed:** người có thẩm quyền xác nhận evidence và đóng defect.

Nếu retest thất bại, defect phải được **Reopened** hoặc chuyển lại trạng thái xử lý theo quy trình quản lý lỗi. Không đóng defect chỉ vì developer đã chuyển trạng thái sang Fixed.

### 3.2. Điều kiện tối thiểu trước khi retest

- Có defect ID và mô tả lỗi rõ ràng.
- Có bước tái hiện, dữ liệu đầu vào, kết quả thực tế và expected result.
- Có severity/priority và quy trình bị ảnh hưởng.
- Có root cause hoặc ít nhất giả thuyết kỹ thuật được ghi lại.
- Có mô tả thay đổi: code, configuration, role, mapping, master data, interface hoặc job.
- Có build/version/change ID đã triển khai.
- Môi trường kiểm thử ổn định, có thể truy cập.
- Dữ liệu và trạng thái chứng từ đủ điều kiện để tái hiện.
- Có người thực hiện và người xác nhận phù hợp.

Nếu thay đổi chưa được đưa vào đúng môi trường hoặc không xác định được version, kết quả retest không đáng tin cậy. Cần dừng, làm rõ build/deployment trước khi đánh giá nghiệp vụ.

### 3.3. Retest theo nguyên nhân, không chỉ theo thông báo sửa lỗi

Một defect có thể có nhiều nguyên nhân hoặc triệu chứng. Ví dụ “không tạo được invoice” có thể do:

- Mapping supplier sai.
- Fiscal period bị khóa.
- Quyền post thiếu.
- PO/GR chưa đủ điều kiện.
- Interface gửi sai currency hoặc UOM.

Nếu chỉ thử lại một lần với dữ liệu khác, có thể vô tình né lỗi cũ. Retest phải tái tạo đúng điều kiện đã gây lỗi, sau đó kiểm tra thêm biến thể liên quan để xác nhận phạm vi sửa.

## 4. Ghi nhận defect đủ để tái hiện

### 4.1. Trường thông tin defect

| Trường | Nội dung |
|---|---|
| Defect ID | Mã lỗi duy nhất |
| Summary | Mô tả ngắn, nêu hành vi sai |
| Module/process | Module và luồng nghiệp vụ |
| Environment/build | Môi trường, build và cấu hình |
| Legal entity/org scope | Pháp nhân, plant, company code, purchasing org… |
| Role/user | Vai trò và danh tính kiểm thử phù hợp |
| Preconditions | Trạng thái master, chứng từ, kỳ kế toán và workflow |
| Steps to reproduce | Các bước tái hiện theo thứ tự |
| Test data | Mã dữ liệu và giá trị đầu vào |
| Expected result | Kết quả đúng theo requirement/rule |
| Actual result | Kết quả quan sát được |
| Evidence | Screenshot, log, request/response, document ID |
| Severity/priority | Mức ảnh hưởng và thứ tự xử lý |
| Root cause | Nguyên nhân đã xác minh hoặc giả thuyết |
| Fix reference | Change request, commit/build/config version |
| Retest result | Pass/Fail/Blocked và bằng chứng |
| Regression scope | Các luồng liên quan được chọn |

### 4.2. Viết expected result có thể kiểm chứng

Expected result phải cụ thể, có thể quan sát và đối chiếu. Tránh ghi “hệ thống chạy đúng” hoặc “không còn lỗi”.

Ví dụ:

- PO dưới ngưỡng được chuyển đúng cấp phê duyệt theo policy của LE01.
- Người tạo PO không thể tự phê duyệt chính PO đó.
- Một lần gửi lại cùng business key không tạo thêm sales order.
- Invoice được post vào đúng company code, fiscal period và tài khoản đối ứng.
- Quantity, UOM và valuation của stock movement khớp dữ liệu nguồn.
- Interface trả business response với document ID và trạng thái tương ứng.

### 4.3. Bảo toàn bằng chứng trước khi sửa

Giữ request/response, log, screenshot, document ID, timestamp, user, role, pháp nhân và dữ liệu đã gây lỗi. Nếu dữ liệu test bị sửa hoặc xóa trước khi tái hiện, có thể mất khả năng xác minh nguyên nhân. Dùng bản sao hoặc fixture riêng để tái lập; không chỉnh trực tiếp dữ liệu sản xuất để tạo lỗi.

## 5. Xác định phạm vi regression theo tác động

Regression bắt đầu bằng phân tích tác động (impact analysis), không bắt đầu bằng việc chọn ngẫu nhiên một số test case.

### 5.1. Các lớp tác động

| Lớp | Câu hỏi cần đặt ra | Ví dụ |
|---|---|---|
| Code/component | Component, class, service hoặc rule nào đổi? | Tax calculation service |
| Configuration | Setting, workflow, parameter hoặc threshold nào đổi? | Approval limit |
| Data/master | Danh mục hoặc mapping nào bị ảnh hưởng? | Supplier group, material mapping |
| Process | Bước trước/sau và nhánh ngoại lệ nào dùng logic đó? | PO → GR → Invoice → Payment |
| Integration | API, IDoc, EDI, queue, batch hoặc callback nào liên quan? | ERP gửi PO sang supplier portal |
| Security | Role, authorization object, scope hoặc workflow actor nào đổi? | Company code restriction |
| Organization | Pháp nhân, plant, warehouse hoặc purchasing org nào dùng chung? | Shared service AP |
| Reporting/GL | Báo cáo, journal, subledger hoặc reconciliation nào phụ thuộc? | GR/IR, inventory valuation |
| Operations | Job nền, lịch chạy, retry, volume hoặc close process nào chịu ảnh hưởng? | Nightly interface |

### 5.2. Dependency map

Lập bản đồ quan hệ giữa thành phần thay đổi và luồng sử dụng nó. Có thể dùng sơ đồ đơn giản:

~~~text
Changed component/rule
  ├─ Direct caller or configuration consumer
  ├─ Upstream process and input data
  ├─ Downstream process and posting
  ├─ Shared legal entities / organizational scopes
  ├─ Roles and workflow actors
  ├─ Interfaces, jobs and external systems
  └─ Reports, reconciliations and audit evidence
~~~

Ví dụ, thay đổi rule xác định payment block có thể ảnh hưởng AP invoice, payment proposal, payment release, bank file, vendor statement và cash forecast. Chỉ retest màn hình invoice là chưa đủ.

### 5.3. Tác động trực tiếp và gián tiếp

- **Direct impact:** thành phần hoặc quy tắc được sửa trực tiếp.
- **Indirect impact:** thành phần không đổi nhưng tiêu thụ đầu ra hoặc phụ thuộc hành vi của thành phần đã sửa.
- **Shared impact:** nhiều pháp nhân, module hoặc đối tác dùng chung cấu hình/component.
- **Negative impact:** quyền hoặc giao dịch vốn phải bị chặn nay có thể lọt qua.
- **Boundary impact:** thay đổi làm lệch cách xử lý ở đúng ngưỡng, ngày hiệu lực, currency, quantity hoặc trạng thái.

Regression phải bao gồm cả luồng thành công và luồng bị từ chối. Chỉ thử happy path có thể bỏ sót việc thay đổi làm rộng quyền hoặc bỏ qua kiểm soát.

### 5.4. Phân biệt phạm vi thay đổi nhỏ và lớn

Một sửa lỗi văn bản hiển thị có thể chỉ cần smoke test và một số regression giao diện. Thay đổi rule dùng chung, data model, authorization, pricing, posting, interface hoặc workflow nhiều pháp nhân cần phân tích rộng hơn. Không dùng số dòng code thay đổi làm thước đo duy nhất cho phạm vi test; một thay đổi một dòng trong rule dùng chung có thể có tác động rất lớn.

## 6. Chọn regression suite theo rủi ro

### 6.1. Các lớp regression suite

| Suite | Phạm vi | Khi nên dùng |
|---|---|---|
| Component/unit regression | Hàm, class, rule hoặc service bị thay đổi | Sau mỗi code fix |
| API/interface regression | Contract, mapping, status, retry và response | Khi sửa tích hợp hoặc schema |
| Process regression | Luồng nghiệp vụ đầu-cuối và nhánh ngoại lệ | Khi sửa quy trình hoặc workflow |
| Data/financial regression | Số lượng, giá trị, journal, subledger và báo cáo | Khi sửa posting, pricing, tax hoặc valuation |
| Security/authorization regression | Role, scope, approval và negative access | Khi sửa phân quyền hoặc workflow actor |
| Cross-entity regression | Nhiều company code, plant, purchasing org hoặc ledger | Khi thay đổi cấu hình dùng chung |
| Operational regression | Batch, job, volume, recovery, monitoring | Khi thay đổi vận hành hoặc xử lý nền |
| Full regression | Các suite quan trọng của release | Trước mốc phát hành lớn hoặc thay đổi diện rộng |

### 6.2. Chấm điểm ưu tiên

Có thể đánh giá từng luồng theo các yếu tố:

- Severity của defect gốc.
- Mức độ quan trọng của quy trình nghiệp vụ.
- Số module, pháp nhân và hệ thống phụ thuộc.
- Mức độ dùng chung của component/configuration.
- Tần suất giao dịch và giá trị tài chính.
- Khả năng phát hiện lỗi sau khi phát hành.
- Lịch sử lỗi hồi quy ở khu vực đó.
- Độ khó phục hồi hoặc đảo giao dịch.

Một mô hình điểm minh họa:

\[
Priority = Impact \times Likelihood \times Dependency
\]

Trong đó mỗi yếu tố có thể chấm từ 1 đến 5. Tổ chức phải định nghĩa thang điểm và ngưỡng chọn test suite; không dùng công thức này như một chuẩn bắt buộc cho mọi dự án.

### 6.3. Quy tắc chọn test

- Luôn chạy lại test case đã làm phát sinh defect.
- Thêm các biến thể của cùng rule: dưới ngưỡng, đúng ngưỡng, trên ngưỡng, ngày hiệu lực, trạng thái và pháp nhân khác.
- Chạy các test case dùng chung component hoặc cấu hình vừa sửa.
- Chạy luồng upstream/downstream nếu dữ liệu hoặc trạng thái đầu ra thay đổi.
- Chạy negative test cho điều kiện phải bị từ chối.
- Ưu tiên test có lịch sử lỗi, giá trị giao dịch cao hoặc hậu quả khó đảo ngược.
- Ghi rõ test nào bị loại khỏi phạm vi và lý do.

Không chọn regression suite chỉ dựa trên thời gian có sẵn. Nếu thời gian không đủ, báo rõ phần rủi ro chưa được kiểm thử để người có thẩm quyền quyết định.

## 7. Thiết kế dữ liệu và điều kiện kiểm thử

### 7.1. Test data phải tái lập

Một test case chỉ có thể lặp lại đáng tin cậy khi dữ liệu và trạng thái ban đầu được xác định. Cần ghi:

- Pháp nhân, company code, plant, warehouse hoặc purchasing organization.
- Master data và mapping version.
- Role/user, approval limit và delegation.
- Trạng thái chứng từ trước khi chạy.
- Ngày chứng từ, posting date, fiscal period và timezone.
- Currency, exchange rate, tax code và UOM.
- Quantity, price, tolerance và threshold.
- Trạng thái interface, queue, batch và dependency.
- Các chứng từ tham chiếu và quan hệ với dữ liệu khác.

### 7.2. Dùng dữ liệu độc lập và có thể reset

Ưu tiên test data riêng hoặc bản sao được kiểm soát. Nếu test làm thay đổi trạng thái chứng từ, cần có phương án reset, reversal hoặc tạo fixture mới. Không dùng lại một document ID đã được post hoặc thanh toán nếu hệ thống không cho phép lặp đúng cách.

Với các luồng tài chính, reversal không luôn tương đương xóa dữ liệu. Phải ghi rõ chứng từ gốc, chứng từ đảo, kỳ kế toán và ảnh hưởng đến báo cáo. Với interface, kiểm tra idempotency và business key để test retry không tạo dữ liệu trùng.

### 7.3. Dữ liệu nhạy cảm

Không sao chép dữ liệu cá nhân, tài khoản ngân hàng, giá mua hoặc dữ liệu khách hàng thật sang môi trường test nếu chưa có cơ sở và biện pháp bảo vệ phù hợp. Dùng dữ liệu giả lập hoặc masking; giữ các quan hệ cần thiết để test vẫn có ý nghĩa.

### 7.4. Ma trận dữ liệu biên

Đối với logic có ngưỡng, phải kiểm thử:

| Loại dữ liệu | Ví dụ |
|---|---|
| Dưới ngưỡng | Amount = threshold − smallest unit |
| Đúng ngưỡng | Amount = threshold |
| Trên ngưỡng | Amount = threshold + smallest unit |
| Rỗng/không hợp lệ | Thiếu currency, UOM, partner hoặc approval group |
| Biên thời gian | Trước, đúng và sau ngày hiệu lực |
| Khác pháp nhân | LE01, LE02 và pháp nhân không được cấp |
| Khác trạng thái | Draft, pending, approved, posted, reversed |
| Trùng lặp | Cùng business key, message ID mới hoặc payload thay đổi |

Không giả định phép so sánh ngưỡng dùng dấu lớn hơn hay lớn hơn/bằng; phải lấy quy tắc từ yêu cầu nghiệp vụ đã phê duyệt.

## 8. Môi trường, build và cấu hình

### 8.1. Xác định đúng phiên bản

Mỗi lần chạy phải ghi:

- Environment và client/tenant.
- Application/build version.
- Transport/change request hoặc configuration package.
- Phiên bản role, workflow, mapping và master data liên quan.
- Database/schema hoặc API version nếu có thay đổi.
- Ngày giờ triển khai và trạng thái job/interface.

Không so sánh kết quả của hai lần chạy nếu không biết phiên bản khác nhau ở đâu. Một test pass trên build cũ không xác nhận fix trên build mới.

### 8.2. Kiểm tra parity giữa môi trường

SIT, UAT, pre-production và production có thể khác về:

- Feature flag, parameter và workflow configuration.
- Role/authorization và user provisioning.
- Master data và mapping.
- Endpoint, certificate, firewall và interface route.
- Volume, batch schedule và job concurrency.
- Tax configuration, exchange rate và fiscal calendar.

Ghi nhận khác biệt có thể ảnh hưởng test. Không yêu cầu mọi môi trường giống hệt production nếu dữ liệu hoặc kết nối phải được giả lập, nhưng mọi khác biệt trọng yếu phải được hiểu và kiểm soát.

### 8.3. Smoke test sau deployment

Sau khi triển khai fix:

1. Xác nhận build/configuration đúng.
2. Xác nhận ứng dụng và dependency khởi động.
3. Kiểm tra đăng nhập và quyền tối thiểu.
4. Kiểm tra kết nối interface/job cần cho test.
5. Chạy một đường nghiệp vụ cơ bản không gây tác động tài chính ngoài dự kiến.
6. Xác nhận log không có lỗi nghiêm trọng.

Nếu smoke test fail, chưa chạy regression rộng; xử lý môi trường hoặc deployment trước để tránh kết quả nhiễu.

## 9. Trình tự thực hiện retest và regression

### Bước 1. Xác nhận fix sẵn sàng

Đọc defect, expected result, root cause, change reference và điều kiện tái hiện. Xác nhận bản sửa đã triển khai đúng môi trường.

### Bước 2. Kiểm tra smoke

Xác nhận hệ thống, quyền, interface và dữ liệu cơ bản sẵn sàng. Ghi lại build/configuration thực tế.

### Bước 3. Tái lập điều kiện defect

Chuẩn bị đúng master, trạng thái chứng từ, user/role, pháp nhân, ngày và payload. Nếu không tái lập được precondition, ghi Blocked/Not reproducible với nguyên nhân; không tự đánh dấu Pass.

### Bước 4. Chạy retest

Thực hiện lại đúng các bước đã ghi trong defect. Đối chiếu expected với actual, lưu evidence và document ID. Chạy thêm biến thể có liên quan tới root cause nếu cần.

### Bước 5. Chạy regression

Theo impact analysis, chạy suite component, interface, process, finance, security, cross-entity hoặc operations. Chạy cả positive và negative path.

### Bước 6. Đánh giá kết quả

Phân biệt:

- Retest Pass, Regression Pass.
- Retest Pass, Regression Fail.
- Retest Fail.
- Blocked do môi trường/dữ liệu/dependency.
- Not run, Deferred hoặc Out of scope.

Không gộp Blocked, Not run và Pass.

### Bước 7. Quản lý defect mới và mở lại defect cũ

Nếu lỗi cũ tái hiện, reopen defect gốc và liên kết với build/fix mới. Nếu phát hiện lỗi mới do thay đổi, tạo defect mới và liên kết regression test, change reference và component liên quan.

### Bước 8. Sign-off và cập nhật trạng thái

Test lead tổng hợp evidence; process owner xác nhận kết quả nghiệp vụ; technical owner xác nhận phiên bản và triển khai; release owner quyết định có đủ điều kiện tiếp tục hay không.

## 10. Ví dụ xuyên suốt: sửa lỗi định tuyến phê duyệt PO

### 10.1. Mô tả defect

Chính sách của LE01 quy định:

- PO có giá trị dưới 100 triệu VND: trưởng bộ phận duyệt.
- PO từ 100 triệu VND trở lên: trưởng bộ phận và giám đốc tài chính duyệt.

Defect DEF-PO-014: PO đúng 100 triệu VND chỉ đi qua trưởng bộ phận, không chuyển tới giám đốc tài chính. Root cause được xác minh là điều kiện cấu hình dùng “lớn hơn 100 triệu” thay vì “lớn hơn hoặc bằng 100 triệu”.

Fix reference: thay đổi workflow rule APPR-LE01-03, phiên bản 2.4.7. Đây là dữ kiện ví dụ để minh họa cách retest và regression.

### 10.2. Retest lỗi gốc

Precondition:

- Pháp nhân LE01.
- PO ở trạng thái Draft, chưa có approval history.
- Currency VND, tổng giá trị 100.000.000 VND.
- Người tạo có role Buyer; hai approver có đúng hạn mức và scope.

Steps:

1. Tạo PO mới với giá trị đúng 100.000.000 VND.
2. Submit PO.
3. Kiểm tra workflow instance và danh sách approver.
4. Kiểm tra trạng thái PO và audit trail.

Expected result:

- PO được chuyển tới trưởng bộ phận và giám đốc tài chính theo đúng thứ tự/policy.
- Không thể release hoặc gửi PO tới nhà cung cấp trước khi đủ phê duyệt.
- Approval history ghi đúng người, thời điểm, hạn mức và quyết định.

Nếu giám đốc tài chính không xuất hiện, retest Fail và DEF-PO-014 phải được mở lại.

### 10.3. Regression quanh ngưỡng

| Test ID | Giá trị PO | Kết quả mong đợi |
|---|---:|---|
| PO-REG-01 | 99.999.999 VND | Chỉ trưởng bộ phận duyệt |
| PO-REG-02 | 100.000.000 VND | Trưởng bộ phận và giám đốc tài chính duyệt |
| PO-REG-03 | 100.000.001 VND | Trưởng bộ phận và giám đốc tài chính duyệt |
| PO-REG-04 | 0 hoặc giá trị không hợp lệ | Bị validation từ chối theo rule |
| PO-REG-05 | PO LE02 có threshold khác | Áp dụng đúng policy LE02 |
| PO-REG-06 | PO bằng USD | Quy đổi theo exchange rate và policy đã duyệt |
| PO-REG-07 | PO đổi giá trị sau khi submit | Workflow được tính lại hoặc yêu cầu submit lại theo policy |
| PO-REG-08 | Buyer tự approve PO | Bị chặn theo maker-checker |
| PO-REG-09 | Approver hết hạn role | Không được duyệt |
| PO-REG-10 | Approver dùng delegation hợp lệ | Chỉ người nhận ủy quyền đúng scope/hạn mức được duyệt |
| PO-REG-11 | PO bị reject rồi submit lại | Lịch sử cũ giữ nguyên, vòng phê duyệt mới đúng |
| PO-REG-12 | Hủy PO khi đang chờ duyệt | Workflow đóng/hủy theo chính sách, không còn task treo |

Retest PO-REG-02 xác nhận defect gốc. Các test còn lại bảo vệ biên ngưỡng, pháp nhân khác, currency, thay đổi sau submit, quyền và vòng đời workflow.

### 10.4. Luồng downstream cần regression

Sau khi PO được duyệt, kiểm tra các bước tiếp theo:

- PO output/EDI gửi đúng phiên bản và trạng thái.
- Supplier portal chỉ nhận PO đã được release.
- Goods receipt tham chiếu đúng PO và không nhận vượt tolerance.
- Invoice matching sử dụng đúng quantity/price đã duyệt.
- GR/IR và AP posting đúng tài khoản, company code và kỳ.
- Payment proposal không lấy PO còn bị block hoặc invoice chưa đủ điều kiện.
- Báo cáo commitment và approval audit phản ánh đúng trạng thái.

Nếu workflow rule chỉ thay đổi người duyệt nhưng không thay đổi dữ liệu đầu ra, vẫn cần kiểm tra các luồng tiêu thụ trạng thái release và approval history.

## 11. Ví dụ khác: sửa lỗi mapping interface

### 11.1. Defect

ERP gửi mã vật tư tới hệ thống WMS. Một mapping rule cắt mất ký tự cuối làm hai mã nguồn khác nhau cùng map về một mã đích. Ví dụ MAT-1001 và MAT-1002 cùng bị gửi thành MAT-100. Sau khi sửa, mapping phải giữ nguyên định danh.

### 11.2. Retest

- Gửi đúng payload đã gây lỗi.
- Kiểm tra mã nguồn, mã đích, quantity, UOM, warehouse và correlation ID.
- Xác nhận MAT-1001 map đúng mã đích tương ứng.
- Đối chiếu response của WMS và trạng thái xử lý tại ERP.
- Retry cùng business key không tạo movement hoặc message nghiệp vụ trùng.

### 11.3. Regression

- Mã có cùng tiền tố và khác ký tự cuối.
- Mã ngắn nhất/dài nhất theo schema.
- Mã có số 0 ở đầu hoặc ký tự đặc biệt được phép.
- Mã không có mapping phải bị từ chối hoặc đưa vào exception.
- Nhiều warehouse và pháp nhân dùng chung mapping.
- Interface retry, replay và phản hồi muộn.
- Tổng quantity/value trước và sau mapping không thay đổi ngoài dự kiến.

Ví dụ này cho thấy regression không chỉ kiểm tra mã đã sửa. Nó phải kiểm tra các mã lân cận có nguy cơ bị ảnh hưởng bởi cùng quy tắc.

## 12. Ma trận tác động và test coverage

### 12.1. Impact-to-test matrix

| Thành phần thay đổi | Retest trực tiếp | Regression tối thiểu cần cân nhắc |
|---|---|---|
| Approval rule | Test case tạo defect | Ngưỡng, pháp nhân, currency, role, delegation, reject/resubmit |
| Tax calculation | Giao dịch sai thuế | Tax code, exempt, reverse charge, rounding, credit memo, GL |
| Material mapping | Mã gây lỗi | Mã gần giống, UOM, plant, warehouse, interface retry |
| Authorization | User/action bị lỗi | Positive/negative access, account phụ, API, workflow, scope khác |
| Inventory valuation | Movement gây sai giá trị | Receipt, issue, transfer, return, count adjustment, subledger/GL |
| Payment block | Invoice/payment gây lỗi | Proposal, approval, bank file, cancellation, duplicate payment guard |
| Data migration | Bản ghi lỗi | Control total, duplicate, rejected records, downstream transactions |
| Interface schema | Payload lỗi | Backward compatibility, optional fields, invalid payload, retry/replay |
| Batch/job | Job lỗi | Restart, rerun, duplicate prevention, schedule, volume và monitoring |

### 12.2. Traceability

Mỗi defect phải liên kết tới:

- Requirement/business rule.
- Original failing test case.
- Root cause và change reference.
- Component/configuration/data scope.
- Retest cases.
- Regression cases và lý do chọn.
- Kết quả, evidence và defect mới nếu có.
- Sign-off và release decision.

Traceability giúp chứng minh vì sao một test được chọn, test nào chưa chạy và thay đổi nào được xác nhận. Nếu một test case được tái sử dụng ở nhiều release, phải giữ version của test script và dữ liệu.

### 12.3. Đo độ bao phủ

Có thể báo cáo:

- Tỷ lệ defect có retest case.
- Tỷ lệ impact item có ít nhất một regression test.
- Tỷ lệ test case trong scope đã chạy.
- Tỷ lệ pass/fail/blocked/not run.
- Tỷ lệ test có evidence đầy đủ.
- Số lỗi hồi quy mới theo component và severity.

Không dùng một tỷ lệ coverage tổng để che khuất việc một luồng Critical chưa được test. Cần phân tích coverage theo process, pháp nhân, interface và mức rủi ro.

## 13. Phân loại kết quả và xử lý lỗi

### 13.1. Pass

Test Pass khi:

- Preconditions và phiên bản đúng.
- Tất cả bước thực hiện thành công.
- Actual result khớp expected result.
- Không có side effect trái yêu cầu.
- Evidence đủ để người khác xác minh.

### 13.2. Fail

Test Fail khi:

- Lỗi gốc vẫn tái hiện.
- Expected result không đạt.
- Có sai lệch dữ liệu, quyền, workflow, posting hoặc interface.
- Một luồng liên quan bị hỏng do thay đổi.
- Hệ thống cho phép hành động đáng lẽ phải bị chặn.

Tạo hoặc reopen defect với dữ liệu và evidence cụ thể. Không sửa expected result để biến lỗi thành Pass nếu business owner chưa phê duyệt thay đổi yêu cầu.

### 13.3. Blocked

Blocked khi không thể chạy do môi trường, dữ liệu, quyền, dependency, interface hoặc fixture chưa sẵn sàng. Ghi nguyên nhân, người xử lý, ảnh hưởng và thời điểm dự kiến chạy lại.

Blocked không phải Pass. Nếu test Critical bị Blocked, release gate phải xem đây là rủi ro chưa được kiểm chứng.

### 13.4. Not run/Deferred/Out of scope

- **Not run:** chưa thực hiện.
- **Deferred:** hoãn có quyết định và ngày chạy lại.
- **Out of scope:** được loại khỏi phạm vi với lý do và người phê duyệt.

Không dùng các trạng thái này thay cho nhau. Báo cáo phải chỉ rõ phần chưa có bằng chứng.

### 13.5. Khi retest thất bại

1. Giữ lại evidence và trạng thái môi trường.
2. Reopen defect gốc, không tạo defect trùng nếu cùng nguyên nhân.
3. Ghi rõ kết quả mới và build/configuration.
4. Xem lại root cause và giả định ban đầu.
5. Xác định có cần rollback fix hoặc bổ sung sửa đổi.
6. Cập nhật impact analysis và regression scope.
7. Chỉ retest lại sau khi có change reference mới.

### 13.6. Khi regression phát hiện lỗi mới

Tạo defect mới, liên kết với change gây tác động, test case phát hiện, component và luồng bị ảnh hưởng. Đánh giá severity theo hậu quả nghiệp vụ, không chỉ theo việc test case nào thất bại. Có thể phải mở rộng regression sang các consumer khác của component.

## 14. Tự động hóa retest và regression

### 14.1. Khi nào nên tự động hóa?

Ưu tiên tự động hóa các test:

- Lặp lại thường xuyên sau mỗi build hoặc transport.
- Có bước và expected result ổn định.
- Dữ liệu có thể tạo/reset an toàn.
- Có kết quả máy đọc được, như API response, document status, totals hoặc authorization result.
- Có giá trị cao khi chạy nhanh và thường xuyên.

Ví dụ: kiểm tra API mapping, rule approval theo ngưỡng, quyền truy cập, duplicate prevention, status transition và đối chiếu số lượng/giá trị.

### 14.2. Những trường hợp cần người kiểm thử

Một số kiểm tra vẫn cần nghiệp vụ hoặc chuyên gia đánh giá:

- Quy trình nhiều ngoại lệ và quyết định phụ thuộc ngữ cảnh.
- Bố cục chứng từ hoặc trải nghiệm người dùng quan trọng.
- Quyết định kế toán, thuế hoặc kiểm soát cần judgment.
- Workflow có delegation, escalation và hành vi người dùng thực tế.
- Dữ liệu khó tạo giả lập hoặc tác động không thể đảo dễ dàng.

Tự động hóa không thay thế sign-off nghiệp vụ. Kết quả máy chạy phải được review và gắn với yêu cầu.

### 14.3. Thiết kế automation bền vững

- Dùng selector/API ổn định, tránh phụ thuộc vị trí giao diện dễ thay đổi.
- Tạo dữ liệu test có prefix hoặc namespace riêng.
- Có cleanup/reset hoặc reversal an toàn.
- Không hard-code user, password, token hoặc secret trong script.
- Ghi build, environment, test data ID và run ID.
- Tách lỗi ứng dụng khỏi lỗi môi trường hoặc test harness.
- Thu thập log, request/response và document ID khi fail.
- Hỗ trợ chạy lại mà không tạo duplicate hoặc gây side effect.
- Version hóa test script và mapping test data.

### 14.4. Pipeline sau khi sửa lỗi

Một pipeline có thể thực hiện:

1. Deploy build/configuration vào môi trường test.
2. Chạy smoke test.
3. Chạy unit/component tests.
4. Chạy retest cho defect đã sửa.
5. Chạy regression suite ưu tiên cao.
6. Chạy integration/process tests cần thiết.
7. Xuất report và evidence.
8. Chặn bước promote nếu test bắt buộc fail hoặc còn trạng thái chưa xử lý.

Không tự động promote chỉ vì tất cả test script trả exit code 0. Cần kiểm tra test thực sự đã chạy, đúng version và đúng dữ liệu.

## 15. Kiểm soát chất lượng test case và test script

### 15.1. Tiêu chí test case tốt

- Có mục tiêu rõ: retest defect nào hay regression cho luồng nào.
- Có precondition và dữ liệu cụ thể.
- Có bước chạy đủ rõ để người khác tái lập.
- Expected result đo được, gồm cả dữ liệu và trạng thái.
- Nêu pháp nhân, role, interface và version liên quan.
- Có cleanup hoặc hướng xử lý dữ liệu sau test.
- Có liên kết requirement, defect và change.

### 15.2. Quản lý test script version

Khi requirement hoặc workflow thay đổi, test script có thể cần cập nhật. Lưu:

- Test case ID và version.
- Người tạo/sửa và ngày hiệu lực.
- Lý do sửa.
- Requirement/defect/change liên quan.
- Dữ liệu và expected result thay đổi.
- Người review/phê duyệt.

Không sửa test script cũ sau khi chạy rồi dùng bản đã sửa để chứng minh lần chạy trước đạt. Giữ version đã thực thi và tạo version mới cho lần chạy tiếp theo.

### 15.3. Tránh false pass và false fail

**False pass** có thể xuất hiện khi:

- Script chỉ kiểm tra màn hình hiển thị thông báo thành công mà không kiểm tra chứng từ đích.
- Dữ liệu cũ làm test bỏ qua bước đang cần kiểm tra.
- Test bắt lỗi quá rộng rồi coi lỗi bất kỳ là kết quả mong đợi.
- Assertion chỉ kiểm tra tổng mà không kiểm tra từng dòng/đối tượng.
- Test chạy trên build cũ.

**False fail** có thể xuất hiện khi:

- Environment hoặc interface không ổn định.
- Test data bị dùng chung và thay đổi bởi test khác.
- Expected result không cập nhật theo requirement đã duyệt.
- Test phụ thuộc thời gian hoặc thứ tự chạy không được kiểm soát.

Khi có nghi ngờ, phân loại đúng nguyên nhân trước khi kết luận lỗi ứng dụng.

## 16. Kiểm thử sau thay đổi theo từng giai đoạn ERP

### 16.1. Unit/component và configuration test

Developer hoặc configuration specialist kiểm tra logic, điều kiện, permission và rule ở phạm vi nhỏ. Đây là lớp sớm để phát hiện lỗi trước khi chạy end-to-end.

### 16.2. SIT

SIT xác nhận các thành phần và hệ thống phối hợp đúng:

- ERP ↔ middleware ↔ đối tác.
- PO ↔ GR ↔ invoice ↔ payment.
- WMS ↔ inventory ↔ valuation.
- HR/IAM ↔ role provisioning ↔ workflow.
- Subledger ↔ GL ↔ reporting.

Sau fix interface hoặc workflow, retest cần kiểm tra cả request, response, trạng thái và dữ liệu được ghi ở các hệ thống.

### 16.3. UAT

Business user chạy lại kịch bản lỗi ảnh hưởng chấp nhận và regression của quy trình họ sở hữu. UAT cần:

- Dữ liệu và vai trò gần thực tế.
- Expected result được process owner phê duyệt.
- Xác nhận ngoại lệ và tác động đến vận hành.
- Bằng chứng và sign-off của người có thẩm quyền.

Không yêu cầu business user đánh giá chi tiết code; họ xác nhận hành vi nghiệp vụ và khả năng vận hành.

### 16.4. Pre-production và cutover rehearsal

Ở pre-production, kiểm tra build, role, configuration, interface endpoint, batch schedule, volume và runbook. Nếu fix chạm migration/cutover, chạy lại control total, reconciliation, retry/reversal và quy trình rollback có liên quan.

### 16.5. Sau go-live

Với hotfix hoặc thay đổi khẩn cấp:

- Xác nhận change được phê duyệt và triển khai đúng.
- Chạy smoke test an toàn.
- Retest lỗi trong production chỉ khi có dữ liệu/quy trình an toàn và được phép.
- Ưu tiên kiểm tra read-only hoặc giao dịch kiểm soát; tránh tạo chứng từ tài chính thử trên production.
- Chạy regression ở môi trường phù hợp trước khi mở rộng.
- Theo dõi log, queue, error rate, posting, access và business KPI.
- Có kế hoạch rollback/forward-fix và người trực.

Không dùng production làm môi trường thử nghiệm thông thường. Nếu không thể kiểm thử một điều kiện trên production, giữ test evidence từ môi trường được kiểm soát và xác minh bằng monitoring sau phát hành.

## 17. Tiêu chí phát hành và quyết định tiếp tục

### 17.1. Exit criteria

Trước khi đóng defect hoặc promote release, xác nhận:

- Retest cho defect trọng yếu đã Pass.
- Regression bắt buộc theo impact analysis đã Pass.
- Không còn defect Critical/High chưa có quyết định xử lý.
- Test Blocked/Not run có đánh giá rủi ro và người chấp nhận.
- Evidence đầy đủ, truy được build/configuration và dữ liệu.
- Các luồng tài chính, quyền, tích hợp và pháp nhân trọng yếu đã được xác nhận.
- UAT/process owner đã sign-off nếu thay đổi ảnh hưởng nghiệp vụ.
- Runbook, monitoring và rollback/forward-fix sẵn sàng khi cần.

### 17.2. Quyết định theo tình trạng

| Tình trạng | Quyết định tham khảo |
|---|---|
| Retest Pass, regression Pass, evidence đủ | Có thể đề xuất đóng defect/promote theo quy trình |
| Retest Fail | Reopen defect; không promote thay đổi liên quan |
| Retest Pass, regression Fail | Giữ release; đánh giá lỗi hồi quy và mở defect mới |
| Critical test Blocked | Không coi là đạt; escalation và quyết định rõ ràng |
| Chỉ còn Low issue có workaround | Xem xét chấp nhận có owner, hạn xử lý và residual risk |
| Không rõ build/data version | Kết quả không hợp lệ; chạy lại sau khi xác định version |

### 17.3. Không dùng tỷ lệ Pass đơn lẻ

Ví dụ 98% test Pass nhưng hai test Critical về payment authorization và GL posting chưa chạy thì release chưa có bằng chứng đủ. Báo cáo cần hiển thị severity, process, pháp nhân, trạng thái chưa chạy và tác động của từng test trọng yếu.

## 18. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Developer/configuration specialist | Phân tích nguyên nhân, sửa lỗi, ghi change reference và unit/component test |
| Test analyst | Tái hiện defect, thiết kế retest/regression, quản lý dữ liệu và evidence |
| Test lead | Impact analysis, chọn suite, phân bổ người chạy, theo dõi defect và báo cáo exit criteria |
| Integration owner | Kiểm tra interface, mapping, retry, response và hệ thống phụ thuộc |
| Process owner | Xác nhận expected result và mức chấp nhận nghiệp vụ |
| Business user/UAT tester | Thực hiện kịch bản thực tế và xác nhận khả năng vận hành |
| Security/IAM owner | Xác nhận role, scope, workflow actor và negative access |
| Data owner | Xác nhận master data, mapping, quality và control totals |
| Release manager | Điều phối deployment, go/no-go, rollback và thông tin phát hành |
| Project/Steering owner | Chấp nhận residual risk theo thẩm quyền |

Người sửa lỗi không nên là người duy nhất tự xác nhận lỗi đã được sửa. Với lỗi ảnh hưởng tài chính, phân quyền hoặc kiểm soát nội bộ, cần tester/process owner độc lập xác nhận.

## 19. Mẫu biểu dùng trong dự án

### 19.1. Mẫu retest record

~~~text
DEFECT ID:
ORIGINAL TEST CASE:
PROCESS / MODULE:
LEGAL ENTITY / ORG SCOPE:
ENVIRONMENT / BUILD / CONFIG VERSION:
ROOT CAUSE:
FIX / CHANGE REFERENCE:
PRECONDITIONS / TEST DATA:
REPRODUCTION STEPS:
EXPECTED RESULT:
ACTUAL RESULT:
RETEST STATUS: PASS / FAIL / BLOCKED
EVIDENCE REFERENCES:
EXECUTED BY / EXECUTION TIME:
REVIEWED BY:
REOPENED DEFECT (IF ANY):
~~~

### 19.2. Mẫu regression impact record

~~~text
CHANGE / DEFECT ID:
CHANGED COMPONENT / RULE:
DIRECT DEPENDENCIES:
INDIRECT / DOWNSTREAM DEPENDENCIES:
LEGAL ENTITIES / ORG SCOPES:
ROLES / WORKFLOWS:
INTERFACES / JOBS:
FINANCIAL / REPORTING IMPACT:
SELECTED REGRESSION SUITE:
TEST CASES INCLUDED:
TEST CASES EXCLUDED AND REASON:
RISK / PRIORITY:
OWNER / APPROVER:
~~~

### 19.3. Mẫu kết quả chạy

~~~text
TEST RUN ID:
TEST CASE ID / VERSION:
PURPOSE: RETEST / REGRESSION / SMOKE
ENVIRONMENT / BUILD:
DATA SET / USER / ROLE:
PRECONDITION VERIFIED:
ACTUAL RESULT:
STATUS: PASS / FAIL / BLOCKED / NOT RUN
DEFECT ID:
EVIDENCE:
EXECUTOR:
REVIEWER:
~~~

## 20. Bài tập vận dụng

### Đề bài

Một dự án ERP đang chuẩn bị phát hành build 2.4.7. Defect DEF-PO-014 đã được sửa trong workflow rule APPR-LE01-03. Chính sách LE01 quy định PO dưới 100 triệu VND do trưởng bộ phận duyệt; PO từ 100 triệu VND trở lên cần trưởng bộ phận và giám đốc tài chính duyệt. Lỗi cũ: PO đúng 100 triệu chỉ đi qua trưởng bộ phận. Root cause là điều kiện dùng “lớn hơn” thay vì “lớn hơn hoặc bằng”.

Ngoài ra, cùng release có thay đổi:

- Một rule payment block dùng chung cho LE01 và LE02.
- Mapping vật tư ERP–WMS để sửa trường hợp mã vật tư bị cắt ký tự cuối.
- Một role approver được thu hẹp scope theo company code.

Nhóm test có thời gian giới hạn. Test data đã có PO ở các mức 99.999.999, 100.000.000 và 100.000.001 VND; có invoice đang bị payment block; có hai mã vật tư MAT-1001 và MAT-1002; có user được cấp approver role ở LE01 và LE02.

**Yêu cầu:**

1. Viết mục tiêu và điều kiện sẵn sàng cho retest DEF-PO-014.
2. Xác định các test case phải chạy lại quanh ngưỡng 100 triệu.
3. Lập impact analysis cho payment block, mapping ERP–WMS và role scope; chọn regression suite theo rủi ro.
4. Phân biệt test nào là retest, test nào là regression, test nào có thể phục vụ cả hai.
5. Nêu precondition và expected result cho mỗi test trọng yếu.
6. Xử lý tình huống retest Pass nhưng regression ở LE02 Fail.
7. Xử lý test payment block bị Blocked do interface đối tác ngừng hoạt động.
8. Nêu evidence và exit criteria cần có trước khi đề xuất phát hành.

### Gợi ý tự đối chiếu

- Retest phải dùng PO đúng 100.000.000 VND ở LE01, workflow rule 2.4.7, role và approver hợp lệ; xác nhận có đủ hai bước duyệt và không release trước khi hoàn tất.
- Regression quanh ngưỡng gồm 99.999.999, 100.000.000 và 100.000.001 VND; thêm LE02 với threshold riêng, currency khác nếu policy hỗ trợ, đổi amount sau submit, reject/resubmit, maker self-approval và delegation.
- Payment block là thay đổi dùng chung nên regression cả LE01 và LE02, invoice eligible/ineligible, payment proposal, release, bank file và trạng thái sau khi block được gỡ.
- Mapping cần kiểm tra MAT-1001/MAT-1002, mã có cùng tiền tố, mã không map, UOM, warehouse, retry và đối chiếu quantity.
- Role scope cần positive test ở company code được phép và negative test ở company code ngoài scope; kiểm tra cả workflow, API và account phụ.
- Retest Pass nhưng LE02 regression Fail nghĩa là lỗi gốc đã sửa nhưng release vẫn có regression defect; giữ release, mở defect mới, phân tích nguyên nhân và mở rộng suite theo shared rule.
- Payment test Blocked vì interface outage không được đánh dấu Pass. Ghi dependency, owner, thời gian, test thay thế nếu hợp lệ và quyết định rủi ro; chạy lại end-to-end khi interface phục hồi.
- Evidence gồm build/config version, defect/change ID, data ID, user/role, pháp nhân, workflow history, request/response, document ID, log, expected/actual và người review.

## 21. Checklist retest và regression trước khi đóng defect

- [ ] Defect có bước tái hiện, precondition, expected/actual và evidence.
- [ ] Root cause hoặc giả thuyết đã được ghi nhận.
- [ ] Fix reference, build và configuration version đã xác định.
- [ ] Fix đã triển khai đúng môi trường.
- [ ] Smoke test và dependency check đạt.
- [ ] Dữ liệu tái hiện lỗi được bảo toàn và có thể reset.
- [ ] Retest dùng đúng điều kiện gây lỗi ban đầu.
- [ ] Expected result được đối chiếu ở trạng thái/dữ liệu thực tế.
- [ ] Regression impact analysis bao gồm direct, indirect và shared dependency.
- [ ] Phạm vi pháp nhân, role, interface, job và downstream process được xem xét.
- [ ] Có positive, negative, boundary và error-path tests phù hợp.
- [ ] Regression suite được chọn theo rủi ro, có lý do cho test bị loại.
- [ ] Test Blocked/Not run/Deferred được ghi rõ, không tính Pass.
- [ ] Defect cũ được reopen khi retest Fail.
- [ ] Regression defect mới được tạo và liên kết với change.
- [ ] Evidence có run ID, build, test data, user/role và timestamp.
- [ ] Process owner xác nhận kết quả nghiệp vụ khi cần.
- [ ] Exit criteria và residual risk được người có thẩm quyền chấp nhận.
- [ ] Runbook, monitoring và rollback/forward-fix sẵn sàng cho thay đổi trọng yếu.

## 22. Ghi nhớ

Retest xác nhận lỗi cụ thể đã được sửa bằng cách tái tạo đúng điều kiện gây lỗi và kiểm tra expected result. Regression kiểm tra các chức năng và luồng liên quan để phát hiện tác động phụ của thay đổi. Phạm vi regression phải xuất phát từ root cause và impact analysis, bao gồm component, cấu hình, dữ liệu, quy trình upstream/downstream, pháp nhân, role, interface, báo cáo và vận hành.

Kết quả chỉ đáng tin cậy khi có đúng build, môi trường, dữ liệu, precondition và evidence. Pass, Fail, Blocked và Not run phải được phân biệt; retest thất bại cần mở lại defect, còn regression thất bại cần tạo hoặc liên kết defect mới. Việc đóng lỗi và phát hành phải dựa trên các test trọng yếu đã đạt, rủi ro chưa kiểm chứng được nêu rõ và process owner/release owner xác nhận. Nhờ vậy, thay đổi được chứng minh vừa sửa đúng lỗi vừa giữ ổn định các quy trình ERP đang vận hành.
