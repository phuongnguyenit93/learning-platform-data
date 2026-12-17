# Phân biệt tiền tệ chứng từ, tiền tệ đơn vị và các tiền tệ bổ sung

## 1. Vì sao một chứng từ SAP có nhiều số tiền?

Một hóa đơn mua hàng ghi **1.100 USD**, nhưng báo cáo tài chính của công ty tại Việt Nam có thể hiển thị **27.500.000 VND** và báo cáo tập đoàn lại hiển thị **990 EUR**. Ba con số không nhất thiết là ba giao dịch khác nhau: chúng có thể là ba cách biểu diễn **cùng một nghiệp vụ** theo các tiền tệ và tỷ giá được cấu hình.

Trong dịch vụ **SAP_FUNCTIONAL**, người triển khai cần cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán liên phân hệ. Chủ đề **Thuế và ngoại tệ** đặc biệt dễ phát sinh sai lệch nếu dùng nhầm số tiền trên hóa đơn, tiền tệ của company code, tiền tệ tập đoàn hoặc tiền tệ báo cáo thuế. Vì vậy, mục đích bài này là giải thích **tiền tệ chứng từ**, **tiền tệ đơn vị kế toán** và **các tiền tệ bổ sung**, rồi chỉ ra cách kiểm tra chúng trong chứng từ SAP.

Học xong bài, bạn có thể:

1. Gọi tên và nhận biết đúng document/transaction currency, company code currency và các parallel currencies.
2. Giải thích dữ liệu tỷ giá, ngày quy đổi, loại tỷ giá và chính sách làm tròn làm thay đổi giá trị ghi sổ.
3. Đối chiếu một nghiệp vụ qua MM, SD, FI, CO mà không cộng nhầm các số tiền thuộc những tiền tệ khác nhau.
4. Phân biệt chênh lệch tỷ giá khi **thanh toán/clearing** với định giá lại khoản mục ngoại tệ còn mở vào cuối kỳ.
5. Kiểm tra chứng từ thuế và bút toán FI có cùng cơ sở số tiền, mã thuế, ngày thuế, tiền tệ và tỷ giá phù hợp.

> **Giới hạn:** Các tên currency type, lượng tiền tệ lưu trên một ledger và các trường dữ liệu cụ thể phụ thuộc SAP ERP/ECC, SAP S/4HANA, phiên bản và cấu hình. Ví dụ thuế suất/tỷ giá bên dưới là **giả định học tập**, không khẳng định thuế suất hay tỷ giá pháp lý đang áp dụng. Quy trình thực tế phải theo luật thuế và cấu hình đã được doanh nghiệp phê duyệt.

## 2. Ba lớp tiền tệ cần phân biệt

### 2.1. Tiền tệ chứng từ (document currency / transaction currency)

Đây là đồng tiền dùng để ghi nhận **giá trị giao dịch trên chứng từ kế toán**. Ví dụ nhà cung cấp xuất hóa đơn bằng USD và FI invoice được post bằng USD thì **USD** là tiền tệ chứng từ FI. Trong nhiều cách diễn giải kế toán SAP, *transaction currency* là cách gọi tiền tệ giao dịch của khoản ghi nhận; nên kiểm tra đúng **đối tượng và trường dữ liệu** vì một sales order, purchase order, invoice, thanh toán hoặc tài liệu kế toán có thể sở hữu các trường tiền tệ riêng.

Đối với một bút toán FI bằng ngoại tệ, số tiền chứng từ là **số danh nghĩa giao dịch**: hóa đơn 1.100 USD vẫn là 1.100 USD ngay cả khi tỷ giá VND/USD thay đổi ngày hôm sau. Thay đổi tỷ giá thường tạo chênh lệch hoặc một lần định giá lại ở tiền tệ sổ sách, không tự sửa mệnh giá hóa đơn ban đầu.

### 2.2. Tiền tệ đơn vị kế toán (company code currency / local currency)

Mỗi **company code** được gán một tiền tệ làm cơ sở ghi sổ kế toán, thường gọi là **company code currency** hoặc **local currency**. Đây là tiền tệ ở cấp tổ chức kế toán, **không phải** tiền tệ mà mọi giao dịch bắt buộc phải nhập.

Trong bài, giả định company code **C001** có tiền tệ **VND**. Khi kế toán post hóa đơn bằng USD, SAP có thể lưu song song số tiền USD và giá trị quy đổi VND phục vụ sổ cái theo cấu hình. Nếu hai company code có local currencies khác nhau, cùng một loại chứng từ USD có thể tạo số tiền local không giống nhau do tỷ giá, ngày, quy tắc và tổ chức.

### 2.3. Các tiền tệ bổ sung (*additional / parallel currencies*)

Doanh nghiệp có thể cần thêm các tiền tệ để hợp nhất tập đoàn, quản trị hoặc các yêu cầu pháp lý khác. Một số **currency types** thường gặp:

| Nhóm tiền tệ | Mục đích | Minh họa |
|---|---|---|
| **Document/transaction currency** (thường ký hiệu currency type 00 trong ngữ cảnh phù hợp) | Thể hiện số tiền giao dịch gốc | USD trên hóa đơn |
| **Company code currency** (thường type 10) | Ghi sổ của đơn vị kế toán | VND của C001 |
| **Group currency** (thường type 30) | Báo cáo/hợp nhất theo đồng tiền tập đoàn | EUR |
| **Hard currency**, **index-based currency** hoặc loại tiền tệ khác | Phục vụ nhu cầu pháp lý/báo cáo đặc thù khi có cấu hình | Chỉ xuất hiện nếu triển khai thực tế yêu cầu |
| **Controlling area currency** | Phục vụ các đối tượng và báo cáo CO trong bối cảnh kiểm soát chi phí | Có thể trùng hoặc khác tiền tệ company code tùy cấu hình |

**Currency type không phải currency code.** Chẳng hạn **10** mô tả vai trò tiền tệ company code trong mô hình tương ứng, còn **VND** là mã đồng tiền. **30** là vai trò group currency phổ biến, còn **EUR** là mã tiền. Không nên suy ra tất cả hệ thống đều có cùng số lượng additional currencies hoặc cùng trường dữ liệu khi chưa xem cấu hình ledger.

**Parallel currencies không đồng nghĩa reporting currency tùy chọn trên màn hình.** Một số tiền được ghi nhận và duy trì theo cấu hình ledger; một báo cáo có thể thực hiện quy đổi tại thời điểm xem. Hai trường hợp dùng tỷ giá và mốc thời gian khác nhau nên không nhất thiết cho kết quả bằng nhau.

### 2.4. Bảng phân biệt nhanh

| Tiêu chí | Tiền tệ chứng từ | Tiền tệ đơn vị kế toán | Tiền tệ bổ sung |
|---|---|---|---|
| Nguồn xác định | Đồng tiền của nghiệp vụ/chứng từ FI | Cấu hình company code | Cấu hình ledger/currency types, tổ chức và cách quy đổi |
| Ví dụ | USD | VND | EUR |
| Ý nghĩa | Số nợ/phải thu/phải trả hoặc giá trị giao dịch gốc | Giá trị trên sổ của đơn vị | Giá trị để báo cáo theo góc nhìn khác |
| Có thể đổi sau khi post? | Không nên sửa mệnh giá chứng từ đã post bằng cách thay tỷ giá; phải theo quy trình điều chỉnh/đảo phù hợp | Thay đổi giá trị ghi sổ qua nghiệp vụ, clearing, valuation hợp lệ | Phụ thuộc ledger và nghiệp vụ điều chỉnh được hỗ trợ |
| Dùng để đối soát | Hóa đơn, đối tác, số tiền hợp đồng | Sổ cái, báo cáo đơn vị, FX gain/loss | Báo cáo tập đoàn, ledger và đối chiếu parallel values |

~~~mermaid
flowchart TD
    A["Chứng từ nghiệp vụ: Invoice 1.100 USD"] --> B["FI document currency: USD"]
    B --> C["Company code C001 / Local: VND"]
    B --> D["Ledger / Group: EUR"]
    C --> E["Ghi sổ và báo cáo C001 bằng VND"]
    D --> F["Báo cáo/hợp nhất bằng EUR"]
    B --> G["Đối chiếu hóa đơn và clearing bằng USD"]
~~~

## 3. Đường đi từ một tỷ giá đến ba số tiền

### 3.1. Thông tin cần xác nhận

Để giải thích số local và group currency, phải biết đủ:

- **From-currency và to-currency**: ví dụ USD → VND, USD → EUR.
- **Exchange rate type**: loại tỷ giá nghiệp vụ được cấu hình; **M** thường được dùng trong các ví dụ chuẩn nhưng **không mặc định** mọi posting đều dùng M.
- **Ngày xác định tỷ giá**: thường liên quan đến posting date hoặc ngày quy đổi được chứng từ/giao diện cung cấp; phải xem loại nghiệp vụ, exchange-rate date và quy tắc liên quan.
- **Cách yết tỷ giá và conversion factor**: quy đổi trực tiếp/gián tiếp và hệ số số lượng đơn vị tiền tệ. Không nhầm 1 USD = 25.000 VND với 1 VND = 25.000 USD.
- **Tỷ giá nhập tay hay tự xác định**: trong một số nghiệp vụ được phép nhập tỷ giá hoặc giá trị local trực tiếp; cần xem nguồn và quyền thay đổi.
- **Số chữ số thập phân và làm tròn** theo currency code, amount field, cấu hình kế toán và thuế.
- **Ledger và currency type** được cập nhật; không suy ra tỷ giá của group currency nhất thiết bằng tỷ giá USD/VND đảo ngược.

Công thức minh họa nếu tỷ giá được **yết đúng là VND cho 1 USD**, không có hệ số đặc biệt:

\[
\text{Số tiền VND} = \text{Số tiền USD} \times \text{Tỷ giá VND/USD}
\]

Nếu chứng từ có giá trị **1.100 USD** và tỷ giá **25.000 VND/USD**, ta được **27.500.000 VND**. Nếu đồng thời giả định tỷ giá **0,90 EUR/USD**, giá trị group là **990 EUR**. Đây là hai phép quy đổi theo **hai cặp tiền tệ**, không phải cộng thêm vào 1.100 USD.

### 3.2. Ví dụ định khoản FI-AP có ngoại tệ và thuế đầu vào

Giả sử **hóa đơn dịch vụ/chi phí** nhận trực tiếp trong FI, **không có PO và GR** để không trộn cơ chế GR/IR của nghiệp vụ mua hàng có nhập kho:

| Thuộc tính | Giá trị giả định |
|---|---|
| Company code | **C001** |
| Company code currency | **VND** |
| Group currency theo ledger áp dụng | **EUR** |
| Vendor invoice / FI document currency | **USD** |
| Giá trị trước thuế | **1.000 USD** |
| Thuế đầu vào giả định | **10% = 100 USD**; giả sử được hạch toán vào tài khoản thuế đầu vào riêng |
| Tổng phải trả nhà cung cấp | **1.100 USD** |
| Tỷ giá hạch toán VND | **1 USD = 25.000 VND** |
| Tỷ giá minh họa group EUR | **1 USD = 0,90 EUR** |
| Giả định khác | Không chiết khấu, phí, khấu trừ tại nguồn, sai lệch tỷ giá đầu kỳ hoặc điều chỉnh làm tròn |

**Bút toán minh họa theo các tiền tệ:**

| Dòng FI | Document USD | Local VND | Group EUR |
|---|---:|---:|---:|
| Nợ chi phí dịch vụ | 1.000 | 25.000.000 | 900 |
| Nợ thuế đầu vào | 100 | 2.500.000 | 90 |
| Có phải trả người bán (AP) | 1.100 | 27.500.000 | 990 |
| **Tổng Nợ / Tổng Có** | **1.100 / 1.100** | **27.500.000 / 27.500.000** | **990 / 990** |

**Lưu ý:** Bảng biểu diễn các số tiền **đều dương kèm hướng Nợ/Có** để dễ đọc. Khi lấy dữ liệu kỹ thuật, dấu âm/dương, debit/credit indicator và amount fields phải được diễn giải theo chuẩn của báo cáo; không tự cộng cùng một dòng ở ba currency rồi coi là ba lần hạch toán.

Kết quả có thể được đọc:

~~~text
Currency role                   Currency code   Tổng chứng từ
Document / transaction          USD             1.100,00
Company code / local            VND        27.500.000
Group (additional)              EUR               990,00

1.000 USD x 25.000 VND/USD = 25.000.000 VND (chi phí)
  100 USD x 25.000 VND/USD =  2.500.000 VND (thuế)
1.100 USD x 25.000 VND/USD = 27.500.000 VND (AP)
~~~

**Đối chiếu cân bằng phải thực hiện theo từng tiền tệ/ledger**, không cộng 1.100 + 27.500.000 + 990 rồi cho là giá trị giao dịch. Cũng không quy đổi lại con số VND bằng một tỷ giá mới để kết luận chứng từ cũ sai: cần biết tỷ giá và ngày hạch toán tại thời điểm chứng từ được post.

### 3.3. Vì sao tiền tệ chứng từ khác tiền tệ của PO, invoice và payment?

Trong quy trình mua hàng có PO, **PO currency** mô tả điều kiện mua; **goods receipt** phát sinh material document và định giá theo quy trình MM; **supplier invoice currency** là đồng tiền hóa đơn; còn **payment currency** có thể theo cách thanh toán được cấu hình. Chúng thường có liên hệ nhưng **không phải một trường duy nhất**.

Ví dụ PO bằng USD, GR được ghi nhận giá trị VND theo tỷ giá thời điểm GR, invoice đến sau theo tỷ giá khác. MM Invoice Verification và FI có thể ghi nhận chênh lệch giá/tỷ giá ở các tài khoản tùy loại định giá, price control và cấu hình. Không được áp dụng bút toán hóa đơn dịch vụ trực tiếp ở mục 3.2 nguyên xi cho invoice tham chiếu PO; trường hợp PO/GR cần xem **GR/IR, stock, price difference, exchange difference và accounting documents** tương ứng.

## 4. Chênh lệch tỷ giá khi thanh toán và khi định giá lại

### 4.1. Clearing một khoản phải trả bằng ngoại tệ

Tiếp tục ví dụ khoản phải trả **1.100 USD** đã ghi nhận **27.500.000 VND**. Giả sử sau đó nhà cung cấp được thanh toán **1.100 USD** qua tài khoản ngân hàng ngoại tệ; tại thời điểm clearing, quy tắc hạch toán hợp lệ áp dụng **25.200 VND/USD**, không có phí ngân hàng và không có chênh lệch được hạch toán trước. Giá trị local của khoản tiền chi là:

\[
1.100\ \text{USD} \times 25.200\ \text{VND/USD}
= 27.720.000\ \text{VND}
\]

Khoản phải trả được clearing theo local carrying amount ban đầu **27.500.000 VND**; chênh **220.000 VND** là **lỗ tỷ giá đã thực hiện (realized FX loss)** trong ví dụ. Bút toán minh họa:

| Dòng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả người bán | 27.500.000 | |
| Lỗ tỷ giá đã thực hiện | 220.000 | |
| Ngân hàng/tiền gửi ngoại tệ quy đổi | | 27.720.000 |
| **Cộng** | **27.720.000** | **27.720.000** |

Trong chiều tiền tệ giao dịch, nghĩa vụ **1.100 USD** được thanh toán bằng **1.100 USD**, nên dư AP USD = **0**. Việc phát sinh lỗ VND không có nghĩa hóa đơn gốc tăng từ 1.100 USD lên số USD khác.

**Không áp dụng một bút toán FX giống nhau cho mọi hình thức thanh toán.** Nếu tài khoản ngân hàng dùng đồng tiền khác, có phí, tỷ giá ngân hàng riêng, khoản đã ứng trước, partial clearing hoặc định giá cuối kỳ trước đó, kết quả phải được tính lại theo chứng từ thực tế. Giá trị group currency cũng phải theo tỷ giá và cấu hình group của giao dịch thanh toán, không mặc nhiên dùng **0,90 EUR/USD** của ngày hóa đơn.

### 4.2. Định giá lại ngoại tệ cuối kỳ (*foreign currency valuation*)

Nếu khoản phải trả **chưa thanh toán** tại cuối kỳ, doanh nghiệp có thể thực hiện foreign currency valuation theo quy định và chính sách kế toán áp dụng. Giả sử tại ngày định giá, tỷ giá VND/USD được chọn là **25.300** và chỉ xét khoản AP 1.100 USD:

~~~text
Giá trị sổ hiện tại trước định giá:    1.100 x 25.000 = 27.500.000 VND
Giá trị theo tỷ giá cuối kỳ giả định:  1.100 x 25.300 = 27.830.000 VND
Chênh lệch định giá:                                  330.000 VND
~~~

Khoản **330.000 VND** phản ánh chênh lệch đánh giá **chưa thực hiện** trong tình huống này, vì hóa đơn còn mở. Cách tạo chứng từ định giá, account determination, phân biệt nhóm tài khoản, hạch toán lại ở kỳ kế tiếp và cách xem lịch sử định giá phụ thuộc phương pháp/ledger và phiên bản SAP được cấu hình.

**Hai trường hợp độc lập:** mục 4.1 giả định thanh toán trước khi định giá kỳ; mục 4.2 giả định hóa đơn vẫn còn mở. **Không cộng 220.000 và 330.000 VND** như hai khoản lỗ của cùng một giao dịch trong cùng lịch sử nếu không có các chứng từ định giá và clearing thực tế chứng minh trình tự đó.

| So sánh | Chênh lệch tỷ giá đã thực hiện | Định giá lại cuối kỳ |
|---|---|---|
| Trigger | Thanh toán/clearing hoặc giao dịch hiện thực hóa chênh lệch | Chạy đánh giá các khoản ngoại tệ còn mở hoặc số dư theo chính sách |
| Khoản mục | Giao dịch được tất toán/toàn bộ hoặc một phần | Open item/balance còn tồn tại tại ngày valuation |
| Trọng tâm | Chênh local carrying amount và giá trị clearing | Chênh carrying amount và giá trị quy đổi tại valuation date |
| Chứng từ | Payment, clearing, FX posting | Valuation run, valuation document và lần đảo nếu chính sách yêu cầu |
| Lưu ý | Partial settlement, bank rates, group currency | Ngày, phương pháp, ledger, account grouping và reversal logic |

## 5. Tiền tệ và thuế: có liên quan nhưng không phải cùng một khái niệm

### 5.1. Tiền tệ thuế khác vai trò với parallel currency

Thuế liên quan **tax code, tax procedure, tax base, tax rate, tax jurisdiction/đặc thù địa phương, tax date và reporting requirements**. Trong một nghiệp vụ ngoại tệ, thuế có thể được tính trên **document currency**, sau đó quy đổi để ghi sổ và kê khai; nhưng quy tắc xác định cơ sở thuế, ngày tỷ giá và đồng tiền kê khai phải theo pháp luật và thiết lập địa phương thực tế.

Một **VAT reporting currency** hoặc đồng tiền kê khai có thể là yêu cầu riêng của báo cáo/đối tác/cơ quan quản lý. Nó **không tự đồng nghĩa** với *group currency* hay một additional currency đang lưu trên ledger. Dù trùng mã tiền VND, nguồn quy đổi và thời điểm áp dụng có thể khác nếu quy tắc thuế quy định khác.

### 5.2. Điểm đối chiếu chứng từ thuế

| Trục kiểm tra | Câu hỏi nghiệp vụ |
|---|---|
| Mã thuế | Tax code nào được nhập/xác định? Có hiệu lực cho loại hàng/dịch vụ và pháp nhân không? |
| Tax base | Số tiền tính thuế gồm/không gồm khoản nào theo nghiệp vụ? |
| Thuế suất | Thuế suất nào áp dụng đúng kỳ, đối tượng, nơi giao dịch? |
| Tax currency | Giá trị thuế trên chứng từ và giá trị dùng cho khai thuế theo tiền tệ nào? |
| Exchange-rate date | Ngày quy đổi để hạch toán và để lập báo cáo thuế có giống nhau theo quy định không? |
| Làm tròn | Số lẻ và quy tắc làm tròn trên invoice, FI posting, báo cáo thuế? |
| Đối ứng kế toán | Thuế đầu vào/đầu ra được ghi tài khoản nào, được khấu trừ hay tính vào chi phí? |
| Dữ liệu nguồn | Supplier/customer invoice, SD billing, FI document, tax line, reversal/credit memo? |

Trong ví dụ mục 3, **10%** chỉ là thuế suất giả định và **100 USD** chỉ là tax amount được mô hình hóa. Không suy ra mọi hóa đơn USD tại Việt Nam đều có VAT 10%, thuế đầu vào luôn được khấu trừ hay tất cả nghiệp vụ đều dùng tỷ giá của FI posting để kê khai. Nếu có withholding tax, reverse charge, thuế nhập khẩu hoặc tax jurisdiction riêng, ma trận kiểm soát phải bổ sung các sự kiện và tài khoản tương ứng.

### 5.3. Sai lệch nhỏ do làm tròn

Hệ thống có thể làm tròn theo dòng hoặc tổng chứng từ, theo số chữ số thập phân của đồng tiền và quy tắc thuế. Ví dụ để kiểm chứng **toán học**, nếu một khoản cơ sở được quy đổi từ **3,33 USD** theo tỷ giá **25.123 VND/USD**, kết quả chưa làm tròn là:

~~~text
3,33 x 25.123 = 83.658,59 VND
Nếu mô hình VND không dùng phần lẻ và áp dụng làm tròn gần nhất:
=> 83.659 VND
~~~

Đây chỉ là mô hình làm tròn minh họa; quy tắc của SAP phải xem **currency decimal settings** và cách hệ thống tính tax base/line items. Đừng nhân một tổng USD đã làm tròn rồi kết luận FI local sai vài đơn vị tiền nếu hệ thống quy đổi và làm tròn theo từng dòng.

## 6. Tác động liên phân hệ của một giao dịch ngoại tệ

| Phân hệ / tình huống | Tiền tệ/giá trị bắt đầu | Tiền tệ/giá trị nhận cần kiểm tra | Rủi ro nếu nhầm |
|---|---|---|---|
| **MM Purchasing – PO** | PO currency, unit price và order quantity | Điều kiện mua, giá trị cam kết và dữ liệu chuyển sang GR/invoice | So PO USD với GL local VND trực tiếp |
| **MM Inventory – GR** | Material, quantity/UoM, PO reference, valuation | Material document, local inventory value, GR/IR và accounting document theo cấu hình | Nhầm GR quantity với invoice amount hoặc dùng tỷ giá invoice cho GR |
| **MM Invoice Verification** | Supplier invoice currency, amount/tax, PO/GR reference | AP, GR/IR, price difference, tax và accounting documents | Quy lỗi toàn bộ chênh VND cho tỷ giá dù có sai lệch giá hoặc thuế |
| **SD Sales order** | Condition price, sales document currency | Giá bán/giá trị đơn, điều kiện ngày giao, yêu cầu billing | Tưởng sales order đã ghi revenue/AR |
| **SD Billing → FI** | Billing currency, net amount, tax, payer | FI-AR, revenue, tax, local/parallel amounts theo tỷ giá và accounting status | Lệch kỳ billing/FX, báo revenue trước khi FI posting |
| **PP Manufacturing** | BOM quantity, work center hoạt động, material valuation | Goods issue/receipt, order cost, variance, FI/CO postings | Nhầm số tiền CO trong controlling currency với document currency của MM |
| **CO / controlling** | Cost objects, activity prices, controlling area currency | Actual/plan amounts, allocation, settlement và ledger values | Cộng số liệu các currency types hoặc giả định CO currency luôn là VND |
| **FI-AP/AR clearing** | Open item trong document currency, local carrying amount | Payment, clearing, FX difference, currency gains/losses | Ghi chênh tỷ giá vào hóa đơn gốc hoặc làm mất dòng lỗ/lãi |
| **FI close / reporting** | Balances và open items chưa thanh toán | Foreign currency valuation, parallel ledger/currency, consolidation | Định giá lại trùng, sai kỳ hoặc sai rate type |

Một đơn hàng bán 1.000 USD **chưa phải** doanh thu hạch toán 1.000 USD chỉ vì đã được tạo. Cần xác định sự kiện **billing/release to accounting**, posting date, tax và điều kiện FI thực tế. Cũng không thể kết luận giá trị inventory trong MM phải đúng bằng giá mua quy đổi tại ngày invoice vì cách định giá, stock status và thời điểm nhận hàng có thể khác.

## 7. Cấu hình và nơi kiểm tra trên SAP

### 7.1. Các lớp cấu hình

| Lớp thiết lập | Câu hỏi cần xác minh | Ví dụ vị trí/chức năng kiểm tra |
|---|---|---|
| Company code | C001 được gán tiền tệ local nào? | Company code global parameters, ví dụ **OBY6** khi áp dụng |
| Exchange rate | Rate type, cặp tiền, valid-from date, direct/indirect quotation và translation ratio? | Cấu hình tỷ giá và duy trì tỷ giá như **OB08**, tỷ lệ quy đổi theo đường cấu hình được dùng |
| Ledger/currency types | Ledger nào lưu những currency types nào; source/cách tính và quan hệ với company code? | **OB22** với các kịch bản ECC phù hợp; cấu hình ledger/currencies của **S/4HANA**, ví dụ **FINSC_LEDGER** khi áp dụng |
| Currency decimals | Đồng tiền có mấy số lẻ theo cấu hình SAP? | Dữ liệu currency decimal settings, ví dụ bảng customizing **TCURX** theo môi trường |
| Accounting document | Document currency, exchange rate/date, local/parallel amounts, rate source? | Hiển thị chứng từ **FB03** hoặc journal entry ứng dụng Fiori |
| G/L và journal line items | Amount theo currency type và ledger, account, posting key/debit-credit indicator? | G/L line-item/report tương ứng; **ACDOCA** trong S/4HANA, **BSEG/BKPF** và các cấu trúc liên quan khi áp dụng |
| Supplier/customer open items | Document amount, local amount, clearing date, clearing document, residual/partial? | Báo cáo AP/AR, ví dụ **FBL1N/FBL5N** nếu được hỗ trợ |
| Valuation | FX valuation method, run date, accounts, ledger và reversal? | Quy trình/app foreign currency valuation được triển khai |
| Tax | Tax code/procedure, tax base, reporting date/currency, tax line/account | FI tax configuration, báo cáo thuế và chứng từ FI thực tế |

Ví dụ trong nhiều triển khai FI cổ điển, số tiền theo document currency và local currency xuất hiện trong các trường **WRBTR** và **DMBTR** ở dòng chứng từ tương ứng. Trong S/4HANA Universal Journal, các amounts/currency types có thể được phản ánh bởi **WSL** (transaction currency amount), **HSL** (company code currency amount) và **KSL** (group currency amount) theo cấu hình thông dụng. **Không viết truy vấn tự động chỉ dựa vào ba trường này** nếu hệ thống có cấu hình ledger/currency type khác: phải kiểm tra các trường currency code, ledger, valuation view và nguồn báo cáo. Tên trường kỹ thuật được nêu nhằm định hướng đối chiếu, không thay thế data dictionary của hệ thống thật.

**Thay đổi tiền tệ company code hoặc currency configuration trên hệ thống đã có giao dịch là quyết định thiết kế lớn.** Kiểm tra hệ quả chuyển đổi và quy trình triển khai chính thức; không tự đổi để làm cho chứng từ đang lệch khớp tức thời.

### 7.2. Trình tự truy vết một sai lệch tiền tệ

1. **Chỉ đúng nghiệp vụ và chứng từ:** invoice/GR/billing/payment, source document number + year/item + company code và target accounting document.
2. **Khóa kỳ và ngày:** document date, posting date, currency translation date, tax date nếu có, clearing/valuation date.
3. **Định danh currency role:** document currency code, company code local currency, ledger, additional currency type/code; xác nhận các trường amount/dấu Nợ-Có.
4. **Đọc tỷ giá thực dùng:** exchange rate type, rate date, quotation/factor, nhập tay hay tự xác định; không lấy tỷ giá hôm nay để kiểm chứng bút toán cũ.
5. **Tái tính theo từng dòng:** amount, tax, currency decimals, rounding, được phép điều chỉnh giá trị local hay không.
6. **Đối soát bút toán:** số Nợ/Có cân bằng trong từng currency theo quy tắc ledger; kiểm tra FI document và liên kết MM/SD/CO.
7. **Xem sự kiện tiếp theo:** reversal, credit memo, partial payment, clearing, FX valuation, valuation reversal, tax adjustment và posting khác kỳ.
8. **Khoanh vùng nguyên nhân:** sai dữ liệu nguồn, mapping, tỷ giá, cấu hình currency type, tax, valuation hoặc cách báo cáo; sửa bằng quy trình được cho phép và giữ audit trail.

~~~mermaid
flowchart TD
    A["Phát hiện số tiền khác nhau"] --> B["Xác định cùng chứng từ và currency type?"]
    B -->|Không| C["Chuẩn hóa khóa, ledger, tiền tệ"]
    B -->|Có| D["So ngày, rate type, tỷ giá và factor"]
    C --> D
    D --> E["Kiểm tra amount, thuế, rounding theo dòng"]
    E --> F["Đối chiếu FI posting + MM/SD/CO source"]
    F --> G{"Có clearing/valuation/reversal?"}
    G -->|Có| H["Theo dõi chứng từ tiếp nối và FX difference"]
    G -->|Không| I["Đối soát với nguồn ban đầu"]
    H --> J["Kết luận nguyên nhân và khắc phục"]
    I --> J
~~~

## 8. Tình huống thực hành kết hợp nhiều tiền tệ

Giả sử trong kỳ **01/2027**, company code **C001** ghi sổ **VND**, đồng tiền tập đoàn **EUR** và công ty nhận hóa đơn dịch vụ vào ngày **12/01/2027**:

| Mã dữ liệu học tập | Giá trị |
|---|---|
| Company code / local currency | C001 / VND |
| Vendor | SUP-01 |
| Invoice FI reference | INV-US-027 |
| Document currency | USD |
| Net amount | 1.000 USD |
| Tax amount | 100 USD theo thuế suất giả định 10% |
| Invoice gross / AP | 1.100 USD |
| VND/USD posting rate | 25.000 VND cho 1 USD |
| EUR/USD group rate | 0,90 EUR cho 1 USD |
| Payment case A | Thanh toán toàn bộ 1.100 USD, giả định rate 25.200 VND/USD |
| Valuation case B | **Không thanh toán**, định giá tại 31/01/2027 với rate 25.300 VND/USD |

**Yêu cầu người học:**

1. Chỉ ra đâu là document currency, local currency và additional currency. Currency code **EUR** có phải tự động là tiền tệ khai thuế của C001 không?
2. Tính net expense, input tax và AP theo VND và EUR trong thời điểm post invoice. Giải thích tại sao không được cộng USD, VND và EUR với nhau.
3. Với **case A**, tính FX gain/loss bằng VND khi clearing và xác nhận số USD còn phải trả.
4. Với **case B**, tính chênh lệch định giá cuối kỳ và phân biệt nó với case A.
5. Nêu ít nhất sáu trường hoặc bằng chứng SAP phải xem nếu báo cáo FI hiện **27.720.000 VND** nhưng kế toán đang so với hóa đơn gốc **27.500.000 VND**.
6. Nếu invoice thuộc quy trình có PO/GR thay vì hóa đơn dịch vụ trực tiếp, cần bổ sung những đối tượng nào trước khi kết luận chênh lệch là FX?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. USD = tiền tệ chứng từ; VND = tiền tệ đơn vị C001; EUR = tiền tệ tập đoàn được cấu hình. EUR **không tự đồng nghĩa** tiền tệ khai thuế.
2. Chi phí = **25.000.000 VND / 900 EUR**; thuế = **2.500.000 VND / 90 EUR**; AP = **27.500.000 VND / 990 EUR**. Mỗi con số thể hiện cùng nghiệp vụ trong một currency role; cần cân bằng Nợ/Có theo từng tiền tệ.
3. Case A: **1.100 × 25.200 = 27.720.000 VND**; lỗ tỷ giá đã thực hiện **27.720.000 − 27.500.000 = 220.000 VND**; AP còn mở **0 USD** nếu clearing toàn bộ hợp lệ.
4. Case B: **1.100 × 25.300 = 27.830.000 VND**, chênh định giá **330.000 VND** khi AP chưa thanh toán. Hai case là phương án độc lập, không cộng các chênh này.
5. Kiểm tra invoice/FI document ID, company code và ledger, document currency và amount, local currency/amount, exchange rate type/date/actual rate/factor, tax line, clearing document/payment date, valuation history, posting date, debit/credit sign và chính sách rounding.
6. Thêm PO currency/amount, GR material document, valuation của inventory hoặc expense, GR/IR balance, MM invoice document, price difference, exchange difference và FI documents liên quan; nhận diện đúng thời điểm GR so với invoice.

</details>

## 9. Ma trận kiểm thử các tình huống dễ nhầm

| Test | Điều kiện | Kết quả cần kiểm tra |
|---|---|---|
| **FX01 – Invoice ngoại tệ** | FI invoice 1.100 USD, C001 VND | Lưu đúng USD document, local VND, group EUR theo cấu hình |
| **FX02 – Đổi rate date** | Cùng USD amount nhưng posting/rate date hoặc loại tỷ giá khác | Local/parallel có thể khác; kiểm chứng nguồn rate và ngày |
| **FX03 – Đồng tiền chứng từ bằng local** | Invoice VND ở C001 VND | Document/local cùng code; không suy ra mọi additional currency cũng VND |
| **FX04 – Thiếu group currency** | Người dùng mong EUR nhưng ledger chưa cấu hình | Kết luận theo cấu hình/ledger; không tạo EUR amount thủ công trong báo cáo để coi là đã post |
| **FX05 – Thanh toán toàn bộ** | 1.100 USD thanh toán tại 25.200 VND/USD | AP USD = 0; phân tích FX difference 220.000 VND theo giả định |
| **FX06 – Thanh toán từng phần** | Chỉ thanh toán 600 USD | Theo dõi phần còn mở/clearing và tỷ giá từng sự kiện; không tính như full payment |
| **FX07 – Định giá cuối kỳ** | AP 1.100 USD còn mở, 25.300 VND/USD | Xác định chênh valuation 330.000 VND và chứng từ valuation/reversal phù hợp |
| **FX08 – Có valuation trước clearing** | Khoản phải trả đã được đánh giá lại rồi thanh toán kỳ sau | Truy chứng từ valuation/reversal và clearing; không cộng chênh hai lần |
| **FX09 – Thuế ngoại tệ** | Net USD, tax USD, local VND | Tax code/base/rate, tax date/reporting currency và rounding phù hợp |
| **FX10 – PO/GR và MIRO** | PO USD, GR và invoice khác thời điểm | Đối chiếu GR/IR, stock valuation, price/FX differences; không mặc định invoice trực tiếp |
| **FX11 – Lệch nhỏ do rounding** | Nhiều line items với số lẻ và currency decimals | So các dòng, method rounding và tổng trong từng currency |
| **FX12 – Cross-period** | Invoice cuối tháng, clearing/valuation tháng sau | Tách posting date, currency translation date, clearing date và kỳ report |
| **FX13 – Ledger khác nhau** | Company code có nhiều ledgers/currency settings | So cùng ledger, currency type và valuation view trước khi kết luận sai |
| **FX14 – Reversal/credit memo** | Đảo invoice hoặc tạo credit memo bằng ngoại tệ | Giữ tham chiếu và đối soát số tiền theo currency type, date/rate và trạng thái thật |

## 10. Checklist SAP Functional trước khi kết luận sai lệch

- [ ] Đã xác định **document currency code** và **document amount** của chứng từ kế toán đang kiểm.
- [ ] Đã xác nhận **company code currency** từ cấu hình company code, không suy từ tên hoặc vị trí doanh nghiệp.
- [ ] Đã xem **ledger/currency types** và những additional currencies được cấu hình thực tế.
- [ ] Đã phân biệt **PO/sales order/invoice/billing/payment currency** theo đúng đối tượng và sự kiện.
- [ ] Đã truy được **exchange rate type, rate date, quotation, conversion factor** và nguồn tỷ giá sử dụng.
- [ ] Đã kiểm tra **tax code, base, rate, tax currency/reporting rules, tax date** và quy tắc làm tròn áp dụng.
- [ ] Đã tái tính số tiền local/parallel theo **từng dòng**, cùng đơn vị tiền và dấu Nợ/Có.
- [ ] Đã đối chiếu chứng từ FI với sự kiện MM, SD hoặc CO liên quan nếu có.
- [ ] Đã kiểm tra **payment/clearing, realized FX, foreign currency valuation, reversal** và cutoff theo kỳ.
- [ ] Đã lưu bằng chứng số chứng từ, company code, ledger, posting date, currencies, amounts và nguyên nhân sai lệch.

**Nguyên tắc ghi nhớ:** một giao dịch chỉ có một **ý nghĩa nghiệp vụ** nhưng có thể được phản ánh bằng nhiều số tiền tương ứng các **vai trò tiền tệ khác nhau**. Muốn xác nhận giá trị đúng trên SAP, phải gắn **currency role + currency code + amount + exchange-rate context + ledger + business event** với nhau. Chỉ khi so đúng những thuộc tính này mới phân biệt được chênh lệch tỷ giá hợp lệ với lỗi cấu hình, dữ liệu chứng từ, thuế hoặc đối soát liên phân hệ.
