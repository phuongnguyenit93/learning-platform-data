# Tổ chức hỗ trợ tăng cường theo nghiệp vụ, dữ liệu và kỹ thuật

## 1. Mục tiêu và bối cảnh Hypercare

Hypercare là giai đoạn hỗ trợ tăng cường ngay sau khi ERP được đưa vào vận hành. Trong giai đoạn này, khối lượng câu hỏi và sự cố thường tăng vì người dùng bắt đầu xử lý giao dịch thật, dữ liệu đầu kỳ được sử dụng, các hệ thống tích hợp chạy với lưu lượng thực tế và nhiều quy trình liên phòng ban diễn ra đồng thời. Đội dự án cần phản ứng nhanh, phối hợp nhiều chuyên môn và kiểm soát chặt tác động lên dữ liệu, tài chính và hoạt động doanh nghiệp.

**Hypercare** là mô hình hỗ trợ có thời hạn, có mức giám sát và nguồn lực cao hơn vận hành thường ngày. Mục tiêu là duy trì hoạt động ổn định, xử lý nhanh vấn đề sau go-live, phát hiện sai lệch trước khi chúng lan rộng, hỗ trợ người dùng thích nghi và chuyển giao có kiểm soát sang đội vận hành thường xuyên (Business-as-Usual – BAU).

Hypercare không chỉ là mở một nhóm chat để nhận câu hỏi. Mô hình phải có:
- Một đầu mối tiếp nhận và điều phối.
- Các tuyến hỗ trợ theo nghiệp vụ, dữ liệu và kỹ thuật.
- Quy trình phân loại, ưu tiên, xử lý và escalation.
- Theo dõi giao dịch, hàng đợi, batch, đối soát và lỗi lặp.
- Lịch trực, người thay thế và kênh liên lạc.
- Cơ chế ghi nhận bằng chứng và cập nhật trạng thái.
- Tiêu chí kết thúc Hypercare và bàn giao BAU.

Bài học thuộc chương **Hypercare** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, Hypercare phải hỗ trợ đồng thời quy trình nghiệp vụ, chất lượng dữ liệu, ứng dụng, hạ tầng, tích hợp, phân quyền và năng lực người dùng.

Sau bài học, người học có thể:
- Xác định mục tiêu, phạm vi, thời hạn và điều kiện bắt đầu/kết thúc Hypercare.
- Thiết kế mô hình command center, war room và các tuyến hỗ trợ.
- Phân công hỗ trợ nghiệp vụ, dữ liệu và kỹ thuật.
- Phân biệt incident, service request, problem, defect và change.
- Xây dựng severity, priority, SLA và escalation matrix.
- Điều phối sự cố liên phòng ban và theo dõi đến khi xác nhận kết quả nghiệp vụ.
- Thiết lập giám sát giao dịch, queue, batch, dữ liệu và đối soát.
- Tổ chức ca trực, báo cáo, knowledge transfer và chuyển giao BAU.
- Đánh giá hiệu quả Hypercare bằng KPI và tiêu chí nghiệm thu.

**Phạm vi:** thời lượng Hypercare, giờ hỗ trợ, SLA và ngưỡng KPI phải được dự án phê duyệt theo mức độ trọng yếu, số pháp nhân/site, quy mô người dùng, độ phức tạp tích hợp và năng lực support. Các con số trong ví dụ chỉ mang tính minh họa, không phải chuẩn bắt buộc cho mọi ERP.

## 2. Hypercare trong vòng đời triển khai ERP

Hypercare nối tiếp cutover/go-live và tạo cầu nối từ đội triển khai sang đội vận hành thường xuyên.

| Giai đoạn | Trọng tâm | Kết quả cần có |
|---|---|---|
| Trước go-live | Readiness, roster, runbook, knowledge transfer | Đủ người, quy trình và công cụ hỗ trợ |
| Cutover | Điều phối chuyển đổi, kiểm soát dữ liệu và mở hệ thống | Quyết định Go/No-go, evidence |
| Go-live day | Theo dõi giao dịch đầu tiên và sự cố trọng yếu | Hoạt động an toàn, có người trực |
| Hypercare | Phản ứng nhanh, ổn định quy trình và dữ liệu | Số sự cố và backlog giảm, BAU sẵn sàng |
| Transition to BAU | Chuyển ownership, SLA, tài liệu và backlog | Đội vận hành tiếp nhận chính thức |
| BAU | Hỗ trợ thường xuyên, problem/change management | Dịch vụ theo SLA vận hành |

Không nên ấn định ngày kết thúc chỉ theo lịch nếu các điều kiện ổn định chưa đạt. Ngược lại, cũng không nên duy trì Hypercare vô thời hạn mà không có tiêu chí chuyển giao, vì nguồn lực dự án sẽ bị giữ lại và trách nhiệm vận hành không rõ.

## 3. Phạm vi hỗ trợ tăng cường

### 3.1. Hỗ trợ nghiệp vụ

Tập trung vào việc người dùng hoàn thành đúng quy trình:
- Giải đáp thao tác theo vai trò.
- Hỗ trợ PR/PO, nhận hàng, invoice và thanh toán.
- Hỗ trợ sales order, delivery, billing và thu tiền.
- Hỗ trợ xuất/nhập/chuyển kho, kiểm kê, lot/serial.
- Hỗ trợ lệnh sản xuất, cấp phát vật tư, xác nhận và WIP.
- Hỗ trợ journal, AP/AR, closing và báo cáo.
- Hỗ trợ approval, delegation và phân tách nhiệm vụ.
- Phân biệt lỗi hệ thống với thao tác sai hoặc quy trình chưa thống nhất.

### 3.2. Hỗ trợ dữ liệu

Tập trung vào tính đúng, đủ và nhất quán:
- Kiểm tra master data và reference data.
- Xử lý duplicate, missing, invalid và orphan records.
- Theo dõi opening balance và open items.
- Đối soát subledger với GL.
- Đối soát ERP với WMS, MES, CRM, ngân hàng và hệ thống hóa đơn.
- Theo dõi giao dịch ngoại tuyến trong cutover.
- Kiểm soát thay đổi master nhạy cảm.
- Đánh giá tác động của sửa dữ liệu lên báo cáo và giao dịch đã phát sinh.

### 3.3. Hỗ trợ kỹ thuật

Tập trung vào khả năng hoạt động của nền tảng:
- ERP application, database, network và storage.
- Interface, API, middleware và message broker.
- Batch, job, scheduler và background processing.
- SSO, MFA, directory và provisioning.
- Monitoring, logging, alert và trace.
- Backup, restore, disaster recovery và capacity.
- Certificate, endpoint, secret và kết nối đối tác.
- Hiệu năng, queue backlog, lock, timeout và lỗi tài nguyên.

### 3.4. Hỗ trợ liên phòng ban

Nhiều sự cố không thuộc một nhóm duy nhất. Ví dụ invoice không được thanh toán có thể do supplier master, payment block, AP validation, bank mapping hoặc interface. Đầu mối Hypercare phải giữ ownership điều phối đến khi có kết luận, không yêu cầu người dùng tự tìm đúng nhóm kỹ thuật.

## 4. Phân biệt Hypercare, Service Desk và BAU

| Mô hình | Trách nhiệm chính | Cách vận hành |
|---|---|---|
| Hypercare | Ổn định hệ thống mới sau go-live | Tăng cường nguồn lực dự án và chuyên gia |
| Service Desk | Tiếp nhận, phân loại và hỗ trợ người dùng | Một đầu mối, ticket và SLA |
| L1 Support | Hướng dẫn cơ bản, kiểm tra thông tin và xử lý đã có hướng dẫn | Script/knowledge base |
| L2 Support | Phân tích nghiệp vụ, cấu hình và dữ liệu | Functional/data specialist |
| L3 Support | Phân tích code, nền tảng và lỗi phức tạp | Developer, architect, vendor |
| BAU | Vận hành và cải tiến thường xuyên | Ownership, SLA, problem/change process |

Hypercare có thể sử dụng cùng hệ thống ticket và tuyến L1/L2/L3 của BAU nhưng tăng cường người trực, quyền escalation và nhịp điều phối. Phải chỉ rõ khi nào một ticket chuyển từ đội dự án sang BAU và ai chấp nhận việc chuyển đó.

## 5. Mô hình điều hành: Command Center và War Room

### 5.1. Command Center

Command Center là đầu mối quản lý toàn cảnh:
- Theo dõi trạng thái dịch vụ và các domain.
- Tiếp nhận/escalate sự cố nghiêm trọng.
- Điều phối nguồn lực và thứ tự ưu tiên.
- Duy trì incident board và risk/decision log.
- Tổng hợp KPI và báo cáo cho lãnh đạo.
- Quyết định nhịp cập nhật và thông báo người dùng.
- Theo dõi điều kiện mở rộng/thu hẹp support.

Command Center không thay Process Owner quyết định nghiệp vụ và không tự phê duyệt thay đổi tài chính hoặc quyền truy cập.

### 5.2. War Room

War Room là phiên điều phối tập trung khi có sự cố nghiêm trọng hoặc sự cố liên phòng ban:
- Có incident commander hoặc người điều phối.
- Có technical lead và business lead.
- Có owner từng workstream liên quan.
- Có người ghi nhận timeline, quyết định và action.
- Có kênh trao đổi được phê duyệt.
- Có chu kỳ cập nhật tình trạng.
- Có điều kiện kết thúc phiên và theo dõi sau xử lý.

Không cần mở war room cho mọi câu hỏi sử dụng. Chỉ kích hoạt khi tác động, độ khẩn cấp hoặc số nhóm phụ thuộc cần phối hợp vượt khả năng xử lý thông thường.

### 5.3. Một incident commander

Với một incident lớn, chỉ định một người điều phối duy nhất để:
- Giữ mục tiêu xử lý và phạm vi ảnh hưởng.
- Giao task và owner.
- Theo dõi thời hạn.
- Tập hợp bằng chứng.
- Điều phối thông tin cho người dùng/lãnh đạo.
- Đề xuất containment, workaround hoặc rollback.
- Ghi quyết định và xác nhận phục hồi.

Chuyên gia kỹ thuật đưa ra phương án chuyên môn; Process Owner đánh giá ảnh hưởng nghiệp vụ; người có thẩm quyền quyết định chấp nhận rủi ro hoặc dừng dịch vụ.

## 6. Các tuyến hỗ trợ và cách định tuyến

| Tuyến | Phạm vi | Ví dụ |
|---|---|---|
| L1 – Service Desk/Key User | Hướng dẫn, ghi nhận và kiểm tra bước cơ bản | Không biết chọn loại chứng từ |
| L2 – Functional | Quy trình, cấu hình và nghiệp vụ module | PO không qua approval, invoice bị hold |
| L2 – Data | Master, mapping, migration và reconciliation | Supplier sai bank reference, AR sai partner |
| L2 – Integration | Message, mapping, queue và kết nối | WMS gửi GR nhưng ERP chưa nhận |
| L3 – Application/Platform | Code, database, infrastructure và performance | Dump, lock, timeout, resource exhaustion |
| Security | Identity, access, SoD và incident bảo mật | User trái quyền, leaver còn active |
| Vendor/Product Support | Lỗi sản phẩm hoặc cần xác nhận nhà cung cấp | Defect chuẩn sản phẩm, patch advisory |

Một ticket có thể cần nhiều tuyến nhưng chỉ có một incident owner. Nhóm tiếp nhận ban đầu chịu trách nhiệm định tuyến và cập nhật cho đến khi nhóm xử lý xác nhận nhận việc.

## 7. Phân loại yêu cầu và sự cố

### 7.1. Incident

Incident là gián đoạn hoặc suy giảm dịch vụ ngoài dự kiến. Ví dụ:
- Không tạo được PO hoặc sales order.
- Interface không chuyển được giao dịch.
- Người dùng không đăng nhập được.
- Job posting bị dừng.
- Báo cáo tài chính sai do lỗi xử lý.
- Hàng đợi tăng liên tục làm giao dịch chậm.

Mục tiêu incident management là khôi phục dịch vụ an toàn và giảm tác động.

### 7.2. Service Request

Yêu cầu dịch vụ được định nghĩa trước, không phải sự cố:
- Yêu cầu cấp quyền theo role đã duyệt.
- Yêu cầu hướng dẫn báo cáo.
- Yêu cầu mở khóa account theo quy trình.
- Yêu cầu thêm người dùng hoặc thiết bị.
- Yêu cầu cung cấp dữ liệu đã được phép.

Service request vẫn cần kiểm soát quyền và approval; không thực hiện chỉ vì người gửi yêu cầu.

### 7.3. Problem

Problem là nguyên nhân gốc hoặc nhóm nguyên nhân của một hay nhiều incident. Ví dụ:
- Nhiều lần timeout do connection pool cấu hình thiếu.
- Nhiều invoice bị sai account determination do mapping chung.
- Nhiều user bị cấp quyền dư do role template sai.

Problem management tìm root cause và giải pháp ngăn tái diễn, không chỉ đóng từng ticket riêng.

### 7.4. Defect và Change

- Defect là hành vi hệ thống khác với baseline đã duyệt.
- Change là thay đổi được yêu cầu ngoài baseline hoặc thay đổi có kiểm soát.
- Một defect có thể cần change để triển khai fix.
- Một change phải có impact assessment, test, approval và rollback plan.

Không dùng nhãn service request cho một lỗi dữ liệu hoặc kiểm soát nghiêm trọng để tránh escalation.

## 8. Severity, priority và SLA

### 8.1. Severity tham khảo

| Mức | Tác động | Ví dụ |
|---|---|---|
| P1/Critical | Dừng quy trình cốt lõi, sai lệch tài chính trọng yếu, rủi ro bảo mật nghiêm trọng | Không post được giao dịch trọng yếu; payment duplicate; user trái quyền duyệt |
| P2/High | Một domain/site quan trọng bị ảnh hưởng, nhiều người dùng không thể làm việc bình thường | Không nhận được GR tại site chính; invoice queue tắc |
| P3/Medium | Ảnh hưởng giới hạn, có cách xử lý được kiểm soát | Một báo cáo phụ lỗi, có báo cáo chuẩn thay thế |
| P4/Low | Tác động nhỏ, không ảnh hưởng dữ liệu/kiểm soát | Nhãn giao diện, bố cục hoặc hướng dẫn |

Severity phản ánh tác động; priority phản ánh thứ tự xử lý. Một P3 có thể cần xử lý ngay nếu sắp đến cut-off; một P2 có thể được xử lý sau khi đã có containment an toàn.

### 8.2. SLA mẫu

Các mốc dưới đây chỉ là ví dụ để thiết kế SLA. Dự án phải điều chỉnh theo hợp đồng, múi giờ, ca trực và khả năng hỗ trợ.

| Mức | Phản hồi ban đầu | Cập nhật khi đang xử lý | Mục tiêu khôi phục/giải pháp |
|---|---|---|---|
| P1 | 15 phút | 30 phút/lần | Containment ngay; mục tiêu phục hồi theo runbook |
| P2 | 30 phút | 60 phút/lần | Trong ca hỗ trợ hoặc theo mục tiêu đã duyệt |
| P3 | 4 giờ làm việc | Mỗi ngày làm việc | Theo kế hoạch xử lý |
| P4 | 1 ngày làm việc | Theo backlog | Release phù hợp |

Phải định nghĩa rõ SLA tính từ thời điểm ticket được ghi nhận hay được xác nhận; giờ làm việc, thời gian chờ người dùng/vendor và trạng thái paused. Không dùng thời gian phản hồi thay cho thời gian khôi phục.

### 8.3. SLA và business clock

Một incident có thể ảnh hưởng nhiều pháp nhân hoặc kỳ chốt. Cần xác định business clock:
- Thời điểm cutoff payment.
- Lịch đóng sổ.
- Lịch xuất hàng.
- Lịch chạy MRP/production.
- Ngày chốt thuế hoặc báo cáo.
- Thời gian giao nhận của nhà cung cấp.

Priority cần tính đến mốc nghiệp vụ sắp đến, không chỉ thời gian ticket đã mở.

## 9. Quy trình xử lý incident end-to-end

1. **Detect:** phát hiện qua người dùng, monitoring, batch, queue hoặc reconciliation.
2. **Log:** tạo ticket/incident ID, ghi thời gian, hệ thống và người báo.
3. **Acknowledge:** xác nhận đã tiếp nhận và cung cấp đầu mối.
4. **Classify:** xác định incident/request/problem/defect/change.
5. **Assess:** đánh giá severity, priority, phạm vi và business impact.
6. **Contain:** ngăn lỗi lan rộng, bảo vệ dữ liệu và hoạt động.
7. **Assign:** giao owner và các nhóm phụ thuộc.
8. **Diagnose:** thu thập log, trace, dữ liệu và tái hiện.
9. **Resolve/Workaround:** sửa lỗi hoặc áp dụng phương án tạm đã duyệt.
10. **Validate:** kiểm tra kết quả nghiệp vụ, dữ liệu và downstream.
11. **Communicate:** cập nhật người dùng và lãnh đạo theo nhịp đã định.
12. **Close:** người dùng/owner xác nhận, lưu evidence và mã nguyên nhân.
13. **Review:** mở problem record nếu cần phân tích root cause hoặc ngăn tái diễn.

Không đóng incident chỉ vì service đã lên. Phải xác nhận giao dịch bị ảnh hưởng đã được xử lý, replay hoặc disposition đúng; không còn duplicate, unknown hay số dư sai chưa giải quyết.

## 10. Kiểm soát containment và workaround

Containment nhằm hạn chế tác động trong lúc tìm nguyên nhân:
- Tạm dừng một interface bị lỗi nếu retry có thể tạo duplicate.
- Giữ invoice/payment trong exception queue nếu beneficiary chưa xác minh.
- Chặn một role hoặc account có dấu hiệu truy cập trái phép.
- Tạm dừng posting batch nếu dữ liệu đầu vào sai.
- Giới hạn phạm vi một site/module nếu có thể cô lập an toàn.

Workaround phải:
- Có Process Owner chấp thuận nếu ảnh hưởng quy trình.
- Giữ nguyên authorization, SoD và audit.
- Có maker-checker khi tác động tiền hoặc master nhạy cảm.
- Có giới hạn phạm vi và thời hạn.
- Có hướng dẫn và người chịu trách nhiệm.
- Có cách đối soát sau khi dịch vụ phục hồi.
- Có điều kiện dừng và kế hoạch quay lại quy trình chuẩn.

Không sửa trực tiếp database, bỏ validation, chia sẻ tài khoản hoặc gửi lại giao dịch mù để khôi phục nhanh. Các hành động đó có thể tạo sai lệch lớn hơn incident ban đầu.

## 11. Luồng hỗ trợ theo nghiệp vụ

### 11.1. Procure-to-Pay

Theo dõi:
- PR/PO approval và trạng thái phát hành.
- Supplier master, payment block và beneficiary verification.
- GR, lot, HU, location và quality disposition.
- Invoice matching, duplicate và tolerance.
- AP open items, payment proposal và bank response.
- Bank statement, clearing và GL.

Khi một payment bị Unknown, Treasury phải tra cứu lệnh gốc và đối chiếu sao kê trước khi retry. Không tạo payment instruction mới chỉ vì response timeout.

### 11.2. Order-to-Cash

Theo dõi:
- Customer master và credit status.
- Sales order, ATP và delivery block.
- Picking, goods issue và billing.
- AR open items, receipt và clearing.
- Credit limit, returns và dispute.

Khi đơn bán không được giao, cần xác định nguyên nhân thuộc customer hold, tồn kho, warehouse task, delivery interface hay authorization; không chỉ chuyển ticket cho nhóm Sales.

### 11.3. Plan-to-Produce

Theo dõi:
- MRP exception và material availability.
- BOM/routing/version.
- Production order release.
- Component issue, confirmation và scrap.
- WIP, costing và settlement.
- MES integration và shop-floor status.

Không tự điều chỉnh tồn hoặc xác nhận sản xuất để đóng ticket nếu chưa có chứng từ và xác nhận của Production/Inventory Owner.

### 11.4. Record-to-Report

Theo dõi:
- Posting period và journal.
- AP/AR/inventory subledger.
- GL control accounts.
- Bank reconciliation.
- Fixed asset và depreciation.
- Tax/reporting và closing jobs.

Sai lệch tổng số hoặc sai mapping phải được điều tra theo tài khoản, đối tác, chứng từ và kỳ. Không bù trừ hai variance trái dấu chỉ để tổng cân.

## 12. Luồng hỗ trợ dữ liệu và đối soát

### 12.1. Theo dõi các đối tượng trọng yếu

| Đối tượng | Kiểm tra | Owner |
|---|---|---|
| Business Partner | ID, role, bank/tax reference, status | Master Data Owner |
| Material | UOM, plant, valuation, lot/serial | Material Data Owner |
| Inventory | Quantity, location, stock type, value | Inventory Controller |
| AR/AP | Partner, invoice, due date, amount, status | Finance Owner |
| Fixed Asset | Asset ID, gross, depreciation, NBV | Asset Owner |
| Opening balance | Source/target key, control total, currency | Finance/Data Owner |
| User/Role | Identity, role, scope, effective date | Security/Access Owner |

### 12.2. Reconciliation sau go-live

Thiết lập lịch đối soát:
- Cuối mỗi ca/ngày trong giai đoạn đầu nếu rủi ro yêu cầu.
- Sau mỗi batch migration/delta.
- Sau interface outage hoặc replay.
- Sau điều chỉnh master nhạy cảm.
- Trước khi chạy payment hoặc đóng kỳ.
- Khi có incident ảnh hưởng dữ liệu.

Đối soát theo khóa, số lượng, tiền, trạng thái và thời điểm. Lưu source/target extract, query/report version, control total, variance, owner và disposition.

### 12.3. Exception queue

Mỗi exception cần:
- Record/business key.
- Source và target system.
- Loại sai lệch.
- Ngày giờ phát sinh.
- Severity và business impact.
- Owner và SLA.
- Containment.
- Hành động sửa/retry/reverse.
- Evidence và người xác nhận đóng.

Exception liên quan payment, inventory, customer/supplier identity, quyền đặc quyền hoặc kỳ kế toán phải được ưu tiên cao.

## 13. Luồng hỗ trợ kỹ thuật và vận hành

### 13.1. Application và database

Theo dõi:
- Application availability và error rate.
- Work process/thread/worker utilization.
- Database CPU, memory, storage và transaction log.
- Lock wait, long-running query và deadlock.
- Connection pool và connection leak.
- Batch/job duration và failure.
- Memory growth và restart frequency.

Khi có bottleneck, ghi nhận mốc thời gian, transaction, user, system trace và thay đổi gần nhất. Không chỉ restart dịch vụ mà không lưu evidence hoặc đánh giá tác động lên giao dịch đang xử lý.

### 13.2. Integration và middleware

Theo dõi:
- Message throughput và consumer lag.
- Queue depth, oldest message age và dead-letter.
- HTTP/API error, timeout và retry.
- Schema/mapping version.
- Correlation ID và business key.
- Duplicate suppression và unknown outcome.
- Certificate/endpoint/authentication.
- Source-target reconciliation.

Queue depth thấp không đủ chứng minh giao dịch hoàn tất. Phải đối chiếu target document và trạng thái nghiệp vụ.

### 13.3. Batch và scheduler

Mỗi job trọng yếu cần:
- Job name và owner.
- Schedule, dependency và expected duration.
- Input/output control total.
- Success/failure state.
- Retry policy và idempotency.
- Alert threshold.
- Recovery/restart procedure.
- Người xác nhận kết quả nghiệp vụ.

Một job báo Success nhưng không xử lý đủ record phải được coi là issue cho đến khi đối soát.

## 14. Identity, access và security support

Hypercare thường có nhiều yêu cầu mở khóa, cấp quyền tạm và hỗ trợ vendor. Phải giữ các nguyên tắc:
- Xác minh danh tính trước khi reset hoặc cấp lại credential.
- Role theo công việc và scope pháp nhân/site.
- Maker-checker và SoD cho thao tác nhạy cảm.
- Privileged access có approval, thời hạn và audit.
- Break-glass chỉ dùng theo quy trình khẩn cấp.
- Vendor/guest có sponsor và expiry.
- Leaver được disable theo SLA.
- Service account có owner, purpose và secret rotation.
- Không gửi password/token qua chat hoặc ticket.
- Thu hồi quyền tạm sau khi incident kết thúc.

Incident bảo mật cần được chuyển ngay đến Security Operations theo playbook, bảo toàn log và evidence, giới hạn truy cập và thông báo theo quy định nội bộ.

## 15. Tổ chức staffing và ca trực

### 15.1. Thành phần tối thiểu

Tùy quy mô, có thể cần:
- Hypercare Lead/Incident Manager.
- Service Desk coordinator.
- Process Owners/Key Users theo domain.
- Functional consultants.
- Data migration/reconciliation specialists.
- Integration/API specialists.
- Application/database/infrastructure support.
- Security/Identity support.
- Reporting/analytics specialist.
- Vendor support contact.
- Cutover/Operations representative.

### 15.2. Lịch trực

Lịch trực cần chỉ rõ:
- Ca làm việc và múi giờ.
- Primary và backup contact.
- Người có quyền escalation.
- Handover giữa các ca.
- Kênh nhận incident ngoài giờ.
- Điều kiện gọi vendor.
- Thời gian phản hồi theo severity.
- Người có quyền kích hoạt war room.

Không để một chuyên gia duy nhất nắm tri thức hoặc quyền xử lý trọng yếu. Cần người thay thế và tài liệu thao tác.

### 15.3. Handover giữa ca

Mỗi lần bàn giao phải có:
- Incident P1/P2 đang mở.
- Queue và batch status.
- Giao dịch unknown/pending.
- Reconciliation exception.
- Workaround đang hoạt động.
- Thay đổi đã triển khai.
- Rủi ro và decision cần theo dõi.
- Owner và next update time.

Người nhận ca xác nhận đã tiếp nhận các mục trọng yếu; không chỉ gửi một tin nhắn tóm tắt chung.

## 16. Nhịp điều hành hằng ngày

Một lịch tham khảo:

| Thời điểm | Hoạt động | Đầu ra |
|---|---|---|
| Đầu ca | Health check, queue, batch và incident review | Daily readiness |
| Sáng | Business/domain stand-up | Ưu tiên và owner |
| Giữa ngày | Reconciliation checkpoint | Variance/exception list |
| Chiều | Review P1/P2, workaround và fix | Action/decision log |
| Cuối ca | Handover và daily report | Open issue, risk, next shift |
| Theo lịch | Steering update | Trend, risk và quyết định |

Trong tuần đầu, có thể cần nhiều checkpoint trong ngày. Khi số incident và backlog giảm ổn định, giảm tần suất theo quyết định của Hypercare Lead và Process Owners.

### 16.1. Daily report

Báo cáo nên gồm:
- Incident mới, đã đóng và còn mở theo severity.
- Thời gian phản hồi và khôi phục.
- Ticket aging và SLA breach.
- Queue depth, oldest message và dead-letter.
- Batch/job failure.
- Pending/unknown business transactions.
- Reconciliation variance.
- Workaround và risk sắp hết hạn.
- User access issue.
- Training/support request trend.
- Quyết định cần lãnh đạo hỗ trợ.

## 17. KPI đánh giá hiệu quả Hypercare

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| Incident volume | Số incident theo ngày/domain/severity | Xu hướng ổn định |
| First response time | Thời điểm acknowledge − thời điểm tạo ticket | Khả năng tiếp nhận |
| Time to restore | Thời điểm phục hồi − thời điểm phát hiện/ghi nhận theo quy tắc | Tác động vận hành |
| Mean time to resolve (MTTR) | Tổng thời gian giải quyết / số incident đã giải quyết theo định nghĩa | Hiệu quả xử lý |
| SLA attainment | Ticket đạt SLA / ticket thuộc scope SLA | Tuân thủ hỗ trợ |
| Reopen rate | Ticket mở lại / ticket đã đóng | Chất lượng xử lý |
| Backlog aging | Số ticket quá ngưỡng tuổi | Rủi ro tồn đọng |
| Queue oldest age | Tuổi message lâu nhất chưa xử lý | Sức khỏe tích hợp |
| Pending business count | Giao dịch chưa có kết quả cuối | Rủi ro mất/treo giao dịch |
| Reconciliation variance | Số và giá trị variance chưa đóng | Chất lượng dữ liệu |
| Batch success rate | Job thành công / job dự kiến chạy | Ổn định vận hành |
| Knowledge transfer completion | Tài liệu/runbook đã bàn giao / tổng tài liệu cần bàn giao | BAU readiness |
| User support trend | Ticket theo nhóm câu hỏi | Nhu cầu đào tạo |
| Workaround expiry | Số workaround sắp hết hạn/quá hạn | Rủi ro tạm thời |

KPI phải có công thức, nguồn, population, owner và chu kỳ đo. Không tối ưu số ticket đóng bằng cách đóng ticket chưa xác nhận hoặc tách một incident lớn thành nhiều ticket nhỏ không có liên kết.

## 18. Quản lý workaround, known error và change trong Hypercare

- Workaround phải được Process Owner và owner kiểm soát phê duyệt.
- Known error cần mô tả triệu chứng, nguyên nhân đã biết, cách xử lý và giới hạn.
- Defect cần liên kết test case, build và retest.
- Change phải có impact assessment, approval, test và rollback.
- Emergency change cần phê duyệt theo quy trình khẩn cấp và hậu kiểm.
- Workaround có expiry và owner; không để tồn tại vô thời hạn.
- Sau fix, thu hồi hướng dẫn tạm và đối chiếu các giao dịch đã xử lý theo workaround.

Nếu workaround tạo giao dịch ngoài ERP, phải có reference, maker-checker và kế hoạch nhập/đối soát đúng một lần.

## 19. Giao tiếp với người dùng và lãnh đạo

### 19.1. Thông báo người dùng

Thông tin nên nêu:
- Dịch vụ/module bị ảnh hưởng.
- Nhóm user/site/pháp nhân.
- Thời điểm bắt đầu.
- Việc người dùng nên làm hoặc tạm dừng.
- Workaround đã được phê duyệt.
- Kênh cập nhật và thời gian cập nhật tiếp theo.
- Cách báo giao dịch khẩn cấp.

Không gửi thông tin nhạy cảm, dữ liệu cá nhân hoặc chi tiết bảo mật qua kênh không được phép.

### 19.2. Cập nhật lãnh đạo

Lãnh đạo cần thấy:
- Business impact.
- Phạm vi và thời gian ảnh hưởng.
- Mức độ nghiêm trọng.
- Containment đã áp dụng.
- Phương án và quyết định cần hỗ trợ.
- Rủi ro còn lại.
- Dự kiến khôi phục.
- Điều kiện để đóng incident.

Tránh báo cáo chỉ có mã lỗi kỹ thuật mà không giải thích tác động lên đơn hàng, giao hàng, thanh toán, sản xuất hoặc đóng sổ.

## 20. Ví dụ xử lý sự cố liên phòng ban

### 20.1. GR đã ghi ở WMS nhưng ERP chưa có receipt

1. Service Desk tạo incident, ghi PO, GR reference, site và thời điểm.
2. Integration kiểm tra message/correlation ID và queue.
3. Warehouse xác nhận hàng thực nhận và trạng thái WMS.
4. Functional kiểm tra PO, supplier, item và receiving rule.
5. Nếu message pending, xử lý theo retry policy sau khi kiểm tra idempotency.
6. Nếu ERP đã có GR, trả kết quả hiện hữu; không tạo receipt thứ hai.
7. Đối chiếu quantity, HU, location và inventory.
8. Warehouse/Inventory Owner xác nhận kết quả rồi mới đóng incident.

### 20.2. Payment Unknown sau timeout ngân hàng

1. Treasury đánh dấu payment instruction Unknown.
2. Dừng retry tự động nếu có nguy cơ gửi trùng.
3. Tra cứu trạng thái theo instruction reference gốc.
4. Đối chiếu bank statement và beneficiary.
5. Nếu đã debit, match và clear đúng AP item.
6. Nếu rejected, giữ lịch sử lệnh cũ và tạo replacement theo quy trình.
7. Nếu chưa xác định, giữ exception, owner và SLA.
8. Controller xác nhận số dư và bằng chứng trước khi đóng.

### 20.3. AR sai khách hàng sau migration

1. Finance phát hiện variance theo partner dù tổng AR cân.
2. Tạo data incident/problem, giữ source/target mapping và run ID.
3. Tạm dừng các hoạt động thu hồi hoặc gửi statement có thể đi sai khách.
4. Data Owner xác minh source key và target BP.
5. Thực hiện correction bằng chứng từ/quy trình được duyệt.
6. Đối soát lại open item, aging, customer statement và GL.
7. Xác nhận không tạo duplicate hoặc mất lịch sử.
8. Process Owner và Finance Controller ký kết quả.

### 20.4. Người dùng không thể duyệt do role sai

1. Xác minh identity, user, role, scope và workflow.
2. Kiểm tra approval matrix và SoD.
3. Không cấp role admin để giải quyết nhanh.
4. Yêu cầu đúng owner phê duyệt quyền cần thiết.
5. Provision thay đổi, kiểm tra effective date và audit.
6. Người dùng retest đúng transaction.
7. Thu hồi quyền tạm nếu có và lưu evidence.

## 21. Knowledge management và chuyển giao BAU

### 21.1. Tài liệu phải bàn giao

- Support model và contact tree.
- Service catalog và ticket categories.
- Incident/problem/change procedure.
- Runbook vận hành và recovery.
- Interface inventory và mapping owner.
- Batch/job schedule và dependency.
- Monitoring dashboard và alert thresholds.
- Data reconciliation procedure.
- Role catalog và access request process.
- Known error và workaround.
- Open defect/risk register.
- Backup/restore và disaster recovery.
- Vendor support entitlement và escalation.
- Training material và FAQ.

### 21.2. Knowledge transfer

Mỗi chủ đề cần:
- Người bàn giao và người tiếp nhận.
- Tài liệu/version.
- Buổi walkthrough.
- Thực hành xử lý tình huống.
- Câu hỏi/điểm chưa rõ.
- Bằng chứng người nhận thực hiện được.
- Người xác nhận hoàn tất.

Chỉ gửi file không chứng minh đội BAU đã hiểu và có thể thực hiện. Cần diễn tập một số tác vụ thường gặp và sự cố trọng yếu.

### 21.3. Chuyển ownership

Xác định rõ:
- Incident queue chuyển cho nhóm nào.
- Ai giữ open problem/defect.
- Ai theo dõi workaround và expiry.
- Ai chịu trách nhiệm reconciliation.
- Ai quản lý vendor ticket.
- Ai phê duyệt emergency change.
- Ai trực ngoài giờ.
- Ai chịu trách nhiệm service level sau dự án.

Không đóng Hypercare khi chưa có người tiếp nhận backlog và quyền xử lý.

## 22. Tiêu chí kết thúc Hypercare

Có thể xem xét kết thúc khi đồng thời:
- Incident P1 đã đóng hoặc có disposition được governance chấp thuận.
- Incident P2 trong ngưỡng ổn định và có owner BAU.
- Không còn pending/unknown transaction trọng yếu.
- Queue và batch hoạt động ổn định theo SLO.
- Reconciliation các domain đạt tolerance được duyệt.
- Workaround có owner, expiry và kế hoạch loại bỏ.
- Không còn access/security issue trọng yếu.
- Người dùng chủ chốt đã được đào tạo và có hỗ trợ.
- BAU đã nhận tài liệu, queue, runbook và quyền.
- Vendor/support escalation đã sẵn sàng.
- KPI cho thấy incident/backlog giảm ổn định qua chu kỳ được chọn.
- Process Owner, Operations Owner và Sponsor ký bàn giao.

Không nên dùng một con số ngày cố định làm điều kiện duy nhất. Có thể đặt thời lượng tối thiểu và tối đa theo kế hoạch, nhưng quyết định kết thúc phải dựa trên tiêu chí vận hành và bằng chứng.

## 23. Bộ test case xác nhận mô hình Hypercare

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| HC-01 | User gửi câu hỏi thao tác thông thường | L1 ghi nhận và hướng dẫn theo knowledge base |
| HC-02 | P1 ảnh hưởng quy trình critical | Incident commander được kích hoạt, escalation đúng SLA |
| HC-03 | Một ticket liên quan nhiều module | Có một incident owner và các workstream phối hợp |
| HC-04 | GR message timeout | Kiểm tra target trước retry, không tạo duplicate |
| HC-05 | Queue tăng vượt ngưỡng | Alert, owner và containment được kích hoạt |
| HC-06 | Payment Unknown | Không retry mù; inquiry và bank reconciliation |
| HC-07 | AP/GL variance | Finance/Data Owner điều tra theo chứng từ và tài khoản |
| HC-08 | User yêu cầu quyền khẩn cấp | Identity proofing, approval, expiry và audit |
| HC-09 | Leaver còn active | Security incident, disable theo SLA và reconciliation |
| HC-10 | Workaround thủ công cho giao dịch tài chính | Maker-checker, reference và reconciliation |
| HC-11 | Emergency change | Approval, test, rollback và post-implementation review |
| HC-12 | Batch báo Success nhưng thiếu record | Control total phát hiện, incident chưa được đóng |
| HC-13 | Incident đã khôi phục nhưng giao dịch chưa reconcile | Chưa đóng incident |
| HC-14 | Handover giữa ca | Owner nhận backlog, risk và next action |
| HC-15 | Ticket P3 quá hạn | Escalation theo SLA |
| HC-16 | Vendor chưa phản hồi | Owner nội bộ giữ incident và escalation |
| HC-17 | Workaround hết hạn | Reassess, dừng hoặc xin gia hạn đúng thẩm quyền |
| HC-18 | BAU tiếp nhận incident queue | Có walkthrough, quyền và acceptance evidence |
| HC-19 | Queue bằng 0 nhưng còn unknown business key | Hypercare chưa đạt exit criterion |
| HC-20 | Hypercare đề nghị kết thúc | Tất cả exit criteria và sign-off được kiểm tra |

## 24. Checklist nghiệm thu và bàn giao Hypercare

### Mô hình hỗ trợ
- [ ] Có Hypercare Lead và incident commander.
- [ ] Có command center, war room criteria và kênh liên lạc.
- [ ] Có L1/L2/L3 và owner theo domain.
- [ ] Có ma trận severity, priority, SLA và escalation.
- [ ] Có primary/backup roster và lịch trực.

### Nghiệp vụ và dữ liệu
- [ ] Process Owner theo từng domain được xác định.
- [ ] Các quy trình critical có hướng dẫn hỗ trợ.
- [ ] Reconciliation có owner, tần suất và tolerance.
- [ ] Pending/unknown và exception queue được giám sát.
- [ ] Master data và thay đổi nhạy cảm có approval.
- [ ] Giao dịch ngoại tuyến có register và xử lý đúng một lần.

### Kỹ thuật và bảo mật
- [ ] Monitoring, alert, log và trace hoạt động.
- [ ] Interface, queue, dead-letter và batch có owner.
- [ ] Backup/restore và recovery runbook sẵn sàng.
- [ ] Identity, role, SoD và privileged access được kiểm soát.
- [ ] Vendor support và escalation đã được kiểm tra.

### Điều hành và chuyển giao
- [ ] Daily report và KPI được phát hành.
- [ ] Incident/problem/change được quản lý trong hệ thống ticket.
- [ ] Workaround và residual risk có owner, expiry và approval.
- [ ] Knowledge transfer có bằng chứng thực hành.
- [ ] BAU đã nhận queue, runbook, access và backlog.
- [ ] Hypercare exit criteria được đánh giá.
- [ ] Process Owner, Operations Owner và Sponsor ký bàn giao.

**Ghi nhớ:** Hypercare là giai đoạn hỗ trợ tăng cường có thời hạn để bảo đảm ERP ổn định sau go-live và chuyển giao an toàn sang BAU. Một đầu mối điều phối chung kết nối ba luồng nghiệp vụ, dữ liệu và kỹ thuật; mỗi incident có owner, severity, SLA, bằng chứng và xác nhận kết quả cuối. Chỉ kết thúc Hypercare khi giao dịch, hàng đợi, đối soát, quyền truy cập, người dùng và đội vận hành đều đạt tiêu chí đã phê duyệt.
