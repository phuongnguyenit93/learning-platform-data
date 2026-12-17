# Hotfix, kiểm thử nhanh và đánh giá ảnh hưởng

## 1. Mục tiêu xử lý thay đổi khẩn cấp trong Hypercare

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (fit–gap) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Sau go-live, hệ thống bước vào giai đoạn Hypercare: mức hỗ trợ được tăng cường để theo dõi giao dịch thực tế, xử lý sự cố, hướng dẫn người dùng và ổn định quy trình.

Trong giai đoạn này, có thể xuất hiện defect ảnh hưởng trực tiếp đến vận hành như không ghi nhận được hàng nhập, hóa đơn bị tính sai thuế, interface tạo giao dịch trùng, người dùng không có quyền thực hiện công việc hoặc batch cuối ngày không hoàn tất. Một số vấn đề cần workaround tạm thời; một số cần sửa cấu hình hoặc mã nguồn khẩn cấp bằng hotfix.

**Hotfix** là thay đổi sửa lỗi có phạm vi hẹp, cần được phát hành nhanh để xử lý rủi ro hoặc gián đoạn nghiêm trọng trong môi trường đang vận hành. Hotfix có thể là sửa code, cấu hình, rule, mapping hoặc integration component. Dù thời gian xử lý ngắn, hotfix vẫn phải có owner, đánh giá ảnh hưởng, phê duyệt phù hợp, kiểm thử, kế hoạch triển khai, rollback/contingency và giám sát sau phát hành.

**Kiểm thử nhanh (rapid/targeted testing)** là tập kiểm thử được lựa chọn theo rủi ro để xác nhận hotfix xử lý đúng lỗi và không gây hỏng các luồng liên quan. Kiểm thử nhanh không có nghĩa là bỏ kiểm thử; nó rút gọn phạm vi dựa trên bằng chứng impact analysis và tiêu chí chấp nhận đã xác định.

Mục tiêu của bài:

- Phân biệt incident, defect, workaround, hotfix và emergency change.
- Tổ chức triage trong Hypercare và quyết định mức khẩn cấp.
- Đánh giá ảnh hưởng trực tiếp, gián tiếp và xuyên hệ thống.
- Thiết kế kiểm thử nhanh có trọng tâm, bao gồm retest và regression theo rủi ro.
- Kiểm soát phê duyệt, build, transport, triển khai và phục hồi.
- Theo dõi kết quả sau hotfix và đóng sự cố có bằng chứng.

**Nguyên tắc:** Khẩn cấp làm thay đổi tốc độ và cách điều phối, không xóa trách nhiệm kiểm soát. Không triển khai hotfix chỉ dựa trên lời xác nhận “đã sửa”; phải có bằng chứng kiểm thử phù hợp, người phê duyệt và phương án xử lý nếu kết quả production không đạt.

## 2. Phân biệt Hypercare, incident, defect, workaround và hotfix

| Khái niệm | Ý nghĩa | Ví dụ ERP |
|---|---|---|
| Hypercare | Giai đoạn hỗ trợ tăng cường sau go-live, có điều phối và giám sát sát hơn. | War room theo dõi kho, AP, interface và đóng ngày trong các tuần đầu. |
| Incident | Sự cố đang làm gián đoạn hoặc suy giảm dịch vụ. | Người dùng không thể ghi nhận Goods Receipt. |
| Defect | Sai khác giữa hành vi thực tế và yêu cầu/thiết kế đã được duyệt. | Retry interface làm tăng tồn kho hai lần. |
| Workaround | Biện pháp tạm thời để duy trì hoạt động hoặc giảm tác động. | Tạm giữ message lỗi và xử lý theo danh sách được đối soát. |
| Hotfix | Bản sửa khẩn cấp cho lỗi cần xử lý nhanh trong hệ thống đang vận hành. | Sửa logic dedup để cùng event không tạo movement lần hai. |
| Emergency change | Quy trình quản trị thay đổi rút gọn có kiểm soát vì cần hành động khẩn cấp. | Phê duyệt và triển khai hotfix ngoài lịch release thông thường. |
| Permanent fix | Giải pháp triệt để xử lý nguyên nhân gốc và được kiểm chứng. | Sửa idempotency, bổ sung monitoring và kiểm thử replay. |

Một incident không nhất thiết do defect phần mềm. Có thể do mạng, thiết bị, dữ liệu đầu vào hoặc thao tác vận hành. Một defect có thể tồn tại nhưng chưa gây incident nếu chưa được kích hoạt. Workaround có thể khôi phục nghiệp vụ trước khi có permanent fix; nó không tự động chứng minh defect đã được giải quyết.

### 2.1. Khi nào cần hotfix?

Hotfix có thể được xem xét khi:

- Quy trình trọng yếu bị dừng hoặc suy giảm đáng kể.
- Có nguy cơ sai lệch tài chính, tồn kho, công nợ hoặc dữ liệu chủ.
- Có rủi ro bảo mật, quyền truy cập hoặc vi phạm SoD.
- Interface tạo giao dịch trùng, mất giao dịch hoặc chuyển sai dữ liệu.
- Batch hoặc tác vụ cuối ngày không thể hoàn tất trong cửa sổ.
- Workaround không đủ an toàn, không thể duy trì hoặc gây chi phí/rủi ro lớn.
- Một lỗi có thể lan rộng trước khi đến lịch release thông thường.

Không phải mọi yêu cầu cải tiến hoặc lỗi giao diện đều cần hotfix. Nếu tác động thấp, có workaround an toàn và không có hạn nghiệp vụ gần, có thể đưa vào backlog/release thường lệ. Quyết định phải dựa trên impact assessment, không chỉ dựa vào áp lực của người yêu cầu.

### 2.2. Hotfix và workaround

| Tiêu chí | Workaround | Hotfix |
|---|---|---|
| Mục tiêu | Giảm tác động tạm thời. | Sửa lỗi trong phần mềm/cấu hình đang chạy. |
| Thời hạn | Có thời hạn và điều kiện kết thúc. | Có phiên bản/build và lịch sử phát hành. |
| Kiểm thử | Xác nhận workaround an toàn và có thể đối soát. | Retest lỗi, regression và kiểm tra triển khai. |
| Rủi ro | Có thể tăng thao tác thủ công hoặc tồn đọng. | Có thể gây tác dụng phụ hoặc ảnh hưởng dữ liệu. |
| Kết thúc | Gỡ khi fix được áp dụng hoặc hết điều kiện. | Theo dõi ổn định và đóng defect khi đủ bằng chứng. |

Không biến workaround thành quy trình thường trực mà không đánh giá lại. Nếu phải duy trì lâu, cần SOP tạm thời, owner, kiểm soát bù, giới hạn và ngày hết hiệu lực.

## 3. Tổ chức Hypercare và tiếp nhận yêu cầu

### 3.1. Cơ cấu hỗ trợ

Một mô hình Hypercare thường có:

- **Service desk/first line:** tiếp nhận, xác minh thông tin, phân loại và hướng dẫn cơ bản.
- **Functional/module support:** phân tích quy trình, cấu hình và dữ liệu nghiệp vụ.
- **Technical/integration support:** phân tích code, API, message, batch, log và hiệu năng.
- **Data team:** xác định phạm vi dữ liệu, correction, mapping và reconciliation.
- **Security/IAM:** xử lý quyền, truy cập và SoD.
- **Business process owner/key user:** đánh giá tác động và xác nhận kết quả nghiệp vụ.
- **Release/change manager:** điều phối phê duyệt, triển khai, lịch và rollback.
- **Incident commander/Hypercare lead:** điều phối sự cố nghiêm trọng và quyết định escalation theo thẩm quyền.

Tên vai trò có thể khác giữa các doanh nghiệp. Điều quan trọng là mỗi sự cố có một owner điều phối, có người quyết định nghiệp vụ và có người chịu trách nhiệm kỹ thuật.

### 3.2. Kênh tiếp nhận và thông tin bắt buộc

Mọi yêu cầu cần được ghi nhận vào công cụ quản lý sự cố/defect hoặc kênh được chỉ định, không chỉ nằm trong chat cá nhân. Thông tin tối thiểu:

- Incident/defect ID và thời điểm phát hiện.
- Người báo, đơn vị, vai trò và thông tin liên hệ.
- Quy trình, module, pháp nhân, plant hoặc kho liên quan.
- Môi trường, build/config version và thiết bị nếu cần.
- Chứng từ, message ID, batch/run ID hoặc business key.
- Các bước tái hiện và kết quả mong đợi/thực tế.
- Số lượng giao dịch, giá trị và người dùng bị ảnh hưởng.
- Ảnh chụp/log đã che dữ liệu nhạy cảm.
- Workaround đang áp dụng và rủi ro của workaround.
- Thời hạn nghiệp vụ, kỳ kế toán hoặc mốc cutover liên quan.

Không đưa mật khẩu, token, số tài khoản đầy đủ hoặc dữ liệu cá nhân không cần thiết vào ticket. Log/payload phải được mask theo chính sách.

### 3.3. Triage nhanh

Triage ban đầu trả lời:

1. Dịch vụ hoặc quy trình nào đang bị ảnh hưởng?
2. Có giao dịch production bị sai, mất, trùng hoặc bị chặn không?
3. Có nguy cơ tài chính, bảo mật, tuân thủ hoặc dữ liệu không?
4. Có thể tái hiện và khoanh vùng theo điều kiện nào?
5. Có workaround an toàn không?
6. Cần dừng interface, batch, posting hoặc chức năng nào để containment?
7. Ai là incident owner, technical owner và business owner?
8. Khi nào phải cập nhật và escalation?

Triage có thể đặt severity/priority tạm thời nếu thiếu dữ liệu, nhưng phải ghi giả định, người xác minh và thời hạn cập nhật. Không hạ mức sự cố chỉ vì chưa đo được thiệt hại.

## 4. Đánh giá severity, priority và mức khẩn cấp

### 4.1. Severity – mức nghiêm trọng

Severity phản ánh hậu quả nếu lỗi tồn tại:

| Mức tham chiếu | Tác động |
|---|---|
| S1 – Critical | Quy trình trọng yếu dừng diện rộng; sai lệch tài chính/dữ liệu nghiêm trọng; rủi ro bảo mật/tuân thủ lớn; không có workaround an toàn. |
| S2 – High | Một quy trình quan trọng hoặc nhiều đơn vị bị ảnh hưởng; dữ liệu có thể lan sai; workaround hạn chế. |
| S3 – Medium | Phạm vi giới hạn, có workaround an toàn đã kiểm chứng; ảnh hưởng có thể kiểm soát. |
| S4 – Low | Ảnh hưởng nhỏ, không làm sai nghiệp vụ hoặc kiểm soát bắt buộc. |

Severity cần xem xét quy trình, phạm vi, giá trị giao dịch, dữ liệu, bảo mật, SoD, nghĩa vụ tuân thủ, khả năng phục hồi và workaround. Một lỗi chỉ ảnh hưởng một khách hàng hoặc một khoản thanh toán vẫn có thể nghiêm trọng nếu gây thanh toán sai hoặc lộ dữ liệu.

### 4.2. Priority – thứ tự xử lý

Priority phản ánh thời điểm cần xử lý:

- **P1 – Immediate:** containment và xử lý ngay; có thể chặn giao dịch/release.
- **P2 – High:** xử lý trong chu kỳ gần nhất theo SLA dự án/Hypercare.
- **P3 – Normal:** lên kế hoạch theo backlog và mốc nghiệp vụ.
- **P4 – Low:** xử lý khi có capacity hoặc trong release cải tiến.

Severity và priority phải là hai trường riêng. Một lỗi nghiêm trọng trong module chưa mở có thể được cô lập và xếp lịch trước ngày mở module, nhưng severity không được tự hạ. Một lỗi ít nghiêm trọng có thể được ưu tiên cao nếu chặn nghĩa vụ có hạn ngay.

### 4.3. Điều kiện đề xuất hotfix khẩn cấp

Hotfix thường được xem xét khi có một hoặc nhiều điều kiện:

- S1 hoặc S2 chưa có workaround đủ an toàn.
- Workaround có thể gây sai dữ liệu hoặc mất kiểm soát.
- Sự cố lặp lại và đang tích lũy giao dịch.
- Hạn thanh toán, trả lương, đóng kỳ hoặc giao hàng bị đe dọa.
- Rủi ro bảo mật cần đóng lỗ hổng ngay.
- Cần khôi phục một luồng nghiệp vụ đã go-live.

Đây là tiêu chí tham chiếu. Doanh nghiệp cần định nghĩa ngưỡng, SLA và thẩm quyền trong quy trình incident/emergency change.

## 5. Containment trước khi sửa

### 5.1. Mục tiêu containment

Containment là hành động khoanh vùng để ngăn lỗi tiếp tục gây hậu quả trong khi phân tích và sửa. Tùy tình huống, có thể:

- Tạm dừng interface hoặc consumer gây giao dịch trùng.
- Tạm giữ batch hoặc queue ở trạng thái an toàn.
- Chặn loại giao dịch hoặc phạm vi dữ liệu bị ảnh hưởng.
- Thu hồi quyền hoặc khóa tài khoản có rủi ro.
- Tạm dừng payment run hoặc posting.
- Giữ chứng từ ở trạng thái pending để chờ xác minh.
- Chuyển sang workaround được phê duyệt.

Containment phải có owner, phạm vi, thời điểm bắt đầu, điều kiện mở lại và bằng chứng. Không dừng toàn hệ thống nếu có thể cô lập an toàn một luồng nhỏ hơn; ngược lại, không cố duy trì dịch vụ bằng cách để dữ liệu sai tiếp tục lan rộng.

### 5.2. Bảo toàn bằng chứng và trạng thái

Trước khi sửa hoặc replay:

- Chụp trạng thái hệ thống, queue, job và giao dịch liên quan.
- Ghi run ID, message ID, business key và timestamp.
- Lưu log, payload đã mask và phiên bản cấu hình.
- Xác định record đã commit và record chưa commit.
- Đánh dấu giao dịch cần correction/reconciliation.
- Giữ bản trước thay đổi và lịch sử audit.

Không xóa queue, sửa trực tiếp bảng hoặc xóa log để làm sạch hiện tượng. Hành động có thể phá hủy bằng chứng hoặc làm không thể xác định giao dịch đã xử lý.

### 5.3. Workaround có kiểm soát

Workaround phải được đánh giá:

- Có giữ đúng số lượng, giá trị và trạng thái không?
- Có nguy cơ tạo giao dịch trùng khi chạy lại không?
- Có bypass phê duyệt, SoD hoặc phân quyền không?
- Có thể đối soát và hoàn nguyên không?
- Có giới hạn khối lượng/thời gian không?
- Ai thực hiện, ai kiểm tra và ai phê duyệt?

Nếu workaround cần thao tác thủ công, nên dùng danh sách giao dịch có ID duy nhất, người lập/người kiểm tra độc lập, tổng kiểm soát trước/sau và log thời điểm.

## 6. Đánh giá ảnh hưởng trước hotfix

### 6.1. Xác định thành phần thay đổi

Ghi rõ hotfix tác động đến:

- Module/chức năng và component.
- Code object, configuration object, workflow hoặc mapping.
- API, message schema, file layout hoặc batch job.
- Database schema, index, stored procedure hoặc data transformation.
- Role, permission, RLS/CLS hoặc security policy.
- Report, dashboard, extract hoặc downstream consumer.
- Customization/extension và các dependency.

Không chấp nhận mô tả chung như “sửa module kho”. Cần biết object, phiên bản và môi trường cụ thể.

### 6.2. Phân tích ảnh hưởng trực tiếp và gián tiếp

Impact analysis phải xem:

1. **Direct impact:** chức năng được sửa và test case tái hiện lỗi.
2. **Upstream:** dữ liệu/điều kiện nào tạo đầu vào cho chức năng.
3. **Downstream:** hệ thống, báo cáo, posting hoặc quy trình nhận đầu ra.
4. **Shared component:** rule, library, mapping hoặc service dùng chung.
5. **Data impact:** record đã phát sinh sai trước khi hotfix.
6. **Security/control impact:** quyền, SoD, approval và audit trail.
7. **Operational impact:** batch, scheduler, queue, performance và support.
8. **Compatibility:** tương thích dữ liệu, API, transport và phiên bản trước/sau.

Ví dụ, sửa quy đổi UOM ở bước nhận hàng có thể ảnh hưởng PO, Goods Receipt, tồn kho, valuation, MRP, hóa đơn, báo cáo và interface WMS. Chỉ kiểm tra màn hình nhận hàng là chưa đủ.

### 6.3. Ma trận ảnh hưởng

| Chiều | Câu hỏi | Bằng chứng cần có |
|---|---|---|
| Process | Quy trình nào thay đổi hoặc có thể bị ảnh hưởng? | Process map, scenario và owner. |
| Data | Record nào đã sai hoặc có thể bị sửa? | Source/target key, query/report, reconciliation. |
| Integration | Producer/consumer nào phụ thuộc? | Interface inventory, schema, message log. |
| Security | Quyền hoặc SoD có thay đổi? | Role matrix, negative test, approval. |
| Finance | Có tác động GL, AR/AP, inventory value, tax hoặc payment? | Posting sample, control totals, finance sign-off. |
| Reporting | KPI, dashboard, extract hoặc subscription có đổi? | Report lineage, sample output. |
| Performance | Tải, latency, batch window có thể thay đổi? | Baseline và performance metrics. |
| Operations | Runbook, monitoring, support hoặc lịch job có đổi? | Alert test, runbook, owner. |

Mỗi chiều cần đánh dấu affected/not affected/unknown. “Unknown” phải có người xác minh; không tự ghi “không ảnh hưởng” khi chưa kiểm tra dependency.

### 6.4. Xác định phạm vi regression

Phạm vi regression được chọn từ impact graph:

- Test case tái hiện lỗi.
- Các nhánh điều kiện và trường hợp biên của component.
- Quy trình upstream/downstream trực tiếp.
- Interface và batch liên quan.
- Dữ liệu và báo cáo chịu ảnh hưởng.
- Security/SoD nếu có thay đổi quyền.
- Workload/latency nếu logic có thể tăng chi phí xử lý.

Không chạy toàn bộ regression suite trong mọi hotfix nếu điều đó làm mất cửa sổ xử lý; nhưng cũng không cắt bỏ các test kiểm soát trọng yếu chỉ để nhanh hơn. Phần không chạy phải được ghi là residual risk với người phê duyệt.

## 7. Quy trình emergency change và phê duyệt hotfix

### 7.1. Hồ sơ emergency change

Hồ sơ tối thiểu:

- Incident ID/defect ID.
- Mô tả lỗi và tác động.
- Severity/priority và lý do.
- Containment/workaround đang áp dụng.
- Root cause hoặc giả thuyết đã có bằng chứng.
- Component/object và phạm vi thay đổi.
- Impact analysis và regression scope.
- Build/transport/version.
- Test plan, kết quả và defect còn mở.
- Deployment window và người triển khai.
- Rollback/contingency plan.
- Monitoring và success criteria.
- Approver và thời điểm quyết định.

### 7.2. Phê duyệt phù hợp

Emergency change có thể dùng luồng phê duyệt nhanh, nhưng phải xác định ai có thẩm quyền:

- Incident commander/Hypercare lead điều phối mức sự cố.
- Process owner xác nhận tác động và tiêu chí nghiệp vụ.
- Technical/application owner xác nhận giải pháp và phạm vi kỹ thuật.
- Security/Finance/Data owner tham gia nếu có tác động chuyên môn.
- Change authority hoặc emergency CAB phê duyệt triển khai.
- Release/deployment owner kiểm soát thực thi.

Người phát triển không nên tự phê duyệt và tự triển khai hotfix của mình nếu tổ chức yêu cầu phân tách. Trường hợp khẩn cấp ngoài giờ cần có quy tắc phê duyệt thay thế và rà soát hậu kiểm trong thời hạn quy định.

### 7.3. Quy tắc thay đổi tối thiểu

Hotfix nên giới hạn vào phần cần thiết để xử lý lỗi:

- Không gom refactor hoặc feature mới không liên quan.
- Tránh thay đổi schema không cần thiết.
- Không sửa nhiều module khi chưa có impact assessment.
- Giữ tương thích với dữ liệu và interface hiện hành.
- Ghi rõ object/transport và dependency.
- Tách data correction khỏi code fix khi có thể.

Thay đổi nhỏ không mặc nhiên có rủi ro thấp. Một rule thuế hoặc mapping tài khoản chỉ một dòng có thể ảnh hưởng lớn đến số liệu.

## 8. Thiết kế kiểm thử nhanh

### 8.1. Các lớp kiểm thử

| Lớp test | Mục tiêu | Câu hỏi |
|---|---|---|
| Build/package verification | Đúng artifact, version và dependency. | Có đúng hotfix đã phê duyệt không? |
| Smoke test | Dịch vụ và chức năng chính khởi động/hoạt động. | Có đăng nhập, truy cập và chạy luồng cơ bản không? |
| Targeted retest | Tái hiện lỗi trước và sau fix. | Lỗi ban đầu đã được xử lý chưa? |
| Boundary/negative test | Điều kiện biên và dữ liệu không hợp lệ. | Fix có tạo lỗ hổng hoặc sai nhánh không? |
| Integration test | Luồng liên hệ thống. | Dữ liệu và trạng thái đi xuyên suốt không? |
| Risk-based regression | Các chức năng bị ảnh hưởng trực tiếp/gián tiếp. | Có tác dụng phụ ở luồng liên quan không? |
| Security/control test | Quyền, SoD và audit. | Kiểm soát có còn hiệu lực không? |
| Data reconciliation | Dữ liệu trước/sau. | Không mất/trùng/sai số dư chứ? |
| Post-deploy verification | Xác nhận trên production. | Hotfix có hoạt động trong môi trường thật không? |

Không phải hotfix nào cũng cần mọi lớp với cùng độ sâu. Impact assessment xác định lớp bắt buộc và phần có thể lấy mẫu. Các kiểm soát tài chính, bảo mật và tính toàn vẹn dữ liệu không được bỏ qua khi có liên quan.

### 8.2. Smoke test

Smoke test sau deploy nên xác nhận:

- Ứng dụng và service khởi động bình thường.
- Người dùng/technical account cần thiết đăng nhập được.
- Kết nối database và middleware hoạt động.
- Chức năng bị sửa có thể mở/chạy.
- Queue, scheduler và job liên quan ở trạng thái mong đợi.
- Log không có lỗi nghiêm trọng mới.

Smoke test chỉ kiểm tra hệ thống có hoạt động cơ bản; không chứng minh lỗi đã được sửa hoặc dữ liệu đúng.

### 8.3. Targeted retest

Retest phải tái hiện đúng điều kiện lỗi:

1. Dùng dữ liệu, role, trạng thái và bước tái hiện ban đầu.
2. Xác nhận test environment có đúng build/config hotfix.
3. Chạy lại trường hợp lỗi và so sánh expected/actual.
4. Kiểm tra log, business key và output.
5. Chạy thêm trường hợp biên liên quan.
6. Lưu kết quả, người thực hiện và timestamp.

Nếu không tái hiện được vì dữ liệu hoặc môi trường khác, không tự kết luận PASS. Ghi rõ khác biệt và bổ sung test phù hợp.

### 8.4. Risk-based regression

Chọn regression theo:

- Mức nghiêm trọng của hậu quả nếu lỗi tái diễn.
- Khả năng component được dùng chung.
- Mức độ thay đổi code/config.
- Số lượng interface và module phụ thuộc.
- Dữ liệu đã phát sinh trong production.
- Độ phức tạp của rollback.
- Lịch sử lỗi/reopen của component.

Ưu tiên các luồng đầu-cuối có rủi ro cao và các kiểm soát không được phép suy giảm. Nếu không đủ thời gian test mọi nhánh, ghi rõ nhánh chưa test, rủi ro và điều kiện giám sát bổ sung.

### 8.5. Tiêu chí PASS/FAIL

Một test chỉ PASS khi:

- Đúng build/config được kiểm thử.
- Kết quả mong đợi đạt.
- Không có lỗi mới ảnh hưởng tiêu chí.
- Dữ liệu và trạng thái đúng.
- Bằng chứng được lưu.
- Người có trách nhiệm xác nhận.

Không dùng “không thấy lỗi” thay cho tiêu chí đo được. Với test interface, cần đối chiếu số message/record; với test tài chính, cần đối chiếu số tiền và tài khoản; với test quyền, cần kiểm tra cả truy cập được phép và truy cập bị từ chối.

## 9. Kiểm thử dữ liệu và correction sau hotfix

### 9.1. Code fix không tự sửa dữ liệu cũ

Hotfix có thể ngăn lỗi phát sinh mới nhưng không tự động sửa giao dịch đã bị ảnh hưởng. Cần phân biệt:

- **Preventive fix:** ngăn lỗi xảy ra tiếp.
- **Data correction:** sửa dữ liệu đã sai theo thủ tục hợp lệ.
- **Reconciliation:** xác định phạm vi, kiểm tra số lượng/giá trị/trạng thái sau correction.
- **Recovery/reversal:** đảo hoặc khôi phục giao dịch theo quy trình được phê duyệt.

Không chạy lại toàn bộ batch hoặc interface để “làm mới dữ liệu” nếu chưa xác định giao dịch đã commit. Việc replay có thể tạo duplicate.

### 9.2. Quy trình correction

1. Chụp snapshot và danh sách record bị ảnh hưởng.
2. Xác định source key, target key, document ID và thời điểm.
3. Phân loại record đúng, sai, thiếu, trùng và chưa xác định.
4. Đề xuất correction/reversal theo quy trình nghiệp vụ.
5. Phê duyệt bởi data/process/finance owner theo phạm vi.
6. Thực hiện trong môi trường/transaction được phép.
7. Đối chiếu trước/sau theo record và tổng.
8. Lưu người thực hiện, người kiểm tra, run ID và kết quả.

Không sửa trực tiếp database production trừ khi đó là phương pháp được vendor/kiến trúc hỗ trợ, có phê duyệt và kiểm soát đầy đủ. Ưu tiên chức năng nghiệp vụ, API hoặc công cụ migration/correction được hỗ trợ.

### 9.3. Kiểm soát giao dịch lặp

Với interface hoặc payment:

- Kiểm tra idempotency key/business key.
- Tra cứu trạng thái target trước retry.
- Phân biệt message đã nhận với giao dịch đã commit.
- Đối chiếu instruction/document ID.
- Không gửi lại khi chưa biết trạng thái.
- Theo dõi queue/dead-letter và replay có phê duyệt.

## 10. Build, transport và triển khai hotfix

### 10.1. Quản lý artifact

Mỗi hotfix cần có:

- Hotfix ID/change ID.
- Source branch/commit hoặc config object version.
- Build/package/transport ID.
- Dependency và release baseline.
- Người tạo, người review và người phê duyệt.
- Hash/checksum hoặc dấu nhận dạng artifact nếu nền tảng hỗ trợ.
- Môi trường đã triển khai và timestamp.

Không dùng file build không rõ nguồn hoặc sửa trực tiếp artifact sau khi đã kiểm thử. Artifact production phải khớp artifact đã được phê duyệt và test.

### 10.2. Thứ tự môi trường

Luồng thông thường:

1. DEV: sửa và review.
2. TEST/SIT: kiểm thử chức năng, tích hợp và regression liên quan.
3. PRE-PROD/staging: kiểm tra gói triển khai, dependency và smoke nếu kiến trúc có môi trường này.
4. PROD: triển khai theo emergency change approval.

Trong sự cố nghiêm trọng, một số bước có thể được rút gọn theo quy trình khẩn cấp đã duyệt, nhưng phải ghi rõ lý do, kiểm soát thay thế và hậu kiểm. Không thử code chưa kiểm soát trực tiếp trên production.

### 10.3. Kiểm tra trước triển khai

- Đúng incident/change và phạm vi.
- Artifact đúng version/checksum.
- Dependency và transport order đúng.
- Backup/snapshot phù hợp với loại thay đổi.
- Có cửa sổ và người trực.
- Có rollback/contingency.
- Interface/job liên quan đã được pause hoặc drain nếu cần.
- Người dùng và bên liên quan được thông báo.
- Smoke test và post-deploy test sẵn sàng.

### 10.4. Triển khai có kiểm soát

Thực hiện theo runbook:

1. Xác nhận phê duyệt và người tham gia.
2. Ghi trạng thái trước deploy.
3. Pause/drain component nếu cần.
4. Deploy artifact đã xác minh.
5. Kiểm tra service, dependency và log.
6. Chạy smoke và targeted verification.
7. Mở lại interface/job theo thứ tự.
8. Kiểm tra giao dịch đầu tiên và reconciliation.
9. Thông báo kết quả và chuyển sang monitoring.

Không mở lại luồng xử lý chỉ vì deploy command trả success. Cần xác nhận business path hoạt động và dữ liệu đúng.

## 11. Rollback và phương án phục hồi

### 11.1. Khi nào rollback?

Rollback hoặc disable hotfix khi:

- Smoke test thất bại.
- Lỗi ban đầu vẫn còn hoặc nghiêm trọng hơn.
- Phát sinh lỗi mới ảnh hưởng quy trình trọng yếu.
- Dữ liệu bị sai, mất hoặc trùng.
- Performance/latency vượt ngưỡng.
- Security/SoD bị suy giảm.
- Không thể xác nhận trạng thái giao dịch hoặc reconciliation.

### 11.2. Rollback plan

Kế hoạch phải xác định:

- Điều kiện kích hoạt và người có quyền quyết định.
- Artifact/config version trước hotfix.
- Các bước khôi phục và thứ tự.
- Thời gian restore/rollback và verify.
- Tác động đến database schema/data migration.
- Cách xử lý giao dịch đã phát sinh sau deploy.
- Interface/job cần pause/replay.
- Bằng chứng và người xác nhận sau rollback.

Rollback code không tự đảo dữ liệu đã được ghi bởi phiên bản mới. Nếu hotfix thay đổi schema hoặc dữ liệu, cần backward compatibility hoặc kế hoạch forward-fix/correction được thiết kế trước.

### 11.3. Feature toggle và disable path

Nếu có feature flag hoặc switch, có thể dùng để tắt chức năng mới nhanh. Cần kiểm thử:

- Toggle có tác dụng ngay hay cần restart?
- Có ảnh hưởng các luồng khác dùng chung component không?
- Trạng thái giao dịch đang xử lý dở ra sao?
- Dữ liệu đã ghi có đọc được bởi phiên bản cũ không?
- Ai được quyền thay đổi toggle và log ở đâu?

Không coi feature toggle là rollback hoàn chỉnh nếu dữ liệu hoặc schema đã thay đổi không tương thích.

## 12. Monitoring sau hotfix

### 12.1. Cửa sổ theo dõi

Thời gian monitoring phải dựa trên chu kỳ nghiệp vụ và mức rủi ro. Có thể cần theo dõi:

- Các giao dịch đầu tiên sau deploy.
- Một chu kỳ batch/interface.
- Một ca vận hành.
- Một lần đóng ngày hoặc một chu kỳ payment run.
- Đến khi backlog và exception trở về ngưỡng bình thường.

Không đóng incident ngay sau smoke test nếu lỗi chỉ xuất hiện ở batch cuối ngày hoặc khi có volume lớn.

### 12.2. Chỉ số cần theo dõi

| Nhóm | Chỉ số |
|---|---|
| Ứng dụng | Error rate, exception, response time, CPU/memory. |
| Interface | Message success/reject, retry, queue depth, oldest age, dead-letter. |
| Batch | Start/end, duration, throughput, restart và missed schedule. |
| Dữ liệu | Duplicate, missing, variance, record status và control totals. |
| Nghiệp vụ | Số giao dịch hoàn tất, bị block, pending và giá trị ảnh hưởng. |
| Bảo mật | Access denied bất thường, privileged activity và audit event. |
| Hỗ trợ | Ticket mới, ticket reopen, số lần workaround và escalation. |

Đặt baseline trước hotfix và ngưỡng cảnh báo sau hotfix. Một chỉ số cải thiện không đủ nếu chỉ số khác xấu đi hoặc có sai lệch dữ liệu.

### 12.3. Tiêu chí ổn định

Hotfix có thể được coi là ổn định khi:

- Lỗi ban đầu không tái diễn trong phạm vi/cửa sổ kiểm chứng.
- Không xuất hiện lỗi mới trọng yếu.
- Queue/backlog và batch trở lại trạng thái bình thường.
- Data reconciliation đạt.
- Người dùng hoàn thành giao dịch theo quy trình.
- Monitoring/alert và support owner sẵn sàng.
- Workaround cũ được gỡ hoặc có kế hoạch kết thúc.

## 13. Truyền thông và phối hợp liên phòng ban

### 13.1. Thông báo trước và trong triển khai

Thông báo cần nêu:

- Incident/change ID và quy trình bị ảnh hưởng.
- Phạm vi người dùng/đơn vị.
- Thời gian triển khai và downtime dự kiến nếu có.
- Giao dịch cần dừng, giữ hoặc hoàn tất trước.
- Workaround và giới hạn sử dụng.
- Người liên hệ và kênh escalation.
- Hành động người dùng cần thực hiện sau deploy.

Không công bố chi tiết kỹ thuật nhạy cảm hoặc dữ liệu khách hàng rộng hơn phạm vi cần biết.

### 13.2. Thông báo kết quả

Sau deploy/rollback, cập nhật:

- Trạng thái và phiên bản đã triển khai.
- Kết quả smoke/targeted test.
- Các luồng đã mở lại và luồng còn bị giữ.
- Dữ liệu cần đối soát/correction.
- Workaround còn hiệu lực và ngày hết hạn.
- Cửa sổ monitoring và người trực.
- Rủi ro còn lại và quyết định liên quan.

### 13.3. Bàn giao giữa các đội

Incident owner điều phối đến khi:

- Technical owner xác nhận fix/deploy.
- QA xác nhận test.
- Business owner xác nhận nghiệp vụ.
- Data/Finance owner xác nhận correction/reconciliation khi liên quan.
- Operations xác nhận monitoring/runbook.
- Support desk nhận hướng dẫn và known issue nếu còn.

Không chuyển ticket sang Closed chỉ vì đội phát triển đã hoàn tất phần code.

## 14. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Incident/Hypercare lead | Điều phối, ưu tiên, escalation và cập nhật tình trạng. |
| Service desk | Tiếp nhận, phân loại, thu thập dữ kiện và hướng dẫn. |
| Business/process owner | Xác nhận tác động, workaround, tiêu chí nghiệp vụ và chấp nhận kết quả. |
| Functional owner | Phân tích quy trình/cấu hình và kiểm tra chức năng. |
| Technical owner/developer | Phân tích root cause, tạo fix và bằng chứng kỹ thuật. |
| QA/test lead | Xác định test scope, thực hiện/điều phối test và ghi kết quả. |
| Data owner | Xác định record bị ảnh hưởng và phê duyệt correction. |
| Finance/Security/Compliance | Xác nhận chuyên môn khi liên quan. |
| Release/change manager | Kiểm soát artifact, approval, deployment và rollback. |
| Operations/SRE | Monitoring, backup, runbook, incident response và vận hành. |

Một hotfix cần một incident owner xuyên suốt. Người thực hiện sửa, người kiểm thử, người phê duyệt và người triển khai phải được ghi nhận riêng theo mức kiểm soát của tổ chức.

## 15. KPI Hypercare và hotfix

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| Mean time to acknowledge | Từ lúc ghi nhận đến khi có owner tiếp nhận. | Đo tốc độ phản hồi. |
| Mean time to contain | Từ lúc phát hiện đến khi ngăn tác động lan rộng. | Đo hiệu quả containment. |
| Mean time to restore | Đến khi quy trình/dịch vụ được khôi phục ở mức chấp nhận. | Đo phục hồi vận hành. |
| Mean time to resolve | Đến khi permanent fix được xác nhận. | Đo xử lý triệt để. |
| Hotfix success rate | Hotfix đạt tiêu chí sau deploy / tổng hotfix. | Đo chất lượng sửa khẩn cấp. |
| Change failure rate | Tỷ lệ hotfix gây rollback, incident mới hoặc cần sửa tiếp. | Đo rủi ro phát hành. |
| Reopen rate | Defect/incident đã đóng nhưng mở lại. | Đo chất lượng fix và xác nhận. |
| Regression escape rate | Lỗi tác dụng phụ phát hiện sau deploy. | Đo độ bao phủ regression. |
| Workaround aging | Thời gian workaround còn hiệu lực. | Ngăn workaround kéo dài không kiểm soát. |
| Data reconciliation variance | Chênh lệch record/amount sau fix. | Đo tính đúng dữ liệu. |
| Backlog by severity | Ticket còn mở theo S1–S4. | Đo rủi ro tồn đọng. |

Không dùng KPI để khuyến khích đóng ticket sớm, hạ severity hoặc bỏ regression. Báo cáo cần phân biệt thời gian containment, restore và permanent resolution.

## 16. Ví dụ thực hành: hotfix lỗi nhận hàng trùng từ WMS

### 16.1. Bối cảnh

Sau go-live, WMS gửi event Goods Receipt sang ERP. Khi ERP ghi material document thành công nhưng ACK bị mất trên đường trả về, WMS retry cùng event. ERP xử lý message lần hai và tạo thêm một material document, làm tăng tồn kho hai lần.

Tình huống này ảnh hưởng tính toàn vẹn tồn kho, valuation, MRP và báo cáo. Nếu hàng đã được dùng trong sản xuất hoặc giao cho khách, việc correction phức tạp hơn vì giao dịch downstream đã phát sinh.

### 16.2. Containment

1. Ghi incident ID, event ID, PO/line, material, plant và thời điểm.
2. Tạm giữ retry của event type bị ảnh hưởng hoặc pause consumer theo phạm vi được phê duyệt.
3. Lưu queue, ACK log, message ID và material document đã tạo.
4. Xác định các event đã commit nhưng ACK mất.
5. Không replay hoặc xóa queue trước khi đối chiếu.
6. Dùng workaround chỉ khi có danh sách event duy nhất, người kiểm tra độc lập và tổng kiểm soát.

### 16.3. Impact analysis

Kiểm tra:

- WMS producer, middleware/broker và ERP consumer.
- Logic idempotency/dedup và business key.
- PO, receipt, material document và stock balance.
- Batch valuation, MRP, production order và delivery.
- Inventory report, GL posting và reconciliation.
- Các plant/warehouse khác dùng chung service.
- Volume retry và backlog hiện tại.

Không chỉ kiểm tra một chứng từ lỗi. Cần xác định tất cả event có cùng điều kiện timeout/ACK trong khoảng thời gian ảnh hưởng.

### 16.4. Hotfix và kiểm thử nhanh

Hotfix bổ sung kiểm tra idempotency theo event ID/business key và trả trạng thái đã xử lý nếu event được gửi lại. Bộ test tối thiểu:

- Event mới hợp lệ tạo đúng một material document.
- Gửi lại cùng event sau ACK thành công không tạo document thứ hai.
- ERP commit nhưng ACK bị mất, retry vẫn không tạo duplicate.
- Hai consumer xử lý đồng thời cùng event không tạo hai posting.
- Event khác ID nhưng cùng business key được xử lý theo quy tắc duplicate đã duyệt.
- Event lỗi dữ liệu được reject/quarantine với reason code.
- Queue replay sau restart không làm tăng tồn kho lần nữa.
- Các luồng receipt bình thường, reversal và inventory report vẫn đúng.

### 16.5. Correction và xác nhận

Sau khi hotfix được test và phê duyệt:

1. Deploy theo emergency change.
2. Chạy smoke và targeted verification.
3. Đối chiếu event ID với material document.
4. Xác định các material document trùng đã tạo trước hotfix.
5. Đề xuất reversal/correction theo quy trình kho và kế toán.
6. Đối chiếu quantity/value theo PO, material, plant và storage location.
7. Chạy các downstream test cần thiết.
8. Mở lại consumer và replay phần hợp lệ có kiểm soát.
9. Theo dõi ít nhất một chu kỳ nhận hàng/batch phù hợp với rủi ro.

Không xóa document trùng trực tiếp khỏi database. Dùng thủ tục reversal/correction được hỗ trợ và lưu liên kết giữa chứng từ gốc, chứng từ đảo và kết quả đối soát.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Triển khai trực tiếp vì lỗi khẩn cấp. | Không có bằng chứng và không thể truy vết. | Emergency change có approval, artifact và log. |
| Chỉ test đúng trường hợp lỗi. | Tác dụng phụ ở luồng liên quan không được phát hiện. | Impact analysis và risk-based regression. |
| Coi workaround là fix. | Rủi ro tạm thời trở thành vận hành thường xuyên. | Owner, expiry, control bù và permanent fix. |
| Không giữ log trước khi replay. | Mất bằng chứng về giao dịch đã commit. | Snapshot queue, event ID, document ID và timestamp. |
| Retry không idempotent. | Giao dịch tồn kho/thanh toán bị nhân đôi. | Dedup theo business key và trạng thái target. |
| Chỉ kiểm tra smoke test. | Dịch vụ lên nhưng nghiệp vụ vẫn sai. | Retest, integration, data reconciliation và business sign-off. |
| Rollback code nhưng quên dữ liệu. | Số dư vẫn sai sau khi quay lại phiên bản cũ. | Kế hoạch correction/reversal riêng. |
| Người sửa tự phê duyệt và deploy. | Mất phân tách trách nhiệm. | Vai trò review/approval/deployment độc lập theo governance. |
| Đóng incident ngay sau deploy. | Lỗi tái diễn ở batch hoặc ca tiếp theo. | Monitoring theo chu kỳ nghiệp vụ và tiêu chí ổn định. |
| Không thông báo người dùng. | Người dùng tiếp tục workaround cũ hoặc thao tác sai. | Thông báo phạm vi, thời điểm và hướng dẫn mới. |

## 18. Checklist và bài tập áp dụng

### 18.1. Checklist tiếp nhận và containment

- [ ] Có incident/defect ID và owner.
- [ ] Xác định quy trình, module, pháp nhân và phạm vi.
- [ ] Ghi source/target key, message/run/document ID.
- [ ] Đánh giá severity, priority và deadline.
- [ ] Lưu log/evidence đã mask dữ liệu nhạy cảm.
- [ ] Xác định giao dịch đã commit/chưa commit.
- [ ] Containment có phạm vi, owner và điều kiện mở lại.
- [ ] Workaround có kiểm soát, hạn dùng và người phê duyệt.

### 18.2. Checklist trước hotfix

- [ ] Root cause hoặc giả thuyết có bằng chứng.
- [ ] Component/object và dependency được xác định.
- [ ] Impact analysis bao gồm process, data, integration, security, finance và operations.
- [ ] Regression scope và tiêu chí PASS/FAIL được xác định.
- [ ] Artifact/version/build/transport được quản lý.
- [ ] Emergency change được phê duyệt đúng thẩm quyền.
- [ ] Test evidence có retest và regression liên quan.
- [ ] Backup/rollback/contingency đã được đánh giá.
- [ ] Deployment window, owner và thông báo đã sẵn sàng.

### 18.3. Checklist sau hotfix

- [ ] Smoke test đạt.
- [ ] Lỗi ban đầu không tái diễn theo targeted retest.
- [ ] Regression theo impact analysis đạt.
- [ ] Dữ liệu cũ bị ảnh hưởng đã được correction/reconciliation.
- [ ] Interface/job được mở lại theo thứ tự.
- [ ] Monitoring và alert có owner.
- [ ] Người dùng nhận thông báo và hướng dẫn.
- [ ] Workaround được gỡ hoặc có hạn kết thúc.
- [ ] Business/technical/operations owner xác nhận.
- [ ] Incident/defect chỉ đóng khi đủ bằng chứng.

### 18.4. Bài tập

Trong tuần thứ hai sau go-live, doanh nghiệp ghi nhận ba vấn đề:

- **H-01:** Interface WMS gửi lại receipt event sau timeout; một số PO có nguy cơ tăng tồn kho trùng. Consumer có thể được pause theo event type.
- **H-02:** AP không thể mở màn hình invoice block vì role mới thiếu quyền xem một trường trạng thái; người dùng vẫn có thể xử lý các hóa đơn khác.
- **H-03:** Báo cáo quản trị hiển thị sai nhãn một chỉ tiêu nhưng số liệu chi tiết và GL đúng; có báo cáo thay thế đã xác nhận.

Một hotfix cho H-01 cần sửa dedup logic trong integration service. Service được dùng chung bởi hai plant. Một batch valuation chạy vào cuối ngày. Một số receipt trùng đã được ghi và có thể đã được dùng trong sản xuất.

Hãy trả lời:

1. Phân loại incident/defect/workaround/hotfix cho từng vấn đề.
2. Đề xuất severity và priority; vấn đề nào cần containment ngay?
3. Với H-01, xác định các chiều impact cần kiểm tra trước khi sửa.
4. Thiết kế bộ kiểm thử nhanh tối thiểu cho dedup logic, hai plant và batch valuation.
5. Xử lý các receipt trùng đã ghi trước hotfix như thế nào?
6. Nêu hồ sơ và người cần phê duyệt emergency change.
7. Xác định tiêu chí rollback và monitoring sau deploy.
8. Điều kiện nào để đóng H-01 và gỡ workaround?

## 19. Gợi ý tự đối chiếu

1. H-01 là incident nếu đang làm sai tồn kho, đồng thời có defect retry/dedup; pause consumer là containment/workaround; sửa dedup là hotfix. H-02 là incident/defect phân quyền có phạm vi hạn chế; có thể sửa role/config theo quy trình khẩn cấp nếu ảnh hưởng nghiệp vụ. H-03 là defect báo cáo mức thấp nếu số liệu không sai và có báo cáo thay thế; thường đưa backlog, không nhất thiết hotfix.
2. H-01 thường S1/S2 tùy phạm vi, số lượng, giá trị và downstream; cần containment ngay vì tồn kho sai có thể lan sang valuation/sản xuất. H-02 thường S2/S3 tùy mức độ chặn AP và thời hạn; H-03 thường S4/S3. Priority phụ thuộc cut-off, batch và workaround; không dùng priority để hạ severity.
3. Kiểm tra producer WMS, middleware, consumer ERP, event ID/business key, hai plant, PO/receipt/material document, tồn kho, production consumption, valuation, MRP, GL/reporting, queue backlog, retry window và các giao dịch đã commit.
4. Test event mới; duplicate sau ACK; commit nhưng mất ACK; concurrent duplicate; cùng event qua hai consumer; event lỗi; restart/replay; receipt bình thường/reversal; kiểm tra cả hai plant; chạy batch valuation với movement đã đối soát; xác nhận queue và control totals. Nếu shared service có consumer/schema khác, đưa dependency liên quan vào regression.
5. Lập danh sách source event và material document trùng, xác định đã tiêu thụ/chuyển kho/định giá chưa. Data/warehouse/finance owner phê duyệt reversal/correction; không xóa trực tiếp. Đối chiếu số lượng và giá trị trước/sau, giữ liên kết chứng từ.
6. Hồ sơ gồm incident/change ID, impact analysis, severity/priority, containment, root cause, component/version, test scope/result, deployment plan, rollback, monitoring và approver. Cần Hypercare lead, process/warehouse owner, integration owner, QA, data/finance nếu ảnh hưởng valuation/GL, change authority và release owner theo governance.
7. Rollback nếu smoke/retest fail, duplicate tiếp tục, queue/backlog tăng, valuation sai, dữ liệu không reconcile hoặc performance vượt ngưỡng. Theo dõi event success/duplicate, queue age, material document count, inventory variance, valuation, batch duration và ticket reopen.
8. H-01 chỉ đóng khi dedup đã retest/regression, hai plant hoạt động đúng, dữ liệu trùng đã correction và reconciliation đạt, batch valuation được xác nhận, consumer mở lại an toàn, monitoring ổn định qua chu kỳ nghiệp vụ phù hợp, người dùng được thông báo và workaround đã gỡ hoặc có quyết định kết thúc.

**Điểm cần ghi nhớ:** Hotfix trong Hypercare là thay đổi khẩn cấp có kiểm soát. Triage và containment ngăn tác động lan rộng; impact analysis xác định phạm vi test; targeted retest xác nhận lỗi đã được sửa; regression kiểm tra luồng liên quan; correction/reconciliation xử lý dữ liệu cũ; deployment, rollback và monitoring bảo vệ vận hành. Chỉ đóng sự cố khi kỹ thuật, nghiệp vụ, dữ liệu và vận hành cùng có bằng chứng xác nhận.
