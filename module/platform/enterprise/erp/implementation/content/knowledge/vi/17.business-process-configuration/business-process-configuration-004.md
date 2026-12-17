# Quy tắc định khoản tự động và liên kết phân hệ với sổ cái

## 1. Vì sao ERP cần quy tắc định khoản tự động?

Trong ERP, một nghiệp vụ thường bắt đầu ở phân hệ vận hành rồi mới tạo ra ảnh hưởng kế toán. Nhân viên mua hàng lập đơn mua; kho xác nhận nhận hàng; kế toán ghi nhận hóa đơn nhà cung cấp; bộ phận thanh toán chi tiền. Ở luồng bán hàng, nhân viên tạo đơn, kho giao hàng, hệ thống lập hóa đơn, ghi nhận doanh thu, giá vốn và công nợ. Nếu mỗi người phải tự chọn tài khoản cho từng dòng giao dịch, doanh nghiệp dễ ghi sai tài khoản, bỏ sót bút toán, dùng sai chiều phân tích hoặc tạo ra kết quả không nhất quán giữa các pháp nhân.

**Quy tắc định khoản tự động (automatic account determination)** là tập hợp điều kiện và cấu hình để ERP xác định tài khoản kế toán cần dùng khi một sự kiện nghiệp vụ phát sinh. **Liên kết phân hệ với sổ cái (subledger-to-GL integration)** là cơ chế chuyển các bút toán từ phân hệ nguồn sang sổ cái tổng hợp (General Ledger – GL), đồng thời giữ tham chiếu để truy ngược về chứng từ và đối tượng công nợ/tồn kho liên quan.

Trong dịch vụ **ERP_IMPLEMENTATION**, hai năng lực này phải được thiết kế cùng quy trình, COA, dimension, tích hợp, phân quyền, migration và kiểm thử liên phòng ban. Một cấu hình có thể tạo bút toán cân Nợ/Có nhưng vẫn sai nếu chọn nhầm tài khoản doanh thu, sai pháp nhân, thiếu cost center hoặc không liên kết được với chứng từ nguồn.

Mục tiêu không chỉ là “ERP tự sinh journal”. Mục tiêu là mỗi sự kiện được ghi nhận **đúng bản chất, đúng thời điểm, đúng pháp nhân, đúng tài khoản và dimension, đúng kỳ**, có thể đối soát và truy vết từ sổ cái về nghiệp vụ.

### Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt account determination, posting profile, subledger, journal và GL.
- Xác định các dữ liệu đầu vào quyết định tài khoản: loại sự kiện, phân hệ, nhóm hàng/đối tượng, pháp nhân, kho, thuế, dimension và ngày hiệu lực.
- Thiết kế quy tắc có thứ tự ưu tiên, fallback, xử lý ngoại lệ và kiểm soát thay đổi.
- Theo dõi luồng bút toán từ mua hàng, kho, bán hàng, công nợ và thanh toán sang GL.
- Xây dựng ma trận kiểm thử, đối soát subledger–GL và tiêu chí nghiệm thu trước cutover.

## 2. Phân biệt các khái niệm cốt lõi

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Account determination** | Chọn tài khoản theo sự kiện và dữ liệu giao dịch | Nhận hàng mua làm tăng hàng tồn và ghi Có tài khoản nhận hàng chưa có hóa đơn |
| **Posting rule** | Quy tắc xác định bút toán, dấu Nợ/Có, điều kiện ghi và tài khoản | Khi xác nhận giao hàng, ghi nhận giá vốn và giảm hàng tồn theo phương pháp định giá |
| **Posting profile** | Cấu hình liên kết loại giao dịch/nhóm đối tượng với tài khoản kiểm soát hoặc tài khoản đối ứng theo cách gọi của từng ERP | Nhóm khách hàng thương mại dùng tài khoản phải thu kiểm soát tương ứng |
| **Subledger** | Sổ chi tiết theo đối tượng hoặc nghiệp vụ | Công nợ từng khách hàng, nhà cung cấp; chi tiết tài sản cố định; chi tiết tồn kho |
| **General Ledger (GL)** | Sổ cái tổng hợp theo tài khoản, pháp nhân, kỳ và dimension | Tài khoản phải thu tổng hợp, doanh thu, giá vốn, tiền gửi |
| **Journal entry** | Bút toán gồm các dòng Nợ/Có và thông tin tham chiếu | Nợ 1311/Có 5111 khi ghi nhận hóa đơn bán chịu |
| **Control account** | Tài khoản GL tổng hợp được đối chiếu với số dư subledger | Tổng phải thu khách hàng trên GL khớp tổng chi tiết AR |
| **Source document/reference** | Chứng từ nguồn và ID liên kết | PO-08, GR-81, IV-81 hoặc SO-08, DL-81, AR-08 |

Tên menu, đối tượng cấu hình và cách gọi posting profile khác nhau giữa các sản phẩm ERP, phiên bản và module. Bài này mô tả **nguyên tắc nghiệp vụ trung lập sản phẩm**; khi triển khai phải xác minh đúng tài liệu phiên bản, edition và cấu hình đang dùng, không suy ra đường dẫn menu từ tên khái niệm.

### 2.1. Vì sao subledger và GL cùng tồn tại?

Subledger giữ chi tiết cần thiết để vận hành và quản lý đối tượng:

- AR lưu hóa đơn, khoản thu, ngày đến hạn, khách hàng, phân bổ và số dư còn phải thu.
- AP lưu hóa đơn nhà cung cấp, khoản thanh toán, ngày đến hạn và số dư còn phải trả.
- Inventory lưu mã hàng, kho, vị trí, lô/serial, số lượng và giá trị.
- Fixed Assets lưu nguyên giá, ngày đưa vào sử dụng, khấu hao, điều chuyển và thanh lý.

GL tổng hợp các ảnh hưởng tài chính theo tài khoản và dimension. Ví dụ, một nghìn hóa đơn khách hàng có thể tạo hàng nghìn dòng trong AR nhưng tổng của chúng phải đối chiếu với tài khoản phải thu kiểm soát trên GL.

**Không nên để người dùng tự ghi bút toán trực tiếp vào control account** nếu chính sách hệ thống yêu cầu số dư phải được quản lý qua subledger. Nếu ghi trực tiếp, tổng GL có thể không còn khớp với chi tiết AR/AP hoặc tồn kho. Ngoại lệ phải có quyền, lý do, quy trình và cách đối soát riêng.

## 3. Luồng từ sự kiện nghiệp vụ đến sổ cái

Một luồng định khoản tự động điển hình:

~~~text
Sự kiện nghiệp vụ
(nhận hàng / giao hàng / hóa đơn / thanh toán)
                |
                v
Chứng từ nguồn và dữ liệu giao dịch
(pháp nhân, đối tượng, item, kho, thuế, dimension, ngày)
                |
                v
Kiểm tra điều kiện và trạng thái chứng từ
(được duyệt? hợp lệ? kỳ mở? không trùng?)
                |
                v
Account determination / posting rules
(tài khoản, dấu Nợ/Có, dimension, tiền tệ)
                |
                v
Subledger hoặc valuation layer
(AR / AP / Inventory / Assets / Cash)
                |
                v
Journal / posting batch
(source ID, journal ID, posting date, currency)
                |
                v
General Ledger
(control account, revenue, expense, asset, liability)
                |
                v
Reconciliation / reporting / audit trail
~~~

Một số ERP ghi đồng bộ ngay khi người dùng xác nhận chứng từ; một số tạo batch hoặc journal chờ posting; một số xử lý qua middleware hoặc dịch vụ kế toán riêng. Dù mô hình nào, cần xác định **thời điểm bút toán có hiệu lực**, trạng thái lỗi và cách xử lý gửi lại.

### 3.1. Bốn câu hỏi trước khi cho phép posting

1. **Sự kiện nào đã xảy ra?** Đơn được duyệt, hàng đã nhận, hàng đã giao, hóa đơn đã chấp nhận hay tiền đã vào ngân hàng?
2. **Chứng từ có hợp lệ không?** Có đủ tham chiếu, quyền, số lượng, giá trị, thuế và trạng thái không?
3. **Tài khoản nào phản ánh đúng bản chất?** Tài khoản nguồn, tài khoản đối ứng, tài khoản trung gian và dimension nào áp dụng?
4. **Có thể truy vết và đối soát không?** ID chứng từ, ID journal, subledger, GL và người thực hiện có liên kết không?

Không được tạo bút toán chỉ vì người dùng bấm nút nếu điều kiện nghiệp vụ chưa đạt. Ví dụ, tạo PO chưa đồng nghĩa hàng đã nhập kho; gửi payment file chưa đồng nghĩa tiền đã được ngân hàng ghi nợ.

## 4. Dữ liệu đầu vào để xác định tài khoản

Account determination thường dựa trên nhiều thuộc tính. Một quy tắc tốt phải ghi rõ **điều kiện áp dụng, tài khoản đích, dấu, ngày hiệu lực và thứ tự ưu tiên**.

| Thuộc tính | Câu hỏi | Ví dụ ảnh hưởng |
|---|---|---|
| **Legal entity/company** | Pháp nhân nào ghi sổ? | LE01 dùng local COA và posting setup riêng |
| **Transaction/event type** | Sự kiện là nhận hàng, hóa đơn, xuất kho, trả hàng hay thanh toán? | Receipt khác invoice và payment |
| **Source module** | Giao dịch đến từ mua hàng, bán hàng, kho, tài sản hay tiền? | Inventory issue khác sales invoice |
| **Item/product group/valuation class** | Hàng thuộc nhóm định giá nào? | Nguyên vật liệu, hàng hóa, thành phẩm |
| **Customer/vendor group** | Đối tượng thuộc nhóm công nợ nào? | Khách nội địa, khách xuất khẩu, NCC dịch vụ |
| **Warehouse/site/location** | Kho/địa điểm nào phát sinh? | Kho thành phẩm, kho nguyên liệu, kho hàng gửi |
| **Tax code/tax category** | Loại thuế nào được áp dụng? | Thuế đầu vào, đầu ra, miễn/không chịu thuế theo chính sách |
| **Payment method/bank account** | Tiền đi/đến qua phương tiện nào? | Tài khoản ngân hàng VND, clearing, tiền mặt |
| **Account assignment** | Chi phí/doanh thu thuộc đối tượng nào? | Cost center, project, asset, production order |
| **Dimension** | Phân tích theo BU, profit center, region hay channel nào? | BU-RET, PC-RET, SOUTH, ONLINE |
| **Currency** | Đồng tiền giao dịch/chức năng/trình bày là gì? | Ngoại tệ có thể phát sinh chênh lệch tỷ giá |
| **Posting date/effective date** | Quy tắc nào có hiệu lực tại ngày ghi sổ? | Tài khoản mới áp dụng từ kỳ sau |

Không phải ERP nào cũng sử dụng tất cả thuộc tính này trong một rule. Có hệ thống xác định tài khoản từ posting profile, có hệ thống dùng account category/valuation class, có hệ thống kết hợp tài khoản trên item, warehouse, tax và journal setup. Cần lập bản đồ đúng khả năng sản phẩm và cấu hình mục tiêu.

## 5. Thiết kế quy tắc định khoản tự động

### 5.1. Bắt đầu từ sự kiện và bút toán mong đợi

Đừng bắt đầu bằng câu hỏi “cần cấu hình tài khoản nào ở menu nào?”. Hãy bắt đầu bằng việc mô tả:

- Sự kiện và trạng thái chứng từ.
- Điều kiện ghi nhận kế toán.
- Đối tượng bị ảnh hưởng.
- Tài khoản Nợ/Có mong đợi theo chính sách.
- Dimension, pháp nhân, tiền tệ và ngày ghi sổ.
- Tài liệu tham chiếu và cách đảo/điều chỉnh.

Ví dụ, khi nhận hàng mua theo phương pháp tồn kho liên tục, doanh nghiệp có thể ghi tăng hàng tồn và ghi Có tài khoản nhận hàng chưa có hóa đơn (GRNI/GRIR hoặc tài khoản trung gian tương đương). Khi hóa đơn nhà cung cấp được chấp nhận và khớp với receipt, tài khoản trung gian được đối ứng và công nợ phải trả phát sinh. Đây là hai sự kiện khác nhau nên không được ghi cả tồn kho và AP hai lần.

### 5.2. Ma trận sự kiện – tài khoản

| Sự kiện | Tài khoản Nợ thường gặp | Tài khoản Có thường gặp | Điều kiện cần xác minh |
|---|---|---|---|
| Nhận hàng mua (perpetual inventory) | Hàng tồn kho/chi phí nhận hàng | GRNI/nhận hàng chưa hóa đơn | Receipt hợp lệ, item valuation, kho và kỳ |
| Ghi hóa đơn mua khớp receipt | GRNI, thuế đầu vào được khấu trừ nếu đủ điều kiện, chênh lệch theo chính sách | AP nhà cung cấp | Matching, tax code, vendor group, invoice status |
| Thanh toán nhà cung cấp | AP | Bank/cash/clearing | Payment được phê duyệt, ngân hàng/tiền, xác nhận trạng thái |
| Ghi hóa đơn bán chịu | AR | Doanh thu, thuế đầu ra nếu áp dụng | Invoice hợp lệ, khách hàng, loại doanh thu, thuế |
| Xuất kho ghi giá vốn | Giá vốn hàng bán | Hàng tồn kho | Delivery/issue hợp lệ, valuation và cost layer |
| Thu tiền khách hàng | Bank/cash/clearing | AR | Bank statement/receipt, matching và phân bổ |
| Nhận hàng khách trả | Hàng tồn kho/returns inspection hoặc tài khoản phù hợp | Tài khoản đối ứng theo luồng trả hàng | Hàng trả được xác nhận, tình trạng và giá trị |
| Ghi credit note | Giảm trừ doanh thu/thuế điều chỉnh theo chính sách | AR | Credit note được duyệt, tham chiếu invoice gốc |
| Khấu hao tài sản | Chi phí khấu hao | Hao mòn lũy kế | Asset book, ngày bắt đầu, phương pháp và kỳ |

Đây là mẫu khái niệm. Tài khoản và thời điểm ghi nhận thực tế phụ thuộc phương pháp kế toán, cấu hình định giá, chế độ áp dụng và chính sách doanh nghiệp.

### 5.3. Xác định thứ tự ưu tiên của rule

Khi nhiều điều kiện cùng có thể khớp, phải xác định quy tắc ưu tiên. Một thứ tự tham khảo:

1. Quy tắc đặc biệt theo pháp nhân + sự kiện + loại giao dịch.
2. Quy tắc theo nhóm đối tượng/hàng hóa + sự kiện.
3. Quy tắc theo tài khoản assignment, kho, tax code hoặc dimension.
4. Quy tắc mặc định cấp pháp nhân/phân hệ.
5. Nếu không có quy tắc hợp lệ: đưa vào exception queue hoặc chặn posting.

Không được để một rule mặc định rộng ghi đè quy tắc đặc biệt. Cũng không được tự động dùng một tài khoản suspense để bỏ qua mọi lỗi thiếu mapping mà không có owner, cảnh báo và thời hạn xử lý.

### 5.4. Ngày hiệu lực và version

Rule phải có:

- Ngày bắt đầu và kết thúc hiệu lực.
- Pháp nhân, sổ, loại tiền và phạm vi áp dụng.
- Người tạo, người kiểm tra và người phê duyệt.
- Change request hoặc quyết định thay đổi.
- Test case chứng minh rule mới không làm sai giao dịch cũ.

Nếu tài khoản doanh thu mới áp dụng từ 01/07, giao dịch ngày 30/06 phải dùng rule cũ theo chính sách; không được sửa hồi tố chỉ vì cấu hình hiện tại đã đổi. Báo cáo lịch sử cần biết rule/version nào đã tạo ra journal.

## 6. Ví dụ cấu hình tài khoản theo nhóm nghiệp vụ

### 6.1. Hàng tồn kho và giá vốn

| Điều kiện | Tài khoản ví dụ | Ý nghĩa |
|---|---|---|
| Item group = RAW, receipt | 1521 | Nguyên vật liệu |
| Item group = TRADE, receipt | 1561 | Hàng hóa |
| Item group = FINISHED, receipt | 1551 | Thành phẩm |
| Inventory issue to sale, item valuation group | 6321 | Giá vốn hàng bán |
| Inventory adjustment, approved reason | 1381/3381 hoặc tài khoản được duyệt | Chênh lệch kiểm kê tùy bản chất |
| GRNI receipt event | 3318 hoặc tài khoản trung gian được thiết kế | Hàng đã nhận, hóa đơn chưa ghi nhận |

Các mã trên chỉ là **mã ví dụ**, không phải khuyến nghị áp dụng trực tiếp. Một ERP có thể dùng tài khoản định giá theo item group/valuation class; hệ thống khác có thể cấu hình theo category hoặc posting setup. Phải kiểm tra cả bút toán và báo cáo valuation.

### 6.2. Công nợ khách hàng và nhà cung cấp

| Điều kiện | Tài khoản kiểm soát ví dụ | Mục tiêu |
|---|---|---|
| Customer group = DOMESTIC | 1311 | Phải thu khách hàng trong nước |
| Customer group = EXPORT | 1312 | Phải thu khách hàng xuất khẩu |
| Vendor group = GOODS | 3311 | Phải trả nhà cung cấp hàng hóa |
| Vendor group = SERVICE | 3312 | Phải trả nhà cung cấp dịch vụ |

Nếu doanh nghiệp dùng một tài khoản control chung cho AR hoặc AP, chi tiết khách hàng/nhà cung cấp vẫn nằm ở subledger và dimension/đối tượng. Không tạo quá nhiều control account nếu không có nhu cầu báo cáo hoặc chính sách rõ.

### 6.3. Doanh thu và giảm trừ

| Điều kiện | Tài khoản ví dụ |
|---|---|
| Product group = GOODS | 5111 – Doanh thu hàng hóa |
| Product group = SERVICE | 5112 – Doanh thu dịch vụ |
| Discount/credit note | 5211 – Giảm trừ doanh thu |
| Sales return | 5212 hoặc tài khoản giảm trừ được duyệt |
| COGS | 6321 |

Không suy ra tài khoản doanh thu chỉ từ nhóm khách hàng nếu bản chất doanh thu được quyết định bởi sản phẩm/dịch vụ hoặc loại hợp đồng. Rule phải nhất quán với cách phân loại được phê duyệt.

### 6.4. Thuế và tài khoản tiền

Tax code có thể quyết định tài khoản thuế đầu vào/đầu ra hoặc tài khoản thuế chờ xử lý theo cấu hình và điều kiện áp dụng. Tài khoản ngân hàng thường được xác định theo bank account, currency hoặc payment method. Cần kiểm tra:

- Loại thuế, điều kiện khấu trừ/ghi nhận và pháp nhân áp dụng.
- Tài khoản thuế phải nộp/được khấu trừ và cách xử lý thuế điều chỉnh.
- Ngân hàng, đồng tiền, tài khoản clearing và phí ngân hàng.
- Giao dịch chưa được ngân hàng xác nhận có đang ở trạng thái pending hay không.

Không ghi nhận khoản thuế được khấu trừ chỉ vì mã thuế đã được chọn. Điều kiện chứng từ và quy định áp dụng cần được chủ kế toán/thuế xác nhận.

## 7. Ví dụ đầy đủ: mua hàng từ PO đến AP và thanh toán

Giả sử pháp nhân **LE01** mua **10 chiếc HH-01**, đơn giá **100.000 VND/chiếc**, không xét thuế, chiết khấu, cước hoặc chênh lệch tỷ giá trong ví dụ. Doanh nghiệp dùng phương pháp tồn kho liên tục và kiểm soát hóa đơn theo phần hàng đã nhận.

### 7.1. Dữ liệu chứng từ

| Chứng từ | Sự kiện | Số lượng/giá trị |
|---|---|---:|
| PR-01 | Yêu cầu mua đã duyệt | 10 chiếc |
| PO-01 | Đơn mua nhà cung cấp NCC-01 | 10 × 100.000 = **1.000.000 VND** |
| GR-01 | Nhận đủ hàng vào WH01 | 10 chiếc |
| IV-01 | Hóa đơn NCC-01 khớp receipt | **1.000.000 VND** |
| PAY-01 | Thanh toán được ngân hàng xác nhận | **1.000.000 VND** |

### 7.2. Bút toán theo từng sự kiện

**Khi chỉ tạo PO-01:** chưa ghi tăng tồn kho và chưa tạo AP chỉ vì đặt hàng, trừ trường hợp nghiệp vụ/chuẩn mực đặc biệt có yêu cầu khác được thiết kế riêng.

**Khi xác nhận GR-01 (nhận hàng):**

~~~text
Nợ 1561 – Hàng hóa                         1.000.000
  Có 3318 – Hàng đã nhận, chưa có hóa đơn            1.000.000
~~~

**Khi ghi nhận IV-01 đã khớp với GR-01:**

~~~text
Nợ 3318 – Hàng đã nhận, chưa có hóa đơn    1.000.000
  Có 3311 – Phải trả NCC-01                           1.000.000
~~~

**Khi ngân hàng xác nhận PAY-01:**

~~~text
Nợ 3311 – Phải trả NCC-01                  1.000.000
  Có 1121 – Tiền gửi ngân hàng                       1.000.000
~~~

Sau ba sự kiện:

- Tồn kho tăng **10 chiếc**, giá trị **1.000.000 VND**.
- AP của NCC-01 sau hóa đơn là **1.000.000 VND**, sau thanh toán còn **0**.
- Tài khoản nhận hàng chưa hóa đơn 3318 được đối trừ **0** sau khi IV-01 được ghi nhận đúng.
- Tiền gửi ngân hàng giảm **1.000.000 VND** sau khi giao dịch thanh toán được xác nhận.

### 7.3. Ma trận account determination của ví dụ

| Sự kiện | Điều kiện rule | Nợ | Có | Dimension/tham chiếu |
|---|---|---|---|---|
| Receipt | LE01 + item group TRADE + WH01 | 1561 | 3318 | LE01, WH01, HH-01, GR-01, PO-01 |
| Supplier invoice | NCC group GOODS + invoice match | 3318 | 3311 | NCC-01, IV-01, GR-01, PO-01 |
| Payment | Bank account VND-01 + payment confirmed | 3311 | 1121 | NCC-01, PAY-01, bank reference |

Nếu invoice được ghi nhận trước receipt theo chính sách và quy trình của doanh nghiệp, bút toán có thể dùng tài khoản chờ nhận hàng/chưa nhận hóa đơn khác. Không ép ví dụ này thành một sơ đồ bắt buộc cho mọi ERP.

### 7.4. Trường hợp nhận một phần

Nếu PO-01 đặt 10 chiếc nhưng GR-01 chỉ nhận 6 chiếc, giá trị nhận là **600.000 VND**, còn 4 chiếc chưa nhận. Khi hóa đơn được phép lập theo phần đã nhận, IV-01 chỉ được khớp **600.000 VND**. Không ghi AP cho 1.000.000 nếu chưa có cơ sở ghi nhận phần còn lại; không tự đóng 4 chiếc chưa nhận.

Khi nhận tiếp 4 chiếc bằng GR-02, hệ thống tạo bút toán tương ứng cho phần còn lại và theo dõi riêng tham chiếu. Nếu hóa đơn gộp cả hai receipt, matching phải truy được từng dòng và không ghi nhận cùng giá trị hai lần.

## 8. Ví dụ đầy đủ: bán hàng từ giao hàng đến thu tiền

Giả sử LE01 bán chịu **10 chiếc HH-01** cho KH-01, đơn giá **120.000 VND/chiếc**, giá vốn **70.000 VND/chiếc**. Không xét thuế và chiết khấu. ERP dùng tồn kho liên tục và ghi nhận giá vốn khi giao hàng.

### 8.1. Dữ liệu nghiệp vụ

| Chứng từ | Sự kiện | Giá trị |
|---|---|---:|
| SO-01 | Đơn bán được duyệt | 10 chiếc |
| DL-01 | Giao đủ 10 chiếc | Giá vốn 700.000 VND |
| AR-01 | Hóa đơn bán chịu | 1.200.000 VND |
| RC-01 | Thu tiền và ngân hàng xác nhận | 1.200.000 VND |

### 8.2. Bút toán

**Khi ghi nhận hóa đơn AR-01:**

~~~text
Nợ 1311 – Phải thu KH-01                  1.200.000
  Có 5111 – Doanh thu hàng hóa                      1.200.000
~~~

**Khi xác nhận DL-01 và xuất kho theo chính sách:**

~~~text
Nợ 6321 – Giá vốn hàng bán                 700.000
  Có 1561 – Hàng hóa                                 700.000
~~~

**Khi nhận RC-01 và xác nhận tiền:**

~~~text
Nợ 1121 – Tiền gửi ngân hàng             1.200.000
  Có 1311 – Phải thu KH-01                          1.200.000
~~~

Kết quả:

- Doanh thu: **1.200.000 VND**.
- Giá vốn: **700.000 VND**.
- Lãi gộp: **500.000 VND**.
- AR của KH-01 sau thu tiền: **0**.
- Tồn kho giảm 10 chiếc và giảm giá trị **700.000 VND**.

Nếu hóa đơn được lập trước giao hàng, thời điểm ghi nhận giá vốn có thể vẫn theo sự kiện xuất/giao đủ điều kiện. Không được suy ra ghi nhận doanh thu và ghi nhận giá vốn nhất thiết xảy ra cùng một thao tác hoặc cùng thời điểm nếu chính sách kế toán và quy trình không quy định như vậy.

## 9. Liên kết các phân hệ với GL

### 9.1. Bản đồ phân hệ và tài khoản kiểm soát

| Phân hệ | Chi tiết subledger | Tài khoản GL thường liên quan | Điểm đối soát |
|---|---|---|---|
| **Procurement/AP** | Hóa đơn NCC, khoản thanh toán, số dư theo NCC | AP control, GRNI, thuế đầu vào, phí/chênh lệch | Tổng AP subledger = AP control; GRNI có tuổi và nguyên nhân |
| **Sales/AR** | Hóa đơn khách, credit note, khoản thu | AR control, doanh thu, giảm trừ, thuế đầu ra | Tổng AR subledger = AR control |
| **Inventory/Warehouse** | Số lượng, lô, vị trí, valuation layer | Inventory, GRNI, COGS, inventory adjustment | Inventory valuation = GL inventory |
| **Fixed Assets** | Nguyên giá, khấu hao, thanh lý | Asset cost, accumulated depreciation, depreciation expense | Asset register = GL theo book/account |
| **Cash/Bank** | Bank transaction, payment, receipt, clearing | Bank, cash, payment clearing, bank fee | Bank subledger/reconciliation = GL bank |
| **Payroll** | Lương, phụ cấp, khấu trừ theo nhân viên | Payroll payable, salary expense, tax/social liabilities | Payroll register = GL journal và khoản phải trả |
| **Projects/Manufacturing** | Chi phí dự án, WIP, production variance | WIP, inventory, expense, variance accounts | Cost roll-up và WIP subledger = GL |

Tài khoản cụ thể và thời điểm posting phụ thuộc cách ERP triển khai. Có hệ thống tích hợp trực tiếp từng subledger với GL; có hệ thống tạo journal batch; có hệ thống dùng một dịch vụ kế toán tập trung.

### 9.2. Ba mô hình tích hợp thường gặp

| Mô hình | Cách hoạt động | Ưu điểm | Kiểm soát cần có |
|---|---|---|---|
| **Posting trực tiếp/near real-time** | Chứng từ hợp lệ tạo journal gần như ngay lập tức | Số liệu GL cập nhật nhanh | Khóa giao dịch, rollback, xử lý lỗi và chống ghi trùng |
| **Batch posting** | Giao dịch được gom thành batch, kiểm tra rồi ghi GL | Có thể kiểm soát khối lượng và thời điểm | Batch ID, số lượng/giá trị control total, retry và hàng đợi lỗi |
| **Tích hợp qua middleware/finance hub** | Phân hệ gửi sự kiện/journal sang lớp trung gian rồi GL | Tách hệ thống, hỗ trợ nhiều nguồn | Correlation ID, mapping version, idempotency, dead-letter queue và reconciliation |

### 9.3. Trạng thái giao dịch và trạng thái kế toán

Một chứng từ có thể có nhiều trục trạng thái:

- **Nghiệp vụ:** tạo, duyệt, nhận/giao một phần, hoàn tất, hủy.
- **Subledger:** đã ghi chi tiết, còn mở, đã phân bổ hoặc đã đối trừ.
- **GL:** chưa tạo journal, journal chờ posting, đã ghi sổ, bị từ chối hoặc đã đảo.
- **Tích hợp:** chờ gửi, đã gửi, đã nhận, lỗi, retry hoặc cần đối soát.

Không gộp tất cả vào một nhãn “Completed”. Ví dụ, payment file đã được ngân hàng nhận không đồng nghĩa AP đã được đóng nếu chưa có bằng chứng thanh toán theo quy trình. Tương tự, hóa đơn draft không được tính vào AP đã ghi sổ nếu chính sách yêu cầu posting trước.

## 10. Dimension và phân bổ tài khoản

Tài khoản phản ánh bản chất kế toán; dimension phản ánh đơn vị, sản phẩm, khu vực, kênh hoặc trách nhiệm quản trị. Account determination phải xác định **tài khoản và dimension** phù hợp, không chỉ chọn mã tài khoản.

### 10.1. Ví dụ doanh thu

| Thuộc tính nguồn | Giá trị |
|---|---|
| Legal entity | LE01 |
| Product group | GOODS |
| Business unit | BU-RET |
| Profit center | PC-RET |
| Region | SOUTH |
| Channel | ONLINE |
| Account determined | 5111 – Doanh thu hàng hóa |

Khi ghi hóa đơn, dimension có thể được kế thừa từ dòng SO/Delivery hoặc được xác định theo quy tắc đã duyệt. Giá vốn cần giữ các chiều có liên quan để phân tích biên lợi nhuận cùng phạm vi. Không nên nhập lại dimension bằng tay ở từng bút toán nếu dữ liệu nguồn đã có và đáng tin cậy.

### 10.2. Quy tắc validation

- Tài khoản chi phí yêu cầu cost center thì không cho posting khi thiếu cost center, trừ ngoại lệ đã duyệt.
- BU phải hợp lệ với legal entity và ngày hiệu lực.
- Product group phải có tài khoản tồn/giá vốn phù hợp.
- Tax code phải có tài khoản thuế và điều kiện sử dụng hợp lệ.
- Dimension không hợp lệ hoặc hết hiệu lực phải bị chặn hoặc đưa vào exception queue.
- Nếu user ghi đè dimension được kế thừa, cần quyền và audit log theo mức rủi ro.

### 10.3. Phân bổ không được thay thế mapping

Nếu một tài khoản chi phí chung cần phân bổ theo cost center, phải có cost driver, kỳ, tỷ lệ và người phê duyệt. Không dùng một rule account determination để chia tùy tiện một số dư không có dữ liệu nền. Mapping tài khoản, gán dimension và allocation là ba lớp cần phân biệt.

## 11. Các tình huống đặc biệt cần thiết kế

### 11.1. Trả hàng và credit note

Trả hàng cần liên kết với giao dịch gốc, số lượng, lô/serial, tình trạng hàng và chính sách hoàn nhập. Credit note giảm công nợ/doanh thu theo quy định; hàng trả có thể nhập lại kho bán được, kho kiểm tra chất lượng hoặc kho hàng lỗi. Không mặc định mọi hàng trả đều làm tăng tồn bán được.

### 11.2. Chênh lệch giá mua và số lượng

Nếu hóa đơn NCC khác giá PO hoặc số lượng receipt, ERP cần xác định dung sai, tài khoản chênh lệch, workflow giữ hóa đơn và quyền duyệt. Không tự ghi chênh lệch vào chi phí chung để tránh xử lý ngoại lệ.

### 11.3. Cước mua và landed cost

Cước mua có thể được phân bổ vào giá trị hàng tồn hoặc xử lý theo chính sách kế toán. Cần xác định phần cước thuộc hàng còn tồn và phần thuộc hàng đã bán, phương pháp phân bổ, thời điểm ghi nhận và báo cáo valuation. Không nhầm cước mua với cước giao hàng cho khách.

### 11.4. Chênh lệch tỷ giá

Giao dịch ngoại tệ có thể phát sinh chênh lệch giữa ngày hóa đơn, ngày thanh toán và ngày đánh giá lại cuối kỳ. Cần xác định tỷ giá giao dịch, tài khoản realized/unrealized FX và cách xử lý theo chính sách kế toán. Không gộp chênh lệch tỷ giá vào doanh thu hoặc giá vốn nếu không có căn cứ.

### 11.5. Giao dịch liên công ty

Giao dịch giữa hai pháp nhân cần account determination cho intercompany AR/AP, doanh thu/chi phí nội bộ, hàng đang đi đường và tài khoản loại trừ hợp nhất. Mã đối tác nội bộ phải được truyền cùng journal để đối soát hai chiều. Bút toán elimination thường thuộc lớp hợp nhất, không thay thế ghi sổ pháp nhân.

### 11.6. Đảo bút toán và sửa sai

Khi journal đã ghi sổ, cách sửa thông thường là reversal/credit note/adjustment theo quy trình, không xóa âm thầm lịch sử. Phải giữ tham chiếu bút toán gốc, lý do, người duyệt, ngày đảo và kỳ ghi nhận. Nếu kỳ đã khóa, cần quyền và quy trình mở kỳ theo chính sách.

## 12. Kiểm soát thiết kế và vận hành account determination

### 12.1. Kiểm soát trước posting

- Chứng từ ở trạng thái đủ điều kiện và người dùng có quyền.
- Pháp nhân, sổ, kỳ, tiền tệ và ngày ghi sổ hợp lệ.
- Rule tài khoản và dimension có hiệu lực.
- Không thiếu hoặc trùng rule.
- Tổng Nợ bằng tổng Có theo tiền tệ kế toán và quy tắc làm tròn.
- Số lượng, giá trị, tax code, đối tượng và tham chiếu chứng từ hợp lệ.
- Không ghi trùng cùng source event hoặc cùng external ID.

### 12.2. Kiểm soát sau posting

- Journal có source document ID, source event ID, batch ID và mapping/rule version.
- Có thể drill-down từ GL đến subledger và chứng từ nguồn theo quyền.
- Tổng subledger khớp control account.
- Các tài khoản trung gian có tuổi, owner và lý do số dư.
- Lỗi tích hợp có hàng đợi, retry an toàn và báo cáo không xử lý.
- Bút toán thủ công vào control account được giới hạn và theo dõi riêng.
- Thay đổi rule có log, phê duyệt và kiểm thử hồi quy.

### 12.3. Phân tách nhiệm vụ (SoD)

| Vai trò | Quyền phù hợp |
|---|---|
| Business user | Tạo/chỉnh chứng từ nghiệp vụ trong phạm vi |
| Approver | Duyệt theo hạn mức và chính sách |
| Finance configuration owner | Đề xuất/cấu hình mapping tài khoản |
| Finance controller | Kiểm tra và phê duyệt quy tắc tài khoản theo thẩm quyền |
| IT administrator | Triển khai cấu hình đã duyệt, không tự quyết định bản chất kế toán |
| Internal control/audit | Kiểm tra log, quyền, thay đổi và đối soát |

Người tạo rule không nên tự phê duyệt rule trọng yếu nếu chính sách yêu cầu độc lập. Quyền sửa tài khoản control, tax posting, clearing và intercompany cần được giới hạn và rà soát định kỳ.

## 13. Quy trình triển khai cấu hình từ fit-gap đến go-live

### Bước 1. Thu thập chính sách kế toán và COA

Lấy COA theo pháp nhân, group COA nếu có, phương pháp định giá kho, chính sách doanh thu, công nợ, thuế, thanh toán, tài sản và kỳ kế toán. Ghi rõ chủ sở hữu và phiên bản được duyệt.

### Bước 2. Lập event-to-account matrix

Liệt kê sự kiện của từng phân hệ, bút toán mong đợi, tài khoản Nợ/Có, dimension, điều kiện và tham chiếu. Đưa cả happy path, ngoại lệ và reversal vào ma trận.

### Bước 3. Đối chiếu khả năng ERP và fit-gap

Xác định sản phẩm dùng posting profile, account category, valuation class, account segment, rule engine hay cơ chế khác. Phân loại phần đáp ứng chuẩn, phần cần cấu hình, tích hợp, extension hoặc thay đổi quy trình.

### Bước 4. Thiết kế rule và governance

Định nghĩa thứ tự ưu tiên, fallback, effective date, người tạo/duyệt, cách xử lý thiếu rule và cách thay đổi. Không để rule mặc định rộng che lỗi mapping.

### Bước 5. Cấu hình và kiểm thử đơn phân hệ

Thiết lập account determination, dimension derivation, posting profile và mapping. Chạy thử từng sự kiện với dữ liệu chuẩn và dữ liệu ngoại lệ.

### Bước 6. SIT liên phân hệ và tích hợp

Chạy P2P, O2C, inventory, cash, asset và các luồng liên quan từ đầu đến cuối. Kiểm tra journal, subledger, GL, queue, retry và báo cáo đối soát.

### Bước 7. UAT với người dùng và kế toán

Chủ quy trình, kế toán công nợ, kho, tài chính và kiểm soát xác nhận kết quả nghiệp vụ và bút toán. Người dùng phải kiểm tra cả trạng thái trước/sau posting và khả năng truy vết.

### Bước 8. Migration, cutover và hypercare

Chuyển COA, rule, opening balances và chứng từ mở; kiểm tra không ghi lại giao dịch lịch sử đã nằm trong số dư đầu kỳ. Sau go-live, theo dõi exception, control account, GRNI, valuation và lỗi batch mỗi ngày trong giai đoạn đầu.

## 14. Bộ kiểm thử SIT/UAT cho định khoản và GL

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| **ACC-01** | Receipt hàng hóa có item group và kho hợp lệ | Nợ inventory/Có GRNI theo rule đúng |
| **ACC-02** | Invoice mua khớp receipt | GRNI được đối trừ, AP đúng nhà cung cấp |
| **ACC-03** | Invoice mua vượt số lượng receipt | Bị giữ/chặn theo dung sai; không tạo AP sai |
| **ACC-04** | Payment được ngân hàng xác nhận | AP giảm, bank giảm, source reference giữ nguyên |
| **ACC-05** | Sales invoice theo product group | AR, revenue và tax (nếu có) đúng tài khoản |
| **ACC-06** | Delivery xuất kho | COGS/inventory đúng valuation và số lượng |
| **ACC-07** | Receipt khách hàng | Bank/clearing và AR được phân bổ đúng |
| **ACC-08** | Credit note/return | Giảm AR/doanh thu và xử lý hàng trả theo tình trạng |
| **ACC-09** | Thiếu account mapping | Posting bị chặn hoặc exception theo chính sách; không tự dùng account sai |
| **ACC-10** | Hai rule cùng khớp | Phát hiện xung đột; chỉ một rule hợp lệ theo precedence |
| **ACC-11** | Rule hết hiệu lực hoặc tài khoản bị khóa | Không dùng rule/tài khoản không hợp lệ |
| **ACC-12** | Retry cùng source event ID | Không tạo journal hoặc giao dịch trùng |
| **ACC-13** | Kỳ kế toán đã đóng | Chặn posting hoặc chuyển quy trình điều chỉnh được duyệt |
| **ACC-14** | Giao dịch ngoại tệ | Đúng tài khoản, tỷ giá và chênh lệch theo chính sách |
| **ACC-15** | Dimension bắt buộc bị thiếu | Không ghi sổ thiếu chiều; có thông báo và owner |
| **ACC-16** | Reversal journal | Có liên kết bút toán gốc, đảo đúng dấu và kỳ |
| **ACC-17** | Manual journal vào control account | Bị giới hạn theo quyền hoặc được cảnh báo/duyệt |
| **ACC-18** | Đối soát cuối ngày | Subledger khớp control account và báo cáo GL |

### 14.1. Bằng chứng cần lưu

- Phiên bản ERP, pháp nhân, ledger, cấu hình và mapping rule version.
- Chứng từ nguồn và ID sự kiện.
- Journal ID, batch ID, trạng thái posting và thời điểm.
- Dòng Nợ/Có, tài khoản, dimension, tiền tệ và tỷ giá.
- Báo cáo subledger và GL cùng kỳ.
- Log retry, lỗi mapping, người sửa và người duyệt.
- Kết quả đối soát và chấp nhận của chủ quy trình/kế toán.

Không chỉ chụp màn hình journal tổng. Cần lưu đủ bằng chứng để người khác tái thực hiện và truy ngược từ GL về chứng từ.

## 15. Đối soát subledger với GL

### 15.1. Nguyên tắc đối soát

Đối soát phải cùng:

- Pháp nhân và ledger.
- Ngày/kỳ ghi sổ và thời điểm trích xuất.
- Đồng tiền và quy tắc quy đổi.
- Phạm vi tài khoản/control account.
- Trạng thái giao dịch (posted, pending, reversed, unallocated).

Một báo cáo AR lấy đến 23:59 nhưng GL chỉ lấy đến 23:00 sẽ có chênh lệch thời điểm, không thể kết luận ngay là sai định khoản.

### 15.2. Các đối soát trọng yếu

| Đối soát | So sánh | Câu hỏi khi lệch |
|---|---|---|
| **AR** | Tổng số dư chi tiết khách hàng ↔ AR control account | Có journal manual, invoice chưa post, receipt chưa phân bổ hoặc lệch kỳ? |
| **AP** | Tổng số dư nhà cung cấp ↔ AP control account | Có invoice chờ, payment pending, credit note hoặc bút toán trực tiếp? |
| **Inventory** | Inventory valuation ↔ GL inventory | Có movement chưa post, sai valuation, adjustment hoặc khác thời điểm? |
| **GRNI/GRIR** | Hàng đã nhận chưa hóa đơn ↔ tài khoản trung gian | Receipt/invoice thiếu tham chiếu, hóa đơn lệch hoặc khoản treo quá lâu? |
| **Fixed assets** | Asset register ↔ cost/accumulated depreciation GL | Có asset chưa capitalized, khấu hao lệch kỳ hoặc thanh lý chưa post? |
| **Bank** | Bank reconciliation/subledger ↔ GL bank | Có giao dịch đang đi, phí, giao dịch chưa xác nhận hoặc nhập trùng? |
| **Tax** | Tax subledger/report ↔ tax GL accounts | Tax code sai, điều chỉnh thiếu hoặc kỳ kê khai khác kỳ kế toán? |

### 15.3. Xử lý chênh lệch

Mỗi chênh lệch cần mã, số tiền, nguyên nhân, ngày phát hiện, owner, hạn xử lý và bằng chứng. Phân loại:

- **Timing difference:** giao dịch hợp lệ nhưng ghi nhận ở hai hệ thống khác thời điểm.
- **Mapping error:** sai tài khoản hoặc dimension.
- **Missing/duplicate posting:** thiếu hoặc ghi trùng journal.
- **Data issue:** sai đối tượng, tiền tệ, số lượng, tham chiếu hoặc ngày.
- **Manual adjustment:** bút toán ngoài subledger.
- **Unresolved/unknown:** chưa xác định được nguyên nhân, cần escalation.

Không tự tạo journal cân số mà không xử lý nguyên nhân. Nếu có bút toán điều chỉnh, phải có căn cứ, người duyệt và quy tắc đảo/đánh giá kỳ sau.

## 16. Migration và cutover cấu hình định khoản

### 16.1. Những gì cần chuyển

- COA và hierarchy theo từng pháp nhân/ledger.
- Posting profiles/account determination rules và ngày hiệu lực.
- Item group, customer/vendor group, tax code, warehouse và valuation class.
- Dimension catalogue, defaulting/derivation và valid combinations.
- Tài khoản trung gian, clearing và control accounts.
- Opening balances, open invoices, open receipts, open deliveries và giao dịch đang xử lý.
- Mapping source ID–target ID và lịch sử cần truy vết.

### 16.2. Tránh ghi trùng khi chuyển đổi

Nếu opening AR đã bao gồm một hóa đơn cũ 1.000.000 VND, không được nhập lại hóa đơn đó như giao dịch mới và tạo thêm Nợ AR 1.000.000. Nếu tồn đầu kỳ đã chứa 10 chiếc, không được phát lại receipt cũ làm tồn tăng thêm lần nữa.

Cần phân biệt:

- **Opening balance:** số dư tại mốc cut-off, đã được kế toán xác nhận.
- **Open transaction:** chứng từ chưa hoàn tất cần tiếp tục xử lý trong ERP mới.
- **Historical/reference record:** dữ liệu tra cứu không tạo bút toán mới.
- **In-flight integration event:** sự kiện đang gửi/nhận, cần đối soát trước khi replay.

### 16.3. Cutover checklist kế toán

- Chốt ngày/giờ khóa giao dịch và posting date.
- Chốt COA, rule version và dimension version được đưa vào production.
- Đối soát trial balance, AR/AP, tồn kho, GRNI và bank.
- Kiểm tra tài khoản chưa mapping, rule xung đột và tài khoản bị khóa.
- Xác nhận opening balances không bị nhân đôi với open transactions.
- Chạy giao dịch smoke test cho P2P, O2C, receipt, payment và journal.
- Kiểm tra batch queue, scheduler, integration retry và lỗi pending.
- Chủ quy trình và kế toán ký xác nhận trước khi mở posting chính thức.

## 17. Bài tập vận dụng

### Đề bài

Một doanh nghiệp thương mại triển khai ERP cho pháp nhân LE01. Công ty dùng tồn kho liên tục, không xét thuế và tỷ giá trong bài tập. Quy tắc đã được kế toán phê duyệt:

- Hàng hóa mua vào: tài khoản tồn kho 1561.
- Hàng nhận chưa có hóa đơn: tài khoản trung gian 3318.
- Phải trả nhà cung cấp: 3311.
- Tiền gửi ngân hàng: 1121.
- Doanh thu hàng hóa: 5111.
- Giá vốn: 6321.
- Phải thu khách hàng: 1311.

Giao dịch:

1. PO-01 đặt **10 chiếc**, đơn giá **100.000 VND**.
2. GR-01 nhận đủ 10 chiếc.
3. IV-01 ghi nhận hóa đơn NCC-01 đúng 10 chiếc.
4. PAY-01 được ngân hàng xác nhận thanh toán 1.000.000 VND.
5. SO-01 bán chịu 10 chiếc, đơn giá **120.000 VND**.
6. DL-01 giao đủ; giá vốn theo giá trị tồn kho là **100.000 VND/chiếc**.
7. AR-01 lập hóa đơn 1.200.000 VND.
8. RC-01 thu đủ và ngân hàng xác nhận.

**Yêu cầu:**

1. Xác định bút toán Nợ/Có cho từng sự kiện.
2. Tính số dư cuối cùng của inventory, AP, AR, bank, revenue và COGS nếu không có số dư đầu kỳ.
3. Nêu những trường dữ liệu phải lưu để truy từ GL về PO/GR/IV và SO/DL/AR/RC.
4. Nếu gửi lại PAY-01 cùng external ID do timeout, ERP phải xử lý thế nào?
5. Nêu ba đối soát cần thực hiện trước khi đóng kỳ.

### Gợi ý tự đối chiếu

**P2P:**

- GR-01: Nợ 1561 **1.000.000**, Có 3318 **1.000.000**.
- IV-01: Nợ 3318 **1.000.000**, Có 3311 **1.000.000**.
- PAY-01: Nợ 3311 **1.000.000**, Có 1121 **1.000.000**.

**O2C:**

- AR-01: Nợ 1311 **1.200.000**, Có 5111 **1.200.000**.
- DL-01: Nợ 6321 **1.000.000**, Có 1561 **1.000.000**.
- RC-01: Nợ 1121 **1.200.000**, Có 1311 **1.200.000**.

**Số cuối theo phạm vi ví dụ:**

- Inventory: 1.000.000 − 1.000.000 = **0 VND**, tương đương 0 chiếc vì toàn bộ 10 chiếc đã được giao.
- AP NCC-01: **0 VND** sau thanh toán.
- AR KH-01: **0 VND** sau thu tiền.
- Bank: tăng ròng **200.000 VND** (thu 1.200.000, chi 1.000.000), giả sử không có số dư đầu kỳ.
- Revenue: **1.200.000 VND**; COGS: **1.000.000 VND**; gross profit: **200.000 VND**.

Khi gửi lại PAY-01 cùng external ID, hệ thống phải nhận diện cùng sự kiện và trả về trạng thái/kết quả giao dịch đã xử lý; không tạo journal hoặc lệnh chi thứ hai. Các đối soát tối thiểu: AP subledger với 3311; AR subledger với 1311; inventory valuation với GL inventory; bank statement/reconciliation với 1121.

## 18. Checklist trước khi nghiệm thu định khoản tự động

- [ ] Mỗi sự kiện nghiệp vụ có bút toán mong đợi, điều kiện posting và tham chiếu nguồn.
- [ ] Rule xác định tài khoản theo pháp nhân, sự kiện, nhóm hàng/đối tượng, kho, thuế và dimension phù hợp.
- [ ] Thứ tự ưu tiên, fallback, ngày hiệu lực và version được ghi rõ.
- [ ] Không có rule thiếu, rule chồng lấn hoặc tài khoản mặc định che lỗi.
- [ ] Control account được quản lý qua subledger theo chính sách; manual journal được giới hạn.
- [ ] Bút toán Nợ/Có cân và đúng dấu, tiền tệ, kỳ, pháp nhân.
- [ ] Dimension bắt buộc được gán/kế thừa và kiểm tra tổ hợp hợp lệ.
- [ ] Retry cùng source event ID không tạo trùng journal hoặc giao dịch.
- [ ] Reversal/credit note có liên kết chứng từ gốc và audit trail.
- [ ] Subledger AR/AP/Inventory/Assets/Bank đối chiếu được với GL.
- [ ] GRNI, clearing và các tài khoản trung gian có owner, tuổi và nguyên nhân số dư.
- [ ] Đã test happy path, partial, over/under, missing mapping, duplicate, closed period và ngoại tệ nếu thuộc phạm vi.
- [ ] Migration phân biệt opening balance, open transaction, historical record và in-flight event.
- [ ] Người tạo rule, người phê duyệt và người triển khai được phân quyền phù hợp.
- [ ] Kế toán, chủ quy trình, IT và kiểm soát đã ký nghiệm thu theo trách nhiệm.

## Kết luận

Quy tắc định khoản tự động biến sự kiện nghiệp vụ thành bút toán kế toán theo những điều kiện đã được doanh nghiệp phê duyệt. Muốn dữ liệu đáng tin cậy, ERP phải xác định đúng tài khoản, dimension, pháp nhân, kỳ và thời điểm; liên kết được subledger với GL; giữ tham chiếu từ journal về chứng từ nguồn; và có cơ chế kiểm soát rule, retry, reversal cùng đối soát. Khi event-to-account matrix, posting configuration, SIT/UAT và cutover reconciliation được thiết kế xuyên suốt, doanh nghiệp có thể tự động hóa ghi sổ mà vẫn duy trì khả năng kiểm tra, giải thích và kiểm soát tài chính.
