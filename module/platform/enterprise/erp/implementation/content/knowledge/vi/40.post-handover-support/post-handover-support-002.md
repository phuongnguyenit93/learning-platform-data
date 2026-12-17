# Tiếp nhận phiếu lỗi kèm vai trò, mã chứng từ, thời điểm và phạm vi ảnh hưởng

## 1. Mục tiêu và bối cảnh hỗ trợ ERP sau bàn giao

Sau khi ERP được bàn giao cho đội vận hành, người dùng sẽ tiếp tục phát sinh câu hỏi, yêu cầu dịch vụ và sự cố trong công việc hằng ngày. Một phiếu lỗi (support ticket/incident ticket) chỉ hữu ích khi đội hỗ trợ có đủ thông tin để hiểu điều gì đã xảy ra, tái hiện hoặc truy vết giao dịch, xác định mức độ ảnh hưởng và giao đúng người xử lý.

Các mô tả như “ERP bị lỗi”, “không chạy được”, “số liệu sai” hoặc “đơn hàng biến mất” chưa đủ để điều tra. Đội hỗ trợ cần biết người dùng đang thao tác với vai trò nào, trên pháp nhân/site nào, chứng từ hoặc khóa giao dịch nào, xảy ra vào thời điểm nào, bước nào đã thực hiện, kết quả mong đợi và thực tế khác nhau ra sao, cùng phạm vi người dùng/giao dịch bị ảnh hưởng.

**Tiếp nhận phiếu lỗi có cấu trúc** là quy trình thu thập, xác minh, phân loại và định tuyến thông tin ban đầu để một sự cố có thể được điều tra an toàn và có thể truy vết. Chất lượng intake ảnh hưởng trực tiếp đến thời gian phản hồi, khả năng khôi phục, độ chính xác của phân loại severity và chất lượng bằng chứng khi cần escalation.

Bài học thuộc chương **Hỗ trợ ERP sau bàn giao** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, phiếu hỗ trợ phải ghi nhận được ngữ cảnh nghiệp vụ, dữ liệu, quyền truy cập, tích hợp và ảnh hưởng vận hành để đội BAU tiếp nhận và xử lý có trách nhiệm.

Sau bài học, người học có thể:
- Phân biệt incident, service request, defect, problem và change.
- Thu thập thông tin người dùng, vai trò, pháp nhân, site và phạm vi quyền.
- Ghi mã chứng từ, business key, correlation ID và trạng thái giao dịch.
- Ghi thời điểm, múi giờ, hệ thống và môi trường một cách nhất quán.
- Mô tả bước tái hiện, expected result và actual result.
- Đánh giá phạm vi ảnh hưởng, mức độ nghiêm trọng và độ khẩn cấp.
- Thu thập bằng chứng hữu ích nhưng không làm lộ mật khẩu, token hoặc dữ liệu nhạy cảm.
- Định tuyến ticket đến đúng owner và giữ một đầu mối cập nhật.
- Xác nhận kết quả nghiệp vụ trước khi đóng phiếu.

**Phạm vi:** mẫu trường, severity và SLA trong bài là khung tham khảo. Doanh nghiệp cần cấu hình theo mô hình service desk, giờ hỗ trợ, chính sách bảo mật, quy mô ERP và thỏa thuận vận hành đã phê duyệt. Không yêu cầu người dùng gửi mật khẩu, token, private key hoặc dữ liệu cá nhân không cần thiết qua ticket.

## 2. Vì sao thông tin intake phải có cấu trúc?

Một phiếu có đủ ngữ cảnh giúp:
- Nhận biết sự cố có thật hay là yêu cầu hướng dẫn.
- Tìm đúng chứng từ thay vì tìm theo tên người dùng chung chung.
- So sánh log ở ERP, middleware, WMS, MES, ngân hàng hoặc hệ thống liên quan.
- Xác định một giao dịch bị lỗi hay nhiều giao dịch cùng bị ảnh hưởng.
- Phân biệt lỗi thao tác, lỗi quyền, dữ liệu sai, cấu hình sai và lỗi kỹ thuật.
- Ước lượng tác động đến đơn hàng, giao hàng, thanh toán, sản xuất hoặc đóng sổ.
- Tránh retry hoặc nhập lại gây duplicate.
- Chuyển ticket giữa các nhóm mà không yêu cầu người dùng kể lại từ đầu.
- Đo SLA và phân tích nguyên nhân tái diễn.

Thiếu một trường quan trọng có thể dẫn đến hướng xử lý sai. Ví dụ, “không tạo được đơn” có thể do người dùng không có quyền, customer bị hold, material không hợp lệ, kỳ bán hàng đóng, interface timeout hoặc ERP đã tạo đơn nhưng response bị mất. Nếu không có user/role, business reference và timestamp, đội hỗ trợ khó phân biệt các khả năng này.

## 3. Phân biệt loại phiếu trước khi định tuyến

| Loại | Ý nghĩa | Ví dụ | Cách xử lý ban đầu |
|---|---|---|---|
| Incident | Dịch vụ bị gián đoạn hoặc suy giảm ngoài dự kiến | Không post được GR, payment queue treo | Khôi phục dịch vụ an toàn và giảm tác động |
| Service Request | Yêu cầu chuẩn đã có quy trình | Xin cấp role, mở khóa user, hướng dẫn báo cáo | Kiểm tra danh tính, approval và catalog |
| Defect | Hành vi hệ thống khác baseline/yêu cầu đã duyệt | Tính sai giá vốn, workflow bỏ qua approver | Tái hiện, liên kết test/requirement và giao đội sửa |
| Problem | Nguyên nhân gốc của một hay nhiều incident | Nhiều invoice lỗi do cùng mapping | Phân tích root cause và ngăn tái diễn |
| Change | Thay đổi có kiểm soát đối với hệ thống/quy trình | Thêm field, sửa approval rule | Impact assessment, approval, test và rollback |

Một incident có thể dẫn đến problem record hoặc defect record. Một defect có thể cần change để triển khai bản sửa. Service Desk không nên đổi nhãn một lỗi nghiêm trọng thành “hỏi đáp” chỉ để tránh SLA hoặc escalation.

## 4. Bộ thông tin tối thiểu của một phiếu lỗi

### 4.1. Thông tin nhận diện ticket

| Trường | Mục đích | Quy tắc |
|---|---|---|
| Ticket ID | Mã theo dõi duy nhất | Hệ thống cấp tự động |
| Created at | Thời điểm tạo phiếu | Lưu timestamp và timezone |
| Reporter | Người báo lỗi | Dùng danh tính nội bộ đã xác thực |
| Contact method | Kênh liên hệ phù hợp | Không đưa secret vào nội dung |
| Category/type | Incident/request/defect/problem/change | Có thể điều chỉnh sau triage |
| Short title | Tóm tắt sự cố | Nêu hành động + đối tượng + lỗi |
| Description | Mô tả tình huống | Dùng câu cụ thể, tránh suy đoán nguyên nhân |
| Status | Trạng thái xử lý | New, triage, assigned, in progress... |
| Related ticket | Ticket liên quan | Liên kết incident/problem/duplicate |

### 4.2. Người dùng, vai trò và phạm vi truy cập

Cần ghi:
- User ID hoặc mã nhân sự theo quy tắc nội bộ.
- Vai trò nghiệp vụ tại thời điểm xảy ra lỗi.
- Role/group ERP liên quan nếu người báo biết.
- Pháp nhân/company code.
- Plant/site/warehouse/sales organization hoặc đơn vị liên quan.
- Nhóm người dùng khác có cùng hiện tượng.
- Thiết bị/client/browser nếu có liên quan.
- Thao tác được phép theo quy trình hay đang bị từ chối.

Không ghi mật khẩu hoặc yêu cầu người dùng gửi ảnh có chứa credential. Không tự yêu cầu cấp role admin để “thử lại”. Nếu nghi ngờ quyền sai, Security/Access Owner kiểm tra assignment và audit log bằng kênh được phê duyệt.

### 4.3. Chứng từ và khóa giao dịch

Đây thường là nhóm thông tin quan trọng nhất để truy vết. Ghi các định danh phù hợp với quy trình:

| Domain | Mã cần ghi khi có |
|---|---|
| P2P | PR ID, PO ID, supplier ID, GR ID, invoice ID, AP document, payment instruction |
| O2C | Customer ID, customer PO, sales order, delivery, goods issue, billing, AR document |
| Inventory | Material, plant, storage location, lot/batch, serial, handling unit, material document |
| Production | Production order, BOM/routing version, material issue, confirmation, WIP/settlement |
| Finance | Company code, fiscal year/period, journal ID, GL account, cost/profit center |
| Bank | Bank account alias, statement ID/line, payment reference, transaction reference |
| Asset | Asset ID, subnumber, acquisition/retirement document |
| Integration | Source system, message ID, correlation ID, business key, interface/flow name |

Quy tắc:
- Ghi đúng ID từ chứng từ hoặc màn hình; không tự đoán.
- Nếu chưa có document ID, ghi business key và trạng thái gần nhất.
- Với giao dịch lặp, ghi cả ID lần gửi và khóa nghiệp vụ gốc.
- Với lỗi hàng loạt, cung cấp một số ví dụ đại diện và số lượng ước tính; không đính kèm toàn bộ dữ liệu nhạy cảm nếu chưa được phép.
- Không chỉ ghi tên khách hàng hoặc supplier nếu hệ thống có mã định danh.

### 4.4. Thời điểm và hệ thống

Mỗi sự cố cần có:
- Thời điểm bắt đầu quan sát được.
- Thời điểm thao tác gần nhất.
- Thời điểm lỗi xuất hiện.
- Thời điểm thử lại gần nhất.
- Múi giờ, ví dụ ICT (UTC+07:00).
- Môi trường: production, UAT, sandbox hoặc training.
- Hệ thống/module: ERP, WMS, MES, CRM, middleware, bank gateway...
- Phiên bản/build nếu người dùng hoặc monitoring biết.
- Có xảy ra liên tục, gián đoạn hay chỉ một lần.

Nên ghi timestamp đầy đủ thay vì “sáng nay” hoặc “lúc gần trưa”. Nếu người dùng chỉ nhớ khoảng thời gian, ghi rõ đó là ước lượng. Khi đối chiếu log nhiều hệ thống, kỹ thuật cần quy đổi về cùng timezone và giữ timestamp gốc.

### 4.5. Expected result và actual result

Mô tả:
- Người dùng định thực hiện hành động gì.
- Điều kiện trước khi thực hiện.
- Hệ thống đáng lẽ phải làm gì.
- Thực tế đã xảy ra gì.
- Thông báo lỗi hoặc mã lỗi nguyên văn.
- Giao dịch có được lưu/post hay chưa biết trạng thái.
- Có thay đổi dữ liệu hoặc chứng từ nào xuất hiện sau thao tác không.

Không viết “sai” mà không nói sai ở đâu. Ví dụ: “Sau khi chọn PO-4711 và bấm Post GR, expected là tạo một material document cho 40 chiếc tại K01; actual là màn hình timeout, chưa biết ERP đã ghi chứng từ hay chưa.”

### 4.6. Phạm vi ảnh hưởng

Cần xác định:
- Một user hay nhiều user.
- Một giao dịch hay nhiều giao dịch.
- Một site/pháp nhân hay nhiều đơn vị.
- Một module hay quy trình liên phòng ban.
- Có chặn công việc hoàn toàn hay chỉ làm chậm.
- Có ảnh hưởng tiền, hàng, khách hàng, supplier, kỳ kế toán hoặc nghĩa vụ pháp lý không.
- Có workaround được phê duyệt không.
- Có nguy cơ duplicate, mất dữ liệu hoặc sai quyền không.
- Mốc nghiệp vụ sắp tới: giao hàng, payment run, production shift, close deadline.

Ước lượng số lượng và giá trị bị ảnh hưởng nếu có thể, nhưng phải ghi rõ đó là ước tính hay số đã xác nhận.

## 5. Mẫu phiếu lỗi có thể tái sử dụng

### 5.1. Mẫu đầy đủ

~~~text
TICKET ID:
Created at / timezone:
Reporter / User ID:
Contact:
Type / Category:
Short title:

ENVIRONMENT:
ERP system / module:
Related system/interface:
Company code / entity:
Plant / site / warehouse / org:
User role / ERP role:
Affected users / teams:

BUSINESS DOCUMENT:
Document ID:
Business key:
Partner / customer / supplier ID:
Material / account / other key:
Related document IDs:
Message ID / Correlation ID:

TIME:
First observed at:
Last reproduced at:
Timezone:
Frequency: Always / Intermittent / One-time
Last successful transaction at:

STEPS:
1.
2.
3.

EXPECTED RESULT:
ACTUAL RESULT:
Exact error message / error code:
Was the transaction saved or posted? Yes / No / Unknown

IMPACT:
Affected process:
Affected users:
Affected transactions:
Affected entity/site:
Business deadline:
Financial / inventory / compliance impact:
Workaround available and approved?:
Estimated scope/value (mark estimate or confirmed):

EVIDENCE:
Screenshot/log/report reference:
Reproduction data:
Attachments approved for this ticket:
Sensitive data removed?:

INITIAL TRIAGE:
Severity:
Priority:
Potential security/data integrity issue?:
Containment required?:
Initial owner:
Next update due:
~~~

### 5.2. Mẫu rút gọn cho Service Desk

Khi người dùng gọi điện hoặc báo qua kênh hỗ trợ, L1 có thể ghi trước các trường:
1. Ai gặp lỗi và đang dùng vai trò nào?
2. Đang ở pháp nhân/site/module nào?
3. Mã chứng từ hoặc giao dịch nào?
4. Lỗi xảy ra lúc nào, timezone nào?
5. Đã thao tác những bước gì?
6. Expected và actual khác nhau ra sao?
7. Bao nhiêu người/giao dịch bị ảnh hưởng?
8. Có bị chặn công việc hoặc có deadline nào gần không?
9. Có thông báo lỗi, screenshot hoặc reference log không?
10. Có giao dịch nào có thể đã được ghi nhưng chưa nhận response không?

Các trường còn thiếu được cập nhật sau khi xác minh; không trì hoãn containment của P1 chỉ vì chưa thu đủ mọi chi tiết.

## 6. Cách viết tiêu đề và mô tả tốt

### 6.1. Tiêu đề

Tiêu đề nên theo mẫu:

**[Module/Process] – [Hành động] – [Đối tượng/ID] – [Triệu chứng]**

Ví dụ:
- [P2P] Post GR – PO-4711/GR dự kiến – timeout sau khi xác nhận.
- [O2C] Create Sales Order – customer C-104 – lỗi credit check.
- [Inventory] Transfer stock – material M-08/plant P01 – quantity không cập nhật.
- [Finance] Post journal – company CT01/period 09 – kỳ đã đóng.
- [Integration] WMS to ERP – correlation COR-8821 – message pending.

Tránh tiêu đề “Lỗi ERP”, “Cần hỗ trợ gấp” hoặc “Không được” vì không giúp định tuyến hay tìm kiếm.

### 6.2. Mô tả

Mô tả tốt gồm:
- Bối cảnh và mục tiêu nghiệp vụ.
- Điều kiện trước khi thao tác.
- Các bước đã làm.
- Kết quả mong đợi.
- Kết quả thực tế.
- Mốc thời gian.
- ID chứng từ và phạm vi ảnh hưởng.

Ví dụ:

“Ngày 18/06/2026 lúc 09:14 ICT, user U-204 với role Warehouse Operator tại CT01/K01 mở PO-4711 và xác nhận nhận 40 chiếc HH-08. Expected là tạo một GR và cập nhật PO open quantity từ 40 về 0. Actual là màn hình timeout sau khi bấm Post; hiện chưa xác định ERP đã commit GR hay chưa. Chưa thử lại để tránh tạo receipt trùng. Một kho và một PO bị ảnh hưởng; ca nhận hàng kết thúc lúc 10:00.”

Mô tả này cho đội hỗ trợ biết ai thao tác, quyền gì, chứng từ nào, thời điểm nào, kết quả mong đợi, trạng thái unknown và lý do cần kiểm tra trước retry.

## 7. Xác định phạm vi ảnh hưởng và business impact

### 7.1. Phạm vi kỹ thuật và phạm vi nghiệp vụ

Hai phạm vi có thể khác nhau:
- **Technical scope:** instance, interface, queue, API, job hoặc database bị ảnh hưởng.
- **Business scope:** pháp nhân, site, user, partner, quy trình, giao dịch và giá trị bị ảnh hưởng.

Một interface lỗi có thể chỉ là một thành phần kỹ thuật nhưng làm dừng nhiều quy trình nghiệp vụ. Ngược lại, một lỗi hiển thị trên một máy có thể không ảnh hưởng dữ liệu hay user khác.

### 7.2. Các chiều đánh giá

| Chiều | Câu hỏi |
|---|---|
| Users | Bao nhiêu người và vai trò nào bị ảnh hưởng? |
| Transactions | Bao nhiêu chứng từ/giao dịch bị lỗi hoặc chưa rõ? |
| Organization | Pháp nhân, plant, warehouse, sales org nào? |
| Process | P2P, O2C, production, inventory hay R2R? |
| Value | Tổng tiền/tồn kho/nghĩa vụ liên quan? |
| Time | Từ khi nào, kéo dài bao lâu, có deadline? |
| Control | Có ảnh hưởng SoD, approval, audit, compliance? |
| Data integrity | Có nguy cơ mất, trùng, sai hoặc ghi một phần? |
| Workaround | Có cách làm thay thế được phê duyệt? |

### 7.3. Tác động không chỉ là số người dùng

Một user kế toán có thể đang xử lý payment run 20 tỷ đồng; một lỗi chỉ ảnh hưởng một người nhưng có tác động lớn. Ngược lại, lỗi nhãn hiển thị ảnh hưởng 100 người có thể có severity thấp nếu không làm sai thao tác hoặc dữ liệu. Triage phải xét cả quy mô và hậu quả.

## 8. Phân loại severity và priority từ thông tin intake

### 8.1. Severity tham khảo

| Mức | Tiêu chí | Ví dụ |
|---|---|---|
| S1 – Critical | Dừng quy trình cốt lõi, sai lệch tài chính trọng yếu, mất dữ liệu hoặc rủi ro bảo mật nghiêm trọng | Payment duplicate, user trái quyền duyệt, không thể post giao dịch critical |
| S2 – High | Một domain/site quan trọng bị gián đoạn, nhiều người dùng bị ảnh hưởng | Không nhận được hàng tại kho chính, batch đóng sổ thất bại |
| S3 – Medium | Phạm vi giới hạn, có workaround được kiểm soát | Một báo cáo phụ lỗi nhưng có báo cáo chuẩn thay thế |
| S4 – Low | Ảnh hưởng nhỏ, không sai dữ liệu hoặc kiểm soát | Nhãn màn hình sai chính tả |

### 8.2. Priority

Priority quyết định thứ tự xử lý. Xem xét:
- Severity.
- Số lượng user/giao dịch.
- Giá trị và nghĩa vụ liên quan.
- Deadline nghiệp vụ.
- Có workaround an toàn không.
- Thời gian và dependency để khôi phục.
- Các incident khác đang cạnh tranh nguồn lực.

Không tự động suy ra priority chỉ từ severity. Một S3 có thể cần xử lý ngay trước giờ close; một S2 có thể được containment tạm trong khi xử lý P1.

### 8.3. Ma trận triage ban đầu

| Tình huống | Hướng phân loại |
|---|---|
| Một user không đăng nhập, các user khác bình thường | Kiểm tra identity/role/device trước khi kết luận incident hệ thống |
| Nhiều user cùng site không post được GR | Incident domain/site, ưu tiên theo tác động vận hành |
| Một payment timeout, chưa biết đã debit chưa | Unknown outcome; ngăn retry mù, kiểm tra ngân hàng |
| Nhiều payment cùng bị gửi hai lần | Critical data/financial incident, containment và reconciliation |
| Một báo cáo thiếu cột nhưng dữ liệu gốc đúng | Defect/reporting issue, đánh giá workaround |
| User yêu cầu cấp thêm quyền | Service request, cần approval |
| Nhiều invoice lỗi cùng mapping | Incident và problem candidate |
| Yêu cầu thêm trường chưa có trong baseline | Change request |

### 8.4. SLA intake

SLA cụ thể theo hợp đồng. Ví dụ tham khảo:
- S1: xác nhận tiếp nhận trong 15 phút, cập nhật mỗi 30 phút.
- S2: xác nhận trong 30 phút, cập nhật mỗi 60 phút.
- S3: xác nhận trong 4 giờ làm việc.
- S4: xác nhận trong 1 ngày làm việc.

SLA phản hồi không đồng nghĩa thời gian giải quyết. Phiếu phải ghi rõ timestamp tạo, timestamp acknowledge, trạng thái pause và lần cập nhật tiếp theo.

## 9. Thu thập bằng chứng an toàn và hữu ích

### 9.1. Bằng chứng nên thu thập

- Screenshot thể hiện màn hình, bước thao tác và thông báo lỗi.
- Document ID, business key và trạng thái.
- Timestamp, timezone và environment.
- Error code, correlation ID và message ID.
- Report/control total liên quan.
- Log reference hoặc trace ID do monitoring cung cấp.
- Các bước tái hiện và tần suất.
- Kết quả lần chạy thành công gần nhất.
- Ảnh hưởng trước/sau nếu có.

### 9.2. Bằng chứng không được yêu cầu

Không yêu cầu hoặc đính kèm:
- Password, PIN, OTP.
- Access token, refresh token, API key, private key.
- Cookie/session ID có thể dùng để truy cập.
- Toàn bộ dữ liệu khách hàng/nhân viên nếu chỉ cần một record đã mask.
- Thông tin tài khoản ngân hàng đầy đủ khi alias/reference là đủ.
- File dump chứa dữ liệu production không được phê duyệt.

Nếu log hoặc screenshot vô tình chứa secret, không sao chép vào ticket thường. Thực hiện quy trình bảo mật để gỡ/giới hạn truy cập, đánh giá exposure và rotate credential nếu cần.

### 9.3. Masking và phân quyền

- Dùng mã định danh hoặc dữ liệu đã mask khi có thể.
- Chỉ cho nhóm xử lý được phân quyền xem attachment.
- Lưu bằng chứng ở kho được phê duyệt.
- Ghi reference đến file thay vì gửi qua chat cá nhân.
- Thiết lập retention theo chính sách.
- Audit việc xem, tải và chia sẻ dữ liệu nhạy cảm.

## 10. Quy trình tiếp nhận và triage tại Service Desk

~~~text
Người dùng báo sự cố
       |
       v
L1 xác thực người báo và tạo Ticket ID
       |
       v
Thu thập user/role + entity/site + document ID
       |
       v
Ghi thời điểm/timezone + steps + expected/actual
       |
       v
Đánh giá phạm vi ảnh hưởng và business deadline
       |
       v
Có dấu hiệu P1/security/data integrity?
       |                         |
      Có                        Không
       |                         |
       v                         v
Containment/escalation       Phân loại type/severity
ngay, không chờ đủ form          |
       |                         v
       +-----------------> Giao owner theo domain
                                 |
                                 v
                        Xác nhận nhận việc và SLA
                                 |
                                 v
                        Điều tra / cập nhật / xử lý
                                 |
                                 v
                       Kiểm tra kết quả nghiệp vụ
                                 |
                                 v
                         Người báo xác nhận đóng
~~~

Các bước intake:
1. Xác thực người báo qua kênh nội bộ.
2. Tạo ticket và ghi thời điểm tiếp nhận.
3. Xác định type/category.
4. Thu thập vai trò, entity/site và module.
5. Thu thập document ID/business key/correlation ID.
6. Thu thập thời điểm, timezone, môi trường và tần suất.
7. Ghi steps, expected/actual và exact error.
8. Đánh giá phạm vi và business impact.
9. Ghi bằng chứng an toàn.
10. Đánh severity/priority ban đầu.
11. Giao owner và đặt next update.
12. Theo dõi đến khi có kết quả và xác nhận đóng.

## 11. Định tuyến theo nhóm xử lý

| Dấu hiệu | Owner chính | Nhóm phối hợp |
|---|---|---|
| Quy trình/approval sai | Functional Process Owner | Security, Finance/Procurement |
| Master data sai | Master Data Owner | Business Data Owner, Functional |
| Migration/opening balance sai | Data Migration/Finance Owner | Controller, Data Lead |
| Interface/message pending | Integration Lead | Source/Target Owner, Functional |
| Database/lock/performance | Technical/Application Owner | DBA, Infrastructure |
| Access/SoD/security | Security Owner | Process Owner, IAM |
| Báo cáo/KPI sai | Report Owner | Data Owner, Finance |
| Hướng dẫn thao tác | L1/Key User | Functional nếu cần |
| Product defect | Application Lead/Vendor | Functional, Test Owner |

Một ticket liên phòng ban phải có một primary owner hoặc incident manager giữ trách nhiệm điều phối. Các nhóm phối hợp cập nhật phần việc của mình, không đóng ticket riêng lẻ khiến người dùng mất đầu mối.

## 12. Ví dụ phiếu lỗi theo quy trình ERP

### 12.1. P2P – GR timeout sau khi bấm Post

**Tiêu đề:** [P2P] Post GR – PO-4711 – timeout, chưa rõ trạng thái commit.

Thông tin:
- Reporter: U-204.
- Vai trò: Warehouse Operator.
- Pháp nhân/kho: CT01/K01.
- PO: PO-4711.
- Dự kiến nhận: 40 chiếc HH-08.
- Thời điểm: 18/06/2026 09:14 ICT (UTC+07:00).
- Environment: Production.
- Expected: một GR được tạo, PO open quantity từ 40 về 0.
- Actual: timeout sau khi bấm Post.
- Status: Unknown; chưa xác nhận ERP đã commit.
- Impact: một PO, một kho; ca nhận hàng kết thúc 10:00.
- Action ban đầu: không bấm Post lại; Integration/Warehouse kiểm tra GR document và message reference.

**Vì sao đủ thông tin:** có user/role, site, chứng từ, material/quantity, timestamp, expected/actual và cảnh báo unknown. Đội hỗ trợ có thể tra cứu trước retry để tránh nhận hàng hai lần.

### 12.2. O2C – Sales order không qua credit check

**Tiêu đề:** [O2C] Create order – C-104/PO-C104-22 – credit check reject.

Thông tin:
- Reporter: U-115, Sales Order Clerk.
- Company/sales org: CT01/VN01.
- Customer: C-104.
- Customer PO: PO-C104-22.
- Thời điểm: 18/06/2026 10:22 ICT.
- Expected: order được tạo hoặc chuyển approval theo credit policy.
- Actual: reject code CR-017.
- Scope: một customer, một order; chưa xác định có customer khác bị ảnh hưởng.
- Evidence: screenshot đã mask, order reference, credit status report.
- Owner: Credit/AR Functional; phối hợp Customer Master Owner.
- Lưu ý: không tự gỡ credit block để tạo đơn.

### 12.3. Finance – báo cáo AR sai đối tác

**Tiêu đề:** [AR] Customer aging – AR-01 – khoản quá hạn hiển thị dưới BP-B.

Thông tin:
- Reporter: Finance Analyst.
- Vai trò: AR Accountant.
- Company code: CT09.
- Source key: AR-01.
- Target BP đang hiển thị: BP-B; expected BP-A.
- Kỳ: 09/2026.
- Thời điểm phát hiện: 01/10/2026 08:30 ICT.
- Expected: 80 triệu thuộc BP-A, due date 25/09.
- Actual: khoản 80 triệu hiển thị dưới BP-B.
- Scope: một khoản mở; có thể ảnh hưởng tuổi nợ và hoạt động thu hồi.
- Owner: Data Migration/Finance Controller.
- Action: giữ source-target mapping và run ID; tạm dừng gửi statement/collection liên quan đến bản ghi sai; đối chiếu và sửa theo quy trình được duyệt.

### 12.4. Integration – message pending từ WMS

**Tiêu đề:** [Integration] WMS to ERP – COR-8821 – GR message pending.

Thông tin:
- Source: WMS.
- Target: ERP Production.
- Correlation ID: COR-8821.
- Message ID: MSG-774.
- Business reference: PO-8821/GR-8821.
- Thời điểm: 18/06/2026 11:05 ICT.
- Expected: một GR được ghi vào ERP và trả kết quả cho WMS.
- Actual: message còn pending, chưa có ERP document ID.
- Scope: một kho, 12 giao dịch đang chờ theo dashboard.
- Owner: Integration Lead; Warehouse Owner xác nhận hàng thực nhận.
- Action: kiểm tra queue/target trước retry, báo số pending và oldest age.

## 13. Xác nhận ticket và tránh ticket trùng

Khi tiếp nhận nhiều báo cáo cùng hiện tượng:
- Tìm ticket theo module, error code, business key, correlation ID và khoảng thời gian.
- Nếu cùng một incident, liên kết ticket mới vào parent incident.
- Giữ reporter và các giao dịch bị ảnh hưởng riêng.
- Không xóa ticket trùng nếu nó chứa evidence hoặc scope khác.
- Parent incident có owner và status chung; các child ticket giữ chi tiết từng user/transaction.
- Nếu lỗi cùng nguyên nhân lặp lại, mở problem record.

Ticket trùng không có nghĩa giao dịch trùng. Hai ticket có thể nói về một incident nhưng chứa hai chứng từ khác nhau; ngược lại một ticket có thể phản ánh một giao dịch bị gửi nhiều lần.

## 14. Quy tắc timestamp, timezone và correlation

### 14.1. Timestamp

Nên lưu:
- Created timestamp.
- First observed timestamp.
- Event/transaction timestamp.
- ERP posting timestamp.
- Interface receive timestamp.
- Last reproduced timestamp.
- Acknowledge/assignment/resolve/close timestamp.

Ghi rõ timezone và phân biệt thời điểm nghiệp vụ với thời điểm hệ thống nhận message. Không dùng timestamp của ticket thay cho thời điểm giao dịch nếu chúng khác nhau.

### 14.2. Correlation và business key

Correlation ID liên kết log qua nhiều hệ thống; business key nhận diện yêu cầu nghiệp vụ. Message ID nhận diện một lần truyền. Cần ghi loại ID và nguồn tạo ra nó.

Ví dụ:
- Business key: EXT/A/VN01/Create/PO-4711.
- Message ID: MSG-A1.
- Correlation ID: COR-A.
- Target document: SO-8101.

Một business key có thể có nhiều message ID do retry. Khi điều tra, không coi mỗi message ID là một đơn hàng mới.

## 15. Trạng thái ticket và quy tắc cập nhật

| Trạng thái | Ý nghĩa | Điều kiện chuyển |
|---|---|---|
| New | Ticket vừa được tạo | Có Ticket ID |
| Triage | Đang xác minh và phân loại | Có type, severity sơ bộ |
| Assigned | Đã giao owner | Owner xác nhận nhận việc |
| In Progress | Đang điều tra/xử lý | Có action và next update |
| Pending User | Cần thông tin từ người báo | Nêu rõ trường thiếu và hạn phản hồi |
| Pending Vendor | Chờ nhà cung cấp | Có case reference và owner nội bộ |
| Monitoring | Đã áp dụng fix/workaround, theo dõi | Có tiêu chí ổn định |
| Resolved | Có kết quả xử lý | Đã kiểm tra nghiệp vụ |
| Closed | Người báo/owner xác nhận | Evidence và closure code đầy đủ |
| Reopened | Lỗi tái diễn hoặc chưa hết | Có bằng chứng mới |

Không để ticket ở Pending User chỉ vì đội hỗ trợ chưa định tuyến. Nếu thông tin có thể lấy từ log hoặc hệ thống nội bộ, đội hỗ trợ phải tự kiểm tra theo quyền của mình.

## 16. Xác nhận xử lý và đóng ticket

Trước khi đóng:
- Xác nhận lỗi đã hết hoặc có disposition được chấp thuận.
- Kiểm tra chứng từ/giao dịch có trạng thái cuối đúng.
- Kiểm tra không phát sinh duplicate hoặc dữ liệu một phần.
- Đối chiếu downstream nếu ảnh hưởng interface, inventory, AP/AR hoặc GL.
- Xác nhận người dùng có thể hoàn thành tác vụ.
- Lưu fix/workaround, build/config version và evidence.
- Ghi root cause hoặc mã phân loại nếu đã biết.
- Ghi workaround expiry và owner nếu chưa có fix lâu dài.
- Gửi thông báo kết quả cho reporter.
- Cập nhật knowledge base nếu có giá trị tái sử dụng.

“Server đã hoạt động” hoặc “developer đã sửa” chưa đủ để đóng ticket. Cần xác nhận kết quả nghiệp vụ và dữ liệu.

## 17. KPI và chất lượng intake

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| First response time | Acknowledge − Created | Tốc độ tiếp nhận |
| Time to assign | Owner accepted − Created | Tốc độ định tuyến |
| First contact resolution | Ticket giải quyết tại L1 / ticket đủ điều kiện | Chất lượng hướng dẫn |
| Reassignment rate | Ticket đổi owner nhiều lần / tổng ticket | Chất lượng routing |
| Missing information rate | Ticket thiếu trường bắt buộc sau triage / tổng ticket | Chất lượng intake |
| Reopen rate | Ticket reopened / ticket resolved | Chất lượng xác nhận |
| Duplicate ticket rate | Ticket liên kết parent / tổng ticket | Xu hướng incident lặp |
| SLA attainment | Ticket đạt SLA / ticket thuộc SLA | Hiệu quả hỗ trợ |
| Unknown transaction aging | Tuổi giao dịch chưa rõ kết quả | Rủi ro dữ liệu/giao dịch |
| Business impact duration | Thời gian quy trình bị ảnh hưởng | Tác động vận hành |

KPI cần định nghĩa population, ngoại lệ, nguồn và chu kỳ. Không khuyến khích L1 đóng nhanh bằng cách đánh dấu resolved khi chưa xác nhận nghiệp vụ.

## 18. Các lỗi thường gặp khi lập phiếu

| Mô tả yếu | Thông tin cần bổ sung |
|---|---|
| “Không tạo được đơn” | User/role, customer, PO, sales org, timestamp, error, expected/actual |
| “Kho bị sai tồn” | Material, plant, location, lot, UOM, document ID, snapshot time |
| “Payment chưa chạy” | Supplier, invoice, payment instruction, bank reference, status, statement |
| “Báo cáo sai” | Report ID/version, kỳ, entity, filter, expected/actual, source reference |
| “Giao diện bị lỗi” | URL/module/screen, user role, browser/device, bước, timestamp |
| “Dữ liệu mất” | Source key, target key, run ID, last known state, evidence |
| “Hệ thống chậm” | Transaction, time window, user/site, latency quan sát, số người ảnh hưởng |
| “Không có quyền” | User, role hiện tại, action, entity/site, approval reference |

Một phiếu tốt không cần dài nếu mọi trường quan trọng được ghi đúng. Tránh sao chép hàng trăm dòng log hoặc kể lại suy đoán nguyên nhân không có bằng chứng.

## 19. Bộ test case cho quy trình tiếp nhận phiếu lỗi

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| TKT-01 | User báo lỗi nhưng thiếu user ID | L1 xác minh danh tính trước khi xử lý |
| TKT-02 | Có user ID nhưng không có role/context | Bổ sung role và scope tại thời điểm lỗi |
| TKT-03 | Có tên khách nhưng thiếu customer ID | Yêu cầu hoặc tra cứu mã định danh |
| TKT-04 | Có PO ID và message ID nhưng chưa rõ trạng thái commit | Ghi Unknown, kiểm tra target trước retry |
| TKT-05 | Timestamp ghi “sáng nay” | Xác minh khoảng thời gian và timezone |
| TKT-06 | Ticket có timestamp UTC và ICT | Chuẩn hóa để so log, giữ timestamp gốc |
| TKT-07 | Một user bị lỗi nhưng nhiều user khác bình thường | Kiểm tra user/role/device trước khi mở incident diện rộng |
| TKT-08 | Nhiều user cùng site không post được GR | Tạo incident theo domain/site, đánh giá scope |
| TKT-09 | Một ticket có nhiều chứng từ lỗi | Ghi sample IDs và số lượng, không bỏ mất danh sách nguồn |
| TKT-10 | Screenshot chứa token/password | Không lưu vào ticket thường; xử lý theo security process |
| TKT-11 | Payment timeout, chưa biết đã debit chưa | Không retry mù; chuyển Treasury/Bank Ops |
| TKT-12 | AR sai partner nhưng tổng AR vẫn cân | Giao Data/Finance, reconcile theo source key |
| TKT-13 | WMS message pending nhưng queue chưa đầy | Ghi correlation, business key và target status |
| TKT-14 | Ticket trùng cùng incident | Liên kết parent, giữ evidence và scope riêng |
| TKT-15 | Ticket được chuyển qua ba nhóm | Có primary owner giữ cập nhật và SLA |
| TKT-16 | User xin cấp quyền qua incident ticket | Chuyển service request, yêu cầu approval |
| TKT-17 | Lỗi tái diễn do cùng root cause | Mở problem record |
| TKT-18 | Workaround được dùng nhưng chưa có owner/expiry | Chưa chấp nhận; bổ sung governance |
| TKT-19 | Developer báo fix xong nhưng user chưa xác nhận | Chưa đóng ticket; kiểm tra nghiệp vụ |
| TKT-20 | Server up nhưng giao dịch còn pending/duplicate | Chưa đóng; reconcile và xác nhận trạng thái cuối |

## 20. Checklist nghiệm thu phiếu lỗi

### Người dùng và quyền
- [ ] Reporter được xác thực.
- [ ] User ID và contact nội bộ hợp lệ.
- [ ] Vai trò nghiệp vụ và role ERP tại thời điểm lỗi được ghi.
- [ ] Pháp nhân, site, warehouse hoặc organization được xác định.
- [ ] Phạm vi user/team khác bị ảnh hưởng được hỏi.

### Chứng từ và thời điểm
- [ ] Document ID hoặc business key được ghi.
- [ ] Các chứng từ liên quan được liên kết.
- [ ] Message ID/correlation ID có khi lỗi tích hợp.
- [ ] Timestamp, timezone và môi trường được ghi.
- [ ] Phân biệt thời điểm nghiệp vụ và thời điểm interface nhận message.
- [ ] Expected result và actual result rõ ràng.

### Phạm vi và bằng chứng
- [ ] Số user/giao dịch và domain bị ảnh hưởng được ước lượng hoặc xác nhận.
- [ ] Business impact, deadline và rủi ro dữ liệu được đánh giá.
- [ ] Severity/priority ban đầu có rationale.
- [ ] Screenshot/log/reference hữu ích và an toàn.
- [ ] Không có password, token, private key hoặc dữ liệu nhạy cảm không cần thiết.

### Định tuyến và xử lý
- [ ] Ticket type/category đúng.
- [ ] Có primary owner và nhóm phối hợp.
- [ ] SLA, next update và escalation được xác định.
- [ ] Giao dịch Unknown được kiểm tra trước retry.
- [ ] Ticket trùng được liên kết, không mất evidence.
- [ ] Kết quả nghiệp vụ và downstream đã được xác nhận trước khi đóng.
- [ ] Root cause/knowledge article được cập nhật khi phù hợp.

**Ghi nhớ:** Một phiếu hỗ trợ tốt phải giúp đội BAU trả lời được năm câu hỏi: ai gặp lỗi và đang dùng vai trò nào; giao dịch/chứng từ nào bị ảnh hưởng; lỗi xảy ra lúc nào và ở hệ thống nào; kết quả mong đợi khác thực tế ra sao; phạm vi và hậu quả nghiệp vụ đến đâu. Khi có user/role, document/business key, timestamp/timezone, expected/actual và impact scope, đội hỗ trợ có thể truy vết, định tuyến và xử lý nhanh hơn mà vẫn bảo vệ dữ liệu và kiểm soát ERP.
