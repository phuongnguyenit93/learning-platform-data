# Xử lý lỗi chặn, lỗi có phương án tạm và rủi ro còn lại

## 1. Mục tiêu và bối cảnh nghiệm thu người dùng

User Acceptance Testing (UAT) xác nhận giải pháp ERP hỗ trợ công việc thực tế theo quy trình, dữ liệu, quyền hạn và tiêu chí đã thống nhất. Trong UAT, người dùng nghiệp vụ thực hiện các kịch bản đại diện, so sánh kết quả với expected result và xác nhận hệ thống có thể đưa vào vận hành trong phạm vi được duyệt.

Không phải mọi lỗi phát hiện trong UAT đều có cùng mức ảnh hưởng. Một lỗi có thể làm dừng quy trình trọng yếu, một lỗi khác có thể được xử lý bằng phương án tạm đã kiểm chứng, trong khi một số sai khác nhỏ có thể được ghi nhận thành rủi ro còn lại và xử lý sau go-live. Nếu không phân biệt ba trường hợp này, dự án dễ rơi vào hai tình huống: trì hoãn vô thời hạn vì mọi lỗi đều bị xem như blocker, hoặc chấp nhận rủi ro quá lớn chỉ vì muốn giữ ngày go-live.

Bài học thuộc chương **Nghiệm thu người dùng** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Do đó, quyết định UAT phải xem xét đồng thời quy trình đầu-cuối, số liệu, phân quyền, tích hợp, dữ liệu chuyển đổi, khả năng vận hành và trách nhiệm của các chủ quy trình.

Ba nhóm cần được phân biệt:

- **Lỗi chặn (blocker):** vấn đề khiến một điều kiện bắt buộc của UAT hoặc go-live không đạt, gây rủi ro không thể chấp nhận hoặc làm quy trình trọng yếu không thể vận hành an toàn.
- **Lỗi có phương án tạm (workaround):** lỗi đã được hiểu rõ, có cách làm thay thế được kiểm chứng, có kiểm soát và có thể duy trì trong khoảng thời gian giới hạn.
- **Rủi ro còn lại (residual risk):** rủi ro vẫn tồn tại sau khi đã áp dụng biện pháp xử lý/kiểm soát; được mô tả, đánh giá và chấp nhận rõ bởi đúng cấp có thẩm quyền.

Một defect có thể được sửa hoàn toàn, được xử lý bằng workaround, hoặc được chấp nhận như residual risk nếu policy cho phép. Tuy nhiên, việc ghi nhận một lỗi vào danh sách “known issue” không tự làm nó an toàn để go-live. Mỗi quyết định phải có bằng chứng, người chịu trách nhiệm, điều kiện và thời hạn.

Sau bài học, người học có thể:
- Phân biệt defect, change request, blocker, workaround và residual risk.
- Đánh giá mức độ nghiêm trọng, mức ưu tiên và ảnh hưởng nghiệp vụ.
- Xác định điều kiện chặn UAT hoặc go-live.
- Thiết kế workaround có kiểm soát và kiểm tra tính khả thi.
- Lập risk register, defect log và decision log có thể truy vết.
- Tổ chức triage, sửa lỗi, retest và regression.
- Chuẩn bị bằng chứng và sign-off theo vai trò.
- Đưa ra khuyến nghị go/no-go có căn cứ và theo dõi sau go-live.

**Phạm vi:** các mức severity, SLA và ngưỡng chấp nhận trong bài là mô hình tham khảo. Dự án cần phê duyệt ma trận riêng dựa trên ngành, pháp nhân, chính sách kế toán, yêu cầu pháp lý, an toàn thông tin, mức độ trọng yếu và thẩm quyền quản trị.

## 2. Phân biệt defect, change request và risk

### 2.1. Defect

Defect là kết quả thực tế khác với yêu cầu, thiết kế, rule hoặc expected result đã được phê duyệt. Ví dụ:
- Hệ thống tính sai thuế hoặc giá vốn so với rule đã duyệt.
- Người dùng không có quyền vẫn có thể duyệt payment.
- GR được gửi lại tạo tồn kho tăng hai lần.
- Báo cáo AP không khớp subledger.
- Giao dịch post vào kỳ đã đóng.
- Workflow không chuyển đến đúng người duyệt.

Một defect cần có bằng chứng tái hiện và liên kết với yêu cầu/test case.

### 2.2. Change request

Change request là yêu cầu thay đổi so với baseline đã được duyệt, không mặc định là lỗi. Ví dụ:
- Người dùng muốn thêm một trường mới chưa có trong scope.
- Doanh nghiệp muốn thay quy tắc approval sau khi đã sign-off thiết kế.
- Báo cáo muốn thêm một cách nhóm dữ liệu mới.
- Quy trình muốn bổ sung bước kiểm tra do policy thay đổi.

Change request cần impact assessment về phạm vi, chi phí, thời gian, dữ liệu, tích hợp, đào tạo và rủi ro. Không được dùng change request để né xử lý defect thật; cũng không nên gắn nhãn defect cho mọi mong muốn mới.

### 2.3. Workaround

Workaround là cách làm thay thế để đạt mục tiêu nghiệp vụ khi chức năng chuẩn đang lỗi hoặc chưa sẵn sàng. Một workaround có thể là:
- Dùng báo cáo chuẩn khác đã được kiểm chứng.
- Thực hiện bước thủ công có maker-checker.
- Chuyển một giao dịch sang queue xử lý ngoại lệ.
- Chạy đối soát bổ sung trước khi post.
- Dùng một kênh dự phòng đã được phê duyệt.

Workaround không phải là bỏ qua kiểm soát, ghi tay không có audit hoặc cấp quyền rộng hơn để “cho chạy được”.

### 2.4. Residual risk

Residual risk là phần rủi ro còn lại sau khi đã áp dụng biện pháp kiểm soát. Ví dụ:
- Một báo cáo phụ tải chậm hơn SLA nhưng quy trình chính vẫn có báo cáo thay thế đã xác minh.
- Một trường mô tả hiển thị chưa đúng định dạng nhưng không ảnh hưởng khóa, số tiền, quyết định hay báo cáo pháp định.
- Một chức năng phụ chưa tự động hóa, hiện có quy trình thủ công được kiểm soát và có hạn kết thúc.

Residual risk phải nêu rõ xác suất, tác động, kiểm soát bù, owner, hạn xử lý và cấp chấp nhận. “Không có lỗi nghiêm trọng nào được ghi nhận” không đồng nghĩa “không còn rủi ro”.

## 3. Severity, priority và blocker không phải một khái niệm

### 3.1. Severity – mức độ ảnh hưởng

Severity mô tả mức hậu quả nếu lỗi xảy ra. Ma trận tham khảo:

| Mức | Mô tả | Ví dụ ERP |
|---|---|---|
| S1 – Critical | Gây sai số liệu trọng yếu, mất kiểm soát, vi phạm nghiêm trọng hoặc dừng quy trình cốt lõi | Ghi nhận thanh toán trùng; user trái quyền duyệt payment; sai số dư GL trọng yếu |
| S2 – High | Quy trình quan trọng bị gián đoạn hoặc kết quả sai đáng kể, chưa có kiểm soát thay thế đủ an toàn | Không thể nhận hàng/ghi GR cho site chính; invoice match sai và không có cách xử lý |
| S3 – Medium | Ảnh hưởng một nhóm người dùng hoặc bước phụ; có cách xử lý hạn chế và được kiểm soát | Một báo cáo nội bộ thiếu cột, có báo cáo chuẩn khác thay thế |
| S4 – Low | Ảnh hưởng hiển thị/tiện ích nhỏ, không làm sai dữ liệu hoặc kiểm soát | Nhãn màn hình sai chính tả, căn lề chưa đúng |

Severity phải dựa trên tác động nghiệp vụ và kiểm soát, không chỉ dựa trên số người báo lỗi.

### 3.2. Priority – mức ưu tiên xử lý

Priority mô tả thứ tự và thời điểm cần xử lý. Một lỗi S3 có thể có priority cao nếu chặn buổi UAT sắp diễn ra; một lỗi S2 ở module chưa go-live có thể được xếp sau lỗi đang ảnh hưởng thanh toán ngày hôm nay. Priority phải tính đến:
- Mức ảnh hưởng và phạm vi.
- Thời điểm cần quyết định.
- Số người/quy trình bị ảnh hưởng.
- Có workaround hay không.
- Phụ thuộc kỹ thuật và thời gian sửa.
- Rủi ro nếu để kéo dài.
- Mốc cutover/go-live.

Không tự động suy ra priority chỉ từ severity.

### 3.3. Blocker – trạng thái quyết định

Blocker là kết luận rằng điều kiện kiểm thử hoặc go-live không đạt cho đến khi vấn đề được xử lý hoặc có quyết định ngoại lệ hợp lệ theo governance. Một defect S3 vẫn có thể là blocker nếu nó làm sai một tiêu chí bắt buộc của hợp đồng hoặc quy trình pháp định. Một defect S2 có thể không chặn go-live nếu có workaround an toàn được kiểm chứng và được đúng cấp phê duyệt, tùy policy.

Các ví dụ thường là blocker:
- Không thể hoàn tất một quy trình trọng yếu.
- Sai số dư, sai giá trị hoặc sai đối tượng vượt tolerance được duyệt.
- Dữ liệu migration thiếu/trùng/sai khóa trọng yếu.
- Có thể thực hiện thao tác trái quyền hoặc vi phạm SoD.
- Không thể bảo đảm đối soát bank/AP/GL.
- Không có phương án phục hồi hoặc rollback đủ thời gian.
- Có lỗi bảo mật nghiêm trọng hoặc lộ dữ liệu.
- Không đáp ứng điều kiện pháp lý, kiểm soát nội bộ hoặc audit bắt buộc.

## 4. Xác định lỗi có chặn UAT hoặc go-live không

### 4.1. Câu hỏi triage

Với mỗi defect, hỏi theo thứ tự:
1. Kết quả thực tế khác yêu cầu/expected result nào?
2. Có tái hiện được không? Trong môi trường và dataset nào?
3. Quy trình, pháp nhân, site, user và dữ liệu nào bị ảnh hưởng?
4. Có làm sai tiền, hàng, quyền, kỳ kế toán hoặc nghĩa vụ pháp lý không?
5. Có làm dừng quy trình đầu-cuối hay chỉ ảnh hưởng bước phụ?
6. Có workaround không? Workaround có giữ nguyên kiểm soát không?
7. Workaround đã được chạy thử với dữ liệu đại diện chưa?
8. Có thể phát hiện và đối soát sai lệch không?
9. Có ảnh hưởng hệ thống khác hoặc dữ liệu đã ghi nhận không?
10. Ai có thẩm quyền quyết định và thời hạn là khi nào?

### 4.2. Điều kiện chặn phổ biến

| Nhóm | Dấu hiệu cần chặn |
|---|---|
| Tài chính/kế toán | Debit/credit không cân, sai account, sai kỳ, sai giá trị trọng yếu |
| Mua hàng/AP | Trả trùng, sai supplier/beneficiary, bỏ qua payment block, invoice match sai |
| Bán hàng/AR | Giao hàng hoặc xuất hóa đơn sai khách, vượt credit control trái policy |
| Kho | Tồn sai, lot/serial không truy xuất, hàng quality hold vẫn được xuất |
| Sản xuất | BOM/routing sai làm sai tiêu hao, WIP hoặc thành phẩm |
| Dữ liệu | Mất dữ liệu, duplicate, sai mapping hoặc không có control total |
| Tích hợp | Message mất, xử lý lặp, trạng thái không rõ hoặc không thể reconcile |
| Phân quyền | User trái quyền thực hiện được thao tác trọng yếu; SoD không được thực thi |
| Vận hành | Không có support owner, batch/job critical không chạy, không có recovery |
| Pháp lý/tuân thủ | Thiếu audit trail, chứng từ bắt buộc hoặc kiểm soát bắt buộc |

### 4.3. Không lấy số lượng lỗi làm tiêu chí duy nhất

Một defect có thể tác động nhiều giao dịch và nghiêm trọng hơn hàng chục lỗi hiển thị. Ngược lại, nhiều lỗi nhỏ có thể chỉ ra một nguyên nhân chung như mapping, timezone hoặc master data. Cần đánh giá theo rủi ro và phạm vi, không chỉ đếm open defects.

## 5. Quy trình triage và ra quyết định

### 5.1. Luồng xử lý

~~~text
UAT finding
    |
    v
Record evidence and reproduce
    |
    v
Classify: defect / change / data / training
    |
    v
Assess severity, priority, scope and control impact
    |
    v
Can it be fixed and retested before decision?
    |                         |
   Yes                        No
    |                         |
    v                         v
Fix -> retest -> regression   Is there a safe, tested workaround?
    |                         |
    v                    +----+----+
Pass?                  Yes         No
    |                    |          |
  +-|---+                v          v
  |     |             Approve     Block go-live /
 Yes   No             workaround defer / rollback
  |     |                |
  v     v                v
Close  Reopen         Monitor with owner,
                     expiry and evidence
                           |
                           v
                    Residual risk decision
~~~

### 5.2. Các bước triage

1. Ghi nhận finding và bằng chứng ban đầu.
2. Kiểm tra precondition, dataset, user, role và environment.
3. Tái hiện cùng tester hoặc process owner.
4. Phân loại defect, change request, data issue, training issue hoặc environment issue.
5. Đánh giá severity và priority.
6. Xác định blocker status theo tiêu chí dự án.
7. Gán owner xử lý và SLA.
8. Đánh giá workaround nếu không thể sửa kịp.
9. Lập khuyến nghị go/no-go hoặc điều kiện nghiệm thu.
10. Lưu quyết định, approver và bằng chứng.

### 5.3. Thành phần triage board

Triage board nên có đại diện:
- Test Manager/UAT Lead.
- Process Owner của domain.
- Business Data Owner.
- ERP/Application Lead.
- Integration Lead khi liên quan interface.
- Security/Compliance khi liên quan quyền hoặc kiểm soát.
- Project Manager/Cutover Manager.
- Business Sponsor hoặc Steering Committee khi cần quyết định ngoại lệ.

Nhóm kỹ thuật có thể giải thích nguyên nhân và phương án, nhưng không tự chấp nhận rủi ro nghiệp vụ thay Process Owner hoặc cấp có thẩm quyền.

## 6. Hồ sơ defect cần ghi nhận

Mỗi defect nên có tối thiểu:

| Trường | Nội dung |
|---|---|
| Defect ID | Mã duy nhất |
| Title | Mô tả ngắn, cụ thể |
| Test case/UAT script | Kịch bản phát hiện |
| Requirement/process | Yêu cầu hoặc quy trình liên quan |
| Environment/build | Môi trường và phiên bản |
| Dataset/transaction ID | Dữ liệu và chứng từ có thể tái hiện |
| User/role/scope | Người dùng và quyền liên quan |
| Preconditions | Trạng thái trước khi chạy |
| Steps to reproduce | Các bước tái hiện |
| Expected result | Kết quả đúng theo baseline |
| Actual result | Kết quả thực tế |
| Evidence | Screenshot, log, report, document ID |
| Severity/priority | Mức ảnh hưởng và ưu tiên |
| Blocker status | Có chặn UAT/go-live không |
| Workaround | Mô tả nếu có |
| Owner/SLA | Người xử lý và hạn |
| Root cause | Nguyên nhân đã xác định |
| Fix/build | Phiên bản sửa |
| Retest/regression | Kết quả kiểm thử lại |
| Decision/approver | Quyết định và người duyệt |

Không ghi defect như “ERP bị lỗi” hoặc “không chạy”. Cần chỉ ra transaction, dữ liệu, vai trò, bước và expected/actual để đội dự án có thể xử lý.

## 7. Phân loại nguyên nhân trước khi sửa

Một finding trong UAT có thể đến từ nhiều nguồn:
- **Configuration:** thiết lập sai tolerance, approval, account determination, status.
- **Customization/code:** logic xử lý sai hoặc thiếu.
- **Master data:** supplier, customer, material, UOM, account mapping không đúng.
- **Migration:** dữ liệu cũ thiếu, trùng hoặc sai crosswalk.
- **Integration:** message, sequence, retry, schema hoặc mapping.
- **Authorization:** role, scope, SoD hoặc session.
- **Environment:** job, endpoint, certificate, connection hoặc cấu hình không đồng nhất.
- **Test data:** fixture sai precondition hoặc không đại diện.
- **Training/process:** người dùng thao tác sai hoặc quy trình chưa được thống nhất.
- **Requirement gap:** yêu cầu không rõ, mâu thuẫn hoặc thiếu acceptance criteria.

Không sửa code để bù cho một fixture sai hoặc một quy trình chưa được quyết định. Triage phải xác định đúng lớp nguyên nhân, sau đó chọn owner và phương án.

## 8. Workaround hợp lệ phải đáp ứng điều kiện gì?

### 8.1. Nguyên tắc

Workaround chỉ được xem là chấp nhận được khi:
- Đạt được kết quả nghiệp vụ cần thiết.
- Không bỏ qua kiểm soát tài chính, pháp lý, bảo mật hoặc SoD.
- Có người thực hiện và người kiểm tra độc lập khi cần.
- Có hướng dẫn thao tác rõ ràng.
- Có log/chứng từ để truy vết.
- Có thể đối soát với ERP và hệ thống liên quan.
- Có giới hạn thời gian, phạm vi và số lượng.
- Có cách xử lý khi workaround thất bại.
- Đã được kiểm thử trên dữ liệu đại diện.
- Được Process Owner và cấp có thẩm quyền chấp nhận.

### 8.2. Các dấu hiệu workaround không hợp lệ

Không chấp nhận workaround nếu:
- Yêu cầu người dùng chia sẻ tài khoản hoặc dùng account admin chung.
- Cho phép maker tự duyệt giao dịch do mình tạo.
- Bỏ payment block hoặc SoD mà không có phê duyệt hợp lệ.
- Ghi số liệu ngoài ERP mà không có đối chiếu, chứng từ và audit.
- Sửa trực tiếp database để bỏ qua validation.
- Cho phép xuất hàng quality hold.
- Tự ý post vào kỳ đã đóng.
- Dùng file cá nhân không kiểm soát để thay thế master data.
- Không thể xác định ai đã thay đổi hoặc ai chịu trách nhiệm.

Một workaround làm cho màn hình “chạy được” nhưng phá vỡ kiểm soát là không thể dùng làm căn cứ nghiệm thu.

### 8.3. Ví dụ workaround có thể chấp nhận

Nếu báo cáo phụ trợ chưa xuất được một cột không trọng yếu:
- Dùng báo cáo chuẩn khác có cùng dữ liệu và được đối chiếu.
- Hạn chế người dùng được truy cập.
- Ghi rõ bước bổ sung và người kiểm tra.
- Lưu bản báo cáo cùng kỳ và reference.
- Đặt hạn sửa báo cáo gốc.
- Kiểm thử lại khi bản sửa được phát hành.

Nếu một interface không tự động gửi thông báo nhưng nghiệp vụ vẫn có thể xử lý qua queue được kiểm soát:
- Chỉ cho phép operator được phân quyền xử lý.
- Có transaction ID và trạng thái rõ.
- Kiểm tra duplicate trước replay.
- Có maker-checker nếu tác động tài chính.
- Reconcile kết quả giữa source và target.
- Theo dõi backlog và SLA.
- Không áp dụng nếu không thể bảo đảm idempotency hoặc biết trạng thái giao dịch.

## 9. Đánh giá workaround bằng thử nghiệm

Trước khi phê duyệt, chạy thử theo trình tự:

1. Chọn test case và dữ liệu đại diện.
2. Ghi lại trạng thái ban đầu.
3. Thực hiện workaround đúng hướng dẫn.
4. Kiểm tra kết quả nghiệp vụ.
5. Kiểm tra quyền và phân tách nhiệm vụ.
6. Đối chiếu dữ liệu nguồn/đích, subledger và GL nếu liên quan.
7. Kiểm tra audit trail và chứng từ.
8. Kiểm tra retry/duplicate và trường hợp thất bại.
9. Đo thời gian, khối lượng và năng lực người vận hành.
10. Xác định điều kiện dừng workaround.
11. Lưu evidence và người chứng kiến.
12. Đề xuất thời hạn và phạm vi được phép.

Một workaround đã thử với một giao dịch nhỏ chưa chắc đáp ứng khi chạy hàng trăm giao dịch hoặc nhiều pháp nhân. Cần kiểm thử volume, concurrency và khả năng đối soát nếu khối lượng vận hành yêu cầu.

## 10. Residual risk và risk acceptance

### 10.1. Thành phần risk record

| Trường | Nội dung |
|---|---|
| Risk ID | Mã duy nhất |
| Source defect/decision | Finding hoặc nguyên nhân phát sinh |
| Risk statement | Sự kiện có thể xảy ra, nguyên nhân và hậu quả |
| Inherent likelihood/impact | Xác suất và tác động trước kiểm soát |
| Existing controls | Kiểm soát hiện có |
| Workaround/mitigation | Biện pháp giảm thiểu |
| Residual likelihood/impact | Mức rủi ro còn lại |
| Affected process/entity | Quy trình, pháp nhân, site, user |
| Risk owner | Người chịu trách nhiệm theo dõi |
| Action owner | Người thực hiện biện pháp |
| Due date/expiry | Hạn xử lý hoặc ngày hết hiệu lực |
| Trigger/threshold | Điều kiện phải dừng hoặc escalation |
| Approver | Cấp có thẩm quyền chấp nhận |
| Review cadence | Tần suất xem xét |
| Closure evidence | Bằng chứng xử lý xong |

### 10.2. Risk acceptance phải cụ thể

Một quyết định chấp nhận rủi ro cần trả lời:
- Rủi ro nào được chấp nhận?
- Vì sao chưa xử lý xong trước go-live?
- Phạm vi nào chịu ảnh hưởng?
- Tác động tối đa có thể xảy ra?
- Kiểm soát bù nào đang hoạt động?
- Ai là risk owner?
- Ai có quyền chấp nhận?
- Đến ngày nào quyết định còn hiệu lực?
- Điều kiện nào làm quyết định mất hiệu lực?
- Khi nào phải đánh giá lại?

Không chấp nhận rủi ro bằng câu “business đồng ý” mà không có tên vai trò, phạm vi, bằng chứng và thời hạn.

### 10.3. Không phải rủi ro nào cũng được phép chấp nhận

Các rủi ro có thể bị policy hoặc pháp luật cấm chấp nhận, ví dụ:
- Vi phạm nghĩa vụ pháp lý hoặc quy định bắt buộc.
- Không thể bảo đảm kiểm soát truy cập hoặc SoD trọng yếu.
- Sai lệch sổ sách trọng yếu chưa được đối soát.
- Không thể truy xuất giao dịch hoặc audit.
- Có khả năng thanh toán trùng/chi sai mà không có biện pháp phát hiện.
- Rủi ro an toàn dữ liệu vượt khẩu vị rủi ro được phê duyệt.

Nếu vượt thẩm quyền hoặc không được phép chấp nhận, phải xử lý, hoãn hoặc thay đổi phạm vi go-live theo governance.

## 11. Defect lifecycle từ phát hiện đến đóng

### 11.1. Trạng thái tham khảo

| Trạng thái | Ý nghĩa | Điều kiện chuyển |
|---|---|---|
| New | Vừa ghi nhận | Có mô tả và bằng chứng sơ bộ |
| Triage | Đang phân loại | Owner/triage xác định loại và severity |
| Assigned | Đã giao xử lý | Có owner và target date |
| In Progress | Đang phân tích/sửa | Có kế hoạch và cập nhật |
| Fixed | Đã có bản sửa | Có build/config version |
| Ready for Retest | Sẵn sàng kiểm thử lại | Environment/data được chuẩn bị |
| Retest Passed | Kịch bản gốc đạt | Tester xác nhận expected result |
| Regression Passed | Luồng liên quan không bị ảnh hưởng | Regression evidence đạt |
| Closed | Đủ điều kiện đóng | Owner/triage chấp thuận |
| Reopened | Lỗi tái xuất hiện | Retest hoặc production evidence fail |
| Deferred | Hoãn xử lý theo quyết định | Có risk/decision record và due date |

### 11.2. Đóng defect không chỉ vì developer nói đã sửa

Cần:
- Xác nhận bản sửa đã triển khai đúng môi trường.
- Chạy lại test case gốc với cùng điều kiện.
- Kiểm tra dữ liệu trước/sau.
- Chạy regression cho các luồng phụ thuộc.
- Kiểm tra quyền, log và downstream impact.
- Lưu evidence mới.
- Xác nhận không còn workaround cũ gây side effect.
- Có tester/process owner đóng theo quy trình.

Nếu retest fail, reopen và cập nhật bằng chứng. Không đổi trạng thái sang Closed chỉ vì defect đã qua một sprint hoặc đã có code merge.

## 12. Retest và regression testing

### 12.1. Retest

Retest xác minh đúng lỗi ban đầu đã được sửa. Giữ:
- Test case gốc.
- Dataset/precondition.
- User/role.
- Build/config version.
- Steps và expected result.
- Actual result sau fix.
- Evidence.

Nếu fix làm thay đổi thiết kế hoặc expected result, cần change control và cập nhật test case; không âm thầm đổi expected result để biến lỗi thành pass.

### 12.2. Regression

Regression kiểm tra thay đổi không phá chức năng liên quan. Phạm vi chọn theo:
- Module và cấu hình bị thay.
- Interface và dependency.
- Dữ liệu dùng chung.
- Quy trình trước/sau.
- Role và scope.
- Báo cáo, posting và batch.
- Các defect tương tự từng xảy ra.

Ví dụ sửa account determination cho AP cần regression:
- Invoice posting.
- Credit memo.
- Payment proposal.
- AP subledger.
- GL reconciliation.
- Multi-company và currency nếu thuộc scope.

### 12.3. Regression theo risk

Không nhất thiết chạy mọi test sau mỗi sửa nhỏ. Tuy nhiên, với thay đổi ảnh hưởng tiền, quyền, master data, posting, migration hoặc interface dùng chung, cần mở rộng regression đủ bao phủ các dependency có thể bị ảnh hưởng. Quyết định phạm vi phải được ghi lại.

## 13. UAT exit criteria và điều kiện nghiệm thu

UAT chỉ được kết thúc khi các điều kiện đã định trước được đánh giá:
- Test case trong scope đã chạy hoặc có disposition được phê duyệt.
- Quy trình trọng yếu đạt expected result.
- Không còn blocker chưa xử lý hoặc chưa có quyết định hợp lệ.
- Defect có severity, priority, owner và trạng thái rõ.
- Workaround đã được kiểm chứng và có approval.
- Residual risk có risk owner, approver và expiry.
- Migration/reconciliation đạt tolerance được duyệt.
- Role/SoD và security test đạt.
- Interface, job, queue và recovery test đạt.
- User training và support readiness đủ.
- Bằng chứng và sign-off được lưu.

Exit criteria cần được phê duyệt trước khi bắt đầu UAT. Không thay đổi ngưỡng pass sau khi nhìn thấy kết quả để làm tỷ lệ đạt cao hơn.

## 14. Quyết định Go/No-Go

### 14.1. Go

Có thể đề xuất Go khi:
- Các quy trình critical đã đạt.
- Không có blocker chưa được xử lý hoặc chưa có disposition hợp lệ.
- Workaround được phép, đã test, có kiểm soát và đủ năng lực vận hành.
- Residual risk nằm trong khẩu vị và được đúng cấp chấp nhận.
- Dữ liệu và đối soát đạt tiêu chí.
- Security, SoD, audit và compliance đạt.
- Cutover, support, monitoring và rollback sẵn sàng.
- Chủ quy trình và sponsor ký xác nhận.

### 14.2. Conditional Go

Conditional Go chỉ phù hợp khi governance cho phép và các điều kiện được giới hạn rõ:
- Danh sách defect/risk cụ thể.
- Phạm vi chức năng hoặc user bị giới hạn.
- Workaround và control bù.
- Owner và ngày hết hạn.
- Trigger tự động dừng hoặc escalation.
- Kế hoạch sửa và retest.
- Người có thẩm quyền phê duyệt.

Conditional Go không phải cách đổi tên một blocker critical. Nếu điều kiện không thể kiểm soát hoặc vi phạm policy, phải No-Go.

### 14.3. No-Go/Defer

Đề xuất No-Go khi:
- Có lỗi trọng yếu về tài chính, dữ liệu, bảo mật hoặc kiểm soát.
- Quy trình critical không hoàn tất.
- Workaround chưa kiểm chứng hoặc không giữ SoD/audit.
- Migration/subledger/GL chưa đối soát.
- Không đủ thời gian khôi phục/rollback.
- Người dùng chủ chốt chưa được đào tạo hoặc support chưa sẵn sàng.
- Residual risk vượt thẩm quyền hoặc khẩu vị.
- Bằng chứng và sign-off thiếu.

### 14.4. Ma trận quyết định

| Trạng thái finding | Xử lý | Khuyến nghị go-live |
|---|---|---|
| S1, không có workaround an toàn | Blocker | No-Go |
| S1, workaround có vẻ khả thi nhưng chưa test | Chưa đủ bằng chứng | No-Go cho đến khi kiểm chứng |
| S2, ảnh hưởng quy trình quan trọng, workaround đã test và được duyệt | Conditional decision theo policy | Có thể Conditional Go nếu không vi phạm control |
| S3, workaround rõ và có owner | Theo dõi có thời hạn | Có thể Go/Conditional Go |
| S4, không ảnh hưởng dữ liệu/kiểm soát | Ghi nhận và lên kế hoạch sửa | Thường không chặn |
| Change request ngoài scope | Impact assessment | Quyết định theo change governance |
| Data defect ảnh hưởng migration/control total | Blocker theo phạm vi | No-Go đến khi reconcile |
| Security/SoD critical | Blocker | No-Go |

## 15. Ví dụ thực hành: ba finding trong UAT P2P

### 15.1. Finding A – lỗi chặn: thanh toán trùng sau retry

**Tình huống:** Treasury gửi payment instruction cho supplier. Kênh ngân hàng timeout; ERP không nhận response. Người vận hành gửi lại lệnh với reference mới. Sao kê sau đó có hai dòng debit cho cùng một nghĩa vụ.

- Expected: cùng một nghĩa vụ chỉ được ghi nhận thanh toán một lần.
- Actual: hai dòng debit; AP có nguy cơ bị clearing sai hoặc phải thu hồi tiền.
- Severity tham khảo: S1 – Critical.
- Blocker: Có.
- Workaround: Không được gửi lại khi chưa query original reference; cần dừng payment run liên quan và đối soát statement.
- Evidence: payment instruction IDs, batch IDs, bank references, statement lines, AP clearing và integration logs.
- Exit: xác định toàn bộ giao dịch bị ảnh hưởng, ngăn phát sinh thêm, sửa idempotency/reconciliation và retest thành công.

Không chấp nhận rủi ro này chỉ bằng cam kết “Treasury sẽ kiểm tra thủ công” nếu không có cơ chế truy vấn, quyền độc lập, đối soát và năng lực kiểm soát toàn bộ khối lượng.

### 15.2. Finding B – lỗi có workaround: báo cáo phụ không xuất được cột mô tả

**Tình huống:** Một báo cáo phụ nội bộ không hiển thị cột mô tả cost center. Báo cáo chuẩn khác vẫn hiển thị đầy đủ mã, mô tả, số tiền và có thể đối chiếu với GL.

- Expected: người dùng có thể xem mã và mô tả cost center.
- Actual: báo cáo phụ thiếu cột mô tả.
- Severity tham khảo: S3 – Medium hoặc S4 – Low tùy ảnh hưởng.
- Workaround: Dùng báo cáo chuẩn đã xác minh.
- Kiểm soát: Phân quyền read-only, lưu report variant, đối chiếu kỳ và tổng số tiền.
- Owner: Reporting Lead.
- Expiry: ngày phát hành bản sửa đã cam kết.
- Retest: kiểm tra báo cáo phụ sau fix và regression báo cáo chuẩn.
- Decision: có thể chấp nhận workaround nếu Process Owner xác nhận không ảnh hưởng quyết định hoặc nghĩa vụ báo cáo bắt buộc.

### 15.3. Finding C – residual risk: nhãn màn hình chưa đồng nhất

**Tình huống:** Một số màn hình UAT hiển thị nhãn tiếng Anh trong khi các màn hình khác dùng tiếng Việt. Mã giao dịch, trạng thái, số tiền, quyền và chứng từ đều đúng; người dùng đã được hướng dẫn.

- Expected: nhãn giao diện thống nhất ngôn ngữ.
- Actual: một số nhãn chưa được dịch.
- Severity tham khảo: S4 – Low nếu không gây hiểu nhầm thao tác.
- Residual risk: người dùng có thể mất thêm thời gian nhận biết nhãn.
- Mitigation: tài liệu hướng dẫn và danh sách thuật ngữ.
- Owner: UX/Localization Lead.
- Due date: bản phát hành kế tiếp.
- Acceptance: Process Owner xác nhận nhãn hiện tại không làm sai thao tác, không ảnh hưởng kiểm soát và không có yêu cầu pháp lý bắt buộc.

Nếu nhãn gây hiểu nhầm dẫn đến chọn sai loại chứng từ hoặc thực hiện sai hành động, phải đánh giá lại severity và có thể chuyển thành blocker.

## 16. Risk register, defect log và decision log

Ba hồ sơ có mục đích khác nhau:

| Hồ sơ | Câu hỏi trả lời | Owner chính |
|---|---|---|
| Defect log | Hệ thống sai ở đâu, tái hiện thế nào, ai sửa? | Test Manager/Defect Owner |
| Risk register | Điều gì vẫn có thể xảy ra, tác động và kiểm soát bù ra sao? | Risk Owner |
| Decision log | Ai đã quyết định điều gì, trên cơ sở nào và có điều kiện gì? | Project Governance/PMO |

Một defect được chuyển sang deferred không tự động trở thành residual risk đã được chấp nhận. Phải tạo risk record và decision record riêng nếu dự án muốn go-live khi defect còn mở.

### 16.1. Mẫu ghi nhận quyết định

| Trường | Ví dụ nội dung cần ghi |
|---|---|
| Decision ID | UAT-DEC-014 |
| Finding/Risk ID | DEF-087 / RSK-021 |
| Decision | Conditional Go / No-Go / Accept workaround |
| Scope | Module, pháp nhân, site, user và giao dịch |
| Rationale | Bằng chứng và đánh giá tác động |
| Conditions | Workaround, control, monitoring, expiry |
| Risk owner | Vai trò chịu trách nhiệm |
| Approver | Process Owner/Sponsor/Steering theo authority |
| Date/time | Thời điểm quyết định |
| Review date | Ngày xem xét lại |
| Trigger | Điều kiện dừng/escalate |
| Closure | Evidence để đóng hoặc chuyển quyết định |

## 17. Vai trò và thẩm quyền

| Vai trò | Trách nhiệm |
|---|---|
| UAT Tester/Key User | Ghi nhận actual result, evidence và xác nhận retest |
| UAT Lead/Test Manager | Điều phối test, triage, coverage và exit criteria |
| Process Owner | Xác nhận expected result và mức chấp nhận nghiệp vụ |
| Data Owner | Xác nhận tính đúng của master, transaction và reconciliation |
| ERP/Application Lead | Phân tích nguyên nhân và cung cấp fix |
| Integration Lead | Xử lý interface, queue, retry và data flow |
| Security/Compliance | Đánh giá access, SoD, audit và policy |
| Risk Owner | Theo dõi residual risk và control bù |
| Project Manager/Cutover Manager | Điều phối timeline, dependency và readiness |
| Business Sponsor/Steering Committee | Quyết định go/no-go theo thẩm quyền |

Người phát hiện lỗi không nhất thiết là người phân loại cuối. Người sửa lỗi không tự ký xác nhận business acceptance cho chính thay đổi của mình nếu policy yêu cầu độc lập.

## 18. SLA và escalation

SLA nên phân theo severity, phạm vi và mốc dự án. Ví dụ tham khảo:

| Mức | Phản hồi triage | Kế hoạch xử lý | Escalation |
|---|---|---|---|
| S1 Critical | Ngay trong phiên triage | Containment tức thời, fix/recovery ưu tiên cao nhất | Project Director, Process Owner, Security/Finance nếu liên quan |
| S2 High | Trong ngày làm việc | Kế hoạch sửa hoặc workaround có kiểm chứng | Workstream Lead và UAT Lead |
| S3 Medium | Theo lịch triage định kỳ | Fix theo sprint/release đã thống nhất | Process Owner |
| S4 Low | Theo backlog | Gom vào release phù hợp | Product/Process Owner |

SLA cần chỉ rõ giờ làm việc, lịch cutover, người trực và thời điểm escalation. Lỗi phát hiện sát mốc go-live có thể cần triage ngay dù mức severity không đổi.

## 19. Theo dõi sau go-live và đóng residual risk

Nếu dự án được phê duyệt go-live với workaround hoặc residual risk:
- Tạo ticket/record theo dõi có liên kết decision ID.
- Thiết lập dashboard hoặc báo cáo giám sát.
- Kiểm tra tần suất theo mức rủi ro.
- Theo dõi số lượng giao dịch chịu ảnh hưởng.
- Định nghĩa threshold và trigger.
- Có owner trực và escalation path.
- Thực hiện fix, retest và regression.
- Thu hồi workaround khi bản sửa được nghiệm thu.
- Xác nhận không còn dữ liệu tạm cần reconcile.
- Cập nhật risk rating và decision.
- Đóng risk bằng evidence và approval.

Không để workaround tồn tại vô thời hạn. Nếu hết hạn mà chưa có bản sửa, phải xin gia hạn trước khi hết hiệu lực, đánh giá lại rủi ro và phê duyệt theo đúng thẩm quyền.

## 20. Bộ test case cho defect triage và nghiệm thu

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| UAT-DEF-01 | Lỗi làm sai GL balance trọng yếu | Blocker, No-Go đến khi reconcile |
| UAT-DEF-02 | User trái quyền duyệt payment | Security blocker, deny và audit |
| UAT-DEF-03 | Interface timeout, không rõ đã post | Unknown; không retry mù |
| UAT-DEF-04 | Duplicate bank debit | Blocker, containment và reconcile |
| UAT-DEF-05 | Báo cáo phụ lỗi nhưng báo cáo chuẩn thay thế được | Workaround được test và phê duyệt |
| UAT-DEF-06 | Nhãn giao diện sai nhưng không gây hiểu nhầm | Residual risk/low defect theo policy |
| UAT-DEF-07 | Workaround không có maker-checker | Không chấp nhận workaround |
| UAT-DEF-08 | Workaround có log nhưng chưa đối chiếu downstream | Chưa đủ điều kiện chấp nhận |
| UAT-DEF-09 | Fix đã deploy nhưng retest fail | Reopen |
| UAT-DEF-10 | Retest pass nhưng regression làm hỏng luồng khác | Chưa đóng, xử lý regression defect |
| UAT-DEF-11 | Defect thực chất là yêu cầu ngoài baseline | Change request và impact assessment |
| UAT-DEF-12 | Test data sai precondition | Test invalid, sửa fixture và chạy lại |
| UAT-DEF-13 | Risk owner không có thẩm quyền chấp nhận | Escalate đúng cấp |
| UAT-DEF-14 | Residual risk hết hạn chưa xử lý | Reassess, escalate và quyết định lại |
| UAT-DEF-15 | Blocker được đề nghị đổi nhãn thành known issue | Triage lại theo tác động, không đổi nhãn để bỏ chặn |
| UAT-DEF-16 | Leaver còn active ở ERP | Security blocker theo SLA |
| UAT-DEF-17 | Workaround tạo giao dịch ngoài ERP không có audit | Reject workaround |
| UAT-DEF-18 | UAT critical case chưa chạy | Exit criteria chưa đạt |
| UAT-DEF-19 | Một defect có nhiều pháp nhân chịu ảnh hưởng | Đánh giá scope từng entity và regression |
| UAT-DEF-20 | Conditional Go được đề xuất | Có điều kiện, owner, expiry, trigger và approval |

### 20.1. Tiêu chí pass/fail

- Mọi finding có ID, test case, actual/expected và evidence.
- Defect/change/data/training/environment issue được phân loại đúng.
- Severity và priority có rationale.
- Blocker được đánh dấu theo tiêu chí đã duyệt.
- Workaround có bằng chứng retest, control và approver.
- Residual risk có owner, expiry, mitigation và risk acceptance.
- Fix được retest và regression.
- Không đóng defect khi test gốc hoặc regression fail.
- Go/no-go có decision log.
- Các điều kiện conditional go được theo dõi và có trigger.
- Không còn blocker critical chưa có disposition hợp lệ.
- Sign-off đúng vai trò và đúng phạm vi.

## 21. Checklist nghiệm thu xử lý defect, workaround và residual risk

- [ ] UAT exit criteria được phê duyệt trước khi test.
- [ ] Defect log có ID, steps, expected/actual, environment và evidence.
- [ ] Phân biệt defect với change request và lỗi test data/training.
- [ ] Severity, priority và blocker status được đánh giá riêng.
- [ ] Ảnh hưởng tài chính, vận hành, dữ liệu, bảo mật và tuân thủ đã được xem xét.
- [ ] Quy trình critical và dependency liên phòng ban đã được đánh giá.
- [ ] Workaround không bỏ qua SoD, authorization, audit hoặc validation.
- [ ] Workaround đã được chạy thử với dữ liệu đại diện và volume phù hợp.
- [ ] Có maker-checker, owner, SLA và evidence cho thao tác thủ công.
- [ ] Có control bù và cách đối soát sau workaround.
- [ ] Residual risk có statement, likelihood/impact và mitigation.
- [ ] Risk owner và approver đúng thẩm quyền.
- [ ] Risk có expiry/review date và trigger.
- [ ] Fix có build/config version và retest evidence.
- [ ] Regression bao phủ các luồng phụ thuộc.
- [ ] Defect chỉ đóng sau khi retest/regression pass.
- [ ] Deferred defect được liên kết risk register và decision log.
- [ ] Go/No-Go/Conditional Go có lý do và điều kiện rõ.
- [ ] Migration, AP/AR, inventory, GL và bank reconciliation đạt tolerance.
- [ ] Security, SoD, audit, support, monitoring và rollback readiness đạt.
- [ ] Các Process Owner và Business Sponsor ký đúng phạm vi.
- [ ] Residual risk sau go-live có dashboard, owner và escalation.
- [ ] Workaround được thu hồi khi bản sửa đã được nghiệm thu.
- [ ] Không còn blocker hoặc rủi ro vượt policy chưa được xử lý.

**Ghi nhớ:** UAT không chỉ đếm số lỗi đã sửa. Đội dự án phải chứng minh lỗi nào chặn quy trình, lỗi nào có thể xử lý bằng phương án tạm an toàn và rủi ro nào còn tồn tại sau kiểm soát. Workaround cần được kiểm thử và giữ nguyên quyền, audit, đối soát; residual risk cần owner, hạn và quyết định đúng thẩm quyền. Go-live chỉ được đề xuất khi các điều kiện trọng yếu đạt, các ngoại lệ có disposition hợp lệ và người chịu trách nhiệm đã ký trên bằng chứng cụ thể.
