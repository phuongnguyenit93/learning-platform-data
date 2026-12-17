# Đối soát hàng ngày trong thời gian đầu vận hành

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Tổ chức nhịp đối soát hằng ngày trong giai đoạn Hypercare sau khi ERP go-live.
2. Xác định phạm vi, thời điểm chốt, hệ thống nguồn chuẩn và chủ sở hữu của từng phép đối soát.
3. Kiểm tra tính đầy đủ, chính xác, duy nhất và đúng trạng thái của giao dịch giữa hệ thống nguồn, ERP và sổ cái.
4. Đối chiếu số dư đầu kỳ, phát sinh trong ngày, khoản mở, tồn kho, tiền, công nợ và dữ liệu tích hợp mà không đếm trùng.
5. Phân loại chênh lệch theo nguyên nhân, mức độ ảnh hưởng, tuổi ngoại lệ và thời hạn xử lý.
6. Phối hợp Business, Finance, Warehouse, HR, Integration, IT Operations và Service Desk để xử lý sai lệch.
7. Lập báo cáo đối soát, lưu bằng chứng và xác định điều kiện kết thúc Hypercare.

Bài thuộc chương **Hypercare** của module **ERP_IMPLEMENTATION**. Sau go-live, hệ thống ERP bắt đầu xử lý giao dịch thật và các phòng ban phải vận hành trên quy trình mới. Trong những ngày đầu, rủi ro thường xuất hiện ở dữ liệu chuyển đổi, mapping, quyền, tích hợp, tác vụ nền, cách người dùng thao tác và các giao dịch phát sinh ngoài hệ thống. Một màn hình báo thành công không chứng minh dữ liệu đã đến đủ các phân hệ hoặc đã được ghi sổ đúng. Vì vậy, dự án cần đối soát hàng ngày để phát hiện giao dịch thiếu, trùng, sai đối tượng, sai giá trị, sai trạng thái hoặc chưa hoàn tất trước khi sai lệch tích lũy thành vấn đề lớn.

Đối soát Hypercare là hoạt động kiểm soát vận hành có người chịu trách nhiệm và bằng chứng. Nó kết nối số dư đầu kỳ đã chuyển đổi với phát sinh mới, đối chiếu hệ thống nguồn với ERP, kiểm tra subledger với GL và xác nhận các ngoại lệ được xử lý đến trạng thái cuối. Không nên kết luận “khớp” chỉ vì tổng tiền bằng nhau; phải đối chiếu theo khóa nghiệp vụ, đối tượng, kỳ, tiền tệ, số lượng và trạng thái phù hợp.

## 1. Mục đích và nguyên tắc đối soát hằng ngày

### 1.1. Vì sao cần đối soát trong Hypercare?

Trong giai đoạn đầu vận hành, các vấn đề sau có thể xảy ra:

- Giao dịch từ POS, website, ngân hàng, hệ thống nhân sự hoặc hệ thống cũ chưa vào ERP.
- Message được nhận nhưng xử lý lỗi, nằm trong retry queue hoặc dead-letter.
- Một giao dịch được gửi lại và tạo chứng từ trùng.
- Mã khách hàng, nhà cung cấp, hàng hóa, kho, tài khoản hoặc trung tâm chi phí bị mapping sai.
- Chứng từ đã ghi nhận ở phân hệ nghiệp vụ nhưng chưa sinh bút toán GL.
- Tồn kho, công nợ hoặc tiền bị lệch do thời điểm chốt khác nhau.
- Người dùng thao tác sai trạng thái hoặc thiếu bước phê duyệt.
- Số dư đầu kỳ và phát sinh sau go-live bị cộng lặp.

Đối soát hàng ngày giúp phát hiện sớm những vấn đề này, khoanh vùng theo ngày và theo giao dịch, phân công xử lý trước khi ảnh hưởng đến kỳ đóng sổ, thanh toán, giao hàng hoặc báo cáo quản trị.

### 1.2. Bốn nguyên tắc

1. **So sánh cùng phạm vi:** cùng pháp nhân, kho, đơn vị, loại giao dịch, tiền tệ, kỳ và thời điểm chốt.
2. **Đối chiếu theo khóa:** dùng ID giao dịch, chứng từ, dòng, đối tác và tham chiếu nguồn; không chỉ so tổng.
3. **Phân biệt trạng thái:** Posted, Pending, Rejected, Reversed, Cancelled và In-flight không thể gộp chung.
4. **Mỗi ngoại lệ có owner:** có nguyên nhân, tác động, hạn xử lý, hành động và bằng chứng đóng.

### 1.3. Đối soát không chỉ là kiểm tra tổng

Một batch có thể có 100 giao dịch ở nguồn và 100 giao dịch ở ERP, tổng tiền cũng bằng nhau nhưng hai giao dịch bị hoán đổi khách hàng. Tổng vẫn khớp nhưng dữ liệu sai. Do đó, cần kết hợp:

- **Đối soát số lượng:** số giao dịch, số dòng, số lượng hàng.
- **Đối soát giá trị:** tiền trước thuế, thuế, chiết khấu, tiền thanh toán và số dư.
- **Đối soát khóa:** mã nguồn, mã ERP, đối tác, chứng từ, dòng và tài khoản.
- **Đối soát trạng thái:** đã duyệt, đã ghi sổ, đã xuất, đã thanh toán hay còn chờ.
- **Đối soát thời gian:** ngày chứng từ, ngày ghi sổ, ngày giao dịch, thời điểm nhận và mốc đồng bộ.

## 2. Phạm vi và nhịp đối soát trong ngày

### 2.1. Các miền dữ liệu cần theo dõi

| Miền | Đối tượng cần đối soát | Rủi ro thường gặp |
|---|---|---|
| Bán hàng và AR | Đơn bán, giao hàng, hóa đơn, thu tiền, công nợ | Đơn thiếu, hóa đơn trùng, thu tiền chưa phân bổ |
| Mua hàng và AP | PO, receipt, hóa đơn nhà cung cấp, thanh toán | GR/IR lệch, hóa đơn chưa match, AP sai đối tác |
| Kho | Nhập, xuất, chuyển kho, điều chỉnh, kiểm kê | Sai số lượng, sai vị trí, tồn âm |
| GL và đóng sổ | Journal, subledger, tài khoản đối chiếu | Bút toán thiếu, trùng hoặc sai kỳ |
| Ngân hàng và tiền | Sao kê, payment file, bank statement, cashbook | Tệp gửi chưa được ngân hàng xử lý, thanh toán trùng |
| Nhân sự và lương | Hồ sơ, công, phép, lương, khoản phải trả | Sai đơn vị, thiếu duyệt, cấn trừ sai |
| Tài sản | Nguyên giá, tăng/giảm, khấu hao | Trùng tài sản, sai giá trị còn lại |
| Tích hợp và dữ liệu chủ | API, queue, batch, mapping, replication | Message lỗi, dữ liệu chủ chưa đồng bộ |

Phạm vi thực tế phải dựa trên các phân hệ và tích hợp đã go-live. Không đưa một miền chưa vận hành vào báo cáo như thể đã có dữ liệu để đối soát.

### 2.2. Nhịp làm việc hằng ngày

Một nhịp Hypercare tham khảo:

| Thời điểm | Hoạt động | Đầu ra |
|---|---|---|
| Đầu ngày | Xác nhận hệ thống, job đêm, queue, backup và lỗi còn mở | Daily operations snapshot |
| Sau các đợt giao dịch chính | Đối chiếu giao dịch nguồn–ERP và trạng thái xử lý | Báo cáo completeness và exception |
| Cuối ngày theo giờ chốt đã thống nhất | Chốt phạm vi, snapshot số dư và phát sinh | Daily reconciliation pack |
| Cuộc họp Hypercare | Xem chênh lệch, mức độ, owner và hạn xử lý | Action log và quyết định escalation |
| Trước ngày làm việc tiếp theo | Xác nhận lỗi đã sửa, chạy lại và đối chiếu lại | Bằng chứng đóng ngoại lệ |

Giờ chốt phải được quy định theo từng quy trình và múi giờ. Ví dụ, chốt giao dịch bán hàng lúc 20:00 không có nghĩa mọi ngân hàng, kho hoặc hệ thống đối tác cũng chốt đúng giờ đó. Ghi rõ thời điểm dữ liệu được trích xuất và watermark cuối cùng của từng nguồn.

### 2.3. Phân biệt snapshot, phát sinh và số dư

- **Snapshot:** trạng thái dữ liệu tại một thời điểm xác định.
- **Phát sinh trong ngày:** giao dịch được ghi nhận trong cửa sổ đối soát.
- **Số dư cuối ngày:** số dư đầu ngày cộng/trừ phát sinh đã ghi nhận, điều chỉnh và các khoản liên quan theo quy tắc tài khoản.

Không cộng lại số dư đầu kỳ chuyển đổi vào mỗi báo cáo ngày. Khi đối soát ngày N, cần dùng số dư cuối ngày N-1 làm số dư đầu ngày N, sau đó cộng phát sinh thuộc đúng cửa sổ.

### 2.4. Xác định nguồn chuẩn

Với mỗi control, xác định hệ thống nào là nguồn có thẩm quyền:

- Hệ thống bán hàng/POS có thể là nguồn tạo đơn và giao dịch tại quầy.
- ERP có thể là nguồn chuẩn cho chứng từ đã ghi sổ và số dư subledger.
- WMS có thể là nguồn vận hành cho tác vụ soạn/xuất, nhưng ERP là nguồn ghi nhận tồn tài chính theo thiết kế.
- Ngân hàng là nguồn xác nhận giao dịch tiền đã thực hiện.
- HR/time system là nguồn dữ liệu công đã được duyệt trước khi tính lương.

Nguồn chuẩn có thể khác nhau theo từng thuộc tính. Ví dụ hệ thống POS tạo đơn, ERP xác nhận hóa đơn và ngân hàng xác nhận tiền đã vào. Không gán một hệ thống làm nguồn chuẩn cho mọi trạng thái.

## 3. Quy trình đối soát hàng ngày

### 3.1. Bước 1 — Chốt cửa sổ và lấy dữ liệu

Trước khi so sánh:

1. Ghi ngày nghiệp vụ, múi giờ và thời điểm chốt.
2. Ghi thời điểm trích xuất của từng hệ thống.
3. Xác nhận job/batch đã hoàn tất hoặc ghi rõ còn pending.
4. Lưu snapshot nguồn và ERP với batch ID, report ID hoặc query reference.
5. Ghi bộ lọc: pháp nhân, đơn vị, kho, loại chứng từ, trạng thái và tiền tệ.
6. Không thay đổi dữ liệu nguồn trong snapshot đã dùng làm bằng chứng.

Nếu nguồn chưa chốt, đánh dấu dữ liệu tạm thời. Không coi chênh lệch do cửa sổ trích xuất khác nhau là lỗi dữ liệu trước khi xác định watermark.

### 3.2. Bước 2 — Chuẩn hóa khóa và đơn vị

Đối chiếu cần cùng quy ước:

- Mã nguồn và mã ERP qua bảng cross-reference có hiệu lực.
- Đơn vị tính và hệ số quy đổi.
- Tiền tệ, tỷ giá và ngày tỷ giá.
- Múi giờ và loại ngày.
- Quy tắc dấu Nợ/Có hoặc tăng/giảm.
- Trạng thái được tính vào tập dữ liệu.

Không chuẩn hóa bằng cách cắt bỏ ký tự có ý nghĩa hoặc chỉ giữ phần cuối của mã. Nếu mapping thiếu, đưa vào nhóm Unmapped và tạo ngoại lệ; không tự chọn đối tượng gần giống.

### 3.3. Bước 3 — Ghép giao dịch

Ưu tiên ghép theo:

1. Source transaction ID hoặc external reference.
2. ERP document ID và line ID.
3. Pháp nhân, loại chứng từ và đối tác.
4. Ngày nghiệp vụ/ngày ghi sổ.
5. Số tiền, tiền tệ, số lượng và trạng thái.

Không ghép chỉ bằng tên, ngày và số tiền nếu có thể có nhiều giao dịch giống nhau. Khi một nguồn tạo nhiều chứng từ đích hoặc nhiều nguồn gộp vào một chứng từ, cần có quy tắc phân bổ và bảng liên kết rõ ràng.

### 3.4. Bước 4 — Phân loại kết quả

| Trạng thái đối soát | Ý nghĩa | Hành động |
|---|---|---|
| Matched | Đúng khóa, số lượng/giá trị và trạng thái | Ghi nhận đạt |
| Source-only | Có ở nguồn, chưa có ở ERP | Kiểm tra queue, mapping, thời điểm và lỗi |
| ERP-only | Có ở ERP, không tìm thấy nguồn tương ứng | Kiểm tra giao dịch thủ công, duplicate hoặc nguồn bị thiếu |
| Value mismatch | Cùng giao dịch nhưng số tiền/số lượng khác | Kiểm tra thuế, tỷ giá, đơn vị, chiết khấu và điều chỉnh |
| Key mismatch | Giao dịch gắn sai đối tác/tài khoản/kho | Xử lý như sai lệch dữ liệu trọng yếu |
| Status mismatch | Hai hệ thống có trạng thái không tương thích | Kiểm tra workflow, posting và callback |
| Duplicate | Một giao dịch nguồn tạo nhiều bản ghi đích hoặc ngược lại | Chặn phát sinh tiếp, xác định bản hợp lệ và xử lý theo phê duyệt |
| In-flight/Pending | Đang xử lý trong giới hạn thời gian cho phép | Theo dõi watermark và tuổi giao dịch |
| Rejected | Bị từ chối có lý do | Sửa nguyên nhân, gửi lại có kiểm soát |
| Reversed/Cancelled | Đã đảo hoặc hủy theo chứng từ | Đối chiếu cả giao dịch gốc và giao dịch đảo |

Không gộp Source-only với Pending. Pending còn nằm trong thời gian xử lý cho phép; Source-only đã vượt điều kiện hoặc không có dấu vết tiếp nhận cần điều tra.

### 3.5. Bước 5 — Đối chiếu tổng và số dư

Sau khi ghép theo khóa:

- So số lượng bản ghi và dòng.
- So tổng tiền theo tiền tệ và loại giao dịch.
- So tổng số lượng theo đơn vị tính.
- So số dư đầu kỳ, phát sinh Nợ/Có và số dư cuối kỳ.
- So subledger với GL theo tài khoản đối chiếu.
- So số dư ngân hàng với sao kê và khoản đang chuyển.

Tổng khớp là điều kiện cần nhưng chưa đủ. Chỉ xác nhận hoàn tất khi các ngoại lệ theo khóa, đối tác, trạng thái và giá trị đã được giải thích.

### 3.6. Bước 6 — Giao ngoại lệ và xác nhận đóng

Mỗi ngoại lệ cần có:

- Exception ID.
- Ngày và miền nghiệp vụ.
- Source ID/ERP document ID.
- Số tiền/số lượng bị ảnh hưởng.
- Phân loại và severity.
- Nguyên nhân đã biết hoặc giả thuyết cần kiểm chứng.
- Owner xử lý và người xác nhận nghiệp vụ.
- Hạn xử lý và bước tiếp theo.
- Bằng chứng sửa, retry, reversal hoặc điều chỉnh.
- Kết quả đối soát lại và thời điểm đóng.

Không đóng ngoại lệ chỉ vì người xử lý đã chạy lại job. Phải xác nhận giao dịch xuất hiện đúng một lần, đúng trạng thái và tổng/số dư đã khớp.

## 4. Đối soát theo từng miền nghiệp vụ

### 4.1. Bán hàng, giao hàng và phải thu (Order-to-Cash)

Đối chiếu:

- Đơn từ POS/website/CRM với đơn bán ERP.
- Đơn đã xác nhận với reservation hoặc cam kết hàng.
- Delivery/WMS với goods issue ERP.
- Hóa đơn nguồn với AR invoice.
- Thu tiền/callback với khoản thu và phân bổ công nợ.
- Credit note, hàng trả và hủy đơn với chứng từ đảo/điều chỉnh.

Các điểm cần kiểm tra:

- Đơn có bị thiếu, trùng hoặc ở trạng thái Pending quá lâu không?
- Hóa đơn có đúng khách hàng, pháp nhân, tiền tệ, thuế và điều khoản không?
- Giao hàng có tạo issue đúng kho, đúng SKU và số lượng không?
- Khoản thu đã vào ngân hàng nhưng chưa phân bổ AR hay chưa?
- Giao dịch đảo có tham chiếu đúng chứng từ gốc không?

### 4.2. Mua hàng và phải trả (Procure-to-Pay)

Đối chiếu:

- PR/PO với hệ thống mua hàng và phê duyệt.
- Receipt/WMS với goods receipt ERP.
- Hóa đơn nhà cung cấp với AP invoice.
- PO, receipt và invoice theo quy tắc 2-way/3-way match.
- Payment instruction với ngân hàng và khoản công nợ đã tất toán.

Kiểm tra GR/IR, dung sai số lượng/giá, hóa đơn trùng, nhà cung cấp và hạn thanh toán. Hóa đơn đã nhận nhưng receipt chưa ghi nhận có thể là chênh lệch thời điểm hoặc lỗi tích hợp; cần phân loại và gán hạn xử lý.

### 4.3. Kho và định giá tồn

Đối chiếu:

- Tồn đầu ngày + nhập − xuất ± điều chỉnh = tồn cuối ngày.
- Số lượng theo SKU, kho, vị trí, lô/serial và đơn vị tính.
- WMS picking/issue với chứng từ ERP.
- Chuyển kho có đủ cả xuất kho nguồn và nhập kho đích.
- Kiểm kê và điều chỉnh có người duyệt.
- Giá trị tồn với phương pháp định giá và tài khoản GL.

Không cộng số dư snapshot nhiều ngày để tính tồn cuối tháng. Dùng snapshot cuối kỳ hoặc biến động theo đúng thời điểm. Nếu số lượng đúng nhưng giá trị lệch, kiểm tra cost layer, giá vốn, tỷ giá, đơn vị và thời điểm định giá.

### 4.4. Tài chính, GL và đóng sổ (Record-to-Report)

Đối chiếu:

- Tổng subledger AR/AP với tài khoản đối chiếu GL.
- Inventory valuation với tài khoản tồn kho.
- Tài sản cố định với sổ cái và khấu hao.
- Journal nguồn với journal ERP.
- Batch posting với số lượng và giá trị chứng từ.
- Kỳ kế toán, ngày ghi sổ và trạng thái Posted.

Phân biệt số dư mở đã chuyển đổi với phát sinh sau go-live. Không nạp số dư GL tổng nếu các khoản mở subledger đã tự tạo số dư tài khoản đối chiếu. Với journal bị từ chối, xác nhận chưa ghi sổ trước khi gửi lại.

### 4.5. Ngân hàng và tiền

Đối chiếu:

- Payment file đã tạo, đã gửi, được ngân hàng tiếp nhận và được ngân hàng thực hiện.
- Bank statement với cashbook/GL.
- Khoản thu chưa phân bổ và khoản chi chưa tất toán.
- Giao dịch bị từ chối, trả lại hoặc thanh toán trùng.
- Số dư đầu kỳ + thu − chi ± điều chỉnh = số dư cuối kỳ.

Biên nhận tiếp nhận tệp không đồng nghĩa tiền đã được chuyển. Chỉ xác nhận thanh toán theo bằng chứng ngân hàng và trạng thái giao dịch cuối cùng.

### 4.6. Nhân sự và tiền lương

Đối chiếu:

- Hồ sơ nhân viên và khoảng hiệu lực đơn vị/trung tâm chi phí.
- Bảng công đã duyệt với dữ liệu payroll.
- Phép, OT, phụ cấp, khấu trừ và tạm ứng.
- Payroll result với journal chi phí và khoản phải trả.
- Tệp chi với sao kê ngân hàng.
- Nhân viên nghỉ việc với trạng thái quyền và khoản thanh toán cuối.

Phân biệt ngày làm việc gốc, kỳ chạy lương và kỳ ghi sổ. Hồi tố cần tạo phần chênh lệch theo chính sách; không sửa bảng lương đã khóa hoặc trả trùng do gửi lại thông điệp.

### 4.7. Tích hợp, batch và dữ liệu chủ

Đối chiếu:

- Số message đầu vào, thành công, pending, retry, rejected và dead-letter.
- Số bản ghi nguồn với số bản ghi đích theo batch ID.
- Tổng số lượng/giá trị theo loại giao dịch.
- Mapping đối tác, hàng hóa, kho, tài khoản và đơn vị.
- Watermark cuối cùng và thời điểm refresh.
- Duplicate theo message ID, idempotency key và business key.

Một API trả thành công không chứng minh nghiệp vụ đã hoàn tất. Kiểm tra trạng thái cuối của chứng từ và các event tiếp theo.

## 5. Số dư đầu kỳ và giao dịch chuyển tiếp sau go-live

### 5.1. Nối số dư chuyển đổi với phát sinh mới

Trong ngày đầu vận hành:

\[
\text{Số dư cuối ngày} =
\text{Số dư đầu ngày} + \text{Phát sinh tăng} - \text{Phát sinh giảm}
\]

Với tài khoản có cả Nợ/Có, phải dùng quy ước dấu và cấu trúc tài khoản đã thống nhất. Công thức trên chỉ mô tả logic tăng/giảm cho một loại số dư.

Kiểm tra:

- Snapshot opening balance đã được phê duyệt.
- Các khoản mở được nạp đúng đối tác/chứng từ.
- Phát sinh sau cutover có timestamp sau mốc chốt.
- Không nạp lại số dư đầu kỳ vào mỗi batch hằng ngày.
- Giao dịch offline hoặc giao dịch nằm trong thời gian freeze được theo dõi riêng.

### 5.2. Giao dịch ngoại tuyến và đến muộn

Giao dịch phát sinh trong thời gian hệ thống gián đoạn cần sổ theo dõi riêng:

1. Ghi mã giao dịch, thời điểm phát sinh và kênh nguồn.
2. Kiểm tra giao dịch chưa có trong ERP.
3. Xác định hệ thống nào là nguồn có thẩm quyền.
4. Nhập hoặc replay đúng một lần sau khi được phép mở giao dịch.
5. Lưu tham chiếu nguồn–đích.
6. Đối chiếu số tiền, số lượng, trạng thái và ngày ghi nhận.

Không đưa giao dịch sau thời điểm chốt vào snapshot opening. Cũng không bỏ sót giao dịch đó khi vận hành trở lại.

### 5.3. Phân biệt ngày nghiệp vụ và ngày ghi sổ

Một hóa đơn có thể có ngày chứng từ cuối tháng nhưng được ghi sổ ở kỳ sau. Báo cáo cần xác định rõ đang đối chiếu theo:

- Document date.
- Posting date.
- Transaction/event time.
- Integration received time.
- Bank value date.

Không kết luận thiếu giao dịch chỉ vì hai báo cáo dùng hai loại ngày khác nhau. Tạo bridge theo chính sách kỳ và ngày ghi nhận.

## 6. Ngưỡng chấp nhận và phân loại ngoại lệ

### 6.1. Không dùng một tolerance cho mọi loại dữ liệu

| Loại kiểm soát | Nguyên tắc |
|---|---|
| Khóa đối tượng/đối tác/tài khoản | Không chấp nhận sai mapping |
| Số lượng hàng hóa | Phải khớp theo đơn vị và quy tắc làm tròn được duyệt |
| Số tiền/chứng từ | Khớp theo tiền tệ, thuế, tỷ giá và quy tắc rounding |
| Tổng subledger–GL | Khớp theo tài khoản và phạm vi; mọi chênh lệch phải có bridge |
| Giao dịch pending | Có thời hạn xử lý được quy định theo SLA |
| Dữ liệu báo cáo | Phải khớp watermark, thời điểm refresh và định nghĩa KPI |

Không tự đặt ngưỡng tiền để bỏ qua sai đối tác, sai tài khoản hoặc sai kỳ. Một khoản nhỏ nhưng sai khách hàng có thể gây nhầm thu hồi nợ và vi phạm kiểm soát.

### 6.2. Severity và thời hạn xử lý

| Mức | Ví dụ | Hành động |
|---|---|---|
| Critical | Sai số dư diện rộng, thanh toán trùng, tồn âm, mất dữ liệu, lộ dữ liệu | Báo ngay Incident Commander/Process Owner, dừng luồng rủi ro nếu cần |
| High | Khoản mở sai đối tác, bút toán trọng yếu thiếu, batch tài chính kẹt | Gán owner trong ngày, cập nhật theo nhịp war-room |
| Medium | Một số giao dịch chờ mapping, báo cáo chậm nhưng có workaround | Ticket có hạn và đối soát lại |
| Low | Sai lệch trình bày không ảnh hưởng giao dịch hoặc sổ | Backlog có owner và kế hoạch sửa |

Thời gian phản hồi/khắc phục phải theo SLA Hypercare được dự án phê duyệt. Không lấy bảng ví dụ này thay cho SLA thực tế.

### 6.3. Quản lý tuổi ngoại lệ

Theo dõi:

- Thời điểm phát hiện.
- Tuổi hiện tại.
- Số ngày làm việc tồn đọng.
- Mức độ và giá trị/số lượng ảnh hưởng.
- Owner và nhóm phụ thuộc.
- Hạn xử lý và lần cập nhật gần nhất.
- Có vượt SLA hoặc tái diễn không.

Ngoại lệ cũ cần được ưu tiên dựa trên tác động, không chỉ dựa trên số lượng. Một lỗi nhỏ lặp lại hằng ngày có thể chỉ ra nguyên nhân gốc chưa được sửa.

### 6.4. Quy tắc đóng ngoại lệ

Chỉ đóng khi:

1. Nguyên nhân đã được xác định hoặc có giải thích được chấp thuận.
2. Bản ghi/giao dịch đã được sửa, đảo, replay hoặc xử lý theo phê duyệt.
3. Không còn duplicate hoặc trạng thái lửng.
4. Đối soát lại theo khóa và tổng đã đạt.
5. Bằng chứng trước/sau được lưu.
6. Process Owner hoặc control owner xác nhận.

Nếu cần điều chỉnh thủ công, phải có người duyệt, chứng từ tham chiếu và audit trail. Không sửa trực tiếp số dư để làm báo cáo khớp.

## 7. Tổ chức Hypercare và trách nhiệm

### 7.1. Các vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Hypercare Lead | Điều phối daily review, ưu tiên và escalation |
| Business Process Owner | Xác nhận trạng thái nghiệp vụ và chấp nhận kết quả |
| Finance Controller | Đối soát GL, AR, AP, tiền và số dư |
| Warehouse Lead | Đối soát lượng, vị trí, issue/receipt và định giá |
| HR/Payroll Lead | Đối soát công, lương, tạm ứng và khoản phải trả |
| Integration Owner | Kiểm tra queue, mapping, retry và batch |
| Application Support | Điều tra ứng dụng, cấu hình, quyền và lỗi |
| Data/Migration Owner | Kiểm tra opening balance, mapping và dữ liệu chuyển đổi |
| Service Desk | Tiếp nhận, phân loại và cập nhật ticket người dùng |
| Incident Manager | Điều phối sự cố nghiêm trọng và truyền thông |

### 7.2. Daily reconciliation meeting

Cuộc họp hằng ngày nên tập trung vào quyết định:

1. Các control nào đã hoàn tất và ai xác nhận?
2. Chênh lệch nào mới xuất hiện?
3. Ngoại lệ nào đã vượt SLA hoặc có nguy cơ ảnh hưởng thanh toán/giao hàng/đóng sổ?
4. Có lỗi lặp lại hoặc nguyên nhân chung nào?
5. Giao dịch nào phải tạm dừng để tránh phát sinh thêm?
6. Ai chịu trách nhiệm và hạn xử lý là khi nào?
7. Có cần escalation lên steering committee hoặc vendor không?

Không biến cuộc họp thành việc đọc từng dòng log. Dashboard và exception register cần được chuẩn bị trước; cuộc họp dành cho phân tích, quyết định và gỡ phụ thuộc.

### 7.3. Liên kết Incident, Problem và Change

- **Incident:** khôi phục dịch vụ hoặc quy trình bị gián đoạn.
- **Problem:** điều tra nguyên nhân gốc của lỗi lặp lại.
- **Change:** triển khai sửa cấu hình, mapping, code hoặc quy trình có kiểm soát.

Một incident có thể đóng khi dịch vụ được khôi phục, nhưng problem vẫn mở để xử lý nguyên nhân gốc. Nếu thay đổi mapping để sửa dữ liệu, cần change record, kiểm thử và đối soát sau thay đổi. Không tự sửa production trong lúc war-room mà không có người phê duyệt theo chính sách.

## 8. Báo cáo đối soát hằng ngày

### 8.1. Cấu trúc daily reconciliation pack

Mỗi ngày nên có:

- Ngày nghiệp vụ, giờ chốt và timezone.
- Môi trường, pháp nhân và miền nghiệp vụ.
- Nguồn dữ liệu, thời điểm extract và watermark.
- Số dư đầu kỳ, phát sinh và số dư cuối kỳ.
- Tổng số bản ghi và tổng giá trị nguồn/ERP.
- Số lượng Matched, Source-only, ERP-only, Pending, Rejected, Duplicate và Mismatch.
- Danh sách ngoại lệ và tuổi.
- Severity, owner, due date và trạng thái.
- Bằng chứng đối soát và chữ ký xác nhận.
- Các quyết định, escalation và rủi ro chuyển sang ngày sau.

### 8.2. Mẫu bảng control

| Control ID | Miền | Nguồn | ERP | Kết quả | Ngoại lệ | Owner |
|---|---|---:|---:|---|---:|---|
| REC-SALES | Bán hàng | Count/value nguồn | Count/value ERP | Matched/Mismatch | Số dòng | Sales/AR |
| REC-AP | Phải trả | Invoice/receipt nguồn | AP/GRIR ERP | Matched/Mismatch | Số dòng | AP/Procurement |
| REC-INV | Kho | Số lượng/giá trị WMS | Số lượng/giá trị ERP | Matched/Mismatch | SKU/kho | Warehouse |
| REC-GL | Sổ cái | Subledger | GL | Matched/Mismatch | Tài khoản | Finance |
| REC-BANK | Ngân hàng | Sao kê | Cashbook/GL | Matched/Mismatch | Giao dịch | Treasury |
| REC-INT | Tích hợp | Message nguồn | Message/Document đích | Matched/Pending/Rejected | Message ID | Integration |

Giá trị trong bảng là mẫu cấu trúc. Báo cáo thực tế cần ghi số cụ thể, đơn vị tiền tệ và phạm vi; không để nhãn chung “Matched” thay cho bằng chứng.

### 8.3. Ví dụ đối soát batch bán hàng

Ví dụ minh họa một batch nguồn có 120 hóa đơn với tổng giá trị 1.260 triệu đồng:

| Trạng thái | Số hóa đơn | Giá trị |
|---|---:|---:|
| Đã ghi nhận và khớp ERP | 118 | 1.235 triệu |
| Bị từ chối do mapping | 1 | 15 triệu |
| Đang xử lý trong queue | 1 | 10 triệu |
| **Tổng nguồn** | **120** | **1.260 triệu** |

Kiểm tra: 118 + 1 + 1 = 120; 1.235 + 15 + 10 = 1.260 triệu đồng.

Kết quả này chưa phải hoàn tất toàn bộ batch: một hóa đơn bị từ chối cần sửa mapping và một hóa đơn đang xử lý cần theo dõi đến trạng thái cuối. Không gửi lại toàn bộ 120 hóa đơn. Chỉ xử lý hai ngoại lệ theo message ID/idempotency key, sau đó đối chiếu lại để mỗi hóa đơn nguồn có đúng một chứng từ đích.

### 8.4. Ví dụ đối chiếu ngân hàng

Ví dụ số dư sao kê ngân hàng là 508 triệu đồng; sổ tiền ERP là 520 triệu đồng. Có khoản tiền đang chuyển vào 12 triệu đồng đã ghi nhận ở sổ nhưng chưa xuất hiện trên sao kê tại thời điểm chốt:

\[
\text{Số dư sao kê} + \text{Tiền đang chuyển}
= 508 + 12 = 520 \text{ triệu đồng}
\]

Đây là chênh lệch thời điểm có thể giải thích nếu khoản 12 triệu có chứng từ và bằng chứng hợp lệ. Nếu khoản này không xuất hiện ở sao kê vào ngày tiếp theo, phải mở ngoại lệ và điều tra; không để khoản đang chuyển tồn tại vô thời hạn.

## 9. Công cụ, dashboard và bằng chứng

### 9.1. Dashboard Hypercare

Dashboard nên cho phép lọc theo ngày, pháp nhân, phân hệ, nguồn và mức độ:

- Tổng giao dịch nhận vào và hoàn tất.
- Tỷ lệ đối soát khớp theo số lượng và giá trị.
- Source-only, ERP-only, duplicate và rejected.
- Queue depth, oldest age và batch watermark.
- Số dư đầu kỳ/phát sinh/cuối kỳ.
- Số ngoại lệ theo severity và tuổi.
- Incident mở, SLA breach và lỗi tái diễn.
- Tình trạng job, tích hợp và dịch vụ phụ thuộc.

Không chỉ hiển thị một tỷ lệ tổng hợp. Người dùng cần drill-down tới exception ID, business key và bằng chứng.

### 9.2. Lưu bằng chứng

Bằng chứng nên gồm:

- Snapshot nguồn và ERP tại cùng cửa sổ.
- File/control report và query reference.
- Manifest, batch ID, message ID và correlation ID.
- Danh sách chứng từ khớp và không khớp.
- Báo cáo subledger–GL, inventory và bank reconciliation.
- Exception register và lịch sử xử lý.
- Change/incident/problem ID liên quan.
- Người lập, người kiểm tra và thời điểm ký.

Không lưu dữ liệu nhạy cảm ngoài nơi được phê duyệt. Tệp đối soát có thể chứa thông tin khách hàng, tài khoản ngân hàng, giá, lương hoặc dữ liệu cá nhân; cần phân quyền, masking và retention phù hợp.

### 9.3. Lưu vết thay đổi

Khi số liệu ngày trước thay đổi do giao dịch đến muộn hoặc điều chỉnh:

- Giữ bản báo cáo đã phát hành.
- Tạo phiên bản mới và ghi lý do thay đổi.
- Ghi transaction ID, ngày chứng từ và ngày ghi sổ.
- Liên kết change/incident/exception.
- Nêu rõ ảnh hưởng đến số dư và báo cáo quản trị.

Không âm thầm ghi đè daily pack đã được ký.

## 10. Quy trình xử lý một chênh lệch điển hình

### 10.1. Tình huống

Nguồn bán hàng gửi một hóa đơn, hệ thống tích hợp báo nhận thành công nhưng ERP chưa có chứng từ AR. Dashboard cho thấy message ở trạng thái retry.

### 10.2. Các bước điều tra

1. Ghi exception ID và source invoice ID.
2. Lấy message ID, correlation ID và batch ID.
3. Kiểm tra watermark và thời điểm nguồn gửi.
4. Tìm log/trace ở gateway, adapter và ERP endpoint.
5. Xác định message bị lỗi mapping, validation hay timeout.
6. Tra cứu ERP theo business key để chắc chắn chưa tạo chứng từ.
7. Xác định các message cùng mapping có bị ảnh hưởng.
8. Gán Integration Owner và Data Owner, đặt hạn xử lý.

### 10.3. Sửa và đóng

- Sửa mapping theo change control.
- Test trên môi trường được phép và xác nhận đối tượng đích.
- Replay đúng message bị lỗi với idempotency key gốc.
- Xác nhận một source invoice tạo đúng một ERP invoice.
- Đối chiếu khách hàng, tiền, thuế, kỳ và trạng thái.
- Cập nhật exception register và daily pack.
- Process Owner xác nhận trước khi đóng.

Nếu ERP đã tạo chứng từ nhưng phản hồi bị timeout, không replay như một giao dịch mới. Tra cứu chứng từ hiện có và trả kết quả theo khóa idempotency.

## 11. Tiêu chí giảm cường độ và kết thúc Hypercare

### 11.1. Không kết thúc chỉ vì hết số ngày hỗ trợ

Hypercare nên kết thúc khi hệ thống và đội vận hành đạt trạng thái ổn định theo tiêu chí đã thống nhất, không chỉ vì đã qua một mốc thời gian cố định.

Các tiêu chí có thể gồm:

- Các control đối soát trọng yếu hoàn tất ổn định trong số ngày làm việc liên tiếp do dự án phê duyệt.
- Không còn sai lệch Critical hoặc High chưa có phương án được chấp thuận.
- Ngoại lệ còn lại có owner, hạn xử lý và được đơn vị nghiệp vụ chấp nhận.
- Tỷ lệ giao dịch thành công và thời gian xử lý đạt SLO/SLA đã thống nhất.
- Không còn backlog tích hợp vượt giới hạn hoặc message dead-letter chưa xử lý.
- Số dư AR/AP/GL, tồn kho, tiền và các miền đã go-live được đối chiếu.
- Quy trình backup/restore, quyền, monitoring và escalation đã được kiểm chứng.
- Service Desk và đội vận hành thường trực đã nhận tài liệu, runbook và quyền phù hợp.
- Vendor/project team đã bàn giao defect, known issue và problem còn mở.
- Business Owner ký xác nhận vận hành ổn định.

### 11.2. Giảm cường độ hỗ trợ

Có thể chuyển từ war-room hằng ngày sang nhịp hỗ trợ nhẹ hơn khi:

- Các đối soát trọng yếu không còn chênh lệch chưa giải thích.
- Incident nghiêm trọng đã được đóng hoặc có kế hoạch được phê duyệt.
- Người dùng chủ chốt có thể xử lý tác vụ thường ngày.
- Đội vận hành tiếp nhận được ticket và thực hiện runbook.
- Không có lỗi tái diễn không kiểm soát.

Giảm cường độ không có nghĩa ngừng đối soát. Các kiểm soát tài chính, kho và dữ liệu tiếp tục theo lịch vận hành bình thường.

### 11.3. Hồ sơ bàn giao

- Daily reconciliation pack và exception register.
- Danh sách incident/problem/change còn mở.
- Dashboard, alert và runbook.
- Ma trận owner, SLA và escalation.
- Tài liệu mapping và nguồn dữ liệu chuẩn.
- Bằng chứng đối soát số dư và giao dịch chuyển đổi.
- Known errors, workaround và rủi ro được chấp nhận.
- Biên bản bàn giao và chữ ký Business/IT Operations.

## 12. Bộ kiểm thử và tiêu chí nghiệm thu đối soát

### 12.1. Bộ kiểm thử tối thiểu

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **HYP-01** | Chốt dữ liệu ngày theo timezone đã thống nhất | Có cutoff, watermark và snapshot nguồn/ERP |
| **HYP-02** | So nguồn với ERP theo business key | Mỗi giao dịch có trạng thái đối soát |
| **HYP-03** | Tổng số lượng khớp nhưng hai khách hàng bị hoán đổi | Phát hiện Key mismatch, không kết luận matched |
| **HYP-04** | Giao dịch source-only vượt thời gian xử lý | Tạo exception, owner và hạn |
| **HYP-05** | Message pending còn trong SLA | Theo dõi tuổi, chưa phân loại nhầm là mất dữ liệu |
| **HYP-06** | Một message được gửi lặp | Phát hiện duplicate hoặc xử lý idempotent |
| **HYP-07** | AR/AP subledger so với GL | Tổng và tài khoản đối chiếu khớp hoặc có bridge |
| **HYP-08** | Tồn đầu + nhập − xuất ± điều chỉnh | Tồn cuối đúng theo SKU/kho/vị trí |
| **HYP-09** | WMS issue không có ERP goods issue | Phát hiện thiếu chứng từ và giao owner |
| **HYP-10** | Payment file đã nhận nhưng chưa có bank confirmation | Chưa đánh dấu đã thanh toán |
| **HYP-11** | Bank statement khác cashbook do tiền đang chuyển | Có chứng từ timing difference và theo dõi đến ngày sau |
| **HYP-12** | Bảng công/lương và khoản phải trả | Đối chiếu dữ liệu duyệt, payroll, GL và payment |
| **HYP-13** | Opening balance và phát sinh sau go-live | Không cộng lặp số dư chuyển đổi |
| **HYP-14** | Giao dịch offline sau cutoff | Nhập một lần sau mở hệ thống, không đưa vào snapshot cũ |
| **HYP-15** | Mapping thiếu đối tượng | Đưa vào Unmapped, không tự chọn mã gần giống |
| **HYP-16** | Retry sau timeout khi ERP đã commit | Tra cứu kết quả cũ, không tạo chứng từ trùng |
| **HYP-17** | Điều chỉnh làm thay đổi daily pack đã ký | Tạo version mới và lưu lịch sử |
| **HYP-18** | Ngoại lệ Critical không có owner | Không cho đóng daily control |
| **HYP-19** | Ngoại lệ vượt SLA | Escalate theo ma trận trách nhiệm |
| **HYP-20** | Đóng ngoại lệ sau replay | Có bằng chứng đối soát lại và xác nhận Process Owner |
| **HYP-21** | Kiểm tra tuổi queue và dead-letter | Dashboard và alert phản ánh đúng trạng thái |
| **HYP-22** | Kết thúc Hypercare | Đủ tiêu chí ổn định, bàn giao và sign-off |

### 12.2. Tiêu chí nghiệm thu

Quy trình đối soát hằng ngày đạt yêu cầu khi:

- Có phạm vi, cutoff, timezone, nguồn chuẩn và owner cho từng control.
- Có snapshot và watermark cho nguồn và ERP.
- Đối chiếu theo khóa, số lượng, giá trị, trạng thái và thời gian.
- Phân biệt Matched, Pending, Source-only, ERP-only, Duplicate và Mismatch.
- Có kiểm soát opening balance và giao dịch chuyển tiếp.
- Các miền tài chính, kho, ngân hàng, nhân sự và tích hợp đã go-live có báo cáo phù hợp.
- Mọi ngoại lệ có ID, severity, owner, due date và bằng chứng đóng.
- Sai lệch trọng yếu không bị che bởi tolerance hoặc tổng tiền khớp.
- Daily pack có người lập, người kiểm tra và Process Owner xác nhận.
- Có quy trình escalation, incident/problem/change và runbook.
- Điều kiện giảm cường độ/kết thúc Hypercare được phê duyệt và có biên bản bàn giao.

## 13. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ so tổng tiền | Bỏ sót sai đối tác hoặc sai chứng từ | Match theo khóa và thuộc tính |
| Không thống nhất cutoff | Chênh lệch do dữ liệu khác thời điểm | Ghi timezone, extract time và watermark |
| Coi message ACK là giao dịch hoàn tất | Chứng từ có thể chưa được ghi nhận | Kiểm tra trạng thái cuối trong ERP |
| Gộp Pending với Source-only | Bỏ sót giao dịch thực sự bị kẹt | Theo dõi age và SLA |
| Gửi lại toàn bộ batch | Tạo duplicate | Replay theo message ID/idempotency key |
| Cộng lại opening balance mỗi ngày | Số dư tăng sai | Dùng closing hôm trước làm opening hôm sau |
| Coi biên nhận tệp ngân hàng là đã trả | Tất toán công nợ quá sớm | Chờ bank confirmation/statement |
| Sửa số dư trực tiếp để khớp | Mất audit và che nguyên nhân | Chứng từ điều chỉnh được phê duyệt |
| Không theo dõi ngoại lệ cũ | Backlog tích lũy qua ngày | Exception aging và owner |
| Đóng Hypercare theo lịch | Bàn giao khi quy trình chưa ổn định | Dựa trên control, SLO và sign-off |
| Không lưu phiên bản báo cáo | Mất dấu thay đổi hồi tố | Giữ daily pack đã ký và version mới |

## 14. Bài tập thực hành và tự đối chiếu

### Bài 1 — Đối soát batch bán hàng

Nguồn có 120 hóa đơn tổng 1.260 triệu đồng. ERP có 118 hóa đơn đã khớp tổng 1.235 triệu; một hóa đơn 15 triệu bị từ chối do mapping; một hóa đơn 10 triệu còn trong queue.

**Yêu cầu:** Kiểm tra tổng, phân loại ngoại lệ và đề xuất hành động.

**Tự đối chiếu:** 118 + 1 + 1 = 120; 1.235 + 15 + 10 = 1.260 triệu. Không gửi lại toàn bộ batch. Sửa mapping hóa đơn bị từ chối, theo dõi message đang queue đến trạng thái cuối và replay có kiểm soát theo ID; xác nhận mỗi nguồn tạo đúng một chứng từ đích.

### Bài 2 — Đối chiếu ngân hàng

Sao kê có số dư 508 triệu, cashbook ERP là 520 triệu. Có khoản tiền đang chuyển 12 triệu đã được ghi nhận ở sổ nhưng chưa lên sao kê tại thời điểm chốt.

**Yêu cầu:** Đánh giá chênh lệch và bằng chứng cần giữ.

**Tự đối chiếu:** 508 + 12 = 520 triệu. Đây là timing difference nếu có chứng từ và bằng chứng hợp lệ. Theo dõi khoản 12 triệu đến sao kê ngày sau; nếu chưa xuất hiện thì mở ngoại lệ, không để treo vô thời hạn.

### Bài 3 — Tổng khớp nhưng đối tượng sai

Nguồn có AR-A = 80 và AR-B = 50. ERP có BP-A = 50 và BP-B = 80.

**Yêu cầu:** Có thể đánh dấu matched vì tổng đều bằng 130 không? Vì sao?

**Tự đối chiếu:** Không. BP-A lệch −30 và BP-B lệch +30 theo quy ước đích trừ nguồn. Đây là Key mismatch; cần sửa mapping và đối soát theo từng chứng từ/đối tác.

### Bài 4 — Opening balance và giao dịch sau cutoff

Snapshot opening được chốt lúc 20:00. Một giao dịch offline phát sinh lúc 21:55 trong thời gian gián đoạn.

**Yêu cầu:** Giao dịch thuộc snapshot opening hay phát sinh sau go-live? Xử lý thế nào?

**Tự đối chiếu:** Không thuộc snapshot 20:00. Ghi vào sổ theo dõi offline, kiểm tra chưa có trong ERP và nhập đúng một lần sau khi được phép mở giao dịch; giữ tham chiếu nguồn–đích.

### Bài 5 — Điều kiện kết thúc Hypercare

Dashboard kỹ thuật xanh nhưng còn một batch dead-letter tài chính, hai ngoại lệ sai đối tác và chưa có người vận hành nhận runbook.

**Yêu cầu:** Có thể kết thúc Hypercare không?

**Tự đối chiếu:** Chưa. Cần xử lý hoặc có quyết định ngoại lệ được phê duyệt cho batch và sai đối tác; đối soát lại; bàn giao runbook, owner, SLA và escalation; Business Owner/IT Operations ký xác nhận. Dashboard xanh không thay thế kiểm soát nghiệp vụ.

## Ghi nhớ

Đối soát hằng ngày trong Hypercare phải nối số dư đầu kỳ, phát sinh mới, trạng thái giao dịch và số dư cuối kỳ trong cùng phạm vi và thời điểm chốt. Đối chiếu theo khóa, số lượng, giá trị, trạng thái và thời gian; tổng tiền khớp chưa đủ chứng minh dữ liệu đúng. Mỗi ngoại lệ cần ID, severity, owner, hạn xử lý và bằng chứng đóng. Chỉ replay giao dịch sau khi kiểm tra trạng thái gốc và dùng cơ chế chống trùng. **Hypercare chỉ kết thúc khi các kiểm soát trọng yếu ổn định, ngoại lệ được quản lý, đội vận hành nhận đủ runbook và chủ quy trình xác nhận hệ thống sẵn sàng vận hành thường xuyên.**
