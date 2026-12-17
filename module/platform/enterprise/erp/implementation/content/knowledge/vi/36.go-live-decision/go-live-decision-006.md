# Go hoặc no-go dựa trên bằng chứng và thẩm quyền đã thống nhất

## 1. Mục tiêu của quyết định Go/No-Go

Quyết định Go/No-Go là quyết định quản trị chính thức về việc có cho phép hệ thống ERP chuyển sang phục vụ hoạt động thật tại thời điểm và phạm vi đã xác định hay không. Quyết định này phải dựa trên bằng chứng có thể kiểm tra, các điều kiện sẵn sàng đã thống nhất và đúng người có thẩm quyền.

Go-live không đơn giản là thời điểm đội kỹ thuật bật hệ thống. Đó là thời điểm tổ chức chấp nhận xử lý giao dịch thật trên hệ thống mới, với dữ liệu, quyền, quy trình, tích hợp, nhân sự và phương án hỗ trợ đã được xác nhận. Nếu dữ liệu sai, quyền chưa đúng hoặc không thể phục hồi trong cửa sổ cho phép, việc mở hệ thống có thể gây hậu quả lớn hơn việc hoãn.

Quyết định Go/No-Go cần trả lời:

- Hệ thống và dữ liệu có đủ điều kiện vận hành trong phạm vi dự kiến không?
- Các quy trình và kiểm soát trọng yếu đã được xác nhận bởi đúng chủ sở hữu chưa?
- Những rủi ro còn lại là gì, ai sở hữu và ai có quyền chấp nhận?
- Có đủ thời gian để mở hệ thống và xử lý sự cố trong cửa sổ đã thống nhất không?
- Nếu không Go, phương án Hold, Rollback hoặc Postpone nào khả thi?
- Ai là người đưa ra quyết định cuối và quyết định đó có được ghi nhận đúng governance không?

Trong dịch vụ ERP_IMPLEMENTATION, quyết định Go/No-Go nối kết kế hoạch cutover, kiểm thử, migration, phân quyền, đối soát dữ liệu, vận hành và hỗ trợ sau go-live. Một quyết định tốt không chỉ bảo vệ lịch triển khai mà còn bảo vệ tính toàn vẹn dữ liệu và khả năng hoạt động của doanh nghiệp.

### Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt Go, Conditional Go, Hold, No-Go, Rollback và Postpone.
- Xác định quyền đề xuất, quyền xác nhận chuyên môn, quyền chấp nhận rủi ro và quyền quyết định cuối.
- Chuẩn bị decision pack với bằng chứng có thể truy nguyên.
- Áp dụng hard gate và đánh giá residual risk.
- Xử lý ý kiến bất đồng hoặc thiếu chữ ký.
- Xác định mốc quyết định cuối dựa trên thời gian mở hệ thống và thời gian quay lui.
- Ghi decision log và truyền thông quyết định tới các nhóm liên quan.
- Áp dụng nguyên tắc trên vào diễn tập CD-09.

## 2. Phân biệt các kết quả quyết định

| Kết quả | Ý nghĩa | Khi sử dụng |
|---|---|---|
| Go | Cho phép mở hệ thống theo phạm vi, thời điểm và điều kiện đã phê duyệt | Các gate bắt buộc đạt, bằng chứng đầy đủ, rủi ro còn lại trong ngưỡng được chấp nhận |
| Conditional Go | Cho phép mở có điều kiện và biện pháp kiểm soát cụ thể | Chỉ còn vấn đề có thể kiểm soát, có owner, hạn xử lý, workaround và người chấp nhận rủi ro đúng thẩm quyền |
| Hold | Tạm dừng quyết định để chờ bằng chứng hoặc xử lý điều kiện còn thiếu | Chưa đủ dữ kiện nhưng vẫn còn thời gian và khả năng tiếp tục đánh giá |
| No-Go | Không cho phép mở hệ thống theo kế hoạch hiện tại | Có điều kiện bắt buộc chưa đạt hoặc rủi ro không thể chấp nhận |
| Rollback | Khôi phục về trạng thái/hệ thống trước cutover theo phương án đã chuẩn bị | Chuyển đổi đã bắt đầu nhưng không thể tiếp tục an toàn hoặc tiêu chí rollback đã bị kích hoạt |
| Postpone | Hoãn thời điểm go-live và lập lịch/điều kiện mới | Cần thêm thời gian sửa, kiểm thử, đối soát hoặc chuẩn bị lại |

Hold là trạng thái chờ có thời hạn và điều kiện rõ. No-Go là quyết định không mở theo phương án hiện tại. Rollback là hành động kỹ thuật/vận hành để phục hồi; Postpone là quyết định thay đổi lịch. Một quyết định No-Go có thể dẫn tới Rollback và Postpone, nhưng các khái niệm không đồng nghĩa.

Conditional Go không được dùng để hợp thức hóa một lỗi Critical hoặc một số dư chưa được xác minh. Điều kiện phải đo được, có người chịu trách nhiệm và có cơ chế dừng/rollback nếu không hoàn thành.

## 3. Nguyên tắc ra quyết định

### 3.1. Bằng chứng trước ý kiến

Mọi kết luận phải dẫn tới bằng chứng cụ thể: báo cáo đối chiếu, test run, document ID, log, trạng thái interface, xác nhận quyền hoặc chữ ký nghiệp vụ. Cảm giác rằng hệ thống đã sẵn sàng, lịch go-live hoặc chi phí đã đầu tư không thay thế bằng chứng.

### 3.2. Đúng thẩm quyền

Người có chuyên môn xác nhận phần thuộc trách nhiệm của mình; người có quyền theo governance dự án mới được chấp nhận residual risk và ra quyết định cuối. Không suy ra quyền quyết định chỉ từ chức danh hoặc việc một người đang điều phối cutover.

### 3.3. Không bù trừ hard gate bằng điểm tổng

Một số điều kiện là bắt buộc. Sai mapping khoản phải thu, thiếu đối chiếu số dư trọng yếu, payment control bị bypass hoặc không có khả năng phục hồi không thể được bù bằng việc nhiều test giao diện khác đã Pass.

### 3.4. Phạm vi quyết định phải rõ

Go cần nêu rõ hệ thống, pháp nhân, site, module, quy trình, thời điểm và nhóm người dùng được mở. Nếu một pháp nhân chưa đạt, không được diễn giải chữ ký của pháp nhân khác thành phê duyệt cho toàn tập đoàn.

### 3.5. Bảo toàn khả năng quay lui

Trước khi vượt qua mốc quyết định cuối, phải còn đủ thời gian khôi phục, xác minh và dự phòng. Không tiếp tục một phương án chỉ vì đã bỏ nhiều công sức hoặc gần tới giờ mở.

### 3.6. Ghi nhận bất đồng

Nếu Finance, Operations, Business Owner hoặc Technical Owner không đồng ý, phải ghi rõ vấn đề, bằng chứng và tác động. Không chuyển bất đồng thành đồng thuận ngầm bằng cách im lặng hoặc thiếu phản hồi.

## 4. Cấu trúc quyền hạn trong quyết định Go/No-Go

Một mô hình governance thường có bốn lớp trách nhiệm:

1. **Đề xuất:** workstream/cutover lead tổng hợp kết quả và đề xuất Go, Hold, Rollback hoặc Postpone.
2. **Xác nhận chuyên môn:** các owner nghiệp vụ và kỹ thuật xác nhận bằng chứng thuộc lĩnh vực mình phụ trách.
3. **Chấp nhận rủi ro:** người được ủy quyền chấp nhận residual risk trong phạm vi quyền hạn.
4. **Quyết định cuối:** Steering Committee, sponsor hoặc cơ quan được project charter/delegation chỉ định ra quyết định chính thức.

Các lớp có thể được tổ chức trong cùng cuộc họp, nhưng trách nhiệm không được nhập nhằng. Người lập báo cáo không tự động có quyền chấp nhận rủi ro; người ký xác nhận dữ liệu không nhất thiết có quyền quyết định lịch go-live toàn dự án.

### 4.1. Vai trò và trách nhiệm tham khảo

| Vai trò | Bằng chứng/phần việc xác nhận | Trách nhiệm trong quyết định |
|---|---|---|
| Cutover manager | Runbook, mốc giờ, dependency, trạng thái task và decision log | Tổng hợp readiness, đề xuất phương án |
| Data migration lead | Batch, mapping, source-target reconciliation, rejected rows, rerun log | Xác nhận kỹ thuật chuyển đổi dữ liệu |
| Finance lead/controller | AR, AP, cash, asset, GL, trial balance và tài khoản đối chiếu | Ký số liệu tài chính thuộc phạm vi |
| Warehouse/inventory lead | Quantity, material, plant, location, stock type và valuation | Ký số lượng và giá trị tồn |
| Business/process owner | Quy trình, giao dịch, kiểm soát và khả năng tiếp tục công việc | Xác nhận chấp nhận nghiệp vụ |
| Security/IAM owner | User, role, scope, SoD, emergency access và audit | Xác nhận quyền và kiểm soát truy cập |
| IT/integration lead | Service, interface, queue, job, monitoring và kết nối | Xác nhận sẵn sàng kỹ thuật |
| Operations lead | Backup/restore, nhân sự trực, runbook, escalation và thời gian phục hồi | Xác nhận khả năng vận hành và phục hồi |
| Test/UAT lead | Kết quả test, defect, coverage, retest và evidence | Xác nhận tình trạng kiểm thử |
| Project manager | Tiến độ, nguồn lực, dependency và kế hoạch dự phòng | Điều phối, escalation và khuyến nghị |
| Steering Committee/sponsor | Decision pack và các xác nhận bắt buộc | Quyết định cuối theo thẩm quyền được giao |

### 4.2. Quyền quyết định phải được thống nhất trước

Project charter hoặc decision governance cần nêu:

- Cơ quan/người có quyền Go/No-Go cuối.
- Người thay thế khi người có thẩm quyền vắng mặt.
- Những chữ ký chuyên môn bắt buộc.
- Ai được chấp nhận rủi ro và giới hạn chấp nhận.
- Các điều kiện có quyền dừng bắt buộc.
- Cách xử lý khi thiếu quorum hoặc có ý kiến bất đồng.
- Cách ghi nhận quyết định ngoài cuộc họp hoặc trong tình huống khẩn cấp.

Không tự đặt quyền phủ quyết cho một vai trò nếu governance chưa quy định. Tuy nhiên, một owner chuyên môn không ký xác nhận thì phần rủi ro đó chưa được xác nhận; phải escalation tới người có thẩm quyền thay vì tự coi là Pass.

## 5. Phân biệt xác nhận chuyên môn và chấp nhận rủi ro

Xác nhận chuyên môn trả lời “bằng chứng và kết quả trong lĩnh vực này có đúng không?”. Chấp nhận rủi ro trả lời “tổ chức có chấp nhận hậu quả còn lại và điều kiện kiểm soát hay không?”.

Ví dụ:

- Finance xác nhận số dư AR/AP và GL khớp theo đối tượng, tài khoản và pháp nhân.
- Warehouse xác nhận số lượng và giá trị tồn đúng theo material, location và stock type.
- Operations xác nhận backup/restore và nhân sự trực đáp ứng cửa sổ.
- Business owner xác nhận người dùng có thể thực hiện quy trình.
- Steering Committee quyết định có mở hệ thống khi còn một số rủi ro đã được lượng hóa và chấp nhận hay không.

Người ký chuyên môn không nên bị yêu cầu ký một số liệu họ chưa kiểm chứng. Người có quyền quyết định cũng không nên thay thế xác nhận chuyên môn bằng đánh giá chung.

## 6. Decision pack: bộ bằng chứng trước cuộc họp

### 6.1. Nội dung tối thiểu

Decision pack nên được phát hành trước thời điểm họp đủ sớm để các owner xem xét. Bộ hồ sơ gồm:

- Phạm vi go-live: hệ thống, pháp nhân, site, module và thời điểm.
- Tóm tắt trạng thái từng gate: Pass, Fail, Blocked, Not Run.
- Báo cáo migration và reconciliation theo đối tượng.
- Kết quả smoke test, SIT/UAT và defect trọng yếu.
- Xác nhận role, quyền và kiểm soát SoD.
- Trạng thái interface, job, queue, monitoring và vận hành.
- Kế hoạch backup, restore, rollback và thời gian dự phòng.
- Danh sách residual risk, workaround, owner và hạn xử lý.
- Các chữ ký chuyên môn bắt buộc.
- Khuyến nghị của cutover/project manager.
- Các phương án quyết định và hậu quả tương ứng.

### 6.2. Chất lượng bằng chứng

Một bằng chứng đủ tin cậy cần:

- Có nguồn và người chịu trách nhiệm.
- Có thời điểm, môi trường, build/configuration và phạm vi.
- Có khóa đối tượng hoặc reference để truy nguyên.
- Có expected result và actual result khi là kết quả kiểm thử.
- Có trạng thái rõ ràng và không bị trộn với dữ liệu sau cut-off.
- Có người review độc lập khi mức rủi ro yêu cầu.

Ảnh chụp màn hình hoặc thông báo thành công riêng lẻ không đủ chứng minh dữ liệu đúng. Với open item phải kiểm tra partner, document, due date và amount; với tồn kho phải kiểm tra material, location, stock type và quantity; với quyền phải kiểm tra cả phạm vi backend.

### 6.3. Phân biệt ba loại hồ sơ

1. **Nhật ký kỹ thuật:** deployment, batch, job, interface, queue, log, backup và restore.
2. **Xác nhận nghiệp vụ:** số dư, số lượng, chứng từ, quy trình, kiểm soát và khả năng vận hành.
3. **Biên bản quyết định:** lựa chọn Go/No-Go, lý do, điều kiện, người có thẩm quyền và thời điểm.

Ba loại hồ sơ hỗ trợ nhau nhưng không thay thế nhau.

## 7. Các gate bắt buộc trước Go

### 7.1. Data integrity gate

- Dữ liệu nguồn và đích được đối chiếu theo khóa.
- Không có khoản mở trọng yếu gắn sai đối tác hoặc chứng từ.
- Không có bản ghi bị nạp trùng hoặc bỏ sót không giải thích được.
- Số dư subledger và GL được đối chiếu.
- Control totals, rejected rows và rerun được giải thích.
- Giao dịch thử được phân biệt với ảnh số dư cut-off.

### 7.2. Business process gate

- Quy trình trọng yếu có kết quả UAT được chấp nhận.
- Ngoại lệ có rủi ro cao được kiểm tra.
- Các owner xác nhận có thể tiếp tục công việc.
- Không có lỗi làm sai thanh toán, ghi sổ, giao hàng hoặc kiểm soát trọng yếu chưa xử lý.

### 7.3. Security and control gate

- User/role và scope đúng theo pháp nhân.
- Maker-checker và SoD hoạt động.
- Delegation/emergency access có kiểm soát.
- Người không có quyền bị từ chối ở backend/API, không chỉ ẩn menu.
- Audit trail đủ để truy nguyên.

### 7.4. Technical and integration gate

- Ứng dụng, database và dịch vụ thiết yếu ổn định.
- Interface, queue, batch và job trọng yếu hoạt động.
- Retry/replay không tạo giao dịch trùng.
- Kết nối hệ thống liên quan được xác nhận.
- Monitoring và cảnh báo có người nhận xử lý.

### 7.5. Operational readiness gate

- Runbook và support model sẵn sàng.
- Nhân sự trực đủ năng lực và có người thay thế.
- Backup/restore được xác nhận.
- Rollback/forward-fix có người thực hiện và thời gian thực tế.
- Kênh escalation và liên lạc đã được thử.

### 7.6. Governance gate

- Decision pack đầy đủ.
- Các chữ ký chuyên môn bắt buộc có mặt.
- Residual risk có owner và người chấp nhận đúng thẩm quyền.
- Decision authority/quorum đúng theo charter.
- Decision log và thông báo sau quyết định đã sẵn sàng.

Nếu một hard gate chưa đạt, kết quả không thể là Go vô điều kiện. Phải xử lý, Hold hoặc No-Go theo mức độ và thời gian còn lại.

## 8. Đánh giá mức độ nghiêm trọng của điều kiện chưa đạt

Không phải mọi vấn đề đều có cùng tác động. Có thể phân loại theo hậu quả và khả năng kiểm soát:

| Mức | Ví dụ | Hướng xử lý |
|---|---|---|
| Critical | Sai số dư trọng yếu, sai đối tượng công nợ, thanh toán trùng, bypass SoD, không có phương án phục hồi | No-Go/Rollback theo governance |
| High | Một quy trình chính không hoạt động, interface quan trọng mất giao dịch, quyền sai ở phạm vi đáng kể | Hold/No-Go; chỉ xem xét Conditional Go nếu có biện pháp bù được kiểm chứng và được chấp nhận đúng thẩm quyền |
| Medium | Một chức năng phụ có workaround, không làm sai dữ liệu trọng yếu | Có thể Conditional Go nếu owner, hạn và workaround rõ |
| Low | Lỗi hiển thị nhỏ, không ảnh hưởng giao dịch hoặc kiểm soát | Ghi nhận backlog và owner xử lý |

Severity không chỉ dựa trên số lượng lỗi. Một lỗi duy nhất làm sai khách hàng của khoản phải thu có thể trọng yếu hơn nhiều lỗi giao diện.

## 9. Phương pháp đánh giá rủi ro còn lại

### 9.1. Ghi rõ residual risk

Với mỗi rủi ro chưa đóng, ghi:

- Mô tả và nguyên nhân.
- Phạm vi pháp nhân/quy trình/dữ liệu bị ảnh hưởng.
- Hậu quả nếu xảy ra.
- Khả năng phát hiện trước khi hậu quả phát sinh.
- Workaround/compensating control.
- Owner, thời hạn và điều kiện đóng.
- Người có quyền chấp nhận rủi ro.
- Trigger làm mất hiệu lực của chấp nhận.

### 9.2. Không dùng điểm số để che hard gate

Điểm rủi ro có thể giúp xếp thứ tự, nhưng không được dùng tổng điểm thấp để bù một điều kiện bắt buộc chưa đạt. Ví dụ, trial balance cân không bù được việc khoản AR gắn nhầm khách hàng; smoke test đăng nhập thành công không bù được quyền company code sai.

### 9.3. Điều kiện Conditional Go

Một Conditional Go chỉ nên xem xét khi:

- Không còn lỗi Critical chưa xử lý.
- Rủi ro còn lại đã được mô tả và giới hạn phạm vi.
- Workaround đã được thực hành hoặc kiểm chứng.
- Có owner và thời hạn cụ thể.
- Có monitoring và trigger escalation.
- Người chấp nhận rủi ro có đúng thẩm quyền.
- Có kế hoạch dừng/rollback nếu điều kiện không được đáp ứng.

Không dùng Conditional Go để chấp nhận số dư chưa đối chiếu, dữ liệu sai đối tượng hoặc không xác định được trạng thái giao dịch tiền.

## 10. Quy trình tổ chức cuộc họp Go/No-Go

### Bước 1. Xác nhận phạm vi và quyền quyết định

Chủ tọa xác nhận hệ thống, pháp nhân, site, module, thời điểm mở, người tham dự, quorum và thẩm quyền ra quyết định.

### Bước 2. Trình bày trạng thái gate

Cutover manager trình bày bảng tổng hợp Pass/Fail/Blocked/Not Run và nêu rõ các hard gate chưa đạt. Không chỉ trình bày phần trăm hoàn thành.

### Bước 3. Owner xác nhận chuyên môn

Finance, Warehouse, Business, Security, IT/Integration, Data và Operations trình bày bằng chứng thuộc phạm vi. Mỗi xác nhận phải có nguồn và thời điểm.

### Bước 4. Rà soát defect và residual risk

Xem từng vấn đề còn mở, severity, workaround, owner, thời hạn và người có quyền chấp nhận. Các vấn đề chưa có bằng chứng không được coi là Pass.

### Bước 5. Xác nhận thời gian và phương án quay lui

Đối chiếu thời gian còn lại với thời gian sửa, rerun, verification, restore, restore verification và reserve. Xác định mốc quyết định cuối.

### Bước 6. Đưa ra khuyến nghị

Cutover/project manager nêu phương án đề xuất và lý do. Các owner có thể đồng ý hoặc ghi ý kiến bảo lưu.

### Bước 7. Ra quyết định

Người/cơ quan có thẩm quyền quyết định Go, Conditional Go, Hold, No-Go, Rollback hoặc Postpone theo charter.

### Bước 8. Ghi nhận và truyền thông

Thư ký/decision owner ghi decision log, điều kiện, người chịu trách nhiệm, mốc tiếp theo và phát thông báo tới các nhóm liên quan.

## 11. Mốc quyết định cuối và thời gian quay lui

### 11.1. Tính ngược từ hạn phục vụ

Mốc quyết định cuối phải được tính ngược từ thời hạn hệ thống cần sẵn sàng:

~~~text
Rollback duration =
  Restore time
  + Restore verification
  + Reserve

Latest rollback start =
  Service deadline - Rollback duration
~~~

Thời gian tiếp tục sửa cũng phải tính đủ:

~~~text
Fix time
+ Rerun time
+ Verification time
+ Contingency
~~~

Nếu thời gian dự kiến hoàn tất và xác minh vượt qua mốc bắt đầu quay lui an toàn, không thể tiếp tục dựa trên hy vọng rằng công việc sẽ nhanh hơn. Phải quyết định Hold/No-Go/Postpone và bắt đầu phương án phục hồi theo kế hoạch.

### 11.2. Không chờ đến hạn go-live

Mốc quyết định cuối thường sớm hơn thời điểm hệ thống phải phục vụ. Nếu chờ tới 00:00 mới quyết định quay lui, tổ chức có thể không còn đủ thời gian phục hồi và xác minh.

### 11.3. Dự phòng là thời gian có mục đích

Reserve dùng cho sai lệch trong restore, xác minh hoặc phối hợp. Không dùng phần dự phòng như thời gian mặc định để kéo dài sửa lỗi. Nếu đã tiêu thụ reserve, cần đánh giá lại tính khả thi và báo người có thẩm quyền.

## 12. Xử lý thiếu chữ ký hoặc bất đồng

### 12.1. Thiếu chữ ký chuyên môn

Nếu Finance chưa ký số dư, Warehouse chưa ký tồn hoặc Operations chưa xác nhận phục hồi:

- Ghi rõ phần chưa được xác nhận.
- Xác định lý do và bằng chứng còn thiếu.
- Giao owner và thời hạn bổ sung.
- Đánh giá đó có phải hard gate hay không.
- Escalate tới người có thẩm quyền.

Không tự thay chữ ký bằng trạng thái im lặng hoặc xác nhận miệng không có ghi nhận.

### 12.2. Ý kiến bất đồng

Khi các owner có kết luận khác nhau:

1. Đưa dữ kiện và giả định về cùng một mốc thời gian.
2. Kiểm tra nguồn bằng chứng và phạm vi.
3. Xác định khác biệt là kỹ thuật, dữ liệu, chính sách hay mức chấp nhận rủi ro.
4. Ghi ý kiến của từng bên và hậu quả.
5. Escalate theo decision governance.

### 12.3. Người có thẩm quyền không sẵn sàng

Chỉ người thay thế đã được ủy quyền trước mới có thể quyết định thay. Nếu không có người thay thế hợp lệ hoặc không đủ quorum, giữ trạng thái Hold và thực hiện phương án an toàn theo runbook.

## 13. Ghi decision log

Mỗi quyết định cần có:

- Decision ID.
- Ngày, giờ và timezone.
- Phạm vi hệ thống/pháp nhân/site.
- Build, migration run và trạng thái cutover.
- Gate status và bằng chứng tham chiếu.
- Defect/risk còn mở.
- Ý kiến xác nhận hoặc bảo lưu của owner.
- Quyết định và lý do.
- Điều kiện đi kèm nếu Conditional Go.
- Người/cơ quan quyết định và căn cứ thẩm quyền.
- Người thực hiện, người review và thời điểm.
- Hành động tiếp theo, owner và due time.
- Trigger để dừng hoặc quay lui.

Decision log phải bất biến theo quy trình lưu trữ của dự án. Nếu quyết định thay đổi, tạo bản ghi mới liên kết với quyết định trước; không sửa lịch sử để làm như chưa từng có quyết định cũ.

## 14. Truyền thông quyết định

Thông báo Go/No-Go cần ngắn gọn nhưng đủ phạm vi:

- Quyết định nào được đưa ra.
- Hệ thống, pháp nhân, site và thời điểm áp dụng.
- Người dùng nào được phép bắt đầu giao dịch.
- Những quy trình nào chưa được mở hoặc còn giới hạn.
- Các điều kiện và workaround bắt buộc.
- Kênh hỗ trợ, người trực và escalation.
- Hướng dẫn giao dịch offline và xử lý giao dịch tồn.
- Mốc cập nhật tiếp theo.

Khi Postpone hoặc Rollback, phải nói rõ hệ thống nào được dùng, dữ liệu nào là nguồn có thẩm quyền, cách nhập giao dịch offline và ai phê duyệt trước khi mở lại.

Không gửi một thông báo “Go-live thành công” chung chung khi một pháp nhân hoặc module vẫn đang Hold.

## 15. Sau quyết định Go: theo dõi và điều kiện dừng

Go không kết thúc trách nhiệm kiểm soát. Sau mở hệ thống cần:

- Theo dõi đăng nhập, role, queue, job và interface.
- Đối chiếu giao dịch đầu tiên ở các quy trình trọng yếu.
- Theo dõi payment, posting, inventory movement và lỗi duplicate.
- Kiểm tra giao dịch offline được nhập đúng một lần.
- Theo dõi số dư, báo cáo và reconciliation sau khi mở.
- Duy trì war room, support roster và escalation.
- Ghi nhận defect, workaround và quyết định xử lý.

### 15.1. Trigger dừng hoặc rollback

Các trigger cần định nghĩa trước có thể gồm:

- Phát hiện sai số dư hoặc sai đối tượng trọng yếu.
- Giao dịch tiền bị gửi trùng hoặc không xác định trạng thái.
- Quyền cho phép truy cập vượt pháp nhân hoặc self-approval.
- Interface làm mất hoặc nhân đôi giao dịch.
- Không thể post/reconcile giao dịch thiết yếu.
- Monitoring hoặc backup/restore không hoạt động như đã xác nhận.

Trigger phải có ngưỡng, owner, cách phát hiện và hành động. Không chờ tới khi hậu quả xảy ra mới xác định ai được quyền dừng.

## 16. Quản lý giao dịch offline và tồn đọng

Trong thời gian hệ thống khóa hoặc bị hoãn, giao dịch cần được ghi trong sổ offline có kiểm soát:

- Mã giao dịch duy nhất.
- Thời điểm phát sinh và người yêu cầu.
- Pháp nhân, đối tượng và giá trị.
- Người phê duyệt theo chính sách.
- Bằng chứng nguồn.
- Hệ thống được chọn để nhập sau khi mở.
- Người nhập và người kiểm tra.
- Trạng thái đã nhập, từ chối hoặc còn tồn.

Sau khi mở, giao dịch phải được nhập đúng một lần và đối chiếu bằng mã tham chiếu. Giao dịch phát sinh sau cut-off không được cộng ngược vào ảnh số dư tại thời điểm chốt. Phải phân biệt số dư migration, giao dịch offline và giao dịch phát sinh sau khi mở.

## 17. Ví dụ quyết định: tổng số dư cân nhưng dữ liệu đối tượng sai

Một dự án có thể có trial balance cân nhưng vẫn chưa đủ điều kiện Go. Ví dụ hai khoản phải thu bị hoán đổi khách hàng:

- AR-01 phải thuộc khách A.
- AR-02 phải thuộc khách B.
- Tổng số dư AR không đổi sau khi hoán đổi.
- Trial balance vẫn cân.
- Aging, due date, collection và lịch sử khách hàng lại sai.

Đây là lỗi data integrity, không phải sai lệch trình bày. Finance không thể ký xác nhận công nợ theo đối tượng. Nếu khoản mở trọng yếu bị gán nhầm, Go không được phê duyệt chỉ dựa trên tổng số dư. Phải sửa mapping, reset/reversal đúng cách, rerun, đối chiếu từng khóa và kiểm tra không có bản ghi trùng.

## 18. Ví dụ quyết định khi thời gian sửa vượt mốc rollback

Giả sử lỗi được phát hiện lúc 22:10. Nhóm ước lượng sửa và chạy lại mất 40 phút, xác minh mất 20 phút, nên kết quả chỉ sẵn sàng lúc 23:10. Hệ thống phải sẵn sàng trước 00:00. Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng, tổng 75 phút.

Mốc bắt đầu quay lui muộn nhất là 22:45. Nếu tiếp tục chờ đến 23:10 mới quyết định, không còn cửa sổ để khôi phục đúng hạn. Quyết định phải dựa trên thời gian và bằng chứng, không dựa trên kỳ vọng rằng sửa lỗi có thể nhanh hơn.

## 19. Bài thực hành CD-09: Go/No-Go theo bằng chứng và thẩm quyền

### 19.1. Phạm vi và dữ liệu

Công ty CT09 dùng VND, giờ Việt Nam. Chốt nguồn lúc 20:00 ngày 30/09/2026. Đích là môi trường thử có thể đặt lại. Các giá trị dưới đây tính bằng triệu đồng.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Hai phương án có công cụ và nhật ký riêng; không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi.

### 19.2. Xác nhận số dư ban đầu

Bên Nợ:

- Phải thu 130.
- Tồn kho 60.
- Nguyên giá tài sản 120.
- Tiền gửi 40.

Tổng Nợ: 350.

Bên Có:

- Hao mòn lũy kế 30.
- Phải trả 70.
- Vốn 250.

Tổng Có: 350.

Giá trị còn lại của tài sản là 90 (120 trừ 30). Dòng tài sản trong bảng nguồn thể hiện giá trị còn lại, không ghi thêm 90 vào sổ cái. Nếu nhập khoản mở đã tạo số dư tài khoản đối chiếu thì không nhập thêm số dư tổng tương ứng.

### 19.3. Bằng chứng R1 và vấn đề cần quyết định

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ được sửa tay nhưng ghép nhầm:

- AR-01 sang BP-B thay vì BP-A.
- AR-02 sang BP-A thay vì BP-B.

R1 vẫn có hai khoản phải thu, tổng 130 và sổ cái cân. Nhưng chênh lệch theo quy ước đích trừ nguồn là:

- BP-A: âm 30.
- BP-B: dương 30.

Khoản quá hạn của khách A-09 bị gắn sang khách B-09. Đây là bằng chứng R1 không đạt data integrity dù tổng AR và trial balance cân. Chủ nghiệp vụ không ký số liệu R1.

### 19.4. Quyền xác nhận trong tình huống

Trước khi quyết định:

- Data migration lead cung cấp nhật ký R1, bảng mapping và báo cáo source-target.
- Finance lead xác nhận sai lệch theo BP-A/BP-B và từ chối ký công nợ R1.
- Warehouse lead xác nhận số lượng/giá trị tồn theo PL1/K01/M01/L01.
- Operations lead đánh giá thời gian còn lại và khả năng phục hồi.
- Cutover manager tổng hợp gate status và khuyến nghị.
- Steering Committee ra quyết định cuối theo thẩm quyền đã thống nhất.

Không ai được thay xác nhận của Finance bằng việc chỉ ra tổng AR 130 hoặc trial balance cân.

### 19.5. Phương án xử lý dữ liệu và R2

1. Giữ nhật ký R1.
2. Đánh dấu hai dòng sai.
3. Sửa mapping AR-01 → BP-A và AR-02 → BP-B.
4. Dùng thủ tục reset hoặc reversal hợp lệ trong môi trường thử.
5. Không nạp chồng hai khoản mới.
6. Chạy lại cùng đầu vào R2.
7. Xác nhận đúng một dòng cho mỗi khóa nguồn.
8. Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.

Trong nhánh thử riêng, bỏ trường bắt buộc của BP-B để xác nhận đối tượng bị từ chối và thứ tự tải lại. Nhánh này cần run ID riêng, không trộn vào kết quả R2 chuẩn.

Trong bản sao sau R2, thử thu 20 triệu cho AR-01:

- AR-01 còn 60 tại BP-A.
- AR-02 còn 50 tại BP-B.
- Tiền gửi tăng từ 40 lên 60.
- Tổng phải thu còn 110.

Loại giao dịch thử khỏi biên bản số dư lúc chốt 20:00.

### 19.6. Quyết định theo đồng hồ diễn tập

| Giờ Việt Nam | Mốc và bằng chứng |
|---|---|
| 20:00–20:30 ngày 30/09/2026 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn, xác nhận bản phục hồi |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút |
| 22:45 | Mốc quyết định cuối để bắt đầu quay lui nếu không còn đủ cửa sổ dự phòng |
| 00:00 ngày 01/10/2026 | Hạn đưa hệ thống đã xác minh trở lại phục vụ |

Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng, tổng 75 phút. Nếu tiếp tục từ 22:10, R2 chỉ được xác nhận lúc 23:10. Mốc quyết định cuối là 22:45.

Trưởng vận hành báo không còn đủ cửa sổ dự phòng; chủ nghiệp vụ không ký số liệu R1. Ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45, không chờ tới 23:10. Nếu bắt đầu lúc 22:45, khôi phục và xác minh cần 60 phút, hoàn tất lúc 23:45, còn 15 phút dự phòng trước hạn 00:00.

### 19.7. Kết quả lần diễn tập độc lập tiếp theo

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước 22:35. Chỉ được phê duyệt khi số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực đều được xác nhận.

Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 phải được nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch. Không cộng OFF-09 vào ảnh chốt 20:00. Theo dõi đơn, tác vụ nền, giao diện và số dư sau khi mở lại.

### 19.8. Quyết định và bàn giao

Trong lần R1, quyết định phù hợp là Postpone/No-Go cho phương án mở hiện tại và thực hiện phục hồi theo runbook. Không thể ký Go chỉ dựa trên tổng số dư.

Ở lần diễn tập độc lập tiếp theo, chỉ đề xuất Go khi:

- Mapping đúng và từng khoản mở được đối chiếu.
- R2 không tạo bản ghi trùng.
- Nhánh từ chối BP-B được xử lý có kiểm soát.
- Giao dịch thử được loại khỏi ảnh chốt.
- Quyền, kết nối, phục hồi và nhân sự trực được xác nhận.
- Các owner ký đúng phần trách nhiệm.
- Steering Committee quyết định theo thẩm quyền.

Trưởng tài chính ký đối chiếu công nợ và sổ cái; trưởng kho ký lượng và giá trị; trưởng vận hành xác nhận thời gian cùng khả năng phục hồi; Ban chỉ đạo ký quyết định cuối. Lưu mã lượt chạy, thời điểm, khóa sai/đúng, báo cáo chênh lệch, người thực hiện, người kiểm tra và quyết định. Phân biệt biên bản quyết định dự án với nhật ký kỹ thuật và xác nhận nghiệp vụ.

## 20. Mẫu biểu decision pack và decision log

### 20.1. Mẫu decision pack

~~~text
PROJECT / RELEASE:
SYSTEM / LEGAL ENTITY / SITE:
PLANNED GO-LIVE DATE AND TIME:
CURRENT CUTOVER RUN / BUILD:
DATA RECONCILIATION:
SMOKE TEST / SIT / UAT:
SECURITY AND ACCESS:
INTERFACES / JOBS / MONITORING:
BACKUP / RESTORE / ROLLBACK:
OPEN DEFECTS:
RESIDUAL RISKS:
MANDATORY SIGN-OFFS:
RECOMMENDATION:
OPTIONS AND CONSEQUENCES:
DECISION AUTHORITY / QUORUM:
~~~

### 20.2. Mẫu decision log

~~~text
DECISION ID:
DATE / TIME / TIMEZONE:
SCOPE:
EVIDENCE REFERENCES:
GATE STATUS:
OPEN RISKS / DEFECTS:
OWNER CONFIRMATIONS:
DISSENT / RESERVATIONS:
DECISION: GO / CONDITIONAL GO / HOLD / NO-GO / ROLLBACK / POSTPONE
DECISION AUTHORITY:
RATIONALE:
CONDITIONS / TRIGGERS:
NEXT ACTION / OWNER / DUE TIME:
COMMUNICATION REFERENCE:
~~~

## 21. Checklist trước khi ra quyết định

- [ ] Phạm vi Go-live và thời điểm đã được xác định.
- [ ] Decision authority, quorum và người thay thế đã rõ.
- [ ] Data integrity được đối chiếu theo khóa và đối tượng.
- [ ] Tổng số dư, subledger và GL được kiểm tra.
- [ ] Không có bản ghi trùng hoặc bản ghi bị bỏ sót chưa giải thích.
- [ ] Smoke test và các kiểm thử bắt buộc có evidence.
- [ ] Quyền, SoD, company code và audit trail được xác nhận.
- [ ] Interface, job, queue và monitoring sẵn sàng.
- [ ] Backup/restore và thời gian rollback được xác nhận.
- [ ] Finance, Warehouse, Business, Security, IT và Operations đã xác nhận phần liên quan.
- [ ] Defect và residual risk có owner, hạn và biện pháp xử lý.
- [ ] Conditional Go không bao gồm hard gate chưa đạt.
- [ ] Mốc quyết định cuối còn đủ thời gian phục hồi.
- [ ] Ý kiến bất đồng và chữ ký thiếu đã được xử lý/escalate.
- [ ] Decision pack và decision log đã sẵn sàng.
- [ ] Phương án truyền thông, offline transaction và hypercare đã rõ.

## 22. Ghi nhớ

Go/No-Go là quyết định quản trị dựa trên bằng chứng và thẩm quyền đã thống nhất. Các owner chuyên môn xác nhận dữ liệu, quy trình, quyền, tích hợp và khả năng vận hành; người được ủy quyền chấp nhận residual risk; cơ quan có thẩm quyền ra quyết định cuối. Không dùng lịch triển khai, tổng điểm hoặc trial balance cân để thay thế một hard gate chưa đạt.

Decision pack phải thể hiện phạm vi, gate status, bằng chứng, defect, residual risk, chữ ký và thời gian quay lui. Mọi quyết định cần được ghi log, truyền thông đúng nhóm và theo dõi sau mở hệ thống. Trong CD-09, R1 sai mapping AR-01/AR-02 dù tổng AR 130 triệu và trial balance 350 triệu mỗi bên vẫn cân. Finance không ký số liệu; R2 dự kiến chỉ xác minh lúc 23:10 trong khi mốc quyết định quay lui là 22:45. Vì vậy phương án đúng là hoãn và bắt đầu khôi phục trước hoặc tại 22:45. Chỉ lần diễn tập độc lập tiếp theo, khi R2 đúng khóa trước 22:35 và mọi điều kiện về số dư, quyền, kết nối, phục hồi, nhân sự trực được xác nhận, mới có thể được đề xuất Go theo đúng thẩm quyền.
