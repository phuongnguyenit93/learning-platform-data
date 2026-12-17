# Kiểm tra chứng từ mở bằng tình huống tiếp tục xử lý sau di chuyển

## 1. Vì sao chứng từ mở cần được kiểm tra riêng sau di chuyển?

Khi ERP mới bắt đầu vận hành, nhiều giao dịch đã được tạo ở hệ thống cũ nhưng chưa hoàn tất: hóa đơn chưa thu tiền, hóa đơn nhà cung cấp chưa thanh toán, đơn mua mới nhận một phần, đơn bán chưa giao hết, hàng đang giữ kiểm tra chất lượng hoặc tài sản còn khấu hao. Những giao dịch này được gọi chung là **chứng từ mở (open documents/open items)**. Chúng phải tiếp tục được xử lý trong ERP mới như một phần của quy trình đang diễn ra, không thể chỉ chuyển số dư tổng rồi bỏ mất trạng thái và quan hệ chứng từ.

Chứng từ mở khác dữ liệu lịch sử đã đóng. Một hóa đơn đã thanh toán đủ có thể chỉ cần lưu để tra cứu; một hóa đơn còn nợ phải tiếp tục xuất hiện trong công nợ, tuổi nợ, nhắc thu và quy trình thanh toán. Một đơn mua đã nhận một phần cần giữ đúng số lượng đã nhận, số lượng còn mở, lần giao và tham chiếu hàng nhận. Nếu chỉ chuyển tổng tiền hoặc tổng số lượng, người dùng có thể không biết phải tiếp tục xử lý phần nào.

Trong dịch vụ **ERP_IMPLEMENTATION**, kiểm tra chứng từ mở nối trực tiếp di chuyển dữ liệu với vận hành sau cutover. Bài này tập trung vào việc giữ đúng định danh, đối tác, số tiền, số lượng, trạng thái, ngày đến hạn và liên kết chứng từ; kiểm tra sổ phụ với sổ cái; tái hiện lỗi ánh xạ có thể làm tổng số vẫn cân nhưng giao dịch thuộc sai đối tượng; và quyết định tiếp tục hay hoãn chuyển đổi dựa trên thời gian khôi phục thực tế.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt chứng từ mở, số dư mở và dữ liệu lịch sử đã đóng.
2. Xác định các thuộc tính phải bảo toàn khi chuyển AR, AP, tồn kho, tài sản và tiền gửi.
3. Đối soát theo đối tác, chứng từ, hạn thanh toán, tài khoản và số tiền thay vì chỉ so tổng.
4. Phát hiện lỗi hoán đổi khóa dù tổng công nợ và bảng cân đối thử vẫn khớp.
5. Chạy lại migration trên môi trường thử mà không nạp trùng dữ liệu.
6. Kiểm tra thứ tự phụ thuộc khi master data bị từ chối.
7. Tính mốc quyết định cuối dựa trên thời gian sửa, xác minh và phục hồi.
8. Bàn giao bằng chứng kỹ thuật, xác nhận nghiệp vụ và quyết định dự án sau cutover.

## 2. Chứng từ mở, số dư mở và dữ liệu lịch sử

Ba khái niệm này liên quan nhưng không thay thế cho nhau:

| Khái niệm | Ý nghĩa | Cách xử lý khi chuyển ERP |
| --- | --- | --- |
| **Chứng từ mở (open document)** | Giao dịch chưa hoàn tất hoặc còn nghĩa vụ cần xử lý | Chuyển chi tiết và trạng thái để tiếp tục quy trình |
| **Khoản mục mở (open item)** | Khoản phải thu/phải trả hoặc khoản đối chiếu còn chưa tất toán | Giữ đối tác, chứng từ, số dư còn lại, hạn và thông tin thanh toán |
| **Số dư mở (opening balance)** | Số dư tài khoản tại thời điểm chuyển đổi | Nạp/ghi nhận theo thiết kế sổ cái và sổ phụ, tránh ghi trùng |
| **Dữ liệu lịch sử đã đóng** | Giao dịch hoàn tất, chỉ cần tra cứu hoặc phục vụ kiểm toán | Chuyển theo phạm vi lịch sử, archive hoặc lưu trữ riêng |
| **Giao dịch phát sinh sau snapshot** | Giao dịch xảy ra sau thời điểm chốt nguồn | Xử lý trong delta hoặc trên hệ thống được chọn sau khi mở lại |

Ví dụ, hai hóa đơn phải thu còn mở có thể tạo tổng công nợ 130 triệu đồng. Nạp hai hóa đơn chi tiết giúp ERP mới tiếp tục theo dõi từng khách hàng và hạn thanh toán. Nếu chỉ nạp một số dư tổng 130 triệu đồng mà không có open items, hệ thống có thể cân sổ cái nhưng không có đủ thông tin để nhắc nợ hoặc đối chiếu khoản thu.

Ngược lại, nếu nạp hai open items và công cụ migration tự tạo bút toán vào tài khoản đối chiếu AR, sau đó lại nạp thêm số dư tổng AR 130 triệu đồng, công nợ có thể bị ghi nhận hai lần. Cần biết rõ công cụ nạp chi tiết có tạo bút toán sổ cái hay không.

## 3. Những thuộc tính phải bảo toàn trên chứng từ mở

Một chứng từ mở không chỉ là một số tiền. Tối thiểu cần bảo toàn các nhóm thuộc tính sau:

| Nhóm | Thuộc tính cần giữ | Tại sao quan trọng |
| --- | --- | --- |
| Định danh | Source system, source key, target key, document number | Truy vết, chống trùng và tra cứu |
| Đối tượng | Customer/vendor/business partner, pháp nhân, site | Gắn đúng nghĩa vụ với đúng đối tác |
| Giá trị | Currency, original amount, remaining amount, tax, discount | Thu đúng/chi đúng và đối soát |
| Thời gian | Document date, posting date, due date, baseline date | Tuổi nợ, kỳ kế toán và cut-off |
| Trạng thái | Open, partial, blocked, disputed, on hold | Tiếp tục đúng bước nghiệp vụ |
| Quan hệ | PO, GR, SO, delivery, invoice, payment, credit note | Giữ liên kết đầu-cuối |
| Phân loại | Account, cost center, profit center, tax code | Báo cáo và hạch toán đúng |
| Đơn vị | UOM, quantity, lot, serial, warehouse, location | Quản lý tồn và giao nhận |
| Kiểm soát | Approval status, hold reason, owner, audit | Bảo toàn kiểm soát nội bộ |
| Nguồn gốc | Snapshot ID, migration run, mapping version | Giải thích dữ liệu sau chuyển đổi |

Không phải mọi loại chứng từ đều có đủ các trường trên. Mapping specification cần nêu rõ trường nào bắt buộc, trường nào được phép null và trường nào phải lấy từ nguồn phụ trợ. Không tự điền giá trị không có căn cứ chỉ để vượt validation.

## 4. Phạm vi chứng từ mở theo miền nghiệp vụ

### 4.1. Phải thu (Accounts Receivable – AR)

Các khoản AR cần tiếp tục thu tiền hoặc đối chiếu:

- Hóa đơn khách hàng chưa thu đủ.
- Hóa đơn đã thu một phần và còn số dư.
- Khoản phải thu quá hạn hoặc đang tranh chấp.
- Credit note hoặc khoản điều chỉnh chưa phân bổ.
- Khoản thu chưa phân bổ cho hóa đơn.

Thuộc tính trọng yếu: customer/business partner, pháp nhân, số chứng từ, ngày chứng từ, ngày đến hạn, số tiền gốc, số dư còn lại, tiền tệ, điều khoản thanh toán, trạng thái tranh chấp/hold và quan hệ với khoản thu.

### 4.2. Phải trả (Accounts Payable – AP)

Các khoản AP cần tiếp tục thanh toán:

- Hóa đơn nhà cung cấp chưa thanh toán.
- Hóa đơn thanh toán một phần.
- Hóa đơn bị giữ do thiếu chứng từ hoặc chênh lệch.
- Khoản ứng trước và khoản chưa phân bổ.
- Credit note chưa đối trừ.

Thuộc tính trọng yếu: supplier/business partner, pháp nhân, invoice number, ngày chứng từ, hạn thanh toán, số dư còn lại, tiền tệ, payment terms, payment block, trạng thái đối chiếu PO–GR–Invoice và tham chiếu thanh toán.

### 4.3. Mua hàng và bán hàng

Đơn mua/đơn bán có thể mở một phần. Cần giữ:

- Số lượng đặt, đã giao/nhận, đã hủy và còn mở.
- Đơn vị tính và hệ số quy đổi.
- Ngày giao dự kiến, địa điểm, kho và điều khoản.
- Trạng thái duyệt, giao một phần, trả hàng hoặc đóng dòng.
- Quan hệ với lần giao, phiếu nhận, hóa đơn và thanh toán.

Không chuyển một PO đã nhận một phần thành PO mới có toàn bộ số lượng ban đầu; điều đó có thể làm nhận hàng hoặc ghi nhận chi phí trùng.

### 4.4. Tồn kho và chất lượng

Tồn kho mở tại thời điểm snapshot cần giữ theo đúng grain của ERP đích: sản phẩm, kho, vị trí, lô/serial, trạng thái chất lượng và đơn vị tính. Hàng QC Hold không được chuyển thành Available chỉ vì đích không có trạng thái nguồn tương ứng; phải có mapping hoặc quyết định nghiệp vụ.

### 4.5. Tài sản cố định

Tài sản còn hoạt động cần giữ mã tài sản, nguyên giá, hao mòn lũy kế, giá trị còn lại, ngày đưa vào sử dụng, thời gian khấu hao, phương pháp, kỳ khấu hao và pháp nhân. Giá trị còn lại không thay thế cho nguyên giá và hao mòn lũy kế.

### 4.6. Tiền gửi và khoản ngân hàng

Số dư tiền gửi cần đối chiếu với sao kê tại thời điểm chốt. Cần xác định giao dịch đang chuyển, khoản chưa ghi sổ, phí ngân hàng và khoản thu/chi sau snapshot. Không dùng số dư sau khi đã nhập giao dịch thử để thay cho số dư opening tại thời điểm snapshot.

## 5. Chốt thời điểm nguồn và phạm vi snapshot

Mọi đối soát trước/sau chuyển đổi phải dùng cùng một mốc thời gian và quy ước. Nếu nguồn tiếp tục phát sinh giao dịch sau snapshot mà không được ghi nhận thành delta, dữ liệu đích sẽ không khớp ngay cả khi mapping đúng.

### 5.1. Thông tin snapshot cần ghi

- Ngày, giờ, múi giờ và người xác nhận.
- Phạm vi pháp nhân, module và đối tượng.
- Trạng thái freeze giao dịch.
- Tác vụ nền, batch, giao diện và API đã dừng hay còn chạy.
- Snapshot ID, backup/restore point và checksum/manifest nếu có.
- Số dư nguồn theo tài khoản, đối tác, kho và loại tiền.
- Danh sách giao dịch đang xử lý hoặc phát sinh sau snapshot.

### 5.2. Phân biệt snapshot với giao dịch sau chốt

Một giao dịch xảy ra sau thời điểm snapshot không được cộng ngược vào ảnh chốt. Nó phải được ghi nhận trong delta hoặc được nhập đúng một lần sau khi hệ thống được chọn mở lại. Nếu hệ thống cũ được mở lại vì hoãn cutover, giao dịch tiếp tục trên hệ thống cũ; nếu ERP mới được phê duyệt mở, giao dịch được nhập trên ERP mới. Không để cả hai hệ thống cùng ghi nhận một giao dịch mà không có quy tắc phân định.

### 5.3. Freeze không có nghĩa mọi hoạt động đều dừng tuyệt đối

Có thể vẫn phát sinh đơn ngoại tuyến, chứng từ giấy hoặc giao dịch khẩn cấp trong thời gian freeze. Cần sổ đăng ký giao dịch ngoại tuyến với ID duy nhất, thời điểm, người ghi nhận, chứng từ nguồn và trạng thái đã nhập vào hệ thống nào. Sau khi mở lại, đối chiếu sổ này để bảo đảm mỗi giao dịch được nhập đúng một lần.

## 6. Đối soát theo nhiều cấp, không chỉ theo tổng

Đối soát tổng giúp xác nhận mức cân bằng chung nhưng không phát hiện được mọi lỗi. Một khoản phải thu có thể bị gắn nhầm khách hàng, trong khi tổng AR và bảng cân đối thử vẫn giữ nguyên.

### 6.1. Các cấp đối soát

| Cấp | Đối chiếu | Ví dụ |
| --- | --- | --- |
| Tổng thể | Tổng số lượng và tổng giá trị nguồn/đích | Tổng AR 130 triệu |
| Tài khoản | Số dư theo tài khoản GL | AR control account, AP control account |
| Pháp nhân | Số dư theo company/legal entity | VN01 |
| Đối tác | Số dư theo customer/vendor | BP-A, BP-B, BP-C |
| Chứng từ | Source key, document number, invoice | AR-01, AR-02 |
| Hạn thanh toán | Due date, aging bucket, overdue status | AR-01 quá hạn, AR-02 chưa đến hạn |
| Hàng hóa | SKU, kho, vị trí, lô, serial, trạng thái | PL1/K01/M01/L01 |
| Tài sản | Asset ID, nguyên giá, hao mòn, giá trị còn lại | TS-01 |
| Ngân hàng | Bank account và sao kê | NH-01 |
| Quy trình | Khả năng tiếp tục thu, chi, giao, nhận hoặc khấu hao | Ghi nhận khoản thu thử |

### 6.2. Quy ước chênh lệch

Trong bài này, dùng quy ước:

\[
\text{Variance} = \text{Target} - \text{Source}
\]

Chênh lệch âm nghĩa là đích thấp hơn nguồn; chênh lệch dương nghĩa là đích cao hơn nguồn. Phải ghi rõ quy ước trong báo cáo để tránh hiểu nhầm dấu.

### 6.3. Kiểm tra theo khóa và thuộc tính

Với mỗi khoản mở, cần kiểm tra:

1. Có đúng một bản ghi cho source key trong phạm vi chuyển?
2. Target key có đúng đối tác/pháp nhân không?
3. Số tiền, tiền tệ và số dư còn lại có khớp không?
4. Ngày chứng từ và hạn thanh toán có khớp không?
5. Trạng thái mở/đã thu/đã trả/hold có đúng không?
6. Tài khoản đối chiếu và quan hệ chứng từ có đúng không?
7. Có thể tiếp tục nghiệp vụ trên ERP đích không?

Không chấp nhận lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong phạm vi bài thử, dù tổng số dư vẫn khớp.

## 7. Kiểm soát sổ phụ và sổ cái để tránh ghi trùng

### 7.1. AR/AP subledger và tài khoản đối chiếu

Khi nạp open items, hệ thống có thể tự tạo bút toán vào tài khoản đối chiếu AR/AP. Nếu đồng thời nạp tổng số dư tài khoản đối chiếu vào GL, cùng một nghĩa vụ có thể được ghi hai lần.

Cần xác định phương án migration:

- Nạp chi tiết open items và để hệ thống tạo số dư control account; hoặc
- Nạp số dư GL theo cơ chế riêng và nạp open items theo cách không tạo bút toán trùng, nếu sản phẩm hỗ trợ và quy trình đã được kiểm thử.

Không trộn hai cách. Sau nạp, tổng AR theo đối tác phải khớp AR control account; tổng AP theo nhà cung cấp phải khớp AP control account, theo cùng pháp nhân và tiền tệ.

### 7.2. Tài sản cố định

Nếu nạp hồ sơ tài sản vào subledger và hệ thống tạo bút toán, không nạp thêm một khoản giá trị còn lại tương ứng vào GL. Nếu GL được nạp riêng, cần đối chiếu nguyên giá và hao mòn lũy kế với sổ tài sản. Giá trị còn lại là hiệu số:

\[
\text{Net Book Value} = \text{Gross Cost} - \text{Accumulated Depreciation}
\]

### 7.3. Tồn kho

Nếu nạp số lượng và giá trị tồn theo đối tượng kho, công cụ có thể tạo bút toán inventory valuation. Không nạp thêm số dư tổng inventory vào GL mà không xác định cơ chế posting. Đối chiếu theo sản phẩm, kho, lô/trạng thái và tài khoản valuation.

### 7.4. Tiền gửi

Opening bank balance phải khớp số dư sao kê/đối chiếu tại snapshot. Nếu công cụ nạp bank balance đã ghi vào GL, không tạo thêm journal trùng. Giao dịch thu/chi phát sinh sau snapshot phải được ghi nhận theo delta hoặc sau khi mở hệ thống.

## 8. Kiểm tra tuổi nợ và khả năng tiếp tục thu/chi

### 8.1. AR aging

Tuổi nợ được tính dựa trên ngày đến hạn và ngày chốt theo quy tắc doanh nghiệp. Khi chuyển đổi, không chỉ giữ tổng tiền mà phải giữ:

- Customer/business partner.
- Invoice/source document.
- Due date và baseline date.
- Original amount và remaining amount.
- Currency, payment terms và dispute/hold.
- Các khoản thu đã phân bổ và chưa phân bổ.

Nếu ngày đến hạn bị chuyển sai, khoản chưa đến hạn có thể bị nhắc nợ quá sớm hoặc khoản quá hạn bị bỏ sót.

### 8.2. AP payment readiness

Với AP, cần giữ nhà cung cấp, pháp nhân, số hóa đơn, hạn thanh toán, payment terms, payment block và trạng thái đối chiếu. Một hóa đơn chưa thanh toán không đồng nghĩa đủ điều kiện thanh toán ngay; có thể đang bị hold hoặc thiếu xác nhận nhận hàng.

Nếu dữ liệu migration không cung cấp ngày đến hạn, không tự suy ra từ số tiền hoặc ngày chốt. Phải lấy invoice date, baseline date và payment terms từ nguồn có thẩm quyền hoặc ghi nhận ngoại lệ cần xử lý.

### 8.3. Kiểm thử nghiệp vụ

Sau migration, người dùng phải có thể:

- Mở đúng khoản công nợ theo đối tác và chứng từ.
- Xem đúng hạn thanh toán và trạng thái quá hạn.
- Ghi nhận khoản thu/chi một phần.
- Phân bổ khoản thanh toán đúng hóa đơn.
- Xem đúng số dư còn lại và báo cáo aging.
- Tiếp tục xử lý hold/dispute mà không mất lịch sử.

## 9. Kiểm tra tồn kho và chứng từ nhận hàng còn mở

### 9.1. Giữ đúng grain tồn kho

Tùy thiết kế ERP đích, khóa tồn có thể bao gồm pháp nhân, nhà máy, kho, vị trí, sản phẩm, lô, serial và trạng thái. Phải xác nhận ý nghĩa từng thành phần của khóa ghép; không tự tách chuỗi mã nếu chưa có data dictionary.

### 9.2. Số lượng và giá trị

Đối soát đồng thời:

- Số lượng theo đơn vị cơ sở.
- Đơn vị giao dịch và hệ số quy đổi.
- Giá trị tồn và phương pháp định giá.
- Trạng thái Available, QC Hold, Blocked hoặc In Transit.
- Lô/serial và hạn sử dụng nếu có.
- Quan hệ với PO, GR, delivery và inventory adjustment.

Một tổng số lượng khớp nhưng lô hoặc trạng thái sai vẫn là lỗi trọng yếu. Hàng đang QC Hold không được dùng để đáp ứng đơn xuất hàng nếu quy trình đích không cho phép.

### 9.3. Chứng từ nhận hàng một phần

Với PO đã nhận một phần, giữ số lượng đã đặt, đã nhận, bị từ chối, đã trả và còn mở. Sau migration, khi WMS gửi sự kiện nhận tiếp, hệ thống phải cộng đúng phần mới, không nhận lại số lượng đã chuyển. Dùng source document, delivery/event ID và quy tắc idempotency để chống trùng.

## 10. Kiểm tra tài sản cố định

### 10.1. Các giá trị phải phân biệt

- **Gross cost:** nguyên giá tài sản.
- **Accumulated depreciation:** hao mòn/khấu hao lũy kế.
- **Net book value:** giá trị còn lại tại ngày chốt.

Giá trị còn lại không phải một khoản cộng thêm vào nguyên giá. Cần kiểm tra hồ sơ tài sản, sổ cái, ngày đưa vào sử dụng, phương pháp khấu hao và kỳ khấu hao.

### 10.2. Sau khi nạp

- Mã tài sản đích liên kết đúng source key.
- Nguyên giá và hao mòn lũy kế khớp.
- Giá trị còn lại được tính đúng.
- Kỳ khấu hao tiếp theo và lịch sử khấu hao đúng.
- Tài sản không bị tạo trùng.
- Sổ tài sản khớp tài khoản nguyên giá và hao mòn trong GL.

Nếu thiếu ngày đưa vào sử dụng, thời gian hữu ích hoặc phương pháp khấu hao, cần yêu cầu owner xác nhận; không tự đặt để hệ thống tự tính.

## 11. Kiểm tra tiền gửi và sao kê ngân hàng

Số dư ngân hàng phải được xác nhận theo đúng bank account và thời điểm snapshot. Kiểm tra:

- Bank account nguồn và mã tài khoản đích.
- Số dư theo sao kê đã đối chiếu.
- Giao dịch đã ghi sổ nhưng chưa xuất hiện trên sao kê.
- Giao dịch trên sao kê chưa ghi sổ.
- Khoản chuyển tiền đang đi hoặc đang nhận.
- Phí ngân hàng và chênh lệch tỷ giá nếu có.

Nếu có giao dịch thu tiền thử sau khi nạp, số dư bank trong bản sao thử sẽ thay đổi. Không dùng số dư đã bao gồm giao dịch thử làm opening balance tại thời điểm chốt nguồn.

## 12. Bài thực hành CD-09: diễn tập chuyển đổi và quyết định vận hành

### 12.1. Phạm vi và dữ liệu đầu vào

**Mã tình huống:** chuyen-doi  
**Mã ca:** CD-09 · Diễn tập chuyển đổi và quyết định vận hành.

Công ty CT09 dùng VND, giờ Việt Nam. Nguồn được chốt lúc **20:00 ngày 30/09/2026**. Đích là môi trường thử có thể đặt lại. Các số tiền trong bảng dưới đây tính bằng **triệu đồng**. Bộ dữ liệu dùng để kiểm tra di chuyển đối tượng khi triển khai mới hoặc đối chiếu trước và sau chuyển đổi hệ thống.

Hai phương án có công cụ và nhật ký riêng. Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi. Phải giữ đúng công cụ và nhật ký của phương án đang diễn tập.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị (triệu VND) | Dữ kiện kiểm tra |
| --- | --- | --- | ---: | --- |
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Tình huống chỉ cho biết AP-01 chưa thanh toán, không cung cấp ngày đến hạn. Khi thực hành, không tự gán due date cho AP-01; cần lấy ngày hóa đơn, baseline date và payment terms từ nguồn có thẩm quyền nếu bài kiểm tra cần đánh giá lịch thanh toán.

### 12.2. Bảng cân đối thử tại snapshot

Bảng cân đối thử nguồn có:

| Bên | Khoản mục | Số tiền (triệu VND) |
| --- | --- | ---: |
| Nợ | Phải thu | 130 |
| Nợ | Tồn kho | 60 |
| Nợ | Nguyên giá tài sản | 120 |
| Nợ | Tiền gửi | 40 |
| **Tổng Nợ** |  | **350** |
| Có | Hao mòn lũy kế | 30 |
| Có | Phải trả | 70 |
| Có | Vốn | 250 |
| **Tổng Có** |  | **350** |

Hai bên đều bằng **350 triệu đồng**. Dòng tài sản trong bảng dữ liệu nguồn thể hiện giá trị còn lại **90 triệu đồng**; không ghi thêm 90 triệu vào sổ cái. Nguyên giá 120 trừ hao mòn lũy kế 30 bằng giá trị còn lại 90.

Nếu nhập các khoản mở đã tạo số dư tài khoản đối chiếu thì không nhập thêm số dư tổng tương ứng. Điều này đặc biệt quan trọng với AR/AP: tổng khoản mở AR là 130 và tổng khoản mở AP là 70. Cần xác định công cụ nạp chi tiết có tự tạo bút toán control account hay không.

### 12.3. Lỗi cần tái hiện ở lượt R1

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách **A-09** và **B-09** thành cùng khóa **09**. Bảng ánh xạ được sửa tay nhưng ghép nhầm:

- AR-01 (80 triệu, khách A-09) sang BP-B.
- AR-02 (50 triệu, khách B-09) sang BP-A.

R1 vẫn có hai khoản phải thu, tổng 130 triệu và sổ cái cân. Tuy nhiên, số dư theo đối tác bị hoán đổi:

| Đối tác | Nguồn đúng | Đích R1 | Chênh lệch đích − nguồn |
| --- | ---: | ---: | ---: |
| BP-A | 80 | 50 | **−30** |
| BP-B | 50 | 80 | **+30** |
| **Tổng** | **130** | **130** | **0** |

Khoản quá hạn thuộc khách A-09 bị chuyển sang BP-B; khoản chưa đến hạn của B-09 bị chuyển sang BP-A. Đây là lỗi định danh và tuổi nợ, dù tổng AR vẫn khớp. Không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử.

### 12.4. Yêu cầu xử lý giữa R1 và R2

1. Giữ nguyên nhật ký R1; không xóa hoặc sửa lịch sử để che lỗi.
2. Đánh dấu hai dòng sai và ghi rõ source key, target key sai và target key đúng.
3. Sửa bảng ánh xạ để AR-01 về BP-A và AR-02 về BP-B.
4. Dùng thủ tục đặt lại hoặc đảo hợp lệ trong môi trường thử trước lượt R2.
5. Không nạp chồng hai khoản mới lên dữ liệu R1 đang tồn tại.
6. Chạy lại cùng đầu vào ở R2; phải có đúng một dòng cho từng source key.
7. Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.

Trong một nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra đối tượng bị từ chối và thứ tự tải lại. Khi BP-B chưa hợp lệ, hệ thống đích phải từ chối master hoặc đưa vào lỗi theo cơ chế được thiết kế; AR-02 phụ thuộc BP-B không được nạp như một khoản mở hợp lệ. Sau khi bổ sung trường bắt buộc và xác nhận BP-B, nạp master trước rồi mới nạp AR-02. Nhánh kiểm thử lỗi này phải được cô lập khỏi baseline R2 đạt, không để lại bản ghi trùng.

### 12.5. Giao dịch thu tiền thử sau R2

Trong bản sao sau R2, thử thu **20 triệu đồng** cho AR-01. Kết quả mong đợi:

| Khoản | Trước giao dịch thử | Sau giao dịch thử |
| --- | ---: | ---: |
| AR-01 tại BP-A | 80 | **60** |
| AR-02 tại BP-B | 50 | **50** |
| Tổng AR | 130 | **110** |
| Tiền gửi NH-01 | 40 | **60** |

Giao dịch thu thử làm giảm AR-01 20 triệu và tăng tiền gửi NH-01 20 triệu. Đây là kiểm tra khả năng tiếp tục xử lý sau migration trong **bản sao thử**. Phải loại giao dịch thử khỏi biên bản số dư tại thời điểm chốt 20:00 ngày 30/09/2026.

## 13. Tự đối chiếu số liệu CD-09

### 13.1. Kiểm tra bảng cân đối thử

Tổng Nợ:

\[
130 + 60 + 120 + 40 = 350
\]

Tổng Có:

\[
30 + 70 + 250 = 350
\]

Chênh lệch:

\[
350 - 350 = 0
\]

### 13.2. Kiểm tra tài sản cố định

\[
120 - 30 = 90\ \text{triệu đồng}
\]

90 triệu là giá trị còn lại, không phải khoản nợ mới hoặc một khoản tài sản được cộng thêm vào nguyên giá trong bảng cân đối thử.

### 13.3. Kiểm tra tồn kho

\[
100\ \text{chiếc} \times 600.000\ \text{đồng/chiếc}
= 60.000.000\ \text{đồng}
= 60\ \text{triệu đồng}
\]

### 13.4. Kiểm tra lỗi hoán đổi R1

BP-A:

\[
50 - 80 = -30\ \text{triệu đồng}
\]

BP-B:

\[
80 - 50 = +30\ \text{triệu đồng}
\]

Tổng chênh lệch:

\[
-30 + 30 = 0
\]

Tổng bằng 0 không có nghĩa dữ liệu đúng; sai lệch theo từng đối tác vẫn phải xử lý.

### 13.5. Kiểm tra sau giao dịch thu thử

\[
80 - 20 = 60\ \text{triệu đồng (AR-01 còn lại)}
\]

\[
40 + 20 = 60\ \text{triệu đồng (tiền gửi NH-01)}
\]

AR-02 vẫn là 50 triệu. Tổng AR trong bản sao thử sau thu tiền là 110 triệu. Không dùng các số sau giao dịch thử làm số dư opening tại snapshot.

## 14. Đồng hồ diễn tập và quyết định hoãn cutover

### 14.1. Lịch và bằng chứng

| Giờ Việt Nam | Mốc | Bằng chứng cần có |
| --- | --- | --- |
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn và xác nhận bản phục hồi | Biên bản freeze, snapshot, số dư nguồn và restore point |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc của phương án thử | Run log, mapping version, số dòng và lỗi |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi | Báo cáo R1 theo BP, source key, due date và variance |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút, kiểm chứng lại mất 20 phút | Estimate, người thực hiện và điều kiện xác minh |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ | Go/No-Go và trạng thái mở hệ thống |

### 14.2. Tính mốc quyết định cuối

Quay lui cần:

- 45 phút khôi phục.
- 15 phút xác minh.
- 15 phút dự phòng.

Tổng thời gian cần dành cho quay lui:

\[
45 + 15 + 15 = 75\ \text{phút}
\]

Hạn đưa hệ thống trở lại phục vụ là 00:00 ngày 01/10. Vì vậy, mốc quyết định cuối để còn đủ thời gian khôi phục và xác minh là **22:45 ngày 30/09**.

Nếu tiếp tục theo ước lượng tại 22:10:

\[
22{:}10 + 40\ \text{phút} + 20\ \text{phút}
= 23{:}10
\]

R2 chỉ được xác nhận lúc 23:10. Khi đó đã qua mốc quyết định cuối 22:45; không còn đủ 75 phút để khôi phục, xác minh và dự phòng trước 00:00. Nếu đợi tới 23:10 mới bắt đầu quay lui, thời gian 75 phút sẽ kết thúc lúc 00:25, trễ hạn 25 phút.

### 14.3. Quyết định đúng trong lượt R1

Trưởng vận hành báo không còn đủ cửa sổ dự phòng. Chủ nghiệp vụ không ký số liệu R1 vì khoản AR-01 và AR-02 đang gắn sai đối tác. Ban chỉ đạo quyết định **hoãn cutover và bắt đầu khôi phục trước hoặc tại 22:45**.

Không chờ đến 23:10 để có kết quả R2 rồi mới quyết định. R1 chưa đạt điều kiện nghiệp vụ; ước lượng R2 vượt quá thời điểm cuối có thể bắt đầu quay lui an toàn. Việc hoãn là quyết định kiểm soát rủi ro và bảo vệ thời điểm phục vụ, không phải kết luận rằng lỗi mapping không thể sửa.

### 14.4. Sơ đồ quyết định theo thời gian

~~~mermaid
flowchart TD
    A["22:10: R1 phát hiện AR-01/AR-02 bị hoán đổi"] --> B["Ước lượng sửa + R2: 40 phút"]
    B --> C["Xác minh: 20 phút"]
    C --> D["Dự kiến xác nhận R2: 23:10"]
    D --> E{"Có trước mốc quyết định 22:45?"}
    E -- "Không" --> F["Không tiếp tục cutover trong lượt này"]
    F --> G["Ban chỉ đạo quyết định hoãn"]
    G --> H["Bắt đầu khôi phục trước hoặc tại 22:45"]
    H --> I["45 phút khôi phục + 15 phút xác minh + 15 phút dự phòng"]
    I --> J["Mục tiêu sẵn sàng lại trước 00:00"]
    E -- "Có" --> K["Chỉ xem xét Go nếu mọi gate dữ liệu/nghiệp vụ/kỹ thuật đạt"]
~~~

## 15. Lần diễn tập độc lập tiếp theo

Ở lần diễn tập độc lập tiếp theo, R2 đã đúng khóa và giao dịch thử hoàn tất trước **22:35**. Đây là bằng chứng tiến bộ so với R1, nhưng không tự động đồng nghĩa được phép cutover.

Chỉ phê duyệt khi tất cả điều kiện sau được xác nhận:

- Số dư và khoản mở khớp theo khóa, đối tác, chứng từ, hạn và tài khoản.
- Số lượng và giá trị tồn kho khớp.
- Nguyên giá, hao mòn và giá trị còn lại tài sản khớp.
- Phân quyền đúng pháp nhân và người dùng.
- Kết nối, tác vụ nền và giao diện hoạt động đúng.
- Khả năng phục hồi đã được xác nhận và còn đủ thời gian dự phòng.
- Nhân sự trực, người thực hiện, người kiểm tra và owner nghiệp vụ có mặt.
- Trưởng tài chính, trưởng kho và trưởng vận hành ký đúng phần trách nhiệm.
- Ban chỉ đạo ghi quyết định cuối.

Không lấy riêng việc R2 hoàn tất trước 22:35 làm tiêu chí Go. Đây là một điều kiện về thời gian; dữ liệu, quyền, kết nối, recovery và nguồn lực vẫn là các gate độc lập.

## 16. Xử lý đơn ngoại tuyến OFF-09

Đơn ngoại tuyến **OFF-09** phát sinh lúc **21:55**, sau thời điểm snapshot 20:00 và trong khoảng thời gian giao dịch bị khóa. Đơn này không thuộc ảnh số dư chốt lúc 20:00.

Sau khi mở giao dịch, OFF-09 phải được nhập **đúng một lần** trên hệ thống được chọn:

- Nếu quyết định hoãn và mở lại hệ thống cũ, nhập OFF-09 trên hệ thống cũ theo quy trình tiếp nhận giao dịch ngoại tuyến.
- Nếu một lần cutover khác được phê duyệt và ERP mới được chọn làm hệ thống vận hành, nhập OFF-09 trên ERP mới sau khi mở giao dịch.
- Không nhập đồng thời trên cả hai hệ thống.
- Giữ ID OFF-09, thời điểm phát sinh, chứng từ gốc, người nhập và hệ thống đã nhận.
- Đối chiếu danh sách ngoại tuyến với giao dịch đã nhập để chống bỏ sót hoặc trùng.
- Nếu sau này tiếp tục migration, đưa OFF-09 vào delta theo đúng nguồn sự thật và watermark, không thêm ngược vào snapshot 20:00.

Sau khi nhập, theo dõi trạng thái đơn, tác vụ nền, giao diện và số dư liên quan. Việc theo dõi sau mở lại không làm thay đổi biên bản snapshot ban đầu.

## 17. Hai phương án triển khai và kỷ luật công cụ migration

Tình huống CD-09 có thể dùng để kiểm tra chuyển đối tượng trong triển khai mới hoặc đối chiếu trước/sau chuyển đổi hệ thống. Hai phương án có công cụ và nhật ký riêng.

### 17.1. Triển khai mới (new implementation)

Đích là hệ thống ERP mới được cấu hình và chuẩn bị nhận dữ liệu. Kế hoạch cần xác định:

- Công cụ nạp master, open items, số dư và tồn kho được phê duyệt.
- Thứ tự nạp theo dependency.
- Mapping version, run ID và log riêng.
- Cơ chế reset/reload trên môi trường thử.
- Cách đối soát subledger và GL.

### 17.2. Chuyển đổi hệ thống (system conversion)

Đích được chuyển đổi theo quy trình/công cụ của phương án conversion. Cần giữ nhật ký riêng, xác nhận các bước conversion đã thực hiện và kiểm tra dữ liệu sau chuyển đổi theo quy trình đó.

Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi. Không dùng công cụ của phương án triển khai mới để ghi chồng lên dữ liệu của hệ thống conversion. Nếu cần xử lý chênh lệch sau conversion, dùng thủ tục sửa/đối soát được hỗ trợ, có phê duyệt và audit; không tạo một lần migration thứ hai ngoài thiết kế.

### 17.3. Quy tắc tách biệt bằng chứng

Mỗi phương án cần giữ:

- Tool name/version và phương thức chạy.
- Run ID và timestamp.
- Input snapshot, mapping/config version.
- Log, lỗi, số bản ghi và báo cáo đối soát.
- Người thực hiện, người kiểm tra và phê duyệt.
- Quyết định reset, rollback hoặc corrective action.

Không gộp log của hai phương án thành một lịch sử mơ hồ. Báo cáo dự án phải nói rõ số liệu thuộc lượt chạy và phương án nào.

## 18. Kiểm tra thứ tự tải và trường bắt buộc

Một chứng từ mở thường phụ thuộc master data. Ví dụ AR-02 cần customer/business partner BP-B tồn tại và hợp lệ trước khi nạp khoản phải thu.

### 18.1. Thứ tự phụ thuộc

1. Pháp nhân, tài khoản, tiền tệ và cấu hình tổ chức.
2. Business partner/customer/vendor và dữ liệu bắt buộc.
3. Tài khoản đối chiếu, điều khoản thanh toán và phân loại.
4. Chứng từ mở AR/AP.
5. Tồn kho, tài sản và số dư theo thiết kế nạp.
6. Quan hệ chứng từ, thanh toán chưa phân bổ và dữ liệu liên quan.
7. Đối soát sổ phụ–sổ cái và kiểm tra quy trình.

Thứ tự chính xác phụ thuộc công cụ và thiết kế đích. Cần dùng dependency graph đã được phê duyệt, không chỉ sắp xếp theo tên file.

### 18.2. Khi master bị từ chối

Nếu BP-B thiếu trường bắt buộc:

- Ghi nhận lỗi master với source key và reason code.
- Không tạo một BP-B giả hoặc tự điền giá trị nghiệp vụ.
- Không nạp AR-02 vào một đối tác khác để vượt lỗi.
- Giữ AR-02 ở trạng thái chờ/quarantine theo thiết kế.
- Owner bổ sung và duyệt trường bắt buộc.
- Nạp BP-B thành công trước.
- Chạy lại AR-02 bằng cơ chế chống trùng.
- Đối chiếu BP-B, AR-02 và source lineage.

Đây là kiểm tra thứ tự phụ thuộc, không phải lý do để bỏ qua bản ghi công nợ.

## 19. Quản lý lỗi, reset và chạy lại trong môi trường thử

### 19.1. Giữ lại lỗi của R1

R1 là bằng chứng quan trọng cho thấy quy tắc chuẩn hóa có thể làm sai khóa. Cần giữ:

- Source keys A-09/B-09.
- Khóa trung gian sai 09.
- Mapping sai AR-01→BP-B và AR-02→BP-A.
- Mapping đúng AR-01→BP-A và AR-02→BP-B.
- Variance theo BP-A và BP-B.
- Người sửa mapping, thời điểm và lý do.

Không xóa log R1 sau khi R2 đạt.

### 19.2. Reset hoặc đảo hợp lệ

Vì đích của bài thực hành là môi trường thử có thể đặt lại, có thể dùng thủ tục reset hoặc đảo được hỗ trợ trước R2. Phải xác nhận:

- Đúng môi trường và đúng phạm vi reset.
- Không xóa dữ liệu của nhóm hoặc bài thử khác.
- Có log trạng thái trước/sau.
- Không để lại task, queue, attachment hoặc bút toán liên quan.
- R2 chạy từ cùng đầu vào theo mapping đã sửa.

Không thực hiện reset production để sửa một lỗi migration.

### 19.3. Chống nạp trùng

Dùng source key, target key, migration run ID và document ID để kiểm tra tính duy nhất. Khi chạy lại cùng đầu vào:

- Một source key chỉ có một bản ghi đích có hiệu lực trong phạm vi.
- Retry không tạo thêm open item hoặc journal.
- Nếu bản ghi đã tồn tại, công cụ phải từ chối, cập nhật theo quy tắc hoặc trả về trạng thái đã xử lý; không tạo bản sao.
- Có thể truy lại lần chạy đã tạo bản ghi.

## 20. Bộ kiểm thử sau di chuyển

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| REC-T01 | AR-01 chuyển sang BP-A | Đúng 80 triệu, đúng khách A-09, hạn 25/09 và trạng thái quá hạn |
| REC-T02 | AR-02 chuyển sang BP-B | Đúng 50 triệu, đúng khách B-09, hạn 12/10 và chưa đến hạn |
| REC-T03 | Hoán đổi AR-01/AR-02 như R1 | Đối soát theo BP phát hiện BP-A −30 và BP-B +30 dù tổng bằng 0 |
| REC-T04 | Chạy lại cùng input R2 | Chỉ một bản ghi cho mỗi source key |
| REC-T05 | BP-B thiếu trường bắt buộc | Master bị từ chối; AR-02 không được nạp sai đối tác |
| REC-T06 | Sửa BP-B rồi tải lại | Nạp master trước, sau đó nạp AR-02 đúng một lần |
| REC-T07 | Nạp AP-01 | 70 triệu tại BP-C, trạng thái chưa thanh toán |
| REC-T08 | Nạp ST-01 | 100 chiếc, giá trị 60 triệu, đúng khóa đích PL1/K01/M01/L01 |
| REC-T09 | Nạp FA-01 | Nguyên giá 120, hao mòn 30, giá trị còn lại 90; không ghi trùng 90 |
| REC-T10 | Nạp BK-01 | 40 triệu tại NH-01, khớp sao kê snapshot |
| REC-T11 | Nạp AR/AP và GL | Subledger khớp control account, không ghi số dư hai lần |
| REC-T12 | Thu thử 20 triệu cho AR-01 trên bản sao | AR-01 còn 60, AR-02 còn 50, NH-01 tăng từ 40 lên 60 |
| REC-T13 | Đưa giao dịch thử vào báo cáo snapshot 20:00 | Bị phát hiện là sai phạm vi thời gian và loại khỏi biên bản opening |
| REC-T14 | OFF-09 phát sinh lúc 21:55 | Không nằm trong snapshot 20:00; được nhập đúng một lần sau mở lại |
| REC-T15 | Kiểm tra quyền sau migration | Người dùng đúng pháp nhân và phạm vi; không mở quyền ngoài ý muốn |
| REC-T16 | Kiểm tra job/interface sau mở lại | Không chạy trùng hoặc phát sinh giao dịch lặp |

## 21. Bằng chứng và hồ sơ bàn giao

### 21.1. Nhật ký kỹ thuật

Ghi:

- Run ID, phương án migration/conversion và tool version.
- Snapshot ID, timestamp, timezone và mapping version.
- Source key, target key, số lượng và giá trị.
- Số bản ghi tạo, cập nhật, từ chối, quarantine và retry.
- Log lỗi, reason code, checksum và trạng thái batch.
- Người thực hiện, người kiểm tra và thời điểm.
- Quyết định reset, retry, rollback hoặc corrective action.

### 21.2. Biên bản đối soát nghiệp vụ

Trưởng tài chính ký đối chiếu công nợ và sổ cái. Trưởng kho ký số lượng và giá trị tồn. Trưởng vận hành xác nhận thời gian và khả năng phục hồi. Mỗi chữ ký phải gắn với phạm vi, số liệu, run ID và phiên bản báo cáo cụ thể.

### 21.3. Quyết định dự án

Ban chỉ đạo ký quyết định cuối về Go/No-Go, hoãn hoặc mở hệ thống. Cần phân biệt:

- **Biên bản quyết định dự án:** quyết định có tiếp tục cutover hay hoãn.
- **Nhật ký kỹ thuật:** công cụ đã làm gì, lúc nào, kết quả nào.
- **Xác nhận nghiệp vụ:** chủ dữ liệu/kế toán/kho xác nhận số liệu và quy trình.

Ba loại bằng chứng bổ trợ nhau, không thay thế cho nhau.

## 22. Theo dõi sau khi mở lại hệ thống

Sau khi mở hệ thống được chọn, cần theo dõi:

- OFF-09 đã được nhập đúng một lần và có trạng thái xử lý.
- Các tác vụ nền/batch chạy đúng lịch.
- Giao diện và kết nối hệ thống ngoài hoạt động.
- Số dư AR/AP, tồn kho, tài sản và ngân hàng không phát sinh lệch ngoài dự kiến.
- Các khoản mở tiếp tục được thu/chi/giao/nhận đúng.
- Không có chứng từ trùng do retry hoặc nhập lại.
- Người dùng có đúng quyền và có thể tra cứu source key.
- Các lỗi còn lại có owner, hạn và escalation.

Nếu hoãn cutover, cần tiếp tục vận hành trên hệ thống được chỉ định là nguồn sự thật và ghi nhận giao dịch phát sinh trong thời gian chờ. Khi diễn tập lại, phải lấy snapshot/delta mới theo quy trình, không tái sử dụng ảnh chốt cũ như thể chưa có giao dịch.

## 23. RACI và trách nhiệm quyết định

| Hoạt động | Trưởng tài chính | Trưởng kho | Trưởng vận hành | Migration/Data Lead | Ban chỉ đạo |
| --- | :---: | :---: | :---: | :---: | :---: |
| Xác nhận AR/AP và GL | **A/R** | I | C | R | I |
| Xác nhận số lượng và giá trị tồn | I | **A/R** | C | R | I |
| Xác nhận tài sản và ngân hàng theo phạm vi | **A/R** | I | C | R | I |
| Chạy tool và lưu migration log | C | C | C | **A/R** | I |
| Xác nhận thời gian và khả năng phục hồi | C | C | **A/R** | R | I |
| Đề xuất Go/No-Go | R | R | R | C | A |
| Quyết định hoãn hoặc mở hệ thống | C | C | C | C | **A/R** |
| Theo dõi sau mở lại | R | R | **A** | R | I |

RACI trên là mẫu cho tình huống CD-09. Doanh nghiệp phải điều chỉnh theo cơ cấu thật, nhưng người chịu trách nhiệm xác nhận số liệu không được thay bằng người chỉ chạy công cụ.

## 24. KPI theo dõi chất lượng chứng từ mở

| KPI | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Open item key accuracy | Số khoản mở đúng source/target key / tổng khoản mở | Phát hiện hoán đổi đối tác |
| Open item amount variance | Chênh lệch theo từng chứng từ/đối tác | Bảo toàn giá trị |
| Due-date accuracy | Số khoản có ngày đến hạn đúng / tổng khoản có hạn | Bảo toàn tuổi nợ |
| Duplicate open item rate | Số khoản trùng / tổng khoản mở | Kiểm soát retry/reload |
| Subledger-to-GL variance | Chênh lệch sổ phụ và control account | Phát hiện ghi trùng/thiếu |
| Inventory detail accuracy | Số lượng/giá trị đúng theo kho, lô, trạng thái | Bảo toàn tồn chi tiết |
| Asset register variance | Chênh lệch nguyên giá, hao mòn, giá trị còn lại | Bảo toàn tài sản |
| Cutover completion time | Thời điểm hoàn tất xác minh so với deadline | Kiểm soát cửa sổ |
| Recovery time | Thời gian khôi phục và xác minh | Đánh giá khả năng quay lui |
| Offline transaction uniqueness | Giao dịch ngoại tuyến được nhập đúng một lần | Chống bỏ sót và trùng |

Không chỉ báo cáo tỷ lệ tổng. Với khoản mở, một lỗi khóa hoặc số tiền ở một chứng từ trọng yếu có thể khiến kết quả không đạt dù 99,9% dòng còn lại đúng.

## 25. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ so tổng AR/AP | Không phát hiện khoản thuộc sai khách/nhà cung cấp | Đối soát theo partner và source document |
| Chỉ kiểm tra GL cân | Sai tuổi nợ, sai đối tác vẫn tồn tại | Kiểm tra sổ phụ và GL cùng lúc |
| Gộp mã khách theo hậu tố | Hai khách khác nhau bị trộn | Dùng khóa đầy đủ và crosswalk có kiểm soát |
| Nạp lại R1 mà không reset/đảo | Tạo hai khoản mở cho cùng source key | Reset hoặc đảo hợp lệ trong môi trường thử |
| Nạp AR trước customer master | Chứng từ lỗi hoặc tham chiếu sai | Tải theo dependency |
| Dùng giá trị còn lại tài sản như nguyên giá | Sai tài sản và sổ cái | Tách gross cost, accumulated depreciation, NBV |
| Nạp open items rồi nạp lại control total | Ghi trùng AR/AP | Xác minh posting behavior của migration tool |
| Coi giao dịch sau snapshot là số dư opening | Sai mốc đối soát | Tách snapshot và delta |
| Chờ R2 xong rồi mới tính quay lui | Hết thời gian khôi phục | Tính decision deadline ngược từ deadline phục vụ |
| Nhập OFF-09 trên cả hai hệ thống | Giao dịch trùng | Chọn một system of record và nhập một lần |
| Gộp log của hai phương án | Mất khả năng truy vết công cụ và quyết định | Nhật ký riêng theo phương án |
| Chỉ có log kỹ thuật, thiếu ký nghiệp vụ | Không chứng minh số liệu được chấp nhận | Tách technical log, business sign-off và project decision |

## 26. Checklist nghiệm thu chứng từ mở sau migration

- [ ] Snapshot có timestamp, timezone, phạm vi và người xác nhận.
- [ ] Mỗi khoản mở giữ đúng source key, target key, đối tác và pháp nhân.
- [ ] Số tiền, tiền tệ, số dư còn lại và hạn thanh toán khớp theo từng chứng từ.
- [ ] Trạng thái quá hạn, chưa đến hạn, hold và dispute được bảo toàn.
- [ ] AR/AP subledger khớp tài khoản đối chiếu GL, không ghi trùng số dư.
- [ ] Tồn kho khớp theo sản phẩm, kho, vị trí, lô/serial và trạng thái.
- [ ] Tài sản tách đúng nguyên giá, hao mòn lũy kế và giá trị còn lại.
- [ ] Tiền gửi khớp tài khoản ngân hàng và sao kê tại snapshot.
- [ ] Master data bắt buộc được nạp trước chứng từ phụ thuộc.
- [ ] Rerun có kiểm soát, đúng một dòng cho mỗi source key trong phạm vi.
- [ ] Nhánh lỗi master thiếu trường bắt buộc được từ chối và tải lại đúng thứ tự.
- [ ] Giao dịch thử sau migration không bị tính vào snapshot opening.
- [ ] Mốc quyết định cuối có tính thời gian khôi phục, xác minh và buffer.
- [ ] Giao dịch ngoại tuyến được nhập đúng một lần trên hệ thống được chọn.
- [ ] Tool, run ID và nhật ký riêng cho từng phương án triển khai mới/chuyển đổi.
- [ ] Finance, Warehouse, Operations và Steering ký đúng phần trách nhiệm.
- [ ] Có kế hoạch theo dõi task, batch, interface và số dư sau mở lại.

**Nguyên tắc cần nhớ:** chứng từ mở chỉ được xem là chuyển đổi thành công khi ERP mới giữ đúng **đối tượng, khóa, số tiền/số lượng, hạn, trạng thái và quan hệ**, đồng thời người dùng có thể tiếp tục xử lý giao dịch. Tổng số dư khớp hoặc bảng cân đối thử cân chưa đủ để chứng minh dữ liệu đúng. Khi lỗi được phát hiện, hãy giữ log, sửa mapping, chạy lại có kiểm soát và đối soát chi tiết; khi thời gian xác minh vượt mốc cuối có thể phục hồi, phải hoãn và khôi phục theo quyết định đã được ghi nhận.
