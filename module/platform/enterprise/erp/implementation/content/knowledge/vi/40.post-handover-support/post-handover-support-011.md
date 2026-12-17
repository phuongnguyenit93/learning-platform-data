# Diễn tập hỗ trợ khi tác vụ tính giá cuối kỳ dừng giữa chừng và có giao dịch mới phát sinh

## 1. Mục tiêu và bối cảnh hỗ trợ ERP sau bàn giao

Trong dịch vụ **ERP_IMPLEMENTATION**, sau bàn giao, đội vận hành phải hỗ trợ các tác vụ định kỳ như tính giá tồn kho, tính giá thành, phân bổ chi phí, tính WIP, xác định variance và kết chuyển cuối kỳ. Những tác vụ này thường phụ thuộc vào dữ liệu từ nhiều phân hệ. Nếu một job dừng giữa chừng, dữ liệu đã được xử lý một phần; trong lúc đội hỗ trợ điều tra, kho hoặc sản xuất vẫn có thể phát sinh giao dịch mới.

Đây là tình huống có rủi ro cao. Nếu chạy lại job mà không xác định checkpoint và trạng thái commit, hệ thống có thể ghi nhận trùng bút toán hoặc tính giá trên một tập dữ liệu không nhất quán. Nếu bỏ qua giao dịch mới, giá vốn và giá trị tồn có thể thiếu. Nếu đưa giao dịch mới vào sai kỳ, báo cáo tài chính và đối chiếu liên phân hệ có thể sai.

Bài này hướng dẫn cách tổ chức diễn tập hỗ trợ để:

- Phát hiện và khoanh vùng job tính giá dừng giữa chừng.
- Xác minh job đã tính toán, cập nhật hay post dữ liệu tới bước nào.
- Kiểm soát giao dịch phát sinh trong thời gian job dừng.
- Quyết định resume từ checkpoint hay chạy lại từ baseline an toàn.
- Ngăn ghi trùng, tính thiếu hoặc trộn kết quả giữa các lần chạy.
- Đối chiếu kết quả costing với tồn kho, sản xuất và General Ledger.
- Điều phối nghiệp vụ, kỹ thuật, dữ liệu và tài chính trong cửa sổ đóng kỳ.

Mục tiêu là khôi phục tác vụ có kiểm soát, bảo toàn dấu vết của lần chạy lỗi, xử lý đúng giao dịch phát sinh và chỉ xác nhận hoàn tất khi kết quả tính giá và bút toán liên quan đã được đối soát.

## 2. Phạm vi tác vụ tính giá cuối kỳ

Tùy thiết kế ERP, “tính giá cuối kỳ” có thể bao gồm một hoặc nhiều bước:

- Tính giá thực tế hoặc cập nhật giá bình quân.
- Đánh giá lại tồn kho và hàng đang vận chuyển.
- Tính WIP (sản phẩm dở dang).
- Tính variance của lệnh sản xuất.
- Phân bổ chi phí sản xuất chung.
- Settlement lệnh sản xuất hoặc đối tượng chi phí.
- Tính giá vốn và cập nhật giá trị xuất kho.
- Tạo bút toán hoặc chuyển kết quả sang FI/GL.

Không phải hệ thống nào cũng thực hiện các bước này trong một job duy nhất. Một số giải pháp tách calculation, release, settlement và posting thành các job riêng. Runbook phải ghi rõ job nào chỉ tính toán, job nào cập nhật dữ liệu nghiệp vụ và job nào tạo bút toán.

### 2.1. Phân biệt các trạng thái hoàn tất

| Trạng thái | Ý nghĩa | Bằng chứng cần xem |
|---|---|---|
| Scheduled | Job được lập lịch. | Job definition và thời điểm dự kiến. |
| Running | Job đang chạy. | Job ID, worker, heartbeat và log. |
| Calculated/Previewed | Đã tính kết quả nhưng chưa release/post. | Calculation run, kết quả preview và input snapshot. |
| Partially processed | Một phần đối tượng đã xử lý. | Checkpoint, object list, log theo từng đối tượng. |
| Failed/Cancelled | Job dừng do lỗi hoặc bị hủy. | Error, thời điểm dừng và bước cuối. |
| Released/Settled | Kết quả được xác nhận hoặc settlement đã thực hiện. | Settlement document/status và đối tượng đã xử lý. |
| Posted | Bút toán đã được ghi nhận. | Accounting document, posting date và ledger. |
| Reconciled | Kết quả đã được đối chiếu và xác nhận. | Reconciliation report và sign-off. |

Trạng thái hoàn tất của scheduler không tự động chứng minh costing đã post và đối soát. Cần kiểm tra trạng thái nghiệp vụ và chứng từ kế toán.

## 3. Mục tiêu và nguyên tắc của buổi diễn tập

Buổi diễn tập phải kiểm chứng cả kỹ thuật lẫn vận hành:

1. Người trực nhận cảnh báo và xác định đúng job/run ID.
2. Đội hỗ trợ tìm được điểm dừng và trạng thái commit.
3. Giao dịch mới phát sinh được ghi nhận, phân loại và giữ dấu vết.
4. Process Owner quyết định giao dịch mới thuộc kỳ hiện tại hay kỳ tiếp theo.
5. Đội kỹ thuật chọn resume/rerun dựa trên khả năng của hệ thống.
6. Kết quả được tính lại trên tập đầu vào nhất quán.
7. Bút toán không bị post trùng.
8. Inventory, WIP, variance, cost of goods sold và GL được đối chiếu.
9. Người có thẩm quyền ký xác nhận và bàn giao trạng thái.

Không dùng production thật để thử dừng job hoặc tạo lỗi có chủ đích. Diễn tập trên môi trường được phê duyệt, với dữ liệu đại diện và phương án reset/restore rõ ràng.

## 4. Điều kiện chuẩn bị trước khi chạy job

### 4.1. Xác định phạm vi job

Ghi rõ:

- Company code, plant, warehouse và valuation area.
- Fiscal period, posting period và timezone.
- Material, production order, cost center hoặc cost object thuộc phạm vi.
- Costing variant, valuation method và version cấu hình liên quan.
- Loại job: calculation, actual costing, WIP, variance, settlement hay posting.
- Danh sách job tiền đề và thứ tự chạy.
- Người lập, người giám sát, người phê duyệt và người nhận cảnh báo.

### 4.2. Chốt dữ liệu đầu vào

Trước khi bắt đầu, lưu baseline hoặc snapshot theo khả năng của ERP:

- Goods receipt, goods issue và stock transfer.
- Production confirmation, scrap, rework và activity confirmation.
- Invoice/credit note liên quan tới giá mua hoặc landed cost.
- Giá vật tư, BOM, routing, work center và activity rate.
- Overhead rate, allocation rule và cost center balance.
- WIP, production order status và settlement rule.
- Giao dịch đang chờ interface, queue hoặc batch.
- Giao dịch offline và late posting đã được phê duyệt.

Ghi timestamp, bộ lọc, period, run ID và số lượng bản ghi. Nếu hệ thống không hỗ trợ snapshot bất biến, phải lưu danh sách đầu vào hoặc báo cáo đủ để tái lập tập dữ liệu của lần chạy.

### 4.3. Kiểm tra điều kiện trước chạy

- Không còn interface trọng yếu ở trạng thái Unknown chưa xác minh.
- Giao dịch thuộc kỳ đã được nhập hoặc có danh sách ngoại lệ.
- Master data, giá, BOM/routing và account determination hợp lệ.
- Không có job cùng phạm vi đang chạy hoặc giữ lock.
- Đủ dung lượng, tài nguyên và cửa sổ batch.
- Có backup/restore point hoặc phương án khôi phục theo policy.
- Có người trực nghiệp vụ và kỹ thuật trong toàn bộ cửa sổ.

## 5. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Service Desk/Shift Lead | Nhận cảnh báo, tạo incident, xác định ảnh hưởng và điều phối đầu mối. |
| ERP Functional/Costing Lead | Hiểu logic costing, xác định bước xử lý và điều kiện resume/rerun. |
| Production/Inventory Owner | Xác nhận giao dịch kho, sản xuất và thời điểm nghiệp vụ. |
| Finance/Controller | Quyết định cut-off, late posting, kỳ kế toán và xác nhận kết quả. |
| Data Owner | Xác nhận dữ liệu đầu vào, mapping và tính đầy đủ. |
| Basis/Platform/DBA | Kiểm tra job worker, lock, database, tài nguyên và khả năng phục hồi. |
| Integration Lead | Kiểm tra message, queue, batch và giao dịch chưa đồng bộ. |
| Incident Manager | Điều phối bridge, timeline, escalation và cập nhật stakeholder. |
| Approver/Process Owner | Phê duyệt ngoại lệ nghiệp vụ, mở lại kỳ hoặc quyết định hoãn. |

Người vận hành job không tự quyết định đưa giao dịch muộn vào kỳ nếu chưa có thẩm quyền kế toán. Người phát triển hoặc khắc phục job không tự ký xác nhận kết quả tài chính do chính mình tạo ra.

## 6. Theo dõi job và phát hiện dừng giữa chừng

### 6.1. Chỉ số cần theo dõi

- Job ID, run ID, parent/child job và trạng thái.
- Thời điểm bắt đầu, heartbeat gần nhất và thời điểm cập nhật cuối.
- Số cost object/material/order đã xử lý trên tổng số.
- Checkpoint hoặc batch group cuối đã hoàn tất.
- CPU, memory, database wait, lock và dung lượng tạm.
- Số lỗi theo loại và đối tượng.
- Calculation output, settlement document và accounting document đã tạo.
- Queue/interface có liên quan tới đầu vào costing.

### 6.2. Dấu hiệu job bị treo

- Trạng thái Running nhưng heartbeat không đổi vượt ngưỡng.
- Số đối tượng xử lý không tăng.
- Một worker giữ lock kéo dài hoặc chờ tài nguyên.
- Job con dừng khiến job cha không tiến triển.
- Error log lặp lại cùng một đối tượng.
- Job báo Failed nhưng một số đối tượng đã có kết quả hoặc chứng từ.

Không kết luận job đã dừng chỉ từ giao diện không cập nhật. Đối chiếu scheduler, application log, database/job monitor và trạng thái nghiệp vụ theo quyền được cấp.

### 6.3. Ghi nhận điểm dừng

Incident phải ghi:

- Job ID và run ID.
- Costing period và phạm vi đối tượng.
- Bước cuối thành công.
- Checkpoint cuối đã commit.
- Danh sách đối tượng đã xử lý/chưa xử lý.
- Trạng thái settlement/posting.
- Error code và log reference.
- Giao dịch mới phát sinh sau snapshot.

## 7. Phản ứng ban đầu khi job dừng

Khi nhận cảnh báo:

1. Tạo incident và chỉ định một incident owner.
2. Xác nhận job nào dừng, phạm vi và thời điểm.
3. Không khởi chạy thêm một bản job khác cùng phạm vi.
4. Không xóa log, reset trạng thái hoặc giải phóng lock thủ công khi chưa hiểu tác động.
5. Kiểm tra job đã dừng thật hay chỉ mất heartbeat.
6. Xác định job ở calculation, settlement hay posting.
7. Kiểm tra có accounting document hoặc side effect nào đã được tạo.
8. Thông báo Inventory/Production và Finance về phạm vi đang bị ảnh hưởng.
9. Thiết lập cơ chế kiểm soát giao dịch mới phát sinh trong lúc điều tra.
10. Cập nhật thời gian quyết định tiếp theo và mốc cuối của close window.

Nếu chưa rõ trạng thái commit, coi kết quả là **Unknown**. Không retry hoặc chạy lại để “xem có chạy được không”.

## 8. Kiểm soát giao dịch mới phát sinh trong thời gian job dừng

### 8.1. Vì sao giao dịch mới làm thay đổi kết quả?

Giao dịch mới có thể làm thay đổi:

- Số lượng và giá trị tồn đầu vào.
- Giá mua, landed cost và chi phí nhập kho.
- Lượng nguyên vật liệu đã tiêu hao.
- Sản lượng hoàn thành, scrap và rework.
- WIP, variance và phân bổ overhead.
- Giá vốn xuất kho hoặc giá trị thành phẩm.
- Tập đối tượng đủ điều kiện settlement.

Nếu job đang tính trên snapshot cũ nhưng giao dịch mới đã được ghi vào kỳ, kết quả tính giá có thể không phản ánh toàn bộ dữ liệu cuối cùng.

### 8.2. Ghi nhận mọi giao dịch mới

Trong thời gian job dừng, lập một delta register có:

- Transaction/document ID.
- Business key và source system.
- Loại giao dịch: receipt, issue, transfer, confirmation, invoice, adjustment...
- Thời điểm thực tế và timestamp hệ thống.
- Document date, posting date và fiscal period.
- Material, plant, warehouse, order/cost object.
- Quantity, unit, value và currency.
- Trạng thái interface/posting.
- Người tạo, người phê duyệt và chứng từ tham chiếu.

Không dựa riêng vào thời điểm người dùng bấm lưu. Cần phân biệt ngày nghiệp vụ, ngày chứng từ, ngày hạch toán và thời điểm hệ thống nhận giao dịch.

### 8.3. Phân loại giao dịch mới

| Loại | Cách xử lý |
|---|---|
| Giao dịch thuộc kỳ hiện tại, được phép late post | Xin phê duyệt, ghi vào kỳ theo policy và đưa vào tập đầu vào của lần tính lại. |
| Giao dịch thuộc kỳ tiếp theo | Ghi vào kỳ tiếp theo; không đưa ngược vào snapshot kỳ cũ. |
| Giao dịch phát sinh trước cut-off nhưng vào hệ thống muộn | Xác minh chứng từ nguồn, thời điểm nghiệp vụ và phê duyệt late posting. |
| Điều chỉnh/reversal của giao dịch cũ | Liên kết chứng từ gốc, xác định kỳ và tác động costing. |
| Giao dịch đang chờ interface hoặc chưa rõ trạng thái | Giữ Unknown, tra cứu nguồn/đích trước khi nhập lại. |
| Giao dịch trùng hoặc không hợp lệ | Chặn, điều tra và lưu bằng chứng; không đưa vào costing. |

### 8.4. Giữ ổn định tập dữ liệu

Tùy khả năng hệ thống và policy, có thể:

- Tạm dừng ghi nhận vào phạm vi costing trong một cửa sổ ngắn.
- Cho phép hoạt động nghiệp vụ nhưng giữ giao dịch trong hàng đợi/staging đã kiểm soát.
- Cho phép post theo policy nhưng đánh dấu late transaction và buộc đưa vào delta list.
- Tách phạm vi object/plant để job khác không bị ảnh hưởng nếu kiến trúc hỗ trợ.

Không tự ý chặn toàn bộ hoạt động kho hoặc sản xuất nếu chưa có quyết định của Process Owner. Cũng không cho phép giao dịch chạy tự do vào tập dữ liệu sau snapshot mà không có cơ chế phát hiện và xử lý.

## 9. Quyết định resume hay rerun

### 9.1. Resume từ checkpoint

Chỉ resume khi tất cả điều kiện sau được xác minh:

- ERP/job framework hỗ trợ resume chính thức.
- Checkpoint được ghi bền vững và xác định được phạm vi đã commit.
- Resume không bỏ qua hoặc xử lý lặp đối tượng.
- Tập dữ liệu đầu vào vẫn đúng với snapshot mà checkpoint đại diện.
- Không có late transaction làm mất hiệu lực phần kết quả đã tính.
- Các bước settlement/posting trước checkpoint có trạng thái rõ và idempotent theo thiết kế.
- Có bằng chứng thử nghiệm hoặc tài liệu nhà cung cấp xác nhận hành vi resume.

### 9.2. Rerun toàn bộ

Rerun từ baseline phù hợp khi:

- Job không hỗ trợ resume đáng tin cậy.
- Checkpoint hoặc trạng thái commit không xác định.
- Giao dịch mới đã làm thay đổi input snapshot.
- Có lỗi logic hoặc mapping ảnh hưởng nhiều đối tượng.
- Có thể reset/đảo kết quả tạm theo quy trình được phê duyệt.
- Đã xác minh không còn job cũ hoặc worker đang chạy.

Rerun phải dùng run ID mới và liên kết với run lỗi trước đó. Không xóa dấu vết run cũ.

### 9.3. Trường hợp đã có settlement/posting một phần

Nếu job đã tạo chứng từ hoặc cập nhật số dư:

1. Dừng các bước tiếp theo trong phạm vi ảnh hưởng.
2. Liệt kê chứng từ đã tạo theo run ID/object.
3. Đối chiếu số lượng và giá trị với trạng thái trước job.
4. Xác định có thể reverse/rollback theo chức năng được hỗ trợ không.
5. Xin phê duyệt và thực hiện reversal/restore theo runbook.
6. Xác minh số dư trở về baseline mong muốn.
7. Chỉ sau đó mới chọn resume hoặc rerun.

Không xóa trực tiếp bảng dữ liệu, sửa trạng thái job trong database hoặc post bút toán bù để che một lần chạy dở.

## 10. Runbook khôi phục an toàn

### Bước 1 — Khoanh vùng

- Ghi job ID, run ID, period, plant và costing scope.
- Xác định các job con và interface phụ thuộc.
- Thông báo nhóm nghiệp vụ về giao dịch bị ảnh hưởng.
- Đặt trạng thái incident và người điều phối.

### Bước 2 — Xác minh trạng thái commit

- Kiểm tra checkpoint và object list.
- Tìm settlement document, material valuation update và accounting document.
- Kiểm tra job log và application log.
- Tra cứu theo business key/document ID.
- Phân loại từng object: chưa xử lý, đã tính, đã cập nhật, đã post hoặc Unknown.

### Bước 3 — Kiểm soát giao dịch phát sinh

- Trích delta register từ thời điểm snapshot tới hiện tại.
- Xác minh document date, posting date và period.
- Xin phê duyệt giao dịch late posting nếu cần.
- Đảm bảo giao dịch đang treo không bị nhập trùng.
- Chốt tập input mới và version/snapshot ID.

### Bước 4 — Sửa nguyên nhân

Phân loại lỗi:

- Tài nguyên/timeout/worker.
- Lock/deadlock hoặc database.
- Dữ liệu master, giá hoặc mapping.
- Thiếu định mức/BOM/routing/activity rate.
- Sai trạng thái production order hoặc settlement rule.
- Lỗi interface hoặc giao dịch đầu vào.
- Lỗi cấu hình costing hoặc account determination.

Sửa qua change/incident control, kiểm thử phần liên quan và ghi lại version cấu hình.

### Bước 5 — Chọn resume/rerun

Ghi rõ lý do chọn, phạm vi, checkpoint, snapshot, trạng thái posting và người phê duyệt. Nếu không thể chứng minh an toàn, không resume.

### Bước 6 — Chạy và giám sát

- Dùng run ID mới nếu rerun.
- Xác nhận đúng period, variant, plant và object scope.
- Theo dõi số đối tượng đã xử lý, lỗi và checkpoint.
- Dừng theo runbook nếu phát hiện input thay đổi ngoài kiểm soát.
- Tách calculation khỏi release/settlement/posting nếu hệ thống hỗ trợ.

### Bước 7 — Đối soát và xác nhận

- So sánh số lượng/giá trị input với delta register.
- Kiểm tra kết quả costing và object chưa xử lý.
- Kiểm tra settlement/posting document.
- Đối chiếu inventory, WIP, variance, COGS và GL.
- Lưu log, report, run ID và sign-off.

## 11. Đối chiếu kết quả costing

### 11.1. Đối chiếu số lượng

Với vật tư tồn kho, kiểm tra:

\[
Q_{\text{ending}}=Q_{\text{opening}}+Q_{\text{receipt}}-Q_{\text{issue}}\pm Q_{\text{adjustment}}
\]

Đối chiếu theo material, plant, storage location, batch/serial và valuation area. Không chỉ so tổng số lượng toàn kho.

### 11.2. Đối chiếu giá trị

Kiểm tra:

- Giá trị tồn đầu kỳ và cuối kỳ.
- Giá trị receipt, issue và adjustment.
- Giá mua/landed cost và chênh lệch giá.
- WIP và giá trị sản phẩm hoàn thành.
- Variance theo production order/cost object.
- Giá vốn và giá trị thành phẩm.
- Bút toán inventory/COGS/WIP/variance trên GL.

Phương pháp tính giá (standard, moving average, periodic weighted average, FIFO hoặc actual costing) quyết định công thức chi tiết. Dùng đúng valuation method đã cấu hình; không áp một công thức chung cho mọi hệ thống.

### 11.3. Đối chiếu số lần post

- Mỗi đối tượng chỉ có một kết quả cuối hợp lệ cho cùng run/scope.
- Không có accounting document trùng do retry.
- Reversal liên kết chứng từ gốc.
- Run lỗi và run phục hồi có quan hệ truy vết.
- Posting period và document date đúng policy.

### 11.4. Đối chiếu liên phân hệ

| Phân hệ | Nội dung đối chiếu |
|---|---|
| MM/Inventory | Quantity, valuation, receipt, issue và stock adjustment. |
| PP/Production | Confirmation, scrap, WIP, order status và variance. |
| CO/Costing | Cost object, overhead, allocation, settlement và variance. |
| FI/GL | Inventory, WIP, COGS, price difference và accounting document. |
| Integration | Giao dịch kho/sản xuất chưa đồng bộ, retry và queue. |

## 12. Ví dụ thực hành: job tính giá dừng và có receipt mới

**Tình huống minh họa:** Công ty đang đóng kỳ tháng 09/2026. Job COST-2026-09-R1 bắt đầu lúc 21:00 trên tập dữ liệu snapshot S1. Job dừng lúc 21:18 sau khi tính 60 trên 100 cost object. Log xác nhận bước settlement/posting chưa bắt đầu và chưa có accounting document từ run R1.

Lúc 21:25, kho phát sinh receipt GR-501 gồm 20 chiếc vật tư M-01, đơn giá 13.000 VND/chiếc. Giao dịch có ngày nghiệp vụ 30/09/2026 nhưng phát sinh sau cut-off nhập liệu thông thường 20:00. Finance Owner phê duyệt late posting theo quy trình; receipt được ghi vào kỳ 09/2026 và xuất hiện trong delta register. Do đó snapshot S1 không còn đại diện cho toàn bộ đầu vào kỳ.

### 12.1. Trình tự xử lý

1. Incident Manager tạo incident HYP-COST-017.
2. Costing Lead xác minh R1 dừng ở calculation, chưa settlement/posting.
3. Operations xác nhận worker đã dừng; không còn job khác chạy cùng scope.
4. Warehouse ghi GR-501 vào delta register; Finance xác nhận late posting được phép.
5. Data Owner xác minh material, plant, quantity, price và posting period.
6. Vì input snapshot S1 đã thay đổi, nhóm chọn rerun từ baseline thay vì resume checkpoint cũ.
7. R1 được giữ log và trạng thái Failed; R2 dùng snapshot mới S2, có liên kết tới R1.
8. R2 tính đủ 100 cost object, sau đó mới thực hiện settlement/posting theo approval.
9. Finance và Inventory đối chiếu quantity, valuation, WIP/variance và GL.

### 12.2. Ví dụ số học về ảnh hưởng của receipt mới

Để minh họa, giả sử M-01 dùng **periodic weighted average** đơn giản, chưa tính thuế, landed cost, overhead, WIP hoặc các điều chỉnh khác:

| Thành phần | Trước receipt mới |
|---|---:|
| Tồn đầu kỳ | 100 chiếc × 10.000 = 1.000.000 VND |
| Receipt đã ghi nhận | 50 chiếc × 12.000 = 600.000 VND |
| Tổng lượng khả dụng | 150 chiếc |
| Tổng giá trị khả dụng | 1.600.000 VND |
| Issue trong kỳ | 80 chiếc |

Giá bình quân trước receipt mới:

\[
C_1=\frac{1.600.000}{150}=10.666{,}67\text{ VND/chiếc}
\]

COGS minh họa trước receipt mới:

\[
80\times10.666{,}67\approx853.333{,}33\text{ VND}
\]

Tồn cuối minh họa trước receipt mới:

\[
70\times10.666{,}67\approx746.666{,}67\text{ VND}
\]

Receipt GR-501 được phê duyệt đưa vào kỳ:

| Thành phần | Sau receipt mới |
|---|---:|
| Tổng lượng khả dụng | 100 + 50 + 20 = 170 chiếc |
| Tổng giá trị khả dụng | 1.000.000 + 600.000 + 260.000 = 1.860.000 VND |
| Issue trong kỳ | 80 chiếc |
| Tồn cuối | 90 chiếc |

Giá bình quân sau receipt mới:

\[
C_2=\frac{1.860.000}{170}\approx10.941{,}18\text{ VND/chiếc}
\]

COGS và tồn cuối minh họa:

\[
COGS=80\times10.941{,}18\approx875.294{,}12\text{ VND}
\]

\[
Inventory=90\times10.941{,}18\approx984.705{,}88\text{ VND}
\]

Tổng COGS và tồn cuối bằng 1.860.000 VND sau làm tròn. Receipt mới làm thay đổi cả giá bình quân, COGS và giá trị tồn; không thể giữ kết quả tính trên S1 rồi chỉ cộng thêm 260.000 VND vào tồn kho.

Đây chỉ là ví dụ cho periodic weighted average. Nếu hệ thống dùng moving average, standard cost, FIFO hoặc actual costing, kết quả và thời điểm ảnh hưởng sẽ khác; phải dùng logic costing đã cấu hình.

### 12.3. Điều kiện hoàn tất ví dụ

- R1 có log đầy đủ và không tạo posting.
- GR-501 được phê duyệt late posting và có mặt trong S2.
- R2 xử lý đủ 100 cost object.
- Không có settlement/posting trùng.
- Quantity, valuation, COGS và GL khớp theo phương pháp đã cấu hình.
- Finance, Warehouse và Costing Lead ký xác nhận.

## 13. Ma trận quyết định cho giao dịch mới

| Tình huống | Xử lý | Điều kiện trước khi chạy lại |
|---|---|---|
| Giao dịch thuộc kỳ, được duyệt late posting, chưa nằm trong snapshot | Đưa vào delta, cập nhật input set và tính lại theo policy. | Có approval, mapping và snapshot mới. |
| Giao dịch thuộc kỳ tiếp theo | Giữ ở kỳ tiếp theo. | Không thay đổi input của kỳ đang đóng. |
| Giao dịch đã post vào kỳ nhưng job dùng snapshot cũ | Đánh giá lại toàn bộ cost object bị ảnh hưởng. | Có thể tạo snapshot mới và rerun/recalculate an toàn. |
| Giao dịch đang Unknown tại interface | Không nhập lại hoặc retry mù. | Xác minh trạng thái nguồn/đích và idempotency. |
| Job đã post một phần | Dừng, liệt kê chứng từ và xử lý reversal/restore theo policy. | Baseline sau khôi phục được xác nhận. |
| Không xác định được checkpoint/commit | Coi trạng thái là Unknown, escalation. | Có bằng chứng trước khi resume/rerun. |

## 14. Diễn tập sự cố theo timeline

Kịch bản sau là mẫu để thực hành trên môi trường test:

| Thời điểm | Tình huống đưa vào diễn tập | Hành động mong đợi |
|---|---|---|
| 20:00 | Cut-off thông thường; snapshot S1 được chốt. | Lưu phạm vi, timestamp và danh sách giao dịch. |
| 21:00 | COST-R1 bắt đầu. | Theo dõi job ID, run ID và số object. |
| 21:18 | Job dừng ở 60/100 object. | Tạo incident; không chạy job thứ hai. |
| 21:22 | Dashboard vẫn hiển thị Running do heartbeat cũ. | Kiểm tra log/worker trước khi kết luận. |
| 21:25 | Receipt GR-501 phát sinh, Finance cho phép late posting. | Ghi delta register và xác nhận period. |
| 21:35 | Costing Lead phát hiện input snapshot S1 đã thay đổi. | Không resume checkpoint cũ nếu checkpoint không bao gồm delta. |
| 21:45 | Xác nhận R1 chưa settlement/posting. | Chọn rerun từ baseline, giữ nguyên R1. |
| 22:00 | Bắt đầu R2 với snapshot S2. | Giám sát 100/100 cost object và lỗi. |
| 22:20 | R2 calculation hoàn tất. | Review kết quả preview và đối chiếu delta. |
| 22:30 | Settlement/posting được phê duyệt. | Post đúng một lần và lưu accounting document. |
| 22:45 | Reconciliation và sign-off. | Xác nhận inventory, WIP/variance, COGS và GL. |

### 14.1. Nhánh riêng: R1 đã post một phần

Trong một lượt diễn tập độc lập, giả sử log phát hiện một số accounting document đã được tạo trước khi job dừng. Không cộng nhánh này vào kết quả ví dụ R1 chưa post ở phần 12. Nhóm phải:

- Dừng mọi lần chạy tiếp theo.
- Liệt kê document theo run ID và cost object.
- Đối chiếu document đã post với object list.
- Xác định chức năng reversal/rollback được hỗ trợ.
- Xin Finance Owner phê duyệt.
- Reverse/restore theo thứ tự phụ thuộc và xác minh baseline.
- Chỉ sau khi xác nhận sạch mới chạy lại.

Nếu không thể xác định đầy đủ các posting đã tạo hoặc không thể khôi phục an toàn, dừng close và escalation; không tự tạo journal bù.

### 14.2. Nhánh riêng: giao dịch mới không được phép vào kỳ

Nếu Finance không phê duyệt late posting cho GR-501, không đổi posting date để đưa giao dịch vào kỳ. Ghi nhận theo kỳ tiếp theo hoặc quy trình ngoại lệ đã được phê duyệt; đánh giá tác động cut-off và disclosure theo chính sách kế toán. Rerun costing kỳ hiện tại phải dùng input set đã được chốt và có bằng chứng GR-501 được loại trừ đúng cách.

## 15. Giao tiếp và điều phối trong thời gian job dừng

### 15.1. Nội dung thông báo

Thông báo cho kho, sản xuất và Finance:

- Job nào đang dừng và phạm vi bị ảnh hưởng.
- Giao dịch nào vẫn được phép thực hiện.
- Giao dịch nào cần giữ, chờ duyệt hoặc chuyển kỳ.
- Cách ghi nhận chứng từ phát sinh và đầu mối liên hệ.
- Thời điểm cập nhật tiếp theo.
- Điều kiện dừng hoặc escalation.

Không chỉ thông báo “hệ thống đang xử lý” nếu người dùng cần biết có được nhận/xuất hàng hay không.

### 15.2. Incident bridge

Incident Manager duy trì:

- Timeline có timestamp.
- Job/run ID và snapshot ID.
- Danh sách giao dịch mới.
- Trạng thái commit và posting.
- Quyết định resume/rerun/rollback.
- Owner và deadline của từng hành động.
- Quyết định nghiệp vụ và người phê duyệt.

### 15.3. Bàn giao ca

Nếu sự cố kéo dài qua ca:

- Trạng thái job đã xác minh.
- Checkpoint cuối và object đã xử lý.
- Danh sách delta transaction.
- Giao dịch Unknown hoặc late posting.
- Posting/reversal đã thực hiện.
- Snapshot/run ID đang được sử dụng.
- Next action, deadline và người nhận ownership.

Không bàn giao chỉ bằng trạng thái “job lỗi, đang chờ kỹ thuật”.

## 16. Chỉ số và bằng chứng cần lưu

### 16.1. KPI vận hành

| Chỉ số | Ý nghĩa |
|---|---|
| Job success rate | Tỷ lệ job hoàn tất theo lịch. |
| Job duration/p95 | Thời gian chạy và độ biến động. |
| Objects processed | Số cost object đã xử lý/tổng số. |
| Restart/retry rate | Tỷ lệ job cần resume hoặc rerun. |
| Partial posting incidents | Số sự cố có posting một phần. |
| Late transaction count/value | Giao dịch muộn theo số lượng và giá trị. |
| Reconciliation variance | Chênh lệch quantity/value/subledger-to-GL. |
| Duplicate posting count | Số posting trùng được phát hiện. |
| Time to recover | Thời gian từ job fail tới khôi phục. |
| Close window overrun | Mức vượt cửa sổ đóng kỳ. |

### 16.2. Hồ sơ bằng chứng

Lưu:

- Job definition, job ID, run ID và snapshot/input version.
- Scheduler log, application log, checkpoint và error.
- Danh sách object đã/chưa xử lý.
- Delta register và approval late posting.
- Calculation preview và costing report.
- Settlement/accounting document và reversal nếu có.
- Reconciliation Inventory/PP/CO/FI.
- Incident timeline, decision log và sign-off.

Không lưu payload hoặc dữ liệu nhạy cảm ngoài phạm vi cần thiết; tuân thủ quyền truy cập và retention policy.

## 17. Tiêu chí đóng incident và bàn giao vận hành

Chỉ đóng incident khi:

- Nguyên nhân job dừng đã được xác định hoặc có biện pháp kiểm soát được phê duyệt.
- Trạng thái R1 và R2 rõ ràng, có thể truy vết.
- Giao dịch mới đã được phân loại và xử lý đúng kỳ.
- Không còn posting/settlement Unknown hoặc có khả năng chạy trùng.
- Job đã xử lý đủ phạm vi.
- Kết quả costing được đối chiếu theo object và phân hệ.
- Finance/Costing/Inventory owner ký xác nhận.
- Close calendar và báo cáo được cập nhật.
- Defect còn lại có owner, fix plan và deadline.

Chuyển sang vận hành thường xuyên khi monitoring, alert, runbook, quyền truy cập và lịch trực đã được bàn giao; đội vận hành biết cách nhận diện job dừng và kiểm soát giao dịch mới.

## 18. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Bấm rerun ngay khi job báo Failed. | Có thể tính hoặc post trùng. | Xác minh checkpoint và commit trước. |
| Chỉ xem scheduler status. | Bỏ sót posting một phần hoặc trạng thái nghiệp vụ. | Kiểm tra log, object và accounting document. |
| Bỏ qua giao dịch phát sinh trong lúc job dừng. | Costing dùng input thiếu. | Dùng delta register và snapshot mới. |
| Đưa mọi giao dịch mới vào kỳ cũ. | Sai cut-off và báo cáo. | Finance quyết định theo policy và approval. |
| Resume checkpoint trên snapshot cũ sau khi input thay đổi. | Kết quả pha trộn hai tập dữ liệu. | Tạo snapshot mới và rerun/recalculate theo thiết kế. |
| Cho kho dừng toàn bộ mà không có quyết định. | Ảnh hưởng hoạt động và giao hàng. | Process Owner quyết định hold/queue/phương án thay thế. |
| Xóa log hoặc sửa trạng thái job bằng SQL. | Mất audit trail và làm sai trạng thái. | Dùng công cụ/runbook được hỗ trợ. |
| Post lại settlement để “đảm bảo đủ”. | Trùng bút toán và sai giá trị. | Tra cứu chứng từ theo run ID/object trước. |
| Đóng incident khi chỉ calculation hoàn tất. | Settlement/GL chưa được kiểm chứng. | Đối chiếu tới trạng thái nghiệp vụ cuối. |
| Không diễn tập nhánh partial posting. | Không biết cách phục hồi khi có side effect. | Thực hành nhánh reversal/restore riêng. |

## 19. Checklist diễn tập hỗ trợ job tính giá bị dừng

### Trước khi diễn tập

- [ ] Phạm vi job, period, plant, object và costing variant đã xác định.
- [ ] Có baseline/snapshot, run ID và dữ liệu đầu vào.
- [ ] Có backup/restore hoặc phương án reset môi trường.
- [ ] Có người trực Finance, Inventory/Production, Costing, Integration và Operations.
- [ ] Cut-off và late-posting policy đã được xác nhận.

### Khi job dừng

- [ ] Incident được tạo và có owner.
- [ ] Job ID, run ID, checkpoint và số object đã xử lý được ghi lại.
- [ ] Đã xác định calculation/settlement/posting state.
- [ ] Đã kiểm tra accounting document và side effect.
- [ ] Không khởi chạy job thứ hai hoặc retry mù.

### Giao dịch mới và khôi phục

- [ ] Giao dịch mới có delta register đầy đủ.
- [ ] Document date, posting date và period được xác minh.
- [ ] Late posting có approval; giao dịch kỳ sau được tách riêng.
- [ ] Resume/rerun có căn cứ và giữ liên kết với run lỗi.
- [ ] Snapshot mới bao gồm đúng giao dịch được phép.
- [ ] Không có duplicate calculation/settlement/posting.

### Đối soát và đóng

- [ ] Đủ số cost object và không còn lỗi chưa có quyết định.
- [ ] Inventory, WIP, variance, COGS và GL được đối chiếu.
- [ ] Reversal/restore có bằng chứng nếu từng partial post.
- [ ] Finance, Costing và Inventory ký xác nhận.
- [ ] Incident, run log, delta register và decision log được lưu.
- [ ] Runbook và lịch trực được cập nhật từ bài học diễn tập.

**Kết quả cần đạt:** khi tác vụ tính giá cuối kỳ dừng giữa chừng, đội hỗ trợ phải xác minh trạng thái xử lý và commit trước khi resume hoặc rerun. Mọi giao dịch phát sinh trong thời gian dừng cần được ghi nhận theo thời điểm nghiệp vụ, posting period và phê duyệt cut-off; tập đầu vào của lần chạy phục hồi phải nhất quán. Chỉ xác nhận hoàn tất sau khi không còn posting trùng, costing đủ phạm vi và Inventory, Production/CO cùng FI/GL đã đối chiếu, ký xác nhận.
