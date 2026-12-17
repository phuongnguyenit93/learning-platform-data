# Lập chứng từ mẫu bằng VND và ngoại tệ rồi đối chiếu tỷ giá, cách làm tròn và bút toán theo yêu cầu đã duyệt

## 1. Mục tiêu bài học và phạm vi nghiệp vụ

Trong SAP, một giao dịch mua hàng, bán hàng hoặc ghi nhận chi phí có thể được lập bằng **VND** hay **ngoại tệ**, nhưng doanh nghiệp còn phải ghi nhận giá trị tương ứng bằng **đồng tiền của company code** và, nếu được cấu hình, các **đồng tiền song song** khác. Nếu lựa chọn sai tỷ giá, ngày chuyển đổi, quy tắc làm tròn hoặc mã thuế, hệ thống có thể tạo chứng từ cân đối Nợ/Có nhưng số dư công nợ, doanh thu, thuế và chênh lệch tỷ giá vẫn sai.

Với vai trò **SAP_FUNCTIONAL**, người học cần cấu hình và kiểm chứng chuỗi nghiệp vụ từ **dữ liệu chủ → chứng từ mua/bán/FI → thuế và tỷ giá → bút toán → công nợ/đối trừ → báo cáo**. Bài thuộc chương **Thuế và ngoại tệ**, tập trung vào việc **lập chứng từ mẫu bằng VND và ngoại tệ rồi đối chiếu tỷ giá, cách làm tròn và bút toán theo yêu cầu đã duyệt**.

Sau bài học, người học có thể:

1. Diễn giải một yêu cầu đã phê duyệt thành bộ dữ liệu kiểm thử rõ ngày, loại tỷ giá, đồng tiền, thuế, độ chính xác và G/L.
2. Phân biệt document currency, local/company-code currency, các đồng tiền song song và số tiền trên từng dòng chứng từ.
3. Tính thử chứng từ VND, chứng từ USD và trường hợp tỷ giá có conversion factor; đối chiếu kết quả ở FI.
4. Phân biệt chênh lệch **làm tròn**, chênh lệch **tỷ giá đã thực hiện khi thanh toán** và **đánh giá lại khoản mục mở**.
5. Xác nhận bút toán thuế, expense/revenue, GR/IR, AR/AP, ngân hàng và kết chuyển thích hợp theo cấu hình.
6. Viết bằng chứng UAT và truy vết sai lệch mà không chỉnh tay số liệu để che nguyên nhân.

> **Lưu ý về phê duyệt:** Đầu vào của bài không kèm một bộ chính sách thuế/tỷ giá đã phê duyệt cho doanh nghiệp cụ thể. Vì vậy, các tình huống dưới đây là **giả định minh họa để luyện kiểm thử**, không được diễn giải là chính sách hiện hành, tỷ giá thị trường, yêu cầu pháp lý hoặc quyết định đã phê duyệt của một doanh nghiệp. Khi thực hiện thực tế phải dùng chính xác yêu cầu được phê duyệt, với ngày hiệu lực, người phê duyệt và bằng chứng tương ứng.

## 2. Làm rõ yêu cầu đã duyệt trước khi tạo chứng từ

### 2.1. Bộ thông tin bắt buộc

| Nhóm yêu cầu | Dữ liệu phải có | Câu hỏi đối chiếu |
| --- | --- | --- |
| **Tổ chức kế toán** | Company code, controlling area nếu cần, ledger, fiscal year/period | Bút toán thuộc đúng pháp nhân, kỳ và ledger không? |
| **Loại giao dịch** | AP invoice, AR invoice, MM invoice, SD billing, G/L posting, payment, credit memo | Nguồn chứng từ và thời điểm phát sinh FI là gì? |
| **Đồng tiền** | Document currency, company-code currency, parallel currencies nếu có | Giao dịch nhập bằng tiền nào, sổ ghi bằng tiền nào? |
| **Tỷ giá** | Exchange-rate type, cặp tiền, quotation, conversion factors, ngày xác định tỷ giá, nguồn giá/điều kiện override | Hệ thống dùng tỷ giá nào, từ ngày nào và do ai cho phép thay? |
| **Quy tắc số thập phân** | Số lẻ của từng currency, bước tính thuế, làm tròn theo dòng hay tổng | Sai lệch 1 đơn vị tiền có được phân bổ hợp lệ? |
| **Thuế** | Tax code, tax procedure, tax base, tỷ lệ, deductible/non-deductible, loại chứng từ hợp lệ | Thuế lấy trên cơ sở nào và vào tài khoản nào? |
| **Hạch toán** | G/L expense/revenue/stock, tax G/L, AP/AR reconciliation, GR/IR, FX difference accounts | Nợ/Có đúng tài khoản, số tiền và cost object không? |
| **Thanh toán/đánh giá lại** | Ngày thanh toán, currency của ngân hàng, tỷ giá ngân hàng, quy tắc clearing/valuation | Chênh lệch đã thực hiện khác đánh giá lại cuối kỳ ra sao? |
| **Nghiệm thu** | Tolerance, kết quả mong đợi, bộ chứng từ mẫu, người phê duyệt | Trường hợp nào Pass, trường hợp nào cần điều tra? |

Không nên bắt đầu bằng việc tra một tỷ giá trên Internet rồi tự gán vào SAP. Có thể có **tỷ giá kế toán**, **tỷ giá thanh toán của ngân hàng**, **tỷ giá thuế** hoặc tỷ giá theo một quy tắc pháp lý khác, và chúng không tự động giống nhau. Nguồn và ngày áp dụng phải được xác nhận trong yêu cầu đã duyệt.

### 2.2. Mẫu biên bản chốt đầu vào

Ví dụ bộ yêu cầu **giả lập cho UAT**:

| Thuộc tính | Giá trị giả định |
| --- | --- |
| Company code / local currency | `C100` / **VND** |
| Exchange-rate type dùng cho chứng từ thử | `M` (ý nghĩa và cách dùng cần xác minh trong hệ thống) |
| Cặp tiền thử A | VND → VND, không chuyển đổi |
| Cặp tiền thử B | USD → VND, **1 USD = 25.137 VND** tại ngày chứng từ thử |
| Cặp tiền thử C | JPY → VND, **100 JPY = 17.900 VND** |
| Quy tắc số lẻ sử dụng để tính tay | VND: **0**; USD: **2**; JPY: **0** chữ số sau dấu thập phân |
| Nguyên tắc làm tròn tính tay | Làm tròn thương mại **nửa đơn vị trở lên** lên đơn vị gần nhất, áp dụng tại bước quy định |
| Thuế mẫu | **10% giả định chỉ phục vụ toán UAT** ở ca được nêu; không phải khẳng định thuế suất hay quyền phát hành chứng từ ngoại tệ theo luật |
| Invoice/payment/valuation | Từng tình huống nêu ngày và giả định riêng |

Các ký hiệu `C100`, `M`, tỷ giá và mã G/L minh họa trong tài liệu **không được hiểu là cấu hình đã tồn tại**. Đối với bài UAT thực tế, phải thay bằng mã company code, tax code, rate type, ngày tỷ giá và bản ghi phê duyệt thật.

## 3. Các khái niệm tiền tệ, tỷ giá và làm tròn

### 3.1. Document currency khác local currency

| Khái niệm | Ý nghĩa | Cần đọc ở đâu |
| --- | --- | --- |
| **Document currency / transaction currency** | Đồng tiền thể hiện giá trị giao dịch với đối tác, ví dụ USD trên invoice | Đầu chứng từ và amount của từng dòng theo chứng từ |
| **Company-code/local currency** | Đồng tiền cơ sở của công ty, ví dụ VND | Giá trị quy đổi trên accounting document/ledger |
| **Group hoặc parallel currency** | Đồng tiền bổ sung dùng cho tập đoàn hoặc mục đích khác | Currency type/ledger và số tiền tương ứng nếu có |
| **Exchange-rate type** | Phân loại tỷ giá theo quy tắc, ví dụ loại thường dùng `M` | Cấu hình và tỷ giá áp dụng; không mặc định toàn doanh nghiệp chỉ có một loại |
| **Exchange-rate date / translation date** | Ngày được dùng để lấy tỷ giá | Tham số ở chứng từ và quy tắc xác định ngày |
| **Quotation / conversion factor** | Cách biểu diễn tương quan giữa hai đồng tiền, có thể gồm hệ số 1:1 hoặc 100:1 | Tỷ giá và hệ số quy đổi đang có hiệu lực |

Ví dụ một hóa đơn **65,97 USD** có thể đồng thời ghi **1.658.288 VND** tại local currency theo tỷ giá UAT, và một giá trị ở group currency nếu công ty cấu hình thêm. Không được đối chiếu số tiền của hai currency bằng phép so sánh trực tiếp khi chưa quy đổi, cũng không cộng amount của các currency types thành tổng tiền mới.

### 3.2. Ngày chứng từ, ngày ghi sổ và ngày lấy tỷ giá

- **Document date:** ngày trên hóa đơn/chứng từ nghiệp vụ.
- **Posting date:** ngày hạch toán, quyết định kỳ ghi sổ.
- **Translation date:** ngày xác định tỷ giá nếu giao diện/quy trình cho phép hoặc tự suy ra theo thiết lập.
- **Clearing/payment date:** ngày thanh toán/đối trừ; có thể dùng tỷ giá khác ngày ghi nhận hóa đơn.
- **Valuation key date:** ngày đánh giá lại khoản mục mở theo quy trình cuối kỳ.

Không giả định tỷ giá luôn lấy theo **posting date** hoặc luôn lấy theo **document date**. Đọc giá trị ngày dịch thực sự trên chứng từ và quy tắc của giao dịch: FI trực tiếp, MM invoice verification và SD billing có thể truyền tỷ giá/ngày tỷ giá theo cơ chế khác nhau.

### 3.3. Direct, indirect quotation và conversion factors

Trong một ví dụ **direct quotation**, `1 USD = 25.137 VND` có nghĩa lấy số USD nhân **25.137** để tính VND. Với tỷ giá được lưu ở chiều ngược lại, SAP có thể dùng phép nghịch đảo hoặc hệ số từ cấu hình. Vì vậy, khi thấy một trị số nhỏ hơn 1 hoặc dấu biểu thị cách niêm yết đặc biệt trong dữ liệu kỹ thuật, **không tự thay bằng 1 / trị số** trước khi xem quotation và conversion factors.

Với một cặp có tỷ lệ **100 JPY = 17.900 VND**, số tiền VND = `JPY × 17.900 / 100`. Nếu bỏ mẫu số 100 sẽ sai gấp **100 lần**. Khi tỷ giá không có bản ghi trực tiếp, hệ thống có thể được cấu hình sử dụng **reference currency/cross-rate** hoặc cách chuyển đổi khác; không mặc định mọi cặp đều tự động đi qua USD.

### 3.4. Số lẻ theo currency và thứ tự làm tròn

Các currency có thể có số chữ số thập phân khác nhau. Trong ví dụ, **VND và JPY có 0 chữ số**, **USD có 2 chữ số**. Tuy nhiên, SAP dùng cấu hình số thập phân theo currency, và cách một trường được **lưu nội bộ, hiển thị hoặc trích xuất qua API** có thể khác nhau; cần xét thiết lập tương đương `TCURX` khi xử lý dữ liệu kỹ thuật.

Điểm kiểm soát:

1. Xác định **giá trị có độ chính xác gốc** trước khi làm tròn.
2. Xác định **bước được phép làm tròn**: đơn giá, điều kiện giá, dòng thuế, tổng thuế, số tiền document currency, số tiền local currency hay chênh lệch khi cân bút toán.
3. Chỉ làm tròn theo **quy tắc thuế và định dạng tiền của hệ thống được duyệt**; phép tính tay trong bài minh họa dùng half-up để học cách so.
4. Kiểm tra tính nhất quán giữa **tổng các dòng đã làm tròn** và **tổng chuyển đổi được làm tròn một lần**, đồng thời đọc dòng điều chỉnh nếu cấu hình tự hạch toán chênh lệch.

Ví dụ sự khác nhau giữa tính theo dòng và theo tổng (VND, thuế giả lập 10%):

| Cách tính | Cơ sở và phép tính | Thuế sau làm tròn |
| --- | --- | ---: |
| Thuế dòng 1 | 100.005 × 10% = 10.000,5 | **10.001 VND** |
| Thuế dòng 2 | 100.005 × 10% = 10.000,5 | **10.001 VND** |
| **Cộng hai dòng** | 10.001 + 10.001 | **20.002 VND** |
| **Tính một lần trên tổng cơ sở** | (100.005 + 100.005) × 10% = 20.001 | **20.001 VND** |

Chênh lệch **1 VND** là hệ quả của **thứ tự làm tròn** trong phép thử, chưa tự chứng minh SAP sai. Yêu cầu đã duyệt phải chỉ rõ tính thuế theo dòng, nhóm thuế hay tổng chứng từ; đối chiếu **tax procedure, pricing/tax conditions** và kết quả bút toán thực tế.

## 4. Chuỗi đối chiếu SAP từ dữ liệu chủ tới bút toán

```mermaid
flowchart TD
    A["Yêu cầu đã duyệt: currency, tax, rate, rounding"] --> B["Master + Config: company code, tax code, FX rates"]
    B --> C{"Nguồn nghiệp vụ"}
    C -->|"FI direct"| D["G/L hoặc AP/AR document"]
    C -->|"MM"| E["PO / GR / supplier invoice"]
    C -->|"SD"| F["Sales order / delivery / billing"]
    D --> G["Accounting document: document + local amount"]
    E --> G
    F --> G
    G --> H["Thuế + GL expense/revenue/stock + AP/AR"]
    H --> I{"Còn mở hay đã thanh toán?"}
    I -->|"Còn mở cuối kỳ"| J["Foreign currency valuation nếu áp dụng"]
    I -->|"Cleared"| K["Bank / clearing + realized FX difference"]
    J --> L["Đối chiếu ledger, reversal/delta"]
    K --> L
    L --> M["Biên bản UAT và giải trình sai lệch"]
```

**Lưu ý nghiệp vụ:** các bước MM có thể sử dụng **GR/IR clearing**; hạch toán expense/stock có thể xuất hiện tại GR hoặc invoice tùy loại quy trình. SD billing thường tạo doanh thu/công nợ và thuế phù hợp, còn giá vốn xuất kho có thể phát sinh ở **post goods issue** riêng. Không gộp các chứng từ có mục đích khác nhau thành một bút toán minh họa bắt buộc.

### 4.1. Dữ liệu và cấu hình cần kiểm tra

| Thành phần | Kiểm tra | Hệ quả nếu sai |
| --- | --- | --- |
| **Company code / ledger currencies** | Local VND, currency types và currency settings đúng | Amount local/group sai; lệch báo cáo |
| **Currency và số lẻ** | Mã tiền ISO, số decimals được cấu hình, định dạng hiển thị | Sai bội số 10/100 hoặc sai chênh 1 đơn vị |
| **Exchange-rate type và tỷ giá** | Type, valid-from, source, factor, quotation, cặp tiền | Không tìm được tỷ giá hoặc lấy nhầm tỷ giá |
| **Ngày chuyển đổi** | Date rule của loại chứng từ, ngày được điền/thay thế | Tỷ giá ngày khác, sai số tiền local |
| **Tax code/tax procedure** | Loại thuế, tax base, mức thuế đã phê duyệt, deductible, rounding | Sai thuế hoặc G/L thuế |
| **G/L/account determination** | Thuế, chênh tỷ giá, stock, expense/revenue, GR/IR, AR/AP | Chứng từ có thể cân nhưng sai tài khoản |
| **Customer/vendor BP master** | Company-code data, reconciliation account, payment terms, currency nếu có | Sai công nợ, clearing, thông tin thuế |
| **Posting controls** | Posting period, document type, field status, tolerance, quyền người dùng | Chặn post hoặc không ghi được trường đúng |

Trong nhiều hệ thống SAP GUI, có thể kiểm tra định nghĩa exchange-rate type tại chức năng tương đương **OB07**, bảo trì tỷ giá tại **OB08**, và xem accounting document bằng **FB03**; ở S/4HANA có thể dùng các ứng dụng Fiori tương ứng. Tài liệu kỹ thuật thường liên quan **TCURR** (tỷ giá), **TCURF** (conversion factors), **TCURX** (decimal places); đây là đầu mối kiểm tra, không phải hướng dẫn sửa bảng trực tiếp.

**Không chỉnh tỷ giá trong production để làm cho một testcase khớp số.** Nếu cấu hình hoặc nguồn tỷ giá sai, ghi bằng chứng và thực hiện thay đổi theo quy trình phê duyệt; mọi thay đổi tỷ giá có thể ảnh hưởng nhiều chứng từ.

### 4.2. Đối chiếu cấp dòng, không chỉ cấp đầu chứng từ

Với chứng từ FI, kiểm tra:

- Đầu chứng từ: **company code, document currency, document date, posting date, exchange-rate/translation date nếu có, reference**.
- Dòng bút toán: **G/L, vendor/customer, tax code, debit/credit, amount in document currency, amount in local currency, cost center/order/WBS nếu có**.
- Chứng từ liên kết: **PO item/GR/IR** hoặc **SD billing item**, tài khoản thuế, tài khoản chênh tỷ giá, số chứng từ đảo và clearing.
- Sổ và báo cáo: **AP/AR open items, G/L line items, document flow, báo cáo thuế, foreign currency valuation** và amount theo currency type.

Trong dữ liệu S/4HANA, có thể gặp các trường Universal Journal như **ACDOCA-WSL** (transaction currency amount), **HSL** (company code currency amount), và các trường currency type khác tùy cấu hình. Trong FI cổ điển thường thấy **document currency** ở header và amount như **WRBTR/DMBTR** ở line item; việc trích xuất phải hiểu đúng ledger, currency type, decimals và posting schema. Không so sánh báo cáo tổng hợp nếu chưa cố định cùng công ty, kỳ, tài khoản và loại tiền.

## 5. Chứng từ mẫu A — Ghi nhận dịch vụ bằng VND

### 5.1. Đề bài với giả định được nêu đầy đủ

Một nhà cung cấp thực hiện dịch vụ văn phòng cho company code `C100` vào **20/11/2026**. Giả định đây là giao dịch được phép áp dụng **VAT đầu vào 10% và được khấu trừ toàn bộ** theo bộ dữ liệu UAT. Hóa đơn lập và hạch toán bằng **VND**, có một dòng dịch vụ trước thuế **1.234.567 VND**. Chưa thanh toán; bỏ qua giảm giá và phí khác.

Tài khoản minh họa:

- `GL-SERVICE-EXP`: chi phí dịch vụ, Nợ.
- `GL-VAT-IN`: thuế đầu vào được khấu trừ, Nợ.
- `AP-V100`: công nợ phải trả nhà cung cấp, Có thông qua reconciliation account.

**Yêu cầu:** tính thuế, tổng phải trả, lập bút toán và xác định có phát sinh chênh lệch tỷ giá không.

### 5.2. Tự đối chiếu

Thuế trước làm tròn = `1.234.567 × 10% = 123.456,7 VND`.

Theo quy tắc half-up giả định tới đơn vị VND: **123.457 VND**.

Tổng phải trả = `1.234.567 + 123.457 = 1.358.024 VND`.

| Nợ/Có | Đối tượng / G/L minh họa | Document currency (VND) | Local currency (VND) |
| --- | --- | ---: | ---: |
| Nợ | `GL-SERVICE-EXP` | **1.234.567** | **1.234.567** |
| Nợ | `GL-VAT-IN` | **123.457** | **123.457** |
| Có | `AP-V100` | **1.358.024** | **1.358.024** |
| **Kiểm tra** | **Tổng Nợ = tổng Có** | **1.358.024 = 1.358.024** | **1.358.024 = 1.358.024** |

**Không cần chuyển đổi ngoại tệ**, nên không có FX difference do chính việc ghi nhận này. Có thể vẫn có khác biệt thuế/làm tròn nếu tax procedure thực tế xử lý theo phương pháp khác; phải so với tài liệu phê duyệt. Nếu VAT không được khấu trừ, phương án G/L hoặc vốn hóa/chi phí có thể khác.

## 6. Chứng từ mẫu B — Hóa đơn nhà cung cấp bằng USD, sổ VND

### 6.1. Điều kiện của ca thử

Đây là **ca độc lập** với chứng từ A. Giả sử theo chính sách UAT, một hóa đơn dịch vụ hợp lệ được ghi nhận bằng USD, và mã thuế thử được xác định như sau:

| Trường | Giá trị giả lập |
| --- | --- |
| Company code / local currency | `C100` / **VND** |
| Supplier | `AP-USD200` |
| Document currency | **USD**, 2 chữ số thập phân |
| Document/posting/translation date | **20/11/2026** trong ca thử |
| Tỷ giá ghi nhận được duyệt trong giả định | **1 USD = 25.137 VND** |
| Dịch vụ | **3 đơn vị × 19,99 USD = 59,97 USD** |
| Thuế mẫu | **10% giả định**, khấu trừ toàn bộ nếu điều kiện UAT hợp lệ |
| Không có | Discount, freight, exchange surcharge, GR/IR, khoản thanh toán trước |

**Thuế 10% ở đây chỉ để kiểm tra phép toán**, không khẳng định giao dịch bằng USD thuộc diện được xuất hóa đơn USD hoặc áp dụng loại thuế này theo pháp luật Việt Nam. Trong tình huống thật, chuyên viên thuế phải xác nhận quyền phát hành chứng từ ngoại tệ, phương pháp xác định cơ sở tính thuế, thuế nhập khẩu/thuế nhà thầu nếu liên quan và đồng tiền kê khai trước khi lập expected result.

### 6.2. Tính số tiền chứng từ USD

Giá trị trước thuế: `3 × 19,99 = 59,97 USD`.

Thuế chưa làm tròn: `59,97 × 10% = 5,997 USD`.

Thuế sau làm tròn USD tới 2 chữ số: **6,00 USD**.

Tổng công nợ: `59,97 + 6,00 = 65,97 USD`.

### 6.3. Quy đổi sang VND

| Thành phần | Phép tính chưa làm tròn | Giá trị local currency sau làm tròn |
| --- | --- | ---: |
| Chi phí dịch vụ | 59,97 × 25.137 = 1.507.465,89 | **1.507.466 VND** |
| Thuế đầu vào giả định | 6,00 × 25.137 = 150.822,00 | **150.822 VND** |
| Tổng công nợ AP | 65,97 × 25.137 = 1.658.287,89 | **1.658.288 VND** |

Trong bộ số này, `1.507.466 + 150.822 = 1.658.288 VND`: tổng các dòng local bằng tổng local của chứng từ. Ở chứng từ có nhiều dòng, số lượng thuế hoặc cách làm tròn khác, chênh **1 VND** có thể xuất hiện và phải xử lý theo nguyên tắc đã duyệt, không tự ý thay G/L hoặc tỷ giá.

### 6.4. Bút toán FI minh họa

| Nợ/Có | Dòng hạch toán | USD trong document | VND trên local ledger |
| --- | --- | ---: | ---: |
| Nợ | Chi phí dịch vụ `GL-SERVICE-EXP` | **59,97** | **1.507.466** |
| Nợ | Thuế được khấu trừ `GL-VAT-IN` | **6,00** | **150.822** |
| Có | Công nợ nhà cung cấp `AP-USD200` | **65,97** | **1.658.288** |
| **Kiểm tra** | **Nợ = Có** | **65,97 = 65,97** | **1.658.288 = 1.658.288** |

**Không ghi nhận lãi/lỗ tỷ giá tại thời điểm lập hóa đơn chỉ vì có chuyển đổi USD sang VND.** Lãi/lỗ tỷ giá có thể xuất hiện về sau khi thanh toán, đánh giá lại hoặc theo tình huống chênh lệch khác. Ở ca này, các số VND đơn thuần là **local currency amount của chính hóa đơn gốc**.

### 6.5. Nếu chứng từ có gốc MM hoặc SD

Nếu đây là **MM supplier invoice** có PO/GR, có thể phát sinh các dòng **GR/IR, stock, price difference** khác với bút toán expense trực tiếp trong bảng. Khi đó phải kiểm tra PO history, giá trị GR đã ghi nhận và invoice verification; tránh ghi cùng giá trị expense hai lần.

Nếu chuyển mô hình thành **SD customer billing** bằng USD, hướng Nợ/Có thông thường đảo theo bản chất bán: **Nợ AR / Có doanh thu / Có thuế đầu ra nếu được xác định hợp lệ**. Hàng giao và giá vốn nằm trong document flow khác; không lấy bút toán của AP copy sang AR mà không đổi bản chất nghiệp vụ.

## 7. Chứng từ mẫu C — Thanh toán khoản phải trả USD và chênh tỷ giá

### 7.1. Dữ liệu tiếp nối ca B

Giả sử hóa đơn USD của ca B **vẫn mở toàn bộ 65,97 USD**. Đến **03/12/2026**, nhà cung cấp được thanh toán từ **tài khoản ngân hàng VND**. Theo chứng từ ngân hàng và chính sách UAT, tỷ giá thực thanh toán là **1 USD = 25.250 VND**, không có phí ngân hàng và không có khoản chiết khấu. Giả định giá trị thanh toán VND được hệ thống ghi nhận đúng theo số chuyển tiền đã xác thực.

Giá trị thanh toán trước làm tròn:

`65,97 × 25.250 = 1.665.742,50 VND`.

Giá trị thanh toán sau làm tròn tới đơn vị VND: **1.665.743 VND**.

Giá trị công nợ USD đã ghi tại thời điểm invoice: **1.658.288 VND**.

Chênh lệch khi thanh toán theo giả định:

`1.665.743 − 1.658.288 = 7.455 VND`.

Vì cùng nghĩa vụ **65,97 USD** cần nhiều VND hơn so với lúc ghi nhận, doanh nghiệp phát sinh **lỗ tỷ giá đã thực hiện 7.455 VND** trong ca này.

### 7.2. Bút toán clearing minh họa

| Nợ/Có | Tài khoản/đối tượng | VND |
| --- | --- | ---: |
| Nợ | Phải trả nhà cung cấp `AP-USD200` — xóa khoản mở theo giá trị ghi sổ | **1.658.288** |
| Nợ | `GL-FX-LOSS` — lỗ tỷ giá đã thực hiện | **7.455** |
| Có | `GL-BANK-VND` — ngân hàng thanh toán VND | **1.665.743** |
| **Kiểm tra** | **Nợ = Có** | **1.665.743 = 1.665.743** |

Trong kiểm thử, phải đọc **clearing document**, phần ngoại tệ 65,97 USD đã được tất toán, khoản tiền VND trên bank statement/clearing và tài khoản chênh tỷ giá. Nếu ngân hàng sử dụng một tỷ giá khác tỷ giá kế toán, hoặc có phí, nhiều lần thanh toán, discount hay foreign-currency bank account, bút toán thực tế có thể có thêm dòng. **Không lấy trực tiếp tỷ giá kế toán làm tỷ giá ngân hàng nếu không có yêu cầu duyệt.**

Với **khoản phải thu USD**, khi đồng USD tăng giá ở thời điểm khách trả tiền, chênh lệch tương tự có thể mang dấu **lãi tỷ giá**, và bút toán đi qua AR/ngân hàng ở chiều đối ứng. Bắt buộc xác định **AR hay AP**, tiền thanh toán và tỷ giá trước khi khẳng định lãi/lỗ.

### 7.3. Phân biệt với đánh giá lại khoản mục mở cuối kỳ

Giả sử chỉ để luyện tập, tại **30/11/2026** công nợ 65,97 USD của ca B vẫn chưa thanh toán. Bộ dữ liệu kiểm thử đánh giá lại khoản mục mở với tỷ giá **1 USD = 25.180 VND**.

Giá trị đánh giá lại = `65,97 × 25.180 = 1.661.124,60 VND`, làm tròn thành **1.661.125 VND**.

So với giá trị gốc **1.658.288 VND**, chênh lệch **2.837 VND** là **lỗ tỷ giá đánh giá lại chưa thực hiện** trong giả định.

Đây **không phải khoản thanh toán** và không xóa open item. Bút toán valuation, tài khoản adjustment và cách **reversal/delta posting** phụ thuộc phương pháp đánh giá ngoại tệ của doanh nghiệp. Khi payment ngày 03/12 tạo chênh lệch đã thực hiện **7.455 VND** so với gốc, phải xét mọi bút toán valuation/reversal đã tồn tại để báo cáo lợi nhuận **không cộng trùng 2.837 và 7.455 VND như hai khoản lỗ độc lập không liên hệ**.

| Sự kiện | Số tiền VND | Bản chất |
| --- | ---: | --- |
| Invoice 20/11/2026 | **1.658.288** | Local value ghi sổ ban đầu của khoản phải trả |
| Valuation giả định 30/11/2026 | **1.661.125** | Giá trị đánh giá lại khoản mục còn mở, chưa có payment |
| Chênh valuation so với gốc | **2.837** | Lỗ chưa thực hiện, hạch toán theo phương pháp valuation đã duyệt |
| Payment 03/12/2026 | **1.665.743** | Tiền VND thực trả theo giả định |
| Chênh payment so với gốc | **7.455** | Tổng chênh thực hiện so với gốc, trước xét các bút toán valuation/reversal |

## 8. Chứng từ mẫu D — Ngoại tệ có conversion factor 100:1

**Ca độc lập với A, B và C.** Công ty `C100` phát sinh một khoản expense **12.345 JPY** vào ngày thử, đồng tiền local là **VND**. Bộ dữ liệu kiểm thử có tỷ giá minh họa **100 JPY = 17.900 VND**, JPY và VND đều không có phần lẻ theo giả định.

Tính giá trị:

`12.345 JPY × (17.900 VND / 100 JPY) = 2.209.755 VND`.

Bút toán minh họa nếu phát sinh khoản phải trả cho supplier:

| Nợ/Có | Dòng | JPY | VND |
| --- | --- | ---: | ---: |
| Nợ | `GL-EXP-JPY` — chi phí | **12.345** | **2.209.755** |
| Có | `AP-JPY300` — công nợ phải trả | **12.345** | **2.209.755** |

Nếu kết quả trong hệ thống tăng thành **220.975.500 VND**, có khả năng người kiểm thử đã **quên mẫu số 100** hoặc dữ liệu cấu hình tỷ giá/factor sai. Cũng cần loại trừ khả năng report/API trình bày sai **currency decimal scaling**. Không tự sửa thẳng số tiền giao dịch nếu nguyên nhân nằm ở cách diễn giải tỷ giá.

## 9. Đối chiếu kết quả theo từng cấp chứng từ

### 9.1. Bảng kết quả kỳ vọng của các ca giả lập

| Ca thử | Document currency | Local currency VND | Kiểm soát Nợ/Có |
| --- | --- | ---: | --- |
| **A — AP VND** | 1.358.024 VND tổng AP | **1.358.024** | Expense 1.234.567 + tax 123.457 = AP 1.358.024 |
| **B — AP USD** | 65,97 USD tổng AP | **1.658.288** | Expense 1.507.466 + tax 150.822 = AP 1.658.288 |
| **C — Payment B** | Tất toán 65,97 USD AP; ngân hàng trả VND | **1.665.743** | AP 1.658.288 + FX loss 7.455 = bank 1.665.743 |
| **D — AP JPY** | 12.345 JPY | **2.209.755** | Expense = AP 2.209.755 |

**Không cộng các dòng A, B, D thành kết quả của một giao dịch**: chúng là các chứng từ khác nhau. Trường hợp C là bước thanh toán tiếp nối **đúng ca B** và không làm phát sinh thêm lần nữa chi phí dịch vụ 59,97 USD.

### 9.2. Mẫu bảng truy vết và chênh lệch

| Trường đối chiếu | Giá trị mong đợi | Giá trị thực tế từ SAP | Cần xử lý khi lệch |
| --- | --- | --- | --- |
| Company code / posting period | Đúng hồ sơ UAT | Đọc header FI/nguồn | Sai tổ chức hoặc lệch kỳ |
| Document currency | VND/USD/JPY đúng từng ca | Đọc document header | Nhập nhầm mã currency |
| Translation date/type/rate | Theo bảng giả định hoặc phê duyệt thật | Chụp lại rate, quotation/factor | Thiếu rate, sai ngày/type, override |
| Document amount | Amount sau rounding currency | Dòng chứng từ và tax lines | Sai đơn giá, quantity, tax base |
| Local amount | Phép tính quy đổi và rounding đã duyệt | FI/ledger local amount | Sai exchange factor hoặc cách làm tròn |
| Tax code/base/amount | Loại thuế và tài khoản đã duyệt | Tax items và tax report | Sai thuế, non-deductible tax, rounding |
| AP/AR/GR-IR/expense/revenue | Theo bản chất nghiệp vụ | G/L line items, document flow | Sai account determination |
| Payment/valuation | Clearing đúng khoản mở; valuation không phải cash | Open/cleared items, FX postings | Sai realized/unrealized hoặc tính trùng |
| Reversal/subsequent posting | Chỉ tính chứng từ hiệu lực | Original/reversal reference | Báo cáo bị đếm đôi |

### 9.3. Nguyên tắc tính chênh lệch

Đối với cùng **currency type và kỳ**, đặt:

`Chênh lệch kiểm thử = Số tiền thực tế trên SAP − Số tiền mong đợi theo yêu cầu đã duyệt`.

Luôn ghi **đơn vị tiền**, dấu Nợ/Có và cách tính. Chênh lệch **1 VND** trong local amount có thể đến từ line-level rounding hoặc tax rounding, nhưng chênh **1 USD** hay **100 lần** giá trị JPY cần điều tra theo nguyên nhân riêng. Không chấp nhận một dung sai chung chỉ vì số tuyệt đối nhỏ: tolerance cần thuộc tài liệu kiểm thử được phê duyệt.

## 10. Các tình huống lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Kiểm tra thực tế |
| --- | --- | --- |
| Hệ thống không xác định được tỷ giá | Thiếu rate type/currency pair/valid-from, sai chiều tỷ giá hoặc reference currency | Kiểm tra thông điệp lỗi, rate configuration, ngày translation |
| Rate trên invoice khác rate kỳ vọng | Dùng posting/translation date khác, input thủ công, nguồn rate khác | Đọc ngày, rate type và thay đổi/nguồn tỷ giá |
| Giá trị VND sai gấp 100 | Bỏ conversion factor hoặc đọc currency decimals sai | Kiểm tra quotation, factors, TCURX và hiển thị giao diện |
| Local amount lệch 1 VND | Rounding theo dòng/tổng khác expected, tax base/scale khác | Tính từng dòng với độ chính xác trước làm tròn |
| Thuế dòng và thuế tổng lệch | Rounding tại condition/item hoặc tax procedure khác | Đối chiếu tax code, condition values và tax lines |
| Tax amount VND đúng nhưng sai G/L | Tax determination/account determination không đúng | Kiểm tra tax code, deductible status và tax account |
| FI Nợ/Có cân nhưng AP sai | Nhập sai amount, tax code, supplier reconciliation account | So PO/GR/IR hoặc hóa đơn nguồn với journal và AP |
| Expense bị ghi hai lần tại GR và invoice | Báo cáo cộng GR expense với GR/IR clearing hoặc invoice như hai actual | Đọc cả document flow và G/L line items |
| Xuất hiện FX gain/loss ở thời điểm không mong đợi | Clearing, rate override, valuation hoặc chứng từ chênh tỷ giá khác | Đọc từng chứng từ FX, posting date, đối tượng cleared |
| Không có FX difference khi thanh toán | Cùng tỷ giá, khác tài khoản ngân hàng, config hoặc bước clearing chưa hoàn thành | Kiểm tra open item, payment document, accounting document |
| Valuation và payment làm báo cáo lỗ tỷ giá gấp đôi | Chưa loại reversal/delta, cộng unrealized với realized trùng nguồn | Truy valuation run, reversal và payment clearing |
| Report hiển thị USD/VND không khớp FI | Sai currency type, ledger, kỳ, decimal formatting hoặc join nhiều dòng | So đúng document/line và currency type |
| Invoice ngoại tệ của nhà cung cấp phát sinh bút toán thuế không đúng kỳ vọng | Thuế áp dụng theo nghiệp vụ khác, thuế nhập khẩu/nhà thầu hoặc không được khấu trừ | Thu thập xác nhận của chuyên viên thuế; đối chiếu tax determination |
| Bút toán kỳ sau thay đổi số dư kỳ trước không như mong đợi | Backdated posting, reversal hoặc định giá cuối kỳ | Phân biệt document date, posting date và valuation date |

Nếu có sai lệch, thứ tự điều tra nên là **phê duyệt nghiệp vụ → tiền và ngày ở chứng từ nguồn → rate type/quotation/factor → tax base/rounding → FI/CO journal → clearing/valuation/reversal**. Không sửa lẻ một tài khoản hoặc số tiền để ép báo cáo khớp khi chưa xác định đúng nguyên nhân.

## 11. Bộ kiểm thử UAT cho SAP Functional

| Test | Đầu vào / tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T01 — Chứng từ VND** | Expense 1.234.567 VND, thuế mẫu 10% | Expense 1.234.567; tax 123.457; AP 1.358.024 VND |
| **T02 — Chứng từ USD** | 59,97 USD net, thuế thử 10%, rate 25.137 | AP 65,97 USD / 1.658.288 VND và các dòng FI khớp |
| **T03 — Payment USD từ ngân hàng VND** | Trả 65,97 USD tương ứng 1.665.743 VND | Clearing AP và lỗ tỷ giá 7.455 VND theo giả định |
| **T04 — Valuation khoản mở** | USD AP còn mở, rate đánh giá 25.180 | Giá trị 1.661.125 VND, chênh 2.837 VND; không clear AP |
| **T05 — JPY có factor** | 12.345 JPY, 100 JPY = 17.900 VND | Local amount đúng 2.209.755 VND |
| **T06 — Thiếu tỷ giá** | Không có rate hợp lệ cho ngày/type | Lỗi hoặc xử lý theo chính sách xác định tỷ giá được duyệt |
| **T07 — Sai translation date** | Document date khác posting date | Lấy đúng ngày quy định, giải thích khác biệt rate |
| **T08 — Rate override** | Người dùng nhập rate thủ công khi quyền cho phép | Có kiểm soát/phê duyệt, log/bằng chứng và bút toán đúng |
| **T09 — Line rounding khác total** | Hai dòng 100.005 VND, tax 10% | Kết quả phản ánh đúng thứ tự làm tròn trong tax procedure |
| **T10 — Currency decimals** | VND/JPY 0 lẻ, USD 2 lẻ | FI/UI/API đọc đúng scaling; không sai gấp 100 |
| **T11 — Tax non-deductible** | Thuế đầu vào không được khấu trừ theo quy tắc thử | Hạch toán thuế vào đúng expense/asset/account được duyệt |
| **T12 — MM GR/IR** | PO/GR có định giá rồi supplier invoice | Không ghi expense lặp; GR/IR và price variance hợp lệ |
| **T13 — SD billing** | Invoice khách bằng ngoại tệ | AR/revenue/output tax đúng, liên hệ chứng từ bán gốc |
| **T14 — Clearing một phần** | Thanh toán dưới số open item USD | Còn dư open item đúng, FX difference tính trên phần đã clear |
| **T15 — Đảo invoice/credit memo** | Hủy chứng từ gốc hoặc lập credit memo điều chỉnh | Amount net đúng, tax/FX reversal theo quy trình |
| **T16 — Parallel currencies** | Company code có group currency | Mỗi currency type có amount riêng, không bị cộng lẫn |
| **T17 — Bank FX rate khác accounting rate** | Bank rate và book rate khác nhau | Phân tích chênh, phí và G/L phù hợp, không áp một tỷ giá vô điều kiện |
| **T18 — Posting period khác** | Invoice tháng 11, payment tháng 12 | Invoice/valuation/realized FX vào kỳ đúng |
| **T19 — Multiple invoice items** | Nhiều dòng, discount/thuế làm tròn | Tổng document và local cân; rounding có giải trình |
| **T20 — Báo cáo ròng** | Có original, payment, valuation và reversal | Không đếm đôi khoản chi, thuế hay chênh lệch FX |

Khi nghiệm thu, mỗi test cần ghi **mã company code, document type, currency pair, rate type/date/quotation/factor, tax code, cách rounding được duyệt, document ID, FI journal line items, kết quả mong đợi, kết quả thực tế, chênh lệch, người kiểm tra và bằng chứng**. Nếu cần điều chỉnh cấu hình, ghi rõ tác động tới các quy trình khác trước khi phê duyệt thay đổi.

## 12. Checklist chốt bài và câu hỏi tự kiểm tra

- [ ] Đã có yêu cầu phê duyệt về **loại chứng từ, pháp nhân, tiền tệ, tỷ giá, thuế và dung sai**.
- [ ] Xác minh **document currency, local currency và parallel currencies** theo từng dòng FI.
- [ ] Xác minh **exchange-rate type, translation date, quotation và conversion factor** trước khi tính.
- [ ] Dùng đúng **currency decimal places**; phân biệt rounding theo dòng và theo tổng.
- [ ] Đối chiếu **tax code, tax base, deductibility và tài khoản thuế** theo chính sách hợp lệ.
- [ ] Lập bút toán Nợ/Có riêng cho **expense/revenue, tax, AP/AR, GR/IR, bank** và FX difference.
- [ ] Tách **bút toán ngoại tệ gốc**, **đánh giá lại chưa thực hiện**, **clearing đã thực hiện** và reversal.
- [ ] Không cộng amount của các currency types, không cộng valuation với realized FX khi chưa xử lý reversal/delta.
- [ ] Đối chiếu đầy đủ document flow từ MM/SD/FI tới open items, accounting document và báo cáo.
- [ ] Lưu expected/actual, nguyên nhân chênh lệch, bằng chứng UAT và phê duyệt xử lý.

**Câu hỏi tự kiểm tra:**

1. Vì sao một chứng từ USD có thể đúng **65,97 USD** nhưng local amount VND khác dự tính dù FI vẫn cân Nợ/Có?
2. Trong ca B, tại sao không ghi lỗ tỷ giá ngay khi lần đầu chuyển **65,97 USD** thành **1.658.288 VND**?
3. Nếu payment của ca B là **1.665.743 VND**, vì sao lỗ tỷ giá thực hiện bằng **7.455 VND** chứ không phải 2.837 VND của lần valuation?
4. Cặp tỷ giá `100 JPY = 17.900 VND` gây sai số gấp 100 khi nào?
5. Vì sao tính thuế **10%** cho hai dòng **100.005 VND** có thể khác tính một lần trên tổng?
6. Với supplier invoice qua MM, vì sao không nên lấy cả PO, valuated GR và invoice làm ba khoản actual expense độc lập?

**Điểm cốt lõi:** kiểm tra chứng từ VND và ngoại tệ không chỉ là phép nhân với tỷ giá. Người làm **SAP_FUNCTIONAL** phải chứng minh **đúng quy tắc đã duyệt → đúng ngày và cặp tiền → đúng số lẻ/thuế → đúng bút toán và currency type → đúng clearing/valuation → đúng báo cáo**. Một chênh lệch chỉ được chấp nhận khi có công thức, chứng từ và cơ sở phê duyệt rõ ràng.
