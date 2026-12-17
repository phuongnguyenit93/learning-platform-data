# Đối chiếu SD đến FI qua xuất hàng, billing và thu tiền

> **Phạm vi:** Bài học **SAP_FUNCTIONAL** trong chương **Tích hợp liên phân hệ**. Nội dung hướng dẫn kiểm chứng một chuỗi **Sales and Distribution (SD) → Materials Management (MM) → Financial Accounting (FI), Accounts Receivable (AR)**, bắt đầu từ đơn bán, xuất hàng, lập hóa đơn đến ghi nhận và đối trừ tiền khách trả. Bài đồng thời chỉ ra các điểm liên quan **CO/Profitability Analysis**, dữ liệu chủ, chứng từ và bút toán để xác định sai lệch. Tên transaction, ứng dụng Fiori, movement type, điều kiện ghi sổ và tài khoản cụ thể phụ thuộc phiên bản SAP ECC/S/4HANA, nghiệp vụ và cấu hình doanh nghiệp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Vẽ và giải thích **chuỗi chứng từ order-to-cash (O2C)** từ sales order, outbound delivery, post goods issue (PGI), billing document, accounting document đến incoming payment và clearing AR.
2. Chỉ ra **thời điểm phát sinh bút toán** và phân biệt một thao tác SD đã hoàn thành với việc chứng từ tương ứng đã được **post vào FI**.
3. Đối chiếu **số lượng, giá bán trước thuế, thuế, doanh thu, giá vốn, tồn kho, công nợ phải thu, số tiền đã nhận và phần còn mở**.
4. Truy tìm nguyên nhân chênh lệch do **giao thiếu, chia delivery, billing block, lỗi chuyển sang kế toán, sai định khoản, trả tiền một phần, hạch toán nhầm customer hoặc kỳ kế toán**.
5. Thực hiện đối soát thực tế bằng **document flow, material document, billing status, FI journal, customer line items, clearing document và bank statement**.
6. Thiết kế kiểm thử liên phân hệ và thu thập chứng cứ đủ để nhóm SD, MM, FI/AR, CO và kho xác nhận kết quả.

## 2. Chuỗi chứng từ và điểm phát sinh kế toán

### 2.1. Hình dung quy trình chuẩn

```mermaid
flowchart TD
    SO["Sales order / SD<br/>Cam kết bán, điều kiện giá"] --> DL["Outbound delivery / SD-LE<br/>Lượng dự kiến xuất, picking"]
    DL --> PGI["Post goods issue / SD-MM<br/>Goods movement, lượng tồn giảm"]
    PGI --> MAT["Material document<br/>Có thể tạo FI/CO cho hàng định giá"]
    PGI --> BILL["Billing document / SD<br/>Doanh thu, thuế và số tiền phải thu"]
    BILL --> ACC{"Accounting transfer / FI<br/>Đã post thành công?"}
    ACC -- "Không" --> FIX["Xử lý billing chưa chuyển FI<br/>Account determination, period, tax, block"]
    FIX --> ACC
    ACC -- "Có" --> AR["FI accounting document<br/>Customer AR / revenue / output tax"]
    AR --> PAY["Incoming payment / FI-AR<br/>Bank hoặc bank clearing"]
    PAY --> CLEAR["Open-item clearing<br/>Đóng hoặc giảm khoản phải thu theo đối trừ"]
    CLEAR --> RECON["Đối soát SD–MM–FI–CO<br/>và sao kê ngân hàng"]
    MAT --> RECON
```

Đây là **luồng bán hàng có giao hàng từ kho và billing liên kết delivery**. Không áp dụng nguyên xi cho dịch vụ không quản lý tồn, order-related billing, third-party/drop shipment, consignment, intercompany, milestone billing hoặc các luồng revenue recognition phức tạp.

### 2.2. Nguồn chứng từ và dấu hiệu hoàn tất

| Công đoạn | Chứng từ/dữ liệu nguồn | Khi nào được xem là hoàn tất? | Có tự phát sinh FI không? |
| --- | --- | --- | --- |
| Sales order | Sales order/item, partner, pricing, schedule lines | Đơn bán được lưu và hợp lệ theo trạng thái nghiệp vụ | **Không** mặc định tạo doanh thu, công nợ hoặc tiền thu |
| Outbound delivery / picking | Delivery/item, picked quantity, batch/serial nếu có | Đúng hàng và điều kiện xuất, đến bước PGI | Chỉ tạo delivery/picking **chưa** chứng minh hàng tồn đã giảm |
| **PGI** | Delivery goods movement, material document | PGI posted thành công, có ngày posting và lượng xuất | Với **hàng tồn định giá**, thường phát sinh FI/CO liên quan xuất kho và giá vốn |
| **Billing** | Billing document/item, pricing/tax, reference delivery | Billing được tạo và **chuyển sang accounting thành công** | Thường phát sinh AR, revenue, output tax; billing chưa post FI là ngoại lệ cần xử lý |
| Incoming payment | Bank statement hoặc payment posting, customer open items | Chứng từ tiền đã post và xác định đúng khách | Có posting FI; **chưa chắc** invoice đã cleared |
| **Clearing** | Customer items, clearing document/date | Invoice và khoản thanh toán được đối trừ theo quy tắc | Thanh toán đủ và cleared làm open AR về 0 cho hóa đơn tương ứng |

**Bản chất quan trọng:** đơn bán có giá trị 100 triệu không chứng minh doanh thu đã hạch toán 100 triệu; delivery tồn tại không chứng minh đã PGI; billing tồn tại không bảo đảm đã có FI document; tiền nằm ở tài khoản ngân hàng không tự bảo đảm đã đối trừ đúng hóa đơn khách hàng.

## 3. Dữ liệu chủ và cấu hình quyết định kết quả

Trước khi tìm lỗi bút toán, kiểm tra nền tảng dữ liệu master và điều kiện tự động định khoản.

| Nhóm | Dữ liệu/thiết lập cần đọc | Rủi ro nếu sai |
| --- | --- | --- |
| Sales organization / company code / distribution channel / division | Tổ chức bán, pháp nhân ghi sổ, cấu trúc sales area | Billing hoặc FI thuộc sai company code, đơn vị báo cáo |
| **Business Partner / customer** | Sold-to, ship-to, bill-to, payer, customer company code data, reconciliation account | Ghi AR nhầm bên thanh toán, sai tài khoản tổng hợp công nợ |
| Material / plant / storage location | Material type, valuation class, price control, batch/serial, plant | Tồn kho/giá vốn sai hoặc không tạo accounting do loại giao dịch |
| Pricing procedure & condition records | Base price, discounts, freight, tax condition, currency | Doanh thu thuần, thuế và tổng phải thu sai |
| Account determination SD–FI | Chart of accounts, account assignment groups, account keys, cấu hình xác định G/L (ví dụ VKOA theo triển khai) | Billing post FI thất bại hoặc vào tài khoản revenue sai |
| Tax determination | Tax code, jurisdiction nếu có, loại thuế suất và tax account | VAT/output tax sai, không cân bút toán |
| Delivery type/item category | Relevance for picking, PGI, billing, movement type | Hàng giao nhưng không billing được, hoặc PGI không theo luồng kỳ vọng |
| Billing type / copy control | Delivery-related hoặc order-related billing, cancellation, billing split, posting block | Lập thiếu/thừa hoặc chia nhiều billing; billing không vào FI |
| Payment terms / dunning / tolerance | Hạn thanh toán, cash discount, chênh lệch cho phép, lý do giảm trừ | Invoice chưa đến hạn bị báo quá hạn; thanh toán lệch xử lý sai |
| Bank / house bank / clearing account | Bank account, statement import, incoming payment và quy tắc match | Tiền về nhưng nằm suspense/bank clearing chưa ghép AR |
| Company code fiscal period | Open posting periods, document date/posting date, exchange rate | Không ghi sổ hoặc ghi sai kỳ, chênh lệch tỷ giá |

**Tách rõ định khoản:** G/L **doanh thu** thường do account determination từ SD billing; G/L **công nợ phải thu** thường dựa vào reconciliation account của customer/payer tại company code; G/L **giá vốn và tồn kho** thường từ MM automatic account determination (chẳng hạn valuation class/transaction key), không phải một quy tắc VKOA chung cho mọi dòng.

### 3.1. Các cấp định danh cần giữ xuyên suốt

- **Sales order number + item**: truy nguồn nhu cầu và lượng/giá đã cam kết.
- **Delivery number + item**: truy lượng được giao, ngày hàng rời kho, batch/serial, plant/storage location.
- **Material document number + year + item**: xác nhận PGI, movement type, hàng và lượng thực tế.
- **Billing document number + item**: lượng được tính tiền, điều kiện giá, thuế, reference delivery/order.
- **Accounting document + company code + fiscal year**: xác minh posting FI thực tế và các G/L line items.
- **Customer subledger item**: số phải thu theo bill-to/payer, currency, due date, posting/clearing status.
- **Payment document và clearing document**: số tiền nhận, customer đã ghi nhận, invoice được ghép và phần chênh lệch.

Không giả định số delivery, billing hoặc FI document giống sales order. Một order có thể sinh **nhiều delivery**; một delivery có thể được xử lý qua nhiều loại billing; và một kỳ thanh toán có thể ghép nhiều invoice. Phải đối chiếu ở **mức item và reference** trước khi cộng tổng.

## 4. Bước 1 — Kiểm tra sales order và các điều kiện bán

Ví dụ màn hình trong hệ thống có hỗ trợ: **VA03** hoặc ứng dụng Fiori xem sales order. Trước khi xuất, kiểm tra:

1. Đúng **sold-to / ship-to / bill-to / payer**, sales area, company code liên kết, điều khoản thanh toán và currency.
2. Đúng **material, order quantity, sales unit, plant, lịch giao, net price**, discount/surcharge và chính sách thuế.
3. **Schedule line** và confirmed quantity có đủ để giao hay đang thiếu hàng.
4. Các **block** liên quan: credit block, delivery block, billing block và lý do; bảo đảm người gỡ có thẩm quyền.
5. Quy tắc **item category** và billing relevance: cần billing theo delivery hay có thể billing theo order; có free-of-charge hoặc item không liên quan billing không.
6. Nếu có **customer down payment**, intercompany hoặc special stock, phải mô tả riêng vì bút toán và dòng tiền khác luồng đơn giản.

**Điểm kiểm soát:** số lượng đặt bán không phải lúc nào là số lượng được giao; giá đơn bán có thể thay đổi do pricing tại billing theo quy tắc copy control. Khi đối chiếu doanh thu, ưu tiên **billing đã post FI** và so giá với sales order để giải thích chênh, không mặc định hai giá trị phải bằng nhau trong mọi trường hợp.

## 5. Bước 2 — Outbound delivery và PGI

### 5.1. Trước PGI

Trên **VL03N** hoặc ứng dụng tương đương, xem delivery, item, picking status, hàng đã pick, batch/serial, route, plant và storage location. Đối chiếu sales order/item trong document flow. Với delivery đã tạo nhưng chưa PGI:

- **Lượng kho kế toán chưa mặc nhiên giảm**: picking hay staging có thể làm thay đổi vị trí hoặc stock đặc thù nhưng chưa là goods issue theo chuẩn.
- **Chưa tự có bút toán giá vốn từ PGI**. Cần phân biệt inventory management và warehouse execution trong EWM.
- Đối với delivery đã có số lượng pick thấp hơn số lượng giao, thao tác PGI có thể bị chặn hoặc cần điều chỉnh dữ liệu theo quy trình.

### 5.2. Sau PGI

Với bán hàng tiêu chuẩn từ **valuated stock**, PGI thường sử dụng movement type **601** (hàng bán ra khỏi kho), tạo **material document**; accounting document được tạo theo valuation/account determination nếu nghiệp vụ yêu cầu. Số lượng trên delivery và material document phải khớp lượng thực xuất theo cùng đơn vị/quy đổi.

**Bút toán thông dụng ở PGI (mẫu có hàng tồn định giá):**

```text
Nợ   Giá vốn hàng bán (COGS)             Giá trị vốn hàng xuất
   Có Hàng tồn kho                         Giá trị vốn hàng xuất
```

Tùy cấu hình doanh nghiệp, có thể có hạch toán CO/profitability, split theo profit center hoặc trường hợp đặc biệt không đi qua cùng cặp G/L. **Giá vốn dùng giá trị định giá thực tế của hệ thống**, không phải đơn giá bán trong sales order.

**Chứng cứ cần lưu:** delivery number/item, material document, movement type, posting date, quantity/UoM, batch nếu có, accounting document và các G/L line items (nếu phát sinh).

### 5.3. Kiểm tra cut-off

Ngày **actual goods issue** trên logistics và **posting date** của material/accounting document cần được đối chiếu, nhất là gần cuối tháng. Nếu PGI ghi sổ ngày cuối tháng nhưng billing sang tháng sau thì giá vốn và doanh thu có thể xuất hiện ở **hai kỳ khác nhau**, tùy chính sách ghi nhận và thiết kế. Trường hợp cần ghi nhận doanh thu theo nghĩa vụ thực hiện/Incoterms phải được kế toán đánh giá riêng; không tự đổi ngày posting để khiến báo cáo đẹp hơn.

## 6. Bước 3 — Billing và chuyển chứng từ sang FI

### 6.1. Tạo và kiểm tra billing

Với giao hàng tiêu chuẩn, hóa đơn thường được tạo theo **delivery-related billing**, ví dụ từ **VF01/VF04** hoặc ứng dụng Fiori phù hợp. Kiểm tra:

- **Reference** đến delivery và sales order, số lượng thực được billing; nhiều delivery có thể dẫn đến nhiều hoặc một số billing document theo quy tắc gộp/tách.
- **Billing date**, **posting date** nếu có cơ chế riêng, company code, currency, exchange rate và partner **payer**.
- **Pricing elements**: base price, discount, freight, net value, tax base, tax code, tax amount, gross amount.
- **Billing type**, loại hàng miễn phí/return/credit/debit, trạng thái hạch toán và khả năng cancellation.
- Có **accounting document được tạo thành công**, không chỉ billing number.

**Chứng từ billing không đồng nghĩa FI đã post.** Có thể chứng từ đang bị accounting block hoặc thất bại transfer vì thiếu tài khoản, tax, posting period, dữ liệu BP hoặc consistency. Cần xem **accounting status/error log**, xử lý nguyên nhân bằng thay đổi có thẩm quyền rồi cho hệ thống transfer lại theo chức năng đúng; không tạo journal thủ công “bù” nếu chưa xác định hành vi hệ thống.

### 6.2. Bút toán hóa đơn bán hàng tiêu chuẩn

Với đơn bán chịu, thông thường:

```text
Nợ   Phải thu khách hàng (AR)              Tổng tiền thanh toán
   Có Doanh thu bán hàng                    Giá trị thuần trước thuế
   Có Thuế GTGT đầu ra (nếu áp dụng)        Thuế đầu ra
```

Cơ cấu doanh thu, chiết khấu và thuế có thể tạo nhiều dòng FI; số tiền gross/nợ AR cần khớp tổng hóa đơn sau rounding, thuế, điều chỉnh và currency conversion. Tùy phạm vi doanh nghiệp, phân tích lợi nhuận/profitability segment có thể được bổ sung.

Đối chiếu **SD billing value** với các dòng FI có liên quan, không chỉ so một tài khoản doanh thu nếu hóa đơn được tách theo tax code, product group, profit center hoặc revenue account.

### 6.3. Phân biệt các tài khoản trong cùng chuỗi

| Khoản mục | Nguồn giá trị chính | Điểm phát sinh điển hình |
| --- | --- | --- |
| **Inventory** | Giá trị vật tư/valuation | Giảm khi PGI thực sự ghi chuyển động kho |
| **COGS** | Giá vốn hàng đã giao từ MM/CO | Ghi nhận cùng PGI đối với hàng tồn định giá |
| **Revenue** | Điều kiện giá và số lượng billing, nguyên tắc doanh thu áp dụng | Billing chuyển accounting thành công, trừ trường hợp nhận diện doanh thu đặc thù |
| **Output tax** | Tax determination và cơ sở tính thuế trên hóa đơn | Billing/accounting theo chính sách thuế |
| **AR** | Gross amount của hóa đơn theo payer/customer | Billing post FI |
| **Bank / bank clearing** | Biên nhận, sao kê hoặc payment document | Incoming payment/bank posting |
| **Open AR** | Customer line items còn chưa được clear | Giảm hoặc đóng khi thanh toán và đối trừ đúng |

Một **revenue recognition engine** hoặc luồng doanh thu đặc thù có thể làm khác ngày và tài khoản ghi nhận. Vì thế bút toán mẫu của bài chỉ áp dụng cho trường hợp **giao hàng và lập hóa đơn tiêu chuẩn, ghi nhận doanh thu lúc billing** đã xác định.

## 7. Bước 4 — Thu tiền và clearing công nợ phải thu

### 7.1. Hai bước cần tách riêng

**Bước A — ghi nhận tiền:** khoản nhận có thể được post từ giao dịch incoming payment, sao kê ngân hàng được nhập tự động hoặc thao tác treasury. Tùy quy trình, có thể ghi Nợ tài khoản **bank G/L** hoặc **bank clearing** và Có AR của customer; cũng có trường hợp tạm ghi vào tài khoản chờ xác minh.

**Bước B — ghép và đối trừ invoice:** tìm đúng **customer + company code + invoice reference + currency + amount**, xử lý sai lệch cho phép, rồi thực hiện **clearing**. Chứng từ FI đã nhận tiền nhưng đang ở tài khoản chờ hoặc ghi cho customer khác thì **hóa đơn gốc vẫn có thể còn open**.

Ví dụ bút toán khi khách thanh toán đầy đủ và được đối trừ ngay:

```text
Nợ   Ngân hàng / Bank clearing             Số tiền khách trả
   Có Phải thu khách hàng (AR)             Số tiền được đối trừ
```

Nếu dùng **bank clearing**, có thể cần bước tiếp theo từ electronic bank statement để đối chiếu với ngân hàng thực, chẳng hạn Nợ bank G/L thực tế / Có bank clearing. Không tự nhận hai chứng từ này là hai khoản thu độc lập.

### 7.2. Kiểu thanh toán và trạng thái open item

| Tình huống | Điều cần kiểm chứng |
| --- | --- |
| Trả đủ và clear đúng invoice | Invoice có clearing document/date; open item của invoice được đóng, tổng AR giảm đúng |
| Trả một phần — **partial payment** | Theo phương án hạch toán, invoice gốc có thể vẫn **open**, payment là credit item riêng; không gọi “closed” vì đã nhận một phần |
| Trả ít hơn — **residual item** | Invoice có thể được clear và tạo **một open item còn lại**; tổng open AR bằng số dư còn phải thu |
| Tiền đã vào ngân hàng, chưa rõ khách | Có bank/cash posting nhưng chưa matched hoặc còn suspense; AR invoice chưa được đóng |
| Nhận tiền của khách A nhưng ghép hóa đơn khách B | Sai reconciliation; cần xử lý posting/clearing theo chứng từ, không sửa số dư tùy tiện |
| Có cash discount hoặc write-off | Chênh lệch được post theo tolerance, tax/cash discount rules và approval, không xóa êm khoản phải thu |
| Hóa đơn bằng ngoại tệ, trả ở tỷ giá khác | Xác minh realized exchange difference và tỷ giá, không ép VND cash bằng số quy đổi khi lập invoice |

Các giao dịch tham chiếu: **F-28** ghi incoming payment, **FBL5N** hoặc ứng dụng Fiori customer line items để đọc open/cleared items, **FB03** xem accounting document, thao tác clearing/payment allocation tương ứng. Trong S/4HANA, quy trình ngân hàng và thanh toán có thể dùng **Manage Bank Statements**, **Post Incoming Payments** và ứng dụng phù hợp.

### 7.3. Điều kiện để kết luận “đã thu đủ”

Chỉ kết luận một billing đã được khách thanh toán đầy đủ khi có **chứng từ tiền đáng tin cậy** và **đối chiếu AR** chứng minh tất cả các phần phải thu của invoice (sau credit memo/chiết khấu/hủy hợp lệ) đã được thanh toán hoặc được xử lý bằng quyết định có căn cứ. Đừng dựa độc nhất vào ghi chú “khách đã chuyển khoản” hay file Excel ngoài hệ thống.

## 8. Ví dụ liên phân hệ có thể tính lại bằng tay

### 8.1. Dữ kiện tình huống

Đơn vị giả định **Công ty A**, company code **1000**, bán hàng từ plant **1000**, đồng tiền công ty và chứng từ **VND**. Khách hàng/payer **KH-00025** đặt mua thành phẩm **FG-200**. Đây là dữ liệu học tập minh họa; mã chứng từ và tài khoản dưới đây không có nghĩa là dữ liệu thật trong SAP.

| Dữ kiện | Giá trị |
| --- | --- |
| Sales order | **SO-50001001**, item 10 |
| Quantity đặt | **10 EA** |
| Đơn giá bán thuần trước thuế | **2.000.000 VND/EA** |
| VAT đầu ra giả định cho bài tập | **10%** (chỉ để minh họa cách tính, không xác nhận thuế suất pháp lý cho mặt hàng) |
| Giá vốn/giá trị định giá xuất kho mỗi EA | **1.200.000 VND/EA** |
| Discount, freight, rounding, chênh lệch tỷ giá | **0** |
| Lượng giao và PGI | **10 EA**, không có trả hàng |
| Lượng được billing | **10 EA** |
| Thanh toán | **Một lần, đủ 22.000.000 VND** |
| Chứng từ logistics minh họa | Delivery **DN-80002001**, material document **MAT-49001001** |
| Chứng từ billing/FI minh họa | Billing **BILL-90001001**, FI document **FI-18001001** |
| Chứng từ thu tiền minh họa | Payment/clearing **PAY-14001001** |

Giả định sales order, delivery, PGI, billing và payment đều thuộc **cùng company code, cùng customer/payer, đúng kỳ**, hệ thống được cấu hình revenue at billing và tự hạch toán các goods movements thông thường. Tình huống bỏ qua đầu kỳ, down payment, cash discount, ngân hàng phí và nghiệp vụ điều chỉnh sau bán.

### 8.2. Phép tính kỳ vọng

```text
Lượng bán = 10 EA

Doanh thu thuần trước VAT = 10 × 2.000.000 = 20.000.000 VND
VAT đầu ra minh họa      = 20.000.000 × 10% = 2.000.000 VND
Tổng phải thu khách hàng = 20.000.000 + 2.000.000 = 22.000.000 VND

Giá vốn hàng xuất        = 10 × 1.200.000 = 12.000.000 VND
Lãi gộp kế hoạch của ca  = 20.000.000 - 12.000.000 = 8.000.000 VND

Tiền đã đối trừ          = 22.000.000 VND
AR còn mở của invoice    = 22.000.000 - 22.000.000 = 0 VND
```

**Giá vốn được tính theo giả định định giá trong bài**, còn FI thực tế phải lấy giá xuất kho/hạch toán từ material document/accounting document (có thể khác do standard price, moving average price, Material Ledger hoặc thay đổi định giá).

### 8.3. Các bút toán cần tìm

| Sự kiện | Nợ | Có | Số tiền minh họa |
| --- | --- | --- | ---: |
| **PGI 10 EA** | Giá vốn bán hàng | Tồn kho thành phẩm | **12.000.000 VND** |
| **Billing post FI** | Phải thu khách KH-00025: **22.000.000** | Doanh thu: **20.000.000** và thuế đầu ra: **2.000.000** | **22.000.000 VND** tổng bút toán |
| **Incoming payment + clearing** | Bank hoặc bank clearing | Phải thu khách KH-00025 | **22.000.000 VND** |

**Cách đọc bảng billing:** accounting document thông dụng có **một dòng Nợ AR 22.000.000** đối ứng **Có revenue 20.000.000 và Có output tax 2.000.000**; theo điều kiện giá và mapping FI thực tế, có thể có nhiều dòng account khác nhau nhưng tổng Nợ/Có phải cân. Không hạch toán riêng Nợ AR thêm một lần cho thuế.

Viết gộp theo chứng từ để kiểm tra tổng Nợ = Có:

```text
A. Tại PGI
   Dr COGS                    12.000.000
      Cr Inventory                              12.000.000

B. Tại billing đã post FI
   Dr Customer AR             22.000.000
      Cr Revenue                                20.000.000
      Cr Output tax                              2.000.000

C. Tại incoming payment đã phân bổ đúng invoice
   Dr Bank / Bank clearing    22.000.000
      Cr Customer AR                            22.000.000
```

**Lưu ý báo cáo:** giá bán 20 triệu không có VAT; doanh thu và lãi gộp không lấy tổng thu tiền 22 triệu. Giá vốn phát sinh khi PGI trong luồng này, còn thuế/phải thu và doanh thu khi billing post FI; thanh toán chỉ làm giảm công nợ.

### 8.4. Bảng đối chiếu kết quả theo giai đoạn

| Thời điểm | Delivery PGI lũy kế | Billing qty lũy kế | Revenue đã post | AR còn open của ca | Tiền đã clear |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chỉ có sales order | 0 EA | 0 EA | 0 | 0 | 0 |
| Sau delivery nhưng **chưa PGI** | 0 EA | 0 EA | 0 | 0 | 0 |
| Sau PGI | 10 EA | 0 EA | 0 | 0 | 0 |
| Sau billing FI | 10 EA | 10 EA | 20.000.000 | 22.000.000 | 0 |
| Sau payment clearing đầy đủ | 10 EA | 10 EA | 20.000.000 | 0 | 22.000.000 |

Đơn vị tiền ở ba cột cuối là **VND**. Đây là bảng cho **một ca không có phát sinh khác**, không được so trực tiếp các số này với tổng AR của customer nếu khách còn hóa đơn khác.

### 8.5. Tự kiểm tra khi chỉ nhận một phần tiền

Nếu khách mới thanh toán **8.000.000 VND** và không có discount/write-off, thì số phải thu thực còn lại là **14.000.000 VND**. Tuy nhiên, cần đọc **cách posting**: với **partial payment**, invoice 22 triệu có thể vẫn open cùng một credit item 8 triệu; với **residual item**, invoice có thể cleared và còn một open item 14 triệu. Không dùng riêng cờ “cleared” của invoice gốc để kết luận không còn nợ.

## 9. Quy trình đối chiếu SD → MM → FI → AR từng bước

Khi nhận một yêu cầu “đơn đã giao, khách đã trả nhưng kế toán còn công nợ”, nên truy theo một đường có bằng chứng thay vì điều chỉnh ngay.

### 9.1. Bước 1: khóa phạm vi đối chiếu

Chọn **company code, sales organization, customer/payer, khoảng posting date, currency, material nếu cần**, đơn và những item bị tranh chấp. Ghi rõ đang đối chiếu **một order**, **một billing** hay **toàn bộ customer AR**. Nếu một order có nhiều billing hoặc nhiều payer, phải gom theo reference rõ ràng.

### 9.2. Bước 2: kiểm tra SD document flow

Từ sales order xem danh sách deliveries, goods issue, billing, cancellation, credit/debit memo và return. Với từng item, xác minh:

- **Ordered qty** so với **delivered qty đã PGI**, **returned qty**, **billed qty** và các item không liên quan billing.
- Lần PGI nào đã post, movement và reversal (nếu có); delivery chưa PGI phải được phân biệt.
- Billing nào đã post FI; billing nào bị **accounting block**, billing cancellation hoặc invoice chưa phát hành.
- Công ty, ngày chứng từ, ngày posting và currency của từng bước. Các ngày có thể nằm ở các kỳ khác nhau.

Ví dụ giao diện thường gặp: **VA03** để xem order, **VL03N** cho delivery, **VF03** cho billing và document flow; tùy hệ thống có ứng dụng Fiori tương ứng.

### 9.3. Bước 3: kiểm tra MM/FI ở PGI

Đọc material document liên quan outbound delivery, đối chiếu material, plant, valuation, storage location, batch, movement type và quantity. Mở accounting document hoặc universal journal khi có:

- **COGS debit** và **inventory credit** đúng giá trị định giá.
- Posting date và company code đúng kỳ/pháp nhân.
- Profit center/cost assignment đúng thiết kế; xử lý các trường hợp không phát sinh FI vì **non-valuated stock** hoặc luồng hàng không đi qua PGI chuẩn.

Không tự tạo chứng từ giá vốn thứ hai nếu goods issue đã post; nếu giá vốn không như dự kiến, phân tích giá định giá vật tư, valuation class, movement/account determination, price differences và các bút toán điều chỉnh hợp lệ.

### 9.4. Bước 4: kiểm tra billing và FI accounting transfer

Trong billing, đọc **amount, tax, payer, status, accounting reference**. Trong FI, đọc **customer line item**, các dòng **revenue/tax**, document date, posting date, company code và currency. Kiểm tra:

```text
Gross billed amount
= Net revenue-related billing values
  + output tax
  + surcharge/adjustment theo cấu hình
  - discount được thể hiện theo quy tắc pricing
  ± rounding và quy đổi tiền tệ

Total customer debit from billing
= Gross billed amount after lawful adjustments
```

Công thức chỉ mang tính khái niệm: điều kiện giá có thể **đã bao gồm discount vào net value** nên không được trừ chiết khấu hai lần. Đối chiếu từng dòng pricing và điều kiện tax, sau đó kiểm tra tổng accounting lines cân Nợ/Có.

### 9.5. Bước 5: đối chiếu công nợ và thanh toán

Từ billing → accounting → customer subledger, lọc đúng **customer/payer, company code, reference, clearing status**. Từ sao kê/biên nhận, tìm payment document và xác minh khoản đã ứng/clear vào invoice nào.

- Nếu bank đã tăng mà AR chưa giảm: tìm **unallocated incoming payment, suspense, bank clearing**, hoặc thanh toán ghi nhầm customer/company.
- Nếu AR đã giảm nhưng bank statement chưa khớp: kiểm tra **bank clearing** hoặc sao kê chưa import/matched; đừng ghi nhận thu tiền lần hai.
- Nếu hóa đơn ở một currency và tiền trả ở currency khác: so transaction/local currency, exchange rate và realized FX differences.
- Nếu payment ít hơn invoice: xác định partial payment, residual item, discount, deductions hay credit memo; đọc số dư thực tế tại ngày đối chiếu.

### 9.6. Bước 6: lưu bằng chứng và xác nhận kết luận

Lưu bộ chứng từ nguồn → đích, bản đối soát lượng và giá trị, ngày posting, các **exceptions** chưa xử lý, nhóm chịu trách nhiệm và hành động cần làm. Kết luận nên có dạng: “10 EA đã PGI theo material document ..., billing 10 EA đã post AR 22 triệu, thanh toán mới matched 8 triệu, còn 14 triệu open theo residual item ...” thay vì “SD sai FI”.

## 10. Ba phép đối soát cốt lõi

### 10.1. Đối soát số lượng SD–MM

```text
Net goods issued for the scope
= Sum(valid PGI qty)
  - Sum(valid GI reversals / returned qty theo loại nghiệp vụ)

Billed qty for delivery-related standard items
= Sum(invoice qty)
  - Sum(credit/cancellation qty theo ngữ cảnh)
```

Trong một luồng tiêu chuẩn **đã giao đủ và billing đủ**, lượng PGI ròng và billing ròng có thể cùng bằng 10 EA. Nếu khác nhau, không kết luận ngay là lỗi; có thể do **partial billing, timing difference, return, order-related billing, billing plan hoặc free-of-charge item**.

### 10.2. Đối soát giá trị SD billing–FI

```text
Billing gross after applicable adjustments
= Customer AR debit posted from billing
  (trong cùng company code, currency và chứng từ tham chiếu)

Billing net revenue components
= Tổng các FI revenue-related lines liên kết theo mapping
  (có thể nhiều tài khoản doanh thu/discount)
```

Đối chiếu thuế **riêng** với revenue, và cộng giá trị theo **document currency** trước khi quy đổi sang local currency; nếu conversion/rounding tạo sai khác nhỏ, áp dụng tolerance có phê duyệt thay vì tự xóa chênh.

### 10.3. Đối soát AR–Incoming payment

```text
AR open at cutoff
= AR posted from invoices
  - Payments allocated and cleared
  - Credit memos / other approved clearing effects
  + Residual/debit adjustments
  (điều chỉnh theo kỳ, currency, reversal và open-item logic)
```

Đối với quản lý chi tiết, dùng **line item open/cleared** và chứng từ clearing thay vì chỉ trừ tổng Dr/Cr từ một báo cáo G/L không được lọc đúng customer. Một giao dịch bank có thể tạo tiền nhận trước khi có tài khoản/đối tượng AR xác định.

## 11. Cut-off cuối kỳ: giao hàng, hóa đơn và tiền thu khác kỳ

Một tình huống cần kiểm tra kỹ trong kiểm toán:

| Ngày minh họa | Sự kiện | Có thể ghi nhận ở kỳ nào? |
| --- | --- | --- |
| **31/03/2027** | PGI 10 EA, material document và FI giá vốn | Kỳ tháng 3 theo posting date |
| **01/04/2027** | Billing tạo và FI accounting post | Kỳ tháng 4 đối với AR, revenue và tax trong luồng mẫu |
| **05/04/2027** | Ngân hàng nhận tiền | Kỳ tháng 4 đối với bank/bank clearing |
| **07/04/2027** | Customer payment được matched và cleared | Theo posting/clearing date thực tế |

Nếu kỳ tháng 3 có **COGS mà chưa có revenue**, phải phân tích nguyên nhân **billing timing, transfer-of-control/Incoterms, accrual/revenue recognition policy**, không tự đổi ngày PGI hay billing để ép khớp hai kỳ. Kế toán có thể cần xử lý dồn tích/ghi nhận theo chính sách doanh thu áp dụng; đây là công việc FI/CO có thẩm quyền, không được suy diễn một bút toán chuẩn từ bảng ví dụ.

Các mốc cần lưu: **document date, posting date, actual goods issue date, billing date, payment value date, clearing date, fiscal period**. Không dùng một ngày duy nhất thay cho tất cả các mốc.

## 12. Ngoại lệ nghiệp vụ phải nhận diện trước khi kết luận

| Ngoại lệ | Luồng chứng từ có thể khác | Cách kiểm tra |
| --- | --- | --- |
| **Partial delivery** | Một order tạo nhiều delivery và nhiều PGI | Tính tổng item đã PGI, giữ đúng batch và reference |
| **Billing split / collective billing** | Một delivery có thể tách billing theo partner/terms; nhiều delivery có thể gộp hóa đơn | Đối chiếu từng billing item và document flow, tránh đếm trùng |
| **Order-related billing** | Billing có thể dựa vào order, không chờ delivery/PGI | Kiểm tra item category, billing relevance và quy tắc ghi nhận |
| **Free-of-charge delivery** | Xuất hàng có thể có chi phí nhưng không có invoice doanh thu chuẩn | Kiểm tra loại item/billing và chi phí theo policy |
| **Return / credit memo** | Có return delivery, goods movement, credit memo và FI AR/revenue/tax adjustments | Đối chiếu quantity trả, trạng thái hàng, reason và reference hóa đơn |
| **Billing cancellation** | Billing và FI có thể được đảo nếu đã transfer accounting | Xác minh cancellation reference, reversal documents và kỳ |
| **GI reversal** | Reversal movement của PGI có thể đảo lượng/giá vốn | Kiểm tra material document đảo, tình trạng billing và điều kiện reversal trước thao tác |
| **Down payment** | Tiền ứng trước có thể vào special G/L/đối tượng khác trước billing | Đối chiếu ứng trước và clearing theo cấu hình FI-AR |
| **Intercompany** | Hai công ty liên quan có thể có billing nội bộ và FI mỗi company code | Đối chiếu từng pháp nhân, tax, customer/vendor và IC reconciliation |
| **Third-party/drop shipment** | Hàng chuyển thẳng từ NCC đến khách; có thể không có PGI kho của người bán | Đọc PO/vendor invoice, sales billing và account assignment riêng |
| **Revenue recognition / deferred revenue** | Doanh thu kế toán có thể khác ngày billing | Đối chiếu hợp đồng, performance obligation và journal từ engine liên quan |
| **Multi-currency** | Giá trị local currency và document currency khác | Kiểm tra exchange rate, realized/unrealized FX, rounding |
| **Payments on account** | Tiền đã ghi customer nhưng chưa ghép hóa đơn | Đối chiếu credit open item và invoice open item riêng |

**Nguyên tắc xử lý reversal:** cần xem **chứng từ phụ thuộc** đã tạo hay chưa (billing, credit, clearing, goods movement), sau đó chọn thứ tự đảo phù hợp thiết kế và phân quyền. Không xóa hay sửa trực tiếp dòng FI/MM để che một giao dịch SD sai.

## 13. Phân tích nguyên nhân theo triệu chứng

| Triệu chứng người dùng báo | Nơi kiểm tra đầu tiên | Nguyên nhân thường gặp / hướng xử lý |
| --- | --- | --- |
| “Đã giao nhưng không có giá vốn” | Delivery PGI status, material document, accounting document | Chưa PGI, non-valuated stock, lỗi định giá/movement/account determination hoặc nhìn sai company/date |
| “Đơn bán có giá trị nhưng không có FI” | SO status, delivery, billing status | Chưa đến billing hoặc billing chưa transfer accounting |
| “Có billing nhưng không thấy AR” | Accounting status của billing; FI document và payer | Accounting transfer error, billing block, FI posting period, partner/account determination |
| “Doanh thu đúng nhưng VAT sai” | Tax condition, tax code, tax base, billing FI lines | Sai tax determination, exemption, rounding, chứng từ điều chỉnh |
| “Giá vốn khác dự toán” | PGI valuation, material price control/ML, actual costs | Giá định giá khác cost estimate, chênh giá vật tư, kỳ kế toán |
| “Hóa đơn 22 triệu, FI chỉ 20 triệu” | AR line và revenue/tax lines | Đang so **net revenue** với **gross AR**; kiểm tra 2 triệu tax |
| “Tiền đã về nhưng invoice còn nợ” | Bank statement, FI payment, FBL5N/open items, clearing | Khoản tiền chưa allocated, partial payment, sai customer/ref/company |
| “Hóa đơn gốc cleared nhưng vẫn còn 14 triệu nợ” | Residual items/customer open items | Có residual item; phải cộng open balance mới, không chỉ xem invoice cũ |
| “Doanh thu và COGS lệch tháng” | Posting date PGI và FI billing, cut-off | Lệch kỳ logistics–billing; cần đánh giá nguyên tắc kế toán |
| “AR G/L khác báo cáo SD” | Company code/date/currency/status/cancellations và subledger | Sai phạm vi, billing chưa post, reversal/credit, manual FI entries |
| “Công nợ tăng gấp đôi” | Duplicate billing, FI reference, manual journal | Billing lặp hoặc ghi AR thủ công không đúng quy trình; không xóa thiếu kiểm soát |
| “Không đối trừ dù amount khớp” | Open items, assignment/reference, baseline due date, currency/tolerance | Sai reference, currency/amount, payer hoặc điều kiện automatic clearing |

Khi đề xuất sửa, ghi rõ **tài khoản hoặc master/config sai, chứng từ bị ảnh hưởng, người có quyền và tác động kỳ đã khóa**. Không điều chỉnh số dư G/L bằng bút toán bù khi nguyên nhân là billing chưa post hoặc payment chưa clear.

## 14. Tổ chức kiểm thử UAT liên phân hệ

Các ca sau là khung kiểm thử; mỗi case cần **đầu vào, thao tác, expected, actual, chứng từ tham chiếu, ảnh/chứng cứ và Pass/Fail**. Thiết kế dữ liệu để chỉ một biến số thay đổi trong mỗi bài kiểm tra.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| TC01 | SO 10 EA, price 2 triệu/EA, VAT giả định 10% | Pricing/billing basis net 20 triệu, VAT 2 triệu, gross 22 triệu |
| TC02 | Tạo delivery nhưng chưa PGI | Không đánh dấu đã xuất kho thực tế, không tự ghi COGS PGI |
| TC03 | PGI 10 EA có giá vốn 1,2 triệu/EA | Material document 10 EA; FI COGS Dr 12 triệu / inventory Cr 12 triệu trong luồng mẫu |
| TC04 | PGI chỉ 6/10 EA | Theo luồng delivery-related, còn 4 EA chưa xuất; billing quantity không tự thành 10 EA nếu chưa có căn cứ |
| TC05 | PGI bị reverse theo quy trình hợp lệ | Lượng PGI ròng và FI inventory/COGS được điều chỉnh bằng reversal có tham chiếu |
| TC06 | Billing 10 EA, đủ điều kiện accounting transfer | SD billing 22 triệu; FI AR Dr 22 triệu, revenue Cr 20 triệu, output tax Cr 2 triệu |
| TC07 | Billing tạo nhưng account determination revenue thiếu | Billing tồn tại nhưng chưa post FI thành công; log chỉ ra nguyên nhân |
| TC08 | Billing có payer khác sold-to nhưng hợp lệ | AR post cho đúng payer/BP và company code theo chứng từ |
| TC09 | Billing split do payment terms/partner | Nhiều billing được cộng đúng; không nhân đôi doanh thu hoặc AR |
| TC10 | Credit memo 2 EA hoặc phần giá trị được phê duyệt | Điều chỉnh AR/revenue/tax theo chính sách; có link hóa đơn gốc |
| TC11 | Cancellation billing đã post FI | Có chứng từ đảo thích hợp; doanh thu/thuế/AR net được cập nhật chính xác |
| TC12 | Payment đủ 22 triệu và cleared | Bank/bank clearing Dr, AR Cr; invoice không còn open theo quy tắc |
| TC13 | Payment 8 triệu theo partial payment | Số dư công nợ thực 14 triệu; xử lý open items đúng loại |
| TC14 | Payment 8 triệu theo residual item | Invoice có thể cleared, còn open residual 14 triệu |
| TC15 | Tiền vào bank nhưng chưa xác định invoice | Không báo invoice paid chỉ từ sao kê; còn khoản chưa matched hoặc suspense |
| TC16 | Thanh toán cho sai customer/company code | Phát hiện lệch open item/reconciliation và xử lý posting đúng thẩm quyền |
| TC17 | SO/delivery và billing rơi vào hai kỳ | Giữ posting dates đúng; giải thích lệch COGS/revenue theo kỳ |
| TC18 | Hàng xuất từ plant có valuation khác kỳ vọng | Kiểm tra valuation area, price control, FI amount và profit center |
| TC19 | Một sales order có hai delivery, hai billing | Đối chiếu item + document flow, tổng quantities và giá trị không đếm trùng |
| TC20 | Bán dịch vụ/order-related billing | Không ép có material document/PGI của hàng tồn; hạch toán theo loại nghiệp vụ |
| TC21 | Trả hàng sau khi khách đã thanh toán | Truy return, credit memo, refund/clearing, inventory và accounting liên quan |
| TC22 | Hóa đơn ngoại tệ, payment tỷ giá khác | FI ghi chênh lệch tỷ giá đã thực hiện theo cấu hình, balance đúng |
| TC23 | Open posting period bị khóa tại kỳ billing | Nhận diện posting error, không thay ngày tùy tiện để lách khóa kỳ |
| TC24 | Report SD billing khác customer AR | Khoanh vùng billing chưa post, credit/reversal, company/currency/cutoff hoặc FI manual posting |

### 14.1. Mẫu biên bản đối soát cho TC06 và TC12

```text
Scenario: SD-to-FI order-to-cash full reconciliation
Company code: 1000       Customer/payer: KH-00025
SO/item: SO-50001001/10  Material: FG-200  Quantity: 10 EA

Delivery/item: DN-80002001/<item>
PGI posting date: <ngày thực tế>
Material document: MAT-49001001
Expected PGI amount: 12.000.000 VND

Billing/item: BILL-90001001/<item>
Billing accounting document: FI-18001001
Expected revenue: 20.000.000 VND
Expected output VAT: 2.000.000 VND
Expected AR debit: 22.000.000 VND

Incoming payment document: PAY-14001001
Bank reference: <theo chứng cứ sao kê kiểm thử>
Clearing document/date: <trích từ FI customer line items>
Expected cash allocated: 22.000.000 VND
Expected open AR for this invoice: 0 VND

Actual / variances: <ghi số từ hệ thống, nguồn và ngày>
Evidence: <document flow, material doc, FI journal, customer items,
           clearing doc, bank statement>
Outcome: PASS / FAIL
```

Trong hệ thống thật, không suy ra movement type hoặc accounting document từ số mã minh họa; lấy trực tiếp các khóa chứng từ/đơn vị/năm tài chính trong từng môi trường.

## 15. Bài thực hành tự đối chiếu

**Đề bài:** Cũng là sales order **SO-50001001** với 10 EA, giá 2 triệu/EA, VAT 10% minh họa, giá vốn 1,2 triệu/EA. Kho mới **PGI 6 EA**, sau đó billing đúng **6 EA**; khách chuyển **5.000.000 VND** và người kế toán đã ghép thanh toán vào invoice. Giả định giá bán/vốn tính tuyến tính, không có chiết khấu hoặc hủy, payment được post trên cùng customer/currency.

Yêu cầu người học tự tính và chứng minh từ chứng từ:

1. Lượng còn trong order chưa PGI là bao nhiêu?
2. Doanh thu thuần, VAT, gross AR của 6 EA là bao nhiêu?
3. Giá vốn đã PGI và lợi nhuận gộp tương ứng là bao nhiêu?
4. Khoản nợ còn lại sau khi payment 5 triệu được allocated là bao nhiêu?
5. Nếu payment được ghi theo **partial payment** so với **residual item**, trạng thái invoice gốc khác nhau ra sao?

### 15.1. Tự đối chiếu

| Kết quả cần so | Công thức | Đáp án |
| --- | --- | ---: |
| Còn chờ PGI | 10 − 6 | **4 EA** |
| Net revenue của billing 6 EA | 6 × 2.000.000 | **12.000.000 VND** |
| Output VAT minh họa | 12.000.000 × 10% | **1.200.000 VND** |
| Gross AR từ billing | 12.000.000 + 1.200.000 | **13.200.000 VND** |
| COGS của 6 EA | 6 × 1.200.000 | **7.200.000 VND** |
| Lãi gộp của 6 EA | 12.000.000 − 7.200.000 | **4.800.000 VND** |
| Còn phải thu sau 5 triệu | 13.200.000 − 5.000.000 | **8.200.000 VND** |

**Đọc kết quả AR đúng bản chất:** ở **partial payment**, invoice 13,2 triệu có thể còn ở danh sách open cùng khoản credit 5 triệu; ở **residual item**, invoice có thể được clear và tồn một item mới 8,2 triệu. Trong cả hai trường hợp, tổng phải thu kinh tế là 8,2 triệu nếu không có adjustment khác.

**Ranh giới dữ liệu:** bài tập chỉ giả định billing 6 EA, không khẳng định doanh nghiệp nào cũng cấm billing vượt PGI; kết quả phù hợp luồng **delivery-related billing tiêu chuẩn** đã đặt trong đề.

## 16. Phân quyền, kiểm soát thay đổi và trách nhiệm đối soát

| Vai trò | Trách nhiệm chính | Bằng chứng |
| --- | --- | --- |
| **SD Sales/Billing** | Giá bán, document flow, billing relevance, billing status, hóa đơn/credit | SO, delivery, invoice, pricing và lỗi accounting transfer |
| **Warehouse / Logistics / MM** | Picking/PGI, material movements, batch, tồn và giá xuất | Material document, movement, reversal và inventory quantity |
| **FI/AR** | Billing accounting document, customer line items, payment, clearing, dunning | Journal, AR open/cleared report, payment/bank references |
| **CO / Controlling** | COGS, profit center, margin và các đối tượng phân tích nếu dùng | Báo cáo giá vốn/CO-PA và nguồn valuation |
| **Master data / Functional** | BP, material, tax/account determination và tích hợp | Change request, rule, transports/config version, UAT |
| **Internal control / Approver** | Kiểm soát kỳ, adjustments, cancellation, write-off | Lý do, người phê duyệt, reversal và dấu vết kiểm toán |

Với lỗi có ảnh hưởng số liệu: **ưu tiên sửa nguyên nhân ở chứng từ nguồn hoặc cấu hình**, thực hiện cancellation/reversal/clearing theo quy trình, và kiểm tra ảnh hưởng đến kỳ kế toán, thuế, tồn kho, báo cáo doanh thu và ngân hàng. Không sửa trực tiếp dữ liệu journal hay tự ghi thêm doanh thu/AR chỉ để làm hai báo cáo trùng nhau.

## 17. Tiêu chí nghiệm thu cuối bài

Một chuỗi SD–FI từ xuất hàng đến thu tiền chỉ được đánh giá đã đối soát đầy đủ khi có bằng chứng rằng:

1. **Order–delivery–PGI** xác định đúng quantity, material, plant, date và không có phát sinh logistics bị bỏ sót/đếm hai lần.
2. **PGI–FI** có material document và accounting/CO liên quan khi nghiệp vụ cần, phản ánh đúng giá trị tồn giảm và COGS.
3. **Billing–FI** có document flow cùng accounting reference, đối chiếu net revenue, tax, gross AR, payer, company code, currency và posting date.
4. **Payment–AR clearing** xác định được dòng tiền và invoice matched, khoản đã đối trừ, phần còn mở và các item residual/partial nếu có.
5. Các **return, credit memo, cancellation, reversal, multi-delivery và cross-period exceptions** được tổng hợp đúng scope, không làm sai kết quả ròng.
6. Mọi sai lệch có **mã chứng từ, số tiền, kỳ, nguyên nhân, nhóm xử lý, quyết định và chứng cứ sửa**, không chỉ có mô tả “không khớp”.
7. Nếu có giao dịch thu tiền qua **bank clearing**, cuối cùng có bước đối chiếu với sao kê/ngân hàng thật theo quy trình của tổ chức.

**Hồ sơ đầu ra cần lưu cho SAP_FUNCTIONAL:** sơ đồ O2C đã đối chiếu, bảng mapping chứng từ SD–MM–FI–AR, báo cáo quantities và values theo từng item, bảng chứng từ PGI/billing/payment, biên bản kỳ kế toán, ví dụ đối soát 10 EA và 6 EA, kết quả UAT và các phiếu xử lý sai lệch. Hồ sơ này giúp xác định chính xác giao dịch đã đi tới bước nào, số liệu nào đã hạch toán và trách nhiệm xử lý tại phân hệ nào.
