# Xác nhận doanh nghiệp hoàn tất được một chu kỳ nghiệp vụ thực

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích thế nào là hoàn tất một chu kỳ nghiệp vụ thực sau khi ERP go-live.
2. Phân biệt hệ thống đã mở, người dùng đã đăng nhập, giao dịch đã post và quy trình đã hoàn tất đầu-cuối.
3. Xác định ranh giới chu kỳ theo trigger, đầu ra, thời điểm chốt, đối tượng và chủ sở hữu nghiệp vụ.
4. Chọn chu kỳ đại diện phù hợp để xác nhận khả năng vận hành của doanh nghiệp.
5. Theo dõi giao dịch thực tế qua các phòng ban, module và hệ thống tích hợp.
6. Đối soát chứng từ, số lượng, giá trị, số dư, trạng thái và báo cáo theo chiều chi tiết.
7. Phân biệt giao dịch hoàn tất, đang mở hợp lệ, bị chặn, thất bại, xử lý một phần và chưa đủ bằng chứng.
8. Đánh giá quy trình P2P, O2C, Inventory và Record-to-Report trong chu kỳ đầu.
9. Kiểm soát ngoại lệ, giao dịch trùng, message đến muộn, backlog và thay đổi dữ liệu sau cutoff.
10. Tổ chức hypercare, phân loại sự cố và chuyển giao từ đội dự án sang vận hành.
11. Xây dựng bộ bằng chứng và tiêu chí để process owner xác nhận chu kỳ đã hoàn tất.
12. Lập kế hoạch cải tiến sau chu kỳ đầu và xác định điều kiện bước sang vận hành ổn định.

Bài thuộc chương **Chu kỳ đầu vận hành** của **ERP_IMPLEMENTATION**. Module bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Sau go-live, doanh nghiệp cần chứng minh người dùng đã thực hiện được công việc thật trên hệ thống mới. Một chu kỳ nghiệp vụ chỉ được xác nhận hoàn tất khi giao dịch thực đã đi qua các bước thuộc phạm vi, tạo đúng đầu ra, tác động đến dữ liệu và số dư liên quan, được đối soát và được owner nghiệp vụ chấp nhận. Việc hệ thống mở, không có cảnh báo lớn hoặc đã chạy qua một số ngày chưa đủ để kết luận doanh nghiệp hoàn tất chu kỳ đầu.

## 1. Một chu kỳ nghiệp vụ thực là gì?

Một chu kỳ nghiệp vụ thực là một chuỗi hoạt động phát sinh từ nhu cầu hoặc sự kiện kinh doanh thật, được xử lý trên ERP và các hệ thống liên quan, kết thúc tại đầu ra đã định nghĩa và có bằng chứng xác nhận.

Một chu kỳ thường có năm thành phần:

1. **Trigger:** sự kiện khởi phát, ví dụ có nhu cầu mua, nhận đơn khách hàng, phát sinh giao nhận hoặc đến kỳ chốt.
2. **Transaction flow:** các bước và bàn giao giữa người dùng, phòng ban, module và hệ thống.
3. **Business outcome:** kết quả nghiệp vụ, ví dụ hàng đã nhận, đơn đã giao, hóa đơn đã ghi nhận, tiền đã thu hoặc báo cáo đã phát hành.
4. **Control and reconciliation:** kiểm tra quyền, phê duyệt, số lượng, giá trị, số dư và quan hệ chứng từ.
5. **Acceptance:** process owner xác nhận kết quả, ngoại lệ và khoản mở còn lại nằm trong phạm vi chấp nhận.

### 1.1. Không đồng nghĩa với thời gian hệ thống chạy

Các trạng thái sau không đủ để chứng minh chu kỳ đã hoàn tất:

- ERP đã mở cho người dùng.
- Người dùng đăng nhập được.
- Một giao dịch mẫu đã post thành công.
- Một batch đã kết thúc với trạng thái Success.
- Tổng số dư trên dashboard có vẻ đúng.
- Đội dự án đã đóng phần lớn ticket.
- Hypercare đã kết thúc theo lịch.

Ví dụ, PO đã tạo nhưng chưa nhận hàng; invoice đã nhập nhưng chưa matching; hàng đã giao nhưng chưa lập hóa đơn; payment proposal đã submit nhưng chưa được ngân hàng xác nhận; subledger đã post nhưng GL chưa đối soát. Đây đều là các điểm giữa của quy trình.

### 1.2. Chu kỳ có ranh giới rõ

Không phải mọi hoạt động kinh doanh đều phải hoàn tất trong cùng một ngày hoặc một kỳ. Trước khi bắt đầu, owner cần xác định:
- Chu kỳ bắt đầu tại sự kiện nào.
- Chu kỳ kết thúc tại trạng thái hoặc đầu ra nào.
- Giao dịch nào thuộc phạm vi.
- Ngày nghiệp vụ và cutoff nào được dùng.
- Hệ thống nào là system of record.
- Đầu ra và báo cáo nào cần xác minh.
- Khoản mở nào có thể tồn tại hợp lệ tại thời điểm kết thúc.

Ví dụ: nếu chu kỳ được định nghĩa là “từ đặt mua đến ghi nhận hóa đơn”, invoice đã matching và AP open item được ghi đúng có thể là điểm kết thúc. Nếu chu kỳ được định nghĩa là “procure-to-pay đầy đủ”, cần thêm thanh toán và clearing hoặc một disposition được owner chấp nhận cho khoản chưa đến hạn. Không được đổi ranh giới sau khi thấy một bước chưa hoàn tất để làm đẹp kết quả.

### 1.3. Các loại chu kỳ trong ERP

| Chu kỳ | Trigger | Đầu ra thường gặp |
|---|---|---|
| Procure-to-Pay (P2P) | Nhu cầu mua được duyệt | Hàng/dịch vụ nhận, invoice, AP, payment/clearing theo phạm vi |
| Order-to-Cash (O2C) | Đơn khách hàng được chấp nhận | Giao hàng, invoice, AR, receipt/cash application |
| Inventory cycle | Nhận, xuất, chuyển hoặc kiểm kê | Stock ledger và tồn theo item/location/lot/status |
| Record-to-Report (R2R) | Phát sinh giao dịch hoặc đến kỳ close | Subledger, GL, reconciliation và báo cáo |
| Fixed Asset | Mua, bàn giao, điều chuyển hoặc thanh lý tài sản | Asset register, depreciation và GL |
| Payroll/Expense | Đến kỳ tính lương hoặc ghi nhận chi phí | Kết quả được duyệt, posting và thanh toán theo scope |

Một lần chạy báo cáo hoặc một batch có thể là một phần của chu kỳ, nhưng không tự động là một chu kỳ nghiệp vụ hoàn chỉnh.

## 2. Chọn chu kỳ đầu tiên để xác nhận

Không cần chờ mọi quy trình trong doanh nghiệp hoàn tất mới có thể xác nhận bất kỳ kết quả nào. Tuy nhiên, phải chọn phạm vi đại diện có rủi ro và dependency đủ để chứng minh khả năng vận hành.

### 2.1. Tiêu chí chọn

- Có giao dịch kinh doanh thực phát sinh sau go-live.
- Bao phủ quy trình trọng yếu và các phòng ban liên quan.
- Có đủ dữ liệu đầu vào và đầu ra để đối soát.
- Có các bước tích hợp hoặc bàn giao quan trọng.
- Có thể kiểm tra quyền, phê duyệt và audit.
- Có owner nghiệp vụ sẵn sàng xác nhận.
- Có thể phân biệt dữ liệu trước go-live với giao dịch mới.
- Có đủ volume và trường hợp đại diện, không chỉ một giao dịch đơn giản.

Nếu một chu kỳ ít phát sinh giao dịch trong giai đoạn đầu, cần ghi nhận giới hạn volume. Không suy rộng kết quả của một giao dịch đơn lẻ thành bằng chứng cho tải hoặc tần suất cao.

### 2.2. Xác định phạm vi và mẫu giao dịch

Lập danh sách:
- Pháp nhân, chi nhánh, kho và sales/purchasing organization.
- Loại giao dịch và trạng thái.
- Nhóm khách hàng/nhà cung cấp.
- Mặt hàng, UOM, lot/serial nếu liên quan.
- Kênh tích hợp.
- Giao dịch có giá trị lớn hoặc rủi ro cao.
- Giao dịch một phần, ngoại lệ và hủy/đảo.
- Báo cáo, sổ phụ và tài khoản cần đối chiếu.

Mẫu cần bao gồm giao dịch phổ biến và ngoại lệ có ảnh hưởng. Không chỉ chọn những record đã chạy thành công.

### 2.3. Xác định owner trước khi bắt đầu

Mỗi chu kỳ phải có:
- Process owner chịu trách nhiệm kết quả.
- Các functional owner cho từng bước.
- Data owner cho dữ liệu và đối soát.
- Integration owner cho message và hệ thống ngoài.
- Finance/control owner cho posting và số dư.
- Operations owner cho hỗ trợ và giám sát.
- Cutover/hypercare coordinator điều phối nếu còn trong giai đoạn hỗ trợ tăng cường.

Không để trách nhiệm bị đứt tại ranh giới module. Ví dụ, kho xác nhận đã ship nhưng billing chưa lập invoice thì phải có owner tiếp nhận phần giao dịch đang chờ.

## 3. Điều kiện bắt đầu theo dõi chu kỳ đầu

Trước khi dùng giao dịch thật để xác nhận chu kỳ, cần bảo đảm nền tảng đã sẵn sàng.

### 3.1. Điều kiện hệ thống và cấu hình

- ERP release/build và cấu hình đúng phiên bản được phép vận hành.
- Module và workflow trong phạm vi đã được nghiệm thu.
- Role, phạm vi tổ chức và SoD được cấp đúng.
- Master data thiết yếu hợp lệ.
- Interface, endpoint, queue và batch đã được kiểm tra.
- Monitoring, alert và support channel hoạt động.
- Backup, recovery và runbook sẵn sàng.
- Người dùng biết quy trình xử lý lỗi và escalation.

### 3.2. Điều kiện dữ liệu đầu kỳ

- Opening balance được đối soát.
- Open AR/AP gắn đúng đối tác, chứng từ, currency và due date.
- Tồn kho đúng item, warehouse, location, lot, status và quantity.
- Fixed asset đúng nguyên giá, hao mòn và giá trị còn lại.
- Bank balance khớp statement tại cutoff.
- Không có duplicate do migration hoặc rerun.
- Các giao dịch chuyển tiếp có disposition rõ.
- Báo cáo đầu kỳ có timestamp và nguồn dữ liệu.

### 3.3. Điều kiện vận hành

- Có lịch trực và danh sách escalation.
- Người xử lý nghiệp vụ và người phê duyệt có mặt.
- Có hướng dẫn cho tình huống lỗi, timeout và giao dịch chưa rõ trạng thái.
- Có transaction register hoặc backlog register nếu còn giao dịch chuyển tiếp.
- Có cơ chế dừng an toàn khi phát hiện lỗi nghiêm trọng.
- Có lịch họp ngắn và báo cáo trạng thái trong hypercare.

Nếu một điều kiện trọng yếu chưa đạt, cần xử lý hoặc giới hạn phạm vi chu kỳ trước khi ghi nhận giao dịch. Không dùng giao dịch thật để thử một cấu hình chưa được phê duyệt.

## 4. Lập “hộ chiếu chu kỳ” trước khi vận hành

Một cycle charter/cycle passport là tài liệu ngắn xác định phạm vi, đầu vào, đầu ra và tiêu chí hoàn tất.

### 4.1. Nội dung tối thiểu

| Trường | Câu hỏi |
|---|---|
| Cycle ID | Mã chu kỳ là gì? |
| Business process | P2P, O2C, Inventory, R2R hay quy trình khác? |
| Legal entity/scope | Pháp nhân, kho, đơn vị nào tham gia? |
| Process owner | Ai chịu trách nhiệm cuối? |
| Start event | Sự kiện bắt đầu nào được tính? |
| End event | Trạng thái/đầu ra nào đánh dấu hoàn tất? |
| Period/cutoff | Ngày nghiệp vụ và cutoff nào áp dụng? |
| Source systems | Những hệ thống nào tạo dữ liệu? |
| Critical transactions | Giao dịch nào bắt buộc kiểm tra? |
| Reconciliation | Đối chiếu gì, theo chiều nào? |
| Exceptions | Khoản mở nào có thể chấp nhận? |
| Acceptance criteria | Điều kiện nào phải đạt? |
| Evidence repository | Bằng chứng lưu ở đâu? |
| Decision owner | Ai ký hoàn tất hoặc NO-GO? |

### 4.2. Viết tiêu chí hoàn tất có thể kiểm tra

Ví dụ tiêu chí tốt:
- Tất cả receipt thuộc mẫu đã được post một lần và tham chiếu đúng PO.
- Tất cả invoice trong phạm vi đã matching hoặc có disposition hold được owner chấp nhận.
- Open PO quantity khớp với ordered quantity trừ cumulative receipt và cancellation hợp lệ.
- Tồn kho theo item/location/lot/status khớp stock ledger.
- Mọi payment đã phát hành có trạng thái xác định từ ngân hàng hoặc simulator được phê duyệt.
- AR/AP open item khớp theo đối tác và chứng từ.
- Subledger và GL control account khớp theo cutoff.
- Không còn giao dịch critical bị mất, trùng hoặc chưa rõ trạng thái.

Tránh tiêu chí như “các module hoạt động bình thường” hoặc “số liệu nhìn hợp lý”.

## 5. Theo dõi chu kỳ Procure-to-Pay

P2P có thể bắt đầu từ nhu cầu mua và kết thúc tại nhận hàng, ghi nhận nghĩa vụ, thanh toán và clearing, tùy ranh giới đã phê duyệt.

### 5.1. Chuỗi giao dịch

1. Requester tạo PR.
2. Approver duyệt PR theo hạn mức.
3. Buyer tạo PO từ nhu cầu đã duyệt.
4. Supplier xác nhận đơn hoặc lịch giao nếu trong scope.
5. Warehouse nhận hàng/dịch vụ.
6. Quality kiểm tra và xác nhận lượng chấp nhận.
7. AP nhận invoice và matching với PO/receipt.
8. AP Approver duyệt invoice.
9. Treasury tạo payment proposal.
10. Treasury Approver release.
11. Bank/interface trả trạng thái.
12. Finance đối chiếu AP, bank và GL.

### 5.2. Kiểm tra theo từng chặng

| Chặng | Expected outcome | Bằng chứng |
|---|---|---|
| PR/PO | Đúng requester, supplier, item, quantity, price, approval | PR/PO, approval history |
| Receipt | Đúng PO, kho, location, lot, accepted quantity | GR, stock ledger, quality record |
| Invoice | Đúng supplier, invoice reference, quantity, price, tax theo cấu hình | Invoice, matching detail |
| AP | Open item đúng đối tác, chứng từ, due date và amount | AP subledger |
| Payment | Đúng beneficiary, currency, amount và approval | Payment proposal, release log, bank status |
| Reconciliation | AP, bank, GR/IR và GL khớp theo thiết kế | Reconciliation report |

### 5.3. Các ngoại lệ cần kiểm tra

- Nhận hàng một phần.
- Hóa đơn vượt lượng nhận.
- Hóa đơn trùng reference.
- Nhà cung cấp bị hold.
- Thay đổi bank detail chưa xác minh.
- Người nhập invoice tự duyệt.
- Payment timeout sau khi ngân hàng đã nhận lệnh.
- Payment bị reject.
- Hàng bị quality hold.
- PO còn open nhưng đã hết nhu cầu.

Một invoice ở trạng thái hold không nhất thiết làm toàn bộ chu kỳ thất bại nếu hold đúng policy, có owner và thời hạn xử lý. Tuy nhiên, nếu mục tiêu là xác nhận P2P end-to-end đến payment thì invoice/payment chưa hoàn tất phải được thể hiện là khoản mở, không báo chu kỳ full payment đã xong.

### 5.4. Phân biệt trạng thái hoàn tất và khoản mở hợp lệ

Ví dụ:
- Invoice đã matching, được duyệt và ghi nhận AP.
- Due date của invoice ở kỳ sau.
- Không có payment nào đến hạn trong cửa sổ chu kỳ.

Nếu cycle charter định nghĩa phạm vi là “purchase-to-invoice”, chu kỳ có thể hoàn tất khi AP open item đã đúng và được đối soát. Nếu phạm vi là “purchase-to-payment”, payment chưa phát sinh nghĩa là chu kỳ thanh toán chưa hoàn tất. Cần ghi rõ tên và ranh giới, không làm sai lệch báo cáo.

## 6. Theo dõi chu kỳ Order-to-Cash

O2C bắt đầu từ đơn bán được chấp nhận và kết thúc tại giao hàng, billing, thu tiền/cash application theo phạm vi.

### 6.1. Chuỗi giao dịch

1. Sales tạo sales order.
2. Credit control kiểm tra hạn mức và exposure.
3. Manager release hold nếu có thẩm quyền.
4. Warehouse reserve, pick và pack.
5. Logistics xác nhận shipment/POD.
6. Billing lập invoice.
7. AR ghi nhận open item.
8. Customer thanh toán.
9. Cash application phân bổ receipt.
10. Finance đối chiếu AR, cash và GL.

### 6.2. Kiểm tra theo chặng

| Chặng | Expected outcome | Bằng chứng |
|---|---|---|
| Sales order | Đúng customer, price, quantity, terms và credit status | SO, credit check |
| Fulfillment | Reservation, pick và ship đúng lượng | Stock movement, delivery, POD |
| Billing | Invoice tham chiếu delivery và giá đã duyệt | Billing document |
| AR | Open item đúng customer, due date, currency | AR subledger |
| Receipt | Tiền được phân bổ đúng invoice, không duplicate | Bank statement, receipt, clearing |
| Reporting | Aging và doanh thu đúng cutoff | AR aging, sales report, GL |

### 6.3. Ngoại lệ

- Credit limit vượt.
- Hàng thiếu và giao một phần.
- Thay đổi lịch giao được khách duyệt.
- Phiếu xuất từ 3PL đến trễ.
- Hàng trả và credit memo.
- Receipt không có reference.
- Customer trả thừa hoặc trả thiếu.
- Một message giao hàng được gửi lặp.
- User pháp nhân khác truy cập chứng từ.

Cần phân biệt giờ giao hàng thực tế, giờ đối tác phát sinh sự kiện và giờ ERP nhận message. Báo cáo SLA phải dùng mốc được định nghĩa và giữ timestamp gốc.

## 7. Theo dõi chu kỳ Inventory/Warehouse

Chu kỳ kho có thể là một chuỗi nhận, putaway, chuyển, cấp phát, xuất, trả hàng và kiểm kê.

### 7.1. Những chiều phải theo dõi

- Item/SKU.
- UOM và conversion.
- Warehouse.
- Storage location/bin.
- Lot/serial.
- Expiry date.
- Stock status: unrestricted, quality hold, blocked, in-transit.
- Quantity và valuation.
- Reservation/picked/issued quantity.

Tổng số lượng kho đúng nhưng sai location, lot hoặc stock status vẫn có thể gây lỗi cấp phát và truy xuất.

### 7.2. Đối soát số lượng

\[
EndingQty=OpeningQty+Receipts+TransfersIn-Issues-TransfersOut+AcceptedReturns\pm Adjustments
\]

Mỗi thành phần phải có chứng từ hợp lệ. Không điều chỉnh số dư trực tiếp để ép công thức khớp mà không có adjustment approval và audit.

### 7.3. Các tình huống đầu chu kỳ

- Tồn đầu kỳ từ migration.
- Nhận hàng một phần.
- Hàng chờ kiểm tra chất lượng.
- Pick nhưng chưa ship.
- Shipment đã xảy ra nhưng interface đến trễ.
- Hàng trả đã nhận vật lý nhưng chưa được quality release.
- Kiểm kê có task mở.
- Lot hết hạn hoặc bị block.

Process owner kho phải xác nhận cả quantity, status và location, không chỉ tổng valuation.

## 8. Theo dõi chu kỳ Record-to-Report

R2R thường bao gồm ghi nhận giao dịch từ subledger, xử lý journal, đối chiếu và close theo lịch.

### 8.1. Chuỗi công việc

1. Các module nghiệp vụ hoàn thành posting theo cutoff.
2. Kiểm tra interface và batch chuyển sổ.
3. Đối chiếu AP/AR/Inventory/Fixed Asset với GL.
4. Xử lý suspense, GR/IR và tài khoản chờ.
5. Kiểm tra journal và approval.
6. Đóng kỳ theo quyền.
7. Chạy báo cáo tài chính.
8. Finance Controller review và ký.

### 8.2. Điều kiện xác nhận

- Subledger và GL control account khớp.
- Journal có source reference và audit.
- Không duplicate posting.
- Không có giao dịch ngoài cutoff.
- Kỳ kế toán mở/đóng đúng lịch.
- Tài khoản suspense có owner và disposition.
- Báo cáo khớp nguồn và có timestamp.
- Các adjustment có phê duyệt.

Không kết luận R2R hoàn tất chỉ vì trial balance cân. Cần đối chiếu tài khoản kiểm soát với sổ chi tiết và kiểm tra tính đúng của đối tượng, kỳ, currency và source document.

## 9. Xử lý giao dịch mở và ngoại lệ trong chu kỳ đầu

Một chu kỳ thực tế thường có một số giao dịch chưa thể kết thúc ngay. Cần phân loại để biết khoản nào là bình thường và khoản nào ngăn xác nhận hoàn tất.

### 9.1. Các trạng thái quản lý

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Completed | Đạt đầu ra và đối soát | Đóng giao dịch |
| Open – valid | Chưa đến hạn hoặc đang chờ bước nghiệp vụ hợp lệ | Ghi owner, due date và next action |
| Blocked | Không thể tiếp tục vì dependency hoặc kiểm soát | Escalate và đặt điều kiện mở |
| Failed | Actual khác expected hoặc giao dịch thất bại | Defect/incident và khắc phục |
| Partial | Một phần đã hoàn tất, phần còn lại có trạng thái rõ | Đối chiếu lượng/giá trị còn mở |
| Unknown | Không rõ target/partner đã thực hiện chưa | Tra cứu trước retry |
| Cancelled/reversed | Đã hủy/đảo theo quy trình | Giữ audit và liên kết chứng từ |

### 9.2. Giao dịch unknown

Ví dụ payment request gửi sang ngân hàng, ERP timeout trước khi nhận phản hồi. Không gửi lại ngay:
1. Tra cứu theo business key/reference ở ngân hàng.
2. Kiểm tra statement hoặc target status.
3. Xác định lệnh đã thực hiện hay chưa.
4. Liên kết kết quả với request gốc.
5. Chỉ retry nếu có bằng chứng chưa thực hiện và policy cho phép.
6. Lưu audit và reviewer.

Tương tự, với shipment từ 3PL hoặc message WMS, phải kiểm tra hệ thống nguồn trước khi replay.

### 9.3. Backlog và giao dịch chuyển tiếp

Tạo backlog register cho:
- Giao dịch phát sinh trong freeze.
- Message đến muộn.
- Invoice đang hold.
- Hàng trả chưa xử lý xong.
- Payment chưa rõ trạng thái.
- Giao dịch chờ phê duyệt.
- Chứng từ bị reject/quarantine.

Mỗi dòng có owner, priority, age, due date, dependency, impact, next action và evidence. Không coi backlog đã được xử lý chỉ vì đã chuyển ticket sang nhóm hỗ trợ khác.

### 9.4. Điều kiện khoản mở được chấp nhận

Một khoản mở chỉ được chấp nhận trong báo cáo chu kỳ khi:
- Nằm trong ranh giới đã thống nhất.
- Trạng thái hiện tại là hợp lệ theo quy trình.
- Số tiền/số lượng và đối tượng đã xác minh.
- Có owner và due date.
- Có bước tiếp theo rõ.
- Không ảnh hưởng điều kiện kiểm soát hoặc số dư trọng yếu.
- Process owner đồng ý chấp nhận khoản mở.

Nếu thiếu một điều kiện trọng yếu, trạng thái phải là blocked/unknown hoặc exception pending, không tự chuyển thành completed.

## 10. Đối soát để chứng minh chu kỳ hoàn tất

### 10.1. Đối soát theo nhiều chiều

| Chiều | Ví dụ kiểm tra |
|---|---|
| Source/target key | Khóa nguồn map đúng khóa đích |
| Document | PR/PO/GR/invoice/delivery/receipt liên kết |
| Business partner | Đúng customer/supplier |
| Item/UOM | Đúng mã hàng và đơn vị |
| Organization | Đúng legal entity, kho, sales/purchasing org |
| Quantity | Ordered, received, shipped, returned, open |
| Value | Gross, tax, discount, freight, net |
| Due date/status | Aging và trạng thái open item |
| Account/period | GL account, posting period, cutoff |
| Time | Business date, event time, posting time, timezone |
| Integration | Message ID, correlation ID, retry và target status |
| Security | User, role, approval và audit history |

### 10.2. Đối soát số lượng

Ví dụ P2P:
- Ordered 100 EA.
- GR-01 60 EA.
- GR-02 40 EA.
- Cumulative received 100 EA.
- Open PO quantity 0 EA.

Ví dụ O2C:
- Sales order 75 EA.
- Delivery 1: 50 EA.
- Delivery 2: 25 EA.
- Accepted return: 5 EA.
- Net delivered quantity: 70 EA.
- Ending stock phải phản ánh 75 EA issue và 5 EA return theo đúng trạng thái.

### 10.3. Đối soát giá trị và số dư

Cần phân biệt:
- Order value.
- Goods receipt value.
- Invoice value.
- AP/AR open item.
- Payment/receipt.
- Credit memo/return.
- Inventory valuation.
- COGS/revenue.
- GL control balance.

Không cộng một chứng từ ở cả subledger và GL như hai nghĩa vụ riêng. Kiểm tra posting design và control account để tránh double count.

### 10.4. Kiểm tra tính đầy đủ

- Mọi giao dịch thuộc population đã được phân loại.
- Không thiếu source document.
- Không có duplicate business key.
- Reject/quarantine có danh sách và owner.
- Batch có số lượng input/output/reject.
- Tổng chi tiết khớp tổng kiểm soát.
- Các dòng variance có giải thích và disposition.
- Giao dịch sau cutoff không bị trộn vào snapshot trước cutoff.

## 11. Kiểm soát tích hợp và tác vụ nền trong chu kỳ đầu

### 11.1. Integration monitoring

Theo dõi:
- Message sent/received/processed.
- Technical ACK và business ACK.
- Success/reject/timeout.
- Retry count.
- Dead-letter queue.
- Event ordering.
- Duplicate detection.
- Target document ID.
- End-to-end latency.
- Reconciliation giữa source và target.

Thông báo “delivered” chỉ chứng minh message đã được chuyển đến một điểm nhận theo định nghĩa kỹ thuật; nó không chứng minh nghiệp vụ đã commit.

### 11.2. Batch và scheduler

- Kiểm tra lịch chạy và dependency.
- Theo dõi job duration.
- Kiểm tra record count.
- Phân biệt warning với failure.
- Xác minh job restart không tạo duplicate.
- Xem xét job chạy trong giờ cao điểm.
- Kiểm tra người có quyền restart/cancel.
- Lưu log và kết quả đối soát.

### 11.3. Kiểm soát giao dịch tự động

Với auto-post, auto-release, recurring journal hoặc interface:
- Có rule và owner.
- Có scope và threshold.
- Có audit.
- Có exception queue.
- Có cơ chế pause/kill.
- Có reconciliation sau khi chạy.
- Không để retry vô hạn hoặc tạo side effect lặp.

## 12. Xác nhận quyền và kiểm soát trong vận hành thật

Chu kỳ đầu cũng là cơ hội xác minh quyền thực tế:
- Maker không tự approve giao dịch của mình.
- Người duyệt có đúng hạn mức và phạm vi.
- User chỉ truy cập pháp nhân/kho/sales org được cấp.
- Service account chỉ có quyền cần thiết.
- Thay đổi master data có approval.
- Break-glass có thời hạn và hậu kiểm.
- Audit history ghi đủ actor, action, object, time và outcome.

Một quy trình chạy đúng nhờ user admin hoặc người dùng dùng chung tài khoản không phải bằng chứng vận hành đạt. Cần kiểm tra đúng role production-like và xác minh log.

## 13. Hypercare trong chu kỳ đầu

Hypercare là giai đoạn hỗ trợ tăng cường sau go-live, nơi đội dự án và vận hành theo dõi giao dịch thực, xử lý vấn đề nhanh và chuyển giao dần trách nhiệm.

### 13.1. Cơ chế điều hành

- Daily checkpoint với process owner.
- War room hoặc kênh hỗ trợ có owner.
- Incident/defect triage theo mức ảnh hưởng.
- Theo dõi backlog và aging.
- Báo cáo giao dịch fail/blocked/unknown.
- Theo dõi tích hợp và batch.
- Theo dõi hiệu năng và trải nghiệm người dùng.
- Review quyết định mở/đóng workaround.
- Chốt action, owner và deadline.

### 13.2. Phân loại vấn đề

| Mức | Ví dụ | Hướng xử lý |
|---|---|---|
| Critical | Không thể post giao dịch trọng yếu, sai số dư lớn, mất kiểm soát | Kích hoạt incident, cân nhắc dừng quy trình |
| High | Một quy trình/nhóm người dùng bị chặn, workaround rủi ro | Escalate nhanh, owner và ETA |
| Medium | Lỗi có workaround được kiểm soát | Lập ticket và theo dõi |
| Low | Câu hỏi, usability hoặc tài liệu | Hướng dẫn/cải tiến |

Severity phải dựa trên business impact, phạm vi, khả năng workaround và rủi ro dữ liệu/kiểm soát, không chỉ dựa trên số lượng ticket.

### 13.3. Phân biệt incident, defect và request

- **Incident:** dịch vụ hoặc quy trình đang bị gián đoạn/suy giảm.
- **Defect:** hành vi hệ thống khác requirement/design đã duyệt.
- **Service request:** yêu cầu hỗ trợ hoặc thao tác chuẩn.
- **Change request:** đề nghị thay đổi chức năng, quy trình hoặc cấu hình.

Không dùng workaround ngoài kiểm soát để che defect. Nếu workaround được chấp nhận, phải ghi điều kiện, owner, hạn và kiểm soát bù trừ.

## 14. Bộ bằng chứng xác nhận chu kỳ

### 14.1. Hồ sơ đầu vào

- Cycle charter và scope.
- Cutoff và source snapshot.
- Opening balance và migration reconciliation.
- Master data baseline.
- User/role list và approval matrix.
- Environment/release/configuration version.
- Integration map và batch schedule.

### 14.2. Hồ sơ thực thi

- Transaction register.
- Document IDs và source references.
- Approval/workflow history.
- Stock movement và delivery/POD.
- Invoice, credit memo, receipt và payment status.
- Message/correlation IDs.
- Job logs và reject report.
- User/role và timestamp.
- Actual result và evidence theo từng assertion.

### 14.3. Hồ sơ đối soát

- Open PO và receipt.
- AP/AR aging theo đối tác và chứng từ.
- Inventory theo item/location/lot/status.
- Bank reconciliation.
- Fixed asset reconciliation nếu trong scope.
- Subledger-to-GL reconciliation.
- Trial balance và financial report.
- Batch/interface completeness.
- Exception/backlog register.

### 14.4. Hồ sơ chấp nhận

- Cycle completion report.
- Defect/incident summary.
- Open item disposition.
- Risk acceptance nếu có.
- Process owner sign-off.
- Finance/warehouse/operations confirmation.
- Hypercare exit recommendation.
- Handover và action plan.

Bằng chứng phải cho biết môi trường, phiên bản, dữ liệu, người thực hiện, thời điểm, nguồn có thẩm quyền và kết quả thực tế. Ảnh chụp màn hình đơn lẻ không thay thế được ledger, statement hoặc đối soát khi assertion liên quan đến số dư.

## 15. Chỉ số đánh giá chu kỳ đầu

Chỉ số phải có định nghĩa, nguồn và phạm vi. Không đặt một ngưỡng chung cho mọi doanh nghiệp nếu chưa được owner phê duyệt.

| Chỉ số | Cách hiểu |
|---|---|
| Cycle completion rate | Giao dịch hoàn tất / tổng giao dịch thuộc population, theo định nghĩa đã duyệt |
| First-time-right | Giao dịch hoàn tất không cần sửa/rework / giao dịch đã xử lý |
| On-time completion | Giao dịch hoàn tất trong SLA / giao dịch đến hạn |
| Exception rate | Giao dịch có exception / tổng giao dịch |
| Duplicate rate | Giao dịch duplicate / tổng giao dịch nhận/xử lý |
| Reconciliation variance | Số dòng và giá trị chênh lệch sau đối soát |
| Integration success rate | Message xử lý nghiệp vụ thành công / message hợp lệ gửi |
| Backlog aging | Tuổi của giao dịch còn mở |
| Support demand | Ticket theo quy trình, mức độ và nhóm nguyên nhân |
| User proficiency | Tỷ lệ người dùng thực hiện tác vụ đúng theo rubric |

### 15.1. Không để chỉ số tổng che vấn đề

- Cycle completion 98% vẫn có thể không đạt nếu 2% còn lại là payment trọng yếu.
- Tổng AR khớp vẫn có thể sai customer.
- Tổng tồn khớp vẫn có thể sai lot/location.
- Integration success rate cao vẫn có thể có một message thanh toán bị xử lý hai lần.
- Ticket giảm không có nghĩa người dùng đã tự xử lý tốt; có thể họ không còn báo lỗi.

Báo cáo phải phân tích theo quy trình, pháp nhân, đối tác, mức rủi ro và trạng thái.

## 16. Tiêu chí xác nhận hoàn tất một chu kỳ thực

Có thể dùng bộ tiêu chí sau và điều chỉnh theo cycle charter:

| Nhóm | Điều kiện xác nhận |
|---|---|
| Scope | Trigger, population, cutoff và end state đã xác định |
| Transaction | Giao dịch trọng yếu đã đi hết các bước thuộc phạm vi |
| Data | Master, document link, quantity, value và status đúng |
| Integration | Message và trạng thái target được xác minh |
| Control | Approval, SoD, authorization và audit đạt |
| Reconciliation | Subledger, inventory, bank và GL khớp theo chiều cần thiết |
| Exceptions | Open item có owner, due date, disposition và risk acceptance |
| Reporting | Báo cáo đúng nguồn, cutoff, drill-down và quyền |
| Support | Incident/defect trọng yếu đã xử lý hoặc có kiểm soát được duyệt |
| Ownership | Process owner và các owner liên quan ký |
| Handover | Runbook, backlog và trách nhiệm vận hành đã bàn giao |

### 16.1. Kết quả có thể là gì?

- **Completed:** tất cả điều kiện bắt buộc đạt, khoản mở hợp lệ được chấp nhận.
- **Completed with accepted open items:** chu kỳ trong phạm vi đã hoàn tất; các khoản chưa đến hạn hoặc đang chờ bước hợp lệ có owner, hạn và chấp nhận rõ.
- **Partially completed:** một phần quy trình đạt nhưng một bước bắt buộc chưa hoàn tất.
- **Not completed:** có lỗi trọng yếu, sai dữ liệu, giao dịch không rõ hoặc chưa đủ bằng chứng.
- **Blocked:** dependency hoặc điều kiện môi trường ngăn việc kết thúc.

Không đổi “Partially completed” thành “Completed” chỉ vì lịch hypercare đã đến hạn kết thúc.

## 17. Chuyển từ chu kỳ đầu sang vận hành ổn định

### 17.1. Điều kiện bàn giao

- Quy trình và cấu hình được owner xác nhận.
- Data owner nhận trách nhiệm dữ liệu chủ và chất lượng.
- Operations nhận runbook, monitoring và support roster.
- Integration owner nhận dashboard, retry và exception queue.
- Finance nhận reconciliation calendar và close controls.
- Business owner nhận backlog và action plan.
- Vendor/SI có cơ chế escalation sau hypercare.
- Người dùng được đào tạo và có tài liệu phiên bản hiện hành.

### 17.2. Những gì cần chuyển giao

- Service catalogue và dependency map.
- SOP/work instruction.
- Role matrix và access review cadence.
- Interface inventory và support contact.
- Batch/job schedule.
- Data reconciliation procedure.
- Incident/problem/change process.
- Backup/DR reference.
- Known error/accepted workaround.
- Open defect và backlog register.
- Training material và knowledge base.
- KPI baseline và báo cáo vận hành.

### 17.3. Kết thúc hypercare

Không kết thúc hypercare chỉ theo ngày đã định. Cần đánh giá:
- Các quy trình trọng yếu đã chạy được.
- Giao dịch backlog giảm về mức có thể quản lý.
- Không còn incident critical.
- Defect high có disposition và người chấp nhận.
- Operations có thể xử lý sự cố thường gặp.
- Interface/batch ổn định.
- Owner ký chuyển giao.
- Cơ chế hỗ trợ sau hypercare đã rõ.

Nếu một quy trình quan trọng chưa có chu kỳ thực tế do chưa phát sinh nhu cầu, ghi “chưa được xác nhận trong chu kỳ này” và lập lịch xác minh khi có giao dịch phù hợp. Không suy đoán đã đạt.

## 18. Bài tập thực hành: xác nhận chu kỳ đầu sau go-live

### Đề bài

Công ty Minh Phát vừa go-live ERP cho hai quy trình P2P và O2C. Trong chu kỳ đầu, nhóm vận hành ghi nhận:

**P2P**
- PO-101: 100 EA.
- GR-101: nhận 60 EA.
- GR-102: nhận 40 EA.
- IV-101: invoice 60 EA, matching đạt.
- IV-102: invoice 40 EA, matching đạt.
- Hai invoice được duyệt và ghi nhận AP.
- Payment proposal PAY-101 trị giá 10.000.000 VND được submit.
- Chưa có bank statement hoặc trạng thái settlement xác nhận.
- AP aging hiển thị open item 10.000.000 VND.

**O2C**
- SO-201: 75 EA.
- DL-201: giao 50 EA.
- DL-202: giao 25 EA.
- AR-201: invoice 12.000.000 VND.
- CM-201: credit memo 800.000 VND cho 5 EA trả lại.
- RC-201: receipt 8.000.000 VND đã phân bổ.
- AR open balance còn 3.200.000 VND.
- POD của DL-202 đến từ 3PL muộn 4 giờ nhưng có timestamp giao thực tế và correlation ID.

**Inventory/Finance**
- Tồn đầu 0.
- Nhận 100 EA, xuất 75 EA, nhận trả 5 EA.
- Stock ledger cuối kỳ là 30 EA.
- Inventory valuation theo costing đã duyệt là 3.300.000 VND.
- AP/AR control account và GL tổng hợp khớp; chưa drill-down AP theo từng supplier và invoice.
- Một user AP Clerk có thể submit invoice nhưng chưa thử quyền tự approve qua API.
- Có 3 giao dịch đang chờ xử lý: một invoice bị hold do sai đơn giá, một payment chưa rõ trạng thái và một message shipment được gửi lại.

**Yêu cầu:**

1. Xác định ranh giới chu kỳ nào đã có thể xác nhận.
2. Phân biệt phần P2P đã hoàn tất và phần payment chưa được chứng minh.
3. Đối soát số lượng tồn cuối kỳ.
4. Kiểm tra công thức AR open balance.
5. Xác định vì sao tổng AP/AR và GL khớp vẫn chưa đủ.
6. Phân loại ba giao dịch đang chờ xử lý.
7. Xác định bằng chứng cần bổ sung.
8. Đưa ra kết luận chu kỳ Completed, Partially completed hay Not completed theo từng phạm vi.
9. Nêu người chịu trách nhiệm ký và hành động tiếp theo.

### Tự đối chiếu

**1. Ranh giới chu kỳ**

Có thể đánh giá riêng:
- P2P đến invoice/AP recognition.
- P2P đầy đủ đến payment/clearing.
- O2C đến billing/AR/cash application.
- Inventory cycle đến stock reconciliation.
- R2R chỉ được xác nhận khi đối chiếu chi tiết subledger/GL đạt.

Không gộp các phạm vi thành một kết luận duy nhất.

**2. P2P**

- PO 100 EA.
- GR 60 + 40 = 100 EA.
- Open PO quantity = 0.
- IV-101 + IV-102 = 10.000.000 VND.
- AP đã được ghi nhận.
- PAY-101 chỉ có trạng thái Submitted; chưa có bằng chứng ngân hàng settlement hoặc clearing.

Vì vậy, P2P đến invoice/AP có thể được xác nhận nếu AP chi tiết theo supplier/invoice khớp và maker-checker đạt. P2P đến payment chưa hoàn tất/ chưa đủ bằng chứng.

**3. Inventory**

\[
EndingQty=0+100-75+5=30\text{ EA}
\]

Stock quantity 30 EA khớp công thức. Cần xác minh theo item, location, lot và status, không chỉ tổng.

**4. AR**

\[
AR_{open}=12.000.000-800.000-8.000.000
=3.200.000\text{ VND}
\]

AR open balance khớp số liệu mô tả nếu receipt được phân bổ đúng invoice và credit memo tham chiếu đúng delivery.

**5. Tổng khớp chưa đủ**

- AP chưa drill-down theo supplier/invoice.
- Chưa kiểm tra quyền AP Clerk tự approve qua API.
- Payment chưa có trạng thái cuối.
- Message shipment gửi lại cần chứng minh không duplicate.
- Tổng GL khớp không chứng minh từng open item, source reference và due date đúng.

**6. Phân loại giao dịch chờ**

| Giao dịch | Trạng thái | Hành động |
|---|---|---|
| Invoice sai đơn giá | Blocked/On hold | AP/Procurement xác minh PO, receipt, price và disposition |
| Payment chưa rõ trạng thái | Unknown | Treasury tra cứu ngân hàng theo payment reference trước retry |
| Shipment message gửi lại | Pending reconciliation | Integration/Warehouse kiểm tra target document, quantity và duplicate |

**7. Bằng chứng cần bổ sung**

- AP open item theo supplier, invoice, amount và due date.
- Matching detail và approval history.
- API negative test cho AP Clerk và audit.
- Bank statement hoặc target settlement status cho PAY-101.
- DL-202/POD, correlation ID, retry count và stock movement.
- Inventory theo location/lot/status.
- Subledger-to-GL reconciliation chi tiết.
- Owner, due date và disposition của từng khoản mở.

**8. Kết luận**

- P2P đến invoice/AP: có thể Completed khi đối soát chi tiết và quyền đạt; invoice hold cần được ghi nhận là khoản mở có kiểm soát nếu nằm trong population.
- P2P đến payment: Partially completed hoặc Unknown cho tới khi trạng thái PAY-101 được xác minh.
- O2C đến cash application: có thể Completed nếu POD, AR, CM và receipt được đối soát.
- Inventory: có thể Completed nếu 30 EA khớp theo mọi chiều.
- R2R: chưa đủ điều kiện Completed khi AP detail và quyền chưa được xác minh.

Người ký: P2P Process Owner, AP/Finance Owner, Treasury Owner, O2C Process Owner, Warehouse Owner, Integration Owner và Finance Controller theo phạm vi. Operations Owner nhận backlog và support plan.

## 19. Checklist xác nhận chu kỳ đầu

1. **Boundary:** trigger, population, cutoff và end state đã được định nghĩa?
2. **Real transactions:** có giao dịch kinh doanh thực trong phạm vi?
3. **Ownership:** process owner và từng functional owner đã được chỉ định?
4. **Opening data:** số dư đầu và open item được xác minh?
5. **Master data:** đối tác, item, UOM, organization và account đúng?
6. **P2P:** PR/PO/GR/invoice/AP/payment được đối chiếu theo ranh giới?
7. **O2C:** SO/delivery/POD/billing/AR/receipt/credit được đối chiếu?
8. **Inventory:** item/location/lot/status/quantity/value khớp?
9. **R2R:** subledger, GL, period và report khớp?
10. **Integration:** message, ACK, retry, target status và duplicate được kiểm tra?
11. **Security:** role, scope, SoD và audit được xác minh?
12. **Exceptions:** hold, blocked, partial và unknown có owner/disposition?
13. **Backlog:** có due date, priority và next action?
14. **Reconciliation:** kiểm tra theo đối tác/chứng từ/tài khoản, không chỉ tổng?
15. **Reporting:** báo cáo đúng cutoff, data-as-of, filter và drill-down?
16. **Hypercare:** incident/defect có severity, owner và escalation?
17. **Evidence:** document ID, timestamp, user, environment và source đầy đủ?
18. **Acceptance:** process owner ký đúng phạm vi?
19. **Handover:** operations nhận runbook, KPI, backlog và support model?
20. **Stability:** có kế hoạch theo dõi chu kỳ tiếp theo và cải tiến?

## Ghi nhớ

Một chu kỳ nghiệp vụ thực bắt đầu từ sự kiện kinh doanh và chỉ hoàn tất khi đầu ra trong phạm vi được tạo đúng, các tác động liên quan được đối soát, ngoại lệ có disposition và owner nghiệp vụ chấp nhận. Go-live, login thành công, batch Success hoặc tổng số dư khớp không tự chứng minh quy trình đầu-cuối đã hoàn tất. Cần xác định ranh giới chu kỳ trước khi chạy, theo dõi P2P/O2C/Inventory/R2R theo chứng từ và dữ liệu chi tiết, xử lý giao dịch unknown trước retry, và lưu bằng chứng có thể truy vết. Khoản mở hợp lệ có thể tồn tại nếu ranh giới chu kỳ cho phép và owner chấp nhận rõ; không được gọi payment hoặc bước bắt buộc chưa xác minh là hoàn tất. Chỉ chuyển sang vận hành ổn định khi process owner ký, operations nhận trách nhiệm và backlog còn lại có kiểm soát.
