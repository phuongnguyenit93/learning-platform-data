# Phân biệt lỗi thiết kế với thiếu kỹ năng hoặc quy trình chưa được tuân thủ

## 1. Vì sao cần phân biệt đúng nguyên nhân trong chu kỳ đầu vận hành?

Trong dự án **ERP_IMPLEMENTATION**, sau go-live, doanh nghiệp bước vào chu kỳ vận hành đầu tiên với dữ liệu thật, giao dịch thật, thời hạn thật và nhiều nhóm người dùng cùng phối hợp. Một giao dịch không hoàn thành, số liệu không như mong đợi hoặc người dùng phải làm ngoài hệ thống có thể xuất phát từ nhiều nguyên nhân khác nhau. Ví dụ: thiết kế quy trình hoặc cấu hình không đáp ứng nghiệp vụ; người dùng chưa hiểu hoặc chưa đủ kỹ năng; người dùng biết cách làm nhưng bỏ qua bước kiểm soát; dữ liệu nền sai; quyền không phù hợp; interface hoặc job bị lỗi.

Nếu mọi vấn đề đều được xem là lỗi thiết kế, nhóm dự án có thể sửa cấu hình không cần thiết, làm phát sinh rủi ro mới và kéo dài thời gian ổn định. Nếu mọi vấn đề đều bị quy thành thiếu kỹ năng, doanh nghiệp có thể tổ chức đào tạo lặp lại trong khi thiết kế vẫn không thể vận hành. Nếu kết luận là người dùng không tuân thủ mà không kiểm tra quy trình, áp lực công việc và tính khả thi, tổ chức có thể bỏ qua nguyên nhân hệ thống khiến hành vi sai tiếp tục xảy ra.

**Phân biệt lỗi thiết kế với thiếu kỹ năng hoặc quy trình chưa được tuân thủ** là quá trình kiểm tra có hệ thống để xác định điều kiện nào dẫn tới kết quả không mong đợi, đối chiếu với yêu cầu và quy trình đã phê duyệt, kiểm chứng khả năng thực hiện của người dùng, xem xét dấu vết giao dịch và xác định nguyên nhân gốc. Một vấn đề có thể có nhiều nguyên nhân đồng thời; kết luận cần ghi rõ bằng chứng, mức độ chắc chắn và hành động tương ứng.

Mục tiêu của bài học:

1. Phân biệt lỗi thiết kế, thiếu kỹ năng/kiến thức và không tuân thủ quy trình.
2. Nhận diện các nguyên nhân khác như master data, phân quyền, tích hợp, môi trường và vận hành.
3. Thu thập bằng chứng đủ để kiểm chứng thay vì suy đoán từ một ticket hoặc một lời kể.
4. Tái hiện vấn đề trong điều kiện có kiểm soát và so sánh với tiêu chí đã phê duyệt.
5. Chọn biện pháp khắc phục phù hợp: sửa thiết kế, sửa dữ liệu/quyền, đào tạo, làm rõ quy trình hoặc xử lý vi phạm.
6. Xác minh kết quả sau hành động và theo dõi để ngăn vấn đề tái diễn.

## 2. Các khái niệm cần phân biệt

### 2.1. Lỗi thiết kế (Design defect)

Lỗi thiết kế xảy ra khi quy trình mục tiêu, yêu cầu, cấu hình, workflow, phân quyền, dữ liệu tích hợp, báo cáo hoặc phần mở rộng không đáp ứng yêu cầu nghiệp vụ và kiểm soát đã được phê duyệt. Người dùng có thể thao tác đúng theo hướng dẫn nhưng hệ thống vẫn tạo kết quả sai hoặc không cho hoàn thành công việc hợp lệ.

Ví dụ:

- Workflow phê duyệt gửi yêu cầu mua hàng tới sai cấp quản lý dù cơ cấu tổ chức và role matrix đúng.
- Quy tắc tolerance khiến hóa đơn hợp lệ bị block hoặc hóa đơn vượt ngưỡng lại được thanh toán.
- Mapping tài khoản làm giao dịch ghi nhận sai tài khoản kế toán.
- ERP không cho nhập kho một lô đã có quyết định QM giải phóng vì trạng thái hoặc mapping chưa đúng.
- Báo cáo sử dụng sai date role hoặc grain nên tổng theo kỳ không khớp yêu cầu.

Lỗi thiết kế không chỉ là lỗi code. Một quy trình mục tiêu thiếu bước kiểm soát, một rule cấu hình sai hoặc một interface mapping không đáp ứng yêu cầu đều có thể là lỗi thiết kế giải pháp.

### 2.2. Thiếu kỹ năng hoặc kiến thức (Skill/knowledge gap)

Thiếu kỹ năng xảy ra khi quy trình và giải pháp đã được thiết kế đúng, chức năng và quyền cần thiết hoạt động, nhưng người dùng chưa biết hoặc chưa thực hiện thành thạo một nhiệm vụ. Nguyên nhân có thể là đào tạo chưa đủ, hướng dẫn khó hiểu, thực hành không sát công việc, thay đổi giao diện, thiếu kinh nghiệm hoặc người dùng chưa được đánh giá năng lực.

Ví dụ:

- Người dùng nhập ngày chứng từ vào trường ngày ghi sổ vì chưa hiểu hai trường có ý nghĩa khác nhau.
- Nhân viên kho chọn sai storage location do chưa được thực hành theo cấu trúc kho mới.
- Người dùng không biết tra cứu trạng thái workflow và tạo ticket trùng cho cùng một chứng từ.
- Kế toán chưa biết xử lý chênh lệch theo hướng dẫn đã phê duyệt và gửi yêu cầu hỗ trợ sai nhóm.

Một skill gap cần được chứng minh bằng việc quy trình đúng và có thể thực hiện, nhưng người dùng chưa biết cách hoàn thành hoặc chưa đạt năng lực cần thiết. Không kết luận skill gap chỉ vì người dùng mắc lỗi.

### 2.3. Không tuân thủ quy trình (Process non-compliance)

Không tuân thủ xảy ra khi quy trình, trách nhiệm và kiểm soát đã được xác định rõ, người dùng có đủ quyền và đã được hướng dẫn phù hợp, nhưng thực hiện khác với quy định mà không có phê duyệt hoặc lý do hợp lệ.

Ví dụ:

- Người dùng chia sẻ tài khoản để người khác phê duyệt thay.
- Nhân viên bỏ qua bước đính kèm bằng chứng hoặc phê duyệt bắt buộc dù hệ thống hỗ trợ đầy đủ.
- Người dùng tạo chứng từ ngoài hệ thống rồi nhập lại nhưng không ghi reference, dẫn đến nguy cơ trùng.
- Nhân viên kho xuất hàng khi chưa có trạng thái cho phép xuất dù đã được hướng dẫn và có thể kiểm tra trạng thái.

Trước khi kết luận không tuân thủ, phải kiểm tra quy trình có rõ, khả thi và phù hợp với điều kiện làm việc hay không. Nếu người dùng phải bỏ bước vì workflow không hoạt động, thiếu quyền hoặc quy trình không thể hoàn tất trong thời hạn, đó có thể là lỗi thiết kế hoặc vận hành.

### 2.4. Các nguyên nhân khác

| Nhóm nguyên nhân | Mô tả | Ví dụ |
|---|---|---|
| Master/reference data | Dữ liệu nền sai, thiếu hoặc không đồng bộ. | Nhà cung cấp thiếu payment term hoặc vật tư sai UOM. |
| Authorization/identity | Role, phạm vi tổ chức hoặc provisioning sai. | Người dùng AP không có company code phù hợp. |
| Integration/interface | Message, mapping, queue hoặc cơ chế retry lỗi. | MES gửi confirmation nhưng ERP chưa nhận. |
| Migration/opening data | Dữ liệu chuyển đổi thiếu, trùng hoặc sai số dư. | Khoản mở AR gắn nhầm đối tác. |
| Environment/operations | Job, network, thiết bị hoặc cấu hình môi trường không ổn định. | Printer kho mất kết nối hoặc job cập nhật trạng thái dừng. |
| Performance/capacity | Tốc độ hoặc năng lực xử lý không đáp ứng khối lượng. | Chạy MRP hoặc báo cáo cuối kỳ quá thời gian. |
| Policy/scope ambiguity | Quy tắc nghiệp vụ chưa được quyết định hoặc thay đổi ngoài baseline. | Không rõ ai được duyệt ngoại lệ hạn mức. |

Không ép một vấn đề vào ba nhóm design/skill/compliance nếu bằng chứng chỉ ra một nguyên nhân khác. Có thể ghi nguyên nhân ban đầu là “chưa xác định” và tiếp tục điều tra.

## 3. Triệu chứng không phải là nguyên nhân

Một triệu chứng có thể có nhiều nguyên nhân. Ví dụ, người dùng không thể ghi sổ hóa đơn có thể do kỳ đã đóng, thiếu quyền, thiếu dữ liệu thuế, cấu hình account determination, interface chưa hoàn tất hoặc thao tác sai trường. Chỉ dựa vào câu “không ghi sổ được” thì chưa đủ để xác định nhóm xử lý.

| Triệu chứng | Design defect có thể có | Skill gap có thể có | Non-compliance có thể có | Nguyên nhân khác cần kiểm tra |
|---|---|---|---|---|
| Không thể gửi phê duyệt | Workflow/rule sai hoặc thiếu nhánh hợp lệ. | Người dùng chưa hoàn tất trường bắt buộc. | Bỏ qua bước chuẩn bị hồ sơ. | Role, master data, service outage. |
| Giao dịch ghi sai tài khoản | Account determination hoặc mapping sai. | Người dùng chọn sai transaction type. | Chọn mã tùy tiện dù có hướng dẫn. | Master data hoặc thay đổi policy. |
| Tồn kho không khớp | Luồng movement hoặc tích hợp WMS/ERP sai. | Người dùng chưa hiểu stock type/batch. | Không ghi nhận di chuyển theo quy trình. | Migration, kiểm kê, interface, UOM. |
| Hóa đơn bị block | Tolerance hoặc matching rule sai. | AP chưa biết kiểm tra lý do block. | Tự ý gỡ block ngoài thẩm quyền. | PO/GR data, tax data, approval. |
| Báo cáo không khớp | Logic, filter, date role hoặc grain sai. | Người dùng chọn sai kỳ/filter. | Xuất dữ liệu rồi sửa thủ công không lưu vết. | Dữ liệu nguồn, thời điểm refresh, timezone. |
| Xác nhận MES bị trùng | Idempotency hoặc interface design sai. | Người vận hành bấm gửi lại do chưa hiểu trạng thái. | Bỏ qua quy tắc tra cứu trước retry. | Queue retry, source event ID, middleware. |

Khi tiếp nhận vấn đề, hãy ghi điều người dùng quan sát được và kết quả mong đợi. Không ghi nguyên nhân vào trường mô tả ban đầu như thể đã được xác minh.

## 4. Mô hình chẩn đoán theo bằng chứng

### 4.1. Chuỗi câu hỏi

Để xác định nguyên nhân, lần lượt trả lời:

1. Yêu cầu và kết quả mong đợi đã được phê duyệt rõ chưa?
2. Quy trình mục tiêu và hướng dẫn có nhất quán không?
3. Người dùng, role, pháp nhân và dữ liệu đầu vào có đúng không?
4. Hệ thống có hoạt động theo thiết kế trong cùng điều kiện không?
5. Người dùng đã được đào tạo và có thể thực hiện nhiệm vụ không?
6. Người dùng đã thực hiện đúng các bước và kiểm soát chưa?
7. Có bằng chứng nào cho thấy một nguyên nhân khác như interface, migration hoặc environment?
8. Nguyên nhân nào giải thích được toàn bộ kết quả, không chỉ một phần triệu chứng?

### 4.2. Sơ đồ chẩn đoán

~~~text
Ghi nhận triệu chứng và transaction reference
                  |
                  v
Yêu cầu/tiêu chí và quy trình đã được phê duyệt rõ?
             /             \
           Chưa              Rõ
            |                 |
            v                 v
      Làm rõ baseline    Kiểm tra dữ liệu, role,
      và decision log    environment, interface
                              |
                              v
                    Điều kiện đầu vào đúng?
                       /          \
                     Không         Có
                      |             |
                      v             v
               Sửa dữ liệu/     Tái hiện theo đúng
               quyền/hạ tầng    quy trình và role
                                    |
                                    v
                         Hệ thống cho kết quả đúng?
                              /           \
                            Không          Có
                             |              |
                             v              v
                       Điều tra design   Quan sát người dùng
                       / integration     và kiểm tra năng lực
                                             |
                                             v
                                  Có thực hiện đúng quy trình?
                                       /          \
                                     Không         Có
                                      |             |
                                      v             v
                                Skill/process   Xem xét workload,
                                compliance      policy và nguyên nhân
~~~

Sơ đồ là hướng dẫn điều tra, không phải quy tắc tự động kết luận. Một lỗi có thể xuất hiện ở nhiều điểm; cần lưu kết quả kiểm tra và xác định nguyên nhân gốc cùng yếu tố góp phần.

### 4.3. Bằng chứng cần thu thập

| Loại bằng chứng | Nội dung |
|---|---|
| Requirement/baseline | Requirement ID, acceptance criteria, fit-gap, design decision. |
| Process documentation | SOP, work instruction, RACI, policy, control description. |
| System transaction | Document ID, status, timestamp, user, company/site, values. |
| Audit trail | Ai tạo/sửa/phê duyệt, thời điểm, thay đổi nào. |
| Configuration | Rule, workflow, tolerance, mapping, version/release. |
| Master data | Partner, material, UOM, payment term, account, organization. |
| Authorization | Role matrix, user assignment, scope và access log. |
| Integration | Source ID, correlation ID, payload đã mask, queue/acknowledgment. |
| Training | Attendance, nội dung, phiên bản tài liệu, bài thực hành và kết quả. |
| Observation/interview | Các bước thực tế người dùng đã làm, câu hỏi và điều kiện làm việc. |
| Operational context | Workload, ca làm, thời hạn, thiết bị và workaround. |

Không thu thập mật khẩu, token hoặc dữ liệu nhạy cảm không cần thiết. Bằng chứng phải được lưu ở nơi có quyền truy cập phù hợp.

## 5. Quy trình điều tra từ ticket tới kết luận

### Bước 1 – Mô tả sự kiện trung lập

Ghi:

- Người dùng/role và đơn vị.
- Quy trình, module và môi trường.
- Thời điểm và timezone.
- Giao dịch/chứng từ liên quan.
- Kết quả mong đợi và kết quả thực tế.
- Tần suất, phạm vi và ảnh hưởng.
- Thao tác ngay trước khi lỗi xảy ra.

Tránh ghi “user làm sai” hoặc “ERP lỗi” nếu chưa có bằng chứng.

### Bước 2 – Bảo vệ giao dịch và dữ liệu

Trước khi tái hiện:

- Xác định giao dịch đã được lưu, ghi sổ hoặc gửi sang hệ thống khác chưa.
- Kiểm tra có thể phát sinh giao dịch trùng nếu thử lại không.
- Dừng thao tác có nguy cơ làm sai số dư, thanh toán, tồn kho hoặc kiểm soát.
- Dùng môi trường và dữ liệu thử phù hợp khi cần tái hiện.
- Giữ log và reference trước khi reset/đảo theo thủ tục.

### Bước 3 – Xác nhận chuẩn tham chiếu

Đối chiếu yêu cầu, quy trình, policy, cấu hình được duyệt và tài liệu hướng dẫn. Nếu các nguồn mâu thuẫn, ghi nhận đây là vấn đề baseline/governance; không chọn tài liệu thuận tiện nhất làm chuẩn.

### Bước 4 – Kiểm tra điều kiện hệ thống

Kiểm tra master data, role, organization assignment, period, interface, job, environment và release. Chỉ sau khi loại trừ các điều kiện nền sai mới có thể đánh giá thiết kế hoặc hành vi người dùng đáng tin cậy.

### Bước 5 – Tái hiện có kiểm soát

Thực hiện cùng điều kiện, cùng role và dữ liệu tương đương trong môi trường được phép. Ghi từng bước, trạng thái, thời gian và kết quả. Nếu có thể, so sánh:

- Người dùng gặp lỗi với người dùng có năng lực đã được xác nhận.
- Role bị ảnh hưởng với role tương đương được phê duyệt.
- Dữ liệu bị lỗi với dữ liệu hợp lệ.
- Luồng chuẩn với luồng ngoại lệ.
- Release hiện tại với bản cấu hình đã được xác nhận.

Không thay nhiều biến cùng lúc vì sẽ khó biết yếu tố nào làm kết quả thay đổi.

### Bước 6 – Kiểm tra năng lực và mức tuân thủ

Quan sát người dùng thực hiện nhiệm vụ theo hướng dẫn hiện hành. Hỏi họ hiểu mục đích, điều kiện và điểm kiểm soát ra sao. Xác định:

- Người dùng có được đào tạo đúng phiên bản không?
- Họ có thể hoàn thành nhiệm vụ khi được hướng dẫn không?
- Họ có bỏ bước hoặc chọn sai giá trị không?
- Hướng dẫn có rõ và khả thi trong điều kiện làm việc không?
- Có áp lực thời gian, thiếu thiết bị hoặc quyền khiến họ phải đi đường vòng không?

### Bước 7 – Kết luận và ghi mức độ chắc chắn

Ghi nguyên nhân chính, yếu tố góp phần, bằng chứng ủng hộ và bằng chứng chưa phù hợp. Nếu chưa đủ, để trạng thái “Under investigation” thay vì ép chọn một nhóm. Kết luận có thể là:

- Design defect confirmed.
- Skill/knowledge gap confirmed.
- Process non-compliance confirmed.
- Data/authorization/integration/environment issue.
- Multiple contributing causes.
- Inconclusive – evidence required.

### Bước 8 – Chọn hành động và xác minh

Giao corrective action, owner, due date, retest criteria và approver. Sau hành động, kiểm tra lại đúng tình huống và các luồng liên quan. Chỉ đóng khi có bằng chứng kết quả ổn định và người có trách nhiệm xác nhận.

## 6. Tiêu chí xác nhận lỗi thiết kế

### 6.1. Dấu hiệu

- Người dùng thực hiện đúng hướng dẫn đã phê duyệt nhưng hệ thống không đạt acceptance criteria.
- Cùng lỗi tái hiện với nhiều người dùng có role phù hợp.
- Quy trình mục tiêu thiếu bước hoặc không có đường xử lý ngoại lệ hợp lệ.
- Cấu hình khác với quyết định thiết kế đã phê duyệt.
- Kết quả sai xuất hiện nhất quán với cùng rule, mapping hoặc điều kiện dữ liệu.
- Có sai lệch giữa system behavior và business/control requirement.

### 6.2. Bằng chứng cần có

1. Requirement ID và acceptance criteria.
2. SOP/WI hoặc process map có hiệu lực.
3. Transaction ID và các bước tái hiện.
4. Role và dữ liệu đầu vào đã xác minh.
5. Kết quả thực tế so với expected result.
6. Configuration/version/log liên quan.
7. Kết quả tái hiện độc lập hoặc xác nhận của functional/system owner.

### 6.3. Hành động phù hợp

- Sửa requirement/design nếu baseline sai hoặc thiếu.
- Sửa cấu hình, workflow, mapping, report logic hoặc extension theo change control.
- Sửa master data hoặc interface khi đó là nguồn lỗi.
- Cập nhật test case và regression scope.
- Cập nhật SOP/WI và đào tạo lại nếu thay đổi ảnh hưởng người dùng.

Không sửa trực tiếp production để “thử nhanh”. Thay đổi phải có đánh giá impact, phê duyệt, kiểm thử và kế hoạch triển khai/rollback.

## 7. Tiêu chí xác nhận thiếu kỹ năng hoặc kiến thức

### 7.1. Dấu hiệu

- Quy trình, cấu hình và quyền đã được xác minh đúng.
- Người dùng không biết bước, trường, trạng thái hoặc điểm kiểm soát.
- Lỗi giảm rõ khi được hướng dẫn hoặc thực hành theo tài liệu hiện hành.
- Người dùng chưa hoàn thành đào tạo hoặc kết quả competency chưa đạt.
- Cùng giao dịch được xử lý đúng bởi người đã được xác nhận năng lực trong điều kiện tương đương.

### 7.2. Bằng chứng cần có

- Training plan và phiên bản nội dung.
- Attendance/learning record.
- Bài thực hành hoặc competency assessment.
- Quan sát thao tác thực tế.
- Các bước sai và bước đúng theo WI.
- Xác nhận quy trình và giao diện thực sự hoạt động.

### 7.3. Hành động phù hợp

- Hướng dẫn tại chỗ hoặc coaching theo nhiệm vụ.
- Đào tạo lại theo vai trò và trường hợp ngoại lệ.
- Bổ sung bài thực hành có dữ liệu tương tự công việc.
- Cập nhật quick reference hoặc FAQ nếu người dùng khó tra cứu.
- Đánh giá lại năng lực bằng thực hành, không chỉ điểm danh.
- Theo dõi lỗi lặp sau đào tạo.

Không đào tạo lại đại trà nếu chỉ một nhóm nhỏ thiếu kỹ năng. Phân nhóm theo vai trò, mức độ và nhiệm vụ thực tế để giảm thời gian gián đoạn.

## 8. Tiêu chí xác nhận không tuân thủ quy trình

### 8.1. Điều kiện cần xác minh

Trước khi kết luận, phải chứng minh:

- Quy trình/policy có hiệu lực và đã được phê duyệt.
- Trách nhiệm của người thực hiện rõ ràng.
- Hướng dẫn có thể truy cập và không mâu thuẫn.
- Người dùng đã được thông báo/đào tạo phù hợp.
- Hệ thống cho phép thực hiện đúng quy trình.
- Người dùng có role và điều kiện cần thiết.
- Không có ngoại lệ hoặc quyết định hợp lệ cho hành vi đó.

### 8.2. Dấu hiệu và bằng chứng

- Audit trail cho thấy người dùng bỏ qua hoặc thay đổi bước kiểm soát.
- Giao dịch được thực hiện bằng tài khoản không đúng người.
- Chứng từ được tạo ngoài hệ thống dù quy trình yêu cầu ghi nhận trên ERP và không có ngoại lệ.
- Người dùng biết quy tắc và có khả năng thực hiện nhưng vẫn chủ động bỏ qua.
- Có hành vi lặp lại sau khi đã được hướng dẫn và nhắc nhở, trong điều kiện hệ thống hoạt động bình thường.

Phải phân biệt lỗi vô ý, hiểu nhầm, áp lực vận hành, thiết kế gây khó và hành vi cố ý. Việc xử lý nhân sự hoặc kỷ luật thuộc quy trình quản trị của tổ chức, không phải quyết định của nhóm hỗ trợ ERP.

### 8.3. Hành động phù hợp

- Làm rõ trách nhiệm và nhắc lại quy trình.
- Bổ sung kiểm soát hệ thống nếu có thể giảm rủi ro bỏ bước.
- Cải thiện hướng dẫn và truyền thông.
- Điều chỉnh workload hoặc điểm bàn giao nếu quy trình không khả thi.
- Chuyển vấn đề tới quản lý/process owner/HR theo chính sách nếu có dấu hiệu vi phạm.

Không dùng kỷ luật để thay thế việc sửa thiết kế hoặc điều kiện vận hành gây ra hành vi sai.

## 9. Ma trận phân biệt và quyết định xử lý

| Tiêu chí | Design defect | Skill/knowledge gap | Process non-compliance |
|---|---|---|---|
| Quy trình/tiêu chí | Thiếu, sai hoặc không khả thi. | Rõ và khả thi. | Rõ và khả thi. |
| Hành vi người dùng | Có thể làm đúng nhưng kết quả vẫn sai. | Chưa biết hoặc chưa thực hiện thành thạo. | Biết cách làm nhưng bỏ qua quy định. |
| Tái hiện | Thường tái hiện theo rule/điều kiện hệ thống. | Kết quả khác nhau theo năng lực/thực hành. | Hệ thống hỗ trợ đúng nhưng hành vi thực tế đi lệch quy trình. |
| Bằng chứng trọng tâm | Requirement, design, config, log, test. | Training, observation, competency, WI. | Policy, audit trail, role, training và bối cảnh. |
| Hành động chính | Sửa thiết kế/cấu hình/quy trình. | Coaching/đào tạo/đánh giá năng lực. | Làm rõ trách nhiệm, củng cố kiểm soát và xử lý theo chính sách. |
| Xác minh | Retest đạt acceptance criteria. | Người dùng thực hiện độc lập đúng nhiệm vụ. | Giao dịch tuân thủ và audit trail đúng. |

Nếu có nhiều nguyên nhân, tạo các action riêng. Ví dụ, workflow khó hiểu là vấn đề thiết kế; người dùng chưa được đào tạo là skill gap; người dùng tự dùng tài khoản đồng nghiệp là vấn đề tuân thủ. Không gộp tất cả thành “user error”.

## 10. Ví dụ ERP: P2P – Hóa đơn bị block

### 10.1. Tình huống

Nhân viên AP báo không thể xử lý hóa đơn nhà cung cấp vì hóa đơn bị payment block. Người dùng cho rằng hệ thống mới “block sai”.

### 10.2. Trình tự điều tra

1. Thu thập invoice ID, supplier, company code, PO/GR reference, block reason và thời điểm.
2. Kiểm tra hóa đơn có sai lệch giá/số lượng vượt tolerance hoặc thiếu GR không.
3. Đối chiếu policy, tolerance configuration và acceptance criteria.
4. Xác minh role của AP và người có quyền gỡ block.
5. Quan sát người dùng kiểm tra lý do block và thực hiện bước xử lý theo WI.
6. Kiểm tra audit trail xem có ai đã tự gỡ block hoặc thay đổi chứng từ không.

### 10.3. Phân biệt nguyên nhân

- **Design defect:** hóa đơn khớp PO/GR trong ngưỡng đã phê duyệt nhưng rule vẫn block; tái hiện với nhiều hóa đơn tương đương. Cần điều tra tolerance/matching configuration.
- **Skill gap:** block có lý do hợp lệ; người dùng chưa biết tra cứu lý do hoặc chưa biết chuyển tới buyer/receiver. Hệ thống và hướng dẫn đã đúng nhưng người dùng chưa thực hiện được.
- **Non-compliance:** người dùng biết hóa đơn đang block và không có quyền gỡ nhưng vẫn tìm cách bỏ kiểm soát hoặc yêu cầu người khác dùng tài khoản thay.
- **Data issue:** PO/GR hoặc master data sai khiến hệ thống đánh giá sai. Cần sửa nguồn dữ liệu theo quy trình.

### 10.4. Xác minh sau xử lý

Sau khi sửa rule hoặc dữ liệu, retest hóa đơn trong ngưỡng, ngoài ngưỡng, thiếu GR và có block hợp lệ. Sau đào tạo, yêu cầu AP user tự tra cứu block reason và định tuyến đúng. Sau xử lý tuân thủ, kiểm tra audit trail và quyền gỡ block.

## 11. Ví dụ ERP: Inventory – Tồn kho và goods movement

### 11.1. Tình huống

Kho báo tồn ERP khác tồn vật lý và không thể ghi goods issue cho một lệnh sản xuất.

### 11.2. Kiểm tra

- Plant, storage location, material, batch/serial và UOM.
- Stock type: unrestricted, quality inspection, blocked hoặc reserved.
- Reservation, picking và các movement document đã tạo.
- Tồn vật lý, thời điểm kiểm kê và giao dịch chưa ghi nhận.
- Interface WMS/ERP và log đồng bộ.
- Hướng dẫn nhận, chuyển, xuất và hoàn trả vật tư.

### 11.3. Phân biệt nguyên nhân

- **Design defect:** mapping movement hoặc stock type sai; cùng giao dịch hợp lệ bị từ chối dù điều kiện đủ.
- **Skill gap:** nhân viên chọn sai storage location hoặc không hiểu hàng quality inspection chưa được phép cấp phát.
- **Non-compliance:** nhân viên xuất hàng trước khi có phê duyệt hoặc không ghi nhận di chuyển theo quy trình dù hệ thống và hướng dẫn sẵn sàng.
- **Data/integration:** GR, transfer hoặc inventory adjustment bị thiếu/trùng do migration hoặc interface.

Không điều chỉnh tồn trực tiếp để làm cho goods issue thành công. Trước khi retry, kiểm tra material document để tránh ghi nhận movement hai lần. Sau khắc phục, đối chiếu tồn theo material, batch, location và stock type.

## 12. Ví dụ ERP: Finance – Ngày ghi sổ và báo cáo kỳ

### 12.1. Tình huống

Kế toán thấy doanh thu hoặc chi phí xuất hiện ở kỳ khác với báo cáo cũ và cho rằng ERP ghi nhận sai.

### 12.2. Kiểm tra

- Xác định câu hỏi báo cáo: ngày hóa đơn, ngày giao hàng, ngày thuế hay ngày ghi sổ.
- Kiểm tra posting date, document date, invoice date và fiscal period.
- Đối chiếu kỳ mở/đóng, timezone và cutoff.
- Xác minh report filter, date role, currency và aggregation grain.
- Đối chiếu chứng từ nguồn với journal và báo cáo.
- Kiểm tra tài liệu hướng dẫn và nội dung đào tạo về các loại ngày.

### 12.3. Phân biệt nguyên nhân

- **Design defect:** báo cáo dùng sai date role so với requirement; cùng dữ liệu tạo kết quả sai nhất quán.
- **Skill gap:** người dùng chọn sai filter hoặc chưa hiểu khác biệt giữa invoice date và posting date.
- **Non-compliance:** người dùng cố ý đổi posting date để làm số liệu trông khớp báo cáo cũ dù quy tắc cutoff đã được phê duyệt.
- **Policy/data issue:** quy tắc cutoff chưa được thống nhất hoặc chứng từ nguồn có ngày sai.

Không sửa ngày ghi sổ để làm khớp báo cáo nếu chưa có quyết định của Finance. Sau khi xử lý, đối chiếu mẫu giao dịch theo từng date role và tổng theo kỳ.

## 13. Ví dụ ERP: Production – Xác nhận MES và sản lượng

### 13.1. Tình huống

MES gửi xác nhận sản lượng nhưng ERP không hiển thị hoặc có dấu hiệu ghi nhận trùng.

### 13.2. Kiểm tra

- Production order, operation, event ID và correlation ID.
- Timestamp tại MES, middleware và ERP.
- Message status, acknowledgment, queue và retry history.
- Good quantity, scrap, rework, component consumption.
- User/operator và quy trình xác nhận tại chuyền.
- Hướng dẫn khi timeout hoặc mất phản hồi.

### 13.3. Phân biệt nguyên nhân

- **Design defect:** interface không có cơ chế idempotency phù hợp hoặc mapping trạng thái sai; cùng event hợp lệ bị xử lý lặp.
- **Skill gap:** người vận hành chưa biết tra trạng thái message và gửi lại khi không cần.
- **Non-compliance:** người dùng biết phải tra cứu event ID nhưng cố tình tạo confirmation mới để bỏ qua hàng đợi lỗi.
- **Integration/operations:** queue dừng, credential hết hạn, network hoặc job không chạy.

Không retry mù. Tra cứu trạng thái nguồn và đích trước, sau đó dùng quy trình replay đã được phê duyệt. Xác minh sản lượng, phế phẩm, rework, tiêu hao và chi phí chỉ được ghi nhận đúng một lần.

## 14. Ví dụ ERP: Authorization – Người dùng không thực hiện được nhiệm vụ

### 14.1. Tình huống

Người dùng báo không thể tạo PO, xem báo cáo hoặc phê duyệt chứng từ.

### 14.2. Kiểm tra

- User ID, role baseline và ngày hiệu lực.
- Company code, plant, purchasing organization hoặc phạm vi tổ chức.
- Quyền theo chức năng và segregation of duties.
- User provisioning, role transport và access log.
- Hướng dẫn thao tác và điều kiện phê duyệt.

### 14.3. Phân biệt nguyên nhân

- **Design defect:** role matrix bỏ sót nhiệm vụ cần thiết hoặc approval routing sai so với quyết định.
- **Skill gap:** người dùng không biết chọn đúng chức năng hoặc tra cứu trạng thái.
- **Non-compliance:** người dùng chia sẻ tài khoản hoặc tìm cách dùng role của người khác.
- **Provisioning issue:** role đúng nhưng chưa được gán hoặc chưa đồng bộ lên môi trường.

Không cấp quyền rộng tạm thời để “thử”. Dùng quy trình IAM, phê duyệt của owner và kiểm tra SoD trước khi cấp.

## 15. Nguyên nhân hỗn hợp và điều kiện làm việc

### 15.1. Vì sao nguyên nhân thường chồng lấn?

Một quy trình có thể được thiết kế đúng trên giấy nhưng quá nhiều bước, thời gian xử lý không phù hợp hoặc giao diện khó hiểu. Người dùng có thể bỏ qua bước để kịp deadline. Khi đó, vừa có vấn đề thiết kế/usability hoặc năng lực, vừa có hành vi không tuân thủ.

Ví dụ, nhân viên kho thường xuyên ghi nhận hàng sau khi xe rời kho. Điều tra cho thấy:

- Hướng dẫn yêu cầu ghi nhận trước khi xe rời kho.
- Thiết bị quét tại khu vực xuất thường mất kết nối.
- Không có phương án offline đã phê duyệt.
- Nhân viên biết quy tắc nhưng không có cách thực hiện đúng trong thời gian chờ.

Không nên kết luận chỉ là vi phạm quy trình. Cần xử lý điều kiện thiết bị/kết nối và thiết kế continuity, đồng thời làm rõ yêu cầu ghi nhận và trách nhiệm.

### 15.2. Phân tích yếu tố góp phần

Ngoài nguyên nhân chính, xem xét:

- Workload và số giao dịch trong giờ cao điểm.
- Nhân sự thiếu hoặc lịch ca không đủ hỗ trợ.
- Hướng dẫn có phiên bản cũ.
- Giao diện/thuật ngữ không phù hợp người dùng.
- KPI khuyến khích tốc độ thay vì chất lượng.
- Thiếu quyền hoặc quyền bị chậm cấp.
- Workaround không chính thức đã trở thành thói quen.
- Quản lý trực tiếp không bố trí thời gian đào tạo.

### 15.3. Không quy kết cá nhân quá sớm

Mục tiêu điều tra vận hành là xác định nguyên nhân và ngăn tái diễn. Nếu có dấu hiệu cố ý vi phạm hoặc gian lận, bảo toàn bằng chứng và chuyển đúng quy trình quản trị, bảo mật hoặc kiểm toán. Không công khai cáo buộc trong nhóm hỗ trợ hoặc ghi suy đoán vào ticket.

## 16. Thiết kế hành động khắc phục theo nguyên nhân

| Kết luận | Hành động chính | Owner thường gặp | Bằng chứng hoàn tất |
|---|---|---|---|
| Design defect | Sửa yêu cầu/thiết kế/cấu hình/interface/report theo change control. | Functional lead, solution architect, process owner | Design approval, test result, transport/release log. |
| Skill gap | Coaching, đào tạo theo vai trò, thực hành và đánh giá lại. | Training lead, key user, line manager | Competency assessment và giao dịch thực hành đạt. |
| Process non-compliance | Làm rõ trách nhiệm, củng cố kiểm soát và xử lý theo chính sách. | Process owner, line manager, control owner | Audit trail, xác nhận quy trình, kiểm tra tuân thủ. |
| Master data | Sửa dữ liệu theo data governance và kiểm tra downstream. | Data owner/steward | Change log, data validation và reconciliation. |
| Authorization | Sửa role/provisioning theo IAM và SoD. | Security/IAM owner | Access test, approval và audit log. |
| Integration/operations | Sửa queue/job/mapping/retry và giám sát. | Integration/IT operations | End-to-end test, message log và duplicate check. |
| Policy ambiguity | Đưa ra quyết định chính thức, cập nhật SOP và thông báo. | Business/process owner | Decision record và tài liệu có hiệu lực. |
| Multiple causes | Tạo nhiều action có dependency và owner riêng. | Incident/problem manager | Từng action được xác minh và kết quả tổng hợp đạt. |

### 16.1. Nguyên tắc ưu tiên

- Ngăn tác động ngay trước khi tìm permanent fix.
- Ưu tiên rủi ro tài chính, an toàn, tuân thủ và toàn vẹn dữ liệu.
- Không dùng đào tạo để che lỗi thiết kế.
- Không dùng sửa cấu hình để thay cho trách nhiệm quy trình.
- Không xử lý hành vi cá nhân khi chưa kiểm tra điều kiện hệ thống.
- Mỗi action có owner, deadline, dependency và tiêu chí xác minh.

### 16.2. Quản lý thay đổi

Mọi thay đổi ảnh hưởng production cần:

1. Mô tả vấn đề và bằng chứng.
2. Đánh giá impact tới các quy trình liên quan.
3. Có design/configuration review và phê duyệt.
4. Kiểm thử trong môi trường phù hợp.
5. Có kế hoạch triển khai, rollback và truyền thông.
6. Cập nhật tài liệu, role hoặc training nếu cần.
7. Theo dõi sau triển khai và đóng change khi đạt tiêu chí.

## 17. Xác minh sau hành động và theo dõi tái diễn

### 17.1. Retest theo loại nguyên nhân

| Loại hành động | Cách xác minh |
|---|---|
| Sửa thiết kế/cấu hình | Chạy lại test case đã fail và regression test các luồng phụ thuộc. |
| Đào tạo | Người dùng thực hiện độc lập nhiệm vụ với dữ liệu tương đương và không cần nhắc từng bước. |
| Củng cố tuân thủ | Kiểm tra giao dịch thực tế, audit trail và tuân thủ kiểm soát trong khoảng thời gian đã định. |
| Sửa master data | Kiểm tra dữ liệu trước/sau và các giao dịch downstream. |
| Sửa quyền | Test quyền được cấp và quyền bị cấm, bao gồm SoD. |
| Sửa interface | Kiểm tra source/target, retry, duplicate, ordering và reconciliation. |

### 17.2. Tiêu chí đóng vấn đề

- Nguyên nhân chính và yếu tố góp phần được ghi rõ.
- Hành động đã hoàn thành và được người có trách nhiệm xác nhận.
- Retest/regression đạt.
- Dữ liệu và giao dịch liên quan được đối chiếu.
- Tài liệu/đào tạo/quyền được cập nhật khi cần.
- Workaround được loại bỏ hoặc có owner và hạn còn hiệu lực.
- Người dùng/process owner xác nhận công việc tiếp tục bình thường.
- Ticket/problem/change có liên kết và lịch sử đầy đủ.

### 17.3. Theo dõi sau đóng

Theo dõi trong một khoảng thời gian phù hợp với tần suất giao dịch:

- Tỷ lệ lỗi lặp trên tổng giao dịch.
- Số người dùng tiếp tục cần trợ giúp cho cùng nhiệm vụ.
- Số giao dịch bị đảo/sửa thủ công.
- Tỷ lệ interface retry hoặc duplicate.
- Tỷ lệ giao dịch đi đúng quy trình.
- Số workaround còn tồn.

Một vấn đề không nên được coi là đã giải quyết bền vững chỉ vì ticket được đóng ngay sau khi triển khai fix.

## 18. Vai trò và trách nhiệm trong điều tra

| Vai trò | Trách nhiệm |
|---|---|
| Người dùng báo sự cố | Mô tả sự kiện, cung cấp reference và phối hợp kiểm tra. |
| Service desk/Hypercare | Tiếp nhận, phân loại, ưu tiên, điều phối và cập nhật. |
| Key user | Xác minh thao tác nghiệp vụ, hướng dẫn và cung cấp ví dụ thực tế. |
| Process owner | Xác nhận quy trình, tiêu chí, ngoại lệ và trách nhiệm nghiệp vụ. |
| Functional/configuration owner | Kiểm tra thiết kế, cấu hình và tái hiện lỗi. |
| Data owner | Xác minh master data, mapping và chất lượng dữ liệu. |
| Security/IAM owner | Xác minh role, quyền và segregation of duties. |
| Integration/technical owner | Kiểm tra interface, job, log, queue và môi trường. |
| Training/OCM lead | Xác minh nội dung đào tạo, năng lực và phản hồi người dùng. |
| Line manager | Bố trí thời gian, làm rõ trách nhiệm và điều kiện làm việc. |
| Incident/problem manager | Điều phối điều tra, root cause, action và theo dõi tái diễn. |

Mỗi vấn đề cần một accountable owner điều phối. Các nhóm chuyên môn có thể cùng chịu trách nhiệm hành động nhưng không để ticket nằm giữa nhiều nhóm mà không ai theo dõi.

## 19. Mẫu biểu phân tích nguyên nhân

### 19.1. Issue fact sheet

| Trường | Nội dung |
|---|---|
| Issue ID | Mã ticket/incident |
| Process/module | Quy trình và phân hệ |
| Site/legal entity | Đơn vị/pháp nhân |
| User role | Vai trò, không ghi mật khẩu hoặc thông tin xác thực |
| Transaction reference | Document/order/event ID |
| Timestamp | Thời điểm và timezone |
| Expected result | Kết quả theo requirement/SOP |
| Actual result | Kết quả quan sát |
| Frequency/scope | Tần suất và phạm vi |
| Business impact | Tác động thực tế |
| Evidence links | Log, audit trail, screenshot đã mask |
| Safety action | Giao dịch đã dừng/đã bảo vệ ra sao |

### 19.2. Root cause assessment

| Câu hỏi | Kết quả/bằng chứng |
|---|---|
| Requirement và acceptance criteria có rõ không? | |
| SOP/WI có đúng phiên bản và nhất quán không? | |
| Data/master/reference có hợp lệ không? | |
| Role/organization assignment có đúng không? | |
| Interface/job/environment có hoạt động không? | |
| Tái hiện theo cùng điều kiện cho kết quả gì? | |
| Người dùng có thể thực hiện đúng sau hướng dẫn không? | |
| Có bước nào bị bỏ qua dù điều kiện đầy đủ không? | |
| Có workload/thiết bị/dependency ảnh hưởng không? | |
| Root cause chính và contributing factors là gì? | |
| Mức độ chắc chắn và bằng chứng còn thiếu? | |

### 19.3. Corrective action register

| Action ID | Root cause | Action | Owner | Due date | Retest/evidence | Status |
|---|---|---|---|---|---|---|
| ACT-001 | Design/configuration | Sửa rule theo decision đã duyệt | Functional owner | Theo kế hoạch | UAT regression | Planned |
| ACT-002 | Skill gap | Coaching và đánh giá thực hành | Training/key user | Theo kế hoạch | Competency check | Planned |
| ACT-003 | Non-compliance | Làm rõ trách nhiệm và kiểm tra audit trail | Process owner/manager | Theo kế hoạch | Compliance sample | Planned |

Các ID là ví dụ cấu trúc, không phải cam kết hoặc dữ liệu thực tế của dự án.

## 20. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Kết luận từ lời kể đầu tiên | Chọn sai nhóm xử lý. | Ghi triệu chứng trung lập và xác minh reference. |
| Mặc định mọi lỗi là lỗi thiết kế | Thay đổi hệ thống không cần thiết. | Tái hiện với role, dữ liệu và điều kiện đã xác minh. |
| Mặc định mọi lỗi là thiếu kỹ năng | Đào tạo lặp lại nhưng lỗi vẫn còn. | Đối chiếu requirement, configuration và system behavior. |
| Gọi mọi hành vi sai là không tuân thủ | Bỏ qua thiết kế khó dùng hoặc điều kiện vận hành. | Kiểm tra khả năng thực hiện và workload. |
| Chỉ kiểm tra một người dùng | Không biết lỗi phổ biến hay riêng lẻ. | So sánh nhiều role/đơn vị trong phạm vi phù hợp. |
| Thay nhiều yếu tố khi tái hiện | Không biết thay đổi nào tác động. | Kiểm tra từng biến có kiểm soát. |
| Retry giao dịch khi trạng thái chưa rõ | Giao dịch trùng hoặc sai số dư. | Tra cứu ID, status và log trước retry. |
| Sửa production không qua change control | Tạo lỗi mới và mất audit trail. | Phê duyệt, test, deploy và rollback có kiểm soát. |
| Đào tạo chỉ bằng điểm danh | Không biết người dùng có thực hiện được không. | Đánh giá competency bằng thao tác. |
| Đóng ticket ngay sau fix | Không chứng minh lỗi đã hết. | Retest, regression và theo dõi lỗi lặp. |

## 21. Bài tập thực hành

Trong chu kỳ vận hành đầu tiên của ERP, Hypercare nhận ba báo cáo:

1. **AP:** Người dùng làm đúng hướng dẫn đối chiếu PO/GR nhưng hóa đơn hợp lệ vẫn bị payment block.
2. **Kho:** Một nhân viên thường xuyên chọn sai storage location; khi key user hướng dẫn lại, giao dịch được ghi nhận đúng.
3. **Sản xuất:** Nhân viên vận hành biết confirmation phải được gửi một lần, nhưng khi MES timeout họ bấm gửi lại nhiều lần. ERP có lúc ghi nhận confirmation trùng.

**Yêu cầu:**

1. Nêu các giả thuyết nguyên nhân cho từng báo cáo.
2. Xác định bằng chứng cần thu thập trước khi kết luận.
3. Phân biệt lỗi thiết kế, skill gap, non-compliance và nguyên nhân kỹ thuật khác.
4. Đề xuất hành động khắc phục và owner.
5. Xác định cách retest và tiêu chí đóng từng vấn đề.
6. Nêu rủi ro nếu kết luận sai nguyên nhân.

### 21.1. Hướng tự đối chiếu

| Báo cáo | Giả thuyết cần kiểm chứng | Hành động phù hợp nếu được xác nhận |
|---|---|---|
| AP: hóa đơn hợp lệ bị block | Tolerance/matching rule hoặc dữ liệu PO/GR sai; cần kiểm tra requirement, invoice, config và source data. | Nếu rule sai: sửa qua change control và retest; nếu data sai: sửa theo data governance; không đào tạo người dùng để che lỗi rule. |
| Kho: chọn sai storage location | Có thể là skill gap, nhưng cần kiểm tra danh mục kho, giao diện, hướng dẫn và role. | Nếu quy trình/hệ thống rõ: coaching và competency check; nếu mã kho gây nhầm hoặc cấu hình mặc định sai: cải tiến thiết kế. |
| MES: gửi lại sau timeout, confirmation trùng | Có thể là interface thiếu idempotency, trạng thái phản hồi không rõ, hướng dẫn timeout chưa đủ hoặc người dùng bỏ qua quy tắc. | Kiểm tra event/correlation ID và log hai đầu; sửa cơ chế chống trùng/hướng dẫn nếu thiếu; đào tạo và kiểm tra tuân thủ sau khi hệ thống hỗ trợ đúng. |

Không kết luận non-compliance chỉ vì người dùng bấm gửi lại: trước tiên phải xác minh người dùng có nhận được hướng dẫn rõ và hệ thống có cung cấp trạng thái đủ để họ biết giao dịch đã được nhận hay chưa.

## 22. Checklist phân biệt nguyên nhân

### Bằng chứng và an toàn

- [ ] Triệu chứng được mô tả trung lập, có transaction reference và thời điểm.
- [ ] Đã xác minh giao dịch có được lưu/gửi/ghi sổ chưa.
- [ ] Đã bảo vệ dữ liệu và tránh retry/sửa trực tiếp không kiểm soát.
- [ ] Requirement, SOP/WI và decision baseline được xác định.

### Kiểm tra hệ thống

- [ ] Master data và reference mapping hợp lệ.
- [ ] Role, pháp nhân, tổ chức và SoD phù hợp.
- [ ] Interface, job, queue, environment và release được kiểm tra.
- [ ] Tái hiện có kiểm soát với dữ liệu và role tương đương.
- [ ] Kết quả thực tế được so với acceptance criteria.

### Kiểm tra người dùng và quy trình

- [ ] Đào tạo đúng phiên bản và phạm vi được xác minh.
- [ ] Năng lực được đánh giá bằng thực hành.
- [ ] Các bước thực tế được quan sát hoặc đối chiếu audit trail.
- [ ] Quy trình có rõ và khả thi trong điều kiện làm việc.
- [ ] Workload, ca làm, thiết bị và dependency được xem xét.
- [ ] Không kết luận vi phạm khi chưa loại trừ lỗi thiết kế hoặc điều kiện hệ thống.

### Hành động và đóng vấn đề

- [ ] Root cause và contributing factors được ghi cùng bằng chứng.
- [ ] Mỗi action có owner, deadline và tiêu chí retest.
- [ ] Thay đổi production đi qua change control.
- [ ] Đào tạo có competency assessment.
- [ ] Vấn đề tuân thủ được chuyển đúng process/HR/control owner.
- [ ] Retest/regression và reconciliation đạt.
- [ ] Tài liệu, quyền và workaround được cập nhật.
- [ ] Theo dõi lỗi lặp sau khi đóng.

**Đầu ra cần đạt:** hồ sơ điều tra phân biệt rõ lỗi thiết kế, thiếu kỹ năng, không tuân thủ và các nguyên nhân kỹ thuật/dữ liệu khác; có bằng chứng từ yêu cầu, quy trình, giao dịch, quyền, log và năng lực người dùng; action plan đúng loại với owner và tiêu chí retest; cùng kết luận được process owner xác nhận. Nhờ đó, doanh nghiệp khắc phục đúng nguyên nhân và ổn định chu kỳ vận hành đầu tiên mà không tạo thêm thay đổi hoặc đào tạo không cần thiết.
