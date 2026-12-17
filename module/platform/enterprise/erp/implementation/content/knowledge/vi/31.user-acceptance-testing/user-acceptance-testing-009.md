# Truy vết yêu cầu chưa được chấp nhận đến kế hoạch xử lý

## 1. Mục tiêu của truy vết trong UAT

Trong dự án **ERP_IMPLEMENTATION**, kiểm thử nghiệm thu người dùng (User Acceptance Testing – UAT) xác nhận hệ thống hỗ trợ đúng quy trình, dữ liệu, kiểm soát và kết quả mà doanh nghiệp đã thống nhất. Trong quá trình UAT, có yêu cầu không đạt, chỉ đạt một phần, chưa được kiểm thử hoặc bị chặn bởi dữ liệu/tích hợp. Nếu chỉ ghi “Fail” trong bảng test, nhóm dự án chưa biết yêu cầu nào bị ảnh hưởng, mức độ tác động ra sao, ai phải xử lý, khi nào kiểm thử lại và ai có quyền quyết định phần còn lại.

**Truy vết yêu cầu chưa được chấp nhận** là quá trình nối một yêu cầu nghiệp vụ với tiêu chí chấp nhận, thiết kế/cấu hình ERP, test case, kết quả và bằng chứng UAT; sau đó phân loại nguyên nhân, xác định quyết định xử lý, giao hành động có người chịu trách nhiệm và hạn hoàn thành, rồi kiểm thử lại để xác nhận yêu cầu đã được đáp ứng hoặc được chấp nhận rủi ro theo thẩm quyền.

Mục tiêu là bảo đảm mọi yêu cầu quan trọng đều có trạng thái rõ ràng và có thể giải thích được trước quyết định go-live. Một yêu cầu chưa đạt không được biến mất khỏi danh sách chỉ vì test case đã đóng hoặc vì nhóm dự án đã có workaround. Một yêu cầu cũng không được đánh dấu “Accepted” chỉ vì người dùng đã tham gia buổi demo.

Sau bài học, người học có thể:

1. Thiết lập chuỗi truy vết từ requirement đến test, evidence, defect và quyết định UAT.
2. Phân biệt yêu cầu chưa kiểm thử, bị chặn, không đạt, đạt một phần và được chấp nhận có điều kiện.
3. Phân loại nguyên nhân và đánh giá ảnh hưởng tới quy trình, dữ liệu, kiểm soát và go-live.
4. Lập kế hoạch khắc phục có owner, deadline, dependency, tiêu chí retest và bằng chứng.
5. Quản lý workaround, deferred requirement và risk acceptance đúng thẩm quyền.
6. Theo dõi mức độ bao phủ, tồn đọng và điều kiện đóng UAT.

## 2. Chuỗi truy vết đầu-cuối

### 2.1. Các đối tượng phải liên kết

| Đối tượng | Nội dung | Ví dụ định danh |
|---|---|---|
| Business requirement | Nhu cầu và kết quả doanh nghiệp cần đạt. | REQ-AP-014 |
| Acceptance criteria | Điều kiện quan sát được để xác nhận yêu cầu đạt. | AC-AP-014-01 |
| Process/design reference | Quy trình, fit-gap, thiết kế hoặc quyết định cấu hình liên quan. | BP-P2P-03 |
| Solution/configuration | Module, role, workflow, rule, interface hoặc extension triển khai yêu cầu. | CFG-AP-022 |
| Test case | Kịch bản và bước kiểm thử cụ thể. | UAT-AP-031 |
| Test run | Lần thực thi với môi trường, dữ liệu và người kiểm thử xác định. | RUN-UAT-2026-044 |
| Evidence | Ảnh chụp, chứng từ, log, báo cáo hoặc file đầu ra chứng minh kết quả. | EVD-044-03 |
| Defect/issue | Sai lệch so với tiêu chí hoặc trở ngại ngăn kiểm thử. | DEF-ERP-087 |
| Action/remediation | Việc cần làm để khắc phục, bổ sung dữ liệu hoặc thay đổi quy trình. | ACT-ERP-102 |
| Decision/sign-off | Kết luận của owner hoặc hội đồng có thẩm quyền. | DEC-UAT-018 |

Mối liên kết có thể là một-nhiều. Một yêu cầu có nhiều tiêu chí; một tiêu chí có nhiều test case; một test case có nhiều lần chạy; một defect có thể ảnh hưởng nhiều yêu cầu; một hành động có thể xử lý một hoặc nhiều defect. Vì vậy, không nên ép toàn bộ thông tin vào một cột “Status” duy nhất.

### 2.2. Mô hình truy vết

~~~text
Business requirement
        |
        v
Acceptance criteria
        |
        v
Process / fit-gap / design decision
        |
        v
ERP configuration / role / data / interface
        |
        v
UAT test case -> Test run -> Evidence
                         |
                         v
                  Result / Defect
                         |
                         v
                 Root cause / Impact
                         |
                         v
                Action plan / Decision
                         |
                         v
                  Retest / Evidence
                         |
                         v
               Acceptance / Sign-off
~~~

Truy vết phải đi được cả hai chiều:

- Từ yêu cầu xuống test và bằng chứng để chứng minh đã kiểm thử.
- Từ một lỗi hoặc test thất bại ngược lên yêu cầu, quy trình, dữ liệu và owner bị ảnh hưởng.

Nếu một test fail không có requirement liên quan, cần xác định đó là lỗi kỹ thuật ngoài phạm vi, kiểm soát bổ sung hay yêu cầu chưa được ghi nhận. Nếu một requirement không có test/evidence, phải nêu rõ chưa có bằng chứng nghiệm thu.

## 3. Thiết lập baseline yêu cầu và tiêu chí chấp nhận

### 3.1. Requirement baseline

Trước khi UAT bắt đầu, cần có danh sách yêu cầu được phê duyệt làm baseline. Mỗi yêu cầu nên có:

- Requirement ID ổn định.
- Mô tả nhu cầu theo ngôn ngữ nghiệp vụ.
- Business outcome hoặc rủi ro cần kiểm soát.
- Quy trình, pháp nhân, vai trò và phân hệ liên quan.
- Priority/criticality và phạm vi triển khai.
- Business owner và người phê duyệt.
- Nguồn gốc: fit-gap, workshop, hợp đồng, quy định hoặc quyết định thiết kế.
- Phụ thuộc vào dữ liệu, interface, báo cáo, phân quyền hoặc quy trình khác.
- Phiên bản, ngày hiệu lực và lịch sử thay đổi.

Không dùng tên chức năng như “có màn hình nhập hóa đơn” làm yêu cầu đầy đủ. Nên mô tả kết quả: “Nhân viên AP có thể ghi nhận hóa đơn nhà cung cấp đã đối chiếu PO/GR, hệ thống kiểm tra sai lệch theo ngưỡng được phê duyệt, lưu dấu vết người xử lý và ngăn thanh toán khi có payment block”.

### 3.2. Acceptance criteria phải kiểm chứng được

Tiêu chí chấp nhận cần nêu điều kiện và kết quả quan sát được. Một tiêu chí tốt trả lời:

1. Ai thực hiện?
2. Trong điều kiện/dữ liệu nào?
3. Thao tác hoặc sự kiện nào xảy ra?
4. Hệ thống phải phản hồi ra sao?
5. Dữ liệu/chứng từ/trạng thái nào phải được tạo hoặc giữ?
6. Kiểm soát và quyền nào phải áp dụng?
7. Bằng chứng nào xác nhận kết quả?

Ví dụ:

**Yêu cầu:** Hệ thống không cho thanh toán hóa đơn đang bị payment block.

**Tiêu chí chấp nhận:**

- Người dùng AP tạo payment proposal có hóa đơn bị block.
- Hệ thống loại hóa đơn đó khỏi danh sách có thể thanh toán hoặc hiển thị cảnh báo/chặn theo thiết kế đã duyệt.
- Không tạo payment instruction cho hóa đơn bị block.
- Lý do block và người có quyền gỡ block được truy vết.
- Người kiểm thử lưu proposal, thông báo và log liên quan làm bằng chứng.

### 3.3. Phân rã yêu cầu lớn

Nếu một yêu cầu bao gồm nhiều kết quả khác nhau, tách thành tiêu chí hoặc requirement con. Ví dụ “quản lý mua hàng đầu-cuối” có thể bao gồm tạo PO, phê duyệt, nhận hàng, xử lý hóa đơn, kiểm soát sai lệch và thanh toán. Một test pass ở bước tạo PO không đủ để chấp nhận toàn bộ yêu cầu mua hàng.

## 4. Phân biệt trạng thái UAT

### 4.1. Trạng thái test run

| Trạng thái | Ý nghĩa |
|---|---|
| Not run | Chưa thực hiện. |
| In progress | Đang thực hiện, chưa có kết luận. |
| Passed | Kết quả đáp ứng toàn bộ tiêu chí của lần chạy. |
| Failed | Kết quả không đáp ứng một hoặc nhiều tiêu chí. |
| Blocked | Không thể thực hiện hoặc kết luận do phụ thuộc/môi trường/dữ liệu/quyền. |
| Inconclusive | Đã chạy nhưng bằng chứng hoặc dữ liệu chưa đủ để kết luận. |
| Not applicable | Được xác nhận không áp dụng cho phạm vi này, có lý do và phê duyệt. |

### 4.2. Trạng thái requirement

| Trạng thái | Ý nghĩa và điều kiện |
|---|---|
| Not tested | Chưa có test run hợp lệ. |
| In testing | Đang có test run hoặc bằng chứng chờ đánh giá. |
| Not accepted | Có tiêu chí chưa đạt hoặc lỗi trọng yếu chưa xử lý. |
| Partially accepted | Một số tiêu chí đạt, một số chưa đạt; phải nêu rõ phần còn lại. |
| Blocked | Chưa thể kết luận vì phụ thuộc chưa sẵn sàng. |
| Accepted | Tất cả tiêu chí bắt buộc đạt, evidence đầy đủ và owner phê duyệt. |
| Accepted with condition | Có điều kiện/rủi ro còn lại được người có thẩm quyền chấp nhận, có owner và hạn xử lý. |
| Deferred | Được quyết định chuyển sang phạm vi/release khác theo change control. |
| Out of scope / Not applicable | Có quyết định chính thức về phạm vi và lý do. |

Không đồng nhất trạng thái Passed của một test case với Accepted của requirement. Một requirement có thể có nhiều test case và nhiều tiêu chí; tất cả điều kiện bắt buộc phải được xem xét.

### 4.3. Trạng thái defect/action riêng biệt

Defect có thể là Open, Triaged, Assigned, In progress, Fixed, Ready for retest, Verified, Closed hoặc Reopened. Action plan có thể là Planned, In progress, Done, Overdue hoặc Cancelled. Các trạng thái này không thay thế trạng thái requirement.

Ví dụ, defect đã Fixed nhưng chưa Retested thì requirement vẫn chưa được chấp nhận. Action đã Done nhưng chưa có evidence xác nhận kết quả cũng chưa đủ điều kiện đóng.

## 5. Phân loại nguyên nhân yêu cầu chưa được chấp nhận

### 5.1. Nhóm nguyên nhân phổ biến

| Nhóm | Ví dụ | Bằng chứng cần xem |
|---|---|---|
| Requirement ambiguity | Tiêu chí không rõ ngưỡng, vai trò hoặc trường hợp biên. | Requirement baseline, workshop note, decision log. |
| Process/design gap | Quy trình mới chưa hỗ trợ bước nghiệp vụ hoặc kiểm soát. | Process flow, fit-gap, design decision. |
| Configuration | Workflow, tolerance, account determination hoặc status sai. | Configuration transport, rule, audit log. |
| Authorization | Người dùng thiếu quyền hoặc có quyền vượt mức. | Role matrix, access trace, user assignment. |
| Master/reference data | Mã khách hàng, nhà cung cấp, vật tư hoặc mapping chưa đúng. | Master data, cross-reference, data quality report. |
| Migration/opening data | Số dư, trạng thái hoặc lịch sử chuyển thiếu/sai. | Migration log, reconciliation, source/target sample. |
| Integration | Message lỗi, trễ, trùng hoặc sai mapping. | Interface log, payload, correlation ID, acknowledgment. |
| Reporting | Công thức, date role, filter hoặc grain không đúng. | Report mapping, query/model, reconciliation. |
| Extension/defect | Logic tùy chỉnh lỗi hoặc chưa bao phủ trường hợp. | Technical design, code version, defect evidence. |
| Environment/performance | Hệ thống không sẵn sàng, chậm hoặc dữ liệu test thiếu. | Environment log, monitoring, test data setup. |
| Training/usability | Người dùng chưa biết thao tác hoặc tài liệu không phù hợp. | Training record, observation, user feedback. |
| Scope/change | Yêu cầu thay đổi sau baseline hoặc chưa được phê duyệt. | Change request, impact analysis, approval. |

### 5.2. Không kết luận nguyên nhân quá sớm

Một test bị chặn do người dùng không có quyền có thể là lỗi role design, user provisioning hoặc môi trường test. Cần xác định:

- Người dùng có role đúng theo role matrix không?
- Role đã được vận chuyển lên môi trường UAT chưa?
- Dữ liệu có thuộc phạm vi pháp nhân/đơn vị của user không?
- Có lỗi xác thực hoặc lỗi chức năng thực sự không?

Không gán mọi test fail thành defect phần mềm. Cũng không gán mọi lỗi thao tác cho người dùng. Phải dựa trên bằng chứng và phân biệt lỗi giải pháp với vấn đề chuẩn bị kiểm thử.

### 5.3. Phân tích nguyên nhân gốc

Có thể dùng 5 Whys, fishbone hoặc phân tích luồng dữ liệu để tìm nguyên nhân gốc. Câu trả lời không nên dừng ở “user nhập sai”. Cần hỏi vì sao hệ thống không kiểm tra, dữ liệu nào không được chuẩn hóa, tiêu chí nào chưa được thiết kế hoặc bước đào tạo nào còn thiếu.

Root cause phải đủ cụ thể để hành động khắc phục ngăn tái diễn. Một hành động chỉ hướng dẫn người dùng bỏ qua lỗi không giải quyết được nguyên nhân nếu quy trình hoặc cấu hình vẫn sai.

## 6. Đánh giá mức độ ảnh hưởng và ưu tiên

### 6.1. Các chiều đánh giá

- **Business impact:** quy trình có thể tiếp tục không; khách hàng/nhà cung cấp có bị ảnh hưởng không?
- **Financial impact:** số tiền, ghi nhận doanh thu/chi phí, tồn kho hoặc công nợ có sai không?
- **Control/compliance:** có vi phạm phân quyền, phê duyệt, thuế, kiểm toán hoặc kiểm soát nội bộ không?
- **Data integrity:** có mất, trùng, sai hoặc không truy vết được dữ liệu không?
- **Operational impact:** số người dùng, nhà máy, pháp nhân hoặc giao dịch bị ảnh hưởng.
- **Workaround:** có giải pháp thay thế an toàn, khả thi và có kiểm soát không?
- **Go-live dependency:** yêu cầu có phải điều kiện tiên quyết cho cutover hoặc vận hành không?

### 6.2. Mức độ nghiêm trọng tham khảo

| Mức | Mô tả | Hướng xử lý |
|---|---|---|
| Critical | Ngăn quy trình trọng yếu; sai dữ liệu/tài chính trọng yếu; vi phạm kiểm soát hoặc không có workaround an toàn. | Escalate ngay; thường là no-go cho phạm vi bị ảnh hưởng tới khi xử lý hoặc có quyết định cấp có thẩm quyền. |
| High | Ảnh hưởng lớn tới hoạt động, nhiều người dùng hoặc kiểm soát quan trọng; workaround hạn chế. | Ưu tiên sửa trước go-live; cần owner và kế hoạch khẩn. |
| Medium | Ảnh hưởng có giới hạn; có workaround được kiểm soát và thời hạn xử lý rõ. | Lập kế hoạch, retest và theo dõi điều kiện. |
| Low | Tác động nhỏ, thường liên quan trình bày hoặc tiện ích, không làm sai kết quả/kiểm soát. | Có thể đưa vào backlog nếu được owner phê duyệt. |

Mức độ chỉ là gợi ý; dự án phải thống nhất severity/priority matrix. Severity phản ánh tác động nếu lỗi tồn tại; priority phản ánh thứ tự xử lý theo thời hạn, phụ thuộc và nguồn lực. Hai thuộc tính không nhất thiết giống nhau.

### 6.3. Đánh giá workaround

Một workaround chỉ được coi là khả thi nếu:

- Không làm sai số liệu hoặc phá vỡ kiểm soát.
- Có người thực hiện, người kiểm tra và quyền phù hợp.
- Có hướng dẫn, biểu mẫu và bằng chứng lưu lại.
- Có thể xử lý được khối lượng dự kiến trong thời gian cho phép.
- Có cách đối soát sau khi chức năng chính được sửa.
- Có thời hạn kết thúc và owner chịu trách nhiệm loại bỏ.

Nếu workaround là thao tác ngoài hệ thống, phải xem xét rủi ro nhập lại, phân quyền, audit trail và sai sót thủ công. Không dùng spreadsheet không kiểm soát để thay một kiểm soát tài chính trọng yếu.

## 7. Thiết kế kế hoạch xử lý

### 7.1. Các trường bắt buộc của Action Plan

| Trường | Nội dung |
|---|---|
| Action ID | Mã hành động duy nhất. |
| Linked requirement/defect | Requirement ID và Defect ID liên quan. |
| Root cause | Nguyên nhân gốc đã được xác minh hoặc trạng thái cần điều tra. |
| Corrective action | Thay đổi cụ thể cần thực hiện. |
| Action type | Config, data fix, integration, extension, process, training, environment hoặc scope decision. |
| Owner | Một người/nhóm chịu trách nhiệm chính. |
| Approver | Người có quyền duyệt thay đổi hoặc rủi ro. |
| Priority/severity | Mức độ và thứ tự xử lý. |
| Due date | Ngày/giờ cần hoàn tất. |
| Dependency | Dữ liệu, transport, vendor, interface, môi trường hoặc quyết định cần trước. |
| Target release | Phiên bản/môi trường dự kiến triển khai. |
| Retest case | Test case và tiêu chí dùng để xác nhận. |
| Evidence required | Log, chứng từ, báo cáo, ảnh chụp hoặc biên bản. |
| Residual risk | Rủi ro còn lại sau hành động. |
| Status | Planned, In progress, Done, Ready for retest, Verified, Overdue. |

### 7.2. Mô tả hành động đủ cụ thể

Tránh ghi “kiểm tra lại cấu hình” hoặc “nhờ IT xử lý”. Hành động nên mô tả:

- Đối tượng nào sẽ thay đổi?
- Giá trị/quy tắc nào cần sửa?
- Ai thực hiện và ai review?
- Thực hiện ở môi trường nào?
- Có cần change request/transport không?
- Dữ liệu hoặc giao dịch nào cần làm sạch?
- Điều kiện nào cho phép retest?

Ví dụ: “Finance configuration owner cập nhật tolerance group AP cho pháp nhân VN01 theo quyết định FIN-DEC-07; reviewer độc lập kiểm tra transport ở UAT; chạy lại UAT-AP-031 với hóa đơn lệch 2% và 6%; evidence gồm payment proposal, system message và approval log”.

### 7.3. Phân biệt corrective, preventive và containment

- **Containment:** biện pháp tạm thời giới hạn tác động, ví dụ giữ payment block cho nhóm hóa đơn bị ảnh hưởng.
- **Corrective action:** sửa nguyên nhân đã gây lỗi, ví dụ điều chỉnh tolerance configuration hoặc mapping.
- **Preventive action:** bổ sung kiểm soát để ngăn lỗi tái diễn, ví dụ kiểm tra mapping trước mỗi lần import.

Một action plan tốt có thể cần cả ba. Containment không thay thế corrective action và không được xem là đã hoàn tất yêu cầu.

## 8. Quy trình từ test fail tới chấp nhận

### Bước 1 – Ghi nhận kết quả

Người kiểm thử ghi test run, dữ liệu, môi trường, bước thực hiện, kết quả mong đợi, kết quả thực tế và evidence. Nếu không thể kết luận, chọn Blocked/Inconclusive thay vì tự đánh dấu Passed.

### Bước 2 – Liên kết requirement

Gắn test với requirement và acceptance criteria. Nếu test không có liên kết, xác định yêu cầu bị thiếu hoặc lý do test ngoài phạm vi.

### Bước 3 – Triage

Business owner, process owner, test lead và technical owner phân loại:

- Defect của giải pháp.
- Dữ liệu hoặc migration.
- Interface/tích hợp.
- Quyền/môi trường.
- Tiêu chí không rõ hoặc thay đổi phạm vi.
- Vấn đề đào tạo/vận hành.

### Bước 4 – Đánh giá tác động

Xác định severity, phạm vi người dùng/giao dịch, ảnh hưởng tài chính/kiểm soát, dependency và khả năng workaround.

### Bước 5 – Chọn quyết định

Chọn một trong các hướng:

- Fix trước khi retest.
- Sửa dữ liệu và chạy lại.
- Bổ sung thiết kế/cấu hình hoặc extension.
- Đào tạo và chạy lại nếu nguyên nhân thực sự là năng lực thao tác.
- Tách requirement hoặc làm rõ acceptance criteria.
- Đưa vào release sau bằng change control.
- Chấp nhận rủi ro có điều kiện bởi người có thẩm quyền.
- Loại khỏi phạm vi theo quyết định chính thức.

### Bước 6 – Giao action và theo dõi

Gán owner, due date, dependency, approver và evidence. Theo dõi quá hạn, thay đổi phạm vi và tác động tới lịch UAT/cutover.

### Bước 7 – Retest

Chạy lại đúng test case sau khi action hoàn tất. Nếu thay đổi có ảnh hưởng tới luồng liên quan, chạy regression test. Lưu run mới, evidence mới và liên kết với defect gốc.

### Bước 8 – Xác nhận requirement

Business owner xem toàn bộ tiêu chí, test result, evidence và residual risk rồi quyết định Accepted, Partially accepted, Accepted with condition hoặc Not accepted. Quyết định phải có người, ngày và căn cứ.

## 9. Ví dụ: yêu cầu kiểm soát thanh toán hóa đơn bị block

### 9.1. Yêu cầu và tiêu chí

**REQ-AP-014:** Người dùng AP không thể tạo thanh toán cho hóa đơn đang có payment block, trừ khi block được gỡ bởi vai trò có thẩm quyền theo quy trình.

**AC-AP-014-01:** Payment proposal không bao gồm hóa đơn bị block.

**AC-AP-014-02:** Hệ thống hiển thị lý do block và cho phép truy vết người/thời điểm thay đổi.

**AC-AP-014-03:** Người dùng AP thông thường không có quyền tự gỡ block.

### 9.2. Kết quả UAT

| Test case | Tiêu chí | Kết quả | Evidence |
|---|---|---|---|
| UAT-AP-031 | AC-AP-014-01 | Failed: hóa đơn bị block vẫn xuất hiện trong payment proposal. | EVD-044-01: proposal và trạng thái hóa đơn. |
| UAT-AP-032 | AC-AP-014-02 | Passed: lý do block và lịch sử thay đổi hiển thị. | EVD-044-02: audit history. |
| UAT-AP-033 | AC-AP-014-03 | Blocked: user AP test chưa được gán role baseline đúng. | EVD-044-03: user/role assignment. |

Requirement không thể được đánh dấu Accepted vì AC-AP-014-01 chưa đạt và AC-AP-014-03 chưa được kiểm thử hợp lệ. AC-AP-014-02 đã đạt không đủ để chấp nhận toàn yêu cầu.

### 9.3. Triage và kế hoạch xử lý

| ID | Vấn đề/nguyên nhân | Hành động | Owner | Retest |
|---|---|---|---|---|
| DEF-ERP-087 | Payment block không được áp dụng trong selection rule. | Finance configuration owner sửa rule cho VN01; reviewer kiểm tra transport và audit. | AP/Finance configuration | UAT-AP-031 |
| DEF-ERP-088 | UAT user chưa có role baseline. Chưa thể kết luận kiểm soát quyền. | IAM owner cấp đúng role test đã duyệt; xác minh user không có quyền gỡ block. | IAM/Security | UAT-AP-033 |

Sau khi sửa:

1. Chạy lại UAT-AP-031 với hóa đơn đang block và một hóa đơn không block.
2. Xác nhận proposal loại hóa đơn block nhưng vẫn chọn hóa đơn hợp lệ.
3. Chạy UAT-AP-033 bằng user AP thông thường và user approver.
4. Xác minh AP user không gỡ được block; approver có quyền đúng phạm vi và có audit trail.
5. Lưu evidence mới và liên kết defect.
6. Business owner xác nhận cả ba tiêu chí trước khi Accepted.

### 9.4. Nếu chưa thể sửa trước go-live

Nếu selection rule chưa thể sửa, business owner và control owner phải đánh giá mức rủi ro, giao biện pháp containment (ví dụ payment block ở cấp batch, kiểm tra độc lập từng proposal), người thực hiện/kiểm tra, thời hạn và kế hoạch loại bỏ workaround. Nếu kiểm soát thanh toán trọng yếu không được bảo đảm, phải escalate theo go-live governance; không tự đổi trạng thái requirement thành Accepted.

## 10. Quản lý chấp nhận có điều kiện và yêu cầu hoãn

### 10.1. Accepted with condition

Chỉ sử dụng khi:

- Phần chức năng còn thiếu được mô tả chính xác.
- Rủi ro và tác động đã được đánh giá.
- Workaround an toàn, khả thi và có kiểm soát.
- Có owner chịu trách nhiệm vận hành workaround.
- Có hạn xử lý, release mục tiêu và điều kiện kết thúc.
- Người có thẩm quyền chấp nhận rủi ro theo governance.
- Không vi phạm yêu cầu pháp lý, an toàn, tài chính hoặc kiểm soát bắt buộc.

Trạng thái có điều kiện không được dùng để che giấu defect critical hoặc bỏ qua tiêu chí go-live bắt buộc. Nếu không có quyền chấp nhận rủi ro, requirement vẫn Not accepted.

### 10.2. Deferred requirement

Một yêu cầu có thể chuyển sang release sau nếu business owner và governance phê duyệt. Hồ sơ phải có:

- Lý do hoãn và phạm vi bị ảnh hưởng.
- Tác động tới quy trình, người dùng và dữ liệu.
- Workaround trong giai đoạn hiện tại.
- Ngày mục tiêu/release.
- Owner, ngân sách/nguồn lực và dependency.
- Change request hoặc backlog ID.
- Điều kiện không được go-live nếu chưa hoàn thành.

Deferred không có nghĩa là xóa khỏi baseline. Giữ liên kết với requirement gốc và theo dõi tới khi hoàn tất hoặc được thay đổi chính thức.

### 10.3. Not applicable / Out of scope

Chỉ đánh dấu khi có căn cứ về phạm vi và phê duyệt. Ví dụ, một chức năng không áp dụng cho pháp nhân đang triển khai nhưng có thể áp dụng cho pháp nhân khác. Ghi rõ phạm vi, lý do, người phê duyệt và ảnh hưởng tới báo cáo coverage.

## 11. Quản lý dependency và lỗi xuyên quy trình

### 11.1. Một lỗi có thể ảnh hưởng nhiều yêu cầu

Ví dụ, mapping sai mã nhà cung cấp có thể làm hỏng:

- Tạo PO hoặc nhận hàng.
- Ghi nhận hóa đơn AP.
- Thanh toán và đối chiếu ngân hàng.
- Báo cáo công nợ và nhà cung cấp.

Defect phải liên kết tới tất cả requirement bị ảnh hưởng, không chỉ test case đầu tiên phát hiện lỗi.

### 11.2. Dependency map

Ghi các phụ thuộc:

- Master data và cross-reference.
- Role/authorization.
- Interface/API/EDI.
- Migration/opening balances.
- Workflow và approval matrix.
- Report/analytics.
- Environment, transport và release.
- Dữ liệu kiểm thử và thời điểm cutoff.

Khi action thay đổi một dependency, đánh giá lại test case downstream và regression scope. Không đóng requirement ở một phòng ban nếu luồng liên quan ở phòng ban khác vẫn chưa được kiểm chứng.

## 12. Báo cáo trạng thái và chỉ số UAT

### 12.1. Các chỉ số cần theo dõi

| Chỉ số | Cách tính gợi ý | Câu hỏi quản trị |
|---|---|---|
| Requirement coverage | Số requirement có test/evidence hợp lệ / tổng requirement trong phạm vi. | Có yêu cầu nào chưa được kiểm thử? |
| Acceptance rate | Requirement Accepted / tổng requirement trong phạm vi đã được phân loại. | Mức độ sẵn sàng nghiệp vụ? |
| Not accepted backlog | Số requirement Not accepted/Partially accepted. | Còn bao nhiêu yêu cầu chưa đạt? |
| Blocked count/age | Số test/requirement Blocked và số ngày bị chặn. | Phụ thuộc nào đang cản UAT? |
| Critical/high open defects | Số defect mức Critical/High chưa Verified. | Có rủi ro ngăn go-live không? |
| Retest pass rate | Test retest Passed / tổng test đã retest. | Hành động sửa có hiệu quả không? |
| Overdue actions | Action quá hạn chưa Verified/Closed. | Kế hoạch xử lý có trễ? |
| Evidence completeness | Test có evidence được chấp nhận / test yêu cầu evidence. | Kết luận có thể audit không? |
| Conditional acceptance count | Requirement Accepted with condition còn hiệu lực. | Còn nghĩa vụ/rủi ro sau go-live nào? |

### 12.2. Phân nhóm dashboard

Báo cáo UAT nên cho phép lọc theo:

- Quy trình: P2P, O2C, R2R, Plan-to-Produce, Inventory, H2R.
- Pháp nhân/nhà máy và release.
- Module/phân hệ và interface.
- Business owner và technical owner.
- Priority/severity.
- Requirement status, test status, defect status và action status.
- Due date, overdue age và go-live dependency.

Không dùng một tỷ lệ pass tổng thể để che nhóm yêu cầu trọng yếu còn fail. Dashboard phải hiển thị critical/high open items và điều kiện go-live riêng.

## 13. Điều kiện đóng UAT và quyết định go-live

### 13.1. Điều kiện đóng UAT

Trước khi đề xuất đóng UAT, xác minh:

1. Requirement baseline đã được chốt và thay đổi có kiểm soát.
2. Mọi requirement trong phạm vi có trạng thái và owner.
3. Các tiêu chí bắt buộc đã có test/evidence.
4. Defect critical/high được xử lý và retest đạt, hoặc có quyết định rủi ro theo thẩm quyền nếu governance cho phép.
5. Không còn test blocked trọng yếu chưa có quyết định.
6. Các workaround có kiểm soát, người vận hành và ngày kết thúc.
7. Deferred requirement có change request, owner, release và điều kiện.
8. Các process owner, data owner, security owner và business owner ký đúng phạm vi.
9. Báo cáo UAT và danh sách residual risk được phát hành.

### 13.2. Go-live không chỉ dựa vào số test pass

Một dự án có thể đạt tỷ lệ test pass cao nhưng vẫn không sẵn sàng nếu một yêu cầu kiểm soát thanh toán, tồn kho, phân quyền hoặc ghi nhận tài chính chưa đạt. Quyết định go-live phải xem severity, dependency, residual risk, khả năng workaround, năng lực hỗ trợ và kế hoạch rollback/cutover.

Người điều phối UAT tổng hợp bằng chứng và kiến nghị. Quyết định go/no-go thuộc governance và người có thẩm quyền được tổ chức chỉ định.

## 14. Mẫu biểu quản lý truy vết

### 14.1. Requirement Traceability Matrix (RTM)

| Requirement ID | Acceptance criteria | Process/design | Test case | Latest run/result | Evidence | Defect/action | Requirement status | Owner |
|---|---|---|---|---|---|---|---|---|
| REQ-AP-014 | AC-01, AC-02, AC-03 | BP-P2P-03 / CFG-AP-022 | UAT-AP-031/032/033 | RUN-044: Fail/Pass/Blocked | EVD-044-01/02/03 | DEF-087/088, ACT-102/103 | Not accepted | AP business owner |

### 14.2. Unaccepted Requirement Register

| Requirement | Chưa đạt ở đâu | Nguyên nhân | Impact/severity | Decision | Owner/due | Retest | Residual risk |
|---|---|---|---|---|---|---|---|
| REQ-AP-014 | AC-01, AC-03 | Selection rule; role test chưa sẵn sàng | High / control | Fix + retest | Finance config / IAM | UAT-031/033 | Chưa chấp nhận tới khi retest |

### 14.3. Action Plan Register

| Action ID | Linked defect/requirement | Corrective action | Owner | Due date | Dependency | Evidence/retest | Status |
|---|---|---|---|---|---|---|---|
| ACT-102 | DEF-087 / REQ-AP-014 | Sửa selection rule payment block và kiểm tra transport | Finance config owner | Ngày được project lead duyệt | Transport UAT | UAT-AP-031 + proposal | Planned |
| ACT-103 | DEF-088 / REQ-AP-014 | Cấp role baseline đúng và kiểm tra SoD | IAM owner | Ngày được project lead duyệt | User master/role matrix | UAT-AP-033 + access log | Planned |

Các ID và ngày trong mẫu là minh họa. Trong dự án thật, dùng ID và ngày từ hệ thống quản lý yêu cầu/defect/action chính thức; không sao chép dữ liệu mẫu thành cam kết thực tế.

## 15. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ ghi Pass/Fail mà không liên kết requirement | Không biết phạm vi yêu cầu nào đã được chứng minh. | Dùng RTM hai chiều. |
| Một test pass được coi là cả requirement accepted | Bỏ sót tiêu chí hoặc trường hợp biên. | Theo dõi trạng thái ở cấp tiêu chí và requirement. |
| Gộp Blocked với Failed | Báo cáo sai nguyên nhân và tiến độ. | Tách test result và root cause. |
| Đóng defect khi mới sửa code/config | Chưa biết lỗi đã được khắc phục trong luồng thực tế. | Chỉ đóng sau retest và evidence. |
| Workaround được coi là giải pháp cuối | Rủi ro tồn tại vô thời hạn. | Có owner, kiểm soát, hạn và corrective action. |
| Deferred không có change request | Yêu cầu bị quên hoặc mất phạm vi. | Liên kết backlog/release và giữ trace. |
| Business owner không tham gia quyết định | Kỹ thuật tự chấp nhận rủi ro nghiệp vụ. | Owner ký trạng thái requirement và residual risk. |
| Chỉ báo cáo pass rate tổng | Lỗi critical bị che khuất. | Hiển thị defect và requirement theo severity. |
| Không kiểm tra dependency | Một lỗi sửa xong nhưng luồng liên phòng ban vẫn sai. | Regression theo dependency map. |
| Evidence không có ID/run context | Không thể tái lập hoặc audit kết quả. | Gắn evidence với test run, thời gian và môi trường. |

## 16. Bài tập thực hành

Doanh nghiệp đang UAT quy trình mua hàng và thanh toán trên ERP mới. Requirement REQ-AP-014 quy định hóa đơn có payment block không được đưa vào payment proposal và chỉ vai trò có thẩm quyền mới được gỡ block.

Ba tiêu chí:

- AC-AP-014-01: Payment proposal không bao gồm hóa đơn đang block.
- AC-AP-014-02: Lý do block và lịch sử thay đổi được truy vết.
- AC-AP-014-03: Người dùng AP thông thường không có quyền tự gỡ block.

Kết quả UAT:

- UAT-AP-031: Failed; hóa đơn bị block vẫn xuất hiện trong payment proposal.
- UAT-AP-032: Passed; lịch sử block hiển thị đúng.
- UAT-AP-033: Blocked; user AP test chưa được gán role baseline.

**Yêu cầu:**

1. Xác định trạng thái của từng test case và requirement.
2. Phân biệt defect với test bị blocked.
3. Lập chuỗi liên kết requirement, acceptance criteria, test, evidence và defect.
4. Xác định root cause cần điều tra cho UAT-AP-031 và UAT-AP-033.
5. Lập action plan có owner, dependency, due date, retest và evidence.
6. Đề xuất điều kiện để requirement được Accepted.
7. Nếu chưa thể sửa trước go-live, nêu điều kiện tối thiểu cho risk acceptance và workaround.

### 16.1. Hướng tự đối chiếu

- UAT-AP-031 là Failed và tạo defect vì hệ thống không đáp ứng AC-01.
- UAT-AP-032 là Passed, có evidence cho AC-02.
- UAT-AP-033 là Blocked vì user test chưa có role baseline; chưa thể kết luận chức năng phân quyền đạt hay lỗi.
- REQ-AP-014 vẫn Not accepted vì AC-01 chưa đạt và AC-03 chưa được kiểm thử hợp lệ.
- Action cho AC-01: Finance configuration owner kiểm tra selection rule, sửa cấu hình, reviewer xác nhận transport, chạy lại UAT-AP-031.
- Action cho AC-03: IAM owner cấp role baseline đúng, kiểm tra SoD và chạy bằng user AP cùng user approver.
- Chỉ khi ba tiêu chí đạt, evidence đầy đủ và business/control owner ký thì requirement mới được Accepted.
- Nếu workaround không bảo đảm chặn thanh toán hóa đơn bị block, phải escalate; không dùng risk acceptance để bỏ qua kiểm soát trọng yếu.

## 17. Checklist truy vết và kế hoạch xử lý

### Requirement và tiêu chí

- [ ] Requirement ID, owner, business outcome và baseline đã được xác định.
- [ ] Acceptance criteria cụ thể, đo được và có bằng chứng mong đợi.
- [ ] Process/design/configuration reference được liên kết.
- [ ] Grain/phạm vi pháp nhân, vai trò và phụ thuộc được ghi.

### Test và evidence

- [ ] Mỗi tiêu chí bắt buộc có test case hoặc quyết định không áp dụng được duyệt.
- [ ] Test run có môi trường, dữ liệu, người thực hiện và thời điểm.
- [ ] Kết quả Pass/Fail/Blocked/Inconclusive được phân biệt.
- [ ] Evidence có ID và liên kết với test run.
- [ ] Truy vết được hai chiều từ requirement tới test và từ defect về requirement.

### Triage và action

- [ ] Root cause được xác minh, không suy đoán từ triệu chứng.
- [ ] Impact/severity và dependency được đánh giá.
- [ ] Có decision, action type, owner, approver và due date.
- [ ] Workaround có kiểm soát, người kiểm tra và ngày kết thúc.
- [ ] Deferred/risk acceptance có phê duyệt và liên kết release/change.
- [ ] Retest và regression criteria được xác định.

### Nghiệm thu và go-live

- [ ] Defect chỉ đóng sau retest/evidence.
- [ ] Requirement chỉ Accepted khi tất cả tiêu chí bắt buộc đạt và owner ký.
- [ ] Residual risk, blocked item và overdue action được báo cáo riêng.
- [ ] Critical/high issue được xử lý hoặc quyết định theo governance.
- [ ] Process, data, security và business owner ký đúng phạm vi.
- [ ] UAT exit criteria và go/no-go decision có hồ sơ.

**Đầu ra cần đạt:** Requirement Traceability Matrix nối từng yêu cầu với tiêu chí, quy trình/thiết kế, cấu hình, test case, test run và evidence; danh sách yêu cầu chưa được chấp nhận có nguyên nhân, mức độ ảnh hưởng và quyết định; Action Plan có owner, hạn, dependency, retest và bằng chứng; cùng biên bản sign-off ghi rõ phần được chấp nhận, phần còn điều kiện và rủi ro tồn dư. Đây là cơ sở để doanh nghiệp quyết định UAT đã đủ điều kiện đóng và hệ thống có sẵn sàng cho go-live hay chưa.
