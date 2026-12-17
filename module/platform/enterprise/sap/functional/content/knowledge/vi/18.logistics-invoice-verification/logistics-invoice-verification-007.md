# Phân biệt planned delivery cost với chi phí bổ sung theo cách thiết kế

## 1. Mục tiêu và cách đặt câu hỏi

Một hóa đơn vận chuyển đến sau hóa đơn hàng hóa chưa đủ để kết luận đó là unplanned delivery cost. Nếu khoản cước đã được thiết kế trong điều kiện của PO và đã được ghi nhận khi nhận hàng, hóa đơn đến sau chủ yếu có nhiệm vụ đối chiếu và kết chuyển khoản đã ghi. Nếu nhập thêm toàn bộ cước như chi phí mới, cùng một khoản có thể bị ghi hai lần.

Ngược lại, một dòng “phí bổ sung” trên hóa đơn không nhất thiết phải đưa vào trường Unplanned Delivery Costs. Nó có thể là điều chỉnh giá hàng, khoản cước phát sinh chưa lập kế hoạch, dịch vụ mua riêng, hoặc chi phí khác cần một quy trình và đối tượng riêng.

Bài này giúp người học xác định:

1. Khoản chi thuộc nghiệp vụ nào và đã được thiết kế ở đâu.
2. Giá trị đã được ghi nhận lúc GR, invoice hoặc một quy trình khác chưa.
3. Hóa đơn cần tham chiếu dòng hàng, điều kiện delivery cost, chứng từ vận tải hay dịch vụ nào.
4. Chi phí sẽ đi vào tồn kho, đối tượng account assignment, chênh lệch giá hoặc G/L riêng theo thiết kế nào.
5. Khoản payable thuộc nhà cung cấp hàng hay nhà vận tải.
6. Làm sao chứng minh không ghi chi phí và công nợ trùng.

Sau bài, bạn có thể đọc PO conditions và history, phân biệt planned/unplanned với subsequent debit, tính ví dụ nhận từng phần, đối chiếu clearing, kiểm tra cách phân bổ chi phí bổ sung và thiết kế ca thử từ PO đến FI.

Các mã và số liệu dưới đây là dữ liệu đào tạo độc lập. Không có tình huống bắt buộc đi kèm. Các bảng mô tả kết quả kỳ vọng, không xác nhận đã chạy trên một hệ thống SAP cụ thể. Khi thực hành, dùng môi trường được phép và ánh xạ sang mã thật của đúng sản phẩm/release.

## 2. Bốn khái niệm không được đồng nhất

| Khái niệm | Câu hỏi cần trả lời | Ví dụ cách nhận diện |
|---|---|---|
| Planned delivery cost | Khoản giao nhận đã được mô hình hóa trong quy trình PO để ghi nhận/đối chiếu như delivery cost chưa? | Điều kiện cước trên PO item, vendor, basis, clearing và history |
| Unplanned delivery cost | Khoản bổ sung được ghi ở bước invoice theo cơ chế UDC nào? | Phân phối vào items hoặc G/L riêng theo cấu hình |
| Subsequent debit/credit | Giá trị của item đã invoiced cần được tăng/giảm sau đó bằng giao dịch gì? | Bổ sung giá trị cho lượng đã lập hóa đơn, không phải nhận thêm hàng |
| Dịch vụ/chi phí mua riêng | Doanh nghiệp đang mua một dịch vụ độc lập cần PO/SES/G/L/cost object riêng không? | Dịch vụ vận tải có chứng từ và phê duyệt riêng |

Planned/unplanned mô tả cách mô hình hóa và thời điểm ghi nhận chi phí giao nhận. Subsequent debit là loại giao dịch điều chỉnh giá trị của phần đã invoiced. Hai chiều này có thể giao nhau trong quy trình được hỗ trợ, nhưng không thay thế nhau.

Một dòng tăng giá hàng không tự thành freight. Một hóa đơn của nhà vận tải không tự phải dùng UDC header. Một khoản ghi G/L riêng cũng không tự được đưa vào giá vật tư.

SAP phân biệt delivery cost được lập ở PO và delivery cost nhập khi invoice; cách post khoản unplanned có thể là phân phối hoặc G/L riêng theo cấu hình. Xem [SAP Help — Delivery Costs (Planned and Unplanned)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/c370b6531de6b64ce10000000a174cb4.html).

### 2.1. “Biết trước” và “đã lập planned cost” khác nhau

Người mua có thể biết sẽ phát sinh cước, nhưng PO chỉ ghi số trong text hoặc một attachment. Nếu chưa có điều kiện/quy trình thực sự tạo ghi nhận delivery cost tại GR, không thể kết luận SAP đã lập planned delivery cost.

Ngược lại, có thiết kế tích hợp vận tải đưa chi phí vào quy trình delivery cost khi GR dù cách lấy giá khác nhập tay một số cố định trên PO. Phải đọc cơ chế thực tế thay vì chỉ tìm chữ “Freight” trên màn hình.

Bằng chứng planned cần nối được:

**PO/quy trình nguồn → điều kiện hoặc dữ liệu giao nhận → GR và giá trị clearing → invoice tham chiếu → đối chiếu số dư.**

Một label điều kiện chưa đủ. Nếu điều kiện chỉ phục vụ thống kê mà không tạo giá trị kế toán theo thiết kế, bảng bút toán planned trong bài không tự áp dụng.

### 2.2. Hóa đơn đến muộn không đổi bản chất

Khoản cước đã được ghi planned 800.000 khi GR vẫn là khoản cần settle planned delivery cost, dù carrier gửi invoice sau một tuần. Nó không trở thành unplanned chỉ vì AP clerk chưa nhận hóa đơn cùng ngày nhận hàng.

Nếu phát sinh thêm 80.000 ngoài khoản planned, cần xác định đó là variance của điều kiện planned hay một khoản bổ sung riêng hợp lệ. Không mặc định đưa cả 880.000 vào UDC và để clearing 800.000 treo.

### 2.3. Phân loại nghiệp vụ trước tài khoản

Trước khi nhập, trả lời:

- Cước mua vào, cước bán/giao khách hay điều chuyển nội bộ?
- Thuộc lô hàng/item/chuyến nào?
- Ai có nghĩa vụ thanh toán và ai phát hành hóa đơn?
- Đã có PO condition, service PO, freight settlement hoặc accrual nào?
- Khoản nào đã được ghi nhận vào giá trị?
- Hóa đơn là mới, thay thế, điều chỉnh hay bản gửi lại?
- Chính sách giá vốn/chi phí của doanh nghiệp yêu cầu cách xử lý nào?
- Hệ thống hỗ trợ cơ chế đó ra sao?

Bài hướng dẫn kiểm chứng cơ chế SAP, không quyết định thay doanh nghiệp mọi khoản cước đều phải vốn hóa. Mục đích chi, chính sách kế toán và thiết kế đã được duyệt là đầu vào của lựa chọn.

## 3. Cách đọc planned delivery cost

### 3.1. Dữ liệu trên PO item

Với khoản planned, ghi tối thiểu:

| Dữ liệu | Lý do cần đọc |
|---|---|
| PO và item | Phạm vi hàng chịu phí |
| Condition type và tính chất xử lý | Đúng delivery cost, statistical/accrual/relevance theo cấu hình |
| Cách tính | Fixed amount, quantity hoặc percentage của basis được cấu hình |
| Amount/rate/currency/price unit | Tính đúng giá trị, không sai hệ số |
| Condition basis | Lượng/giá trị nào tạo phí |
| Condition vendor/freight supplier | Ai sẽ được ghi payable |
| Account/accrual key và mapping liên quan | Giải thích clearing/đối ứng |
| GR history | Phần chi phí đã incurred/được ghi |
| Invoice history | Phần đã settle và còn mở |
| Thay đổi PO/condition | Có thay sau GR hoặc trước invoice không |

Mã condition hoặc G/L trong một client không có ý nghĩa phổ quát. Không sao chép tên mã của tài liệu khác rồi khẳng định môi trường đã hoạt động tương tự.

SAP mô tả planned cost có thể theo fixed amount, quantity hoặc percentage; freight vendor có thể khác nhà cung cấp nhận PO. Xem [SAP Help — Planned Delivery Costs trong Purchasing](https://help.sap.com/docs/SAP_ERP/967e1c2a6a8c4183b7e07d28e7574445/9c80b65334e6b54ce10000000a174cb4.html).

### 3.2. Clearing không phải payable của carrier

Trong mô hình planned thông thường, GR ghi nhận phần delivery cost cho lượng nhận và đối ứng tài khoản clearing của loại phí. Invoice đúng tham chiếu sẽ đối ứng khoản clearing đó và ghi payable cho invoicing party.

Vì vậy:

- Có clearing Có 800.000 sau GR chưa có nghĩa đã có open item carrier 800.000.
- Có invoice carrier 800.000 không được hiểu là tạo chi phí mới 800.000 nếu giá trị đã vào tồn/chi phí tại GR.
- Clearing và GR/IR hàng hóa là hai vai trò cần phân biệt.
- Payment không phát sinh chỉ vì invoice đã posted.

SAP mô tả planned delivery cost ghi clearing tại GR, còn đối ứng vào tồn hoặc chênh lệch tùy price control; invoice sau đó settle phần tương ứng. Xem [SAP Help — Planned Delivery Costs](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/975eb6531de6b64ce10000000a174cb4.html).

### 3.3. Nhà cung cấp hàng và carrier

Nếu supplier hàng M-HANG bán hàng10.000.000 còn carrier M-CUOC thu800.000, không ghi toàn bộ10.800.000 vào M-HANG rồi thêm invoice carrier 800.000 nữa.

Đọc condition vendor và invoicing party trước post. Mỗi invoice phải khớp chứng từ, tài khoản supplier và số tiền đúng nghĩa vụ. Nếu carrier thay đổi hợp lệ trong quy trình, lưu căn cứ và xác nhận phần đã ghi ở GR liên kết ra sao; không thay master/payment data để “chạy được invoice”.

Một invoice có cả goods và planned delivery cost của cùng invoicing party có thể được xử lý theo khả năng app. Nếu khác bên, tách đúng nghĩa vụ và không chọn nhầm goods items khi invoice chỉ là cước.

### 3.4. Tham chiếu khi nhập invoice

Có thể cần lựa chọn goods/service items, planned delivery costs hoặc cả hai theo ứng dụng. Với invoice carrier chỉ có planned cost, kiểm tra danh sách đề xuất là cost items còn mở, không phải nhận thêm lượng hàng.

Tài liệu SAP về Reference to Planned Delivery Costs mô tả các hướng tìm theo PO, vendor hoặc bill of lading và đề xuất dựa trên history. Tham chiếu đúng giúp settle đúng phần đã ghi. Xem [SAP Help — Reference to Planned Delivery Costs](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/1b6fb6531de6b64ce10000000a174cb4.html).

Không chọn chỉ theo amount trùng. Hai lô khác cùng800.000 vẫn là hai khoản khác. Dùng PO/item, condition, receipt/bill of lading và supplier để xác định.

## 4. Chi phí bổ sung khi nhập invoice

### 4.1. Các thiết kế cần phân biệt

| Thiết kế | Tác động cần kiểm tra | Điểm không được mặc định |
|---|---|---|
| UDC phân phối vào goods items | Giá trị tăng ở các item theo basis hỗ trợ | Không tự là chia theo số lượng |
| UDC phân phối có tính planned cost trong basis | Tập/basis phân phối khác | Không áp kết quả goods-only |
| UDC post G/L riêng | Khoản bổ sung vào G/L theo mapping | Không tự tăng giá trị material/PO account assignment |
| Subsequent debit cho phần đã invoiced | Tăng giá trị trên quantity reference đã settle | Không tăng quantity hàng |
| PO dịch vụ vận tải riêng | Chi phí theo service/receipt/assignment riêng | Không nhập trùng thêm vào UDC |
| Direct posting material/G/L trong phạm vi hỗ trợ | Có semantics khác invoice PO item | Không thay tùy tiện cơ chế planned clearing |

SAP cung cấp các lựa chọn UDC phân phối và G/L riêng, cùng khả năng quy tắc mở rộng trong sản phẩm/phạm vi phù hợp. Cần đọc cấu hình thực tế và simulation, không đoán theo tên trường. Xem [SAP Help — Unplanned Delivery Costs](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/c970b6531de6b64ce10000000a174cb4.html).

### 4.2. Chính sách phân bổ và công thức hệ thống

Doanh nghiệp có thể yêu cầu cước chia theo quantity, trọng lượng, thể tích hoặc giá trị. Cơ chế UDC chuẩn được chọn có basis riêng; không phải mọi yêu cầu đều đạt chỉ bằng nhập header amount.

Để chứng minh khớp thiết kế, cần bảng:

1. Tổng chi phí được chấp nhận.
2. Tập item chịu phí.
3. Driver và đơn vị của driver.
4. Số từng item và tổng driver.
5. Công thức kỳ vọng.
6. Kết quả system simulation.
7. Phần rounding và cách xử lý.
8. Bằng chứng không phân phối sang item ngoài phạm vi.

Nếu yêu cầu chia theo quantity mà app đang phân phối theo invoice value, ghi khoảng khác biệt và thiết kế giải pháp hỗ trợ trước post. Không sửa đơn giá hàng hóa giả để làm cước ra số mong muốn mà không có trace.

### 4.3. Phát sinh sau khi goods đã invoiced

Nếu hàng đã được invoiced và sau đó mới có khoản tăng giá trị, subsequent debit có thể là loại giao dịch thích hợp theo thiết kế. Phải chỉ ra quantity mà khoản phí áp dụng và đối chiếu receipt/invoice trước.

SAP mô tả subsequent debit/credit cho khoản tăng/giảm sau invoicing, trong đó stock coverage và price control ảnh hưởng đường giá trị. Xem [SAP Help — Subsequent Debits/Credits](https://help.sap.com/docs/SAP_ERP/c587d5cadece40a285ce9a6d4a2a4908/ca5eb6531de6b64ce10000000a174cb4.html).

Không tạo invoice hàng hóa lần hai cho đủ80 EA chỉ để phân bổ cước mới. Quantity reference trong subsequent debit không có nghĩa nhập thêm80 EA vào kho.

### 4.4. G/L riêng không tự trở thành landed cost

Một khoản800.000 đã post vào G/L riêng có thể đáp ứng thiết kế ghi chi phí kỳ. Nó không tự được phân bổ vào material value chỉ vì invoice có PO reference.

Nếu doanh nghiệp muốn tăng giá lô nhưng configuration đang post G/L riêng, cần xác nhận lại thiết kế. Không thêm một material debit800.000 sau đó mà giữ expense800.000 không giải thích, vì có thể ghi tổng tác động1.600.000 cho một khoản800.000.

### 4.5. Chi phí giao khách và chi phí mua vào

Cước outbound của đơn bán có thể cần đối tượng bán hàng, cost center hoặc freight settlement riêng. Không tự gắn vào giá lô mua chỉ vì cùng carrier hoặc cùng material.

Cước inbound, customs, handling, insurance và surcharge cũng phải được phân loại theo nguồn/đích, điều kiện và chính sách. “Additional cost” là mô tả ngôn ngữ tự nhiên, chưa phải account determination.

## 5. Bộ dữ liệu đào tạo và các nhánh độc lập

### 5.1. Điều kiện chung

- Company code đào tạo CLC7, plant/vùng định giá PLC7; ánh xạ mã thật trước chạy.
- Tiền tệ VND, quantity EA.
- Không thuế, chiết khấu, tỷ giá, chi phí khác hoặc rounding trong ca số chính.
- Hàng tồn thuộc công ty, không split valuation/special stock.
- Price control V, không tồn âm, không Actual Costing closing/revaluation xen giữa.
- Tồn mở đầu0.
- Không có movement khác ngoài phần nêu trong từng nhánh.
- Mọi payable trong bài đều chưa thanh toán.
- Nhãn PO/GR/invoice chỉ là tham chiếu học; lưu số/năm do hệ thống cấp.

Khi một điều kiện môi trường khác, tính expected result mới dựa trên dữ liệu thực trước khi post. Không lấy MAP của bài so một material đã có tồn cũ hoặc dùng S mà không giải thích.

### 5.2. Ca P — cước đã planned

| Dữ liệu | Giá trị |
|---|---|
| Material | HANG-P7 |
| Goods supplier | M-HANG |
| Freight supplier | M-CUOC |
| PO tham chiếu | PO-P7 |
| Quantity đặt | 80 EA |
| Giá hàng | 125.000 VND/EA |
| Giá trị hàng | 10.000.000 |
| Planned freight toàn item | 800.000 |
| Cách phân bổ giả định | Fixed amount trên item, nhận từng phần theo lượng |
| Tổng giá trị mua kèm cước | 10.800.000 |
| GR-P71 | 50 EA |
| GR-P72 | 30 EA |
| Invoice goods | 10.000.000 cho M-HANG |
| Invoice planned freight | 800.000 cho M-CUOC |
| Giữ hàng | Toàn80 EA còn tồn đến khi hoàn tất invoice |

Điều kiện được giả định là delivery cost thực sự tạo clearing và giá trị tại GR. Không áp cho một text note “cước dự kiến800.000” không có cơ chế kế toán.

### 5.3. Ca U — cước chỉ được ghi ở invoice

Bộ riêng dùng material HANG-U7 và PO-U7:

- Hàng80 EA ×125.000 =10.000.000.
- Không có planned delivery cost ghi nhận ở GR.
- Nhận đủ80 EA, không bán/xuất trước khi ghi phí trong nhánh chính.
- Khoản bổ sung800.000 được chấp nhận, thuộc đúng80 EA.
- Configuration của nhánh U-D phân phối giá trị vào item theo cơ chế được kiểm chứng.
- Nhánh U-G dùng G/L riêng, không cộng với U-D.
- Nếu goods invoice đã post, khoản bổ sung dùng loại giao dịch/quantity reference phù hợp đã thiết kế, không lặp goods invoice.

Do chỉ một goods item, nhánh U-D phân phối toàn800.000 vào item đó trong điều kiện ca. Với nhiều item, không suy driver quantity từ kết quả một item.

### 5.4. Các nhánh khác

| Nhánh | Điểm xuất phát | Mục tiêu |
|---|---|---|
| P-VAR | P đã GR/settle theo điều kiện riêng, carrier invoice thực880.000 | Phân tích variance80.000 |
| U-MULTI | Hai material/giá trị khác, cước600.000 | Phân biệt value với quantity driver |
| U-LATE | U đã invoiced80 EA, xuất60, tồn20; phí800.000 đến sau | Stock coverage và PRD |
| S-LATE | Bộ riêng dùng S | Không coi mọi phí đều đổi giá tồn |
| K-COST | Mua tiêu dùng có account assignment | Kiểm tra đối tượng nhận phí |
| TAX | Thuế giả lập riêng | Không cộng thuế vào ca chính |
| RETRY | Bản gửi lại invoice/settlement | Chống ghi giá trị/AP trùng |

Không cộng số dư các nhánh. Không dùng giá trị HANG-P7 làm số dư HANG-U7 vì tên hàng tương tự.

### 5.5. Vai trò tài khoản

| Nhãn | Vai trò |
|---|---|
| TK_TON | Tồn kho material theo mapping |
| TK_GRIR | Trung gian hàng nhận/hóa đơn goods |
| TK_CLEAR_CUOC | Clearing cho planned freight của ca |
| TK_CHENH_GIA | Chênh lệch giá theo cấu hình |
| TK_CP_CUOC | G/L chi phí riêng của nhánh được chọn |
| TK_CP_TIEUDUNG | Chi phí nhận qua account assignment |
| Supplier payable | Khoản mục vendor đúng M-HANG hoặc M-CUOC |
| TK_THUE | Chỉ dùng trong nhánh tax có treatment rõ |

Đây là nhãn giải thích, không phải account number mặc định. Khi thực hành, cần xác định G/L thật, ledger/currency và các đối tượng kế toán bắt buộc.

## 6. Ca P: ghi planned cost tại hai lần nhận

### 6.1. Giá trị theo từng receipt

Goods price125.000/EA; planned freight bình quân theo driver của ca là800.000/80 =10.000/EA.

| Receipt | Quantity | Goods value | Planned freight | Tổng tăng giá trị trong mô hình |
|---|---:|---:|---:|---:|
| GR-P71 | 50 | 6.250.000 | 500.000 | 6.750.000 |
| GR-P72 | 30 | 3.750.000 | 300.000 | 4.050.000 |
| Lũy kế | 80 | 10.000.000 | 800.000 | 10.800.000 |

Fixed800.000 của một PO item không tự là800.000 cho mỗi chuyến. Nếu doanh nghiệp thỏa thuận phí800.000 mỗi chuyến, cần một thiết kế basis/condition khác và expected result khác. Đừng nhân đôi chỉ vì có hai GR.

### 6.2. Bút toán kinh tế của GR-P71

| Dòng | Nợ | Có |
|---|---:|---:|
| TK_TON | 6.750.000 | |
| TK_GRIR goods | | 6.250.000 |
| TK_CLEAR_CUOC | | 500.000 |
| Tổng | 6.750.000 | 6.750.000 |

Sau receipt đầu:

- Quantity50 EA.
- Giá trị material6.750.000.
- MAP 135.000/EA trong giả định của ca.
- Goods GR/IR Có6.250.000.
- Freight clearing Có500.000.
- Chưa có payable từ invoice goods/carrier của ca nếu chúng chưa post.

Không báo AP M-CUOC500.000 chỉ từ clearing của GR. Có accrual/clearing về giá trị, nhưng vendor open item là lớp cần kiểm tra riêng.

### 6.3. Bút toán GR-P72

| Dòng | Nợ | Có |
|---|---:|---:|
| TK_TON | 4.050.000 | |
| TK_GRIR goods | | 3.750.000 |
| TK_CLEAR_CUOC | | 300.000 |
| Tổng | 4.050.000 | 4.050.000 |

Sau hai GR:

- Tồn80 EA.
- Giá trị10.800.000.
- MAP 135.000/EA.
- GR/IR goods Có10.000.000 chưa settle.
- Freight clearing Có800.000 chưa settle.
- Quantity chưa nhận của PO về0.
- Chưa suy ra đã nhận đầy đủ invoice hoặc đã thanh toán.

Các dòng thực có thể tách theo valuation, ledger hoặc điều kiện khác. Cần đối chiếu tổng tác động, không buộc chứng từ đúng ba dòng như ví dụ.

### 6.4. Invoice goods

Invoice M-HANG10.000.000, tham chiếu goods đúng80 EA:

| Dòng | Nợ | Có |
|---|---:|---:|
| TK_GRIR goods | 10.000.000 | |
| Payable M-HANG | | 10.000.000 |

Không thêm Nợ TK_TON10.000.000 nếu toàn giá trị hàng đã ghi tại GR và invoice khớp. Sau bước này, goods GR/IR của phần tương ứng về0; freight clearing vẫn Có800.000.

Nếu invoice có cả goods và cost của cùng bên theo thiết kế khác, xử lý đúng selection/source. Ca này có hai creditor riêng nên giữ hai nghĩa vụ.

### 6.5. Invoice carrier settle planned freight

Invoice M-CUOC800.000 tham chiếu planned delivery cost còn mở của PO-P7:

| Dòng | Nợ | Có |
|---|---:|---:|
| TK_CLEAR_CUOC | 800.000 | |
| Payable M-CUOC | | 800.000 |

Sau settle:

- Freight clearing phần PO-P7 về0.
- Payable carrier 800.000.
- Payable goods10.000.000.
- Tổng nghĩa vụ10.800.000, chưa trả.
- Tồn vẫn80 EA/10.800.000.
- Không có lần tăng quantity từ carrier invoice.
- Không có lần tăng tồn thêm800.000 vì cost đã nằm trong GR.

Điểm nghiệm thu không chỉ là invoice balance0. Cần chứng minh clearing đúng item đã hết và payable đi đúng carrier.

### 6.6. Nếu carrier lập hai invoice theo receipt

Ca con riêng, thay invoice800.000 bằng500.000 rồi300.000:

1. Sau GR 50, planned cost incurred500.000.
2. Settle invoice500.000 đúng phần đầu; clearing phần đầu về0.
3. Sau GR 30, cost 300.000 xuất hiện.
4. Settle invoice300.000 phần sau.
5. Lũy kế AP carrier 800.000 và không còn open freight clearing.

Không chạy thêm invoice800.000 sau hai invoice500/300. Đó là duplicate giá trị dù reference supplier khác.

### 6.7. Cách nhận biết ghi trùng

Một kết quả sai điển hình:

- GR đã tăng material thêm800.000 planned.
- Invoice carrier được nhập UDC phân phối thêm800.000.
- Clearing800.000 vẫn Có.
- AP carrier vẫn chỉ800.000 ở một invoice, nhưng material đã thành11.600.000.

Journal có thể cân, AP có thể đúng riêng invoice, nhưng tài sản/clearing sai. Cần nhìn toàn chuỗi để phát hiện. Không giải quyết bằng việc viết off clearing 800.000 mà chưa phân tích duplicate cost và bút toán điều chỉnh đúng.

## 7. Ca U: cùng khoản phí nhưng ghi nhận tại invoice

### 7.1. Trước khoản bổ sung

Không có planned freight condition tạo accrual. Sau GR 80 EA:

| Dòng GR | Nợ | Có |
|---|---:|---:|
| TK_TON | 10.000.000 | |
| TK_GRIR goods | | 10.000.000 |

Tồn80 EA/10.000.000, MAP 125.000/EA. Không có freight clearing 800.000 tự xuất hiện.

Sau invoice goods đúng10.000.000, GR/IR goods về0, AP M-HANG10.000.000. Khoản cước800.000 chưa được ghi trong ca, nên giá trị tồn vẫn10.000.000 đến lúc xử lý khoản đó.

### 7.2. U-D: phân phối vào item, còn đủ tồn

Khoản bổ sung800.000 thuộc80 EA đã invoiced và được xử lý theo loại giao dịch phù hợp. Trong giả định V, đủ tồn và nhánh phân phối, tác động kinh tế:

| Dòng | Nợ | Có |
|---|---:|---:|
| TK_TON | 800.000 | |
| Payable đúng invoicing party | | 800.000 |

Sau post:

- Quantity vẫn80 EA.
- Giá trị tồn10.800.000.
- MAP 135.000/EA.
- Tổng nghĩa vụ goods/cost 10.800.000 theo các supplier thực tế.
- Không có clearing planned cần settle trong nhánh này.
- Không có receipt mới chỉ vì quantity reference80 EA được dùng cho giá trị.

Đây là mô hình để tính expected result. Cách chọn transaction, header/item và supplier phải phù hợp app/API thực; không ghi thêm goods amount10.000.000 lần nữa để làm invoice chỉ có cước.

### 7.3. U-G: post G/L riêng

Bộ riêng bắt đầu cùng tồn80 EA/10.000.000. Configuration đã được duyệt đưa khoản800.000 vào TK_CP_CUOC:

| Dòng | Nợ | Có |
|---|---:|---:|
| TK_CP_CUOC và các đối tượng bắt buộc | 800.000 | |
| Supplier payable | | 800.000 |

Sau post:

- Quantity80 EA.
- Material value 10.000.000, MAP 125.000/EA theo ca.
- Chi phí/G/L riêng800.000.
- Tổng nghĩa vụ10.800.000.
- Không có tăng material800.000 nếu chưa có một quy trình hợp lệ khác.

Đây là khác biệt thiết kế, không thể so riêng AP để kết luận U-D và U-G giống nhau. Nếu yêu cầu doanh nghiệp là vốn hóa vào lô, nhánh G/L riêng không đáp ứng chỉ bằng việc có reference PO.

### 7.4. So sánh tại cùng mốc sau đủ invoice

| Chỉ tiêu | P planned | U-D phân phối | U-G G/L riêng |
|---|---:|---:|---:|
| Material quantity | 80 EA | 80 EA | 80 EA |
| Material value | 10.800.000 | 10.800.000 | 10.000.000 |
| MAP/EA | 135.000 | 135.000 | 125.000 |
| G/L chi phí riêng của phí | 0 trong mô hình | 0 trong mô hình | 800.000 |
| Freight clearing trước cost invoice | Có800.000 | Không có | Không có |
| Freight clearing sau settle | 0 | Không có | Không có |
| Tổng payable chưa trả | 10.800.000 | 10.800.000 | 10.800.000 |
| Mốc ghi giá trị cost | GR | Invoice bổ sung | Invoice bổ sung vào G/L |

Hai nhánh P và U-D có thể cùng giá trị cuối khi còn đủ hàng và không có chênh, nhưng diễn biến giữa kỳ khác nhau. Báo cáo tại mốc sau GR trước cost invoice sẽ khác; đó là lý do cần chọn thiết kế từ đầu, không đợi cuối kỳ rồi chỉ so tổng.

## 8. Khoản thực tế khác planned cost

### 8.1. P-VAR: carrier invoice880.000 so planned 800.000

Dùng bộ ca P riêng còn đủ80 EA. Tại GR đã có:

- Material value 10.800.000.
- Freight clearing Có800.000.
- Planned amount800.000.
- Invoice carrier thực880.000, đã được xác minh và chấp nhận.
- Chênh80.000, không có receipt thêm.

Trong mô hình V đủ tồn, bút toán kinh tế dự kiến:

| Dòng | Nợ | Có |
|---|---:|---:|
| TK_CLEAR_CUOC | 800.000 | |
| TK_TON, phần variance đủ điều kiện theo ca | 80.000 | |
| Payable M-CUOC | | 880.000 |

Kết quả:

- Clearing đúng phần planned về0.
- Carrier payable880.000.
- Material value 10.880.000.
- MAP 136.000/EA.
- Quantity vẫn80 EA.
- Goods payable10.000.000, tổng nghĩa vụ10.880.000.

80.000 phải có bằng chứng chênh hợp lệ và nằm trong kiểm soát/phê duyệt thích hợp. Không coi mọi amount carrier đưa đều được chấp nhận chỉ vì system cho post.

### 8.2. Planned variance không tự là khoản UDC riêng

Nếu880.000 là invoice thay cho planned 800.000 của cùng điều kiện, trước hết kiểm tra xử lý variance của cost item. Nếu thêm880.000 UDC sẽ vừa bỏ lỡ clearing vừa ghi sai toàn amount bổ sung.

Nếu carrier thực sự có hai cấu phần: planned 800.000 và phụ phí ngoài kế hoạch80.000, hồ sơ phải chỉ rõ hai cấu phần và cách ghi trong app. Hai cách biểu diễn phải dẫn tới cùng tổng nghĩa vụ880.000 và chỉ một lần ghi nhận từng khoản.

Không nhập cả variance80.000 ở planned cost item và UDC 80.000 cho cùng phụ phí. Khi đó carrier AP hoặc tài sản/chi phí có thể thành960.000 phần cước mà không có căn cứ.

### 8.3. Tolerance và quyền phê duyệt

Kiểm thử bằng tài khoản AP thật, với:

- Planned item đúng.
- Lượng cost reference đúng.
- Actual amount theo hóa đơn.
- Cấu hình/tolerance liên quan.
- Mức message và trạng thái invoice sau post.
- Phê duyệt chênh cost theo chính sách doanh nghiệp.

Không đồng nhất error, warning và payment block. Một invoice có thể đã post AP nhưng bị block payment; khác với draft/park chưa tạo công nợ theo trạng thái thực. Chỉ nhìn nút đỏ hoặc message không đủ xác định tác động.

Không tăng tolerance hoặc đổi loại khoản sangUDC để tránh kiểm tra planned variance. Quyết định chấp nhận cost và khả năng system post phải có căn cứ riêng.

### 8.4. Khoản invoiced thấp hơn planned

Ca riêng: planned 800.000, invoice carrier 760.000 và hồ sơ xác nhận đó là toàn bộ nghĩa vụ cuối cùng.

Cần giải thích phần−40.000 theo chức năng/cấu hình đúng và settle planned clearing, không chỉ trả760.000 rồi bỏ clearing 40.000 treo vô thời hạn. Nếu invoice760.000 chỉ là partial invoice thì40.000 có thể vẫn open hợp lệ; phải đọc reference và quyết định “partial hay final”.

Không tự write off dư clearing khi chưa biết còn invoice khác, credit note hay receipt reversal nào.

## 9. Phân bổ nhiều mặt hàng: giá trị không phải số lượng

### 9.1. U-MULTI: cùng đơn vị nhưng đơn giá khác

Bộ dữ liệu riêng, toàn hàng còn tồn, price control V và không thuế:

| Item | Quantity | Giá hàng/EA | Net value | Phần phí nếu chia theo value |
|---|---:|---:|---:|---:|
| A | 20 EA | 100.000 | 2.000.000 | 200.000 |
| B | 80 EA | 50.000 | 4.000.000 | 400.000 |
| Tổng | 100 EA | | 6.000.000 | 600.000 |

Công thức value driver:

- A:600.000 ×2.000.000/6.000.000 =200.000.
- B:600.000 ×4.000.000/6.000.000 =400.000.

Sau phân phối đủ điều kiện:

- A value 2.200.000/20 =110.000/EA.
- B value 4.400.000/80 =55.000/EA.
- Tổng value 6.600.000.

Đây là bộ kỳ vọng khi cấu hình/basis thực được xác nhận là value với phạm vi hai item này. Không lấy kết quả làm thuật toán universal cho mọi invoice có history cũ.

### 9.2. Nếu chủ nghiệp vụ muốn chia theo quantity

Với quantity20/80, phí600.000 sẽ là:

- A:600.000 ×20/100 =120.000.
- B:600.000 ×80/100 =480.000.

Khi đó:

- A value 2.120.000, unit106.000.
- B value 4.480.000, unit56.000.
- Tổng vẫn6.600.000.

Tổng payable và tổng inventory giống nhau giữa hai cách nhưng từng material khác. Vì vậy, ca nghiệm thu phải so từng item, không chỉ tổng6.600.000.

Nếu system hiện cho200.000/400.000 nhưng requirement được duyệt là120.000/480.000, ghi không đáp ứng driver. Đánh giá cách cấu hình/extension/quy trình được hỗ trợ; không đổi giá hàng trênPO thành tỷ lệ thuận quantity để làm kết quả phù hợp một lần.

### 9.3. Nếu đơn vị không đồng nhất

20 EA và80KG không được cộng thành100 “đơn vị” để chia quantity. Driver phải có ý nghĩa chung: weight, volume, quantity quy đổi theo một đơn vị được phê duyệt hoặc value.

Một tỷ lệ được nhập tay60/40 cần có nguồn, phiên bản và người duyệt. Không chọn tỷ lệ vì số ra tròn hoặc vì muốn tránh làm phát sinh chênh lệch ở một material đã xuất hết.

### 9.4. Tập item và history ảnh hưởng basis

Trước phân phối, xác định:

- Invoice chọn những goods items nào.
- Có planned cost items tham gia basis không.
- Giá trị đã invoiced trước và giá trị invoice hiện tại được cơ chế xử lý ra sao.
- Có partial receipt, partial invoice hoặc credit/subsequent debit trước đó không.
- Item nào đã final hoặc không thuộc chuyến.
- Multiple PO có đúng phạm vi cùng hóa đơn không.
- Custom distribution đang active không.

Tổng phí đúng600.000 chưa đủ nếu cost rơi sang item không đi trong chuyến. Cần giữ các khóa PO/item, receipt/chuyến và basis cùng bằng chứng simulation.

## 10. Hóa đơn đến sau khi hàng đã xuất

### 10.1. U-LATE: đã invoiced80 EA, sau đó xuất60

Nhánh độc lập của U, không nối vào P:

- GR 80 EA, goods value 10.000.000.
- Goods invoice đã post10.000.000.
- Xuất60 EA khi MAP 125.000/EA.
- Giá trị xuất60 ×125.000 =7.500.000.
- Tồn còn20 EA, value 2.500.000.
- Cost bổ sung800.000 áp cho đủ80 EA đã invoiced.
- Chọn subsequent debit/chi phí bổ sung đúng thiết kế, không ghi quantity hàng lần hai.

Trong mô hình V, phân bổ theo stock coverage đơn giản:

- Phần inventory:800.000 ×20/80 =200.000.
- Phần không còn stock coverage:800.000−200.000 =600.000.

Đối ứng minh họa:

| Dòng | Nợ | Có |
|---|---:|---:|
| TK_TON | 200.000 | |
| TK_CHENH_GIA | 600.000 | |
| Supplier payable cho cost | | 800.000 |

Sau cost:

- Tồn20 EA.
- Value2.700.000.
- MAP 135.000/EA.
- Phần chênh giá600.000 được giải thích riêng.
- Quantity xuất lũy kế vẫn60 EA.
- Payable cost 800.000, không có quantity receipt mới.

SAP mô tả subsequent debit phụ thuộc quantity được áp dụng, phần chưa có GR và stock coverage, cùng price control. Vì thế, cần đọc những quantity thật tại thời điểm post thay vì chỉ nhìn tổng đã nhận trong tháng. Xem [SAP Help — Posting Subsequent Debit/Credits](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/e770b6531de6b64ce10000000a174cb4.html).

### 10.2. PRD không tự là điều chỉnh COGS của từng delivery

600.000 trênTK_CHENH_GIA không tự chứng minh đã phân bổ vào đúng60 EA của từng phiếu xuất hoặc restate cost của kỳ trước. Cần đọc tài khoản, CO dimensions, Material Ledger/Actual Costing và quy trình cuối kỳ nếu có.

Đối chiếu số học của nhánh:

**10.000.000 goods +800.000 cost =2.700.000 tồn cuối +7.500.000 giá trị xuất ban đầu +600.000 chênh giá.**

Hai vế10.800.000. Đây là kiểm tra bảo toàn giá trị, không phải hướng dẫn gắn600.000 vào một COGS account cụ thể mà system chưa thực hiện.

Nếu yêu cầu quản trị là phân bổ cước cho cả hàng đã bán theo một policy riêng, Functional cần chứng minh quy trình đáp ứng, không đổi tên cột PRD thành “giá vốn đã sửa” trong bảng theo dõi.

### 10.3. So với planned từ trước khi xuất

Ca P có MAP 135.000 trước khi xuất60 EA:

- Giá trị xuất8.100.000.
- Tồn20 EA/2.700.000.

Ca U-LATE có xuất7.500.000 rồi chênh600.000 sau đó. Tổng số học có thể tương đương, nhưng tài khoản/thời điểm và cost object có thể khác. Nếu cost đến kỳ sau, báo cáo giữa kỳ có thể càng khác.

Không coi equality của tổng cuối là bằng chứng hai thiết kế thay thế được nhau trong mọi kỳ.

### 10.4. Khi dùng giá chuẩn S

Bộ S-LATE riêng: giá chuẩn125.000/EA, chưa thay giá. Chi phí bổ sung800.000 không tự làm giá chuẩn tăng thành135.000. Khoản tăng có thể đi chênh giá theo quy tắc và các bút toán liên quan; phải đọc actual document.

Với planned cost ở GR và S, phần khác giá chuẩn cũng cần giải thích theo price difference. Không áp bảng P dùngV nguyên xi rồi kết luận S sai vì inventory không10.800.000.

Material Ledger bắt buộc trong S/4HANA không đồng nghĩa Actual Costing đã chạy hoặc mọi material dùngV. Nếu có closing/revaluation, tách kết quả trước/sau và các currency/valuation view. Bài số chính dừng trước các bước đó.

### 10.5. Khi không còn tồn

Nếu nhánh thử có quantity0 trước cost invoice, không tự vốn hóa800.000 vào một material balance có lượng0 để ép “toàn bộ landed cost”. Kiểm tra đường chênh/chi phí theo quy trình, quantity reference và các điều kiện đặc biệt.

Nếu có negative stock, returns, nhiều lô mua hoặc price unit khác, mô hình tỷ lệ20/80 của bài không đủ. Tái dựng dòng thời gian và dùng tài liệu/kết quả tính của hệ thống đúng release.

## 11. Account assignment, thuế và nghiệp vụ vận tải riêng

### 11.1. Mua tiêu dùng có đối tượng chịu phí

Ca riêngK-COST:

- Net goods/consumption10.000.000.
- Planned cost 800.000.
- Account assignment CC-A 70%,CC-B 30%.
- Thiết kế valued GR và distribution hợp lệ.

Trong mô hình cùng driver:

| Thành phần | CC-A 70% | CC-B 30% | Tổng |
|---|---:|---:|---:|
| Giá trị hàng | 7.000.000 | 3.000.000 | 10.000.000 |
| Planned cost | 560.000 | 240.000 | 800.000 |
| Tổng | 7.560.000 | 3.240.000 | 10.800.000 |

Không tăng inventory trong ca mua tiêu dùng chỉ vì gọi khoản đó là planned cost. Đọc account assignment, GR-valuated/nonvaluated và source rule.

Nếu UDC được post G/L riêng, không mặc định cost sẽ tự đi theo70/30 của PO. Kiểm tra G/L đó có object bắt buộc, derivation và phân bổ nào. Một dòng thiếu cost center không được sửa bằng chọnCC-A tùy ý.

### 11.2. Thuế là lớp kiểm tra riêng

Ca chính không có tax. Khi thử thêm thuế:

- Phân biệt net cost với gross payable.
- Kiểm tra code/base/tax amount của goods và freight.
- Xác nhận deductible/non-deductible treatment theo dữ liệu test được phê duyệt.
- Xem khả năng dùng code khác khi UDC đi G/L riêng hoặc phân phối theo item.
- Không dùng tax code0 để vượt giới hạn của cơ chế phân phối.
- Không cộng deductible tax vào inventory nếu treatment không làm vậy.
- Non-deductible tax có thể ảnh hưởng giá trị/chi phí theo thiết kế.

Ví dụ số học độc lập: cost 800.000 có tax giả lập10% deductible hoàn toàn thì payable880.000, phần cost net 800.000 và deductible tax 80.000. Không dùng880.000 thay800.000 làm basis landed cost của ca net.

Đây chỉ là phép tính đào tạo, không khẳng định thuế suất thực áp dụng cho dịch vụ vận tải nào.

### 11.3. Service PO hoặc freight settlement

Nếu vận tải được quản lý qua service PO/SES hoặc Transportation Management settlement, phải đọc cả luồng đó trước khi nhập UDC. Hóa đơn có thể cần reference freight order hoặc service object theo tích hợp đang dùng.

SAP có các khả năng invoice với reference vận tải trong những ứng dụng/phạm vi đã tích hợp. Không coi việc có freight order number trong text là đã tạo được account assignment hoặc settle đúng.

Nếu một freight settlement đã tạo payable, invoice nhập lại cùng nghĩa vụ có thể duplicate. Nếu mới tạo kế hoạch/chứng từ chưa post, không gọi đó là AP. Lập bảng trạng thái của từng nguồn để tránh cả thiếu và trùng.

### 11.4. Biến thể chi phí từ shipment tại GR

Có thiết kế SAP chuyển shipment cost vào delivery cost khi GR theo cấu hình tích hợp. Khi gặp tình huống giá trị không nhập sẵn như một amount thủ công trên PO, cần kiểm tra cơ chế lấy giá thực chứ không kết luận unplanned ngay.

SAP mô tả một ví dụ LE-TRA đưa shipment costs vào quy trình delivery cost và định giá tại GR. Chỉ áp khi đúng mô hình được triển khai, không coi ví dụ cũ là cấu hình có sẵn của mọi S/4HANA/TM. Xem [SAP Help — Shipment Costs as Delivery Costs](https://help.sap.com/docs/SAP_ERP_SPV/8a10bc7f4f3c4d64a22c819907ca1e57/1993c95360267214e10000000a174cb4.html).

## 12. Thiết kế quy trình và trách nhiệm trước khi nhập invoice

### 12.1. Bảng quyết định theo khoản chi

Mỗi loại cost cần một dòng thiết kế:

| Trường | Nội dung phải xác định |
|---|---|
| Tên nghiệp vụ | Freight inbound, customs, handling, phụ phí chuyến hoặc dịch vụ khác |
| Phạm vi | PO/item, receipt, shipment, freight order, lô hoặc kỳ |
| Bên bán dịch vụ | Supplier thực và invoicing party |
| Tài liệu chấp nhận | Hợp đồng, báo giá, booking, bằng chứng hoàn thành |
| Cơ chế SAP | Planned condition, UDC phân phối, G/L riêng, subsequent debit, service settlement |
| Basis | Quantity/value/weight/volume hoặc quy tắc khác được hỗ trợ |
| Thời điểm ghi giá trị | GR, invoice, service acceptance hoặc bước xác định |
| Đối ứng | Clearing, GR/IR, stock, PRD, account assignment hoặc G/L riêng |
| Thuế | Code và treatment đã duyệt |
| Kiểm soát giá trị | Tolerance, approval, hạn mức và ngoại lệ |
| Chống trùng | Khóa source/reference và quan hệ với các luồng tự động |
| Đối chiếu | Report/chứng từ nào chứng minh đã settle đúng |
| Khi thay đổi | Quy trình sửa condition, invoice, credit/reversal và owner |

Không viết thiết kế chỉ bằng một câu “cước vào giá”. Cần đủ dữ liệu để người khác dự đoán GR, invoice và số dư clearing của cùng khoản.

### 12.2. Phân công

| Vai trò | Quyết định/thao tác |
|---|---|
| Purchasing | Điều kiện PO, planned amount, driver và freight supplier theo thẩm quyền |
| Logistics/vận tải | Chuyến, receipt, bằng chứng thực hiện và quantity/driver |
| Chủ chi phí/kế toán | Phân loại vốn hóa/chi phí và đối tượng/tài khoản |
| Chủ thuế | Tax treatment của từng loại khoản |
| AP clerk | Nhập đúng reference, selection, amount và supplier |
| Người duyệt variance | Xác nhận phụ phí hoặc sai lệch ngoài điều kiện gốc |
| Người post | Kiểm tra dữ liệu phiên bản được duyệt, simulation và trạng thái |
| Functional | Mapping, behavior, kiểm thử các kênh và phân tích sai lệch |
| Người đối chiếu | Theo dõi clearing, GR/IR, cost value và supplier item |

Một user có quyền post chưa mặc nhiên có quyền chấp nhận phụ phí chưa được duyệt. Người mua không nên tự đổi condition/vendor/amount để hợp thức hóa invoice carrier sau khi có tranh chấp.

### 12.3. Mốc thay đổi PO condition

Nếu planned condition đổi sau một hoặc nhiều GR, phải đánh giá:

- Phần giá trị đã vào material/chi phí.
- Phần clearing đã tạo.
- Invoice cost đã settle bao nhiêu.
- Thay đổi có ảnh hưởng receipt cũ, receipt tương lai hay chỉ dữ liệu PO hiện tại.
- Quy trình revaluation/subsequent adjustment nào thật sự được hỗ trợ.
- Approval và lịch sử cần lưu.

Không khẳng định sửa PO amount từ800.000 lên880.000 sẽ tự sửa mọi GR/FI cũ. Đọc chứng từ hiện hữu và thiết kế correction phù hợp. Master/PO hiện tại không đủ giải thích giá trị đã hạch toán trong quá khứ.

### 12.4. Phê duyệt trước post hay payment block sau post?

Xác định rõ:

- Trước duyệt có được post invoice vào FI không?
- Nếu post rồi payment block, AP/expense đã xuất hiện chưa?
- Ai giải phóng payment block và theo bằng chứng nào?
- Chênh vượt tolerance có bị block, warning hay error?
- UDC G/L riêng có đi cùng kiểm soát planned condition không?
- API/job có bỏ qua thao tác kiểm tra của UI không?

Không gọi một invoice posted/payment blocked là “chưa ghi nhận cost”. Nếu policy yêu cầu không hạch toán phụ phí chưa duyệt, payment block sau post có thể chưa đáp ứng yêu cầu đó.

### 12.5. Không dùng UDC như đường né kiểm tra

Khả năng nhập một header amount không chứng minh mọi giá trị đều được kiểm soát bằng cùng tolerance của planned cost. Phải thiết kế và thử hạn mức/phê duyệt cho chính đường UDC/G/L/subsequent debit đang dùng.

Một ca thử nên có phụ phí chưa được duyệt, amount trong/vượt biên được xác định và tài khoản AP thông thường. Lưu message, khả năng tiếp tục, business status và FI document. Không suy ra từ cấu hình của một app rằng mọi interface đều bị chặn giống nhau.

## 13. Thực hành trên môi trường thử

### 13.1. Chuẩn bị đúng bề mặt sản phẩm

Ghi:

- ECC/S/4HANA, mô hình triển khai và release.
- Client/tenant và currency/ledger.
- App/transaction tạo PO, GR, invoice, xem chứng từ.
- Công cụ đọc condition/history/clearing.
- Các kênh API/import/Business Network/settlement có thật.
- Tài khoản nghiệp vụ và quyền.
- Điều kiện thuế, price control và account determination.

Trong một số môi trường có thể dùng MIRO hoặc Create Supplier Invoice - Advanced; ứng dụng khác có phạm vi và cách chọn item khác. SAP nêu khả năng nhập planned/unplanned cost và subsequent debit trong ứng dụng advanced, nhưng không coi tính năng app đó là bằng chứng app đang dùng có cùng UI. Xem [SAP Help — Create Supplier Invoice - Advanced](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/f9467657a11a0522e10000000a44147b.html).

Không tạo file hóa đơn thật hoặc gọi ngân hàng. Bài chỉ cần chứng từ nghiệp vụ/giá trị trong môi trường thử được phép.

### 13.2. Phiếu đọc dữ liệu trước test

| Trường | Giá trị thực cần điền |
|---|---|
| Case P/U-D/U-G/... | |
| Material/valuation area/type | |
| S/V, price/price unit/currency | |
| Tồn/value trước | |
| PO/item và supplier hàng | |
| Planned condition/type/value/basis | |
| Freight vendor/invoicing party | |
| GR/SES/receipt đã có | |
| Goods invoice đã post | |
| Cost invoice hoặc settlement đã có | |
| Clearing/GRIR open | |
| UDC configuration/basis/scope | |
| G/L/account assignment | |
| Tax treatment | |
| Approval/tolerance | |
| Các nguồn tự động/pending | |
| Expected quantity/value/AP | |

Nếu không tìm được condition tạo clearing, giữ ca ở trạng thái cần xác minh. Không giả lập bằng một journal800.000 rồi nói planned condition đã hoạt động.

### 13.3. Chạy ca planned

1. Tạo/đọc PO-P7 với condition thật, supplier carrier và800.000.
2. Lưu bản đã duyệt và kiểm tra system không chỉ hiển thị condition statistical.
3. GR 50, đọc quantity/value 6.750.000 và clearing 500.000 theo ca.
4. GR 30, đọc lũy kế10.800.000 và clearing 800.000.
5. Post goods invoice đúng10.000.000, đối chiếu GR/IR.
6. Chọn invoice planned delivery cost cho carrier.
7. Kiểm tra open cost item, quantity/value đề xuất.
8. Simulate: clearing 800.000 được ghi Nợ, carrier payable800.000.
9. Duyệt/check và post nếu đủ điều kiện.
10. Mở lại invoice/FI, đọc stock value và clearing.
11. Xác nhận không thêm receipt/UDC cùng cost.
12. Ghi các ca không khớp giả định, không ép tổng bằng journal rời.

Nếu planned cost item không được đề xuất, kiểm tra selection, vendor, GR history, condition relevance và phần đã invoiced. Không kết luận thiếu invoice rồi tạo goods invoice thay thế.

### 13.4. Chạy U-D và U-G

Dùng bộ dữ liệu riêng cho từng đường:

- Đọc config thực để biết basis và post destination.
- Xác nhận goods đã có invoice hay chưa.
- Chọn loại transaction/reference phù hợp.
- Nhập cost 800.000 đúng net/currency.
- Chọn đúng invoicing party.
- Simulate và đọc toàn bộ dòng.
- Kiểm tra không có goods invoice10.000.000 bị lặp.
- Đối chiếu inventory hoặc G/L riêng theo ca.
- Đọc AP và history sau post.

Một simulation có expense800.000 trong U-G là đúng nếu đó là thiết kế đã duyệt. Nếu business requirement là tăng value material, ghi chưa đáp ứng thay vì chỉ đổi tên G/L thành “landed cost”.

### 13.5. Chạy multi-item và stock coverage

Với U-MULTI, ghi basis trước chạy và so200/400 hoặc120/480 theo yêu cầu. Không nghiệm thu chỉ tổng600.000.

Với U-LATE, phải có bằng chứng thứ tự:

**GR 80 → goods invoice80 → xuất60 → tồn20 → cost invoice800.000.**

Nếu cost post trước xuất, đó là ca khác. Nếu thêm goods receipt, MAP khác. Nếu source quantity không80, tỷ lệ20/80 không còn đúng. Lưu timestamp và chứng từ để người khác tái hiện.

### 13.6. Sau simulation và sau post

Simulation là dự báo từ dữ liệu hiện tại; chưa tạo payable cuối cùng nếu chưa post. Sau post, mở lại:

- Logistics invoice/year/status.
- FI document/journal entry.
- Supplier open item đúng bên.
- Stock/value theo material và valuation area.
- PRD hoặc cost G/L.
- Clearing/GRIR theo reference.
- PO history.
- Interface/settlement log khi có.
- Approval/reason và người post.

Nếu có lỗi hoặc timeout, tra backend trước nhập lại. Không đổi invoice reference để vượt kiểm tra trùng. Một message nhận request không tự chứng minh business document đã posted.

## 14. Đối chiếu sau xử lý và dấu vết chi phí

### 14.1. Cầu nối ba lớp

| Lớp | Câu hỏi | Bằng chứng |
|---|---|---|
| Nghiệp vụ | Khoản nào đã được chấp nhận, thuộc lô/chuyến nào? | Hợp đồng/booking/receipt/approval |
| Logistics invoice | Item/condition nào được settle và bởi supplier nào? | Invoice, PO history, allocation |
| Kế toán/định giá | Giá trị vào đâu, clearing còn gì, AP bao nhiêu? | FI, valuation, G/L, supplier item |

Chỉ một lớp đúng chưa đủ. Invoice carrier 800.000 có thể khớp hợp đồng nhưng post sai supplier. FI cân có thể settle nhầm PO. Stock value cuối có thể đúng do hai lỗi bù nhau.

### 14.2. Không chỉ dựa PO history

Trong một số cách UDC post, history không thể hiện riêng bản chất cost như một planned condition hoặc không hiển thị khoản G/L riêng theo cùng cách. Vì vậy, không kết luận “chưa hạch toán cước” chỉ vì không thấy dòng freight trong PO history.

Dùng invoice detail, FI destination, G/L reference và supplier item để nối. Nếu reporting requirement cần phân tích theo freight/customs/handling mà header UDC đã gộp thành một amount, phải có thiết kế dữ liệu/báo cáo phù hợp; không suy lại nguồn phí từ số tổng.

### 14.3. Clearing còn dư

Có thể còn dư hợp lệ nếu:

- Receipt đã tạo cost nhưng invoice carrier chưa đến.
- Invoice chỉ settle một phần.
- Một loại phí chưa được invoiced.
- Có receipt/return hoặc invoice correction chưa hoàn tất.

Có thể dư do lỗi nếu:

- Carrier invoice bị nhập G/L/UDC thay vì settle planned.
- Chọn sai PO/item/condition.
- Amount hoặc currency sai.
- Cost bị invoiced hai lần hoặc reversal không đúng.
- Condition/vendor đổi không được đối chiếu.
- Automatic settlement và manual entry cùng chạy.

Không write off số dư chỉ vì PO quantity đã nhận đủ. Hoàn tất quantity và hoàn tất giá trị invoice là hai kiểm soát khác nhau.

### 14.4. Supplier payable đúng chưa chứng minh giá vốn đúng

Ca P sai duplicate có thể có carrier AP 800.000 đúng nhưng stock11.600.000 và clearing 800.000 treo. Ca U-G và U-D đều tổng AP 10.800.000 nhưng material value khác800.000.

Do đó, bộ đóng cần so:

1. Goods amount.
2. Cost amount được chấp nhận.
3. Quantity và driver.
4. Stock value/chi phí/PRD.
5. Clearing/GRIR.
6. AP theo từng supplier.
7. Tax nếu có.
8. Reversal/correction.
9. Các nguồn tự động.
10. Trạng thái payment riêng.

### 14.5. Bản ghi kết luận mẫu

> Khoản cước [mã] của [PO/item/chuyến] được thiết kế là [planned/UDC phân phối/G/L riêng/service]. Nguồn đã ghi [giá trị] tại [mốc]. Invoice [số/năm] thuộc [supplier], amount [số/currency] settle hoặc bổ sung [phạm vi]. Tác động sau post là [stock/cost/PRD], clearing [số], AP [số]. Kết quả khớp [driver/approval]. Phần chưa xử lý hoặc ca chưa chạy: [ghi rõ].

Nếu chỉ có simulation, nói chưa post. Nếu có payment block, nói invoice đã post nhưng chưa được trả nếu đúng trạng thái. Không dùng “đã thanh toán” khi mới có payable.

## 15. Ma trận kiểm thử

Các ca dưới là kỳ vọng, chưa phải bằng chứng đã chạy. Với kênh không triển khai, ghi không áp dụng và lý do. Với ca thiếu quyền/dữ liệu, ghi BLOCKED; với hành vi trái thiết kế, ghi FAIL.

| Mã | Mục tiêu | Điều kiện/hành động | Kết quả cần chứng minh |
|---|---|---|---|
| DC-01 | Phân loại | Đọc nguồn khoản chi | Planned/UDC/service/subsequent có căn cứ |
| DC-02 | Planned thật | PO condition đã duyệt | Không chỉ là text/statistical không ghi giá trị |
| DC-03 | Basis planned | Fixed 800.000 cho 80 EA | GR 50/30 tạo 500.000/300.000 trong ca |
| DC-04 | GR đầu | Nhận 50 EA | Value 6.750.000, freight clearing 500.000 |
| DC-05 | GR sau | Nhận 30 EA | Tổng 80 EA/10.800.000, clearing 800.000 |
| DC-06 | Goods invoice | M-HANG 10m | GR/IR settle, không lặp material value |
| DC-07 | Carrier planned | M-CUOC 800k | Clearing 0, AP carrier 800k, không tăng stock thêm |
| DC-08 | Carrier partial | Hai invoice 500/300 thay invoice 800 | Lũy kế 800k, không settle trùng |
| DC-09 | Planned variance | Actual 880k so planned 800k | Clearing 800k, variance 80k đúng nơi và approval |
| DC-10 | Planned lower | Actual 760k, xác định partial/final | Dư 40k có căn cứ, không write off tùy ý |
| DC-11 | U-D | Không planned, đủ tồn, cost 800k | Tồn tăng 800k ở invoice, quantity không đổi |
| DC-12 | U-G | G/L riêng 800k | Stock giữ 10m, G/L riêng 800k |
| DC-13 | Multi-item value | A 2m/B 4m, cost 600k | Chia 200/400 khi basis value được xác nhận |
| DC-14 | Quantity driver | A 20/B 80 | Chia 120/480 nếu thiết kế quantity |
| DC-15 | U-LATE | Xuất 60 trước cost áp 80 | Stock 200k, PRD 600k theo giả định |
| DC-16 | S | Material giá chuẩn | Đọc PRD/cost, không ép kết quả V |
| DC-17 | Account assignment | CC 70/30 | Giá trị từng object khớp thiết kế |
| DC-18 | Tax riêng | Ca net 800k và tax test | Không vốn hóa sai deductible tax |
| DC-19 | Vendor | Carrier khác goods supplier | AP đúng creditor |
| DC-20 | Selection | Planned-only/goods-only | Không chọn goods cho invoice chỉ cước |
| DC-21 | Duplicate path | Planned và UDC cùng khoản | Có kiểm soát ngăn/phát hiện ghi đôi |
| DC-22 | Settlement source | Nguồn đã tạo payable | Không thêm AP từ manual invoice |
| DC-23 | API/import | Kênh thực | Cùng reference/destination và kiểm soát |
| DC-24 | Tolerance/approval | Khoản chưa duyệt/vượt ngưỡng | Phân biệt warning, block và error |
| DC-25 | Retry | Mất phản hồi sau post | Tra commit trước thử lại |
| DC-26 | PO change | Sửa condition sau GR trong ca được phép | Giá trị cũ được xử lý, không suy tự động |
| DC-27 | Correction | Credit/reversal hợp lệ | Source, clearing/value/AP nối đúng |
| DC-28 | Close | Đọc toàn lifecycle | Một lần cost, đúng creditor, clearing có owner |

### 15.1. Những ca âm cần có

**Planned đã vào GR nhưng nhập UDC cùng khoản.** Trong sandbox được phép, kiểm tra cơ chế phát hiện hoặc bước review. Nếu kết quả value 11.600.000 và clearing 800.000 cho khoản chỉ 800.000, ghi FAIL; không ẩn số dư khỏi report.

**UDC chưa được duyệt.** Không suy tolerance planned sẽ chặn header UDC. Thử đúng user/app/kênh, đọc trạng thái và chứng từ sau thao tác. Warning có thể bỏ qua không đáp ứng yêu cầu chặn trước post.

**Carrier invoice vào supplier hàng.** Amount đúng nhưng creditor sai vẫn là lỗi. Kiểm tra condition vendor/invoicing party và danh sách goods/cost items.

**Goods invoice lần hai.** Invoice cước không được tạo thêm goods amount 10m cho cùng hàng đã settle. Quantity reference của subsequent debit không phải một lần receipt mới.

**Retry đổi reference.** Bản gửi lại cùng nghĩa vụ không thành invoice mới chỉ vì số reference khác. Cần kiểm tra source/request keys và kết quả đã post.

### 15.2. Mẫu bản ghi ca planned invoice

| Trường | Nội dung |
|---|---|
| Case | DC-07 |
| Environment | Product/release/client |
| PO/item/condition | Số thật, condition có clearing |
| Material/area/S-V | Dữ liệu trước post |
| Supplier | M-CUOC thực |
| Trước thao tác | Clearing Có 800k, tồn 80 EA/10,8m |
| Input | Invoice carrier 800k |
| Selection | Planned delivery cost còn mở |
| Simulation | Nợ clearing 800k/Có supplier 800k |
| Posted result | Invoice/FI docs, dates, user |
| Sau thao tác | Clearing 0, tồn không tăng thêm, AP carrier 800k |
| Approval | Quyết định và phiên bản |
| Kết luận | PASS/FAIL/BLOCKED, ngoại lệ và owner |

### 15.3. Bằng chứng bắt buộc

- Mapping mã và thông tin môi trường.
- PO conditions hoặc service/freight source đã lưu.
- GR, quantity và value từng đợt.
- Price control, price unit, currency và số dư trước.
- Invoicing party và invoice gốc.
- Basis phân phối và tập item chịu phí.
- Simulation và approval.
- Logistics invoice, FI và supplier item.
- Clearing/GRIR cùng valuation/cost object reports.
- History và integration logs.
- Correction/reversal khi có.
- Ca chưa thực thi và giới hạn kết luận.

Không dùng tổng AP 10.800.000 thay toàn bộ bằng chứng. Một thông báo nhận request cũng chưa chứng minh invoice đã posted.

## 16. Chẩn đoán sai lệch

| Hiện tượng | Kiểm tra đầu tiên | Hướng phân tích |
|---|---|---|
| Không đề xuất planned cost | Selection, vendor, GR/history | Tìm đúng cost item còn mở |
| Clearing còn dù đã có AP carrier | Invoice vào UDC/G/L sai đường? | Nối invoice với condition/receipt |
| Tồn tăng 800k lần hai | Cost đã vào GR chưa | Tìm duplicate planned/UDC/settlement |
| AP đúng nhưng value sai | Cả chuỗi, không riêng invoice | So nguồn giá trị và destination |
| Quantity tăng khi chỉ có cước | Transaction/selection | Không lặp goods quantity/value |
| Phân phối sai material | Basis và tập item | Value, quantity hay custom rule |
| Tổng đúng nhưng item sai | Driver từng material | Không nghiệm thu theo tổng |
| UDC vào G/L thay stock | Configuration đã chọn | So requirement với destination |
| Cost không theo CC của PO | G/L riêng và derivation | Đọc object bắt buộc và nguồn gán |
| V có PRD | Stock coverage/thứ tự post | Tái dựng lượng tại thời điểm cost |
| S không tăng giá | Standard price/costing | Đọc PRD, không ép MAP |
| Actual cao hơn planned | Variance hay phí mới | Chỉ ghi phần tăng một lần |
| Invoice thấp hơn planned | Partial hay final | Giải thích dư clearing |
| Wrong supplier | Vendor/invoicing party | Sửa đúng chứng từ và nghĩa vụ |
| Settlement và manual AP cùng có | Nguồn tự động đã post? | Kiểm tra duplicate cùng cost |
| Gross tax bị vốn hóa | Deductibility/net-gross | Tách tax đúng treatment |
| Cost không có trong PO history | Nhánh G/L/reporting | Truy invoice/FI/reference |
| Timeout | Commit/log/status | Không gửi lại bằng reference mới |
| PO sửa nhưng GR cũ giữ giá | Lịch sử và hiệu lực | Quy trình correction được hỗ trợ |
| Clearing 0 nhưng AP trùng | Supplier items/source | Zero clearing chưa đủ đóng |
| Expense và stock đều tăng 800k | Hai đường song song | Xác định tác động trùng |
| Cost kỳ sau của hàng đã bán | Date/coverage/ML | Không tự restate COGS kỳ trước |

Thứ tự điều tra: xác định nghĩa vụ thật → đọc source → đọc GR/value đã ghi → invoice history → supplier/quantity/basis → S/V và tồn tại mốc → FI destination → clearing/GRIR/AP → chọn nơi sửa.

Không bắt đầu bằng journal bù hoặc write off. Chúng có thể làm tổng khớp tạm nhưng để nguồn sai và nguy cơ lặp lại.

## 17. Bài tập tự giải

### Bài 1 — Hóa đơn đến muộn

Cước 800.000 đã nằm trong planned condition và được ghi tại GR. Carrier gửi invoice một tuần sau. Có phải UDC chỉ vì invoice đến muộn không? Cần tham chiếu gì?

### Bài 2 — Hai lần nhận

PO 80 EA × 125.000, planned freight 800.000 cho toàn item, driver nhận theo quantity. GR 50 rồi 30. Tính goods value, freight, tổng từng GR và MAP sau hai GR theo ca V.

### Bài 3 — Carrier khác supplier

M-HANG bán 10m, M-CUOC thu 800k. User nhập invoice M-HANG 10,8m rồi carrier 800k. Tổng nghĩa vụ thành bao nhiêu và sai ở đâu?

### Bài 4 — Clearing và payable

Sau GR đủ 80 EA, freight clearing Có 800k, chưa có cost invoice. Có thể báo AP carrier 800k chưa? Khi planned invoice 800k post, material có tăng thêm 800k không?

### Bài 5 — Planned variance

Actual carrier 880k thay planned 800k, còn đủ stock V. Lập đối ứng, tính material value/MAP và AP carrier.

### Bài 6 — Planned/UDC trùng

GR đã ghi 800k planned. Carrier invoice 800k lại nhập UDC phân phối. Tồn 11,6m, clearing 800k còn mở. Vì sao AP carrier đúng 800k vẫn chưa đạt? Có nên write off clearing ngay không?

### Bài 7 — U-D và U-G

Hàng 80 EA/10m, không planned, phí 800k. Tính value/MAP, G/L riêng và AP của hai thiết kế phân phối/G/L.

### Bài 8 — Multi-item

A 20 EA × 100k, B 80 EA × 50k, cost 600k. Tính share theo value và unit value. Nếu policy quantity thì share là gì? Vì sao tổng 6,6m chưa đủ nghiệm thu?

### Bài 9 — Late cost

Đã nhận/invoice 80 EA giá 10m, xuất 60 × 125k, còn 20. Phí 800k áp 80 EA. Tính stock portion, PRD, value/MAP sau phí theo ca. PRD 600k có tự chứng minh COGS từng delivery được sửa không?

### Bài 10 — Giá chuẩn

Material S chuẩn 125k/EA. User kỳ vọng phí 800k tự làm chuẩn tăng 135k. Nêu điều cần kiểm tra và vì sao không ép kết quả V.

### Bài 11 — Phí mỗi chuyến

Hợp đồng nói 800k mỗi chuyến và có hai chuyến. PO của ca lại fixed 800k cho 80 EA. Kỳ vọng là 800k hay 1,6m? Cần làm gì với thiết kế?

### Bài 12 — Mua tiêu dùng

Net 10m, planned 800k, CC-A 70%/CC-B 30%, valued GR. Tính giá trị từng CC theo ca. Nếu UDC đi G/L riêng, có tự dùng 70/30 không?

### Bài 13 — Thuế giả lập

Cost net 800k, tax test 10% deductible hoàn toàn. Tính payable và cost net. Có dùng 880k làm phần tăng inventory trong ca này không?

### Bài 14 — Invoice chỉ cước

Goods đã settle 10m. App đề xuất 80 EA goods khi nhập carrier invoice 800k. Nêu xử lý trước post và vì sao không ghi goods amount lần hai.

### Bài 15 — Settlement đã post

Freight settlement đã tạo AP 800k. Supplier gửi lại bản invoice để nhập manual. Có ghi UDC nữa không? Cần nối chứng từ nào?

### Bài 16 — Warning và approval

Phụ phí chưa duyệt vượt ngưỡng nhưng system chỉ warning và vẫn post được. Policy yêu cầu chặn trước post. Kết luận và bằng chứng là gì?

### Bài 17 — Timeout

Planned carrier invoice đã bấm post nhưng mất phản hồi. User đổi reference để gửi lại. Rủi ro và thứ tự tra cứu?

### Bài 18 — Dư clearing

Planned 800k, carrier invoice 760k. Nêu hai tình huống cần phân biệt và cách quyết định dư 40k có hợp lệ không.

## 18. Gợi ý đáp án và tự đối chiếu

### Đáp án 1

Không. Thời điểm nhận giấy hóa đơn không đổi cost đã được thiết kế và ghi planned. Invoice cần chọn đúng planned delivery cost, PO/item/condition, carrier và receipt/bill of lading phù hợp để settle clearing.

Nếu nhập UDC toàn 800k sau khi planned đã vào GR, có nguy cơ thêm giá trị một lần nữa và để clearing treo.

### Đáp án 2

GR 50: goods 6.250.000, freight 500.000, tổng 6.750.000. GR 30: goods 3.750.000, freight 300.000, tổng 4.050.000.

Lũy kế 80 EA/10.800.000, MAP 135.000/EA theo giả định. Fixed 800k cho toàn item không tự là 800k mỗi GR.

### Đáp án 3

Tổng nghĩa vụ trở thành 10.800.000 + 800.000 = 11.600.000 nếu cả hai được post như mô tả. Ca đúng là M-HANG 10.000.000 và M-CUOC 800.000, tổng 10.800.000.

Cần kiểm tra condition vendor, invoicing party, goods/cost selections và source invoice. Không chuyển creditor bằng sửa master ngân hàng để chữa lỗi chứng từ.

### Đáp án 4

Chưa thể báo supplier open item carrier chỉ từ freight clearing. Phải kiểm tra invoice có post vào vendor chưa. Khi invoice đúng 800k settle planned đã ghi, mô hình Nợ clearing/Có carrier payable, material không tăng thêm nguyên 800k.

Clearing có vai trò khác vendor payable, và payable không đồng nghĩa đã trả tiền.

### Đáp án 5

Nợ freight clearing 800k, Nợ stock 80k, Có carrier payable 880k trong mô hình V đủ tồn của ca. Material value 10.880.000, quantity 80, MAP 136.000/EA. AP carrier 880k, không 800k và cũng không 1.680k.

Cần approval cho variance và kiểm tra destination thực. Không áp kết quả stock này cho S hoặc thiếu stock coverage.

### Đáp án 6

Cost 800k đã được ghi tại GR; UDC lại tăng value 800k, nên cùng cost bị nhân đôi trong tài sản và clearing chưa settle. Riêng AP carrier đúng không chứng minh toàn chuỗi đúng.

Không write off clearing ngay. Truy invoice/condition/GR và chọn correction được hỗ trợ để vừa bỏ phần giá trị trùng vừa settle nghĩa vụ đúng, giữ history.

### Đáp án 7

U-D: stock value 10.800.000, MAP 135.000, không expense G/L riêng trong mô hình. U-G: stock 10.000.000, MAP 125.000, G/L riêng 800.000.

Tổng payable đều 10.800.000 nếu goods10m và cost 800k là hai nghĩa vụ đúng. Difference nằm ở destination và thời điểm giá trị, không ở tổng AP.

### Đáp án 8

Value share A 200k, B 400k; value cuối A2,2m/20 =110k/EA, B4,4m/80 =55k/EA.

Quantity share A120k, B480k; unit cuối106k và56k. Tổng cả hai cách đều6,6m, nhưng từng material khác. Nếu requirement quantity thì value allocation không đáp ứng dù tổng đúng.

### Đáp án 9

Trước cost còn20 EA/2.500.000; xuất đã ghi7.500.000. Stock portion800k ×20/80 =200k, PRD600k. Sau cost tồn20 EA/2.700.000, MAP 135k.

PRD không tự chứng minh từngdelivery hoặc kỳCOGS đã được restate. Cần quy trình/tài khoản/CO/ML tương ứng. Đối chiếu số học là2,7m tồn +7,5m xuất +0,6m PRD =10,8m.

### Đáp án 10

Đọc S, standard price/price unit có hiệu lực, cost invoice/subsequent debit, tài khoản chênh lệch và closing/revaluation nếu có. S không tự đổi giá chuẩn sau mỗi cost invoice như mô hình V.

Không ép material value 10,8m vào vật tư S chuẩn125k khi chưa có price change/đánh giá lại hợp lệ. Chênh cost phải được giải thích ở các dòng thật.

### Đáp án 11

Requirement hợp đồng là1,6m nếu thật sự hai chuyến đều phát sinh phí800k và được chấp nhận. PO fixed800k toàn item là một thiết kế khác, không đủ đại diện requirement đó.

Cần làm rõ condition basis, số chuyến và source shipment/service, phê duyệt thiết kế rồi tính lại expected result. Không chỉ post thêm800k mỗi GR trong khi cấu hình còn ghi fixed tổng.

### Đáp án 12

CC-A:7m +560k =7.560.000. CC-B:3m +240k =3.240.000, tổng10.800.000 theo thiết kế valued GR và cùng driver.

UDC G/L riêng không mặc định dùng70/30 củaPO. Cần mapping, object requirement và derivation/distribution của G/L riêng.

### Đáp án 13

Tax test80k, gross payable880k, net cost 800k. Với deductible hoàn toàn trong giả định,80k tách theo treatment tax; không lấy880k làm net inventory cost.

Cần tax code/base/deductibility thực đã được duyệt; ví dụ không xác nhận rate luật định.

### Đáp án 14

Dừng trước post, kiểm tra transaction, reference và selection. Nếu planned-only, chọn đúng cost items. Nếu unplanned sau goods invoiced, dùng subsequent debit/cơ chế hỗ trợ đúng thiết kế.

Không ghi goods10m hoặc nhận/invoice80 EA như một lần mua mới. Quantity reference có thể phục vụ giá trị điều chỉnh, không tạo hàng thêm.

### Đáp án 15

Không nhập thêm UDC cùng nghĩa vụ. Truy freight/service source, settlement status, supplier invoice, FI payable, reference supplier và log tích hợp.

Nếu settlement mới là kế hoạch/draft, chưa cóAP, cần xác định bước invoicing còn thiếu theo luồng. Không coi mọi settlement number là đã hạch toán.

### Đáp án 16

FAIL với yêu cầu chặn trước post nếu user thực vẫn post được khoản chưa duyệt. Lưu threshold/policy, user, input, message level, thao tác tiếp tục, invoice/FI status và document numbers.

Sửa đúng control/config/workflow/quy trình được hỗ trợ rồi kiểm thử lại. Không đổi khoản sang loại khác chỉ để tránh thông báo hoặc bổ sung approval hồi tố làm bằng chứng ca đã đạt.

### Đáp án 17

Rủi ro là invoice/AP hoặc cost value bị ghi hai lần, nhất là khi reference mới vượt kiểm tra trùng. Tra invoice/PO history, clearing, supplier item, FI document và interface log theo original source trước.

Nếu đã commit, dùng kết quả đã có. Nếu chưa commit và trạng thái đã xác định, chỉ chạy bước còn thiếu theo retry contract, không gửi lại cả chuỗi.

### Đáp án 18

760k có thể là partial invoice, còn40k dự kiến hợp lệ. Hoặc760k là final amount được chấp nhận, khi đó phần planned dư cần được xử lý theo quy trình variance/correction thích hợp.

Đọc hợp đồng, invoice, receipt/cost history, final/partial decision, credit note và approval. Không coi mọi remainder là lỗi, cũng không để40k treo không owner.

## 19. Tiêu chí hoàn thành thực hành

Một bộ kết quả đủ để đánh giá phải trả lời:

1. Khoản chi là planned, UDC hay nguồn dịch vụ/settlement riêng, và vì sao.
2. Planned condition có tác động giá trị thật hay chỉ là dữ liệu hiển thị.
3. Cost được ghi lúc nào và có clearing nào.
4. Invoice tham chiếu đúng PO/item/condition/source nào.
5. Supplier/invoicing party nào nhận payable.
6. Basis và tập item phân phối là gì.
7. S/V, stock coverage và account assignment làm destination thay đổi ra sao.
8. Tax net/gross và treatment có được tách đúng.
9. Sau post, stock/cost/PRD, clearing/GRIR và AP có thể đối chiếu.
10. Không có cùng cost qua planned, UDC và settlement hai lần.
11. Retry/correction giữ được liên kết lịch sử.
12. Những ca chưa chạy hoặc khác giả định được nói rõ.

Chỉ so tổng amount của invoice hoặc tổng giá trị cuối lô không đủ. Cùng10.800.000 payable có thể đi vào ba đường khác nhau; cùng clearing 0 có thể vẫn có invoice duplicate.

Nếu chỉ đọc tài liệu hoặc chạy simulation, ghi đúng mức bằng chứng. Hoàn thành bài học không đồng nghĩa cấu hình đã được phê duyệt cho vận hành hoặc một invoice thật đã được thanh toán.

## 20. Tài liệu tham khảo

Các nguồn hỗ trợ cơ chế sản phẩm. Bộ80 EA, giá125.000 và cost 800.000 là ví dụ riêng của bài. Chọn tài liệu đúng sản phẩm/release trước khi áp dụng; một màn hình hoặc condition trong tài liệu không tự chứng minh môi trường đã cấu hình như vậy.

- [SAP Help — Delivery Costs (Planned and Unplanned)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/c370b6531de6b64ce10000000a174cb4.html): tổng quan phân biệt planned và unplanned cùng các lựa chọn xử lý.
- [SAP Help — Planned Delivery Costs trong Purchasing](https://help.sap.com/docs/SAP_ERP/967e1c2a6a8c4183b7e07d28e7574445/9c80b65334e6b54ce10000000a174cb4.html): basis tính phí, dữ liệu PO và freight vendor.
- [SAP Help — Planned Delivery Costs](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/975eb6531de6b64ce10000000a174cb4.html): ghi nhận khi GR và tài khoản clearing.
- [SAP Help — Reference to Planned Delivery Costs](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/1b6fb6531de6b64ce10000000a174cb4.html): tham chiếu, history và lượng/giá trị đề xuất.
- [SAP Help — Allocating Invoices](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/c46fb6531de6b64ce10000000a174cb4.html): chọn goods/cost items, nguồn tham chiếu và invoicing party.
- [SAP Help — Unplanned Delivery Costs](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/c970b6531de6b64ce10000000a174cb4.html): các cách phân phối/G/L riêng và phạm vi history.
- [SAP Help — Entering Unplanned Delivery Costs](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/a071b6531de6b64ce10000000a174cb4.html): nhập, chọn reference và kiểm tra destination qua simulation.
- [SAP Help — Example: Posting Unplanned Delivery Costs](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/db70b6531de6b64ce10000000a174cb4.html): ví dụ tác động tài khoản theo phân phối hoặc G/L.
- [SAP Help — Subsequent Debits/Credits](https://help.sap.com/docs/SAP_ERP/c587d5cadece40a285ce9a6d4a2a4908/ca5eb6531de6b64ce10000000a174cb4.html): khoản tăng/giảm sau invoicing và quantity liên quan.
- [SAP Help — Posting Subsequent Debit/Credits](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/e770b6531de6b64ce10000000a174cb4.html): account movements theo receipt, S/V và stock coverage.
- [SAP Help — Important Accounts for Invoice Verification](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/2d70b6531de6b64ce10000000a174cb4.html): phân biệt vendor account, GR/IR và freight clearing.
- [SAP Help — Create Supplier Invoice - Advanced](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/f9467657a11a0522e10000000a44147b.html): khả năng nhập và xử lý các loại invoice/cost trong app tương ứng.
- [SAP Help — Shipment Costs as Delivery Costs](https://help.sap.com/docs/SAP_ERP_SPV/8a10bc7f4f3c4d64a22c819907ca1e57/1993c95360267214e10000000a174cb4.html): ví dụ thiết kế tích hợp shipment cost vào delivery cost tại GR.

Khi chuyển bài thành test script dự án, giữ các nhánh độc lập và thay nhãn bằng mã thật. Mỗi kết luận phải nối được khoản chi được chấp nhận, nguồn thiết kế, thời điểm ghi nhận và chứng từ giá trị/công nợ cuối cùng.
