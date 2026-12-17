# Khoản ứng trước, đặt cọc và giao dịch treo cần tiếp tục xử lý

## 1. Vì sao phải quản lý riêng các khoản ứng trước, đặt cọc và giao dịch treo?

Khi chuyển từ ERP cũ sang ERP mới, doanh nghiệp không chỉ chuyển số dư tài khoản tổng hợp. Nhiều khoản tiền đã thu hoặc đã chi nhưng chưa được tất toán với hóa đơn, hàng hóa, dịch vụ, hợp đồng hoặc nghĩa vụ tương ứng. Ví dụ: doanh nghiệp trả trước 30% cho nhà cung cấp nhưng chưa nhận hàng; khách hàng chuyển tiền đặt cọc nhưng đơn hàng chưa giao; nhà thầu đã hoàn thành một phần công việc nhưng doanh nghiệp còn giữ lại 5% bảo hành; khoản chuyển khoản đang đi đường; hàng đã nhận nhưng hóa đơn chưa đến; tiền đã thu nhưng chưa xác định được khách hàng hoặc hóa đơn.

Những khoản này thường nằm ở tài khoản ứng trước, đặt cọc, phải thu/phải trả, tài khoản tạm giữ, GR/IR, tiền đang chuyển hoặc các tài khoản kiểm soát khác. Nếu chỉ nạp số dư tổng hợp mà không giữ đối tượng, hợp đồng, hóa đơn, tuổi nợ và trạng thái xử lý, người dùng ERP mới sẽ không biết phải thu hồi, bù trừ, hoàn trả hay đối chiếu khoản tiền đó như thế nào. Nguy cơ thường gặp là ghi nhận trùng, bù trừ sai đối tác, mất tiền đặt cọc, thanh toán lần hai hoặc để khoản treo tồn tại vô thời hạn.

Trong module **ERP_IMPLEMENTATION**, bài học này tập trung vào việc nhận diện, quản lý và chuyển các khoản ứng trước, đặt cọc và giao dịch chưa hoàn tất qua thời điểm cutover. Đây là phần kết nối giữa kế toán, mua hàng, bán hàng, ngân quỹ, kho, quản lý dự án, hợp đồng, migration và đối soát sau go-live.

Sau bài học, người học có thể:

1. Phân biệt ứng trước, đặt cọc, ký quỹ, tiền bảo đảm, giữ lại thanh toán, thanh toán chưa phân bổ và giao dịch đang treo.
2. Xác định bản chất kế toán, đối tượng công nợ, tài khoản và chứng từ liên quan của từng khoản.
3. Xây dựng danh mục open items có số dư, tuổi khoản, tiền tệ, đối tác, hợp đồng và điều kiện tất toán.
4. Phân biệt khoản đã thanh toán, khoản còn cam kết, khoản đang đi đường và khoản chưa đủ chứng từ.
5. Thiết kế cách chuyển khoản mở sang ERP mới mà không ghi nhận trùng số dư hoặc mất liên kết.
6. Đối soát số dư GL với subledger, ngân hàng, hợp đồng, PO/SO, GR/IR và chứng từ.
7. Thiết lập quy trình tiếp tục xử lý, theo dõi tuổi khoản, cảnh báo và đóng khoản sau go-live.

**Đầu ra cần có** là danh mục khoản ứng trước/đặt cọc/giao dịch treo, phân loại kế toán và nghiệp vụ, bảng đối chiếu từng khoản, bằng chứng, mapping tài khoản và đối tượng, phương án migration, báo cáo aging, kịch bản SIT/UAT và biên bản xác nhận số dư mở.

> Các doanh nghiệp, tỷ lệ, số tiền và bút toán trong bài là giả định học tập. Tài khoản kế toán, cách trình bày, thuế, điều kiện hoàn trả và thời hạn xử lý phải được Finance, Legal/Tax và chủ hợp đồng xác nhận theo chính sách và quy định áp dụng. Ví dụ bút toán chỉ minh họa logic, không thay thế chính sách kế toán của doanh nghiệp.

## 2. Phân biệt các khái niệm

Các khoản có dòng tiền giống nhau nhưng bản chất khác nhau. Không nên gom tất cả vào một tài khoản “tạm ứng” hoặc “đặt cọc” chỉ để thuận tiện migration.

| Khái niệm | Bản chất | Ví dụ | Câu hỏi khi chuyển ERP |
|---|---|---|---|
| **Ứng trước cho nhà cung cấp (supplier advance/prepayment)** | Tiền đã trả trước khi nhận đủ hàng/dịch vụ hoặc hóa đơn cuối cùng | Trả trước 30% theo PO | Còn phải nhận hàng/dịch vụ hoặc khấu trừ vào invoice bao nhiêu? |
| **Ứng trước từ khách hàng (customer advance)** | Tiền đã thu trước khi hoàn tất nghĩa vụ giao hàng/dịch vụ | Khách đặt cọc trước khi sản xuất | Còn nghĩa vụ giao/hoàn tiền và phân bổ vào invoice nào? |
| **Đặt cọc (deposit)** | Khoản tiền bảo đảm thực hiện hợp đồng hoặc giữ chỗ; có điều kiện hoàn trả/khấu trừ | Đặt cọc thuê mặt bằng | Khi nào hoàn lại, bị khấu trừ hay chuyển thành thanh toán? |
| **Ký quỹ/tiền bảo đảm (security deposit)** | Tiền bị giữ hoặc nộp để bảo đảm nghĩa vụ | Ký quỹ thuê thiết bị | Ai giữ tiền, điều kiện giải tỏa và bằng chứng? |
| **Giữ lại thanh toán (retention/retainage)** | Một phần giá trị hợp đồng/invoice chưa trả cho đến khi đạt điều kiện | Giữ 5% đến hết bảo hành | Khi nào đến hạn, điều kiện nghiệm thu và số tiền còn giữ? |
| **Thanh toán chưa phân bổ (unapplied receipt/payment)** | Dòng tiền đã thu/chi nhưng chưa gắn với hóa đơn hoặc đối tượng cụ thể | Tiền khách chuyển thiếu nội dung | Ai xác minh và cách phân bổ/hoàn trả? |
| **Tiền đang chuyển (cash in transit)** | Lệnh chuyển đã ghi nhận ở một đầu nhưng chưa xác nhận ở đầu kia | Chuyển giữa hai tài khoản ngân hàng | Đã được ngân hàng ghi có/chưa, có giao dịch trùng không? |
| **GR/IR hoặc hàng nhận chưa hóa đơn** | Hàng đã nhận nhưng hóa đơn chưa ghi nhận, hoặc có hóa đơn chưa nhận hàng | Nhận 100 đơn vị, invoice chưa đến | Phần nào còn phải nhận hóa đơn/nhận hàng và đối chiếu ra sao? |
| **Khoản tạm giữ/suspense** | Số tiền hoặc bút toán chưa xác định đúng đối tượng/tài khoản | Khoản thu không rõ người gửi | Owner, hạn xử lý và cách phân loại cuối cùng? |
| **Khoản phải thu/phải trả đang tranh chấp** | Có số dư nhưng chưa thể thu/chi hoặc tất toán do khiếu nại/đối chiếu | Nhà cung cấp tranh chấp số lượng | Số dư nào được xác nhận, số nào bị hold và ai xử lý? |
| **Bảo lãnh (guarantee)** | Cam kết của ngân hàng/bên bảo lãnh để bảo đảm nghĩa vụ; không nhất thiết là tiền đã chuyển | Bảo lãnh thực hiện hợp đồng | Giá trị, người thụ hưởng, ngày hết hạn và điều kiện gọi bảo lãnh? |

### 2.1. Ứng trước không đồng nghĩa chi phí

Tiền trả trước cho nhà cung cấp thường được theo dõi như một tài sản/ khoản phải thu hoặc khoản ứng trước cho đến khi hàng/dịch vụ được nhận và ghi nhận theo chính sách. Không ghi ngay toàn bộ vào chi phí chỉ vì đã thanh toán. Tương tự, tiền khách hàng trả trước thường tạo nghĩa vụ hợp đồng/ khoản phải trả hoặc số dư khách hàng theo chính sách, không mặc nhiên là doanh thu đã thực hiện.

### 2.2. Đặt cọc không phải lúc nào cũng là ứng trước

Đặt cọc có thể được hoàn lại, bị khấu trừ khi vi phạm hoặc chuyển thành thanh toán theo điều khoản. Ứng trước thường được dự kiến khấu trừ vào giá trị hàng/dịch vụ. Cần đọc hợp đồng để xác định bản chất, đối tượng, điều kiện và thời điểm ghi nhận.

### 2.3. Bảo lãnh không đồng nghĩa tiền đặt cọc

Bảo lãnh ngân hàng là cam kết thanh toán nếu điều kiện gọi bảo lãnh được đáp ứng; doanh nghiệp có thể chưa chuyển tiền. Một khoản ký quỹ để phát hành bảo lãnh lại là dòng tiền riêng. ERP cần phân biệt cam kết bảo lãnh, tiền ký quỹ, phí bảo lãnh và nghĩa vụ tiềm tàng theo chính sách.

### 2.4. Giao dịch treo không có nghĩa giao dịch sai

Một khoản treo có thể đang chờ chứng từ hợp lệ, đối chiếu ngân hàng, nghiệm thu hoặc phân bổ. Vấn đề là khoản đó phải có owner, lý do, tuổi khoản, thời hạn và bước xử lý. Khoản treo không có người chịu trách nhiệm hoặc không có kế hoạch đóng mới là rủi ro kiểm soát.

## 3. Nhóm khoản ứng trước và đặt cọc thường gặp

### 3.1. Ứng trước nhà cung cấp

Các tình huống:

- Trả trước theo tỷ lệ hợp đồng/PO.
- Thanh toán trước để nhà cung cấp mua nguyên vật liệu.
- Ứng trước cho dịch vụ theo milestone.
- Đặt hàng nhập khẩu và chuyển tiền trước khi hàng về.
- Trả trước phí thuê, bảo trì hoặc dịch vụ định kỳ.

Thông tin cần quản lý: vendor, legal entity, PO/contract, advance request, invoice/proforma, ngày thanh toán, currency, số tiền gốc, số đã khấu trừ, số còn lại, lịch nhận hàng, điều kiện hoàn tiền, bank reference và owner.

### 3.2. Ứng trước khách hàng

Các tình huống:

- Khách đặt cọc khi ký hợp đồng.
- Khách thanh toán trước khi sản xuất hoặc giao hàng.
- Nhận tiền theo milestone trước khi xuất hóa đơn cuối cùng.
- Nhận tiền nhưng chưa phân bổ được vào customer/invoice.

Thông tin cần quản lý: customer, sales order/contract, legal entity, receipt reference, currency, amount received, amount applied, remaining advance, delivery/billing milestone, refund condition và owner.

### 3.3. Đặt cọc thuê, tiện ích và dịch vụ

Ví dụ: tiền cọc thuê văn phòng, thuê kho, điện/nước, thuê máy móc hoặc dịch vụ viễn thông. Cần lưu bên nhận cọc, địa điểm/tài sản, hợp đồng, ngày bắt đầu/kết thúc, điều kiện hoàn cọc, khoản bị khấu trừ, biên bản bàn giao và ngày dự kiến thu hồi.

### 3.4. Ký quỹ và tiền bảo đảm

Ví dụ: ký quỹ với ngân hàng, cơ quan quản lý, đơn vị vận tải hoặc bên cung cấp dịch vụ. Cần xác định ai giữ tiền, tài khoản/giấy xác nhận, mục đích, hạn mức, điều kiện giải tỏa, ngày đáo hạn, lãi/phí và người theo dõi.

### 3.5. Giữ lại thanh toán theo hợp đồng

Trong xây dựng, triển khai dự án hoặc hợp đồng dịch vụ, bên mua có thể giữ lại một tỷ lệ đến khi nghiệm thu cuối cùng hoặc hết thời gian bảo hành. Phải phân biệt:

- Giá trị invoice đã được xác nhận.
- Giá trị đã thanh toán.
- Retention bị giữ lại.
- Điều kiện release từng phần.
- Khoản phạt/khấu trừ đang tranh chấp.
- Ngày đến hạn và người xác nhận điều kiện.

### 3.6. Khoản tạm ứng nhân viên và chi phí công tác

Ứng tiền cho nhân viên để công tác/mua hàng cần theo dõi theo người nhận, mục đích, ngày ứng, chứng từ quyết toán, số đã quyết toán, số phải hoàn lại hoặc doanh nghiệp phải trả thêm. Không gộp với supplier advance nếu hệ thống cần quy trình và đối tượng công nợ riêng.

## 4. Phân loại theo bản chất kế toán và quy trình

### 4.1. Tài khoản GL và subledger

Một khoản có thể xuất hiện ở:

- Tài khoản GL kiểm soát (control account).
- Subledger nhà cung cấp/khách hàng/nhân viên/tài sản.
- Tài khoản ngân hàng/tiền đang chuyển.
- Tài khoản GR/IR hoặc clearing.
- Tài khoản suspense chưa xác định.
- Hệ thống quản lý hợp đồng/bảo lãnh riêng.

ERP mới cần xác định đâu là nguồn số dư có thẩm quyền. Nếu subledger được tích hợp vào GL, không nạp cùng một số dư hai lần bằng journal tổng hợp và chi tiết open item.

### 4.2. Phân biệt tài sản, nợ phải trả và cam kết

Tùy điều khoản và chuẩn mực áp dụng:

- Supplier advance có thể là tài sản/ khoản ứng trước.
- Refundable deposit thường được theo dõi như khoản phải thu/tài sản.
- Customer advance có thể là nghĩa vụ phải thực hiện hoặc khoản nhận trước.
- Retention receivable có thể là khoản phải thu chưa đến hạn/đang bị giữ.
- Retention payable là phần phải trả chưa được giải ngân.
- Bank guarantee có thể là cam kết/bảo lãnh cần theo dõi ngoài số dư tiền; cash margin/deposit đi kèm là khoản riêng.

Không phân loại chỉ theo tên tài khoản trong legacy. Cần kiểm tra bản chất, điều khoản hợp đồng, quyền hoàn trả, nghĩa vụ còn lại và chính sách kế toán.

### 4.3. Ghi nhận dòng tiền và tất toán

Một khoản có thể đi qua nhiều bước:

1. Phê duyệt yêu cầu ứng/đặt cọc.
2. Ghi nhận khoản phải thu/phải trả hoặc khoản trả trước.
3. Thực hiện thanh toán/thu tiền.
4. Đối chiếu ngân hàng.
5. Nhận hàng/dịch vụ hoặc đạt milestone.
6. Ghi nhận invoice/revenue/expense/asset theo chính sách.
7. Bù trừ khoản ứng trước/đặt cọc.
8. Hoàn trả phần thừa hoặc giải tỏa tiền cọc/retention.
9. Đóng open item và lưu bằng chứng.

ERP cần thể hiện trạng thái từng bước; trạng thái “đã thanh toán” không đồng nghĩa khoản ứng trước đã được khấu trừ vào invoice.

## 5. Mô hình dữ liệu cho khoản ứng trước và open item

### 5.1. Trường dữ liệu tối thiểu

Mỗi khoản nên có một ID ổn định và tối thiểu các nhóm thông tin sau:

| Nhóm | Trường cần quản lý |
|---|---|
| Định danh | Open item ID, source system, source document ID, target document ID |
| Phân loại | Advance/deposit/retention/unapplied/GR-IR/suspense/guarantee… |
| Tổ chức | Legal entity, branch, BU, cost center/project, site/plant nếu liên quan |
| Đối tác | Customer/vendor/employee/bank/beneficiary, partner role |
| Hợp đồng/chứng từ | Contract ID, PO/SO, invoice, receipt/payment, milestone, GR/delivery |
| Tài khoản | GL account, subledger account, clearing account, tax code nếu cần |
| Giá trị | Original amount, currency, functional amount, applied amount, remaining amount |
| Thời gian | Document date, posting date, due date, expected settlement date, cutoff date |
| Trạng thái | Open, partially applied, pending evidence, disputed, on hold, settled, refunded |
| Tuổi khoản | Aging start date, aging bucket, overdue days |
| Tất toán | Application/clearing document, applied amount, clearing date, residual |
| Kiểm soát | Owner, approver, reason, evidence, hold flag, last review date |
| Migration | Source ID, mapping version, extract batch, load batch, reconciliation status |

Không phải mọi loại khoản đều cần cùng trường. Ví dụ bank guarantee cần beneficiary, guarantee number, issuer, expiry date và claim condition; không có open invoice để khấu trừ. Thiết kế theo loại đối tượng nhưng dùng các trường chung để báo cáo tổng hợp.

### 5.2. Một khoản có nhiều lần thanh toán và tất toán

Không nên chỉ lưu một trường amount và ghi đè khi bù trừ. Cần giữ lịch sử:

- Giá trị gốc được phê duyệt.
- Mỗi lần chi/thu thực tế và bank reference.
- Mỗi lần áp dụng vào invoice/milestone.
- Mỗi lần hoàn tiền hoặc điều chỉnh.
- Số dư còn lại sau từng sự kiện.

Ví dụ ứng trước nhà cung cấp 100 triệu, khấu trừ 60 triệu vào invoice đầu tiên và 25 triệu vào invoice thứ hai. Còn lại 15 triệu. Cross-reference phải cho phép truy lại từng lần clearing, không chỉ thấy số dư 15 triệu hiện tại.

### 5.3. Quan hệ giữa open item và chứng từ

Một advance/deposit có thể liên kết với:

- Một hợp đồng và nhiều PO/invoice.
- Một customer/vendor và nhiều lần receipt/payment.
- Nhiều milestone hoặc lần nghiệm thu.
- Nhiều invoice khi được phép phân bổ.
- Một chứng từ hoàn tiền hoặc điều chỉnh.

Do đó, mô hình quan hệ có thể là một open item với nhiều application records. Cần xác định giới hạn: khoản ứng trước được áp dụng cho một pháp nhân, một vendor/customer, một hợp đồng hoặc nhiều chứng từ nào theo policy. Không cho phép bù trừ chéo pháp nhân chỉ vì cùng đối tác thương mại.

### 5.4. Trạng thái và transition

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Draft/Pending approval | Chưa được duyệt hoặc chưa phát sinh dòng tiền | Duyệt hoặc từ chối |
| Paid/Received – unapplied | Dòng tiền đã xảy ra nhưng chưa bù trừ | Đối chiếu và phân bổ |
| Open | Còn toàn bộ giá trị cần theo dõi | Chờ chứng từ/milestone |
| Partially applied | Đã bù trừ một phần | Theo dõi residual |
| Pending evidence | Chờ hóa đơn, biên bản, bank confirmation hoặc hợp đồng | Bổ sung bằng chứng |
| Disputed | Có tranh chấp | Hold và xử lý theo owner |
| On hold | Tạm dừng thanh toán/hoàn trả/bù trừ | Gỡ hold theo thẩm quyền |
| Due for settlement | Đã đến điều kiện/ngày xử lý | Thu hồi, thanh toán hoặc giải tỏa |
| Refunded/Released | Đã hoàn tiền hoặc giải tỏa | Đối soát và đóng |
| Settled/Closed | Không còn số dư và nghĩa vụ mở | Lưu hồ sơ |

Trạng thái phải phản ánh nghiệp vụ thật. Ví dụ “invoice received” không có nghĩa đã bù trừ advance; “bank payment sent” không có nghĩa ngân hàng đã xác nhận tiền đi.

## 6. Aging và theo dõi trách nhiệm xử lý

### 6.1. Vì sao cần aging riêng?

Ứng trước và đặt cọc có thể nằm trên sổ lâu mà không xuất hiện như công nợ quá hạn thông thường. Một supplier advance tồn tại 18 tháng có thể do hợp đồng bị hủy, hàng không giao hoặc người phụ trách đã rời công ty. Aging giúp xác định khoản cần thu hồi, bù trừ, gia hạn hoặc xử lý tổn thất.

### 6.2. Ngày bắt đầu tính tuổi khoản

Tùy loại khoản, aging date có thể là:

- Ngày chuyển tiền/nhận tiền.
- Ngày ghi nhận advance/deposit.
- Ngày đến hạn giao hàng hoặc nghiệm thu.
- Ngày hết hạn hợp đồng hoặc bảo lãnh.
- Ngày khoản phải thu/phải trả trở thành quá hạn.

Phải lưu cả document date, posting date và due/expected settlement date. Không dùng một ngày cho mọi loại open item.

### 6.3. Ví dụ aging bucket

| Nhóm tuổi | Cách hiểu | Hành động gợi ý |
|---|---|---|
| 0–30 ngày | Mới phát sinh/đang trong chu kỳ | Theo dõi tiến độ hợp đồng |
| 31–60 ngày | Có thể cần nhắc chứng từ hoặc milestone | Owner cập nhật tình trạng |
| 61–90 ngày | Có nguy cơ chậm tất toán | Rà soát với Procurement/Sales/Project |
| 91–180 ngày | Khoản tồn đọng đáng chú ý | Escalate Finance và chủ hợp đồng |
| Trên 180 ngày | Rủi ro thu hồi/hoàn trả/ghi nhận cao hơn | Đánh giá impairment/provision theo policy, legal review |

Các bucket là ví dụ vận hành, không phải quy định kế toán. Doanh nghiệp có thể đặt ngưỡng khác theo domain, hợp đồng và chu kỳ hoạt động.

### 6.4. Báo cáo aging phải có owner và lý do

Một báo cáo hữu ích không chỉ liệt kê số dư. Mỗi dòng nên có:

- Open item ID, đối tác, pháp nhân, hợp đồng/PO/SO.
- Giá trị gốc, đã áp dụng, còn lại và currency.
- Ngày phát sinh, due date, expected settlement.
- Số ngày tuổi và aging bucket.
- Trạng thái, lý do chưa tất toán, bước tiếp theo.
- Owner, ngày cập nhật gần nhất và escalation level.

### 6.5. Escalation theo loại khoản

- Supplier advance quá hạn giao hàng: Procurement và contract owner làm rõ tiến độ/thu hồi.
- Customer advance chưa giao hàng: Sales/Operations xác nhận lịch thực hiện hoặc hoàn tiền.
- Deposit sắp đến hạn hợp đồng: Admin/Legal chuẩn bị biên bản và yêu cầu hoàn cọc.
- Retention đến hạn: Project/Quality xác nhận nghiệm thu/bảo hành.
- Unapplied cash lâu ngày: Treasury/AR xác minh người chuyển và invoice.
- Guarantee sắp hết hạn: Treasury/Legal quyết định gia hạn, giải tỏa hoặc gọi bảo lãnh.

## 7. Ví dụ hạch toán và tất toán khoản ứng trước

Các ví dụ dưới đây chỉ minh họa logic debit/credit với tài khoản tổng quát. Tên tài khoản, thuế, thời điểm ghi nhận và cách xử lý chênh lệch phụ thuộc chính sách kế toán, loại hợp đồng và quy định áp dụng.

### 7.1. Ứng trước nhà cung cấp

Doanh nghiệp chuyển trước 30% giá trị hợp đồng là 300 triệu VND. Khi thanh toán, ví dụ logic:

| Nợ | Có | Giá trị |
|---|---|---:|
| Supplier advances/prepayments | Bank | 300.000.000 |

Sau đó nhà cung cấp giao hàng và xuất hóa đơn đủ điều kiện ghi nhận 1 tỷ VND. Doanh nghiệp ghi nhận hàng/công nợ theo quy trình; phần advance 300 triệu được bù trừ, phần còn phải trả là 700 triệu:

| Nợ | Có | Giá trị |
|---|---|---:|
| Inventory/expense/asset (theo bản chất) | AP vendor | 1.000.000.000 |
| AP vendor | Supplier advances | 300.000.000 |

Phần AP còn lại 700 triệu được thanh toán theo điều khoản. Trong ERP, việc clearing thường dùng advance request/payment và invoice application; không nhất thiết tạo journal thủ công như bảng minh họa. Cần kiểm tra thuế đầu vào và thời điểm ghi nhận theo chính sách riêng.

### 7.2. Ứng trước khách hàng

Khách hàng chuyển trước 200 triệu cho đơn hàng chưa giao. Ví dụ logic khi nhận tiền:

| Nợ | Có | Giá trị |
|---|---|---:|
| Bank | Customer advances/contract liability | 200.000.000 |

Khi nghĩa vụ giao hàng được thực hiện và invoice 500 triệu được ghi nhận theo policy, khoản nhận trước được áp dụng 200 triệu, còn khách hàng phải thanh toán 300 triệu:

| Nợ | Có | Giá trị |
|---|---|---:|
| Customer advances/contract liability | AR customer | 200.000.000 |

Phần doanh thu/thuế được ghi nhận theo chứng từ và thời điểm phù hợp. Không ghi nhận toàn bộ 200 triệu là doanh thu chỉ vì đã nhận tiền.

### 7.3. Đặt cọc thuê mặt bằng có hoàn trả

Doanh nghiệp đặt cọc 120 triệu theo hợp đồng thuê. Ví dụ logic:

| Nợ | Có | Giá trị |
|---|---|---:|
| Refundable rental deposit | Bank | 120.000.000 |

Khi kết thúc hợp đồng, bên cho thuê hoàn 110 triệu và khấu trừ 10 triệu theo biên bản được duyệt:

| Nợ | Có | Giá trị |
|---|---|---:|
| Bank | Refundable rental deposit | 110.000.000 |
| Expense/claim/other account theo căn cứ | Refundable rental deposit | 10.000.000 |

Phần 10 triệu cần chứng từ và phê duyệt; không tự động ghi chi phí khi không nhận đủ tiền.

### 7.4. Retention phải thu từ khách hàng

Hợp đồng dịch vụ 1 tỷ, khách hàng giữ lại 5% đến khi hết thời hạn bảo hành. Nếu điều kiện ghi nhận khoản phải thu đã đáp ứng theo policy, có thể theo dõi 950 triệu đến hạn thông thường và 50 triệu retention receivable với due date/condition riêng. ERP phải phân biệt số đã lập hóa đơn, số đã thu, số bị giữ và điều kiện release. Khi đủ điều kiện, tạo yêu cầu thu 50 triệu và clearing theo receipt.

### 7.5. Retention phải trả nhà thầu

Doanh nghiệp ghi nhận invoice 1 tỷ, thanh toán 950 triệu và giữ 50 triệu theo hợp đồng. Retention payable vẫn là nghĩa vụ phải trả, nhưng đến hạn theo điều kiện riêng. Theo dõi nhà thầu, hợp đồng, nghiệm thu, bảo hành, expiry và khoản khấu trừ được duyệt. Không để 50 triệu nằm trong AP thông thường mà không có dấu hiệu retention/due date, vì sẽ khó quản lý và có thể thanh toán sai thời điểm.

## 8. Giao dịch treo thường gặp và cách xử lý

### 8.1. Unapplied cash/receipt

Tiền đã vào ngân hàng nhưng chưa biết đối tượng hoặc invoice:

- Giữ trong tài khoản thu chưa phân bổ/clearing theo policy.
- Lưu bank reference, ngày, số tiền, currency, payer name và nội dung chuyển.
- Đối chiếu sao kê, remittance advice và customer statement.
- Không tự phân bổ dựa trên tên gần giống.
- Nếu không xác định được sau thời hạn, escalation và xử lý theo policy; không ghi doanh thu tùy tiện.

### 8.2. Unapplied payment

Tiền đã ra khỏi ngân hàng nhưng chưa gắn đúng AP invoice/vendor:

- Kiểm tra payment batch, beneficiary, bank statement và vendor.
- Xác định lệnh bị từ chối, trả lại hoặc đang pending.
- Ngăn tạo lệnh thanh toán lần hai khi chưa xác định trạng thái.
- Nếu hoàn tiền về, ghi nhận giao dịch return và mở lại nghĩa vụ phù hợp.

### 8.3. Cash in transit

Chuyển tiền giữa hai tài khoản hoặc giữa ngân hàng và sổ có thể có độ trễ. Cần giữ ngày gửi, ngày nhận, bank reference, tài khoản đi/đến, currency, phí và trạng thái. Đối soát hai đầu và đóng khoản khi có bằng chứng ngân hàng; không để vừa còn ở tài khoản nguồn vừa ghi có ở tài khoản đích mà không qua clearing.

### 8.4. GR/IR và hàng nhận chưa có hóa đơn

Khi hàng đã nhận nhưng invoice chưa đến, doanh nghiệp có thể ghi nhận nghĩa vụ tạm tính theo quy trình GR/IR. Khi invoice đến, đối chiếu số lượng/giá trị, clearing phần khớp và xử lý chênh lệch. Trường hợp invoice đến trước hàng, cần theo dõi phần invoice chưa nhận hàng. Migration phải giữ PO/GR/invoice reference và lượng/giá trị còn chênh.

### 8.5. Khoản tạm giữ/suspense

Khoản chưa xác định phải có:

- Mã suspense item.
- Ngày, giá trị, currency, tài khoản và nguồn.
- Lý do chưa xác định.
- Owner chịu trách nhiệm và SLA.
- Bằng chứng điều tra.
- Quyết định phân loại cuối cùng và người duyệt.

Không dùng suspense như nơi lưu số dư không có chủ sở hữu. Báo cáo aging và escalation phải bao phủ các tài khoản này.

### 8.6. Giao dịch tranh chấp hoặc bị hold

Khoản bị khiếu nại, nghi ngờ gian lận, chờ pháp lý hoặc chờ kiểm toán phải giữ số dư và trạng thái hold riêng. Ghi rõ phạm vi hold, lý do, ngày bắt đầu, người ra quyết định, người có quyền gỡ hold và hồ sơ liên quan. Không tự động bù trừ/hoàn trả trong khi hold còn hiệu lực.

## 9. Xác định khoản nào cần chuyển sang ERP mới

### 9.1. Tiêu chí lựa chọn

Một khoản nên được migrate dưới dạng open item khi:

- Còn số dư hoặc nghĩa vụ cần thu hồi, thanh toán, hoàn trả, khấu trừ hay giải tỏa.
- Còn gắn với hợp đồng, PO/SO, invoice, milestone hoặc tài sản đang hoạt động.
- Cần tiếp tục aging, dunning, payment run, clearing hoặc approval trên ERP mới.
- Có thể xác định đối tác, pháp nhân, tài khoản, currency và số dư còn lại.
- Có đủ bằng chứng để người nhận khoản xử lý tiếp.

Khoản đã tất toán, không còn nghĩa vụ vận hành nhưng cần lưu hồ sơ thường phù hợp archive. Khoản chưa xác định đối tượng có thể chuyển vào exception/suspense worklist có owner, hoặc giữ trong legacy read-only trong thời gian ngắn nếu chưa đủ căn cứ. Không đưa một khoản không rõ nguồn vào ERP mới như một open item bình thường.

### 9.2. Phân biệt số dư tổng hợp và chi tiết open item

Ví dụ GL có số dư Nợ tài khoản supplier advances là 500 triệu. Chi tiết có thể gồm:

| Vendor | Advance ID | Giá trị gốc | Đã áp dụng | Còn lại |
|---|---|---:|---:|---:|
| SUP-01 | ADV-001 | 300.000.000 | 200.000.000 | 100.000.000 |
| SUP-02 | ADV-002 | 250.000.000 | 0 | 250.000.000 |
| SUP-03 | ADV-003 | 200.000.000 | 50.000.000 | 150.000.000 |
| **Tổng** | | **750.000.000** | **250.000.000** | **500.000.000** |

ERP mới cần số dư mở 500 triệu theo đúng tài khoản và chi tiết ba khoản còn lại 100/250/150 triệu. Không nạp journal Nợ 500 triệu rồi đồng thời nạp thêm ba open item tạo ra cùng số dư lần nữa. Thiết kế phải xác định open item load có tự sinh posting vào GL hay không.

### 9.3. Chuyển số dư còn lại, không chuyển lại giá trị đã tất toán

Với advance/deposit đã áp dụng một phần, migrate:

- Original amount để tham khảo.
- Applied amount trước cutover và clearing references.
- Remaining open amount tại cutoff.
- Các invoice/contract liên quan.
- Lịch sử ứng dụng cần để tiếp tục tất toán và truy vết.

Không chuyển lại toàn bộ giá trị gốc thành khoản chưa áp dụng, vì điều đó làm tăng open balance và có thể bù trừ lần thứ hai.

### 9.4. Khi nào chỉ cần archive?

Có thể archive khi:

- Khoản đã được hoàn trả/giải tỏa/khấu trừ đầy đủ.
- Không còn nghĩa vụ giao hàng, hoàn tiền hoặc thu hồi.
- Chứng từ không cần dùng trong quy trình ERP mới.
- Hồ sơ vẫn phải tra cứu theo retention hoặc audit.

Nếu khoản đã tất toán nhưng còn warranty claim, tranh chấp hoặc nghĩa vụ hậu mãi, cần giữ hồ sơ và trạng thái liên quan; không chỉ archive PDF mà bỏ mất liên kết.

## 10. Quy trình chuẩn bị migration open items

### 10.1. Lập inventory theo loại khoản

Lập danh sách riêng cho:

- Supplier advances/prepayments.
- Customer advances.
- Refundable deposits và security deposits.
- Retention receivable/payable.
- Employee advances.
- Unapplied receipts/payments.
- Cash in transit.
- GR/IR và invoice/receipt mismatches.
- Suspense và disputed balances.
- Guarantees, letters of credit và các cam kết cần theo dõi.

Mỗi danh sách cần owner và nguồn dữ liệu rõ. Một khoản có thể xuất hiện trong GL, AP/AR, treasury subledger và spreadsheet; cần xác định nguồn chuẩn và cách khử trùng.

### 10.2. Chuẩn hóa và xác minh

Trước khi nạp:

1. Chuẩn hóa đối tác, legal entity, currency và tài khoản.
2. Xác minh contract/PO/SO/invoice/payment reference.
3. Tính lại original, applied và remaining amount.
4. Đối chiếu bank statement và payment confirmation.
5. Xác nhận ngày đến hạn/điều kiện giải tỏa.
6. Xác định disputed/hold và legal hold nếu có.
7. Gán owner và next action.
8. Xử lý duplicate, orphan và số dư âm bất thường.

Không tự động loại bỏ khoản nhỏ hoặc cũ chỉ vì khó tìm chứng từ. Owner phải quyết định cách xử lý và ghi bằng chứng.

### 10.3. Bảng mapping source-to-target

| Trường nguồn | Trường đích | Quy tắc |
|---|---|---|
| Legacy advance ID | External reference/open item ID | Giữ source ID để tra cứu |
| Vendor/customer code | Partner ID | Qua crosswalk đúng namespace/pháp nhân |
| Contract/PO/SO reference | Target contract/order reference | Giữ liên kết hoặc archive reference |
| GL account | Target GL account | Mapping được Finance phê duyệt |
| Original amount | Original amount | Giữ số tiền gốc và currency |
| Applied amount | Historical applied amount | Giữ lịch sử bù trừ trước cutoff |
| Remaining amount | Opening open amount | Tính lại và đối chiếu |
| Due/expected date | Due/settlement date | Giữ ngày và loại ngày |
| Status/hold reason | Target status/hold | Mapping trạng thái theo policy |
| Bank reference | Payment/receipt reference | Giữ reference gốc |
| Evidence link | Document/archive reference | Xác minh mở được |

### 10.4. Xác định nguồn sự thật

Với mỗi khoản, chọn nguồn chuẩn:

- AP/AR subledger cho advance gắn vendor/customer.
- Treasury/bank reconciliation cho tiền đang chuyển và unapplied cash.
- Contract/project system cho deposit, retention và guarantee.
- Inventory/procurement subledger cho GR/IR.
- HR/expense system cho employee advance.
- GL là nguồn kiểm soát số dư tổng hợp, nhưng không nhất thiết chứa đầy đủ chi tiết xử lý.

Nếu hai nguồn không khớp, ghi nhận discrepancy và owner quyết định. Không lấy file spreadsheet mới nhất làm nguồn chuẩn chỉ vì có nhiều cột hơn.

## 11. Xử lý ngoại tệ và chênh lệch tỷ giá

### 11.1. Giữ cả nguyên tệ và đồng tiền chức năng

Với khoản ứng trước/đặt cọc bằng ngoại tệ, cần giữ:

- Original currency và original amount.
- Functional currency amount tại thời điểm ghi nhận theo policy.
- Exchange rate, rate type, rate date và source.
- Số tiền đã áp dụng/hoàn trả bằng nguyên tệ.
- Số dư còn lại bằng nguyên tệ và functional currency.
- Exchange difference đã ghi nhận và quy tắc đánh giá lại.

Không chỉ chuyển số dư quy đổi VND rồi bỏ mất USD/EUR gốc; người dùng sẽ không thể đối chiếu thanh toán hoặc bù trừ đúng currency.

### 11.2. Đánh giá lại tại cutover

Tùy bản chất khoản mục và chính sách kế toán, khoản tiền tệ có thể cần đánh giá lại tại ngày cutover hoặc cuối kỳ. Cần phân biệt:

- Giá trị ghi sổ lịch sử.
- Giá trị đánh giá lại tại cutoff.
- Chênh lệch tỷ giá đã ghi nhận.
- Số tiền thực tế sẽ thanh toán/hoàn trả.

Finance quyết định rate type, ngày tỷ giá, tài khoản chênh lệch và cách đưa opening balance vào ERP mới. Không tự tính theo tỷ giá hiện tại của ngày chạy migration nếu policy quy định ngày khác.

### 11.3. Ví dụ ngoại tệ

Doanh nghiệp VN01 ứng trước nhà cung cấp 10.000 USD. Trước cutover đã áp dụng 4.000 USD vào invoice; còn lại 6.000 USD. Bảng migration cần ghi original 10.000 USD, applied 4.000 USD, remaining 6.000 USD, các clearing references và functional carrying amount đã được Finance xác nhận. Không migrate thành 10.000 USD open advance.

### 11.4. Thanh toán một phần và tỷ giá khác nhau

Nếu advance được trả nhiều đợt hoặc áp dụng vào invoice ở các tỷ giá khác nhau, lưu từng payment/application event. Không tính toàn bộ remaining amount bằng một tỷ giá trung bình tùy ý nếu không có policy. ERP mới phải phân biệt số dư nguyên tệ, giá trị chức năng và realized/unrealized FX treatment theo thiết kế kế toán.

## 12. Cutover và nạp số dư mở

### 12.1. Chốt cutoff

Xác định:

- Ngày và giờ cutoff theo múi giờ của từng pháp nhân.
- Kỳ kế toán cuối cùng ở legacy và kỳ đầu tiên ở ERP mới.
- Các khoản thanh toán/thu tiền đang chờ ngân hàng xác nhận.
- Các invoice/GR/delivery phát sinh sát cutoff.
- Giao dịch đã tạo nhưng chưa post/approve.
- Các khoản ứng trước được trả hoặc áp dụng trong thời gian freeze.

### 12.2. Quy trình nạp

1. Chụp snapshot open items tại cutoff.
2. Nạp master/partner/contract reference cần thiết.
3. Nạp open item detail với source ID, target partner, currency, original/applied/remaining và due date.
4. Nạp số dư GL/opening balance theo chiến lược được duyệt.
5. Xác minh posting/subledger integration để không double count.
6. Nạp hold, disputed status, evidence và owner.
7. Nạp payment/application history cần cho tiếp tục clearing.
8. Chạy reconciliation theo legal entity, account, currency và partner.
9. Chạy smoke test clearing/settlement.
10. Owner ký xác nhận và mở xử lý trên ERP mới.

### 12.3. Giao dịch phát sinh trong freeze window

Các khoản được thanh toán, nhận tiền hoặc bù trừ sau snapshot nhưng trước khi ERP mới mở cần được ghi vào delta list. Khi load delta:

- Gắn đúng source ID và batch.
- Cập nhật remaining amount từ sự kiện thực tế.
- Không load lại bản ghi đã có trong full snapshot mà không xử lý version.
- Đối chiếu bank reference và clearing document.
- Lưu người xác nhận và thời điểm.

### 12.4. Không tạo chứng từ mới để giả lập lịch sử nếu làm sai kỳ

Một số ERP dùng open item conversion hoặc opening balance journal; một số dùng conversion account và migration cockpit. Cần theo thiết kế sản phẩm để đưa số dư vào đúng ngày/kỳ và giữ document reference. Không tạo hóa đơn mới với ngày cutover để thay cho invoice cũ nếu điều đó làm sai thuế, due date, aging hoặc báo cáo.

## 13. Đối soát số dư mở và chi tiết open item

### 13.1. Ba cấp đối soát

**Cấp 1 – GL:** số dư tài khoản ứng trước/đặt cọc/clearing/suspense theo legal entity, ledger, currency và kỳ phải khớp số dư được duyệt tại cutoff.

**Cấp 2 – Subledger/open item:** tổng các khoản chi tiết theo vendor, customer, employee, contract hoặc transaction phải khớp tài khoản kiểm soát GL.

**Cấp 3 – Bằng chứng và nghĩa vụ:** số dư từng khoản phải khớp bank statement, payment/receipt, invoice, PO/SO, hợp đồng, biên bản nghiệm thu và điều kiện hoàn trả/giải tỏa.

Một số dư GL cân bằng không chứng minh chi tiết đúng. Ngược lại, từng khoản chi tiết có vẻ hợp lý nhưng tổng không khớp GL cũng không thể nghiệm thu.

### 13.2. Các phép đối soát chính

| Nhóm khoản | Đối chiếu | Kết quả cần đạt |
|---|---|---|
| Supplier advance | Vendor + PO/contract + payment + invoice application | Remaining advance khớp payment trừ phần đã áp dụng/hoàn |
| Customer advance | Customer + receipt + sales order/contract + invoice application | Remaining liability/advance khớp tiền nhận trừ phần đã thực hiện/hoàn |
| Refundable deposit | Contract + bank + deposit register | Số dư, bên giữ tiền và điều kiện hoàn trả khớp |
| Retention receivable/payable | Invoice + contract % + certification + payment | Giá trị giữ lại và ngày release đúng |
| Employee advance | Employee + expense claim + refund | Số đã quyết toán và còn phải thu/trả khớp |
| Unapplied receipt | Bank statement + receipt + customer remittance | Số tiền nhận chưa phân bổ khớp ngân hàng |
| Cash in transit | Bank debit/credit hai đầu | Giao dịch được xác nhận hoặc có aging rõ |
| GR/IR | PO + GR + invoice | Chênh quantity/value còn mở đúng |
| Suspense | Bank/source + investigation case + owner | Có nguyên nhân và kế hoạch phân loại |
| Guarantee | Guarantee register + bank letter + contract | Giá trị, beneficiary, expiry và trạng thái đúng |

### 13.3. Ví dụ đối soát supplier advance

Tại cutoff, GL supplier advances có số dư Nợ 500 triệu VND. Chi tiết open item:

| Khoản | Original | Applied trước cutoff | Remaining |
|---|---:|---:|---:|
| ADV-001 | 300.000.000 | 200.000.000 | 100.000.000 |
| ADV-002 | 250.000.000 | 0 | 250.000.000 |
| ADV-003 | 200.000.000 | 50.000.000 | 150.000.000 |
| **Tổng** | **750.000.000** | **250.000.000** | **500.000.000** |

Đối soát số dư GL 500 triệu với tổng remaining 500 triệu là bước cần thiết nhưng chưa đủ. Cần xác minh từng khoản có payment evidence, vendor, hợp đồng/PO, invoice đã áp dụng và trạng thái hàng/dịch vụ.

### 13.4. Xử lý chênh lệch

Phân loại discrepancy:

- **Timing difference:** ngân hàng đã ghi một đầu, đầu kia chưa ghi.
- **Mapping error:** sai vendor/customer/GL/contract reference.
- **Duplicate:** cùng một khoản được nạp hai lần.
- **Partial application error:** applied/remaining tính sai.
- **FX difference:** sai rate/date hoặc thiếu đánh giá lại.
- **Missing evidence:** thiếu bank advice, invoice hoặc hợp đồng.
- **Unexplained balance:** không có nguyên nhân xác định.

Mỗi chênh lệch cần amount, currency, materiality, owner, root cause, corrective action, due date và approver. Không tự điều chỉnh vào suspense hoặc write-off để làm cho số tổng khớp mà không có căn cứ.

## 14. Quy trình tiếp tục tất toán sau go-live

### 14.1. Supplier advance

1. Nhận invoice/GR/service confirmation.
2. Kiểm tra vendor, PO/contract, số lượng/giá trị và tax treatment.
3. Xác định advance được phép áp dụng cho invoice nào.
4. Thực hiện clearing/application theo quyền.
5. Kiểm tra residual và AP còn phải trả.
6. Nếu hợp đồng hủy hoặc giao thiếu, yêu cầu refund/claim hoặc xử lý theo legal decision.
7. Đóng khoản khi remaining bằng 0 và chứng từ liên kết đầy đủ.

### 14.2. Customer advance

1. Xác nhận receipt và customer.
2. Theo dõi delivery/service milestone.
3. Tạo invoice/recognition theo chính sách.
4. Áp dụng advance đúng customer, legal entity và contract.
5. Theo dõi phần còn lại phải thu hoặc còn nghĩa vụ giao.
6. Hoàn tiền nếu đơn/hợp đồng hủy và có phê duyệt.
7. Đóng khoản khi không còn liability/advance residual.

### 14.3. Deposit và security deposit

1. Theo dõi contract end date và điều kiện hoàn cọc.
2. Nhắc owner trước ngày đáo hạn.
3. Thu thập biên bản bàn giao/đối chiếu công nợ.
4. Xác định số hoàn, số khấu trừ và căn cứ.
5. Xin phê duyệt khấu trừ/claim.
6. Nhận tiền hoàn hoặc ghi nhận khoản bị khấu trừ theo policy.
7. Đối soát bank và đóng deposit register.

### 14.4. Retention

1. Theo dõi tỷ lệ và giá trị giữ lại theo hợp đồng.
2. Xác nhận nghiệm thu, punch list và điều kiện bảo hành.
3. Đánh giá khoản phạt/claim còn mở.
4. Xác nhận số release và người duyệt.
5. Phát hành yêu cầu thanh toán/thu hồi.
6. Clearing và cập nhật remaining retention.
7. Đóng khi hết nghĩa vụ và không còn tranh chấp.

### 14.5. Unapplied cash và suspense

Thiết lập queue theo tuổi khoản và SLA. Treasury/AR/AP xác minh payer/payee, bank reference, invoice và nội dung chuyển. Khi đủ căn cứ, phân bổ vào đúng open item; nếu hoàn trả, cần xác minh quyền nhận và phê duyệt; nếu không xác định được, giữ trong tài khoản phù hợp và escalation theo policy.

### 14.6. Guarantee và letter of credit

Theo dõi guarantee number, issuer, applicant, beneficiary, contract, amount, currency, issue/expiry date, claim condition, margin/deposit, fee, amendment và release evidence. Trước ngày hết hạn, owner quyết định gia hạn, thay thế, giải tỏa hoặc xử lý claim. Guarantee register phải liên kết hợp đồng và cash margin nếu có; không gộp giá trị bảo lãnh với số dư tiền đặt cọc.

## 15. Kiểm soát nội bộ và phân quyền

### 15.1. Tách nhiệm vụ

Các tổ hợp rủi ro cần xem xét:

- Người yêu cầu ứng trước đồng thời tạo và duyệt thanh toán.
- Người sửa vendor bank account đồng thời release payment.
- Người ghi nhận deposit đồng thời tự phê duyệt hoàn cọc/khấu trừ.
- Người xác nhận nghiệm thu đồng thời duyệt release retention.
- Người phân bổ unapplied cash đồng thời xóa/đảo giao dịch gốc.
- Người quản trị crosswalk tự thay vendor/customer target ID và xử lý open item.

Nếu không thể tách hoàn toàn do quy mô nhân sự, thiết kế kiểm soát bù trừ: rà soát độc lập, báo cáo thay đổi, dual approval và audit trail.

### 15.2. Quyền theo loại thao tác

| Thao tác | Vai trò có thể thực hiện | Kiểm soát |
|---|---|---|
| Tạo yêu cầu advance/deposit | Requester/contract owner | Có hợp đồng, mục đích và ngân sách |
| Duyệt khoản ứng/đặt cọc | Budget owner/approver theo DoA | Hạn mức và pháp nhân |
| Ghi nhận receipt/payment | AP/AR/Treasury | Khớp bank reference và chứng từ |
| Áp dụng/clearing | AP/AR accountant | Đúng đối tác, invoice, currency và pháp nhân |
| Xác nhận nghiệm thu/release | Project/Operations/Quality | Biên bản và điều kiện hợp đồng |
| Hoàn tiền/khấu trừ/write-off | Người có thẩm quyền | Bằng chứng và phê duyệt độc lập |
| Sửa open item/mapping | Master data/Finance steward | Change request, version và audit |
| Đóng khoản treo | Owner + Finance reviewer | Remaining zero hoặc quyết định xử lý được duyệt |

### 15.3. Cảnh báo và báo cáo ngoại lệ

- Advance quá hạn chưa nhận hàng/invoice.
- Customer advance chưa được áp dụng sau khi giao hàng.
- Deposit sắp hết hạn hợp đồng hoặc chưa thu hồi.
- Retention đã đủ điều kiện release nhưng chưa xử lý.
- Unapplied cash/suspense vượt SLA.
- Cash in transit chưa có xác nhận ngân hàng.
- GR/IR tồn lâu hoặc chênh lệch lớn.
- Open item âm hoặc remaining lớn hơn original.
- Khoản đã settle nhưng còn số dư GL.
- Khoản bị hold nhưng có lệnh thanh toán/clearing mới.

## 16. Quản trị dữ liệu và hồ sơ

### 16.1. Data owner và steward

| Loại khoản | Owner nghiệp vụ thường gặp | Finance/control owner |
|---|---|---|
| Supplier advance | Procurement/contract owner | AP/Finance |
| Customer advance | Sales/account owner | AR/Finance |
| Deposit thuê/tiện ích | Admin/Facilities/Legal | Finance |
| Security deposit/ký quỹ | Treasury/Legal/contract owner | Treasury/Finance |
| Retention | Project/Construction/Quality | AP/AR/Finance |
| Employee advance | Employee/line manager | HR/Expense/Finance |
| Unapplied cash | Treasury/AR | Finance controller |
| Cash in transit | Treasury | Bank reconciliation owner |
| GR/IR | Procurement/Warehouse | AP/Inventory accounting |
| Suspense | Domain owner được chỉ định | Finance controller |
| Guarantee | Treasury/Legal/contract owner | Treasury/Finance |

### 16.2. Bằng chứng phải giữ

- Hợp đồng, phụ lục, PO/SO và điều khoản advance/deposit/retention.
- Yêu cầu và phê duyệt khoản ứng/đặt cọc.
- Bank statement, payment advice, receipt confirmation.
- Invoice, GR, delivery, service acceptance và milestone certificate.
- Biên bản hoàn cọc, khấu trừ, claim hoặc dispute.
- Bảo lãnh gốc, amendment, expiry và release letter.
- Lịch sử application/clearing, journal và đối soát.
- Mapping source-to-target, migration batch và sign-off.

### 16.3. Retention và legal hold

Hồ sơ hợp đồng, bảo lãnh, khoản đặt cọc hoặc tranh chấp có thể phải giữ theo retention schedule. Nếu có legal hold, không tự động xóa hoặc đóng archive record dù open item đã được settle. Phân biệt đóng số dư kế toán với đóng nghĩa vụ lưu hồ sơ.

## 17. Kiểm thử SIT/UAT cho khoản ứng trước và giao dịch treo

### 17.1. Ma trận test mẫu

| Test ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| OI-01 | Migrate supplier advance chưa áp dụng | Đúng vendor, currency, original và remaining amount |
| OI-02 | Migrate advance đã áp dụng một phần | Remaining đúng, historical application giữ đủ |
| OI-03 | Áp dụng advance vào nhiều invoice theo policy | Không vượt số dư và đúng đối tác/pháp nhân |
| OI-04 | Migrate customer advance chưa giao hàng | Theo dõi đúng nghĩa vụ và customer |
| OI-05 | Hoàn trả một phần deposit | Residual và bank reconciliation đúng |
| OI-06 | Retention đến hạn nhưng còn dispute/hold | Không release khi hold còn hiệu lực |
| OI-07 | Unapplied cash không có remittance | Vào exception queue, không tự phân bổ |
| OI-08 | Cash in transit có một đầu chưa xác nhận | Giữ clearing item và aging đúng |
| OI-09 | GR/IR có quantity/value mismatch | Phần chênh còn mở và có owner |
| OI-10 | Advance ngoại tệ có partial application | Original currency, rate và residual đúng |
| OI-11 | Duplicate open item trong migration | Bị phát hiện/chặn, không double count |
| OI-12 | GL opening balance và subledger detail | Không ghi nhận trùng; control account reconcile |
| OI-13 | Open item bị dispute/on hold | Không được thanh toán/clearing trái phép |
| OI-14 | Deposit đến ngày đáo hạn | Cảnh báo và task tới đúng owner |
| OI-15 | Guarantee sắp hết hạn | Cảnh báo theo expiry và hiển thị beneficiary/contract |
| OI-16 | Giao dịch phát sinh trong freeze window | Delta load không mất/trùng và cập nhật remaining |
| OI-17 | User không có quyền hoàn cọc/write-off | Hành động bị từ chối và log được ghi |
| OI-18 | Đóng open item khi remaining khác 0 | Hệ thống chặn hoặc yêu cầu quyết định ngoại lệ |

### 17.2. Dữ liệu test cần chuẩn bị

- Supplier advance chưa áp dụng, áp dụng một phần và nhiều lần.
- Customer advance có delivery/invoice và trường hợp hợp đồng hủy.
- Deposit có hoàn toàn bộ, hoàn một phần và bị khấu trừ.
- Retention receivable/payable còn hạn, đến hạn và bị dispute.
- Unapplied receipt/payment, cash in transit và bank return.
- GR/IR nhận trước invoice, invoice trước receipt và chênh lệch.
- Foreign currency, nhiều tỷ giá và partial clearing.
- Open item trùng, thiếu vendor/customer, thiếu contract và source reference.
- Người dùng có quyền và không có quyền.

### 17.3. Tiêu chí nghiệm thu

1. Tất cả khoản open trong phạm vi có owner, loại khoản, đối tác, pháp nhân, currency và remaining balance.
2. Original/applied/remaining được tính đúng và truy được lịch sử.
3. GL control account khớp tổng open item theo currency/ledger.
4. Không nạp trùng số dư giữa journal tổng hợp và subledger detail.
5. Advance/deposit/retention có liên kết hợp đồng/chứng từ và điều kiện settlement.
6. Unapplied/suspense/cash in transit có aging, owner và SLA.
7. Hold/dispute chặn thao tác không được phép.
8. FX, partial settlement và delta load được kiểm thử.
9. Báo cáo aging và exception có thể drill-down tới bằng chứng.
10. Owner nghiệp vụ và Finance ký xác nhận số dư mở và kế hoạch tất toán.

## 18. Tình huống tổng hợp: chuyển khoản ứng trước và đặt cọc qua cutover

### 18.1. Bối cảnh giả định

Công ty An Phú triển khai ERP mới cho pháp nhân VN01. Ngày cutoff là 30/06/2027. Tại thời điểm này có các khoản:

| ID nguồn | Loại khoản | Đối tác/chứng từ | Original | Đã áp dụng/hoàn | Remaining |
|---|---|---|---:|---:|---:|
| ADV-001 | Supplier advance | SUP-01 / PO-100 | 300.000.000 VND | 200.000.000 VND | 100.000.000 VND |
| ADV-002 | Supplier advance | SUP-02 / PO-220 | 250.000.000 VND | 0 | 250.000.000 VND |
| CAV-011 | Customer advance | CUS-11 / SO-410 | 180.000.000 VND | 50.000.000 VND | 130.000.000 VND |
| DEP-009 | Refundable deposit | Landlord / LEASE-09 | 120.000.000 VND | 0 | 120.000.000 VND |
| RET-005 | Retention payable | Contractor / PROJ-05 | 80.000.000 VND | 0 | 80.000.000 VND |
| UCR-033 | Unapplied receipt | Bank / chưa rõ payer | 25.000.000 VND | 0 | 25.000.000 VND |

Đây là sáu khoản độc lập, không cộng thành một loại số dư. Các giá trị và ID chỉ là giả định học tập.

### 18.2. Quyết định migrate

- ADV-001: migrate remaining 100 triệu, giữ original 300 triệu, applied 200 triệu và invoice/GR references.
- ADV-002: migrate 250 triệu cùng PO, lịch giao hàng, vendor và điều kiện refund/claim.
- CAV-011: migrate remaining 130 triệu, giữ lịch sử 50 triệu đã áp dụng và nghĩa vụ giao hàng còn lại.
- DEP-009: migrate 120 triệu cùng hợp đồng thuê, bên giữ cọc, ngày kết thúc và điều kiện hoàn.
- RET-005: migrate 80 triệu cùng hợp đồng, điều kiện nghiệm thu/bảo hành và due/expected release date.
- UCR-033: chỉ chuyển nếu Finance xác nhận nguồn tiền, tài khoản và cách theo dõi; nếu chưa xác định payer thì vào suspense/unapplied worklist có owner và SLA, không gán cho customer gần giống.

### 18.3. Ví dụ đối soát GL

Giả sử tài khoản supplier advances có số dư Nợ 350 triệu, customer advances có số dư Có 130 triệu, refundable deposits có số dư Nợ 120 triệu, retention payable có số dư Có 80 triệu và unapplied receipts có số dư Có 25 triệu. Chi tiết open item phải cộng khớp từng tài khoản, pháp nhân, ledger và currency. ADV-001 + ADV-002 tạo 350 triệu remaining; không dùng tổng original 550 triệu để đối chiếu.

### 18.4. Quy trình sau go-live

1. Procurement theo dõi SUP-01 và SUP-02 đến khi nhận đủ hàng/invoice, bù trừ hoặc thu hồi.
2. Sales xác nhận SO-410, giao hàng và áp dụng 130 triệu còn lại theo chứng từ.
3. Admin/Legal theo dõi DEP-009 trước khi hợp đồng hết hạn và yêu cầu hoàn cọc.
4. Project/Quality xác nhận điều kiện release RET-005; nếu có dispute thì giữ hold.
5. Treasury/AR điều tra UCR-033 theo bank reference và remittance; chỉ phân bổ khi xác định đúng payer/invoice.
6. Finance đối chiếu số dư open item với GL và báo cáo aging định kỳ.

### 18.5. Điều kiện đóng khoản

Không đóng chỉ vì đã tạo task hoặc đã gửi email. Khoản chỉ được đóng khi:

- Số dư remaining bằng 0 hoặc đã có quyết định write-off/settlement hợp lệ.
- Có chứng từ clearing/refund/release/adjustment.
- Bank/GL/subledger đã đối soát.
- Không còn dispute/hold chưa được gỡ.
- Hồ sơ và audit trail được lưu.
- Owner và Finance reviewer xác nhận.

## 19. Bài tập tự thực hành

**Tình huống giả định:** Công ty Minh Long chuyển ERP vào ngày 31/12/2027. Trích xuất từ legacy cho thấy:

| Mã | Loại khoản | Thông tin |
|---|---|---|
| SA-101 | Supplier advance | Trả 400 triệu VND; đã áp dụng 250 triệu vào hai invoice; PO còn một đợt giao hàng |
| CA-205 | Customer advance | Nhận 300 triệu VND; đã giao một phần và áp dụng 120 triệu; còn nghĩa vụ giao hàng |
| DP-033 | Deposit thuê kho | Đặt cọc 150 triệu; hợp đồng còn 8 tháng; chưa có biên bản xác nhận hoàn cọc |
| RT-070 | Retention payable | Giữ lại 60 triệu; nhà thầu đã đề nghị release nhưng còn punch list |
| UC-090 | Unapplied receipt | Nhận 45 triệu; bank statement có reference nhưng chưa xác định customer |
| CIT-014 | Cash in transit | Chuyển 200 triệu giữa hai ngân hàng; tài khoản nguồn đã debit, tài khoản đích chưa credit tại cutoff |
| GRIR-055 | GR/IR | Đã nhận 100 đơn vị; invoice chỉ ghi 95 đơn vị, đang chờ xử lý chênh lệch |

**Yêu cầu:**

1. Tính remaining amount của SA-101 và CA-205.
2. Phân loại bảy khoản theo migrate/open item, suspense/exception, archive hoặc theo dõi riêng.
3. Nêu các trường dữ liệu và bằng chứng bắt buộc cho từng khoản.
4. Xác định owner chịu trách nhiệm sau cutover.
5. Đề xuất cách xử lý RT-070 khi còn punch list và UC-090 chưa xác định customer.
6. Nêu cách ghi nhận CIT-014 trong reconciliation và vì sao không được ghi nhận trùng tiền.
7. Thiết kế ít nhất sáu SIT/UAT test cho partial clearing, hold, bank in transit, unapplied receipt, GR/IR và GL reconciliation.
8. Đề xuất tiêu chí go/no-go cho số dư mở và báo cáo aging.

### 19.1. Gợi ý tự đối chiếu

- SA-101 remaining = 400 - 250 = **150 triệu VND**. Migrate số còn lại cùng PO, vendor, invoice/application references và lịch giao hàng.
- CA-205 remaining = 300 - 120 = **180 triệu VND**. Migrate cùng customer, SO, delivery progress và nghĩa vụ còn lại.
- DP-033 là deposit còn hiệu lực; migrate 150 triệu cùng hợp đồng, ngày hết hạn, landlord và điều kiện hoàn.
- RT-070 còn punch list; giữ 60 triệu ở trạng thái hold/pending release, owner Project/Quality xác nhận điều kiện trước khi thanh toán.
- UC-090 chưa xác định payer; giữ trong unapplied/suspense queue với bank reference, owner Treasury/AR và SLA; không gán tùy tiện.
- CIT-014 đã debit ở ngân hàng nguồn nhưng chưa credit ngân hàng đích; theo dõi cash-in-transit/clearing 200 triệu và đối soát khi đầu nhận xác nhận. Không ghi thêm tiền vào tài khoản đích trước khi có bằng chứng.
- GRIR-055: quantity mismatch 100 nhận so với 95 invoice; cần xác định 5 đơn vị còn thiếu invoice, sai nhận hàng hay sai invoice. Giữ PO/GR/invoice references và owner Procurement/Warehouse/AP.
- Go/no-go cần số dư GL khớp open item, khoản hold/unapplied có owner và trạng thái, cash in transit có bằng chứng, GR/IR mismatch có kế hoạch xử lý, không có duplicate hoặc khoản trọng yếu chưa giải thích.

## 20. Checklist nghiệm thu khoản ứng trước, đặt cọc và giao dịch treo

### Phân loại và dữ liệu

- [ ] Mỗi khoản được phân loại đúng bản chất: advance, deposit, retention, guarantee, unapplied, cash in transit, GR/IR hoặc suspense.
- [ ] Có source ID, target ID, legal entity, đối tác, contract/document reference và GL/subledger account.
- [ ] Có original, applied, refunded/released và remaining amount.
- [ ] Có currency, functional amount, tỷ giá và ngày áp dụng nếu là ngoại tệ.
- [ ] Có document date, posting date, due/expected settlement date và aging start date.
- [ ] Có trạng thái, owner, lý do chưa tất toán, next action và evidence.

### Migration và đối soát

- [ ] Chỉ chuyển remaining open balance; lịch sử đã tất toán không bị mở lại.
- [ ] Không nạp trùng GL opening balance và subledger detail.
- [ ] Supplier/customer advance gắn đúng đối tác, pháp nhân, hợp đồng và invoice.
- [ ] Deposit/retention gắn đúng điều kiện hoàn trả/release và ngày đến hạn.
- [ ] Unapplied cash/suspense có owner và exception workflow.
- [ ] Cash in transit có đối soát hai đầu và bank reference.
- [ ] GR/IR có quantity/value mismatch và kế hoạch xử lý.
- [ ] FX, partial application và delta load được kiểm thử.
- [ ] Tổng open items khớp GL theo account, legal entity, ledger và currency.

### Kiểm soát và vận hành

- [ ] Quyền tạo, duyệt, thanh toán, clearing, refund, write-off và close được phân tách.
- [ ] Hold/dispute ngăn thanh toán, bù trừ hoặc giải tỏa trái phép.
- [ ] Báo cáo aging có owner, SLA, escalation và ngày cập nhật.
- [ ] Guarantee/deposit có cảnh báo đáo hạn.
- [ ] Có test positive/negative và bằng chứng SIT/UAT.
- [ ] Owner nghiệp vụ và Finance ký xác nhận từng nhóm số dư.
- [ ] Có runbook xử lý khoản treo và báo cáo sau go-live.
- [ ] Có quy trình sửa sai, điều chỉnh, replay và đối soát lại.

**Kết quả cần đạt** là mọi khoản tiền đã thu/chi nhưng chưa tất toán được chuyển sang ERP mới với đúng bản chất, số dư còn lại, đối tác, chứng từ, điều kiện và người chịu trách nhiệm. Người dùng có thể tiếp tục bù trừ, thu hồi, hoàn trả hoặc giải tỏa mà không ghi nhận trùng; Finance có thể đối soát với GL và ngân hàng; các khoản treo được theo dõi đến khi đóng bằng bằng chứng hợp lệ.
