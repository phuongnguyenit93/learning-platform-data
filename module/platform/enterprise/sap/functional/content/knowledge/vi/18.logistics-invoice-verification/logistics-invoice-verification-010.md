# Chuẩn bị danh sách trường hợp nhận hàng chưa hóa đơn hoặc hóa đơn chưa khớp nhận hàng

## 1. Mục tiêu và đầu ra cần chuẩn bị

Một danh sách “GR chưa có IR” không nên chỉ là bảng PO còn số dư. Người xử lý cần biết hàng nào đã nhận, hóa đơn nào đã hạch toán, phần nào còn thiếu tại ngày chốt, vì sao lệch, ai chịu trách nhiệm và cần chứng từ nào để đóng trường hợp.

Bài này hướng dẫn chuẩn bị một danh sách có thể bàn giao cho kho, mua hàng và kế toán cùng xử lý. Trọng tâm là xác định đầy đủ và đúng bản chất các ngoại lệ; việc post invoice, sửa receipt, xử lý GR/IR account maintenance hoặc bút toán cuối kỳ là bước tiếp theo cần quyết định riêng.

Sau bài, bạn có thể:

1. Xác lập phạm vi và ngày chốt thống nhất.
2. Tổng hợp quantity/value của GR và IR theo từng PO/item, có xét trả hàng, credit memo và reversal.
3. Phân biệt lượng chưa nhận của PO với lượng đã nhận nhưng chưa invoiced.
4. Phân biệt invoice chưa được nhận giấy, chưa post, đã post nhưng bị giữ thanh toán và đã hủy.
5. Dùng cả logistics history và FI để xác nhận số dư.
6. Tách chênh quantity, chênh giá, cước, thuế, tiền tệ và sai reference.
7. Lập tuổi tồn, độ ưu tiên, owner, hành động và bằng chứng cho từng trường hợp.
8. Kiểm soát trùng dòng khi ghép nhiều receipt với nhiều invoice.
9. Chốt snapshot tại kỳ và theo dõi các chứng từ giải quyết phát sinh sau đó.
10. Đưa ra một bộ tổng hợp có thể đối chiếu lại, không bù trừ những vấn đề khác nhau.

Không có bộ tình huống bắt buộc cho bài này. Các mã PO và số liệu minh họa được đặt riêng cho đào tạo. Bảng kết quả là kỳ vọng học tập, không xác nhận đã chạy trên một hệ thống SAP cụ thể.

## 2. Ba danh sách thường bị trộn lẫn

| Danh sách | Câu hỏi | Ví dụ |
|---|---|---|
| PO chưa nhận đủ | Còn bao nhiêu so với lượng đặt được phép nhận? | Đặt100, nhận80, chưa nhận20 |
| GR/IR chưa khớp | Trong phần đã nhận và đã invoiced, lượng/giá trị nào chưa đối ứng? | Nhận80, invoice50, còn30 đã nhận chưa invoice |
| Supplier payable chưa trả | Hóa đơn đã hạch toán còn nghĩa vụ thanh toán bao nhiêu? | Invoice50EA đãpost5m, chưa trả5m |

Ba số có thể cùng tồn tại trên một PO nhưng không được cộng như cùng nghĩa vụ. Với giá100.000/EA:

- PO đặt100EA, giá trị10.000.000.
- GR80EA, giá trị8.000.000.
- IR50EA, net5.000.000.
- Chưa nhận theo PO20EA, giá trị cam kết2.000.000.
- Đã nhận chưa invoice30EA, giá trị đối chiếu3.000.000.
- AP từ invoice đãpost5.000.000 trước payment.

Không báo “còn nợ supplier10.000.000” chỉ từ tổng PO. Không gộp20EA chưa nhận vào30EA đã nhận chưa invoice để nói thiếu invoice50EA.

### 2.1. Danh sách chính và hàng đợi phụ

Danh sách chính nên chứa các trường hợp GR/IR cần làm rõ theo phạm vi đã chọn. Các hàng đợi phụ giữ những vấn đề liên quan nhưng không nhất thiết có số dư GR/IR:

- Invoice parked/draft đang chờ xử lý.
- Chênh giá có quantity khớp và GR/IR đã đối ứng.
- FI open items có net0 nhưng chưa được clearing.
- Planned delivery cost clearing chưa settle.
- Non-valuated receipt hoặc service process không có cùng hình dạng GR/IR.
- Invoice không PO hoặc giao dịch ngoài phạm vi.
- Credit note đang chờ hoặc return cần xác minh.
- Lỗi tích hợp và sai reference.

Tách riêng không có nghĩa bỏ qua. Mỗi hàng cần trạng thái và owner; tổng GR/IR chính không được cộng cả giá trị phụ theo cách ghi đôi.

### 2.2. “Hóa đơn chưa khớp” chưa phải hóa đơn sai

Một invoice trước receipt có thể nằm trong thiết kế được phép. Một receipt cuối tháng có invoice đầu tháng sau có thể là timing. Một return sau invoice cần credit memo, không cần nhận thêm hàng cho đủ.

Vì vậy, nhãn đầu tiên nên là triệu chứng đã chứng minh: “GR net lớn hơn IR net”, “IR quantity vượt GR quantity”, “invoice parked chưa post”. Nguyên nhân chỉ được chốt khi đã kiểm tra chứng từ.

SAP coi GR/IR reconciliation là hoạt động xử lý ngoại lệ cần phối hợp kế toán, mua hàng, kho và khi cần supplier. Xem [SAP Help — Reconcile GR/IR Accounts: Business Background](https://help.sap.com/docs/sap_s4hana_cloud_pe/651d8af3ea974ad1a4d74449122c620e/14bfe1818e1b4fec9f3e873599e2b754.html).

## 3. Xác lập phạm vi và ngày chốt

### 3.1. Bộ tiêu chí phải lưu cùng danh sách

| Tiêu chí | Nội dung cần quyết định |
|---|---|
| System/client/tenant | Hệ thống nguồn cụ thể |
| Product/release | Khả năng app/report và giới hạn áp dụng |
| Company code/ledger | Phạm vi kế toán |
| Plant/purchasing organization | Phạm vi logistics/mua hàng |
| Supplier | Có lọc supplier hay lấy toàn bộ trong scope? |
| PO/item type | Goods, services, STO, limit hoặc ngoại lệ nào |
| G/L và transaction keys | Những GR/IR/clearing account thực cần đối chiếu |
| Ngày chốt | Đến cuối ngày nào, múi giờ nào |
| Posting-date rule | Chứng từ nào được đưa vào snapshot |
| Clearing status tại key date | Không chỉ trạng thái hiện tại |
| Currency/amount type | Document, company code hoặc global currency |
| Đơn vị quantity | Base/order/price unit và quy đổi |
| Thời điểm trích xuất | Khi nào dữ liệu được lấy |
| Các exclusion | Lý do và owner cho phạm vi không bao phủ |

Không dùng tên kho để suy company code/valuation area. Không chọn G/L theo trí nhớ của một client khác. Nếu dự án có GR/IR custom accounts, phải xác nhận nguồn báo cáo có đọc chúng.

### 3.2. Key date khác thời điểm chạy báo cáo

Bộ minh họa dùng chốt **23:59 ngày30/06/2026, giờ Việt Nam**. Người lập có thể trích xuất ngày02/07, nhưng phải giữ hai lớp:

- Trạng thái tại30/06.
- Những sự kiện đã giải quyết hoặc thay đổi sau30/06.

Nếu invoice của một GR tháng06 được post ngày01/07, nó chưa làm receipt trở thành “đã có IR tại30/06”. Danh sách snapshot vẫn ghi ngoại lệ tại cutoff; cột follow-up có thể ghi đã giải quyết01/07 và chứng từ.

Ngược lại, nếu invoice được nhập ngày02/07 nhưng posting date hợp lệ30/06, snapshot theo posting date có thể cần cập nhật phiên bản theo quy trình khóa sổ. Lưu entry timestamp để giải thích dữ liệu đến muộn, không âm thầm thay file đã duyệt.

### 3.3. Open hiện tại và open tại ngày chốt

Một FI item có thể được clearing ngày01/07. Khi lập danh sách tại30/06, phải xác định nó có còn open tại key date hay không; report “open now” có thể bỏ mất item cần có ở snapshot tháng06.

SAP có chức năng phân tích GR/IR tại key date cho trình bày cuối kỳ; phạm vi và bút toán của chức năng đó cần được hiểu riêng. Không dùng một report current-only thay cho snapshot lịch sử khi chưa xác nhận. Xem [SAP Help — Analyze GR/IR Clearing Accounts and Display Acquisition Tax](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/3c4386576d360722e10000000a44147b.html).

Bài chỉ chuẩn bị danh sách. Việc chạy chức năng tạo adjustment/reclassification là một hành động khác, không được suy ra từ nhu cầu xem số tại ngày chốt.

### 3.4. Currency và đơn vị không được cộng lẫn

Không cộng netVND với grossUSD hoặc company-code amount với document amount. Mỗi tổng phải có currency và amount type.

Tương tự,100EA và100KG không thể bù trừ. Một item dùng BOX trên PO vàEA ở GR cần quy đổi theo tỷ lệ được lưu trong dữ liệu, không chia thủ công theo một giả định không có chứng cứ.

Nếu cùngmaterial có nhiều valuation type, special stock hoặc account assignment, giữ khóa phù hợp để không gộp những phần không cùng cơ sở.

## 4. Công thức làm việc và giới hạn

### 4.1. Quantity ròng theo lịch sử hợp lệ

Trong ví dụ goods đơn giản:

**GR quantity ròng = receipt hợp lệ − return/đảo receipt thuộc phạm vi.**

**IR quantity ròng = invoice đãpost − credit/cancellation có tác động quantity tương ứng.**

**Quantity gap = GR ròng − IR ròng.**

- Gap dương: có phần nhận nhiều hơn quantity đã invoiced.
- Gap âm: quantity đã invoiced nhiều hơn receipt ròng.
- Gap0: chưa đủ kết luận giá trị/clearing đã đúng.

Đây là công thức giải thích cho dữ liệu đơn giản. Credit memo chỉ điều chỉnh giá hoặc subsequent debit không được trừ quantity như credit trả hàng. Phải đọc transaction category và ảnh hưởng thật, không chỉ dựa dấu amount.

### 4.2. Giá trị hàng để phân loại

Trong ca một giá, không tax/FX:

**Gap value giải thích = GR net value phục vụ đối chiếu − IR value tương ứng trên GR/IR.**

Không thay IR value trên GR/IR bằng gross payable. Invoice có tax hoặc chênh giá có thể tạo nhiều đối ứng khác ngoài GR/IR.

Cột “giá trị hàng chưa có invoice ước tính” có thể dùng quantity gap ×giá của cơ sở đã ghi, nhưng phải ghi là phép tính dự kiến. Nó không thay số dư G/L khi có nhiều giá, partial invoicing, returns, exchange rate, account maintenance hoặc các cấu hình đặc thù.

### 4.3. Dấu logistics và dấu FI

Danh sách minh họa chọn:

- GR surplus trình bày giá trị dương.
- IR surplus trình bày giá trị âm.
- Balance FI thông thường trong các ca mua đơn giản có chiều ngược: GR tạo Có GR/IR, IR tạo Nợ GR/IR.

Ví dụ GR8m/IR5m cho gap+3m nhưng FI GR/IR còn Có3m. IR9m/GR6m cho gap−3m nhưng FI còn Nợ3m.

Lưu cả cột Direction và amount dương để người xử lý dễ đọc. Khi tổng signed, nêu rõ quy ước. Với returns và các nguồn kế toán khác, dùng reference/origin thực tế, không kết luận nguyên nhân chỉ từ Nợ/Có.

### 4.4. Quantity khớp và GR/IR balance0 vẫn có việc cần xử lý

Có thể có:

- Price variance vào stock/PRD.
- Tax sai.
- Invoice duplicated và một khoản bù không hợp lệ.
- FI items cùngPO/item net0 nhưng chưa clearing.
- Sai receipt reference dướiGR-based IV.
- Report gộp haiitem sai bù nhau.

Không dùng một điều kiện balance0 để đóng mọi vấn đề. Nhưng cũng không đưa toàn bộ price variance/tax vào giá trị GR/IR chưa khớp nếu nó không nằm trên tài khoản đó.

## 5. Bộ dữ liệu minh họa tại ngày30/06

### 5.1. Giả định

- Company code đào tạo CL10 và plant PL10; ánh xạ mã thật trước chạy.
- VND, base/order unit EA ở các ca chính.
- Mỗi PO/item là case riêng; không cộng quantity của những material khác nhau.
- Goods GR có định giá, invoice thông thường trừ ca nêu khác.
- Không discount, FX hoặc thuế trong bảng chính.
- Chưa có account maintenance/write-off hoặc payment.
- Snapshot đến30/06; ngày trích xuất ghi riêng.
- Nhãn P01…P09 là mã case, không phải số chứng từ SAP.

P02 cho phép invoice trước phần receipt tương ứng trong thiết kế giả định. Không dùng nó để kết luận mọi PO có GR-based IV đều cho post trước GR.

### 5.2. Các case nguồn

| Case | PO/item và giá | Lịch sử đến30/06 | Điểm cần nhận diện |
|---|---|---|---|
| P01 | PO-L01/10:100 EA ×100.000 | GR80 ngày10/06; IR posted50 ngày20/06 | Nhận80, invoice50, chưa nhận20 theo PO |
| P02 | PO-L02/10:60 EA ×150.000 | IR60 ngày12/06; GR40 ngày20/06 | Invoice vượt receipt ròng20 |
| P03 | PO-L03/10:100 EA, giá PO/chuẩn80.000 | GR100 ngày15/06; IR100 giá85.000 ngày18/06 | Quantity khớp; PRD500.000 ở ca S |
| P04 | PO-L04/10:100 EA ×100.000 | GR100 ngày08/06; IR100 ngày10/06; return20 ngày24/06; chưa credit | Cần credit sau return |
| P05 | PO-L05/10:40 EA ×50.000 | GR40/IR40 ngày05/06; đảo GR40 và hủy invoice40 ngày06/06 | Net0, kiểm tra FI clearing riêng |
| P06 | PO-L06/10:50 EA ×200.000 | GR50 ngày25/06; invoice50 parked ngày29/06, chưa post | Có bản invoice nhưng posted IR0 |
| P07A | PO-L07A/10:30 EA ×100.000 | GR30 ngày18/06; không IR đúng reference | Liên quan invoice gán nhầm P07B |
| P07B | PO-L07B/10:30 EA ×100.000 | IR30 ngày19/06; không GR; đã xác minh invoice thuộc P07A | Sai PO reference |
| P08 | PO-L08/10:20 EA ×100.000; planned freight500.000 | GR20 ngày21/06; goods IR20 ngày22/06; chưa invoice carrier | Goods khớp, freight clearing còn500.000 |
| P09 | PO-L09/10:100 EA ×100.000 | GR100 ngày25/06; IR100 net10m ngày26/06, tax giả lập1m | Gross AP11m không dùng so GR10m |

P09 chỉ dùng thuế giả lập để minh họa net/gross, không phải căn cứ thuế thực tế.

### 5.3. Quantity và value của goods

| Case | GR ròng | IR posted ròng | Gap quantity | Gap value minh họa | FI GR/IR goods còn lại |
|---|---:|---:|---:|---:|---|
| P01 | 80 EA | 50 EA | +30 EA | +3.000.000 | Có3.000.000 |
| P02 | 40 EA | 60 EA | −20 EA | −3.000.000 | Nợ3.000.000 |
| P03 | 100 EA | 100 EA | 0 | 0 trên GR/IR | 0, PRD500.000 riêng |
| P04 | 80 EA | 100 EA | −20 EA | −2.000.000 | Nợ2.000.000 |
| P05 | 0 | 0 | 0 | 0 | Net0; open/cleared kiểm tra riêng |
| P06 | 50 EA | 0 | +50 EA | +10.000.000 | Có10.000.000 |
| P07A | 30 EA | 0 | +30 EA | +3.000.000 | Có3.000.000 |
| P07B | 0 | 30 EA | −30 EA | −3.000.000 | Nợ3.000.000 |
| P08 goods | 20 EA | 20 EA | 0 | 0 | 0 |
| P09 goods | 100 EA | 100 EA | 0 | 0 | 0 |

Không đưa invoice parked của P06 vào IR posted. Không bỏ return20 của P04 vì invoice100 đã được ghi trước đó. Credit/reversal phải phân loại theo tác động quantity thực, không chỉ dấu amount.

### 5.4. Vì sao P03 không có GR/IR500.000?

P03 dùng S, giá chuẩn80.000/EA. GR100 tạo cơ sở GR/IR8.000.000. Invoice100 giá85.000 có net8.500.000; mô hình đơn giản ghi:

- Nợ GR/IR8.000.000.
- Nợ PRD500.000.
- Có payable8.500.000.

Quantity100 khớp100 và GR/IR về0. Price variance vẫn có thể cần phê duyệt, nhưng nằm ở hàng đợi giá, không phải500.000 hàng chưa có invoice.

SAP giải thích đường giá trị của invoice khác giá PO phụ thuộc price control và thứ tự GR/IR. Danh sách phải dùng dòng GR/IR thật. Xem [SAP Help — Invoices for Purchase Orders](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/be5eb6531de6b64ce10000000a174cb4.html).

### 5.5. Vì sao P09 không lệch1.000.000?

GR goods10m được đối ứng bởi IR trên GR/IR10m. Tax giả lập1m vào tax account theo treatment; AP gross11m. So AP11m với GR10m tạo một ngoại lệ giả.

Nếu cần đọc cả bốn, lưu riêng NetInvoice, Tax, GrossAP và GRIRInvoiceAmount. Không dùng tên “invoice value” cho mọi cơ sở.

### 5.6. P08 tách cước khỏi goods

Goods20 EA/2m đã khớp. Planned freight500k được giả định đã tạo clearing tại GR và chưa settle. Tạo một dòng DeliveryCostCase500k; không thêm quantity20 EA lần nữa vào nhóm goods.

Nếu report chính chỉ có goods, giữ cost ở hàng đợi phụ và cầu nối số dư. Không báo PO-L08 đã hết việc chỉ vì goods GR/IR0.

### 5.7. Tổng kiểm soát

Sáu dòng goods P01,P02,P04,P06,P07A,P07B có:

- GR surplus dương:3m +10m +3m =16.000.000.
- IR surplus theo độ lớn:3m +2m +3m =8.000.000.
- Net theo quy ước GR−IR:+8.000.000.
- Tổng tuyệt đối:24.000.000.
- Số dòng case goods:6.
- P07A/P07B net0 nhưng vẫn là hai dòng cần sửa; tổng tuyệt đối của cặp6m.

Delivery cost500.000 của P08 báo riêng. Nếu scope hợp lệ bao gồm cả goods và cost cùng currency, cầu nối net là8.500.000, tổng tuyệt đối24.500.000. Giữ subtotals để không biến tất cả thành goods GR/IR.

Không cộng các quantity gap thành một “tổng hàng còn40 chiếc” khi material khác nhau. Quantity chỉ tổng theo đối tượng và đơn vị có ý nghĩa đã xác định.

## 6. Từ triệu chứng đến hành động

| Case | Triệu chứng | Nguyên nhân/việc cần xác minh | Bước tiếp theo |
|---|---|---|---|
| P01 | GR surplus30 EA/3m | Chưa post IR cho phần nhận còn lại | AP xác nhận invoice; buyer theo dõi supplier |
| P02 | IR surplus20 EA/3m | Receipt còn thiếu | Kho/buyer xác minh lịch nhận và chứng từ |
| P04 | IR surplus20 EA/2m | Return20 chưa credit | Theo dõi credit, không tạo GR giả |
| P06 | GR surplus50 EA/10m | Invoice parked chưa FI | AP xử lý nguyên nhân và approval |
| P07A | GR surplus30 EA/3m | Invoice gán sai sang P07B | Liên kết hai case, sửa source hợp lệ |
| P07B | IR surplus30 EA/3m | Wrong PO reference đã xác minh | Correction đúng quy trình, không bù số |
| P08 cost | Clearing500k | Chưa carrier invoice | AP/logistics đối chiếu condition/carrier |
| P03 side | Price variance500k | GR/IR0 | Hàng đợi giá riêng |
| P05 side | Net0 sau đảo | FI có thể chưa clearing | Kiểm tra hàng đợi clearing kỹ thuật |
| P09 control | Goods khớp | Tax riêng1m | Loại khỏi goods exceptions, ghi lý do |

“Chờ invoice” cần cụ thể: supplier chưa phát hành, chưa gửi, đã gửi nhưng AP chưa nhận, draft/parked, hay đã post sai reference. Mỗi trạng thái có hành động và owner khác.

### 6.1. Surplus không tự là payment block

IR surplus là trạng thái đối chiếu, chưa chứng minh payment blocked. Đọc FI và block thật. Một invoice posted/payment blocked có thể đã đối ứng đầy đủ GR/IR; không thêm missing-invoice case chỉ vì chưa thanh toán.

### 6.2. Nguyên nhân phải dựa bằng chứng

Không gán lỗi supplier, kho hoặc cá nhân từ số lệch đơn thuần. Timing, đơn vị hoặc reference sai đều có thể tạo ngoại lệ. Ghi root cause “đang xác minh” khi chưa chắc.

Một thuật toán nghi duplicate chỉ tạo gợi ý cần kiểm tra, không tự cho phép hủy invoice. Danh sách phải giữ nguồn chứng cứ và người quyết định hành động.

## 7. Thiết kế một dòng trường hợp để người khác xử lý được

### 7.1. Khóa nghiệp vụ và cấp chi tiết

Dùng company code + PO + item làm cấp tổng hợp cơ sở trong phạm vi bài. Case ID phải ổn định giữa các lần cập nhật; không dùng số thứ tự dòng Excel làm định danh lâu dài. Một ví dụ là `CL10-PO-L01-00010-GOODS`. Nếu cùng PO/item có nhiều loại ngoại lệ cần xử lý độc lập, tạo case con và giữ liên kết về item gốc.

Với GR-based invoice verification, phải giữ tham chiếu từng lần GR hoặc delivery note thích hợp. Một tổng PO/item đúng không bảo đảm từng GR đã được invoice đúng. Với dịch vụ, đối tượng đối chiếu có thể gắn service entry sheet theo thiết kế quy trình. Planned delivery costs có loại chi phí, đối tác và tài khoản clearing riêng; không trộn vào quantity hàng hóa. SAP phân biệt cách tập hợp PO-based, GR-based và service-based trong cấu trúc kiểm tra hóa đơn. [SAP — Purchase Order Structure](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/706fb6531de6b64ce10000000a174cb4.html?version=6.18.latest)

Một quan hệ dữ liệu thường gặp là một PO/item có ba lần nhận và hai invoice. Nếu join trực tiếp cả ba dòng GR với cả hai dòng IR bằng PO/item, kết quả có thể thành sáu dòng và nhân sai số lượng, giá trị. Cách chuẩn bị:

1. Đọc từng nguồn và giữ khóa chứng từ gốc.
2. Loại trùng kỹ thuật bằng khóa thực, không loại chỉ vì amount giống nhau.
3. Tổng hợp GR hợp lệ theo cấp so sánh; tổng hợp IR posted hợp lệ riêng.
4. Ghép các tổng theo khóa chung hoặc dùng tham chiếu chi tiết đã được xác minh.
5. Giữ bảng chi tiết dẫn ngược về từng dòng chứng từ, kể cả dòng đảo.
6. Đối chiếu số dòng và tổng trước/sau biến đổi để chứng minh không nhân hoặc mất dữ liệu.

Không áp dụng FIFO tự đặt để khẳng định invoice đã khớp một receipt cụ thể khi chứng từ không có tham chiếu đó. Nếu cần một quy tắc phân bổ phục vụ tuổi tồn, ghi rõ đó là quy tắc phân tích được doanh nghiệp chấp thuận, giữ phần chưa phân bổ và cho phép truy vết.

### 7.2. Từ điển dữ liệu tối thiểu

Không nhất thiết đưa mọi cột lên màn hình làm việc. Có thể tách bảng tóm tắt với bảng chứng từ, nhưng bàn giao phải giữ được các nhóm thông tin sau:

| Nhóm | Trường cần có | Ý nghĩa kiểm soát |
|---|---|---|
| Định danh | Case ID; Parent Case ID; loại case; company; PO/item; material/service; supplier | Không lẫn hai item, hai nhà cung cấp hoặc hàng và cước |
| Phạm vi | Hệ thống/client; phiên bản báo cáo; ledger nếu có; plant; purchasing organization; tài khoản/transaction key trong scope | Có thể tái lập cùng tập dữ liệu |
| Thời điểm | Ngày chốt; múi giờ nếu có giờ; thời điểm trích; tiêu chí posting date; snapshot version | Phân biệt tình trạng tại ngày chốt và kết quả biết được sau đó |
| Thiết kế mua | Item category; account assignment; GR expected; GR valuated; GR-based IV; invoicing plan/ERS nếu liên quan | Biết một receipt hoặc invoice có thực sự được kỳ vọng không |
| Đơn vị | Order UoM; base UoM; invoice UoM; conversion; price unit | Tránh so thùng với chiếc hoặc giá trên 100 đơn vị với giá trên 1 đơn vị |
| Receipt | Tổng GR ban đầu; reversal/return; GR net; document/date/item; tham chiếu GR còn mở | Giải thích số nhận thuần và tuổi của phần còn thiếu |
| Invoice | Posted IR; credit/cancellation có quantity; IR net; value-only adjustment riêng; document/date/item; invoice reference | Không tính parked hoặc điều chỉnh giá như quantity đã nhận hóa đơn |
| Giá trị | Goods GR value; goods IR value; chênh theo quy ước; tiền tệ; loại tỷ giá nếu dùng; price variance riêng | So sánh cùng cơ sở và không cộng tiền khác loại |
| FI | Accounting document/line; G/L; debit/credit; open/cleared tại ngày chốt; clearing document/date nếu có | Nối ngoại lệ logistics với số dư và trạng thái FI |
| Thành phần khác | Thuế; AP gross; freight/cost type; tài khoản clearing cước; unplanned cost theo thiết kế | Không làm sai chênh goods bằng tổng phải trả supplier |
| Xử lý | Nhóm nguyên nhân; độ tin cậy; owner chính; bộ phận hỗ trợ; hành động; hạn; trạng thái; người duyệt nếu cần | Biến danh sách thành công việc cụ thể |
| Chứng cứ | Link/ID PO history; GR/return; invoice; FI; xác nhận supplier; dữ liệu giao nhận | Người nhận case có thể kiểm tra lại |
| Lịch sử | First identified; first open source date; last movement; last update; resolution date; kết quả sau ngày chốt | Không làm trẻ hóa tồn hoặc xóa lịch sử ngoại lệ |

Cột mã tài khoản phải dùng mã thực tế của môi trường, không sao chép tài khoản ví dụ. Một doanh nghiệp có thể có nhiều tài khoản GR/IR do valuation, chart of accounts hoặc thiết kế tổ chức. Một tài khoản có số dư không đồng nghĩa tất cả dòng thuộc phạm vi hàng mua đang phân tích.

Trường `root_cause_confidence` có thể dùng ba giá trị thực hành: **chưa xác minh**, **có bằng chứng sơ bộ**, **đã xác nhận**. Đây là quy ước quản lý của bài học, không phải bộ trạng thái chuẩn bắt buộc của SAP.

### 7.3. Ví dụ một bản ghi đủ để bàn giao

| Trường | Giá trị minh họa P06 |
|---|---|
| Case ID | CL10-PO-L06-00010-GOODS |
| Snapshot | LIV-20260630-v1; trích ngày 02/07/2026 |
| Ngày chốt | 30/06/2026 |
| Chênh nghiệp vụ | GR net 50 EA; posted IR net 0 EA; GR surplus 50 EA |
| Giá trị | +10.000.000 VND theo GR − IR; FI GR/IR có số dư Có 10.000.000 VND |
| Chứng từ gốc | GR 25/06; PO history; invoice parked 29/06 và trạng thái tại ngày chốt |
| Nguyên nhân | Invoice đã có bản ghi parked, chưa posted; lý do chưa post đang xác minh |
| Owner chính | AP phụ trách supplier này |
| Hành động | Xác minh dữ liệu và approval của invoice parked; xử lý theo quyền được cấp; cập nhật số chứng từ posted nếu hoàn tất |
| Hạn minh họa | 03/07/2026, do owner và người quản lý thống nhất |
| Tiêu chí xác nhận xử lý | Có chứng từ posted hợp lệ, đối chiếu lại PO/item và FI; nếu sau ngày chốt thì ghi resolution sau cutoff |
| Điều không được ghi | “Không có hóa đơn” nếu chứng cứ đã cho thấy invoice parked; “đã có IR” chỉ vì tồn tại bản parked |

Case không cần chứa bản sao mọi tài liệu nếu hệ thống lưu trữ đã có quyền truy cập phù hợp. Cần ID/link ổn định, đúng phiên bản và đủ để người nhận xác minh. Không đưa thông tin cá nhân hoặc chi tiết thanh toán không cần thiết vào bảng gửi rộng.

## 8. Quy trình chuẩn bị danh sách theo từng bước

### Bước 1 — Khóa phạm vi và ngày chốt

Ghi rõ phạm vi trước khi trích: tổ chức, tài khoản, loại item, ngày chốt, đơn vị và tiền tệ. Phân biệt báo cáo đóng kỳ với danh sách tác nghiệp đang chạy. Ngày chứng từ của supplier không thay thế posting date dùng để quyết định khoản đã hạch toán vào kỳ.

Nếu ngày trích sau ngày chốt, yêu cầu dữ liệu tái lập trạng thái tại ngày chốt. Nếu công cụ chỉ cho tình trạng hiện tại, ghi giới hạn và dùng nguồn lịch sử thích hợp; không đổi tên một bảng hiện tại thành snapshot quá khứ.

### Bước 2 — Lấy các nguồn độc lập

Chuẩn bị tối thiểu:

- PO và cấu hình/indicator liên quan của item.
- Lịch sử GR, return, reversal và số lượng, giá trị thực tế.
- Invoice posted, credit memo, cancellation, subsequent debit/credit; parked/draft ở tập riêng.
- Dòng FI của tài khoản GR/IR trong scope, với trạng thái phù hợp ngày chốt.
- Cước/chi phí mua và chứng từ liên quan nếu nằm trong scope.
- Chứng cứ vận hành để xác minh nguyên nhân: delivery, biên bản nhận, trả hàng, xác nhận supplier.

Một báo cáo PO có thể đủ phát hiện sơ bộ, nhưng không tự chứng minh mọi invoice đã posted hoặc mọi dòng FI đã cleared. Giữ nguồn của từng thông tin thay vì ghi chung “theo SAP”.

### Bước 3 — Chuẩn hóa mà không làm mất dấu gốc

Áp dụng cùng quy ước dấu, đơn vị, price unit và loại tiền. Lưu cả giá trị gốc lẫn giá trị chuẩn hóa. Nếu thiếu conversion hoặc không xác định được tiền tệ, đưa case vào hàng đợi dữ liệu; không tự chọn một hệ số để ép khớp.

Với VND, lượng EA và số tiền đơn giản trong ví dụ, phép tính rất trực tiếp. Môi trường thực có thể có order unit, order price unit, invoice unit và tỷ giá khác nhau. Chỉ cộng khi đã xác định cơ sở so sánh hợp lệ; số lượng đổi đơn vị không tự làm cho giá trị bằng nhau.

### Bước 4 — Xử lý vòng đời chứng từ

Ghép receipt với reversal và invoice với cancellation bằng tham chiếu thực. Giữ cả chứng từ gốc và đảo trong lịch sử; số thuần chỉ là kết quả tính. Return là sự kiện vận hành cần follow-up khác với một receipt bị đảo vì nhập sai.

Parked/draft nằm trong cột “đã có chứng từ chờ xử lý”, không cộng vào posted IR. Invoice posted nhưng payment blocked vẫn thuộc posted IR. Subsequent debit/credit chỉ thay đổi giá trị nếu bản thân chứng từ không điều chỉnh quantity.

### Bước 5 — Tính chênh và phân nhóm

Tính GR net, IR net và chênh ở đúng cấp. Phân loại GR surplus, IR surplus, value-only issue, delivery cost, technical clearing hoặc dữ liệu cần kiểm tra.

Nếu một item có cả chênh quantity và giá, có thể giữ một case chính kèm hai thành phần nguyên nhân hoặc hai case con có liên kết. Không cho giá trị case con cộng trùng vào tổng ngoại lệ. Quy tắc cộng tổng phải nêu rõ.

### Bước 6 — Đối chiếu số dư FI

Nối chứng từ logistics với accounting document liên quan. Với quy ước bài học, GR surplus +3.000.000 tương ứng số dư Có GR/IR 3.000.000; không ép hai cột có cùng dấu nếu nguồn dùng debit/credit.

Đối chiếu theo tài khoản, company, currency và ngày chốt phù hợp. Điều tra khoảng chênh giữa danh sách và sổ: khác scope, posting sau cutoff, sai loại tiền, dòng manual, account maintenance, khác account assignment, open-item handling hoặc dữ liệu chưa đầy đủ. Không thêm một “dòng cân” không có chứng từ để làm tổng bằng sổ.

### Bước 7 — Xác minh ngoại lệ và chủ sở hữu

Kiểm tra từng case đủ lớn hoặc có rủi ro; áp dụng quy tắc chọn mẫu/kiểm tra do đơn vị đặt ra nếu số lượng lớn. Trường hợp chưa đủ bằng chứng vẫn có thể xuất hiện trong danh sách, nhưng phải ghi “đang xác minh” cùng dữ liệu thiếu và người bổ sung.

Gán một owner chính có quyền điều phối; các bộ phận hỗ trợ được liệt kê riêng. “Kho/AP/mua hàng” đồng thời trong một ô không cho biết ai chịu trách nhiệm đến hạn.

### Bước 8 — Đặt ưu tiên và hạn

Áp dụng chính sách vật chất, tuổi tồn, kỳ đóng sổ, tính quan trọng của supplier/vật tư và trạng thái tranh chấp. Hạn xử lý cần có ngày cụ thể, không chỉ “gấp”. Hành động phải trả lời được việc tiếp theo là thu thập chứng cứ, xác minh receipt, yêu cầu invoice/credit, sửa reference hay điều tra cấu hình.

### Bước 9 — Chốt các kiểm soát số liệu

So tổng với nguồn, đếm dòng, xác nhận đơn vị/tiền tệ, giữ case đã loại cùng lý do. Tổng signed, gross absolute và tổng theo hướng phải được trình bày riêng. Nếu có nhiều currency, trình bày theo từng currency hoặc nêu rõ cơ sở chuyển đổi báo cáo.

### Bước 10 — Bàn giao một phiên bản có thể tái lập

Bàn giao bảng tóm tắt, chi tiết chứng từ, bộ lọc, thời điểm trích và các hạn chế. Khóa snapshot tại ngày chốt; dùng trường update hoặc phiên bản mới cho diễn biến sau đó. Danh sách có thể được theo dõi trong công cụ đã được đơn vị phê duyệt, miễn là giữ case ID, lịch sử và quyền truy cập cần thiết.

## 9. Chọn công cụ SAP theo đúng môi trường

Không có một mã giao dịch hay app duy nhất áp dụng cho mọi ECC, S/4HANA on-premise, private cloud và public cloud. Trước khi thực hành, xác nhận release, scope đã kích hoạt, role và loại open item management của tài khoản. Không yêu cầu người học mở app chưa được cấp quyền rồi suy ra dữ liệu không tồn tại.

| Mục đích | Công cụ có thể dùng khi môi trường hỗ trợ | Điều cần kiểm tra |
|---|---|---|
| Xem tổng quan ngoại lệ | Monitor GR/IR Account Reconciliation, F3303 | Phân biệt KPI PO item và open FI item; dùng drill-down để xem nguồn |
| Làm việc với PO item có chênh | Reconcile GR/IR Accounts, F3302 | Bộ lọc, nguồn dữ liệu, hạn chế theo loại chứng từ và thời điểm |
| Kiểm tra lịch sử PO | Màn hình hiển thị PO/PO history, ví dụ ME23N ở hệ thống phù hợp | Receipt, invoice, return, reversal, reference và indicator item |
| Đối chiếu accounting | Báo cáo G/L line items phù hợp loại tài khoản và ngày chốt | Open tại key date khác trạng thái current; kiểm tra clearing date |
| Xem invoice chưa posted | Công cụ hiển thị/duyệt supplier invoice được triển khai | Trạng thái parked/draft phải tách khỏi posted và payment block |
| Phân tích kết kỳ | Công cụ phân tích GR/IR theo key date trong thiết kế tài chính | Mục đích trình bày số dư và adjustment khác với lập danh sách xử lý |

F3303 cung cấp tổng quan và đường dẫn tới các trường hợp cần đối chiếu. Không thay số lượng PO item bằng số open FI line để báo cáo “số case”: hai chỉ số có thể đếm hai đối tượng khác nhau. [SAP — Monitor GR/IR Account Reconciliation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/8700d78b2faf49f6aff17857bd674f27.html)

F3302 là worklist cho PO item có lượng hoặc giá trị khác nhau; tài liệu SAP nêu giới hạn đối với scheduling agreements và dữ liệu lịch sử trong ngữ cảnh app. Vì vậy, một bản trích hiện tại từ app không tự chứng minh trạng thái tại 30/06. Kiểm tra tài liệu đúng release trước khi thiết kế quy trình trích và truy vết. [SAP — Reconcile GR/IR Accounts](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/latest/en-US/17f3a45189524e78b4a80bf51ff2b741.html)

Nếu môi trường dùng MB5S hoặc báo cáo nội bộ, ghi tên, biến thể và phạm vi thực tế vào hồ sơ. Kiểm chứng báo cáo đó xử lý reversal, parked, chi phí, currency và key date thế nào; không suy ra mọi màn hình cùng tên đều có cùng cột hoặc cùng chức năng.

Báo cáo dòng FI cũng phải phù hợp chế độ quản lý open item. Ví dụ, tài liệu Display Line Item Entry, F2218 nêu giới hạn với open/cleared GR/IR items thuộc extended open item management. Nếu môi trường dùng cơ chế này, chọn công cụ hỗ trợ tương ứng thay vì kết luận “không có số dư” từ một app không hiển thị loại dữ liệu đó. [SAP — Display Line Item Entry](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/ba77e6d5618047c9a306a33441267874.html)

### 9.1. Những phạm vi cần tuyến đối chiếu riêng

- **GR không valuated:** quantity và giá trị FI không đi theo giả định receipt có ghi Có GR/IR của bộ ví dụ.
- **Dịch vụ:** kiểm tra service entry/acceptance và logic invoice theo cấu hình thực.
- **Invoicing plan hoặc thiết kế không kỳ vọng GR:** thiếu GR có thể đúng quy trình, không tự là lỗi kho.
- **ERS:** phân biệt chứng từ phát sinh theo settlement với invoice supplier gửi theo cách thông thường.
- **STO/intercompany và quy trình đặc thù:** xác định rõ luồng công ty, chứng từ và tài khoản trước khi nhập chung danh sách.
- **Invoice trực tiếp G/L không tham chiếu PO:** không gán PO/item giả để đưa vào công thức GR − IR.
- **Chi phí mua, thuế hoặc tỷ giá:** giữ cơ sở riêng khi không đối ứng giống goods GR/IR.

Các phạm vi này không bị coi là “không cần kiểm soát”. Chúng cần bộ quy tắc, chủ sở hữu và tổng kiểm soát phù hợp. Tài liệu invoicing plan của SAP mô tả thiết kế có thể không kỳ vọng GR; đó là lý do phải đọc thiết kế PO trước khi gắn nhãn thiếu nhận hàng. [SAP — Invoicing Plan](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/f680b65334e6b54ce10000000a174cb4.html)


## 10. Tuổi tồn và ưu tiên xử lý

### 10.1. Chọn ngày gốc có ý nghĩa

Tuổi tồn phải đo thời gian của phần ngoại lệ còn mở, không chỉ số ngày kể từ lần người dùng mở báo cáo. Định nghĩa dùng trong bài:

> Tuổi tại ngày chốt = số ngày lịch giữa ngày gốc của phần ngoại lệ và ngày chốt; không tính ngày gốc.

Đây là quy ước phân tích của ví dụ, không phải khẳng định mọi app SAP tính aging như vậy. Nếu doanh nghiệp dùng ngày làm việc, baseline khác hoặc bucket theo quy tắc riêng, ghi rõ và áp dụng nhất quán.

Với receipt chưa invoice, ngày gốc thường liên quan receipt còn chưa được đối ứng sau khi đối chiếu chi tiết. Với invoice vượt receipt, ngày gốc thường là posting date của phần invoice chưa được nhận hàng đối ứng. Với return sau khi đã invoice, giữ ngày return tạo ra ngoại lệ hiện tại, đồng thời lưu receipt và invoice ban đầu để biết lịch sử đầy đủ.

Không dùng invoice mới nhất hoặc ngày sửa ghi chú để đặt lại tuổi của receipt cũ. Một receipt được invoice một phần vẫn có phần còn mở từ sự kiện trước đó. Nếu chưa xác định được phần receipt nào còn mở, ghi rõ giới hạn của cách tính tuổi và bổ sung dữ liệu; không tự giả định một thứ tự phân bổ là tham chiếu chứng từ thật.

### 10.2. Tuổi tồn của bộ ví dụ tại 30/06/2026

| Case | Ngày gốc dùng trong bài | Tuổi | Giải thích |
|---|---|---:|---|
| P01 | GR 10/06 | 20 ngày | Phần 30 EA còn thiếu IR gắn receipt này; invoice một phần 20/06 không làm tuổi về 10 ngày |
| P02 | IR 12/06 | 18 ngày | 20 EA invoice chưa được receipt đối ứng |
| P04 | Return 24/06 | 6 ngày | Return tạo IR surplus hiện tại; receipt 08/06 vẫn giữ trong lịch sử |
| P06 | GR 25/06 | 5 ngày | Invoice parked 29/06 không làm mất tuổi receipt chưa posted IR |
| P07A | GR 18/06 | 12 ngày | Receipt chưa có invoice đúng reference |
| P07B | IR 19/06 | 11 ngày | Invoice sai reference chưa được correction hợp lệ |
| P08 cost | Receipt/sự kiện ghi nhận cước 21/06 theo giả định ví dụ | 9 ngày | Theo dõi chi phí riêng, không cộng vào tuổi goods quantity |

Ví dụ bucket quản trị có thể là 0–7, 8–30, 31–60, 61–90 và trên 90 ngày. Bucket là chính sách minh họa; ngưỡng thật phải do đơn vị thống nhất. “Trên 90 ngày” không tự có nghĩa đủ điều kiện xóa khoản.

Tuổi sự kiện, hạn supplier gửi invoice và hạn owner xử lý là ba thông tin khác nhau. P01 có tuổi 20 ngày chưa cho biết supplier đã trễ cam kết: cần thêm điều khoản, chứng từ giao hàng và hạn kỳ vọng. Một case mới 2 ngày vẫn có thể khẩn nếu làm gián đoạn hoạt động hoặc ảnh hưởng đáng kể kỳ đóng sổ.

### 10.3. Không xếp ưu tiên chỉ bằng signed net

Bốn nhóm tiêu chí thường dùng:

| Tiêu chí | Cách sử dụng | Sai lầm cần tránh |
|---|---|---|
| Giá trị tuyệt đối | Nhìn cả GR surplus và IR surplus theo từng case | Chỉ nhìn net +8 triệu rồi bỏ qua 24 triệu ngoại lệ hàng hóa |
| Tuổi và lịch sử | Xem first open source, last movement và số kỳ lặp lại | Coi ngày cập nhật ghi chú là tuổi mới |
| Ảnh hưởng nghiệp vụ | Vật tư quan trọng, supplier, tranh chấp, nhận hàng thực tế | Đồng nhất mọi IR surplus với hàng đã thiếu vật lý |
| Tính sẵn sàng xử lý | Có đủ chứng cứ, owner và phương án hợp lệ chưa | Ưu tiên khoản dễ “làm về 0” dù chưa đúng bản chất |

Trong bộ dữ liệu, P06 có giá trị lớn nhất và đang parked nên cần AP kiểm tra sớm. P07A/P07B có net bằng 0 nhưng sai reference đã xác nhận, cần ưu tiên sửa luồng nguồn vì có thể làm sai theo dõi cả hai PO. P04 cần theo dõi credit do return, không giao kho “nhận bù 20 EA” chỉ để khớp số.

Một bảng ưu tiên tốt ghi cả lý do. Nhãn “cao” đứng một mình khó kiểm chứng và dễ thay đổi tùy người lập.

## 11. Danh sách bàn giao mẫu

Các owner dưới đây là vai trò minh họa; phải thay bằng người/bộ phận được giao thật trong môi trường vận hành. Hạn là giả định sau khi chốt dữ liệu 30/06 và trích ngày 02/07, không phải SLA SAP mặc định.

### 11.1. Hàng hóa — sáu dòng ngoại lệ chính

Đơn vị giá trị trong bảng là triệu VND; dấu theo GR − IR.

| Case | Chênh lượng | Chênh giá trị | Trạng thái và bằng chứng | Owner chính; hỗ trợ | Hành động tiếp theo; hạn minh họa |
|---|---:|---:|---|---|---|
| P01 | +30 EA | +3 | Receipt 80, posted IR 50; phần chưa IR đã xác định tại PO/item | AP; mua hàng | Xác minh invoice cho 30 EA: chưa phát hành, chưa nhận hay chờ xử lý; thống nhất lịch với supplier qua người được giao; 06/07 |
| P02 | −20 EA | −3 | Posted IR 60, GR 40; thiết kế cho phép invoice trước receipt trong tình huống này | Mua hàng; kho/AP | Kiểm tra delivery và thực nhận còn 20 EA; xác định nhận hàng đang tới, thiếu posting hay invoice cần correction; 03/07 |
| P04 | −20 EA | −2 | Return 20 ngày 24/06; chưa có credit đối ứng | Mua hàng; AP/kho | Xác minh return và thỏa thuận credit; theo dõi credit hợp lệ, giữ liên kết return; 03/07 |
| P06 | +50 EA | +10 | GR 50; invoice parked 50 chưa posted | AP; người duyệt/mua hàng nếu cần | Xác minh vướng mắc và xử lý invoice theo approval; đối chiếu lại sau post; 03/07 |
| P07A | +30 EA | +3 | GR thuộc PO-L07A; invoice liên quan đã gán PO-L07B | AP; mua hàng/FI | Cùng P07B xác định correction nguồn được phép, giữ hồ sơ quyết định; 03/07 |
| P07B | −30 EA | −3 | IR sai PO đã xác nhận; không có GR thuộc item này | AP; mua hàng/FI | Correction theo chứng từ gốc và kiểm tra cả hai PO; không bù trừ trong bảng; 03/07 |
| **Tổng signed hàng hóa** | **Không cộng EA giữa các SKU** | **+8** | GR surplus +16; IR surplus −8; gross absolute 24 | Người điều phối | Kiểm soát tổng theo từng hướng và từng currency |

P01 còn 20 EA chưa nhận theo PO là thông tin mua hàng riêng, không cộng vào GR surplus 30 EA. Một case có thể cần theo dõi cả giao hàng và invoice, nhưng phải phân biệt lượng chưa nhận với lượng đã nhận chưa được invoice.

### 11.2. Chi phí và hàng đợi phụ

| Hàng đợi | Trường hợp | Giá trị | Cách trình bày và trách nhiệm |
|---|---|---:|---|
| Planned delivery cost | P08: chưa carrier invoice cho cước đã ghi nhận | +500.000 VND theo quy ước cost clearing của ví dụ | Case riêng theo cost type/account; AP logistics phối hợp mua hàng xác minh carrier và invoice; không tạo thêm 20 EA goods |
| Giá | P03: invoice giá 85.000 thay vì 80.000 | Price variance 500.000 VND | Không đưa vào principal goods GR/IR gap vì GR/IR đã bằng 0 trong giả định; chủ giá/mua hàng và AP xác minh phê duyệt |
| Clearing kỹ thuật | P05: GR và IR đều đã đảo | Net 0 | Kiểm tra trạng thái FI; nếu còn open items phù hợp thì sang tuyến clearing được phê duyệt |
| Kiểm soát thuế/AP | P09: goods 10 triệu, AP gross 11 triệu | Tax giả định 1.000.000 VND | Không đưa tax vào goods gap; thuế và AP được đối chiếu theo tuyến riêng |
| Theo dõi giao hàng | P01: phần PO chưa nhận | 20 EA; 2.000.000 VND theo giá PO | Danh sách giao hàng riêng; không nhận diện là GR chưa invoice vì chưa có receipt |

Nếu bàn giao gồm cả goods và planned delivery cost trong cùng phạm vi hợp lệ, trình bày hai subtotal:

- Goods: net +8.000.000 VND; gross absolute 24.000.000 VND.
- Planned delivery cost: net +500.000 VND; gross absolute 500.000 VND.
- Tổng hai nhóm: net +8.500.000 VND; gross absolute 24.500.000 VND.

Không cộng thêm price variance P03 vào tổng clearing trên. Không thêm tax P09 hoặc phần PO chưa receipt P01. Tổng này cũng không phải công nợ phải trả supplier: AP bao gồm các thành phần và trạng thái thanh toán khác.

### 11.3. Trạng thái xử lý gợi ý

Có thể dùng quy ước đơn giản:

| Trạng thái quản lý | Ý nghĩa | Điều kiện chuyển bước |
|---|---|---|
| Mới phát hiện | Số liệu chỉ ra ngoại lệ, chưa xác minh đủ | Có người nhận và danh sách bằng chứng cần thu thập |
| Đang xác minh | Đang kiểm tra chứng từ hoặc dữ liệu | Có kết luận nguyên nhân hoặc nêu rõ dữ liệu còn thiếu |
| Chờ bên liên quan | Chờ supplier/kho/mua hàng/AP/người duyệt | Ghi bên đang chờ, việc cần trả lời và hạn cụ thể |
| Đã thống nhất hành động | Có phương án nghiệp vụ và quyền phê duyệt phù hợp | Người thực hiện được giao xử lý trong hệ thống |
| Đã xử lý, chờ đối chiếu | Chứng từ/correction đã có nhưng chưa kiểm tra hết | Đối chiếu lại logistics, FI và case liên quan |
| Đã xác nhận xử lý | Bằng chứng đáp ứng tiêu chí đóng case | Ghi chứng từ, ngày xử lý và người xác nhận |

Đây là vòng đời bảng quản lý; không dùng nhãn này để thay thế trạng thái invoice hoặc clearing thật trong SAP. Một case có thể được xác nhận “không phải ngoại lệ trong scope” sau khi kiểm tra, với lý do và chứng cứ lưu lại. Không xóa khỏi lịch sử chỉ vì không còn nằm trong bảng công việc hiện tại.

## 12. Ranh giới với các hành động hạch toán và kết kỳ

### 12.1. Chuẩn bị danh sách không phải phê duyệt sửa chứng từ

Danh sách phải đủ rõ để owner ra quyết định đúng thẩm quyền. Bản thân việc phát hiện chênh không cho phép:

- Tạo GR khi chưa có nhận hàng thực tế hoặc receipt hợp lệ.
- Tạo invoice không có chứng từ và phê duyệt phù hợp.
- Hủy invoice chỉ dựa vào gợi ý duplicate hoặc chênh tổng.
- Đổi PO/reference mà không theo correction process.
- Bù hai PO khác nhau chỉ vì cùng supplier và tổng bằng 0.
- Đặt final delivery/final invoice indicator với kỳ vọng tự xóa mọi số dư.

Các chỉ báo hoàn tất trong PO cần được hiểu theo thiết kế cụ thể; chúng không phải bằng chứng độc lập rằng hàng và invoice đã khớp, cũng không tự là bút toán write-off.

### 12.2. Phân biệt bốn việc thường bị gọi chung là “clear GR/IR”

| Việc | Câu hỏi cần giải quyết | Bằng chứng đầu vào |
|---|---|---|
| Đối chiếu và sửa quy trình nguồn | Hàng/invoice/return/reference có đúng không? | Chứng từ logistics, invoice, PO và xác nhận vận hành |
| Clearing FI của các dòng đủ điều kiện | Những FI open items đã cân theo điều kiện có cần clearing không? | Line items, số dư, grouping và quy tắc clearing đúng loại tài khoản |
| Account maintenance/write-off | Còn chênh không còn kỳ vọng GR/IR tiếp theo và đã được duyệt không? | Kết luận kinh doanh, valuation/account assignment, approval và mô phỏng khi áp dụng |
| Phân tích/regrouping cuối kỳ | Trình bày khoản nhận chưa hóa đơn hoặc invoice chưa nhận tại key date ra sao? | Số dư tại ngày chốt và quy trình kế toán kết kỳ |

Với P05, số thuần bằng 0 sau đảo không bảo đảm mọi FI item đã được clearing. SAP mô tả việc các postings thuộc cùng PO/item không nhất thiết tự động được cleared; phương án và công cụ clearing phụ thuộc thiết kế tài khoản. Không dùng account maintenance để thay việc clearing những dòng đã cân đủ điều kiện. [SAP — GR/IR Clearing Account](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/f47fd1538cdf4608e10000000a174cb4.html)

Với extended open item management, cơ chế và job clearing có yêu cầu riêng. Không đổi cấu hình hoặc chọn một transaction chỉ vì đã từng dùng ở môi trường khác. [SAP — Clearing of Open Items with Extended Open Item Management](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/db556fdbcd354972a00971e4b0fc48be.html)

### 12.3. Khi nào mới xem xét account maintenance

MR11 hoặc tính năng tương ứng không phải bước mặc định để hoàn tất danh sách. SAP mô tả maintenance cho trường hợp chênh quantity mà không còn kỳ vọng goods receipt hoặc invoice receipt tiếp theo. Hạch toán có thể ảnh hưởng stock, price difference hoặc tài khoản account assignment tùy valuation và tình huống. Vì vậy phải xác minh bản chất, quyền và approval trước khi đề xuất. [SAP — Clear GR/IR Clearing Account](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/72256b54f94c8f4ce10000000a4450e5.html)

Ví dụ:

- P01: còn 30 EA đã nhận chưa invoice; nếu supplier vẫn sẽ gửi invoice thì tiếp tục thu thập/xử lý invoice.
- P02: còn 20 EA invoice chưa receipt; cần biết hàng còn tới hay dữ liệu sai.
- P04: return 20 chưa credit; theo dõi credit là đường xử lý có chứng cứ hiện tại.
- P06: invoice đang parked; cần xử lý vướng mắc, không bỏ qua bằng write-off.
- P07A/P07B: sai reference đã xác nhận; correction nguồn giải quyết nguyên nhân.
- Một khoản lâu năm chỉ đủ điều kiện xem xét maintenance khi kết luận không còn GR/IR tiếp theo được chứng minh và được duyệt, không vì một bucket tuổi tự động.

Sau bất kỳ maintenance được phép nào, phải lưu chứng từ, người phê duyệt và ảnh hưởng giá trị. Việc số dư giảm không đủ chứng minh quyết định ban đầu đúng.

### 12.4. Không ghi nhận chi phí trùng vì đọc sai danh sách

Trong giả định goods GR valuated của bài, receipt đã ghi nhận đối ứng vào GR/IR. Không lấy toàn bộ “đã nhận chưa invoice” rồi mặc nhiên hạch toán thêm một accrual chi phí cùng cơ sở. FI phải đánh giá bút toán đã có, bản chất tồn kho/chi phí, chính sách kế toán và việc trình bày kỳ.

Công cụ phân tích GR/IR theo key date phục vụ nhận diện và trình bày các trường hợp tại ngày chốt; các adjustment/regrouping có quy trình và reversal riêng. Chạy chương trình tạo adjustment không phải điều kiện để chuẩn bị danh sách tác nghiệp. [SAP — Analyze GR/IR Clearing Accounts at a Key Date](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/3c4386576d360722e10000000a44147b.html)

## 13. Cập nhật sau ngày chốt mà không sửa lịch sử

Giả sử P06 được posted invoice hợp lệ ngày 02/07/2026 và được đối chiếu đủ:

| Góc nhìn | Cách ghi đúng |
|---|---|
| Snapshot 30/06 | Vẫn là GR surplus 50 EA và 10.000.000 VND; posted IR tại cutoff bằng 0 |
| Thông tin biết được sau cutoff | Invoice posted 02/07, số chứng từ và người đối chiếu |
| Worklist hiện tại sau cập nhật | Case có thể chuyển “đã xác nhận xử lý” nếu đáp ứng tiêu chí |
| Báo cáo diễn biến | Mở tại 30/06, xử lý 02/07; không xóa khỏi thống kê ngoại lệ 30/06 |
| Đối chiếu kỳ sau | Dùng chứng từ tháng 07 theo posting date và snapshot phù hợp |

Sau sự kiện này, riêng trong bộ hàng hóa nếu các case khác không đổi, worklist hiện tại còn signed net −2.000.000 VND và gross absolute 14.000.000 VND. Đây là phép tính diễn biến của bộ ví dụ, không thay cho số +8.000.000 và 24.000.000 của snapshot 30/06.

Nếu P07A/P07B được correction sau ngày chốt, giữ cả liên kết cũ, chứng từ correction và trạng thái tại cutoff. Không thay reference trong bản lưu lịch sử bằng reference mới rồi kết luận “30/06 không có ngoại lệ”.

Nếu phát hiện một posting mang posting date trước hoặc bằng cutoff nhưng được nhập sau lần trích, cần đánh giá lại tính đầy đủ dữ liệu, quyền mở kỳ và quy trình sửa báo cáo. Phát hành phiên bản mới có giải thích ảnh hưởng khi quy trình yêu cầu; không ghi đè v1 âm thầm. Thời điểm nhập hệ thống và posting date là hai trường khác nhau, cần giữ nếu nguồn cho phép.

## 14. Bộ kiểm soát trước khi bàn giao

### 14.1. Kiểm soát đầy đủ và không trùng

| Kiểm soát | Câu hỏi phải trả lời được | Bằng chứng trong bộ ví dụ |
|---|---|---|
| Scope | Mọi công ty/tài khoản/loại item trong phạm vi đã có chưa? | Có manifest phạm vi và lý do phần loại trừ |
| Cutoff | Chỉ dùng trạng thái phù hợp 30/06 hay đã trộn kết quả 02/07? | Posting dates, key-date logic và thời điểm trích |
| Join | Một GR/IR có bị nhân vì quan hệ nhiều–nhiều không? | Khóa nguồn duy nhất; tổng trước/sau khớp |
| Vòng đời | Đã xử lý return/reversal/cancellation đúng chưa? | P04 âm 20; P05 net 0 với lịch sử đầy đủ |
| Trạng thái invoice | Parked có bị tính như posted không? | P06 posted IR 0, parked 50 ghi riêng |
| Reference | Có bù PO sai để che ngoại lệ không? | P07A/P07B giữ hai dòng và link chung |
| Quantity | Có cộng quantity khác SKU/UoM tùy tiện không? | Không có tổng EA toàn bộ bảng |
| Amount | Có trộn AP gross, tax, giá và cước vào goods không? | P03, P08, P09 ở nhóm riêng |
| Currency/sign | Các tổng có cùng currency và quy ước dấu không? | VND; signed theo GR − IR; FI debit/credit riêng |
| FI | Tổng khác sổ đã có giải thích và người xử lý chưa? | Reconciliation theo tài khoản/company/key date |
| Hành động | Mỗi case có owner, bằng chứng, việc tiếp theo và hạn không? | Sáu dòng goods và một dòng cost |
| Phiên bản | Có thể tái lập bản đã bàn giao không? | Snapshot ID; bộ lọc; timestamp; log cập nhật |

### 14.2. Các tổng bắt buộc kiểm tra trong bài thực hành

| Chỉ tiêu | Kết quả đúng |
|---|---:|
| Số dòng main goods exception | 6 |
| Goods GR surplus | 16.000.000 VND |
| Goods IR surplus theo số tuyệt đối | 8.000.000 VND |
| Goods signed net, GR − IR | +8.000.000 VND |
| Goods gross absolute | 24.000.000 VND |
| Cặp P07A/P07B signed net | 0 VND |
| Cặp P07A/P07B gross absolute | 6.000.000 VND |
| Planned delivery cost P08 | +500.000 VND riêng |
| Goods + planned delivery cost net, nếu scope gộp hợp lệ | +8.500.000 VND |
| Goods + planned delivery cost gross absolute | 24.500.000 VND |
| P03 trong main goods gap | 0 VND |
| P05 trong main net gap | 0 VND |
| Thuế P09 trong main goods gap | 0 VND |

Dùng các tổng để bắt lỗi, không dùng chúng thay việc kiểm tra chi tiết. Hai dòng trùng và hai dòng bị thiếu có thể vô tình giữ tổng không đổi. Phải kiểm tra cả tập khóa, số dòng và lineage.

### 14.3. Tiêu chí nhận bàn giao

Danh sách đạt yêu cầu chuẩn bị khi:

1. Phạm vi, ngày chốt, nguồn, tiền tệ, đơn vị và quy ước dấu được nêu rõ.
2. Mỗi ngoại lệ có đường dẫn về chứng từ; các trạng thái posted/parked/blocked/cleared không bị trộn.
3. Sáu dòng goods của ví dụ và nhóm cost riêng được nhận diện đúng; các hàng đợi phụ có lý do.
4. Tổng theo hướng, signed net và gross absolute kiểm tra được; chênh với FI đã được giải thích hoặc giao rõ người điều tra.
5. Tuổi tồn có cơ sở; không bị đặt lại bởi cập nhật hành chính.
6. Có owner chính, hành động cụ thể, hạn và tiêu chí xác nhận xử lý.
7. Bản tại ngày chốt được lưu và có cách theo dõi diễn biến sau đó.
8. Mọi đề xuất posting/correction/maintenance được tách khỏi hành động lập danh sách và đi theo quyền thực tế.

“Đạt yêu cầu chuẩn bị” không có nghĩa tất cả khoản đã được xử lý xong hoặc báo cáo đã được phê duyệt chuyên môn. Các case chưa rõ nguyên nhân vẫn phải được bàn giao minh bạch cùng dữ liệu cần bổ sung.


## 15. Ma trận tình huống để tự kiểm tra cách phân loại

| Tình huống quan sát | Có thể kết luận ngay gì? | Cần kiểm tra gì thêm? | Hướng danh sách |
|---|---|---|---|
| PO 100; GR 0; IR 0 | Chưa có quantity nhận hoặc invoice posted trong dữ liệu | GR có được kỳ vọng, hàng đã giao chưa, scope có đầy đủ không | Theo dõi giao hàng; không gọi là đã nhận chưa invoice |
| GR 80; IR 50 | Quantity GR surplus 30 theo dữ liệu chuẩn hóa | Receipt/reference, giá trị GR/IR, invoice chưa posted hoặc chưa nhận | Main goods exception |
| GR 40; IR 60 | Quantity IR surplus 20 | Thiết kế cho phép invoice trước GR? Hàng thực nhận? Sai reference? | Main goods exception, nguyên nhân chưa mặc định |
| GR 100; IR 100; giá khác | Quantity khớp | GR/IR actual lines, price variance, currency, valuation | Có thể là price queue hoặc value issue; không suy từ quantity |
| GR 50; invoice parked 50 | Chưa có posted IR từ bản parked | Approval, data issue, posting status | GR surplus; parked là bằng chứng tiến trình |
| GR 50; invoice posted 50 và payment blocked | Invoice đã hạch toán | GR/IR có thực sự khớp? Block reason? AP payment | Không coi là thiếu invoice chỉ vì blocked |
| GR 100; IR 100; return 20; chưa credit | Net receipt 80, IR 100 | Return hợp lệ, credit thỏa thuận, accounting | IR surplus do return, chờ credit/correction phù hợp |
| GR 40; IR 40; cả hai đảo đủ | Net quantity 0 | FI clearing và dữ liệu đảo đầy đủ | Không main net gap; có thể technical queue |
| Hai PO cùng supplier lệch +3 và −3 triệu | Net supplier có thể 0 | Reference đúng từng PO/item chưa? | Giữ hai case, không bù để đóng |
| Goods khớp; carrier chưa invoice | Goods gap không tự phát sinh | Planned cost, carrier, clearing account | Cost queue riêng |
| AP gross lớn hơn goods bằng thuế | Tổng AP có thành phần ngoài goods | Tax và base amount thực | Không tạo goods gap do so sai cơ sở |
| Số dư ít nhưng tồn rất lâu | Cần xem tuổi và lịch sử | Còn kỳ vọng GR/IR? Approval? Bản chất? | Ưu tiên xác minh theo policy; không tự write-off |

Ma trận là công cụ suy luận, không thay việc xem chứng từ. Cùng biểu hiện IR surplus có thể do hàng đang tới, receipt chưa post, return chưa credit hoặc invoice sai PO. Hành động chỉ được chốt sau khi xác minh nguyên nhân tương ứng.

## 16. Bài tập thực hành

Không cần quyền posting để hoàn thành bài. Có thể dùng các bảng trong bài làm dữ liệu giả lập, lập worklist và hồ sơ đối chiếu. Nếu thực hành trong SAP, chỉ dùng môi trường học được cấp quyền và chức năng hiển thị phù hợp; các hành động nghiệp vụ thật đi theo phạm vi được giao.

### Bài 1 — Phạm vi của một danh sách

Người quản lý yêu cầu “lấy hết PO chưa xong tại 30/06”. Hãy viết ít nhất tám thông tin cần làm rõ hoặc ghi vào manifest trước khi trích. Chỉ ra vì sao “PO chưa xong” chưa đủ làm định nghĩa GR/IR exception.

### Bài 2 — Hai loại thiếu trong P01

Từ PO 100 EA, GR 80 EA và posted IR 50 EA ở cùng giá 100.000 VND/EA:

1. Tính lượng PO chưa nhận.
2. Tính lượng đã nhận chưa invoice.
3. Tính giá trị mỗi phần theo giả định.
4. Chọn phần đưa vào main GR/IR worklist.

### Bài 3 — Hướng đối chiếu và hướng FI

Tính P02 với IR 60 EA, GR 40 EA, đơn giá 150.000 VND. Ghi chênh theo GR − IR và hướng debit/credit FI trong giả định. Viết hai nguyên nhân khả dĩ mà chưa đổ lỗi supplier.

### Bài 4 — Quantity khớp nhưng giá khác

P03 có 100 EA GR ở cơ sở 80.000 VND và invoice 100 EA ở 85.000 VND. Trong giả định standard price của bài, invoice ghi Nợ GR/IR 8.000.000, Nợ price difference 500.000, Có AP 8.500.000 VND.

Hãy xác định quantity gap, GR/IR balance và hàng đợi cho 500.000 VND. Có thể suy ra cách phân bổ bút toán này áp dụng cho mọi material và price control không?

### Bài 5 — Return sau invoice

P04 đã GR và IR 100 EA, sau đó return 20 EA nhưng chưa credit. Tính chênh quantity và amount. Người lập đề xuất thêm GR 20 EA để bảng về 0. Nêu quyết định và bằng chứng cần bàn giao.

### Bài 6 — Đảo đủ hai phía

P05 có GR/IR 40 EA rồi GR reversal và invoice cancellation đủ 40 EA. Có cần giữ lịch sử chứng từ không? Có thể kết luận FI đã cleared chỉ vì net 0 không? Đưa case vào đâu?

### Bài 7 — Parked và payment block

So sánh hai trường hợp:

- A: GR 50 EA, invoice 50 EA parked chưa post.
- B: GR 50 EA, invoice 50 EA đã post, payment blocked; giả sử goods amount khớp.

Trường hợp nào là GR surplus theo posted IR? Cần giữ thông tin nào riêng?

### Bài 8 — Sai PO nhưng tổng supplier bằng 0

P07A có GR 30 chưa IR; P07B có IR 30 chưa GR. Cả hai cùng giá và supplier; đã xác minh invoice của P07B thuộc P07A.

Hãy nêu số dòng case, signed net, gross absolute và hướng hành động. Vì sao ghép hai dòng thành “resolved” là sai?

### Bài 9 — Cước và thuế

P08 goods đã khớp, planned delivery cost còn 500.000 VND. P09 goods đã khớp, AP gross 11.000.000 gồm goods 10.000.000 và tax giả định 1.000.000.

Xác định khoản nào thuộc cost queue, khoản nào không phải goods GR/IR gap và tổng goods exception tăng thêm bao nhiêu.

### Bài 10 — Tổng hợp đủ sáu case

Từ P01, P02, P04, P06, P07A, P07B, tính GR surplus, IR surplus tuyệt đối, signed net và gross absolute. Giải thích vì sao không cộng EA của toàn bộ sáu dòng.

### Bài 11 — Ngày trích sau ngày chốt

Ngày chốt 30/06, trích ngày 02/07. P06 posted invoice hợp lệ ngày 02/07. Hãy ghi cách trình bày trong snapshot 30/06 và worklist hiện tại. Tính signed net và gross absolute hàng hóa hiện tại nếu chỉ P06 được xử lý.

### Bài 12 — Tuổi tồn

Theo quy ước ngày lịch của bài, tính tuổi P01, P04 và P06 tại 30/06. Invoice một phần ngày 20/06, ghi chú ngày 28/06 hoặc invoice parked ngày 29/06 có làm đặt lại tuổi receipt P01/P06 không?

### Bài 13 — Phép join làm nhân số

Một PO/item có GR lần 1 là 20 EA, GR lần 2 là 30 EA và hai invoice 10 EA, 25 EA. Không có reversal hoặc credit. Một raw join theo PO/item tạo bốn dòng.

1. GR net và IR net thật là bao nhiêu?
2. Nếu cộng raw join, GR và IR sẽ bị tính thành bao nhiêu?
3. Chênh đúng là bao nhiêu?
4. Nêu cách chuẩn bị dữ liệu tránh lỗi.

### Bài 14 — Chuẩn hóa UoM

PO/GR dùng EA; invoice hiển thị 3 thùng. Master data hoặc chứng từ được xác minh cho biết 1 thùng = 10 EA trong trường hợp này. GR net là 40 EA. Tính IR theo EA và gap. Nếu chưa xác minh được conversion, có được tự dùng hệ số 10 vì thường thấy không?

### Bài 15 — Value-only adjustment

Một item có GR net 20 EA và posted invoice net 20 EA. Sau đó có subsequent debit 200.000 VND không thay đổi quantity. Người lập tăng IR quantity lên 22 EA bằng cách chia 200.000 cho giá 100.000.

Chỉ ra lỗi. Cần lưu khoản 200.000 ở đâu và cần gì để xác định ảnh hưởng GR/IR?

### Bài 16 — Đề xuất write-off theo tuổi

Một case tồn 120 ngày, owner chưa xác minh supplier có gửi invoice nữa không. Người lập muốn dùng MR11 ngay vì “đã quá 90 ngày”.

Hãy nêu thông tin còn thiếu, bước tiếp theo và vì sao không thể lấy tuổi làm approval. Nếu còn invoice đang tới, hướng xử lý phù hợp là gì?

### Bài 17 — Từ điển bàn giao

Viết một bản ghi tối thiểu cho P04: ID, cutoff, số lượng/giá trị, ngày gốc, chứng cứ, nguyên nhân, owner, hành động, hạn và tiêu chí xác nhận xử lý. Không dùng hành động “làm sạch số dư” chung chung.

### Bài 18 — Giới hạn công cụ

Một người xuất F3302 hôm nay rồi đổi tiêu đề thành “Open tại 30/06”; người khác dùng F2218 nhưng môi trường có extended open item management và không thấy một số GR/IR items.

Nêu cách kiểm chứng cho từng trường hợp. Có được kết luận lịch sử không có ngoại lệ hoặc không có số dư chỉ từ hai quan sát này không?

### Bài 19 — Ưu tiên không che sai lệch

Hai case cùng supplier: A +100 triệu, B −99 triệu. Net chỉ +1 triệu. Cả hai chưa xác minh.

Tính gross absolute và đề xuất ít nhất ba tiêu chí ưu tiên. Nếu supplier gửi một email nói “số dư đúng”, đã đủ đóng từng case chưa?

### Bài 20 — Sản phẩm bàn giao hoàn chỉnh

Dùng toàn bộ P01–P09, lập:

1. Manifest phạm vi và quy ước.
2. Sáu dòng main goods exception.
3. Cost queue và các hàng đợi phụ.
4. Các tổng kiểm soát.
5. Owner, hành động, hạn và evidence ID cho từng case chính.
6. Cách lưu snapshot và theo dõi cập nhật sau ngày chốt.

Tự kiểm tra bằng tiêu chí mục 14.3. Chỉ ra ít nhất ba giới hạn nếu dùng dữ liệu giả lập thay vì nguồn SAP thực.

## 17. Gợi ý đáp án

### Đáp án 1

Có thể ghi: hệ thống/client/release; company/ledger; plant/purchasing organization; supplier/material/item category; tài khoản và transaction keys trong scope; ngày chốt và ngày trích; posting date/key-date logic; loại tiền và amount type; UoM/price unit; trạng thái invoice; GR valuated và GR-based IV; phạm vi cost; loại quy trình loại trừ; nguồn và quyền truy cập.

“PO chưa xong” có thể là chưa giao đủ nhưng chưa GR, chưa invoice, delivery status hoặc một điều kiện đóng PO. GR/IR exception cần định nghĩa receipt/invoice và cơ sở quantity/value cụ thể. PO còn 20 EA chưa nhận không phải 20 EA đã nhận chưa invoice.

### Đáp án 2

Chưa nhận: 100 − 80 = 20 EA, tương đương 2.000.000 VND theo giá PO. Đã nhận chưa invoice: 80 − 50 = 30 EA, tương đương 3.000.000 VND. Main GR/IR worklist nhận phần +30 EA/+3 triệu. Phần +20 EA chưa nhận được theo dõi giao hàng riêng.

### Đáp án 3

GR − IR = 40 − 60 = −20 EA; amount −3.000.000 VND. Theo giả định, FI GR/IR có số dư Nợ 3.000.000 VND. Có thể hàng còn đang tới hoặc thực nhận chưa được post; cũng có thể sai invoice/reference. Cần bằng chứng để phân biệt. Kiểm tra GR-based IV và thiết kế trước khi coi invoice trước receipt là được phép.

### Đáp án 4

Quantity gap 0 EA. GR/IR receipt Có 8 triệu được invoice Nợ 8 triệu đối ứng, balance 0 theo giả định. 500.000 VND là price variance trong hàng đợi giá, không phải main goods GR/IR gap. Không khái quát bút toán cho mọi material: valuation, price control, stock coverage, account assignment và cấu hình có thể làm phân bổ giá trị khác.

### Đáp án 5

GR net 80 EA; IR net 100 EA; chênh −20 EA/−2.000.000 VND theo GR − IR. Không tạo GR nếu không có receipt hợp lệ. Bàn giao return document, receipt/invoice gốc, xác nhận trả hàng và thỏa thuận credit; mua hàng/AP theo dõi credit hoặc correction phù hợp.

### Đáp án 6

Giữ đủ bốn nhóm chứng từ gốc/đảo và tham chiếu. GR net 0, IR net 0, main balance 0. Net 0 chưa chứng minh clearing status. Nếu FI còn open lines cần xử lý theo điều kiện, đưa technical clearing queue; không tự dùng maintenance.

### Đáp án 7

A có posted IR 0 nên GR surplus 50 EA; invoice parked là chứng cứ chờ xử lý, không phải posted IR. B đã có posted IR 50, goods giả định khớp nên không là missing-invoice case; payment block được theo dõi riêng cùng block reason và owner. Không xóa thông tin block, cũng không trừ invoice đã post khỏi IR chỉ vì block.

### Đáp án 8

Hai case, mỗi case 3.000.000 VND theo trị tuyệt đối. Signed net 0; gross absolute 6.000.000 VND. Giữ link P07A/P07B và correction theo chứng từ, quyền và approval thực tế. Netting supplier không sửa sai PO/reference và có thể che sai theo dõi, receipt matching hoặc thanh toán.

### Đáp án 9

500.000 VND của P08 thuộc planned delivery cost queue khi scope và dữ liệu xác nhận. 1.000.000 VND tax P09 không là goods gap. Main goods exception tăng thêm 0 VND bởi hai tình huống này. Nếu tổng gồm goods + cost thì thêm 500.000 VND, giữ cost subtotal riêng.

### Đáp án 10

GR surplus: P01 3 + P06 10 + P07A 3 = 16 triệu. IR surplus tuyệt đối: P02 3 + P04 2 + P07B 3 = 8 triệu. Signed net = 16 − 8 = +8 triệu; gross absolute = 16 + 8 = 24 triệu VND. Các EA thuộc SKU/PO khác nhau không có ý nghĩa cộng thành một lượng hàng chung; tổng lượng chỉ được dùng trong nhóm đồng nhất đã định nghĩa.

### Đáp án 11

Snapshot 30/06 vẫn giữ P06 +50 EA/+10 triệu vì chưa posted IR tại cutoff. Ghi resolution 02/07 với số chứng từ và xác nhận, chuyển trạng thái worklist hiện tại theo tiêu chí. Nếu chỉ P06 được xử lý, signed net hiện tại = 8 − 10 = −2 triệu; gross absolute = 24 − 10 = 14 triệu. Không sửa tổng snapshot cũ thành số hiện tại.

### Đáp án 12

P01: 20 ngày từ GR 10/06. P04: 6 ngày từ return 24/06 tạo ngoại lệ hiện tại, giữ lịch sử receipt 08/06. P06: 5 ngày từ GR 25/06. Invoice một phần, ghi chú hoặc parked không đặt lại tuổi phần receipt còn mở. Với nhiều receipt, cần xác định ngày nguồn của phần mở theo tham chiếu/quy tắc được chấp thuận.

### Đáp án 13

GR net thật 20 + 30 = 50 EA; IR net thật 10 + 25 = 35 EA; gap +15 EA. Raw join bốn dòng lặp mỗi GR hai lần và mỗi IR hai lần: GR sai 100 EA, IR sai 70 EA, gap sai +30 EA.

Tổng hợp hai nguồn riêng theo đúng khóa/cấp; sau đó ghép tổng hoặc dùng match chi tiết có tham chiếu hợp lệ. Giữ chi tiết và kiểm tra count/tổng trước-sau. Không chỉ sửa tổng cuối bằng cách chia hai vì số lần lặp không luôn đồng đều ở các item khác.

### Đáp án 14

IR chuẩn hóa = 3 × 10 = 30 EA; gap = 40 − 30 = +10 EA. Giữ original 3 thùng và conversion đã xác minh. Nếu conversion chưa rõ, không tự dùng hệ số 10; đánh dấu data issue và giao owner bổ sung master/chứng từ. Trường hợp price unit cũng cần chuẩn hóa giá trị độc lập.

### Đáp án 15

Value-only debit không tạo thêm 2 EA invoice. Quantity vẫn GR 20, IR 20, gap 0. Lưu 200.000 VND như subsequent debit/value component với chứng từ và phân bổ accounting thật. Xem FI lines, valuation và cách hệ thống hạch toán để xác định ảnh hưởng GR/IR, stock, price difference hoặc account assignment; không suy chỉ từ phép chia theo giá.

### Đáp án 16

Thiếu bằng chứng về GR/IR còn kỳ vọng, lý do khoản còn mở, xác nhận supplier/bộ phận nghiệp vụ, nguồn chênh, valuation/account assignment, phương án và approval. Giao owner xác minh và thu thập chứng từ. Tuổi 120 ngày là tín hiệu ưu tiên, không là thẩm quyền posting. Nếu invoice vẫn đang tới, theo dõi nhận/xử lý invoice và lịch kỳ vọng, không mặc định maintenance.

### Đáp án 17

Một bản ghi hợp lý:

| Trường | Gợi ý |
|---|---|
| ID | CL10-PO-L04-00010-GOODS |
| Cutoff | 30/06/2026; snapshot v1 |
| Lượng và giá trị | GR net 80; IR net 100; gap −20 EA/−2.000.000 VND |
| Ngày gốc | Return 24/06; tuổi 6 ngày theo quy ước |
| Chứng cứ | PO history; GR/IR gốc; return document; xác nhận trả và thỏa thuận credit |
| Nguyên nhân | Return sau invoice, chưa credit; độ tin cậy theo bằng chứng thực |
| Owner | Mua hàng phụ trách; AP và kho hỗ trợ |
| Hành động | Xác minh/đôn đốc credit theo return, kiểm tra reference và amount khi có chứng từ |
| Hạn | Ngày cụ thể đã thống nhất, ví dụ 03/07 |
| Xác nhận xử lý | Credit/correction hợp lệ đã đối chiếu quantity, value và FI; ghi resolution date, không viết lại cutoff |

Owner hoặc hạn khác có thể phù hợp nếu phản ánh phân công thực tế. Không chấp nhận “kho nhận bù” khi không có receipt.

### Đáp án 18

Với F3302, kiểm tra tài liệu đúng release, phạm vi current/historical và bộ lọc; dùng nguồn có khả năng tái lập key date hoặc snapshot đã lưu. Với F2218, kiểm tra loại open item management và giới hạn app; chọn report/app tương ứng rồi đối chiếu G/L và chứng từ nguồn.

Không kết luận lịch sử không có ngoại lệ hoặc không có số dư chỉ từ báo cáo hiện tại hay công cụ không hiển thị loại item đang dùng. Ghi giới hạn dữ liệu vào bàn giao cho đến khi đã xác minh.

### Đáp án 19

Gross absolute = 100 + 99 = 199 triệu, trong khi signed net +1 triệu. Ưu tiên theo giá trị từng case, tuổi, kỳ đóng sổ, supplier/vật tư quan trọng, trạng thái tranh chấp, chất lượng evidence và khả năng sai reference. Email “số dư đúng” chưa đủ chứng minh từng PO/item, receipt, invoice và FI khớp; cần chi tiết đối chiếu cùng phạm vi/ngày chốt.

### Đáp án 20

Kết quả phải có sáu goods cases, goods +16/−8 triệu, net +8 triệu, gross absolute 24 triệu; P08 cost riêng +500.000; P03 price variance, P05 technical review, P09 tax/AP control và phần PO chưa nhận của P01 riêng. Nếu gộp goods + cost hợp lệ: net +8,5 triệu, gross absolute 24,5 triệu.

Mỗi main case cần ID, nguồn, cutoff, amount/UoM, root cause confidence, owner, hành động, hạn và tiêu chí xác nhận. Giữ snapshot v1 và log sự kiện sau cutoff. Không có đáp án duy nhất cho tên owner, SLA hoặc bucket tuổi, miễn là được định nghĩa và phù hợp tổ chức.

Các giới hạn của dữ liệu giả lập gồm: chưa chứng minh tài khoản/chart of accounts thực; chưa xác minh indicator và quyền ứng dụng; không có accounting document IDs thật; chưa kiểm tra giao nhận vật lý hoặc xác nhận supplier; không bao phủ FX, rounding, dịch vụ và mọi loại chi phí. Bài tập đúng phép tính chưa thay thế kiểm chứng trong hệ thống.

## 18. Tài liệu SAP tham khảo và cách sử dụng

Các liên kết dưới đây giải thích chức năng và giới hạn kỹ thuật; tên app, khả năng truy cập và chi tiết xử lý phải được đối chiếu với release và cấu hình nơi thực hành.

| Tài liệu | Nội dung dùng trong bài |
|---|---|
| [Monitor GR/IR Account Reconciliation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/8700d78b2faf49f6aff17857bd674f27.html) | Tổng quan theo PO item và FI items, drill-down phục vụ đối chiếu |
| [Reconcile GR/IR Accounts](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/latest/en-US/17f3a45189524e78b4a80bf51ff2b741.html) | Worklist chênh quantity/value, phạm vi và giới hạn của app |
| [Business Background](https://help.sap.com/docs/sap_s4hana_cloud_pe/651d8af3ea974ad1a4d74449122c620e/14bfe1818e1b4fec9f3e873599e2b754.html) | Phối hợp kế toán, mua hàng, kho và supplier để xác minh sai lệch |
| [GR-Based Invoice Verification](https://help.sap.com/docs/SUPPORT_CONTENT/erpscm/3362168403.html) | Ý nghĩa reference từng goods receipt và phạm vi cần phân biệt với delivery costs |
| [Purchase Order Structure](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/706fb6531de6b64ce10000000a174cb4.html?version=6.18.latest) | PO-based, GR-based, service entry và phân biệt các thành phần hóa đơn |
| [Invoices for Purchase Orders](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/be5eb6531de6b64ce10000000a174cb4.html) | Quan hệ invoice, receipt và các trường hợp chênh giá theo thiết kế |
| [Supplier Invoice Apps by Basic Operations](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/61dbea8a65014f779f97e5da07284ad0.html) | Phân biệt thao tác invoice như park, post và các công cụ liên quan |
| [Clear GR/IR Clearing Account](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/72256b54f94c8f4ce10000000a4450e5.html) | Điều kiện xem xét maintenance khi không còn GR/IR tiếp theo, ảnh hưởng accounting |
| [GR/IR Clearing Account](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/f47fd1538cdf4608e10000000a174cb4.html) | Phân biệt số dư với clearing FI và cách xử lý theo thiết kế |
| [Analyze GR/IR Clearing Accounts at a Key Date](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/3c4386576d360722e10000000a44147b.html) | Phân tích tại ngày chốt và mục đích điều chỉnh/trình bày cuối kỳ |
| [Display Line Item Entry](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/ba77e6d5618047c9a306a33441267874.html) | Bộ lọc key date và giới hạn đối với extended open item management |
| [Clearing of Open Items with Extended Open Item Management](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/db556fdbcd354972a00971e4b0fc48be.html) | Cơ chế clearing riêng khi extended open item management đã được triển khai |
| [Invoicing Plan](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/f680b65334e6b54ce10000000a174cb4.html) | Một số thiết kế mua không kỳ vọng goods receipt theo luồng thông thường |

Khi áp dụng, ghi tài liệu/release đã đối chiếu cùng biến thể báo cáo thực tế. Các ngưỡng ưu tiên, ngày hạn, cấu trúc Case ID và trạng thái quản lý trong bài là quy ước đào tạo, cần thay bằng quy định của đơn vị trước khi dùng vận hành.
