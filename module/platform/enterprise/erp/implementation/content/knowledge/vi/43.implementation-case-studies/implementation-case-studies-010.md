# Lập biên bản nghiệm thu ERP với ngoại lệ còn mở, người chấp thuận rủi ro và điều kiện bàn giao

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt nghiệm thu deliverable, chấp thuận rủi ro còn lại, xác nhận sẵn sàng vận hành và đóng dự án.
2. Xác định phạm vi, tiêu chí, bằng chứng và thẩm quyền ký cho từng hạng mục nghiệm thu ERP.
3. Phân loại ngoại lệ còn mở thành defect, risk, issue, backlog, known error, deferred scope hoặc điều kiện bàn giao.
4. Đánh giá ngoại lệ nào có thể được chấp thuận có điều kiện và ngoại lệ nào phải chặn nghiệm thu.
5. Phân biệt người sở hữu rủi ro, người thực hiện hành động khắc phục, người chấp thuận rủi ro và người ký nghiệm thu.
6. Ghi nhận rủi ro vốn có, kiểm soát hiện tại, rủi ro còn lại, mức chấp nhận và thời hạn hiệu lực.
7. Lập biên bản có quyết định rõ ràng, điều kiện, người chịu trách nhiệm, hạn hoàn thành và bằng chứng.
8. Xác định tiêu chí bàn giao từ đội dự án/SI sang đội vận hành, hỗ trợ và chủ quy trình.
9. Kiểm soát open defect, dữ liệu, tích hợp, phân quyền, tài liệu, đào tạo, hợp đồng và hỗ trợ sau go-live.
10. Thiết lập cơ chế theo dõi, escalation và thu hồi chấp thuận khi điều kiện không còn đúng.
11. Viết biên bản nghiệm thu và sổ ngoại lệ có thể kiểm tra, truy vết và sử dụng trong kiểm toán.
12. Xử lý tình huống nghiệm thu ERP khi một số ngoại lệ còn mở nhưng vẫn cần quyết định bàn giao có kiểm soát.

Bài thuộc chương **Tình huống tổng hợp** của **ERP_IMPLEMENTATION**. Module bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Trong dự án ERP, hiếm khi mọi ticket và tài liệu đều đóng cùng một thời điểm. Tuy nhiên, việc còn ngoại lệ không có nghĩa dự án luôn phải dừng nghiệm thu; cũng không có nghĩa mọi ngoại lệ đều có thể được chấp nhận. Biên bản phải cho biết deliverable nào đã đạt, ngoại lệ nào còn tồn tại, rủi ro còn lại là gì, ai có thẩm quyền chấp thuận, kiểm soát nào đang bảo vệ doanh nghiệp và điều kiện nào phải hoàn thành trước hoặc sau bàn giao. Việc ký nghiệm thu không được dùng để xóa trách nhiệm sửa lỗi hoặc chuyển rủi ro sang đội vận hành mà không có sự đồng ý.

## 1. Mục đích của biên bản nghiệm thu ERP

Biên bản nghiệm thu là hồ sơ chính thức ghi nhận kết quả đánh giá một deliverable, giai đoạn hoặc phạm vi dự án theo tiêu chí đã thống nhất. Nó tạo bằng chứng về:
- Phạm vi được nghiệm thu.
- Tiêu chí đã kiểm tra.
- Kết quả thực tế.
- Ngoại lệ chưa đóng.
- Rủi ro được chấp thuận hoặc chưa được chấp thuận.
- Điều kiện và cam kết còn lại.
- Người có thẩm quyền ra quyết định.
- Trách nhiệm sau khi ký.
- Thời điểm và điều kiện bàn giao.

Biên bản có thể áp dụng cho thiết kế, cấu hình, migration, SIT, UAT, cutover, go-live, tài liệu, đào tạo, dịch vụ của SI/vendor hoặc toàn bộ dự án. Mỗi loại nghiệm thu cần tiêu chí và người ký phù hợp.

### 1.1. Vì sao cần ghi rõ ngoại lệ còn mở?

Nếu biên bản chỉ ghi “đã nghiệm thu” mà không liệt kê ngoại lệ:
- Đội vận hành có thể không biết defect nào còn tồn tại.
- Nhà cung cấp có thể hiểu nghĩa vụ sửa lỗi đã kết thúc.
- Process owner có thể nghĩ một quy trình đã hoàn tất trong khi vẫn còn bước thủ công.
- Rủi ro dữ liệu hoặc phân quyền có thể bị che khuất.
- Không rõ ai theo dõi và ai có quyền chấp nhận phần còn lại.
- Dự án sau có thể không truy lại được nguyên nhân và quyết định.

Một ngoại lệ chỉ được xem là quản lý được khi có mã tham chiếu, mô tả, tác động, owner, cách xử lý, hạn và trạng thái rõ ràng.

### 1.2. Biên bản không thay thế bằng chứng

Một chữ ký không tự chứng minh hệ thống đúng. Biên bản phải tham chiếu đến:
- Test execution và UAT evidence.
- Reconciliation report.
- Defect/issue register.
- Security/access review.
- Interface and batch monitoring.
- Cutover and recovery evidence.
- Tài liệu cấu hình và kiến trúc.
- Runbook, support model và training record.
- Hợp đồng, SOW, SLA và deliverable acceptance.

Bằng chứng chi tiết có thể nằm trong kho dự án; biên bản phải chỉ rõ mã, phiên bản, đường dẫn hoặc định danh để người đọc tìm lại được.

## 2. Phân biệt bốn quyết định thường bị gộp

Không gộp tất cả thành một chữ ký “nghiệm thu ERP”. Tối thiểu cần phân biệt bốn quyết định.

| Quyết định | Câu hỏi cần trả lời | Người có thẩm quyền điển hình |
|---|---|---|
| Deliverable acceptance | Sản phẩm/dịch vụ có đáp ứng phạm vi và tiêu chí đã ký không? | Người nhận deliverable theo hợp đồng/governance |
| Residual risk acceptance | Doanh nghiệp có chấp nhận rủi ro còn lại trong giới hạn được phép không? | Risk owner hoặc cấp được ủy quyền |
| Operational handover acceptance | Đội vận hành có nhận đủ tài liệu, quyền, công cụ và trách nhiệm để hỗ trợ không? | Service/Operations Owner |
| Project closure approval | Các nghĩa vụ dự án, hợp đồng, tài chính và trách nhiệm còn mở đã được xử lý hoặc chuyển giao chưa? | Sponsor/Steering Committee/Project Authority |

### 2.1. Deliverable acceptance

Ví dụ:
- Bộ cấu hình tài chính đã được kiểm tra theo tiêu chí.
- Interface ngân hàng đã hoàn thành test theo phạm vi.
- Data migration đã đối soát theo khóa và số dư.
- UAT có kết quả và chữ ký process owner.
- Runbook và tài liệu kiến trúc đã bàn giao.

Người ký xác nhận deliverable đạt hoặc nêu rõ điều kiện/ngoại lệ. Không nên yêu cầu đội vận hành nhận rủi ro thay cho business owner.

### 2.2. Residual risk acceptance

Một rủi ro có thể còn lại sau khi đã triển khai biện pháp kiểm soát. Người chấp thuận phải hiểu:
- Điều gì có thể xảy ra.
- Khả năng và tác động.
- Kiểm soát hiện tại.
- Mức rủi ro còn lại.
- Thời gian chấp nhận.
- Hành động tiếp theo.
- Điều kiện khiến chấp thuận hết hiệu lực.

Người thực hiện sửa lỗi không tự động là người có quyền chấp thuận rủi ro. SI/vendor cũng không thể thay doanh nghiệp chấp nhận rủi ro vận hành hoặc tuân thủ của doanh nghiệp.

### 2.3. Operational handover acceptance

Đội vận hành xác nhận họ đã nhận:
- Phạm vi dịch vụ và kiến trúc.
- Runbook và SOP.
- Monitoring/alert và quyền truy cập.
- Danh sách known error, workaround và open defect.
- Lịch batch, interface và dependency.
- Backup/restore và escalation path.
- Contact của vendor/SI.
- SLA, warranty và support entitlement.
- Training và knowledge transfer.
- Backlog với owner và due date.

Đội vận hành có quyền từ chối nhận bàn giao nếu không đủ khả năng hỗ trợ an toàn. Việc nhận tài liệu không đồng nghĩa đã có năng lực vận hành; cần có bằng chứng walkthrough hoặc thực hành.

### 2.4. Project closure approval

Dự án có thể đóng trong khi một số hành động cải tiến dài hạn vẫn mở, nếu các hành động đó đã được chuyển cho đơn vị nhận trách nhiệm và có phê duyệt. Tuy nhiên, không được dùng project closure để xóa nghĩa vụ hợp đồng, defect thuộc warranty hoặc rủi ro chưa có owner.

## 3. Xác định phạm vi và tiêu chí nghiệm thu

### 3.1. Xác định chính xác đối tượng nghiệm thu

Biên bản phải chỉ rõ:
- Tên dự án và mã dự án.
- Pháp nhân/đơn vị áp dụng.
- Module và quy trình.
- Site, warehouse, sales/purchasing organization nếu liên quan.
- Môi trường và phiên bản release.
- Deliverable hoặc giai đoạn.
- Phạm vi có trong hợp đồng/SOW.
- Phần loại trừ hoặc deferred scope.
- Ngày bắt đầu và ngày kết thúc đánh giá.
- Baseline/phiên bản tiêu chí được dùng.

Không dùng câu “nghiệm thu hệ thống ERP” nếu thực tế chỉ nghiệm thu một module hoặc một pháp nhân.

### 3.2. Tiêu chí phải đo được

Ví dụ tiêu chí:
- 100% khoản mở trong population được đối chiếu theo source key, target key, business partner, chứng từ, currency, due date và amount.
- Trial balance cân và GL control account khớp subledger theo cutoff.
- Không có quyền tự duyệt giao dịch trái SoD trong các role trọng yếu.
- Message payment có trạng thái nghiệp vụ xác định và không có giao dịch duplicate.
- Tất cả scenario UAT Critical/High đã đạt hoặc có disposition được phê duyệt.
- Batch migration có record count input/success/reject và run ID truy vết được.
- Runbook có thể thực hiện qua walkthrough và recovery rehearsal.
- Operations có quyền và contact để mở incident với vendor.

Ngưỡng 100%, tolerance và mức độ nghiêm trọng phải được xác định trong governance/contract của dự án; không áp một con số chung cho mọi hệ thống.

### 3.3. Traceability từ requirement đến acceptance

Mỗi tiêu chí nên nối được:
- Requirement hoặc business objective.
- Thiết kế/configuration.
- Test case/scenario.
- Test result.
- Defect/exception nếu có.
- Evidence.
- Người xác nhận.
- Quyết định nghiệm thu.

Nếu requirement thay đổi, cần dùng baseline được phê duyệt mới nhất và giữ lịch sử thay đổi. Không so kết quả với một phiên bản tiêu chí đã bị thay thế mà không giải thích.

### 3.4. Phân biệt “đạt”, “đạt có điều kiện” và “chưa đạt”

| Kết quả | Ý nghĩa | Cách ghi |
|---|---|---|
| Accepted | Tiêu chí bắt buộc đạt, bằng chứng đầy đủ | Nghiệm thu |
| Accepted with conditions | Deliverable dùng được trong phạm vi cho phép, ngoại lệ còn lại có kiểm soát và được chấp thuận đúng thẩm quyền | Nghiệm thu có điều kiện |
| Partially accepted | Chỉ một phần phạm vi đạt; phần còn lại được tách rõ | Nghiệm thu một phần |
| Rejected/Not accepted | Tiêu chí bắt buộc không đạt hoặc thiếu bằng chứng trọng yếu | Từ chối nghiệm thu |
| Deferred | Chưa đánh giá hoặc chưa đến thời điểm nghiệm thu | Hoãn đánh giá |

Không dùng “Accepted with conditions” để né một tiêu chí bắt buộc không đạt. Nếu ngoại lệ ảnh hưởng tính toàn vẹn dữ liệu, bảo mật, quyền, kiểm soát tài chính hoặc nghĩa vụ pháp lý, phải áp dụng gate bắt buộc của doanh nghiệp.

## 4. Phân loại ngoại lệ còn mở

Không phải mọi dòng trong issue tracker đều là cùng một loại. Phân loại đúng giúp chọn người quyết định và cách theo dõi.

| Loại | Định nghĩa | Ví dụ ERP |
|---|---|---|
| Defect | Hệ thống khác requirement/design đã duyệt | Posting sai tài khoản |
| Incident | Dịch vụ đang gián đoạn hoặc suy giảm | Không tạo được GR |
| Issue | Vấn đề hiện hữu cần giải quyết | Thiếu owner cho data domain |
| Risk | Sự kiện chưa chắc xảy ra nhưng có thể gây tác động | Vendor support thiếu chuyên gia trực |
| Known error | Nguyên nhân đã biết, có workaround hoặc kế hoạch sửa | Báo cáo chậm do truy vấn chưa tối ưu |
| Open item | Giao dịch chưa hoàn tất nhưng có trạng thái nghiệp vụ | Invoice chưa đến hạn thanh toán |
| Deferred scope | Phần việc được hoãn theo quyết định chính thức | Report bổ sung ở phase 2 |
| Change request | Yêu cầu thay đổi so với baseline | Thêm workflow approval |
| Handover action | Công việc cần hoàn thành để vận hành nhận trách nhiệm | Bổ sung lịch restore test |
| Documentation gap | Tài liệu thiếu hoặc chưa xác nhận | Interface mapping chưa bàn giao |

Một incident có thể phát sinh từ defect; một risk có thể trở thành issue; một open item có thể hợp lệ theo quy trình. Không ghi tất cả thành “minor issue” vì như vậy làm mất ý nghĩa.

### 4.1. Mỗi ngoại lệ cần một mã duy nhất

Mã ngoại lệ nên liên kết với:
- Defect/incident ID.
- Requirement hoặc deliverable.
- Test case.
- Module/process.
- Evidence.
- Vendor ticket nếu có.
- Change request nếu cần.
- Risk record nếu có residual risk.
- Action/handover owner.

Không sao chép mô tả bằng tay vào nhiều nơi mà không có ID tham chiếu, vì trạng thái dễ lệch nhau.

### 4.2. Trạng thái ngoại lệ

Có thể dùng:
- Open – chưa có phương án.
- Analyzed – đã xác định tác động/nguyên nhân.
- Mitigating – kiểm soát tạm thời đang thực hiện.
- Accepted – được chấp thuận trong giới hạn.
- In progress – đang khắc phục.
- Pending verification – đã sửa, chờ kiểm tra.
- Closed – bằng chứng xác nhận hoàn tất.
- Deferred – hoãn theo quyết định có thẩm quyền.
- Rejected – không được chấp nhận.
- Escalated – vượt thẩm quyền hoặc SLA.

“Accepted” không đồng nghĩa “Closed”. Một ngoại lệ có thể được chấp thuận tạm thời nhưng vẫn phải mở đến khi hành động khắc phục hoàn thành.

## 5. Ngoại lệ nào có thể được chấp thuận có điều kiện?

Một ngoại lệ chỉ có thể xem xét chấp thuận có điều kiện khi:
- Tác động đã được hiểu và định lượng đủ.
- Không vi phạm điều kiện bắt buộc về luật, quy định, hợp đồng hoặc policy.
- Không làm mất tính toàn vẹn dữ liệu trọng yếu.
- Không tạo lỗ hổng bảo mật hoặc quyền không được phép.
- Có kiểm soát bù trừ đủ hiệu lực.
- Có owner và người kiểm tra độc lập.
- Có hạn xử lý và tiêu chí đóng.
- Có phương án quay lui/khắc phục nếu kiểm soát thất bại.
- Người có thẩm quyền hiểu và chấp nhận rủi ro còn lại.

### 5.1. Ví dụ có thể cân nhắc

- Một báo cáo quản trị phụ có định dạng chưa đúng, trong khi số liệu nguồn và báo cáo pháp định đã được xác minh; có báo cáo thay thế được kiểm soát.
- Một tài liệu hướng dẫn bổ sung còn thiếu ảnh minh họa nhưng SOP cốt lõi đã đầy đủ và người dùng đã được đào tạo.
- Một dashboard phi trọng yếu chưa tối ưu hiệu năng, có báo cáo thay thế và không ảnh hưởng posting.
- Một chức năng tiện ích phase 2 được hoãn, đã loại khỏi scope nghiệm thu hiện tại theo change/steering decision.
- Một open item thương mại chưa đến hạn thanh toán, có chứng từ, owner và lịch xử lý hợp lệ.

Các ví dụ này chỉ có thể được chấp thuận sau khi xác minh điều kiện cụ thể và policy áp dụng.

### 5.2. Ví dụ không được “ký cho qua”

Thông thường phải chặn nghiệm thu hoặc kích hoạt quy trình phê duyệt cấp cao bắt buộc nếu:
- Số dư hoặc dữ liệu migration không đối soát được.
- Open item bị gán sai đối tác, currency, due date hoặc legal entity.
- Có khả năng duplicate payment, shipment hoặc invoice chưa được kiểm soát.
- Role cho phép maker tự approve trái SoD.
- Có truy cập trái phép hoặc lộ dữ liệu nhạy cảm.
- Backup/restore không chứng minh được khả năng phục hồi tối thiểu.
- Quy trình trọng yếu không có owner hoặc không có cách xử lý an toàn.
- Giao dịch ở trạng thái Unknown có thể gây side effect tài chính.
- Thiếu bằng chứng nghiệm thu bắt buộc.
- Vi phạm yêu cầu pháp lý, quy định hoặc điều khoản hợp đồng không thể miễn trừ.

Quy tắc cụ thể phụ thuộc ngành, pháp nhân và governance. Người ký không được tự miễn trừ nghĩa vụ mà họ không có quyền miễn trừ.

### 5.3. Phân biệt ngoại lệ có điều kiện với deferred scope

- **Accepted with conditions:** deliverable thuộc phạm vi đã đánh giá và có thể sử dụng trong giới hạn đã nêu, nhưng còn điều kiện cần hoàn thành.
- **Deferred scope:** một phần phạm vi được hoãn chính thức và không được coi là đã nghiệm thu.
- **Rejected:** tiêu chí bắt buộc không đạt.
- **Not assessed:** chưa có đủ bằng chứng hoặc chưa thực hiện đánh giá.

Không chuyển một defect trong scope thành deferred scope chỉ bằng cách đổi tên. Cần change request và phê duyệt scope theo governance.

## 6. Đánh giá và ghi nhận rủi ro còn lại

### 6.1. Tách issue, risk và residual risk

- **Issue:** vấn đề đã xảy ra.
- **Risk:** sự kiện chưa chắc xảy ra trong tương lai.
- **Residual risk:** phần rủi ro còn lại sau khi áp dụng kiểm soát.
- **Risk acceptance:** quyết định có chủ đích của người có thẩm quyền cho phép tiếp tục trong giới hạn đã định.

Ví dụ, báo cáo aging chậm là issue/defect hiện hữu. Rủi ro là nhân viên có thể dùng số liệu trễ để ra quyết định thu hồi nợ không phù hợp. Nếu có báo cáo chuẩn khác, kiểm soát bù trừ và thời hạn khắc phục, doanh nghiệp có thể xem xét chấp nhận residual risk trong một khoảng thời gian.

### 6.2. Mô tả rủi ro theo nguyên nhân – sự kiện – hậu quả

Dùng cấu trúc:
- Do nguyên nhân/điều kiện nào,
- Có thể xảy ra sự kiện gì,
- Dẫn đến hậu quả nào.

Ví dụ:
“Do dashboard tồn kho theo lot chưa cập nhật trong vòng 15 phút sau movement, người điều phối có thể dùng trạng thái tồn cũ để phân bổ đơn, dẫn đến hứa giao hàng vượt lượng khả dụng.”

Cách mô tả này tốt hơn “rủi ro báo cáo tồn kho” vì xác định được sự kiện và tác động.

### 6.3. Đánh giá rủi ro vốn có và rủi ro còn lại

Ghi tối thiểu:
- Likelihood.
- Impact.
- Inherent risk trước kiểm soát.
- Control hiện tại.
- Control owner.
- Bằng chứng control đã hoạt động.
- Residual likelihood/impact.
- Residual risk rating.
- Risk appetite/threshold.
- Decision và approver.

Thang điểm 1–5 hoặc ma trận màu chỉ là công cụ hỗ trợ. Phải dùng phương pháp đánh giá rủi ro đã được tổ chức phê duyệt; không tự tạo ngưỡng chấp nhận cho dự án.

### 6.4. Kiểm soát bù trừ phải vận hành được

Một kiểm soát bù trừ cần mô tả:
- Ai thực hiện.
- Ai review.
- Dữ liệu/đầu vào.
- Tần suất.
- Cách phát hiện sai lệch.
- Bằng chứng.
- Cách escalation.
- Cách dừng quy trình nếu kiểm soát thất bại.

Ví dụ dashboard chậm:
- Finance Controller tải báo cáo tồn kho chuẩn trực tiếp từ ERP mỗi ngày.
- Warehouse Manager xác nhận các lot có trạng thái quality hold.
- Planner không dùng dashboard chậm để hứa lịch giao.
- Mỗi lần đối chiếu được lưu timestamp và reviewer.
- Nếu báo cáo chuẩn cũng lỗi, dừng xác nhận lịch giao và escalation.

Một câu “người dùng chú ý kiểm tra” không phải kiểm soát bù trừ đủ mạnh.

## 7. Ai có quyền chấp thuận rủi ro?

### 7.1. Phân biệt các vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Risk owner | Chịu trách nhiệm quản lý rủi ro trong lĩnh vực của mình |
| Action owner | Thực hiện hành động giảm thiểu/khắc phục |
| Control owner | Vận hành và chứng minh kiểm soát |
| Risk acceptor | Có thẩm quyền chấp nhận residual risk trong giới hạn được ủy quyền |
| Process owner | Chịu trách nhiệm quy trình và kết quả nghiệp vụ |
| Deliverable acceptor | Xác nhận deliverable đạt tiêu chí |
| Service/Operations owner | Nhận trách nhiệm vận hành và hỗ trợ |
| Project manager | Điều phối, tổng hợp và theo dõi; không mặc nhiên có quyền chấp nhận mọi rủi ro |
| SI/vendor | Cung cấp bằng chứng, sửa lỗi theo cam kết; không thay doanh nghiệp chấp nhận rủi ro nội bộ |

Một người có thể giữ nhiều vai trò nếu governance cho phép, nhưng không nên tự phê duyệt rủi ro do chính mình tạo ra hoặc tự xác nhận kiểm soát mà mình là người duy nhất vận hành.

### 7.2. Chọn đúng cấp thẩm quyền

Cấp chấp thuận phụ thuộc:
- Loại rủi ro.
- Mức độ và phạm vi tác động.
- Risk appetite.
- Quyền được ủy quyền.
- Quy định và policy.
- Điều khoản hợp đồng.
- Pháp nhân chịu rủi ro.

Ví dụ:
- Rủi ro quy trình mua hàng có thể thuộc Head of Procurement hoặc process owner theo hạn mức.
- Rủi ro báo cáo tài chính có thể cần Finance Controller/CFO.
- Rủi ro an ninh thông tin cần Security/Risk authority.
- Rủi ro vận hành dịch vụ cần Service Owner.
- Rủi ro vượt appetite hoặc ảnh hưởng nhiều pháp nhân cần Steering Committee/Executive Risk Authority.

Đây là ví dụ về phân công thường gặp, không phải sơ đồ ủy quyền bắt buộc cho mọi doanh nghiệp.

### 7.3. Người chấp thuận phải nhận đủ thông tin

Trước khi ký, risk acceptor cần biết:
- Rủi ro và nguyên nhân.
- Hậu quả có thể xảy ra.
- Mức độ và phạm vi.
- Kiểm soát hiện tại.
- Rủi ro còn lại.
- Các phương án thay thế.
- Chi phí/ảnh hưởng nếu không chấp thuận.
- Hạn hiệu lực.
- Owner, deadline và trigger escalation.

Không chấp nhận rủi ro bằng câu “đã trao đổi trong cuộc họp”. Phải có quyết định ghi nhận.

### 7.4. Không dùng chữ ký nghiệm thu để miễn trừ nghĩa vụ

- Người ký deliverable xác nhận phạm vi đã nghiệm thu.
- Risk acceptor chấp nhận residual risk thuộc thẩm quyền.
- Vendor/SI vẫn chịu nghĩa vụ warranty/defect theo hợp đồng.
- Operations owner nhận trách nhiệm hỗ trợ sau bàn giao.
- Project manager theo dõi action và closure.

Nếu hợp đồng có quy định acceptance ảnh hưởng thanh toán, warranty hoặc liability, phải tuân theo điều khoản và quy trình pháp lý/thương mại được phê duyệt. Biên bản không tự thay đổi hợp đồng.

## 8. Cấu trúc sổ ngoại lệ và risk acceptance register

### 8.1. Trường bắt buộc cho mỗi ngoại lệ

| Trường | Nội dung |
|---|---|
| Exception ID | Mã duy nhất |
| Type | Defect, risk, issue, open item, deferred scope… |
| Requirement/deliverable | Phạm vi bị ảnh hưởng |
| Description | Mô tả cụ thể |
| Expected vs actual | Kết quả mong đợi và thực tế |
| Evidence | Test/log/reconciliation/ticket |
| Severity/priority | Mức độ theo phương pháp đã duyệt |
| Business impact | Tài chính, vận hành, khách hàng, kiểm soát |
| Workaround/control | Biện pháp hiện tại |
| Residual risk | Rủi ro còn lại |
| Risk owner | Người quản lý |
| Action owner | Người khắc phục |
| Risk acceptor | Người có thẩm quyền chấp thuận |
| Decision | Accept/Reject/Defer/Remediate |
| Conditions | Điều kiện phải duy trì |
| Due date/expiry | Hạn sửa và ngày hết hiệu lực |
| Review trigger | Sự kiện buộc đánh giá lại |
| Closure evidence | Bằng chứng đóng |
| Handover owner | Người nhận theo dõi sau dự án |

### 8.2. Không nhập nhiều ngoại lệ vào một dòng

Nếu một ticket có ba tác động độc lập, cần tách thành các exception ID hoặc liên kết các risk record riêng. Ví dụ:
- Báo cáo chậm.
- Thiếu role access review.
- Interface retry không có duplicate protection.

Ba vấn đề này có thể có risk owner và quyền chấp thuận khác nhau. Gộp lại khiến người ký không biết họ đang chấp nhận điều gì.

### 8.3. Theo dõi thay đổi trạng thái

Mỗi lần thay đổi cần lưu:
- Trạng thái trước/sau.
- Người cập nhật.
- Thời điểm.
- Lý do.
- Bằng chứng.
- Người phê duyệt nếu cần.

Không ghi đè lịch sử quyết định cũ. Nếu rủi ro tăng hoặc điều kiện không còn đúng, tạo review/decision mới và thu hồi chấp thuận trước đó khi cần.

## 9. Biên bản nghiệm thu cần có những phần nào?

### 9.1. Thông tin chung

- Tên dự án/mã dự án.
- Deliverable/giai đoạn.
- Pháp nhân và phạm vi.
- Phiên bản tài liệu/configuration/release.
- Thời gian nghiệm thu.
- Địa điểm/hình thức họp.
- Thành phần tham dự.
- Chủ trì và thư ký.
- Cơ sở nghiệm thu: hợp đồng, SOW, requirement, acceptance criteria, change request.

### 9.2. Kết quả theo tiêu chí

| ID | Tiêu chí | Expected | Actual | Evidence | Kết quả |
|---|---|---|---|---|---|
| AC-01 | AR reconciliation | Khớp theo BP/document | Khớp | REC-AR-01 | Pass |
| AC-02 | Role/SoD | Không self-approval | Chưa đạt | SEC-TEST-04 | Fail |
| AC-03 | Payment integration | Có trạng thái bank rõ | Đạt | BANK-UAT-08 | Pass |
| AC-04 | Operations runbook | Walkthrough đạt | Đạt | OPS-DRILL-02 | Pass |

Không chỉ ghi Pass/Fail; phải có evidence reference và phạm vi mẫu.

### 9.3. Ngoại lệ còn mở

Mỗi exception cần:
- ID.
- Mô tả.
- Tác động.
- Phân loại.
- Trạng thái.
- Kiểm soát bù trừ.
- Risk owner.
- Action owner.
- Risk acceptor.
- Hạn xử lý.
- Điều kiện đóng.
- Handover owner.

### 9.4. Quyết định

Chọn rõ:
- Accepted.
- Accepted with conditions.
- Partially accepted.
- Rejected.
- Deferred.

Ghi phạm vi quyết định và những phần không được nghiệm thu. Không dùng một lựa chọn chung cho toàn dự án nếu mỗi deliverable có trạng thái khác nhau.

### 9.5. Điều kiện và nghĩa vụ còn lại

Ghi:
- Điều kiện tiên quyết trước khi mở rộng sử dụng.
- Hành động sau bàn giao.
- Hạn và owner.
- SLA/response expectation.
- Warranty/defect correction.
- Cơ chế escalation.
- Rà soát risk acceptance.
- Bằng chứng cần nộp.
- Hậu quả nếu quá hạn hoặc kiểm soát thất bại.

### 9.6. Chữ ký và ý kiến khác biệt

Ghi họ tên, chức danh, vai trò ký và quyết định:
- Deliverable acceptor.
- Process owner.
- Risk acceptor.
- Service/Operations owner.
- Project authority/sponsor.
- Vendor/SI representative nếu cần xác nhận deliverable hoặc nghĩa vụ.

Nếu một bên không đồng ý, ghi ý kiến và lý do. Không ghi người đó “đồng ý” khi họ chỉ tham dự họp. Không dùng chữ ký attendance làm chữ ký acceptance.

## 10. Điều kiện bàn giao sang vận hành

### 10.1. Service readiness

Trước khi Operations nhận dịch vụ, cần xác nhận:
- Service scope và service owner.
- Kiến trúc ứng dụng, database, network và integration.
- Environment/release/configuration baseline.
- Monitoring, alert và dashboard.
- Batch/job schedule.
- Interface inventory và endpoint owner.
- Support contact và escalation path.
- Incident/problem/change process.
- SLA, service hours và severity matrix.
- Vendor support entitlement.
- Backup, restore, DR và recovery runbook.
- Capacity/performance baseline.
- Access model và privileged account process.

### 10.2. Process readiness

- SOP/work instruction được process owner duyệt.
- RACI và handoff rõ.
- Quy trình ngoại lệ có hướng dẫn.
- Business calendar và cutoff.
- Các bước manual workaround được kiểm soát.
- Transaction register/backlog có owner.
- Reporting và reconciliation calendar.
- Close/period-end responsibilities.
- Master data ownership.
- User training và super-user network.

### 10.3. Data readiness

- Opening balance và open item đã đối soát.
- Mapping/data dictionary được bàn giao.
- Data quality rule và ownership rõ.
- Reject/quarantine có disposition.
- Archive/retention policy.
- Backup/restore evidence.
- Quy trình sửa dữ liệu có approval và audit.
- Report source/refresh/cutoff rõ.

### 10.4. Security readiness

- User/role được rà soát.
- SoD và privileged access được xác minh.
- Service account owner.
- Credential/secret chuyển giao an toàn.
- Break-glass process.
- Audit log và retention.
- Access review cadence.
- Incident security contact.

### 10.5. Support readiness

- L1/L2/L3 và vendor path.
- Knowledge base và known error.
- Runbook đã walkthrough/thực hành.
- Ticket category và priority.
- On-call roster.
- Warranty window.
- Support response/resolution expectation.
- Open defect và workaround.
- Escalation nếu vendor không phản hồi.
- Cách xác định giao dịch Unknown trước retry.

Không chỉ bàn giao tài liệu; cần chứng minh đội vận hành biết cách sử dụng tài liệu để xử lý một tình huống đại diện.

## 11. Phân loại điều kiện bàn giao

Có thể chia điều kiện thành ba nhóm.

### 11.1. Gate bắt buộc trước bàn giao

Ví dụ:
- Không có lỗ hổng phân quyền nghiêm trọng.
- Dữ liệu và số dư trọng yếu đã đối soát.
- Backup/restore tối thiểu đã được kiểm tra theo policy.
- Có người nhận trách nhiệm dịch vụ.
- Có quyền truy cập và escalation.
- Không có payment/shipment unknown có nguy cơ tạo side effect.
- Quy trình trọng yếu có thể vận hành an toàn.
- Các nghĩa vụ pháp lý/kiểm soát bắt buộc đạt.

Nếu gate bắt buộc không đạt, không ký bàn giao đầy đủ. Cần escalation tới authority có thẩm quyền và quyết định theo governance; không tự ghi ngoại lệ để vượt gate.

### 11.2. Điều kiện sau bàn giao có kiểm soát

Có thể xem xét:
- Bổ sung tài liệu phụ.
- Tối ưu dashboard không trọng yếu.
- Hoàn thiện knowledge article.
- Cải thiện report format có báo cáo thay thế.
- Đào tạo bổ sung cho nhóm nhỏ khi họ chưa thực hiện tác vụ trọng yếu.
- Tối ưu performance trong giới hạn đã kiểm tra và có monitoring.

Mỗi điều kiện phải có owner, deadline, cách đo và người xác nhận.

### 11.3. Hành động cải tiến dài hạn

Ví dụ:
- Tối ưu process design phase 2.
- Mở rộng analytics.
- Chuẩn hóa master data governance.
- Tự động hóa thêm workflow.
- Cải thiện self-service support.

Những việc này có thể chuyển cho service owner/PMO sau project closure nếu đã được phê duyệt, có nguồn lực và không phải điều kiện bắt buộc để vận hành an toàn.

## 12. Warranty, SLA và nghĩa vụ của SI/vendor

### 12.1. Ghi rõ nghĩa vụ sau nghiệm thu

Biên bản cần tham chiếu:
- Thời gian warranty.
- Phạm vi defect được bảo hành.
- Điều kiện loại trừ.
- Severity và response time.
- Workaround/resolution target nếu có.
- Service hours.
- Support contact.
- Change request process.
- Knowledge transfer.
- Source/configuration artifact ownership.
- Escalation và dispute path.

Không tự giả định thời gian warranty hoặc SLA nếu hợp đồng chưa nêu.

### 12.2. Acceptance không mặc nhiên chấm dứt warranty

Nghiệm thu một deliverable không nhất thiết làm mất quyền yêu cầu sửa defect theo hợp đồng. Cần kiểm tra điều khoản về:
- Provisional/conditional acceptance.
- Final acceptance.
- Defect liability/warranty.
- Payment milestone.
- Latent defect.
- Change request.
- Service commencement.

Biên bản phải ghi rõ acceptance đang kích hoạt điều khoản nào và không được tự tạo cam kết trái hợp đồng.

### 12.3. SI/vendor phải bàn giao bằng chứng

- Configuration workbook.
- Interface specification.
- Mapping/transformation rule.
- Deployment/transport record.
- Test evidence.
- Known error.
- Runbook.
- Architecture/as-built.
- License/subscription detail.
- Support entitlement.
- Credential transfer evidence theo quy trình bảo mật.
- Danh sách open defect và owner.

## 13. Quy trình tổ chức buổi nghiệm thu

### 13.1. Trước cuộc họp

1. Xác định phạm vi và authority.
2. Chốt phiên bản acceptance criteria.
3. Thu evidence và test result.
4. Đối chiếu defect/exception/risk register.
5. Xác nhận open item và risk owner.
6. Gửi pre-read cho người ký.
7. Kiểm tra có gate bắt buộc nào chưa đạt.
8. Chuẩn bị đề xuất quyết định cho từng deliverable.

Không đưa một danh sách ngoại lệ dài vào cuộc họp mà chưa phân loại hoặc chưa có owner. Người ký cần có thời gian đọc tác động và phương án.

### 13.2. Trong cuộc họp

- Xác nhận phạm vi và baseline.
- Review kết quả theo tiêu chí.
- Xem bằng chứng của các tiêu chí trọng yếu.
- Review từng ngoại lệ còn mở.
- Xác định residual risk và kiểm soát bù trừ.
- Xác nhận người có thẩm quyền chấp thuận.
- Xác nhận điều kiện bàn giao.
- Ghi quyết định và ý kiến khác biệt.
- Chốt owner, deadline và ngày review.

### 13.3. Sau cuộc họp

- Hoàn thiện biên bản và xác nhận chữ ký.
- Cập nhật exception/risk/action register theo quyết định.
- Gửi bản được phê duyệt tới các owner.
- Chuyển backlog và bằng chứng cho Operations.
- Theo dõi điều kiện acceptance.
- Escalate nếu quá hạn hoặc control thất bại.
- Chỉ đóng exception khi có evidence và reviewer xác nhận.

## 14. Cơ chế theo dõi ngoại lệ sau khi ký

### 14.1. Review cadence

Tần suất phụ thuộc mức rủi ro:
- Critical/High: theo dõi thường xuyên theo incident/change governance.
- Medium: review hàng tuần hoặc theo lịch dự án.
- Low: review theo milestone hoặc tháng.
- Deferred scope: review theo roadmap và change approval.

Không dùng cùng một cadence cho mọi ngoại lệ.

### 14.2. Trigger đánh giá lại

Risk acceptance phải được xem xét lại khi:
- Tác động thực tế lớn hơn dự kiến.
- Có incident hoặc near miss.
- Kiểm soát bù trừ thất bại.
- Owner rời vị trí hoặc không còn nguồn lực.
- Scope hoặc cấu hình thay đổi.
- Có thay đổi pháp lý/policy.
- Vendor warranty/SLA thay đổi.
- Hết ngày expiry.
- Phát hiện dữ liệu hoặc bằng chứng ban đầu không chính xác.

### 14.3. Hết hiệu lực chấp thuận

Một risk acceptance cần có ngày hết hiệu lực hoặc điều kiện review. Khi hết hạn:
- Không tự động gia hạn.
- Risk owner đánh giá lại.
- Risk acceptor quyết định tiếp tục, giảm thiểu hoặc dừng.
- Ghi phiên bản quyết định mới.
- Cập nhật điều kiện và owner.

### 14.4. Đóng ngoại lệ

Chỉ đóng khi:
- Hành động hoàn thành.
- Retest/reconciliation đạt.
- Evidence được lưu.
- Control owner xác nhận.
- Process owner xác nhận nếu ảnh hưởng nghiệp vụ.
- Risk acceptor được thông báo hoặc chấp thuận đóng khi cần.
- Trạng thái trong register được cập nhật có audit.

## 15. Mẫu biên bản nghiệm thu

Mẫu sau là cấu trúc tham khảo. Tổ chức cần điều chỉnh theo hợp đồng, governance và biểu mẫu nội bộ.

~~~text
BIÊN BẢN NGHIỆM THU ERP

1. THÔNG TIN CHUNG
- Dự án / Project ID:
- Pháp nhân / đơn vị:
- Module / quy trình:
- Deliverable / giai đoạn:
- Phiên bản release / configuration:
- Phạm vi nghiệm thu:
- Phạm vi loại trừ / deferred:
- Ngày đánh giá:
- Cơ sở nghiệm thu: Contract / SOW / Requirement / Change Request:

2. THÀNH PHẦN
- Sponsor / Project Authority:
- Project Manager:
- Process Owner:
- Deliverable Acceptor:
- Risk Owner:
- Risk Acceptor:
- Service / Operations Owner:
- Finance / Control Owner:
- SI / Vendor Representative:
- Thư ký:

3. KẾT QUẢ THEO TIÊU CHÍ
- Acceptance Criteria ID:
- Expected:
- Actual:
- Evidence Reference:
- Result: Pass / Fail / Partial / Not Assessed:
- Reviewer:

4. NGOẠI LỆ CÒN MỞ
- Exception ID:
- Type:
- Description:
- Business impact:
- Severity:
- Current status:
- Workaround / Compensating Control:
- Residual Risk:
- Risk Owner:
- Action Owner:
- Risk Acceptor:
- Due Date / Expiry:
- Closure Criteria:
- Evidence Reference:

5. QUYẾT ĐỊNH
- Accepted / Accepted with Conditions / Partially Accepted / Rejected / Deferred:
- Scope được nghiệm thu:
- Scope chưa được nghiệm thu:
- Risk acceptance decision:
- Conditions / Restrictions:
- Effective Date:
- Review / Expiry Date:

6. ĐIỀU KIỆN BÀN GIAO
- Runbook / SOP:
- Monitoring / Alert:
- Access / Role / SoD:
- Data / Reconciliation:
- Integration / Batch:
- Backup / Restore / DR:
- Support / SLA / Warranty:
- Known Error / Open Defect:
- Training / Knowledge Transfer:
- Backlog Owner:
- Handover Date:
- Service Owner Acceptance:

7. HÀNH ĐỘNG SAU NGHIỆM THU
- Action ID:
- Deliverable:
- Owner:
- Due Date:
- Success Measure:
- Reviewer:
- Escalation Trigger:

8. Ý KIẾN KHÁC BIỆT
- Người/đơn vị:
- Ý kiến:
- Lý do:
- Quyết định xử lý:

9. CHỮ KÝ
- Deliverable Acceptor:
- Process Owner:
- Risk Acceptor:
- Service / Operations Owner:
- Project Authority:
- SI / Vendor (xác nhận phần nghĩa vụ thuộc phạm vi):
- Ngày ký:
~~~

### 15.1. Mẫu exception register

~~~yaml
exceptions:
  - exception_id: EX-ERP-014
    type: defect
    deliverable: management_inventory_dashboard
    description: "Dashboard refresh chậm hơn mục tiêu đã thống nhất"
    expected: "Refresh trong ngưỡng được phê duyệt"
    actual: "Có độ trễ; báo cáo stock ledger chuẩn vẫn truy cập được"
    evidence:
      - "PERF-TEST-07"
      - "OPS-REPORT-2026-10-15"
    business_impact: "Planner có thể xem trạng thái tồn cũ nếu không kiểm tra data-as-of"
    severity: medium
    workaround:
      description: "Dùng stock ledger chuẩn và xác nhận data-as-of trước khi phân bổ"
      control_owner: "Warehouse Control Lead"
      reviewer: "Operations Manager"
      frequency: daily
      evidence: "Daily stock reconciliation"
    residual_risk: medium
    risk_owner: "Supply Chain Process Owner"
    action_owner: "Application Support Lead"
    risk_acceptor: "Authorized Operations Risk Owner"
    decision: accepted_with_conditions
    conditions:
      - "Không dùng dashboard này làm nguồn duy nhất để cam kết lịch giao"
      - "Đối chiếu stock ledger mỗi ngày"
    due_date: "YYYY-MM-DD"
    expiry_date: "YYYY-MM-DD"
    closure_criteria:
      - "Performance retest đạt ngưỡng"
      - "Process owner xác nhận"
    handover_owner: "ERP Service Owner"
    status: open
~~~

Mã, tên vai trò và ngày trong mẫu là placeholder minh họa, không phải dữ liệu của dự án thực.

## 16. Ví dụ tổng hợp: nghiệm thu có ngoại lệ và bàn giao

### 16.1. Bối cảnh

Công ty Minh Phát triển khai ERP cho các quy trình mua hàng, kho, bán hàng và tài chính. UAT, migration reconciliation và cutover đã được thực hiện. Process owner xác nhận các quy trình trọng yếu có thể vận hành. Đội dự án đề nghị nghiệm thu giai đoạn triển khai và bàn giao cho Operations.

Trong cuộc review còn ba ngoại lệ:

| ID | Ngoại lệ | Tình trạng | Tác động |
|---|---|---|---|
| EX-014 | Dashboard tồn kho quản trị refresh chậm | Có stock ledger chuẩn để đối chiếu | Planner có thể nhìn số liệu cũ nếu không kiểm tra data-as-of |
| EX-021 | Thiếu một số ảnh minh họa trong tài liệu hướng dẫn | SOP cốt lõi và walkthrough đã hoàn tất | Tăng thời gian tra cứu cho người dùng mới |
| EX-030 | AP Clerk có thể tự approve invoice qua một API path | Negative test chưa đạt | Vi phạm SoD, có nguy cơ giao dịch tài chính không được kiểm soát |

### 16.2. Đánh giá từng ngoại lệ

**EX-014 — Dashboard refresh chậm**

Có thể xem xét accepted with conditions nếu:
- Stock ledger chuẩn đã được đối soát.
- Dashboard hiển thị data-as-of.
- Planner được hướng dẫn dùng nguồn chuẩn khi dashboard trễ.
- Warehouse Control Lead đối chiếu mỗi ngày.
- Có alert khi refresh vượt ngưỡng.
- Supply Chain Risk Owner chấp thuận residual risk.
- Application Support có action và deadline sửa.
- Chấp thuận có expiry/review date.

**EX-021 — Thiếu ảnh minh họa**

Có thể xem xét accepted with conditions hoặc chuyển thành handover action nếu:
- SOP và nội dung bước nghiệp vụ đầy đủ.
- User thực hiện được task qua walkthrough.
- Không thiếu nội dung kiểm soát hoặc bước phê duyệt.
- Training owner nhận action bổ sung ảnh.
- Có deadline và reviewer.
- Operations chấp nhận nhận tài liệu hiện tại.

Nếu ảnh thiếu làm người dùng không thể phân biệt bước quan trọng hoặc dẫn tới thao tác sai, cần đánh giá lại severity.

**EX-030 — AP Clerk tự approve qua API**

Không được chấp thuận như một ngoại lệ thông thường:
- Đây là vấn đề SoD/authorization trọng yếu.
- Negative test đã phát hiện đường đi bypass workflow.
- Cần chặn quyền hoặc sửa API/role.
- Chạy lại negative test và review audit.
- Finance Control Owner và Security Owner xác nhận.
- Chỉ xem xét nghiệm thu/bàn giao sau khi gate bảo mật và kiểm soát đạt theo governance.

### 16.3. Quyết định đề xuất

- EX-014: accepted with conditions, có kiểm soát bù trừ và expiry.
- EX-021: accepted with conditions hoặc handover action, tùy ảnh hưởng thực tế.
- EX-030: rejected as an acceptance exception; block acceptance of affected access/control scope until remediated and retested.

Nếu EX-030 ảnh hưởng trực tiếp đến khả năng vận hành an toàn của phạm vi tài chính, không bàn giao đầy đủ phạm vi đó. Có thể tách nghiệm thu phần không bị ảnh hưởng nếu contract/governance cho phép, nhưng phải nêu rõ phạm vi tách và kiểm soát ngăn người dùng tiếp cận đường API chưa an toàn.

### 16.4. Điều kiện bàn giao

Trước khi Operations nhận:
- Có Service Owner và support roster.
- Runbook được walkthrough.
- Dashboard có workaround và alert.
- Tài liệu hướng dẫn có owner và deadline bổ sung.
- Open exception register được bàn giao.
- Warranty/SLA và vendor escalation đã xác nhận.
- Role/SoD gate EX-030 được khắc phục trước khi mở phạm vi liên quan.
- Operations ký nhận những phần đủ điều kiện và ghi rõ phần chưa nhận.

Không ghi “Operations đã nhận toàn bộ hệ thống” nếu họ chỉ nhận một phần hoặc còn gate chưa đạt.

## 17. Các sai lầm thường gặp khi lập biên bản

- Ghi “nghiệm thu toàn bộ” trong khi scope chỉ là một module.
- Đưa defect vào danh sách action nhưng không nêu residual risk.
- Để PM ký thay risk acceptor khi không có ủy quyền.
- Gộp ba ngoại lệ khác loại vào một dòng.
- Chấp nhận rủi ro không có expiry date.
- Không mô tả kiểm soát bù trừ.
- Chuyển backlog sang Operations mà không có người nhận.
- Cho rằng ký nghiệm thu làm hết warranty.
- Ghi “đã đào tạo” chỉ dựa trên attendance.
- Chấp nhận report sai số liệu vì có spreadsheet thay thế nhưng không có đối soát.
- Cho phép bypass SoD vì “chỉ tạm thời”.
- Đóng defect khi chỉ có lời xác nhận miệng.
- Không lưu ý kiến khác biệt.
- Dùng chữ ký tham dự thay cho chữ ký quyết định.
- Dùng project closure để xóa nghĩa vụ chưa hoàn thành.

## 18. Bài tập thực hành: lập biên bản nghiệm thu ERP

### Đề bài

Dự án ERP Minh Phát triển khai P2P, O2C, Inventory và Finance. Phạm vi đã qua UAT và cutover. Các kết quả:
- AR/AP và GL đã đối soát theo đối tác, chứng từ và tài khoản.
- Inventory theo item/location/lot khớp.
- Payment interface đã có bank status và không phát hiện duplicate.
- Operations đã walkthrough runbook, monitoring và escalation.
- Vendor đã bàn giao kiến trúc, interface specification và support contact.

Còn ba ngoại lệ:

1. **EX-014 — Dashboard tồn kho refresh chậm:** stock ledger chuẩn khớp, dashboard có data-as-of; Warehouse Control Lead có thể đối chiếu hằng ngày. Application Support dự kiến sửa trong 15 ngày làm việc.
2. **EX-021 — Thiếu ảnh minh họa trong tài liệu hướng dẫn:** SOP đầy đủ, key user đã walkthrough; Training Owner dự kiến bổ sung trong 10 ngày làm việc.
3. **EX-030 — AP Clerk tự approve invoice qua API:** negative test chứng minh role hiện tại có thể đi qua API để tự duyệt; Security/Finance Control chưa xác nhận biện pháp chặn.

**Yêu cầu:**

1. Xác định phạm vi deliverable có thể nghiệm thu.
2. Phân loại ba ngoại lệ.
3. Đánh giá ngoại lệ nào có thể accepted with conditions.
4. Xác định ai là risk owner, action owner và risk acceptor.
5. Viết điều kiện và thời hạn cho EX-014 và EX-021.
6. Quyết định xử lý EX-030.
7. Liệt kê bằng chứng cần đính kèm.
8. Xác định điều kiện Operations nhận bàn giao.
9. Đề xuất nội dung quyết định và chữ ký trong biên bản.
10. Nêu cách review và đóng các ngoại lệ sau khi ký.

### Tự đối chiếu

**1. Phạm vi nghiệm thu**

Có thể nghiệm thu các deliverable có tiêu chí đạt và evidence đầy đủ. Nếu EX-030 ảnh hưởng quyền kiểm soát tài chính, phạm vi AP/access liên quan chưa đạt gate. Có thể tách phần không bị ảnh hưởng nếu được phép và nêu rõ ranh giới.

**2. Phân loại**

- EX-014: defect/performance issue, có workaround.
- EX-021: documentation gap hoặc handover action.
- EX-030: security/SoD defect trọng yếu.

**3. Accepted with conditions**

- EX-014: có thể xem xét nếu stock ledger chuẩn được xác nhận, data-as-of rõ, đối chiếu hằng ngày có evidence, owner và expiry.
- EX-021: có thể xem xét nếu SOP đầy đủ, walkthrough đạt và thiếu ảnh không làm sai thao tác/kiểm soát.

EX-030 không được ký cho qua như ngoại lệ thông thường vì quyền tự approve trái SoD.

**4. Vai trò**

| Ngoại lệ | Risk owner | Action owner | Risk acceptor |
|---|---|---|---|
| EX-014 | Supply Chain Process Owner | Application Support Lead | Cấp Operations/Supply Chain Risk Authority được ủy quyền |
| EX-021 | Training/Process Owner | Training Owner | Deliverable/Process Authority theo governance |
| EX-030 | Finance Control/Security Risk Owner | IAM/Application/API Owner | Cấp authority có thẩm quyền; tuy nhiên gate bắt buộc phải được khắc phục trước khi nghiệm thu phạm vi liên quan |

**5. Điều kiện EX-014/EX-021**

EX-014:
- Không dùng dashboard làm nguồn duy nhất để cam kết lịch giao.
- Đối chiếu stock ledger mỗi ngày.
- Ghi người kiểm tra, timestamp và kết quả.
- Alert khi refresh vượt ngưỡng.
- Retest performance và process owner xác nhận.
- Due date 15 ngày làm việc theo đề bài; ghi ngày lịch cụ thể trong biên bản sau khi thống nhất ngày bắt đầu.
- Có expiry/review date cho risk acceptance.

EX-021:
- SOP hiện hành tiếp tục là tài liệu kiểm soát.
- Training Owner bổ sung ảnh trong 10 ngày làm việc.
- Key user xác minh ảnh đúng release và đúng bước.
- Operations nhận phiên bản hiện hành và biết vị trí cập nhật.
- Nếu phát hiện ảnh thiếu làm sai thao tác, escalation và đánh giá lại.

**6. EX-030**

- Chặn quyền tự approve qua API hoặc sửa authorization path.
- Thực hiện negative test với AP Clerk.
- Xác minh maker-checker trên UI và API.
- Review audit log và giao dịch có thể đã thực hiện qua đường bypass.
- Finance Control và Security ký xác nhận.
- Chỉ nghiệm thu/bàn giao phạm vi AP liên quan sau khi gate đạt.

**7. Evidence**

- UAT/test result và defect register.
- AR/AP/GL reconciliation.
- Inventory reconciliation.
- Bank status và duplicate check.
- Security negative test và role matrix.
- Runbook walkthrough.
- Architecture/interface specification.
- Dashboard data-as-of và daily reconciliation.
- SOP, training attendance và competency evidence.
- Vendor support contact, SLA/warranty.

**8. Operations handover**

Operations cần có service owner, roster, runbook, monitoring, quyền truy cập, vendor path, backlog, exception register, warranty/SLA và lịch review. Không nhận phạm vi AP nếu EX-030 chưa được khắc phục và xác minh.

**9. Quyết định**

Có thể ghi:
- Accepted with conditions cho EX-014 và EX-021 trong phạm vi và thời hạn xác định.
- Not accepted for AP access/control scope liên quan EX-030 cho đến khi sửa và retest.
- Tách phạm vi nghiệm thu nếu governance/hợp đồng cho phép.
- Project closure chỉ sau khi các nghĩa vụ còn lại có owner và được chuyển giao chính thức.

**10. Review/closure**

- EX-014: review hằng ngày theo control, kiểm tra sau 15 ngày làm việc, retest và đóng bằng evidence.
- EX-021: review tại hạn 10 ngày làm việc, kiểm tra version/tài liệu và xác nhận Operations.
- EX-030: theo dõi remediation, negative test, audit review và sign-off trước khi mở phạm vi AP.
- Risk acceptance hết hạn phải được đánh giá lại; không tự động gia hạn.

## 19. Checklist nghiệm thu và bàn giao có ngoại lệ

1. **Scope:** dự án, module, pháp nhân và deliverable được xác định chính xác?
2. **Baseline:** acceptance criteria đúng phiên bản được phê duyệt?
3. **Evidence:** mỗi tiêu chí có bằng chứng truy xuất được?
4. **Result:** Pass/Fail/Partial/Not Assessed được ghi rõ?
5. **Exception:** mọi ngoại lệ có ID, loại và tác động?
6. **Severity:** mức độ được đánh giá theo policy?
7. **Risk:** inherent và residual risk được mô tả?
8. **Control:** kiểm soát bù trừ có owner, tần suất và evidence?
9. **Authority:** risk acceptor có đúng thẩm quyền?
10. **Separation:** risk owner, action owner và risk acceptor được phân biệt?
11. **Conditions:** điều kiện acceptance có thể kiểm tra?
12. **Expiry:** chấp thuận rủi ro có ngày hết hiệu lực/review?
13. **Mandatory gate:** không có gate pháp lý, dữ liệu, bảo mật hoặc SoD bị bỏ qua?
14. **Contract:** warranty, SLA, SOW và payment milestone được bảo toàn?
15. **Operations:** service owner chấp nhận phạm vi bàn giao?
16. **Runbook:** tài liệu đã walkthrough hoặc thực hành?
17. **Access:** role, SoD, privileged account và audit đạt?
18. **Data:** opening balance, open item, mapping và reconciliation đạt?
19. **Integration:** queue, retry, batch, partner status và duplicate được kiểm soát?
20. **Support:** L1/L2/L3, vendor path, service hours và escalation rõ?
21. **Backlog:** ngoại lệ có owner, due date, priority và next action?
22. **Signatures:** người ký đúng vai trò và có authority?
23. **Dissent:** ý kiến không đồng thuận được ghi nhận?
24. **Handover:** Operations nhận bằng chứng và trách nhiệm cụ thể?
25. **Review:** có lịch và trigger đánh giá lại?
26. **Closure:** chỉ đóng exception khi có evidence và reviewer xác nhận?

## Ghi nhớ

Biên bản nghiệm thu ERP phải ghi rõ phạm vi, tiêu chí, bằng chứng, kết quả và ngoại lệ còn mở. Phân biệt deliverable acceptance, residual risk acceptance, operational handover và project closure. Mỗi ngoại lệ cần loại, tác động, kiểm soát, residual risk, risk owner, action owner, risk acceptor, hạn và điều kiện đóng. Người ký rủi ro phải có thẩm quyền và hiểu rõ phần rủi ro còn lại; PM hoặc SI không mặc nhiên có quyền chấp thuận thay doanh nghiệp. Chỉ xem xét nghiệm thu có điều kiện khi rủi ro nằm trong giới hạn được phép, có kiểm soát bù trừ và có thể theo dõi. Không ký cho qua lỗi dữ liệu trọng yếu, SoD, bảo mật, payment unknown hoặc nghĩa vụ bắt buộc. Bàn giao chỉ hoàn tất khi Operations nhận đủ runbook, quyền, monitoring, support path, backlog và trách nhiệm; các hành động còn mở phải có owner, deadline, bằng chứng và cơ chế escalation.
