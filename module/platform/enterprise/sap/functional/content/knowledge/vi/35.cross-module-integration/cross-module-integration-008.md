# Theo dõi đối tượng tổ chức, tiền tệ và ngày ghi sổ xuyên chuỗi chứng từ

## 1. Bài toán tích hợp liên phân hệ

Một giao dịch kinh doanh trong SAP thường tạo ra **nhiều chứng từ có chức năng khác nhau**, không phải một chứng từ duy nhất đi xuyên suốt toàn bộ quy trình. Chẳng hạn, đơn mua hàng dẫn tới nhận hàng, hóa đơn nhà cung cấp và thanh toán; đơn bán dẫn tới giao hàng, xuất kho, hóa đơn khách hàng và thu tiền. Các chứng từ có thể thuộc những phân hệ khác nhau: **MM, SD, PP, FI và CO**.

Khi đối chiếu, ba nhóm dữ liệu phải được kiểm tra đồng thời:

1. **Đối tượng tổ chức:** giao dịch thuộc company code, plant, storage location, purchasing organization, sales organization, controlling area, cost center, profit center hoặc đối tượng hạch toán nào?
2. **Tiền tệ và giá trị:** số tiền thể hiện bằng transaction/document currency, local/company code currency, group currency hoặc đồng tiền khác? Hệ thống dùng tỷ giá và ngày quy đổi nào?
3. **Các mốc ngày:** document date, posting date, entry date, ngày xuất/nhập hàng, ngày hóa đơn, ngày quy đổi tỷ giá, fiscal period và ngày thanh toán có khác nhau không?

Nếu chỉ so tổng số tiền hoặc chỉ nhìn một ngày trên màn hình, người kiểm tra có thể kết luận nhầm rằng chứng từ sai, thất lạc hoặc ghi sổ trùng. Mục tiêu của bài thuộc chương **Tích hợp liên phân hệ** của **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.

Sau bài học, người học có thể:

- Vẽ lại **document flow** và nhận diện khóa liên kết chứng từ giữa MM/SD/PP với FI/CO.
- Giải thích vì sao cùng một giao dịch có nhiều company/plant/SLoc hoặc nhiều đối tượng CO, và khi nào điều này cần kiểm tra.
- Đối chiếu tiền giao dịch với tiền nội tệ theo **tỷ giá, đồng tiền và ngày quy đổi** phù hợp.
- Tách **document date, posting date, entry date, valuation/translation date và kỳ kế toán** để phân tích chênh lệch cắt kỳ.
- Tạo một bảng truy vết, chỉ rõ sai lệch đến từ **tổ chức, đơn vị tiền, ngày, cấu hình xác định tài khoản hay trạng thái nghiệp vụ**.

> Các số chứng từ, mã tổ chức, ngày và tỷ giá trong bài là **dữ liệu minh họa để học cách kiểm chứng**, không mô tả một hệ thống doanh nghiệp cụ thể. Kết quả bút toán thực tế phụ thuộc phiên bản SAP, cấu hình, loại tài liệu, định giá và chính sách kế toán.

## 2. Mô hình nhìn xuyên chuỗi chứng từ

Một số mối nối thường gặp trong quy trình:

~~~mermaid
flowchart LR
    A[Đơn mua hàng MM] --> B[Nhận hàng và chứng từ vật tư MM]
    B --> C[Bút toán FI/GR-IR nếu có]
    A --> D[Hóa đơn nhà cung cấp MM-IV]
    B --> D
    D --> E[Công nợ FI-AP]
    E --> F[Thanh toán FI]
    G[Đơn bán SD] --> H[Giao hàng SD]
    H --> I[Goods issue MM và FI/CO]
    H --> J[Billing SD]
    J --> K[Công nợ FI-AR và doanh thu]
    K --> L[Thu tiền FI]
~~~

Sơ đồ là một dạng luồng phổ biến. Không phải mọi bước đều phát sinh **chứng từ kế toán**: ví dụ tạo PO hoặc sales order thông thường chỉ ghi nhận cam kết/nghiệp vụ thương mại; bút toán FI thường xuất hiện ở các bước chuyển động hàng hoặc lập hóa đơn có liên quan đến định giá. Một số doanh nghiệp có thêm đơn dịch vụ, hàng ký gửi, down payment, intercompany, advanced shipping, EWM hoặc các quy trình đặc biệt.

Khi truy vết, cần phân biệt:

| Loại dữ liệu | Ý nghĩa và ví dụ | Điều không nên nhầm |
|---|---|---|
| **Chứng từ nguồn** | PO, sales order, production order, delivery, billing document | Không phải lúc nào cũng có cùng số với chứng từ FI |
| **Chứng từ vật tư** | Goods receipt, goods issue, transfer posting, reversal | Một giao dịch có thể tạo nhiều item, có thể kèm bút toán kế toán |
| **Chứng từ kế toán FI** | Header và dòng hạch toán, company code, fiscal year, ledger/currency | Số chứng từ phải xét **company code + fiscal year** hoặc khóa chứng từ đầy đủ; số đơn lẻ không đủ |
| **Dòng CO hoặc Universal Journal** | Chi phí/đối tượng nhận chi phí, profit center, cost center, order, ledger/currency | Không phải mọi đối tượng CO đều có ở mọi dòng; xem account assignment và loại nghiệp vụ |
| **Liên kết nguồn** | Reference document, item, document flow, accounting document của material/billing | Không nối tùy tiện chỉ bằng lượng, ngày hoặc số tiền giống nhau |

Trong SAP S/4HANA, **Universal Journal (ACDOCA)** tập hợp nhiều thông tin FI/CO theo mô hình mới, nhưng muốn truy vết nghiệp vụ vẫn cần đối chiếu header, tham chiếu chứng từ nguồn, line item và các báo cáo ứng dụng. Với hệ thống ECC, mô hình dữ liệu kế toán có những khác biệt; tránh giả định một bảng dữ liệu hoạt động giống hệt trên mọi release.

## 3. Đối tượng tổ chức: phân biệt phạm vi pháp lý, vận hành và quản trị

### 3.1. Các đối tượng thường gặp

| Đối tượng | Vai trò chính | Xuất hiện ở đâu trong chuỗi? | Câu hỏi kiểm chứng |
|---|---|---|---|
| **Company code** | Đơn vị lập báo cáo tài chính theo pháp nhân/đơn vị kế toán | FI postings, company code của plant hoặc sales organization, công nợ | Bút toán thuộc đúng đơn vị pháp lý chưa? |
| **Plant** | Nhà máy/địa điểm kinh doanh phục vụ vật tư, MRP, logistics | PO item, material document, sản xuất, shipping plant | Plant này được gán company code nào? |
| **Storage location (SLoc)** | Phân đoạn tồn kho trong plant | Goods receipt, goods issue, stock transfer | Hàng đang ghi tồn/tiêu hao tại SLoc nào? |
| **Purchasing organization** | Tổ chức mua hàng và điều kiện giao dịch mua | PO, nguồn cung, purchasing info record | POrg mua cho plant/company code nào, theo cấu hình? |
| **Purchasing group** | Nhóm/người phụ trách mua hàng | PO và hồ sơ mua | Không coi purchasing group là company code hay cost center |
| **Sales organization** | Đơn vị quản trị bán hàng, được gán company code trong cấu hình chuẩn | Sales area, sales order, billing | Company code của giao dịch bán đã được xác định đúng chưa? |
| **Distribution channel, division** | Kênh và dòng ngành trong **sales area** | Sales order, pricing/master data bán hàng | Đúng sales area và điều kiện giá chưa? |
| **Controlling area** | Phạm vi CO phục vụ kế toán quản trị | Cost center, internal order, phân bổ, production order | Đối tượng CO thuộc controlling area tương ứng không? |
| **Cost center / internal order / WBS** | Đối tượng nhận hoặc theo dõi chi phí | PO có account assignment, GI tiêu hao, hoạt động nội bộ | Chi phí phải ghi cho đối tượng nào? |
| **Profit center / segment** | Phân tích kết quả theo đơn vị lợi nhuận/phân khúc | Material, FI/CO line, doanh thu, COGS, tùy phân bổ | Các dòng liên quan có cùng/khác profit center vì lý do gì? |
| **Valuation area** | Cấp định giá hàng tồn tùy cấu hình (thường plant hoặc company code) | MM material valuation, GI/GR và tài khoản tồn | Quy tắc giá đang ở cấp định giá nào? |

Quan hệ không luôn một-một. **Một plant thuộc một company code** trong cấu trúc tổ chức chuẩn; **company code có thể có nhiều plant**. Một purchasing organization có thể phục vụ nhiều plant hoặc phạm vi công ty theo mô hình được gán. Một warehouse có thể phục vụ nhiều SLoc. **Cost center, profit center và company code là các chiều khác nhau**: profit center giúp phân tích quản trị, không tự biến thành một pháp nhân riêng.

### 3.2. Trường ở header khác trường ở item

Một tài liệu có thể có tổ chức ở header và tổ chức khác ở từng dòng:

- **PO header** có purchasing organization, purchasing group, supplier, document currency; **PO item** có plant, storage location, material, account assignment và giá/đơn vị.
- **Sales order header** thể hiện sales area và customer; **item** có thể có delivering plant, điều kiện giá, số lượng và profit center xác định từ các dữ liệu liên quan.
- **Material document** có header (ngày, tham chiếu) và nhiều item (material, plant, SLoc, movement type, batch, order).
- **FI document** có company code, currency và kỳ ghi sổ; từng line có G/L account, số tiền, profit center, cost center, assignment, tax code, business partner hoặc đối tượng khác nếu áp dụng.

Vì vậy, câu hỏi “giao dịch này thuộc plant nào?” có thể cần trả lời **theo item**, còn câu hỏi “bút toán FI này thuộc company code nào?” phải kiểm ngay trên chứng từ kế toán phát sinh. Không suy ngược company code chỉ từ một mã SLoc hoặc purchasing group.

### 3.3. Ba kiểu thay đổi tổ chức cần đặc biệt chú ý

**Chuyển tồn giữa SLoc cùng plant:** lượng theo từng SLoc đổi, nhưng plant/company code và tổng lượng plant có thể không đổi. Tác động FI tùy định giá và loại posting.

**Chuyển hàng giữa plant cùng company code:** có thể thay đổi plant/valuation area và chứng từ liên quan; không mặc nhiên tạo giao dịch mua bán nội bộ giữa hai công ty.

**Chuyển hàng giữa plant thuộc hai company code:** có thể phát sinh quy trình liên công ty với thêm đối tượng kế toán, mua bán hoặc thanh toán nội bộ tùy kịch bản. Cần đối chiếu **cả hai company code**, không chỉ movement hàng hóa ở kho gửi.

## 4. Tiền tệ: một chứng từ có thể có nhiều trị giá hợp lệ

### 4.1. Tên đồng tiền và ý nghĩa

| Khái niệm | Nội dung | Ví dụ |
|---|---|---|
| **Document/transaction currency** | Đồng tiền sử dụng cho số tiền giao dịch với đối tác hoặc trong chứng từ nguồn | PO và hóa đơn nhà cung cấp: USD |
| **Company code currency / local currency** | Đồng tiền sổ cái của company code | Company code 1000: VND |
| **Group currency** | Đồng tiền phục vụ tổng hợp/báo cáo tập đoàn, nếu cấu hình | USD hoặc EUR tùy tập đoàn |
| **Các currency type/parallel currency khác** | Tiền chức năng, tiền định giá, đồng tiền bổ sung theo ledger/cấu hình | Phụ thuộc hệ thống |
| **Exchange-rate type** | Loại tỷ giá dùng cho quy đổi theo quy tắc của nghiệp vụ | Ví dụ tỷ giá M hoặc loại khác được cấu hình |
| **Translation date / exchange-rate date** | Ngày được dùng để xác định tỷ giá | Không nhất thiết luôn bằng document date hoặc posting date |

Khái niệm “local currency”, “group currency”, currency type và cách hiển thị của các trường phụ thuộc ECC/S/4HANA, ledger và thiết lập song song tiền tệ. **Không cộng hai cột USD và VND với nhau**, cũng không so hai số tiền chỉ vì chúng xuất hiện trên cùng màn hình.

Với tỷ giá theo quy ước **1 USD = 25.000 VND**:

\[
\text{Giá trị VND}=\text{Giá trị USD}\times25.000
\]

Nhưng SAP có thể lưu tỷ giá theo hướng quy đổi ngược, sử dụng hệ số tỷ giá hoặc quy tắc làm tròn; cần kiểm **cặp tiền, chiều quy đổi, quotation và exchange-rate type** trước khi nhân/chia.

### 4.2. Các bước chọn tỷ giá

Khi thấy chênh lệch giá trị, hỏi theo thứ tự:

1. Hai chứng từ có **cùng document currency** hay không? Ví dụ hóa đơn USD so với thanh toán VND.
2. Cột đang xem là **transaction amount**, **local amount**, **group amount** hay một currency type khác?
3. **Ngày quy đổi tỷ giá** dùng là ngày nào? Có trường translation date riêng hoặc ngày giá/điều kiện nào chi phối nghiệp vụ?
4. **Exchange-rate type** nào được áp dụng; có tỷ giá nhập tay, tỷ giá cố định trong PO hay tỷ giá điều chỉnh?
5. Có **chênh lệch giá/định giá**, thuế, chiết khấu, freight, phụ phí, rounding hoặc phân bổ khác không?
6. Đã xảy ra **clearing, đánh giá lại công nợ ngoại tệ, realized/unrealized exchange difference** chưa?

Một chênh lệch VND giữa goods receipt và invoice không tự chứng minh lỗi. Chúng có thể được ghi tại **hai ngày và tỷ giá khác nhau**. Ngược lại, nếu có chênh lệch ngay trong cùng một chứng từ và currency type, cần kiểm quy tắc định giá, số lượng và khả năng thay đổi tỷ giá/giá.

### 4.3. Phân biệt chênh lệch tỷ giá và chênh lệch giá mua

- **Price difference:** đơn giá/giá trị giao dịch thay đổi, hoặc giá hóa đơn khác PO/GR.
- **Exchange-rate difference:** cùng một giá trị ngoại tệ nhưng giá trị quy đổi thay đổi theo tỷ giá/điểm ghi nhận; hệ thống có thể phân bổ vào tài khoản và giá trị hàng tùy cấu hình.
- **Realized exchange difference:** thường phát sinh khi thanh toán/clearing một khoản mục ngoại tệ với giá trị quy đổi khác số đang ghi sổ.
- **Unrealized exchange difference:** thường đến từ nghiệp vụ đánh giá lại số dư ngoại tệ chưa thanh toán tại ngày báo cáo.

**Tài khoản ghi nhận và số tiền cuối cùng** phải kiểm trên accounting document, tài khoản xác định tự động, material price control, valuation variant và quy tắc thuế. Không tự xếp mọi khoản lệch vào “lỗ tỷ giá” chỉ vì dùng USD.

## 5. Ngày chứng từ, ngày ghi sổ và kỳ kế toán

### 5.1. Những ngày không nên đánh đồng

| Loại ngày | Ý nghĩa chính | Cách dùng để kiểm |
|---|---|---|
| **Document date** | Ngày chứng từ nghiệp vụ, chẳng hạn ngày hóa đơn nhà cung cấp | So với chứng từ gốc; không tự quyết định kỳ FI |
| **Posting date** | Ngày hệ thống dùng để hạch toán vào kỳ kế toán tương ứng | Xác định fiscal year/period theo fiscal year variant và kiểm tra open period |
| **Entry date / creation timestamp** | Thời điểm người dùng/hệ thống nhập hoặc tạo bản ghi | Phân tích chứng từ được nhập muộn hay không; thường khác posting date |
| **Goods movement / actual GI date** | Ngày nghiệp vụ xuất/nhập hàng liên quan trong MM/SD | Kiểm cắt kỳ tồn kho và COGS khi có posting giá trị |
| **Billing date** | Ngày lập hóa đơn trong SD | Không mặc nhiên bằng ngày giao hàng hoặc ngày ghi sổ FI |
| **Translation/exchange-rate date** | Mốc được dùng để chọn tỷ giá theo logic ứng dụng | Kiểm biến động currency amount |
| **Pricing date** | Mốc dùng tìm điều kiện giá SD/MM phù hợp | Có thể khác posting date và ngày tỷ giá FI |
| **Baseline date for payment** | Mốc tính hạn thanh toán theo điều khoản | Không tự xác định kỳ ghi nhận chi phí/doanh thu |
| **Clearing date / payment date** | Ngày bù trừ hoặc thanh toán công nợ | Giải thích số dư công nợ và chênh lệch tỷ giá thực hiện |
| **Tax date / tax point** | Mốc dùng cho nghiệp vụ thuế khi được cấu hình, theo quy định nước áp dụng | Không đồng nhất với posting date trong mọi trường hợp |

**Ví dụ:** hóa đơn ghi **document date 31/12/2026**, được nhập vào hệ thống ngày **03/01/2027** và hạch toán với **posting date 03/01/2027**. Nếu company code dùng năm tài chính theo năm dương lịch, nghiệp vụ thuộc **kỳ FI tháng 01/2027**, dù ngày trên hóa đơn là 31/12/2026. Nếu một quy trình cho phép ghi sổ ngày 31/12/2026, phải kiểm kỳ MM/FI được mở, quyền người dùng và các nguyên tắc kiểm soát cắt kỳ; không tự thay posting date để số liệu “đẹp”.

### 5.2. Fiscal year variant và open period

Posting date được quy đổi sang **fiscal year/period** theo **fiscal year variant** của company code; doanh nghiệp có thể sử dụng năm tài chính không trùng năm dương lịch hoặc có kỳ đặc biệt. Ở MM cũng có các kiểm soát kỳ tồn kho, với quy tắc cho phép ghi kỳ hiện tại/kỳ trước tùy cấu hình. Do đó:

- So doanh thu/chi phí FI theo **fiscal period được tính cho company code**, không chỉ lấy tháng từ document date.
- So nhập xuất kho bằng **ngày thực sự được hạch toán** và tham chiếu material document; phân biệt với thời điểm giao nhận vật lý.
- Xem quyền ghi sổ kỳ đóng/mở, quyền backposting và quy trình điều chỉnh cuối kỳ.
- Không suy ra một giao dịch bị ghi trùng chỉ vì entry date trùng nhau; cần kiểm **document ID, reversal/reference, fiscal year và số lượng/giá trị**.

## 6. Ví dụ P2P: từ mua hàng USD đến nhận hàng, hóa đơn và thanh toán

### 6.1. Dữ kiện giả định

Doanh nghiệp có cấu hình minh họa:

| Trường | Giá trị |
|---|---|
| Company code | **1000**, local currency **VND** |
| Plant / SLoc nhận hàng | **1100 / RM01**, thuộc company code 1000 |
| Purchasing organization / group | **P100 / G01** |
| Supplier | **SUP-01** |
| Material | **RM-100**, theo dõi tồn kho có giá trị |
| PO quantity / price | **100 EA × 10 USD/EA = 1.000 USD** |
| Thuế, freight, discount | **0** trong ví dụ để dễ đối chiếu |
| Tỷ giá minh họa | 20/12: **25.000 VND/USD**; 28/12: **25.200 VND/USD**; 05/01: **25.400 VND/USD** |
| Năm tài chính | Giả sử trùng năm dương lịch |

Để học cách kiểm chứng, giả định từng chứng từ được ghi theo tỷ giá ở bảng, không có tỷ giá nhập tay, không có đánh giá lại công nợ giữa kỳ, không có phần thanh toán/điều chỉnh khác. Những giả định này chỉ phục vụ phép tính minh họa.

### 6.2. Chuỗi chứng từ và ba chiều phải kiểm

| Bước / chứng từ minh họa | Ngày nghiệp vụ và posting | Đối tượng tổ chức cần xem | Amount và điều cần kiểm |
|---|---|---|---|
| **PO 4500000101** | Tạo **18/12/2026** | POrg P100, group G01; item plant 1100, SLoc RM01 | **1.000 USD** trong PO; thường chưa có bút toán FI chỉ do tạo PO |
| **GR 5000000201** | **Posting date 20/12/2026** | Item plant 1100, SLoc RM01, reference PO | **100 EA**, trị giá quy đổi minh họa **25.000.000 VND** |
| **Invoice 5100000301** | Invoice document date **27/12/2026**, posting **28/12/2026** | Supplier SUP-01, company code 1000, tham chiếu PO/GR | **1.000 USD**; local amount minh họa **25.200.000 VND** |
| **Payment 1500000401** | Posting/clearing **05/01/2027** | Company code 1000, supplier, house bank, tài khoản clearing | Thanh toán **1.000 USD**; giá trị quy đổi giả định **25.400.000 VND** |

**Kiểm tra số học:**

\[
\begin{aligned}
\text{Giá trị GR} &= 1.000 \times 25.000 = 25.000.000\ \text{VND}\\
\text{Giá trị invoice} &= 1.000 \times 25.200 = 25.200.000\ \text{VND}\\
\text{Giá trị payment} &= 1.000 \times 25.400 = 25.400.000\ \text{VND}
\end{aligned}
\]

Chênh giữa số quy đổi invoice và GR là **200.000 VND**; chênh giữa payment và số công nợ ghi nhận theo invoice là **200.000 VND**; chênh giữa payment và GR là **400.000 VND**. Đây là **các chênh lệch số học cần giải thích**, không phải khẳng định tự động có ba dòng hạch toán chênh lệch tương ứng. Tài khoản và cách xử lý thực tế tùy **material valuation, price control, GR/IR clearing, exchange differences, payment clearing** và cấu hình.

### 6.3. Cách nhìn sổ sách

Trong kịch bản hàng tồn kho được định giá và GR có ghi sổ, một bút toán minh họa khi nhận hàng có thể phản ánh:

~~~text
Nợ Hàng tồn kho                25.000.000 VND
    Có GR/IR                  25.000.000 VND
~~~

Khi nhận hóa đơn, phía FI thường ghi **công nợ nhà cung cấp**, đồng thời xử lý clearing GR/IR và các chênh lệch theo cấu hình. Không thể kết luận chắc chắn toàn bộ 200.000 VND ở mục 6.2 sẽ vào cùng một tài khoản lỗ tỷ giá; đối với vật tư định giá theo standard price/moving average, cách phản ánh còn phụ thuộc kiểm soát giá và trạng thái tồn.

Khi thanh toán **1.000 USD**, nếu công nợ được giữ ở 25.200.000 VND và ngân hàng giảm tương đương 25.400.000 VND theo giả định, chênh lệch **200.000 VND** là ứng viên chênh lệch tỷ giá thực hiện cần kiểm trên chứng từ clearing. Doanh nghiệp vẫn phải kiểm phí ngân hàng, tỷ giá thực tế, cùng loại tiền và các nghiệp vụ đánh giá lại nếu có.

### 6.4. Vì sao báo cáo tháng 12 và tháng 01 không giống nhau?

- **GR và invoice** có posting date **tháng 12/2026**, nhưng thuộc **hai chứng từ FI khác nhau**, có thể cùng công ty nhưng khác tài khoản.
- **Payment** có posting date **tháng 01/2027**. Nếu công nợ còn mở tại 31/12/2026, nó xuất hiện trong báo cáo open items cuối năm, rồi được cleared sau kỳ.
- Giá trị được quy đổi sang VND có thể thay đổi dù lượng ngoại tệ **không đổi: 1.000 USD**.

Để giải thích báo cáo, cần so **phát sinh và số dư theo kỳ**, không ép tổng các dòng GR, invoice, payment bằng nhau theo một cột tiền bất kỳ. Một giao dịch mua hàng có thể liên quan **tồn kho/GR-IR, công nợ, tiền ngân hàng và chênh lệch tỷ giá** qua nhiều kỳ.

## 7. Ví dụ O2C: từ đơn bán tới giao hàng, hóa đơn và FI-AR

### 7.1. Dữ liệu minh họa

Một đơn bán **SO 6000000101** có:

- **Sales area**: Sales organization **S100**, distribution channel **10**, division **00**; sales organization S100 được gán company code **1000** trong cấu hình ví dụ.
- **Ship-from plant**: **1100**, SLoc **FG01**; profit center hàng bán **PC-FG** theo logic xác định của doanh nghiệp.
- **Customer**: **CUS-01**; order quantity **50 EA**; đơn giá **30 USD/EA**, tổng **1.500 USD**; giả sử không có thuế/chiết khấu.
- **Order date 18/12/2026**, delivery được xuất kho với goods issue posting **29/12/2026**, billing lập **03/01/2027** và FI document được posting **03/01/2027**.
- Giả sử tỷ giá được dùng cho chuyển trị giá doanh thu của ví dụ là **25.300 VND/USD**, tương ứng **37.950.000 VND**, và nguyên giá xuất kho ghi nhận tại GI là **10.000.000 VND**. Đây là hai cơ sở định giá khác nhau.

### 7.2. So sánh chứng từ theo tổ chức, tiền và ngày

| Bước | Đối tượng tổ chức | Ngày liên quan | Giá trị/ý nghĩa |
|---|---|---|---|
| **Sales order** | Sales area S100/10/00, customer, item plant 1100 | 18/12 | Đặt mua **50 EA × 30 USD = 1.500 USD**; thường chưa có ghi nhận doanh thu FI |
| **Outbound delivery** | Shipping point, plant 1100, SLoc FG01, delivery item | Giao/PGI **29/12** | Xác định lượng giao; PGI có thể tạo material document và ghi giảm tồn, COGS |
| **Billing** | Sales area, payer/customer, company code 1000 theo cấu hình | Billing date 03/01 | Chứng từ lập hóa đơn **1.500 USD**; kiểm pricing, tax và exchange rate |
| **FI-AR/revenue** | Company code 1000, customer AR, G/L, profit center/segment theo hạch toán | Posting date **03/01/2027** | Giá trị doanh thu minh họa **37.950.000 VND** theo tỷ giá giả định |
| **Customer clearing** | Company code, customer, bank | Một ngày sau đó | Công nợ được thanh toán/đối trừ, có thể phát sinh tỷ giá thực hiện |

Các chênh lệch cần giải thích:

1. **Ngày PGI 29/12/2026** nằm kỳ 12/2026; **ngày billing FI 03/01/2027** nằm kỳ 01/2027 nếu fiscal year theo năm dương lịch. COGS và doanh thu có thể tạm nằm ở hai kỳ trong luồng nghiệp vụ này. Cần phân tích quy trình cắt kỳ và nguyên tắc ghi nhận doanh thu tại doanh nghiệp, không coi hai ngày khác nhau là lỗi dữ liệu ngay.
2. **Plant 1100** gắn với xuất kho/định giá vật tư; **sales organization S100** quản lý kênh bán; **company code 1000** là nơi FI ghi sổ. Ba mã phục vụ ba mục đích.
3. **1.500 USD** là amount theo tiền giao dịch, **37.950.000 VND** là trị giá quy đổi theo tỷ giá giả định. Không dùng giá vốn hàng xuất **10.000.000 VND** để suy ra tỷ giá bán hàng, vì COGS đến từ quy tắc định giá tồn kho.
4. Pricing date của sales order, exchange-rate date dùng cho billing/FI và posting date có thể khác nhau tùy cấu hình. Muốn tái lập số 37.950.000 VND phải kiểm cả **điều kiện giá** và **quy tắc tỷ giá**.

**Trường hợp intercompany:** nếu sales organization và delivering plant dẫn tới các company code khác nhau, một giao dịch liên công ty có thể phát sinh thêm **intercompany billing, bút toán giữa các công ty và chứng từ riêng**. Không áp dụng nguyên bảng một-company-code ở trên nếu hệ thống có luồng intercompany.

## 8. Nhận diện đối tượng tổ chức và ngày trong sản xuất, logistics, CO

Quy trình **production order** cho thấy cùng một hoạt động sản xuất có nhiều đối tượng:

| Hoạt động | Chứng từ/nguồn | Tổ chức và ngày cần theo |
|---|---|---|
| Tạo production order | PP production order | Material thành phẩm, plant, order type, production version, planned/basic dates, controlling object |
| Xuất nguyên vật liệu | MM goods issue, thường movement 261 khi phù hợp | Material, plant, SLoc, production order, posting date, FI/CO actual cost |
| Xác nhận công đoạn | PP confirmation | Operation, work center, activity quantity, confirmation date, đối tượng sản xuất, CO posting liên quan |
| Nhập thành phẩm | MM goods receipt, thường movement 101 khi phù hợp | Plant, SLoc nhận, production order, quantity, posting date, tài khoản định giá |
| WIP/variance/settlement | CO/period-end processing | Order, company code, controlling area, cost object, fiscal period, settlement receiver |

Ví dụ, vật tư RM xuất ngày **30/12/2026** cho production order sẽ tạo chi phí thực tế trong kỳ tương ứng nếu giao dịch có bút toán CO/FI. Lệnh được xác nhận hoàn thành ngày **02/01/2027** và settlement chạy sau đó **không có nghĩa** cần đổi posting date của lần xuất RM sang tháng 01. Phải truy **ngày của từng chứng từ**, trạng thái lệnh, kỳ kế toán và chính sách xử lý WIP/variance.

Trong luồng kho có **EWM/WM**, thời điểm hoàn thành picking/putaway và thời điểm posting hàng hóa MM-IM không nhất thiết trùng. Một warehouse task đã hoàn thành chưa chắc tương đương một chứng từ FI mới; cần đối chiếu **goods movement thực sự được posting** cùng company code/plant/SLoc và mốc ngày.

Đối với **cost center/internal order/WBS**, người kiểm tra phải phân biệt:

- **Nơi phát sinh vật lý** (plant/SLoc/work center).
- **Nơi ghi nhận pháp lý** (company code).
- **Đối tượng nhận chi phí quản trị** (cost center, order, WBS, profit center/segment).

Một dòng chứng từ có thể mang nhiều chiều tổ chức hợp lệ. Khi chi phí rơi vào sai cost center nhưng đúng company code, đó vẫn là vấn đề **CO/account assignment**, không thể bỏ qua chỉ vì tổng báo cáo FI khớp.

## 9. Phương pháp truy vết từng document ID

### 9.1. Luôn xác định dòng nguồn và dòng đích

Với một chuỗi chứng từ, lập bảng:

| Trường | Mục đích |
|---|---|
| Process ID / reference | Nhóm các chứng từ thuộc cùng tình huống nghiệp vụ |
| Source document number + item | PO item, sales order item, delivery item, production order |
| Follow-on document number + item | GR/GI, invoice, billing, FI document |
| Company code + fiscal year | Tạo khóa chứng từ FI có ngữ cảnh, tránh trùng số khác năm |
| Material, plant, SLoc, sales area/POrg | Truy tổ chức tại từng chặng |
| Cost object / profit center | Xác định nơi tập hợp giá trị quản trị |
| Document currency + document amount | Giá trị từ nghiệp vụ nguồn |
| Local/group currency + translated amount | Giá trị trong báo cáo kế toán |
| Exchange-rate type/date/actual rate | Giải thích quy đổi tiền tệ |
| Document date, posting date, entry timestamp | Giải thích cắt kỳ và nhập chậm |
| Fiscal year/period, ledger | Xác định thời kỳ/sổ đang đối chiếu |
| Reversal/clearing/status | Nhận diện chứng từ đã đảo, đã đối trừ hoặc chưa hoàn tất |

Một ví dụ bản ghi chuẩn hóa trong dự án:

~~~text
Process: P2P-01
Source: PO 4500000101 / Item 00010
Step: Goods receipt
Material document: 5000000201 / Item 0001 / Fiscal year 2026
Plant: 1100; Storage location: RM01; Company code: 1000
Material: RM-100; Quantity: 100 EA
Transaction reference: 1,000 USD from PO
GR local valuation in this example: 25,000,000 VND
Document date: per original GR document
Posting date: 20/12/2026; Fiscal period: 12/2026 (assumed)
Accounting reference: read from material document's accounting view
Status: posted, no reversal (assumed)
~~~

**Lưu ý:** không lấy ví dụ trên làm chỉ dẫn rằng material document luôn có một trường “transaction currency = USD” đúng như PO. Có trường chỉ xuất hiện ở PO hoặc FI; khi xây bản ghi chuẩn hóa phải đánh dấu **nguồn gốc** của từng giá trị.

### 9.2. Công cụ SAP tham khảo

| Điểm kiểm | SAP GUI / ứng dụng tham khảo | Thông tin cần đối chiếu |
|---|---|---|
| PO | **ME23N** | Purchasing org, group, item plant/SLoc, giá, currency, PO history |
| Goods receipt / issue | **MIGO**, **MB51** hoặc các ứng dụng material document | Material, plant/SLoc, movement type, quantity, posting date, reference |
| Invoice verification | **MIR4**, **MIRO** và PO history | Supplier invoice, currency, exchange-rate info, posting và account assignment |
| FI document | **FB03** hoặc ứng dụng journal entry | Company code, fiscal year, G/L lines, local/document currency, posting date |
| Vendor/customer open items | **FBL1N**, **FBL5N** hoặc ứng dụng tương đương | Open/cleared status, clearing document/date, currency |
| G/L line items | **FBL3N**, các báo cáo Universal Journal/Fiori phù hợp | Tài khoản, ledger, profit center/cost center, kỳ, amount currency |
| Sales order | **VA03** | Sales area, pricing, customer, item plant, document flow |
| Delivery | **VL03N** | Shipping point, plant/SLoc, PGI date, goods movement reference |
| Billing | **VF03** | Billing date, company code/accounting document, taxes, pricing, currency |
| Production order | **CO03** | Plant, order object, components, operations, cost/status |

Đây là danh sách **điểm xem phổ biến**, không phải mọi hệ thống đều có đúng transaction, tab hoặc quyền truy cập đó. SAP S/4HANA có thể dùng nhiều ứng dụng Fiori, báo cáo Universal Journal và quy trình khác; khi kiểm chứng cần ghi rõ **release, app/report, layout và bộ lọc**.

## 10. Chẩn đoán sai lệch theo ba trục

### 10.1. Trục đối tượng tổ chức

| Dấu hiệu | Cần kiểm trước | Nguy cơ nếu suy luận vội |
|---|---|---|
| PO thuộc POrg P100 nhưng GR ở plant 1100 | Mapping POrg–plant, item PO, company code của plant | Nhầm purchasing organization với company code |
| Sales order S100 nhưng delivery plant 1200 | Item delivering plant, sales area, intercompany scope | Nhầm sales org và plant là một đơn vị |
| Chi phí đúng company code, sai cost center | Account assignment category, cost object từ item/chứng từ, substitution | Bỏ sót lỗi CO vì FI tổng vẫn khớp |
| Profit center ở GI khác billing | Derivation từ material/order, customer, CO-PA, intercompany và cấu hình | Dùng một profit center của header cho mọi line |
| Chuyển kho tạo hai company code | Cấu hình intercompany stock transfer, các chứng từ hai phía | Chỉ kiểm một company code nên bỏ sót bút toán đối ứng |

### 10.2. Trục tiền tệ

| Dấu hiệu | Cần kiểm trước | Ví dụ |
|---|---|---|
| Document amount bằng nhau, local amount khác | Currency type, tỷ giá, ngày quy đổi, exchange-rate type | Cùng 1.000 USD nhưng 25,0 và 25,2 triệu VND |
| Local amount không bằng quantity × giá PO | Điều kiện giá, thuế, freight, price control, invoice variance | PO không nhất thiết là giá trị ghi sổ cuối cùng |
| Payment amount khác liability local amount | Clearing, tỷ giá thanh toán, phí, revaluation | Chênh lệch tỷ giá thực hiện theo chứng từ |
| Số tổng theo currency khó hiểu | Có nhiều currency trong cùng báo cáo | Không cộng EUR + USD thành một tổng phi đơn vị |
| Dòng CO khác cột FI so sánh | Object currency, controlling area currency, transaction/company currency | Phải chọn cùng currency type và ledger/kỳ |

### 10.3. Trục thời gian

| Dấu hiệu | Cần kiểm trước | Ví dụ |
|---|---|---|
| Hóa đơn trên giấy tháng 12 nhưng FI tháng 01 | Document date khác posting date | Document 31/12, posting 03/01 |
| PGI tháng 12, doanh thu FI tháng 01 | Goods movement posting và billing accounting posting | Chênh cắt kỳ SD/MM/FI |
| Chứng từ nhập muộn | Entry timestamp khác posting date | Người dùng nhập ngày 05/01 cho nghiệp vụ tháng 12 |
| Kho báo đã hoàn thành nhưng FI chưa thấy | Warehouse task/posting flow, material document, queue | Di chuyển bin chưa phải posting giá trị |
| Số tháng trước thay đổi khi chạy lại | Backposting, reversal, special period, snapshot/report logic | Báo cáo hôm nay có chứng từ ghi kỳ cũ |

## 11. Quy trình đối chiếu có kiểm soát

### Bước 1 — Chốt phạm vi và bản chất số liệu

Xác định **quy trình P2P/O2C/production/stock transfer**, company code, plant, sales area/POrg, thời gian, movement type, account assignment và trạng thái chứng từ. Chọn báo cáo muốn so: **quantity, document currency, local currency, group currency, open items, P&L hay tồn kho**. Mỗi loại sẽ có nguồn chuẩn khác nhau.

### Bước 2 — Dựng document flow từ tham chiếu

Truy từ PO history, SD document flow, production order hoặc material document đến chứng từ FI. Luôn ghi **document number, item, fiscal year, company code, reference và trạng thái reversal**. Nếu có intercompany, theo tiếp từng legal entity và cặp chứng từ tương ứng.

### Bước 3 — Kiểm tra tổ chức theo từng item

Lấy POrg/sales area từ tài liệu nguồn; lấy plant/SLoc từ item vận hành; lấy company code và profit center/cost center từ chính **accounting line** cần so. Kiểm quan hệ gán trong customizing và dữ liệu chủ nếu nhận thấy bất thường.

### Bước 4 — Chuẩn hóa tiền tệ

Lập các cột **currency type, currency key, amount, exchange-rate type, translation date và actual rate**. So các số tiền trên cùng đơn vị; phân tách **tỷ giá**, **price difference**, **tax/freight** và **settlement/clearing**. Không so tổng ngoại tệ của PO trực tiếp với cột local currency của FI.

### Bước 5 — Chuẩn hóa thời gian

Lưu **document date, posting date, entry timestamp, nghiệp vụ logistics date, fiscal year/period, translation date và clearing date** nếu có. Dùng **posting period** cho báo cáo FI; nếu kết hợp dữ liệu MM/SD, xác định kỳ ghi nhận của mỗi loại chứng từ.

### Bước 6 — Reconcile lượng, giá trị và trạng thái

Một chuỗi mua hàng có thể dùng các phép kiểm:

~~~text
PO quantity
  − GR quantity thực hiện (có xét reversal và quy tắc PO history)
  = phần còn chưa nhận theo phạm vi kiểm tra

Invoice quantity
  − quantity được so khớp với GR/PO theo quy tắc invoice verification
  = phần cần tra tiếp, nếu có

FI supplier invoice amount (document currency)
  − cleared amount (cùng currency, theo line item)
  = open amount (theo tình trạng công nợ)

Local amount:
  phải được giải thích bằng quy tắc giá, thuế, exchange rate,
  ledger và các bút toán bổ sung, không chỉ nhân một tỷ giá bất kỳ.
~~~

Lưu ý **số lượng hóa đơn** và **số lượng GR** có thể không khớp ở cùng một thời điểm do giao hàng từng phần, invoice trước GR, return, tolerance hoặc partial invoice. Chỉ gắn lỗi sau khi xác định loại nghiệp vụ và tình trạng cuối cùng.

### Bước 7 — Chốt nguyên nhân và hậu kiểm

Phân loại: sai mapping tổ chức, sai master/account assignment, sai định giá/tiền tệ, sai cắt kỳ, giao dịch còn mở, chứng từ bị reversal, chưa tích hợp hoặc sai dữ liệu nguồn. Chỉ đề xuất sửa bằng nghiệp vụ có kiểm soát: thay đổi master hợp lệ cho tương lai, chỉnh nguồn, reversal/repost theo phê duyệt, xử lý queue, hoặc giải trình khác biệt có căn cứ. **Không sửa trực tiếp bảng dữ liệu hoặc tạo bút toán bù chỉ để ép hai số bằng nhau.**

## 12. Hồ sơ đối chiếu và tiêu chí nghiệm thu

### 12.1. Mẫu bảng truy vết

| Trường | Ví dụ |
|---|---|
| Process | P2P mua RM-100 |
| Source key | PO 4500000101 / 00010 |
| Follow-on key | GR 5000000201 / 2026; Invoice 5100000301; Payment 1500000401 |
| Company code / plant / SLoc | 1000 / 1100 / RM01 |
| Procurement object | POrg P100; group G01; supplier SUP-01 |
| Transaction currency | 1.000 USD |
| Local currency trị giá minh họa | GR 25.000.000 VND; invoice 25.200.000 VND; payment 25.400.000 VND |
| Ngày và kỳ | GR posting 20/12/2026; invoice posting 28/12/2026; payment posting 05/01/2027 |
| Difference | 200.000 VND invoice–GR; 200.000 VND payment–invoice |
| Nhận định | Khác tỷ giá/điểm quy đổi; phải kiểm posting thực tế và cách FI xử lý chênh |
| Bằng chứng | PO history, material doc, invoice doc, FI lines, clearing reference |
| Chủ sở hữu | MM/FI functional, Finance key user; ghi người phê duyệt kết luận |

### 12.2. Checklist

| Điểm kiểm | Điều kiện PASS |
|---|---|
| Traceability | Mỗi dòng đối chiếu có source document, follow-on reference, item, company code, fiscal year phù hợp |
| Tổ chức | Company code, plant/SLoc, POrg/sales area, cost center/profit center có nguồn xác định rõ |
| Tiền tệ | Amount và currency type được phân biệt; tỷ giá, chiều quy đổi, ngày/loại tỷ giá được đối chiếu |
| Giá và thuế | Price condition, tax, freight, rounding và valuation rules được xét khi cần |
| Thời gian | Có document date, posting date, fiscal period và entry/translation/clearing date khi liên quan |
| Trạng thái | Đã kiểm posted, reversed, open/cleared, held/parked, billing-accounting status và tích hợp |
| Hạch toán | Truy được G/L và đối tượng CO của các bút toán có phát sinh |
| Cắt kỳ | Giải thích được vì sao giao dịch nghiệp vụ và FI rơi vào khác kỳ |
| Ngoại lệ | Mỗi chênh lệch có nguyên nhân, số chứng từ, người phụ trách và phương án |
| Đọc lại | Chạy lại báo cáo cùng bộ lọc hoặc cut-off mới sau xử lý; không để chênh lệch “không rõ” bị coi là PASS |

## 13. Bài tập tự kiểm chứng

Một doanh nghiệp mua **200 EA** vật tư RM-X với đơn giá **8 USD/EA**, không có thuế, freight, chiết khấu hay số lượng trả lại. Company code **C100** có local currency **VND**, plant **P110** thuộc C100, nhận tại SLoc **R001**, purchasing organization **ORG1**. Giả định năm tài chính trùng dương lịch:

- PO tạo **28/12/2026**, transaction amount **1.600 USD**.
- Goods receipt: **posting date 31/12/2026**, tỷ giá minh họa **25.000 VND/USD**.
- Invoice: **document date 31/12/2026**, **posting date 03/01/2027**, tỷ giá minh họa **25.100 VND/USD**; invoice bằng đúng **1.600 USD**.
- Payment/clearing: **posting date 10/01/2027**, tỷ giá minh họa **25.400 VND/USD**; giả sử không có đánh giá lại công nợ trong khoảng này.
- Các chứng từ dùng tỷ giá tương ứng theo giả định, không có tỷ giá khóa hay phí bổ sung; mọi quy tắc định giá và tài khoản bút toán thực tế phải kiểm trên SAP.

**Yêu cầu:**

1. Liệt kê đối tượng tổ chức nào phải xuất hiện tại PO item, GR, FI invoice và FI payment; chỉ rõ company code khác purchasing organization ở đâu.
2. Tính local amount minh họa ở GR, invoice và payment; tính hai khoản chênh **invoice–GR** và **payment–invoice**.
3. Cho biết GR và invoice nằm ở kỳ tài chính nào; tại sao **document date 31/12** của invoice không đủ để kết luận invoice thuộc kỳ 12/2026?
4. Nếu kế toán thấy FI invoice local amount khác với giá trị GR, cần kiểm những nguồn và quy tắc nào trước khi nêu lỗi?
5. Nêu ít nhất năm cột không thể thiếu của bảng truy vết để giải thích chuỗi này.

<details>
<summary>Đáp án tự đối chiếu</summary>

1. **PO header** có ORG1 (purchasing organization); **PO item/GR** có P110/R001 và material; **FI invoice/payment** có company code C100 cùng supplier và tài khoản/currency liên quan. ORG1 là tổ chức mua hàng, **không phải** company code. Company code C100 xác định pháp nhân hạch toán.
2. Transaction amount = **200 × 8 = 1.600 USD**. GR = **1.600 × 25.000 = 40.000.000 VND**. Invoice = **1.600 × 25.100 = 40.160.000 VND**. Payment = **1.600 × 25.400 = 40.640.000 VND**. Chênh invoice–GR = **160.000 VND**, payment–invoice = **480.000 VND**; tổng chênh payment–GR = **640.000 VND**. Đây là chênh lệch số học, không phải kết luận về tài khoản FI cụ thể.
3. Giả sử năm tài chính trùng dương lịch và các kỳ được phép ghi, **GR thuộc 12/2026**, **invoice thuộc 01/2027**, **payment thuộc 01/2027**. Posting date quyết định kỳ FI; document date của invoice thể hiện ngày trên hóa đơn.
4. Kiểm PO/GR history, invoice document currency, posting date, exchange-rate type và translation date, tỷ giá nhập tay/khóa, giá PO và đơn vị, material price control, valuation rule, GR/IR clearing, price/exchange difference, thuế và rounding. Xác minh kế toán thực ghi gì trên FI document.
5. Ví dụ năm cột cốt lõi: **document ID + item**, **company code**, **plant/SLoc**, **document currency + amount**, **local currency + amount**, **posting date + fiscal period**, **exchange-rate date/type/rate**, **reference/reversal/clearing status**.

</details>

## 14. Ghi nhớ và nguồn tra cứu

Khi truy vết một chuỗi nghiệp vụ SAP, luôn bắt đầu từ **chứng từ nguồn có khóa tham chiếu**. Mỗi bước có thể xác định lại **đối tượng tổ chức**, chuyển đổi sang một hay nhiều **currency type**, và ghi nhận theo **posting date** riêng. Một dòng tổng hoặc một ngày hiển thị không đủ để chứng minh chuỗi chứng từ đúng hay sai.

Nguồn tham khảo theo release của doanh nghiệp: **SAP Help Portal** (https://help.sap.com) với các chủ đề *Enterprise Structure in Financial Accounting*, *Organizational Structure in Materials Management*, *Sales Area and Enterprise Structure*, *Document Flow in Sales and Distribution*, *Integration of Inventory Management with Financial Accounting*, *Currencies and Currency Translation*, *Posting Date and Fiscal Period*, *GR/IR Clearing*, *Foreign Currency Valuation* và *Universal Journal*. Các tên trường, ứng dụng, accounting principle và thuật toán xác định tỷ giá phải được xác minh trên hệ thống SAP ECC/SAP S/4HANA cụ thể.
