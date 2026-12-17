# Phân tích chênh lệch tỷ giá khi thanh toán hoặc đánh giá cuối kỳ

> **Phạm vi học tập:** **SAP_FUNCTIONAL**, chương **Thuế và ngoại tệ**. Bài này hướng dẫn cấu hình và kiểm chứng nghiệp vụ SAP FI phát sinh khi **hóa đơn phải thu/phải trả được thanh toán bằng ngoại tệ**, hoặc khi **các khoản mục tiền tệ còn mở được đánh giá lại vào ngày khóa sổ**. Người học đối chiếu dữ liệu chủ, tỷ giá, chứng từ SD/MM–FI, dòng công nợ, chuyển tiền ngân hàng, bút toán lãi/lỗ tỷ giá và số liệu cuối kỳ. Tên chức năng, ứng dụng, tài khoản G/L và cách posting thay đổi theo SAP ECC/S/4HANA, accounting principle, currency/ledger setup và quy trình doanh nghiệp.

## 1. Mục tiêu

Hoàn thành bài này, người học có thể:

1. Phân biệt **document currency**, **company code/local currency**, các **parallel currencies** và chiều niêm yết tỷ giá; diễn giải giá trị ngoại tệ và nội tệ của từng khoản mục.
2. Phân biệt **chênh lệch tỷ giá đã thực hiện (realized)** khi clearing thanh toán với **chênh lệch chưa thực hiện (unrealized)** do đánh giá số dư còn mở vào cuối kỳ.
3. Tính và đối chiếu lãi/lỗ tỷ giá cho **customer receivable (AR)**, **vendor payable (AP)**, thanh toán toàn bộ hoặc một phần; giải thích vì sao cùng một tỷ giá biến động có tác động ngược nhau lên AR và AP.
4. Kiểm chứng **foreign currency valuation** cho open items và foreign-currency G/L balances: đối tượng chọn, phương pháp, tỷ giá, tài khoản điều chỉnh, kỳ, ledger và reversal/delta logic.
5. Phân tích mối liên hệ giữa **thuế trên hóa đơn**, khoản phải thu/phải trả, thanh toán và FX difference; tránh ghi đè tiền thuế chỉ vì tỷ giá thanh toán thay đổi.
6. Tìm nguyên nhân sai lệch qua **chứng từ FI, customer/vendor line items, clearing, bank, nguồn SD/MM, bảng tỷ giá và kết quả valuation**.
7. Thiết kế UAT kiểm tra không đếm trùng chênh lệch tỷ giá, không đánh giá khoản đã clear, không định giá tài sản phi tiền tệ theo quy tắc sai, và bảo toàn audit trail khi khóa kỳ.

**Giới hạn bài học:** các số liệu VND/USD và tỷ giá đều là dữ liệu **giả định** để luyện hạch toán và kiểm thử SAP. Chúng không phải tỷ giá thị trường, quy định thuế hay hướng dẫn ghi nhận kế toán có hiệu lực tại một quốc gia. Việc áp dụng chuẩn kế toán và thuế phải theo chính sách được phê duyệt của doanh nghiệp.

## 2. Các khái niệm nền tảng cần tách bạch

| Khái niệm | Nội dung | Ví dụ minh họa |
| --- | --- | --- |
| **Transaction/document currency** | Đồng tiền của chứng từ gốc hoặc giao dịch | Invoice USD 1.000 |
| **Company code/local currency** | Đồng tiền hạch toán của pháp nhân; số nội tệ phát sinh theo tỷ giá tại thời điểm tương ứng | Company code 1000 dùng VND |
| **Group/parallel currency** | Đồng tiền bổ sung cho group reporting hoặc yêu cầu kế toán/ledger | EUR ở currency type theo cấu hình |
| **Exchange rate type** | Loại tỷ giá hệ thống dùng để chuyển đổi ở thời điểm nhất định | Loại **M** trong cấu hình thường gặp, không mặc định cho mọi nghiệp vụ |
| **Translation date / posting date** | Các mốc ảnh hưởng đến lựa chọn tỷ giá và kỳ ghi sổ | Ngày invoice khác ngày thanh toán |
| **Open item** | Khoản phải thu/phải trả chưa được clearing hết theo quy tắc FI | Invoice USD 1.000 chưa được matched |
| **Clearing** | Ghép, đối trừ open items của invoice, payment hoặc credit memo | Invoice cleared bởi payment |
| **Realized FX difference** | Chênh lệch tỷ giá được hiện thực hóa khi thanh toán/clearing khoản tiền tệ | Thu USD lúc USD tăng giá đối với AR VND: có thể lãi tỷ giá |
| **Unrealized FX difference** | Điều chỉnh giá trị khoản tiền tệ còn mở tại ngày định giá, trước khi thanh toán | Revalue AR USD còn mở vào cuối tháng |
| **Foreign currency valuation** | Chức năng SAP đánh giá lại các đối tượng đủ điều kiện vào ngày chốt | Định giá open AR/AP và số dư G/L ngoại tệ |
| **Valuation area/method** | Chính sách định giá, cách chọn tỷ giá và logic ghi nhận theo principle/ledger | Always valuate hoặc cách đánh giá theo chính sách được cấu hình |

Trong SAP, một **chứng từ ngoại tệ** thường có ít nhất hai lớp giá trị: **amount in document currency** và **amount in local currency**. Trong S/4HANA có thể có nhiều currency types và ledgers; cùng một giao dịch có các amounts được dịch theo các quy tắc khác nhau. Không so dòng USD với số VND trước khi thống nhất tỷ giá, ngày, loại tiền và phạm vi.

### 2.1. Tỷ giá thuận, tỷ giá nghịch và hệ số

Các ví dụ trong bài dùng **niêm yết trực tiếp 1 USD = 25.000 VND**. Khi đó:

```text
Giá trị nội tệ VND = Số tiền USD × VND cho 1 USD

Ví dụ: 1.000 USD × 25.000 VND/USD = 25.000.000 VND
```

Hệ thống có thể dùng tỷ giá nghịch, quotation khác hoặc translation factors (chẳng hạn niêm yết theo 100 đơn vị). Khi làm SAP Functional phải kiểm tra **exchange rate type, valid-from date, direct/indirect quotation và translation ratio/factors** trước khi nhân tỷ giá. Không lấy một giá trị 0,00004 rồi nhân như thể đó là “VND cho 1 USD”.

### 2.2. Khoản mục tiền tệ so với khoản phi tiền tệ

**Monetary items** là các khoản yêu cầu nhận/trả một lượng tiền xác định hoặc có thể xác định được: công nợ AR/AP, khoản vay, tiền ngân hàng và các khoản G/L ngoại tệ phù hợp. Chúng có thể cần đánh giá lại vào ngày báo cáo theo chính sách kế toán.

Không tự động định giá lại **hàng tồn kho, tài sản cố định hoặc chi phí trả trước phi tiền tệ theo giá gốc** chỉ vì hóa đơn nguồn bằng USD. Những đối tượng đó tuân theo các nguyên tắc đo lường riêng. Đối tượng cần valuation trong SAP phải được xác nhận theo **tính chất kế toán, account setup và valuation run**, không dựa vào việc nhìn thấy currency ngoại tệ ở một dòng chứng từ.

## 3. Luồng nghiệp vụ và hai nhánh chênh lệch

```mermaid
flowchart TD
    A["Invoice SD billing hoặc MM supplier invoice<br/>Document currency ngoại tệ"] --> B["FI post AR/AP theo tỷ giá hạch toán"]
    B --> C{"Khoản mục đã được clearing?"}
    C -- "Chưa" --> D["Open item tiếp tục được theo dõi"]
    D --> E{"Đến ngày đánh giá cuối kỳ?"}
    E -- "Có" --> F["Foreign currency valuation<br/>Rate + area + ledger + method"]
    F --> G["Unrealized FX adjustment<br/>Reversal hoặc delta theo thiết kế"]
    G --> H["Open item còn chờ thanh toán"]
    E -- "Chưa" --> H
    H --> I["Incoming/outgoing payment và clearing"]
    C -- "Có" --> I
    I --> J["Realized FX difference tại clearing"]
    J --> K["Kiểm chứng bank, AR/AP, valuation history, FI journal"]
```

**Điểm phân biệt:** *valuation* thay đổi cách trình bày giá trị khoản mục tiền tệ còn mở tại ngày báo cáo; *clearing* xử lý nghĩa vụ nhận/trả. Một khoản đã được đánh giá vào cuối tháng vẫn có thể phát sinh **realized FX** khi thu/trả tiền kỳ sau. Phải đánh giá **reversal hoặc delta mechanism** để không cộng cùng lãi/lỗ hai lần.

## 4. Dữ liệu chủ và cấu hình SAP cần kiểm tra

| Thành phần | Thuộc tính/cấu hình trọng yếu | Câu hỏi khi kiểm chứng |
| --- | --- | --- |
| **Company code/currency** | Local currency, additional currency types, ledgers, fiscal year và accounting principle | Đang so sánh các amount cùng currency type và ledger chưa? |
| **Customer/BP** | Company code data, reconciliation account, payment terms, clearing/open-item settings | Open AR thuộc đúng payer/customer và tài khoản tổng hợp? |
| **Supplier/BP** | Reconciliation account, payment method, bank/payment details, withholding tax nếu áp dụng | Open AP và payment có chung vendor và đúng company code? |
| **G/L accounts** | Currency setting, open-item management, account type, valuation-relevant balances | Tài khoản có phải mục tiêu valuation theo chính sách? |
| **Exchange rate master** | Currency pair, rate type, valid-from, direct/indirect quotation, translation factors | Có đúng tỷ giá cho ngày và hướng quy đổi không? |
| **Transaction exchange rate** | Tỷ giá nhập tay/tự lấy, translation date và quyền override | Số local amount của invoice/payment được hình thành thế nào? |
| **Valuation method/area** | Valuation key date, method, gain/loss treatment, currency type, ledger/accounting principle | Method có đúng chính sách báo cáo hay không? |
| **Account determination FX** | G/L lãi/lỗ tỷ giá realized/unrealized, balance sheet adjustment, difference accounts | Chênh lệch đang ghi vào tài khoản G/L nào, có đúng phân loại không? |
| **Valuation scope** | Open items, foreign currency G/L balances, selection theo company/account/date | Có bị bỏ sót hoặc đánh giá trùng cùng exposure không? |
| **Bank/incoming/outgoing payments** | Bank account, bank clearing, statement, currency, charges, assignment | Tiền thực nhận/trả có ghép đúng open item không? |
| **Posting periods** | Document/posting date, closing period, reversal period, đặc thù ledger | Bút toán được ghi đúng kỳ và reversals có hợp lệ? |
| **Tax setup** | Tax code, tax currency/reporting rules, VAT/WHT, điều kiện điều chỉnh thuế | FX chênh lệch có thực sự kéo theo thay đổi nghĩa vụ thuế? |

Ví dụ giao dịch/chức năng tham chiếu trong một số môi trường: **OB08** để quản lý tỷ giá, màn hình cấu hình **exchange rate type/translation factors**, cấu hình automatic account determination cho chênh lệch tỷ giá; **FBL5N/FBL1N**, **FB03**, **F-28/F-53** và **FAGL_FCV/F.05** hoặc Fiori foreign currency valuation tương ứng. **Không mặc định mọi tenant có cùng T-code hoặc menu**: SAP S/4HANA có các ứng dụng/luồng Universal Journal và các phiên bản valuation khác; xác minh cấu hình được kích hoạt trong dự án.

### 4.1. Các trường cần ghi vào hồ sơ đối chiếu

```text
Company code:
Ledger / accounting principle:
Document currency / local currency / parallel currency:
Invoice accounting document / fiscal year / line item:
BP customer hoặc supplier / reconciliation G/L:
Original FC amount / original local amount:
Invoice rate type + translation date + rate actually applied:
Open FC amount tại ngày cutoff:
Closing rate + valuation key date + valuation area/method:
Valuation posting + reversal/delta status:
Payment bank document + payment exchange rate:
Clearing document / clearing date / local & FC amounts:
Realized difference G/L / unrealized difference G/L:
Tax code / invoice tax amount / adjustment nếu có:
Evidence and reconciliation result:
```

Lưu tỷ giá thực sự đã dùng trên chứng từ, vì số trong rate master có thể khác nếu có **tỷ giá nhập tay hợp lệ, loại tỷ giá riêng, thời điểm lấy tỷ giá khác hoặc hệ số quy đổi**.

## 5. Nhánh 1: chênh lệch tỷ giá khi thu tiền khách hàng (AR)

### 5.1. Cơ chế kinh tế

Khi doanh nghiệp có khoản **phải thu bằng USD** nhưng local currency VND, USD tăng giá so với VND giữa ngày ghi nhận hóa đơn và ngày khách thanh toán sẽ làm giá trị VND của khoản tiền thu tăng. Trong mô hình AR thông thường, điều đó tạo **realized FX gain**. Nếu USD giảm giá, doanh nghiệp có thể bị **realized FX loss**.

Giả sử **không có VAT, bank fee, cash discount, withholding tax, partial payment, valuation chưa đảo hay chênh lệch khác**. Công thức cơ bản khi invoice được thanh toán đủ bằng cùng đồng tiền:

```text
AR realized FX difference (VND)
= Invoice USD × (Payment rate - Historical invoice rate)

Kết quả dương: lãi tỷ giá
Kết quả âm: lỗ tỷ giá
```

Phải dùng **số USD thực sự được clear** và local equivalent tương ứng, không dùng nguyên invoice nếu mới trả một phần. Nếu có prior valuation thì logic FI posting chịu ảnh hưởng cơ chế reversal/delta; không đưa cả *unrealized* và *realized* vào một phép cộng thô.

### 5.2. Ví dụ A — thu tiền toàn bộ, chưa có valuation giữa kỳ

| Dữ kiện | Giá trị |
| --- | ---: |
| Hóa đơn phải thu | **1.000 USD** |
| Tỷ giá hạch toán hóa đơn | **25.000 VND/USD** |
| AR ghi nhận lúc invoice | **25.000.000 VND** |
| Tỷ giá áp dụng khi clearing payment | **25.500 VND/USD** |
| Số tiền ngân hàng nhận theo tỷ giá giả định | **25.500.000 VND** |
| Realized FX gain | **500.000 VND** |

Bút toán minh họa:

```text
Lúc invoice:
  Nợ  Phải thu khách hàng (AR)      25.000.000
    Có Doanh thu hoặc tài khoản đối ứng         25.000.000

Lúc thu USD 1.000 và clear invoice:
  Nợ  Ngân hàng / Bank clearing      25.500.000
    Có Phải thu khách hàng (AR)                25.000.000
    Có Lãi tỷ giá đã thực hiện                    500.000
```

Kết quả kiểm chứng: **FC balance 0 USD**, **AR open item được clear**, realized gain **500.000 VND** trên các dòng FI phù hợp, ngân hàng/bank clearing ghi nhận theo giá trị đúng tỷ giá đã áp dụng. Giao dịch ngân hàng thực tế có thể có rate của ngân hàng và phí, phải tách khoản phí khỏi FX difference.

**Điểm cần đọc trong SAP:** không nhất thiết hệ thống tạo đúng một accounting document có ba dòng như ví dụ; có thể payment và bank statement có các chứng từ trung gian. Kiểm chứng cuối cùng dựa trên **payment document, clearing reference, actual G/L postings và bank reconciliation**.

## 6. Nhánh 2: chênh lệch tỷ giá khi trả tiền nhà cung cấp (AP)

AP ngược chiều AR. Khi doanh nghiệp nợ **USD**, USD tăng giá khiến doanh nghiệp cần nhiều VND hơn để trả cùng USD; với một khoản AP thông thường điều này là **realized FX loss**. USD giảm giá có thể tạo **realized FX gain**.

### 6.1. Ví dụ B — trả toàn bộ công nợ

Giả định một hóa đơn nhà cung cấp đã post **1.000 USD** với tỷ giá ban đầu **25.000 VND/USD**, sau đó thanh toán ở tỷ giá **25.300 VND/USD**. Không có thuế, chênh lệch chiết khấu hay valuation trước đó.

```text
AP ban đầu           = 1.000 × 25.000 = 25.000.000 VND
VND cần chi trả       = 1.000 × 25.300 = 25.300.000 VND
Realized FX loss      = 25.300.000 - 25.000.000
                      = 300.000 VND
```

Bút toán minh họa:

```text
Lúc ghi nhận supplier invoice:
  Nợ  Hàng hóa / Chi phí / GR-IR...   25.000.000
    Có Phải trả nhà cung cấp (AP)              25.000.000

Lúc trả USD 1.000 và clear AP:
  Nợ  Phải trả nhà cung cấp (AP)      25.000.000
  Nợ  Lỗ tỷ giá đã thực hiện             300.000
    Có Ngân hàng / Bank clearing              25.300.000
```

Tài khoản Nợ lúc tạo hóa đơn nhà cung cấp tùy quy trình: **MM logistics invoice verification** có thể đối ứng **GR/IR**, chênh lệch giá, thuế hoặc chi phí; trong ví dụ, dòng đối ứng được rút gọn để tập trung vào AP và FX. Không tự giả định hóa đơn mua hàng nào cũng được ghi trực tiếp vào chi phí.

**Quy tắc so nhanh:** tỷ giá tăng → AR ngoại tệ thường lãi, AP ngoại tệ thường lỗ. Tỷ giá giảm → AR thường lỗ, AP thường lãi. Đây là dấu hiệu phân tích, còn chiều Nợ/Có thực tế phụ thuộc **loại account, net position, credit/debit item và đối tượng clearing**.

## 7. Nhánh 3: đánh giá khoản mục ngoại tệ chưa thanh toán cuối kỳ

### 7.1. Mục tiêu đánh giá lại

Ngày khóa sổ, invoice ngoại tệ chưa clear còn mang local amount từ ngày phát sinh. Để trình bày khoản mục tiền tệ tại **closing rate** theo chính sách báo cáo, SAP có thể thực hiện **foreign currency valuation** và tạo **unrealized FX adjustment**. Đối tượng thường gồm:

- **Customer open items** và **supplier open items** ngoại tệ, đủ điều kiện valuation theo company code/ledger.
- **G/L open items** có foreign currency exposure và được cấu hình valuation.
- **G/L balance accounts** như tài khoản ngân hàng ngoại tệ, khoản vay ngoại tệ hoặc tài khoản tiền tệ phù hợp, nếu thuộc phạm vi valuation.
- Không tự động đánh giá tất cả G/L chứa amounts ngoại tệ, đặc biệt là các khoản phi tiền tệ hoặc các balance không được lựa chọn trong policy.

**Không thực hiện clearing** chỉ để có closing valuation. Khoản invoice còn open và mang reference gốc; valuation posting dùng tài khoản điều chỉnh/FX theo thiết kế để thể hiện số dư đánh giá tại ngày khóa sổ.

### 7.2. Công thức khi dùng tỷ giá trực tiếp

```text
Valued local amount at key date
= Open foreign-currency amount × Closing VND per USD

Valuation difference
= Valued local amount - Carrying local amount relevant to valuation

Đối với tài sản tiền tệ AR:
  Difference > 0 thường là unrealized FX gain
  Difference < 0 thường là unrealized FX loss

Đối với nợ phải trả AP:
  Difference > 0 thường là unrealized FX loss
  Difference < 0 thường là unrealized FX gain
```

Trong một số phương pháp **delta**, *carrying local amount relevant to valuation* bao gồm ảnh hưởng các lần định giá trước chưa được đảo. Trong phương pháp **reversal**, lần valuation được đảo vào kỳ sau theo quy tắc và các giá trị ban đầu tiếp tục là cơ sở cho clearing. **Không tính lãi/lỗ bằng cách cộng lại toàn bộ mỗi kỳ** mà không xét lịch sử valuation.

### 7.3. Chênh lệch chưa thực hiện được ghi ở đâu?

Với các open items của khách hàng/nhà cung cấp, SAP thường sử dụng **balance sheet adjustment account** để phản ánh mức định giá điều chỉnh ở bảng cân đối, cùng tài khoản **unrealized FX gain/loss** theo account determination. Không được trực tiếp chỉnh số tiền gốc trên customer/supplier invoice chỉ để đạt closing value.

Với foreign currency **G/L balance**, logic posting có thể ghi vào tài khoản G/L và tài khoản chênh lệch được cấu hình theo phương pháp. Số dòng, valuation account, reversal, ledger và posting date có thể khác, nên phải lấy **valuation log và accounting documents thực tế** làm bằng chứng.

### 7.4. Checklist chạy valuation

1. Xác định **key date, company code, ledger/accounting principle, valuation area, currency types, G/L/BP selection** và tài liệu chính sách kế toán.
2. Kiểm tra **tỷ giá kết thúc kỳ** đúng rate type, quotation, valid-from và translation factors. Không nhập đè rate master chỉ để khớp một báo cáo.
3. Đảm bảo **open items đủ điều kiện** tại key date: invoice tồn tại, chưa clear ở thời điểm đánh giá, số FC và local carrying đúng. Với clearing sau key date, cần xác minh **key-date reporting logic** chứ không chỉ lọc trạng thái hiện tại.
4. Xác nhận **account determination** cho unrealized gain/loss và balance sheet adjustment theo account type và valuation rule.
5. Chạy **simulation/test** nếu chức năng hỗ trợ; đọc danh sách mục tiêu, rates, expected postings, lỗi và warnings.
6. Phê duyệt và chạy **update/posting** theo quy trình, ghi run ID, ngày, tài khoản, ledger và chứng từ FI kết quả.
7. Kiểm tra **reversal date/logic** hoặc delta method của valuation run; xác nhận không có **double valuation** khi chạy lại cùng scope.
8. Đối chiếu balance sheet/P&L, AR/AP open-item report và các differences theo currency type/ledger; lưu run log và dấu vết phê duyệt.

## 8. Ví dụ C — có đánh giá cuối kỳ rồi thanh toán kỳ sau

Ví dụ dưới đây **độc lập** với A và B. Một invoice **AR 1.000 USD** chưa thanh toán được ghi ở tỷ giá **25.000 VND/USD**. Ngày **31/12/2026**, closing rate là **25.400 VND/USD**. Khách thanh toán đủ ngày **15/01/2027** ở tỷ giá thanh toán **25.600 VND/USD**. Giả định valuation method **ghi nhận cả lãi và lỗ chưa thực hiện**, đồng thời dùng **phương pháp ghi adjustment và đảo đầu kỳ kế tiếp**; không có thuế/phí/điều chỉnh khác. Nếu chính sách áp dụng nguyên tắc đánh giá thận trọng chỉ nhận lỗ, kết quả valuation khi tỷ giá tăng có thể khác.

| Mốc | USD còn open | Tỷ giá VND/USD | Giá trị VND | Ý nghĩa |
| --- | ---: | ---: | ---: | --- |
| Invoice lúc ghi nhận | 1.000 | 25.000 | 25.000.000 | Local amount gốc của AR |
| 31/12/2026 — closing valuation | 1.000 | 25.400 | 25.400.000 | Cần tăng giá trị trình bày **400.000 VND** |
| 01/01/2027 — reversal valuation | 1.000 | — | — | Đảo adjustment 400.000 theo phương pháp giả định |
| 15/01/2027 — payment/clearing | 0 sau clearing | 25.600 | 25.600.000 cash equivalent | Realized gain **600.000 VND** so với invoice gốc |

### 8.1. Các bút toán giả định

```text
A. Invoice trước ngày 31/12/2026:
   Dr Customer AR                       25.000.000
      Cr Tài khoản đối ứng                         25.000.000

B. 31/12/2026 - valuation theo closing rate:
   Dr AR balance sheet valuation adj.       400.000
      Cr Unrealized FX gain                            400.000

C. 01/01/2027 - reversal theo method đã nêu:
   Dr Unrealized FX gain                    400.000
      Cr AR balance sheet valuation adj.                400.000

D. 15/01/2027 - nhận tiền/clear 1.000 USD:
   Dr Bank / Bank clearing               25.600.000
      Cr Customer AR                                25.000.000
      Cr Realized FX gain                              600.000
```

**Giải thích khác biệt kỳ:**

- Kỳ **12/2026** thể hiện **lãi chưa thực hiện +400.000 VND** và adjustment AR trong bảng cân đối tại ngày 31/12.
- Kỳ **01/2027** có reversal **−400.000 VND** vào P&L và realized gain khi thanh toán **+600.000 VND**, nên ảnh hưởng P&L **thuần +200.000 VND** trong tháng 1, nếu không có giao dịch khác.
- Tổng tác động từ lúc invoice đến khi thu tiền là **+600.000 VND**; **không được ghi +400.000 +600.000 = +1.000.000 VND** như thể hai lãi độc lập tồn tại vĩnh viễn.
- Sau clearing: **AR invoice = 0 USD open**, valuation adjustment đã được đảo, tiền nhận 25,6 triệu VND tương đương. Chứng từ FI cuối cùng phải cân Nợ/Có.

**Chú ý:** phương pháp **delta valuation** và các cơ chế ghi nhận khác có thể giữ lại adjustment cũ hoặc ghi phần tăng thêm theo cách khác, nên **danh sách bút toán trên chỉ thuộc mô hình reversal đã khai báo**. Cần đối chiếu thực tế với policy và chức năng SAP của doanh nghiệp, tránh ép hệ thống tạo đúng các bút toán mẫu khi cấu hình khác.

## 9. Thanh toán một phần và xử lý khoản còn mở

Một invoice **AR 1.000 USD** được ghi nhận tỷ giá **25.000 VND/USD**, customer chỉ thanh toán **400 USD** ở tỷ giá **25.500 VND/USD**. Giả định không valuation trước đó, không discount, thuế hoặc phí.

```text
Local historical amount tương ứng 400 USD
= 400 × 25.000 = 10.000.000 VND

Giá trị tiền 400 USD nhận tại tỷ giá thanh toán
= 400 × 25.500 = 10.200.000 VND

Realized FX gain phần 400 USD đã clear
= 10.200.000 - 10.000.000 = 200.000 VND

Phần USD còn phải thu theo kinh tế
= 1.000 - 400 = 600 USD
Local amount gốc tương ứng phần còn lại
= 600 × 25.000 = 15.000.000 VND
```

**Không tính realized FX cho cả 1.000 USD** khi khách mới trả 400 USD. Phần **600 USD** còn lại cần được theo dõi theo logic open items và được valuation vào cuối kỳ nếu chưa thanh toán.

**Phân biệt các cách ghi nhận thanh toán:**

| Cách xử lý | Hành vi open item | Điểm cần kiểm thử |
| --- | --- | --- |
| **Partial payment** | Invoice gốc có thể còn open cùng credit payment riêng, dù đã thu 400 USD | Không nhầm số invoice open nguyên 1.000 USD là doanh nghiệp chưa thu gì; kiểm tra mức clearing/assignment và thời điểm realized FX |
| **Residual item** | Invoice có thể được clear và sinh item phải thu mới cho phần còn lại | Kiểm tra residual item **600 USD**, giá trị local, FX difference và reference gốc |
| **Payment on account** | Đã nhận tiền nhưng chưa chỉ định/clear invoice | Không tự ghi FX realized cho invoice đang tranh chấp chỉ vì có payment cùng customer |
| **Short payment with deduction/fee** | Chênh lệch có thể do giảm trừ, phí hoặc dispute, không hoàn toàn do tỷ giá | Phân biệt tài khoản chiết khấu, bank charges, adjustment và FX G/L |

**Quan trọng:** các phép tính 200.000 và 600 USD ở trên là **kết quả kinh tế nếu 400 USD được phân bổ/clear cho invoice**. Actual FI realized posting và open-item display phụ thuộc **partial/residual/clearing method**, nên không suy rằng mọi nút “partial payment” đều hiện ngay một dòng realized gain tương tự mô hình thanh toán hoàn tất.

## 10. Ngoại tệ và thuế: tách đúng thuế trên hóa đơn khỏi FX

Tỷ giá thanh toán thay đổi **không có nghĩa phải sửa lại thuế đã kê khai trên hóa đơn** theo cùng tỷ giá mới trong mọi chế độ. Nghĩa vụ thuế phụ thuộc **quốc gia, thời điểm phát sinh thuế, quy tắc hóa đơn, cash-basis/tax-at-payment nếu có, tỷ giá quy đổi cho mục đích thuế và các nghiệp vụ điều chỉnh**. SAP có thể dùng tax code, tax currency và kỳ kê khai riêng; tài khoản FX và tax adjustment phải được xác định tách biệt.

### 10.1. Ví dụ kết hợp AR và VAT giả định

**Tình huống học tập độc lập:** hóa đơn thương mại quy đổi/ghi nhận với **1.000 USD giá trước thuế + 100 USD VAT minh họa (10%) = 1.100 USD gross AR**. Giả định cách hạch toán và pháp lý của mô hình cho phép biểu diễn dữ liệu như vậy, VAT được ghi nhận theo tỷ giá hóa đơn **25.000 VND/USD**, không có quy tắc điều chỉnh VAT chỉ vì payment rate thay đổi. Thu đủ **1.100 USD** ở tỷ giá **25.400 VND/USD**.

| Khoản | Công thức | Giá trị |
| --- | --- | ---: |
| Net revenue lúc billing | 1.000 × 25.000 | **25.000.000 VND** |
| VAT đầu ra minh họa lúc billing | 100 × 25.000 | **2.500.000 VND** |
| Gross AR lúc billing | 1.100 × 25.000 | **27.500.000 VND** |
| Giá trị thanh toán tương đương | 1.100 × 25.400 | **27.940.000 VND** |
| Realized FX gain trên gross AR được clear | 27.940.000 − 27.500.000 | **440.000 VND** |

Bút toán minh họa:

```text
Billing:
  Dr Customer AR                    27.500.000
      Cr Revenue                                25.000.000
      Cr Output VAT                               2.500.000

Payment and clearing:
  Dr Bank / Bank clearing           27.940.000
      Cr Customer AR                           27.500.000
      Cr Realized FX gain                          440.000
```

Theo giả định của ca, **Output VAT vẫn 2.500.000 VND** sau payment. **440.000 VND** là FX gain do clearing gross AR, không phải doanh thu bán hàng hoặc phần VAT tăng thêm. Nếu quy định thuế hoặc phương án kế toán địa phương thực tế yêu cầu điều chỉnh tỷ giá thuế, phải xử lý bằng **chứng từ/quy tắc thuế phù hợp**, không tự dịch lại VAT ở bước clearing.

### 10.2. Các trường hợp cần phân tích thuế riêng

- **Hóa đơn thuế và chứng từ kế toán không cùng loại tiền:** phân biệt currency trên tài liệu thương mại, tax base, reporting currency, local FI currency và nguồn tỷ giá thuế.
- **Thuế khấu trừ tại nguồn (withholding tax):** một phần nghĩa vụ thanh toán có thể được giữ lại/ghi nhận vào tài khoản thuế; không coi chênh lệch giữa gross invoice và net bank transfer là FX loss toàn bộ.
- **Credit/debit memo hoặc cancellation:** điều chỉnh tax base/thuế theo nghiệp vụ và pháp lý; làm thay đổi số AR/AP cần clear.
- **Thanh toán ngoại tệ có phí ngân hàng:** phí là nghiệp vụ tài chính riêng khi phát sinh, có tài khoản/thuế liên quan nếu áp dụng; không đẩy vào FX account tùy tiện.
- **Báo cáo thuế đa kỳ:** phải đối chiếu kỳ hóa đơn, thời điểm tính thuế, ngày báo cáo và điều chỉnh được chấp thuận; chênh lệch tỷ giá trên AR/AP không tự là thuế phải nộp mới.

## 11. Đối chiếu chứng từ SAP theo tuyến SD/MM → FI → Bank

### 11.1. Đối với công nợ khách hàng (SD–FI)

1. Từ sales order/billing, kiểm tra **billing document**, currency, giá trị net/tax/gross, payer, company code và accounting status. Trong luồng có giao hàng, xem cả PGI, nhưng **FX của AR** được phân tích trên **FI customer open item**, không phải số lượng hàng.
2. Từ billing accounting document, đọc **document currency/local currency**, exchange rate/translation date, invoice reference và customer reconciliation account.
3. Trong báo cáo **customer line items**, xác nhận invoice open tại valuation key date hoặc đã được clear sau đó; đọc partial/residual items.
4. Xem **incoming payment**, bank document, amount/currency và clearing document. Truy G/L gain/loss từ accounting document(s), phân biệt realized và unrealized.
5. So ngày billing/posting, date of payment và key date valuation. Với hai kỳ khác nhau, đối chiếu cả reversal/delta của valuation run.
6. Đảm bảo **AR sau clearing = 0** cho invoice đã trả đủ trong currency liên quan, không còn khoản payment on account chưa matched.

### 11.2. Đối với công nợ nhà cung cấp (MM–FI)

1. Từ PO/GR/IR, kiểm tra **supplier invoice**, đồng tiền chứng từ, thuế, phí và giá trị AP; đối chiếu GR/IR, price difference nếu có.
2. Xem accounting document của invoice, **vendor open item**, local amount và tỷ giá lịch sử.
3. Tra **outgoing payment/payment run**, bank transfer, exchange rate, posting date và **vendor clearing**.
4. Kiểm tra realized FX gain/loss theo chiều AP, discount/WHT/bank charges riêng; tránh nhầm price difference trên vật tư với FX difference lúc clearing.
5. Nếu invoice từng được cuối kỳ valuation, đọc log, posting, reversal/delta và actual balance trước khi tính thêm điều chỉnh.

### 11.3. Đối với số dư G/L ngân hàng ngoại tệ

Khi một **bank G/L account** lưu số dư ngoại tệ, số dư chưa quy đổi tại ngày chốt cũng có thể cần **G/L balance valuation** theo chính sách. Đây là đối tượng **khác** với invoice AR/AP: cùng 1.000 USD tiền mặt và 1.000 USD phải thu không phải cùng một khoản exposure. Nhưng khi tiền từ AR đã được thu và invoice đã clear, **không giữ invoice trong scope valuation** ngày sau để tạo exposure kép.

Nên kiểm tra **bank statement, bank clearing, actual bank balance, G/L foreign-currency balance, local equivalent, valuation posting**, account status và cut-off. Tránh kết luận P&L FX chỉ từ dòng tiền khi bank account còn được revalue ở cuối kỳ.

## 12. Các phép kiểm chứng bắt buộc

### 12.1. Kiểm chứng số tiền gốc và số dư công nợ

```text
Original FC invoice amount
= Sum(valid invoiced FC amounts after approved credits/reversals)

FC outstanding at key date
= FC invoices + valid debit adjustments
  - FC amounts validly settled/cleared
  - FC credit adjustments
  (reconcile based on open-item model and posting dates)
```

Với **partial payment** và **residual item**, cách hiển thị invoice open items có thể khác nhau; phải tính **net exposure** theo các credit/debit items liên quan và phương pháp clearing.

### 12.2. Kiểm chứng realized FX

```text
Realized FX economic difference
= FC amount actually settled × Payment VND-per-FC rate
  - Local carrying value of settled portion before clearing
  (thêm/loại trừ effects của prior valuation theo method)
```

Dấu kinh tế phải được giải thích theo AR hay AP; tài khoản P&L trên FI phải phù hợp chiều chênh lệch và cấu hình. Nếu tài khoản ngân hàng ghi bằng ngoại tệ và có **parallel currency**, có thể phải đối soát **từng currency type**.

### 12.3. Kiểm chứng unrealized FX

```text
Closing value of eligible open FC exposure
= Open FC amount × Closing rate

FX valuation adjustment needed
= Closing value - Relevant carrying local value
  (theo valuation method và lịch sử postings)

Valuation ending position
= Original accounting position
  + Active balance sheet valuation adjustment
```

Chạy lại valuation không được nhân đôi cùng exposure. Với accounting principle/ledger khác nhau, có thể có valuation postings hợp lệ ở các phạm vi khác; không gộp hai ledger như thể hai lần ghi nhận một tài sản.

### 12.4. Kiểm tra cân đối kế toán

- Mỗi accounting document phải có **tổng Nợ = tổng Có** theo currency/ledger có kiểm soát, kể cả payment và FX differences.
- Sau full clearing, **FC open amount** phải về zero cho invoice đã giải quyết, nhưng còn có thể tồn bank clearing hoặc tax/WHT adjustment thuộc đối tượng khác.
- FX gain/loss theo report phải **khớp các journal lines** và lũy kế valuation/reversal/realization, được chốt theo **posting date/currency/ledger**.
- Nếu có chênh lệch giá trị chỉ do **rounding hoặc quotation**, kiểm tra scale, currency decimals, hệ số tỷ giá và tolerance trước khi kết luận thiếu posting.

## 13. Kiểm tra cuối kỳ và xử lý khi valuation chạy lại

### 13.1. Quy trình khóa sổ thực tế

1. Xác nhận đã **post đầy đủ invoices, credit memos, payments, clearing** thuộc kỳ, xử lý chứng từ đang tạm treo.
2. Chốt **foreign currency exposures** theo company code, account, open item và currency; kiểm tra tỷ giá key date được quản lý/phê duyệt.
3. Đảm bảo **posting period**, ledger, valuation area và adjustment G/L đúng; xem simulated results.
4. Chạy và phê duyệt **foreign currency valuation**; lấy run log, document numbers, error/skip list, đặc biệt các open items bị loại.
5. Kiểm tra valuation **P&L** và **balance sheet** ở kỳ khóa, thực hiện reconciliation AR/AP và bank G/L.
6. Xác định **reversal** vào kỳ sau theo method, hoặc **delta valuation** tiếp tục từ closing carrying value. Ghi rõ phương án trong tài liệu vận hành.
7. Khi payment kỳ sau post, đối chiếu **clearing + realized FX** với valuation history để đảm bảo không double count.
8. Nếu cần correction, sử dụng **reversal/adjustment được ủy quyền** và chạy lại theo quy tắc của hệ thống; lưu hồ sơ sai lệch và ảnh hưởng kỳ.

### 13.2. Các lỗi thiết kế có thể tạo sai số nghiêm trọng

| Lỗi | Hệ quả | Bằng chứng kiểm chứng |
| --- | --- | --- |
| Run valuation cùng scope nhiều lần nhưng không kiểm soát run/delta | Đánh giá trùng, P&L và adjustment bị phóng đại | Valuation run logs, FI docs, keys và posting history |
| Đánh giá invoice đã cleared trước key date | Tăng sai exposure | Clearing date, key-date open item report |
| Không chạy valuation cho open AP hoặc bank ngoại tệ có trọng yếu | Bảng cân đối không thể hiện closing exposure theo chính sách | Account selection/valuation log và G/L balances |
| Không đảo valuation trong cấu hình reversal | Lãi/lỗ unrealized còn treo không phù hợp ở kỳ sau | Reversal document/date/status |
| Lấy exchange rate sai quotation hoặc sai ngày | Sai local value lớn theo một tỷ lệ nhất định | Rate type, validity, factors, document/valuation dates |
| Nhầm company local currency với group currency | Khác biệt không giải thích được giữa báo cáo | Currency type, ledger và amount fields |
| Chỉ đối chiếu invoice mà quên partial credit/payment | Valuation cao hơn exposure thực | AR/AP open and cleared items |
| Đưa bank charges vào FX account | Thổi phồng realized loss hoặc giảm unrealized gain | Statement posting, payment allocation, fee G/L |
| Chạy trong sai posting period | Số cuối kỳ lệch và reversal lạc kỳ | Document date, posting date, reversal date, ledger |
| Tự sửa exchange rate master để khớp 1 item | Ảnh hưởng hàng loạt giao dịch khác | Rate change log/approval và UAT |
| Valuate phi tiền tệ theo close rate không phù hợp | Tài sản/chi phí ghi sai | G/L selection và loại đối tượng kế toán |
| Thay G/L manually thay vì sửa nguồn clearing | Subledger và G/L reconciliation mất đồng nhất | BP open items, reconciliation accounts, journal source |

## 14. Ma trận UAT cho thanh toán và đánh giá cuối kỳ

| ID | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| **TC01** | AR 1.000 USD invoice @25.000, thu @25.500, không prior valuation | Realized FX **gain 500.000 VND**; invoice cleared, AR FC 0 |
| **TC02** | AR 1.000 USD invoice @25.000, thu @24.700 | Realized FX **loss 300.000 VND**, hạch toán đúng G/L |
| **TC03** | AP 1.000 USD invoice @25.000, trả @25.300 | Realized FX **loss 300.000 VND**, vendor item cleared |
| **TC04** | AP 1.000 USD invoice @25.000, trả @24.800 | Realized FX **gain 200.000 VND** |
| **TC05** | AR 1.000 USD invoice @25.000, close @25.400, còn open; method nhận cả lãi và lỗ | Unrealized gain **400.000 VND** và adjustment theo policy |
| **TC06** | AP 1.000 USD invoice @25.000, close @25.400, còn open; method nhận cả lãi và lỗ | Unrealized loss **400.000 VND** và adjustment theo policy |
| **TC07** | AR đã cleared trước valuation key date | Không đánh giá lại invoice đã đóng ở key date |
| **TC08** | AR valuation close @25.400 sau đó thu @25.600, reversal method | P&L **+400.000** kỳ trước, **+200.000 net** kỳ sau; tổng lifetime **+600.000** |
| **TC09** | Valuation run được chạy lại cùng scope và cùng key date | Không tạo duplicate FX posting trái phương pháp |
| **TC10** | Delta method có valuation kỳ trước | Chỉ ghi mức điều chỉnh cần thiết, không cộng toàn bộ difference nhiều lần |
| **TC11** | Customer partial payment 400/1.000 USD, được matched | Gain kinh tế phần settled **200.000**; còn **600 USD** exposure |
| **TC12** | Payment 400 USD nhưng đang on-account, chưa matched | Không tự kết luận invoice đã realized FX như một clearing hoàn tất |
| **TC13** | Residual payment tạo open item mới | Đúng FC/local amount, reference và valuation scope của residual |
| **TC14** | Invoice có VAT và payment rate khác | FX trên gross AR theo chính sách; VAT không tự đổi nếu policy không yêu cầu |
| **TC15** | Hóa đơn supplier có withholding tax | Tách WHT, net bank transfer và FX differences đúng |
| **TC16** | Bank fee bị trừ khỏi khoản thực thu | Fee G/L và realized FX G/L được tách; không làm AR giả cleared |
| **TC17** | Rate quotation ngược và exchange rate factors | Quy đổi nội tệ chính xác, không nhân sai tỷ giá |
| **TC18** | Tỷ giá nhập tay khác OB08 nhưng được phép | Audit được rate dùng thật, người nhập và chính sách override |
| **TC19** | Transaction date khác posting date và translation date | Hệ thống áp đúng date/rate đã cấu hình và có bằng chứng |
| **TC20** | Company local VND và group currency EUR | Các amounts/valuation tách currency types và ledger phù hợp |
| **TC21** | Foreign-currency bank G/L balance được valuation | Valuate theo GL balance method, không đếm như AR invoice |
| **TC22** | Non-monetary G/L có số USD lịch sử | Không tự đưa vào valuation nếu không thuộc chính sách |
| **TC23** | Posting period đã khóa tại valuation run | Ghi lỗi/blocked đúng và xử lý kỳ theo quyền, không lách kiểm soát |
| **TC24** | Payment AP sai vendor hoặc company code | Open item không tự clear sai đối tượng, có log và quy trình sửa |
| **TC25** | Payment cross-currency USD/EUR | Kiểm tra rates hai currency, bank, FC/local amounts và realized FX thực tế |
| **TC26** | Reversal valuation thiếu, payment kỳ sau đã post | Phát hiện double count/period misstatement và sửa theo quyền |
| **TC27** | Credit memo trước thanh toán giảm AR 1.000 xuống 800 USD | FX chỉ trên amount được settled/valued hợp lệ, không lấy 1.000 USD gốc |
| **TC28** | SAP SD billing currency khác FI local currency | Đúng AR amount, invoice tax và reference accounting, không nhầm doanh thu với FX |

Với mỗi test ghi: **company, BP, currency type/ledger, invoice/payment key, FC amount, rates và ngày, expected local/FX, actual journal, clearing status, valuation run ID, PASS/FAIL, chứng cứ**. Không kiểm thử bằng cách điều chỉnh tỷ giá/tài khoản trong môi trường production.

## 15. Bài thực hành tổng hợp có đáp án

### 15.1. Đề bài

Ba ca **độc lập**, không cộng dồn số dư giữa các ca. Mỗi ca sử dụng company code **1000**, local currency **VND**, giao dịch **USD**, tỷ giá dạng **VND/USD**, không có thuế/phí/chiết khấu, không có các mục ngoại tệ khác trong phạm vi xét. Giả định tài khoản và posting periods đều hợp lệ.

| Ca | Dữ kiện | Nhiệm vụ |
| --- | --- | --- |
| **A — Thu AR** | Invoice 2.000 USD @25.000; khách thanh toán đủ @25.250; không prior valuation | Tính realized FX gain/loss và bút toán payment |
| **B — Trả AP** | Supplier invoice 1.500 USD @25.200; trả đủ @24.900; không prior valuation | Tính realized FX gain/loss và kiểm tra AP sau clearing |
| **C — Cuối kỳ AR** | Invoice AR 800 USD @25.000, vẫn open; closing rate @24.750; valuation dùng reversal vào kỳ sau | Tính unrealized FX tại closing và mô tả reversal |

### 15.2. Tự đối chiếu

**Ca A — Thu AR:**

```text
AR gốc         = 2.000 × 25.000 = 50.000.000 VND
Tiền nhận      = 2.000 × 25.250 = 50.500.000 VND
Realized gain  = 50.500.000 - 50.000.000 = 500.000 VND

Dr Bank / Bank clearing           50.500.000
   Cr AR                                     50.000.000
   Cr Realized FX gain                          500.000
```

**Ca B — Trả AP:**

```text
AP gốc         = 1.500 × 25.200 = 37.800.000 VND
Tiền trả       = 1.500 × 24.900 = 37.350.000 VND
Realized gain  = 37.800.000 - 37.350.000 = 450.000 VND

Dr AP                             37.800.000
   Cr Bank / Bank clearing                   37.350.000
   Cr Realized FX gain                          450.000
```

**Ca C — Valuation AR chưa thu:**

```text
AR gốc                      = 800 × 25.000 = 20.000.000 VND
Giá trị closing             = 800 × 24.750 = 19.800.000 VND
Unrealized loss             = 20.000.000 - 19.800.000
                            = 200.000 VND

Valuation at key date:
  Dr Unrealized FX loss           200.000
     Cr AR balance sheet adj.                200.000

Reversal next period (method giả định):
  Dr AR balance sheet adj.        200.000
     Cr Unrealized FX loss                   200.000
```

**Cách tự kiểm chứng:** AR USD giảm tỷ giá là lỗ; AP USD giảm tỷ giá là lãi; khoản AR còn open tại closing không tự tạo realized gain/loss hay customer clearing. Tài khoản điều chỉnh thực tế có thể khác theo cấu hình valuation.

## 16. Các lỗi thường gặp và phương pháp khoanh vùng

| Triệu chứng | Nguyên nhân cần điều tra | Kiểm chứng và hướng xử lý |
| --- | --- | --- |
| “Thu đủ USD nhưng lãi tỷ giá bằng 0” | Tỷ giá invoice/payment giống nhau, payment chưa clear, manual exchange rate, posting vào tài khoản khác | Đọc invoice/payment local amounts, clearing và G/L difference |
| “Thu USD lại xuất hiện lỗ dù USD tăng” | Nhầm AR/AP, rate quotation, phí, account credit item hoặc rate được dùng không như giả định | Kiểm tra chiều khoản mục và direct/indirect exchange rate |
| “Lãi tỷ giá cuối kỳ rồi còn lãi lúc thanh toán bị nhân đôi” | Bỏ reversal, chạy valuation trùng, chưa xét delta | Đối soát valuation log, reversal và realized posting theo kỳ |
| “Cuối kỳ không có valuation cho invoice” | Invoice đã cleared ở key date, không nằm trong selection, rate thiếu, policy loại trừ hoặc item lỗi | Đọc selection/log và open-item-at-key-date |
| “Một số FI documents không có FX line” | Giao dịch không thực sự foreign-currency exposure, đã hạch toán same rate, thanh toán chưa allocated | Đọc document/local currency và clearing logic |
| “Bank statement không khớp payment document” | Bank charges, tỷ giá ngân hàng khác, bank clearing chưa matching | So statement, fee, bank clearing và payment currency |
| “Invoice đã clear nhưng open AR vẫn còn” | Residual item, khác invoice/company, partial payment hoặc adjustment | Xem tất cả customer open items và clearing links |
| “AP đã trả nhưng chênh lệch nằm ở price difference” | Nhầm MM invoice/GRIR price difference với FX khi payment | Tách MM invoice posting, AP clearing và G/L account determination |
| “Tỷ giá OB08 khác amount chứng từ” | Translation date khác, manual rate, rate type riêng, quotation/factors | Đọc actual header/line currency translation |
| “Unrealized FX sang kỳ sau không được đảo” | Reversal job chưa chạy, kỳ khóa, delta method chứ không dùng reversal | Xác minh method/run status, không tự hạch toán đảo vô căn cứ |
| “Các báo cáo bằng VND và group currency khác” | Currency type/ledger và translation policy khác | So đúng unit, amount fields và valuation scopes |
| “Thuế đổi theo rate payment không đúng policy” | Tính lại invoice VAT tùy tiện hoặc hiểu sai tax translation | Tách tax document, tax posting và FX clearing theo luật/quy định |

Một correction tốt phải nêu **mã chứng từ, kỳ, tỷ giá thực dùng, amount gốc, amount đã clear, khoản định giá còn tác động, G/L liên quan, quyền và tác động kiểm toán**. Không xóa realized FX document hoặc trực tiếp sửa local amount trong chứng từ để làm cho báo cáo khớp.

## 17. Tiêu chí nghiệm thu bài học

Quy trình phân tích chênh lệch tỷ giá đạt yêu cầu khi có thể chứng minh được:

1. Mọi exposure được gắn đúng **company code, BP/G/L, document currency, local/parallel currency, ngày, rate type, quotation và original value**.
2. Realized FX chỉ được giải thích trên **phần được thanh toán/cleared** cùng chứng từ, có bank/payment evidence và hạch toán gain/loss đúng chiều AR/AP.
3. Unrealized FX được đánh giá cho **các khoản mục tiền tệ đủ điều kiện và còn mở ở key date**, bằng policy/valuation area và tỷ giá được phê duyệt; có log và adjustment FI.
4. Phương pháp **reversal hoặc delta** được thực hiện nhất quán, nên khi invoice thanh toán kỳ sau không giữ chênh lệch tỷ giá bị đếm hai lần.
5. Các thành phần **VAT/WHT, bank fee, cash discount, credit memo, price difference và FX difference** được phân loại riêng, hạch toán theo nguyên tắc áp dụng.
6. Sau payment clearing có **FI document references, open-item balance, local/FC amounts, bank reconciliation** nhất quán với thực tế.
7. Mọi ngoại lệ được mô tả với **chứng từ nguồn, số tiền, kỳ, nguyên nhân, quyền xử lý và bằng chứng sửa**, phục vụ kiểm toán và đối chiếu SD/MM–FI–CO.

**Hồ sơ đầu ra:** bảng currency/FX master và rate source; mapping AR/AP–bank–FI accounts; bản tính realized/unrealized cho từng chứng từ; đối chiếu valuation postings với reversal/delta, open item và payment clearing; phân tích thuế/phí riêng; ma trận UAT và danh sách sai lệch đã xử lý. Bộ hồ sơ giúp người làm **SAP Functional** chứng minh giá trị ngoại tệ, nội tệ và kết quả lãi/lỗ đã được phản ánh đúng ở từng kỳ và từng phân hệ.
