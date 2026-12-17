# Đối chiếu số lượng, giá trị và số dư hai phía trước khi người dùng xác nhận phục hồi

## 1. Mục tiêu đối chiếu sau sự cố và phục hồi

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (fit–gap) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Sau khi bàn giao, đội hỗ trợ vận hành phải xử lý sự cố, khôi phục dịch vụ và chứng minh dữ liệu trở lại trạng thái có thể sử dụng an toàn.

Khi ERP hoặc một hệ thống liên quan gặp sự cố, việc khởi động lại ứng dụng hay restore database thành công chỉ chứng minh một phần kỹ thuật. Người dùng chỉ nên xác nhận phục hồi sau khi dữ liệu và giao dịch trong phạm vi ảnh hưởng được đối chiếu với một phía tham chiếu có thẩm quyền. Việc đối chiếu cần xem cả **số lượng, giá trị và số dư**, ở mức tổng hợp và từng đối tượng nghiệp vụ.

Trong bài này, **hai phía** là:

- **Phía tham chiếu (reference side):** nguồn dữ liệu hoặc hồ sơ được chọn làm căn cứ so sánh tại một thời điểm xác định. Có thể là hệ thống nguồn, snapshot trước sự cố, sổ phụ, WMS, ngân hàng hoặc báo cáo đã được chủ dữ liệu xác nhận.
- **Phía phục hồi (recovered side):** dữ liệu trong ERP/hệ thống đích sau restore, replay, correction hoặc khôi phục dịch vụ.

Tùy quy trình, hai phía cũng có thể là subledger và tài khoản kiểm soát GL, WMS và ERP, hoặc hai bản ghi trước/sau phục hồi. Phải xác định rõ cặp đối chiếu cho từng đối tượng; không so sánh các số liệu khác phạm vi, khác thời điểm hoặc khác định nghĩa.

Mục tiêu đối chiếu:

- Chứng minh dữ liệu trong phạm vi đã phục hồi đầy đủ và đúng khóa.
- Phát hiện record bị thiếu, trùng, sai trạng thái hoặc gán nhầm đối tượng.
- Xác nhận số lượng, giá trị, công nợ và số dư nhất quán.
- Phân biệt giao dịch đã commit, đang chờ, bị từ chối và phát sinh sau cut-off.
- Xác định chênh lệch, owner, nguyên nhân và cách xử lý được phê duyệt.
- Cung cấp bằng chứng để người dùng nghiệp vụ quyết định có thể tiếp tục làm việc hay chưa.

**Nguyên tắc:** Không xác nhận phục hồi chỉ vì hai tổng số bằng nhau hoặc hệ thống hiển thị trạng thái Online. Cần đối chiếu theo thời điểm, khóa nghiệp vụ, trạng thái và các chiều quan trọng; mọi chênh lệch phải được xử lý hoặc chấp nhận đúng thẩm quyền trước khi mở lại quy trình bị ảnh hưởng.

## 2. Khi nào phải đối chiếu hai phía?

Đối chiếu cần được thực hiện sau các sự kiện có khả năng làm dữ liệu giữa hai phía không còn đồng nhất:

- Restore database hoặc file từ backup.
- Failover sang site/region dự phòng.
- Khôi phục sau lỗi ứng dụng, database, middleware hoặc network.
- Replay message, reprocess file hoặc chạy lại batch.
- Sửa lỗi dữ liệu (data correction) hoặc đảo giao dịch (reversal).
- Khôi phục interface sau thời gian pause/queue backlog.
- Chuyển đổi dữ liệu hoặc nạp lại một phần dữ liệu.
- Khắc phục lỗi khiến giao dịch đã commit nhưng ACK bị mất.
- Mở lại kỳ hoặc tiếp tục xử lý sau cut-off.

### 2.1. Đối chiếu theo loại phục hồi

| Tình huống | Hai phía thường dùng | Trọng tâm |
|---|---|---|
| Restore ERP | Snapshot/sổ nguồn đã xác nhận ↔ ERP sau restore | Record, số dư, transaction log và giao dịch sau restore point. |
| WMS–ERP outage | WMS event/receipt ↔ ERP material document | Số event, số lượng, UOM, plant, kho và trạng thái commit. |
| API/message replay | Producer/outbox ↔ consumer/target | Message ID, business key, duplicate và ACK nghiệp vụ. |
| Bank interface recovery | Sao kê/statement ↔ ERP bank/GL records | Số giao dịch, số tiền, currency, value date và trạng thái. |
| AR/AP recovery | Hồ sơ hóa đơn/open items ↔ subledger và GL | Đối tác, chứng từ, hạn thanh toán, số dư và tài khoản kiểm soát. |
| Inventory recovery | WMS/stock snapshot ↔ ERP inventory | Material, plant, storage location, batch, UOM, quantity và value. |
| Batch rerun | Input manifest/checkpoint ↔ output sau rerun | Input/output count, run ID, partition và không ghi trùng. |

### 2.2. Khi nào chưa thể đối chiếu?

Không bắt đầu kết luận nếu:

- Chưa xác định được snapshot hoặc nguồn tham chiếu có thẩm quyền.
- Hai phía dùng cut-off khác nhau mà chưa có quy tắc xử lý giao dịch phát sinh giữa hai mốc.
- Chưa biết một giao dịch đã commit hay chỉ mới được gửi.
- Không xác định được khóa ghép hoặc mapping nguồn–đích.
- Chưa chuẩn hóa đơn vị tính, tiền tệ, dấu Nợ/Có hoặc quy tắc làm tròn.
- Dữ liệu phía tham chiếu chưa được process/data owner xác nhận.

Trong các trường hợp này, ghi nhận trạng thái **Not ready to reconcile**, chỉ định owner làm rõ và giữ giao dịch ở trạng thái an toàn. Không tự tạo số liệu thay thế để hoàn tất đối chiếu.

## 3. Xác định phạm vi và thời điểm đối chiếu

### 3.1. Chốt phạm vi nghiệp vụ

Trước khi lấy dữ liệu, xác định:

- Module, quy trình và pháp nhân bị ảnh hưởng.
- Plant, warehouse, storage location hoặc business unit.
- Loại đối tượng: master data, chứng từ, open item, số dư, movement hoặc message.
- Khoảng thời gian bắt đầu/kết thúc.
- Các trạng thái được tính vào phạm vi.
- Giao dịch đã hoàn tất, pending, rejected, reversed hoặc cancelled.
- Interface/batch/job có liên quan.
- Owner xác nhận phạm vi.

Không lấy toàn bộ dữ liệu ERP để so sánh nếu sự cố chỉ ảnh hưởng một pháp nhân hoặc một khoảng thời gian, trừ khi có bằng chứng sự cố lan rộng.

### 3.2. Xác định snapshot và cut-off

Mỗi lần đối chiếu cần có:

- Reference snapshot ID hoặc report ID.
- Ngày nghiệp vụ (business date).
- Thời điểm chốt và timezone.
- Phạm vi chứng từ đã bao gồm.
- Watermark/offset cuối của interface nếu có.
- Trạng thái batch/job tại thời điểm chốt.
- Người tạo và người xác nhận snapshot.

Ví dụ: snapshot nguồn chốt lúc 20:00 theo giờ Việt Nam. Giao dịch phát sinh lúc 20:15 không được cộng vào snapshot 20:00. Giao dịch này phải được theo dõi riêng và xử lý sau khi xác định hệ thống nào là nguồn ghi nhận tiếp theo.

### 3.3. Xử lý giao dịch phát sinh sau cut-off

Lập danh sách riêng cho:

- Giao dịch ngoại tuyến (offline transaction).
- Message đến muộn (late-arriving event).
- Giao dịch đã gửi nhưng chưa có business ACK.
- Giao dịch đã commit sau snapshot nhưng trước khi dịch vụ bị dừng.
- Giao dịch phát sinh trong thời gian hệ thống phục hồi.

Mỗi giao dịch có ID duy nhất, thời điểm, người tạo, nguồn, trạng thái, owner và quyết định nhập/replay/hold. Không cộng giao dịch sau cut-off vào số liệu snapshot để làm cho hai tổng bằng nhau.

### 3.4. Freeze và kiểm soát chuyển động trong lúc đối chiếu

Nếu cần một ảnh chụp ổn định:

1. Thông báo phạm vi và thời gian freeze.
2. Dừng hoặc kiểm soát interface/batch liên quan.
3. Xác định giao dịch nào đang xử lý dở.
4. Ghi queue, checkpoint và transaction status.
5. Chụp snapshot hai phía theo cùng phạm vi.
6. Chỉ mở lại luồng theo thứ tự được phê duyệt.

Không dừng toàn bộ hệ thống nếu có thể cô lập an toàn một luồng. Ngược lại, không để giao dịch mới tiếp tục thay đổi dữ liệu trong phạm vi đang đối chiếu mà không có cách phân loại.

## 4. Chuẩn hóa hai phía trước khi so sánh

### 4.1. Khóa ghép và định danh

Chọn business key ổn định để ghép record:

- Company code/legal entity.
- Customer/vendor/material ID.
- Document number và line item.
- Plant/storage location/batch/serial.
- Bank account và statement line reference.
- Event/message ID hoặc source transaction ID.
- Fiscal year/period và posting date.

Không ghép chỉ theo tên hiển thị hoặc một phần mã nếu có nguy cơ trùng. Không loại bỏ tiền tố, hậu tố hoặc ký tự phân biệt nếu chúng thuộc khóa nghiệp vụ.

### 4.2. Mapping nguồn–đích

Nếu hai phía dùng mã khác nhau, cần mapping được phê duyệt:

| Nguồn | Đích | Quy tắc |
|---|---|---|
| Source customer ID | ERP Business Partner ID | Mapping một-một hoặc quan hệ được phê duyệt. |
| Source material code | ERP material ID | Xác nhận plant/UOM và trạng thái. |
| External warehouse | ERP storage location | Có bảng mapping và owner. |
| Source currency | ERP currency | Giữ currency gốc và quy tắc quy đổi. |
| Source status | ERP document status | Mapping theo ý nghĩa nghiệp vụ. |

Mapping phải kiểm tra tính duy nhất và quan hệ một-một/nhiều-một theo thiết kế. Hai khách hàng khác nhau không được ghép thành một chỉ vì mã rút gọn giống nhau.

### 4.3. Chuẩn hóa đơn vị tính

Đối với quantity:

- Xác nhận base UOM và alternative UOM.
- Kiểm tra conversion factor và ngày hiệu lực.
- Không cộng trực tiếp EA với BOX, KG với TON hoặc L với ML.
- Kiểm tra số chữ số thập phân và quy tắc làm tròn.
- Xác nhận batch/serial có yêu cầu số lượng nguyên hay không.

Ví dụ 12 BOX với 10 EA/BOX tương đương 120 EA. Nếu một phía lưu BOX và phía kia lưu EA, cần quy đổi trước khi tính variance.

### 4.4. Chuẩn hóa tiền tệ và dấu

Đối với value/balance:

- Giữ currency gốc khi đối chiếu.
- Chỉ quy đổi sang currency báo cáo khi có tỷ giá, ngày tỷ giá và loại tỷ giá được xác nhận.
- Thống nhất quy ước dấu Nợ/Có hoặc debit/credit.
- Kiểm tra số lẻ, precision và rounding.
- Phân biệt document currency, local currency và group currency.
- Không cộng các khoản khác currency khi chưa quy đổi.

Không dùng một tỷ giá hiện tại để quy đổi lại giao dịch lịch sử nếu policy yêu cầu tỷ giá tại ngày giao dịch.

### 4.5. Chuẩn hóa trạng thái

Hai phía có thể dùng tên trạng thái khác nhau. Cần mapping theo ý nghĩa:

| Nhóm nghiệp vụ | Ý nghĩa cần xác định |
|---|---|
| Created/Queued | Đã tạo hoặc đang chờ xử lý. |
| Sent/Received | Đã gửi hoặc kênh nhận đã nhận thông điệp. |
| Validated | Đã qua kiểm tra dữ liệu. |
| Accepted | Bên nhận chấp nhận xử lý. |
| Posted/Completed | Đã ghi nhận nghiệp vụ hoặc hoàn tất. |
| Rejected/Blocked | Không thể tiếp tục, cần xử lý. |
| Reversed/Cancelled | Đã đảo hoặc hủy theo quy trình. |

Received không đồng nghĩa Posted. Một message có thể được nhận nhưng chưa tạo chứng từ. Chỉ so sánh trạng thái sau khi xác định ý nghĩa tương đương.

## 5. Ba lớp đối chiếu: số lượng, giá trị và số dư

### 5.1. Đối chiếu số lượng record

Số lượng record giúp phát hiện mất hoặc trùng:

\[
\text{Count variance}=\text{Target count}-\text{Reference count}
\]

Nếu count variance khác 0, cần phân loại:

- Record thiếu ở phía phục hồi.
- Record trùng ở phía phục hồi.
- Record bị từ chối có lý do.
- Record pending chưa hoàn tất.
- Record ngoài phạm vi/cut-off.
- Record đã hủy/đảo theo quy tắc.

Không cộng record pending vào nhóm completed để làm cho số lượng khớp. Cần báo cáo riêng từng trạng thái.

### 5.2. Đối chiếu giá trị

Đối chiếu tổng amount:

\[
\text{Value variance}=\text{Target value}-\text{Reference value}
\]

Phải nhóm theo currency, company code, account, business date, document type và các chiều cần thiết. Nếu amount khác nhau do rounding, phải có quy tắc và tolerance được owner phê duyệt.

Count có thể khớp nhưng value sai nếu:

- Sai đơn giá hoặc tỷ giá.
- Sai thuế/chiết khấu.
- Sai dấu Nợ/Có.
- Sai UOM conversion.
- Một record bị thay thế bằng record khác có cùng số lượng.
- Sai mapping account hoặc đối tác.

### 5.3. Đối chiếu số dư

Số dư là giá trị còn lại tại một thời điểm hoặc kỳ. Phải xác định loại số dư:

- Số dư đầu kỳ.
- Phát sinh Nợ/Có trong kỳ.
- Số dư cuối kỳ.
- Số dư open item chưa thanh toán.
- Số lượng và giá trị tồn kho.
- Số dư tài khoản ngân hàng.
- Số dư tài khoản kiểm soát subledger/GL.

Với tài khoản theo nguyên tắc debit/credit, thống nhất quy ước dấu trước khi so sánh. Không chỉ so tổng Nợ và tổng Có của toàn sổ vì các sai lệch theo tài khoản/đối tượng có thể bù trừ lẫn nhau.

### 5.4. Kiểm tra quan hệ đầu kỳ – phát sinh – cuối kỳ

Với số dư có thể mô hình hóa:

\[
\text{Closing balance}=\text{Opening balance}+\text{Net movements}
\]

Với tồn kho:

\[
\text{Closing qty}=\text{Opening qty}+\text{Receipts}-\text{Issues}\pm\text{Adjustments}
\]

Với tiền:

\[
\text{Closing cash}=\text{Opening cash}+\text{Receipts}-\text{Payments}\pm\text{Adjustments}
\]

Với tài khoản kế toán, cần áp dụng dấu Nợ/Có theo chart of accounts và policy. Công thức chỉ hữu ích khi tất cả movement trong phạm vi được phân loại đầy đủ và không bị tính hai lần.

### 5.5. Vì sao cần cả ba lớp?

| Kết quả | Điều có thể phát hiện | Điều chưa chứng minh |
|---|---|---|
| Count khớp | Số record tổng thể tương đương. | Record đúng khóa, đúng giá trị hay đúng trạng thái. |
| Value khớp | Tổng giá trị bằng nhau. | Đối tượng/đối tác/tài khoản được gán đúng. |
| Balance khớp | Số dư tổng hoặc tài khoản bằng nhau. | Không có record thiếu/trùng hoặc sai phân loại. |
| Record-level match | Từng khóa và thuộc tính khớp trong phạm vi. | Các giao dịch ngoài phạm vi hoặc phát sinh sau cut-off. |

Kết luận chỉ đáng tin khi các lớp được kết hợp với nhau và các ngoại lệ có giải thích.

## 6. Đối chiếu ở cấp tổng hợp và cấp bản ghi

### 6.1. Cấp tổng hợp (control totals)

So sánh:

- Tổng số record.
- Tổng quantity theo UOM.
- Tổng value theo currency.
- Tổng debit/credit theo account.
- Số lượng theo trạng thái.
- Số chứng từ theo pháp nhân, plant, warehouse hoặc period.

Control totals giúp phát hiện sai lệch nhanh, nhưng không đủ để chứng minh từng record đúng.

### 6.2. Cấp chiều nghiệp vụ

Nhóm dữ liệu theo các chiều có ý nghĩa:

- Company code/legal entity.
- Customer/vendor.
- Material/plant/storage location/batch.
- GL account/subledger.
- Currency và fiscal period.
- Document type và posting date.
- Payment method/bank account.

Nếu tổng toàn hệ thống bằng nhau nhưng một plant thiếu 100 EA và plant khác thừa 100 EA, đối chiếu theo plant sẽ phát hiện sai lệch.

### 6.3. Cấp bản ghi (record-level matching)

Với mỗi record, kiểm tra:

- Business key/source key/target key.
- Document ID và line item.
- Quantity, UOM, unit price, amount và currency.
- Posting date/due date/value date.
- Account, partner, plant và location.
- Status, clearing/reversal reference.
- Event/message ID và source reference.

Kết quả matching có thể phân loại:

- Exact match.
- Match sau mapping/quy đổi đã phê duyệt.
- Missing in target.
- Missing in source.
- Duplicate.
- Key mismatch.
- Value/quantity mismatch.
- Status mismatch.
- Pending/in-flight.
- Out of scope/after cut-off.

### 6.4. Xử lý record một-nhiều hoặc nhiều-một

Một giao dịch nguồn có thể được chia thành nhiều dòng đích hoặc nhiều dòng nguồn được tổng hợp thành một chứng từ đích. Khi đó, không ép so khớp một-một. Phải có quy tắc phân rã/tổng hợp:

- Parent-child reference.
- Grouping key.
- Tổng quantity/value của nhóm.
- Điều kiện trạng thái.
- Bằng chứng mapping và owner.

Nếu không có quy tắc được phê duyệt, đánh dấu exception thay vì tự ghép record.

## 7. Đối chiếu tồn kho: số lượng và giá trị

### 7.1. Các chiều cần đối chiếu

Tồn kho cần kiểm tra theo:

- Material.
- Plant.
- Storage location.
- Batch/serial.
- Stock type (unrestricted, quality inspection, blocked, consignment...).
- UOM.
- Ownership/special stock nếu có.
- Posting date và movement type.

Không chỉ so tổng quantity của cả kho. Hàng ở sai plant, sai batch hoặc sai stock type có thể không sử dụng được dù tổng số lượng bằng nhau.

### 7.2. Đối chiếu movement

Lập danh sách movement trong khoảng thời gian:

- Goods receipt.
- Goods issue.
- Transfer posting.
- Stock transfer.
- Inventory adjustment.
- Reversal/cancellation.
- Production consumption/receipt.

Mỗi movement cần material document/reference, quantity, UOM, plant/location, batch, posting date và trạng thái. So sánh movement nguồn và đích theo business key; kiểm tra reversal không bị tính cùng giao dịch gốc như hai phát sinh độc lập.

### 7.3. Đối chiếu giá trị tồn kho

Giá trị tồn kho có thể phụ thuộc valuation area, valuation class, moving average/standard price, currency, landed cost và kỳ kế toán. Vì vậy:

- Đối chiếu quantity trước.
- Xác nhận valuation method và price control.
- Kiểm tra unit price/valuation layer.
- Kiểm tra currency và exchange rate.
- Đối chiếu inventory subledger với GL.
- Phân loại chênh lệch do timing, revaluation hoặc posting chưa hoàn tất.

Không tính giá trị chỉ bằng quantity × một đơn giá nếu hệ thống có nhiều valuation layer hoặc giá bình quân biến động.

### 7.4. Ví dụ tồn kho

Tại một kho, phía tham chiếu có:

- Tồn đầu kỳ: 1.000 EA.
- Nhập: 200 EA.
- Xuất: 150 EA.
- Điều chỉnh được phê duyệt: giảm 5 EA.
- Tồn cuối kỳ kỳ vọng: \(1.000+200-150-5=1.045\) EA.

Giá trị tham chiếu theo đơn giá minh họa 50.000 VND/EA là 52.250.000 VND. Phía phục hồi ghi 1.040 EA và 52.000.000 VND.

| Chỉ tiêu | Tham chiếu | Phục hồi | Variance (phục hồi − tham chiếu) |
|---|---:|---:|---:|
| Quantity | 1.045 EA | 1.040 EA | -5 EA |
| Value | 52.250.000 VND | 52.000.000 VND | -250.000 VND |

Không điều chỉnh tăng 5 EA chỉ để cân tổng. Cần truy tìm movement thiếu, ví dụ receipt event chưa được ghi nhận, xác định event đã commit hay chưa, rồi correction/replay theo quy trình được phê duyệt. Nếu đã có material document nhưng ACK mất, replay có thể tạo tồn kho trùng.

## 8. Đối chiếu AR, AP và GL

### 8.1. Accounts Receivable (AR)

Đối chiếu:

- Customer/Business Partner.
- Invoice/credit memo/payment document.
- Due date và clearing status.
- Document currency và local currency.
- Open amount và số dư theo khách hàng.
- AR subledger với tài khoản kiểm soát GL.

Một tổng AR khớp không chứng minh số dư từng khách hàng đúng. Khoản phải thu có thể bị gán nhầm đối tác nhưng tổng toàn bộ vẫn bằng nhau.

### 8.2. Accounts Payable (AP)

Đối chiếu:

- Vendor/Business Partner.
- Invoice, credit memo, payment và withholding tax.
- Due date, payment block và clearing.
- Currency, amount và payment status.
- AP subledger với GL control account.

Không đánh dấu hóa đơn đã thanh toán chỉ vì bank file đã gửi. Cần phân biệt sent, bank accepted, settled và reconciled theo interface contract.

### 8.3. General Ledger (GL)

Đối chiếu:

- Opening balance.
- Debit/credit movements.
- Closing balance.
- Company code, account, currency và fiscal period.
- Subledger control accounts.
- Suspense/clearing accounts.
- Journal entry và reversal reference.

Tổng Nợ bằng tổng Có là kiểm tra cân bằng kế toán ở cấp tổng; vẫn cần đối chiếu từng tài khoản, đối tác và chứng từ để phát hiện sai phân loại hoặc sai mapping.

### 8.4. Ví dụ sai đối tác nhưng tổng AR vẫn khớp

Phía tham chiếu có:

- Khách A: 80 triệu VND, hóa đơn AR-01, đã quá hạn.
- Khách B: 50 triệu VND, hóa đơn AR-02, chưa đến hạn.
- Tổng AR: 130 triệu VND.

Phía phục hồi lại ghi:

- Khách A: 50 triệu VND.
- Khách B: 80 triệu VND.
- Tổng AR: 130 triệu VND.

Tổng AR bằng nhau nhưng 30 triệu đã bị gán sai đối tác ở mỗi phía. Báo cáo theo customer và invoice sẽ phát hiện variance:

| Đối tượng | Tham chiếu | Phục hồi | Variance |
|---|---:|---:|---:|
| Khách A | 80 | 50 | -30 |
| Khách B | 50 | 80 | +30 |
| Tổng | 130 | 130 | 0 |

Không chấp nhận vì tổng bằng nhau. Cần sửa mapping hoặc correction theo quy trình, xác nhận hóa đơn và hạn thanh toán đúng khách hàng, sau đó đối chiếu lại AR subledger với GL.

## 9. Đối chiếu tiền, ngân hàng và giao dịch thanh toán

### 9.1. Các chiều cần kiểm tra

- Bank account và company code.
- Statement ID/line reference.
- Payment run/payment document.
- Transaction reference và beneficiary.
- Currency, amount, value date.
- Trạng thái gửi, ngân hàng chấp nhận, thanh toán và clearing.
- Phí, tỷ giá và chênh lệch thời điểm.

### 9.2. Bank reconciliation

So sánh sao kê ngân hàng với ERP theo từng statement line và payment/receipt reference. Phân loại:

- Khớp hoàn toàn.
- ERP đã ghi, sao kê chưa xuất hiện (timing).
- Sao kê có, ERP chưa ghi.
- Amount/fee/exchange difference.
- Duplicate payment/receipt.
- Rejected/returned transaction.
- Chưa xác định được reference.

Không coi mọi timing difference là lỗi dữ liệu; nhưng phải có tuổi chênh lệch, owner và ngày dự kiến giải quyết. Không xóa dòng chưa khớp để làm báo cáo sạch.

### 9.3. Chống thanh toán trùng sau phục hồi

Nếu payment instruction đã gửi nhưng ACK mất:

1. Tra payment ID, bank reference và trạng thái ở ngân hàng/cổng thanh toán.
2. Xác định đã accepted/settled/rejected hay chưa.
3. Đối chiếu bank statement và ERP payment document.
4. Chỉ gửi lại khi xác nhận chưa có hiệu ứng thanh toán và được phép.
5. Ghi rõ người quyết định, thời điểm và bằng chứng.

Retry mù có thể thanh toán hai lần. Trạng thái “sent” không chứng minh tiền đã rời tài khoản; trạng thái “timeout” cũng không chứng minh giao dịch chưa được ngân hàng nhận.

## 10. Đối chiếu interface, batch và message backlog

### 10.1. Đối chiếu message

Với interface, lập bảng theo:

- Source event/message ID.
- Business key.
- Producer timestamp.
- Queue/consumer.
- Technical ACK.
- Business ACK.
- Target document ID.
- Processed/rejected/dead-letter status.
- Retry count.

### 10.2. Đối chiếu số lượng và giá trị message

Theo từng interface/run:

\[
\text{Input}=\text{Accepted}+\text{Rejected}+\text{Pending}+\text{Explicitly skipped}
\]

Chỉ sử dụng công thức khi các nhóm loại trừ lẫn nhau và mọi record đều được phân loại. Không chuyển pending vào skipped để làm cân tổng.

Nếu interface truyền amount/quantity, đối chiếu tổng theo currency/UOM và business key. Message count bằng nhau không chứng minh payload đúng.

### 10.3. Replay và checkpoint

Trước replay:

- Xác định message đã được consumer nhận hay chưa.
- Tra cứu target document theo business key.
- Kiểm tra transaction đã commit hay chưa.
- Xác định checkpoint/offset.
- Xác định event đã bị từ chối hay đang pending.
- Kiểm tra idempotency và duplicate protection.
- Phê duyệt replay theo quy trình.

Sau replay, đối chiếu số message, target document, quantity/value và trạng thái cuối. Lưu run ID trước và sau replay.

### 10.4. Batch và run reconciliation

Với batch:

- Input manifest và checksum.
- Run ID, partition và checkpoint.
- Accepted/rejected/skipped/pending count.
- Output document count và amount.
- Restart/rerun history.
- Reconciliation status.

Không so batch mới với output cũ nếu hai bên dùng input snapshot hoặc mapping version khác nhau.

## 11. Ngưỡng chấp nhận và phân loại chênh lệch

### 11.1. Không có một tolerance chung

Tolerance phải tùy loại dữ liệu và quy định nghiệp vụ:

| Loại dữ liệu | Nguyên tắc tham chiếu |
|---|---|
| Serial number/asset ID/customer key | Exact match; không cho phép sai khóa. |
| Số lượng hàng hóa | Thường phải khớp chính xác theo UOM; ngoại lệ đo lường phải có policy. |
| Giá trị tiền tệ | Theo currency precision và quy tắc rounding đã duyệt. |
| FX conversion | Theo rate type/date và tolerance được Finance duyệt. |
| Tax/withholding | Theo quy tắc thuế và độ chính xác bắt buộc. |
| Timestamp | Có thể có chênh lệch kỹ thuật nhưng business date/status phải đúng. |
| Aggregate reporting | Có thể có timing difference, nhưng phải phân loại và có hạn xử lý. |

Không tự đặt tolerance bằng một tỷ lệ phần trăm chung cho mọi tài khoản, tồn kho hoặc khách hàng.

### 11.2. Phân loại chênh lệch

- **Missing:** có ở tham chiếu nhưng không có ở phục hồi.
- **Duplicate:** xuất hiện nhiều lần ở phía phục hồi.
- **Wrong key/mapping:** đúng giá trị nhưng sai đối tượng.
- **Quantity variance:** số lượng khác.
- **Value variance:** giá trị khác.
- **Balance variance:** số dư đầu/cuối hoặc theo tài khoản khác.
- **Status variance:** trạng thái nghiệp vụ không tương đương.
- **Timing difference:** khác thời điểm hợp lệ theo cut-off.
- **Rounding/FX:** chênh do quy tắc làm tròn/tỷ giá đã được xác nhận.
- **Out of scope:** ngoài phạm vi đã chốt.
- **Unknown:** chưa xác định nguyên nhân; phải tiếp tục điều tra.

Không gộp Unknown vào timing hoặc rounding chỉ để đạt trạng thái pass.

### 11.3. Ma trận mức độ

| Mức | Ví dụ | Hành động |
|---|---|---|
| Critical | Sai khóa đối tác, mất/trùng thanh toán, sai tồn kho trọng yếu, lệch GL không giải thích. | Dừng xác nhận phục hồi, containment và escalation. |
| High | Thiếu record quan trọng, sai trạng thái hoặc lệch amount vượt ngưỡng. | Giữ quy trình liên quan, correction và đối chiếu lại. |
| Medium | Timing difference có owner/hạn rõ, không ảnh hưởng số dư khả dụng. | Theo dõi, phê duyệt theo policy và đóng trong SLA. |
| Low | Sai nhãn/report presentation không ảnh hưởng số liệu nguồn. | Ghi defect và xử lý theo backlog. |

Severity thực tế phải do owner đánh giá theo tác động, không chỉ theo số lượng record.

## 12. Xử lý chênh lệch và xác nhận correction

### 12.1. Quy trình xử lý

1. Tạo variance/exception ID.
2. Gắn source key, target key và business reference.
3. Xác định loại, giá trị, phạm vi và thời điểm.
4. Chỉ định data/process/finance owner.
5. Phân tích nguyên nhân gốc.
6. Đề xuất correction, reversal, replay hoặc chờ timing.
7. Phê duyệt theo thẩm quyền.
8. Thực hiện qua chức năng/công cụ được hỗ trợ.
9. Đối chiếu lại cả record và tổng.
10. Lưu bằng chứng, người thực hiện và người kiểm tra.

### 12.2. Không sửa để ép tổng khớp

Không:

- Ghi journal entry không có căn cứ để bù variance.
- Thay đổi customer/vendor/material key chỉ để tổng khớp.
- Xóa record trùng mà không xác định chứng từ gốc và downstream.
- Replay message khi chưa kiểm tra commit.
- Sửa trực tiếp database ngoài phương pháp được hỗ trợ.
- Gộp các variance đối tượng khác nhau thành một số net zero.

Nếu cần journal adjustment, phải có chứng từ, lý do, account, period, approver và liên kết tới variance gốc. Adjustment không thay thế việc sửa nguyên nhân mapping hoặc missing record.

### 12.3. Xác nhận sau correction

Sau correction:

- Chạy lại matching theo source/target key.
- Kiểm tra quantity/value/status.
- Kiểm tra opening + movements = closing.
- Đối chiếu subledger với GL.
- Kiểm tra interface/queue không còn tạo sai lệch mới.
- Xác nhận downstream và báo cáo bị ảnh hưởng.
- Cập nhật variance register và đóng khi có đủ bằng chứng.

## 13. Bằng chứng đối chiếu và audit trail

### 13.1. Evidence pack

Một bộ bằng chứng nên gồm:

- Reconciliation ID và incident/recovery ID.
- Phạm vi, snapshot ID, cut-off và timezone.
- Nguồn tham chiếu và người xác nhận.
- Extract hai phía và thời điểm lấy.
- Mapping version và quy tắc chuẩn hóa.
- Control totals theo count/quantity/value/balance.
- Record-level match result.
- Danh sách missing/duplicate/mismatch/pending.
- Variance register, owner và quyết định.
- Correction/reversal/replay reference.
- Kết quả đối chiếu sau correction.
- Chữ ký process/data/finance owner và người dùng xác nhận.

### 13.2. Bảo vệ bằng chứng

- Lưu ở repository được kiểm soát.
- Phân quyền theo vai trò.
- Giữ log và file gốc ở dạng không bị ghi đè.
- Mask dữ liệu nhạy cảm khi chia sẻ.
- Ghi checksum/version nếu quy trình yêu cầu.
- Tuân thủ retention và legal hold.
- Không gửi extract chứa dữ liệu cá nhân/tài chính qua kênh không được phép.

### 13.3. Traceability

Mỗi chênh lệch phải truy vết được:

\[
\text{Incident}
\rightarrow \text{Recovery run}
\rightarrow \text{Reference snapshot}
\rightarrow \text{Variance}
\rightarrow \text{Correction}
\rightarrow \text{Reconciliation}
\rightarrow \text{User acceptance}
\]

Liên kết này giúp kiểm toán hoặc điều tra sau sự cố xác định ai quyết định, dữ liệu nào bị ảnh hưởng và tại sao hệ thống được mở lại.

## 14. Người dùng xác nhận phục hồi

### 14.1. Vai trò xác nhận

| Vai trò | Phạm vi xác nhận |
|---|---|
| Data owner/steward | Khóa, mapping, chất lượng và tính đầy đủ dữ liệu. |
| Warehouse/inventory owner | Số lượng, UOM, batch, location và giá trị tồn kho. |
| Finance/controller | AR/AP, GL, bank, currency, posting và số dư. |
| Process owner | Quy trình đầu-cuối, trạng thái và ngoại lệ. |
| IT/operations owner | Dịch vụ, interface, batch, backup/restore và monitoring. |
| Business user/key user | Giao dịch thực tế và khả năng tiếp tục công việc. |
| Service owner/incident manager | Tổng hợp bằng chứng và điều phối quyết định. |

Người dùng xác nhận phần nghiệp vụ mình chịu trách nhiệm; họ không thay thế chữ ký chuyên môn của Finance, Data hoặc IT.

### 14.2. Điều kiện trước khi yêu cầu xác nhận

- Phạm vi và cut-off được chốt.
- Hai phía đã được lấy từ nguồn có thẩm quyền.
- Mapping, UOM, currency, sign và status được chuẩn hóa.
- Count, quantity, value và balance đã đối chiếu.
- Record-level matching hoàn tất cho dữ liệu trọng yếu.
- Không còn variance Critical/High chưa xử lý hoặc chấp nhận đúng thẩm quyền.
- Pending/late/offline transaction có danh sách và owner.
- Interface, batch và downstream đã được kiểm tra.
- Correction/replay có bằng chứng và không tạo duplicate.
- Người dùng có thể thực hiện giao dịch kiểm chứng theo quy trình.

### 14.3. Nội dung xác nhận

Biên bản người dùng nên ghi:

- Phạm vi và thời điểm dữ liệu.
- Các chỉ tiêu đã đối chiếu.
- Variance còn lại và lý do.
- Giao dịch pending/ngoại tuyến.
- Quy trình được phép mở lại.
- Giới hạn hoặc workaround còn hiệu lực.
- Người xác nhận, chức danh, ngày giờ.
- Điều kiện phải dừng hoặc escalation nếu phát hiện lỗi mới.

Không dùng câu “hệ thống đã ổn” làm nội dung duy nhất. Cần xác định người dùng đã kiểm tra loại giao dịch nào, dữ liệu nào và phạm vi nào.

### 14.4. Go/No-Go phục hồi

Có thể phân loại:

- **Accept recovery:** dữ liệu và dịch vụ đạt điều kiện, người dùng xác nhận.
- **Conditional acceptance:** chỉ áp dụng khi ngoại lệ được phép, có kiểm soát bù, owner, hạn và approver.
- **Hold:** chưa đủ bằng chứng hoặc còn variance cần điều tra.
- **Rollback/restore again:** dữ liệu hoặc dịch vụ không đạt, cần khôi phục lại theo phương án được duyệt.

Không dùng conditional acceptance để bỏ qua sai lệch trọng yếu về số dư, thanh toán, tồn kho hoặc khóa đối tượng.

## 15. Quy trình đối chiếu hai phía đầu-cuối

### 15.1. Các bước thực hiện

1. Mở incident/recovery record và chỉ định reconciliation owner.
2. Xác định hệ thống/nguồn tham chiếu và phía phục hồi.
3. Chốt scope, business date, cut-off, timezone và snapshot.
4. Freeze/kiểm soát giao dịch trong phạm vi nếu cần.
5. Extract dữ liệu hai phía, giữ nguyên bản gốc.
6. Chuẩn hóa key, mapping, UOM, currency, sign và status.
7. So sánh count, quantity, value và balance.
8. Drill-down theo dimensions và record-level.
9. Phân loại variance và xác định giao dịch pending/late/offline.
10. Giao owner phân tích và phê duyệt correction.
11. Thực hiện correction/replay/reversal theo quy trình.
12. Chạy lại đối chiếu sau xử lý.
13. Kiểm tra downstream, interface, batch và báo cáo.
14. Thu thập xác nhận của data/process/finance/IT owner.
15. Yêu cầu business user xác nhận phục hồi trong phạm vi được phép.
16. Theo dõi sau mở lại và đóng incident khi đủ bằng chứng.

### 15.2. Sơ đồ luồng đối chiếu

~~~~mermaid
flowchart TD
    A[Incident hoặc recovery hoàn tất kỹ thuật] --> B[Chỉ định reconciliation owner]
    B --> C[Chốt scope, cut-off và snapshot]
    C --> D[Extract hai phía]
    D --> E[Chuẩn hóa key, UOM, currency, status]
    E --> F[So count, quantity, value và balance]
    F --> G[Record-level matching]
    G --> H{Có variance trọng yếu?}
    H -- Có --> I[Phân loại, gán owner và phê duyệt correction]
    I --> J[Correction / reversal / replay có kiểm soát]
    J --> D
    H -- Không --> K[Kiểm tra downstream và giao dịch thử]
    K --> L[Data / Finance / Process / IT sign-off]
    L --> M{Đủ điều kiện?}
    M -- Không --> N[Hold và escalation]
    M -- Có --> O[Business user xác nhận phục hồi]
    O --> P[Monitoring sau mở lại]
~~~~

### 15.3. Phân tách kiểm tra trước và sau mở lại

Trước khi mở lại, tập trung dữ liệu snapshot, record trọng yếu, quyền và giao dịch kiểm chứng. Sau khi mở lại, theo dõi giao dịch mới, queue, batch, variance phát sinh và giao dịch offline được nhập lại. Không gộp số liệu mới vào biên bản snapshot cũ.

## 16. Ví dụ tổng hợp: phục hồi tồn kho và công nợ

### 16.1. Bối cảnh

Sau sự cố middleware, một số message WMS bị giữ trong queue. ERP được restore từ backup, sau đó đội tích hợp xử lý backlog. Đồng thời Finance yêu cầu kiểm tra AR vì một số chứng từ có thể đã commit trước khi ACK bị mất.

Hai phía đối chiếu:

- Phía tham chiếu: WMS receipt/issue ledger và báo cáo AR đã xác nhận tại cut-off.
- Phía phục hồi: ERP inventory và AR subledger sau restore/replay.

### 16.2. Tồn kho

Phía tham chiếu cho material M-100 tại plant P1/storage location S01:

- Opening: 1.000 EA.
- Receipt: 200 EA.
- Issue: 150 EA.
- Adjustment được duyệt: -5 EA.
- Expected closing: 1.045 EA.

ERP phục hồi ghi 1.040 EA. Chênh lệch là -5 EA. Tra event log thấy receipt 20 EA đã được ERP commit nhưng WMS không nhận ACK; đồng thời một issue 15 EA chưa được gửi lại. Vì vậy không thể replay toàn bộ backlog. Phải phân loại event theo business key và trạng thái target:

- Receipt 20 EA: đã commit, không tạo material document lần nữa.
- Issue 15 EA: chưa commit, chỉ replay sau khi xác nhận idempotency và approval.

Sau khi replay đúng issue 15 EA và kiểm tra movement, tồn kho phải được tính lại theo toàn bộ ledger; nếu vẫn lệch, tiếp tục điều tra adjustment, UOM và stock type. Không dùng journal hoặc adjustment tùy tiện để ép quantity về 1.045 EA.

### 16.3. Công nợ

Phía tham chiếu có AR:

- Customer C-01: 80 triệu VND.
- Customer C-02: 50 triệu VND.
- Tổng: 130 triệu VND.

Phía ERP phục hồi:

- Customer C-01: 50 triệu VND.
- Customer C-02: 80 triệu VND.
- Tổng: 130 triệu VND.

Tổng AR bằng nhau nhưng 30 triệu đồng bị gán sai khách hàng. Cần đối chiếu invoice ID, customer ID, due date và clearing status; correction phải được Finance/Data owner phê duyệt. Sau correction, đối chiếu lại AR subledger và GL control account.

### 16.4. Điều kiện xác nhận

Chỉ yêu cầu người dùng kho và Finance ký khi:

- Quantity theo material/plant/location/batch/UOM khớp.
- Giá trị tồn kho và inventory-to-GL reconciliation đạt.
- AR theo customer/invoice/due date khớp.
- Không có duplicate receipt hoặc payment.
- Pending/late message có owner và trạng thái.
- Batch và interface đã xử lý backlog đúng.
- Giao dịch kiểm chứng sau mở lại thành công.

## 17. KPI và theo dõi sau phục hồi

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| Count match rate | Record khớp / record trong phạm vi. | Độ đầy đủ theo số lượng. |
| Quantity variance | Chênh lệch quantity theo UOM/dimension. | Độ đúng tồn kho/vận hành. |
| Value variance | Chênh lệch amount theo currency/account. | Độ đúng giá trị. |
| Balance variance | Chênh lệch số dư theo account/partner/period. | Độ đúng số dư. |
| Key match rate | Record có source-target key đúng / tổng record. | Chất lượng mapping. |
| Duplicate count | Số record/giao dịch bị ghi trùng. | Rủi ro replay. |
| Pending aging | Tuổi giao dịch pending. | Backlog chưa hoàn tất. |
| Reconciliation closure time | Thời gian từ mở đến đóng variance. | Tốc độ xử lý chênh lệch. |
| Post-recovery incident rate | Incident tái diễn sau xác nhận. | Độ bền vững phục hồi. |
| User confirmation coverage | Phạm vi có business sign-off / phạm vi cần ký. | Độ bao phủ nghiệm thu. |

Dashboard cần drill-down theo company, plant, warehouse, account, partner, currency, document type và recovery run ID. Tỷ lệ match tổng thể không được che giấu một nhóm dữ liệu trọng yếu chưa khớp.

## 18. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ so tổng số dư | Sai khách hàng/tài khoản có thể triệt tiêu nhau. | Đối chiếu dimension và record-level. |
| Không chốt cut-off | Giao dịch sau snapshot bị tính nhầm. | Snapshot ID, business date và timezone. |
| Coi Received là Posted | Replay có thể tạo giao dịch trùng. | Tra target document và commit status. |
| Cộng quantity khác UOM | Tổng số lượng vô nghĩa. | Chuẩn hóa UOM và conversion factor. |
| Cộng tiền khác currency | Sai tổng giá trị. | Đối chiếu currency riêng và FX policy. |
| Không xét trạng thái pending | Kết luận thiếu hoặc thừa record. | Báo cáo riêng pending/rejected/completed. |
| Dùng tolerance chung | Che giấu sai lệch trọng yếu. | Tolerance theo loại dữ liệu và owner. |
| Ghi journal để ép cân | Che nguyên nhân mapping/missing data. | Correction theo source key và audit trail. |
| Replay toàn bộ queue | Tạo duplicate hoặc posting kép. | Idempotency và kiểm tra trạng thái trước replay. |
| Người dùng ký khi chưa có evidence | Rủi ro chuyển sang vận hành. | Readiness gate và sign-off theo vai trò. |
| Không theo dõi sau mở lại | Lỗi có thể tái diễn ở giao dịch mới. | Monitoring qua chu kỳ nghiệp vụ phù hợp. |

## 19. Checklist trước khi người dùng xác nhận phục hồi

### 19.1. Phạm vi và dữ liệu nguồn

- [ ] Có incident/recovery ID và owner.
- [ ] Phạm vi module, pháp nhân, thời gian và đối tượng đã chốt.
- [ ] Snapshot/source report có ID, thời điểm và timezone.
- [ ] Cut-off và giao dịch sau cut-off được phân loại riêng.
- [ ] Nguồn tham chiếu được data/process owner xác nhận.

### 19.2. Chuẩn hóa và đối chiếu

- [ ] Business key và mapping đã kiểm tra.
- [ ] UOM, currency, sign và status được chuẩn hóa.
- [ ] Count, quantity, value và balance đã đối chiếu.
- [ ] Có control totals và record-level matching.
- [ ] Đã drill-down theo dimensions trọng yếu.
- [ ] Pending, rejected, duplicate và late transaction có danh sách riêng.
- [ ] Opening + movements = closing được xác nhận khi áp dụng.
- [ ] Subledger/control account và GL được đối chiếu.

### 19.3. Chênh lệch và xử lý

- [ ] Mỗi variance có ID, loại, amount/quantity và owner.
- [ ] Nguyên nhân được xác định hoặc ghi Unknown.
- [ ] Correction/reversal/replay có phê duyệt.
- [ ] Không có thao tác ngoài quy trình hoặc sửa trực tiếp trái phép.
- [ ] Đã đối chiếu lại sau correction.
- [ ] Không còn variance Critical/High chưa được xử lý/chấp nhận đúng cấp.

### 19.4. Xác nhận nghiệp vụ và mở lại

- [ ] Interface, batch và downstream hoạt động đúng.
- [ ] Giao dịch kiểm chứng thành công.
- [ ] Data/Finance/Warehouse/Process owner ký phần trách nhiệm.
- [ ] Người dùng hiểu phạm vi, giới hạn và workaround còn lại.
- [ ] Có kế hoạch monitoring sau mở lại.
- [ ] Biên bản xác nhận có thời điểm, người ký và evidence reference.

## 20. Bài tập áp dụng

Sau khi restore ERP và mở lại một phần interface, đội hỗ trợ phải đối chiếu WMS và ERP trước khi kho xác nhận phục hồi. Snapshot tham chiếu được chốt lúc 18:00 theo giờ Việt Nam.

**Tồn kho material M-200 tại plant P2/storage location S02:**

- Opening: 500 EA.
- Receipt R-101: 120 EA.
- Issue I-201: 80 EA.
- Adjustment A-301 được duyệt: -10 EA.
- Đơn giá tham chiếu: 25.000 VND/EA.

Phía ERP phục hồi ghi 530 EA. Trong interface log:

- R-101 có technical ACK nhưng chưa tìm thấy business document ID.
- I-201 có ERP material document và business ACK.
- A-301 đã được post và có approval reference.
- Một event R-101 được gửi lại sau khi consumer restart.
- Có thêm receipt R-102 phát sinh lúc 18:20, sau snapshot.

**Công nợ phải thu:**

| Khách hàng | Invoice | Snapshot tham chiếu |
|---|---|---:|
| C-10 | INV-10 | 60 triệu VND, chưa đến hạn |
| C-20 | INV-20 | 40 triệu VND, quá hạn |
| Tổng |  | 100 triệu VND |

ERP phục hồi ghi C-10 là 40 triệu và C-20 là 60 triệu; tổng AR vẫn 100 triệu. GL control account AR cũng đang có số dư 100 triệu.

Hãy trả lời:

1. Tính tồn kho cuối kỳ tham chiếu của M-200 và variance so với ERP phục hồi.
2. Tính giá trị tồn kho tham chiếu và variance theo đơn giá đã cho.
3. Vì sao không được replay R-101 chỉ dựa trên technical ACK hoặc việc chưa tìm thấy business document ID ở một màn hình?
4. Cần kiểm tra gì trước khi xử lý event R-101 được gửi lại?
5. R-102 lúc 18:20 được phân loại thế nào khi đối chiếu snapshot 18:00?
6. Vì sao tổng AR và GL control account bằng 100 triệu vẫn chưa đủ để xác nhận công nợ đúng?
7. Tính variance theo từng khách hàng và đề xuất bước correction.
8. Nêu các bằng chứng và chữ ký cần có trước khi kho/Finance xác nhận phục hồi.

## 21. Gợi ý tự đối chiếu

1. Tồn cuối kỳ tham chiếu = 500 + 120 − 80 − 10 = **530 EA**. ERP phục hồi ghi 530 EA nên variance tổng quantity = 0 EA.
2. Giá trị tham chiếu theo đơn giá minh họa = 530 × 25.000 = **13.250.000 VND**. Nếu ERP cũng định giá theo cùng đơn giá và cùng valuation rule, variance value = 0. Cần xác nhận valuation method, price date và inventory-to-GL; quantity khớp không tự chứng minh giá trị thực tế khớp.
3. Technical ACK chỉ xác nhận kênh nhận message; không xác nhận ERP đã commit nghiệp vụ. Việc không tìm thấy document ID trên một màn hình chưa chứng minh chưa commit. Cần tra theo event ID, business key, PO/line, material document, log và trạng thái transaction trước khi quyết định replay.
4. Kiểm tra R-101 có target material document hay không, consumer đã commit chưa, business key có tồn tại ở ERP không, event gửi lại có cùng ID không, dedup/idempotency đang hoạt động thế nào và có reversal/correction nào liên quan không. Chỉ replay khi xác nhận chưa có hiệu ứng nghiệp vụ và được owner phê duyệt.
5. R-102 phát sinh 18:20 nằm ngoài snapshot 18:00. Ghi vào danh sách giao dịch sau cut-off, không cộng vào số liệu tham chiếu; xử lý đúng một lần sau khi hệ thống mở theo quy tắc được duyệt.
6. C-10 và C-20 có thể bị hoán đổi số dư nhưng tổng vẫn 100; GL control account tổng vẫn cân. Cần đối chiếu invoice ID, customer ID, due date, clearing status và AR subledger theo khách hàng.
7. C-10: target 40 − reference 60 = **-20 triệu VND**. C-20: target 60 − reference 40 = **+20 triệu VND**. Tổng variance = 0 nhưng phân bổ sai. Finance/Data owner xác minh mapping/invoice, phê duyệt correction, rồi đối chiếu lại từng invoice và GL control account.
8. Cần snapshot ID/cut-off; extract hai phía; event log R-101/R-102; material document; movement/quantity/UOM/value; AR invoice/customer/due date; GL reconciliation; variance register; correction approval; post-correction matching; xác nhận Warehouse, Finance, Data/Process owner và người dùng theo phạm vi.

**Điểm cần ghi nhớ:** Trước khi người dùng xác nhận phục hồi, phải chứng minh hai phía cùng phạm vi và thời điểm, cùng khóa và quy tắc chuẩn hóa; count, quantity, value và balance đều được kiểm tra; chênh lệch được phân loại, xử lý và đối chiếu lại. Tổng bằng nhau không bảo đảm record đúng. Chỉ sau khi owner nghiệp vụ, dữ liệu, tài chính và vận hành xác nhận bằng chứng, người dùng mới nên tiếp tục giao dịch trong phạm vi được mở lại.
