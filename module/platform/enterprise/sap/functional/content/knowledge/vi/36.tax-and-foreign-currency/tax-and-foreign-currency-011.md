# Tài liệu hóa giả định để tránh áp dụng cấu hình thuế hoặc tỷ giá chung cho mọi đơn vị

## 1. Vì sao phải tài liệu hóa giả định theo từng đơn vị?

Một tập đoàn vận hành SAP có thể dùng chung một hệ thống nhưng có nhiều **company code (mã công ty)**, pháp nhân, quốc gia, loại hình giao dịch và đồng tiền. Hai chứng từ có cùng vật tư, giá bán và đồng tiền giao dịch chưa chắc phải có cùng **mã thuế, thuế suất, thời điểm xác định thuế, cách quy đổi ngoại tệ hoặc tài khoản hạch toán**. Các quy tắc này có thể khác nhau theo phạm vi pháp lý, đăng ký thuế, nơi cung ứng/nhận hàng, loại đối tác, loại hàng hóa, ngày hiệu lực và cấu hình sổ kế toán.

Trong chương **Thuế và ngoại tệ** của mô-đun **SAP_FUNCTIONAL**, nhiệm vụ của chuyên viên nghiệp vụ là **cấu hình và kiểm chứng các quy trình liên quan FI, CO, MM, SD, sản xuất và logistics**, đồng thời đối chiếu dữ liệu chủ, chứng từ và bút toán để tìm nguyên nhân sai lệch. Bài này tập trung vào một biện pháp kiểm soát cụ thể: **ghi lại và xác minh giả định trước khi dùng chúng để thiết kế, cấu hình, kiểm thử hoặc giải thích kết quả SAP**.

Ví dụ về hai câu dễ dẫn đến sai:

> “Tất cả đơn vị dùng mã thuế A1 vì ở công ty mẫu A1 là thuế bán hàng thông thường.”

> “Mọi chứng từ USD dùng tỷ giá M tại posting date, vì một hóa đơn mẫu đã chạy theo cách đó.”

Hai mệnh đề trên **chưa chứng minh được phạm vi áp dụng**. Có thể mã thuế chỉ hợp lệ cho một quốc gia/nghiệp vụ; một chứng từ khác dùng tỷ giá cố định, loại tỷ giá khác hoặc ngày quy đổi riêng. Cần chuyển mỗi mệnh đề thành **giả định có phạm vi, nguồn bằng chứng, trạng thái xác minh và người phê duyệt**.

Sau bài học, người học có thể:

1. Phân biệt **quy tắc pháp lý**, **thiết kế nghiệp vụ**, **cấu hình SAP**, **giả định chưa xác nhận** và **kết quả quan sát trên chứng từ**.
2. Xác định các chiều làm thay đổi thuế và tỷ giá: pháp nhân, quốc gia, giao dịch, đối tác, hàng hóa, loại tiền, ngày hiệu lực và ledger.
3. Lập **assumption register** (sổ giả định) và **decision log** đủ truy vết cho từng company code, quốc gia, luồng P2P/O2C và tình huống ngoại lệ.
4. Thiết kế ma trận kiểm thử có **kỳ vọng khác nhau theo đơn vị**, thay vì sao chép một kết quả chung.
5. Đối chiếu chứng từ nguồn, tài khoản FI, đối tượng CO, số tiền và các mốc ngày khi giả định bị bác bỏ.

**Giới hạn học thuật:** Các thuế suất, tỷ giá, tên mã thuế, company code và phép tính trong bài đều **giả định để minh họa**. Chúng không xác nhận quy định thuế, chính sách tỷ giá hoặc yêu cầu khai báo hiện hành ở bất kỳ quốc gia nào. Doanh nghiệp phải xác minh với bộ phận Thuế/Pháp chế/Tài chính và tài liệu quy định có hiệu lực trước khi áp dụng.

## 2. Phân biệt phạm vi cấu hình, không coi “dùng chung SAP” là “cùng cách xử lý”

### 2.1. Các chiều xác định phạm vi

| Chiều cần ghi | Ví dụ dữ liệu | Vì sao quan trọng? |
|---|---|---|
| **Client/system và release** | SAP S/4HANA, client triển khai | Một số cấu hình/dữ liệu dùng chung trong client, nhưng kết quả chịu ảnh hưởng điều kiện nghiệp vụ và tổ chức. |
| **Company code** | C100, C200 | Xác định đơn vị kế toán, đồng tiền local, fiscal year variant và nhiều điều kiện ghi sổ. |
| **Quốc gia/khu vực và nơi đăng ký thuế** | Quốc gia A/B, mã đăng ký thuế | Tax procedure, hình thức hóa đơn, thuế suất và thẩm quyền thuế có thể khác nhau. |
| **Plant, storage location, địa điểm giao/nhận** | P110/R001, điểm giao khách | Giúp xác định giao dịch nội địa, xuất/nhập khẩu, xuất xứ/đích đến trong các luồng có liên quan. |
| **Sales area, purchasing organization** | S100/10/00, POrg100 | Ảnh hưởng nguồn dữ liệu giao dịch và các điều kiện xác định giá/thuế; không phải pháp nhân thay cho company code. |
| **Loại giao dịch** | Bán nội địa, mua hàng, dịch vụ, nhập khẩu, liên công ty | Một pháp nhân có thể áp dụng cách xử lý thuế khác nhau cho từng kịch bản. |
| **Khách hàng/nhà cung cấp** | Phân loại thuế, quốc gia, đăng ký | Có thể ảnh hưởng xác định thuế hoặc withholding tax. |
| **Vật tư/dịch vụ** | Tax classification, loại hàng | Cùng khách hàng nhưng loại vật tư khác có thể chịu thuế khác. |
| **Ngày hiệu lực và ngày thuế** | Ngày giao hàng, ngày hóa đơn, tax date | Quy tắc có thể thay đổi theo thời gian; không suy ngay ngày tính thuế bằng posting date. |
| **Document/local/group currency** | USD/VND/EUR | Mỗi loại tiền là một giá trị khác nhau cần chỉ rõ currency type, tỷ giá và ngày quy đổi. |
| **Ledger, accounting principle** | Ledger chính/phụ nếu có | Tùy cấu hình, có thể có các số tiền hoặc quy tắc kế toán khác nhau. |

**Điểm phân biệt:** cấu hình tỷ giá như exchange-rate type, bảng tỷ giá và cặp tiền có thể được duy trì dùng chung trong một client; tuy nhiên **quy tắc lựa chọn** loại tỷ giá, ngày quy đổi, tỷ giá nhập tay hoặc cố định vẫn phụ thuộc ứng dụng và chứng từ. Tương tự, mã thuế có thể được duy trì theo thủ tục thuế/quốc gia rồi được nhiều công ty sử dụng, nhưng **không suy ra mọi công ty, nghiệp vụ hoặc kỳ đều phải chọn cùng mã**.

### 2.2. Những gì cần xác minh riêng về thuế

- **Phạm vi pháp lý:** pháp nhân/đăng ký thuế, nơi phát sinh nghĩa vụ thuế, quốc gia hoặc tax jurisdiction, địa điểm cung ứng/nhận hàng.
- **Bản chất giao dịch:** hàng hóa/dịch vụ, mua/bán, nội địa/xuyên biên giới, miễn/không chịu thuế, đối tượng không khấu trừ, xuất nhập khẩu, giao dịch liên công ty.
- **Loại thuế và vai trò:** input tax, output tax, withholding tax, reverse charge hoặc các loại thuế/điều chỉnh đặc thù, nếu nghiệp vụ có.
- **Căn cứ tính:** taxable base, thuế suất, mức làm tròn, phụ phí/chiết khấu/vận chuyển, phân bổ chi phí, tax included hay tax excluded.
- **Ngày áp dụng:** ngày hóa đơn, tax point, ngày giao/nhận hoặc mốc khác theo chính sách và quy định; ngày hiệu lực của mã thuế/điều kiện.
- **Hạch toán và báo cáo:** G/L tax account, recoverable/non-recoverable tax, tax jurisdiction, báo cáo theo pháp nhân và kỳ, sổ/ledger có liên quan.
- **Cơ chế xác định:** tax code do người dùng nhập, tax condition của SD, thuế trên PO/MIRO, tax engine bên ngoài hoặc localization; không mặc định một nguồn đúng cho mọi quy trình.

Trong SAP, **tax code** không phải luôn tự quyết định toàn bộ kết quả thuế. Đối với SD, hệ thống có thể xác định thuế thông qua **pricing/tax condition**, tax classification của khách hàng/vật tư, địa điểm xuất/nhận và điều kiện cấu hình. Trong FI/MM, mã thuế và quy tắc tính thuế có thể được nhập hoặc xác định theo quy trình. Cần lưu chính xác **mã thuế được chọn ở đâu**, **tax procedure nào**, **tax rate/condition record nào** và **ai chịu trách nhiệm phê duyệt kết quả**.

### 2.3. Những gì cần xác minh riêng về ngoại tệ

| Khái niệm | Câu hỏi bắt buộc | Sai sót khi dùng một giả định chung |
|---|---|---|
| **Document/transaction currency** | Chứng từ ghi bằng đồng nào? | So USD của PO với VND của FI như cùng đơn vị. |
| **Company code/local currency** | Company code dùng đồng nào? | Áp tỷ giá USD→VND cho pháp nhân ghi sổ bằng EUR. |
| **Group/parallel currency** | Báo cáo đang xem currency type nào, ledger nào? | Cộng các cột local và group hoặc nhầm mục đích định giá. |
| **Exchange-rate type** | Loại tỷ giá nào được nghiệp vụ sử dụng? | Mặc định tất cả chứng từ dùng một loại tỷ giá, dù ứng dụng có quy tắc khác. |
| **Rate source/quotation** | Tỷ giá từ bảng nào, nhập tay hay khóa trên chứng từ, chiều trực tiếp/gián tiếp? | Nhân khi phải chia hoặc bỏ qua translation ratio. |
| **Translation date** | Hệ thống chọn tỷ giá theo ngày nào? | Dùng document date để giải thích chứng từ dùng posting date hay ngày quy đổi riêng. |
| **Effective date/period** | Tỷ giá nào còn hiệu lực cho ngày nghiệp vụ? | Lấy tỷ giá hôm nay để tái tính một chứng từ tháng trước. |
| **Rounding/precision** | Đơn vị nhỏ nhất của tiền và quy tắc làm tròn? | Tạo chênh lệch giả khi quy đổi nhiều dòng và tổng hợp. |
| **Clearing/valuation** | Công nợ đã đánh giá lại hoặc thanh toán chưa? | Gộp realized và unrealized exchange difference vào một khoản. |

Để tái lập một số tiền, phải ghi **đồng tiền nguồn, đồng tiền đích, loại tỷ giá, ngày, tỷ giá thực dùng, chiều quy đổi, hệ số và cách làm tròn**. Chỉ ghi “USD/VND = 25.000” là chưa đủ để kiểm chứng.

## 3. Quy trình quản trị giả định trước khi thay đổi cấu hình

### 3.1. Phân loại tuyên bố

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| **Quy tắc đã được cơ quan có thẩm quyền xác nhận** | Bộ phận Thuế dẫn chiếu văn bản có hiệu lực cho đúng pháp nhân, giao dịch và ngày | Lưu nguồn, ngày hiệu lực và người xác nhận; đối chiếu cấu hình SAP với quy tắc. |
| **Thiết kế nghiệp vụ được duyệt** | Luồng nội địa dùng mã thuế theo tax classification và sales area cụ thể | Ghi quyết định thiết kế, người duyệt và kịch bản áp dụng. |
| **Quan sát từ hệ thống** | Một invoice C100 dùng rate type R1 và tax code T1 | Chỉ chứng minh trường hợp quan sát; chưa chứng minh phạm vi áp dụng toàn hệ thống. |
| **Giả định đang chờ xác minh** | C200 cũng dùng tax code T1 vì cùng dùng SAP client | Gắn trạng thái PENDING/BLOCKED; không triển khai hàng loạt dựa trên giả định. |
| **Ngoại lệ có điều kiện** | Khách hàng thuộc loại giao dịch đặc biệt dùng mã khác | Chỉ rõ điều kiện, hiệu lực, phê duyệt và test riêng. |

Người kiểm chứng phải phân biệt **cái hệ thống hiện làm** với **cái doanh nghiệp cần làm**. Một bản ghi dữ liệu chủ có thể phản ánh cấu hình sai; dùng nó làm căn cứ pháp lý sẽ khiến lỗi lan sang nhiều company code.

### 3.2. Mỗi giả định phải là một bản ghi kiểm toán được

Một **assumption register** có thể sử dụng các trường:

| Trường | Ý nghĩa |
|---|---|
| **Assumption ID / revision** | Khóa duy nhất, ví dụ TAX-C100-001, FX-C200-002; theo dõi phiên bản sửa. |
| **Tuyên bố có thể kiểm thử** | Ghi bằng câu cụ thể có điều kiện áp dụng, thay vì câu “mọi công ty như nhau”. |
| **Phạm vi tổ chức** | Client/system, company code, quốc gia/đăng ký, plant, sales area, POrg nếu liên quan. |
| **Phạm vi nghiệp vụ** | P2P, O2C, FI direct posting, logistics, intercompany, loại chứng từ và đối tác. |
| **Các chiều đầu vào** | Tax classification, material/service, stock ownership, currency pair, ledger, date. |
| **Kết quả kỳ vọng** | Mã thuế/loại tỷ giá/ngày chọn, taxable base, amount, tài khoản và kỳ nếu đã xác nhận. |
| **Nguồn bằng chứng** | Văn bản thuế, chính sách Finance, thiết kế được duyệt, config snapshot, document ID. |
| **Hiệu lực** | Ngày bắt đầu/kết thúc, fiscal period, điểm chuyển tiếp khi thay đổi quy định. |
| **Chủ sở hữu/phê duyệt** | Tax lead, Treasury, FI/SD/MM functional, company code owner. |
| **Trạng thái** | DRAFT, PENDING, VALIDATED, APPROVED, EXPIRED hoặc REJECTED, với định nghĩa nội bộ. |
| **Điều kiện bác bỏ** | Kịch bản/test làm giả định không còn đúng, ví dụ một company khác có kết quả khác. |
| **Test ID & evidence** | Test case, số chứng từ và bản chụp trạng thái/giá trị trước sau kiểm thử. |
| **Tác động thay đổi** | Những company code, tax reports, G/L, interfaces và chứng từ bị ảnh hưởng. |

**Nguyên tắc:** kết quả quan sát chỉ nâng giả định lên mức **đã xác minh trong phạm vi quan sát**. Muốn duyệt cho nhiều company code phải có **bằng chứng đủ cho từng phạm vi**, các ngoại lệ và test liên phân hệ.

### 3.3. Mẫu tài liệu hóa một giả định thuế

~~~yaml
id: TAX-C100-001
revision: 1
status: PENDING_TAX_APPROVAL
statement: "Bán hàng nội địa nhóm hàng X tại C100 dùng tax treatment T-LOCAL"
scope:
  companyCode: C100
  country: "Quốc gia A (giả định)"
  process: O2C
  documentType: "Standard domestic billing (giả định)"
  customerClass: DOMESTIC
  materialClass: X
  validFrom: "2026-06-01"
  validTo: "2026-12-31"
expected:
  taxTreatment: T-LOCAL
  taxRate: "8% - CHỈ DỮ LIỆU MINH HỌA"
  taxBase: "Net amount chưa có thuế"
  taxDateRule: "Chưa xác minh - phải xác nhận"
evidence:
  legalReference: "Chờ Tax lead cung cấp"
  sapConfigReference: "Chờ xác nhận tax procedure và condition"
owner: "Tax Lead C100"
approver: "Tax/Finance C100"
testCases: ["TAX-UT-01", "TAX-UT-02"]
blockers: ["Chưa duyệt tính hợp lệ theo luật và thời hạn"]
~~~

Mẫu trên là **dữ liệu minh họa**; không được nạp nguyên vào SAP. Sử dụng trường *taxDateRule* chưa xác minh để ngăn người thiết kế tự mặc định ngày hóa đơn hoặc posting date.

### 3.4. Mẫu tài liệu hóa một giả định tỷ giá

~~~yaml
id: FX-C100-001
revision: 1
status: PENDING_TREASURY_APPROVAL
statement: "Invoice bán hàng USD của C100 được quy đổi sang VND theo quy tắc đã duyệt"
scope:
  companyCode: C100
  process: "O2C / Billing-to-FI"
  fromCurrency: USD
  toCurrency: VND
  currencyType: "Local currency"
  ledger: "Sổ áp dụng theo thiết kế"
  validFrom: "2026-06-01"
expected:
  exchangeRateType: "R1 (mã minh họa, chưa xác minh)"
  translationDateRule: "Theo thiết kế cụ thể của ứng dụng"
  rateSource: "Bảng tỷ giá SAP hoặc override theo quy trình được phê duyệt"
  quotation: "Direct/indirect và translation ratio phải kiểm"
  roundingRule: "Theo currency precision và cấu hình"
owner: "Treasury C100 + FI Functional"
approver: "Finance C100"
testCases: ["FX-UT-01", "FX-UT-02"]
blockers: ["Chưa xác nhận loại tỷ giá và ngày quy đổi thực tế"]
~~~

Ở đây **R1 là mã giả định**, không phải khẳng định SAP mặc định có loại tỷ giá đó. Khi phê duyệt, điền thông số chính xác của hệ thống đang triển khai và lưu bằng chứng cấu hình.

## 4. Ma trận cấu hình và quyết định theo pháp nhân

Một bảng nhiều company code cần so **đúng quy tắc áp dụng**, không chỉ lập một cột “tax code chung”.

| Chiều | C100 – Quốc gia A (giả định) | C200 – Quốc gia B (giả định) | Quy tắc nghiệm thu |
|---|---|---|---|
| Local currency | **VND** | **EUR** | Đúng company code currency được khai báo. |
| Giao dịch ví dụ | Bán nội địa hàng loại X | Bán nội địa hàng loại X | Cùng loại nghiệp vụ để minh họa; không hàm ý pháp luật hai nơi giống nhau. |
| Tax treatment minh họa | T-LOCAL-A | T-LOCAL-B | Hai mã chỉ là nhãn để phân biệt test. |
| Tax rate **giả định** | **8%** | **5%** | Phải được Tax lead của mỗi đơn vị xác nhận trước triển khai. |
| Tax date | Chờ xác định theo quy định/thiết kế C100 | Chờ xác định theo quy định/thiết kế C200 | Không điền tự động bằng posting date khi chưa có căn cứ. |
| Document currency | USD | USD | Hai chứng từ cùng tiền giao dịch. |
| Tỷ giá **giả định** | 1 USD = **25.000 VND** | 1 USD = **0,90 EUR** | Chỉ dùng cho phép tính học tập; tỷ giá thực phụ thuộc rule/date/type. |
| Exchange-rate type | Chờ xác nhận rule C100 | Chờ xác nhận rule C200 | Kiểm tên loại, tỷ giá, ngày, override và chiều quy đổi. |
| Tax G/L | Theo account determination C100 | Theo account determination C200 | Không sao chép G/L dựa trên tên tài khoản trùng nhau. |
| Người phê duyệt | Tax/Finance C100 | Tax/Finance C200 | Phê duyệt theo phạm vi đơn vị được ủy quyền. |

Trong triển khai thực, không nhất thiết mỗi công ty **phải** có tax code khác nhau. Nếu cùng quốc gia, cùng loại giao dịch và cùng điều kiện pháp lý, một mã có thể dùng hợp lệ trên nhiều công ty theo thiết kế. Điểm kiểm soát là **có bằng chứng cho sự giống nhau**, đồng thời nhận diện các ngoại lệ; không chủ động tạo mã khác chỉ để khác.

## 5. Ví dụ định lượng: cùng USD, khác thuế và đồng tiền sổ sách

### 5.1. Dữ liệu đầu vào độc lập cho hai đơn vị

Giả sử mỗi company code có **một giao dịch bán hàng riêng**, cùng số lượng **100 EA**, giá **10 USD/EA**, chưa có thuế. Do đó **taxable base theo document currency = 1.000 USD cho mỗi giao dịch**. Giả định toàn bộ số tiền chịu một mức thuế minh họa, thuế tính trên net amount, không có chiết khấu, freight, thuế chồng thuế, làm tròn trung gian hoặc điều chỉnh khác.

**Lưu ý:** đây là **hai giao dịch độc lập**, không cộng doanh thu hoặc thuế hai đơn vị vào một đồng tiền khi chưa chuyển đổi theo chính sách báo cáo tập đoàn.

| Khoản mục | C100 | C200 |
|---|---:|---:|
| Net amount | 1.000 USD | 1.000 USD |
| Thuế suất minh họa | 8% | 5% |
| Thuế theo document currency | **80 USD** | **50 USD** |
| Gross amount theo document currency | **1.080 USD** | **1.050 USD** |
| Tỷ giá minh họa | 25.000 VND/USD | 0,90 EUR/USD |
| Net theo local currency | **25.000.000 VND** | **900 EUR** |
| Thuế theo local currency | **2.000.000 VND** | **45 EUR** |
| Gross theo local currency | **27.000.000 VND** | **945 EUR** |

Kiểm tra số học:

\[
\begin{aligned}
\text{C100 tax} &= 1.000\times8\% =80\ \mathrm{USD}\\
\text{C100 local gross} &= (1.000+80)\times25.000
= 27.000.000\ \mathrm{VND}\\
\text{C200 tax} &= 1.000\times5\% =50\ \mathrm{USD}\\
\text{C200 local gross} &= (1.000+50)\times0{,}90
= 945\ \mathrm{EUR}
\end{aligned}
\]

Giả sử có người **sao chép thuế suất 8% của C100 sang C200**, trong khi các giả định khác của C200 giữ nguyên:

- Thuế C200 bị tính thành **80 USD** thay vì **50 USD**.
- Sai lệch thuế là **30 USD**, tương ứng **27 EUR** theo tỷ giá ví dụ.
- Gross sai là **1.080 USD = 972 EUR**; gross kỳ vọng theo giả định C200 là **1.050 USD = 945 EUR**.
- Dù cùng company code currency và cùng giá bán, **mã thuế, điều kiện xác định thuế, tax account, mẫu báo cáo và pháp lý** vẫn phải được kiểm, không chỉ nhìn phép cộng.

Nếu tiếp tục lấy **25.000 VND/USD của C100** để nhân cho C200, phép tính cho ra **VND**, không phải local currency **EUR** của C200. Đây là lỗi chọn cặp tiền/currency type, không thể chữa bằng việc đổi số tỷ giá mà giữ sai đơn vị.

### 5.2. Một company code nhưng khác translation date

Tình huống thứ hai **độc lập với bảng 5.1**: C100 có invoice net **1.000 USD**, thuế suất minh họa vẫn **8%**, tất cả trị giá trong ví dụ được quy đổi bằng **cùng một tỷ giá** cho mục đích số học. Hai mức tỷ giá giả định:

| Mốc dùng tra tỷ giá | 1 USD = VND | Net local | Tax local (8%) | Gross local |
|---|---:|---:|---:|---:|
| 28/06/2026 | 25.000 | 25.000.000 | 2.000.000 | **27.000.000** |
| 02/07/2026 | 25.200 | 25.200.000 | 2.016.000 | **27.216.000** |

Chênh giữa hai phép tính là **216.000 VND trên gross**. Không thể kết luận mức nào “đúng SAP” chỉ từ ngày invoice hoặc posting: phải biết **translation date, exchange-rate type, quy tắc quy đổi tiền thuế và các khả năng nhập tỷ giá thủ công**. Nếu quy định thuế yêu cầu ngày/tỷ giá chuyển đổi riêng, thuế theo local currency có thể không theo cùng phép nhân đơn giản như bảng học tập.

Ngoài ra, **chênh 216.000 VND do hai giả định quy đổi** không tự đồng nghĩa một khoản *realized exchange gain/loss* trên FI. Chênh lệch tỷ giá thực hiện thường được xem khi clearing/thanh toán khoản mục ngoại tệ theo chứng từ hạch toán; phải truy bút toán thực tế.

## 6. Luồng P2P, O2C và FI: tài liệu hóa giả định tại điểm quyết định

### 6.1. Procure-to-Pay (P2P) và MM Invoice Verification

Một luồng mua vật tư thông thường là **PO → goods receipt → invoice verification → FI-AP → payment**.

| Bước | Các giả định cần ghi theo đơn vị | Chứng cứ dùng để đối chiếu |
|---|---|---|
| **PO** | POrg, company code của plant, supplier, country, item category, tax code nếu có, document currency, giá, điều kiện mua | PO header/item, purchasing master data, tax treatment và cấu hình mua hàng |
| **Goods receipt** | SLoc/plant, movement, loại tồn, valuation price, posting date, currency định giá | Material document, accounting document nếu phát sinh, lịch sử PO |
| **Invoice verification** | Supplier invoice country, tax code, taxable base, thuế đầu vào/không được khấu trừ, exchange date/rate, posting date | Invoice document, tax lines, FI-AP, GR/IR, price/exchange differences |
| **Payment** | Open item, currency thanh toán, clearing date, tỷ giá và khả năng withholding tax | Clearing document, bank posting, tax withholding line nếu có |

Không mặc định **giá trị PO = GR = invoice = payment** ở mọi cột tiền. Chênh lệch có thể do partial delivery, tax, price variance, freight, exchange rate, withholding tax, phí ngân hàng hoặc clearing khác kỳ. Muốn kiểm chứng phải tách **quantity, document amount, local amount, tax amount và khoản mục thanh toán**.

**Withholding tax** không nhất thiết được xử lý giống VAT; có thể chịu tác động của thông tin nhà cung cấp, loại thu nhập, chính sách địa phương và thời điểm khấu trừ. Bản ghi giả định của VAT không được dùng thay cho bản ghi withholding tax.

### 6.2. Order-to-Cash (O2C) và SD Billing

Luồng điển hình là **sales order → outbound delivery/PGI → billing → FI-AR → clearing**.

| Bước | Giả định cần tài liệu hóa |
|---|---|
| **Sales order** | Sales organization, distribution channel, division, sold-to/ship-to, plant, customer/material tax classification, pricing date, document currency |
| **Delivery & PGI** | Plant/SLoc, posting date, hàng xuất, định giá COGS và company code của plant |
| **Billing** | Billing country/tax jurisdiction, tax procedure/condition, tax base/rate, tax date, billing date, currency, accounting interface |
| **FI-AR** | Company code, customer, output tax G/L, transaction/local/group currency, posting date/fiscal period |
| **Clearing** | Currency/rate/date thanh toán, chênh lệch tỷ giá đã thực hiện hoặc điều chỉnh khác theo cấu hình |

Giả định về **điều kiện thuế SD** phải được ghi tại nơi hình thành giá trị (pricing/billing) và kết nối đến FI; không lấy một tax code của hóa đơn FI trực tiếp rồi khẳng định toàn bộ O2C sẽ tự dùng cùng logic. Chứng từ billing và FI có thể có ngày khác nhau, cần kiểm kỳ để tránh kết luận thuế hoặc doanh thu sai kỳ.

### 6.3. FI direct posting và quy trình dịch vụ

Hóa đơn được nhập trực tiếp vào FI hoặc dịch vụ không quản lý tồn kho có thể không đi qua BOM, stock valuation hoặc các điều kiện thuế SD. Khi đó giả định cần nêu rõ:

- Ai chọn/đề xuất tax code; có default từ company code, nhà cung cấp, G/L account hoặc kịch bản giao dịch nào?
- Tax base có là chi phí được khấu trừ hoàn toàn hay có phần không được khấu trừ phải vốn hóa/ghi chi phí?
- Có **reverse charge** hoặc cơ chế thuế đặc biệt không? Nếu có, xác định đúng quy định và cách phản ánh input/output, không giả định một bút toán duy nhất.
- Document currency, local currency và loại tỷ giá của FI document được xác định ra sao?
- Ngày chứng từ và posting date khác nhau có làm thay đổi kỳ báo cáo hoặc tỷ giá không?

## 7. Ngày hiệu lực, ngày thuế và ngày tỷ giá phải được tách riêng

| Ngày | Dùng để kiểm điều gì? | Điểm dễ nhầm |
|---|---|---|
| **Document date** | Ngày chứng từ nguồn/hóa đơn | Không tự động xác định fiscal period. |
| **Posting date** | Kỳ FI được ghi sổ theo fiscal year variant và open period | Không mặc nhiên là tax date hoặc translation date. |
| **Tax date / tax point** | Thời điểm xác định nghĩa vụ thuế theo quy định và cấu hình | Có thể khác ngày hóa đơn, ngày giao hàng hoặc posting date. |
| **Pricing date** | Chọn pricing/tax condition trong SD/MM theo thiết kế | Không chắc giống ngày tính tỷ giá FI. |
| **Translation/exchange-rate date** | Tra tỷ giá phục vụ đồng tiền được quy đổi | Có thể được ứng dụng xác định hoặc nhập/ghi đè theo quyền. |
| **Rate validity date** | Khoảng hiệu lực của tỷ giá hoặc điều kiện | Dùng rate hôm nay cho chứng từ quá khứ có thể sai. |
| **Clearing/payment date** | Tính toán/ghi nhận thanh toán và chênh lệch tỷ giá tương ứng | Không làm thay posting date của hóa đơn gốc. |
| **Effective-from tax rule** | Ngày bắt đầu áp dụng thay đổi luật hoặc thiết kế | Không hồi tố mọi chứng từ đã ghi sổ khi quy định không cho phép. |

Ví dụ chứng từ có **document date 29/06/2026** nhưng được nhập và post **02/07/2026**. Doanh nghiệp có thể ghi tài chính vào kỳ **07/2026** nếu fiscal year theo năm dương lịch, trong khi **tax date hoặc currency translation date** phải xác minh theo luật và cấu hình thực tế. Muốn kết luận thuế thuộc kỳ nào, phải xét quy định pháp lý, tình trạng chứng từ và chính sách khai báo, không chỉ chọn tháng từ posting date.

Với **intercompany** hoặc multi-ledger, các bên có thể ghi nhận ở pháp nhân/ledger khác nhau; vì vậy cần chỉ rõ số liệu và đồng tiền của **từng bên**. Đừng ép hai company code có cùng fiscal year, tỷ giá, mã thuế và thời điểm hạch toán chỉ vì giao dịch có cùng một số tham chiếu.

## 8. Thiết kế kiểm thử chéo company code

### 8.1. Ma trận kiểm thử tối thiểu

| Test ID | Tình huống | Kết quả cần xác nhận và bằng chứng |
|---|---|---|
| **TAX-UT-01** | C100 bán nội địa loại X theo dữ liệu giả định được duyệt | Mã/condition đúng phạm vi C100, rate hợp lệ ở ngày hiệu lực, tax amount đúng base và rounding. |
| **TAX-UT-02** | C200 bán cùng loại X bằng USD | Kết quả theo rule C200, **không tự kế thừa C100**; tax account/reporting phù hợp. |
| **TAX-UT-03** | Cùng C100 nhưng loại hàng hoặc khách hàng có phân loại thuế khác | Có rule/treatment riêng hoặc từ chối xử lý khi thiếu thông tin hợp lệ. |
| **TAX-UT-04** | Giao dịch nằm ngay trước/sau ngày thay đổi quy tắc thuế | Điều kiện có hiệu lực đúng ngày; lưu nguồn pháp lý và trạng thái chứng từ. |
| **TAX-UT-05** | Hóa đơn dịch vụ, hàng nhập khẩu, reverse charge hoặc withholding nếu áp dụng | Không ép kết quả của một kịch bản VAT bán hàng lên loại thuế khác. |
| **TAX-UT-06** | Liên công ty hoặc khác nơi giao/nhận | Xác định company code/tax jurisdiction/registration theo từng bên và chứng từ. |
| **FX-UT-01** | C100: USD → VND | Đúng currency type, exchange-rate type/date, chiều quotation, rate và rounding. |
| **FX-UT-02** | C200: USD → EUR | Không sử dụng nhầm tỷ giá USD/VND dù chứng từ nguồn đều USD. |
| **FX-UT-03** | Invoice date khác posting date và translation date | Amount giải thích theo translation rule; fiscal period giải thích theo posting date. |
| **FX-UT-04** | Tỷ giá thiếu hoặc đã hết hiệu lực | Hệ thống có hành vi/ngoại lệ đúng thiết kế, không ngầm lấy rate của đơn vị khác. |
| **FX-UT-05** | Có manual/fixed exchange rate theo quy trình được duyệt | Chứng minh điều kiện cho phép override, log và kết quả kế toán. |
| **FX-UT-06** | Thanh toán ở kỳ sau với tỷ giá khác invoice | Phân biệt gốc công nợ, clearing amount và exchange difference trên chứng từ thật. |

Với mỗi test, lưu **document ID, item, company code, country, business scenario, date, tax/rate configuration, expected vs actual, screenshot/export, tester và người phê duyệt**. Nếu một test chỉ xác nhận được phép tính số học mà chưa xác nhận quy định thuế, ghi **PARTIAL/PENDING** thay vì PASS.

### 8.2. Negative tests: bảo đảm hệ thống không áp dụng mặc định sai

Một số test cần cố ý đưa dữ kiện khác đi để tìm quy tắc bị áp dụng quá rộng:

1. **Thay company code** giữ nguyên material, customer type và USD; xác nhận xử lý thuế và local currency được đánh giá lại.
2. **Thay quốc gia giao dịch/địa điểm nhận** trong cùng công ty; xác nhận điều kiện thuế khác hoặc có bước kiểm tra bổ sung.
3. **Thay tax classification của material/customer**; xác nhận không dùng cố định một tax code cho tất cả.
4. **Thay ngày hiệu lực** qua kỳ thay đổi quy tắc; kiểm không sử dụng condition cũ sau ngày hết hạn.
5. **Thay document currency** từ USD sang EUR; kiểm cặp tiền và hướng quy đổi.
6. **Thay translation date** khi có hai tỷ giá hợp lệ; kiểm đúng nguồn ngày.
7. **Dùng document currency trùng local currency**; xác nhận không sinh sai lệch do quy đổi ngoại tệ không cần thiết.
8. **Chứng từ reversal/credit memo**; kiểm dấu và việc tham chiếu giao dịch gốc theo quy trình, không chỉ đảo thuế suất một cách tùy ý.

**Tiêu chí chung:** kết quả phải phù hợp **cấu hình đã được duyệt cho đúng phạm vi**, có bằng chứng truy vết, và không tạo ra posting phụ ngoài dự kiến.

## 9. Cách kiểm trong SAP và nguồn bằng chứng

| Nhóm | Công cụ/thông tin SAP tham khảo | Đầu ra cần lưu |
|---|---|---|
| Company code/currency | Cấu hình company code, local currency, fiscal year variant; ví dụ điểm xem **OBY6**, **OX02** tùy hệ thống | Company code, country, currency, kỳ, ngày hiệu lực/cấu hình |
| Tax procedure/code | Điểm xem như **FTXP** cho tax code và **OB40** cho tax account determination ở kịch bản phù hợp; cấu hình tax procedure | Tax country/procedure, tax code, rate/condition, G/L, thời hạn |
| SD tax pricing | **VA03**, **VF03**, pricing condition analysis / condition record | Customer/material classification, sales area, tax condition, pricing/tax date |
| PO và invoice | **ME23N**, **MIR4** và lịch sử PO; **MIGO** cho material document | POrg/plant/SLoc, tax code, invoice amount, document/posting date, GR/IR |
| FI entry/journal | **FB03** hoặc ứng dụng Journal Entry/Fiori tương ứng | Company code, document currency, local/group amounts, tax lines, account assignment |
| Exchange-rate settings | Cấu hình exchange-rate type, rate table, quy tắc direct/indirect và ngày; **OB08** là điểm tham khảo phổ biến | Currency pair, rate type, validity date, quotation, translation ratio |
| Clearing / FX differences | Báo cáo open items, chứng từ clearing và valuation phù hợp | Open/cleared amount, realized/unrealized FX difference, ngày và tài khoản |
| S/4HANA Universal Journal | Các báo cáo **ACDOCA** qua ứng dụng/báo cáo được cho phép | Ledger, currency type, G/L, company code, profit/cost center, reference |

Danh sách giao dịch ở trên là **điểm tham khảo**, không phải thao tác bắt buộc trong mọi hệ thống. SAP ECC, S/4HANA và các giải pháp localization/tax engine bên ngoài có giao diện, quy tắc xác định thuế và dữ liệu khác nhau; có thể có quyền xem nhưng không có quyền sửa cấu hình. Cần xác nhận **system, client, release, configuration transport, environment** của mọi ảnh chụp.

### Bằng chứng ở mức chứng từ

Để xác nhận một trường hợp, nối tối thiểu:

~~~text
Nguồn nghiệp vụ (PO / Sales Order / FI Entry)
  -> GR/GI, MIRO hoặc Billing nếu có
  -> Accounting document / Journal line
  -> Tax line, tax reporting data và tài khoản
  -> Currency amounts, exchange-rate type/date/rate
  -> Clearing / period-end adjustments nếu có
~~~

Khóa truy vết cần **document number + item + fiscal year/company code khi phù hợp**, reference ID và trạng thái reversal/clearing. Không nối các chứng từ chỉ vì cùng ngày hoặc cùng amount. Một FI document có thể có nhiều tax lines hoặc nhiều currency types; phải kiểm **đơn vị tiền từng dòng/cột**.

## 10. Chẩn đoán sai lệch trước khi sửa cấu hình

| Hiện tượng | Giả thuyết cần kiểm | Cách phân biệt |
|---|---|---|
| C200 có thuế giống C100 dù yêu cầu nghiệp vụ khác | Sao chép tax code/condition thiếu phạm vi, master classification hoặc user entry sai | Xem country, company code, tax procedure, condition, tax code thực và bằng chứng phê duyệt. |
| Thuế khác khi cùng net amount USD | Rate/base/date khác, thuế bao gồm trong giá, làm tròn, freight hoặc miễn/không chịu thuế | Tách taxable base, condition, rate, tax currency và document item. |
| VAT đầu vào ghi vào chi phí thay vì khoản được khấu trừ | Tax code non-deductible, account assignment hoặc tax procedure | Kiểm tax line và account determination, chính sách Tax/Finance. |
| Invoice local amount khác PO đã duyệt | Exchange date/rate, price change, freight, rounding, tax hoặc GR/IR | So document amount trước, rồi local amount theo từng bước. |
| C200 dùng giá trị VND dù local currency là EUR | Chọn nhầm currency type, báo cáo hoặc interface mapping | Xem company code local currency và nhãn amount field. |
| Tỷ giá invoice khác tỷ giá payment | Clearing sau kỳ, revaluation hoặc realized FX | Đối chiếu FI invoice, open item, clearing document, exchange-rate date. |
| Báo cáo thuế tháng khác kỳ FI | Tax date/tax point khác posting date, quy định nộp tờ khai | Không suy kỳ thuế từ posting period nếu chưa có rule. |
| Tax condition hiện đúng nhưng FI hạch toán sai tài khoản | Account determination hoặc giao diện billing→FI sai | So tax condition, FI tax line, G/L và company code. |
| Cùng company code nhưng hai loại giao dịch khác thuế | Quy tắc giao dịch và phân loại đối tượng khác | Đừng quy kết tự động là inconsistency. |
| Chỉ một chiều tỷ giá cho kết quả bất thường | Direct/indirect quotation hoặc translation ratio | Tính lại với currency pair, chiều và đơn vị chuẩn. |
| Sau thay đổi cấu hình, chứng từ cũ vẫn có giá trị cũ | Snapshot/posted document, thời điểm hiệu lực và quy tắc sửa | Không tự sửa hồi tố chứng từ đã hạch toán. |

Mọi sai lệch phải được phân loại **sai dữ liệu chủ**, **sai cấu hình**, **sai ngày/tiền**, **sai chứng từ nguồn**, **sai tích hợp**, **sai hạch toán**, **khác do chính sách được duyệt**, hoặc **chưa đủ chứng cứ**. Việc xác minh yếu tố pháp lý là trách nhiệm của bộ phận có thẩm quyền, còn chuyên viên SAP Functional chịu trách nhiệm thể hiện đúng quyết định đó trong cấu hình và luồng chứng từ.

## 11. Quy trình quản trị thay đổi và trách nhiệm phê duyệt

~~~mermaid
flowchart TD
    A[Phát hiện giả định hoặc yêu cầu mới] --> B[Khoanh vùng company code, quốc gia, giao dịch và hiệu lực]
    B --> C[Tax hoặc Treasury xác minh quy tắc]
    C --> D{Đã đủ bằng chứng và phê duyệt?}
    D -- Chưa --> E[Giữ PENDING/BLOCKED, ghi ngoại lệ]
    E --> C
    D -- Có --> F[SAP Functional thiết kế mapping và test]
    F --> G[Kiểm thử theo pháp nhân và kịch bản âm]
    G --> H{Kết quả đạt tiêu chí?}
    H -- Không --> I[Truy nguyên config, master, date hoặc currency]
    I --> F
    H -- Có --> J[Phê duyệt triển khai và kiểm soát transport]
    J --> K[Theo dõi chứng từ sau thay đổi và lưu decision log]
~~~

Một quy trình tối thiểu:

1. **Đăng ký giả định:** tạo ID, mô tả, phạm vi áp dụng, phân biệt điều đã biết với điều chưa xác minh.
2. **Chỉ định owner:** Tax xác nhận pháp luật/loại thuế; Treasury/Finance xác nhận chính sách tỷ giá và accounting; SAP Functional xác nhận cơ chế hệ thống; Process Owner duyệt trường hợp nghiệp vụ.
3. **Thu bằng chứng:** tài liệu pháp lý có hiệu lực, hướng dẫn chính sách được duyệt, cấu hình và mẫu chứng từ của **đúng** đơn vị/nghiệp vụ.
4. **Lập quyết định:** ghi rõ giữ chung, tạo ngoại lệ, dùng conditional determination hoặc từ chối áp dụng; nêu lý do và ngày hiệu lực.
5. **Đánh giá ảnh hưởng:** company code, plant, sales area, vendor/customer master, FI tax account, reports, interfaces, outstanding documents và kỳ đang mở.
6. **Thiết kế kiểm thử:** ít nhất một positive test và một negative test cho mỗi phạm vi có rủi ro; có kiểm ngày cắt hiệu lực và tiền tệ.
7. **Triển khai có kiểm soát:** thực hiện qua quy trình cấu hình/transport và phân quyền phù hợp; không thay trực tiếp dữ liệu sản xuất khi chưa phê duyệt.
8. **Theo dõi sau triển khai:** so expected/actual trên chứng từ mới; bảo toàn chứng từ cũ, không giả định thay cấu hình sẽ tự sửa lịch sử đã post.
9. **Định kỳ soát xét:** hết hạn giả định hoặc khi quy định/chính sách thay đổi phải mở lại quyết định và bộ test.

**Quy tắc an toàn dữ liệu:** không chỉnh trực tiếp bảng FI/SD/MM, không tạo bút toán bù hay thay tax code trên chứng từ đã post chỉ để số liệu nhìn khớp. Nếu có lỗi thực tế, xác định quy trình reversal/correction, tác động kỳ và nghĩa vụ thuế, có người có thẩm quyền phê duyệt.

## 12. Checklist nghiệm thu tài liệu giả định

| Điều kiện PASS | Bằng chứng |
|---|---|
| Mỗi giả định có ID, revision và trạng thái rõ | Assumption register, lịch sử thay đổi |
| Phạm vi xác định đủ company code/quốc gia/loại giao dịch | Ma trận tổ chức và business scenario |
| Quy tắc thuế có nguồn, hiệu lực và người xác nhận | Ý kiến Tax lead, văn bản/chính sách đã duyệt |
| Quy tắc ngoại tệ có currency pair, type, date, quotation, rounding | Quyết định Treasury và config snapshot |
| Không gộp document/local/group amounts thành một cột | Bảng chứng từ phân biệt currency key/type |
| Tax date, posting date và exchange date được tách riêng | Specification và test data |
| Kịch bản ngoại lệ có rule riêng hoặc lý do không áp dụng | Test matrix, exception log |
| Tax amount và converted amount tái lập được từ dữ liệu đầu vào | Workpaper số học, screenshot/báo cáo FI |
| Tài khoản thuế, G/L và đối tượng CO khớp kịch bản | Chứng từ kế toán, account determination |
| Cả company code A và B có positive/negative tests | Test run và người duyệt |
| Chứng từ cũ và mới được xử lý theo thời điểm hiệu lực | Document trace, release/transport log |
| Không còn giả định pháp lý quan trọng ở trạng thái PENDING khi go-live | Danh sách blocker, ký duyệt Tax/Finance |

### Mẫu quyết định sau khi kiểm chứng

| Trường | Ví dụ |
|---|---|
| Decision ID | DEC-TAX-006 |
| Phát hiện | C200 đang dùng tax treatment của C100 khi làm hóa đơn bán nội địa |
| Phạm vi | C200, dòng hàng X, customer class domestic, hiệu lực từ 01/07/2026 |
| Bằng chứng | Bản xác nhận Tax C200, cấu hình condition, billing FI test 01/07 |
| Quyết định | Dùng rule C200 đã duyệt; không lấy C100 làm mặc định |
| Tác động | SD condition, FI tax G/L/reporting, dữ liệu khách/vật tư |
| Test | TAX-UT-02, TAX-UT-03, TAX-UT-04, FX-UT-02 |
| Phê duyệt | Tax C200, Finance C200, process owner; ngày ký |
| Theo dõi | Soát chứng từ đầu kỳ và ngoại lệ; xử lý chứng từ đã post theo quy trình riêng |

## 13. Bài tập: bác bỏ giả định “mọi đơn vị dùng một cấu hình”

Một dự án dùng chung SAP cho hai pháp nhân:

- **C100:** local currency VND, mua dịch vụ của nhà cung cấp ở USD. Giả định sau khi Tax lead xác nhận cho ca thử nghiệm: **thuế 8% trên net amount**, cho phép tính thuế trên chứng từ bằng USD rồi chuyển theo tỷ giá minh họa; chính sách tỷ giá thử nghiệm: **1 USD = 25.000 VND**.
- **C200:** local currency EUR, mua dịch vụ trong một nghiệp vụ độc lập ở USD. Giả định sau khi Tax lead xác nhận cho ca thử nghiệm: **thuế 5% trên net amount**, tỷ giá minh họa **1 USD = 0,90 EUR**.
- Cả hai hóa đơn có net amount **2.400 USD**, không có freight, discount, rounding giữa các dòng hoặc phí khác. Giả định thuế được cộng vào gross và cùng tỷ giá được dùng để quy đổi net/tax cho mục đích bài tập. **Đây không phải khẳng định về khấu trừ hoặc cách hạch toán thuế đầu vào trong pháp luật thực tế.**
- Người cấu hình đề xuất dùng chung thuế suất C100 (8%) và tỷ giá USD/VND cho C200 vì “cùng client SAP”.

**Yêu cầu:**

1. Tính **thuế và gross theo document currency** của mỗi công ty theo các giả định đã duyệt cho bài tập.
2. Tính **net, thuế và gross theo local currency** của mỗi công ty.
3. Nếu áp sai mức thuế 8% cho C200 nhưng vẫn quy đổi đúng USD→EUR, thuế C200 sai bao nhiêu EUR?
4. Giải thích vì sao dùng tỷ giá USD/VND của C100 để tính local amount của C200 là sai ngay cả trước khi xem số tiền.
5. Nêu **ít nhất tám trường** cần ghi trong assumption register và **ba test** nên có để tránh lặp lại lỗi.
6. Có được kết luận FI posting bắt buộc ghi thuế đầu vào vào cùng tài khoản ở C100 và C200 chỉ vì net amount đều 2.400 USD không?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. **C100:** thuế = 2.400 × 8% = **192 USD**; gross = **2.592 USD**. **C200:** thuế = 2.400 × 5% = **120 USD**; gross = **2.520 USD**.
2. **C100:** net = 2.400 × 25.000 = **60.000.000 VND**; thuế = 192 × 25.000 = **4.800.000 VND**; gross = **64.800.000 VND**. **C200:** net = 2.400 × 0,90 = **2.160 EUR**; thuế = 120 × 0,90 = **108 EUR**; gross = **2.268 EUR**.
3. Áp 8% cho C200 sẽ tính thuế **192 USD = 172,80 EUR**, thay vì **120 USD = 108 EUR**. Lệch **72 USD = 64,80 EUR**; gross sai **2.592 USD = 2.332,80 EUR**, cao hơn gross đúng **64,80 EUR**.
4. C200 dùng **EUR** làm local currency; USD/VND trả về **VND**, nên sai **currency pair và currency type**. Phải xác định company code currency, pair USD→EUR và rule áp dụng cho hóa đơn C200.
5. Có thể nêu: ID, version, statement, company code, country, process, partner/material class, effective date, currency pair/type, tax code/rate, exchange-rate type/date, evidence, owner/approver, status, test ID. Test đề xuất: **TAX-UT-01 cho C100**, **TAX-UT-02 cho C200** và **FX-UT-02 USD→EUR của C200**; bổ sung test ngày hiệu lực và ngoại lệ.
6. **Không.** Phải xác minh recoverability, tax procedure/code, account determination, bản chất giao dịch và chính sách pháp lý của từng công ty. Công thức số học thuế không tự xác định G/L debit/credit hay việc vốn hóa, ghi chi phí hoặc khấu trừ.

</details>

## 14. Điểm ghi nhớ và tài liệu tra cứu

**Giả định chỉ an toàn khi có phạm vi, bằng chứng, ngày hiệu lực và người phê duyệt.** Hệ thống SAP có thể dùng chung cấu hình và dữ liệu ở một số cấp, nhưng kết quả thuế và tỷ giá phải được xác minh **theo company code, quốc gia, nghiệp vụ, đối tác/vật tư, loại tiền, ngày và chứng từ**. Không lấy một chứng từ đúng làm bằng chứng rằng toàn bộ công ty khác sẽ áp dụng đúng y như vậy.

Để nghiên cứu sâu hơn, tra cứu **SAP Help Portal** tại https://help.sap.com theo phiên bản SAP ECC/S/4HANA và các chủ đề: *Tax on Sales/Purchases*, *Tax Codes and Tax Procedures*, *Tax Determination in Sales and Distribution*, *Invoice Verification Taxes*, *Withholding Tax*, *Foreign Currency Translation*, *Exchange Rate Types and Exchange Rates*, *Parallel Currencies*, *Posting Date and Tax Date*, *GR/IR Clearing*, *Foreign Currency Valuation* và *Universal Journal*. Khi có localization hoặc external tax engine, bổ sung tài liệu thiết kế và quy định dành cho quốc gia/đơn vị tương ứng. Bài tập không thay thế quyết định thuế hoặc chính sách Treasury đã được phê duyệt.
