# Đối chiếu thuế và số tiền quy đổi giữa chứng từ nguồn với chứng từ kế toán

## 1. Mục tiêu và bối cảnh nghiệp vụ

Trong **SAP Functional**, một số tiền trên chứng từ nguồn có thể được hiển thị bằng ngoại tệ, được tính thuế theo điều kiện giá và sau đó được ghi nhận vào **FI (Financial Accounting)** bằng nhiều loại tiền tệ. Số trên hóa đơn bán hàng, hóa đơn mua hàng và bút toán kế toán có thể khác nhau ở một vài trường mà vẫn đúng, nếu khác biệt được giải thích bằng **cơ sở tính thuế, tỷ giá, ngày quy đổi, đơn vị tiền, quy tắc làm tròn và phạm vi hạch toán**. Ngược lại, hai chứng từ có tổng tiền bằng nhau chưa đủ bảo đảm thuế và doanh thu/chi phí đã vào đúng tài khoản.

Bài thuộc chương **Thuế và ngoại tệ**, gắn với phạm vi SAP_FUNCTIONAL: cấu hình, kiểm chứng các quy trình tài chính, mua hàng (MM), bán hàng (SD), kiểm soát chi phí (CO) và các nghiệp vụ liên phân hệ để phát hiện sai lệch dữ liệu chủ, chứng từ và bút toán. Trọng tâm là **đối chiếu chứng từ**, không phải xác định thuế suất pháp lý của một quốc gia.

Sau bài học, người học có thể:

1. Truy số liệu từ **billing document, supplier invoice, FI source document** sang accounting document theo số chứng từ, item, kỳ và mã công ty.
2. Phân biệt **tax base**, **tax amount**, **gross amount**, **tax code** và **tax account**, bao gồm thuế được khấu trừ, không được khấu trừ hoặc khấu lưu trong phạm vi phù hợp.
3. Phân biệt **document/transaction currency**, **company code/local currency**, **group/parallel currency**, ngày tỷ giá và tỷ giá áp dụng tại từng điểm nghiệp vụ.
4. Tính kiểm tra giá trị quy đổi, chênh lệch làm tròn và chênh lệch tỷ giá; nhận diện chênh lệch hợp lệ và sai lệch cần sửa.
5. Xây dựng sổ đối chiếu SD–FI, MM–FI và FI–FI có chứng cứ rõ, có tiêu chí nghiệm thu và ca kiểm thử UAT.

**Giới hạn áp dụng:** Thuế suất, loại thuế, điều kiện xuất hóa đơn, thời điểm xác định nghĩa vụ thuế, cách quy đổi và báo cáo thuế phụ thuộc **quốc gia, thời kỳ, tính chất giao dịch và cấu hình hệ thống**. Các tỷ lệ thuế trong ví dụ sau đây là **giả định học tập**, không phải tuyên bố mức thuế hiện hành của Việt Nam hay bất kỳ nước nào. Tên transaction/app, cấu trúc accounting document, mã trường và thuật toán rounding phụ thuộc SAP ECC hoặc S/4HANA, tax procedure và phạm vi triển khai.

## 2. Chứng từ nguồn, chứng từ kế toán và khóa liên kết

### 2.1. Các nguồn phát sinh và câu hỏi kiểm chứng

| Nguồn nghiệp vụ | Chứng từ gốc điển hình | Chứng từ FI liên quan | Câu hỏi |
| --- | --- | --- | --- |
| **SD – bán hàng** | Sales order, delivery, billing document và pricing conditions | FI customer receivable, revenue, output tax; chứng từ hủy/credit nếu có | Giá trị chịu thuế, thuế đầu ra và tổng phải thu đã post đúng chưa? |
| **MM – mua hàng** | PO, goods receipt, supplier invoice/invoice verification | FI payable, GR/IR, input tax, inventory/expense/price difference theo cấu hình | Thuế mua vào, số phải trả và giá mua/GR-IR có khớp đúng nguồn không? |
| **FI – nghiệp vụ trực tiếp** | G/L document, vendor/customer invoice hoặc bút toán khác | Accounting document chính là chứng từ được post | Tax code, base, tài khoản và local currency được ghi nhận thế nào? |
| **Thanh toán/bù trừ** | Incoming/outgoing payment, clearing | Bank, customer/vendor clearing, realized FX difference nếu phát sinh | Chênh tỷ giá thanh toán khác số thuế gốc ra sao? |
| **Điều chỉnh** | Credit memo, debit memo, cancellation/reversal | FI correction documents | Số thuế và giá trị nguồn được giảm/tăng đúng chiều, đúng chứng từ tham chiếu không? |

Không ghép chứng từ chỉ vì cùng khách hàng và cùng số tiền. Cần giữ **company code, fiscal year, document number, document item, reference, source document/item, posting date, document date và reversal/clearing reference**. Có thể một hóa đơn tạo nhiều dòng FI; nhiều lần thanh toán cùng bù trừ một hóa đơn; hoặc nhiều nguồn được xử lý theo batch. Khi tổng hợp, phải biết quan hệ **một–một, một–nhiều hoặc nhiều–một** thực tế.

### 2.2. Ba tầng số tiền

| Tầng | Thành phần | Mục đích |
| --- | --- | --- |
| **Nguồn giao dịch** | Số lượng, giá, chiết khấu, phí, tax code, currency và tax base trên hóa đơn | Chứng minh khách hàng/nhà cung cấp được tính bao nhiêu |
| **Tính thuế/pricing** | Điều kiện giá, base chịu thuế, tỷ lệ hoặc công thức thuế, quy tắc làm tròn, tài khoản/loại thuế | Giải thích thuế được xác định bằng cách nào |
| **Kế toán FI** | Dòng khách hàng/nhà cung cấp, doanh thu/chi phí/GR-IR, tax line, các amount in document/local/parallel currency | Chứng minh số tiền được ghi vào sổ nào, kỳ nào và bằng tiền tệ nào |

**Điều kiện đối chiếu cơ bản:** Tổng tiền theo **document currency** và số tiền ghi nhận ở các dòng FI cùng currency có thể kiểm tra cân bằng trong phạm vi chứng từ; số tiền theo **local currency** phải kiểm tra độc lập với tỷ giá và quy tắc quy đổi. Không lấy tổng local currency chia cho tổng document currency của mọi dòng để suy ra chắc chắn một tỷ giá, vì tài liệu có thể có giá trị từ những ngày/luồng định giá khác nhau, chênh làm tròn và giao dịch đặc biệt.

### 2.3. Luồng chứng từ khái quát

~~~mermaid
flowchart TD
    A["Nguồn: SD billing / MM supplier invoice / FI invoice"] --> B["Giá trị, currency, tax code, tax base, tax amount"]
    B --> C["Pricing / tax procedure / country-specific rules"]
    C --> D["Posting: FI accounting document"]
    D --> E["Document currency amounts"]
    D --> F["Local và parallel currency amounts"]
    D --> G["Tax account, revenue/expense/GR-IR, AR/AP"]
    E --> H["Đối chiếu số gốc và tổng chứng từ"]
    F --> I["Kiểm tra tỷ giá, ngày, factor và rounding"]
    G --> J["Đối chiếu thuế và phân loại tài khoản"]
    H --> K["Giải trình chênh lệch theo nguồn"]
    I --> K
    J --> K
    K --> L["Nếu cần: correction / reversal / credit / repost có phê duyệt"]
~~~

Đối với hệ thống S/4HANA, **Universal Journal** có thể là nguồn giá trị kế toán cho nhiều loại tiền tệ; trong hệ thống ECC, cách lưu và báo cáo FI khác. Có thể dùng hiển thị accounting document và các nguồn tax line được hệ thống hỗ trợ; không giả định một bảng dữ liệu hay app duy nhất chứa đầy đủ mọi dòng thuế của mọi loại chứng từ.

## 3. Phân tích thuế đúng trước khi quy đổi ngoại tệ

### 3.1. Xác định tax base và tax amount

Thuế không được tính chỉ từ tổng hóa đơn. Phải xác định **base chịu thuế** theo giao dịch, điều kiện giá, tax code và tax procedure:

- **Giá trước thuế:** xác định giá trị hàng/dịch vụ chịu thuế trước khi áp dụng khoản thuế liên quan.
- **Chiết khấu và phụ phí:** kiểm tra khoản nào làm thay đổi tax base, khoản nào thuộc diện không chịu thuế hoặc được tính riêng.
- **Thuế bao gồm trong giá (tax-inclusive):** cần tách thuế từ gross theo công thức áp dụng và quy tắc làm tròn.
- **Thuế cộng thêm vào giá (tax-exclusive):** xác định tax base rồi tính thuế và cộng vào gross.
- **Nhiều mã/mức thuế:** tách từng dòng/bucket; cùng một invoice có thể có hàng chịu thuế, miễn/không chịu thuế hoặc các tax codes khác nhau.
- **Thuế đầu vào không được khấu trừ:** có thể cấu thành chi phí/giá trị tài sản theo thiết kế thay vì toàn bộ ghi vào tài khoản thuế khấu trừ.
- **Withholding tax (thuế khấu lưu):** có logic về đối tượng, base, thời điểm tính và bù trừ riêng; không gộp máy móc vào VAT đầu vào/đầu ra.

Với **một dòng tax-exclusive** và giả định một thuế suất phần trăm đơn giản:

~~~text
Tax base = giá trị ròng hợp lệ chịu thuế
Tax amount = Tax base x tax rate
Gross amount = Tax base + Tax amount
~~~

Với **tax-inclusive** và giả định thuế đơn giản duy nhất:

~~~text
Tax base = Gross amount / (1 + tax rate)
Tax amount = Gross amount - Tax base
~~~

Các công thức trên là cách kiểm tra số học **trước khi xét cấu hình làm tròn, giá chứa nhiều loại thuế, chiết khấu, thuế tính trên thuế hoặc điều kiện đặc thù**. Trong hệ thống thật, lấy **base và tax line theo tax code/condition** làm chuẩn kiểm tra thay vì ép số tổng chia cho một tỷ lệ.

### 3.2. Kiểm tra nguồn xác định thuế

| Yếu tố | Vị trí/nguồn cần khảo sát | Sai lệch thường gặp |
| --- | --- | --- |
| **Tax code** | Dòng chứng từ, company code/country, loại giao dịch | Mã đầu vào dùng nhầm đầu ra, mã miễn thuế bị thay |
| **Tax procedure / condition** | Cấu hình quốc gia, pricing và công thức tính | Sai base, rate, thứ tự điều kiện hoặc rounding |
| **Business partner** | Khách hàng/nhà cung cấp, mã thuế và phân loại thuế nếu áp dụng | Thiếu thông tin làm thuế xác định sai |
| **Material / service** | Tax classification và bản chất hàng/dịch vụ | Áp sai mức thuế hoặc tax determination |
| **Ngày tính thuế** | Tax date/document/posting date theo thiết kế | Dùng phiên bản rate sai kỳ có hiệu lực |
| **Tax jurisdiction / nơi phát sinh** | Địa bàn tính thuế nếu giải pháp áp dụng | Tax line về sai jurisdiction hoặc nghĩa vụ |
| **Account determination** | Tax account, tax code, G/L, valuation tùy quy trình | Số thuế đúng nhưng hạch toán sai tài khoản |
| **Non-deductible / withholding** | Quy tắc phân bổ, loại tax, đối tượng thanh toán | Sai chi phí, phải trả hoặc thuế phải nộp |

Với SD, tax condition và pricing procedure giúp giải thích số thuế trên **billing document**. Với MM, **tax code và invoice verification** gắn với hóa đơn nhà cung cấp; GR/IR và chênh giá có thể làm cấu trúc FI phức tạp hơn nguồn mua hàng. Với FI invoice trực tiếp, tax code và cơ chế automatic tax calculation quyết định các tax line. Khi có chênh, truy **đúng chứng từ nguồn, condition và account determination**, không chỉ nhìn tổng VAT trên màn hình báo cáo.

### 3.3. Vì sao thuế hợp lệ có thể lệch vài đơn vị tiền?

Giả định một chứng từ có ba dòng chịu **10% thuế minh họa**, đơn vị **EUR**, hệ thống **làm tròn nửa lên hai chữ số thập phân (round half up) cho từng dòng**:

| Dòng | Tax base EUR | Thuế chưa làm tròn | Thuế sau làm tròn |
| --- | ---: | ---: | ---: |
| 1 | 14,95 | 1,495 | 1,50 |
| 2 | 24,95 | 2,495 | 2,50 |
| 3 | 35,05 | 3,505 | 3,51 |
| **Tổng** | **74,95** | **7,495** | **7,51** |

Nếu **chỉ làm tròn một lần ở cấp tổng**, 74,95 × 10% = 7,495 EUR, sau rounding thành **7,50 EUR**. Chênh **0,01 EUR** giữa hai phương án là hệ quả có thể xảy ra do **vị trí làm tròn**, không tự kết luận chứng từ sai thuế. Kết quả thật phải theo tax procedure, currency decimal settings, quy tắc rounding và phân bổ rounding difference của hệ thống.

**Cảnh báo kiểm chứng:** Một khoản chênh vài cent có thể hợp lệ; một khoản chênh cùng độ lớn cũng có thể do sai tax code hoặc dòng thuế bị ghi thiếu. Cần xác định nguyên nhân qua **tax base từng dòng, rounding method, tax line và chênh lệch được ghi nhận**, không tự áp tolerance bất kỳ.

## 4. Tính tiền quy đổi: currency, exchange rate và thời điểm

### 4.1. Các loại tiền tệ cần phân biệt

| Khái niệm | Ý nghĩa | Điểm đối chiếu |
| --- | --- | --- |
| **Document/transaction currency** | Đồng tiền trên giao dịch hoặc hóa đơn nguồn (EUR, USD...) | Đối chiếu net, tax, gross của chứng từ với các dòng FI theo document currency |
| **Company code/local currency** | Tiền tệ sổ sách ở cấp company code | Đối chiếu số ghi nhận vào sổ và quy tắc tỷ giá của chứng từ FI |
| **Group / parallel currency** | Các đồng tiền kế toán bổ sung cho báo cáo tập đoàn hoặc mục đích khác | Xác minh currency type, amount và quy tắc chuyển đổi riêng |
| **Tax reporting currency** (nếu giải pháp có) | Đồng tiền dùng khai báo/tổng hợp thuế theo yêu cầu địa phương | Không mặc định luôn bằng document currency hay mọi parallel currency |
| **Clearing/payment currency** | Đồng tiền thanh toán hoặc bù trừ công nợ | Phân biệt biến động công nợ và chênh tỷ giá sau hóa đơn |

Một invoice bằng EUR và company code VND có thể lưu đồng thời **giá trị EUR** trên chứng từ gốc và **VND** trên sổ. Trong triển khai có parallel currencies, còn có thể có thêm amount theo currency type thứ ba. **Không cộng những cột khác currency** và không xem khác nhau về giá trị số học giữa các cột là sai lệch.

### 4.2. Tỷ giá không chỉ là một con số

Để tính lại cần lưu đủ **from currency, to currency, exchange-rate type, effective date, translation date, exchange-rate factors, quotation method và rate value**. Hệ thống có thể dùng direct quotation hoặc indirect quotation, tỷ lệ theo **1/10/100 đơn vị ngoại tệ** và các hệ số quy đổi; không lấy một tỷ giá thấy trên màn hình rồi nhân trực tiếp khi chưa kiểm tra định nghĩa.

Với giả định **direct quote 1 EUR = 27.000 VND**, không có factor và làm tròn VND đến số nguyên trong ví dụ:

~~~text
Số tiền VND = Số tiền EUR × 27.000
Số tiền EUR = Số tiền VND / 27.000
~~~

Nếu sử dụng báo giá nghịch đảo, factor khác 1 hoặc cặp tiền gián tiếp qua đồng trung gian, phép tính phải áp dụng đúng thông số của hệ thống. Kết quả có thể được làm tròn theo **decimal places của currency và từng bước hạch toán**.

### 4.3. Nhiều ngày và tỷ giá trong cùng hành trình chứng từ

| Thời điểm | Nghiệp vụ | Vấn đề cần kiểm tra |
| --- | --- | --- |
| **Order/pricing date** | Xác định giá, chiết khấu hoặc quy đổi giá tham chiếu | Pricing conditions có dùng tỷ giá để ra giá bán không? |
| **Billing/invoice date** | Lập hóa đơn nguồn và tax determination | Tax date, nguồn thuế và số amount in document currency có hiệu lực đúng không? |
| **FI translation/posting date** | Chuyển amount sang local/parallel currency khi post | Exchange-rate type, translation date, override rate, currency factors, kỳ ghi sổ |
| **Payment/clearing date** | Thanh toán và bù trừ công nợ | Có realized exchange difference, bank fee, partial payment hoặc residual item không? |
| **Period-end valuation date** | Đánh giá lại khoản mục ngoại tệ còn mở khi phù hợp | Unrealized FX valuation/reversal và kỳ được post theo chính sách kế toán |

Một **billing document** có thể dùng tỷ giá trong pricing khác tỷ giá **FI posting**, tùy loại giao dịch và thiết lập truyền tỷ giá. Nếu chênh VND, phải so **cùng loại số tiền và cùng mục đích tỷ giá**. Không sửa doanh thu/thuế chỉ vì giá trị VND trong bảng pricing và giá trị VND trên FI khác nhau, trừ khi cấu hình và quy tắc nghiệp vụ yêu cầu hai giá trị phải bằng nhau.

### 4.4. Phân biệt ba nguồn chênh lệch

1. **Chênh lệch dịch tỷ giá ở thời điểm ghi sổ:** hai bước dùng rate/date khác nhau; document currency có thể giữ nguyên. Có thể là hợp lệ hoặc lỗi tùy hợp đồng, quy tắc tỷ giá kế toán và cấu hình.
2. **Chênh lệch làm tròn/decimal:** các dòng thuế hoặc dòng kế toán được làm tròn trước hoặc sau khi cộng; kiểm tra số lẻ, precision, currency decimals và allocation of rounding.
3. **Exchange gain/loss sau ghi nhận công nợ:** phát sinh khi bù trừ hoặc đánh giá lại các khoản ngoại tệ, thường **không phải thay đổi thuế của hóa đơn gốc**. Nếu luật thuế của nghiệp vụ có quy định riêng về tái xác định tiền thuế, phải khảo sát chức năng localization tương ứng.

**Lưu ý:** Tỷ giá kế toán, tỷ giá thanh toán ngân hàng và tỷ giá tính thuế có thể khác loại, khác thời điểm theo quy định từng nước. SAP Functional phải xác minh chính sách/thiết kế đã được phê duyệt trước khi chấp nhận hoặc xử lý một chênh lệch.

## 5. Quy trình đối chiếu từ nguồn đến FI theo từng bước

### Bước 1 — Chốt phạm vi và kỳ đối chiếu

Xác nhận **company code, country/tax procedure, fiscal year/period, loại giao dịch, khách hàng/nhà cung cấp, currency, material/service** và điều kiện nghiệp vụ. Phân biệt chứng từ **đang nháp, đã post, đã hủy, có credit/debit memo, đã thanh toán**. Chỉ đối chiếu những chứng từ ở cùng trạng thái và tập hợp nghĩa vụ cần so.

### Bước 2 — Truy đúng chuỗi chứng từ

Ghi **source document number + item**, accounting document number + company code + fiscal year, **reference/assignment**, trạng thái posting và chứng từ đảo/hủy. Một SD billing có thể bị chặn chuyển FI; một MM invoice có thể bị block thanh toán nhưng đã ghi sổ, tùy tình huống; đừng đồng nhất **chứng từ đã tạo** với **chứng từ đã hạch toán**.

### Bước 3 — Chốt amount nguồn theo document currency

Đọc **net amount, tax base theo tax code, tax amount, gross amount, discounts/charges và currency**. Phân loại riêng các dòng chịu thuế, không chịu thuế, thuế đặc biệt, withholding, làm tròn hoặc tạm ứng. Kiểm tra dấu của credit memo và các dòng điều chỉnh.

### Bước 4 — Tính lại thuế theo từng tax bucket

Với mỗi **tax code hoặc nhóm điều kiện**, so tax base, rate, tax amount trên nguồn với FI tax line. Kiểm tra rule tính thuế, vị trí làm tròn, nội tệ báo cáo thuế, tax account và khoản thuế không được khấu trừ nếu có. Với tax-inclusive, không cộng một lần nữa thuế đã nằm trong gross.

### Bước 5 — Đối chiếu các currency song song

Lấy amounts trên FI theo **document currency**, **company code currency** và từng **parallel currency type** cần dùng. Tính lại với rate, factor, quotation và translation date của chứng từ, sau đó giải thích sai khác do rounding hoặc tỷ giá nguồn khác tỷ giá FI. Không so EUR trên billing với VND FI mà quên quy đổi.

### Bước 6 — Đối chiếu tài khoản, số dư và kỳ hạch toán

Kiểm tra **AR/AP**, **revenue/expense**, **GR/IR**, **input/output tax**, các khoản **price difference**, thuế không được khấu trừ, withholding và **FX gain/loss** theo sự kiện thực tế. Với một invoice FI đơn giản, tổng Nợ và Có phải cân theo document currency và các amounts liên quan theo nguyên tắc của hệ thống; tuy nhiên **không bắt buộc một dòng nguồn tương ứng một dòng FI**.

### Bước 7 — Điều tra và xử lý chênh lệch có kiểm soát

Lập bảng chênh: **số tiền kỳ vọng − số đã post**, tách **document currency** và **local currency**, ghi nguyên nhân cụ thể, số chứng từ, owner và hành động. Chỉ điều chỉnh qua **correction document, reversal/rebill, tax adjustment hoặc quy trình được phê duyệt** phù hợp. Sau xử lý, đối chiếu chứng từ mới cùng bản ghi gốc và số tiền ròng, không xóa mất dấu vết.

### 5.1. Mẫu sổ đối chiếu

| Trường | Gợi ý ghi nhận | Ý nghĩa |
| --- | --- | --- |
| Company code, fiscal year, period | C100 / 2027 / 03 | Chốt phạm vi pháp nhân/kỳ |
| Source type / doc / item | SD billing / INV-DEMO-01 / 10 | Khóa của dòng nghiệp vụ |
| FI document / item | ACCT-DEMO-01 / các dòng liên quan | Khóa của chứng từ hạch toán |
| Tax code / rate / tax jurisdiction | Mã và điều kiện thực tế | Truy nguyên tax determination |
| Tax base / tax amount / gross | Số và **currency** nguồn | Đối chiếu giá trị nghĩa vụ |
| Rate type, translation date, rate/factor | Theo FI và nguồn | Giải thích quy đổi |
| Document amount / local amount | Ghi riêng, theo chiều Nợ/Có | Không cộng sai hai đơn vị tiền |
| GL / posting key / tax account | Theo accounting document | Xác định phân loại kế toán |
| Reversal / credit / clearing document | Số tham chiếu nếu có | Xác định giá trị ròng đã ghi nhận |
| Difference / reason / owner / evidence | Số, phân loại, hành động | Đóng hồ sơ kiểm soát |

Các mã **DEMO** chỉ là nhãn bài học, không phải số chứng từ SAP thật. Khi lấy báo cáo thực tế, phải phân biệt **document header vs item**, **tax item vs revenue/expense line**, và currency type để tránh join nhân số tiền lên nhiều lần.

## 6. Ví dụ 1 — SD billing bằng EUR, ghi sổ FI bằng VND

### 6.1. Dữ liệu giả lập

Một công ty bán dịch vụ cho khách hàng, lập hóa đơn **EUR**, ghi sổ theo đồng tiền company code là **VND**:

- Billing document **BILL-DEMO-001**, nguồn doanh thu duy nhất, **net 1.000,00 EUR**.
- Một mức **thuế đầu ra giả định 10%** trên toàn bộ net, **tax-exclusive**, được cấu hình hợp lệ cho ví dụ.
- **Tax base 1.000,00 EUR**, **tax 100,00 EUR**, **gross receivable 1.100,00 EUR**.
- FI posting dùng tỷ giá giả định **1 EUR = 27.000 VND**, không có hệ số tỷ giá khác, không chiết khấu, không khoản làm tròn ngoài quy tắc đã nêu.
- Toàn bộ invoice được hạch toán trong một kỳ; chưa có payment, credit memo, withholding hoặc khoản thuế không được ghi nhận riêng.

### 6.2. Đối chiếu số tiền từ nguồn đến FI

| Khoản mục | Nguồn EUR | Phép quy đổi | Kế toán VND |
| --- | ---: | --- | ---: |
| Doanh thu chưa thuế | 1.000,00 | 1.000 × 27.000 | **27.000.000** |
| Thuế đầu ra | 100,00 | 100 × 27.000 | **2.700.000** |
| Phải thu khách hàng | 1.100,00 | 1.100 × 27.000 | **29.700.000** |

Trong **mô hình đơn giản này**, bút toán kiểm tra theo giá trị VND:

| Dòng FI | Nợ VND | Có VND | Vai trò |
| --- | ---: | ---: | --- |
| Customer accounts receivable | **29.700.000** | – | Tổng phải thu |
| Revenue | – | **27.000.000** | Doanh thu chưa thuế |
| Output tax payable | – | **2.700.000** | Thuế đầu ra |
| **Tổng** | **29.700.000** | **29.700.000** | Cân bằng |

Ở **document currency EUR**, tổng Nợ/Có tương ứng là **1.100,00 EUR** mỗi bên. Kết quả đúng nếu tax code, tax base, tỷ giá và account determination thực tế trùng giả định. Ở hệ thống thực, có thể có nhiều revenue lines, các điều kiện giá và tax lines; khi đó đối chiếu ở cấp **nhóm tài khoản và tax code**.

### 6.3. Chênh do tỷ giá dùng khác ngày

Giả sử một **báo cáo định giá nguồn để tham chiếu** dùng **26.900 VND/EUR**, còn FI posting được phép dùng **27.000 VND/EUR**. Nếu cùng các amount EUR:

| Khoản mục | Quy đổi tại 26.900 | FI tại 27.000 | FI lớn hơn |
| --- | ---: | ---: | ---: |
| Net 1.000 EUR | 26.900.000 | 27.000.000 | **100.000 VND** |
| Tax 100 EUR | 2.690.000 | 2.700.000 | **10.000 VND** |
| Gross 1.100 EUR | 29.590.000 | 29.700.000 | **110.000 VND** |

**Document currency vẫn khớp 1.000/100/1.100 EUR.** Chênh **110.000 VND** giữa hai phương pháp quy đổi là **đối tượng cần giải trình** bằng rate type, translation date, billing-to-accounting interface và chính sách áp dụng; chỉ kết luận hợp lệ sau khi xác nhận cấu hình thực sự cho phép hai tỷ giá. Nếu thiết kế bắt buộc chuyển nguyên rate từ nguồn sang FI, đây có thể là lỗi cấu hình hoặc truyền dữ liệu.

### 6.4. Thanh toán sau ngày hóa đơn

Giả sử hóa đơn EUR **1.100,00** ở trên được thanh toán đủ **EUR 1.100,00** trong một lần, tỷ giá clearing hợp lệ **27.200 VND/EUR**, không có phí ngân hàng và không có các nghiệp vụ đánh giá lại ảnh hưởng số dư cần xử lý:

~~~text
Giá trị công nợ lúc invoice:  1.100 × 27.000 = 29.700.000 VND
Giá trị thanh toán:           1.100 × 27.200 = 29.920.000 VND
Chênh tỷ giá thực hiện:                     +220.000 VND
~~~

Với bên bán, ví dụ này thể hiện **lãi tỷ giá đã thực hiện 220.000 VND** khi clearing công nợ, tùy cách post ngân hàng, clearing và account determination. **Không cộng 220.000 VND vào VAT gốc 2.700.000 VND** và không tự sửa hóa đơn thuế đã phát hành chỉ vì tỷ giá payment khác. Nếu quốc gia/loại giao dịch có quy định điều chỉnh thuế riêng, phải kiểm tra điều kiện pháp lý và quy trình localization cụ thể.

## 7. Ví dụ 2 — MM supplier invoice, thuế đầu vào và GR/IR

### 7.1. Dữ liệu giả lập độc lập

Nhà cung cấp gửi một hóa đơn mua nguyên liệu **USD**, theo purchase order và goods receipt đã có:

- Supplier invoice **MMINV-DEMO-002**, **net 500,00 USD**.
- Thuế đầu vào giả định **10%**, toàn bộ đủ điều kiện khấu trừ trong tình huống học tập: **50,00 USD**.
- Gross supplier payable = **550,00 USD**.
- Tỷ giá ở thời điểm invoice FI là **1 USD = 25.000 VND**.
- Trước đó, goods receipt/GR-IR đã ghi nhận một khoản **12.400.000 VND**, tương ứng giao dịch mua 500 USD được xử lý tại tỷ giá tham chiếu **24.800 VND/USD** theo thiết kế giả định.
- **Giả định riêng cho minh họa bút toán:** toàn bộ chênh giá/quy đổi **100.000 VND** ở bước invoice được hạch toán vào một tài khoản chênh lệch, không phân bổ lại tồn kho. Không có thêm chi phí vận chuyển, thuế không được khấu trừ, chiết khấu hay chênh khác.

### 7.2. Đối chiếu hóa đơn và số tiền FI

| Dòng nguồn | Amount USD | Quy đổi tại 25.000 | Amount VND |
| --- | ---: | --- | ---: |
| Giá mua chưa thuế | 500,00 | 500 × 25.000 | **12.500.000** |
| Thuế đầu vào | 50,00 | 50 × 25.000 | **1.250.000** |
| Công nợ phải trả | 550,00 | 550 × 25.000 | **13.750.000** |
| GR/IR đang chờ clearing từ lúc GR | – | Giá trị sổ trước đó | **12.400.000** |
| Chênh giữa net invoice local và GR/IR giả định | – | 12.500.000 − 12.400.000 | **100.000** |

Trong **một cách ghi nhận minh họa** theo giả định đã nêu:

| Dòng FI khi invoice | Nợ VND | Có VND |
| --- | ---: | ---: |
| GR/IR clearing | **12.400.000** | – |
| Input tax được khấu trừ | **1.250.000** | – |
| Price/exchange difference theo account determination giả định | **100.000** | – |
| Vendor accounts payable | – | **13.750.000** |
| **Tổng** | **13.750.000** | **13.750.000** |

**Phân biệt hai vấn đề:** thuế đầu vào **1.250.000 VND** bắt nguồn từ **50 USD tax** và tỷ giá invoice; còn **100.000 VND** liên quan chênh giữa **giá trị ròng của hóa đơn** với **GR/IR ghi nhận trước đó**. Hai khoản khác bản chất, không được nhập chung vào tài khoản VAT. Nếu doanh nghiệp dùng moving average price, material ledger hoặc có tồn còn sẵn để điều chỉnh giá, kết quả thực tế có thể phân bổ chênh vào inventory/price difference theo quy tắc hệ thống. Phải đối chiếu **accounting document đã post**, không áp dụng cứng bảng giả định này.

Với invoice mua hàng thực tế, cần kiểm tra thêm:

- PO item và GR/IR open quantity/value; trường hợp nhận nhiều đợt hoặc hóa đơn từng phần.
- Tax code và tax determination tại MIRO/supplier invoice, điều kiện được khấu trừ.
- Invoice price/quantity difference, exchange rate difference, tolerance/block, credit memo hoặc reversal.
- Bản chất account assignment: stock material, consumption, asset, service hoặc cost center; không phải mọi invoice đều đi qua một GR/IR giống ví dụ.
- Thuế đầu vào không được khấu trừ: phần đó có thể vào cost/asset theo cấu hình, vì thế dòng tax G/L có thể thấp hơn số thuế hiển thị trên invoice.

## 8. Phân biệt sai lệch thực và sai lệch do cách so sánh

| Quan sát | Có thể là bình thường khi... | Khi nào cần điều tra |
| --- | --- | --- |
| Tax amount nguồn và FI khác **0,01 EUR** | Quy tắc rounding per-line so với total và allocation được thiết kế | Không giải thích được bằng tax base, rounding hay condition |
| Billing net EUR khớp nhưng local VND khác | Source pricing rate khác FI posting rate theo quy tắc được duyệt | Bắt buộc cùng tỷ giá nhưng interface/override dùng rate sai |
| Công nợ thanh toán bằng VND lớn hơn công nợ ban đầu | Có realized FX gain/loss tại clearing, không thay invoice gốc | Không có dòng FX difference hoặc còn công nợ sai |
| Thuế FI thấp hơn tax line nhà cung cấp | Có non-deductible tax phân bổ vào cost hoặc cách xử lý đặc thù | Tax code sai, thiếu thuế hoặc tax account mapping sai |
| MM invoice net khác GR/IR value | GR và invoice dùng rate/price khác; chênh được post đúng tài khoản | Ghi trùng hóa đơn, sai PO/GR, sai valuation hoặc thiếu difference |
| Tổng local FI có lẻ khác tổng từng dòng nguồn sau quy đổi | Hệ thống làm tròn theo line, currency decimals hoặc account balancing | Chênh vượt tolerance đã duyệt hoặc không có account/rule giải thích |
| FI doanh thu/thuế không xuất hiện ngay khi tạo billing | Billing chưa transfer/post vì block hoặc lỗi giao diện | Trạng thái yêu cầu accounting posting nhưng accounting doc thiếu |
| FI tax khác báo cáo thuế ngoài SAP | Tax reporting scope/date/currency hay adjustment của báo cáo khác | Không có reconciliation bridge theo tax code, kỳ và chứng từ |

**Kỷ luật kiểm chứng:** So **cùng tax type, cùng đơn vị, cùng tiền tệ, cùng kỳ và cùng tập chứng từ**. Kết luận phải kèm câu trả lời: “Sự khác biệt phát sinh ở **tax base**, **tỷ giá/ngày**, **làm tròn**, **tài khoản**, **trạng thái posting** hay **chứng từ điều chỉnh**?”

## 9. Điều tra nguyên nhân sai lệch theo thứ tự

### 9.1. Chứng từ nguồn có đúng trạng thái không?

Đầu tiên xác nhận nguồn đã **được post/chuyển kế toán**. Với SD, billing document có thể đã tồn tại nhưng không có accounting document hợp lệ do **accounting block, lỗi account determination, thiếu master data hoặc lỗi interface**. Với MM, supplier invoice có thể bị payment block mà vẫn có accounting document; cần phân biệt **posting block** với **payment block**. Nếu chưa FI posting, không giải thích số FI bằng cách tự tạo journal thay cho lỗi nguồn.

### 9.2. Có ghép nhầm dòng khi truy xuất không?

Trong báo cáo tích hợp, một hóa đơn **3 dòng doanh thu** và **2 dòng tax** có thể bị nhân số khi join theo header mà không giữ **item/tax code/reference**. Khi đó báo cáo ngoài SAP có thể báo tax gấp đôi dù accounting document đúng. Cần xác định grain dữ liệu: header, source item, pricing condition, FI line hay tax line. Tổng hợp từng nhóm trước khi so và giữ document/item key cùng dấu debit/credit.

### 9.3. Đầu vào thuế có đúng không?

Kiểm tra từng tax code: **country**, **tax date**, business partner/material tax classification, tax procedure, base, rate, các khoản ngoài phạm vi thuế và khả năng được khấu trừ. Nếu total invoice sai ngay ở **document currency**, phải ưu tiên giá/thuế/rounding nguồn trước khi điều tra tỷ giá. Nếu nguồn đúng mà FI tax line sai, xác định **chuyển nguồn sang FI, tax code/condition mapping hoặc manual override**.

### 9.4. Đầu vào tỷ giá và tiền tệ có đúng không?

Khi document currency đúng nhưng local currency sai, so **exchange-rate type, translation date, posting date, rate override, factor, quotation direction, currency decimals và parallel currency setup**. Đối với tỷ giá cross-currency, xác định cặp tiền và bước trung gian; với tài khoản dùng các currency types khác nhau, so đúng loại. Tỷ giá mà người dùng nhìn trên bảng tỷ giá cùng ngày chưa chắc là tỷ giá mà chứng từ thực tế đã dùng.

### 9.5. Có chênh lệch do kỳ, bù trừ hoặc điều chỉnh không?

Đối chiếu FI posting date/fiscal period, cancellation, credit memo, cash discount, partial payment, exchange valuation và realized exchange difference. Một **credit memo tháng sau** có thể giảm nghĩa vụ thuế ròng của kỳ sau; không xóa invoice ban đầu khỏi tổng mà không xử lý dấu và kỳ. Với báo cáo thuế sử dụng **tax date/reporting period** khác kỳ hạch toán FI, cần cầu nối đối chiếu có quy tắc, không ép hai báo cáo khớp từng kỳ nếu phạm vi pháp lý khác nhau.

### 9.6. Đã xác định cách sửa và dấu vết chưa?

Khi nguyên nhân là **nguồn sai**, điều chỉnh tại nguồn rồi xử lý reversal/rebill hoặc credit/debit memo theo luồng. Khi nguyên nhân là **tax code, rate, posting date hay master data sai**, sửa cấu hình/dữ liệu bằng quyền phù hợp, xác định ảnh hưởng đến chứng từ đã post và thực hiện adjustment được cho phép. Khi nguyên nhân là **FX payment**, đối chiếu clearing và gain/loss, không sửa thuế hóa đơn vô cớ. Khi nguyên nhân chỉ là **rounding có kiểm soát**, lưu giải trình và tolerance hợp lệ.

## 10. Bài thực hành tự đối chiếu

### 10.1. Đề bài độc lập

Doanh nghiệp phát hành một hóa đơn dịch vụ giả lập **INV-DEMO-EX** bằng **USD** trong kỳ **03/2027**:

- Giá trị trước thuế **2.000,00 USD**.
- Thuế đầu ra **8% giả định**, áp dụng trên toàn bộ giá trị và **cộng ngoài giá**.
- Company code currency là **VND**; hệ thống dùng **1 USD = 24.950 VND** tại ngày ghi nhận invoice.
- Đơn vị tiền VND làm tròn đến đơn vị; không có chiết khấu, phí, tài khoản đặc biệt hoặc chênh làm tròn.
- Sau đó khách hàng thanh toán **đủ bằng USD**, tỷ giá quy đổi hợp lệ ở thời điểm thanh toán là **25.050 VND/USD**; giả định không có phí và không có bút toán đánh giá lại khác cần tính.

Hãy tính:

1. Tax base, tax amount và gross trong **USD**.
2. Ba khoản tương ứng trong **VND khi invoice được post**.
3. Giá trị thanh toán tương đương VND và **lãi/lỗ tỷ giá tại clearing** đối với bên bán.
4. Tax amount của invoice có cần tự tăng theo tỷ giá thanh toán không?
5. Những trường SAP nào phải lưu để chứng minh chênh tỷ giá hợp lệ?

### 10.2. Đối chiếu đáp án

| Chỉ tiêu | Công thức | Kết quả |
| --- | --- | ---: |
| Tax base | Đề bài | **2.000,00 USD** |
| Tax | 2.000 × 8% | **160,00 USD** |
| Gross | 2.000 + 160 | **2.160,00 USD** |
| FI revenue local | 2.000 × 24.950 | **49.900.000 VND** |
| FI output tax local | 160 × 24.950 | **3.992.000 VND** |
| FI customer receivable local | 2.160 × 24.950 | **53.892.000 VND** |
| Payment local | 2.160 × 25.050 | **54.108.000 VND** |
| Realized FX difference của bên bán | 54.108.000 − 53.892.000 | **+216.000 VND** |

**Giải thích:** Thuế của invoice là **160 USD**, được ghi nhận **3.992.000 VND** tại tỷ giá invoice theo giả định. Khoản **216.000 VND** đến từ thay đổi tỷ giá giữa ghi nhận phải thu và clearing, được xử lý như **lãi tỷ giá**, không tự cộng vào thuế của invoice gốc. Muốn chứng minh, cần invoice document/item, FI document, posting/translation date, exchange-rate type/value/factor, clearing document, bank posting và FX difference line.

Nếu hệ thống có **country-specific tax rule** dẫn đến nghĩa vụ điều chỉnh riêng, phải xác nhận quy tắc trước khi kết luận. Số liệu này chỉ kiểm tra logic ngoại tệ và thuế theo các giả định đã nêu.

## 11. Bộ ca kiểm thử SAP Functional/UAT

Trong môi trường kiểm thử, thiết lập dữ liệu **company code, country/tax procedure, tax codes, tax accounts, exchange rates, rate types, currency types** và chứng từ nguồn có kiểm soát. Lưu số chứng từ và các cột amount theo **đúng currency**, bao gồm chứng từ điều chỉnh và log lỗi nếu có.

| Mã ca | Tình huống | Kết quả cần kiểm chứng |
| --- | --- | --- |
| TAXFX-01 | SD billing EUR 1.000 net + 10% thuế giả lập, 27.000 VND/EUR | FI cân: AR 29,7 triệu; revenue 27 triệu; output tax 2,7 triệu |
| TAXFX-02 | Pricing rate 26.900, FI posting rate 27.000 VND/EUR | Document currency không đổi; chênh local 110.000 VND được giải thích bằng thiết kế tỷ giá |
| TAXFX-03 | Ba dòng EUR 14,95; 24,95; 35,05, thuế 10%, rounding per-line | Thuế per-line 7,51 EUR hoặc cách tính khác đúng cấu hình; kiểm tra rounding difference |
| TAXFX-04 | Hóa đơn **tax-inclusive** với gross cố định và tax code phù hợp | Net/tax được tách đúng, không cộng thuế lần hai |
| TAXFX-05 | Hóa đơn có dòng chịu thuế và không chịu thuế/miễn thuế | Tax base và FI tax lines đúng từng tax code, không áp một thuế suất cho cả gross |
| TAXFX-06 | Tax code hoặc tax classification của vật tư/BP bị sai | Test phát hiện sai tax determination; sửa tại nguồn có kiểm soát |
| TAXFX-07 | Thuế đầu vào có phần **non-deductible** | Input tax account và cost/asset phản ánh đúng tỷ lệ được phép theo cấu hình |
| TAXFX-08 | Nghiệp vụ áp dụng **withholding tax** | Kiểm tra base, thời điểm khấu lưu, loại tax, vendor clearing và tài khoản riêng |
| TAXFX-09 | MM supplier invoice USD 500 + USD 50 tax, rate 25.000 | AP 13,75 triệu và input tax 1,25 triệu; GR/IR/difference theo kịch bản đã thiết kế |
| TAXFX-10 | PO/GR và supplier invoice khác tỷ giá, có chênh 100.000 VND | Số chênh vào inventory/price difference hoặc nơi khác đúng account determination |
| TAXFX-11 | SD billing đã tạo nhưng bị chặn chuyển FI | Không coi là đã hạch toán; lỗi có thể tra cứu và xử lý nguồn |
| TAXFX-12 | Credit memo/return hoặc cancellation sau invoice | Thuế và công nợ ròng được đối chiếu theo dấu và reference; không mất lịch sử |
| TAXFX-13 | Thanh toán invoice EUR 1.100 tại rate 27.200 thay vì 27.000 | Có FX difference 220.000 VND theo tình huống; tax invoice gốc không bị tự đổi |
| TAXFX-14 | FX valuation cuối kỳ trên công nợ còn mở | Unrealized FX và reversal/treatment đúng quy trình, không đếm trùng realized FX tại clearing |
| TAXFX-15 | Chứng từ có **parallel currencies** và exchange-rate factors khác 1 | Tính đúng từng currency type/factor/quotation, tránh nhân/chia tỷ giá sai |
| TAXFX-16 | Chứng từ có document date cuối tháng, posting/tax date sang kỳ khác | Đối chiếu theo kỳ kế toán và tax reporting scope; phân biệt chênh kỳ hợp lệ |
| TAXFX-17 | Báo cáo ngoài SAP join tax lines với nhiều source items | Không nhân số tiền thuế do join sai grain; đối chiếu được item và tax code |
| TAXFX-18 | Lỗi account determination của tax hoặc không cân accounting document | Không hoàn thành posting sai; log và correction được kiểm tra, không tạo FI bù tùy tiện |

**Tiêu chí nghiệm thu:** Có thể truy từng amount nguồn đến các dòng FI liên quan; net/tax/gross đúng theo tax code và quy tắc rounding; tỷ giá cùng rate type/date/factor cho kết quả có thể tái tính; các dòng tax/AR/AP/revenue/GR-IR/FX vào đúng tài khoản; chứng từ điều chỉnh được đối chiếu ròng; chênh lệch được giải thích bằng chứng và được xử lý đúng quyền.

## 12. Checklist đóng hồ sơ đối chiếu thuế và ngoại tệ

- [ ] Xác định đúng company code, country, loại giao dịch, kỳ FI và phạm vi báo cáo thuế.
- [ ] Lưu source document/item, FI document/item, fiscal year, reference và trạng thái chuyển kế toán.
- [ ] Tách riêng **net amount, tax base, tax amount, gross amount**, tax-inclusive/exclusive và tax code cho từng nhóm.
- [ ] Kiểm tra tax procedure, tax classifications, tax account, deductible/non-deductible tax và withholding (nếu có).
- [ ] Đối chiếu amounts theo **document currency** trước khi so amounts theo **local/parallel currency**.
- [ ] Ghi đủ exchange-rate type, translation date, rate, direct/indirect quotation, factors và decimals.
- [ ] Phân loại chênh do **pricing exchange**, **FI translation**, **rounding**, **account determination**, **GR/IR**, **payment clearing** hay **period-end valuation**.
- [ ] Đối chiếu dấu Nợ/Có, phân loại tài khoản, posting date, tax/reporting date và currency type.
- [ ] Tính ròng sau reversal, cancellation, credit/debit memo, partial payment và các điều chỉnh hợp lệ.
- [ ] Xác định nguyên nhân gốc, owner, phê duyệt, correction reference và kết quả readback trên FI.
- [ ] Kiểm tra báo cáo ngoài SAP không nhân dòng khi join source item, tax condition và FI tax line.

**Nguyên tắc cốt lõi:** Đối chiếu thuế và ngoại tệ phải bắt đầu bằng **nghĩa vụ gốc bằng document currency**, tiếp đến là **cách tính thuế theo tax code/condition**, rồi mới đến **quy đổi và bút toán FI**. Một số tiền local khác nguồn có thể do tỷ giá hoặc làm tròn hợp lệ, nhưng chỉ được chấp nhận khi truy được **chứng từ, thời điểm, tỷ giá, loại tiền và tài khoản** cụ thể. Với những chênh lệch không giải thích được, phải sửa **nguyên nhân nghiệp vụ/cấu hình** và lưu chứng từ điều chỉnh thay vì ép số tổng cho khớp.



