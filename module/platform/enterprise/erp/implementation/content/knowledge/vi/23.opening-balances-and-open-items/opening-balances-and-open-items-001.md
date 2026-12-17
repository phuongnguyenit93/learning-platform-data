# Số dư sổ cái và liên kết tới kỳ chuyển đổi

## 1. Vai trò của số dư sổ cái tại thời điểm chuyển đổi

Trong dự án **ERP_IMPLEMENTATION**, thời điểm chuyển từ hệ thống cũ sang ERP mới phải có một mốc số liệu được xác định rõ. Tại mốc đó, doanh nghiệp cần bảo đảm sổ cái (General Ledger – GL), các sổ phụ và dữ liệu nghiệp vụ liên quan phản ánh cùng một trạng thái. Nếu số dư GL không khớp công nợ phải thu/phải trả, tồn kho, tài sản cố định hoặc tiền gửi, hệ thống mới có thể cân đối về tổng Nợ/Có nhưng vẫn sai đối tượng, sai tuổi nợ, sai kho hoặc sai giá trị tài sản.

**Số dư sổ cái đầu kỳ (GL opening balances)** là số dư được thiết lập trong ERP mới để phản ánh trạng thái tài chính tại thời điểm chuyển đổi. Số dư này phải được liên kết với:

- Ngày và giờ chốt số liệu của hệ thống nguồn.
- Kỳ kế toán đầu tiên hoặc kỳ chuyển đổi trong ERP đích.
- Tài khoản, pháp nhân, tiền tệ và các chiều phân tích.
- Các khoản mở chi tiết ở AR, AP, tồn kho, tài sản, ngân hàng và các sổ phụ khác.
- Giao dịch phát sinh trong khoảng từ thời điểm chốt nguồn đến khi hệ thống mới mở giao dịch.

Một bảng cân đối thử cân bằng chỉ chứng minh tổng Nợ bằng tổng Có. Nó không chứng minh khoản phải thu đang gắn đúng khách hàng, hóa đơn đúng hạn thanh toán, tồn kho đúng kho/vị trí hay tài sản có nguyên giá và hao mòn đúng. Vì vậy, việc chuyển số dư phải kết hợp đối soát GL với từng sổ phụ và các đối tượng mở.

Sau bài học, người học có thể:

1. Xác định mốc cutover và kỳ kế toán mà số dư đầu kỳ thuộc về.
2. Phân biệt số dư GL tổng hợp với khoản mở chi tiết ở subledger.
3. Lập bảng số dư Nợ/Có, kiểm tra giá trị gộp, giá trị thuần và các tài khoản đối ứng.
4. Liên kết số dư với pháp nhân, đối tác, chứng từ, kho, tài sản và tiền tệ.
5. Phát hiện lỗi mapping dù tổng GL vẫn cân.
6. Lập phương án sửa, chạy lại và rollback trong môi trường thử có kiểm soát.
7. Quyết định tiếp tục hay hoãn cutover dựa trên cửa sổ thời gian, khả năng phục hồi và sign-off.

## 2. Phân biệt GL opening balance và open items

Hai khái niệm có liên hệ nhưng không thể thay thế nhau.

| Khái niệm | Nội dung | Ví dụ |
|---|---|---|
| **GL opening balance** | Số dư theo tài khoản sổ cái, pháp nhân, tiền tệ, kỳ và dimension. | Số dư tài khoản phải thu, tồn kho, tiền gửi, vốn. |
| **Subledger opening / open items** | Chi tiết số dư theo từng đối tượng và chứng từ. | Hóa đơn khách hàng chưa thu, hóa đơn nhà cung cấp chưa trả, tồn theo mã hàng/kho/lô. |
| **Opening transaction** | Chứng từ còn mở cần tiếp tục vòng đời ở ERP mới. | PO chưa nhận đủ, hóa đơn chưa thanh toán, giao dịch ngân hàng chưa đối chiếu. |
| **Historical balance/transaction** | Dữ liệu lịch sử phục vụ tra cứu hoặc kiểm toán, không nhất thiết tiếp tục xử lý. | Hóa đơn đã thanh toán, PO đã đóng, bút toán của kỳ đã khóa. |

Ví dụ, tài khoản kiểm soát phải thu có số dư Nợ 130 triệu. ERP mới có thể cần nạp hai khoản mở chi tiết 80 triệu và 50 triệu để tiếp tục thu tiền. Nếu chức năng nạp khoản mở tự sinh bút toán vào tài khoản kiểm soát, không được nạp thêm 130 triệu lần nữa như một số dư GL độc lập.

### 2.1. Hai cách thiết kế cần phân biệt

**Nạp chi tiết sổ phụ và để ERP tạo/liên kết bút toán GL:** mỗi open item được nạp với khách hàng/nhà cung cấp, chứng từ, hạn thanh toán và số tiền. ERP tự tạo số dư tài khoản kiểm soát hoặc tạo journal qua cơ chế migration. Khi đó, phần GL tổng hợp tương ứng phải được loại trừ khỏi lượt nạp GL hoặc xử lý theo cơ chế được sản phẩm hỗ trợ.

**Nạp GL tổng hợp và giữ chi tiết ở kho tra cứu:** có thể dùng khi doanh nghiệp không cần tiếp tục xử lý từng hóa đơn trong ERP mới. Khi đó, dữ liệu chi tiết phải được lưu ở nơi có thể tra cứu/đối soát. Không dùng cách này nếu người dùng vẫn cần phân bổ thu/chi, theo dõi hạn thanh toán hoặc xử lý từng chứng từ trong ERP.

Thiết kế nào được chọn phải được ghi rõ cho từng miền dữ liệu. Không kết hợp hai cách mà không có quy tắc loại trừ.

## 3. Mốc chốt nguồn và kỳ chuyển đổi

### 3.1. Một số dư phải có thời điểm hiệu lực

Số dư không chỉ có ngày. Nó phải gắn với thời điểm chốt, múi giờ và trạng thái giao dịch. Một doanh nghiệp có thể chốt nguồn lúc 20:00 ngày 30/09, nhưng hệ thống cũ vẫn phát sinh chứng từ ngoại tuyến hoặc tác vụ nền trong thời gian cutover. Những giao dịch này phải được phân loại là:

- Đã thuộc snapshot chốt nguồn.
- Phát sinh sau snapshot và cần nạp delta.
- Phát sinh trong thời gian đóng băng nhưng phải xử lý ngoại tuyến.
- Bị hủy hoặc hoãn, không được đưa vào số dư đầu kỳ.

Nếu không xác định mốc, một giao dịch có thể bị tính cả trong số dư nguồn lẫn delta, hoặc bị bỏ sót hoàn toàn.

### 3.2. Liên kết với kỳ kế toán đích

Trước khi nạp số dư, xác định:

1. Ngày cuối cùng của kỳ nguồn và ngày đầu tiên hoạt động trên ERP mới.
2. Kỳ kế toán đích đã được tạo, mở và gắn đúng pháp nhân chưa.
3. Ngày chứng từ, ngày hạch toán và ngày hiệu lực được map thế nào.
4. Số dư đầu kỳ được ghi vào ngày chuyển đổi, kỳ mở đầu tiên hay một kỳ chuyển đổi riêng.
5. Giao dịch sau cutover được hạch toán theo kỳ nào.
6. Có cần lưu số dư ngoại tệ, tỷ giá lịch sử và các chiều phân tích hay không.

Không tự mở kỳ đã khóa để nạp dữ liệu. Nếu ngày nguồn rơi vào kỳ đã đóng, cần dùng ngày chuyển đổi và phương pháp opening được kế toán phê duyệt, đồng thời giữ ngày chứng từ gốc để truy vết khi cần.

### 3.3. Phân biệt ngày chứng từ và ngày ghi sổ

Ví dụ một hóa đơn có ngày lập 25/09 nhưng số dư được chốt lúc 20:00 ngày 30/09. Hóa đơn có thể đã nằm trong công nợ mở tại mốc chốt. Khi nạp vào ERP mới, cần giữ ngày lập, ngày đến hạn và tham chiếu gốc, nhưng ngày ghi sổ/opening date phải theo thiết kế chuyển đổi và kỳ đích.

Không dùng ngày ghi sổ mới để thay thế ngày đến hạn hoặc ngày chứng từ. Việc đó có thể làm sai báo cáo tuổi nợ và lịch thanh toán.

## 4. Cấu trúc bảng cân đối thử và nguyên tắc gộp/thuần

Bảng cân đối thử (Trial Balance – TB) tại mốc cutover thể hiện số dư từng tài khoản. Khi chuẩn bị opening, phải xác định rõ cách biểu diễn tài sản, khấu hao, công nợ và các sổ phụ.

### 4.1. Giá trị gộp và giá trị thuần

Với tài sản cố định:

- Nguyên giá là giá trị gộp đã ghi nhận.
- Hao mòn/khấu hao lũy kế là khoản điều chỉnh tích lũy.
- Giá trị còn lại = Nguyên giá – Hao mòn lũy kế.

Nếu nguyên giá là 120 triệu và hao mòn lũy kế là 30 triệu, giá trị còn lại là 90 triệu. Trong GL, thông thường phải giữ hai số dư riêng: nguyên giá Nợ 120 và hao mòn lũy kế Có 30. Không cộng thêm 90 vào GL lần nữa; 90 là giá trị thuần để báo cáo, không phải một tài khoản tài sản bổ sung.

### 4.2. Tổng Nợ và tổng Có

Kiểm tra:

- Tổng Nợ bằng tổng Có theo cùng mốc và cùng phạm vi.
- Mỗi tài khoản có số dư đúng chiều và đúng pháp nhân.
- Các số dư chi tiết được tổng hợp đúng lên tài khoản kiểm soát.
- Không đưa số dư thuần vào cùng với số dư gộp.
- Không cộng lặp số dư do subledger tự sinh.

Một TB cân vẫn có thể chứa sai lệch đối tượng. Ví dụ, hai khoản phải thu 80 và 50 bị hoán đổi khách hàng thì tổng Nợ phải thu vẫn là 130 và TB vẫn cân. Do đó, cần thêm đối soát theo đối tác, chứng từ và hạn thanh toán.

## 5. Chuẩn bị dữ liệu GL và sổ phụ

### 5.1. Các chiều dữ liệu tối thiểu

Tùy thiết kế ERP, số dư GL có thể cần:

- Pháp nhân/company và ledger.
- Tài khoản GL.
- Kỳ, ngày ghi sổ và ngày hiệu lực.
- Đồng tiền giao dịch và đồng tiền hạch toán.
- Số tiền Nợ/Có, tỷ giá và số tiền quy đổi.
- Cost center, profit center, project hoặc dimension.
- Mã nguồn migration, batch ID và tham chiếu chứng từ.

Với subledger, cần thêm khóa đối tượng và chứng từ:

| Miền | Chi tiết cần giữ |
|---|---|
| AR | Customer/BP, số hóa đơn, ngày hóa đơn, hạn thanh toán, tiền tệ, số còn phải thu, khoản thu/credit đã phân bổ. |
| AP | Supplier/BP, số hóa đơn, ngày hóa đơn, hạn thanh toán, tiền tệ, số còn phải trả, khoản thanh toán/debit đã phân bổ. |
| Inventory | Item, warehouse, location, lot/serial, UOM, quantity, valuation và trạng thái chất lượng. |
| Fixed Assets | Asset ID, asset class, nguyên giá, hao mòn lũy kế, ngày sử dụng, phương pháp và lịch khấu hao. |
| Bank/Cash | Bank account, currency, số dư, statement reference và giao dịch chưa đối chiếu. |

### 5.2. Bảng kiểm soát số dư theo miền

Mỗi miền cần có bảng đối chiếu gồm:

1. Tổng nguồn tại cutoff.
2. Tổng dữ liệu staging sau mapping.
3. Tổng đã nạp vào ERP đích.
4. Số bản ghi thành công, bị từ chối và đang chờ xử lý.
5. Chênh lệch theo tài khoản và đối tượng.
6. Nguyên nhân, owner và quyết định xử lý.

Không chỉ so tổng tiền. Phải có khóa để biết chính xác khoản nào bị thiếu, thừa hoặc gắn nhầm đối tượng.

## 6. Ví dụ bộ số chuyển đổi CD-09

Phần thực hành dùng tình huống **CD-09 – Diễn tập chuyển đổi và quyết định vận hành**. Công ty CT09 dùng VND; thời gian theo giờ Việt Nam. Nguồn được chốt lúc **20:00 ngày 30/09/2026**. Môi trường đích là môi trường thử có thể đặt lại. Các số tiền dưới đây tính bằng **triệu đồng**.

### 6.1. Danh sách số dư nguồn và khóa đích đúng

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị (triệu VND) | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 thuần | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

### 6.2. Bảng cân đối thử tại cutoff

| Tài khoản/nhóm số dư | Nợ (triệu VND) | Có (triệu VND) | Diễn giải |
|---|---:|---:|---|
| Phải thu khách hàng | 130 | – | AR-01 80 + AR-02 50 |
| Tồn kho | 60 | – | 100 chiếc × 600.000 đồng |
| Nguyên giá tài sản cố định | 120 | – | Nguyên giá FA-01 |
| Tiền gửi ngân hàng | 40 | – | BK-01 đã đối chiếu |
| Hao mòn lũy kế | – | 30 | Giảm giá trị tài sản |
| Phải trả nhà cung cấp | – | 70 | AP-01 chưa thanh toán |
| Vốn | – | 250 | Số dư vốn nguồn |
| **Tổng cộng** | **350** | **350** | **Cân bằng** |

Giá trị còn lại của tài sản cố định là 120 – 30 = **90 triệu đồng**. Dòng FA-01 trong danh sách đối tượng thể hiện giá trị thuần 90; trong bảng GL phải ghi nguyên giá 120 bên Nợ và hao mòn 30 bên Có. Không ghi thêm 90 vào GL.

Phải thu chi tiết là 80 + 50 = **130 triệu đồng**; phải trả chi tiết là **70 triệu đồng**. Nếu nạp các khoản mở này làm ERP tạo số dư tài khoản kiểm soát, không nạp lại số dư tổng AR 130 và AP 70 theo một đường GL thứ hai. Tương tự, phải xác định cơ chế nạp tồn kho và tài sản có tự tạo journal hay không.

## 7. Liên kết GL với khoản mở theo từng miền

### 7.1. Phải thu và tuổi nợ

Với AR, số dư tổng theo tài khoản kiểm soát phải bằng tổng khoản mở theo khách hàng/chứng từ, sau khi xét các khoản ứng trước, credit note và khoản thu chưa phân bổ theo quy tắc.

Ngoài tổng số tiền, kiểm tra:

- Khách hàng/BP đúng pháp nhân và đúng khóa đích.
- Số hóa đơn, ngày lập, ngày đến hạn và tiền tệ.
- Số còn phải thu sau các khoản đã thu/điều chỉnh.
- Nhóm tuổi nợ và trạng thái quá hạn.
- Tài khoản kiểm soát và dimension.

Ngày đến hạn ảnh hưởng thu hồi công nợ và báo cáo tuổi nợ. Nếu một khoản quá hạn bị gắn sang khách hàng khác, tổng AR vẫn đúng nhưng hoạt động thu hồi và đánh giá rủi ro tín dụng bị sai.

### 7.2. Phải trả

Với AP, đối chiếu nhà cung cấp, hóa đơn, hạn thanh toán, khoản đã trả, khoản ứng trước, currency và AP control account. Không chuyển hóa đơn đã thanh toán thành khoản mở. Hóa đơn chưa thanh toán phải giữ đúng ngày đến hạn để lịch thanh toán và báo cáo tuổi nợ phải trả không bị sai.

### 7.3. Tồn kho

Số dư tồn phải được liên kết với item, kho, vị trí, lot/serial, UOM và phương pháp định giá. Với CD-09, ST-01 phải ánh xạ đúng tới PL1/K01/M01/L01, số lượng **100 chiếc**, giá trị **60 triệu VND**, đơn giá bình quân kiểm tra là **600.000 đồng/chiếc** theo dữ kiện nguồn.

Nếu chỉ nạp tổng 60 triệu vào GL mà không có số lượng chi tiết, ERP không thể cung cấp số tồn để xuất/nhập theo kho. Nếu nạp tồn chi tiết và ERP tự sinh journal, phải loại trừ phần GL tồn tương ứng theo thiết kế.

### 7.4. Tài sản cố định

Đối chiếu asset ID TS-01, nguyên giá 120, hao mòn lũy kế 30, giá trị còn lại 90 triệu đồng. Kiểm tra ngày đưa vào sử dụng, phương pháp khấu hao, lịch khấu hao tiếp theo, asset class, vị trí và tài khoản GL.

Không chỉ nạp giá trị còn lại nếu doanh nghiệp cần tiếp tục tính khấu hao trên ERP mới. Cần đủ nguyên giá và hao mòn lũy kế để hệ thống tính đúng giá trị và chi phí kỳ sau.

### 7.5. Tiền gửi ngân hàng

BK-01 ánh xạ tới NH-01 với số dư **40 triệu VND**, đã đối chiếu sao kê. Giữ statement reference, ngày đối chiếu và trạng thái. Nếu còn giao dịch ngân hàng chưa đối chiếu, chuyển riêng danh sách đó; không cộng các giao dịch đã nằm trong số dư 40 lần nữa.

## 8. Kiểm tra mapping và lỗi hoán đổi đối tượng

### 8.1. Vì sao cân bằng tổng không đủ?

Trong lượt thử R1 của CD-09, bước chuẩn hóa đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ bị sửa tay nhưng ghép nhầm:

- AR-01 (80 triệu, khách A-09) sang BP-B thay vì BP-A.
- AR-02 (50 triệu, khách B-09) sang BP-A thay vì BP-B.

Hệ thống vẫn có hai khoản phải thu, tổng 130 triệu và GL vẫn cân. Tuy nhiên, số dư theo từng đối tác sai:

| Đối tác | Nguồn đúng | R1 trên đích | Chênh lệch đích trừ nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| **Tổng** | **130** | **130** | **0** |

Khoản AR-01 quá hạn (hạn 25/09) bị gắn sang BP-B; AR-02 chưa đến hạn (hạn 12/10) bị gắn sang BP-A. Tổng công nợ không thay đổi nhưng người chịu trách nhiệm thu hồi và tuổi nợ bị đảo.

### 8.2. Các phép kiểm tra phát hiện lỗi

Không dừng ở TB. Đối chiếu theo nhiều cấp:

1. Tổng AR/AP theo tài khoản kiểm soát.
2. Tổng theo từng khách hàng/nhà cung cấp.
3. Từng chứng từ, khóa nguồn, khóa đích và số tiền.
4. Ngày lập, hạn thanh toán, currency và trạng thái.
5. Nhóm tuổi nợ và khoản quá hạn.
6. Số bản ghi cho mỗi source key.
7. Mapping version và audit log của thay đổi thủ công.

Quy ước chênh lệch phải được ghi rõ. Trong CD-09 dùng **đích trừ nguồn**. Vì vậy BP-A âm 30 và BP-B dương 30. Nếu dùng quy ước ngược, dấu sẽ đảo và có thể gây nhầm khi phân tích.

## 9. Quy trình sửa R1 và chạy lại R2 trong môi trường thử

Khi phát hiện mapping sai:

1. Dừng nạp các batch phụ thuộc vào mapping khách hàng.
2. Giữ nguyên nhật ký R1, payload, bảng mapping sai và báo cáo chênh lệch.
3. Đánh dấu rõ hai dòng AR-01 và AR-02 là sai; không xóa dấu vết.
4. Sửa mapping theo khóa đích đúng: AR-01 → BP-A; AR-02 → BP-B.
5. Dùng thủ tục reset hoặc đảo hợp lệ trong môi trường thử để đưa dữ liệu R1 về trạng thái có thể chạy lại.
6. Xác minh các dòng R1 sai đã được xử lý; không còn khoản phải thu cũ nằm chồng.
7. Chạy lại cùng đầu vào trong lượt R2.
8. Kiểm tra R2 có đúng một dòng cho từng khóa nguồn.
9. Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.

Không nạp chồng hai khoản mới lên hai khoản R1 sai. Cũng không sửa trực tiếp số dư tổng để ép TB cân. Cần sửa nguyên nhân là khóa mapping và bảo toàn lịch sử.

### 9.1. Hai phương án/công cụ thử và nhật ký

Trong CD-09, hai phương án thử phải có công cụ và nhật ký riêng để phân biệt cách thực hiện, đầu vào, kết quả và trách nhiệm. Không trộn log của hai phương án thành một kết quả không thể truy vết. Sau khi hệ thống đã chuyển đổi, không nạp lại bằng Migration Cockpit vào chính hệ thống vừa chuyển đổi để sửa R1; dùng thủ tục reset/đảo hợp lệ trong môi trường thử theo thiết kế của từng phương án.

Mỗi lượt cần lưu:

- Run ID và công cụ/phiên bản sử dụng.
- Snapshot nguồn, mapping version và thời điểm chạy.
- Bản ghi thành công, bị từ chối, bị bỏ qua và lỗi.
- Bảng khóa nguồn–đích trước và sau khi sửa.
- Báo cáo chênh lệch theo đối tác/chứng từ/tài khoản.
- Người thực hiện, người kiểm tra và quyết định xử lý.

### 9.2. Nhánh thử riêng: thiếu trường bắt buộc của BP-B

Tách một nhánh thử riêng, không cộng vào kết quả R2 chuẩn:

1. Bỏ một trường bắt buộc của BP-B trong dữ liệu đầu vào.
2. Chạy bước nạp để xác nhận bản ghi bị từ chối theo quy tắc.
3. Ghi reject log, trường thiếu, source key AR-02 và batch/run ID.
4. Xác nhận bản ghi lỗi không tạo khoản phải thu một phần hoặc gán nhầm đối tác.
5. Bổ sung trường bắt buộc theo dữ liệu đã được xác minh.
6. Nạp lại đúng bản ghi lỗi theo cơ chế retry có kiểm soát, giữ source key.
7. Xác nhận AR-02 chỉ có một dòng thành công trên BP-B.

Thứ tự tải lại phải bảo đảm BP-B và các dữ liệu chủ tiền đề đã hợp lệ trước khi nạp AR-02. Không chạy lại toàn bộ batch nếu các dòng khác đã nạp thành công và thao tác không idempotent.

## 10. Quyết định tiếp tục hay rollback theo cửa sổ cutover

Một lỗi mapping được phát hiện trong diễn tập không chỉ là vấn đề dữ liệu. Nó còn ảnh hưởng tới thời gian còn lại để sửa, chạy lại, xác minh và khôi phục hệ thống nguồn hoặc môi trường đích. Quyết định phải dựa trên **thời gian cần thiết để hoàn tất và thời gian phục hồi an toàn**, không dựa vào mong muốn kịp lịch.

### 10.1. Đồng hồ diễn tập CD-09

| Giờ Việt Nam | Mốc | Bằng chứng/hoạt động |
|---|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện. | Chụp số dư nguồn tại cutoff và xác nhận bản phục hồi. |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở. | Batch log, mapping và kiểm tra phụ thuộc. |
| 21:40–22:10 | Đối chiếu R1 và phát hiện hai khóa khách hàng bị hoán đổi. | Báo cáo sai lệch theo BP-A/B và chứng từ. |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút. | Kế hoạch khắc phục và thời điểm dự kiến hoàn tất. |
| 22:45 | Mốc quyết định cuối để bắt đầu rollback. | Quyết định hoãn và lệnh khôi phục nếu không đủ cửa sổ an toàn. |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ. | Xác nhận phục hồi, kết nối và sẵn sàng vận hành. |

### 10.2. Tính cửa sổ rollback

Thời gian khôi phục được phân bổ:

- Khôi phục: 45 phút.
- Xác minh sau khôi phục: 15 phút.
- Dự phòng: 15 phút.
- **Tổng cửa sổ cần giữ: 75 phút.**

Nếu bắt đầu khôi phục lúc 22:45, 75 phút đưa đến 00:00. Đây là mốc muộn nhất để bắt đầu rollback mà vẫn giữ đủ thời gian xác minh và dự phòng theo kế hoạch.

Nếu tiếp tục theo ước lượng ở 22:10, R2 chỉ được xác nhận lúc 23:10. Khi đó còn 50 phút đến hạn 00:00, ít hơn 75 phút cần cho rollback. Vì vậy, tại hoặc trước 22:45, nếu R1 chưa được chủ nghiệp vụ ký và trưởng vận hành xác nhận không còn đủ cửa sổ dự phòng, ban chỉ đạo phải quyết định hoãn và bắt đầu khôi phục. **Không chờ đến 23:10** mới quyết định.

### 10.3. Nguyên tắc ra quyết định

Quyết định phải xét đồng thời:

1. **Tính đúng dữ liệu:** mapping, số tiền, số lượng, hạn thanh toán và tài khoản có đúng không?
2. **Mức độ trọng yếu:** lỗi có làm sai khách hàng, công nợ, tuổi nợ, GL hoặc quyền không?
3. **Khả năng sửa và xác minh:** có đủ thời gian chạy lại và kiểm tra độc lập không?
4. **Khả năng phục hồi:** còn đủ cửa sổ 45 + 15 + 15 phút không?
5. **Chấp nhận nghiệp vụ:** chủ nghiệp vụ có ký đúng số liệu và phạm vi không?
6. **Sẵn sàng vận hành:** kết nối, tác vụ nền, giao diện và nhân sự trực đã sẵn sàng chưa?

R1 có tổng AR đúng nhưng hai khoản sai đối tác và sai tuổi nợ. Chủ nghiệp vụ không ký số liệu R1, nên không được xem đây là sai lệch có thể chấp nhận chỉ vì TB cân.

### 10.4. Thực hiện hoãn và rollback

Khi quyết định hoãn:

- Dừng các bước nạp tiếp theo và ngăn mở giao dịch mới trên đích chưa được xác minh.
- Ghi quyết định của ban chỉ đạo, thời điểm và lý do.
- Giữ nguyên log R1, mapping sai, báo cáo chênh lệch và bằng chứng phát hiện.
- Bắt đầu quy trình khôi phục theo runbook đã xác nhận.
- Dành đủ 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng.
- Xác nhận số dư, truy cập, kết nối và khả năng phục vụ trước khi kết thúc.
- Lập kế hoạch diễn tập độc lập tiếp theo; không coi R1 là số liệu đã nghiệm thu.

## 11. Diễn tập độc lập tiếp theo và điều kiện phê duyệt

Trong lần diễn tập độc lập tiếp theo của CD-09, R2 đã đúng khóa và thử giao dịch hoàn tất trước **22:35**. Kết quả này cho thấy phương án có thể đạt nếu mapping, công cụ, quy trình và thời gian được kiểm chứng lại.

Chỉ phê duyệt chuyển đổi khi tất cả điều kiện sau được xác nhận:

- Số dư GL cân bằng và khớp nguồn tại cutoff.
- AR/AP khớp theo đối tác, chứng từ, hạn thanh toán và tài khoản.
- Tồn kho khớp số lượng, đơn vị, kho, vị trí và giá trị.
- Tài sản khớp nguyên giá, hao mòn và giá trị còn lại.
- Tiền gửi khớp sao kê và trạng thái đối chiếu.
- Không có khóa sai, khoản mở trùng hoặc bản ghi thiếu.
- Phân quyền, kết nối, giao diện và tác vụ nền đã được xác minh.
- Có khả năng phục hồi trong cửa sổ đã phê duyệt.
- Nhân sự trực và người chịu trách nhiệm từng miền đã sẵn sàng.
- Chủ nghiệp vụ và ban chỉ đạo ký đúng vai trò.

Thời điểm hoàn tất test trước 22:35 không tự động đồng nghĩa được go-live. Phải có đủ bằng chứng số dư, quyền, kết nối, phục hồi và nhân sự trực.

## 12. Giao dịch ngoại tuyến phát sinh sau cutoff: OFF-09

Trong CD-09, đơn ngoại tuyến **OFF-09** phát sinh lúc **21:55**, sau cutoff 20:00 ngày 30/09. Đơn này không thuộc ảnh chốt số dư lúc 20:00.

Khi hệ thống được mở lại:

1. Xác định hệ thống nào được chọn để tiếp nhận OFF-09.
2. Tra cứu mã đơn và trạng thái ở cả nguồn liên quan để xác nhận chưa được nhập hoặc xử lý trước đó.
3. Nhập OFF-09 đúng một lần trên hệ thống được chọn.
4. Ghi nhận thời điểm phát sinh 21:55, thời điểm nhập sau mở lại, người nhập và tham chiếu ngoại tuyến.
5. Đối chiếu đơn với giao dịch sau cutover và theo dõi đến khi hoàn tất.
6. Không cộng OFF-09 vào số dư snapshot cutoff; nếu có tác động tài chính/kho sau mở, ghi nhận như giao dịch phát sinh sau cutoff theo kỳ và chính sách đã duyệt.

Nếu nhập OFF-09 trên cả hệ thống cũ và mới, có nguy cơ ghi nhận trùng đơn hàng hoặc giao dịch kho. Cần chỉ định một hệ thống sở hữu giao dịch trong giai đoạn mở lại và lưu dấu vết quyết định.

## 13. Kiểm tra giao dịch thu tiền sau R2

Trong bản sao thử sau khi R2 đã đúng, thực hiện một giao dịch thu **20 triệu đồng** cho AR-01 để kiểm tra khả năng tiếp tục vòng đời công nợ.

Trước giao dịch:

- AR-01 thuộc BP-A: 80 triệu đồng.
- AR-02 thuộc BP-B: 50 triệu đồng.
- Tiền gửi NH-01: 40 triệu đồng.

Sau khi thu 20 triệu đồng từ AR-01:

| Đối tượng | Trước test | Giao dịch test | Sau test |
|---|---:|---:|---:|
| AR-01 / BP-A | 80 | Thu 20 | **Còn 60** |
| AR-02 / BP-B | 50 | Không phát sinh | **Còn 50** |
| Tiền gửi NH-01 | 40 | Nhận 20 | **60** |

Tổng AR sau giao dịch là 60 + 50 = **110 triệu đồng**. Tiền gửi tăng từ 40 lên **60 triệu đồng**. Nếu giao dịch được hạch toán theo cách thông thường, bút toán minh họa là Nợ tiền gửi 20, Có phải thu 20; tài khoản và quy tắc thực tế phải theo cấu hình đã được phê duyệt.

Đây là giao dịch thử sau R2 trên bản sao thử. **Không cộng giao dịch thu 20 triệu vào biên bản số dư tại cutoff 20:00 ngày 30/09/2026.** Biên bản cutoff vẫn phản ánh AR 130 và tiền gửi 40. Giao dịch thử phải được gắn nhãn và loại khỏi báo cáo số dư chốt; nếu không, nhóm sẽ nhầm thay đổi sau cutover với số dư nguồn.

Kiểm tra thêm:

- Receipt được phân bổ đúng vào AR-01, không phải AR-02.
- BP-A còn 60 và BP-B còn 50.
- Không có khoản thu trùng khi message/API được gửi lại.
- Tiền gửi NH-01 tăng đúng 20 và có tham chiếu giao dịch.
- Báo cáo cutoff không bị thay đổi bởi giao dịch test trên bản sao.

## 14. Bàn giao, sign-off và lưu bằng chứng

### 14.1. Trách nhiệm xác nhận trong CD-09

| Người/nhóm xác nhận | Phạm vi ký | Bằng chứng cần xem |
|---|---|---|
| **Trưởng tài chính** | Đối chiếu công nợ và sổ cái. | AR/AP theo đối tác/chứng từ/hạn thanh toán, TB, control account và chênh lệch. |
| **Trưởng kho** | Số lượng và giá trị tồn kho. | 100 chiếc HH-01, PL1/K01/M01/L01, đơn giá 600.000 đồng và tổng giá trị 60 triệu. |
| **Trưởng vận hành** | Thời gian và khả năng phục hồi. | Runbook, thời lượng khôi phục 45 phút, xác minh 15 phút, dự phòng 15 phút, kết nối và tác vụ. |
| **Ban chỉ đạo** | Quyết định cuối cùng về tiếp tục, hoãn hoặc mở lại. | Kết quả kỹ thuật, sign-off nghiệp vụ, rủi ro còn lại và khả năng vận hành. |

Không dùng chữ ký của một nhóm để thay thế xác nhận chuyên môn của nhóm khác. Trưởng tài chính không ký thay số lượng kho; trưởng kho không ký thay đối chiếu GL; trưởng vận hành xác nhận khả năng phục hồi chứ không xác nhận tính đúng của khoản phải thu.

### 14.2. Hồ sơ phải lưu

Lưu tối thiểu:

- Mã lượt chạy, phương án/công cụ và phiên bản.
- Thời điểm bắt đầu/kết thúc, timezone và cutoff.
- Khóa nguồn, khóa đích đúng và khóa bị sai.
- Bảng mapping trước/sau khi sửa.
- Báo cáo chênh lệch trước và sau theo đối tác, chứng từ, hạn thanh toán và tài khoản.
- Batch log, reject log, số bản ghi thành công/thất bại và retry.
- Người thực hiện, người kiểm tra, người phê duyệt.
- Quyết định hoãn/rollback hoặc quyết định mở lại.
- Biên bản số dư cutoff và giao dịch sau cutoff được theo dõi riêng.

Phân biệt ba loại hồ sơ:

1. **Quyết định dự án:** quyết định của ban chỉ đạo về tiếp tục, hoãn, rollback hoặc mở lại.
2. **Nhật ký kỹ thuật:** log công cụ, batch, mapping, lỗi, retry, thời điểm và trạng thái hệ thống.
3. **Xác nhận nghiệp vụ:** chữ ký tài chính, kho và các chủ dữ liệu xác nhận số liệu thuộc phạm vi của họ.

Ba loại hồ sơ có liên quan nhưng phục vụ mục đích khác nhau. Một log kỹ thuật thành công không thay thế biên bản xác nhận nghiệp vụ; một biên bản số dư không thay thế nhật ký thao tác.

### 14.3. Theo dõi sau khi mở lại

Sau khi mở hệ thống:

- Theo dõi đơn OFF-09 đến khi hoàn tất.
- Kiểm tra tác vụ nền và giao diện đã được bật lại đúng lịch.
- Theo dõi kết nối, queue, batch delta và lỗi tích hợp.
- Đối soát số dư sau các giao dịch đầu tiên.
- Xác minh không có bản ghi trùng hoặc giao dịch bị bỏ sót.
- Ghi nhận người trực, ticket và cách xử lý phát sinh.

## 15. Ma trận kiểm tra và tiêu chí chấp nhận số dư đầu kỳ

| Kiểm tra | CD-09 – Kết quả mong đợi | Bằng chứng |
|---|---|---|
| Mốc nguồn | 20:00 ngày 30/09/2026, giờ Việt Nam | Snapshot/biên bản cutoff |
| Tổng TB | Nợ 350 = Có 350 triệu VND | Trial balance |
| AR tổng | 130 triệu | AR control và danh sách open items |
| AR theo đối tác | BP-A 80; BP-B 50 | Báo cáo theo BP/chứng từ |
| Tuổi nợ | AR-01 hạn 25/09 quá hạn; AR-02 hạn 12/10 chưa đến hạn | Aging report |
| AP | BP-C 70 triệu, chưa thanh toán | AP open item và control account |
| Tồn kho | 100 chiếc tại PL1/K01/M01/L01, giá trị 60 triệu | Inventory subledger/valuation |
| Tài sản | Nguyên giá 120, hao mòn 30, giá trị thuần 90 | Asset register và GL |
| Tiền gửi | NH-01 40 triệu, đã đối chiếu sao kê | Bank reconciliation |
| Mapping R2 | AR-01 → BP-A; AR-02 → BP-B; mỗi source key đúng một dòng | Mapping report và R2 log |
| Nhánh thiếu trường | BP-B thiếu trường bắt buộc bị từ chối, không tạo khoản mở một phần | Reject log và kết quả retry |
| Receipt thử | AR-01 còn 60; AR-02 còn 50; NH-01 thành 60 | Receipt và báo cáo bản sao thử |
| OFF-09 | Nhập đúng một lần sau khi mở; không nằm trong snapshot 20:00 | Offline order register và log sau mở |

Chỉ ký khi các kết quả khớp và mọi ngoại lệ đã được xử lý theo chính sách. Không cho phép sai khóa, sai số lượng hoặc sai tiền trên bất kỳ khoản mở nào trong bài thử.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ kiểm tra tổng Nợ bằng tổng Có | Không phát hiện khoản mở gắn nhầm khách hàng hoặc nhà cung cấp. | Đối soát theo đối tượng, chứng từ, hạn thanh toán và tài khoản. |
| Nạp cả open items và GL control balance | Ghi nhận công nợ hai lần. | Xác định cơ chế tạo journal và loại trừ phần tương ứng. |
| Ghi giá trị tài sản thuần như một dòng GL bổ sung | Tài sản bị ghi cao hơn hoặc sai cấu trúc gộp/hao mòn. | Ghi nguyên giá và hao mòn riêng; giá trị thuần dùng để báo cáo. |
| Chỉ đối chiếu tổng AR | Không phát hiện hoán đổi BP-A/B hoặc sai tuổi nợ. | Kiểm tra từng source key, target key, hạn và số tiền. |
| Sửa bảng mapping nhưng không giữ R1 log | Mất dấu vết lỗi và không giải thích được thay đổi. | Giữ R1, đánh dấu dòng sai và lưu R2 riêng. |
| Nạp chồng R2 lên R1 | Có thể tạo khoản mở trùng. | Reset/đảo hợp lệ trong môi trường thử trước khi chạy lại. |
| Retry toàn bộ dữ liệu khi một dòng bị reject | Tạo trùng bản ghi đã nạp thành công. | Retry có kiểm soát theo source key và trạng thái. |
| Quyết định rollback quá muộn | Không còn đủ thời gian phục hồi và xác minh trước hạn mở. | Tính trước cửa sổ 75 phút; mốc cuối là 22:45. |
| Đưa giao dịch sau cutoff vào snapshot | Sai số dư mở đầu và đối soát. | Tách delta/post-cutover khỏi ảnh chốt 20:00. |
| Dùng log kỹ thuật thay sign-off nghiệp vụ | Dữ liệu chưa được chủ sở hữu xác nhận. | Lưu riêng quyết định dự án, nhật ký kỹ thuật và xác nhận nghiệp vụ. |

## 17. Bài tập áp dụng

Sử dụng bộ số CD-09 đã nêu ở phần 6. Không thay đổi khóa, số tiền, đơn vị, thời điểm hoặc giả định. Thực hiện độc lập trước khi xem phần tự đối chiếu.

**Yêu cầu:**

1. Lập bảng GL opening balance với tổng Nợ/Có và giải thích cách thể hiện tài sản cố định.
2. Xác định số dư AR/AP chi tiết và cách liên kết với tài khoản kiểm soát.
3. Phân tích lỗi R1: tính chênh lệch theo BP-A và BP-B theo quy ước đích trừ nguồn; giải thích vì sao TB vẫn cân nhưng dữ liệu không thể ký.
4. Đề xuất các bước xử lý R1 và điều kiện để chạy R2 mà không nạp chồng.
5. Xác định thời điểm muộn nhất phải bắt đầu rollback và giải thích quyết định hoãn.
6. Sau R2, tính số dư AR và tiền gửi sau khi thu 20 triệu từ AR-01; nêu vì sao giao dịch này không thuộc snapshot cutoff.
7. Xác định cách tiếp nhận OFF-09 để không ghi nhận hai lần.
8. Nêu hồ sơ và chữ ký cần có trước khi ban chỉ đạo phê duyệt mở lại.

### 17.1. Tự đối chiếu

| Nội dung | Kết quả |
|---|---|
| Tổng Nợ/Tổng Có | 350/350 triệu VND. |
| Tài sản cố định | Nguyên giá Nợ 120; hao mòn lũy kế Có 30; giá trị thuần 90. Không ghi thêm 90 vào GL. |
| AR | BP-A 80 và BP-B 50; tổng 130. |
| AP | BP-C 70. |
| R1 | BP-A: 50 – 80 = -30; BP-B: 80 – 50 = +30; tổng chênh lệch bằng 0 nhưng khóa đối tượng sai. |
| R2 | AR-01 → BP-A; AR-02 → BP-B; mỗi source key có đúng một dòng. |
| Rollback | 45 + 15 + 15 = 75 phút; bắt đầu muộn nhất 22:45 để giữ hạn 00:00. |
| Sau thu tiền thử | BP-A/AR-01 còn 60; BP-B/AR-02 còn 50; NH-01 tăng 40 lên 60. |
| OFF-09 | Phát sinh 21:55 sau cutoff 20:00; nhập đúng một lần trên hệ thống được chọn sau mở lại, theo dõi riêng. |

## 18. Checklist trước khi ký số dư và mở hệ thống

### Mốc và dữ liệu nguồn

- [ ] Cutoff có ngày, giờ, timezone và người xác nhận.
- [ ] Snapshot và bản phục hồi đã được xác minh.
- [ ] Giao dịch trong/ngoài cutoff được phân loại; delta và giao dịch ngoại tuyến có danh sách riêng.
- [ ] Khóa nguồn, khóa đích và mapping version được lưu.

### GL và subledger

- [ ] Tổng Nợ bằng tổng Có theo cùng phạm vi.
- [ ] AR/AP khớp theo từng đối tác, chứng từ, hạn thanh toán và tài khoản.
- [ ] Inventory khớp item, kho, vị trí, đơn vị, số lượng và giá trị.
- [ ] Fixed asset khớp nguyên giá, hao mòn và giá trị thuần.
- [ ] Bank/cash khớp số dư và sao kê.
- [ ] Không nạp trùng control account do open items tự sinh journal.
- [ ] Không ghi lặp giá trị tài sản thuần hoặc tồn kho.

### Chạy thử, sửa lỗi và phục hồi

- [ ] R1 và lỗi mapping được lưu; dòng sai được đánh dấu.
- [ ] R2 chạy sau reset/đảo hợp lệ, không nạp chồng.
- [ ] Mỗi source key chỉ có một bản ghi đúng.
- [ ] Nhánh thiếu trường bắt buộc được từ chối và retry đúng thứ tự.
- [ ] Báo cáo chênh lệch trước/sau được đối chiếu độc lập.
- [ ] Cửa sổ rollback 75 phút được giữ; mốc quyết định cuối là 22:45.
- [ ] OFF-09 được quản lý riêng và nhập đúng một lần sau mở lại.

### Phê duyệt và bàn giao

- [ ] Trưởng tài chính ký công nợ và GL.
- [ ] Trưởng kho ký số lượng và giá trị.
- [ ] Trưởng vận hành xác nhận thời gian và khả năng phục hồi.
- [ ] Ban chỉ đạo ký quyết định cuối.
- [ ] Run ID, thời điểm, mapping sai/đúng, báo cáo chênh lệch và người thực hiện/kiểm tra được lưu.
- [ ] Tác vụ nền, giao diện, kết nối và nhân sự trực đã sẵn sàng.
- [ ] Giao dịch đầu tiên sau mở được theo dõi và đối soát.

**Đầu ra cần đạt:** một bộ số dư GL đầu kỳ cân bằng và có thể truy vết về cutoff, các khoản mở được liên kết đúng đối tượng/chứng từ, sổ phụ khớp tài khoản kiểm soát, dữ liệu tài sản và tồn kho được thể hiện đúng giá trị gộp/thuần, lỗi mapping được xử lý có nhật ký, và quyết định mở hệ thống dựa trên thời gian phục hồi cùng sign-off của các chủ nghiệp vụ.
